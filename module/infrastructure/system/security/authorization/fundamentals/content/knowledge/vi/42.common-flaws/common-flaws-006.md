# BFLA (Broken Function Level Authorization): lỗi phân quyền theo chức năng

## 1. BFLA là gì và vì sao nguy hiểm?

**Broken Function Level Authorization (BFLA)** là lỗ hổng xảy ra khi ứng dụng **không kiểm tra hoặc kiểm tra sai quyền gọi một chức năng/hành động** tại phía server. Người dùng có thể đã được xác thực hợp lệ nhưng không được phép dùng chức năng như xóa tài khoản, phê duyệt hóa đơn, thay đổi vai trò, xuất toàn bộ báo cáo hoặc chỉnh sửa cấu hình. Nếu endpoint chỉ kiểm tra đăng nhập, hoặc tin vào việc giao diện đã ẩn nút bấm, người dùng có thể gọi trực tiếp chức năng vượt quyền.

Ví dụ: trang quản trị chỉ hiển thị nút **Gán vai trò** cho quản trị viên. Nhưng server triển khai:

```http
PATCH /api/tenants/tenant-A/users/user-19/role
Authorization: Bearer <access-token-cua-user-thuong>
Content-Type: application/json

{ "role": "tenant-admin" }
```

Nếu endpoint chỉ xác minh access token mà không kiểm tra quyền **`tenant:role:assign`**, người dùng thường có thể tự nâng quyền hoặc sửa quyền của người khác. Ẩn nút ở frontend **không phải** là cơ chế phân quyền; mọi client có thể gửi HTTP request theo cách riêng.

Trong module **SECURITY_AUTHORIZATION_FUNDAMENTALS**, BFLA thể hiện sự nhầm lẫn giữa **authentication** (xác định chủ thể) và **authorization** (quyết định chủ thể được làm gì). Phòng tránh BFLA phải đặt trong mô hình **subject – action – resource – context**, kết hợp RBAC, ABAC, quyền đối tượng, tenant, policy management, audit và kiểm thử tại server.

### Dấu hiệu đặc trưng

- Một chức năng đặc quyền có đường API hoặc handler nhưng thiếu kiểm tra action/permission tương ứng.
- Middleware chỉ có `requireLogin`, không có kiểm tra chức năng được gọi.
- Service chấp nhận một role quá rộng, dùng sai phạm vi tenant, hoặc áp dụng quyền `read` cho `update`/`delete`.
- Cùng một nghiệp vụ có nhiều đường vào; đường chính đã kiểm tra quyền nhưng API khác, GraphQL mutation hoặc worker lại bỏ qua.
- Backend tin `isAdmin`, `role`, `canApprove` hoặc `action` do client tự khai báo.

**BFLA là lỗi ở quyền thực hiện chức năng**, không chỉ ở khả năng đoán URL. Đoán URL quản trị chỉ là một cách làm lộ chức năng thiếu kiểm soát; cốt lõi là server cho phép thực hiện hành động không được cấp quyền.

## 2. Phân biệt BFLA với BOLA/IDOR và các lỗi liên quan

| Dạng lỗi | Câu hỏi phân quyền bị bỏ sót | Ví dụ |
|---|---|---|
| **BFLA** | *Chủ thể có được gọi chức năng/hành động này không?* | User chỉ có quyền xem lại gọi được `POST /invoices/{id}/approve`. |
| **BOLA/IDOR** | *Chủ thể có được thao tác trên đối tượng cụ thể này không?* | Người được phép đọc tài liệu của mình đổi `documentId` để đọc tài liệu người khác. |
| **Broken authentication** | *Danh tính/credential có được xác thực đúng không?* | API chấp nhận JWT giả mạo hoặc token hết hạn. |
| **Mass assignment** | *Các trường dữ liệu nào được phép thay đổi?* | API cập nhật hồ sơ cho phép client ghi thêm `isAdmin=true`. |
| **Tenant authorization failure** | *Quyền có được giới hạn trong tenant thích hợp không?* | Admin tenant A dùng quyền quản trị trên tài khoản thuộc tenant B. |

