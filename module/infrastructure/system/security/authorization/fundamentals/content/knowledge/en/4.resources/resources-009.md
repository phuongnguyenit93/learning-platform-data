# Virtual resource trong mô hình phân quyền

## Mục tiêu học tập

Trong mô hình authorization, **resource** (tài nguyên) là đối tượng mà một chủ thể muốn thực hiện hành động. Nhiều ví dụ quen thuộc có bản ghi cụ thể: tài liệu `doc-42`, khóa học `course-7`, hóa đơn `invoice-9`. Nhưng không phải thứ cần bảo vệ nào cũng có sẵn một hàng trong cơ sở dữ liệu hoặc một ID cố định. Hệ thống còn có các **tài nguyên logic (virtual resource)** như một tập kết quả tìm kiếm, dữ liệu của báo cáo sẽ được tạo, một vùng không gian chứa đối tượng chưa được tạo hoặc một chế độ xem tổng hợp được tính tức thời.

Bài học này dùng **virtual resource** để chỉ *đối tượng có ý nghĩa đối với chính sách cấp quyền, được mô tả bằng loại, phạm vi và thuộc tính thay vì buộc phải có một thực thể vật lý hoặc bản ghi đã tồn tại*. Đây là một cách mô hình hóa trong thiết kế ứng dụng; thuật ngữ và ranh giới cụ thể có thể khác nhau giữa các framework/policy engine. “Virtual resource” ở đây **không** có nghĩa mặc định là máy ảo, ổ đĩa ảo hay tài nguyên ảo hóa hạ tầng.

Sau bài học, bạn có thể:

1. Giải thích vì sao một tài nguyên có thể cần kiểm tra quyền ngay cả khi chưa có bản ghi/ID tồn tại.
2. Biểu diễn virtual resource theo **subject–action–resource–context** mà không đồng nhất nó với action hoặc permission.
3. Phân biệt tài nguyên vật lý, tài nguyên logic, tập hợp tài nguyên, tài nguyên dẫn xuất và phạm vi tạo mới.
4. Thiết kế RBAC/ABAC, kiểm tra quyền trên đối tượng và tenant cho các thao tác tạo, tìm kiếm, tổng hợp và xuất báo cáo.
5. Đặt điểm thực thi trên server, kiểm soát các tác vụ nền, kiểm toán và kiểm thử tránh lộ dữ liệu do kiểm tra quyền không đầy đủ.

## 1. Resource không nhất thiết là một bản ghi trong database

Hãy xét ứng dụng quản lý đào tạo của nhiều tổ chức. Người dùng gửi:

```http
POST /api/reports/enrollment-summary/exports
Content-Type: application/json

{
  "from": "2026-01-01",
  "to": "2026-06-30",
  "format": "csv"
}
```

Tại thời điểm nhận request, **chưa có file báo cáo**. Tuy vậy, hệ thống phải quyết định người dùng có được tạo và xuất bản báo cáo tổng hợp ghi danh trong tenant đang thao tác không. Nếu chỉ bảo vệ các bản ghi file đã tồn tại thì câu hỏi cấp quyền quan trọng nhất đã bị bỏ qua.

Ta có thể mô tả đối tượng được yêu cầu như sau:

```json
{
  "kind": "report_dataset",
  "name": "enrollment_summary",
  "tenantId": "tenant-A",
  "scope": "tenant",
  "classification": "internal"
}
```

Đây là **resource logic**: một tập dữ liệu cần bảo vệ, chưa có `reportId` hay `fileId`, nhưng có loại, tên, phạm vi tenant và mức nhạy cảm. Quyết định authorization vẫn có đủ bốn thành phần:

```text
subject = analyst thuộc tenant A
action  = report:export
resource = report_dataset(enrollment_summary, tenant A, internal)
context = khoảng thời gian yêu cầu, trạng thái phiên, ràng buộc xuất dữ liệu

authorize(subject, action, resource, context) -> Permit | Deny
```

Ngay cả khi trả `Permit`, việc tạo báo cáo vẫn phải lọc đúng dữ liệu tenant A và chỉ bao gồm các trường mà người dùng được phép xuất. **Được phép thao tác với một resource logic không có nghĩa được phép đọc mọi bản ghi cấu thành nên nó.**

## 2. Phân loại các tình huống thường gặp

