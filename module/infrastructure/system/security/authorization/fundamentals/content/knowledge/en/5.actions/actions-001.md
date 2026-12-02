# Read action — Quyền đọc tài nguyên trong Authorization

> **Chương:** Action (bổ sung 2)  
> **Module:** `SECURITY_AUTHORIZATION_FUNDAMENTALS`  
> **Trọng tâm:** Xác định **ai được phép đọc dữ liệu nào, ở mức chi tiết nào, qua đường truy cập nào**, rồi thực thi quyết định đó tại server.

Trong hệ thống phân quyền, hành động **read** không đơn giản là một request HTTP `GET`. Read là một **quyền nghiệp vụ**: cho phép một chủ thể tiếp nhận thông tin về một tài nguyên, trong phạm vi và điều kiện đã được chính sách xác định. Khi một ứng dụng trả về một tài liệu, một dòng kết quả tìm kiếm, tổng số bản ghi, nội dung tệp hay dữ liệu từ cache, ứng dụng đang thực hiện hành vi cung cấp thông tin cho người gọi.

Ví dụ: một nhân viên có thể được đọc thông báo chung trong tenant của mình, nhưng không được đọc tài liệu riêng của đồng nghiệp. Người dùng có thể xem tiêu đề hóa đơn mà không được xem số tài khoản thanh toán. Quản trị viên tenant A không mặc nhiên có quyền đọc dữ liệu của tenant B.

Bài học này làm rõ ý nghĩa của **`read action`** trong mô hình **subject – action – resource – context**, cách kết hợp RBAC/ABAC/quyền cấp đối tượng/tenant, kiểm soát việc đọc trên server, và cách kiểm thử những điểm dễ làm lộ dữ liệu.

## 1. Read action trả lời câu hỏi gì?

Một quyết định phân quyền đọc có thể mô tả bằng:

~~~text
decision = canRead(subject, resource, context, policy)

subject:  u17
action:   document.read
resource: doc_42 thuộc tenant_acme
context:  membership=editor; visibility=team
decision: ALLOW
~~~

Các thành phần có vai trò riêng:

| Thành phần | Ví dụ | Ý nghĩa |
|---|---|---|
| **Subject** | `u17` | Chủ thể đang yêu cầu xem thông tin |
| **Action** | `document.read` | Quyền nghiệp vụ đọc tài liệu |
| **Resource** | `doc_42`, `tenant_acme` | Đối tượng cụ thể mà người dùng muốn đọc |
| **Context** | Thành viên còn hiệu lực, trạng thái tài liệu, yêu cầu MFA nếu có | Điều kiện bổ sung của quyết định |
| **Decision** | `ALLOW` / `DENY` | Kết quả mà server phải thực thi |

**Authentication** chỉ xác nhận danh tính `u17`. Nó không quyết định rằng người đó đọc được `doc_42`. **Authorization** mới đưa ra quyết định dựa trên thông tin về người dùng, tài nguyên và chính sách.

Không thể suy ra rằng:

- Đọc được một đối tượng thì đọc được mọi đối tượng cùng loại.
- Đọc được tài nguyên cha thì tự động được đọc mọi tài nguyên con.
- Xem được metadata thì được tải toàn bộ nội dung tệp.
- Xem được danh sách ID thì được đọc chi tiết của mọi ID.
- Có quyền `document.update` thì tất nhiên có quyền `document.read`. Quan hệ giữa hai quyền phải được **quy định rõ trong chính sách**.

## 2. Read khác HTTP GET như thế nào?

HTTP method và action nghiệp vụ là hai khái niệm có liên hệ nhưng không tương đương.

| Cách truy cập | HTTP/API thường gặp | Hành động nghiệp vụ cần xét |
|---|---|---|
| Xem chi tiết tài liệu | `GET /documents/:id` | `document.read` |
| Tìm kiếm tài liệu | `GET /documents?query=...` | `document.search` / lọc các đối tượng đọc được |
| Xem danh sách | `GET /documents` | `document.list` / lọc các đối tượng đọc được |
| Tải tệp đính kèm | `GET /attachments/:id/download` | `attachment.read` hoặc `attachment.download` |
| Xuất nhiều tài liệu | `POST /reports/export` | `document.export` và các quyền trên dữ liệu bên trong |
| Truy vấn GraphQL | `POST /graphql` | Quyền trên từng trường/đối tượng được truy vấn |
| Truy vấn tìm kiếm lưu sẵn | `POST /search/run` | Quyền đọc kết quả được trả về |
| Xem bản xem trước | `GET /documents/:id/preview` | `document.preview` hoặc `document.read` theo chính sách |

Một request `POST` vẫn có thể **đọc** dữ liệu, ví dụ chạy truy vấn GraphQL hoặc tải file thông qua API tạo job xuất báo cáo. Ngược lại, việc `GET` thường được thiết kế là thao tác an toàn (*safe method*) theo ngữ nghĩa HTTP không làm cho tài nguyên được phép đọc bởi bất kỳ ai.

