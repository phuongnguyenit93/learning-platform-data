# User principal — Chủ thể người dùng trong hệ thống phân quyền

## Mục tiêu học tập

Trong chương **Subject và principal** của học phần nền tảng phân quyền, bài này tập trung vào **user principal**: cách một người dùng được biểu diễn, xác minh, gắn ngữ cảnh và đưa vào quyết định cấp quyền. Sau bài học, bạn có thể:

1. Giải thích user principal và phân biệt nó với người dùng ngoài đời thực, tài khoản, phiên đăng nhập, thông tin xác thực, role và service principal.
2. Xây dựng mô hình user principal có định danh ổn định, trạng thái tài khoản và quyền theo phạm vi tenant.
3. Mô tả luồng server lấy user principal từ danh tính đã xác thực, sau đó ra quyết định phân quyền với **principal – action – resource – context**.
4. Sử dụng user principal trong RBAC, ABAC, quyền sở hữu đối tượng và chính sách nhiều tenant mà không tin vào dữ liệu client tự khai.
5. Kiểm thử các lỗi giả mạo user ID, truy cập sai đối tượng (BOLA/IDOR), sai tenant, quyền hết hiệu lực và ủy quyền thay mặt người khác.

## 1. User principal là gì?

**User principal** là biểu diễn của **một chủ thể người dùng** mà ứng dụng hoặc hệ thống phân quyền có thể nhận diện và đánh giá quyền truy cập. Trong một request đã xác thực, user principal thường được liên kết đến một tài khoản người dùng nội bộ thông qua bằng chứng danh tính hợp lệ.

Ví dụ, khi người dùng Mai đăng nhập vào ứng dụng quản lý tài liệu, server xây dựng ngữ cảnh chủ thể có ID nội bộ `usr_105`. Mai gửi yêu cầu đọc tài liệu `doc_801`. Một mô hình quyết định cấp quyền sẽ cần:

| Thành phần | Giá trị ví dụ | Ý nghĩa |
| --- | --- | --- |
| **Principal** | User `usr_105` | Chủ thể đang xin quyền |
| **Action** | `document.read` | Hành động được yêu cầu |
| **Resource** | `doc_801` | Đối tượng cần truy cập |
| **Context** | Tenant `team-a`, thời điểm, mức xác thực | Điều kiện áp dụng cho quyết định |

Một user principal đã được xác thực **không đồng nghĩa** với việc người đó được đọc mọi tài liệu. Việc xác thực trả lời câu hỏi *“Đây là ai?”*; phân quyền trả lời câu hỏi *“Chủ thể này có được thực hiện hành động này trên tài nguyên này, trong ngữ cảnh này không?”*

```text
authenticate(credential) -> verified identity
resolveUserPrincipal(verified identity) -> user principal
authorize(user principal, action, resource, context) -> ALLOW / DENY
```

Đây là ba bước logic. Một framework có thể gộp chúng vào middleware hoặc nhiều dịch vụ, nhưng trách nhiệm của từng bước vẫn cần rõ ràng.

## 2. Phân biệt user principal với các đối tượng liên quan

| Khái niệm | Bản chất | Khác biệt chính |
| --- | --- | --- |
| **Con người** | Cá nhân thực tế sử dụng phần mềm | Một người có thể có nhiều tài khoản ở các hệ thống khác nhau |
| **User account** | Bản ghi tài khoản được lưu trữ, có trạng thái và thuộc tính | Là thực thể quản lý; user principal là đại diện được sử dụng trong ngữ cảnh xét quyền |
| **Identity/subject** | Định danh do nhà cung cấp danh tính gán (ví dụ cặp `iss` và `sub` của OIDC) | Dùng để ánh xạ đến tài khoản hoặc principal; chưa phải toàn bộ chính sách quyền |
| **Credential** | Mật khẩu, passkey, khóa, chứng chỉ hoặc token | Là dữ liệu dùng để chứng minh danh tính hoặc quyền được ủy nhiệm, không phải bản thân user principal |
| **Session** | Một phiên đăng nhập có thời hạn và trạng thái riêng | Có thể bị thu hồi; nhiều session có thể cùng trỏ đến một user principal |
| **User principal** | Đại diện chủ thể người dùng dùng cho quyết định quyền | Có ID và tập thuộc tính/quan hệ đã được xác minh ở thời điểm xử lý |
| **Role/group** | Quan hệ gán quyền, tập quyền hoặc nhóm thành viên | Là dữ liệu chính sách gắn với user principal trong một phạm vi |
| **Service principal** | Danh tính của ứng dụng, dịch vụ hoặc workload | Đại diện máy/dịch vụ, không được coi tự động như một người dùng |

