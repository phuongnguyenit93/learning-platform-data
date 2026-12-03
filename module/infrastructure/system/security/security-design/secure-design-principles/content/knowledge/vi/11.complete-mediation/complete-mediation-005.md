# Kiểm tra object-level authorization

Một người dùng đăng nhập vào ứng dụng quản lý hóa đơn và mở đường dẫn `GET /api/invoices/8101` để xem hóa đơn của doanh nghiệp mình. Ứng dụng đã xác thực access token nên trả về hóa đơn. Người dùng thử thay `8101` thành `8102` — mã của hóa đơn thuộc doanh nghiệp khác — và vẫn nhận được nội dung.

Hệ thống **đã xác thực danh tính** nhưng chưa trả lời câu hỏi quan trọng: **người dùng này có quyền thực hiện hành động đọc trên chính hóa đơn 8102 hay không?**

Đó là lỗi **Broken Object Level Authorization (BOLA)**, thường xuất hiện dưới tên **IDOR (Insecure Direct Object Reference)** khi một định danh tài nguyên bị sử dụng mà không kèm kiểm tra quyền phù hợp. Lỗi này minh họa trực tiếp cho nguyên tắc **complete mediation**: **mọi lần một chủ thể truy cập một đối tượng được bảo vệ đều phải chịu sự kiểm soát quyền thích hợp**, không chỉ lần đăng nhập hoặc lần đầu mở màn hình.

Trong học phần *Secure Design Principles*, kiểm tra object-level authorization giúp hiện thực hóa **đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, xử lý lỗi theo hướng bảo vệ hệ thống**, nhận diện **ranh giới tin cậy** và giảm bề mặt tấn công ngay từ quyết định kiến trúc. Đây không chỉ là việc thêm một câu lệnh `if`; cần xác định đối tượng, phạm vi quyền và **tất cả các đường truy cập** đến đối tượng.

## 1. Complete mediation và object-level authorization là gì?

**Complete mediation (kiểm soát truy cập đầy đủ)** là nguyên tắc yêu cầu mọi truy cập đến đối tượng được bảo vệ phải được một cơ chế kiểm soát phù hợp xem xét. Không được tự suy diễn “trước đó đã được phép” cho một hành động hoặc đối tượng khác.

**Object-level authorization** là việc quyết định **một chủ thể cụ thể có được thực hiện một hành động cụ thể trên một đối tượng cụ thể trong ngữ cảnh hiện tại hay không**.

Có thể biểu diễn một quyết định như sau:

```text
authorize(principal, action, resource, context)
    -> ALLOW | DENY | INDETERMINATE/ERROR
```

Trong đó:

| Thành phần | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `principal` | Danh tính người dùng hoặc workload đã được xác minh | `user_57` thuộc tenant A |
| `action` | Hành động đang yêu cầu, không chỉ tên API | `invoice.read`, `invoice.update`, `invoice.approve` |
| `resource` | Đối tượng thực tế được bảo vệ | Hóa đơn `inv_8102`, owner/tenant, trạng thái |
| `context` | Điều kiện cần để quyết định | Ticket đang mở, hạn mức, giờ hiệu lực, vai trò, chính sách tổ chức |
| `decision` | Kết quả đã được đánh giá | Chỉ thực thi khi kết quả rõ ràng là `ALLOW` |

Hai điểm quan trọng:

1. **Authentication khác authorization.** Token hợp lệ chỉ cho biết danh tính hoặc phiên đăng nhập theo cơ chế xác thực; token không tự cho phép đọc mọi bản ghi mà người dùng biết ID.
2. **Quyền trên loại tài nguyên khác quyền trên một đối tượng.** Role `invoice_reader` chưa đủ để xem một hóa đơn bất kỳ. Cần đánh giá tài nguyên cụ thể, tenant, quyền sở hữu, quan hệ được giao và những ràng buộc nghiệp vụ liên quan.

### “Mọi lần truy cập” không có nghĩa làm lại toàn bộ xác thực ở từng dòng mã

Complete mediation đặt ra **bất biến bảo mật**: trước khi cấp khả năng đọc, thay đổi, tải về hoặc gây tác dụng phụ trên đối tượng, quyết định quyền phải còn hợp lệ đối với hành động đó. Hệ thống có thể dùng middleware, service policy, repository scope, capability được cấp có chủ đích hoặc bộ nhớ đệm quyết định **nếu** các phương pháp đó bảo toàn ngữ nghĩa quyền và vòng đời thích hợp.

Điều không được phép là dùng kết quả của một quyết định cũ cho **đối tượng khác, hành động khác, tenant khác hoặc trạng thái quyền đã thay đổi** mà không có căn cứ.

## 2. BOLA/IDOR xảy ra như thế nào?

Một API có thể triển khai đúng các lớp xác thực chung nhưng vẫn bị BOLA vì lấy object trực tiếp theo ID.

### Ví dụ sai

```ts
// Ví dụ cố tình có lỗi: không dùng trong sản phẩm.
app.get("/api/invoices/:id", requireLogin, async (req, res) => {
  const invoice = await invoices.findById(req.params.id);
  if (!invoice) return res.sendStatus(404);

  return res.json(invoice);
});
```

Middleware `requireLogin` chỉ kiểm tra người dùng đã đăng nhập. Query `findById` không giới hạn tenant hay quyền. Nếu attacker đã đăng nhập và biết một ID hợp lệ của doanh nghiệp khác, hệ thống có thể trả tài nguyên đó.

### Những biến thể cùng một lỗi

- `GET /users/123/profile` trả hồ sơ của bất kỳ người dùng đăng nhập nào.
- `PUT /projects/P/roles` cho phép thành viên bình thường sửa quyền trong dự án.
- `POST /invoices/I/approve` chỉ cần role `approver` mà không xét tenant, hạn mức hoặc người tạo hóa đơn.
- `GET /attachments/A/download` cho phép tải tệp đính kèm khi có ID, dù không có quyền trên tài liệu cha.
- `POST /reports/export` nhận danh sách ID rồi xuất tất cả, chỉ kiểm tra quyền trên ID đầu tiên.
- GraphQL resolver `invoice(id: ...)` kiểm tra quyền nhưng nested resolver `customer.documents` lại đọc dữ liệu không có scope.
- Tác vụ nền nhận `tenantId` từ message và tải toàn bộ tài nguyên của tenant đó mà không xác thực nguồn yêu cầu.

BOLA không chỉ liên quan đến **đọc dữ liệu**. Quyền **sửa, xóa, tạo bản sao, đổi chủ sở hữu, chia sẻ, duyệt, tải tệp hoặc thực thi hành động** đều cần được kiểm soát trên từng đối tượng.

