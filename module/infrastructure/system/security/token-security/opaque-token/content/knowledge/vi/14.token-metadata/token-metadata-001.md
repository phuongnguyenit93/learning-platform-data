# Metadata của token trong OAuth 2.0 và hệ thống opaque access token

## 1. Metadata của token là gì?

Trong OAuth 2.0, **access token** là thông tin Client sử dụng để gọi **Resource Server (RS)**. Chuỗi access token không phải toàn bộ câu chuyện: để quyết định một request có được phép hay không, hệ thống còn cần những dữ liệu diễn tả **ai cấp token, token được cấp cho ai và API nào, được làm gì, còn hiệu lực đến khi nào và có bị thu hồi không**. Những dữ liệu đó được gọi chung là **token metadata**.

Ví dụ Client gửi:

```http
GET /v1/tasks HTTP/1.1
Host: tasks-api.example.com
Authorization: Bearer opq_n4R7_demo
```

`opq_n4R7_demo` chỉ là một **opaque access token minh họa**. Nhìn chuỗi này, RS không thể tự kết luận người dùng là ai, scope là gì hay token đã hết hạn hay chưa. Authorization Server (AS) có thể liên kết token với metadata:

```json
{
  "active": true,
  "client_id": "tasks-web",
  "sub": "user-42",
  "scope": "tasks:read",
  "aud": "https://tasks-api.example.com",
  "iss": "https://auth.example.com",
  "iat": 1893455700,
  "exp": 1893456000,
  "token_type": "Bearer"
}
```

RS nhận metadata đó từ một nguồn **đã được xác thực và đáng tin**, thường qua **token introspection** theo RFC 7662, rồi mới kiểm tra API đang gọi có đúng audience, đủ scope và đủ quyền trên tài nguyên cụ thể không.

Trong module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**, metadata là chiếc cầu nối giữa việc **phát hành token, introspection, phân quyền, thời hạn, thu hồi, caching và khả năng chịu lỗi**. Không phân biệt đúng nguồn và ý nghĩa metadata có thể khiến RS chấp nhận token cấp cho API khác, tin một quyền đã hết hiệu lực hoặc nhầm một lỗi introspection thành token hợp lệ.

> **Nguyên tắc:** Metadata hữu ích cho bảo mật chỉ khi nó đến từ nguồn tin cậy, được diễn giải đúng hợp đồng và còn đủ mới. Biết `scope`, `aud` hay `exp` không có nghĩa request được phép nếu chưa kiểm tra toàn bộ chính sách truy cập.

## 2. Metadata không đồng nghĩa với giá trị token

Cần tách ba đối tượng:

| Đối tượng | Ví dụ | Ai sử dụng? |
|---|---|---|
| **Giá trị access token** | `opq_n4R7_demo` | Client giữ và gửi tới RS; là bí mật cần bảo vệ nếu token thuộc loại Bearer. |
| **Metadata về token** | `scope`, `aud`, `client_id`, `exp`, trạng thái thu hồi | AS quản lý; RS nhận phần được phép tiết lộ để xác minh và phân quyền. |
| **Chính sách sử dụng token** | `GET /tasks` cần `tasks:read` và quyền trên project | AS quyết định giới hạn cấp quyền; RS thực thi policy theo route, subject, tenant và đối tượng. |

**Opaque** mô tả đặc tính biểu diễn: RS không nên suy luận metadata từ cấu trúc chuỗi token. Một AS có thể triển khai opaque dưới dạng **reference token** liên kết với bản ghi server-side, nhưng không phải mọi opaque token đều bắt buộc lưu thành một row database.

**JWT** là định dạng token có cấu trúc claims. Nếu JWT được ký, payload thông thường **có thể đọc được**, nhưng RS chỉ được tin claims sau khi xác minh chữ ký, issuer, audience, thời hạn và token profile. Một JWT access token không phải ID token, dù hai loại đều có thể được biểu diễn bằng JWT.

**Bearer** là kiểu sử dụng token: bên sở hữu chuỗi có thể trình nó để truy cập nếu các điều kiện còn thỏa. Opaque hay JWT **không tự bảo đảm** chống việc token bị sao chép và sử dụng lại.

### 2.1. Vị trí metadata tồn tại trong hệ thống

Token metadata có thể xuất hiện ở **bốn vị trí**, với độ tin cậy và quyền truy cập khác nhau:

1. **Dữ liệu nội bộ AS/token store:** trạng thái và liên kết cấp quyền, có thể chứa `grant_id`, `revoked_at`, mức rủi ro và audit metadata.
2. **Token response cho Client:** các trường như `token_type`, `expires_in`, `scope` theo hợp đồng OAuth; không phải bản sao toàn bộ token store.
3. **Introspection response cho RS:** `active` và các trường được AS cho phép công bố theo RFC 7662.
4. **JWT access token claims:** một tập metadata được AS phát hành trong token đã ký và RS kiểm tra theo profile, ví dụ RFC 9068.

Không nên đồng nhất bốn dạng này. Ví dụ `revoked_at` có thể là field **nội bộ** của AS nhưng introspection tiêu chuẩn chỉ cần trả `{"active":false}`; không cần tiết lộ thời điểm và lý do thu hồi cho mọi RS.

## 3. Tổng quan các trường metadata quan trọng

| Trường / khái niệm | Ngữ nghĩa chính | Ví dụ | Điểm RS phải lưu ý |
|---|---|---|---|
| **`active`** | AS đánh giá token đang hoạt động. | `true` | Boolean bắt buộc trong **introspection response**, không phải điều kiện đủ để cho phép API. |
| **`iss`** | Issuer/AS đã phát token. | `https://auth.example.com` | Chỉ chấp nhận issuer tin cậy theo cấu hình/hợp đồng. |
| **`aud`** | API/tài nguyên đích được phép nhận token. | `https://tasks-api.example.com` | So với **expected audience của RS**; có thể là chuỗi hoặc danh sách chuỗi theo profile. |
| **`scope`** | Quyền OAuth đã cấp cho token. | `tasks:read tasks:write` | Parse thành tập phần tử chính xác; không so chuỗi con. |
| **`sub`** | Subject gắn với token. | `user-42` | Ngữ nghĩa phụ thuộc grant/profile; không luôn là người dùng cuối. |
| **`client_id`** | Client nhận token. | `tasks-web` | Khác subject; hỗ trợ phân quyền theo Client và điều tra. |
| **`token_type`** | Cách sử dụng token, ví dụ Bearer. | `Bearer` | Phải tương thích với cơ chế RS chấp nhận. |
| **`exp`** | Thời điểm hết hạn tuyệt đối. | `1893456000` | Thường là Unix epoch **giây**; không cache trạng thái dương qua deadline. |
| **`iat`** | Thời điểm phát hành. | `1893455700` | Không thay cho `exp`. |
| **`nbf`** | Chưa được chấp nhận trước thời điểm này. | `1893455700` | Nếu có, kiểm thời điểm và clock skew có giới hạn. |
| **`jti`** | Định danh token khi AS cung cấp. | `token-id-42` | Không phải mặc nhiên chính chuỗi Bearer; không tự tạo cơ chế revocation. |
| **`username`** | Tên/định danh dễ đọc theo AS. | `alice` | Không dùng như khóa định danh tin cậy nếu chưa có hợp đồng. |
| **`grant_id` / `revoked_at`** | Trạng thái/quyền liên kết nội bộ của AS. | `grant-17` / timestamp | Không phải trường bắt buộc của RFC 7662; tránh rò dữ liệu vận hành. |
| **Tenant / permission version** | Ràng buộc bổ sung của ứng dụng. | `tenant-17`, `8` | Chỉ tin khi nguồn, schema, cập nhật và ý nghĩa đã được AS–RS thống nhất. |
| **Sender binding** | Metadata ràng buộc token với khóa/chứng chỉ khi profile hỗ trợ. | `cnf` theo profile | RS còn phải kiểm **bằng chứng sở hữu khóa** (mTLS/DPoP), không chỉ đọc claim. |