Ví dụ: Một người là quản trị viên của tenant A nhưng chỉ là người xem của tenant B. **User principal vẫn đại diện cho cùng tài khoản người dùng**, trong khi quyền hiệu lực cần được xác định theo tenant mà request đang xử lý. Nếu coi chuỗi `admin` là role toàn cục, ứng dụng có thể vô tình cho phép quản trị ở cả hai tenant.

Trong một số hệ thống, **subject** và **principal** được dùng gần nghĩa. Khi trao đổi thiết kế, nên ghi rõ *authentication subject* (định danh được xác thực) và *authorization principal* (chủ thể được dùng để quyết định quyền) để tránh nhầm lẫn khi các hệ thống phải ánh xạ danh tính.

## 3. Một user principal nên chứa những gì?

Không có một cấu trúc bắt buộc cho mọi hệ thống. Tuy nhiên, nên phân biệt các trường phục vụ nhận diện chủ thể, phạm vi quyền và thông tin phiên.

```json
{
  "kind": "user",
  "principalId": "usr_105",
  "accountStatus": "active",
  "identity": {
    "issuer": "https://identity.example.test",
    "subject": "idp-sub-9283"
  },
  "activeTenantId": "team-a",
  "rolesInActiveTenant": ["document_reader"],
  "authenticationContext": {
    "authenticatedAt": "2026-11-28T09:00:00Z",
    "amr": ["pwd", "mfa"]
  }
}
```

Đây là **một đối tượng nội bộ mang tính minh họa**. Không được chấp nhận JSON tương tự do trình duyệt gửi rồi mặc nhiên tin các giá trị `principalId`, `rolesInActiveTenant` hoặc `accountStatus`.

### 3.1. Định danh ổn định, không dựa vào tên hiển thị

- `principalId`: ID nội bộ ổn định, ví dụ `usr_105`. Phù hợp để tham chiếu trong bảng quyền sở hữu, thành viên tenant và audit.
- `identity.issuer` + `identity.subject`: cặp định danh do nhà cung cấp danh tính phát hành và đã được xác minh. Với OIDC, `sub` có phạm vi ý nghĩa theo issuer; chỉ so sánh `sub` đơn lẻ giữa các issuer khác nhau là không an toàn.
- `email`, `displayName`, `username`: hữu ích cho hiển thị và liên hệ, nhưng có thể thay đổi, trùng hoặc được tái sử dụng; không nên làm khóa phân quyền lâu dài.

Nếu liên kết nhiều nhà cung cấp danh tính với một tài khoản nội bộ, việc liên kết cần quy trình có kiểm chứng. Không tự động hợp nhất hai tài khoản chỉ vì email mà chúng khai báo trùng nhau.

### 3.2. Trạng thái và hiệu lực của tài khoản

User principal cần phản ánh hoặc được kiểm tra với trạng thái người dùng hiện hành: đang hoạt động, bị khóa, bị vô hiệu hóa hay bị xóa. Nếu tài khoản bị khóa sau khi token đã cấp, chính sách cho những API quan trọng phải tính đến **độ mới** của dữ liệu và cơ chế thu hồi quyền.

### 3.3. Vai trò, nhóm và thuộc tính

Ví dụ các thuộc tính hỗ trợ quyết định: `department`, `employmentStatus`, nhóm dự án, vai trò theo tenant, mức xác thực và phạm vi được ủy quyền. Những trường này cần nguồn có thẩm quyền. Dữ liệu trong access token có thể đã cũ; không nên giả định role nhúng trong token luôn phản ánh ngay việc thay đổi quyền ở cơ sở dữ liệu.

**Nguyên tắc tối thiểu hóa dữ liệu:** chỉ đưa vào ngữ cảnh principal các trường cần cho xử lý hiện tại và các chính sách tương ứng. Không sao chép thông tin cá nhân nhạy cảm vào mọi request hoặc log nếu không có mục đích rõ ràng.

## 4. Hình thành user principal ở ranh giới tin cậy

Với API dùng session cookie hoặc access token, server thường thực hiện các bước:

```mermaid
flowchart TD
    A[Request từ client] --> B[Kiểm tra session hoặc access token]
    B -->|Sai hoặc thiếu| U[401 Unauthorized]
    B -->|Hợp lệ| C[Lấy danh tính được xác minh]
    C --> D[Ánh xạ danh tính sang tài khoản nội bộ]
    D --> E[Kiểm tra trạng thái tài khoản]
    E -->|Không hợp lệ| X[Từ chối truy cập]
    E -->|Hợp lệ| F[Xác minh membership và tenant hiện hành]
    F -->|Không được phép| Y[403 Forbidden]
    F -->|Hợp lệ| G[Tạo user principal đáng tin cho request]
    G --> H[Tải resource và đánh giá action/context]
    H -->|DENY| Y
    H -->|ALLOW| I[Thực hiện thao tác]
```

**Khi dùng JWT:** bước kiểm tra phải xác minh chữ ký và thuật toán được chấp nhận, issuer (`iss`), audience (`aud`), thời điểm hết hạn (`exp`) cùng những điều kiện khác phù hợp giao thức. Chỉ giải mã payload JWT bằng Base64 không phải là xác minh token. Cũng cần phân biệt **ID token** dùng để mô tả đăng nhập của client với **access token** được cấp để gọi API; API phải xác thực đúng loại token mà nó được thiết kế để chấp nhận.

**Khi dùng cookie phiên:** kiểm tra phiên còn hiệu lực, được phát hành hợp lệ và gắn với tài khoản đúng; dùng cấu hình bảo vệ cookie và chống CSRF cho request có thay đổi trạng thái khi mô hình xác thực có rủi ro CSRF.

Các giá trị sau từ request **không phải bằng chứng** về user principal hoặc đặc quyền:

```http
POST /api/tenants/team-a/documents/doc_801/share HTTP/1.1
Authorization: Bearer <access-token>
X-User-Id: usr_admin
X-Tenant-Id: team-a
Content-Type: application/json

{"actorId":"usr_admin","role":"owner","targetUserId":"usr_207"}
```

Đường dẫn, header và body có thể chứa dữ liệu nghiệp vụ, nhưng `X-User-Id`, `actorId` và `role` do client tự đặt không được quyết định ai đang thực hiện request. Server phải lấy user principal từ bằng chứng đã được kiểm chứng và các quan hệ quyền phía server. `targetUserId` có thể chỉ người nhận chia sẻ, nhưng vẫn cần kiểm tra người gọi có quyền chia sẻ tài liệu cho người đó.

## 5. User principal trong hệ thống nhiều tenant

Một ứng dụng SaaS có thể cho phép một người dùng tham gia nhiều tổ chức. Nên mô hình hóa **membership** giữa principal và tenant, thay vì gán một role vĩnh viễn cho toàn bộ người dùng.

| principalId | tenantId | role | Trạng thái membership |
| --- | --- | --- | --- |
| `usr_105` | `team-a` | `document_editor` | active |
| `usr_105` | `team-b` | `document_reader` | active |
| `usr_207` | `team-b` | `tenant_admin` | active |

Nếu `usr_105` đổi từ `team-a` sang `team-b`, hệ thống phải kiểm tra có membership đang hoạt động ở `team-b` rồi mới tính quyền của principal trong tenant đó. Không dùng role `document_editor` của `team-a` khi xử lý tài nguyên `team-b`.

**Tenant được chọn** (ví dụ `/tenants/team-b/...` hay `X-Tenant-Id`) chỉ là thông tin đầu vào. **Tenant được phép sử dụng** phải được server xác nhận bằng membership và chính sách. **Tenant thực tế của tài nguyên** phải lấy từ nguồn dữ liệu có thẩm quyền, không đoán theo ID mà client gửi.

Một request được phép thực hiện hành động trên đối tượng cụ thể thường cần đồng thời thỏa:

1. User principal hợp lệ và tài khoản được phép hoạt động.
2. Principal có quyền hoạt động trong tenant tương ứng.
3. Resource thực sự thuộc tenant được xét.
4. Principal được thực hiện **action** trên resource theo RBAC, ABAC hoặc quan hệ cấp đối tượng.
5. Những điều kiện context bổ sung (nếu có) cũng được đáp ứng.

## 6. Áp dụng RBAC, ABAC và quyền cấp đối tượng

**RBAC** (*Role-Based Access Control*) sử dụng role được gán cho user principal theo phạm vi cụ thể. Ví dụ role `document_reader` trong `team-b` cấp quyền `document.read` đối với những tài nguyên mà chính sách xác định là thuộc tenant đó.

