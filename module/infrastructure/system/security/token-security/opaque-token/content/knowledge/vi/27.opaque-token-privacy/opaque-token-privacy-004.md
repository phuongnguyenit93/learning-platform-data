# Minimize response: giảm thiểu dữ liệu trả về khi xác minh opaque access token

Trong chương **Privacy** của module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**, bài học **Minimize response** tập trung vào nguyên tắc: **chỉ trả về những thông tin cần thiết cho đúng bên nhận, đúng mục đích và đúng thời điểm** trong các luồng OAuth 2.0 dùng **opaque access token**.

Theo ngữ cảnh của module, Authorization Server (AS) quản lý vòng đời, scope, audience, thời hạn và trạng thái thu hồi token; Resource Server (RS) thường gửi token tới **RFC 7662 Token Introspection** để biết token có `active` hay không và nhận metadata phục vụ bảo vệ API. Opaque token giúp RS không cần tự giải mã claims từ chuỗi token, nhưng **không tự bảo đảm riêng tư**: một introspection response quá nhiều thông tin vẫn có thể tiết lộ danh tính, quan hệ khách hàng, quyền truy cập hoặc định danh dùng để theo dõi người dùng giữa các dịch vụ.

**Định nghĩa thực hành:**

> *Minimize response* là thiết kế giao diện AS–RS sao cho **mỗi caller được phép chỉ thấy những trường thực sự cần để đưa ra quyết định xác thực/phân quyền của mình**, và không thấy metadata của token, người dùng, client hoặc tài nguyên không liên quan.

Việc giảm thiểu không có nghĩa trả quá ít để RS phải bỏ qua kiểm tra. **Privacy by design phải đồng hành với authorization correctness**.

**Mục tiêu của bài học:**

1. Hiểu yêu cầu của RFC 7662 đối với `active` và các trường introspection tùy chọn.
2. Phân biệt response dành cho **token active**, **token inactive**, **caller không có quyền**, và **lỗi hạ tầng**.
3. Thiết kế field allowlist theo **RS identity, audience, tenant, token profile và mục đích sử dụng**.
4. Giảm tiết lộ `sub`, `username`, `client_id`, `jti`, email/PII, scope và metadata về grant mà vẫn giữ đúng quyền.
5. Xây dựng phản hồi cho opaque bearer token, mTLS-bound token và DPoP-bound token mà không làm mất `cnf` bắt buộc.
6. Bảo vệ token và metadata trên transport, HTTP cache, AS/RS cache, log, APM và dashboard.
7. Viết code, contract tests, tình huống đa RS và ma trận kiểm thử chống rò dữ liệu.
8. Quản lý thay đổi schema/policy có version, owner, bằng chứng kiểm thử và đánh giá rủi ro.

---

## 1. Vì sao response minimization quan trọng với opaque token?

Opaque access token thường là **chuỗi không tự mang claims mà RS có thể dựa vào để hiểu quyền**. Khi nhận token, RS hỏi AS:

```text
Resource Server
    -- POST /introspect + opaque token -->
Authorization Server
    -- JSON: active, aud, scope, exp, ... -->
Resource Server
```

Điểm lợi là AS có thể giữ quyết định hiệu lực, thời gian hết hạn, thu hồi và policy trong hệ thống có thẩm quyền. Nhưng **introspection response trở thành nguồn metadata nhạy cảm**.

Một response thiếu kiểm soát có thể chứa:

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "sub": "user-global-28317",
  "username": "internal-user-name",
  "email": "user@example.test",
  "client_id": "payroll-admin-client",
  "aud": ["orders-api", "billing-api", "payroll-api"],
  "scope": "orders:read billing:write payroll:admin",
  "exp": 1893456900,
  "jti": "traceable-token-identifier",
  "department": "finance",
  "region": "example-region",
  "internal_risk_score": 93
}
```

Đây là **ví dụ phản diện**, không phải response RFC 7662 bắt buộc. Nếu Orders API chỉ cần biết token được phép đọc đơn hàng, nó có thật sự cần email, username, payroll scope, đánh giá rủi ro nội bộ hoặc danh sách tất cả API khác không?

**Mỗi trường dữ liệu không cần thiết tăng thêm bề mặt rò rỉ** qua cache RS, debug log, tracing, incident ticket, bản dump bộ nhớ và quyền truy cập của đội vận hành.

### 1.1. Hai rủi ro trái chiều

| Thiết kế | Rủi ro |
| --- | --- |
| Trả **quá nhiều** metadata | Lộ PII, định danh liên kết, scope của API khác, cấu trúc nội bộ |
| Trả **quá ít** metadata | RS không xác minh được audience/scope/expiry/binding; nếu code fail-open thì vượt quyền |

Mục tiêu là **minimum sufficient evidence**: lượng bằng chứng tối thiểu nhưng đầy đủ để RS thực hiện mọi kiểm tra bắt buộc.

## 2. Những đối tượng nào nhìn thấy introspection response?

```mermaid
flowchart LR
    C["OAuth Client"] -->|"Bearer/DPoP token"| GW["API Gateway"]
    GW --> RS["Resource Server"]
    RS -->|"POST introspection"| AS["Authorization Server"]
    AS --> TS[("Token / Grant State")]
    TS --> AS
    AS -->|"active + metadata tối thiểu"| RS
    RS -->|"Authorization decision"| DATA[("Business Data")]

    RS -.->|"Logs / traces / cache"| OBS[("Observability")]
    AS -.->|"Logs / traces / cache"| OBS
    GW -.->|"Metrics"| OBS
```

**Trust boundaries:**

1. **Client → Gateway/RS:** mang raw token; cần TLS, xác minh đúng bearer/DPoP/mTLS profile, không lộ vào URL/log.
2. **RS → AS:** raw token trong form body và credential của RS caller; AS phải xác thực và ủy quyền caller.
3. **AS → RS:** metadata từ AS; chỉ đúng RS được phép nhận dữ liệu cần dùng.
4. **AS/RS → Cache:** bản sao metadata có TTL, key isolation, quyền truy cập và giới hạn retention.
5. **AS/RS/Gateway → Observability:** log/trace phải được giảm thiểu độc lập với response API.
6. **RS → Business handler:** principal nhận từ metadata chỉ được dùng trong phạm vi policy, không tự tạo quyền trên mọi object.

**Một RS đã được phép introspect không mặc nhiên có quyền biết mọi thuộc tính của mọi user/token trên AS.**

## 3. RFC 7662 thực sự yêu cầu trả trường nào?

**RFC 7662, mục 2.2**, mô tả một JSON introspection response. Trường **`active` là bắt buộc**, có kiểu **boolean**. Những trường quen thuộc khác là **metadata tùy chọn** theo chuẩn và theo nhu cầu/hợp đồng thực tế.

| Trường | Vai trò | Bắt buộc theo RFC 7662? | Lưu ý riêng tư |
| --- | --- | --- | --- |
| `active` | Token có đang hoạt động theo AS và ngữ cảnh xác minh không? | **Có** | Không tự nói token từng tồn tại |
| `scope` | Chuỗi scope được cấp | Không | Có thể làm lộ quyền của hệ thống khác |
| `client_id` | OAuth client gắn với token | Không | Là định danh có thể liên kết request |
| `username` | Tên người dùng dạng thuận tiện | Không | Dễ là PII hoặc internal account name |
| `token_type` | Loại token theo RFC 6749, ví dụ `Bearer` | Không | Có ích nếu RS cần kiểm profile |
| `exp` | Unix timestamp hết hạn | Không | Dùng để chặn cache và expired token theo hợp đồng |
| `iat` | Unix timestamp lúc cấp | Không | Có thể giúp suy hành vi phiên |
| `nbf` | Unix timestamp chưa có hiệu lực trước mốc này | Không | Cần nếu policy kiểm not-before |
| `sub` | Subject/principal identifier | Không | ID ổn định có thể liên kết xuyên dịch vụ |
| `aud` | Audience được phép nhận token | Không | Không nhất thiết nên tiết lộ mọi audience |
| `iss` | Issuer | Không | Cần trong nhiều mô hình trust/multi-issuer |
| `jti` | Token identifier | Không | Dễ trở thành correlation key không cần thiết |
| `cnf` | Confirmation/binding metadata từ profile mở rộng | Theo profile, không phải trường nền bắt buộc của RFC 7662 | Cần cho mTLS/DPoP; tránh thông tin ngoài binding |

**Không có quy định “active token phải trả toàn bộ bảng trên”.** Ngược lại, AS cần áp dụng authorization, privacy và data minimization theo từng đối tượng nhận.

### 3.1. Không nhầm `active` với HTTP status

Một response hợp lệ:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
```

Điều này nghĩa **AS xử lý request introspection thành công**, nhưng **token không active** đối với caller/ngữ cảnh đó.

Ngược lại, HTTP `401`/`403` từ introspection endpoint có thể là vấn đề **xác thực/ủy quyền caller**; HTTP `429` hoặc `503` là giới hạn tải/sự cố. **Không được biến lỗi hạ tầng thành `active:true` hoặc một response tự suy đoán**.

### 3.2. Response tối thiểu không thay thế bảo mật endpoint

Ngay cả khi AS chỉ trả `{"active":true}`, một endpoint không kiểm soát caller vẫn có thể biến thành **oracle dò token**. AS phải xác thực/ủy quyền người gọi và có biện pháp chống abuse. **Giảm số field không thay thế client authentication, access control, rate limiting và TLS**.

## 4. Trường hợp token inactive: chỉ trả `active:false`

Một nguyên tắc then chốt của RFC 7662 là: **khi token inactive, không tồn tại trên AS hoặc caller không được phép introspect token cụ thể, AS trả `active:false`** trong một request introspection được xử lý và ủy quyền thích hợp. Chuẩn **SHOULD NOT** đưa thêm thông tin ngoài trường `active` đối với token inactive.

Ví dụ nên dùng:

```json
{
  "active": false
}
```

### 4.1. Không phân biệt các nguyên nhân qua response công khai

| Nguyên nhân nội bộ | Phản hồi tối thiểu cho caller được xử lý |
| --- | --- |
| Chuỗi token không tồn tại | `{"active":false}` |
| Token đã hết hạn | `{"active":false}` |
| Token đã bị thu hồi | `{"active":false}` |
| Token không có hiệu lực trong thời điểm kiểm tra | `{"active":false}` |
| Token thuộc audience/miền mà caller không được phép introspect | `{"active":false}` |
| Token sai issuer trong trust context của endpoint | `{"active":false}` theo hợp đồng AS |

**Không trả các thuộc tính nhạy cảm dù token inactive**:

```json
{
  "active": false,
  "reason": "revoked_by_admin",
  "username": "user@example.test",
  "client_id": "high-privilege-client",
  "revoked_at": "2030-01-01T00:00:00Z",
  "previously_valid": true
}
```

Đây là **ví dụ không nên dùng ở public introspection interface** vì cho phép suy token đã tồn tại, người dùng liên quan và chính sách nội bộ. Nếu đội vận hành cần nguyên nhân, dùng **audit/diagnostic interface riêng** với quyền chặt và không lộ raw token.

### 4.2. Giảm oracle về trạng thái token

Thống nhất `active:false` làm giảm việc caller dùng endpoint để hỏi:

- “Token này trước đây có tồn tại không?”
- “Token này bị thu hồi hay chỉ hết hạn?”
- “Token này là của user/client nào?”
- “Còn bao nhiêu thời gian trước khi token hết hạn?”
- “Token này thuộc audience nào?”

Đây không phải bảo đảm không còn side channel. **Timing, status, kích thước lỗi, rate limit khác nhau hoặc lookup path** vẫn cần được kiểm tra.

### 4.3. Khi caller authentication thất bại

Nếu RS caller **không tự xác thực được tại introspection endpoint**, AS phải xử lý lỗi caller theo giao thức/credential profile. **Không bắt buộc** phải trả `{"active":false}` như thể token inactive.

Phân biệt rõ:

- **Caller được phép gọi nhưng token inactive/không được quyền introspect token cụ thể:** trả `active:false` theo semantics RFC 7662.
- **Caller chưa xác thực được để dùng endpoint:** lỗi authentication/authorization phù hợp; không tiết lộ metadata token.
- **AS không thể kiểm chứng do DB/replica outage:** lỗi hạ tầng/tạm thời, không làm giả kết luận token inactive.

## 5. Trường hợp token active: trả mức “đủ để RS xác minh”

Không có một JSON duy nhất tối ưu cho mọi RS.

### 5.1. RS máy-máy chỉ cần scope, audience, expiry

Giả sử **Inventory Worker** dùng Client Credentials để gọi Reports API. Reports API cần xác minh token có active, đúng issuer, audience, scope và còn hạn.

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "aud": ["reports-api"],
  "scope": "reports:read",
  "exp": 1893456900
}
```

Response này **không cần** `username`, `email`, `sub` của con người hay `jti` nếu Reports API không có yêu cầu sử dụng chúng.

**Chú ý:** nếu API cần biết client identity cho quota/authorization, `client_id` có thể thực sự cần. Mục tiêu là **biện minh từng field**, không xóa tất cả định danh bằng mọi giá.

### 5.2. API thao tác dữ liệu của người dùng có thể cần subject

Ví dụ Orders API phải ràng buộc truy vấn với user/tenant:

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "aud": ["orders-api"],
  "scope": "orders:read",
  "sub": "subject-scoped-to-orders",
  "exp": 1893456900
}
```

`sub` ở đây là **định danh đại diện được AS cấp/ánh xạ theo hợp đồng**, không nhất thiết là email, tên đăng nhập hoặc internal database primary key toàn cục.

Nếu Orders API cần ánh xạ principal sang account nội bộ, nên dùng **mapping do backend đáng tin quản lý**, thay vì trả đầy đủ hồ sơ người dùng trong introspection.

### 5.3. Token có sender binding bắt buộc

Với mTLS certificate-bound opaque token:

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "aud": ["billing-api"],
  "scope": "payments:read",
  "exp": 1893456900,
  "cnf": {
    "x5t#S256": "BASE64URL_SHA256_OF_DER_CERT"
  }
}
```

Với DPoP-bound opaque token:

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "aud": ["reports-api"],
  "scope": "reports:read",
  "exp": 1893456900,
  "cnf": {
    "jkt": "BASE64URL_RFC7638_JWK_THUMBPRINT"
  }
}
```

`cnf` không phải PII điển hình, nhưng vẫn là **metadata liên kết đến khóa/chứng chỉ** và có thể hỗ trợ correlation. Chỉ gửi loại binding phù hợp với đúng RS/profile. **Không loại `cnf` khi RS cần nó để chống token replay**.

### 5.4. Tối thiểu không có nghĩa là “chỉ active=true”

Một RS chỉ nhận:

```json
{"active": true}
```

có thể **không đủ** để biết token dành cho API nào, có scope gì, đã hết hạn chưa hoặc có bắt buộc DPoP/mTLS không. Nếu những thông tin này là điều kiện policy, RS phải:

- Nhận metadata cần thiết trong introspection; **hoặc**
- Có nguồn bằng chứng có thẩm quyền khác được thiết kế rõ và kiểm thử.

**Không suy `active:true` đồng nghĩa có mọi quyền**, cũng không suy AS “đã kiểm tất cả audience/scope thay RS” nếu hợp đồng không quy định.

## 6. Nguyên tắc phân quyền theo caller và mục đích

AS không nên có duy nhất một serializer trả toàn bộ token record cho mọi caller đã xác thực.

Một policy tối thiểu phải trả lời:

1. **Caller nào?** RS A, RS B hay một introspection client khác, được xác thực theo cơ chế nào?
2. **Tại sao caller cần introspect?** Để quyết định API access của audience nào?
3. **Token nào caller được phép kiểm tra?** Theo issuer, audience, client/grant, tenant và resource policy.
4. **Trường nào caller cần?** Scope, audience, expiry, subject, sender binding hay token type?
5. **Thông tin nào không cần?** Email, username, full grant, risk score nội bộ, token family.
6. **Trong bao lâu?** Cache và log có TTL/retention nào?
7. **Ai kiểm tra chính sách này?** IAM/security reviewer, test và người quản lý dữ liệu.

### 6.1. Một ma trận field allowlist

| Metadata | Orders API | Billing API | Reports API |
| --- | --- | --- | --- |
| `active` | Bắt buộc | Bắt buộc | Bắt buộc |
| `iss` | Có | Có | Có |
| `aud` | Có | Có | Có |
| `scope` | Có | Có | Có |
| `exp` | Có theo hợp đồng | Có theo hợp đồng | Có theo hợp đồng |
| `sub` | Có nếu cần user ownership | Theo business contract | Không cho workload máy-máy |
| `client_id` | Nếu cần quota/service policy | Nếu cần chống lạm dụng | Nếu cần caller-level policy |
| `username` | Không mặc định | Không mặc định | Không |
| `email` | Không qua introspection | Không qua introspection | Không |
| `jti` | Không mặc định | Không mặc định | Không |
| `cnf` | Chỉ nếu binding profile yêu cầu | Nếu mTLS/DPoP bắt buộc | Nếu DPoP bắt buộc |
| Token family/refresh token | Không | Không | Không |
| Internal risk score | Không | Không | Không |

Đây là **ví dụ policy**, không phải chuẩn bắt buộc; RS nào thực sự cần metadata phải được đánh giá theo nghiệp vụ và risk model.

### 6.2. Allowlist tốt hơn blacklist

**Blacklist:**

```typescript
// RỦI RO: mọi trường mới của token record mặc định bị lộ.
const { password, clientSecret, ...response } = databaseTokenRow;
```

Nếu sau này database có `email`, `device_fingerprint` hay `internal_flags`, những trường mới có thể tự động đi vào response.

**Allowlist:**

```typescript
const response = {
  active: true,
  iss: trustedIssuer,
  aud: [authorizedAudience],
  scope: resourceRelevantScopes.join(" "),
  exp: authoritativeExpiry
};
```

Chỉ những field được hợp đồng phê duyệt mới xuất hiện. **Đổi schema storage không được tự động làm đổi schema introspection**.

## 7. “Phải biết” khác với “có thể hữu ích”

Một trường có thể giúp debug nhưng vẫn không thuộc mục đích API runtime.

| Trường | Lý do người phát triển muốn trả | Câu hỏi giảm thiểu |
| --- | --- | --- |
| `username` | Hiển thị tên trong log/UI | Có thể dùng `sub` scoped/pseudonymous và profile API riêng? |
| `email` | Gửi email từ RS | Có thể lấy từ user-profile API có consent/quyền riêng? |
| `client_id` | Rate limiting theo client | Có cần ID thô hay một client reference scoped? |
| `jti` | Debug từng token | Có thể dùng request ID/audit ID không lộ cho RS? |
| `iat` | Phân tích tuổi token | RS có thật sự cần để enforce max age? |
| `aud` toàn bộ | Xem token dùng được ở đâu | RS chỉ cần biết mình có trong audience; có thể cấp token một audience? |
| `scope` toàn bộ | Debug grant | RS chỉ cần scope liên quan route/resource? |
| `authorization_details` | Nghiệp vụ rich authorization | Có thể chỉ cung cấp phần đúng resource/actions không? |
| `cnf` | Kiểm khóa mTLS/DPoP | Có bắt buộc theo profile? Nếu có, không được xóa |
| `exp` | TTL và kiểm expiry | Nếu hợp đồng RS cần, phải giữ; không xóa chỉ vì timestamp là metadata |

**Nguyên tắc:** một trường “tiện cho debug” không tự hợp thức hóa việc phân phối nó cho **mọi RS trên mọi request**.

## 8. Scope và audience: tối thiểu nhưng không sai nghĩa

`scope` và `aud` là metadata quyền truy cập, không nhất thiết là PII. Nhưng chúng có thể tiết lộ **cấu trúc hệ thống, vai trò và mức đặc quyền**.

### 8.1. Ưu tiên phát hành token đúng audience

Thay vì cấp một token:

```text
aud = [orders-api, billing-api, payroll-api]
scope = orders:read billing:write payroll:admin
```

cho một workload chỉ cần Reports API, hãy cân nhắc yêu cầu **resource-specific audience** từ lúc cấp token, ví dụ theo **RFC 8707 Resource Indicators**, hoặc cơ chế authorization tương đương của AS:

```text
aud = [reports-api]
scope = reports:read
```

Đây là **minimization từ gốc**: giảm quyền và metadata được cấp, không chỉ cắt bớt field ở response.

### 8.2. Nếu token thật sự đa audience

AS có thể áp dụng **resource-specific introspection projection** cho caller được ủy quyền nếu profile được định nghĩa rõ, nhưng phải bảo toàn semantics và không tạo kết luận sai.

Hai chiến lược cần phân biệt:

- **Full authorized view:** trả `aud` gốc và chỉ cho caller có quyền xem danh sách đó.
- **Scoped attestation:** trả một tuyên bố **đúng và đầy đủ cho resource hiện tại** theo hợp đồng được thỏa thuận, không tự nhận đó là bản sao nguyên vẹn mọi audience nếu không phải.

**Không thay `aud` bằng giá trị mà caller tự khai**. AS phải kiểm tra token thật sự được phát hành cho resource đó trước khi trả active metadata tương ứng.

