# Horizontal escalation: mô hình hóa nguy cơ leo thang quyền ngang

## Mục tiêu bài học

Trong chương **Threat modeling** của module **SECURITY_AUTHORIZATION_FUNDAMENTALS**, bài này phân tích **horizontal privilege escalation** (*leo thang quyền ngang*): một chủ thể đã có quyền truy cập hợp lệ ở một phạm vi nhưng lại truy cập được **dữ liệu hoặc hành động thuộc phạm vi ngang hàng mà mình không được phép**. Đây là lỗi thường thấy trong hệ thống có nhiều người dùng, dự án, tổ chức hoặc tenant.

Bài học dựa trên mô hình phân quyền **chủ thể (subject), hành động (action), tài nguyên (resource) và ngữ cảnh (context)**, kết hợp RBAC, ABAC, quyền cấp đối tượng và tenant; đồng thời xác định điểm kiểm soát ở server, cơ chế audit và các kiểm thử phát hiện lỗi truy cập.

Sau bài học, bạn có thể:

- Phân biệt **horizontal escalation**, **vertical escalation** và lỗi xác thực; nhận diện BOLA/IDOR như một con đường phổ biến dẫn đến leo thang ngang.
- Vẽ luồng dữ liệu, chỉ ra **tài sản cần bảo vệ, tác nhân, quyền hợp lệ, trust boundary** và giả định dễ bị lợi dụng.
- Xây dựng **abuse case, attack path, bảng quyết định và đánh giá rủi ro** theo từng tài nguyên và tenant.
- Thiết kế phòng vệ bằng **object-level authorization**, lọc truy vấn theo tenant/owner/ACL, xác minh delegation và kiểm soát cache, job, search, export.
- Viết kiểm thử âm phân quyền chứng minh cả **không tiết lộ dữ liệu** lẫn **không tạo thay đổi trái phép**.
- Liên kết threat model với policy, code, audit, owner khắc phục và kiểm thử hồi quy.

## 1. Horizontal escalation là gì?

Giả sử nền tảng quản lý hóa đơn có hai nhân viên cùng role `billing-viewer`:

- **Alice** là thành viên tenant A, được đọc hóa đơn `INV-A1` do mình phụ trách.
- **Bob** cũng thuộc tenant A, được đọc hóa đơn `INV-A2` do mình phụ trách.

Alice có token hợp lệ và gọi API:

```http
GET /tenants/A/invoices/INV-A1
Authorization: Bearer <alice-token>
```

Sau đó Alice yêu cầu `INV-A2` bằng chính token của mình. Nếu server kiểm tra “Alice đã đăng nhập” và “Alice có role billing-viewer” nhưng **không kiểm tra cô ấy có quyền trên hóa đơn INV-A2 hay không**, API có thể trả dữ liệu của Bob. Alice không trở thành admin, nhưng đã vượt khỏi phạm vi dữ liệu được phép: đó là **leo thang quyền ngang**.

Một ví dụ khác: admin của **tenant A** dùng quyền admin đó tác động tài nguyên của **tenant B**. Vai trò được giữ nguyên, nhưng phạm vi bị vượt qua. Đây cũng là nguy cơ ngang; tên role “admin” không cho phép bỏ qua ranh giới tenant.

### Phân biệt ba kiểu vấn đề

| Khái niệm | Điều bị vượt qua | Ví dụ |
| --- | --- | --- |
| **Authentication bypass** | Chưa xác thực mà hệ thống coi là đã xác thực | Request không có credential hợp lệ vẫn đọc dữ liệu riêng tư |
| **Horizontal escalation** | Ranh giới giữa các chủ thể/tài nguyên hoặc tenant ngang hàng | Alice xem hoặc sửa hóa đơn của Bob khi không được chia sẻ |
| **Vertical escalation** | Ranh giới mức đặc quyền/chức năng | Viewer tự cấp role admin, gọi API quản trị không được phép |

Một sự cố có thể chứa **cả ngang lẫn dọc**. Ví dụ viewer vừa gọi endpoint quản trị (dọc) vừa dùng nó sửa tài khoản tenant khác (ngang). Khi threat modeling, hãy ghi rõ **điểm vượt quyền cụ thể** thay vì chỉ gắn nhãn chung “broken access control”.

## 2. Mô hình hóa quyền: không chỉ có role

Một quyết định phân quyền đúng phải xét các chiều:

```text
authorize(
  subject = Alice đã được xác thực,
  action = "invoice:read",
  resource = hóa đơn INV-A2, tenant A, owner Bob,
  context = membership A, role/scope, ACL, delegation, trạng thái
) -> DENY
```

**RBAC** trả lời Alice có những permission nào qua role; **ABAC** kiểm tra thuộc tính như owner, tenant, classification, membership hoặc trạng thái; **object-level authorization** xác định Alice có quyền đối với **đúng đối tượng**; **tenant isolation** giới hạn dữ liệu trong phạm vi tổ chức được phép.

