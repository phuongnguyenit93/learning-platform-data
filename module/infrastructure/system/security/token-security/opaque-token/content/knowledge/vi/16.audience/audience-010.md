# Tài liệu audience trong OAuth 2.0: định nghĩa, công bố và kiểm tra cho opaque access token

Trong OAuth 2.0, một **access token** không nên được hiểu là giấy phép dùng trên mọi API. Một token được phát hành để gọi **Orders API** không tự động hợp lệ tại **Payments API**, dù hai API cùng tin một Authorization Server, dù token chưa hết hạn và dù một số tên scope trùng nhau. Thuộc tính **audience** giúp xác định **Resource Server hoặc nhóm tài nguyên dự định nhận token**.

Với **opaque access token**, chuỗi token thường là một bí mật ngẫu nhiên không chứa claims cho client hay Resource Server đọc trực tiếp. Authorization Server (AS) quản lý metadata, còn Resource Server (RS) thường gọi **token introspection** (RFC 7662) để biết token có `active`, `aud`, `scope`, `exp` và các ràng buộc cần thiết. **Audience phải được định nghĩa, cấp phát và xác minh theo cùng một hợp đồng**; nếu mỗi thành phần hiểu `aud` khác nhau, hệ thống có nguy cơ chấp nhận token sai đích (*token redirect*, *cross-resource token reuse*).

Bài học **“Tài liệu audience”** tập trung vào việc viết và thực thi hợp đồng audience cho một nền tảng OAuth 2.0 sử dụng opaque access token: audience là gì, phân biệt với resource/scope/client/subject/tenant, cách đặt định danh, cấu hình AS, yêu cầu từ client, kiểm tra tại RS, xử lý đa audience, caching/thu hồi, mẫu tài liệu API, migration và kiểm thử.

## 1. Audience trả lời câu hỏi gì?

**Audience** trả lời: **“Token này được thiết kế để Resource Server nào chấp nhận?”**. Nó không trực tiếp trả lời:

- **Ai là chủ thể của token?** Đây là `sub` hoặc thông tin principal theo grant.
- **Ứng dụng nào được cấp token?** Đây là `client_id`.
- **Token có quyền thực hiện hành động gì?** Đây là `scope` và policy liên quan.
- **Được tác động lên bản ghi/tenant nào?** Đây là quyết định ủy quyền trên dữ liệu nghiệp vụ.
- **Token còn hoạt động không?** Đây là `active` cùng TTL, trạng thái thu hồi và các điều kiện hiệu lực khác.

Ví dụ một token:

```json
{
  "active": true,
  "client_id": "orders-portal",
  "sub": "employee-123",
  "aud": "orders-api",
  "scope": "orders:read",
  "exp": 1796461800
}
```

Token này có thể được **Orders API** xem xét nếu nó yêu cầu `aud=orders-api`. **Payments API** không được chấp nhận token đó chỉ vì cả hai API cùng biết Authorization Server hoặc cùng sử dụng HTTPS.

**Audience là giới hạn đích sử dụng token**; **scope là giới hạn loại thao tác**. Hai giới hạn bổ sung cho nhau, không thay thế nhau.

## 2. Audience trong OAuth 2.0, RFC 7662 và RFC 8707

Không phải mọi triển khai OAuth 2.0 đều dùng chung một định dạng audience. Cần phân biệt quy tắc được chuẩn hóa và quy ước của sản phẩm.

| Ngữ cảnh | Chuẩn/liên quan | Ý nghĩa |
|---|---|---|
| OAuth 2.0 cơ bản | RFC 6749 | Quy định framework token/grant/scope; không ấn định mọi access token phải có cùng một trường audience trong token response |
| **Token introspection** | **RFC 7662** | Trường `aud` tùy chọn, chỉ audience dự kiến của token; giá trị là string hoặc danh sách string |
| **Resource Indicators** | **RFC 8707** | Định nghĩa tham số yêu cầu `resource` để chỉ tài nguyên đích; AS có thể dùng nó để xác định audience của access token |
| JWT access token profile | RFC 9068 | Với access token theo profile JWT, có yêu cầu cụ thể về claim `aud` và cách RS kiểm tra |
| JSON Web Token | RFC 7519 | Mô tả claim `aud` cho JWT; không có nghĩa opaque token tự chứa JWT claims |
| Token revocation | RFC 7009 | Cho phép yêu cầu thu hồi token; không thay việc RS kiểm tra đúng audience |
| OAuth 2.0 Security BCP | RFC 9700 | Nhấn mạnh giới hạn token theo đối tượng nhận, scope, chống dùng sai ngữ cảnh |

### 2.1. `aud` trong introspection response là tùy chọn theo chuẩn

Một phản hồi introspection hợp lệ có thể gồm:

```json
{
  "active": true,
  "aud": "https://api.example.test/orders",
  "scope": "orders:read",
  "client_id": "orders-portal",
  "exp": 1796461800
}
```

Theo RFC 7662, `active` là trường **bắt buộc**, còn `aud` là metadata **tùy chọn**. Vì vậy, **API phải có hợp đồng bổ sung** với AS nếu chính sách của API bắt buộc xác minh audience.

Nếu phản hồi `active:true` nhưng không chứa `aud`, điều đó **không tự chứng minh** token có quyền truy cập mọi API. Một API yêu cầu audience cần **từ chối an toàn**, trừ khi có cơ chế ràng buộc tài nguyên đáng tin khác đã được thiết kế và kiểm chứng.

### 2.2. `resource` là đầu vào yêu cầu; `aud` là đầu ra trạng thái

Trong RFC 8707, client có thể sử dụng tham số `resource` để yêu cầu token cho một Resource Server cụ thể. Ví dụ:

```text
resource = https://api.example.test/orders
```

AS có thể chọn audience tương ứng trong token metadata:

```text
introspection.aud = https://api.example.test/orders
```

Đây là **ánh xạ minh họa**, không phải bảo đảm rằng giá trị `resource` và `aud` luôn trùng từng byte. Một AS có thể dùng URI resource công khai làm `resource` nhưng trả audience ID nội bộ như `orders-api` nếu **hợp đồng AS–RS quy định rõ và có kiểm soát**. Điều quan trọng là **không được để client tự quyết định audience chỉ bằng cách khai báo một giá trị**; AS phải xác minh client/grant/resource đều được phép.

## 3. Phân biệt audience, resource, scope, client và issuer

Đây là phần bắt buộc của **tài liệu audience** để tránh nhầm lẫn khi thiết kế API.