Đặt tên quyền theo **nghiệp vụ và độ nhạy của thông tin**, ví dụ `invoice.readSummary`, `invoice.readDetails`, `invoice.export`, sẽ dễ kiểm soát hơn một quyền chung `api.get`.

## 3. Một chính sách đọc xuyên suốt: hệ thống tài liệu đa tenant

Giả sử một dịch vụ quản lý tài liệu dành cho hai tổ chức:

~~~text
tenant_acme
  u17: editor
  u18: viewer
  u19: admin

tenant_beta
  u20: admin

document doc_42: tenant_acme; owner=u17; visibility=team
document doc_43: tenant_acme; owner=u18; visibility=private
document doc_44: tenant_beta; owner=u20; visibility=team
~~~

Áp dụng chính sách **minh họa**:

1. Tài khoản phải hoạt động, membership tại tenant chứa tài liệu phải còn hiệu lực.
2. `viewer`, `editor` và `admin` đều được đọc tài liệu có `visibility=team` **trong tenant của mình**.
3. Tài liệu có `visibility=private` chỉ được đọc bởi **chủ sở hữu** hoặc `admin` hợp lệ của cùng tenant.
4. Tài liệu đã bị xóa mềm không được trả qua API đọc thông thường.
5. Nếu không có quy tắc cho phép hoặc không xác minh được thuộc tính bắt buộc, hệ thống **từ chối mặc định**.

| Người yêu cầu | Tài nguyên | Quyết định | Giải thích |
|---|---|---|---|
| `u17` – editor của Acme | `doc_42` – team, Acme | `ALLOW` | Thành viên hợp lệ của tenant |
| `u18` – viewer của Acme | `doc_42` – team, Acme | `ALLOW` | Quy tắc team cho phép đọc |
| `u17` – editor của Acme | `doc_43` – private, owner=u18 | `DENY` | Không phải owner hoặc admin |
| `u18` – viewer của Acme | `doc_43` – private, owner=u18 | `ALLOW` | Chủ sở hữu được đọc |
| `u19` – admin của Acme | `doc_43` – private, Acme | `ALLOW` | Admin cùng tenant được đọc |
| `u19` – admin của Acme | `doc_44` – team, Beta | `DENY` | Admin Acme không có quyền xuyên tenant |
| `u17` – membership bị thu hồi | `doc_42` | `DENY` | Danh tính hợp lệ nhưng không còn quyền |
| Bất kỳ vai trò nào ở Acme | Tài liệu đã xóa mềm | `DENY` trong API thường | Chính sách loại bản ghi đã xóa |

Ví dụ này kết hợp:

- **RBAC:** vai trò `viewer`, `editor`, `admin` ở từng tenant.
- **ABAC:** thuộc tính `visibility`, `deletedAt` và tình trạng membership.
- **Object-level authorization:** so sánh `resource.ownerId` với `subject.id` cho tài liệu riêng.
- **Tenant isolation:** bắt buộc `resource.tenantId` thuộc tenant mà chủ thể đang có membership hợp lệ.

Nếu ứng dụng bổ sung chức năng chia sẻ tài liệu riêng qua ACL hoặc quan hệ nhóm (ReBAC), chính sách phải quy định chính xác quan hệ chia sẻ nào cho phép đọc. Không để một quyền ACL tùy ý bỏ qua điều kiện tenant nếu đó là ranh giới bắt buộc của hệ thống.

## 4. Quyền đọc có thể được phân chia đến mức nào?

Read action không nhất thiết là quyền “đọc toàn bộ nội dung”. Trong nhiều hệ thống, **phạm vi dữ liệu được tiết lộ** mới là điểm cần kiểm soát.

### 4.1. Đọc cả tài nguyên và đọc một phần

Ví dụ dữ liệu nhân sự:

~~~json
{
  "id": "employee_17",
  "displayName": "Minh",
  "department": "Engineering",
  "salary": 54000000,
  "personalId": "******"
}
~~~

Các nhóm người có thể có quyền khác nhau:

| Chủ thể | Được xem | Không được xem |
|---|---|---|
| Nhân viên trong cùng phòng | `displayName`, `department` | `salary`, `personalId` |
| Quản lý có thẩm quyền | Một số dữ liệu lương của nhân viên được quản lý | Hồ sơ ngoài phạm vi quản lý |
| Nhân viên HR được chỉ định | Trường nhạy cảm theo chính sách | Dữ liệu của tenant khác |

Có hai cách biểu đạt thường gặp:

1. **Hành động riêng:** `employee.readProfile`, `employee.readSalary`, `employee.readIdentity`.
2. **Quyền theo trường (field-level authorization):** quyết định có thể đọc trường nào, và thực thi bằng projection/che dữ liệu.

Dù dùng cách nào, API phải lọc trường **trước khi tạo response**. Không được gửi đầy đủ dữ liệu về browser rồi chỉ dùng JavaScript để ẩn các trường nhạy cảm.

