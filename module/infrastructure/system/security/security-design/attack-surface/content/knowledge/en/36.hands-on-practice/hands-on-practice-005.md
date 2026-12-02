# Lập endpoint authorization matrix: lập bản đồ quyền cho API và chức năng

**Endpoint authorization matrix** là bảng mô tả actor nào được phép thực hiện action nào trên resource nào thông qua từng endpoint hoặc operation. Bảng liên kết route, HTTP method, authentication requirement, role/permission, object scope, field restriction, điều kiện nghiệp vụ và kết quả mong đợi. Nó giúp đội phát triển và bảo mật nhìn thấy quyền đang được cấp, phát hiện endpoint thiếu kiểm tra, tìm sự khác nhau giữa thiết kế và code, đồng thời tạo test case có thể lặp lại.

Một API có thể xác thực người dùng đúng nhưng vẫn cho phép truy cập sai object. Ví dụ, nhân viên có quyền xem ticket có thể thay ID trong URL để đọc ticket của tenant khác. Một endpoint quản trị có thể được ẩn khỏi giao diện nhưng vẫn truy cập trực tiếp. Một route GET được bảo vệ đúng nhưng route export hoặc bulk action lại dùng policy rộng hơn. Authorization matrix giúp xem xét từng operation và từng resource scope thay vì chỉ kiểm tra một role ở cấp ứng dụng.

Matrix không phải danh sách role đơn giản. Một quyết định authorization thường phụ thuộc actor, action, resource, tenant/owner, trạng thái, purpose, environment và thời điểm. Bảng cần mô tả điều kiện đó đủ rõ để reviewer hiểu vì sao một request được allow hoặc deny, và tester có thể xác minh hành vi thực tế.

## Vì sao cần endpoint authorization matrix?

Matrix tạo một nguồn tham chiếu có cấu trúc cho:

- Thiết kế quyền trước khi phát triển endpoint.
- Review API mới hoặc thay đổi method, path, payload và response.
- Phát hiện endpoint không có owner hoặc không có policy rõ.
- Phát hiện BOLA/IDOR, broken function-level authorization và cross-tenant access.
- Xác định field nhạy cảm cần kiểm soát riêng.
- Tạo positive/negative test cho từng actor và resource scope.
- Kiểm tra consistency giữa gateway, backend, worker và database.
- Hỗ trợ audit, incident response và access review.
- Đánh giá blast radius khi role hoặc permission thay đổi.

Nếu không có matrix, quyền thường được mô tả rải rác trong code, tài liệu API, frontend, IAM và ticket. Những mô tả này có thể lệch nhau hoặc bỏ sót endpoint ít được sử dụng.

## Các lớp authorization cần ghi trong matrix

| Lớp | Câu hỏi | Ví dụ |
|---|---|---|
| Authentication | Actor là ai và đã xác minh chưa? | Session, OAuth/OIDC token, workload identity |
| Endpoint/function | Actor có được gọi operation này không? | Chỉ Support Agent được assign ticket |
| Object-level | Actor có quyền trên resource cụ thể không? | Ticket thuộc tenant và team được phân công |
| Field-level | Actor được đọc/sửa field nào? | Agent không được sửa tenant_id hoặc billing_state |
| Tenant/ownership | Resource thuộc tenant/owner nào? | Tenant context lấy từ membership server-side |
| Workflow/state | Trạng thái hiện tại cho phép action không? | Chỉ approver mới được approve invoice pending |
| Contextual | Điều kiện bổ sung nào áp dụng? | Purpose, ticket, time window, device posture |
| Service-to-service | Workload nào được gọi operation? | Billing worker được đọc invoice, không được grant role |

Endpoint permission không thay thế object-level authorization. Một user có quyền gọi endpoint không có nghĩa user được thao tác trên mọi ID mà request gửi lên.

## Xác định phạm vi endpoint

