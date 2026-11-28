# Authorization trong vòng đời request

Trong một hệ thống có nhiều người dùng, **authentication (xác thực)** trả lời câu hỏi *“Ai đang gửi request?”*, còn **authorization (phân quyền, quyết định cấp quyền)** trả lời câu hỏi *“Chủ thể đó có được thực hiện hành động này trên tài nguyên này, trong ngữ cảnh hiện tại không?”*. Đăng nhập thành công chỉ cung cấp danh tính; nó không bảo đảm người dùng được xem mọi tài liệu, thay đổi mọi cấu hình hay truy cập dữ liệu của tenant khác.

Authorization không phải một lần kiểm tra duy nhất ở đầu request. Một request có thể cần kiểm tra quyền gọi chức năng, quyền đối với **đúng đối tượng** được truy cập và phạm vi dữ liệu mà câu truy vấn được phép đọc hoặc sửa. Bài học này đi theo vòng đời một HTTP request từ lúc đến server đến khi trả response, minh họa bằng API quản lý tài liệu của một ứng dụng SaaS đa tenant.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Xác định các bước authentication, xây dựng ngữ cảnh tin cậy, authorization, truy vấn dữ liệu, thực thi và ghi kiểm toán trong một request.
- Mô hình hóa quyết định cấp quyền bằng **subject – action – resource – context** và phân biệt kiểm tra chức năng với kiểm tra theo đối tượng.
- Kết hợp **RBAC** (vai trò), **ABAC** (thuộc tính), quyền sở hữu và ranh giới **tenant** ở phía server.
- Chọn cách phản hồi khi bị từ chối, áp dụng nguyên tắc **deny by default**, giảm rò rỉ thông tin và tránh các lỗ hổng như BOLA/IDOR.
- Thiết kế kiểm thử để chứng minh việc thực thi phân quyền nhất quán tại API và tầng dữ liệu.

## 1. Từ request đến quyết định cấp quyền

Xét request:

```http
GET /api/tenants/t-42/documents/doc-900
Authorization: Bearer <access-token>
```

Server cần xác minh **người gửi là ai**, người đó có **thuộc tenant `t-42`** hay không, vai trò của họ cho phép **đọc tài liệu** không, và tài liệu `doc-900` có thuộc tenant đó cũng như có đáp ứng chính sách riêng tư hay không. Chỉ kiểm tra access token hợp lệ là chưa đủ.

| Thành phần | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Subject (chủ thể)** | Danh tính yêu cầu hành động; có thể là người dùng, dịch vụ, API client | Người dùng `u-17` |
| **Action (hành động)** | Thao tác cần thực hiện, dùng tên quyền nhất quán với chính sách | `document:read`, `document:update` |
| **Resource (tài nguyên)** | Đúng đối tượng hay tập đối tượng mà hành động tác động | Tài liệu `doc-900` |
| **Context (ngữ cảnh)** | Các yếu tố liên quan đến quyết định, được kiểm chứng từ nguồn thích hợp | Tenant hiện hành, tư cách thành viên, trạng thái tài liệu |

Một mô hình tư duy hữu ích là:

```text
Decision = Policy(subject, action, resource, context)
Decision ∈ {ALLOW, DENY}
```

Trong thực tế, bộ máy chính sách có thể trả thêm lý do, các nghĩa vụ cần thực hiện hoặc trạng thái lỗi. Tuy vậy, **khi không đủ thông tin để chứng minh quyền truy cập, kết quả an toàn mặc định là từ chối**. Không nên coi việc tìm không thấy chính sách hoặc lỗi dịch vụ phân quyền là `ALLOW`.

### Luồng xử lý tổng quát

