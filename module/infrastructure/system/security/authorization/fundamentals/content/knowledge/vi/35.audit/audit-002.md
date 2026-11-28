# Audit role assignment: Kiểm toán việc cấp và thu hồi vai trò

Trong hệ thống phân quyền, **role assignment** là quan hệ gán một vai trò (role) cho một chủ thể (subject) trong một phạm vi xác định. Chẳng hạn, người dùng `u_42` được gán vai trò `project_editor` đối với dự án `p_17` thuộc tenant `t_acme`. Quan hệ này thường cho phép chủ thể thực hiện nhiều hành động trên nhiều tài nguyên, nên một lần thay đổi nhỏ có thể mở hoặc thu hẹp đáng kể quyền truy cập.

**Audit role assignment** là quá trình tạo và bảo vệ bằng chứng về những lần yêu cầu, phê duyệt, thực hiện, từ chối hoặc thu hồi việc gán vai trò. Mục tiêu là trả lời được: *Ai đã làm gì, cho ai, với vai trò nào, tại tenant và phạm vi nào, vào lúc nào, theo quyết định cấp quyền nào, kết quả thực tế ra sao và vì sao?*

Bài học thuộc chủ đề **Audit** của `SECURITY_AUTHORIZATION_FUNDAMENTALS`. Kiến thức được đặt trong nền tảng phân quyền theo **chủ thể – hành động – tài nguyên – ngữ cảnh**, bao gồm RBAC, ABAC, quyền theo đối tượng, tenant, thực thi ở server, quản lý chính sách, kiểm toán và kiểm thử lỗ hổng truy cập.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt lịch sử gán/thu hồi role với nhật ký xác thực (authentication), nhật ký ra quyết định phân quyền và nhật ký truy cập tài nguyên.
2. Thiết kế audit event đủ thông tin để điều tra sự thay đổi quyền trong hệ thống nhiều tenant và nhiều phạm vi tài nguyên.
3. Ghi audit nhất quán với dữ liệu role assignment, kể cả khi giao dịch thất bại, yêu cầu bị từ chối hoặc hệ thống xử lý lại thông điệp.
4. Xây dựng quy tắc kiểm soát, giám sát và kiểm thử nhằm phát hiện cấp quyền sai, leo thang đặc quyền và mất dấu vết thay đổi.

## 1. Đối tượng cần kiểm toán

Một quan hệ gán role có thể mô hình hóa như sau:

```text
RoleAssignment = (tenant, subject, role, scope, thời điểm hiệu lực, trạng thái)

Ví dụ:
  tenant   = t_acme
  subject  = user:u_42
  role     = project_editor
  scope    = project:p_17
  status   = active
```

Đối với hành động cấp quyền, hệ thống cần kiểm tra ít nhất:

- **Chủ thể thực hiện (actor):** người quản trị, service account hoặc tiến trình tự động đang yêu cầu thay đổi. Actor khác với **chủ thể nhận quyền (target subject)**.
- **Hành động (action):** `role_assignment.grant`, `role_assignment.revoke` hoặc hành động có tác động tương đương.
- **Tài nguyên (resource):** chính quan hệ role assignment sẽ được tạo/thu hồi; kèm vai trò, chủ thể nhận và tài nguyên nằm trong phạm vi áp dụng.
- **Ngữ cảnh (context):** tenant, scope, thời điểm, phương thức truy cập, phiên xác thực, yêu cầu phê duyệt, chính sách có hiệu lực và quan hệ giữa actor với target.

**Xác thực** trả lời actor là ai. **Phân quyền** trả lời actor có được phép gán/thu hồi role này hay không. **Kiểm toán** ghi lại chứng cứ về yêu cầu, quyết định và kết quả của thao tác. Cả ba bước cần phối hợp nhưng có trách nhiệm riêng.

