# Audit role removal: kiểm toán việc thu hồi vai trò

## Mục tiêu bài học

Trong chương **Audit** của module **SECURITY_AUTHORIZATION_FUNDAMENTALS**, chúng ta học cách tạo bằng chứng đáng tin cậy khi **một role được gỡ khỏi một chủ thể**. Đây là thao tác nhạy cảm của hệ thống phân quyền: một thay đổi nhỏ trong bảng gán role có thể ảnh hưởng tới quyền đọc, sửa, xuất, quản trị tài nguyên, kể cả quyền trên từng đối tượng và tenant.

Học xong bài này, bạn có thể:

- Xác định **ai** yêu cầu gỡ role, **role nào** bị gỡ khỏi **ai**, trong **phạm vi nào**, **vì sao**, và thao tác **đã thật sự xảy ra** hay bị từ chối.
- Phân biệt việc **gỡ một role assignment** với xóa định nghĩa role, vô hiệu hóa tài khoản và thu hồi **quyền có hiệu lực**.
- Thiết kế audit event gắn với **subject, action, resource, context**; ghi tách actor, target, người duyệt và workload thực thi.
- Ghi sự kiện nhất quán với thay đổi dữ liệu, chịu được retry, lỗi và xử lý bất đồng bộ.
- Kiểm tra tính toàn vẹn, quyền truy cập audit log và thời điểm các session/token/cache ngừng cho phép quyền cũ.
- Xây dựng ma trận kiểm thử cho tình huống ALLOW, DENY, khác tenant, role đặc quyền, thao tác đồng thời và sự cố hệ thống.

## 1. Hiểu đúng “role removal”

Giả sử Alice là quản trị viên của tenant `t-a`. Alice yêu cầu gỡ role `billing-admin` khỏi Bob:

```http
DELETE /tenants/t-a/users/usr-bob/roles/billing-admin
Authorization: Bearer <access-token>
```

Nếu thao tác thành công, bản ghi gán role `(Bob, billing-admin, tenant t-a)` bị loại bỏ theo quy tắc của hệ thống. Tuy nhiên, một thông báo “Role removed successfully” không đủ làm bằng chứng, vì còn nhiều câu hỏi:

- Alice có quyền thực hiện `role:revoke` trong tenant `t-a` không? Có hạn chế phân tách nhiệm vụ hay yêu cầu phê duyệt?
- Bob có thực sự được gán role này trong đúng tenant trước đó không?
- Bản ghi gán role đã được cập nhật/thu hồi thành công hay transaction bị rollback?
- Bob còn nhận quyền tương đương từ **role khác, nhóm, grant trực tiếp, quan hệ trên đối tượng** hoặc token/session đã cấp trước đó không?
- Có đủ thông tin để điều tra về sau mà không cần tin vào lời người thực hiện?

**Audit role removal** là chuỗi ghi nhận có kiểm chứng về **yêu cầu, quyết định phân quyền, kết quả thay đổi role assignment và trạng thái có liên quan**. Audit không phải chỉ thêm dòng văn bản “admin đã xóa role” vào log ứng dụng.

### Gỡ role khác gì với gỡ quyền?

| Thao tác | Điều thay đổi | Điều không thể tự suy ra |
| --- | --- | --- |
| Gỡ một **role assignment** | Một liên kết giữa principal và role trong phạm vi xác định | Principal không còn quyền tương đương ở mọi nguồn khác |
| Xóa **role definition** | Định nghĩa role và tập permission có thể bị thay đổi/xóa | Đây là cùng một loại sự kiện với gỡ role khỏi một user |
| Vô hiệu hóa user | Trạng thái tài khoản hoặc khả năng xác thực | Mọi token/session cũ đều đã bị thu hồi tức thì |
| Thu hồi **direct permission** | Một grant permission cụ thể | Mọi role gián tiếp đã mất |
| Thu hồi **effective access** | Quyết định quyền thực tế chuyển từ ALLOW sang DENY trong ngữ cảnh cụ thể | Chỉ cần xóa một dòng role assignment là đủ |

Bài này tập trung vào **gỡ role assignment**; nếu tổ chức có thay đổi định nghĩa role, nhóm hoặc direct permission, cần sự kiện audit riêng theo cùng nguyên tắc.

## 2. Mô hình đối tượng cần kiểm toán

Một bản ghi gán role có thể được biểu diễn như sau:

```text
role_assignment = {
  assignment_id: "ra-2088",
  principal: { type: "user", id: "usr-bob" },
  role: { id: "billing-admin", version: "v3" },
  scope: { tenant_id: "t-a", resource_type: "tenant", resource_id: "t-a" },
  granted_at: "2026-10-01T02:00:00Z",
  granted_by: "usr-ops-04"
}
```

Trong hệ thống RBAC đa tenant, **cùng tên role** có thể được gán nhiều lần ở các phạm vi khác nhau. Ví dụ Bob có `viewer` tại dự án `p-1` nhưng không có `viewer` tại `p-2`. Vì vậy sự kiện thu hồi phải định danh **đúng assignment** hoặc đủ khóa duy nhất gồm principal, role và scope. Không nên chỉ ghi `user=bob, role=viewer`.

Xem quyết định phân quyền cho thao tác gỡ role:

| Thành phần | Ví dụ | Câu hỏi |
| --- | --- | --- |
| **Subject/actor** | Alice, hoặc service `iam-sync-worker` | Danh tính đã xác thực? Có đang impersonate hoặc được ủy quyền không? |
| **Action** | `role_assignment:revoke` | Caller có quyền thu hồi loại role này trong phạm vi hiện tại không? |
| **Resource** | Assignment `ra-2088`, principal Bob, role `billing-admin` | Assignment có đúng target, role và scope yêu cầu không? |
| **Context** | Tenant `t-a`, phiên quản trị, ticket phê duyệt, thời điểm, phiên bản policy | Có đáp ứng giới hạn ABAC, ownership, quy tắc quản trị và separation of duties không? |

Kiểm tra của server phải xét cả quyền của actor và ràng buộc trên tài nguyên: chỉ có scope `roles:write` ở tenant A **không** cho phép tác động role ở tenant B. Quyền làm việc trên **đối tượng** có thể còn giới hạn theo team, dự án hoặc loại role.

## 3. Tách các vai trò trong bằng chứng audit

Khi Alice gỡ role của Bob, **actor là Alice** và **target principal là Bob**. Nếu API chạy trong một service thì service đó là **enforcement point/workload**, không phải mặc định là người chủ động ra quyết định.

| Danh tính | Ý nghĩa | Giá trị minh họa |
| --- | --- | --- |
| `actor` | Người hoặc workload **thực sự khởi tạo** hành động đang ghi | `user:alice` |
| `target_principal` | Chủ thể **bị thay đổi gán role** | `user:bob` |
| `role_assignment` | Liên kết role đã được chọn thu hồi | `ra-2088` |
| `executor_service` | Service thực thi thay đổi | `identity-service` |
| `effective_subject` | Chủ thể mà quyền được áp dụng trong luồng ủy quyền | Alice khi thao tác trực tiếp |
| `approved_by` | Người/phê duyệt theo workflow, nếu chính sách yêu cầu | `user:security-manager` |
| `initiated_by` | Người khởi tạo job trước đó nếu thao tác chạy bất đồng bộ | `user:alice` |

**Impersonation:** Carol là nhân viên hỗ trợ được phép thao tác thay Alice. Audit phải giữ `actor=Carol`, `effective_subject=Alice` và `target_principal=Bob` cùng bằng chứng của phiên impersonation. Ghi `actor=Alice` trong trường hợp này sẽ quy trách nhiệm sai.

**Tác vụ tự động:** nếu `iam-sync-worker` thu hồi role do đồng bộ nguồn nhân sự, actor của lần thực thi là workload đó; có thể thêm `source_system`, `job_id` và `initiated_by` nếu có dữ liệu đã được xác thực. Trường `requested_by` trong payload không phải bằng chứng danh tính.

## 4. Phải audit những mốc sự kiện nào?

Ghi một sự kiện thành công thôi sẽ bỏ sót các lần cố gắng thu hồi trái phép, lỗi policy và việc hệ thống chưa thực sự áp dụng thu hồi. Một mô hình hợp lý:

| Mốc | Ví dụ `event_type` | Nội dung cần biết |
| --- | --- | --- |
| Nhận yêu cầu có ý nghĩa bảo mật | `role_assignment.revoke_requested` (nếu cần) | Actor, target, scope, request ID; **chưa kết luận thay đổi** |
| Quyết định phân quyền | `authorization.decision` | `ALLOW`, `DENY` hoặc `INDETERMINATE`; reason và policy version |
| Thay đổi đã commit | `role_assignment.revoked` | Assignment thực sự được thu hồi, bằng chứng commit, revision của dữ liệu |
| Thao tác bị chặn hoặc lỗi | `role_assignment.revoke_failed` | Phân loại: không đủ quyền, vi phạm chính sách, xung đột, lỗi hạ tầng |
| Tác động tới hiệu lực quyền | `access_invalidation.requested` / `completed` | Cache/session/token bị làm mất hiệu lực theo khả năng hệ thống |

Đây là **các loại sự kiện có thể thiết kế**, không phải yêu cầu phải luôn phát sinh đủ năm loại cho mỗi request. Mục tiêu là phân biệt rõ **attempt, authorization, committed change** và **downstream effects**.

Các trạng thái thường gặp:

- **DENY:** actor không được phép hoặc thiếu phê duyệt; không có role assignment nào bị thay đổi.
- **NOT_FOUND / NOT_VISIBLE:** assignment không tồn tại hoặc không thuộc phạm vi actor được biết. Phản hồi công khai nên tuân thủ chính sách che giấu tài nguyên; audit nội bộ có thể ghi loại lý do nếu được phép.
- **NO_CHANGE:** assignment đã bị gỡ trước đó, request lặp lại. Không ghi sự kiện `revoked` lần thứ hai nếu không có thay đổi thật.
- **COMMITTED:** transaction thay đổi dữ liệu đã hoàn tất; audit phải gắn được với đúng thay đổi.
- **FAILED / ROLLED_BACK:** không có thay đổi cuối cùng; không được ghi thành công như thể đã commit.

Với `DELETE`, trả `204` cho trạng thái “đã vắng mặt” có thể phù hợp với API idempotent; nhưng audit vẫn cần phân biệt **thay đổi thật** với **request lặp lại không tạo thay đổi**, tránh đếm sai số lần thu hồi.

## 5. Thiết kế schema sự kiện có cấu trúc

Ví dụ sau mô tả **sự kiện thu hồi đã commit**, không chứa access token hay thông tin cá nhân không cần thiết:

```json
{
  "event_id": "evt-91d0",
  "schema_version": 1,
  "event_type": "role_assignment.revoked",
  "occurred_at": "2026-11-28T08:12:34Z",
  "request_id": "req-6a2",
  "operation_id": "op-2041",
  "trace_id": "trace-e71",
  "actor": {
    "kind": "user",
    "id": "usr-alice",
    "issuer": "corporate-idp"
  },
  "effective_subject": {
    "kind": "user",
    "id": "usr-alice"
  },
  "executor_service": "identity-service",
  "action": "role_assignment:revoke",
  "target_principal": {
    "kind": "user",
    "id": "usr-bob"
  },
  "role_assignment": {
    "assignment_id": "ra-2088",
    "role_id": "billing-admin",
    "scope_type": "tenant",
    "tenant_id": "t-a",
    "scope_id": "t-a"
  },
  "decision": "ALLOW",
  "outcome": "COMMITTED",
  "reason_code": "ADMIN_REVOKE",
  "policy_version": "authz-v17",
  "change_revision": 309,
  "approval_ref": "approval-847",
  "source": "admin-console"
}
```

Schema cần đáp ứng các câu hỏi điều tra “**ai, gỡ gì, khỏi ai, ở đâu, lúc nào, do quyền nào, có thành công không?**”.

### Các trường quan trọng

| Trường | Vai trò |
| --- | --- |
| `event_id` | ID duy nhất của sự kiện; dùng phát hiện bản ghi trùng khi xử lý lại |
| `operation_id`, `request_id`, `trace_id` | Liên kết retry, tác vụ và các service trong một luồng |
| `occurred_at` | Thời gian nghiệp vụ của sự kiện, UTC; tách với thời điểm collector nhận log |
| `actor`, `effective_subject` | Phân biệt người thực hiện với người được đại diện |
| `target_principal` | Người/service bị thu hồi role; **không nhầm với actor** |
| `role_assignment.assignment_id` | Chỉ đúng liên kết được thay đổi; giữ role/scope để đọc về sau |
| `action`, `decision`, `outcome` | Phân biệt kiểm tra quyền với kết quả commit |
| `policy_version` | Phiên bản chính sách đã đưa ra quyết định |
| `change_revision` | Mốc thay đổi dữ liệu để liên kết thứ tự khi nhiều cập nhật đồng thời |
| `approval_ref`, `reason_code` | Căn cứ có kiểm soát nếu quy trình yêu cầu |
| `source`, `executor_service` | Kênh khởi tạo và thành phần thực thi |