**ABAC** (*Attribute-Based Access Control*) dựa trên thuộc tính đáng tin cậy của user principal, tài nguyên, hành động và ngữ cảnh. Ví dụ chỉ cho phép nhân viên thuộc `finance`, đang hoạt động và đã thực hiện MFA xem dữ liệu tài chính nhạy cảm.

**Quyền cấp đối tượng** kiểm tra quan hệ với một tài nguyên riêng lẻ: là người tạo, chủ sở hữu, thành viên dự án hoặc người được chia sẻ. Việc đã đăng nhập hoặc sở hữu một tài liệu không suy ra quyền trên tất cả tài liệu khác.

Ba cơ chế có thể kết hợp. Ví dụ quy tắc đọc tài liệu: chỉ trong cùng tenant, sau đó cho phép nếu user có role `document_reader` hoặc có quan hệ `owner`/`reader` với tài liệu. Một rule khác có thể yêu cầu MFA cho thao tác `document.delete` ngay cả khi user có role phù hợp.

### Ví dụ TypeScript: xây dựng principal và kiểm tra quyền ở server

Ví dụ sau sử dụng hai bước tách biệt: (1) ánh xạ **verified identity** thành user principal trong một tenant hợp lệ; (2) đánh giá quyền trên tài liệu được server tải. Các hàm repository chỉ là giao diện minh họa, không bao gồm logic xác thực chữ ký token.

```ts
type VerifiedIdentity = {
  issuer: string;
  subject: string;
}; // Chỉ được tạo sau bước xác thực token/phiên đáng tin cậy.

type UserAccount = { id: string; status: "active" | "disabled" };
type Membership = {
  tenantId: string;
  role: "document_reader" | "document_editor" | "tenant_admin";
  active: boolean;
};
type UserPrincipal = {
  kind: "user";
  id: string;
  tenantId: string;
  membershipRole: Membership["role"];
};
type Document = {
  id: string;
  tenantId: string;
  ownerId: string;
  sharedReaderIds: string[];
};

interface UserDirectory {
  findByIdentity(identity: VerifiedIdentity): Promise<UserAccount | null>;
  findMembership(userId: string, tenantId: string): Promise<Membership | null>;
}

async function resolveUserPrincipal(
  verified: VerifiedIdentity,
  requestedTenantId: string,
  directory: UserDirectory
): Promise<UserPrincipal | null> {
  const account = await directory.findByIdentity(verified);
  if (!account || account.status !== "active") return null;

  const membership = await directory.findMembership(account.id, requestedTenantId);
  if (!membership || !membership.active) return null;

  return {
    kind: "user",
    id: account.id,
    tenantId: membership.tenantId,
    membershipRole: membership.role,
  };
}

function canReadDocument(principal: UserPrincipal, doc: Document): boolean {
  // Từ chối mặc định. Không cho rule owner vượt qua ranh giới tenant.
  if (principal.tenantId !== doc.tenantId) return false;

  const roleAllowsRead = [
    "document_reader",
    "document_editor",
    "tenant_admin",
  ].includes(principal.membershipRole);
  const isOwner = doc.ownerId === principal.id;
  const hasExplicitShare = doc.sharedReaderIds.includes(principal.id);

  return roleAllowsRead || isOwner || hasExplicitShare;
}
```

Để sử dụng ví dụ này an toàn trong API thực tế, route handler phải kiểm tra session/token trước khi tạo `VerifiedIdentity`, chỉ lấy tenant do client chọn làm **đề nghị phạm vi**, tải `Document` từ cơ sở dữ liệu và gọi `canReadDocument` trước khi trả dữ liệu. Với endpoint liệt kê tài liệu, truy vấn dữ liệu cần giới hạn theo tenant và quyền liên quan. Với thao tác ghi, nên đặt kiểm tra quyền gần điểm cập nhật dữ liệu, quản lý đồng thời để tránh thay đổi quyền/tài nguyên giữa lúc kiểm tra và lúc ghi (*time-of-check to time-of-use*).

**Phạm vi của chính sách minh họa:** role `document_reader` được phép đọc mọi tài liệu trong tenant. Nếu yêu cầu nghiệp vụ chỉ cho đọc tài liệu được chia sẻ, phải sửa rule để role này không tự động mở toàn tenant. Không nên sao chép ví dụ vào sản phẩm mà chưa định nghĩa ma trận quyền rõ ràng.

