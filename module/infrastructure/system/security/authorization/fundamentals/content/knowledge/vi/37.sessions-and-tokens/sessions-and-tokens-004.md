# Token audience: xác định API nào được phép nhận token

## 1. Token audience là gì và giải quyết vấn đề nào?

Trong hệ thống có nhiều API, một người dùng có thể đăng nhập một lần rồi gọi `document-api`, `billing-api` và `admin-api`. Cả ba dịch vụ có thể tin cùng một nhà cung cấp danh tính (Identity Provider, IdP) và nhận token có chữ ký hợp lệ. Tuy nhiên, **chữ ký hợp lệ không đồng nghĩa token được phát hành cho chính API đang nhận nó**.

**Audience** (đối tượng nhận) trả lời câu hỏi: **“Token này được phát hành để bên nào sử dụng?”** Trong JSON Web Token (JWT), claim tiêu chuẩn `aud` liệt kê một hoặc nhiều bên nhận dự kiến. Resource server/API xử lý JWT phải kiểm tra rằng **danh tính audience do mình cấu hình** có trong `aud`. Nếu không khớp, API phải từ chối token, ngay cả khi chữ ký, thời hạn và danh tính người dùng đều đúng.

Đây là một ranh giới quan trọng trong nền tảng `SECURITY_AUTHORIZATION_FUNDAMENTALS`: phân quyền luôn cần **subject + action + resource + context**. Audience xác nhận token đang được đưa tới **đúng nơi sử dụng**; nó không thay thế RBAC, ABAC, quyền từng đối tượng, kiểm tra tenant hoặc quyết định cho một hành động cụ thể.

### Ví dụ lỗi thường gặp

1. IdP phát hành access token cho `document-api` với `aud = "urn:api:documents"`.
2. Client hoặc kẻ đã lấy được token gửi chính token ấy tới `billing-api`.
3. `billing-api` chỉ kiểm tra chữ ký và `exp`, nên chấp nhận token dù `aud` không dành cho mình.
4. Nếu các bước kiểm tra quyền tiếp theo cũng thiếu chặt chẽ, token bị sử dụng ngoài mục đích phát hành, tạo điều kiện cho **cross-service token replay** hoặc tình huống **confused deputy**.

**Hành vi đúng:** `billing-api` cấu hình audience của mình (ví dụ `urn:api:billing`) và từ chối token dành cho `urn:api:documents`. Việc lấy được token từ một API không nên tự động tạo quyền ở API khác.

## 2. `aud` nằm ở đâu? Phân biệt các claim quan trọng

Một JWT access token minh họa có payload như sau (chỉ là dữ liệu mẫu, không phải token có thể sử dụng):

```json
{
  "iss": "https://identity.example.test/",
  "sub": "user-104",
  "aud": "urn:api:documents",
  "exp": 1830000000,
  "iat": 1829996400,
  "scope": "document:read document:list",
  "tenant_id": "tenant-A",
  "jti": "token-abc-123"
}
```

| Claim hoặc khái niệm | Câu hỏi được trả lời | Không nên hiểu nhầm thành |
|---|---|---|
| `iss` (issuer) | Ai phát hành token? | API nhận token hoặc người dùng được phép làm gì. |
| `sub` (subject) | Token đề cập tới chủ thể nào? | Vai trò hoặc quyền đọc mọi tài nguyên của chủ thể. |
| `aud` (audience) | Token dành cho bên nhận nào? | Danh sách quyền hay ID của tenant. |
| `exp`, `nbf`, `iat` | Token hết hạn, bắt đầu hợp lệ, phát hành lúc nào? | Bằng chứng quyền chưa bị thu hồi sau khi token được phát hành. |
| `scope` / `scp` | Các phạm vi quyền được cấp cho token theo hợp đồng IdP/API. | Quyền đối với mọi object hoặc quyền trong mọi tenant. |
| `client_id` / `azp` | Ứng dụng khách được nhận diện/ủy quyền theo định dạng của IdP. | Resource server mà token được phép gọi. |
| `tenant_id` / `tid` | Thông tin tenant theo quy ước cụ thể của hệ thống phát hành. | Bằng chứng mặc nhiên rằng subject được truy cập tài nguyên ở tenant đó. |
| `jti` | Định danh token, hữu ích cho truy vết/revocation tùy kiến trúc. | Audience hoặc cơ chế ngăn replay tự động. |

