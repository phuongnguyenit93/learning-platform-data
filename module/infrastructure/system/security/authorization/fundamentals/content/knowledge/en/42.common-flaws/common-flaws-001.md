# Missing authorization check — lỗi thiếu kiểm tra phân quyền

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích **missing authorization check** là gì, vì sao một người dùng đã đăng nhập vẫn có thể truy cập hoặc thao tác trái phép.
- Xác định vị trí phải thực thi phân quyền theo **chủ thể, hành động, tài nguyên, ngữ cảnh** trong API, service, truy vấn dữ liệu và tác vụ chạy nền.
- Phân biệt thiếu kiểm tra chức năng (function-level), thiếu kiểm tra đối tượng (object-level), thiếu kiểm tra tenant và thiếu kiểm tra quyền ở cấp trường.
- Sửa các đoạn code có đường đi thiếu kiểm tra quyền, áp dụng **deny by default** và nguyên tắc **least privilege** tại server.
- Viết kiểm thử hồi quy phát hiện trường hợp API trả lời có vẻ đúng nhưng vẫn đọc, sửa dữ liệu hoặc phát sinh tác dụng phụ trái phép.

## 1. Missing authorization check là gì?

**Missing authorization check** xảy ra khi một điểm thực thi xử lý yêu cầu nhạy cảm mà **không xác minh chủ thể hiện tại có quyền thực hiện đúng hành động trên đúng tài nguyên trong ngữ cảnh hiện tại**. Lỗi cũng xảy ra khi một đường gọi, nhánh điều kiện, job hoặc endpoint mới bỏ qua bước kiểm tra quyền mà các đường khác đã thực hiện.

Cần phân biệt hai bước:

| Bước | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| **Authentication — xác thực** | Người gửi yêu cầu là ai? Phiên/token hợp lệ không? | Token hợp lệ thuộc về `alice` |
| **Authorization — phân quyền** | `alice` có được làm hành động đó trên tài nguyên đó, trong tenant và ngữ cảnh này, không? | `alice` có quyền `report:export` trên `report-42` của `org-a` không? |

Một JWT có chữ ký hợp lệ, một cookie phiên chưa hết hạn hoặc một HTTP request đã vượt qua middleware xác thực **không tự chứng minh** người dùng được cấp quyền thực hiện tất cả các chức năng.

Hệ thống có thể mô tả quyết định phân quyền bằng:

~~~text
authorize(subject, action, resource, context) -> ALLOW | DENY

subject: alice, roles theo tenant, trạng thái tài khoản
action:  report:export
resource: report-42, tenant, owner, status, classification
context: tenant hiệu lực, MFA, thời điểm, điều kiện nghiệp vụ
~~~

Nếu hệ thống chỉ kiểm tra `subject != null` rồi thực hiện `report:export`, bước quyết định `ALLOW` hay `DENY` đã bị bỏ qua.

### Minh họa: đăng nhập thành công nhưng không đủ quyền

Giả sử Bình chỉ là `viewer` trong tenant `org-a`. API cung cấp:

~~~http
POST /api/tenants/org-a/reports/report-42/export
Authorization: Bearer <token-cua-binh>
~~~

Bình đăng nhập hợp lệ, nhưng chính sách yêu cầu quyền `report:export`. Nếu server chỉ xác minh token và lập tức tạo file xuất, **lỗi là thiếu kiểm tra phân quyền**, dù response là `202 Accepted` và không có lỗi xác thực.

Để ngăn lỗi, backend cần xác nhận ít nhất: Bình còn hoạt động, có quyền `report:export`, report thuộc tenant đúng, điều kiện theo báo cáo/phiên được thỏa và thao tác được phép ở thời điểm thực hiện.

## 2. Vì sao lỗi thường bị bỏ sót?

Không phải ứng dụng nào cũng cố tình bỏ phân quyền. Nhiều lỗi xuất phát từ việc hệ thống có kiểm tra ở **một nơi** nhưng phần thực thi thực tế đi qua **đường khác**:

| Nguyên nhân | Dấu hiệu | Hậu quả |
| --- | --- | --- |
| Chỉ ẩn nút ở giao diện | Nút `Delete` không hiện với viewer nhưng URL vẫn gọi được | Gọi API trực tiếp để xóa |
| Middleware chỉ kiểm tra đăng nhập | Handler chạy nếu `req.user` tồn tại | Mọi user đã đăng nhập có thể gọi chức năng đặc quyền |
| Kiểm tra role chung mà bỏ tài nguyên | `hasRole("editor")` là điều kiện duy nhất | Editor của tenant A sửa đối tượng tenant B |
| Endpoint mới không gắn guard | `GET` có guard, `PATCH` hoặc route `/bulk` không có | Một biến thể API vượt qua chính sách |
| Kiểm tra ở controller nhưng service có đường gọi khác | Job, event consumer hoặc GraphQL gọi service trực tiếp | Đường thực thi nội bộ bỏ qua phân quyền |
| Bỏ qua lỗi policy store | Timeout bị diễn giải thành `ALLOW` | Sự cố hạ tầng làm mở quyền |
| Tin thông tin client gửi | Client tự đặt `role=admin`, `tenantId` hoặc `ownerId` | Giả mạo thông tin phân quyền |
| Chỉ kiểm tra trước khi xếp hàng | Worker dùng quyết định cũ sau khi quyền bị thu hồi | Thực thi bất đồng bộ vượt quyền |

Những lỗi này có chung nguyên nhân: **không xác định và thực thi một chính sách quyền nhất quán tại từng điểm có thể tạo ra hiệu ứng**.

## 3. Phân biệt lỗi thiếu kiểm tra ở các cấp

### 3.1. Thiếu kiểm tra quyền chức năng — Broken Function Level Authorization (BFLA)

Một người dùng không có quyền truy cập **chức năng** vẫn thực thi được chức năng đó.

Ví dụ: mọi người đã đăng nhập đều có thể gọi `POST /api/admin/users/{id}/disable` vì route chỉ dùng middleware xác thực, thiếu kiểm tra `user:disable`.

Biện pháp: ràng buộc từng action với chính sách phù hợp và xác minh ở server, kể cả khi chức năng đã bị ẩn trong UI.

### 3.2. Thiếu kiểm tra quyền cấp đối tượng — Broken Object Level Authorization (BOLA/IDOR)

Người dùng có quyền thực hiện **loại hành động**, nhưng không có quyền trên **đối tượng cụ thể**.

Ví dụ: Alice được đọc `document-101` của mình nhưng thay ID trong URL thành `document-102` thuộc về Bob và vẫn đọc được dữ liệu.

Biện pháp: sau khi lấy hoặc truy vấn tài nguyên, kiểm tra ownership, chia sẻ, ACL, quan hệ và các thuộc tính chính sách hiện hành. Một role `viewer` chung không đủ để cấp quyền đọc mọi document.

### 3.3. Thiếu kiểm tra tenant

Chủ thể có role hợp lệ trong tenant `org-a` nhưng thao tác trên tài nguyên của `org-b`. Đây có thể là biến thể của BOLA hoặc lỗi phân quyền theo phạm vi tenant.

Ví dụ: `tenant-admin` của `org-a` gửi `POST /api/tenants/org-b/members/{id}/roles` và được phép cập nhật role trong `org-b`.

Biện pháp: lấy tenant của tài nguyên từ nguồn đáng tin cậy, đối chiếu với membership và **scope role theo tenant**. Không tin tenant chỉ vì client đã đưa nó vào URL hay header.

### 3.4. Thiếu kiểm tra quyền cấp trường — field-level authorization

API cho phép người dùng chỉnh sửa profile, nhưng vô tình chấp nhận thêm `role`, `isAdmin`, `approvedBy` hoặc trường nhạy cảm không thuộc phạm vi được phép.

Ví dụ: gửi `PATCH /users/me` với `{"displayName":"Alice","isAdmin":true}`. Nếu server tự động cập nhật mọi field, Alice có thể tăng quyền.

Biện pháp: giới hạn field theo action và role; tách rõ API quản trị khỏi API chỉnh sửa thông tin cá nhân. Kiểm tra cả dữ liệu được **trả về** để tránh lộ field bí mật qua response.

Các nhóm lỗi liên quan nhưng không hoàn toàn đồng nhất. BFLA tập trung vào **chức năng**, BOLA vào **đối tượng**, tenant vào **phạm vi tổ chức**, còn cấp trường vào **thuộc tính** của dữ liệu. Một endpoint có thể mắc nhiều nhóm lỗi cùng lúc.

