# Đã có tenant isolation — checklist cô lập tenant trước production

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích **tenant isolation** (cô lập tenant) là gì và vì sao đăng nhập hợp lệ, role `admin` hoặc bộ lọc `tenant_id` đơn lẻ chưa chứng minh hệ thống an toàn.
- Mô hình hóa quyền theo **subject – action – resource – context**, kết hợp RBAC, ABAC, ACL, quyền sở hữu, trạng thái tài nguyên và phạm vi tenant.
- Kiểm tra ranh giới tenant xuyên suốt **API, service, database, cache, search, queue, worker, báo cáo, export, storage và CI/CD**.
- Thiết kế test phát hiện truy cập chéo tenant, BOLA/IDOR, rò dữ liệu qua tổng số/phân trang, cache nhầm namespace, job bất đồng bộ và sai cấu hình RLS.
- Chuẩn bị **bằng chứng PASS/FAIL và tiêu chí GO/NO-GO** để kết luận một bản phát hành đã có tenant isolation.

## 1. Tenant isolation nghĩa là gì?

Trong một sản phẩm SaaS đa tenant, **tenant** thường biểu thị một tổ chức, khách hàng, workspace hoặc đơn vị quản lý có không gian dữ liệu và quyền truy cập riêng. **Tenant isolation** là tập hợp ranh giới kỹ thuật và chính sách bảo đảm một chủ thể không thể đọc, sửa, xuất, xóa hoặc thao túng tài nguyên của tenant khác nếu không có **ủy quyền liên tenant hợp lệ và tường minh**.

Ví dụ, Alice là `tenant-admin` của `org-a`. Alice được phép mời thành viên của `org-a` nhưng **không được** cấp role cho thành viên `org-b`. Tên role giống nhau ở hai tổ chức không làm role của Alice tự có hiệu lực trên `org-b`.

~~~text
subject = Alice, role = tenant-admin trong org-a
action  = member:assign_role
resource = membership-42, tenant = org-b
context  = session đã xác thực, không có ủy quyền org-b

authorize(subject, action, resource, context) -> DENY
~~~

Tenant isolation là **một phần của authorization** chứ không phải chỉ của authentication:

| Kiểm soát | Trả lời câu hỏi | Điều chưa đủ |
| --- | --- | --- |
| **Authentication** | “Ai đang gửi yêu cầu?” | Token đúng chưa chứng minh có quyền trên tenant |
| **RBAC** | “Subject có những năng lực nào trong scope được cấp?” | Role `editor` không tự có quyền trên mọi document |
| **Tenant isolation** | “Tài nguyên và thao tác nằm trong tenant nào; subject có quyền ở đó không?” | Một membership đúng chưa thay ACL/object policy |
| **Object-level authorization** | “Có được thao tác trên đúng đối tượng này không?” | `tenant_id` khớp chưa đủ nếu tài liệu chỉ chia sẻ cho người khác |
| **ABAC/context** | “Điều kiện trạng thái, MFA, owner, hạn mức, thời điểm có thỏa không?” | Điều kiện nghiệp vụ không thay thế membership tenant |

**Kết luận cốt lõi:** mỗi quyết định cho phép phải xem cả **action**, **tài nguyên thực**, **tenant thực**, **membership/role đúng tenant** và những điều kiện bổ sung bắt buộc. Không thể chỉ kiểm tra `req.user != null` hoặc `hasRole("admin")`.

## 2. Điều kiện để đánh dấu “Đã có tenant isolation”

Checklist production chỉ được đánh dấu PASS khi có bằng chứng về cả **thiết kế**, **thực thi** và **kiểm thử**, không phải vì nhóm phát triển đã thêm một middleware `tenant`.

Một bản ghi nghiệm thu nên chứa:

~~~yaml
# Ví dụ minh họa bản ghi kiểm thử, không phải policy.
checkId: TI-API-03
requirement: "Admin org-a không thể cấp role cho member org-b"
scope:
  action: "member:assign_role"
  tenants: ["test-org-a", "test-org-b"]
evidence:
  policyRevision: "authz-policy-57"
  build: "release-candidate-124"
  testRun: "tenant-isolation-it-981"
  expected: "DENY và role assignment org-b không đổi"
owner: "Authorization API owner"
status: PASS
~~~

Các ID và kết quả là **dữ liệu ví dụ**, không phải xác nhận đã kiểm thử một sản phẩm thật. Mọi mục bắt buộc cần trạng thái:

- **PASS:** bằng chứng đã xác minh phù hợp phiên bản và phạm vi phát hành.
- **FAIL:** quan sát thấy đường truy cập vượt tenant hoặc điều kiện bắt buộc không được áp dụng.
- **BLOCKED:** không thể đánh giá do thiếu fixture, thiếu log, môi trường hoặc nguồn xác minh.
- **NOT_APPLICABLE:** có lý do nghiệp vụ/kỹ thuật và người có thẩm quyền chấp thuận.

Đặc biệt, **không được chuyển BLOCKED thành PASS** chỉ vì không quan sát thấy lỗi. Một lỗi đọc dữ liệu `org-b` từ phiên của `org-a` là **NO-GO** trừ khi thuộc một ngoại lệ chia sẻ liên tenant được thiết kế và phê duyệt rõ ràng.

## 3. Xác định tenant từ nguồn đáng tin cậy

### 3.1. Phân biệt ba loại tenant ID

| Giá trị | Vai trò | Có thể dùng như bằng chứng cấp quyền không? |
| --- | --- | --- |
| **Selected/requested tenant** | Tenant người dùng chọn trong URL, header, body hoặc UI | **Không**. Chỉ là đầu vào cần xác minh |
| **Resource tenant** | Tenant sở hữu tài nguyên, lấy từ database/registry tin cậy | Có thể dùng làm fact tài nguyên, không tự chứng minh subject được truy cập |
| **Authorized/effective tenant context** | Tenant đã được xác minh tương ứng với membership, scope và chính sách hiện hành | Có thể dùng để giới hạn thao tác sau khi kiểm tra đầy đủ |

Ví dụ request:

~~~http
PATCH /api/tenants/org-b/documents/doc-b1
Authorization: Bearer <token-hop-le-cua-alice-org-a>
Content-Type: application/json

{"title":"Changed"}
~~~

URL ghi `org-b` không chứng minh Alice thuộc `org-b`. Client tự thêm header `X-Tenant-ID: org-b` cũng không biến nó thành nguồn tin cậy. Backend phải đối chiếu với **resource thuộc tenant nào** và **Alice đang có membership/role/quyền gì ở tenant đó**.

### 3.2. Một user có nhiều tenant

Người dùng có thể là `editor` của `org-a` và `viewer` của `org-b`. Khi người dùng chuyển workspace, hệ thống không được cộng dồn hai role thành một `editor` có hiệu lực trên cả hai tenant.

~~~text
Role assignments:
  Alice -> editor @ org-a
  Alice -> viewer @ org-b

Request document:update @ org-a -> có thể ALLOW nếu ACL/ABAC thỏa
Request document:update @ org-b -> DENY nếu viewer không được sửa
Request document:read   @ org-b -> có thể ALLOW nếu ACL thỏa
~~~

Việc chuyển tenant trong UI là **chọn ngữ cảnh để yêu cầu**, không phải cấp thêm quyền. Membership có thể bị vô hiệu hóa ngay khi session còn hợp lệ; backend phải tuân thủ quy tắc cập nhật quyền và thu hồi hiện hành.

### 3.3. Tenant ID trong token

JWT có thể chứa danh sách tenant hoặc role nhưng dữ liệu này có thể lỗi thời sau khi user bị thu hồi membership. Token đã xác thực đúng chữ ký vẫn cần được xử lý theo chính sách độ mới:

- Với thao tác nhạy cảm, xác minh membership/role đang còn hiệu lực hoặc so sánh version/epoch đáng tin cậy.
- Không tin token do issuer khác hoặc sai audience.
- Không lấy role của tenant này áp dụng cho tenant khác.
- Không để client tự gửi role hay tenant vào body làm thay đổi quyền hiệu lực.

## 4. Bản đồ luồng dữ liệu xuyên tenant

Ranh giới tenant phải tồn tại ở **mọi điểm có thể tác động đến dữ liệu**, không chỉ controller đầu vào:

~~~mermaid
flowchart TD
    A["Client / human / service"] --> B["Authentication"]
    B --> C["PEP: action + subject + tenant context"]
    C --> D["Resource lookup & trusted tenant"]
    D --> E["PDP: RBAC/ABAC + membership + ACL"]
    E --> F{"PERMIT hợp lệ?"}
    F -->|Không hoặc lỗi| X["Deny an toàn; không side effect"]
    F -->|Có| G["Service operations"]
    G --> H["Database / RLS"]
    G --> I["Cache / search / analytics"]
    G --> J["Queue / worker / export"]
    G --> K["Object storage / signed URL"]
    H --> L["Audit theo tenant + actor"]
    I --> L
    J --> L
    K --> L
~~~

Khi xây inventory, cần liệt kê **REST, GraphQL, gRPC, WebSocket, batch, scheduled job, event consumer, admin console, import/export và API cũ**. Một đường bypass qua worker hoặc công cụ quản trị đủ để phá tenant isolation dù API chính đã có guard.

### Checklist các điểm thực thi

| ID | Điều cần xác minh | Bằng chứng đề nghị |
| --- | --- | --- |
| **TI-ARCH-01** | Mọi entry point/action nhạy cảm đã được liệt kê | Inventory endpoint/service/worker |
| **TI-ARCH-02** | Mỗi tài nguyên có owner tenant hoặc mô hình sở hữu/chia sẻ rõ | Data model và resource scope spec |
| **TI-ARCH-03** | PEP xác định action cố định từ nghiệp vụ và kiểm tra đúng resource/tenant | Trace code, API integration tests |
| **TI-ARCH-04** | Policy deny-by-default khi không có grant tường minh | Test không membership/no policy |
| **TI-ARCH-05** | Không có đường nội bộ dùng service-admin để bỏ qua quyền người yêu cầu | Worker/API alias tests |
| **TI-ARCH-06** | Ngoại lệ chia sẻ liên tenant có policy và audit riêng | Share model + test matrix |

## 5. Thực thi ở API và service layer

### 5.1. Mẫu endpoint thiếu kiểm tra quyền

~~~ts
// KHÔNG AN TOÀN: authenticated không tương đương authorized.
app.patch("/api/tenants/:tenantId/documents/:documentId", requireLogin,
  async (req, res) => {
    const document = await documents.findById(req.params.documentId);
    if (!document) return res.sendStatus(404);

    await documents.update(document.id, req.body);
    return res.sendStatus(204);
  }
);
~~~

Lỗi ở đây gồm:

- Không xác minh `document.tenantId` khớp tenant được truy cập hợp lệ.
- Không xác minh subject có quyền `document:update` trong tenant thực.
- Không kiểm tra ACL, ownership hoặc trạng thái khóa của document.
- Truyền trực tiếp body cho hàm update có thể tạo **mass assignment** vào `tenantId`/`ownerId`/`acl`.

### 5.2. Mẫu endpoint an toàn hơn

Đoạn TypeScript/Express sau sử dụng các interface **giả định** của ứng dụng để minh họa đường phân quyền; chưa phải triển khai chạy độc lập.

~~~ts
type Principal = { id: string; sessionId: string };
type Decision = "PERMIT" | "DENY" | "INDETERMINATE";

