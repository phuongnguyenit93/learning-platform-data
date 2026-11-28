# Check chỉ ở UI: lỗi phân quyền khi server không tự bảo vệ API

## 1. Mục tiêu bài học

**Check chỉ ở UI** là lỗi thiết kế trong đó ứng dụng chỉ ẩn nút, ẩn trang, vô hiệu hóa form hoặc chặn thao tác bằng JavaScript, nhưng endpoint phía server vẫn xử lý yêu cầu mà không tự kiểm tra quyền. Người dùng có thể bỏ qua giao diện và gửi request trực tiếp, sửa tham số hoặc gọi API bằng một client khác. Khi đó, các giới hạn mà giao diện thể hiện không bảo vệ được dữ liệu hay chức năng.

Trong module **SECURITY_AUTHORIZATION_FUNDAMENTALS**, quyền truy cập phải được quyết định theo **chủ thể (subject), hành động (action), tài nguyên (resource) và ngữ cảnh (context)**. Sau bài học, người học có thể:

- Nhận diện vì sao ẩn nút, khóa nút, route guard hoặc kiểm tra role bằng JavaScript không tạo thành ranh giới bảo mật.
- Phân biệt kiểm tra quyền ở giao diện để cải thiện trải nghiệm với enforcement bắt buộc ở server.
- Phân tích các đường khai thác bằng cách gọi API trực tiếp, sửa ID, đổi method, sửa body và giả mạo thuộc tính client.
- Thiết kế kiểm tra RBAC, ABAC, quyền theo object và tenant trên từng request ở backend.
- Viết kiểm thử âm và dương chứng minh người dùng không thể vượt quyền khi bỏ qua UI.

**Nguyên tắc cốt lõi:** UI có thể quyết định nên hiển thị điều khiển nào cho người dùng, nhưng server phải tự quyết định có thực hiện hành động được yêu cầu hay không. Mọi request đến tài nguyên được bảo vệ đều phải đi qua điểm thực thi quyền đáng tin cậy ở phía server.

## 2. Vì sao chỉ kiểm tra ở UI là không an toàn?

Trình duyệt và ứng dụng di động nằm dưới quyền kiểm soát của người dùng. Người dùng có thể mở Developer Tools, thay đổi JavaScript/runtime state, sửa DOM, gọi API bằng fetch, dùng curl hoặc Postman, viết script riêng, sửa URL/body/header, phát lại request đã quan sát hoặc tạo client khác hoàn toàn.

Ví dụ, giao diện có đoạn:

~~~tsx
function DocumentActions({ user, document }) {
  if (user.role !== "editor" && user.role !== "tenant_admin") {
    return null;
  }

  return (
    <button onClick={() => updateDocument(document.id)}>
      Chỉnh sửa
    </button>
  );
}
~~~

Người dùng có role viewer sẽ không thấy nút. Tuy nhiên, việc không render nút chỉ ảnh hưởng phần giao diện. Nếu API PATCH /documents/doc_91 chỉ kiểm tra người gọi đã đăng nhập mà không kiểm tra quyền sửa doc_91, viewer vẫn có thể gửi request trực tiếp:

~~~http
PATCH /api/documents/doc_91
Authorization: Bearer <access-token>
Content-Type: application/json

{ "title": "Đã sửa trái phép" }
~~~

Server nhận được request này độc lập với việc nút có xuất hiện hay không. Nếu endpoint cập nhật dữ liệu, lỗ hổng đã xảy ra.

### 2.1. Những thứ người dùng có thể thay đổi ở client

| Cơ chế UI | Cách bỏ qua hoặc thay đổi | Hậu quả nếu server tin client |
| --- | --- | --- |
| Ẩn nút theo role | Sửa DOM hoặc gọi endpoint trực tiếp | Gọi chức năng ngoài role |
| Disable nút | Gọi handler/API bằng console hoặc request riêng | Thực hiện thao tác bị UI khóa |
| Route guard | Mở URL trực tiếp hoặc gọi API bỏ qua router | Đọc trang/dữ liệu không được phép |
| Kiểm tra isAdmin trong JavaScript | Sửa state, local storage hoặc bundle runtime | Giả mạo quyền quản trị |
| Dropdown chỉ liệt kê tenant được phép | Sửa tenantId trong URL/body/query | Truy cập tenant khác |
| Ẩn field nhạy cảm | Gửi request cập nhật field bằng tay | Thay đổi dữ liệu ngoài quyền |
| Feature flag phía client | Bật cờ trong local storage hoặc sửa response cấu hình | Kích hoạt UI/chức năng chưa được cấp quyền |
| Kiểm tra quyền trước khi tải trang | Gọi API data trực tiếp | Bỏ qua bước điều hướng |