Lưu ý: tên và ý nghĩa của `scope`, `scp`, `tenant_id`, `tid`, `client_id` phụ thuộc IdP/hợp đồng token; **`aud`, `iss`, `sub` là các claim JWT đã được định nghĩa chuẩn**. Không tự suy luận một claim không được IdP cam kết. `scope` có thể là chuỗi các scope cách nhau bằng khoảng trắng; một số hệ thống dùng biểu diễn khác.

### `aud` có thể là chuỗi hoặc mảng

Theo cách biểu diễn JWT, audience có thể là một **chuỗi** khi chỉ có một bên nhận, hoặc **mảng chuỗi** khi có nhiều bên nhận. Ví dụ:

```json
{ "aud": "urn:api:documents" }
```

```json
{ "aud": ["urn:api:documents", "urn:api:search"] }
```

API `documents` có thể chấp nhận cả hai **nếu** audience `urn:api:documents` thực sự được IdP phát hành cho API này và quy tắc xác thực hỗ trợ đúng định dạng. Nhưng token nhiều audience làm tăng số bên có thể nhận cùng một bearer token; cần hạn chế phạm vi phát hành và cân nhắc token riêng cho từng resource server.

**So khớp chính xác:** không dùng `includes("documents")`, kiểm tra prefix, suy đoán theo domain hoặc nhận mọi giá trị bắt đầu bằng `urn:api:`. Audience được phép phải là định danh cụ thể đã thống nhất với IdP, so sánh đúng chuỗi theo hợp đồng. URL xuất hiện trong `aud` chỉ đóng vai trò **định danh** nếu hợp đồng xác định như vậy; không phải cứ gửi HTTP đến URL đó là audience đúng.

## 3. Phân biệt audience của access token và ID token

Khi dùng OAuth 2.0/OpenID Connect (OIDC), cần phân biệt mục đích của từng token:

| Token | Mục đích | Audience điển hình |
|---|---|---|
| **ID token** (OIDC) | Cho ứng dụng client biết sự kiện xác thực và thông tin danh tính theo hợp đồng OIDC. | `client_id` của ứng dụng nhận ID token. |
| **Access token** | Cho phép client gọi một hoặc nhiều API/resource server trong phạm vi đã được cấp. | Định danh resource server/API theo hợp đồng của authorization server. |
| **Refresh token** | Được client dùng tại authorization server để xin token mới theo điều kiện cho phép. | Không phải bearer token để gửi tới resource API; định dạng và ràng buộc do authorization server quy định. |

**Sai lầm nghiêm trọng:** API chấp nhận ID token của frontend chỉ vì ID token có chữ ký IdP hợp lệ. ID token thường có `aud` là **client ID của frontend**, không phải định danh resource API. API cần **access token dành cho chính nó**, kiểm tra loại token theo hồ sơ/định dạng được IdP hỗ trợ, và thực thi authorization dựa trên quyền thực tế.

Ngay cả khi `aud` vô tình trùng một định danh, server cần xác thực **token type hoặc profile** để không nhầm ID token thành access token. Ví dụ, JWT access token theo một profile có thể dùng protected header `typ = "at+jwt"`; áp dụng yêu cầu này khi đúng với **hợp đồng token đã chọn**, thay vì tự giả định mọi IdP đều phát claim/header giống nhau. Chỉ `aud` đúng cũng chưa đủ phân biệt loại token.

### Ví dụ luồng đăng nhập và gọi API

```mermaid
sequenceDiagram
    participant U as User
    participant C as Web client
    participant I as Authorization Server / IdP
    participant D as Document API
    participant B as Billing API
    U->>C: Đăng nhập
    C->>I: OAuth/OIDC authorization flow
    I-->>C: ID token (aud = web-client)
    I-->>C: Access token (aud = documents)
    C->>D: Bearer access token
    D->>D: Verify issuer, signature, time, type, aud=documents
    D->>D: Evaluate scope + RBAC/ABAC + tenant/object
    D-->>C: Response theo quyền
    C->>B: Cùng access token (aud=documents)
    B->>B: Verify aud=billing -> mismatch
    B-->>C: 401 invalid_token
```

