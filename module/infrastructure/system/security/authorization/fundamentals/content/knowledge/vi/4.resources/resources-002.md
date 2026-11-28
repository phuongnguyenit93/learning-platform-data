# Resource identifier — Định danh tài nguyên trong phân quyền

> **Chương:** Resource (bổ sung 2)  
> **Module:** `SECURITY_AUTHORIZATION_FUNDAMENTALS`  
> **Trọng tâm:** Xác định **chính xác tài nguyên nào** đang được yêu cầu truy cập, tài nguyên đó thuộc phạm vi nào và hệ thống dựa trên định danh ấy để đưa ra, thực thi quyết định cấp quyền.

Một người dùng có thể được phép đọc tài liệu `doc_42` nhưng không được xem `doc_43`, dù hai tài liệu có cùng kiểu dữ liệu và cùng API. Hệ thống chỉ có thể thực thi sự khác biệt đó nếu xác định đúng **định danh tài nguyên (resource identifier)**, kết hợp với danh tính người gọi, hành động, tenant và trạng thái thực tế của tài nguyên.

Định danh giúp hệ thống **chỉ ra đối tượng**. Bản thân việc biết, đoán, tạo hoặc gửi được định danh **không chứng minh quyền truy cập** đối tượng đó. Đây là ranh giới cơ bản để tránh **BOLA (Broken Object Level Authorization)**, thường xuất hiện dưới tên **IDOR (Insecure Direct Object Reference)**.

Sau bài học, người học có thể:

- Phân biệt `resource identifier` với loại tài nguyên, đường dẫn API, thuộc tính tài nguyên và quyền truy cập.
- Chọn phạm vi định danh phù hợp với hệ thống đa tenant; kiểm tra sự khớp nhau giữa tenant, đối tượng và chủ thể.
- Thiết kế API và truy vấn dữ liệu dùng ID do client cung cấp mà vẫn bảo đảm kiểm soát quyền tại server.
- Nhận diện lỗi khi dùng ID tuần tự, UUID, slug, đường dẫn lưu trữ, alias hoặc ID của tài nguyên con.
- Viết kiểm thử hoán đổi ID, vượt ranh giới tenant, truy cập đối tượng không thuộc sở hữu và các tình huống định danh không nhất quán.

## 1. Resource identifier là gì?

**Resource** là đối tượng nghiệp vụ hoặc đối tượng kỹ thuật được kiểm soát quyền: tài liệu, hóa đơn, báo cáo, dự án, bản ghi người dùng, ảnh đính kèm, đối tượng trong object storage hoặc một cấu hình hệ thống.

**Resource identifier** là một giá trị được hệ thống dùng để **phân biệt và tham chiếu một tài nguyên trong một phạm vi đã xác định**. Ví dụ:

~~~text
resourceType = document
resourceId   = doc_42
tenantId     = tenant_acme
~~~

Ba giá trị trên trả lời những câu hỏi khác nhau:

| Khái niệm | Câu hỏi | Ví dụ | Vai trò trong authorization |
|---|---|---|---|
| **Resource type** | Đây là loại đối tượng gì? | `document` | Giúp chọn chính sách cho nhóm tài nguyên |
| **Resource identifier** | Là đối tượng nào? | `doc_42` | Giúp chỉ đúng tài liệu cần xét quyền |
| **Resource scope** | ID có hiệu lực trong phạm vi nào? | `tenant_acme` | Ngăn nhầm đối tượng trùng ID và truy cập xuyên tenant |
| **Resource attributes** | Đối tượng có đặc điểm gì? | `ownerId=u17`, `locked=false` | Điều kiện ABAC hoặc chính sách theo đối tượng |
| **Action** | Người gọi định làm gì? | `document.read`, `document.update` | Chọn quyền cụ thể cần kiểm tra |
| **Subject** | Ai đang yêu cầu? | `u17` | Đối chiếu vai trò, membership và quan hệ với đối tượng |

Một định danh không nhất thiết là số. Nó có thể là khóa cơ sở dữ liệu, UUID, ULID, slug, chuỗi có tiền tố, hoặc khóa ghép. Điều quyết định tính đúng đắn của chính sách là **hệ thống diễn giải cùng một định danh thành cùng một đối tượng**, trong cùng phạm vi.

### ID, URL và tài nguyên thực tế

Ví dụ:

~~~http
GET /api/tenants/tenant_acme/documents/doc_42
Authorization: Bearer <access-token>
~~~

Ở đây:

- `/api/tenants/tenant_acme/documents/doc_42` là **đường dẫn yêu cầu**.
- `doc_42` là **định danh tài liệu** mà client muốn đọc.
- `tenant_acme` là **tenant client yêu cầu**; server vẫn phải xác minh membership và tenant thực của tài liệu.
- Bản ghi tài liệu được tải từ nguồn dữ liệu tin cậy mới cung cấp các thuộc tính phục vụ quyết định quyền.

**URL chỉ đưa ra yêu cầu truy cập.** Không được coi việc client gửi được URL là bằng chứng sở hữu tài nguyên.

## 2. Phạm vi duy nhất của định danh: global hay theo tenant?

Một ID chỉ có ý nghĩa khi biết **phạm vi duy nhất (uniqueness scope)** của nó.

### Định danh duy nhất toàn hệ thống (global ID)

Nếu `doc_42` chỉ tồn tại một lần trong toàn bộ hệ thống, backend có thể tìm theo ID. Tuy nhiên, khi thực thi phân quyền vẫn phải kiểm tra tài liệu đó thuộc tenant nào và người gọi có quyền tại tenant ấy hay không.

~~~text
documents
  id      = doc_42           // duy nhất toàn hệ thống
  tenant  = tenant_acme
  ownerId = u17
~~~

Tìm thấy đối tượng bằng `id` **không đồng nghĩa** được trả đối tượng cho người gọi.

### Định danh duy nhất trong tenant (tenant-scoped ID)

Nếu các tenant có thể có cùng số tài liệu `42`, danh tính đầy đủ của tài liệu là cặp:

~~~text
(tenantId, documentId)

(tenant_acme, 42) ≠ (tenant_beta, 42)
~~~

Cơ sở dữ liệu cần ràng buộc tính duy nhất theo khóa ghép, chẳng hạn `UNIQUE (tenant_id, id)`. API và policy cũng phải giữ nguyên phạm vi đó:

~~~text
resource identity = document + tenant_acme + 42
~~~

Nếu chỉ dùng `42` làm khóa cache, khóa ACL hoặc tham số kiểm tra quyền, dữ liệu/quyền của các tenant có thể bị nhầm lẫn.

### Những câu hỏi cần trả lời khi thiết kế ID

1. ID là duy nhất toàn hệ thống hay chỉ trong một tenant, dự án, thư mục hoặc loại tài nguyên?
2. ID có thay đổi khi tài nguyên được di chuyển, đổi tên, chuyển tenant hoặc được sao chép không?
3. Một ID đã xóa có thể được tái sử dụng không? Nếu có, dữ liệu cache, link cũ và ACL cũ có gây nhầm đối tượng không?
4. Tài nguyên con có cần định danh gắn với tài nguyên cha không?
5. Khi người dùng gửi ID ngoài phạm vi của họ, hệ thống sẽ không tìm thấy đối tượng theo **phạm vi được phép** hay sẽ tìm thấy rồi phải từ chối?

Khuyến nghị thực tế: xác định rõ **resource type + scope + identifier** ở ranh giới API, data layer và policy engine. Nếu dùng ID toàn hệ thống, vẫn luôn mang theo tenant/owner khi quyết định quyền.

## 3. Biết identifier không có nghĩa là có quyền

Hãy xét ứng dụng hóa đơn:

~~~http
GET /api/invoices/1001
GET /api/invoices/1002
GET /api/invoices/1003
~~~

Nếu server chỉ kiểm tra rằng người gọi đã đăng nhập, rồi tìm hóa đơn theo ID và trả về, người dùng có thể sửa số trong URL để đọc hóa đơn của người khác.

Đây là lỗ hổng **BOLA/IDOR**: hệ thống tham chiếu được đối tượng nhưng **không kiểm tra đầy đủ quyền trên đối tượng đó**.

Thay ID tăng dần bằng UUID không giải quyết gốc rễ:

~~~http
GET /api/invoices/6ebc1a54-4cf5-45fa-8c3d-3f18a8941e8c
~~~

UUID khó đoán có thể giảm cơ hội dò quét, nhưng ID vẫn có thể lộ qua đường dẫn chia sẻ, email, log, kết quả tìm kiếm, lỗi ứng dụng hoặc referrer. Một khi ID được biết, hệ thống vẫn phải kiểm tra quyền.

