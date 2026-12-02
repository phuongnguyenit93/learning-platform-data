# Authenticated subject: chủ thể đã được xác thực trong quyết định phân quyền

Trong một hệ thống nhiều người dùng, các tài nguyên cần đăng nhập chỉ có thể được cấp quyền đúng khi hệ thống xác định được **ai đang thực hiện yêu cầu**. Sau khi hệ thống xác minh được danh tính của người dùng hoặc dịch vụ, thực thể đó được xem là một **authenticated subject** (chủ thể đã được xác thực). Đây là đầu vào quan trọng để kiểm tra quyền theo role, thuộc tính, quan hệ sở hữu và ranh giới tenant.

Điểm cần phân biệt ngay từ đầu: **được xác thực không có nghĩa là được cấp quyền**. Một người dùng đăng nhập thành công có thể vẫn không được đọc tài liệu của đồng nghiệp; một dịch vụ có token hợp lệ cũng không mặc nhiên được phép truy cập dữ liệu của mọi tenant. Hệ thống phải đưa danh tính đã xác minh vào **quyết định authorization cho từng hành động và tài nguyên cụ thể**.

Bài học **Authenticated subject** thuộc chương **Subject và principal** của module `SECURITY_AUTHORIZATION_FUNDAMENTALS`. Nội dung đặt nền cho mô hình **subject – action – resource – context**, liên hệ với RBAC, ABAC, quyền cấp đối tượng, quyền theo tenant, thực thi phía server, chính sách, kiểm toán và kiểm thử các lỗ hổng truy cập.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích **subject**, **authenticated subject**, **principal** và sự khác nhau giữa authentication với authorization.
2. Mô tả cách server tạo ngữ cảnh danh tính đáng tin cậy từ phiên đăng nhập hoặc token đã kiểm chứng.
3. Phân biệt thuộc tính danh tính, role, permission, tenant membership và quyền với **từng đối tượng**.
4. Thiết kế kiểm tra quyền trên server dựa trên authenticated subject; tránh tin các trường người dùng có thể tự khai.
5. Xây dựng ca kiểm thử cho danh tính không hợp lệ, quyền bị thu hồi, IDOR/BOLA và truy cập xuyên tenant.

## 2. Subject, authenticated subject và principal là gì?

### 2.1. Subject: bên đang yêu cầu hành động

**Subject** là một thực thể muốn thực hiện hành động với tài nguyên. Tùy hệ thống, subject có thể là:

- **Người dùng:** nhân viên, khách hàng, quản trị viên tenant.
- **Dịch vụ/máy:** API backend, worker, tài khoản dịch vụ, tác vụ tự động.
- **Chủ thể chưa xác thực (anonymous):** khách truy cập trang công khai chưa đăng nhập.

Vì vậy, mọi authenticated subject đều là subject, nhưng **không phải mọi subject đều đã được xác thực**. Một endpoint công khai có thể cố ý cho phép anonymous subject đọc thông tin công khai; một endpoint quản trị thường đòi hỏi danh tính đã xác thực và đủ điều kiện cấp quyền.

### 2.2. Authenticated subject: danh tính đã được chứng minh cho yêu cầu

Một subject trở thành **authenticated subject** khi cơ chế authentication của hệ thống kiểm chứng được bằng chứng danh tính phù hợp, chẳng hạn:

- Phiên đăng nhập còn hợp lệ trong kho session phía server.
- Access token đã được xác minh chữ ký, bên phát hành, đối tượng sử dụng, thời hạn và các ràng buộc bắt buộc.
- Chứng chỉ mTLS của workload đã được kiểm tra và ánh xạ tới một danh tính dịch vụ được tin cậy.

Sau khi xác minh, server có thể biểu diễn danh tính bằng một đối tượng nội bộ chứa `subjectId`, nguồn danh tính, loại chủ thể, định danh phiên và các thuộc tính được xác nhận. **Đây là kết quả của bước xác thực**, không phải dữ liệu có thể nhận nguyên vẹn từ request body.

### 2.3. Principal: biểu diễn danh tính mà code sử dụng

