# Xác minh audience tại API

## 1. Vì sao Resource Server phải kiểm tra audience?

Trong OAuth 2.0, **Resource Server (RS)** là API nhận **access token** từ Client để quyết định có phục vụ một yêu cầu hay không. Một access token có thể hoàn toàn hợp lệ: còn thời hạn, chưa bị thu hồi, được Authorization Server (AS) đáng tin cậy cấp và có `scope=read`. Tuy nhiên, nếu token đó được cấp **cho API khác**, API hiện tại không được chấp nhận nó.

**Audience** (thường xuất hiện với tên `aud`) là thông tin xác định **tài nguyên hoặc nhóm tài nguyên mà access token hướng tới**. Kiểm tra audience tại API là đối chiếu audience của token đã được xác minh với **định danh audience được cấu hình tin cậy cho API đang nhận request**.

Ví dụ hệ thống có hai API:

- `https://tasks-api.example.com`: đọc và cập nhật công việc.
- `https://billing-api.example.com`: đọc hóa đơn.

Một Client được AS cấp token chỉ cho `tasks-api`, mang `scope=read`. Client hoặc kẻ tấn công đưa token này tới `billing-api`. Dù cả hai API có chức năng đọc, **billing-api phải từ chối token vì sai audience**. Nếu chỉ kiểm tra scope, API có thể bị **token substitution** hoặc trở thành **confused deputy**: chấp nhận bằng chứng ủy quyền không dành cho mình.

Trong module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**, trọng tâm là **opaque access token**: chuỗi token không mang cấu trúc mà RS nên tự giải mã để lấy `aud`. RS thường hỏi AS bằng **token introspection** (RFC 7662), nhận metadata tin cậy rồi so khớp `aud`. Với JWT access token, RS có thể đọc `aud` sau khi xác minh chữ ký và các claims theo profile. Dù dùng dạng nào, **`active=true` hoặc chữ ký hợp lệ chưa đủ để chấp nhận request**.

> **Quy tắc:** RS chỉ cho phép xử lý nếu token đã được xác minh **và** audience của token được phép dùng cho API đó, cùng các yêu cầu về issuer, thời hạn, scope và quyền trên tài nguyên.

## 2. Phân biệt audience với các khái niệm dễ nhầm

| Khái niệm | Trả lời câu hỏi | Ví dụ |
|---|---|---|
| **Audience — `aud`** | *Token này dành cho tài nguyên/API nào?* | `https://tasks-api.example.com`. |
| **Scope — `scope`** | *Client được ủy quyền thực hiện loại hành động gì?* | `tasks:read`, `tasks:write`. |
| **Issuer — `iss`** | *Hệ thống nào phát hành token?* | `https://auth.example.com`. |
| **Subject — `sub`** | *Chủ thể nào được gắn với token?* | `user-42`; có thể là loại chủ thể khác. |
| **Client ID — `client_id`** | *OAuth Client nào nhận token?* | `tasks-web`. |
| **Expiration — `exp`** | *Token hết hạn lúc nào?* | Unix timestamp theo giây. |
| **Permission/ownership** | *Chủ thể có quyền trên đối tượng cụ thể không?* | Chỉ đọc công việc thuộc dự án được phép. |

**Audience không phải scope.** Token `aud=tasks-api` với `scope=tasks:read` cho biết token hướng tới API công việc và có phạm vi quyền đọc. Nếu `aud=billing-api` nhưng `scope=tasks:read`, API công việc **vẫn phải từ chối**.

**Audience không phải issuer.** Hai API có thể cùng tin cậy AS `https://auth.example.com`, nhưng không được tự động chấp nhận mọi token do AS đó phát. Mỗi RS phải có **expected audience** riêng.

**Audience không phải URL người gọi.** Không suy luận audience được phép từ `Host`, header `Origin` hay `Referer` do request mang tới. Định danh RS được quyết định bằng **cấu hình dịch vụ/route tin cậy**, nhất là khi đứng sau reverse proxy hoặc API Gateway.

**Audience không phải danh tính người dùng.** `sub=user-42` chứng minh gì về người dùng phụ thuộc vào token đã xác minh và ngữ cảnh grant. Ngay cả khi `sub` đúng, token sai audience vẫn không hợp lệ cho API.

## 3. Audience đến từ đâu trong OAuth 2.0?

OAuth 2.0 cốt lõi (RFC 6749) quy định cơ chế Client xin và dùng access token, nhưng **không bắt buộc mọi cách biểu diễn access token đều phải có claim `aud` dưới cùng một dạng**. Một AS có thể có cơ chế riêng để giới hạn API đích. Vì vậy, RS và AS cần thống nhất **hợp đồng audience**: cách Client xin token, AS xác định audience, cách audience xuất hiện trong introspection/JWT, và cách RS kiểm tra.

Một mở rộng hữu ích là **Resource Indicators for OAuth 2.0** (RFC 8707), cho phép Client cung cấp tham số `resource` để chỉ định tài nguyên đích ở authorization/token request khi AS hỗ trợ.

Ví dụ Client muốn token cho API công việc:

```http
GET /oauth2/authorize?response_type=code&client_id=tasks-web&redirect_uri=https%3A%2F%2Fapp.example.com%2Fcallback&scope=tasks%3Aread&state=st_example&code_challenge=example_challenge&code_challenge_method=S256&resource=https%3A%2F%2Ftasks-api.example.com HTTP/1.1
Host: auth.example.com
```

`state` và `code_challenge` ở đây là **placeholder minh họa**: ứng dụng thật phải sinh và bảo vệ chúng theo Authorization Code + PKCE. `resource` chỉ được dùng nếu AS hỗ trợ RFC 8707; AS phải **xác minh Client có được yêu cầu tài nguyên đó hay không**, không được tin vô điều kiện một URL Client gửi lên.

AS có thể trả token dành cho `https://tasks-api.example.com`. Với opaque token, giá trị audience thường nằm trong trạng thái/metadata mà AS cung cấp qua introspection. Với JWT access token theo RFC 9068, audience được biểu diễn trong claim `aud` của token đã ký và RS xác minh nó theo profile.

