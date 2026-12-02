# Ai được phép làm gì?

> **Chương: Authorization là gì**  
> Chủ đề nền tảng: xác định **chủ thể nào** được thực hiện **hành động nào** trên **tài nguyên nào**, trong **ngữ cảnh nào**.

Một ứng dụng có thể biết chính xác người đang đăng nhập là ai mà vẫn để lộ dữ liệu nếu không kiểm tra người đó **được phép làm gì**. Chẳng hạn, nhân viên có tài khoản hợp lệ không mặc nhiên được xem bảng lương của mọi phòng ban; quản trị viên của một công ty không mặc nhiên được sửa dữ liệu của công ty khác trên cùng nền tảng.

**Authorization (phân quyền/cấp quyền truy cập)** là quá trình đưa ra và thực thi quyết định cho phép hoặc từ chối một hành động đối với một tài nguyên cụ thể. Câu hỏi trung tâm là:

> **Ai** muốn **làm gì**, **với đối tượng nào**, **trong điều kiện nào** — và **hệ thống có cho phép không**?

Sau bài này, người học có thể:

- Phân biệt **authentication** (xác thực danh tính) với **authorization** (quyết định quyền truy cập).
- Mô tả một yêu cầu truy cập bằng bốn thành phần: **subject, action, resource, context**.
- Đọc và thiết kế các quy tắc **RBAC**, **ABAC**, quyền theo **từng đối tượng** và **tenant**.
- Đặt kiểm tra quyền tại phía server, nhận diện lỗi truy cập chéo đối tượng/tenant và biết cách kiểm thử, kiểm toán quyết định cấp quyền.

## 1. Xác thực trả lời “bạn là ai”; phân quyền trả lời “bạn được làm gì”

| Khía cạnh | Authentication (xác thực) | Authorization (phân quyền) |
|---|---|---|
| Câu hỏi | Yêu cầu này đến từ ai? | Chủ thể đó được thực hiện hành động này không? |
| Bằng chứng thường dùng | Phiên đăng nhập, mật khẩu, MFA, access token đã được kiểm chứng | Vai trò, quyền, quan hệ sở hữu, tư cách thành viên tenant, trạng thái tài nguyên, chính sách |
| Kết quả | Danh tính đã được xác lập hoặc chưa | `ALLOW` hoặc `DENY` cho một yêu cầu truy cập cụ thể |
| Ví dụ | Token hợp lệ cho biết đây là người dùng `u17` | `u17` có được sửa tài liệu `d42` trong tenant `t1` hay không? |

Thông thường, hệ thống **xác thực trước, phân quyền sau**. Tuy nhiên, đăng nhập thành công **không** đồng nghĩa với có quyền truy cập mọi API, mọi bản ghi hoặc mọi thao tác. Token hợp lệ chỉ là một phần đầu vào của quyết định cấp quyền; những thông tin như quyền thành viên, trạng thái tài khoản hay quyền sở hữu có thể thay đổi sau khi token được phát hành.

Trong HTTP API, quy ước hay gặp là:

- **`401 Unauthorized`**: chưa có danh tính hợp lệ cho yêu cầu (ví dụ không có hoặc có token không hợp lệ).
- **`403 Forbidden`**: đã nhận diện được chủ thể nhưng chính sách không cho thực hiện thao tác.
- **`404 Not Found`**: tài nguyên không tồn tại trong phạm vi chủ thể được tra cứu; cũng có thể được chọn có chủ đích để không làm lộ sự tồn tại của tài nguyên ở tenant khác.

Mã phản hồi phải theo hợp đồng API và chính sách chống lộ thông tin của hệ thống; không nên để sự khác biệt giữa các mã lỗi tiết lộ dữ liệu nhạy cảm.

## 2. Bốn thành phần của một quyết định cấp quyền

Một cách biểu diễn hữu ích là:

```text
decision = policy(subject, action, resource, context)
decision ∈ {ALLOW, DENY}
```

