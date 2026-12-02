# Session authorization context

Trong một ứng dụng nhiều người dùng, **session** duy trì trạng thái đăng nhập hoặc sự liên tục của phiên, còn **token** là bằng chứng để server nhận diện yêu cầu theo cơ chế được thiết kế. Tuy nhiên, biết một người là ai **chưa đủ để quyết định** họ có thể xem, sửa, xóa hoặc xuất dữ liệu nào. Muốn đưa ra quyết định đúng, server cần tạo một **session authorization context**: tập thông tin đáng tin cậy về chủ thể, phiên, tenant, quyền hiện hành và các ràng buộc liên quan đến yêu cầu.

Đây là chủ đề thuộc chương **Session và token** của module `SECURITY_AUTHORIZATION_FUNDAMENTALS`. Bài học kết nối kiến thức về **subject – action – resource – context**, phân biệt xác thực với cấp quyền, RBAC/ABAC, quyền cấp đối tượng và tenant, thực thi chính sách trên server, kiểm toán và kiểm thử các lỗ hổng truy cập.

Ví dụ xuyên suốt: An đăng nhập vào nền tảng quản lý tài liệu, là `viewer` của tenant A và `editor` của tenant B. Một request đọc tài liệu thuộc tenant A và một request sửa tài liệu thuộc tenant B có thể xuất phát từ cùng một phiên đăng nhập, nhưng phải được đánh giá với **authorization context khác nhau**.

## 1. Session authorization context là gì?

Trong bài này, *session authorization context* là biểu diễn phía server về những sự thật đã được xác minh và những thuộc tính cần thiết để đánh giá quyền cho **một request hoặc thao tác cụ thể**. Thông thường, context gồm:

| Nhóm dữ liệu | Ví dụ | Nguồn đáng tin cậy |
| --- | --- | --- |
| Chủ thể (`subject`) | `userId`, loại chủ thể, trạng thái tài khoản | Hệ thống danh tính sau xác thực |
| Phiên (`session`) | `sessionId`, trạng thái còn hiệu lực, thời điểm xác thực, mức bảo đảm | Session store hoặc chứng cứ token đã được kiểm chứng, tùy kiến trúc |
| Phạm vi tenant | `activeTenantId`, quan hệ thành viên còn hiệu lực | Membership/tenant service phía server |
| Quyền vai trò/phạm vi | `roles`, `permissions`, `scopes`, ràng buộc ủy quyền | Nguồn quản trị quyền và chính sách hiện hành |
| Tài nguyên (`resource`) | `documentId`, `ownerId`, `tenantId`, `classification` | Database/service sở hữu tài nguyên |
| Hành động (`action`) | `document:read`, `document:update`, `report:export` | Hành động được xác định bởi endpoint hoặc service trên server |
| Ngữ cảnh thao tác | `requestId`, thời điểm, trạng thái nghiệp vụ, thiết bị hoặc mạng khi chính sách yêu cầu | Dữ liệu đã chuẩn hóa, có nguồn và mức tin cậy rõ ràng |
| Thông tin chính sách | `policyVersion`, `roleVersion`, kết quả đánh giá | Policy engine và dữ liệu quản trị quyền |

**Phân biệt các lớp thông tin:** Token có thể chứa `sub` (chủ thể) hoặc `sid` (phiên), nhưng claims này chỉ có giá trị sau khi token được kiểm chứng. Quyền theo đối tượng, quyền tenant và điều kiện ABAC có thể thay đổi sau lúc phát hành token, vì vậy không thể suy ra toàn bộ quyền hiệu lực chỉ từ những claims cũ.

Có thể mô hình hóa quyết định như sau:

```text
Decision = authorize(
  subject        = danh tính và thuộc tính được xác minh,
  action         = thao tác server đang xử lý,
  resource       = đối tượng đã tải đúng phạm vi tenant,
  context        = trạng thái session, tenant, môi trường, thời điểm,
  policyVersion  = phiên bản chính sách hiệu lực
)
```

Context là **đầu vào cho việc ra quyết định**; việc có context không đồng nghĩa mọi hành động của người dùng đều được phép.

## 2. Phân biệt authentication, session, token và authorization