Trong sơ đồ, `401` có nghĩa token không hợp lệ **cho Billing API**; không phải bản thân người dùng không có quyền thanh toán. Nếu có access token hợp lệ cho Billing API nhưng thiếu quyền cần thiết, phản hồi thường là `403` (hoặc `404` để không tiết lộ sự tồn tại của tài nguyên, theo hợp đồng API).

## 4. Resource server phải xác minh những gì?

**Kiểm tra `aud` là điều kiện bắt buộc nhưng không phải toàn bộ quy trình xác thực token.** Đối với JWT access token, một API thường cần:

1. **Lấy token từ kênh phù hợp** (ví dụ `Authorization: Bearer ...` qua HTTPS), giới hạn độ dài và từ chối input sai định dạng; không lấy danh tính từ body/query của client.
2. **Xác minh chữ ký** bằng khóa tin cậy gắn với issuer đã cấu hình, chỉ cho phép thuật toán phù hợp và không chấp nhận token không có chữ ký khi API yêu cầu JWT ký số.
3. **Xác minh `iss`** chính xác theo issuer mà hệ thống tin; lấy JWKS từ nguồn đã cấu hình, không theo URL khóa do token tự khai báo một cách tùy ý.
4. **Xác minh `aud`** chính xác là định danh API này; xử lý cả chuỗi và mảng đúng theo thư viện/chuẩn, từ chối nếu thiếu hoặc không khớp.
5. **Xác minh loại token và thời gian** (`exp`, `nbf`, các claim bắt buộc theo hợp đồng, giới hạn clock skew hợp lý); xử lý token bị thu hồi theo cơ chế hệ thống hỗ trợ.
6. **Xác minh scope và quyền thực tế** theo subject + action + resource + context ở server: vai trò, thuộc tính, ownership, tenant, trạng thái đối tượng, yêu cầu MFA... Token đúng audience vẫn có thể bị `DENY`.

Đối với **opaque access token**, resource server không tự đọc JWT claims; cần dùng cơ chế mà authorization server hỗ trợ, chẳng hạn token introspection, để nhận tình trạng token và metadata đáng tin cậy, bao gồm audience/resource restriction nếu hệ thống áp dụng. **Không bỏ qua kiểm tra audience chỉ vì token không phải JWT**; cách kiểm tra phụ thuộc hợp đồng của authorization server.

### Ví dụ TypeScript dùng thư viện `jose`

Giả sử IdP phát hành **JWT access token ký RS256** cho Document API với issuer và audience cố định. Ví dụ sau minh họa **lớp xác thực access token tại server**, sau đó vẫn phải gọi bộ máy phân quyền nghiệp vụ.

```ts
import { createRemoteJWKSet, jwtVerify } from "jose";

const ISSUER = "https://identity.example.test/";
const DOCUMENT_API_AUDIENCE = "urn:api:documents";

// JWKS endpoint phải được cấu hình, kiểm soát và sử dụng qua HTTPS.
const jwks = createRemoteJWKSet(
  new URL("https://identity.example.test/.well-known/jwks.json")
);

type VerifiedPrincipal = {
  userId: string;
  scopes: Set<string>;
};

async function verifyDocumentAccessToken(
  rawToken: string
): Promise<VerifiedPrincipal> {
  // jwtVerify kiểm tra chữ ký, issuer, audience, các ràng buộc thời gian
  // được thể hiện và cú pháp JWT theo các tùy chọn truyền vào.
  const { payload, protectedHeader } = await jwtVerify(rawToken, jwks, {
    issuer: ISSUER,
    audience: DOCUMENT_API_AUDIENCE,
    algorithms: ["RS256"]
  });

  // Ví dụ IdP này cam kết phát access token dạng JWT theo profile at+jwt.
  // Nếu IdP dùng profile khác, cần kiểm tra loại token theo hợp đồng đó.
  if (protectedHeader.typ !== "at+jwt") {
    throw new Error("Unexpected token type");
  }

  // Yêu cầu claim cần thiết ngay cả khi thư viện chỉ kiểm tra nếu có.
  if (typeof payload.sub !== "string" || !payload.sub ||
      typeof payload.exp !== "number") {
    throw new Error("Missing required token claims");
  }

  if (typeof payload.scope !== "string") {
    throw new Error("Missing scope claim");
  }

  return {
    userId: payload.sub,
    scopes: new Set(payload.scope.split(/\s+/).filter(Boolean))
  };
}

async function getDocument(rawToken: string, documentId: string) {
  const principal = await verifyDocumentAccessToken(rawToken);

  // Scope là điều kiện cần, chưa chứng minh quyền trên từng document.
  if (!principal.scopes.has("document:read")) {
    throw new ForbiddenError("Insufficient scope");
  }

  // Lấy metadata từ nguồn đáng tin cậy, không dùng tenant/owner client gửi.
  const resource = await documentRepository.getAuthorizationMetadata(documentId);
  if (!resource) throw new NotFoundError();

  const allowed = await policyEngine.canReadDocument({
    subjectId: principal.userId,
    resource
    // Bổ sung tenant/ngữ cảnh đã xác minh theo policy triển khai thực tế.
  });
  if (!allowed) throw new ForbiddenError("Access denied");

  // Repository phải tiếp tục bảo đảm ranh giới resource/tenant lúc đọc.
  return documentRepository.readAuthorized(principal.userId, documentId);
}
```