Trong nhiều framework, **principal** là đối tượng hoặc ngữ cảnh đại diện cho chủ thể mà hệ thống đang xử lý. Một principal đã xác thực thường chứa danh tính và các claim đã qua kiểm chứng; một số framework cũng hỗ trợ principal ẩn danh. Vì vậy, hai thuật ngữ **authenticated subject** và **authenticated principal** thường gần nhau về cách sử dụng, nhưng không nên mặc định rằng *mọi* principal đều đã đăng nhập.

Ví dụ về principal đã được server tạo:

```json
{
  "kind": "user",
  "localUserId": "usr_1024",
  "issuer": "https://identity.example.org",
  "issuerSubject": "idp-user-729",
  "sessionId": "sess_abc",
  "authenticationMethods": ["password", "mfa"],
  "authenticatedAt": "2026-11-28T02:00:00Z"
}
```

Đối tượng trên là **ví dụ cấu trúc nội bộ**, không phải định dạng chuẩn chung cho mọi hệ thống. Các trường chỉ đáng tin khi được server dựng từ nguồn đã xác minh. Những thông tin như role, tenant membership và quyền có thể được bổ sung sau khi truy vấn nguồn phân quyền hiện hành; chúng không mặc nhiên được bảo đảm chỉ vì principal tồn tại.

| Thuật ngữ | Câu hỏi chính | Ví dụ |
| --- | --- | --- |
| **Subject** | Ai hoặc thực thể nào muốn hành động? | Người dùng An, dịch vụ báo cáo, khách ẩn danh |
| **Authentication** | Bằng chứng danh tính có hợp lệ không? | Kiểm tra phiên hoặc token |
| **Authenticated subject** | Danh tính nào đã được xác minh? | `usr_1024`, phiên hợp lệ |
| **Principal** | Code nhận biểu diễn danh tính nào để xử lý? | Đối tượng `request.principal` đáng tin cậy do middleware tạo |
| **Authorization** | Chủ thể này có được làm hành động đó với tài nguyên hiện tại không? | An có được sửa `DOC-42` trong tenant `T1` không? |

## 3. Authenticated subject xuất hiện trong luồng xử lý như thế nào?

Giả sử An gọi `GET /tenants/T1/documents/DOC-42`. Một luồng xử lý hợp lý là:

```mermaid
flowchart TD
    A[Client gửi request kèm bằng chứng xác thực] --> B[Authentication middleware]
    B --> C{Phiên hoặc token hợp lệ?}
    C -->|Không| D[401: chưa được xác thực]
    C -->|Có| E[Tạo authenticated principal từ dữ liệu đã kiểm chứng]
    E --> F[Tra cứu tài khoản và membership hiện hành]
    F --> G[Load tài nguyên trong phạm vi tenant]
    G --> H[Authorization: subject + action + resource + context]
    H --> I{Policy cho phép?}
    I -->|Không| J[403 hoặc 404 theo chính sách tiết lộ tài nguyên]
    I -->|Có| K[Server thực thi, trả dữ liệu được phép]
```

Ở bước **authentication**, server kiểm chứng danh tính. Ở bước **authorization**, server dùng danh tính đó cùng thông tin hiện hành về tài khoản, tenant và tài nguyên để quyết định cho phép hay từ chối. Hai bước có thể được triển khai ở những thành phần khác nhau nhưng phải tạo thành **một chuỗi tin cậy hoàn chỉnh**.

### Ví dụ: cùng một người, ba kết quả khác nhau

| Yêu cầu | Trạng thái danh tính | Dữ liệu quyền/tài nguyên | Kết quả |
| --- | --- | --- | --- |
| An không có phiên hợp lệ, yêu cầu đọc `DOC-42` | **Chưa xác thực** | Chưa cần đánh giá quyền chi tiết | Thông thường `401 Unauthorized` |
| An có phiên hợp lệ, đọc tài liệu riêng tư thuộc người khác | **Đã xác thực** | Không có quyền trên đối tượng | **DENY**, thường `403` hoặc `404` |
| An có phiên hợp lệ, đọc tài liệu được chia sẻ cho An trong tenant mình thuộc về | **Đã xác thực** | Đáp ứng chính sách | **ALLOW** |

