# Authorization matrix test

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích authorization matrix test và phân biệt nó với kiểm thử authentication hoặc kiểm tra một role đơn lẻ.
- Xây dựng ma trận theo principal, role, action, resource, tenant, context và expected decision.
- Xác định allow case và deny case cho quyền đọc, ghi, export, approve, delete và quản trị.
- Kiểm thử vertical escalation, horizontal access, cross-tenant access và field-level permission.
- Bao phủ route, method, API version, nested resource, GraphQL resolver và asynchronous job.
- Kiểm tra RBAC, ABAC, delegated access, policy inheritance và fail-closed behavior.
- Tạo test fixture an toàn, ổn định và có thể tái sử dụng.
- Tự động hóa matrix test trong CI/CD và theo dõi policy drift.
- Đo coverage, phát hiện test yếu và báo cáo finding có evidence.
- Retest authorization sau khi thay đổi identity, role, resource model hoặc route.

## 1. Authorization matrix test là gì?

**Authorization matrix test** là phương pháp kiểm thử quyền truy cập bằng cách tổ chức các tổ hợp principal, action, resource và context thành một ma trận với kết quả mong đợi rõ ràng. Mỗi ô biểu diễn một quyết định allow hoặc deny, đôi khi là yêu cầu step-up authentication, approval hoặc điều kiện bổ sung.

Ma trận giúp xác minh rằng người hoặc workload chỉ thực hiện được hành động nằm trong phạm vi được cấp. Nó đặc biệt hữu ích với hệ thống có nhiều role, tenant, resource ownership, API version và privileged workflow. Thay vì kiểm thử một endpoint với một tài khoản administrator, matrix test kiểm tra cả trường hợp được phép và trường hợp phải bị từ chối.

Authorization matrix test là một phần của **validation và testing attack surface** vì nhiều lỗ hổng access control xuất hiện tại ranh giới giữa role, object, tenant và action. Một route có thể xác thực đúng nhưng vẫn cho phép user đọc dữ liệu của người khác hoặc thực hiện action vượt quyền.

### 1.1. Authentication và authorization

Authentication xác minh principal là ai. Authorization quyết định principal đó được làm gì trên resource nào trong context nào. Matrix test tập trung vào quyết định thứ hai nhưng cần fixture identity hợp lệ để kiểm tra chính xác.

### 1.2. Vì sao cần ma trận?

Một hệ thống có thể có hàng chục role, hàng trăm route và nhiều loại resource. Nếu chỉ kiểm tra theo từng role hoặc từng endpoint, các tổ hợp quan trọng dễ bị bỏ sót. Ma trận làm rõ quyền mong đợi, hỗ trợ review policy và tạo test tự động.

### 1.3. Matrix là đặc tả có thể kiểm thử

Ma trận cần được thống nhất với product owner, service owner và security owner. Nếu policy chưa rõ, test không thể tự suy đoán quyền nghiệp vụ. Ghi rõ expected decision và rationale trước khi chạy test.

## 2. Phạm vi và mục tiêu kiểm thử

Authorization matrix test cần bao phủ quyền ở nhiều lớp.

### 2.1. Lớp cần kiểm tra

- UI visibility và client-side control.
- API route, method và version.
- Service/business layer.
- Object/resource ownership.
- Tenant/project/environment boundary.
- Database row/field access.
- File/object storage và export.
- Queue, job và asynchronous operation.
- Admin, support và break-glass workflow.
- Service-to-service và delegated identity.

### 2.2. Mục tiêu

- Xác nhận quyền hợp lệ hoạt động.
- Xác nhận quyền không hợp lệ bị từ chối.
- Phát hiện quyền dư hoặc role combination nguy hiểm.
- Phát hiện IDOR/BOLA và cross-tenant access.
- Phát hiện route/method/version không được bảo vệ.
- Xác minh policy được enforce ở destination.
- Bảo đảm error, audit và monitoring phù hợp.

### 2.3. Phạm vi test

Ghi application, environment, tenant, principal, resource fixture, route và giới hạn tác động. Dùng test account và dữ liệu giả; không truy cập dữ liệu thật của tenant khác hoặc thực hiện destructive action trên production ngoài phạm vi được phê duyệt.

## 3. Mô hình authorization decision