BFLA và BOLA thường **xảy ra đồng thời**. Một user có thể có quyền `invoice:approve` trên các hóa đơn của bộ phận mình, nhưng không có quyền phê duyệt `invoice-88` của bộ phận khác: gọi chức năng đúng nhưng chọn sai object là BOLA. Ngược lại, user `viewer` không có quyền phê duyệt **bất kỳ** hóa đơn nào; nếu endpoint vẫn chấp nhận `approve`, đó là BFLA ngay cả khi hóa đơn thuộc cùng tenant.

Để bảo vệ đầy đủ, cần kiểm tra cả hai chiều:

```text
ALLOW = authenticated(subject)
    AND has_permission(subject, action, tenant, context)
    AND allowed_on_object(subject, action, resource, context)
    AND resource_and_tenant_constraints_hold
```

Đây là công thức **khái niệm**. Trong hệ thống có delegated access, explicit deny, nhiều policy hoặc ABAC, thuật toán quyết định có thể phức tạp hơn; điểm bất biến là **không có chứng cứ cấp quyền thì mặc định từ chối**.

## 3. Mô hình hóa chức năng thành action và permission rõ ràng

Nếu policy chỉ dùng role `admin` hoặc `user` mà không đặt tên từng action, việc kiểm soát endpoint mới sẽ khó review. Hãy xây dựng danh mục action có ngữ nghĩa nghiệp vụ ổn định:

| Chức năng | Action đề xuất | Resource và điều kiện đáng chú ý |
|---|---|---|
| Xem chi tiết tài liệu | `document:read` | Document ID, owner/ACL, tenant, classification. |
| Chỉnh sửa tài liệu | `document:update` | Ownership, trạng thái, tenant, workflow. |
| Xóa tài liệu | `document:delete` | Quyền cao hơn update, trạng thái bị khóa, retention. |
| Xuất báo cáo | `report:export` | Tenant, loại báo cáo, MFA, số lượng bản ghi, giới hạn dữ liệu. |
| Phê duyệt hóa đơn | `invoice:approve` | Role approver, tenant, trạng thái `PENDING`, tách nhiệm vụ. |
| Gán vai trò | `tenant:role:assign` | Quyền người thực hiện, tenant của target, role đích, chống tự nâng quyền. |
| Đổi policy | `policy:activate` | Người duyệt, phiên bản, phạm vi tenant/service, separation of duties. |
| Xem audit log | `audit:read` | Phạm vi tenant, phân loại dữ liệu, quyền kiểm toán. |

Tên action nên gắn với **nghiệp vụ**, không suy ra chỉ từ HTTP method. `POST` có thể vừa tạo tài liệu, phê duyệt hóa đơn hoặc kích hoạt chính sách; mỗi việc có mức quyền khác nhau. Tương tự, `GET /reports/export` vẫn có thể tạo hoặc trả dữ liệu nhạy cảm dù dùng method GET. HTTP method là tín hiệu quan trọng nhưng không đủ để định nghĩa quyền.

### Phân biệt quyền chức năng và quyền đối tượng

Trong RBAC, role có thể mang permission theo phạm vi tenant:

```text
tenant-A:
  viewer       -> document:read
  editor       -> document:read, document:update
  approver     -> invoice:read, invoice:approve
  tenant-admin -> tenant:role:assign, audit:read
```

Bảng này chỉ là **ví dụ chính sách**; production cần quản lý role-permission theo phiên bản và nguyên tắc quyền tối thiểu. Role `tenant-admin` ở tenant A không trở thành admin ở tenant B. Hơn nữa, permission `document:update` không tự cấp quyền sửa **mọi** tài liệu; object-level và ABAC vẫn phải xét ở bước truy cập.

## 4. BFLA thường xuất hiện tại những đường vào nào?

