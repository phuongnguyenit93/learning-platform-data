# Xác minh audience của access token trong OAuth 2.0

## 1. Audience validation là gì và vì sao bắt buộc?

**Audience validation** là bước **Resource Server (RS)** xác nhận access token mà Client trình tới **thực sự được cấp cho tài nguyên/API hiện tại**. Trong các token hoặc kết quả introspection có trường `aud`, trường đó biểu diễn audience được chỉ định. RS so sánh audience đã được xác minh với **expected audience** lấy từ cấu hình tin cậy của chính RS, không lấy từ lời khai của người gửi request.

Giả sử hệ thống có ba dịch vụ:

- `https://tasks-api.example.com` — quản lý công việc.
- `https://billing-api.example.com` — hóa đơn.
- `https://auth.example.com` — Authorization Server (AS).

AS cấp access token cho một Client để đọc công việc. Token có metadata `aud=https://tasks-api.example.com` và `scope=tasks:read`. Nếu Client hoặc người đánh cắp token đưa nó đến Billing API, **Billing API phải từ chối**, dù token chưa hết hạn, chưa bị thu hồi và do cùng AS phát hành.

Lý do: token hợp lệ **ở một tài nguyên** không có nghĩa hợp lệ **ở mọi tài nguyên**. Bỏ kiểm tra audience tạo nguy cơ **token substitution** (dùng token của dịch vụ này thay bằng chứng ủy quyền cho dịch vụ khác) và **confused deputy** (dịch vụ dùng quyền của mình để phục vụ một yêu cầu không được ủy quyền đúng đích).

Trong module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**, phần đặc biệt quan trọng là **opaque access token**. Chuỗi opaque không có cấu trúc mà RS nên tự giải mã để tìm `aud`. RS thường gọi **token introspection** theo RFC 7662, nhận metadata từ AS đáng tin và kiểm tra audience cùng **scope, thời hạn, trạng thái thu hồi và quyền nghiệp vụ**.

> **Quy tắc cốt lõi:** **Issuer** trả lời “ai cấp token?”, **audience** trả lời “token được cấp cho API nào?”, **scope** trả lời “Client được ủy quyền làm loại thao tác nào?”. Cả ba điều kiện phải được đánh giá riêng; một điều kiện đạt không bù cho điều kiện khác sai.

## 2. Audience trong mô hình AS, Client, RS

Các thành phần OAuth 2.0 có trách nhiệm khác nhau:

| Thành phần | Trách nhiệm đối với audience |
|---|---|
| **Client** | Xin access token cho tài nguyên mà ứng dụng thực sự cần, theo cơ chế AS hỗ trợ. Không được tự tuyên bố token đang có dùng được ở một API khác. |
| **Authorization Server** | Kiểm Client/grant/chính sách và xác định audience được phê duyệt khi phát token. Quản lý metadata liên kết với token và công bố nó theo cơ chế xác minh. |
| **Resource Server** | Giữ danh sách **expected audience đáng tin cậy** cho tài nguyên mình bảo vệ và đối chiếu token/metadata đã xác minh. |
| **API Gateway/BFF** | Nếu xác minh ở biên, phải chọn expected audience theo **route/resource đích**; không dùng một cờ “token hợp lệ” chung cho mọi backend. |
| **Downstream service** | Chỉ chấp nhận access token được cấp cho chính nó, hoặc một hợp đồng token delegation được thiết kế và xác minh rõ ràng. |

### 2.1. Khác nhau giữa access token và ID token

Trong OpenID Connect (OIDC), **ID token** thường có audience là **OAuth Client ID** vì nó phục vụ Client xác minh sự kiện đăng nhập. **Access token** phục vụ API/Resource Server. Cả hai có thể là JWT, nhưng mục đích và cách xác minh khác nhau.

Ví dụ ID token có `aud=tasks-web` dành cho Client `tasks-web` **không** phải chứng cứ được phép gọi `tasks-api`. API phải kiểm **token type/profile** và expected audience của **access token**, không chấp nhận ID token chỉ vì chữ ký đúng hoặc có `sub`.

### 2.2. Audience không thay thế quyền trên đối tượng

Token đúng `aud=tasks-api` và `scope=tasks:read` chỉ có thể đáp ứng hai điều kiện:

1. Token hướng tới Tasks API.
2. Token có phạm vi ủy quyền loại hành động “đọc công việc”.

RS còn phải xét subject/service có quyền đọc **task cụ thể**, dự án và tenant không. Nếu người dùng không thuộc dự án của `task-42`, request vẫn bị từ chối, kể cả audience và scope đều đúng.

## 3. Audience lấy từ đâu? Hiểu đúng ranh giới tiêu chuẩn

OAuth 2.0 cốt lõi (RFC 6749) mô tả vai trò và cách dùng access token, nhưng **không yêu cầu tất cả định dạng access token đều có một field `aud` đọc được theo cùng cách**. AS và RS cần thống nhất:

- Audience nào đại diện cho mỗi tài nguyên logic?
- Client xin tài nguyên đích thế nào?
- AS có cho phép Client đó xin token cho audience đó không?
- Audience được biểu diễn trong **introspection response**, JWT claim, hoặc cơ chế đáng tin tương đương ra sao?
- RS xử lý token thiếu audience, sai kiểu hoặc multi-audience thế nào?

### 3.1. RFC 8707: Resource Indicators

**RFC 8707 — Resource Indicators for OAuth 2.0** cho phép Client gửi tham số `resource` trong các luồng hỗ trợ để chỉ định tài nguyên mà Client muốn truy cập.

Ví dụ minh họa:

```http
GET /oauth2/authorize?response_type=code&client_id=tasks-web&redirect_uri=https%3A%2F%2Fapp.example.com%2Fcallback&scope=tasks%3Aread&resource=https%3A%2F%2Ftasks-api.example.com&state=s_example&code_challenge=challenge_example&code_challenge_method=S256 HTTP/1.1
Host: auth.example.com
```

`state` và `code_challenge` trong ví dụ là **placeholder**, không phải giá trị hợp lệ cho môi trường thật. Authorization Code + PKCE thực tế phải dùng `code_verifier` ngẫu nhiên thích hợp, tạo challenge `S256` và kiểm `state` đúng phiên. Tham số `resource` chỉ được dùng khi AS hỗ trợ mở rộng này.

**Resource Indicator là yêu cầu của Client, không phải quyết định ủy quyền.** AS phải kiểm Client đã đăng ký được phép xin tài nguyên đó, grant hợp lệ, user/service và scope phù hợp. AS có thể ánh xạ resource indicator sang audience nội bộ; đừng giả định mọi AS bắt buộc sao chép nguyên chuỗi `resource` thành `aud`.

### 3.2. Khi AS không hỗ trợ tham số `resource`

Một AS có thể xác định audience bằng cấu hình Client, registration, token endpoint riêng hoặc một cơ chế profile được tài liệu hóa. Khi đó vẫn phải tồn tại **hợp đồng ràng buộc tài nguyên đích đáng tin**.

