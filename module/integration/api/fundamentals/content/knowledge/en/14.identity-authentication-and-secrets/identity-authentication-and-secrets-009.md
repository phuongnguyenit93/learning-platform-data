# Phân biệt token tự chứa, token tham chiếu và định dạng JWT

## 1. Ba thuật ngữ dễ bị nhầm thành một

Một ứng dụng gọi API lấy đơn hàng bằng access token:

```http
GET /v1/orders/ORD-1042 HTTP/1.1
Host: api.shop.example
Authorization: Bearer <access-token>
Accept: application/json
```

Để xử lý request, Orders API cần biết **token có hợp lệ không**, **nó do ai cấp**, **được cấp cho API nào**, **đã hết hạn hay bị thu hồi chưa**, và **caller có được đọc đơn ORD-1042 không**. Tuy nhiên, hai hệ thống có thể đạt được kết quả này bằng các cách rất khác nhau:

- **Token tự chứa** (*self-contained token*): token mang những dữ liệu và bằng chứng xác thực đủ để resource server kiểm tra một tập điều kiện mà không cần tra cứu thông tin gốc cho **mỗi request**.
- **Token tham chiếu** (*reference token*, thường gọi là *opaque token* trong OAuth): token chủ yếu là một giá trị đại diện, dùng để tra cứu trạng thái/quyền tại authorization server hoặc dịch vụ quản lý token.
- **JWT — JSON Web Token**: một **định dạng biểu diễn claims** theo RFC 7519, được bảo vệ bằng cơ chế JOSE như JWS (chữ ký/MAC) hoặc JWE (mã hóa). JWT **không phải tên chung cho mọi access token** và không tự quyết định token được sử dụng, xác minh hoặc thu hồi như thế nào.

**Phân biệt quan trọng:** “tự chứa hay tham chiếu” nói về **mô hình thông tin/xác minh**; “JWT hay chuỗi opaque” nói về **định dạng**. Đây là các trục phân loại có liên quan nhưng **không đồng nhất**.

Trong chương **Danh tính, xác thực và thông tin bí mật** thuộc module `INTEGRATION_API_FUNDAMENTALS`, bài này hướng đến thiết kế API như một **hợp đồng giao tiếp** giữa client, authorization server và resource server. Ta sẽ cân nhắc HTTP, bearer credentials, xác thực, phân quyền, hiệu năng, khả năng thu hồi, bảo vệ thông tin bí mật và tính tương thích.

### 1.1. Tình huống xuyên suốt

Một hệ thống có:

- **Client**: ứng dụng di động và hệ thống đối tác gửi HTTP request.
- **Authorization Server (AS)**: xác thực chủ thể và cấp access token theo chính sách.
- **Resource Server (RS)**: Orders API bảo vệ dữ liệu đơn hàng.
- **Identity Provider (IdP)**: có thể tham gia đăng nhập; không nhất thiết là một thành phần vật lý khác AS.

RS có thể kiểm tra một access token bằng cách xác minh chữ ký và claims **tại chỗ** hoặc gửi token đến một **introspection endpoint** đáng tin cậy. Client thường chỉ cần biết token là credential để gửi theo cơ chế được giao thức quy định; nó **không nên dựa vào cấu trúc bên trong access token**.

## 2. Token là bằng chứng được trình bày, không đồng nghĩa một phiên đăng nhập

Trong kiến trúc API, token là một giá trị được trình bày để thực hiện chức năng bảo mật hoặc ủy quyền. Giá trị đó có thể mang claims, hoặc đóng vai trò khóa tra cứu dữ liệu trên server. Một access token dùng với `Authorization: Bearer` trao quyền cho **bên đang giữ token** trong phạm vi mà resource server chấp nhận, trừ khi có sender constraint bổ sung.

| Khái niệm | Câu hỏi trả lời | Ví dụ |
| --- | --- | --- |
| **Authentication** | Chủ thể/caller đã được xác minh là ai? | Người dùng đăng nhập qua IdP, client dùng mTLS hoặc credential khác. |
| **Authorization** | Caller được phép làm gì trên tài nguyên nào? | Scope `orders:read`, kiểm tra tenant và quyền sở hữu order. |
| **Access token** | Credential để truy cập tài nguyên/API nào? | Token do AS cấp cho Orders API. |
| **ID token** | Tuyên bố về sự kiện xác thực của người dùng dành cho OIDC client nào? | JWT chứa `iss`, `sub`, `aud` theo OpenID Connect. |
| **Refresh token** | Credential giúp client xin access token mới theo cơ chế được phép. | Token được AS kiểm soát; không gửi đến Orders API. |
| **Session cookie** | Cơ chế duy trì trạng thái hoặc tham chiếu phiên trong ứng dụng web. | Cookie của ứng dụng/BFF; không mặc nhiên là access token. |

Một token có thể liên quan đến một phiên đăng nhập, nhưng **không có một phép đồng nhất bắt buộc** giữa “JWT”, “session” và “đã xác thực”. JWT có thể mã hóa các claims về phiên, dùng làm ID token hoặc access token; một token opaque cũng có thể đại diện cho cùng loại quyền.

### 2.1. Các bên trong luồng ủy quyền

```mermaid
flowchart LR
    C["Client / ứng dụng"] -->|"Xin token qua flow được phép"| AS["Authorization Server"]
    AS -->|"Cấp access token"| C
    C -->|"Authorization: Bearer token"| RS["Orders API / Resource Server"]
    RS -->|"Dữ liệu sau kiểm tra quyền"| C
    RS -.->|"Có thể introspect token"| AS
```

Luồng này là **mô hình vai trò**, không phải hướng dẫn đầy đủ cho mọi OAuth grant. Ứng dụng công khai như mobile/browser thường cần Authorization Code với PKCE khi áp dụng OAuth 2.0; client credentials phù hợp cho những tình huống máy-đến-máy đã được thiết kế. Không chọn loại token chỉ dựa vào việc client là “web” hay “backend”.

## 3. Token tự chứa: xác minh cục bộ với dữ liệu đã ký

Một **self-contained access token** có thể mang các claims như issuer, subject, audience, thời điểm hết hạn và permissions/scope. Khi token được ký đúng, resource server có thể kiểm tra:

1. Chữ ký/MAC bằng **khóa và thuật toán tin cậy được cấu hình trước**.
2. Issuer (`iss`) có đúng authorization server được tin cậy hay không.
3. Audience (`aud`) có chứa identifier của **chính resource server** không.
4. Token còn hiệu lực theo `exp`, `nbf` và chính sách thời gian.
5. Token có đúng **loại** và **mục đích** (access token) mà endpoint chấp nhận không.
6. Claims về scope/permission đủ để tiếp tục **kiểm tra quyền trên từng tài nguyên cụ thể** không.

Ví dụ claims **minh họa**, chưa phải JWT hoàn chỉnh và không phải credential có thể dùng:

```json
{
  "iss": "https://auth.example.org/",
  "sub": "user-81a",
  "aud": "api://orders",
  "iat": 1900000000,
  "nbf": 1900000000,
  "exp": 1900003600,
  "jti": "token-instance-57",
  "client_id": "mobile-app",
  "scope": "orders:read"
}
```

Các số thời gian trên là **Unix time giả định để giải thích**, không phải token được cấp hiện tại. Một resource server không được tin claims này chỉ vì JSON parse được: nó phải kiểm tra bằng một cơ chế mật mã đáng tin cậy và quy tắc claims phù hợp.

### 3.1. Lợi ích

- **Không phải gọi authorization server ở mỗi request** khi mọi điều kiện đã có trong token và khóa xác minh còn hiệu lực.
- Hợp lý cho lượng truy cập cao và các dịch vụ phân tán có thể nhận khóa công khai/JWKS.
- Tránh phụ thuộc vào độ trễ mạng của introspection cho việc kiểm tra chữ ký tại chỗ.
- Claims có thể giúp resource server quyết định lớp quyền ban đầu mà không phải giải mã một session ID.

### 3.2. Đánh đổi

- **Thu hồi không tức thời** nếu RS chỉ kiểm tra chữ ký và thời hạn. Token đã cấp có thể vẫn hợp lệ tới `exp`, dù người dùng vừa bị khóa hoặc đổi quyền.
- Permission/role trong token là **ảnh chụp tại thời điểm cấp**, có thể khác trạng thái mới nhất.
- Claims lớn làm token dài, tăng kích thước header trên mỗi request.
- Nhiều resource servers phải cấu hình thuật toán, issuer, audience, key rotation và validation thống nhất.
- Nếu token không mã hóa, các claims có thể **đọc được** bởi bất kỳ ai cầm token.

**Lưu ý:** token tự chứa không buộc dùng JWT, không buộc dùng bearer token và cũng không buộc chấp nhận mọi claims như sự thật vĩnh viễn. Nó chỉ mô tả cách token mang thông tin để xác minh theo một thiết kế cụ thể.