**Ranh giới tiêu chuẩn:** Theo RFC 7662, chỉ `active` là trường **bắt buộc** trong introspection response. Các metadata còn lại là **tùy chọn theo tiêu chuẩn**. Tuy nhiên RS có thể **bắt buộc** `aud`, `scope`, `exp` hoặc `iss` theo hợp đồng tích hợp của chính hệ thống. Nếu thiếu field mà policy yêu cầu, phải từ chối/đánh dấu lỗi tích hợp, không tự mở rộng quyền.

## 4. Phân nhóm metadata theo trách nhiệm

### 4.1. Metadata định danh và nguồn phát hành

Các giá trị như `iss`, `client_id`, `sub` giúp trả lời:

- Token được AS nào phát hành?
- Client OAuth nào được cấp?
- Subject được biểu diễn là người dùng, service hay chủ thể nào?
- Token thuộc tenant/realm nào theo hợp đồng?

**Issuer không thay audience:** hai API có thể tin cùng AS nhưng không được dùng token của nhau. **Client ID không thay subject:** một confidential Client có thể hành động thay người dùng qua Authorization Code, nhưng với Client Credentials, quyền thường thuộc về service.

Ví dụ:

```json
{
  "active": true,
  "iss": "https://auth.example.com",
  "client_id": "batch-reporter",
  "scope": "reports:read",
  "aud": "https://reports-api.example.com"
}
```

Phản hồi không có `sub` vẫn có thể phù hợp với một hợp đồng introspection cụ thể. RS không nên tự tạo `sub=user-unknown` rồi áp dụng quyền người dùng; cần chính sách riêng cho service nếu token đại diện Client.

### 4.2. Metadata ủy quyền

- **`scope`:** phạm vi hành động đã được AS cấp cho Client.
- **`aud`:** tài nguyên/API đích.
- **Tenant/organization context:** giới hạn nghiệp vụ theo tổ chức nếu có hợp đồng.
- **Grant context:** trạng thái cấp quyền, consent hoặc delegation; thường chỉ giữ nội bộ AS nếu RS không cần.

Ví dụ `scope=tasks:read` không tự cho phép đọc **mọi** task. RS còn phải xét quyền trên task, dự án và tenant.

### 4.3. Metadata thời gian và vòng đời

- `iat`: thời điểm AS phát token.
- `nbf`: chưa dùng được trước thời điểm được phép.
- `exp`: thời điểm hết hạn tự nhiên.
- Revocation/grant status: khiến token bị từ chối **trước `exp`**.
- Introspection cache timestamp: lúc RS nhận bằng chứng xác minh; **không phải `iat` của token**.

Không dùng `iat` tự tính “token vẫn sống” khi AS đã trả `active=false`. Token còn hạn có thể đã bị thu hồi hoặc không được phép sử dụng ở audience đang gọi.

### 4.4. Metadata vận hành và truy vết

Các trường như `jti`, internal token ID, grant family ID, policy version, issuer partition và audit reason giúp AS thu hồi, kiểm toán, xử lý sự cố. **Không phải mọi trường vận hành đều nên đưa cho Client hay RS**.

Ví dụ nội bộ có thể cần `revocation_reason=compromised_client` nhưng phản hồi introspection cho token không hoạt động chỉ là `{"active":false}` để tránh tiết lộ trạng thái bảo mật nhạy cảm.

## 5. Metadata được hình thành khi phát hành token

AS phải cấp token dựa trên **quyết định ủy quyền đã được xác thực**, không tin nguyên các tham số do Client tự đề nghị.

Một authorization request có thể chứa:

```text
client_id = tasks-web
requested_scope = tasks:read tasks:write
resource = https://tasks-api.example.com
```

Nhưng nếu AS chỉ cho Client quyền đọc, metadata token phải phản ánh **granted scope** thực tế:

```text
granted_scope = tasks:read
approved_audience = https://tasks-api.example.com
issued_at = trusted AS time
expires_at = issued_at + policy lifetime
```

Các giới hạn có thể đến từ: client registration, grant type, user consent, tenant policy, trạng thái tài khoản, audience đã phê duyệt và giới hạn scope nhạy cảm.

### 5.1. Vòng đời metadata từ AS tới RS

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant AS as Authorization Server
    participant TS as Token state/store
    participant RS as Resource Server
    C->>AS: OAuth grant + requested scope/resource
    AS->>AS: Xác minh grant, Client và quyết định cấp quyền
    AS->>TS: Liên kết token với granted scope/aud/exp/trạng thái
    AS-->>C: Opaque access token + token response metadata
    C->>RS: Gọi API với Bearer opaque token
    RS->>AS: Introspection qua TLS, RS được xác thực
    AS->>TS: Đánh giá hạn, revocation, grant và quyền tiết lộ
    TS-->>AS: Trạng thái/token metadata nội bộ
    AS-->>RS: active, scope, aud, iss, exp... theo policy
    RS->>RS: Kiểm token và quyền trên request
    RS-->>C: 2xx / 401 / 403 / lỗi dịch vụ
```

AS cần đảm bảo token vừa trả cho Client có thể được RS xác minh theo hợp đồng. Nếu phát token rồi chưa commit trạng thái ở Token Store, RS có thể nhận `active=false` trong một khoảng ngắn dù Client vừa được cấp token thành công.

### 5.2. Mẫu dữ liệu nội bộ của AS

Bản ghi minh họa, **không phải schema được RFC quy định**:

```yaml
tokenRecord:
  token_digest: "<secure-digest-not-raw-token>"
  token_kind: access_token
  client_id: tasks-web
  subject_id: user-42
  issuer: https://auth.example.com
  audiences:
    - https://tasks-api.example.com
  granted_scopes:
    - tasks:read
  issued_at: 1893455700
  not_before: 1893455700
  expires_at: 1893456000
  revoked_at: null
  grant_id: grant-17
  tenant_id: tenant-17
  policy_version: 8
```

Ở đây `token_digest`, `grant_id`, `tenant_id` và `policy_version` là các chi tiết **do hệ thống tự thiết kế**. Opaque token có thể được lưu dưới dạng reference token hoặc cách triển khai khác. Nếu chọn lưu hash/HMAC để tránh giữ token thô, cần thiết kế entropy, khóa, so khớp và khả năng xoay khóa phù hợp.

**Không suy ra scope từ tên Client** khi introspect: `client_id=tasks-web` chỉ định danh Client, còn `granted_scopes` phản ánh quyền của **lần cấp token cụ thể**. Cùng Client có thể nhận nhiều token với scope/audience khác nhau.

## 6. Metadata trong phản hồi token endpoint cho Client

OAuth 2.0 token response và introspection response là **hai giao diện khác nhau**. AS có thể trả cho Client:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "opq_n4R7_demo",
  "token_type": "Bearer",
  "expires_in": 300,
  "scope": "tasks:read",
  "refresh_token": "rt_Y8_demo"
}
```

