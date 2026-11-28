# Audit permission change: kiểm toán mọi thay đổi quyền truy cập

Khi một thành viên được nâng từ **reader** lên **admin**, hệ thống vừa thay đổi phạm vi dữ liệu và hành động mà người đó có thể truy cập. Nếu sau này xuất hiện sự cố, câu hỏi cần trả lời không chỉ là “Ai đang có quyền admin?” mà còn là **ai đã cấp quyền đó, khi nào, trong tenant nào, dựa trên quyền hạn nào, quyền trước và sau khác nhau ra sao, thao tác có được áp dụng thành công hay không**.

**Audit permission change** là cơ chế ghi nhận những sự kiện thay đổi quyền ở dạng có cấu trúc, đáng tin cậy và có khả năng đối chiếu. Đây là nội dung chương **Audit** thuộc module **SECURITY_AUTHORIZATION_FUNDAMENTALS**. Bài tập trung vào RBAC, ABAC, quyền cấp đối tượng, giới hạn tenant, việc kiểm tra quyền tại server, bảo vệ lịch sử kiểm toán và kiểm thử các lỗi truy cập như leo thang đặc quyền hoặc thay đổi quyền chéo tenant.

## 1. Vì sao thay đổi quyền cần audit chuyên biệt?

Giả sử doanh nghiệp có hai tổ chức độc lập, **Tenant A** và **Tenant B**. Tại Tenant A, người dùng An có vai trò `owner`, Bình có vai trò `reader`.

An thực hiện:

~~~http
PATCH /tenants/tenant-A/members/user-Binh
Content-Type: application/json

{
  "role": "admin",
  "expectedVersion": 7
}
~~~

Một audit event hữu ích cần trả lời:

- **Ai thực hiện?** `actor=user-An`, được xác thực và có quyền tại thời điểm thay đổi.
- **Thay đổi quyền của ai?** `target=user-Binh`, không nhầm với người thực hiện.
- **Trong phạm vi nào?** `tenant=tenant-A`; quyền ở Tenant B không bị tác động.
- **Thay đổi gì?** `role: reader → admin`, tương ứng action `membership.role.update`.
- **Dựa vào điều gì?** Policy, phiên bản chính sách, quyền owner đang active và dữ liệu đối tượng được kiểm tra.
- **Khi nào và kết quả gì?** Thời điểm từ server, transaction thành công, mã tương quan với request.
- **Vì sao có thay đổi?** Mã yêu cầu/ticket hoặc thông tin phê duyệt nếu quy trình tổ chức yêu cầu.

Log HTTP `PATCH 200` không trả lời đầy đủ các câu hỏi đó; một bản ghi `current_role=admin` trong cơ sở dữ liệu cũng không cho biết quá trình hình thành quyền.

### Phân biệt audit và log vận hành

| Loại bản ghi | Mục đích chính | Ví dụ |
|---|---|---|
| **Operational log** | Chẩn đoán trạng thái ứng dụng, độ trễ, lỗi | `PATCH /members took 82ms` |
| **Authorization decision log** | Giải thích một yêu cầu được cho phép/từ chối | `DENY: actor lacks membership.manage` |
| **Permission change audit** | Bảo toàn lịch sử **thay đổi quyền đã thực sự xảy ra** | `reader → admin`, actor/target/tenant, event và phiên bản |
| **Authentication log** | Ghi nhận phiên, đăng nhập, xác thực lại | `step-up succeeded for actor` |

Có thể nối chúng bằng `requestId`, `traceId`, `decisionId` và `operationId`. Không nên coi một event `authorization.ALLOW` là bằng chứng rằng quyền **đã** thay đổi: thao tác cập nhật vẫn có thể thất bại hoặc rollback.

## 2. Phạm vi các thay đổi cần kiểm toán

Thay đổi quyền không chỉ là sửa một cột `role`. Cần xác định các thao tác **có khả năng làm thay đổi effective permissions** trong mô hình của hệ thống.

| Nhóm | Ví dụ | Điều cần lưu lại |
|---|---|---|
| **Role assignment (RBAC)** | Gán, đổi, thu hồi `reader/editor/admin` | Role trước/sau; actor, target, tenant |
| **Membership** | Mời, kích hoạt, đình chỉ, loại thành viên khỏi tenant | Trạng thái trước/sau; tổ chức và đối tượng |
| **Object-level permission** | Chia sẻ file cho user/nhóm; thu hồi quyền sửa | Resource ID, loại quyền, subject được cấp, phạm vi |
| **Policy / role definition** | Thêm permission `billing.refund` vào role `support` | ID/version của policy, phần rule/permission đổi, approval |
| **Nhóm và quan hệ** | Thêm user vào nhóm có quyền xem báo cáo | ID nhóm, quan hệ trước/sau, nguồn phê duyệt |
| **ABAC attribute** | Đổi phân loại tài liệu từ confidential sang internal | Thuộc tính bảo mật trước/sau, version của resource |
| **Delegation / temporary grant** | Cấp quyền tạm trong 2 giờ | Hiệu lực bắt đầu/kết thúc, người ủy quyền, đối tượng, điều kiện |
| **Service account / API access** | Thay scope của service principal | Phạm vi quyền, owner chịu trách nhiệm, hạn sử dụng |

