# Resource identifier trong OAuth 2.0 và opaque access token

Trong chương **Audience** thuộc module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**, bài học này giải thích **resource identifier**: định danh tài nguyên đích mà OAuth client muốn truy cập bằng access token. Trọng tâm là tham số `resource` theo **RFC 8707 — Resource Indicators for OAuth 2.0**, quan hệ giữa resource identifier và **audience** của token, cũng như cách **Resource Server (RS)** kiểm tra token opaque thông qua **introspection** với **Authorization Server (AS)**.

Một token có thể hoàn toàn hợp lệ theo AS nhưng **không dành cho API đang nhận request**. Resource identifier giúp AS biết client đang xin token để dùng ở đâu, từ đó giảm nguy cơ một token bị lấy cắp hoặc sử dụng nhầm ở nhiều Resource Server khác nhau.

Sau bài học, bạn có thể:

1. Phân biệt resource identifier, audience, scope, issuer, client và đối tượng dữ liệu.
2. Hiểu cú pháp, mục đích và các vị trí có thể gửi tham số `resource` theo RFC 8707.
3. Thiết kế luồng AS cấp **opaque access token** giới hạn cho một API, sau đó RS kiểm tra `aud` khi introspect.
4. Giải thích các vấn đề bảo mật khi một client làm việc với nhiều API, tenant hoặc gateway.
5. Xử lý mismatch, token thiếu audience, caching, thu hồi và lỗi introspection theo nguyên tắc an toàn.
6. Viết hợp đồng AS–RS và các ca kiểm thử tránh **cross-resource token replay**.

## 1. Resource identifier là gì?

**Resource identifier** là một định danh được dùng để chỉ **protected resource** mà client dự định truy cập. Trong OAuth 2.0, protected resource thường là một API, nhóm API hoặc dịch vụ đứng sau Resource Server.

Ví dụ hệ thống bán hàng có ba API:

| Dịch vụ | Resource identifier minh họa | Chức năng |
| --- | --- | --- |
| Orders API | `https://orders.example.test/` | Đọc và quản lý đơn hàng |
| Billing API | `https://billing.example.test/` | Đọc và thanh toán hóa đơn |
| Reports API | `https://reports.example.test/` | Xem báo cáo |

Khi client muốn xin access token để đọc đơn hàng, nó có thể gửi `resource=https://orders.example.test/` đến AS **nếu AS hỗ trợ RFC 8707**.

Điểm cốt lõi: client đang **yêu cầu một đích sử dụng**, không tự quyết định rằng nó có quyền. AS vẫn phải xác minh client, grant, scope và chính sách đối với resource đó trước khi cấp token.

### Resource identifier không nhất thiết là URL gọi trực tiếp

Resource identifier có hình thức URI nhưng **không buộc phải trùng toàn bộ URL của từng API endpoint**. Ví dụ:

- Resource identifier: `https://orders.example.test/`.
- Request thực tế: `GET https://orders.example.test/v1/orders/123`.
- Audience trong introspection: có thể là `["https://orders.example.test/"]` hoặc định danh tương đương đã thỏa thuận, ví dụ `["orders-api"]`.

Các hệ thống có thể đặt Resource Server phía sau gateway, thay đổi hostname vật lý hoặc có nhiều bản triển khai. Vì vậy, định danh resource nên là **danh tính logic ổn định theo hợp đồng**, không phải cách để client tùy ý trỏ AS tới một máy chủ trên mạng.

## 2. Resource identifier khác audience như thế nào?

Hai khái niệm gắn bó nhưng không hoàn toàn là một:

- **`resource`** trong authorization/token request: thông tin **client gửi tới AS** để nói nó muốn token cho tài nguyên đích nào.
- **Audience (`aud`)** trong metadata token/introspection: thông tin **AS xác nhận** về đối tượng/API được phép nhận token.
- **Audience validation tại RS**: việc RS so sánh metadata đáng tin cậy với danh tính tài nguyên mà chính nó đang bảo vệ.

Một minh họa:

```text
Client yêu cầu:
    resource = https://orders.example.test/
    scope    = orders:read

AS kiểm tra và cấp:
    opaque access token = <giá trị ngẫu nhiên>
    audience            = orders-api
    scope               = orders:read

Orders API introspect:
    active = true
    aud    = [orders-api]
    scope  = orders:read
```

Trong ví dụ, AS ánh xạ URI resource thành audience nội bộ `orders-api`. Việc ánh xạ này **phải được thỏa thuận và kiểm soát**, không phải một chuyển đổi mặc định do RFC 8707 bắt buộc.

| Thuộc tính | Câu hỏi | Nguồn tin cậy |
| --- | --- | --- |
| `resource` | Client định sử dụng token ở tài nguyên nào? | Yêu cầu từ client, phải được AS kiểm tra |
| `aud` | Token thực sự được cấp cho API/tài nguyên nào? | Metadata do AS xác minh |
| `scope` | Token có thể làm loại thao tác gì? | Phạm vi AS đã cấp |
| `iss` / issuer context | Miền phát hành token là ai? | AS đáng tin cậy và metadata theo hợp đồng |
| `sub` hoặc `client_id` | Chủ thể hay workload nào được ủy quyền? | Metadata AS theo grant |
| Object/tenant policy | Caller có quyền với bản ghi cụ thể không? | Chính sách và dữ liệu của RS |

**Sai lầm thường gặp:** thấy `scope=orders:read` rồi suy ra token chắc chắn dành cho Orders API. Scope và audience có thể liên hệ qua chính sách, nhưng **scope không tự thay thế bằng chứng audience**.

## 3. Resource identifier trong RFC 8707

**RFC 8707** bổ sung tham số `resource` để client chỉ rõ resource đích khi yêu cầu OAuth authorization hoặc access token. Tham số này được gọi là **Resource Indicator**.

Theo đặc tả, một giá trị `resource`:

- **Phải là absolute URI** theo RFC 3986.
- **Không được chứa fragment** (phần sau dấu `#`).
- Có thể dùng trong các luồng được AS hỗ trợ tại **authorization endpoint** và/hoặc **token endpoint**.
- Có thể xuất hiện **nhiều lần**, khi client muốn chỉ định nhiều resource đích theo chính sách của AS.

Ví dụ hợp lý:

```text
https://orders.example.test/
https://api.example.test/orders
https://services.example.test/reports
```

Ví dụ không đáp ứng quy tắc hoặc không nên dùng:

| Giá trị | Nhận xét |
| --- | --- |
| `/orders` | URI tương đối, **không** đáp ứng yêu cầu absolute URI |
| `https://orders.example.test/#history` | Có fragment, **không hợp lệ** làm resource indicator |
| `https://orders.example.test/` | Absolute URI, phù hợp để AS cân nhắc theo policy |
| `http://127.0.0.1:8080/admin` | Về mặt cú pháp có thể là absolute URI, nhưng **không nên được AS chấp nhận tùy ý** vì chính sách và rủi ro mạng nội bộ |
| `https://random-attacker.example/` | Absolute URI về cú pháp, **không có nghĩa AS phải cho phép** |

**Tính hợp lệ của URI khác với quyền được phép xin token cho resource đó.** AS phải áp dụng resource registry/allowlist và chính sách ủy quyền; đừng xem bất kỳ URL đúng cú pháp nào đều là Resource Server tin cậy.

### 3.1. Nên chọn định danh ổn định

Trong một hệ thống sản phẩm, ưu tiên:

1. Absolute URI gắn với danh tính logic của Resource Server.
2. Giá trị ít thay đổi khi route, node, vùng triển khai hoặc API version thay đổi.
3. Không đưa user ID, access token, secret, query nhạy cảm hay mã tenant tùy ý vào URI nếu không thật sự cần.
4. Có danh sách resource được đăng ký, chủ sở hữu dịch vụ và audience tương ứng.
5. Phân biệt rõ production, staging hoặc các miền bảo mật khác nếu chính sách không cho dùng chung token.

Resource identifier có thể có path; không phải mọi API nhất thiết phải chọn root origin. Điều quan trọng là **AS và RS thống nhất chính xác định danh**, ranh giới bảo mật và cách ánh xạ của nó.

### 3.2. Không coi resource là cơ chế discovery tùy ý

Tham số `resource` **không cấp quyền cho AS tải URL, kết nối mạng hoặc lấy metadata ở địa chỉ đó** mà không có kiểm soát. Nếu AS nhận URL do client tự cung cấp rồi dùng nó như đích HTTP nội bộ, có thể mở ra **SSRF**.

AS nên ánh xạ resource vào một **registry đã được quản trị**; kiểm tra URI và quyền của client trước khi phát hành token. Nếu có discovery, nó phải tuân theo trust model riêng, không dựa vào chuỗi request chưa được xác minh.

## 4. Luồng Resource Indicator qua Authorization Code Flow

Giả sử ứng dụng **Expense Reporter** muốn đọc đơn hàng của một người dùng. Nó bắt đầu **Authorization Code Grant với PKCE** và yêu cầu resource Orders API.

```mermaid
sequenceDiagram
    autonumber
    actor U as Người dùng
    participant C as Expense Reporter (OAuth Client)
    participant AS as Authorization Server
    participant TS as Token / Grant Store
    participant RS as Orders API

    U->>C: Chọn kết nối dữ liệu đơn hàng
    C->>AS: Authorization request + resource=Orders + scope + PKCE
    AS->>AS: Kiểm tra client, resource, scope và quyền
    AS-->>U: Xác thực/consent nếu cần
    U-->>AS: Đồng ý theo chính sách
    AS-->>C: Authorization code + state
    C->>AS: Đổi code + PKCE verifier + resource hợp lệ
    AS->>AS: Đối chiếu resource với grant và chính sách
    AS->>TS: Lưu opaque token với scope, audience, expiry
    TS-->>AS: Commit
    AS-->>C: access_token + token_type + expires_in
    C->>RS: GET /v1/orders/123 + Bearer token
    RS->>AS: Introspect token qua TLS, RS tự xác thực
    AS-->>RS: active, aud, scope, sub, exp...
    RS->>RS: Kiểm tra audience/scope/quyền trên order
    RS-->>C: Trả dữ liệu hoặc từ chối
```

**Consent** là một quyết định ủy quyền trong những luồng phù hợp, không phải điều kiện bắt buộc ở mọi grant. Phần xin resource không cho phép client hoặc người dùng mở rộng quyền vượt chính sách AS.

### 4.1. Authorization request ví dụ

```http
GET /authorize?response_type=code&client_id=expense-reporter&redirect_uri=https%3A%2F%2Fexpense.example.test%2Fcallback&scope=orders%3Aread&resource=https%3A%2F%2Forders.example.test%2F&state=opaque-csrf-state&code_challenge=pkce-challenge-value&code_challenge_method=S256 HTTP/1.1
Host: auth.example.test
```

Đây là ví dụ cú pháp; `state` và `code_challenge` phải được client tạo hợp lệ, có entropy/chức năng tương ứng. AS còn phải kiểm tra `redirect_uri` theo bản đăng ký client, scope và resource theo chính sách. `resource` trong URL cần được **URL-encode đúng một lần**.

### 4.2. Đổi authorization code thành token

Theo RFC 8707, trong Authorization Code Flow, nếu client đưa `resource` ở token request thì những resource được chỉ định phải là **cùng tập hoặc tập con của các resource đã có trong authorization request** theo đặc tả. Không thể dùng authorization code xin quyền Orders để tự đổi sang token dành cho Billing.

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <credential-cua-confidential-client>