| Thành phần | Ý nghĩa | Ví dụ trong ứng dụng quản lý tài liệu |
|---|---|---|
| **Subject — chủ thể** | Người dùng hoặc dịch vụ đang yêu cầu hành động; có danh tính và thuộc tính đáng tin cậy | `u17`, đang là `editor` của tenant `t1` |
| **Action — hành động** | Thao tác có ý nghĩa nghiệp vụ, không chỉ là tên HTTP method | `document.read`, `document.update`, `document.delete` |
| **Resource — tài nguyên** | Đối tượng cụ thể cần truy cập, bao gồm danh tính, chủ sở hữu và phạm vi | Tài liệu `d42`, thuộc `t1`, do `u17` tạo |
| **Context — ngữ cảnh** | Các điều kiện tác động đến quyền tại thời điểm yêu cầu | Thành viên còn hiệu lực, tài liệu chưa khóa, thời gian, trạng thái duyệt |

Ví dụ, yêu cầu “`u17` sửa `d42`” vẫn **chưa đủ** để cấp quyền. Ta cần biết `u17` có thuộc tenant chứa tài liệu không, vai trò của họ là gì, tài liệu có thuộc sở hữu của họ không và tài liệu có bị khóa không.

Một chính sách thường ghép nhiều điều kiện với nhau:

```text
ALLOW khi:
  danh tính đã được xác thực
  VÀ tư cách thành viên tenant còn hiệu lực
  VÀ tài nguyên thuộc đúng tenant
  VÀ vai trò/quan hệ đối tượng cho phép hành động
  VÀ các điều kiện ngữ cảnh đều thỏa mãn
Ngược lại: DENY
```

**Mặc định từ chối (deny by default)** có nghĩa là khi thiếu dữ liệu cần thiết, chưa có quy tắc cấp quyền tương ứng, hoặc không đánh giá được chính sách một cách đáng tin cậy, hệ thống không tự suy diễn thành cho phép.

## 3. Một tình huống xuyên suốt: ứng dụng tài liệu đa tenant

Giả sử một nền tảng phục vụ hai tổ chức `Acme` (tenant `t1`) và `Beta` (tenant `t2`). Mỗi tổ chức quản lý tài liệu riêng. Người dùng có thể là thành viên của một hoặc nhiều tenant; **vai trò của cùng một người có thể khác nhau theo tenant**.

Trong mỗi tenant có ba vai trò:

- **`viewer`**: đọc tài liệu trong tenant.
- **`editor`**: đọc tài liệu; chỉ sửa tài liệu do chính mình sở hữu và chưa bị khóa.
- **`admin`**: đọc mọi tài liệu trong tenant; sửa và xóa tài liệu chưa bị khóa.

Các quy tắc áp dụng đồng thời: **chủ thể phải đang là thành viên hợp lệ**, **tài liệu phải thuộc đúng tenant**, và **tài khoản không bị đình chỉ**. Kể cả `admin` của `t1` cũng không có đặc quyền trên `t2` chỉ vì họ là quản trị viên ở `t1`.

| Yêu cầu trong tenant đang xét | Đọc | Sửa | Xóa |
|---|:---:|:---:|:---:|
| `viewer`, thành viên hợp lệ | Có | Không | Không |
| `editor`, tài liệu của người khác | Có | Không | Không |
| `editor`, tài liệu của mình, chưa khóa | Có | Có | Không |
| `admin`, tài liệu chưa khóa | Có | Có | Có |
| `admin`, tài liệu đã khóa | Có | Không | Không |
| Không thuộc tenant chứa tài liệu | Không | Không | Không |
| Tài khoản đình chỉ hoặc thành viên hết hiệu lực | Không | Không | Không |

Ma trận trên chính là **quy tắc nghiệp vụ được biểu đạt thành quyền truy cập**. Khi thiết kế hệ thống thực tế, từng hành động khác như `document.share`, `document.publish` hay `membership.changeRole` cũng cần quy tắc riêng; không nên gộp chúng vào quyền “sửa” chung chung.

### Các mô hình cấp quyền đang được kết hợp

| Mô hình | Quyết định chủ yếu dựa vào | Phù hợp khi | Điểm cần lưu ý |
|---|---|---|---|
| **RBAC** — Role-Based Access Control | Vai trò có các quyền nào (`viewer`, `editor`, `admin`) | Hệ thống có nhóm trách nhiệm tương đối ổn định | Vai trò đơn thuần không đủ diễn tả “chỉ được sửa tài liệu của mình” |
| **ABAC** — Attribute-Based Access Control | Thuộc tính của chủ thể, tài nguyên và ngữ cảnh | Quyền phụ thuộc owner, trạng thái, thời điểm, đơn vị tổ chức… | Cần quy định nguồn thuộc tính đáng tin cậy và kiểm thử các điều kiện kết hợp |
| **Quyền cấp đối tượng** (object-level ACL/quan hệ) | Chủ thể có quyền gì trên **đối tượng cụ thể** | Chia sẻ một tài liệu cho một người hoặc nhóm cụ thể | Phải kiểm tra đúng `resourceId`, không chỉ quyền truy cập loại tài nguyên |
| **Tenant scope** | Chủ thể có thuộc phạm vi tổ chức chứa tài nguyên không | Ứng dụng SaaS đa tổ chức | `admin` trong tenant này không tự động thành `admin` ở tenant khác |

