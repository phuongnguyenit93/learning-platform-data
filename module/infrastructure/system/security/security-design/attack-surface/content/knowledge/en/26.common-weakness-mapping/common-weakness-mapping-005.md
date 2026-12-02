# Insecure design

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Giải thích insecure design là điểm yếu bắt nguồn từ yêu cầu, mô hình, kiến trúc hoặc quyết định thiết kế bảo mật không đầy đủ.
- Phân biệt lỗi thiết kế với lỗi triển khai, cấu hình và vận hành; xác định khi nào một finding có nhiều nguyên nhân.
- Xác định tài sản, actor, trust boundary, security assumption, abuse case và security requirement.
- Lập threat model cho luồng dữ liệu, chức năng nghiệp vụ và quyền truy cập.
- Nhận diện lỗi thiết kế trong workflow, authorization, tenant isolation, recovery, rate limit, resource allocation và fail-safe behavior.
- Ánh xạ finding tới CWE phù hợp, đặc biệt CWE-657, CWE-840, CWE-841 và các weakness chuyên biệt liên quan.
- Thiết kế guardrail, safe default, defense in depth và security invariant.
- Đánh giá rủi ro theo khả năng lạm dụng, business impact, blast radius và khả năng phát hiện.
- Xây dựng remediation, regression test và evidence để ngăn lỗi thiết kế tái diễn.

## 1. Insecure design là gì?

**Insecure design (thiết kế không an toàn)** là tình trạng hệ thống thiếu hoặc áp dụng sai các quyết định bảo mật ở cấp yêu cầu, kiến trúc, mô hình nghiệp vụ hoặc quy trình. Thiết kế có thể cho phép một hành vi nguy hiểm ngay cả khi code thực hiện đúng đặc tả hiện tại.

Ví dụ:
- Một API cho phép người dùng đổi owner của object chỉ bằng cách gửi owner ID mới.
- Quy trình hoàn tiền không kiểm tra trạng thái thanh toán và có thể được gọi nhiều lần.
- Hệ thống chỉ dựa vào giao diện để ẩn chức năng admin mà backend không kiểm tra quyền.
- Một workflow cho phép bỏ qua bước phê duyệt bằng cách gọi endpoint phía sau trực tiếp.
- Dịch vụ không có giới hạn tài nguyên nên một caller có thể làm cạn worker hoặc queue.
- Quy trình khôi phục tài khoản cho phép kẻ tấn công chiếm quyền chỉ bằng thông tin dễ đoán.
- Một service dùng chung credential và quyền trên nhiều tenant, làm tăng phạm vi ảnh hưởng khi bị compromise.

Điểm chung là hệ thống không có requirement, invariant hoặc boundary đủ để ngăn hành vi sai. Việc sửa một dòng code có thể xử lý biểu hiện, nhưng cần xem xét liệu thiết kế và các luồng tương tự còn cho phép cùng loại lạm dụng hay không.

### 1.1. Design flaw và implementation bug

- **Design flaw:** mô hình quyền, workflow, trust boundary hoặc security requirement vốn đã thiếu hoặc sai.
- **Implementation bug:** code không thực hiện đúng một thiết kế an toàn đã xác định.
- **Configuration weakness:** cấu hình triển khai làm suy yếu thiết kế hoặc control.
- **Operational weakness:** quy trình cấp quyền, giám sát, phê duyệt hoặc ứng phó không được duy trì.

Một sự cố có thể có cả bốn loại. Ví dụ thiết kế cho phép bulk export không giới hạn, code thực hiện đúng endpoint, production không bật quota và đội vận hành không giám sát export. Cần ghi root cause và các yếu tố góp phần riêng biệt.

## 2. Vì sao insecure design thuộc attack surface?

Attack surface không chỉ là endpoint, port hoặc input. Nó còn bao gồm quyết định hệ thống cho phép ai làm gì, theo trình tự nào, với giới hạn nào và trong điều kiện nào.

Thiết kế không an toàn có thể xuất hiện trong:
- Business workflow, approval và transaction lifecycle.
- Authentication, authorization và account recovery.
- Tenant isolation và resource ownership.
- API contract, trust boundary và service-to-service communication.
- File upload, export, import và data sharing.
- Resource allocation, quota, retry và concurrency.
- Admin console, support tool và break-glass.
- Default configuration, feature flag và fallback behavior.
- Audit, monitoring, retention và incident response.
- Third-party integration, webhook và delegated access.

### 2.1. Tác động

- Người dùng thực hiện nghiệp vụ ngoài quyền hoặc ngoài trạng thái cho phép.
- Attacker bỏ qua bước kiểm tra bằng cách gọi API khác.
- Một tenant đọc hoặc thay đổi tài nguyên của tenant khác.
- Một tài khoản hoặc service compromise ảnh hưởng nhiều hệ thống.
- Dịch vụ bị cạn CPU, memory, connection, queue hoặc chi phí.
- Quy trình recovery bị lạm dụng để chiếm tài khoản.
- Hệ thống không có evidence để xác định hành vi và phạm vi ảnh hưởng.
- Security control được đặt ở UI hoặc gateway nhưng không enforce tại resource owner.

### 2.2. Design review cần nhìn theo abuse

Ngoài câu hỏi “chức năng có hoạt động không?”, hãy hỏi:
- Ai có thể lạm dụng chức năng này?
- Có thể gọi sai thứ tự hoặc lặp lại không?
- Có thể bỏ qua một actor hoặc approval không?
- Có thể thay đổi context, tenant, owner hoặc resource ID không?
- Điều gì xảy ra khi dependency chậm, lỗi hoặc trả kết quả không rõ?
- Nếu một service bị compromise, attacker có thể làm gì tiếp?
- Hệ thống có giới hạn thiệt hại và phát hiện được không?

## 3. Phân biệt insecure design với các nhóm weakness khác

Một finding nên mô tả nguyên nhân trực tiếp và cách hệ thống bị lạm dụng.

| Nhóm | Câu hỏi | Ví dụ |
|---|---|---|
| Insecure design | Requirement/architecture có thiếu security invariant? | Workflow không có bước xác nhận owner |
| Implementation | Code có sai so với thiết kế? | Endpoint quên gọi authorization check |
| Configuration | Runtime setting có làm control mất hiệu lực? | Debug hoặc public access bật ngoài dự kiến |
| Operational | Control có được vận hành đúng? | Access review không diễn ra |
| Vulnerability in dependency | Component bên ngoài có lỗi đã biết? | Library parser có CVE |
| Data handling | Dữ liệu có được bảo vệ đúng vòng đời? | Log lưu payload nhạy cảm |

### 3.1. Một lỗi có thể ánh xạ nhiều CWE?

Có thể có primary CWE và related CWE nếu có nhiều weakness độc lập. Ví dụ thiết kế thiếu quota là nguyên nhân; implementation không kiểm tra kích thước request là biểu hiện. Không gắn nhiều CWE chỉ vì một finding có nhiều hậu quả.