Các thao tác liên quan *permission boundary* như thay owner, tắt cơ chế bắt buộc step-up, thay cấu hình tenant isolation hoặc kích hoạt tài khoản đặc quyền cũng cần audit theo mức ảnh hưởng.

Một số thay đổi **gián tiếp** mở rộng quyền cho nhiều người. Chẳng hạn thêm `invoice.approve` vào định nghĩa role `manager` có thể ảnh hưởng mọi thành viên đang giữ role đó. Audit cần ghi rõ **policy version và thay đổi rule**; không nhất thiết sao chép hàng nghìn user bị ảnh hưởng vào cùng event. Nếu cần phân tích tác động, có thể tính report riêng với snapshot/version đáng tin cậy.

## 3. Chủ thể, đối tượng và phạm vi phải tách biệt

Một thao tác cấp quyền có ít nhất hai danh tính:

- **Actor:** người hoặc dịch vụ thực hiện thao tác (ví dụ An).
- **Target / grantee:** người, nhóm, service account hoặc đối tượng nhận hay mất quyền (ví dụ Bình).

Nếu thay role của chính mình, actor và target có thể giống nhau. Chính sách có thể cấm việc này hoặc yêu cầu phê duyệt độc lập, nhưng audit phải giữ nguyên cả hai vai trò để không diễn giải sai.

Cấu trúc quyết định quyền trước khi cập nhật gồm:

| Thành phần | Ví dụ | Kiểm tra bắt buộc |
|---|---|---|
| **Subject** | An, `actorId=user-An` | Được xác thực tại server; trạng thái account hợp lệ |
| **Action** | `membership.role.update` | Chính sách có cấp quyền thao tác này? |
| **Resource** | Membership của Bình | Thuộc tenant nào, active không, role hiện tại? |
| **Context** | Tenant A, xác thực gần đây, policy version | Actor là owner của chính Tenant A; step-up/approval nếu yêu cầu |

Một `tenantId` trong URL hoặc body chỉ là **tenant được yêu cầu**. Server phải xác minh actor có membership/quyền tương ứng và target cũng thuộc cùng tenant. Không cho client tự gửi `actorId`, `actorRole` hay `approved: true` rồi coi chúng là dữ liệu đáng tin.

### Khi có ủy quyền, mạo danh hoặc job nền

Nếu một quản trị viên hỗ trợ thao tác **on behalf of** người khác, hoặc một job tự động sửa quyền:

- Ghi **actor kỹ thuật thực sự** (service principal, phiên thao tác).
- Ghi **initiator** là người khởi tạo nếu có bằng chứng đáng tin cậy.
- Ghi **delegation/impersonation context** và approval source được server xác minh.
- Tránh lấy user cuối cùng làm actor khi lệnh thực thi bởi tài khoản hệ thống mà không thể chứng minh quan hệ đại diện.

Ví dụ: `actor.type=service`, `actor.id=provisioning-worker`, `initiatedBy=user-HR-17`, `approvalId=approval-2026-42`. Các thuộc tính này có thể bị khai thác nếu hệ thống tin vào header `X-User-Id` do client tùy ý đặt; phải đến từ kênh được xác thực và ủy quyền.

## 4. Schema cho một permission change audit event

Đặt event ở dạng append-only theo schema có phiên bản. Ví dụ dưới đây ghi việc nâng quyền thành viên đã **commit** thành công:

~~~json
{
  "schemaVersion": "1",
  "eventId": "evt_95ad67",
  "eventType": "permission.changed",
  "occurredAt": "2026-11-28T12:20:00Z",
  "operationId": "op_6c21",
  "requestId": "req_240b",
  "traceId": "trace_889b",
  "sourceService": "identity-service",
  "actor": {
    "type": "user",
    "id": "user-An"
  },
  "action": "membership.role.update",
  "tenantId": "tenant-A",
  "target": {
    "type": "tenant_membership",
    "userId": "user-Binh"
  },
  "before": {
    "role": "reader",
    "status": "active",
    "version": 7
  },
  "after": {
    "role": "admin",
    "status": "active",
    "version": 8
  },
  "policyId": "tenant-membership-policy",
  "policyVersion": "2026-11-28.2",
  "authorizationDecisionId": "dec_911c",
  "approvalId": "change-REQ-482",
  "outcome": "committed"
}
~~~