## 3. Xác định ranh giới tin cậy trước khi viết policy

Trong một request, nhiều thành phần có thể cung cấp thông tin về danh tính và đối tượng:

```mermaid
flowchart LR
    C[Client: ID, body, query chưa đáng tin] --> E[Edge / API Gateway]
    E --> S[Service: principal đã xác minh]
    S --> R[Repository: truy vấn theo phạm vi]
    R --> DB[(Database)]
    S --> P{Policy: actor + action + object}
    P -->|ALLOW| O[Trả field / thực thi hành động]
    P -->|DENY hoặc lỗi| X[Từ chối, không side effect]
    DB --> P
```

**Nguồn dữ liệu đáng tin khác nhau theo từng thuộc tính:**

| Dữ liệu | Có thể lấy từ đâu? | Điều cần xác minh |
| --- | --- | --- |
| User ID / service identity | Phiên hoặc token được xác minh phía server | Chữ ký/session, issuer, audience, hạn dùng, trạng thái theo thiết kế |
| Tenant đang hoạt động | Danh tính và quan hệ thành viên/ủy quyền được quản lý ở server | Người dùng có thực sự được phép thao tác trong tenant đã chọn không |
| Resource ID | Path, query, body, message | Chỉ là **định danh để tra cứu**, không chứng minh quyền |
| Resource owner/tenant/state | Kho dữ liệu có thẩm quyền | Thuộc tính phải là trạng thái hiện hành, tránh tin bản sao client tự gửi |
| Vai trò / permission | Nguồn phân quyền của hệ thống | Quyền có hiệu lực cho hành động, scope và thời điểm này không |
| Approval/ticket | Dịch vụ nghiệp vụ được tin cậy | Trạng thái phê duyệt, người duyệt và tài nguyên liên quan có hợp lệ không |

Không tin các trường như `isAdmin`, `ownerId`, `tenantId` hoặc `approved` chỉ vì chúng xuất hiện trong request. Client hoàn toàn có thể sửa chúng. Dữ liệu từ queue, webhook hoặc service nội bộ cũng cần xác thực nguồn và quyền theo ranh giới riêng; “ở trong mạng nội bộ” không tự trở thành bằng chứng cho quyền truy cập.

## 4. Công thức kiểm tra quyền trên từng object

Một quyết định nên xét đủ những điều kiện cần thiết theo nghiệp vụ:

```text
ALLOW nếu và chỉ nếu:
  principal đã được xác minh
  AND action được cấp cho principal trong phạm vi cần thiết
  AND resource thuộc phạm vi principal được ủy quyền
  AND các điều kiện nghiệp vụ/quan hệ còn hợp lệ
  AND không vi phạm chính sách cấm bắt buộc

Ngược lại: DENY hoặc lỗi theo hướng không cấp quyền.
```

Ví dụ hệ thống hóa đơn nhiều tenant:

- Người thuộc tenant A có `invoice.read` chỉ được đọc hóa đơn thuộc tenant A, trừ khi có grant chia sẻ hợp lệ.
- Người có `invoice.update` chỉ được sửa hóa đơn thuộc phạm vi quyền và ở trạng thái `DRAFT`.
- Người có `invoice.approve` phải đáp ứng hạn mức và, nếu quy trình yêu cầu, **không phải người tạo yêu cầu**.
- Người có `invoice.export` chỉ được xuất những trường dữ liệu được phép, không mặc định xuất toàn bộ thông tin nội bộ.

### Ma trận chính sách tham khảo

| Principal | Đối tượng | Action | Điều kiện bổ sung | Kết quả |
| --- | --- | --- | --- | --- |
| Nhân viên tenant A | Hóa đơn A, đã được giao | `read` | Có capability đọc | ALLOW |
| Nhân viên tenant A | Hóa đơn tenant B | `read` | Không có grant chia sẻ | DENY |
| Nhân viên tenant A | Hóa đơn A, `FINALIZED` | `update` | Chỉ cho sửa bản nháp | DENY |
| Approver tenant A | Hóa đơn A trong hạn mức | `approve` | Không phải maker, trạng thái phù hợp | ALLOW |
| Approver tenant A | Hóa đơn do mình tạo | `approve` | Chính sách cấm tự duyệt | DENY |
| Service báo cáo A | Danh sách hóa đơn tenant A | `export` | Workload identity có scope tenant A | ALLOW trong phạm vi |
| Service báo cáo A | Dữ liệu toàn bộ tenant | `export` | Không được cấp scope đa tenant | DENY |

Đây là chính sách minh họa. Mỗi sản phẩm cần xác định quan hệ owner, tenant và quy tắc nghiệp vụ thực tế. **Không nên suy ra quyền duyệt hoặc quyền xuất chỉ từ việc đã có quyền đọc.**

## 5. Ví dụ xuyên suốt: API đọc hóa đơn đa tenant

### 5.1. Hợp đồng bảo mật cho endpoint

`GET /api/invoices/:invoiceId` cần đáp ứng:

1. Chỉ danh tính đã xác thực hợp lệ mới được đọc hóa đơn riêng tư.
2. ID trong URL chỉ giúp tìm đối tượng; không cấp quyền.
3. Hóa đơn phải thuộc tenant được principal ủy quyền **hoặc** một cơ chế chia sẻ riêng được chính sách cho phép.
4. Principal cần có quyền `invoice.read` cho đối tượng ấy.
5. Response chỉ trả các trường có quyền xem.
6. Mọi trường hợp lỗi hoặc không xác định quyền đều không trả nội dung hóa đơn.

### 5.2. TypeScript pseudocode

```ts
// Pseudocode: các dịch vụ authn/authz/repository phải triển khai thật.
async function getInvoice(req, res) {
  const actor = requireVerifiedPrincipal(req);
  const invoiceId = parseInvoiceId(req.params.invoiceId);
  if (!invoiceId) return res.sendStatus(400);

  // Ngữ cảnh tenant phải đến từ nguồn được xác minh phía server.
  const tenant = await tenantScope.resolveForActor(
    actor, req.query.tenantId
  );
  if (!tenant) return res.sendStatus(403);

  // Kho dữ liệu giới hạn truy vấn ngay từ đầu.
  const invoice = await invoiceRepository.findByIdInTenant(
    invoiceId, tenant.id
  );
  if (!invoice) return res.sendStatus(404);

  const decision = await authorization.evaluate({
    principal: actor,
    action: "invoice.read",
    resource: invoice,
    context: { tenantId: tenant.id }
  });

  // Chỉ quyết định ALLOW rõ ràng mới cấp quyền.
  if (decision !== "ALLOW") {
    return res.sendStatus(404); // Hoặc 403 tùy chính sách.
  }

  return res.json(invoicePresenter.allowedFields(invoice, actor));
}
```