## 4. Token tham chiếu: một giá trị trỏ đến trạng thái được quản lý

Một **reference token** thường là chuỗi không mang ngữ nghĩa mà client hoặc RS có thể tự diễn giải:

```text
4FJ8y2k8cX...<giá trị minh họa được lược bỏ>...7pQ
```

Đây chỉ là minh họa, không phải token thật. Chuỗi được thiết kế khó đoán và đủ entropy; server không nên sử dụng ID tăng dần hoặc thông tin cá nhân dưới dạng “opaque token”.

Khi nhận token, Orders API không thể tự suy ra `sub` hay `scope` từ chuỗi. Nó phải dựa vào **introspection**, token store được chia sẻ theo kiến trúc đáng tin cậy hoặc một cơ chế tra cứu được công bố.

```mermaid
sequenceDiagram
    participant C as Client
    participant R as Orders API
    participant A as Authorization Server
    C->>R: GET /orders + opaque access token
    R->>A: POST /introspect (đã xác thực RS)
    A-->>R: active, scope, sub, aud, iss, exp...
    R->>R: Kiểm tra audience, scope, quyền resource
    R-->>C: 200 hoặc lỗi HTTP thích hợp
```

### 4.1. Lợi ích

- AS có thể thay đổi trạng thái active/revoked/expired trong kho dữ liệu có thẩm quyền.
- Ít phải công bố claims vào credential đi qua client, proxy và logs.
- Có thể cập nhật một số quyền tại nguồn mà không phải chờ claims trong token cũ hết hạn — **nếu** introspection phản ánh thay đổi đó và cache không giữ dữ liệu cũ.
- RS không cần biết định dạng nội bộ của token; AS có thể thay cơ chế biểu diễn phía sau.

### 4.2. Đánh đổi

- Validation có thêm **lần gọi mạng hoặc phụ thuộc cache**.
- Authorization server và introspection endpoint có thể trở thành điểm nghẽn hoặc điểm lỗi.
- Nếu cache kết quả introspection để tăng hiệu năng, việc thu hồi và thay đổi quyền có độ trễ theo TTL.
- Cần cơ chế xác thực RS, network policy, TLS, giới hạn truy vấn và bảo vệ endpoint khỏi token probing.
- Không thể coi opaque token là “tự động bảo mật” nếu token vẫn là **bearer credential** bị đánh cắp.

Một reference token không bắt buộc được lưu trong một bảng quan hệ: AS có thể dùng nhiều storage/validation strategies. “Reference” nói về việc phải tham chiếu một nguồn quyết định có thẩm quyền, không quy định một công nghệ backend duy nhất.

## 5. JWT là định dạng claims, không phải mô hình thu hồi

**JWT (RFC 7519)** là một cách biểu diễn claims dưới dạng JSON được bảo vệ bằng JOSE. Cách gặp nhiều nhất trong OAuth access token là **JWT được ký bằng JWS**, với ba thành phần compact phân cách bằng dấu chấm:

```text
BASE64URL(protected-header).BASE64URL(payload).BASE64URL(signature)
```

Ví dụ phần nội dung trước khi ký:

```json
{
  "alg": "RS256",
  "typ": "at+jwt",
  "kid": "as-key-2026-11"
}
```

```json
{
  "iss": "https://auth.example.org/",
  "sub": "user-81a",
  "aud": "api://orders",
  "exp": 1900003600,
  "iat": 1900000000,
  "scope": "orders:read"
}
```

`alg`, `typ` và `kid` trong header là các giá trị **bên phát token công bố**, nhưng header là **dữ liệu chưa đáng tin cho đến khi toàn bộ token được xác minh**. Resource server chỉ được chấp nhận thuật toán/issuer/key type đã **được cấu hình theo chính sách**, không làm theo bất kỳ thuật toán hay URL lấy khóa tùy ý từ token.

### 5.1. Ba phần của JWS compact

| Phần | Chứa gì? | Có bí mật không? |
| --- | --- | --- |
| Protected header | Metadata JOSE như thuật toán `alg`, key ID `kid`, type `typ`. | Thường **không**. |
| Payload | Claims JSON như `iss`, `sub`, `aud`, `exp`, `scope`. | **Không được xem là bí mật** trong signed JWT đơn thuần. |
| Signature/MAC | Giá trị mật mã để phát hiện sửa đổi và xác minh nguồn phát theo key phù hợp. | Không phải cơ chế mã hóa nội dung. |

**Base64url là encoding, không phải encryption.** Một người có token JWS thường có thể decode header/payload và đọc claims mà **không cần khóa ký**. Khả năng decode không cho phép tin rằng claims hợp lệ.

### 5.2. JWT cũng có thể được mã hóa với JWE

Một **encrypted JWT** có thể được biểu diễn theo compact JWE với **năm thành phần**:

```text
protected-header.encrypted-key.iv.ciphertext.authentication-tag
```

JWE giúp bảo vệ tính bí mật của nội dung khỏi bên không có khóa giải mã, nhưng phải cấu hình thuật toán, khóa, xác thực thông điệp và kiểm tra claims phù hợp. JWT cũng có thể được **ký rồi mã hóa** (nested JWT) khi yêu cầu bảo mật và profile hỗ trợ.

Không dùng quy tắc “JWT luôn có ba dấu chấm” hoặc “mọi token có hai dấu chấm đều là access token hợp lệ”. Kiểu compact JWS thường có **ba phần**, compact JWE có **năm phần**, nhưng **hình dáng không chứng minh nguồn gốc, mục đích hay quyền**.

### 5.3. JWT không đồng nghĩa token tự chứa

Một JWT có thể chỉ chứa định danh tham chiếu đến trạng thái khác hoặc cần tra cứu quyền mới nhất. Ngược lại, self-contained token có thể dùng một định dạng khác JWT nếu hệ thống có cơ chế tương ứng. Thực tế **JWT access token được ký** thường dùng làm self-contained token, nhưng đó là **một cách triển khai**.

## 6. Ma trận phân loại theo các trục độc lập

| Trục | Các lựa chọn | Đừng suy luận sai |
| --- | --- | --- |
| **Cách xác minh/truy xuất quyền** | Self-contained, reference/lookup, hybrid | Cùng cấu trúc chuỗi không buộc cùng mô hình thu hồi. |
| **Định dạng** | JWT/JWS, JWT/JWE, opaque string, định dạng riêng | Không nhìn thấy dấu chấm không có nghĩa token yếu. |
| **Cơ chế trình bày** | Bearer, sender-constrained (mTLS, DPoP...), cơ chế khác | JWT có thể là bearer **hoặc** sender-constrained. |
| **Mục đích** | Access token, ID token, refresh token, token chuyên dụng | JWT không mặc nhiên là access token. |
| **Nơi kiểm tra** | Local signature verification, introspection, phối hợp | Có JWT vẫn có thể tra cứu trạng thái nếu chính sách yêu cầu. |
| **Tính bí mật của claims** | JWS chỉ xác thực, JWE mã hóa, opaque | Chữ ký **không mã hóa** payload. |
| **Vòng đời** | Short-lived, long-lived, revocable, rotating | `exp` tự nó không thực hiện thu hồi tức thời. |

Ví dụ một kiến trúc kết hợp: Orders API xác minh signed JWT cục bộ, nhưng với thao tác **hoàn tiền**, nó còn kiểm tra trạng thái tài khoản/quyền giao dịch từ hệ thống có thẩm quyền. Khi đó token vẫn tự chứa các claims cơ bản, nhưng quyết định cấp quyền cuối cùng có **tra cứu trực tuyến**. Đây không phải mâu thuẫn; nó chỉ có đánh đổi hiệu năng và tính nhất quán.

## 7. Phân biệt OAuth access token, OIDC ID token và refresh token

### 7.1. Access token

Access token được **client** trình bày cho **resource server** để truy cập protected resources. Dạng token và cách RS xác minh phụ thuộc hợp đồng AS–RS. Trong OAuth 2.0, client **không nên giả định nội dung token có thể parse**; access token có thể opaque hoặc JWT.

```http
GET /v1/orders HTTP/1.1
Host: api.shop.example
Authorization: Bearer <access-token>
```

Bearer token trong header là credential nhạy cảm. Phải dùng HTTPS, không ghi giá trị token vào log/traces hoặc URL query. Một bearer token bị lộ có thể bị dùng lại trong phạm vi còn hiệu lực.

### 7.2. ID token của OpenID Connect

**ID token** là token về **sự kiện xác thực danh tính**, được gửi cho OIDC relying party/client. Theo OpenID Connect, ID token là JWT có những claims như `iss`, `sub`, `aud`, `exp`, `iat` theo profile.