Một quyết định quyền cần có đủ ngữ cảnh để test có ý nghĩa.

### 3.1. Decision tuple

Có thể mô tả một test case bằng:

- Principal: user/service/workload.
- Action: operation cần thực hiện.
- Resource: object hoặc collection.
- Scope: tenant/project/environment.
- Context: time, device, network, MFA, ticket hoặc job.
- Expected decision: allow, deny hoặc step-up/approval.
- Rationale: policy hoặc business rule áp dụng.

### 3.2. Ví dụ

Một tenant operator có thể xem hồ sơ trong tenant mình nhưng không được export dữ liệu nhạy cảm nếu chưa có approval. Test case cần xác định principal, action view/export, resource thuộc tenant nào, approval context và expected result.

### 3.3. Decision point

Xác định nơi authorization được thực thi: gateway, middleware, policy engine, service layer, database row-level policy hoặc destination API. Nếu nhiều lớp cùng quyết định, test cần xác minh kết quả cuối và các bypass path.

### 3.4. Deny semantics

Deny cần được thể hiện nhất quán. Có thể dùng 403, 404 để tránh resource enumeration hoặc trạng thái domain-specific. Test nên kiểm tra cả status, body, side effect và audit event, không chỉ status code.

## 4. Các chiều của authorization matrix

Một ma trận thực tế thường có nhiều chiều.

| Chiều | Ví dụ | Câu hỏi |
|---|---|---|
| Principal | Anonymous, user, operator, admin, service | Ai đang gọi? |
| Role/permission | Reader, editor, approver, security admin | Được cấp quyền nào? |
| Action | Read, update, export, delete, grant-role | Muốn làm gì? |
| Resource | Own object, same tenant, other tenant | Tác động lên cái gì? |
| Scope | Tenant, project, region, environment | Phạm vi nào? |
| Context | MFA, ticket, time, device, network | Điều kiện nào phải đúng? |
| State | Draft, approved, locked, deleted | Resource đang ở trạng thái nào? |
| Path | Route, method, version, resolver | Đi qua đường nào? |

### 4.1. Không tạo tích Descartes không cần thiết

Không cần test mọi tổ hợp có thể nếu nhiều tổ hợp không có ý nghĩa. Dùng risk-based selection, equivalence class và pairwise coverage, nhưng luôn giữ các case quan trọng như cross-tenant, privilege escalation và destructive action.

### 4.2. Tách policy khỏi implementation

Ma trận mô tả quyền nghiệp vụ mong đợi. Implementation có thể dùng RBAC, ABAC hoặc policy engine khác. Không tạo expected result chỉ bằng cách sao chép logic hiện tại vì có thể lặp lại cùng lỗi.

## 5. Principal catalog và test identity

Principal phải đại diện đúng loại caller trong hệ thống.

### 5.1. Human principal

- Anonymous visitor.
- Regular user.
- Resource owner.
- Tenant member.
- Tenant operator.
- Support agent.
- Approver.
- Security administrator.
- Break-glass operator.

### 5.2. Workload principal

- Service identity.
- Scheduled job.
- CI/CD runner.
- Queue consumer.
- Integration partner.
- Device/agent.
- Vendor support identity.

### 5.3. Test identity isolation

Mỗi test principal cần identity riêng, scope và credential fixture rõ. Không dùng tài khoản admin chung cho mọi test. Credential test phải được quản lý và không được dùng cho production.

### 5.4. Identity attributes

Với ABAC, chuẩn bị attribute như team, tenant, employment status, device posture, MFA strength và ticket. Kiểm tra cả missing, stale và untrusted attribute.

## 6. Role và permission catalog

Role cần được phân loại theo nhiệm vụ và quyền hiệu lực.

### 6.1. Role inventory

Ghi role, owner, purpose, inherited permission, resource scope và environment. Xác định role có thể kết hợp với nhau tạo privilege cao hơn không.

### 6.2. Permission catalog

Liệt kê permission nguyên tử như view-profile, update-profile, export-data, approve-change, rotate-key, grant-role và delete-resource. Tránh chỉ dùng nhãn admin/user.

### 6.3. Role composition

Test principal có nhiều role cùng lúc. Một user có thể không có quyền nguy hiểm trong từng role riêng lẻ nhưng có quyền đó khi role được kết hợp.