grant_type=authorization_code&code=<authorization-code>&redirect_uri=https%3A%2F%2Fexpense.example.test%2Fcallback&code_verifier=<pkce-code-verifier>&resource=https%3A%2F%2Forders.example.test%2F
```

Các dấu ngoặc nhọn là placeholder minh họa; client công khai phải áp dụng mô hình xác thực client thích hợp chứ không có mặc định client secret. Token endpoint phải kiểm tra grant, redirect URI, PKCE, resource và các quy tắc cấp token.

### 4.3. Token response

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "opaque-random-token-value",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "orders:read"
}
```

Theo RFC 6749, `token_type` là thông tin bắt buộc trong token response thành công. **`resource` và `aud` không nhất thiết được trả trong token response chuẩn**; AS có thể lưu audience trong metadata được dùng lúc introspection.

Client không thể biết rằng token có thể dùng ở Billing API chỉ vì response không ghi audience. Nó phải tôn trọng **resource đã yêu cầu và được cấp theo hợp đồng**.

## 5. Resource identifier trong Client Credentials Flow

Machine-to-machine là ví dụ đơn giản để thấy tính độc lập giữa `scope` và `resource`.

**Inventory Worker** cần đọc Reports API, nên xin token:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <credential-rieng-cua-worker>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=client_credentials&scope=reports%3Aread&resource=https%3A%2F%2Freports.example.test%2F
```

AS có thể:

1. Xác thực Inventory Worker.
2. Kiểm tra worker có quyền dùng `client_credentials` và truy cập Reports resource hay không.
3. Kiểm tra scope `reports:read` được phép cho client **trong resource đó**.
4. Cấp opaque token ràng buộc audience Reports API và TTL theo policy.

Lúc gọi `GET /v1/reports/inventory`, Reports API introspect token và kiểm tra audience. Với Client Credentials, thường **không có người dùng cuối đang bấm consent**; token đại diện quyền của client/workload theo hợp đồng.

Nếu worker cần gọi cả Orders API, nó nên xin **token riêng cho Orders resource** với quyền tương ứng, trừ khi có lý do và chính sách rõ ràng để dùng token đa audience.

## 6. Một hoặc nhiều resource: đánh đổi bảo mật

RFC 8707 cho phép client chỉ định `resource` nhiều lần khi AS hỗ trợ:

```text
resource=https://orders.example.test/
resource=https://reports.example.test/
```

Trong một HTTP form request, điều đó được biểu diễn thành **hai tham số cùng tên**, không phải chuỗi CSV hay JSON array tự tạo:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <credential-cua-client>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=orders%3Aread%20reports%3Aread&resource=https%3A%2F%2Forders.example.test%2F&resource=https%3A%2F%2Freports.example.test%2F
```

**AS không bắt buộc phải chấp nhận mọi tập resource hoặc phát một token có nhiều audience.** AS có thể từ chối yêu cầu, giới hạn resource theo chính sách hoặc áp dụng profile cấp token mà hai bên đã thỏa thuận.

### 6.1. Vì sao token đa audience có thể rủi ro?

Giả sử một token có:

```json
{
  "active": true,
  "scope": "orders:read reports:read",
  "aud": [
    "orders-api",
    "reports-api"
  ]
}
```

Token đó có thể được sử dụng ở cả hai API nếu các điều kiện khác đều thỏa. Nếu bị lộ ở một điểm xử lý, **phạm vi bị tác động có thể rộng hơn** một token chỉ dành riêng Orders API.

Nguyên tắc ưu tiên là **audience tối thiểu**: chỉ cấp token cho API thực sự cần tại thời điểm đó, giới hạn scope/TTL theo mức rủi ro.

### 6.2. Khi nào nên dùng token riêng?

Thường phù hợp khi:

- Hai API do hai nhóm quản trị khác nhau quản lý.
- Dữ liệu hoặc mức nhạy cảm giữa Orders và Billing khác nhau.
- Một service cần rotate/revoke độc lập.
- Muốn đo và giới hạn việc lộ credential theo từng API.
- Token của worker chạy trên môi trường hoặc trust boundary khác.

Dùng token riêng không tự loại bỏ các vấn đề cấp quyền khác; nó giúp giảm **phạm vi sử dụng sai khi credential bị lộ**.

## 7. Resource identifier được ánh xạ thành `aud` như thế nào?

Đây là một điểm dễ sai trong tích hợp AS–RS: **resource URI trong request và audience trong token có thể có biểu diễn khác nhau**.

Ví dụ registry do AS quản lý:

| Resource client yêu cầu | Audience AS cấp | RS chấp nhận |
| --- | --- | --- |
| `https://orders.example.test/` | `orders-api` | Orders API |
| `https://billing.example.test/` | `billing-api` | Billing API |
| `https://reports.example.test/` | `reports-api` | Reports API |

Một AS khác có thể dùng **chính URI resource làm audience**:

```json
{
  "aud": ["https://orders.example.test/"]
}
```

Cả hai cách đều có thể được dùng trong một kiến trúc nếu **định danh audience và chính sách xác minh được ghi rõ**. RFC 8707 cung cấp tín hiệu resource khi cấp quyền; không yêu cầu mọi AS dùng một tên nội bộ cụ thể như `orders-api`.

### 7.1. Hợp đồng mapping phải chính xác

Một hợp đồng nên xác định:

- Giá trị resource identifier chính thức.
- Audience được lưu và trả trong introspection.
- RS nào được phép chấp nhận audience đó.
- Client nào được phép xin quyền cho resource.
- Scope nào hợp lệ với resource.
- Cách xử lý thêm resource/alias/phiên bản mới.
- Chính sách với resource không xác định và với nhiều resource.

**Không để Resource Server tự đoán audience bằng cách lấy hostname từ request HTTP.** Host header có thể đi qua reverse proxy, CDN, gateway và được client tác động nếu hạ tầng không kiểm soát.

### 7.2. So khớp chính xác, không tự chuẩn hóa tràn lan

Ví dụ:

```text
https://orders.example.test/
https://orders.example.test
https://orders.example.test/v1
http://orders.example.test/
https://orders.example.test.evil.example/
```

Các giá trị nhìn gần nhau nhưng không nên tự xem là một audience nếu hợp đồng chưa quy định alias hoặc normalization. Trong nhiều tiêu chuẩn, danh tính URI được so khớp theo quy tắc cụ thể; ở biên token validation, **nên ưu tiên so khớp audience chính xác với tập giá trị đã cấu hình**.

Không chấp nhận audience chỉ bằng `startsWith("https://orders.example.test")`: giá trị `https://orders.example.test.evil.example/` có thể lọt qua phép kiểm tra prefix cẩu thả.

Nếu sản phẩm đổi domain hoặc gắn alias, hãy cập nhật registry và rollout có kiểm soát thay vì thêm một quy tắc wildcard toàn mạng.

## 8. Resource Server xác minh audience bằng introspection

Với opaque access token, RS không cần và không nên tự giải mã token để tìm `aud`. Nó gọi **token introspection** theo **RFC 7662**.

### 8.1. Request introspection

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <credential-rieng-cua-resource-server>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opaque-random-token-value&token_type_hint=access_token
```

RS phải:

- Gọi endpoint AS **được cấu hình tin cậy** qua TLS.
- Xác thực với AS bằng credential của RS; credential này khác token client gửi tới API.
- Không lấy một URL introspection từ token opaque, header hoặc query do client tự cung cấp.
- Không ghi token gốc vào log/traces/metric.
- Phân biệt kết quả xác minh token với lỗi kết nối/protocol.

### 8.2. Phản hồi có audience

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": true,
  "iss": "https://auth.example.test",
  "client_id": "expense-reporter",
  "sub": "user-123",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1893456900
}
```

Theo RFC 7662, `active` là trường bắt buộc; **`aud` là trường tùy chọn** trong introspection response. Nhưng nếu hợp đồng bảo mật yêu cầu RS kiểm tra audience, thì RS **cần đủ bằng chứng** từ metadata hoặc từ bảo đảm tương đương của AS. Không được suy `aud=orders-api` chỉ vì `active=true`.

### 8.3. Phản hồi không hoạt động

```json
{"active": false}
```

HTTP 200 của introspection có thể kèm `active:false`. Khi đó AS đã xử lý yêu cầu thành công nhưng token không hoạt động; RS từ chối API request.

Nếu AS timeout hoặc trả HTTP 5xx, RS **không biết trạng thái mới**. Chỉ dùng kết quả cache còn hợp lệ theo policy; nếu không có, **fail closed**, thường trả lỗi tạm thời.

### 8.4. Khi RS có audience được ánh xạ

RS nên nhận audience từ hợp đồng đã cấu hình:

```yaml
# Cấu hình ứng dụng minh họa, không phải schema OAuth chuẩn.
resource_server:
  id: orders-api
  accepted_audiences:
    - orders-api
  trusted_introspection:
    issuer: https://auth.example.test
    endpoint: https://auth.example.test/oauth2/introspect
  route_policy:
    GET /v1/orders/{id}:
      required_scope: orders:read
```

Nếu metadata trả `aud=["billing-api"]`, Orders API phải từ chối ngay cả khi scope giống nhau hoặc `active=true`.

## 9. Pseudocode kiểm tra Resource Server đúng lớp

Một mô hình xử lý:

```mermaid
flowchart TD
    A["Client gửi Bearer opaque token"] --> B["RS nhận và parse token"]
    B --> C{"Có cache introspection còn hợp lệ?"}
    C -->|Không| D["Gọi AS introspection đã cấu hình"]
    C -->|Có| E["Metadata đã xác minh"]
    D --> F{"Introspection trả kết quả hợp lệ?"}
    F -->|Không| X["Không cấp quyền; lỗi tạm thời"]
    F -->|Có| E
    E --> G{"active=true?"}
    G -->|Không| U["401 Unauthorized"]
    G -->|Có| H{"Audience thuộc tập API chấp nhận?"}
    H -->|Không| U
    H -->|Có| I{"Scope đủ cho route?"}
    I -->|Không| V["403 Forbidden"]
    I -->|Có| J{"Principal có quyền trên object/tenant?"}
    J -->|Không| V
    J -->|Có| K["Business handler trả dữ liệu được phép"]
```

### Pseudocode

```text
function readOrder(request):
    rawToken = parseOneBearerToken(request)
    if rawToken absent or malformed:
        return 401

    evidence = introspectOrFreshCache(rawToken, trustedAS, currentRS)
    if evidence unavailable_or_invalid_protocol:
        return 503

    if evidence.active is not true:
        return 401

    if not audienceMatches(evidence.aud, "orders-api"):
        return 401

    if not scopeSet(evidence.scope).contains("orders:read"):
        return 403

    principal = trustedSubjectOrServicePrincipal(evidence)
    order = database.loadOrderWithinAuthorizedTenant(request.orderId, principal)

    if order not found_or_not_authorized:
        return 403_or_404_according_to_policy

    return 200 with permitted order fields
```

**Pseudocode chỉ mô tả thiết kế.** Trong thực tế cần kiểm tra issuer, expiry, loại token, sender constraint nếu có, bảo vệ request headers và mọi quy tắc endpoint. `403_or_404_according_to_policy` nhấn mạnh việc có thể che sự tồn tại của object nhạy cảm.

### Ví dụ TypeScript: hàm so khớp audience có kiểm tra kiểu dữ liệu