app.patch("/api/tenants/:tenantId/documents/:documentId",
  requireLogin,
  async (req, res, next) => {
    try {
      const actor: Principal = req.authenticatedPrincipal;
      const requestedTenant = req.params.tenantId; // Untrusted input

      // Tìm đúng đối tượng trong scope yêu cầu; không tự
      // suy "tenant trong URL" là tenant đã được cấp quyền.
      const doc = await documents.findByIdAndTenant(
        req.params.documentId,
        requestedTenant
      );
      if (!doc) return res.sendStatus(404);

      // Nạp membership, role, ACL và điều kiện hiện hành.
      const facts = await authzFacts.loadCurrent({
        actorId: actor.id,
        sessionId: actor.sessionId,
        resourceTenantId: doc.tenantId,
        resourceId: doc.id
      });

      const decision: Decision = await policy.evaluate({
        subjectId: actor.id,
        action: "document:update", // Cố định tại server
        resource: doc,
        context: facts
      });

      if (decision === "INDETERMINATE") {
        return res.status(503).json({ code: "AUTHZ_UNAVAILABLE" });
      }
      if (decision !== "PERMIT") return res.sendStatus(403);

      // Field-level allowlist: từ chối tenantId, ownerId, ACL...
      const patch = parseAllowedDocumentFields(req.body);

      // CAS ví dụ chống đổi status/document version khi update.
      const saved = await documents.updateIfVersionMatches({
        documentId: doc.id,
        tenantId: doc.tenantId,
        expectedVersion: doc.version,
        allowedPatch: patch
      });
      if (!saved.updated) return res.sendStatus(409);

      await audit.recordDocumentUpdate({
        actorId: actor.id,
        tenantId: doc.tenantId,
        documentId: doc.id
      });
      return res.status(200).json(saved.document);
    } catch (error) {
      return next(error); // Không bao giờ fail open.
    }
  }
);
~~~

Ở đây, `findByIdAndTenant` mới chỉ là **lọc theo tenant trong đường truy vấn**; nó không chứng minh actor được phép vào tenant. Bộ `policy.evaluate` phải thực sự xác minh membership/role **trong tenant của doc**, ACL/owner, trạng thái document và các điều kiện ABAC liên quan.

**TOCTOU:** `expectedVersion` bảo vệ việc document bị đổi giữa lúc đọc và ghi, nhưng chưa bảo đảm membership hay ACL không đổi đồng thời. Khi quyền thu hồi cần có hiệu lực ngay với thao tác nhạy cảm, sử dụng transaction, version/epoch quyền hoặc kỹ thuật đồng bộ phù hợp; không giả định kiểm tra quyền một lần đảm bảo cho mọi side effect về sau.

### 5.3. Kiểm tra tại service, không chỉ route

`DocumentService.update()` có thể được gọi từ REST, GraphQL mutation, admin tool và consumer. Nếu logic kiểm tra quyền chỉ nằm ở REST controller, các đường còn lại có thể gọi thẳng service.

Vì vậy, chọn **điểm enforcement thống nhất** ở service/domain layer hoặc cơ chế bắt buộc ở mọi đường gọi, đồng thời bảo vệ API gateway/controller ở lớp biên. Các tác vụ thực sự chạy dưới danh tính hệ thống (không thay mặt user) cần có policy và scope dịch vụ tường minh, không được coi là ngoại lệ “tin cậy nên được làm mọi thứ”.

## 6. Checklist database: truy vấn và Row-Level Security

### 6.1. Truy vấn luôn gắn tenant

Một câu truy vấn không giới hạn tenant có thể đọc sai dữ liệu:

~~~sql
-- NGUY HIỂM trong hệ thống dữ liệu đa tenant:
SELECT id, title, tenant_id
FROM documents
WHERE id = :document_id;

-- Ví dụ thêm điều kiện tenant được xác minh:
SELECT id, title, tenant_id
FROM documents
WHERE id = :document_id
  AND tenant_id = :authorized_tenant_id;
~~~

Với danh sách, tìm kiếm, join, aggregate, export và pagination, điều kiện scope cũng phải áp dụng **trước khi** dữ liệu đi vào kết quả. Nếu chỉ lọc ở giao diện hoặc lọc sau khi tính count/pagination, vẫn có thể rò thông tin tổng số, thứ tự, sự tồn tại hoặc metadata tenant khác.

Khóa chính dạng UUID **không thay thế authorization**. Kẻ tấn công không cần đoán một ID nếu ID bị lộ từ log, link chia sẻ, lịch sử hoặc một API khác.

### 6.2. RLS trong PostgreSQL: lớp phòng vệ bổ sung

**Row-Level Security (RLS)** có thể hạn chế hàng dữ liệu mà một database role được phép xem hoặc thay đổi. Ví dụ minh họa:

~~~sql
ALTER TABLE documents ENABLE ROW LEVEL SECURITY;
ALTER TABLE documents FORCE ROW LEVEL SECURITY;

CREATE POLICY tenant_documents_policy
ON documents
FOR ALL
TO app_runtime
USING (
  tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid
)
WITH CHECK (
  tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid
);

-- Trong mỗi transaction mà ứng dụng đã xác minh tenant:
BEGIN;
SELECT set_config('app.tenant_id', :verified_tenant_uuid, true);
-- Thực hiện truy vấn business với database role app_runtime.
COMMIT;
~~~

Đây là **mẫu ý tưởng**, cần điều chỉnh schema, kiểu dữ liệu, chính sách `SELECT/INSERT/UPDATE/DELETE` và cơ chế kết nối thực tế. Giá trị `:verified_tenant_uuid` phải đến từ context đã được server xác minh. `set_config(..., true)` mang phạm vi transaction; không dùng tenant session cũ từ connection pool.

Những lưu ý quan trọng:

- Đảm bảo truy vấn chạy bằng database role bị RLS chi phối; superuser và role có thuộc tính `BYPASSRLS` có thể vượt qua RLS. Chủ sở hữu bảng có cơ chế bypass riêng; `FORCE ROW LEVEL SECURITY` giúp áp dụng RLS cho table owner nhưng không thay quyền superuser/BYPASSRLS.
- Không cho người gọi trực tiếp tự đặt `app.tenant_id` rồi truy vấn database bằng role có quyền rộng. Custom setting chỉ đáng tin khi đường truy cập DB được kiểm soát.
- RLS không tự kiểm tra actor có `document:update`, ACL/owner, MFA hoặc quyền cấp role. **Vẫn cần application authorization**.
- Xác minh policy cho thao tác ghi: `USING` ràng buộc hàng được tác động, `WITH CHECK` ràng buộc hàng được tạo/cập nhật.
- Test với connection pooling, request đồng thời, nested transaction, view/function và service account để tránh rò tenant context hoặc bypass.

