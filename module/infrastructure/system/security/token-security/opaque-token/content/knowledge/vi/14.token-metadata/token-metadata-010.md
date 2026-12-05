# Token type trong OAuth 2.0 và opaque access token

Trong chương **Token metadata** của module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**, bài học này đi sâu vào **Token type**: một thuộc tính giúp client và Resource Server (RS) hiểu **access token phải được trình bày và xử lý theo cơ chế nào**. Bài tập trung vào `token_type` trong **OAuth 2.0 token response** và **introspection response**, sự khác nhau giữa **Bearer** và token ràng buộc người gửi, đồng thời đặt token type vào toàn bộ mô hình **opaque access token – Authorization Server (AS) – Resource Server – introspection**.

Chủ đề có vẻ đơn giản vì phần lớn ví dụ chỉ có `"token_type": "Bearer"`. Tuy nhiên, nhầm token type với **định dạng opaque/JWT**, với **access token/refresh token**, hoặc với `token_type_hint` có thể làm hệ thống dùng sai credential, bỏ qua proof hoặc chấp nhận token không dành cho API.

**Mục tiêu học tập:**

1. Giải thích `token_type` được định nghĩa trong RFC 6749 và RFC 7662.
2. Phân biệt **token type**, **token purpose/kind** và **token format**.
3. Hiểu chính xác ý nghĩa bảo mật của loại token **Bearer**.
4. Biết khi nào RS phải xử lý khác đối với token **DPoP** hoặc **mTLS-bound**.
5. Kiểm tra token type cùng với **active, issuer, audience, scope, thời hạn, thu hồi** và quyền trên tài nguyên.
6. Xử lý `token_type` bị thiếu, sai kiểu hoặc không được hỗ trợ mà không mở quyền ngoài ý muốn.

## 1. Token type là gì?

Trong giao thức OAuth 2.0, **token type** xác định loại cơ chế mà client sử dụng để **trình bày access token** khi truy cập tài nguyên được bảo vệ. Khi AS phát hành một access token, nó trả `token_type` để client biết cách sử dụng credential đó.

Ví dụ điển hình:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "tZRVqWN07zVpeArB8qQ52xSeY6a1yHfGA8WqT",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "reports:read"
}
```

Ở đây:

- `access_token` là giá trị credential do AS cấp; ví dụ này dùng một opaque reference token.
- `token_type: "Bearer"` thông báo client cách dùng access token theo **Bearer Token Usage** (RFC 6750).
- `expires_in: 900` cho biết thời gian sống được thông báo là 900 giây; không phải một phần của token type.
- `scope: "reports:read"` cho biết phạm vi quyền đã cấp; không tự nói token được dùng ở API nào.

**Token type không chứng minh token còn hiệu lực hoặc đủ quyền.** Nó chỉ xác định một phần cách credential cần được xử lý; việc token active, audience, scope và quyền truy cập vẫn phải được kiểm tra độc lập.

### Một ví dụ sử dụng

Khi nhận `token_type="Bearer"`, client thường gọi API bằng:

```http
GET /v1/reports/inventory HTTP/1.1
Host: reports.example.test
Authorization: Bearer tZRVqWN07zVpeArB8qQ52xSeY6a1yHfGA8WqT
```

Resource Server phải xác minh giá trị token từ Authorization Server đáng tin cậy bằng introspection khi token là opaque, sau đó kiểm tra quyền. Header Bearer đúng cú pháp **không đủ** để API được phép trả dữ liệu.

## 2. Ba trục khái niệm thường bị gọi chung là “loại token”

Khi thảo luận token, từ “loại” có thể đề cập đến ba câu hỏi khác nhau:

| Trục | Câu hỏi | Ví dụ | Chỗ thường thấy |
| --- | --- | --- | --- |
| **Token type / usage mechanism** | Credential được trình bày và chứng minh quyền sở hữu theo cách nào? | `Bearer`, `DPoP` | `token_type` trong token response; có thể trong introspection |
| **Token purpose / kind** | Credential dùng cho mục đích gì? | Access token, refresh token, ID token | Tên trường `access_token`, `refresh_token`; `token_type_hint` ở introspection |
| **Token format / representation** | Credential được mã hóa hoặc đóng gói dưới dạng nào? | Opaque reference string, JWT | Cấu hình AS–RS, token profile |

Một số ví dụ:

- **Bearer opaque access token**: chuỗi tham chiếu không có claims để RS tự đọc; ai nắm credential có thể thử sử dụng nó nếu không có ràng buộc bổ sung.
- **Bearer JWT access token**: token có claims được ký, nhưng vẫn có thể được sử dụng theo cơ chế Bearer; RS phải kiểm chứng chữ ký và claims đúng profile.
- **DPoP-bound access token**: token ràng buộc với khóa công khai; client phải kèm proof thể hiện quyền sở hữu khóa theo RFC 9449. Giá trị access token có thể opaque hoặc JWT tùy profile.
- **Refresh token**: credential dùng tại token endpoint để xin access token mới, **không phải** bearer access token tự động được phép gọi API.
- **ID token** của OpenID Connect: chứng nhận về sự kiện xác thực và subject cho client theo OIDC, **không thay thế** access token để gọi API chỉ vì nó có định dạng JWT.

**Opaque ≠ Bearer.** “Opaque” mô tả điều RS không được suy ra từ chuỗi token; “Bearer” mô tả cơ chế sử dụng credential. Một token opaque có thể được thiết kế với sender constraint, và một JWT có thể là bearer token.

## 3. `token_type` trong token endpoint response: trường bắt buộc

**RFC 6749, mục 5.1** quy định response thành công khi cấp access token có:

- `access_token` — **REQUIRED**.
- `token_type` — **REQUIRED**.
- `expires_in` — **RECOMMENDED**.
- `refresh_token` — **OPTIONAL**, tùy grant và chính sách.
- `scope` — phải được thông báo theo điều kiện của RFC, đặc biệt nếu khác scope đã yêu cầu.

Vì thế, nếu AS trả HTTP 200 nhưng không có `token_type` trong OAuth access token response chuẩn, đó là **response không đáp ứng yêu cầu của RFC 6749**. Client không nên tự tùy tiện chọn một cơ chế token khác để “chạy cho được”.

### Client cần làm gì với `token_type`?

Một client an toàn nên:

1. Parse token response qua JSON parser tiêu chuẩn.
2. Xác minh có `access_token` và `token_type` dưới dạng phù hợp.
3. Chỉ xử lý những token type mà client thực sự hỗ trợ.
4. Dùng đúng cơ chế trình bày token và proof tương ứng.
5. Bảo vệ access token như credential bí mật; tuân thủ TTL/scope được cấp.
6. Không đưa token vào query string, log, analytics hoặc exception.

Ví dụ **pseudocode**:

```text
result = parse_oauth_token_response(body)