| Khái niệm | Vai trò chính | Điều không thể kết luận chỉ từ nó |
| --- | --- | --- |
| Authentication | Xác minh danh tính hoặc bằng chứng truy cập | Người dùng có được sửa tài nguyên cụ thể không |
| Session | Liên kết các tương tác với trạng thái phiên, có thể quản lý thu hồi và hết hạn | Mọi quyền trong hệ thống vẫn còn nguyên |
| Access token | Mang bằng chứng truy cập đến API theo một giao thức cụ thể | Token còn hạn thì quyền trên mọi tài nguyên vẫn hợp lệ |
| Authorization context | Tổng hợp những thuộc tính được kiểm chứng để đánh giá quyền | Không thay cho bước so khớp chính sách và kiểm tra đối tượng |
| Authorization decision | Kết quả `allow`/`deny` cho hành động và tài nguyên cụ thể | Không có nghĩa hành động đã thực thi thành công |

Một hệ thống có thể dùng **session stateful** với cookie chứa session ID, hoặc dùng **access token** (chẳng hạn JWT) cho API. Hai mô hình có khác biệt về cách duy trì/thu hồi phiên, nhưng đều cần xác thực nguồn thông tin và thực thi quyền **tại server**.

### Session stateful

Trình duyệt giữ cookie ngẫu nhiên, server tra session store để biết chủ thể, trạng thái phiên và thời hạn. Khi session bị xóa hoặc đánh dấu thu hồi, lần kiểm tra kế tiếp phát hiện phiên không hợp lệ. Role và membership vẫn phải có chính sách cập nhật riêng; chỉ cất role vào session lâu dài mà không làm mới có thể tạo quyền cũ (*stale authorization*).

### Token tự chứa

JWT có thể được kiểm tra chữ ký và các claims như issuer, audience, expiry hoặc not-before mà không cần một truy vấn session cho mỗi request. Ưu điểm là dễ xác thực phân tán, nhưng **JWT hợp lệ về mặt mật mã không bảo đảm role/tenant/quyền chưa đổi**. Hệ thống cần chiến lược phù hợp: access token sống ngắn, kiểm tra phiên hoặc danh sách thu hồi, phiên bản quyền, hoặc truy vấn quyền hiện hành khi thao tác có rủi ro cao. Chỉ dùng `exp` là chưa đủ nếu yêu cầu thu hồi quyền ngay lập tức.

**Refresh token** dùng để lấy access token mới trong các luồng được hỗ trợ. Refresh token phải được quản lý và bảo vệ chặt chẽ; nó không phải chứng cứ để API nghiệp vụ trực tiếp cấp phép cho `document:delete`.

## 3. Context được xây dựng ở đâu trong luồng request?

```mermaid
flowchart TD
    A[Request kèm cookie / access token] --> B[Xác thực bằng chứng truy cập]
    B -->|Không hợp lệ| X[401 Unauthenticated]
    B -->|Hợp lệ| C[Xác định subject và trạng thái session]
    C -->|Hết hạn hoặc đã thu hồi| X
    C -->|Đang hoạt động| D[Chọn tenant được yêu cầu]
    D --> E{Membership tenant còn hiệu lực?}
    E -->|Không| Y[403 / 404 theo chính sách]
    E -->|Có| F[Tải role / grant / policy hiện hành]
    F --> G[Tải tài nguyên trong phạm vi tenant]
    G -->|Không tìm thấy| Z[404 Not Found]
    G -->|Tìm thấy| H{Đánh giá subject + action + resource + context}
    H -->|Deny| K[403 / 404 và audit từ chối]
    H -->|Allow| L[Thực thi hành động được bảo vệ]
    L --> M[Kết quả + audit]
```

Trình tự thực tế có thể khác theo thiết kế policy engine. Điểm cốt lõi là **mỗi thuộc tính phải có nguồn rõ ràng**, không được chọn đường đi cho phép vì chưa tải được quyền.