| Tình huống | Resource dùng để quyết định quyền | Vì sao có thể là virtual resource? | Điểm dễ mắc lỗi |
| --- | --- | --- | --- |
| Tạo khóa học mới | Không gian khóa học thuộc tenant A | Khóa học chưa được tạo, chưa có ID | Chỉ kiểm tra `course:update` trên bản ghi có sẵn, quên quyền `course:create` |
| Liệt kê tài liệu | Tập `documents` trong một tenant và bộ lọc hợp lệ | Tài nguyên là collection/kết quả truy vấn | Cho `list` rồi trả tất cả hàng, kể cả hàng private |
| Xem dashboard | Tập chỉ số doanh thu của tenant A | Giá trị được tính theo truy vấn, không lưu thành từng đối tượng | Tổng hợp lộ dữ liệu ngoài phạm vi hoặc dữ liệu nhạy cảm |
| Xuất báo cáo CSV | Tập dữ liệu báo cáo theo tenant và kỳ | File đích có thể chưa tồn tại | Kiểm tra quyền tạo job nhưng không kiểm tra quyền lấy dữ liệu |
| Xem cấu hình tính năng | Không gian cấu hình `tenant-settings` | Cấu hình có thể được suy ra từ nhiều nguồn | Nhầm quyền đọc cấu hình với quyền chỉnh sửa |
| Gọi chức năng đặc quyền | Resource logic như `billing-settings` trong tenant | Đối tượng chính sách có thể là không gian/capability logic | Chỉ kiểm tra endpoint có đăng nhập mà không xét tenant |

Không phải mọi collection hoặc dashboard đều *bắt buộc* được gọi là virtual resource. Nếu hệ thống đã có một thực thể dashboard cụ thể, có ID và owner, nó có thể là resource thông thường. Điểm cốt lõi là **resource authorization phải đại diện đúng đối tượng đang được bảo vệ**, bất kể cách lưu trữ.

### Ba cách hiểu thực dụng của “virtual”

1. **Chưa tồn tại:** đối tượng sẽ được tạo sau khi kiểm tra quyền, ví dụ khóa học mới trong tenant A.
2. **Không có bản ghi riêng:** đối tượng là tập hợp/không gian logic, ví dụ `tenant-A:course-catalog`.
3. **Được suy ra tại thời điểm yêu cầu:** kết quả tìm kiếm, dashboard hoặc báo cáo tổng hợp từ nhiều bảng.

Một hệ thống có thể dùng cả ba cách trong cùng một policy model. Không nên gộp mọi thứ vào resource vô danh `*` vì làm mất thông tin tenant, loại dữ liệu và điều kiện truy cập.

## 3. Phân biệt resource, action và permission

Một lỗi thiết kế phổ biến là coi `export` là resource, hoặc coi `report` là một quyền. Nên phân biệt theo câu hỏi:

| Thành phần | Câu hỏi | Ví dụ xuất dữ liệu |
| --- | --- | --- |
| **Subject** | Ai yêu cầu? | `user-17`, thành viên tenant A, role `analyst` |
| **Action** | Muốn làm gì? | `report:export` |
| **Resource** | Làm với đối tượng nào? | Dataset `enrollment_summary` thuộc tenant A |
| **Context** | Theo điều kiện nào? | Kỳ báo cáo, MFA, điều kiện giới hạn tần suất |
| **Permission/policy** | Khi nào chủ thể có quyền? | Analyst tenant A được xuất đúng dataset trong tenant A |

**Resource là đối tượng; action là thao tác.** Chúng không phải một cặp được suy từ HTTP method: `POST /exports` có thể là action `report:export` lên một dataset logic; `GET /exports/{id}/download` lại là action `report:download` lên một file vật lý đã được sinh.

Trong mô hình này, một file sinh ra sau khi job chạy là **resource khác** với dataset logic được dùng để phê duyệt lúc bắt đầu. File đó cần chính sách riêng cho lưu trữ, tải xuống, thời hạn tồn tại và thu hồi quyền.

## 4. Cách định danh virtual resource

Một resource logic vẫn cần **định danh có cấu trúc và ổn định về ý nghĩa**, ví dụ:

```text
kind        = report_dataset
name        = enrollment_summary
tenant_id   = tenant-A
scope       = tenant
classification = internal
```

Hoặc đối với không gian tạo mới:

```text
kind      = course_collection
tenant_id = tenant-A
parent_id = department-3
```

Không nhất thiết phải tạo hàng `virtual_resources` trong database. Có thể dựng đối tượng resource từ thông tin tin cậy của server và gửi nó cho policy engine. Tuy nhiên, nên định nghĩa rõ:

- **Loại resource (`kind`):** `report_dataset`, `course_collection`, `analytics_dashboard`, ...; tránh tên chung chung như `object`.
- **Phạm vi (`tenantId`, `parentId`):** resource thuộc tổ chức hoặc không gian nào; không cho client tự xác nhận membership.
- **Đối tượng hay tập dữ liệu được bảo vệ (`name`/`dataset`):** ngăn việc dùng quyền export một báo cáo để xuất loại dữ liệu khác.
- **Thuộc tính cho policy:** độ nhạy, trạng thái, nhóm sở hữu, phạm vi thời gian nếu có ý nghĩa cấp quyền.
- **Quy ước ID:** nếu sử dụng URI/chuỗi như `tenant-A:report:enrollment_summary`, phải parse/canonicalize thống nhất và tránh để người gửi tùy ý tạo namespace có đặc quyền.

Hai resource cùng `kind` nhưng khác `tenantId` **không tương đương**. Tương tự, `enrollment_summary` và `salary_detail` không được dùng chung chính sách chỉ vì cùng loại `report_dataset`.

### Thuộc tính nào có thể tin?

| Giá trị | Nguồn nên sử dụng | Không nên làm |
| --- | --- | --- |
| Subject ID, role, membership | Session/token đã xác minh và dữ liệu membership từ backend | Tin `userId`/`role` trong request body |
| Tenant đang thao tác | Định tuyến/tenant context đã xác minh cùng quyền membership | Tin `X-Tenant-Id` như bằng chứng thuộc tenant |
| Tên dataset và độ nhạy | Danh mục dữ liệu do server quản lý | Cho client đổi `classification` thành `public` |
| Parent/owner của resource | Repository/dữ liệu kiểm soát phía server | Dùng `ownerId` client truyền vào làm căn cứ cấp quyền |
| Bộ lọc từ ngày đến ngày | Input được chuẩn hóa và kiểm tra giới hạn | Ghép trực tiếp vào truy vấn SQL hoặc cho lọc tùy ý mọi tenant |

Trong tình huống anonymous subject, không có role/membership đã xác thực để suy quyền. Một tài nguyên logic cho phép truy cập công khai vẫn cần chính sách rõ ràng theo action và phạm vi, ví dụ catalog công khai có lọc dữ liệu; các dataset nội bộ thường phải mặc định từ chối.

## 5. Tài nguyên cha, phạm vi tạo mới và quyền cấp đối tượng

Với resource đã tồn tại, ta thường kiểm tra trực tiếp:

```text
authorize(An, course:update, course-42, context)
```

Nhưng khi người dùng muốn **tạo** khóa học, chưa có `course-43` để tìm owner hoặc ID. Có thể kiểm tra quyền `course:create` trên **collection hoặc tài nguyên cha**:

```text
authorize(
  subject = An,
  action = course:create,
  resource = course_collection(tenant-A, department-3),
  context = { requestedVisibility: "private" }
)
```

Server phải xác minh `department-3` thực sự thuộc tenant A và An được tạo khóa học tại đó. Khi lưu, hệ thống gán `tenantId`, `ownerId` theo thông tin đã xác minh, không dùng các trường này từ payload một cách vô điều kiện.

**Quyền tạo đối tượng không tự động kéo theo quyền sửa, xuất bản, chia sẻ hoặc xóa đối tượng vừa tạo.** Những action tiếp theo cần chính sách phù hợp với resource cụ thể đã tồn tại. Nếu thao tác tạo cho phép thiết lập `visibility=public` hoặc chỉ định `ownerId` khác, đó có thể là hành động/điều kiện cấp quyền bổ sung.

### Có nên cho phép thao tác trên collection thay vì từng phần tử?

Được phép `document:list` trên collection chỉ có nghĩa được truy vấn **tập con phù hợp chính sách**. Không thể suy ra quyền `document:read` trên toàn bộ phần tử, đặc biệt khi trong một tenant có tài liệu của nhiều owner.

Ví dụ:

```text
collection resource = documents(tenant-A)
list action         = document:list

kết quả thực tế = documents thuộc tenant-A
              AND (public OR owner == subject.id OR shared_with_subject)
```

Hãy tách **quyền gọi chức năng liệt kê** khỏi **quyền đưa từng đối tượng vào kết quả**. Với hàng nghìn đối tượng, có thể chuyển chính sách này thành bộ lọc truy vấn nhất quán và kiểm thử, thay vì tải toàn bộ rồi lọc bằng code ở client.

## 6. Virtual resource trong RBAC, ABAC và multi-tenant

Giả sử hệ thống có ba role trong mỗi tenant:

| Role | Action có thể được cấp | Giới hạn bắt buộc |
| --- | --- | --- |
| `viewer` | `dashboard:view` | Chỉ dashboard/metric được công bố cho thành viên tenant |
| `analyst` | `report:preview`, `report:export` | Dataset được cấp phép, thuộc tenant của họ, trường/nhóm dữ liệu hợp lệ |
| `tenant_admin` | `report:manage` | Chỉ dataset và job của tenant đang quản trị; quyền không vượt tenant |

RBAC trả lời role nào có thể yêu cầu hành động. **ABAC** xét thêm thuộc tính: tên dataset, mức phân loại, phạm vi ngày, hành động đang thực hiện, yêu cầu MFA hoặc điều kiện phê duyệt. Với resource đã có ID, còn có thể xét **quyền cấp đối tượng** và quan hệ owner/sharing.

Một policy biểu diễn ở mức khái niệm:

```text
Permit subject report:export dataset khi:
  subject.kind == "authenticated"
  AND subject thuộc tenant dataset.tenantId
  AND subject có role "analyst" trong tenant đó
  AND dataset.name == "enrollment_summary"
  AND dataset.classification == "internal"
  AND request.dateRange nằm trong giới hạn được phép

Ngược lại: Deny
```

Đây là **quy tắc minh họa**, không phải mặc định cho mọi sản phẩm. Các báo cáo nhạy cảm hơn có thể yêu cầu phê duyệt, MFA, quyền cấp trường hoặc quyền trên tập đối tượng cụ thể.

### Ranh giới tenant phải có ở cả quyết định và truy vấn dữ liệu

Giả sử analyst ở tenant A được `Permit` để xuất báo cáo ghi danh. Nếu câu SQL của job thiếu `WHERE tenant_id = 'tenant-A'`, báo cáo vẫn có thể chứa dữ liệu tenant B. Khi đó:

- PDP đã đánh giá đúng quyền trên **virtual resource tenant A**.
- PEP cho phép **hành động export** đúng theo quyết định.
- **Đường truy xuất dữ liệu bên dưới sai phạm vi** nên kết quả vẫn bị rò rỉ.

Vì vậy, với virtual resource dẫn xuất từ dữ liệu, chính sách phải được chuyển thành điều kiện truy vấn, lựa chọn trường và phạm vi bản ghi. Có thể bổ sung row-level security tại cơ sở dữ liệu để phòng thủ thêm, nhưng không thể dựa vào một bộ lọc UI hoặc thông số tenant do client tùy ý khai báo.

## 7. Quy trình kiểm soát truy cập cho tài nguyên logic

```mermaid
flowchart TD
    A[Client yêu cầu tạo hoặc đọc dữ liệu logic] --> B[Server xác thực subject và tenant context]
    B --> C[Chuẩn hóa action và dựng virtual resource]
    C --> D[PDP: đánh giá chính sách RBAC và ABAC]
    D -->|Deny, không xác định hoặc lỗi| E[PEP từ chối và ghi audit]
    D -->|Permit| F[PEP áp ràng buộc phạm vi vào truy vấn/job]
    F --> G[Đọc đúng bản ghi và trường được phép]
    G --> H[Tạo kết quả hoặc file với quyền download riêng]
    H --> I[Ghi nhận kết quả và kiểm toán]
```

Trong kiến trúc này:

- **PDP (Policy Decision Point):** Xác định subject có được thực hiện action trên resource logic đó không.
- **PEP (Policy Enforcement Point):** Chặn request trái quyền và bảo đảm thao tác dữ liệu tuân theo ràng buộc được cấp.
- **PIP (Policy Information Point):** Cung cấp membership, danh mục dataset, mức nhạy, owner, trạng thái và thuộc tính thực tế từ nguồn tin cậy.
- **PAP (Policy Administration Point):** Quản lý policy, phiên bản, quy trình phê duyệt, giới hạn phạm vi và quy tắc thu hồi.

Không cần tách bốn dịch vụ vật lý. Trong ứng dụng nhỏ, đây có thể là các hàm, bảng và middleware trong cùng một backend. Điều quan trọng là **quyết định cấp quyền không thể bị bỏ qua** khi đi vào endpoint khác, GraphQL resolver, job nền hoặc đường tải tệp.

## 8. Ví dụ TypeScript: cấp quyền xuất báo cáo chưa tồn tại

Ví dụ này giả định API xuất báo cáo ghi danh của tenant đang hoạt động. Client chỉ được chọn khoảng ngày và định dạng; **loại dataset và classification do server quyết định**.