if result.access_token missing or not a string:
    fail("invalid token response")

if result.token_type missing or not a string:
    fail("invalid token response")

if supported_type(result.token_type) == "Bearer":
    use_bearer_header(result.access_token)
else if supported_type(result.token_type) == "DPoP":
    use_dpop_authorization_and_proof(result.access_token)
else:
    fail("unsupported token type")
```

**Không tự đổi `DPoP` thành `Bearer` vì client chưa triển khai DPoP.** Điều đó làm sai cơ chế bảo vệ token được AS lựa chọn.

### Phân biệt chữ hoa/thường

RFC 6749 quy định giá trị **token type** không phân biệt chữ hoa/thường. Vì vậy, trong ngữ cảnh so sánh token type theo giao thức, `Bearer` và `bearer` có cùng ý nghĩa. Tên **HTTP authentication scheme** cũng được so sánh không phân biệt hoa/thường.

Nhưng **giá trị access token phân biệt chữ hoa/thường**: chuỗi `AbC123` và `abc123` là hai credential khác nhau. Không bao giờ lowercase hoặc chuẩn hóa token khi đọc hay gửi.

## 4. `token_type` trong introspection response: trường tùy chọn

**RFC 7662, mục 2.2** định nghĩa `token_type` là **OPTIONAL**, là token type được mô tả theo RFC 6749. Điều này khác với token endpoint response ở phần trước.

Resource Server nhận opaque access token rồi gửi introspection request:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <credential-cua-resource-server>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opaque-access-token-value&token_type_hint=access_token
```

AS trả phản hồi minh họa:

```json
{
  "active": true,
  "token_type": "Bearer",
  "client_id": "inventory-worker-prod",
  "scope": "reports:read",
  "aud": ["reports-api"],
  "iss": "https://auth.example.test",
  "iat": 1893456000,
  "exp": 1893456900
}
```

Ở đây:

- `active` là trường **bắt buộc** trong introspection response theo RFC 7662.
- `token_type` là **tùy chọn**; `Bearer` cho biết kiểu sử dụng credential mà AS đã cấp.
- `scope`, `aud`, `client_id`, `iss` và các metadata khác cũng tùy hợp đồng AS–RS và quyền của RS.
- `exp`, `iat` là Unix timestamps tính bằng giây; các giá trị minh họa cách nhau 900 giây.

### Hai nguồn thông tin, hai vai trò

| Nơi chứa | `token_type` bắt buộc? | Bên đọc | Mục tiêu |
| --- | --- | --- | --- |
| **Token endpoint response thành công** (RFC 6749) | Có | OAuth client | Biết cách trình bày access token |
| **Introspection response** (RFC 7662) | Không | Resource Server | Có thêm metadata để quyết định cơ chế kiểm tra và chấp nhận token |

Ví dụ introspection chỉ có:

```json
{
  "active": true,
  "client_id": "inventory-worker-prod",
  "scope": "reports:read",
  "aud": ["reports-api"]
}
```

Phản hồi này **không sai RFC 7662 chỉ vì thiếu `token_type`**. Tuy nhiên, việc RS có chấp nhận token hay không phải dựa trên **hợp đồng được cấu hình trước**. RS không nên suy ra từ `active=true` rằng credential chắc chắn là Bearer nếu AS có thể phát hành nhiều token type trên cùng đường xác minh.

## 5. Bearer: token type thông dụng nhất

Theo **RFC 6750**, bearer token là token mà **bất kỳ bên nào sở hữu giá trị token đều có thể sử dụng để xin truy cập** trong giới hạn hiệu lực và phạm vi, không cần chứng minh sở hữu một khóa mật mã bổ sung gắn với token.

Đó là lý do bearer token thường được ví như **chìa khóa tạm thời**: người cầm đúng chìa khóa có thể thử mở cửa nếu cửa chấp nhận chìa khóa đó.

### 5.1. HTTP Authorization header

```http
Authorization: Bearer <access-token>
```

RFC 6750 quy định cú pháp token trong header Bearer. Một opaque token có thể có nhiều hình thức ký tự nhưng phải tương thích với phương thức truyền mà AS và RS đã thống nhất.

RS nên:

- Nhận đúng một bearer token theo giao thức HTTP và chính sách API.
- Giới hạn kích thước credential để chống abuse; không hardcode độ dài token thành một con số OAuth bắt buộc.
- Không decode token opaque để tìm claim.
- Không ghi token vào log, URL, metric hoặc tracing.
- Xác minh qua introspection với AS đáng tin cậy.
- Kiểm tra audience, scope, principal, tenant, thời hạn và quyền từng tài nguyên sau khi token active.

### 5.2. Bearer không có proof sở hữu khóa

Nếu attacker đánh cắp một bearer access token còn hiệu lực và RS chấp nhận nó, attacker có thể thử sử dụng token như client hợp pháp, trừ khi có biện pháp bảo vệ/ràng buộc bổ sung.

Do đó, phòng vệ bao gồm:

1. TLS khi truyền credential.
2. Thời hạn access token phù hợp, thường ngắn hơn những credential có vòng đời dài.
3. Scope và audience tối thiểu.
4. Không đưa token vào query parameter, logs hoặc các bên thứ ba.
5. Khả năng thu hồi và introspection.
6. Xem xét sender-constrained token ở những hệ thống có yêu cầu mạnh hơn.

**`token_type="Bearer"` không nói token đang active.** Đây là metadata về cơ chế sử dụng, không phải kết luận xác minh.

### 5.3. Phản hồi lỗi theo bearer scheme

Ví dụ RS nhận token không hợp lệ:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="reports-api", error="invalid_token"
Cache-Control: no-store
```

Nếu token được xác minh nhưng thiếu scope, RS thường trả:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="reports-api", error="insufficient_scope", scope="reports:write"
Cache-Control: no-store
```