**Cần hiểu đúng đoạn mã:**

- `tenantScope.resolveForActor` không tin `tenantId` do client gửi nếu chưa kiểm tra quan hệ thành viên và chính sách chuyển tenant. Nếu ứng dụng chỉ có một tenant cho mỗi danh tính, có thể lấy tenant trực tiếp từ principal đã xác minh.
- `findByIdInTenant` hạn chế phạm vi dữ liệu, nhưng **không thay thế** kiểm tra quyền hành động trên object.
- `authorization.evaluate` cần dùng trạng thái và quan hệ có thẩm quyền; một quyết định khác `ALLOW` không được cấp quyền.
- Trả `404` thay `403` có thể giảm tiết lộ sự tồn tại của object nhưng cần quy tắc nhất quán. Không thể coi che giấu mã lỗi là cơ chế phân quyền.
- `invoicePresenter.allowedFields` hạn chế dữ liệu trả về. Quyền đọc hóa đơn có thể không bao gồm quyền xem tài khoản ngân hàng nội bộ, ghi chú gian lận hay các trường nhạy cảm khác.
- Ví dụ chưa xử lý cơ chế grant chia sẻ ngoài tenant; nếu nghiệp vụ cần, phải bổ sung **đường chia sẻ được ủy quyền rõ** chứ không bỏ điều kiện tenant.

### 5.3. SQL có ràng buộc phạm vi

Query hỗ trợ lọc tenant:

```sql
SELECT id, tenant_id, status, total_amount, currency
FROM invoices
WHERE id = $1
  AND tenant_id = $2;
```

Tham số `$1`, `$2` phải được bind qua driver theo đúng kiểu dữ liệu. `$2` phải đến từ tenant đã được xác minh, **không** là chuỗi tenant tự khai chưa kiểm tra.

Truy vấn tham số hóa giải quyết một phần rủi ro SQL injection. Nó **không tự giải quyết BOLA** nếu developer truyền sai tenant hoặc bỏ điều kiện phân quyền. Các giới hạn quyền database và Row-Level Security (RLS) khi phù hợp có thể tạo thêm lớp phòng vệ, nhưng cần kiểm thử kỹ quyền DB, cách truyền tenant context và các đường bypass.

## 6. Complete mediation trên các loại hành động

Kiểm tra quyền chỉ ở endpoint `GET` là chưa đủ.

| Hành động | Đối tượng phải kiểm tra | Điều cần đặc biệt chú ý |
| --- | --- | --- |
| Xem chi tiết | Bản ghi được yêu cầu | Tenant, owner, role, grant, field visibility |
| Liệt kê / tìm kiếm | Từng mục trong tập kết quả hoặc phạm vi query | Không để lọt dữ liệu ngoài quyền qua list/search/pagination |
| Tạo | Container/tenant/dự án cha và loại tài nguyên được tạo | Người dùng có quyền tạo trong phạm vi đó? Không tin owner do client gửi |
| Sửa | Đối tượng trước và sau thay đổi | Quyền `update`, trạng thái, field được phép sửa, tránh đổi owner/tenant tùy ý |
| Xóa | Đối tượng cần xóa | Quyền riêng, điều kiện retention, giới hạn side effect |
| Chia sẻ / đổi ACL | Đối tượng và các quyền được cấp cho người nhận | Quyền cấp quyền không được lớn hơn quyền được ủy quyền |
| Duyệt / thực thi | Giao dịch, trạng thái, người tạo, hạn mức | Separation of duties và thời điểm đánh giá quyền |
| Export / bulk | Mọi object và trường trong phạm vi xuất | Không lấy một object hợp lệ để hợp thức hóa cả danh sách |
| Tải tệp / preview | Tệp, tài liệu cha, token/capability | Chặn đường storage trực tiếp hoặc URL dùng quá thời hạn |
| Khôi phục / sao chép | Nguồn và nơi đích, tenant/quyền ở nơi nhận | Không vô tình tạo bản sao public hoặc vượt phạm vi |

**Quyền đọc không suy ra quyền sửa; quyền sửa không suy ra quyền cấp quyền; quyền xem danh sách không suy ra quyền tải toàn bộ tệp.** Mỗi action cần có chính sách và điểm thực thi tương ứng.

## 7. Liệt kê và tìm kiếm: kiểm soát cả tập kết quả

Một API danh sách dễ bị bỏ qua vì không có `/:id`:

```ts
// Sai: chỉ kiểm tra user đã đăng nhập.
async function listInvoices(req, res) {
  requireVerifiedPrincipal(req);
  return res.json(await invoices.findAll());
}
```

Đường an toàn hơn là **truy vấn đã được scope ngay tại nguồn**:

```ts
async function listInvoices(req, res) {
  const actor = requireVerifiedPrincipal(req);
  const tenant = await tenantScope.resolveForActor(
    actor, req.query.tenantId
  );
  if (!tenant) return res.sendStatus(403);

  const permitted = await authorization.can({
    principal: actor,
    action: "invoice.list",
    resource: { type: "invoice-collection", tenantId: tenant.id }
  });
  if (permitted !== true) return res.sendStatus(403);

  const page = await invoices.findVisiblePage({
    tenantId: tenant.id,
    actor,
    pageToken: req.query.pageToken
  });

  return res.json(invoicePresenter.allowedListFields(page, actor));
}
```

`findVisiblePage` phải bảo đảm các object trả về nằm trong **tập dữ liệu được actor phép xem**. Nếu chỉ kiểm tra quyền `invoice.list` cấp collection mà không lọc các object bên trong, BOLA vẫn có thể xảy ra ở response. Với mô hình có quyền riêng cho từng object, repository hoặc policy-backed query cần lọc theo quyền object tương ứng.

**Không lọc sau khi phân trang trên toàn bộ dữ liệu rồi mới bỏ các object trái quyền** nếu điều đó gây sai pagination, leak metadata/total count hoặc tiêu tốn tài nguyên. Cần thiết kế điều kiện truy xuất và phân trang phù hợp quyền.

Đối với search index hoặc cache, phải kiểm tra index có chứa những object, metadata hoặc snippet mà principal không được quyền đọc hay không. Search cũng là một **đường truy cập đối tượng**, dù dữ liệu nằm ngoài database chính.

## 8. Resource lồng nhau: kiểm tra cha và con đúng ngữ nghĩa

Xem endpoint `GET /projects/:projectId/documents/:documentId`.

Một lỗi phổ biến:

```ts
// Sai: documentId không được ràng buộc vào projectId.
const project = await projects.findById(req.params.projectId);
await assertCanReadProject(actor, project);
const document = await documents.findById(req.params.documentId);
return res.json(document);
```

Attacker có thể chọn một project họ được quyền đọc nhưng gắn `documentId` của một dự án khác. Kiểm tra quyền trên project hợp lệ **không chứng minh document thuộc project đó**.

Thiết kế đúng cần đồng thời xác minh:

- Principal có quyền đọc project này theo chính sách.
- Document thực sự thuộc project được yêu cầu.
- Có quyền đọc document theo quy tắc cụ thể, kể cả khi một số document bị hạn chế hơn project.
- Field và attachment được trả về cũng nằm trong phạm vi quyền.
- Query/response không tiết lộ object sai quyền qua metadata, liên kết con hoặc thông báo lỗi.

Ví dụ query ràng buộc quan hệ:

```sql
SELECT d.id, d.project_id, d.title, d.classification
FROM documents AS d
WHERE d.id = $1
  AND d.project_id = $2
  AND d.tenant_id = $3;
```

Nếu document có ACL riêng, cần kiểm tra thêm chính sách `document.read` sau khi xác minh quan hệ với project. Việc truy vấn có đủ điều kiện quan hệ là một **lớp giảm rủi ro**, không mặc định thay hoàn toàn quyết định authorization nghiệp vụ.

## 9. Batch và bulk operation: không dùng một phép kiểm tra cho cả nhóm

Một endpoint `POST /invoices/bulk-delete` nhận mảng ID:

```json
{
  "ids": ["inv_A_11", "inv_A_12", "inv_B_92"]
}
```

Hai hóa đơn đầu thuộc tenant A; hóa đơn cuối thuộc tenant B. Nếu service chỉ kiểm tra hóa đơn đầu tiên rồi xóa tất cả ID còn lại, điều kiện complete mediation bị phá vỡ.

Có hai mô hình hành vi rõ ràng để lựa chọn:

### 9.1. Atomic all-or-nothing

**Tất cả object phải được cho phép** trước khi có thao tác xóa nào. Nếu một object trái quyền hoặc sai trạng thái, hủy toàn bộ request, không thay đổi dữ liệu.

Phù hợp với nghiệp vụ cần tính nhất quán hoặc tránh thao tác một phần.

### 9.2. Kết quả từng object

Đánh giá từng ID độc lập và chỉ thực hiện trên những object được phép, trả kết quả của từng mục theo contract đã định. Cần cẩn trọng để response **không tiết lộ sự tồn tại** của object người dùng không được phép biết.

Phù hợp với một số tác vụ hàng loạt được thiết kế có chủ đích; đòi hỏi kiểm soát side effect, retry, idempotency và audit chi tiết.

### Pseudocode atomic

```ts
// Pseudocode: dùng transaction/locking hoặc cơ chế tương đương.
async function deleteInvoicesAtomically(actor, ids) {
  const uniqueIds = validateAndDeduplicateIds(ids);

  return database.transaction(async (tx) => {
    const invoices = await tx.invoices.findAndLockByIds(uniqueIds);

    if (invoices.length !== uniqueIds.length) {
      throw new AccessDeniedOrNotFound();
    }

    for (const invoice of invoices) {
      const allow = await policy.can({
        principal: actor,
        action: "invoice.delete",
        resource: invoice
      });
      if (allow !== true || invoice.status !== "DRAFT") {
        throw new AccessDeniedOrNotFound();
      }
    }

    await tx.invoices.deleteByExactIds(uniqueIds);
    await tx.audit.recordBulkDeletion(actor.id, uniqueIds);
  });
}
```

Trong triển khai thật, cần đảm bảo `deleteByExactIds` chỉ tác động những object đã khóa/kiểm tra và **không thể đổi tenant hay trạng thái giữa kiểm tra và ghi**. Nếu chính sách phụ thuộc vào hệ thống bên ngoài transaction, phải hiểu khả năng thay đổi quyền đồng thời và xác định cơ chế chấp nhận/kiểm soát rủi ro. Với hệ thống phân tán, không thể mặc định một transaction database bao trùm mọi side effect.

Giới hạn **kích thước batch**, số lượng tài nguyên, thời gian chạy và phạm vi ID; bulk API có thể tạo rủi ro hiệu năng hoặc xóa nhầm ngay cả khi user có quyền hợp lệ.

## 10. Kiểm tra lại khi trạng thái hoặc quyền thay đổi: TOCTOU

**Time-of-check to time-of-use (TOCTOU)** xảy ra khi kết luận “được phép” tại thời điểm kiểm tra **không còn đúng** tại thời điểm sử dụng.

Ví dụ:

1. Service đọc hóa đơn `DRAFT` và xác nhận actor được sửa.
2. Một tiến trình khác chuyển hóa đơn thành `FINALIZED` hoặc thu hồi quyền actor.
3. Request ban đầu tiếp tục cập nhật hóa đơn vì dựa vào dữ liệu cũ.

Đây không chỉ là lỗi đồng bộ. Nó có thể dẫn đến **thực hiện hành động trên object mà chính sách tại thời điểm sử dụng không còn cho phép**.

### Hướng xử lý

- Đối với mutation nhạy cảm, đặt kiểm tra trạng thái và ghi thay đổi trong **cùng transaction hoặc thao tác điều kiện nguyên tử** khi có thể.
- Dùng optimistic concurrency (`version`) hoặc locking để phát hiện đối tượng đã thay đổi.
- Truy vấn có `WHERE` ràng buộc đúng tenant, trạng thái và ID; xác nhận số bản ghi bị ảnh hưởng.
- Nếu quyền có thể bị thu hồi gần thời điểm thực thi, xác định chính sách hiệu lực tại thời điểm nào và kiểm tra lại bằng cơ chế phù hợp.
- Với queue và side effect bên ngoài, xác minh lại trước khi thực thi, dùng idempotency và thiết kế cơ chế đối soát.

Ví dụ SQL bảo vệ **điều kiện trạng thái** tại thời điểm cập nhật:

```sql
UPDATE invoices
SET description = $4,
    version = version + 1
WHERE id = $1
  AND tenant_id = $2
  AND status = 'DRAFT'
  AND version = $3
RETURNING id, tenant_id, status, version;
```

Nếu không trả hàng nào, phải xử lý theo chính sách thay vì tự retry bằng một truy vấn ít điều kiện hơn. **Truy vấn này chưa thay thế authorization theo actor/action**; điều kiện quyền nghiệp vụ vẫn phải được xác minh tại điểm thực thi phù hợp. Khi policy phụ thuộc quan hệ/role ngoài DB, cần thiết kế tính nhất quán và thời hạn quyết định rõ ràng.