HTTP `401` có tên *Unauthorized* nhưng được dùng phổ biến để chỉ yêu cầu cần xác thực hợp lệ; `403 Forbidden` thường chỉ truy cập bị từ chối sau khi danh tính đã được xác thực. API có thể chọn `404` để hạn chế lộ thông tin tài nguyên tồn tại. Mã phản hồi không được thay thế logic kiểm tra quyền.

## 4. Những thuộc tính có thể có của authenticated subject

Chất lượng quyết định phân quyền phụ thuộc vào **chất lượng dữ liệu về subject**. Không phải mọi thuộc tính xuất hiện trong principal đều có cùng độ tin cậy hoặc thời hạn sử dụng.

| Thuộc tính | Ý nghĩa | Nguồn/tính chất cần xác minh |
| --- | --- | --- |
| `subjectId` / `sub` | Định danh bên được xác thực | Dữ liệu từ bên phát hành token/phiên đã được kiểm chứng; thường cần kết hợp `issuer` |
| `kind` | Người dùng, dịch vụ hoặc loại chủ thể khác | Cơ chế xác thực và chính sách ánh xạ danh tính |
| `localUserId` | ID tài khoản nội bộ | Ánh xạ từ danh tính ngoài sang tài khoản trong hệ thống |
| `sessionId` / token ID | Định danh phiên hoặc bằng chứng | Kho session hoặc token đã kiểm chứng; không phải mọi token đều có session ID |
| `authenticatedAt` | Thời điểm hoàn tất xác thực | Claim/phiên tin cậy và ý nghĩa theo hợp đồng IdP |
| `authenticationMethods` | Cách xác thực đã thực hiện | Claim có ngữ nghĩa được xác nhận, chẳng hạn `amr`/`acr`; có thể không có |
| `tenantMemberships` | Những tenant người dùng hiện được tham gia | Cơ sở dữ liệu phân quyền hoặc nguồn quản lý membership đáng tin cậy |
| `roles` / `permissions` | Khả năng hành động được cấp | Nguồn RBAC/ACL/policy, đúng phạm vi và phiên bản hiện hành |
| `accountStatus` | Tài khoản còn hoạt động hay đã khóa? | Nguồn tài khoản mà server kiểm soát |

**Không nên nhầm claim đã được xác thực với quyền luôn có hiệu lực.** Token có chữ ký hợp lệ có thể chứa role cũ sau khi người dùng bị thu hồi quyền. Dữ liệu trong token là một **khẳng định của bên phát hành tại thời điểm nhất định**, cần được đánh giá về phạm vi, tính mới và cơ chế thu hồi theo chính sách ứng dụng.

### `sub` không luôn là định danh người dùng trong cơ sở dữ liệu

Trong OpenID Connect/OAuth 2.0, một access token hoặc ID token có thể mang định danh `sub`, nhưng ý nghĩa cụ thể phụ thuộc bên phát hành và loại token. Không nên lấy `sub` của **bất kỳ token nào** rồi trực tiếp dùng làm khóa của bảng `users`:

```text
Danh tính từ IdP: (issuer, subject) = (https://identity.example.org, idp-user-729)
                                     |
                                     v
Ánh xạ tài khoản nội bộ: localUserId = usr_1024
                                     |
                                     v
Tra cứu membership hiện hành: usr_1024 thuộc tenant T1 với role editor
```

Kết hợp **issuer + subject** giúp tránh đánh đồng hai chủ thể có chuỗi `sub` giống nhau nhưng đến từ hai nhà cung cấp danh tính khác nhau. Các giá trị định danh hiển thị như email hoặc tên người dùng có thể đổi; chỉ dùng chúng làm khóa danh tính khi hệ thống có hợp đồng rõ ràng về tính duy nhất và ổn định.

## 5. Làm thế nào biết subject đã được xác thực đáng tin cậy?

Một ứng dụng có thể sử dụng **session cookie**, **bearer token**, **mTLS** hoặc cơ chế khác. Chi tiết kiểm chứng phụ thuộc giao thức, nhưng luôn cần bảo vệ **ranh giới tin cậy giữa dữ liệu client gửi và dữ liệu server có thể dùng để cấp quyền**.