Ý nghĩa:

- **`access_token`:** giá trị Client dùng để gọi RS, phải được bảo vệ.
- **`token_type`:** kiểu dùng token; `Bearer` là ví dụ phổ biến.
- **`expires_in`:** thời gian hiệu lực được thông báo cho Client tính bằng **giây**, không phải epoch timestamp.
- **`scope`:** phạm vi **được cấp**. Theo RFC 6749, khi khác phạm vi Client đã yêu cầu, AS phải đưa `scope` trong token response.
- **`refresh_token`:** nếu được cấp, dùng tại token endpoint để xin access token mới; không gửi tới RS.

**Không nên đưa tất cả metadata nội bộ** như `revoked_at`, security risk score, token digest hay permission audit vào token response. Client thường chỉ cần thông tin phục vụ cách sử dụng token và lập lịch refresh.

### 6.1. `expires_in` khác `exp`

| Trường | Vị trí điển hình | Ví dụ | Cách hiểu |
|---|---|---|---|
| `expires_in` | Token response | `300` | Duration: số **giây** AS báo Client. |
| `exp` | Introspection/JWT claims | `1893456000` | Absolute time: Unix epoch **giây**. |
| `iat` | Metadata/claims | `1893455700` | Thời điểm phát hành theo epoch giây. |

Trong ví dụ, `exp - iat = 300` giây, nhưng **không được dùng phép trừ này như quy tắc luôn đúng**: AS có thể thu hồi token sớm, dùng `nbf`, có chính sách riêng hoặc không cung cấp `iat`.

Client không thể kéo dài token bằng cách đổi `expires_in` ở bộ nhớ, cookie hay header gửi RS. **AS mới là nguồn quyết định hiệu lực**, còn RS thực thi xác minh theo hợp đồng.

## 7. Metadata trong token introspection response

**Token introspection** (RFC 7662) là cách tiêu biểu để RS kiểm tra opaque access token. RS gửi token đến AS qua HTTPS và xác thực với endpoint theo cơ chế AS hỗ trợ.

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <credentials-rieng-cua-RS>
Content-Type: application/x-www-form-urlencoded

token=opq_n4R7_demo&token_type_hint=access_token
```

`token_type_hint` là **gợi ý** để AS tối ưu xử lý, không phải bằng chứng token thuộc đúng loại. Giá trị Basic trong ví dụ là placeholder, không có credential thực.

AS có thể trả:

```json
{
  "active": true,
  "client_id": "tasks-web",
  "sub": "user-42",
  "scope": "tasks:read",
  "aud": "https://tasks-api.example.com",
  "iss": "https://auth.example.com",
  "iat": 1893455700,
  "exp": 1893456000,
  "token_type": "Bearer"
}
```

Phản hồi này chứa **metadata được AS cho phép tiết lộ tại thời điểm kiểm tra**, không nhất thiết là toàn bộ token record.

### 7.1. `active` là trường bắt buộc

Theo RFC 7662, introspection response phải có **`active` kiểu Boolean**:

- `active=true`: AS đánh giá token hoạt động theo chính sách và quyền truy cập thông tin của bên gọi introspection.
- `active=false`: token không được chấp nhận ở góc nhìn AS/bên gọi đó. Không suy ra chắc là đã hết hạn, bị thu hồi, chưa từng tồn tại hay bị ẩn vì chính sách.

Ví dụ:

```json
{
  "active": false
}
```

**HTTP 200 cùng `active=false` là một kết quả introspection hợp lệ**, không phải lỗi hạ tầng. AS thường hạn chế các field khác khi `active=false` để tránh rò thông tin.

**Sai kiểu dữ liệu:** `{"active":"true"}`, `{"active":1}` hoặc thiếu `active` không đáp ứng schema; RS phải fail closed. Không ép chuỗi hay số về Boolean để “tăng tương thích”.

### 7.2. Các metadata khác là tùy chọn theo RFC

`scope`, `client_id`, `username`, `token_type`, `exp`, `iat`, `nbf`, `sub`, `aud`, `iss`, `jti` là các metadata tiêu biểu mà AS **có thể** trả. Hệ thống cần định nghĩa **contract riêng**: những trường RS bắt buộc để bảo vệ API, kiểu giá trị, cách so khớp, cách xử lý thiếu dữ liệu.

Ví dụ RS Tasks API luôn yêu cầu audience và scope:

```yaml
# Contract nội bộ minh họa, không phải schema RFC 7662
introspectionContract:
  trustedAS: https://auth.example.com
  expectedAudience: https://tasks-api.example.com
  requireActiveBoolean: true
  requireAudience: true
  requireScope: true
  requireExpiration: true
  acceptedTokenType: Bearer
```

Nếu AS trả `active=true` nhưng **thiếu `aud`** trong khi RS bắt buộc audience, RS phải **từ chối theo policy và báo sai hợp đồng tích hợp**; không mặc định token dùng được tại mọi API.

### 7.3. Introspection HTTP lỗi là trạng thái khác

Nếu AS trả HTTP 5xx, timeout, lỗi TLS, HTTP 401 do credentials của RS sai, response HTML hoặc JSON không parse được, RS **chưa có metadata đáng tin để đánh giá token**.

| Tình huống | Ý nghĩa | Hướng xử lý RS |
|---|---|---|
| HTTP thành công, `active=true` và metadata đủ | Có dữ liệu để xác minh và xét quyền. | Kiểm issuer, audience, thời hạn, scope, quyền nghiệp vụ. |
| HTTP thành công, `active=false` | Token không được AS chấp nhận. | Từ chối token, thường `401`. |
| Timeout/5xx/TLS lỗi | Không thể xác minh token ở thời điểm đó. | **Fail closed**; dùng cache còn hợp lệ nếu policy cho phép, nếu không trả lỗi dịch vụ như `503`. |
| HTTP 401 tại introspection endpoint | RS có thể chưa xác thực đúng với AS. | Báo lỗi cấu hình/credential; **không tự kết luận token của Client đã bị thu hồi**. |
| JSON thiếu `active` hoặc sai kiểu | Phản hồi không đáp ứng schema. | Fail closed, giám sát lỗi hợp đồng. |

## 8. Scope: metadata xác định quyền nhưng không thay chính sách nghiệp vụ

`scope` trong introspection thường là chuỗi gồm các token scope **phân cách bằng dấu cách**:

```json
{
  "active": true,
  "scope": "tasks:read tasks:write"
}
```

RS nên parse thành **tập scope** và so khớp **đúng phần tử**. Không dùng `scope.includes("tasks:read")` vì có thể nhận nhầm `tasks:read-all`.

| API | Required scope | Metadata token | Kết luận scope |
|---|---|---|---|
| `GET /v1/tasks` | `tasks:read` | `tasks:read` | Đủ scope. |
| `POST /v1/tasks` | `tasks:write` | `tasks:read` | Thiếu scope. |
| `DELETE /v1/tasks/{id}` | `tasks:delete` | `tasks:read tasks:write` | Thiếu scope. |
| `GET /v1/tasks` | `tasks:read` | `tasks:read-all` | Không khớp nếu không có rule bao hàm riêng. |

**Scope không phải role, permission hay ownership**. Token có `tasks:read` chưa chứng minh người dùng có quyền đọc task của dự án khác. RS phải kiểm thêm chính sách trên đối tượng.

**Requested scope không phải granted scope.** Client có thể xin `tasks:read tasks:write`, nhưng AS chỉ cấp `tasks:read`. Metadata của token phải phản ánh quyền **đã cấp**, không chỉ danh sách Client từng yêu cầu.

## 9. Audience: metadata xác định nơi token được phép dùng

**Audience (`aud`)** chỉ ra API/tài nguyên đích của token; **issuer (`iss`)** chỉ ra ai cấp token. Không thay hai khái niệm cho nhau.

Giả sử cùng một AS phát token cho Tasks API và Billing API:

```text
trusted_issuer       = https://auth.example.com
tasks_expected_aud   = https://tasks-api.example.com
billing_expected_aud = https://billing-api.example.com
```

Nếu introspection trả:

```json
{
  "active": true,
  "scope": "tasks:read",
  "iss": "https://auth.example.com",
  "aud": "https://billing-api.example.com"
}
```

Tasks API **phải từ chối** token, dù `active=true` và scope tên `tasks:read`.

### 9.1. Giá trị `aud` dạng chuỗi hoặc mảng

Theo profile/hợp đồng, `aud` có thể là chuỗi hoặc mảng chuỗi:

```json
{
  "aud": [
    "https://tasks-api.example.com",
    "https://reports-api.example.com"
  ]
}
```

RS cần chọn quy tắc đã được phê duyệt: có thể chấp nhận khi **một phần tử khớp** expected audience, hoặc yêu cầu **single-audience** để giảm bề mặt rủi ro. Không so substring/prefix và không tự ép object/null thành audience hợp lệ.

`https://tasks-api.example.com.evil.test` **không khớp** `https://tasks-api.example.com`. Tương tự, dấu `/` cuối đường dẫn hoặc path khác nhau chỉ được coi là alias khi được cấu hình tường minh.

