# Bearer token context: từ access token đến quyết định phân quyền API

Trong một ứng dụng SaaS, Lan đăng nhập vào tenant `T1` và gọi `GET /tenants/T1/documents/D42` bằng access token trong HTTP header `Authorization: Bearer ...`. API có thể xác minh chữ ký của JWT và kết luận token hợp lệ, nhưng điều đó **không đồng nghĩa** Lan có quyền đọc tài liệu `D42`. Tài liệu có thể thuộc tenant `T2`, đã chuyển sang chủ sở hữu khác, được đánh dấu `restricted` hoặc role của Lan đã bị thu hồi từ sau khi token được phát hành.

**Bearer token context** là tập thông tin được API **xác minh và chuẩn hóa** từ bearer access token và các nguồn server đáng tin cậy để biết ai hoặc ứng dụng nào đang gọi, token cấp cho API nào, scope nào, ở tenant nào và còn điều kiện gì phải kiểm tra. Ngữ cảnh này là **đầu vào** của authorization, chứ không phải một tấm vé cho phép mọi thao tác mà client yêu cầu.

Bài thuộc chương **API authorization** của module `SECURITY_AUTHORIZATION_FUNDAMENTALS`. Ta vận dụng mô hình **subject – action – resource – context**, phân biệt authentication với quyết định cấp quyền, kết hợp RBAC, ABAC, quyền trên từng đối tượng và tenant; mọi quyết định được thực thi tại server, quản lý chính sách, kiểm toán và kiểm thử đường truy cập trái quyền.

> **Nguyên tắc:** Sở hữu một bearer token hợp lệ chỉ chứng minh request đang trình một **access credential** mà API có thể chấp nhận theo profile của nó. Quyền thực hiện operation phải xét **issuer, audience, token type, scope, principal hiện hành, action, tenant, resource, policy và ngữ cảnh**; không bao giờ dựa đơn độc vào một claim `role=admin` hoặc `tenantId=T1`.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích cơ chế **bearer token**: ai sở hữu token đều có thể sử dụng token nếu không có ràng buộc bên gửi; nhận biết rủi ro lộ và phát lại token.
2. Phân biệt **OAuth access token**, **ID token**, **refresh token** và **API key**; hiểu access token có thể là **JWT hoặc opaque token**.
3. Kiểm tra token ở server theo **issuer, audience, signature hoặc introspection, expiration, not-before, token kind/profile, scope** và các ràng buộc được cấu hình.
4. Xây dựng **request authorization context** đáng tin cậy cho **user token** và **service/client-credentials token**, không nhầm client với user hoặc platform admin với tenant admin.
5. Kết hợp token scope với **RBAC/ABAC**, membership, resource owner/ACL và trạng thái tại server; chống BOLA/IDOR và BFLA.
6. Viết ví dụ TypeScript/PEP cho API đa tenant, xác minh quyền trước side effect, xử lý thu hồi, cache, TOCTOU, audit và ma trận kiểm thử.

## 2. Bearer token là gì?

HTTP thường truyền access token theo sơ đồ:

```http
GET /tenants/T1/documents/D42 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
```

Từ `Bearer` nêu **cách trình token**: theo cơ chế bearer thông thường, người nào lấy được giá trị token hợp lệ đều có thể **trình lại** nó mà không phải chứng minh thêm việc nắm một khóa riêng. Vì vậy, bảo mật token **khi lưu, khi truyền, khi ghi log và khi thu hồi** là một phần trực tiếp của bảo mật API.

### 2.1. Token không phải session thông thường, cũng không phải permission cuối

Một access token có thể giúp API xác minh **được phát bởi authority nào, cho resource server nào, đại diện user/client nào và với scope nào**. API sau đó phải đánh giá thêm permission nghiệp vụ.

| Thành phần | Trả lời câu hỏi | Không tự chứng minh |
| --- | --- | --- |
| **Authentication/token validation** | Access token hợp lệ cho API này không? | Subject được đọc mọi object |
| **Token scope** | Client đã được trao khả năng API nào ở mức thô? | Có role/ACL trên một record cụ thể |
| **User membership/role** | User giữ quyền gì ở tenant hiện hành? | Được truy cập đối tượng ngoài quan hệ owner/ACL |
| **Object/field policy** | User được read/update/export đối tượng/trường nào? | Token còn chưa bị thu hồi |
| **PEP server-side** | Có thực sự chặn nếu không đủ các điều kiện? | Client-side UI đã ẩn nút |

Ví dụ token có scope `documents:read` nhưng user không được đọc tài liệu `D99` của tenant khác. Đó là request **đủ scope token nhưng thiếu authorization trên object**.

### 2.2. Các loại token hoặc credential dễ bị nhầm

| Loại | Mục đích chính | API nên làm gì? |
| --- | --- | --- |
| **OAuth access token** | Truy cập resource API được chỉ định, trong quyền/scope đã cấp | Kiểm tra theo access-token profile; tiếp tục kiểm tra authorization |
| **OpenID Connect ID token** | Chứng thực sự kiện đăng nhập và danh tính cho client/RP | **Không chấp nhận thay access token** tại resource API |
| **Refresh token** | Lấy access token mới tại authorization server | **Không dùng gọi business API** |
| **API key** | Credential của ứng dụng/tích hợp theo thiết kế riêng | Không tự xử lý như OAuth bearer access token nếu không có contract |
| **Delegation/support token** | Quyền ủy quyền/đại diện có phạm vi và thời hạn | Phải gắn actor, represented subject, grant, action và policy riêng |

Một API **không** nên nhận mọi JWT chỉ vì chúng cùng có ba phần phân cách bằng dấu chấm. ID token thường có `aud` dành cho **client application**, còn access token dành cho **resource server/API**. Nhầm audience có thể tạo lỗi **token substitution**.

### 2.3. JWT và opaque access token

Access token có hai cách biểu diễn thường gặp:

| Kiểu | API cần làm | Đặc điểm |
| --- | --- | --- |
| **JWT access token** | Xác minh chữ ký/cấu trúc, issuer, audience, thời gian, token profile và claims cần thiết | API có thể xác minh cục bộ, nhưng claim có thể **lỗi thời** cho tới khi token hết hạn hoặc có cơ chế revoke |
| **Opaque access token** | Gọi introspection/tra token store đáng tin cậy để xác minh `active`, client, subject, scope, audience và expiry | Phụ thuộc nguồn tra cứu/độ tươi; không được xem chuỗi opaque như một ID user |

**Không phải OAuth access token nào cũng là JWT**; format của token phụ thuộc authorization server và hợp đồng với resource server. Client không nên dựa vào việc decode access token để quyết định hiển thị hay quyền.

### 2.4. Token dạng JWT không phải dữ liệu được mã hóa mặc định

Một JWT có thể gồm:

```text
BASE64URL(header).BASE64URL(payload).BASE64URL(signature)
```

Phần payload của **JWS ký số** thường **có thể đọc** bằng cách giải mã Base64URL; chữ ký bảo vệ tính toàn vẹn/nguồn phát hành, **không bảo vệ bí mật nội dung**. Không nhét mật khẩu, access token khác, số tài khoản nhạy cảm hoặc dữ liệu cá nhân không cần thiết vào JWT. JWT cũng có thể được mã hóa ở profile khác (JWE), nhưng không được giả định token access thông thường của mình đã được mã hóa.

## 3. Thông tin nào tạo nên bearer token context?

Một token sau khi được xác minh có thể chứa:

```json
{
  "iss": "https://identity.example.test/",
  "sub": "usr_lan",
  "aud": "https://api.example.test/",
  "exp": 1796151600,
  "nbf": 1796148000,
  "iat": 1796148000,
  "jti": "at_2f8e",
  "client_id": "app_portal",
  "scope": "documents:read documents:update",
  "tenant_id": "T1"
}
```

**Đây là payload minh họa, không phải token thật.** Các claim như `client_id`, `scope` và `tenant_id` phụ thuộc profile của authorization server; không phải JWT nào cũng có chúng. Giá trị thời gian là **giây Unix**, không phải mili-giây JavaScript.

### 3.1. Nhóm claim cốt lõi

| Claim/trường | Ý nghĩa điển hình | Kiểm soát cần có |
| --- | --- | --- |
| `iss` | Issuer phát token | Khớp **issuer tin cậy, được cấu hình cố định** |
| `aud` | Resource server/API được phép nhận token | **API hiện tại phải nằm trong audience** được chấp nhận |
| `sub` | Subject của token | Xác định user/service theo token profile, không tự là role |
| `exp` | Thời điểm token hết hạn | Chấp nhận trước hạn, không coi token hết hạn là permit |
| `nbf` | Thời điểm token chưa được dùng trước mốc | Chặn token trước hiệu lực, trừ clock tolerance được kiểm soát |
| `iat` | Thời điểm phát hành | Có thể giới hạn token age nếu policy yêu cầu; không thay expiry |
| `jti` | ID token, nếu có | Phục vụ điều tra/revocation/replay theo thiết kế; không tự chống replay |
| `client_id` / `azp` | Client/authorized party theo profile | Xác minh trong đúng ngữ nghĩa của token profile |
| `scope` / `scp` | Phạm vi API mà token được trao | Parse theo profile; scope không thay object ACL |
| `tenant_id` | Hint/ranh giới tenant trong token khi có | Chỉ tin sau validation; vẫn phải kiểm tra resource/membership |