Ví dụ, hệ thống có thể dùng **RBAC** để cho `editor` quyền `document.update`, **ABAC** để yêu cầu `ownerId == user.id` và `locked == false`, sau đó kiểm tra **tenant** để ngăn truy cập chéo tổ chức. Nếu cho phép chia sẻ riêng từng tài liệu, thêm quan hệ kiểu `canRead(documentId, userId)` hoặc ACL vào chính sách. Trong các hệ thống lớn, mô hình quan hệ này còn thường được gọi là **ReBAC (Relationship-Based Access Control)**.

Không có mô hình đơn lẻ nào giải quyết mặc định mọi bài toán. Điều quan trọng là mô hình thể hiện **đúng quyền nghiệp vụ** và được thực thi ở mọi đường truy cập tới dữ liệu.

## 4. Quyết định quyền phải được thực thi ở server

Ẩn nút **Xóa** trên giao diện giúp người dùng hiểu quyền của mình, nhưng không ngăn họ gửi trực tiếp `DELETE /documents/d42`. Quy tắc kiểm soát truy cập phải tồn tại ở **backend/API**, trước khi trả dữ liệu hoặc tạo hiệu ứng thay đổi dữ liệu.

```mermaid
flowchart TD
    A[Client gửi yêu cầu] --> B{Đã xác thực?}
    B -- Chưa --> C[401]
    B -- Rồi --> D[Tải membership và tài nguyên theo tenant]
    D --> E{Tồn tại trong phạm vi được phép tra cứu?}
    E -- Không --> F[404]
    E -- Có --> G{Chính sách cho phép?}
    G -- Không --> H[403]
    G -- Có --> I[Thực hiện thao tác với điều kiện bảo vệ]
```

Thành phần **PEP (Policy Enforcement Point)** chặn và thực thi quyết định, thường là controller, service hoặc lớp truy cập dữ liệu. **PDP (Policy Decision Point)** đánh giá chính sách và trả `ALLOW`/`DENY`, ví dụ hàm `can(...)` hoặc một dịch vụ policy tập trung. Việc tách hai trách nhiệm giúp tái sử dụng chính sách và giảm trường hợp mỗi API tự kiểm tra một kiểu; chính sách vẫn phải được gọi ở mọi điểm thực thi phù hợp.

### Ví dụ chính sách bằng TypeScript

Đoạn sau minh họa **một** chính sách từ tình huống trên. `User`, `Membership` và `Document` phải được tải từ phiên đã xác thực và dữ liệu server tin cậy, không lấy các thuộc tính `role`, `ownerId`, `locked` trực tiếp từ request body.

```ts
type Action = "document.read" | "document.update" | "document.delete";
type Role = "viewer" | "editor" | "admin";

type User = { id: string; suspended: boolean };
type Membership = { tenantId: string; role: Role; active: boolean };
type Document = {
  id: string;
  tenantId: string;
  ownerId: string;
  locked: boolean;
};

function can(
  user: User,
  membership: Membership | null,
  action: Action,
  document: Document
): boolean {
  // Các điều kiện chặn chung luôn được đánh giá trước.
  if (user.suspended || !membership?.active) return false;
  if (membership.tenantId !== document.tenantId) return false;

  if (action === "document.read") return true;

  // Tài liệu khóa không thể bị sửa hoặc xóa.
  if (document.locked) return false;

  if (action === "document.update") {
    return (
      membership.role === "admin" ||
      (membership.role === "editor" && document.ownerId === user.id)
    );
  }

  if (action === "document.delete") {
    return membership.role === "admin";
  }

  return false; // Không có chính sách cho phép thì từ chối.
}
```