Không được suy ra rằng thiếu `resource` nghĩa token được phép dùng ở **tất cả API**. Nếu AS không cung cấp thông tin để RS phân biệt token cho các API, đó là thiếu sót trong thiết kế tích hợp cần xử lý trước khi mở rộng trust boundary.

## 4. Cách định nghĩa expected audience cho Resource Server

**Expected audience** là một hoặc nhiều định danh **RS được cấu hình chấp nhận** sau khi đã xác minh token. Một hệ thống có thể dùng URL HTTPS như `https://tasks-api.example.com` hoặc một định danh logic khác, miễn AS/RS thống nhất chính xác ngữ nghĩa.

| Tài nguyên logic | Expected audience minh họa | Phạm vi bảo vệ |
|---|---|---|
| Tasks API | `https://tasks-api.example.com` | API quản lý công việc. |
| Billing API | `https://billing-api.example.com` | API hóa đơn và thanh toán. |
| Reports API | `https://reports-api.example.com` | API tạo và tải báo cáo. |
| Jobs API | `https://jobs-api.example.com` | API chạy công việc nền. |

Một token có `aud=https://tasks-api.example.com` không mặc nhiên được Reports API chấp nhận, dù Reports API có thể đọc dữ liệu Tasks qua một cơ chế cấp quyền riêng.

### 4.1. Phân biệt định danh logic với hostname thực tế

RS có thể nằm sau load balancer hoặc gateway, dùng host nội bộ `tasks-svc.cluster.local` và URL công khai `api.example.com/tasks`. **Expected audience không nhất thiết bằng hostname của request**; nó là định danh tài nguyên được AS và RS phê duyệt.

Sai lầm:

```text
expectedAudience = request.headers["Host"]
```

Client hoặc proxy không được cấu hình đúng có thể kiểm soát giá trị này. Nếu policy lấy trực tiếp từ header người gọi, người tấn công có thể khiến RS tự chọn một expected audience khác.

Cách an toàn hơn:

```text
route = trustedRouter.resolve(request)
expectedAudience = deployedPolicy.audienceFor(route.resourceId)
assert expectedAudience is configured and approved
```

Nếu hệ thống có nhiều host/tenant, việc chọn route và tenant phải dựa vào **cấu hình/định danh tin cậy**, sau đó áp dụng expected audience tương ứng.

### 4.2. Cẩn thận với slash, path và alias

Các chuỗi sau **không tự nhiên tương đương** trong audience validation:

```text
https://tasks-api.example.com
https://tasks-api.example.com/
https://tasks-api.example.com/v1
https://tasks-api.example.com.evil.test
```

RS không nên tùy ý cắt path, bỏ dấu `/` cuối, đổi chữ hoa/chữ thường, so prefix hoặc so chuỗi con. Nếu tổ chức muốn chấp nhận nhiều tên audience trong migration, phải khai báo **allowlist alias cụ thể** và có thời hạn gỡ.

### 4.3. Audience không phải quyền “mọi API cùng domain”

Một gateway có thể công khai nhiều API dưới `https://api.example.com`. Việc mọi endpoint cùng hostname không có nghĩa mọi token có `aud=https://api.example.com` nên được chấp nhận ở tất cả service. Khi mức nhạy cảm khác nhau, nên phân tách audience theo **resource logic/trust boundary**, không đơn thuần theo topology triển khai.

## 5. Audience và scope phải được xét đồng thời

Audience nói **“ở đâu”**, scope nói **“được làm gì”**. Hai giá trị có thể trông cùng đúng về tên nhưng không đủ để xác định quyền:

| `aud` của token | `scope` của token | Request | Kết luận |
|---|---|---|---|
| Tasks API | `tasks:read` | `GET /tasks` tại Tasks API | Có thể được phép, sau khi kiểm hạn và quyền dữ liệu. |
| Billing API | `tasks:read` | `GET /tasks` tại Tasks API | **Từ chối sai audience**. |
| Tasks API | `tasks:read` | `POST /tasks` cần `tasks:create` | **Thiếu scope**. |
| Tasks API | `tasks:delete` | `DELETE /tasks/42` nhưng chủ thể không có quyền xóa task 42 | **Thiếu quyền nghiệp vụ**. |
| Tasks API | `tasks:read` | Token hết hạn hoặc `active=false` | **Token không được chấp nhận**. |

**Không dùng scope làm audience:** `scope=read` có thể tồn tại ở nhiều API. Nếu không ràng buộc tài nguyên, quyền đọc từ API ít nhạy cảm có thể bị dùng nhầm ở API chứa dữ liệu quan trọng.

**Không dùng audience làm scope:** token dành cho Tasks API không mặc nhiên có quyền đọc, sửa, xóa mọi task. RS phải có mapping từ hành động sang scope và kiểm phân quyền nghiệp vụ.

## 6. Xác minh audience của opaque access token bằng introspection

Đây là luồng trọng tâm của bài. **Opaque access token** được Client trình đến RS dưới dạng bearer; RS không cần đoán cấu trúc chuỗi token. Thay vào đó, RS gọi **introspection endpoint** của AS đáng tin theo RFC 7662.

### 6.1. Client gọi API

```http
GET /v1/tasks HTTP/1.1
Host: tasks-api.example.com
Authorization: Bearer opq_72R_example
```

Chuỗi `opq_72R_example` là giá trị minh họa. Nó không chứa thông tin audience mà RS được phép suy ra bằng cách cắt chuỗi. RS cần trích đúng một Bearer token theo profile hỗ trợ, giới hạn kích thước và không log token.

### 6.2. RS gọi AS

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <credentials-cua-resource-server>
Content-Type: application/x-www-form-urlencoded