- **Authentication middleware** kiểm tra bằng chứng danh tính. Nó có thể tạo một *principal* tối thiểu, ví dụ `userId` và `sessionId`.
- **Context resolver** lấy trạng thái phiên, tenant được chọn và quyền hiện hành từ nguồn tin cậy; nếu một dữ kiện bắt buộc không có, dừng hoặc từ chối request theo loại lỗi.
- **Policy enforcement point (PEP)** đứng tại API/service sở hữu tài nguyên, nhận action và resource thật để xin quyết định `allow`/`deny`.
- **Policy decision point (PDP)** tính kết quả theo RBAC, ABAC, quyền từng đối tượng và điều kiện ngữ cảnh. Policy version cần được theo dõi khi vận hành hoặc audit.
- **Audit** ghi quyết định và hành động tại nơi thích hợp, kèm request ID, tenant, action và lý do nội bộ đã phân loại.

Nếu authorization service hoặc nguồn quyền bị timeout, server phải **fail closed**: không tự chuyển trạng thái “không xác định” thành `allow`. Lỗi hạ tầng nên được phân loại riêng với trường hợp người dùng thật sự không có quyền.

## 4. Tenant context: chọn tenant không có nghĩa đã có quyền

Giả sử An có những membership sau:

| Tenant | Trạng thái | Role |
| --- | --- | --- |
| A | `active` | `viewer` |
| B | `active` | `editor` |
| C | Không là thành viên | Không có |

Client có thể gửi `X-Tenant-Id: B` hoặc route dạng `/tenants/B/documents/42` để cho biết **tenant đang muốn thao tác**. Giá trị này là một *đề nghị chọn phạm vi*, không phải bằng chứng rằng An thuộc tenant B. Server phải kiểm tra membership từ nguồn được tin cậy và lấy grant của đúng tenant.

Không nên gộp tất cả role của An thành `["viewer", "editor"]` rồi dùng ở mọi tenant. Nếu làm vậy, quyền `editor` của tenant B có thể bị sử dụng nhầm để sửa tài liệu tenant A: đây là lỗi phân quyền chéo tenant.

Khi tải đối tượng, áp dụng ràng buộc tenant tại truy vấn hoặc service sở hữu dữ liệu:

```sql
SELECT id, tenant_id, owner_id, classification, title
FROM documents
WHERE id = :document_id
  AND tenant_id = :authorized_tenant_id;
```

Giá trị `:authorized_tenant_id` phải đến từ context đã kiểm chứng. Nếu request dùng ID tài liệu thuộc tenant khác, có thể trả `404` theo chính sách che giấu sự tồn tại của tài nguyên. Không dùng tài liệu tìm được từ truy vấn chỉ theo `id` rồi trả metadata cho client trước khi xét tenant.

**Đổi tenant giữa phiên** là một thay đổi authorization context. Mỗi thao tác phải gắn với tenant đã xác minh cho chính thao tác đó. Nếu hệ thống có “active tenant” lưu trong session, server phải tái kiểm tra membership khi chuyển tenant và bảo đảm các request đồng thời không dùng nhầm tenant của nhau. Context nên bất biến trong suốt thời gian xử lý một request.

## 5. RBAC, ABAC và quyền trên từng đối tượng

Context có vai trò đưa những thuộc tính phù hợp vào cùng một quyết định:

**RBAC:** An có role `editor` trong tenant B; policy có thể cho phép `document:update` đối với tài liệu của tenant B. Role này được lấy từ quyền hiện hành của An trong tenant B.

**ABAC:** Tài liệu có `classification=restricted`. Policy có thể yêu cầu mức xác thực mạnh hơn, tình trạng thiết bị đạt chuẩn hoặc một thuộc tính công việc hợp lệ. Nếu một thuộc tính thiết yếu không được xác nhận, kết quả cần là `deny` hoặc lỗi không xác định được xử lý an toàn, không tự giả định thuộc tính thuận lợi.

**Object-level authorization:** An có thể là `editor` nhưng tài liệu `doc-42` đang bị khóa hoặc chỉ chủ sở hữu được thay đổi. Server phải tải trạng thái đối tượng và kiểm tra policy tại resource cụ thể; chỉ kiểm tra role ở cấp route là chưa đủ.

**Action-specific policy:** `document:read` khác `document:export`, dù cả hai đều liên quan đến việc nhận dữ liệu. Context có thể giống nhau nhưng hành động khác dẫn đến quyết định khác.