```mermaid
flowchart TD
    A["Client gửi HTTP request"] --> B["Router / gateway: nhận diện endpoint"]
    B --> C{"Xác thực danh tính hợp lệ?"}
    C -- "Không" --> U["401 Unauthorized"]
    C -- "Có" --> D["Tạo subject và ngữ cảnh tin cậy"]
    D --> E["Xác định action và tenant"]
    E --> F{"Được gọi chức năng trong tenant?"}
    F -- "Không" --> V["403 Forbidden"]
    F -- "Có" --> G["Truy vấn tài nguyên có giới hạn tenant"]
    G --> H{"Tài nguyên tồn tại trong phạm vi?"}
    H -- "Không" --> N["404 Not Found"]
    H -- "Có" --> I{"Chính sách đối tượng/thuộc tính cho phép?"}
    I -- "Không" --> V
    I -- "Có" --> J["Đọc hoặc thay đổi dữ liệu có ràng buộc quyền"]
    J --> K["Trả response với dữ liệu được phép"]
    U --> L["Ghi nhận sự kiện phù hợp"]
    V --> L
    N --> L
    K --> L
```

Sơ đồ trình bày một cách triển khai phổ biến, không phải thứ tự cứng cho mọi API. Ví dụ, API liệt kê đối tượng có thể dùng chính sách phân quyền để *lọc ngay trong câu truy vấn*, thay vì tải tất cả đối tượng rồi kiểm tra từng cái. Điều quan trọng là **mọi đường đi đến dữ liệu hoặc thao tác nhạy cảm đều phải đi qua điểm thực thi chính sách thích hợp**.

## 2. Các điểm kiểm soát trong vòng đời request

### Bước 1: Nhận request và xác định thao tác

Router ánh xạ phương thức và đường dẫn thành chức năng. Server nên gán một action có nghĩa nghiệp vụ như `document:read`, `document:publish` hoặc `member:invite` thay vì suy quyền hoàn toàn từ HTTP verb: một request `POST` có thể tạo tài liệu, phê duyệt tài liệu hoặc mời người dùng, mỗi thao tác có chính sách khác nhau.

Ở bước này, gateway có thể áp dụng giới hạn kích thước request, kiểm tra định dạng và các quy tắc bảo vệ chung. Nhưng **kiểm tra tại gateway không thay thế kiểm tra quyền đối với dữ liệu nghiệp vụ**: gateway thường không biết người sở hữu tài liệu hoặc trạng thái của bản ghi trong cơ sở dữ liệu.

### Bước 2: Authentication để có danh tính đáng tin cậy

Server xác minh session, JWT, API key hoặc cơ chế xác thực đã được cấu hình. Với JWT, phải kiểm tra chữ ký và các điều kiện cần thiết như issuer, audience, thời hạn; với session, tra cứu trạng thái và hiệu lực. Nếu xác thực thất bại hoặc request yêu cầu đăng nhập mà chưa có thông tin xác thực, trả `401 Unauthorized` (thường kèm cơ chế challenge phù hợp).

Kết quả của bước này là một **principal/subject** có danh tính đã được xác minh. Tuy nhiên:

- `userId` lấy từ session/token hợp lệ có thể dùng làm định danh chủ thể.
- `tenantId` trong URL hoặc header là **đầu vào do client chọn**, không tự chứng minh quyền tham gia tenant đó.
- Role hay scope trong token chỉ dùng được nếu hệ thống tin cậy issuer, hiểu chính xác phạm vi áp dụng và chấp nhận độ trễ cập nhật quyền. Các quyền dễ thay đổi hoặc cần thu hồi ngay có thể phải tra cứu trạng thái hiện hành.

### Bước 3: Tạo ngữ cảnh authorization

Sau khi xác thực, server kết hợp dữ liệu đã kiểm chứng: user ID, tư cách thành viên của tenant, role trong **tenant cụ thể**, scope của client, chính sách tổ chức, và những thuộc tính cần thiết khác. Không lấy vai trò người dùng từ request body, không tin header `X-User-Role: admin` do client tự gắn.

Ví dụ cùng người dùng `u-17` có thể là `admin` trong tenant `t-42` nhưng chỉ là `viewer` trong tenant `t-99`. Role luôn cần gắn với **phạm vi**; một role toàn cục vô tình áp dụng cho mọi tenant là sai khác nguy hiểm.

### Bước 4: Kiểm tra quyền gọi chức năng