Không nhất thiết lưu **toàn bộ bảng permission trước và sau** trong sự kiện; điều đó thường dư thừa, khó bảo vệ và dễ sai khi có policy/role kế thừa. Nhưng nên đủ thông tin nhận biết **assignment bị xóa**, nguồn và phạm vi, cùng revision để tái dựng trạng thái lịch sử từ dữ liệu hoặc snapshot đã được lưu trữ tin cậy.

Nếu thu hồi role cấp **quyền quản trị cao** hoặc áp dụng cho nhiều target, có thể mở rộng schema với `batch_id`, số đối tượng, kết quả từng assignment và phê duyệt. Không ghi một event chung “đã xóa 100 role” nếu không thể xác định **100 assignment nào** đã đổi.

## 6. Luồng xử lý có kiểm chứng

```mermaid
sequenceDiagram
    autonumber
    actor A as Quản trị viên Alice
    participant API as Role Management API
    participant PDP as Policy / Membership
    participant DB as Role DB
    participant OB as Audit Outbox
    participant COL as Audit Collector
    A->>API: Yêu cầu gỡ role của Bob trong tenant A
    API->>API: Xác thực actor và tenant
    API->>PDP: role_assignment:revoke + resource + context
    PDP-->>API: ALLOW hoặc DENY
    alt DENY / không xác định
        API->>COL: Ghi attempt/decision theo policy
        API-->>A: 403 hoặc lỗi phù hợp
    else ALLOW
        API->>DB: Transaction: lock, xác nhận assignment và scope
        DB-->>API: Assignment hợp lệ
        API->>DB: Thu hồi role assignment
        API->>OB: Tạo audit event trong cùng transaction
        DB-->>API: COMMIT
        OB-->>COL: Gửi sự kiện có retry và chống trùng
        API-->>A: 204 / kết quả đã commit
    end
```

Không lấy dấu hiệu “đã gọi hàm DELETE” làm bằng chứng thành công. Bằng chứng `role_assignment.revoked` phải đến từ **sự thay đổi thực sự đã commit** và có thể liên kết tới transaction/version dữ liệu.

### 6.1. Kiểm tra quyền trước khi xóa

Tại server sở hữu role assignment, xác thực actor từ **session/token/workload identity đã kiểm chứng**. Kiểm tra ít nhất:

1. **Permission:** actor có quyền `role_assignment:revoke` trong scope này.
2. **Tenant và resource:** assignment được chọn nằm đúng tenant/đối tượng actor được phép quản lý.
3. **Loại role:** role nhạy cảm có thể cần quyền riêng, phê duyệt hoặc giới hạn cấp bậc.
4. **Ràng buộc nghiệp vụ:** không gỡ role của quản trị viên cuối cùng, không tự thu hồi vai trò làm mất khả năng quản lý nếu chính sách cấm.
5. **Ngữ cảnh thay đổi:** yêu cầu có lý do/ticket, approval, step-up authentication hoặc separation of duties nếu cần.

RBAC xác định quyền thao tác; ABAC thêm thuộc tính tenant, actor, role và trạng thái; quyền cấp đối tượng xác định assignment cụ thể được tác động. **Client gửi `tenant_id` hoặc `actor_id` trong JSON không tự biến chúng thành dữ liệu tin cậy.**

### 6.2. Giữ audit đồng bộ với transaction

Rủi ro phổ biến:

```text
DELETE role_assignment  -> COMMIT
ghi audit event         -> ERROR / collector mất kết nối
```

Kết quả: quyền đã thay đổi nhưng không còn bằng chứng audit đáng tin. Một cách xử lý thông dụng là **transactional outbox**: thu hồi assignment và thêm sự kiện vào bảng outbox **trong cùng transaction**; collector chuyển tiếp về kho audit bất đồng bộ, retry khi lỗi và xử lý trùng bằng `event_id`. Điều này đảm bảo **dữ liệu thay đổi và ý định phát hành event được commit cùng nhau** trong một DB transaction. Nó không tự bảo đảm thời điểm collector nhận event hoặc không có trùng lặp khi chuyển tiếp.