### 6.4. Unknown role

Principal không có role, role đã disable hoặc claim không hợp lệ phải bị từ chối theo deny-by-default. Không fallback sang role mặc định rộng.

## 7. Action catalog và mức tác động

Action phải mô tả chính xác thao tác nghiệp vụ.

### 7.1. Nhóm action

- Read/view/list/search.
- Create/update/submit.
- Approve/reject/execute.
- Export/download/share.
- Delete/archive/purge.
- Grant/revoke permission.
- Impersonate/delegate.
- Deploy/rollback/configure.
- Rotate/revoke secret/key.

### 7.2. Action-specific permission

Quyền đọc không tự động bao gồm export. Quyền update không tự động bao gồm grant-role. Quyền approve không tự động bao gồm execute nếu separation of duties được yêu cầu.

### 7.3. Side effect

Test cần xác minh request bị deny không tạo side effect như ghi database, tạo job, gửi message, thay đổi cache hoặc phát hành signed URL.

### 7.4. Bulk action

Bulk update/export/delete cần kiểm tra quyền trên từng target hoặc tập target được authorize. Không chỉ kiểm tra quyền trên endpoint.

## 8. Resource và ownership matrix

Resource scope là một trong những chiều dễ bị bỏ sót nhất.

### 8.1. Resource class

- Resource do chính user sở hữu.
- Resource được chia sẻ với user.
- Resource trong cùng tenant.
- Resource thuộc tenant khác.
- Resource public.
- Resource system/admin.
- Resource đã archived/deleted/locked.

### 8.2. Ownership

Xác định owner và parent relationship phía server. Không tin owner ID hoặc tenant ID do client gửi.

### 8.3. Nested resource

Nếu endpoint thao tác trên child object, kiểm tra quyền trên cả parent và child. Một child ID hợp lệ không có nghĩa caller có quyền qua parent resource.

### 8.4. Collection access

Quyền đọc một object không đồng nghĩa quyền list collection. Test search, pagination, filter, count và export để tránh lộ metadata của object ngoài scope.

## 9. Context và condition matrix

ABAC và conditional access cần test các điều kiện ngoài role.

### 9.1. Context dimensions

- MFA/step-up state.
- Session age và authentication assurance.
- Device posture hoặc managed device.
- Network zone/IP class.
- Time window và maintenance window.
- Ticket/change/incident reference.
- Resource state và data classification.
- Risk signal hoặc approval status.

### 9.2. Missing attribute

Nếu attribute bắt buộc bị thiếu hoặc không xác minh được, quyết định phải theo policy rõ ràng, thường là deny hoặc require step-up. Không giả định missing attribute là trusted.

### 9.3. Stale attribute

Kiểm tra role hoặc tenant context sau khi membership bị thu hồi. Token/cache cũ không nên giữ quyền lâu hơn policy cho phép.

### 9.4. Context tampering

Không tin header hoặc body do client tự khai như X-Role, tenant, device-trusted hay approval=true. Test giả mạo attribute để xác nhận server dùng nguồn đáng tin.

## 10. Xây dựng authorization matrix

Một quy trình nhất quán giúp ma trận có thể review và tự động hóa.

### 10.1. Các bước

1. Inventory route, resolver, service action và resource type.
2. Thu thập role/permission và business rule được phê duyệt.
3. Xác định principal và resource fixture.
4. Liệt kê action và context quan trọng.
5. Ghi expected allow/deny/step-up.
6. Ghi rationale và policy reference.
7. Chọn test case theo risk và coverage.
8. Tự động hóa và chạy trong CI/staging.
9. Review finding và cập nhật matrix khi policy thay đổi.

### 10.2. Matrix template

| Principal | Action | Resource scope | Context | Expected |
|---|---|---|---|---|
| Anonymous | Read | Public resource | None | Allow |
| Anonymous | Read | Private resource | None | Deny |
| User A | Read | Own resource | Valid session | Allow |
| User A | Read | User B resource | Valid session | Deny |
| Tenant operator A | Export | Tenant A data | No approval | Deny/Step-up |
| Tenant operator A | Export | Tenant A data | Approved ticket | Allow |
| Service X | Write | Assigned resource | Valid workload identity | Allow |
| Service X | Write | Other tenant | Same token | Deny |