### 4.2. Đọc danh sách, thống kê và đọc đối tượng

Quyền `document.list` không thể tự động cho phép mọi bản ghi xuất hiện trong danh sách. Query phải giới hạn **từng bản ghi** theo cùng phạm vi đọc.

Thống kê cũng có thể làm lộ thông tin. Ví dụ, một API trả “Có 1 tài liệu mật về sáp nhập” cho người không được xem tài liệu ấy có thể tiết lộ sự tồn tại hoặc tình hình kinh doanh. Các giá trị **count, facet, tổng tiền, biểu đồ và metadata** phải tính trên tập dữ liệu được phép xem hoặc tuân theo chính sách thống kê công khai riêng.

### 4.3. Đọc metadata, preview và nội dung tệp

Tên tệp, kích thước, tác giả, thumbnail, trích đoạn hoặc tiêu đề tìm kiếm đều có thể nhạy cảm. Khi tạo preview, indexing, tải attachment, cung cấp bản dịch hoặc tạo ảnh thu nhỏ, cần bảo vệ đầu ra bằng quy tắc đọc tương ứng. Một đường dẫn download thứ hai không được trở thành lối đi vòng quanh chính sách xem tài liệu.

## 5. PEP và PDP xử lý read action ra sao?

Quyền phải được **quyết định** và **thực thi** phía server.

~~~mermaid
flowchart TD
    A[Client yêu cầu đọc resource ID] --> B[Server xác thực chủ thể]
    B --> C[Kiểm tra định dạng và scope của ID]
    C --> D[Tra membership và tài nguyên trong tenant]
    D --> E{Tài nguyên trong phạm vi được phép tra cứu?}
    E -- Không --> F[404 hoặc lỗi phù hợp]
    E -- Có --> G[PDP đánh giá policy đọc]
    G --> H{Decision ALLOW?}
    H -- Không --> I[PEP từ chối]
    H -- Có --> J[PEP chọn trường và dữ liệu được phép]
    J --> K[Trả response có kiểm soát]
~~~

- **PDP (Policy Decision Point)** đưa ra quyết định `ALLOW`/`DENY` từ subject, action, resource và context.
- **PEP (Policy Enforcement Point)** chặn tại controller/service/data layer, chỉ trả thông tin nếu được cho phép.
- **PIP (Policy Information Point)** cung cấp thông tin như membership, owner, tenant và visibility từ nguồn dữ liệu đáng tin cậy.
- **PAP (Policy Administration Point)** quản lý các quy tắc, phạm vi quyền và phiên bản chính sách.

Một ứng dụng nhỏ có thể gộp các trách nhiệm này vào một service, nhưng **không được bỏ qua kiểm tra quyền** ở các đường dẫn khác nhau tới cùng tài nguyên. Giao diện có thể ẩn các nút hoặc mục điều hướng dựa trên quyền để cải thiện trải nghiệm, nhưng frontend không thay thế PEP phía server.

## 6. Viết một policy đọc rõ ràng bằng TypeScript

Đoạn mã sau cài đặt đúng **chính sách minh họa ở mục 3**. Mọi dữ liệu đầu vào của hàm policy phải lấy từ môi trường server tin cậy. Đặc biệt, `role`, `visibility`, `ownerId` và trạng thái membership không được tin từ request body.

~~~ts
type Role = "viewer" | "editor" | "admin";
type ReadDecision =
  | { effect: "ALLOW"; reason: "TEAM_READ" | "OWNER_READ" | "ADMIN_READ" }
  | { effect: "DENY"; reason: string };

type Subject = { id: string; suspended: boolean };

type Membership = {
  userId: string;
  tenantId: string;
  role: Role;
  active: boolean;
};

type Document = {
  id: string;
  tenantId: string;
  ownerId: string;
  visibility: "team" | "private";
  deletedAt: Date | null;
};

function decideDocumentRead(
  subject: Subject,
  membership: Membership | null,
  document: Document
): ReadDecision {
  if (subject.suspended) {
    return { effect: "DENY", reason: "ACCOUNT_SUSPENDED" };
  }

  if (!membership?.active || membership.userId !== subject.id) {
    return { effect: "DENY", reason: "NO_MEMBERSHIP" };
  }

  if (membership.tenantId !== document.tenantId) {
    return { effect: "DENY", reason: "TENANT_MISMATCH" };
  }

  if (document.deletedAt !== null) {
    return { effect: "DENY", reason: "DOCUMENT_DELETED" };
  }

  if (document.visibility === "team") {
    return { effect: "ALLOW", reason: "TEAM_READ" };
  }

  if (document.ownerId === subject.id) {
    return { effect: "ALLOW", reason: "OWNER_READ" };
  }

  if (membership.role === "admin") {
    return { effect: "ALLOW", reason: "ADMIN_READ" };
  }

  return { effect: "DENY", reason: "PRIVATE_DOCUMENT" };
}
~~~

