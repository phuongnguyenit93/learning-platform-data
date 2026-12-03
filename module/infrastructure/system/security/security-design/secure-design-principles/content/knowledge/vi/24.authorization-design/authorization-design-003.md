# Deny by default — Mặc định từ chối trong thiết kế phân quyền

Một nhóm phát triển xây dựng API quản lý tài liệu cho nhiều khách hàng. Quy tắc ban đầu của họ là: “Nếu người dùng không bị đánh dấu là `guest`, hãy cho truy cập.” Ứng dụng hoạt động bình thường với hai vai trò `admin` và `member`. Vài tháng sau, sản phẩm có thêm vai trò `external_auditor`, một endpoint xuất dữ liệu và một worker xử lý báo cáo. Không ai cập nhật đầy đủ các nhánh phân quyền cũ. Vì `external_auditor !== guest`, một số người chỉ được xem báo cáo tổng hợp lại có thể tải tài liệu gốc của tenant khác.

Mẫu lỗi này xuất hiện khi hệ thống **cho phép theo mặc định và chỉ từ chối những trường hợp được liệt kê**. Một quyền, vai trò, chức năng, trạng thái hay đường truy cập mới không nằm trong danh sách cấm có thể được mở ngoài ý định.

Nguyên tắc **Deny by default** đảo chiều giả định đó: **nếu chưa có bằng chứng và quyết định cho phép phù hợp, hành động không được thực hiện**. Quyền truy cập phải được cấp qua **quy tắc cho phép có điều kiện cụ thể**, thay vì dựa vào sự vắng mặt của lý do từ chối.

Trong chương **Authorization design**, bài **“Deny by default”** tập trung vào cách vận dụng mặc định từ chối từ thiết kế policy đến API, database, cache, queue, worker, dữ liệu đa tenant, đối tác và control plane. Đây là một phần của học phần *Secure Design Principles*, hướng tới **đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu và xử lý lỗi theo hướng bảo vệ hệ thống**; xác định ranh giới tin cậy, giảm bề mặt tấn công và đánh giá kiến trúc trước khi triển khai.

> **Bất biến nền tảng:** một thao tác nhạy cảm chỉ được thực hiện khi **principal đã được xác minh** có **quyền tường minh đối với đúng action, resource và context**, không có điều kiện cấm áp dụng, và điểm thực thi xác nhận kết quả `ALLOW`. Mọi trường hợp còn lại không được chuyển thành hành động thành công.

## 1. Kết quả cần đạt

Sau bài này, người học có thể:

1. Giải thích vì sao **mặc định từ chối** an toàn hơn mô hình cho phép trừ khi bị cấm.
2. Phân biệt authentication, authorization, `ALLOW`, `DENY`, `NOT_APPLICABLE` và `INDETERMINATE`.
3. Xây dựng policy theo **principal – action – resource – context** thay vì chỉ so sánh role đơn giản.
4. Thiết kế hành vi khi endpoint, permission, role, tenant hoặc resource mới xuất hiện.
5. Bảo đảm luồng REST, GraphQL, gRPC, worker, queue, webhook và admin tool **không tạo đường bỏ qua kiểm tra quyền**.
6. Áp dụng phòng vệ chiều sâu bằng IAM, scope dữ liệu, RLS và private storage.
7. Xử lý policy service lỗi, thiếu thuộc tính, cache cũ hoặc quyền thay đổi theo hướng **fail securely**.
8. Kiểm thử rằng request trái quyền **không chỉ trả lỗi HTTP mà còn không tạo side effect**.

## 2. Định nghĩa đúng về Deny by default

**Deny by default** là nguyên tắc phân quyền trong đó **quyết định cuối mặc định là từ chối**, và chỉ chuyển sang cho phép khi một chính sách được thiết kế có chủ đích chứng minh rằng tất cả điều kiện bắt buộc đã thỏa.

Có thể diễn đạt ở cấp hành động:

\[
\operatorname{Permit}(p,a,r,c)
=
\begin{cases}
\text{true}, & \text{khi policy có thẩm quyền trả ALLOW hợp lệ}\\
\text{false}, & \text{trong mọi trường hợp khác}
\end{cases}
\]

Trong đó:

- \(p\): **principal** — user, workload, service account hoặc system job.
- \(a\): **action** — đọc, sửa, xóa, chia sẻ, phê duyệt, hoàn tiền, xuất dữ liệu...
- \(r\): **resource** — tài liệu, hóa đơn, tài khoản, hàng trong bảng, một API capability...
- \(c\): **context** — tenant, thời điểm, trạng thái, môi trường, approval, nguồn yêu cầu, phiên bản policy...

Công thức mô tả **quyết định tại điểm thực thi**, không có nghĩa mọi policy engine bên trong chỉ có hai kết quả. Một PDP có thể phân biệt nhiều loại kết quả để phục vụ chẩn đoán và kết hợp chính sách, nhưng PEP **không được xem trạng thái không rõ là ALLOW**.

### Ba nguyên tắc thực hành

- **Không có allow rule phù hợp → từ chối.**
- **Thiếu dữ liệu cần thiết để xác minh quyền → không thực thi.**
- **Có deny rule bắt buộc áp dụng → không cho phép chỉ vì một allow rule khác cũng khớp**, trừ khi hệ thống có chính sách kết hợp được thiết kế và phê duyệt rõ ràng.

### Điều gì không đồng nghĩa Deny by default?

| Cách hiểu sai | Sự khác biệt |
| --- | --- |
| “Chặn mọi request vĩnh viễn” | Hệ thống vẫn phải có những allow rule rõ ràng cho chức năng hợp lệ |
| “Chỉ cần login” | Authentication không chứng minh quyền đối với một action/resource |
| “Chỉ có role admin mới làm được mọi việc” | Quyền admin có thể giới hạn theo tenant, nhiệm vụ, thời hạn |
| “Có một firewall default deny” | Network policy chỉ là một lớp; business authorization vẫn phải kiểm tra |
| “Trả 403 cho lỗi bất kỳ” | Kết quả không rõ cần phân loại để vận hành; nhưng không được phát sinh side effect |
| “Không viết deny rule nghĩa là cho phép” | Đây chính là tư duy trái với mặc định từ chối |

## 3. So sánh Allow by default với Deny by default

### Anti-pattern: cho phép nếu không nằm trong danh sách cấm

```ts
// CỐ TÌNH KHÔNG AN TOÀN.
function canDownloadDocument(user: User): boolean {
  return user.role !== "guest";
}
```

Với vai trò `external_auditor` mới, biểu thức trả `true` dù không có quy tắc cho phép tải file. Với user `role=undefined` do lỗi mapping, biểu thức cũng có thể trả `true`.

Tương tự:

```ts
// SAI: dùng phủ định của điều cấm làm quyền.
if (!blockedActions.includes(request.action)) {
  await executeSensitiveAction(request);
}
```

Một action mới không nằm trong `blockedActions` sẽ tự được thực hiện.

### Mô hình có allowlist tường minh

```ts
type Role = "viewer" | "editor" | "tenant_admin";

const permissions: Readonly<Record<Role, ReadonlySet<string>>> = {
  viewer: new Set(["document.read"]),
  editor: new Set(["document.read", "document.edit"]),
  tenant_admin: new Set([
    "document.read",
    "document.edit",
    "document.share",
    "document.delete"
  ])
};

function hasRoleAction(
  role: unknown,
  action: string
): boolean {
  if (typeof role !== "string" ||
      !Object.prototype.hasOwnProperty.call(permissions, role)) {
    return false;
  }
  return permissions[role as Role].has(action);
}
```

Cách này tránh trường hợp **role/action chưa biết tự được cấp quyền**. Tuy nhiên, nó mới là **kiểm tra role–action**, chưa chứng minh người dùng được thao tác với **tài liệu cụ thể**. Để hoàn chỉnh, vẫn cần kiểm tra tenant, ACL, ownership, classification, trạng thái và những quy tắc cấm.

### Ma trận tác động khi hệ thống thay đổi

| Thay đổi | Allow by default | Deny by default |
| --- | --- | --- |
| Thêm role mới | Có thể được phép vì không có trong danh sách cấm | Không có permission nên bị từ chối |
| Thêm endpoint xuất dữ liệu | Có thể bỏ qua check cũ nếu routing không bao phủ | Không expose/không cho chạy trước khi gắn policy |
| Thêm action `payment.refund` | Có thể được bật vì “không bị chặn” | Chỉ principal có permission rõ mới dùng |
| Thiếu `tenantId` hoặc ACL | Có thể fallback global scope | Không giải quyết được quyền → không thực thi |
| Policy service timeout | Có nguy cơ bỏ qua check để giữ availability | Không thực hiện action cần quyết định quyền |
| Resource mới tạo | Có thể kế thừa public access ngoài ý định | Private cho đến khi policy chia sẻ hợp lệ được áp dụng |

**Giá trị của deny by default nằm ở khả năng chống lỗi thay đổi**: khi developer quên viết rule cho một trường hợp mới, hậu quả ban đầu là tính năng chưa hoạt động như mong muốn, không phải dữ liệu bị mở trái phép.

## 4. Authentication khác authorization

Hệ thống không thể thiết kế deny by default đúng nếu đánh đồng “đã biết người gửi” với “được phép làm”.

- **Authentication:** bằng chứng caller là ai — session, token, workload identity, mTLS...
- **Authorization:** caller có quyền thực hiện action trên resource trong context hiện tại không?
- **Validation:** input có đúng định dạng và giới hạn không?
- **Business invariants:** resource có ở trạng thái hợp lệ để thực hiện action không?

Một request có JWT hợp lệ và input đúng schema vẫn có thể **không được phép** xóa tài liệu của tenant khác.

```text
Token hợp lệ cho user_A
  ≠ user_A được document.delete
  ≠ user_A được xóa document_B1
  ≠ document_B1 đang ở trạng thái được phép xóa
```

### Ví dụ

User A có quyền `document.read` với D1, nhưng không có `document.share`. API nhận:

```http
POST /documents/D1/share HTTP/1.1
Authorization: Bearer <token-hợp-lệ>
Content-Type: application/json

{"recipientId":"user_B","permission":"document.read"}
```

Token có thể xác thực user A chính xác. **Deny by default** vẫn yêu cầu action `document.share` được cấp trên D1 và recipient B thuộc phạm vi cho phép. Không thể suy quyền chia sẻ từ quyền đọc.