| Giá trị | Câu hỏi | Ví dụ |
|---|---|---|
| **Issuer (`iss`)** | AS nào phát hành token? | `https://auth.example.test` |
| **Client ID (`client_id`)** | Client nào đã nhận token? | `orders-portal` |
| **Subject (`sub`)** | Token gắn với chủ thể nào theo grant? | `employee-123` |
| **Resource indicator (`resource`)** | Client đang yêu cầu token để gọi tài nguyên nào? | `https://api.example.test/orders` |
| **Audience (`aud`)** | Resource Server nào được phép nhận token? | `orders-api` hoặc URI tài nguyên |
| **Scope (`scope`)** | Token được phép làm những gì trong phạm vi grant? | `orders:read orders:write` |
| **Tenant/context** | Quyền bị giới hạn trong tổ chức/dữ liệu nào? | `tenant-A` |
| **Token state** | Token còn hiệu lực để xét quyền hay không? | `active:true`, chưa hết hạn/thu hồi |

Ví dụ **không an toàn**: Payment API thấy `scope=read` và `client_id=orders-portal` rồi cho phép `GET /payments`, không kiểm tra audience. Khi một token được phát hành cho Orders API, nó có thể bị tái sử dụng ngoài mục đích. **Không có tên scope nào tự thay thế việc xác định Resource Server đích**.

### 3.1. Audience không đồng nghĩa hostname của request

`aud` có thể là URI, định danh dịch vụ hoặc một giá trị có namespace đã được thỏa thuận. Ví dụ hệ thống dùng:

```text
audience_id = orders-api
public_base_url = https://api.example.test/orders
internal_service = orders-service.cluster.local
```

Những giá trị trên **không tự tương đương**. Nếu một API được gọi qua nhiều hostname, **tài liệu phải chỉ rõ audience nào được chấp nhận**. Không nên tạo luật tự động “audience đúng nếu chuỗi bắt đầu bằng hostname” hoặc “cùng suffix domain là được”.

## 4. Đặt định danh audience như thế nào?

Một audience tốt phải **ổn định, không nhập nhằng, đủ cụ thể cho một ranh giới tin cậy** và có thể được kiểm chứng bằng so khớp đã định nghĩa. Hai cách phổ biến:

**Cách A — URI resource:**

```text
https://api.example.test/orders
https://api.example.test/payments
```

**Cách B — Service identifier có namespace rõ ràng:**

```text
orders-api
payments-api
```

Sử dụng URI là cách phù hợp khi client dùng RFC 8707, nhưng URI cũng cần được đăng ký/cấu hình đáng tin. Service identifier ngắn có thể thuận tiện hơn trong nội bộ nếu AS và RS có một registry thống nhất. **Không có một tên bắt buộc duy nhất cho mọi AS**.

### 4.1. Nguyên tắc đặt tên

1. **Một ý nghĩa rõ:** `orders-api` phải xác định đúng tập endpoint/Resource Server do chủ sở hữu thống nhất.
2. **Không trùng xuyên môi trường khi có rủi ro:** production và staging có thể dùng audience riêng hoặc issuer hoàn toàn khác, tùy kiến trúc; không để token staging được chấp nhận ở production.
3. **Không dùng wildcard mặc định:** `api-*` hoặc `https://api.example.test/*` không nên tự mang nghĩa “mọi API”.
4. **Không dựa vào substring:** `orders-api` khác `orders-api-admin`, dù một chuỗi chứa chuỗi còn lại.
5. **Không ràng buộc vào URL tạm nếu API cần ổn định:** thay đổi domain/CDN/gateway có thể ảnh hưởng đến contract nếu URI chính là audience.
6. **Có chủ sở hữu và thay đổi có kiểm soát:** ai được tạo audience mới, ai duyệt ánh xạ resource/audience, ai kiểm thử API tương ứng?

### 4.2. Chọn “mỗi API một audience” hay nhóm API?

Một audience có thể xác định **một Resource Server** hoặc **một nhóm tài nguyên có chung ranh giới tin cậy**. Nếu `Orders API` và `Payments API` có quyền dữ liệu và tác động khác nhau, thiết kế **audience riêng** thường giảm rủi ro token dùng nhầm.

Ngược lại, nếu một hệ thống có nhiều instance của **cùng một API** (`orders-api` chạy trên ba node), những instance đó có thể dùng **cùng audience** để chấp nhận token dành cho dịch vụ logic ấy.

Đừng tạo audience chung “`all-apis`” chỉ để tránh cấu hình; nó làm suy yếu phân tách quyền ở tầng token. Nếu có lý do dùng audience nhóm, cần văn bản mô tả chính xác thành viên, scope và cơ chế xác minh.

## 5. Cách viết hợp đồng audience cho một API

Một tài liệu audience hữu ích cần đủ chi tiết để ba nhóm **client developer**, **Authorization Server engineer** và **Resource Server engineer** triển khai nhất quán.

### 5.1. Mẫu tài liệu audience

| Mục phải công bố | Nội dung ví dụ cho Orders API |
|---|---|
| **Tên Resource Server** | `Orders API` |
| **Chủ sở hữu** | Nhóm phụ trách dịch vụ đơn hàng |
| **Issuer được tin cậy** | `https://auth.example.test` |
| **Định danh audience chuẩn** | `orders-api` |
| **Resource indicator từ client (nếu hỗ trợ RFC 8707)** | `https://api.example.test/orders` |
| **Ánh xạ resource → aud** | URI trên được AS ánh xạ thành `orders-api` |
| **Môi trường** | prod; staging dùng issuer/audience riêng theo cấu hình |
| **Loại token** | Opaque access token, cơ chế Bearer hoặc sender-constrained theo profile |
| **Nguồn xác minh** | Introspection endpoint AS tin cậy |
| **Metadata bắt buộc theo contract API** | `active`, `aud`, `scope` và hạn token theo hợp đồng |
| **Scope cần thiết theo endpoint** | `GET /orders` cần `orders:read`; `POST /orders` cần `orders:write` |
| **Chính sách audience** | Exact match phần tử `orders-api`; không cho alias tùy ý |
| **Chính sách tenant** | Quyền truy cập dữ liệu tenant kiểm tra riêng |
| **TTL/cache/revoke** | Cache dương tối đa 15 giây hoặc sớm hơn nếu `exp` gần hết |
| **Lỗi API** | 401 token sai audience, 403 thiếu scope/quyền, 503 không thể xác minh |
| **Thay đổi/phiên bản** | Có quy trình cập nhật registry và giai đoạn chuyển đổi có thời hạn |

**Các giá trị trên chỉ là ví dụ tài liệu**, không phải cấu hình OAuth bắt buộc. Trong sản phẩm thực, phải ghi rõ URI, issuer, định danh audience và chính sách đã được người sở hữu dịch vụ xác nhận.

### 5.2. Phần “không được suy diễn” trong tài liệu