`WWW-Authenticate: Bearer` là challenge của cơ chế Bearer, không phải cách kiểm tra JWT/opaque format. Các mã HTTP và error phù hợp được mô tả trong RFC 6750.

## 6. `token_type_hint` không phải `token_type`

Đây là một trong những điểm dễ nhầm nhất.

Ở **introspection request**, RFC 7662 cho phép tham số **`token_type_hint`**. Giá trị đăng ký ban đầu thường gặp:

- `access_token`: caller nghĩ đây là access token.
- `refresh_token`: caller nghĩ đây là refresh token.

Ví dụ:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <credential-cua-resource-server>
Content-Type: application/x-www-form-urlencoded

token=opaque-access-token-value&token_type_hint=access_token
```

`token_type_hint` chỉ là **gợi ý giúp AS tra cứu hiệu quả hơn**; AS không được xem nó là bằng chứng mà bỏ qua kiểm tra thực tế. AS có thể bỏ qua hint theo đặc tả và có thể tra cứu nơi khác nếu cần.

Trong **introspection response**, trường `token_type` có thể là `Bearer` để mô tả **cơ chế sử dụng** của token.

| Trường | Ở đâu? | Ví dụ | Ý nghĩa |
| --- | --- | --- | --- |
| `token_type` | Token endpoint response | `Bearer` | Client phải dùng access token theo cơ chế nào |
| `token_type` | Introspection response | `Bearer` | RS biết thêm loại cơ chế token từ AS |
| `token_type_hint` | Introspection request | `access_token` | Gợi ý token được gửi là loại credential nào |
| `token_type_hint` | Revocation request (RFC 7009) | `refresh_token` | Gợi ý AS tìm credential cần thu hồi |

**`token_type_hint=access_token` không bao giờ thay thế việc kiểm tra `active` hoặc chứng minh token là bearer token hợp lệ cho API.**

### Ví dụ sai

```text
RS gửi token_type_hint=access_token
AS trả active=true
RS suy ra token_type=Bearer, audience=reports-api, scope=reports:read
RS cho phép API
```

Kết luận trên **sai**: hint do caller gửi không chứng minh token type, audience, scope hay quyền của token. RS chỉ được quyết định dựa trên kết quả xác minh đáng tin cậy và chính sách đã cấu hình.

## 7. Token type khác access token, refresh token và ID token

### 7.1. Access token

Là credential được client sử dụng để truy cập protected resource. Loại sử dụng (`Bearer`, `DPoP` theo profile) quyết định cách trình bày access token tại RS.

Opaque access token thường được biểu diễn bằng chuỗi ngẫu nhiên; nó có thể được tra cứu phía AS thay vì tự mang claims. **Access token là mục đích của credential; opaque là định dạng.**

### 7.2. Refresh token

Là credential để client xin access token mới tại **token endpoint** khi AS cho phép. Nó thường không được gửi tới Resource Server như access token.

Ví dụ token response có refresh token:

```json
{
  "access_token": "opaque-access-token-value",
  "token_type": "Bearer",
  "expires_in": 900,
  "refresh_token": "another-secret-value"
}
```

`token_type="Bearer"` ở đây mô tả **access token**, không biến `refresh_token` thành bearer access token dành cho Reports API.

Với **Client Credentials Grant**, refresh token **thông thường không nên được phát hành** theo RFC 6749. Với Authorization Code Grant, AS có thể cấp theo chính sách và bảo vệ credential riêng.

### 7.3. ID token

Trong **OpenID Connect**, ID token thường là JWT, dùng để truyền claims về xác thực người dùng cho OAuth/OIDC client. ID token không tự được phép thay thế access token chỉ vì có `sub` hoặc vì có thể decode.

**Nếu RS nhận một ID token như bearer access token** và chỉ kiểm tra “chữ ký hợp lệ”, có thể xảy ra **token confusion**. RS phải xác minh đúng token profile, audience, issuer và mục đích của credential; với opaque token thì dùng hợp đồng introspection.

## 8. Sender-constrained token: khi sở hữu chuỗi chưa đủ

Bearer thuần túy cho phép bên có được token thử sử dụng credential. Một số hệ thống tăng bảo vệ bằng **sender-constrained access token**, đòi hỏi client chứng minh thêm quyền sở hữu khóa hoặc chứng chỉ đã ràng buộc khi AS phát hành token.

Hai cơ chế tiêu biểu:

| Cơ chế | Tài liệu | Bằng chứng bổ sung |
| --- | --- | --- |
| **mTLS certificate-bound access token** | RFC 8705 | RS xác minh chứng chỉ client và đối chiếu thumbprint/binding do AS xác nhận |
| **DPoP-bound access token** | RFC 9449 | RS xác minh DPoP proof có chữ ký cùng khóa đã ràng buộc với token |

**Quan trọng:** sender constraint là **thuộc tính bảo mật của token và phiên sử dụng**, không nhất thiết được diễn đạt đầy đủ chỉ bằng một chuỗi `token_type`. RS phải hiểu profile xác minh, metadata ràng buộc và proof.

### 8.1. DPoP và `token_type="DPoP"`

Theo **RFC 9449**, token response cho DPoP-bound access token dùng token type `DPoP`. Client phải trình bày token cùng bằng chứng DPoP phù hợp.

Ví dụ **minh họa** token response:

```json
{
  "access_token": "opaque-bound-access-token-value",
  "token_type": "DPoP",
  "expires_in": 900,
  "scope": "reports:read"
}
```

Yêu cầu tới API có thể có dạng:

```http
GET /v1/reports/inventory HTTP/1.1
Host: reports.example.test
Authorization: DPoP opaque-bound-access-token-value
DPoP: <signed-DPoP-proof-JWT>
```

RS phải kiểm tra proof theo RFC 9449: chữ ký, khóa, `htm` (HTTP method), `htu` (HTTP URI), `iat`, `jti` chống replay, `ath` liên kết proof với access token, nonce nếu cơ chế yêu cầu và ràng buộc của token với khóa. Đây không phải đầy đủ thuật toán triển khai mà là các thành phần kiểm tra chủ chốt.

Nếu API chỉ hỗ trợ Bearer mà nhận `token_type="DPoP"`, nó không được **âm thầm bỏ proof** rồi chấp nhận token như Bearer.

### 8.2. mTLS-bound access token

RFC 8705 định nghĩa access token ràng buộc với chứng chỉ mTLS. Khi xác minh, RS phải kiểm tra **certificate binding** theo hợp đồng. Introspection response có thể mang `cnf` với thumbprint chứng chỉ như `x5t#S256` khi áp dụng.