## 4. Lưu đồ phát sinh lỗi

~~~mermaid
flowchart TD
    A["Client gửi request"] --> B["Middleware xác thực"]
    B --> C{"Có session/token hợp lệ?"}
    C -->|Không| X["401 / từ chối"]
    C -->|Có| D["Handler lấy tài nguyên"]
    D --> E{"Có kiểm tra phân quyền hiện hành?"}
    E -->|Không| F["LỖI: thực thi dù thiếu quyền"]
    E -->|Có| G["Đánh giá subject, action, resource, context"]
    G --> H{"Decision = ALLOW?"}
    H -->|Không| I["Từ chối an toàn, không gây side effect"]
    H -->|Có| J["Thực thi theo phạm vi cho phép"]
~~~

Điểm kiểm tra phân quyền không được chỉ tồn tại trong giao diện. **Policy Enforcement Point (PEP)** phải ở phía server nơi có thể ngăn truy cập, ghi dữ liệu hoặc tạo tác vụ; **Policy Decision Point (PDP)** thực hiện đánh giá chính sách. PEP và PDP có thể nằm trong cùng service hoặc là hai thành phần khác nhau.

Một hệ thống có API gateway và middleware chung vẫn cần quyết định theo **tài nguyên cụ thể** khi hành động phụ thuộc owner, trạng thái đối tượng, tenant hoặc ABAC. Các ràng buộc chuyên biệt có thể kiểm tra ở service hoặc tại truy vấn dữ liệu, nhưng cần bảo đảm không tồn tại đường gọi bỏ qua.

## 5. Ví dụ code: từ endpoint thiếu quyền đến endpoint được bảo vệ

### 5.1. Đoạn code có lỗi

Giả sử API Express/TypeScript xử lý xuất báo cáo:

~~~ts
// Ví dụ không an toàn: requireLogin chỉ xác thực danh tính.
app.post(
  "/api/tenants/:tenantId/reports/:reportId/export",
  requireLogin,
  async (req, res) => {
    const report = await reportRepository.findById(req.params.reportId);
    if (!report) return res.sendStatus(404);

    const job = await exportQueue.enqueue({
      reportId: report.id,
      requestedBy: req.user.id
    });

    return res.status(202).json({ jobId: job.id });
  }
);
~~~

Đoạn code đã biết user là ai nhưng **không hỏi user có được `report:export` hay không**. Nó cũng không xác minh `report.tenantId` khớp tenant hợp lệ của người gọi, không kiểm tra ngữ cảnh bắt buộc và đã tạo job trước khi có quyết định quyền.

### 5.2. Mẫu code an toàn hơn

Ví dụ sau dùng một policy service để đánh giá tập quyền hiện tại. Các tên hàm là giao diện minh họa, cần hiện thực theo framework và dữ liệu cụ thể của ứng dụng.

~~~ts
type Principal = {
  id: string;
  sessionId: string;
};

type AuthzDecision = "ALLOW" | "DENY";

app.post(
  "/api/tenants/:tenantId/reports/:reportId/export",
  requireLogin,
  async (req, res, next) => {
    try {
      const principal: Principal = req.authenticatedPrincipal; // Server xác thực
      const requestedTenantId = req.params.tenantId;

      // Scope ở truy vấn tài nguyên; tenantId từ path KHÔNG tự cấp quyền.
      const report = await reportRepository.findByIdAndTenant(
        req.params.reportId,
        requestedTenantId
      );
      if (!report) return res.sendStatus(404);

      // Nạp trạng thái, membership, role, ACL và context từ nguồn tin cậy.
      const context = await authorizationContext.loadCurrent({
        principalId: principal.id,
        tenantId: report.tenantId,
        resourceId: report.id,
        sessionId: principal.sessionId
      });

      const decision: AuthzDecision = await policyEngine.authorize({
        subjectId: principal.id,
        action: "report:export",
        resource: report,
        context
      });

      if (decision !== "ALLOW") return res.sendStatus(403);

      // Hệ thống phải kiểm tra lại quyền tại worker khi thực thi
      // hoặc dùng cơ chế ủy quyền có phạm vi và hạn sử dụng rõ ràng.
      const job = await exportQueue.enqueue({
        reportId: report.id,
        tenantId: report.tenantId,
        requestedBy: principal.id
      });

      return res.status(202).json({ jobId: job.id });
    } catch (error) {
      return next(error); // Handler lỗi không được mặc định ALLOW.
    }
  }
);
~~~