**Giới hạn của ví dụ:** các adapter `documentRepository`, `policyEngine`, `ForbiddenError` chưa được triển khai; hàm `getDocument` giả định mọi access token có `sub` là người dùng và `scope` dạng chuỗi. Trong hệ thống thực, token **client credentials** có thể đại diện service account, claim và quy tắc phân quyền khác. Cần cấu hình issuer, key, thuật toán, loại token và cấu trúc quyền theo IdP, đồng thời có middleware ánh xạ lỗi token không hợp lệ thành `401` mà không để lộ token hoặc stack trace.

Việc đã kiểm tra audience ở API gateway **không mặc nhiên thay thế việc kiểm tra tại backend** nếu backend nhận token trực tiếp, có đường gọi nội bộ khác hoặc gateway không truyền bằng chứng xác thực đáng tin cậy. Thiết kế tin cậy gateway phải có ranh giới mạng, mTLS/identity giữa service và cơ chế chống giả mạo header rõ ràng.

## 5. Audience khác scope, role và tenant thế nào?

Hãy xét một token có:

```json
{
  "aud": "urn:api:documents",
  "scope": "document:read",
  "sub": "user-A",
  "tenant_id": "tenant-1"
}
```

Token này chứng minh (sau khi được xác minh đầy đủ) rằng Document API là bên nhận dự kiến và token mang scope `document:read`. Nó **không chứng minh** `user-A` được đọc `doc-99` thuộc `tenant-2` hoặc được đọc tất cả tài liệu của `tenant-1`.

Phân quyền ở server còn phải trả lời:

- **RBAC:** vai trò/permission hiện hành của `user-A` có cho phép đọc loại tài liệu này không?
- **ABAC:** tài liệu có thuộc loại nhạy cảm đòi hỏi MFA, trạng thái công việc hay điều kiện thời gian nào không?
- **Object-level:** `user-A` có là owner, thành viên được chia sẻ hoặc có quan hệ hợp lệ với `doc-99` không?
- **Tenant boundary:** tenant của chủ thể đã được xác thực/ủy quyền có khớp tenant của tài nguyên theo policy không?
- **Context:** thiết bị, phiên xác thực, mức MFA, chính sách và trạng thái tài nguyên có còn hợp lệ không?

Ví dụ, `POST /invoices/888/approve` cần token dành cho Billing API; sau đó vẫn phải kiểm tra `invoice:approve`, vai trò người duyệt, tenant của hóa đơn và trạng thái `PENDING`. Audience đúng chỉ là **cửa kiểm tra đầu tiên**, không phải giấy phép tự động phê duyệt hóa đơn.

### Không dùng audience làm tên tenant hoặc cơ chế cấp quyền

