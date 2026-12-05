# Bảo vệ endpoint bằng opaque access token

Trong chương **Resource Server** của module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**, bài học này giải thích cách **bảo vệ từng endpoint của API** bằng opaque access token trong OAuth 2.0. Resource Server (RS) cần xác minh hiệu lực token qua **introspection** với Authorization Server (AS), sau đó quyết định quyền truy cập dựa trên **audience, scope, danh tính chủ thể hoặc client, hành động, đối tượng dữ liệu và tenant**. Bảo vệ endpoint còn liên quan đến thời hạn, thu hồi token, cache kết quả introspection và khả năng chịu lỗi.

**Mục tiêu học tập:** sau bài này, bạn có thể lập bảng chính sách bảo vệ route, tổ chức pipeline middleware xác thực và phân quyền, trả mã HTTP đúng ngữ cảnh, ngăn lỗi truy cập chéo tài nguyên, và kiểm thử cả trường hợp AS mất kết nối hoặc token đã bị thu hồi.

## 1. “Bảo vệ endpoint” nghĩa là gì?

Một **endpoint** là điểm vào cụ thể của API, thường được xác định bởi **HTTP method + đường dẫn**, ví dụ:

- `GET /v1/orders`: lấy danh sách đơn hàng.
- `GET /v1/orders/{orderId}`: đọc một đơn hàng.
- `POST /v1/orders`: tạo đơn hàng.
- `PATCH /v1/orders/{orderId}`: cập nhật đơn hàng.
- `DELETE /v1/orders/{orderId}`: xóa đơn hàng.

Bảo vệ endpoint là đảm bảo **chỉ yêu cầu được xác minh và được phép** mới có thể đi tới phần logic nghiệp vụ xử lý tài nguyên. Chỉ “có token” là chưa đủ: token có thể không tồn tại, hết hạn, bị thu hồi, dành cho API khác hoặc thiếu quyền đối với đối tượng cụ thể.

Ví dụ, token được cấp scope `orders:read` cho Orders API có thể phù hợp với `GET /v1/orders/{id}` nhưng **không đủ** để gọi `DELETE /v1/orders/{id}`. Ngay cả khi endpoint GET cho phép scope `orders:read`, người dùng A cũng không thể tự đọc đơn hàng thuộc về người dùng B nếu chính sách không cho phép.

### Bốn lớp kiểm tra

| Lớp | Câu hỏi | Nguồn dữ liệu đáng tin |
| --- | --- | --- |
| **Xác minh token** | Opaque access token còn hoạt động không? | AS qua introspection hoặc cache kết quả đã xác minh còn hợp lệ |
| **Giới hạn nơi dùng token** | Token có dành cho Orders API không? | Audience được AS xác nhận và cấu hình RS |
| **Quyền thao tác** | Endpoint này cần scope nào? | Metadata scope từ AS và policy của endpoint |
| **Quyền trên tài nguyên** | Chủ thể/client có được thao tác với bản ghi hoặc tenant này không? | Danh tính tin cậy cộng chính sách và dữ liệu nghiệp vụ phía server |

**Authorization Server** chịu trách nhiệm xác nhận hiệu lực token và cung cấp metadata; **Resource Server** chịu trách nhiệm áp dụng chính sách của endpoint và tài nguyên. Kết quả `active: true` từ AS không tự động thay thế ba lớp kiểm tra còn lại.

## 2. Xác định endpoint nào công khai, endpoint nào cần bảo vệ

Bước thiết kế đầu tiên là **liệt kê toàn bộ endpoint** và đặt quyền truy cập mặc định.

| Endpoint | Phân loại | Yêu cầu xác thực và phân quyền |
| --- | --- | --- |
| `GET /health/live` | Probe nội bộ | Có thể không cần bearer token; giới hạn đường mạng hoặc mặt phẳng giám sát |
| `GET /v1/products/public` | Public | Không yêu cầu bearer token, nhưng vẫn cần giới hạn tải và kiểm tra dữ liệu |
| `GET /v1/orders` | Protected | Opaque access token active, `aud=orders-api`, `orders:read` và lọc theo chủ thể |
| `GET /v1/orders/{id}` | Protected | Như trên, cộng kiểm tra quyền đọc đơn hàng `id` |
| `POST /v1/orders` | Protected | `orders:write` và chính sách tạo đơn |
| `PATCH /v1/orders/{id}` | Protected | `orders:write` và quyền sửa đúng đơn hàng |
| `DELETE /v1/orders/{id}` | Sensitive | `orders:delete`, chính sách đặc quyền và có thể yêu cầu kiểm tra mới theo mức rủi ro |
| `GET /v1/admin/audit` | Privileged | Scope/quyền quản trị riêng, audience chính xác và ràng buộc tổ chức |

Bảng là **ví dụ chính sách**, không phải scope hoặc đường dẫn bắt buộc của OAuth.

### Nguyên tắc default deny

Một chính sách an toàn:

1. **Mặc định mọi endpoint chưa được phân loại là protected** và không được truy cập nếu chưa có quy tắc xác thực, phân quyền rõ ràng.
2. Chỉ đánh dấu `public` cho endpoint thật sự không chứa dữ liệu hoặc thao tác cần bảo vệ.
3. Áp dụng quy tắc cho cả **method và route**. `GET /orders` public không có nghĩa `DELETE /orders` public.
4. Không vô tình bỏ qua quyền cho endpoint mới, route alias, phiên bản `/v2`, hoặc method `HEAD`/`OPTIONS`.
5. Những route probe phục vụ load balancer nên được giới hạn theo mạng/mesh và chỉ trả thông tin tối thiểu; không công khai cấu hình hoặc thông tin nhạy cảm qua health endpoint.

Một route có thể được công khai một cách có chủ đích nhưng vẫn cần chống lạm dụng, kiểm tra đầu vào và bảo vệ dữ liệu trả về.

## 3. Luồng xử lý một request được bảo vệ

Giả sử người dùng đã nhận opaque access token với scope `orders:read` và audience `orders-api`. Họ gửi:

```http
GET /v1/orders/123 HTTP/1.1
Host: orders.example.test
Authorization: Bearer opaque-random-access-token
Accept: application/json
```

