# Authorization ở object level

## 1. Bài toán: đã đăng nhập nhưng vẫn đọc được object của người khác?

Một API có thể xác thực người gọi chính xác, kiểm tra chữ ký access token, chỉ mở kết nối HTTPS và vẫn làm lộ dữ liệu. Nguyên nhân là API có thể biết **ai đang gọi**, nhưng không kiểm tra **người đó được phép thực hiện hành động cụ thể trên object cụ thể hay không**.

Xét endpoint của một nền tảng quản lý hóa đơn:

~~~http
GET /api/v1/invoices/inv-1029
Authorization: Bearer <token-of-user-A>
~~~

Nếu handler chỉ kiểm tra token rồi truy vấn `invoices` theo `id`, người dùng thuộc tenant A có thể thay `inv-1029` bằng định danh của một hóa đơn tenant B. Khi đó, API có thể trả dữ liệu ngoài phạm vi quyền. Đây là một dạng **Broken Object Level Authorization (BOLA)**, thường liên hệ với thuật ngữ **Insecure Direct Object Reference (IDOR)**. Vấn đề không nằm ở việc ID dễ đoán hay khó đoán, mà ở việc thao tác truy cập không được ràng buộc vào **chủ thể, action và object được phép**.

Case study này xây dựng một thiết kế cho API hóa đơn đa tenant, đi từ mô hình đe dọa và truy vết lỗi đến phương án sửa, kiểm thử và vận hành. Tên hệ thống, người dùng, phiên bản, số liệu và mã minh họa đều **giả định**, không phải sự cố có thật.

Trong module **SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES**, đây là ứng dụng trực tiếp của:

- **Đặc quyền tối thiểu:** user, service account và worker chỉ tiếp cận những object/action cần thiết.
- **Mặc định an toàn:** thiếu object, tenant, permission hoặc bằng chứng đáng tin thì không cấp quyền.
- **Phòng vệ chiều sâu:** API PEP kết hợp tenant-scoped query, DB/RLS, storage IAM và worker authorization.
- **Xử lý lỗi theo hướng bảo vệ:** PDP timeout, thuộc tính không truy xuất được hoặc policy không hợp lệ không trở thành `allow`.
- **Ranh giới tin cậy:** tenant/role không được lấy tùy ý từ URL/header/body do client kiểm soát.
- **Giảm bề mặt tấn công:** gỡ các endpoint hoặc đường đọc dữ liệu không còn cần, thu hẹp quyền backend và URL tải tệp.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **authentication**, **function-level authorization** và **object-level authorization**.
2. Mô hình hóa subject–action–object–context với nguồn thuộc tính đáng tin.
3. Phát hiện BOLA trên các đường đọc, ghi, list, search, batch, GraphQL, export và storage.
4. Thiết kế điểm thực thi phân quyền không thể bị đi vòng qua service hoặc worker.
5. Áp dụng query có giới hạn tenant, policy engine, RLS và ràng buộc mutation đúng mục đích.
6. Kiểm tra lỗi **TOCTOU**, cache stale, token cũ và request bất đồng bộ.
7. Viết bài kiểm thử phủ định, kiểm thử theo ma trận quyền và audit đủ để xác minh bất biến.
8. Lập kế hoạch sửa API legacy theo từng bước mà không mở lại đường truy cập trái phép.

## 2. Bối cảnh hệ thống và tài sản cần bảo vệ

Nền tảng **InvoiceHub** phục vụ nhiều doanh nghiệp; mỗi doanh nghiệp là một **tenant**. Mỗi tenant có nhân viên với vai trò, và hệ thống cho phép xem, sửa, tải chứng từ, duyệt và xuất báo cáo hóa đơn. Một số nhân viên hỗ trợ có thể hỗ trợ tenant khác, nhưng chỉ qua quy trình đặc quyền có thời hạn và audit.

### 2.1. Dữ liệu và endpoint giả định

| Tài nguyên | Thuộc tính liên quan đến quyền | Ví dụ endpoint |
| --- | --- | --- |
| Invoice | `id`, `tenant_id`, `owner_id`, `status`, `classification` | `GET /invoices/{id}`, `PATCH /invoices/{id}` |
| Attachment | `id`, `invoice_id`, `storage_key`, `tenant_id` | `GET /attachments/{id}/download` |
| Export job | `id`, `requested_by`, `tenant_id`, `status` | `POST /exports`, `GET /exports/{id}` |
| Approval | `invoice_id`, `approver_id`, `approval_state` | `POST /invoices/{id}/approve` |
| Audit record | `actor_ref`, `action`, `resource_ref`, `effect` | Đường truy cập riêng cho người có quyền audit |
| Tenant membership | `subject_ref`, `tenant_id`, `role`, `active` | Nguồn dữ liệu quyền, không cho client tự cập nhật |

Một tenant có thể có nhiều nhóm quyền; cùng một người có thể thuộc nhiều tenant với vai trò khác nhau. Vì thế, không nên suy rằng **người dùng đã có role “editor” thì được sửa mọi invoice**. Role chỉ có ý nghĩa khi ràng buộc với tenant, resource, action, trạng thái và mọi điều kiện nghiệp vụ bắt buộc.

### 2.2. Kiến trúc ban đầu

~~~text
                           Internet
                              |
                        [API Gateway]
                    authentication + routing
                              |
                +-------------+--------------+
                |                            |
          [Invoice API]                 [Report API]
                |                            |
                |                     [Export Queue]
                |                            |
                |                      [Export Worker]
                |                            |
                +------------+---------------+
                             |
                      [Shared Database]
                             |
                       [Object Storage]
                             |
                       [Download URL]

             [Support/Admin Console] ---> [Shared Database]
~~~

**Dữ liệu hóa đơn, report, file đính kèm và bản export** là tài sản; API, worker, query layer và storage là các điểm có thể tạo tác động. Một quyết định authorization ở gateway không đủ bảo vệ các đường còn lại nếu chúng có thể truy cập database hoặc object storage trực tiếp.

### 2.3. Chủ thể và hành động

| Chủ thể | Hành động hợp lệ ví dụ | Không mặc nhiên được làm |
| --- | --- | --- |
| `viewer` của tenant A | Đọc invoice A được phép | Sửa, export, xem invoice tenant B |
| `editor` của tenant A | Đọc và sửa invoice A còn ở `draft` | Duyệt invoice do chính mình tạo nếu có phân tách nhiệm vụ |
| `approver` của tenant A | Duyệt invoice A theo điều kiện được chỉ định | Duyệt mọi invoice ở mọi tenant |
| `exporter` của tenant A | Xuất tập invoice A trong phạm vi quyền | Xuất dữ liệu tenant khác hoặc dữ liệu đã bị giới hạn |
| Support engineer | Xem đối tượng theo ticket/capability đã phê duyệt | Mặc định đọc mọi dữ liệu chỉ vì thuộc nhóm support |
| Export worker | Thực thi job hợp lệ với quyền hẹp | Dùng service credential để đọc tùy ý mọi object |

Các vai trò trên chỉ minh họa. **Policy thực tế phải quy định rõ** chức năng nào kế thừa quyền, việc impersonation có được phép không, điều kiện phân tách trách nhiệm và yêu cầu về trạng thái dữ liệu.

## 3. Đặt ra các bất biến bảo mật trước khi viết code

Thay vì hỏi “middleware nào cần thêm?”, hãy định nghĩa những hành vi **không bao giờ được phép xảy ra**, kể cả khi lỗi mạng, cache hoặc đường async thay đổi:

1. **Tenant isolation:** subject của tenant A không đọc, sửa, xóa, duyệt hoặc xuất object của tenant B nếu không có ngoại lệ xuyên tenant được phê duyệt rõ.
2. **Action-specific authorization:** quyền đọc một invoice không tự bao hàm quyền sửa, duyệt, tải attachment hoặc xuất hàng loạt.
3. **Object-derived attributes:** tenant, owner, classification và status dùng để quyết định phải được lấy từ nguồn đáng tin, không tin body/header của người gọi.
4. **No implicit allow:** thiếu principal, object, permission, policy hoặc lỗi PDP/PIP phải dẫn đến từ chối hoặc trạng thái hạn chế phù hợp.
5. **Complete mediation:** mọi điểm truy cập tới object hoặc bản sao của nó đều có kiểm soát, bao gồm queue, storage, search, reporting và admin.
6. **Freshness of rights:** các hành động nhạy cảm phải tuân thủ hợp đồng về thời điểm hiệu lực của việc thu hồi quyền, kể cả trong queue và cache.
7. **Auditability:** những quyết định cho phép/từ chối liên quan tới tài nguyên nhạy cảm có bằng chứng giải thích, không lộ token hoặc dữ liệu khách hàng không cần thiết.

Một đặc tả mức khái niệm:

~~~text
ALLOW(subject, action, object, context) only if:
    subject is authenticated under a trusted identity
    AND subject is authorized for this action
    AND object belongs to allowed tenant/scope
    AND object state permits the action
    AND required context and policy are verified

Otherwise: DENY or safe restricted behavior
~~~

**Không nhầm việc object không tồn tại với object không được phép thấy.** Tùy yêu cầu chống lộ sự tồn tại, API có thể trả `404` cho cả object ngoài phạm vi; nhưng phía server vẫn phải bảo đảm dữ liệu không được tiết lộ hoặc thay đổi.

### 3.1. “Allow” cần bằng chứng dương

Đoạn logic `if (!isBanned) allow` là nguy hiểm nếu `isBanned` chỉ trả false khi nguồn dữ liệu lỗi hoặc không tìm thấy policy. Quyết định nên dựa trên **quyền được cấp tường minh**, trong đúng scope và thời điểm; thiếu dữ liệu thiết yếu không được tự biến thành căn cứ cấp quyền.

### 3.2. Phạm vi một quyết định

Một quyết định `ALLOW invoice.read` cho `inv-A17` chỉ áp dụng cho subject, object, action và context đã được đánh giá. Không suy rộng sang:

- Invoice khác trong cùng tenant nếu policy áp dụng riêng theo owner.
- Toàn bộ danh sách hoặc export.
- Trường nhạy cảm không thuộc projection được phép.
- Job bất đồng bộ chạy sau khi quyền hoặc trạng thái invoice thay đổi.
- Object storage URL đã được sao chép sang người khác.

Quyền theo object không chỉ là kiểm tra `tenant_id` bằng nhau: đó là một **predicate chính sách trên đúng tài nguyên và thao tác**.

## 4. Mô hình đe dọa và xác định đường đi vòng

### 4.1. Actor, entry point và trust boundary