Ma trận này là ví dụ. Expected decision thực tế phải đến từ policy và business owner của hệ thống.

### 10.3. Stable test ID

Gán ID cho từng case và liên kết với route, policy, finding và regression suite. Khi policy thay đổi, có thể xác định test nào cần cập nhật.

### 10.4. Versioning

Version hóa matrix cùng policy hoặc release. Lưu ai thay đổi expected result, lý do và approval. Không sửa expected result chỉ để làm test pass khi chưa xác minh policy.

## 11. Positive authorization test

Positive test xác minh principal hợp lệ thực hiện được đúng action trong scope.

### 11.1. Test allow

- Owner đọc resource của mình.
- Editor cập nhật field được phép.
- Approver phê duyệt request đủ điều kiện.
- Service identity ghi vào resource được giao.
- Operator thực hiện action trong tenant được phân công.

### 11.2. Verify side effect

Kiểm tra state change, audit event, downstream message và response. Một request trả 200 nhưng không thực hiện action có thể là functional bug; một request trả 403 sau khi đã ghi dữ liệu là authorization failure.

### 11.3. Positive boundary

Xác minh quyền chỉ hoạt động trong scope được phép. Ví dụ tenant operator A có thể update tenant A nhưng không thể update tenant B.

### 11.4. Least privilege expectation

Positive test không nên khuyến khích cấp quyền rộng chỉ để workflow chạy. Nếu action thành công nhờ admin role nhưng policy yêu cầu role hẹp, test cần phản ánh role đúng.

## 12. Negative authorization test

Negative test xác minh request ngoài quyền bị từ chối và không tạo side effect.

### 12.1. Test deny

- Anonymous gọi private route.
- User role thấp gọi privileged action.
- User đổi resource ID sang object không sở hữu.
- Service identity gọi action ngoài scope.
- Principal dùng tenant context không hợp lệ.
- Role đã revoke tiếp tục gọi API.
- Token sai audience hoặc issuer.

### 12.2. Deny response

Kiểm tra status, response body, error code, timing và thông tin bị lộ. 404 có thể được dùng để tránh resource enumeration nhưng cần nhất quán.

### 12.3. No side effect

Sau deny, xác minh database, queue, cache, file store, notification và audit state không có thay đổi nghiệp vụ ngoài event ghi nhận request bị từ chối.

### 12.4. Fail closed

Khi policy engine timeout, identity lookup lỗi hoặc approval service unavailable, privileged action phải deny hoặc pending theo policy. Không fallback allow.

## 13. Vertical và horizontal privilege escalation

### 13.1. Vertical escalation

User role thấp cố thực hiện action của role cao. Test thay role claim, endpoint, method, parameter hoặc hidden UI control. Server phải kiểm tra permission phía backend.

### 13.2. Horizontal access

User cùng role truy cập object của user khác. Test thay object ID, nested ID, parent ID và query filter.

### 13.3. Privilege chaining

Test các action kết hợp như create API key + assign role, export + share link hoặc update owner + approve. Một chuỗi thao tác có thể tạo quyền vượt mức dự kiến.

### 13.4. Role ceiling

Principal không được cấp role cao hơn quyền mà chính principal có thể grant. Test self-grant, grant-to-peer và role hierarchy.

## 14. Tenant isolation matrix

Multi-tenant system cần kiểm thử cross-tenant ở mọi data path.

### 14.1. Tenant pair

Tạo ít nhất hai tenant fixture có dữ liệu riêng, user và operator riêng. Bao gồm tenant có quan hệ parent/child nếu kiến trúc có hỗ trợ.

### 14.2. Tenant context

Kiểm tra tenant lấy từ token, server-side mapping hoặc request. Sửa tenant ID trong body/header/query không được thay đổi authority.

### 14.3. Bulk và search

Test list/search/export, aggregate, report, pagination và count để tránh lộ metadata tenant khác.

### 14.4. Async job

Job tạo trong tenant A không được chạy dưới context tenant B khi worker xử lý. Tenant context cần được xác minh tại thời điểm execution.

### 14.5. Shared resource

Với resource được chia sẻ, test đúng sharing policy, revoke behavior và access sau khi share hết hạn.

## 15. Field-level và relationship authorization

Một principal có thể được phép truy cập object nhưng không được phép thay đổi mọi field hoặc quan hệ.