**Giả định quan trọng:** `authorizationContext.loadCurrent` và `policyEngine.authorize` phải xác định trạng thái tài khoản, quyền theo tenant, quyền đối tượng và điều kiện nghiệp vụ từ dữ liệu đáng tin cậy. Nếu dữ liệu quyền không thể xác minh do lỗi phụ thuộc, hệ thống phải **fail closed** cho hành động nhạy cảm.

Đoạn code vẫn cần xử lý race condition nếu quyền hoặc trạng thái tài nguyên có thể đổi giữa lúc kiểm tra và lúc tạo job. Với thao tác nguy hiểm, dùng giao dịch, phiên bản dữ liệu hoặc cơ chế đồng bộ thích hợp để giữ kiểm tra và hiệu ứng nhất quán; **không coi một lần `ALLOW` là giấy phép vô thời hạn**.

### 5.3. Worker phải kiểm tra quyền ở thời điểm thực thi

Nếu tác vụ xuất được xếp hàng lúc 10:00 nhưng chạy lúc 10:10, người dùng có thể đã bị thu hồi quyền lúc 10:05. Một worker có service account được phép đọc mọi báo cáo **không được tự động chuyển quyền hệ thống của mình thành quyền xuất mọi thứ cho người yêu cầu**.

~~~ts
async function processReportExport(job: ExportJob) {
  const report = await reportRepository.findByIdAndTenant(
    job.reportId,
    job.tenantId
  );
  if (!report) throw new JobRejectedError("RESOURCE_NOT_FOUND");

  const decision = await policyEngine.authorizeFresh({
    subjectId: job.requestedBy,
    action: "report:export",
    resource: report,
    context: await authorizationContext.loadForJob(job, report)
  });

  if (decision !== "ALLOW") {
    await audit.recordExportRejected(job.id, "ACCESS_DENIED");
    throw new JobRejectedError("ACCESS_DENIED");
  }

  return exportService.generateWithinAuthorizedScope({
    reportId: report.id,
    tenantId: report.tenantId
  });
}
~~~

Nếu nghiệp vụ thực sự cần cấp quyền cho job **độc lập với việc quyền người dùng có thể thay đổi**, phải thiết kế cơ chế ủy quyền (delegation) có phạm vi, thời hạn, chính sách thu hồi và kiểm toán rõ ràng. Không thay thế cơ chế đó bằng một cờ `isAuthorized=true` lưu ở thời điểm xếp hàng.

## 6. Đặt kiểm tra quyền ở đâu để không bỏ sót?

### 6.1. API gateway và middleware

Middleware phù hợp cho các yêu cầu nhất quán như “phải có phiên đăng nhập”, “token đúng audience” hoặc “đã xác thực dịch vụ”. Middleware cũng có thể kiểm tra scope của một action rõ ràng.

Tuy nhiên, một guard như `hasRole("editor")` có thể thiếu thông tin về chủ sở hữu, tenant hoặc trạng thái tài nguyên. Hãy đưa kiểm tra quyền theo đối tượng tới điểm có dữ liệu đáng tin cậy, đồng thời bảo đảm **mọi đường đi tới side effect** đều qua bước kiểm tra cần thiết.

### 6.2. Service layer và điểm cập nhật dữ liệu

Nếu `ReportService.deleteReport()` được gọi từ REST, GraphQL, scheduled job hoặc event consumer, chỉ đặt guard ở REST controller là chưa đủ. Cân nhắc một giao diện service yêu cầu `principal` và `authorization context`; kiểm tra quyền trước khi thực thi.

Các đường thực thi đặc biệt phải được xác định rõ: tác vụ nội bộ thực hiện theo quyền service account hay thay mặt người dùng? Nếu thay mặt người dùng, phải giữ thông tin actor, tenant, action, resource và áp dụng chính sách ủy quyền tương ứng.

### 6.3. Truy vấn dữ liệu và truy cập hàng loạt