Nếu không thể giảm thông tin mà vẫn giữ đúng ý nghĩa hợp đồng, **phát hành token audience hẹp ngay từ đầu** thường dễ đánh giá hơn.

### 8.3. Scope cũng có tính ngữ cảnh

Ví dụ Orders API chỉ cần `orders:read` và `orders:write`; không cần thấy `payroll:admin` của token khác resource. AS có thể lựa chọn grant/scope chỉ dành cho Orders hoặc một scoped projection **chỉ là tập con của scope thực được cấp** theo policy.

Không được thêm scope do caller yêu cầu mà token chưa có. Nếu response bỏ một scope RS cần, RS phải **từ chối thao tác tương ứng**, không mặc định “không có scope field nghĩa là full access”.

### 8.4. RS vẫn kiểm quyền trên object

Ngay cả response tối thiểu có:

```json
{"active":true,"aud":["orders-api"],"scope":"orders:read","sub":"user-oid-7"}
```

RS vẫn phải kiểm `user-oid-7` có quyền đọc **order cụ thể** hay không. Introspection không thay thế Broken Object Level Authorization defense.

## 9. Giảm `sub`, `username` và các định danh dễ liên kết

Các trường danh tính có thể làm lộ hoặc giúp liên kết hành vi ở những ngữ cảnh khác nhau.

### 9.1. `sub` không nhất thiết là PII trực tiếp, nhưng vẫn nhạy cảm

`sub` có thể là UUID/opaque subject ID thay cho email. Tuy nhiên, nếu cùng một `sub` xuất hiện ở nhiều RS, các bên nhận có thể liên kết request của cùng một người dùng hoặc dịch vụ.

Những lựa chọn:

- **Không trả `sub`** cho RS không cần user identity (ví dụ Client Credentials workload chỉ cần kiểm scope).
- Dùng **resource-scoped/pairwise subject reference** do AS quản lý nếu mô hình hỗ trợ.
- Giữ ánh xạ từ pseudonym tới tài khoản thật ở một dịch vụ được phân quyền chặt.
- Dùng định danh ổn định đủ để kiểm object authorization, không đổi ngẫu nhiên trên mỗi request khiến RS mất khả năng kiểm quyền.

**Pseudonymization làm giảm khả năng nhận dạng/liên kết, không mặc nhiên biến dữ liệu thành hoàn toàn vô danh.**

### 9.2. `username`, email và tên thật

Các trường này có thể là PII rõ ràng. Nếu RS chỉ cần xác minh quyền, thường không có lý do để nhận `username` hoặc email qua introspection.

Nếu một API thật sự cần hiển thị thông tin người dùng, cân nhắc **user profile endpoint chuyên dụng**, có scope, authorization, retention và mục đích sử dụng riêng. Không biến introspection thành API tra cứu hồ sơ người dùng miễn phí.

### 9.3. `client_id` có thể vẫn cần thiết

Với Client Credentials, `client_id` có thể là principal cần thiết cho:

- Rate limit/quota theo workload.
- Phân quyền machine-to-machine.
- Audit nghiệp vụ phù hợp.
- Ràng buộc chính sách với client đã được AS xác thực.

Trong trường hợp đó, bỏ `client_id` mà không có định danh thay thế có thể làm **mất khả năng kiểm quyền**. Cần đánh giá xem có thể dùng **client reference scoped theo RS** mà vẫn ổn định và chính xác không.

## 10. `jti`, token fingerprint và khả năng theo dõi

`jti` là token identifier trong introspection metadata tùy chọn. Khi phát tán cùng một định danh token tới nhiều RS, nó có thể trở thành **correlation handle**.

### Khi nào cần `jti`?

- Một profile cần token ID cho chính sách cụ thể, có thiết kế và threat model.
- AS và RS có giao thức revoke/denylist có thẩm quyền yêu cầu định danh.
- Một tác vụ điều tra nội bộ có quyền đặc biệt và retention giới hạn.

### Khi nào không cần?

- RS chỉ dùng `active`, `aud`, `scope` và `exp` để bảo vệ endpoint.
- Mục đích chỉ là “ghi token nào đang gọi” vào business logs.
- Dùng `jti` làm metric label hoặc trace tag cho mọi request.

Nếu cần cache introspection, có thể dùng **HMAC của raw access token** làm **cache key nội bộ**, nhưng **không trả fingerprint ra response** chỉ để RS biết nó, và không dùng fingerprint làm nhãn metric.

```text
internal_cache_key =
    trusted_issuer_id + ":" +
    authenticated_resource_server_id + ":" +
    validation_policy_version + ":" +
    HEX(HMAC_SHA256(cache_secret, raw_opaque_token))
```

Khóa HMAC là secret được bảo vệ, tách purpose; cache phải có TTL/eviction và giới hạn cardinality. Raw bearer token không được xuất hiện trong Redis key dễ xem hoặc log.

## 11. Metadata sender binding: chỉ trả đủ để xác minh khóa

Sender-constrained token giúp hạn chế lạm dụng khi **chỉ chuỗi token** bị sao chép.

### 11.1. mTLS — RFC 8705

AS có thể trả `cnf.x5t#S256` là SHA-256 thumbprint của DER leaf client certificate đã bind với token.

RS cần nó để so với **TLS client certificate đã được xác minh trên request hiện tại**. Không nên trả:

- Private key (AS không nên có key này).
- Full certificate chain nếu chỉ cần thumbprint và TLS adapter đã xác minh.
- Những thuộc tính X.509 không liên quan như subject DN/SAN đầy đủ nếu không cần.
- Danh tính các client certificates khác trong token store.

### 11.2. DPoP — RFC 9449

AS có thể trả `cnf.jkt` là RFC 7638 JWK thumbprint của khóa gắn với token. RS còn phải xác minh **DPoP proof của request hiện tại**: chữ ký, `htm`, `htu`, `iat`, `jti`, `ath` và nonce khi được yêu cầu.

**Không bỏ `cnf.jkt` chỉ để response ngắn hơn** trên endpoint bắt buộc DPoP. Không trả private JWK hoặc các khóa không liên quan.

### 11.3. Không cache kết luận proof theo token

Introspection cache có thể lưu metadata `cnf`. Nhưng nếu request 1 dùng cert A đúng, request 2 dùng cert B sai, **request 2 phải bị từ chối**, dù token state có `active:true` trong cache.

Tương tự, DPoP proof cần kiểm `jti` replay từng request; cache token state không thay proof verification.

## 12. Thiết kế API field allowlist theo nguyên tắc quyền tối thiểu

Một cơ chế dễ quản trị là **policy profile có version** cho từng caller được phép.

```yaml
# Policy minh họa, không phải cấu hình chuẩn RFC.
resource_server: "orders-api"
issuer: "https://auth.example.test"
token_profile: "opaque-bearer"
response_schema_version: 3

mandatory_for_active:
  - active
  - iss
  - aud
  - scope
  - exp

optional_on_approved_need:
  - sub
  - client_id

never_return:
  - username
  - email
  - raw_access_token
  - refresh_token
  - jti
  - internal_risk_score
  - authorization_grant_internal_id

inactive_shape:
  active: false
```

Tài liệu này là **ví dụ cấu hình trong bài**, không phải file trong dự án. Cần xét token profile, nghiệp vụ và trust model thật.

### 12.1. Tiêu chí thêm field mới

Mỗi yêu cầu thêm metadata nên nêu:

1. **Mục đích**: quyết định API nào cần field đó?
2. **Caller**: RS nào, quyền introspection nào?
3. **Thay thế ít dữ liệu hơn**: scoped ID, boolean attestation hoặc API riêng?
4. **Tác động**: có làm lộ danh tính/permission ở resource khác không?
5. **Retention**: field được cache/log trong bao lâu?
6. **Kiểm thử**: test nào chứng minh field đúng và không vượt phạm vi?
7. **Owner**: ai phê duyệt và xem lại khi hợp đồng thay đổi?

Nếu không có mục đích cụ thể, mặc định **không thêm field**.

## 13. Authorization của introspection caller phải xảy ra trước khi trả metadata

**RFC 7662** yêu cầu introspection endpoint có cơ chế authorization để tránh lộ trạng thái token. Cách triển khai có thể dùng client authentication, access token riêng cho introspection hoặc profile phù hợp.

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <RS_INTROSPECTION_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=<FORM_ENCODED_ACCESS_TOKEN>&token_type_hint=access_token
```

**Hai loại secret ở đây:**

- Raw token được gửi trong tham số form `token` để AS kiểm tra.
- Client authentication credential của RS caller để AS kiểm tra **ai đang hỏi**.

Cả hai đều phải qua TLS, không được log hoặc chuyển sang endpoint không tin cậy.

### 13.1. Không dùng thông tin token chưa xác minh làm caller identity

Sai:

```text
caller_rs_id = request.form["resource_server"]
caller_tenant = request.header["X-Tenant"]
allow_introspection(token, caller_rs_id, caller_tenant)
```

Đúng về nguyên tắc:

```text
caller = authenticateAndAuthorizeIntrospectionClient(request)
token_state = lookupTokenByOpaqueValue(token)
response = projectByPolicy(token_state, caller.trustedRsIdentity)
```

Trường `token_type_hint` cũng chỉ là **gợi ý tra cứu** do caller cung cấp, không phải bằng chứng loại token hoặc danh tính caller.

### 13.2. Không phải RS nào cũng có quyền với mọi token

Ví dụ một token dành cho Billing API, Orders API gửi token này đến AS:

- AS có thể trả `active:false` cho Orders nếu Orders không được phép introspect token đó.
- Nếu AS trả metadata do profile yêu cầu, Orders vẫn phải từ chối vì `aud` không đúng.
- AS không nên trả `sub`, scope của Billing, client name hoặc expiry khi Orders không có quyền biết.

**Quyền được gọi endpoint khác với quyền được biết thông tin của một token cụ thể.**

## 14. Multi-tenant và cross-resource leakage

Trong AS đa tenant, cùng một RS hoặc gateway có thể xử lý request từ nhiều tổ chức. Response minimization phải tránh lộ thông tin qua tenant boundary.

### Kịch bản nguy hiểm

```text
RS caller = reporting-service của tenant A
token thật = token thuộc tenant B
AS xác thực reporting-service A
AS trả active=true, sub/email/scope của tenant B
RS dùng metadata để ghi vào dashboard tenant A
```

Đây là lỗi **introspection authorization**, không đơn thuần là một JSON quá dài.

### Kiểm soát

- Ràng buộc **issuer/tenant** trong request context từ nguồn đã xác thực.
- Từ chối hoặc trả `active:false` khi caller không được phép introspect token đó.
- Phân vùng cache theo issuer, tenant, RS caller và policy version.
- Dùng subject references không tự liên kết toàn hệ thống nếu không cần.
- Không dùng `client_id` giống tên giữa hai issuer làm bằng chứng cùng principal.
- Test token tenant B tới caller tenant A với assertions **không có metadata tenant B**.
- Không cho RS lấy profile “full metadata” chỉ bằng query parameter.

**Không dùng tenant từ token opaque như prefix mà không xác minh bằng AS/state có thẩm quyền.**

## 15. Phân loại response: token state, policy và lỗi hạ tầng

Một state machine tối thiểu:

```mermaid
flowchart TD
    A["POST /introspect"] --> AUTH{"Caller xác thực/được phép dùng endpoint?"}
    AUTH -->|Không| ERR["Lỗi caller authentication/authorization"]
    AUTH -->|Có| STORE{"Có thể đọc state có thẩm quyền?"}
    STORE -->|Không| OUT["5xx / unavailable, không giả token state"]
    STORE -->|Có| VALID{"Token active và caller được phép thấy token?"}
    VALID -->|Không| OFF["HTTP 200 + active=false"]
    VALID -->|Có| POLICY["Chọn policy theo RS/audience/profile"]
    POLICY --> MIN["HTTP 200 + active=true + allowlisted fields"]