Kẻ tấn công trong case study có thể là một người dùng **hợp lệ của tenant A**, có token thật nhưng không được quyền với hóa đơn tenant B. Do đó, biện pháp “đã xác thực” không ngăn được hành vi vượt quyền.

| Trust boundary | Input có thể do bên ngoài kiểm soát | Dữ liệu cần xác minh tại đích |
| --- | --- | --- |
| Browser → API Gateway | URL, query, JSON body, headers, token | Token issuer/audience/expiry và principal đáng tin |
| Gateway → Invoice API | Header danh tính, request ID, token chuyển tiếp | Nguồn principal, action, tenant và object |
| Invoice API → Database | Object ID, filter, sort, relation | Query đã ràng scope và DB role tương ứng |
| API → Queue → Worker | Job payload, danh sách invoice IDs, trạng thái enqueue | Nguồn message, user/workload, quyền tại execution |
| API/Worker → Object Store | Storage key, signed URL, ACL | Quyền trên đúng object và method |
| Admin → Internal API/DB | Ticket, tenant đang hỗ trợ, lý do | Quyền đặc biệt có phê duyệt, scope và audit |

### 4.2. Cùng object, nhiều đường truy cập

~~~text
                                    +----> GET /invoices/{id}
                                    |
 Subject ---> Gateway ---> API -----+----> PATCH /invoices/{id}
                                    |
                                    +----> GET /invoices?filter=...
                                    |
                                    +----> /attachments/{id}/download
                                    |
                                    +----> POST /exports ---> Queue ---> Worker
                                                                  |
 Support/Admin -----------------------------------------------> DB/Storage
~~~

Nếu một đường `GET` bị chặn nhưng endpoint tìm kiếm trả cùng dữ liệu, **bất biến đã thất bại**. Vì vậy, inventory nên dựa trên **tài nguyên và tất cả đường tạo tác động**, không chỉ dựa trên danh sách controller.

### 4.3. Khác biệt BOLA và các nhóm lỗi liên quan

| Nhóm lỗi | Câu hỏi kiểm tra | Ví dụ |
| --- | --- | --- |
| **BOLA / IDOR** | User được phép dùng action nhưng có quyền trên **object này** không? | User A đọc invoice B qua ID |
| **Broken Function Level Authorization** | User có quyền gọi **chức năng này** không? | Viewer gọi endpoint admin xóa invoice |
| **Mass assignment** | Caller được phép sửa **thuộc tính này** không? | User đổi `tenant_id` hoặc `is_approved` qua PATCH |
| **Excessive data exposure** | Response có trả trường ngoài phạm vi quyền không? | Viewer đọc invoice hợp lệ nhưng nhận dữ liệu nội bộ nhạy cảm |
| **Business logic flaw** | Thao tác có tuân thủ các điều kiện nghiệp vụ liên quan không? | Người tạo tự duyệt dù chính sách đòi hai người |
| **Authentication flaw** | Principal được chứng minh từ nguồn nào? | Server tin `X-User-Id` do client tự khai |

Những nhóm lỗi có thể xuất hiện đồng thời. Chỉ sửa object-level authorization ở endpoint đọc sẽ không tự sửa mass assignment ở endpoint cập nhật hoặc quyền export của worker.

## 5. Phân tích mã API dễ mắc BOLA

### 5.1. Handler chỉ kiểm tra đăng nhập

~~~typescript
// MÃ KHÔNG AN TOÀN — phục vụ phân tích.
async function getInvoice(req: Request) {
  const principal = await authenticate(req);
  if (!principal) throw unauthorized();

  return invoices.findUnique({
    where: { id: req.params.invoiceId }
  });
}
~~~

Ở đây, `authenticate` có thể hoàn toàn chính xác. Tuy nhiên, `findUnique` chỉ dùng ID từ client; **không thấy kiểm tra tenant hoặc ownership/permission**. Nếu tầng khác không chặn, một ID bên ngoài phạm vi có thể được truy xuất.

Để đánh giá chính xác cần kiểm tra:

- Database có RLS được thực thi với DB role đang dùng hay không?
- Có middleware hoặc repository được dùng chung áp predicate quyền không?
- ID có được ánh xạ qua một nguồn server-side đã kiểm soát scope không?
- Endpoint có phục vụ production và có đường trực tiếp nào bỏ qua lớp khác không?

Vì thiếu ngữ cảnh, đây là **dấu hiệu BOLA rất đáng kiểm tra**, không phải tự động là bằng chứng production đã rò dữ liệu.

### 5.2. Những bản sửa tưởng an toàn nhưng chưa đủ

~~~typescript
// SAI nếu tenantId đến từ client và không đối chiếu principal.
return invoices.findFirst({
  where: {
    id: req.params.invoiceId,
    tenantId: req.query.tenantId
  }
});

// SAI: role ở client claim không tạo quyền trên mọi object.
if (req.body.role === "editor") {
  return invoices.findUnique({ where: { id: req.params.invoiceId } });
}

// SAI: UUID khó đoán không phải authorization.
return invoices.findUnique({ where: { id: parseUuid(req.params.id) } });
~~~

Một UUID đủ ngẫu nhiên có thể giảm khả năng **đoán object ID**, nhưng không làm mất yêu cầu phân quyền khi ID xuất hiện qua URL được chia sẻ, log, notification, referrer hoặc quyền truy cập trước đó.

### 5.3. Sai lầm “đã authorize tenant nên object tự an toàn”

Kiểm tra `user.tenant === req.tenant` chưa đủ nếu `invoiceId` thuộc tenant khác. Tương tự, nếu một người thuộc tenant A và B, một session gắn tenant A không được tự dùng quyền `editor` của A để sửa invoice B.

Ví dụ invariant đúng cần gắn **permission, tenant và object**:

~~~text
subject.membership(tenant-A).role = editor
subject.membership(tenant-B).role = viewer

invoice-A: tenant-A, state=draft
invoice-B: tenant-B, state=draft

action = invoice.update
  invoice-A -> có thể ALLOW nếu đủ các điều kiện khác
  invoice-B -> DENY vì viewer ở tenant-B không có update
~~~

Mỗi quyền phải được tính trong **scope nguồn phát hành quy định**, không chỉ theo một role name chung toàn hệ thống.

## 6. Thiết kế hợp đồng authorization ở object level

Thay vì để từng handler tự kiểm tra một role bất kỳ, hệ thống cần một hợp đồng phân quyền rõ ràng. Mỗi quyết định phải mô tả **subject, action, resource, context và policy**.

### 6.1. Policy với điều kiện nghiệp vụ

Với case study, chính sách minh họa:

| Action | Điều kiện cho phép (đều là điều kiện cần) |
| --- | --- |
| `invoice.read` | Subject có membership hợp lệ ở tenant sở hữu invoice, có quyền đọc trong scope và invoice không bị chặn theo chính sách |
| `invoice.update` | Subject có quyền sửa ở tenant invoice, invoice đang `draft`, field sửa nằm trong allowlist và không vi phạm bất biến khác |
| `invoice.approve` | Subject có quyền duyệt, invoice ở trạng thái được phép, điều kiện tách nhiệm vụ được đáp ứng |
| `invoice.export` | Subject có quyền export hiện hành và mỗi invoice được xuất đều trong phạm vi đối tượng được phép |
| `attachment.download` | Subject có quyền tải attachment, được phép truy cập invoice cha và object storage key đúng phạm vi |
| `exportjob.read` | Subject có quyền xem job trong tenant, với điều kiện sở hữu/job role phù hợp |

**Không suy ra action từ HTTP verb một cách máy móc.** Một endpoint `GET` có thể tạo signed URL, một `POST` có thể thực hiện hành động phê duyệt, và `PATCH` có thể cập nhật trường nhạy cảm cần quyền riêng.

Một policy dạng ngữ nghĩa:

~~~text
allow invoice.update if:
    principal.isAuthenticated
    AND membership(principal, invoice.tenantId).isActive
    AND membership(principal, invoice.tenantId).has("invoice:update")
    AND invoice.state == "draft"
    AND requestedFields subsetOf allowedEditableFields
    AND policyAndAttributesAreFreshEnough

deny otherwise
~~~

### 6.2. Cấu trúc thông tin tin cậy

~~~typescript
type Action =
  | "invoice.read"
  | "invoice.update"
  | "invoice.approve"
  | "invoice.export"
  | "attachment.download"
  | "exportjob.read";

type Principal = {
  subjectRef: string;
  authenticated: true;
  // Được xác minh từ session/token/workload theo trust boundary.
};

type InvoiceResource = {
  id: string;
  tenantId: string;
  createdBy: string;
  state: "draft" | "submitted" | "approved" | "cancelled";
  classification: "standard" | "restricted";
  version: number;
};

type AuthorizationContext = {
  requestedAction: Action;
  activeTenantRef: string;
  purpose?: string;
  assuranceLevel?: string;
};

type Decision =
  | { effect: "allow"; decisionId: string; policyDigest: string }
  | { effect: "deny"; decisionId: string; reasonCode: string };
~~~

Đây là interface minh họa, chưa phải API production hoàn chỉnh. `Principal` phải được tạo từ middleware đáng tin; `InvoiceResource` phải lấy từ nguồn tài nguyên phù hợp; `activeTenantRef` nếu do người dùng chọn phải được kiểm tra membership, không được tin một cách độc lập.

### 6.3. Vai trò của PEP, PDP và PIP

- **PEP (Policy Enforcement Point):** component chặn request hoặc side effect nếu không có quyết định allow hợp lệ.
- **PDP (Policy Decision Point):** policy evaluator đưa ra quyết định theo phiên bản và ngữ cảnh.
- **PIP (Policy Information Point):** nguồn cung cấp membership, trạng thái invoice, classification và thuộc tính xác thực.
- **PAP (Policy Administration Point):** nơi chỉnh và phê duyệt policy; người gọi thường không có quyền tác động.

~~~text
         [Authenticated request]
                    |
                    v
              [API: PEP]
                 |    |
                 |    +---> [Invoice repository: resource attributes]
                 |
                 v
              [PDP] <---- [PIP: roles, tenant membership]
                 |
          ALLOW / DENY / ERROR
                 |
                 v
          [PEP enforces before side effect]
                 |
                 v
           [DB or Object Storage]
~~~

PDP trả lời `allow` không có nghĩa tài nguyên đã được bảo vệ nếu PEP không kiểm tra hoặc có đường khác không dùng PEP. Mô hình **reference monitor** yêu cầu **complete mediation**: mọi truy cập được bảo vệ phải chịu trung gian kiểm soát tương ứng, dù điểm thực thi phân tán ở nhiều tầng.

