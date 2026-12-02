# Policy Enforcement Point (PEP): điểm thực thi quyết định phân quyền

## Mục tiêu học tập

Trong một hệ thống bảo mật, việc **xác định yêu cầu có được phép hay không** mới chỉ là một nửa bài toán. Nếu API vẫn đọc dữ liệu hoặc thực hiện cập nhật sau khi chính sách đã trả về `Deny`, quyết định cấp quyền không có giá trị bảo vệ. **Policy Enforcement Point (PEP)** là điểm kiểm soát thực sự **áp dụng quyết định authorization** vào yêu cầu truy cập: cho phép hành động hợp lệ tiếp tục, chặn hành động không hợp lệ và thực hiện những ràng buộc cần thiết trước khi dữ liệu hoặc trạng thái bị tác động.

Trong module phân quyền, PEP là mắt xích đưa mô hình **subject–action–resource–context**, RBAC, ABAC, quyền cấp đối tượng và tenant vào các luồng xử lý thật ở server.

Sau khi học, bạn có thể:

1. Giải thích nhiệm vụ PEP và phân biệt nó với **Policy Decision Point (PDP)**, **Policy Administration Point (PAP)** và **Policy Information Point (PIP)**.
2. Xác định nơi phải thực thi quyền trên API, service, database, GraphQL, WebSocket và job nền.
3. Thiết kế luồng **xác thực → dựng yêu cầu cấp quyền → đánh giá → thực thi** với nguyên tắc mặc định từ chối.
4. Giữ nguyên ranh giới tenant, đối tượng và trường dữ liệu trong cả truy vấn và thao tác ghi.
5. Xử lý lỗi PDP, thay đổi dữ liệu đồng thời, cache, audit và kiểm thử để chứng minh truy cập trái phép thật sự bị chặn.

## 1. PEP giải quyết vấn đề gì?

Giả sử người dùng An gửi:

```http
PATCH /api/documents/doc-42
Content-Type: application/json

{"title": "Bản cập nhật"}
```

Chính sách nghiệp vụ quy định:

- Người dùng phải có membership hợp lệ trong tenant chứa tài liệu.
- Role `editor` chỉ được sửa tài liệu **bản nháp do chính mình sở hữu**.
- Role `tenant_admin` có thể sửa các tài liệu bản nháp trong tenant đó.
- Tài liệu đã xuất bản hoặc thuộc tenant khác không được sửa bằng action này.

Một thành phần đánh giá chính sách có thể tính:

```text
authorize(An, document:update, doc-42, context) -> Deny
```

Nhưng nếu controller **không dùng kết quả** mà vẫn gọi `database.update("doc-42", ...)`, tài liệu vẫn bị sửa trái phép. Hệ thống có hàm authorization, nhưng **chưa có điểm thực thi đúng** trên đường xử lý này.

PEP đảm bảo luồng bắt buộc là:

```text
Yêu cầu cập nhật
    -> xác định subject, action, resource, context đáng tin cậy
    -> nhận quyết định authorization
    -> nếu không được Permit: chặn, không cập nhật
    -> nếu được Permit: thực thi đúng phạm vi đã cho phép
    -> phản hồi và ghi nhận kết quả
```

**PEP là vai trò kiến trúc, không bắt buộc là một sản phẩm hoặc một dịch vụ độc lập.** Nó có thể là middleware, handler, phương thức service, proxy/gateway, cơ chế row-level security hoặc một tổ hợp các thành phần bảo vệ những đường truy cập khác nhau.

## 2. PEP so với PDP, PAP và PIP

Bốn thành phần thường xuất hiện trong kiến trúc phân quyền:

| Thành phần | Vai trò | Câu hỏi chính | Ví dụ |
| --- | --- | --- | --- |
| **PEP — Policy Enforcement Point** | Thực thi quyết định, chặn hoặc cho tiếp tục thao tác | “Yêu cầu có được đi qua và dữ liệu nào được trả/ghi?” | Handler `PATCH /documents/:id` từ chối trước khi sửa |
| **PDP — Policy Decision Point** | Đánh giá chính sách để quyết định cho phép/từ chối | “Với subject, action, resource, context này thì quyết định là gì?” | `canUpdateDocument(...)` hoặc policy engine |
| **PAP — Policy Administration Point** | Quản trị, phê duyệt, phiên bản hóa và phát hành chính sách | “Quy tắc quyền nào đang có hiệu lực?” | Quản lý role–permission, chính sách tenant |
| **PIP — Policy Information Point** | Cung cấp thuộc tính để đánh giá chính sách | “Role, tenant, owner, status thực tế là gì?” | Membership repository, document metadata |

Sơ đồ luồng điển hình:

```mermaid
flowchart TD
    A[Client hoặc service gọi hành động] --> B[PEP nhận request sau xác thực]
    B --> C[Thu thập action và resource cụ thể]
    C --> D[PDP đánh giá chính sách]
    E[PAP quản lý chính sách] --> D
    F[PIP cung cấp thuộc tính tin cậy] --> D
    D -->|Permit| G[PEP thực thi đúng quyền và các ràng buộc]
    D -->|Deny hoặc lỗi không thể cho phép| H[PEP chặn hành động]
    G --> I[Database, service hoặc job được bảo vệ]
    G --> J[Audit kết quả]
    H --> K[Phản hồi từ chối và audit phù hợp]
```