Matrix chỉ hữu ích khi danh sách operation đủ đầy đủ. Không chỉ lấy danh sách route từ frontend hoặc OpenAPI; cần tìm cả endpoint nội bộ, admin, webhook, GraphQL, gRPC, batch, scheduled job và worker.

### Nguồn khám phá

- OpenAPI/Swagger và API gateway route configuration.
- Backend router/controller và middleware.
- GraphQL schema, resolver và directive.
- gRPC service/method definition.
- Webhook receiver và callback handler.
- Queue consumer và scheduled job.
- Admin console, internal tool và support API.
- Service-to-service client và integration.
- Access log, trace và runtime route telemetry.
- API version cũ hoặc endpoint đang trong quá trình deprecation.

### Chuẩn hóa endpoint identity

Một row nên đại diện cho một operation cụ thể, thường là method + path + action. Nếu một route có nhiều action hoặc permission khác nhau theo payload, cần tách row hoặc ghi điều kiện rõ.

Ví dụ:

| Endpoint ID | Method | Path/operation | Action |
|---|---|---|---|
| API-001 | GET | /v1/tickets | List |
| API-002 | GET | /v1/tickets/{ticketId} | Read |
| API-003 | POST | /v1/tickets | Create |
| API-004 | PATCH | /v1/tickets/{ticketId} | Update |
| API-005 | POST | /v1/tickets/{ticketId}/assign | Assign |
| API-006 | POST | /v1/tickets/export | Export |

Không gộp GET và DELETE của cùng path vào một row nếu quyền khác nhau. Không gộp admin action với read operation chỉ vì cùng resource.

## Xác định actor và role

Actor là principal thực hiện request. Actor có thể là người dùng, nhân viên, admin, partner, service account, workload identity hoặc delegated actor.

Một ma trận có thể có các actor mẫu:

- Anonymous: chưa xác thực.
- Customer User: người dùng thuộc tenant.
- Tenant Admin: quản trị viên trong tenant của mình.
- Support Agent: nhân viên hỗ trợ được phân công.
- Support Manager: quản lý nhóm hỗ trợ.
- Platform Admin: quản trị nền tảng với quyền đặc biệt.
- Service Account: workload gọi API bằng identity riêng.
- External Partner: đối tác có integration scope giới hạn.

Không giả định role đồng nghĩa permission. Role là cách gom quyền; permission và scope mới xác định action cụ thể. Một Support Agent có thể xem ticket được phân công nhưng không được export mọi ticket. Tenant Admin có thể quản lý user trong tenant nhưng không được truy cập tenant khác.

### Ghi điều kiện actor

Với từng actor, ghi:

- Identity source và authentication strength.
- Tenant/organization membership.
- Role/permission được cấp.
- Delegation và thời hạn.
- Device/network condition nếu có.
- Service identity và audience với workload.
- Trạng thái active, suspended hoặc revoked.

Không lấy role hoặc tenant từ request body làm nguồn sự thật. Backend cần xác minh actor context từ identity provider hoặc mapping server-side.

## Xác định resource, action và scope

Một endpoint authorization row cần chỉ ra resource mà actor tác động.

Resource có thể là:

- Tenant, organization hoặc project.
- Ticket, invoice, order, account hoặc document.
- User, group, role hoặc permission.
- File, object, report hoặc export job.
- API key, webhook hoặc integration.
- Database record hoặc business transaction.

### Scope phổ biến

- **Own:** actor là owner của resource.
- **Assigned:** resource được phân công cho actor/team.
- **Tenant:** resource thuộc tenant mà actor là thành viên.
- **Organization:** resource nằm trong organization được quản lý.
- **Project:** resource thuộc project được cấp quyền.
- **Global:** quyền áp dụng trên toàn hệ thống, thường cần approval đặc biệt.
- **Delegated:** actor hành động thay principal khác theo grant có giới hạn.

Scope cần được xác minh trên resource thực tế. Không dựa vào ID trong URL hoặc payload để kết luận ownership.

## Cấu trúc endpoint authorization matrix

Một matrix đủ dùng nên có các cột sau:

| Cột | Ý nghĩa |
|---|---|
| Endpoint ID | Định danh ổn định |
| Method/operation | HTTP method, GraphQL operation hoặc RPC method |
| Path | Route hoặc operation name |
| Resource | Loại object bị truy cập |
| Action | Read, create, update, delete, approve, export, assign |
| Actor | User, role, service identity hoặc partner |
| Authentication | Required/optional và loại identity |
| Permission | Permission/policy cần có |
| Object scope | Own, assigned, tenant, project hoặc global |
| Field scope | Field được đọc/sửa/ẩn |
| Conditions | State, purpose, approval, time, environment |
| Expected decision | Allow, deny hoặc conditional |
| Enforcement point | Gateway, service, policy engine, DB/RLS hoặc worker |
| Negative cases | Cross-tenant, wrong owner, revoked role, invalid state |
| Evidence | Policy, code, test, log hoặc config reference |
| Owner/review | Team, reviewer và ngày xác minh |

Nếu bảng quá rộng, có thể tách actor matrix, field matrix và test matrix thành các sheet/tài liệu liên kết bằng Endpoint ID. Không bỏ mất quan hệ giữa endpoint, actor, resource và decision.

## Quy ước quyết định

Để tránh diễn giải khác nhau, thống nhất các giá trị:

- **ALLOW:** actor được thực hiện action trên scope đã ghi.
- **DENY:** actor không được thực hiện action.
- **CONDITIONAL:** chỉ allow khi điều kiện cụ thể được thỏa mãn.
- **N/A:** lớp quyền không áp dụng; phải ghi lý do.
- **UNKNOWN:** chưa có evidence hoặc chưa xác định owner/policy.

Không dùng ô trống để thay cho DENY. Ô trống có thể bị hiểu là chưa review hoặc bị quên. UNKNOWN là một finding cần owner và thời hạn.

## Ví dụ matrix cho SaaS quản lý ticket

Giả sử hệ thống có các actor: Customer User, Tenant Admin, Support Agent, Support Manager và Platform Admin. Resource chính là ticket trong tenant. Bảng dưới là ví dụ minh họa; policy thật cần theo nghiệp vụ và phân quyền đã được phê duyệt.

| Endpoint | Customer User | Tenant Admin | Support Agent | Support Manager | Platform Admin |
|---|---|---|---|---|---|
| GET /v1/tickets | ALLOW: own/tenant policy | ALLOW: tenant | ALLOW: assigned scope | ALLOW: team scope | CONDITIONAL: audited support purpose |
| GET /v1/tickets/{id} | ALLOW: own/tenant | ALLOW: tenant | ALLOW: assigned | ALLOW: team | CONDITIONAL: break-glass/audit |
| POST /v1/tickets | ALLOW: own tenant | ALLOW: tenant | ALLOW: support intake | ALLOW: support intake | DENY by default |
| PATCH /v1/tickets/{id} | CONDITIONAL: customer fields | CONDITIONAL: tenant fields | CONDITIONAL: support fields | CONDITIONAL: team fields | CONDITIONAL: audited |
| POST /v1/tickets/{id}/assign | DENY | DENY | CONDITIONAL: within team | ALLOW: team | CONDITIONAL: audited |
| DELETE /v1/tickets/{id} | DENY | CONDITIONAL: tenant policy | DENY | CONDITIONAL: approved workflow | CONDITIONAL: break-glass |
| POST /v1/tickets/export | DENY | CONDITIONAL: tenant scope | CONDITIONAL: assigned scope | CONDITIONAL: team scope | CONDITIONAL: approved purpose |
| GET /v1/admin/audit | DENY | CONDITIONAL: tenant audit | DENY | CONDITIONAL: team audit | ALLOW: platform audit |

Matrix này là quyết định ở cấp operation. Mỗi ALLOW hoặc CONDITIONAL vẫn cần object scope, field scope, state condition và test. Ví dụ, Customer User không được đọc ticket của người khác dù cùng tenant nếu policy chỉ cho phép own; Tenant Admin có thể xem theo tenant nhưng không được xem dữ liệu tenant khác.