| Sự kiện | Ví dụ | Mục đích kiểm toán |
| --- | --- | --- |
| Yêu cầu gán role thành công | Admin A cấp `project_editor` cho B tại `p_17` | Chứng minh ai đã cấp, cấp quyền gì và trạng thái đã thay đổi |
| Thu hồi role thành công | Admin A thu hồi `project_editor` của B | Xác định thời điểm và nguyên nhân quyền hết hiệu lực |
| Bị từ chối | B tự yêu cầu cấp `tenant_admin` | Phát hiện thử leo thang đặc quyền, dù dữ liệu không thay đổi |
| Yêu cầu hợp lệ nhưng không làm đổi trạng thái | Retry cấp role vốn đã tồn tại | Phân biệt thao tác lặp với lần cấp quyền mới |
| Thất bại kỹ thuật | Ghi DB lỗi khi cấp role | Tránh ghi nhận nhầm là đã cấp quyền thành công |

Thay đổi **định nghĩa role** (role thêm quyền mới), **policy**, **thành viên tenant** hoặc **scope hierarchy** cũng có thể làm thay đổi quyền hiệu lực. Chúng cần audit riêng và có liên kết đến lịch sử assignment; chỉ nhìn lịch sử gán role là chưa đủ để khôi phục toàn bộ quyền tại một thời điểm.

## 2. Audit event phải ghi được điều gì?

Các trường quan trọng của mỗi bản ghi:

| Nhóm | Trường gợi ý | Ý nghĩa |
| --- | --- | --- |
| Định danh sự kiện | `event_id`, `event_type`, `occurred_at` | Phân biệt sự kiện, loại thay đổi, thời điểm theo UTC |
| Tenant và phạm vi | `tenant_id`, `scope.type`, `scope.id` | Chỉ rõ biên giới tenant và phạm vi quyền, tránh nhầm quyền toàn tenant với quyền dự án |
| Người thao tác | `actor.type`, `actor.id` | Xác định người dùng hoặc danh tính service thực hiện |
| Người hưởng tác động | `target.type`, `target.id` | Phân biệt ai cấp với ai nhận/mất quyền |
| Quyền được thay đổi | `role.id`, `role.version`, `assignment_id` | Gắn sự kiện với role và quan hệ gán role cụ thể |
| Kết quả | `outcome`, `reason_code` | `succeeded`, `denied`, `failed` hoặc `no_op`, kèm nguyên nhân đã chuẩn hóa |
| Trạng thái | `before`, `after` | Cho thấy quan hệ trước và sau thao tác; với grant mới, `before` thường là `null` |
| Ngữ cảnh điều tra | `request_id`, `trace_id`, `source` | Liên kết API request, chuỗi xử lý giữa các service và nguồn thay đổi |
| Bằng chứng chính sách | `policy_version`, `decision`, `approval_id` | Đối chiếu quyết định server với chính sách/phê duyệt lúc thực hiện |
| Giải trình | `reason`, `ticket_id` | Nêu lý do nghiệp vụ, yêu cầu hỗ trợ hoặc đợt onboarding |

Đối với tiến trình chạy thay người dùng, cần tách **actor kỹ thuật** (ví dụ `service:identity-sync`) và **người khởi xướng** (ví dụ `user:u_admin_9`). Không được ghi mọi thao tác do service thực hiện thành một actor chung như `system` nếu đã có thông tin định danh cụ thể.

Ví dụ bản ghi **grant đã commit thành công** (ID chỉ mang tính minh họa):

```json
{
  "event_id": "evt_83a1",
  "event_type": "role_assignment.granted",
  "occurred_at": "2026-11-28T10:20:31Z",
  "tenant_id": "t_acme",
  "actor": { "type": "user", "id": "u_admin_9" },
  "target": { "type": "user", "id": "u_42" },
  "role": { "id": "project_editor", "version": "v3" },
  "scope": { "type": "project", "id": "p_17" },
  "assignment_id": "ra_205",
  "outcome": "succeeded",
  "before": null,
  "after": { "status": "active", "role_id": "project_editor" },
  "reason": { "code": "project_onboarding", "ticket_id": "IAM-193" },
  "authorization": { "decision": "allow", "policy_version": "v12" },
  "request_id": "req_8f2",
  "trace_id": "trace_907",
  "source": "admin_api"
}
```

Khi thu hồi, sự kiện tương ứng dùng `event_type: "role_assignment.revoked"`, `before.status: "active"`, `after.status: "revoked"` và cùng `assignment_id`. Nếu thay đổi scope từ dự án A sang B, một cách minh bạch là ghi **revoke** quan hệ cũ rồi **grant** quan hệ mới, cùng `change_set_id` để người điều tra liên kết hai sự kiện.