## 5. Principal – Action – Resource – Context

Một kiểm tra quyền đúng cần đủ thông tin để phân biệt **quyền chung** và **quyền trên đối tượng cụ thể**.

| Thuộc tính | Ví dụ | Nguồn có thẩm quyền |
| --- | --- | --- |
| Principal | `user_17`, `report_worker` | Identity/session/workload authentication đã xác minh |
| Action | `invoice.approve` | Operation server chọn từ endpoint/use case |
| Resource | Hóa đơn I1 thuộc tenant A | Metadata/database đáng tin |
| Tenant | Tenant A mà user đang là thành viên | Membership/tenant authorization đáng tin |
| Ownership/relationship | User là owner/editor/viewer của D1 | ACL/ReBAC/quan hệ domain đã kiểm chứng |
| Business state | Invoice đang `SUBMITTED` | Bản ghi có thẩm quyền ở thời điểm quyết định |
| Approval/SoD | Có phê duyệt độc lập cho hành động | Workflow approval có scope/version/TTL |
| Time/environment | Grant còn hiệu lực, request ở production | Nguồn thời gian/chính sách và môi trường |
| Sensitivity | Resource `RESTRICTED` | Phân loại dữ liệu có thẩm quyền |

### Không nhận các thuộc tính quyết định quyền từ client

```json
{
  "documentId": "D1",
  "tenantId": "tenant_B",
  "role": "admin",
  "isAuthorized": true,
  "skipPolicy": true
}
```

Client được đề xuất đối tượng muốn thao tác; nó **không được tự xác nhận** role, tenant membership, policy decision hoặc quyền bỏ qua bảo mật. Server phải ánh xạ `documentId` sang resource thực và đánh giá quyền dựa trên principal/context đáng tin.

### “Owner” không phải giấy phép vạn năng

Một policy có thể quy định owner có quyền sửa bản nháp nhưng **không được xóa tài liệu đang bị legal hold**, không được xuất dữ liệu quá nhạy cảm hoặc thay role cấp tổ chức. Ownership là một thuộc tính đầu vào của chính sách, không phải ALLOW vô điều kiện.

## 6. Các kết quả policy: Permit, Deny, Not applicable, Indeterminate

Một số policy engine chỉ trả boolean. Những hệ thống phức tạp thường cần phân biệt bốn kết quả về mặt nội bộ:

| Kết quả | Ý nghĩa | Hành động tại PEP |
| --- | --- | --- |
| `PERMIT` hoặc `ALLOW` | Có rule cho phép hợp lệ sau khi áp chính sách kết hợp | Có thể thực hiện, nếu các điều kiện bắt buộc khác cũng thỏa |
| `DENY` | Rule cấm áp dụng hoặc không được phép theo policy | Không thực hiện |
| `NOT_APPLICABLE` | Không có policy phù hợp với request/action/resource | **Không thực hiện** |
| `INDETERMINATE` | Thiếu thuộc tính, policy lỗi hoặc không đánh giá được | **Không thực hiện** |

**Điểm quan trọng:** `NOT_APPLICABLE` không phải “không bị cấm” mà là **không có căn cứ cấp quyền**.

### Pseudocode PEP

```ts
type Decision =
  | { kind: "PERMIT"; policyId: string; version: string }
  | { kind: "DENY"; reasonCode: string }
  | { kind: "NOT_APPLICABLE" }
  | { kind: "INDETERMINATE"; errorCode: string };

function enforce(decision: Decision): void {
  if (decision.kind !== "PERMIT") {
    throw new AccessDenied();
  }
}
```

Trong ứng dụng thật, nên phân biệt lỗi policy không khả dụng với DENY trong **audit/observability** để xử lý vận hành. Nhưng cả hai đều không tạo side effect nhạy cảm nếu chưa có PERMIT.

### Không xử lý lỗi bằng truthy/falsy mơ hồ

```ts
// CỐ TÌNH SAI: undefined hoặc lỗi được chuyển thành true.
try {
  return await policyService.check(request);
} catch {
  return true;
}
```

`catch { return true }` là **fail-open**: đúng lúc không thể xác minh quyền, hệ thống cho phép thay vì từ chối.

## 7. Policy combining và xung đột ALLOW/DENY

Một người dùng có thể thỏa đồng thời nhiều rule:

- Vai trò tenant admin cho phép đọc tài liệu trong tenant.
- Phân loại tài liệu `RESTRICTED` cấm xuất file gốc.
- Một grant đặc biệt cho phép đọc metadata nhưng không xem nội dung.
- Chính sách legal hold cấm xóa.
- Chính sách vận hành cấm tác vụ khi approval hết hiệu lực.

Hệ thống cần **thuật toán kết hợp chính sách** được xác định rõ, không phụ thuộc thứ tự ngẫu nhiên của danh sách rule.

### Các mô hình thường gặp

- **Deny-overrides:** có một deny rule bắt buộc phù hợp thì từ chối dù rule khác permit.
- **Permit-overrides:** có permit rule phù hợp có thể thắng deny; chỉ thích hợp khi threat model và mục tiêu policy thực sự yêu cầu, cần đánh giá rất thận trọng.
- **First-applicable:** rule đầu tiên áp dụng quyết định; thứ tự trở thành yếu tố bảo mật.
- **All-required / intersection:** phải có nhiều nhóm điều kiện độc lập cùng cho phép, ví dụ quyền user **và** quyền workload **và** domain invariant.

**Không có thuật toán kết hợp nào tự an toàn trong mọi trường hợp.** Nhưng với những **điều kiện cấm bắt buộc** như cross-tenant isolation, legal hold hoặc policy phân loại, việc một rule permit chung vô hiệu hóa deny là rủi ro lớn.

### Minh họa thiết kế hợp thành

```text
PERMIT chỉ khi:
  principal hợp lệ
  AND allow rule cho action/resource khớp
  AND membership/tenant scope hợp lệ
  AND dữ liệu có đủ thuộc tính để đánh giá
  AND không có mandatory deny rule
  AND trạng thái nghiệp vụ/approval hợp lệ
  AND điểm thực thi có quyền hạ tầng phù hợp

Bất kỳ điều kiện bắt buộc nào sai/không xác định:
  KHÔNG THỰC THI
```

### Lỗi phổ biến ở thứ tự rule

```ts
// SAI: admin rule chung chạy trước, bỏ qua cấm RESTRICTED.
if (actor.role === "tenant_admin") return "PERMIT";
if (resource.classification === "RESTRICTED") return "DENY";
```

Cách tốt hơn là áp **mandatory constraints** độc lập trước khi đưa ra permit cuối, hoặc dùng policy engine với semantics kết hợp đã được kiểm thử:

```ts
if (resource.classification === "RESTRICTED" &&
    action === "document.export_raw") {
  return { kind: "DENY", reasonCode: "RESTRICTED_EXPORT" };
}
if (await hasExplicitPermission(actor, action, resource)) {
  return { kind: "PERMIT", policyId: "document-rule", version: "v3" };
}
return { kind: "NOT_APPLICABLE" };
```

Ví dụ chỉ minh họa một rule bắt buộc; thực tế phải kết hợp mọi policy liên quan và xử lý lỗi đánh giá đúng.

## 8. RBAC, ABAC và ReBAC đều cần mặc định từ chối

### Role-Based Access Control (RBAC)

RBAC cấp permission cho role. **Role mới** không có permission cho đến khi được gán tường minh.

| Role | `document.read` | `document.edit` | `document.share` | `document.export_raw` |
| --- | --- | --- | --- | --- |
| Viewer | Có điều kiện | Không | Không | Không |
| Editor | Có điều kiện | Có điều kiện | Không | Không |
| Tenant admin | Có điều kiện | Có điều kiện | Có điều kiện | Tùy policy dữ liệu |
| Unknown role | Không | Không | Không | Không |

“Có điều kiện” nghĩa là cần thêm resource/tenant/state checks, không chỉ role.

### Attribute-Based Access Control (ABAC)

ABAC dựa trên thuộc tính user, resource và environment. Khi thiếu một thuộc tính **bắt buộc**, không được tự giả định giá trị có lợi:

```text
ALLOW document.export nếu:
  actor.tenantId == document.tenantId
  AND actor.clearance >= document.classification
  AND document.exportAllowed == true
  AND grant.expiresAt > now
```

Nếu `document.classification` hoặc `grant.expiresAt` không đọc được, đó không phải bằng chứng cho phép.

### Relationship-Based Access Control (ReBAC)

ReBAC dựa trên quan hệ như owner, project member, reviewer hoặc document viewer.

```text
user A --member_of--> project P
document D --belongs_to--> project P
user A --can_read--> document D   (chỉ khi chính sách suy ra hợp lệ)
```

Nếu đồ thị quan hệ không tìm thấy đường ủy quyền phù hợp, **không được mặc định rằng user có quyền chỉ vì cùng tổ chức hoặc đoán được document ID**.

### Tránh hiểu nhầm việc kết hợp mô hình

RBAC, ABAC và ReBAC có thể kết hợp. Nhưng:

- Có role không làm vô hiệu mandatory deny.
- Có quan hệ membership không tự cho quyền của tenant khác.
- Có ABAC attribute từ client không biến thành thuộc tính đáng tin.
- Một policy “chưa biết cách đánh giá” không được trả PERMIT.

## 9. Ví dụ xuyên suốt: API tài liệu SaaS nhiều tenant

Giả sử nền tảng quản lý tài liệu có:

- `tenant_A` và `tenant_B`.
- User U thuộc tenant A với quyền xem tài liệu D1.
- D2 thuộc tenant B.
- D1 có thể ở trạng thái `DRAFT`, `ACTIVE`, `ARCHIVED` hoặc `DELETED`.
- Tài liệu có phân loại `PUBLIC`, `INTERNAL`, `RESTRICTED`.
- Quyền user đến từ membership, ACL và policy nghiệp vụ.
- Nội dung file nằm trong object storage private.

### Bất biến

**I1:** U không đọc D2 bằng cách đoán `documentId` hoặc thay `tenantId` trong request.

**I2:** Quyền `document.read` không tự cho `document.share`, `document.delete` hoặc `document.export_raw`.

**I3:** Resource `RESTRICTED` không thể bị xuất trái mandatory policy dù actor có role chung `tenant_admin`.