Một ứng dụng có thể cần thêm `auth_time`, `acr`, `amr`, `sid`, `act` hoặc thông tin sender constraint, nhưng ý nghĩa của chúng phải được **định nghĩa trong profile tin cậy**. API không được lấy một claim có tên giống nhau từ nhiều issuer mà mặc định semantics giống nhau.

### 3.2. Claim nào là chứng cứ, claim nào là dữ liệu kiểm tra bổ sung?

- **Issuer/audience/signature/expiry/token type** là căn cứ xác định API có thể **tiếp nhận token** hay không.
- **Subject/client/scope/tenant binding** giúp thiết lập **ngữ cảnh request đã xác minh**.
- **Role/membership/ACL/owner/classification/status** có thể nằm ở token hoặc ở hệ thống khác, nhưng permission cuối phải dựa trên **nguồn đang có thẩm quyền và mức độ tươi phù hợp**.
- **Context rủi ro/MFA/session** có thể thay đổi sau khi phát hành token; claim cũ không tự chứng minh tình trạng thiết bị hay session hiện tại.

Ví dụ token ký hợp lệ chứa `roles=["tenant_admin"]`, nhưng membership hiện hành của Lan ở `T1` đã bị thu hồi. API phải xử lý theo chính sách revocation; không cho claim cũ tự mở lại quyền.

### 3.3. Tenant trong token không tự cấp quyền mọi tài nguyên của tenant

Giả sử `tenant_id=T1` được ký và xác minh. Điều này có thể ràng buộc token dùng trong **T1**, nhưng **không** chứng minh user được đọc bất kỳ record T1 nào. Còn cần xét:

1. User còn là member active của T1 không?
2. Action của API có được scope token và role/permission nghiệp vụ cho phép không?
3. Document thực có thuộc T1 không, và user có owner/ACL/relationship hợp lệ không?
4. Classification, resource status, MFA/approval và deny rule có đang chặn không?

Với user được tham gia nhiều tenant, có hai mô hình:

- **Tenant-bound token:** token gắn một tenant; đổi tenant cần một token hoặc bước chọn tenant có thẩm quyền phù hợp.
- **Multi-tenant token:** token không khóa vào một tenant hoặc mang tập scope rộng được định nghĩa rõ; API phải chọn tenant bằng **server-confirmed membership** và policy từng object.

Trong cả hai mô hình, `X-Tenant-Id` hoặc đường dẫn `/tenants/T2` chỉ có thể đóng vai trò **tenant được yêu cầu**, **không phải bằng chứng được cấp quyền ở T2**.

## 4. Chuỗi xử lý: từ Authorization header đến PEP

```mermaid
flowchart TD
    C[Client gửi Authorization Bearer] --> E[API/Edge: TLS, parse token]
    E --> V[Verifier/introspection theo API profile]
    V --> K{Chữ ký/active, iss, aud, exp, nbf, type hợp lệ?}
    K -->|Không hoặc lỗi| X[401 / chặn, không đọc tài nguyên]
    K -->|Có| A[Context principal + client + scopes đã xác minh]
    A --> R[PIP: role, membership, ACL, resource, session]
    R --> P[PDP: subject action resource context]
    P --> D{PERMIT và nghĩa vụ đạt?}
    D -->|Không| F[403/404 hoặc fail-closed]
    D -->|Có| W[PEP thực thi read/write có scope và điều kiện]
    W --> L[Audit kết quả thực]
```

Đây là **hai ranh giới riêng**: xác minh **credential** rồi đánh giá **permission nghiệp vụ**. Middleware chỉ xác minh JWT nhưng cho mọi endpoint chạy tiếp là **authentication-only**, chưa phải API authorization.

### 4.1. Bước A: lấy bearer token đúng cách

API thường nhận token trong header:

```http
Authorization: Bearer <access-token>
```

Thực thi parser đúng hợp đồng: một authorization scheme được hỗ trợ, một token đúng định dạng, từ chối các header lặp hoặc mơ hồ, không lấy giá trị từ query string hoặc body nếu API không định nghĩa phương thức đó. Khi đi qua proxy/load balancer, xác minh header forwarding và loại bỏ header identity/client claims không đáng tin.

**Không** đặt access token trong URL như `GET /document?access_token=...`: URL có thể xuất hiện trong browser history, referer, access log, analytics hoặc link được chia sẻ. Luôn truyền token qua **HTTPS/TLS**; không ghi lại token nguyên văn trong log hay thông báo lỗi.

### 4.2. Bước B: xác minh credential và token profile

Với **JWT access token**, tối thiểu:

1. Chỉ tin **issuer cấu hình trước**; không tin `iss` chưa xác minh để tự cấp quyền hoặc chọn arbitrary JWKS.
2. Dùng thư viện xác minh JWT đáng tin cậy, **khóa danh sách thuật toán** cho profile; từ chối `alg=none`/algorithm confusion và khóa sai loại.
3. Lấy khóa ký từ JWKS/cấu hình **được tin cậy** của issuer; xử lý key rotation và cache có giới hạn, không tự tải URL `jku`/`x5u` attacker chỉ định.
4. Bắt buộc token đúng `aud` của API, `iss`, `exp` và `nbf` theo profile; xác minh chữ ký trước khi tin các claim.
5. Phân biệt **access-token profile** với ID token/refresh token; với JWT access token định dạng chuyên biệt, xác minh `typ`/token-use/required claims theo thỏa thuận của issuer.
6. Kiểm tra `scope`/`scp`, client/authorized party và sender constraint nếu profile yêu cầu; không dùng claim lạ làm quyền business.

Với **opaque token**, API gọi introspection/token store có xác thực server-to-server và kiểm tra `active`, `audience/resource`, client, subject, scope, expiry và những claim profile bắt buộc. Một response `active=true` không tự cấp quyền đọc document D42; API vẫn cần PDP.

**Clock skew:** một token verifier có thể cho phép một tolerance nhỏ với `exp`/`nbf` để xử lý đồng hồ lệch, nếu đã được đánh giá rủi ro. Tolerance **không phải** cơ chế gia hạn vô hạn cho delegation, approval hoặc tenant grant nghiệp vụ; các thời hạn này cần ngữ nghĩa riêng.

### 4.3. Bước C: chuẩn hóa ngữ cảnh đã xác minh

Sau khi xác minh token, ứng dụng có thể dựng một cấu trúc server-side:

```ts
type VerifiedTokenContext = Readonly<{
  issuer: string;
  audience: readonly string[];
  tokenSubject: string;
  clientId: string;
  tokenKind: "user" | "service";
  scopes: readonly string[];
  boundTenantId: string | null;
  expiresAtMs: number;
  tokenId: string | null;
}>;
```

**Quan trọng:** cấu trúc trên chỉ được tạo sau khi thư viện xác minh credential trả thành công theo profile. Không nhận JSON cùng cấu trúc từ frontend rồi coi là `VerifiedTokenContext`. Tên field `boundTenantId` diễn đạt một ràng buộc **đã xác minh**, không phải claim tenant tùy ý chưa có semantics.

### 4.4. Bước D: bổ sung dữ liệu sống và quyết định permission

```text
Verified token context
  + principal hiện hành (active, membership, tenant scope)
  + action cố định từ API route
  + resource thật từ repository (tenant, owner, status, classification)
  + ACL/relationship và field policy hiện hành
  + session/MFA/risk/policy epoch
  -> PDP: PERMIT hoặc DENY
  -> PEP: chặn hoặc thực thi đúng nghĩa vụ
```

Không để client chọn `action="read"` trong body rồi dùng nó để authorize endpoint `DELETE`. **Action phải được ánh xạ tại server** từ operation nghiệp vụ thực sự.

## 5. Token scope, RBAC, ABAC và object permission kết hợp thế nào?

Một thiết kế rõ ràng dùng điều kiện dạng:

```text
ALLOW(subject, action, resource, context) nếu:
  accessToken hợp lệ cho API này
  AND token scope bao phủ action
  AND principal hiện hành active
  AND membership + role/permission của principal đúng tenant
  AND resource thuộc tenant scope được phép
  AND object/field ACL hoặc quan hệ phù hợp
  AND ABAC (status, classification, MFA, policy...) đạt
  AND không có deny rule/obligation chưa đáp ứng
OTHERWISE DENY
```

### 5.1. Scope của access token khác role của user