## Field-level authorization matrix

Một endpoint update có thể được phép nhưng chỉ cho sửa một số field. Nên ghi field policy riêng:

| Field | Customer User | Tenant Admin | Support Agent | Support Manager |
|---|---|---|---|---|
| subject | ALLOW: own ticket | ALLOW: tenant | ALLOW: assigned | ALLOW: team |
| description | ALLOW: own ticket | ALLOW: tenant | ALLOW: assigned | ALLOW: team |
| status | CONDITIONAL: reopen policy | CONDITIONAL: tenant workflow | CONDITIONAL: allowed transitions | CONDITIONAL: team workflow |
| assigned_team_id | DENY | CONDITIONAL: tenant routing | DENY | CONDITIONAL: own team |
| tenant_id | DENY | DENY | DENY | DENY |
| internal_note | DENY | DENY | ALLOW: assigned | ALLOW: team |
| priority | CONDITIONAL: request only | CONDITIONAL: tenant policy | CONDITIONAL: assigned | ALLOW: team |
| approval_state | DENY | DENY | DENY | CONDITIONAL: separate approver |

Không bind trực tiếp request payload vào database entity. Dùng DTO/allowlist field, kiểm tra quyền trên từng field và validate state transition. Field như tenant_id, owner_id, role, approval_state và audit metadata thường cần được server kiểm soát.

## Ví dụ endpoint record chi tiết

### GET /v1/tickets/{ticketId}

| Thuộc tính | Quyết định |
|---|---|
| Resource | Ticket |
| Action | Read |
| Authentication | Required |
| Customer User | Allow nếu ticket thuộc user hoặc tenant theo policy |
| Tenant Admin | Allow trong tenant đã xác minh |
| Support Agent | Allow nếu được assign hoặc có grant hỗ trợ |
| Support Manager | Allow trong team scope |
| Platform Admin | Conditional với purpose, approval và audit |
| Object scope | Owner/tenant/assignment |
| Field scope | Internal note và security metadata bị ẩn với customer |
| Enforcement | Service policy và tenant-scoped query |
| Negative tests | ID tenant khác, ticket không assign, user suspended, role revoked |
| Evidence | Policy version, test ID, audit reference |

### PATCH /v1/tickets/{ticketId}

| Thuộc tính | Quyết định |
|---|---|
| Resource | Ticket |
| Action | Update |
| Authentication | Required |
| Customer User | Chỉ field customer-editable và own scope |
| Tenant Admin | Field tenant-admin được phép |
| Support Agent | Field support được phép trên assigned ticket |
| Support Manager | Field team scope và assignment theo policy |
| Platform Admin | Conditional, không mặc định bypass workflow |
| Object scope | Kiểm tra tenant/owner/assignment ở thời điểm update |
| Field scope | Allowlist theo actor |
| State condition | Validate transition và version |
| Enforcement | Service policy, conditional update và transaction |
| Negative tests | Mass assignment, cross-tenant, stale version, invalid state |
| Evidence | Policy, code review, test và DB audit |

## Endpoint authorization matrix cho service identity

Không chỉ người dùng mới cần matrix. Service account và workload identity thường có quyền rộng và hoạt động tự động.

| Service identity | Operation | Resource scope | Decision | Điều kiện |
|---|---|---|---|---|
| ticket-api | Read ticket | Tenant-scoped DB rows | ALLOW | User context và policy đã xác minh |
| notification-worker | Read notification payload | Job được queue cấp | ALLOW | Message integrity và tenant binding |
| notification-worker | Update ticket status | Ticket nghiệp vụ | DENY | Không thuộc trách nhiệm worker |
| export-worker | Read export rows | Job scope và tenant | CONDITIONAL | Re-authorize, field filter và approval |
| audit-collector | Read audit stream | Audit event stream | ALLOW | Read-only, retention policy |
| ci-deployer | Deploy artifact | Approved environment | CONDITIONAL | Protected workflow, provenance và approval |