```ts
type Subject =
  | { kind: "anonymous" }
  | {
      kind: "authenticated";
      userId: string;
      tenantId: string; // Tenant context đã xác minh membership.
      roles: ReadonlySet<"viewer" | "analyst" | "tenant_admin">;
    };

type VirtualReportResource = {
  kind: "report_dataset";
  name: "enrollment_summary";
  tenantId: string;
  scope: "tenant";
  classification: "internal";
};

type ExportContext = {
  dateRangeDays: number;
  mfaVerified: boolean;
};

type Decision = "Permit" | "Deny";

// PDP: quyết định quyền đối với dataset logic.
function canExport(
  subject: Subject,
  resource: VirtualReportResource,
  context: ExportContext,
): Decision {
  if (subject.kind !== "authenticated") return "Deny";
  if (subject.tenantId !== resource.tenantId) return "Deny";
  if (resource.name !== "enrollment_summary") return "Deny";
  if (resource.classification !== "internal") return "Deny";
  if (context.dateRangeDays <= 0 || context.dateRangeDays > 366) {
    return "Deny";
  }

  const hasRole =
    subject.roles.has("analyst") ||
    subject.roles.has("tenant_admin");
  if (!hasRole) return "Deny";

  // Giả định đây là một yêu cầu bảo mật của hệ thống.
  if (!context.mfaVerified) return "Deny";
  return "Permit";
}

// PEP: handler nhận thông tin xác thực và tenant từ middleware tin cậy.
async function requestEnrollmentExport(
  req: RequestContext,
  res: ResponseContext,
) {
  const subject: Subject = req.authenticatedSubject;
  const tenantId = req.trustedTenantContext.tenantId;
  const range = parseAndValidateDateRange(req.body.from, req.body.to);

  if (!range || !["csv", "xlsx"].includes(req.body.format)) {
    return res.sendStatus(400);
  }

  const resource: VirtualReportResource = {
    kind: "report_dataset",
    name: "enrollment_summary",
    tenantId,
    scope: "tenant",
    classification: "internal",
  };
  const context: ExportContext = {
    dateRangeDays: range.days,
    mfaVerified: req.securityContext.mfaVerified,
  };

  if (canExport(subject, resource, context) !== "Permit") {
    await auditExportDecision(req, resource, "Deny");
    return res.sendStatus(403);
  }

  // Job nhận scope đã được xác minh, không lấy tenantId từ body.
  const job = await exportQueue.enqueue({
    dataset: resource.name,
    tenantId: resource.tenantId,
    requestedBy: subject.kind === "authenticated"
      ? subject.userId : null,
    from: range.from,
    to: range.to,
    format: req.body.format,
    allowedColumns: ["course_id", "enrolled_count"],
  });

  await auditExportDecision(req, resource, "Permit");
  return res.status(202).json({ jobId: job.id });
}
```

Các kiểu `RequestContext`, `ResponseContext` và các hàm `parseAndValidateDateRange`, `auditExportDecision`, `exportQueue.enqueue` là giao diện minh họa, cần hiện thực phù hợp với hệ thống. Đoạn code tập trung vào phân biệt **quyết định quyền trên resource logic** và **thực thi khi tạo job**.

### Chưa xong ở bước enqueue

Job có thể chạy vài phút sau, lúc đó quyền của người yêu cầu đã bị thu hồi hoặc phạm vi tenant có thể thay đổi. Tùy yêu cầu nghiệp vụ, worker cần:

1. Xác minh lại hiệu lực ủy quyền hoặc sử dụng một quyết định/ủy nhiệm có thời hạn và phạm vi được kiểm soát, thay vì coi mọi job trong queue là đáng tin vô điều kiện.
2. Chỉ truy vấn bảng được phép, lọc bằng **tenant đã xác minh**, khoảng thời gian hợp lệ, đúng các cột được cấp; dùng tham số hóa thay vì ghép chuỗi SQL.
3. Không để service account có quyền đọc mọi tenant trở thành “đường vòng” cho người dùng thiếu quyền (*confused deputy*).
4. Gắn file kết quả với tenant, người yêu cầu/phạm vi chia sẻ, thời hạn lưu trữ; kiểm tra riêng action `report:download` mỗi khi tải.
5. Phòng trường hợp dữ liệu hoặc chính sách đổi trong quá trình chạy (ví dụ quyền bị thu hồi), theo quy tắc nhất quán đã xác định.

Một truy vấn có giới hạn phạm vi, minh họa tại tầng dữ liệu:

```sql
SELECT course_id, COUNT(*) AS enrolled_count
FROM enrollments
WHERE tenant_id = :authorized_tenant_id
  AND enrolled_at >= :from_time
  AND enrolled_at < :to_exclusive_time
GROUP BY course_id;
```

Các placeholder phải được truyền tham số qua driver/query builder. `:authorized_tenant_id` không được lấy trực tiếp từ body của client. SQL cũng cần tuân thủ quyền trên từng hàng/cột nếu dataset chứa dữ liệu hạn chế mà chỉ tenant-scoping là chưa đủ.

## 9. Ranh giới giữa virtual resource và file/đối tượng được sinh ra

Hãy theo dõi một chuỗi thao tác hoàn chỉnh:

| Giai đoạn | Resource được bảo vệ | Action | Điểm kiểm tra |
| --- | --- | --- | --- |
| Người dùng yêu cầu xuất | Dataset logic `enrollment_summary@tenant-A` | `report:export` | API khởi tạo export |
| Job truy vấn dữ liệu | Các hàng/cột ghi danh tenant A | `enrollment:read_for_report` hoặc kiểm tra scope tương đương | Worker và tầng truy vấn |
| Job tạo file CSV | File/job result mới với owner, tenant và TTL | `report:store_result` theo quyền dịch vụ | Storage/job worker |
| Người dùng tải file | File `export-123` đã tồn tại | `report:download` | API download/storage gateway |
| Người dùng chia sẻ file | File `export-123` | `report:share` | API chia sẻ; không kế thừa tự động |

Tên action trong bảng là ví dụ thiết kế. Không nhất thiết phát sinh một policy engine call ở mọi hàng, nhưng **mỗi bước cần cơ chế giới hạn quyền đáng tin cậy**.

Đặc biệt lưu ý: file kết quả có thể giữ nội dung nhạy cảm lâu hơn dự kiến. Một đường link tải có token, object storage URL, cache CDN hay bucket chia sẻ phải bảo đảm phạm vi, thời hạn và khả năng thu hồi theo thiết kế. Không thể suy từ việc “job được khởi tạo hợp lệ” rằng “bất kỳ ai biết URL đều được tải file”.

## 10. Lỗi bảo mật thường gặp

### 10.1. Một virtual resource chung cho mọi tenant

Policy chỉ kiểm tra `report:export` trên resource `report` mà không chứa `tenantId`. Analyst tenant A đổi tham số sang tenant B rồi xuất được dữ liệu. Cần gắn tenant vào resource logic, xác minh membership và ràng buộc truy vấn tại server.

### 10.2. Cho phép gọi list nhưng trả toàn bộ dữ liệu

`document:list` được `Permit`, handler gọi `SELECT * FROM documents`. Kết quả chứa tài liệu private và tài liệu thuộc tenant khác. Cần lọc tập kết quả bằng điều kiện cấp quyền trên từng đối tượng hoặc logic tương đương tại tầng dữ liệu.

### 10.3. Tạo mới mà không kiểm tra tài nguyên cha

Server cho bất kỳ người dùng đã đăng nhập nào gọi `POST /departments/{id}/courses`. Người dùng đoán `departmentId` thuộc tenant khác và tạo tài liệu tại đó. Phải kiểm tra `course:create` với collection/parent cụ thể và đặt `tenantId` tin cậy khi lưu.

### 10.4. Tin thuộc tính do client tự khai

Request gửi `{"dataset":"salary_detail","classification":"public","tenantId":"B"}`. Nếu server dùng thẳng những giá trị này để quyết định, người gọi có thể giả mạo nguồn lực ít nhạy cảm. Danh mục dataset, phân loại và tenant phải do server xác minh hoặc dựng lại.

### 10.5. Chỉ kiểm tra quyền khi bắt đầu job

Worker có quyền đọc mọi tenant, lấy query tùy ý từ payload job hoặc URL download không kiểm tra chủ sở hữu. Job queue và storage trở thành đường vượt quyền. Phải truyền scope đã kiểm chứng, kiểm soát quyền worker, thiết kế cách xử lý thu hồi quyền và bảo vệ file kết quả.

### 10.6. Gộp quyền xem dashboard với quyền xem dữ liệu gốc

Người dùng chỉ được xem tổng số học viên nhưng API drill-down trả tên, email và điểm từng học viên. `dashboard:view` không tự động cho `student:read`. Cần phân tách action, trường dữ liệu và đường drill-down; kiểm tra quyền theo độ nhạy của dữ liệu trả về.

