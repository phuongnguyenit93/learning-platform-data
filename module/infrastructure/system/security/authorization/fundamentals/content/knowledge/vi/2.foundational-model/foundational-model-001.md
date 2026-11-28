# Subject — Chủ thể trong quyết định phân quyền

Trong học phần **SECURITY_AUTHORIZATION_FUNDAMENTALS**, mọi quyết định cấp quyền đều bắt đầu từ câu hỏi: **ai hoặc thực thể nào đang yêu cầu thực hiện một hành động?** Thực thể đó được gọi là **subject** (chủ thể). Hiểu đúng subject giúp phân biệt xác thực với phân quyền, đồng thời xây dựng chính sách RBAC, ABAC, quyền theo từng đối tượng và ranh giới tenant an toàn.

## 1. Subject là gì?

**Subject** là thực thể mà hệ thống đánh giá quyền khi xử lý một yêu cầu truy cập. Subject có thể là người dùng, tài khoản dịch vụ, một tiến trình hoặc một thực thể được ủy quyền. Subject không nhất thiết là người trực tiếp nhấn nút trên giao diện.

Một yêu cầu phân quyền thường được mô hình hóa bằng bốn thành phần:

```text
Decision = evaluate(subject, action, resource, context)
```

| Thành phần | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Subject** (chủ thể) | Ai đang yêu cầu quyền? | Người dùng `usr_42`, dịch vụ `svc_export` |
| **Action** (hành động) | Muốn làm gì? | `document:read`, `document:update`, `invoice:approve` |
| **Resource** (tài nguyên) | Trên đối tượng nào? | Tài liệu `doc_17` thuộc tenant `org_a` |
| **Context** (ngữ cảnh) | Điều kiện nào liên quan? | Tenant đang hoạt động, thời điểm, môi trường, mức rủi ro |

Ví dụ: người dùng `usr_42` muốn sửa tài liệu `doc_17`. Câu hỏi phân quyền không chỉ là “`usr_42` đã đăng nhập chưa?”, mà là “chủ thể này có được phép **sửa chính tài liệu đó**, trong **tenant tương ứng**, ở **trạng thái hiện tại** hay không?”.

> **Nguyên tắc:** Một danh tính hợp lệ chưa tự động có quyền truy cập. Xác thực xác minh danh tính; phân quyền quyết định danh tính đó có thể thực hiện hành động cụ thể trên tài nguyên cụ thể hay không.

## 2. Phân biệt subject với các khái niệm dễ nhầm

| Khái niệm | Ý nghĩa | Quan hệ với subject |
| --- | --- | --- |
| **Identity** (danh tính) | Định danh của thực thể, chẳng hạn `usr_42` | Là một phần dữ liệu dùng để nhận diện subject |
| **Principal** | Danh tính đã được hệ thống xác thực trong một ngữ cảnh bảo mật | Thường là đầu vào đáng tin cậy để dựng subject; thuật ngữ có thể được dùng gần nghĩa với subject tùy nền tảng |
| **Session / token** | Bằng chứng hoặc phiên xác thực của một lần truy cập | Mang/đại diện cho danh tính và một số claim; không tự định nghĩa toàn bộ quyền hiệu lực |
| **Role** (vai trò) | Tập quyền được gán theo chính sách, ví dụ `editor` | Là **thuộc tính hoặc quan hệ** của subject, thường có phạm vi tenant/dự án |
| **Owner** (chủ sở hữu) | Chủ thể có quan hệ sở hữu với một tài nguyên | Chỉ có ý nghĩa khi xét cùng resource, không đồng nghĩa với mọi subject |
| **Actor** (tác nhân thực hiện) | Thực thể thực sự gửi/thực thi thao tác, đặc biệt trong kịch bản ủy quyền | Có thể khác subject hưởng quyền; cần ghi nhận rõ cả hai |

Giả sử Alice đã đăng nhập thành công và có role `editor` trong tenant A. Hệ thống **vẫn phải** kiểm tra Alice có quyền sửa `doc_17` hay không: tài liệu có thuộc tenant A không, Alice có phải chủ sở hữu không, tài liệu có đang bị khóa không. Chỉ kiểm tra `loggedIn === true` hoặc `role === 'editor'` là chưa đủ.

