# Authorization so với permission

Trong bảo mật hệ thống, **permission** (quyền) và **authorization** (quá trình quyết định cấp quyền) liên quan chặt chẽ nhưng không đồng nghĩa. Một người dùng có permission `document:read` không có nghĩa họ được đọc *mọi* tài liệu. Hệ thống còn phải xét tài liệu nào đang được yêu cầu, tài liệu thuộc tenant nào, ai sở hữu, trạng thái hiện tại và các chính sách khác. **Authorization** là bước đưa ra quyết định cho *yêu cầu truy cập cụ thể* dựa trên những thông tin đó.

Bài học thuộc phần **Authorization là gì** của module `SECURITY_AUTHORIZATION_FUNDAMENTALS`. Trọng tâm là nền tảng phân quyền theo **chủ thể – hành động – tài nguyên – ngữ cảnh**, làm rõ sự khác biệt giữa xác thực và cấp quyền, đồng thời kết nối cách biểu diễn permission với RBAC, ABAC, phân quyền theo đối tượng, theo tenant, kiểm tra tại server, quản trị chính sách, kiểm toán và kiểm thử lỗi truy cập.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Phân biệt **authentication**, **permission** và **authorization** bằng ngôn ngữ và ví dụ cụ thể.
2. Mô hình hóa một yêu cầu truy cập theo **subject, action, resource, context** và giải thích permission đóng vai trò gì trong quyết định.
3. Nhận diện vì sao kiểm tra permission hoặc role đơn thuần dễ bỏ sót quyền truy cập theo bản ghi và tenant.
4. Thiết kế điểm kiểm tra quyền phía server và các ca kiểm thử cho cả trường hợp được phép lẫn bị từ chối.

## 2. Ba khái niệm thường bị nhầm

Giả sử một ứng dụng quản lý tài liệu nhận yêu cầu: “Người dùng An muốn sửa tài liệu `DOC-42`”. Ba câu hỏi sau là khác nhau:

| Khái niệm | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| **Authentication** (xác thực) | **Ai** đang gửi yêu cầu, và danh tính đó đã được xác minh chưa? | Token phiên hợp lệ cho biết người dùng là An. |
| **Permission** (quyền) | Chủ thể có **khả năng/hành động được cấp** theo mô hình quyền không? | Role `editor` của An được gán permission `document:update`. |
| **Authorization** (quyết định cấp quyền) | **Trong yêu cầu hiện tại**, An có được sửa **đúng tài liệu `DOC-42`** không? | Chỉ cho phép nếu An có quyền sửa, thuộc đúng tenant, đáp ứng quy tắc sở hữu và tài liệu không bị khóa. |

**Authentication xác minh danh tính; authorization quyết định cho phép hay từ chối một hành động.** Permission là một trong các dữ liệu hoặc điều kiện dùng để ra quyết định authorization. Một số hệ thống biểu diễn permission rất cụ thể, ví dụ “được đọc bản ghi `DOC-42`”; nhưng ngay cả khi đó, việc thực thi một yêu cầu vẫn cần xác định permission có hiệu lực, phạm vi áp dụng và các điều kiện liên quan.

### Permission là gì?

Permission thường là một quyền được **định danh**, chẳng hạn:

- `document:read`: đọc tài liệu.
- `document:update`: cập nhật tài liệu.
- `invoice:approve`: phê duyệt hóa đơn.
- `user:invite`: mời người dùng vào hệ thống.

Quyền có thể được cấp trực tiếp cho người dùng hoặc gián tiếp qua **role**, nhóm, **ACL** (danh sách kiểm soát truy cập) hay chính sách. Mỗi hệ thống cần quy định rõ quyền áp dụng toàn cục, theo tenant, theo loại tài nguyên hay tới một đối tượng cụ thể. Chuỗi `document:read` tự nó **không biểu đạt** tenant, chủ sở hữu hay thời điểm có hiệu lực nếu hệ thống không gắn thêm phạm vi và điều kiện.

### Authorization là gì?

Authorization đánh giá yêu cầu truy cập tại một **điểm thực thi** (ví dụ API server) để trả lời cho phép hay từ chối. Có thể hình dung:

```text
authorize(subject, action, resource, context, policy) -> ALLOW | DENY
```

Trong đó:

| Thành phần | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Subject** – chủ thể | Ai hoặc dịch vụ nào đang hành động? | `userId=an`, `role=editor`, `tenantId=T1` |
| **Action** – hành động | Hành động muốn thực hiện? | `document:update` |
| **Resource** – tài nguyên | Đối tượng nào bị tác động? | `DOC-42`, `tenantId=T1`, `ownerId=binh` |
| **Context** – ngữ cảnh | Điều kiện nào ảnh hưởng đến quyết định? | Tài liệu đang khóa, tài khoản đang hoạt động, thời gian truy cập |
| **Policy** – chính sách | Quy tắc nào áp dụng cho những thông tin trên? | “Editor chỉ được sửa tài liệu mình sở hữu và chưa bị khóa.” |

Vì quyết định phụ thuộc cả đối tượng và ngữ cảnh, **cùng một permission có thể dẫn tới kết quả khác nhau ở hai yêu cầu**.

## 3. Permission tham gia vào quyết định authorization như thế nào?

Giả sử hệ thống có hai tenant: `T1` và `T2`. Role `editor` mang permission `document:read` và `document:update`. Chính sách bổ sung yêu cầu người dùng thuộc cùng tenant với tài liệu; tài liệu riêng tư chỉ được đọc bởi chủ sở hữu hoặc quản trị viên tenant; thao tác sửa chỉ dành cho chủ sở hữu hoặc quản trị viên tenant, và tài liệu không bị khóa.

| Tình huống | Có permission tương ứng? | Điều kiện về đối tượng/ngữ cảnh | Quyết định |
| --- | --- | --- | --- |
| An là `editor` ở `T1`, sửa tài liệu mình sở hữu tại `T1` và chưa khóa | Có | Đạt | **ALLOW** |
| An là `editor` ở `T1`, sửa tài liệu do Bình sở hữu ở `T1` | Có | Không phải chủ sở hữu | **DENY** |
| An là `editor` ở `T1`, đọc tài liệu chia sẻ nội bộ tenant `T1` | Có | Đạt | **ALLOW** |
| An là `editor` ở `T1`, đọc tài liệu riêng tư của Bình tại `T1` | Có | Không được chia sẻ cho An | **DENY** |
| An là `editor` ở `T1`, đọc tài liệu tại `T2` | Có | Sai tenant | **DENY** |
| An là `editor` ở `T1`, sửa tài liệu của mình nhưng đang khóa | Có | Tài liệu bị khóa | **DENY** |
| Mai là `viewer` ở `T1`, sửa tài liệu của mình tại `T1` | Không | Dù là chủ sở hữu, thiếu quyền sửa | **DENY** |

Ở đây, permission là **điều kiện cần** của chính sách minh họa nhưng chưa phải điều kiện đủ. Trong những mô hình khác, policy có thể không dùng danh sách permission tĩnh mà suy ra quyền hoàn toàn từ thuộc tính; khi đó authorization vẫn là quá trình đánh giá chính sách trên yêu cầu hiện tại.

```mermaid
flowchart TD
    A[Request: subject + action + resource] --> B[Authentication: xác minh danh tính]
    B --> C[Authorization: đánh giá chính sách]
    P[Permission từ role / ACL / grant] --> C
    R[Thuộc tính đối tượng, owner, tenant] --> C
    K[Ngữ cảnh: trạng thái, thời điểm...] --> C
    C --> D{Có cho phép?}
    D -->|ALLOW| E[Server thực thi hành động]
    D -->|DENY| F[Server từ chối và ghi nhận sự kiện]
```

Trong thực tế, luồng xử lý còn có thể quyết định không tiết lộ tài nguyên có tồn tại hay không. Sơ đồ thể hiện **quyết định nghiệp vụ**, không quy định mọi trường hợp từ chối phải trả cùng một mã HTTP.

## 4. Mô hình quyền: RBAC, ABAC và quyền theo đối tượng

### RBAC: permission gắn với role

Trong **Role-Based Access Control (RBAC)**, hệ thống gán permission cho role rồi gán role cho người dùng. Ví dụ:

| Role | Permission |
| --- | --- |
| `viewer` | `document:read` |
| `editor` | `document:read`, `document:update` |
| `tenant_admin` | `document:read`, `document:update`, `member:manage` |

RBAC dễ hiểu và quản lý khi nhiệm vụ công việc tương đối ổn định. Tuy nhiên, nếu chỉ viết `user.role === 'editor'` thì chưa biết editor có được sửa **tài liệu nào**. Role `tenant_admin` trong ví dụ cũng chỉ có hiệu lực **trong tenant được chỉ định**, không mặc nhiên là quản trị viên toàn hệ thống.