**Không dùng ID token làm access token cho Orders API.** ID token thường có `aud` là **client ID**, không phải Orders API. Nếu Orders API chỉ thấy JWT có chữ ký đúng rồi cho phép truy cập, nó dễ mắc **token confusion / cross-JWT confusion**.

### 7.3. Refresh token

Refresh token cho phép client xin access token mới tại authorization server theo grant/policy thích hợp. Nó là credential có mức nhạy cảm cao, thường có vòng đời khác access token và có thể được rotation/reuse detection. **Refresh token không phải credential để gọi trực tiếp Orders API**.

AS có thể chọn refresh token opaque hoặc một định dạng khác; việc “refresh token là JWT” không phải yêu cầu của OAuth. Đối với public client, thiết kế bảo vệ refresh token cần xét các yêu cầu bảo mật hiện hành như rotation hoặc sender constraint khi áp dụng.

### 7.4. Đừng suy quyền chỉ từ chữ “JWT”

Hai token cùng là signed JWT vẫn có thể dùng cho hai audience, hai mục đích và hai tập chính sách khác nhau. RS phải xác minh **token type/purpose, issuer, audience và chính sách cấp quyền**. Không thể dùng `sub` trùng nhau làm lý do cho phép dùng token của dịch vụ A ở dịch vụ B.

## 8. Luồng xác minh access token tự chứa

```mermaid
sequenceDiagram
    participant C as Client
    participant R as Orders API
    participant J as JWKS tin cậy
    participant DB as Orders DB
    C->>R: Authorization: Bearer signed JWT
    R->>J: Lấy/cập nhật khóa công khai khi cần
    J-->>R: JWKS theo issuer đã cấu hình
    R->>R: Verify signature + iss/aud/exp/type/scope
    R->>DB: Đọc order trong tenant và kiểm tra quyền
    DB-->>R: Dữ liệu đã được cấp quyền
    R-->>C: 200 + representation
```

JWKS có thể đã được cache; **không** nên fetch key ở mỗi request. JWKS endpoint phải đến từ cấu hình hoặc metadata discovery **đã được kiểm chứng cho issuer đáng tin**, không tự đi theo một URL tùy ý do `jku`/`x5u` trong token cung cấp.

### 8.1. Checklist xác minh bắt buộc theo contract

1. **Chỉ nhận token từ nguồn được phép:** xác định issuer và quy tắc trust.
2. **Verify chữ ký/MAC:** dùng JOSE library đã được kiểm thử, kiểm tra thuật toán và kiểu khóa được allowlist.
3. **Không chấp nhận `alg: none`** hoặc thuật toán không được cấu hình cho access token đang xét.
4. **Kiểm tra `iss`:** so khớp chính xác issuer; với multi-issuer phải dùng trust config theo từng issuer.
5. **Kiểm tra `aud`:** token phải dành cho Orders API; không nhận access token chỉ dành cho Payments API.
6. **Kiểm tra `exp`:** từ chối token hết hạn, có chính sách clock skew nhỏ và rõ ràng.
7. **Kiểm tra `nbf` khi có, và `iat` theo profile/policy:** không chấp nhận thời gian không hợp lý.
8. **Kiểm tra loại token:** `typ` hoặc những dấu hiệu profile bắt buộc; phân biệt access token với ID token.
9. **Kiểm tra scope/permissions và ngữ cảnh caller:** có quyền thao tác chung không?
10. **Phân quyền trên đối tượng:** tenant/ownership/operation state của từng order vẫn phải được tra cứu và kiểm tra.
11. **Chống replay, revocation và sender constraint khi cần:** kiểm tra `jti`/`cnf` hoặc trạng thái khác theo thiết kế.
12. **Kiểm soát lỗi:** trả `401`/`403` thích hợp mà không làm lộ token hay chi tiết khóa.

Việc verify chữ ký chỉ xác nhận token được ký bằng khóa phù hợp và **nội dung không bị sửa đổi dưới cơ chế đó**. Chữ ký hợp lệ **không** có nghĩa người dùng hiện vẫn làm việc tại công ty, đơn hàng thuộc tenant của họ hoặc đã được cấp mọi thao tác.

## 9. Ví dụ mã xác minh JWT với thư viện đáng tin cậy

Mẫu TypeScript dùng ý tưởng API của thư viện JOSE hiện đại; đây là **ví dụ học tập**, cần kiểm tra API phiên bản thực tế và triển khai chính sách phù hợp:

```typescript
import { createRemoteJWKSet, jwtVerify } from "jose";

const trustedIssuer = "https://auth.example.org/";
const expectedAudience = "api://orders";
const jwks = createRemoteJWKSet(
  new URL("https://auth.example.org/.well-known/jwks.json")
);

async function verifyOrdersAccessToken(token: string) {
  const { payload, protectedHeader } = await jwtVerify(token, jwks, {
    issuer: trustedIssuer,
    audience: expectedAudience,
    algorithms: ["RS256"],
    typ: "at+jwt",
    clockTolerance: "30s"
  });

  // Các điều kiện của profile cụ thể phải được kiểm tra thêm:
  if (typeof payload.sub !== "string" || payload.sub.length === 0) {
    throw new Error("TOKEN_SUBJECT_INVALID");
  }
  if (typeof payload.scope !== "string") {
    throw new Error("TOKEN_SCOPE_INVALID");
  }

  const scopes = new Set(payload.scope.split(" ").filter(Boolean));
  if (!scopes.has("orders:read")) {
    throw new Error("INSUFFICIENT_SCOPE");
  }

  return {
    subject: payload.sub,
    issuer: payload.iss,
    scopes,
    keyId: protectedHeader.kid
  };
}
```

**Những giới hạn cần hiểu trước khi áp dụng:**

- `typ: "at+jwt"` là ví dụ cho token profile tương ứng, đặc biệt phù hợp khi AS phát OAuth JWT access token theo **RFC 9068**. Nếu AS dùng profile khác, **không giả vờ mọi JWT phải có header này**; phải thống nhất chính sách loại token.
- `algorithms: ["RS256"]` minh họa allowlist; thuật toán thực tế, issuer URL, JWKS endpoint và key rotation phải được AS–RS thỏa thuận. Không copy danh sách tùy tiện.
- Hàm chưa xác minh quyền trên từng order, tenant, session/consent/revocation, DPoP/mTLS binding hoặc mọi claim của RFC 9068.
- Không lấy `kid` làm URL, không log token, không lưu `payload` chưa validate vào session hoặc trust context.
- Library cần được cập nhật theo phiên bản bảo mật; không tự triển khai chữ ký JWT bằng cách nối chuỗi thủ công.

### 9.1. Vì sao chỉ decode JWT là nguy hiểm?

Phản ví dụ:

```javascript
// KHÔNG dùng làm cơ chế xác thực!
const middlePart = incomingToken.split(".")[1];
const claims = JSON.parse(base64urlDecode(middlePart));
if (claims.role === "admin") {
  // Đây là tin dữ liệu người gọi cung cấp mà chưa verify chữ ký.
}
```

Bất kỳ người gửi nào cũng có thể tạo một chuỗi có phần payload ghi `"role":"admin"`. **Decode là đọc dữ liệu, verify mới kiểm tra nguồn và tính toàn vẹn theo cấu hình tin cậy.** Nếu code nhận claims trước khi xác minh, việc đổi payload có thể dẫn đến nâng quyền.

## 10. Token tham chiếu và OAuth 2.0 Token Introspection

**RFC 7662** định nghĩa một cách cho protected resource hỏi authorization server về trạng thái và metadata của token. Resource server đã được xác thực gọi endpoint qua HTTPS:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.org
Authorization: Basic <resource-server-credentials>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=<urlencoded-access-token>&token_type_hint=access_token
```

Đây là request mẫu; `<resource-server-credentials>` và token là placeholders, không phải giá trị thật. Resource server nên dùng cơ chế client authentication được AS cho phép, có thể là secret, private-key JWT hoặc mTLS tùy triển khai. `token_type_hint` là gợi ý, không phải bằng chứng để AS bỏ kiểm tra token.

Một response cho token đang hoạt động có thể là:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "active": true,
  "scope": "orders:read",
  "client_id": "mobile-app",
  "sub": "user-81a",
  "aud": "api://orders",
  "iss": "https://auth.example.org/",
  "exp": 1900003600
}
```