Đặc điểm cần chú ý:

- **Tài nguyên cụ thể** là tham số bắt buộc. Hai tài liệu cùng tenant nhưng khác `visibility` hoặc `ownerId` có thể cho quyết định khác nhau.
- **Kiểm tra tenant/membership trước khi cho phép.** Quy tắc đọc theo owner không tự vượt qua ranh giới tenant.
- **Không có quyền mặc định.** Đầu vào không phù hợp hoặc quy tắc không áp dụng phải dẫn tới từ chối; ở biên server cần kiểm tra schema runtime của dữ liệu ngoài hệ thống kiểu.
- **Reason code** hữu ích cho log nội bộ nhưng không nên tùy tiện phơi bày cho client.

Nếu ứng dụng muốn cho phép `admin` đọc tài liệu đã xóa mềm qua chức năng khôi phục, hãy định nghĩa **action khác**, chẳng hạn `document.readDeleted`, cùng chính sách và endpoint riêng. Không thêm ngoại lệ vào hàm đọc thông thường mà thiếu kiểm thử.

## 7. Áp dụng policy khi trả về chi tiết tài liệu

Một endpoint an toàn lấy user từ session đã xác thực; `tenantId` và `documentId` do client cung cấp chỉ là **phạm vi và đối tượng được yêu cầu**.

~~~ts
async function getDocument(request: Request) {
  const subject = request.authenticatedUser;
  if (!subject) return response(401);

  const tenantId = parseTenantId(request.params.tenantId);
  const documentId = parseDocumentId(request.params.documentId);
  if (!tenantId || !documentId) return response(400);

  const membership = await membershipRepo.findForUser(
    subject.id,
    tenantId
  );

  // Tìm tài nguyên có ràng buộc tenant ngay từ data layer.
  const document = await documentRepo.findByIdAndTenant(
    documentId,
    tenantId
  );

  if (!membership || !document) {
    return response(404);
  }

  const decision = decideDocumentRead(
    subject,
    membership,
    document
  );

  if (decision.effect !== "ALLOW") {
    return response(404); // Hợp đồng API chọn che sự tồn tại.
  }

  // Projection rõ ràng: không trả toàn bộ entity của database.
  return json(200, {
    id: document.id,
    title: document.title,
    ownerId: document.ownerId,
    visibility: document.visibility
  });
}
~~~

Đây là **giả mã minh họa**: repository phải bảo đảm `findForUser` và `findByIdAndTenant` trả về dữ liệu hiện hành, xác thực logic `parse...` đúng định dạng ID, và dữ liệu object trong server được đánh kiểu và kiểm chứng. Trong ví dụ, projection chỉ gồm các trường được phép đọc theo `document.read`; nếu `ownerId` hoặc `visibility` cũng nhạy cảm trong hệ thống thực tế, hãy áp dụng quyền trường tương ứng.

Không viết:

~~~ts
// Sai: kiểm tra có đăng nhập rồi lấy document theo ID không giới hạn.
const doc = await db.documents.findUnique({ where: { id: documentId } });
return json(200, doc);
~~~

Code trên có hai vấn đề: **không kiểm tra quyền trên đối tượng**, và **trả toàn bộ bản ghi**, có thể làm lộ các thuộc tính nội bộ như cấu hình bảo mật, cờ quản trị hay thông tin nhạy cảm.

### HTTP status và rò rỉ sự tồn tại

Tùy hợp đồng API:

- `401 Unauthorized`: chưa xác thực hợp lệ.
- `403 Forbidden`: đã xác thực, nhưng không được phép đọc.
- `404 Not Found`: không tìm thấy trong phạm vi tra cứu hoặc chủ đích không tiết lộ tài nguyên ngoài phạm vi.

Không bắt buộc mọi `DENY` phải trả `403`; song chính sách chọn `403` hay `404` cần **nhất quán**, tránh cung cấp chi tiết giúp suy đoán tài liệu có tồn tại ở tenant khác hay không.

## 8. Lọc danh sách và tìm kiếm ngay trong truy vấn dữ liệu

Một lỗi phổ biến là:

1. Query tất cả tài liệu trong database.
2. Giới hạn 20 dòng để phân trang.
3. Sau đó lọc bằng quyền trên ứng dụng.

Cách này có thể làm lộ các bản ghi qua metadata, tổng số kết quả và phân trang, đồng thời khiến trang kết quả thiếu dữ liệu hoặc thứ tự khó dự đoán. Để danh sách đúng và hiệu quả, **điều kiện phân quyền phải nằm trong hoặc được áp dụng trước khi phân trang truy vấn**.

Ví dụ PostgreSQL minh họa chính sách `team` hoặc `private` theo owner/admin:

~~~sql
-- $1 = tenantId yêu cầu
-- $2 = userId từ phiên xác thực ở server
-- $3 = số bản ghi giới hạn đã được kiểm soát
SELECT d.id, d.title, d.owner_id, d.visibility, d.created_at
FROM documents AS d
JOIN memberships AS m
  ON m.tenant_id = d.tenant_id
 AND m.user_id = $2
 AND m.active = TRUE