### 3.2. Không dùng CWE-657 cho mọi lỗi

CWE-657 là weakness về vi phạm nguyên tắc thiết kế an toàn. Nó phù hợp khi evidence cho thấy nguyên tắc thiết kế bị vi phạm nhưng chưa có weakness chuyên biệt hơn. Nếu có lỗi workflow, authorization hoặc resource limit cụ thể, chọn CWE chuyên biệt phù hợp và có thể ghi CWE-657 như related mapping khi policy yêu cầu.

## 4. Common Weakness Enumeration cho insecure design

**Common Weakness Enumeration (CWE)** là hệ thống phân loại weakness. CWE hỗ trợ chuẩn hóa finding, phân tích xu hướng và liên kết remediation.

Một số mapping thường liên quan tới insecure design:

| CWE | Tên weakness thường dùng | Khi nào xem xét |
|---|---|---|
| CWE-657 | Violation of Secure Design Principles | Nguyên tắc thiết kế bảo mật bị vi phạm |
| CWE-840 | Business Logic Errors | Lỗi logic nghiệp vụ ở cấp quy tắc |
| CWE-841 | Improper Enforcement of Behavioral Workflow | Không enforce đúng thứ tự/trạng thái workflow |
| CWE-799 | Improper Control of Interaction Frequency | Thiếu kiểm soát tần suất tương tác |
| CWE-770 | Allocation of Resources Without Limits or Throttling | Không giới hạn cấp phát tài nguyên |
| CWE-653 | Insufficient Compartmentalization | Không phân tách đủ các miền/tài nguyên |
| CWE-284 | Improper Access Control | Kiểm soát truy cập không phù hợp |
| CWE-862 | Missing Authorization | Thiếu kiểm tra authorization |
| CWE-863 | Incorrect Authorization | Authorization được thực hiện sai |
| CWE-639 | Authorization Bypass Through User-Controlled Key | Dùng key do user kiểm soát để vượt quyền object |
| CWE-269 | Improper Privilege Management | Quản lý privilege không đúng |
| CWE-250 | Execution with Unnecessary Privileges | Thực thi với quyền không cần thiết |
| CWE-306 | Missing Authentication for Critical Function | Chức năng quan trọng thiếu authentication |
| CWE-693 | Protection Mechanism Failure | Cơ chế bảo vệ không hoạt động như yêu cầu |
| CWE-1188 | Initialization of Resource with Insecure Default | Resource được khởi tạo với default không an toàn |
| CWE-352 | Cross-Site Request Forgery (CSRF) | Request thay đổi trạng thái không có chống giả mạo phù hợp |
| CWE-1021 | Improper Restriction of Rendered UI Layers or Frames | UI có thể bị nhúng/che phủ ngoài ý muốn |
| CWE-434 | Unrestricted Upload of File with Dangerous Type | Upload không kiểm soát loại file nguy hiểm |
| CWE-345 | Insufficient Verification of Data Authenticity | Không xác minh tính xác thực của dữ liệu |
| CWE-602 | Client-Side Enforcement of Server-Side Security | Dựa vào client để enforce control phía server |
| CWE-346 | Origin Validation Error | Xác thực origin không đúng |

Tên và quan hệ CWE có thể thay đổi theo phiên bản catalog. Trước khi tạo báo cáo chính thức, đối chiếu catalog/version được tổ chức sử dụng và chọn weakness cụ thể nhất có evidence.

### 4.1. CWE category và weakness

Một số CWE là category hoặc mô tả rộng, không phải lúc nào cũng là lựa chọn tốt nhất cho một finding cụ thể. CWE-840 có thể giúp nhóm business logic errors; CWE-841 mô tả workflow enforcement cụ thể hơn. Khi có weakness chuyên biệt, ưu tiên mapping đó.

### 4.2. CWE không phải severity

CWE là loại weakness, không phải điểm rủi ro. Severity cần đánh giá theo exploitability, impact, scope, exposure và context của hệ thống.

## 5. Quy trình mapping insecure design

### Bước 1: Xác định chức năng và tài sản

Ghi application, workflow, data, actor, resource và business purpose bị ảnh hưởng.

### Bước 2: Viết behavior mong đợi

Mô tả trạng thái hợp lệ, actor được phép, action, điều kiện và kết quả. Không bắt đầu chỉ từ một payload hoặc một dòng code.

### Bước 3: Xác định assumption

Ghi các giả định về identity, trust, tenant, order, approval, rate, dependency và failure behavior.

### Bước 4: Tạo abuse case

Mô tả actor có thể làm gì sai mục đích: bỏ qua bước, replay, đổi object ID, vượt quota, giả mạo sender hoặc chiếm quyền recovery.

### Bước 5: Xác định root cause

Xác định requirement, architecture decision, control placement hoặc invariant nào thiếu/sai. Phân biệt với implementation/configuration góp phần.

### Bước 6: Xác định CWE

Chọn weakness chuyên biệt phù hợp với root cause. Dùng CWE-657 hoặc CWE-840 khi mapping rộng hơn là phù hợp; không gán chỉ vì finding có từ “design”.

### Bước 7: Ghi impact và evidence

Ghi resource, principal, state, boundary, dữ liệu, hành vi quan sát được và giới hạn thử nghiệm.

### Bước 8: Đề xuất remediation

Định nghĩa security invariant, control point, owner, regression test, rollout và monitoring.

### 5.1. Finding record mẫu

| Trường | Nội dung |
|---|---|
| Finding ID | Mã finding |
| Asset/workflow | Hệ thống hoặc nghiệp vụ |
| Business purpose | Mục đích hợp lệ |
| Actors | Principal và role liên quan |
| Expected behavior | Trạng thái/transition hợp lệ |
| Abuse case | Hành vi bị lạm dụng |
| Trust boundary | Boundary bị ảnh hưởng |
| Root cause | Thiếu sót thiết kế |
| Primary CWE | Weakness cụ thể nhất |
| Related CWE | Weakness độc lập/góp phần |
| Impact | Confidentiality, integrity, availability |
| Evidence | DFD, test, code path, audit |
| Remediation | Requirement và control mới |
| Regression | Test ngăn tái diễn |
| Owner/status | Người xử lý và trạng thái |

## 6. Security requirement và design invariant

Security requirement chuyển mục tiêu bảo mật thành điều kiện có thể kiểm tra.

Ví dụ:
- Chỉ principal được xác thực và có quyền trên resource mới được đọc hoặc sửa.
- Mỗi tenant chỉ truy cập dữ liệu thuộc tenant đó, trừ chia sẻ được phê duyệt.
- Một giao dịch chỉ được hoàn tiền một lần trong trạng thái hợp lệ.
- Một approval phải đến từ actor độc lập theo policy.
- Mọi export nhạy cảm phải có scope, quota, audit và recipient được phép.
- Khi identity hoặc policy service không thể xác minh, thao tác nhạy cảm phải bị từ chối.
- Mọi secret và credential phải có owner, scope và lifecycle.
- Một request không được cấp tài nguyên vượt quota của principal hoặc tenant.