Với token **không còn hoạt động hoặc không được tiết lộ**, introspection có thể trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"active": false}
```

### 10.1. `200` của introspection không có nghĩa access token hợp lệ

HTTP `200 OK` trên response introspection nghĩa là **request hỏi trạng thái đã được xử lý thành công**. Resource server **phải kiểm tra** `active`:

- `active: true`: token hoạt động theo AS, nhưng RS vẫn phải xác minh audience, scope, tenant, loại token và quyền tài nguyên.
- `active: false`: không được dùng token cho truy cập; không có nghĩa introspection HTTP bị lỗi.
- Introspection trả `401`/`403` hoặc lỗi mạng: **endpoint hoặc RS authentication có vấn đề**; không được tự coi token đã được cấp quyền.

Một số AS hạn chế thông tin trả về theo danh tính RS gọi introspection. Không giả định mọi active response sẽ có toàn bộ claims được liệt kê trong ví dụ; phải định nghĩa yêu cầu tối thiểu giữa AS–RS và fail-closed khi thiếu dữ liệu bắt buộc.

### 10.2. Introspection trả thông tin nhạy cảm

Introspection endpoint phải có authentication/authorization, TLS, rate limiting, giới hạn phản hồi và bảo vệ logs. Không đặt introspection endpoint không kiểm soát để bất kỳ ai cũng có thể dò token hoặc lấy thông tin user/scope. `active: false` không nên tiết lộ lý do token của người khác không hợp lệ, trừ khi policy đặc biệt cho phép.

## 11. Cache introspection: cân bằng hiệu năng và tốc độ thu hồi

Gọi introspection cho **mọi HTTP request** có thể thêm latency và phụ thuộc availability. Cache kết quả có thể giảm tải nhưng làm tăng thời gian một token đã thu hồi còn được chấp nhận tại RS.

Ví dụ:

```text
T0:  token active, RS introspect -> true
T1:  RS cache kết quả trong 30 giây
T2:  admin thu hồi token tại AS
T3:  request mới đến RS, cache vẫn nói active
T4:  cache hết hạn, RS introspect lại -> false
```

Nếu RS tiếp tục cho phép tại T3, **thu hồi không tức thì**. Đây là một hệ quả kiến trúc phải được thỏa thuận, không phải lỗi riêng của JWT.

### 11.1. TTL cần bị giới hạn bởi token expiry

Một chính sách minh họa:

```text
cacheTTL = min(
  policyMaxCacheSeconds,
  max(0, tokenExpiration - trustedCurrentTime)
)
```

Không dùng TTL cache dài hơn thời gian token còn hiệu lực. Hạn chế hơn nữa nếu endpoint có yêu cầu thu hồi nhanh. Kết quả introspection có thể chứa các thay đổi về scope/quyền; TTL xác định **độ cũ tối đa của trạng thái cache** theo chính sách, không bảo đảm AS propagation tức thời tới mọi node.

### 11.2. Introspection lỗi thì làm gì?

Nếu AS không thể truy cập:

- **Fail closed** cho quyết định chưa thể xác thực, nhất là API nhạy cảm.
- Nếu có cache active **chưa hết hạn** và policy cho phép, RS có thể dùng trong cửa sổ cam kết.
- Không chuyển `active: unknown` thành `true` chỉ để tránh outage.
- Cần circuit breaker, deadlines, connection pooling và rate limits để tránh làm AS nghẽn thêm.
- Không phơi ra các nội dung nội bộ như secret, stack trace hoặc token khi báo lỗi cho caller.

Việc phân biệt token **không hợp lệ** với **không xác minh được do AS lỗi** hữu ích cho metrics/alert và giúp chọn HTTP response. Cách trả lỗi hạ tầng cụ thể cần được contract hóa; không tự gắn `401 invalid_token` khi thực tế không hề xác minh được token.

## 12. Thu hồi, logout và thay đổi quyền: lựa chọn kỹ thuật

Mô hình self-contained và reference khác nhau rõ nhất khi trạng thái quyền đổi sau khi token đã được cấp.

| Tình huống | Self-contained local verification | Reference/introspection |
| --- | --- | --- |
| Token tự hết hạn | RS kiểm tra `exp`. | AS/RS kiểm tra thời hạn từ trạng thái metadata. |
| Logout/thu hồi access token | Local verifier vẫn có thể chấp nhận đến `exp` nếu không có cơ chế ngoài băng. | AS đánh dấu inactive; RS thấy thay đổi khi introspect/cache hết hạn. |
| User bị khóa ngay | Claims cũ chưa phản ánh; cần kiểm tra trạng thái hoặc blacklist/epoch. | Có thể phản ánh qua AS status, với độ trễ cache/replication. |
| Đổi role hoặc scope | Claims cũ vẫn là ảnh chụp lúc cấp; có thể cần token mới. | AS có thể trả metadata mới theo policy. |
| Mất khóa ký | Cần khóa mới, thu hồi key cũ và rollout JWKS an toàn. | Thay token store/state và credentials AS–RS theo sự cố; nếu AS vẫn phát JWT có ký thì vẫn cần key policy. |
| AS tạm không sẵn sàng | JWT còn hợp lệ có thể tiếp tục được xác minh từ khóa cache. | Fresh introspection có thể không thực hiện được. |

**Một JWT bị thu hồi “trên AS” chưa tự động bị RS từ chối** nếu RS chỉ kiểm tra chữ ký/`exp`. Đó là ranh giới cần công bố giữa AS–RS và với người dùng nếu logout có ý nghĩa bảo mật quan trọng.

### 12.1. Các cách tăng tốc thu hồi với self-contained token

- **Access token ngắn hạn**: giảm thời gian tối đa của token bị lộ còn sử dụng được, đổi lại cần refresh nhiều hơn.
- **Denylist theo `jti` hoặc token digest**: RS tra cứu trạng thái thu hồi; phải quản lý storage/TTL và nhất quán.
- **User/session security epoch**: RS so sánh claim với thế hệ bảo mật hiện tại của user, nhưng cũng cần một nguồn trạng thái đủ mới.
- **Back-channel notifications / policy updates**: đẩy tín hiệu đến RS/cache, có thể bị trễ hoặc mất nếu không có cơ chế phục hồi.
- **Introspection bổ sung cho operation nhạy cảm**: hybrid validation, đổi hiệu năng lấy mức chắc chắn quyền mới nhất.
- **Sender-constrained token**: giảm khả năng token bị đánh cắp được dùng từ bên khác, **không thay cơ chế thu hồi**.

Không có cơ chế nào tự bảo đảm “logout khỏi trình duyệt làm mọi access token đã cấp biến mất tức thì” nếu các RS không được thiết kế để thực hiện chính sách đó.

## 13. Kích thước token, mạng và độ trễ

Một signed JWT có thể chứa nhiều claims và chữ ký dài hơn một opaque reference token. Vì client thường gửi access token trong `Authorization` ở **mỗi request**, token dài làm tăng:

- Băng thông request header, kể cả cho endpoint trả payload nhỏ.
- Chi phí truyền qua proxy, API gateway và service mesh.
- Chi phí parse/verify và xử lý key.
- Rủi ro vượt giới hạn kích thước header của hạ tầng hoặc log.
- Mức lộ thông tin nếu token vô tình bị ghi nhận.

Reference token có thể ngắn hơn nhưng làm tăng chi phí **introspection** nếu RS không cache hoặc AS ở xa. Cache giảm latency nhưng tạo revocation lag và yêu cầu isolation đúng scope.

| Chỉ số cần đo | Self-contained | Reference |
| --- | --- | --- |
| Kích thước header trên mỗi request | Thường lớn hơn nếu JWT nhiều claims. | Thường nhỏ hơn với chuỗi opaque ngắn. |
| P95/p99 xác minh token | Crypto + key cache; có thể ổn định cục bộ. | Network + AS/cache, phụ thuộc trạng thái hạ tầng. |
| Phụ thuộc AS trong request | Không bắt buộc ở mỗi request. | Thường có hoặc thông qua cache. |
| Chi phí cập nhật quyền | Claims cũ/RS state có thể phải đồng bộ. | Có thể kiểm tra state online; đổi lại lookup. |
| Mức rò claims khi token lộ | JWS claims thường đọc được. | Token opaque không tự lộ claims, nhưng vẫn là credential. |

**Đừng chọn JWT chỉ vì “nhanh hơn” hoặc reference token chỉ vì “thu hồi dễ”** mà không xác định SLO, mô hình đe dọa, số lượng RS, tần suất token exchange, mức thay đổi quyền và yêu cầu availability.

## 14. Claims không thay thế object-level authorization

Token chứa `"scope":"orders:read"` có thể cho phép client gọi API đọc đơn nói chung. Nhưng `orders:read` **không tự cho phép đọc mọi đơn của mọi khách hàng**.

Một handler nên kiểm tra:

```text
1. Credential có hợp lệ cho Orders API không?
2. Caller có scope/permission đọc đơn không?
3. Caller thuộc tenant nào theo nguồn tin cậy?
4. ORD-1042 có thuộc tenant/phạm vi đã được ủy quyền không?
5. Có chính sách cấm đọc dữ liệu nhạy cảm hoặc một số field không?
6. Đơn có đang ở trạng thái hạn chế hoặc thuộc chủ thể khác không?
```

Không lấy `tenantId` từ body hoặc query làm bằng chứng quyền; nếu token có claim tenant, nó vẫn phải đến từ issuer tin cậy, đúng audience và gắn với chính sách server. Trong môi trường nhiều tenant, giới hạn định danh và unique key cũng phải thống nhất trên mọi API.

### 14.1. Scope, role và permission

- **Scope** thường biểu diễn quyền được ủy quyền cho client đối với API/resource.
- **Role** có thể là vai trò của người dùng trong một ứng dụng/tenant.
- **Permission** có thể cụ thể hơn, gắn với operation hoặc resource.

Tên claims/semantics do AS–RS thiết kế; không xem `role=admin` là quyền toàn cục bất kể issuer/tenant. Một token có scope hợp lệ nhưng role thay đổi có thể cần tra cứu quyền hiện tại trước operation rủi ro cao.

### 14.2. Tài nguyên không tồn tại và quyền

Nếu người dùng gọi `GET /orders/ORD-CUA-TENANT-KHAC`, API có thể trả `403 Forbidden` hoặc `404 Not Found` theo chính sách hạn chế lộ thông tin. Token hợp lệ không tự buộc RS phải công bố resource có tồn tại hay không.

## 15. Signed JWT không bảo vệ bí mật của payload

Ví dụ một token mang các claims:

```json
{
  "sub": "user-81a",
  "email": "an@example.org",
  "internalRole": "finance-approver",
  "customerAddress": "..."
}
```

Nếu chỉ ký bằng JWS, người có token có thể đọc các claims này sau khi decode. Không đưa dữ liệu cá nhân/secret vào token chỉ vì payload không có dạng JSON hiển thị trực tiếp trên HTTP request.

### 15.1. Điều không nên đặt trong token

- Password, API secret, client secret, private key hoặc refresh token của dịch vụ khác.
- Thông tin thẻ thanh toán, số tài khoản đầy đủ, hồ sơ nhạy cảm không cần cho RS.
- Toàn bộ profile người dùng khi chỉ cần identifier và scope.
- Danh sách permission quá lớn dẫn đến header bùng nổ và khó thu hồi.
- Dữ liệu cần sửa/ẩn nhanh, không nên chờ token cũ hết hạn.

Nếu cần claims nhạy cảm, cân nhắc reference token hoặc JWE trong một kiến trúc đã kiểm soát khóa/consumer. JWE giải quyết **bí mật payload** dưới mô hình mật mã phù hợp; nó **không tự giải quyết** việc thu hồi, mất token, phân quyền tài nguyên hay XSS.

### 15.2. Chữ ký không phải mã hóa; hash không phải chữ ký

| Cơ chế | Chủ đích | Không tự bảo đảm |
| --- | --- | --- |
| JWS signature/MAC | Tính toàn vẹn và xác thực nguồn theo khóa tin cậy. | Bí mật payload. |
| JWE | Bí mật nội dung và bảo vệ theo cơ chế mã hóa được dùng. | Chính sách token lifecycle hoặc quyền truy cập. |
| Hash token ở storage | Giảm nguy cơ lộ raw credential từ một số loại dữ liệu lưu trữ. | Hợp lệ của JWT/ủy quyền resource. |
| TLS | Bảo vệ token khi truyền giữa các điểm TLS được tin cậy. | Không bảo vệ token sau khi bị log hoặc lộ tại endpoint. |
| Opaque token | Không công bố claims trực tiếp trong chuỗi. | Chống sử dụng lại nếu bearer token bị đánh cắp. |

## 16. Khóa ký, JWKS, thuật toán và key rotation

Resource server xác minh JWT **không nên tự đoán khóa** theo `kid` của token. Nó cần trust configuration, ví dụ issuer `https://auth.example.org/` và JWKS URI được AS công bố qua kênh tin cậy.