### 15.1. Field permission

Test read/write theo field nhạy cảm như role, owner, tenant, approval state, security setting và credential metadata.

### 15.2. Mass assignment

Gửi field ngoài DTO allowlist và xác minh server không cập nhật field server-owned. Kiểm tra nested object và array item.

### 15.3. Relationship

Test add/remove member, transfer ownership, assign parent, attach file và change relationship. Kiểm tra quyền trên cả hai phía của quan hệ.

### 15.4. State transition

Một action có thể chỉ hợp lệ ở một trạng thái. Test draft→submit, submitted→approve, approved→execute và deleted→restore theo policy.

### 15.5. Concurrent update

Kiểm tra quyền không bị stale khi owner, tenant hoặc state thay đổi đồng thời. Dùng version/transaction hoặc revalidation phù hợp.

## 16. Route, method và API version coverage

Authorization có thể được áp dụng không đồng đều giữa route.

### 16.1. Route inventory

Map matrix tới HTTP method, path, controller/handler, API version và middleware. Đừng chỉ test route hiển thị trên frontend.

### 16.2. Method variation

Test GET, POST, PUT, PATCH, DELETE, HEAD, OPTIONS và method override theo contract. GET không nên tạo side effect.

### 16.3. Legacy route

Test version cũ, alias, internal route và deprecated endpoint. Policy mới cần được áp dụng hoặc route cũ phải bị tắt.

### 16.4. Path normalization

Kiểm tra slash, encoding, case và route rewrite để gateway và backend không diễn giải khác nhau.

### 16.5. Middleware order

Xác minh authentication và authorization chạy trước handler; exception/timeout phải fail closed.

## 17. API, GraphQL, RPC và asynchronous authorization

Mỗi interface có bề mặt authorization riêng.

### 17.1. REST/API

Test path/query/header/body và object scope. Đảm bảo route và method đều có policy.

### 17.2. GraphQL

Kiểm tra resolver-level authorization, nested field, alias, batch query và introspection policy. Không chỉ authorize root resolver rồi tin mọi field con.

### 17.3. RPC/service-to-service

Xác minh workload identity, audience, scope và action tại destination. Internal network không thay authorization.

### 17.4. Queue/job

Test producer permission, consumer identity, job owner, tenant context, retry và redrive. Người có quyền tạo job không mặc nhiên có quyền cancel hoặc xem output của mọi job.

### 17.5. Webhook/event

Kiểm tra producer identity, signature, replay, event type và resource scope. Payload không được tự cấp role hoặc tenant authority.

## 18. Session, token, cache và revocation

Quyền có thể tồn tại trong token hoặc cache sau khi policy thay đổi.

### 18.1. Token claims

Test issuer, audience, expiry, scope, subject và role claim. Không tin JWT chỉ vì decode thành công.

### 18.2. Revocation

Sau khi role bị thu hồi, test access token, refresh token, session và delegated token. Xác định thời gian tối đa quyền cũ còn hiệu lực.

### 18.3. Cache

Cache key cần bao gồm principal/tenant/scope khi phù hợp. Test cache không trả dữ liệu của user khác hoặc giữ quyền sau revoke.

### 18.4. Signed URL

Test expiry, object scope, method và revocation behavior. Link không được mở rộng quyền beyond original authorization.

### 18.5. Session assurance

Action nhạy cảm cần step-up hoặc reauthentication theo policy. Test session cũ, MFA thiếu và device/context không hợp lệ.

## 19. Test data và fixture management

Ma trận chỉ đáng tin khi test data và identity ổn định.

### 19.1. Fixture design

Chuẩn bị principal, tenant, resource owner, role, relationship, resource state và context rõ. Dùng synthetic data không chứa PII thật.

### 19.2. Isolation

Mỗi test cần dữ liệu độc lập hoặc cleanup idempotent. Tránh test chạy song song làm thay đổi quyền hoặc resource của test khác.

### 19.3. Lifecycle

Tạo fixture, cấp permission, chạy test, kiểm tra side effect và cleanup. Đảm bảo cleanup không xóa shared test resource.

### 19.4. Test secrets

Credential test được quản lý, scope hẹp và rotate. Không ghi token/password vào log hoặc report.

### 19.5. Environment parity

