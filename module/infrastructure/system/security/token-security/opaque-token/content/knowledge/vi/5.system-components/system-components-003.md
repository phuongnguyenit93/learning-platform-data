# Authorization service trong hệ thống opaque access token

> **Chương:** Thành phần hệ thống  
> **Bài học:** Authorization service  
> **Bối cảnh:** OAuth 2.0 dùng opaque access token; Resource Server xác minh hiệu lực qua introspection và tự kiểm tra quyền trên tài nguyên.  
> **Mục tiêu:** Hiểu Authorization Service chịu trách nhiệm những gì, cách tổ chức luồng cấp phát – lưu trạng thái – xác minh – thu hồi, và cách vận hành dịch vụ này an toàn khi tải cao hoặc gặp lỗi.

## 1. Authorization service là thành phần nào?

Trong OAuth 2.0, **Authorization Server (AS)** là thành phần cấp access token cho client sau khi xử lý một cơ chế cấp quyền (*grant*) hợp lệ. Trong kiến trúc phần mềm, đội phát triển có thể gọi thành phần hiện thực hóa các nhiệm vụ này là **Authorization Service**. Tên “service” diễn đạt ranh giới triển khai; khái niệm chuẩn OAuth 2.0 tương ứng là Authorization Server.

Khi access token là loại **opaque reference token**, client chỉ nhận một chuỗi bí mật khó đoán, chẳng hạn:

```text
access_token = "Obv_G0Bmz...8jPq"    # Chỉ minh họa, không phải token hợp lệ
```