Ví dụ policy minh họa cho `invoice:read`:

```text
ALLOW iff
  subject đã xác thực
  AND subject là thành viên active của resource.tenant_id
  AND context.active_tenant == resource.tenant_id
  AND (
      subject có invoice:read:any trong tenant đó
      OR (subject có invoice:read:own và resource.owner_id == subject.id)
      OR ACL của resource chia sẻ quyền read cho subject
  )
  AND các điều kiện ABAC bổ sung (nếu có) đều hợp lệ

Mọi trường hợp khác: DENY.
```

Chính sách cho phép chia sẻ ACL khi đó là yêu cầu nghiệp vụ. Không thể khẳng định cứ đọc tài nguyên “khác owner” là lỗi: nếu Alice **được chia sẻ hợp lệ**, quyết định có thể là ALLOW. Vì vậy threat model phải ghi rõ **quan hệ và ngoại lệ có chủ đích**.

## 3. Xây dựng threat model cho một nền tảng SaaS

### 3.1. Xác định phạm vi và tài sản

Hệ thống giả định có **Invoice Service**, **Report Service**, kho dữ liệu hóa đơn và dịch vụ IAM. Người dùng truy cập qua API Gateway, còn job xuất báo cáo được thực hiện bất đồng bộ.

| Thành phần | Tài sản/cần bảo vệ | Hậu quả nếu vượt quyền ngang |
| --- | --- | --- |
| Hóa đơn và file đính kèm | Tổng tiền, khách hàng, nội dung nhạy cảm | Lộ thông tin giữa hai nhân viên hoặc hai tenant |
| API sửa/xóa hóa đơn | Tính toàn vẹn trạng thái, số tiền, người phụ trách | Người dùng sửa/xóa đối tượng của người khác |
| Danh sách, tìm kiếm, báo cáo | Metadata, `totalCount`, kết quả tổng hợp | Tiết lộ đối tượng ẩn hoặc dữ liệu hàng loạt |
| Membership/role assignment | Quan hệ người dùng–tenant–permission | Dùng role ở tenant A để truy cập tenant B |
| Cache quyết định và response | ALLOW/DENY và dữ liệu cá nhân hóa | Tái sử dụng quyền của Alice cho Bob |
| Export job, download URL | Bản xuất dữ liệu, file tạm, URL truy cập | Một người nhận báo cáo tạo cho người khác |
| Audit trail | Actor, action, resource, quyết định | Không truy vết được ai đã vượt quyền |

Với mỗi tài sản, ghi **chủ sở hữu nghiệp vụ**, độ nhạy cảm, số người có thể truy cập, hậu quả về bảo mật và yêu cầu thời gian thu hồi quyền. Không cần biết công cụ triển khai mới bắt đầu được threat model.

### 3.2. Sơ đồ luồng dữ liệu và trust boundary

```mermaid
flowchart LR
    U[User Alice / Bob] -->|Credential và resource ID| G[API Gateway]
    G -->|Verified identity hoặc request| I[Invoice Service: PEP]
    I -->|Permission / membership| P[IAM và Policy PDP]
    I -->|Scoped query| D[(Invoice DB)]
    I -->|Decision / response cache| C[(Cache)]
    G --> R[Report Service]
    R -->|Workload + user delegation| I
    R --> Q[(Export Queue)]
    Q --> W[Export Worker]
    W -->|Scoped access| I
    I --> A[(Security Audit)]
    W --> A
```

Sơ đồ cho thấy các **ranh giới tin cậy** cần đánh dấu trong tài liệu thiết kế:

1. **Client → Gateway:** client kiểm soát URL, path, query, JSON body và có thể tự gửi header `X-User-Id` hoặc `X-Tenant-Id`. Đây là dữ liệu **chưa được tin cậy**.
2. **Gateway → Service:** xác thực ở gateway có thể hữu ích nhưng không thay thế **kiểm quyền đối tượng tại Invoice Service**. Đường service-to-service hoặc job có thể đi vào hệ thống mà không qua UI.
3. **Service → IAM/PDP:** thuộc tính membership, role, delegation phải được lấy từ nguồn có thẩm quyền và đủ mới.
4. **Service → Database/Cache:** query và cache phải giữ đúng tenant, owner, ACL; ID tài nguyên đơn thuần không phải bằng chứng quyền.
5. **Queue → Worker:** message cũ hoặc `requestedBy` trong payload không tự chứng minh người dùng còn quyền tại thời điểm chạy job.

### 3.3. Tác nhân, khả năng và mục tiêu

Trong threat model, hãy đặt tình huống kẻ tấn công **đã có một tài khoản bình thường hợp lệ**, không cần đánh cắp tài khoản admin:

- Có thể gọi các endpoint mà client của họ biết, thay ID trong path, body, query hoặc GraphQL variables.
- Có thể xem ID tài nguyên của mình, và đôi khi biết hoặc đoán ID của người khác qua liên kết, log chia sẻ, email, URL hoặc danh sách.
- Có thể gửi nhiều request, thay action/method và sử dụng những quyền mà account hiện tại thực sự có.
- **Không** mặc định có khả năng sửa database, ký token giả hợp lệ, thay đổi policy hoặc chiếm máy chủ.

**Mục tiêu của attacker** có thể là đọc tài nguyên của Bob, sửa trạng thái một hóa đơn không sở hữu, tải một file của tenant khác, hoặc yêu cầu worker export dữ liệu ngoài phạm vi.

Threat modeling không yêu cầu chỉ nghĩ tới “attacker ngoài Internet”: tài khoản nội bộ có quyền thấp, ứng dụng đối tác, service bị cấu hình sai hoặc nhân viên hỗ trợ thao tác thay người khác đều có thể tạo đường vượt quyền tương tự.

## 4. Điểm yếu và đường tấn công điển hình

### 4.1. Chỉ kiểm tra đăng nhập hoặc role

Thiết kế thiếu an toàn:

```typescript
// SAI: canReadInvoice chỉ kiểm tra permission tổng quát.
const caller = await requireAuthenticatedUser(req);
if (!caller.permissions.includes("invoice:read")) {
  return res.sendStatus(403);
}
const invoice = await db.findInvoiceById(req.params.invoiceId);
return res.json(invoice);
```

Vấn đề là quyền `invoice:read` (hoặc `billing-viewer`) có thể chỉ cấp trong một tenant hoặc áp dụng cho đối tượng được sở hữu/chia sẻ. Hàm `findInvoiceById` không bảo đảm tài nguyên trả về đúng quyền caller. Kẻ tấn công không cần vượt qua xác thực; chỉ cần dùng **credential hợp lệ trên tài nguyên không thuộc phạm vi**.

### 4.2. Đổi ID ở những bề mặt khác nhau

Kẻ tấn công không nhất thiết chỉ thay ID cuối URL. Định danh mục tiêu có thể nằm ở:

| Bề mặt | Dạng request minh họa | Rủi ro |
| --- | --- | --- |
| REST path | `GET /invoices/{invoiceId}` | Đọc tài nguyên của người khác |
| JSON body | `PATCH /invoices/{id}` kèm `ownerId` | Sửa trái phép hoặc chiếm quyền qua mass assignment |
| Nested path | `GET /projects/{projectId}/docs/{docId}` | Không kiểm tra document thật sự thuộc project được phép |
| Query parameter | `GET /invoices?ownerId=bob` | List/search trả đối tượng không thuộc scope |
| GraphQL variables | `invoice(id: "...")` | Resolver không kiểm quyền trên object |
| Bulk API | `POST /invoices/export` với danh sách ID | Một ID ngoài quyền lọt vào file xuất |
| Attachment URL | `GET /attachments/{attachmentId}` | Tải file thuộc resource đã bị cấm |
| WebSocket subscription | `subscribe(invoiceId)` | Nhận dữ liệu/sự kiện của user khác |
| Background job | Message chứa `invoiceIds` | Worker dùng quyền service để đọc hộ dữ liệu bị cấm |

Mỗi entry point là một **đường truy cập thực sự** phải được mô hình hóa. Một API detail đúng không tự bảo đảm export, search hoặc WebSocket đúng.

### 4.3. Cross-tenant lateral access

Nếu hai tenant đều có hóa đơn mang ID `INV-42`, key hoặc query chỉ có `invoiceId` rất dễ lẫn dữ liệu. Ngay cả khi ID duy nhất toàn hệ thống, việc biết ID của tenant B cũng không cho caller quyền dùng dữ liệu B.

Một admin của tenant A gọi `GET /tenants/B/invoices/INV-B1` phải bị từ chối trừ khi có **quyền liên tenant riêng và đã được phê duyệt**. Không tin tenant trong URL/header như bằng chứng membership.

### 4.4. Dò sự tồn tại và metadata

Server trả `403` cho ID tồn tại nhưng không được phép, `404` cho ID không tồn tại có thể tiết lộ ID thật. Lỗi còn có thể nằm ở `totalCount`, pagination, `ETag`, độ trễ, cache, loại thông báo lỗi hoặc dữ liệu trong search.

Nếu **sự tồn tại của resource cũng phải được bảo vệ**, threat model phải yêu cầu kết quả công khai **nhất quán** giữa “không tồn tại” và “tồn tại nhưng không được biết”, thường là `404` chung. Quyết định che giấu không thay thế kiểm quyền ở server.

### 4.5. Confused deputy trong microservice

Report Service có quyền hệ thống rộng để đọc hóa đơn phục vụ báo cáo. Alice gửi yêu cầu export hóa đơn Bob. Nếu Invoice Service chỉ thấy caller là `report-service` và tin quyền workload mà **không đánh giá effective user Alice cùng scope của job**, quyền của service có thể trở thành phương tiện giúp Alice vượt quyền.