**I4:** Không có ALLOW rõ ràng thì không trả byte, signed URL, file export hoặc cache chứa nội dung nhạy cảm.

**I5:** HTTP, GraphQL, worker, admin tool và API nội bộ giữ những bất biến tương đương.

**I6:** Resource mới mặc định riêng tư, chỉ chia sẻ khi grant được cấp có chủ đích.

### Một access matrix theo object

| Principal | Action | Resource | Decision dự kiến |
| --- | --- | --- | --- |
| U tenant A | `read` | D1 được cấp quyền | PERMIT |
| U tenant A | `read` | D2 tenant B | DENY |
| U tenant A | `share` | D1 nhưng thiếu share grant | DENY |
| Tenant admin A | `delete` | D1 đang legal hold | DENY |
| Reviewer A | `approve` | D1, không phải approver | DENY |
| Unknown principal | `read` | D1 nội bộ | DENY |
| Anonymous | `read` | Một trang public được công bố rõ | Có thể PERMIT theo public policy |
| Workload exporter | `export` | Job được cấp scope tenant A | PERMIT đúng phạm vi |
| Workload exporter | `export` | Job thiếu grant hoặc tenant B | DENY |

**Deny by default không có nghĩa tài nguyên công khai là bất khả thi.** Một tài nguyên public có thể có **allow rule cho anonymous** được định nghĩa rõ, chỉ với những field và action công khai.

## 10. Thiết kế API: từ controller mỏng tới secure use case

### Anti-pattern: check role chung ở controller

```ts
// CỐ TÌNH KHÔNG AN TOÀN.
app.get("/documents/:id", requireLogin, async (req, res) => {
  if (req.user.role !== "guest") {
    const document = await database.documents.findById(req.params.id);
    return res.json(document);
  }
  return res.sendStatus(403);
});
```

Đã xác thực user nhưng không kiểm tra **tài liệu thuộc tenant nào**, action thực hiện là gì và field nào được phép trả.

### Thiết kế hợp đồng bảo mật rõ

```ts
type VerifiedActor = Readonly<{
  userId: string;
  activeTenantId: string;
}>;

type DocumentMeta = Readonly<{
  id: string;
  tenantId: string;
  classification: "PUBLIC" | "INTERNAL" | "RESTRICTED";
  state: "ACTIVE" | "ARCHIVED" | "DELETED";
  version: number;
}>;

type AuthorizationRequest = {
  actor: VerifiedActor;
  action: "document.read" | "document.share" | "document.delete";
  resource: DocumentMeta;
};

async function readDocument(
  actor: VerifiedActor,
  documentId: string
) {
  // Phạm vi tenant phải lấy từ danh tính đã xác minh.
  const doc = await documents.findScoped({
    documentId,
    tenantId: actor.activeTenantId
  });
  if (!doc || doc.state === "DELETED") {
    throw new ResourceUnavailable();
  }

  const decision = await policy.evaluate({
    actor,
    action: "document.read",
    resource: doc
  });
  if (decision.kind !== "PERMIT") {
    throw new AccessDenied();
  }

  const fields = permittedProjection(decision, doc);
  return documents.readFields(doc.id, fields);
}
```

Đây là **pseudocode học thuật**. Cần implement `VerifiedActor` bằng nguồn xác thực đáng tin, tránh **type assertion** từ JSON; `findScoped` và `readFields` phải bảo vệ đúng scope; hàm `permittedProjection` phải xuất phát từ policy đã kiểm chứng. Những điều kiện quan trọng ở thời điểm đọc/ghi phải chịu transaction/version/ràng buộc phù hợp.

### Controller không nên tự tạo quyền

```ts
app.get("/documents/:id", async (req, res) => {
  const actor = await requireVerifiedActor(req);
  const id = parseDocumentId(req.params.id);

  const result = await documentUseCases.readDocument(actor, id);
  res.setHeader("Cache-Control", "private, no-store");
  return res.json(result);
});
```

Controller chỉ điều phối. Nó không nhận cờ `isAdmin`, `skipAuthorization` hay `tenantId` tự khai rồi chuyển thành ALLOW.

## 11. Không cho endpoint mới tự công khai

Trong API có hàng chục route, lỗi thường đến từ một endpoint mới hoặc alias cũ không được gắn middleware/policy.

### Anti-pattern: bảo vệ một số route được liệt kê

```ts
// SAI: route không nằm trong protectedRoutes có thể được truy cập tự do.
const protectedRoutes = ["/billing", "/admin"];

app.use((req, res, next) => {
  if (!protectedRoutes.some(path => req.path.startsWith(path))) {
    return next();
  }
  return requireLogin(req, res, next);
});
```

Khi thêm `/exports` hoặc `/api/v2/documents/:id/raw`, route có thể không được bảo vệ. Cả đường gRPC, WebSocket, GraphQL hoặc webhook mới cũng dễ nằm ngoài middleware.

### Thiết kế: không có policy thì không expose operation

Có thể mô hình hóa mỗi route bằng metadata bắt buộc:

```ts
type RoutePolicy =
  | { access: "public"; publicPolicyId: string }
  | { access: "authenticated"; action: KnownAction }
  | { access: "service"; action: KnownServiceAction };

function registerRoute(
  route: RouteDefinition,
  policy: RoutePolicy | undefined
) {
  if (!policy) throw new Error("ROUTE_WITHOUT_AUTHORIZATION_POLICY");

  if (policy.access === "public") {
    assertApprovedPublicPolicy(policy.publicPolicyId);
  }
  router.register(route, enforceRoutePolicy(policy));
}
```

Đây là **mẫu thiết kế**: không cần mọi framework dùng cú pháp trên, nhưng ý tưởng là **policy phải được chỉ định trước khi route sẵn sàng phục vụ**. Một route “public” nên là quyết định tường minh, không phải giá trị mặc định khi developer quên gắn decorator.

### Đối với action mới

- Action mới **không tự nhận permission** của action gần giống.
- Permission enum/scheme cập nhật phải có owner và review.
- Role mới mặc định không có action mới trừ khi chính sách nói rõ.
- API version mới và alias path phải đi qua enforcement tương đương.
- WebSocket subscriptions, gRPC methods, GraphQL fields và batch jobs cũng cần mapping action.

## 12. Tài nguyên mới và quyền mặc định

Deny by default áp dụng ngay từ lúc **tạo tài nguyên**. Nếu tạo file mới rồi sau đó mới đổi ACL từ public sang private, có thể tồn tại một khoảng hở.

### Mặc định an toàn khi tạo

| Loại tài nguyên | Mặc định nên chọn theo mục đích |
| --- | --- |
| Tài liệu người dùng | Private trong scope owner/tenant, không chia sẻ công khai |
| Object storage | Private; chỉ identity cần thiết có quyền |
| Project mới | Không có thành viên ngoài creator/chính sách tổ chức rõ |
| API key mới | Scope tối thiểu, không cấp admin mặc định |
| User mới | Role cơ bản với quyền cần thiết, không gắn admin |
| Service account mới | Không có action đặc quyền cho tới khi được cấp |
| Queue/topic mới | Producer/consumer ACL hạn chế |
| Database table mới | Quyền access theo role, không grant rộng mặc định |
| Feature/endpoint mới | Chưa public nếu chưa khai báo policy |
| Signed URL | Chỉ phát khi được phép, scope/TTL phù hợp |

**Một ứng dụng có tính năng công khai hoàn toàn vẫn có thể deny by default** nếu “public” là policy rõ ràng áp dụng cho **đúng tài nguyên và dữ liệu**.

### Quyền kế thừa

Khi tài liệu con kế thừa quyền từ project cha, cần xác định:

- Loại quyền nào được kế thừa?
- Có trường hợp resource con bị phân loại nhạy cảm hơn?
- Một deny policy ở con có ghi đè allow ở cha không?
- Khi chuyển tài liệu sang project khác, ACL và các signed URL trước đó xử lý ra sao?
- Có thể có quan hệ cha bị cycle hoặc dữ liệu quan hệ không đầy đủ không?

Không được coi “cùng project” là ALLOW cho mọi loại action nếu contract còn điều kiện.

## 13. Authorization trong hệ thống nhiều tenant

**Tenant isolation** là trường hợp đặc biệt quan trọng: một principal có thể hợp lệ, được cấp role cao trong tenant A, nhưng **không được quyền trên tenant B**.

### Bẫy thường gặp

```ts
// SAI: lấy tenant từ client, dùng credential đọc mọi tenant.
const tenantId = req.headers["x-tenant-id"];
const invoices = await db.invoices.findAll({ tenantId });
```

Nếu user thay `X-Tenant-Id` sang B, query có thể trả dữ liệu B.

### Mô hình an toàn hơn

1. Xác thực user/workload identity.
2. Nếu user chọn active tenant, kiểm tra user **là thành viên và có quyền trong tenant được chọn**.
3. Đặt tenant context có nguồn đáng tin.
4. Lấy resource metadata theo ID và scope tenant đã xác minh.
5. Đánh giá permission trên object/field/action.
6. Query, cache, queue, storage và audit giữ đúng scope.

### Không tin route tenant là quyền

```http
GET /tenants/tenant_B/invoices/inv_900 HTTP/1.1
Authorization: Bearer <token-user-A>
```

Path này thể hiện **ý định yêu cầu** tenant B. Nó không chứng minh user A có quyền truy cập tenant B. Server phải kiểm tra quan hệ membership/authorization trước khi thực hiện.

### Khi user thuộc nhiều tenant

Cần tách:

- Danh sách tenant user là thành viên.
- Tenant đang hoạt động cho request.
- Role/permission **theo từng tenant**.
- Resource thuộc tenant nào.
- Các hành động cross-tenant được phê duyệt đặc biệt nếu có.

Một role `tenant_admin` trong tenant A không tự tương đương `tenant_admin` của toàn hệ thống.

## 14. Database scope và Row-Level Security (RLS)

Application authorization là bắt buộc, nhưng **phòng vệ chiều sâu** có thể đặt thêm giới hạn ở database.

### Ví dụ truy vấn có scope

```sql
SELECT id, tenant_id, total_amount, status
FROM invoices
WHERE id = $1
  AND tenant_id = $2;
```

`$2` phải lấy từ tenant context đã xác minh, không từ header tự khai.

### PostgreSQL RLS minh họa