Tài liệu nên nói trực tiếp:

- Client không được dùng `client_id` làm `aud` nếu AS không có quy tắc như vậy.
- Dịch vụ không được tự ánh xạ một URL tùy ý thành audience tin cậy.
- `scope=orders:read` **không** cho phép gọi Orders API nếu `aud=payments-api`.
- API không chấp nhận token thiếu `aud` chỉ vì `active:true`, trừ khi có cơ chế ràng buộc khác đã được duyệt.
- `aud` không thay thế xác minh token còn hạn, scope và quyền trên đối tượng nghiệp vụ.

Việc công bố các quy tắc cấm này giúp giảm “mặc định ngầm” khi nhiều nhóm phát triển ở các thời điểm khác nhau.

## 6. Cấu hình audience ở Authorization Server

Khi client yêu cầu token, AS cần xét:

1. **Client đã đăng ký** và còn hoạt động không?
2. **Grant hợp lệ** với client và chủ thể hay không?
3. **Resource được phép** đối với client/grant/tenant không?
4. **Scope được cấp** có phù hợp với resource đã yêu cầu không?
5. **Audience nào thực sự được đưa vào metadata** của access token?
6. **TTL và sender constraint** có phù hợp với rủi ro của resource không?

Một mô hình cấu hình nội bộ:

```yaml
resource_registry:
  - resource_uri: https://api.example.test/orders
    audience_id: orders-api
    allowed_scopes:
      - orders:read
      - orders:write
  - resource_uri: https://api.example.test/payments
    audience_id: payments-api
    allowed_scopes:
      - payments:read
      - payments:create
```

Đây là **YAML minh họa cấu hình nội bộ**, không phải file cấu hình chuẩn của OAuth hoặc một sản phẩm Authorization Server cụ thể. Giá trị trong registry phải được quản trị và bảo vệ; client không có quyền tự thêm resource vào registry chỉ bằng cách gửi request.

### 6.1. Bản ghi opaque access token có audience

```json
{
  "token_fingerprint": "<server-side-hmac>",
  "issuer": "https://auth.example.test",
  "client_id": "orders-portal",
  "grant_id": "grant-456",
  "subject_id": "employee-123",
  "audiences": ["orders-api"],
  "scope": ["orders:read"],
  "issued_at": 1796461200,
  "expires_at": 1796461800,
  "status": "ACTIVE"
}
```

Metadata trên giúp AS introspect và thu hồi token. **Opaque access token không bắt buộc chứa `aud` bên trong chuỗi token**; dữ liệu có thể chỉ tồn tại tại AS/token store.

AS nên sinh token bằng CSPRNG có entropy mạnh, lưu fingerprint/HMAC phù hợp thay vì raw token khi thiết kế cho phép, và **commit metadata trước khi trả token thành công**. Token có audience đúng nhưng chưa được lưu trạng thái có thể bị API từ chối bất thường ngay sau khi cấp.

## 7. Client yêu cầu audience thông qua resource indicator

RFC 8707 hỗ trợ tham số `resource` để client chỉ định **Resource Server dự kiến dùng access token**. Cú pháp thường là một **URI tuyệt đối** được AS chấp nhận theo quy tắc của chuẩn và cấu hình.

### 7.1. Authorization Code + PKCE

Client muốn gọi Orders API với scope `orders:read`:

```http
GET /authorize?response_type=code&client_id=orders-portal&redirect_uri=https%3A%2F%2Fapp.example.test%2Fcallback&scope=orders%3Aread&resource=https%3A%2F%2Fapi.example.test%2Forders&state=<opaque-state>&code_challenge=<pkce-challenge>&code_challenge_method=S256 HTTP/1.1
Host: auth.example.test
```

AS kiểm tra redirect URI, client, PKCE, grant, consent và resource. Sau authorization code, client đổi code tại token endpoint bằng các tham số tương ứng. Nếu AS/contract yêu cầu khai lại resource tại token endpoint, client phải tuân thủ, **không được âm thầm đổi đích token sang một tài nguyên ngoài grant**.

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&client_id=orders-portal&code=<authorization-code>&redirect_uri=https%3A%2F%2Fapp.example.test%2Fcallback&code_verifier=<original-pkce-verifier>&resource=https%3A%2F%2Fapi.example.test%2Forders
```

Đây là ví dụ **public client dùng PKCE**. Confidential client phải xác thực thêm theo phương thức đã đăng ký. Cách AS xử lý `resource` tại mỗi endpoint phải được tài liệu triển khai công bố rõ.

### 7.2. Client Credentials

Một backend service có thể xin token cho Orders API bằng grant `client_credentials`:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <confidential-client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=orders%3Aread&resource=https%3A%2F%2Fapi.example.test%2Forders
```

AS chỉ cấp token khi client được phép sử dụng grant này và có quyền với resource/scope tương ứng. **Client Credentials grant không tự đại diện cho một người dùng**; nếu API áp dụng chính sách người dùng, nó phải biết ngữ nghĩa subject của grant.

### 7.3. Phản hồi token endpoint

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "AT-opaque-orders-only",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders:read"
}
```

Theo OAuth 2.0, phản hồi token endpoint như trên **không bắt buộc có trường `aud`**. AS có thể lưu audience phía server và công bố cho Resource Server qua introspection.

**Không được suy ra token dành cho Orders API chỉ vì client đã gửi tham số `resource`**. Token phải là kết quả của AS đã xác minh, và RS phải kiểm tra metadata được AS xác nhận. Nếu client cần biết token dành cho resource nào, cần hợp đồng/metadata phù hợp với AS thay vì tự đọc chuỗi opaque.

## 8. Resource Server kiểm tra audience qua introspection

Resource Server cần biết **audience mà chính nó chấp nhận** trước khi xử lý request. Đây là dữ liệu cấu hình tin cậy, không lấy từ header/query do client tùy ý khai báo.

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant O as Orders API
    participant A as Authorization Server
    participant P as Payments API
    C->>O: Authorization: Bearer AT-ORDERS
    O->>A: POST /introspect, token=AT-ORDERS
    A-->>O: active=true, aud=orders-api, scope=orders:read
    O->>O: Kiểm tra aud=orders-api và scope
    O-->>C: Cho phép khi đủ quyền nghiệp vụ
    C->>P: Authorization: Bearer AT-ORDERS
    P->>A: POST /introspect, token=AT-ORDERS
    A-->>P: active=true hoặc active=false theo chính sách công bố
    P->>P: Không có bằng chứng aud=payments-api
    P-->>C: Từ chối token sai audience
```