**Lưu ý về định danh:** Claim `sub` trong JWT thường xác định một subject trong phạm vi bên phát hành token (`iss`). Nếu sử dụng nhiều nhà cung cấp danh tính, cần ánh xạ cặp `(issuer, subjectId)` sang định danh nội bộ; không mặc định hai token có cùng chuỗi `sub` là cùng một người.

## 3. Những loại subject thường gặp

| Loại subject | Ví dụ | Điểm cần kiểm tra |
| --- | --- | --- |
| **Người dùng** | Nhân viên, khách hàng, quản trị viên tenant | Tài khoản còn hoạt động, tư cách thành viên, vai trò và quyền theo đối tượng |
| **Service / workload** | Worker xuất báo cáo, API tích hợp | Danh tính máy, phạm vi quyền tối thiểu, tenant được phép hoạt động |
| **Subject được ủy quyền** | Dịch vụ xử lý thay một người dùng | Ai cấp quyền, quyền được ủy quyền, thời hạn, actor thực thi |
| **Anonymous / guest** | Khách chưa đăng nhập xem trang công khai | Chỉ được truy cập nếu chính sách cho phép rõ ràng; mặc định từ chối tài nguyên bảo vệ |

Một tài khoản dịch vụ không nên mặc nhiên kế thừa quyền của người quản trị đã triển khai dịch vụ. Tương tự, khi hệ thống hỗ trợ “đăng nhập thay” hoặc nhân viên hỗ trợ thao tác giúp khách hàng, cần xác định và kiểm tra **ai đang hành động** và **đang hành động nhân danh ai**. Đây là hai thông tin phục vụ quyết định quyền và kiểm toán, không nên gộp thành một ID gây mất dấu vết.

## 4. Subject cần chứa những dữ liệu gì?

Không có một cấu trúc subject bắt buộc cho mọi hệ thống. Một mô hình thường cần các nhóm thông tin sau:

1. **Định danh ổn định:** `subjectId`, `kind` (user/service), và thông tin ánh xạ với nhà cung cấp danh tính nếu cần.
2. **Trạng thái hiệu lực:** tài khoản còn hoạt động, có bị khóa/thu hồi hay không, phiên có đáp ứng yêu cầu xác thực bổ sung hay không.
3. **Quan hệ thành viên có phạm vi:** chủ thể thuộc tenant, nhóm, dự án nào; quan hệ đó đang hoạt động hay đã hết hạn.
4. **Thuộc tính phục vụ chính sách:** role, phòng ban, cấp độ truy cập, loại tài khoản hoặc các thuộc tính đã được kiểm chứng khác.
5. **Thông tin ủy quyền:** actor, đối tượng được đại diện, quyền được giao, giới hạn thời gian và nguồn cấp quyền khi có delegation.

Ví dụ minh họa một user thuộc **hai tenant với hai vai trò khác nhau**:

```json
{
  "kind": "user",
  "id": "usr_42",
  "memberships": [
    { "tenantId": "org_a", "role": "editor", "active": true },
    { "tenantId": "org_b", "role": "viewer", "active": true }
  ]
}
```

Không thể kết luận `usr_42` là `editor` trên mọi tenant. Role có thể chỉ hiệu lực trong `org_a`; cùng người đó có thể chỉ đọc trong `org_b` và không có quyền gì trong `org_c`.

### Nguồn gốc và độ tin cậy của thuộc tính

- **Có thể tin sau khi xác minh:** định danh do middleware xác thực gắn vào yêu cầu sau khi kiểm tra chữ ký token, issuer, audience, thời hạn và các ràng buộc liên quan; trạng thái membership/role lấy từ nguồn được server quản lý.
- **Không tự động đáng tin:** `userId`, `role`, `tenantId`, `isAdmin` do client gửi trong JSON, query string hoặc header tùy ý. Client có thể đề nghị tenant muốn làm việc, nhưng server phải kiểm tra quyền trong tenant đó.
- **Dữ liệu có thể trở nên cũ:** claim role trong token vẫn có thể hợp lệ về mặt chữ ký dù role đã bị thu hồi. Đối với quyền nhạy cảm, cần cơ chế cập nhật/thu hồi, phiên ngắn hoặc tra cứu quan hệ hiệu lực từ nguồn có thẩm quyền.