Không cần phải sửa được source code đã minify. Chỉ cần quan sát request hợp lệ của một người dùng rồi thay ID, method hoặc body để thử endpoint có kiểm tra quyền độc lập hay không.

### 2.2. Client không phải nguồn có thẩm quyền về quyền

Các giá trị sau do client gửi hoặc lưu trữ không được dùng làm bằng chứng cấp quyền:

- role, isAdmin, permissions, tenantId, ownerId trong body/query/header do client tự khai.
- Biến JavaScript như currentUser.isAdmin.
- Dữ liệu trong local storage, session storage, cookie không được bảo vệ đúng cách hoặc state của framework.
- Trạng thái nút bị disable, menu bị ẩn hoặc route đã được frontend cho phép.
- Một feature flag chỉ điều khiển khả năng hiển thị.

Nếu dùng JWT, client có thể đọc payload và có thể sửa bản sao cục bộ. API chỉ được tin claims sau khi xác minh chữ ký, issuer, audience, thời hạn, loại token và các ràng buộc cần thiết. Ngay cả claim đã xác minh cũng có thể cũ; quyền có thể cần đối chiếu membership hoặc trạng thái hiện tại từ server.

## 3. Xác thực, giao diện và phân quyền là ba việc khác nhau

| Khái niệm | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Authentication** (xác thực) | Ai đang gửi request? | Token hợp lệ xác định sub=user_42 |
| **UI gating** (điều khiển giao diện) | Nên hiển thị thao tác nào? | Ẩn nút xóa với viewer |
| **Authorization enforcement** (thực thi phân quyền) | Chủ thể có được làm việc này trên resource này không? | Server kiểm tra user_42 có quyền documents:delete trên doc_91 không |

UI gating hữu ích: nó giúp giao diện dễ hiểu, giảm thao tác thất bại và không hiển thị điều khiển không phù hợp. Nhưng nó chỉ là **lớp trình bày**. Authentication xác định danh tính; authorization phải được áp dụng tại server trước khi đọc hoặc thay đổi dữ liệu được bảo vệ.

~~~mermaid
flowchart TD
    U[Người dùng / client] --> V[UI: ẩn hiện nút, route guard]
    U -->|Có thể gọi trực tiếp| API[API endpoint]
    V -->|Request bình thường| API
    API --> AUTH[Server xác minh token / session]
    AUTH --> PRINCIPAL[Principal đáng tin cậy]
    PRINCIPAL --> POLICY[Policy: subject + action + resource + context]
    POLICY -->|DENY| REJECT[Từ chối, không chạy nghiệp vụ]
    POLICY -->|ALLOW| SERVICE[Service / repository]
    SERVICE --> DB[(Dữ liệu)]
~~~

Đường request trực tiếp bỏ qua UI nhưng vẫn phải đi qua authentication và authorization ở server. Nếu API có thể bị gọi mà không đi qua kiểm tra này, UI không phải ranh giới bảo mật.

## 4. Ví dụ lỗi trong ứng dụng đa tenant

Giả sử hệ thống quản lý tài liệu có:

- tenant_A và tenant_B.
- alice là editor của tenant_A.
- bob là viewer của tenant_A.
- mallory là editor của tenant_B.
- doc_A1 thuộc tenant_A, do Alice sở hữu.
- doc_A2 thuộc tenant_A, do Bob sở hữu.
- doc_B1 thuộc tenant_B, do Mallory sở hữu.

Quy tắc nghiệp vụ:

1. Thành viên chỉ được truy cập tài liệu trong tenant mà họ có membership còn hiệu lực.
2. Viewer được đọc; editor được đọc và sửa tài liệu mình sở hữu; tenant admin được thao tác theo quyền quản trị trong tenant.
3. Mọi thao tác phải có scope tương ứng và thỏa thuộc tính của tài nguyên, chẳng hạn trạng thái locked hoặc phân loại restricted.
4. ID tài liệu và tenant thật được lấy/đối chiếu ở server; không tin ownerId hoặc tenantId client gửi.