Một JWKS công khai minh họa:

```json
{
  "keys": [
    {
      "kty": "RSA",
      "use": "sig",
      "kid": "as-key-2026-11",
      "alg": "RS256",
      "n": "<base64url-modulus-redacted>",
      "e": "AQAB"
    }
  ]
}
```

**Đây không phải JWK sử dụng được:** `n` chỉ là placeholder. Với chữ ký bất đối xứng, AS giữ **private key** bí mật; RS lấy **public key** để verify. Không chia sẻ private key với mọi RS chỉ vì chúng cần kiểm tra JWT.

### 16.1. Quy trình key rotation an toàn

1. AS tạo key pair mới theo thuật toán và bảo mật đã chọn.
2. Công bố public key mới qua JWKS trước hoặc đồng thời với lúc bắt đầu phát token mới, có xét propagation/cache.
3. Bắt đầu ký bằng `kid` mới.
4. RS chấp nhận key cũ/mới **trong khoảng tương thích** đã định nghĩa.
5. Khi không còn token hợp lệ cần key cũ, ngừng công bố/cho phép key cũ theo chính sách và phối hợp cache invalidation.

Với **key compromise**, có thể cần thu hồi key ngay và vô hiệu token còn thời hạn, chấp nhận ảnh hưởng tới người dùng. Đó là quy trình sự cố khác với rotation định kỳ.

### 16.2. Tránh thuật toán và khóa bị đánh tráo

- Không chấp nhận `alg` do token quyết định mà bỏ qua allowlist.
- Không để token tự trỏ đến URL tải khóa tùy ý (`jku`, `x5u`) gây SSRF hoặc chèn khóa.
- Không dùng RSA public key như HMAC secret do nhầm thuật toán `RS256`/`HS256`.
- Không dùng cùng một key với mục đích không tương thích nếu key-policy cấm.
- Không tin vào key ID `kid` nếu nó không ánh xạ tới đúng key của **issuer đã được kiểm chứng**.
- Không bỏ qua lỗi thư viện JOSE hoặc cho phép algorithm `none` chỉ vì token parse được.

Trong hệ multi-issuer, ánh xạ issuer → allowed algorithms/JWKS/audience cần **cách ly**, tránh lấy một key đúng nhưng của issuer khác để xác thực token không thuộc nguồn tin cậy.

## 17. Bearer token, sender-constrained token và nguy cơ replay

Một bearer token được bảo vệ bởi cơ chế “ai giữ token thì có thể trình bày token”. Nếu hacker lấy được token từ log hoặc XSS, họ có thể gọi API đến khi token hết hạn/được thu hồi, trong phạm vi quyền token.

**Sender-constrained token** gắn quyền sử dụng token với bằng chứng rằng caller đang giữ một khóa/định danh được cấp phép:

- **mTLS-bound access token**: token ràng buộc với client certificate theo cơ chế OAuth mTLS (RFC 8705).
- **DPoP-bound access token**: client trình bày DPoP proof được ký bằng khóa tương ứng (RFC 9449); RS kiểm tra method, URI, proof freshness và token binding theo profile.

```text
Bearer:
  Authorization: Bearer <token>

DPoP (minh họa khái niệm):
  Authorization: DPoP <access-token>
  DPoP: <proof-JWT-signed-by-client-key>
```

Không trộn hai scheme và chỉ “thêm một header” cho có. DPoP cần kiểm tra đầy đủ proof, binding claim, replay rules, nonce nếu áp dụng và những điều kiện mà RFC/profile quy định. DPoP giảm rủi ro sử dụng token bị đánh cắp độc lập với khóa, nhưng **không phải giải pháp XSS toàn diện**: mã độc đang chạy trong cùng client có thể lợi dụng quyền truy cập khóa hoặc luồng ký tùy môi trường.

### 17.1. Replay và idempotency là hai vấn đề khác nhau

**Replay token** là việc dùng lại credential để truy cập API; **idempotent API operation** là khi cùng một request có hiệu ứng dự định tương đương khi lặp. Một token được bảo vệ replay không tự làm `POST /payments` idempotent. Một API dùng `Idempotency-Key` không tự ngăn token bị đánh cắp dùng để gọi một operation mới.

Với giao dịch tài chính, thường cần **cả bảo vệ credential lẫn cơ chế chống trùng tác động nghiệp vụ**.

## 18. Lưu trữ token và secrets theo loại client

### 18.1. Không có một nơi lưu trữ phù hợp cho mọi ứng dụng

| Ngữ cảnh | Cân nhắc |
| --- | --- |
| Backend-to-backend | Secrets/refresh token trong secret manager hoặc cơ chế credentials an toàn; quyền file/process tối thiểu, rotation và audit. |
| Ứng dụng web có BFF | Có thể để backend giữ access/refresh token, browser chỉ giữ session cookie an toàn theo kiến trúc; cần CSRF và session policy. |
| SPA chạy trong browser | Cân nhắc XSS, token exposure, lifetimes, PKCE, sender constraints và chính sách token storage; không có lựa chọn tuyệt đối miễn rủi ro. |
| Mobile/native | Sử dụng storage bảo vệ bởi hệ điều hành khi phù hợp, Authorization Code + PKCE cho public client; không nhúng client secret dài hạn như secret thực sự. |
| CI/CD hoặc service workload | Ưu tiên danh tính workload, short-lived credentials, least privilege và audit; hạn chế secret tĩnh nếu hạ tầng hỗ trợ. |