Tại controller, middleware hoặc service, **Policy Enforcement Point (PEP)** yêu cầu kiểm tra quyền cho action đã xác định. **Policy Decision Point (PDP)** trả quyết định bằng cách áp dụng chính sách đã cấu hình lên subject, action, resource và context.

Ví dụ, thao tác `document:publish` yêu cầu role `editor` hoặc `admin` trong tenant, trong khi `document:read` có thể cho phép `viewer`. Nếu chủ thể không có quyền gọi chức năng, dừng trước khi chạy tác vụ. Đây là lớp kiểm soát hữu ích chống **BFLA** (Broken Function Level Authorization), tức gọi trực tiếp endpoint mà vai trò của mình không được phép dùng.

### Bước 5: Xác minh đúng tài nguyên và ranh giới tenant

Quyền gọi chức năng chưa có nghĩa là được phép thao tác trên **mọi** bản ghi. Server phải nạp tài nguyên với ràng buộc tenant và đánh giá thuộc tính của chính tài nguyên đó: owner, người được chia sẻ, phân loại dữ liệu, trạng thái workflow, quan hệ với đối tượng cha, v.v.

Ví dụ, `editor` được cập nhật tài liệu do mình tạo nhưng không được sửa tài liệu đã khóa, hoặc `viewer` chỉ được đọc tài liệu công khai trong tenant. Với đường dẫn lồng nhau như `/projects/{projectId}/documents/{documentId}`, cần chứng minh tài liệu **thực sự thuộc project** đó; việc project và document cùng tồn tại riêng lẻ không đủ.

Đây là nơi ngăn **BOLA** (Broken Object Level Authorization), thường được gọi là **IDOR**: đổi ID trong URL để đọc hoặc sửa đối tượng không thuộc quyền của mình.

### Bước 6: Áp dụng giới hạn quyền tại tầng truy vấn và thao tác

Với API danh sách, phân quyền phải tác động đến **tập kết quả**: chỉ truy vấn các bản ghi mà subject được phép xem, kết hợp tenant, ownership, chia sẻ và thuộc tính khác. Không tải mọi tài liệu của hệ thống rồi dựa vào frontend để ẩn những hàng không được xem.

Với thao tác ghi, hãy lặp lại các ràng buộc quan trọng trong câu lệnh cập nhật hoặc trong transaction. Việc kiểm tra owner rồi cập nhật bằng ID duy nhất ở một thời điểm sau đó có thể gặp **TOCTOU** (time-of-check to time-of-use): owner, trạng thái hoặc quyền thay đổi giữa lúc kiểm tra và lúc ghi. Có thể dùng transaction, khóa bản ghi, điều kiện `WHERE` và/hoặc optimistic locking tùy tính chất nghiệp vụ.

### Bước 7: Trả response và ghi kiểm toán

Response chỉ chứa các trường được phép lộ. Việc được xem một tài liệu không đương nhiên cho phép xem giá trị nhạy cảm như internal notes, secret hoặc danh sách quyền quản trị. Với operation thất bại, response nên nhất quán để giảm tiết lộ sự tồn tại của tài nguyên.

Log kiểm toán có thể ghi `actorId`, `tenantId`, `action`, loại và định danh resource, kết quả `ALLOW/DENY`, thời điểm, request/correlation ID, phiên bản policy và lý do ở mức phù hợp. Không ghi access token, mật khẩu, nội dung nhạy cảm hoặc dữ liệu cá nhân không cần thiết. **Audit là khả năng truy vết quyết định, không phải cơ chế cấp quyền**; ghi log không sửa được một endpoint thiếu kiểm tra.

## 3. Kết hợp RBAC, ABAC và quyền theo đối tượng

Các mô hình thường phối hợp trong cùng request:

| Lớp kiểm soát | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **RBAC** | Vai trò của chủ thể có quyền thực hiện action không? | `viewer` có `document:read`, không có `document:publish` |
| **Tenant boundary** | Chủ thể có quyền trong tenant và tài nguyên có thuộc tenant đó không? | Người dùng thuộc `t-42` không được đọc dữ liệu `t-99` |
| **Object-level / ownership** | Chủ thể có quan hệ được phép với đúng tài nguyên không? | Chỉ owner hoặc người được chia sẻ được xem bản nháp riêng tư |
| **ABAC** | Thuộc tính của chủ thể, tài nguyên và ngữ cảnh có thỏa policy không? | Chỉ sửa khi `document.status = draft` và có quyền sửa |

Chẳng hạn, quyết định cập nhật một tài liệu có thể được mô tả như sau:

```text
ALLOW document:update khi đồng thời:
  subject là thành viên đang hoạt động của resource.tenantId
  subject có role editor hoặc admin trong tenant đó
  resource.status là draft
  và (subject là owner hoặc được cấp quyền edit trên resource)
Nếu bất kỳ điều kiện bắt buộc nào không thỏa: DENY.
```

Chính sách thực tế có thể khác ví dụ, nhưng các điều kiện phải **rõ ràng, có thể kiểm thử và cùng được áp dụng trên mọi điểm vào**: REST endpoint, GraphQL resolver, background job, admin API hoặc message consumer. Một worker nền dùng service identity cũng cần được cấp đúng quyền và phạm vi thao tác; không nên mặc định chạy với quyền vượt mọi tenant.

## 4. Ví dụ triển khai phía server

Ví dụ sau dùng mã minh họa gần với TypeScript để làm rõ trách nhiệm từng lớp, không phụ thuộc một framework hoặc ORM cụ thể. API: `GET /api/tenants/:tenantId/documents/:documentId`. Giả sử authentication middleware đã xác minh token và tải subject cùng membership từ nguồn tin cậy.

```ts
type Role = "viewer" | "editor" | "admin";
type Membership = {
  tenantId: string;
  role: Role;
  active: boolean;
};
type Subject = {
  userId: string;
  memberships: Membership[];
};
type Document = {
  id: string;
  tenantId: string;
  ownerId: string;
  visibility: "tenant" | "private";
  title: string;
  body: string;
};

function hasPermission(role: Role, action: "document:read"): boolean {
  const allowedRoles = {
    "document:read": ["viewer", "editor", "admin"],
  } as const;
  return allowedRoles[action].some(allowed => allowed === role);
}

async function getDocument(req: Request, res: Response) {
  // requireSubject chỉ trả subject đã xác thực; nếu không có, báo 401.
  const subject: Subject = requireSubject(req);
  const tenantId = req.params.tenantId;          // input, chưa đáng tin
  const documentId = req.params.documentId;      // input, chưa đáng tin

  // Role chỉ có hiệu lực trong tenant mà người dùng thật sự thuộc về.
  const membership = subject.memberships.find(
    m => m.tenantId === tenantId && m.active
  );
  if (!membership || !hasPermission(membership.role, "document:read")) {
    throw new ForbiddenError();                   // 403
  }

  // Truy vấn luôn giới hạn tenant; chọn chỉ những trường cần trả về.
  const document: Document | null = await documentRepository.findOne({
    id: documentId,
    tenantId,
  });
  if (!document) throw new NotFoundError();       // 404

  // Chính sách cụ thể cho object: private chỉ owner hoặc tenant admin.
  const canReadPrivate =
    document.ownerId === subject.userId || membership.role === "admin";
  if (document.visibility === "private" && !canReadPrivate) {
    throw new NotFoundError();                    // che sự tồn tại nếu policy yêu cầu
  }

  audit.record({
    actorId: subject.userId,
    tenantId,
    action: "document:read",
    resourceId: document.id,
    decision: "ALLOW",
  });
  return res.json({
    id: document.id,
    title: document.title,
    body: document.body,
  });
}
```

Ở đây `documentRepository.findOne({ id, tenantId })` được hiểu là truy vấn **đồng thời cả hai điều kiện** ở database. Phương thức repository, exception, cách ghi audit và kiểu `Request/Response` chỉ mang tính minh họa. Trong ứng dụng thật, một lớp xử lý lỗi chung nên trả mã trạng thái nhất quán và ghi log cả các trường hợp bị từ chối mà không làm rò dữ liệu nhạy cảm.