```

### Bảng lỗi và dữ liệu không được tiết lộ

| Tình huống | Response minh họa | Điều không được suy ra/tiết lộ |
| --- | --- | --- |
| Token inactive/không tồn tại | `200 {"active":false}` | Không phân biệt expired/revoked/unknown |
| Caller không đủ quyền introspect token cụ thể | `200 {"active":false}` theo RFC 7662 | Không rò metadata của token đó |
| Caller authentication sai | Lỗi endpoint authentication | Không trả token metadata |
| AS rate limit introspection caller | `429` tùy triển khai | Không trả `active` giả |
| AS/DB timeout, không có kết luận | `503`/5xx | Không suy token active hoặc inactive |
| Token active, caller có quyền | `200` + allowlisted metadata | Không kèm dữ liệu profile/grant không liên quan |
| AS response không đúng JSON/schema | Lỗi protocol ở RS | RS fail closed, không đoán |

### Không dùng cùng một lỗi cho mọi tình huống

Privacy không có nghĩa phải **che cả lỗi hạ tầng** bằng `{"active":false}`. Nếu AS timeout mà RS ghi nhận token inactive, nó có thể negative-cache sai và khiến client xin token mới liên tục. Ngược lại, nếu RS fail-open để tránh availability incident, đây là lỗi bảo mật nghiêm trọng.

**Phân biệt “verified inactive” với “verification unavailable” là cần thiết cho an toàn và vận hành.**

## 16. HTTP response headers và giới hạn cache

Introspection response là dữ liệu nhạy cảm. AS có thể dùng:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{"active":true,"aud":["reports-api"],"scope":"reports:read","exp":1893456900}
```

**Ý nghĩa:**

- `Cache-Control: no-store` yêu cầu các HTTP cache tuân thủ không lưu response đó.
- `Pragma: no-cache` là header tương thích với một số client/proxy cũ; không thay chính sách bảo mật hiện đại.
- Dùng TLS và kiểm tra certificate để ngăn nghe lén/chuyển endpoint giả.
- Không cho shared proxy/CDN tự cache introspection response cho nhiều caller.

### 16.1. Mâu thuẫn với RS introspection cache?

Không nhất thiết. **RFC 7662 cho phép các protected resources cache introspection response** theo chính sách của mình; cache ứng dụng **chủ động, được quản lý và bảo vệ** khác với HTTP intermediary cache ngoài kiểm soát.

Nếu triển khai đặt `no-store`, cần xác định rõ đây là **hợp đồng không lưu ở HTTP cache**; RS không nên tự ý bỏ qua directive rồi lưu trái hợp đồng. Một số hệ thống tách response transport và **private in-process validation cache** theo chính sách AS–RS riêng, với TTL/retention đã được chấp thuận.

**Không suy rằng có `no-store` là “mọi bản sao biến mất”**: logger, tracing và memory dumps vẫn có thể chứa dữ liệu nếu code sai.

### 16.2. TTL và `exp`

Nếu RS được phép giữ introspection evidence, TTL positive cache không được vượt thời hạn token khi có `exp`:

```text
remaining = exp - trusted_now - clock_safety_margin

effective_ttl =
  max(0, min(configured_cache_ttl, remaining))
```

Nếu `exp` vắng mặt, RS cần một **policy TTL rõ ràng và ngắn**, hoặc phải từ chối nếu hợp đồng bắt buộc `exp`. Không mặc định token không bao giờ hết hạn.

### 16.3. Revocation lag

Token có thể bị AS thu hồi **sau khi RS cache `active:true`**. RS cache hợp lệ theo policy vẫn có thể gây cửa sổ chấp nhận token đã revoke. Response minimization không loại bỏ rủi ro này; phải cân bằng TTL, cache invalidation, replica consistency và rủi ro của route.

## 17. Cache key và metadata isolation

AS có thể trả metadata **khác nhau theo RS caller**, nên cache introspection không thể chỉ có một khóa là token.

Sai:

```text
cache[raw_opaque_token] = full_introspection_response
# Orders, Payroll và Billing đều đọc cùng metadata
```

Một cấu trúc an toàn hơn:

```text
cache_key =
    trusted_issuer_id + ":" +
    authenticated_rs_client_id + ":" +
    expected_audience + ":" +
    tenant_context + ":" +
    response_policy_version + ":" +
    HEX(HMAC_SHA256(cache_key_secret, raw_token))
```

**Mỗi thành phần phải đến từ cấu hình hoặc identity đã xác minh**, không phải user header bất kỳ.

### 17.1. Cache riêng cho AS và RS

- **AS token state cache:** có thể chứa nhiều dữ liệu nội bộ, nhưng không được serialize trực tiếp toàn bộ state ra network. Projection phải chạy với caller policy **trước khi trả response**.
- **RS introspection cache:** chỉ lưu metadata caller đó được phép thấy và đủ để quyết định token validity.
- **Gateway cache:** nếu có, phải là thành phần được ủy quyền, biết tenant/RS policy, TTL và không trộn metadata.
- **Negative cache:** có thể giữ `active:false` trong thời gian ngắn theo policy; không cache `429`/`503` như kết luận inactive.

### 17.2. Không cache vô hạn theo token ngẫu nhiên

Attacker có thể gửi hàng triệu token ngẫu nhiên khiến negative-cache keyspace phình to. Cần size bound, eviction, TTL ngắn, rate limit trước introspection và khả năng giám sát cardinality. **Minimization cũng bao gồm giảm lượng metadata được lưu trong cache**, không chỉ cắt JSON gửi ra.

## 18. Logs, APM, tracing và analytics: một response bị sao chép nhiều lần

Ngay cả introspection JSON tối thiểu có thể bị lan truyền:

```text
AS -> RS
      -> application logger
      -> HTTP client debug
      -> distributed tracer
      -> APM collector
      -> SIEM/search index
      -> vendor export / backup
```

Nếu AS trả thêm email, username và admin scopes, tất cả điểm sao chép này đều mang dữ liệu nhạy cảm hơn.

### 18.1. Không log raw token

Không ghi:

- `Authorization: Bearer <TOKEN>` hay `Authorization: DPoP <TOKEN>`.
- Form body `token=<OPAQUE_TOKEN>` trong introspection.
- Refresh token hoặc client secret.
- Full DPoP proof JWT hoặc private key.
- Full introspection response nếu chứa subject/client metadata nhạy cảm.
- Query string/URL nếu có credential đi lạc vào đó.

### 18.2. Structured logging theo allowlist

Ví dụ:

```json
{
  "event": "oauth.introspection_completed",
  "request_id": "req-727",
  "rs_client_ref": "orders-api-service",
  "outcome": "inactive",
  "duration_ms": 18,
  "http_status": 200
}
```

Không có `sub`, `username`, email, raw token, `scope` toàn hệ thống hoặc `cnf`.

Nếu Security Operations cần điều tra một credential, có thể dùng một **audit reference/HMAC fingerprint** có quyền kiểm soát và retention giới hạn. Không đưa token fingerprint vào metric label có cardinality cao.

### 18.3. Chỉ cần đếm, không cần danh sách định danh

Để đo tỷ lệ introspection inactive:

```text
oauth_introspection_total{rs="orders",outcome="inactive"} 472
```

Không cần:

```text
oauth_introspection_total{
  token="eyOrOpaqueSecret...",
  username="alice@example.test",
  scope="billing:admin",
  outcome="inactive"
}
```

Metric labels nên có **cardinality thấp** và không lộ credential/PII.

## 19. Response của API nghiệp vụ cũng cần giảm thiểu

Bài học tập trung vào introspection, nhưng **privacy bị phá vỡ nếu RS lại trả credential/metadata trong business API response**.

Sai:

```json
{
  "order_id": "ord-101",
  "status": "paid",
  "debug_auth": {
    "authorization_header": "Bearer <RAW_TOKEN>",
    "introspection": {
      "sub": "internal-user-id",
      "scope": "orders:read payroll:admin",
      "client_id": "payroll-worker"
    }
  }
}
```

Đúng hơn:

```json
{
  "order_id": "ord-101",
  "status": "paid"
}
```

Không echo raw token, client secret, introspection response hoặc policy internals cho caller. Lỗi authorization cũng nên trả thông tin tối thiểu phù hợp với API contract.

### 19.1. Phân biệt response của ba endpoint

| Endpoint | Response tối thiểu theo mục đích |
| --- | --- |
| **Token endpoint** | Credential và metadata cần client dùng đúng token theo RFC 6749/profile; không kèm hồ sơ user ngoài mục đích |
| **Introspection endpoint** | `active` + metadata mà RS caller cần và được phép |
| **Revocation endpoint** | Thông thường `200 OK` không kèm chi tiết token có tồn tại, theo RFC 7009 |
| **Business API** | Chỉ dữ liệu nghiệp vụ caller được phép nhận; không echo thông tin bảo mật nội bộ |

**Không áp một schema response giống nhau lên các endpoint khác mục đích.**

## 20. Độ dài và hình dạng response cũng là dữ liệu

Response minimization không chỉ là field names. Những đặc điểm dưới đây có thể hỗ trợ suy đoán:

- Kích thước response lớn khi token có nhiều quyền đặc biệt.
- Metadata array chứa nhiều resource names nội bộ.
- `username` hoặc `sub` ổn định được lặp lại ở nhiều RS.
- Những error code khác nhau cho token từng tồn tại và token không tồn tại.
- Lookup thời gian khác nhau theo token state.
- Headers/tracing baggage vô tình chứa issuer/tenant/account.
- Optional fields xuất hiện tùy loại người dùng một cách có thể đoán được.