Trong một hệ thống SaaS, có thể có nhiều tenant cùng sử dụng `urn:api:documents`. Audience định danh **dịch vụ nhận token**, còn tenant là **phạm vi dữ liệu/quyền**; hai giá trị thường khác nhau. Không chấp nhận `tenant_id` trong request body chỉ vì token có đúng `aud`. Cần kiểm tra tenant claim theo quy tắc issuer và membership ở server, sau đó ràng buộc truy vấn `WHERE tenant_id = ...` hoặc cơ chế tương đương. Nếu mỗi tenant có issuer riêng, phải xác minh cặp issuer/audience đã được cấu hình tin cậy cho tenant đó, thay vì chấp nhận token từ mọi issuer cùng đặt `aud` giống nhau.

## 6. Nhiều API, gateway và lời gọi service-to-service

Một kiến trúc microservice thường có `api-gateway`, `document-service`, `search-service`, `billing-service`. Vấn đề là **API nào thực sự nhận và xử lý bearer access token?**

```mermaid
flowchart LR
  C[Client] -->|Token A: aud=documents| G[Gateway]
  G -->|Token A| D[Document API]
  D -->|Token exchange / internal credential| I[Authorization Server]
  I -->|Token B: aud=search| D
  D -->|Token B| S[Search API]
  G -.->|Token A gửi thẳng| S
  S -.->|Reject: wrong audience| X[401]
```

Nếu downstream `search-service` là một resource server **riêng**, nó nên nhận một token/credential dành cho nó hoặc một cơ chế xác thực service-to-service đã được xác định rõ. Không đơn giản chuyển token dành cho `document-api` đến `search-service` và cho phép `search-service` bỏ qua kiểm tra `aud`.

Một số mô hình phù hợp tùy kiến trúc:

| Mô hình | Cách xử lý audience | Điều cần bảo vệ |
|---|---|---|
| **Token riêng từng API** | Client xin access token có audience cho API mục tiêu. | Không tái sử dụng token A khi gọi API B. |
| **Token exchange / on-behalf-of** | Service phía trước trao đổi token ở authorization server để nhận token mới với audience của downstream. | Ràng buộc actor/subject, scope, tenant, lifetime và không nâng quyền khi trao đổi. |
| **Workload identity / client credentials** | Service dùng danh tính của chính mình và token audience của downstream. | Tách quyền của service khỏi quyền người dùng; không suy ra quyền user từ service token. |
| **Một logical resource server gồm nhiều endpoint** | Các thành phần thực sự chia sẻ cùng một resource identifier theo thiết kế của IdP. | Ranh giới tin cậy phải được thống nhất; mỗi endpoint vẫn kiểm tra action, object, tenant. |

**Multi-audience token** chỉ phù hợp khi authorization server và các resource server đã thiết kế chấp nhận các audience đó. Dùng một token `aud = [documents, billing, admin]` cho mọi API làm tăng phạm vi nơi bearer token bị đánh cắp có thể được sử dụng. Ưu tiên giới hạn audience, scope và thời gian sống theo nhiệm vụ.

Nếu gateway xác thực token thay backend, backend cần nhận **assertion/danh tính nội bộ chống giả mạo**, xác thực gateway như một chủ thể đáng tin, và hiểu rõ API nào chịu trách nhiệm cuối cùng cho object-level/tenant authorization. Header `X-User-Id` do client tự đặt không thể thay thế token đã kiểm tra.

## 7. Trường hợp sử dụng sai và cách ngăn chặn

