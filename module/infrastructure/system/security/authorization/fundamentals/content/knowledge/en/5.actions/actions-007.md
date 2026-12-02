# Export action: phân quyền cho hành động xuất dữ liệu

Trong một ứng dụng quản lý tài liệu, một nhân viên có thể được phép **xem** từng tài liệu khi làm việc, nhưng chưa chắc được phép **xuất toàn bộ tài liệu ra CSV hoặc ZIP**. Một thao tác export có thể chuyển hàng nghìn bản ghi và các trường nhạy cảm ra khỏi phạm vi giao diện thường ngày, tạo file có thể tải lại hoặc chia sẻ tiếp. Vì vậy, export cần được mô hình hóa như một **action nghiệp vụ được phân quyền riêng**, có đối tượng, phạm vi dữ liệu và vòng đời thực thi rõ ràng.

Bài thuộc chương **Action (bổ sung 2)** của module `SECURITY_AUTHORIZATION_FUNDAMENTALS`. Chúng ta sử dụng mô hình **subject – action – resource – context** để thiết kế quyền export; phân biệt authentication với authorization; kết hợp RBAC, ABAC, quyền theo đối tượng và tenant; đồng thời thực thi chính sách, quản lý file kết quả, kiểm toán và kiểm thử tại server.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích vì sao `document:export` khác `document:read`, `document:list` và `document:download`.
- Xác định chủ thể, action, tập tài nguyên và ngữ cảnh khi một request yêu cầu export.
- Kết hợp quyền gọi chức năng với **row-level, object-level và field-level authorization** để giới hạn kết quả.
- Thiết kế API export đồng bộ hoặc bất đồng bộ, bảo vệ cả thao tác **tạo job**, **thực thi job**, **xem trạng thái** và **tải file**.
- Ngăn truy cập chéo tenant, vượt phạm vi bộ lọc, IDOR/BOLA, quyền bị thu hồi, rò dữ liệu qua file tạm và những lỗ hổng định dạng xuất.
- Xây dựng kiểm thử có thể chứng minh dữ liệu đã xuất chỉ nằm trong phạm vi mà chủ thể thực sự được phép nhận.

## 2. Export action là gì?

**Export action** là hành động lấy một tập tài nguyên, chọn hoặc biến đổi dữ liệu rồi tạo đầu ra có thể chuyển ra ngoài hệ thống: CSV, JSON, XLSX, PDF, ZIP, báo cáo định kỳ hoặc file đưa sang dịch vụ tích hợp. Hành động này thường bao gồm ít nhất ba khả năng: **đọc dữ liệu nguồn**, **đóng gói dữ liệu theo định dạng**, và **phát hành kết quả** cho một chủ thể hoặc đích nhận cụ thể.

| Action | Tác dụng | Câu hỏi phân quyền trọng tâm |
| --- | --- | --- |
| `document:read` | Xem một tài liệu | Actor được xem **đối tượng này** không? |
| `document:list` | Liệt kê các đối tượng | Tập kết quả nào được phép hiển thị? |
| `document:download` | Tải nội dung một tài liệu | Actor được nhận **file gốc hoặc bản dựng** của tài liệu này không? |
| `document:export` | Tổng hợp nhiều tài liệu hoặc trường dữ liệu thành file xuất | Actor được **xuất tập dữ liệu nào, cột nào, theo định dạng nào**? |
| `export:download` | Lấy file export đã tạo | Actor có quyền nhận **đúng artifact/job** này tại thời điểm tải không? |
| `export:share` | Chia sẻ kết quả cho người khác hoặc đích ngoài hệ thống | Actor được phép phát hành dữ liệu cho **đối tượng nhận** đó không? |

Đây là các tên quyền minh họa; ứng dụng có thể đặt tên khác nhưng nên thống nhất trong policy và mã. Không nên suy ra `document:export` chỉ từ HTTP method hoặc từ việc UI đang hiển thị nút **Export**.

### Vì sao quyền đọc không tự động là quyền export?

Export làm tăng quy mô và khả năng lưu chuyển dữ liệu. Có ít nhất bốn khác biệt:

1. **Số lượng:** một request export có thể thu thập hàng nghìn đối tượng, trong khi màn hình xem chỉ tải từng trang.
2. **Độ chi tiết:** file xuất có thể gồm trường ẩn trên UI, dữ liệu nhạy cảm hoặc cột phụ dùng cho phân tích.
3. **Tính bền vững:** file vẫn có thể tồn tại sau khi user đóng phiên, thay đổi role hoặc tài liệu gốc bị thu hồi quyền.
4. **Khả năng chuyển giao:** file có thể gửi đi, đính kèm, nhập vào bảng tính hoặc tải xuống nhiều lần.

Vì thế, chính sách tốt thường yêu cầu **cả quyền thực hiện action export lẫn quyền đọc từng tài nguyên/trường được đưa vào kết quả**. Quyền export không cấp phép vượt qua ranh giới object-level authorization.

## 3. Subject – action – resource – context của một request export

Giả sử client gửi:

```http
POST /api/tenants/tenant-A/exports
Authorization: Bearer <access-token>
Content-Type: application/json

{
  "resourceType": "document",
  "projectId": "project-7",
  "format": "csv",
  "columns": ["id", "title", "status", "ownerEmail"],
  "filters": {
    "status": ["PUBLISHED"],
    "createdAfter": "2026-01-01"
  }
}
```

Các thành phần dùng để quyết định:

| Thành phần | Giá trị minh họa | Nguồn đáng tin cậy |
| --- | --- | --- |
| **Subject** | `user-17`, tenant principal `tp-A-17`, role `analyst` | Session/token đã xác thực và membership được server kiểm chứng |
| **Action** | `document:export` | Route và chức năng nghiệp vụ do server định nghĩa |
| **Resource** | Tập tài liệu thuộc `project-7`, tenant A | Truy vấn và quan hệ project/document trong database |
| **Context** | Tenant đích, loại dữ liệu, nhãn bảo mật, format, thời điểm, chính sách tổ chức | Request đã validate **kết hợp** thuộc tính từ nguồn tin cậy |
| **Output artifact** | File CSV và export job | Server tạo; cũng là tài nguyên cần phân quyền riêng |

`tenant-A`, `project-7`, `columns` và `filters` trong request là **yêu cầu của client**, không phải bằng chứng rằng chủ thể được phép xuất tất cả dữ liệu tương ứng. Server phải dùng chúng như điều kiện **thu hẹp** phạm vi đã được cấp, không như giấy phép mở rộng.

Một mô hình quyết định:

```text
ALLOW export(request) chỉ khi:
  actor đã xác thực;
  actor có tenant principal active trong tenant đích;
  role/grant cho phép action document:export;
  project và các đối tượng liên quan thuộc đúng tenant;
  dữ liệu thực tế thỏa policy read/export theo từng object;
  từng cột dữ liệu được policy cho phép phát hành;
  các giới hạn context (classification, mục đích, quota...) hợp lệ;
  các obligation bắt buộc trước khi phát hành được hoàn tất.
Nếu một điều kiện bắt buộc không thỏa: DENY hoặc thu hẹp kết quả
theo hợp đồng export đã công bố.
```

**Thiết kế rõ ngữ nghĩa “xuất một phần”:** một số sản phẩm xuất **chỉ các bản ghi mà user được phép xem**; sản phẩm khác từ chối nếu tập yêu cầu bao gồm bản ghi ngoài quyền. Cả hai cách đều có thể hợp lệ nếu policy và thông báo nhất quán. Không được âm thầm làm lộ các bản ghi bị cấm. Nếu filter chỉ đến một project mà actor không được phép biết tồn tại, nên từ chối/ẩn sự tồn tại thay vì trả chi tiết về project.

## 4. Các lớp kiểm soát quyền cho export

| Lớp | Điều kiện minh họa | Lỗi nếu bỏ qua |
| --- | --- | --- |
| **Authentication** | Token/session còn hợp lệ | Người chưa xác thực tạo job xuất dữ liệu |
| **Function-level RBAC** | `analyst` có `document:export`, `viewer` không có | User gọi trực tiếp endpoint export dù UI đã ẩn nút |
| **Tenant boundary** | User thuộc tenant A; query chỉ lấy tài liệu thuộc A | Export dữ liệu tenant khác bằng cách đổi `tenantId` |
| **Object-/row-level** | Project được tham gia, tài liệu có owner/ACL cho phép | Xuất tài liệu private của đồng nghiệp |
| **ABAC** | `classification != RESTRICTED`, `status=PUBLISHED` nếu policy quy định | Export dữ liệu mật hoặc bản nháp ngoài phạm vi |
| **Field-level** | `analyst` chỉ được xuất các cột không nhạy cảm | File có `ownerEmail`, định danh cá nhân dù UI không hiển thị |
| **Export limits** | Giới hạn số dòng, dung lượng, tần suất, định dạng | Trích xuất ồ ạt hoặc làm cạn tài nguyên xử lý |
| **Artifact-level** | Chỉ người được cấp quyền xem job/file tương ứng | Đoán `exportId` để tải file của người khác |

**Defense in depth:** API có thể xác minh quyền tạo export; service áp dụng chính sách nghiệp vụ; repository/SQL lọc bản ghi; serializer chọn các cột được phép; object storage bảo vệ file phát hành. Kiểm tra ở gateway hoặc trên frontend không thay thế các lớp này.

### RBAC, ABAC và quyền theo đối tượng phối hợp

Ví dụ một policy:

- `analyst` trong tenant A được gọi `document:export` với định dạng CSV.
- Chỉ tài liệu thuộc **project mà analyst đang có quyền đọc**, với `state=PUBLISHED` và `classification=INTERNAL`, mới được xuất.
- `id`, `title`, `status` được phép xuất; `ownerEmail` và `personalPhone` cần một quyền khác hoặc phải được loại bỏ.
- `admin` tenant A có thể có phạm vi rộng hơn theo chính sách, nhưng không tự động được truy cập tenant B.

Một file export hợp lệ là **giao** của các tập sau:

```text
ExportRows =
  RequestedRows
  ∩ TenantAuthorizedRows
  ∩ ObjectAuthorizedRows
  ∩ AttributeAuthorizedRows

ExportColumns =
  RequestedColumns
  ∩ FieldAuthorizedColumns
```

Đồng thời, action `document:export` phải được cấp độc lập. Nếu người gọi yêu cầu một cột bị cấm, API có thể từ chối request với lỗi đã chuẩn hóa hoặc bỏ cột theo hợp đồng đã công bố; **không tự xuất toàn bộ entity rồi mong phía client loại bỏ**.

## 5. Vòng đời export: từ request đến file tải xuống

Export nhỏ có thể trả file ngay, nhưng export lớn thường chạy thành **job bất đồng bộ**. Khi đó, kết quả không còn gói trong một request HTTP: quyền phải được bảo vệ xuyên suốt vòng đời job và artifact.

```mermaid
flowchart TD
    A["Client yêu cầu export"] --> B["Authentication + resolve tenant principal"]
    B --> C{"Có quyền document:export?"}
    C -- "Không" --> X["Deny; audit phù hợp"]
    C -- "Có" --> D["Validate format, filters, columns, quota"]
    D --> E["Tạo job QUEUED trong đúng tenant"]
    E --> F["Worker nhận job bằng service identity"]
    F --> G{"Kiểm tra lại quyền và policy?"}
    G -- "Không" --> Y["Cancel/deny; không phát dữ liệu"]
    G -- "Có" --> H["Truy vấn theo tenant + object/ABAC scope"]
    H --> I["Project đúng các field được phép; tạo file riêng tư"]
    I --> J["Lưu artifact với expiry và audit"]
    J --> K{"User yêu cầu download và còn quyền?"}
    K -- "Không" --> Y
    K -- "Có" --> L["Phát file qua endpoint bảo vệ hoặc URL ngắn hạn"]
```

### Bước 1 — Tạo yêu cầu

API xác thực actor và resolve tenant principal đang hoạt động. Sau đó kiểm tra action export, quyền với phạm vi được chọn, schema đầu vào và quota. Một request có thể nhận:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json

{
  "exportId": "exp-104",
  "status": "QUEUED"
}
```

`202 Accepted` cho biết job **đã được nhận**, chưa có nghĩa file được tạo thành công hoặc đã hoàn tất toàn bộ nghĩa vụ bảo mật. Endpoint nên trả ID khó đoán, nhưng **ID khó đoán không thay thế authorization**.

### Bước 2 — Worker xử lý

Worker sử dụng một **service identity** có quyền tối thiểu để lấy job và tạo artifact. Nó phải được gắn tenant và subject đã yêu cầu, đọc chính sách còn hiệu lực và áp dụng kiểm tra đối tượng/field. Không mặc định rằng mọi công việc trong queue đều an toàn chỉ vì API đã kiểm tra lúc enqueue.

### Bước 3 — Lưu file xuất

File cần lưu ở **private storage** với tenant/job binding, phân quyền truy cập, mã hóa phù hợp, TTL và chính sách xóa. Tránh ghi file vào thư mục web công khai hoặc đặt đường dẫn dự đoán được. Filename, metadata và object key không nên tiết lộ nội dung nhạy cảm.

### Bước 4 — Xem trạng thái và tải file

`GET /api/tenants/:tenantId/exports/:exportId` và endpoint tải file là **hai bề mặt phân quyền riêng**. Server phải kiểm tra user thuộc tenant, có quyền xem job này (ví dụ là requester hoặc export admin) và còn được phép nhận nội dung artifact. Sau kiểm tra, có thể stream qua server hoặc phát URL ký với thời hạn ngắn. **URL ký còn hiệu lực có thể tiếp tục được sử dụng độc lập với session**, vì vậy phải lựa chọn TTL và cơ chế thu hồi phù hợp mức độ nhạy cảm; không giả định đóng session tự thu hồi mọi URL đã phát hành.

### Bước 5 — Hết hạn và dọn dẹp

Job/artifact đi qua các trạng thái như `QUEUED`, `RUNNING`, `COMPLETED`, `FAILED`, `CANCELLED`, `EXPIRED`. Các thay đổi cần idempotent, có audit và được xử lý khi retry. Khi artifact hết hạn, việc đã có quyền tạo job trước đó không làm file tồn tại vĩnh viễn.

## 6. Lọc ngay trong truy vấn dữ liệu

Một lỗi thường gặp: kiểm tra `document:export` đúng rồi chạy:

```sql
-- SAI: lấy toàn bộ dữ liệu thuộc tenant, bỏ qua quyền object/field.
SELECT *
FROM documents
WHERE tenant_id = :tenant_id;
```

Nếu `analyst` chỉ được xuất tài liệu đã xuất bản trong các project mà họ tham gia, truy vấn phải giới hạn đúng điều kiện. Ví dụ giả định bảng `project_memberships` lưu quyền project đang hoạt động và tài liệu có `visibility=TENANT` hoặc do principal sở hữu:

```sql
SELECT
    d.id,
    d.title,
    d.status