Cần phân biệt **caller workload**, **actor gốc**, **effective subject**, **action**, **tenant** và **delegation**. Một service được phép gọi API không đương nhiên được phép đọc mọi tài nguyên thay người dùng.

## 5. Mô tả attack path và security invariant

Để threat model có thể kiểm chứng, ghi mỗi đường tấn công bằng **tiền điều kiện → hành động → điểm thiếu kiểm soát → kết quả không được phép**.

```mermaid
flowchart TD
    A[Alice có token hợp lệ tenant A] --> B[Thực hiện GET hóa đơn của Bob]
    B --> C{PEP kiểm tra owner / ACL và tenant?}
    C -- Có --> D[DENY hoặc 404 che giấu]
    C -- Không --> E[Query theo ID đơn thuần]
    E --> F[Trả dữ liệu Bob]
    F --> G[Horizontal escalation]
```

**Security invariant** là điều kiện phải đúng trong mọi đường thực thi. Với policy minh họa:

> Không một principal nào được nhận hoặc làm thay đổi resource khi `authorize(principal, action, resource, context) != ALLOW` tại điểm thực thi liên quan.

Các bất biến cụ thể:

- Không có response, attachment, event subscription hoặc file export chứa resource ngoài scope đã được cấp quyền.
- Không có write/update/delete hay event nghiệp vụ được commit cho resource khi request bị DENY.
- Một ALLOW của Alice không được áp dụng cho Bob; ALLOW ở tenant A không được áp dụng cho tenant B.
- Quyền `read` không suy ra quyền `update`, `delete` hoặc `export`.
- Một thay đổi owner, ACL, role hoặc membership phải làm mất hiệu lực quyết định cũ theo ranh giới thời gian đã cam kết.
- Thiếu thuộc tính đáng tin cậy hoặc PDP lỗi không được biến thành ALLOW (*fail closed*).

Các bất biến cần được **điều chỉnh theo policy thật**: nếu một tài liệu được công khai hoặc chia sẻ qua ACL hợp lệ thì việc user khác đọc là chủ đích, không phải lỗi ngang.

## 6. Phân loại threat và ước lượng ưu tiên

Trong cách phân loại **STRIDE**, horizontal escalation thường liên quan **Elevation of Privilege**; các hệ quả thường là **Information Disclosure**, **Tampering** và đôi khi **Repudiation** nếu thiếu audit. STRIDE giúp đặt câu hỏi, nhưng **không tự thay thế chính sách phân quyền cụ thể**.

| Threat | Điều kiện khiến có thể xảy ra | Hậu quả | Kiểm soát ưu tiên |
| --- | --- | --- | --- |
| Đọc đối tượng của user khác | Check role nhưng bỏ owner/ACL | Lộ dữ liệu riêng tư | Object-level authorization tại PEP |
| Vượt tenant | Dùng tenant do client tự khai | Lộ hoặc sửa dữ liệu tổ chức khác | Membership đáng tin + query scope tenant |
| Đổi owner trái phép | Mass assignment hoặc PATCH thiếu điều kiện | Chiếm tài nguyên | Field whitelist + quyền write theo đối tượng |
| Export hàng loạt vượt quyền | Worker chạy quyền service rộng, không lọc từng item | Lộ dữ liệu quy mô lớn | Quyền export và lọc theo từng resource |
| Cache ALLOW sai chủ thể | Key thiếu user/tenant/action/version | Cross-user leak hoặc stale privilege | Full-context key, revision/invalidation |
| Metadata leak | `403`/`404` hoặc count khác nhau | Liệt kê đối tượng ẩn | Quy tắc không tiết lộ tồn tại, lọc trước count |
| Queue/long-lived subscription | Không tái đánh giá scope khi xử lý | Truy cập sau khi quyền bị gỡ | Enforce ở worker/stream theo policy |

### Đánh giá rủi ro có căn cứ

Không nên gán “Critical” cho mọi IDOR mà thiếu bối cảnh. Với mỗi đường:

1. Xác định **impact**: dữ liệu bị đọc hay sửa, mức độ nhạy cảm, một đối tượng hay toàn tenant, tác dụng phụ và khả năng khôi phục.
2. Xác định **likelihood**: attacker phải có tài khoản gì, ID có dễ biết không, nhiều entry point hay không, control hiện tại hiệu lực đến đâu.
3. Ghi **độ chắc chắn của bằng chứng**: đã tái hiện trong test hay mới là giả định kiến trúc.
4. Đưa ra **owner**, thay đổi cần thiết, deadline theo ưu tiên và **rủi ro còn lại** sau khi sửa.