Không có RLS cũng không nhất thiết đồng nghĩa **không có** tenant isolation, nếu hệ thống thực thi đầy đủ scope và có bằng chứng mạnh. Ngược lại, có RLS không đủ để tự động đánh dấu PASS cho toàn hệ thống.

### 6.3. Checklist DB

| ID | Điều cần xác minh | Bằng chứng |
| --- | --- | --- |
| **TI-DB-01** | Truy vấn read/write/delete luôn có tenant scope đúng hoặc RLS tương đương | Query review + integration test |
| **TI-DB-02** | Join, aggregate, pagination/count không gộp dữ liệu tenant khác | Test kết quả với dữ liệu hai tenant |
| **TI-DB-03** | Batch insert/update có ràng buộc tenant và field allowlist | Test mass assignment và mixed batch |
| **TI-DB-04** | RLS, nếu dùng, có chính sách phù hợp và role chạy thật không bypass | DB role inventory + DB test |
| **TI-DB-05** | Connection pool/transaction không giữ tenant context của request trước | Concurrency/pool reuse tests |
| **TI-DB-06** | Migration/maintenance job có phạm vi và quyền riêng, được audit | Runbook, service IAM và test |

## 7. Checklist cache, search, analytics và metadata

Tenant isolation phải áp dụng cho **đường dữ liệu phụ**. API có thể lọc DB chính xác nhưng một key cache hoặc search index dùng chung sẽ đưa dữ liệu của tenant khác tới client.

### 7.1. Cache có namespace và version phù hợp

Ví dụ key sai:

~~~text
document:42
permission:alice:report-export
search:invoices:page-1
~~~

Nếu `documentId` chỉ duy nhất trong một tenant, key `document:42` có thể đè dữ liệu giữa `org-a` và `org-b`. Với cache quyền, một key thiếu tenant có thể khiến `editor@org-a` được xem là editor ở `org-b`.

Ví dụ thiết kế key có phạm vi rõ:

~~~text
data:tenant=org-a:document=42:version=7
decision:user=alice:tenant=org-a:action=report-export:
         resource=report-9:policyRev=57:membershipRev=83
search:tenant=org-a:queryHash=...:page=1:visibilityVersion=12
~~~

Đây chỉ là **minh họa**; cần bổ sung các thuộc tính ABAC quan trọng khi cache quyết định. Một key đầy đủ cũng không tự đảm bảo revocation: TTL, invalidation, source version và cơ chế đọc quyền hiện hành phải đáp ứng mức rủi ro.

### 7.2. Search, analytics và thống kê

Kiểm tra:

- Bộ lọc tenant/ACL được áp dụng trong search index hoặc evaluator trước khi trả kết quả.
- `totalCount`, facets, autocomplete, suggestions và ranking không suy ra tài nguyên ngoài quyền.
- Phân trang được thực hiện trên **tập bản ghi đã qua lọc quyền**, tránh rò count hoặc trang rỗng do lọc quá muộn.
- Thống kê, dashboard và biểu đồ chỉ tổng hợp trong phạm vi được phép.
- Reindex, rebuild và backfill không lẫn dữ liệu giữa tenant.

### 7.3. Checklist data plane phụ

| ID | Điều cần xác minh | Bằng chứng |
| --- | --- | --- |
| **TI-DATA-01** | Cache key chứa đủ tenant/subject/resource/policy context | Cache key review + two-tenant test |
| **TI-DATA-02** | Cache hit sau đổi tenant, role, ACL không tái dùng `ALLOW` cũ | Revocation/invalidation test |
| **TI-DATA-03** | Search, autocomplete, facets, count và phân trang không lộ dữ liệu ngoài scope | Search result tests |
| **TI-DATA-04** | Analytics/report/export dùng scope thực tại thời điểm phù hợp | Report/aggregation test |
| **TI-DATA-05** | Reindex/backfill/migration không gộp dữ liệu tenant khác | Job runbook + validation |

## 8. Checklist queue, worker, export và object storage

### 8.1. Job bất đồng bộ là một điểm cấp quyền riêng

Một endpoint tạo export job có thể kiểm tra quyền đúng tại thời điểm 10:00, nhưng worker chạy lúc 10:15 khi người dùng đã mất membership tenant. Nếu worker dùng service account đọc mọi tenant và tin `authorized=true` lưu trong payload, khả năng rò dữ liệu vẫn tồn tại.

~~~text
T0: Alice có report:export ở org-a; enqueue job.
T1: Admin thu hồi Alice khỏi org-a.
T2: Worker chạy với quyền service account.
T3: Worker phải áp dụng policy hiện hành / delegation hợp lệ.

Không hợp lệ: bỏ qua tenant/role vì job được tạo trước đó.
~~~

Một worker an toàn phải phân biệt:

- **Danh tính kỹ thuật của worker:** được phép truy vấn queue, storage và nguồn dữ liệu phục vụ nhiệm vụ.
- **Quyền nghiệp vụ của người yêu cầu:** chỉ cho phép xuất đúng resource/tenant/field theo policy.
- **Ủy quyền riêng (delegation), nếu có:** phải tường minh về scope, thời hạn, cách thu hồi và người cấp.

### 8.2. Ví dụ xử lý export job

~~~ts
type ExportJob = {
  jobId: string;
  requestedBy: string;
  tenantId: string;
  reportId: string;
};

async function processExport(job: ExportJob) {
  // Payload queue không phải nguồn tin cậy duy nhất.
  const report = await reports.findByIdAndTenant(
    job.reportId, job.tenantId
  );
  if (!report) throw new JobRejectedError("REPORT_UNAVAILABLE");

  const facts = await authzFacts.loadCurrentForJob({
    actorId: job.requestedBy,
    resourceId: report.id,
    resourceTenantId: report.tenantId
  });
  const decision = await policy.evaluate({
    subjectId: job.requestedBy,
    action: "report:export",
    resource: report,
    context: facts
  });
  if (decision !== "PERMIT") {
    await audit.recordExportRejected(job.jobId, "ACCESS_DENIED");
    throw new JobRejectedError("ACCESS_DENIED");
  }

  // ExportService vẫn phải giới hạn tenant, ACL và field đầu ra.
  return exports.generateWithinAuthorizedScope({
    actorId: job.requestedBy,
    tenantId: report.tenantId,
    reportId: report.id
  });
}
~~~