### 8.1. Request introspection

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <orders-api-introspection-credentials>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=AT-opaque-orders-only&token_type_hint=access_token
```

**Credential trong header Basic là của Resource Server** được phép gọi introspection. Token trong tham số `token` là bearer access token của client đang được kiểm tra. Endpoint phải được xác thực, bảo vệ bằng TLS và được lựa chọn từ **cấu hình AS tin cậy**, không từ URL do client đưa vào.

### 8.2. Phản hồi introspection

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": true,
  "client_id": "orders-portal",
  "sub": "employee-123",
  "token_type": "Bearer",
  "aud": "orders-api",
  "scope": "orders:read",
  "exp": 1796461800
}
```

Quy trình xét quyền tại Orders API:

1. Xác minh response tới từ **AS đáng tin** và parser JSON xử lý đúng schema.
2. `active` phải là boolean `true`.
3. `aud` phải chứa **đúng audience đã cấu hình cho Orders API**, ví dụ `orders-api`.
4. `scope` phải chứa quyền endpoint yêu cầu, ví dụ `orders:read`.
5. `exp` và ràng buộc thời gian/chủ thể theo hợp đồng phải hợp lệ.
6. Nếu token sender-constrained (DPoP/mTLS), API xác minh proof/chứng thư tương ứng.
7. Kiểm tra subject/client có được đọc **đơn hàng cụ thể của tenant tương ứng** hay không.

**Audience nên được kiểm tra trước khi dùng metadata token để cấp quyền nghiệp vụ.** Điều đó giúp API loại sớm token không dành cho mình và giảm rủi ro sử dụng nhầm identity/scope của Resource Server khác.

## 9. Kiểu dữ liệu và cách so khớp `aud`

Theo RFC 7662, `aud` có thể là **string** hoặc **danh sách string**. Do đó cần xử lý cả hai dạng khi hợp đồng AS cho phép:

```json
{
  "active": true,
  "aud": "orders-api"
}
```

```json
{
  "active": true,
  "aud": ["orders-api", "reporting-api"]
}
```

Đây **không** phải CSV, cũng không phải chuỗi scope cách nhau bằng dấu cách. `aud` dùng **so khớp từng phần tử** với audience mà API đã đăng ký.

### 9.1. So khớp chính xác, không kiểm tra substring

**Sai:**

```javascript
const aud = "orders-api-admin";
const allowed = aud.includes("orders-api"); // true, nhưng không đúng audience!
```

**Đúng:**

```javascript
function audienceMatches(aud, expectedAudience) {
  if (typeof expectedAudience !== "string" || !expectedAudience) {
    return false;
  }
  if (typeof aud === "string") {
    return aud === expectedAudience;
  }
  if (Array.isArray(aud) &&
      aud.every(x => typeof x === "string" && x.length > 0)) {
    return aud.includes(expectedAudience);
  }
  return false;
}

audienceMatches("orders-api", "orders-api");                   // true
audienceMatches("orders-api-admin", "orders-api");             // false
audienceMatches(["orders-api", "reporting-api"], "orders-api"); // true
audienceMatches(["payments-api"], "orders-api");               // false
audienceMatches(null, "orders-api");                           // false
```

Ví dụ chỉ thực hiện **kiểm tra audience** sau khi token/response được xác minh từ nguồn tin cậy. Đối với URI audience, nên quy định **phương thức canonicalization/so sánh** rõ trong hợp đồng. Nếu không có quy tắc chuẩn hóa đáng tin giữa AS và RS, ưu tiên so khớp đúng chuỗi đã đăng ký.

### 9.2. Các trường hợp không được tự coi là tương đương

```text
orders-api                  != orders-api-admin
https://api.example.test    != https://api.example.test/orders
https://api.example.test/a  != https://api.example.test/b
orders-api                  != ORDERS-API  (nếu không có contract khác)
```

Không dùng `startsWith`, regex mở rộng quá mức, wildcard không có kiểm soát hay phép so sánh hostname đơn giản để thay audience check. Không cho phép client tự đăng ký alias audience bằng query parameter.

### 9.3. Khi `aud` thiếu hoặc sai kiểu

```json
{"active": true, "scope": "orders:read"}
```

Trường `aud` vắng mặt vẫn có thể phù hợp RFC 7662. Nhưng nếu **Orders API có chính sách audience bắt buộc**, nó thiếu bằng chứng token dành cho mình, nên **từ chối an toàn** hoặc dùng một cơ chế ràng buộc đã được thiết kế và phê duyệt riêng.

Các giá trị như `aud:null`, `aud:42`, `aud:["orders-api", 42]` hoặc một object không phù hợp schema phải bị từ chối nếu contract yêu cầu `aud` là string hoặc danh sách string. Không ép kiểu tùy tiện thành một chuỗi gần đúng.

## 10. Multi-audience token: khi nào hợp lý và rủi ro là gì?

Một token có thể được AS phát hành cho **nhiều Resource Server** theo chính sách đã xác minh. Trong introspection, `aud` có thể là danh sách:

```json
{
  "active": true,
  "aud": ["orders-api", "reporting-api"],
  "scope": "orders:read reports:read",
  "exp": 1796461800
}
```

Không có nghĩa mỗi API trong danh sách được phép **mọi scope** trong token. Từng Resource Server vẫn phải kiểm tra chính audience của mình và những scope phù hợp, cùng quyền trên dữ liệu.

### 10.1. Rủi ro multi-audience

- **Giảm phân tách:** cùng một bearer token có thể được trình bày ở nhiều API; nếu một API rò token, các API còn lại trong audience có thể bị ảnh hưởng.
- **Nhầm lẫn quyền:** API nhìn thấy `reports:read` và vô tình áp dụng vào tài nguyên Orders nếu không có mapping scope rõ.
- **Khó thu hồi riêng:** cần thiết kế để ngừng chấp nhận token ở một audience mà không làm sai trạng thái ở audience khác.
- **Cache khác ngữ cảnh:** introspection response có thể được AS giới hạn theo caller; cache phải gắn với Resource Server đúng.
- **Token exchange/gateway:** một dịch vụ trung gian chuyển tiếp token đến API khác cần có quy tắc delegation/đổi token rõ, không tự mở audience.

### 10.2. Ưu tiên audience hẹp theo least privilege

Trong nhiều kiến trúc microservice, **mỗi token nên hướng đến một Resource Server cụ thể**. Nếu client cần gọi hai API, nó có thể xin token cho từng resource theo khả năng và chính sách AS. Multi-audience chỉ nên dùng khi AS và các RS **cố ý chia sẻ một ranh giới tin cậy** và rủi ro đã được đánh giá.

**RFC 8707 không bảo đảm mọi AS phải chấp nhận nhiều tham số `resource`.** Khả năng cấp token đa tài nguyên, giới hạn audience và lỗi `invalid_target` phụ thuộc đặc tả áp dụng và chính sách của AS. Tài liệu triển khai phải ghi rõ số resource được hỗ trợ và cách AS xử lý yêu cầu vượt quyền.