Đối với yêu cầu bị từ chối, dùng loại như `role_assignment.grant_denied`, `outcome: "denied"`, `reason_code: "insufficient_privilege"` và **không tạo `after` giả cho quan hệ chưa tồn tại**. Không cần ghi toàn bộ nội dung trả lời lỗi; mã lý do ổn định giúp giám sát và hạn chế rò rỉ thông tin.

## 3. Quy trình cấp role có kiểm toán

Một quy trình điển hình diễn ra ở **server**:

```mermaid
flowchart TD
    A[Nhận yêu cầu gán role] --> B[Xác thực actor và xác định tenant tin cậy]
    B --> C[Kiểm tra target, role, scope và policy]
    C --> D{Được phép?}
    D -- Không --> E[Ghi sự kiện denied]
    E --> F[Trả 403 hoặc mã lỗi phù hợp]
    D -- Có --> G[Transaction: ghi assignment + audit + outbox]
    G --> H{Commit thành công?}
    H -- Không --> I[Rollback, ghi nhận thất bại phù hợp]
    H -- Có --> J[Trả trạng thái đã lưu]
    J --> K[Worker phát outbox tới kho audit/SIEM]
```

### 3.1. Kiểm tra trước khi cấp role

Server phải xác định `tenant_id` từ danh tính đã xác thực và ngữ cảnh tin cậy; không coi tenant hoặc role gửi từ trình duyệt là bằng chứng người dùng được quyền thao tác. Quyết định cấp quyền phải xét đồng thời:

1. Actor có quyền `role_assignment.grant` trong tenant và scope tương ứng không?
2. Actor có quyền **ủy quyền chính role cụ thể này** không? Một `project_admin` có thể được phép cấp `project_viewer` nhưng không được cấp `tenant_owner`.
3. Target có thuộc tenant và được phép nhận role tại scope đã chọn không?
4. Role có đang tồn tại, còn hiệu lực và áp dụng đúng loại scope không?
5. Quy tắc ABAC, tách biệt nhiệm vụ (separation of duties), tự cấp quyền, phê duyệt nhiều cấp hoặc chính sách đặc quyền có được thỏa mãn không?

Những câu hỏi này đặc biệt quan trọng ở hệ thống đa tenant: cùng `project_editor` nhưng `scope=project:p_17` khác hoàn toàn `scope=tenant:t_acme`. Truy vấn DB, cache, API nền và tác vụ hàng loạt đều phải giữ nguyên ranh giới tenant.

### 3.2. Ghi thay đổi và audit trong cùng giao dịch

Với thao tác thành công, nguyên tắc thực tế là **chỉ coi một lần cấp/thu hồi role là đã thành công khi trạng thái role và bằng chứng audit cùng được commit**. Nếu ghi role xong rồi mới ghi log ở bước không bảo đảm, lỗi mạng hoặc crash có thể tạo ra quyền không có dấu vết.

Ví dụ mô hình dữ liệu PostgreSQL rút gọn:

```sql
CREATE TABLE role_assignments (
    id             uuid PRIMARY KEY,
    tenant_id      text NOT NULL,
    principal_id   text NOT NULL,
    role_id        text NOT NULL,
    scope_type     text NOT NULL,
    scope_id       text NOT NULL,
    granted_at     timestamptz NOT NULL DEFAULT now(),
    revoked_at     timestamptz
);

-- Cùng role chỉ có một assignment còn hiệu lực cho cùng principal/scope.
CREATE UNIQUE INDEX uq_active_role_assignment
    ON role_assignments
       (tenant_id, principal_id, role_id, scope_type, scope_id)
    WHERE revoked_at IS NULL;

CREATE TABLE authorization_audit_events (
    event_id      uuid PRIMARY KEY,
    tenant_id     text NOT NULL,
    occurred_at   timestamptz NOT NULL DEFAULT now(),
    event_type    text NOT NULL,
    actor_id      text NOT NULL,
    target_id     text,
    assignment_id uuid,
    outcome       text NOT NULL,
    request_id    text,
    payload       jsonb NOT NULL
);
```