Điểm đáng chú ý: `can` nhận **tài liệu cụ thể**, vì hai tài liệu trong cùng tenant vẫn có thể trả về quyết định khác nhau. Kiểm tra `role === "editor"` mà bỏ qua `ownerId` sẽ vô tình cho phép editor sửa tài liệu của tất cả đồng nghiệp.

### Gắn chính sách vào endpoint

Giả mã dưới đây cho thấy thứ tự kiểm tra ở server (các hàm repository được lược giản để tập trung vào luồng phân quyền):

```ts
async function handleUpdateDocument(request: Request) {
  const user = request.authenticatedUser; // Do middleware xác thực cấp.
  if (!user) return response(401);

  const { tenantId, documentId } = request.params;
  const membership = await memberships.findActive(user.id, tenantId);
  const document = await documents.findWithinTenant(documentId, tenantId);

  // Không để yêu cầu truy cập tenant khác làm lộ đối tượng tồn tại.
  if (!membership || !document) return response(404);
  if (!can(user, membership, "document.update", document)) {
    return response(403);
  }

  const title = validateTitle(request.body.title); // Chỉ lấy field được phép sửa.
  const updated = await documents.updateTitleWithPolicyGuard({
    documentId, tenantId, userId: user.id, title
  });

  // Guard kiểm lại điều kiện trong lúc ghi: tài liệu/membership có thể đổi.
  return updated ? response(204) : response(409);
}
```

`updateTitleWithPolicyGuard` là tên mô tả một thao tác kho dữ liệu **phải tự bảo vệ**: kiểm tra lại membership, tenant, quyền sở hữu, vai trò và trạng thái khóa trong cùng thao tác/giao dịch cập nhật. Kiểm tra quyền trước một lệnh ghi không đủ nếu trạng thái có thể thay đổi giữa lúc kiểm tra và lúc ghi (lỗi *time-of-check to time-of-use*, TOCTOU).

Ví dụ cách ràng buộc phần quan trọng ngay trong một câu lệnh SQL dùng tham số (lược giản tên bảng và cột):

```sql
UPDATE documents AS d
SET title = :new_title
FROM tenant_memberships AS m, users AS u
WHERE d.id = :document_id
  AND d.tenant_id = :tenant_id
  AND d.locked = FALSE
  AND m.tenant_id = d.tenant_id
  AND m.user_id = :authenticated_user_id
  AND m.active = TRUE
  AND u.id = m.user_id
  AND u.suspended = FALSE
  AND (
    m.role = 'admin'
    OR (m.role = 'editor' AND d.owner_id = m.user_id)
  )
RETURNING d.id;
```

Các biến `:authenticated_user_id` và `:tenant_id` phải được liên kết bằng **tham số truy vấn**, sau khi xác thực và kiểm tra membership tương ứng; không ghép chuỗi SQL từ đầu vào. Câu lệnh không cập nhật bản ghi nếu các điều kiện tại thời điểm ghi không còn đúng. Số hàng được cập nhật bằng `0` có thể do nhiều nguyên nhân (không tồn tại, không đủ quyền, tài liệu đã khóa); API nên chọn cách trả lỗi nhất quán với chính sách lộ thông tin của mình.

## 5. Những lỗi phổ biến khi trả lời sai câu hỏi “ai được phép làm gì”

### Lỗi 1: Chỉ kiểm tra đăng nhập, bỏ qua quyền trên đối tượng (BOLA/IDOR)

```http
GET /api/documents/d42
Authorization: Bearer <valid-token-of-u18>
```

Nếu `u18` đoán hoặc biết `d42` nhưng không có quyền với tài liệu đó, API phải từ chối. Chỉ cần thay `d42` bằng ID của người khác mà xem/sửa được nội dung là dấu hiệu điển hình của **Broken Object Level Authorization (BOLA)**, thường được gọi là **Insecure Direct Object Reference (IDOR)**. UUID khó đoán cũng không thay thế được kiểm tra quyền.

### Lỗi 2: Tin `tenantId`, `role`, `ownerId` do client tự khai

```json
{
  "tenantId": "t2",
  "role": "admin",
  "ownerId": "u18",
  "title": "Bản sửa"
}
```

Client được phép **yêu cầu** một tenant trong URL hoặc lựa chọn giao diện, nhưng server phải xác minh tư cách thành viên của người gọi tại tenant đó. Vai trò và chủ sở hữu phải được xác lập từ hệ thống tin cậy. Không cho phép body tùy ý ghi đè `tenantId`, `role`, `ownerId` hoặc cờ quản trị (*mass assignment*).

