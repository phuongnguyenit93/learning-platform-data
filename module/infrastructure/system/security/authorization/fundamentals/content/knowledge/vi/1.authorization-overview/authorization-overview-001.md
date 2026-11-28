# Authorization là gì (bổ sung 2)

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích **authorization (phân quyền/cấp quyền truy cập)** và phân biệt quyết định cấp quyền với **authentication (xác thực)**.
- Phân tích một yêu cầu theo bốn thành phần **chủ thể – hành động – tài nguyên – ngữ cảnh**; nhận diện ranh giới **tenant** và quyền ở **cấp đối tượng**.
- Chọn và kết hợp **RBAC**, **ABAC** và **ACL/quyền theo quan hệ** phù hợp với tình huống.
- Thiết kế nơi thực thi chính sách ở phía server, quy tắc mặc định từ chối, cơ chế quản lý chính sách và nhật ký kiểm toán.
- Viết các ca kiểm thử phát hiện truy cập ngang quyền, vượt quyền và rò rỉ dữ liệu giữa các tenant.

## 1. Authorization trả lời câu hỏi nào?

**Authorization** là quá trình quyết định một chủ thể có được thực hiện **một hành động cụ thể** trên **một tài nguyên cụ thể**, trong **một ngữ cảnh cụ thể** hay không. Quyết định thường là `PERMIT` (cho phép) hoặc `DENY` (từ chối). Một hệ thống thực tế còn có thể yêu cầu thêm điều kiện như ghi log, che bớt trường dữ liệu hoặc xác minh bổ sung; các yêu cầu đó phải được bộ phận thực thi áp dụng đầy đủ.

Ví dụ: hai nhân viên đều đăng nhập hợp lệ vào hệ thống tài liệu của công ty. Người thứ nhất được xem tài liệu dự án A, người thứ hai chỉ được xem tài liệu dự án B. Việc **đăng nhập thành công** không nói lên người dùng nào được **đọc, sửa, xóa hoặc chia sẻ** từng tài liệu.

| Câu hỏi | Authentication (xác thực) | Authorization (phân quyền) |
| --- | --- | --- |
| Cần biết điều gì? | Ai đang gửi yêu cầu? | Chủ thể đó được làm gì với tài nguyên này? |
| Đầu vào điển hình | Mật khẩu, MFA, phiên đăng nhập, token đã được kiểm chứng | Danh tính đã xác thực, vai trò, thuộc tính, quan hệ sở hữu, chính sách, ngữ cảnh |
| Kết quả | Danh tính/phiên được chấp nhận hoặc từ chối | Cho phép hoặc từ chối thao tác cụ thể |
| Ví dụ thất bại | Token hết hạn hoặc chữ ký không hợp lệ | Token hợp lệ nhưng người dùng không có quyền sửa hóa đơn |

Trong HTTP API, **`401 Unauthorized`** thường được dùng khi chưa có thông tin xác thực hợp lệ (tên trạng thái dễ gây nhầm lẫn); **`403 Forbidden`** dùng khi đã nhận diện được chủ thể nhưng thao tác bị từ chối. **`404 Not Found`** có thể được dùng để tránh tiết lộ sự tồn tại của tài nguyên không được phép xem, nếu chính sách sản phẩm áp dụng nhất quán. Không nên xem một mã trạng thái đơn lẻ là cơ chế bảo vệ dữ liệu.

Luồng cơ bản:

```mermaid
flowchart LR
    A[Client gửi yêu cầu] --> B[Server xác thực danh tính]
    B -->|Không hợp lệ| C[401]
    B -->|Hợp lệ| D[Đọc dữ liệu tin cậy và chính sách]
    D --> E{Có quyền với tài nguyên này?}
    E -->|Không| F[403 hoặc 404 theo chính sách]
    E -->|Có| G[Thực hiện hành động và ghi nhận kết quả]
```

**Điểm quan trọng:** Token/JWT hợp lệ chứng minh một số thông tin đã được hệ thống tin cậy xác nhận, nhưng **không mặc nhiên cấp quyền** đối với mọi tài nguyên. Quyền có thể đã bị thu hồi, người dùng đã rời nhóm, đối tượng đã đổi chủ sở hữu hoặc tài liệu đã bị khóa kể từ khi token được phát hành.