Ví dụ TypeScript/SQL giả định `db.transaction` và `tx.oneOrNone` cung cấp transaction của cùng database:

```typescript
type VerifiedActor = {
  id: string;
  kind: "user" | "service";
  tenantId: string;
};

async function revokeRole(input: {
  assignmentId: string;
  tenantId: string;
  operationId: string;
}, actor: VerifiedActor): Promise<"REVOKED" | "NO_CHANGE"> {
  return db.transaction(async (tx) => {
    // Chỉ tra cứu assignment trong tenant đã được cho phép.
    const assignment = await tx.oneOrNone(
      `SELECT id, role_id, principal_id, tenant_id, revision
       FROM role_assignments
       WHERE id = $1 AND tenant_id = $2
       FOR UPDATE`,
      [input.assignmentId, input.tenantId]
    );

    // Kiểm tra quyền trên đúng role, target và scope, bằng ngữ cảnh tin cậy.
    // authorizeRevoke phải kiểm tra actor, policy và hạn chế quản trị.
    const decision = await authorizeRevoke({
      tx, actor, tenantId: input.tenantId, assignment
    });
    if (decision !== "ALLOW") {
      throw new ForbiddenError(); // Audit attempt/decision qua cơ chế riêng.
    }
    if (!assignment) return "NO_CHANGE";

    const removed = await tx.oneOrNone(
      `DELETE FROM role_assignments
       WHERE id = $1 AND tenant_id = $2 AND revision = $3
       RETURNING id`,
      [assignment.id, assignment.tenant_id, assignment.revision]
    );
    if (!removed) throw new ConflictError();

    const eventId = newUuid();
    const event = {
      event_id: eventId,
      event_type: "role_assignment.revoked",
      actor: { kind: actor.kind, id: actor.id },
      action: "role_assignment:revoke",
      target_principal: assignment.principal_id,
      role_assignment: {
        assignment_id: assignment.id,
        role_id: assignment.role_id,
        tenant_id: assignment.tenant_id
      },
      operation_id: input.operationId,
      decision: "ALLOW",
      outcome: "COMMITTED"
    };

    await tx.none(
      `INSERT INTO audit_outbox(event_id, event_type, payload)
       VALUES ($1, $2, $3)`,
      [eventId, event.event_type, JSON.stringify(event)]
    );
    return "REVOKED";
  });
}
```

**Giới hạn của ví dụ:** `authorizeRevoke` cần dùng nguồn quyền đáng tin cậy và xử lý điều kiện đồng thời; phần kiểm tra policy bên ngoài transaction (nếu có) cần cơ chế tránh **TOCTOU** giữa lúc kiểm quyền và lúc ghi. Trong hệ thống thực, phải quy định cách audit cả **lần thử bị từ chối**, bởi một transaction bị rollback sẽ rollback cả outbox nằm trong transaction đó. Cũng cần bảo đảm ràng buộc tenant của actor trước khi tìm assignment; `NO_CHANGE` chỉ được trả nếu chính sách cho phép nói rằng assignment không còn.

Một bộ xử lý outbox cần lưu event bền vững, retry, áp dụng khóa duy nhất theo `event_id` ở collector và theo dõi backlog. Event nên chứa dữ liệu lịch sử cần thiết tại thời điểm commit; nếu collector về sau chỉ lookup assignment đã bị xóa, có thể mất role/scope gốc.

### 6.3. Retry và thay đổi đồng thời

Nếu request bị timeout sau khi transaction commit, client có thể gửi lại. Lần thứ hai không còn assignment:

- Không phát sinh **thêm một sự kiện revoked** nếu không có thay đổi mới.
- Có thể ghi một **attempt/NO_CHANGE** có cùng `operation_id` hoặc idempotency key để người vận hành hiểu đây là retry.
- Phản hồi HTTP idempotent có thể vẫn là `204`, nhưng audit phải thể hiện rõ lịch sử thực tế.

Nếu hai quản trị viên cùng gỡ một assignment, locking/version hoặc điều kiện cập nhật phải đảm bảo chỉ một thay đổi thực sự được commit. Nếu thực thi xóa nhiều assignment theo lô, phải ghi kết quả **theo từng assignment**, kể cả các mục thất bại một phần nếu nghiệp vụ cho phép partial success.

## 7. Thu hồi role và thời điểm quyền thực sự hết hiệu lực

Một điểm quan trọng trong audit là **đã gỡ role không đồng nghĩa mọi request đang hoạt động đều mất quyền ngay lập tức**.