```typescript
type IntrospectionEvidence = {
  active: unknown;
  aud?: unknown;
  scope?: unknown;
  exp?: unknown;
};

type AuthorizationResult =
  | { allowed: true }
  | {
      allowed: false;
      reason: "inactive" | "wrong_audience" |
              "missing_scope" | "expired";
    };

function checkOrdersToken(
  response: IntrospectionEvidence,
  nowSeconds: number
): AuthorizationResult {
  if (response.active !== true) {
    return { allowed: false, reason: "inactive" };
  }

  const audience =
    typeof response.aud === "string"
      ? [response.aud]
      : Array.isArray(response.aud) ? response.aud : [];

  if (
    !audience.every((entry): entry is string => typeof entry === "string") ||
    !audience.includes("orders-api")
  ) {
    return { allowed: false, reason: "wrong_audience" };
  }

  if (typeof response.scope !== "string") {
    return { allowed: false, reason: "missing_scope" };
  }

  const grantedScopes = new Set(
    response.scope.trim().split(/\s+/).filter(Boolean)
  );

  if (!grantedScopes.has("orders:read")) {
    return { allowed: false, reason: "missing_scope" };
  }

  // Ví dụ này dùng hợp đồng AS-API bắt buộc trả exp.
  if (
    typeof response.exp !== "number" ||
    !Number.isFinite(response.exp) ||
    nowSeconds >= response.exp
  ) {
    return { allowed: false, reason: "expired" };
  }

  return { allowed: true };
}
```

Hàm chỉ đánh giá **một phần metadata đã được lấy an toàn qua introspection**. Nó **không tự thực hiện TLS, xác thực AS, issuer validation, token parsing hay quyền trên đối tượng dữ liệu**. Kết quả `allowed:true` ở đây không đủ để cho phép business handler chạy nếu các lớp bảo vệ còn lại chưa được kiểm tra.

Trong ví dụ `exp` bắt buộc theo hợp đồng ứng dụng; **RFC 7662 không yêu cầu mọi introspection response có `exp`**. Nếu AS không trả `aud`, RS phải có bằng chứng tương đương theo hợp đồng hoặc từ chối theo chính sách audience nghiêm ngặt.

## 10. Scope không thay thế resource và audience

Giả sử Client có:

```text
Token T1:
  active = true
  aud    = [orders-api]
  scope  = orders:read

Token T2:
  active = true
  aud    = [billing-api]
  scope  = orders:read
```

Tại Orders API, **chỉ T1** vượt qua lớp kiểm tra audience. Scope `orders:read` của T2 không làm token dành cho Billing API thành token Orders.

Điều này giúp chống **token substitution**: dùng một credential hợp lệ nhưng cho **mục đích khác** tại API không được phép.

Một số hệ thống thiết kế scope gắn với từng resource, ví dụ `orders:read` và `billing:read`. Dù cách đặt tên dễ phân biệt, RS vẫn nên thực thi audience validation theo hợp đồng thay vì suy rằng mọi token có chữ `orders` là dành cho Orders.

### Không nhầm resource identifier với record ID

Resource indicator `https://orders.example.test/` thường đại diện **Orders API**, không phải đơn hàng cụ thể `123`. Dù token dành cho Orders API và có `orders:read`, RS vẫn phải kiểm tra user/client có quyền đọc order 123.

```text
token.aud    = [orders-api]
token.scope  = orders:read
token.sub    = user-123

request      = GET /v1/orders/456
order#456    = owner=user-456

result       = DENY
```

Đó là vấn đề **object-level authorization**. Việc RS kiểm tra đúng audience giúp token không vượt biên giữa API; kiểm tra object/tenant giúp quyền không vượt biên giữa dữ liệu.

## 11. Resource identifier không phải issuer, redirect URI hay endpoint introspection

Một số URI trông gần giống nhau nhưng có ý nghĩa khác:

| Giá trị | Ví dụ | Vai trò |
| --- | --- | --- |
| **Issuer identifier** | `https://auth.example.test` | Miền phát hành token |
| **Resource identifier** | `https://orders.example.test/` | API đích client muốn truy cập |
| **Audience** | `orders-api` | API đích được AS xác nhận trong metadata |
| **Authorization endpoint** | `https://auth.example.test/authorize` | Nơi client khởi tạo authorization flow |
| **Token endpoint** | `https://auth.example.test/oauth2/token` | Nơi client đổi grant lấy token |
| **Introspection endpoint** | `https://auth.example.test/oauth2/introspect` | Nơi RS hỏi về token |
| **Redirect URI** | `https://expense.example.test/callback` | Nơi AS trả authorization response cho client |
| **API endpoint URL** | `https://orders.example.test/v1/orders/123` | Một thao tác cụ thể trên resource |

**Không gửi opaque token tới URL resource như một introspection endpoint.** RS phải gọi endpoint introspection của AS được cấu hình riêng. Tương tự, AS không nên coi resource URI là redirect URI để trả authorization code.

Issuer là người phát hành token; resource identifier là nơi token dự kiến được dùng. Một AS có thể cấp token cho nhiều resource, và một RS có thể được phép chấp nhận nhiều issuer theo chính sách định danh được quản trị.

## 12. Nhiều Resource Server và vấn đề confused deputy

Giả sử Orders API cần gọi Billing API để kiểm tra trạng thái thanh toán. Client gửi token **dành cho Orders API** đến Orders:

```text
client --> Orders API: token aud=orders-api
Orders API --> Billing API: chuyển nguyên token đó  (sai nếu Billing không phải audience)
```

Nếu Billing API bỏ qua audience, token Orders có thể bị chấp nhận tại Billing và tạo ra truy cập mà client không được cấp. Đây là một dạng **cross-resource replay** và có thể góp phần tạo lỗi **confused deputy**.

### Cách tiếp cận an toàn hơn

- Orders API xin **access token riêng dành cho Billing API** bằng danh tính workload được cấp phép.
- Khi thực sự cần ủy quyền thay mặt người dùng, dùng một cơ chế **token exchange/delegation** được AS và RS hỗ trợ với ràng buộc subject, actor, audience và scope phù hợp.
- Không mặc định chuyển token đầu vào qua mọi downstream API.
- Billing API luôn kiểm tra **audience Billing**, issuer, scope và quyền dữ liệu riêng của nó.