### 20.1. Không cần ép mọi response có kích thước bằng nhau

Không có quy định OAuth chung bắt buộc **constant-size introspection response**. Điều cần là:

- Inactive response **không tiết lộ trạng thái chi tiết**.
- Caller được xác thực/ủy quyền và bị giới hạn rate.
- Không công bố field ngoài policy.
- Xem xét side channel/timing khi threat model yêu cầu.

Đừng tự thêm padding chứa metadata giả vào JSON vì có thể khiến RS hiểu nhầm hoặc tăng bề mặt lỗi schema.

### 20.2. Giới hạn response size

RS nên có giới hạn response body size và schema validation khi nhận dữ liệu từ AS. Nếu AS trả một JSON với hàng nghìn trường/array, RS không nên parse không giới hạn hoặc cache toàn bộ vào memory.

**Giảm response từ AS và đặt bounds ở RS hỗ trợ cả privacy lẫn khả năng chịu lỗi.**

## 21. TypeScript: xây dựng response bằng allowlist theo caller

Đoạn code sau là ví dụ **lớp chiếu metadata tại AS** (*response projection*). Nó nhận **token state có thẩm quyền** và **introspection caller đã xác thực**. Code chỉ hỗ trợ token **single-audience**, vì đó là hợp đồng của ví dụ; AS thực tế có thể mở rộng multi-audience theo policy nhưng không được làm sai nghĩa `aud`.

### 21.1. Kiểu dữ liệu

```typescript
type Binding = "none" | "mtls" | "dpop";

type TrustedCaller = {
  // Caller được xác thực/ủy quyền ở tầng trước, không lấy từ form body.
  resourceServerId: string;
  expectedIssuer: string;
  expectedAudience: string;
  visibleScopes: ReadonlySet<string>;
  needsSubject: boolean;
  needsClientId: boolean;
  binding: Binding;
};

type AuthoritativeTokenState = {
  active: boolean;
  issuer: string;
  audiences: readonly string[];
  grantedScopes: readonly string[];
  expiresAtSeconds: number;
  revokedAtSeconds?: number;
  subjectReference?: string;
  clientId?: string;
  username?: string;
  email?: string;
  tokenId?: string;
  mtlsThumbprint?: string;
  dpopJwkThumbprint?: string;
};

type MinimalIntrospection = {
  active: boolean;
  iss?: string;
  aud?: string[];
  scope?: string;
  exp?: number;
  sub?: string;
  client_id?: string;
  cnf?: { "x5t#S256": string } | { jkt: string };
};
```

Các field `username`, `email` và `tokenId` trong state nhằm minh họa thông tin **có thể tồn tại ở AS nhưng không được tự động đưa ra response**.

### 21.2. Hàm projection

```typescript
function projectIntrospection(
  token: AuthoritativeTokenState | null,
  caller: TrustedCaller,
  nowSeconds: number
): MinimalIntrospection {
  // Precondition: caller đã được AS xác thực và ủy quyền dùng
  // introspection endpoint; nếu chưa, phải từ chối ở tầng trước.
  if (!Number.isFinite(nowSeconds)) {
    throw new Error("Invalid trusted clock");
  }

  if (
    !token ||
    token.active !== true ||
    token.revokedAtSeconds !== undefined ||
    !Number.isFinite(token.expiresAtSeconds) ||
    nowSeconds >= token.expiresAtSeconds ||
    token.issuer !== caller.expectedIssuer
  ) {
    return { active: false };
  }

  // Hợp đồng bài này chỉ chấp nhận token cho một audience.
  // Không suy phép từ client-supplied hint hoặc token prefix.
  if (
    token.audiences.length !== 1 ||
    token.audiences[0] !== caller.expectedAudience
  ) {
    return { active: false };
  }

  if (caller.binding === "mtls" && !token.mtlsThumbprint) {
    return { active: false }; // Không hạ cấp token bound thành Bearer.
  }

  if (caller.binding === "dpop" && !token.dpopJwkThumbprint) {
    return { active: false };
  }

  if (
    caller.binding === "none" &&
    (token.mtlsThumbprint || token.dpopJwkThumbprint)
  ) {
    // Ví dụ dùng route/profile tách biệt, không chấp nhận downgrade.
    return { active: false };
  }

  const response: MinimalIntrospection = {
    active: true,
    iss: token.issuer,
    aud: [token.audiences[0]],
    exp: token.expiresAtSeconds
  };

  // Chỉ scope thật sự được cấp VÀ được phép tiết lộ cho RS này.
  const visibleGrantedScopes = token.grantedScopes.filter(
    (scope) => caller.visibleScopes.has(scope)
  );

  // Trường vắng mặt không được RS tự coi là "mọi quyền".
  if (visibleGrantedScopes.length > 0) {
    response.scope = [...new Set(visibleGrantedScopes)].join(" ");
  }

  if (caller.needsSubject && token.subjectReference) {
    response.sub = token.subjectReference;
  }

  if (caller.needsClientId && token.clientId) {
    response.client_id = token.clientId;
  }

  if (caller.binding === "mtls") {
    response.cnf = { "x5t#S256": token.mtlsThumbprint! };
  }

  if (caller.binding === "dpop") {
    response.cnf = { jkt: token.dpopJwkThumbprint! };
  }

  return response;
}
```

### 21.3. Những điều code cố ý không làm

- Không xác thực introspection client credentials, mTLS hoặc JWT assertions.
- Không tra token store, xác minh grant/client state, `nbf` hay tính AS replica consistency.
- Không kiểm business object/tenant authorization.
- Không kiểm chứng certificate/DPoP proof của request tại RS.
- Không xử lý token đa audience, phân quyền profile phức tạp hoặc consent.
- Không kiểm format/độ dài thumbprint và subject; production phải validate schema.
- Không định nghĩa error HTTP cho AS outage, rate limit hay caller authentication.
- Không tự phân loại dữ liệu cá nhân theo luật của một khu vực cụ thể.

**Đây là một policy projection minh họa**, không phải Authorization Server production đầy đủ. Trong hệ thống thật, việc token “active” hay caller “được phép” cần kết quả từ logic có thẩm quyền ở các lớp trước.

### 21.4. Không dùng output để bỏ kiểm tra tại RS

Dù response có `active:true`, RS vẫn phải xác minh:

- Đúng AS/issuer trust configuration.
- `aud` dành cho RS.
- `scope` đủ cho route.
- `exp`, `nbf` khi profile yêu cầu.
- `cnf` và sender proof nếu cần.
- Principal có quyền trên object/tenant.
- Cache metadata vẫn còn hạn.

Không được suy `scope` thiếu nghĩa “không giới hạn quyền”. Nếu endpoint cần một scope không có, từ chối.

## 22. Unit test policy projection bằng Vitest

### 22.1. Fixture test

```typescript
import { describe, expect, it } from "vitest";

const ordersCaller: TrustedCaller = {
  resourceServerId: "orders-api-instance",
  expectedIssuer: "https://auth.example.test",
  expectedAudience: "orders-api",
  visibleScopes: new Set(["orders:read", "orders:write"]),
  needsSubject: true,
  needsClientId: false,
  binding: "none"
};

const tokenState: AuthoritativeTokenState = {
  active: true,
  issuer: "https://auth.example.test",
  audiences: ["orders-api"],
  grantedScopes: ["orders:read", "payroll:admin"],
  expiresAtSeconds: 1893456900,
  subjectReference: "orders-subject-7",
  clientId: "confidential-orders-client",
  username: "internal-username",
  email: "test@example.test",
  tokenId: "internal-jti-293"
};

const nowSeconds = 1893456030;
```

### 22.2. Những assertions quan trọng

```typescript
describe("minimal OAuth introspection response", () => {
  it("returns only fields allowed for Orders API", () => {
    const result = projectIntrospection(
      tokenState, ordersCaller, nowSeconds
    );

    expect(result).toEqual({
      active: true,
      iss: "https://auth.example.test",
      aud: ["orders-api"],
      scope: "orders:read",
      exp: 1893456900,
      sub: "orders-subject-7"
    });
  });

  it("never exposes username, email or token ID", () => {
    const result = projectIntrospection(
      tokenState, ordersCaller, nowSeconds
    );

    expect(result).not.toHaveProperty("username");
    expect(result).not.toHaveProperty("email");
    expect(result).not.toHaveProperty("jti");
    expect(result).not.toHaveProperty("internal_risk_score");
  });

  it("returns only active=false when revoked", () => {
    const result = projectIntrospection(
      { ...tokenState, revokedAtSeconds: nowSeconds - 1 },
      ordersCaller,
      nowSeconds
    );

    expect(result).toEqual({ active: false });
  });

  it("does not disclose token from another audience", () => {
    const result = projectIntrospection(
      { ...tokenState, audiences: ["billing-api"] },
      ordersCaller,
      nowSeconds
    );

    expect(result).toEqual({ active: false });
  });

  it("rejects token expired exactly at exp", () => {
    const result = projectIntrospection(
      tokenState,
      ordersCaller,
      tokenState.expiresAtSeconds
    );

    expect(result).toEqual({ active: false });
  });

  it("does not downgrade sender-bound token", () => {
    const result = projectIntrospection(
      { ...tokenState, dpopJwkThumbprint: "test-key-jkt" },
      ordersCaller,
      nowSeconds
    );

    expect(result).toEqual({ active: false });
  });
});
```

Những tests này chỉ xác minh **hàm projection**. Cần thêm integration tests để kiểm caller authentication, HTTP serialization, AS permissions, cache, proxy và TLS. Không dùng các chuỗi thumbprint placeholder của unit test thay kết quả mật mã thật.

## 23. Kiểm thử contract ở tầng HTTP

Một contract test nên kiểm cả **body shape, header, lỗi, response size và sự phân tách caller**.

### 23.1. Token active đúng audience

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <ORDERS_RS_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded

token=<FORM_ENCODED_ORDER_TOKEN>
```

Kỳ vọng theo hợp đồng ví dụ:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "active": true,
  "iss": "https://auth.example.test",
  "aud": ["orders-api"],
  "scope": "orders:read",
  "exp": 1893456900,
  "sub": "orders-subject-7"
}
```

### 23.2. Cùng token nhưng caller thuộc RS khác

Giả sử Billing API không được phép introspect Orders token:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <BILLING_RS_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded

token=<FORM_ENCODED_ORDER_TOKEN>
```

Kỳ vọng:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active":false}
```

Không có `sub`, scope Orders, issuer thuộc miền không được phép, thời hạn token hay lý do `wrong_audience` trong body.