Ví dụ Bob có `billing-admin` trong DB; Alice gỡ assignment lúc 10:00:00. Nhưng:

- **Access token/JWT** phát trước đó còn claim role cũ và chưa hết hạn.
- **Cache quyết định phân quyền** của API/PDP vẫn lưu `ALLOW`.
- **Session** đã được tạo và đang hoạt động.
- Bob có role quyền tương đương thông qua **group**, **role khác**, hoặc grant trực tiếp.
- Tác vụ export được đưa vào queue trước khi thu hồi có thể chạy sau đó.

Vì vậy audit nên phân biệt **thời điểm dữ liệu role thay đổi** với **thời điểm cơ chế thực thi đã làm mới hoặc vô hiệu hóa quyền**.

```mermaid
flowchart LR
    A[Gỡ assignment và commit] --> B[Phát role_assignment.revoked]
    B --> C[Invalidate cache / cập nhật policy]
    B --> D[Thu hồi session hoặc token nếu hỗ trợ]
    C --> E[Đánh giá lại effective permission]
    D --> E
    E --> F[Kiểm tra quyền bằng request mới]
```

Các mốc `access_invalidation.requested`, `completed`, `failed` có thể được ghi thêm với `operation_id` liên kết nếu tổ chức yêu cầu chứng minh SLA thu hồi. Khi cần **thu hồi tức thời**, chỉ phát sự kiện không đủ: phải chọn chiến lược thực thi như tra quyền hiện hành, introspection, denylist/revocation, token TTL ngắn và invalidation phù hợp. Với hệ thống không thể thu hồi mọi token ngay, cần ghi rõ khoảng trễ và rủi ro còn lại.

**Kiểm tra quyền có hiệu lực:** sau khi gỡ `billing-admin`, Bob vẫn có thể đọc hóa đơn nếu còn `billing-viewer`. Audit kết luận chính xác là “đã gỡ một assignment”, không tùy tiện ghi “Bob không còn bất kỳ quyền billing nào”.

## 8. Bảo vệ giá trị chứng cứ của audit

Audit log có thể dùng cho điều tra, đối soát quyền, phát hiện lạm dụng hoặc chứng minh quy trình. Để đáng tin:

- **Không để actor tự ghi sự kiện thành công.** Server tạo từ danh tính đã xác thực, quyết định policy và kết quả transaction. Header như `X-Actor: admin` không được dùng làm bằng chứng.
- **Chống sửa đổi/xóa trái phép.** Giới hạn quyền ghi, đọc, xóa; dùng lưu trữ bất biến/chống sửa đổi hoặc ký/hash chain theo mức độ yêu cầu; theo dõi thay đổi cấu hình và hành vi quản trị log.
- **Bảo đảm khả năng truy xuất.** Có `event_id`, `operation_id`, timestamp UTC, phiên bản schema/policy và tương quan đa service. Đồng bộ đồng hồ và ghi nhận thời điểm collector nhận event.
- **Giới hạn dữ liệu nhạy cảm.** Ưu tiên ID nội bộ ổn định; tránh access token, cookie, password, email cá nhân, lý do HR nhạy cảm hoặc payload phê duyệt đầy đủ. Có thể ghi `approval_ref` dẫn tới tài liệu bị hạn chế quyền.
- **Bảo vệ truy cập theo nhiệm vụ.** Không cho quản trị viên tenant A đọc audit của tenant B; log hệ thống có thể cần phân quyền riêng với người được quyền đổi role.
- **Giữ theo chính sách retention.** Xác định thời hạn lưu, sao lưu/khôi phục, xử lý dữ liệu cá nhân và khả năng truy vấn sự kiện lịch sử; không giả định mọi log được giữ vô hạn.

Một event thất bại như `reason_code=ROLE_PROTECTED` có thể tiết lộ thông tin nội bộ. API công khai có thể trả `403` hoặc `404` nhất quán theo chính sách che giấu resource, còn **reason chi tiết chỉ xuất hiện ở audit nội bộ có phân quyền**.

### Audit và quyền tách biệt

Người có `role_assignment:revoke` không mặc nhiên có quyền `audit:delete` hoặc `audit:rewrite`. Tốt hơn nên phân tách vai trò vận hành: người thực thi thay đổi, người xét duyệt khi cần và người điều tra/đối soát chứng cứ. Điều này giảm khả năng một actor vừa thay đổi quyền vừa xóa dấu vết.