Các ID và thời điểm chỉ nhằm minh họa; không phải cấu trúc ID bắt buộc. Một event phải nói đúng **thay đổi đã commit**. Nếu API gửi yêu cầu thành công về tầng handler nhưng database rollback, không được phát ra event với `outcome=committed`.

| Trường | Ý nghĩa | Nguyên tắc |
|---|---|---|
| `eventId`, `schemaVersion` | Nhận diện và tương thích schema | Duy nhất, phát hiện event trùng |
| `occurredAt` | Thời điểm server ghi nhận sự kiện | UTC, không tin thời gian từ client; không suy là thời điểm commit tuyệt đối nếu lấy trước commit |
| `operationId`, `requestId`, `traceId` | Liên kết yêu cầu, retry, trace | Chọn giá trị đáng tin, giảm PII |
| `actor` và `target` | Phân biệt người thay đổi và người được cấp/thu hồi | Không hoán đổi, không bỏ qua actor kỹ thuật |
| `tenantId`, `resource` | Phạm vi quyền thực sự thay đổi | Dùng giá trị server đã xác minh |
| `action` | Lệnh nghiệp vụ | Tên ổn định, không dùng mỗi HTTP method |
| `before`, `after` | Hiệu lực và quyền trực tiếp trước/sau | Ghi đúng thuộc tính đã đổi; không chứa bí mật |
| `policyId`, `policyVersion` | Chính sách làm căn cứ | Gắn với bản policy thực sự dùng để quyết định |
| `authorizationDecisionId` | Liên kết quyết định ALLOW trước thay đổi | ALLOW không thay thế sự kiện thay đổi |
| `approvalId` | Chứng cứ phê duyệt khi cần | Xác minh được, không tin client khai |
| `outcome` | Phân biệt commit và tình huống khác | Event `permission.changed` thường dành cho thay đổi đã commit |

Có thể bổ sung `reason` hoặc `ticketId` nếu tổ chức có quy trình quản trị quyền. Không bắt buộc lưu nguyên văn comment của người yêu cầu vì có thể chứa dữ liệu cá nhân, tên khách hàng hoặc dữ liệu nhạy cảm. Ưu tiên mã tham chiếu được kiểm soát.

**Before/after cần mô tả mức phù hợp.** Với role assignment, role và version là đủ cho bản ghi thay đổi trực tiếp. Với định nghĩa policy, có thể lưu ID, version, tập permission được thêm/bớt hoặc một tham chiếu an toàn tới bản diff có bảo vệ. Việc suy ra toàn bộ quyền hiệu lực có thể phụ thuộc nhóm, role inheritance, ABAC và policy khác; không tuyên bố snapshot `role: reader → admin` bao quát mọi quyền hiệu lực.

## 5. Luồng thay đổi quyền có audit đáng tin cậy

~~~mermaid
sequenceDiagram
    participant U as Người quản trị
    participant API as API / PEP
    participant P as Policy / service
    participant DB as Database
    participant A as Audit pipeline

    U->>API: Gửi yêu cầu đổi role
    API->>API: Xác thực, chuẩn hóa tham số
    API->>DB: BEGIN transaction
    API->>P: Kiểm tra actor/action/target/tenant
    P->>DB: Đọc và khóa membership liên quan
    P-->>API: ALLOW hoặc DENY
    alt DENY
        API->>DB: ROLLBACK / không cập nhật
        API->>A: Ghi event từ chối riêng
        API-->>U: 403 / 404 phù hợp
    else ALLOW
        API->>DB: UPDATE role với version precondition
        API->>DB: INSERT permission change audit + outbox
        API->>DB: COMMIT
        DB-->>API: Commit thành công
        API-->>U: Kết quả và operationId
        DB->>A: Consumer chuyển event đã commit
    end
~~~

Các nguyên tắc cốt lõi:

1. **Kiểm tra trước khi sửa:** xác định đúng actor, tenant, action, target và các ràng buộc như role owner, trạng thái tenant, approval/step-up nếu bắt buộc.
2. **Đọc giá trị before tin cậy:** lấy từ database trong transaction được bảo vệ bằng khóa hàng hoặc phiên bản, không lấy từ body hay snapshot quá cũ.
3. **Áp dụng thay đổi có điều kiện:** kiểm tra lại version và scope ngay lúc ghi, chặn TOCTOU.
4. **Lưu audit cùng transaction:** update quyền và insert event/outbox thành một đơn vị commit hoặc cùng rollback.
5. **Phát hành sau commit:** khi event phải gửi sang hệ thống khác, dùng outbox và consumer để tránh thông báo một thay đổi đã rollback.
6. **Ghi nhận quyết định DENY riêng:** một yêu cầu bị từ chối **không tạo** `permission.changed`, nhưng có thể tạo `authorization.decision=DENY` theo quy định audit.

Không có cơ chế chung nào chỉ dựa vào UI để bảo đảm các điểm trên. Giao diện có thể ẩn nút chỉnh quyền, nhưng người dùng vẫn gọi API trực tiếp; backend phải thực thi policy trên mọi đường thay đổi quyền.

## 6. Ví dụ TypeScript: cập nhật role và audit trong một giao dịch

Giả sử bảng `tenant_memberships` có các cột `tenant_id`, `user_id`, `role`, `status`, `version`. Ví dụ chính sách này cho phép **owner đang active** của tenant A gán role `reader/editor/admin` cho **một thành viên active khác**, không được thay role của `owner` hoặc tự thay quyền.

Đây là **mã giả TypeScript dùng interface nghiệp vụ**; các method `tx.*` là hợp đồng mà dự án cần triển khai trên PostgreSQL hoặc database phù hợp.

~~~typescript
type Principal = {
  userId: string; // Được lấy từ phiên đã xác thực
};

type Role = "reader" | "editor" | "admin" | "owner";

type ChangeRole = {
  tenantId: string;           // Tenant được yêu cầu từ URL
  targetUserId: string;
  newRole: "reader" | "editor" | "admin";
  expectedVersion: number;    // Phiên bản target client đã xem
  operationId: string;        // Idempotency key theo một ý định
};

async function changeMemberRole(
  db: Database,
  actor: Principal,
  input: ChangeRole,
  ctx: { requestId: string; traceId?: string }
) {
  if (!isValidId(input.tenantId) || !isValidId(input.targetUserId) ||
      !Number.isSafeInteger(input.expectedVersion) ||
      input.expectedVersion < 0 ||
      !["reader", "editor", "admin"].includes(input.newRole)) {
    throw new BadRequestError();
  }

  return db.transaction(async (tx) => {
    // Khóa membership theo thứ tự cố định trong triển khai thật
    // để hạn chế deadlock giữa các yêu cầu đồng thời.
    const memberships = await tx.memberships.lockPair(
      input.tenantId,
      actor.userId,
      input.targetUserId
    );
    const actingMember = memberships.actor;
    const target = memberships.target;

    if (!actingMember || actingMember.status !== "active" ||
        actingMember.role !== "owner" ||
        !target || target.status !== "active" ||
        target.role === "owner" ||
        actor.userId === input.targetUserId) {
      throw new ForbiddenError();
    }

    if (target.version !== input.expectedVersion) {
      throw new ConflictError("STALE_MEMBERSHIP");
    }

    if (target.role === input.newRole) {
      // Theo hợp đồng API, đây có thể là no-op có kiểm soát.
      return { changed: false, version: target.version };
    }

    // Phải áp dụng lại điều kiện tenant, user, role/version trên UPDATE.
    const result = await tx.memberships.updateRoleIfVersion({
      tenantId: input.tenantId,
      userId: input.targetUserId,
      expectedVersion: target.version,
      newRole: input.newRole
    });
    if (result.affectedRows !== 1) {
      throw new ConflictError("STALE_MEMBERSHIP");
    }

    await tx.permissionAudit.append({
      eventId: newUuid(),
      schemaVersion: "1",
      eventType: "permission.changed",
      occurredAt: tx.databaseTime(),
      operationId: input.operationId,
      requestId: ctx.requestId,
      traceId: ctx.traceId,
      actor: { type: "user", id: actor.userId },
      tenantId: input.tenantId,
      target: {
        type: "tenant_membership",
        userId: input.targetUserId
      },
      action: "membership.role.update",
      before: {
        role: target.role,
        status: target.status,
        version: target.version
      },
      after: {
        role: input.newRole,
        status: target.status,
        version: result.newVersion
      },
      policyId: "tenant-membership-policy",
      policyVersion: tx.activePolicyVersion(),
      outcome: "committed"
    });

    // Nếu cần xuất event ra hệ thống ngoài, ghi outbox
    // trong transaction này rồi publish sau commit.
    await tx.outbox.appendPermissionAuditReference(input.operationId);
    return { changed: true, version: result.newVersion };
  });
}
~~~