Tối thiểu hóa dữ liệu trong subject: chỉ nạp những thuộc tính cần cho quyết định hiện tại; tránh đưa thông tin nhạy cảm không liên quan vào token, log hoặc chính sách.

## 5. Subject đi vào luồng xử lý ở đâu?

```mermaid
flowchart TD
    A[Client gửi yêu cầu] --> B[Xác thực tại server]
    B -->|Không hợp lệ| X[401 Unauthorized]
    B -->|Hợp lệ| C[Xác định principal]
    C --> D[Nạp thuộc tính và membership đáng tin cậy]
    D --> E[Tạo subject cho yêu cầu]
    E --> F[Nạp resource từ nguồn dữ liệu server]
    F --> G{Đánh giá policy: subject, action, resource, context}
    G -->|Deny| H[403 Forbidden hoặc phản hồi che giấu tài nguyên]
    G -->|Allow| I[Thực thi thao tác]
    H --> J[Ghi nhận quyết định cần kiểm toán]
    I --> J
```

Trong thực tế, một số hệ thống nạp subject bằng claim đã xác minh, một số truy vấn lại cơ sở dữ liệu hoặc dịch vụ phân quyền. Điều cốt lõi là **điểm thực thi quyền nằm ở server** và kiểm tra quyền diễn ra trên tài nguyên thực tế được truy xuất, ngay trước thao tác cần bảo vệ. Giao diện ẩn nút “Sửa” chỉ cải thiện trải nghiệm, không thay thế kiểm tra ở API.

Phân biệt kết quả HTTP: `401` thường cho biết chưa có thông tin xác thực hợp lệ; `403` cho biết đã xác thực nhưng không đủ quyền. Với tài nguyên cần tránh tiết lộ sự tồn tại, hệ thống có thể chủ đích trả `404` theo chính sách nhất quán.

## 6. Subject được dùng trong RBAC, ABAC và quyền theo đối tượng

### RBAC — quyền từ vai trò của subject

Trong **Role-Based Access Control**, subject có thể được gán vai trò như `viewer`, `editor`, `tenant_admin`. Policy ánh xạ vai trò sang hành động được phép. Trong hệ thống nhiều tenant, việc gán vai trò thường có dạng:

```text
(subjectId, tenantId, role)
```

Ví dụ `editor` có quyền tạo và sửa một số tài liệu của tenant A; `viewer` chỉ đọc. Phải kiểm tra vai trò **trong tenant của tài liệu**, không lấy role bất kỳ của subject.

### ABAC — quyền từ thuộc tính của subject và những yếu tố khác

Trong **Attribute-Based Access Control**, quyết định có thể dựa trên thuộc tính của cả subject, resource và context:

```text
allow read when
    subject.department == resource.department
    and subject.clearance >= resource.requiredClearance
    and subject.membership(resource.tenantId).active
```

Ở đây `department` và `clearance` phải được cấp/quản lý bởi nguồn có thẩm quyền; giá trị do client tự khai không tạo ra quyền. Context, chẳng hạn yêu cầu xác thực đa yếu tố cho thao tác nhạy cảm, phải được server đánh giá tương tự.

### Quyền theo đối tượng — subject có quan hệ gì với resource?

Ngay cả khi hai người đều là `editor` trong một tenant, chính sách có thể quy định chỉ **người tạo tài liệu** hoặc thành viên được chia sẻ mới có quyền sửa tài liệu đó. Khi đó cần kiểm tra `document.ownerId === subject.id` hoặc quan hệ chia sẻ được lưu ở server. Đây là lý do một subject không có tập quyền cố định áp dụng cho mọi resource.