### 4.1. Triển khai sai: chỉ ẩn nút

Frontend:

~~~tsx
const canEdit = user.role === "editor" || user.role === "tenant_admin";

return (
  <>
    <DocumentView document={document} />
    {canEdit && (
      <button onClick={() => saveDocument(document.id, formValues)}>
        Lưu
      </button>
    )}
  </>
);
~~~

Backend sai:

~~~ts
app.patch("/api/documents/:id", requireLogin, async (req, res) => {
  // Lỗi: chỉ biết người dùng đã đăng nhập.
  // Không kiểm tra role, tenant, owner hoặc policy của resource.
  const updated = await db.documents.update(req.params.id, req.body);
  return res.json(updated);
});
~~~

Bob không thấy nút sửa nhưng có thể gửi PATCH /api/documents/doc_A1. Mallory có thể thử PATCH /api/documents/doc_B1 hoặc đổi ID trong URL. Endpoint vẫn sửa nếu chỉ dựa vào việc đã đăng nhập. Đây có thể dẫn tới **Broken Object Level Authorization (BOLA/IDOR)** hoặc **Broken Function Level Authorization (BFLA)** tùy cách vượt quyền.

### 4.2. Triển khai đúng: server tự xác định principal và resource

Backend cần xác minh danh tính, lấy tài nguyên từ nguồn tin cậy, lấy membership hiện tại và đánh giá chính sách cho action cụ thể:

~~~ts
app.patch(
  "/api/tenants/:tenantId/documents/:documentId",
  requireVerifiedAccessToken,
  async (req, res) => {
    const principal = req.auth; // Tạo từ token đã xác minh ở server
    const action = "documents:update";

    const document = await db.documents.findById(req.params.documentId);
    if (!document) return res.sendStatus(404);

    // Tenant trên URL phải khớp tenant thật của object.
    if (document.tenantId !== req.params.tenantId) {
      return res.sendStatus(404);
    }

    const membership = await db.memberships.findActive({
      issuer: principal.issuer,
      subjectId: principal.subjectId,
      tenantId: document.tenantId
    });

    const allowed = await policy.can({
      subject: { ...principal, membership },
      action,
      resource: document,
      context: {
        requestId: req.id,
        tenantId: document.tenantId
      }
    });

    if (!allowed) return res.sendStatus(403);

    // Chỉ cho cập nhật các field được phép.
    const input = validateDocumentUpdate(req.body);
    const updated = await documentService.update(document, input);
    return res.json(updated);
  }
);
~~~

Đây là pseudocode minh họa kiến trúc. requireVerifiedAccessToken phải kiểm tra token theo cấu hình tin cậy; policy.can phải kiểm tra scope, role, ownership và thuộc tính nghiệp vụ theo đặc tả; validateDocumentUpdate chỉ nhận các field hợp lệ. Không được lấy role, ownerId hoặc tenantId từ request body để thay thế dữ liệu server.

Một số ứng dụng đặt authorization trong service thay vì route handler. Điều đó phù hợp nếu mọi caller của service đều buộc phải qua cùng policy và không có đường gọi nội bộ bỏ qua kiểm tra. Kiểm tra ở route giúp bảo vệ HTTP boundary; kiểm tra ở service/domain giúp tránh việc một handler khác hoặc tác vụ nền gọi cùng nghiệp vụ mà quên phân quyền. Chọn vị trí sao cho **mọi đường thực thi** đều được bảo vệ, không nhân bản các điều kiện policy rời rạc.

### 4.3. Kiểm tra quyền trên dữ liệu trả về

Với danh sách, tìm kiếm hoặc export, không chỉ kiểm tra endpoint được gọi bởi user có quyền chung. Truy vấn phải giới hạn tập tài nguyên theo tenant, membership và policy:

~~~ts
const visibleDocuments = await documentRepository.findVisibleTo({
  subjectId: principal.subjectId,
  tenantId: activeMembership.tenantId,
  action: "documents:read",
  filters: validatedFilters
});
~~~

Không nên lấy toàn bộ tài liệu rồi tin filter do frontend gửi. count, pagination, aggregate, autocomplete, preview và file tải xuống cũng có thể làm lộ sự tồn tại hoặc nội dung tài nguyên. Cần bảo đảm điều kiện quyền được áp dụng trước khi trả dữ liệu và metadata.