### 6.1. Invariant

Invariant là điều kiện phải luôn đúng ở mọi đường thực thi. Ví dụ: tổng số tiền hoàn không vượt số tiền đã thanh toán; object luôn gắn với tenant hợp lệ; chỉ một trạng thái terminal được ghi nhận.

### 6.2. Requirement phải đo được

Tránh câu như “hệ thống phải an toàn”. Viết requirement kiểm tra được: “Mỗi request đọc object phải xác minh tenant và permission phía server trước khi trả dữ liệu.”

### 6.3. Security acceptance criteria

Mỗi requirement cần có test positive, negative, boundary và failure. Định nghĩa evidence cần thu thập trước khi triển khai.

## 7. Threat modeling và design review

Threat modeling xem xét tài sản, actor, trust boundary, attack path và control trước khi code hoàn tất.

### 7.1. Các bước

1. Xác định scope, asset và business purpose.
2. Liệt kê actor hợp lệ, actor không tin cậy và dependency.
3. Vẽ data flow và trust boundary.
4. Xác định entry point, privileged operation và sensitive store.
5. Viết abuse case và threat scenario.
6. Xác định preventive, detective và recovery control.
7. Gán owner, risk và acceptance criteria.
8. Cập nhật khi kiến trúc hoặc dependency thay đổi.

~~~mermaid
flowchart TD
    A[Business requirement] --> B[Asset and actor inventory]
    B --> C[Architecture and trust boundaries]
    C --> D[Abuse cases and threat scenarios]
    D --> E[Security requirements and invariants]
    E --> F[Design controls]
    F --> G[Verification and evidence]
    G --> H[Release decision]
    H --> I[Monitoring and feedback]
    I --> D
~~~

### 7.2. STRIDE

| Threat | Câu hỏi design review |
|---|---|
| Spoofing | Identity/sender có thể bị giả mạo không? |
| Tampering | State, request hoặc data có thể bị sửa không? |
| Repudiation | Có audit đủ để truy vết không? |
| Information disclosure | Data có thể tới sai actor/tenant không? |
| Denial of service | Resource có quota và backpressure không? |
| Elevation of privilege | Có thể vượt role, workflow hoặc trust boundary không? |

STRIDE là một cách cấu trúc threat; không thay business abuse case hoặc privacy review.

### 7.3. Abuse case

Mô tả mục tiêu của attacker thay vì chỉ liệt kê vulnerability. Ví dụ “người mua hoàn tiền nhiều lần bằng cách gửi lại request” cụ thể hơn “API thiếu bảo mật”.

## 8. Business logic errors — CWE-840

Business logic error xảy ra khi quy tắc nghiệp vụ cho phép trạng thái hoặc hành vi không hợp lệ. Có thể code chạy đúng theo rule đã viết nhưng rule đó thiếu điều kiện an toàn.

Ví dụ:
- Discount có thể áp dụng nhiều lần ngoài policy.
- Người dùng tự phê duyệt giao dịch do chính mình tạo.
- Refund vượt số tiền thanh toán.
- User đổi giá sau khi quote được xác nhận.
- Loyalty point được cộng lặp qua retry.
- Account bị chuyển trạng thái mà không xác minh điều kiện.

### 8.1. Xác định invariant nghiệp vụ

Với mỗi operation, định nghĩa:
- Actor và role.
- Preconditions.
- State trước và sau.
- Giá trị tối đa/tối thiểu.
- Điều kiện thời gian.
- Idempotency.
- Approval và separation of duties.
- Side effect và rollback.

### 8.2. Server-side enforcement

Quy tắc nghiệp vụ cần được enforce ở backend hoặc service sở hữu state. Không dựa vào frontend, mobile app hoặc client-side validation.

### 8.3. Atomicity và concurrency

Hai request đồng thời có thể cùng vượt qua kiểm tra số dư hoặc trạng thái. Dùng transaction, optimistic/pessimistic locking, unique constraint hoặc idempotency theo thiết kế.

### 8.4. Mapping

CWE-840 phù hợp khi root cause là business logic error. Nếu lỗi cụ thể là workflow step bị bỏ qua, xem CWE-841; nếu thiếu authorization, xem CWE-862 hoặc CWE-863.

## 9. Workflow enforcement — CWE-841

Workflow là chuỗi trạng thái và hành động có thứ tự. Insecure design xuất hiện khi hệ thống cho phép bỏ qua, lặp lại hoặc đảo thứ tự bước mà không kiểm tra state.

Ví dụ:
- Checkout cho phép capture payment trước khi order được xác nhận.
- Password reset cho phép đổi password mà không dùng recovery token hợp lệ.
- Approval workflow cho phép submit trực tiếp trạng thái approved.
- KYC có thể bỏ qua bước xác minh.
- Shipment có thể chuyển sang delivered trước khi dispatch.
- Account closure không revoke session hoặc token.

### 9.1. State machine

Mô hình hóa trạng thái và transition rõ ràng. Mỗi transition cần xác định actor, guard condition, side effect và audit.

~~~mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> Submitted: submit by requester
    Submitted --> Approved: approve by independent reviewer
    Submitted --> Rejected: reject by reviewer
    Approved --> Executed: execute once
    Rejected --> [*]
    Executed --> [*]
~~~

Đây là ví dụ khái niệm. Mỗi transition phải được kiểm tra ở server side và xử lý đồng thời an toàn.

### 9.2. Không tin trạng thái từ client

Client chỉ gửi yêu cầu action. Server tải state hiện tại từ nguồn tin cậy, kiểm tra transition và cập nhật atomic. Không nhận status=approved hoặc role=admin như bằng chứng.

### 9.3. Replay và idempotency

Một action có thể bị gửi lại do retry hoặc attacker replay. Dùng idempotency key, unique operation ID, nonce hoặc state transition one-time phù hợp.

### 9.4. Separation of duties

Với tác vụ nhạy cảm, requester không được tự approve nếu policy yêu cầu độc lập. Xác minh approver identity và không chỉ kiểm tra role name từ request.

### 9.5. Mapping

CWE-841 phù hợp khi hệ thống không enforce đúng behavioral workflow. Nếu root cause là missing authorization cho endpoint, ghi CWE-862/863 theo evidence.

## 10. Authorization và resource ownership trong thiết kế

Authorization cần được thiết kế quanh subject, action, resource và context. Một hệ thống có login không đồng nghĩa có kiểm soát quyền đầy đủ.

### 10.1. Object-level authorization

Mỗi read, update, delete, share và export cần kiểm tra quyền trên object cụ thể. Không chỉ xác minh user có thể gọi endpoint.

### 10.2. User-controlled key

Nếu caller có thể đổi object ID và truy cập resource của người khác, xem xét CWE-639. Đây là một trường hợp authorization bypass thông qua key do user kiểm soát.

### 10.3. Missing và incorrect authorization