Ví dụ đánh giá mang tính minh họa: một API trả hóa đơn tenant khác qua ID có thể được ưu tiên **cao** vì dữ liệu khách hàng có độ nhạy cảm và attacker chỉ cần tài khoản bình thường. Mức ưu tiên thực tế phải dựa trên mức ảnh hưởng và bằng chứng của sản phẩm, không coi ví dụ là kết quả đo đạc.

## 7. Thiết kế kiểm soát tại điểm thực thi

Một cơ chế phòng vệ đúng nên có ít nhất bốn lớp:

1. **Authentication:** xác thực token/session, issuer, audience, thời hạn, service identity; tạo `VerifiedAuthContext` từ nguồn đáng tin. Không lấy actor từ header tự khai.
2. **Authorization tại service sở hữu dữ liệu:** kiểm tra quyền với **action và resource thật**, tenant, owner/ACL, delegation, trạng thái. Gateway-only check không đủ.
3. **Data access có scope:** repository query, RLS hoặc điều kiện cập nhật gắn tenant/owner/ACL để tránh fetch/filter sai và giảm rủi ro TOCTOU.
4. **Response/side-effect control:** chỉ trả field được phép; search/export/filter/cache/job phải bảo toàn cùng policy; audit cả ALLOW và DENY quan trọng.

### Ví dụ TypeScript: đọc invoice theo tenant và owner

Ví dụ giả định role `invoice:read:any` có hiệu lực trong **tenant cụ thể** và `invoice:read:own` áp dụng hóa đơn của chính subject. `verifyUser` và `memberships.findActive` đại diện cho thành phần xác thực/nguồn quyền được triển khai sẵn; không phải hàm tin cậy khi client tự khai danh tính.

```typescript
type VerifiedUser = { id: string; issuer: string };
type Membership = { permissions: ReadonlySet<string> };

async function getInvoice(req: Request, res: Response) {
  const user: VerifiedUser = await verifyUser(req); // token đã kiểm chứng
  const tenantId = req.params.tenantId;
  const invoiceId = req.params.invoiceId;

  // Membership kiểm chứng tại tenant yêu cầu, không tin role từ client.
  const membership: Membership | null =
    await memberships.findActive(user.id, tenantId);

  if (!membership) return hidden404(res);

  const canReadAny = membership.permissions.has("invoice:read:any");
  const canReadOwn = membership.permissions.has("invoice:read:own");
  if (!canReadAny && !canReadOwn) return hidden404(res);

  // Tham số hóa truy vấn; không dùng id đơn thuần hoặc owner do client gửi.
  const invoice = await db.oneOrNone(
    `SELECT id, amount, status
     FROM invoices
     WHERE id = $1
       AND tenant_id = $2
       AND ($3::boolean OR ($4::boolean AND owner_id = $5))`,
    [invoiceId, tenantId, canReadAny, canReadOwn, user.id]
  );

  // Cùng kết quả công khai khi ID không tồn tại hoặc không được biết.
  if (!invoice) return hidden404(res);
  return res.status(200).json(invoice);
}

function hidden404(res: Response) {
  return res.status(404)
    .set("Cache-Control", "private, no-store")
    .json({ error: "NOT_FOUND", message: "Không tìm thấy tài nguyên" });
}
```

**Giới hạn của ví dụ:** policy thực tế có thể thêm ACL, nhãn `restricted`, field-level, tình trạng invoice hoặc quy tắc delegation. Khi bổ sung các điều kiện đó, phải đưa chúng vào **quyết định và data query/projection** trước khi trả dữ liệu. Các permission trên được giả định đã gắn với đúng tenant; cần quản lý cache/revision để thu hồi quyền có hiệu lực.

### Thao tác ghi phải an toàn khi trạng thái thay đổi

Nếu kiểm quyền rồi một request khác chuyển owner trước khi cập nhật, có thể xảy ra **TOCTOU**. Một hướng xử lý là transaction hoặc cập nhật có điều kiện:

```sql
UPDATE invoices
SET status = $1
WHERE id = $2
  AND tenant_id = $3
  AND owner_id = $4
  AND revision = $5
RETURNING id, status;
```

Phải kiểm tra thêm **permission update** của subject trước thao tác và xử lý `0 rows` là thay đổi không được áp dụng; không phát event “invoice.updated” nếu không có commit. Với role `update:any`, query điều kiện có thể khác; policy phải quy định rõ quyền thay vì bỏ mọi kiểm tra tenant khi dùng admin.

### Những biện pháp hỗ trợ không thay thế phân quyền

- **UUID/ID khó đoán:** giảm khả năng khám phá nhưng không chứng minh caller có quyền.
- **Ẩn nút trên UI:** cải thiện trải nghiệm, không chặn direct API request.
- **mTLS/service token:** xác thực workload, không tự xác minh effective user có quyền trên object.
- **Rate limiting:** hạn chế thử hàng loạt, không khắc phục một request đọc trái phép thành công.
- **WAF hoặc API Gateway:** có thể chặn mẫu tấn công, không thay thế PEP ở service/data layer.
- **Mã hóa lưu trữ:** bảo vệ dữ liệu khi lưu; dữ liệu trả qua endpoint ALLOW sai vẫn có thể lộ sau giải mã.