| Tình huống | Token scope | Role/ACL hiện hành | Kết quả |
| --- | --- | --- | --- |
| Lan đọc D42 được share | `documents:read` | Member T1, có read D42 | Có thể **PERMIT** |
| Lan đọc D42, thiếu scope | Chỉ `documents:write` | Có read D42 | **DENY** do token thiếu scope đọc |
| Lan đọc D99 thuộc T2 | `documents:read` | Chỉ có permission T1 | **DENY** cross-tenant |
| Lan sửa D42 nhưng chỉ viewer | `documents:write` | Viewer, không có update permission | **DENY** |
| Lan sửa D42 sau khi bị revoke editor | `documents:write` | Role/ACL đã thu hồi | **DENY** theo revocation contract |
| Service token gọi API user-only | `documents:read` | Không có principal user | **DENY** nếu operation yêu cầu user |

**Scope không phải permission object** và cũng không đồng nghĩa claim `role`. Scope phản ánh **khả năng token đã được trao** theo OAuth; role/ACL phản ánh **quyền nghiệp vụ của subject** tại tenant/resource. Cả hai phải đạt nếu policy yêu cầu.

### 5.2. User token khác service token

**User-delegated access token** thường có user `sub` và thông tin client theo profile; API có thể đánh giá quyền user trên resource. **Client-credentials access token** thường đại diện cho **client/service** chứ không có user đang đăng nhập; `sub` có thể là client identity theo issuer profile.

Không tự tạo một user giả `admin` cho mọi service token. Với service account cần một policy **machine principal** riêng: client được phép thực hiện action nào, tenant nào, resource nào, vì mục đích nào, có cần on-behalf-of/delegation không. mTLS xác minh service gọi nhau **không đồng nghĩa** có permission business của user cuối.

### 5.3. On-behalf-of và impersonation không được tráo actor

Khi API trung gian gọi downstream thay người dùng, cần giữ **actor/client thực** và **subject được đại diện** theo profile token exchange/delegation được tin cậy. Không tự phát JWT có `sub=usr_lan` từ service nội bộ chỉ vì header `X-User-Id=usr_lan`. Downstream phải hiểu ai là caller, token audience nào, grant có scope gì và có cho hành động thay user hay không.

### 5.4. Multi-tenant: token hợp lệ ở T1 không phải vé vào T2

```http
GET /tenants/T2/documents/D99 HTTP/1.1
Authorization: Bearer <valid-access-token-for-T1>
```

Server phải so tenant token (nếu token được bound), membership thực và `document.tenantId`. Việc D99 tồn tại hoặc ID có thể đoán được không cho phép sử dụng scope `documents:read` của T1 để đọc nó. Cùng tenant cũng chưa đủ nếu tài liệu private đòi owner/ACL.

## 6. TypeScript: xác minh bearer access token tại ranh giới API

Ví dụ dùng cấu hình **JWT access token ký bất đối xứng** do một issuer tin cậy phát hành. Với hệ thống dùng opaque token, thay phần verify JWT bằng introspection, **không** tự thử parse opaque string như JWT. Library xác minh phải đáng tin cậy; **không tự viết lại thuật toán mật mã** hoặc chỉ gọi `decodeJwt()` để tin claims.

### 6.1. Trích bearer header, chọn verifier theo profile

```ts
// Pseudocode/TypeScript với jose; issuer/audience/JWKS được
// cố định bằng cấu hình server (không lấy từ JWT hoặc query).
import { createRemoteJWKSet, jwtVerify } from "jose";

const ISSUER = "https://identity.example.test/";
const AUDIENCE = "https://api.example.test/";
const JWKS = createRemoteJWKSet(
  new URL("https://identity.example.test/.well-known/jwks.json")
);

function extractBearerAuthorization(header: unknown): string | null {
  if (typeof header !== "string") return null;
  // Parser strict minh họa; production cần xử lý trùng header và
  // ngữ pháp HTTP đúng tiêu chuẩn tại gateway/framework.
  const result = /^Bearer ([A-Za-z0-9\-._~+/]+=*)$/i.exec(header);
  return result ? result[1] : null;
}

type VerifiedAccessContext = Readonly<{
  issuer: string;
  audience: readonly string[];
  subjectId: string;
  clientId: string;
  tokenKind: "user" | "service";
  scopes: readonly string[];
  tenantBinding: string | null;
  issuedAtMs: number | null;
  expiresAtMs: number;
  tokenId: string | null;
}>;

async function verifyJwtBearerForApi(
  authorizationHeader: unknown
): Promise<VerifiedAccessContext> {
  const token = extractBearerAuthorization(authorizationHeader);
  if (!token) throw new Error("MISSING_OR_MALFORMED_BEARER");

  const { payload, protectedHeader } = await jwtVerify(token, JWKS, {
    issuer: ISSUER,
    audience: AUDIENCE,
    algorithms: ["RS256"],
    clockTolerance: "30s",
  });

  // Chỉ chấp nhận profile JWT access token quy định cho API này.
  // Nếu issuer dùng profile khác, thay điều kiện theo contract được duyệt.
  if (protectedHeader.typ !== "at+jwt" &&
      protectedHeader.typ !== "application/at+jwt") {
    throw new Error("WRONG_TOKEN_TYPE");
  }
  if (typeof payload.sub !== "string" || !payload.sub ||
      typeof payload.exp !== "number" ||
      !Number.isSafeInteger(payload.exp) ||
      typeof payload.client_id !== "string" ||
      !payload.client_id || typeof payload.iat !== "number") {
    throw new Error("MISSING_REQUIRED_ACCESS_TOKEN_CLAIMS");
  }

  // Token kind là thuộc tính được issuer contract xác định;
  // không suy ra user chỉ vì có trường sub.
  const kind = payload.token_kind;
  if (kind !== "user" && kind !== "service") {
    throw new Error("UNSUPPORTED_TOKEN_KIND");
  }
  const scopeValue = payload.scope;
  if (typeof scopeValue !== "string") {
    throw new Error("INVALID_SCOPE_FORMAT");
  }
  const scopes = scopeValue.split(" ").filter(Boolean);
  const tenantValue = payload.tenant_id;
  if (tenantValue !== undefined &&
      (typeof tenantValue !== "string" || !tenantValue)) {
    throw new Error("INVALID_TENANT_CLAIM");
  }

  return {
    issuer: ISSUER,
    audience: [AUDIENCE],
    subjectId: payload.sub,
    clientId: payload.client_id,
    tokenKind: kind,
    scopes,
    tenantBinding: typeof tenantValue === "string" ? tenantValue : null,
    issuedAtMs: typeof payload.iat === "number" ? payload.iat * 1000 : null,
    expiresAtMs: payload.exp * 1000,
    tokenId: typeof payload.jti === "string" ? payload.jti : null,
  };
}
```

**Giới hạn của ví dụ:** `token_kind` là claim **tự định nghĩa trong profile giả định**, không phải claim tiêu chuẩn có mặt ở mọi OAuth issuer. Code minh họa một hợp đồng **chỉ** chấp nhận `scope` là chuỗi; nếu issuer dùng `scp` dạng mảng, cần một profile được review và parser riêng. Cấu hình `RS256` chỉ phù hợp khi issuer đã thỏa thuận dùng thuật toán ấy; không tùy tiện đổi sang bất kỳ `alg` nào token tự đề nghị.

Thư viện xác minh phải thực sự kiểm tra chữ ký và các điều kiện thời gian; API vẫn cần kiểm tra **issuer/audience/required claims/token type** theo profile. Trong production bổ sung: giới hạn kích thước token, bảo vệ header trùng, JWKS timeout/cache/key rotation, client allowlist khi cần, token revocation và log lỗi an toàn. Với `iss` lạ, `kid` không xác minh được hay verifier/JWKS lỗi, phải **không tạo VerifiedAccessContext**.

### 6.2. Không cho client quyết định loại token

Nếu API cần hỗ trợ cả JWT và opaque token, hãy chọn cách phân loại theo **cấu hình issuer/endpoint hoặc cơ chế đã được thiết kế bảo mật**. Không dùng logic:

```ts
// SAI: bỏ xác minh chữ ký nếu string decode được.
const claims = decodeJwt(token);
return { subjectId: claims.sub, scopes: claims.scope };

// SAI: JWT verify lỗi thì thử một đường auth yếu hơn và vẫn PERMIT.
try {
  return await verifyJwt(token);
} catch {
  return { subjectId: "anonymous", role: "admin" };
}
```

Đối với opaque token, introspection phải được gọi qua kênh có xác thực và có hợp đồng response rõ ràng; một token không được issuer nhận là `active` thì phải bị từ chối. Nếu hệ thống có nhiều issuer, phải tách trust configuration và profile để tránh token từ môi trường test/tenant khác bị dùng nhầm ở production.

### 6.3. Mã trạng thái khi token chưa qua ranh giới xác thực

Nếu thiếu bearer header, token hỏng, token sai audience hoặc đã hết hạn, API thường trả `401 Unauthorized` với challenge theo hợp đồng, ví dụ:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="documents-api", error="invalid_token"
Content-Type: application/json