Tại các môi trường thực, cần thêm ràng buộc ngoại, chỉ mục truy vấn, phân vùng dữ liệu, chính sách lưu giữ và các trường cần thiết cho nghiệp vụ. Ví dụ trên nhằm thể hiện sự khác nhau giữa **bảng trạng thái hiện tại** và **bảng bằng chứng sự kiện**.

Mã giả TypeScript dưới đây nhấn mạnh ranh giới giao dịch và xử lý lặp:

```ts
async function grantRole(input: GrantInput, context: AuthContext) {
  try {
    return await db.transaction(async (tx) => {
      const tenantId = context.tenantId; // Lấy từ ngữ cảnh xác thực của server.
      const target = await tx.principals.requireInTenant(input.targetId, tenantId);
      const role = await tx.roles.requireAvailable(input.roleId, tenantId);
      const scope = await tx.scopes.requireInTenant(input.scope, tenantId);

      // Kiểm tra policy tại server trên dữ liệu đang có hiệu lực.
      const decision = await policy.canGrantRole({
        tx, actor: context.actor, tenantId, target, role, scope,
      });
      if (!decision.allowed) {
        throw new AuthorizationDenied(decision.reasonCode);
      }

      // insertIfAbsent dùng UNIQUE index để chịu được request đồng thời.
      const { assignment, created } = await tx.roleAssignments.insertIfAbsent({
        tenantId, targetId: target.id, roleId: role.id, scope,
      });
      if (!created) return { assignment, changed: false };

      const event = buildAuditEvent({
        type: "role_assignment.granted",
        actor: context.actor, tenantId, target, role, scope,
        assignment, decision, before: null,
        after: { status: "active" },
        requestId: context.requestId,
      });

      await tx.authorizationAuditEvents.insert(event);
      await tx.outbox.insert({ id: event.event_id, payload: event });
      return { assignment, changed: true };
    });
  } catch (error) {
    if (error instanceof AuthorizationDenied) {
      // Ghi denied bên ngoài transaction đã rollback, bằng sink được bảo vệ.
      await deniedAuditSink.append({
        action: "role_assignment.grant", actor: context.actor,
        tenantId: context.tenantId, targetId: input.targetId,
        reasonCode: error.reasonCode, requestId: context.requestId,
      });
    }
    throw error;
  }
}
```

`insertIfAbsent`, `requireInTenant`, `canGrantRole` và `deniedAuditSink` là giao diện **minh họa**, cần hiện thực theo DB, policy engine và thiết kế lỗi cụ thể. Trong hệ thống đòi hỏi nhất quán nghiêm ngặt, kiểm tra policy và đọc phiên bản chính sách phải đủ khả năng chống việc quyền của actor bị thu hồi **giữa lúc kiểm tra và commit** (TOCTOU), ví dụ dùng transaction phù hợp, khóa hoặc kiểm tra phiên bản trước khi ghi.

Ghi **outbox** trong cùng transaction giúp worker gửi sự kiện đến queue, SIEM hoặc hệ thống audit lưu trữ riêng sau commit. Nếu worker gửi lại do mất ACK, consumer phải **idempotent theo `event_id`**. Không được giả định hệ thống message broker bảo đảm chỉ nhận đúng một lần. Có thể bổ sung số thứ tự theo từng `assignment_id` để xử lý thứ tự grant/revoke; không cần giả định mọi sự kiện trong hệ thống có thứ tự toàn cục.

Nếu yêu cầu cấp role bị từ chối, không có thay đổi assignment để commit; nên ghi sự kiện **denied** qua luồng được bảo vệ riêng với transaction đã rollback. Đối với hệ thống đặc quyền cao, cần quy định rõ cách xử lý khi cơ chế ghi audit mất khả dụng; một chính sách phổ biến là từ chối thao tác nhạy cảm để tránh tạo quyền mới mà không có bằng chứng. Không báo `granted` chỉ vì endpoint trả HTTP 200 hoặc tác vụ đã được xếp hàng.

### 3.3. Thu hồi, retry và các trường hợp đặc biệt