Các hàm `isValidId`, `newUuid`, `lockPair`, `updateRoleIfVersion`, `permissionAudit.append` và `outbox.appendPermissionAuditReference` là ví dụ cần được triển khai cụ thể. Trong sản phẩm thật còn phải xác minh `operationId` là khóa idempotency hợp lệ và xử lý replay theo chính sách, không chỉ lưu chuỗi do client gửi.

### Điều kiện UPDATE và version

Ví dụ SQL cho `updateRoleIfVersion` (tham số do server bind, không nối chuỗi):

~~~sql
UPDATE tenant_memberships
SET role = $1,
    version = version + 1,
    updated_at = NOW()
WHERE tenant_id = $2
  AND user_id = $3
  AND version = $4
  AND status = 'active'
  AND role <> 'owner'
RETURNING version;
~~~

Các tham số tương ứng lần lượt là `newRole`, `tenantId`, `targetUserId`, `expectedVersion`. Kết quả không có hàng là xung đột hoặc không thỏa chính sách; không tuyên bố việc cập nhật đã thành công, không tạo event `permission.changed`.

Hàm `lockPair` cần khóa các membership liên quan trong transaction, đồng thời đảm bảo điều kiện actor là owner **vẫn đúng khi commit**. Nếu có code path khác thay owner/role mà bỏ qua cùng cơ chế khóa/chính sách, tính nhất quán không còn được bảo đảm. Cần thống nhất tất cả đường ghi quyền và áp dụng constraint của database khi có thể.

### Vì sao audit phải cùng transaction?

Nếu thao tác cập nhật thành công nhưng ghi event lỗi, lịch sử sẽ thiếu một thay đổi quyền có thật. Nếu event được ghi trước rồi UPDATE rollback, lịch sử lại báo có một thay đổi chưa từng commit.

Đối với database hỗ trợ transaction:

~~~sql
BEGIN;

-- 1. Kiểm tra và khóa bản ghi chủ thể/đích.
-- 2. UPDATE role với precondition, xác nhận số hàng thay đổi.
-- 3. INSERT audit event có before/after và operationId.
-- 4. INSERT outbox event nếu cần tích hợp ngoài DB.

COMMIT;
~~~

Nếu bước INSERT audit thất bại, transaction phải **rollback cả UPDATE** đối với loại thay đổi yêu cầu audit bắt buộc. Với luồng có external side effect như cập nhật IAM của nhà cung cấp khác, một transaction SQL không thể rollback hệ thống bên ngoài. Cần thiết kế workflow/saga, event trạng thái `requested/applied/failed`, cơ chế đối soát, retry idempotent và sự kiện audit riêng cho việc áp dụng thực tế; không gắn `committed` cho thay đổi ở hệ thống ngoài trước khi có bằng chứng thành công.

## 7. Replay, retry và cạnh tranh đồng thời

Một người quản trị bấm “Lưu” hai lần, hoặc client gửi lại request sau timeout. Nếu hệ thống thực thi hai lần, có thể tạo hai audit event giống nhau, hoặc thực hiện action khác do trạng thái đã đổi.

Các phòng vệ bổ sung:

- **Optimistic locking:** `expectedVersion` từ lần xem bản ghi trước; khi dữ liệu đổi, trả `409 Conflict` hoặc `412 Precondition Failed` tùy cơ chế HTTP.
- **Idempotency key:** `operationId` duy nhất trong phạm vi actor/tenant/action; server lưu dấu vân tay payload đã chuẩn hóa, trạng thái và kết quả. Retry cùng key + cùng payload chỉ trả lại kết quả đã xử lý, không tạo thêm thay đổi.
- **Khóa dữ liệu và precondition:** khi nhiều admin cùng sửa một membership, kiểm tra role/version ở lúc UPDATE.
- **Unique constraint:** ví dụ ràng buộc duy nhất trên `(tenant_id, actor_id, operation_id)` trong bảng tiếp nhận lệnh, và event gắn với operation đó.
- **Xử lý outbox trùng:** consumer sử dụng `eventId` để deduplicate vì mô hình chuyển giao thực tế thường *at least once*.

Lưu ý: mã giả ở mục 6 minh họa lưu `operationId` vào audit, **chưa hoàn thiện toàn bộ cơ chế idempotency**. Triển khai production cần có bảng tiếp nhận lệnh và cơ chế claim unique key **trong transaction**, đối chiếu payload digest để từ chối cùng key nhưng nội dung khác, và trả lại kết quả một cách nhất quán. Không dùng `operationId` từ client làm căn cứ cấp quyền.