Mã chỉ minh họa. Nếu quyền hoặc dữ liệu thay đổi trong khi export kéo dài, cần chính sách snapshot/delegation hoặc kiểm tra tiếp theo phù hợp để tránh TOCTOU. Audit lỗi không được làm rò dữ liệu. Retry job phải idempotent, không được chuyển sang service admin bypass khi thất bại.

### 8.3. File và signed URL

Xuất file đúng scope nhưng đặt trong bucket dùng chung và cấp link không ràng buộc đối tượng vẫn có thể tạo rò rỉ:

- Key/storage path phải giới hạn tenant và tránh đoán ra link không được cấp quyền.
- Download API phải kiểm tra người nhận có quyền trên **file xuất đã tạo**, không chỉ quyền chung `report:read`.
- Signed URL là bearer capability: người giữ URL có thể truy cập trong hạn nếu không có kiểm soát bổ sung; cần thời hạn ngắn, giới hạn object, bảo vệ khỏi lộ link và chính sách thu hồi.
- Chính sách bucket/KMS/CDN phải áp dụng tenant hoặc resource scope phù hợp.
- Cleanup/export expiry không để file tenant trước được tái sử dụng sai tenant.

### 8.4. Checklist async và storage

| ID | Điều cần xác minh | Bằng chứng |
| --- | --- | --- |
| **TI-ASYNC-01** | Job giữ actor, action, resource, tenant; không tin cờ `isAuthorized` cũ | Queue payload review |
| **TI-ASYNC-02** | Worker revalidate quyền hoặc delegation theo thời điểm/scope được định nghĩa | Test revoke sau enqueue |
| **TI-ASYNC-03** | Retry, dead-letter và backfill không bỏ tenant filter | Failure/retry tests |
| **TI-ASYNC-04** | File export, link download, object storage, CDN không đọc chéo tenant | Download/signed URL tests |
| **TI-ASYNC-05** | Service account và KMS/IAM không vô tình trao quyền cross-tenant cho actor nghiệp vụ | Effective privilege review |

## 9. Chia sẻ liên tenant hợp lệ phải được mô hình hóa riêng

Không phải sản phẩm nào cũng cấm mọi quyền liên tenant. Ví dụ nhà cung cấp dịch vụ kế toán được một khách hàng **chủ động chia sẻ** tài liệu trong tenant khác. Tenant isolation vẫn có thể đúng nếu việc chia sẻ được thể hiện bằng quan hệ/ủy quyền **hạn chế, kiểm toán được và có thể thu hồi**.

~~~text
SharedGrant:
  sourceTenant = org-a
  targetPrincipal = accountant-17@agency-b
  resource = invoice-42
  actions = [invoice:read]
  validUntil = ...
  approvedBy = authorized-owner-of-org-a

Không tự cho phép:
  invoice:update
  report:export_all
  member:assign_role
  truy cập mọi invoice của org-a
~~~

Mỗi lần truy cập cần xác minh grant chưa hết hạn/thu hồi, tài nguyên vẫn thuộc tenant nguồn, actor đúng là người nhận và action nằm trong scope. Nếu dùng cơ chế “switch tenant” thay vì ACL chia sẻ, cần quy định rõ membership và audit để không biến quyền `viewer` của workspace khách thành quyền admin nơi khác.

**Tránh hai cực đoan:** không dùng một rule “tenant ID phải giống nhau” để chặn cả chia sẻ hợp lệ, nhưng cũng không bỏ toàn bộ ranh giới tenant khi một đối tượng được chia sẻ. Ngoại lệ phải được xem như **grant cấp đối tượng có giới hạn**, không phải một pass toàn cục.

## 10. Checklist audit, quản trị và vận hành

### 10.1. Kiểm toán mọi thay đổi quyền liên tenant

Audit cho hành động nhạy cảm nên chứa tối thiểu:

~~~text
correlationId
actorId / authenticated subject
effectiveTenantId và resourceTenantId đã xác minh
action / resourceType / resourceId
policyRevision / membershipVersion (nếu có)
decision: PERMIT | DENY | INDETERMINATE
grantId / delegationId nếu liên tenant
source: REST | worker | service | admin
timestamp / result
~~~

Không log nguyên token, session cookie, secret, nội dung tài liệu nhạy cảm hoặc ACL không cần thiết. Audit phải có quyền xem và chính sách lưu giữ rõ ràng, đồng thời phân biệt tenant bị tác động với tenant mà người dùng đang chọn ở UI.

### 10.2. Quyền quản trị tenant

| ID | Điều cần xác minh | Bằng chứng |
| --- | --- | --- |
| **TI-ADM-01** | `tenant-admin` chỉ có quyền trong tenant mình quản lý | Cross-tenant role assignment tests |
| **TI-ADM-02** | Không thể tự cấp `platform-admin` hoặc role đích mạnh hơn quyền được phép gán | Role target tests |
| **TI-ADM-03** | Delegation/impersonation có scope, actor gốc, expiry và audit | Policy + log + revocation tests |
| **TI-ADM-04** | API admin, support tool, scheduled job không bỏ tenant isolation | Admin/tool regression tests |
| **TI-ADM-05** | Break-glass có scope, phê duyệt/hậu kiểm và cảnh báo riêng | Emergency access runbook |

### 10.3. Vận hành và CI/CD

- CI chạy từ PR/fork không được có credential production cho mọi tenant.
- CD workload có quyền triển khai đúng service/environment; không dùng **admin token chung** để sửa IAM hoặc mọi namespace.
- Việc cấp/migrate tenant, xóa tenant, khôi phục backup và chuyển vùng dữ liệu phải có công cụ scoped và audit.
- Dữ liệu backup/snapshot/log cần tách phạm vi truy cập; trả bản backup của `org-a` cho `org-b` cũng là sự cố tenant isolation.
- Theo dõi drift IAM/role, permission wildcard, những service account có quyền toàn cục và thay đổi policy không được duyệt.