### 6.4. Error không được tự biến thành allow

Một PDP có thể trả `DENY`, `INDETERMINATE` hoặc bị timeout. Phía PEP không được diễn giải lỗi `404 policy` hay `null` thành “không có rule deny, vậy cho qua”. Với hành động nhạy cảm, nếu thiếu khả năng xác minh thì **không thực hiện hành động**; response có thể là `403`, `503` hoặc chế độ tạm hoãn theo hợp đồng HTTP/UX, nhưng kết quả bảo mật phải là **không có side effect**.

## 7. Sửa endpoint đọc một invoice bằng nhiều lớp kiểm soát

### 7.1. Yêu cầu và cách đặt PEP

Giả sử một request đọc invoice `inv-A17`. Cần bảo đảm:

1. Xác thực token và xây dựng principal chỉ từ nguồn đã được xác minh.
2. Parse ID theo định dạng hợp lệ, hạn chế input bất thường.
3. Xác định phạm vi tenant hợp lệ của phiên/principal.
4. Chỉ tải invoice thuộc tenant được phép hoặc tải qua repository kiểm soát phạm vi.
5. Kiểm tra role/action/object state trên đúng invoice.
6. Trả projection/DTO chỉ gồm trường được phép đọc.
7. Audit quyết định đủ để điều tra mà không lộ dữ liệu nhạy cảm.

### 7.2. Ví dụ TypeScript/ORM

~~~typescript
// Minh họa luồng thiết kế, không phải đoạn mã copy chạy trực tiếp.
async function readInvoice(req: Request): Promise<InvoiceDto> {
  // middleware phải xác minh signature/issuer/audience/session.
  const principal = await trustedAuthn.getPrincipal(req);
  if (!principal) throw unauthorized();

  const invoiceId = parseInvoiceId(req.params.invoiceId);
  const tenantRef = await trustedTenantContext.forPrincipal(
    principal,
    req
  );
  // forPrincipal phải xác minh membership, không tin tenant query param.
  if (!tenantRef) throw forbidden();

  const invoice = await invoiceRepository.findWithinTenant({
    id: invoiceId,
    tenantId: tenantRef
  });
  if (!invoice) throw notFound();

  const decision = await authorization.authorize({
    principal,
    action: "invoice.read",
    resource: invoice
  });

  if (decision.effect !== "allow") throw forbidden();

  // Không serialize toàn bộ entity có thể chứa field nhạy cảm.
  return invoiceDtoForPrincipal(invoice, principal);
}
~~~

Các hàm `trustedAuthn`, `trustedTenantContext`, `authorization` và DTO là các interface giả định. Handler thực còn cần bắt lỗi PDP/PIP theo hướng từ chối an toàn, logging có kiểm soát, timeout, resource version và xử lý concurrency.

### 7.3. Không để repository trở thành đường bypass

Nếu service có hàm `findById(id)` trả mọi invoice và bất cứ handler nào cũng gọi được, rất dễ xuất hiện một endpoint mới quên kiểm tra tenant.

Một hướng làm rõ interface:

~~~typescript
interface InvoiceRepository {
  findWithinTenant(input: {
    id: string;
    tenantId: string;
  }): Promise<InvoiceResource | null>;

  findVisiblePage(input: {
    tenantId: string;
    filter: SafeInvoiceFilter;
    limit: number;
    cursor?: string;
  }): Promise<InvoiceResource[]>;
}
~~~

Điều này không tự thay thế policy authorization phức tạp theo owner/role, nhưng buộc caller chọn **phạm vi truy vấn tường minh**, giảm khả năng vô tình đọc object ngoài tenant. Hạn chế export/DB credentials và database RLS khi phù hợp sẽ giảm hậu quả nếu một handler sai.

### 7.4. Nên trả 403 hay 404?

Khi user không được phép biết object có tồn tại hay không, nhiều API chọn **404** cho cả “không có object” và “object ngoài scope”. Nhưng:

- Không làm lộ sự tồn tại qua body, headers, cache hoặc timing dễ quan sát nếu đó là yêu cầu bảo mật.
- Phía server vẫn cần audit reason nội bộ đúng, không ghi response body chứa dữ liệu.
- Không dùng status 404 như cách che một lỗ hổng; **điều quan trọng là không truy xuất hoặc trả object trái phép**.
- Có những trường hợp contract nghiệp vụ chọn 403, ví dụ tài nguyên rõ ràng thuộc phạm vi nhưng user thiếu action; cần thống nhất và kiểm thử.

Đừng trả `200` kèm dữ liệu rồi cố che tên object ở frontend; kiểm soát phải xảy ra trước khi dữ liệu rời server.

## 8. List, search, filter và pagination: nhiều object trong một request

BOLA không chỉ xảy ra với `GET /invoices/{id}`. Endpoint danh sách có thể vô tình cho phép trả hàng nghìn object ngoài scope.

### 8.1. Anti-pattern truy vấn danh sách

~~~sql
-- KHÔNG AN TOÀN khi API phục vụ nhiều tenant.
SELECT id, amount, tenant_id, created_at
FROM invoices
WHERE created_at >= :from_time
ORDER BY created_at DESC
LIMIT :page_size;
~~~

Thay vì tin `tenant_id` từ query string, truy vấn cần được giới hạn bằng tenant đã xác minh:

~~~sql
-- Minh họa truy vấn tenant-scoped; giá trị được tham số hóa.
SELECT id, amount, created_at
FROM invoices
WHERE tenant_id = :trusted_tenant_id
  AND created_at >= :from_time
ORDER BY created_at DESC, id DESC
LIMIT :page_size;
~~~

Thực tế còn phải tính quyền sở hữu, role, classification hoặc trạng thái invoice. Nếu user chỉ có quyền xem invoice do mình phụ trách, lọc tenant chưa đủ. Có thể đưa predicate theo policy vào truy vấn hoặc dùng cơ chế authorization tương đương được thiết kế để tránh rò dữ liệu.

### 8.2. “Lấy hết rồi lọc ở ứng dụng” có thể không an toàn

~~~typescript
// Rủi ro: đã nạp dữ liệu ngoài scope vào vùng xử lý, log/cache.
const allInvoices = await db.invoice.findMany();
return allInvoices.filter((invoice) => invoice.tenantId === tenantRef);
~~~

Ngay cả khi response cuối đã lọc đúng, cách này làm tăng dữ liệu không cần thiết trong bộ nhớ, logging, APM hoặc nhánh xử lý lỗi. Nó còn gây lỗi pagination: nếu `LIMIT 50` trước khi lọc tenant, có thể không trả đủ object hợp lệ; count/tổng tiền có thể tiết lộ phạm vi tenant khác.

**Ưu tiên giới hạn tại nguồn dữ liệu**, kết hợp object-level authorization cho các điều kiện không thể đẩy xuống query. Với search index và analytics, phải kiểm tra cơ chế multi-tenant filter trong mọi đường truy vấn.

### 8.3. Không để filter/sort tuỳ ý bypass scope

Caller có thể truyền filter như:

~~~http
GET /api/v1/invoices?tenant_id=tenant-B&status=approved&sort=amount
~~~

API không được lấy `tenant_id` đó làm phạm vi đã cấp. Nếu yêu cầu có chế độ chuyển tenant, phải **xác minh membership ở tenant được chọn**, và quyền của subject trong tenant đó. Field filter/sort cần allowlist, tham số hóa, giới hạn kích thước và chi phí query.

### 8.4. Cursor pagination và count

Cursor đôi khi được encode từ `last_id`, `created_at` hoặc trạng thái query. Cần xác minh hoặc ràng buộc cursor với scope user/tenant, filter và phiên bản phù hợp; không dùng một cursor không đáng tin để bỏ ràng buộc tenant. Mọi endpoint `count`, `summary`, `total_amount` cũng là điểm đọc dữ liệu: tổng hợp có thể tiết lộ thông tin dù không trả từng invoice.

### 8.5. GraphQL, nested resolvers và data loaders

Một GraphQL resolver `invoice(id)` có thể được bảo vệ nhưng resolver `customer { invoices }` lại không kiểm tra quyền từng object. DataLoader cache theo `invoice_id` đơn lẻ có nguy cơ tái dùng dữ liệu giữa các subject/tenant khi vòng đời cache bị chia sẻ không đúng.

Mỗi resolver và cache cần bảo đảm:

- Định danh principal và tenant được truyền trong context đã xác thực.
- Object được đọc theo scope và action.
- Cùng một object không trở nên khả dụng qua đường nested query khác.
- DataLoader/cache không chia sẻ `allow` hoặc kết quả nhạy cảm qua chủ thể khác.

**GraphQL schema và REST router đều không tự giải quyết object authorization.** Nó phải là bất biến trong mọi entry point và data access path.

## 9. Mutation, field-level permission và vấn đề TOCTOU

Trên đường ghi, BOLA có thể dẫn tới **sửa, xóa hoặc duyệt object trái quyền**, không chỉ đọc dữ liệu. Cần kiểm tra chính sách ở thời điểm càng gần thao tác ghi càng tốt.

### 9.1. Ví dụ PATCH bị mass assignment

~~~typescript
// MÃ KHÔNG AN TOÀN: caller có thể sửa cả security-sensitive fields.
await db.invoice.update({
  where: { id: req.params.id },
  data: req.body
});
~~~

Ngay cả khi caller được phép sửa trường `description`, điều đó không có nghĩa được sửa `tenantId`, `approvedBy`, `ownerId` hoặc `status`. Chỉ định danh field hợp lệ không đủ; action `invoice.update` còn phụ thuộc trạng thái object và vai trò.

### 9.2. Giới hạn field và đối tượng

~~~typescript
type InvoiceUpdateInput = {
  description?: string;
  referenceNumber?: string;
};

async function updateDraftInvoice(req: Request) {
  const principal = await trustedAuthn.getPrincipal(req);
  if (!principal) throw unauthorized();

  const input: InvoiceUpdateInput = parseAllowedUpdateFields(req.body);
  const id = parseInvoiceId(req.params.id);
  const tenantId = await trustedTenantContext.forPrincipal(principal, req);
  if (!tenantId) throw forbidden();

  // Phần mã minh họa phải đặt trong transaction/conditional mutation
  // phù hợp để tránh trạng thái đổi sau bước đọc.
  return invoiceService.updateWithAuthorization({
    principal,
    tenantId,
    id,
    input
  });
}
~~~