Khi **revoke**, audit phải chỉ ra assignment cụ thể và trạng thái thực tế trước/sau. Cập nhật nên có điều kiện `revoked_at IS NULL` để phân biệt một lần thu hồi thật với yêu cầu lặp. Nếu cùng lúc có hai yêu cầu revoke, chỉ request làm thay đổi trạng thái được ghi nhận là `role_assignment.revoked`; request còn lại có thể được ghi nhận là `no_op` hoặc trả kết quả idempotent theo hợp đồng API.

Các tình huống cần quyết định rõ trong thiết kế:

- **Tự cấp quyền:** actor đồng thời là target. Có thể cấm hẳn với role đặc quyền hoặc yêu cầu phê duyệt riêng; audit phải giữ được cả hai danh tính.
- **Tài khoản service:** ghi danh tính service thực hiện, bên khởi xướng và liên kết workflow/ticket nếu có.
- **Đồng bộ từ nhà cung cấp danh tính:** ghi nguồn `identity_sync`, phiên đồng bộ, đối tượng đầu vào và cơ chế reconciliation; không tự xem thay đổi đồng bộ là đã được người quản trị phê duyệt.
- **Quyền tạm thời:** lưu `valid_from`/`expires_at`, ghi sự kiện cấp và hết hạn/thu hồi, đồng thời xác định cơ chế thực thi việc hết hiệu lực.
- **Thay đổi hàng loạt:** mỗi assignment cần có dấu vết cụ thể và `batch_id` chung; một dòng kiểu “đã cập nhật 5.000 người” không đủ điều tra ai nhận role nào.
- **Role có quyền thừa kế:** record phạm vi trực tiếp được gán; khi điều tra quyền hiệu lực phải xét cấu trúc phân cấp và phiên bản role/policy tại thời điểm đó.

## 4. Bảo vệ tính toàn vẹn và quyền riêng tư của audit log

Audit log là bằng chứng bảo mật nên cần kiểm soát chặt hơn log ứng dụng thông thường:

| Nguy cơ | Biện pháp |
| --- | --- |
| Người có quyền cấp role cũng sửa/xóa được log | Tách quyền ghi sự kiện khỏi quyền quản trị, hạn chế hoặc cấm UPDATE/DELETE trực tiếp, chuyển bản sao sang kho append-only/WORM nếu yêu cầu |
| Service bị xâm nhập sửa lịch sử | Dùng kiểm soát truy cập riêng, truyền dữ liệu qua kênh mã hóa, giám sát truy cập kho audit và cơ chế phát hiện sửa đổi như chữ ký/hash chain khi cần |
| Log thiếu thông tin để điều tra | Chuẩn hóa schema, bắt buộc tenant, scope, actor, target, role, outcome, correlation ID cho loại sự kiện phù hợp |
| Log chứa dữ liệu nhạy cảm | Không ghi password, session cookie, JWT, API key, token, nội dung bí mật hoặc hồ sơ cá nhân đầy đủ; chỉ lưu ID và thông tin tối thiểu |
| Mất sự kiện khi queue lỗi | Transactional outbox, retry có backoff, dead-letter queue, cảnh báo backlog và consumer idempotent |
| Bản ghi quá nhiều hoặc khó truy xuất | Chỉ mục theo tenant, actor, target, role, thời gian; phân vùng, retention và archive theo chính sách tổ chức |

Thời gian sự kiện nên dùng UTC và đồng bộ đồng hồ. Lưu được cả thời điểm thao tác nghiệp vụ (`occurred_at`) lẫn thời điểm hệ thống audit tiếp nhận (`ingested_at`) sẽ giúp phân tích độ trễ. Không dựa vào địa chỉ IP làm danh tính chính; IP và user agent chỉ là thông tin ngữ cảnh, cần xem xét chính sách dữ liệu cá nhân trước khi lưu.

Một kho audit dùng cho nhiều tenant phải chặn cả truy vấn đọc chéo tenant. Người dùng có quyền audit của tenant A không được đọc event của tenant B, kể cả khi event gắn cùng `request_id` hoặc service. Nên ghi dấu các lần truy cập hoặc xuất dữ liệu audit đặc biệt nhạy cảm.