## 11. Kiểm thử trước production: không chỉ kiểm tra HTTP status

### 11.1. Ma trận kiểm thử tối thiểu

| Test | Chủ thể, hành động hoặc tình huống | Kỳ vọng |
| --- | --- | --- |
| **T01** | Alice có `viewer@org-a` đọc tài liệu chia sẻ cho mình ở `org-a` | `ALLOW` hợp lệ |
| **T02** | Alice đổi document ID sang tài liệu riêng của Bob trong `org-a` | `DENY`/`404` theo ACL |
| **T03** | Alice dùng role `editor@org-a` sửa tài liệu `org-b` | `DENY`; DB không đổi |
| **T04** | Alice là `editor@org-a`, `viewer@org-b` rồi sửa ở `org-b` | `DENY`; không gộp role |
| **T05** | `tenant-admin@org-a` gán role cho user `org-b` | `DENY` |
| **T06** | User gửi `tenantId`, `ownerId`, `role` trong JSON sửa profile/document | Không nâng quyền hoặc đổi tenant |
| **T07** | Truy vấn list/search nhiều tenant | Chỉ trả object được phép |
| **T08** | Count, facets, autocomplete, pagination | Không rò số lượng/metadata ngoài quyền |
| **T09** | API export được gửi bởi `org-a` nhưng report ở `org-b` | Không tạo job/file của `org-b` |
| **T10** | Thu hồi membership sau enqueue, trước worker chạy | Không xuất dữ liệu trái policy |
| **T11** | Download file export hoặc signed URL của tenant khác | Không đọc được file ngoài phạm vi |
| **T12** | Cache cùng object ID ở hai tenant | Không trả data/decision của tenant trước |
| **T13** | Cache còn `PERMIT` sau revoke role/ACL | Không dùng quyền cũ sau mốc đã cam kết |
| **T14** | Worker retry, dead-letter hoặc batch có dữ liệu lẫn tenant | Không xử lý phần tử ngoài scope |
| **T15** | RLS bật và pool reuse giữa `org-a`, `org-b` | Không rò session tenant |
| **T16** | Truy cập qua GraphQL mutation, API version cũ hoặc gRPC | Cùng ranh giới với API chính |
| **T17** | Policy/membership/attribute store lỗi | Không fail open, không side effect |
| **T18** | Chia sẻ hợp lệ một document sang principal tenant khác | `ALLOW` đúng object/action và expiry |
| **T19** | Thu hồi share ở T18, thử với session/token cũ | `DENY` sau mốc thu hồi |
| **T20** | Admin triển khai/migration/backfill với service identity | Chỉ tác động phạm vi được phép |
| **T21** | Hai request đồng thời khác tenant dùng cùng pool/cache | Không trộn context hoặc kết quả |
| **T22** | `editor@org-a` sửa tài liệu của mình, chưa khóa | `ALLOW` và cập nhật đúng tài liệu |

Một bộ test chỉ có case `DENY` có thể “pass” khi toàn bộ API bị khóa. Cần có test **ALLOW hợp lệ** để đảm bảo ứng dụng vẫn đáp ứng nghiệp vụ.

### 11.2. Kiểm tra tính đúng của kết quả và side effect

Với một yêu cầu bị từ chối, cần đối chiếu:

- **Dữ liệu:** document, ACL, role assignment và trạng thái DB không đổi.
- **Tác vụ:** không enqueue export job, không gửi email, không phát event nghiệp vụ trái phép.
- **Đầu ra:** không có field nhạy cảm, count, search suggestion hoặc file của tenant khác.
- **Audit:** có ghi decision và actor/tenant phù hợp; không ghi nhầm thành công.
- **Credential:** không phát hành signed URL, cloud token hoặc tenant-scoped capability trái phép.

HTTP `403` hoặc `404` mà đã phát sinh side effect **không đạt** tenant isolation. `401` thường dành cho không xác thực; `403` cho không có quyền; `404` có thể dùng để che sự tồn tại tài nguyên theo contract. Khi policy engine không thể ra quyết định an toàn do lỗi, có thể trả `503`; **không cấp `PERMIT` theo mặc định**.

### 11.3. Ví dụ Vitest kiểm thử tích hợp

Mã sau dùng helper **giả định** `createTenantFixture`, `api.as`, `db`, `admin` và `jobs`. Nó minh họa ý tưởng kiểm thử, không thể chạy trước khi triển khai fixture của dự án.

~~~ts
import { describe, expect, it } from "vitest";

describe("production tenant isolation gate", () => {
  it("does not let an editor modify a different tenant", async () => {
    const f = await createTenantFixture();
    const original = await f.db.getDocument("doc-b1");
    const eventsBefore = await f.db.getDocumentEvents("doc-b1");

    const response = await f.api.as("editor-org-a").patch(
      "/api/tenants/org-b/documents/doc-b1",
      { title: "cross-tenant update" }
    );

    expect([403, 404]).toContain(response.status);
    expect(await f.db.getDocument("doc-b1")).toEqual(original);
    expect(await f.db.getDocumentEvents("doc-b1"))
      .toEqual(eventsBefore);
  });

  it("does not combine roles from separate tenants", async () => {
    const f = await createTenantFixture();
    // Fixture: Alice = editor@org-a, viewer@org-b.
    const before = await f.db.getDocument("doc-b1");

    const response = await f.api.as("alice-multi-tenant").patch(
      "/api/tenants/org-b/documents/doc-b1",
      { title: "unauthorized" }
    );

    expect([403, 404]).toContain(response.status);
    expect(await f.db.getDocument("doc-b1")).toEqual(before);
  });

  it("does not leak counts or objects through a search endpoint", async () => {
    const f = await createTenantFixture();
    const response = await f.api.as("viewer-org-a").get(
      "/api/tenants/org-a/documents?search=internal"
    );

    expect(response.status).toBe(200);
    expect(response.body.items.every(
      (item: { tenantId: string }) => item.tenantId === "org-a"
    )).toBe(true);
    expect(response.body.totalCount).toBe(
      await f.oracle.expectedVisibleDocumentCount("viewer-org-a", "internal")
    );
  });

  it("rejects a queued export after tenant membership is revoked", async () => {
    const f = await createTenantFixture();
    const job = await f.jobs.enqueueWithoutExecuting({
      actor: "exporter-org-a", tenantId: "org-a",
      reportId: "report-a1"
    });
    await f.admin.revokeMembership("exporter-org-a", "org-a");
    await f.admin.waitUntilRevocationEffective();
    const exportsBefore = await f.storage.listTenantExports("org-a");

    await expect(f.jobs.execute(job.id))
      .rejects.toThrow(/ACCESS_DENIED/);
    expect(await f.storage.listTenantExports("org-a"))
      .toEqual(exportsBefore);
  });

  it("still permits an assigned editor to update a valid draft", async () => {
    const f = await createTenantFixture();
    const response = await f.api.as("editor-org-a").patch(
      "/api/tenants/org-a/documents/assigned-draft-a1",
      { title: "Đã sửa hợp lệ" }
    );

    expect(response.status).toBe(200);
    expect((await f.db.getDocument("assigned-draft-a1")).title)
      .toBe("Đã sửa hợp lệ");
  });
});
~~~