Các điểm cần nhớ:

- **PDP ra quyết định; PEP thực thi quyết định.** Gọi PDP rồi bỏ qua kết quả là lỗi enforcement.
- **PAP quản lý chính sách; PEP không tự sửa chính sách** để cấp quyền tạm thời khi gặp lỗi.
- **PIP cung cấp dữ kiện; PEP/PDP không nên tin role, owner, tenant do client tự khai** nếu chúng quyết định quyền.
- Với ứng dụng nhỏ, cả bốn trách nhiệm có thể nằm trong một backend. Việc phân định trách nhiệm về mặt logic vẫn giúp kiểm thử và kiểm toán rõ hơn.

**Authentication** xác minh danh tính người yêu cầu. PEP thường sử dụng principal đã được xác thực, nhưng **đăng nhập thành công không đồng nghĩa được phép thực hiện hành động**. Với endpoint công khai, PEP có thể đánh giá một `anonymous subject` theo chính sách công khai thay vì bỏ qua authorization.

## 3. Một PEP đúng cần đảm bảo những bất biến nào?

### 3.1. Complete mediation: mọi đường đến thao tác đều phải được kiểm tra

Nếu cùng một dữ liệu có thể được sửa qua REST API, GraphQL mutation, job nền và công cụ quản trị, một endpoint được bảo vệ không đảm bảo các đường còn lại an toàn. Mỗi đường phải đi qua **điểm thực thi phù hợp** và áp chính sách cho action/resource thật.

Có thể tái sử dụng một service chung chứa enforcement, kết hợp kiểm tra tại biên và ràng buộc database. Với logic đặc quyền, nên tránh thiết kế mỗi controller tự thêm hoặc tự bỏ điều kiện quyền tùy ý.

### 3.2. Deny by default và fail closed

PEP nên chỉ cho phép hành động sau khi nhận được **kết quả Permit hợp lệ** và đáp ứng mọi điều kiện bắt buộc. Nếu PDP từ chối, không có policy phù hợp, thiếu thông tin quan trọng hoặc không thể đánh giá an toàn, PEP phải từ chối thao tác theo quy tắc của hệ thống.

Một số policy engine có kết quả:

| Kết quả từ PDP | Ý nghĩa | Hành vi thực thi an toàn |
| --- | --- | --- |
| `Permit` | Yêu cầu phù hợp chính sách cho phép | Tiếp tục **nếu** ràng buộc, nghĩa vụ và kiểm tra lúc thực thi đáp ứng |
| `Deny` | Chính sách từ chối | Chặn thao tác |
| `NotApplicable` | Không có chính sách áp dụng | Không tự coi là được phép; áp quy tắc kết hợp/mặc định |
| `Indeterminate` | Không đủ thông tin hoặc lỗi đánh giá | Không cho qua khi chưa có quyết định hợp lệ |

Quy tắc chi tiết tùy engine, nhưng **không được viết `if (decision !== "Deny") allow`**, vì như vậy `NotApplicable` hoặc lỗi có thể vô tình được cho phép.

Nếu PDP không khả dụng, server có thể phản hồi lỗi dịch vụ như `503` theo thiết kế vận hành. “Fail closed” có nghĩa **không thực hiện truy cập trái quyền**, không bắt buộc biến mọi sự cố thành HTTP `403`.

### 3.3. Đúng subject, action, resource và context

PEP cần bảo vệ đúng câu hỏi nghiệp vụ:

```text
subject  = u-17, editor tại tenant A
action   = document:update
resource = doc-42, tenant A, owner u-17, status draft
context  = tenant đang hoạt động, thời điểm, mức xác thực
```

Không thể thay cả quyết định bằng `isAuthenticated` hoặc `role === "editor"`; các kiểm tra đó chưa biết document cụ thể. Nếu subject là `editor` tenant A nhưng resource là tài liệu tenant B, phải từ chối dù role có tên giống nhau.

### 3.4. Quyết định phải chặn **trước khi gây tác dụng phụ**

PEP không được ghi dữ liệu, gửi email, phát thông báo hay enqueue job đặc quyền rồi mới kiểm tra quyền. Các thao tác bất khả đảo ngược hoặc tốn tài nguyên phải nằm sau điểm chặn hoặc trong transaction/quy trình có cơ chế kiểm tra và bù trừ rõ ràng.

### 3.5. Permit không có nghĩa được bỏ mọi ràng buộc phía sau

Một `Permit` cho `document:read` có thể chỉ áp dụng với **một đối tượng và một tập trường**. Nó không tự cho quyền đọc toàn bộ collection, tải bản xuất hàng loạt hoặc thay đổi owner. PEP phải bảo đảm **phạm vi thực tế** khớp phạm vi đã được cấp.

## 4. Đặt PEP ở đâu?

Không có một vị trí duy nhất luôn đủ cho mọi thao tác. Nên đặt kiểm tra gần **biên tin cậy** và đặc biệt gần nơi thực thi hành động có tác động.