### 3.1. Luồng cấp và kiểm tra audience

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant AS as Authorization Server
    participant RS as Tasks Resource Server
    C->>AS: Xin scope=tasks:read, resource=tasks-api
    AS->>AS: Kiểm tra Client, grant, policy, audience
    AS-->>C: Opaque access token dành cho tasks-api
    C->>RS: GET /tasks + Authorization: Bearer token
    RS->>AS: Introspect token bằng credential của RS
    AS-->>RS: active=true, aud=tasks-api, scope=tasks:read
    RS->>RS: So khớp issuer, audience, scope, thời hạn
    RS->>RS: Kiểm tra quyền trên task/dự án
    RS-->>C: 200 hoặc lỗi phù hợp
```

Không phải mọi grant đều có màn hình người dùng. **Client Credentials** có thể xin token cho một service bằng chính quyền của Client; audience vẫn cần được AS cấp phù hợp và RS kiểm tra. **Refresh Token** chỉ xin access token mới trong giới hạn grant và chính sách AS; không được tự biến token dành cho `tasks-api` thành token dành cho `billing-api` để mở rộng quyền.

## 4. Xác định expected audience tại từng API

**Expected audience** là tập định danh tài nguyên RS chấp nhận, được quản lý qua cấu hình đáng tin cậy. Một API có thể có một hoặc nhiều định danh được phê duyệt; nên chọn **một định danh rõ ràng** cho mỗi tài nguyên logic khi khả thi.

Ví dụ:

| Thành phần | Audience được chấp nhận |
|---|---|
| Tasks API | `https://tasks-api.example.com` |
| Billing API | `https://billing-api.example.com` |
| Jobs API | `https://jobs-api.example.com` |

Cùng một OAuth issuer có thể phục vụ ba API nhưng mỗi API **không** được tự tin các token của hai API còn lại.

Ví dụ cấu hình mô tả ở RS, **không phải schema OAuth bắt buộc**:

```yaml
resourceServer:
  trustedIssuer: https://auth.example.com
  introspectionEndpoint: https://auth.example.com/oauth2/introspect
  expectedAudiences:
    - https://tasks-api.example.com
  requiredScopes:
    GET:/v1/tasks: tasks:read
    POST:/v1/tasks: tasks:write
  failClosedWhenAudienceMissing: true
```

Ở hệ thống thật cần lưu secret introspection trong secret manager, không trong file cấu hình công khai. Cấu hình mẫu chỉ nhằm thể hiện **expected audience và issuer** nằm phía RS.

### 4.1. Chọn định danh audience đúng

- Định danh có thể là **URI**, chuỗi logic hoặc định danh khác tùy hợp đồng AS/RS. Một URL HTTPS chỉ là lựa chọn thường gặp, không tự có nghĩa mọi token chứa hostname tương tự đều hợp lệ.
- So khớp **chính xác theo quy ước** đã thống nhất. Ví dụ `https://tasks-api.example.com` khác `https://tasks-api.example.com/v2` và khác `https://tasks-api.example.com/` nếu hợp đồng không định nghĩa alias tương ứng.
- Không tự động bỏ dấu gạch chéo cuối, bỏ path, hạ chữ hay thay môi trường để “sửa” token sai. Nếu cần alias, **khai báo tường minh** trong danh sách audience được chấp nhận.
- Không lấy `expectedAudience` trực tiếp từ header `Host` hoặc query parameter Client kiểm soát. Khi một ứng dụng phục vụ nhiều tenant/host, chọn cấu hình theo **route/tenant đã được xác định và xác thực bằng hạ tầng tin cậy**.
- Tách audience môi trường production, staging và test. RS production không được chấp nhận token staging chỉ vì scope và issuer nhìn giống nhau, trừ khi đó là thiết kế tin cậy được kiểm soát rõ ràng.

### 4.2. Một route dùng nhiều scope, audience có cần đổi theo route?

Thông thường audience biểu diễn **tài nguyên/API logic**, còn scope biểu diễn **hành động**:

```text
aud = https://tasks-api.example.com

GET    /v1/tasks         -> tasks:read
POST   /v1/tasks         -> tasks:write
DELETE /v1/tasks/{id}    -> tasks:delete
```

Không cần tạo audience mới cho từng endpoint CRUD nếu chúng thuộc cùng một RS và cùng ranh giới tin cậy. Ngược lại, một API Gateway công khai chứa nhiều API có mức tin cậy khác nhau **không nên** gộp tất cả dưới một audience quá rộng chỉ vì dùng chung tên miền.

## 5. Xác minh audience của opaque access token qua introspection

Với opaque access token, RS thường gửi chuỗi token tới **introspection endpoint** của AS (RFC 7662). RS phải dùng HTTPS, xác thực với AS theo cơ chế được hỗ trợ và chỉ tin endpoint đã cấu hình. Credentials của RS để gọi introspection **khác** access token Client gửi đến API.

### 5.1. Client gọi API

```http
GET /v1/tasks HTTP/1.1
Host: tasks-api.example.com
Authorization: Bearer opq_A7c2_example
```

`opq_A7c2_example` là token giả. RS không xem phần `A7c2` là audience, user ID hay scope.

### 5.2. RS introspect tại AS tin cậy

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <credential-rieng-cua-resource-server>
Content-Type: application/x-www-form-urlencoded

token=opq_A7c2_example&token_type_hint=access_token
```

`token_type_hint` chỉ là gợi ý, không thay thế việc AS kiểm tra token. RS cần xác thực response đến từ endpoint tin cậy qua TLS; token và credential không được ghi trong log.

### 5.3. AS trả metadata

Ví dụ phản hồi dành cho Tasks API:

```json
{
  "active": true,
  "iss": "https://auth.example.com",
  "client_id": "tasks-web",
  "sub": "user-42",
  "aud": "https://tasks-api.example.com",
  "scope": "tasks:read",
  "exp": 1893456000,
  "token_type": "Bearer"
}
```

AS có thể trả `aud` là chuỗi hoặc danh sách chuỗi theo hợp đồng tích hợp. RFC 7662 yêu cầu trường **`active`**, còn nhiều metadata khác, bao gồm audience, là **không bắt buộc trên mọi hệ thống**. RS **không được tự suy luận audience** khi AS không trả trường này.

Nếu nhận `aud=https://billing-api.example.com`, Tasks API phải từ chối dù `active=true`. Nếu policy yêu cầu kiểm audience và phản hồi **không có `aud`**, RS cũng phải **từ chối theo chính sách**, đồng thời ghi nhận đây có thể là sai hợp đồng cấu hình cần phối hợp AS, không được diễn giải “thiếu aud nghĩa là dùng được ở mọi API”.