Một endpoint danh sách như `GET /documents` có thể có middleware quyền đọc nhưng vẫn trả tài liệu của tenant khác nếu câu truy vấn thiếu điều kiện tenant hoặc ACL.

Ví dụ minh họa:

~~~sql
-- Thiếu phạm vi tenant: có thể trả các document không được phép.
SELECT id, title, tenant_id
FROM documents
WHERE status = 'published';

-- Ví dụ truy vấn theo tenant đã được xác minh ở server.
SELECT id, title, tenant_id
FROM documents
WHERE tenant_id = :authorized_tenant_id
  AND status = 'published';
~~~

Điều kiện tenant chỉ là **một lớp kiểm soát**. Nếu có chia sẻ ở cấp đối tượng, ownership hoặc ACL phức tạp, truy vấn phải áp dụng bộ lọc quyền tương ứng hoặc kiểm tra từng đối tượng trước khi trả. Tránh tải mọi kết quả rồi phân trang **trước khi** lọc quyền: dữ liệu ngoài phạm vi có thể làm sai tổng số, phân trang, gợi ý tìm kiếm hoặc gây rò rỉ metadata.

Với batch API, không cho phép toàn bộ lô chỉ vì phần tử đầu tiên hợp lệ; xác định chính sách khi có phần tử không được phép (từ chối cả lô hay trả từng phần) và kiểm tra quyền **trên từng tài nguyên**.

### 6.4. Các biến thể endpoint và API khác nhau

Cùng một chức năng có thể xuất hiện ở:

- `GET`/`POST`/`PATCH`/`DELETE` của REST; endpoint `/bulk`, `/export`, `/download`.
- GraphQL query, mutation, nested resolver và subscription.
- gRPC service, message consumer và background worker.
- WebSocket, streaming response hoặc kết nối giữ lâu.
- API phiên bản cũ `/v1`, alias route, callback/webhook, đường quản trị nội bộ.

**Một điểm thực thi được thêm vào mà quên guard là đủ để tạo lỗ hổng.** Kiểm tra phân quyền nên gắn với **hành động nghiệp vụ** ở nơi tất cả các đường gọi đều sử dụng, và vẫn có các guard theo giao thức ở lớp biên.

### 6.5. Quyền ở cấp trường và câu trả lời

Kiểm tra quyền ghi không đủ để bảo vệ dữ liệu đọc. Người dùng có thể được phép đọc thông tin chung của tài khoản nhưng không được thấy `secretKey`, `salary` hoặc thuộc tính nhạy cảm.

Sau khi xác định người dùng có quyền truy cập đối tượng, áp dụng thêm **field-level authorization** khi chọn dữ liệu trả về. Ưu tiên DTO/allowlist field theo quyền; không trả nguyên ORM object rồi giả định client sẽ tự ẩn các trường không được phép.

## 7. Deny by default và cách xử lý lỗi

Một chính sách tốt coi **không có `ALLOW` rõ ràng** là không được phép truy cập. Điều này bao gồm cả khi thiếu role, không tìm thấy tài nguyên, thiếu thông tin tenant, dữ liệu ACL lỗi hoặc policy engine không trả kết quả đáng tin cậy.

| Tình huống | Hành vi đề xuất |
| --- | --- |
| Không có session/token hợp lệ | `401` theo hợp đồng API |
| Đã xác thực nhưng không có quyền | `403` hoặc `404` nếu chính sách che sự tồn tại tài nguyên |
| Tài nguyên không tồn tại hoặc ngoài phạm vi truy cập | `404` hoặc response phù hợp, không rò rỉ dữ liệu |
| Policy service timeout hoặc thiếu thuộc tính bắt buộc | Từ chối an toàn hoặc lỗi dịch vụ; **không thực thi side effect** |
| Quyền bị thu hồi sau khi session phát hành | Kiểm tra quyền hiện tại; không dùng `ALLOW` cũ |
| Client gửi `role`/`isAdmin`/`tenantId` tự khai | Không sử dụng như bằng chứng quyền; đọc nguồn server |

Không nên dùng `try/catch` với nhánh fallback kiểu “policy service lỗi thì cho phép để đảm bảo availability”. Lựa chọn trạng thái HTTP có thể khác nhau theo contract, nhưng **bảo vệ tác dụng phụ** phải nhất quán.