- CWE-862: authorization check bị thiếu.
- CWE-863: authorization check có nhưng quyết định sai.
- CWE-284: nhóm access control không phù hợp.
- CWE-269: privilege management sai.
- CWE-250: process chạy với quyền không cần thiết.

### 10.4. Policy design

Định nghĩa resource owner, role, relationship, tenant, action, context, deny behavior và policy precedence. Tránh rule mơ hồ như “internal users can access all”.

### 10.5. Deny by default

Nếu không có policy cho phép rõ ràng, từ chối thao tác nhạy cảm. Khi policy service lỗi hoặc timeout, không fallback sang allow.

## 11. Authentication, recovery và trust assumptions

Thiết kế authentication cần xét cả đăng nhập, session, recovery, enrollment, federation và service identity.

### 11.1. Critical function

Chức năng nhạy cảm như thay đổi credential, thêm factor, đổi payout destination hoặc quản lý admin cần xác thực phù hợp với rủi ro.

CWE-306 có thể phù hợp nếu critical function thiếu authentication. Nếu authentication mechanism yếu hoặc credential được bảo vệ kém, chọn weakness chuyên biệt khác.

### 11.2. Account recovery

Recovery là đường thay thế authentication chính. Thiết kế cần:
- Xác minh identity bằng yếu tố phù hợp.
- Token ngắn hạn, one-time và ràng buộc purpose.
- Không tiết lộ account existence ngoài policy.
- Rate limit và audit.
- Thông báo tới kênh đã đăng ký.
- Thu hồi session hoặc token theo policy sau recovery.

### 11.3. Recovery code và support workflow

Support agent không nên có thể bỏ qua control chỉ bằng thông tin công khai. Quy trình override cần approval, evidence, giới hạn và audit.

### 11.4. Service identity

Mỗi workload có identity và scope riêng. Tránh shared credential có thể truy cập mọi tenant hoặc environment.

### 11.5. Mapping

CWE-306, CWE-522, CWE-798 hoặc weakness authentication khác chỉ dùng khi root cause cụ thể phù hợp. Không gán CWE-657 thay cho weakness authentication đã xác định rõ.

## 12. Rate limiting và interaction frequency — CWE-799

CWE-799 liên quan việc không kiểm soát tần suất tương tác. Thiết kế thiếu rate limit có thể cho phép brute force, enumeration, abuse API hoặc chi phí tăng không kiểm soát.

### 12.1. Những điểm cần giới hạn

- Login, MFA challenge và recovery.
- OTP/SMS/email dispatch.
- Search và expensive query.
- Export/download.
- Invitation và account creation.
- Password reset và verification.
- Payment, coupon và promotion.
- Webhook, callback và public API.
- AI inference hoặc external API call có cost.

### 12.2. Thiết kế limit theo context

Không chỉ giới hạn IP. Xem xét user, account, tenant, token, endpoint, device, resource và global capacity. Kết hợp rate, burst, concurrency, quota và cost.

### 12.3. Behavior khi vượt limit

Trả response nhất quán, retry-after khi phù hợp, tránh account enumeration và ghi metric. Không tạo lockout dễ bị lạm dụng để từ chối dịch vụ cho người khác.

### 12.4. Distributed system

Rate limit phải hoạt động qua nhiều instance và region theo yêu cầu. Local in-memory counter có thể bị bypass bằng cách gửi request qua nhiều node.

## 13. Resource allocation và throttling — CWE-770

CWE-770 mô tả cấp phát tài nguyên không có giới hạn hoặc throttling. Thiết kế cần xác định budget cho CPU, memory, storage, thread, connection, queue, file size và external call.

### 13.1. Resource budget

Mỗi endpoint/job cần:
- Request size và record count tối đa.
- Timeout và deadline.
- Concurrency limit.
- Queue capacity và backpressure.
- Retry budget.
- Memory/CPU limit.
- Storage quota và retention.
- External API budget.

### 13.2. Retry storm

Retry vô hạn hoặc retry đồng bộ có thể khuếch đại sự cố dependency. Dùng exponential backoff, jitter, max attempt, circuit breaker và dead-letter policy.

### 13.3. Expensive operation

Report, search, image processing và AI inference cần quota hoặc async job. Không để request đơn lẻ chiếm worker không giới hạn.

### 13.4. Cost abuse

Giới hạn theo tenant/user và cảnh báo khi chi phí hoặc volume bất thường. Xem cost là một tài nguyên cần bảo vệ.

## 14. Compartmentalization và blast radius — CWE-653

Compartmentalization chia hệ thống thành miền có quyền, dữ liệu và failure boundary riêng. Thiếu phân tách làm một compromise lan rộng.

### 14.1. Isolation dimension

- Tenant và customer.
- Environment dev/test/staging/production.
- Workload và service identity.
- Data classification.
- Network zone và cloud account.
- Build, deploy và runtime.
- Admin plane và data plane.
- Backup và production.

### 14.2. Shared credential

Một credential dùng cho nhiều service làm tăng blast radius. Tách identity, key, secret, role và network path theo workload.

### 14.3. Shared database

Nếu nhiều tenant hoặc service dùng chung database, enforce tenant scope ở query/data layer, tách role và giới hạn schema/table. Network segmentation đơn lẻ không đảm bảo data isolation.

### 14.4. Mapping

CWE-653 có thể phù hợp khi thiếu compartmentalization là weakness trực tiếp. Nếu lỗi là một query thiếu tenant filter, xem thêm CWE authorization cụ thể theo root cause.

## 15. Privilege design và separation of duties

Thiết kế privilege xác định ai có thể thực hiện hành động và ai có thể phê duyệt hành động đó.

### 15.1. Role explosion

Quá nhiều role khó review và dễ có quyền chồng chéo. Thiết kế role theo job function, resource scope và lifecycle.

### 15.2. Separation of duties

Tách các hành động tạo, phê duyệt, thực thi và kiểm tra cho giao dịch có rủi ro cao. Không để một principal tự tạo và tự duyệt cùng một thay đổi nếu policy yêu cầu độc lập.

### 15.3. Just-in-time privilege

Quyền admin tạm thời cần request, approval, MFA, expiry, scope và audit. Tự động thu hồi sau thời hạn.

### 15.4. Break-glass

Quyền khẩn cấp cần điều kiện kích hoạt rõ, credential bảo vệ, alert tức thời và hậu kiểm độc lập. Không dùng break-glass để thay quy trình access thông thường.

### 15.5. Mapping

CWE-269 phù hợp với quản lý privilege sai; CWE-250 phù hợp khi process chạy với quyền dư. Chọn theo nguyên nhân cụ thể.

## 16. Secure defaults và fail-safe behavior — CWE-1188/CWE-693

Default thường tồn tại trước khi operator hoàn tất cấu hình. Nếu default mở rộng quyền hoặc tắt control, một deployment mới có thể không an toàn.

### 16.1. Safe default