### 23.3. Caller credential không hợp lệ

Kỳ vọng lỗi authentication/authorization phù hợp của endpoint; **không trả metadata token**, dù token thực sự active.

### 23.4. Response schema bị mở rộng ngoài ý muốn

Nếu serializer bắt đầu trả `email` hoặc `jti` sau nâng cấp database, **contract test phải thất bại** thay vì chỉ kiểm những field bắt buộc có mặt.

Dùng **exact key allowlist assertions**:

```typescript
const allowedKeys = new Set([
  "active", "iss", "aud", "scope", "exp", "sub"
]);

for (const key of Object.keys(result)) {
  if (!allowedKeys.has(key)) {
    throw new Error("Unexpected introspection field");
  }
}
```

Không log nguyên `result` trong thông báo test thất bại, vì test dữ liệu thật có thể chứa PII.

## 24. Per-RS response projection với nhiều issuer và tenant

Một AS có thể phục vụ nhiều issuer/tenant hoặc kết nối nhiều vùng. Cần tránh **một introspection caller có thể dùng token để học về tenant khác**.

### 24.1. Không tự routing theo chuỗi opaque

Chuỗi opaque không có claims đáng tin cho RS tự parse. Nếu có prefix kỹ thuật để routing, nó vẫn không nên được xem là bằng chứng issuer, user hoặc tenant.

**Endpoint issuer/AS tin cậy phải đến từ cấu hình hoặc discovery đã được xác minh** (ví dụ metadata theo RFC 8414), không từ token chưa xác thực hay header người gọi tự đặt.

### 24.2. Scoped cache theo caller

```text
same raw token T
    Orders caller -> authorized scoped response
    Billing caller -> active=false
```

Nếu AS có internal cache kết quả `active:true` theo token, **lớp response projection vẫn phải chạy lại cho mỗi authenticated caller**. Không lấy “cache full response của Orders” rồi trả nguyên sang Billing.

### 24.3. Cross-tenant tests

- Token tenant A không tiết lộ `sub`/scope cho caller tenant B.
- Token issuer X không được introspect bởi client chỉ được phép issuer Y.
- `client_id` trùng tên ở hai issuer không làm hợp nhất identity.
- Cache keys có issuer, caller, tenant, policy version.
- AS lỗi do lookup tenant không được biến thành `active:true`.
- Subject-scoped pseudonym của Orders không xuất hiện trong response của RS khác nếu policy tách biệt.
- Policy update phải invalidate cached projection theo điều kiện đã định.

## 25. Response minimization và revocation/expiry

**Một response ngắn vẫn có thể sai nếu trạng thái token không chính xác**.

Ví dụ:

```text
10:00:00  AS cấp token T, exp=10:15:00
10:01:00  RS introspect, nhận active=true
10:01:10  AS revoke T thành công
10:01:12  RS còn cache active (TTL 30 giây)
10:01:30  Cache RS hết hạn, introspect lại -> active=false
```

Rủi ro privacy/authorization không chỉ nằm ở field PII; **token bị lộ và còn được chấp nhận sau revoke** vẫn gây rủi ro dữ liệu.

### Bất biến

1. AS phải đánh giá expiry/revocation từ nguồn trạng thái có thẩm quyền.
2. Introspection inactive không kèm lý do nhạy cảm.
3. RS không dùng cache `active:true` quá TTL và `exp`.
4. AS replica lag/invalidation loss phải được đo, không suy revoke tức thời.
5. Metadata profile `cnf` không bị bỏ khỏi cache khi RS phải kiểm binding.
6. Khi introspection unavailable và không còn cache đáng tin, RS không cấp quyền.
7. Không giữ response snapshot dài hơn nhu cầu vận hành chỉ vì “dữ liệu không có email”.

**Privacy minimization không thay thế token lifecycle correctness**.

## 26. Minimize response khi dùng rich authorization và dữ liệu ngữ cảnh

Một số hệ thống sử dụng **rich authorization details** theo **RFC 9396** hoặc thông tin bổ sung phục vụ quyết định tài nguyên.

Ví dụ một grant có thể kèm:

```json
{
  "authorization_details": [
    {
      "type": "payment_initiation",
      "locations": ["https://payments.example.test"],
      "instructedAmount": {
        "currency": "EUR",
        "amount": "100.00"
      },
      "creditorName": "Test Merchant"
    }
  ]
}
```

Đây là ví dụ metadata có thể **đặc biệt nhạy cảm**, không phải trường nền bắt buộc của RFC 7662.

### Nguyên tắc khi hệ thống cần dữ liệu rich authorization

- Chỉ trả đúng **authorization details thuộc resource** mà RS được phép xử lý.
- Giữ đúng semantics của grant và điều kiện giao dịch; không tự sửa amount/payee cho tiện privacy.
- Không gửi cả tài liệu grant hoặc thông tin của các giao dịch khác.
- Cân nhắc gửi **opaque reference** tới policy store có thẩm quyền nếu phù hợp, nhưng phải bảo đảm RS có đủ dữ liệu để quyết định đúng.
- Quản lý retention, logging, cache và audit của dữ liệu giao dịch theo policy riêng.
- Thực hiện contract test: caller khác không nhìn thấy payment metadata.

Không biến introspection thành kênh truyền toàn bộ **user profile, grant history hoặc payment history**.

## 27. Data minimization tại AS, RS và storage

Có ba lớp giảm thiểu khác nhau:

| Lớp | Câu hỏi chính | Ví dụ |
| --- | --- | --- |
| **Collection minimization** | AS có cần thu thập/lưu dữ liệu này không? | Không lưu email trong token record nếu chỉ cần subject reference |
| **Disclosure minimization** | RS caller có cần nhận field này không? | Không trả username/email nếu chỉ kiểm scope |
| **Retention minimization** | Bản sao dữ liệu cần giữ bao lâu? | RS cache 10 giây thay vì log body vĩnh viễn |

Chỉ giảm JSON response mà vẫn **lưu raw token trong nhiều backup và debug dumps** sẽ không giải quyết rủi ro privacy tổng thể.

### 27.1. AS token store

Một lựa chọn kiến trúc là lưu **HMAC lookup ID** thay raw bearer token, cùng trạng thái cấp phát/expiry/revocation và metadata cần thiết. Đây không phải yêu cầu bắt buộc của RFC, nhưng có thể giảm mức độ lộ credential khi dữ liệu bị đọc.

### 27.2. RS principal context

RS không cần mang toàn bộ introspection JSON qua mọi layer. Sau xác minh, có thể tạo context tối thiểu:

```typescript
type AuthorizedRequestContext = {
  trustedIssuer: string;
  scopedSubject?: string;
  authenticatedClientReference?: string;
  grantedScopes: ReadonlySet<string>;
  resourceServerId: string;
};
```

Không đưa raw token, username, email hoặc những scope của resource khác vào context nếu các handler không cần. Nếu cần sender proof mỗi request, nó phải được xác minh ở security boundary trước khi tạo context.

### 27.3. Tránh phản chiếu dữ liệu qua exception

```typescript
// RỦI RO:
throw new Error("Invalid introspection response: " + rawResponseBody);
```

Nó có thể ghi nguyên PII và token metadata vào log. Thay bằng reason enum và request ID, không đính body:

```typescript
throw new Error("INTROSPECTION_SCHEMA_INVALID");
```

Thông tin chi tiết phục vụ điều tra nên nằm trong kênh an toàn có RBAC và retention phù hợp, không được mặc định in toàn bộ JSON.

## 28. Privacy vs observability: cần đo gì mà không biết danh tính?

Các chỉ số vận hành có ích mà không cần thêm PII:

- `introspection_requests_total` theo caller RS và outcome enum.
- Tỷ lệ `active:false`, lỗi schema, caller authentication failure.
- `introspection_latency_seconds` p50/p95/p99.
- `introspection_response_bytes` theo policy profile, quan sát response bỗng phình to.
- `introspection_unexpected_field_total` theo field name được định nghĩa chặt.
- `rs_cache_hit_ratio` và cache TTL distributions.
- `revocation_enforcement_lag_seconds` từ revoke commit tới RS không còn nhận.
- `privacy_policy_version` distribution theo AS/RS instances.
- Số lần trace/log secret redaction thất bại trong test bằng marker.
- Số caller nhận metadata ngoài allowlist (phải bằng 0 theo test/monitor).

### 28.1. Đừng làm metric có cardinality vô hạn

Tránh labels theo `sub`, `jti`, raw token, username, email, DPoP proof `jti` hoặc full request URL.

Ngay cả HMAC fingerprint cũng có thể tạo hàng triệu label và vẫn liên kết activity theo token. **Metric nên biểu diễn xu hướng, không trở thành cơ sở dữ liệu theo dõi cá nhân**.

### 28.2. Khi cần điều tra một request

Dùng `request_id` để nối audit giữa RS và AS trong thời gian giới hạn. Logs phải có quyền truy cập, retention và redaction phù hợp; không gửi raw bearer token sang ticket.

**Minimize không có nghĩa mất hết khả năng điều tra**, mà là cung cấp bằng chứng theo **least privilege**.

## 29. Tình huống thực tế: Orders, Billing và Reports dùng chung AS

**Bối cảnh:**

- AS `https://auth.example.test` phục vụ ba RS.
- Orders API cần subject scoped, audience, scope, expiry.
- Billing API bắt buộc mTLS-bound access token, cần certificate thumbprint.
- Reports API chỉ xử lý Client Credentials, không có user profile.
- Các client đều dùng opaque access token.
- RS có introspection cache TTL khác nhau theo risk profile.

### 29.1. Thiết kế chưa giảm thiểu

AS trả cùng một response cho mọi RS:

```json
{
  "active": true,
  "client_id": "workload-123",
  "sub": "global-user-id",
  "username": "internal-user",
  "email": "user@example.test",
  "aud": ["orders-api", "billing-api", "reports-api"],
  "scope": "orders:read billing:write reports:read",
  "exp": 1893456900,
  "jti": "trace-token-1234",
  "cnf": {
    "x5t#S256": "CERT_THUMBPRINT"
  },
  "billing_customer_ref": "internal-account-777"
}
```

Rủi ro:

1. Reports API nhìn thấy identity user và dữ liệu Billing dù không cần.
2. Mỗi cache/log RS có bản sao metadata vượt mục đích.
3. `jti` và `sub` giúp liên kết hoạt động giữa các dịch vụ.
4. Dễ vô tình hiểu `cnf` là optional và bỏ qua tại Billing.
5. Audience/scope quá rộng làm tăng blast radius nếu token bị lộ.

### 29.2. Thiết kế đề xuất