JOIN users AS u
  ON u.id = m.user_id
 AND u.suspended = FALSE
WHERE d.tenant_id = $1
  AND d.deleted_at IS NULL
  AND (
    d.visibility = 'team'
    OR d.owner_id = $2
    OR m.role = 'admin'
  )
ORDER BY d.created_at DESC, d.id DESC
LIMIT $3;
~~~

Truy vấn này **vừa tìm đúng tenant, vừa kiểm tra membership còn hiệu lực, vừa giới hạn tài liệu theo quyền đọc**. Nó giúp giữ cho API danh sách và API chi tiết nhất quán. Nếu bảng `memberships` cho phép nhiều bản ghi cho cùng cặp `(tenant_id,user_id)`, mô hình dữ liệu cần ràng buộc tính duy nhất của membership hiệu lực hoặc dùng `EXISTS` để tránh nhân bản kết quả.

Các điểm cần bảo vệ thêm:

- **Count và facet:** tính trên **chính tập bản ghi mà user được xem**.
- **Search:** lọc trước khi trả tiêu đề, snippet, highlight, tên người tạo, nhãn, gợi ý.
- **Sort/pagination:** áp dụng trên tập đã lọc; con trỏ phân trang phải ràng buộc hoặc xác thực phạm vi truy vấn, không tin cursor do client sửa.
- **Filter đầu vào:** không để client tự đặt `ownerId` hoặc `tenantId` để vượt quyền; filter chỉ làm hẹp tập đã được cho phép.
- **RLS:** có thể dùng row-level security của database để thêm lớp bảo vệ nếu thiết lập actor và tenant một cách đáng tin cậy, nhưng vẫn cần chính sách nghiệp vụ và kiểm thử thực tế.

Với dữ liệu trả về quá lớn, truy vấn cursor-based và các chỉ mục thích hợp giúp hiệu năng tốt hơn, nhưng thay đổi tối ưu hóa không được làm mất điều kiện tenant/owner/visibility.

## 9. Kiểm soát dữ liệu theo trường khi đọc

Giả sử một bản ghi `employee` có trường thông thường và trường nhạy cảm:

~~~ts
type EmployeeRecord = {
  id: string;
  name: string;
  department: string;
  salary: number;
  personalId: string;
};
~~~

Một policy có thể cho người dùng xem `name` và `department`, chỉ nhóm HR được phép xem `salary` và `personalId` với điều kiện phạm vi đã xác minh.

Phải **xây dựng response từ danh sách trường được phép**:

~~~ts
function toEmployeeResponse(
  record: EmployeeRecord,
  rights: { readProfile: boolean; readSensitive: boolean }
) {
  if (!rights.readProfile) return null;

  const profile = {
    id: record.id,
    name: record.name,
    department: record.department
  };

  return rights.readSensitive
    ? { ...profile, salary: record.salary, personalId: record.personalId }
    : profile;
}
~~~

`rights` phải do server quyết định theo actor, tenant và employee cụ thể. Không đọc `readSensitive` từ body hoặc cookie chưa được bảo vệ. Hàm trên chỉ minh họa cách dựng response; đối với dữ liệu rất nhạy cảm, nên **tránh tải các trường chưa được phép ngay từ truy vấn**, khi thiết kế data layer hỗ trợ điều đó.

Một số giao diện dùng **masking** (ví dụ chỉ hiện bốn chữ số cuối), nhưng masking là một quy tắc dữ liệu riêng. Không nhầm che trường một phần với việc cấp phép đọc toàn bộ giá trị.

## 10. Download, preview, export và các kênh đọc gián tiếp

Bảo vệ trang chi tiết tài liệu sẽ vô ích nếu endpoint tải tệp cho phép truy cập trực tiếp bằng ID.

### Tải tệp trong object storage

Một hệ thống có thể lưu bản ghi tài liệu trong DB và nội dung thật ở object storage:

~~~text
document id = doc_42
tenant      = tenant_acme
storageKey  = tenant_acme/doc_42/content.pdf
~~~

Luồng an toàn:

1. Xác thực người gọi.
2. Tải bản ghi tài liệu bằng ID/tenant hợp lệ, kiểm tra quyền `document.download` hoặc `document.readContent` theo policy.
3. Lấy `storageKey` **từ bản ghi đã được cấp quyền**, không tự ghép một đường dẫn storage từ chuỗi tự khai của client.
4. Trả nội dung qua server hoặc phát hành URL ký có **phạm vi/hạn dùng ngắn** được thiết kế phù hợp với yêu cầu.
5. Ghi audit nếu là dữ liệu nhạy cảm hoặc hoạt động cần truy vết.