Staging cần có policy và middleware tương đương production. Ghi rõ khác biệt có thể ảnh hưởng kết quả.

## 20. Tự động hóa matrix test

Automation giúp matrix được chạy lặp lại sau mỗi thay đổi.

### 20.1. Data-driven tests

Lưu test case dưới dạng structured data với principal, action, resource, context và expected decision. Test runner thực thi cùng một logic cho nhiều tổ hợp.

### 20.2. Policy unit test

Kiểm thử policy decision độc lập bằng allow/deny fixture. Sau đó chạy integration test qua route/service để xác minh enforcement thực tế.

### 20.3. CI integration

Chạy subset quan trọng trên pull request và full matrix theo lịch/release. Chặn merge khi privileged hoặc tenant isolation test thất bại.

### 20.4. Flaky test

Tách phụ thuộc thời gian, eventual consistency và test data collision. Retry không được che lỗi authorization không ổn định.

### 20.5. Evidence

Lưu test ID, build, policy version, principal fixture, resource fixture, expected/actual result và correlation ID.

## 21. Coverage, pairwise và mutation testing

Không phải lúc nào cũng cần chạy toàn bộ tích Descartes của matrix.

### 21.1. Coverage dimensions

Theo dõi coverage của principal, role, action, resource class, tenant boundary, route, method, API version và context.

### 21.2. Risk-based selection

Luôn bao phủ case rủi ro cao như admin, cross-tenant, export, delete, grant-role, impersonation và break-glass. Dùng pairwise hoặc equivalence class cho tổ hợp ít rủi ro hơn.

### 21.3. Mutation testing

Thử thay đổi policy test fixture theo cách mô phỏng lỗi như bỏ điều kiện tenant, đổi allow thành permissive hoặc bỏ resource check. Test suite phải phát hiện mutation quan trọng.

### 21.4. Route coverage

Đối chiếu route inventory với test mapping. Route không có test cần được giải thích, loại bỏ hoặc bổ sung coverage.

### 21.5. Coverage không đồng nghĩa an toàn

100% line coverage không chứng minh authorization đúng. Cần đo decision coverage, deny coverage, boundary coverage và khả năng phát hiện policy mutation.

## 22. Báo cáo finding và triage

Finding cần đủ evidence để owner sửa đúng nguyên nhân.

### 22.1. Nội dung report

- Test ID và thời điểm.
- Principal/role và authentication context.
- Action, resource, tenant và route.
- Expected decision và actual decision.
- Request/correlation ID.
- Side effect quan sát được.
- Policy/version và environment.
- Impact, severity rationale và evidence.
- Owner, remediation và retest plan.

### 22.2. Phân loại finding

Phân biệt authentication failure, authorization bypass, IDOR/BOLA, cross-tenant access, field-level overreach, stale token, policy drift và test fixture error.

### 22.3. Tránh false positive

Xác minh policy nghiệp vụ, test data ownership và context. Nếu expected decision chưa được định nghĩa, làm rõ với owner thay vì tự động gán vulnerability.

### 22.4. Retest

Sau fix, chạy lại case thất bại và các regression liên quan. Kiểm tra alternative route, API version và side effect.

## 23. Ví dụ: ma trận quyền quản lý thành viên tenant

Một SaaS cho phép tenant owner quản lý thành viên, operator hỗ trợ user và regular member xem hồ sơ.

### 23.1. Ma trận mẫu

| Principal | Action | Resource | Context | Expected |
|---|---|---|---|---|
| Anonymous | Read | Private member profile | None | Deny |
| Member A | Read | Own profile | Valid session | Allow |
| Member A | Read | Member B profile | Same tenant | Deny unless shared |
| Tenant operator A | Update | Member in tenant A | Valid role | Allow scoped fields |
| Tenant operator A | Grant admin | Member in tenant A | No approval | Deny |
| Tenant owner A | Grant allowed role | Member in tenant A | Step-up | Allow |
| Tenant operator A | Read | Tenant B member | Valid session | Deny |
| Support agent | View | Tenant A member | Valid ticket + JIT | Allow limited |
| Service X | Update | Assigned resource | Valid workload token | Allow |
| Service X | Export | All tenant data | No delegated scope | Deny |

### 23.2. Test cases