## 2. Mô hình quyết định: chủ thể, hành động, tài nguyên, ngữ cảnh

Biểu diễn câu hỏi cấp quyền bằng một bộ bốn thành phần:

\[
\operatorname{Authorize}(subject, action, resource, context) \rightarrow \{PERMIT, DENY\}
\]

| Thành phần | Nội dung cần xác định | Ví dụ |
| --- | --- | --- |
| **Subject – chủ thể** | Người dùng, dịch vụ, tài khoản máy; ID, tư cách thành viên tenant, vai trò | `user-17`, là `editor` của tenant `acme` |
| **Action – hành động** | Thao tác nghiệp vụ cụ thể; nên có tên rõ ràng | `invoice:read`, `invoice:approve`, `document:delete` |
| **Resource – tài nguyên** | **Đối tượng cụ thể** cùng thuộc tính mà server đã xác minh | Hóa đơn `inv-42`, `tenantId=acme`, `ownerId=user-21` |
| **Context – ngữ cảnh** | Tenant đang hoạt động, thời điểm, trạng thái quy trình, rủi ro, kênh truy cập... | Tenant `acme`, yêu cầu đang chờ phê duyệt |

Ví dụ, quyết định `user-17` có được `invoice:approve` đối với `inv-42` hay không có thể phụ thuộc đồng thời vào việc người dùng thuộc tenant sở hữu hóa đơn, vai trò đủ cao, số tiền nằm trong hạn mức và hóa đơn chưa được chính người đó lập. Quyền đối với **loại** `invoice` không thay thế được kiểm tra đối với **bản ghi** `inv-42`.

Các quy tắc phải sử dụng dữ liệu đã được kiểm chứng từ server, kho danh tính và cơ sở dữ liệu. Các trường do client gửi như `role`, `ownerId`, `isAdmin` hoặc `tenantId` chỉ là **đầu vào chưa tin cậy** cho đến khi hệ thống đối chiếu được chúng với nguồn có thẩm quyền.

### Những bất biến bảo mật cần giữ

1. **Mặc định từ chối (deny by default):** Nếu không có quy tắc cho phép rõ ràng, hoặc thiếu dữ liệu cần thiết để đánh giá an toàn, trả `DENY`.
2. **Đặc quyền tối thiểu (least privilege):** Mỗi chủ thể chỉ có quyền cần cho công việc và đúng thời hạn cần thiết.
3. **Kiểm tra ở mọi đường truy cập (complete mediation):** Mỗi thao tác đọc/ghi nhạy cảm đều đi qua kiểm tra quyền, kể cả API nội bộ, job nền, export và truy vấn tìm kiếm.
4. **Tách biệt nhiệm vụ:** Với quy trình nhạy cảm, có thể buộc người lập và người duyệt là hai chủ thể khác nhau.
5. **Không tin client:** Ẩn nút chức năng trên giao diện giúp trải nghiệm tốt hơn nhưng không thay thế kiểm tra ở server.

## 3. RBAC, ABAC và quyền đối tượng khác nhau như thế nào?

### RBAC: Role-Based Access Control

**RBAC** gán các quyền cho vai trò, rồi gán vai trò cho chủ thể. Chẳng hạn:

| Vai trò trong tenant | `document:read` | `document:update` | `document:delete` |
| --- | --- | --- | --- |
| `viewer` | Theo phạm vi đọc được cấp | Không | Không |
| `editor` | Theo phạm vi đọc được cấp | Tài liệu được phép biên tập | Không |
| `admin` | Theo chính sách quản trị tenant | Theo chính sách quản trị tenant | Theo chính sách quản trị tenant |

RBAC thuận tiện khi quyền gắn với trách nhiệm ổn định. Nhưng **vai trò không tự quyết định tài liệu nào thuộc quyền của người dùng**. Hai `editor` có thể chỉ được sửa tài liệu do mình sở hữu; người `admin` của tenant A không đương nhiên có quyền tại tenant B. Vì thế, vai trò thường phải có **phạm vi** như `(userId, tenantId, role)` thay vì một cờ `isAdmin` toàn hệ thống.

### ABAC: Attribute-Based Access Control

**ABAC** đánh giá các **thuộc tính** của chủ thể, tài nguyên, hành động và ngữ cảnh. Ví dụ chính sách:

> Chỉ cho phép duyệt hóa đơn khi chủ thể có vai trò `approver` trong tenant sở hữu hóa đơn, hóa đơn ở trạng thái `pending`, số tiền không vượt hạn mức duyệt và người duyệt khác người lập.

ABAC diễn tả tốt các quy tắc thay đổi theo nghiệp vụ. Đổi lại, cần quản lý nguồn thuộc tính, tính đúng hạn của dữ liệu, thứ tự ưu tiên quy tắc và khả năng giải thích lý do từ chối. Trường `approvalLimit` nên được lấy từ hồ sơ quyền do server kiểm soát, không phải từ nội dung request.

### ACL và quan hệ ở cấp đối tượng

**ACL (Access Control List)** liệt kê ai hoặc nhóm nào có quyền với **một đối tượng**. Ví dụ `document-9` cho phép `user-17` đọc dù tài liệu đang ở chế độ riêng tư. Mô hình quyền dựa trên quan hệ (**ReBAC**) có thể diễn đạt quy tắc như “người tạo”, “thành viên nhóm của tài liệu”, “người quản lý dự án chứa tài liệu”.

Trong phần lớn hệ thống nghiệp vụ, các cách tiếp cận **được kết hợp**:

- **RBAC:** Chủ thể có chức năng cần thiết để thực hiện hành động không?
- **ABAC:** Trạng thái, hạn mức và ngữ cảnh hiện tại có cho phép không?
- **ACL/quan hệ:** Chủ thể có quyền đối với **đối tượng đang được yêu cầu** không?
- **Tenant boundary:** Chủ thể và đối tượng có thuộc đúng không gian dữ liệu mà thao tác này cho phép không?

Ví dụ, quyền `document:update` có thể yêu cầu: `role == editor` **và** `document.ownerId == subject.id` **và** `document.tenantId == activeTenantId` **và** `document.status != locked`. Chỉ cần một điều kiện không đạt là từ chối.

## 4. Tenant isolation và quyền ở cấp bản ghi

Trong hệ thống đa khách hàng (**multi-tenant**), tenant có thể là tổ chức, công ty hoặc không gian làm việc. Một người dùng có thể tham gia nhiều tenant với **vai trò khác nhau**. Quyền `admin` trong tenant A phải được xét riêng với tư cách `viewer` trong tenant B.

Giả sử hệ thống lưu:

```text
tenant A: document A-101 (owner = user-1)
tenant B: document B-202 (owner = user-2)
user-1: admin tenant A, viewer tenant B
```

Nếu `user-1` gửi `GET /tenants/B/documents/B-202`, server phải dùng quyền của họ **tại B** và chính sách đọc của `B-202`, không được dùng vai trò `admin` tại A. Nếu họ đổi `B-202` thành `A-101` trong URL dưới tenant B, truy vấn cần từ chối vì bản ghi không thuộc B. Việc biết hoặc đoán đúng ID không tạo ra quyền truy cập.

Một cách kiểm soát có thể áp dụng ở hai tầng:

1. **Giới hạn truy vấn theo tenant**: `WHERE id = :documentId AND tenant_id = :activeTenantId`; kiểm tra tư cách thành viên hợp lệ tại tenant đã chọn.
2. **Kiểm tra quyền đối tượng**: Dựa trên owner, ACL, trạng thái và các quy tắc phù hợp sau khi nạp bản ghi.

Hai tầng này bổ sung cho nhau. Ở cơ sở dữ liệu hỗ trợ **row-level security (RLS)**, có thể thêm ràng buộc ở tầng DB; nhưng phải cấu hình và truyền ngữ cảnh tenant chính xác, đồng thời vẫn cần các kiểm tra nghiệp vụ tại dịch vụ. Nếu có chức năng chia sẻ liên tenant, đó phải là một chính sách **riêng, rõ ràng và được kiểm thử**, không phải ngoại lệ ngầm của truy vấn chung.

Lỗi phổ biến là **IDOR/BOLA (Insecure Direct Object Reference/Broken Object Level Authorization)**: API kiểm tra người dùng đã đăng nhập nhưng trả tài nguyên theo ID do người dùng chọn mà không kiểm tra liệu họ có quyền trên bản ghi đó. `GET /documents/123` thành `GET /documents/124` có thể làm lộ tài liệu của người khác nếu thiếu kiểm tra cấp đối tượng.