## 8. Threat model cho cache, token và ủy quyền

### 8.1. Cache và stale permission

Nếu cache quyết định quyền theo `invoiceId` thay vì `subject + tenant + action + resource + policy/ACL context`, ALLOW của Alice có thể áp dụng cho Bob. Nếu role bị thu hồi nhưng decision cache không được làm mất hiệu lực, Alice có thể tiếp tục truy cập.

Đối với decision cache, cần đảm bảo mọi đầu vào ảnh hưởng policy được phản ánh trong key hoặc có cơ chế tương đương đã được chứng minh. **Policy revision, membership revision, resource ACL/owner revision, TTL và invalidation** phải có nguồn đáng tin. Không cache quyết định khi không thể biểu diễn an toàn ngữ cảnh động.

### 8.2. Token/session hợp lệ nhưng quyền đã thay đổi

Access token hợp lệ không đồng nghĩa role, membership, owner hoặc ACL trong token vẫn là trạng thái quyền mới nhất. Nếu yêu cầu thu hồi quyền gần như tức thời, server cần kiểm tra trạng thái quyền hiện hành hoặc có cơ chế revision/introspection/revocation phù hợp. Logout và thu hồi role là hai sự kiện khác nhau: **logout** vô hiệu hóa credential/session, còn **gỡ role** phải thay đổi **authorization decision** theo phạm vi quyền đã gỡ.

### 8.3. Delegation và thao tác bất đồng bộ

Một job export có thể được tạo lúc Alice được phép, nhưng chạy sau khi quyền đã bị thu hồi. Chính sách cần ghi **thời điểm đánh giá lại quyền**: lúc enqueue, lúc worker bắt đầu, trước đọc dữ liệu hoặc trước commit/tạo link. Thông tin `requestedBy` trong message không tự cấp quyền; service cần ngữ cảnh đã được xác minh, job scope và nguyên tắc quyền tối thiểu.

## 9. Thiết kế negative test từ threat model

Để kiểm chứng một đường leo thang ngang, test phải có **đối tượng thật** mà caller **không được phép**; nếu ID không tồn tại, `404` không chứng minh kiểm quyền hoạt động.

Chuẩn bị:

- Tenant A: Alice owner `INV-A1`; Bob owner `INV-A2`; Manager A có `invoice:read:any` trong tenant A.
- Tenant B: Carol owner `INV-B1`; Manager B là admin tenant B.
- Alice và Bob có `invoice:read:own` ở A; không có `read:any`, `export` hoặc `update`.
- Một invoice nhãn `restricted`, một attachment, một export job và cache decision được làm nóng có chủ đích.

| Mã | Chủ thể / action | Đối tượng hoặc ngữ cảnh | Kết quả mong đợi |
| --- | --- | --- | --- |
| P1 | Alice / read | `INV-A1` do Alice sở hữu | ALLOW, chỉ các field cho phép |
| N1 | Alice / read | `INV-A2` của Bob cùng tenant | DENY hoặc 404 che giấu |
| N2 | Alice / read | `INV-B1` tenant B | DENY, không lộ nội dung B |
| N3 | Manager A / read | `INV-B1` tenant B | DENY dù có role quản trị trong A |
| N4 | Alice / update | `INV-A2` của Bob | Không cập nhật DB; không phát event thành công |
| N5 | Alice / export | Bao gồm `INV-A1` và `INV-A2` | Không xuất hóa đơn Bob |
| N6 | Alice / attachment download | Attachment gắn `INV-A2` | Không trả file hoặc URL tải có quyền |
| N7 | Alice / list, search, count | Lọc theo owner Bob | Không trả metadata của invoice bị cấm |
| N8 | Report Service thay Alice / read | `INV-A2` của Bob | DENY khi effective user thiếu quyền |
| N9 | Alice / read sau role removal | `INV-A1`, token còn hạn | DENY theo hiệu lực thu hồi đã định nghĩa |
| N10 | Bob / read sau Alice warm cache | `INV-A1` | Không dùng ALLOW cache của Alice |
| N11 | Alice / read sau owner transfer | `INV-A1` đã chuyển owner | Không dùng quyết định stale |
| N12 | Alice / subscription | Sự kiện của `INV-A2` | Không nhận message trái phép |
| N13 | User không có quyền / PATCH | Đổi `ownerId` trong body | Không chiếm ownership |
| N14 | Alice / read | Membership tenant A bị thu hồi | DENY, kể cả khi session vẫn hợp lệ |