Ví dụ metadata minh họa:

```json
{
  "active": true,
  "token_type": "Bearer",
  "scope": "reports:read",
  "aud": ["reports-api"],
  "cnf": {
    "x5t#S256": "base64url-certificate-thumbprint"
  }
}
```

`cnf` trong ví dụ biểu diễn ràng buộc xác nhận; giá trị thumbprint không phải dữ liệu thật. **Không được xem `token_type="Bearer"` là đủ để bỏ qua `cnf`.** Nếu token được phát hành theo profile mTLS-bound, RS phải đối chiếu chứng chỉ client đã được xác thực với metadata binding.

Điều này minh họa vì sao **token type string không phải toàn bộ security contract**. Định dạng opaque hay JWT cũng không quyết định có cần sender constraint.

### 8.3. Introspection phải đủ thông tin để RS kiểm tra

Nếu RS phải bảo vệ token ràng buộc DPoP/mTLS mà AS chỉ trả `active:true`, không cung cấp cách xác minh binding phù hợp, **RS thiếu bằng chứng để cấp quyền**. Cần điều chỉnh hợp đồng giữa AS, client, gateway và RS thay vì tự tắt kiểm tra proof.

Không tự suy `cnf` từ request của client: thông tin ràng buộc token phải đến từ AS đáng tin cậy hoặc dữ liệu token đã được xác minh.

## 9. Luồng sử dụng token type với opaque token

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant AS as Authorization Server
    participant RS as Resource Server
    participant DB as Token State

    C->>AS: POST /oauth2/token theo grant hợp lệ
    AS->>AS: Xác thực client/grant, scope, resource
    AS->>DB: Lưu opaque token + type + binding + metadata
    DB-->>AS: Xác nhận ghi trạng thái
    AS-->>C: access_token, token_type, expires_in
    C->>RS: API request + token theo đúng token_type
    RS->>AS: POST /introspect + credential riêng của RS
    AS->>DB: Kiểm tra expiry, revoke, grant và metadata
    DB-->>AS: Trạng thái token
    AS-->>RS: active + token_type (nếu có) + aud/scope/cnf...
    RS->>RS: Kiểm tra loại được hỗ trợ và proof khi áp dụng
    RS->>RS: Kiểm tra audience, scope và resource policy
    alt Token và quyền đều hợp lệ
        RS-->>C: 200 OK hoặc kết quả nghiệp vụ
    else Không đủ điều kiện
        RS-->>C: 401/403 hoặc lỗi phù hợp
    end
```

**Ba ranh giới quan trọng:**

- Client tin `token_type` **từ token endpoint response của AS** để biết cách gửi token.
- RS tin `token_type` **nếu được cung cấp từ introspection của AS đáng tin cậy** hoặc dựa trên hợp đồng được cấu hình trước.
- RS **không tin token type do client tự gắn nhãn** để kết luận credential hợp lệ. Client có thể gửi bất kỳ chữ nào trong HTTP header; AS và RS phải xác minh thực tế.

Trong hệ thống opaque token, cần có trạng thái phía AS hoặc cơ chế tương đương để xác minh. Metadata `token_type` cũng có thể nằm trong token store, gắn với grant/profile hoặc được AS suy từ trạng thái đáng tin cậy.

## 10. Resource Server kiểm tra token type như thế nào?

Khi API được thiết kế chỉ chấp nhận **Bearer opaque access token**, RS cần quy định:

1. HTTP Authorization scheme được hỗ trợ là `Bearer`.
2. Token được introspect tại AS được cấu hình và xác thực.
3. Token phải `active=true`.
4. Nếu introspection trả `token_type`, giá trị phải phù hợp với cơ chế API cho phép.
5. Nếu introspection **không trả** `token_type`, cần hợp đồng AS–RS rõ ràng cho phép thiếu trường, chẳng hạn endpoint này **chỉ xác nhận Bearer access token dành cho RS**.
6. Kiểm tra issuer/audience, scope, thời hạn, trạng thái thu hồi và quyền tài nguyên.
7. Nếu token profile yêu cầu sender constraint, xác minh binding/proof chứ không chỉ dựa vào token type.

### 10.1. Bốn trường hợp phản hồi

| Introspection result | Chính sách Bearer-only RS | Kết quả |
| --- | --- | --- |
| `active:true`, `token_type:"Bearer"` | Cơ chế đúng | Tiếp tục kiểm tra aud/scope/policy |
| `active:true`, `token_type:"DPoP"` | Không hỗ trợ cơ chế này | Từ chối, không hạ cấp thành Bearer |
| `active:true`, thiếu `token_type` | Có hợp đồng Bearer-only, endpoint xác minh đúng mục đích | Có thể tiếp tục theo hợp đồng |
| `active:true`, thiếu `token_type` | Không có hợp đồng bảo đảm cơ chế | Không đủ bằng chứng, từ chối |
| `active:true`, `token_type` là object/number | Metadata sai kiểu | Không dựa vào response để cấp quyền |
| `active:false` | Token không hoạt động | Từ chối bất kể `token_type` |
| Introspection timeout/5xx | Không có kết quả xác minh mới | Cache hợp lệ theo policy hoặc fail closed |

Trường hợp `active:true` không có `token_type` không vi phạm RFC 7662, nhưng **tính tương thích giao thức và mức đủ bằng chứng bảo mật là hai câu hỏi riêng**.

### 10.2. Pseudocode kiểm tra phản hồi

```text
function verifyAccess(request, expectedTokenMechanism, contract):
    credential = parseAuthorizationHeader(request)
    if credential absent or malformed:
        return unauthorized()

    if credential.scheme not supported for this endpoint:
        return unauthorized()

    evidence = introspectOrFreshCache(credential.token)

    if evidence unavailable or protocol_error:
        return serviceUnavailable()  # Không cấp quyền

    if evidence.active != true:
        return unauthorized()

    if evidence.token_type present:
        if evidence.token_type not supported by contract:
            return unauthorized()
    else if not contract.allowsMissingTokenType:
        return verificationFailure()

    if credential.scheme does not match expected mechanism:
        return unauthorized()

    if contract.requiresSenderProof:
        verifySenderBindingAndProofOrDeny(request, evidence)

    verifyIssuerAudienceScopeExpiryOrDeny(evidence)
    verifyResourceAndTenantAuthorizationOrDeny(evidence, request)

    return handleProtectedRequest()