Một API Gateway có thể introspect thay các service, nhưng mỗi service vẫn phải bảo đảm ngữ cảnh xác minh được chuyển tiếp qua **trust boundary an toàn**, ngăn client tự khai `X-Audience` hay `X-User-ID` để vượt qua kiểm tra.

## 13. Resource identifier trong kiến trúc multi-tenant

Một hệ thống nhiều tenant có thể dùng chung Resource Server:

```text
https://orders.example.test/tenant-a/orders
https://orders.example.test/tenant-b/orders
```

Nếu cả hai tenant được phục vụ bởi **cùng Orders API**, hệ thống có thể dùng chung resource identifier `https://orders.example.test/` và audience `orders-api`, rồi áp dụng **tenant authorization** riêng.

Một thiết kế khác có thể tạo resource identifier riêng cho từng tenant nếu đó là ranh giới bảo mật được AS/RS định nghĩa. Điều này cần registry, policy và cache được xây dựng nhất quán.

**Không suy “token có aud=orders-api ⇒ được đọc mọi tenant của Orders API”.** Audience là ranh giới tài nguyên/API; tenant là một ranh giới phân quyền khác.

### Khi tenant nằm trong resource URI

Ví dụ resource identifier riêng theo tenant:

```text
https://orders.example.test/tenants/tenant-a
https://orders.example.test/tenants/tenant-b
```

AS phải kiểm tra client được xin resource tenant nào. RS phải kiểm tra metadata được cấp có khớp policy đang bảo vệ tenant đích và tiếp tục kiểm tra owner/role.

Không dựng resource identifier dựa trên một tenant string chưa xác minh mà bỏ qua registry/allowlist, vì có thể dẫn đến **token cho tenant khác** hoặc **confused deputy**.

## 14. Xử lý lỗi resource và audience

### 14.1. AS từ chối resource không hợp lệ

RFC 8707 định nghĩa lỗi OAuth `invalid_target` khi resource đích không hợp lệ, không xác định hoặc không được chấp nhận theo chính sách.

Ví dụ **token endpoint error**:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store

{
  "error": "invalid_target",
  "error_description": "Requested resource is not allowed"
}
```

Đây là ví dụ minh họa lỗi trong token request; cách AS phản hồi ở authorization endpoint phải tuân theo cơ chế authorization error của OAuth, và **không redirect tới URI không được xác minh**. Không dùng `invalid_target` để thay thế mọi lỗi khác như `invalid_scope` hoặc `invalid_client`.

### 14.2. RS từ chối token sai audience

Nếu introspection trả:

```json
{
  "active": true,
  "scope": "orders:read",
  "aud": ["billing-api"]
}
```

Orders API phải từ chối. Một phản hồi API thông dụng theo RFC 6750:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
```

Nếu token dành cho Orders API nhưng **thiếu scope** mà endpoint yêu cầu, RS thường trả `403 Forbidden` với `insufficient_scope`:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders:write"
Cache-Control: no-store
```

### 14.3. Thiếu audience trong introspection

RFC 7662 quy định `aud` là trường tùy chọn. Tuy nhiên, nếu policy của RS yêu cầu audience:

- Nếu hợp đồng AS–RS **bắt buộc trả `aud`**, thiếu trường là lỗi xác minh và không được cho phép.
- Nếu AS giới hạn introspection theo caller/resource và có một bảo đảm khác đủ mạnh về audience, có thể dựa vào bảo đảm đó **theo hợp đồng đã được kiểm chứng**.
- Nếu không có bằng chứng nào xác nhận token dành cho RS hiện tại, phải từ chối.

**Không dùng “RFC 7662 cho phép thiếu `aud`” để suy rằng RS phải chấp nhận token thiếu audience.** Đó là sự khác biệt giữa **cú pháp response đúng chuẩn** và **bằng chứng đủ cho chính sách bảo mật**.

## 15. Caching introspection phải ràng buộc resource

Để giảm số lần gọi AS, RS có thể cache metadata introspection. Nhưng cache không được biến một xác minh cho Orders API thành bằng chứng phù hợp cho Billing API.

### Khóa cache theo ngữ cảnh

Một mô hình minh họa:

```text
cache_key =
  trusted_issuer_id + ":" +
  resource_server_id + ":" +
  audience_policy_version + ":" +
  hex(HMAC_SHA256(cache_secret, raw_access_token))