| Sai sót | Hệ quả | Cách khắc phục |
|---|---|---|
| Chỉ `decode()` JWT, không verify chữ ký | Client có thể tự sửa `aud`, `sub`, `scope`. | Verify chữ ký/issuer/audience bằng thư viện phù hợp. |
| Bỏ kiểm tra `aud` vì token có chữ ký hợp lệ | Token của dịch vụ A bị chấp nhận ở dịch vụ B. | Mỗi API cấu hình audience riêng và xác minh chính xác. |
| Chấp nhận mọi audience cùng tiền tố | Token dành cho API không liên quan lọt qua. | So khớp định danh audience đầy đủ theo allowlist. |
| Nhận ID token ở resource API | Nhầm token đăng nhập với token dùng gọi tài nguyên. | Phân biệt loại token/profile; API chỉ nhận access token phù hợp. |
| Chỉ kiểm tra `aud` và `scope` | BOLA/IDOR, truy cập chéo tenant hoặc vượt trạng thái object. | Thực thi RBAC/ABAC/object/tenant ở server và tầng dữ liệu. |
| Tự tải JWKS theo header `jku` không kiểm soát | Kẻ tấn công có thể định hướng nguồn khóa xác minh. | Pin issuer/JWKS endpoint từ cấu hình tin cậy, giới hạn thuật toán. |
| Lấy audience mong đợi từ tham số client | Client chọn `aud` khiến chính sách kiểm tra vô nghĩa. | Audience phải là cấu hình của API/resource server. |
| Gửi token của API A qua API B khi gọi nội bộ | Cross-service token replay và ranh giới quyền không rõ. | Token exchange hoặc credential riêng cho downstream. |
| Cache kết quả `ALLOW` chỉ theo `sub` | Dùng lại quyền sai action/resource/tenant/audience. | Cache key và invalidation phải phản ánh đúng các dependency. |
| Log toàn bộ bearer token khi audience mismatch | Rò rỉ credential có thể dùng ở API khác. | Ghi mã lỗi, issuer/audience đã kiểm soát, request ID; không log token thô. |

**Confused deputy** có thể xảy ra khi một dịch vụ có nhiều quyền thực thi thay cho client, nhưng không kiểm tra token được phát hành cho đúng đối tượng nhận và đúng phạm vi ủy quyền. Audience là một cơ chế giảm nguy cơ nhầm bên nhận; kiểm soát ủy quyền giữa các actor và resource vẫn cần thiết.

## 8. Khi audience sai, API phải phản hồi và ghi log ra sao?

Đối với bearer access token, việc thiếu token, sai chữ ký, hết hạn, sai issuer, sai type hoặc **không khớp audience** thường được xử lý như **token không hợp lệ** và phản hồi `401 Unauthorized`. API có thể kèm header `WWW-Authenticate: Bearer ...` theo hợp đồng giao thức; không nên phản hồi thông tin chi tiết về khóa, nội dung token hoặc nội bộ policy. Token đúng audience nhưng thiếu scope/quyền hành động thường bị từ chối bằng `403 Forbidden` (trong một số API, `404` dùng để không tiết lộ resource).

Các sự kiện cần tách biệt:

- **Authentication/token validation event:** `INVALID_AUDIENCE`, `INVALID_ISSUER`, `EXPIRED_TOKEN`, `INVALID_SIGNATURE`, `WRONG_TOKEN_TYPE`. Chưa nên coi đây là quyết định authorization về resource cụ thể.
- **Authorization decision event:** `ALLOW`, `DENY` và `ERROR` dựa trên subject/action/resource/context sau khi token hợp lệ; reason như `TENANT_MISMATCH`, `ROLE_MISSING`, `OWNER_MISMATCH`.
- **Business audit event:** tài liệu đã thực sự được đọc/tải/xuất hay hóa đơn đã được duyệt sau khi authorization `ALLOW`.

Ví dụ một event xác thực token thất bại, tối thiểu và không chứa bearer token:

```json
{
  "event_type": "ACCESS_TOKEN_VALIDATION_FAILED",
  "occurred_at": "2026-11-28T12:00:00Z",
  "service": "billing-api",
  "request_id": "req-91a",
  "failure_code": "INVALID_AUDIENCE",
  "expected_audience": "urn:api:billing"
}
```

Không ghi token, refresh token, cookie hay thông tin từ JWT **chưa được xác minh** như thể là danh tính đáng tin. Nếu muốn thống kê issuer/audience từ token không hợp lệ, phải đánh dấu rõ là **untrusted input**, lọc độ dài, giới hạn trường và quyền truy vấn để tránh log injection và rò rỉ. Nên giám sát tỷ lệ token sai audience tăng đột biến: nguyên nhân có thể là cấu hình OAuth client sai, triển khai service mới hoặc cố tình gửi token sang dịch vụ khác.

## 9. Kiểm thử tích hợp cần có

Các bài kiểm thử audience phải chạy trên **API thực nhận token**, không chỉ kiểm thử hàm decode JWT hoặc UI.