{"error":"invalid_token"}
```

Không trả nguyên JWT, danh sách claim hay chi tiết khóa ký trong response. `401` nói API **chưa chấp nhận credential**; `403` thường dùng khi access token hợp lệ nhưng principal **không đủ quyền** cho operation. Với object ngoài scope, có thể trả `404` để hạn chế lộ sự tồn tại theo một contract nhất quán.

## 7. TypeScript: PDP kết hợp token context với quyền object hiện hành

Ví dụ tiếp theo chỉ xét **user access token**. API khác xử lý service token bằng policy dành cho machine principal; không giả user từ client credentials.

### 7.1. Actor, tenant membership, tài liệu và quan hệ

```ts
type Action = "document:read" | "document:update" | "document:export";
type Role = "viewer" | "editor" | "tenant_admin";
type Relation = "viewer" | "editor";

const REQUIRED_SCOPE: Readonly<Record<Action, string>> = {
  "document:read": "documents:read",
  "document:update": "documents:write",
  "document:export": "documents:export",
};

type User = Readonly<{
  id: string;
  active: boolean;
  restrictedClearance: boolean;
}>;

type Membership = Readonly<{
  userId: string;
  tenantId: string;
  active: boolean;
  roles: readonly Role[];
  version: number;
}>;

type Document = Readonly<{
  id: string;
  tenantId: string;
  ownerId: string;
  visibility: "private" | "tenant";
  status: "draft" | "published" | "archived";
  classification: "standard" | "restricted";
  locked: boolean;
  version: number;
}>;

type ObjectGrant = Readonly<{
  tenantId: string;
  documentId: string;
  userId: string;
  relation: Relation;
  active: boolean;
  version: number;
}>;

type AuthzEnvironment = Readonly<{
  nowMs: number;
  mfaVerifiedAtMs: number | null;
  policyVersion: string;
}>;

type Decision =
  | { effect: "PERMIT"; basis: string }
  | { effect: "DENY"; reason: string };

function recentMfa(verifiedAt: number | null, now: number): boolean {
  return verifiedAt !== null && Number.isFinite(verifiedAt) &&
    Number.isFinite(now) && verifiedAt <= now &&
    now - verifiedAt <= 5 * 60_000;
}
```

Ngữ cảnh token đã được xác minh được truyền vào PDP **không kèm bearer raw**. PIP phải nạp `User`, `Membership`, `Document` và `ObjectGrant` từ store có thẩm quyền, với cơ chế version/revocation đáp ứng yêu cầu nghiệp vụ.

### 7.2. Hàm quyết định theo token + user + action + tenant + resource

```ts
function authorizeDocumentRequest(
  token: VerifiedAccessContext | null,
  user: User | null,
  membership: Membership | null,
  document: Document,
  objectGrant: ObjectGrant | null,
  action: Action,
  env: AuthzEnvironment,
): Decision {
  const deny = (reason: string): Decision => ({ effect: "DENY", reason });
  if (!token || token.tokenKind !== "user" ||
      !Number.isFinite(env.nowMs) || !env.policyVersion) {
    return deny("INVALID_USER_TOKEN_CONTEXT");
  }
  // Check expiry như defense in depth; verifier đã kiểm tra token.
  if (!Number.isFinite(token.expiresAtMs) ||
      env.nowMs >= token.expiresAtMs) {
    return deny("ACCESS_TOKEN_EXPIRED");
  }
  if (!user?.active || user.id !== token.subjectId) {
    return deny("SUBJECT_NOT_CURRENT");
  }
  if (!Object.prototype.hasOwnProperty.call(REQUIRED_SCOPE, action)) {
    return deny("UNKNOWN_ACTION");
  }
  if (!token.scopes.includes(REQUIRED_SCOPE[action])) {
    return deny("TOKEN_SCOPE_MISSING");
  }
  // Tenant-bound access token không được dùng ở tenant khác.
  if (token.tenantBinding !== null &&
      token.tenantBinding !== document.tenantId) {
    return deny("TOKEN_TENANT_MISMATCH");
  }
  if (!membership?.active || membership.userId !== user.id ||
      membership.tenantId !== document.tenantId) {
    return deny("NO_ACTIVE_TENANT_MEMBERSHIP");
  }

  // ABAC bắt buộc áp cho tất cả các action.
  if (document.status === "archived") return deny("RESOURCE_ARCHIVED");
  if (document.classification === "restricted" &&
      !user.restrictedClearance) {
    return deny("CLASSIFICATION_DENIED");
  }

  const relation = objectGrant?.active &&
    objectGrant.userId === user.id &&
    objectGrant.tenantId === document.tenantId &&
    objectGrant.documentId === document.id
      ? objectGrant.relation : null;
  const owner = document.ownerId === user.id;
  const canRead = owner || document.visibility === "tenant" ||
    relation === "viewer" || relation === "editor";

  if (action === "document:read") {
    return canRead ? { effect: "PERMIT", basis: "read-policy" }
      : deny("READ_OBJECT_PERMISSION_MISSING");
  }
  if (action === "document:update") {
    if (!membership.roles.includes("editor")) {
      return deny("EDITOR_ROLE_MISSING");
    }
    if (!owner && relation !== "editor") {
      return deny("UPDATE_OBJECT_PERMISSION_MISSING");
    }
    if (document.status !== "draft" || document.locked) {
      return deny("RESOURCE_NOT_EDITABLE");
    }
    return { effect: "PERMIT", basis: "update-policy" };
  }
  if (action === "document:export") {
    // Ví dụ: xuất dữ liệu nhạy cảm hơn đọc, chỉ admin T1 có quyền
    // đọc chính object và MFA mới được export.
    if (!membership.roles.includes("tenant_admin") || !canRead) {
      return deny("EXPORT_ROLE_OR_OBJECT_PERMISSION_MISSING");
    }
    if (!recentMfa(env.mfaVerifiedAtMs, env.nowMs)) {
      return deny("FRESH_MFA_REQUIRED");
    }
    return { effect: "PERMIT", basis: "export-policy" };
  }

  return deny("UNKNOWN_ACTION");
}
```

**Điểm cần thấy:**

1. `scope=documents:read` trong token **không** vượt ACL/owner; role `editor` **không** vượt tenant; owner cũng bị chặn bởi resource state/classification.
2. `token.tenantBinding` nếu có, phải khớp tenant của **resource đã tải**; membership cũng phải đúng user và tenant.
3. `document:export` yêu cầu **scope riêng + quyền object + tenant admin + MFA mới**. Có read permission không suy ra export.
4. API không sử dụng `role` từ request body hoặc giả định mọi `sub` đều là user.
5. Claim token có thể đã cũ; membership/ACL và các thuộc tính có khả năng thay đổi phải được lấy từ nguồn có độ tươi thích hợp.

**Giới hạn:** ví dụ không xử lý mọi loại policy (legal hold, department, field-level mask, deny rule riêng, service principals, external guests). Quy tắc owner/editor/tenant_admin chỉ là **chính sách minh họa**. Thời điểm token hết hạn ở PDP được kiểm tra nghiêm ngặt; token verifier có thể có clock tolerance nhỏ theo profile, nhưng permission nghiệp vụ vẫn phải đáp ứng thời hạn thực tế đã cam kết.

### 7.3. Thử token hợp lệ nhưng permission không đủ

```ts
const now = Date.parse("2026-12-01T03:00:00Z");
const tokenContext: VerifiedAccessContext = {
  issuer: "https://identity.example.test/",
  audience: ["https://api.example.test/"],
  subjectId: "usr_lan",
  clientId: "app_portal",
  tokenKind: "user",
  scopes: ["documents:read", "documents:write"],
  tenantBinding: "T1",
  issuedAtMs: now - 60_000,
  expiresAtMs: now + 10 * 60_000,
  tokenId: "at_2f8e",
};
const lan: User = {
  id: "usr_lan", active: true, restrictedClearance: false,
};
const member: Membership = {
  userId: "usr_lan", tenantId: "T1", active: true,
  roles: ["editor"], version: 8,
};
const doc: Document = {
  id: "D42", tenantId: "T1", ownerId: "usr_lan",
  visibility: "private", status: "draft",
  classification: "standard", locked: false, version: 7,
};
const env: AuthzEnvironment = {
  nowMs: now, mfaVerifiedAtMs: null,
  policyVersion: "documents-authz-v4",
};

authorizeDocumentRequest(
  tokenContext, lan, member, doc, null, "document:update", env
);
// PERMIT: token có scope write; Lan còn editor T1 và owner D42.

authorizeDocumentRequest(
  tokenContext, lan, member, { ...doc, tenantId: "T2" },
  null, "document:read", env
);
// DENY: TOKEN_TENANT_MISMATCH, token T1 không được dùng tại T2.

authorizeDocumentRequest(
  tokenContext, lan, { ...member, active: false }, doc,
  null, "document:read", env
);
// DENY: NO_ACTIVE_TENANT_MEMBERSHIP dù token chưa hết hạn.

