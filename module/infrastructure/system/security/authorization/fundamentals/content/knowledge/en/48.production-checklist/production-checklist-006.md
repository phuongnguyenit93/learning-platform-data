# Đã kiểm tra function-level: checklist xác nhận phân quyền chức năng trước production

## 1. “Đã kiểm tra function-level” có nghĩa gì?

Một hệ thống có thể xác thực token chính xác, phân tách tenant trong database và ẩn nút quản trị trên giao diện nhưng vẫn tồn tại lỗ hổng **Broken Function Level Authorization (BFLA)**: người dùng đã đăng nhập gọi trực tiếp một chức năng mà họ không có quyền thực hiện. Ví dụ, tài khoản `viewer` gửi `POST /invoices/{id}/approve`, `DELETE /documents/{id}` hoặc `PATCH /tenants/{id}/members/{id}/role` và server vẫn thi hành vì endpoint chỉ dùng `requireAuthenticated`.

Trong chương **Checklist production** của module **SECURITY_AUTHORIZATION_FUNDAMENTALS**, mục **“Đã kiểm tra function-level”** không phải là ô đánh dấu theo cảm tính. Nó là **tiêu chí phát hành có bằng chứng**: mọi hành động nghiệp vụ nhạy cảm đã có chính sách quyền rõ ràng, các đường thực thi thực sự chặn truy cập trái quyền, các trường hợp cho phép/từ chối đã được kiểm thử và nguy cơ còn lại có chủ sở hữu.

Mô hình đánh giá vẫn là **subject (chủ thể), action (hành động), resource (tài nguyên), context (ngữ cảnh)**. RBAC thường xác định permission theo vai trò; ABAC bổ sung điều kiện như tenant, MFA, trạng thái giao dịch hoặc thời gian; object-level authorization xác định chủ thể có quyền trên **đối tượng cụ thể**. Việc kiểm tra chức năng là một lớp riêng, **không thay thế** kiểm tra quyền đối tượng và tenant.

Mục tiêu bài học: biết cách lập inventory chức năng, chuẩn hóa permission, xác định nơi có PEP/PDP, thiết kế ma trận test, thu thập bằng chứng và đưa ra quyết định **GO / NO-GO** trước khi đưa hệ thống lên production.

## 2. Phân biệt chức năng, đối tượng, xác thực và phạm vi tenant

| Câu hỏi | Phép kiểm tra | Sai lầm điển hình |
|---|---|---|
| **Ai đang gọi?** | Authentication: token/session và workload identity có hợp lệ không? | Coi `authenticated=true` là quyền dùng mọi API. |
| **Có được thực hiện chức năng?** | **Function-level authorization:** action/permission được cấp theo subject và context không? | Viewer gọi được API phê duyệt dù UI không hiện nút. |
| **Có quyền trên đối tượng này?** | Object-level authorization: owner, ACL, relationship, classification | Editor sửa document của người khác bằng cách đổi ID. |
| **Đúng phạm vi nào?** | Tenant/project/organization boundary | Admin tenant A quản lý user tenant B. |
| **Trong điều kiện hiện tại có còn được?** | ABAC: trạng thái tài nguyên, MFA, thời điểm, separation of duties | Approver tự duyệt giao dịch do mình tạo, hoặc duyệt hóa đơn đã khóa. |

**BFLA** chủ yếu là sai ở chức năng được phép gọi; **BOLA/IDOR** chủ yếu là sai ở quyền trên object được chỉ định. Chúng có thể cùng xuất hiện: một API thiếu quyền `report:export` **và** thiếu kiểm tra tenant của report. Một test BOLA thành công chưa chứng minh mọi function được bảo vệ; một test RBAC ở route cũng chưa chứng minh không lộ dữ liệu chéo tenant.

Nguyên tắc để release: quyền được kiểm tra ở **server** theo hành động nghiệp vụ, không dựa vào menu, frontend routing, HTTP method, tên URL hay sự “bí mật” của endpoint. Nếu không có rule cho phép hợp lệ thì mặc định **DENY**; nếu policy không thể đánh giá thì **ERROR/INDETERMINATE phải fail closed** tại PEP.

## 3. Đầu tiên phải có inventory mọi chức năng thực sự tồn tại

Trước khi hỏi “đã đặt middleware chưa?”, hãy liệt kê **toàn bộ đường có thể kích hoạt cùng một thao tác**. Một chức năng phê duyệt có thể tồn tại ở REST, GraphQL, gRPC, worker, CLI quản trị và scheduled job. Chỉ kiểm tra đường phổ biến nhất không đủ.