### 5.4. Trường hợp introspection trả `active=false`

```json
{
  "active": false
}
```

RS từ chối token. `active=false` có thể tương ứng token hết hạn, bị thu hồi, không được biết đến hoặc không được AS tiết lộ trạng thái cho bên introspect. Không thể suy ra chắc nguyên nhân từ phản hồi này.

Nếu introspection **timeout, lỗi TLS, trả 5xx hoặc RS không xác thực được với AS**, đây là tình trạng **không xác minh được token**, khác `active=false`. RS cần **fail closed**; có thể dùng cache còn hiệu lực và phù hợp chính sách nếu được phép, nếu không trả lỗi dịch vụ tạm thời thích hợp.

## 6. Cách so khớp audience an toàn

### 6.1. Audience có thể là chuỗi hoặc mảng

Hợp đồng tích hợp cần ghi rõ dạng `aud` và quy tắc đối chiếu. Ví dụ:

```json
{
  "aud": [
    "https://tasks-api.example.com",
    "https://reports-api.example.com"
  ]
}
```

RS Tasks API chỉ chấp nhận khi **ít nhất một phần tử audience hợp lệ** khớp với một định danh được cấu hình cho Tasks API. **Không** so `aud` bằng cách tìm chuỗi con; không chấp nhận kiểu dữ liệu sai hoặc cấu trúc tùy ý không đúng hợp đồng.

Một policy chỉ cho phép audience đơn có thể **từ chối token đa audience** ngay cả khi có phần tử khớp, nếu chính sách muốn tránh chia sẻ token qua nhiều RS. Việc cho phép nhiều audience phải là quyết định có chủ ý từ AS và các RS liên quan.

### 6.2. Pseudocode cho audience matcher

```text
function audienceMatches(verifiedAud, expectedAudienceSet):
    if expectedAudienceSet is empty:
        return false  // Cấu hình sai, không cho phép mọi audience

    if verifiedAud is string:
        tokenAudiences = [verifiedAud]
    else if verifiedAud is array of nonempty strings:
        tokenAudiences = verifiedAud
    else:
        return false  // Thiếu aud, null, kiểu sai hoặc mảng rỗng

    for aud in tokenAudiences:
        if aud exactly equals an approved expected audience:
            return true

    return false
```

Đoạn pseudocode là minh họa; với hệ thống có chính sách **chỉ một audience** hoặc yêu cầu tập con, hãy áp dụng rule chặt hơn. Điểm bắt buộc là **chỉ xử lý metadata đã được xác minh từ AS**, không kiểm tra giá trị `aud` do Client tự khai trong header hoặc body.

### 6.3. Sai lầm khi dùng substring hoặc tiền tố

| `aud` trong token | Expected audience | So substring/tiền tố | So khớp chính xác |
|---|---|---|---|
| `https://tasks-api.example.com` | `https://tasks-api.example.com` | Có | Có |
| `https://tasks-api.example.com.evil.test` | `https://tasks-api.example.com` | Có thể nhận sai | Không |
| `https://tasks-api.example.com/admin` | `https://tasks-api.example.com` | Có thể nhận sai | Không |
| `https://billing-api.example.com` | `https://tasks-api.example.com` | Không | Không |
| Không có `aud` | `https://tasks-api.example.com` | Không rõ | Không |

Thư viện/validator nên được kiểm thử với các chuỗi gần giống, các trường hợp slash cuối và audience mảng. Không tự chuẩn hóa URL theo cách tạo ra audience mới mà AS chưa phê duyệt.

## 7. Luồng quyết định truy cập tại Resource Server

Đối với API dùng opaque token, logic kiểm audience là **một bước trong pipeline xác thực và phân quyền**:

```mermaid
flowchart TD
    A[Nhận request và Bearer token] --> B{Có token đúng định dạng chấp nhận?}
    B -->|Không| X[401 Unauthorized]
    B -->|Có| C[Tra cache đáng tin hoặc introspect qua AS]
    C --> D{Có kết quả xác minh hợp lệ?}
    D -->|AS lỗi và không có cache hợp lệ| Z[503 hoặc lỗi dịch vụ phù hợp]
    D -->|Có| E{active=true?}
    E -->|Không| X
    E -->|Có| F{Issuer và audience đúng?}
    F -->|Không| X
    F -->|Có| G{Thời hạn và loại token hợp lệ?}
    G -->|Không| X
    G -->|Có| H{Scope đủ cho hành động?}
    H -->|Không| Y[403 Forbidden]
    H -->|Có| I{Quyền đối với bản ghi/tenant?}
    I -->|Không| Y
    I -->|Có| J[Thực hiện thao tác và trả kết quả]
```

**Thứ tự trên minh họa điều kiện kiểm soát, không ràng buộc thứ tự thực thi của mọi thư viện**. Điều kiện quan trọng là request phải thỏa **tất cả** ràng buộc trước khi API trả dữ liệu hoặc thực hiện thao tác được bảo vệ.

### 7.1. Pseudocode tổng thể

```text
function authorizeRequest(request, apiConfig):
    token = extractSingleBearerToken(request)
    if token is absent or malformed:
        return unauthorized(401)

    inspection = trustedIntrospectionOrValidCache(
        token,
        apiConfig.trustedAuthorizationServer
    )

    if inspection unavailable:
        return serviceUnavailable(503)   // Không bỏ qua xác minh
    if inspection.active != true:
        return unauthorized(401)

    if not issuerMatchesContract(inspection, apiConfig.trustedIssuer):
        return unauthorized(401)
    if not audienceMatches(inspection.aud, apiConfig.expectedAudiences):
        return unauthorized(401)
    if not tokenLifetimeAndTypeAreAcceptable(inspection, apiConfig):
        return unauthorized(401)

    grantedScopes = parseExactScopes(inspection.scope)
    if not containsRequiredScope(grantedScopes, request.action):
        return forbidden(403)
    if not businessPolicyAllows(inspection.subject, request.resource):
        return forbidden(403)

    return proceed()
```