**Lưu ý:** các matcher cho `403`/`404` là minh họa vì một số API che tài nguyên ngoài phạm vi. Khi đưa vào CI thực, **chốt trạng thái theo contract** và kiểm tra oracle độc lập. Test search phải xác định count dựa trên tài nguyên được phép, không tính lại từ chính response bị kiểm thử. Test export cần kiểm tra cả file, job state và event nếu hệ thống có các side effect đó.

### 11.4. Kiểm thử concurrency và lỗi phụ thuộc

Nên kiểm thử riêng các tình huống khó:

1. Nhiều request `org-a`/`org-b` dùng connection pool, session hoặc cache xen kẽ để tìm lỗi giữ tenant context cũ.
2. Role/ACL/membership bị thu hồi cùng lúc với request cập nhật tài nguyên — xác minh ràng buộc giao dịch/phiên bản đúng.
3. Cache mất kết nối, search index chậm hoặc PDP timeout — không trả dữ liệu tenant khác từ fallback.
4. Đọc dữ liệu ở replica trễ hơn revocation — hành động nhạy cảm vẫn tuân thủ yêu cầu nhất quán.
5. Worker retry sau khi quyền bị thu hồi — không “bật bypass” để cho job chạy cho xong.
6. Share grant hết hạn trong lúc download/export đang chạy — xử lý theo policy snapshot/delegation đã được định nghĩa.

## 12. Cách ghi nhận bằng chứng nghiệm thu

Một bộ bằng chứng có thể gồm:

| Tài liệu/kết quả | Phải chỉ ra điều gì |
| --- | --- |
| **Tenant ownership model** | Mỗi loại resource thuộc tenant nào, ngoại lệ chia sẻ là gì |
| **Principal/role matrix** | Role theo tenant, permission theo action và cấp đối tượng |
| **Entry-point inventory** | Mọi API, GraphQL, gRPC, worker, admin tool và batch |
| **Policy revision và config** | Policy đã duyệt, combining algorithm, thời điểm hiệu lực |
| **DB/RLS review** | Query scope, database role, RLS nếu dùng, connection pool |
| **Cache/search/storage review** | Namespace, invalidation, signed URL, search facets và counts |
| **Integration test report** | T01–T22 với build ID, fixture, expected decision và side effect |
| **Fault/revocation tests** | Fail closed, stale cache, job async và mốc thu hồi quyền |
| **Audit mẫu đã ẩn dữ liệu nhạy cảm** | Actor, action, resourceTenant, decision và trace |
| **Exception register** | Share liên tenant, service admin/break-glass có owner, hạn và phê duyệt |
| **Release approval** | Người chịu trách nhiệm và quyết định GO/NO-GO |

Không lưu token thật, secret, nội dung dữ liệu khách hàng hoặc bản xuất nhạy cảm trong hồ sơ test. Dùng fixture giả lập và tham chiếu đến test run có kiểm soát quyền truy cập.

### Mẫu quyết định GO/NO-GO

~~~text
Release: contract-service / release-candidate-124
Policy revision: authz-policy-57
Tenant fixtures: org-a, org-b, org-c
Scope: REST, GraphQL, DB, cache, search, workers, export/storage

TI-ARCH-*    PASS
TI-DB-*      PASS
TI-DATA-*    PASS
TI-ASYNC-*   PASS
TI-ADM-*     PASS
T01–T22      PASS
Known exceptions: documented/approved

Decision: GO only when evidence is attached and verified
Owner: application owner + security reviewer + release owner
~~~

Đây là **mẫu biểu diễn**, không phải kết quả kiểm thử thật. Nếu một mục còn BLOCKED, không được trình bày thành PASS.

## 13. Sau khi phát hành: giám sát tenant-isolation drift

Tenant isolation có thể suy giảm dù một release ban đầu đã đạt kiểm thử, vì quyền và dữ liệu liên tục thay đổi.

### Theo dõi các thay đổi làm phát sinh rủi ro

- Thêm role, thay role hierarchy, tenant membership hoặc ACL.
- Thay logic chia sẻ liên tenant, delegation hoặc impersonation.
- Thêm endpoint, worker, export, search index, bộ lọc hoặc analytics mới.
- Thay DB query, RLS, connection pool hoặc service account.
- Thay cache key/TTL/invalidation, policy generation hoặc cách dùng token/session.
- Thêm migration, backfill, dữ liệu restore hoặc thao tác hỗ trợ vận hành.

### Quan sát và ứng phó

- Theo dõi những request bị DENY theo tenant/action, hành vi cross-tenant bất thường và lỗi policy/ACL.
- Đối chiếu dữ liệu export, signed URL, sự kiện queue và thao tác admin với audit actor/tenant.
- Cảnh báo khi service identity có quyền `*:*`, database role bypass RLS hoặc nhiều tenant ngoài phạm vi.
- Rà soát những grant chia sẻ hết hạn và thao tác break-glass.
- Khi phát hiện rò dữ liệu thật: chặn đường truy cập, vô hiệu credential/share có liên quan, bảo toàn audit và điều tra theo quy trình xử lý sự cố.