Với thay đổi role không có sự khác biệt (reader → reader), xác định rõ chính sách: có thể ghi `permission.change_noop` ở dòng sự kiện riêng để biết thao tác đã được yêu cầu; không ghi `permission.changed` nếu trạng thái thực tế không đổi.

## 8. Audit trail phải khó sửa, có thể đối chiếu và được phân quyền

Một lịch sử chỉ có ích khi người bị kiểm toán **không dễ dàng sửa hoặc xóa dấu vết**. Những biện pháp có thể kết hợp:

| Biện pháp | Mục đích |
|---|---|
| **Append-only interface** | Chỉ cho ghi thêm; API không cung cấp sửa/xóa audit event |
| **Phân tách tài khoản database** | Role ứng dụng có quyền INSERT phù hợp nhưng không UPDATE/DELETE audit |
| **Kho log/audit hạn chế quyền** | Chỉ người được ủy quyền có thể đọc/xuất, tách khỏi quyền admin thông thường |
| **Mã hóa và đường truyền bảo mật** | Hạn chế lộ dữ liệu khi chuyển/lưu |
| **Checksum/chữ ký/chaining** | Hỗ trợ phát hiện sửa đổi hoặc mất sự kiện khi triển khai và bảo vệ khóa đúng cách |
| **WORM/retention policy** | Giảm khả năng sửa/xóa trong thời hạn cần giữ |
| **Sao lưu và đối soát** | Phục hồi, phát hiện khoảng trống khi database/pipeline gặp sự cố |
| **Monitoring pipeline** | Cảnh báo event mất, trễ, gửi trùng, lỗi append |

“Append-only” ở mức API hoặc table privilege **không tự đồng nghĩa bất biến tuyệt đối**: superuser/DBA hoặc người kiểm soát hạ tầng vẫn có thể tác động nếu không có biện pháp độc lập. Chọn bảo đảm phù hợp mức rủi ro: tách chủ quản audit, snapshot có chữ ký, kho chỉ ghi, hoặc công nghệ chống sửa đổi khi cần.

Một hệ thống audit cũng cần bảo vệ **việc đọc audit**. Admin của Tenant A không tự có quyền đọc lịch sử Tenant B. Audit về sự thay đổi role, nhóm, policy có thể làm lộ cấu trúc quyền nội bộ; kết quả tìm kiếm, count và export audit cũng phải có tenant scope và chính sách xem riêng.

**Không ghi bí mật:** raw access token, refresh token, OTP, cookie, private key, thông tin ngân hàng hoặc payload thô không cần thiết. Nếu cần định danh khó suy đoán mà vẫn nối sự kiện, dùng mã đại diện/tokenization hoặc HMAC có quản lý khóa, và kiểm soát nguy cơ tái định danh. Các chuỗi tự do như `reason`, User-Agent hay ticket title phải được escape, giới hạn độ dài và chống log injection.

### Retention và quyền riêng tư

Không có một thời gian lưu giữ phù hợp cho mọi tổ chức. Chính sách cần xác định loại event, thời gian lưu, mục đích, yêu cầu pháp luật/hợp đồng áp dụng, khả năng cung cấp bằng chứng và quy trình xóa/hạn chế truy cập theo yêu cầu chính đáng. Tránh đưa dữ liệu cá nhân không cần thiết vào bản ghi bất biến để giảm xung đột giữa bảo toàn kiểm toán và quản trị dữ liệu.

## 9. Đối soát quyền hiện tại với lịch sử audit

Audit không chỉ để điều tra sau sự cố; nó còn giúp phát hiện sai khác giữa **quyền hiện tại** và **lịch sử thay đổi**.

Một số quy trình hữu ích:

1. **Reconciliation định kỳ:** đối chiếu trạng thái membership/role hiện tại với chuỗi thay đổi đã commit, có xét trạng thái ban đầu, migration và các trường hợp điều chỉnh hợp lệ.
2. **Quyền cao bất thường:** tìm các lần cấp owner/admin ngoài quy trình, ngoài khung giờ thông thường hoặc thiếu approval khi policy bắt buộc.
3. **Privilege churn:** cấp rồi thu hồi quyền cao trong thời gian ngắn; tìm hiểu nguyên nhân trước khi kết luận vi phạm.
4. **Cross-tenant anomaly:** actor có yêu cầu thay quyền ở nhiều tenant không thuộc phạm vi được giao, hoặc event có tenantId không nhất quán.
5. **Sự kiện thiếu:** permission thay đổi nhưng không tìm thấy audit event tương ứng; kiểm tra đường bypass, migration, job nền và pipeline audit.
6. **Policy drift:** một role giữ nguyên tên nhưng tập permission bên dưới đã thay đổi; đối chiếu version của định nghĩa role/policy.