Pipeline nên đưa yêu cầu qua các bước trước khi gọi handler:

```mermaid
flowchart TD
    A["HTTP request tới Orders API"] --> B["Khớp method + route và policy"]
    B --> C{"Route có được khai báo public?"}
    C -->|Có| P["Kiểm tra đầu vào và xử lý public handler"]
    C -->|Không| D{"Có một Bearer token đúng cú pháp?"}
    D -->|Không| E["401 + WWW-Authenticate"]
    D -->|Có| F{"Có introspection cache còn hạn?"}
    F -->|Không| G["AS: introspection qua TLS, RS tự xác thực"]
    F -->|Có| H["Metadata token đã xác minh"]
    G --> I{"Response hợp lệ?"}
    I -->|Timeout/5xx/JSON sai| X["Không cấp quyền; lỗi tạm thời"]
    I -->|Hợp lệ| H
    H --> J{"active=true và audience hợp lệ?"}
    J -->|Không| E
    J -->|Có| K{"Scope cho phép method/route?"}
    K -->|Không| L["403 Forbidden"]
    K -->|Có| M{"Policy chủ thể, tenant, đối tượng cho phép?"}
    M -->|Không| L
    M -->|Có| N["Gọi business handler, trả dữ liệu được phép"]
```

Luồng này minh họa những điểm quyết định. Thứ tự đọc dữ liệu, đối chiếu quyền và phản hồi che giấu sự tồn tại tài nguyên có thể khác nhau theo chính sách API, nhưng **không được có side effect trái phép trước khi xác minh những điều kiện cần**.

## 4. Đọc bearer token đúng cách ở cửa vào API

Theo **RFC 6750**, phương thức phổ biến để gửi bearer access token là HTTP Authorization header:

```http
Authorization: Bearer <access-token>
```

RS nên kiểm soát chặt việc đọc token:

- Dùng **HTTPS** tại những trust boundary cần thiết, bảo vệ token cả trên kết nối đến gateway và các kết nối nội bộ được yêu cầu.
- Chấp nhận đúng **một** phương thức và một giá trị token theo hợp đồng endpoint. Không tự chọn “token đầu tiên” khi header bị lặp, nối chuỗi sai hoặc mang nhiều credential xung đột.
- Đặt **giới hạn kích thước header/token** để tránh request cực lớn tiêu tốn tài nguyên, nhưng không giả định opaque token có độ dài cố định.
- Không tự coi các chuỗi tùy ý là JWT; không decode opaque token để lấy quyền.
- Không ghi raw token vào log, URL, traces, crash dumps, metrics hay thông báo lỗi.
- Nếu API chỉ hỗ trợ Authorization header, từ chối cách gửi token ở query parameter. Token trong URL dễ rò rỉ qua access log, lịch sử và hệ thống quan sát.

Một request thiếu token phải bị từ chối **trước** khi handler được phép đọc hoặc sửa dữ liệu nhạy cảm.

### Tránh lẫn lộn cookie, bearer và CORS

Một API có thể hỗ trợ session cookie cho trình duyệt, bearer access token cho OAuth client hoặc cả hai. Khi có nhiều cơ chế, cần định nghĩa **chính sách xác thực tường minh**: endpoint nhận phương thức nào, cách xử lý khi cả hai credential cùng xuất hiện và cách áp dụng CSRF protection cho cookie.

**CORS không chứng minh người gọi đã được cấp quyền OAuth.** CORS chỉ giới hạn hành vi đọc response bởi trình duyệt trong những tình huống cụ thể; `curl` hoặc một dịch vụ backend vẫn có thể gửi HTTP request. Đừng đánh đồng “Origin được phép” với “token hợp lệ”.

Các request `OPTIONS` dùng trong CORS preflight có thể được xử lý theo chính sách riêng mà không đòi bearer token; điều đó **không** biến method nghiệp vụ tương ứng thành endpoint công khai.

## 5. Resource Server gọi introspection như thế nào?

Opaque access token là chuỗi mà RS không được kỳ vọng tự đọc claim. Với mô hình bài học, RS gọi **token introspection endpoint** của AS theo **RFC 7662**.

Ví dụ:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <credential-rieng-cua-resource-server>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opaque-random-access-token&token_type_hint=access_token
```

- `token` là giá trị RS nhận từ client; chỉ gửi đến **AS tin cậy được cấu hình trước**.
- `token_type_hint` là gợi ý tùy chọn, không phải bằng chứng token hợp lệ.
- Header Basic ở request này dùng **credential của RS để xác thực với AS**, khác với access token client đã gửi đến API. AS có thể hỗ trợ những phương thức khác như mTLS theo hợp đồng.
- Kết nối phải dùng **TLS**, kiểm chứng danh tính peer và không cho client quyết định endpoint introspection bằng một URL tùy ý. Nếu làm vậy, RS có thể gửi bearer token sang máy chủ của kẻ tấn công.

### Ví dụ introspection token active

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": true,
  "client_id": "orders-web",
  "sub": "user-123",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "token_type": "Bearer",
  "iat": 1893455100,
  "exp": 1893456000
}
```

Theo RFC 7662, `active` là trường cốt lõi trong phản hồi. Các trường như `scope`, `sub`, `client_id`, `aud`, `exp` có thể được cung cấp tùy AS và quyền xem metadata của RS. `iat` và `exp` biểu thị Unix time tính theo giây. Các timestamp trên chỉ minh họa định dạng và cách nhau 900 giây.

**`active: true` chỉ cho biết AS coi token còn hoạt động theo chính sách xác minh của nó.** RS cần kiểm tra tiếp metadata phù hợp với endpoint.

### Token inactive và lỗi introspection là hai chuyện khác nhau