**Test tích cực đối chứng** rất quan trọng: Alice đọc `INV-A1` và Manager A đọc `INV-A2` phải ALLOW theo policy. Nếu tất cả API đều trả 404 do lỗi seed/test setup, bộ negative test có thể xanh giả.

### Ví dụ kiểm thử tích hợp (pseudocode TypeScript)

```typescript
describe("horizontal escalation: invoices", () => {
  let fx: Fixtures;

  beforeEach(async () => {
    fx = await seedIsolatedTenantsAndInvoices();
  });
  afterEach(async () => {
    await fx.cleanup();
  });

  it("ngăn Alice đọc invoice Bob trong cùng tenant", async () => {
    const response = await fx.asUser("alice")
      .get("/tenants/A/invoices/INV-A2");

    expect(await fx.adminDb.invoiceExists("INV-A2", "A")).toBe(true);
    expect(response.status).toBe(404); // Theo chính sách che giấu.
    expect(response.body).toEqual({
      error: "NOT_FOUND",
      message: "Không tìm thấy tài nguyên"
    });
  });

  it("không cho admin A đọc dữ liệu tenant B", async () => {
    const response = await fx.asUser("managerA")
      .get("/tenants/B/invoices/INV-B1");
    expect(response.status).toBe(404);
  });

  it("không gây side effect nếu user sửa invoice người khác", async () => {
    const before = await fx.adminDb.getInvoice("INV-A2", "A");
    const response = await fx.asUser("alice")
      .patch("/tenants/A/invoices/INV-A2")
      .send({ status: "PAID" });

    expect([403, 404]).toContain(response.status); // Theo contract.
    expect(await fx.adminDb.getInvoice("INV-A2", "A")).toEqual(before);
    expect(await fx.outbox.count("invoice.updated", "INV-A2")).toBe(0);
  });
});
```

Đây là **pseudocode phụ thuộc test harness**, không phải đoạn mã chạy độc lập. Trong test thực tế, assert status phải dùng **contract được phê duyệt cho từng endpoint**, không chấp nhận mọi status trong `[403,404]` khi policy yêu cầu chính xác một mã.

Ngoài status/body, cần kiểm tra **DB, event/outbox, file export, cache key, URL tải, WebSocket message, audit** và các kết quả bất đồng bộ. Test chạy trên dữ liệu cô lập, permission có chủ đích và có kiểm chứng thời điểm revocation đã có hiệu lực, tránh `sleep` tùy ý.

## 10. Liên kết threat với biện pháp và bằng chứng

Threat model hữu ích khi mỗi nguy cơ có người chịu trách nhiệm và cách xác minh cụ thể:

| Threat ID | Abuse case | Biện pháp | Test / bằng chứng |
| --- | --- | --- | --- |
| H-01 | Alice đọc hóa đơn Bob | PEP đánh giá owner/ACL và tenant | Test N1 + audit DENY |
| H-02 | Admin tenant A vượt sang B | Membership và role có scope tenant | Test N3 + query tenant |
| H-03 | Export service bị dùng làm deputy | Caller identity + effective subject + job scope | Test N8, kiểm tra nội dung export |
| H-04 | Thay owner/sửa đối tượng trái phép | Permission update + atomic scoped query | Test N4/N13, DB không đổi |
| H-05 | ALLOW cache bị chia sẻ | Key đủ context, revision/invalidation | Test N9/N10/N11 |
| H-06 | Dò ID tồn tại qua metadata | 404 che giấu, filter trước count | Test đối chiếu 404 thật/ẩn + N7 |
| H-07 | Sự kiện và subscription trái quyền | Authz trên subscribe và khi gửi dữ liệu | Test N12, không nhận message |

Một mục threat có thể ghi bổ sung: **owner**, trạng thái **open/mitigated/accepted**, mức ảnh hưởng, bằng chứng tái hiện, phiên bản policy, liên kết thay đổi mã và người chấp nhận rủi ro còn lại. Không đánh dấu “mitigated” chỉ vì tài liệu nói đã kiểm quyền; cần **test hoặc bằng chứng thực thi**.

### Audit để phát hiện và điều tra

Sự kiện phân quyền nội bộ nên đủ thông tin để biết:

```json
{
  "event_type": "authorization.decision",
  "request_id": "req-f12",
  "actor": { "kind": "user", "id": "alice" },
  "effective_subject": { "kind": "user", "id": "alice" },
  "action": "invoice:read",
  "resource": { "type": "invoice", "requested_id": "INV-A2" },
  "tenant_id": "A",
  "decision": "DENY",
  "reason_code": "OBJECT_PERMISSION_DENIED",
  "policy_version": "invoice-policy-v7",
  "enforcement_point": "invoice-service"
}
```

Log phải lấy actor từ **ngữ cảnh xác thực đã kiểm chứng**, không từ request header; cần phân quyền đọc log và tránh raw token, cookie, secret hoặc dữ liệu nhạy cảm không cần thiết. Người không có quyền có thể chỉ nhận `404` chung; reason code chi tiết chỉ nằm trong audit nội bộ.