token=opq_72R_example&token_type_hint=access_token
```

Đây là ví dụ **confidential RS** dùng thông tin xác thực riêng để introspect. Phương thức thật có thể là HTTP Basic, mTLS, private-key JWT hoặc cơ chế AS hỗ trợ. Mọi trao đổi phải được bảo vệ bằng TLS; `token_type_hint` chỉ là gợi ý, không chứng minh token thuộc loại access token.

### 6.3. AS trả metadata đã được phép tiết lộ

Ví dụ introspection response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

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

RS chỉ xem response này là **đầu vào xác minh**. Các bước kiểm tra tối thiểu theo hợp đồng:

1. Response đến từ **đúng endpoint AS đã cấu hình**, kết nối TLS được xác minh và RS được AS xác thực/ủy quyền.
2. Response HTTP thành công, JSON đúng schema; `active` phải là Boolean và bằng `true`.
3. Giá trị `aud` từ AS khớp **expected audience của Tasks API**.
4. Issuer/source metadata đáp ứng trust policy; nếu hợp đồng yêu cầu `iss` thì kiểm chính xác.
5. Token còn hạn, đúng token type/profile và không vi phạm ràng buộc sender nếu có.
6. `scope` đủ cho action, sau đó kiểm permission trên task/project/tenant.

**HTTP 200 không có nghĩa token active.** AS có thể trả `{"active":false}` trong một response introspection HTTP thành công. Khi đó RS từ chối token, không tiếp tục xét scope để tìm cách cho qua.

### 6.4. Audience có phải trường bắt buộc trong introspection?

Theo **RFC 7662**, trường **`active` là bắt buộc**; `aud`, `iss`, `scope`, `exp` và nhiều trường khác là metadata **tùy chọn ở cấp tiêu chuẩn**.

Tuy nhiên, nếu RS dựa vào `aud` để phân biệt tài nguyên đích thì **hợp đồng RS–AS phải yêu cầu thông tin audience đủ tin cậy**. Ví dụ AS trả:

```json
{
  "active": true,
  "scope": "tasks:read"
}
```

Nếu RS policy bắt buộc `aud`, response này **không đủ điều kiện xác minh**. RS không được tự gán `aud=tasks-api` chỉ vì URL request đang đi tới Tasks API, cũng không được hiểu thiếu `aud` là token dùng được mọi nơi.

Khi AS không hỗ trợ `aud`, cần sửa cấu hình/tích hợp hoặc dùng ràng buộc resource tương đương **được thiết kế có chứng cứ**. Không hạ bỏ audience validation chỉ vì tiện tích hợp.

### 6.5. Sơ đồ xác minh

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant AS as Authorization Server
    participant T as Tasks API
    C->>AS: Xin token cho tasks-api với tasks:read
    AS->>AS: Kiểm client/grant/resource/scope
    AS-->>C: Opaque access token
    C->>T: GET /tasks + Bearer token
    T->>AS: POST introspect (RS tự xác thực)
    AS-->>T: active=true, aud=tasks-api, scope=tasks:read
    T->>T: So expected audience và điều kiện token
    T->>T: Kiểm scope và quyền trên dữ liệu
    T-->>C: 200 nếu đủ quyền; ngược lại trả lỗi phù hợp
```

## 7. Kiểm đúng kiểu dữ liệu và dạng của `aud`

RFC 7662 cho phép `aud` thể hiện dưới dạng chuỗi hoặc danh sách chuỗi theo metadata/profile. JWT `aud` cũng có ngữ nghĩa audience và có thể là string hoặc mảng string. **RS cần định nghĩa rõ những dạng mình chấp nhận**, không ép kiểu tùy tiện.

### 7.1. `aud` là chuỗi

```json
{
  "active": true,
  "aud": "https://tasks-api.example.com"
}
```

Nếu expected audience là `https://tasks-api.example.com`, RS có thể đánh giá điều kiện audience đạt sau khi metadata được xác minh.

### 7.2. `aud` là mảng chuỗi

```json
{
  "active": true,
  "aud": [
    "https://tasks-api.example.com",
    "https://reports-api.example.com"
  ]
}
```

Hai chính sách có thể tồn tại:

- **Cho phép multi-audience:** token đạt điều kiện audience khi chứa định danh của RS trong tập audience được AS cấp, với các ràng buộc bổ sung nếu có.
- **Yêu cầu single-audience:** RS chỉ nhận token dành riêng cho một audience và từ chối token đa audience, kể cả khi có tên RS trong mảng.

Không có nghĩa mọi RS bắt buộc nhận multi-audience token. Chọn chính sách phải dựa trên kiến trúc trust boundary, phạm vi token có thể bị dùng lại và quy ước AS/RS.

### 7.3. Dữ liệu thiếu hoặc sai kiểu

Các giá trị sau không phải metadata audience hợp lệ cho một RS yêu cầu `aud` theo hợp đồng string/array string:

```json
{"active": true, "aud": null}
```

```json
{"active": true, "aud": {"service": "tasks-api"}}
```

```json
{"active": true, "aud": [42, "https://tasks-api.example.com"]}
```

Không ép number thành string, không bỏ qua thành phần sai kiểu trong một danh sách để “cho qua”, không coi `null` tương đương audience bất kỳ. **Fail closed** và ghi nhận sai schema/tích hợp phù hợp.

### 7.4. Bảng exact matching

| Audience token | Expected audience của Tasks API | Kết quả |
|---|---|---|
| `https://tasks-api.example.com` | `https://tasks-api.example.com` | Khớp. |
| `https://tasks-api.example.com/` | `https://tasks-api.example.com` | Không tự khớp. Chỉ nhận nếu alias được khai báo. |
| `https://tasks-api.example.com/v2` | `https://tasks-api.example.com` | Không tự khớp. |
| `https://tasks-api.example.com.evil.test` | `https://tasks-api.example.com` | Không khớp, dù có chứa prefix giống nhau. |
| `https://billing-api.example.com` | `https://tasks-api.example.com` | Không khớp. |
| Không có `aud` | `https://tasks-api.example.com` | Không đạt nếu `aud` bắt buộc. |

Sử dụng hàm so sánh string/identifier chính xác theo contract; nếu cần canonicalization của URI, AS và RS phải thống nhất **cùng thuật toán và allowlist**, không để Client tự định nghĩa.

## 8. Thuật toán kiểm audience ở RS

Một bộ kiểm tra audience nên nhận **metadata đã xác minh**, không nhận header tự khai của Client:

```text
function audienceMatches(verifiedAud, expectedAudiences, policy):
    if expectedAudiences is empty:
        return false    // Cấu hình lỗi, không bật allow-all

    if verifiedAud is a nonempty string:
        tokenAudiences = [verifiedAud]
    else if verifiedAud is a nonempty array of nonempty strings:
        tokenAudiences = verifiedAud
    else:
        return false

    if policy.singleAudienceOnly and length(tokenAudiences) != 1:
        return false

    for audience in tokenAudiences:
        if audience exactly equals a registered expected audience:
            return true

    return false
```

**Không so bằng substring:**

```javascript
// SAI: có thể cho phép audience gần giống, giả mạo prefix.
const ok = tokenAudience.includes("https://tasks-api.example.com");

// ĐÚNG VỀ NGUYÊN TẮC: so định danh chính xác sau khi xác minh metadata.
const okExact = tokenAudience === "https://tasks-api.example.com";
```

Ví dụ code chỉ nói về **so khớp audience**, chưa phải validator OAuth đầy đủ. Trong hệ thống production, phải kết hợp issuer/source trust, token type, expiration, scope và quyền dữ liệu.

### 8.1. Pseudocode validation đầu-cuối với opaque token