- Authentication bật cho chức năng nhạy cảm.
- Authorization deny-by-default.
- Debug và verbose error tắt trong production.
- Public access tắt cho data store.
- TLS verification bật.
- CORS và egress allowlist rõ.
- Secret không có giá trị mặc định dùng chung.
- Admin endpoint không public mặc định.
- Resource quota và retention được xác định.

### 16.2. Fail closed

Khi identity, policy, key hoặc dependency quan trọng không thể xác minh, từ chối thao tác nhạy cảm. Không tự chuyển sang anonymous, allow-all hoặc plaintext.

### 16.3. Fail-safe không có nghĩa luôn dừng toàn hệ thống

Thiết kế graceful degradation cho chức năng không nhạy cảm, nhưng không làm suy yếu invariant. Ví dụ health check có thể vẫn hoạt động trong khi export bị từ chối nếu authorization service không sẵn sàng.

### 16.4. Initialization

Kiểm tra trạng thái ban đầu của resource, account, role và security setting. CWE-1188 có thể phù hợp khi resource được khởi tạo với insecure default; CWE-693 khi protection mechanism không đạt mục tiêu.

## 17. CSRF, UI trust và client-side enforcement

Một thiết kế web cần giả định browser có thể tự động gửi credential và client có thể bị điều khiển.

### 17.1. CSRF — CWE-352

Nếu browser tự gửi cookie/session, request thay đổi trạng thái có thể bị kích hoạt từ site khác. Thiết kế cần CSRF token hoặc cơ chế phù hợp, SameSite cookie, origin validation và không dùng GET cho state-changing action.

### 17.2. Clickjacking/UI redress — CWE-1021

Trang có thể bị nhúng trong frame và người dùng bị lừa click vào control. Dùng frame-ancestors hoặc X-Frame-Options theo compatibility, và thiết kế xác nhận hành động nhạy cảm.

### 17.3. Client-side enforcement — CWE-602

Ẩn button hoặc kiểm tra role ở JavaScript không bảo vệ API. Backend phải enforce authorization trên mỗi action.

### 17.4. Origin validation — CWE-346

Nếu trust origin hoặc source không được xác minh đúng, có thể phát sinh cross-origin hoặc trust confusion. Xác định allowed origin và semantics của proxy/header.

### 17.5. Mapping cẩn trọng

CSRF, clickjacking và client-side enforcement có weakness chuyên biệt. Chỉ gán chúng khi behavior cụ thể được chứng minh; không gom mọi lỗi UI vào insecure design.

## 18. Upload, import và content handling

File upload/import là một workflow gồm validation, storage, parsing, scanning, access và deletion.

### 18.1. Design requirement

- File type và size allowlist.
- Tách storage khỏi web root.
- Tên file do server sinh hoặc normalize an toàn.
- Quét malware khi phù hợp.
- Parse trong sandbox/worker hạn chế.
- Không execute file upload.
- Kiểm soát archive depth và decompression ratio.
- Authorization theo owner/tenant.
- TTL và cleanup cho temporary file.

### 18.2. CWE-434

CWE-434 phù hợp khi upload cho phép file type nguy hiểm không được hạn chế. Nếu vấn đề là path traversal, parser bug hoặc malware handling, mapping thêm weakness tương ứng thay vì chỉ gán CWE-434.

### 18.3. Import workflow

Không import trực tiếp vào production state trước khi validate schema, owner, authorization và business rule. Có staging, preview, approval và rollback cho thao tác ảnh hưởng lớn.

## 19. Trust boundary và third-party design

Third-party integration tạo một miền trust mới. Thiết kế cần xác định data scope, identity, purpose, failure behavior và quyền của đối tác.

### 19.1. Webhook

Xác minh signature, timestamp, replay protection và sender identity. Không tin payload chỉ vì request đến từ IP quen thuộc.

### 19.2. API credential

Mỗi integration có credential riêng, scope hẹp, rotation và owner. Không dùng shared key giữa nhiều partner hoặc environment.

### 19.3. Data sharing

Chỉ gửi field cần thiết. Xác định recipient, region, retention, onward transfer, deletion và audit.

### 19.4. Dependency failure

Thiết kế timeout, retry, circuit breaker, idempotency và fallback. Không để fallback bypass authentication hoặc gửi dữ liệu tới endpoint không được phê duyệt.

### 19.5. Mapping

Nếu root cause là không xác minh authenticity, xem CWE-345. Nếu trust origin bị kiểm tra sai, xem CWE-346. Nếu flow tạo SSRF hoặc injection, mapping theo weakness chuyên biệt đó.

## 20. Privacy và data protection by design

Privacy cần được đưa vào yêu cầu và kiến trúc từ đầu.

### 20.1. Data minimization

Chỉ thu thập và chia sẻ field cần thiết. Không lưu dữ liệu “có thể sẽ cần” nếu chưa có purpose và retention.

### 20.2. Purpose limitation

Mỗi consumer cần mục đích hợp lệ và quyền tương ứng. Không tái sử dụng dữ liệu cho mục đích mới chỉ vì đã có sẵn.

### 20.3. Retention và deletion

Thiết kế deletion propagation qua primary store, cache, queue, search index, analytics, backup và processor. Xác định legal hold và exception.

### 20.4. Privacy threat

Đánh giá inference, linkage, re-identification, excessive collection và unexpected sharing. Aggregate data vẫn có thể nhạy cảm nếu nhóm quá nhỏ.

### 20.5. Mapping

Insecure privacy design có thể liên quan CWE-657 hoặc weakness cụ thể về access, exposure, retention hay authentication. Chọn theo root cause; không tự tạo CWE mapping không có trong catalog.

## 21. Resilience và graceful degradation

Thiết kế an toàn phải xác định behavior khi dependency lỗi, chậm, mất kết nối hoặc trả dữ liệu không đáng tin.

### 21.1. Dependency timeout

Đặt timeout và deadline. Không để request chờ vô hạn hoặc giữ connection/worker không giới hạn.

### 21.2. Circuit breaker và backpressure

Ngăn một dependency lỗi làm sụp toàn hệ thống. Giới hạn queue, concurrency và retry.

### 21.3. Fallback policy

Fallback phải giữ security invariant. Không dùng cached authorization quá hạn hoặc dữ liệu stale để cho phép hành động nhạy cảm.

### 21.4. Recovery

Xác định backup, restore, failover, key recovery và owner. Kiểm thử khôi phục trong môi trường kiểm soát.

### 21.5. Mapping

Resource exhaustion có thể liên quan CWE-770 hoặc CWE-799. Chọn theo việc thiếu giới hạn tài nguyên hay thiếu kiểm soát tần suất tương tác.

## 22. Observability, audit và accountability

Thiết kế cần có khả năng giải thích ai đã làm gì, trên resource nào, bằng quyền nào và kết quả ra sao.

### 22.1. Audit event

Ghi principal, action, resource, tenant, decision, reason, correlation ID và timestamp cho hoạt động nhạy cảm.

### 22.2. Không log secret