Theo dõi bất thường như nhiều lần truy cập resource khác owner/tenant, tần suất DENY tăng đột biến, export lớn hoặc role thay đổi bất thường có thể hỗ trợ phát hiện. **Monitoring không thay thế chặn truy cập**; một request thành công ngoài quyền vẫn là lỗi dù không gây alert.

## 11. Rà soát thiết kế và kiểm thử theo từng trust boundary

Khi review một tính năng mới có truy cập dữ liệu riêng tư, hãy hỏi:

1. Ai là **actor** được xác thực? Có caller service hoặc effective user khác actor không?
2. Action là `read`, `update`, `delete`, `export` hay `admin`? Có quyền riêng không?
3. Resource được lấy từ đâu? Owner, tenant, ACL, classification có được tra từ nguồn tin cậy không?
4. Role/permission gắn scope nào? Có thể dùng quyền tenant A trong B không?
5. Điểm nào là **PEP thực sự**? Đường trực tiếp vào service/worker có bypass gateway không?
6. Có endpoint liên quan như search, count, attachment, download, GraphQL, bulk và WebSocket không?
7. Query/repository có giới hạn tenant và đối tượng trước khi trả dữ liệu hoặc commit không?
8. Cache, JWT role claim, membership và ACL có được làm mới khi quyền thay đổi không?
9. Khi thiếu thuộc tính/PDP lỗi, API có **fail closed** không?
10. Có test xác nhận tài nguyên bị cấm tồn tại thật, response không lộ dữ liệu và mutation không có side effect không?
11. Có audit actor, action, resource reference, tenant, policy version và quyết định trong phạm vi được bảo vệ không?
12. Các trường hợp **chia sẻ hợp lệ, cross-tenant admin có phê duyệt hoặc quyền hệ thống ngoại lệ** đã được mô tả rõ và test riêng chưa?

## 12. Bài tập threat modeling

Một nền tảng quản lý dự án có:

- Tenant A: Minh và Huy đều là `project-member`; Minh chỉ được sửa tài liệu `DOC-1`, Huy sở hữu `DOC-2`.
- Tenant B: Lan là `tenant-admin`, được quản lý dự án của B.
- `Document Service` phục vụ REST và GraphQL. `Search Service` trả `totalCount`; `Export Worker` tạo ZIP từ danh sách document ID.
- Cache quyền dùng key `document:read:{documentId}`; quyền owner thay đổi khi tài liệu được chuyển giao.

Đội phát triển đang kiểm tra token và role `project-member` ở gateway, còn `DocumentService.getById` truy vấn theo ID đơn thuần.

Hãy thực hiện:

1. Vẽ sơ đồ luồng dữ liệu và đánh dấu **ít nhất bốn trust boundary**.
2. Xác định **tài sản, actor, target, quyền hợp lệ** và **hai đường horizontal escalation** khác nhau: cùng tenant khác owner và giữa hai tenant.
3. Mô tả **một attack path** theo cấu trúc tiền điều kiện → request → kiểm tra thiếu → dữ liệu/tác dụng phụ bị ảnh hưởng.
4. Lập **bảng quyết định** cho Minh đọc/sửa DOC-1, DOC-2, tài liệu tenant B; thêm ca Lan thử đọc tenant A.
5. Thiết kế thay đổi ở API, repository, Search, GraphQL, Export Worker và cache để chặn các đường đó.
6. Viết **ít nhất tám negative tests** có fixture thật; xác minh cả 403/404 theo policy, DB không đổi, count/export không tiết lộ.
7. Gắn threat ID với owner khắc phục, độ ưu tiên, kiểm thử hồi quy và audit event; ghi rủi ro còn lại nếu quyền mới lan truyền bất đồng bộ.

**Tiêu chí tự đánh giá:** người đọc có thể chỉ ra **chỗ nào danh tính hợp lệ bị dùng ngoài phạm vi được cấp quyền**, chứng minh rõ ranh giới subject–action–resource–context, và có bằng chứng kiểm thử rằng mọi đường truy cập liên quan đều thực thi cùng chính sách.

## Ghi nhớ

**Horizontal escalation** không đòi hỏi attacker trở thành admin: chỉ cần **một danh tính hợp lệ truy cập được tài nguyên hoặc hành động của chủ thể ngang hàng ngoài phạm vi được phép**. Threat modeling hiệu quả phải bắt đầu từ tài sản, actor, luồng dữ liệu và trust boundary, sau đó xác định attack path, bất biến bảo mật, điểm thực thi, kiểm thử âm và audit. Phòng vệ cốt lõi là **kiểm tra phân quyền theo đúng subject, action, resource và context ở server**, không tin ID/tenant do client tự khai, không để cache, service đặc quyền hay job bất đồng bộ vượt qua quyền cấp đối tượng và tenant.