**Orders API — user-flow token audience hẹp:**

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "aud": ["orders-api"],
  "scope": "orders:read",
  "sub": "orders-scoped-subject",
  "exp": 1893456900
}
```

**Billing API — mTLS-bound token:**

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "aud": ["billing-api"],
  "scope": "payments:read",
  "exp": 1893456900,
  "cnf": {
    "x5t#S256": "BILLING_CERT_THUMBPRINT"
  }
}
```

**Reports API — machine-to-machine:**

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "aud": ["reports-api"],
  "scope": "reports:read",
  "exp": 1893456900
}
```

Đây là **ba token/authorization contexts riêng** trong thiết kế đề xuất, không phải cách cắt một multi-audience token thành những grant mới tùy ý. Khi Reports API cần identity cho workload quota, có thể thêm `client_id` có kiểm soát.

### 29.3. Kiểm thử quyền metadata

- Dùng credential Orders caller introspect Reports token → `active:false` hoặc response theo quyền được cấp, không có user profile.
- Dùng credential Reports caller introspect Billing token → không có certificate/client data của Billing nếu không được phép.
- Billing không nhận token thiếu `cnf` nếu policy bắt buộc mTLS.
- Reports không nhận `email`, `username`, `jti` hoặc internal account ref.
- Logs ở AS/RS không chứa raw token hoặc full introspection JSON.
- Cache key giữa các RS khác nhau.
- Token revoked/hết hạn trả `active:false` theo nguồn trạng thái.
- RS không coi thiếu `scope` là toàn quyền.

## 30. Ma trận kiểm thử response minimization

| # | Kịch bản | Kết quả mong đợi |
| ---: | --- | --- |
| 1 | Token không tồn tại | `{"active":false}`, không thêm metadata |
| 2 | Token đã hết hạn | `{"active":false}`, không thêm `exp`/`sub` |
| 3 | Token đã bị revoke | `{"active":false}`, không có `revoked_at` |
| 4 | Token chưa có hiệu lực | `{"active":false}` theo policy thời gian |
| 5 | Caller được xác thực nhưng không được phép introspect token | `{"active":false}`, không lộ token |
| 6 | Caller authentication sai | Lỗi caller auth, không lộ metadata |
| 7 | AS token store unavailable | 5xx/unavailable, không giả `active:false` |
| 8 | AS rate limiting | 429, RS không parse thành token inactive |
| 9 | HTTP 200 với `active` sai kiểu | RS fail closed |
| 10 | HTTP 200 thiếu `active` | RS fail closed |
| 11 | HTTP 200 active token hợp lệ | Chỉ field allowlist đúng profile |
| 12 | AS thêm cột `email` vào token store | Introspection không tự có `email` |
| 13 | AS thêm cột `internal_risk_score` | Không lộ qua serialization |
| 14 | Caller Orders chỉ cần scope/aud/exp | Không trả username/email/jti |
| 15 | Caller Billing yêu cầu mTLS binding | Trả đúng `cnf.x5t#S256` theo policy |
| 16 | Caller Reports yêu cầu DPoP binding | Trả đúng `cnf.jkt` theo policy |
| 17 | Caller không được phép xem `sub` | Không trả `sub` |
| 18 | Caller cần object-level authorization | Có scoped subject reference phù hợp |
| 19 | Caller không cần `client_id` | Không trả `client_id` |
| 20 | Caller cần `client_id` cho quota | Có thể trả sau policy approval |
| 21 | Scope khác resource không cần thấy | Không bị lộ theo grant/projection policy |
| 22 | Token không có scope route yêu cầu | RS từ chối, không tự coi full access |
| 23 | Token sai audience | Không được tiếp tục quyền tại RS |
| 24 | Token multi-audience | Projection không tự bịa audience hoặc cấp thêm quyền |
| 25 | Issuer khác hoặc tenant khác | Không lộ subject/scope của miền khác |
| 26 | Cache AS trả full metadata từ RS A sang RS B | Test cross-caller isolation phải fail |
| 27 | Cache key chỉ có raw token | Phát hiện lỗi thiết kế/rò credential |
| 28 | Cache TTL vượt `exp` | RS từ chối sử dụng |
| 29 | Cache hit nhưng sender proof sai | RS từ chối theo binding |
| 30 | Cache hit nhưng token đã revoke, còn trong TTL | Đo revocation lag, không kéo dài TTL |
| 31 | AS response không có `exp` trong profile bắt buộc | RS từ chối/đánh dấu protocol error |
| 32 | Introspection response gửi qua HTTP không TLS | Từ chối cấu hình không an toàn |
| 33 | Proxy/cache chia sẻ response giữa callers | Không được xảy ra |
| 34 | HTTP `Cache-Control: no-store` | HTTP intermediary không giữ response |
| 35 | APM tự động ghi request body introspection | Secret redaction test thất bại nếu lộ |
| 36 | Logger RS ghi full introspection JSON | Phải loại bỏ hoặc áp dụng allowlist an toàn |
| 37 | RS echo introspection JSON trong business response | Test API contract thất bại |
| 38 | Exception chứa raw response body | Log/trace privacy test thất bại |
| 39 | Metrics label chứa `sub`/`jti` | Test telemetry policy thất bại |
| 40 | Token fingerprint trong metric label | Test cardinality/privacy thất bại |
| 41 | User-flow token cần scoped subject | RS kiểm object/tenant đúng |
| 42 | Client Credentials token không có user subject | RS không giả user identity |
| 43 | DPoP token `cnf.jkt` bị bỏ | Route bắt buộc DPoP từ chối |
| 44 | mTLS token thiếu `cnf` | Route bắt buộc mTLS từ chối |
| 45 | Profile field allowlist thay đổi giữa AS instances | Canary/contract phát hiện khác schema |
| 46 | Response schema version đổi mà cache cũ chưa hết | Không dùng projection trái policy hiện hành |
| 47 | Caller dùng query `fields=all` | AS không nới field ngoài quyền |
| 48 | Caller tự khai `X-RS-Id=payroll` | Không thay identity đã xác thực |
| 49 | `token_type_hint` bị sai | AS không xem hint là bằng chứng quyền |
| 50 | Rich authorization details thuộc resource khác | Không lộ payment/grant ngoài quyền |
| 51 | Inactive response chứa `reason=revoked` | Contract test thất bại |
| 52 | Revoke một token, RS introspect lại | Không lộ revoke reason/actor |
| 53 | Keyspace cache bị token-random flooding | TTL/size bound/eviction/limit có hiệu lực |
| 54 | RS thiếu business object policy dù có minimal response | Test BOLA vẫn phải từ chối |
| 55 | Caller không có introspection permission | Không nhận PII/token metadata |
| 56 | Upgrade serialization library | Exact-key allowlist tests ngăn field mới lộ |

### Gherkin mẫu

```gherkin
Feature: Minimize OAuth opaque token introspection response

  Scenario: Token không hoạt động không làm lộ danh tính
    Given AS đã xác thực introspection caller
    And token T đã bị thu hồi
    When caller introspect T
    Then response HTTP là 200
    And JSON body chính xác là {"active": false}
    And response không có sub, username, email, exp hoặc reason

  Scenario: Orders chỉ nhận metadata cần thiết
    Given token T active cho orders-api
    And token state có email, username, jti và payroll scope
    And Orders caller chỉ được phép dùng orders:read và scoped sub
    When Orders introspect T
    Then response có active, iss, aud, scope, exp và scoped sub
    And response không có email, username, jti hoặc payroll scope

  Scenario: Caller không được phép introspect token resource khác
    Given Billing token B còn active
    And Orders caller không có quyền biết metadata của B
    When Orders caller introspect B
    Then response là {"active": false}
    And không có subject, client_id hoặc cnf của B

  Scenario: Không xóa metadata bắt buộc cho DPoP
    Given route Reports bắt buộc DPoP-bound access token
    And AS đã cấp token T với cnf.jkt của key K
    When Reports caller introspect T
    Then response chứa cnf.jkt theo hợp đồng
    And RS xác minh proof dùng K trên từng request

  Scenario: AS outage không được coi là token inactive
    Given RS không có introspection cache còn hạn
    And AS không thể truy vấn token store
    When RS yêu cầu introspection
    Then AS trả lỗi hạ tầng hoặc timeout
    And RS không tự suy active=true hoặc active=false có thẩm quyền
    And RS không cho request vào business handler

  Scenario: Schema mới không làm lộ trường mới
    Given token store được bổ sung cột internal_risk_score
    When AS serialize introspection response cho Orders
    Then result chỉ có những key nằm trong field allowlist đã duyệt
    And internal_risk_score không xuất hiện
```

Các kịch bản là **đặc tả kiểm thử**, không phải bộ test executable sẵn có.

## 31. Thay đổi schema và triển khai an toàn

Minimization là policy liên quan cả AS và RS. Một thay đổi schema nên đi qua:

1. **Purpose review:** field mới phục vụ quyết định cụ thể nào?
2. **Risk review:** có làm lộ PII, định danh liên kết hay permission ở RS khác?
3. **Contract versioning:** profile/schema nào thay đổi?
4. **RS compatibility:** RS cũ thiếu field có fail closed hay tự cho phép?
5. **Canary:** triển khai trên ít caller, đo unexpected fields/schema errors.
6. **Cache invalidation:** tránh dùng projection cũ sai policy sau thay đổi.
7. **Security tests:** caller khác, token inactive, AS errors, binding.
8. **Observability:** response size, unexpected field counters, logs.
9. **Rollback:** không chuyển sang serializer toàn bộ token state khi thiếu metadata.
10. **Owner approval:** lưu bằng chứng và thời hạn review.

### 31.1. Cách vận hành shadow mode không làm lộ metadata

Để đánh giá “nếu giảm field thì RS có thiếu dữ liệu không?”, AS có thể so sánh **danh sách key** được các profile cần, thay vì phát đồng thời response full và minimized cho RS.

```text
current_internal_metadata_keys:
    [active, iss, aud, scope, exp, sub, email, username, jti]

approved_rs_projection_keys:
    [active, iss, aud, scope, exp, sub]

shadow_check:
    - Kiểm field bắt buộc của RS có đủ không?
    - Ghi metric số unexpected/missing fields (không ghi giá trị)
    - Không xuất full response sang logs hoặc RS khác
```

**Shadow mode phải bảo toàn trust boundary**: dữ liệu full dùng để so sánh vẫn có thể là dữ liệu nhạy cảm và không được truyền ra một pipeline không đủ quyền.

## 32. Những sai lầm phổ biến