Các hàm minh họa phải được hiện thực theo profile AS và thư viện OAuth đã chọn; nếu AS không trả một trường nhưng RS bắt buộc trường đó theo hợp đồng, đây là điều kiện **không đạt xác minh**. Không được “chữa” bằng cách tự lấy `aud` từ URL request.

### 7.2. HTTP status khi audience không khớp

Token **sai audience** không phải chứng nhận hợp lệ cho API hiện tại, vì vậy thường xử lý như **invalid token** ở tầng RS, trả **`401 Unauthorized`** cùng `WWW-Authenticate` cho Bearer theo RFC 6750:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="invalid_token"
Cache-Control: no-store
```

Khác với **`403 Forbidden`** khi token đã được chấp nhận cho API nhưng không đủ scope hoặc quyền nghiệp vụ. Đối với lỗi hệ thống không xác minh được token vì introspection outage và không có cache hợp lệ, có thể trả `503 Service Unavailable` theo hợp đồng API. Không để response tiết lộ token thuộc API nào hoặc metadata nhạy cảm của AS.

## 8. Xác minh audience với JWT access token

Một API có thể đồng thời hoặc thay thế opaque token bằng **JWT access token**. Khi đó `aud` thường nằm trong JWT payload; **đọc được claim không có nghĩa claim đáng tin cậy**.

Nếu triển khai JWT access token theo **RFC 9068**, RS phải tuân thủ JWT access token profile, bao gồm kiểm tra tính hợp lệ của token, issuer, audience, lifetime, type và khóa ký phù hợp.

### 8.1. Quy trình an toàn

1. **Xác định trước issuer đáng tin và expected audience** theo cấu hình của RS.
2. Nhận JWT thuộc profile được hỗ trợ; giới hạn kích thước, định dạng, thuật toán ký được phép.
3. Chỉ lấy khóa xác minh từ **JWKS/nguồn khóa tin cậy của issuer đã cấu hình**; không tải bất kỳ URL nào được token tự chỉ định.
4. Xác minh chữ ký với thuật toán nằm trong **allowlist**, không chấp nhận `alg=none` hay thuật toán không được phê duyệt. `kid` chỉ giúp chọn khóa trong tập khóa tin cậy.
5. Kiểm tra `iss`, `aud`, `exp`, `nbf` (khi có), token type/profile (ví dụ `typ=at+jwt` trong JWT access token profile), và các claims bắt buộc khác.
6. Chuẩn hóa scope và chủ thể, thực thi cùng chính sách API như nhánh opaque. Nếu token bị ràng buộc người gửi (mTLS/DPoP), RS còn phải kiểm tra bằng chứng sở hữu khóa/binding theo giao thức tương ứng.

Ví dụ JWT claims **chỉ để minh họa, chưa có chữ ký nên không được sử dụng như access token**:

```json
{
  "iss": "https://auth.example.com",
  "sub": "user-42",
  "aud": "https://tasks-api.example.com",
  "client_id": "tasks-web",
  "scope": "tasks:read",
  "iat": 1893455700,
  "exp": 1893456000
}
```

**JWT có chữ ký hợp lệ nhưng `aud=billing-api` vẫn bị Tasks API từ chối.** Ngược lại, JWT có `aud=tasks-api` nhưng chữ ký sai, hết hạn hoặc issuer lạ cũng bị từ chối. Audience chỉ có ý nghĩa sau khi JWT đã vượt qua **xác minh mật mã và trust policy**.

### 8.2. Tránh nhầm ID token với access token

ID token của OpenID Connect được Client dùng để nhận thông tin về **sự kiện xác thực**. Nó có audience thường là **Client ID**. RS không được chấp nhận ID token chỉ vì nó là JWT có `sub` và chữ ký đúng. RS cần ràng buộc profile/type, expected audience của API và chính sách cho **access token**.

Ví dụ ID token có `aud=tasks-web` là dành cho Client `tasks-web`, **không** chứng minh được quyền gọi `tasks-api`.

### 8.3. Thu hồi JWT khác opaque như thế nào?

Nếu JWT được RS xác minh hoàn toàn offline, việc AS thu hồi token **không khiến chữ ký hoặc `exp` tự đổi**. RS muốn phát hiện thu hồi trước khi hết hạn phải dùng chính sách bổ sung như TTL token ngắn, denylist hoặc kiểm tra trạng thái online. Opaque token có thể được AS phản ánh `active=false` ở introspection mới, nhưng **cache RS vẫn tạo độ trễ**.

## 9. Một token có nhiều audience: chấp nhận khi nào?

Một token có thể được AS cấp cho nhiều resource nếu chính sách và profile hỗ trợ. Ví dụ `aud` bao gồm Tasks API và Reports API. Điều này làm tăng **khả năng một token bị lộ có thể được dùng ở nhiều nơi**.

### 9.1. Các câu hỏi cần trả lời

- Mỗi audience có được **AS phê duyệt** cho Client và grant đang sử dụng không?
- Scope có được hiểu như nhau tại các RS không? `read` của Reports API có giống `tasks:read` không?
- Các RS có cùng yêu cầu bảo mật, vòng đời token và thời gian thu hồi không?
- Chúng có chạy ở các trust domain khác nhau hay có thể chuyển token sang nơi ít tin cậy hơn?
- Có cần token riêng cho từng resource để giảm phạm vi tác động khi lộ token không?

**Khuyến nghị thiết kế:** cấp **access token có audience tối thiểu** cho mỗi API khi khả thi. Nếu phải cấp multi-audience, AS và mọi RS liên quan cần hợp đồng scope rõ ràng và kiểm thử các trường hợp cross-API.

### 9.2. Không tự chuyển tiếp token tới downstream API

Giả sử Client gọi `tasks-api` với token chỉ dành cho Tasks API, rồi Tasks API cần gọi `billing-api`. Tasks API **không** nên chuyển nguyên bearer token sang Billing API và hy vọng Billing API chấp nhận. Thay vào đó, cần một token thực sự dành cho downstream, có scope phù hợp.

Khi AS hỗ trợ **OAuth 2.0 Token Exchange** (RFC 8693), một service có thể yêu cầu AS trao đổi token trong giới hạn ủy quyền để nhận token mới có audience/scope dành cho downstream. Token Exchange **không tự động cho phép mở quyền**, và RS downstream vẫn phải xác minh token mới.

```mermaid
sequenceDiagram
    participant C as Client
    participant T as Tasks API
    participant AS as Authorization Server
    participant B as Billing API
    C->>T: Token aud=tasks-api
    T->>T: Xác minh aud=tasks-api + scope
    T->>AS: Yêu cầu token exchange đến billing-api nếu được phép
    AS->>AS: Kiểm tra Client, subject token, policy
    AS-->>T: Token mới aud=billing-api, scope được cấp
    T->>B: Gọi bằng token dành cho billing-api
    B->>B: Xác minh issuer, aud=billing-api, scope
    B-->>T: Kết quả khi đủ quyền