authorizeDocumentRequest(
  tokenContext, lan, member, { ...doc, ownerId: "usr_binh" },
  null, "document:update", env
);
// DENY: UPDATE_OBJECT_PERMISSION_MISSING.

authorizeDocumentRequest(
  tokenContext, lan, member, doc, null, "document:export", env
);
// DENY: TOKEN_SCOPE_MISSING vì access token không có export scope.

authorizeDocumentRequest(
  tokenContext, lan, member, doc, null, "document:read",
  { ...env, nowMs: tokenContext.expiresAtMs }
);
// DENY: ACCESS_TOKEN_EXPIRED.
```

Những snapshot TypeScript này **không tự chứng minh dữ liệu gốc đáng tin**. Trong API thực tế, `VerifiedAccessContext` chỉ được phát hành từ verifier/introspection, còn `User`, `Membership`, `Document` và ACL chỉ lấy từ PIP/repository đã xác minh.

## 8. Gắn bearer context vào HTTP API, không để bypass PEP

### 8.1. Tách middleware xác thực token và authorization tài nguyên

```ts
// Pseudocode minh họa pipeline; các service phải được ứng dụng triển khai.
app.get("/tenants/:tenantId/documents/:documentId",
  requireVerifiedBearerAccessToken, async (req, res) => {
    try {
      // Middleware đã xác minh JWT hoặc introspection và đặt
      // accessContext chỉ đọc trong request, không từ client body.
      const token = req.auth.accessContext as VerifiedAccessContext;
      if (token.tokenKind !== "user") return res.sendStatus(403);

      const user = await directory.currentUser(token.subjectId);
      const document = await documents.findWithinTenant(
        req.params.tenantId, req.params.documentId
      );
      if (!document) return res.sendStatus(404);

      const membership = await memberships.currentFor(
        token.subjectId, document.tenantId
      );
      const objectGrant = await documentGrants.currentFor(
        token.subjectId, document.tenantId, document.id
      );
      const env = await authorizationContext.currentFor(req.auth);
      const decision = authorizeDocumentRequest(
        token, user, membership, document, objectGrant,
        "document:read", env
      );

      // Audit obligation nếu cần phải được thực thi trước release.
      await audit.recordDecision({
        subjectId: token.subjectId,
        clientId: token.clientId,
        tenantId: document.tenantId,
        resourceId: document.id,
        action: "document:read",
        decision,
      });
      if (decision.effect !== "PERMIT") return res.sendStatus(403);

      // Field filtering: được đọc object chưa có nghĩa được xem mọi field.
      return res.json(serializeAuthorizedDocumentFields(document, user));
    } catch (error) {
      reportAuthenticationOrPolicyDependencyFailure(error);
      return res.sendStatus(503); // Không trả document khi PIP/PDP lỗi.
    }
  });
```

**Đây là pseudocode**, không phải một ứng dụng chạy độc lập. `requireVerifiedBearerAccessToken` phải reject token không hợp lệ bằng `401` **trước khi handler được gọi**, trong khi lỗi authorization hoặc dependency sau đó được xử lý đúng contract; không để exception bị nuốt rồi `next()` tiếp tục.

### 8.2. Route PATCH cần field policy và kiểm tra lúc commit

```ts
// Pseudocode cùng service; actor/resource được lấy từ server.
app.patch("/tenants/:tenantId/documents/:documentId",
  requireVerifiedBearerAccessToken, async (req, res) => {
    try {
      const token = req.auth.accessContext as VerifiedAccessContext;
      const user = await directory.currentUser(token.subjectId);
      const doc = await documents.findWithinTenant(
        req.params.tenantId, req.params.documentId
      );
      if (!doc) return res.sendStatus(404);
      const membership = await memberships.currentFor(user?.id, doc.tenantId);
      const acl = await documentGrants.currentFor(user?.id, doc.tenantId, doc.id);
      const env = await authorizationContext.currentFor(req.auth);
      const decision = authorizeDocumentRequest(
        token, user, membership, doc, acl, "document:update", env
      );
      if (decision.effect !== "PERMIT") return res.sendStatus(403);

      // Parser và field allowlist phải từ chối unknown/forbidden fields.
      const changes = parseStrictEditableFields(req.body);
      const expectedVersion = parseIfMatch(req.headers["if-match"]);
      if (expectedVersion === null) return res.sendStatus(400);

      const result = await documents.updateDraftConditionally({
        actorId: token.subjectId,
        tenantId: doc.tenantId,
        documentId: doc.id,
        changes,
        expectedVersion,
        membershipVersion: membership!.version,
        aclVersion: acl?.version ?? null,
        policyVersion: env.policyVersion,
      });
      if (!result.updated) return res.sendStatus(409);
      return res.sendStatus(204);
    } catch (error) {
      reportAuthorizationOrUpdateFailure(error);
      return res.sendStatus(503);
    }
  });
```

**Cảnh báo:** Đoạn PATCH không định nghĩa sẵn parser, repository, DB transaction hay audit outbox. Trong production, phải:

- Không cho client gửi `tenantId`, `ownerId`, `acl`, `role`, `classification` như editable fields của operation này.
- Không gọi `Object.assign(document, req.body)` rồi lưu; phải tạo map field đã được kiểm chứng.
- Đảm bảo repository **thực sự** kiểm tra điều kiện role/ACL/tenant/state/policy tại điểm commit theo consistency contract; việc truyền `membershipVersion` vào một function có tên đẹp **không tự tạo rào chắn**.
- Ghi audit theo nghĩa vụ và bảo toàn trạng thái thật của transaction nếu có retry/exception.

### 8.3. Query SQL giới hạn tenant là lớp phòng vệ bổ sung

```sql
-- Ví dụ cho owner sửa title của document draft:
UPDATE documents
SET title = :authorized_title,
    version = version + 1
WHERE id = :document_id
  AND tenant_id = :verified_tenant_id
  AND owner_id = :authenticated_user_id
  AND status = 'draft'
  AND locked = FALSE
  AND version = :expected_version;