### ABAC: chính sách dựa trên thuộc tính

**Attribute-Based Access Control (ABAC)** xét thuộc tính của chủ thể, hành động, tài nguyên và ngữ cảnh. Ví dụ:

```text
ALLOW document:update WHEN
    subject.active = true
    AND subject.tenantId = resource.tenantId
    AND subject.role IN {editor, tenant_admin}
    AND (resource.ownerId = subject.id OR subject.role = tenant_admin)
    AND resource.locked = false
```

ABAC mô tả các điều kiện động rõ ràng hơn RBAC thuần túy, nhưng cần quản lý chính sách nhất quán và kiểm thử kỹ các trường hợp biên. Hệ thống thực tế thường **kết hợp RBAC và ABAC**: RBAC tạo bộ permission nền; các điều kiện ABAC thu hẹp phạm vi áp dụng.

### Quyền ở cấp đối tượng và tenant

Hai người có cùng role vẫn có thể nhìn thấy các dữ liệu khác nhau. Có thể triển khai bằng **object-level authorization** (kiểm tra trên từng bản ghi), ACL hoặc mối quan hệ sở hữu/thành viên. Với hệ thống đa tenant, `tenantId` là ranh giới phân quyền quan trọng: mọi lần đọc, sửa, xóa hoặc liệt kê dữ liệu cần bảo đảm chủ thể không vượt qua tenant được phép truy cập.

Ví dụ về lỗi **IDOR/BOLA** (Insecure Direct Object Reference / Broken Object Level Authorization): endpoint `GET /documents/DOC-42` chỉ xác thực người dùng rồi trả về tài liệu tìm theo `id`. Kẻ tấn công thay `DOC-42` bằng `DOC-43` và đọc dữ liệu của người khác nếu server bỏ qua kiểm tra tài nguyên. Giao diện ẩn nút hoặc đường dẫn không ngăn được kiểu tấn công này.

## 5. Ví dụ TypeScript: permission kết hợp policy tại server

Ví dụ sau minh họa một hàm quyết định thuần túy, độc lập với giao diện. `role` là role của người dùng **trong tenant hiện tại**, đã được server xác nhận từ nguồn đáng tin cậy. Chính sách sử dụng `deny by default`: chỉ trả về `true` khi mọi điều kiện liên quan đều đạt.

```ts
type Role = "viewer" | "editor" | "tenant_admin";
type Action = "document:read" | "document:update";

type Principal = {
  id: string;
  tenantId: string;
  role: Role;
  active: boolean;
};

type Document = {
  id: string;
  tenantId: string;
  ownerId: string;
  visibility: "private" | "tenant";
  locked: boolean;
};

const rolePermissions: Record<Role, readonly Action[]> = {
  viewer: ["document:read"],
  editor: ["document:read", "document:update"],
  tenant_admin: ["document:read", "document:update"],
};

function authorize(
  subject: Principal | null,
  action: Action,
  resource: Document,
): boolean {
  if (!subject || !subject.active) return false;
  if (!rolePermissions[subject.role]?.includes(action)) return false;
  if (subject.tenantId !== resource.tenantId) return false;

  if (action === "document:read") {
    return (
      resource.visibility === "tenant" ||
      resource.ownerId === subject.id ||
      subject.role === "tenant_admin"
    );
  }

  if (action === "document:update") {
    return (
      !resource.locked &&
      (resource.ownerId === subject.id || subject.role === "tenant_admin")
    );
  }

  return false; // Bất kỳ hành động chưa định nghĩa đều bị từ chối.
}
```

Ví dụ lời gọi:

```ts
const an: Principal = {
  id: "an", tenantId: "T1", role: "editor", active: true,
};

const doc: Document = {
  id: "DOC-42",
  tenantId: "T1",
  ownerId: "binh",
  visibility: "private",
  locked: false,
};

authorize(an, "document:read", doc);   // false: tài liệu riêng tư của Bình
authorize(an, "document:update", doc); // false: An không phải chủ sở hữu
```