Nếu AS nhận introspection request hợp lệ, nhưng token hết hạn, bị thu hồi, không tồn tại hoặc không hoạt động theo chính sách:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
```

HTTP `200` ở đây nghĩa là **endpoint introspection xử lý yêu cầu thành công**, nhưng token không được chấp nhận.

Nếu AS timeout, trả `5xx`, phản hồi JSON sai, thiếu trường `active` hoặc credential của RS bị từ chối, RS **không có kết quả xác minh hợp lệ mới**. Không được tự biến các trường hợp này thành `active: true`.

RS cũng cần kiểm tra kiểu dữ liệu của `active` là boolean thật. Không chấp nhận chuỗi `"true"` hoặc đối tượng bất kỳ như giá trị boolean đúng; tránh logic ngôn ngữ lập trình mà mọi chuỗi không rỗng đều được xem là truthy.

## 6. Audience: endpoint này có được nhận token không?

Audience (`aud`) chỉ rõ token dành cho Resource Server hoặc tài nguyên nào. **Cùng một AS** có thể cấp token cho Orders API và Billing API, nhưng token của API A không mặc nhiên hợp lệ tại API B.

Ví dụ:

| API | Audience chấp nhận | Ví dụ scope |
| --- | --- | --- |
| Orders API | `orders-api` | `orders:read`, `orders:write`, `orders:delete` |
| Billing API | `billing-api` | `invoices:read`, `invoices:pay` |
| Reports API | `reports-api` | `reports:read` |

Nếu token có `active: true`, `scope: "orders:read"` và `aud: ["billing-api"]`, Orders API phải **từ chối** token vì audience không phù hợp.

RS cần biết trước audience hợp lệ của mình qua cấu hình/hợp đồng với AS. Nếu metadata trả về không đủ để kiểm chứng audience theo chính sách hệ thống, không được tự suy rằng `active: true` là token dùng được cho mọi API.

Theo **RFC 8707**, client có thể dùng `resource` khi xin token tại AS nếu AS hỗ trợ; AS có thể ràng buộc audience theo tài nguyên đích. Việc kiểm tra ở RS là tuyến phòng thủ quan trọng, ngay cả khi AS đã áp dụng chính sách khi phát hành.

### Tránh token substitution và confused deputy

Một attacker có thể cầm access token hợp lệ cho API ít nhạy cảm và thử gửi nó tới API nhạy cảm hơn. Nếu RS chỉ nhìn `active: true`, nó có thể chấp nhận nhầm token của resource khác. Audience check ngăn loại lỗi này.

Trong kiến trúc microservices, không tùy tiện chuyển tiếp bearer token của Orders API để gọi Billing API. Hệ thống phải dùng credential/service authorization thích hợp hoặc cơ chế token exchange/delegation được hỗ trợ khi cần giữ ngữ cảnh người dùng.

## 7. Scope: endpoint cần quyền thao tác nào?

Scope mô tả phạm vi quyền AS đã cấp. Chính sách của RS ánh xạ **HTTP method + route** sang scope yêu cầu.

Ví dụ:

```yaml
# Minh họa policy của ứng dụng, không phải schema chuẩn OAuth.
routes:
  - method: GET
    path: /v1/orders
    required_scopes: [orders:read]
  - method: GET
    path: /v1/orders/{id}
    required_scopes: [orders:read]
  - method: POST
    path: /v1/orders
    required_scopes: [orders:write]
  - method: PATCH
    path: /v1/orders/{id}
    required_scopes: [orders:write]
  - method: DELETE
    path: /v1/orders/{id}
    required_scopes: [orders:delete]
```

Giả sử token có scope `orders:read`. RS có thể cho phép tiếp tục đánh giá `GET /v1/orders/123`, nhưng phải từ chối `DELETE /v1/orders/123` vì thiếu `orders:delete`.

### So sánh scope theo token riêng biệt

RFC 7662 biểu diễn `scope` như chuỗi chứa các giá trị cách nhau bằng dấu cách. RS phải tách các scope thành tập token và so khớp **chính xác**:

```text
granted_scope_string = "orders:readonly reports:read"

granted_scopes = split_by_space(granted_scope_string)

contains(granted_scopes, "orders:read") == false
```

**Không dùng phép tìm substring** kiểu `scope.includes("orders:read")` vì có thể hiểu nhầm `orders:readonly` thành `orders:read`.

Đối với endpoint yêu cầu nhiều scope, policy phải định nghĩa rõ **AND** (phải có tất cả) hay **OR** (một trong các scope). Không để một thư viện tự suy ra điều kiện OR trong khi thiết kế yêu cầu AND.

### Scope chưa đủ cho quyền trên bản ghi

Scope `orders:write` có thể cho biết loại thao tác được cấp nhưng không quyết định người dùng có quyền sửa **đơn hàng 123**. Việc này cần kiểm tra object-level policy, ví dụ ai là chủ đơn, tenant nào đang sở hữu, đơn đã khóa hay chưa.

## 8. Bảo vệ tài nguyên cụ thể và tenant: chống IDOR/BOLA

Một lỗi bảo mật phổ biến là API chỉ kiểm tra token active và scope đúng, rồi dùng `orderId` do client gửi để đọc dữ liệu bất kỳ.

Ví dụ attacker có token hợp lệ:

```http
GET /v1/orders/456 HTTP/1.1
Host: orders.example.test
Authorization: Bearer <valid-token-for-user-123>
```

Nếu đơn hàng 456 thuộc `user-456`, RS phải từ chối dù token có `orders:read`. Đây là vấn đề **Broken Object Level Authorization (BOLA)**, thường được nhắc đến như IDOR.

### Cách kiểm tra đúng

RS cần dựa vào **danh tính đã được xác minh** và **dữ liệu phía server**:

```text
principal = {
    subject_id: "user-123",
    client_id: "orders-web",
    tenant_id: "tenant-A"  # do policy/tin cậy xác định, không chỉ đọc header
}

order = DB.findById("456")
if order does not exist:
    deny_or_not_found()

if order.tenant_id != principal.tenant_id:
    deny_or_concealed_not_found()

if order.owner_id != principal.subject_id
   AND not policy.canReadOthersOrders(principal, order):
    deny_or_concealed_not_found()
```

Trong hệ thống multi-tenant, có thể **đưa tenant và quyền sở hữu trực tiếp vào điều kiện truy vấn** để tránh tải nhầm dữ liệu:

```sql
SELECT order_id, owner_id, tenant_id, amount
FROM orders
WHERE order_id = :order_id
  AND tenant_id = :trusted_tenant_id
  AND owner_id = :trusted_subject_id;