FROM documents AS d
WHERE d.tenant_id = :tenant_id
  AND d.deleted_at IS NULL
  AND d.status = 'PUBLISHED'
  AND d.classification = 'INTERNAL'
  AND (
    :requested_project_id IS NULL
    OR d.project_id = :requested_project_id
  )
  AND EXISTS (
    SELECT 1
    FROM project_memberships AS m
    WHERE m.tenant_id = d.tenant_id
      AND m.project_id = d.project_id
      AND m.principal_id = :principal_id
      AND m.status = 'active'
      AND m.can_read = TRUE
  )
  AND (
    d.visibility = 'TENANT'
    OR d.owner_principal_id = :principal_id
  )
ORDER BY d.id;
```

Đây là truy vấn **minh họa một chính sách cụ thể**, không phải cách diễn đạt đủ mọi ACL hoặc ABAC. Trước khi chạy, server phải xác minh `principal_id` thuộc đúng tenant và có action `document:export`. Nếu hệ thống có nhóm, chia sẻ trực tiếp, rule theo nhãn dữ liệu hoặc quyền cấp hàng, chúng phải được áp dụng trong phạm vi dữ liệu xuất.

Các nguyên tắc quan trọng:

1. **Gắn tenant vào mỗi quan hệ liên quan** khi truy vấn; không ghép project của A với document của B chỉ vì ID trùng.
2. **Kết hợp filter của client bằng AND** với phạm vi được cấp, không dùng filter để vô tình nới điều kiện authorization bằng OR.
3. **Chỉ chọn trường được phép**, tránh `SELECT *` rồi serialize toàn bộ bản ghi.
4. **Stream/chunk dữ liệu theo điều kiện quyền** đối với tập lớn; không tải mọi dữ liệu vào bộ nhớ rồi mới lọc bằng frontend.
5. **Bảo vệ cả metadata** như row count, tên file, tên project, nội dung error và tiến độ nếu chúng có thể làm lộ tài nguyên.

Với chính sách phức tạp, có thể dùng query builder được kiểm chứng, Row Level Security hoặc policy engine. Nhưng phải xác định rõ phần nào tạo **decision**, phần nào tạo **data-filter predicate**, và cách bảo đảm hai phần tương đương khi policy thay đổi. Không được chấp nhận một chuỗi `WHERE` tùy ý từ client.

## 7. Thiết kế API và thực thi ở server

Ví dụ dưới đây dùng TypeScript giả lập. Các interface `repository`, `queue`, `storage` và `policy` biểu diễn hợp đồng cần triển khai, không phải API mặc định của thư viện.

### Tạo export job

```ts
type ExportFormat = "csv" | "json";
type ExportColumn = "id" | "title" | "status" | "ownerEmail";

type ExportRequest = {
  format: ExportFormat;
  projectId?: string;
  columns: ExportColumn[];
  filters: { status?: "PUBLISHED"; createdAfter?: string };
};