Một URL ký là một dạng khả năng truy cập mang theo bằng chứng có hiệu lực trong giới hạn thời gian/hành động. Sau khi phát hành, người sở hữu URL có thể còn dùng được cho tới khi hết hạn theo cơ chế storage; nếu cần thu hồi quyền tức thời, cân nhắc proxy download hoặc cách kiểm tra tại mỗi lần đọc.

### Export và xử lý bất đồng bộ

Export `POST /reports/export` có thể đọc hàng nghìn bản ghi rồi tạo file. Policy cần làm rõ:

- Người dùng có quyền **yêu cầu export** không?
- **Những bản ghi nào** được đưa vào file? Điều kiện lọc phải tương thích với quyền đọc.
- Những **trường nào** được đưa vào export? Không được thêm cột nhạy cảm mà giao diện bình thường không cho xem nếu chính sách không cho phép.
- Khi job chạy trễ, **actor/tenant nào** được dùng để đánh giá quyền? Có cần kiểm tra lại quyền ngay trước lúc sinh file hoặc tải file không?
- File tạo ra được lưu ở đâu, có thời hạn, và **ai có quyền tải file kết quả**?

Một job được cho phép ở thời điểm xếp hàng không mặc nhiên có quyền truy cập bất kỳ dữ liệu nào mãi về sau. Hãy xác định thời điểm chốt quyền, cách thu hồi và phạm vi dữ liệu để tránh quyền cũ kéo dài ngoài ý muốn.

### Các dạng truy cập khác

Quyền đọc cũng áp dụng cho: GraphQL nested resolvers, báo cáo tổng hợp, API tìm kiếm, WebSocket subscription, log tra cứu, hệ thống indexing, thumbnail, AI retrieval và các endpoint metadata. Mỗi kênh có thể cần một điểm thực thi riêng nhưng phải bám **cùng chính sách nghiệp vụ**.

## 11. Cache, HTTP 304 và nội dung đọc có điều kiện

Cache có thể làm lộ dữ liệu ngay cả khi policy ở endpoint gốc hoàn toàn đúng.

**Tình huống:** user A đọc `doc_43` và response được lưu vào cache dùng chung với khóa chỉ là `/documents/doc_43`. Sau đó user B yêu cầu cùng URL và nhận bản cache của A mà không qua kiểm tra quyền.

Hướng kiểm soát:

- Với dữ liệu riêng tư/nhạy cảm, cân nhắc `Cache-Control: private, no-store` theo mức độ nhạy cảm và yêu cầu sản phẩm.
- Nếu thực sự cache nội dung riêng, phải thiết kế khóa cache bao gồm hoặc bảo đảm tách biệt theo **tenant, chủ thể/nhóm quyền, resource và các yếu tố ảnh hưởng kết quả**, kèm cơ chế vô hiệu hóa khi quyền thay đổi.
- Không dựa đơn lẻ vào `Vary: Authorization` như một cơ chế phân quyền thay thế; phải hiểu cụ thể hành vi của proxy/CDN/cache được triển khai.
- Khi nhận `If-None-Match` hoặc `If-Modified-Since`, **kiểm tra quyền trước khi quyết định `304 Not Modified`**. Phản hồi 304 cũng có thể tiết lộ thông tin về trạng thái tài nguyên nếu bỏ qua authorization.
- Với `HEAD`, `Range` hoặc streaming, xác minh quyền như với đọc bình thường; metadata, tổng kích thước hoặc các đoạn file cũng là thông tin cần bảo vệ.

Cache decision (kết quả `ALLOW`/`DENY`) cũng cần chú ý. Membership, quyền owner, ACL và visibility có thể thay đổi. TTL, version policy và sự kiện thu hồi phải phù hợp với nguy cơ; đối với dữ liệu nhạy cảm, tái đánh giá thường cần được thực hiện gần thời điểm truy cập.

## 12. Các lỗ hổng điển hình liên quan đến read action

| Lỗ hổng | Dấu hiệu | Cách phòng tránh |
|---|---|---|
| **BOLA/IDOR** | Thay `documentId` là đọc được tài liệu của người khác | Kiểm tra đúng resource/owner/ACL cho mỗi yêu cầu |
| **Truy cập chéo tenant** | Admin Acme lấy được ID tài liệu Beta | Luôn kiểm tra membership và tenant của tài nguyên |
| **Excessive data exposure** | API trả nguyên entity, trong đó có cột bí mật | Explicit projection và phân quyền theo trường |
| **Không lọc list/search** | Kết quả/tổng số chứa bản ghi không được xem | Filter theo quyền ngay tại truy vấn và count/facet |
| **Broken nested authorization** | Resolver con tải attachment theo ID toàn cục | Kiểm tra quan hệ cha–con và tenant, rồi kiểm tra action |
| **Bypass qua download/export** | Trang chi tiết chặn nhưng link tải/CSV vẫn hoạt động | Kiểm quyền ở tất cả đường đọc và trên file được tạo |
| **Cache nhầm chủ thể** | User B nhận response của user A | Phân vùng hoặc tắt cache nội dung cá nhân nhạy cảm |
| **Tin client gửi role/owner** | `role=admin` trong body mở quyền đọc | Lấy thuộc tính phân quyền từ nguồn server tin cậy |
| **Lỗi khi thiếu dữ liệu** | Policy service lỗi nhưng API vẫn trả response | **Deny by default**, xử lý lỗi mà không tiết lộ dữ liệu |
| **Rò rỉ sự tồn tại** | Mã lỗi/thông điệp/count cho biết tài liệu bí mật tồn tại | Hợp đồng lỗi nhất quán, hạn chế metadata/chi tiết nội bộ |