## 7. Ví dụ xuyên suốt: sửa tài liệu trong SaaS nhiều tenant

Giả sử hệ thống quản lý tài liệu có các quy tắc:

- Subject phải là **người dùng đã xác thực** và có membership đang hoạt động trong tenant của tài liệu.
- `tenant_admin` được sửa mọi tài liệu **chưa lưu trữ** trong tenant của mình.
- `editor` chỉ sửa tài liệu **do chính họ sở hữu** và chưa lưu trữ.
- `viewer` không có quyền sửa; tài liệu đã lưu trữ (`archived`) không ai được sửa qua hành động này.
- Từ chối nếu không khớp điều kiện nào; service account cần một policy riêng nếu sản phẩm cho phép tự động sửa tài liệu.

### Bảng tình huống

| Subject | Resource / ngữ cảnh | Kết quả | Vì sao? |
| --- | --- | --- | --- |
| `usr_42`, `editor` tại `org_a` | Tài liệu thuộc `org_a`, chủ sở hữu `usr_42`, chưa lưu trữ | **Allow** | Có membership và là chủ sở hữu |
| `usr_42`, `editor` tại `org_a` | Tài liệu thuộc `org_a`, chủ sở hữu `usr_99` | **Deny** | Vai trò `editor` không cho sửa tài liệu người khác |
| `usr_42`, `viewer` tại `org_b` | Tài liệu thuộc `org_b` | **Deny** | `viewer` không được sửa |
| `usr_42`, `editor` tại `org_a` | Tài liệu thuộc `org_c` | **Deny** | Không có membership tại `org_c` |
| `usr_77`, `tenant_admin` tại `org_a` | Tài liệu `org_a` đã lưu trữ | **Deny** | Quy tắc trạng thái tài liệu áp dụng cả cho admin |

### Cài đặt policy thuần bằng TypeScript

Hàm dưới đây nhận **subject đã được server dựng từ dữ liệu đáng tin**, cùng resource được tải từ cơ sở dữ liệu. Hàm không tự xác thực token hoặc tin dữ liệu client.

```ts
type Role = "viewer" | "editor" | "tenant_admin";

type Membership = {
  tenantId: string;
  role: Role;
  active: boolean;
};

type UserSubject = {
  kind: "user";
  id: string;
  memberships: readonly Membership[];
};

type Document = {
  id: string;
  tenantId: string;
  ownerId: string;
  archived: boolean;
};

type Decision =
  | { allow: true; reason: "tenant_admin" | "owner_editor" }
  | {
      allow: false;
      reason: "archived" | "no_membership" | "insufficient_permission";
    };

function canUpdateDocument(subject: UserSubject, doc: Document): Decision {
  if (doc.archived) return { allow: false, reason: "archived" };

  // Lấy vai trò trong tenant của chính tài liệu, không dùng role toàn cục.
  const membership = subject.memberships.find(
    (m) => m.tenantId === doc.tenantId && m.active
  );
  if (!membership) return { allow: false, reason: "no_membership" };

  if (membership.role === "tenant_admin") {
    return { allow: true, reason: "tenant_admin" };
  }
  if (membership.role === "editor" && doc.ownerId === subject.id) {
    return { allow: true, reason: "owner_editor" };
  }

  return { allow: false, reason: "insufficient_permission" };
}
```

**Giả định của ví dụ:** mỗi user chỉ có một membership hiệu lực trong một tenant. Nếu mô hình cho phép nhiều vai trò, cần quy tắc gộp quyền và xử lý deny rõ ràng; không nên lấy tùy tiện vai trò đầu tiên. Với service subject, phải định nghĩa riêng quyền và phạm vi dịch vụ thay vì ép vào `UserSubject`.