## 5. Cách kiểm tra quyền đúng ở server

Một request được xử lý an toàn theo trình tự:

1. **Xác thực:** xác minh token/session, issuer, audience, chữ ký, thời hạn và loại credential. Không có principal hợp lệ thì từ chối.
2. **Chuẩn hóa principal:** tạo subject từ danh tính đã xác minh; lấy membership/role từ nguồn tin cậy phù hợp với thời điểm và tenant.
3. **Xác định action:** server ánh xạ method và route sang action nội bộ như documents:update; không để client tự đặt action rồi được tin.
4. **Tải resource:** lấy object thật từ database hoặc dịch vụ tin cậy; kiểm tra tenant và trạng thái. Không dựa vào bản sao object do client gửi.
5. **Lấy context:** trạng thái tài khoản, membership, classification, thời điểm MFA, quan hệ ownership hoặc thuộc tính môi trường theo yêu cầu policy.
6. **Đánh giá policy:** quyết định trên bộ subject–action–resource–context; áp dụng RBAC/ABAC và object-level checks; mặc định từ chối nếu thiếu thuộc tính hoặc không có rule cho phép.
7. **Thực thi:** chỉ đọc/ghi hoặc phát sinh tác dụng nghiệp vụ khi policy cho phép; bảo đảm thao tác ghi có điều kiện phù hợp để tránh TOCTOU.
8. **Ghi audit:** ghi kết quả allow/deny, action, resource/tenant, policy version và request ID theo chính sách log; không ghi token nguyên bản.

### 5.1. RBAC không thay thế kiểm tra object và tenant

Role trả lời nhóm người dùng có loại quyền nào. Nó không nhất thiết trả lời người dùng được thao tác trên mọi object hay tenant nào.

| Kiểm tra | Ví dụ | Lỗ hổng nếu bỏ qua |
| --- | --- | --- |
| RBAC | viewer không được documents:update | BFLA |
| Scope | Token không có documents:write | Dùng token ngoài phạm vi được cấp |
| Object-level | Editor chỉ sửa tài liệu mình sở hữu | BOLA/IDOR cùng tenant |
| Tenant membership | Alice thuộc tenant A, không thuộc B | Truy cập chéo tenant |
| ABAC | Tài liệu restricted đòi clearance phù hợp | Rò rỉ dữ liệu theo phân loại |
| Trạng thái | Tài khoản bị đình chỉ, document đã khóa | Dùng quyền đã mất hiệu lực |

Một tenant_admin vẫn có thể bị giới hạn bởi phân loại dữ liệu, trạng thái tài khoản hoặc yêu cầu xác thực mạnh. Chính sách phải nêu rõ ngoại lệ; đừng để nhánh role đặc quyền bỏ qua các ràng buộc bắt buộc.

### 5.2. Phân biệt lỗi HTTP

| Trường hợp | Phản hồi thường dùng | Ý nghĩa |
| --- | --- | --- |
| Không có token, token sai/hết hạn | 401 Unauthorized | Chưa xác thực được principal |
| Token hợp lệ nhưng thiếu quyền | 403 Forbidden | Đã xác thực, nhưng policy từ chối |
| Resource không tồn tại hoặc được che khỏi caller | 404 Not Found | Không tiết lộ sự tồn tại theo hợp đồng API |

Mã HTTP chỉ là một phần của bằng chứng. Nếu server trả 403 nhưng đã cập nhật database trước đó thì vẫn là lỗi bảo mật. Nếu trả 404 nhưng response body chứa tên tài liệu hoặc owner thì vẫn rò rỉ dữ liệu.

## 6. Những cách “bảo vệ” ở UI thường bị hiểu nhầm

**Ẩn menu hoặc nút:** tốt cho trải nghiệm; người dùng vẫn có thể gọi API trực tiếp. Endpoint phải kiểm tra quyền độc lập.

**Disable control:** thuộc tính disabled chỉ ảnh hưởng hành vi của phần tử HTML; không chặn request được tạo bằng công cụ khác.

**Route guard:** ngăn điều hướng thông thường trong SPA, nhưng không bảo vệ endpoint, GraphQL resolver hoặc API version khác. Server phải bảo vệ dữ liệu được route tải.