**Không để access/refresh token trong URL query** khi có cơ chế an toàn hơn; URL dễ bị ghi vào access logs, browser history và hệ thống phân tích. Không đưa token vào crash report, console, APM trace, analytics event hoặc response lỗi.

### 18.2. Cookie, XSS và CSRF

- `HttpOnly` cookie giảm khả năng JavaScript đọc cookie, nhưng không tự loại bỏ mọi tác động của XSS.
- `Secure` yêu cầu cookie chỉ được gửi trong điều kiện bảo mật phù hợp.
- `SameSite` có thể giảm một số trường hợp CSRF; ứng dụng vẫn phải thiết kế CSRF protection theo ngữ cảnh.
- Token trong bộ nhớ JavaScript không tự miễn nhiễm XSS; token trong localStorage dễ bị JavaScript có quyền origin đọc.
- Cookie/session của BFF và access token của resource server là **hai credential ở các tầng khác nhau**; không đồng nhất chúng chỉ vì cùng tham gia đăng nhập.

### 18.3. Quy tắc logs và giám sát

Mask `Authorization`, refresh tokens, client secrets, token trong form/query, DPoP proof và nội dung introspection nhạy cảm. Nếu cần correlation, dùng request ID hoặc fingerprint có kiểm soát thay vì in raw token. Tránh gắn `sub`/token IDs vào metrics label không giới hạn cardinality.

## 19. HTTP errors và hợp đồng phản hồi khi token không hợp lệ

Với HTTP Bearer token theo RFC 6750, resource server có thể phản hồi:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders", error="invalid_token"
Cache-Control: no-store
Content-Type: application/problem+json

{
  "type": "https://api.shop.example/problems/invalid-access-token",
  "title": "Không thể xác thực access token",
  "status": 401,
  "code": "INVALID_ACCESS_TOKEN"
}
```

`WWW-Authenticate` là header có ý nghĩa giao thức trong `401`. `Content-Type: application/problem+json` và mã `code` là lựa chọn hợp đồng ứng dụng; RFC 9457 không bắt buộc mọi lỗi phải có body.

Nếu token **hợp lệ** nhưng không đủ scope, `403 Forbidden` có thể được dùng cùng Bearer challenge mô tả `insufficient_scope` theo quy tắc phù hợp:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders", error="insufficient_scope", scope="orders:write"
```

Không biến mọi `403` thành `401` hoặc mọi resource không tồn tại thành `401`. Sau khi kiểm tra token, resource server vẫn phải phân quyền trên từng tài nguyên và cân nhắc `404` để không tiết lộ sự tồn tại khi chính sách yêu cầu.

### 19.1. Bảng xử lý nhanh

| Tình huống | Kết quả thường phù hợp | Client nên làm gì? |
| --- | --- | --- |
| Không có credential khi endpoint yêu cầu | `401` + challenge thích hợp | Lấy credential theo luồng được phép. |
| Token hỏng/hết hạn/chữ ký sai | `401 invalid_token` | Không tái dùng token lỗi; có thể xin token mới theo flow hợp lệ. |
| Token valid nhưng thiếu scope | `403 insufficient_scope` | Không retry vô hạn; xin đúng quyền theo quy trình. |
| Token valid, không có quyền trên order cụ thể | `403` hoặc `404` theo policy | Không thử đoán ID hoặc vượt phân quyền. |
| Introspection endpoint tạm không thể truy cập | Lỗi hạ tầng theo hợp đồng RS | Cân nhắc retry có giới hạn, không mặc định token invalid. |
| RS không có key phù hợp vì rotation chưa đồng bộ | Lỗi xác minh; không cho phép token chưa verify | Cần kiểm tra JWKS/cache/issuer, alert vận hành. |
| Rate limit token/introspection | `429` hoặc mã AS quy định | Backoff, giới hạn số lần và bảo vệ availability. |

Không có HTTP response khi DNS/TLS/network bị lỗi; client không được giả định đây là một response `401` và cũng không được lặp lại thao tác có side effect vô hạn chỉ vì lỗi mạng.

## 20. Tương thích giữa issuer và resource servers

Một thay đổi định dạng token có thể gây lỗi rộng dù endpoint nghiệp vụ giữ nguyên.

| Thay đổi | Rủi ro |
| --- | --- |
| AS đổi opaque access token thành JWT | Client đang parse/chặn độ dài token sai; RS chưa cấu hình verify JWT. |
| AS đổi JWT thành opaque | RS chỉ verify cục bộ không có introspection sẽ từ chối. |
| Đổi issuer hoặc audience string | Validation `iss`/`aud` thất bại hợp lệ cho token cũ. |
| Đổi thuật toán hoặc key type | RS không có algorithm allowlist/key tương thích. |
| Xoay `kid` mà JWKS chưa phân phối | RS không tìm được public key để verify. |
| Bổ sung hoặc bỏ `scope`/`roles` claim | RS có thể phân quyền sai hoặc không đọc được claims cần thiết. |
| Thay thời gian sống token | Tăng số lần refresh hoặc kéo dài revocation window. |
| Thay TTL introspection cache | Thay độ trễ thu hồi và tải AS. |
| Thay `typ`/profile access token | Dễ gây token-type confusion nếu RS kiểm tra không thống nhất. |

Một thiết kế tốt giúp **client không phụ thuộc định dạng access token**, còn AS và RS có một hợp đồng validation/rollout riêng: issuer IDs, allowed audiences, algorithms, JWKS/introspection metadata, claim schema, clock skew, key rotation và deprecation window.

### 20.1. Thay format không phải chỉ thay chữ `Bearer`

`Authorization: Bearer` nói cách gửi bearer credential. Nó **không nói token là JWT hay opaque**. Nếu AS đổi định dạng, client dùng Bearer có thể không đổi header, nhưng resource servers phải được cập nhật cách xác minh. Với DPoP/mTLS, cơ chế sender constraint còn thay đổi protocol/credential binding; không thể chỉ tráo string token.

## 21. Mô tả cơ chế bearer trong OpenAPI 3.1

Ví dụ cho một API nhận **OAuth access token** bằng HTTP Bearer:

```yaml
openapi: 3.1.0
info:
  title: Orders Integration API
  version: 1.0.0
servers:
  - url: https://api.shop.example/v1
components:
  securitySchemes:
    ordersBearer:
      type: http
      scheme: bearer
      bearerFormat: JWT
      description: >
        Access token do https://auth.example.org/ cấp cho
        audience api://orders. bearerFormat chỉ là thông tin
        gợi ý cho công cụ, không tự tạo cơ chế xác minh JWT.
paths:
  /orders/{orderId}:
    get:
      summary: Đọc một đơn hàng thuộc phạm vi quyền
      security:
        - ordersBearer: []
      parameters:
        - name: orderId
          in: path
          required: true
          schema:
            type: string
      responses:
        "200":
          description: Đọc đơn thành công
        "401":
          description: Thiếu hoặc access token không hợp lệ
        "403":
          description: Access token hợp lệ nhưng không đủ quyền
        "404":
          description: Không tìm thấy hoặc không được tiết lộ
```

`bearerFormat: JWT` là **hint của OpenAPI**, không khiến runtime tự kiểm tra chữ ký hay audience. Nếu API chấp nhận opaque token theo cùng Bearer scheme, có thể **bỏ `bearerFormat`** hoặc mô tả rõ loại credential mà AS cấp. OpenAPI cũng hỗ trợ `type: oauth2` và `flows` để mô tả OAuth authorization flows; chọn mô hình mô tả phù hợp với consumer và toolchain, không coi đây là chính sách runtime.

Đoạn ví dụ không biểu diễn đầy đủ OAuth discovery, token profiles, JWKS, introspection, sender binding hoặc toàn bộ authorization policy. Những thông tin này cần tài liệu/metadata AS–RS riêng và integration tests.

## 22. Cách chọn kiến trúc theo yêu cầu thực tế

Không có lựa chọn luôn tốt nhất. Bảng này mang tính định hướng, cần kiểm chứng bằng threat model và SLO.