| Điểm vào | Sai sót thường gặp | Điều phải kiểm tra |
|---|---|---|
| **REST route** | Có `requireAuth` nhưng thiếu `requirePermission` | Action cho mỗi route, role/permission theo tenant và object scope. |
| **Đường quản trị cũ/ẩn** | UI đã bỏ chức năng nhưng endpoint vẫn hoạt động | Kiểm soát ở server hoặc xóa/khóa route theo kế hoạch. |
| **Đổi HTTP method** | `GET` có guard, `PATCH`/`DELETE` dùng chung handler không guard | Quyền theo từng method **và hành vi thực tế**. |
| **GraphQL** | Query được kiểm tra nhưng mutation/field resolver được gọi không guard | Authorization ở resolver/service cho từng action. |
| **gRPC/WebSocket** | Chỉ xác thực khi tạo kết nối, không kiểm tra từng lệnh | Quyền trên mỗi method/message, resource và tenant. |
| **Bulk endpoint** | Kiểm tra quyền trên một object rồi sửa nhiều object khác | Kiểm tra toàn bộ phạm vi/từng object và kết quả phần tử. |
| **Search/export/download** | Trang chi tiết có guard nhưng luồng liệt kê/xuất dữ liệu không guard | Quyền function `list/export/download` và lọc tài nguyên. |
| **Background job/queue** | API tạo job kiểm tra quyền nhưng worker dùng credential đặc quyền mà không ràng buộc job | Caller, action, resource, tenant, thời điểm hiệu lực và quyền workload. |
| **Internal service/admin tooling** | Cho rằng mạng nội bộ hoặc service account luôn đáng tin | Xác thực service và policy cho hành động, tránh confused deputy. |

Một biện pháp kiểm soát tại API gateway hữu ích nhưng không thể mặc định bao phủ tất cả: route có thể được gọi qua đường nội bộ, event consumer, worker hoặc API được bổ sung sau. Phòng tránh BFLA đòi hỏi **một nguồn quyết định quyền dùng chung ở tầng service** và guard rõ ở các điểm truy cập.

## 5. Threat model: đường đi từ UI đến thao tác đặc quyền

```mermaid
flowchart TD
  U[User thường đã đăng nhập] --> C[Client / HTTP request]
  C --> A[API route yêu cầu gán role]
  A --> B{Authentication hợp lệ?}
  B -->|Không| R401[401]
  B -->|Có| P[PEP: tạo subject/action/resource/context]
  P --> D[PDP: policy RBAC/ABAC/tenant/object]
  D --> E{Decision}
  E -->|DENY| R403[403/404, không thay đổi dữ liệu]
  E -->|ERROR| R503[Fail closed + ghi lỗi]
  E -->|ALLOW| S[Service thực thi nghiệp vụ]
  S --> DB[(DB: ràng buộc tenant và trạng thái)]
  DB --> AU[Audit kết quả + policy version]
```

Ranh giới quan trọng: **client không được chọn quyền của mình; endpoint không tự suy ra quyền từ việc user đăng nhập; service không được dùng quyền kỹ thuật của mình để bỏ qua chính sách cho người gọi**.

Trong một cuộc review, hãy chỉ ra ít nhất ba câu hỏi:

1. Endpoint thực hiện **action** nghiệp vụ nào? Có permission riêng hay đang dùng một role/flag quá rộng?
2. Chủ thể và tenant có được lấy từ nguồn **đáng tin cậy** không? Service có thể bị gọi không qua UI/gateway không?
3. Nếu PEP từ chối hoặc PDP lỗi, có đường nào vẫn cập nhật DB, phát event, tạo file hay gửi lệnh cho worker không?

## 6. Code không an toàn: chỉ xác thực mà không kiểm tra chức năng

Ví dụ TypeScript/Express dưới đây cố ý mô tả lỗi:

```ts
// KHÔNG AN TOÀN — chỉ dùng để nhận diện BFLA
app.post("/api/invoices/:id/approve", requireAuthenticated, async (req, res) => {
  const invoiceId = req.params.id;
  // Bất kỳ user đăng nhập nào cũng đi được tới nhánh duyệt hóa đơn.
  const result = await invoiceRepository.approve(invoiceId);
  res.json(result);
});
```

`requireAuthenticated` có thể xác thực JWT đúng mọi tiêu chí. Nhưng nó không trả lời: *user này có `invoice:approve` không? Được phép duyệt hóa đơn cụ thể này không? Có phải tenant của mình không? Hóa đơn ở trạng thái phù hợp không? Người duyệt có phải chính người tạo hóa đơn không?*

### Lỗi thứ hai: tin role hoặc permission do client gửi

```ts
// KHÔNG AN TOÀN — dữ liệu client không phải nguồn chứng minh quyền
app.post("/api/invoices/:id/approve", requireAuthenticated, async (req, res) => {
  if (req.body.role !== "approver") return res.sendStatus(403);
  await invoiceRepository.approve(req.params.id);
  return res.sendStatus(204);
});
```