**Kiểm tra role từ local storage:** người dùng có thể sửa nội dung lưu trữ. Không đọc giá trị này để quyết định quyền ở server.

**Kiểm tra feature flag:** feature flag có thể bật/tắt trải nghiệm hoặc rollout. Nó không thay thế authorization policy; API vẫn phải kiểm tra quyền ngay cả khi flag đang bật.

**Obfuscation/minification:** làm mã khó đọc hơn, không biến client thành môi trường đáng tin.

**CORS:** kiểm soát một số hành vi truy cập chéo nguồn của trình duyệt. CORS không phải cơ chế phân quyền API và không ngăn người dùng gọi endpoint bằng client không phải trình duyệt.

**URL khó đoán:** UUID hoặc ID ngẫu nhiên làm giảm khả năng đoán định danh, nhưng không thay thế kiểm tra quyền. Nếu người dùng có được ID qua log, link chia sẻ hoặc lịch sử, API vẫn phải xác minh quyền.

## 7. Dùng UI gating đúng mục đích

Sau khi server đã định nghĩa policy, frontend có thể dùng một phần thông tin quyền để điều chỉnh trải nghiệm:

~~~tsx
function DocumentActions({ document, capabilities, onEdit }) {
  // capabilities chỉ điều khiển giao diện.
  // API vẫn kiểm tra lại quyền cho mỗi request.
  return (
    <div>
      {capabilities.canEdit && document.status !== "locked" && (
        <button onClick={onEdit}>Chỉnh sửa</button>
      )}
      {capabilities.canDelete && (
        <button className="danger">Xóa</button>
      )}
    </div>
  );
}
~~~

capabilities có thể do server trả về sau khi áp dụng policy cho resource, hoặc được frontend suy ra từ dữ liệu đã nhận. Dù cách nào, nó vẫn có thể cũ khi role/membership thay đổi, và không phải credential. Khi request thực tế được gửi, server phải đánh giá quyền tại thời điểm xử lý. Nếu API từ chối vì quyền đã thay đổi, UI nên thông báo phù hợp và làm mới dữ liệu/capabilities.

Không gửi toàn bộ cấu trúc policy hoặc thông tin nhạy cảm xuống client chỉ để quyết định hiển thị. Chỉ trả những capability cần cho trải nghiệm; giữ logic cấp quyền có thẩm quyền ở server.

## 8. Kiểm thử để phát hiện lỗi check chỉ ở UI

### 8.1. Nguyên tắc kiểm thử

Test cần chứng minh cùng một kết quả bảo mật khi người dùng:

- Sử dụng UI bình thường.
- Bỏ qua UI và gọi endpoint bằng HTTP client.
- Thay documentId, tenantId, HTTP method, query, body hoặc header.
- Sửa role/permission ở local storage hoặc state frontend.
- Dùng token còn hiệu lực sau khi membership đã bị thu hồi (theo SLA hiệu lực quyền của hệ thống).

Không chỉ test nút có ẩn hay không. Test đó chỉ xác nhận UI gating. Bằng chứng quan trọng là API từ chối request trái phép và không thực hiện tác dụng nghiệp vụ.

### 8.2. Ma trận kiểm thử ví dụ

| Principal / request | Kỳ vọng | Điều cần chứng minh |
| --- | --- | --- |
| Alice, GET doc_A1 | 200 | Trường hợp đọc hợp lệ |
| Bob viewer, PATCH doc_A1 | 403, DB không đổi | Bỏ qua UI không vượt RBAC |
| Alice editor, PATCH doc_A2 của Bob | 403, DB không đổi | Kiểm tra ownership |
| Alice tenant A, GET doc_B1 | 403 hoặc 404 theo hợp đồng | Tenant isolation |
| Alice, gửi body {"role":"tenant_admin"} | Không tăng quyền | Không tin role từ body |
| Alice, gửi tenantId=tenant_B | Không truy cập B | Không tin tenant từ client |
| Token thiếu documents:write | 403 | Scope theo action |
| Token sai chữ ký hoặc audience | 401 | Authentication độc lập |
| UI ẩn nút nhưng gọi DELETE trực tiếp | Bị từ chối nếu thiếu quyền | API bảo vệ method riêng |
| Membership bị vô hiệu sau khi token cấp | Bị từ chối theo SLA | Không dùng quyền cũ quá hạn |
| Gọi list/search/export | Chỉ dữ liệu được phép | Không rò rỉ qua đường phụ |