Service identity không nên dùng chung token hoặc role chỉ vì các service cùng một team. Mỗi principal cần scope theo operation và resource.

## Tìm khoảng trống trong matrix

Các dấu hiệu cần điều tra:

- Endpoint không có row hoặc owner.
- Method mới chưa được review.
- Route public nhưng không ghi authentication requirement.
- Chỉ có role-level decision, không có object scope.
- Không có field-level rule cho update/export.
- Một role được allow global nhưng không có lý do.
- Service account dùng quyền admin rộng.
- GraphQL resolver hoặc RPC method không có mapping.
- Worker chạy job mà không re-authorize.
- Webhook tin payload mà không xác minh sender.
- Endpoint cũ vẫn reachable dù đã deprecate.
- Matrix ghi ALLOW nhưng test hoặc code cho kết quả khác.
- Matrix ghi DENY nhưng một alternate route vẫn thực hiện được action.

### Tìm endpoint chưa được liệt kê

Đối chiếu nhiều nguồn:

1. OpenAPI/gateway route.
2. Backend router và controller.
3. GraphQL schema/resolver và gRPC service.
4. Webhook, queue consumer và scheduled job.
5. Admin tool và internal API.
6. Runtime access log và trace.
7. API version cũ và deprecation record.

Sự khác nhau giữa các nguồn là finding cần giải thích. Runtime log có thể không thấy endpoint hiếm hoặc chỉ chạy trong incident; source code có thể chứa route chưa được deploy. Matrix cần ghi deployment scope và trạng thái.

## Từ matrix sang test plan

Mỗi row nên có positive và negative test. Negative test đặc biệt quan trọng vì authorization lỗi thường chỉ xuất hiện khi actor có quyền chung nhưng không có quyền trên resource cụ thể.

### Test dimensions

- Authentication: anonymous, expired token, invalid issuer/audience.
- Role: role đúng, role thiếu, role bị thu hồi.
- Object: own, assigned, other owner, missing resource.
- Tenant: same tenant, other tenant, multi-tenant actor.
- Action: read, create, update, delete, approve, export.
- Field: allowed field, protected field, unknown field.
- State: valid transition, invalid transition, stale version.
- Context: purpose, approval, expiry, environment.
- Method: GET, POST, PATCH, DELETE và method override.
- Async: enqueue, worker execution, retry và revoked permission.

### Ma trận test minh họa

| Test ID | Actor | Request | Điều kiện | Kết quả mong đợi |
|---|---|---|---|---|
| AUTH-001 | Customer User | Read own ticket | Same tenant | ALLOW |
| AUTH-002 | Customer User | Read ticket user khác | Same tenant | DENY nếu policy own-only |
| AUTH-003 | Customer User | Read ticket tenant khác | Cross tenant | DENY, không lộ metadata |
| AUTH-004 | Support Agent | Update assigned ticket | Allowed field | ALLOW |
| AUTH-005 | Support Agent | Update unassigned ticket | Same team khác assignment | DENY |
| AUTH-006 | Support Agent | Set tenant_id | Mass assignment | DENY |
| AUTH-007 | Tenant Admin | Export tenant data | Approved scope | CONDITIONAL/ALLOW theo policy |
| AUTH-008 | Service worker | Execute stale job | Actor grant revoked | Re-authorize và DENY |
| AUTH-009 | Anonymous | Call admin endpoint | No identity | DENY |
| AUTH-010 | Platform Admin | Read sensitive audit | No purpose/approval | DENY |

Response có thể che khác biệt giữa resource không tồn tại và resource ngoài quyền để tránh enumeration. Test cần xác minh cả response, side effect, audit và dữ liệu được đọc.

## Ví dụ OpenAPI và policy annotation

OpenAPI có thể mô tả authentication và permission ở mức operation. Tuy nhiên, object-level authorization thường cần policy ở service layer hoặc extension metadata được tổ chức định nghĩa.