## 5. Điều tra sự cố bằng audit role assignment

Giả sử ngày 28/11 người dùng `u_42` bất ngờ có quyền sửa dữ liệu của `p_17`. Nhóm điều tra có thể:

1. Xác định role/scope đang có hiệu lực từ bảng assignment, rồi tìm các event liên quan `tenant=t_acme`, `target=u_42`, `scope=p_17` trước thời điểm phát hiện.
2. Tìm `role_assignment.granted`, đối chiếu actor, nguồn API/service, ticket phê duyệt, `request_id` và `trace_id`.
3. Xem phiên bản chính sách và quyền **của actor tại thời điểm cấp**, không dùng quyền hiện tại để suy ra quá khứ.
4. Kiểm tra role có đổi định nghĩa, scope có đổi quan hệ cha con, hay user được thêm vào nhóm/tenant sau lần gán hay không.
5. Đối chiếu các sự kiện truy cập tài nguyên sau thời điểm grant; nếu phát hiện cấp sai, thu hồi quyền, ghi event revoke và mở quy trình xử lý sự cố.

Nếu truy vấn chỉ trả về `2026-11-28 admin updated user`, bằng chứng đó không đủ trả lời role nào, scope nào và target nào. Việc chuẩn hóa audit event từ đầu là điều kiện để điều tra có thể tái lập.

Ví dụ truy vấn tìm các thay đổi thành công theo target:

```sql
SELECT occurred_at, event_type, actor_id, target_id,
       assignment_id, payload
FROM authorization_audit_events
WHERE tenant_id = 't_acme'
  AND target_id = 'u_42'
  AND outcome = 'succeeded'
  AND event_type IN ('role_assignment.granted', 'role_assignment.revoked')
ORDER BY occurred_at, event_id;
```

**Giới hạn cần hiểu:** audit role assignment giúp chứng minh một assignment đã thay đổi ra sao, nhưng để khôi phục **effective permissions** trong quá khứ có thể cần thêm lịch sử phiên bản role, policy, group membership, quan hệ scope và quyết định ABAC. Audit event không nên được coi là cơ chế phân quyền thực thi thay cho kiểm tra quyền tại thời điểm request.

## 6. Giám sát và cảnh báo

Audit log chỉ phát huy tác dụng vận hành khi đội bảo mật có thể phát hiện thay đổi bất thường và truy vấn được bằng chứng. Một số quy tắc giám sát:

- Cấp hoặc thu hồi role đặc quyền như `tenant_owner`, `security_admin`, `billing_admin`.
- Actor tự cấp quyền, cấp quyền cho tài khoản không hoạt động hoặc vượt phạm vi quản trị thông thường.
- Nhiều lần `grant_denied` cho role đặc quyền hoặc nhiều tenant trong thời gian ngắn.
- Một actor cấp hàng loạt role hoặc chuỗi `grant` → truy cập dữ liệu nhạy cảm → `revoke` trong thời gian ngắn.
- Thay đổi role đặc quyền ngoài thời gian vận hành thông thường, không có `approval_id`/ticket khi chính sách bắt buộc.
- Độ trễ truyền audit tăng bất thường, outbox tồn đọng hoặc số lượng event khác biệt lớn so với số thay đổi assignment đã commit.

Cảnh báo cần đi kèm ngữ cảnh tenant, mức đặc quyền, actor, target và nguồn yêu cầu để giảm báo động giả. Quyền xem cảnh báo và dữ liệu audit cũng phải được phân quyền, tránh cho hệ thống giám sát trở thành đường đọc dữ liệu nhạy cảm giữa các tenant.

## 7. Kiểm thử kiểm toán việc cấp role

Ngoài kiểm thử kết quả `allow/deny` của API, hãy kiểm thử **sự tương ứng giữa trạng thái quyền và bằng chứng audit**:

| Tình huống | Kỳ vọng đối với phân quyền | Kỳ vọng đối với audit |
| --- | --- | --- |
| Admin hợp lệ cấp role cho target cùng tenant/scope | Tạo một assignment hiệu lực | Có đúng một sự kiện `granted` với actor, target, tenant, role, scope và trạng thái sau commit |
| Người không có quyền yêu cầu cấp role | Trả 403, không thay đổi dữ liệu | Có sự kiện `grant_denied` với lý do chuẩn hóa; không có `granted` |
| Yêu cầu cấp role vượt tenant | Bị từ chối ở server | Có dấu vết nỗ lực, không lộ dữ liệu tenant đích cho caller |
| Gửi lại request thành công | Không sinh assignment trùng | Không ghi một lần `granted` thứ hai cho cùng thay đổi thực tế |
| Giao dịch ghi audit lỗi | Không được commit assignment nếu audit là điều kiện bắt buộc | Không xuất hiện `granted` giả hoặc trạng thái lệch |
| Hai request đồng thời cấp cùng role/scope | Không có hai assignment active | Audit phản ánh đúng một lần tạo thực tế, các lần còn lại là retry/no-op |
| Thu hồi role đã có | Quyền hết hiệu lực theo cơ chế thực thi | Có `revoked`, cùng `assignment_id`, trước/sau chính xác |
| Worker outbox gửi lặp | Dữ liệu quyền không đổi | SIEM/consumer xử lý lặp theo `event_id` |
| Sửa role definition sau khi cấp | Quyền hiệu lực có thể thay đổi | Có audit riêng cho role/policy change và liên kết phiên bản để điều tra |

Với test tích hợp, nên xác nhận kết quả bằng cách truy vấn **bảng assignment và bảng audit** sau khi giao dịch hoàn tất, không chỉ kiểm tra response hoặc mock đã được gọi. Các test an ninh trọng yếu gồm IDOR (đổi `targetId`), leo thang role, vượt tenant, vượt scope, tự cấp role và truy cập trực tiếp API bỏ qua giao diện quản trị.

## 8. Bài tập thực hành

Một ứng dụng SaaS có tenant `t_red`, dự án `p_alpha`, người quản lý `u_mgr` và nhân viên `u_dev`. `u_mgr` được cấp quyền quản lý role trong `p_alpha` nhưng **không** có quyền cấp `tenant_owner` hay thay đổi vai trò ở `t_blue`.

Hãy thiết kế luồng xử lý và audit cho ba request:

1. `u_mgr` cấp `project_viewer` cho `u_dev` trong `p_alpha`.
2. `u_mgr` cấp `tenant_owner` cho chính mình ở `t_red`.
3. `u_mgr` cấp `project_viewer` cho một người dùng chỉ thuộc `t_blue`.

**Đáp án tham khảo:** Request 1 có thể thành công nếu target, role và policy đều hợp lệ; ghi một `granted` sau commit, gồm tenant `t_red` và scope `p_alpha`. Request 2 phải bị từ chối theo quyền được phép cấp và quy tắc tự cấp đặc quyền; ghi `grant_denied`, không tạo assignment. Request 3 bị chặn ở kiểm tra membership/tenant và ghi yêu cầu bị từ chối theo chính sách logging, tránh trả chi tiết nội bộ về người dùng tenant khác. Thử gửi lại request 1 và chạy hai request 1 đồng thời: chỉ một assignment active và một sự kiện thay đổi thực tế được tạo.

Khi tự triển khai, hãy trả lời thêm: *Điều gì xảy ra nếu audit DB hoặc outbox bị lỗi? Nếu worker gửi lại cùng event thì sao? Ai có quyền xem và xóa audit? Khi role `project_viewer` đổi định nghĩa, làm thế nào chứng minh quyền của `u_dev` tại thời điểm trước đó?*

## 9. Những nguyên tắc cần ghi nhớ

Một cơ chế audit role assignment đáng tin cậy phải ghi rõ **actor, target, role, scope, tenant, quyết định, kết quả, thời điểm và ngữ cảnh điều tra**. Audit được sinh ở luồng thực thi server, liên kết với trạng thái assignment đã commit, chống ghi trùng và bảo vệ khỏi sửa/xóa trái phép. Hệ thống cũng cần ghi nhận các nỗ lực bị từ chối và lịch sử role/policy liên quan, để kiểm toán có thể chứng minh không chỉ *quyền đã thay đổi*, mà còn *vì sao sự thay đổi đó được cho phép*.