## 7. User principal và quyền thay mặt người khác

Trong request thông thường, **actor** (bên thực sự gọi) và **effective principal** (chủ thể có quyền được sử dụng để đánh giá) thường cùng là một user. Nhưng chúng có thể khác nhau khi dịch vụ trung gian hành động thay mặt người dùng hoặc khi quản trị viên được phép hỗ trợ bằng tính năng giả lập người dùng.

Ví dụ một dịch vụ xuất báo cáo gọi API thay mặt `usr_105`:

```json
{
  "actorPrincipalId": "service:report-exporter",
  "effectiveUserPrincipalId": "usr_105",
  "tenantId": "team-b",
  "delegatedScopes": ["report.read"]
}
```

Đây là ngữ cảnh **sau khi server đã kiểm chứng ủy quyền**, không phải một body mà bất kỳ client nào cũng được tự gửi để nhận quyền. Phải kiểm tra dịch vụ được phép sử dụng ủy quyền, user còn được phép đọc báo cáo, tenant hợp lệ và scope được cấp chỉ cho hành động `report.read`. Dịch vụ không được tự động có quyền `report.delete` chỉ vì người dùng có quyền đó. Giữ lại actor và effective user principal để audit truy vết được hành động thực tế.

Nếu tính năng *impersonation* cho phép nhân viên hỗ trợ xem hệ thống theo quyền người dùng, cần giới hạn người được thực hiện, lý do, thời hạn, đối tượng, hành động và nhật ký. Không ghi đè hoàn toàn dấu vết actor thật bằng ID của người được giả lập.

## 8. Các lỗi truy cập phổ biến liên quan đến user principal

| Lỗi | Ví dụ | Cách phòng tránh |
| --- | --- | --- |
| Giả mạo ID người dùng | Thay `X-User-Id: usr_105` thành `usr_1` | Không tin user ID do client tự khai; lấy principal từ bằng chứng server đã xác thực |
| Tin role tự gửi | Body có `"role":"admin"` | Gắn role từ nguồn chính sách có thẩm quyền trong phạm vi tenant |
| Dùng ID token như access token | API nhận ID token cấp cho client khác | Xác minh loại token được hỗ trợ, audience, issuer và các điều kiện phù hợp |
| Sai tenant | Admin ở `team-a` truy cập tài liệu `team-b` | Kiểm tra membership và tenant thực của tài nguyên |
| BOLA/IDOR | Đổi `/documents/doc_801` sang `/documents/doc_802` để đọc của người khác | Kiểm tra quyền trên từng đối tượng, không dựa vào việc đã đăng nhập |
| Quyền cũ còn hiệu lực | Role bị thu hồi nhưng session/token vẫn mang claim cũ | Áp dụng chính sách làm mới/thu hồi phù hợp với độ nhạy nghiệp vụ |
| Bỏ qua trạng thái tài khoản | Tài khoản disabled vẫn gọi API được | Kiểm tra account và session/token theo chính sách hiện hành |
| Nhầm actor và user được đại diện | Dịch vụ ghi audit như thể người dùng trực tiếp gọi | Ghi đầy đủ actor, effective principal, scope ủy quyền và nguồn quyết định |

**Fail closed** nghĩa là từ chối khi thiếu bằng chứng hoặc thuộc tính cần thiết để cho phép. **Deny by default** nghĩa là nếu không có rule `ALLOW` rõ ràng thì yêu cầu bị từ chối. Đối với API, trả `401 Unauthorized` khi request chưa được xác thực hợp lệ; sau khi đã xác thực, trường hợp không đủ quyền thường trả `403 Forbidden`. Có thể trả `404 Not Found` để che giấu sự tồn tại của tài nguyên theo chính sách nhất quán và không tiết lộ nội dung nhạy cảm.

## 9. Audit và kiểm thử

Một bản ghi audit cho kiểm tra quyền nên lưu tối thiểu những dữ liệu cần truy vết: thời điểm, request/correlation ID, principal ID, actor thực tế nếu khác, tenant, action, resource type/ID, quyết định `ALLOW`/`DENY` và mã chính sách hoặc phiên bản chính sách khi phù hợp. Tránh ghi nguyên token, cookie, mật khẩu hoặc dữ liệu cá nhân không cần thiết.