## 5. Ví dụ triển khai: một hàm quyết định quyền ở server

Ví dụ TypeScript dưới đây trình bày **chính sách minh họa** cho tài liệu nội bộ. Trong ví dụ này, `admin` quản trị **trong tenant của mình** và có thể đọc tài liệu riêng tư của tenant; `editor` chỉ sửa tài liệu mình sở hữu; người đọc thông thường chỉ xem tài liệu mở cho tenant hoặc được chia sẻ đích danh. Tài liệu bị khóa không thể sửa/xóa. Đây là lựa chọn nghiệp vụ của ví dụ, không phải quy tắc mặc định cho mọi hệ thống.

```ts
type Role = "viewer" | "editor" | "admin";
type Action = "document:read" | "document:update" | "document:delete";

type Principal = {
  id: string;
  // Lấy từ dữ liệu thành viên đáng tin cậy phía server.
  rolesByTenant: Record<string, Role | undefined>;
};

type Document = {
  id: string;
  tenantId: string;
  ownerId: string;
  visibility: "private" | "tenant";
  sharedWith: string[];
  status: "active" | "locked";
};

type Context = { activeTenantId: string };
type Decision = { allowed: boolean; reason: string };

const allow = (reason: string): Decision => ({ allowed: true, reason });
const deny = (reason: string): Decision => ({ allowed: false, reason });

function authorize(
  subject: Principal | undefined,
  action: Action,
  document: Document,
  context: Context
): Decision {
  if (!subject) return deny("UNAUTHENTICATED");
  if (document.tenantId !== context.activeTenantId) {
    return deny("TENANT_MISMATCH");
  }

  const role = subject.rolesByTenant[context.activeTenantId];
  if (!role) return deny("NOT_A_TENANT_MEMBER");

  if (action === "document:read") {
    const canRead =
      role === "admin" ||
      document.ownerId === subject.id ||
      document.visibility === "tenant" ||
      document.sharedWith.includes(subject.id);
    return canRead ? allow("READ_ALLOWED") : deny("READ_DENIED");
  }

  if (document.status === "locked") return deny("DOCUMENT_LOCKED");

  if (action === "document:update") {
    const canUpdate =
      role === "admin" ||
      (role === "editor" && document.ownerId === subject.id);
    return canUpdate ? allow("UPDATE_ALLOWED") : deny("UPDATE_DENIED");
  }

  if (action === "document:delete") {
    return role === "admin" ? allow("DELETE_ALLOWED") : deny("DELETE_DENIED");
  }

  return deny("UNKNOWN_ACTION"); // Phòng vệ khi đầu vào runtime vượt kiểu TS.
}
```

Hàm trên minh họa một **Policy Decision Point (PDP)**. Để quyết định có hiệu lực, API phải xác thực chủ thể, kiểm chứng tenant, nạp đúng tài liệu và gọi hàm **trước khi trả dữ liệu hoặc ghi thay đổi**. Ví dụ luồng xử lý (pseudocode):

```ts
async function updateDocument(request) {
  const subjectId = verifySession(request); // Không lấy userId từ body.
  if (!subjectId) return http(401);

  const subject = await loadPrincipalAndTenantRoles(subjectId);
  const tenantId = request.params.tenantId; // Được chọn bởi client, phải kiểm tra.
  const doc = await db.documents.findFirst({
    where: { id: request.params.documentId, tenantId },
  });
  if (!doc) return http(404);

  const decision = authorize(subject, "document:update", doc, {
    activeTenantId: tenantId,
  });
  recordAuthorizationDecision({ subjectId, action: "document:update", doc, decision });
  if (!decision.allowed) return http(403);

  const safeChanges = validateEditableFields(request.body);
  // Trong giao dịch/thao tác ghi có điều kiện, kiểm tra lại trạng thái,
  // version và các tiền đề cần giữ tới thời điểm cập nhật.
  return updateWithConcurrencyAndPolicyGuards(doc, safeChanges, subject);
}
```

Đây là **pseudocode định hướng thiết kế**, không phải endpoint chạy độc lập: các hàm `verifySession`, `loadPrincipalAndTenantRoles`, `validateEditableFields` và `updateWithConcurrencyAndPolicyGuards` phải được triển khai trong ứng dụng thực. Danh sách trường cho phép chỉnh sửa không được bao gồm `ownerId`, `tenantId`, vai trò hoặc các thuộc tính bảo mật chỉ vì client gửi chúng trong JSON (**mass assignment**).