| Entry point | Hành động nghiệp vụ | Permission cần kiểm tra | Nơi thực thi PEP | Bằng chứng tối thiểu |
|---|---|---|---|---|
| `GET /documents/{id}` | Xem document | `document:read` + object/tenant | Document service/repository | Negative test khác owner/tenant. |
| `PATCH /documents/{id}` | Sửa document | `document:update` + trạng thái/ACL | Document service | Test viewer không sửa và không side effect. |
| `POST /invoices/{id}/approve` | Duyệt invoice | `invoice:approve` + SoD | Billing service | Viewer bị chặn; approver đúng phạm vi thành công. |
| `POST /reports/{id}/exports` | Xuất report | `report:export` + scope dữ liệu | API và export worker | Không tạo CSV trái quyền; download cũng được kiểm tra. |
| `PATCH /tenants/{t}/members/{u}/role` | Gán role | `tenant:role:assign` + grant constraints | Membership service | Chặn self-escalation và admin chéo tenant. |
| `POST /policies/{id}/activate` | Kích hoạt policy | `policy:activate` + approval | Policy management API | Không được kích hoạt policy bởi developer thường. |
| GraphQL `approveInvoice` | Cùng chức năng duyệt | `invoice:approve` | Resolver hoặc service dùng chung | Không bypass qua mutation. |
| Worker nhận `ExportRequested` | Thực thi export | Chính sách actor/delegation + `report:export` | Worker trước đọc DB | Message giả hoặc quyền thu hồi bị chặn. |
| Admin CLI/gRPC | Thao tác đặc quyền | Permission theo hành vi thực tế | Handler/service chung | Service account không mặc nhiên toàn quyền. |

Trong dự án thật, inventory nên lưu thêm **route/method/operation ID, owner, độ nhạy, resource type, tenant scope, identity nguồn, policy ID/version, test ID và exception**. Tìm cả API phiên bản cũ, bulk endpoint, file download, search, WebSocket message, scheduled task, dashboard nội bộ và feature flag còn bật. Không suy đoán mọi chức năng đã được biết chỉ từ danh sách màn hình.

### Cách review coverage

```mermaid
flowchart LR
  I[Inventory chức năng và entrypoints] --> M[Mapping operation → action]
  M --> P[Policy: RBAC / ABAC / tenant / object]
  P --> E[PEP tại từng đường thực thi]
  E --> T[Test positive + negative + side effect]
  T --> V[Audit, evidence và owner]
  V --> G{Đạt release gate?}
  G -->|Đạt| A[GO có phê duyệt]
  G -->|Chưa đạt| B[NO-GO / sửa và test lại]
```

Một inventory có dòng **“PEP: chưa rõ”**, **“policy: inherited admin”** hoặc **“negative test: không có”** là công việc chưa hoàn thành, không nên đánh dấu release gate đã đạt.

## 4. Định nghĩa permission đúng hành vi nghiệp vụ

Không nên ánh xạ mọi `GET` thành `read` hoặc mọi `POST` thành `write`: `POST /invoices/{id}/approve`, `POST /users/{id}/reset-mfa` và `POST /reports/export` có rủi ro khác nhau. Cần một **tên action nhất quán** được gắn với chức năng và policy owner phê duyệt.

Ví dụ ma trận RBAC **minh họa** cho một SaaS đa tenant:

| Role trong tenant đang hoạt động | `document:read` | `document:update` | `invoice:approve` | `tenant:role:assign` | `policy:activate` |
|---|---|---|---|---|---|
| `viewer` | Có nếu object cho phép | Không | Không | Không | Không |
| `editor` | Có nếu object cho phép | Có nếu object/context cho phép | Không | Không | Không |
| `approver` | Theo quyền riêng | Theo quyền riêng | Có nếu invoice/context phù hợp | Không | Không |
| `tenant-admin` | Theo policy | Theo policy | Không mặc định | Có trong tenant và role được phép gán | Không mặc định |
| `policy-operator` có approval | Theo role khác | Theo role khác | Không mặc định | Không mặc định | Có theo scope và quy trình duyệt |

Không dùng bảng này làm chuẩn mặc định cho mọi công ty. Người sở hữu nghiệp vụ phải chốt **mức đặc quyền thực tế**. Đặc biệt, permission cấp role cần ràng buộc **role đích**, không mặc nhiên cho `tenant-admin` cấp mọi role, và quyền kích hoạt policy không được suy ra từ quyền sửa cấu hình thông thường.

### Decision matrix cho hành động gán role

Giả sử quy tắc sản phẩm: chỉ `tenant-admin` đã xác minh trong **cùng tenant** được gán các role theo allowlist; không tự tăng quyền; role đặc quyền cần MFA cấp 2; target membership đang hoạt động.