```sql
-- Demo: dùng tenant_id dạng text để tập trung vào RLS;
-- hệ thống thật chọn schema/kiểu dữ liệu theo domain.
CREATE TABLE tenant_documents (
  id text PRIMARY KEY,
  tenant_id text NOT NULL,
  body text NOT NULL
);

ALTER TABLE tenant_documents ENABLE ROW LEVEL SECURITY;
ALTER TABLE tenant_documents FORCE ROW LEVEL SECURITY;

-- Áp cho role ứng dụng đã được cấu hình phù hợp.
CREATE POLICY tenant_read_policy
  ON tenant_documents
  FOR SELECT
  TO app_document_reader
  USING (
    tenant_id = current_setting('app.tenant_id', true)
  );

-- Không có policy INSERT/UPDATE/DELETE cho role này:
-- những thao tác đó không được mở theo mặc định.
```

Cần hiểu kỹ:

- Role DB phải thực sự chịu RLS; superuser và role có `BYPASSRLS` có thể bỏ qua.
- Owner của bảng có cơ chế đặc biệt; `FORCE ROW LEVEL SECURITY` giúp áp policy cho owner trong trường hợp phù hợp nhưng không ngăn superuser/`BYPASSRLS`.
- `current_setting(..., true)` có thể không được đặt; khi không khớp tenant, predicate không cho phép hàng tương ứng.
- Context `app.tenant_id` **không được lấy từ request chưa xác minh**. Nếu process bị chiếm có quyền đặt giá trị tùy ý, RLS dựa trên session variable một mình không tạo isolation chống lại process đã bị chiếm.
- Với connection pool, cần đặt context đúng transaction và tránh rò trạng thái từ request trước.
- Chính sách `FOR SELECT` không tự cho phép mutation; phải xem các policy và DB grants khác.
- RLS không tự hiểu permission nghiệp vụ như `invoice.approve`, separation of duties, approval version.

### Transaction-local tenant context

```sql
BEGIN;
SET LOCAL app.tenant_id = 'tenant_A';
SELECT id, body FROM tenant_documents;
COMMIT;
```

Đây chỉ là ví dụ vòng đời DB context. Trong production, `tenant_A` phải là thông tin có thẩm quyền, driver/pool mode phải được kiểm thử và workload cần có quyền DB tối thiểu. Không coi một `SET LOCAL` trong code là chứng minh đầy đủ mọi ranh giới bảo mật.

## 15. Database deny by default khác quyền trên object

Nếu tài khoản DB được cấp `SELECT` trên một bảng, điều đó không có nghĩa mọi user qua service đều được xem mọi hàng.

```text
DB credential:
  "Ứng dụng có thể đọc bảng hóa đơn theo quyền kỹ thuật."

Business authorization:
  "User A có thể đọc hóa đơn I thuộc tenant A,
   trong trạng thái phù hợp, với tập field được phép."

Hai quyết định thuộc hai miền khác nhau.
```

### Tại sao không dùng DB superuser cho mọi API?

Một bug thiếu tenant filter dưới credential superuser có thể làm lộ dữ liệu toàn hệ thống. Với role giới hạn và policy dữ liệu, cùng bug có thể có phạm vi nhỏ hơn.

### Mặc định từ chối ở migration và admin tool

Migration/schema maintenance có thể cần quyền cao. Đó là **đường đặc biệt** với role, thời hạn, phạm vi, review và audit riêng — không phải lý do để cấp toàn quyền cho API runtime và bỏ authorization.

## 16. Query filters, field-level permissions và danh sách kết quả

Một API `GET /documents` thường trả danh sách, không chỉ một object. Nếu chỉ kiểm role `document.read` mà bỏ scope từng bản ghi, user có thể nhìn thấy metadata của tenant khác.

### Chọn một trong hai hợp đồng rõ

- **Query được giới hạn ngay từ nguồn:** chỉ lấy những hàng nằm trong scope có thẩm quyền, kết hợp row/resource policy và phân quyền field.
- **Lấy candidate set rồi lọc theo policy:** chỉ khi khối lượng và mô hình rủi ro cho phép, bảo đảm dữ liệu chưa lọc không bị log/cache/trả ra ngoài và không có side effect trái quyền.

Không nên:

```ts
// SAI: chỉ kiểm role rồi trả mọi hàng.
if (actor.permissions.includes("document.read")) {
  return db.documents.findAll();
}
```

### Field-level deny by default

User có quyền đọc metadata không tự có quyền xem:

- Nội dung gốc.
- API key gắn tài liệu.
- Ghi chú nội bộ.
- Email cá nhân.
- ID nhạy cảm hoặc nội dung bị che.
- Link tải trực tiếp hoặc signed URL.
- Dữ liệu báo cáo tổng hợp có thể tiết lộ trường hạn chế.

Khi thêm field mới vào schema, response không được tự mở rộng chỉ vì code trả `SELECT *` hoặc serialize nguyên ORM entity.

Một pattern an toàn là **positive projection**:

```ts
function publicDocumentDto(doc: DocumentEntity) {
  return {
    id: doc.id,
    title: doc.title,
    updatedAt: doc.updatedAt
  };
}
```

Quyết định field nào được trả vẫn cần phù hợp với policy/resource classification. **Positive projection giảm rò thông tin khi thêm field mới**, nhưng không thay authorization trên object.

## 17. GraphQL: mặc định từ chối ở field và resolver

GraphQL thường có một endpoint HTTP duy nhất. Nếu chỉ xác thực ở `POST /graphql`, những field hoặc mutation bên trong có thể truy cập dữ liệu ngoài quyền.

### Ví dụ rủi ro

```graphql
query {
  document(id: "D1") {
    id
    title
    ownerEmail
    rawDownloadUrl
    auditEvents {
      actorEmail
    }
  }
}
```

Dù user được đọc `title`, họ có thể không được phép đọc `ownerEmail`, `auditEvents` hay tạo `rawDownloadUrl`.

### Cách thiết kế

1. Resolver tải resource metadata trong scope đáng tin.
2. Kiểm action **theo loại field/operation** khi các field có quyền khác nhau.
3. Không deserialize `isAdmin` hoặc `tenantId` từ GraphQL variables làm quyền.
4. Đối với collection, lọc dữ liệu theo policy và giới hạn query depth/complexity.
5. Dataloader/cache key có đủ principal/tenant/projection; không chia sẻ dữ liệu privileged qua cache.
6. Mutation có transaction, idempotency và kiểm tra trạng thái phù hợp.
7. Field mới mặc định không expose dữ liệu nhạy cảm trước review.

**Đừng dựa vào việc UI không truy vấn field đó.** Client có thể tự gửi GraphQL query khác.

## 18. gRPC, WebSocket và subscriptions

Một phương thức gRPC có thể không đi qua middleware REST; WebSocket kết nối lâu dài có thể sống qua thay đổi quyền.

Các yêu cầu:

- Xác thực identity khi thiết lập kênh theo contract.
- **Phân quyền từng RPC/operation hoặc subscription** khi hành động/tài nguyên thay đổi.
- Không coi một connection đã được xác thực là quyền toàn cục cho mọi message.
- Với subscription, xác định tenant/resource scope và cách phản ứng khi quyền bị thu hồi.
- Không để topic hoặc channel do client chọn tùy ý trở thành đường nghe dữ liệu tenant khác.
- Giới hạn batch size, event fan-out, stream duration và resource exhaustion.
- Khi service không xác minh được grant, không phát dữ liệu nhạy cảm.

Một WebSocket `subscribe("tenant_B:invoices")` từ user tenant A phải bị từ chối dù kết nối đang mở và token có chữ ký hợp lệ.

## 19. Queue, worker và job bất đồng bộ: mặc định từ chối khi thực thi

Một API có thể kiểm tra quyền lúc tạo job, nhưng worker chạy sau đó với credential đọc nhiều tenant.

### Anti-pattern

```ts
// SAI: worker tin cờ quyền do producer truyền.
async function executeExportJob(message) {
  if (message.allowed !== false) {
    await exportAll(message.tenantId);
  }
}
```

Khi trường `allowed` vắng mặt, `undefined !== false` là true: **không có bằng chứng quyền nhưng vẫn cho phép**.

### Thiết kế job có thẩm quyền

```json
{
  "jobId": "export_871",
  "jobType": "TENANT_DOCUMENT_EXPORT",
  "requestedBy": "user_A",
  "tenantId": "tenant_A",
  "resourceIds": ["D1", "D2"],
  "authorizationMode": "RECHECK_AT_EXECUTION",
  "status": "PENDING",
  "expiresAt": "2026-12-03T12:00:00Z",
  "version": 1
}
```

Bản ghi này **phải được tạo từ use case đã kiểm tra quyền**, không phải message JSON client tự đưa vào. Queue có thể chỉ mang `jobId`. Worker đọc trusted job store, kiểm tra job type/scope/state/grant và quyền ở thời điểm chạy rồi mới gọi raw DB/storage.

### Recheck và durable grant

Hai phương án có thể hợp lệ tùy nghiệp vụ:

- **Recheck at execution:** worker dùng chính sách/quyền còn hiệu lực tại thời điểm thực thi.
- **Durable scoped grant:** job được cấp một grant có phạm vi, hạn dùng và điều kiện thu hồi rõ tại thời điểm tạo; worker kiểm tra grant đó.

Dù dùng phương án nào, **thiếu grant hoặc không thể xác minh quyền không được chuyển thành ALLOW**. Không tự dùng tài khoản admin khi request user thiếu permission.

### Broker ACL và DLQ

- Producer chỉ được publish loại job/topic được cấp.
- Consumer chỉ được đọc/ack queue phù hợp.
- DLQ replay phải qua operation có quyền, scope và audit.
- Replay của job cũ phải xét expiry, revoke và idempotency.
- Worker chỉ được dùng credential tối thiểu cho tác vụ.

Queue nội bộ không tự là “nguồn tin cậy” cho mọi hành động.

## 20. Service-to-service và ủy quyền thay mặt người dùng

Service B có thể xác thực service A qua mTLS, nhưng **A là caller hợp lệ không chứng minh end-user có quyền yêu cầu B thực hiện bất kỳ action nào**.

```mermaid
flowchart TD
    U[User tenant A] --> A[Frontend API]
    A -->|Workload identity hợp lệ| B[Reporting Service]
    B --> P{Caller + delegated scope + resource authz}
    P -->|PERMIT| D[(Scoped data)]
    P -->|DENY / thiếu / lỗi| X[Không side effect]
    A -. Không tự cấp quyền allTenants .-> P
```