```

Pseudocode trên chỉ mô tả nguyên tắc. **Không** coi nó là triển khai đầy đủ của DPoP, mTLS, Bearer parsing hay RFC 7662.

### 10.3. Ví dụ TypeScript: kiểm tra metadata token type

```typescript
type Introspection = {
  active: unknown;
  token_type?: unknown;
  aud?: unknown;
  scope?: unknown;
  exp?: unknown;
};

type TokenContract = {
  expectedType: "Bearer" | "DPoP";
  allowMissingType: boolean;
  audience: string;
  requiredScope: string;
};

type Result =
  | { accepted: true }
  | {
      accepted: false;
      reason:
        | "inactive_or_invalid"
        | "unsupported_token_type"
        | "audience_mismatch"
        | "insufficient_scope"
        | "expired_or_invalid_exp";
    };

function checkIntrospectionMetadata(
  r: Introspection,
  contract: TokenContract,
  now: number
): Result {
  if (r.active !== true) {
    return { accepted: false, reason: "inactive_or_invalid" };
  }

  if (r.token_type === undefined) {
    if (!contract.allowMissingType) {
      return { accepted: false, reason: "unsupported_token_type" };
    }
  } else {
    if (typeof r.token_type !== "string") {
      return { accepted: false, reason: "unsupported_token_type" };
    }
    // Token type là giá trị không phân biệt chữ hoa/thường.
    // Không dùng phép chuẩn hóa này cho CHUỖI ACCESS TOKEN.
    if (r.token_type.toLowerCase() !== contract.expectedType.toLowerCase()) {
      return { accepted: false, reason: "unsupported_token_type" };
    }
  }

  const aud = Array.isArray(r.aud)
    ? r.aud
    : typeof r.aud === "string" ? [r.aud] : [];

  if (!aud.every(x => typeof x === "string") ||
      !aud.includes(contract.audience)) {
    return { accepted: false, reason: "audience_mismatch" };
  }

  if (typeof r.scope !== "string") {
    return { accepted: false, reason: "insufficient_scope" };
  }

  const scopes = new Set(r.scope.split(/\s+/).filter(Boolean));
  if (!scopes.has(contract.requiredScope)) {
    return { accepted: false, reason: "insufficient_scope" };
  }

  // Ví dụ hợp đồng API yêu cầu exp trong introspection.
  if (typeof r.exp !== "number" ||
      !Number.isFinite(r.exp) ||
      now >= r.exp) {
    return { accepted: false, reason: "expired_or_invalid_exp" };
  }

  return { accepted: true };
}
```

**Giới hạn của ví dụ:** hàm trên chỉ đánh giá metadata **đã được lấy qua một kênh introspection đáng tin cậy**. Nó không thực hiện TLS/RS authentication, không xác minh `iss`, không kiểm tra HTTP Authorization scheme, không kiểm tra sender proof, không đánh giá object/tenant policy, không parse kiểu dữ liệu đầy đủ của JSON từ mạng. Kết quả `accepted:true` **chỉ** biểu thị qua các điều kiện đơn giản trong hàm; caller bắt buộc kiểm tra các lớp còn lại trước khi cho phép API request.

Trong ví dụ, `exp` được yêu cầu bởi **hợp đồng ứng dụng**. RFC 7662 không bắt buộc trả `exp` trong mọi response; một AS không có `exp` vẫn có thể tuân thủ RFC, nhưng RS chỉ nên cho phép khi chính sách thời hạn/TTL cung cấp đủ căn cứ khác.

## 11. Vì sao `token_type` không thể thay thế `active`?

Một AS có thể trả cho token inactive:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
```

Theo RFC 7662, `active` là trường trung tâm; AS thường không trả metadata bổ sung cho token inactive. Không nên kỳ vọng `token_type` xuất hiện trong phản hồi `active:false`.

Các trường hợp:

| Điều kiện | Kết luận |
| --- | --- |
| `token_type="Bearer"` nhưng `active=false` | Token không hợp lệ để dùng |
| `token_type="Bearer"` và `active=true` | Token hoạt động theo AS, nhưng RS vẫn cần aud/scope/quyền |
| `active=true`, `token_type` vắng mặt | Có thể tuân RFC; quyết định theo contract |
| HTTP 200 từ AS nhưng `active=false` | Introspection thành công; token bị từ chối |
| HTTP 5xx hoặc timeout từ AS | Không thể xác minh; không được gán active |
| HTTP 401 từ introspection endpoint | RS có thể xác thực sai với AS; không phải bearer token của client đã hợp lệ |

**Không tự suy token type hoặc hiệu lực từ token string**, dù nó trông giống JWT, dài 43 ký tự Base64url hoặc có prefix nội bộ.

## 12. Token type và các điều kiện xác minh khác

Để bảo vệ API, RS phải phối hợp token type với các thuộc tính độc lập:

| Thuộc tính | Ý nghĩa | Ví dụ điều kiện RS |
| --- | --- | --- |
| **Token type** | Cách sử dụng access token | `Bearer` được hỗ trợ ở Bearer-only API |
| **Active** | AS xác nhận hiệu lực hiện tại | `active === true` |
| **Issuer** | Bên phát hành tin cậy | Response từ AS đã xác thực, `iss` theo hợp đồng |
| **Audience** | API mà token dành cho | `aud` chứa `reports-api` |
| **Scope** | Hành động được phép | `reports:read` cho endpoint đọc |
| **Expiry / nbf** | Giới hạn thời gian | Không dùng token đã hết hạn/chưa có hiệu lực |
| **Sender constraint** | Bằng chứng khóa/chứng chỉ nếu yêu cầu | mTLS/DPoP proof phù hợp |
| **Subject/client** | Ai đang gọi qua token | User hoặc service principal theo grant |
| **Object/tenant policy** | Có quyền với dữ liệu này không? | Worker chỉ đọc tenant được cấp |