## 11. Audience trong các grant và thay đổi vòng đời token

### 11.1. Authorization Code + PKCE

Client chọn `resource` khi bắt đầu yêu cầu ủy quyền, và AS liên kết lựa chọn đích với grant. Khi đổi authorization code, client không được dùng code của Orders API để xin access token cho Payments API nếu grant/AS policy không cho phép.

### 11.2. Client Credentials

Đối với client dịch vụ `warehouse-sync`, audience gắn với API dịch vụ được cấp quyền. Token có `aud=inventory-api` không tự mang quyền gọi `payments-api`; client xác thực mạnh **không làm audience check trở nên thừa**.

### 11.3. Refresh token

Khi client xin access token mới từ refresh token, AS phải kiểm tra **client, grant, resource và scope** theo chính sách. Một refresh token ban đầu dành cho quyền đọc Orders API **không trở thành giấy phép xin token cho Payments API** chỉ vì request refresh gửi thêm `resource=.../payments`.

```text
Grant gốc:  orders:read đối với orders-api
Refresh:    xin orders-api + orders:read  -> có thể được phép
Refresh:    xin payments-api + payments:create -> phải kiểm tra/từ chối
```

Nếu grant ban đầu được cấp hợp lệ cho **nhiều tài nguyên** và AS hỗ trợ chọn resource tại bước refresh, AS có thể phát hành token hẹp cho một resource tương ứng. Quy tắc này cần có trong **hợp đồng AS và cấu hình client**, không được suy từ token opaque.

### 11.4. Token exchange / on-behalf-of

Một backend nhận token từ frontend cho `frontend-api`, sau đó cần gọi `reporting-api`. **Không nên tự chuyển tiếp bearer token** nếu `reporting-api` không nằm trong audience. Hệ thống có thể sử dụng **token exchange** (RFC 8693) hoặc một cơ chế delegation được AS hỗ trợ để xin token mới có đúng audience/quyền.

Việc đổi token phải được AS kiểm soát theo client, chủ thể, actor, scope và resource; **token exchange không tự cho phép nâng quyền**.

## 12. Audience và quyết định ủy quyền của Resource Server

Một mô hình xét quyền phù hợp:

```text
ALLOW =
    introspection_response_from_trusted_AS
    AND token.active == true
    AND audience_contains(token.aud, this_API.expected_audience)
    AND token_has_required_scope(token.scope, endpoint)
    AND token_within_time_limits(token.exp, policy)
    AND token_meets_sender_binding_if_required
    AND subject_or_client_can_access_business_object
```

**Audience đúng vẫn chưa đủ để truy cập API.** Ví dụ token được cấp cho Orders API và có `orders:read` nhưng subject không được xem đơn hàng của tenant khác. API phải từ chối ở bước object-level authorization.

### 12.1. Phân biệt HTTP 401, 403 và 503

| Tình huống | Phân loại | Phản hồi API thông thường |
|---|---|---|
| Thiếu access token | Chưa xác thực với API | HTTP `401` |
| Introspection `active:false` | Token không hợp lệ/không được chấp nhận | HTTP `401`; có thể `invalid_token` |
| Token active nhưng sai audience | Token không dành cho Resource Server này | Từ chối, thường HTTP `401` |
| Token đúng audience nhưng thiếu scope | Đủ căn cứ xác thực, thiếu quyền | HTTP `403`; có thể `insufficient_scope` |
| Đúng audience/scope nhưng không có quyền với object | Không đủ quyền nghiệp vụ | HTTP `403` hoặc `404` theo policy |
| Introspection timeout/`5xx`, không có cache hợp lệ | Không thể xác minh | Fail closed; thường lỗi dịch vụ như HTTP `503` |
| Introspection HTTP `401` từ AS | Credential gọi introspection của RS có lỗi | Lỗi tích hợp/xác thực RS, **không** chứng minh token user bị thu hồi |

Ví dụ sai audience:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
```

Ví dụ thiếu scope:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders:write"
```

Phản hồi lỗi không nên đưa raw token hoặc chi tiết nội bộ về tenant, danh sách client/audience được phép. Tham số `scope` khi báo `insufficient_scope` cần cân nhắc tiết lộ thông tin theo hợp đồng API.

## 13. Pseudocode kiểm tra audience ở Resource Server

Đoạn sau minh họa chính sách an toàn, không phải mã production hoàn chỉnh. Thực tế cần TLS verification, timeout, caller authentication, JSON parser chặt, cache, ràng buộc proof và quyền nghiệp vụ.

```text
authorize_order_read(request, order_id):
    token = extract_single_bearer_access_token(request)
    if token is missing_or_malformed:
        return HTTP_401

    verification = introspect_or_reuse_valid_cache(
        token,
        trusted_authorization_server,
        orders_api_introspection_credentials
    )
    if verification.service_or_network_error:
        return HTTP_503
    if verification.introspection_caller_auth_failed:
        audit_internal_configuration_error()
        return HTTP_503
    if verification.http_status != 200 or invalid_json(verification.body):
        return HTTP_503

    metadata = verification.body
    if type(metadata.active) != BOOLEAN:
        return HTTP_503
    if metadata.active == false:
        return HTTP_401

    audience = parse_string_or_string_array(metadata.aud)
    if audience invalid_or_missing:
        return HTTP_401
    if not audience.contains_exact("orders-api"):
        return HTTP_401

    if not valid_expiry_and_token_usage(metadata, trusted_policy):
        return HTTP_401
    if sender_constraint_required(metadata, trusted_policy):
        if not proof_or_certificate_matches_current_request(request, metadata):
            return HTTP_401

    if not scope_set(metadata.scope).contains_exact("orders:read"):
        return HTTP_403_INSUFFICIENT_SCOPE
    if not subject_can_read_order(metadata.sub, order_id):
        return HTTP_403_OR_404_PER_POLICY
    return ALLOW
```

**Không dùng `audience.contains_exact` trước khi xác minh trạng thái/token response từ AS tin cậy**. Cũng không có nhánh “thiếu audience nên cấp quyền theo scope” hoặc “AS timeout nên tin token vì trông hợp lệ”.

### 13.1. Ví dụ Java kiểm tra audience

Ví dụ sau chỉ thực hiện **bước so khớp audience** sau khi JSON đã được parse và dữ liệu đã đến từ AS tin cậy:

```java
import java.util.List;
import java.util.Objects;

public final class AudiencePolicy {
    private AudiencePolicy() {}

    public static boolean matches(Object aud, String expected) {
        if (expected == null || expected.isEmpty()) return false;
        if (aud instanceof String) {
            return expected.equals(aud);
        }
        if (aud instanceof List<?>) {
            List<?> values = (List<?>) aud;
            if (values.isEmpty()) return false;
            for (Object value : values) {
                if (!(value instanceof String) || ((String) value).isEmpty()) {
                    return false;
                }
            }
            return values.contains(expected);
        }
        return false;
    }

    public static void main(String[] args) {
        System.out.println(matches("orders-api", "orders-api")); // true
        System.out.println(matches("orders-api-admin", "orders-api")); // false
        System.out.println(matches(
                List.of("orders-api", "reporting-api"), "orders-api")); // true
        System.out.println(matches(List.of("payments-api"), "orders-api")); // false
    }
}
```

`List.of` yêu cầu Java 9 trở lên. Trong Java 8 có thể dùng danh sách tạo bằng `Arrays.asList`. Bước kiểm tra audience phải đi cùng các bước `active`, issuer, scope, hạn, sender constraint và object-level authorization.

## 14. Caching introspection, thu hồi và audience

Đối với opaque access token, Resource Server có thể cache một phản hồi introspection dương để giảm network round-trip. **Audience là một phần của kết quả xác minh**, không được cache như quyền độc lập vĩnh viễn.

### 14.1. TTL cache và hạn token

```text
positive_cache_ttl =
    min(configured_policy_ttl, max(0, token_exp - current_time))
```

Ví dụ cache policy 15 giây nhưng `exp` chỉ còn 4 giây: kết quả dương không nên được dùng quá 4 giây. Nếu AS không cung cấp `exp`, cần TTL độc lập giới hạn hoặc từ chối theo hợp đồng API có yêu cầu thời hạn bắt buộc.

### 14.2. Ngăn nhầm cache giữa các Resource Server

Một Authorization Server có thể giới hạn metadata trả về **theo bên gọi introspection**. Ví dụ Orders API có thể thấy đầy đủ metadata token của mình; Payments API có thể chỉ nhận `{"active":false}` hoặc thông tin hạn chế với cùng token.

Cache của Resource Server nên ràng buộc **token, AS/issuer, audience hoặc RS và policy xác minh liên quan**. Không dùng một cache global có key chỉ là chuỗi token, rồi chia sẻ response Orders API cho Payments API như thể cùng một quyền.

Cân nhắc dùng HMAC/fingerprint làm cache key thay vì raw token để giảm rò credential qua log/monitoring. Quản lý TTL, eviction và quyền truy cập cache như dữ liệu bảo mật.

### 14.3. Thay đổi audience sau khi token đã phát hành

Giả sử AS đổi cấu hình client từ `aud=orders-api` sang `aud=payments-api`. **Không được tự coi token cũ đã đổi audience**. Token đã phát hành có metadata riêng; muốn loại token cũ cần revoke/grant-state gating, thay đổi version/epoch đáng tin hoặc để token hết hạn theo chính sách.

Khi thu hồi, introspection mới có thể trả `active:false`. Tuy nhiên, API đang cache `active:true` vẫn có thể chấp nhận token cũ **trong TTL cache còn lại**. Một yêu cầu bảo mật “ngừng nhận token Orders trong 5 giây” cần TTL hoặc invalidation đáp ứng mục tiêu đó.

### 14.4. Khả năng chịu lỗi

Khi AS/introspection không khả dụng:

- Không tự suy ra audience chỉ từ client ID hoặc cấu trúc opaque token.
- Không chấp nhận token chưa từng được kiểm tra chỉ vì có đúng số ký tự.
- Chỉ tái sử dụng cache dương **còn hạn và đúng ngữ cảnh** nếu policy cho phép.
- Nếu không có bằng chứng xác minh hợp lệ, **fail closed** và trả lỗi dịch vụ thích hợp.

**Timeout không đồng nghĩa `active:false`**, còn HTTP 200 introspection **không đồng nghĩa `active:true`**. Hai sai lầm này thường khiến lỗi hạ tầng bị chẩn đoán nhầm hoặc hệ thống cấp quyền không có căn cứ.

## 15. Bảo vệ audience trước token confusion và SSRF

### 15.1. Token redirect/cross-resource use

Nếu API A và API B chỉ kiểm tra `active:true` mà bỏ qua audience, token của A có thể bị gửi sang B rồi được chấp nhận khi scope trùng tên. Cần:

- AS ràng buộc access token với Resource Server mục tiêu.
- RS kiểm tra audience đúng giá trị được cấu hình.
- Scope được xét **trong ngữ cảnh resource**.
- Gateway/sidecar không làm mất bước audience check ở downstream.

### 15.2. Issuer mix-up và endpoint introspection sai đích

Trong hệ thống nhiều Authorization Server, đừng suy ra endpoint introspection từ một chuỗi trong opaque token hoặc URL do client cung cấp. Làm vậy có nguy cơ **gửi bearer token đến máy chủ không đáng tin**, tạo rò credential hoặc SSRF.

Chọn AS và endpoint introspection theo **cấu hình issuer/tenant/route đáng tin**. Nếu có nhiều AS phát hành token cho cùng audience ID ngắn, RS còn phải kiểm tra **nguồn phát hành tin cậy**; audience giống nhau không biến hai issuer thành tương đương.

### 15.3. Sender-constrained token

Token có thể được ràng buộc với khóa/chứng thư theo DPoP hoặc mTLS. Khi đó Resource Server phải kiểm tra proof/chứng thư **trong request hiện tại**, không chỉ kiểm tra `aud` và `active`.

Một token `aud=orders-api` với DPoP proof không hợp lệ vẫn phải bị từ chối. Audience và sender constraint giải quyết **hai câu hỏi khác nhau**: “token dành cho ai?” và “ai chứng minh đang sở hữu khóa gắn với token?”.

## 16. Thay đổi audience và quản lý phiên bản tài liệu

Audience là một **hợp đồng liên dịch vụ**. Thay đổi identifier mà không phối hợp có thể gây lỗi xác thực hàng loạt hoặc tệ hơn, khiến một API chấp nhận nhầm token cho dịch vụ khác.

### 16.1. Quy trình thay đổi có kiểm soát

1. **Đăng ký audience mới** trong registry của AS; xác định chủ sở hữu và lý do thay đổi.
2. **Xác định cơ chế ánh xạ resource → audience** cho client và AS.
3. **Định nghĩa policy Resource Server**: audience mới, thời điểm chuyển và các giá trị cũ được chấp nhận trong thời gian nào.
4. **Đồng bộ client**: cấu hình `resource`, SDK, tài liệu và khả năng xin token mới.
5. **Triển khai theo giai đoạn**: hỗ trợ song song có giới hạn nếu cần, với log để theo dõi traffic sử dụng audience cũ.
6. **Hạn chế token cũ**: dùng TTL, thu hồi hoặc version/epoch nếu cần loại trước hạn.
7. **Kết thúc giai đoạn chuyển đổi**: xóa alias cũ và quy tắc so khớp rộng sau thời hạn thống nhất.
8. **Kiểm thử lại** tất cả API/gateway/sidecar và tài liệu lỗi, đặc biệt kiểm thử token audience cũ/mới xuyên dịch vụ.