**Context có thể thay đổi:** Điều kiện theo thời gian, trạng thái dự án hay phiên bản tài liệu có thể đổi giữa lúc kiểm tra và commit. Với thao tác quan trọng, cần sử dụng transaction, ràng buộc cập nhật có điều kiện, version check hoặc kiểm tra lại trong vùng nhất quán để hạn chế lỗi *time-of-check/time-of-use* (TOCTOU).

## 6. Ví dụ TypeScript: xây authorization context từ nguồn được xác minh

Ví dụ sau minh họa một service dùng Bearer token đã xác thực, kiểm tra phiên có còn hiệu lực, xác minh membership của tenant được chọn và tải quyền hiện hành. Các hàm truy cập dữ liệu/kiểm chứng token là **cổng triển khai (ports)**. Khi tích hợp thực tế, `verifyAccessToken` phải thực hiện kiểm chứng mật mã và claims bằng thư viện, cấu hình issuer/audience/algorithm đáng tin cậy; không chỉ decode JWT rồi tin vào payload.

```ts
type VerifiedIdentity = {
  userId: string;
  sessionId: string;
  authenticatedAt: string;
};

type SessionRecord = {
  id: string;
  userId: string;
  expiresAt: string;
  revokedAt: string | null;
};

type Membership = {
  userId: string;
  tenantId: string;
  status: "active" | "suspended";
  roles: readonly string[];
  grantsVersion: string;
};

type AuthorizationContext = Readonly<{
  subject: Readonly<{ id: string; type: "user" }>;
  session: Readonly<{ id: string; authenticatedAt: string }>;
  tenantId: string;
  roles: readonly string[];
  grantsVersion: string;
  requestId: string;
  policyVersion: string;
}>;

type RequestEvidence = {
  authorizationHeader?: string;
  requestedTenantId?: string;
  requestId: string; // Do server tạo/kiểm soát
};

type Ports = {
  // Kiểm tra chữ ký, iss, aud, exp, nbf, token type và thuật toán cho phép.
  // null nghĩa là token không hợp lệ hoặc vắng mặt.
  verifyAccessToken(header?: string): Promise<VerifiedIdentity | null>;

  // Trả null khi không tồn tại; lỗi kết nối phải được ném ra, không giả null.
  getSession(sessionId: string): Promise<SessionRecord | null>;
  getMembership(userId: string, tenantId: string): Promise<Membership | null>;
  getCurrentPolicyVersion(): Promise<string>;
};

class AuthenticationRequired extends Error {}
class AccessDenied extends Error {}
class InvalidRequest extends Error {}

async function resolveAuthorizationContext(
  request: RequestEvidence,
  ports: Ports
): Promise<AuthorizationContext> {
  // requestId phải do server tạo hoặc nhận từ proxy tin cậy.
  const identity = await ports.verifyAccessToken(
    request.authorizationHeader
  );
  if (!identity) throw new AuthenticationRequired();

  const session = await ports.getSession(identity.sessionId);
  const sessionExpiry = session ? Date.parse(session.expiresAt) : Number.NaN;
  if (
    !session ||
    session.userId !== identity.userId ||
    session.revokedAt !== null ||
    !Number.isFinite(sessionExpiry) ||
    sessionExpiry <= Date.now()
  ) {
    throw new AuthenticationRequired();
  }

  // Tenant là lựa chọn từ request; việc được phép dùng tenant phải
  // được xác minh riêng bằng membership phía server.
  const tenantId = request.requestedTenantId;
  if (!tenantId) throw new InvalidRequest();

  const membership = await ports.getMembership(identity.userId, tenantId);
  if (
    !membership ||
    membership.userId !== identity.userId ||
    membership.tenantId !== tenantId ||
    membership.status !== "active"
  ) {
    throw new AccessDenied();
  }

  const policyVersion = await ports.getCurrentPolicyVersion();

  return Object.freeze({
    subject: Object.freeze({ id: identity.userId, type: "user" as const }),
    session: Object.freeze({
      id: session.id,
      authenticatedAt: identity.authenticatedAt
    }),
    tenantId,
    roles: Object.freeze([...membership.roles]),
    grantsVersion: membership.grantsVersion,
    requestId: request.requestId,
    policyVersion
  });
}
```

Những điểm đáng chú ý:

1. `verifyAccessToken` được coi là cổng kiểm chứng đã hoàn thiện. Việc parse `Authorization`, kiểm tra Bearer scheme, issuer, audience, hạn sử dụng, thuật toán, loại token và chữ ký phải được xử lý chặt ở đó. Không viết `JSON.parse(atob(tokenPart))` rồi coi claims là đáng tin.
2. Claim `sessionId` chỉ giúp xác định session cần kiểm tra; trạng thái thu hồi, thời hạn và quan hệ với subject được lấy từ session store hiện hành. Nếu hệ thống thực sự không có session store, phải thay bằng chiến lược thu hồi/phát hành token phù hợp, không giả định hàm này luôn có.
3. Membership được tải **theo cặp user–tenant**. Role và `grantsVersion` lấy tại thời điểm xây context, không đến từ header `X-Role` hoặc JSON do client gửi.
4. Nếu database hoặc dịch vụ quyền gặp lỗi, port phải ném lỗi vận hành. Không được bắt mọi exception rồi trả membership mặc định có quyền.
5. `Object.freeze` giúp giảm việc sửa context ngoài ý muốn ở lớp trên, nhưng không phải biện pháp bảo mật độc lập; bảo đảm chính vẫn là nguồn tin cậy, kiểm quyền server và ranh giới dữ liệu.

Để dùng context, **vẫn phải đánh giá quyền đối với resource thật**. Ví dụ:

```ts
type Document = {
  id: string;
  tenantId: string;
  ownerId: string;
  classification: "public" | "internal" | "restricted";
  title: string;
};

type DocumentPorts = Ports & {
  // Bắt buộc ràng buộc id VÀ tenantId ở nguồn dữ liệu.
  findDocumentInTenant(id: string, tenantId: string): Promise<Document | null>;
  decide(input: {
    subjectId: string;
    tenantId: string;
    roles: readonly string[];
    grantsVersion: string;
    policyVersion: string;
    action: "document:read";
    resource: Document;
    sessionAuthenticatedAt: string;
  }): Promise<"allow" | "deny">;
};

class NotFound extends Error {}

async function readDocument(
  request: RequestEvidence,
  documentId: string,
  ports: DocumentPorts
): Promise<{ id: string; title: string }> {
  const ctx = await resolveAuthorizationContext(request, ports);
  const document = await ports.findDocumentInTenant(
    documentId,
    ctx.tenantId
  );
  if (!document) throw new NotFound();

  const decision = await ports.decide({
    subjectId: ctx.subject.id,
    tenantId: ctx.tenantId,
    roles: ctx.roles,
    grantsVersion: ctx.grantsVersion,
    policyVersion: ctx.policyVersion,
    action: "document:read",
    resource: document,
    sessionAuthenticatedAt: ctx.session.authenticatedAt
  });

  if (decision !== "allow") throw new AccessDenied();

  // Chỉ công khai các trường đã được phép trả.
  return { id: document.id, title: document.title };
}
```

Ví dụ trên sử dụng `"allow" | "deny"` để làm rõ quyết định. Nếu PDP có trạng thái `indeterminate` hoặc timeout thì service phải từ chối thực thi và trả lỗi vận hành đã chuẩn hóa; không được hiểu `indeterminate` là cho phép.

Ở API HTTP, thường ánh xạ lỗi xác thực sang **401**, thiếu quyền sang **403**, tài nguyên không có trong phạm vi nhìn thấy sang **404**. Khi cần che giấu sự tồn tại của đối tượng, chính sách có thể yêu cầu trả **404** cho một số trường hợp từ chối; phải thống nhất giữa các endpoint. Lỗi phụ thuộc hoặc không xây được context là lỗi hệ thống/khả dụng, không nên đánh đồng tất cả với “người dùng thiếu quyền”.

## 7. Freshness: quyền thay đổi trong khi session vẫn hoạt động

Một lỗi phổ biến là phát token chứa `role=admin` với hạn sử dụng dài, sau đó gỡ role của người dùng nhưng server vẫn tin vào role cũ cho đến khi token hết hạn. Token có thể vẫn hợp lệ trong khi quyền đã bị thu hồi.

Xét dòng thời gian:

| Thời điểm | Sự kiện | Hệ quả mong muốn |
| --- | --- | --- |
| 09:00 | An đăng nhập, nhận access token | Xác thực thành công |
| 09:10 | An được gán role `editor` ở tenant B | Quyền mới chỉ có hiệu lực theo chính sách cập nhật |
| 09:20 | Quản trị viên thu hồi role `editor` | Yêu cầu sửa tiếp theo phải bị từ chối theo mục tiêu độ trễ thu hồi |
| 09:25 | Token cũ của An vẫn chưa hết hạn | API không được chỉ nhìn claim `editor` cũ rồi cho sửa |

Các kỹ thuật có thể phối hợp:

- **Tra cứu quyền hiện hành trên request:** tải membership, grant hoặc policy cho mỗi thao tác cần kiểm quyền. Độ tươi tốt nhưng có chi phí và phụ thuộc dịch vụ.
- **Cache có thời hạn và khóa đầy đủ:** khóa tối thiểu cần tính đến subject, tenant, phạm vi quyền và phiên bản phù hợp; đặt TTL theo yêu cầu độ trễ thu hồi, đồng thời vô hiệu hóa cache khi quyền đổi nếu có cơ chế tin cậy.
- **Version/epoch của quyền:** lưu `grantsVersion` hoặc `authzEpoch` phía server và so sánh với phiên bản được dùng để ra quyết định; khi lệch thì tải lại quyền hoặc từ chối.
- **Access token sống ngắn và refresh hợp lệ:** giảm cửa sổ dùng claims cũ, nhưng không bảo đảm thu hồi tức thì nếu không có cơ chế kiểm tra bổ sung.
- **Thu hồi session/token:** đánh dấu phiên vô hiệu hoặc kiểm tra `jti`/danh sách thu hồi nếu yêu cầu nghiệp vụ và kiến trúc hỗ trợ.

Không có một thời gian cache mặc định đúng cho mọi hệ thống. Quyền xuất dữ liệu, thay đổi role hay thao tác quản trị thường cần độ tươi chặt hơn đọc dữ liệu ít nhạy cảm. Trong thiết kế, phải ghi rõ **mục tiêu độ trễ thu hồi** và kiểm thử để chứng minh đạt mục tiêu đó.

Một quyết định `allow` đã cache cũng chỉ có ý nghĩa trong **phạm vi key đã xác định**. Không được dùng kết quả cho `document:read/doc-1` để cho phép `document:delete/doc-2`, hoặc dùng kết quả của tenant A cho tenant B. Nếu policy phụ thuộc trạng thái đối tượng, cần đưa phiên bản/thuộc tính tài nguyên vào phạm vi quyết định hoặc đánh giá lại.

## 8. Nâng mức xác thực và các bối cảnh đặc biệt

Một session hợp lệ có thể không đủ điều kiện cho mọi hành động. Ví dụ policy yêu cầu người dùng xác thực mạnh gần đây trước khi đổi chính sách hoặc xuất dữ liệu nhạy cảm.

- **Step-up authentication:** kiểm tra `auth_time`, phương thức và mức bảo đảm đã được hệ thống danh tính xác minh. Khi không đạt, yêu cầu luồng xác thực tăng cường phù hợp; sau đó cập nhật context dựa trên bằng chứng mới.
- **Đại diện/ủy quyền:** nếu nhân viên hỗ trợ thao tác thay người dùng, phân biệt **actor thực sự** và **subject được đại diện**, ghi bằng chứng ủy quyền, phạm vi và thời hạn. Không ghi log như thể chủ tài khoản trực tiếp thực hiện.
- **Service-to-service:** service account có thể không có interactive session. Context phải thể hiện workload identity, audience, scopes và quyền được ủy quyền, thay vì tạo `userId` giả hoặc coi service account là admin.
- **Tài khoản bị khóa/không còn hoạt động:** context phải xem xét trạng thái ở nguồn danh tính. Một session chưa hết hạn không có nghĩa tài khoản vẫn có thể truy cập.
- **Tác vụ nền:** job cần giữ hoặc tái xác minh quyền theo chính sách được xác định cho thời điểm thực thi, đặc biệt khi có khoảng cách dài từ lúc nhận request đến lúc truy cập dữ liệu. Không mượn token người dùng đã hết hạn rồi giả định quyền vẫn còn.