## 11. Cache và quyết định quyền: khi nào được tái sử dụng?

Nếu mọi truy cập đều gọi policy service không cache, hệ thống có thể tăng độ trễ. Nhưng cache sai cách có thể khiến quyền cũ tiếp tục có hiệu lực sau khi bị thu hồi.

**Sai:** cache `isAllowed[userId] = true` rồi áp dụng cho mọi object.

**Cũng sai:** cache quyết định `ALLOW` cho `invoice.read` rồi tái sử dụng cho `invoice.delete` hoặc cho tenant khác.

Một quyết định được cache cần gắn ít nhất với những thuộc tính ảnh hưởng kết quả:

```text
principal identity / session scope
+ action
+ resource identity và phạm vi
+ policy version / role version hoặc các thuộc tính liên quan
+ điều kiện trạng thái, grant, tenant và thời hạn
+ TTL / cơ chế invalidation thích hợp
```

Không phải mọi hệ thống cần đủ những trường trên trong một cache key. Điều quan trọng là **không bỏ bất kỳ thuộc tính nào có thể làm thay đổi quyết định** mà không có biện pháp kiểm soát tương đương. Nếu policy theo trạng thái object cập nhật thường xuyên, cache ngắn hoặc đánh giá trực tiếp có thể phù hợp hơn.

### Các tình huống cần tính đến

| Thay đổi | Rủi ro của cache | Hướng thiết kế |
| --- | --- | --- |
| User bị xóa role | `ALLOW` cũ vẫn dùng được | Invalidation/version/TTL phù hợp với yêu cầu thu hồi |
| Object chuyển tenant | Decision cũ áp dụng sai tenant | Gắn resource/tenant vào quyết định, xử lý thay đổi owner |
| Grant chia sẻ hết hạn | Link vẫn đọc được | Kiểm tra expiry tại thời điểm dùng; TTL không vượt thời hạn hợp lệ |
| Tài liệu đổi nhãn nhạy cảm | Quyền đọc field cũ còn hiệu lực | Đánh giá lại classification hoặc gắn version metadata |
| Session bị thu hồi | Cache theo user bỏ qua trạng thái phiên | Gắn đúng identity/session context và cơ chế thu hồi |
| Policy service timeout | Dùng `ALLOW` quá cũ mà không có chính sách | Đặt rõ giới hạn stale và fail securely cho hành động nhạy cảm |

Complete mediation **không cấm cache**; nó cấm sử dụng quyết định không còn ràng buộc đúng đối tượng, hành động hoặc điều kiện quyền. Với thao tác tài chính hoặc thay đổi quyền, thường cần tiêu chuẩn độ mới chặt hơn thao tác đọc dữ liệu ít nhạy cảm.

## 12. Những đường bypass ngoài HTTP thông thường

Kể cả khi API chính đã kiểm tra object-level authorization, hệ thống vẫn có thể bị lộ qua các đường phụ.

### 12.1. GraphQL và resolver lồng nhau

Một resolver gốc xác minh `project.read` nhưng resolver `project.documents` trả mọi tài liệu con, kể cả tài liệu riêng. Mỗi resolver hoặc data access function phải duy trì phạm vi quyền đúng đối tượng; DataLoader/cache key cũng không được dùng chung dữ liệu giữa principal sai quyền.

### 12.2. Background job và message queue

Một worker nhận `invoiceId` trong payload; nếu không xác thực producer và quyền của công việc, chỉ cần tạo message có ID khác là đủ để xử lý dữ liệu trái phép. Worker có thể dùng danh tính workload và quyền của tác vụ được ủy quyền, nhưng phải có **hợp đồng ủy quyền rõ**: ai được khởi tạo job, được xử lý resource nào, scope nào và khi quyền thay đổi thì sao.

### 12.3. Object storage, CDN và signed URL

Một API chỉ trả URL sau khi kiểm tra quyền, nhưng bucket công khai hoặc URL tồn tại quá lâu có thể khiến người không có quyền tải tệp. Signed URL là một dạng bearer capability: ai nắm URL có thể sử dụng trong thời hạn và phạm vi của nó. Cần chọn thời hạn, quyền, đường truyền, chống lộ token qua log/referrer và cơ chế thu hồi phù hợp với độ nhạy dữ liệu.

### 12.4. Search, analytics và export

Search index có thể chứa dữ liệu snapshot từ lúc object còn được phép chia sẻ. Report export có thể gom dữ liệu của nhiều tenant; CSV hoặc PDF sinh ra có thể được đặt vào bucket chung. Phải xét cả **quyền tạo bản xuất** và **quyền truy cập bản xuất sau khi tạo**.

### 12.5. Admin, support impersonation và break-glass

Quản trị viên có thể cần quyền rộng để vận hành, nhưng không nên mặc định mọi admin đều có quyền đọc toàn bộ dữ liệu người dùng. Cần phân biệt **quyền quản trị hạ tầng** và **quyền truy cập nội dung**, thiết kế quyền hỗ trợ theo scope/ticket/thời hạn, audit và phê duyệt khi cần. Không dùng đường debug hay tài khoản chung không truy vết để bỏ qua policy.

**Sơ đồ đường phụ:**

```mermaid
flowchart TD
    U[Client] --> API[HTTP API có kiểm tra quyền]
    API --> DB[(Database)]
    API --> Q[Queue]
    Q --> W[Worker]
    W --> DB
    API --> S[Object storage]
    CDN[CDN / cache] --> S
    SEARCH[Search / Analytics] --> DB
    ADMIN[Admin / script] --> DB
```

Bất kỳ mũi tên nào tới DB hoặc storage là một **đường truy cập cần mô hình hóa**. Không thể coi kiểm tra ở HTTP API bảo vệ hoàn toàn những đường không đi qua nó.

## 13. Phòng vệ chiều sâu ở data layer

Complete mediation về mặt nghiệp vụ thường được thiết kế trong service hoặc policy engine. Tuy nhiên, data layer có thể giảm hậu quả nếu một endpoint quên kiểm tra quyền.

### Quyền DB tối thiểu

- Dùng role riêng cho API đọc, API ghi, worker và job báo cáo khi phù hợp.
- Không dùng superuser hoặc account có quyền đọc mọi tenant chỉ để tiện phát triển.
- Giới hạn table/schema, thao tác `SELECT`/`INSERT`/`UPDATE`/`DELETE` và object storage IAM theo nhiệm vụ.
- Dùng truy vấn tham số hóa, constraint và transaction để giảm lỗi khác đi kèm.

### Row-Level Security (RLS) khi phù hợp