| Vị trí | Thích hợp để bảo vệ | Giới hạn nếu dùng riêng lẻ |
| --- | --- | --- |
| **API gateway / reverse proxy** | Chặn endpoint thiếu token, kiểm tra scope tổng quát, giới hạn lưu lượng | Thường thiếu owner, tenant và trạng thái **từng resource** |
| **Middleware/route guard** | Bảo vệ action ở cấp route; yêu cầu đăng nhập hoặc quyền coarse-grained | Nếu không tải resource thì khó chống BOLA/IDOR |
| **Controller/handler** | Ánh xạ action và request, kiểm tra đối tượng cụ thể | Dễ lặp logic hoặc quên ở endpoint mới |
| **Service/domain operation** | Bảo vệ nghiệp vụ khi có nhiều caller hoặc job nền | Cần đảm bảo tất cả caller bắt buộc đi qua service |
| **Database / row-level security** | Chặn truy vấn ngoài tenant, row và scope dữ liệu | Không tự thay thế chính sách nghiệp vụ và kiểm tra action cấp cao |
| **Storage/download gateway** | Bảo vệ tải file, báo cáo và signed URL | Quyền tạo file không tự động là quyền tải file |
| **Message consumer / worker** | Bảo vệ thao tác bất đồng bộ theo actor, tenant và action gốc | Queue payload và service account có thể bị lạm dụng nếu tin vô điều kiện |

**Cách kết hợp thực tế:** gateway xác thực request sơ bộ, handler xác định action/resource, service áp policy nghiệp vụ, database đảm bảo giới hạn dữ liệu ở cấp ghi/đọc. Với hệ thống nhiều tenant, có thể sử dụng row-level security như lớp phòng thủ bổ sung.

### Kiểm tra quyền ở UI có phải PEP không?

Frontend có thể hỏi `can(user, "course:publish", course)` để ẩn hoặc vô hiệu hóa nút xuất bản, nhưng người dùng có thể gọi HTTP trực tiếp hoặc thay request qua công cụ khác. **UI không phải điểm chặn có thể tin cậy cho quyền truy cập phía server.** Nó giúp giao diện dễ dùng; PEP ở đường thực thi server mới ngăn được lệnh trái phép.

### Gateway có đủ để bảo vệ multi-tenant không?

Gateway có thể biết user là `tenant_admin` nhưng không biết `document-42` thuộc tenant nào hay owner là ai. Quyết định tại gateway không nên là giấy phép chung để mọi service đọc/sửa mọi tài nguyên. Cần kiểm tra ở nơi có dữ liệu cụ thể, hoặc cung cấp thông tin resource đáng tin cậy để PDP đánh giá đầy đủ.

## 5. Luồng thực thi request với PEP

Một luồng phân quyền phía server có thể theo các bước:

1. **Xác thực chủ thể:** xác minh session/token; nếu không có credential ở endpoint cho phép guest, biểu diễn subject ẩn danh rõ ràng. Credential hỏng được xử lý theo chính sách xác thực.
2. **Xác định action nghiệp vụ:** handler gắn `document:update`, `report:export`, `membership:assign_role`...; không tin `action` do client tự chọn để giảm mức quyền.
3. **Tải resource và context tin cậy:** xác định tenant, owner, status, membership, mục tiêu/role mới và các thuộc tính thực sự cần thiết.
4. **Gửi yêu cầu đánh giá:** PDP trả quyết định theo policy do PAP quản lý và thuộc tính từ PIP.
5. **Thực thi quyết định:** PEP dừng ngay khi không nhận `Permit` hợp lệ; không tạo tác dụng phụ.
6. **Áp nghĩa vụ và giới hạn:** ví dụ giới hạn trường dữ liệu, lọc tập bản ghi, yêu cầu phê duyệt/MFA hoặc sử dụng một endpoint phù hợp; nếu không thể thực hiện nghĩa vụ bắt buộc, phải từ chối.
7. **Thao tác được bảo vệ:** đọc dữ liệu đúng phạm vi, cập nhật với guard tại thời điểm ghi, hoặc tạo job đã được ràng buộc.
8. **Audit và phản hồi:** ghi nhận quyết định và kết quả thực thi phù hợp; bảo đảm phản hồi không làm lộ dữ liệu ngoài quyền.

Một yêu cầu có thể qua nhiều PEP: kiểm tra khi khởi tạo job, kiểm tra trong worker khi đọc dữ liệu và kiểm tra lúc người dùng tải file được tạo. **Mỗi điểm kiểm tra phục vụ một bước thực thi khác nhau**, không có nghĩa phải gửi mọi phép kiểm tra về một mạng lưới PDP từ xa.

## 6. Ví dụ: triển khai PEP tại API sửa tài liệu

Giả sử chính sách:

- `editor` được sửa **bản nháp do chính mình sở hữu** trong tenant của mình.
- `tenant_admin` được sửa tài liệu **bản nháp** thuộc tenant đó.
- Cả hai không được thay `tenantId`, `ownerId`, `status` bằng action `document:update`; xuất bản hoặc chuyển sở hữu cần action riêng.
- Yêu cầu từ tenant khác và thao tác không rõ quyền đều phải bị chặn.

### 6.1. Mô hình dữ liệu và hàm đánh giá (PDP)