**`token_type="Bearer"` không cấp scope.** Và một scope phù hợp không tự chứng minh audience hoặc quyền sở hữu bản ghi. Token metadata chỉ là một phần trong quyết định cấp quyền cuối cùng ở RS.

### Tình huống sai audience

Token đã được AS cấp cho Billing API:

```json
{
  "active": true,
  "token_type": "Bearer",
  "scope": "invoices:read",
  "aud": ["billing-api"]
}
```

Reports API phải từ chối token đó, kể cả cùng AS phát hành và token type `Bearer` khớp với middleware.

### Tình huống sai quyền dữ liệu

Token `Bearer` active, audience Reports API, scope `reports:read`, nhưng `tenant-A` bị yêu cầu truy cập dữ liệu `tenant-B`. RS vẫn phải từ chối theo resource policy.

## 13. Thu hồi và hạn dùng: token type không thay thế trạng thái

Một Bearer token hoặc DPoP-bound token vẫn có thể bị:

- Hết hạn theo `expires_at` / `exp`.
- Thu hồi theo RFC 7009 hoặc chính sách AS.
- Vô hiệu theo thay đổi grant/consent/client/subject nếu AS thiết kế như vậy.
- Từ chối tại RS vì audience, scope hoặc quyền tài nguyên không phù hợp.

Ví dụ AS phát hành Bearer opaque token 15 phút. RS introspect lúc 10:00:00 và cache `active:true` trong 20 giây. AS thu hồi token lúc 10:00:03.

**Đến khi cache hết hạn hoặc bị invalidate**, RS có thể vẫn dùng metadata cũ trong phạm vi TTL đã thiết kế. Việc `token_type` không đổi không nói gì về trạng thái thu hồi.

### Cache key và TTL

Khi cache introspection, không dùng raw bearer token làm khóa dễ xuất hiện trong log/Redis monitoring. Một phương án:

```text
cache_key =
    issuer_id + ":" +
    resource_server_id + ":" +
    accepted_token_type_profile + ":" +
    policy_version + ":" +
    hex(HMAC_SHA256(cache_secret, raw_access_token))
```

Trong đó `accepted_token_type_profile` là **cấu hình tin cậy của RS**, không phải nhãn không kiểm chứng do client gửi. Khóa HMAC phải được bảo vệ.

Với `exp`:

```text
remaining = exp - trusted_now - safety_margin
ttl = max(0, min(configured_introspection_cache_ttl, remaining))
```

Nếu AS không trả `exp`, RS cần TTL chặt theo hợp đồng. Một cache active chỉ được dùng trong **thời hạn bằng chứng xác minh** mà RS chấp nhận, không phải cache vĩnh viễn vì token type vẫn là Bearer.

### Không cache lỗi thành active

- `active:false` là phản hồi hợp lệ mang kết quả âm tính.
- Timeout/HTTP 5xx/JSON sai là **không có kết quả xác minh**.
- Nếu cache còn hiệu lực, RS có thể dùng theo policy.
- Nếu không có, RS phải **fail closed** và trả lỗi tạm thời, không suy ra `active=true`.

Đây là một quyết định availability–security độc lập với token type.

## 14. Token type khi chuyển từ Bearer sang DPoP hoặc mTLS

Một hệ thống ban đầu dùng Bearer opaque token và muốn giảm tác động lộ token có thể bổ sung DPoP hoặc token ràng buộc chứng chỉ.

**Đừng đổi duy nhất tên token type rồi coi migration hoàn tất.**

### 14.1. Chuyển sang DPoP

Cần phối hợp:

1. **AS:** hỗ trợ DPoP proof tại thời điểm xin token, ràng buộc access token với khóa, trả token type theo profile.
2. **Client:** tạo khóa/proof, dùng `Authorization: DPoP` và header `DPoP` đúng yêu cầu, chống replay theo flow.
3. **RS/Gateway:** xác minh access token qua introspection hoặc profile khác, lấy metadata binding đáng tin, kiểm tra proof và khóa, đối chiếu URL/method/token binding.
4. **Policy:** quyết định Bearer có tiếp tục được phép ở endpoint đó hay không, và giới hạn giai đoạn tương thích.
5. **Cache/observability:** không cho phép metadata cache cũ khiến token sender-constrained bị hạ cấp sang Bearer.

Một lộ trình rollout có thể dùng API endpoint/capability tách biệt, nhưng phải định nghĩa trust boundary và chống token substitution giữa các mode.

### 14.2. Chuyển sang mTLS-bound token

Không nhất thiết phải đổi `token_type` thành một tên mới. Điều bắt buộc là cơ chế phát hành, introspection metadata và RS đều hỗ trợ **certificate binding** đã cam kết.

Hệ thống cần kiểm tra đường đi TLS qua load balancer/gateway: nếu mTLS kết thúc ở gateway, service phía sau không được tin một header chứng chỉ do client tự gửi. Danh tính chứng chỉ phải được chuyển qua kênh nội bộ đáng tin hoặc service phải trực tiếp xác thực.

### 14.3. Nếu hệ thống có nhiều AS

Token type cùng tên `Bearer` không làm token được chấp nhận giữa các AS. RS phải xác minh issuer/AS được phép và không dùng kết quả cache của issuer A cho issuer B.

Nếu AS phát hành nhiều loại token, hợp đồng introspection cần trả đủ metadata để RS **không nhầm kiểu credential**, đặc biệt khi một endpoint chấp nhận cả Bearer và DPoP.

## 15. Lỗi phổ biến liên quan đến Token type