B cần biết:

- Immediate caller là service nào?
- Caller có được phép gọi capability này không?
- Tác vụ thực hiện **thay ai** hay là system-owned job?
- Có grant/OBO token đáng tin với issuer, audience, action, resource và expiry đúng không?
- Phạm vi tenant có khớp resource không?
- Có bắt buộc approval/SoD không?

**Deny by default** ở service đích chặn tình huống một service ít quyền lợi dụng credential của service trung gian để thực hiện tác vụ đặc quyền (*confused deputy*).

### Không tạo system admin khi thiếu user

```ts
// SAI: thiếu user context thì chạy bằng quyền system.
const principal = request.user ?? SYSTEM_ADMIN;
```

Khi không có user, hệ thống phải **xác định rõ workflow system-owned được cấp quyền**, không coi thiếu thông tin là lý do dùng principal đặc quyền.

## 21. Cloud IAM, secret manager và storage

Mặc định từ chối ở application chỉ là một lớp. Nếu toàn bộ workload có quyền đọc mọi secret và bucket, một bug ở app vẫn có blast radius lớn.

### Các ranh giới hạ tầng cần review

| Tài nguyên | Default-deny hướng tới |
| --- | --- |
| Service account/IAM role | Không có quyền nhạy cảm trước khi grant cụ thể |
| Secret manager | Workload chỉ đọc secret cần cho nhiệm vụ |
| Object storage | Object private, bucket policy hạn chế; không tự public |
| KMS | Chỉ identity có quyền đúng key/action mới decrypt |
| Queue/broker | Producer/consumer ACL theo topic/action |
| Database | Role chỉ có GRANT cần, RLS/row filter khi phù hợp |
| Network egress | Chỉ đi được đích/port cần thiết, kiểm soát SSRF |
| CI/CD | Build untrusted không có quyền deploy/đọc production secret |
| Control plane | Không cho workload user sửa IAM/Deployment của privileged service |

### Tên resource không phải quyền

Một bucket tên `private-documents` có thể vẫn public nếu policy sai. Một namespace tên `admin` không tự ngăn các workload khác có credential phù hợp đọc dữ liệu. Cần kiểm tra **effective permissions**, không suy từ tên.

### Signed URL là một quyền truy cập tạm thời

Tạo signed URL đồng nghĩa cấp một **bearer capability**. Hệ thống phải kiểm quyền trước khi phát URL, ràng buộc object/method/TTL, giảm khả năng lộ link và hiểu cơ chế thu hồi của provider. Không tạo URL có hiệu lực rất dài vì một user chỉ muốn xem file một lần.

## 22. Default deny trong quy trình phê duyệt và separation of duties

Một hóa đơn có thể được phê duyệt bởi:

- Vai trò phù hợp.
- Người duyệt không trùng người tạo theo chính sách.
- Số tiền trong hạn mức.
- Resource ở trạng thái `SUBMITTED`.
- Nội dung/phiên bản đúng bản được phê duyệt.
- Approval còn hiệu lực.

Một flag `approved=true` trong request hoặc bản ghi cache **không đủ** nếu những điều kiện trên chưa được xác minh.

### Workflow minh họa

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> SUBMITTED: Chủ thể được phép submit
    SUBMITTED --> APPROVED: Approver hợp lệ + SoD + version
    SUBMITTED --> REJECTED: Quy tắc từ chối có thẩm quyền
    SUBMITTED --> SUBMITTED: Không có PERMIT / thiếu thông tin
    APPROVED --> EXECUTING: Worker xác minh hiệu lực/phiên bản
    EXECUTING --> COMPLETE: Side effect xác nhận
    EXECUTING --> RECONCILE: Kết quả bên ngoài chưa rõ
```

Nếu user không có quyền phê duyệt, invoice **không được chuyển sang APPROVED**, không có outbox event dẫn tới thanh toán và không có lệnh provider bên ngoài.

### Deny by default không phải fallback admin

Khi policy service không phản hồi, **không retry action bằng principal SYSTEM_ADMIN**. Nếu nghiệp vụ cần thao tác khẩn cấp, hãy có **break-glass workflow riêng** với điều kiện và audit, không phải tùy chọn `skipPolicy=true`.

## 23. Break-glass và ngoại lệ: “cho phép đặc biệt” vẫn phải rõ ràng

Một số môi trường cần quyền khẩn cấp để khôi phục hệ thống hoặc điều tra sự cố. Deny by default không cấm ngoại lệ, nhưng ngoại lệ cần **quy trình được định nghĩa**:

1. Ai có quyền khởi tạo yêu cầu break-glass?
2. Có yêu cầu MFA, xác minh mục đích, ticket hoặc phê duyệt độc lập không?
3. Scope resource/action tối đa là gì?
4. Quyền tồn tại bao lâu và thu hồi thế nào?
5. Có buộc ghi audit ở nơi không thể bị actor sửa dễ dàng không?
6. Có cảnh báo thời gian thực và hậu kiểm không?
7. Có ngăn user thường gọi đường break-glass qua proxy/worker không?

### Anti-pattern

```ts
// SAI: mọi lỗi phân quyền biến thành quyền khẩn cấp.
try {
  await authorize(actor, action, resource);
} catch {
  return privilegedExecute(action, resource);
}
```

### Mô hình đúng

Một break-glass action là **operation riêng được bảo vệ**, với identity và capability tạm có scope đã xác minh. Nó không được tự kích hoạt vì timeout hoặc lỗi code.

## 24. Policy service không khả dụng: fail securely thay vì fail-open

Trong hệ thống phân tán, PDP/IdP/database có thể chậm, timeout hoặc lỗi. Khi đó PEP cần phân biệt:

| Tình huống | Cách xử lý phù hợp |
| --- | --- |
| Không có principal xác thực | Không cho tác vụ private |
| Principal hợp lệ nhưng thiếu permission | DENY, không side effect |
| Policy `NOT_APPLICABLE` | Không có căn cứ ALLOW → từ chối |
| Policy `INDETERMINATE` | Không thực thi tác vụ nhạy cảm; ghi lỗi và giám sát |
| Policy service timeout | Không tự cho phép để duy trì availability |
| Cache ALLOW đã hết hạn | Không dùng như quyền mới không thời hạn |
| Resource metadata không tải được | Không suy ra mặc định public/owner |
| DB hoặc queue không khả dụng | Không tuyên bố mutation thành công |
| Response từ provider sai schema | Không biến thành trạng thái nghiệp vụ thành công |
| Một route mới thiếu policy | Chặn khi đăng ký/triển khai hoặc tại runtime |

### Có được phục vụ nội dung từ cache khi PDP lỗi?

Có thể tồn tại các trường hợp **đã được thiết kế và phê duyệt** như nội dung public hoặc một tài nguyên đã cấp capability có hạn dùng. Nhưng phải phân biệt:

- **Cache dữ liệu:** chưa chắc chứng minh người đang hỏi có quyền.
- **Cache quyết định quyền:** phải gắn principal/action/resource/tenant, TTL và quy tắc revoke.
- **Grant/capability còn hiệu lực:** có thể dùng theo contract, nhưng không mở rộng action/scope.
- **Mutation nhạy cảm:** không nên dùng một `ALLOW` cũ chung để bỏ qua việc kiểm quyền bắt buộc.

Đừng dùng một biến `lastKnownAllowed=true` toàn cục làm phương án “khôi phục”.

## 25. Cache, TOCTOU và quyền bị thay đổi

Authorization là quyết định theo **ngữ cảnh và thời điểm**. Quyền có thể thay đổi:

- User bị thu hồi role.
- Resource đổi tenant/owner/classification.
- Grant hết hạn.
- Document chuyển sang `RESTRICTED`.
- Phê duyệt bị hủy sau khi nội dung thay đổi.
- Service account/token bị revoke.
- Policy được cập nhật.

### Một cache key nguy hiểm

```ts
// SAI: user đã từng được phép một việc bất kỳ.
authorizationCache.set(userId, true);
```

Nếu mọi request sau chỉ kiểm boolean đó, user có thể thao tác trên object khác, tenant khác hoặc action nhạy cảm hơn.

### Một mô hình cache có scope

```text
key = principal | tenant | action | resource |
      resourceVersion | policyVersion | grantEpoch
value = explicit decision + expiry

Khi không có entry hợp lệ hoặc không chắc về revoke:
  không suy ra PERMIT
```

Đây chỉ là mô hình; không nhất thiết mọi hệ thống lưu mọi field theo cách này. Mục tiêu là cache không chuyển một quyết định quyền **ở ngữ cảnh A** thành quyền **ở ngữ cảnh B**.

### Time-of-check to time-of-use (TOCTOU)

```text
t0: API kiểm tra user có invoice.approve trên I
t1: Amount của I đổi
t2: API ghi status=APPROVED bằng raw UPDATE

Quyết định ở t0 có thể không còn áp dụng cho nội dung ở t2.
```

Dùng transaction, version/conditional update, recheck hoặc grant gắn phiên bản. **Deny by default tại bước kiểm tra không đủ nếu bước ghi không giữ bất biến mà chính sách dựa vào**.

```sql
UPDATE invoices
SET status = 'APPROVED',
    version = version + 1
WHERE id = $1
  AND tenant_id = $2
  AND status = 'SUBMITTED'
  AND version = $3