```

Ở đây:

- `trusted_issuer_id` đến từ **cấu hình tin cậy**, không lấy từ client.
- `resource_server_id` ràng buộc metadata với RS đang xác minh.
- `audience_policy_version` giúp invalidate khi quy tắc chấp nhận audience thay đổi.
- `HMAC` giúp tránh đưa raw bearer token vào cache key dễ bị log/giám sát đọc được.

Đây là lựa chọn triển khai, không phải công thức bắt buộc của OAuth.

### TTL, thời hạn và thu hồi

Giả sử AS trả `exp`:

```text
remaining = exp - trusted_now - clock_safety_margin
cache_ttl = max(0, min(configured_ttl, remaining))
```

Nếu token chỉ còn 6 giây, RS không nên giữ `active=true` trong 30 giây chỉ vì cache TTL mặc định là 30. Nếu `exp` thiếu, RS cần TTL giới hạn theo hợp đồng AS.

Khi AS thu hồi token, RS đang cache `active=true` **có thể còn chấp nhận** token trong cửa sổ TTL chưa hết, trừ khi đã invalidate. Việc token có audience hẹp giảm tác động lộ token, nhưng không làm **thu hồi tức thời**.

**Không cache lỗi introspection timeout/HTTP 5xx như `active=true`.** Nếu không có bằng chứng còn hợp lệ, RS phải fail closed.

### Negative caching và thay đổi resource policy

Có thể cache ngắn `active=false` nhằm giảm tải tấn công bằng token rác, nhưng cần cân nhắc token mới cấp chưa kịp đồng bộ tới introspection replica. Khi registry resource hoặc audience policy thay đổi, cache cần được invalidated hoặc đổi policy version để không tái sử dụng quyết định cũ sai phạm vi.

## 16. So sánh opaque token với JWT khi kiểm tra resource identifier

| Khía cạnh | Opaque access token | JWT access token |
| --- | --- | --- |
| Client chỉ định resource | Tham số `resource` nếu AS hỗ trợ RFC 8707 | Cũng có thể dùng `resource`; độc lập format |
| RS xác minh audience | Qua introspection/metadata tin cậy của AS | Qua `aud` trong JWT sau khi kiểm chứng chữ ký và claims |
| Nơi cấp audience | Chính sách AS khi phát hành token | Cũng là AS; metadata có thể được đóng vào JWT |
| Thu hồi trước hạn | AS thay đổi trạng thái; RS thấy khi introspect lại, trừ cache | Claims JWT không tự đổi; cần TTL ngắn, denylist hoặc tra cứu thêm |
| Nguy cơ sai cấu hình | RS bỏ qua `aud` trả qua introspection, cache lẫn RS | RS bỏ qua `aud` hoặc tin JWT chưa xác minh |
| Quyền trên đơn hàng/tenant | Vẫn do RS đánh giá | Vẫn do RS đánh giá |

**Resource identifier không phải tính năng chỉ dành cho opaque token.** RFC 8707 dùng để AS biết resource đích, còn việc RS xác minh audience thực tế phụ thuộc cách AS đóng gói hoặc cung cấp metadata token.

### JWT có `aud` cũng không được tin ngay

Nếu client đưa một JWT tự viết có `aud=["orders-api"]`, RS không thể tin claim đó trước khi kiểm chứng chữ ký, thuật toán, issuer, expiry và token profile.

Tương tự, một opaque token có prefix `orders_` không chứng minh nó dành cho Orders API. Audience phải đến từ **bằng chứng AS có thẩm quyền** hoặc cơ chế xác minh đã được thỏa thuận.

## 17. Tình huống xuyên suốt: một client gọi ba API

**Bối cảnh:** Service **Commerce Aggregator** gọi Orders, Billing và Reports API, tất cả dùng cùng Authorization Server.

**Chính sách minh họa:**

| Client request | Resource identifier | Audience cấp | Scope |
| --- | --- | --- | --- |
| Đọc đơn hàng | `https://orders.example.test/` | `orders-api` | `orders:read` |
| Đọc hóa đơn | `https://billing.example.test/` | `billing-api` | `invoices:read` |
| Đọc báo cáo | `https://reports.example.test/` | `reports-api` | `reports:read` |

### Luồng đúng

1. Commerce Aggregator xin token `T_orders` dành cho resource Orders, scope `orders:read`.
2. AS kiểm tra client và resource registry, cấp opaque token có audience `orders-api`.
3. Aggregator gọi Orders API; RS introspect `T_orders`, kiểm tra active/audience/scope và quyền tenant.
4. Khi cần Billing, Aggregator xin **token `T_billing` riêng** dành cho Billing resource.
5. Billing API chỉ chấp nhận `aud=billing-api` và scope phù hợp.
6. Khi cần Reports, Aggregator dùng token riêng có `aud=reports-api`.

### Tình huống lỗi

Aggregator vô tình dùng `T_orders` cho Billing API:

```http
GET /v1/invoices/456 HTTP/1.1
Host: billing.example.test
Authorization: Bearer <T_orders>
```

Introspection có thể trả:

```json
{
  "active": true,
  "client_id": "commerce-aggregator",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1893456900
}
```

Billing API phải từ chối **dù `active=true`**, vì token không dành cho `billing-api`.

**Điểm cần nhớ:** một token không được tự mang sang API khác chỉ vì hai API do cùng tổ chức vận hành hoặc dùng chung AS. Resource indicator và audience được tạo ra để làm ranh giới này rõ ràng.

## 18. Kiểm thử resource identifier và audience

### Ma trận kiểm thử

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Client gửi resource Orders URI hợp lệ và được phép | AS có thể cấp token ràng buộc audience Orders |
| Resource là `/orders` tương đối | AS từ chối vì không phải absolute URI |
| Resource có fragment `#x` | AS từ chối |
| Resource không nằm trong registry/không được client phép dùng | AS từ chối, có thể `invalid_target` |
| Client gửi resource URL thuộc domain attacker | Không tự động cấp token/gọi network tới domain đó |
| Client gửi hai tham số `resource` được phép | AS xử lý theo chính sách multi-resource |
| Client xin token resource Billing bằng code vốn chỉ được cấp cho Orders | AS từ chối mở rộng resource |
| Token `active=true`, `aud=["orders-api"]` tới Orders API | Qua lớp audience, tiếp tục kiểm tra scope/object |
| Token `active=true`, `aud=["billing-api"]` tới Orders API | RS từ chối |
| Token `active=true`, không có `aud` nhưng hợp đồng bắt buộc | RS từ chối |
| Token `aud` là number/object không đúng contract | RS từ chối metadata sai kiểu |
| Token có audience đúng nhưng scope thiếu | RS từ chối, thường 403 |
| Token đúng audience và scope, nhưng user thuộc tenant khác | RS từ chối |
| RS so audience bằng prefix hostname | Test phát hiện rủi ro lookalike-domain |
| Gateway chuyển `X-Audience` do client tự khai | Service không tin header không được bảo vệ |
| Token bị thu hồi sau khi cache active | Hành vi trong TTL/invalidation đã thiết kế |
| AS timeout, RS không có cache còn hạn | RS không cấp quyền |
| Cache kết quả Orders được dùng tại Billing | Phải bị ngăn bằng audience/policy context |
| Resource mapping thay đổi nhưng cache chưa invalidate | Cache phải hết hạn hoặc policy version thay đổi |
| API đổi hostname sau proxy/gateway | RS tiếp tục kiểm tra audience logic đã cấu hình, không tin Host header |
| Client Credentials token không có user `sub` | RS áp dụng quyền workload, không tạo user giả |