### Lỗi 3: Có quyền với loại tài nguyên nhưng không có quyền với bản ghi

Quyền chung `document.update` chưa đủ. Một `editor` chỉ được sửa tài liệu **do mình sở hữu** theo chính sách ví dụ. Mọi truy vấn đọc/ghi phải gắn với bản ghi thực tế và điều kiện về tenant, owner, trạng thái. Chỉ kiểm tra “là editor” ở middleware dễ gây lỗi leo thang quyền ngang hàng (*horizontal privilege escalation*).

### Lỗi 4: Quên phạm vi tenant hoặc API phụ

Người quản trị `t1` gọi `/tenants/t2/documents/d99` phải bị từ chối dù có quyền `admin` ở `t1`. Cùng quy tắc áp dụng cho export, search, tải tệp, job nền, WebSocket, GraphQL, API nội bộ và đường dẫn thao tác hàng loạt. Một endpoint bỏ sót kiểm tra cũng có thể làm lộ dữ liệu của toàn tenant.

### Lỗi 5: Dựa vào giao diện hoặc cache quyền cũ

UI ẩn nút, ứng dụng di động giới hạn màn hình hay gateway xác thực token không bảo đảm từng tài nguyên an toàn. Quyền của người dùng có thể bị thu hồi khi token hoặc cache còn hiệu lực. Với thao tác nhạy cảm, cần chiến lược hết hạn/tái kiểm tra quyền, vô hiệu hóa phiên khi phù hợp và không để cache phân phối dữ liệu sai chủ thể/tenant.

## 6. Thiết kế chính sách có thể quản lý và kiểm toán

Một chính sách hiệu quả cần vừa **đúng** vừa **truy vết được** khi bị thay đổi hoặc khi xảy ra sự cố:

1. **Đặt tên hành động theo nghiệp vụ**: chẳng hạn `document.read`, `document.update`, `document.delete`, `membership.invite`. Đừng ngầm coi `GET/POST/PATCH/DELETE` luôn tương ứng một loại quyền.
2. **Xác định phạm vi rõ ràng**: mỗi vai trò tồn tại trong tenant nào, quyền nào áp dụng toàn tenant, quyền nào cần kiểm tra đến từng đối tượng hoặc từng trường dữ liệu.
3. **Dùng nguyên tắc quyền tối thiểu**: chỉ cấp quyền cần để hoàn thành công việc; có quy trình xét duyệt và thu hồi quyền.
4. **Tập trung hóa logic chính sách khi hợp lý**: định nghĩa chung một điểm `can(...)`/policy service và bảo đảm tất cả nơi truy cập dữ liệu đều gọi hoặc thực thi chính sách tương đương. Tránh nhiều bản sao lệch nhau ở từng controller.
5. **Quản lý thay đổi**: version chính sách, review thay đổi vai trò, chạy kiểm thử hồi quy và lên kế hoạch cho dữ liệu/phiên đang dùng chính sách cũ.
6. **Lưu nhật ký kiểm toán có chọn lọc**: ghi lại các thay đổi quyền, thao tác nhạy cảm và quyết định từ chối đáng quan tâm, với dấu vết điều tra nhưng không ghi token, mật khẩu hoặc nội dung tài liệu nhạy cảm.

Ví dụ một bản ghi kiểm toán:

```json
{
  "time": "2026-11-28T10:00:00Z",
  "actorId": "u17",
  "tenantId": "t1",
  "action": "document.update",
  "resourceType": "document",
  "resourceId": "d42",
  "decision": "DENY",
  "reasonCode": "DOCUMENT_LOCKED",
  "policyVersion": "v3",
  "requestId": "req-7f2"
}
```

`reasonCode` giúp vận hành phân tích lỗi, nhưng thông điệp trả về cho client không nhất thiết tiết lộ cùng mức chi tiết. Các log cần cơ chế giới hạn quyền đọc, thời hạn lưu và xử lý dữ liệu cá nhân phù hợp.

## 7. Kiểm thử phân quyền: thử cả trường hợp được và không được

Kiểm thử chính sách thuần (unit test) xác minh `can(...)`; kiểm thử tích hợp/API xác minh endpoint **thực sự gọi chính sách**, lấy thuộc tính tin cậy và giới hạn truy vấn dữ liệu. Cần kiểm tra cả danh sách, tìm kiếm, export và các tác vụ chạy nền có thể trả dữ liệu tương đương.