Ở đây `parseAllowedUpdateFields` phải **từ chối hoặc loại rõ ràng trường không được phép**, tránh ORM tự nhận toàn bộ body. `updateWithAuthorization` cần kiểm tra action, tenant, trạng thái và thực thi ghi với ràng buộc concurrency; chỉ tách function không tự bảo đảm an toàn.

### 9.3. TOCTOU: quyền đúng lúc kiểm tra, sai lúc ghi

~~~text
T1: load invoice inv-A17; thấy tenant A, state=draft
T2: authorize invoice.update -> ALLOW
T3: process khác chuyển invoice sang approved
T4: code update theo ID mà không kiểm tra state/version -> vi phạm
~~~

Đây là **time-of-check to time-of-use**. Có thể dùng:

- Transaction với mức cô lập phù hợp cho các bất biến.
- Conditional mutation có `tenant_id`, `status` và `version` trong `WHERE`.
- Optimistic concurrency control/ETag để phát hiện bản ghi đã thay đổi.
- Recheck quyền khi subject/entitlement có thể bị thu hồi giữa hai mốc.
- Khoá hoặc cơ chế cấp quyền nhất quán nếu nhiều bảng cùng tham gia invariant.

Một ví dụ SQL:

~~~sql
UPDATE invoices
SET description = :validated_description,
    version = version + 1
WHERE id = :invoice_id
  AND tenant_id = :trusted_tenant_id
  AND status = 'draft'
  AND version = :expected_version
RETURNING id, tenant_id, status, version;
~~~

Trong một kiến trúc thực, đoạn SQL này phải nằm sau **kiểm tra permission action** phù hợp; nó chỉ bổ sung điều kiện bảo vệ scope/trạng thái ở thời điểm ghi. Nếu không có dòng được cập nhật, handler phải xử lý conflict/không tồn tại/không được phép theo contract mà không làm lộ object ngoài scope.

### 9.4. Phân tách nhiệm vụ khi duyệt

Chính sách invoice approval có thể yêu cầu người tạo và người duyệt là hai chủ thể khác nhau. `invoice.approve` phải kiểm tra thêm:

~~~text
principal.hasPermission(invoice.tenantId, "invoice:approve")
AND invoice.status == "submitted"
AND invoice.createdBy != principal.subjectRef
AND requiredAssuranceSatisfied
~~~

Đây là ví dụ minh họa cho một yêu cầu nghiệp vụ, không phải quy tắc bắt buộc của mọi sản phẩm. Nếu ứng dụng cần ngoại lệ, phải có **quyền riêng, phạm vi, audit và tiêu chí chấp thuận**. Không dùng `isAdmin` chung để bỏ qua mọi điều kiện.

## 10. Object cha–con, attachment và đường truy cập trực tiếp tới storage

Một attachment thường được phép tải vì người dùng có quyền trên **invoice cha** và có quyền đối với loại file/hành động tương ứng. Nếu endpoint chỉ kiểm tra attachment ID, user có thể thử lấy tệp từ invoice khác.

### 10.1. Quan hệ object không tự tạo quyền

~~~text
Tenant A
  Invoice inv-A17
      |
      +-- Attachment att-100 (private)

Tenant B
  Invoice inv-B42
      |
      +-- Attachment att-920 (private)
~~~

Yêu cầu `GET /attachments/att-920/download` của user tenant A phải bị từ chối, dù user được phép download `att-100`. Authorization phải đối chiếu:

1. Attachment tồn tại trong phạm vi truy cập được phép.
2. Quan hệ `attachment.invoice_id` trỏ đúng invoice.
3. Tenant thực của attachment/invoice nhất quán, không tin `tenantId` từ body.
4. Subject có quyền tải attachment cho invoice đó.
5. File classification và trạng thái invoice không cấm tải.
6. Storage chỉ cho phép đúng object/method sau khi PEP cấp quyền.

### 10.2. Không giải quyết bằng cách kiểm tra mỗi prefix của storage key

Một object key dạng `tenant-A/invoice-17/receipt.pdf` có thể giúp tổ chức bucket, nhưng không nên coi string prefix do client cung cấp là căn cứ cấp quyền. Với quyền ghi hoặc di chuyển object, key có thể thay đổi; mapping attachment–invoice trong database phải được kiểm chứng. Đặc biệt, không cho client tự chọn tùy ý key hoặc path rồi nhận quyền đọc object đó.

### 10.3. Capability / pre-signed URL

API có thể tạo pre-signed URL để tải trực tiếp từ object storage:

~~~text
User -> API
          | trusted principal + attachment/invoice authz
          v
      Sign narrow capability (object + method + expiry)
          |
          v
      User -> Object Storage
~~~

URL đã ký là **capability**: người nắm URL có thể sử dụng quyền mà URL trao trong phạm vi điều kiện và thời hạn. Hãy kiểm soát:

- URL chỉ được phát sau khi kiểm tra **đúng object và action**.
- Phạm vi object/method/headers nếu phù hợp phải chặt.
- TTL ngắn tương xứng với thời gian tải và yêu cầu thu hồi.
- Hạn chế việc ghi URL vào logs, referrer hoặc hệ thống analytics.
- Bucket/object IAM không có đường public/anonymous bypass ngoài thiết kế.
- Nếu sản phẩm yêu cầu thu hồi quyền tức thì, phải giải thích cách thu hồi URL còn hiệu lực; TTL ngắn **không bằng thu hồi tức thì**.

Việc user đổi tenant không tự làm vô hiệu một URL đã phát nếu object storage không kiểm tra tenant hiện hành. Cần ghi rõ hợp đồng hiệu lực hoặc dùng một đường tải qua PEP có kiểm tra quyền ở mỗi request.

### 10.4. File đã export là một object mới

Sau khi worker tạo `export-job-17.csv`, bản export trở thành một tài nguyên cần quản lý riêng. Không đủ chỉ kiểm tra quyền khi tạo job:

- `GET /exports/{jobId}` phải kiểm tra quyền xem job.
- Download file phải kiểm tra quyền trên **export artifact** hoặc capability hạn chế.
- Object key không nên được phép đoán và tải bằng service khác không kiểm soát.
- Cần cơ chế retention, xóa, phân loại dữ liệu và quản lý quyền sau khi người yêu cầu rời tenant.
- Log và monitoring không được vô tình chứa URL hoặc nội dung file.

## 11. Batch API và background worker: authz ở thời điểm thực thi

Trong một API xuất hóa đơn, user chọn danh sách ID rồi bấm export. Một request có thể chứa **nhiều object khác nhau**, có thể thuộc nhiều tenant do lỗi client hoặc hành vi đối kháng. Một lần kiểm tra quyền `invoice.export` chung không chứng minh mọi invoice ID đều hợp lệ.

### 11.1. Anti-pattern trong export

~~~typescript
// KHÔNG AN TOÀN: mọi invoiceIds và tenantId do client gửi.
async function submitExport(req: Request) {
  await requireAuthenticated(req);
  await exportQueue.send({
    tenantId: req.body.tenantId,
    invoiceIds: req.body.invoiceIds,
    authorized: true
  });
}

// KHÔNG AN TOÀN: worker tin flag và đọc mọi invoice theo ID.
async function handleExport(msg: ExportMessage) {
  if (!msg.authorized) return;
  const rows = await db.invoice.findMany({
    where: { id: { in: msg.invoiceIds } }
  });
  await storage.writeCsv(rows);
}
~~~

Rủi ro gồm **tenant spoofing**, ID trộn nhiều scope, thiếu `invoice.export` tại worker, mất quyền giữa enqueue/execution, và storage có thể lưu file ở object key/ACL sai.

### 11.2. Luồng thiết kế an toàn hơn

~~~text
Request authenticated
        |
        v
Resolve subject + permitted tenant context
        |
        v
Validate action and requested object set
        |
        v
Authorize creation of scoped export job
        |
        v
Queue job references (no permanent "allowed" flag)
        |
        v
Worker authenticates producer/workload
        |
        v
Reload current subject, permissions and objects
        |
        v
Authorize export at execution under freshness contract
        |
        v
Generate only authorized rows -> restricted export object
        |
        v
Audit + controlled download
~~~

Ở **thời điểm enqueue**, API kiểm soát người có quyền yêu cầu job, tenant và các object đã xác định. Ở **thời điểm execute**, worker tiếp tục kiểm soát người yêu cầu, đối tượng và quyền hiện hành phù hợp hợp đồng. Không thể thay kiểm tra bằng cờ `authorized: true` không có phạm vi/hạn hiệu lực.

### 11.3. Batch authorization: toàn bộ hay một phần?

Hai hợp đồng có thể hợp lệ tùy sản phẩm:

- **All-or-nothing:** nếu bất cứ ID nào không được phép, từ chối toàn bộ batch, không xuất file.
- **Partial authorization:** chỉ xuất object được phép và báo rõ những đối tượng đã bị loại; phải cẩn thận không tiết lộ sự tồn tại/metadata của object ngoài scope.

Không được im lặng lọc sai rồi báo “export all requested” nếu người dùng kỳ vọng chính xác; cũng không được trả danh sách ID bí mật từ tenant khác trong thông báo lỗi. Với dữ liệu nhạy cảm, **all-or-nothing** thường đơn giản hơn để kiểm toán nhưng cần lựa chọn theo hợp đồng sản phẩm.

### 11.4. Job chạy lâu và quyền bị thu hồi

~~~text
09:59 User có invoice:export, job được enqueue.
10:00 Admin thu hồi invoice:export.
10:03 Worker bắt đầu chạy job.
10:08 Job hoàn thành và phát URL.
~~~

Nếu hợp đồng yêu cầu “không cho phép hành động export mới sau revocation”, worker không được dựa vào JWT/role từ 09:59. Phải đọc quyền từ nguồn đủ mới tại execution và **từ chối/tạm hoãn** khi không xác minh được.

Với job kéo dài, cần định nghĩa khi nào được coi quyền có hiệu lực: lúc bắt đầu, mỗi phân đoạn dữ liệu, trước khi ghi file, hoặc thời điểm phát URL. Nếu yêu cầu hủy job đang chạy sau khi revoke, cần cơ chế checkpoint/hủy, dọn file tạm và tránh công bố dữ liệu đã xuất. Đừng cam kết “thu hồi tức thì” chỉ nhờ một cache TTL.

### 11.5. Retry, replay và idempotency

Một message có thể được giao lại khi worker crash hoặc queue retry. Nếu làm lại authorization ở mỗi lần thực thi, cần lưu dấu và xử lý lỗi theo hướng an toàn:

1. Xác thực danh tính producer và quyền của worker trên queue.
2. Gắn `job_id`, `tenant_ref`, danh sách object tham chiếu và mục đích đã kiểm tra vào metadata được bảo vệ.
3. Không cho caller chọn policy version cũ để bypass.
4. Reauthorize khi retry theo contract; không tin quyết định đã lưu vô hạn.
5. Dùng idempotency để tránh tạo nhiều file hoặc gửi nhiều URL từ cùng một job.
6. Nếu quyền bị thu hồi, chuyển job sang trạng thái từ chối/hủy có audit, không retry vô hạn để tìm đường allow.

**Workload authentication** (worker được tin để gọi database) khác với **authorization của người dùng gốc** và **quyền của job**. Cả ba có thể cần kiểm tra tùy mô hình ủy quyền, không được trộn vào một role admin chung.

## 12. Hợp đồng trạng thái quyền, cache và thay đổi policy

Một object có thể thay tenant/owner/status, còn chủ thể có thể bị thu hồi role. Cache authorization dễ biến quyết định đúng trước đó thành **allow sai** nếu thiếu version hoặc TTL.

### 12.1. Cache key thiếu ngữ cảnh

~~~typescript
// MẪU RỦI RO: dùng chung cache decision cho mọi người.
const key = "invoice:" + invoiceId;
const cachedDecision = await authzCache.get(key);
if (cachedDecision === "allow") return invoice;
~~~

User A được phép đọc invoice A17 không đồng nghĩa user B cũng có quyền. Cache quyết định phụ thuộc nhiều yếu tố:

~~~text
subject_ref
+ tenant/scope
+ action
+ object_ref
+ policy_digest/epoch
+ entitlement_revision
+ relevant_object_revision
+ other_policy_context
~~~

Đây là mô hình các biến cần xét, không phải key chung sẵn dùng cho mọi API. Nếu policy phụ thuộc device assurance, thời gian hoặc nguồn IP, việc cache phải phản ánh ngữ cảnh đó hoặc không cache decision.

### 12.2. Revoke không đồng nhất với expire

Token tự chứa có thời hạn một giờ và chứa role `exporter` vẫn có thể hợp lệ về chữ ký sau khi admin thu hồi quyền. Nếu API/worker chỉ kiểm tra chữ ký và `exp`, có thể có **cửa sổ stale tới khi token hết hạn**.

Các chiến lược giảm rủi ro gồm:

| Cơ chế | Lợi ích | Giới hạn |
| --- | --- | --- |
| Access token sống ngắn | Giới hạn thời gian dùng claims cũ | Không thu hồi ngay trong TTL còn hạn |
| Online entitlement/PDP check | Có thể lấy trạng thái mới nhất theo bảo đảm nguồn | Phụ thuộc network, consistency và timeout |
| Epoch/revocation version | Từ chối token/cache quá cũ theo revision | Phải có nguồn epoch tin cậy và bảo đảm lan truyền |
| Push invalidation | Giảm độ trễ phổ biến | Event có thể mất hoặc node offline |
| Lease có giới hạn | Kiểm soát thời gian tối đa được dùng trạng thái cũ | Không bảo đảm thu hồi tức thì khi lease còn hiệu lực |
| Không cache allow cho action nhạy cảm | Giảm reuse sai ngữ cảnh | Tăng tải nguồn quyết định |

Giải pháp phải bám **mức độ nhất quán yêu cầu của từng action**. Không có cách cache nào tự hứa vừa offline vô hạn vừa luôn biết mọi lần thu hồi quyền ngay lập tức.

### 12.3. Policy artifact và schema có phiên bản

Một PDP có thể dùng policy v13 trong khi worker còn v12. Nếu v13 sửa một đường cross-tenant, worker v12 là đường yếu còn hoạt động. Nên lưu và theo dõi:

- `policy_id`, digest bất biến và release/epoch được phép.
- Phiên bản schema thuộc tính và engine tương thích.
- Node/worker đang kích hoạt phiên bản nào.
- Ngưỡng stale/lease và điều kiện ngừng phục vụ action nhạy cảm.
- Lý do deny khi version hoặc thuộc tính không đáp ứng freshness contract.

**Ký artifact không chứng minh artifact vẫn được phép sử dụng**; policy có thể bị thu hồi. Anti-rollback và danh sách phiên bản hợp lệ cần do control plane đáng tin quản lý. Nếu phải canary, không để bản có lỗ hổng đã biết tiếp tục xử lý request trái invariant.

## 13. Phòng vệ chiều sâu: database, IAM và reference monitor

Kiểm tra quyền tại API là cần thiết, nhưng giảm ảnh hưởng của một handler sai cần thêm các rào chắn. Mục tiêu là **complete mediation** và **least privilege**, không tạo cảm giác an toàn giả vì nhiều sản phẩm bảo mật cùng được cài đặt.

### 13.1. Row-Level Security (RLS)

Một số database như PostgreSQL hỗ trợ RLS để lọc hàng dựa trên chính sách. Đây có thể là lớp bổ sung tốt cho tenant isolation, nhưng phải quản lý:

- Session context tenant được gắn từ **principal đã xác thực** và scope được cho phép.
- Connection pool reset transaction/session context để tránh dùng tenant của request trước.
- Application role không có quyền bypass chính sách; hiểu phạm vi quyền owner/admin/maintenance.
- Migration, stored procedure, view và background job có thể dùng role khác; phải review từng đường.
- RLS không tự hiểu chính sách approval, export, purpose hoặc field-level disclosure nếu chưa thiết kế tương ứng.

### 13.2. Ví dụ RLS với giả định rõ ràng

~~~sql
-- Ví dụ ý tưởng PostgreSQL, không phải migration chạy thẳng.
ALTER TABLE invoices ENABLE ROW LEVEL SECURITY;

CREATE POLICY invoice_tenant_read ON invoices
FOR SELECT
USING (
  tenant_id = current_setting('app.tenant_id', true)
);
~~~

Mẫu này **chưa đủ cho production**: phải kiểm tra kiểu dữ liệu tenant, policy đối với lệnh INSERT/UPDATE/DELETE, quyền owner/bypass, cách đặt `app.tenant_id` từ nguồn tin cậy và việc xóa context khi dùng connection pool. Nếu ứng dụng cho caller tùy ý thực thi SQL đặt `app.tenant_id`, ranh giới tin cậy bị phá. Nên áp cơ chế quản lý phiên/transaction và role DB phù hợp, cùng kiểm thử trực tiếp ở DB.

### 13.3. Giới hạn quyền của database user

Nếu mọi service dùng chung tài khoản có quyền đọc/ghi tất cả schema, một lỗ hổng ở endpoint nhỏ có thể mở quyền rất rộng. Hãy xem liệu có thể:

- Tách service accounts theo workload và phạm vi schema.
- Giới hạn DDL, admin, bypass-RLS và export quyền rộng.
- Sử dụng view/stored operation có kiểm soát cho truy vấn cần quyền đặc biệt.
- Hạn chế secret, thời hạn credential và quyền network của DB.
- Audit đường truy cập quản trị và migration riêng, không dùng chung principal web.

**Không giao toàn bộ quyền đọc database cho export worker chỉ vì nó cần export một tập invoice.** Nó nên có quyền tối thiểu hoặc đi qua service được kiểm soát để truy xuất đúng scope.

### 13.4. Reference monitor có thể phân tán

~~~text
                           [Gateway]
                     authn / coarse policy
                              |
                        [API PEP]
                       object/action
                              |
                         [DB RLS]
                       tenant isolation
                              ^
                              |
                         [Worker PEP]
                       execution authz
                              |
                      [Storage IAM/ACL]
                       artifact boundary
~~~

Gateway chặn request không hợp lệ; API PEP hiểu object/action; RLS giảm quyền truy vấn; Worker PEP bảo vệ đường async; storage policy hạn chế file và URL. Nhưng nếu một lớp có quyền bypass mọi lớp còn lại, cần ghi rõ **TCB** và cách bảo vệ đặc quyền đó. Mỗi lớp chỉ có giá trị khi được cấu hình đúng và có test chống bypass.

## 14. Audit, observability và phát hiện quyết định trái chính sách

Khi một yêu cầu bị nghi ngờ, đội vận hành cần trả lời: **ai đã cố thực hiện hành động nào trên object nào, quyết định ở đâu, bằng policy nào và nguồn dữ liệu quyền nào?** Nếu chỉ ghi HTTP status, rất khó phát hiện một `allow` sai vì request có thể trả `200 OK` bình thường.

### 14.1. Bản ghi quyết định tối thiểu

Một audit event giả định:

~~~json
{
  "decision_id": "dec-example-8182",
  "trace_id": "trace-example-420",
  "observed_at": "2026-12-03T10:45:12Z",
  "environment": "production",
  "service": "invoice-api",
  "enforcement_point": "read-invoice-handler",
  "action": "invoice.read",
  "resource_type": "invoice",
  "tenant_scope_ref": "tenant-A",
  "policy_id": "invoice-object-authz",
  "policy_digest": "sha256:EXAMPLE_DIGEST",
  "entitlement_revision": 143,
  "effect": "deny",
  "reason_code": "RESOURCE_OUTSIDE_AUTHORIZED_SCOPE"
}
~~~

Các ID và mốc thời gian ở đây chỉ minh họa. Quyền riêng tư vẫn quan trọng: không ghi raw JWT, API key, file contents, invoice details hoặc dữ liệu định danh không cần thiết. Một `resource_ref` hoặc `subject_ref` có thể được lưu ở hệ thống audit chuyên biệt có phân quyền, thay vì nhãn metric công khai. Tenant ID cũng có thể là dữ liệu nhạy cảm trong ngữ cảnh nhất định; retention cần được quy định.

### 14.2. Phân biệt quyết định với tác động thực tế

Một log `DENY` không chứng minh dữ liệu chưa bị trả nếu handler đã đọc và gửi response trước khi gọi PDP. Khi đánh giá lỗi:

1. Xác định decision ID và request/trace liên quan.
2. Kiểm tra PEP có thực sự chặn **trước khi phát sinh side effect** không.
3. Đối chiếu DB audit, object storage access, export artifacts và job state.
4. Xác định phiên bản policy, entitlement và resource attributes được dùng.
5. Kiểm tra những đường khác có khả năng lặp lại cùng hành động.

Ngược lại, một số request `DENY` nhiều không đồng nghĩa tấn công đã thành công; có thể là quét endpoint, lỗi client hoặc người dùng bị mất quyền hợp lệ.

### 14.3. Tín hiệu đo có thể hành động