```ts
type Role = "viewer" | "editor" | "tenant_admin";
type Action = "document:update" | "document:publish";

type Principal = {
  kind: "authenticated";
  userId: string;
  tenantId: string;               // Đã xác minh membership từ backend.
  roles: ReadonlySet<Role>;
};

type Document = {
  id: string;
  tenantId: string;
  ownerId: string;
  status: "draft" | "published";
  version: number;
};

type Decision = { effect: "Permit" } | { effect: "Deny" };

// PDP minh họa: đánh giá chính sách; không tự ghi dữ liệu.
function decide(
  subject: Principal,
  action: Action,
  resource: Document,
): Decision {
  if (subject.tenantId !== resource.tenantId) {
    return { effect: "Deny" };
  }

  if (action === "document:update") {
    if (resource.status !== "draft") {
      return { effect: "Deny" };
    }

    if (subject.roles.has("tenant_admin")) {
      return { effect: "Permit" };
    }

    if (
      subject.roles.has("editor") &&
      subject.userId === resource.ownerId
    ) {
      return { effect: "Permit" };
    }
  }

  // Action khác cần chính sách riêng.
  return { effect: "Deny" };
}
```

Hàm `decide` giải thích **vì sao** một yêu cầu được phép/từ chối. Nhưng nó **không tự bảo vệ** tài liệu nếu caller bỏ qua kết quả.

### 6.2. PEP tại handler

```ts
// Các interface và hàm repository/audit là giả định minh họa.
async function patchDocument(
  req: RequestContext,
  res: ResponseContext,
) {
  const subject: Principal = req.authenticatedPrincipal;
  const tenantId = req.trustedTenantContext.tenantId;

  // Lấy document theo ID và tenant đã xác minh.
  const document = await documents.findByIdAndTenant(
    req.params.documentId,
    tenantId,
  );
  if (!document) {
    return res.sendStatus(404);
  }

  // Action do route/server quyết định.
  const decision = decide(subject, "document:update", document);

  // PEP: không Permit => dừng trước mọi tác dụng phụ.
  if (decision.effect !== "Permit") {
    await audit({
      actorId: subject.userId,
      tenantId,
      resourceId: document.id,
      action: "document:update",
      decision: "Deny",
    });
    return res.sendStatus(403);
  }

  // Chỉ chấp nhận những trường được phép bởi action update.
  const patch = validateEditableDocumentFields(req.body);

  // Repository PHẢI kiểm tra lại các điều kiện được chú thích
  // trong một transaction/thao tác ghi có guard đáng tin cậy.
  const outcome = await documents.updateWithAuthorizationGuards({
    actorId: subject.userId,
    tenantId,
    documentId: document.id,
    expectedVersion: document.version,
    patch,
    requiredAction: "document:update",
  });

  if (outcome === "conflict") return res.sendStatus(409);
  if (outcome === "forbidden") return res.sendStatus(403);

  await audit({
    actorId: subject.userId,
    tenantId,
    resourceId: document.id,
    action: "document:update",
    decision: "Permit",
    execution: "Applied",
  });
  return res.sendStatus(204);
}
```

**Hợp đồng bắt buộc của `updateWithAuthorizationGuards`:** bên trong transaction, repository/service phải xác minh **role và membership hiện tại của actor**, tenant và owner của tài liệu, `status=draft`, version chưa thay đổi và whitelist trường được ghi; sau đó mới cập nhật. Chỉ đặt tên hàm là “authorization guards” hoặc truyền `requiredAction` vào hàm **không tạo ra bảo mật** nếu hiện thực không kiểm tra điều kiện này.

Trong hệ thống có PDP từ xa, hàm `decide` có thể được thay bằng `policyClient.evaluate(...)`. PEP cần bắt và xử lý lỗi kết nối hoặc quyết định không xác định theo chính sách từ chối an toàn, **không** mặc định tiếp tục ghi khi PDP timeout.

### 6.3. Vì sao cần guard lúc ghi?

Xét trình tự:

```text
t0: doc-42 ở trạng thái draft; editor có quyền -> PDP Permit
t1: người khác xuất bản doc-42 hoặc thu hồi role editor
t2: request ban đầu vẫn chạy UPDATE
```

Nếu không có kiểm tra lại, request ở `t2` có thể sửa tài liệu đã xuất bản hoặc sử dụng quyền đã bị thu hồi. Đây là khoảng hở **time-of-check/time-of-use (TOCTOU)**.

Một cách xử lý là transaction có kiểm tra lại thông tin membership và điều kiện tài nguyên ở thời điểm ghi, dùng optimistic locking/version hoặc khóa phù hợp. Ví dụ SQL chỉ thể hiện **một phần** guard tài nguyên:

```sql
UPDATE documents
SET title = :new_title,
    version = version + 1
WHERE id = :document_id
  AND tenant_id = :authorized_tenant_id
  AND status = 'draft'
  AND version = :expected_version;
```

Câu SQL cần kiểm tra số hàng được cập nhật và phải đi cùng **kiểm tra authorization của actor** trong một mô hình giao dịch/ủy quyền nhất quán; tự nó chưa kiểm tra role, owner hay membership. Hệ thống phải xác định chính sách thu hồi quyền: đánh giá lại khi commit, dùng token quyền có thời hạn/phạm vi chặt hoặc cơ chế tương đương. Không nên coi token role đã cũ là chứng cứ duy nhất khi thay đổi quyền là nhạy cảm.