```

Kiểm tra số hàng update; nếu bằng `0`, không báo thay đổi thành công. Đây chỉ là **một nhánh owner-update**, không thể dùng nguyên xi cho editor collaborator. SQL điều kiện tenant/status/version cũng **không tự kiểm chứng token scope hoặc role đã bị revoke** trong store khác.

### 8.4. API gateway không thay authorization ở service

Gateway có thể xác minh bearer token, áp rate limit và chặn route chung. Nhưng nó thường không biết `document.ownerId`, quan hệ collaborator hay version DB. Nếu downstream service có API gọi trực tiếp hoặc worker riêng, mỗi điểm thực thi phải kiểm tra business authorization phù hợp, không chỉ dựa vào header `X-Authenticated-User` từ mạng nội bộ.

Với mô hình proxy nhận token rồi truyền context nội bộ, cần **bảo vệ tính toàn vẹn và provenance** của context (mTLS/service auth, strip header giả, ký hoặc tái kiểm tra theo kiến trúc). Không cho request công khai tự gửi một JSON `verifiedClaims` và bỏ qua bước token verifier.

## 9. Bảo vệ bearer token khỏi mất cắp, lạm dụng và phát lại

Bearer token có tính chất nguy hiểm nhất ở chỗ **bất kỳ ai có được token hợp lệ đều có thể trình token ấy** nếu không có cơ chế ràng buộc bên gửi. Vì vậy **chấp nhận token đúng** và **bảo vệ token khỏi bị sao chép** là hai nhiệm vụ không thể tách rời.

### 9.1. Những đường token thường bị rò rỉ

| Vị trí | Tình huống rủi ro | Cách phòng vệ |
| --- | --- | --- |
| **URL/query string** | Token xuất hiện trong referer, history, access log | Không đặt bearer access token trong URL |
| **Ứng dụng browser** | XSS đọc token JavaScript có thể truy cập | Giảm XSS, cân nhắc BFF/cookie bảo vệ và lifetime ngắn |
| **Local storage** | Mã JavaScript độc hại trên cùng origin đọc token | Không xem localStorage là vùng giữ bí mật bảo mật trước XSS |
| **Log/trace/error** | Middleware ghi nguyên `Authorization` header | Redact header/token, chỉ ghi metadata cần thiết |
| **Proxy/CDN** | Chuyển header hoặc cache response sai cấu hình | TLS, cấu hình forwarding, không cache private response chung |
| **Mobile/device** | Token lưu không bảo vệ hoặc lộ qua backup | Cơ chế lưu credential bảo mật theo nền tảng, lifecycle/revoke |
| **Service-to-service** | Token xuất hiện trong queue/job/config bí mật lộ | Secret management, scope hẹp, không tái sử dụng tùy tiện |
| **Dev/test** | Token production được dùng ở log test hoặc công cụ hỗ trợ | Tách issuer/audience/môi trường, credential và quyền |

API không nên echo token trong exception, analytics, crash report hoặc message gửi qua queue. Khi cần tương quan sự kiện, có thể ghi token identifier **không phải credential** hoặc một tham chiếu/hash được thiết kế có kiểm soát truy cập; không log raw bearer string.

### 9.2. HTTPS là điều kiện cần, không đủ

TLS bảo vệ token trên đường truyền giữa các đầu kết nối được bảo vệ. Nó **không** ngăn XSS trong browser, token bị log sau khi TLS kết thúc ở proxy, tài khoản bị chiếm hoặc dữ liệu bị lưu không an toàn. Bảo vệ token cần đi qua toàn bộ vòng đời: cấp phát, lưu trữ, trình token, xác minh, thu hồi và hủy.

### 9.3. BFF, cookie và CSRF

Trong ứng dụng web, mô hình **Backend for Frontend (BFF)** có thể giữ access token ở server và dùng cookie phiên được đặt `Secure`, `HttpOnly` và `SameSite` phù hợp. Điều này giảm việc JavaScript client trực tiếp thấy access token, nhưng **không tự loại bỏ XSS hay CSRF**: các thao tác dùng cookie tự gửi vẫn cần bảo vệ CSRF theo threat model và không cho XSS lạm dụng phiên.

Ngược lại, khi API chỉ chấp nhận bearer token ở **Authorization header** do JavaScript/client chủ động gửi, CSRF dựa trên cookie ambient có đặc tính khác; vẫn phải xem xét nguồn token, CORS, XSS và các cookie khác đi kèm. **CORS không phải authorization** và không bảo vệ API khỏi client không phải trình duyệt.

### 9.4. Sender-constrained token giảm khả năng dùng lại token đánh cắp

Một số hệ thống dùng **sender-constrained access tokens** như **DPoP** hoặc **mTLS certificate-bound access tokens** thay cho bearer token thuần. Khi đó resource server còn phải chứng minh người gọi **sở hữu khóa hoặc certificate** liên kết với token.

| Phương án | Ý tưởng | Kiểm tra bổ sung tại API |
| --- | --- | --- |
| **Bearer thông thường** | Chỉ cần trình giá trị token | Token hợp lệ, scope, policy và rủi ro phát lại |
| **DPoP** | Token gắn với khóa công khai; request có signed DPoP proof | Verify proof, phương thức/URL, token hash, thời gian, replay protection và binding |
| **mTLS-bound access token** | Token gắn với certificate client | Verify TLS client certificate và đối chiếu binding của token |

Ví dụ DPoP sử dụng một **authorization scheme/profile khác** với bearer thường:

```http
GET /tenants/T1/documents/D42 HTTP/1.1
Authorization: DPoP <sender-constrained-access-token>
DPoP: <signed-proof-jwt>
```

Chỉ có claim `cnf` trong token **chưa đủ** nếu API không xác thực proof hoặc certificate. DPoP phải kiểm tra method/URI, binding token, freshness và chống replay; mTLS phải kiểm tra đúng certificate-bound confirmation. Những giải pháp này giảm rủi ro sử dụng token bị sao chép **một mình**, nhưng **không thay thế RBAC/ABAC/object/tenant authorization** và không miễn nhiễm trước thiết bị hay ứng dụng client đã bị xâm nhập.

### 9.5. Scope tối thiểu và access token ngắn hạn

Giảm tác hại nếu token bị lộ bằng cách:

- Cấp **scope tối thiểu**: chẳng hạn `documents:read` thay vì `documents:*` khi client chỉ đọc.
- Ràng buộc **audience cụ thể**: token dành cho API A không tự được dùng ở API B.
- Giới hạn **lifetime** và hạn dùng của delegation/support session; không phát hành token sống quá lâu mà không có cơ chế revoke.
- Không nhét credential khác vào claim; không cho client tự cấp scope/role.
- Với action nhạy cảm, đòi **MFA mới** và tái đánh giá quyền hiện hành trước thực thi.

Không coi việc “token chỉ sống 5 phút” đủ thay thế kiểm tra ACL: một token hợp lệ trong 5 phút vẫn có thể gây rò rỉ ngay lập tức nếu API bỏ qua quyền object.

## 10. Thu hồi, token freshness, cache và TOCTOU

### 10.1. Token còn hạn không đảm bảo quyền chưa bị thu hồi

Một JWT được ký hợp lệ có thể mang role lúc phát hành. Khi user rời tenant hoặc mất role, token vẫn có thể hợp lệ về mặt mật mã cho tới `exp`. Hệ thống cần xác định **hợp đồng độ tươi authorization**:

```text
08:00  Authorization server phát access token của Lan.
08:10  Lan được cấp quyền editor D42.
08:20  Admin thu hồi editor role và object grant D42.
08:21  Lan gửi PATCH D42 bằng access token còn hạn.

Nếu revocation đã có hiệu lực: PDP phải DENY,
dù token, chữ ký, iss, aud và exp đều hợp lệ.
```

Các lựa chọn kỹ thuật tùy yêu cầu gồm:

1. **Tra role/membership/ACL hiện hành** tại PIP trước các thao tác nhạy cảm.
2. **Permission/session epoch**: token hoặc context mang version, API so với version authoritative để phát hiện thu hồi.
3. **Token introspection/active status**: với hệ thống có introspection và hợp đồng cache/revocation rõ.
4. **JTI denylist/token revocation store** hoặc token status service nếu cần thu hồi từng token.
5. **Short-lived access tokens** kết hợp cơ chế hạn chế refresh/token rotation và re-authorization khi cần.

Không có giải pháp duy nhất phù hợp mọi hệ thống. Điều bắt buộc là **không tuyên bố thu hồi tức thì** nếu PEP vẫn chấp nhận cached permit hoặc JWT role lỗi thời trong thời gian dài.

### 10.2. Token cache và decision cache là hai lớp khác nhau

| Cache | Nội dung có thể cache | Khi nào nguy hiểm |
| --- | --- | --- |
| **Key/JWKS cache** | Khóa public dùng để verify JWT | Tin key/issuer không đúng, xử lý rotation sai |
| **Token validation/introspection cache** | Token có active/iss/aud/exp/scope hợp lệ không | Cache active lâu hơn token expiry hoặc không phản ánh revoke |
| **Authorization decision cache** | `PERMIT` cho subject/action/resource/context cụ thể | Tái dùng permit ở tenant khác, role/ACL đã đổi, policy cũ |
| **Response/data cache** | Dữ liệu API đã được phép trả | Rò rỉ dữ liệu giữa users/tenants hoặc field-level policy |

Một cache `isValidToken=true` **không** đồng nghĩa `canReadD42=true`. Và một cache `canReadD42=true` **không** đồng nghĩa `canExportD42=true` hoặc `canReadD99=true`.

Key/invalidation của decision cache phải phản ánh tối thiểu những yếu tố ảnh hưởng quyết định, chẳng hạn:

```text
issuer + audience + token/client/subject identity
+ action + tenantId + resourceId
+ membershipVersion/ACLVersion + policyVersion
+ resourceStateVersion + session/MFA context + expiry
```

TTL không được vượt hạn token, grant hoặc session cần thiết; nếu role/ACL bị thu hồi sớm hơn, cần invalidation/version check hoặc cơ chế nhất quán phù hợp. Cache response private còn phải có phân vùng đúng user/tenant/authorization, không lấy public CDN cache làm mặc định.

### 10.3. Time-of-check to time-of-use tại API

```text
t1: JWT hợp lệ; Lan là editor D42 -> PDP PERMIT.
t2: Admin gỡ ACL của Lan hoặc khóa D42.
t3: Repository ghi thay đổi theo snapshot quyền từ t1.