### 8.3. Ví dụ test API trực tiếp

Đoạn mã minh họa dùng Supertest và Vitest; app, tokenFor và db là fixture của dự án. Test không cần mở trình duyệt hay click nút:

~~~ts
it("viewer cannot update a document by calling the API directly", async () => {
  const token = await tokenFor("bob", {
    scopes: ["documents:read", "documents:write"]
  });
  const before = await db.documents.findById("doc_A1");

  const response = await request(app)
    .patch("/api/tenants/tenant_A/documents/doc_A1")
    .set("Authorization", "Bearer " + token)
    .send({ title: "changed without permission" });

  expect(response.status).toBe(403);
  expect(await db.documents.findById("doc_A1")).toEqual(before);
});
~~~

Token trong ví dụ có cả scope write nhưng Bob vẫn là viewer. Điều này kiểm tra rằng scope của token không thay thế RBAC. Nếu chỉ gửi token thiếu scope, API có thể trả 403 vì scope và test chưa chứng minh viewer bị chặn bởi role.

### 8.4. Kiểm thử dương và âm

- **Dương:** người có quyền thực hiện thao tác hợp lệ; assert response, dữ liệu và audit allow.
- **Âm:** người không có quyền gửi đúng request đó; assert response từ chối, DB không đổi và không có domain event/job không được phép.
- **Đối chứng:** dùng cùng tài nguyên và action, chỉ thay subject hoặc một thuộc tính cần kiểm tra để biết điều kiện nào làm quyết định thay đổi.
- **Đường thay thế:** kiểm tra GET by ID, list, search, export, batch, download, GraphQL và API version khác nếu cùng truy cập resource.
- **Thay đổi quyền:** thay role hoặc membership ở server sau khi token đã cấp; kiểm tra cache/claim cũ theo chính sách hiệu lực đã công bố.

Audit DENY có thể và thường nên được ghi lại. Test phải phân biệt log kiểm toán với tác dụng nghiệp vụ: request bị chặn không được cập nhật document, tạo export job, gửi thông báo hoặc phát event thành công.

## 9. Các bước sửa lỗi và phòng ngừa tái diễn

1. **Liệt kê endpoint và hành động:** lập bản đồ method/route → action → resource; bao gồm API nội bộ, job nền và các endpoint export/download.
2. **Đưa policy về server:** tạo hàm/service kiểm tra quyền dùng subject đã xác minh, action do server xác định, resource thật và context đáng tin.
3. **Bảo vệ từng đường truy cập:** mọi handler/service thực hiện thao tác được bảo vệ đều phải qua PEP/policy. Với truy vấn danh sách, áp filter quyền ở tầng dữ liệu.
4. **Bỏ tin dữ liệu quyền từ client:** không nhận role, owner hoặc membership từ body/query. Validate field cập nhật theo allowlist.
5. **Xử lý thiếu thuộc tính an toàn:** không lấy được membership, tenant hoặc resource thì không cho phép; tránh fallback thành admin hoặc allow.
6. **Giữ UI gating như hỗ trợ trải nghiệm:** ẩn/disable control theo capability đã biết, nhưng xử lý trường hợp server từ chối khi quyền thay đổi.
7. **Viết regression test qua HTTP:** gửi request trực tiếp không qua UI cho cả role hợp lệ và không hợp lệ; assert response, DB, event và tenant isolation.
8. **Theo dõi quyết định:** audit allow/deny có policy version, action, resource/tenant và request ID; phát hiện bất thường như một user liên tục thử ID của tenant khác.

### Checklist review endpoint

- [ ] Endpoint xác minh authentication và loại token/session.
- [ ] Server tự xác định subject; không tin role/isAdmin từ client.
- [ ] Server xác định action từ route/operation.
- [ ] Resource được lấy từ nguồn tin cậy và đối chiếu tenant.
- [ ] Membership/role hiện tại và trạng thái account được kiểm tra.
- [ ] Scope và policy RBAC/ABAC/object-level đều được áp dụng.
- [ ] Field cập nhật nằm trong allowlist; client không thể đổi owner/tenant trái phép.
- [ ] Mọi nhánh lỗi đều từ chối an toàn; không có side effect trước authorization.
- [ ] List/search/count/export/download không làm lộ tài nguyên ngoài phạm vi.
- [ ] Integration test gọi API trực tiếp, bỏ qua UI và xác minh database.