```

Không phải mọi hệ thống đều cần Token Exchange. Service-to-service có thể sử dụng Client Credentials cho quyền riêng của service, nhưng **phải quyết định rõ có đang đại diện người dùng hay không**, tránh nâng quyền ngầm.

## 10. API Gateway, BFF và nhiều lớp Resource Server

Trong kiến trúc microservices, Bearer token có thể đi qua **API Gateway**, Backend-for-Frontend (BFF) hoặc một lớp proxy trước khi tới service.

### 10.1. Gateway xác minh audience

Nếu gateway là nơi xác minh token đầu tiên, nó cần biết **route nào tương ứng audience nào**:

```text
GET  /tasks/**    -> expectedAudience = https://tasks-api.example.com
POST /tasks/**    -> expectedAudience = https://tasks-api.example.com
GET  /billing/**  -> expectedAudience = https://billing-api.example.com
```

Một token `aud=tasks-api` khi gọi `/billing/invoices` phải bị chặn ngay tại gateway. **Không gộp tất cả token hợp lệ do cùng AS cấp** thành một quyền đi qua gateway.

### 10.2. Service phía sau gateway cần tin điều gì?

Có hai kiểu triển khai phổ biến:

1. **Service tự xác minh lại token:** mỗi RS thực thi issuer/audience/scope; chi phí lớn hơn nhưng giảm phụ thuộc vào lời khẳng định từ gateway.
2. **Gateway xác minh và truyền security context được bảo vệ:** chỉ phù hợp khi các service có ranh giới tin cậy rõ, dùng cơ chế xác thực giữa service và chặn Client giả mạo header chứa principal/scope/audience. Context chuyển tiếp phải có tính toàn vẹn và nguồn gốc tin cậy.

**Không tin header do người gọi ngoài tự đặt**, ví dụ `X-Verified-Audience: tasks-api` hoặc `X-User-Scope: tasks:write`, nếu gateway/service không bảo đảm loại bỏ header ngoài và gắn context đã xác minh một cách an toàn.

### 10.3. Route nhiều tenant

Nếu một service phục vụ cả tenant A và tenant B với cùng audience, **audience đúng không chứng minh tenant đúng**. RS phải kiểm tra ràng buộc tenant, ownership và quyền nghiệp vụ. Nếu tenant có issuer riêng, RS còn phải chọn đúng **trust policy của issuer/tenant**, không chỉ dựa vào một header `X-Tenant-ID` do Client kiểm soát.

## 11. Introspection caching: ảnh hưởng đến audience

Để giảm độ trễ, RS có thể cache phản hồi introspection. Tuy nhiên cache phải giữ **cả các ràng buộc** được dùng cho quyết định truy cập: `active`, `aud`, `scope`, issuer, expiration và ngữ cảnh AS.

### 11.1. Cache ở đâu và bao lâu?

Ví dụ TTL cho kết quả `active=true` khi metadata có `exp` hợp lệ:

```text
effective_positive_ttl =
    max(0, min(max_ttl_by_policy, exp - now))
```

Ngoài thời hạn token, TTL cần phản ánh **SLO thu hồi và thay đổi quyền**. Nếu AS thu hồi token hoặc thay audience/scope theo chính sách, RS có thể còn tin metadata cũ tới khi cache hết hạn hoặc bị vô hiệu hóa. Nếu introspection không cung cấp `exp`, RS phải có TTL tối đa độc lập và đủ thận trọng, **không cache vô hạn**.

### 11.2. Không để cache làm lẫn audience giữa các API

Một cache dùng chung cho nhiều RS không nên lưu quyết định dạng `token → allowed=true` mà không có policy đi kèm. Kết quả `active=true` ở Tasks API **không đủ** cho Billing API.

Ví dụ thiết kế:

```text
cache key (concept):
  HMAC_or_secure_digest(token)
  + trusted_AS_or_tenant_partition
  + introspection_client_or_visibility_context

cache value:
  active, trusted_aud, trusted_scope, iss, exp, fetched_at, policy_version

each API request:
  read trusted metadata from cache
  THEN check expectedAudienceOfThisAPI and requiredScopeOfThisRoute
```

Đây là mô hình khái niệm. Thực tế có thể chọn cache theo RS/tenant, xác thực introspection client, audience hoặc policy version để tránh nhầm ngữ cảnh; **không** đưa raw token vào log, key hiển thị công khai hoặc metric labels. Nếu AS trả metadata khác nhau tùy quyền của introspection client, phải cách ly cache theo ngữ cảnh đó.

### 11.3. Cache khi có revocation hoặc AS outage

- Khi AS revokes token, lần introspection mới có thể trả `active=false`; cache dương có thể làm trễ từ chối token.
- Có thể dùng sự kiện invalidation hoặc TTL ngắn để giảm trễ, nhưng sự kiện mất/race cần được xử lý.
- Khi AS timeout và **không có cache còn hợp lệ**, RS **fail closed**.
- Cache `active=false` nếu được dùng phải có TTL riêng phù hợp, tránh giữ kết quả âm quá lâu khi hệ thống cho phép cấp/phục hồi hợp lệ trong các trường hợp đặc biệt.

## 12. Các kiểu lỗi và cách RS phản ứng

| Tình huống | Điều RS biết được | Phản ứng đúng |
|---|---|---|
| Token thiếu hoặc không đúng Bearer syntax | Không có access token hợp lệ để xét. | `401` theo hợp đồng Bearer. |
| Introspection `active=false` | AS từ chối trạng thái token. | `401`; không suy đoán chi tiết lý do. |
| `active=true`, audience sai | Token không dành cho API này. | `401 invalid_token`, không gọi nghiệp vụ. |
| `active=true`, không có `aud` dù policy bắt buộc | Không đáp ứng hợp đồng xác minh. | Fail closed, báo lỗi cấu hình/tích hợp nội bộ phù hợp. |
| Audience đúng, scope thiếu | Token hợp lệ cho API nhưng thiếu quyền hành động. | Thường `403 insufficient_scope`. |
| Audience và scope đúng, tài nguyên sai owner/tenant | Chủ thể không có quyền trên bản ghi cụ thể. | `403` hoặc `404` theo chính sách tránh lộ dữ liệu. |
| Introspection timeout/5xx, cache miss | Không xác minh được trạng thái. | Fail closed; lỗi dịch vụ như `503` khi phù hợp. |
| JWT ký sai, issuer lạ hoặc hết hạn | JWT không đáp ứng trust/validity. | `401`, không thử “lách” sang nhánh xác minh dễ dãi. |
| JWT đúng chữ ký nhưng audience sai | Token dành cho nơi khác. | `401`, dù issuer đáng tin. |
| Multi-audience nhưng policy chỉ chấp nhận audience đơn | Token không đáp ứng profile API. | Từ chối theo policy đã định nghĩa. |

**Lỗi `401` và `403` không nên bị hoán đổi:** `401` thể hiện token không được chấp nhận cho RS này hoặc không đủ thông tin xác thực; `403` áp dụng khi danh tính/token đã được chấp nhận nhưng chưa đủ quyền cho hành động. Khi hệ thống giấu việc tồn tại của tài nguyên, một số kết quả quyền trên bản ghi có thể được thể hiện bằng `404` theo policy.

## 13. Những lỗi triển khai phổ biến

### 13.1. Chỉ kiểm `active=true`

**Sai:**

```text
if introspection.active == true:
    allow()
```

Đoạn này bỏ qua audience, scope, thời hạn, quyền nghiệp vụ. **Sửa:** chỉ tiếp tục xử lý khi có metadata đủ tin cậy và mọi chính sách RS đều đạt.

### 13.2. Chấp nhận token cho mọi API dưới cùng issuer

**Sai:** `iss=https://auth.example.com` nên dùng token ở API nào cũng được.  
**Sửa:** mỗi RS có audience độc lập; `iss` cho biết nguồn phát, **`aud` cho biết nơi token được dùng**.

### 13.3. Dùng scope thay audience

**Sai:** token có `read` nên cho đọc hóa đơn dù token được cấp cho API công việc.  
**Sửa:** so khớp audience trước khi đánh giá scope và dữ liệu nghiệp vụ.

### 13.4. Tin claims chưa xác minh

**Sai:** decode JWT lấy `aud` rồi cho qua.  
**Sửa:** xác minh chữ ký, issuer, expiration và profile JWT theo cấu hình đáng tin trước khi tin claims. Không tự tải JWKS từ URL trong token.

### 13.5. Lấy audience từ input người gọi

**Sai:** Client gửi `X-Expected-Audience: billing-api`, RS dùng header đó để quyết định policy.  
**Sửa:** expected audience nằm trong cấu hình RS hoặc mapping route/tenant đã được tin cậy.

### 13.6. So khớp prefix

**Sai:** audience được chấp nhận khi chuỗi bắt đầu với `https://tasks-api.example.com`.  
**Sửa:** exact matching theo định danh đã đăng ký, aliases phải khai báo tường minh.

### 13.7. Gateway kiểm một lần rồi mọi service tin header

**Sai:** service backend tin `X-Verified-Scopes` từ Client bên ngoài.  
**Sửa:** bảo vệ kênh giữa Gateway và service, loại header từ ngoài, truyền context có nguồn gốc rõ hoặc xác minh lại token.

### 13.8. Tắt audience check để xử lý token cũ

**Sai:** khi introspection của legacy AS thiếu `aud`, RS bỏ kiểm tra audience và tiếp tục cho phép toàn hệ thống.  
**Sửa:** đàm phán hợp đồng AS/RS, thêm metadata audience hoặc thực hiện lộ trình tương thích có **ràng buộc chặt theo issuer, client, route và thời hạn**, sau đó enforce policy. Không triển khai quy tắc “missing aud means all”.

## 14. Lộ trình bổ sung audience validation cho hệ thống cũ

Một hệ thống đã dùng opaque token có thể từng chỉ kiểm `active` và `scope`. Việc bật audience check đồng loạt dễ làm gián đoạn Client, vì các token đang lưu hành có thể không có metadata `aud`.

### Bước 1. Khảo sát hợp đồng AS–RS

Lập danh sách AS, introspection endpoint, Client, grant, API/audience, scope, TTL token, cache và response thực tế. Xác định AS **có cung cấp `aud` hay không** và theo loại Client/token nào.

### Bước 2. Chốt expected audience cho từng RS

Định nghĩa tài nguyên logic và tên định danh ổn định, ví dụ `https://tasks-api.example.com`. Đăng ký audience ở AS và yêu cầu Client xin token đúng resource theo cơ chế AS hỗ trợ. Đừng suy audience từ hostname động của từng request.

### Bước 3. Chuẩn bị phát token mới với audience rõ ràng

AS chỉ cấp token cho resource Client được phép. Token introspection phải cung cấp metadata đủ để RS phân quyền. Nếu AS không hỗ trợ `resource` theo RFC 8707, có thể dùng cơ chế đăng ký audience riêng **được AS và RS thống nhất**, nhưng vẫn phải có quyết định ủy quyền phía AS.

### Bước 4. Đối chiếu bằng telemetry an toàn

Trước thời điểm bắt buộc enforce, RS có thể ghi **số lượng/tỷ lệ** token thiếu/sai audience qua logic kiểm tra chạy ở chế độ quan sát, trong môi trường hoặc cửa sổ chuyển tiếp được kiểm soát. Chế độ quan sát **không bảo vệ** khỏi token substitution; không để nó kéo dài vô thời hạn ở API nhạy cảm. Không ghi raw token vào log.

### Bước 5. Bật enforce theo API/Client và kiểm thử

Chuyển dần từng RS sang fail-closed audience validation. Test token mới, token cũ, token sai audience, multi-audience, token không có aud và AS outage. Theo dõi `401` theo nguyên nhân nội bộ, latency introspection, cache hit/miss.

### Bước 6. Kết thúc tương thích và rollback có kiểm soát

Chỉ gỡ cấu hình hỗ trợ token cũ khi đã tính đến lifetime của access token còn lưu hành, refresh token/grant và cache. Nếu cần rollback khi phát sinh lỗi triển khai, **không tắt audience validation vô điều kiện**; ưu tiên quay về cấu hình phát token/route được xác minh an toàn, đồng thời xử lý Client bị ảnh hưởng theo playbook. Token đã cấp không tự đổi audience chỉ vì cấu hình RS thay đổi.

## 15. Ma trận kiểm thử audience tại API

Để kiểm thử chính xác, tạo token thử nghiệm qua AS được kiểm soát và kiểm tra **kết quả thực tế ở RS**. Không dùng token production hay mật khẩu thật trong fixture.

| Nhóm | Đầu vào | Kỳ vọng |
|---|---|---|
| Hợp lệ | Opaque token `active=true`, `aud=tasks-api`, có `tasks:read`. | Cho đọc đúng dữ liệu nếu quyền nghiệp vụ đạt. |
| Sai audience | Opaque token `active=true`, `aud=billing-api`, có `tasks:read`. | `401`; không gọi logic đọc task. |
| Thiếu audience | Introspection không có `aud`, RS yêu cầu `aud`. | Từ chối theo policy; cảnh báo sai hợp đồng AS/RS. |
| Sai kiểu audience | `aud=null` hoặc object thay vì string/array hợp lệ. | Từ chối, không ép kiểu bừa bãi. |
| Multi-audience phù hợp | `aud=[tasks-api,reports-api]`, policy cho phép. | Có thể chấp nhận nếu phần tử khớp và chính sách khác đạt. |
| Multi-audience bị cấm | Audience mảng dù có Tasks API, policy yêu cầu token đơn audience. | Từ chối theo profile RS. |
| Substring tấn công | `aud=https://tasks-api.example.com.evil.test`. | Từ chối, dù chứa chuỗi gần giống. |
| Slash/alias | `aud=.../` trong khi expected không có dấu / cuối. | Chỉ chấp nhận nếu alias khai báo rõ. |
| Sai issuer | Token từ AS không tin cậy có audience giống Tasks API. | Từ chối. |
| Scope thiếu | Token đúng audience nhưng thiếu `tasks:write` khi POST task. | `403 insufficient_scope`. |
| Quyền trên bản ghi thiếu | Token đúng audience và scope, user không thuộc project. | Từ chối theo quyền nghiệp vụ. |
| Token không hoạt động | Introspection `active=false` dù metadata khác có vẻ đúng. | `401`. |
| Introspection lỗi | Timeout/5xx và cache miss. | Fail closed, lỗi dịch vụ phù hợp. |
| Cache nhầm API | RS Billing đọc được cache `active=true` do RS Tasks tạo. | Billing vẫn so khớp expected audience và từ chối token Tasks. |
| JWT chữ ký sai | Payload chứa `aud=tasks-api` nhưng chữ ký không hợp lệ. | Từ chối trước khi dùng claims. |
| JWT đúng chữ ký, sai `aud` | `iss` hợp lệ, `aud=billing-api`. | `401`. |
| ID token thay access token | ID token có audience là OAuth Client. | RS từ chối vì sai token profile/audience. |
| Tenant chéo | Token đúng audience nhưng tài nguyên tenant khác. | Từ chối theo ràng buộc tenant. |
| Gateway định tuyến nhầm | Token Tasks gửi vào `/billing/**`. | Bị chặn bởi policy audience của route Billing. |
| Token exchange | Token gốc dành cho Tasks; token mới do AS cấp dành Billing. | Billing chỉ chấp nhận token mới đúng aud/scope và policy. |

**Kiểm thử giới hạn thời gian:** với token có `exp` đã gần tới hạn, không để cache introspection vượt thời điểm hết hạn. Với yêu cầu thu hồi nhanh, đo từ lúc AS cập nhật đến lúc mọi RS từ chối token, tính cả cache và propagation delay.

## 16. Quan sát vận hành và khả năng chịu lỗi

Nên theo dõi:

- Tỷ lệ `401` do **audience mismatch**, **issuer mismatch**, **token inactive/expired** (nhãn nội bộ), phân biệt với `403` do scope hoặc quyền nghiệp vụ.
- Tỷ lệ introspection cache hit/miss; p95/p99 độ trễ của introspection và API.
- Số phản hồi `active=true` nhưng **thiếu `aud`** khi RS bắt buộc có audience, để phát hiện sai hợp đồng AS.
- Tỷ lệ các Client còn dùng token legacy, số lần token dành cho API khác được thử ở RS này.
- Số request bị từ chối tại gateway và service, tránh double counting khi phân tích.
- Sự cố AS introspection (timeout, 5xx, TLS, sai credential) và mức ảnh hưởng đến RS.
- Tỷ lệ thu hồi token bị RS phát hiện trong thời gian cam kết, bao gồm các node/region khác nhau.

**Log an toàn:** ghi mã lỗi đã chuẩn hóa, tên policy/route và request ID; có thể dùng định danh Client/tenant được phép, nhưng không ghi raw Bearer token, Authorization header, refresh token, JWT payload hay credential của RS. Nếu cần tương quan, dùng digest có khóa và giới hạn truy cập, tránh token lộ qua cache key hay metric label.

**Fail closed:** khi RS không có kết quả introspection đáng tin cậy, không chấp nhận yêu cầu chỉ vì AS tạm không khả dụng. Dùng timeout rõ ràng, retry giới hạn, circuit breaker và cache ngắn nếu chính sách cho phép. Không biến lỗi hạ tầng thành `active=true` hay suy đoán audience khi metadata chưa có.

## 17. Case study: kiểm tra audience cho Tasks API và Billing API

### 17.1. Cấu hình và tình huống

Một sản phẩm có hai API và một AS:

```text
Authorization Server: https://auth.example.com
Tasks Resource Server: https://tasks-api.example.com
Billing Resource Server: https://billing-api.example.com

Client: portal-web
Tasks scope: tasks:read
Billing scope: billing:read
```

AS cấp **opaque access token** cho portal-web với `aud=https://tasks-api.example.com` và `scope=tasks:read`. Client dùng token này gọi Tasks API; RS introspect và kiểm tra thành công.

Sau đó, Client vô tình tái sử dụng cùng token khi gọi `GET https://billing-api.example.com/invoices`. Billing API introspect có thể nhận `active=true` vì token vẫn còn sống, nhưng phải từ chối vì **`aud` không chứa Billing API**. Nếu Billing API chỉ kiểm tra `active=true`, đây là lỗ hổng chấp nhận token ngoài phạm vi.

### 17.2. Thiết kế xử lý

1. AS cấu hình `portal-web` chỉ được xin scope/resource đã đăng ký, giới hạn audience của từng access token.
2. Tasks API cấu hình expected audience là `https://tasks-api.example.com`, Billing API cấu hình expected audience là `https://billing-api.example.com`.
3. Mỗi RS gọi introspection đã xác thực hoặc dùng cache còn hiệu lực, nhận `active` và metadata được AS xác nhận.
4. Mỗi RS kiểm tra **audience trước khi áp dụng scope và quyền nghiệp vụ**; không nhận token thiếu metadata audience bắt buộc.
5. Nếu Client cần truy cập Billing API, Client phải xin token dành cho Billing API qua luồng OAuth được hỗ trợ, hoặc qua token exchange/authorization thích hợp nếu AS cho phép.
6. Thử cả token sai issuer, sai aud, scope thiếu, token hết hạn, AS timeout và trường hợp cache chia sẻ để khẳng định hành vi nhất quán.

### 17.3. Kết quả mong đợi

| Request | Token | Kết quả |
|---|---|---|
| `GET /tasks` tại Tasks API | `aud=tasks-api`, `scope=tasks:read`, active | Có thể `200` nếu quyền trên task đạt. |
| `GET /invoices` tại Billing API | `aud=tasks-api`, `scope=tasks:read`, active | `401 invalid_token` vì sai audience. |
| `GET /invoices` tại Billing API | `aud=billing-api`, `scope=billing:read`, active | Có thể `200` nếu quyền hóa đơn đạt. |
| `POST /tasks` tại Tasks API | `aud=tasks-api`, chỉ `scope=tasks:read` | `403 insufficient_scope` khi API yêu cầu `tasks:write`. |
| `GET /tasks` tại Tasks API | Không introspect được và cache miss | Fail closed, trả lỗi dịch vụ phù hợp. |

## 18. Câu hỏi tự kiểm tra

**1.** AS trả `active=true` và `scope=tasks:read`, nhưng `aud=https://billing-api.example.com`. Tasks API có được nhận token không?  
**Trả lời:** Không. Token còn hiệu lực chưa chứng minh nó được cấp cho Tasks API.

**2.** Introspection không trả `aud`, nhưng Client gửi thêm `X-Audience: tasks-api`. RS có thể dùng header này để cho qua không?  
**Trả lời:** Không. Audience phải đến từ AS/nguồn xác minh đáng tin hoặc hợp đồng ủy quyền tương đương, không lấy từ một header Client tự khai.

**3.** JWT có `aud=tasks-api`, nhưng chưa được xác minh chữ ký. Có thể kiểm audience rồi cho API trả dữ liệu không?  
**Trả lời:** Không. Payload JWT chưa xác minh là dữ liệu không đáng tin cậy. Phải kiểm chữ ký, issuer, type/profile, expiration và audience trước khi xét quyền.

**4.** Một token có hai audience Tasks API và Reports API. Tasks API có nên tự động cho qua không?  
**Trả lời:** Chỉ khi AS đã cấp token hợp lệ và **policy Tasks API cho phép multi-audience**, một phần tử khớp expected audience, đồng thời scope và quyền nghiệp vụ đều đạt.

**5.** Gateway xác minh token `aud=tasks-api` ở route `/tasks`. Khi route sang Billing API, Billing API có thể tin token đó vì Gateway đã xác minh chưa?  
**Trả lời:** Không. Gateway và service phải áp dụng audience đúng cho tài nguyên đích; sự kiện xác minh một token cho Tasks API không tạo ra quyền dùng ở Billing API.

**6.** RS cache metadata introspection và AS đã thu hồi token. Kiểm audience có giúp RS phát hiện ngay revocation không?  
**Trả lời:** Không. Audience kiểm tra đích sử dụng token; revocation phụ thuộc trạng thái AS và độ tươi của cache. Cần TTL/invalidation và chính sách fail closed phù hợp.

## 19. Tài liệu chuẩn tham khảo

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): mô hình Client, AS, RS và access token.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): cách gửi Bearer token và lỗi `invalid_token`/`insufficient_scope`.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): xác minh opaque token, `active`, `aud`, `scope` và metadata liên quan.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): tham số `resource` và giới hạn token tới tài nguyên đích.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): các ràng buộc khi dùng JWT access token và kiểm tra `aud`.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): kiểm JWT an toàn, chống nhầm profile/thuật toán.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): nhận token có audience phù hợp cho downstream service khi AS hỗ trợ.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): thu hồi token và tác động của trạng thái token.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): giảm nguy cơ bearer token bị sử dụng ngoài dự kiến, bảo vệ luồng OAuth.

**Điểm cần nhớ:** **Issuer** cho biết ai cấp token; **audience** cho biết API nào có thể nhận token; **scope** cho biết những hành động nào được ủy quyền; và **quyền nghiệp vụ** giới hạn tài nguyên cụ thể. Với opaque token, RS lấy audience từ introspection đáng tin và so khớp với cấu hình của chính API. Với JWT, RS chỉ tin audience sau khi đã xác minh mật mã và profile. Bất kỳ token nào sai audience, dù `active=true` hay chữ ký hợp lệ, đều phải bị từ chối ở API đó.