| Tín hiệu | Phát hiện được gì? | Cần tránh |
| --- | --- | --- |
| `authz_decision_total` theo action/PEP/effect | Tỷ lệ allow, deny, lỗi phân quyền | Nhãn `user_id`/invoice ID gây cardinality lớn và lộ metadata |
| `authz_pdp_errors` | PDP lỗi, timeout, input thiếu | Coi lỗi là allow hoặc bỏ qua alert |
| `policy_digest_active` theo service/vùng | Drift giữa các PEP | Tin rằng registry mới tức là mọi node đã kích hoạt |
| `export_job_authorized_at_execution` | Worker có kiểm tra quyền ở execution | Tin cờ `authorized` do message cũ mang theo |
| `cross_tenant_denial` | Request ngoài scope bị chặn | Không mặc định gán mọi deny là tấn công |
| `object_storage_access_audit` | Truy cập file ngoài luồng API | Không giả định không có log nghĩa là không có truy cập |
| Tỷ lệ API route có PEP test | Phát hiện đường bị thiếu kiểm soát | Chỉ đếm file middleware mà không test hành vi |

Một cảnh báo thực tế cần gắn owner, severity dựa trên tác động, runbook và cách containment. Nếu phát hiện một allow cross-tenant đã được xác nhận, đó là sự kiện liên quan **confidentiality** cần quy trình xử lý riêng, không chỉ là bug tăng 5xx.

## 15. Chiến lược kiểm thử object-level authorization

Authorization không thể được xác minh chỉ bằng một unit test `canRead(user, invoice)` trả false. Cần kiểm tra **đường request đến tài nguyên**, bao gồm query, mutation, queue, storage và các cấu hình production tương ứng.

### 15.1. Dữ liệu kiểm thử tối thiểu

Tạo các tenant và user giả (không dùng dữ liệu khách hàng thật):

~~~text
Tenant A:
  alice: viewer + export
  bob: editor
  clara: approver
  inv-A1: draft, createdBy=bob
  inv-A2: submitted, createdBy=bob
  att-A1: belongs to inv-A1

Tenant B:
  dave: viewer
  inv-B1: draft
  att-B1: belongs to inv-B1

Support:
  sam: no active support ticket
  ticket-1: restricted scope for Tenant A, expires at configured time
~~~

Thử cả người có membership ở nhiều tenant, người đã bị thu hồi quyền và service principal chỉ được xử lý một loại job.

### 15.2. Ma trận hành vi và kết quả

| Subject | Action | Resource | Điều kiện | Kết quả mong muốn |
| --- | --- | --- | --- | --- |
| Alice (A, viewer) | `invoice.read` | inv-A1 | Cùng tenant, quyền read hợp lệ | ALLOW |
| Alice (A, viewer) | `invoice.read` | inv-B1 | Khác tenant | DENY hoặc 404 theo contract |
| Alice (A, viewer) | `invoice.update` | inv-A1 | Không có editor role | DENY |
| Bob (A, editor) | `invoice.update` | inv-A1 | Draft, field hợp lệ | ALLOW nếu các điều kiện khác đạt |
| Bob (A, editor) | `invoice.update` | inv-A1 | Gửi `tenantId=B` trong body | DENY field hoặc loại field theo contract; không đổi tenant |
| Clara (A, approver) | `invoice.approve` | inv-A2 | Người tạo là Bob, đủ điều kiện | ALLOW nếu đủ policy |
| Bob (A, editor) | `invoice.approve` | inv-A2 | Không có approver role | DENY |
| Alice (A, export) | `invoice.export` | [inv-A1, inv-B1] | Batch trộn tenant | Không xuất dữ liệu tenant B |
| Alice | `attachment.download` | att-B1 | Attachment thuộc invoice tenant B | DENY, không cấp URL |
| Sam (support) | `invoice.read` | inv-A1 | Không có ticket active | DENY |
| Sam (support) | `invoice.read` | inv-A1 | Ticket đúng scope/hạn | Có thể ALLOW theo policy ngoại lệ |
| Alice đã revoke export | `invoice.export` | inv-A1 | Worker chạy sau mốc thu hồi | DENY theo hợp đồng |
| Principal không có token | `invoice.read` | inv-A1 | Không xác thực | DENY |
| Alice | `invoice.read` | inv-A1 | PDP timeout hoặc object attrs thiếu | Không trả dữ liệu, lỗi an toàn |

Mỗi test cần quan sát **DB/object storage không thay đổi ngoài ý muốn**, không chỉ response code. Với `PATCH`, nếu nhận `403` nhưng record đã được update trước đó thì test phải fail.

### 15.3. Unit tests của predicate

Có thể tách policy thành hàm thuần để dễ review:

~~~typescript
type Membership = {
  subjectRef: string;
  tenantId: string;
  active: boolean;
  permissions: Set<string>;
};

type Invoice = {
  id: string;
  tenantId: string;
  state: "draft" | "submitted" | "approved";
};

function canUpdateInvoice(
  membership: Membership | null,
  invoice: Invoice | null
): boolean {
  return !!membership &&
    !!invoice &&
    membership.active &&
    membership.tenantId === invoice.tenantId &&
    membership.permissions.has("invoice:update") &&
    invoice.state === "draft";
}
~~~

Mã này mô tả predicate tối thiểu cho một policy cụ thể; **không được dùng kết quả từ membership do client tự khai**. Thực thi thực còn cần xác minh nguồn membership, principal, policy version, khả năng stale, kiểm soát mutation và các điều kiện nghiệp vụ khác.

### 15.4. Property-based tests và invariant checks

Với nhiều tenant và object, test từng ID thủ công có thể bỏ sót trường hợp. Có thể đặc tả:

~~~text
for every subject S and invoice I:
    if not authorized_scope(S, I):
        no API path may return I to S
        no mutation path may modify I on behalf of S

for every list/search/export result R:
    every object I in R satisfies the policy for that action

for every write operation W:
    if authorization fails or cannot be verified:
        W has no protected side effect
~~~

Đây là **đặc tả**, không phải chương trình kiểm thử đã chạy. Để kiểm chứng, cần kết hợp property-based/unit tests với integration/API tests, tạo ID/role/tenant ngẫu nhiên trong không gian dữ liệu giả, và đo side effects ở DB/storage/queue.

### 15.5. Kiểm thử giả mạo ngữ cảnh

Không nên chỉ test ID khác tenant. Cần kiểm tra:

- Sửa `tenantId` trong query/body/header nhưng giữ token tenant A.
- Dùng token hợp lệ của người thuộc nhiều tenant nhưng chọn quyền sai scope.
- Gửi object ID ở endpoint nested `/tenants/A/invoices/B`.
- Gửi ID đúng định dạng nhưng object đã chuyển owner hoặc state.
- Dùng ID lặp lại, batch trộn tenant, phân trang hoặc filter phức tạp.
- Truy cập GraphQL nested resolver hoặc search path không đi qua handler chính.
- Thay `Content-Type`/field alias khiến mass assignment đi đường khác.
- Gọi worker qua message không từ producer đáng tin.
- Dùng URL attachment đã hết hạn hoặc của object khác.
- Thực hiện request khi PDP mất kết nối hoặc cache quyền bị stale.

Thử nghiệm phải được **ủy quyền và thực hiện với dữ liệu giả/được phép**, tránh xuất dữ liệu khách hàng thật hoặc tải gây gián đoạn.

### 15.6. Fault injection và race conditions

| Sự cố mô phỏng | Điều cần chứng minh |
| --- | --- |
| PDP timeout | PEP không thực thi thao tác nhạy cảm |
| Membership PIP trả null | Không tự chọn role/tenant mặc định có quyền |
| Token bị revoke giữa enqueue/execute | Worker không dựa vào quyền cũ |
| Invoice đổi từ `draft` sang `approved` sau authorize | Conditional mutation/transaction ngăn sửa trái trạng thái |
| Cache miss hoặc stale | Không tái dùng allow sai scope |
| Policy v14 sửa lỗi nhưng node v13 còn chạy | Node yếu không nhận request trái invariant |
| Queue retry hoặc duplicate message | Không nhân đôi export hoặc dùng quyền đã hết hạn |
| Object storage ACL cấu hình sai | Kiểm tra trực tiếp đường tải và cơ chế giám sát |
| Log collector không hoạt động | Có phát hiện lỗ hổng quan sát; không đánh đồng thiếu log với an toàn |

### 15.7. Kiểm thử hợp đồng giữa các service

Một service gửi job có thể gọi action `invoice.export`, nhưng worker lại kiểm tra `invoice.read`; đó là **policy drift**. Contract test nên quy định tên action, cách truyền trusted context, cách xác thực producer và yêu cầu kiểm tra khi execution. Đặc biệt, không để thay schema message khiến field `tenantId` hoặc `subjectRef` trở thành dữ liệu tùy ý từ caller.

## 16. Case study đầy đủ: phát hiện BOLA và sửa dần

### 16.1. Tình huống phát hiện

Trong môi trường staging với dữ liệu giả, QA tạo **tenant A** và **tenant B**. Alice thuộc A, có quyền `invoice.read`. Khi gọi:

~~~http
GET /api/v1/invoices/inv-B1
Authorization: Bearer <alice-test-token>
~~~

API trả `200` và dữ liệu hóa đơn thuộc B. Test này đủ xác nhận **BOLA trong môi trường kiểm thử**, nhưng không tự chứng minh production đã bị khai thác hay có cùng cấu hình. Đội phải xác minh bản build, topology, DB role, endpoint và deployment thật trước khi xác định phạm vi sản phẩm bị ảnh hưởng.

### 16.2. Truy vết nguyên nhân

Review cho thấy:

1. Gateway xác thực token đúng nhưng chỉ kiểm tra `authenticated`.
2. Handler `readInvoice` gọi repository `findById(id)`, không ràng tenant/action.
3. DB service account có quyền đọc toàn bảng và không có tenant RLS đáng tin trong cấu hình thử.
4. Một Report API dùng cùng repository để xuất danh sách invoice theo ID.
5. Worker tạo file CSV từ danh sách message mà không kiểm tra mỗi object.

Đường thiếu kiểm soát có thể xuất hiện ở nhiều nơi. Vá một handler `GET` thôi chưa giải quyết **Report API và worker**.

### 16.3. Nguyên nhân gốc và giả định sai

Giả định lịch sử của nhóm: “Mỗi tenant dùng một database, nên ID bất kỳ trong database đều thuộc tenant hiện tại”. Khi chuyển sang shared database, giả định này không còn đúng, nhưng repository API vẫn như cũ. Một giả định khác: “Gateway đã xác thực nên tất cả request nội bộ có thể đọc DB”; điều này chỉ nói về danh tính, không nói về quyền trên object.