Client kiểm soát `role` trong body, nên điều kiện không có giá trị bảo mật. Thay bằng `req.user.role` vẫn chưa đủ nếu đó là role toàn cục hoặc role của tenant khác, hoặc token chứa role đã bị thu hồi trong khi yêu cầu cần dữ liệu quyền hiện hành.

## 7. Một triển khai an toàn hơn ở tầng server

Ví dụ sau dùng nghiệp vụ **phê duyệt hóa đơn**, yêu cầu đồng thời quyền chức năng `invoice:approve`, quyền trên hóa đơn và điều kiện công việc. Mã cố ý tách **PDP** khỏi **PEP**, lấy principal từ middleware xác thực và metadata hóa đơn từ repository đáng tin cậy.

```ts
type VerifiedPrincipal = {
  subjectId: string;
  activeTenantId: string; // membership đã được server kiểm tra
};

type InvoiceAuthz = {
  id: string;
  tenantId: string;
  createdBy: string;
  status: "PENDING" | "APPROVED" | "CANCELLED";
  authzVersion: number;
};

type AuthzDecision = {
  effect: "ALLOW" | "DENY" | "ERROR";
  reasonCode: string;
  policyVersion: string;
};

async function approveInvoice(
  principal: VerifiedPrincipal,
  invoiceIdFromRoute: string,
  requestId: string
) {
  // ID trong URL là đầu vào client; metadata từ nguồn authoritative.
  const invoice: InvoiceAuthz | null =
    await invoiceRepository.getAuthorizationSnapshot(invoiceIdFromRoute);
  if (!invoice) throw new NotFoundError();

  let decision: AuthzDecision;
  try {
    decision = await policyEngine.evaluate({
      subjectId: principal.subjectId,
      subjectTenantId: principal.activeTenantId,
      action: "invoice:approve", // server gán theo nghiệp vụ, không nhận từ body
      resource: invoice,
      context: { separationOfDuties: true }
    });
  } catch {
    decision = {
      effect: "ERROR",
      reasonCode: "POLICY_UNAVAILABLE",
      policyVersion: "unknown"
    };
  }

  await authorizationAudit.record({
    requestId,
    subjectId: principal.subjectId,
    action: "invoice:approve",
    resourceId: invoice.id,
    tenantId: invoice.tenantId,
    decision: decision.effect,
    reasonCode: decision.reasonCode,
    policyVersion: decision.policyVersion
  });

  // PEP chặn cả DENY và ERROR trước khi gọi hàm cập nhật.
  if (decision.effect === "ERROR") throw new ServiceUnavailableError();
  if (decision.effect !== "ALLOW") throw new ForbiddenError();

  // Chặn TOCTOU: trạng thái/tenant/version có thể đổi sau bước PDP.
  const updated = await invoiceRepository.approveIfAuthorizedState({
    invoiceId: invoice.id,
    tenantId: principal.activeTenantId,
    expectedStatus: "PENDING",
    checkedAuthzVersion: invoice.authzVersion,
    expectedCreatorNotEqualTo: principal.subjectId
  });
  if (!updated) throw new ConflictOrForbiddenError();
  return updated;
}
```

**Giới hạn của ví dụ:** `policyEngine` phải tự kiểm tra quyền `invoice:approve` từ role/permission của subject **trong tenant hợp lệ**, quy tắc không tự duyệt, trạng thái invoice và mọi điều kiện ABAC thực tế. Đoạn code chưa triển khai middleware, repository, audit, exception hay transaction; chúng là adapter cần xây dựng. `context.separationOfDuties` là cấu hình nghiệp vụ do server chọn, không phải chứng cứ duyệt quyền. Nếu quyền phụ thuộc thuộc tính khác như hạn mức tiền, mối quan hệ tổ chức hoặc MFA, chúng cũng cần đi vào đánh giá và bảo đảm nhất quán lúc thực thi.

Lệnh `approveIfAuthorizedState` phải thực sự **kiểm tra các điều kiện được truyền trong truy vấn hoặc transaction**; chỉ đặt tên hàm như vậy không tạo ra bảo mật. Nếu action tạo sự kiện, bút toán hoặc tác dụng ngoài DB, cần tổ chức transaction/outbox để `DENY`/lỗi cạnh tranh không gây tác động phụ ngoài ý muốn.