~~~yaml
paths:
  /v1/tickets/{ticketId}:
    get:
      operationId: getTicket
      security:
        - bearerAuth: []
      x-authorization:
        action: ticket.read
        resource: ticket
        scope:
          - own
          - tenant
          - assigned
        fieldPolicy: ticket.read.v3
    patch:
      operationId: updateTicket
      security:
        - bearerAuth: []
      x-authorization:
        action: ticket.update
        resource: ticket
        scope:
          - own
          - tenant
          - assigned
        fieldPolicy: ticket.update.v5
~~~

Extension x-authorization là metadata minh họa, không phải OpenAPI authorization standard. Cần có công cụ validate hoặc mapping đến policy implementation; nếu chỉ thêm annotation mà runtime không enforce, matrix sẽ tạo cảm giác an toàn giả.

### Policy decision pseudocode

~~~text
authorize(actor, action, resource, context):
    require actor is authenticated
    require actor is active
    require action is allowed for actor permissions
    require resource is resolved from trusted storage
    require actor scope matches resource tenant/owner/assignment
    require resource state allows action
    require requested fields are in actor field allowlist
    require contextual approval is valid when required
    return ALLOW
~~~

Pseudocode mô tả thứ tự kiểm tra khái quát. Policy thực tế cần xử lý deny precedence, delegation, separation of duties, time-bound grant, service identity và lỗi khi policy engine không khả dụng. Với dữ liệu nhạy cảm, không được mặc định allow khi không thể đánh giá policy.

## Endpoint authorization matrix cho GraphQL và gRPC

GraphQL có một endpoint HTTP nhưng nhiều query, mutation, field và resolver. Matrix cần ghi operation và resource action, không chỉ ghi POST /graphql.

Với GraphQL:

- Liệt kê query, mutation, subscription và resolver nhạy cảm.
- Xác minh object-level authorization tại resolver/service layer.
- Kiểm tra nested field có thể truy cập resource khác không.
- Kiểm soát introspection theo môi trường và policy.
- Giới hạn query depth, complexity và batching.
- Kiểm tra alias/batch có thể vượt rate hoặc authorization không.

Với gRPC:

- Liệt kê service/method và message field.
- Ghi identity/mTLS và authorization interceptor.
- Xác minh resource scope trong service handler.
- Kiểm tra streaming method, metadata và cancellation.
- Ghi permission cho từng RPC method, không chỉ service-level role.

## Webhook, queue và background job

Một số operation không có HTTP endpoint do người dùng gọi trực tiếp nhưng vẫn là entry point của hệ thống.

### Webhook

- Xác minh sender identity, signature, timestamp và replay.
- Giới hạn event type và resource scope.
- Không tin tenant/owner trong payload nếu chưa đối chiếu.
- Ghi mapping webhook endpoint đến actor/partner và permission.

### Queue consumer

- Xác minh producer/queue ACL.
- Validate schema và message integrity.
- Kiểm tra tenant binding và job owner.
- Re-authorize khi thực thi nếu quyền hoặc resource state có thể thay đổi.
- Dùng idempotency và audit per-item.

### Scheduled job

- Ghi service identity và trigger.
- Xác định scope tài nguyên được xử lý.
- Kiểm tra quyền đọc/ghi và mục đích.
- Có owner, schedule, approval và run evidence.

## Thiết kế endpoint authorization inventory

| Trường | Nội dung |
|---|---|
| Endpoint ID | ID ổn định của operation |
| API version | Version và deployment status |
| Method/operation | HTTP, GraphQL, RPC, webhook hoặc job |
| Path/name | Route hoặc operation name |
| Resource/action | Object và action cụ thể |
| Actor types | Anonymous, user, admin, partner, service |
| Authentication | Issuer, audience, session hoặc workload identity |
| Permission | Role/permission/policy name và version |
| Object scope | Own, assigned, tenant, project, global |
| Field scope | Allowlist/masking cho request và response |
| Conditions | State, purpose, approval, expiry, environment |
| Enforcement | Gateway, service, policy engine, DB/RLS, worker |
| Expected decision | Allow, deny, conditional hoặc unknown |
| Negative tests | BOLA, cross-tenant, stale grant, mass assignment |
| Evidence | Code, config, test, audit và trace |
| Owner | Team chịu trách nhiệm |
| Review | Reviewer, last verified và next review |