### 5.1. Session phía server

Với session do server quản lý, client gửi cookie chứa định danh/khóa phiên. Server dùng khóa đó để tra cứu phiên, kiểm tra hết hạn, vô hiệu hóa, trạng thái đăng nhập và ánh xạ danh tính; cookie đơn thuần **không chứng minh** rằng mọi quyền trong hệ thống đang hợp lệ. Đối với ứng dụng web dựa trên cookie, cần tính đến bảo vệ **CSRF** khi xử lý thao tác thay đổi dữ liệu, cùng các thuộc tính cookie phù hợp như `Secure`, `HttpOnly` và `SameSite` tùy thiết kế.

### 5.2. Access token đã kiểm chứng

Với API dùng access token, thư viện/middleware được tin cậy cần xác minh các ràng buộc phù hợp, thường gồm:

1. **Chữ ký** hoặc cơ chế kiểm chứng được định nghĩa cho loại token; chỉ chấp nhận thuật toán được cấu hình cho issuer tin cậy.
2. **Issuer (`iss`)** có thuộc danh sách bên phát hành được chấp nhận hay không.
3. **Audience (`aud`)** có đúng API/dịch vụ nhận token hay không; không dùng tùy tiện ID token dành cho client như access token của API.
4. **Thời hạn** (`exp`, `nbf` khi áp dụng), độ lệch đồng hồ được cho phép, yêu cầu về loại token và các claim bắt buộc theo hợp đồng.
5. **Trạng thái vô hiệu hóa/thu hồi**, ràng buộc sender-constrained token hoặc cơ chế xác nhận phiên nếu kiến trúc yêu cầu.

Giải mã phần payload của JWT **không đồng nghĩa đã xác minh chữ ký**. Không bao giờ sử dụng `JSON.parse` trên chuỗi base64 giải mã từ token rồi coi các claim là principal đáng tin cậy. `kid` và các URL/khóa do token đề xuất cũng phải được xử lý theo cấu hình issuer tin cậy, không dùng để mở rộng nguồn khóa tùy ý.

### 5.3. Danh tính của dịch vụ và tác vụ tự động

Authenticated subject không chỉ là người dùng. Một worker dùng client credentials hoặc danh tính workload có thể là **service principal**:

```json
{
  "kind": "service",
  "serviceId": "billing-report-worker",
  "workloadIdentity": "workload/billing/reporting",
  "allowedScopes": ["invoice:summary:read"]
}
```

Service principal chỉ được thực hiện hành động trong **phạm vi đã cấp**, có thể còn bị giới hạn tenant, môi trường, tài nguyên hoặc thời gian. **Không tự biến danh tính dịch vụ thành người dùng quản trị** để vượt qua điều kiện nghiệp vụ. Nếu dịch vụ hành động **thay mặt người dùng**, cần phân biệt danh tính *actor* (dịch vụ thực thi) với danh tính *subject/on-behalf-of* (người được đại diện) và có cơ chế ủy quyền hợp lệ, tránh lỗ hổng **confused deputy**.

## 6. Authenticated subject kết hợp RBAC, ABAC, đối tượng và tenant

Giả sử An có tài khoản đã xác thực `usr_1024`. Trong tenant `T1`, An là `editor`; tại `T2`, An chỉ là `viewer`. Một tài liệu có các thuộc tính `tenantId`, `ownerId`, `visibility`, `status`.

**RBAC** cung cấp quyền theo role, ví dụ `editor` có `document:read` và `document:update`, còn `viewer` chỉ có `document:read`. **ABAC** bổ sung điều kiện về thuộc tính của người dùng, tài liệu và môi trường. **Object-level authorization** xác định An được đọc/sửa **tài liệu nào**. **Tenant authorization** ngăn một role tại `T1` bị đem áp dụng sang `T2`.