Trong PostgreSQL, RLS có thể bổ sung điều kiện hàng theo tenant. Đây là **lớp bảo vệ bổ sung**, không phải lý do bỏ authorization nghiệp vụ ở service.

Ví dụ định hướng:

```sql
ALTER TABLE invoices ENABLE ROW LEVEL SECURITY;
ALTER TABLE invoices FORCE ROW LEVEL SECURITY;

CREATE POLICY invoice_tenant_select ON invoices
FOR SELECT
USING (
  tenant_id::text = current_setting('app.tenant_id', true)
);
```

Chính sách trên chỉ cho `SELECT` và giả định ứng dụng đặt `app.tenant_id` đáng tin theo đúng phạm vi transaction. Thiếu giá trị sẽ không khớp tenant theo so sánh trên. Trong thực tế cần:

- Dùng DB role bị RLS ràng buộc; tránh superuser hoặc role `BYPASSRLS` cho đường thông thường. Hiểu rõ ngoại lệ liên quan đến chủ sở hữu bảng và `FORCE ROW LEVEL SECURITY`.
- Thiết lập tenant context dựa trên danh tính đã xác minh, không lấy trực tiếp header do client gửi.
- Kiểm tra connection pool và cách lưu context theo session/transaction để không rò tenant từ request trước.
- Định nghĩa policy thích hợp cho `INSERT`, `UPDATE`, `DELETE` bằng `USING`/`WITH CHECK` khi nghiệp vụ cần.
- Kiểm thử các đường gọi bằng migration, analytics, admin, worker và công cụ vận hành.

Nếu ứng dụng bị chiếm quyền và được phép tự đặt context tenant tùy ý, chính sách phụ thuộc context do ứng dụng đưa vào có thể không bảo vệ chống kẻ tấn công đã kiểm soát ứng dụng. Vì vậy giới hạn credential, network và quyền ở nhiều lớp vẫn quan trọng.

## 14. Duy trì một điểm quyết định mà không tạo bypass

Một kiến trúc tốt thường có:

- **Policy Decision Point (PDP):** nơi đánh giá `principal + action + resource + context` và trả quyết định.
- **Policy Enforcement Point (PEP):** nơi bắt buộc kiểm tra và thực thi kết quả trước khi trả dữ liệu hoặc gây side effect.
- **Nguồn thuộc tính (attributes):** danh tính, role, owner, tenant, trạng thái tài nguyên, thời hạn grant.

Có thể dùng một policy engine chung để tránh sai khác giữa các handler, nhưng **mọi đường đến tài nguyên phải thực thi chính sách**. Không đủ nếu chỉ có một API gọi PDP trong khi các API khác hoặc worker gọi thẳng repository với credential rộng.

### Kiến trúc tham khảo

```mermaid
flowchart LR
    A[API / GraphQL PEP] --> P[PDP / Authorization policy]
    W[Worker PEP] --> P
    AD[Admin tool PEP] --> P
    P --> I[Identity và role đáng tin]
    P --> M[Resource metadata / grant]
    A --> D[(Data với quyền tối thiểu)]
    W --> D
    AD --> D
```

**Tập trung logic** không đồng nghĩa **bỏ bảo vệ tại điểm sử dụng**. Thiết kế nên giảm code phân quyền copy/paste nhưng vẫn giữ những cơ chế độc lập có giá trị, như DB/IAM hạn chế quyền khi handler lỗi.

Khi PDP không phản hồi, PEP phải xử lý theo chính sách fail securely. Dù ứng dụng có cache quyết định hoặc phương án dự phòng, không nên ngầm đổi `INDETERMINATE` thành `ALLOW` cho thao tác yêu cầu phân quyền.

## 15. Khi nào recheck và khi nào không tái sử dụng quyền?

Những câu hỏi này giúp tránh cách hiểu máy móc về complete mediation:

| Tình huống | Có thể tái sử dụng quyết định cũ không? |
| --- | --- |
| Cùng một request đọc đúng object, action và policy snapshot ổn định | Có thể, nếu thiết kế chứng minh phạm vi và độ mới còn hợp lệ |
| Request mới đọc object khác | Không suy ra từ object trước; cần quyết định theo object mới |
| Đọc thành công rồi chuyển sang xóa | Không; hành động xóa cần quyền riêng |
| Duyệt giao dịch xong mới thực thi sau nhiều phút | Cần xác định hiệu lực approval và kiểm tra trạng thái, scope tại bước thực thi |
| Grant chia sẻ đã hết hạn | Không; thời hạn phải được thực thi tại lúc sử dụng |
| Object chuyển owner hoặc tenant | Phải xét lại quyền theo trạng thái mới |
| Quyền bị thu hồi ngay khi có job đang chờ | Quy tắc hủy/thu hồi của công việc phải được xác định và thực thi |
| Mở URL tải tạm đã phát hành | Quyền phụ thuộc token capability, thời hạn và chính sách thu hồi đã thiết kế |

Điểm cần nhớ là **đúng đối tượng, đúng hành động, đúng thời điểm có hiệu lực** — không phải nhất thiết gọi mạng sang PDP mỗi lần sử dụng một giá trị.

## 16. Ma trận kiểm thử object-level authorization

Một hệ thống chỉ có test “user hợp lệ trả 200” rất dễ bỏ qua BOLA. Cần **test âm tính theo từng đối tượng và từng đường truy cập**.

| Kịch bản | Kết quả mong đợi |
| --- | --- |
| User A đọc hóa đơn A mà A có quyền | ALLOW, chỉ trả field hợp lệ |
| User A biết ID hóa đơn thuộc tenant B | Không trả dữ liệu B |
| User A có role đọc nhưng không có quan hệ với object riêng | DENY nếu policy yêu cầu quan hệ |
| User A đọc được nhưng thử sửa/xóa cùng object | DENY nếu không có action tương ứng |
| Người có quyền approve thử duyệt hóa đơn do mình tạo | DENY theo chính sách SoD |
| ID object tồn tại nhưng `projectId` cha sai | Không trả object hoặc metadata trái quyền |
| Bulk có hai ID hợp lệ và một ID không được phép | Theo contract: fail toàn bộ hoặc chỉ thực thi từng ID hợp lệ, không tác động object trái quyền |
| API list/search chứa object tenant khác | Kết quả, count và snippet không tiết lộ object trái quyền |
| GraphQL nested resolver truy cập object con riêng | Phải kiểm tra quyền con, không kế thừa sai từ parent |
| Worker nhận message với tenant/object tự khai | Không thực hiện nếu thiếu ủy quyền hợp lệ |
| Signed URL đã hết hạn/thu hồi | Không còn quyền truy cập theo chính sách capability |
| Policy service timeout hoặc mất context bắt buộc | Không cấp quyền mới |
| Cache decision cũ khi role bị thu hồi | Không kéo dài quyền ngoài giới hạn thu hồi được thiết kế |
| Object thay trạng thái ngay trước UPDATE | Update có điều kiện không sửa object trái chính sách |
| DB role chỉ đọc thử chạy lệnh xóa | DB từ chối |
| Object nằm ở môi trường/tenant khác nhưng cùng ID | Không dùng nhầm phạm vi cache hoặc query |