Chuỗi này không cần chứa các claim đọc được như `sub`, `scope`, `aud`, `exp`. Thông tin cấp quyền và hiệu lực được AS quản lý dưới dạng trạng thái; Resource Server (RS) thường hỏi AS thông qua **Token Introspection** theo [RFC 7662](https://www.rfc-editor.org/rfc/rfc7662.html). Token có thể bị thu hồi trong khi chuỗi do client nắm giữ không hề thay đổi.

**Trách nhiệm chính của Authorization Service:**

1. Xác định client/grant có quyền nhận access token hay không, cùng phạm vi quyền và tài nguyên đích được phép.
2. Phát hành token đủ khó đoán, quản lý thời hạn, loại token và các ràng buộc bảo mật.
3. Lưu/tra cứu trạng thái token hoặc sử dụng hạ tầng trạng thái được quản lý an toàn.
4. Cung cấp thông tin hiệu lực có kiểm soát cho RS qua introspection.
5. Xử lý thu hồi, hết hạn và các thay đổi chính sách liên quan đến trạng thái token/grant.
6. Bảo vệ endpoint, dữ liệu, tính sẵn sàng và khả năng quan sát của toàn bộ đường xác thực.

**Không nên nhầm Authorization Service với Resource Server hoặc dịch vụ phân quyền nghiệp vụ.** AS có thể quyết định token được cấp scope `orders:read`; Orders API vẫn phải xác minh người gọi có quyền đọc **đơn hàng cụ thể** theo owner, tenant và các quy tắc hiện tại. Một hệ thống cũng có thể sở hữu Authorization Policy Service/PDP riêng để tính quyền chi tiết; đó là lựa chọn kiến trúc và không tự động thay thế AS trong giao thức OAuth.

## 2. Vị trí của Authorization Service trong kiến trúc

Mô hình minh họa sử dụng bốn nhóm thành phần: client, Authorization Service, kho trạng thái token và các Resource Server.

```mermaid
flowchart TB
    C[OAuth Client]
    AS[Authorization Service]
    TS[(Token State Store)]
    P[Client/Grant/Policy Data]
    O[Orders API - Resource Server]
    M[Payments API - Resource Server]
    C -->|Xin access token| AS
    AS <--> |Kiểm client, grant, scope| P
    AS <--> |Ghi và tra cứu trạng thái| TS
    AS -->|Opaque bearer access token| C
    C -->|Gửi Bearer token| O
    C -->|Gửi Bearer token riêng theo audience| M
    O -->|Authenticated introspection| AS
    M -->|Authenticated introspection| AS
```

| Thành phần | Dữ liệu tin cậy mà thành phần quản lý | Quyết định nó chịu trách nhiệm |
| --- | --- | --- |
| **Authorization Service (AS)** | Đăng ký client, grant, chính sách cấp token, thông tin token và trạng thái thu hồi | Có cấp token không? Token đang hoạt động? Metadata nào RS được phép nhận? |
| **Token State Store** | Ánh xạ handle token đến trạng thái/metadata; chỉ AS hoặc thành phần nội bộ được ủy quyền truy cập | Cung cấp trạng thái cho AS, không tự phát quyết định HTTP API. |
| **Client** | Access token đã được cấp, có thể cả refresh token theo grant | Gửi token đúng đích, giữ bí mật, xin token mới khi hợp lệ. |
| **Resource Server** | Chính sách cho endpoint, audience và quyền trên tài nguyên, dữ liệu nghiệp vụ | Token có dùng được **ở API này** và cho **thao tác này** không? |

Sơ đồ thể hiện luồng logical; triển khai AS có thể là một tiến trình, nhiều replica hoặc các dịch vụ nội bộ tách biệt cho cấp token, introspection và revocation. Trong mọi trường hợp phải có **cùng một nguồn sự thật về trạng thái token** hoặc mô hình đồng bộ với độ trễ đã được xác định.

### Ranh giới tin cậy quan trọng

- **Client không được tự khai báo token active hay tự sửa scope/audience.** AS quyết định quyền cấp, RS kiểm quyền sử dụng.
- **RS không truy cập trực tiếp kho token theo mặc định.** Introspection cung cấp một giao diện có xác thực, phân quyền, che giấu dữ liệu và khả năng thay đổi backend mà không buộc RS phụ thuộc schema lưu trữ.
- **Endpoint introspection không nên mở tùy ý cho Internet.** AS cần xác thực RS, giới hạn quyền truy vấn và chỉ tiết lộ metadata phù hợp.
- **Một HTTP response từ AS không phải giấy phép cho mọi request.** RS vẫn kiểm audience, scope, thời gian và quyền tài nguyên; `active: true` chỉ là một dữ kiện cần thiết.

## 3. Các endpoint và giao diện của Authorization Service

Tùy grant và cấu hình OAuth, AS cung cấp một hoặc nhiều endpoint. Dưới đây là các endpoint liên quan trực tiếp đến opaque access token; các URL là **ví dụ minh họa**, không phải tên bắt buộc của RFC.

| Endpoint minh họa | Bên gọi | Vai trò | Yêu cầu an toàn |
| --- | --- | --- | --- |
| `POST /oauth/token` | Client OAuth | Đổi grant hợp lệ lấy access token và có thể refresh token | HTTPS, xác thực client khi áp dụng, kiểm tra grant/scope/resource, giới hạn lạm dụng |
| `GET /oauth/authorize` | Trình duyệt qua luồng cấp quyền tương tác | Xác thực người dùng, xin/chốt consent và tạo authorization code khi sử dụng luồng này | Chính sách redirect URI, PKCE, state và các biện pháp bảo vệ phù hợp |
| `POST /oauth/introspect` | Resource Server hoặc bên được phép | Tra trạng thái/metadata của token đã phát hành | Xác thực và phân quyền bên hỏi, HTTPS, phản hồi tối thiểu, không lộ token |
| `POST /oauth/revoke` | Client có quyền thực hiện thu hồi | Yêu cầu thu hồi token, theo [RFC 7009](https://www.rfc-editor.org/rfc/rfc7009.html) | Xác thực client khi áp dụng, bảo vệ bí mật và bảo đảm yêu cầu idempotent về kết quả |
| Kênh quản trị/điều phối nội bộ | Dịch vụ hoặc quản trị viên được phép | Khóa tài khoản, vô hiệu hóa grant, phát sự kiện thu hồi | Phân quyền mạnh, audit, kiểm soát thay đổi và chống lạm dụng |

Việc AS hỗ trợ endpoint nào phụ thuộc hồ sơ giao thức, grant và yêu cầu sản phẩm. Ví dụ một dịch vụ chỉ cấp token qua `client_credentials` có thể không cần luồng tương tác ở `/authorize`. Đồng thời, **JWKS endpoint không phải yêu cầu để xác minh một opaque reference token**: JWKS có ích khi hệ thống cũng ký JWT hoặc cần công bố khóa vì mục đích khác.

Tại token endpoint, phản hồi OAuth minh họa có thể là:

```json
{
  "access_token": "opaque-random-reference",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "orders:read"
}
```

`expires_in` là thời gian sống còn lại, tính bằng giây, tại lúc phản hồi. Chuỗi `access_token` trong ví dụ chỉ biểu diễn handle, không có cấu trúc mà client được phép dựa vào để tự giải mã. AS vẫn cần lưu thời điểm hết hạn tuyệt đối để xác minh về sau.

## 4. Trách nhiệm của AS trong khâu cấp token

Phát hành opaque token không đơn thuần là sinh một chuỗi ngẫu nhiên. Authorization Service cần xác định **quyền tối đa mà client thực sự được cấp**, theo grant, chính sách và resource được yêu cầu.

Một luồng cấp phát thường bao gồm:

1. **Tiếp nhận yêu cầu.** Client trình grant hoặc refresh token ở token endpoint; AS kiểm định dạng, thông tin client và loại grant được phép.
2. **Xác thực và kiểm grant.** Với authorization code, xác minh tính hợp lệ, ràng buộc client/redirect và PKCE; với client credentials, xác thực và đánh giá quyền của client. Các grant khác có quy tắc riêng.
3. **Quyết định scope và audience.** AS cấp đúng phạm vi được policy cho phép; không tự mở rộng quyền chỉ vì client yêu cầu. Khi hỗ trợ [RFC 8707](https://www.rfc-editor.org/rfc/rfc8707.html), AS có thể dùng `resource` để xác định API mục tiêu.
4. **Chọn thời hạn và ràng buộc.** Access token có TTL phù hợp với rủi ro; nếu dùng mTLS/DPoP, gắn thông tin ràng buộc với token để RS kiểm khi sử dụng.
5. **Sinh handle bí mật.** Dùng CSPRNG tạo token đủ entropy, tránh giá trị tuần tự hoặc đoán được.
6. **Ghi trạng thái trước khi phản hồi.** AS lưu bản ghi truy vấn được, kèm scope/audience/expiry/grant/client; tránh trả thành công khi lưu token thất bại.
7. **Trả token qua kênh bảo vệ.** Không đưa access token vào URL, log, sự kiện analytics hoặc lỗi trả về.

### Tạo reference token khó đoán

Một ví dụ thực hành là sinh **32 byte ngẫu nhiên mật mã (256 bit)** rồi mã hóa URL-safe để dùng làm bearer token. Đây là lựa chọn thiết kế minh họa có biên an toàn lớn, không phải độ dài bắt buộc của chuẩn OAuth.

```text
Không an toàn:
  token = "user-42-1735000000"
  token = "0000123489"
  token = SHA256("client-id" + timestamp)

Phù hợp về nguyên lý:
  random_bytes = CSPRNG(32)
  token = base64url(random_bytes)
```

Ngay cả khi bên ngoài không hiểu nội dung opaque token, **ai đánh cắp bearer token vẫn có thể trình token** nếu không có ràng buộc người trình. Do đó entropy cao phải đi cùng HTTPS, hạn quyền, hạn thời gian, bảo vệ kho token và chính sách thu hồi.

### Có nên mở rộng scope của token cũ khi quyền user tăng?

Không nên coi việc cấp scope cho token là một biến quyền có thể tăng tùy ý. Nếu người dùng được bổ sung role, AS nên yêu cầu một quyết định cấp token mới hoặc luồng phê duyệt thích hợp trước khi cấp quyền cao hơn. Khi quyền bị **giảm**, AS có thể thu hồi token hoặc phản ánh scope/hiệu lực bị hạn chế trong introspection theo hợp đồng đã thiết kế. RS vẫn phải kiểm quyền trên đối tượng nghiệp vụ, kể cả khi AS trả scope hợp lệ.

## 5. Kho trạng thái của opaque token

Đặc trưng quan trọng của reference token là **token gắn với một định danh có thể tra cứu tại AS**. Dữ liệu đó có thể đặt trong cơ sở dữ liệu quan hệ, key-value store hoặc một hệ lưu trữ phân tán. OAuth không buộc AS chọn một loại database hay một schema cố định.

Schema logic tham khảo:

| Trường | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| `lookup_key` | HMAC của token | Khóa tra cứu mà không cần lưu bearer token thô |
| `client_id` | `storefront-web` | Client đã được cấp token |
| `grant_id` | `grant-761` | Liên kết đến grant hoặc phiên cấp quyền khi có |
| `subject_id` | `customer-42` hoặc `null` | Người dùng/chủ thể nếu grant có; client credentials có thể không có user cuối |
| `audiences` | `["https://api.example.com/orders"]` | Những RS được chấp nhận token |
| `scopes` | `["orders:read"]` | Quyền được cấp |
| `issued_at` | UTC/Unix timestamp | Thời điểm phát hành |
| `not_before` | UTC/Unix timestamp hoặc `null` | Thời điểm bắt đầu hiệu lực khi áp dụng |
| `expires_at` | UTC/Unix timestamp | Hạn sử dụng |
| `revoked_at` | `null` hoặc timestamp | Trạng thái thu hồi |
| `sender_binding` | Dữ liệu chứng chỉ/khóa nếu có | Thông tin để kiểm sender-constrained token |
| `policy_version` | Tùy chọn | Hỗ trợ chính sách thu hồi/đồng bộ quyền có phiên bản |

Có thể lưu `lookup_key = HMAC-SHA256(k, access_token)` thay vì bản thân bearer token để giảm hậu quả khi dữ liệu lưu trữ bị lộ. Khóa `k` phải được bảo vệ riêng, ví dụ bằng secret manager/HSM phù hợp, có quyền truy cập giới hạn và kế hoạch luân chuyển. Với token thật sự ngẫu nhiên và entropy cao, một hàm băm mật mã phù hợp cũng có thể là chỉ mục tra cứu; HMAC tăng cường ranh giới bảo vệ khi khóa bí mật không nằm chung kho dữ liệu.

**Chú ý:** Hash/HMAC của token trong database không tự bảo vệ được các metadata nhạy cảm như `sub`, client, scope, hay grant. Cần tiếp tục kiểm soát quyền đọc kho trạng thái, mã hóa phù hợp, sao lưu và nhật ký truy cập.

### Chuyển trạng thái token

```mermaid
stateDiagram-v2
    [*] --> Issued: AS cấp và ghi thành công
    Issued --> Active: Đạt not_before nếu áp dụng
    Issued --> Expired: Đến expires_at
    Active --> Revoked: Yêu cầu thu hồi hợp lệ
    Active --> Expired: Đến expires_at
    Revoked --> [*]: Hết thời gian lưu giữ
    Expired --> [*]: Hết thời gian lưu giữ
```

Sơ đồ biểu diễn **trạng thái logic**, không buộc phải cập nhật cột `status` khi đồng hồ vượt `expires_at`. AS có thể tính hết hạn từ timestamp tại thời điểm introspection. Token đã revoked/expired không được được khôi phục thành active chỉ vì AS làm sạch cache hoặc nhận yêu cầu cấp lại: nếu cần truy cập, phải cấp một token **mới** sau khi thỏa các điều kiện grant.

Để tránh lỗi race condition, việc ghi trạng thái phát hành/thu hồi phải có tính nguyên tử theo phạm vi giao dịch phù hợp. Khi AS triển khai nhiều vùng, cần chọn mức nhất quán có thể đáp ứng giới hạn thu hồi của sản phẩm; replication chậm có thể khiến một replica introspection thấy trạng thái cũ.

## 6. Endpoint introspection: AS xác minh trạng thái cho Resource Server

Khi RS nhận opaque token, nó không thể chỉ dựa vào độ dài hay tiền tố để xác nhận token. Nó gửi yêu cầu đến **introspection endpoint** của AS đã cấu hình, theo [RFC 7662](https://www.rfc-editor.org/rfc/rfc7662.html).

Ví dụ yêu cầu (minh họa, không có bí mật thật):

```http
POST /oauth/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <rs-client-credentials>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=<opaque-access-token>&token_type_hint=access_token
```

Các chi tiết quan trọng:

- `token` là tham số bắt buộc. `token_type_hint` là **gợi ý tùy chọn** giúp AS tối ưu tra cứu, không được tin là bằng chứng loại token.
- AS **phải xác thực bên gọi introspection** và áp dụng chính sách phân quyền; không cho client công khai tùy ý dò token.
- RS gọi endpoint qua TLS và xác minh chứng chỉ máy chủ; endpoint lấy từ cấu hình tin cậy, không lấy từ dữ liệu do token/client nhập.
- AS chỉ trả metadata mà RS được phép biết. RS khác nhau có thể nhận metadata giới hạn khác nhau theo chính sách của AS.

Ví dụ phản hồi khi token hợp lệ và RS được phép xem:

```json
{
  "active": true,
  "token_type": "Bearer",
  "client_id": "storefront-web",
  "sub": "customer-42",
  "scope": "orders:read",
  "aud": ["https://api.example.com/orders"],
  "iss": "https://auth.example.com",
  "iat": 1893492000,
  "exp": 1893492900
}
```

`active` là trường **bắt buộc** theo RFC 7662; các trường còn lại là tùy chọn theo triển khai. `scope` khi có là một chuỗi các scope ngăn cách bằng dấu cách; `exp`/`iat` biểu diễn giây Unix time. Để RS kiểm chính xác issuer, audience, expiry, các bên phải thống nhất **hợp đồng introspection** về những trường bắt buộc trong hệ thống cụ thể.

Khi không hoạt động, không tìm thấy, hết hạn, bị thu hồi hoặc RS không được phép biết về token, AS có thể trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
```

**HTTP 200 không có nghĩa token còn hiệu lực.** AS không nên cung cấp metadata hoặc chi tiết lý do trong trường hợp `active: false` để tránh tiết lộ thông tin về token. Trong khi đó, nếu RS dùng sai thông tin xác thực để gọi introspection, AS có thể trả `401 Unauthorized` cho **yêu cầu introspection**; đây là lỗi giữa các dịch vụ, không chứng minh access token của client đã sai.

### Chính sách tính `active`

Một Authorization Service có thể xác định `active` từ các điều kiện sau:

```text
active = token tồn tại
     AND token chưa bị thu hồi
     AND grant/client/subject không bị chặn theo chính sách AS
     AND thời điểm hiện tại >= not_before (nếu có)
     AND thời điểm hiện tại < expires_at
     AND yêu cầu introspection đáp ứng chính sách hiển thị của AS
```

Đây là **mô hình policy minh họa**, không phải công thức bắt buộc của RFC 7662. Các hệ thống khác nhau có thể áp dụng ràng buộc grant, subject, thiết bị hoặc phiên khác nhau. `active: true` chỉ khẳng định AS xem token đang hoạt động theo ngữ cảnh được kiểm tra; **RS vẫn phải xác minh audience, scope và quyền của request**.

Nếu AS được cấu hình chỉ cấp token audience `https://api.example.com/orders`, Payments API không được chấp nhận token ấy. AS nên giới hạn việc công bố dữ liệu token cho RS không liên quan; Payments API dù nhận metadata vẫn phải tự từ chối do sai audience.

## 7. Minh họa triển khai issuance và introspection

Pseudocode dưới đây nhấn mạnh ranh giới trách nhiệm. Các hàm `secureRandomBytes`, `hmacSha256`, `tokenStore`, `authenticateOAuthClient` và `authenticateResourceServer` là thành phần giả định; phần xác thực OAuth grant, TLS, kiểm soát input, response HTTP, audit và giới hạn tải cần được triển khai riêng theo chuẩn và thư viện phù hợp.

### 7.1. Cấp opaque access token

```javascript
async function issueOpaqueAccessToken(request, context) {
  const client = await authenticateOAuthClient(request);
  const grant = await validateGrant(request, client);

  // Không cấp scope ngoài những quyền client/grant được phép có.
  const scopes = await approvedScopes(client, grant, request.scope);
  const audience = await approvedAudience(client, grant, request.resource);

  if (scopes.length === 0) {
    throw new OAuthError("invalid_scope");
  }
  if (!audience) {
    throw new OAuthError("invalid_target"); // Ví dụ khi dùng RFC 8707.
  }

  const now = Math.floor(Date.now() / 1000);
  const ttl = 900; // 15 phút: giá trị ví dụ, tùy chính sách.
  const rawToken = base64url(secureRandomBytes(32));
  const lookupKey = hmacSha256(context.tokenLookupSecret, rawToken);

  await tokenStore.insert({
    lookupKey,
    clientId: client.id,
    grantId: grant.id,
    subjectId: grant.subjectId ?? null,
    scopes,
    audiences: [audience],
    issuedAt: now,
    expiresAt: now + ttl,
    revokedAt: null,
  });

  // Chỉ trả token sau khi bản ghi trạng thái đã được lưu thành công.
  return {
    access_token: rawToken,
    token_type: "Bearer",
    expires_in: ttl,
    scope: scopes.join(" "),
  };
}
```

Đoạn mã trên cố ý không suy ra tên user hoặc quyền từ handle token. `approvedAudience` phải kiểm resource được phép đối với client/grant và chính sách AS; không phải cứ nhận URL client đưa lên là cấp token cho URL đó. Với sender-constrained token, bản ghi và phản hồi phải tuân thủ cơ chế ràng buộc đã chọn.

### 7.2. Introspect token

```javascript
async function introspectOpaqueToken(request, context) {
  // Sai xác thực RS là lỗi endpoint (401/403 tùy chính sách),
  // không phải kết quả active:false do token client không hợp lệ.
  const rs = await authenticateResourceServer(request);

  const rawToken = request.form.token;
  if (typeof rawToken !== "string" || rawToken.length === 0) {
    throw new ProtocolError("invalid_request");
  }

  const lookupKey = hmacSha256(context.tokenLookupSecret, rawToken);
  const record = await tokenStore.findByLookupKey(lookupKey);

  // Không phân biệt token không tồn tại, hết hạn hay bị thu hồi.
  if (!record) return { active: false };

  const now = Math.floor(Date.now() / 1000);
  const valid =
    record.revokedAt === null &&
    now < record.expiresAt &&
    (record.notBefore == null || now >= record.notBefore) &&
    await isGrantStillAllowed(record.grantId);

  if (!valid) return { active: false };

  // AS có thể ẩn hoàn toàn trạng thái token khỏi một RS không liên quan.
  if (!canIntrospectForAudience(rs, record.audiences)) {
    return { active: false };
  }

  return {
    active: true,
    token_type: "Bearer",
    client_id: record.clientId,
    sub: record.subjectId ?? undefined,
    scope: record.scopes.join(" "),
    aud: record.audiences,
    iss: context.issuer,
    iat: record.issuedAt,
    exp: record.expiresAt,
  };
}
```

Với hệ thống production, `isGrantStillAllowed` có thể phải kiểm trạng thái client, chủ thể, phiên/grant hoặc policy version; truy vấn thất bại **không được mặc nhiên coi là `true`**. Việc gọi lại cơ sở dữ liệu trong mỗi introspection là một lựa chọn, có thể tối ưu với cache và cơ chế invalidation nhưng phải duy trì mục tiêu độ mới của trạng thái.

Pseudocode chỉ xử lý truy vấn thành công; lỗi kho trạng thái hay timeout phải trở thành **lỗi hạ tầng của introspection** phù hợp, không được ghi `active: true`. Việc trả `active: false` khi lỗi backend cũng có thể khiến RS hiểu sai là token bị thu hồi; nên phân biệt lỗi vận hành với quyết định trạng thái đã xác minh được.

## 8. Thu hồi token: trách nhiệm thay đổi trạng thái

Authorization Service là điểm tự nhiên để thu hồi một reference token hoặc grant. Theo [RFC 7009](https://www.rfc-editor.org/rfc/rfc7009.html), client được phép có thể yêu cầu thu hồi token tại revocation endpoint:

```http
POST /oauth/revoke HTTP/1.1
Host: auth.example.com
Authorization: Basic <oauth-client-credentials>
Content-Type: application/x-www-form-urlencoded

token=<opaque-token>&token_type_hint=access_token
```

AS kiểm tra caller có quyền đối với token/grant và áp dụng chính sách thu hồi. Một yêu cầu hợp lệ được xử lý với kết quả thành công ngay cả khi token đã không tồn tại hoặc vốn đã bất hoạt, nhằm giảm khả năng dò token. Đừng dùng revocation endpoint như API cho mọi client tra cứu xem token có tồn tại hay không.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client/Admin hợp lệ
    participant AS as Authorization Service
    participant S as Token Store
    participant E as Cache invalidation
    participant RS as Resource Server

    C->>AS: Thu hồi token/grant
    AS->>S: Đánh dấu revoked hoặc cập nhật grant
    S-->>AS: Đã ghi trạng thái
    AS->>E: Phát sự kiện vô hiệu cache (nếu hỗ trợ)
    AS-->>C: Kết quả thu hồi thành công
    RS->>AS: Introspection tiếp theo
    AS->>S: Kiểm trạng thái hiện tại
    S-->>AS: Revoked
    AS-->>RS: active=false
```

Cần xác định rõ **phạm vi thu hồi**:

- Thu hồi **một access token**: ít nhất access token tương ứng ngừng hoạt động theo chính sách AS.
- Thu hồi **refresh token** hoặc **authorization grant**: những access token liên quan có bị thu hồi đồng thời hay không phụ thuộc loại token và chính sách AS; cần thiết kế và kiểm thử rõ.
- Khóa **client hoặc tài khoản**: AS có thể vô hiệu hóa token/grant liên quan thông qua danh sách hoặc kiểm tra trạng thái cấp cao, với độ trễ lan truyền đã được xác định.
- Thu hồi **do nghi ngờ lộ token**: ngoài thay đổi trạng thái còn có thể cần giám sát bất thường, hạn chế phiên và đánh giá các token liên quan.

**Thu hồi tại AS không mặc nhiên có hiệu lực tức thì tại mọi RS.** Một RS đang cache `active: true` vẫn có thể chấp nhận token đến khi TTL hết hạn, trừ khi cache được vô hiệu hóa đáng tin cậy. Nếu AS dùng nhiều replica và có độ trễ đồng bộ, một replica cũng có thể phản hồi trạng thái cũ.

### Cạnh tranh giữa introspection và thu hồi

Ví dụ RS introspect lúc `10:00:00` và nhận `active: true`, còn yêu cầu thu hồi được ghi lúc `10:00:01`. Request đang xử lý có thể được cho phép dựa trên thông tin trước thu hồi. Đó là vấn đề về **ngữ nghĩa thời điểm kiểm tra** và tính nhất quán, không giải quyết chỉ bằng cách đổi cột `revoked_at`.

Đối với hệ thống có giới hạn thu hồi rất ngắn, cần xác định: tính từ **khi nào** lệnh thu hồi được xem là có hiệu lực, mức độ chấp nhận request đang chạy, TTL tối đa, độ trễ sao chép và điều kiện fail closed khi không thể xác minh trạng thái.

## 9. Cache và khả năng chịu lỗi của Authorization Service

Đường xác thực reference token có thể chịu tải lớn. Nếu một RS nhận 10.000 request/giây và introspect mỗi request, AS có thể nhận lưu lượng tương đương từ riêng RS đó. Nhiều RS cộng lại tạo áp lực lên AS và token store.

Một mô hình ước tính đơn giản, **chỉ dùng để lập kế hoạch sơ bộ**:

```text
introspection_qps ≈ api_request_qps × (1 - introspection_cache_hit_ratio)

Ví dụ:
  api_request_qps = 10.000
  cache_hit_ratio = 90%
  introspection_qps ≈ 1.000
```

Công thức giả định một bước introspection cho mỗi request API trước khi xét cache; thực tế còn phụ thuộc số RS, số token khác nhau, cùng key cache, hành vi batch, request vô danh và cache tại gateway. Để dự báo năng lực, cần đo traffic distribution thật.

### 9.1. Các lớp cache thường gặp

| Lớp cache | Lợi ích | Cần đề phòng |
| --- | --- | --- |
| **RS cache phản hồi introspection** | Giảm round trip và tải AS | Thu hồi chậm đến khi cache hết hạn hoặc bị vô hiệu hóa |
| **AS cache metadata token** | Giảm đọc trực tiếp token store | AS có thể phản hồi trạng thái cũ nếu cache nội bộ không được invalidation |
| **Replica kho trạng thái** | Tăng khả năng mở rộng và dự phòng | Trạng thái thu hồi có thể chưa đồng bộ tới mọi replica |
| **Cache quyền/grant ở AS** | Giảm tính lại policy/phân quyền grant | Client/subject đã bị vô hiệu nhưng bản sao quyền còn cũ |

Khi xác định thời gian trạng thái thu hồi đến RS, phải xem xét **toàn bộ các lớp có thể chứa thông tin cũ**, không chỉ TTL ở RS. Nếu nhiều lớp cache/replica nằm nối tiếp, độ trễ quan sát có thể tăng lên; giới hạn thực tế phụ thuộc cách các lớp phối hợp và cơ chế invalidation.

Đối với response `active: true`, RS nên giới hạn TTL bởi `exp` (nếu hợp đồng yêu cầu) và giới hạn độ trễ thu hồi của sản phẩm:

```text
ttl = max(0, min(configured_ttl, exp - now - safety_margin))
```

Kết quả metadata còn cache không thay thế việc RS kiểm expiry, audience, scope và quyền nghiệp vụ trên mỗi request. Không dùng cache quá `exp`; không kéo dài TTL vô hạn chỉ vì AS tạm lỗi.

### 9.2. Khi Authorization Service gặp sự cố

| Sự cố | Hành vi được khuyến nghị | Giải thích |
| --- | --- | --- |
| AS không kết nối được token store | Trả lỗi upstream/tạm thời thích hợp, không tự sinh trạng thái `active: true` | Không đủ bằng chứng xác minh token |
| RS gọi introspection bằng credential sai | AS trả lỗi xác thực cho RS; RS xử lý như lỗi hạ tầng/cấu hình | Không kết luận token người dùng sai chỉ từ `401` này |
| Token store/AS timeout | Hạn thời gian chờ, retry có kiểm soát, circuit breaker | Tránh tạo retry storm |
| Một replica AS có trạng thái thu hồi cũ | Áp dụng chính sách consistency hoặc cơ chế invalidation đã thiết kế | Cần đo khoảng trễ thu hồi theo mục tiêu hệ thống |
| RS có cache **còn hợp lệ** | Có thể sử dụng theo chính sách rủi ro và TTL | Không tái sử dụng cache đã hết hạn |
| RS không có dữ liệu đáng tin cậy | Từ chối cấp quyền; thường trả lỗi tạm thời như `503` | Tránh fail open khi xác minh không thực hiện được |

AS cần có mục tiêu vận hành riêng cho `/token`, `/introspect`, `/revoke`: chúng có cấu hình tải, đường dữ liệu và mức độ quan trọng khác nhau. Theo dõi latency p50/p95/p99, tỷ lệ lỗi, throughput, lỗi xác thực RS, tỷ lệ truy vấn token không hoạt động, lag đồng bộ và thời gian từ revocation đến lần từ chối đầu tiên tại RS.

## 10. Bảo mật giao diện và dữ liệu của Authorization Service

Các biện pháp sau hỗ trợ phòng thủ nhiều lớp:

### 10.1. Bảo vệ access token

- Sinh handle bằng CSPRNG với entropy phù hợp; không dùng id tăng dần hoặc thông tin nhận diện người dùng.
- Dùng TLS ở mọi kênh truyền, xác minh chứng chỉ, hạn chế nơi token được xuất hiện.
- Không log giá trị `access_token`, `refresh_token` hoặc `Authorization` header vào application log, tracing, analytics hoặc error report.
- Bảo vệ token store, dữ liệu sao lưu và quyền truy cập; cân nhắc lookup hash/HMAC để tránh lưu bearer token thô.
- Thiết kế TTL, scope và audience tối thiểu; cân nhắc token ràng buộc sender như mTLS hoặc DPoP khi bối cảnh cần chống phát lại.

### 10.2. Bảo vệ introspection

- Yêu cầu xác thực RS; giới hạn quyền cho từng RS, không cho client không đủ quyền dò token.
- Thực hiện input validation và giới hạn kích thước token; có rate limit và quan sát các hành vi dò token.
- Không tiết lộ lý do chi tiết cho `active: false`; chỉ chia sẻ metadata tối thiểu cần thiết cho RS.
- Dùng cấu hình endpoint tin cậy thay vì lấy URL từ token/client để phòng SSRF và chuyển hướng đến nguồn không đáng tin.
- Có cơ chế phân biệt lỗi endpoint với trạng thái token bất hoạt; không đánh đồng `401` của introspection với `401` API.

### 10.3. Bảo vệ quản trị và audit

- Kiểm soát quyền thay đổi chính sách cấp token, cấp scope/audience, thu hồi token hoặc khóa client.
- Ghi audit cho sự kiện cấp/thu hồi thất bại hoặc thành công bằng **định danh không tiết lộ bearer token**, ví dụ internal token id hoặc HMAC được bảo vệ.
- Phân tách credential introspection, credential cấp token và credential quản trị; áp dụng quyền tối thiểu.
- Có chính sách luân chuyển secret dùng trong token lookup, xác thực RS và mã hóa dữ liệu, đồng thời tránh phá vỡ khả năng tra cứu token đang hiệu lực.

**Điểm cần lưu ý về JWT:** Nếu AS đồng thời cấp JWT access token cho một số RS, việc xác minh chữ ký cục bộ tại RS có thể không sử dụng đường introspection. Khi đó AS phải quản lý khóa ký, luân chuyển JWKS và một chiến lược thu hồi phù hợp nếu yêu cầu thu hồi trước hạn. Với opaque reference token, khả năng tra cứu trạng thái và quyền dùng introspection mới là trọng tâm.

## 11. Trường hợp thiết kế: Orders API và Payments API

Giả sử hệ thống có các thành phần:

```text
Authorization Service     https://auth.example.com
Orders Resource Server    https://api.example.com/orders
Payments Resource Server  https://api.example.com/payments
OAuth Client              storefront-web
```

Client xin token để đọc đơn hàng và AS cấp:

```json
{
  "access_token": "<opaque-handle>",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders:read"
}
```

AS lưu metadata logic:

```json
{
  "client_id": "storefront-web",
  "sub": "customer-42",
  "aud": ["https://api.example.com/orders"],
  "scopes": ["orders:read"],
  "expires_at": "<time-of-issue-plus-600s>",
  "revoked_at": null
}
```

Hệ thống xử lý các tình huống:

| Tình huống | AS làm gì? | RS phải làm gì? |
| --- | --- | --- |
| Client gọi `GET /orders/123` | Introspection trả `active: true` và metadata nếu còn hợp lệ | Kiểm audience, scope và owner của đơn `123` |
| Client dùng cùng token tại Payments API | Có thể không tiết lộ trạng thái cho Payments, tùy chính sách AS | **Từ chối** vì audience không khớp, dù token còn active |
| Chủ tài khoản bị khóa | Cập nhật trạng thái grant/token hoặc cơ chế policy liên quan | Nhận trạng thái mới từ AS hoặc invalidation; không tin cache quá giới hạn |
| Token hết hạn | `active: false` khi tra cứu trạng thái | Từ chối; không dùng cache quá `exp` |
| RS gọi introspection bằng client secret cũ | Trả lỗi xác thực cho chính RS | Fail closed và báo lỗi vận hành; không coi mọi token của người dùng đều sai |
| AS không liên hệ được token store | Không thể đưa ra quyết định trạng thái đáng tin | Chỉ dùng cache còn hợp lệ nếu chính sách cho phép, nếu không thì từ chối |
| Client dùng token `orders:read` để tạo đơn | AS có thể vẫn xem token active | Từ chối vì thiếu `orders:write` |

Nếu Payments API yêu cầu trạng thái thu hồi được áp dụng trong vòng 5 giây, nhóm thiết kế không chỉ chọn “opaque token” mà phải xác định tổng thời gian cập nhật của **token store, replica, cache AS, cache RS và các cơ chế phát sự kiện**. Cache 30 giây không có invalidation không đáp ứng mục tiêu đó.

## 12. Checklist khi triển khai Authorization Service

### Hợp đồng OAuth và cấp token

- [ ] Xác định grant được hỗ trợ, loại client được phép, cơ chế xác thực client và yêu cầu bảo mật tương ứng.
- [ ] AS cấp token theo scope/audience đã phê duyệt; không chấp nhận `resource` hoặc scope tùy ý.
- [ ] Access token là giá trị khó đoán, TTL rõ ràng, chỉ trả sau khi lưu trạng thái thành công.
- [ ] Phân biệt access token, refresh token và ID token; bảo vệ từng loại theo vai trò.

### Introspection và ranh giới RS

- [ ] Introspection chỉ cho RS/bên gọi đã được xác thực và phân quyền.
- [ ] Trả `active: false` cho token bất hoạt; không tiết lộ metadata nhạy cảm trong trường hợp này.
- [ ] Thỏa thuận chính xác các trường metadata mà RS bắt buộc kiểm, nhất là `aud`, `scope`, `exp`, `iss` khi cần.
- [ ] RS tự xác minh audience, scope và quyền nghiệp vụ; không xem `active: true` là cho phép toàn quyền.
- [ ] Phân biệt lỗi xác thực RS với phản hồi token bất hoạt.

### Vận hành, thu hồi và bảo mật

- [ ] Xác định thời điểm thu hồi có hiệu lực, phạm vi thu hồi grant/token và giới hạn độ trễ tại RS.
- [ ] Cache TTL được giới hạn; cache/replica và sự kiện invalidation có thiết kế nhất quán.
- [ ] Có dự phòng cho AS và token store, timeout, retry có giới hạn, circuit breaker và fail closed.
- [ ] Không lưu/log bearer token thô tại những nơi không cần; bảo vệ hash/HMAC lookup, metadata, secret và backup.
- [ ] Kiểm thử lỗi mạng, AS `401`/`5xx`, token đã hết hạn, sai audience, thiếu scope và thu hồi giữa nhiều request.
- [ ] Có metric cho hiệu suất, lỗi, cache và **thời gian RS thực tế ngừng chấp nhận token bị thu hồi**.

## 13. Câu hỏi tự kiểm tra

**1. Authorization Service trả `active: true` cho token dành cho Orders API. Payments API có được chấp nhận token không?**

Không. Payments API phải kiểm tra audience của token. `active: true` không thay thế quyền truy cập tại đúng tài nguyên đích.

**2. AS dùng cơ sở dữ liệu để lưu `expires_at` nhưng không có cột `status: expired`. Thiết kế đó có sai không?**

Không. Hết hạn có thể được tính tại thời điểm introspection dựa trên timestamp; không bắt buộc có một job cập nhật trạng thái cho mọi token hết hạn.

**3. Client gửi token bất kỳ đến introspection, AS trả HTTP `200` cùng `{"active": false}`. Điều này có chứng minh token tồn tại trước đó không?**

Không. AS nên trả cùng kiểu kết quả bất hoạt cho các trường hợp không tồn tại, hết hạn, thu hồi hoặc không được phép xem trạng thái, tránh cho phép dò token.

**4. Khi RS dùng sai credential introspection và AS trả `401`, có thể thông báo cho client “token của bạn đã bị thu hồi” không?**

Không. Đây là lỗi xác thực giữa RS và AS; RS nên từ chối cấp quyền và xử lý như lỗi vận hành, không khẳng định trạng thái token của client.

**5. AS ghi revoked ngay tức khắc nhưng RS cache metadata 20 giây. Lệnh thu hồi có chắc được áp dụng ở RS trong 2 giây không?**

Không. Nếu không có cơ chế invalidation và sự nhất quán phù hợp, RS có thể tiếp tục dựa vào cache còn hiệu lực.

**6. Vì sao AS không nên cho RS query trực tiếp database token như một mặc định?**

Một API introspection giúp AS giữ quyền kiểm soát bên hỏi, che giấu schema/metadata không cần thiết, bảo vệ dữ liệu và thay đổi cách lưu trữ mà không phải sửa tất cả RS. Việc truy cập trực tiếp chỉ phù hợp khi có mô hình tin cậy và vận hành được thiết kế đặc biệt.

**7. Hệ thống chỉ có JWT tự xác minh thì có cần Authorization Service không?**

Vẫn cần một AS hoặc thành phần tương đương để cấp JWT, quyết định scope/audience, quản lý client/grant và khóa ký. RS có thể không gọi introspection trên mỗi request, nhưng chức năng cấp quyền và quản lý vòng đời token vẫn tồn tại.

## 14. Tài liệu chuẩn để đối chiếu

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749.html): vai trò AS, RS, client, token endpoint, grant và scope.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html): cách trình bearer token và rủi ro khi đánh cắp/để lộ token.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html): giao thức introspection, trường `active`, yêu cầu xác thực và bảo vệ thông tin.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009.html): endpoint thu hồi và ngữ nghĩa thu hồi token/grant.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707.html): ràng buộc token với Resource Server đích.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700.html): khuyến nghị bảo mật OAuth 2.0 và các luồng cấp quyền.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705.html) và [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449.html): các cơ chế token ràng buộc người trình.

> **Kết luận:** Authorization Service là nơi đưa ra quyết định **cấp, duy trì và thu hồi hiệu lực** của opaque access token, đồng thời cung cấp giao diện introspection tin cậy cho Resource Server. Để hệ thống an toàn, phải phối hợp **chính sách scope/audience, kho trạng thái, xác thực bên gọi, cache, đồng bộ thu hồi và xử lý sự cố**. Kết quả introspection là dữ kiện đầu vào; Resource Server vẫn chịu trách nhiệm quyết định quyền truy cập tài nguyên cụ thể.
