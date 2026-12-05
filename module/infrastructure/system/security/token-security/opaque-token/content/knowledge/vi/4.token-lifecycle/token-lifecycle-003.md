# Sử dụng opaque access token trong OAuth 2.0

> **Chương:** Vòng đời token  
> **Bài học:** Sử dụng token  
> **Mục tiêu:** Hiểu cách client sử dụng access token để gọi API, cách Resource Server xác thực một opaque token, và cách xử lý an toàn khi token hết hạn, bị thu hồi hoặc hệ thống introspection gặp sự cố.

## 1. “Sử dụng token” nằm ở đâu trong vòng đời OAuth 2.0?

Sau khi Authorization Server (AS) cấp access token, client dùng token để yêu cầu truy cập một tài nguyên tại Resource Server (RS). Ở giai đoạn này, điều quan trọng nhất không phải client nhận được token như thế nào, mà là **mỗi request sử dụng token có được xác thực và phân quyền chính xác hay không**.

Vòng đời có thể hình dung như sau:

```mermaid
flowchart LR
    A[Client nhận access token] --> B[Client lưu giữ an toàn]
    B --> C[Client gửi token đến API]
    C --> D[RS kiểm tra hiệu lực và quyền]
    D -->|Được phép| E[RS xử lý request]
    D -->|Không được phép| F[RS từ chối request]
    E --> G{Còn cần gọi API?}
    G -->|Có, token còn hợp lệ| C
    G -->|Hết hạn hoặc bị thu hồi| H[Cấp token mới nếu được phép]
    H --> B
```

Ba chủ thể cần phân biệt:

| Chủ thể | Trách nhiệm khi token được sử dụng |
| --- | --- |
| **Client** | Giữ bí mật token, gửi token qua kênh an toàn đến đúng API, phản ứng đúng khi nhận lỗi xác thực. |
| **Authorization Server** | Quản lý hiệu lực token, thời hạn, grant, trạng thái thu hồi và cung cấp introspection cho các RS được phép. |
| **Resource Server** | Kiểm tra token, xác nhận đúng audience/scope, xác minh quyền trên tài nguyên cụ thể, xử lý hoặc từ chối request. |