async function createDocumentExport(req: Request, res: Response) {
  const actor = requireAuthenticatedActor(req); // 401 nếu cần
  const tenantId = parseTenantId(req.params.tenantId);
  const principal = await principals.findActiveInTenant({
    actorId: actor.id,
    tenantId
  });

  if (!principal ||
      !policy.can(principal, "document:export", { tenantId })) {
    throw new ForbiddenError();
  }

  // Runtime schema validation: format, cột, bộ lọc, kích thước yêu cầu.
  const input: ExportRequest = validateExportRequest(req.body);
  if (input.projectId &&
      !await policy.canReadProject(principal, tenantId, input.projectId)) {
    throw new NotFoundError(); // Nếu cần ẩn sự tồn tại project
  }

  const allowedColumns = policy.allowedExportColumns(principal, tenantId);
  if (!input.columns.every(column => allowedColumns.includes(column))) {
    throw new ForbiddenError("EXPORT_COLUMN_NOT_ALLOWED");
  }
  await quotas.assertCanStartExport(principal, tenantId, input);

  const job = await exportJobs.create({
    tenantId,
    requestedByActorId: actor.id,
    requestedByPrincipalId: principal.id,
    resourceType: "document",
    filters: input.filters,
    projectId: input.projectId,
    columns: input.columns,
    format: input.format,
    status: "QUEUED"
  });
  await queue.enqueueDurably({ exportJobId: job.id, tenantId });

  return res.status(202).json({ exportId: job.id, status: "QUEUED" });
}
```

**Lưu ý về tính nhất quán của enqueue:** nếu tạo job trong database rồi gửi message sang queue độc lập, phải xử lý trường hợp DB commit nhưng queue thất bại. Có thể lưu sự kiện vào **transactional outbox** trong cùng transaction tạo job, sau đó chuyển sang queue theo cơ chế retry. Trong ví dụ, `enqueueDurably` biểu diễn nhu cầu bảo đảm này; triển khai thực tế không được giả định hai hệ thống tự có transaction chung.

### Worker tạo artifact

```ts
async function generateExport(exportJobId: string, tenantId: string) {
  const job = await exportJobs.lockForProcessing({ exportJobId, tenantId });
  if (!job || job.status !== "QUEUED") return; // Idempotent handling

  const principal = await principals.findActiveInTenant({
    actorId: job.requestedByActorId,
    tenantId: job.tenantId
  });

  if (!principal ||
      principal.id !== job.requestedByPrincipalId ||
      !policy.can(principal, "document:export", { tenantId: job.tenantId })) {
    await exportJobs.cancel(job.id, "REQUESTER_ACCESS_REVOKED");
    return;
  }

  if (job.projectId &&
      !await policy.canReadProject(principal, job.tenantId, job.projectId)) {
    await exportJobs.cancel(job.id, "PROJECT_ACCESS_REVOKED");
    return;
  }

  const allowedColumns = policy.allowedExportColumns(principal, job.tenantId);
  if (!job.columns.every(c => allowedColumns.includes(c))) {
    await exportJobs.cancel(job.id, "FIELD_ACCESS_REVOKED");
    return;
  }

  // Truy vấn nguồn luôn gắn tenant, principal và bộ lọc do server xử lý.
  const rows = repository.streamExportableDocuments({
    tenantId: job.tenantId,
    principalId: principal.id,
    projectId: job.projectId,
    filters: job.filters
  });

  // Bộ dựng file chỉ cho phép các cột đã được xác nhận.
  // Writer xử lý CSV injection/escaping, giới hạn byte và số dòng.
  const output = await exportWriter.renderPrivate(rows, {
    columns: job.columns,
    format: job.format,
    maxRows: 50_000,
    maxBytes: 50_000_000
  });

  // Nếu chính sách yêu cầu quyền còn hiệu lực trước khi phát hành,
  // kiểm tra lại và chỉ phát artifact khi đủ điều kiện.
  await releasePolicy.assertStillAuthorized(job);
  await artifactStore.putPrivate({
    tenantId: job.tenantId,
    exportJobId: job.id,
    content: output,
    expiresInSeconds: 3_600
  });
  await exportJobs.markCompleted(job.id);
}
```

Mã mô tả ý tưởng, **chưa phải thuật toán transaction đầy đủ**. Cần giải quyết việc worker crash sau `putPrivate` nhưng trước `markCompleted`, việc quyền thay đổi giữa lần kiểm tra cuối và phát file, duplicate message và giới hạn tài nguyên trong quá trình stream. Trong hệ thống thực, thường dùng state machine job có fencing/lease, idempotency key, private temporary object, thao tác publish có điều kiện và job cleanup để tránh orphan artifact.

Quan trọng nhất, `streamExportableDocuments` phải thực thi **policy đọc theo từng hàng** bằng predicate đáng tin cậy hoặc bằng bộ lọc đã được kiểm thử. Nếu chỉ nhận một `principalId` nhưng repository không thực sự lọc ACL/tenant/ABAC, worker vẫn có thể xuất sai. Việc job đã được tạo bởi user có quyền export không thay thế quyết định trên từng tài nguyên.

### Xem trạng thái và tải xuống

Một handler tải file cần bảo vệ **job như một resource**:

```ts
async function downloadExport(req: Request, res: Response) {
  const actor = requireAuthenticatedActor(req);
  const tenantId = parseTenantId(req.params.tenantId);
  const exportId = parseExportId(req.params.exportId);

  const principal = await principals.findActiveInTenant({
    actorId: actor.id,
    tenantId
  });
  if (!principal) throw new ForbiddenError();

  const job = await exportJobs.findOne({ id: exportId, tenantId });
  if (!job) throw new NotFoundError();

  const ownsJob = job.requestedByActorId === actor.id;
  const isExportAdmin = policy.can(principal, "export:manage", job);
  if (!ownsJob && !isExportAdmin) throw new NotFoundError();

  // Quyền nhận artifact được kiểm tra tại thời điểm download.
  if (!policy.can(principal, "export:download", job)) {
    throw new ForbiddenError();
  }
  if (job.status === "EXPIRED") throw new GoneError(); // 410
  if (job.status !== "COMPLETED") throw new ConflictError(); // 409

  await audit.recordExportDownload({ actorId: actor.id, tenantId, exportId });
  return artifactStore.streamAuthorizedArtifact(res, {
    tenantId,
    exportJobId: job.id
  });
}
```

Các thao tác `recordExportDownload` và `streamAuthorizedArtifact` phải tuân thủ **obligation bắt buộc** và xử lý lỗi theo chính sách. Nếu cần audit bền vững **trước** khi phát hành, không được dùng fire-and-forget. Tương tự, khi dùng signed URL phải bảo vệ việc cấp URL, giới hạn TTL/phạm vi và hiểu rằng URL bị chia sẻ có thể được dùng trong thời gian hiệu lực.

## 8. Job được tạo khi có quyền, nhưng quyền thay đổi sau đó

Đối với export bất đồng bộ, phải xác định rõ **thời điểm chính sách được kiểm tra**. Có ba mốc thường thấy:

| Thời điểm | Điều cần kiểm tra | Rủi ro nếu bỏ qua |
| --- | --- | --- |
| **Lúc tạo job** | Authentication, tenant, action, filters, columns, quota | Actor không đủ quyền vẫn tạo được job |
| **Lúc worker đọc dữ liệu** | Membership/role hiện hành, phạm vi object/field, dữ liệu và policy tại thời điểm xử lý | Role đã bị thu hồi nhưng worker vẫn xuất |
| **Lúc phát/tải artifact** | Quyền trên job, trạng thái và thời hạn artifact, chính sách cấp quyền download | File tạo trước đây tiếp tục bị tải sau khi thu hồi quyền |

Ví dụ: user yêu cầu xuất lúc 09:00, bị thu hồi `document:export` lúc 09:02, job bắt đầu lúc 09:05. Nếu hợp đồng bảo mật yêu cầu quyền phải còn hiệu lực khi xử lý, worker cần hủy job. Đối với artifact đã tạo lúc 09:01, endpoint download có thể phải chặn yêu cầu mới sau khi quyền bị thu hồi.

Có hai lựa chọn chính sách phổ biến:

- **Kiểm tra quyền hiện hành khi sử dụng:** bảo vệ tốt hơn trước thu hồi quyền nhưng cần truy vấn lại và xử lý hủy/sửa job đang chạy.
- **Snapshot quyền tại thời điểm được duyệt:** đôi khi phù hợp báo cáo có kiểm soát, nhưng phải có thời hạn, phạm vi rõ ràng và được chấp thuận theo yêu cầu nghiệp vụ; không nên dùng ngầm định để bỏ qua thu hồi quyền.

Dù chọn cách nào, **dữ liệu đã tải xuống không thể được thu hồi bằng việc hủy token hoặc xóa file trên server**. Do đó cần giới hạn phạm vi export, thời gian lưu artifact, số lượt tải, định dạng và kênh chia sẻ trước khi phát hành.

## 9. Bảo vệ file xuất và các kênh phát hành

File kết quả là **tài nguyên mới**, có thể chứa dữ liệu của nhiều tài nguyên gốc. Khi thiết kế:

1. **Private-by-default:** object storage/container không public; đường dẫn hoặc bucket/object key không tạo quyền xem.
2. **Tenant-aware binding:** metadata/job và object key được ràng buộc tenant; kiểm tra cả tenant và export ID trước khi tải.
3. **Người nhận cụ thể:** job có requester/owner hoặc ACL; không mặc định bất kỳ member nào của tenant cũng được tải mọi file export.
4. **Hết hạn và dọn dẹp:** TTL file, chính sách retention và xử lý artifact bị orphan sau khi job lỗi/hủy.
5. **Mã hóa và truyền an toàn:** dùng TLS, mã hóa lưu trữ và quản lý khóa phù hợp phân loại dữ liệu.
6. **Giới hạn tác động:** rate limit, quota, giới hạn số bản ghi/dung lượng, timeout, kiểm soát truy cập hàng loạt.
7. **Không tiết lộ dữ liệu qua metadata:** response, tên file, object key, nội dung lỗi, logs và metrics không vô tình chứa PII/secret.

Nếu export tới email, webhook, SFTP hoặc cloud storage ngoài hệ thống, **đích nhận cũng phải được phân quyền**. Đừng cho user tùy ý truyền URL và để service có quyền mạng rộng gửi dữ liệu đến đó. Hệ thống cần danh sách đích được chấp thuận, xác minh ownership/tenant, kiểm soát truyền tải và chống các rủi ro như SSRF nếu cho cấu hình endpoint mạng.

### CSV và spreadsheet formula injection

Export CSV thường có dữ liệu nhập từ người dùng như tên tài liệu, ghi chú hoặc mã tham chiếu. Nếu một giá trị bắt đầu bằng các ký tự như `=`, `+`, `-` hoặc `@`, một số phần mềm bảng tính có thể xử lý thành **công thức** khi mở file. Việc quote CSV đúng cú pháp chỉ giải quyết separator/dấu nháy; **không tự động vô hiệu hóa công thức**.

Biện pháp:

- Dùng bộ xuất có xử lý **formula injection** theo định dạng và ứng dụng đích; đưa chuỗi không đáng tin cậy vào kiểu dữ liệu văn bản.
- Với CSV, cần xử lý cả ký tự điều khiển/khoảng trắng đầu chuỗi, ký tự phân tách và cách phần mềm bảng tính diễn giải ô. Một phương pháp như thêm dấu nháy đơn trước chuỗi nghi ngờ chỉ phù hợp khi đã kiểm thử với ứng dụng đích; không có một mẹo đơn lẻ bảo đảm mọi chương trình đều xử lý giống nhau.
- Escape đúng dấu nháy kép, dấu phẩy, xuống dòng và chuẩn mã hóa; kiểm thử bằng Excel/LibreOffice hoặc ứng dụng mà tổ chức sử dụng.
- Nếu export ZIP chứa attachment, chuẩn hóa tên entry và chặn đường dẫn tuyệt đối, `..` hoặc nội dung được dùng làm file path không an toàn.

Đây là **kiểm soát an toàn định dạng** bổ sung cho authorization. File có nội dung không thực thi công thức vẫn có thể vi phạm phân quyền nếu chứa bản ghi của tenant khác.

## 10. Audit và obligation của Export action

Đối với dữ liệu quan trọng, policy có thể yêu cầu obligation như ghi audit bền vững, áp dụng redaction, watermark file PDF, gắn nhãn dữ liệu hoặc xác nhận mục đích export. PEP phải thực hiện những nghĩa vụ bắt buộc trước thời điểm phát hành theo hợp đồng; không thể coi `PERMIT` là hoàn thành nếu còn nghĩa vụ bảo vệ chưa được thực thi.

Những sự kiện audit hữu ích:

| Event | Dữ liệu nên ghi | Mục đích |
| --- | --- | --- |
| `export_requested` | actor, tenant principal, tenant, action, filter scope đã chuẩn hóa, policy version, decision | Biết ai yêu cầu tập dữ liệu nào |
| `export_denied` | actor, tenant, reason code nội bộ, correlation ID | Điều tra và phát hiện hành vi dò quét |
| `export_started` | job ID, worker identity, tenant, thời điểm | Theo dõi worker và job |
| `export_completed` | job ID, số dòng, số byte, classification, expiry | Chứng minh phạm vi dữ liệu thực tế được phát hành |
| `export_downloaded` | actor tải, job ID, tenant, thời điểm, kết quả | Truy vết ai nhận file |
| `export_cancelled_or_expired` | job ID, nguyên nhân, trạng thái dọn dẹp | Bảo đảm vòng đời file được quản lý |

Không ghi token, signed URL, nội dung toàn bộ tài liệu, dữ liệu riêng tư hoặc CSV thô vào log. Trường `filters` có thể chứa dữ liệu nhạy cảm; chỉ ghi bản đã chuẩn hóa/redacted theo chính sách. Một export hoàn thành phải có **liên kết kiểm toán giữa request → job → artifact → download**, và các hệ thống logging/observability cần phân quyền đọc tương ứng.

## 11. Các lỗ hổng thường gặp

| Lỗ hổng | Kịch bản | Biện pháp chính |
| --- | --- | --- |
| **BFLA: thiếu quyền chức năng** | `viewer` gọi `/exports` dù không có nút Export | Server kiểm tra action `document:export` |
| **BOLA/IDOR trên dữ liệu nguồn** | Truyền `projectId`/`documentId` của người khác | Project/object authorization và filter theo tenant tại DB |
| **BOLA/IDOR trên job** | Đoán `exportId` rồi tải file user khác | Phân quyền riêng trên export job/artifact |
| **Vượt tenant** | Đổi tenant trong URL nhưng queue/storage dùng tenant của request một cách mù quáng | Tenant principal, binding nhất quán ở job/query/storage |
| **Field overexposure** | File chứa email hoặc định danh không được phép | Field allowlist và serializer theo policy |
| **Mass export ngoài dự kiến** | Export hàng triệu bản ghi không giới hạn | Quota, rate limit, giới hạn phạm vi/rows/bytes |
| **Stale privileges** | Export job chạy sau khi quyền bị thu hồi | Kiểm tra lại ở worker và thời điểm phát hành |
| **Public artifact / URL quá dài hạn** | Link file xuất bị chia sẻ hoặc index | Private storage, URL ngắn hạn, kiểm soát phát hành |
| **Insecure CSV/ZIP** | Công thức trong CSV hoặc file path không an toàn trong ZIP | Writer an toàn, validate/escape, kiểm thử định dạng |
| **Confused deputy** | Service có quyền rộng xuất dữ liệu thay user không được cấp phép | Phân biệt actor, service identity và delegated scope |
| **Audit bị bỏ qua** | File được phát nhưng event bắt buộc không được lưu | Thực thi obligation, outbox/transaction theo hợp đồng |
| **Rò qua metadata** | `rowCount`, tên job, lỗi cho biết tài liệu không được xem | Bảo vệ metadata giống tài nguyên nhạy cảm |

## 12. Kiểm thử Export action

Thiết lập dữ liệu:

- Tenant A: Lan là `analyst` có `document:export` và quyền đọc `project-A1`; Minh là `viewer` không có quyền export; Hòa là `admin`.
- Tenant B: có `project-B1` và tài liệu riêng. Lan không phải member của B.
- Trong A1 có tài liệu `PUBLISHED/INTERNAL` được phép xuất, `DRAFT` không được xuất, một bản ghi `RESTRICTED` và một tài liệu private không thuộc quyền Lan.
- Dữ liệu có cột `ownerEmail` bị cấm với Lan, cùng một tiêu đề bắt đầu bằng `=1+1` để kiểm thử công thức.

| Ca kiểm thử | Request / tình huống | Kỳ vọng |
| --- | --- | --- |
| Chưa đăng nhập | POST export không có session/token | `401`; không tạo job |
| Sai role | Minh gọi trực tiếp POST export | `403`; không tạo job |
| Đúng quyền | Lan xuất tài liệu được phép của A1 | Job được nhận; file chỉ chứa row/field được phép |
| Chéo tenant | Lan yêu cầu tenant B hoặc project B1 | Từ chối/ẩn sự tồn tại; không phát dữ liệu B |
| Gắn filter độc hại | Client truyền `projectId` khác, trường không hỗ trợ hoặc filter trái schema | Validate và từ chối; không mở rộng data scope |
| Cột bị cấm | Lan yêu cầu `ownerEmail` | Từ chối hoặc loại cột theo hợp đồng, tuyệt đối không đưa giá trị vào file |
| Bản ghi private | Lan export toàn bộ A1 | Không chứa bản ghi private ngoài quyền |
| Trạng thái/nhãn bị cấm | Có tài liệu `DRAFT` và `RESTRICTED` | Không xuất nếu policy loại trừ |
| Đoán job ID | Minh GET job/file của Lan | Không xem được status nhạy cảm hoặc tải file |
| Tenant trong job không khớp | Gọi `/tenants/B/exports/exp-A` | Không trả artifact A |
| Quyền bị thu hồi trước khi worker chạy | Disable membership Lan sau khi enqueue | Job bị chặn/hủy theo policy |
| Quyền bị thu hồi trước download | Lan mất `export:download` sau khi file tạo | Không phát link/file mới |
| Job bị lỗi hoặc hết hạn | GET download khi `FAILED`/`EXPIRED` | Không trả dữ liệu; status phù hợp sau kiểm tra quyền |
| Queue gửi message trùng | Worker nhận cùng event nhiều lần | Không tạo artifact/sự kiện ngoài phạm vi dự kiến |
| Worker crash giữa các bước | Đã upload file tạm nhưng chưa mark completed | Không để file công khai; có retry/cleanup an toàn |
| Quota | Yêu cầu vượt giới hạn rows/bytes/rate | Bị từ chối hoặc giới hạn trước khi gây tải lớn |
| CSV injection | Title chứa `=1+1`, tab, xuống dòng, dấu phẩy | Được xuất an toàn dưới dạng dữ liệu, không chạy như công thức |
| Audit bắt buộc lỗi | Kho audit/outbox không lưu được sự kiện | Không phát file trái obligation; lỗi được ghi nhận phù hợp |
| Download lặp | Tải nhiều lần trong thời hạn | Mỗi lần đều đi qua kiểm tra quyền/audit theo policy |

### Kiểm thử bản ghi thực tế thay vì chỉ mã HTTP

Với mỗi ca `ALLOW`, hãy mở file đã xuất và so sánh **tập row ID và tập column** với một oracle có cùng chính sách; không chỉ kiểm tra `202` hoặc `COMPLETED`. Với ca `DENY`, xác minh không có artifact, dữ liệu trong storage hoặc thông báo chứa thông tin ngoài quyền. Kiểm tra list, search, export, count và download bằng **cùng cặp actor–tenant–resource** để bắt trường hợp chính sách không nhất quán.

Một số kiểm thử đặc biệt quan trọng là **đổi quyền giữa lúc tạo và lúc chạy job**, **đổi quyền giữa lúc hoàn tất và tải file**, **truy vấn qua nhiều project**, và **retry sau crash**. Với chính sách có nhiều điều kiện, tạo cả ca được phép lẫn không được phép cho từng điều kiện RBAC, tenant, object, state, classification và field.

## 13. Checklist triển khai export an toàn

- Đã định nghĩa action `resource:export` riêng với quyền `read`, `list` và `download` chưa?
- Actor đã xác thực; tenant principal, role và grant được kiểm chứng từ nguồn tin cậy chưa?
- `tenantId`, `projectId` và filter từ client có chỉ **thu hẹp** phạm vi dữ liệu được cấp không?
- Có lọc quyền **theo từng object/row** và chọn **đúng các field** được phép trước khi serialize không?
- Policy về số lượng, classification, định dạng, đích nhận, quota và rate limit có được thực thi ở server không?
- Mọi endpoint **create job – status – worker – download – share** đã có kiểm tra quyền tương ứng chưa?
- Khi quyền thay đổi, có chính sách rõ cho job đang chờ, job đang chạy và artifact đã tạo không?
- File được lưu private, giới hạn TTL, có thể dọn dẹp và không rò qua URL/metadata không?
- Bộ xuất đã kiểm thử CSV formula injection, escape dữ liệu và đường dẫn file ZIP chưa?
- Obligation như audit/redaction/watermark đã được thực thi đúng thời điểm, có xử lý lỗi và bằng chứng hoàn tất chưa?
- Kiểm thử đã so sánh **nội dung file thật** với policy row/field và thử cross-tenant, IDOR, retry, quyền bị thu hồi chưa?

## Tổng kết

**Export action** phải được xem như một quyền nghiệp vụ riêng vì nó phát hành dữ liệu theo lô, tạo artifact tồn tại lâu hơn request và có thể đưa thông tin ra ngoài hệ thống. Một request hợp lệ cần vượt qua **authentication, quyền action, tenant scope, object/row-level, ABAC và field-level authorization**; kết quả xuất phải chỉ gồm dữ liệu được phép. Khi export chạy bất đồng bộ, bảo vệ tiếp **job, worker, artifact và download**, xử lý thu hồi quyền, giới hạn dung lượng, tránh lỗi định dạng, thực thi obligation và ghi kiểm toán. Khi các điều kiện đó được thực thi tại server và kiểm chứng bằng nội dung file thực tế, người học có thể xây dựng chức năng export đáp ứng nguyên tắc **least privilege**, **deny by default** và cô lập dữ liệu giữa các tenant.