Audit metadata không nên chứa password, token, private key hoặc raw payload không cần thiết.

### 22.3. Tamper resistance

Audit nên được chuyển tới nơi lưu trữ có quyền và retention độc lập với workload được giám sát.

### 22.4. Detection requirement

Định nghĩa alert cho:
- Privilege escalation hoặc role change.
- Bulk export và unusual access.
- Workflow transition bất thường.
- Rate/quota vượt ngưỡng.
- Ownership/tenant change.
- Break-glass activation.
- Security control bị tắt.
- Recovery hoặc credential reset bất thường.

### 22.5. Accountability

Mỗi control có owner, runbook, SLA xử lý và escalation path. Alert không có người nhận hoặc không có action là control chưa hoàn chỉnh.

## 23. Common design anti-patterns

- **Security by obscurity:** dựa vào URL khó đoán hoặc hidden button thay authorization.
- **Trust by network location:** coi mọi traffic nội bộ là đáng tin.
- **Client-side security:** chỉ kiểm tra quyền ở browser/mobile.
- **Shared administrator:** dùng một tài khoản admin cho nhiều người và service.
- **Unlimited operation:** không quota cho export, search, upload hoặc expensive job.
- **Implicit workflow:** dựa vào thứ tự UI thay state transition phía server.
- **Fail open:** cho phép hành động khi policy/identity service lỗi.
- **Over-broad integration:** một token có quyền trên nhiều tenant hoặc nhiều service.
- **Mutable ownership:** client có thể đổi owner/tenant bằng update thông thường.
- **Unbounded retry:** retry vô hạn tạo amplification.
- **Hidden approval:** không có audit hoặc approver độc lập.
- **Unowned control:** không có owner hoặc lịch review cho security requirement.

### 23.1. Vì sao anti-pattern khó phát hiện?

Happy path vẫn hoạt động. Test chức năng thường xác minh user hợp lệ làm được việc, nhưng không kiểm tra actor khác, trạng thái sai, replay, concurrency, failure và abuse case.

## 24. Security architecture pattern và guardrail

Pattern giúp tái sử dụng quyết định an toàn, nhưng cần phù hợp với context.

### 24.1. Reference architecture

Cung cấp pattern đã được review cho authentication, authorization, secret management, logging, API, data store, network và deployment.

### 24.2. Secure defaults

Template, module và service scaffold nên bật control an toàn mặc định. Developer cần có đường đi rõ để dùng pattern đã được phê duyệt.

### 24.3. Guardrail

Policy-as-code, admission control, schema validation và deployment gate có thể ngăn cấu hình lệch baseline.

### 24.4. Golden path

Cung cấp cách triển khai dễ dùng, có security control tích hợp, tài liệu và owner. Nếu đường an toàn quá khó, nhóm có thể tạo workaround không kiểm soát.

### 24.5. Exception

Exception cần lý do, scope, owner, approver, expiry, compensating control và review. Không để exception thành default mới.

## 25. Mapping matrix cho insecure design

Bảng này là điểm bắt đầu. CWE chính thức phải được chọn theo catalog version và evidence của root cause.

| Design weakness | CWE gợi ý | Evidence cần tìm | Hướng remediation |
|---|---|---|---|
| Nguyên tắc thiết kế an toàn bị vi phạm | CWE-657 | Design decision và invariant thiếu | Security requirement, threat model |
| Business rule sai | CWE-840 | Quy tắc nghiệp vụ cho phép abuse | Invariant và server-side rule |
| Workflow bỏ qua/lặp bước | CWE-841 | Transition không kiểm tra state | State machine, atomic transition |
| Không giới hạn tần suất | CWE-799 | Endpoint/actor không có interaction control | Rate limit, quota, abuse detection |
| Không giới hạn tài nguyên | CWE-770 | Allocation/queue/job không có budget | Resource budget, backpressure |
| Thiếu compartmentalization | CWE-653 | Shared trust/identity/resource quá rộng | Isolation, separate identity |
| Access control không phù hợp | CWE-284 | Policy/scope không đúng | Authorization model |
| Thiếu authorization | CWE-862 | Sensitive action không check permission | Server-side authorization |
| Authorization sai | CWE-863 | Decision dùng sai context/relationship | Policy test, deny-by-default |
| Object key bypass | CWE-639 | User-controlled key truy cập object khác | Object-level authorization |
| Privilege management sai | CWE-269 | Role/permission lifecycle sai | JIT, role review, SoD |
| Quyền runtime dư | CWE-250 | Process identity có quyền không cần | Least privilege |
| Critical function thiếu authentication | CWE-306 | Sensitive function không xác thực | Strong authentication |
| Insecure default | CWE-1188 | Default resource/config yếu | Secure initialization |
| Protection mechanism failure | CWE-693 | Control không đạt mục tiêu | Defense in depth, validation |
| CSRF | CWE-352 | Browser credential bị lợi dụng | CSRF protection, origin policy |
| UI framing/clickjacking | CWE-1021 | UI có thể bị frame/overlay | Frame policy, confirmation |
| Dangerous file upload | CWE-434 | File type không giới hạn | Allowlist, quarantine, sandbox |
| Authenticity không được xác minh | CWE-345 | Sender/data origin không được verify | Signature, authenticated channel |
| Client-side enforcement | CWE-602 | Server dựa vào client check | Server-side enforcement |
| Origin validation | CWE-346 | Trust origin sai | Strict origin validation |

### 25.1. Ví dụ mapping

**Finding A:** người dùng có thể gửi request hoàn tiền nhiều lần dù UI chỉ hiển thị một lần. Nếu business rule và workflow không bảo đảm one-time transition, xem CWE-840/CWE-841; nếu endpoint thiếu authorization độc lập, ghi thêm CWE tương ứng.

**Finding B:** endpoint export không có quota theo tenant và có thể tạo job vô hạn. Xem CWE-799 hoặc CWE-770 theo root cause.

**Finding C:** nhiều microservice dùng cùng một identity có quyền đọc mọi tenant. Xem CWE-653 và privilege weakness phù hợp; mô tả rõ shared identity và blast radius.

**Finding D:** backend tin owner_id từ request để quyết định quyền object. Xem CWE-639 hoặc CWE-863 theo behavior đã chứng minh.

**Finding E:** hệ thống khởi tạo admin endpoint public với default credential. Mapping có thể gồm CWE-1188 và weakness authentication/credential cụ thể nếu evidence xác nhận.

## 26. Risk prioritization cho design finding

Đánh giá rủi ro theo:
- Asset và data classification.
- Attacker capability và access prerequisite.
- Exposure qua Internet, partner, internal hoặc privileged path.
- Mức quyền của process/identity.
- Số tenant, user và service có thể bị ảnh hưởng.
- Khả năng lạm dụng lặp lại hoặc tự động hóa.
- Khả năng phát hiện và thời gian containment.
- Dependency và blast radius.
- Cost, safety và business impact.
- Compensating control hiện có.

### 26.1. Risk không chỉ là technical severity