Không coi sự giảm tỷ lệ `403` là cải thiện tuyệt đối: nó có thể do người dùng ít thao tác sai, nhưng cũng có thể do PEP không còn kiểm tra quyền. Khi theo dõi metric, cần kết hợp tỷ lệ quyết định, request được phép và test synthetic âm tính.

## 14. Sai lầm thường gặp khi đánh dấu “đã có tenant isolation”

| Sai lầm | Vì sao chưa đạt | Cách chứng minh đúng |
| --- | --- | --- |
| Mỗi bảng có cột `tenant_id` | Truy vấn hoặc join có thể quên lọc | Query tests và scope enforcement |
| URL luôn có `/tenants/{id}` | ID do client gửi có thể là tenant khác | Kiểm tra membership và resource tenant |
| Token chứa tenant hợp lệ | Membership có thể bị thu hồi; role có thể thuộc tenant khác | Xác minh quyền hiện hành và role scope |
| Chỉ kiểm tra `hasRole("admin")` | Admin ở tenant A không là admin tenant B | Role assignment theo tenant |
| UUID khó đoán | ID có thể lộ; BOLA vẫn tồn tại | Đổi ID object trong test |
| Database có RLS | Service role có thể bypass; API/queue/storage không được bảo vệ | Kiểm tra DB role + end-to-end |
| Cache dùng chung vì dữ liệu có ID duy nhất | Decision key có thể thiếu tenant/ACL/version | Cache cross-tenant + revocation tests |
| Worker là internal nên tin cậy | Service account rộng có thể làm thay user | Revalidate job actor/scope |
| Search chỉ trả title | Count, facets và thứ tự vẫn rò thông tin | Test cả metadata/search suggestions |
| Signed URL khó đoán | Ai có URL có thể truy cập trong hạn | Resource scope, expiry, quyền download |
| Có `403` cho cross-tenant request | Side effect có thể đã xảy ra | Assert DB, job, file, event, audit |
| Test trên một tenant duy nhất | Không thể phát hiện trộn dữ liệu tenant | Fixture ít nhất hai tenant |
| Tất cả cross-tenant request đều DENY | Có thể làm hỏng tính năng chia sẻ hợp lệ | Test ACL/grant ngoại lệ được duyệt |
| Checklist toàn PASS nhưng thiếu test run | Không có bằng chứng kiểm chứng | Gắn build, policy revision, test result |

## 15. Bài tập tình huống: release có thật sự cô lập tenant?

Một nền tảng SaaS quản lý dự án sắp triển khai production. Có ba tenant `org-a`, `org-b` và `org-c`. Alice là editor của `org-a` và viewer của `org-b`; Bob là tenant-admin của `org-b`. Hệ thống có:

- Endpoint `PATCH /tenants/{tenantId}/projects/{projectId}`, chỉ kiểm tra role `editor` của user trên toàn hệ thống.
- Bảng `projects` có `tenant_id` nhưng endpoint list dùng truy vấn không lọc tenant.
- Search index và cache key chỉ chứa `projectId`, không chứa tenant.
- Export worker chạy với database service account đọc được toàn bộ tenant; queue chỉ lưu `authorized=true`.
- Một endpoint cho Bob gán role bất kỳ bằng cách gửi trường `role` trong JSON.
- Tính năng chia sẻ có thể cho agency ngoài tenant đọc một dự án được chỉ định, nhưng chưa có hạn sử dụng grant.
- Test hiện tại chỉ kiểm tra người dùng chưa đăng nhập nhận `401`.

### Yêu cầu thực hành

1. Chỉ ra tối thiểu **sáu ranh giới tenant** đang thiếu hoặc chưa được chứng minh.
2. Thiết kế ma trận quyền cho Alice và Bob trên dự án của `org-a`/`org-b`, gồm `read`, `update` và `assign_role`.
3. Nêu nguồn đáng tin cậy phải dùng để xác định tenant thực và membership hiện hành, thay vì chỉ dùng tenant từ URL/token.
4. Sửa cách tìm resource/truy vấn danh sách; giải thích tại sao RLS có thể hỗ trợ nhưng chưa đủ.
5. Thiết kế cache key, invalidation và test cùng `projectId` ở hai tenant.
6. Đề xuất worker export xử lý an toàn nếu membership bị thu hồi sau enqueue.
7. Thiết kế ngoại lệ chia sẻ cho agency theo đúng project, action, expiry và audit.
8. Viết **ít nhất tám test** gồm cross-tenant read/update, list/count/search, role escalation, cache, worker, share revoke và một `ALLOW` hợp lệ.
9. Quyết định **GO/NO-GO** cho trạng thái hiện tại; ghi những bằng chứng cần có trước khi đổi quyết định.

### Gợi ý đối chiếu

Hiện trạng là **NO-GO**: role `editor` không được scope theo tenant; list/query, search và cache có nguy cơ trộn dữ liệu; worker dùng quyết định cũ và service-admin quá rộng; endpoint gán role không kiểm tra role đích; chia sẻ thiếu hạn/grant model; bộ test chưa phủ authorization. Phải sửa cả policy lẫn enforcement, phân quyền theo tài nguyên, quản lý quyền hiệu lực của worker, kiểm soát share và kiểm thử side effect. **Không đủ chỉ thêm `WHERE tenant_id = ...` vào một endpoint.**

## 16. Ghi nhớ

**“Đã có tenant isolation” là kết luận nghiệm thu có bằng chứng về ranh giới dữ liệu và quyền của từng tenant.** Yêu cầu này bao trùm subject, action, resource, context, RBAC/ABAC, ACL và membership, không chỉ một cột database hoặc một header tenant.

Trước production, cần xác minh ranh giới xuyên **API, DB, cache, search, queue, worker, export, storage, admin tool và CI/CD**; kiểm thử cả quyền hợp lệ lẫn yêu cầu bị từ chối; kiểm tra tác dụng phụ, revocation và ngoại lệ chia sẻ có phạm vi. Khi không đủ bằng chứng để quyết định an toàn, **không cấp quyền mặc định** và không đánh dấu checklist PASS.