Mỗi trường hợp cần mô hình rõ ràng về chủ thể, bằng chứng và thời điểm kiểm quyền. Một “session context” dùng chung không có phân biệt actor, tenant và loại credential sẽ dễ dẫn tới cấp quyền quá rộng.

## 9. Bảo vệ session, token và authorization context

Bảo vệ context bắt đầu từ bảo vệ kênh tạo context:

**Với cookie session trên trình duyệt:** dùng HTTPS và thuộc tính `Secure`, `HttpOnly`, `SameSite` phù hợp; cân nhắc prefix cookie và giới hạn `Domain`/`Path`. Chống **CSRF** cho các request thay đổi trạng thái theo mô hình cookie và rủi ro thực tế; `SameSite` giúp giảm nguy cơ nhưng không phải biện pháp duy nhất trong mọi trường hợp. Tạo lại session ID sau đăng nhập hoặc nâng đặc quyền để hạn chế *session fixation*.

**Với Bearer token:** lưu và truyền theo thiết kế bảo mật của client; tránh đưa token vào URL, log, analytics hoặc lỗi trả về. Access token bị lộ thường cho phép người có token sử dụng trong phạm vi token còn hiệu lực, nên cần giới hạn tuổi thọ, audience, quyền và cơ chế thu hồi phù hợp. Không dùng refresh token làm access token để gọi API nghiệp vụ.

**Với context phía server:** không tin các header `X-User-Id`, `X-Role`, `X-Tenant-Id` là bằng chứng độc lập từ internet. Gateway có thể truyền thông tin danh tính cho service nội bộ nếu có kênh tin cậy, xác thực lẫn nhau và quy tắc xóa/ghi đè các header do client giả mạo; service sở hữu tài nguyên vẫn phải kiểm quyền đúng phạm vi.

**Với audit:** ghi hành động, tenant, kết quả `allow/deny`, phiên bản chính sách và `requestId` khi cần; bảo vệ log theo tenant và quyền truy cập. Không ghi token thô, cookie, secret hoặc toàn bộ thông tin cá nhân vào event. Nếu cần liên hệ phiên để điều tra, dùng định danh phiên nội bộ được kiểm soát và chính sách lưu giữ rõ ràng.

## 10. Lỗi thường gặp và cách phát hiện

| Sai lầm | Tình huống minh họa | Cách xử lý |
| --- | --- | --- |
| Dùng xác thực thay cho phân quyền | “Token hợp lệ nên cho phép xóa” | Tách authentication khỏi authorize theo action/resource |
| Tin role trong token quá lâu | Role đã bị gỡ nhưng token chứa `admin` | Kiểm tra quyền hiện hành hoặc áp dụng giới hạn độ tươi/thu hồi |
| Dùng role gộp của mọi tenant | `editor` ở B được dùng để sửa tài liệu A | Lấy role theo đúng tenant đã xác minh |
| Tin tenant từ request body | Client gửi `tenantId=B` và được quyền B | Đối chiếu membership ở server, ràng buộc truy vấn tài nguyên |
| Chỉ check role ở gateway | Route nội bộ hoặc worker bỏ qua kiểm quyền | PEP ở service thực thi và mỗi đường truy cập quan trọng |
| Tải tài nguyên rồi mới phát hiện sai tenant | Metadata chéo tenant xuất hiện trong cache/log | Scope tenant ở truy vấn hoặc lớp dữ liệu |
| Cache quyết định thiếu resource/action | `allow` cũ áp dụng cho đối tượng khác | Key đầy đủ; vô hiệu hóa và đánh giá lại đúng thời điểm |
| Không xét trạng thái phiên | Token ký hợp lệ của phiên đã bị thu hồi | Kiểm tra session/denylist/version theo yêu cầu thu hồi |
| Policy service lỗi thì cho qua | PDP timeout nhưng API trả dữ liệu | Fail closed; log lỗi và trả phản hồi hệ thống |
| Đổi tài nguyên sau bước check | Kiểm quyền trên version cũ rồi cập nhật version mới | Transaction, optimistic locking hoặc kiểm tra lại điều kiện |
| Dùng cùng context xuyên các request | Request tenant B ảnh hưởng request tenant A | Context bất biến, gắn với từng request/operation |
| Ghi access token trong audit | Secret nằm trong log tập trung | Allowlist trường log và redaction |