### Given–When–Then minh họa

```gherkin
Scenario: Biết ID hóa đơn không được đọc chéo tenant
  Given người dùng A thuộc tenant A đã đăng nhập
  And hóa đơn B thuộc tenant B
  When A yêu cầu GET /api/invoices/{id-cua-B}
  Then hệ thống không trả nội dung hóa đơn B
  And không có bản sao dữ liệu B bị phát sinh ngoài phạm vi quyền

Scenario: Quyền đọc không trở thành quyền xóa
  Given A có quyền invoice.read trên hóa đơn I
  And A không có invoice.delete trên I
  When A gọi API xóa I
  Then hệ thống từ chối
  And I vẫn tồn tại nguyên vẹn

Scenario: Nested resource phải thuộc đúng parent
  Given A có quyền đọc dự án P1
  And tài liệu D2 thuộc dự án P2 mà A không được truy cập
  When A gọi GET /projects/P1/documents/D2
  Then hệ thống không trả nội dung hoặc metadata bị cấm của D2

Scenario: Quyền đổi trong lúc chờ xử lý
  Given một job được tạo khi A có quyền trên hóa đơn I
  And quyền cần thiết đã bị thu hồi trước lúc job thực thi
  When worker kiểm tra điều kiện thực thi theo chính sách hiện hành
  Then worker không thực hiện thao tác bị cấm
  And lỗi được ghi nhận phù hợp

Scenario: Thiếu quyết định rõ ràng không là cho phép
  Given policy service không thể xác minh quyền invoice.export
  When A gửi yêu cầu xuất hóa đơn I
  Then hệ thống không xuất I
  And không phát hành URL tải dữ liệu
```

Test nên kiểm tra **trạng thái sau request**, không chỉ mã phản hồi. Một API trả `403` sau khi đã ghi dữ liệu hoặc enqueue job trái quyền vẫn vi phạm complete mediation.

## 17. Đánh giá trước triển khai: kiến trúc API mới có đủ mediation chưa?

Giả sử đội sản phẩm muốn thêm `POST /api/invoices/export`, nhận danh sách hóa đơn và tạo tệp CSV tải qua object storage.

Một review nên đi qua những câu hỏi sau:

1. **Đối tượng:** từng hóa đơn, tập hóa đơn, trường dữ liệu, tệp CSV xuất ra và URL tải là những tài sản riêng nào?
2. **Chủ thể:** người dùng yêu cầu xuất, service tạo job và worker tải dữ liệu là những danh tính nào?
3. **Quyền:** user có `invoice.export` trên từng hóa đơn không? Quyền đọc có được chuyển thành xuất dữ liệu không?
4. **Ngữ cảnh:** tenant, hạn mức số lượng, độ nhạy dữ liệu, thời hạn chia sẻ, approval khi cần được kiểm tra ở đâu?
5. **Điểm thực thi:** HTTP API, worker, query SQL, storage/capability URL có cùng hợp đồng quyền không?
6. **Đường bypass:** có API legacy, GraphQL, cron, tool vận hành hoặc direct object URL nào bỏ kiểm tra không?
7. **Tính nhất quán:** quyền hoặc trạng thái object đổi khi job đang chờ thì xử lý theo chính sách nào?
8. **Fail securely:** thiếu identity, policy timeout, không rõ trạng thái job thì có từ chối an toàn không?
9. **Phòng vệ chiều sâu:** IAM của worker và bucket có bị giới hạn theo nhiệm vụ không? Audit và thời hạn tệp xuất có phù hợp không?
10. **Bằng chứng:** test nào chứng minh không thể xuất object trái quyền, kể cả qua batch, worker, cache và URL cũ?

### Một ADR ngắn

```text
Decision: Export invoices với object-level authorization

Security invariant:
  Không principal nào được xuất hóa đơn hoặc field ngoài phạm vi
  được ủy quyền tại điểm thực thi theo chính sách đã chọn.

Design:
  - API xác thực user và quyền tạo yêu cầu export.
  - Query/job giữ tập object và phạm vi được kiểm soát.
  - Worker xác minh ủy quyền/trạng thái hiệu lực trước khi xuất.
  - Data access chỉ dùng role/scope cần thiết.
  - Object xuất ra nằm ở storage riêng tư; URL tải có scope và TTL.
  - Khi policy không xác minh được, không tạo tệp hoặc phát link.
  - Audit theo actor, job, resource scope và kết quả.

Tests:
  Đúng tenant, sai tenant, mixed batch, role thu hồi,
  timeout policy, URL hết hạn, xuất lặp, nested attachment.
```

Văn bản quyết định phải làm rõ **thời điểm hiệu lực quyền** của tác vụ bất đồng bộ, cơ chế thu hồi và giới hạn nếu dữ liệu đã được xuất thành tệp riêng. Không nên khẳng định “revoke quyền nguồn thì mọi bản xuất đã tải về cũng được thu hồi”; dữ liệu đã rời khỏi hệ thống có thể không thể lấy lại.

## 18. Những sai lầm thường gặp

**“Gateway kiểm tra JWT rồi nên không cần phân quyền ở API.”** JWT hợp lệ không chứng minh quyền trên từng object. Gateway thường không biết owner, tenant hoặc trạng thái tài nguyên.

**“Chỉ cần dùng UUID ngẫu nhiên là không có IDOR.”** ID khó đoán giúp giảm khả năng enumeration nhưng có thể bị lộ. Định danh không phải quyền, trừ khi được thiết kế rõ như bearer capability và bảo vệ tương ứng.

**“Có role admin nên được truy cập mọi object.”** Quyền admin có thể giới hạn theo tenant, dự án, chức năng hoặc mục đích. Không tự mở quyền đọc nội dung của tất cả khách hàng.

**“Đã xác minh parent thì được truy cập mọi child.”** Tài liệu con có thể thuộc parent khác hoặc có ACL nghiêm hơn. Phải kiểm tra quan hệ và policy con.

**“Đã kiểm tra ID đầu tiên thì batch còn lại cũng hợp lệ.”** Bulk operation phải xác minh tất cả object trước tác động, hoặc xử lý từng object theo contract chặt chẽ.