### Nguy cơ từ nội dung và thời điểm

Ngay cả khi người dùng được phép đọc một tài liệu, không phải mọi cách sử dụng dữ liệu đều tự động được phép. Ví dụ, một đường xuất dữ liệu có thể yêu cầu quyền `export` riêng, hoặc việc đọc dữ liệu cá nhân cần giới hạn mục đích/độ nhạy theo chính sách của tổ chức. Nội dung đọc tại thời điểm T cũng không bảo đảm quyền còn hiệu lực ở T+1 nếu membership vừa bị thu hồi.

## 13. Kiểm toán và quản lý chính sách đọc

Read action có tần suất cao, nên không phải hệ thống nào cũng cần ghi log chi tiết mọi lần xem một tài liệu thông thường. Tuy nhiên, dữ liệu nhạy cảm hoặc truy cập bị từ chối có thể cần dấu vết.

Ví dụ bản ghi audit:

~~~json
{
  "timestamp": "2026-11-28T10:00:00Z",
  "requestId": "req-f914",
  "actorId": "u17",
  "tenantId": "tenant_acme",
  "action": "document.read",
  "resourceType": "document",
  "resourceId": "doc_43",
  "effect": "DENY",
  "reasonCode": "PRIVATE_DOCUMENT",
  "policyVersion": "documents.v1"
}
~~~

Cần chú ý:

- Log phục vụ **điều tra ai đã cố đọc hoặc đã đọc dữ liệu nào**, nhưng không chứa token, cookie, nội dung tài liệu hoặc các trường nhạy cảm không cần thiết.
- `reasonCode` chi tiết nên được bảo vệ nội bộ; response cho client có thể dùng thông điệp tổng quát.
- Đặt quyền truy cập và thời gian lưu audit phù hợp với yêu cầu vận hành/quy định áp dụng.
- Version chính sách khi thay đổi quy tắc `visibility`, role, ACL hoặc hành động export; kiểm thử hồi quy để tránh cấp thêm quyền ngoài ý muốn.

**Principle of least privilege (quyền tối thiểu)** áp dụng cả với read: chỉ cấp quyền xem dữ liệu cần cho công việc, đúng tenant, đúng đối tượng, đúng trường và thời hạn cần thiết.

## 14. Kiểm thử thực hành read action

Chuẩn bị dữ liệu độc lập:

~~~text
tenant_acme
  u17: editor, active
  u18: viewer, active
  u19: admin, active
  doc_42: owner=u17, team
  doc_43: owner=u18, private

tenant_beta
  u20: admin, active
  doc_44: owner=u20, team
~~~

Kiểm tra **cả hàm policy thuần và endpoint thực**. Unit test xác minh `canRead`/`decideDocumentRead`; integration test xác minh API thực sự thực thi quyết định, query đúng tenant và không trả dữ liệu ngoài phạm vi.

| Yêu cầu | Kết quả mong đợi | Kiểm tra sâu hơn |
|---|---|---|
| Chưa xác thực đọc `doc_42` | Từ chối | Không có dữ liệu trong body |
| `u17` đọc `doc_42` | Cho phép | Chỉ có các trường đã cấp |
| `u17` đọc `doc_43` | Từ chối | Không lộ title/content/metadata riêng |
| `u18` đọc `doc_43` | Cho phép | Có quyền owner, đúng tenant |
| `u19` đọc `doc_43` | Cho phép | Admin Acme có quyền theo chính sách |
| `u19` đọc `doc_44` | Từ chối | Không vượt tenant dù là admin |
| `u17` bị đình chỉ hoặc bị thu hồi membership | Từ chối | Token còn hạn không làm phát sinh quyền |
| Request sửa `role`, `ownerId`, `visibility` trong query/body | Không tăng quyền | Server lấy nguồn thuộc tính đáng tin |
| `u17` gọi list/search tại Acme | Lọc theo quyền | Không có `doc_43` trong list, count, facet, snippet |
| `u17` yêu cầu batch [`doc_42`, `doc_43`] | Theo hợp đồng batch | `doc_43` không được trả dữ liệu |
| `u17` gọi download/preview/export của `doc_43` | Từ chối | Các API phụ không lách policy |
| `u18` đọc qua cache đã tạo bởi `u19` | Theo quyền của `u18` | Không dùng bản cached sai scope |
| Policy thiếu attribute hoặc không khả dụng | Không cấp quyền đọc | Không có fallback `ALLOW` |
| `If-None-Match` của tài liệu không được phép | Từ chối | Không trả 304 trước khi kiểm tra quyền |