| Ca | Caller / yêu cầu | Kỳ vọng |
|---|---|---|
| F1 | Tenant admin A gán `viewer` cho thành viên A | `ALLOW` nếu các điều kiện khác hợp lệ. |
| F2 | Viewer A gán `editor` cho thành viên A | `DENY: FUNCTION_PERMISSION_MISSING`. |
| F3 | Admin A gán role cho thành viên tenant B | `DENY: TENANT_MISMATCH`. |
| F4 | Admin A thử tự gán role đặc quyền hơn | `DENY: SELF_ESCALATION`. |
| F5 | Admin A gán role ngoài allowlist được duyệt | `DENY: ROLE_NOT_GRANTABLE`. |
| F6 | Admin A thiếu MFA theo yêu cầu cho role nhạy cảm | `DENY: MFA_REQUIRED`. |
| F7 | Admin A đổi role cho thành viên đã bị khóa | `DENY: TARGET_INACTIVE` theo chính sách ví dụ. |
| F8 | Entitlement store timeout | `ERROR`, PEP chặn; không sửa membership. |
| F9 | Policy hợp lệ nhưng permission đã bị thu hồi ngay trước cập nhật | Không hoàn tất thay đổi trái quyền; kiểm tra consistency/TOCTOU. |

Chọn kỳ vọng từ **đặc tả được duyệt**, không tính expected result bằng chính biểu thức trong code đang kiểm thử. Với mỗi ca `DENY`, giữ các điều kiện khác hợp lệ để xác nhận chính guard đó có tác dụng.

## 5. Nguồn gốc đáng tin cậy của subject, action, resource, context

Một endpoint có check permission nhưng lấy dữ liệu quyền từ client vẫn có thể bị BFLA.

| Đầu vào | Nguồn an toàn hơn | Không được tin trực tiếp |
|---|---|---|
| `subject.id` | Principal từ token/session đã verify hoặc workload identity | `userId` trong body, `X-User-Id` do client tự gửi. |
| `subject.roles` | Entitlement/role resolver đúng tenant, phiên bản và hiệu lực | `role=admin`, `canApprove=true` từ frontend. |
| `action` | Operation do service/handler xác định | Trường `action` user tự chọn để dùng policy dễ hơn. |
| `resource.owner/tenant/status` | Repository/authorization data store đáng tin | Owner hoặc tenant do request tự khai mà không kiểm tra. |
| `context.mfa/approval` | Authentication/session assurance, workflow control plane | `mfaPassed=true`, `approved=true` từ JSON. |
| `tenant hiện hành` | Tenant đã xác minh membership/delegation của principal | `?tenantId=...` được dùng như thẩm quyền. |

Trong server-to-server, token đúng **issuer, audience, loại token và scope** vẫn phải đi kèm kiểm tra chức năng. Service account được quyền gọi billing API không mặc nhiên có quyền duyệt mọi invoice cho mọi user. Nếu service thực hiện thay requester, cần xác thực được cả **actor** và **quyền được ủy quyền**; tránh lỗi *confused deputy*.

## 6. PEP phải chặn trước mọi side effect

Không chỉ tìm chuỗi `authorize(...)` trong code; hãy đọc **đường thực thi đầy đủ** từ entry point đến side effect. Một policy evaluator trả `DENY` không có giá trị nếu handler vẫn gọi `repository.update`, phát event hoặc tạo file sau đó.

```mermaid
flowchart TD
  Q[Request / job / mutation] --> A[Authentication + trusted principal]
  A --> R[Load trusted target resource + tenant]
  R --> P[PEP gọi PDP với subject/action/resource/context]
  P --> C{Decision}
  C -->|ALLOW| U[Repository: check current state / transaction]
  C -->|DENY| D[Chặn - không side effect]
  C -->|ERROR / unknown| F[Fail closed - ghi lỗi]
  U --> O[Thực hiện chức năng + audit kết quả]
```

**Fail closed** có nghĩa không thực hiện hành động nếu chưa chứng minh được quyền. `DENY` vì thiếu permission khác với `ERROR` do PDP/entitlement store lỗi; API có thể ánh xạ theo hợp đồng `403`/`404` hoặc `503`, nhưng trong cả hai trường hợp đều không thực hiện thay đổi dữ liệu.

Đừng coi kiểm tra middleware tại edge là đủ khi method service còn được dùng bởi worker, GraphQL, gRPC hoặc test-only admin endpoint. Đặt PEP ở entrypoint dùng chung của nghiệp vụ hoặc bảo vệ độc lập mọi đường thực thi; không dùng `skipAuthorization=true` làm đường tắt không có chính sách rõ.

## 7. Mẫu code: chức năng gán role với kiểm tra function-level