| Lỗi | Hậu quả | Cách xử lý đúng |
| --- | --- | --- |
| Coi opaque/JWT là hai giá trị `token_type` chuẩn | Thiết kế sai giao thức và middleware | Phân biệt format với usage mechanism |
| Coi `access_token`/`refresh_token` là giá trị `token_type` ở token response | Dùng sai định nghĩa RFC 6749 | Dùng token type như `Bearer` theo profile |
| Đọc `token_type_hint=access_token` rồi kết luận token là Bearer | Tin dữ liệu caller tự gợi ý | AS/RS phải xác minh thực tế |
| Token endpoint thiếu `token_type` | Client không biết cơ chế được cấp; sai RFC 6749 | Sửa AS; client xử lý lỗi |
| Introspection thiếu `token_type` và RS luôn coi sai RFC | Integration bị từ chối không cần thiết | RFC 7662 cho phép thiếu; xác định contract |
| Introspection thiếu `token_type` và RS luôn coi Bearer | Có thể hạ cấp token sender-constrained | Chỉ cho phép nếu có hợp đồng rõ và đủ bằng chứng |
| `active=true` và token type đúng thì bỏ qua audience/scope | Token bị dùng sai API hoặc vượt quyền | Kiểm tra từng lớp độc lập |
| DPoP token dùng `Authorization: Bearer` và bỏ proof | Hạ cấp bảo mật, tăng nguy cơ replay | Dùng đúng DPoP scheme và xác minh proof |
| mTLS token có `token_type=Bearer` nên bỏ kiểm tra `cnf` | Bỏ qua certificate binding | Kiểm tra ràng buộc theo RFC 8705 |
| Lowercase toàn bộ Authorization header | Thay đổi giá trị access token | Chỉ so scheme/type không phân biệt case |
| Chấp nhận bất kỳ token type string nào | Giao thức/credential confusion | Allowlist profile được hỗ trợ |
| Coi HTTP 200 của introspection là token active | Chấp nhận token inactive | Đọc đúng boolean `active` |
| Dùng cache active sau khi TTL đã hết | Thu hồi/hết hạn không còn được tôn trọng | TTL giới hạn, invalidation, fail closed |
| Log cả token response và introspection body | Lộ credential và dữ liệu cá nhân | Redact, audit theo trường tối thiểu |
| Thay client secret và cho rằng mọi token cũ tự mất hiệu lực | Bỏ sót token còn hạn | Xác định chính sách thu hồi token/grant riêng |

## 16. Ma trận kiểm thử Token type

Khi tích hợp giữa AS, client và RS, nên kiểm tra các trường hợp:

| Trường hợp | Kết quả mong đợi |
| --- | --- |
| AS trả token response có `token_type=Bearer` | Client trình bày token qua Bearer scheme theo RFC 6750 |
| AS trả token response không có `token_type` | Client coi response không hợp lệ theo RFC 6749 |
| AS trả loại chưa được client hỗ trợ | Client từ chối hoặc áp dụng flow đã triển khai, không tự hạ cấp |
| Introspection `active=true`, `token_type=Bearer` | Bearer-only RS tiếp tục các kiểm tra còn lại |
| Introspection `active=true`, `token_type=DPoP` | Bearer-only RS từ chối |
| Introspection `active=true`, thiếu `token_type`, AS cam kết Bearer-only | Có thể tiếp tục theo hợp đồng |
| Introspection `active=true`, thiếu `token_type`, AS có nhiều mode không thể phân biệt | Không cấp quyền |
| Introspection `active=true`, `token_type` là số/object | Không chấp nhận metadata sai kiểu |
| Introspection `active=false`, bất kể type | RS từ chối token |
| Introspection HTTP 200 nhưng thiếu `active` | Không coi xác minh thành công |
| Token type và scheme viết khác case | So cơ chế không phân biệt case; giữ nguyên access token |
| Access token bị lower-case trong middleware | Kiểm thử phải phát hiện token bị biến đổi |
| Bearer token active nhưng sai audience | RS từ chối |
| Bearer token active, scope không đủ | RS trả từ chối, thường 403 |
| Token type phù hợp nhưng principal sai tenant | RS từ chối |
| DPoP token được gửi mà thiếu DPoP proof | RS từ chối |
| DPoP proof có khóa khác binding của token | RS từ chối |
| DPoP proof đã dùng lại ngoài quy tắc chống replay | RS từ chối theo profile |
| mTLS-bound token trình bày bằng client không có chứng chỉ phù hợp | RS từ chối |
| Token hết hạn nhưng `token_type=Bearer` | RS từ chối |
| Token vừa bị revoke, RS đang cache active | Hành vi theo TTL/invalidation đã định lượng |
| AS timeout và RS không có cache còn hiệu lực | Không cấp quyền, lỗi tạm thời |
| Client dùng refresh token để gọi protected API | Không được coi refresh token là access token hợp lệ |
| Client dùng ID token để gọi protected API | Không được chấp nhận thay access token |
| AS chỉ thay token type nhưng chưa triển khai binding | Không triển khai/không coi migration hoàn tất |

### Kiểm thử theo tình huống Given–When–Then

```gherkin
Feature: Resource Server xác minh token type

  Scenario: Bearer access token có token type phù hợp
    Given AS introspection trả active=true và token_type=Bearer
    And audience là reports-api và scope có reports:read
    And quyền đọc báo cáo của client được phép
    When client gọi GET /v1/reports bằng Authorization Bearer
    Then RS có thể trả dữ liệu trong phạm vi được cấp

  Scenario: Token yêu cầu DPoP bị gửi qua Bearer scheme
    Given AS introspection xác nhận token_type=DPoP
    When client gọi GET /v1/reports bằng Authorization Bearer
    Then RS từ chối vì cơ chế trình bày không phù hợp
    And RS không bỏ qua yêu cầu kiểm tra proof

  Scenario: Thiếu token_type trong introspection, không có contract
    Given AS trả active=true nhưng không có token_type
    And AS có thể phát hành nhiều token type
    When client gọi protected API
    Then RS không suy đoán loại credential là Bearer
    And RS từ chối hoặc trả lỗi xác minh phù hợp
```

`gherkin` là kịch bản minh họa, không phải file test chạy trực tiếp trong bài này.

## 17. Tình huống thực tế: từ Inventory Worker đến Reports API

**Bối cảnh:** Inventory Worker dùng Client Credentials Grant để đọc báo cáo, AS phát hành opaque access token. Reports API ban đầu chỉ hỗ trợ Bearer; sau đó đội bảo mật dự định hỗ trợ DPoP.

### Giai đoạn A — Bearer opaque token