Để kiểm thử, hãy chuẩn bị ít nhất **hai user, hai tenant, hai tài liệu**, với membership và quan hệ sở hữu khác nhau. Những tình huống sau cần kiểm tra ở **backend**:

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Request không có session/token hợp lệ | Không hình thành authenticated user principal; từ chối |
| User có role đúng trong tenant và tài liệu thuộc tenant đó | `ALLOW` nếu thỏa mọi điều kiện liên quan |
| Cùng user gọi tài liệu ở tenant khác | `DENY` |
| User đổi resource ID sang tài liệu của người khác mà không có quyền | `DENY` |
| User tự thay `actorId`, `userId`, `role` hoặc `X-Tenant-Id` | Không được tự tăng quyền |
| User bị khóa hoặc bị thu hồi membership | Yêu cầu bị từ chối theo chính sách hiệu lực/thu hồi đã định |
| User được cấp `document.read`, gọi `document.delete` | `DENY` trừ khi có quyền xóa độc lập |
| Dịch vụ chỉ được ủy quyền đọc lại gửi yêu cầu xóa | `DENY`; audit vẫn nhận diện actor dịch vụ và user được đại diện |

Kiểm thử thêm các đường truy cập ít thấy: lấy danh sách, tải file đính kèm, xem bản xem trước, xuất báo cáo, truy vấn GraphQL, tác vụ bất đồng bộ và endpoint nội bộ. Quyền trên trang giao diện chỉ là trải nghiệm hiển thị; bảo vệ thực chất phải ở server hoặc tầng thực thi đáng tin cậy.

## 10. Bài tập tình huống: một người dùng, hai vai trò

**Bối cảnh:** Huy có user principal nội bộ `usr_300`. Huy là `document_editor` tại tenant `alpha` và `document_reader` tại tenant `beta`. Tài liệu `doc_alpha_7` thuộc `alpha`, tài liệu `doc_beta_9` thuộc `beta`. Chính sách cho phép editor đọc/sửa tài liệu của tenant mình, reader chỉ đọc. API được bảo vệ bằng access token đã xác thực.

**Yêu cầu:**

1. Huy gửi `PATCH /tenants/alpha/documents/doc_alpha_7`. Kết quả kỳ vọng là gì?
2. Huy gửi `PATCH /tenants/beta/documents/doc_beta_9`. Role `document_editor` ở `alpha` có giúp yêu cầu được phép không?
3. Huy gửi `GET /tenants/alpha/documents/doc_beta_9`. Dù Huy là thành viên cả hai tenant, server nên quyết định ra sao?
4. Huy gửi `X-User-Id: usr_1` và `role: tenant_admin` trong request. Server nên lấy ID và role hiệu lực từ đâu?
5. Quản trị viên thu hồi membership của Huy ở `beta` sau khi access token được phát hành. Hệ thống cần cân nhắc điều gì?

**Gợi ý giải:**

1. `ALLOW` nếu tài khoản, membership, tài nguyên và các điều kiện phụ vẫn hợp lệ; `document_editor` ở `alpha` có quyền cập nhật tài liệu `alpha` theo chính sách đề bài.
2. `DENY`: quyền editor ở `alpha` không có hiệu lực trong `beta`, nơi Huy chỉ là reader.
3. `DENY`: tenant trên request không khớp tenant thực của `doc_beta_9`. Không được tự lách qua ranh giới tenant bằng ID tài liệu.
4. Từ định danh đã xác thực và nguồn quyền phía server; bỏ qua các giá trị client tự khai như bằng chứng về user principal và đặc quyền.
5. Chính sách cần quy định thời điểm thu hồi có hiệu lực và cơ chế kiểm tra lại membership hoặc vô hiệu hóa phiên/token/cached permissions cho phù hợp. Không giả định token còn hạn thì quyền phải tiếp tục tồn tại.

## Tổng kết

**User principal là chủ thể người dùng được hệ thống nhận diện để xét quyền**, có định danh ổn định và những quan hệ, thuộc tính đáng tin cậy ở thời điểm thực hiện request. Việc người dùng đăng nhập thành công chỉ mở đầu quá trình kiểm tra: server vẫn phải xét **action**, **resource**, **tenant** và **context**. Mô hình an toàn giữ tách biệt danh tính với quyền, phân phạm vi role theo tenant, kiểm tra quyền cấp đối tượng, kiểm soát việc ủy quyền thay mặt và lưu audit đủ để truy vết hành động.