| Dạng identifier | Ưu điểm thực dụng | Lưu ý bảo mật |
|---|---|---|
| ID số tăng dần | Đơn giản, dễ tra cứu | Dễ đoán; nhưng vấn đề chính vẫn là thiếu kiểm tra quyền |
| UUID ngẫu nhiên (ví dụ UUIDv4) | Khó đoán, tiện tạo phân tán | Không phải thông tin xác thực hay bằng chứng cấp quyền |
| ULID / ID có yếu tố thời gian | Dễ tạo, có tính sắp xếp | Có thể bộc lộ thông tin tương đối về thời điểm tạo; vẫn cần phân quyền |
| Slug như `annual-report` | Dễ đọc trong URL | Có thể đổi tên, trùng trong từng tenant, không bảo đảm bí mật |
| Khóa ghép `(tenant_id, id)` | Thể hiện ranh giới tenant rõ ràng | Phải bảo toàn cả hai thành phần trong truy vấn, cache và quyết định |
| Khóa object storage như `reports/2026/a.pdf` | Phù hợp tệp và thư mục logic | Prefix hoặc đường dẫn không tự chứng minh quyền; phải kiểm tra chủ thể và tài nguyên gốc |

**Phân biệt identifier với credential/capability:** Một URL tải tệp được ký có thời hạn có thể đóng vai trò **khả năng truy cập được cấp có chủ đích**, vì nó chứa bằng chứng mật mã và giới hạn phạm vi/hành động/hạn dùng. Một URL chỉ chứa ID thông thường **không phải** capability. URL ký cần được bảo vệ khỏi rò rỉ và có thời hạn, giới hạn thao tác, cơ chế thu hồi phù hợp.

## 4. Decision phải sử dụng đúng resource identifier

Một quyết định cấp quyền có thể mô tả bằng:

~~~text
decision = evaluate(
  subject = u17,
  action  = document.update,
  resource = { type: document, id: doc_42, tenantId: tenant_acme },
  context = { membership: editor, resourceLocked: false },
  policy
)
~~~

Giả sử chính sách:

- `viewer` được đọc tài liệu trong tenant mình đang tham gia.
- `editor` được đọc và sửa tài liệu **do chính mình sở hữu** nếu tài liệu chưa khóa.
- `admin` có thể đọc và sửa tài liệu trong tenant mình quản trị, trừ tài liệu bị khóa.
- Tài khoản bị đình chỉ, membership không còn hiệu lực hoặc tài liệu ngoài tenant đều bị từ chối.

Với hai tài liệu:

| Tài nguyên | Tenant | Chủ sở hữu | Trạng thái |
|---|---|---|---|
| `doc_42` | `tenant_acme` | `u17` | Chưa khóa |
| `doc_43` | `tenant_acme` | `u19` | Chưa khóa |
| `doc_44` | `tenant_beta` | `u17` | Chưa khóa |

Người dùng `u17` là `editor` của `tenant_acme` nhưng **không** có membership ở `tenant_beta`:

| Yêu cầu | Decision | Vì sao |
|---|---|---|
| `u17` đọc `doc_42` | `ALLOW` | Thành viên hợp lệ, đúng tenant |
| `u17` sửa `doc_42` | `ALLOW` | Đúng tenant, đúng owner, chưa khóa |
| `u17` đọc `doc_43` | `ALLOW` | Chính sách cho thành viên đọc trong tenant |
| `u17` sửa `doc_43` | `DENY` | Không sở hữu tài liệu |
| `u17` đọc `doc_44` | `DENY` | Không có membership tại tenant chứa tài liệu |
| `u17` sửa `doc_42` sau khi nó bị khóa | `DENY` | Điều kiện trạng thái đã thay đổi |

Vai trò `editor` chỉ cho biết một nhóm quyền tiềm năng. **Định danh cụ thể giúp hệ thống lấy đúng owner, tenant và trạng thái của từng đối tượng** để ra quyết định khác nhau.

### Khóa chính sách phải giữ đủ phạm vi

Một lời gọi kiểm tra quyền không nên thiếu tài nguyên cụ thể:

~~~ts
// Không đủ ngữ cảnh cho quyền cấp đối tượng:
can(user, "document.update");

// Đầy đủ hơn:
can(user, "document.update", {
  type: "document",
  id: document.id,
  tenantId: document.tenantId,
  ownerId: document.ownerId,
  locked: document.locked
});
~~~

Các thuộc tính `tenantId`, `ownerId` và `locked` phải xuất phát từ dữ liệu đã được server kiểm chứng. Không nhận một object tùy ý do client tạo rồi coi đó là tài nguyên thật.

## 5. Đường đi an toàn của resource identifier từ API tới cơ sở dữ liệu

Một luồng đọc/sửa đối tượng thường qua các bước:

~~~mermaid
flowchart TD
    A[Client gửi tenantId và resourceId] --> B[Server xác thực subject]
    B --> C[Kiểm tra định dạng và chuẩn hóa ID]
    C --> D[Kiểm tra membership trong tenant]
    D --> E[Tra cứu tài nguyên ràng buộc tenant]
    E --> F{Tìm thấy trong phạm vi được phép?}
    F -- Không --> G[Từ chối hoặc 404 theo hợp đồng API]
    F -- Có --> H[PDP đánh giá role, owner, action, context]
    H --> I{ALLOW?}
    I -- Không --> J[PEP từ chối]
    I -- Có --> K[PEP thực thi tại server]
    K --> L[Truy vấn ghi có điều kiện hoặc transaction nếu cần]
~~~

Các bước quan trọng:

1. **Chủ thể** phải lấy từ phiên hoặc token đã xác thực; không tin `userId` trong body.
2. **ID đầu vào** cần kiểm tra dạng hợp lệ trước khi dùng. Kiểm tra định dạng chỉ giúp xử lý an toàn, không đồng nghĩa kiểm tra quyền.
3. **Membership** được xác minh cho tenant mà request yêu cầu truy cập.
4. **Resource** được truy vấn trong tenant tương ứng, thay vì tra cứu toàn cục rồi vô tình đưa dữ liệu của tenant khác vào response.
5. **PDP** đưa ra quyết định theo cả vai trò, hành động, owner, trạng thái và các ràng buộc nghiệp vụ.
6. **PEP** thực thi kết quả trong API/service/data layer. Với thao tác thay đổi dữ liệu, cần bảo vệ điều kiện tại thời điểm ghi.

Một endpoint không được bỏ qua bước 4–6 chỉ vì middleware đã xác thực thành công hoặc UI không hiển thị nút sửa.

### Ví dụ TypeScript ở service

Ví dụ dưới đây chỉ trình bày các trách nhiệm chính; repository và helper là interface minh họa, không phải thư viện có sẵn.

~~~ts
type Role = "viewer" | "editor" | "admin";

type Membership = {
  tenantId: string;
  userId: string;
  role: Role;
  active: boolean;
};

type Document = {
  id: string;
  tenantId: string;
  ownerId: string;
  locked: boolean;
};

function mayUpdate(
  actorId: string,
  membership: Membership,
  document: Document
): boolean {
  if (!membership.active || membership.userId !== actorId) return false;
  if (membership.tenantId !== document.tenantId) return false;
  if (document.locked) return false;

  return membership.role === "admin" ||
    (membership.role === "editor" && document.ownerId === actorId);
}

async function updateDocument(request: Request) {
  const actor = request.authenticatedUser;
  if (!actor) return http(401);
  if (actor.suspended) return http(403);

  // Cả hai ID từ URL chỉ là đối tượng/phạm vi được yêu cầu.
  const tenantId = parseTenantId(request.params.tenantId);
  const documentId = parseDocumentId(request.params.documentId);
  if (!tenantId || !documentId) return http(400);

  const membership = await memberships.findActive(actor.id, tenantId);
  if (!membership) return http(404);

  // Điều kiện tenant nằm ngay trong tra cứu tài nguyên.
  const document = await documents.findOne({
    id: documentId,
    tenantId
  });
  if (!document) return http(404);

  if (!mayUpdate(actor.id, membership, document)) return http(403);

  const title = validateTitle(request.body.title);
  const changed = await documents.updateTitleIfAuthorized({
    tenantId,
    documentId,
    actorId: actor.id,
    title
  });

  // Repository phải tái kiểm tra điều kiện khi ghi.
  return changed ? http(204) : http(409);
}
~~~

**Yêu cầu đối với `updateTitleIfAuthorized`:** kiểm tra lại trong cùng giao dịch hoặc lệnh cập nhật các điều kiện còn có thể thay đổi: tenant, membership hiện hành, tài khoản, vai trò, owner và trạng thái khóa. Nếu quyền bị thu hồi hoặc tài liệu bị khóa sau lần kiểm tra trước, thao tác phải không ghi. Điều này ngăn lỗi **TOCTOU** (*time of check to time of use*).

### Ví dụ SQL giới hạn đúng tenant và object

Giả sử bảng `documents` có cột `id`, `tenant_id`, `owner_id`, `locked`, `title`; bảng `memberships` có `tenant_id`, `user_id`, `role`, `active`; bảng `users` có `id`, `suspended`.

Truy vấn PostgreSQL minh họa một cập nhật có điều kiện, chỉ thành công khi mọi điều kiện vẫn đúng ngay lúc cập nhật:

~~~sql
-- $1 = tiêu đề mới
-- $2 = tenantId từ route đã được kiểm tra
-- $3 = documentId từ route đã được kiểm tra
-- $4 = actorId từ phiên xác thực trên server
UPDATE documents AS d
SET title = $1
FROM memberships AS m
JOIN users AS u ON u.id = m.user_id
WHERE d.tenant_id = $2
  AND d.id = $3
  AND m.tenant_id = d.tenant_id
  AND m.user_id = $4
  AND m.active = TRUE
  AND u.suspended = FALSE
  AND d.locked = FALSE
  AND (
    m.role = 'admin'
    OR (m.role = 'editor' AND d.owner_id = m.user_id)
  )
RETURNING d.id;
~~~

Sử dụng **tham số truy vấn**, không ghép chuỗi SQL từ ID hoặc nội dung request. Nếu không có hàng nào được cập nhật, API phải xử lý theo hợp đồng phù hợp, tránh suy đoán hoặc tiết lộ nguyên nhân mà người gọi không có quyền biết.

Truy vấn ràng buộc theo `tenant_id` hỗ trợ cô lập tenant; nếu áp dụng **row-level security (RLS)** trong database, cần cấu hình ngữ cảnh chủ thể/tenant tin cậy và kiểm tra cơ chế RLS có bao phủ cả đọc lẫn ghi. RLS là một lớp bảo vệ hữu ích, không thay thế việc hiểu rõ yêu cầu nghiệp vụ.

## 6. Canonical identifier: cùng một đối tượng phải được hiểu nhất quán

**Canonicalization** là quá trình đưa các biểu diễn hợp lệ về một dạng chuẩn trước khi so sánh, lưu trữ, đánh giá chính sách hoặc lập khóa cache.

Ví dụ, hệ thống có thể nhận ID dạng chữ hoa và chữ thường, hoặc alias thân thiện:

~~~text
DOC-42
doc-42
reports-2026
reports-2026-final
~~~

Nếu lớp router diễn giải hai chuỗi là cùng tài liệu, nhưng lớp phân quyền hoặc lớp cache coi chúng là hai tài nguyên khác nhau, kẻ tấn công có thể khai thác sự lệch cách hiểu. Vì thế cần định nghĩa **một quy tắc duy nhất** cho từng loại ID:

| Vấn đề | Quy tắc nên xác định |
|---|---|
| Chữ hoa/chữ thường | ID có phân biệt chữ hoa không? Nếu không, chuẩn hóa theo cùng quy tắc ở mọi lớp |
| Unicode | Có cho phép tên Unicode hoặc slug không? Chọn và áp dụng quy tắc chuẩn hóa nhất quán, ví dụ NFC khi phù hợp |
| Số và số 0 đầu | `42` và `0042` là một hay hai ID? Không để DB và middleware hiểu khác nhau |
| Percent-encoding trong URL | Giải mã một cách nhất quán tại một ranh giới; tránh double-decoding và khác biệt router/storage |
| Dấu phân cách `/` hoặc `..` trong khóa đường dẫn | Phân biệt ID thông thường với path; kiểm tra segment và đường dẫn chuẩn trước khi tra cứu |
| Alias/slug đổi tên | Resolve alias về **internal canonical ID** trước khi kiểm tra ACL/quyền và lưu audit |
| ID không đúng loại | Không dùng ID của `invoice` như ID của `document`; gắn resource type rõ ràng |

**Ví dụ phân tích sai:** một lớp dùng `file%2Fsecret` làm chuỗi literal để kiểm tra ACL, còn lớp khác giải mã thành `file/secret` trước khi mở tệp. Khi hai lớp nhìn thấy hai tài nguyên khác nhau, chính sách không còn được áp dụng vào đúng đối tượng.

Cách xử lý thực tế là giới hạn định dạng ID, parse và chuẩn hóa bằng một cơ chế được thống nhất, resolve về danh tính nội bộ rồi dùng **chính danh tính đó** cho truy vấn, quyết định quyền và thực thi. Với đường dẫn tệp, cần kiểm tra cả đường dẫn đã chuẩn hóa theo root được cấp quyền; tuyệt đối không nối tùy ý chuỗi client vào đường dẫn vật lý.

## 7. Identifier trong tài nguyên có cấu trúc phân cấp

Một resource có thể có đối tượng cha và con:

~~~text
Tenant tenant_acme
  Project project_9
    Document doc_42
      Attachment attachment_3
~~~

Ví dụ API:

~~~http
GET /tenants/tenant_acme/projects/project_9/documents/doc_42/attachments/attachment_3
~~~

Không đủ để kiểm tra chỉ `attachment_3` tồn tại. Backend cần xác minh:

- `project_9` thuộc `tenant_acme`.
- `doc_42` thực sự nằm trong `project_9`.
- `attachment_3` thực sự thuộc `doc_42`.
- Người gọi có quyền yêu cầu hành động với attachment, trực tiếp hoặc theo quy tắc kế thừa từ tài liệu/dự án.