Một lỗi workflow trong payout hoặc account recovery có thể có tác động nghiệp vụ lớn dù không có code execution. Ngược lại, một design concern không có attack path hoặc impact rõ cần được ghi nhận với uncertainty thay vì phóng đại.

### 26.2. Residual risk

Sau remediation, ghi phần rủi ro còn lại, owner chấp nhận, expiry và monitoring. Không coi việc thêm một control là bằng chứng toàn bộ risk đã biến mất.

## 27. Verification và test strategy

Design weakness cần được kiểm tra ở cả requirement, architecture và runtime.

### 27.1. Requirement review

Kiểm tra security invariant có rõ, measurable và có owner không. Tìm requirement mâu thuẫn hoặc giả định không được xác minh.

### 27.2. Architecture review

Review DFD, trust boundary, identity, data store, dependency, failure path và administrative path.

### 27.3. Abuse-case test

Viết test cho:
- Actor sai hoặc tenant sai.
- Request sai thứ tự.
- Replay và duplicate.
- Concurrent action.
- Missing/expired approval.
- Dependency timeout/failure.
- Quota và resource boundary.
- Recovery và break-glass.
- Transfer/decommission.
- Rollback và partial failure.

### 27.4. Property-based test

Kiểm tra invariant qua nhiều input/state, ví dụ tổng refund không vượt tổng payment hoặc tenant A không đọc được object của tenant B.

### 27.5. Chaos/failure test

Trong môi trường được phê duyệt, mô phỏng dependency chậm hoặc unavailable để xác minh fail-safe, retry budget và graceful degradation.

### 27.6. Regression

Mỗi finding cần test chứng minh hành vi sai trước fix và behavior an toàn sau fix, dùng fixture và evidence đã redact.

## 28. Remediation workflow

### Bước 1: Mô tả abuse case

Nêu actor, asset, precondition, action và tác động. Tránh mô tả mơ hồ như “thiếu bảo mật”.

### Bước 2: Xác định root cause

Tách requirement, design decision, implementation, configuration và operation.

### Bước 3: Chọn CWE

Chọn weakness cụ thể nhất. Ghi CWE-657 hoặc CWE-840 như mapping rộng chỉ khi phù hợp và không thay thế weakness chuyên biệt.

### Bước 4: Định nghĩa invariant mới

Viết điều kiện phải luôn đúng, actor nào được làm gì, trong state nào và dưới giới hạn nào.

### Bước 5: Chọn control placement

Enforce tại resource owner/service boundary; không chỉ UI hoặc gateway. Thêm identity, policy, quota, isolation hoặc state machine tùy root cause.

### Bước 6: Thiết kế failure behavior

Xác định timeout, retry, rollback, partial failure, audit và safe fallback.

### Bước 7: Thêm test

Positive, negative, boundary, concurrency, replay và failure tests.

### Bước 8: Triển khai và theo dõi

Deploy theo rollout có kiểm soát. Theo dõi metric, audit, alert và user impact.

### Bước 9: Cập nhật tài liệu

Cập nhật architecture, threat model, CWE mapping, runbook, owner và review date.

## 29. Ví dụ thực tế: phê duyệt hoàn tiền

Một nền tảng thương mại điện tử cho phép nhân viên support yêu cầu hoàn tiền. Thiết kế ban đầu chỉ ẩn nút refund sau khi hoàn tất và frontend disable nút khi đã gửi request.

Abuse case:
- Nhân viên gửi nhiều request song song.
- Client gửi request trực tiếp sau khi UI đã ẩn nút.
- Request được replay sau timeout.
- Người tạo refund tự phê duyệt.
- Refund được thực hiện khi order đã bị chargeback.
- Một tenant thao tác trên order của tenant khác.

Thiết kế lại:
1. Server xác thực principal và tenant context.
2. Server tải order và payment state từ nguồn tin cậy.
3. Policy kiểm tra role, ownership, amount và business purpose.
4. State machine chỉ cho phép transition từ trạng thái eligible.
5. Refund request có unique idempotency key.
6. Approval cần principal độc lập theo threshold.
7. Database transaction/constraint ngăn duplicate refund.
8. Payment service có credential và scope riêng.
9. Audit ghi requester, approver, order, amount và result.
10. Rate/quota giới hạn theo user, tenant và payment account.
11. Failure path có reconciliation job và không tự retry vô hạn.
12. Alert khi refund volume hoặc pattern vượt baseline.

Mapping:
- CWE-840 nếu business rule cho phép hành vi refund không hợp lệ.
- CWE-841 nếu workflow không enforce đúng transition/approval.
- CWE-799 nếu thiếu kiểm soát tần suất.
- CWE-639/CWE-862/CWE-863 nếu object-level authorization sai hoặc thiếu.
- Chỉ ghi những CWE có evidence độc lập.

## 30. Ví dụ thực tế: tenant isolation cho SaaS

Một SaaS lưu document của nhiều tenant trong cùng database. API nhận document ID và backend query record theo ID. Thiết kế chưa quy định tenant check ở mọi consumer.

Abuse case:
- User tenant A thay document ID bằng ID của tenant B.
- Background export worker đọc document theo ID mà không có tenant context.
- Cache key chỉ dùng document ID.
- Admin support có quyền đọc mọi tenant mà không cần just-in-time approval.

Thiết kế lại:
1. Tenant context lấy từ authenticated identity.
2. Query luôn kết hợp document ID và tenant ID đã xác minh.
3. Cache key chứa tenant scope và resource ID.
4. Queue message có tenant context đã ký/xác minh và worker re-authorize.
5. Export job dùng workload identity riêng và scope tenant.
6. Support access dùng just-in-time privilege, approval và audit.
7. Test negative case giữa tenant A/B.
8. Monitoring phát hiện cross-tenant access denial và bulk export.

Mapping:
- CWE-653 nếu thiếu compartmentalization là design weakness.
- CWE-639 nếu user-controlled key cho phép bypass authorization.
- CWE-862 hoặc CWE-863 nếu authorization thiếu hoặc sai.
- CWE-284 có thể dùng ở mức rộng khi policy access control không phù hợp.

## 31. Monitoring và detection cho design weakness

Một số design weakness không thể phát hiện chỉ bằng signature. Monitoring cần quan sát business invariant và hành vi.

### 31.1. Tín hiệu cần theo dõi

- Workflow transition bất thường hoặc không hợp lệ.
- Duplicate transaction/refund/payout.
- Approval do cùng actor tạo và duyệt.
- Request vượt rate, quota hoặc concurrency.
- Bulk export và cross-tenant denial.
- Privilege grant, owner transfer hoặc break-glass.
- Recovery attempt và factor reset bất thường.
- Resource allocation, queue depth và retry tăng.
- Security control bị tắt hoặc fallback activated.
- Unowned resource hoặc exception quá hạn.

### 31.2. Business metric và security metric