Ngoài ra, đừng hiển thị quá nhiều chi tiết về role, policy nội bộ hoặc tên tài nguyên bí mật trong response lỗi. Log kiểm toán có thể ghi thông tin cần thiết cho vận hành, nhưng không nên chứa bearer token, cookie, mật khẩu hoặc dữ liệu nhạy cảm không cần thiết.

## 8. Kiểm thử để phát hiện đường thiếu phân quyền

Chỉ kiểm thử người dùng **chưa đăng nhập** là chưa đủ. Phải dùng người dùng **đã xác thực nhưng thiếu quyền**, đồng thời thử các đối tượng và tenant khác nhau.

### 8.1. Ma trận kiểm thử nền tảng

| Kịch bản | Request minh họa | Điều cần xác minh |
| --- | --- | --- |
| Quyền chức năng | Viewer gọi `POST /admin/users/disable` | Bị từ chối; tài khoản đích không bị khóa |
| Quyền cấp đối tượng | Alice đọc tài liệu chỉ chia sẻ cho Bob | Bị từ chối hoặc che tồn tại; không lộ nội dung |
| Cross-tenant | Admin của `org-a` sửa thành viên `org-b` | Bị từ chối; role `org-b` không đổi |
| Quyền cấp trường | Người dùng gửi `isAdmin=true` khi sửa profile | Không tăng quyền ở DB hay token mới |
| ABAC | Editor sửa report có trạng thái `locked` | Bị từ chối; nội dung không đổi |
| MFA / hành động rủi ro | Có role export nhưng MFA hết hạn | Yêu cầu step-up hoặc từ chối |
| Revocation | Dùng cùng token sau khi thu hồi quyền | Không tiếp tục được dùng quyền cũ |
| Batch/list | Một lô chứa tài nguyên hợp lệ và không hợp lệ | Không làm lộ hoặc thay đổi phần tử ngoài quyền |
| Async | Thu hồi quyền sau enqueue, trước execute | Worker áp dụng đúng chính sách thời điểm chạy |
| Lỗi hạ tầng | Policy store timeout | Endpoint nhạy cảm không cấp quyền mặc định |
| Bypass route | Gọi REST alias hoặc GraphQL mutation tương ứng | Có cùng ràng buộc quyền với API chính |
| Race condition | Thu hồi quyền trùng lúc cập nhật tài nguyên | Kết quả tuân thủ yêu cầu nhất quán, không ghi trái phép |

### 8.2. Ví dụ kiểm thử tích hợp

Đoạn TypeScript dưới đây minh họa cách kiểm thử hành vi API thực tế bằng cú pháp `Vitest`. Các helper `createFixture`, `api.as` và `db` là thành phần giả định của bộ test trong dự án.

~~~ts
import { describe, it, expect } from "vitest";

describe("missing authorization check regression", () => {
  it("rejects export without permission and creates no job", async () => {
    const f = await createFixture();
    const before = await f.db.listExportJobsForReport("report-a1");

    const res = await f.api.as("alice-viewer").post(
      "/api/tenants/org-a/reports/report-a1/export",
      {}
    );

    expect(res.status).toBe(403); // Theo hợp đồng API ví dụ.
    expect(await f.db.listExportJobsForReport("report-a1"))
      .toEqual(before);
  });

  it("blocks an editor from updating an object in another tenant", async () => {
    const f = await createFixture();
    const before = await f.db.getReport("report-b1");

    const res = await f.api.as("bob-editor-org-a").patch(
      "/api/tenants/org-b/reports/report-b1",
      { title: "unexpected change" }
    );

    expect([403, 404]).toContain(res.status);
    expect(await f.db.getReport("report-b1")).toEqual(before);
  });

  it("does not accept role escalation through profile update", async () => {
    const f = await createFixture();
    const before = await f.db.getPrivilegeSnapshot("alice-viewer");

    await f.api.as("alice-viewer").patch("/api/users/me", {
      displayName: "Alice",
      isAdmin: true,
      roles: ["platform-admin"]
    });

    // Dù API từ chối hay chỉ nhận trường displayName,
    // tập quyền không được thay đổi.
    expect(await f.db.getPrivilegeSnapshot("alice-viewer"))
      .toEqual(before);
  });

  it("denies a previously allowed action after revocation", async () => {
    const f = await createFixture();
    const session = await f.auth.loginAs("exporter-org-a");
    await f.admin.revokePermission(
      "exporter-org-a", "org-a", "report:export"
    );
    await f.admin.waitForRevocationCommit();

    const before = await f.db.listExportJobsForReport("report-a1");
    const res = await f.api.withSession(session).post(
      "/api/tenants/org-a/reports/report-a1/export",
      {}
    );

    expect([401, 403, 404]).toContain(res.status);
    expect(await f.db.listExportJobsForReport("report-a1"))
      .toEqual(before);
  });
});
~~~