### 9.2. Resource Indicators và cấp metadata audience

Nếu AS hỗ trợ **RFC 8707**, Client có thể gửi tham số `resource` khi xin token để đề nghị tài nguyên đích. AS phải đối chiếu đăng ký Client và policy trước khi phê duyệt audience. RS không được tin `resource` hoặc `X-Expected-Audience` do Client gửi trực tiếp tới API để “sửa” một token sai audience.

Đối với downstream API, một token dành cho Tasks API không tự trở thành token dành cho Billing API. Nếu cần delegation, cân nhắc **Token Exchange (RFC 8693)** khi AS hỗ trợ, hoặc xin token phù hợp resource/scope qua grant được phép.

## 10. Thời hạn: metadata về lúc phát hành và lúc hết hiệu lực

Các trường `iat`, `nbf`, `exp` thường dùng **NumericDate** (Unix epoch tính bằng **giây**, không phải mili-giây).

Ví dụ minh họa:

```json
{
  "active": true,
  "iat": 1893455700,
  "nbf": 1893455700,
  "exp": 1893456000
}
```

`exp - iat = 300` giây trong ví dụ. Tuy nhiên:

- `iat` không thay cho `exp`.
- `nbf` có thể trì hoãn hiệu lực.
- AS có thể thu hồi token **trước `exp`**.
- Một số AS không trả `exp`/`iat` trong introspection.
- Cache RS không được dùng để **kéo dài thời hạn** đã hết.

Ví dụ một bug đơn vị thời gian:

```javascript
// Chỉ minh họa cách so sánh đơn vị, không thay token validator.
const expSeconds = 1893456000;
const nowSeconds = Math.floor(Date.now() / 1000);
const expired = nowSeconds >= expSeconds;
```

Không so `expSeconds` trực tiếp với `Date.now()` vì JavaScript trả **mili-giây**. Cần đồng bộ đồng hồ AS/RS và dùng leeway có giới hạn nếu profile hỗ trợ, không tự cho token sống thêm quá mức policy.

**Nếu `exp` thiếu:** đây là điều kiện tùy hợp đồng. Một RS bắt buộc expiration metadata phải từ chối; một RS cho phép AS quyết định hoàn toàn qua `active` vẫn phải đặt TTL cache thận trọng, không giữ `active=true` vô hạn.

## 11. Metadata thay đổi theo vòng đời token

Token metadata có thể được tạo, sử dụng và thay đổi theo nhiều sự kiện:

```mermaid
stateDiagram-v2
    [*] --> Issued: AS phát token và metadata
    Issued --> Active: Bắt đầu có hiệu lực
    Active --> Expired: Đến expiration
    Active --> Revoked: AS thu hồi hoặc chặn grant
    Issued --> Revoked: Thu hồi trước khi dùng
    Expired --> Retained: Giữ metadata tối thiểu theo policy
    Revoked --> Retained: Giữ tombstone/audit cần thiết
    Retained --> Cleaned: Dọn vật lý theo retention
    Cleaned --> [*]
```

Sơ đồ là **mô hình logic**, không quy định một database schema hay yêu cầu phải có từng trạng thái lưu riêng.

### 11.1. Thu hồi trước hạn

Khi AS thu hồi token, bản ghi nội bộ có thể chuyển `revoked_at` từ null sang một timestamp hoặc thêm trạng thái `REVOKED`. **Introspection response mới** có thể chỉ trả:

```json
{
  "active": false
}
```

RS không nên suy ra thêm metadata nhạy cảm từ phản hồi âm. AS có thể quyết định không tiết lộ lý do thu hồi.

### 11.2. Metadata scope thay đổi giữa hai lần cấp token

Một Client có thể có nhiều token:

```text
token A: client=tasks-web, scope=tasks:read, aud=tasks-api
token B: client=tasks-web, scope=tasks:write, aud=tasks-api
```

Không được lấy metadata scope từ đăng ký hiện hành của `tasks-web` để suy rằng **mọi token cũ đều có scope mới**.

Nếu quyền người dùng bị gỡ, AS có thể thu hồi token/grant hoặc áp dụng policy kiểm tra động. Với opaque reference token, AS **có khả năng kỹ thuật** thay đổi metadata server-side, nhưng không nên tự mở rộng scope đã cấp mà không có grant/consent hợp lệ. Việc giảm quyền có thể ảnh hưởng cache và audit; nên có chính sách rõ, nhiều trường hợp **thu hồi token cũ rồi cấp token mới** dễ kiểm toán hơn.

### 11.3. Refresh token và metadata liên kết

Refresh token, nếu được AS cấp, giúp Client xin access token mới trong giới hạn grant và chính sách. Metadata refresh token có thể gắn với client, subject, grant, thời hạn tuyệt đối/không hoạt động và rotation family.

**Không dùng refresh token để gọi RS**, và không giả định xóa access token sẽ làm refresh token không thể xin access token mới. Khi logout hoặc phát hiện lộ credential, xác định có phải thu hồi refresh token/grant liên quan không.

### 11.4. Xóa vật lý không phải xóa hiệu lực