**“Cache `ALLOW` giúp không cần kiểm tra lại.”** Cache không gắn object, action, version hoặc expiry có thể làm tăng phạm vi quyền, đặc biệt sau khi thu hồi.

**“UI không có nút sửa nên user không sửa được.”** Request thủ công, API phụ, worker hoặc SDK vẫn có thể gọi endpoint. Kiểm soát phải có ở backend và các đường dữ liệu.

**“Service nội bộ hoặc job nền luôn đáng tin.”** Danh tính workload và thông điệp có thể bị lạm dụng. Đường nội bộ cần contract ủy quyền đúng nhiệm vụ và hạn chế IAM/DB.

**“Trả 404 là đã xử lý phân quyền.”** Mã lỗi là cách biểu diễn phản hồi; việc ngăn đọc/thay đổi object phải diễn ra trước mọi side effect, không phụ thuộc mã lỗi được chọn.

## 19. Tình huống thực hành

### Tình huống A — Thay ID của hóa đơn

Một người dùng được phép xem hóa đơn `I-100` thử thay URL sang `I-101`. API chỉ kiểm tra token. Hãy mô tả nguyên nhân và các điểm cần bổ sung kiểm tra.

*Gợi ý:* resource ID là đầu vào không đáng tin. Cần tìm object theo scope tenant đã xác minh, kiểm tra `invoice.read` trên object, giới hạn field và kiểm thử đường tải/export liên quan.

### Tình huống B — Quyền trên thư mục và tệp

User có quyền đọc folder `F1`. API nhận cả `folderId` và `fileId` nhưng kiểm tra quyền trên folder rồi lấy file chỉ theo ID.

*Gợi ý:* xác minh file thuộc đúng folder, owner/tenant và ACL của file; không dùng quyền ở một parent hợp lệ để đọc file ở parent khác.

### Tình huống C — Phê duyệt giao dịch

Nhân viên có role `approver` và thuộc tenant A. Họ gọi API duyệt yêu cầu của tenant B hoặc yêu cầu do chính mình tạo.

*Gợi ý:* kiểm tra action theo object, hạn mức, tenant, trạng thái, điều kiện separation of duties và tính nhất quán khi phê duyệt; không chỉ role.

### Tình huống D — Xuất dữ liệu theo danh sách

API nhận 100 ID hóa đơn, trong đó 99 thuộc tenant A và một thuộc tenant B. Service chỉ kiểm tra hóa đơn đầu tiên rồi ghi CSV vào bucket chia sẻ.

*Gợi ý:* bảo vệ ở cả bước chọn object, job nền, query, tạo bản xuất và phát URL. Chọn contract all-or-nothing hoặc per-item rõ ràng, không tiết lộ object trái quyền.

### Tình huống E — Cache tồn tại sau thu hồi

Quản trị viên thu hồi quyền `project.read` của A, nhưng A vẫn tải được tài liệu từ CDN theo URL cache cũ.

*Gợi ý:* xác định loại cache, cache key, TTL, signed URL và khả năng thu hồi. Quyền truy cập bản sao phải nằm trong chính sách vòng đời dữ liệu.

### Tình huống F — RLS ở database

Một ứng dụng đã có RLS theo `app.tenant_id`. Developer dùng quyền DB admin để chạy background worker và cho phép worker tự lấy tenant từ message chưa xác minh.

*Gợi ý:* kiểm tra DB role có thể bypass RLS không, nguồn tenant context có đáng tin không và worker có quyền theo đúng nhiệm vụ không. RLS không tự thay thế authorization nghiệp vụ.

## 20. Checklist rà soát complete mediation

1. Tất cả object cần bảo vệ đã được nhận diện, kể cả attachment, bản xuất, cache, index và object storage chưa?
2. Mỗi action **read/list/create/update/delete/share/approve/export** có chính sách riêng khi cần không?
3. API có phân biệt danh tính đã xác thực với quyền trên **một object cụ thể** không?
4. Tenant, owner, project, parent và trạng thái object có được lấy từ nguồn đáng tin không?
5. Query và policy có từ chối object sai tenant hoặc sai quan hệ ngay cả khi attacker biết ID không?
6. Nested resource có kiểm tra thuộc đúng parent và có ACL riêng không?
7. List/search và count/snippet có thể tiết lộ object ngoài quyền không?
8. Batch API có kiểm tra mọi object và xác định rõ hành vi atomic/partial không?
9. Khi quyền hoặc trạng thái đổi giữa kiểm tra và ghi, có transaction/version/kiểm tra lại phù hợp không?
10. Cache kết quả authorization có gắn đúng principal, action, object, policy version và thời hạn hiệu lực không?
11. Worker, GraphQL, admin tool, queue, direct storage, CDN và export có đường bypass không?
12. DB/IAM/role của workload có được giới hạn để giảm hậu quả khi service mắc lỗi không?
13. Khi policy lỗi, thiếu context hoặc quyền bị thu hồi, hệ thống có **không cấp thêm quyền** không?
14. Log audit có đủ actor, action, resource, decision và mã tương quan mà không lộ token/dữ liệu nhạy cảm không?
15. Kiểm thử đã bao phủ object của người khác, tenant khác, nested/bulk, đồng thời, cache và job bất đồng bộ chưa?
16. Với thao tác bị từ chối, test có xác minh **không xảy ra side effect** ở DB, queue, storage và hệ thống ngoài không?

## Ghi nhớ

- **Complete mediation:** mọi đường truy cập đối tượng cần giữ hiệu lực của quyết định kiểm soát quyền; không dùng quyền từ lần trước cho object/action/ngữ cảnh khác.
- **BOLA/IDOR:** người dùng hợp lệ vẫn có thể đọc hoặc sửa object trái phép nếu server chỉ tin ID hoặc token đăng nhập mà không kiểm tra quyền theo object.
- **Object-level authorization** cần đánh giá **principal + action + resource + context** từ nguồn đáng tin, và chỉ tiếp tục khi quyết định là `ALLOW`.
- Phải bảo vệ không chỉ detail API, mà cả **list, nested object, bulk, GraphQL, worker, cache, CDN, export và storage**.
- Kết hợp **đặc quyền tối thiểu, mặc định từ chối, transaction/kiểm tra trạng thái và data-layer defense** để ngăn lỗ hổng và giới hạn thiệt hại.

Khi review một tính năng mới, hãy hỏi: **“Nếu một người dùng đã đăng nhập thay ID bằng ID của bất kỳ object nào khác, hoặc đi qua một API/worker khác, hệ thống sẽ chứng minh quyền trên đúng object đó ở đâu?”** Câu trả lời phải chỉ ra **điểm thực thi và bằng chứng kiểm thử**, không dừng ở câu “đã có middleware đăng nhập”.