Nếu chính sách yêu cầu revoke có hiệu lực trước t3,
thao tác ở t3 là TOCTOU và không được commit.
```

Cần kết hợp **conditional update**, optimistic concurrency trên resource, transaction và/hoặc **authorization fence/version** trên membership, grant, policy. Chỉ kiểm tra `document.version` không đủ khi **role nằm trong bảng khác**. API phải bảo vệ các điều kiện tại điểm sử dụng tương ứng với hợp đồng consistency.

### 10.4. Streaming, WebSocket và công việc bất đồng bộ

Quyền token có thể thay đổi trong lúc **stream** hoặc kết nối WebSocket đang mở. Xác thực một lần khi handshake không mặc nhiên cho phép mọi subscription và message về sau. Với dữ liệu nhạy cảm, xác minh scope/action/tenant/resource khi subscribe và thiết kế tái đánh giá khi revoke.

Một background export job được enqueue lúc `t1` khi token có scope/permission, nhưng worker chạy lúc `t2` khi quyền bị thu hồi. Worker phải **tái đánh giá tại thời điểm thực thi** hoặc dùng execution lease được phát hành rõ, có action/tenant/resource/expiry và cơ chế revoke. Không tin cờ `authorized=true` hay access token đã hết hạn gửi trong queue.

### 10.5. PDP/PIP hoặc issuer bị lỗi phải fail closed

- Nếu verifier không lấy được JWKS đáng tin cậy và không có key đã xác minh còn hợp lệ, không chấp nhận token mới.
- Nếu introspection timeout, không biến `active=unknown` thành `active=true`.
- Nếu không xác minh được membership/object ACL, không dựa vào scope token để bỏ qua dữ liệu thiếu.
- Nếu policy version không rõ, không tự fallback sang policy cũ rộng hơn quyền hiện tại.

**Fail closed** nghĩa là không gây lộ dữ liệu hay side effect trái quyền, dù response có thể là `401`, `403` hoặc `503` tùy failure point. Không sử dụng `catch { return true; }` trong middleware hoặc PDP.

## 11. Audit và observability của bearer token context

Một audit event có thể ghi:

```json
{
  "event": "api.authorization_decision",
  "requestId": "req_6001",
  "issuer": "https://identity.example.test/",
  "clientId": "app_portal",
  "subjectId": "usr_lan",
  "tokenReference": "at_ref_2f8e",
  "action": "document:update",
  "tenantId": "T1",
  "resourceId": "D42",
  "tokenScope": ["documents:read", "documents:write"],
  "membershipVersion": 8,
  "policyVersion": "documents-authz-v4",
  "decision": "DENY",
  "reason": "UPDATE_OBJECT_PERMISSION_MISSING",
  "enforcement": "NO_WRITE"
}
```

`tokenReference` trong ví dụ là **tham chiếu không dùng được như bearer credential**, không phải token raw. Chỉ ghi scope/metadata thực sự cần cho điều tra và tuân thủ retention; một số môi trường cần giới hạn cả việc log danh sách scope hoặc subject identifier. Không ghi bearer token, refresh token, ID token, cookie hoặc signed proof nguyên văn.

Audit cần giúp phân biệt:

- **Token bị reject:** sai signature, issuer, audience, hết hạn, sai token type, introspection inactive.
- **Token hợp lệ nhưng thiếu quyền:** scope thiếu, membership/ACL không còn, wrong tenant, object classification.
- **PDP PERMIT nhưng execution thất bại:** resource version đổi, transaction conflict, grant revoked trước commit.
- **Thực sự đã đọc/ghi:** dữ liệu nào được trả, side effect nào đã commit, có nghĩa vụ audit/filtering nào được áp.

Không báo “DENY, không có side effect” chỉ vì HTTP cuối trả lỗi nếu DB đã commit trước đó. Với nghĩa vụ audit bắt buộc, dùng transaction/outbox hoặc cơ chế bền vững tương đương và xử lý kết quả thật.

### 11.1. Giám sát những tín hiệu bất thường

Theo dõi lượng token `invalid_audience`, `invalid_issuer`, `expired`, token reuse bất thường, client gọi API không thuộc audience, dùng scope rộng trái mục đích, tần suất truy cập chéo tenant, PDP/introspection timeout, cache stale, service token trên endpoint user-only và permission bị thu hồi nhưng request vẫn thử lại.

Metric và trace không được trở thành nguồn phát tán credential. Khi cần theo dõi cùng một token, chỉ dùng giá trị tham chiếu được thiết kế an toàn và giới hạn quyền đọc.

## 12. Ma trận kiểm thử Bearer token context

Test cần chia **hai lớp**:

1. **Credential/token validation:** token có thực sự được API chấp nhận theo issuer, audience, loại token, chữ ký/introspection, thời gian và cấu hình không?
2. **Business authorization:** với token đã hợp lệ, principal có scope, membership, role, object permission và context phù hợp trên **chính resource** đó không?

Với request bị từ chối, không chỉ assert HTTP `401/403`. Cần kiểm tra **không lộ payload/metadata ngoài quyền, không có cập nhật database, không enqueue job, không phát artifact** và audit phản ánh đúng kết quả.

| Ca kiểm thử | Đầu vào/tình huống | Kết quả mong đợi |
| --- | --- | --- |
| Thiếu header | Không có `Authorization` | **401**, không xử lý nghiệp vụ |
| Sai scheme | `Authorization: Basic ...` vào route Bearer | **401** theo contract |
| Header malformed | `Bearer` không có token, ký tự bất thường | **401**, không dùng principal giả |
| Header trùng/mơ hồ | Nhiều Authorization header qua proxy | Từ chối hoặc chuẩn hóa an toàn, không chọn token tùy tiện |
| JWT hợp lệ | Issuer/audience/loại/expiry đúng | Qua bước xác thực, **chưa tự PERMIT action** |
| JWT payload chỉ decode | Payload có `sub=admin` nhưng signature sai | **401**, không tin claim |
| Token sửa payload | Đổi `tenant_id` hoặc `scope` nhưng không ký lại | **401**, không dùng dữ liệu giả |
| `alg=none` | JWT không được ký theo profile yêu cầu | **401** |
| Algorithm confusion | Token dùng thuật toán khác allowlist | **401** |
| Issuer lạ | Token có chữ ký hợp lệ từ hệ thống khác | **401**, không tin issuer lạ |
| Issuer môi trường test | Token staging gọi production API | **401** nếu issuer không nằm trust config |
| Audience sai | Token cho API A gọi API B | **401**, không nhận nhầm token |
| ID token thay access token | OIDC ID token được gửi trong Bearer header | **401** theo access-token profile |
| Refresh token thay access token | Gửi refresh token tới business API | **401**, không gọi được resource |
| Token profile sai | JWT có `typ` không đúng với profile API | **401** theo contract |
| Thiếu required claim | Không có `sub`/`exp`/`client_id` theo profile | **401** |
| `exp` tới hạn | Thời điểm hiện tại bằng hoặc sau expiry | Không chấp nhận theo validation/tolerance contract |
| `nbf` tương lai | Token chưa tới thời điểm hiệu lực | **401** ngoài tolerance được duyệt |
| `iat` bất thường | Issued-at tương lai hoặc token quá cũ theo profile | Chặn nếu vi phạm policy tuổi token |
| Unknown `kid`/JWKS lỗi | Không có khóa được tin để verify | **Fail closed**, không tự PERMIT |
| JWT nhúng `jku` giả | URL khóa ký từ token trỏ sang attacker | Không tải/trust khóa từ token tùy ý |
| Opaque token active | Introspection trả active và metadata đúng | Qua bước validation, tiếp tục PDP |
| Opaque token inactive | Introspection trả `active=false` | **401** |
| Introspection timeout | Không thể xác minh token opaque | **Fail closed**, không tiếp tục nghiệp vụ |
| Token trong URL | `?access_token=...` với API chỉ nhận header | Không chấp nhận, không log token |
| Token rò log | Middleware/trace ghi Authorization raw | Test phát hiện, phải redact |
| Scope read hợp lệ | Token `documents:read`, user có ACL D42 | Có thể **PERMIT** read |
| Thiếu scope read | User có ACL nhưng token chỉ có `documents:write` | **DENY** |
| Scope write không đủ role | Token write, user viewer | **DENY** update |
| Scope read không suy export | Token chỉ read, gọi export | **DENY** |
| Service token gọi user-only API | Token `tokenKind=service`, không có user | **DENY** |
| User token thành service admin | Client tự gắn `role=platform_admin` trong body | Không đổi principal và permission |
| Token subject khác user | `sub` token là Lan nhưng PIP user Bình | **DENY** |
| Tenant-bound T1 gọi T2 | `tenant_id=T1`, request document T2 | **DENY**, không lộ tài nguyên |
| Header tenant giả | Client gửi `X-Tenant-Id:T1` cho object T2 | Không tạo quyền tenant |
| Same tenant, wrong object | User editor D42 truy cập D99 private | **DENY** BOLA/IDOR |
| Membership đã revoke | Token còn hạn, membership inactive | **DENY** theo revocation contract |
| ACL đã revoke | Role editor nhưng document grant bị gỡ | **DENY** object update |
| Document archived | Token và role đủ nhưng status archived | **DENY** theo policy mẫu |
| Restricted classification | User thiếu clearance, token scope đủ | **DENY** |
| MFA quá cũ | Token export + role đúng nhưng MFA hết freshness | **DENY/step-up** |
| JWT claim role stale | Token chứa role cũ, store đã gỡ | Không cho claim cũ override PIP |
| Token revoked theo jti/epoch | Chữ ký/exp đúng nhưng denylist/epoch mới | **DENY** theo revocation policy |
| Cache đổi action | Cached permit read dùng lại cho update/export | **DENY**, không dùng nhầm key |
| Cache đổi tenant | Response/permit T1 được dùng cho T2 | Không rò dữ liệu giữa tenant |
| Cache token hết hạn | Cache còn `active=true` sau expiry | Không chấp nhận token ngoài hạn |
| Role revoke trước commit | PDP PERMIT rồi role bị gỡ | Transaction/fence chặn ghi trái quyền |
| Document đổi trạng thái trước commit | Draft chuyển archived sau check | Conditional update từ chối |
| Route GraphQL bỏ PEP | Resolver khác trả document theo ID | Integration test phát hiện/chặn |
| Batch trộn hai tenant | List gồm D42/T1 và D99/T2 | Không trả/sửa item ngoài scope |
| WebSocket subscription sai scope | Handshake token hợp lệ nhưng topic private | **DENY** subscription |
| Job chạy sau revoke | Enqueue lúc token hợp lệ, worker chạy khi quyền gỡ | Không thực hiện trái permission hiện hành |
| DPoP thiếu proof | Sender-constrained token nhưng không có proof | **DENY** |
| DPoP proof replay | Cùng proof/jti bị dùng lại ngoài policy | Chặn replay theo profile |
| mTLS binding sai | Token bound certificate A, caller dùng B | **DENY** |
| Audit bắt buộc lỗi | Không đảm bảo audit trước trả dữ liệu nhạy cảm | Chặn hoặc dùng cơ chế durable phù hợp |
| PDP/PIP timeout | Token hợp lệ nhưng ACL không kiểm chứng được | **Fail closed**, không thực thi |
| Client đổi action trong body | Gửi `action=read` tới route update | PEP dùng action từ server, không bị lừa |
| Permission mới chưa mapping | Endpoint mới không khai policy | **DENY by default** |

**Unit tests** kiểm tra parser/validator và hàm PDP ở những thời điểm/claim khác nhau. **Integration tests** cần đi qua HTTP gateway, verifier/introspection, PIP, DB, GraphQL, worker, cache và audit với các actor/tenant/tài nguyên khác nhau. Với action ghi, luôn xác minh DB **không bị thay đổi** sau một `DENY`.

### 12.1. Kiểm thử ranh giới thời gian chính xác

Đối với JWT `exp` và `nbf` là Unix seconds, ví dụ `exp=1_800_000_000`:

```text
now < exp          : token có thể còn thời hạn
now == exp         : hết hạn, trừ tolerance được verifier cho phép rõ
now > exp          : hết hạn
now < nbf          : chưa có hiệu lực, trừ tolerance được phép rõ
now >= nbf         : đạt điều kiện nbf
```

Kiểm thử **giữa giây và mili-giây** để tránh bug đổi đơn vị (nhân/chia `1000`), và kiểm thử time skew cùng ràng buộc session/role nghiệp vụ. Đừng dùng clock tolerance của JWT để âm thầm kéo dài một grant hỗ trợ đã hết hạn.

### 12.2. Kiểm thử đúng nguyên nhân và đúng side effect

Ví dụ token sai audience phải bị chặn **trước khi query document**; token đúng audience nhưng object khác tenant phải bị chặn **trước khi tiết lộ tài nguyên**; token và object hợp lệ nhưng role bị thu hồi phải bị chặn **trước khi commit**. Trong log nội bộ, reason code nên giúp phân biệt ba lỗi nhưng response public không được lộ thông tin nhạy cảm của object.

## 13. Bài tập tình huống và lời giải

Ứng dụng SaaS có hai tenant:

- `T1`: Lan là member active, có role `editor` và là owner của document private `D42` đang `draft`.
- `T2`: Bình là owner của document private `D99`.
- API chỉ chấp nhận access token có issuer `https://identity.example.test/`, audience `https://api.example.test/` và đúng access-token profile.