Token hết hạn phải bị từ chối **ngay khi hết hiệu lực**, không chờ cleanup job. Xóa row database sau khi hết hạn là tác vụ retention/vận hành. Nếu restore backup, phải bảo đảm token từng bị thu hồi không vô tình trở nên hoạt động trở lại do trạng thái cũ.

## 12. Metadata nội bộ và thông tin được phép tiết lộ

Không phải metadata nào AS có cũng nên trả cho Client hoặc RS.

| Dữ liệu | AS nội bộ | Token response cho Client | Introspection cho RS |
|---|---|---|---|
| Giá trị access token | Có thể cần tạo/so khớp an toàn | **Có**, để Client gọi RS | RS gửi lại token trong request, không cần AS lặp nó ở response. |
| Scope thực cấp | Có | Có thể có, đặc biệt khi khác scope yêu cầu | Có thể có nếu AS và policy RS cho phép. |
| Audience | Có | Tùy profile/token contract | Có thể có; RS thường nên yêu cầu nếu cần chống dùng nhầm API. |
| Expiration | Có | `expires_in` thường được trả | `exp` tùy AS và policy. |
| Trạng thái revocation | Có | Thường không công bố trực tiếp | Diễn giải qua `active=false` thay vì tiết lộ lý do chi tiết. |
| Grant/refresh family ID | Có thể có | Thường không cần | Chỉ khi có hợp đồng riêng đủ bảo mật. |
| Chủ thể/username | Có theo grant | Tùy profile, thường không cần cho Client gọi RS | Chỉ tiết lộ khi RS có quyền và cần. |
| Client ID | Có | Client đã biết danh tính mình | Có thể trả cho RS được phép để phục vụ policy. |
| Audit/risk/internal policy version | Tùy thiết kế | Hạn chế | Chỉ công bố trường cần thiết theo hợp đồng, không tiết lộ toàn bộ. |

**Áp dụng data minimization:** AS chỉ gửi dữ liệu thực sự cần cho bên nhận. Metadata `username`, `sub`, tenant hoặc quyền đặc biệt có thể là thông tin nhạy cảm. RS được phép introspect một token không nhất thiết có quyền biết metadata của mọi token dành cho RS khác.

### 12.1. Bảo vệ endpoint và cache

- **TLS** bắt buộc theo thiết kế bảo mật; RS xác thực đúng AS server identity.
- Introspection endpoint cần **xác thực và ủy quyền bên gọi**; credential của RS không được chuyển cho Client.
- Không lấy URL introspection từ input Client, header token chưa xác minh hoặc URL tùy ý do JWT `jku` chỉ tới; tránh SSRF và nhầm nguồn tin cậy.
- Không log raw Bearer token, refresh token, HTTP `Authorization` header hoặc toàn bộ metadata nhạy cảm.
- Kiểm soát quyền đọc cache, TTL, key và dữ liệu log theo tenant/issuer.
- Giới hạn response size, JSON depth, timeout và retry; không ép kiểu field không phù hợp để tiếp tục cấp quyền.
- Với sender-constrained token, RS phải thực thi kiểm tra possession/binding theo profile tương ứng; **chỉ có `cnf` không đủ**.

## 13. Metadata khi AS phát JWT access token

Nếu AS phát **JWT access token** theo một profile như RFC 9068, metadata có thể nằm ngay trong claims của JWT đã ký. Ví dụ payload **minh họa, không phải một token có chữ ký hợp lệ**:

```json
{
  "iss": "https://auth.example.com",
  "sub": "user-42",
  "aud": "https://tasks-api.example.com",
  "client_id": "tasks-web",
  "scope": "tasks:read",
  "iat": 1893455700,
  "exp": 1893456000,
  "jti": "token-id-42"
}
```

Để tin vào metadata JWT, RS phải xác minh chữ ký bằng **khóa của issuer tin cậy**, chỉ cho thuật toán đã cấu hình và kiểm `typ`/token profile, `iss`, `aud`, `exp` cùng các ràng buộc cần thiết. Không nhận ID token làm access token chỉ vì payload có `sub`.

| Khía cạnh | Opaque + introspection | JWT access token xác minh cục bộ |
|---|---|---|
| Metadata RS đọc từ đâu? | AS trả qua introspection (hoặc cache đáng tin). | Claims sau khi xác minh chữ ký/profile. |
| Metadata có nằm trong chuỗi bearer không? | RS không được suy luận từ cấu trúc chuỗi opaque. | JWT payload có cấu trúc, thường đọc được nếu chỉ ký. |
| Quyền tiết lộ metadata | AS có thể giới hạn trường theo bên introspect. | Claims thường hiện ra với người giữ token; phải hạn chế dữ liệu nhạy cảm từ lúc phát. |
| Revocation trước expiration | AS có thể trả `active=false` ở lần introspection mới; RS cache vẫn gây trễ. | Claims cũ tiếp tục tồn tại đến `exp` nếu RS không kiểm trạng thái bổ sung. |
| Độ sẵn sàng | Phụ thuộc AS introspection/cache khi gọi API. | Có thể giảm round-trip AS, nhưng phụ thuộc quản lý khóa và policy. |
| Quyền nghiệp vụ | Luôn kiểm scope, audience và quyền trên object. | Luôn kiểm scope, audience và quyền trên object. |

**Không có quy tắc** rằng JWT luôn tốt hơn opaque hoặc opaque luôn an toàn hơn JWT. Chọn cách quản lý metadata phải cân bằng yêu cầu thu hồi, độ trễ, bảo mật dữ liệu và khả năng chịu lỗi.

## 14. Mô hình security context mà RS được phép tin

Một RS nên chuyển **metadata đã xác minh** thành một context nội bộ có schema rõ ràng:

```text
VerifiedAccessTokenContext {
    trustedIssuer
    approvedAudiences
    grantedScopes
    clientId
    subjectOrService
    expiresAtIfAvailable
    verifiedAt
    tokenProfile
    tenantContextIfContracted
    senderBindingIfRequired
}
```

Context này **không phải JSON Client tự gửi**. Nó chỉ được tạo khi:

1. Opaque token đã được introspect thành công tại AS tin cậy (hoặc dùng cache còn hợp lệ được xây từ kết quả đó).
2. Metadata đáp ứng schema và ràng buộc bắt buộc.
3. JWT (nếu dùng) đã được xác minh chữ ký, issuer, audience, time và profile trước khi chuẩn hóa.
4. RS đã kiểm tra audience và có dữ liệu scope/tính hợp lệ phục vụ policy.

Context có thể được truyền nội bộ giữa API Gateway và service **chỉ khi nguồn gốc và tính toàn vẹn được bảo vệ**. Không tin header `X-Verified-User`, `X-Verified-Scope` hoặc `X-Verified-Audience` do người dùng Internet tự đặt.

### 14.1. Pseudocode kiểm metadata từ introspection