### Kiểm thử Given–When–Then

```gherkin
Feature: Giới hạn opaque access token theo Resource Server

  Scenario: Token dành cho Orders API
    Given Authorization Server cấp token với aud=orders-api
    And introspection trả active=true và scope=orders:read
    When client gửi token đến Orders API
    Then Orders API có thể tiếp tục kiểm tra quyền trên đơn hàng
    And token không tự cho phép đọc mọi tenant

  Scenario: Token Orders bị dùng ở Billing API
    Given AS trả active=true với aud=orders-api
    When client gửi token đến Billing API
    Then Billing API từ chối vì audience không khớp
    And Billing API không thực hiện tác vụ được bảo vệ

  Scenario: Introspection không có bằng chứng audience cần thiết
    Given RS yêu cầu kiểm tra audience theo hợp đồng
    And introspection trả active=true nhưng thiếu aud
    And không có cơ chế tương đương được tin cậy
    When client yêu cầu API
    Then RS từ chối thay vì tự suy audience hợp lệ
```

`gherkin` chỉ mô tả ý tưởng kiểm thử, không phải mã test chạy trực tiếp trong bài.

## 19. Checklist thiết kế cho AS–Client–RS

- [ ] Resource identifier chuẩn của mỗi API được quản lý trong registry.
- [ ] Mỗi resource là absolute URI, không có fragment theo RFC 8707.
- [ ] Client chỉ được yêu cầu resource phù hợp đăng ký/quyền của mình.
- [ ] AS không gọi URL resource tùy ý theo input client và không tạo đường SSRF.
- [ ] Resource request và ánh xạ audience được mô tả trong hợp đồng.
- [ ] Khi dùng Authorization Code, token request không mở rộng resource vượt grant đã được ủy quyền.
- [ ] Khi dùng Client Credentials, AS kiểm tra quyền của workload trên resource.
- [ ] Với nhiều resource, chính sách cấp token đa audience hoặc token riêng phải rõ.
- [ ] Audience của token được AS lưu/trả cho RS bằng phương thức xác minh tin cậy.
- [ ] RS so khớp audience chính xác với allowlist của API.
- [ ] RS không suy audience từ scope, HTTP Host, prefix token hoặc header client tự đặt.
- [ ] RS kiểm tra issuer, active, expiry, scope và object/tenant policy cùng với audience.
- [ ] Cache introspection được namespace theo issuer, resource server và policy.
- [ ] TTL cache không vượt thời hạn token khi biết `exp`; có giới hạn trễ thu hồi.
- [ ] AS outage hoặc response không hợp lệ không biến thành quyền truy cập.
- [ ] Token của API A không được chuyển tiếp tùy tiện sang API B.
- [ ] Có test mismatch, missing audience, multi-resource, replay chéo API và proxy/gateway.

## 20. Câu hỏi tự kiểm tra

1. `resource` trong authorization request là yêu cầu của client hay bằng chứng đã được AS cấp quyền?
2. Resource identifier khác với `aud` được AS trả qua introspection như thế nào?
3. Theo RFC 8707, URI resource có được chứa fragment không? Có được dùng relative URI không?
4. AS có bắt buộc phải cho phép mọi resource URI đúng cú pháp không?
5. Vì sao không thể suy audience của token chỉ từ scope `orders:read`?
6. Điều gì sai khi client dùng authorization code đã được cấp cho Orders để xin token Billing?
7. Khi RS nhận `active:true` nhưng `aud=billing-api` trong Orders API, quyết định đúng là gì?
8. Vì sao một token đa audience có thể tăng tác động khi token bị lộ?
9. Vì sao audience đúng không cho phép user A đọc đơn hàng thuộc user B?
10. Khi có cache introspection, thao tác thu hồi token có thể bị trễ bởi những yếu tố nào?
11. Vì sao một Resource Server không nên lấy Host header làm định danh audience mặc định?
12. Một service muốn gọi API downstream khác nên xử lý token đầu vào như thế nào?

## 21. Ghi nhớ

**Resource identifier** giúp OAuth client nói rõ với Authorization Server rằng access token được xin để dùng ở **protected resource nào**. Theo **RFC 8707**, tham số `resource` dùng **absolute URI không có fragment** và phải được AS đánh giá theo chính sách; nó không tự cấp quyền. AS có thể dùng thông tin này để cấp token **giới hạn audience**, giảm rủi ro token bị dùng nhầm ở API khác.

Trong kiến trúc **opaque access token**, Resource Server thường dùng **RFC 7662 introspection** để nhận trạng thái và metadata token. RS cần xác minh audience được AS khẳng định, không chỉ `active:true`. Audience kiểm soát **API nào được nhận token**, scope kiểm soát **hành động nào được cấp**, còn chính sách dữ liệu kiểm soát **chủ thể có được truy cập bản ghi/tenant cụ thể không**.

Cache, thời hạn, thu hồi và xử lý sự cố AS vẫn là phần của bảo mật token: **một token dành đúng resource nhưng đã thu hồi, hết hạn hoặc thiếu quyền vẫn phải bị từ chối**.

### Tài liệu chuẩn tham khảo

- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): định nghĩa tham số `resource`, resource URI, multiple resources và lỗi `invalid_target`.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): authorization, token endpoint, scopes, grants và quyền sử dụng access token.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active` và `aud` trong introspection response.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): cách truyền token và phản hồi `invalid_token` / `insufficient_scope`.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): thu hồi access/refresh token.
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414): thông tin và endpoint của AS được cấu hình tin cậy.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): kiểm tra `aud` và issuer trong JWT access token.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): giới hạn token và các khuyến nghị bảo mật OAuth hiện đại.