Ở ví dụ này, `rolePermissions` trả lời câu hỏi **“role có quyền thực hiện loại hành động này không?”**, còn `authorize` trả lời câu hỏi **“yêu cầu với đối tượng cụ thể này có được thực thi không?”**. Nếu API cho phép nhiều role trên nhiều tenant, server phải xác định membership và role **đúng tenant** trước khi gọi hàm. Các trường `tenantId`, `ownerId`, `locked` phải lấy từ bản ghi đáng tin cậy, không tin giá trị mà client tự khai.

### Gắn kiểm tra vào endpoint

Một endpoint đọc tài liệu có thể tổ chức theo hướng sau (mã giả gần với Express; tên middleware và hàm truy vấn tùy dự án):

```ts
app.get("/documents/:id", requireAuthentication, async (req, res) => {
  const subject = req.auth.principal; // Được xác minh ở phía server

  const document = await repository.findDocument({
    id: req.params.id,
    tenantId: subject.tenantId, // Giới hạn phạm vi truy vấn ngay từ đầu
  });

  if (!document) return res.sendStatus(404);
  if (!authorize(subject, "document:read", document)) {
    return res.sendStatus(403);
  }

  return res.json(toPublicDocument(document));
});
```

Trong ví dụ này, middleware đã xử lý trường hợp **chưa đăng nhập** bằng `401 Unauthorized` trước khi vào handler. `403 Forbidden` biểu thị người dùng đã được xác thực nhưng bị từ chối hành động. `404 Not Found` được dùng khi không tìm thấy tài liệu trong tenant được phép; tùy chính sách chống dò tìm tài nguyên, API có thể trả `404` cho một số trường hợp bị từ chối dù đối tượng tồn tại. Việc chọn mã HTTP không được làm thay đổi **quyết định kiểm tra quyền**.

Đối với hành động ghi, việc kiểm tra quyền và thay đổi tài liệu phải xét **tính đồng thời**: tài liệu có thể bị khóa, chuyển trạng thái hoặc thay đổi tenant/quyền sở hữu giữa lúc đọc và lúc cập nhật. Có thể cần transaction, điều kiện ngay trong câu lệnh cập nhật hoặc cơ chế kiểm soát phiên bản để tránh lỗi **time-of-check to time-of-use (TOCTOU)**.

## 6. Những nhầm lẫn dẫn đến lỗ hổng thực tế

| Nhầm lẫn | Hậu quả | Cách xử lý đúng |
| --- | --- | --- |
| “Đã đăng nhập thì được xem” | Lộ dữ liệu giữa người dùng | Xác thực xong vẫn phải authorization cho từng thao tác. |
| “Có `document:read` thì đọc được mọi ID” | IDOR/BOLA, lộ dữ liệu riêng tư | Kiểm tra chủ sở hữu, quan hệ chia sẻ và phạm vi tài nguyên. |
| “Tenant admin là admin toàn hệ thống” | Truy cập chéo tenant | Gắn role/permission với tenant và kiểm tra ranh giới ở server. |
| “Ẩn nút Sửa là đã chặn sửa” | Người dùng gọi API trực tiếp | Server luôn kiểm tra trước khi thực thi và ghi dữ liệu. |
| “Token đã mang role thì role không thể đổi” | Quyền bị thu hồi nhưng vẫn sử dụng được | Xác định chiến lược hết hạn token, tái kiểm tra quyền và vô hiệu hóa phiên khi cần. |
| “Mặc định cho phép nếu không tìm thấy rule” | Hành động mới vô tình được mở | **Deny by default** và định nghĩa chính sách rõ ràng. |

Trong thiết kế API, hãy đặt điểm thực thi quyền ở **server** tại mọi đường truy cập tới thao tác nhạy cảm: endpoint đơn lẻ, truy vấn danh sách, batch job, tải file, export, và thao tác do dịch vụ khác gọi. Bộ lọc tenant ở câu truy vấn giúp giới hạn phạm vi dữ liệu, nhưng vẫn cần kiểm tra các quy tắc theo đối tượng và hành động. Nếu nhiều endpoint dùng chung logic, nên gom policy vào thành phần có thể tái sử dụng và kiểm thử độc lập để tránh sai lệch giữa các endpoint.

## 7. Quản lý và kiểm toán permission/policy

Permission không phải một chuỗi được hard-code rải rác rồi để nguyên mãi. Khi xây dựng hệ thống, cần xác định:

1. **Nguồn sự thật:** role, permission, thành viên tenant, ACL và trạng thái tài nguyên nằm ở đâu, được ai quản lý.
2. **Phạm vi và vòng đời:** quyền được cấp ở cấp nào, có thời hạn không, khi thay đổi nhiệm vụ hoặc rời tenant thì thu hồi ra sao.
3. **Chính sách có thể giải thích:** vì sao yêu cầu được cho phép/từ chối và phiên bản chính sách nào đã được áp dụng.
4. **Kiểm toán phù hợp:** ghi nhận chủ thể, hành động, định danh tài nguyên, tenant, kết quả, thời điểm và lý do ở mức cần thiết; tránh ghi token, mật khẩu hay dữ liệu nhạy cảm không cần thiết.

Ví dụ bản ghi audit (minh họa):

```json
{
  "subjectId": "an",
  "tenantId": "T1",
  "action": "document:update",
  "resourceId": "DOC-42",
  "decision": "DENY",
  "reason": "NOT_OWNER",
  "policyVersion": "v3"
}
```

Audit giúp điều tra và phát hiện truy cập bất thường, nhưng **không thay thế** việc chặn yêu cầu trái phép tại thời điểm thực thi.

## 8. Kiểm thử: permission đúng chưa đủ, quyết định phải đúng

Đối với hàm `authorize` ở trên, nên xây dựng ít nhất các ca sau:

| Ca kiểm thử | Dữ liệu đầu vào chính | Kết quả mong đợi |
| --- | --- | --- |
| Cho phép cơ bản | `editor`, tài liệu của mình, cùng tenant, chưa khóa | `ALLOW` cho `document:update` |
| Thiếu permission | `viewer` muốn sửa tài liệu của mình | `DENY` |
| Sai tenant | `tenant_admin` của `T2` đọc tài liệu `T1` | `DENY` |
| Sai đối tượng | `editor` đọc tài liệu `private` của người khác | `DENY` |
| Tài liệu chia sẻ | `viewer` đọc tài liệu `tenant` cùng tenant | `ALLOW` |
| Tài liệu bị khóa | `editor` là chủ sở hữu muốn sửa tài liệu `locked=true` | `DENY` |
| Tài khoản vô hiệu | `active=false`, dù là chủ sở hữu | `DENY` |
| Chưa xác thực | `subject=null` | `DENY`; lớp API trả `401` |
| Thay ID trong API | Gọi với ID của bản ghi thuộc người khác/tenant khác | Server không trả dữ liệu trái phép |
| Thu hồi quyền | Đổi role từ `editor` sang `viewer`, cập nhật nguồn quyền có hiệu lực | Yêu cầu sửa tiếp theo bị từ chối |

Ngoài unit test hàm policy, cần có **integration test** gọi API thật để xác nhận rằng middleware, truy vấn dữ liệu và mọi đường xử lý đều áp dụng quyết định. Đặc biệt, thử đổi `id`, `tenantId` hoặc trường `ownerId` trong request; hệ thống không được tin dữ liệu do client tự cung cấp để quyết định quyền sở hữu hay ranh giới tenant.

### Bài tập tự kiểm tra

Một người dùng có role `editor` và permission `document:update`. Tài liệu `A` thuộc tenant của người dùng nhưng do đồng nghiệp sở hữu, tài liệu `B` do người dùng sở hữu nhưng đã khóa, tài liệu `C` do người dùng sở hữu và đang mở. Theo chính sách ví dụ trong bài, họ sửa được tài liệu nào?

**Đáp án:** Chỉ tài liệu `C`. Cả ba yêu cầu đều có cùng permission, nhưng authorization trả kết quả khác nhau vì chủ sở hữu và trạng thái tài nguyên khác nhau.

## 9. Ghi nhớ

- **Permission** mô tả quyền hay khả năng hành động được cấp theo một phạm vi nhất định; có thể được gán qua role, ACL hoặc chính sách.
- **Authorization** là quá trình ra quyết định cho **một yêu cầu cụ thể**, dựa trên chủ thể, hành động, tài nguyên, ngữ cảnh và các quy tắc liên quan.
- **Authentication** chỉ xác minh danh tính; danh tính hợp lệ không đồng nghĩa có quyền truy cập.
- **RBAC** hữu ích để quản lý bộ quyền nền; **ABAC** và kiểm tra theo đối tượng/tenant giúp xác định phạm vi được phép trong thực tế.
- Quyết định phải được thực thi ở **server**, ưu tiên **deny by default**, có kiểm thử cả trường hợp truy cập bị từ chối và có khả năng kiểm toán.