## 11. Ma trận kiểm thử session authorization context

Kiểm thử không dừng ở HTTP status; cần xác minh cả kết quả policy và dữ liệu/tác dụng phụ:

| Ca kiểm thử | Kỳ vọng |
| --- | --- |
| Thiếu token hoặc chữ ký sai | Không xây được principal; từ chối yêu cầu |
| Token hết hạn, sai issuer/audience | Không tạo context hợp lệ |
| Token còn hạn nhưng session đã thu hồi | Không cho phép thao tác |
| `session.userId` khác `token.sub` | Không chấp nhận phiên |
| User là `editor` tại B, `viewer` tại A | Chỉ cho sửa tài liệu B theo policy |
| User chọn tenant C không có membership | Từ chối trước khi truy cập dữ liệu tenant C |
| Tài liệu thuộc tenant B nhưng request scope A | Không thấy dữ liệu B, không rò metadata |
| Role bị thu hồi khi token chưa hết hạn | Quyết định thay đổi trong mục tiêu độ trễ thu hồi đã công bố |
| Policy engine timeout | Không cho phép mặc định; không có tác dụng phụ |
| ABAC chặn do classification hoặc trạng thái | Quyết định `deny` dù role rộng |
| Session không đủ mức xác thực cho hành động nhạy cảm | Yêu cầu xác thực tăng cường theo chính sách |
| Membership bị thay đổi khi cache còn sống | Cache bị vô hiệu hoặc hết hiệu lực trong giới hạn cho phép |
| Hai request đồng thời chọn hai tenant | Không lẫn tenant hoặc role giữa các context |
| Tài nguyên đổi version giữa check và update | Không cập nhật trái điều kiện đã kiểm |
| User A xem log của user/tenant B | Bị chặn bởi phân quyền riêng của audit |

Nên tạo dữ liệu thử gồm hai tenant, nhiều role, tài nguyên cùng ID tương tự nhau và một tài khoản có quyền khác nhau ở từng tenant. Ngoài các phép thử đơn lẻ, kiểm thử toàn luồng từ xác thực đến query và commit để phát hiện lỗi **BOLA/IDOR** (truy cập trái phép vào đối tượng qua định danh trực tiếp).

## 12. Bài tập thực hành

Một hệ thống bán hàng cho phép người dùng quản lý đơn hàng ở nhiều công ty. Lan có role `manager` trong tenant X và `viewer` trong tenant Y. Một access token của Lan còn hạn 30 phút; ngay sau khi đăng nhập, quản trị viên gỡ role `manager` ở X. Lan đồng thời gửi hai request:

1. `PATCH /tenants/X/orders/120` để đổi trạng thái đơn hàng.
2. `GET /tenants/Y/orders/840` để xem thông tin đơn hàng.

Hãy mô tả cách server lấy principal từ token, xác minh session, xác định tenant cho từng request, tải membership/role hiện hành, tìm tài nguyên trong đúng tenant và đánh giá action thích hợp. Quyết định nào được đưa ra nếu role ở X đã bị thu hồi? Vì sao role `manager` cũ trong JWT không đủ để cho phép `PATCH`? Nếu dịch vụ membership bị timeout, API phải xử lý thế nào?

**Gợi ý kiểm tra đáp án:** Với request X, quyền sửa phải phản ánh trạng thái role hiện hành theo mục tiêu thu hồi của hệ thống; server không được dùng claim `manager` đã lỗi thời làm chứng cứ duy nhất. Với request Y, server xét role `viewer` cùng chính sách `order:read` và tài nguyên của Y. Hai request có context tenant riêng; lỗi tải membership không được biến thành quyền mặc định.

**Điểm cần ghi nhớ:** Session và token cung cấp bằng chứng để nhận diện người gửi, trong khi **authorization context** tập hợp các thông tin đã xác minh cần cho quyết định quyền tại thời điểm thao tác. Đánh giá đầy đủ **subject, action, resource, context** trên server, giữ quyền tenant tách biệt, kiểm soát độ tươi của dữ liệu quyền và kiểm thử các tình huống thu hồi là nền tảng để hạn chế truy cập trái phép trong ứng dụng nhiều phiên và nhiều tenant.