Theo dõi cả metric nghiệp vụ và bảo mật. Ví dụ số refund thành công cần đối chiếu với số order eligible; số account recovery cần đối chiếu với baseline và risk signal.

### 31.3. Alert có owner

Mỗi alert cần severity, threshold, destination, owner, runbook, response SLA và escalation. Alert không có người nhận không tạo ra khả năng xử lý.

### 31.4. Không log dữ liệu nhạy cảm

Ghi event ID, actor, resource, state transition, decision và timestamp. Tránh lưu raw payload, password hoặc token trong monitoring.

## 32. Incident response khi insecure design bị lạm dụng

Khi phát hiện business workflow hoặc architecture bị khai thác:

### Bước 1: Xác định scope

Ghi system, workflow, actor, resource, tenant, state, time window, version và dependency.

### Bước 2: Bảo toàn evidence

Thu thập audit, transaction log, request ID, state history, approval record, deployment change và identity event. Giữ integrity và access control cho evidence.

### Bước 3: Containment

Theo incident commander:
- Tạm dừng action hoặc workflow bị lạm dụng.
- Thu hẹp role, token hoặc service identity liên quan.
- Giới hạn rate, quota hoặc egress.
- Cô lập integration hoặc endpoint bị ảnh hưởng.
- Bảo toàn dữ liệu cần điều tra.
- Không áp dụng workaround làm suy yếu invariant khác.

### Bước 4: Đánh giá tác động

Xác định tài nguyên, dữ liệu, giao dịch, tenant và user bị ảnh hưởng. Phân biệt action đã được thử, action thành công và tác động thực tế.

### Bước 5: Khắc phục thiết kế

Bổ sung requirement, state transition, authorization, quota, isolation hoặc recovery control. Sửa code/config cần thiết để enforce thiết kế.

### Bước 6: Phục hồi

Kiểm tra data integrity, reconcile transaction, thu hồi credential, chạy regression và theo dõi behavior sau rollout.

### Bước 7: Rút kinh nghiệm

Cập nhật threat model, CWE mapping, architecture pattern, test suite, monitoring và owner remediation.

## 33. Checklist rà soát insecure design

- [ ] Asset, actor, business purpose và trust boundary được xác định.
- [ ] Security requirement có thể kiểm tra và có owner.
- [ ] Abuse case được viết cho chức năng nhạy cảm.
- [ ] Business invariant được định nghĩa ở server side.
- [ ] Workflow có state machine và transition guard.
- [ ] Replay, duplicate và concurrency được xử lý.
- [ ] Requester/approver separation được enforce khi cần.
- [ ] Object-level authorization được kiểm tra trên từng resource.
- [ ] Tenant context lấy từ identity đã xác minh.
- [ ] User-controlled key không thể vượt quyền object.
- [ ] Privilege và service identity theo least privilege.
- [ ] Shared resource/credential có compartmentalization phù hợp.
- [ ] Rate limit, quota, timeout và resource budget được thiết kế.
- [ ] Retry, queue và backpressure có giới hạn.
- [ ] Default an toàn và fail closed cho thao tác nhạy cảm.
- [ ] Authentication và account recovery có threat model riêng.
- [ ] Admin, support và break-glass có approval, expiry và audit.
- [ ] File upload/import có allowlist, quarantine và sandbox.
- [ ] Third-party/webhook xác minh sender, signature và replay.
- [ ] Data minimization, retention và deletion được thiết kế.
- [ ] Failure/fallback không bypass security invariant.
- [ ] Audit đủ để truy vết action, actor, state và resource.
- [ ] Monitoring bao phủ business abuse và security invariant.
- [ ] CWE mapping dựa trên root cause và evidence.
- [ ] Related CWE chỉ được thêm khi có weakness độc lập.
- [ ] Test bao gồm positive, negative, boundary, replay và concurrency.
- [ ] Regression test chứng minh remediation.
- [ ] Exception có owner, scope, expiry và compensating control.
- [ ] Threat model và architecture được cập nhật khi hệ thống thay đổi.
- [ ] Incident response có runbook và escalation owner.

## 34. Kết luận

Insecure design xuất hiện khi yêu cầu, mô hình nghiệp vụ, kiến trúc hoặc trust boundary không ngăn được hành vi lạm dụng. Vì vậy, review cần đi từ asset, actor và abuse case tới invariant, workflow, authorization, resource limit, isolation, recovery và failure behavior.

CWE-657 giúp mô tả vi phạm nguyên tắc thiết kế an toàn; CWE-840 và CWE-841 hữu ích cho business logic và workflow. Các weakness chuyên biệt như CWE-799, CWE-770, CWE-653, CWE-862, CWE-863 và CWE-639 giúp chỉ rõ cơ chế sai. Mapping phải dựa trên root cause và evidence, không dựa vào tên finding hoặc hậu quả suy đoán.

Thiết kế an toàn cần requirement đo được, control được enforce ở server/resource owner, default an toàn, least privilege, quota, audit và regression test. Threat modeling và abuse-case review nên được cập nhật khi có service, integration, tenant, data flow hoặc business rule mới. Mỗi control cần owner và cách xác minh để duy trì hiệu lực trong suốt vòng đời hệ thống.

## Thuật ngữ cần nhớ

- **Insecure design:** thiếu sót ở yêu cầu, kiến trúc hoặc mô hình khiến hệ thống cho phép hành vi không an toàn.
- **Security requirement:** yêu cầu bảo mật có thể kiểm tra.
- **Design invariant:** điều kiện bảo mật phải luôn đúng.
- **Abuse case:** mô tả cách một actor lạm dụng chức năng.
- **Threat modeling:** phương pháp xác định threat, boundary và control.
- **CWE:** Common Weakness Enumeration, hệ thống phân loại weakness.
- **CWE-657:** Violation of Secure Design Principles.
- **CWE-840:** Business Logic Errors.
- **CWE-841:** Improper Enforcement of Behavioral Workflow.
- **CWE-799:** Improper Control of Interaction Frequency.
- **CWE-770:** Allocation of Resources Without Limits or Throttling.
- **CWE-653:** Insufficient Compartmentalization.
- **CWE-862:** Missing Authorization.
- **CWE-863:** Incorrect Authorization.
- **CWE-639:** Authorization Bypass Through User-Controlled Key.
- **CWE-269:** Improper Privilege Management.
- **CWE-250:** Execution with Unnecessary Privileges.
- **CWE-1188:** Initialization of Resource with Insecure Default.
- **Fail closed:** từ chối thao tác khi không xác minh được điều kiện bảo mật.
- **Separation of duties:** tách trách nhiệm để một actor không tự thực hiện mọi bước nhạy cảm.
- **Blast radius:** phạm vi thiệt hại khi một thành phần hoặc identity bị compromise.
- **Compartmentalization:** phân tách resource, identity hoặc trust domain để giới hạn lan rộng.
- **Idempotency:** bảo đảm thao tác lặp không tạo side effect ngoài dự kiến.
- **Least privilege:** chỉ cấp quyền tối thiểu cần thiết.