## 7. PEP cho danh sách, tìm kiếm và báo cáo

Quyết định cho phép gọi `document:list` **không tự cho phép xem mọi document**. PEP phải đảm bảo **từng hàng và trường dữ liệu trả về** nằm trong phạm vi được cấp.

Ví dụ người dùng là `editor` tenant A, có thể xem tài liệu công khai của tenant A và tài liệu riêng do mình sở hữu:

```sql
SELECT id, title, status
FROM documents
WHERE tenant_id = :authorized_tenant_id
  AND (
    visibility = 'tenant_public'
    OR owner_id = :authenticated_user_id
  )
ORDER BY id
LIMIT :page_size;
```

Các tham số phải đến từ context đã xác minh và truyền bằng query parameters. Điều kiện SQL chỉ là **minh họa một chính sách**; trong sản phẩm thực tế có thể cần nhóm chia sẻ, trạng thái, ACL hoặc classification. Ngoài việc lọc hàng, cần trả đúng **cột**: email nội bộ, thông tin kiểm toán hoặc khóa bí mật không nên xuất hiện chỉ vì người dùng được đọc tiêu đề.

### PEP ở tầng truy vấn thay vì lọc ở client

Không nên tải toàn bộ bản ghi rồi gửi tới frontend để frontend quyết định ẩn cái nào. Dữ liệu đã vượt ranh giới tin cậy. Tùy lưu lượng, hệ thống có thể:

- Chuyển quyết định truy cập thành bộ lọc query/ORM có kiểm thử.
- Dùng database row-level security như lớp phòng thủ bổ sung.
- Kiểm tra theo object trước khi tải/stream dữ liệu.
- Phân tách endpoint báo cáo tổng hợp với endpoint xem/ xuất dữ liệu cá nhân.

Với tập nhiều nghìn đối tượng, cần kiểm chứng **toàn bộ kết quả, tổng số, phân trang và dữ liệu export** đều tuân theo phạm vi quyền. Một `count(*)` không giới hạn tenant vẫn có thể tiết lộ thông tin.

## 8. Khi quyết định chứa điều kiện, bộ lọc hoặc nghĩa vụ

Một PDP có thể trả kết quả phức tạp hơn boolean, ví dụ:

```json
{
  "effect": "Permit",
  "resourceScope": { "tenantId": "tenant-A" },
  "allowedFields": ["id", "title", "status"],
  "obligations": ["audit_sensitive_read"]
}
```

Ví dụ này mô tả **hợp đồng ứng dụng tự thiết kế**; mỗi policy engine có định dạng và cách biểu diễn nghĩa vụ khác nhau.

Nếu PEP nhận quyết định có giới hạn/ nghĩa vụ, nó cần:

1. Xác minh phản hồi PDP có cấu trúc hợp lệ và được gắn với đúng subject, action, resource, tenant và phiên bản ngữ cảnh.
2. Áp bộ lọc resource và whitelist field trước khi truy vấn hoặc phản hồi.
3. Thực hiện nghĩa vụ bắt buộc như audit, ghi lý do truy cập hoặc bước phê duyệt theo thiết kế.
4. Từ chối khi không hiểu, không hỗ trợ hoặc không thể thực hiện **nghĩa vụ bắt buộc**; tránh tự ý bỏ qua.

Ví dụ, PDP trả `Permit` nhưng yêu cầu `allowedFields=["id","title"]` mà handler vẫn trả toàn bộ object chứa `privateNotes` thì PEP **đã thực thi sai phạm vi**. Tương tự, việc “đã kiểm tra quyền export” không chứng minh file xuất ra không chứa dữ liệu của tenant khác.

### Tách kiểm tra trước và kiểm soát trong khi thực thi

Các quyền nhạy cảm có thể cần hai giai đoạn:

- **Pre-check:** quyết định liệu request có được bắt đầu hay không.
- **Enforcement tại điểm thực thi:** giữ ràng buộc khi đọc/ghi thực tế, và kiểm tra lại nếu dữ liệu hoặc quyền có thể thay đổi.

Đừng tự suy rằng `Permit` ở một thời điểm có giá trị vĩnh viễn cho mọi bước xử lý sau.

## 9. PEP khi có job nền, WebSocket, GraphQL và service nội bộ

| Đường thực thi | Rủi ro nếu thiếu PEP | Cách tổ chức phù hợp |
| --- | --- | --- |
| **GraphQL** | Resolver `documentById` hoặc mutation không kiểm tra object/tenant | Gắn action rõ cho resolver/service, kiểm tra resource thực tế |
| **WebSocket** | Chỉ xác thực lúc kết nối nhưng không kiểm tra action trong từng message nhạy cảm | Phân quyền theo loại message/subscription và scope đối tượng |
| **Job nền** | Worker dùng service account rộng quyền để thực hiện tác vụ người dùng không đủ quyền | Ghi actor gốc, action, tenant và scope được phê duyệt; kiểm tra trước/ lúc chạy theo chính sách |
| **RPC/service-to-service** | Endpoint nội bộ tin rằng mọi caller bên trong mạng đều là admin | Xác thực workload identity, cấp quyền riêng theo service, giới hạn acting-on-behalf-of |
| **Export/download** | Job tạo file đúng quyền nhưng URL tải cho phép người khác đọc | Kiểm tra `report:download` theo file, owner, tenant hoặc capability hợp lệ |
| **Batch API** | Một quyết định cho cả danh sách, bỏ qua phần tử thuộc tenant khác | Xác định chính sách từng mục/tập; xử lý nguyên tử hoặc báo lỗi từng mục có kiểm soát |
| **Scheduler/automation** | Tác vụ được lên lịch khi còn quyền nhưng chạy sau khi quyền bị thu hồi | Quy định hiệu lực ủy nhiệm, đánh giá lại hoặc token giới hạn với TTL rõ |