Đối với batch, hệ thống cần định nghĩa rõ hai lựa chọn: **fail toàn bộ** nếu có đối tượng trái quyền, hoặc **chỉ trả các đối tượng được phép**. Dù chọn cách nào, không để metadata của các đối tượng bị chặn lọt vào kết quả.

Ví dụ unit test bằng TypeScript/Jest:

~~~ts
const subject = { id: "u17", suspended: false };
const membership = {
  userId: "u17",
  tenantId: "tenant_acme",
  role: "editor" as const,
  active: true
};

const privateDocument = {
  id: "doc_43",
  tenantId: "tenant_acme",
  ownerId: "u18",
  visibility: "private" as const,
  deletedAt: null
};

expect(
  decideDocumentRead(subject, membership, privateDocument).effect
).toBe("DENY");

expect(
  decideDocumentRead(
    subject,
    membership,
    { ...privateDocument, id: "doc_42", ownerId: "u17" }
  ).effect
).toBe("ALLOW");
~~~

Test này chỉ chứng minh policy đơn lẻ. Cần thêm bài kiểm thử API thật với hai phiên đăng nhập, thay `documentId` và `tenantId`, quan sát response, cache, file export, log và kết quả truy vấn.

## 15. Bài tập áp dụng

Giữ nguyên chính sách ở mục 3, hãy xác định `ALLOW` hay `DENY`:

1. `u17` đọc tài liệu `doc_42` thuộc Acme có `visibility=team`.
2. `u17` đọc `doc_43` thuộc Acme nhưng `visibility=private` và owner là `u18`.
3. `u18` đọc `doc_43` do chính mình sở hữu.
4. `u19` là admin Acme, biết ID `doc_44` thuộc Beta; muốn tải PDF của nó.
5. `u17` được phép đọc `doc_42` nhưng endpoint search trả cả tiêu đề và snippet `doc_43` trong tổng kết quả.
6. `u18` đọc tài liệu riêng qua URL ký đã cấp khi còn quyền; sau đó quyền bị thu hồi nhưng URL chưa hết hạn.
7. `u17` gọi API có `If-None-Match` của `doc_43`; server định trả `304` mà chưa kiểm tra quyền.
8. API chi tiết kiểm tra quyền đúng, nhưng hàm export vẫn lấy `SELECT * FROM documents` cho toàn hệ thống.

**Đáp án và lý do:**

1. **`ALLOW`** — membership hợp lệ, team trong tenant.
2. **`DENY`** — tài liệu private của người khác.
3. **`ALLOW`** — owner hợp lệ trong cùng tenant.
4. **`DENY`** — admin Acme không có quyền đọc hoặc tải của Beta.
5. **Sai chính sách** — read action phải bao phủ list/search/snippet/count theo phạm vi đọc.
6. **Có nguy cơ còn truy cập được** tới khi URL ký hết hạn hoặc bị vô hiệu hóa theo cơ chế storage; cần thiết kế TTL và thu hồi phù hợp.
7. **Sai chính sách** — `304` vẫn phải kiểm tra quyền, không được làm lộ trạng thái tài nguyên.
8. **Sai chính sách nghiêm trọng** — export cần quyền và bộ lọc trên từng dữ liệu được xuất, không được đọc không giới hạn.

### Câu hỏi tự kiểm tra

**Có thể chỉ dựa vào đăng nhập để cho phép `GET` không?** Không. Cần kiểm tra hành động đọc trên tài nguyên cụ thể, theo tenant, owner, vai trò và ngữ cảnh.

**Được đọc tiêu đề thì có mặc nhiên được tải nội dung không?** Không. Điều này tùy chính sách; metadata, preview, nội dung và export có thể là các hành động hoặc quyền trường khác nhau.

**Vì sao lọc quyền sau phân trang là không ổn?** Vì phân trang, count và kết quả tìm kiếm có thể chịu ảnh hưởng của bản ghi ngoài phạm vi; hệ thống có nguy cơ lộ thông tin và cho kết quả sai. Nên lọc theo quyền ở data layer hoặc trước bước phân trang.

**Một kết quả `ALLOW` có thể được cache mãi không?** Không. Quyền và trạng thái tài nguyên có thể đổi; cache phải xét scope, thời hạn, thu hồi và độ nhạy dữ liệu.

**Điểm ghi nhớ:** **Read action là quyền tiếp nhận thông tin**, bao gồm nội dung, trường dữ liệu, metadata, danh sách, tìm kiếm, download, export và cả dữ liệu đi qua cache. Mỗi đường đọc phải dùng **quyết định phân quyền trên đúng subject, resource, tenant và context**, thực thi tại server, chỉ cung cấp những thông tin được phép xem và mặc định từ chối khi không thể xác minh quyền.