### 10.7. Kiểm tra trên frontend thay vì backend

Giao diện ẩn nút xuất CSV nhưng API vẫn chấp nhận `POST /exports` khi gọi trực tiếp. UI có thể dùng authorization để hiển thị tính năng, nhưng **PEP bắt buộc phải nằm ở đường thực thi server**.

### 10.8. Bỏ qua lỗi chính sách hoặc cache quyết định quá lâu

Một resource logic không khớp policy hay không lấy được thuộc tính cần thiết phải đi theo quy tắc từ chối an toàn. Cache quyết định theo mỗi `dataset` mà bỏ `subject` hoặc `tenant` trong khóa có thể tái sử dụng `Permit` sai phạm vi. Cần thiết kế khóa cache và hiệu lực thu hồi quyền rõ ràng.

## 11. Quản lý chính sách và kiểm toán

Virtual resource thường không xuất hiện trực tiếp trong bảng dữ liệu chính, nên **danh mục resource logic và action** càng cần được mô tả, quản lý phiên bản và rà soát theo người chịu trách nhiệm:

| Thông tin nên quản lý | Ví dụ |
| --- | --- |
| Resource kind | `report_dataset` |
| Resource name | `enrollment_summary` |
| Scope | Tenant, department hoặc tập đối tượng được chỉ định |
| Action hỗ trợ | `report:preview`, `report:export`, `report:download` |
| Policy | Analyst cùng tenant, đúng dataset, điều kiện MFA |
| Nguồn thuộc tính | Membership, data catalog, classification |
| Điểm thực thi | Export API, worker, query builder, download API |
| Kết quả cần audit | Quyết định, job status, số dòng xuất, file được tạo/tải |

Log cho một quyết định có thể có dạng:

```json
{
  "timestamp": "2026-06-01T09:30:00Z",
  "actorId": "user-17",
  "tenantId": "tenant-A",
  "action": "report:export",
  "resourceKind": "report_dataset",
  "resourceName": "enrollment_summary",
  "decision": "permit",
  "policyVersion": "v5",
  "traceId": "req-123",
  "jobId": "export-123"
}
```

Đây là dữ liệu minh họa. **Quyết định `permit` không đồng nghĩa job hoàn thành**: nên ghi sự kiện thực thi riêng (thành công, lỗi, thu hồi, download), với trace ID để liên kết. Giới hạn dữ liệu nhạy cảm trong audit; tránh ghi token tải, mật khẩu, danh sách cá nhân hoặc toàn bộ nội dung báo cáo.

Khi thay đổi policy, cần xem lại nơi dựng virtual resource, quy tắc lọc dữ liệu, job đã xếp hàng, cache kết quả và thời hạn các file cũ. Một chính sách mới không có ích nếu đường tải dữ liệu cũ vẫn mở.

## 12. Kiểm thử quyết định và khả năng thực thi

Với chính sách xuất `enrollment_summary` tenant A ở phần 6:

| Subject | Action | Virtual resource/context | Kỳ vọng |
| --- | --- | --- | --- |
| Analyst tenant A, MFA hợp lệ | `report:export` | Dataset `enrollment_summary` tenant A, kỳ 30 ngày | `Permit` |
| Viewer tenant A | `report:export` | Dataset tenant A, kỳ 30 ngày | `Deny` |
| Analyst tenant A | `report:export` | Dataset tenant B, kỳ 30 ngày | `Deny` |
| Analyst tenant A, không MFA | `report:export` | Dataset tenant A, kỳ 30 ngày | `Deny` theo policy ví dụ |
| Analyst tenant A | `report:export` | Dataset `salary_detail` tenant A | `Deny` |
| Anonymous | `report:export` | Dataset tenant A | `Deny` |
| Analyst tenant A | `report:export` | Kỳ vượt giới hạn cho phép | `Deny` |
| Analyst tenant A | `report:download` | File thuộc người khác hoặc tenant B | `Deny` nếu không có quyền chia sẻ phù hợp |

### Kiểm thử lớp quyết định (PDP)

Gọi hàm `canExport` với nhiều giá trị subject, action/resource và context. Kiểm tra từ chối mặc định khi thuộc tính thiếu, sai tenant, role không phù hợp, dataset nằm ngoài danh mục hoặc policy engine trả lỗi. Thêm ca quyền thay đổi, đặc biệt khi membership bị thu hồi.

### Kiểm thử tích hợp ở server (PEP)