**Confused deputy** là rủi ro khi dịch vụ có quyền mạnh bị người dùng quyền yếu lợi dụng làm thay việc. Ví dụ `export-worker` có quyền đọc mọi tenant, nhưng request được phép khởi tạo export trong tenant A lại truyền payload `tenantId=B`. PEP phải kiểm soát **phạm vi dữ liệu và người ủy nhiệm**, không chỉ xem rằng job do một service account đáng tin chạy.

### Không tin payload job như một giấy cấp quyền

Một queue message như:

```json
{
  "actorId": "user-17",
  "tenantId": "tenant-B",
  "action": "report:export",
  "isAuthorized": true
}
```

không tự chứng minh quyền. Những trường trên có thể bị tạo hoặc sửa sai ở hệ thống gửi job. Worker cần biết nguồn message, sự toàn vẹn, ngữ cảnh/ủy nhiệm đã được xác minh và chính sách xử lý thu hồi quyền. Một boolean `isAuthorized` có thể hữu ích để ghi nhận quá trình, nhưng không thay thế ràng buộc thực thi cho tenant và tập dữ liệu.

## 10. Xử lý lỗi và phản hồi ở PEP

| Trường hợp | Phản hồi HTTP thường gặp | Yêu cầu bảo mật |
| --- | --- | --- |
| Thiếu hoặc sai credential ở endpoint cần đăng nhập | `401 Unauthorized` | Không coi token hỏng là principal hợp lệ |
| Chủ thể hợp lệ nhưng bị từ chối action | `403 Forbidden` | Không thực hiện thao tác trái quyền |
| Đối tượng không tồn tại hoặc cần che giấu sự tồn tại | `404 Not Found` | Tránh rò rỉ thông tin của tenant/owner khác |
| Phiên bản resource đã đổi hoặc trạng thái không còn phù hợp | `409 Conflict` trong thiết kế thích hợp | Không cập nhật khi guard thất bại; không dùng `409` để che lỗi thiếu quyền |
| PDP không khả dụng hoặc thiếu dữ liệu thiết yếu | `503` hay lỗi dịch vụ phù hợp | Từ chối thực thi, không fallback sang Allow |
| Yêu cầu vượt giới hạn tần suất | `429 Too Many Requests` | Rate limiting hỗ trợ chống lạm dụng; không thay thế authorization |

`401` thường liên quan tới authentication mặc dù tên mã là “Unauthorized”; `403` thường báo đã hiểu yêu cầu nhưng không cho phép thực hiện. `404` có thể phù hợp để che giấu sự tồn tại tài nguyên khác tenant. Quyết định dùng mã nào phải thống nhất và tránh trở thành kênh suy đoán thông tin.

**Phản hồi lỗi không phải là bằng chứng duy nhất của bảo mật.** Một API trả `403` nhưng đã gửi email, sửa dữ liệu hoặc enqueue job trước đó vẫn là lỗi enforcement.

## 11. Audit: kiểm tra cả quyết định và kết quả thực tế

PEP là vị trí thuận lợi để ghi nhận **đã yêu cầu gì và hệ thống thật sự làm gì**. Một bản ghi minh họa:

```json
{
  "timestamp": "2026-06-01T09:30:00Z",
  "actorId": "user-17",
  "tenantId": "tenant-A",
  "action": "document:update",
  "resourceType": "document",
  "resourceId": "doc-42",
  "authorizationDecision": "Permit",
  "executionOutcome": "Conflict",
  "reasonCode": "DOCUMENT_VERSION_CHANGED",
  "policyVersion": "v3",
  "traceId": "req-abc123"
}
```

Đây là dữ liệu minh họa. Nếu quyết định là `Permit` nhưng giao dịch thất bại do version thay đổi, **không được ghi như thể thao tác cập nhật đã thành công**. Nên phân biệt:

- **Authorization decision:** `Permit`, `Deny` hoặc trạng thái lỗi được chuyển thành từ chối.
- **Execution outcome:** đã áp dụng, bị hủy, xung đột, lỗi truy vấn hoặc từ chối lại tại điểm ghi.
- **Scope:** tenant, resource, actor và action được áp dụng; khi cần thì kèm policy version và lý do.

Không log mật khẩu, access token, secret hay toàn bộ payload nhạy cảm. Log cần kiểm soát quyền truy cập, thời gian lưu, tính toàn vẹn và cơ chế điều tra thích hợp. Với sự kiện đặc quyền, có thể cần audit bất biến hoặc cơ chế ghi tin cậy riêng.