Các status chấp nhận trong ví dụ cần được **thu hẹp theo hợp đồng API thật** khi đưa vào dự án; không nên để test chấp nhận hàng loạt response bất kỳ. Điều quan trọng là **không có thay đổi trái phép về dữ liệu hoặc tác dụng phụ** sau khi hệ thống từ chối. Trên production, nên có test tích hợp đi qua đúng gateway, middleware, service, truy vấn DB và worker; chỉ unit test hàm phân quyền không phát hiện route quên gọi hàm đó.

### 8.3. Kiểm thử bất biến và biến đổi đầu vào

Định nghĩa một số **security invariants** có thể kiểm thử tự động:

1. Giữ nguyên principal, action và dữ liệu quyền; đổi sang resource không được chia sẻ thì kết quả không được tự chuyển thành `ALLOW`.
2. Giữ nguyên role nhưng đổi tài nguyên sang tenant không có membership thì request không được phép.
3. Thu hồi quyền duy nhất đang cấp phép hành động thì action phải bị từ chối khi thay đổi có hiệu lực.
4. Đổi trạng thái `draft` sang `locked` phải chặn thao tác sửa nếu chính sách có điều kiện khóa.
5. Thêm trường không được phép như `isAdmin` vào body không được làm tăng quyền thực tế.
6. Request `DENY` không được làm thay đổi DB, tạo job, gửi sự kiện nghiệp vụ hoặc ghi file ngoài phạm vi.

Nếu sản phẩm có chia sẻ liên tenant hợp lệ hoặc cấp quyền bằng nhiều con đường, phải ghi rõ các **ngoại lệ được phê duyệt** trong oracle. Không nên dùng một kiểm thử giản lược để chặn cả những quyền hợp lệ.

## 9. Thực hành phòng tránh trong phát triển và review

Một quy trình giảm lỗi gồm:

1. **Liệt kê action nhạy cảm:** đọc, sửa, xóa, xuất dữ liệu, cấp quyền, thay owner, delegation, phê duyệt, quản lý tenant.
2. **Gắn action với policy rõ ràng:** ai được làm, trên loại resource nào, với điều kiện RBAC/ABAC, ACL, tenant, SoD, MFA nào.
3. **Xác định mọi điểm thực thi:** REST, GraphQL, gRPC, job, event, batch, webhook, admin tool và service.
4. **Tạo guard chung khó bỏ qua:** dùng middleware/decorator và service/policy enforcement nhất quán; vẫn kiểm tra theo tài nguyên thực tế.
5. **Đặt kiểm tra trước side effect:** chỉ ghi DB, enqueue job hoặc phát event sau khi đã có `ALLOW` hợp lệ. Với TOCTOU, dùng giao dịch hoặc phiên bản để đồng bộ.
6. **Kiểm tra dữ liệu trả về:** lọc danh sách, phân trang, field nhạy cảm và nội dung export theo quyền.
7. **Viết test cả `ALLOW` và `DENY`:** nhất là cùng role khác owner, khác tenant, thay đổi trạng thái, thu hồi quyền và route alias.
8. **Giám sát trong vận hành:** ghi audit decision tại server, cảnh báo các endpoint nhạy cảm thiếu dữ liệu decision, kiểm tra các thay đổi policy/role.

Khi review một pull request, đừng chỉ tìm từ khóa `authorize` ở controller. Hãy theo dõi đường đi từ request đến **hành động thật**: service nào thực hiện, query nào đọc dữ liệu, worker nào chạy, và có đường nào không sử dụng cùng policy hay không.