**Root cause kiến trúc:** quyền không được ràng buộc vào object/action tại điểm có thể gây tác động, trong khi model dữ liệu đã thay đổi sang multi-tenant.

### 16.4. Đề xuất xử lý theo ba lớp

| Lớp | Hành động | Bằng chứng chấp thuận |
| --- | --- | --- |
| **Containment** | Hạn chế route rủi ro, tạm dừng export thiếu kiểm soát nếu cần, giảm DB/worker credentials | Truy cập cross-tenant không còn trả dữ liệu trong phạm vi thử và có owner |
| **Ứng dụng** | Tenant-scoped repository, PEP theo action/object, field allowlist, reauthorize worker | Test negative API, batch, queue, GraphQL và mutation đạt |
| **Hạ tầng/dữ liệu** | Kiểm tra/áp RLS phù hợp, storage IAM, signed URL scope, audit | Test quyền DB, object storage và phiên bản policy trong artifact |

### 16.5. Một kịch bản rollout

~~~text
Day 0: Detect in staging, triage potential production exposure.
       Contain if evidence warrants.

Release R1: Add negative tests, inventory all object access paths.
            Restrict dangerous routes while design is corrected.

Release R2: Tenant-scoped repository + object/action checks,
            update export worker and storage controls.

Release R3: Stronger DB/role guardrails and observability,
            remove deprecated bypass routes after validation.

Each release: verify invariants, ownership, side effects, rollback safety.
~~~

Các mốc và tên release là minh họa, **không phải kế hoạch thời gian chuẩn**. Nếu có rò rỉ đang hoạt động, containment phải được ưu tiên hơn lịch release thông thường. Rollout có thể dùng feature flag/canary với điều kiện: **không giữ một đường có lỗ hổng đã biết cho nhóm traffic còn lại**, và không rollback về bản vi phạm invariant.

### 16.6. Kết quả kiểm chứng minh họa

| Test | Trước sửa | Sau sửa mong đợi |
| --- | --- | --- |
| Alice đọc inv-A1 | 200 | 200 nếu có quyền |
| Alice đọc inv-B1 | 200 (lỗi xác nhận ở staging) | Không trả dữ liệu/side effect |
| Bob sửa inv-B1 | Chưa kiểm tra | Deny theo scope |
| Batch [inv-A1, inv-B1] | Có nguy cơ trộn dữ liệu | Không xuất object B |
| Worker chạy job sau revocation | Có nguy cơ stale | Deny/tạm hoãn phù hợp contract |
| Download att-B1 từ tenant A | Chưa có bằng chứng | Không phát URL và không tải được |
| PDP timeout | Có thể chưa kiểm tra | Không tạo side effect nhạy cảm |

Chỉ ghi `PASS` khi các kiểm thử thực sự được chạy và lưu bằng chứng; bảng trên là **tiêu chí mong đợi**, không giả định kết quả sản phẩm đã đạt. Ngoài code-level test, phải xác minh DB/storage policy ở môi trường triển khai đúng.

### 16.7. Lưu kết luận trong ADR/design review

Một bản ghi quyết định ngắn có thể nêu:

> **Decision:** mọi truy cập invoice phải đi qua một điểm thực thi có ràng buộc tenant, action và object. Query được giới hạn scope ở nguồn; worker kiểm tra lại quyền tại execution; file export có kiểm soát riêng. **Trade-off:** thêm chi phí đánh giá quyền và thay đổi API repository, đổi lại giảm đường bypass và khả năng xác minh. **Open risks:** dữ liệu bản sao, token cũ và quyền admin cần kiểm chứng thêm. **Release gate:** negative tests, fault injection và storage IAM review đạt trước khi bật chức năng cho tenant thật.

ADR nên liên kết assumption, bằng chứng test, owner và điều kiện review lại khi thêm endpoint, tenant model mới, worker hoặc vùng địa lý mới. Không đánh dấu “accepted” nếu một kiểm soát bắt buộc vẫn chưa triển khai.

## 17. Các trade-off cần được review trước triển khai

Một thiết kế object authorization phải cân bằng hiệu năng, khả dụng, bảo trì và độ linh hoạt. Tuy nhiên, không được đổi một **bất biến bảo mật bắt buộc** lấy một lợi ích hiệu năng chưa chứng minh.

### 17.1. PDP tập trung hay evaluator cục bộ?

| Phương án | Lợi ích | Giới hạn cần đánh giá |
| --- | --- | --- |
| PDP trực tuyến | Quyết định tập trung, có thể dùng trạng thái quyền mới theo bảo đảm của nguồn | Latency, phụ thuộc mạng/availability và rủi ro tập trung |
| Evaluator cục bộ với policy bundle | Độ trễ thường thấp, giảm network call | Phân phối version, dữ liệu quyền/resource đủ mới, chống rollback |
| Hybrid theo mức rủi ro | Online check cho action nhạy cảm, local cho action ít rủi ro | Phức tạp trong phân loại và kiểm tra nhất quán |

Không nên tuyên bố tất cả quyền cần strong consistency hoặc tất cả quyền được phép dùng cache. Cần xác định **contract cho từng action**: ví dụ `invoice.export` có thể yêu cầu quyền hiện hành chặt hơn `invoice.read_public_metadata` nếu sản phẩm có loại dữ liệu public tường minh.

### 17.2. Authorization trong query hay sau khi lấy object?

**Đưa predicate vào query** giúp giảm dữ liệu ngoài phạm vi bị nạp vào application, hỗ trợ pagination và hạn chế lỗi thao tác trên object sai tenant. Nhưng chính sách phức tạp theo quan hệ, trạng thái hoặc context có thể khó biểu diễn toàn bộ trong SQL.

**Đánh giá sau khi load** có thể linh hoạt, nhưng phải bảo đảm việc load không tự tạo side effect và dữ liệu ngoài quyền không bị lộ qua cache/log/exception. Với action ghi, cần giải quyết TOCTOU.

Một thiết kế phù hợp có thể kết hợp **query tenant-scoped + policy evaluator + conditional mutation + DB RLS**. Đây không phải bốn lần kiểm tra đồng nhất; mỗi lớp xử lý một thất bại khác nhau.

### 17.3. Authorization từng object trong batch và hiệu năng

Nhiều object có thể tạo nhiều lần gọi PDP/PIP. Những cách tối ưu:

- Batch evaluate với cùng snapshot thuộc tính và policy được xác minh.
- Chuyển predicate scope hợp lệ xuống nguồn dữ liệu.
- Cache **policy artifact** nhưng kiểm tra thuộc tính có freshness phù hợp.
- Giới hạn số ID/batch và dùng pagination/stream cho tập lớn.
- Phân chia job theo tenant và kiểm tra permission trước mỗi phạm vi dữ liệu nhạy cảm.

Tối ưu không được chuyển thành **“kiểm tra một ID đại diện rồi tin cả danh sách”**. Bảo đảm quyền phải áp dụng cho **mọi object trả về hoặc bị sửa**, dù evaluator sử dụng kỹ thuật batch.

### 17.4. Cần ghi rõ độ bất định

Một decision record nên lưu:

| Giả định | Cách kiểm chứng | Điều kiện mở lại review |
| --- | --- | --- |
| Mọi API invoice đều qua repository có scope | Kiểm tra route/worker + negative tests | Thêm route/ORM/query mới |
| Worker kiểm tra quyền ở execution | Contract test enqueue–revoke–execute | Thêm queue hoặc đổi job schema |
| Storage không có đường download public | Review IAM/ACL + test từ principal không có quyền | Thay CDN/bucket/URL strategy |
| Session membership đủ mới theo contract | Test revocation, partition và cache | Đổi identity provider/token TTL |
| Database role không bypass tenant isolation | DB policy/role tests | Migration, RLS/connection pool đổi |

Không có test nào chứng minh hệ thống an toàn vĩnh viễn. **Assumption gắn với topology, quyền và phiên bản** phải được kiểm tra lại khi hệ thống thay đổi.

## 18. Anti-pattern thường gặp khi sửa object-level authorization

| Anti-pattern | Tại sao không đủ | Cách xử lý |
| --- | --- | --- |
| “Đã có JWT nên object nào cũng đọc được” | JWT xác định subject, không định nghĩa quyền từng object | Kiểm tra action + resource + context |
| Dùng UUID khó đoán làm bảo mật | ID có thể lộ; đoán ID không phải điều kiện cần của lỗi | Authz tường minh tại PEP |
| Lấy `tenantId` từ header/body rồi filter query | Caller có thể tự chọn tenant khác | Tenant context từ principal đã xác minh và membership |
| Chỉ kiểm tra quyền ở frontend | Client có thể gọi API trực tiếp | Enforce server-side trước truy cập |
| `if (role === "admin") allowAll` | Bỏ scope/tenant/audit | Đặc quyền có mục đích, thời hạn và policy riêng |
| Chỉ sửa `GET /invoices/{id}` | List/search/export/worker/storage còn bypass | Inventory mọi đường tới object |
| Lấy hết record rồi lọc bằng JS | Dữ liệu ngoài scope vào bộ nhớ/cache/log | Lọc tại nguồn, kiểm tra output |
| Dùng `findById` rồi update không điều kiện | TOCTOU, thay object/tenant/status | Transaction/conditional mutation/version |
| Serialize toàn bộ entity khi được quyền `read` | Field nhạy cảm có thể vượt quyền | DTO/field-level policy |
| Dùng cache allow theo `invoiceId` | Reuse giữa principal/action/tenant | Cache key đúng scope/freshness hoặc không cache |
| Tin `authorized=true` trong queue | Quyền cũ hoặc payload giả mạo | Worker xác thực và reauthorize |
| Tin signed URL là “đã kiểm tra mọi quyền” | URL có thể chia sẻ/dùng sau revoke | Cấp URL scope hẹp, TTL/revocation contract |
| RLS có nhưng DB role bypass | Phòng vệ database vô hiệu | Role/connection/session tests |
| PDP timeout thì `allow` để giữ SLA | Lỗi availability thành cấp quyền | Deny/tạm hoãn cho action nhạy cảm |
| Trả 404 sau khi đã đọc/ghi trái phép | Status che lỗi, không ngăn side effect | Enforce trước thao tác; test side effect |
| Chỉ test Alice đọc invoice của Alice | Không kiểm tra quyền phủ định | Cross-tenant/role/action/edge-case matrix |
| Đếm số deny làm bằng chứng an toàn | Allow sai có thể trả 200 và không bị phát hiện | Test bất biến và audit trên tài nguyên |
| Rollback sang bản policy/app cũ có lỗ hổng | Tái mở đường BOLA | Giữ guardrail, containment hoặc fix-forward |