Một truy vấn minh họa để tìm lịch sử đổi quyền của một user trong một tenant (chỉ chạy trong công cụ audit đã xác thực và **phân quyền xem tenant**):

~~~sql
SELECT occurred_at, actor_id, target_user_id,
       before_role, after_role, operation_id, approval_id
FROM permission_change_audit
WHERE tenant_id = $1
  AND target_user_id = $2
ORDER BY occurred_at DESC, event_id DESC
LIMIT 100;
~~~

Trong ứng dụng thật, không đưa quyền truy vấn bảng audit thô cho người dùng cuối. Kết quả phải qua policy bảo vệ dữ liệu audit. Dữ liệu có thể lưu theo schema JSON của mục 4 hoặc các cột đã chuẩn hóa như truy vấn minh họa; hai cách đều cần index, retention và quyền truy cập phù hợp.

## 10. Những sai sót thường gặp

| Sai sót | Hậu quả | Cách phòng tránh |
|---|---|---|
| Chỉ lưu role hiện tại, không lưu before/after | Không khôi phục được lịch sử cấp/thu hồi | Event permission.changed có thay đổi trước/sau |
| Actor lấy từ body `changedBy` | Có thể mạo danh người cấp quyền | Lấy actor từ phiên/service principal đã xác thực |
| Bỏ tenantId hoặc chỉ dùng tenantId URL | Không truy được phạm vi thực, rò quyền chéo tenant | Kiểm tra actor/target/tenant tại server, lưu scope đã xác minh |
| Ghi `ALLOW` thành `permission.changed` | Báo thay đổi dù UPDATE rollback | Chỉ ghi event thay đổi trong transaction cập nhật thành công |
| UPDATE rồi ghi audit riêng biệt | UPDATE có thể thành công nhưng audit mất | Cùng transaction hoặc workflow đáng tin cậy cho hệ ngoài |
| Ghi audit trước UPDATE rồi không rollback | Audit giả về thay đổi chưa xảy ra | Kiểm soát outcome và tính nguyên tử |
| Copy toàn bộ user/profile vào event | Nhân bản dữ liệu nhạy cảm, khó retention | Allowlist field cần thiết |
| Ghi event cho retry cùng operation nhiều lần | Sai số lần cấp quyền, khó đối soát | Idempotency + unique constraint + eventId |
| Ghi role mới nhưng không lưu policy version | Không giải thích được hiệu lực lúc thay đổi | Lưu policy/role definition version phù hợp |
| Cho tenant admin xem mọi audit trong hệ thống | Rò thông tin quyền của tenant khác | Audit read authorization và tenant scope |
| Cho sửa/xóa audit không giám sát | Không còn độ tin cậy điều tra | Append-only, phân quyền ghi, kho độc lập, integrity verification |
| Thay role bằng script trực tiếp bỏ qua service | Không được kiểm toán, bypass policy | Bắt buộc đường mutation có audit, kiểm soát migration/DB privilege |

## 11. Ma trận kiểm thử audit permission change

Tạo ít nhất hai tenant, nhiều user và role, phiên bản membership, chính sách có/không yêu cầu approval hoặc step-up. Thử cả endpoint và thao tác database; so sánh **quyền sau xử lý** với **audit event đã commit**.

| Tình huống | Kết quả thao tác | Kết quả audit |
|---|---|---|
| Owner A đổi Bình từ reader sang admin ở A | Thành công, version tăng một lần | Một `permission.changed` đúng actor/target/tenant/before/after |
| Reader A cố cấp admin ở A | 403, không đổi role | Không có `permission.changed`; có thể ghi `authorization.DENY` |
| Owner A cố thay role thành viên tenant B | Từ chối / 404 che đối tượng | Không tạo event thay đổi quyền của B |
| Người chưa xác thực gửi yêu cầu | 401 | `authentication.failed` nếu có logging; không bịa actor |
| Owner A cố tự nâng hoặc sửa owner | Từ chối theo policy ví dụ | Không tạo event thay đổi thành công |
| Target bị đổi version từ lúc client xem | 409/412, không áp dụng update lỗi thời | Không ghi thay đổi đã commit |
| Hai owner cùng sửa một thành viên | Chỉ thay đổi theo quy tắc concurrency | Audit khớp thứ tự commit và before/after thật |
| Client retry cùng operationId và payload | Không áp dụng thay đổi lặp | Không trùng event `permission.changed` |
| Cùng operationId nhưng payload khác | Từ chối conflict | Không dùng event cũ để hợp thức hóa action mới |
| UPDATE thành công trong transaction nhưng INSERT audit lỗi | Rollback toàn transaction | Không có quyền mới thiếu lịch sử |
| Transaction rollback sau khi ghi outbox | Không có permission change | Không publish event sai `committed` |
| Job nền sửa scope của service account | Chính sách được thực thi | Actor service, initiator/approval nếu có và có thể xác minh |
| Thay định nghĩa role ảnh hưởng nhiều user | Thay đổi policy hợp lệ | Ghi rule/permission diff và policy version |
| Audit reader ở tenant A truy vấn tenant B | Từ chối truy cập audit | Không lộ audit của B, kể cả count/export |
| Nhập reason có newline/JSON control chars | Thao tác xử lý an toàn | Event serializer escape, không log injection |
| Collector audit ngoài bị mất kết nối | Transaction/outbox hoạt động theo thiết kế | Có retry/cảnh báo, không báo applied bên ngoài khi chưa có bằng chứng |