Trong một hệ thống sử dụng **opaque access token**, giá trị token thường chỉ là chuỗi bí mật không tự mô tả quyền, ví dụ `Xw9kL...8Qa`. Resource Server không thể suy ra người dùng, scope hay expiry bằng cách đọc chuỗi này. Nó cần thông tin từ một nguồn đáng tin cậy, điển hình là **OAuth 2.0 Token Introspection** theo [RFC 7662](https://www.rfc-editor.org/rfc/rfc7662.html).

Phân biệt ba loại token thường gặp:

- **Access token:** client trình cho RS để gọi API; đây là đối tượng của bài học.
- **Refresh token:** client gửi đến **token endpoint của AS** để xin access token mới khi được cấp quyền; không được gửi refresh token đến một API nghiệp vụ như `/orders`.
- **ID token (OpenID Connect):** chứa thông tin về sự kiện xác thực người dùng dành cho client; không mặc nhiên thay thế access token khi gọi OAuth Resource Server.

**Opaque** mô tả việc các bên sử dụng không nên diễn giải nội dung của access token. **Bearer** mô tả cơ chế trình token: ai sở hữu bearer token có thể thử sử dụng token đó, vì vậy nó phải được bảo vệ như một bí mật. Một opaque access token thường đồng thời là một **bearer token**, nhưng hai khái niệm thuộc những khía cạnh khác nhau.

## 2. Luồng sử dụng một opaque access token

Giả sử ứng dụng `storefront-web` đã nhận access token hợp lệ để đọc đơn hàng. API nhận token là `https://api.example.com/orders`, và AS của hệ thống là `https://auth.example.com`.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant R as Orders Resource Server
    participant A as Authorization Server
    participant S as Token state store

    Note over C: Đã có access token từ AS
    C->>R: GET /orders/123 + Authorization: Bearer <token>
    R->>A: POST /introspect (RS tự xác thực)
    A->>S: Tra cứu trạng thái access token
    S-->>A: Active, audience, scopes, expiry
    A-->>R: active=true + metadata được phép
    R->>R: Kiểm tra issuer, audience, expiry, scope
    R->>R: Kiểm tra người dùng có quyền với đơn 123
    alt Mọi điều kiện thỏa
        R-->>C: 200 OK + dữ liệu đơn hàng
    else Token không hợp lệ
        R-->>C: 401 Unauthorized
    else Thiếu quyền
        R-->>C: 403 Forbidden hoặc chính sách che giấu tài nguyên
    end
```

Điểm cần nhớ là **introspection xác minh trạng thái token; phân quyền cho thao tác cụ thể vẫn do RS quyết định**. Ví dụ `active: true` cùng scope `orders:read` chưa có nghĩa client được đọc mọi đơn hàng. RS còn phải xác nhận chủ thể có quyền xem đơn `123`.

Trong mô hình này, AS có thể thay đổi trạng thái token sau lúc cấp phát: hết hạn, bị thu hồi hoặc grant bị vô hiệu hóa theo chính sách. Lần introspection kế tiếp có thể phản ánh thay đổi đó, trừ khi dữ liệu được cache hoặc có độ trễ đồng bộ.

## 3. Client gửi access token đúng cách

### 3.1. Dùng header Authorization

Đối với HTTP bearer token, cách gửi thông dụng và được khuyến nghị là:

```http
GET /orders/123 HTTP/1.1
Host: api.example.com
Authorization: Bearer <opaque-access-token>
Accept: application/json
```

Ví dụ minh họa bằng `curl`, với `ACCESS_TOKEN` đã được đưa vào môi trường một cách an toàn:

```bash
curl --request GET "https://api.example.com/orders/123" \
  --header "Authorization: Bearer ${ACCESS_TOKEN}" \
  --header "Accept: application/json"
```

Header có dạng `Authorization: Bearer <token>`: có khoảng trắng sau từ `Bearer`, không đặt token ở phần `username`, không thêm token vào URL. Access token là một **credential**, không phải thông tin mô tả để client có thể tùy ý chỉnh sửa.

Một số cách sử dụng sai:

```http
# KHÔNG dùng: token dễ lọt vào lịch sử, log và công cụ quan sát URL
GET /orders/123?access_token=abc123 HTTP/1.1

# KHÔNG dùng: token của Orders API để gọi Payments API
GET /payments/123 HTTP/1.1
Authorization: Bearer <orders-only-access-token>
```

[RFC 6750](https://www.rfc-editor.org/rfc/rfc6750.html) có mô tả một số phương pháp gửi bearer token, bao gồm header, body biểu mẫu và query string trong những điều kiện nhất định. Trong ứng dụng mới, **ưu tiên header `Authorization`**; tránh query string vì nguy cơ lộ trong log, browser history và các thành phần trung gian. Không sử dụng nhiều phương thức truyền bearer token trong cùng request.

### 3.2. Chỉ gửi token đến đúng Resource Server

Client không nên phát tán cùng một bearer token đến mọi API. Access token có thể chỉ dành cho một audience xác định, ví dụ:

```text
audience = https://api.example.com/orders
scope    = orders:read
```

Với token này, client nên gọi Orders API cho thao tác được cấp; Payments API phải từ chối dù token vẫn đang active. Nếu một ứng dụng cần gọi nhiều API, nó có thể cần các access token có audience khác nhau hoặc một cơ chế cấp quyền được AS thiết kế và phê duyệt.

Cách biểu đạt tài nguyên mục tiêu ở bước xin token có thể sử dụng **resource indicator** theo [RFC 8707](https://www.rfc-editor.org/rfc/rfc8707.html) khi AS hỗ trợ. Tại bước sử dụng, RS bắt buộc tự kiểm rằng token được cấp cho API của mình.

### 3.3. Giữ token trong nơi lưu trữ phù hợp với loại client

| Loại client | Nguyên tắc bảo vệ |
| --- | --- |
| Backend server | Giữ token trong vùng nhớ hoặc kho bí mật được kiểm soát; chỉ dịch vụ cần gọi API mới được dùng. |
| Ứng dụng web có backend | Có thể dùng kiến trúc Backend for Frontend (BFF) để giữ access token ở backend và dùng phiên trình duyệt được bảo vệ. |
| Single-page application | Hạn chế phơi lộ token cho mã JavaScript không đáng tin; cân nhắc lưu trong bộ nhớ và thiết kế phù hợp với OAuth cho ứng dụng trình duyệt. |
| Ứng dụng mobile | Dùng cơ chế lưu bí mật do hệ điều hành cung cấp khi cần duy trì token; không hard-code token vào ứng dụng hoặc log. |

Không có một kho lưu trữ duy nhất an toàn cho mọi loại client. Ví dụ, chuyển access token sang cookie cũng đòi hỏi xử lý `Secure`, `HttpOnly`, `SameSite`, CSRF và ranh giới giữa backend với trình duyệt. Không xem việc “đặt vào cookie” tự động giải quyết mọi rủi ro.

Nếu client gặp `401 invalid_token` vì token hết hạn, nó có thể xin access token mới theo grant/refresh flow **nếu còn quyền**; không được tự kéo dài `exp`, tạo chuỗi token mới hoặc gửi refresh token đến endpoint tài nguyên.

## 4. Resource Server sử dụng introspection như thế nào?

Khi nhận opaque token, RS cần xác minh thông tin từ AS tin cậy. Với RFC 7662, RS gửi một HTTP POST đến endpoint introspection:

```http
POST /introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <credentials-cua-resource-server>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=<opaque-access-token>&token_type_hint=access_token
```

Đây là **mẫu biểu diễn quy trình**, không phải request chứa credential thật. Tên endpoint có thể khác theo AS. `token` là tham số bắt buộc; `token_type_hint` chỉ là gợi ý tùy chọn, không phải bằng chứng loại token. Một RS cần được AS **xác thực và phân quyền** để dùng introspection; tùy hệ thống có thể dùng client authentication, mTLS hoặc cơ chế bảo vệ phù hợp khác. Giao tiếp phải dùng HTTPS với kiểm tra chứng chỉ hợp lệ.

Ví dụ phản hồi token đang hoạt động:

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
  "exp": 1893495600
}
```

Các timestamp chỉ minh họa; `iat` và `exp` biểu diễn giây Unix time. `scope` là chuỗi phân cách bằng khoảng trắng. Theo RFC 7662, **chỉ `active` bắt buộc**; các trường khác là tùy chọn theo triển khai. Nếu RS yêu cầu `aud`, `iss` và `exp` để ra quyết định, cần cấu hình hợp đồng sao cho AS luôn trả các trường đó; thiếu một trường bắt buộc thì từ chối.

Ví dụ phản hồi khi token không được AS xem là hoạt động:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
```

**HTTP 200 của introspection chỉ cho biết yêu cầu tra cứu đã được xử lý**, không xác nhận token hợp lệ. AS cũng có thể trả `active: false` nếu RS không được phép biết trạng thái của token. Không suy đoán từ `active: false` rằng token chắc chắn đã hết hạn, bị thu hồi hay không tồn tại; hệ thống nên tránh tiết lộ nguyên nhân cho phía client.

### 4.1. Những điều kiện RS cần kiểm tra

RS phải kiểm tra toàn bộ những điều kiện áp dụng cho API của mình, không dừng ở `active: true`:

1. **Nguồn tin cậy:** introspection đến từ AS đã cấu hình; câu trả lời được lấy qua kênh an toàn và chính sách xác thực giữa các dịch vụ.
2. **Hiệu lực:** `active === true`; token chưa hết hạn, đã đến thời điểm sử dụng, và không vi phạm ràng buộc bắt buộc.
3. **Audience:** `aud` có chứa đúng định danh Orders API. Token dành cho API khác không được dùng tại đây.
4. **Scope:** thao tác `GET /orders/123` cần `orders:read`; `POST /orders` có thể cần `orders:write`. So sánh chính xác các chuỗi scope, không dùng so khớp tiền tố.
5. **Token type/issuer/binding:** kiểm tra các trường này nếu chính sách/hợp đồng yêu cầu; kiểm tra bằng chứng nắm giữ khóa/chứng chỉ khi dùng DPoP hoặc mTLS-bound token.
6. **Quyền nghiệp vụ:** xác minh người dùng, tenant, ownership, ACL hoặc chính sách riêng của đối tượng. Scope không thay cho các kiểm tra này.

Ví dụ token cho phép `orders:read` nhưng không có `orders:write`. Client gửi `POST /orders` thì request bị từ chối dù introspection trả `active: true`.

### 4.2. Cần phân biệt `sub` với quyền của chủ thể

Nếu AS dùng **client credentials**, một access token có thể đại diện cho ứng dụng mà không có người dùng cuối. Không mặc định luôn có `sub` của người dùng. Các API cần xây dựng chính sách dựa trên kiểu grant và thông tin principal thích hợp.

Nếu token có `sub: customer-42` nhưng đơn `123` thuộc `customer-99`, RS phải chặn truy cập. Không dùng `sub` hoặc `client_id` một cách đơn lẻ để vượt qua kiểm tra ownership.

## 5. Ví dụ phân quyền tại Orders API

Đoạn pseudocode JavaScript dưới đây thể hiện cách ra quyết định trong một endpoint đọc đơn hàng. Hàm `introspectAccessToken` và `loadOrder` được giả định đã được cài đặt ở các lớp hạ tầng. Đây là **mẫu logic minh họa**, cần tích hợp với framework, xác thực RS và chính sách nghiệp vụ thực tế.

```javascript
const EXPECTED_ISSUER = "https://auth.example.com";
const ORDERS_AUDIENCE = "https://api.example.com/orders";

async function authorizeReadOrder(accessToken, orderId) {
  if (!accessToken) {
    return { status: 401, error: "missing_access_token" };
  }

  let info;
  try {
    // POST introspection qua HTTPS, auth RS, timeout hữu hạn;
    // throw nếu timeout, HTTP lỗi hoặc phản hồi không đáng tin.
    info = await introspectAccessToken(accessToken);
  } catch {
    return { status: 503, error: "authorization_service_unavailable" };
  }

  if (info.active !== true) {
    return { status: 401, error: "invalid_token" };
  }

  const now = Math.floor(Date.now() / 1000);
  const audiences = Array.isArray(info.aud) ? info.aud : [info.aud];

  // Hợp đồng hệ thống này bắt buộc có iss, aud, exp.
  if (
    info.iss !== EXPECTED_ISSUER ||
    !audiences.includes(ORDERS_AUDIENCE) ||
    !Number.isFinite(info.exp) ||
    info.exp <= now
  ) {
    return { status: 401, error: "invalid_token" };
  }

  const scopes = new Set(
    String(info.scope ?? "").split(" ").filter(Boolean)
  );
  if (!scopes.has("orders:read")) {
    return { status: 403, error: "insufficient_scope" };
  }

  // Ứng dụng phải giải quyết quyền theo mô hình user/client/tenant.
  const order = await loadOrder(orderId);
  if (!order || order.customerId !== info.sub) {
    // 404 có thể phù hợp để không tiết lộ sự tồn tại của đơn hàng.
    return { status: 404, error: "not_found" };
  }

  return { status: 200, order };
}
```

Mã minh họa này giả định access token đã được tách an toàn khỏi header `Authorization: Bearer ...` ở lớp middleware. Triển khai thật cần xác thực định dạng header, kiểm tra bằng chứng ràng buộc khi dùng DPoP/mTLS, giới hạn kích thước token và phản hồi, và kiểm tra quyền sở hữu theo chính sách tenant. Không dựa vào ví dụ này để cài đặt nguyên vẹn một production authorization middleware.

Đặc biệt, lỗi cơ sở dữ liệu khi gọi `loadOrder` cần xử lý thành lỗi hạ tầng ở lớp gọi hàm; không được biến thành “đã được phép”. Nếu API dùng nhiều loại principal (người dùng và dịch vụ), các nhánh phân quyền phải được thiết kế tường minh thay vì so sánh `order.customerId` cho mọi trường hợp.

## 6. Hết hạn, thu hồi và sử dụng lặp lại token

Một access token có thể được trình nhiều lần trong khoảng thời gian hiệu lực. Mỗi lần RS nhận token đều phải thỏa mãn chính sách hiện tại; **không được hiểu việc một request thành công trước đó là giấy phép cho mọi request sau**.

Ví dụ minh họa:

```text
10:00:00  AS cấp opaque access token, exp=10:30
10:02:00  Client gọi Orders API -> introspection active=true
10:08:00  Client gọi lần nữa -> RS phải kiểm token/được phép dùng cache hợp lệ
10:12:00  Người dùng đăng xuất; AS thu hồi token theo chính sách
10:12:01  Client tiếp tục gọi API -> phải bị từ chối khi RS nhận trạng thái mới
10:30:00  Token hết hạn tuyệt đối -> không thể tiếp tục sử dụng
```

Các trường hợp làm token ngừng sử dụng thường gặp:

- **Hết hạn (`exp`):** sau thời điểm hết hạn, token không còn được chấp nhận. Nếu một AS cấp metadata `exp` và RS dùng cache, RS vẫn phải kiểm giờ hiện tại.
- **Thu hồi token:** AS có thể đánh dấu một token hoặc grant không còn hoạt động. Khi introspection được cập nhật, RS phải từ chối token.
- **Thay đổi quyền:** AS có thể thay đổi trạng thái hoặc metadata được trả qua introspection; RS còn cần xác minh quyền tại thời điểm truy cập trên đối tượng cụ thể.
- **Sai audience/scope:** token có thể còn active nhưng không được phép sử dụng tại endpoint hiện tại.
- **Ràng buộc không khớp:** nếu token gắn với khóa hoặc chứng chỉ của sender, RS phải từ chối khi thiếu bằng chứng sở hữu tương ứng.

### 6.1. Sử dụng lại token đến khi hết hạn có an toàn không?

Việc cùng một access token xuất hiện trong nhiều request **không nhất thiết sai**. Bearer access token thường được tái sử dụng trong cửa sổ hiệu lực. Tuy nhiên, kẻ tấn công lấy được bearer token cũng có thể phát lại nó. Vì vậy cần HTTPS, kiểm soát nơi lưu token, hạn chế scope/audience, thời gian sống phù hợp và cân nhắc **sender-constrained access token** trong hệ thống rủi ro cao.

Nếu dùng DPoP (RFC 9449) hoặc mTLS-bound token (RFC 8705), RS phải xác minh bằng chứng gắn với sender ở mỗi request theo chuẩn tương ứng. Chỉ gọi introspection rồi thấy `active: true` chưa đủ để bảo đảm token không bị sử dụng bởi người trình không hợp lệ.

### 6.2. Refresh token không được dùng để “thử gọi API”

Khi access token hết hạn, nếu client được cấp refresh token thì nó gửi refresh token đến **AS token endpoint** để xin access token mới. Refresh token phải được xử lý theo yêu cầu bảo mật riêng (bao gồm rotation hoặc sender constraint theo chính sách). Không gửi refresh token vào `Authorization: Bearer` khi gọi Orders API.

Client không nên tự động retry vô hạn mỗi khi gặp `401`. Nếu có refresh flow hợp lệ, thường chỉ nên thử làm mới có kiểm soát, rồi thực hiện lại request theo chính sách an toàn. Với lệnh thay đổi trạng thái như thanh toán, cần xét **idempotency key** hoặc kiểm tra kết quả trước khi thử lại để tránh giao dịch trùng, kể cả khi lần đầu client không nhận được response.

## 7. Cache introspection trong giai đoạn sử dụng

Gọi AS trên mọi request giúp RS quan sát trạng thái mới hơn nhưng tăng round trip và phụ thuộc vào AS. Vì vậy nhiều hệ thống cache phản hồi introspection.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant R as Resource Server
    participant X as Introspection Cache
    participant A as Authorization Server

    C->>R: Request A + opaque token
    R->>X: Tra cứu token/issuer/RS
    X-->>R: Cache miss
    R->>A: Introspect
    A-->>R: active=true, exp, scope, aud
    R->>X: Lưu tối đa TTL được phép
    R-->>C: Kết quả request A
    C->>R: Request B + cùng token
    R->>X: Tra cứu cache
    X-->>R: Cache hit còn hợp lệ
    R->>R: Kiểm lại exp, scope, audience và quyền
    R-->>C: Kết quả request B
```

**Quy tắc quan trọng:** cache **metadata token** không có nghĩa được cache luôn quyết định “người dùng được đọc đơn hàng nào”. Quyền đối tượng có thể thay đổi và cần được đánh giá riêng theo chính sách hiện hành.

Một công thức TTL minh họa khi `exp` có mặt:

```text
remaining = exp - now - safety_margin
cache_ttl = max(0, min(configured_max_ttl, remaining))
```

Tất cả thời gian dùng cùng đơn vị giây. RS không được dùng thông tin cache vượt quá thời điểm token hết hạn. Nếu AS không cung cấp `exp`, cách cache phải do một hợp đồng rõ ràng xác định; với API bắt buộc biết hạn token, RS nên từ chối phản hồi thiếu `exp`.

**Ví dụ độ trễ thu hồi:**

```text
11:00:00  RS nhận active=true, cache 20 giây
11:00:04  AS thu hồi token
11:00:05  RS có thể vẫn dùng cache active=true
11:00:20  Cache hết hạn, RS introspect mới -> active=false
```

Do đó, câu “opaque token thu hồi tức thì” chỉ đúng nếu các cơ chế kiểm tra và phân phối trạng thái bảo đảm điều đó. Nếu sản phẩm đòi hỏi thu hồi trong tối đa 5 giây, cache 20 giây không có invalidation là không đáp ứng.

### 7.1. Cách đặt khóa và bảo vệ cache

- Không dùng token thô làm nhãn metric, thông tin log hoặc khóa cache hiển thị trong dashboard. Có thể dùng HMAC của token làm định danh tra cứu; bảo vệ khóa HMAC.
- Với nhiều issuer, audience hoặc quyền introspection khác nhau, khóa cache nên phân biệt ngữ cảnh AS/RS phù hợp để tránh nhầm phản hồi.
- Chỉ cache phản hồi introspection đã được xác thực và parse hợp lệ; không cache HTTP `5xx` như trạng thái `active: true`.
- Nếu cache `active: false`, cân nhắc TTL rất ngắn và tác động chống lạm dụng. Không xem lỗi mạng là `active: false` theo nghĩa token chắc chắn sai.
- Khi có cơ chế đẩy sự kiện thu hồi, hãy vô hiệu hóa cache theo thiết kế tin cậy; thử nghiệm cả trường hợp sự kiện chậm hoặc bị mất.
- Theo dõi tỷ lệ cache hit, tải introspection, p95/p99 độ trễ, số lượng timeout và thời gian áp dụng thu hồi, không thu thập nội dung token bí mật.

## 8. Cách phản hồi lỗi sử dụng token

Resource Server cần phân biệt **token không hợp lệ**, **token hợp lệ nhưng thiếu quyền**, và **không thể xác minh do hạ tầng gặp lỗi**.

| Tình huống | HTTP từ API (gợi ý) | Giải thích |
| --- | --- | --- |
| Không có access token ở endpoint yêu cầu xác thực | `401 Unauthorized` | Yêu cầu cung cấp credential đúng; không cần tiết lộ chi tiết nhạy cảm. |
| Token bị từ chối: `active: false`, hết hạn, sai issuer/audience theo chính sách | `401 Unauthorized` | Thường dùng Bearer `invalid_token`. |
| Token active, đúng audience, nhưng thiếu scope | `403 Forbidden` | Theo RFC 6750, có thể dùng Bearer `insufficient_scope`. |
| Token hợp lệ nhưng không có quyền với đối tượng | `403` hoặc `404` theo chính sách | `404` có thể được chọn để tránh tiết lộ sự tồn tại của tài nguyên. |
| RS không xác thực được với introspection, AS timeout/`5xx`, phản hồi lỗi | Thường `503 Service Unavailable` | Lỗi upstream không chứng minh token người dùng không hợp lệ. |
| API bị giới hạn tải | `429 Too Many Requests` nếu chính sách API áp dụng | Tách lỗi throttling khỏi lỗi token. |

Mẫu trả lỗi thiếu token:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api"
```

Mẫu token không hợp lệ:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
```

Mẫu thiếu scope:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders:write"
```

Các ví dụ trên theo quy ước bearer token của RFC 6750. RS nên tránh trả thông báo giải thích quá chi tiết “token này vừa bị quản trị viên X thu hồi lúc Y”, vì có thể tiết lộ thông tin phiên hoặc tài khoản.

### 8.1. HTTP 401 từ introspection khác với HTTP 401 từ API

Hai tình huống cần xử lý khác nhau:

- AS trả **`200 {"active": false}`**: lệnh introspection được xử lý, token không hoạt động; RS có căn cứ để từ chối request client với `401`.
- AS trả **`401` cho chính RS gọi introspection**: thường là lỗi xác thực/quyền của RS đối với endpoint. Đây là sự cố cấu hình hoặc quyền giữa dịch vụ, không phải bằng chứng token client sai. RS cần fail closed, ghi nhận lỗi nội bộ an toàn và thường trả lỗi tạm thời, ví dụ `503`, cho client.

Tương tự, lỗi mạng, timeout, TLS không hợp lệ, JSON không parse được hoặc dữ liệu thiếu trường bắt buộc không thể được biến thành “cho phép”. RS cần chính sách rõ cho từng trường hợp.

## 9. Xử lý sự cố và độ sẵn sàng trong lúc dùng token

Opaque token giúp AS quản lý trạng thái tập trung, nhưng việc RS cần introspection tạo thêm phụ thuộc runtime. Một AS đơn lẻ hoặc kho token không có dự phòng có thể làm hàng loạt API không xác minh được token.

Những biện pháp cần xem xét:

1. **Timeout hữu hạn:** introspection không được treo request vô hạn; ngân sách thời gian gọi AS cần nằm trong SLA của API.
2. **Hạn chế retry:** chỉ retry lỗi tạm thời phù hợp với ngân sách thời gian, dùng backoff/jitter; tránh nhiều RS retry ồ ạt làm AS càng quá tải.
3. **Connection pooling và rate limiting:** quản lý số kết nối và lưu lượng introspection.
4. **AS/token store có dự phòng:** đánh giá độ trễ sao chép trạng thái thu hồi và hành vi khi chuyển vùng.
5. **Circuit breaker:** giảm số request tới AS đang lỗi, kết hợp chính sách từ chối hoặc dùng cache còn hợp lệ đã được chấp nhận trước.
6. **Quan sát:** đo lỗi, độ trễ và thời gian thu hồi có hiệu lực thực tế ở từng RS.
7. **Fail closed:** khi thiếu bằng chứng xác minh, không tự chuyển sang cho phép. Đối với endpoint nhạy cảm, ưu tiên tính đúng đắn và an toàn của quyết định quyền truy cập.

Dùng cache khi AS lỗi chỉ hợp lý trong giới hạn TTL, expiry và mức độ rủi ro đã xác định; không nên “stale forever”. Việc một request được phép hôm trước không là lý do chấp nhận nó hôm nay khi hệ thống xác minh bị mất kết nối.

### Gateway và các dịch vụ phía sau

Nếu API Gateway làm introspection rồi chuyển identity/scope tới backend, các dịch vụ nội bộ phải tin cậy **nguồn** gửi metadata. Gateway cần loại bỏ hoặc ghi đè các header danh tính do client ngoài tự gửi, ví dụ `X-User-Id` hoặc `X-Scopes`. Đường truyền gateway–backend cần được bảo vệ, và backend vẫn phải thực hiện phân quyền nghiệp vụ.

Khi một request đi qua nhiều dịch vụ, không tự chuyển tiếp bearer token đến tất cả downstream service. Mỗi token có audience và mục đích dùng riêng; các hệ thống phức tạp có thể cần token exchange hoặc một cơ chế ủy quyền nội bộ được thiết kế rõ ràng.

## 10. Tình huống thực tế: Orders và Payments

Giả sử nền tảng thương mại điện tử có:

```text
Authorization Server: https://auth.example.com
Orders API:           https://api.example.com/orders
Payments API:         https://api.example.com/payments
Client:               storefront-web
```

AS cấp một opaque bearer access token có metadata:

```json
{
  "active": true,
  "sub": "customer-42",
  "client_id": "storefront-web",
  "scope": "orders:read",
  "aud": ["https://api.example.com/orders"],
  "exp": 1893495600
}
```

Các request sau được đánh giá riêng:

| Request | Kết quả dự kiến | Lý do |
| --- | --- | --- |
| `GET /orders/123`, đơn thuộc `customer-42` | Được phép nếu token active và chưa hết hạn | Đúng audience, scope và owner. |
| `GET /orders/456`, đơn thuộc `customer-99` | Từ chối | Không đúng quyền sở hữu dù token active. |
| `POST /orders` | `403 insufficient_scope` | Token thiếu `orders:write`. |
| `GET /payments/123` dùng cùng token | Từ chối | Token không dành cho Payments API. |
| `GET /orders/123` sau khi AS đã thu hồi token | `401 invalid_token` khi RS có trạng thái mới | Không còn `active: true`; cache có thể ảnh hưởng độ trễ. |
| `GET /orders/123` khi AS timeout và không có cache hợp lệ | Thường `503` | RS không đủ bằng chứng để xác minh token. |

Bảng này minh họa ba ý: **hiệu lực token**, **quyền dùng token tại API** và **quyền trên đối tượng** là ba tầng kiểm tra khác nhau. Bỏ qua một tầng đều có thể tạo lỗ hổng.

### 10.1. Những kiểm thử tích hợp nên có

Các tình huống cần kiểm tra khi triển khai lớp sử dụng opaque token:

- Token active và đúng mọi điều kiện: request hợp lệ hoạt động như mong đợi.
- Token không tồn tại, hết hạn, bị thu hồi: RS trả lỗi xác thực đúng.
- Token dành cho Payments API bị gửi vào Orders API: RS từ chối.
- Scope không phù hợp, ví dụ `orders:read` được dùng cho thao tác ghi: RS trả lỗi quyền phù hợp.
- Client đã có scope nhưng truy cập đối tượng của tenant khác: RS từ chối.
- AS introspection trả HTTP 200 với `active: false`: RS không xem HTTP 200 là “allow”.
- AS introspection trả `401`, `5xx`, timeout hoặc phản hồi không hợp lệ: RS fail closed và thể hiện lỗi vận hành phù hợp.
- AS thu hồi token trong lúc cache còn hiệu lực: đo khoảng trễ thực tế so với yêu cầu hệ thống.
- Token hết hạn trong lúc metadata còn cache: RS vẫn từ chối theo thời gian hiện tại.
- API Gateway nhận header danh tính giả mạo từ bên ngoài: header giả không được tin hoặc chuyển tiếp nguyên trạng.

## 11. Checklist khi đưa giai đoạn sử dụng token vào production

### Client

- [ ] Chỉ gửi access token qua HTTPS tới API dự kiến, ưu tiên `Authorization: Bearer`.
- [ ] Không đưa token vào URL, log, telemetry hoặc nguồn mã.
- [ ] Có chiến lược lưu giữ phù hợp với loại client, bảo vệ chống XSS/CSRF khi liên quan.
- [ ] Xử lý `401`/refresh có giới hạn; không gửi refresh token vào API tài nguyên.
- [ ] Không tự giải mã opaque token để quyết định quyền hay expiry.

### Resource Server

- [ ] Cấu hình cứng nguồn introspection đáng tin cậy, xác thực RS và dùng TLS.
- [ ] Kiểm `active`, audience, scope, thời gian, issuer và các ràng buộc theo hợp đồng.
- [ ] Kiểm quyền trên từng đối tượng độc lập với token scope.
- [ ] Có timeout, xử lý lỗi mạng, tránh retry storm và fail closed.
- [ ] Giới hạn TTL cache bởi expiry; không dùng dữ liệu cache quá hạn.
- [ ] Không tin header identity do client ngoài tự gửi qua gateway.
- [ ] Không log token thô; có giám sát và cảnh báo lỗi xác minh.

### Authorization Server

- [ ] Token khó đoán và được quản lý theo trạng thái/thời hạn rõ ràng.
- [ ] Introspection giới hạn cho RS được phép và không lộ thông tin token không active.
- [ ] Phản hồi metadata đủ cho RS thực thi hợp đồng audience/scope/expiry.
- [ ] Có kế hoạch thu hồi, đồng bộ trạng thái, vận hành dự phòng và xóa cache khi cần.
- [ ] Kiểm thử sự cố, hạn token, hành vi thu hồi và tải lớn với các RS tích hợp.

## 12. Câu hỏi tự kiểm tra

**Câu 1.** AS trả HTTP 200 nhưng body introspection là `{"active": false}`. RS có thể cho request qua không?

**Trả lời:** Không. HTTP 200 chỉ cho biết introspection được xử lý; `active: false` nghĩa token không được xem là hoạt động.

**Câu 2.** Client có token `orders:read` dành cho Orders API. Có thể dùng token để gọi Payments API nếu cùng issuer không?

**Trả lời:** Không. Issuer giống nhau không thay thế audience. Payments API cần token dành cho chính mình và có scope phù hợp.

**Câu 3.** Access token đang active nhưng người dùng không còn là chủ sở hữu đơn hàng. Tầng nào phải chặn?

**Trả lời:** Resource Server, tại bước phân quyền đối tượng/tenant; không thể chỉ dựa vào introspection và scope.

**Câu 4.** Token bị thu hồi lúc 15:00:05; RS cache `active: true` tại 15:00:00 trong 30 giây. Có chắc token bị từ chối lúc 15:00:06 không?

**Trả lời:** Không. Cache có thể còn hợp lệ theo TTL, trừ khi có invalidation hoặc chính sách yêu cầu kiểm tra mới.

**Câu 5.** RS gọi introspection nhưng AS timeout. Nên trả `401 invalid_token` hay xem đây là lỗi xác minh?

**Trả lời:** Cần xem đây là lỗi hệ thống xác minh, không kết luận token sai. Fail closed, thường trả lỗi tạm thời như `503` nếu không có dữ liệu cache còn hợp lệ theo chính sách.

**Câu 6.** Khi access token hết hạn, client có thể gửi refresh token trực tiếp đến `GET /orders` không?

**Trả lời:** Không. Refresh token được dùng tại token endpoint của AS để xin access token mới theo quy trình được phép.

## 13. Tài liệu tham khảo

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749.html): vai trò client, Authorization Server, Resource Server và vòng đời token.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html): cách trình bearer token, lưu ý bảo mật, `invalid_token` và `insufficient_scope`.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html): request/response introspection, trường `active`, quyền truy cập endpoint và caching.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009.html): thu hồi token và tác động tới grant liên quan.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707.html): chỉ định resource/audience mục tiêu.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705.html): access token được ràng buộc bằng chứng chỉ.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449.html): bằng chứng sở hữu khóa khi dùng token.

> **Ghi nhớ:** Sử dụng opaque access token an toàn là cả một chuỗi quyết định. Client bảo vệ và trình đúng token; AS cung cấp trạng thái tin cậy; RS kiểm hiệu lực, audience, scope và quyền nghiệp vụ trên từng request. TTL cache, khả năng thu hồi và xử lý lỗi introspection phải được thiết kế đồng bộ với yêu cầu bảo mật của hệ thống.