Để tránh nhầm lẫn giữa việc tải tài nguyên và cấp quyền, có thể tách mã thành `loadResourceWithinTenant`, `authorize(subject, action, resource, context)` và `execute`. Điểm cốt lõi là **service xử lý nghiệp vụ phải thực thi các bất biến về quyền**, kể cả khi có thêm endpoint mới không đi qua middleware cũ.

### Vì sao truy vấn phải giới hạn tenant?

Đoạn truy vấn an toàn về ranh giới tenant:

```sql
SELECT id, tenant_id, owner_id, visibility, title, body
FROM documents
WHERE id = :document_id
  AND tenant_id = :tenant_id;
```

Nếu chỉ truy vấn `WHERE id = :document_id` rồi mặc định tài liệu thuộc tenant trên URL, một người dùng có quyền trong `t-42` có thể truy xuất nhầm tài liệu `t-99` khi thay ID. Với API tìm kiếm, đếm, export, thống kê, phân trang và truy vấn các bảng liên quan, cùng nguyên tắc lọc theo phạm vi quyền phải được áp dụng nhất quán. **Không nên chỉ lọc danh sách hiển thị nhưng bỏ sót aggregate hoặc export**.

Đối với cập nhật, nên ràng buộc cả quyền nghiệp vụ và trạng thái khi ghi:

```sql
UPDATE documents
SET title = :new_title,
    version = version + 1
WHERE id = :document_id
  AND tenant_id = :tenant_id
  AND owner_id = :actor_id
  AND status = 'draft'
  AND version = :expected_version;
```

Ví dụ này minh họa policy “owner được sửa bản nháp” và optimistic locking. Nếu số dòng cập nhật bằng `0`, server cần xác định cách phản hồi phù hợp với nghiệp vụ (`404`, `403` hoặc `409`) mà không tiết lộ tài nguyên ngoài quyền. Lệnh SQL chỉ là **một phần** của bảo vệ: trước đó vẫn phải chứng minh quyền hành động/role, tư cách thành viên tenant và kiểm tra trường dữ liệu đầu vào được phép thay đổi.

## 5. Mã lỗi và giới hạn thông tin trả về

| Tình huống | Mã HTTP thường dùng | Lưu ý |
| --- | --- | --- |
| Chưa có hoặc không có thông tin xác thực hợp lệ cho tài nguyên yêu cầu đăng nhập | **401 Unauthorized** | Đây là lỗi **authentication**, dù tên HTTP status gây nhầm lẫn |
| Đã xác thực nhưng không có quyền thực hiện action | **403 Forbidden** | Không xác thực lại là cách giải quyết mặc định |
| Đối tượng không tồn tại trong phạm vi mà người gọi được phép nhìn thấy | **404 Not Found** | Có thể dùng để tránh tiết lộ đối tượng bị cấm truy cập |
| Thao tác ghi gặp xung đột phiên bản/trạng thái | **409 Conflict** (hoặc mã phù hợp) | Chỉ khi đủ cơ sở để công khai thông tin xung đột |
| Được phép thực hiện và xử lý thành công | **200 / 201 / 204** tùy thao tác | Trả đúng dữ liệu và trường được phép xem |

Không có quy tắc rằng mọi trường hợp thiếu quyền đều phải trả `404`. Hãy có chính sách thống nhất giữa API và loại tài nguyên. Tránh trả thông báo như “Document doc-900 exists but belongs to another tenant” cho chủ thể chưa được phép biết thông tin đó.

## 6. Các lỗ hổng xuất hiện khi bỏ sót một điểm kiểm tra