| Sai lầm | Rủi ro | Cách đúng |
| --- | --- | --- |
| Trả nguyên database row thành JSON | Schema mới tự lộ dữ liệu | Dùng explicit field allowlist |
| Trả `email`, `username` cho mọi RS | PII và cross-service correlation | Chỉ trả khi có mục đích/quyền, ưu tiên API riêng |
| Trả `jti` để “debug cho tiện” | Token tracking vượt mục đích | Request ID/audit riêng |
| Inactive token trả `reason=revoked` | Token-state oracle | Chỉ `active:false` |
| Sai client credential vẫn trả token metadata | Lộ dữ liệu cho caller không được phép | Xác thực caller trước |
| AS timeout giả thành `active:false` | Negative cache sai, lỗi vận hành bị che | Unavailable/error tách riêng |
| AS timeout giả thành `active:true` | Fail-open, vượt quyền | Không cấp quyền nếu thiếu bằng chứng |
| Chỉ trả `active:true` và RS bỏ check scope/aud | Privilege escalation | Giữ minimum sufficient evidence |
| Không trả `cnf` cho DPoP/mTLS route | Hạ cấp sender constraint | Trả binding metadata cần thiết |
| Cho RS tùy chọn `fields=all` | Caller tự nâng quyền metadata | Server-side policy |
| Tin `X-RS-Id` hoặc `X-Tenant` công khai | Cross-tenant disclosure | Caller identity từ auth đã xác minh |
| Token cache key chỉ raw bearer token | Rò credential/trộn policy | HMAC key + caller/issuer/policy namespace |
| Cache full response cho mọi RS | Cross-resource metadata leak | Scoped projection/cache isolation |
| RS cache active vượt `exp` | Token hết hạn vẫn được dùng | TTL bounded by expiry |
| HTTP proxy cache introspection body | Lộ metadata giữa callers | TLS, cache directives, private storage policy |
| Logger ghi full AS response | PII phát tán sang SIEM/vendor | Structured allowlist logging |
| Metric label chứa `sub` hoặc `jti` | Cardinality/tracking | Label ít chiều, safe enums |
| Cắt `aud` nhưng RS không biết đúng resource | Cross-resource authorization risk | Issuer attestation/policy đúng nghĩa |
| Cắt `scope` và mặc định full access | Bỏ qua phân quyền | Missing scope → deny nếu route cần |
| Có pseudonym thì coi dữ liệu vô danh | Rủi ro liên kết vẫn còn | Review linkability, retention |
| Tăng field để “phục vụ tương lai” | Mở rộng disclosure không có mục đích | Review từng field theo nhu cầu hiện tại |
| Response ngắn nhưng chứa raw token | Credential exposure nghiêm trọng | Tuyệt đối không echo token |
| Chỉ test field presence, không test field absence | Không phát hiện rò trường mới | Exact schema allowlist tests |
| Bỏ qua dữ liệu trong cache/log vì “chỉ nội bộ” | Internal disclosure/backup leakage | Least privilege toàn pipeline |

## 33. Checklist thiết kế Minimize response

### Authorization Server

- [ ] Có xác thực và ủy quyền caller của introspection endpoint.
- [ ] Có policy RS/audience/tenant/profile do server kiểm soát.
- [ ] Token inactive trả `{"active":false}` không kèm metadata nhạy cảm.
- [ ] Token active chỉ trả field cần thiết cho RS caller được phép.
- [ ] Không tự động serialize token/grant database row.
- [ ] Không trả raw token, refresh token, client secret hoặc private key.
- [ ] Không trả PII/username/email nếu RS không có mục đích đã duyệt.
- [ ] Không thêm `jti`, authorization details hoặc internal flags theo mặc định.
- [ ] `scope`/`aud` được trả đúng semantics và phạm vi resource.
- [ ] Token bound mTLS/DPoP có `cnf` đúng profile khi RS cần.
- [ ] HTTP caching/transport policy được định nghĩa và kiểm chứng.
- [ ] Tách token inactive khỏi lỗi authentication, throttling và outage.
- [ ] Log và APM có structured allowlist, không chứa raw input/response.
- [ ] Schema policy có version, owner, test và review.

### Resource Server

- [ ] Chỉ tin AS/introspection endpoint và caller context đã xác minh.
- [ ] Kiểm `active===true`, không coi HTTP 200 là active.
- [ ] Kiểm issuer, audience, scope, expiry và object/tenant policy.
- [ ] Nếu thiếu metadata bắt buộc, fail closed thay vì tự suy quyền.
- [ ] Kiểm mTLS/DPoP proof trên từng request khi profile yêu cầu.
- [ ] Không ghi full introspection response vào business logs/exception.
- [ ] Không echo token/metadata trong API response.
- [ ] Introspection cache tách issuer, RS caller, tenant, policy version.
- [ ] Không giữ active cache quá TTL hoặc `exp`.
- [ ] Phân biệt verified inactive với AS unavailable, 429, 503.
- [ ] Không đưa `sub`/`jti`/token fingerprint vào metric labels tùy tiện.
- [ ] Có test cross-audience và cross-tenant data isolation.

### Kiểm thử và vận hành

- [ ] Có exact-key allowlist tests cho active responses.
- [ ] Có test inactive response **chỉ** `active:false`.
- [ ] Có test token của resource khác không lộ metadata.
- [ ] Có test schema upgrade không làm tự rò field mới.
- [ ] Có test AS outage/caller credential sai/rate limit.
- [ ] Có test mTLS/DPoP `cnf` không bị cắt bỏ.
- [ ] Có kiểm tra logs, traces, cache, CDN và vendor export bằng test token.
- [ ] Có monitoring response size/field count, schema errors, revoke lag.
- [ ] Có data retention/review định kỳ cho caches, logs, backups.
- [ ] Có risk owner và quy trình phê duyệt thêm field.

## 34. Câu hỏi tự kiểm tra

1. Vì sao opaque access token không tự bảo đảm riêng tư cho introspection response?
2. Trường nào là bắt buộc trong RFC 7662 introspection JSON?
3. Đối với token inactive, những metadata nào không nên xuất hiện và vì sao?
4. Vì sao HTTP 200 từ introspection không đủ chứng minh token active?
5. Khi AS timeout, có được trả `active:false` để “giảm rò rỉ” không?
6. Khi caller chưa xác thực được, AS có phải trả `active:false` như token invalid không?
7. “Minimum sufficient evidence” khác “trả càng ít field càng tốt” ở điểm nào?
8. Vì sao Orders API không nhất thiết cần `username`/email của user?
9. Khi nào RS cần `sub` để kiểm object ownership?
10. Vì sao `sub` dạng UUID vẫn có thể gây cross-service correlation?
11. `client_id` nên được giữ khi nào trong Client Credentials flow?
12. Có thể giới hạn audience từ khi cấp token thế nào để giảm metadata?
13. Vì sao không được tự thêm scope/audience từ input caller khi tạo projection?
14. Nếu endpoint bắt buộc DPoP, có thể bỏ `cnf.jkt` để response ngắn hơn không?
15. Vì sao cache introspection không được gộp mọi RS dưới một key raw token?
16. Tại sao `Cache-Control: no-store` không tự ngăn logger/APM giữ dữ liệu?
17. Nếu RS cache `active:true` trước revoke, có thể còn chấp nhận token trong khoảng nào?
18. Vì sao negative cache không được lưu HTTP 503 như `active:false`?
19. Một test nào chứng minh AS không lộ PII khi thêm cột mới vào database?
20. Vì sao unit test projection không thay thế contract test caller authentication?
21. Khi nào rich authorization details có thể là dữ liệu nhạy cảm?
22. Vì sao không nên đưa `jti` hoặc HMAC token fingerprint vào metric label?
23. Điều kiện nào cho phép thêm một field mới vào introspection response?
24. Làm cách nào giảm dữ liệu mà vẫn giữ khả năng kiểm tra issuer, scope và object authorization?
25. Khi đổi AS/RS schema hoặc cache policy, những test và owner nào cần tham gia review?

## 35. Ghi nhớ

**Minimize response** trong OAuth opaque token là **giảm thiểu metadata theo nhu cầu được ủy quyền**, không chỉ rút ngắn JSON. **Authorization Server** cần xác thực caller, kiểm quyền với token cụ thể, rồi trả **`active` bắt buộc** và **chỉ những trường Resource Server thật sự cần để bảo vệ API**.

Đối với token không hoạt động, **`{"active":false}`** giúp tránh tiết lộ lý do và danh tính gắn với credential. Đối với token active, `iss`, `aud`, `scope`, `exp`, `sub`, `client_id` hoặc `cnf` **có thể cần tùy profile**, nhưng không mặc định trả `username`, email, `jti`, grant internals hay metadata của resource khác.

**Không hy sinh authorization correctness cho response ngắn.** Nếu RS cần audience, scope, expiry hoặc sender binding mà response thiếu, RS phải fail closed theo hợp đồng; không được coi `active:true` là quyền truy cập vô hạn. Introspection cache, logs, APM, business responses và metrics cũng phải theo nguyên tắc **least disclosure**.

Một triển khai tốt kết hợp **per-caller field allowlist, strict schema, tenant/audience isolation, privacy-aware cache keys, transport protection, redaction, exact-key contract tests và review định kỳ**. Mỗi trường dữ liệu phải có **mục đích, người nhận, thời hạn giữ và owner** rõ ràng.

### Tài liệu chuẩn tham khảo

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active` bắt buộc, metadata tùy chọn, caller authorization, inactive response và caching.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): OAuth client, access/refresh tokens, scope và token endpoint.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer credential, truyền qua Authorization header và lỗi Resource Server.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): thu hồi token; response không nên trở thành oracle trạng thái token.
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414): discovery và endpoint metadata trong trust model.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): cấp access token với resource/audience giới hạn.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): `cnf.x5t#S256` trong sender-constrained token.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): `cnf.jkt`, DPoP proof, sender binding và replay protection.
- [RFC 7638 — JSON Web Key (JWK) Thumbprint](https://www.rfc-editor.org/rfc/rfc7638): cách tính JWK thumbprint dùng cho DPoP.
- [RFC 9396 — OAuth 2.0 Rich Authorization Requests](https://www.rfc-editor.org/rfc/rfc9396): authorization details có thể chứa dữ liệu nghiệp vụ nhạy cảm.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): khuyến nghị bảo mật OAuth hiện đại.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): giảm thiểu dữ liệu nhạy cảm trong log.
- [OWASP REST Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html): bảo vệ API và xử lý thông tin nhạy cảm.

*Các field allowlists, mốc thời gian, pseudonymization, TypeScript/Vitest, cache keys và chính sách retention trong bài là ví dụ kiến trúc. Hệ thống thực tế phải xác minh hợp đồng AS–RS, quyền của caller, profile token và yêu cầu bảo mật/quyền riêng tư trước khi áp dụng.*