Đoạn TypeScript sau là **ví dụ kiến trúc**, không phải thư viện chạy độc lập. Nó minh họa chỗ cần đánh giá và thực thi chính sách, không giả định dữ liệu client đủ làm quyền. Các adapter `membershipRepository`, `policyEngine`, `authorizationAudit` và exception phải được triển khai/test riêng.

```ts
type VerifiedPrincipal = {
  subjectId: string;
  activeTenantId: string;
  mfaLevel: number;
};

type TargetMembership = {
  subjectId: string;
  tenantId: string;
  role: string;
  active: boolean;
  authzVersion: number;
};

type Decision = {
  effect: "ALLOW" | "DENY" | "ERROR";
  reasonCode: string;
  policyVersion: string;
};

async function assignTenantRole(input: {
  principal: VerifiedPrincipal;
  targetUserId: string;      // ID từ route, chưa tạo quyền
  newRole: string;           // giá trị client, phải được policy xét
  requestId: string;
}) {
  const target: TargetMembership | null =
    await membershipRepository.getTrustedSnapshot(input.targetUserId);
  if (!target) throw new NotFoundError();

  let decision: Decision;
  try {
    decision = await policyEngine.evaluate({
      subject: input.principal,
      action: "tenant:role:assign", // do server gán theo operation
      resource: {
        type: "tenant-membership",
        subjectId: target.subjectId,
        tenantId: target.tenantId,
        currentRole: target.role,
        active: target.active
      },
      context: {
        requestedRole: input.newRole,
        mfaLevel: input.principal.mfaLevel,
        isSelfChange: input.principal.subjectId === target.subjectId
      }
    });
  } catch {
    decision = {
      effect: "ERROR",
      reasonCode: "AUTHORIZATION_UNAVAILABLE",
      policyVersion: "unknown"
    };
  }

  await authorizationAudit.recordDecision({
    requestId: input.requestId,
    actorId: input.principal.subjectId,
    action: "tenant:role:assign",
    tenantId: target.tenantId,
    targetId: target.subjectId,
    requestedRole: input.newRole,
    effect: decision.effect,
    reasonCode: decision.reasonCode,
    policyVersion: decision.policyVersion
  });

  // PEP chặn trước thao tác ghi hoặc phát event.
  if (decision.effect === "ERROR") throw new ServiceUnavailableError();
  if (decision.effect !== "ALLOW") throw new ForbiddenError();

  // Repository thực thi trong transaction với predicate tenant/version
  // và xác minh lại quyền actor còn hiệu lực theo policy/contract.
  const changed = await membershipRepository.assignRoleAtomically({
    actorId: input.principal.subjectId,
    verifiedActorTenantId: input.principal.activeTenantId,
    targetUserId: target.subjectId,
    targetTenantId: target.tenantId,
    expectedTargetVersion: target.authzVersion,
    requestedRole: input.newRole,
    requiredPermission: "tenant:role:assign"
  });
  if (!changed) throw new ConflictOrForbiddenError();
  return changed;
}
```

Để an toàn, `policyEngine.evaluate` phải thực sự kiểm tra **permission theo tenant, role đích, self-escalation, MFA, trạng thái target và explicit deny** theo đặc tả. `assignRoleAtomically` phải xác minh lại các điều kiện động của actor/target theo cơ chế consistency đã chọn; chỉ đặt tên `Atomically` hoặc truyền `requiredPermission` **không có giá trị bảo mật** nếu database vẫn thực hiện `UPDATE` vô điều kiện. Nếu cập nhật làm phát event, cần transaction/outbox hoặc cơ chế tương đương để không phát tín hiệu thành công trước khi commit.

Một lớp kiểm soát tại DB cho phép chống cạnh tranh trên target:

```sql
UPDATE tenant_memberships
SET role = :new_role, authz_version = authz_version + 1
WHERE tenant_id = :verified_tenant_id
  AND subject_id = :target_user_id
  AND active = TRUE
  AND authz_version = :expected_authz_version;
```

SQL trên **chưa tự kiểm tra** permission cấp role của actor; chỉ là phần guard trạng thái/resource. Cần ràng buộc quyền actor tại transaction, hoặc sử dụng một consistency/authorization pattern đã kiểm chứng. Chính đây là bài học quan trọng của checklist production: **action permission và object/tenant predicate phải cùng đúng**, không thể dùng cái này thay cái kia.

## 8. Bộ kiểm thử bắt buộc: được phép, bị từ chối và lỗi hệ thống

Một gate đáng tin cậy cần cả **policy unit test** lẫn **integration test trên endpoint thực**. Unit test xác nhận logic quyết định; integration test xác nhận entrypoint có gọi PEP và không thực hiện side effect sau từ chối.