| Yêu cầu nổi bật | Hướng cân nhắc | Đánh đổi |
| --- | --- | --- |
| Nhiều API calls, latency rất nhạy, AS có thể tạm gián đoạn | Signed self-contained access token với xác minh cục bộ | Revocation/permission changes cần chính sách ngoài token hoặc expiry ngắn. |
| Cần thay đổi/thu hồi quyền gần như tức thời | Opaque/reference token với introspection thường xuyên hoặc lookup quyền online | Network dependency và tải AS; cache làm trễ thu hồi. |
| Độ nhạy cảm claims cao | Reference token, hoặc JWE nếu thật sự cần self-contained confidential claims | Phải bảo vệ storage/introspection hoặc key decryption phù hợp. |
| Microservices và nhiều audiences | Token dành riêng cho resource, kiểm tra `aud` và scope, token exchange khi cần | Nhiều token/profiles, vận hành issuer/keys phức tạp. |
| API thanh toán rủi ro cao | Token ngắn hạn, least privilege, sender constraint/online checks khi cần | Nhiều round trips/quản lý khóa và cơ chế phục hồi. |
| Cần offline validation | Self-contained token + khóa đã có tại verifier | Phải chấp nhận chính sách hết hạn/thu hồi không thể online ngay. |
| Cần token string nhỏ | Opaque reference token thường ngắn | Khả năng tra cứu online/caching vẫn cần. |
| Client không kiểm soát được | Opaque access token hoặc che nội dung token là lợi ích bảo mật bổ sung | Opaque không bảo vệ nếu bearer bị đánh cắp. |

### 22.1. Đặt câu hỏi trước khi quyết định

1. Ai **cấp token** và ai **xác minh**?
2. Token dành cho **API/audience** nào, scope và vòng đời ra sao?
3. Thu hồi phải có hiệu lực trong vài giây, vài phút hay chỉ khi `exp`?
4. Resource server có thể mất kết nối đến AS trong bao lâu?
5. Claims có nhạy cảm hoặc thay đổi thường xuyên không?
6. Chi phí latency, token bytes, key rotation và introspection ở quy mô dự kiến là bao nhiêu?
7. Caller là browser/mobile, máy-đến-máy hay dịch vụ nội bộ; sender binding có khả thi?
8. Ai kiểm tra tenant, ownership và quyền đối với **tài nguyên cụ thể**?
9. Hệ thống xử lý token theft/replay, logout, key compromise và sự cố AS như thế nào?
10. Consumer có đang dựa sai vào việc access token “là JWT” không?

## 23. Kiểm thử hợp đồng xác minh và vòng đời token

| Nhóm kiểm thử | Tình huống | Kỳ vọng |
| --- | --- | --- |
| Signature | JWT bị sửa payload mà không ký lại | RS từ chối, không tin claims đã decode. |
| Algorithm | JWT có `alg: none` hoặc thuật toán ngoài allowlist | Từ chối. |
| Issuer | Token ký đúng nhưng `iss` của AS không được tin cậy | Từ chối. |
| Audience | Token dành cho Payments API được gửi tới Orders API | Từ chối dù chữ ký hợp lệ. |
| Token type | OIDC ID token bị gửi như access token | Từ chối theo profile/type/audience. |
| Time | Hết hạn `exp`, `nbf` trong tương lai ngoài tolerance | Từ chối. |
| Key rotation | Token mới `kid` mới, public key sẵn ở JWKS | Verify thành công sau khi cache refresh đúng chính sách. |
| Key compromise | Key cũ bị loại khỏi trust policy | Không chấp nhận token ký bằng key bị thu hồi theo kế hoạch. |
| Scope | Thiếu `orders:read` | `403`/Bearer challenge thích hợp, không trả resource. |
| Object authorization | Có `orders:read` nhưng order thuộc tenant khác | Không lộ dữ liệu, `403`/`404` theo policy. |
| Introspection inactive | `HTTP 200` + `{"active":false}` | RS từ chối access token. |
| Introspection outage | AS timeout hoặc trả 5xx | Không mặc định active; dùng fail-closed/cache còn hiệu lực theo policy. |
| Revocation | Token bị thu hồi giữa hai lần gọi | Thời gian RS ngừng chấp nhận nằm trong cam kết TTL/thu hồi. |
| Cache TTL | Token sắp hết hạn trong 5 giây | Introspection cache không vượt `exp`. |
| Multi-issuer | Hai AS dùng trùng `kid` | Không trộn khóa/trust giữa issuers. |
| Replay | Token bị lộ dùng từ client khác | Bearer được nhận diện là rủi ro; sender constraint giảm misuse theo thiết kế. |
| HTTP logging | Request token qua gateway/traces | Credential được redact, không lộ trong log. |
| Compatibility | AS đổi JWT ↔ opaque | RS dùng cơ chế đã công bố, client không parse token. |

### 23.1. Kiểm thử trên đường đi thực

Không chỉ unit test hàm verify JWT. Nên thử request từ client qua CDN/gateway, xác minh:

- `Authorization` không bị log hoặc vô tình chuyển tới origin ngoài phạm vi.
- RS không tin header identity do client tự khai như `X-User-ID`.
- TLS termination và trust boundaries giữa gateway–backend được kiểm soát.
- Cache HTTP không trả response dữ liệu cá nhân cho caller khác.
- JWKS/introspection cache hành xử đúng khi rollout key, AS outage và token revoked.
- Một API có status `401`/`403` đúng nhưng **không phát side effect** với request không đủ quyền.

## 24. Case study: JWT còn hợp lệ sau khi quyền đã bị thu hồi

### 24.1. Bối cảnh

Một nhân viên hỗ trợ được cấp JWT access token hiệu lực 30 phút với scope `orders:read`. Sau 5 phút, quản trị viên thu hồi quyền truy cập đơn nhạy cảm và vô hiệu hóa tài khoản trong hệ thống danh tính.

Orders API kiểm tra JWT bằng public key trong cache, kiểm tra `exp`, `iss` và `aud`; tất cả đều đúng. API **không tra cứu trạng thái quyền mới nhất** nên tiếp tục chấp nhận token trong khoảng thời gian còn lại.

### 24.2. Sai lầm thiết kế

Hệ thống đồng nhất “JWT có chữ ký hợp lệ” với “người dùng còn quyền theo quyết định mới nhất”. Nếu yêu cầu nghiệp vụ là **thu hồi có hiệu lực nhanh**, hệ thống đã không có cơ chế thỏa mãn yêu cầu đó. Token tự chứa làm RS không cần gọi AS, nhưng **không tự mang các thay đổi phát sinh sau khi cấp**.

### 24.3. Các hướng khắc phục

1. Định nghĩa **revocation SLA** theo mức nhạy cảm từng operation.
2. Rút ngắn TTL của access token khi phù hợp, không dựa duy nhất vào TTL nếu yêu cầu thu hồi ngay.
3. Dùng lookup trạng thái user/permission theo vùng bảo mật, denylist hoặc security epoch.
4. Cân nhắc opaque token + introspection với TTL rất ngắn cho quyền cần cập nhật liên tục.
5. Nếu dùng cache introspection, công bố và đo revocation propagation lag.
6. Kiểm tra quyền ở mức resource và tenant, không chỉ `orders:read`.
7. Đảm bảo key rotation, token binding, audit và thử nghiệm logout/disable thật trên các RS.
8. Phân biệt access token đang được chấp nhận với refresh token bị thu hồi: ngừng cấp token mới **không tự vô hiệu** access token đã cấp.

### 24.4. Bài học

JWT không “kém bảo mật” vì có claims hay vì xác minh cục bộ. Sự cố xảy ra khi **kiến trúc xác minh không đáp ứng yêu cầu thu hồi và phân quyền**. Reference token cũng sẽ có lỗi tương tự nếu RS cache kết quả introspection quá lâu hoặc fail-open khi AS lỗi.

## 25. Bài tập vận dụng

**Bài 1 — Phân loại.** Token A là signed JWT có `iss`, `aud`, `exp`, `scope` và Orders API verify cục bộ. Token B là chuỗi opaque, Orders API introspect mỗi 15 giây. Token nào là self-contained, token nào là reference? JWT có bắt buộc là bearer không?

**Bài 2 — Chữ ký và bí mật.** Một JWT được ký RS256 và payload có số tài khoản khách hàng. Người giữ token có đọc được claims không? Nếu cần bảo mật payload nên xem xét những phương án nào?

**Bài 3 — Token confusion.** Client lấy ID token từ OIDC rồi gửi `Authorization: Bearer <id-token>` đến Orders API. Tại sao không được chấp nhận chỉ vì chữ ký và `sub` hợp lệ?

**Bài 4 — Audience.** Một JWT access token có `aud:"api://payments"`, được ký bởi cùng AS của Orders API. Orders API có chấp nhận để đọc đơn không? Vì sao?

**Bài 5 — Introspection.** AS trả `HTTP 200` với `{"active":false}`. RS phải giải thích kết quả đó như thế nào? Còn nếu introspection HTTP `503` thì sao?