## 9. Kế hoạch đối soát sau thay đổi

Khi kiểm tra lịch sử gán role, một sự kiện `role_assignment.revoked` nên đối chiếu được với:

1. **Trạng thái trước commit:** assignment tồn tại và thuộc scope nào? Có revision hoặc bản ghi lịch sử phù hợp không?
2. **Thay đổi đã commit:** bản ghi đã bị xóa/đánh dấu revoked, commit/change revision là gì?
3. **Actor và policy:** ai đã được xác thực, chính sách nào cho phép, có approval hợp lệ không?
4. **Hệ quả:** cache/session/token được làm mới theo SLA nào? Có job quyền cũ còn chạy không?
5. **Trạng thái sau:** effective permission của target thay đổi ra sao, còn nguồn quyền nào khác?

Nếu có log `revoked` nhưng assignment vẫn tồn tại, hoặc assignment biến mất mà không có event có thể truy xuất, đó là **tín hiệu cần điều tra**. Tuy nhiên, với soft-delete, migration, đồng bộ SCIM/IdP và retry, cần đối chiếu đúng loại nguồn và quy trình; không mặc nhiên kết luận có tấn công từ một bất nhất đơn lẻ.

Một truy vấn đối soát khái niệm:

```sql
-- Tìm những assignment đã được thu hồi trong lịch sử,
-- kèm sự kiện audit liên quan; schema minh họa.
SELECT h.assignment_id, h.revoked_at, a.event_id, a.actor_id
FROM role_assignment_history AS h
LEFT JOIN role_audit_events AS a
  ON a.assignment_id = h.assignment_id
 AND a.event_type = 'role_assignment.revoked'
 AND a.change_revision = h.change_revision
WHERE h.revoked_at >= $1 AND h.revoked_at < $2;
```

Những dòng có `event_id IS NULL` cần được phân loại và điều tra. Không dùng riêng trạng thái hiện tại của bảng active assignments để tái dựng toàn bộ lịch sử, vì bản ghi đã xóa có thể không còn nữa.

## 10. Ma trận kiểm thử audit role removal

Chuẩn bị tenant A/B, Alice là quản trị viên tenant A, Bob là nhân viên A, Carol là quản trị viên B, một role đặc quyền `billing-admin` và một role thông thường `viewer`. Kiểm tra **response + dữ liệu assignment + audit event**, không chỉ status HTTP.

| Trường hợp | Thay đổi dữ liệu | Audit kỳ vọng |
| --- | --- | --- |
| Alice có quyền gỡ `viewer` của Bob trong tenant A | Assignment đúng scope bị thu hồi | Một `role_assignment.revoked` có actor Alice, target Bob, role và tenant A, outcome=COMMITTED |
| Alice thiếu quyền `role_assignment:revoke` | Không thay đổi | Decision=DENY và event attempt phù hợp; không có `revoked` |
| Alice thử gỡ role của Carol trong tenant B | Không thay đổi | Ghi actor Alice, scope yêu cầu, lý do khác tenant chỉ trong audit được bảo vệ |
| Client gửi `X-Actor: security-admin` giả | Không được tin header | Actor lấy từ xác thực thật; nếu token không hợp lệ actor=null |
| Alice gỡ role đặc quyền cần approval nhưng không có approval | Không thay đổi | DENY với reason phù hợp; không gắn approval giả |
| Alice gỡ role của quản trị viên cuối cùng, policy cấm | Không thay đổi | DENY theo business rule; đủ bằng chứng giải thích |
| Gỡ assignment không tồn tại / retry sau commit | Không tạo thay đổi mới | NO_CHANGE/attempt hoặc kết quả idempotent; không thêm `revoked` giả |
| Request timeout sau commit, retry cùng `operation_id` | Chỉ một thay đổi | Có thể đối chiếu sự kiện với operation/retry; không nhân đôi thành công |
| Hai admin gỡ cùng assignment đồng thời | Một thay đổi thực | Chỉ một event commit; request còn lại có kết quả xung đột/NO_CHANGE |
| DB rollback sau khi tạo outbox trong transaction | Không thay đổi | Không phát event `revoked` thành công |
| Collector ngắt kết nối sau commit | Assignment đã bị gỡ | Outbox giữ sự kiện để retry; có giám sát backlog |
| Đồng bộ IdP/SCIM thu hồi role bằng worker | Theo chính sách | Actor=workload, source=sync, target/assignment đầy đủ |
| Impersonation từ Carol thay Alice | Chỉ đổi khi có ủy quyền | Actor Carol, effective subject Alice, target Bob, delegation được ghi |
| Bob còn role `billing-viewer` sau khi mất `billing-admin` | Admin assignment bị gỡ | Audit phản ánh đúng assignment bị gỡ; không ghi sai “mất hết quyền” |
| Token/cache vẫn chứa quyền cũ | Role assignment đã gỡ | Sự kiện invalidation và thử kiểm tra quyền mới cho thấy độ trễ thực tế |
| Audit event có dữ liệu cá nhân/secret | Không phụ thuộc | Test kiểm tra schema không ghi token, cookie hoặc dữ liệu nhạy cảm ngoài mức cho phép |