Ngoài ra cần kiểm tra:

- **Cạnh tranh đồng thời:** kiểm tra DB isolation và khóa hàng bằng test integration; không chỉ mock hàm policy.
- **Tính bất biến:** tài khoản ứng dụng không có API/quyền UPDATE/DELETE audit, thử thao tác trái phép phải bị từ chối.
- **Tính đầy đủ:** so khớp số thay đổi role đã commit với số operation audit tương ứng qua một cửa sổ xác định; nhận biết migration có cơ chế ghi audit riêng.
- **Tính đúng nguồn:** actor, tenant, target, policy version và approval đến từ dữ liệu đã kiểm chứng phía server, không được giả mạo qua client.
- **Bảo vệ dữ liệu:** không lộ raw token, OTP, cookie, session secret hay payload PII không cần thiết trong audit, trace, dead-letter queue hoặc export.
- **Độ bền:** kiểm tra retry outbox, duplicate consumer, crash sau commit và phục hồi để bảo đảm sự kiện vẫn có thể được đối soát.

## 12. Checklist triển khai

- [ ] Liệt kê các hành động **có thể thay đổi quyền hiệu lực** (role, membership, group, resource ACL, policy, ABAC, service account).
- [ ] Xác thực actor, phân biệt actor và target, kiểm tra action/resource/tenant/context tại server.
- [ ] Đánh giá RBAC/ABAC, quyền đối tượng và điều kiện high-risk như step-up/approval ở thời điểm cập nhật.
- [ ] Ghi quyền **trước và sau** cùng policy/role version, action, scope, actor, target, timestamp, requestId/operationId.
- [ ] Cập nhật quyền và insert audit/outbox nguyên tử khi cùng database; với hệ ngoài có workflow và outcome thật.
- [ ] Chống race bằng lock/version, chống retry bằng idempotency, không ghi `permission.changed` cho no-op hoặc rollback.
- [ ] Bảo vệ audit theo chế độ append-only, quyền truy cập hạn chế, retention và giám sát mất sự kiện.
- [ ] Kiểm tra mọi đường ghi quyền từ API, background job, migration và quản trị nội bộ; thực hiện reconciliation.
- [ ] Tạo ma trận test cho role không đủ, target khác tenant, dữ liệu stale, lỗi audit, retry, PII và quyền đọc log.

### Tự kiểm tra

1. Trong sự kiện thay role của Bình do An thực hiện, `actor` và `target` phải có giá trị nào? Vì sao không thể chỉ lưu `userId`?
2. Vì sao một `authorization.ALLOW` hoặc HTTP 200 ở handler không thay thế được audit `permission.changed`?
3. Điều gì xảy ra nếu ghi audit và update role trong hai transaction khác nhau?
4. Vì sao cần lưu before/after và policy version, đặc biệt khi role `manager` có tập quyền thay đổi theo thời gian?
5. Khi thao tác hoàn tất nhưng phản hồi bị mất, làm sao trả lời request retry mà không ghi hai lần cấp quyền?
6. Một service chạy thay người quản trị cần ghi những danh tính và bằng chứng ủy quyền nào?
7. Quyền truy cập bảng audit có cần authorization riêng theo tenant không? Vì sao?

**Ghi nhớ:** Audit permission change phải trở thành lịch sử đáng tin của **các thay đổi quyền thực sự đã được áp dụng**, với đủ actor–action–target–tenant–before/after–policy và bằng chứng phê duyệt khi cần. Ghi event cùng cập nhật, kiểm soát tính toàn vẹn và phân quyền xem audit giúp tổ chức truy vết sai phạm, phát hiện leo thang quyền và chứng minh rằng những quyết định bảo mật đã được thực thi đúng.