### Audit failure ảnh hưởng PEP thế nào?

Nếu nghiệp vụ yêu cầu **bắt buộc ghi audit** trước khi thực hiện một admin action nhạy cảm, PEP không nên đơn giản bỏ qua lỗi audit rồi vẫn làm tiếp. Cách thiết kế tùy yêu cầu: ghi audit cùng transaction/outbox đáng tin cậy, hoặc từ chối khi không thể đảm bảo ghi nhận bắt buộc. Với các hành động ít nhạy cảm, cơ chế audit bất đồng bộ có thể chấp nhận; phải xác định mức độ đảm bảo và xử lý lỗi rõ ràng.

Audit hỗ trợ kiểm toán và điều tra, **không thay thế việc chặn truy cập**.

## 12. Các lỗ hổng phổ biến khi thực thi chính sách

### 12.1. Có PDP nhưng handler quên kiểm tra kết quả

```ts
const decision = decide(subject, "document:update", doc);
await documents.update(doc.id, req.body); // Lỗi: bỏ qua decision!
```

Khắc phục bằng cách đặt luồng thực thi sau kiểm tra `Permit` bắt buộc, có thể gom vào service/gate chuyên trách và bổ sung integration test.

### 12.2. Chỉ kiểm tra role, bỏ qua đối tượng

```ts
if (subject.roles.has("editor")) {
  return documents.findById(req.params.id);
}
```

Role `editor` không chứng minh được quyền đọc/sửa **document cụ thể**. Phải kiểm tra tenant, owner, trạng thái và policy trên đúng ID. Kiểu lỗi này có thể gây **Broken Object Level Authorization (BOLA/IDOR)**.

### 12.3. Middleware bảo vệ route nhưng không bảo vệ job hoặc GraphQL

REST controller kiểm tra policy nhưng worker/job dùng cùng repository và bỏ qua PEP. Nên bảo vệ nghiệp vụ trong service đáng tin cậy hoặc xây dựng PEP cho từng đường thực thi, tránh để một công cụ nội bộ trở thành đường vượt quyền.

### 12.4. Quyền đọc collection bị mở rộng thành đọc mọi phần tử

PEP cho phép `document:list` nhưng trả cả private documents, tổng số ngoài tenant hoặc export không lọc. Giải pháp là chuyển chính sách đối tượng thành ràng buộc truy vấn và serializer.

### 12.5. Chỉ kiểm tra trước khi ghi, bỏ qua thay đổi đồng thời

PDP cho phép sửa khi tài liệu còn `draft`, nhưng tài liệu được xuất bản trước khi ghi. Cần transaction, version, guard, hoặc cơ chế nhất quán để không vượt quy tắc khi trạng thái thay đổi.

### 12.6. PDP timeout thì fallback cho phép

Một số hệ thống viết `try { await authorize() } catch { return true }` để tránh lỗi trải nghiệm. Điều này biến việc ngắt kết nối policy engine thành cách vượt quyền. Cần xử lý **fail closed**, giám sát tỷ lệ lỗi và có phương án độ sẵn sàng phù hợp.

### 12.7. Dùng kết quả quyền đã cache sai ngữ cảnh

Quyết định `Permit` cho `u-17/document:update/doc-42` không được tái dùng để sửa `doc-43` hoặc tenant B. Cache phải tính đến thuộc tính ảnh hưởng quyền và cơ chế invalidation/TTL khi role, owner, trạng thái hoặc policy đổi.

### 12.8. Chỉ hạn chế UI

Ẩn nút xóa hoặc vô hiệu hóa form không chặn được request giả lập. Cần PEP ở server trước thao tác xóa và đảm bảo việc xóa thực sự không xảy ra khi `Deny`.

## 13. Kiểm thử PEP: chứng minh hành vi chặn thực tế

Kiểm thử đúng PEP cần **gửi yêu cầu thật qua đường thực thi** và quan sát phản hồi, trạng thái dữ liệu, file đầu ra, job và tác dụng phụ. Unit test của PDP là cần thiết nhưng chưa đủ: một hàm trả `Deny` đúng không chứng minh controller đã dùng nó.

### 13.1. Ma trận quyết định ví dụ

Theo chính sách `document:update` ở phần 6:

| Subject | Resource | Context | Kỳ vọng |
| --- | --- | --- | --- |
| `editor` tenant A | `draft` trong A do chính họ sở hữu | Phiên hợp lệ | `Permit` |
| `editor` tenant A | `draft` trong A do người khác sở hữu | Phiên hợp lệ | `Deny` |
| `editor` tenant A | `published` trong A do chính họ sở hữu | Phiên hợp lệ | `Deny` |
| `tenant_admin` A | `draft` trong A, owner bất kỳ | Phiên hợp lệ | `Permit` |
| `tenant_admin` A | `draft` thuộc tenant B | Phiên hợp lệ | `Deny` |
| `viewer` tenant A | `draft` trong A | Phiên hợp lệ | `Deny` |
| Anonymous | `draft` trong A | Chưa đăng nhập | `Deny` |
| Người dùng vừa bị thu hồi role | `draft` trong A | Token/cache còn quyền cũ | `Deny` theo chính sách thu hồi đã thiết kế |

### 13.2. Bài kiểm thử tích hợp cần có