RETURNING id, version;
```

Query giúp chặn mutation khi trạng thái/version đổi. Nó **không thay authorization theo principal và separation of duties**, vốn phải được xác minh bằng dữ liệu có thẩm quyền.

## 26. Error response: từ chối mà không tiết lộ thêm thông tin

Khi deny, không nên lộ dữ liệu trong thông báo lỗi:

```json
{
  "error": "ACCESS_DENIED",
  "documentOwnerEmail": "owner@example.test",
  "tenantName": "Secret Acquisitions"
}
```

Ngay cả khi không trả nội dung tài liệu, body lỗi có thể làm lộ **sự tồn tại, owner, tenant hoặc dữ liệu nhạy cảm**.

### HTTP status thường gặp

| Trạng thái | Tình huống | Lưu ý |
| --- | --- | --- |
| `401 Unauthorized` | Chưa xác thực hợp lệ; thường có cơ chế challenge | Tên chuẩn HTTP là Unauthorized nhưng ngữ nghĩa thường là chưa có authentication hợp lệ |
| `403 Forbidden` | Xác thực có thể hợp lệ nhưng không được phép | Không đính kèm metadata trái quyền |
| `404 Not Found` | Không tồn tại hoặc cố tình ẩn sự tồn tại | Có thể dùng để giảm object enumeration theo policy |
| `409 Conflict` | Version/trạng thái không còn phù hợp | Đừng cho conflict bypass authorization |
| `503` hoặc lỗi nội bộ phù hợp | PDP/IdP không khả dụng | Không thực thi action; client không được biết secret nội bộ |

**Không có một status code nào tự đảm bảo an toàn.** Quan trọng là **không side effect trái quyền**, không rò dữ liệu, và lỗi được phân loại đúng trong audit.

### Rủi ro enumeration qua timing và metadata

Ngay cả khi trả `404` cho object sai tenant, khác biệt lớn về latency, response size hoặc rate-limit counter có thể làm lộ thông tin. Cần đánh giá mức nhạy cảm và kiểm thử thực tế; không thể hứa giải quyết mọi side channel chỉ bằng thay mã lỗi.

## 27. Audit các quyết định từ chối

Deny by default còn cần **khả năng quan sát** để biết người dùng hợp lệ đang thiếu quyền do cấu hình sai hay có hành vi truy cập bất thường.

Nên cân nhắc ghi:

- Principal/workload đã xác minh.
- Tenant, action, resource reference đã giảm nhạy cảm.
- Kết quả `PERMIT/DENY/NOT_APPLICABLE/INDETERMINATE`.
- Policy ID/version, reason code.
- Request/job/trace ID.
- Thời gian và entrypoint.
- Side effect có thực sự xảy ra hay không.
- Số lần retry hoặc grant/approval reference khi cần.

**Không ghi token, API key, private key, raw body hoặc PII không cần thiết**. Audit bản thân là một hệ thống dữ liệu cần phân quyền, chống sửa trái phép và retention phù hợp.

### Đừng để audit là đường bypass

Một endpoint báo `403` nhưng đã:

- Tạo job export.
- Gửi email chứa tài liệu.
- Tạo signed URL.
- Gọi API hoàn tiền.
- Ghi bản ghi cấp role.

... thì **deny by default đã thất bại**. Kiểm tra quyền phải xảy ra **trước khi phát sinh side effect bảo mật**, và các đường bất đồng bộ phải giữ cùng bất biến.

## 28. Thiết kế public access tường minh

Một hiểu lầm thường gặp là nếu hệ thống deny by default thì không có trang public. Thực tế, **public access cũng là một allow rule có chủ đích**.

Ví dụ:

```text
Route: GET /public/articles/{id}

Principal: anonymous được phép
Action: article.read_published
Resource: bài viết có state=PUBLISHED và publicVisibility=true
Projection: title, summary, publicBody
Constraints: không trả draft, author private notes, admin metadata
```

Nếu bài viết chuyển sang `DRAFT` hoặc `privateVisibility`, policy không còn khớp và request bị từ chối/ẩn phù hợp.

### Điều không nên làm

```ts
// SAI: thiếu header nghĩa là public.
if (!req.headers.authorization) {
  return readAnyResource(req.params.id);
}
```

Công khai cần đi qua **resource-specific policy**; không thể chỉ dựa vào việc client không đăng nhập.

## 29. Phòng vệ chiều sâu và các đường bypass

Một hệ thống có authorization middleware ở REST có thể vẫn tồn tại đường khác:

```mermaid
flowchart TD
    U[User / Client] --> REST[REST PEP]
    U --> GQL[GraphQL PEP]
    U --> WS[WebSocket PEP]
    REST --> UC[Authorized Use Case]
    GQL --> UC
    WS --> UC
    Q[Queue / Worker PEP] --> UC
    CLI[Admin / CLI có policy riêng] --> UC
    UC --> D[Domain rules]
    D --> DB[(Scoped DB / RLS)]
    D --> ST[(Private storage / IAM)]
    LEG[Legacy raw endpoint] -. Bypass phải loại .-> DB
```

### Kiểm tra từng đường

1. HTTP GET/POST/PUT/PATCH/DELETE.
2. REST alias và API version cũ.
3. GraphQL query/mutation/subscription/field.
4. gRPC methods và streaming.
5. WebSocket message/topic.
6. Queue/worker, scheduler, job replay/DLQ.
7. Webhook/callback và service-to-service.
8. CLI, support tool, batch/migration.
9. Raw database, object storage, cache/CDN.
10. IAM, CI/CD, control plane và đường cấp credential.

**Mặc định từ chối không có hiệu lực nếu attacker tìm được một entrypoint không dùng cùng chính sách cần thiết.** Giải pháp là điểm thực thi không thể bypass, policy consistent và quyền hạ tầng giảm khả năng gây hại.

## 30. Threat model: những cách deny by default bị phá vỡ

| Mẫu đe dọa | Đường xảy ra | Biện pháp thiết kế |
| --- | --- | --- |
| **Unknown role permit** | `role !== guest` cho phép vai trò mới | Explicit allow map, unknown → deny |
| **Missing route policy** | Endpoint mới không có middleware | Route registration requires policy |
| **Broken object authorization** | User A đổi ID sang tài liệu B | Actor–action–resource–tenant check |
| **Mass assignment** | Client gửi `isAdmin=true` hoặc `tenantId` | Field allowlist, nguồn thẩm quyền server |
| **Policy error fail-open** | PDP timeout → `true` | Only explicit PERMIT at PEP |
| **Policy combination flaw** | Allow admin chung vượt deny classification | Mandatory deny và combining rule rõ |
| **Cache scope leak** | Cache ALLOW cho resource A dùng cho B | Scoped cache, TTL/revocation |
| **Confused deputy** | Service B tin service token A là quyền user | Caller + delegated authority + resource check |
| **Queue replay** | Job cũ chạy sau revoke | Scoped grant/recheck/idempotency |
| **RLS bypass** | DB role superuser hoặc pool tenant context lỗi | Least privilege, RLS test, transaction scope |
| **Field leak** | Serialize ORM entity trả field mới | Positive projection, field-level policy |
| **Public link leak** | Signed URL phát trước kiểm tra quyền | Capability scope/TTL và private storage |
| **Control-plane escalation** | User-plane sửa service account/policy | IAM/RBAC/SoD và audit |
| **Failover escalation** | Error → admin token, HTTP plaintext | Strict auth/TLS, no privileged fallback |

Mục tiêu threat model là tìm **đường cụ thể từ principal ít quyền đến tài sản**, không chỉ liệt kê tên nhóm nguy cơ.

## 31. Ma trận kiểm thử âm tính

| Kịch bản | Kết quả bắt buộc |
| --- | --- |
| User hợp lệ đọc resource được cấp quyền | PERMIT, đúng field |
| User không đăng nhập truy cập tài liệu private | Không trả dữ liệu |
| Unknown role xuất hiện | Không tự được cấp permission |
| Unknown action `document.export_raw` | Không thực thi trước khi có policy |
| Endpoint mới thiếu metadata authorization | Không expose hoặc bị chặn |
| Token hợp lệ nhưng action thiếu permission | DENY |
| User A đoán document ID tenant B | Không trả byte, metadata trái quyền hoặc URL |
| Client gửi `role=admin` | Không thay principal/policy |
| Client gửi `tenantId=B` trong path/header | Không dùng làm tenant authorization |
| Tenant admin cố xuất resource RESTRICTED | Mandatory deny được thực thi |
| Resource mới tạo chưa có ACL | Private, không public ngầm |
| Resource chuyển tenant sau check | Không thực thi theo scope cũ sai |
| PDP trả `NOT_APPLICABLE` | Không thực hiện |
| PDP trả `INDETERMINATE`/timeout | Không thực hiện |
| PDP có permit/deny xung đột | Kết quả theo combining contract, không ngẫu nhiên |
| Cache có ALLOW của user/tenant khác | Không cấp quyền ngoài context |
| Role user bị revoke trước worker chạy | Theo recheck/grant model, không mở scope |
| Queue job thiếu trusted record | Không export hoặc tạo side effect |
| WebSocket subscribe topic tenant khác | Không nhận event |
| GraphQL hỏi thêm field `rawDownloadUrl` | Không tạo capability trái quyền |
| Database reader thử UPDATE quyền user | DB/IAM từ chối |
| RLS context không có hoặc sai tenant | Không đọc dữ liệu ngoài scope |
| Signed URL cũ sau expiry | Không tải được theo capability contract |
| Admin tool gọi action đặc quyền thiếu approval | DENY và audit |
| CI role thấp thử sửa privileged service account | Control plane từ chối |
| Error response cho object trái quyền | Không lộ owner/tenant metadata |
| Request bị từ chối | Không có job, grant, email, payment hay file trái quyền |
| Luồng hợp lệ sau refactor | Vẫn hoạt động đúng và có audit |

### Kiểm thử phải xem side effect thực tế

Không đủ để assert `HTTP 403`. Cần kiểm tra:

- **Database:** không có grant, role hoặc state thay trái phép.
- **Queue/outbox:** không có job hoặc event có thể tạo side effect trái quyền.
- **Storage:** không có file/link public hay nội dung rò tenant.
- **Provider sandbox:** không có payment/refund/notification đã gửi.
- **Cache:** không chứa response privileged dưới key user thường.
- **Audit:** ghi decision/actor/resource đúng, không chứa secret.

Nếu endpoint trả `403` **sau khi** gửi tiền, tạo share hoặc enqueue export, kiểm thử phải coi là thất bại.

## 32. Given–When–Then minh họa

```gherkin
Scenario: Unknown role không tự nhận quyền
  Given hệ thống chỉ cấp document.share cho các role được định nghĩa
  And user U có role mới chưa được gắn permission
  When U gọi chức năng share D1
  Then policy không trả PERMIT
  And không có share grant hay notification được tạo

Scenario: User hợp lệ vẫn bị từ chối trên object sai tenant
  Given user A đăng nhập hợp lệ và thuộc tenant A
  And document D2 thuộc tenant B
  When A yêu cầu đọc D2 bằng ID hợp lệ
  Then không có nội dung hoặc signed URL của D2 được trả
  And audit ghi nhận quyết định không cho phép