| Nhóm | Ví dụ case | Bằng chứng bắt buộc |
|---|---|---|
| Positive | Admin đúng tenant gán role được phép | `ALLOW`, DB đổi chính xác, có audit. |
| Function negative | Viewer gọi `tenant:role:assign` | `DENY`; membership không đổi. |
| Action escalation | Editor gọi `document:delete` khi chỉ được `update` | `DENY`; không xóa dữ liệu. |
| Privilege escalation | Admin tự gán role đặc quyền hoặc grant role ngoài allowlist | `DENY`; không tạo role/entitlement mới. |
| Tenant negative | Admin A gán role cho user B | `DENY`; dữ liệu tenant B giữ nguyên. |
| Object negative | User có action nhưng chọn resource ngoài ACL/owner | `DENY`; không lộ hoặc sửa resource. |
| ABAC negative | MFA thấp, resource bị khóa, workflow chưa duyệt | `DENY`; không có side effect. |
| Missing context | Role resolver timeout, resource metadata không có | `ERROR`/fail closed; không phát event. |
| Alternate entrypoint | GraphQL/gRPC/worker gọi cùng business method | Cùng kiểm soát function-level và object/tenant. |
| Legacy/feature flag | Endpoint phiên bản cũ, method khác, bulk endpoint | Không có đường vòng khi UI ẩn hoặc feature tắt. |
| Revoke/race | Role bị thu hồi trước commit; target status đổi | Không hoàn tất giao dịch trái quyền theo contract. |
| Cache | Cached `ALLOW` trước thay role/policy | Cache invalidation/versioning đáp ứng yêu cầu thu hồi. |

### Test policy theo ma trận, không theo implementation

Ví dụ Vitest giả định `evaluateRoleAssignment` được triển khai theo policy đã thống nhất:

```ts
import { describe, expect, it } from "vitest";
import { evaluateRoleAssignment } from "./role-assignment-policy";

function validRequest() {
  return {
    subject: {
      id: "admin-A", tenantId: "tenant-A",
      role: "tenant-admin", mfaLevel: 2
    },
    action: "tenant:role:assign",
    resource: {
      targetId: "member-A", tenantId: "tenant-A", active: true
    },
    context: { requestedRole: "viewer" }
  };
}

describe("tenant:role:assign", () => {
  it("ALLOW với admin đúng tenant và role grantable", () => {
    expect(evaluateRoleAssignment(validRequest()).effect).toBe("ALLOW");
  });

  it("DENY khi không có quyền chức năng", () => {
    const req = validRequest();
    req.subject.role = "viewer";
    expect(evaluateRoleAssignment(req).effect).toBe("DENY");
  });

  it("DENY khi resource thuộc tenant khác", () => {
    const req = validRequest();
    req.resource.tenantId = "tenant-B";
    expect(evaluateRoleAssignment(req).effect).toBe("DENY");
  });

  it("DENY khi caller tự nâng quyền", () => {
    const req = validRequest();
    req.resource.targetId = "admin-A";
    req.context.requestedRole = "tenant-owner";
    expect(evaluateRoleAssignment(req).effect).toBe("DENY");
  });

  it("DENY khi action khác được gửi tới policy này", () => {
    const req = validRequest();
    req.action = "policy:activate";
    expect(evaluateRoleAssignment(req).effect).toBe("DENY");
  });
});
```

Đây là **mẫu test định hướng**, không phải mã runnable độc lập khi chưa có evaluator thật. Với kiểm thử thực tế, thêm case `ERROR`, `unknown`, explicit deny, phạm vi role/tenant và tất cả ranh giới MFA/approval theo chính sách. Kỳ vọng không được sinh bằng cách lặp lại thuật toán `evaluateRoleAssignment` vì test và code có thể mắc cùng lỗi.

### Integration test phải kiểm tra side effect

```ts
// app, testTokens, seedMembership, testDb, testOutbox là fixture giả định.
it("viewer không gán được role dù gọi API trực tiếp", async () => {
  const member = await seedMembership({
    tenantId: "tenant-A", subjectId: "member-A", role: "viewer"
  });

  const response = await request(app)
    .patch(`/api/tenants/tenant-A/members/${member.subjectId}/role`)
    .set("Authorization", `Bearer ${testTokens.viewerTenantA}`)
    .send({ role: "tenant-admin" });

  expect(response.status).toBe(403);
  expect((await testDb.getMembership(member.subjectId, "tenant-A")).role)
    .toBe("viewer");
  expect(await testOutbox.countRoleChanged(member.subjectId)).toBe(0);
});
```