Một lần kiểm tra quyền trước khi ghi chưa đủ nếu có thay đổi đồng thời: ví dụ quản trị viên thu hồi quyền, tài liệu bị khóa hoặc chuyển trạng thái giữa lúc đọc và cập nhật. Với thao tác nhạy cảm, dùng giao dịch, khóa/phiên bản bản ghi hoặc điều kiện cập nhật ở DB để bảo vệ những tiền đề phải còn đúng khi ghi (**TOCTOU – time of check to time of use**). Các yêu cầu thu hồi quyền tức thời cần thiết kế cách đọc lại hoặc thực thi quyền tại thời điểm commit.

## 6. Kiến trúc thực thi và quản lý chính sách

Một hệ thống lớn nên tách rõ trách nhiệm:

| Thành phần | Vai trò | Ví dụ |
| --- | --- | --- |
| **PEP – Policy Enforcement Point** | Chặn hành động, gọi quyết định quyền và bắt buộc thực thi kết quả | Middleware/controller, service method, lớp truy cập dữ liệu |
| **PDP – Policy Decision Point** | Đánh giá chính sách và trả quyết định | Hàm `authorize` hoặc dịch vụ policy chuyên trách |
| **PIP – Policy Information Point** | Cung cấp thuộc tính tin cậy cho quyết định | Kho vai trò tenant, trạng thái tài liệu, owner/ACL |
| **PAP – Policy Administration Point** | Nơi định nghĩa, xem xét, phát hành và quản lý phiên bản chính sách | Cấu hình policy có review, kiểm thử và lịch sử thay đổi |

```mermaid
sequenceDiagram
    participant C as Client
    participant PEP as API / PEP
    participant PIP as DB / PIP
    participant PDP as Policy / PDP
    C->>PEP: Yêu cầu action trên resource
    PEP->>PEP: Xác thực chủ thể
    PEP->>PIP: Nạp vai trò, tenant, resource, trạng thái
    PIP-->>PEP: Thuộc tính đã xác minh
    PEP->>PDP: subject, action, resource, context
    PDP-->>PEP: PERMIT / DENY + lý do nội bộ
    alt PERMIT
        PEP->>PIP: Thao tác có ràng buộc an toàn
        PEP-->>C: Kết quả được phép
    else DENY
        PEP-->>C: 403 / 404 theo chính sách
    end
```

Lưu ý thực thi:

- **Đặt kiểm tra tại điểm không thể bỏ qua:** API gateway có thể chặn những quyền thô, nhưng dịch vụ biết đối tượng và quy tắc nghiệp vụ vẫn phải kiểm tra quyền chi tiết. Áp dụng tương tự cho GraphQL resolver, export hàng loạt, worker nền, tác vụ theo lịch và API gọi giữa dịch vụ.
- **Đồng nhất tên quyền:** Dùng tên hành động có nghĩa nghiệp vụ như `invoice:approve` thay vì dựa hoàn toàn vào HTTP verb. `GET /report/export` vẫn có thể là thao tác nhạy cảm.
- **Trả dữ liệu tối thiểu:** Phân quyền đọc tài nguyên không đồng nghĩa được đọc tất cả trường; có thể phải lọc trường hoặc phạm vi danh sách ngay trong truy vấn. Phân quyền danh sách và phân quyền xem chi tiết cần nhất quán.
- **Chính sách có chủ sở hữu và phiên bản:** Mọi sửa đổi vai trò, permission mapping hay quy tắc ABAC nên được review, kiểm thử hồi quy và có phương án rollback. Xử lý xung đột nhất quán; nếu quy tắc từ chối được ưu tiên, phải mô tả rõ.
- **Dữ liệu và cache phải tươi:** Khi rời tenant, bị thu hồi quyền, đổi ACL hay đổi trạng thái, chính sách cache cần có TTL/invalidation phù hợp với yêu cầu bảo mật. JWT chứa vai trò lâu dài có thể giữ thông tin cũ.
- **Thất bại an toàn:** PDP/PIP lỗi hoặc thiếu dữ liệu không nên tự động trở thành `PERMIT`. Bảo đảm có giới hạn thời gian chờ và xử lý trường hợp dịch vụ policy không sẵn sàng.