Lỗi thường gặp: một endpoint kiểm tra quyền trên `project_9` rồi lấy attachment theo ID toàn cục, khiến client thay `attachment_3` bằng ID của dự án khác mà vẫn tải được tệp.

Kiểm tra an toàn có thể bao gồm quan hệ trong chính câu truy vấn:

~~~sql
SELECT a.id, a.object_key, a.content_type
FROM attachments AS a
JOIN documents AS d ON d.id = a.document_id
JOIN projects AS p ON p.id = d.project_id
WHERE a.id = $1
  AND d.id = $2
  AND p.id = $3
  AND p.tenant_id = $4;
~~~

Truy vấn này chỉ xác nhận **cấu trúc tài nguyên và phạm vi**; server vẫn phải xác minh membership và chính sách đọc attachment trước khi trả tệp. Nếu ID chỉ duy nhất theo tenant, mọi phép join phải dùng đầy đủ khóa ghép tương ứng, ví dụ `(tenant_id, id)`.

### Đổi tên, di chuyển, sao chép và xóa

- **Đổi tên:** nên giữ internal ID ổn định nếu nghiệp vụ cho phép; tên/slug là thuộc tính hiển thị.
- **Di chuyển sang dự án/tenant khác:** quyền phải được đánh giá lại theo phạm vi và quan hệ mới; không mặc định giữ ACL cũ khi ngữ nghĩa sở hữu thay đổi.
- **Sao chép:** bản sao nên có định danh mới; không vô tình kế thừa quyền nhạy cảm trừ khi chính sách quy định.
- **Xóa mềm/khôi phục:** policy phải xét trạng thái đối tượng; tránh dùng ID của bản ghi đã xóa như một bản ghi đang hoạt động.
- **Tái sử dụng ID:** cần cân nhắc link, cache, log và ACL cũ có thể trỏ nhầm sang tài nguyên mới. Với ID được dùng bên ngoài hệ thống, thường nên tránh tái sử dụng.

## 8. Object-level ACL, RBAC, ABAC và quan hệ tài nguyên

Một số hệ thống dùng danh sách quyền trên từng đối tượng (**ACL**), chẳng hạn:

~~~text
resourceType   resourceId   subjectId   permission
document       doc_42       u17         read
document       doc_42       u19         update
document       doc_43       u17         read
~~~

Mỗi dòng ACL chỉ có ý nghĩa khi `resourceId` xác định đúng một đối tượng trong phạm vi tương ứng. Nếu ID chỉ duy nhất theo tenant, bảng ACL cần cả `tenantId`; nếu một hệ thống có nhiều resource type dùng cùng ID, cần ràng buộc cả `resourceType`.

Ngoài ACL trực tiếp, có thể dùng quan hệ **ReBAC**: người dùng được xem tài liệu vì là thành viên của nhóm được chia sẻ hoặc thuộc dự án chứa tài liệu. Khi đó, quyết định quyền đi qua **resource identifier và các cạnh quan hệ đáng tin cậy**.

Ví dụ kết hợp các lớp quyền:

~~~text
ALLOW document.read khi:
  subject là thành viên hợp lệ của tenant chứa document
  VÀ (
       role có quyền đọc loại document đó
       HOẶC subject có ACL read trên đúng document
       HOẶC subject thuộc nhóm được chia sẻ đúng document
     )
  VÀ tài khoản không bị đình chỉ
  VÀ các điều kiện bảo vệ bắt buộc khác đều thỏa
Ngược lại: DENY
~~~

Cần định nghĩa thứ tự và thuật toán kết hợp quy tắc để không một `ALLOW` của ACL vô tình vượt qua điều kiện từ chối cứng như ranh giới tenant. Trong ví dụ trên, **membership tenant và trạng thái tài khoản là điều kiện bắt buộc**, dù người gọi có ACL.

## 9. Rủi ro khi identifier xuất hiện ở những đường truy cập khác

Một policy chỉ bảo vệ `GET /documents/:id` chưa đủ nếu cùng tài nguyên còn xuất hiện ở API tải file, tìm kiếm, xuất báo cáo hoặc công việc nền.