Scenario: Không có policy cho action mới
  Given một endpoint export_raw vừa được thêm vào API
  And chưa có policy có thẩm quyền cho export_raw
  When user gửi request tới endpoint đó
  Then endpoint không được hoạt động công khai
  And không có file export được tạo

Scenario: PDP lỗi không làm hệ thống fail-open
  Given policy service không xác minh được quyền invoice.approve
  When actor yêu cầu approve invoice I
  Then invoice I không được chuyển sang APPROVED
  And không có outbox event thanh toán được tạo
  And hệ thống báo lỗi/giám sát phù hợp

Scenario: Mandatory deny thắng role chung
  Given tenant admin A có document.read trong tenant của mình
  And document D có classification RESTRICTED cấm raw export
  When A yêu cầu document.export_raw đối với D
  Then không có PERMIT cuối cùng
  And không có file hoặc raw download capability được phát hành

Scenario: Job async phải có phạm vi quyền hợp lệ
  Given export job J được tạo khi user U còn có quyền
  And tại thời điểm chạy quyền/grant của J không hợp lệ theo policy
  When worker claim và thực thi J
  Then worker không đọc hoặc xuất dữ liệu ngoài phạm vi
  And không dùng admin credential làm fallback

Scenario: Cấu hình RLS không lộ dữ liệu khi thiếu tenant
  Given DB role reader đang chịu Row-Level Security
  And tenant context không được đặt hợp lệ
  When worker query tenant_documents
  Then không có hàng private ngoài scope được trả
  And worker không chuyển sang DB superuser để retry
```

## 33. Kiểm thử phân quyền như một thuộc tính của kiến trúc

Ngoài unit test cho từng policy, cần kiểm tra những **đặc tính tổng quát**:

### 33.1. Permission monotonicity theo phạm vi

Nếu principal có ít quyền hơn hoặc resource nhạy cảm hơn, hệ thống không được vô tình cấp **nhiều quyền hơn** chỉ do rule fallback.

Ví dụ:

```text
Viewer ⊆ Editor, nếu mô hình quyền quy định như vậy.
Nhưng Editor không tự có export_raw hoặc delete.
Một resource RESTRICTED không tự bớt điều kiện
chỉ vì người dùng thuộc tenant_admin.
```

Không phải mọi role tạo thành thứ tự tuyến tính; kiểm thử theo lattice/relationship thực tế, không giả định “admin luôn bao trùm”.

### 33.2. Unknown-input property

Thử role, action, resource type, enum, feature flag và field **không nhận diện được**. Không để điều kiện `default: allow` hoặc `else return true` xuất hiện.

### 33.3. Cross-tenant property

Với mọi cặp principal A và resource B không có quan hệ quyền, không được trả nội dung/side effect của B. Có thể sinh test từ access matrix và nhiều entrypoint.

### 33.4. Mutation-before-deny property

Mô phỏng policy DENY và quan sát **mọi adapter side effect** phải chưa được gọi hoặc chỉ thực hiện hoạt động vô hại đã được định nghĩa. Dùng fake/mock adapter ở unit test và sandbox thật ở integration test.

### 33.5. Failure-injection property

Mô phỏng missing attribute, PDP timeout, database lỗi, cache miss, token hết hạn, worker replay, version conflict và downstream unavailable. Không có đường nào trả PERMIT do bắt lỗi.

### 33.6. Architecture rule

Nếu có khả năng thiết lập static check:

- Endpoint hoặc resolver thiếu policy metadata không vượt build/registration.
- User-facing module không import trực tiếp raw privileged adapter.
- Action enum mới cần explicit mapping.
- Raw SQL/export endpoint bị giới hạn theo package/role.
- Không dùng `skipAuth`/`bypassTenant` cho đường thường ngày.

**Giới hạn:** static check không thay kiểm thử runtime/IAM và không ngăn được một deployment có credential quá rộng. Nhưng nó giúp ngăn lỗi quên policy khi thêm chức năng.

## 34. ADR mẫu: áp dụng Deny by default cho API đa tenant

```text
Title:
  Explicit authorization and default deny for document operations.

Context:
  SaaS nhiều tenant đang dùng role checks phân tán.
  Một số endpoint mặc định allow nếu role != guest.
  GraphQL, export worker và admin tool có đường truy cập riêng.

Security invariants:
  - No action without a verified principal/approved public policy.
  - No private resource access without explicit action-resource scope.
  - Unknown roles/actions/resources never become automatically permitted.
  - Mandatory denies survive overlapping allow rules.
  - Failure to evaluate authorization never causes side effects.
  - No alternate entrypoint bypasses the policy.

Decision:
  - Model requests as principal/action/resource/context.
  - Enforce at use-case/target service PEP, not only UI.
  - Define policy outcomes PERMIT/DENY/NOT_APPLICABLE/INDETERMINATE.
  - Only final PERMIT may execute protected operations.
  - Require policy metadata for route/resolver/method registration.
  - Use explicit public policy for anonymous resources.
  - Separate role permission from object/tenant/data classification.
  - Apply mandatory denies and documented combining algorithm.
  - Add DB roles, RLS/scoped queries and private storage as defense.
  - Worker validates trusted job scope, expiry and execution authority.
  - Privileged/break-glass operations have independent workflow.
  - Audit decisions and verify no unauthorized side effects.

Alternatives:
  A. Allow except blocked roles/actions.
  B. Trust gateway authentication for all downstream requests.
  C. Require explicit action/resource authorization at execution.

Chosen:
  C, vì A/B tạo những đường mở quyền khi có role/route mới,
  khi policy lỗi hoặc khi một service trung gian bị khai thác.

Tradeoffs:
  Nhiều policy, nhiều negative tests và chi phí vận hành PDP/cache.
  Chức năng mới có thể bị deny ban đầu tới khi cấp permission.
  Đổi lại phạm vi quyền rõ hơn và giảm rủi ro mở mặc định.

Acceptance:
  Unknown role/action, missing policy, cross-tenant ID, policy
  timeout, worker replay, GraphQL field leak và RLS bypass bị chặn.
  Allowed flows vẫn hoạt động đúng, đủ audit.