### 16.2. Ví dụ migration từ service ID sang URI

```text
Trước: aud = "orders-api"
Sau:   aud = "https://api.example.test/orders"
```

Trong giai đoạn chuyển đổi, Orders API có thể được **cấu hình tường minh** để chấp nhận **cả hai giá trị** từ **issuer tin cậy** và trong một thời gian hữu hạn. Không nên triển khai `aud.startsWith("orders")` hoặc chấp nhận mọi URI thuộc một domain, vì các luật này mở rộng audience ngoài phạm vi mong muốn.

Nếu token đa audience không cần thiết, nên tiếp tục phát hành **một audience theo phiên bản token** và cấu hình RS chấp nhận hai dạng trong khoảng thời gian ngắn. Việc cố ý phát hành token chứa cả audience cũ và mới cũng cần đánh giá rủi ro và không được tự cho phép.

## 17. Tình huống thực tế: Orders API, Payments API và Report API

Một hệ thống có ba Resource Server:

| API | Audience được công bố | Scope điển hình |
|---|---|---|
| Orders API | `orders-api` | `orders:read`, `orders:write` |
| Payments API | `payments-api` | `payments:read`, `payments:create` |
| Reporting API | `reporting-api` | `reports:read` |

Client `operations-portal` có grant được phép đọc Orders nhưng **không** được tạo thanh toán. AS cấp opaque token `AT1` với:

```json
{
  "active": true,
  "client_id": "operations-portal",
  "sub": "employee-123",
  "aud": "orders-api",
  "scope": "orders:read",
  "exp": 1796461800
}
```

### 17.1. Ma trận quyết định

| Request | Bước audience | Bước scope/quyền | Kết quả |
|---|---|---|---|
| `GET /orders/123` với AT1 | Đúng `orders-api` | Có `orders:read`; subject đúng tenant | Cho phép |
| `POST /orders` với AT1 | Đúng `orders-api` | Thiếu `orders:write` | `403 insufficient_scope` khi phù hợp |
| `GET /payments` với AT1 | **Sai `payments-api`** | Không xét scope như quyền thay thế | Từ chối token |
| `GET /reports` với AT1 | **Sai `reporting-api`** | Không tự suy quyền từ `orders:read` | Từ chối token |
| `GET /orders/999` thuộc tenant khác | Đúng audience | Có scope nhưng sai tenant | Từ chối theo object-level policy |
| `GET /orders/123` sau revoke | Metadata cũ có audience đúng | `active:false` sau introspection mới | Từ chối token |
| Request khi AS timeout, cache đã hết TTL | Không có kết quả audience/trạng thái mới đáng tin | Không thể cấp quyền | Fail closed, lỗi dịch vụ |

Nếu client cần truy cập Payments API, nó phải có **authorization grant và scope hợp lệ cho `payments-api`**. Việc sở hữu token Orders hoặc đã đăng nhập vào cùng hệ thống không tự tạo quyền thanh toán.

### 17.2. Tại sao hợp đồng audience giúp triển khai đồng nhất?

Khi tài liệu thống nhất rằng `orders-api` là audience chuẩn và mapping `resource=https://api.example.test/orders` do AS quản lý:

- Client biết cách xin token đúng đích.
- AS không cấp token cho resource không được grant.
- Orders API biết chính xác giá trị để kiểm tra.
- Payments API biết phải từ chối token Orders.
- Đội vận hành biết phải kiểm thử gì khi thay đổi domain, scope hoặc cấu hình issuer.

**Tài liệu audience tạo ranh giới trách nhiệm giữa các hệ thống**, nhưng chỉ an toàn khi code và test thực thi đúng hợp đồng đó.

## 18. Ma trận kiểm thử audience

| Ca kiểm thử | Đầu vào / trạng thái | Kỳ vọng |
|---|---|---|
| Audience đúng | `aud="orders-api"` tại Orders API | Qua bước audience; xét tiếp scope/quyền |
| Audience khác | `aud="payments-api"` tại Orders API | Từ chối |
| Chuỗi con | `aud="orders-api-admin"` tại Orders API | Từ chối, không dùng substring |
| Khác hoa/thường | `aud="ORDERS-API"` với contract `orders-api` | Từ chối khi không có alias được quy định |
| URI prefix giả | `aud="https://api.example.test/orders-admin"` | Không chấp nhận như `.../orders` |
| Dạng list | `aud=["orders-api","reporting-api"]` | Chỉ chấp nhận ở API có audience nằm trong list, vẫn xét scope |
| List rỗng | `aud=[]` | Không chứng minh audience, từ chối |
| List chứa sai kiểu | `aud=["orders-api",123]` | Sai schema/hợp đồng, từ chối |
| Thiếu `aud` | `active=true`, không có audience | Từ chối theo policy cần audience, trừ ràng buộc đáng tin thay thế |
| `active:false` | Response không có `aud` | Từ chối ngay |
| Scope đúng nhưng aud sai | `scope=orders:read`, `aud=payments-api` | Từ chối |
| Aud đúng nhưng thiếu scope | `aud=orders-api`, `scope=orders:read` khi endpoint cần write | `403 insufficient_scope` |
| Audience đúng, sai tenant | Token của tenant khác | Từ chối object-level policy |
| Client yêu cầu resource không đăng ký | `resource=https://attacker.test/api` | AS không cấp token cho resource ngoài quyền |
| Refresh đổi resource vượt grant | RT của Orders xin token Payments | AS từ chối theo grant/resource policy |
| Multi-issuer trùng audience | Token do issuer không tin cậy phát hành | RS từ chối |
| Cache của API khác | Reuse metadata Orders từ cache chung tại Payments | Phải bị chặn bằng cache isolation/RS check |
| Token bị revoke | AS `active:false` sau thu hồi | RS từ chối sau cache TTL/invalidation |
| AS không khả dụng | Timeout, cache hết hạn | Fail closed, không mặc định audience |
| Migration alias cũ/mới | Cả hai được allowlist tạm | Chấp nhận đúng giai đoạn, hết giai đoạn thì từ chối alias cũ |
| DPoP/mTLS ràng buộc | Aud đúng nhưng proof/cert sai | Từ chối |