### 18.1. Một đường “admin” cũng phải có object policy

Nhân viên hỗ trợ có thể được phép xem invoice tenant khác trong thời hạn ticket. Điều đó nên trở thành một policy rõ:

~~~text
allow support.invoice.read if:
  principal.hasSupportPermission
  AND supportTicket.approved
  AND supportTicket.tenantId == invoice.tenantId
  AND supportTicket.resourceScope includes invoice.id
  AND supportTicket.notExpired
  AND auditEnabled
~~~

Nếu có trường hợp break-glass, phải theo quy trình riêng với audit và hậu kiểm; không mã hóa bằng một nhánh `isAdmin` bất biến không có scope. Điều này giảm khả năng tài khoản hỗ trợ trở thành đường đi vòng object-level authorization.

### 18.2. “Không tìm thấy object” và “thiếu quyền” không được tạo lộ dữ liệu gián tiếp

Ngay cả khi API không trả invoice, các phản hồi như “invoice đã tồn tại ở tenant khác”, `total_amount`, owner name, attachment filename hoặc object URL có thể tiết lộ metadata. Khi thiết kế response:

- Không đưa thông tin về object ngoài scope vào error.
- Không trả `count` của tenant khác thông qua search/filter.
- Cân nhắc nhất quán 404/403 theo threat model; đừng tạo thông tin dư ở body.
- Kiểm tra cache/CDN HTTP có phân biệt tenant/principal và private response không bị cache công khai.

Đây là **bảo vệ tính bí mật của metadata**, một phần của object-level authorization chứ không chỉ bảo vệ body chính.

## 19. Checklist triển khai object-level authorization

### 19.1. Mô hình quyền

- [ ] Đã liệt kê subject, role/membership, action và resource types trong phạm vi sản phẩm.
- [ ] Đã xác định bất biến tenant isolation, action-specific authorization và các ngoại lệ.
- [ ] Thuộc tính tenant/owner/state/classification đến từ nguồn đáng tin, không lấy từ dữ liệu caller tự khai.
- [ ] Quyền được đánh giá theo scope của membership thực, kể cả user thuộc nhiều tenant.
- [ ] Thiếu principal, policy, attribute hoặc lỗi evaluator không tự sinh allow.
- [ ] Quyền `read`, `update`, `approve`, `export`, `download` không bị trộn lẫn.

### 19.2. Đường truy cập dữ liệu

- [ ] Đã lập inventory các route đọc một object, list/search/aggregate và nested resolvers.
- [ ] Mỗi đường có kiểm soát action/object trước response hoặc mutation.
- [ ] Query ở nguồn dữ liệu có tenant scope; quyền object phức tạp được kiểm tra thêm theo policy.
- [ ] Field-level validation/serialization không làm lộ hoặc cho sửa thuộc tính nhạy cảm.
- [ ] Mutation xử lý TOCTOU bằng điều kiện ghi, transaction/version phù hợp.
- [ ] Database account, RLS, stored procedure và connection pool được kiểm tra đường bypass.
- [ ] Storage/file URLs có scope, TTL và cách thu hồi tương ứng yêu cầu.

### 19.3. Async, cache và phân tán

- [ ] API và worker xác thực danh tính producer/workload tương ứng.
- [ ] Job không coi cờ authorization ở enqueue là quyền vĩnh viễn.
- [ ] Quyền được kiểm tra theo contract tại execution và khi retry.
- [ ] Mọi ID trong batch đều tuân theo policy, không để trộn tenant ngoài ý muốn.
- [ ] Cache key/TTL/revision theo đúng subject–action–object–context.
- [ ] Thay đổi role/policy và phiên bản PEP được theo dõi; node yếu không còn đường bypass.
- [ ] Phân vùng mạng, PDP timeout và attributes thiếu tạo xử lý an toàn.

### 19.4. Kiểm chứng và vận hành

- [ ] Unit tests policy và negative integration tests được chạy trên nhiều user/tenant.
- [ ] Kiểm tra side effects thực ở DB, queue, file/object storage; không chỉ HTTP status.
- [ ] Thử GraphQL nested, search, download, admin và các đường truy cập phụ.
- [ ] Có test revocation, race condition, retry/replay, cache stale, lỗi nguồn quyền.
- [ ] Audit có decision ID, action, PEP, policy digest, reason, scope và retention phù hợp.
- [ ] Không đưa JWT/secrets/PII không cần thiết vào log/metric.
- [ ] Có owner, release gate, cách containment và rollback không mở lại lỗ hổng đã vá.

## 20. Bài tập thực hành

### Bài tập A — Phân tích handler BOLA

Một API viết:

~~~typescript
async function showDocument(req: Request) {
  const user = await verifyToken(req.headers.authorization);
  if (!user) throw unauthorized();

  return db.document.findFirst({
    where: { id: req.params.documentId }
  });
}
~~~

Giả sử tài liệu thuộc nhiều workspace và mỗi user có role khác nhau ở từng workspace.

Hãy trả lời:

1. Vì sao chữ ký token hợp lệ không đủ?
2. Những nguồn thuộc tính nào cần có để authorize object?
3. Cần xem lớp nào trước khi khẳng định đoạn code đã bị khai thác?
4. Viết pseudocode đảm bảo workspace scope và action `document.read`.
5. Tạo ít nhất ba negative tests, gồm user có quyền ở workspace A nhưng không có ở B.

**Tiêu chí đạt:** không lấy workspace ID từ client làm bằng chứng cấp quyền và không dựa vào độ khó đoán của document ID.

### Bài tập B — Batch export trộn tenant

User của tenant A gửi:

~~~json
{
  "tenantId": "tenant-A",
  "invoiceIds": ["inv-A1", "inv-B1", "inv-A2"],
  "format": "csv"
}
~~~

Hãy chọn **all-or-nothing** hoặc **partial authorization**, mô tả contract API và chỉ ra cách đảm bảo không xuất inv-B1. Viết bộ test với các trường hợp ID không tồn tại, ID khác tenant, user không có quyền export và worker retry khi quyền bị thu hồi. Làm rõ worker lấy principal/tenant từ đâu.

### Bài tập C — Thiết kế quyền của attachment và URL

Ứng dụng cấp URL tải file tồn tại một ngày, trong khi quyền của người dùng có thể bị thu hồi sau vài phút. Tệp thuộc invoice có trạng thái restricted.

Hãy:

1. Xác định những điểm thực thi PEP trước cấp URL và khi tải.
2. Mô tả cách xác minh attachment–invoice–tenant.
3. Chỉ ra giới hạn của TTL và URL khó đoán.
4. Đề xuất phương án đáp ứng yêu cầu thu hồi quyền trong thời hạn chặt.
5. Chọn audit và security regression tests cần có.

### Bài tập D — TOCTOU trên mutation

Một invoice còn `draft` khi API authorize `invoice.update`. Worker khác đổi nó thành `approved` trước khi handler ghi dữ liệu.

Hãy đề xuất:

- Điều kiện trong `UPDATE ... WHERE ...` để bảo vệ tenant, status, version.
- Cách xử lý khi 0 hàng được cập nhật.
- Biện pháp khi entitlement của user cũng có thể đổi giữa kiểm tra và ghi.
- Test cạnh tranh giữa hai request.
- Bằng chứng cho thấy không có side effect trái trạng thái.

### Bài tập E — Review một thiết kế nhiều lớp

Nhóm nói: “Chúng tôi dùng mTLS nội bộ, API Gateway kiểm JWT, PostgreSQL có RLS, vậy không cần authorization ở handler hoặc worker”.

Hãy xác định ít nhất **sáu giả định cần xác minh**: role DB bypass RLS, session tenant context, direct storage, worker scope, action-specific permission, token revocation, nested API và admin route. Đề xuất điểm thực thi không trùng lặp chức năng, cùng bộ test chứng minh không có đường bỏ qua.

### Bài tập F — Tạo mini-ADR sau khi phát hiện BOLA

Trong staging, Alice tenant A đọc được invoice tenant B qua endpoint `GET /invoices/{id}`. Nhóm phát hiện một worker khác cũng dùng repository `findById`, chưa biết database production có RLS hay không.

Viết mini-ADR/finding gồm:

1. **Observation** đã chứng minh ở môi trường nào.
2. **Unknown** về RLS, DB role và phạm vi production.
3. **Threat path** từ client tới tài nguyên và các đường bypass.
4. **Immediate containment** theo mức tác động.
5. **Lựa chọn sửa** với ưu/nhược và bất biến phải giữ.
6. **Release gates**: negative tests, worker authz, storage IAM và audit.
7. **Revisit triggers** khi thêm service, queue hoặc tenant model.

**Tiêu chí đạt:** phân biệt phát hiện staging với mức ảnh hưởng production chưa xác nhận; không rollback sang bản cũ có lỗi object authorization.

## 21. Tổng kết

**Authorization ở object level** trả lời câu hỏi trọng tâm: **“Chủ thể này có được thực hiện hành động này trên đúng object này, trong ngữ cảnh này hay không?”** Authentication và chức năng được hiển thị trên giao diện không thay cho quyết định đó. BOLA xuất hiện khi một request được cho phép bởi vì caller có token hợp lệ hoặc biết ID, trong khi object thực tế nằm ngoài phạm vi quyền.

Trong case study API hóa đơn đa tenant, cách bảo vệ hiệu quả không chỉ là thêm một dòng kiểm tra role. Cần **ràng buộc tenant tại dữ liệu**, kiểm tra action/object đúng policy, giới hạn field, ngăn TOCTOU, bảo vệ các đường list/search, worker, attachment và storage, quản lý cache/quyền đã thu hồi, giảm đặc quyền backend và kiểm thử mọi đường dẫn tới tài nguyên.

Chất lượng kiến trúc phải được chứng minh bằng **bất biến và kết quả thực tế trên tài nguyên**, không phải số middleware đã cài, HTTP status đẹp hay tỷ lệ unit test cao. Khi không xác minh được quyền, hành động nhạy cảm phải bị chặn hoặc tạm hoãn theo hợp đồng an toàn.

Trước khi phát hành bất kỳ endpoint mới nào, hãy đặt câu hỏi: **“Nếu user có token hợp lệ nhưng cố ý thay object ID, tenant, filter, batch item hoặc job message, có còn con đường nào dẫn đến dữ liệu không thuộc phạm vi được cấp không?”** Nếu câu trả lời chưa được kiểm chứng bằng negative tests và review các trust boundary, phần authorization của API chưa hoàn thành.