```text
function verifyMetadataFromIntrospection(token, policy):
    result = introspectViaTrustedTlsAndRsAuth(
        policy.introspectionEndpoint, token
    )

    if result.transportError or result.httpFailure:
        return INDETERMINATE  // Không có kết quả xác minh

    data = parseBoundedJsonObject(result.body)
    if data parsing failed or data.active is not Boolean:
        return INDETERMINATE  // Sai hợp đồng response

    if data.active == false:
        return REJECTED

    if not metadataHasRequiredFieldsWithCorrectTypes(data, policy):
        return REJECTED_OR_INTEGRATION_ERROR  // Không PERMIT

    if not matchesTrustedIssuerContract(data.iss, policy):
        return REJECTED

    if not exactAudienceMatches(data.aud, policy.expectedAudience):
        return REJECTED

    if not timeAndTokenTypeValid(data, policy):
        return REJECTED

    context = normalizeVerifiedContext(data)

    if not hasExactRequiredScope(context.scopes, policy.action):
        return DENY_INSUFFICIENT_SCOPE

    if not hasPermissionOnRequestedObject(context, policy.resource):
        return DENY_RESOURCE_POLICY

    return PERMIT
```

Pseudocode minh họa cách tách **lỗi xác minh**, **token không được chấp nhận**, **thiếu scope** và **quyền nghiệp vụ**. Trong ứng dụng thật, phân loại lỗi và mapping HTTP phải được thống nhất với profile AS/API. Khi metadata bắt buộc thiếu, kết luận **không bao giờ là PERMIT**.

## 15. Caching metadata introspection: tốc độ đổi lấy độ tươi

RS có thể cache kết quả introspection để giảm round-trip tới AS. Nhưng cache metadata không phải cấp lại token hoặc gia hạn quyền.

### 15.1. Chọn TTL dương có giới hạn

Nếu `exp` hợp lệ được AS cung cấp:

```text
remaining_seconds = exp - now

positive_cache_ttl = max(
  0,
  min(policy_max_cache_ttl, remaining_seconds - safety_margin_seconds)
)
```

`policy_max_cache_ttl` và `safety_margin_seconds` là các giá trị nội bộ. Nếu AS không trả `exp` và hợp đồng vẫn cho phép dùng `active`, RS cần **TTL riêng thận trọng** thay vì cache mãi.

**Ví dụ:** RS introspect lúc 10:00:00, cache `active=true` trong 15 giây; AS thu hồi token lúc 10:00:05. Nếu không có invalidation, RS có thể tiếp tục tin metadata cũ đến khoảng 10:00:15. Đây là **độ trễ thu hồi**, cần tính vào cam kết bảo mật.

### 15.2. Cache metadata không phải cache `allowed=true`

Tránh cache một kết luận chung `token → allowed=true` vì token có thể được dùng ở nhiều route và tenant. Nên cache **metadata tin cậy**, sau đó kiểm audience/scope và quyền trên tài nguyên **mỗi lần request**.

```text
cache_key:
    secure_digest(token)
    + trusted_AS_or_issuer_partition
    + introspection_client_visibility_context

cache_value:
    verified_active
    issuer
    audience_set
    scope_set
    expires_at
    fetched_at
    valid_until
    policy_version_if_applicable

on_each_request:
    require entry not expired
    require correct audience for this API
    require required scopes for this route
    require permission on current object/tenant
```

Nếu AS công bố metadata khác nhau tùy introspection client, cache phải phân tách theo **quyền của bên introspect**. Không đưa nguyên bearer token vào cache key hiển thị ở log, metric hay dashboard.

### 15.3. Cache âm và lỗi AS

Có thể cache `active=false` trong thời gian ngắn theo chính sách để giảm tải token rác. Nhưng **HTTP timeout, 5xx hoặc lỗi xác thực RS** không phải `active=false`: không được biến một sự cố AS thành negative cache mặc định.

Khi không có kết quả cache còn hợp lệ và introspection không khả dụng, RS phải **fail closed**. Lựa chọn HTTP `503` có thể phù hợp hơn `401 invalid_token` để phản ánh đúng sự cố hạ tầng.

### 15.4. Invalidation và race

Trong một hệ phân tán:

1. RS gọi introspection và AS thấy token còn active.
2. AS revoke token, phát sự kiện invalidation.
3. RS xóa entry cache.
4. Một response introspection `active=true` từ request cũ đến sau sự kiện.
5. Nếu RS ghi response cũ vào cache không có version/generation, token có thể tiếp tục được tin.

Có thể dùng cache generation, version/epoch, durable event delivery, TTL ngắn và kiểm thử race. **Không hứa “thu hồi tức thì” chỉ vì AS đã đánh dấu revoked**; hệ thống phải đo thời điểm các RS thực sự ngừng chấp nhận.

## 16. Metadata trong hệ thống đa tenant và nhiều Authorization Server

Khi RS phục vụ nhiều tenant hoặc nhiều issuer, metadata phải **gắn với đúng miền tin cậy**.

Ví dụ:

```text
Tenant A:
  trusted_issuer = https://auth-a.example.com
  audience = https://tasks-api.example.com

Tenant B:
  trusted_issuer = https://auth-b.example.com
  audience = https://tasks-api.example.com
```

Hai tenant có thể dùng chung audience và scope `tasks:read`, nhưng token từ issuer A không tự hợp lệ cho tenant B. RS cần một mapping tenant/issuer đáng tin, không lấy `X-Tenant-ID` do Client tự khai làm nguồn duy nhất.

**Rủi ro cache chéo tenant:** cache của token thuộc issuer A không được dùng như metadata từ issuer B. Key cần phân vùng theo issuer/AS và ngữ cảnh introspection được phép. Security context phải bao gồm tenant binding nếu policy yêu cầu, và RS vẫn kiểm quyền trên dữ liệu của tenant đó.

**Rủi ro dùng sai AS:** không tự chọn introspection endpoint dựa vào chuỗi opaque hoặc URL trong request của Client. Endpoint tin cậy phải đến từ cấu hình/định tuyến đã được xác thực. Token opaque không có trường issuer đáng tin để RS tự decode và chọn AS một cách an toàn.

## 17. Quản lý schema và thay đổi metadata

AS và RS là những phần mềm có thể triển khai ở thời điểm khác nhau. Vì thế metadata cần một **hợp đồng ổn định** về tên trường, kiểu dữ liệu, cách biểu diễn và ngữ nghĩa.

### 17.1. Các thay đổi tương thích và không tương thích

| Thay đổi | Rủi ro | Cách xử lý |
|---|---|---|
| Thêm trường tùy chọn như `policy_version` | RS cũ có thể bỏ qua nếu không bắt buộc. | Tài liệu hóa; đảm bảo không thay ý nghĩa trường hiện có. |
| Đổi `scope` từ string sang mảng | RS theo RFC 7662 có thể parse sai. | Không đổi tùy tiện; sử dụng profile/version mới và chuyển đổi có kiểm soát. |
| Đổi `exp` từ giây sang mili-giây | Token có thể bị coi sai hạn. | Giữ NumericDate chuẩn; test unit và ranh giới expiration. |
| Bỏ `aud` đã được RS yêu cầu | RS phải từ chối hoặc gặp lỗi tích hợp. | Chỉ thay khi đã cập nhật hợp đồng và triển khai RS an toàn. |
| Đổi định danh audience | Token đang lưu hành có audience cũ. | Rollout/canary, danh sách alias có giới hạn, theo dõi đến hết thời hạn token cũ. |
| Thêm scope đặc quyền mặc định cho Client | Có thể nâng quyền token mới ngoài chấp thuận ban đầu. | Review client registration, consent và phân quyền. |
| Thay issuer hoặc cách chọn khóa JWT | RS có thể chấp nhận nhầm nguồn hoặc từ chối token hợp lệ. | Trust configuration tường minh, triển khai theo giai đoạn, kiểm thử. |