Tại API, thứ tự xử lý nên là: xác thực request → xây subject từ principal/membership phía server → tìm tài liệu theo ID → chạy `canUpdateDocument` → chỉ khi `allow` mới cập nhật. Các trường `ownerId`, `tenantId`, `archived` dùng ra quyết định phải là dữ liệu tài nguyên do server quản lý. Với thao tác có thay đổi quyền/sở hữu đồng thời, kiểm tra và cập nhật nên có biện pháp nhất quán phù hợp (chẳng hạn transaction hoặc điều kiện cập nhật trong cơ sở dữ liệu) để tránh quyết định dựa trên trạng thái đã thay đổi.

## 8. Những lỗ hổng liên quan đến subject

| Cách làm thiếu an toàn | Hệ quả | Cách xử lý |
| --- | --- | --- |
| Lấy `subject.id` từ `req.body.userId` | Người gọi đổi ID thành người khác | Lấy principal từ cơ chế xác thực phía server |
| Tin `req.body.role = "tenant_admin"` | Leo thang đặc quyền | Tra cứu role/assignment hiệu lực từ nguồn có thẩm quyền |
| Chỉ kiểm tra “đã đăng nhập” | Truy cập trái phép tài nguyên người khác (IDOR/BOLA) | Kiểm tra bộ bốn subject–action–resource–context cho từng request |
| Xem role là toàn cục dù cấp theo tenant | Quyền ở tenant A bị dùng sang tenant B | Luôn ràng buộc role và membership với tenant của resource |
| Tin role trong token dài hạn sau khi bị thu hồi | Tiếp tục dùng quyền cũ | Có chiến lược phiên/token, thu hồi và làm mới quyền phù hợp độ nhạy |
| Cho dịch vụ kế thừa toàn quyền của người gọi | Dịch vụ có quyền rộng ngoài mục đích | Cấp scope tối thiểu; định nghĩa actor/delegation rõ ràng |
| Chỉ ẩn nút trên giao diện | Gọi thẳng API vẫn thao tác được | Enforce ở API/service và kiểm soát truy cập dữ liệu |

## 9. Kiểm toán và kiểm thử quyết định theo subject

Một bản ghi kiểm toán hữu ích thường có `actorId` (nếu khác), `subjectId`, `action`, `resourceId`, `tenantId`, thời điểm, quyết định allow/deny và mã lý do. Không ghi nguyên token, mật khẩu hay dữ liệu cá nhân không cần thiết. Khi subject thao tác thay người khác, lưu cả chuỗi ủy quyền cần thiết để truy vết.

Để kiểm tra policy ví dụ ở trên, nên bao phủ ít nhất các trường hợp: subject chưa xác thực; membership không tồn tại hoặc ngừng hoạt động; `viewer` đòi sửa; `editor` sửa tài liệu của người khác; `editor` sửa tài liệu của chính mình; `tenant_admin` trong đúng tenant; `tenant_admin` từ tenant khác; tài liệu `archived`; client sửa `userId`/`role` trong payload; quyền bị thu hồi sau khi đăng nhập. Đặc biệt, thực hiện thử đổi **ID tài liệu** sang đối tượng khác để phát hiện IDOR/BOLA.

Các trường hợp kiểm thử không chỉ chứng minh “ai được phép” mà còn phải chứng minh **ai chắc chắn bị từ chối**. Mặc định từ chối khi thiếu thông tin, subject không rõ ràng hoặc chính sách không khớp.

## 10. Những nguyên tắc cần ghi nhớ

**Subject trả lời “ai yêu cầu quyền?”; subject không tự quyết định “được làm gì?”.** Quyền thực tế xuất hiện khi policy kết hợp subject với hành động, tài nguyên và ngữ cảnh. Định danh được xác thực là điểm khởi đầu; vai trò, thuộc tính và quan hệ của subject phải có nguồn đáng tin, đúng phạm vi và còn hiệu lực.

Trong hệ thống nhiều tenant, hãy luôn đánh giá membership và role trong **tenant của resource**. Với quyền theo đối tượng, kiểm tra quan hệ giữa **subject và chính resource đang truy cập**. Hãy thực thi quyết định ở server, dùng nguyên tắc cấp quyền tối thiểu và mặc định từ chối, đồng thời lưu dấu vết kiểm toán đủ để giải thích một quyết định allow/deny.