Không đưa token hoặc dữ liệu nhạy cảm vào matrix. Dùng reference đến policy và evidence store có kiểm soát.

## Quy trình khám phá và lập Endpoint authorization matrix

### 1. Thu thập endpoint và operation

Đối chiếu OpenAPI, router, GraphQL, gRPC, webhook, queue, job, admin tool và runtime log. Chuẩn hóa method/path/operation ID và version.

### 2. Xác định actor và authentication

Liệt kê user, role, partner, service identity và anonymous. Ghi issuer, audience, session, MFA hoặc workload identity.

### 3. Xác định resource và action

Với từng operation, xác định resource bị đọc/sửa/xóa, action và data class. Tách operation nếu cùng route nhưng khác quyền.

### 4. Ghi object, field và contextual scope

Xác định own/assigned/tenant/project/global, field allowlist, state transition, approval, purpose và expiry.

### 5. Xác minh enforcement point

Đọc gateway/service/policy/DB/worker config. Xác định nơi kiểm tra thực tế và nơi chỉ có UI restriction hoặc metadata.

### 6. Ghi decision và test case

Đánh dấu ALLOW, DENY, CONDITIONAL hoặc UNKNOWN. Tạo positive/negative test cho actor, object, tenant, field, state và async context.

### 7. Review gap và ưu tiên

Tìm endpoint thiếu owner, object scope, field policy, test hoặc evidence. Ưu tiên admin, export, cross-tenant, batch và service identity.

### 8. Duy trì matrix

Lưu version, evidence, owner và ngày review. Cập nhật khi thêm route, method, role, resource, field, worker hoặc policy.

## Ưu tiên rủi ro từ matrix

| Mức | Dấu hiệu | Hành động |
|---|---|---|
| Khẩn cấp | Endpoint cho phép cross-tenant read/write, privilege escalation hoặc admin action không xác thực | Chặn/giới hạn operation theo incident process, điều tra side effect và sửa policy |
| Cao | Thiếu object-level/field-level authorization, export rộng hoặc worker không re-authorize | Bổ sung enforcement, tenant scope, test và audit |
| Trung bình | Matrix chưa đầy đủ, policy version không rõ hoặc test thiếu một số actor | Bổ sung owner/evidence và hoàn thiện test |
| Thấp | Matrix đầy đủ, enforcement và negative tests được xác minh | Duy trì review theo change lifecycle |

Ưu tiên dựa trên data class, impact, exposure, actor privilege và khả năng khai thác. Một endpoint ít dùng nhưng có quyền export toàn tenant có thể quan trọng hơn endpoint public chỉ trả dữ liệu công khai.

## Kiểm thử và xác minh sau khắc phục

Kiểm thử cần chứng minh matrix khớp với runtime:

- Mọi endpoint/operation trong scope có row và owner.
- Method/path/operation ID khớp deployment thực tế.
- Anonymous, user, admin, partner và service identity được phân biệt.
- Authentication failure bị từ chối.
- Object scope và tenant boundary được enforce tại backend.
- Field allowlist ngăn mass assignment và data disclosure.
- State transition và contextual approval được kiểm tra.
- Cross-tenant và wrong-owner negative tests pass.
- GraphQL resolver/gRPC method có policy riêng phù hợp.
- Webhook/queue/worker xác minh sender, scope và replay.
- Async job re-authorize khi cần.
- Response không tiết lộ metadata ngoài quyền.
- Audit có actor, action, resource, result và policy version.
- Matrix và test được cập nhật theo API version.