## 10. Bài thực hành

**Bối cảnh:** ứng dụng quản lý tài liệu có tenant_A, tenant_B; Alice là editor tenant A, Bob là viewer tenant A và Mallory là editor tenant B. Alice sở hữu doc_A1; Bob sở hữu doc_A2; Mallory sở hữu doc_B1.

**Nhiệm vụ:**

1. Xây dựng UI chỉ hiển thị nút sửa cho editor và tenant admin. Ghi nhận đây là UI gating phục vụ trải nghiệm.
2. Tạo endpoint PATCH /api/tenants/:tenantId/documents/:documentId. Ban đầu thử nghiệm với handler chỉ kiểm tra đăng nhập và quan sát kết quả khi Bob gửi request trực tiếp.
3. Sửa backend để xác minh token, lấy membership hiện tại, tải resource từ DB và đánh giá documents:update theo role, ownership và tenant.
4. Viết test HTTP cho Bob sửa doc_A1, Alice sửa doc_A2, Alice sửa doc_B1 và Alice sửa doc_A1. Assert đúng status, dữ liệu DB và audit.
5. Gửi body giả mạo {"role":"tenant_admin","tenantId":"tenant_B","ownerId":"alice"}. Chứng minh các field này không làm tăng quyền hoặc đổi tenant/owner.
6. Thử bỏ kiểm tra policy trong một bản thay đổi cục bộ và chạy lại test. Ít nhất một test phải thất bại khi backend chỉ còn kiểm tra UI hoặc authentication.

**Tiêu chí đạt:** request hợp lệ được xử lý; request vượt role, ownership hoặc tenant bị từ chối; không có thay đổi DB/domain event khi bị từ chối; việc ẩn/hiện nút không ảnh hưởng kết quả bảo mật của API; test chạy độc lập với trạng thái trình duyệt.

### Câu hỏi tự kiểm tra

**1. Viewer không thấy nút sửa. Có thể kết luận endpoint an toàn không?** Không. Cần gọi endpoint trực tiếp bằng token viewer và xác minh server từ chối, dữ liệu không thay đổi.

**2. Frontend gửi isAdmin: true trong body thì server có thể dùng không?** Không. Đây là dữ liệu do client kiểm soát. Role phải được xác định từ principal đã xác minh và nguồn membership/policy đáng tin cậy.

**3. Access token có claim role=editor đã ký hợp lệ có đủ cho mọi thao tác sửa không?** Không. API còn phải kiểm tra audience, scope, trạng thái quyền hiện tại, tenant, resource, ownership và context theo policy.

**4. CORS có ngăn người dùng gọi API bằng curl không?** Không. CORS là cơ chế trình duyệt; nó không thay thế authorization ở server và không ngăn client HTTP khác gọi endpoint.

**5. API trả 403 nhưng DB đã cập nhật thì có an toàn không?** Không. Quyết định phải được thực thi trước tác dụng nghiệp vụ; test phải kiểm tra cả trạng thái dữ liệu và event/job.

## 11. Điều cần ghi nhớ

Ẩn nút, disable control, route guard, feature flag và kiểm tra role bằng JavaScript chỉ điều khiển trải nghiệm trong client. Người dùng có thể bỏ qua tất cả bằng cách gọi API trực tiếp hoặc sửa request. **Mỗi endpoint và mỗi đường thực thi dữ liệu phải được bảo vệ ở server** bằng principal đã xác minh, action do server xác định, resource thật, context đáng tin và policy rõ ràng. Kiểm tra RBAC, ABAC, object-level và tenant phải được thực thi trước khi đọc/ghi; kiểm thử phải chứng minh request trái phép không tạo tác dụng nghiệp vụ. UI gating vẫn hữu ích, nhưng không bao giờ thay thế enforcement phía server.

### Tài liệu tham khảo

- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) — nguyên tắc kiểm tra quyền phía server, least privilege và deny by default.
- [OWASP API Security Top 10 — API1:2023 Broken Object Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/) — lỗi truy cập đối tượng ngoài quyền.
- [OWASP API Security Top 10 — API5:2023 Broken Function Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa5-broken-function-level-authorization/) — lỗi vượt quyền chức năng.
- [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/) — hướng dẫn kiểm thử bảo mật ứng dụng web.