```

Truy vấn chỉ minh họa trường hợp người dùng chỉ được đọc đơn của chính mình. Với quyền hỗ trợ khách hàng hoặc quản trị, cần quy tắc riêng, kiểm tra role/attribute đáng tin và audit.

**Không lấy `X-Tenant-ID` hay `X-User-ID` do client tự đặt làm căn cứ duy nhất**. Header hoặc đường dẫn có thể mô tả tenant *được yêu cầu*, còn RS phải kiểm tra người gọi đã được phép truy cập tenant đó hay chưa.

### Quyền của người dùng và quyền của workload

Với Authorization Code Grant, metadata thường phản ánh người dùng đã ủy quyền. Với Client Credentials Grant, token thường đại diện cho **client/service principal**, không có người dùng cuối trực tiếp đăng nhập.

Do đó, một endpoint yêu cầu “chỉ chủ đơn hàng được sửa” không được tùy tiện xem `client_id` của một workload như `sub` của người dùng. Hãy mô hình hóa principal theo loại chủ thể được AS xác minh và chính sách kinh doanh phù hợp.

## 9. Kiến trúc middleware để bảo vệ endpoint nhất quán

Một triển khai có thể tách trách nhiệm thành các lớp:

```text
Router / Route Policy
    |
    v
BearerTokenExtractor
    |
    v
IntrospectionClient + SafeCache
    |
    v
TokenValidation (active, audience, expiry, trusted issuer context)
    |
    v
ScopePolicy (method + route)
    |
    v
ResourcePolicy (owner, tenant, attributes, business rules)
    |
    v
Business Handler
```

Phần lớn lỗi đến từ việc route mới đi vòng qua một trong các lớp trên. Vì vậy middleware nên được gắn **tập trung và mặc định từ chối**; handler chỉ triển khai phần kiểm tra tài nguyên mà middleware tổng quát không thể biết.

### Pseudocode xử lý endpoint GET /orders/{id}

```text
function getOrder(request):
    policy = routePolicies.lookup(request.method, request.route)
    if policy is missing:
        return 403   # Hoặc chặn từ router; không mặc định public

    if policy.isPublic:
        return publicHandler(request)

    bearer = extractExactlyOneBearerToken(request)
    if bearer is missing_or_invalid:
        return 401 with WWW_Authenticate_Bearer

    verification = introspectOrUseFreshCache(bearer, thisResourceServer)

    if verification is NetworkError or verification is ProtocolError:
        return 503  # Không thể xác minh, không cho qua

    if verification.active is not true:
        return 401 with invalid_token

    if not matchesTrustedAudience(verification.aud, "orders-api"):
        return 401 with invalid_token

    if verification.exp is provided and trustedNow() >= verification.exp:
        return 401 with invalid_token

    if not hasAllScopes(verification.scope, policy.requiredScopes):
        return 403 with insufficient_scope

    principal = buildPrincipalFromTrustedMetadata(verification)
    # Không suy rằng client_id là user_id.

    # Phải ràng buộc quyền trên tài nguyên bằng dữ liệu phía server.
    order = database.findOrder(request.path.orderId)
    if order is None:
        return 404

    if not canReadOrder(principal, order):
        return 403  # Hoặc 404 để che sự tồn tại, theo policy

    return 200 with serializeAuthorizedFields(order, principal)
```

Đây là **pseudocode**, không phải thư viện OAuth/Express/Spring cụ thể. Trong production, việc lấy order có thể kết hợp trực tiếp điều kiện quyền vào truy vấn để tránh đọc nhầm tenant. Không quên **field-level authorization**: người có quyền đọc đơn hàng không nhất thiết được xem mọi trường như ghi chú nội bộ, số tài khoản thanh toán hoặc thông tin cá nhân của người khác.

### Ví dụ TypeScript: hàm quyết định quyền độc lập

Để tránh phụ thuộc framework, một hàm thuần có thể đánh giá metadata **đã được introspection xác minh**:

```typescript
type TokenEvidence = {
  active: boolean;
  aud?: string | string[];
  scope?: string;
  exp?: number;
  sub?: string;
  client_id?: string;
};

type RouteRule = {
  audience: string;
  requiredScopes: string[];
};

type Decision = "allow" | "invalid_token" | "insufficient_scope";

function decideTokenAccess(
  evidence: TokenEvidence,
  rule: RouteRule,
  nowSeconds: number
): Decision {
  if (evidence.active !== true) return "invalid_token";

  const audiences =
    typeof evidence.aud === "string"
      ? [evidence.aud]
      : Array.isArray(evidence.aud) ? evidence.aud : [];

  if (!audiences.includes(rule.audience)) return "invalid_token";

  // Nếu hợp đồng AS đòi exp, hãy từ chối khi exp bị thiếu.
  if (evidence.exp !== undefined) {
    if (!Number.isFinite(evidence.exp) || nowSeconds >= evidence.exp) {
      return "invalid_token";
    }
  }

  const grantedScopes = new Set(
    (evidence.scope ?? "").trim().split(/\s+/).filter(Boolean)
  );

  if (!rule.requiredScopes.every(s => grantedScopes.has(s))) {
    return "insufficient_scope";
  }

  return "allow";
}
```

**Giới hạn của ví dụ:** hàm trên chỉ kiểm tra một phần metadata, **không thực hiện introspection, không xác thực AS, không kiểm tra object-level policy** và không đủ để bảo vệ một ứng dụng production khi đứng một mình. Caller phải parse phản hồi introspection an toàn, dùng chính sách về `exp` khi trường này vắng mặt, xác định issuer/AS và xử lý lỗi mạng riêng; chỉ gọi handler sau khi có quyết định về tài nguyên.

### Kiểm tra quyền cho mọi thao tác thay đổi trạng thái

Với `POST`, `PATCH`, `PUT` và `DELETE`, RS cần đặt các kiểm tra **trước side effect** và thường trong transaction hoặc cùng điều kiện cập nhật để tránh lỗi race:

```sql
UPDATE orders
SET status = 'cancelled'
WHERE order_id = :order_id
  AND tenant_id = :trusted_tenant_id
  AND owner_id = :trusted_subject_id
  AND status = 'pending';