### SQL kiểm soát trạng thái khi thực thi

Một câu truy vấn minh họa cho chính sách cấm người tạo tự duyệt:

```sql
UPDATE invoices
SET status = 'APPROVED',
    authz_version = authz_version + 1
WHERE id = :invoice_id
  AND tenant_id = :verified_tenant_id
  AND status = 'PENDING'
  AND authz_version = :checked_authz_version
  AND created_by <> :verified_subject_id;
```

Ứng dụng phải kiểm tra số hàng được cập nhật; không được trả thành công nếu không có hàng nào. Đây là **lớp bảo vệ lúc dùng dữ liệu**, không thay thế việc PDP kiểm tra **quyền chức năng** `invoice:approve`. Một user không có permission vẫn không được chạy câu UPDATE dù predicate trên DB có thể khớp.

### Phải bảo vệ cả service method

Guard ở route không đủ khi `approveInvoice()` còn được gọi qua GraphQL, admin CLI hoặc worker. Đặt bước authorization ở **entrypoint dùng chung của nghiệp vụ** hoặc bảo đảm các entrypoint độc lập đều gọi PEP trước mọi side effect. Nếu có trường hợp hệ thống chạy bằng service identity riêng, hãy định nghĩa action/policy cho **service initiated operation** thay vì truyền flag `skipAuth=true` tùy tiện.

## 8. Vai trò, chức năng và nguyên tắc quyền tối thiểu

Phòng BFLA cần một mô hình permission rõ, có thể kiểm thử và không tạo quyền bất ngờ khi thêm endpoint mới:

- **Deny by default:** function/action chưa có mapping permission thì không được tự động mở cho mọi user đã đăng nhập.
- **Explicit route-to-action mapping:** mỗi operation có tên permission rõ ràng; route đổi tên vẫn giữ kiểm soát theo hành vi thực tế.
- **Role được giải quyết đúng phạm vi:** một subject có role `approver` ở tenant A không có quyền duyệt ở tenant B.
- **ABAC và nghiệp vụ:** hành động có thể chỉ hợp lệ trong giờ làm việc, khi tài liệu ở trạng thái phù hợp, có MFA hoặc khi user không phải người khởi tạo.
- **Least privilege:** role phổ biến không mang các action nguy hiểm như `user:role:assign`, `policy:activate`, `audit:export` nếu không thực sự cần.
- **Separation of duties:** tài khoản tạo hóa đơn không đồng thời duyệt hóa đơn nếu quy trình yêu cầu độc lập, kể cả khi có vai trò approver.
- **Policy có phiên bản và audit:** thay đổi role-to-permission/ABAC phải được review, rollout, test và lưu phiên bản để tái dựng quyết định.

### Permission matrix làm hợp đồng kiểm thử

| Subject trong đúng tenant | `document:read` | `document:update` | `invoice:approve` | `tenant:role:assign` |
|---|---|---|---|---|
| `viewer` | Cho phép nếu object/context hợp lệ | Từ chối | Từ chối | Từ chối |
| `editor` | Cho phép nếu object/context hợp lệ | Cho phép nếu object/context hợp lệ | Từ chối | Từ chối |
| `approver` | Theo permission được cấp riêng | Từ chối nếu không có quyền riêng | Cho phép nếu hóa đơn/context hợp lệ | Từ chối |
| `tenant-admin` | Theo policy | Theo policy | Theo policy, không mặc định | Cho phép trong tenant và giới hạn role đích |
| User không có role liên quan | Từ chối theo default deny | Từ chối | Từ chối | Từ chối |

Bảng này là **một giả định thiết kế phục vụ bài học**, không phải ma trận role mặc định cho mọi sản phẩm. Điều quan trọng là nhóm phát triển và bảo mật phải thống nhất kỳ vọng về từng action và viết test đối chiếu với matrix thay vì suy từ code đang chạy.

## 9. Cùng một chức năng qua nhiều API: bảo đảm không có đường bypass

Những đường vào sau có thể thực hiện cùng action `invoice:approve`:

```text
POST /api/invoices/{id}/approve          (REST)
mutation approveInvoice(id: ID!)         (GraphQL)
InvoiceApprovalService.approve(id)       (internal call)
InvoiceApprovalJob(invoiceId)            (background worker)
admin-cli invoices approve <id>          (admin tooling)
```

Chỉ đặt kiểm tra quyền trong REST route là không đủ nếu worker hoặc GraphQL gọi thẳng repository. Cần **danh mục entrypoint**, mapping từ chức năng tới action, và quy định PEP cho mỗi đường thực thi. Các chức năng có cùng action có thể dùng chung policy engine, nhưng vẫn phải truyền đúng principal/actor, tenant, object và context.

Một lỗi gần với **confused deputy** là worker mang service account đủ quyền duyệt hóa đơn cho mọi tenant, nhưng nhận `invoiceId` từ job do user thường tạo. Nếu worker chỉ kiểm tra service credential của mình, nó có thể thực hiện BFLA thay caller. Cần gắn job với người yêu cầu, quyền `invoice:approve`, tài nguyên, tenant, thời hạn và kiểm tra quyền tại thời điểm phù hợp.

Khi API có bulk operation, quyền phải được kiểm tra trên **toàn bộ danh sách** hoặc từng phần tử, với hợp đồng rõ về kết quả từng phần. Kiểm tra phần tử đầu tiên rồi duyệt mọi phần tử còn lại là lỗi phạm vi. Với search/export, phải có permission cho action đó và lọc dữ liệu theo quyền object/tenant ở nguồn, không chỉ kiểm soát nút export trên UI.

## 10. Kiểm thử BFLA trên API thực và policy unit test

**Mục tiêu kiểm thử:** user **được phép** dùng đúng chức năng phải thành công, user **không được phép** phải bị chặn **trước khi có tác động**, và ranh giới object/tenant vẫn đúng. Phải kiểm tra cả mã phản hồi, body, trạng thái DB, event và audit.

| Ca kiểm thử | Kỳ vọng |
|---|---|
| `viewer` gọi API xem tài liệu hợp lệ | `ALLOW` nếu đúng resource/tenant/context. |
| `viewer` gọi `invoice:approve` | `DENY`; hóa đơn vẫn `PENDING`. |
| `editor` gọi `document:delete` khi chỉ có quyền update | `DENY`; dữ liệu không bị xóa. |
| `approver` hợp lệ duyệt hóa đơn `PENDING` | `ALLOW` nếu tenant, quyền đối tượng và separation of duties thỏa. |
| `approver` của tenant A duyệt invoice tenant B | `DENY`; không dùng role của A trên B. |
| `approver` duyệt hóa đơn do chính mình tạo | `DENY` nếu chính sách cấm tự duyệt. |
| `tenant-admin` ở A gán role cho user tenant B | `DENY`; không sửa membership B. |
| User thường tự đặt `isAdmin=true` hoặc `role=admin` trong body | Không làm thay đổi quyền thực tế; API kiểm tra principal đã xác minh. |
| Cùng action qua REST/GraphQL/job | Mọi entrypoint đều gọi PEP và dùng cùng quy tắc hoặc chính sách tương đương. |
| Client gọi endpoint quản trị dù UI ẩn nút | `DENY`; giao diện không phải lớp kiểm soát. |
| PDP timeout hoặc không lấy được role | `ERROR`/fail closed; không thực hiện side effect. |
| Policy mới thu hồi permission sau khi cache có `ALLOW` | Cache được làm mới/kiểm tra phiên bản; user không tiếp tục thực hiện chức năng trái quyền. |
| Đổi HTTP method/path hoặc dùng endpoint version cũ | Guard vẫn bảo vệ action tương ứng; không có đường legacy mở. |
| Mutation mass assignment thêm trường nhạy cảm | Chỉ các trường được phép cập nhật; field đặc quyền có kiểm soát riêng. |

### 10.1. Ví dụ unit test cho policy

Giả sử policy evaluator nhận subject/action/resource/context đã được chuẩn hóa. Đoạn Vitest dưới đây là **mẫu kiểm thử khái niệm**; `evaluateInvoicePolicy` và các fixture cần được hệ thống triển khai:

```ts
import { describe, expect, it } from "vitest";
import { evaluateInvoicePolicy } from "./invoice-policy";

const validInvoice = () => ({
  id: "invoice-42",
  tenantId: "tenant-A",
  createdBy: "user-creator",
  status: "PENDING"
});

const actor = (role: string, tenantId = "tenant-A") => ({
  id: "user-approver",
  activeTenantId: tenantId,
  rolesInTenant: [role]
});

describe("invoice:approve permission", () => {
  it("từ chối viewer dù cùng tenant", () => {
    expect(evaluateInvoicePolicy(actor("viewer"), "invoice:approve", validInvoice())
      .effect).toBe("DENY");
  });

  it("cho approver có quyền và hóa đơn đúng phạm vi", () => {
    expect(evaluateInvoicePolicy(actor("approver"), "invoice:approve", validInvoice())
      .effect).toBe("ALLOW");
  });

  it("từ chối approver của tenant khác", () => {
    expect(evaluateInvoicePolicy(actor("approver", "tenant-B"),
      "invoice:approve", validInvoice()).effect).toBe("DENY");
  });

  it("từ chối gọi action không được cấp", () => {
    expect(evaluateInvoicePolicy(actor("approver"),
      "tenant:role:assign", validInvoice()).effect).toBe("DENY");
  });

  it("từ chối tự phê duyệt theo separation of duties", () => {
    const invoice = { ...validInvoice(), createdBy: "user-approver" };
    expect(evaluateInvoicePolicy(actor("approver"),
      "invoice:approve", invoice).effect).toBe("DENY");
  });
});
```

Unit test chính sách trả `DENY` đúng **không chứng minh** route đã gọi evaluator. Cần thêm integration test dùng hai principal khác role/tenant, gửi request tới endpoint thực và xác nhận invoice không đổi. Khi kiểm thử URL hoặc method khác, mục đích là bảo đảm không có đường thực thi không gọi PEP, không phải chỉ đoán rằng lỗi `404` nghĩa là an toàn.

### 10.2. Tích hợp kiểm thử HTTP và side effect

Ví dụ khung kiểm thử với Supertest, dùng API/test DB cục bộ và hàm cấp token test do bộ fixture cung cấp:

```ts
// MINH HỌA: app, testTokens, testDb, seedInvoice là test fixtures.
it("viewer không thể phê duyệt hóa đơn qua API", async () => {
  const invoice = await seedInvoice({
    id: "invoice-42", tenantId: "tenant-A", status: "PENDING"
  });

  const response = await request(app)
    .post(`/api/invoices/${invoice.id}/approve`)
    .set("Authorization", `Bearer ${testTokens.viewerTenantA}`);

  expect(response.status).toBe(403);
  expect((await testDb.getInvoice(invoice.id)).status).toBe("PENDING");
  expect(await testDb.countApprovalEvents(invoice.id)).toBe(0);
});
```

Mã dùng fixture giả định và chưa phải bài test chạy độc lập. Trong sản phẩm thật, test cần xác nhận cả các hệ thống phụ như outbox, message queue và audit để phát hiện tình huống “API trả 403 nhưng side effect đã xảy ra”. Có thể chọn `404` để không tiết lộ object tùy hợp đồng API; assertion cần khớp hợp đồng đã thống nhất.

## 11. Quan sát và kiểm toán các lần thử gọi chức năng trái quyền

Khi PEP đưa ra `DENY` hoặc `ERROR`, audit event nên có đủ dữ liệu để trả lời **ai gọi chức năng gì trên resource nào và tại sao bị chặn**:

```json
{
  "event_type": "AUTHORIZATION_DECISION",
  "event_id": "3932274a-f49d-42bc-90df-ff2ae583a98d",
  "request_id": "req-approve-108",
  "service": "billing-api",
  "subject_id": "user-viewer-17",
  "subject_tenant_id": "tenant-A",
  "action": "invoice:approve",
  "resource": { "type": "invoice", "id": "invoice-42", "tenant_id": "tenant-A" },
  "decision": "DENY",
  "reason_code": "FUNCTION_PERMISSION_MISSING",
  "policy": { "id": "invoices.approve", "version": "v5" },
  "enforcement_result": "BLOCKED"
}
```