| Bề mặt | Lỗi với identifier | Biện pháp chính |
|---|---|---|
| API chi tiết | Thay `doc_42` thành ID của người khác vẫn đọc được | Kiểm tra đúng resource và tenant tại server |
| API danh sách/tìm kiếm | Trả danh sách ID và metadata của tenant khác | Lọc truy vấn theo phạm vi được phép trước khi trả kết quả |
| Batch API | Kiểm tra quyền một ID rồi xử lý mọi ID trong mảng | Quyết định quyền **theo từng đối tượng** hoặc dùng truy vấn ràng buộc toàn bộ |
| Export/download | Kiểm tra quyền trang xem nhưng bỏ qua endpoint tải | Áp dụng chính sách ở mọi đường đọc nội dung |
| Object storage | Dựng khóa tệp theo chuỗi `tenantId/path` do client gửi | Resolve bản ghi tệp đã được cấp quyền rồi mới lấy storage key tin cậy |
| Cache/CDN | Chỉ dùng `resourceId` làm khóa cho nội dung riêng tư | Định nghĩa khóa/phân vùng theo scope, quyền và chính sách cache phù hợp |
| Webhook/job nền | Đã kiểm quyền lúc tạo job, xử lý ID rất lâu sau | Quy định rõ actor/tenant và kiểm lại quyền hoặc trạng thái trước hành động nhạy cảm |
| Audit log | Ghi tên, ID hoặc đường dẫn nhạy cảm cho mọi người xem | Phân quyền đọc log, che/giới hạn dữ liệu cần thiết |
| GraphQL/nested API | Resolver tài liệu con tải trực tiếp bằng ID, bỏ qua tenant cha | Tái kiểm tra resource scope ở resolver hoặc data-access layer |

Khi trả lỗi cho yêu cầu ngoài phạm vi, API có thể chọn `403 Forbidden` hoặc `404 Not Found` theo hợp đồng và chính sách chống lộ sự tồn tại đối tượng. `401 Unauthorized` thường dùng khi chưa có xác thực hợp lệ. Cần nhất quán giữa các endpoint để tránh tiết lộ thông tin qua thông điệp hoặc khác biệt hành vi.

### Không biến identifier thành khóa cache quyết định quá rộng

Một cache quyết định kiểu:

~~~text
key = userId + ":document.read"
~~~

sẽ sai nếu người dùng có quyền ở một tài liệu nhưng không có quyền ở tài liệu khác. Khóa cache và chiến lược vô hiệu hóa phải phản ánh các yếu tố ảnh hưởng đến kết quả: chủ thể, action, resource type, resource ID, tenant, owner, policy version, membership và trạng thái liên quan. Với thao tác nhạy cảm, cần cân nhắc tái đánh giá gần thời điểm thực thi.

## 10. Thiết kế kiểm thử quanh resource identifier

Kiểm thử chỉ với ID “của mình” sẽ bỏ sót lỗi truy cập theo đối tượng. Tối thiểu tạo **hai người dùng, hai tenant, nhiều đối tượng với owner khác nhau** rồi thử hoán đổi identifier.

| Tình huống | Kết quả mong đợi |
|---|---|
| `viewer` hợp lệ đọc `doc_42` đúng tenant | Cho phép nếu chính sách quy định |
| `editor u17` sửa `doc_42` do chính mình sở hữu | Cho phép nếu tài liệu chưa khóa |
| `editor u17` thay ID thành `doc_43` của đồng nghiệp cùng tenant | Từ chối sửa |
| `admin` tenant A truy cập `doc_99` thuộc tenant B | Từ chối, không lộ dữ liệu tenant B |
| Cùng `documentId=42` tồn tại ở hai tenant | Tra cứu đúng bản ghi theo `(tenantId, id)` |
| Client đổi `tenantId` trên URL/body | Membership và tenant thực vẫn được kiểm tra |
| Client gửi `ownerId=u17` hoặc `role=admin` giả | Không ảnh hưởng quyết định từ dữ liệu server |
| ID không hợp lệ, quá dài, bị mã hóa bất thường | Bị xử lý theo quy tắc parse/validation an toàn |
| Đường dẫn alias và canonical ID cùng chỉ một tài liệu | Cùng policy và phạm vi được áp dụng |
| Tráo `attachmentId` của tài liệu/dự án khác | Không trả attachment |
| Nhiều ID trong một yêu cầu batch, có ID trái quyền | Không lộ/xử lý đối tượng trái quyền |
| Membership bị thu hồi hoặc tài liệu khóa ngay trước lúc ghi | Không có thay đổi trái phép |
| Truy cập qua search/export/download/job nền | Không bỏ qua kiểm tra cấp đối tượng |

Có hai lớp kiểm thử bổ sung nhau:

1. **Unit test policy**: đưa các tổ hợp `subject/action/resource/context` vào hàm quyết định và xác minh `ALLOW`/`DENY`.
2. **Integration test API/data layer**: thay ID trực tiếp trong request và kiểm tra dữ liệu trả về, số hàng thay đổi, isolation tenant, xử lý cache và phân quyền của mọi endpoint.