### Ví dụ kiểm thử tích hợp (pseudocode)

```typescript
const assignmentId = "ra-2088";
const operationId = "op-test-001";

await asUser("alice").delete(
  `/tenants/t-a/role-assignments/${assignmentId}`,
  { headers: { "Idempotency-Key": operationId } }
);

const events = await auditStore.find({
  eventType: "role_assignment.revoked",
  operationId
});

expect(events).toHaveLength(1);
expect(events[0].actor.id).toBe("alice");
expect(events[0].target_principal.id).toBe("bob");
expect(events[0].role_assignment.assignment_id).toBe(assignmentId);
expect(events[0].role_assignment.tenant_id).toBe("t-a");
expect(events[0].outcome).toBe("COMMITTED");
expect(events[0]).not.toHaveProperty("access_token");

// Gửi lại cùng operation; không tạo thêm sự kiện thu hồi thành công.
await retrySameRequest(operationId, assignmentId);
expect(await auditStore.countRevokedEvents(operationId)).toBe(1);
```

Đoạn kiểm thử giả định API có cơ chế idempotency và kho audit truy vấn được trong môi trường thử nghiệm. Nếu sản phẩm không có `Idempotency-Key`, cần dùng request/operation identity và logic chống trùng tương ứng, không sao chép phần giả định đó vào production mà không thiết kế.

## 11. Bài tập tình huống

Hệ thống SaaS có ba tenant. Người dùng Minh là admin tenant A, Lan là admin tenant B và Huy có role `project-editor` trên dự án `A-P1` thuộc tenant A. Một công cụ quản lý quyền cho phép Minh gỡ role của Huy. Sau đó người vận hành phát hiện Huy vẫn sửa được tài liệu trong `A-P1` một lúc dù audit đã có dòng “Minh removed project-editor”.

Hãy phân tích theo các câu hỏi:

1. Dòng audit hiện tại thiếu những trường nào để chứng minh **đúng role assignment** đã bị thu hồi?
2. Nếu Minh thực ra chỉ có quyền trong tenant B, kết quả phân quyền và audit phải là gì?
3. Có thể tồn tại những đường quyền khác khiến Huy vẫn sửa được tài liệu: role khác, nhóm, permission trực tiếp, policy theo quan hệ, token hay cache?
4. Làm sao chứng minh transaction role removal đã commit, event đã được collector nhận và invalidation đã chạy?
5. Nếu retry xảy ra khi response bị mất, làm sao tránh ghi hai lần “revoked”?
6. Cần kiểm thử như thế nào để xác nhận quyền thay đổi trong khoảng thời gian yêu cầu?

**Tự đánh giá:** câu trả lời tốt phân biệt rõ **actor Minh**, **target Huy**, **role assignment tại A-P1**, **quyết định phân quyền**, **kết quả commit**, **bằng chứng audit** và **quyền có hiệu lực sau khi thu hồi**.

## Kết luận

Một lần **audit role removal** đáng tin cậy cho biết **ai thu hồi role nào khỏi chủ thể nào, trong phạm vi nào, dựa trên quyết định chính sách nào, và thay đổi nào thực sự đã commit**. Phải bảo vệ bằng chứng đó trước giả mạo, chỉnh sửa và mất mát; đồng thời theo dõi hiệu lực thực tế của thu hồi trong môi trường có token, cache và nhiều nguồn cấp quyền. Đây là cơ sở để kiểm toán RBAC/ABAC, quyền cấp đối tượng và tenant trong hệ thống phân quyền vận hành ở server.