### Nhật ký kiểm toán quyết định cấp quyền

Log có ích khi điều tra hành vi bất thường, hỗ trợ tuân thủ và phân tích lỗi chính sách. Một bản ghi kiểm toán có thể gồm: thời điểm, `requestId`, `subjectId`, `tenantId`, action, resource type/ID, kết quả `PERMIT`/`DENY`, mã lý do, policy version và nguồn gọi. Với tác vụ ghi, cần liên kết quyết định quyền với **kết quả thực thi** để tránh hiểu nhầm rằng `PERMIT` nghĩa là giao dịch đã thành công.

Tránh ghi raw access token, mật khẩu, nội dung nhạy cảm hoặc toàn bộ request body vào log. Chỉ người có quyền mới được đọc log; có chính sách lưu giữ, truy vết và chống sửa đổi phù hợp. Không trả lý do nội bộ quá chi tiết như “tài liệu của tenant B” cho client nếu nó có thể làm lộ thông tin; mã lý do chi tiết phục vụ log nội bộ.

## 7. Những lỗi phân quyền thường bị khai thác

| Tình huống | Sai ở đâu? | Cách phòng ngừa |
| --- | --- | --- |
| **IDOR/BOLA**: đổi ID trong URL để đọc bản ghi khác | Chỉ xác thực đăng nhập, thiếu kiểm tra từng đối tượng | Tenant scoping + kiểm tra owner/ACL/attribute cho mỗi bản ghi |
| **Broken Function Level Authorization**: `viewer` gọi API chỉ dành cho admin | UI ẩn nút nhưng endpoint không kiểm tra action | PEP ở server, policy theo action và vai trò có phạm vi |
| **Cross-tenant access**: admin A xem dữ liệu B | Vai trò hoặc truy vấn không gắn tenant | Kiểm tra membership và tenant ID của tài nguyên; cô lập truy vấn |
| **Mass assignment**: client gửi `ownerId`/`role` mới | Tin các trường bảo mật trong body | Allowlist trường cập nhật; thao tác chuyển quyền riêng |
| **Stale permission**: người dùng đã bị thu hồi quyền vẫn thao tác | Tin claim/cache quá cũ | Chính sách làm mới quyền và thời gian hiệu lực phù hợp |
| **TOCTOU**: được quyền khi đọc, mất quyền trước khi ghi | Không bảo vệ điều kiện khi commit | Giao dịch/điều kiện update, kiểm tra lại khi cần |
| **Confused deputy**: một service có quyền rộng làm hộ sai người | Không mang đúng subject/tenant/action của yêu cầu nguồn | Ràng buộc phạm vi ủy quyền, truyền ngữ cảnh đáng tin cậy, kiểm soát service-to-service |

Hệ thống cũng phải kiểm soát **mặc định trong cấu hình mới**: thêm endpoint, action hoặc vai trò mới mà chưa cập nhật chính sách phải dẫn đến từ chối, thay vì mở quyền cho tất cả người đã đăng nhập.

## 8. Kiểm thử phân quyền có hệ thống

Kiểm thử phải kiểm chứng **cả trường hợp được phép và bị từ chối**. Với chính sách tài liệu ở mục 5, có thể bắt đầu bằng bảng sau:

| Chủ thể và ngữ cảnh | Tài nguyên | Hành động | Kỳ vọng |
| --- | --- | --- | --- |
| `viewer` tenant A | Tài liệu `visibility=tenant` của A | `read` | `PERMIT` |
| `viewer` tenant A | Tài liệu `private` của người khác, không chia sẻ | `read` | `DENY` |
| `viewer` tenant A được chia sẻ đích danh | Tài liệu `private` trong A | `read` | `PERMIT` |
| `editor` tenant A, là chủ sở hữu | Tài liệu `active` của A | `update` | `PERMIT` |
| `editor` tenant A, không phải chủ sở hữu | Tài liệu `active` của người khác trong A | `update` | `DENY` |
| `admin` tenant A | Tài liệu `active` của A | `delete` | `PERMIT` |
| `admin` tenant A | Tài liệu tenant B | `read`/`delete` | `DENY` |
| `admin` tenant A | Tài liệu `locked` của A | `update`/`delete` | `DENY` |
| Người dùng đã đăng nhập, chưa là thành viên A | Tài liệu trong A | `read` | `DENY` |
| Không có phiên xác thực | Tài liệu trong A | `read` | `DENY` (`401` ở API) |