**Không được “sửa lỗi dữ liệu” bằng cách mặc định full scope, mọi audience hoặc lifetime vô hạn.** Khi field bắt buộc không có, sửa AS/contract hoặc thực hiện migration có ràng buộc rõ.

### 17.2. Metadata cần được thử như một API contract

Các trường bắt buộc theo RS nên có schema test: `active` Boolean, `scope` là string, `aud` string/array string được hợp đồng chấp nhận, `exp` số NumericDate, `iss` đúng nguồn, `client_id` theo nhu cầu. AS nên có test chứng minh cùng một token cho ra metadata nhất quán trong token store và introspection.

Không cần mọi RS đọc toàn bộ metadata nội bộ AS; test quyền tiết lộ của từng introspection client để đảm bảo bảo mật.

## 18. Ma trận kiểm thử token metadata

| Kịch bản | Dữ liệu/điều kiện | Kết quả mong đợi |
|---|---|---|
| Token opaque hợp lệ | `active=true`, đúng audience/scope/time. | RS có thể cho phép **sau** kiểm quyền object. |
| Token bị thu hồi | AS trả `active=false` ở lần introspection mới. | RS từ chối, theo độ trễ cache đã cam kết. |
| Token hết hạn | `exp` đã qua hoặc AS trả `active=false`. | Không chấp nhận token. |
| `active` sai kiểu | `{"active":"true"}`. | Từ chối response sai schema; không ép Boolean. |
| Thiếu `active` | Response chỉ có `scope`. | Fail closed. |
| Thiếu `aud` bắt buộc | `active=true` nhưng không có audience. | Từ chối và báo lỗi tích hợp. |
| Audience giả mạo gần giống | `aud=https://tasks-api.example.com.evil.test`. | Không khớp Tasks API. |
| Audience đa giá trị | `aud=[tasks-api,reports-api]` theo profile. | Áp dụng chính sách multi-audience của RS, không tự chấp nhận mọi nơi. |
| Thiếu `scope` bắt buộc | Token active nhưng RS đòi `tasks:write`. | Không được thực hiện thao tác ghi. |
| Scope substring | Có `tasks:read-all`, cần `tasks:read`. | Không khớp nếu không có mapping minh bạch. |
| Client Credentials | `client_id=batch-service`, không có user subject. | RS áp dụng service policy, không suy ra chủ thể người dùng. |
| Sai đơn vị `exp` | Timestamp mili-giây thay vì giây. | Phát hiện schema/policy bất thường, không kéo dài hạn vô ý. |
| JWT claims chưa xác minh | Payload chứa `aud` và `scope` đúng, chữ ký sai. | Không tin metadata; từ chối JWT. |
| ID token dùng làm access token | Có `sub`, `aud` dành cho Client. | RS từ chối profile/token type không đúng. |
| Introspection timeout | Không có cache còn hiệu lực. | Fail closed, báo lỗi dịch vụ phù hợp. |
| HTTP 401 từ introspection | Credential RS sai. | Không tự kết luận Bearer token bị revoke; cảnh báo cấu hình. |
| Cache dùng sai RS | Metadata active của Tasks được thử ở Billing. | Billing vẫn kiểm audience và từ chối. |
| Cache sai tenant | Metadata issuer A bị dùng cho tenant B. | Không chấp nhận vì partition/trust binding sai. |
| Token bị revoke khi cache còn sống | AS đã đổi trạng thái, RS chưa thấy. | Độ trễ từ chối nằm trong SLO và không vượt expiration. |
| Response introspection cũ đến sau invalidation | Race update cache. | Không tái tạo entry `active=true` vượt policy. |
| Quyền trên dữ liệu thay đổi | Token vẫn `tasks:read`, user mất quyền trên project. | RS thực thi policy hiện hành hoặc cơ chế giới hạn độ tươi được phê duyệt. |
| Thay đổi schema | AS thêm trường tùy chọn/đổi kiểu field quan trọng. | Chấp nhận trường mới phù hợp; từ chối vi phạm hợp đồng bắt buộc. |

Ngoài unit test parser, cần tích hợp thật với AS thử nghiệm để kiểm **nguồn metadata, cách phản hồi field optional, thời hạn, revocation, scope và audience**. Không dùng token production hoặc secret thật trong test fixture và log.

## 19. Case study: metadata cho nền tảng quản lý công việc

### 19.1. Bối cảnh

Hệ thống giả định có:

- **AS:** `https://auth.example.com`.
- **RS Tasks:** `https://tasks-api.example.com`.
- **RS Billing:** `https://billing-api.example.com`.
- **Client Web:** `tasks-web` với Authorization Code + PKCE.
- **Client Batch:** `reports-batch` với Client Credentials.
- AS phát opaque access token; RS dùng introspection, cache metadata dương tối đa 10 giây theo cấu hình ví dụ.

### 19.2. AS cấp token cho Client Web

Người dùng `user-42` cấp quyền đọc task. AS tạo token có metadata:

```text
client_id     = tasks-web
subject       = user-42
scope         = tasks:read
audience      = https://tasks-api.example.com
expires_at    = issued_at + 300 seconds
revoked_at    = null
```

Client nhận token và `expires_in=300`. RS Tasks introspect được `active=true`, đúng `aud` và `scope`. Khi người dùng đọc task `t1` thuộc dự án được phép, RS cho qua sau khi kiểm ownership.

### 19.3. Bốn lỗi khác nhau từ cùng metadata

**Lỗi A — dùng nhầm token ở Billing:** AS vẫn có thể trả `active=true` cho token, nhưng `aud` chỉ tới Tasks. Billing RS từ chối vì sai audience, không phụ thuộc việc cả hai API tin cùng issuer.

**Lỗi B — Client thử ghi dữ liệu:** token `scope=tasks:read`, API `POST /tasks` yêu cầu `tasks:write`. Token có thể được xác minh, nhưng request thiếu scope nên RS trả `403 insufficient_scope`.

**Lỗi C — người dùng mất quyền trên dự án:** metadata token có thể vẫn `scope=tasks:read`, nhưng user không còn membership. RS phải kiểm quyền nghiệp vụ hiện hành hoặc chính sách cache permission được phê duyệt. Scope không tự xác nhận ownership.

**Lỗi D — AS thu hồi token:** lúc 10:00:04 AS ghi revoke, trong khi RS cache `active=true` từ 10:00:00 với TTL 10 giây. Không có invalidation, RS có thể tiếp tục tin metadata đến khoảng 10:00:10. Nếu sản phẩm yêu cầu thu hồi thấy được trong 3 giây, cấu hình này **không đạt**.

### 19.4. Metadata cho Client Batch

`reports-batch` có `scope=tasks:read` nhưng không đại diện một người dùng cuối. Nếu RS cần đọc task theo quyền của service, phải kiểm service permission rõ ràng. Đừng tự lấy `client_id=reports-batch` làm `sub=user-42` hoặc áp dụng quyền không có nguồn tin cậy.

## 20. Quan sát vận hành và bảo vệ dữ liệu metadata

Một hệ thống nên đo:

- Tỷ lệ introspection `active=true` và `active=false`, phân theo issuer/RS/Client theo mức nhạy cảm được phép.
- Tỷ lệ response thiếu field bắt buộc, sai kiểu `active`, `aud`, `scope` hoặc `exp`.
- Tỷ lệ `401` vì token invalid/sai issuer/audience và `403` vì thiếu scope/quyền nghiệp vụ.
- Độ trễ introspection p50/p95/p99, timeout, 4xx/5xx và lỗi xác thực RS.
- Cache hit/miss, tuổi entry, TTL thực tế và độ trễ invalidation.
- Thời gian từ lúc AS revoke đến lúc RS thực sự từ chối token trong bài kiểm thử.
- Tỷ lệ Client còn dùng scope/audience/metadata schema cũ trong rollout.
- Lỗi service-to-service, multi-tenant, key rotation của JWT nếu hỗ trợ song song.

Log **không nên** chứa raw bearer token, refresh token, credential introspection hay toàn bộ JSON nhạy cảm. Nếu cần tương quan theo token, dùng định danh đã được AS cho phép hoặc digest có khóa phù hợp chính sách, phân quyền xem log và thời hạn lưu dữ liệu. Metric labels nên có số lượng giá trị hữu hạn, tránh gắn từng `jti`/`sub` làm label có cardinality cực lớn.

**Không suy đoán mọi `active=false` đều do revocation**: có thể là token hết hạn, token ngẫu nhiên, token không dành cho RS, hoặc policy giới hạn tiết lộ. Phân tích nguyên nhân thật phải dựa trên audit nội bộ được bảo vệ ở AS.

## 21. Các lỗi hiểu thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “Opaque token không có metadata.” | Metadata có thể được AS liên kết với token và trả một phần qua introspection. |
| “Có `active=true` là API phải cho qua.” | Cần kiểm issuer/audience/scope/thời hạn và quyền trên dữ liệu. |
| “`scope` ở token bằng scope Client đã yêu cầu.” | Phải là scope **thực tế AS cấp**, có thể hẹp hơn. |
| “`client_id` là ID người dùng.” | Client và subject khác nhau; grant quyết định ngữ cảnh. |
| “`aud` không cần nếu token cùng AS cấp.” | Issuer chỉ xác định nguồn; audience giới hạn API được nhận token. |
| “`exp` có đơn vị mili-giây.” | Thông thường là NumericDate **giây** trong introspection/JWT; `expires_in` là duration giây. |
| “`jti` là chuỗi bearer và có sẵn cơ chế revoke.” | `jti` là ID khi được phát; revocation cần trạng thái và policy riêng. |
| “RS cần được thấy toàn bộ token store.” | Chỉ tiết lộ metadata tối thiểu theo quyền của RS. |
| “HTTP 200 của introspection nghĩa token active.” | Response có thể là `{"active":false}`. |
| “AS timeout thì coi token active để giữ SLA.” | Không có bằng chứng hợp lệ thì fail closed; cache chỉ dùng khi còn hiệu lực theo policy. |
| “Cache `active=true` có thể sống lâu hơn `exp`.” | Cache không được kéo dài thời hạn token. |
| “JWT đọc được metadata thì metadata đáng tin.” | Phải kiểm chữ ký, issuer, audience, time và token profile trước. |
| “Đổi metadata scope trong database sẽ tự cập nhật mọi RS.” | Cache/replication có thể trễ; không được nâng scope ngoài authorization grant. |
| “Tenant khác nhưng cùng scope/audience thì token dùng chung.” | Cần issuer/tenant binding và quyền trên dữ liệu đúng miền tin cậy. |

## 22. Câu hỏi tự kiểm tra

**1.** RS nhận opaque token `opq_XYZ`. Có thể đọc `scope` trực tiếp từ chuỗi không?  
**Trả lời:** Không. RS phải lấy metadata từ nguồn AS đáng tin, thường qua introspection, hoặc cơ chế hợp đồng xác minh khác đã được kiểm soát.

**2.** Introspection trả `{"active":true,"scope":"tasks:read"}` nhưng không có `aud`, trong khi RS yêu cầu audience. Có thể suy `aud` từ hostname API không?  
**Trả lời:** Không. Thiếu metadata bắt buộc là tình huống không đạt policy/hợp đồng; cần từ chối và sửa tích hợp.

**3.** Token có `aud=tasks-api`, `scope=tasks:read` nhưng người dùng không được xem task `t42`. API có được trả dữ liệu không?  
**Trả lời:** Không. Scope xác định loại hành động, còn quyền đối tượng phải kiểm riêng.

**4.** `expires_in=300` trong token response giống `exp=300` trong introspection không?  
**Trả lời:** Không. `expires_in` là thời lượng 300 giây; `exp` là thời điểm Unix epoch giây.

**5.** AS trả `active=false`. RS có thể khẳng định token chắc chắn đã bị người dùng thu hồi không?  
**Trả lời:** Không. Có nhiều nguyên nhân khiến AS trả false và không nhất thiết tiết lộ nguyên nhân.

**6.** RS đã cache metadata token từ issuer A. Một request khác thuộc tenant B dùng token nhìn giống và cùng scope. Có được dùng lại cache?  
**Trả lời:** Không. Cache và validation phải ràng buộc đúng token, AS/issuer, tenant, introspection visibility và chính sách của RS.

**7.** AS thay scope `tasks:read` thành `tasks:write` trong registry. Token cũ có tự được cấp quyền ghi không?  
**Trả lời:** Không. Quyền của token đã phát phụ thuộc authorization grant và metadata được cấp; nâng quyền phải qua quyết định ủy quyền hợp lệ, không suy từ registry mới.

**8.** Metadata introspection trả HTTP 200 nhưng `active="true"` (string). Có được ép sang Boolean để cho phép không?  
**Trả lời:** Không. Đây là phản hồi sai schema; phải fail closed.

## 23. Tài liệu chuẩn tham khảo

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): access token, token response, scope, `token_type` và `expires_in`.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): cách gửi Bearer token, lỗi `invalid_token` và `insufficient_scope`.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active` và các trường metadata tùy chọn trong introspection response.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): trạng thái thu hồi và quyền hạn token liên quan.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): định nghĩa các claims `iss`, `sub`, `aud`, `exp`, `nbf`, `iat`, `jti`.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): metadata trong JWT access token và ràng buộc xác minh.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): chỉ định resource/audience khi xin token.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): trao đổi token khi cần audience/scope phù hợp cho downstream.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): bảo vệ access/refresh token, giới hạn quyền và chống replay.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): tránh nhầm profile, thuật toán và nguồn tin cậy khi xác minh JWT.

**Ghi nhớ:** Token metadata không chỉ là các field trong một JSON. Đó là **thông tin và trạng thái do Authorization Server quản lý**, được công bố có kiểm soát cho Client/Resource Server hoặc đưa vào JWT theo profile. Với opaque access token, RS chỉ nên tin metadata đã nhận qua **introspection từ AS đáng tin** (hoặc cache còn hiệu lực), sau đó kiểm **issuer, audience, scope, thời hạn và quyền trên đối tượng**. Metadata có thể thay đổi hoặc hết hiệu lực; **revocation, caching, schema contract, phân vùng tenant và fail-closed khi lỗi** quyết định hệ thống có thực sự an toàn hay không.