| Tình huống của An | Authentication | RBAC / tenant / đối tượng | Kết quả |
| --- | --- | --- | --- |
| Sửa tài liệu mình sở hữu, thuộc `T1`, chưa khóa | Hợp lệ | `editor` tại `T1`, đúng đối tượng | **ALLOW** |
| Sửa tài liệu người khác sở hữu ở `T1` | Hợp lệ | Có `document:update` nhưng không thỏa chính sách sở hữu | **DENY** |
| Sửa tài liệu mình sở hữu ở `T2` | Hợp lệ | Tại `T2` chỉ có role `viewer` | **DENY** |
| Đọc tài liệu trong `T3` nơi An không có membership | Hợp lệ | Không thuộc tenant | **DENY** |
| Đọc tài liệu riêng tư của đồng nghiệp trong `T1` | Hợp lệ | Không đủ quyền cấp đối tượng | **DENY** |

Điểm mấu chốt: authenticated subject **ổn định ở cấp danh tính**, còn role/permission có thể **khác theo từng tenant, tài nguyên và thời điểm**. Nếu người dùng có nhiều tenant, cần xác định tenant đang xử lý từ route hoặc nguồn ngữ cảnh được tin cậy, rồi tra cứu membership tương ứng. Tenant trong URL chỉ là **đích được yêu cầu**, không phải bằng chứng rằng người dùng là thành viên tenant đó.

### Ví dụ policy theo bốn thành phần

```text
ALLOW document:update WHEN
    subject.kind = user
    AND subject.accountActive = true
    AND subject.membership(resource.tenantId).active = true
    AND subject.membership(resource.tenantId).role = editor
    AND resource.ownerId = subject.localUserId
    AND resource.locked = false
    AND environment.sessionValid = true

OTHERWISE DENY
```

Ở đây, `subject.localUserId` là danh tính đã xác thực và được ánh xạ nội bộ; membership/role đến từ nguồn phân quyền hiện hành; tài nguyên lấy từ kho dữ liệu do server kiểm soát; `environment.sessionValid` là điều kiện của ngữ cảnh. Đây là **quyết định authorization**, không chỉ là việc parse token.

## 7. Ví dụ TypeScript: từ verified identity đến quyết định cấp quyền

Ví dụ sau tách rõ ba phần: **danh tính đã được kiểm chứng**, **membership theo tenant** và **policy trên tài liệu**. `Authenticator` là giao diện trừu tượng của thư viện/adapter xác thực thực tế; phần triển khai phải kiểm chứng token hoặc session đầy đủ như mục 5. Đoạn code minh họa cơ chế ghép các thành phần, **không triển khai xác minh mật mã**.

```ts
type VerifiedUserIdentity = Readonly<{
  kind: "user";
  issuer: string;
  subject: string;
  sessionId: string | null;
}>;

type AuthenticatedSubject = Readonly<{
  kind: "user";
  localUserId: string;
  issuer: string;
  issuerSubject: string;
  sessionId: string | null;
}>;

type Role = "viewer" | "editor" | "tenant_admin";
type TenantMembership = Readonly<{
  userId: string;
  tenantId: string;
  role: Role;
  active: boolean;
}>;

type Document = Readonly<{
  id: string;
  tenantId: string;
  ownerId: string;
  visibility: "private" | "tenant";
  locked: boolean;
}>;

type UserAccount = Readonly<{ id: string; active: boolean }>;

// Tầng authentication đã kiểm tra phiên/token trước khi trả dữ liệu này.
interface Authenticator<Request> {
  verifyRequest(request: Request): Promise<VerifiedUserIdentity | null>;
}

interface UserDirectory {
  findByVerifiedIdentity(
    issuer: string,
    subject: string,
  ): Promise<UserAccount | null>;
}

async function resolveAuthenticatedSubject<Request>(
  request: Request,
  authenticator: Authenticator<Request>,
  users: UserDirectory,
): Promise<AuthenticatedSubject | null> {
  const identity = await authenticator.verifyRequest(request);
  if (!identity || identity.kind !== "user") return null;

  const account = await users.findByVerifiedIdentity(
    identity.issuer,
    identity.subject,
  );
  if (!account || !account.active) return null;

  return {
    kind: "user",
    localUserId: account.id,
    issuer: identity.issuer,
    issuerSubject: identity.subject,
    sessionId: identity.sessionId,
  };
}

function canReadDocument(
  subject: AuthenticatedSubject,
  membership: TenantMembership | null,
  document: Document,
): boolean {
  if (!membership || !membership.active) return false;
  if (membership.userId !== subject.localUserId) return false;
  if (membership.tenantId !== document.tenantId) return false;

  const roleCanRead = ["viewer", "editor", "tenant_admin"].includes(
    membership.role,
  );
  if (!roleCanRead) return false;

  return (
    document.visibility === "tenant" ||
    document.ownerId === subject.localUserId ||
    membership.role === "tenant_admin"
  );
}
```