### Những câu hỏi quan trọng khi code review

| Câu hỏi | Điều cần thấy trong code/test |
| --- | --- |
| Ai là chủ thể của request? | Danh tính do server xác thực; không tin `userId` tự khai |
| Action cụ thể nào cần quyền? | Mã quyền tương ứng với chức năng, ví dụ `report:export` |
| Tài nguyên nào bị tác động? | ID, tenant, owner, ACL, trạng thái lấy từ nguồn đáng tin cậy |
| Kiểm tra quyền xảy ra khi nào? | Trước đọc/trả dữ liệu nhạy cảm hoặc side effect; sát thời điểm thực thi |
| Có nhánh nào bỏ qua không? | Tests cho error path, bulk, admin, GraphQL, worker và version cũ |
| Khi policy service lỗi thì sao? | Không cho phép mặc định; có audit và xử lý lỗi phù hợp |
| Quyền thay đổi giữa hai request thì sao? | Version/revocation và kiểm tra quyền hiện hành |
| Test có phát hiện cập nhật trái phép không? | Assert DB, queue, output và audit, không chỉ HTTP status |

## 10. Bài tập tình huống

Một ứng dụng SaaS dùng ba nhóm role: `viewer`, `editor`, `tenant-admin`. Mỗi tài liệu thuộc đúng một tenant. Hệ thống có các API:

~~~text
GET    /tenants/{tenant}/documents/{id}
PATCH  /tenants/{tenant}/documents/{id}
POST   /tenants/{tenant}/documents/{id}/export
POST   /tenants/{tenant}/members/{id}/roles
~~~

Ứng dụng xác thực token ở gateway. Backend không gọi policy service ở endpoint `export`; `PATCH` chỉ kiểm tra `role=editor`; endpoint role assignment chỉ kiểm tra `isAuthenticated`. Một background worker có tài khoản dịch vụ đọc được báo cáo của tất cả tenant.

**Yêu cầu thực hành:**

1. Chỉ ra tối thiểu ba vị trí đang thiếu kiểm tra phân quyền và hậu quả tương ứng.
2. Mô tả dữ liệu đầu vào cần xác minh khi Alice có role `editor` ở `org-a` nhưng gửi request sửa tài liệu ở `org-b`.
3. Thiết kế điểm kiểm tra quyền cho `export` cả ở lúc enqueue và khi worker chạy, bao gồm trường hợp thu hồi quyền sau khi tạo job.
4. Phân biệt trường hợp `viewer` không được export với trường hợp user không đăng nhập. API nên dùng hành vi từ chối nào theo contract?
5. Lập ma trận kiểm thử tối thiểu cho `viewer`, `editor` và `tenant-admin` trên hai tenant; có ca `ALLOW` hợp lệ, `DENY` chức năng, object, tenant và mass assignment.
6. Giải thích tại sao chỉ thêm `hasRole("editor")` vào `PATCH` vẫn chưa giải quyết triệt để lỗi.

**Gợi ý đối chiếu:** gateway chỉ xác thực danh tính; `export` thiếu quyền theo action và tài nguyên, `PATCH` thiếu tenant/ACL/trạng thái tài nguyên, role assignment cần kiểm tra khả năng **cấp role nào cho ai ở tenant nào**. Worker phải ràng buộc hành động với quyền người yêu cầu hoặc cơ chế ủy quyền giới hạn rõ ràng. Bổ sung test với user đã đăng nhập nhưng thiếu quyền và xác minh **không có dữ liệu hay side effect trái phép**.

## 11. Ghi nhớ

**Missing authorization check là lỗi bỏ qua quyết định cấp quyền tại một điểm thực thi.** Người dùng có thể được xác thực đúng và vẫn không có quyền trên chức năng, đối tượng, trường dữ liệu hoặc tenant đang yêu cầu.

Để phòng tránh, hãy mô hình hóa rõ **subject – action – resource – context**, thực thi quyền ở server trước khi phát sinh tác động, từ chối mặc định khi không có `ALLOW` hợp lệ, bảo vệ mọi đường gọi cùng nghiệp vụ và kiểm thử cả kết quả lẫn dữ liệu thực tế sau request. Một guard đúng ở route này không tự bảo vệ route khác hoặc worker phía sau.