| Sai sót | Kịch bản khai thác | Cách phòng ngừa |
| --- | --- | --- |
| **Chỉ kiểm tra đăng nhập** | Bất kỳ user đăng nhập nào cũng gọi được API quản trị | Kiểm tra action/permission ở phía server |
| **BOLA / IDOR** | Thay `documentId` để đọc tài liệu người khác | Authorization trên đúng object; query theo tenant, owner, chia sẻ |
| **BFLA** | `viewer` gọi thẳng endpoint `publish` dù UI đã ẩn nút | Kiểm tra quyền nghiệp vụ tại endpoint/service |
| **Vượt tenant** | User ở tenant A gửi đường dẫn hoặc header tenant B | Kiểm tra membership theo tenant; scoping tại DB và quan hệ liên quan |
| **Tin role/owner từ client** | Gửi body `role=admin` hoặc `ownerId` giả | Lấy quyền từ nguồn tin cậy; chỉ cho phép sửa trường đã được cấp quyền |
| **Mass assignment** | Request cập nhật lẫn `isAdmin`, `tenantId` hoặc `ownerId` | Whitelist trường cập nhật và phân quyền riêng cho trường nhạy cảm |
| **Lọc ở giao diện** | UI ẩn dữ liệu, nhưng API trả toàn bộ danh sách | Lọc tại server và database |
| **Bỏ qua kiểm tra khi có cache/job** | Cache dùng chung key; background worker xử lý mọi tenant | Đưa identity/tenant và policy vào ranh giới cache; phân quyền cả luồng nền |
| **Dùng quyền đã cũ** | Role bị thu hồi nhưng token/cache vẫn cho phép | Xác định thời hạn hiệu lực, invalidation và tra cứu lại khi cần |

**Defense in depth:** middleware giúp loại sớm các request không hợp lệ; service hiểu action nghiệp vụ; repository hoặc database bảo đảm truy vấn không vượt ranh giới dữ liệu. Một số hệ thống còn dùng Row Level Security (RLS) để tăng lớp bảo vệ, nhưng vẫn phải cấu hình database session/tenant context đúng cách và kiểm thử mọi đường truy cập.

## 7. Quản lý chính sách và trách nhiệm của từng lớp

Chính sách phân quyền nên có nguồn định nghĩa rõ ràng và có thể review. Tránh rải khắp mã nguồn các điều kiện khó theo dõi như `if (role === "admin")` ở nhiều controller với ý nghĩa khác nhau. Một bảng quyền hoặc policy engine tập trung có thể giúp sử dụng thống nhất tên action, role, resource, tenant và điều kiện ABAC.

Phân tách trách nhiệm thường gặp:

1. **Authentication component:** xác minh danh tính, session/token và cung cấp subject tin cậy.
2. **PEP ở API/service:** xác định action, tạo yêu cầu kiểm tra quyền và **thực sự chặn** request bị từ chối.
3. **PDP/policy layer:** trả quyết định dựa trên chính sách hiện hành và thuộc tính liên quan.
4. **Repository/database:** áp dụng scoping, kiểm tra điều kiện truy vấn/ghi, đảm bảo bất biến về dữ liệu.
5. **Audit/observability:** ghi nhận quyết định, chính sách được dùng và dữ liệu chẩn đoán phù hợp.

Khi thay đổi policy, cần có owner, review, version, kế hoạch triển khai/rollback và thử nghiệm trên trường hợp được phép lẫn bị từ chối. Cơ chế cache quyết định `ALLOW` phải cân nhắc **subject, tenant, action, resource, phiên bản policy và thời gian hiệu lực**, đặc biệt khi quyền có thể bị thu hồi. Khi PDP hoặc nguồn thuộc tính lỗi, hệ thống phải có phương án xử lý an toàn; không được âm thầm cấp quyền.

## 8. Kiểm thử authorization theo đường đi của request

Kiểm thử trực tiếp API, sử dụng danh tính và dữ liệu của ít nhất hai tenant. Chỉ kiểm thử màn hình “không thấy nút sửa” sẽ không phát hiện các endpoint thiếu PEP. Ví dụ dữ liệu:

- Tenant A: user `alice` là `editor`; tài liệu `A-1` do Alice sở hữu, `A-2` là bản nháp riêng tư của `bob`.
- Tenant B: user `charlie` là `admin`; tài liệu `B-1` thuộc tenant B.
- `alice` **không** là thành viên tenant B; `bob` không cấp quyền xem `A-2` cho Alice.