Lan có token `AT1` được xác minh hợp lệ:

```json
{
  "sub": "usr_lan",
  "aud": "https://api.example.test/",
  "client_id": "app_portal",
  "scope": "documents:read documents:write",
  "tenant_id": "T1",
  "token_kind": "user"
}
```

**Giả định** issuer/signature/expiry/những claim bắt buộc khác đã được verifier kiểm tra thành công; JSON trên chỉ hiển thị các claim cần để giải bài, **không phải token đầy đủ**.

Lan thực hiện các request:

1. `GET /tenants/T1/documents/D42` với AT1.
2. `PATCH /tenants/T1/documents/D42`, cập nhật `title` qua field allowlist.
3. `GET /tenants/T2/documents/D99` với AT1.
4. `POST /tenants/T1/documents/D42/export` với AT1.
5. Sau khi admin thu hồi role editor của Lan, Lan gọi PATCH D42 bằng **chính token AT1** còn hạn.
6. Client thay access token bằng ID token đăng nhập có chữ ký hợp lệ của cùng issuer.

**Hỏi:** Request nào có thể được thực hiện và tại sao?

**Lời giải:**

| Request | Kết quả | Nguyên nhân |
| --- | --- | --- |
| (1) Read D42 | Có thể **PERMIT** | Token có scope read, Lan còn member T1 và owner, resource hợp lệ |
| (2) Update D42 | Có thể **PERMIT** | Token có scope write, Lan editor/owner, draft, payload đúng field; DB vẫn cần conditional update |
| (3) Read D99/T2 | **DENY** | Token bound T1, không có quyền ở tenant/object T2; biết ID không cấp quyền |
| (4) Export D42 | **DENY** | Thiếu scope `documents:export` và chưa chứng minh export permission khác |
| (5) Update sau revoke | **DENY** theo revocation contract | JWT vẫn hợp lệ không chứng minh role/ACL hiện hành còn hiệu lực |
| (6) Dùng ID token | **Reject ở validation** | ID token không phải access token dành cho API, dù cùng issuer |

### Tình huống bổ sung: service gọi thay user

Một worker nhận client-credentials token của `report-service` với scope `documents:read`, sau đó nhận job từ Lan chứa `{"userId":"usr_lan","tenantId":"T2","documentId":"D99"}`. Service không được lấy `userId` trong queue làm bằng chứng user đã ủy quyền. Nó phải có **service authorization cho operation**, **tenant/resource scope** và một luồng on-behalf-of/ủy quyền được xác minh nếu cần dùng quyền Lan. Nếu job chạy sau khi grant hết hạn hoặc bị thu hồi, worker phải xử lý theo hợp đồng reevaluation/lease đã được quản trị.

## 14. Checklist triển khai và ghi nhớ

Trước khi đưa API bearer authentication/authorization vào production, hãy kiểm tra:

1. **Token source:** chỉ chấp nhận Authorization header/scheme và profile đã định; chống header ambiguity, không dùng URL làm nơi chứa token.
2. **Trust configuration:** issuer, JWKS/introspection, audience, thuật toán và token type đến từ cấu hình server được review.
3. **Token validation:** chữ ký/active, `iss`, `aud`, `exp`/`nbf`, required claims, client và sender binding (nếu có) được xác minh; không chỉ decode JWT.
4. **Context:** subject, client, token kind, scopes và tenant binding được chuẩn hóa **sau validation**, không nhận `verifiedClaims` do client khai.
5. **Action:** route/service chọn action chính xác, không tin field `action` của client; token scope phải đủ cho action.
6. **Live authorization:** kiểm tra principal active, membership/role, object/field ACL, tenant, status, policy/MFA theo độ tươi bắt buộc.
7. **Server enforcement:** `DENY` hoặc dependency lỗi phải chặn **trước khi đọc dữ liệu/ghi DB/enqueue job**; không có nhánh fallback permit.
8. **Consistency:** conditional update và version/revocation fence bảo vệ thay đổi giữa PDP check và commit.
9. **Token hygiene:** TLS, redact header, giới hạn lifetime, lưu token an toàn, phòng replay và sender constraint phù hợp risk.
10. **Every entry point:** REST, GraphQL, WebSocket, gRPC, worker, batch, search, file/signed URL đều áp cùng ranh giới.
11. **Audit:** không ghi bearer raw; lưu actor/client/tenant/action/resource/policy và kết quả thực thi thật.
12. **Tests:** token sai issuer/audience/type, token hết hạn, wrong tenant/object, role revoke, cache stale, replay và side effect khi bị từ chối.

**Ghi nhớ trọng tâm:**

- **Bearer token là một access credential**, không phải một quyết định cấp quyền vĩnh viễn. Người lấy được bearer token có thể phát lại nếu hệ thống không có sender constraint và các phòng vệ khác.
- **Access token khác ID token/refresh token**, access token có thể là **JWT hoặc opaque**; resource API phải verify theo **profile và audience của chính mình**.
- **Scope, role và object permission là ba lớp khác nhau**. Một scope `documents:read` chỉ là điều kiện cần, không cấp quyền đọc mọi tài liệu của tenant.
- **Token context phải do server xác minh**; không tin user ID, role, tenant, action, MFA hoặc trạng thái session từ client.
- **User, client/service và represented actor phải được phân biệt**. Client-credentials token không tự có permission của một user, và impersonation/on-behalf-of phải có grant riêng.
- **Revocation, cache, TOCTOU và mọi entry point ảnh hưởng quyền thực tế**. Khi không thể kiểm chứng credential hoặc policy, PEP phải **deny by default/fail closed** và không gây side effect trái quyền.