Hàm `resolveAuthenticatedSubject` không bao giờ lấy `userId`, `role` hay `tenantId` do client khai để khẳng định danh tính. Thay vào đó, nó dùng cặp `(issuer, subject)` đã kiểm chứng để tra cứu tài khoản nội bộ. Hàm `canReadDocument` kiểm tra membership **khớp với người dùng và tenant của tài nguyên**, rồi mới quyết định quyền đọc đối tượng.

### Dùng tại API server

Đoạn dưới là **mã giả** dựa trên giao diện thư viện web và repository của ứng dụng; không phải một endpoint Express có thể chạy độc lập nếu chưa cung cấp các dependency được nhắc đến:

```ts
app.get("/tenants/:tenantId/documents/:documentId", async (req, res) => {
  const subject = await resolveAuthenticatedSubject(
    req, authenticator, userDirectory,
  );
  if (!subject) return res.sendStatus(401);

  const requestedTenantId = req.params.tenantId;
  const membership = await memberships.findActive(
    subject.localUserId, requestedTenantId,
  );
  if (!membership) return res.sendStatus(403);

  // Truy vấn chỉ trong tenant mà người dùng đã được xác nhận thuộc về.
  const document = await documents.findByTenantAndId(
    requestedTenantId, req.params.documentId,
  );
  if (!document) return res.sendStatus(404);

  if (!canReadDocument(subject, membership, document)) {
    return res.sendStatus(403);
  }

  return res.json(toAuthorizedDocumentView(document));
});
```

Trong triển khai thật, middleware có thể gắn subject vào `request.auth`/`request.principal` để không phải xử lý lại nhiều lần. **Chỉ middleware tin cậy được phép tạo hoặc ghi đè principal**; các proxy/gateway cần bảo vệ header chứa danh tính và không chấp nhận header giả từ Internet. Những quyết định cần quyền mới nhất phải kiểm tra nguồn membership/role với chiến lược cache và invalidation rõ ràng.

> **Phân biệt lỗi danh tính và lỗi cấp quyền:** Ví dụ gộp tài khoản bị vô hiệu hoặc không tồn tại vào `401` khi không thể dựng authenticated subject cho ứng dụng. Một hệ thống khác có thể coi phiên đã xác thực nhưng tài khoản bị khóa là `403`. Điều bắt buộc là **không thực thi hành động**, kiểm soát thông tin tiết lộ và ghi nhận nguyên nhân nội bộ thích hợp.

## 8. Những sai lầm phổ biến và lỗ hổng liên quan

| Sai lầm | Tình huống tấn công/lỗi | Cách phòng tránh |
| --- | --- | --- |
| Tin `userId` trong request body | Kẻ gọi đổi `userId` thành ID của người khác | Xác định subject từ session/token đã kiểm chứng |
| Chỉ `decode` JWT rồi tin claim | Kẻ tấn công giả token hoặc lợi dụng token có audience sai | Kiểm chứng toàn bộ token theo cấu hình issuer/API |
| Coi `email` là ID bất biến | Email đổi hoặc tái sử dụng dẫn tới liên kết nhầm tài khoản | Ánh xạ từ định danh ổn định `(issuer, subject)` |
| Dùng role `admin` không có tenant | Quản trị viên `T1` truy cập dữ liệu `T2` | Role/membership được gắn phạm vi tenant rõ ràng |
| Lấy membership từ frontend | Client tự khai là `tenant_admin` | Tra cứu membership tại nguồn server tin cậy |
| Chỉ kiểm tra “đã đăng nhập” trước khi đọc ID | **IDOR/BOLA**: đổi ID tài liệu để đọc bản ghi của người khác | Kiểm tra quyền cấp đối tượng và ranh giới tenant |
| Tin role trong token vô thời hạn | Quyền đã thu hồi vẫn dùng được đến khi token hết hạn | Thiết kế TTL, thu hồi, kiểm tra quyền hiện hành và vô hiệu hóa khi cần |
| Đồng nhất tài khoản dịch vụ với user | Service vượt qua giới hạn của người dùng hoặc tenant | Dùng service principal riêng, scope tối thiểu và chính sách ủy quyền |
| Ghi đè principal từ header công khai | Kẻ tấn công gửi `X-User-Id: admin` | Chỉ tin header từ gateway đã xác thực, cấu hình xóa header client |