Test quan trọng là **không chỉ kiểm tra mã HTTP**: phải xác minh bản ghi ngoài phạm vi **không bị đọc, sửa, xóa, tải xuống hoặc đưa vào export**, kể cả khi API trả lỗi.

## 11. Bài tập thực hành: chọn khóa và đánh giá quyền

Một hệ thống có các dữ liệu:

~~~text
Tenant A:
  document (id = 42, owner = u1, locked = false)
  document (id = 43, owner = u2, locked = false)

Tenant B:
  document (id = 42, owner = u3, locked = false)
~~~

Người dùng `u1` có vai trò `editor` tại tenant A và **không** thuộc tenant B. `editor` chỉ được sửa tài liệu mình sở hữu; thành viên tenant được đọc tài liệu trong tenant mình.

Hãy tự trả lời:

1. Nếu truy vấn tìm tài liệu chỉ có `WHERE id = 42`, hệ thống có xác định chắc chắn đúng tài liệu không?
2. Khi `u1` yêu cầu sửa `(A, 42)`, decision là gì?
3. Khi `u1` thay ID thành `43` nhưng vẫn giữ tenant A, decision là gì?
4. Khi `u1` dùng `tenantId=B, documentId=42`, decision là gì?
5. Nếu thay `42` bằng UUID rất khó đoán, có thể bỏ kiểm tra tenant và owner không?
6. Nếu tài liệu `(A, 42)` được đổi slug nhưng giữ internal ID, kiểm tra ACL nên dùng slug cũ, slug mới hay internal ID?
7. Một attachment được truyền bằng ID hợp lệ, nhưng thực tế nằm dưới tài liệu của tenant B. Chỉ kiểm tra định dạng ID và việc attachment tồn tại có đủ không?

**Đáp án gợi ý:**

1. **Không.** ID `42` chỉ duy nhất trong từng tenant. Phải dùng cặp `(tenantId, documentId)` hoặc khóa đã được thiết kế bảo đảm tính duy nhất đúng phạm vi.
2. **`ALLOW`** nếu mọi điều kiện khác còn đúng: `u1` là editor thuộc tenant A, sở hữu `(A,42)`, đối tượng chưa khóa.
3. **`DENY`** cho sửa vì `(A,43)` thuộc `u2`. Chính định danh khác dẫn tới owner khác.
4. **`DENY`** vì `u1` không có membership ở tenant B, dù ID số là `42`.
5. **Không.** UUID không thay thế authorization.
6. **Internal canonical ID** sau khi resolve slug; alias không được tạo ra một thực thể quyền độc lập ngoài ý muốn.
7. **Không.** Phải kiểm tra quan hệ attachment → tài liệu cha → tenant và quyền truy cập tương ứng.

## 12. Checklist áp dụng trong dự án

Trước khi đưa một endpoint xử lý resource ID vào sử dụng, hãy tự kiểm tra:

- [ ] Đã định nghĩa **resource type**, tính duy nhất và **phạm vi** của identifier.
- [ ] Đã kiểm tra format và chuẩn hóa ID nhất quán giữa router, policy, cache và data layer.
- [ ] Đã xác thực subject và tải membership/thuộc tính từ nguồn server tin cậy.
- [ ] Đã tra cứu tài nguyên theo tenant/cha phù hợp, thay vì chỉ theo ID do client cung cấp.
- [ ] Đã đánh giá **action trên đối tượng cụ thể**, bao gồm role, owner, ACL, trạng thái và ngữ cảnh.
- [ ] Đã áp dụng quyết định tại server; từ chối mặc định nếu thiếu quyền hoặc lỗi đánh giá.
- [ ] Đã kiểm tra lại các điều kiện dễ thay đổi trong thao tác ghi hoặc transaction khi cần.
- [ ] Đã bảo vệ các lối đi khác: list, search, export, download, batch, attachment và job nền.
- [ ] Đã kiểm thử tráo ID trong cùng tenant, tráo tenant, tráo quan hệ cha/con và tình huống thu hồi quyền.
- [ ] Đã bảo đảm log, thông điệp lỗi và cache không để lộ dữ liệu từ resource ngoài phạm vi.

**Điểm ghi nhớ:** **Resource identifier xác định “đối tượng nào”, không xác định “ai có quyền”.** Một quyết định cấp quyền an toàn luôn kết hợp định danh đã được resolve chính xác với **subject, action, resource attributes, tenant và context**, sau đó thực thi chính sách tại server trên đúng đối tượng ấy.