Gửi HTTP thật với session khác vai trò, thử thay `tenantId` trong body/header, đổi `dataset` thành nguồn dữ liệu bí mật, thay khoảng ngày để vượt giới hạn và gọi API bằng anonymous subject. Xác nhận **không có job trái phép được tạo** và không có dữ liệu bị trả về.

Với job hợp lệ, kiểm tra thêm:

1. Query chỉ chứa hàng tenant A và các cột được phép; không có hàng tenant B.
2. Quyền tạo export không tự động cho phép tải file của người khác.
3. Job bị sửa payload hoặc được chạy bằng service account rộng quyền vẫn giữ ràng buộc tenant và dataset.
4. Quyền bị thu hồi trước khi job chạy hoặc trước khi download được xử lý đúng chính sách.
5. File tạm, cache và URL tải không làm lộ báo cáo sau khi hết hạn.

Một đặc tả kiểm thử có thể viết:

```text
Given: analyst u-17 ở tenant A, đã MFA; dataset tenant A có 8 bản ghi
       và tenant B có 5 bản ghi
When:  u-17 yêu cầu report:export(enrollment_summary@tenant-A)
Then:  chỉ tạo job thuộc tenant A
And:   kết quả chỉ chứa bản ghi và cột được phép của tenant A

Given: analyst u-17 ở tenant A
When:  u-17 gửi tenantId=B trong request body
Then:  API không sử dụng B làm phạm vi được cấp
And:   không đọc hoặc tạo báo cáo của tenant B

Given: viewer thuộc tenant A
When:  viewer gọi trực tiếp API tạo export
Then:  từ chối
And:   không có job hoặc file báo cáo mới

Given: một file export thuộc tenant B
When:  u-17 tenant A đoán được exportId và thử download
Then:  từ chối hoặc che giấu tài nguyên
And:   không trả byte dữ liệu của file đó
```

Không nên chỉ kiểm tra mã `403` hoặc `404`; phải xác minh cả **trạng thái job, truy vấn dữ liệu, file đầu ra và tác dụng phụ**. Với collection và dashboard, thêm kiểm thử tổng số/bộ đếm không vô tình tiết lộ dữ liệu ngoài phạm vi.

## 13. Bài tập thực hành

Một nền tảng đào tạo nhiều tenant cần thêm tính năng:

- Giảng viên tạo khóa học mới dưới một khoa.
- Nhân viên học vụ xem dashboard thống kê tiến độ theo khóa học.
- Người phân tích xuất danh sách ghi danh dạng CSV.
- Người quản lý tải lại file báo cáo đã được tạo.

Hãy thực hiện bốn bước:

1. Với từng tính năng, nêu **subject, action, resource, context**. Chỉ rõ trường hợp nào cần virtual resource (ví dụ collection của khoa, dataset dashboard) và trường hợp nào dùng resource đã tồn tại (file export có ID).
2. Lập bảng chính sách RBAC/ABAC cùng tenant cho `course:create`, `dashboard:view`, `report:export` và `report:download`. Không gộp bốn action thành một quyền `manage` chung.
3. Vẽ điểm thực thi trên server và cách truyền scope xuống truy vấn/job nền; xác định ai có thể tải file được sinh ra.
4. Viết ca kiểm thử đối kháng: đổi `departmentId`, đổi tenant trong body, đổi dataset, đoán file ID, thử download sau khi quyền bị thu hồi. Với mỗi ca, xác minh dữ liệu/tác dụng phụ thực tế.

**Câu hỏi tự đánh giá:** Một `tenant_admin` A có quyền tạo báo cáo nhưng job vô tình truy vấn cả tenant B. Lỗi nằm ở đâu? Việc cho phép tạo báo cáo trên virtual resource tenant A có thể đúng; **đường thực thi truy vấn chưa áp ràng buộc tenant**, nên access control của hệ thống vẫn không an toàn.

## Ghi nhớ

**Virtual resource là đối tượng logic được dùng trong quyết định authorization dù không có sẵn bản ghi hoặc ID vật lý.** Nó giúp mô hình hóa quyền tạo mới, liệt kê, tổng hợp và xuất dữ liệu. Hãy định nghĩa rõ **loại resource, phạm vi tenant, dataset/parent, thuộc tính tin cậy, action và context**; sau đó thực thi quyết định tại server cùng bộ lọc hàng/cột, quyền của job nền và quyền truy cập tài nguyên được sinh ra. RBAC, ABAC, quyền cấp đối tượng, quản lý chính sách, kiểm toán và kiểm thử phải bảo vệ cả **đối tượng logic** lẫn **dữ liệu thực tế phía sau nó**.