### Phân biệt danh tính thật với “hành động thay mặt”

Trong luồng `User → API A → API B`, API B có thể thấy token của chính API A, token ủy quyền đại diện người dùng, hoặc cả thông tin actor và subject theo thiết kế. Không nên tự suy luận rằng `userId` trong một header do API A tự đặt chính là danh tính người dùng đã được API B xác thực. Cần cơ chế **delegation/on-behalf-of** với token hoặc bằng chứng ủy quyền hợp lệ, nêu rõ actor, phạm vi và đối tượng nhận, nếu chính sách yêu cầu kiểm soát quyền người dùng xuyên dịch vụ.

### Thu hồi quyền trong khi phiên vẫn còn hiệu lực

Việc An rời khỏi tenant `T1` **không nhất thiết** làm phiên đăng nhập toàn hệ thống của An hết hiệu lực. `AuthenticatedSubject` vẫn có thể hợp lệ, nhưng `membership(T1)` phải chuyển thành không còn hiệu lực. Vì vậy, **thu hồi quyền truy cập tenant** và **thu hồi phiên xác thực** là hai hoạt động khác nhau; tùy mức độ nhạy cảm, hệ thống có thể áp dụng cả hai.

## 9. Ghi audit mà không lộ bí mật xác thực

Một event audit hữu ích phân biệt **ai đã được xác thực** và **điều gì đã được quyết định**:

```json
{
  "requestId": "req_8d24",
  "subjectKind": "user",
  "localUserId": "usr_1024",
  "tenantId": "T1",
  "action": "document:read",
  "resourceId": "DOC-42",
  "authenticationResult": "AUTHENTICATED",
  "authorizationDecision": "DENY",
  "reason": "NOT_OBJECT_OWNER",
  "policyVersion": "documents-v3"
}
```

Nên ghi định danh phù hợp để truy vết, loại chủ thể, tenant, hành động, tài nguyên, kết quả và phiên bản chính sách theo nhu cầu điều tra. Không ghi nguyên access token, cookie phiên, mật khẩu hoặc thông tin xác thực bí mật. Dữ liệu audit phải có chính sách phân quyền đọc, thời gian lưu trữ và kiểm soát tính toàn vẹn tương ứng mức độ nhạy cảm.

## 10. Kiểm thử authenticated subject và ranh giới phân quyền

Kiểm thử cần xác nhận cả **khâu dựng danh tính** lẫn **khâu sử dụng danh tính để cấp quyền**. Một số ca tối thiểu:

| Ca kiểm thử | Dữ liệu/điều kiện | Kết quả mong đợi |
| --- | --- | --- |
| Không có phiên/token | Request tới endpoint yêu cầu đăng nhập | Từ chối, thông thường `401` |
| Token giả hoặc chữ ký sai | Token không xác minh được | Không tạo authenticated subject; từ chối |
| Token hết hạn hoặc audience sai | Claim hợp lệ về cú pháp nhưng không đúng API/thời hạn | Không tạo authenticated subject |
| Danh tính hợp lệ | Token/phiên hợp lệ, tài khoản còn hoạt động | Tạo subject với ID nội bộ đúng |
| Trùng `sub` khác issuer | Hai IdP phát hành cùng chuỗi `sub` | Không ánh xạ nhầm hai tài khoản |
| Client giả `userId` | Body/URL tự khai ID người khác | Principal vẫn là danh tính đã xác thực |
| Client giả role | Body gửi `role: tenant_admin` | Role không bị thay đổi |
| Tài khoản bị khóa | Phiên còn hạn nhưng tài khoản không hoạt động | Không cho truy cập tài nguyên bảo vệ |
| Membership bị thu hồi | User còn đăng nhập nhưng đã rời `T1` | Từ chối mọi yêu cầu tài nguyên `T1` cần membership |
| Role khác theo tenant | Editor ở `T1`, viewer ở `T2` | Quyền theo đúng tenant của tài nguyên |
| Thay `documentId` | Truy cập tài liệu riêng tư của người khác | **DENY**; không lộ dữ liệu đối tượng |
| Thay tenant trong URL | Người dùng chỉ thuộc `T1`, request chỉ định `T2` | **DENY**, không tin tenant tự khai |
| Service token gọi API user | Subject là `service`, endpoint chỉ nhận `user` | Từ chối nếu không có chính sách dịch vụ phù hợp |
| Truy cập hợp lệ | User thuộc tenant, có role và quyền đối tượng | **ALLOW** |

Unit test có thể đánh giá `resolveAuthenticatedSubject` bằng một authenticator giả lập đã xác minh danh tính và đánh giá `canReadDocument` với các tổ hợp membership/tài nguyên. Integration test phải gọi endpoint và cơ chế xác thực thật của hệ thống để chắc chắn **middleware luôn chạy**, request không thể tự chèn principal, và API thực sự áp dụng authorization trên từng ID. Không lấy kết quả unit test của policy làm bằng chứng rằng mọi endpoint đều an toàn.

### Bài tập tình huống

Lan đăng nhập hợp lệ vào hệ thống. Lan có role `editor` ở `T1`, role `viewer` ở `T2` và không thuộc `T3`. Lan gửi ba yêu cầu:

1. `GET /tenants/T1/documents/D1`, trong đó `D1` là tài liệu được chia sẻ nội bộ `T1`.
2. `PATCH /tenants/T2/documents/D2`, trong đó `D2` do Lan sở hữu nhưng cần permission `document:update`.
3. `GET /tenants/T3/documents/D3`, dù Lan cố tình gửi thêm `role=tenant_admin` trong body.

Giả sử tài khoản đang hoạt động và không có chính sách đặc biệt khác, quyết định nào đúng?

**Đáp án:** (1) **ALLOW** nếu quyền đọc của role `editor` được cấp và tài liệu chia sẻ nội bộ cho tenant; (2) **DENY** vì role `viewer` tại `T2` thiếu `document:update`, dù Lan sở hữu tài liệu; (3) **DENY** vì không có membership tại `T3` và role trong body không đáng tin. Cả ba request đều đến từ **cùng một authenticated subject**, nhưng có **quyết định authorization khác nhau**.

## 11. Ghi nhớ

- **Authenticated subject** là chủ thể đã được **xác minh danh tính** qua cơ chế authentication tin cậy; principal là cách hệ thống biểu diễn danh tính để code xử lý, có thể là principal ẩn danh hoặc đã xác thực tùy framework.
- **Authenticated ≠ Authorized**: đăng nhập thành công không chứng minh được quyền với một hành động, tài nguyên hoặc tenant cụ thể.
- Danh tính cần được lấy từ **phiên/token/chứng chỉ đã kiểm chứng**, sau đó ánh xạ sang tài khoản và thuộc tính hiện hành mà server kiểm soát.
- Role, permission, membership và quyền theo đối tượng là **dữ liệu/phán đoán phân quyền**, có thể thay đổi trong khi subject vẫn đăng nhập.
- API phải kiểm tra quyền **phía server** cho từng đối tượng và tenant, theo chính sách **deny by default**; đồng thời kiểm thử IDOR/BOLA, thu hồi quyền, giả mạo claim/header và sai ranh giới tenant.
- Chủ thể có thể là **người dùng hoặc dịch vụ**. Khi một dịch vụ hành động thay mặt người dùng, phải làm rõ danh tính actor, subject được đại diện và phạm vi ủy quyền hợp lệ.