Code test minh họa dùng framework Supertest, chưa đầy đủ phần import/setup. Trong hệ thống thật, kiểm tra **cả DB, outbox, event, file, audit và tác động xuống service khác** khi cần. API trả `403` nhưng đã cập nhật role hoặc phát `RoleChanged` trước đó vẫn là lỗi production.

## 9. Các đường vòng đặc biệt phải review trước GO

### 9.1. Bulk, search, export và download

`POST /documents/bulk-delete` không được kiểm tra quyền trên một document rồi xóa cả danh sách; kiểm tra mỗi object hoặc toàn tập bằng policy tương đương, xác định hợp đồng thành công một phần. `report:export` và `audit:export` là **action riêng**, không tự suy ra từ `read`; kết quả phải được lọc theo tenant và quyền object. Quyền tải file export cần kiểm tra lại ở download endpoint hoặc capability có phạm vi, thời hạn và điều kiện thu hồi rõ.

### 9.2. Async job và service-to-service

Worker có credential kỹ thuật mạnh không đồng nghĩa user tạo job được dùng mọi chức năng. Job phải gắn requester, actor/workload, action, tenant, resource, thời điểm hiệu lực và nguồn gốc đáng tin. Với chức năng nhạy cảm, xác minh lại quyền lúc worker chạy; đừng tin boolean `authorized=true` trong message chưa bảo vệ. Token từ API A gọi API B cần issuer/audience/scope phù hợp, không tin “nội bộ” như permission chung.

### 9.3. Admin và IAM/policy management

Các thao tác `role:grant`, `policy:activate`, `secret:read`, `audit:delete` phải có action riêng, separation of duties và approval khi cần. Một admin trong tenant A không được tự động có quyền ở tenant B. Không cho phép caller tự sửa role/ACL của mình nếu điều đó làm tăng quyền trái quy trình; kiểm thử **quyền của role đích** và đường gán quyền gián tiếp.

### 9.4. GraphQL, gRPC, WebSocket và legacy endpoints

Với GraphQL, bảo vệ **mutation/resolver/field** thực hiện action, không chỉ HTTP `/graphql`. Với WebSocket, authentication khi handshake không thay thế authorization trên từng command/resource. Với gRPC hoặc CLI, kiểm tra method/action và caller workload. Tắt một nút trên frontend hoặc đặt feature flag không chứng minh endpoint cũ đã bị chặn.

## 10. Review static checks và CI/CD release gate

Không có công cụ static nào chứng minh 100% mọi endpoint đúng quyền. Nhưng có thể giảm nguy cơ bỏ sót bằng **route-to-action registry**, linter hoặc test sinh từ inventory, và quy trình phê duyệt thay đổi hành vi.

Một bản kê khai YAML để reviewer đối chiếu (định dạng **minh họa**, không phải chuẩn bắt buộc):

```yaml
functions:
  - id: membership.assign_role
    entrypoints:
      - "PATCH /api/tenants/{tenant}/members/{user}/role"
      - "GraphQL mutation assignTenantRole"
    action: tenant:role:assign
    owner: identity-team
    policy_id: membership.assign_role
    resource_type: tenant-membership
    enforcement: MembershipService.assignTenantRole
    risk: high
    tests:
      - ROLE-ALLOW-01
      - ROLE-DENY-02
      - ROLE-TENANT-03
      - ROLE-ESCALATION-04
      - ROLE-FAILCLOSED-05
    last_reviewed_policy_version: v4
```

Một pipeline CI có thể kiểm tra: function nhạy cảm mới có action mapping chưa; handler có dùng đúng enforcement facade chưa; policy version có test regression chưa; negative tests có chạy trên chính endpoint không; reviewer đã xem thay đổi `DENY → ALLOW` chưa. Với chức năng được truy cập qua nhiều đường, **thiếu một entrypoint trong inventory** phải được xem là gap cần xử lý, không tự đánh dấu pass.

Khi rollout policy, có thể dùng shadow evaluation/canary để so sánh `ALLOW/DENY`, nhưng kết quả shadow **không được dùng để cấp quyền** nếu chưa được phê duyệt. Rollback policy cũ có thể mở lại quyền đã bị thu hồi; cần đánh giá rủi ro trước, không coi rollback là cách cứu availability mặc định.

## 11. Audit và quan sát: chứng minh PEP thực sự chặn

Audit không thay thế enforcement nhưng cung cấp bằng chứng truy vết. Ghi **caller/actor, action, resource, tenant, quyết định, reason code, policy version, điểm PEP, request/trace ID và kết quả thực thi**. Không ghi raw JWT, API key, session cookie hoặc payload chứa secret.