**Bài 6 — Revocation.** JWT sống 1 giờ. Sau 10 phút người dùng bị khóa. API chỉ verify chữ ký/`exp`. Rủi ro và ba hướng cải thiện?

**Bài 7 — Introspection cache.** Token còn 12 giây, cache configured 60 giây. RS nên giữ cache tối đa bao lâu? Còn độ trễ thu hồi?

**Bài 8 — JWT decoding.** Một developer dùng `atob()`/Base64 decoder đọc `role=admin` rồi bỏ qua verify vì “token trông đúng”. Vì sao nguy hiểm?

**Bài 9 — Key rotation.** AS bắt đầu ký bằng `kid=new` nhưng RS chỉ có JWKS cũ. Hệ thống sẽ xảy ra điều gì? Quy trình phát key nên ra sao?

**Bài 10 — Quyền tài nguyên.** Access token có `scope=orders:read`, nhưng đơn ORD-9 thuộc tenant khác. RS nên trả gì và vì sao?

**Bài 11 — Opaque và bảo mật.** Token opaque không chứa email hay role có ngăn được kẻ trộm token gửi request với Bearer không? Cần cơ chế gì thêm?

**Bài 12 — Sender constraint.** DPoP-bound token khác bearer token ở điểm nào? DPoP có tự ngăn mọi rủi ro XSS hoặc tự khiến POST thanh toán idempotent không?

**Bài 13 — Format migration.** AS chuyển từ JWT sang opaque token mà không báo trước. Client đang decode JWT để lấy user ID, RS chỉ có JWT verifier. Những hợp đồng nào bị phá?

**Bài 14 — Hệ thống phân tán.** Một API yêu cầu latency thấp nhưng thu hồi quyền admin dưới 5 giây. Nên chọn chỉ JWT 60 phút không lookup, hay một cơ chế kết hợp? Nêu đánh đổi.

<details>
<summary>Gợi ý đáp án</summary>

1. A là self-contained token dùng format JWT/JWS; B là reference/opaque token. JWT không tự xác định bearer hay sender-constrained; đó là cách sử dụng.
2. Có thể decode và đọc signed JWT vì chữ ký không mã hóa claims. Tránh đưa dữ liệu nhạy cảm vào access token; cân nhắc reference token hoặc JWE với key management phù hợp.
3. ID token phục vụ OIDC client và sự kiện xác thực; Orders API cần access token đúng issuer, audience, loại, scope và quyền. Nhận ID token dễ gây token-type confusion.
4. Không. `aud` phải dành cho Orders API; chữ ký đúng của AS không cấp quyền truy cập mọi resource server.
5. Introspection HTTP `200` nghĩa request hỏi trạng thái thành công, `active:false` nghĩa token không hoạt động. HTTP `503` là lỗi AS, không phải một `active:true` hay chắc chắn `active:false`; RS cần fail-closed hoặc dùng cache còn hợp lệ theo policy.
6. Token cũ có thể được chấp nhận đến `exp`. Cần TTL ngắn hơn, denylist/security epoch/permission lookup, hoặc introspection/online checks cho quyền nhạy cảm; đo revocation SLA.
7. Không cache vượt `exp`; trong ví dụ tối đa 12 giây và có thể ngắn hơn vì policy thu hồi. Dù không vượt exp, cache vẫn tạo revocation lag trong TTL.
8. Decode không verify nguồn hoặc tính toàn vẹn; attacker có thể tự sửa claims trước khi ký/giả token. Phải dùng JOSE verifier đáng tin cậy và kiểm tra thuật toán, `iss`, `aud`, `exp`, loại token, quyền.
9. RS có thể từ chối token mới do không tìm thấy key, tạo `401` hoặc lỗi validation theo policy. AS nên công bố public key trước, phối hợp cache refresh/rotation window, sau đó dùng key mới.
10. Không cho đọc. Theo chính sách có thể `403` hoặc `404` để giảm lộ tồn tại; scope chung không thay thế object-level authorization/tenant isolation.
11. Không. Opaque bearer vẫn là credential, ai giữ có thể dùng trong phạm vi. Cần bảo vệ lưu trữ/truyền, expiry/revocation, least privilege và cân nhắc sender constraint.
12. DPoP cần proof từ khóa gắn với token theo profile, giảm misuse khi chỉ token bị lộ. Không bảo vệ hoàn toàn trước mã độc chạy trong client, và idempotency payment là một vấn đề riêng.
13. Client vi phạm nguyên tắc access token opaque với consumer; RS chưa có cách introspection. Cần AS–RS rollout, khả năng xử lý format mới, thông báo tương thích và ngừng client parse token.
14. Chỉ JWT 60 phút + verify cục bộ không đáp ứng thu hồi dưới 5 giây. Cần short-lived token kết hợp lookup/denylist/online permissions hoặc reference introspection TTL rất ngắn, đồng thời đo availability/latency.

</details>

## 26. Checklist khi thiết kế access token cho API

1. **Vai trò:** phân biệt client, AS/IdP, resource server; ai phát hành và ai chịu trách nhiệm xác minh?
2. **Mục đích:** access token, ID token, refresh token và session cookie có được phân biệt rõ không?
3. **Trục lựa chọn:** self-contained/reference, JWT/opaque, bearer/sender-constrained, signed/encrypted có bị đánh đồng không?
4. **Claims:** `iss`, `aud`, `exp`, `nbf`, `iat`, `sub`, `scope`, `jti` và loại token được kiểm tra theo profile phù hợp?
5. **Thuật toán/khóa:** JOSE allowlist, JWKS trust, `kid`, rotation, compromise response và multi-issuer isolation đã thiết kế?
6. **Introspection:** RS auth, TLS, `active`, scope/audience, response confidentiality, timeout/cache/fail-closed đã rõ?
7. **Revocation:** logout/disable/permission changes được RS biết trong khoảng thời gian cam kết? Có đo revocation lag?
8. **Quyền tài nguyên:** token scope có được kết hợp với object/field-level authorization, tenant isolation và state rules?
9. **Token theft:** bearer exposure, XSS/CSRF, secure storage, sender constraint, logs và secret management đã được xem xét?
10. **Hiệu năng:** token size, p95/p99 verify/introspection, JWKS cache, AS capacity và outage behavior có được đo?
11. **HTTP contract:** `401`/`403`/`404`, `WWW-Authenticate`, error body và client retry/error handling có đúng?
12. **Tương thích:** AS đổi format/alg/issuer/audience/key/TTL có rollout đồng bộ RS và không làm client phụ thuộc nội dung token?
13. **Tests:** kiểm tra token sai chữ ký, sai issuer/audience/type, hết hạn, key rotation, revocation, AS outage và truy cập cross-tenant?
14. **Giới hạn claims:** không nhét bí mật/dữ liệu nhạy cảm không cần thiết vào signed JWT chỉ vì payload được base64url-encode.

## 27. Tài liệu tham khảo và điểm ghi nhớ

- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): định dạng claims và các registered claims `iss`, `sub`, `aud`, `exp`, `nbf`, `iat`, `jti`.
- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515): cơ chế chữ ký/MAC và JWS compact serialization.
- [RFC 7516 — JSON Web Encryption (JWE)](https://www.rfc-editor.org/rfc/rfc7516): mã hóa và bảo vệ nội dung.
- [RFC 7517 — JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517): JWK và JWKS dùng để công bố khóa công khai.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): chống algorithm/key confusion, claim validation và cross-JWT confusion.
- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): vai trò OAuth, access/refresh tokens và grants.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): `Authorization: Bearer`, `WWW-Authenticate` và mô hình bearer.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): endpoint introspection, `active` và metadata của token.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): profile JWT access token cho OAuth, các claims và type.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): khuyến nghị bảo mật OAuth cập nhật.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): sender-constrained token theo mTLS.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): ràng buộc quyền sử dụng token với khóa client.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): ID token và mô hình xác thực OIDC.
- [OpenAPI Specification 3.1](https://spec.openapis.org/oas/v3.1.0.html): khai báo Bearer/OAuth security schemes trong hợp đồng API.

**Điểm ghi nhớ:** **Token tự chứa** nhấn mạnh khả năng xác minh bằng thông tin mang sẵn trong token; **token tham chiếu** nhấn mạnh khả năng tra cứu trạng thái ở nguồn có thẩm quyền; **JWT** là định dạng claims, có thể được ký hoặc mã hóa. Không được suy “JWT = an toàn”, “JWT = bearer”, “opaque = luôn phải gọi mạng” hay “xác minh chữ ký = đủ quyền”. Một thiết kế API đáng tin cậy phải phối hợp **đúng loại token, issuer/audience, signature hoặc introspection, vòng đời/thu hồi, phân quyền tài nguyên, bảo vệ secrets và vận hành** theo yêu cầu tích hợp thực tế.