- Thay member ID sang user khác.
- Thay tenant ID trong body/header.
- Gửi field role/owner ngoài DTO.
- Gọi route legacy hoặc method khác.
- Dùng token hết hạn hoặc sai audience.
- Dùng support role không có ticket/JIT.
- Revoke role rồi thử lại bằng token/cache cũ.
- Retry async job sau khi quyền đã bị thu hồi.

### 23.3. Xác minh

Kiểm tra status/body, database state, audit, notification và downstream job. Với case deny, không được có side effect nghiệp vụ.

### 23.4. Kết quả mong đợi

Matrix phản ánh policy được phê duyệt, route coverage được liên kết và regression test chạy trong CI. Các finding cross-tenant hoặc grant-role phải có owner và remediation trước release theo policy.

## 24. Sai lầm thường gặp

- **Chỉ test admin role:** bỏ sót regular user và cross-tenant case.
- **Chỉ test positive case:** không xác minh deny behavior.
- **Chỉ kiểm tra status code:** bỏ sót side effect đã xảy ra.
- **Không test object ownership:** bỏ sót IDOR/BOLA.
- **Không test role combination:** quyền nguy hiểm có thể hình thành từ nhiều role.
- **Không test legacy/API version:** route cũ có thể bypass policy mới.
- **Chỉ test UI:** API vẫn có thể được gọi trực tiếp.
- **Tin test data tenant ID:** fixture có thể không phản ánh server-side ownership.
- **Bỏ qua async job/cache:** quyền cũ tiếp tục được dùng sau revoke.
- **Expected result sao chép từ implementation:** test lặp lại cùng lỗi policy.
- **Ma trận quá lớn không có ưu tiên:** test suite chậm và khó bảo trì.
- **Không có owner cho policy:** expected decision trở nên lỗi thời.
- **Mutation test không được dùng:** suite có thể pass dù authorization check bị bỏ.
- **Đóng finding sau PR merge:** chưa xác minh runtime và side effect.

## 25. Checklist rà soát Authorization matrix test

- [ ] Principal catalog bao gồm anonymous, user, owner, operator, admin, support và service identity.
- [ ] Role/permission catalog phản ánh effective permission và inheritance.
- [ ] Action catalog phân biệt read, write, export, approve, delete, grant và impersonate.
- [ ] Resource/tenant/field scope được mô hình hóa.
- [ ] Context gồm MFA, session, device, time, ticket và resource state khi cần.
- [ ] Expected allow/deny/step-up có rationale và owner.
- [ ] Positive và negative case đều có coverage.
- [ ] Vertical/horizontal escalation và role ceiling được kiểm thử.
- [ ] Cross-tenant, bulk, nested và collection access được kiểm thử.
- [ ] Field-level permission và mass assignment được kiểm tra.
- [ ] Route/method/API version/alias được map tới test.
- [ ] GraphQL/RPC/queue/webhook/async job có test phù hợp.
- [ ] Token, session, cache, signed URL và revocation được kiểm thử.
- [ ] Test fixture synthetic, isolated và có cleanup.
- [ ] Policy unit test và end-to-end enforcement test được chạy.
- [ ] CI chạy matrix subset và full suite theo lịch/release.
- [ ] Coverage đo theo decision/boundary/route, không chỉ line coverage.
- [ ] Mutation test phát hiện policy check bị bỏ hoặc nới lỏng.
- [ ] Finding có evidence, owner, impact và retest plan.
- [ ] Ma trận được version hóa và review khi policy thay đổi.
- [ ] Kiểm thử được thực hiện trong phạm vi phê duyệt và sau thay đổi.

## Kết luận

Authorization matrix test biến policy quyền truy cập thành các tổ hợp principal, action, resource và context có expected decision rõ ràng. Ma trận cần bao gồm cả allow và deny, ownership, tenant boundary, field-level permission, role combination, route/version, asynchronous job và token/cache lifecycle. Test data phải ổn định, synthetic và cô lập; automation cần chạy qua policy layer lẫn route/service thực tế. Coverage cần đo decision và boundary, đồng thời dùng mutation test để chứng minh suite phát hiện policy yếu. Khi ma trận được version hóa, gắn owner và chạy sau mỗi thay đổi, tổ chức có thể phát hiện sớm privilege escalation và access control regression trước khi chúng trở thành lỗ hổng production.