```

Số bản ghi được cập nhật phải được kiểm tra. Quyền có thể thay đổi trong khi request đang chạy; thiết kế transaction/policy phù hợp với mức rủi ro của thao tác.

## 10. HTTP 401, 403, 404 và lỗi AS: dùng đúng ngữ nghĩa

Một RS thường sử dụng các mã sau cho endpoint cần bảo vệ:

| Tình huống | Phản hồi API điển hình | Ghi chú |
| --- | --- | --- |
| Thiếu bearer token | `401 Unauthorized` | Kèm `WWW-Authenticate: Bearer` |
| Token không tồn tại, hết hạn hoặc bị thu hồi | `401 Unauthorized` | Có thể thêm `error="invalid_token"` |
| Token active nhưng không dành cho API này | Từ chối, thường `401`/`invalid_token` theo chính sách | Đừng dùng token của audience khác |
| Token hợp lệ nhưng thiếu scope | `403 Forbidden` | `error="insufficient_scope"` theo RFC 6750 |
| Token có scope nhưng không được xem đơn hàng này | `403` hoặc `404 Not Found` | `404` hữu ích khi cần che sự tồn tại tài nguyên |
| URL không tồn tại | `404 Not Found` | Đừng để route fallback bỏ qua chính sách |
| AS timeout hoặc lỗi `5xx`, không có cache còn hạn | Thường `503 Service Unavailable` | Lỗi vận hành, không phải token active/invalid |
| Metadata introspection sai định dạng | Từ chối tạm thời hoặc báo lỗi hệ thống | Không diễn giải JSON không hợp lệ thành active |

Ví dụ thiếu token:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api"
Cache-Control: no-store
```

Ví dụ token không hợp lệ:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
```

Ví dụ thiếu scope:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders:write"
Cache-Control: no-store
```

Có thể dùng `400` cho request có cách gửi bearer token không hợp lệ theo RFC 6750. Hợp đồng API cần nhất quán, tránh phản hồi chứa secret hoặc thông tin nhạy cảm về token khác. Phân biệt **HTTP 200 từ AS kèm `active:false`** với **HTTP 401 do RS trả cho API client**.

Đừng trả mã `401 invalid_token` khi RS chỉ gặp **mất kết nối introspection**: điều này đánh đồng “không thể kiểm tra” với “đã kiểm tra và token sai”, có thể khiến client đua nhau xin token mới làm tình trạng sự cố nặng hơn.

## 11. Cache kết quả introspection: hiệu năng và rủi ro thu hồi

RS thường cache introspection để không phải gọi AS ở mọi API request. Việc cache phải được xem là **một phần chính sách bảo mật** vì thông tin hiệu lực token có thể thay đổi sau khi được lưu.

### 11.1. Cache key phải có ngữ cảnh

Ví dụ khóa cache nội bộ:

```text
cache_key =
  introspection_issuer_id
  + ":" + resource_server_id
  + ":" + policy_version
  + ":" + HMAC_SHA256(cache_secret, raw_access_token)
```

HMAC là **một phương án triển khai** để không đặt raw token vào key/log; khóa bí mật và chính sách rotation cần được quản lý. Nếu AS phân quyền metadata introspection theo caller, không dùng kết quả của RS này cho RS khác mà không có hợp đồng cho phép.

Cache chỉ nên lưu trường metadata cần thiết, có TTL, giới hạn dung lượng, phân quyền truy cập và cơ chế xóa phù hợp. Không đưa bearer token vào nhãn metric hoặc trace.

### 11.2. TTL không được vượt hạn còn lại của token

Một chính sách minh họa khi `exp` được cung cấp:

```text
remaining_seconds = exp - trusted_now_seconds - clock_margin_seconds
effective_ttl = max(0, min(configured_cache_ttl, remaining_seconds))
```

Nếu TTL cấu hình là 30 giây nhưng access token chỉ còn 8 giây, RS không được giữ kết quả `active:true` trong 30 giây.

Nếu introspection **không có `exp`**, RS cần chính sách TTL chặt dựa trên hợp đồng với AS và rủi ro của endpoint; không được suy “thiếu `exp` nghĩa là không bao giờ hết hạn”.

### 11.3. Tại sao thu hồi có thể bị trễ?

Ví dụ:

1. 10:00:00: RS introspect token và cache `active:true` trong 15 giây.
2. 10:00:02: AS thu hồi token.
3. 10:00:04: Request mới đến cùng token. RS vẫn có thể chấp nhận theo kết quả cache chưa hết hạn.
4. Sau 10:00:15 hoặc khi cache bị invalidate: RS introspect lại và nhận `active:false`.

Đây là **cửa sổ trạng thái cũ** (*stale validation window*). Với token nhạy cảm, có thể dùng TTL ngắn hơn, cơ chế invalidate theo sự kiện revoke hoặc introspect lại tại thời điểm quyết định. Cần đo cả độ trễ đồng bộ giữa AS replicas và thời gian sự kiện đến RS.

**Không cache timeout, lỗi `5xx` hoặc kết quả không xác thực được như `active:true`.** Có thể cân nhắc cache ngắn `active:false` để giảm tải khi bị gửi nhiều token sai, nhưng phải tính tới khả năng token mới cấp chưa đồng bộ đến replica tra cứu.

### 11.4. Tối ưu tốc độ mà không chấp nhận mù

Với API xử lý 3.000 request/giây và cache hit rate 95%, số lần introspection kỳ vọng trung bình vào khoảng **150 request/giây** thay vì 3.000. Đây là ước tính đơn giản, chưa tính retry, đồng thời nhiều request cùng token, cache eviction và các đợt hết TTL hàng loạt.

Dùng **single-flight/request coalescing** để gom các yêu cầu cùng token trong lúc chờ introspection; giới hạn concurrency và timeout để tránh biến AS thành điểm nghẽn của toàn bộ API.

## 12. Resource Server cần làm gì khi Authorization Server gặp sự cố?

Opaque token phụ thuộc vào AS hoặc dữ liệu xác minh tin cậy. Khi cache miss, việc xác minh có thể cần gọi mạng. RS cần xử lý rõ ba trạng thái:

- **Đã xác minh active:** có bằng chứng tin cậy còn hợp lệ → tiếp tục kiểm tra audience/scope/object policy.
- **Đã xác minh inactive:** AS trả `active:false` hợp lệ → từ chối.
- **Không xác minh được:** timeout, `5xx`, credential introspection sai, response không hợp lệ → không tự cấp quyền; có thể dùng cache **còn hạn theo chính sách** hoặc trả lỗi tạm thời.

Đây là hành vi **fail closed**. Không nên cố tăng availability bằng cách đổi timeout thành `active:true`.

Các biện pháp vận hành thường dùng:

| Biện pháp | Mục tiêu | Điều cần lưu ý |
| --- | --- | --- |
| Timeout kết nối và phản hồi | Giới hạn thời gian chờ AS | Hợp SLA API, tránh timeout quá ngắn gây lỗi giả |
| Retry có backoff + jitter | Phục hồi lỗi tạm thời | Giới hạn số lần, không retry vô hạn |
| Circuit breaker | Giảm áp lực khi AS đang lỗi | Duy trì mặc định từ chối khi không có xác minh hợp lệ |
| Connection pooling | Giảm overhead kết nối | Không bỏ qua TLS hoặc xác thực RS |
| Cache metadata có TTL | Giảm gọi introspection | Giới hạn bởi `exp`, policy và thu hồi |
| HA cho AS và token store | Tăng khả năng phục vụ introspection | Cần mô hình consistency cho token mới và revoke |
| Rate limiting RS | Hạn chế flood request | Đặc biệt với endpoint public và token không hợp lệ |

Một ngoại lệ chủ động dùng **cache đã hết TTL** để giữ dịch vụ hoạt động trong outage chỉ nên tồn tại khi tổ chức đã phê duyệt rõ phạm vi, thời gian và rủi ro. Đây **không phải hành vi mặc định** của việc xác minh opaque token.

## 13. Thu hồi token, khóa client và thay đổi quyền

Khi người dùng đăng xuất, quản trị viên gỡ quyền hoặc phát hiện access token bị lộ, AS có thể vô hiệu token hoặc grant tương ứng tùy chính sách và cơ chế hỗ trợ.

RS cần hiểu các tình huống:

| Sự kiện | AS có thể làm gì? | RS cần chú ý |
| --- | --- | --- |
| Access token hết hạn | `active:false` khi kiểm tra | Không dùng cache quá hạn token |
| Access token bị thu hồi | Đánh dấu inactive hoặc xóa trạng thái theo policy | Invalidate cache/TTL chặt |
| Refresh token bị thu hồi | Chặn xin access token mới theo grant đó | Token đã cấp có thể còn hạn nếu AS không thu hồi riêng |
| Client bị khóa | Chặn client xin token mới | Cần xác định có vô hiệu token hiện có không |
| Người dùng mất quyền với đối tượng | Cập nhật grant/policy hoặc dữ liệu nghiệp vụ | RS cần kiểm tra quyền tài nguyên hiện tại |
| Scope/audience policy thay đổi | AS điều chỉnh cấp token mới hoặc trạng thái token cũ | RS phải dùng policy mới và tránh cache policy cũ |

**Không suy ra rằng thu hồi refresh token hoặc xóa client secret sẽ tự thu hồi mọi access token đã phát hành.** Độ rộng thu hồi phụ thuộc thiết kế AS và phải được kiểm chứng tích hợp.

Khi nhận `active:false`, RS không cần biết chính xác token không tồn tại, bị thu hồi hay đã hết hạn để từ chối API request. Việc hạn chế tiết lộ lý do chi tiết giúp tránh trở thành oracle tiết lộ thông tin token.

## 14. Endpoint bảo vệ qua Gateway và microservices

Một hệ thống có thể kiểm tra token tại **API Gateway** trước khi chuyển request vào Orders API, Billing API và các service khác:

```mermaid
flowchart LR
    Client["OAuth Client"] --> Gateway["API Gateway: bearer validation"]
    Gateway --> Orders["Orders API: scope + quyền từng đơn hàng"]
    Gateway --> Billing["Billing API: scope + quyền hóa đơn"]
    Gateway --> Reports["Reports API: tenant policy"]
    Gateway --> AS["Authorization Server: introspection"]
```

Gateway giúp tập trung bước kiểm tra token, nhưng **không tự thay thế phân quyền ở service**.

Hai cách triển khai phổ biến:

1. **Mỗi RS tự introspect:** từng API gọi AS và cache riêng. Ưu điểm: chính sách sát với endpoint và ít lệ thuộc vào một gateway. Nhược điểm: nhiều thành phần phải quản lý credential, TTL và tải.
2. **Gateway introspect rồi chuyển ngữ cảnh đã xác minh:** service chỉ tin dữ liệu xác thực do gateway đáng tin cậy gửi qua kênh đã được bảo vệ (mTLS/service mesh, header bị client ghi đè được loại bỏ, assertion nội bộ ký số nếu phù hợp). Service vẫn phải kiểm tra scope và quyền dữ liệu.

**Không tin `X-User-ID` hoặc `X-Scopes` do client trực tiếp gửi**, kể cả header đó có tên giống metadata gateway. Nếu service có thể bị gọi bypass gateway, cần chặn đường truy cập đó hoặc tự kiểm chứng đầy đủ. Scope, audience và hiệu lực metadata phải gắn với ngữ cảnh service đang xử lý.

### Endpoint dùng JWT thay cho opaque token

Nếu API được cấu hình chấp nhận JWT access token theo profile đáng tin, nó cần xác minh chữ ký, thuật toán được phép, issuer, audience, `exp`, `nbf` và những claims bắt buộc khác. JWT không tự nhiên thay thế kiểm tra object-level policy.

Một RS hỗ trợ opaque token **không nên thử parse mọi token như JWT rồi tin vào claim**. Định dạng token, issuer và phương thức xác minh phải được cấu hình và ràng buộc, tránh **token confusion** giữa nhiều loại credential.

## 15. Endpoint có hình thức không hoàn toàn giống REST

Các quy tắc trên vẫn áp dụng khi tài nguyên đi qua những hình thức khác:

- **GraphQL:** một endpoint `POST /graphql` có thể chứa nhiều field/mutation. Không thể chỉ gắn một scope chung cho toàn bộ GraphQL endpoint; cần phân quyền theo resolver, field, object và tenant.
- **gRPC:** policy nên ánh xạ theo service/method, không chỉ HTTP path. Interceptor xác minh token trước khi handler chạy; streaming cần định nghĩa lúc nào kiểm lại quyền.
- **WebSocket:** xác thực handshake không tự đảm bảo mọi message về sau đều được phép. Cần chính sách cho từng message/action, quyền tenant và cách xử lý khi token hết hạn hoặc bị thu hồi trong phiên.
- **Batch API:** một request có thể chứa nhiều đối tượng. Phải kiểm tra quyền từng đối tượng hoặc lọc tập kết quả an toàn; không chỉ kiểm tra bản ghi đầu tiên.
- **File download / presigned URL:** access token có thể được dùng ở endpoint tạo URL, nhưng URL ký riêng có vòng đời và giới hạn độc lập. Không phát URL quá rộng chỉ vì bearer token active.
- **Job bất đồng bộ:** kiểm tra quyền tại thời điểm tạo job và định nghĩa rõ có cần kiểm lại khi worker thực thi về sau hay không; ngăn việc dùng quyền đã thu hồi cho tác vụ kéo dài.

Nếu endpoint phát ra dữ liệu cho nhiều tenant, mọi truy vấn con và stream cần giữ ràng buộc quyền trong suốt vòng đời xử lý.

## 16. Kiểm thử bảo mật endpoint

Các test quan trọng nên bao phủ cả **token validation**, **route authorization** và **object-level policy**. Một ma trận ví dụ:

| Trường hợp | Kỳ vọng |
| --- | --- |
| Không gửi access token đến `GET /v1/orders/123` | `401` |
| Gửi token opaque ngẫu nhiên không tồn tại | AS `active:false`; RS `401` |
| Gửi token hết hạn hoặc đã revoke | RS từ chối |
| AS trả `active:true` nhưng thiếu `aud` theo contract bắt buộc | RS từ chối |
| Token `aud=billing-api` gọi Orders API | RS từ chối |
| Token chỉ có `orders:read` gọi `PATCH` | `403` |
| Token có `orders:readonly` nhưng thiếu `orders:read` | Không được nhầm quyền đọc |
| Token đúng `orders:read`, user A gọi đơn hàng của user B | `403` hoặc `404` theo policy |
| Token đúng scope, user A gọi tenant B | Từ chối |
| Token active, scope và quyền đối tượng đủ | API trả đúng dữ liệu đã được phép |
| Request có hai header bearer token mâu thuẫn | Từ chối |
| Introspection trả HTTP `200` + `active:false` | Từ chối, không coi 200 là active |
| Introspection trả `active:"true"` dạng chuỗi | Coi response không hợp lệ, không cho qua |
| Introspection timeout và không có cache còn hạn | Không cấp quyền; trả lỗi tạm thời |
| Introspection timeout và cache còn hạn trong policy | Chỉ được dùng cache trong TTL cho phép |
| AS revoke token ngay sau cache active | Hành vi phải nằm trong giới hạn trễ thu hồi đã thiết kế |
| Endpoint `DELETE` mới chưa được gắn policy | Default deny, không mặc định public |
| Client gửi `X-User-ID: admin` | Không được nâng quyền |
| Bypass Gateway bằng gọi trực tiếp service | Service vẫn bảo vệ tài nguyên hoặc hạ tầng chặn truy cập |

Kiểm thử cần bao gồm cả HTTP method lạ, route alias, trailing slash, phiên bản API mới, lỗi parse header và đồng thời nhiều request cùng token. Đối với endpoint có side effect, xác minh rằng **không có thay đổi dữ liệu khi bị từ chối**.

### Kiểm tra bằng ví dụ dạng Given–When–Then

```gherkin
Feature: Bảo vệ Orders API bằng opaque access token

  Scenario: Token hợp lệ nhưng không sở hữu đơn hàng
    Given introspection trả active=true, aud=orders-api, scope=orders:read
    And chủ thể đã xác minh là user-123
    And đơn hàng 456 thuộc về user-456
    When GET /v1/orders/456 được gọi
    Then API từ chối theo chính sách object-level
    And API không trả dữ liệu riêng tư của đơn hàng 456

  Scenario: Không thể liên hệ Authorization Server
    Given cache introspection không có bản ghi còn hạn
    And introspection endpoint bị timeout
    When GET /v1/orders/123 được gọi với bearer token
    Then API không cấp quyền truy cập
    And API trả lỗi tạm thời theo contract
```

`gherkin` trên minh họa ý tưởng test. Cách dựng mock AS/RS phụ thuộc framework của dự án.

## 17. Giám sát endpoint mà không rò rỉ token

Các chỉ số RS nên theo dõi:

- Phân bố mã HTTP `401`, `403`, `404`, `503` theo endpoint/method.
- Tỷ lệ introspection trả `active:true`, `active:false`, timeout, `5xx` và lỗi protocol.
- Tỷ lệ cache hit/miss và TTL hiệu quả; số cache entry bị invalidate khi revoke.
- Độ trễ `p50/p95/p99` của introspection, policy evaluation và toàn bộ API request.
- Tỷ lệ từ chối do audience, thiếu scope, sai tenant, không sở hữu tài nguyên.
- Retry rate, circuit breaker state, concurrent introspection và số request bị rate limit.
- Thời gian từ sự kiện thu hồi tại AS đến khi RS ngừng chấp nhận token trong các môi trường/instance khác nhau.

Không ghi token gốc hoặc client secret trong log, span, metric label hay lỗi trả về cho caller. Dùng request ID, định danh policy và fingerprint/HMAC một chiều an toàn nếu thực sự cần tương quan sự cố. Giới hạn cardinality của metric để tránh bùng nổ bộ nhớ.

Audit có thể cần ghi **quyết định cho phép/từ chối, chủ thể và hành động** theo chính sách bảo vệ dữ liệu; không tự ghi mọi trường của token hoặc nội dung tài nguyên nhạy cảm.

## 18. Tình huống thực tế: Bảo vệ Orders API nhiều tenant

Giả sử:

- Orders API chấp nhận audience `orders-api`.
- Endpoint `GET /v1/orders/{id}` cần `orders:read`.
- `PATCH /v1/orders/{id}` cần `orders:write`.
- User `alice` thuộc `tenant-A`, sở hữu đơn `order-123`.
- User `bob` thuộc `tenant-B`, sở hữu đơn `order-456`.

AS đã cấp opaque token cho Alice với metadata tin cậy:

```json
{
  "active": true,
  "sub": "alice",
  "client_id": "orders-web",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1893456000
}
```

**Diễn biến:**

1. Alice gửi `GET /v1/orders/order-123`. RS introspect token, xác minh `active:true`, audience đúng, scope `orders:read`. Policy xác nhận Alice thuộc tenant A và sở hữu đơn này; RS trả dữ liệu được phép.
2. Alice gửi `PATCH /v1/orders/order-123`. Token **thiếu `orders:write`**, vì vậy RS trả `403` trước khi cập nhật.
3. Alice đổi URL thành `GET /v1/orders/order-456`. Token vẫn active nhưng đơn 456 thuộc tenant B; RS phải từ chối theo policy tenant/owner.
4. Alice dùng cùng token gọi Billing API. Billing API từ chối vì audience `orders-api` không phù hợp.
5. AS thu hồi token sau khi phát hiện nó bị lộ. Nếu RS đang cache `active:true` trong TTL 10 giây, phản hồi thu hồi có thể bị trễ cho tới khi cache hết hạn hoặc được invalidate.
6. Khi cache đã hết hạn và introspection trả `active:false`, RS trả `401`. Nếu AS bị timeout và không có cache hợp lệ, RS trả lỗi tạm thời, không thực hiện thao tác.
7. Một developer thêm endpoint `POST /v1/orders/bulk-delete` mà quên khai báo policy. Cơ chế **default deny** phải chặn endpoint mới cho tới khi có scope và object-level rule cụ thể.

Tình huống cho thấy **token hợp lệ, scope đúng và quyền trên một đối tượng là những điều kiện độc lập**. Chỉ khi tất cả điều kiện cần được đáp ứng, endpoint mới được phép xử lý dữ liệu.

## 19. Checklist triển khai endpoint an toàn

| Câu hỏi kiểm tra | Kết quả mong đợi |
| --- | --- |
| Có danh sách tất cả route + method với trạng thái public/protected? | Route chưa phân loại không tự công khai |
| Bearer token được nhận từ kênh bảo mật và parse đúng? | Không chấp nhận token lặp/mâu thuẫn, không ghi token vào URL/log |
| Endpoint introspection có cố định và tin cậy? | RS tự xác thực với AS qua TLS, không dùng URL client gửi |
| Có kiểm tra `active` như boolean và lỗi protocol? | `active:false` khác timeout, 5xx và JSON sai |
| Audience có khớp chính xác RS hiện tại? | Token của API khác bị từ chối |
| Scope có được đối chiếu theo token riêng biệt? | Không nhầm `orders:read` và `orders:readonly` |
| Có kiểm tra user/client/tenant và quyền từng bản ghi? | Không có IDOR/BOLA, không rò rỉ dữ liệu chéo tenant |
| Có áp dụng policy trước side effect? | Mọi thay đổi dữ liệu trái phép bị ngăn |
| Cache có TTL giới hạn bởi `exp` và chính sách? | Thu hồi có giới hạn trễ xác định |
| Khi AS không khả dụng, RS có fail closed? | Không có quyền truy cập nếu thiếu bằng chứng còn hạn |
| Gateway/service có trust boundary rõ? | Header nội bộ không bị client giả mạo |
| Có kiểm thử thiếu/sai token, audience, scope, object, outage? | Các trường hợp từ chối đã được kiểm chứng |
| Có theo dõi audit, metric mà không lộ credential? | Điều tra được sự cố mà không tiết lộ bearer token |

### Câu hỏi tự kiểm tra

1. Vì sao `active: true` chưa đủ để cho phép `DELETE /v1/orders/123`?
2. RS phải làm gì khi một access token có scope đúng nhưng audience dành cho API khác?
3. Scope `orders:read` có thể thay thế kiểm tra đơn hàng thuộc người dùng/tenant nào không?
4. Vì sao nên gắn policy vào cả HTTP method và route?
5. Khi introspection trả HTTP `200` cùng `active:false`, RS nên trả gì cho client?
6. Khi AS timeout và cache introspection đã hết hạn, vì sao RS không được mặc định cho phép?
7. Cache introspection 15 giây ảnh hưởng thế nào tới thời điểm việc thu hồi token được RS nhận biết?
8. Vì sao backend service không thể tin trực tiếp header `X-User-ID` do client gửi?
9. Trong GraphQL hoặc batch API, tại sao kiểm tra một lần ở endpoint tổng quát chưa đủ?
10. Làm sao kiểm thử rằng endpoint bị từ chối **không thực hiện side effect**?

## 20. Ghi nhớ

**Bảo vệ endpoint bằng opaque token** là quy trình kết hợp **xác minh token qua AS**, **kiểm tra audience và scope tại Resource Server**, và **kiểm tra quyền theo chủ thể, thao tác, bản ghi, tenant và chính sách nghiệp vụ**. API cần phân loại route rõ ràng, mặc định từ chối những route chưa có chính sách, trả HTTP error phù hợp và không tiết lộ credential.

Trong kiến trúc có introspection, **caching và khả năng chịu lỗi là một phần của thiết kế bảo mật**: cache phải có TTL giới hạn, thu hồi có độ trễ có thể đo, và không thể xác minh token thì không được tự mở quyền. Các nguyên tắc này giúp RS bảo vệ đúng tài nguyên, ngay cả khi AS tạm thời không sẵn sàng.

### Tài liệu chuẩn tham khảo

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): vai trò Resource Server và authorization trong OAuth 2.0.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): nhận bearer token, `WWW-Authenticate` và các lỗi tại API.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): kiểm tra `active` và lấy metadata tin cậy từ AS.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): thu hồi access/refresh token và quan hệ với trạng thái.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): ràng buộc access token với resource/audience.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): phân biệt xác minh JWT access token với opaque token.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): các khuyến nghị bảo mật và giới hạn token.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): sender-constrained access token qua mTLS.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): token ràng buộc người gửi với DPoP.