```text
function validateApiRequest(request, resourceConfig):
    bearer = extractSingleBearerToken(request)
    if bearer is missing or malformed:
        return REJECTED_401

    result = getFreshVerifiedIntrospectionOrCallAS(
        bearer,
        resourceConfig.trustedAs,
        resourceConfig.introspectionClient
    )

    if result has timeout/TLS/HTTP/authentication/schema error:
        return INDETERMINATE_503   // Fail closed, không cho phép

    if result.active != true:
        return REJECTED_401

    if not trustedIssuerAndProfilePass(result, resourceConfig):
        return REJECTED_401

    if not audienceMatches(
        result.aud,
        resourceConfig.expectedAudiences,
        resourceConfig.audiencePolicy
    ):
        return REJECTED_401

    if not tokenTimeAndBindingChecksPass(result, resourceConfig):
        return REJECTED_401

    if not exactRequiredScopesSatisfied(result.scope, request.operation):
        return INSUFFICIENT_SCOPE_403

    if not objectAndTenantPolicyAllows(result, request.resource):
        return RESOURCE_DENIED_403_OR_404

    return PERMIT
```

Pseudocode là **thiết kế khái niệm**. Tùy AS, `iss` có thể vắng mặt trong introspection; khi RS yêu cầu phải có `iss` thì thiếu trường là lỗi. Nếu hợp đồng dùng endpoint đã xác thực để ràng buộc AS thay cho `iss` trong response, nguồn đó phải được chọn tin cậy trước và cách binding phải rõ ràng. **Không** suy issuer bằng cách phân tích chuỗi opaque.

### 8.2. Chính sách lỗi khi audience sai

Một token được cấp cho API khác là **không hợp lệ tại RS hiện tại**. Thông thường, API trả **`401 Unauthorized`** với Bearer error `invalid_token` theo RFC 6750 nếu phù hợp.

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="invalid_token"
Cache-Control: no-store
```

Khác với token đúng issuer/audience/thời hạn nhưng **thiếu scope cho thao tác**, thường trả `403 Forbidden` và có thể `insufficient_scope`. Không công khai chi tiết audience thực của token trong thông báo cho bên không được phép.

## 9. Xác minh `aud` trong JWT access token

Một AS có thể phát **JWT access token**, ví dụ theo **RFC 9068**. Khi đó audience được biểu diễn trong claim `aud` của JWT. Tuy nhiên **đọc được JWT payload không phải bằng chứng đáng tin**.

### 9.1. Các bước xác minh bắt buộc

1. RS biết trước **issuer tin cậy**, JWT access token profile và **expected audience** qua cấu hình.
2. Giới hạn kích thước/định dạng JWT được chấp nhận. Kiểm token type/profile, không nhận nhầm ID token.
3. Chỉ dùng thuật toán xác minh nằm trong **allowlist** và khóa thuộc JWKS/nguồn đáng tin của issuer đã cấu hình.
4. **Xác minh chữ ký trước khi tin claims**; không tin thuật toán hoặc URL khóa do token tự chỉ định tùy ý.
5. Kiểm `iss`, `aud`, `exp`, `nbf` nếu có, token type và các claims bắt buộc của profile.
6. Kiểm `scope`/permissions của thao tác và quyền trên tài nguyên cụ thể.
7. Nếu token bị ràng buộc người gửi (mTLS/DPoP), kiểm chứng cứ sở hữu khóa/chứng chỉ theo profile.

Ví dụ payload minh họa **chưa được ký, không phải access token hợp lệ**:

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

JWT có `aud` đúng nhưng chữ ký sai **phải bị từ chối**. JWT ký đúng nhưng `aud` là Billing API cũng **phải bị Tasks API từ chối**.

### 9.2. `kid`, JWKS và issuer confusion

Trường `kid` trong JWT header dùng để **chọn khóa** trong tập khóa đã được xác nhận nguồn. Không được tải một JWKS tùy ý từ URL do token cấp hoặc chấp nhận khóa của issuer A để kiểm token issuer B.

Nếu có nhiều issuer, mỗi issuer có **trust configuration và key set riêng**, cùng chính sách ràng buộc issuer/audience. Một token có audience giống API nhưng từ issuer chưa được phê duyệt vẫn không được chấp nhận.

### 9.3. Opaque và JWT khác nhau ở đâu?

| Khía cạnh | Opaque + introspection | JWT xác minh cục bộ |
|---|---|---|
| Nguồn audience | Metadata AS trả qua introspection được xác thực hoặc cache đáng tin. | Claim `aud` từ JWT **đã xác minh chữ ký/profile**. |
| Kiểm soát trạng thái | AS có thể cập nhật `active`; cache RS ảnh hưởng độ tươi. | Chữ ký/claims không tự đổi khi AS thu hồi; cần trạng thái bổ sung để revoke sớm. |
| Phụ thuộc AS lúc xử lý | Có thể cần round trip introspection, trừ khi cache hợp lệ. | Có thể xác minh offline bằng khóa tin cậy đang còn hiệu lực. |
| Kiểm scope/permission | Vẫn bắt buộc. | Vẫn bắt buộc. |
| Token dành cho API khác | Từ chối. | Từ chối. |

**Không fallback nới lỏng:** khi JWT validation thất bại vì chữ ký/audience, đừng tự chuyển sang nhánh opaque introspection chỉ để tìm một đường cho qua. Nếu hệ thống thật sự hỗ trợ introspection cho JWT, đó phải là **profile xác minh rõ ràng, có cùng các ràng buộc bảo mật**, không phải đường vòng bỏ kiểm chữ ký.

## 10. Multi-audience token: lợi ích và rủi ro

Một access token có nhiều audience có thể dùng được ở nhiều RS theo chính sách. Việc này đôi khi hợp lý cho nhóm API cùng trust boundary, nhưng **làm tăng phạm vi sử dụng token nếu bị lộ**.

### 10.1. Những câu hỏi phải trả lời

- AS có phê duyệt **từng resource** trong mảng audience cho Client/grant không?
- Các API có chung chuẩn xác minh, mức độ nhạy cảm và chính sách revocation không?
- Scope mang tên `read` ở hai API có cùng ngữ nghĩa không?
- Có một backend ít tin cậy hơn có thể nhận token và dùng nó gọi API nhạy cảm hơn không?
- Có thể tách thành **token riêng cho mỗi audience** để giảm bán kính ảnh hưởng không?

Không nên coi token multi-audience là mặc định tiện lợi. Khi hai RS có yêu cầu bảo mật khác nhau, **một token dành riêng cho từng tài nguyên** thường cho mô hình phân quyền dễ kiểm soát hơn.

### 10.2. Policy hạn chế multi-audience

Một API nhạy cảm có thể yêu cầu:

```yaml
# Cấu hình RS minh họa, không phải YAML chuẩn của OAuth
audiencePolicy:
  expected: https://payments-api.example.com
  requireAudience: true
  allowMultipleAudiences: false