| Ca kiểm thử | Request / điều kiện | Kỳ vọng |
| --- | --- | --- |
| Chưa đăng nhập | GET tài liệu cần xác thực, không có session/token | `401` |
| Đúng tenant, được phép đọc | Alice GET `A-1` | Cho phép; chỉ trả trường hợp lệ |
| Sai tenant trong URL | Alice GET `/tenants/B/documents/B-1` | Từ chối; không trả nội dung B |
| Đánh tráo ID khác tenant | Alice GET `/tenants/A/documents/B-1` | Không tìm thấy trong phạm vi A; không trả dữ liệu B |
| Sai quyền đối tượng | Alice GET `A-2` | Từ chối/ẩn tồn tại theo policy |
| Sai quyền chức năng | `viewer` gọi endpoint publish | `403`; trạng thái tài liệu không đổi |
| Quyền bị thu hồi | Hủy membership rồi gửi request mới | Từ chối theo yêu cầu hiệu lực của hệ thống |
| Ghi bị cạnh tranh | Đối tượng đổi trạng thái/version trước UPDATE | Không ghi vượt điều kiện; xử lý xung đột phù hợp |
| Lọc tập dữ liệu | Alice gọi list/search/export/count | Không lộ bản ghi hoặc số liệu ngoài phạm vi được phép |
| Tự nâng quyền | Body chứa `role=admin` hoặc `tenantId=B` | Không thay đổi quyền hay ranh giới tenant |

Với mỗi ca bị từ chối, kiểm tra **cả HTTP response lẫn trạng thái dữ liệu**: không có bản ghi bị sửa, tác vụ nền không được phát đi, thông tin nhạy cảm không xuất hiện trong response hoặc log. Kiểm tra thêm mọi phiên bản endpoint, đường gọi nội bộ, API batch và trường hợp resource cha/con không khớp.

Có thể thực hiện kiểm thử kiểu **đổi subject × action × resource × tenant × trạng thái** để phát hiện thiếu lớp kiểm soát. Từ các điều kiện policy, sinh ít nhất một phép thử `ALLOW` và một phép thử `DENY` cho từng ràng buộc; luôn có ca không có quyền hay dữ liệu không tồn tại để xác nhận nguyên tắc deny by default.

## 9. Checklist khi thiết kế một endpoint mới

- Endpoint thực hiện **action nghiệp vụ** nào và action ấy được định nghĩa ở đâu?
- Subject đã qua authentication chưa? Tenant và role được xác nhận từ nguồn tin cậy nào?
- Chính sách cần kiểm tra role, quyền đối tượng, quan hệ owner, trạng thái và thuộc tính nào?
- Mọi truy vấn (đọc, cập nhật, tìm kiếm, thống kê, export) có ràng buộc tenant và phạm vi dữ liệu không?
- Kiểm tra quyền và thao tác ghi có chịu rủi ro TOCTOU không? Cần transaction hoặc điều kiện ghi nào?
- Khi bị từ chối, API trả lỗi nhất quán và không làm lộ tài nguyên ngoài quyền chứ?
- Có kiểm thử chéo tenant, đổi ID, gọi trực tiếp API, quyền bị thu hồi và đường xử lý nền không?
- Quyết định cho phép/từ chối có thể được truy vết mà không ghi lộ bí mật không?

## Tổng kết

Trong vòng đời request, authentication xác lập danh tính; authorization liên tục ràng buộc **chủ thể – hành động – tài nguyên – ngữ cảnh** vào một quyết định có thể thực thi và kiểm thử. Một thiết kế an toàn cần kiểm soát quyền **ở server**, kiểm tra **đúng đối tượng**, giới hạn **đúng tenant** và bảo vệ cả câu lệnh **đọc lẫn ghi**. RBAC giúp quyết định ai được gọi chức năng; ABAC, quan hệ owner và phạm vi tenant hoàn thiện quyết định cho từng tài nguyên cụ thể. Khi không chứng minh được quyền truy cập, hãy từ chối và ghi nhận sự kiện phù hợp.