Kiểm thử cần được chạy tại **tất cả đường truy cập thực tế**, gồm API Gateway, sidecar, service mesh và Resource Server trực tiếp. Đừng chỉ chạy test một instance AS rồi kết luận toàn hệ thống đã đồng nhất audience registry.

## 19. Những hiểu lầm thường gặp

**“Có access token hợp lệ là gọi được mọi API do cùng AS bảo vệ.”** Sai. Resource Server phải xác minh token được cấp **đúng audience**.

**“Audience chính là scope.”** Sai. Audience giới hạn **đích nhận**; scope giới hạn **loại thao tác**. Một token có đúng scope nhưng sai audience vẫn không được chấp nhận.

**“Audience là client ID.”** Sai. Client ID nhận diện ứng dụng; audience nhận diện tài nguyên đích. Hai giá trị có thể tình cờ giống chuỗi nhưng không có quan hệ mặc định.

**“Opaque token không chứa claims nên không cần audience.”** Sai. AS vẫn có thể lưu `aud` ở metadata và công bố qua introspection; RS cần kiểm tra ranh giới đích.

**“Introspection `active:true` đủ chứng minh token dành cho API.”** Sai. AS có thể xác nhận token active nhưng Resource Server cần audience đúng; AS có thể giới hạn công bố theo caller.

**“RFC 7662 bắt buộc mọi phản hồi active có `aud`.”** Sai. `aud` là trường tùy chọn trong chuẩn; API có thể yêu cầu nó trong hợp đồng riêng.

**“Gửi `resource` bất kỳ lên token endpoint thì AS phải cấp token cho đích đó.”** Sai. AS phải đánh giá client/grant/resource; có thể từ chối `invalid_target` theo ngữ cảnh RFC 8707.

**“Dùng `startsWith` cho URI audience là đủ an toàn.”** Sai. Hai API có cùng prefix vẫn khác ranh giới tin cậy; cần so khớp theo định danh/contract đã đăng ký.

**“Multi-audience luôn tốt hơn vì client gọi một lần được nhiều API.”** Không chắc. Nó có thể tăng phạm vi tái sử dụng bearer token và tác động khi token bị lộ.

**“Thay hostname hoặc đăng ký alias audience không ảnh hưởng token cũ.”** Không mặc nhiên. Việc đổi identifier có thể làm API từ chối token đã cấp; cần migration có thời hạn và kiểm thử.

**“Cache `active:true` có audience đúng thì không cần xét thu hồi.”** Sai. Token có thể bị revoke trong khi cache còn hạn; phải giới hạn TTL hoặc invalidation.

**“Gateway đã kiểm tra audience thì mọi backend tự động an toàn.”** Không mặc nhiên. Cần ngăn đường bypass gateway, bảo vệ identity context truyền xuống và giữ ranh giới trust theo cấu trúc triển khai.

## 20. Checklist tài liệu và triển khai audience

1. **Định danh Resource Server:** mô tả chính xác mỗi API hoặc nhóm API cùng ranh giới tin cậy.
2. **Issuer:** công bố AS nào đáng tin cho từng audience và môi trường.
3. **Audience identifier:** có giá trị chuẩn, namespace hợp lý, chủ sở hữu và quy trình tạo/đổi.
4. **Resource mapping:** nếu hỗ trợ RFC 8707, mô tả URI `resource` và ánh xạ tới audience metadata.
5. **Client registration:** client/grant nào có thể xin token cho từng resource/audience.
6. **Scope catalog:** scope nào có ý nghĩa tại audience nào; không lấy scope thay audience.
7. **Token issuance:** AS xác minh resource, grant, scope và commit metadata trước khi trả token.
8. **Introspection:** Resource Server gọi AS qua TLS với credential riêng; kiểm tra `active` và metadata đúng schema.
9. **Audience enforcement:** so khớp chính xác string/phần tử danh sách; từ chối audience thiếu/sai theo contract.
10. **Business authorization:** kiểm tra scope, tenant, subject, resource ownership và sender constraint nếu có.
11. **Multi-audience:** chỉ hỗ trợ khi có policy chủ động và phân tích tác động bảo mật.
12. **Refresh/exchange:** không mở rộng resource hoặc audience ngoài quyền grant mà AS cho phép.
13. **Lỗi HTTP:** phân biệt 401 token sai audience với 403 thiếu scope/quyền, 503 không thể xác minh.
14. **Cache:** TTL giới hạn bởi `exp` và mục tiêu thu hồi; cache tách ngữ cảnh Resource Server/issuer.
15. **Thu hồi:** quy định sự kiện revoke, độ trễ cache và cách ngăn token cũ được chấp nhận.
16. **Migration:** thay đổi identifier có kế hoạch, alias tạm thời có hạn, rollback và test xuyên dịch vụ.
17. **Kiểm thử âm tính:** token sai audience, tên gần giống, đa issuer, sai tenant, cache chéo API, token bị revoke.
18. **Giám sát:** đo audience mismatch, introspection failures, cache hit/miss và revoke-to-denial lag mà không log raw token.

## 21. Kết luận

**Tài liệu audience** là **hợp đồng xác định Resource Server nào được phép nhận một access token**. Với opaque access token, Authorization Server thường giữ audience trong metadata, có thể dùng `resource` theo RFC 8707 khi cấp token và công bố `aud` cho Resource Server qua introspection theo RFC 7662. **Audience không phải scope, client ID hay hostname tự suy ra**.

Một thiết kế an toàn cần **định danh audience rõ ràng, mapping được quản trị, AS chỉ cấp token cho resource/grant hợp lệ, Resource Server so khớp audience chính xác, rồi tiếp tục kiểm tra `active`, scope, hạn dùng, sender constraint và quyền trên dữ liệu**. Khi có nhiều API, nhiều issuer, caching và thu hồi, các yêu cầu này phải được ghi thành **tài liệu triển khai có phiên bản** và kiểm thử tại đường request thật. Đó là cách tránh token bị tái sử dụng ngoài đích được cấp và duy trì nguyên tắc **least privilege** trong hệ thống OAuth 2.0.

**Tài liệu chuẩn tham khảo:** RFC 6749 (OAuth 2.0 Authorization Framework), RFC 6750 (Bearer Token Usage), RFC 7009 (Token Revocation), RFC 7519 (JWT claim `aud`), **RFC 7662 (OAuth 2.0 Token Introspection)**, RFC 8414 (Authorization Server Metadata), **RFC 8707 (Resource Indicators for OAuth 2.0)**, RFC 8693 (OAuth 2.0 Token Exchange), RFC 9068 (JWT Profile for OAuth 2.0 Access Tokens), RFC 9449 (DPoP) và RFC 9700 (OAuth 2.0 Security Best Current Practice).