```

Nếu AS phát `aud=[payments-api,reports-api]`, RS sẽ từ chối ngay cả khi có Payments API trong danh sách. Đây là một **chính sách nội bộ**, cần thống nhất với AS/Client trước rollout.

### 10.3. Không dùng tập audience như một danh sách scope

Mảng `aud` không cho phép suy “token có quyền làm mọi việc tại mỗi API”. Mỗi RS vẫn phải kiểm `scope` và permission của request. Nhiều audience **không** đồng nghĩa nhiều quyền.

## 11. Gọi downstream API: tại sao không chuyển nguyên token?

Tình huống: Client gọi Tasks API với access token dành cho Tasks API, nhưng Tasks API cần gọi Billing API để lấy trạng thái thanh toán.

**Sai về nguyên tắc audience:**

```text
Client --token aud=tasks-api--> Tasks API
Tasks API --cùng token aud=tasks-api--> Billing API
Billing API chấp nhận vì "đã có bearer token"
```

Billing API không nên tin token mà AS chỉ dành cho Tasks API.

### 11.1. Hai mô hình đúng hơn

**Mô hình A — Client Credentials:** Tasks API dùng danh tính service của mình để xin token dành cho Billing API, với scope phù hợp. Cách này biểu diễn **quyền của Tasks service**, không tự động đại diện người dùng.

**Mô hình B — Token Exchange:** khi cần duy trì ngữ cảnh đại diện người dùng hoặc delegation, AS có thể hỗ trợ **OAuth 2.0 Token Exchange (RFC 8693)**. Tasks API trình bằng chứng phù hợp cho AS; AS kiểm chính sách và phát **token mới** với audience Billing API và scope được phê duyệt.

```mermaid
sequenceDiagram
    participant C as Client
    participant T as Tasks API
    participant AS as Authorization Server
    participant B as Billing API
    C->>T: Token aud=tasks-api
    T->>T: Kiểm đúng audience/tasks scope
    T->>AS: Xin token exchange cho billing-api nếu được phép
    AS->>AS: Kiểm grant, client, delegation và resource
    AS-->>T: Token mới aud=billing-api, scope được cấp
    T->>B: Gửi token dành cho billing-api
    B->>B: Kiểm issuer, audience, scope và quyền
    B-->>T: Kết quả khi đủ quyền