| Tình huống thử | Hành động | Kết quả mong đợi |
|---|---|---|
| Chưa đăng nhập | Đọc `d42` | Từ chối xác thực (`401`) |
| `viewer` hợp lệ của `t1` | Đọc tài liệu `t1` | Cho phép |
| `viewer` hợp lệ của `t1` | Sửa tài liệu `t1` | Từ chối |
| `editor` của `t1`, là owner, tài liệu chưa khóa | Sửa tài liệu `t1` | Cho phép |
| `editor` của `t1`, không phải owner | Sửa tài liệu `t1` | Từ chối |
| `editor` của `t1`, là owner, tài liệu đã khóa | Sửa tài liệu `t1` | Từ chối |
| `admin` của `t1` | Đọc/xóa tài liệu `t2` | Từ chối, không lộ dữ liệu `t2` |
| Tài khoản bị đình chỉ hoặc membership bị thu hồi | Đọc hoặc sửa tài liệu | Từ chối |
| Client tự đổi `role`, `ownerId` hoặc `tenantId` trong body | Sửa tài liệu | Không thể mở rộng quyền; server bỏ qua/từ chối field không được phép |
| Quyền hoặc trạng thái khóa thay đổi ngay trước lúc ghi | Sửa tài liệu | Thao tác ghi cuối cùng không vượt qua điều kiện bảo vệ |

Đặc biệt, hãy tạo **hai người dùng và hai tenant độc lập**, kiểm thử bằng cách tráo ID giữa các request. Đây là cách thực tế để phát hiện BOLA/IDOR và lỗi lọc dữ liệu sai phạm vi. Kiểm tra cả **leo thang quyền dọc** (ví dụ viewer tự gọi API admin) lẫn **leo thang quyền ngang** (editor sửa tài liệu của editor khác).

## 8. Bài tập áp dụng

Giữ nguyên chính sách của ví dụ. Hãy tự quyết định `ALLOW` hay `DENY` cho từng trường hợp trước khi mở đáp án:

1. `u17` là `editor` tại `t1`, sở hữu tài liệu `d42` chưa khóa. `u17` gửi yêu cầu sửa tiêu đề `d42`.
2. `u17` là `editor` tại `t1`, sở hữu `d42`, nhưng tài liệu vừa bị khóa bởi quy trình duyệt.
3. `u18` là `admin` tại `t2`, có token hợp lệ và biết ID tài liệu thuộc `t1`. `u18` muốn đọc tài liệu đó.
4. `u19` là `viewer` tại `t1`, gửi body có `role: "admin"` rồi gọi API xóa tài liệu `t1` chưa khóa.
5. `u20` từng là `admin` tại `t1`, nhưng membership đã bị thu hồi, trong khi token đăng nhập vẫn chưa hết hạn.

**Đáp án và lý do:** (1) `ALLOW` vì đúng tenant, vai trò, owner và trạng thái; (2) `DENY` vì ngữ cảnh `locked` đã thay đổi; (3) `DENY` vì không có quyền xuyên tenant; (4) `DENY` vì vai trò tự khai không đáng tin và quyền thật chỉ là `viewer`; (5) `DENY` vì tư cách thành viên hiện tại không còn hiệu lực.

### Câu hỏi tự kiểm tra

**Một JWT hợp lệ đã đủ để trả dữ liệu chưa?** Chưa. Cần kiểm tra quyền đối với hành động, bản ghi, tenant và các điều kiện hiện hành.

**Một người có thể là `admin` ở tenant A và `viewer` ở tenant B không?** Có. Vai trò là thuộc tính của **quan hệ thành viên với tenant**, không nhất thiết là thuộc tính toàn cục của tài khoản.

**Vì sao phải kiểm tra quyền lại khi ghi dữ liệu?** Vì membership, chủ sở hữu hoặc trạng thái tài nguyên có thể thay đổi sau bước kiểm tra ban đầu; thao tác cuối cùng phải tuân thủ chính sách đang có hiệu lực.

**Điểm cần ghi nhớ:** Mỗi yêu cầu truy cập phải được quyết định trên **chủ thể + hành động + tài nguyên cụ thể + ngữ cảnh**, theo chính sách **mặc định từ chối**, thực thi phía server và kiểm thử cả trường hợp cố ý vượt quyền.