| Tình huống | Kỳ vọng |
|---|---|
| Access token có `aud = documents` gọi Document API | Qua bước audience validation; tiếp tục kiểm tra scope/role/object/tenant. |
| Cùng token gọi Billing API (`aud = billing`) | Bị từ chối `401`; không chạy thao tác nghiệp vụ. |
| Token có chữ ký hợp lệ nhưng thiếu `aud` | Bị từ chối, không dùng default audience. |
| Token có `aud` sai, hoặc chỉ khớp tiền tố/substring | Bị từ chối; so khớp chính xác. |
| `aud` là mảng chứa audience đúng | Xử lý theo hợp đồng/thư viện; chấp nhận nếu loại token và policy cho phép nhiều audience. |
| `aud` là mảng không chứa audience API | Bị từ chối. |
| Token có `aud` đúng nhưng `iss` sai | Bị từ chối; không tin mọi issuer. |
| ID token của frontend gửi đến API | Bị từ chối dù chữ ký hợp lệ, vì loại token/audience không phù hợp. |
| Token hết hạn/không hợp lệ chữ ký hoặc thuật toán | Bị từ chối; không đi vào phân quyền nghiệp vụ. |
| Token hợp lệ nhưng user đọc object tenant khác | Bị từ chối theo chính sách object/tenant và ghi authorization `DENY`. |
| Service A gọi service B bằng token chỉ dành cho A | B từ chối; khi dùng token exchange thì B chỉ nhận token mới đúng audience. |
| Client cố đặt `expectedAudience` trong request body/header | Không thay đổi audience được API dùng để verify. |

### Bài thực hành: điều tra lỗi audience

Giả sử ba thành phần có cấu hình:

```text
Web client ID: app-web-123
Document API audience: urn:api:documents
Billing API audience: urn:api:billing
```

Client gửi một JWT có `iss` tin cậy, chữ ký hợp lệ, `sub = user-7`, `aud = app-web-123`, `scope = invoice:approve` tới `POST /invoices/888/approve` của Billing API.

**Câu hỏi:** Billing API có được chấp nhận token không? Nếu sửa audience thành `urn:api:billing`, việc phê duyệt hóa đơn đã chắc chắn được cho phép chưa?

**Gợi ý lời giải:** Token với `aud = app-web-123` không dành cho Billing API; nếu đây là ID token thì còn sai **loại token**. API phải trả `401` ở bước xác thực token. Khi client xin **access token** đúng audience Billing API và mọi kiểm tra token khác đều hợp lệ, server vẫn phải xác minh scope `invoice:approve`, vai trò người duyệt, quyền theo hóa đơn, tenant và trạng thái nghiệp vụ. Nếu thiếu quyền, trả `403`/`404` tùy hợp đồng và ghi authorization `DENY`; audience đúng chỉ đưa request tới **bước kiểm tra quyền tiếp theo**.

## 10. Checklist cho hệ thống production

1. **Chỉ định audience rõ ràng** cho từng resource server hoặc logical API được quản lý, thống nhất với authorization server.
2. **Xác minh đầy đủ JWT/token:** chữ ký/nguồn khóa tin cậy, `iss`, `aud`, loại token, thuật toán và thời hạn; không chỉ decode payload.
3. **Tách loại token:** resource API nhận access token đúng mục đích; ID token của client và refresh token không được dùng thay thế.
4. **Phân quyền ở server:** sau khi xác thực token, kiểm tra scope, RBAC/ABAC, object-level, tenant, context ở mọi đường truy cập nhạy cảm.
5. **Bảo vệ các lời gọi nội bộ:** token exchange hoặc workload credential có audience downstream; không chuyển tiếp bearer token tùy tiện.
6. **Kiểm thử tình huống phủ định:** token đúng chữ ký nhưng sai audience, issuer, type, hết hạn, và token đúng audience nhưng sai quyền.
7. **Kiểm toán an toàn:** phân biệt lỗi token với quyết định `DENY`; ghi request ID, mã lỗi và metric mà không làm lộ token.

Audience đặt ranh giới **token dành cho ai**, còn authorization kiểm tra **chủ thể được làm gì với tài nguyên nào trong ngữ cảnh nào**. Kiểm tra cả hai ở phía server giúp giảm việc dùng nhầm token giữa các API và hạn chế lỗ hổng truy cập khi hệ thống dùng chung IdP, session hoặc token trong kiến trúc nhiều dịch vụ.