```

Token Exchange **không tự động nâng quyền**. AS có thể từ chối hoặc giảm scope; Billing API tiếp tục xác minh token mới. Không cho downstream tự thay audience bằng cách sửa chuỗi opaque hoặc claim JWT.

### 11.2. API Gateway không phải ngoại lệ

Nếu Gateway kiểm token trước khi chuyển tới microservice, nó phải áp dụng **audience của route đích**. Đã xác minh token dành cho `/tasks/**` không cho phép chuyển nó tới `/billing/**`.

Gateway có thể truyền **verified security context** cho service sau gateway nếu kênh giữa các service được bảo vệ và Client không thể giả mạo header. Nếu không có một ranh giới tin cậy đã được chứng minh, từng RS nên tự xác minh token theo chính sách riêng.

## 12. Xác minh audience khi có nhiều issuer và tenant

Một RS phục vụ nhiều tổ chức có thể nhận token từ nhiều AS hoặc nhiều realm. Ví dụ:

```text
Issuer cho tenant A: https://auth-a.example.com
Issuer cho tenant B: https://auth-b.example.com

Resource audience chung: https://tasks-api.example.com
```

Dù hai issuer phát token cùng `aud=tasks-api` và `scope=tasks:read`, chúng không tự thay thế được cho nhau. RS cần xét **cặp miền tin cậy issuer–audience**, cộng tenant binding.

### 12.1. Chọn đúng trust policy

- Danh sách issuer được phê duyệt phải đến từ cấu hình của RS, không lấy từ `iss` chưa xác minh để tự động tin một issuer mới.
- Nếu introspection endpoint được chọn theo tenant, tenant phải được xác định bằng một cơ chế định tuyến/xác thực đáng tin. Không dùng duy nhất `X-Tenant-ID` do Client tự khai.
- Nếu RS dùng JWT, khóa của issuer A không được dùng như khóa issuer B.
- Nếu cache được dùng chung, cần **phân vùng theo AS/issuer và introspection visibility context**, không chỉ theo scope/audience.

Một token đúng issuer, audience và scope vẫn phải qua **kiểm tra membership/ownership ở tenant cụ thể**. Audience có thể đại diện cho API logic chung nhưng không chứng minh người dùng được truy cập dữ liệu mọi tenant.

### 12.2. Lỗi “issuer mix-up” nguy hiểm

Ví dụ RS có hai trust configurations nhưng lấy một JWT chưa xác minh, đọc `iss` rồi tải JWKS từ URL tùy ý. Kẻ tấn công có thể đưa token tự ký với issuer giả.

**Cách đúng:** chỉ cho phép issuer từ danh sách tin cậy được cấu hình trước; xác minh token bằng khóa của đúng issuer được phê duyệt; sau đó so khớp audience và tenant. Với opaque token, không tự đoán issuer từ các ký tự token.

## 13. Token introspection caching có thể ảnh hưởng gì đến audience?

Cache giúp giảm latency nhưng không được phá vỡ ranh giới audience. Một RS có thể cache metadata `active=true`, `aud` và `scope` sau khi introspect; **mỗi request** vẫn phải so khớp audience với API hiện tại.

### 13.1. Sai lầm: cache kết luận chung

```text
cache[rawToken] = { allowed: true }
```

Nếu cache đó được chia sẻ giữa Tasks API và Billing API, Billing API có thể nhìn thấy `allowed=true` và bỏ qua audience. Đây là lỗi **lẫn quyết định authorization**.

### 13.2. Cache metadata đáng tin, kiểm policy theo request

```text
cache_key:
    secure_digest(token)
    + trusted_AS_partition
    + introspection_client_visibility_context

cache_value:
    active
    verified_issuer_if_provided
    verified_audience_set
    verified_scope_set
    expiration_if_provided
    fetched_at
    valid_until

on_every_api_request:
    require cache entry fresh
    require expected audience for current API
    require required scope for operation
    require permission on requested object/tenant
```

Nếu introspection client của RS A được AS trả metadata khác RS B, cache phải **tách theo quyền truy vấn** để không tiết lộ hoặc tái sử dụng thông tin sai ngữ cảnh. Không đưa raw bearer token vào metric label, log hoặc key hiển thị công khai.

### 13.3. TTL giới hạn theo thời hạn token

Khi `exp` có mặt và đáng tin, TTL cache dương có thể được giới hạn:

```text
positive_cache_ttl = max(
    0,
    min(policy_max_cache_ttl, exp - now - safety_margin)
)
```

`now` và `exp` cần cùng đơn vị (thường Unix epoch **giây**). Nếu response không có `exp` và hợp đồng vẫn cho phép `active`, RS phải đặt TTL riêng **thận trọng, không vô hạn**.

### 13.4. Metadata audience có thay đổi khi revoke không?

AS có thể thu hồi token, đổi metadata theo chính sách hoặc thu hồi grant. Khi RS vẫn giữ cache `active=true` với audience cũ, nó có thể tiếp tục coi token hợp lệ đến khi cache hết hạn hoặc bị invalidated.

**Audience matching không tự phát hiện revocation.** Phải kết hợp thông tin `active` mới, TTL, sự kiện invalidation đáng tin và chiến lược chống race trong cache.

## 14. Revocation, độ tươi và giới hạn thời gian

Khi người dùng logout hoặc Client bị vô hiệu hóa, AS có thể thu hồi access token. Nếu RS introspect lại sau khi revoke, AS có thể trả `active=false`. Nhưng một RS đang có cache dương từ trước có thể chấp nhận token thêm một khoảng.

Ví dụ:

```text
10:00:00  RS introspect -> active=true, aud=tasks-api
10:00:00  Cache metadata trong tối đa 20 giây
10:00:05  AS revoke token
10:00:08  RS nhận request mới, cache còn hiệu lực theo policy
10:00:20  Cache hết hạn, introspection mới -> active=false
```

Đây là **độ trễ phát hiện thu hồi**. Nếu sản phẩm cam kết chặn token trong tối đa 5 giây sau khi AS xác nhận revocation, cache TTL 20 giây không có invalidation được bảo đảm **không đạt**.

**Một request đang chạy** sau khi xác minh thành công cũng không tự bị hủy khi AS revoke. Với thao tác nhạy cảm hoặc transaction dài, RS có thể cần kiểm tra quyền lại gần thời điểm commit.

### 14.1. JWT offline có gì khác?

JWT access token được ký có `aud` và `exp` cố định trong claims đã phát. Nếu RS chỉ xác minh chữ ký offline, AS thu hồi token **không tự thay đổi** chữ ký/expiration của token đó. Muốn phản ánh revoke nhanh hơn hạn JWT, cần một nguồn trạng thái bổ sung hoặc access token lifetime ngắn theo mục tiêu an toàn.

### 14.2. Khi metadata thiếu audience ở hệ thống cũ

Không được bỏ qua audience validation vô thời hạn để hỗ trợ token cũ. Cần một **lộ trình migration** có ràng buộc: phát token mới với audience rõ; cập nhật introspection/JWT contract; triển khai RS strict validation; giới hạn thời gian tương thích theo lifetime token và grant. Chi tiết rollout ở mục 17.

## 15. Xử lý lỗi đúng: token sai, thiếu quyền, hay không xác minh được?

Một hệ thống an toàn phân biệt **token không được chấp nhận** với **lỗi xác minh**:

| Tình huống | Kết luận | HTTP thường dùng |
|---|---|---|
| Token thiếu/không phải Bearer hợp lệ | Không có bằng chứng truy cập. | `401 Unauthorized`. |
| Introspection `active=false` | Token không được AS chấp nhận. | `401 invalid_token`. |
| `active=true` nhưng audience sai | Token không hợp lệ tại RS này. | `401 invalid_token`. |
| JWT chữ ký sai, issuer lạ, sai audience | Không đáp ứng xác minh token. | `401 invalid_token`. |
| Token đúng audience nhưng thiếu scope | Token hợp lệ cho RS nhưng không được ủy quyền hành động. | `403 insufficient_scope`. |
| Token đủ scope nhưng thiếu quyền đối tượng/tenant | Quyền nghiệp vụ không đạt. | `403` hoặc `404` theo policy tiết lộ. |
| Introspection timeout/`5xx`/TLS lỗi, cache miss | **Không xác minh được**. | Fail closed, lỗi dịch vụ như `503` khi phù hợp. |
| RS dùng credential sai khi gọi introspection | Lỗi cấu hình/xác thực RS với AS. | Không cho request qua; cảnh báo vận hành. |
| HTTP 200 nhưng JSON sai schema, thiếu `active` | Không có response xác minh hợp lệ. | Fail closed, lỗi tích hợp phù hợp. |
| `active=true` nhưng thiếu `aud` bắt buộc | Không đáp ứng hợp đồng validation. | Từ chối; báo lỗi tích hợp thay vì mặc định mọi audience. |

Không biến timeout thành `active=true` chỉ để tăng availability. Cũng không suy diễn `active=false` khi thực ra AS chưa trả kết quả; như vậy che giấu sự cố hạ tầng và làm sai chỉ số `401`.

### 15.1. Phản hồi Bearer khi sai audience

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="invalid_token"
Cache-Control: no-store
```

### 15.2. Phản hồi khi scope không đủ

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope", scope="tasks:write"
Cache-Control: no-store
```

Header `scope` chỉ nên công bố nếu chính sách API cho phép; không tiết lộ metadata tài khoản/issuer/tenant nhạy cảm của token.

### 15.3. Khi AS tạm không khả dụng

```http
HTTP/1.1 503 Service Unavailable
Content-Type: application/json
Cache-Control: no-store

{
  "error": "authorization_verification_unavailable"
}
```

Đây là body lỗi **tùy biến của API**, không phải mẫu bắt buộc của OAuth. Nó cho phép Client phân biệt lỗi dịch vụ với việc token thực sự không được chấp nhận.

## 16. Cấu hình và thử nghiệm audience validation

Dưới đây là **policy nội bộ minh họa**, không phải schema chuẩn RFC:

```yaml
resourceServer:
  trustedAuthorizationServers:
    - issuer: https://auth.example.com
      introspectionEndpoint: https://auth.example.com/oauth2/introspect

  resourceId: tasks-service
  expectedAudiences:
    - https://tasks-api.example.com
  audienceMode: EXACT
  allowMultiAudience: false
  requireAudience: true

  routes:
    GET:/v1/tasks:
      requiredScopes: [tasks:read]
    POST:/v1/tasks:
      requiredScopes: [tasks:create]

  introspectionCache:
    maxPositiveTtlSeconds: 10
    failClosedOnCacheMissAndAsError: true
```

Khi triển khai, giữ credential introspection trong secret manager; không commit vào repo. Mọi route bảo vệ phải có policy; route mới chưa được ánh xạ nên **deny-by-default**, không tự mở cho public.

### 16.1. Ma trận kiểm thử audience

| Test | Input/điều kiện | Kết quả kỳ vọng |
|---|---|---|
| Audience đúng | Opaque token `active=true`, `aud=tasks-api`. | Điều kiện audience đạt, tiếp tục kiểm scope/quyền. |
| Token của Billing | `active=true`, `aud=billing-api` gửi tới Tasks. | `401`, không xử lý nghiệp vụ. |
| Audience thiếu | `active=true`, không có `aud` khi contract yêu cầu. | Từ chối, cảnh báo sai hợp đồng. |
| Audience null | `aud=null`. | Từ chối. |
| Audience object | `aud={"service":"tasks"}`. | Từ chối sai schema. |
| Audience dạng array đúng | Một phần tử khớp Tasks API; policy cho multi-audience. | Có thể đạt audience nếu điều kiện khác cũng đạt. |
| Multi-audience bị cấm | Audience mảng dù có Tasks API, policy yêu cầu single-audience. | Từ chối. |
| Audience mảng hỗn hợp kiểu | `aud=[42,"tasks-api"]`. | Từ chối, không ép kiểu. |
| Tấn công prefix | `aud=https://tasks-api.example.com.evil.test`. | Từ chối. |
| Dấu slash cuối | Token `aud=.../`, config không có slash. | Từ chối, trừ khi alias được phê duyệt. |
| Sai issuer | Token issuer khác dù có `aud=tasks-api`. | Từ chối. |
| Sai token type | ID token `aud=tasks-web` gửi RS. | Từ chối profile/type và audience. |
| Sai scope | Đúng audience nhưng thiếu `tasks:write` khi sửa task. | `403 insufficient_scope`. |
| Thiếu quyền dữ liệu | Audience/scope đúng, user không thuộc project. | Từ chối theo object/tenant policy. |
| Hết hạn | `exp` đã quá hạn hoặc `active=false`. | `401`. |
| Introspection không xác thực được | Credential RS sai, AS trả HTTP 401. | Fail closed, cảnh báo cấu hình; không suy token bị revoke. |
| AS timeout | Không có cache hợp lệ. | Fail closed, lỗi dịch vụ phù hợp. |
| Cache sai resource | Metadata cached token Tasks được dùng ở Billing. | Billing kiểm audience riêng và từ chối. |
| Cache sai tenant | Token issuer/tenant A sử dụng ở B. | Từ chối do trust/tenant binding. |
| AS revoke giữa TTL | Cache vẫn giữ `active=true` đến deadline. | Độ trễ từ chối không vượt SLO đã cam kết. |
| JWT giả chữ ký | Payload có `aud=tasks-api` nhưng signature sai. | Từ chối trước khi tin claims. |
| JWT ký đúng, sai audience | `aud=billing-api`, issuer tin cậy. | Từ chối ở Tasks API. |
| Gateway route mismatch | Token Tasks gọi `/billing/**`. | Gateway/backend phải chặn. |
| Token exchange | Tasks nhận token mới do AS phê duyệt cho Billing. | Billing chỉ chấp nhận token mới với `aud`/scope đúng. |

**Chú ý:** Test phải đo **quyết định thực tại API**, không chỉ kiểm JSON introspection. Một token có `active=true` vẫn có thể và phải bị từ chối nếu sai audience. Với permission ở mức dữ liệu, cần kiểm thử không rò task/invoice giữa tenant.

## 17. Lộ trình triển khai audience validation cho hệ thống legacy

Một hệ thống cũ có thể chỉ kiểm `active` và scope, chưa lưu/kiểm audience. Việc bật reject toàn bộ ngay có thể làm gãy Client vì token cũ không có `aud`. Cần rollout có kiểm soát **nhưng không để lỗ hổng tương thích trở thành mặc định lâu dài**.

### Giai đoạn 1 — Lập bản đồ tài nguyên

Liệt kê các RS, các Client, loại grant, issuer tin cậy, audience được phê duyệt, scope, lifetime và nguồn introspection. Mỗi API cần có owner xác định **expected audience**.

### Giai đoạn 2 — Cập nhật chính sách AS

AS phải xác định audience cho token mới dựa trên Client/grant/resource đã phê duyệt. Nếu hỗ trợ RFC 8707, Client xin resource theo hợp đồng. Nếu không, dùng cơ chế đăng ký resource khác được mô tả rõ.

### Giai đoạn 3 — Làm rõ metadata

Introspection response/JWT profile cần cung cấp audience theo contract RS. Kiểm thử với token mới, token legacy, mọi grant và Client Credentials. Không giả định tất cả AS tự trả `aud` chỉ vì hỗ trợ RFC 7662.

### Giai đoạn 4 — Chạy kiểm soát song song và đo rủi ro

Có thể triển khai **shadow evaluation** chỉ ghi tỷ lệ metadata thiếu/sai audience trong một cửa sổ chuyển đổi **được giới hạn về thời gian**, không công bố token thô. Shadow mode **không chặn tấn công** nên cần ưu tiên enforce ở API nhạy cảm, hoặc dùng cơ chế ràng buộc tạm thời đủ chặt được review.

### Giai đoạn 5 — Enforce theo Client/route

Bật exact audience matching từng API, giám sát `401` sai audience và các Client còn token cũ. Cân nhắc thời hạn token/refresh token/grant, cache và rollout đa region.

### Giai đoạn 6 — Kết thúc tương thích

Không giữ vô thời hạn `allowMissingAudience=true`. Khi token/grant cũ được xử lý, xóa đường tương thích; test sau rollout, alert nếu AS lại trả metadata thiếu audience.

### Rollback an toàn

Nếu bản triển khai gặp lỗi, rollback **cấu hình phát token hoặc routing** về một trạng thái đã được xác minh, thay vì tắt audience validation ở mọi RS. Nếu phải áp dụng workaround, phải giới hạn Client/issuer/resource/thời gian và được phê duyệt bảo mật.

## 18. Case study: Tasks API, Billing API và token substitution

### 18.1. Bối cảnh minh họa

- AS: `https://auth.example.com`.
- Tasks RS: `https://tasks-api.example.com`.
- Billing RS: `https://billing-api.example.com`.
- Client Web: `portal-web`.
- Tasks API yêu cầu `tasks:read` cho `GET /v1/tasks`.
- Billing API yêu cầu `billing:read` cho `GET /v1/invoices`.
- AS phát **opaque access token** với audience được giới hạn; RS gọi introspection.

### 18.2. Token dành cho Tasks API

AS cấp:

```json
{
  "active": true,
  "client_id": "portal-web",
  "sub": "user-42",
  "scope": "tasks:read",
  "aud": "https://tasks-api.example.com",
  "iss": "https://auth.example.com",
  "exp": 1893456000
}
```

**Request A — gọi Tasks API:** RS introspect, kiểm audience đúng, scope đọc đúng và membership của `user-42`. Nếu mọi điều kiện đều đạt, trả `200 OK`.

**Request B — gọi Billing API bằng cùng token:** AS có thể vẫn trả `active=true` vì token còn hiệu lực, nhưng Billing API phải từ chối do `aud` không chứa `https://billing-api.example.com`. Cùng issuer hoặc giống tên scope không tạo ra quyền truy cập Billing.

### 18.3. Token dành cho Billing API

Client phải xin **token khác** qua AS trong phạm vi được cấp:

```json
{
  "active": true,
  "client_id": "portal-web",
  "sub": "user-42",
  "scope": "billing:read",
  "aud": "https://billing-api.example.com",
  "iss": "https://auth.example.com",
  "exp": 1893456000
}
```

Billing API có thể kiểm audience đúng, scope và quyền xem hóa đơn của user. Tasks API không chấp nhận token mới này chỉ vì cùng AS phát.

### 18.4. Kịch bản Gateway và downstream

Gateway nhận `GET /tasks` với token Tasks và chuyển tới Tasks service. Nếu Task service cần gọi Billing để lấy dữ liệu phụ trợ, nó phải có token phù hợp audience Billing (ví dụ service credential hoặc token exchange). Không chuyển token Tasks tới Billing với giả định `portal-web` đã đăng nhập thì “đủ quyền”.

### 18.5. Kịch bản AS lỗi

Nếu Billing API không introspect được token do AS timeout và không có cache hợp lệ, nó phải **fail closed**, không cho đọc invoice chỉ vì Bearer token trông giống token hợp lệ. Kết luận này **khác** với khi AS trả `active=false` hoặc `aud` sai.

## 19. Các lỗi triển khai thường gặp

| Sai lầm | Rủi ro | Cách sửa |
|---|---|---|
| Chỉ kiểm `active=true`. | Nhận token của API khác. | So audience và issuer theo config, sau đó scope/permission. |
| Chỉ kiểm issuer. | Nhận mọi token cùng AS phát. | Expected audience riêng cho từng RS. |
| Chỉ kiểm scope. | Scope trùng tên giữa API gây token substitution. | Audience và scope là hai ràng buộc độc lập. |
| Dùng `Host`/`X-Audience` từ Client làm expected audience. | Caller tác động vào policy validation. | Định danh audience từ cấu hình/route tin cậy. |
| So prefix hoặc substring. | Chấp nhận URL audience gần giống độc hại. | Exact match/allowlist alias tường minh. |
| Ép `aud=null` hay object sang string. | Lỗi schema thành cho phép ngoài ý muốn. | Strict parsing, fail closed. |
| Bỏ qua `aud` khi introspection thiếu. | Mọi API có thể nhận token không rõ đích. | Thiết lập contract trả audience; từ chối khi field bắt buộc vắng. |
| Cache `token → allowed=true` dùng cho nhiều RS. | Dùng lại quyết định authorization sai API. | Cache metadata có phân vùng và kiểm audience mỗi request. |
| Chuyển token downstream nguyên vẹn. | Dùng token ngoài resource mà AS cấp. | Token riêng cho downstream/Token Exchange được phê duyệt. |
| Tin JWT payload chưa xác minh. | Attacker tự sửa `aud`/`scope`. | Xác minh chữ ký, issuer, profile và time trước khi tin claims. |
| Dùng ID token để gọi API. | Nhầm audience Client ID với audience API. | Chỉ chấp nhận access token đúng profile. |
| Cho phép AS timeout như token hợp lệ. | Bỏ xác minh lúc hạ tầng lỗi. | Fail closed, cache còn hạn theo policy, `503` khi phù hợp. |
| Multi-audience mặc định cho mọi API. | Một token bị lộ dùng ở nhiều trust domain. | Least-privilege audience, quy định multi-audience rõ. |
| Không kiểm quyền object. | Token đúng aud/scope vẫn đọc dữ liệu tenant khác. | Kiểm membership/ownership/tenant theo request. |

## 20. Câu hỏi tự kiểm tra

**1.** AS introspection trả `active=true`, `aud=billing-api` và `scope=tasks:read`. Tasks API có được chấp nhận không?  
**Trả lời:** Không. Audience sai khiến token không hợp lệ **cho Tasks API**, dù scope tên phù hợp và token còn hoạt động.

**2.** Introspection trả `active=true` nhưng không có `aud`; RS yêu cầu audience. Có thể lấy expected audience từ request `Host` rồi cho qua không?  
**Trả lời:** Không. Expected audience lấy từ cấu hình RS; thiếu audience bắt buộc trong metadata phải fail closed và xử lý hợp đồng AS–RS.

**3.** JWT payload có `aud=tasks-api` nhưng chữ ký chưa được xác minh. Có thể dùng claim này không?  
**Trả lời:** Không. Payload JWT chưa được xác minh là dữ liệu không đáng tin. Cần kiểm chữ ký, issuer, profile và thời hạn trước khi tin `aud`.

**4.** Token có `aud=[tasks-api,reports-api]`. Tasks API có phải chấp nhận không?  
**Trả lời:** Chỉ khi AS đã cấp token hợp lệ và chính sách Tasks API **cho phép multi-audience**; khi đó vẫn phải kiểm scope và quyền dữ liệu.

**5.** Tasks API cần gọi Billing API. Có nên chuyển nguyên token `aud=tasks-api` sang Billing không?  
**Trả lời:** Không. Billing cần token được AS cấp cho Billing theo quyền của service hoặc cơ chế delegation/token exchange phù hợp.

**6.** Token có audience và scope đúng nhưng người dùng không thuộc tenant của tài nguyên. Request được phép chưa?  
**Trả lời:** Chưa. Audience và scope không thay thế quyền trên object/tenant; RS phải từ chối khi policy dữ liệu không đạt.

**7.** AS đã thu hồi token, RS còn cache `active=true` trong 20 giây. Kiểm audience có tự phát hiện revoke không?  
**Trả lời:** Không. Audience vẫn đúng trong cache cũ; phát hiện thu hồi phụ thuộc độ tươi introspection, TTL/invalidation và trạng thái AS.

**8.** RS gọi introspection bị timeout và cache miss. Có thể kết luận token sai audience để trả `401` không?  
**Trả lời:** Không có bằng chứng xác minh để kết luận audience. Cần fail closed và xử lý lỗi dịch vụ, không suy token sai từ outage.

## 21. Tài liệu chuẩn tham khảo

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): vai trò AS/Client/RS và cách sử dụng access token.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): truyền bearer access token và lỗi `invalid_token`/`insufficient_scope`.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active`, `aud`, `scope` và metadata introspection.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): tham số `resource` khi Client xin token dành cho API cụ thể.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): xác minh `aud` của JWT access token theo profile.
- [RFC 7519 — JSON Web Token](https://www.rfc-editor.org/rfc/rfc7519): ngữ nghĩa claim `aud` và các claims tiêu chuẩn.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): bảo vệ nguồn khóa, thuật toán và tránh nhầm JWT profile.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): đổi token để có audience/scope phù hợp downstream khi AS hỗ trợ.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): thu hồi token và giới hạn hiệu lực trước `exp`.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): giảm nguy cơ token bị sử dụng ngoài mục đích và phạm vi cấp quyền.

**Kết luận:** Xác minh audience là hàng rào bảo vệ **ranh giới giữa các API**. Với opaque access token, RS phải nhận audience từ **introspection đáng tin** hoặc hợp đồng xác minh tương đương; với JWT, RS chỉ tin `aud` **sau khi xác minh chữ ký, issuer và profile**. Dù token còn hoạt động, **audience không đúng thì API phải từ chối**. Một quyết định truy cập đầy đủ còn cần **scope, thời hạn, trạng thái thu hồi, quyền trên tài nguyên, cache có giới hạn và fail closed khi không xác minh được**.