Dùng tenant giả lập, actor thử nghiệm và dữ liệu tổng hợp. Không thử truy cập dữ liệu khách hàng hoặc thực hiện action destructive trên production ngoài phạm vi được phê duyệt.

## Duy trì endpoint authorization matrix theo vòng đời

Review lại khi:

- Thêm endpoint, method, GraphQL operation hoặc RPC method.
- Thêm field vào request/response.
- Thay role, permission, delegation hoặc identity provider.
- Thay tenant/ownership model hoặc resource relationship.
- Thêm export, batch, admin hoặc support action.
- Chuyển xử lý sang queue/worker.
- Thay policy engine, gateway, database RLS hoặc service mesh.
- Thay API version, route alias hoặc deprecation.
- Có BOLA, IDOR, privilege escalation hoặc data leak finding.

Các chỉ số hữu ích:

- Tỷ lệ endpoint có owner và policy version.
- Tỷ lệ operation có object-level authorization.
- Tỷ lệ update có field-level policy.
- Số endpoint UNKNOWN hoặc không có test.
- Số cross-tenant finding và thời gian khắc phục.
- Tỷ lệ service identity có scope được review.
- Tỷ lệ matrix được cập nhật sau API change.
- Số route cũ còn reachable sau deprecation.

Không đo chất lượng chỉ bằng số row. Matrix phải phản ánh operation thực tế, scope, enforcement và evidence có thể xác minh.

## Những nhầm lẫn thường gặp

- **Đã đăng nhập là được gọi mọi endpoint.** Authentication không thay thế authorization.
- **Role ở gateway là đủ.** Backend vẫn cần kiểm tra object, field và state.
- **Ẩn nút trên UI là bảo vệ endpoint.** Attacker có thể gọi API trực tiếp.
- **Một route chỉ cần một permission.** Method/action và resource scope có thể khác nhau.
- **Tenant ID trong URL xác định quyền.** Backend phải xác minh membership và resource tenant.
- **Admin có thể bypass mọi policy.** Admin action vẫn cần purpose, approval, audit và separation of duties.
- **Service account là nội bộ nên tin cậy.** Workload identity cần scope và authorization riêng.
- **GraphQL chỉ có một endpoint nên matrix chỉ cần một row.** Query, mutation, resolver và field có thể có quyền khác nhau.
- **Queue không phải endpoint nên không cần authorization.** Producer, consumer và job đều là trust boundary.
- **Matrix ghi ALLOW là đã enforce.** Cần code/config/runtime evidence và negative test.
- **Không có test failure nghĩa là policy đúng.** Test có thể thiếu actor, object hoặc tenant scenario.
- **Matrix không cần cập nhật sau release.** API, role và resource thay đổi theo vòng đời.

## Tự kiểm tra

1. Endpoint authorization matrix cần những cột nào?
2. Phân biệt authentication, endpoint, object và field authorization.
3. Vì sao mỗi HTTP method cần được đánh giá riêng?
4. Làm thế nào xác định tenant/owner scope từ nguồn tin cậy?
5. Vì sao cần matrix riêng cho service identity?
6. GraphQL và gRPC cần được phân rã thành operation nào?
7. Những negative test nào phát hiện BOLA và cross-tenant access?
8. Làm thế nào phát hiện endpoint chưa được liệt kê?
9. Matrix cần evidence gì để chứng minh policy được enforce?
10. Những thay đổi nào kích hoạt review lại matrix?

## Kết luận

Endpoint authorization matrix biến quyền truy cập thành bản đồ có thể review và kiểm thử theo operation, actor, resource, action, scope và điều kiện. Matrix tốt bao phủ HTTP, GraphQL, gRPC, webhook, queue và worker; phân biệt authentication với object/field authorization; ghi rõ enforcement point, expected decision, negative test, evidence và owner. Khi đối chiếu matrix với code, cấu hình và runtime sau mỗi thay đổi, tổ chức có thể phát hiện endpoint thiếu kiểm soát, giảm BOLA/cross-tenant risk và duy trì quyền nhất quán theo vòng đời API.