Không ghi raw token, session cookie, API key hoặc payload nhạy cảm. Một người bị từ chối quyền không đồng nghĩa là kẻ tấn công: có thể dùng client cũ hoặc vừa bị thu hồi role. Dù vậy, tỷ lệ `DENY` trên `tenant:role:assign`, `policy:activate` hay `report:export` tăng bất thường là tín hiệu cần điều tra. Đối chiếu với access log, thay đổi role/policy, mã HTTP và **trạng thái dữ liệu thực tế** để xác định tác động.

Audit log không thể thay thế PEP: nếu service ghi `DENY` rồi vẫn gọi repository, bảo mật đã thất bại. Nên giám sát cả **đường bị từ chối** lẫn sự thay đổi bất thường trong số lần các chức năng đặc quyền thực sự hoàn thành.

## 12. Bài thực hành: phát hiện BFLA trong endpoint đổi vai trò

Xét mã giả sau trong ứng dụng đa tenant:

```ts
app.patch("/api/tenants/:tenantId/users/:userId/role", requireLogin,
  async (req, res) => {
    await membershipStore.setRole({
      tenantId: req.params.tenantId,
      userId: req.params.userId,
      newRole: req.body.role
    });
    res.sendStatus(204);
  }
);
```

**Câu hỏi:** tìm ít nhất năm vấn đề về authorization và đề xuất cách kiểm thử.

**Gợi ý đáp án:** (1) `requireLogin` chỉ xác thực, thiếu permission `tenant:role:assign`; (2) không xác minh caller có quyền quản trị trong tenant đích; (3) tin tenant từ URL mà không đối chiếu membership/tenant của target; (4) không kiểm tra **role đích** có nằm trong danh sách caller được phép gán, có thể tự nâng quyền; (5) không kiểm tra người thực hiện có tự sửa role của chính mình hoặc vi phạm separation of duties không; (6) không giới hạn trạng thái/quyền object và thiếu kiểm toán; (7) thiếu bảo vệ transaction/race và trạng thái khi role bị đổi đồng thời. Cần đưa PEP vào service, policy RBAC/ABAC và tenant/object, kiểm tra role escalation và thay đổi DB có điều kiện. Test user thường gọi endpoint, admin A sửa user B, tự gán superadmin, thay role chưa được cấp và gọi qua đường API thay vì UI; mọi ca trái quyền phải không tạo side effect.

## 13. Checklist rà soát BFLA trước khi triển khai

1. **Lập danh mục chức năng:** REST methods, GraphQL resolver, RPC, WebSocket, CLI, worker, search/export/download và admin actions.
2. **Gắn action rõ ràng:** mỗi chức năng quan trọng có permission riêng, không chỉ dựa vào `requireLogin` hoặc vai trò tổng quát.
3. **Kiểm tra server-side:** PEP tại service/entrypoint phù hợp, PDP đánh giá subject/action/resource/context và mặc định từ chối.
4. **Giữ phạm vi tenant/object:** role đúng tenant, kiểm tra owner/ACL/resource status và role đích; repository có predicate/transaction bảo vệ.
5. **Loại bỏ dữ liệu quyền do client tự khai:** không tin `role`, `isAdmin`, `canApprove`, `tenantId` hoặc `skipAuthorization` từ body/header.
6. **Không có đường vòng:** các đường legacy, internal, GraphQL, batch, scheduled job và worker đều dùng cơ chế authorization phù hợp.
7. **Quản lý thay đổi quyền:** version policy/role mapping, review, test trường hợp `DENY -> ALLOW`, làm mới cache khi quyền được thu hồi.
8. **Kiểm tra cả tác động:** negative integration tests xác nhận dữ liệu, queue, file export và sự kiện không thay đổi sau `DENY` hoặc `ERROR`.
9. **Audit an toàn:** ghi đúng subject, action, resource, tenant, policy version, reason code và kết quả chặn; không log secret.

**BFLA** nhắc rằng một chức năng tồn tại trong hệ thống không có nghĩa mọi người đã đăng nhập đều được gọi nó. Muốn phòng tránh lỗ hổng, hãy đặt quyền **trên chính hành động nghiệp vụ**, thực thi tại server ở mọi đường vào, kết hợp kiểm tra đối tượng/tenant và chứng minh bằng kiểm thử rằng các lời gọi trái quyền không gây bất kỳ tác động nhạy cảm nào.