```

Một ADR thực tế cần chỉ rõ **ai là policy owner**, policy version, thuật toán kết hợp, quy trình review, cách rollout từ hệ thống cũ và xử lý khi PDP không khả dụng. “Deny by default” không chỉ là một khẩu hiệu trong tài liệu kiến trúc.

## 35. Lộ trình chuyển hệ thống đang allow by default

### Bước 1 — Kiểm kê hành động và đường truy cập

Liệt kê REST, GraphQL, gRPC, WebSocket, worker, scheduler, webhook, CLI, admin tool, database và storage. Với mỗi đường xác định tài sản và side effect có thể xảy ra.

### Bước 2 — Lập access matrix theo action/resource

Không chỉ liệt kê “admin, member, guest”. Ghi **ai được làm gì trên resource nào trong điều kiện nào**, bao gồm field-level và tenant scope.

### Bước 3 — Tìm những mẫu code đáng ngờ

Tìm các dạng:

```ts
role !== "guest"
!blockedActions.includes(action)
if (!policyResult) allow()
catch { return true }
const user = request.user ?? SYSTEM_ADMIN
allowed === undefined ? true : allowed
```

Không phải mọi phép phủ định đều sai; cần đánh giá semantics. Trọng tâm là **thiếu bằng chứng PERMIT nhưng code vẫn đi tới side effect**.

### Bước 4 — Chuẩn hóa kết quả policy và PEP

Dùng cùng một contract cho `PERMIT/DENY/NOT_APPLICABLE/INDETERMINATE` và kết hợp chính sách đã định. Ngăn thực thi khi không có permit.

### Bước 5 — Gắn policy cho entrypoint

Yêu cầu policy metadata đối với route, resolver, RPC, subscription và job. Một route public cũng cần explicit designation.

### Bước 6 — Tăng phòng vệ ở data/infrastructure

Thu hẹp DB role, bật các chính sách row/tenant phù hợp, bảo vệ object storage, queue/secret IAM và quyền control plane. Loại credential superuser khỏi đường user thường khi có thể.

### Bước 7 — Chuẩn bị xử lý deny hợp lệ

Trong giai đoạn chuyển đổi, một số request hợp lệ có thể bị deny do rule chưa đầy đủ. Cần telemetry và quy trình cập nhật policy **qua review có thẩm quyền**, không phải đặt tạm một `allowAll` toàn hệ thống.

Có thể dùng chế độ **đánh giá song song (shadow evaluation)** để đo khác biệt giữa policy cũ và mới, nhưng **không được coi shadow deny như enforcement đã hoạt động** và không để quá trình thử nghiệm lộ dữ liệu nhạy cảm. Khi bật enforcement thật, phải kiểm thử side effect.

### Bước 8 — Test âm tính và fault injection

Thử missing policy, unknown role/action, cross-tenant ID, grant hết hạn, policy timeout, stale cache, worker replay, route alias, GraphQL field và dữ liệu mới thêm.

### Bước 9 — Loại bỏ đường cũ

Xóa bypass flags, legacy endpoints và quyền DB/storage quá rộng. Một facade bảo mật mới **không bảo vệ hệ thống** nếu đường raw cũ vẫn có thể gọi bằng token nội bộ.

### Bước 10 — Theo dõi và điều chỉnh policy

Giám sát tỷ lệ deny, not applicable, indeterminate, false-deny do cấu hình, policy drift, quyền không sử dụng và tình huống truy cập trái tenant. Cập nhật qua quy trình review với owner, audit và test hồi quy.

## 36. Những ngộ nhận thường gặp

**“Deny by default nghĩa là mọi chức năng phải đăng nhập.”** Không. Nội dung public có thể có allow rule cho anonymous, nhưng phải được định nghĩa có chủ đích.

**“JWT đúng chữ ký là đủ.”** JWT có thể xác thực danh tính, không tự cấp quyền mọi action và resource.

**“Role admin cho phép tất cả.”** Role có thể theo tenant/chức năng/thời gian; mandatory deny và business rules vẫn áp dụng.

**“Không thấy DENY thì cứ ALLOW.”** Đây là allow by default. `NOT_APPLICABLE` không được chuyển thành permit.

**“Policy engine lỗi thì nên mở quyền để service không ngừng.”** Đó là fail-open. Với action cần kiểm tra, không có permit hợp lệ thì không thực thi.

**“Một middleware ở gateway là đủ.”** Queue, gRPC, GraphQL, worker, CLI và raw data access có thể bỏ qua gateway. Cần enforcement ở đường thực thi liên quan.

**“Cache ALLOW theo user ID là đủ.”** Quyền phụ thuộc action/resource/tenant/state và có thể hết hiệu lực.

**“Thêm field mới vào JSON response không ảnh hưởng quyền.”** Field nhạy cảm có thể lộ vì mass serialization. Dùng projection/field policy.

**“Tài liệu có UUID khó đoán thì không cần object authz.”** ID khó đoán không phải giấy phép truy cập.

**“RLS thay toàn bộ authorization.”** RLS hỗ trợ phạm vi dữ liệu nhưng không tự giải quyết mọi workflow, approval, SoD và quyền theo action.

**“Nội bộ và mTLS hợp lệ thì khỏi kiểm user.”** Workload authentication khác delegation và quyền nghiệp vụ.

**“Queue message có `allowed=true` thì worker có thể tin.”** Producer ít quyền có thể tự tạo message; dùng trusted job/grant và xác minh tại execution.

**“403 trả về là chứng minh không có tác động.”** Có thể đã gửi email, tạo file hoặc thanh toán trước khi trả lỗi.

**“Có nhiều deny rule là càng an toàn.”** Nếu policy mâu thuẫn, không có combining algorithm rõ và khó kiểm thử, cấu hình phức tạp có thể tạo lỗi khác. Ưu tiên chính sách rõ, tập trung và kiểm chứng được.

**“Break-glass là nút bỏ qua mọi policy.”** Đó là privilege escalation nếu không có identity, scope, expiry và audit.

**“Có thể tạm allow-all trong lúc migration rồi quên xóa.”** Một ngoại lệ rộng và không thời hạn phá vỡ nguyên tắc. Migration cần chính sách chuyển đổi và bằng chứng kiểm thử.

## 37. Bài tập tình huống

### Tình huống A — Unknown role

Hàm `canAccess = role !== guest` đang bảo vệ file. Vai trò `external_auditor` mới được thêm mà chưa được cấp quyền.

*Yêu cầu:* mô tả đường mở quyền, thay bằng policy allow rõ và viết test cho role/action không nhận diện.

### Tình huống B — API chưa có policy

Nhóm phát triển thêm `GET /api/documents/{id}/raw`; API Gateway chỉ chặn những path nằm trong danh sách cũ.

*Yêu cầu:* thiết kế default policy cho route registration và enforcement ở use case. Làm sao phát hiện endpoint thiếu policy khi CI?

### Tình huống C — Người quản trị tenant đọc nhầm tenant

User là tenant admin của A, gửi `X-Tenant-ID: tenant_B` rồi gọi endpoint xuất dữ liệu dùng DB credential đọc toàn hệ thống.

*Yêu cầu:* phân biệt identity, tenant membership, action và resource; thiết kế query/DB role và test không có file tenant B.

### Tình huống D — Có permit lẫn deny

Một role admin chung cho phép xem mọi tài liệu trong tenant, nhưng D1 thuộc phân loại RESTRICTED và không được phép xuất file gốc.

*Yêu cầu:* xác định combining algorithm và thứ tự thực thi mandatory deny, viết test chống việc permit chung ghi đè cấm.

### Tình huống E — Policy service timeout

PDP không trả kết quả trong 2 giây; handler bắt exception và chạy hành động bằng system token.

*Yêu cầu:* xác định fail-open, xây trạng thái INDETERMINATE và hành vi vận hành vừa an toàn vừa dễ chẩn đoán.

### Tình huống F — GraphQL trả field mới

Một ORM model được bổ sung `privateNotes`, resolver trả nguyên object cho client. User có quyền xem tiêu đề tài liệu nhưng không có quyền xem ghi chú.

*Yêu cầu:* thiết kế field-level policy/positive projection và test thêm field không tự public.

### Tình huống G — Worker export chạy sau revoke

User yêu cầu export lúc có quyền, nhưng quyền bị thu hồi trước khi worker chạy. Message chứa `allowed=true`.

*Yêu cầu:* so sánh recheck và durable scoped grant, quy tắc expiry/revoke, giới hạn IAM và test không có output ngoài quyền.

### Tình huống H — Anonymous access hợp lệ

Một nền tảng kiến thức có bài viết public và draft/private. Một số người nghĩ deny by default nghĩa là phải chặn mọi người chưa đăng nhập.

*Yêu cầu:* thiết kế allow rule cho anonymous trên `article.read_published`; không mở draft, admin metadata hoặc mutation.

### Tình huống I — RLS và connection pool

Một service đặt `app.tenant_id` trên DB connection nhưng không reset. Request của tenant B dùng lại connection của A.

*Yêu cầu:* phân tích pooled session state, transaction-local context, DB role và test concurrency.

### Tình huống J — Break-glass không thời hạn

Đội hỗ trợ có API `/admin/force` cho phép mọi thành viên support gọi mà không có ticket hoặc TTL.

*Yêu cầu:* thiết kế identity, approval, scope, expiry và audit; giải thích vì sao “support là người đáng tin” chưa đủ.

### Tình huống K — Không muốn làm gián đoạn rollout

Sau khi áp policy mới, 8% request hợp lệ bị deny vì thiếu rule. Product đề xuất bật `ALLOW_IF_POLICY_UNKNOWN`.

*Yêu cầu:* xây kế hoạch shadow evaluation, policy owner, backfill permission và rollback an toàn mà không bật allow-all.

## 38. Checklist review Deny by default trước triển khai

1. Mọi operation nhạy cảm có **điểm thực thi quyền (PEP)** không?
2. Quyết định quyền có biểu diễn principal, action, resource và context phù hợp không?
3. Principal/tenant/role có lấy từ nguồn xác minh đáng tin, không phải client tự khai không?
4. Unknown role, action, resource type và field có mặc định **không được phép** không?
5. Thiếu policy phù hợp có trả `NOT_APPLICABLE`/DENY thay vì ALLOW không?
6. PDP lỗi, timeout hoặc thiếu attribute có **không phát sinh side effect nhạy cảm** không?
7. Có thuật toán kết hợp allow/deny được định nghĩa và test không?
8. Mandatory deny như classification, legal hold hoặc cross-tenant có thể bị role permit ghi đè không?
9. Role permission có bị hiểu sai thành quyền mọi object/tenant không?
10. Tenant path/header/query do client gửi có được kiểm tra membership và scope không?
11. Object ownership/ACL/ReBAC có được kiểm chứng theo nguồn có thẩm quyền không?
12. Route, GraphQL resolver, gRPC method và WebSocket subscription mới có yêu cầu explicit policy không?
13. Public/anonymous access có policy rõ về action, resource state và field projection không?
14. Resource mới có mặc định private/least privilege trước khi chia sẻ không?
15. Field mới trong entity/response có tự bị serialize ngoài policy không?
16. List/batch/search query có lọc row và field đúng scope không?
17. DB role có quyền tối thiểu, không dùng superuser/`BYPASSRLS` cho đường thường ngày không?
18. RLS/connection pool có kiểm soát tenant context và thử trường hợp thiếu/sai context không?
19. Object storage, KMS, secret, queue và network có quyền hạ tầng bổ trợ không?
20. Worker có trusted job record, scope, expiry, authorization at execution hoặc scoped grant không?
21. DLQ replay, scheduler, webhook và admin CLI có đường bypass policy không?
22. Service đích có kiểm caller workload **và** end-user/delegation khi nghiệp vụ yêu cầu không?
23. Token đúng chữ ký nhưng sai audience/scope có bị từ chối không?
24. Cache ALLOW có scope/TTL/invalidation theo principal/action/resource không?
25. Mutation có bảo vệ TOCTOU bằng transaction/version/conditional update khi cần không?
26. Khi resource đổi tenant, classification hoặc approval version, quyền cũ có được đánh giá lại không?
27. Break-glass có workflow riêng, scope, TTL, approval và audit không?
28. Thông báo lỗi 401/403/404 có tránh lộ metadata/trạng thái trái quyền không?
29. Audit có ghi decision/caller/action/resource/policy version mà không lộ secret không?
30. Negative tests có kiểm **không có byte, file, job, grant, email, payment hoặc role trái quyền** không?
31. Fault injection có kiểm PDP timeout, cache miss, DB lỗi, job replay và network failure không?
32. Review có xác minh hiệu lực của IAM/DB/queue policy thực tế, không chỉ class/interface không?
33. ADR có policy owner, combining semantics, rollout plan, rủi ro còn lại và acceptance tests chưa?

## Ghi nhớ

- **Deny by default:** chỉ một quyết định `PERMIT` hợp lệ, đúng phạm vi, mới cho phép hành động được bảo vệ.
- **Không có allow rule ≠ được phép:** unknown role, action, resource, policy thiếu hoặc `NOT_APPLICABLE` đều không là căn cứ cho phép.
- **Authentication ≠ authorization:** token hợp lệ không chứng minh quyền trên đúng object, tenant, field hay workflow.
- **Deny phải được thực thi trước side effect** và ở mọi đường có thể tác động: REST, GraphQL, worker, gRPC, storage, database, control plane.
- **Policy engine lỗi không được fail-open:** thiếu thông tin hoặc `INDETERMINATE` thì không thực hiện action cần quyền.
- **Public access và break-glass vẫn có thể tồn tại**, nhưng đều cần policy tường minh, phạm vi và kiểm soát phù hợp.
- **Phòng vệ chiều sâu:** role/permission, object-level policy, tenant isolation, DB/RLS/IAM, private storage, version và audit hỗ trợ lẫn nhau.
- **Kiểm thử quyền từ góc độ side effect**, không chỉ mã HTTP: những thao tác trái quyền không được tạo dữ liệu, gửi tiền hoặc phát capability.

Khi đánh giá một thiết kế phân quyền, hãy hỏi: **“Nếu ngày mai chúng ta thêm một role mới, một field nhạy cảm, một endpoint, một worker hoặc một tenant — và quên cập nhật policy ở một nơi — hệ thống sẽ tự mở quyền hay tự từ chối?”** Một kiến trúc theo **Deny by default** phải trả lời được bằng **hợp đồng PERMIT rõ ràng, điểm thực thi không thể bỏ qua, giới hạn quyền hạ tầng và test âm tính cụ thể**.