1. Worker xác thực với AS và xin scope `reports:read` dành cho `reports-api`.
2. AS kiểm tra grant, tạo opaque token ngẫu nhiên, lưu scope/audience/expiry, trả `token_type=Bearer`.
3. Worker gửi `Authorization: Bearer <token>` khi gọi API.
4. Reports API introspect với AS tin cậy, nhận `active=true`, `token_type=Bearer`, scope/audience phù hợp.
5. API kiểm tra thêm tenant/báo cáo mà worker được phép đọc và mới trả dữ liệu.
6. Khi token bị thu hồi, introspection mới trả `active=false`; nếu RS có cache, độ trễ thu hồi phụ thuộc TTL/invalidation.

### Giai đoạn B — AS cấp token DPoP cho worker mới

1. Worker phiên bản mới có khóa DPoP và thực hiện flow được AS hỗ trợ.
2. AS phát hành access token ràng buộc khóa, có `token_type=DPoP`.
3. Worker gửi `Authorization: DPoP <token>` và header `DPoP` chứa proof.
4. RS kiểm tra nguồn token, binding metadata và proof trước khi cho phép sử dụng.
5. Worker cũ không hỗ trợ DPoP **không thể chỉ lấy DPoP token rồi dùng như Bearer**.
6. Nếu API chưa triển khai DPoP, hãy từ chối token type chưa được hỗ trợ thay vì chấp nhận thiếu proof.

### Giai đoạn C — Những kiểm tra không hề thay đổi

Dù Bearer hay DPoP, RS vẫn cần:

- AS/issuer đáng tin cậy và `active=true`.
- Audience đúng `reports-api`.
- Scope `reports:read`.
- Token chưa hết hạn, chưa bị thu hồi theo bằng chứng hợp lệ.
- Quyền trên tenant và từng báo cáo.
- Cache với TTL phù hợp; fail closed khi không thể xác minh.

**Token type thay đổi cách chứng minh quyền sử dụng credential, không mở rộng quyền truy cập được cấp.**

## 18. Checklist cho hợp đồng AS–Client–RS

Một tài liệu tích hợp đầy đủ nên trả lời:

- [ ] AS phát hành token type nào: Bearer, DPoP hay profile khác?
- [ ] `token_type` được trả trong mọi token endpoint response thành công?
- [ ] Client có triển khai đúng token type đã nhận không?
- [ ] RS cho phép những HTTP authentication scheme nào trên từng endpoint?
- [ ] Introspection response có trả `token_type` không? Nếu không, hợp đồng bảo đảm cơ chế bằng cách nào?
- [ ] Nếu introspection trả `token_type`, RS có so khớp với mode được phép?
- [ ] Có xác định token type cho token ràng buộc mTLS/DPoP và metadata `cnf` tương ứng?
- [ ] Proof và sender binding có được kiểm chứng tại đúng trust boundary?
- [ ] `token_type_hint` không được coi là bằng chứng token hợp lệ?
- [ ] Access token, refresh token và ID token được phân biệt đúng mục đích?
- [ ] Opaque và JWT được xác minh theo đúng định dạng và issuer đã cấu hình?
- [ ] RS kiểm tra audience, scope, thời hạn và quyền trên tài nguyên?
- [ ] Introspection endpoint được gọi qua TLS, RS tự xác thực?
- [ ] Cache metadata có namespace theo issuer/RS/policy và TTL giới hạn?
- [ ] Token bị revoke hoặc AS outage không dẫn tới kết quả cho phép trái chính sách?
- [ ] Logs, traces, errors không để lộ access token, refresh token hoặc client secret?
- [ ] Có kiểm thử hạ cấp DPoP/mTLS thành Bearer, type thiếu và type sai?

### Câu hỏi tự kiểm tra

1. Tại sao `token_type=Bearer` không chứng minh access token đang active?
2. Sự khác biệt giữa `token_type` ở token endpoint response và ở introspection response theo RFC là gì?
3. `token_type_hint=access_token` có thể thay `token_type=Bearer` không? Vì sao?
4. Opaque token và JWT token có nhất thiết mang token type khác nhau không?
5. Có thể gửi refresh token trực tiếp đến Reports API bằng Bearer scheme chỉ vì token response có `token_type=Bearer` không?
6. RS làm gì khi introspection trả `active=true` nhưng thiếu `token_type`?
7. Vì sao token response có `token_type=DPoP` cần cách trình bày khác với Bearer?
8. Vì sao một mTLS-bound token có thể vẫn cần kiểm tra chứng chỉ dù token type metadata là Bearer?
9. Điều gì sẽ xảy ra nếu middleware lowercase toàn bộ Authorization header?
10. Tại sao token type, audience, scope và quyền object-level không thể thay thế nhau?

## 19. Ghi nhớ

**Token type** nói **cách access token phải được sử dụng và kiểm tra**, không nói nó được mã hóa dưới dạng opaque hay JWT, cũng không nói đây là access token hay refresh token theo nghĩa mục đích credential.

Trong **OAuth 2.0 token response**, `token_type` là trường **bắt buộc** theo RFC 6749. Trong **RFC 7662 introspection response**, `token_type` là trường **tùy chọn**; Resource Server phải định nghĩa hợp đồng rõ ràng cho trường hợp thiếu hoặc không hỗ trợ. `Bearer` là cơ chế phổ biến, còn token sender-constrained như DPoP hoặc mTLS cần bằng chứng sở hữu khóa/chứng chỉ theo profile, **không được hạ cấp thành bearer thuần túy**.

Với opaque access token, RS phải xác minh từ **AS đáng tin cậy**, kiểm tra `active`, issuer, audience, scope, thời hạn và quyền trên từng tài nguyên. Token type không thay thế thu hồi, caching, chính sách phân quyền hay xử lý an toàn khi introspection không sẵn sàng.

### Tài liệu chuẩn tham khảo

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): mục 5.1 quy định `token_type` trong access token response.
- [RFC 6750 — The OAuth 2.0 Authorization Framework: Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): cơ chế Bearer, header và lỗi tại RS.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `token_type` tùy chọn trong introspection response, `token_type_hint` trong request.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): thu hồi token và `token_type_hint`.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): sender-constrained access token bằng mTLS.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): DPoP token type, proof và ràng buộc khóa.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): giới hạn token theo resource/audience.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access token và cách RS xác minh claims.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): các khuyến nghị bảo mật access token.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): mục đích của ID token trong xác thực OpenID Connect.