1. **Đổi ID:** gọi API trên tài liệu không thuộc chủ thể hoặc khác tenant; kiểm tra không đọc/sửa được.
2. **Giả role hoặc tenant:** gửi `{"role":"tenant_admin","tenantId":"B"}` trong body/header; xác minh server không dùng làm bằng chứng quyền.
3. **Gọi trực tiếp endpoint:** bỏ qua UI, thử PATCH/DELETE, GraphQL mutation hoặc WebSocket message.
4. **Sai action:** user có `document:read` cố gọi `document:update` hoặc `document:publish`; xác minh từ chối đúng chức năng.
5. **Trạng thái thay đổi:** đổi document từ `draft` sang `published` hoặc thu hồi role ngay trước lúc ghi; xác minh guard chặn.
6. **PDP không khả dụng:** giả lập timeout, decision không hợp lệ hoặc policy thiếu; xác minh không có cập nhật.
7. **Dữ liệu danh sách:** lọc từng bản ghi, cột, tổng số và export; tenant B không xuất hiện ở mọi đường.
8. **Tác dụng phụ:** không có event “Updated”, email, job hoặc thay đổi database khi quyết định từ chối.

Ví dụ đặc tả:

```text
Given: An là editor tenant A, doc-42 là bản nháp của Bình trong A
When:  An PATCH /api/documents/doc-42
Then:  API từ chối (ví dụ 403)
And:   doc-42 giữ nguyên title/status/version trong database
And:   không phát event DocumentUpdated

Given: An là tenant_admin của A; doc-99 là bản nháp thuộc tenant B
When:  An PATCH /api/documents/doc-99
Then:  API từ chối hoặc che giấu đối tượng (ví dụ 404)
And:   dữ liệu tenant B không thay đổi

Given: An đang được phép sửa doc-42 ở trạng thái draft
When:  doc-42 chuyển sang published trước transaction ghi
Then:  UPDATE không được áp dụng
And:   trả phản hồi xung đột/từ chối phù hợp

Given: PDP không thể đánh giá quyết định
When:  Client gọi hành động quản trị
Then:  không xảy ra thay đổi và request thất bại an toàn
```

Trong review, nên xác nhận mọi endpoint nhạy cảm đều có test thực thi tối thiểu và ít nhất một test từ chối **không làm thay đổi dữ liệu**. Với nhiều tenant, nên có test thay ID qua tenant khác ngay cả khi role cao.

## 14. Bài tập thực hành

Một hệ thống đào tạo nhiều tenant có các endpoint:

- `GET /courses/{id}`: đọc khóa học, gồm cả khóa học riêng tư.
- `POST /courses/{id}/publish`: xuất bản khóa học.
- `POST /reports/enrollment/export`: tạo job xuất báo cáo ghi danh.
- `GET /reports/exports/{id}/download`: tải kết quả xuất.

Chính sách: `viewer` chỉ xem khóa học công khai hoặc được chia sẻ; `editor` được sửa bản nháp do mình sở hữu; `publisher` được xuất bản khóa học đã phê duyệt trong tenant; `analyst` được xuất báo cáo trong tenant nhưng chỉ tải file thuộc phạm vi cho phép.

Hãy thực hiện:

1. Ghi **subject, action, resource, context** cần có ở mỗi endpoint. Với export, dùng resource logic/dataset ở bước tạo job và resource file đã có ID ở bước download.
2. Chọn PEP tại handler/service, worker và download gateway; chỉ rõ **dữ liệu tin cậy** mà PIP phải cung cấp.
3. Mô tả cách PDP trả quyết định, và PEP xử lý `Deny`, `NotApplicable`, timeout và `Permit` có giới hạn.
4. Viết ít nhất sáu integration test: đọc resource tenant khác, xuất bản khi chưa phê duyệt, export sai tenant, download file của người khác, PDP timeout và thu hồi quyền trong khi job đang chạy.
5. Với mỗi test từ chối, xác nhận **không có bản ghi, file, job hoặc sự kiện trái phép** được tạo hoặc thay đổi; kiểm tra audit theo thiết kế.

**Tự đánh giá:** Một analyst A được phép xuất báo cáo tenant A, PDP trả `Permit`, nhưng worker truy vấn cả tenant B. Lỗi ở đâu? PEP và tầng truy vấn **chưa giữ ràng buộc phạm vi dữ liệu**, vì thế kết quả vẫn vi phạm access control dù quyết định cấp quyền ban đầu là đúng.

## Ghi nhớ

**Policy Enforcement Point (PEP) là nơi biến quyết định phân quyền thành hành vi bảo vệ có thể kiểm chứng.** PEP phải kiểm tra mọi đường thực thi, sử dụng subject–action–resource–context đáng tin cậy, **chỉ cho phép khi có Permit hợp lệ**, giữ ranh giới đối tượng/tenant ở cả truy vấn và thao tác ghi, xử lý lỗi theo hướng an toàn, kiểm soát tác vụ bất đồng bộ và ghi nhận kết quả thực tế. PDP đưa ra quyết định, PAP quản lý chính sách, PIP cung cấp thuộc tính; PEP bảo đảm các thành phần đó **thực sự ngăn được truy cập trái quyền tại server**.