Sau bảng cơ bản, cần thử thêm các chiều sau:

1. **Truy cập ngang quyền:** Tạo hai người dùng cùng vai trò; lần lượt đổi `documentId`, `ownerId`, ID trong payload, ID qua query parameter và ID lồng trong GraphQL để bảo đảm không đọc/sửa được đối tượng của nhau.
2. **Vượt quyền theo chức năng:** Dùng `viewer` gọi thẳng endpoint update/delete, export, approve, admin; đổi HTTP method và gọi trực tiếp service API nếu có.
3. **Đổi tenant:** Một người thuộc A và B với vai trò khác nhau; thử tenant không tham gia, ID bản ghi không khớp tenant trong URL và truy vấn danh sách có bộ lọc client tự cấp.
4. **Thu hồi và đồng thời:** Đổi vai trò, thu hồi ACL, khóa tài liệu giữa hai request hoặc trong lúc cập nhật; xác minh thời điểm thu hồi có hiệu lực theo thiết kế.
5. **Mặc định từ chối:** Action không nhận diện, thiếu membership, PIP lỗi, resource không tồn tại và policy không khớp đều không tạo ra `PERMIT`.
6. **Kiểm thử theo thuộc tính (property-based):** Với mọi đối tượng thuộc tenant B, chủ thể chỉ có quyền tại tenant A luôn phải bị từ chối, bất kể ID hay vai trò trong A. Đây là bất biến có giá trị hơn chỉ thử vài ID cố định.

Kết hợp unit test cho hàm quyết định, integration test tại API/DB và end-to-end test các luồng nghiệp vụ. Kiểm thử chỉ tại UI không phát hiện được endpoint bỏ sót kiểm tra. Khi chính sách đổi, cập nhật bảng quyền kỳ vọng cùng review nghiệp vụ để tránh biến kiểm thử thành sự hợp thức hóa một quyền cấp sai.

## 9. Bài tập vận dụng

Một nền tảng quản lý hồ sơ có hai tenant `North` và `South`:

- Lan là `admin` của `North`, `viewer` của `South`.
- Minh là `editor` của `South`, sở hữu `doc-S1`; `doc-S1` đang `locked`.
- `doc-S2` thuộc `South`, đang `active`, `private`, chủ sở hữu là Huy và không được chia sẻ cho Lan.

Hãy dự đoán quyết định cho bốn yêu cầu, theo chính sách ở mục 5: (a) Lan đọc `doc-S2` trong ngữ cảnh `South`; (b) Lan xóa `doc-S2` trong ngữ cảnh `South`; (c) Minh cập nhật `doc-S1`; (d) Lan gọi API tenant `North` nhưng đưa ID của `doc-S2`.

**Đáp án tham khảo:**

- (a) `DENY`: tại `South`, Lan chỉ là `viewer`; tài liệu riêng tư của người khác và chưa chia sẻ.
- (b) `DENY`: quyền `viewer` tại `South` không được xóa; `admin` tại `North` không áp dụng.
- (c) `DENY`: tài liệu bị khóa dù Minh là `editor` và chủ sở hữu.
- (d) `DENY`: `doc-S2.tenantId` khác `North`; nếu truy vấn được giới hạn theo tenant, API có thể trả `404` ngay ở bước nạp đối tượng.

## 10. Ghi nhớ khi thiết kế hệ thống

Authorization là **quyết định có điều kiện cho từng hành động trên từng tài nguyên**, được thực thi ở phía server. Xác thực danh tính là điều kiện đầu vào, không phải bằng chứng rằng mọi quyền đều hợp lệ. Một cơ chế bền vững kết hợp vai trò có phạm vi, thuộc tính nghiệp vụ, quan hệ cấp đối tượng và ranh giới tenant; mặc định từ chối; duy trì chính sách có kiểm soát; ghi nhận quyết định; và kiểm thử cả các trường hợp truy cập bị cấm. Khi đánh giá một endpoint, luôn hỏi: **ai**, **làm gì**, **với bản ghi nào**, **trong tenant và ngữ cảnh nào**, và **ở đâu quyết định đó được cưỡng chế**?