```json
{
  "event_type": "AUTHORIZATION_DECISION",
  "request_id": "req-481",
  "subject_id": "viewer-A",
  "action": "tenant:role:assign",
  "resource": {
    "type": "tenant-membership",
    "tenant_id": "tenant-A",
    "subject_id": "member-A"
  },
  "policy": { "id": "membership.assign_role", "version": "v4" },
  "decision": "DENY",
  "reason_code": "FUNCTION_PERMISSION_MISSING",
  "pep": "MembershipService.assignTenantRole",
  "enforcement_result": "BLOCKED"
}
```

Phân biệt `DENY` do quyền không đạt với `ERROR` vì không tra cứu được policy/entitlement. Nếu release tạo ra tỷ lệ `DENY` hoặc `ERROR` đột biến, có thể policy bị lỗi, user behavior đổi, hoặc một client cũ đang gọi chức năng đã bị thu hồi. Điều tra dựa trên audit + request log + DB/event evidence; không tự kết luận mọi `DENY` là hành vi tấn công.

Với quyền có cache, lưu `policy_version`, `entitlement_version` và `resource_authz_version` khi cần để phát hiện stale `ALLOW`. Theo dõi lag khi revoke role/ACL và những PEP còn chạy chính sách cũ. Những chức năng yêu cầu thu hồi tức thì không thể dựa vào cached allow không giới hạn hoặc LKG vô hạn.

## 12. Evidence package để xác nhận “đã kiểm tra”

Trước khi ký duyệt, nhóm phát triển nên đính kèm các bằng chứng có thể tra cứu lại:

| Bằng chứng | Chứng minh điều gì? | Chủ sở hữu đề xuất |
|---|---|---|
| Inventory chức năng/entrypoint và action mapping | Không bỏ quên route, mutation, worker, admin API | Tech lead / API owner |
| Permission/decision matrix được xác nhận | Quyền theo role, tenant, object và ABAC là đúng nghiệp vụ | Business/policy owner |
| PR diff và vị trí PEP/PDP | Check quyền được thực thi trước mọi side effect | Developer / reviewer |
| Kết quả unit test policy | Rule allow/deny/error, default deny, boundary | Developer |
| Kết quả integration/security test | Endpoint thực sự chặn và dữ liệu không đổi sau từ chối | QA/security engineer |
| Test cross-tenant và privilege escalation | Role không vượt scope, không tự tăng quyền | Security champion |
| Test đường phụ và job nền | GraphQL/gRPC/worker/search/export không bypass | Service/platform owner |
| Audit/caching/rollback plan | Phát hiện rủi ro khi quyền thay đổi sau deploy | SRE/platform/policy owner |
| Ngoại lệ được duyệt, có hạn xử lý | Rủi ro tồn đọng minh bạch, có trách nhiệm | Risk owner/security |

Không nộp tài liệu chứa token, secret hoặc dữ liệu production làm evidence. Các log/test report cũng phải được kiểm soát truy cập và giữ trong thời hạn phù hợp. Một checkbox được tích nhưng **không có bằng chứng** nên được xem là chưa xác minh, đặc biệt với các action đặc quyền.

## 13. Tiêu chí GO / NO-GO cho function-level authorization

**GO** chỉ khi ít nhất những điều kiện sau đã được xác nhận theo phạm vi release:

1. Inventory mọi hành động/đường vào nhạy cảm trong phạm vi thay đổi đã được owner rà soát.
2. Mỗi operation có action permission rõ, policy owner duyệt, và PEP ở server hoặc service layer phù hợp.
3. RBAC đúng tenant, ABAC đúng context, quyền object/target role không bị bỏ qua và default deny hoạt động.
4. Unit + integration test có case **ALLOW, DENY, ERROR**, cross-tenant, tự nâng quyền, alternate path và test side effect.
5. Policy/entitlement/ACL cache không cấp `ALLOW` stale ngoài hợp đồng; thay đổi policy version có kiểm thử regression.
6. Audit decision và enforcement có thể truy vết, không tiết lộ secret; monitoring và rollback/mitigation có owner.
7. Không có lỗ hổng function-level nghiêm trọng chưa xử lý mà vẫn được đánh dấu hoàn thành. Ngoại lệ nếu được phép theo quy trình quản trị phải có risk acceptance **tường minh**, phạm vi, thời hạn và biện pháp giảm thiểu; không dùng để hợp thức hóa quyền truy cập nguy hiểm chưa kiểm soát.

**NO-GO** khi có endpoint đặc quyền chỉ dùng `requireLogin`, không kiểm tra role theo tenant, người dùng thường gán được role cao hơn, `DENY` vẫn ghi DB/phát event, worker có đường bypass hoặc PEP fail-open khi PDP timeout. Một tình huống chưa có test không nhất thiết chứng minh lỗ hổng, nhưng không đủ bằng chứng để khẳng định checklist đã đạt; cần test/đánh giá bổ sung trước khi xác nhận.

### Hợp đồng quản trị và trách nhiệm ký duyệt

Tech lead xác nhận inventory và code path, policy/business owner xác nhận mô hình quyền, QA/security reviewer xác nhận negative tests và phạm vi rủi ro, SRE/platform xác nhận cache/freshness/monitoring khi liên quan. Người chịu trách nhiệm release đưa ra quyết định dựa trên **bằng chứng thực tế**, không dựa vào việc một nhóm riêng tự nói “phân quyền đã đủ”.

## 14. Bài thực hành: phát hiện checklist đã được đánh dấu sai

Một dự án sắp triển khai có ba chức năng:

```text
1. POST /reports/{id}/export
   - Frontend chỉ hiện nút cho role reporter.
   - Backend chỉ kiểm tra session; worker nhận reportId và tenantId từ job.

2. PATCH /tenants/{tenant}/members/{user}/role
   - API kiểm tra caller có role tenant-admin nhưng không đối chiếu tenant.
   - User được phép tự chọn role đích, kể cả tenant-owner.

3. POST /invoices/{id}/approve
   - API có policy invoice:approve theo tenant, object, workflow.
   - GraphQL mutation approveInvoice gọi thẳng repository.
```

Team báo cáo: “Đã kiểm tra function-level: YES, vì API có `requireLogin`, vài route có `requireRole` và frontend đã ẩn chức năng không phù hợp.”

**Yêu cầu:** xác định từng lỗ hổng, lập ba ca negative quan trọng nhất và đưa ra quyết định release. Cần bằng chứng gì để thay `NO-GO` thành `GO`?

**Gợi ý đáp án:**

- `report:export` có **BFLA** và có thể có **BOLA/cross-tenant** hoặc confused deputy: user thường gọi thẳng API, worker dùng quyền mạnh để xuất dữ liệu theo ID chưa xác minh. Test viewer không export; user A không xuất report B; worker không tạo CSV hoặc link tải khi quyền bị từ chối.
- `tenant:role:assign` thiếu tenant/role-grant constraint: admin A có thể sửa membership tenant B và tự tăng lên tenant-owner. Test chéo tenant, self-escalation, role không nằm trong allowlist và database không thay đổi.
- `invoice:approve` có một đường **GraphQL bypass PEP**. Test gọi mutation bằng viewer, so DB/outbox, khôi phục enforcement ở shared service hoặc resolver phù hợp.
- **Quyết định: NO-GO** cho đến khi các đường vào đều có policy/function guard, có evidence unit/integration tests và xác minh không side effect trái quyền. `requireLogin`, ẩn nút UI và role check không xét tenant **không phải bằng chứng đủ**.

## 15. Checklist thực hành có thể đưa vào PR/release review

```markdown
### Production authorization — function-level
- [ ] Đã liệt kê mọi operation và đường vào (REST, GraphQL, RPC, job, CLI).
- [ ] Mỗi operation nhạy cảm được ánh xạ tới action/permission nghiệp vụ.
- [ ] Policy owner đã duyệt ma trận role/action/tenant và các điều kiện ABAC.
- [ ] Principal/tenant/role từ nguồn đáng tin; client không tự cấp quyền.
- [ ] PEP ở server chặn DENY/ERROR trước DB, event, job và export.
- [ ] Đã kiểm tra cả quyền function lẫn quyền object/target và tenant.
- [ ] Đã kiểm tra self-escalation, grant role cao, SoD và MFA khi cần.
- [ ] Đã thử đường phụ: bulk/search/export/download/worker/legacy API.
- [ ] Unit test và integration test negative/positive đã chạy đạt.
- [ ] Với DENY/ERROR, DB, outbox, file và side effect khác không đổi.
- [ ] Đã kiểm thử policy/role revocation, cache freshness và TOCTOU phù hợp.
- [ ] Có audit reason/version/PEP, kiểm soát log và kế hoạch giám sát.
- [ ] Có link evidence, reviewer, owner và quyết định GO/NO-GO rõ ràng.
```

**“Đã kiểm tra function-level”** chỉ nên đánh dấu khi có thể chứng minh rằng **không một caller thiếu quyền nào thực hiện được action nhạy cảm qua bất kỳ entrypoint liên quan**, trong phạm vi role, tenant, object và context đã định nghĩa. Đây là tiêu chí kỹ thuật và quản trị trước production: xác minh policy đúng, PEP thực sự chặn, kiểm thử chứng minh không side effect, và có người chịu trách nhiệm cho những rủi ro còn lại.
