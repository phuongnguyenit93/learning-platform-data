# Token dùng sai audience: nhận diện, từ chối và phòng ngừa

Một OAuth 2.0 **access token có thể hợp lệ nhưng không hợp lệ đối với API đang nhận nó**. Đó là vấn đề **token dùng sai audience**: token được Authorization Server (AS) cấp để truy cập **Resource Server A** nhưng lại được trình cho **Resource Server B**. Nếu B chỉ kiểm tra “token còn hoạt động” mà bỏ qua resource đích, hệ thống có nguy cơ chấp nhận một bearer credential ngoài phạm vi ủy quyền ban đầu.

Trong module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**, ta quan tâm đặc biệt tới **opaque access token**: giá trị do client nắm không mang claim có thể đọc và xác minh trực tiếp. Resource Server (RS) thường gọi **token introspection (RFC 7662)** để lấy trạng thái và metadata từ AS. Để chặn token dùng sai audience, RS phải có **bằng chứng đáng tin cậy rằng token được cấp cho chính mình**, đồng thời kiểm tra scope, hạn, thu hồi và quyền trên tài nguyên. Với JWT access token, cùng vấn đề xuất hiện tại bước xác minh claim `aud`, dù kỹ thuật lấy metadata khác.

> **Quy tắc trọng tâm:** `active: true` không có nghĩa “dùng được tại mọi API”; `scope` phù hợp cũng không thể thay thế `audience`. Khi không có bằng chứng audience phù hợp, API được bảo vệ **không cấp quyền**.

## 1. Audience là ranh giới tài nguyên, không phải quyền hành động

Giả sử hệ thống có ba thành phần:

| Thành phần | Định danh | Chức năng |
| --- | --- | --- |
| OAuth client | `sales-portal` | Ứng dụng giao diện phục vụ nhân viên |
| Resource Server A | `orders-api` | Quản lý đơn hàng |
| Resource Server B | `billing-api` | Quản lý hóa đơn |

AS cấp token **T-orders** cho `sales-portal` với metadata nội bộ:

```json
{
  "client_id": "sales-portal",
  "sub": "user-123",
  "aud": "orders-api",
  "scope": "orders.read",
  "exp": 1999999999
}
```

Đây là **metadata minh họa phía AS**, **không phải nội dung mà client đọc được từ opaque token**. Nếu client dùng T-orders để gọi `GET /v1/orders/42`, RS `orders-api` có thể xem xét yêu cầu sau khi xác minh token và quyền. Nếu client đem T-orders tới `billing-api`, B phải **từ chối**, cho dù token chưa hết hạn và chữ `read` xuất hiện trong tên scope.

| Điều kiện | Câu hỏi cần giải đáp | Ví dụ |
| --- | --- | --- |
| **Active/validity** | Token còn được AS công nhận không? | `active: true` |
| **Audience** | Token dành cho chính Resource Server này không? | `aud=orders-api` |
| **Scope** | Token được cấp quyền làm loại thao tác gì? | `orders.read` |
| **Subject/client** | Token biểu diễn chủ thể và client nào? | `sub=user-123`, `client_id=sales-portal` |
| **Authorization nghiệp vụ** | Chủ thể có quyền trên đơn hàng/tenant cụ thể không? | Người dùng được phép xem đơn `42` |

Đặc biệt, **`client_id` không phải audience**. Token do AS cấp *cho client* `sales-portal` không mặc nhiên dùng được ở mọi API mà client đó tích hợp. Trong OpenID Connect, **ID token** thường có audience là OIDC client; đó không phải lý do để API nhận ID token như access token.

## 2. “Sai audience” xảy ra ở đâu trong luồng OAuth 2.0?

Một tình huống sai đích phổ biến:

```mermaid
sequenceDiagram
    autonumber
    participant C as sales-portal
    participant AS as Authorization Server
    participant O as orders-api
    participant B as billing-api
    C->>AS: Xin access token cho orders-api
    AS-->>C: Opaque token T-orders
    C->>O: GET /orders/42, Bearer T-orders
    O->>AS: Introspect T-orders (caller=orders-api)
    AS-->>O: active=true, aud=orders-api, scope=orders.read
    O->>O: Audience đúng, kiểm tra scope/quyền
    O-->>C: Kết quả theo chính sách
    C->>B: GET /invoices/77, Bearer T-orders (SAI ĐÍCH)
    B->>AS: Introspect T-orders (caller=billing-api)
    AS-->>B: active=false hoặc metadata bị giới hạn
    B-->>C: 401, không cho sử dụng token sai audience
```

Sơ đồ có hai cách AS có thể xử lý phía billing:

- Nếu AS **giới hạn introspection theo resource đang gọi**, AS có thể trả `{"active": false}` cho token không dành cho B, không tiết lộ dữ liệu của A.
- Nếu AS **trả metadata audience đáng tin cậy** theo hợp đồng được phép công bố, B có thể thấy `active: true`, `aud=orders-api` và phải **tự phát hiện sự không khớp**.

Hai mô hình đều có thể đáp ứng mục tiêu bảo vệ nếu triển khai đúng. **Không được giả định mọi AS luôn trả `aud`**: trong RFC 7662, `active` là trường cốt lõi và nhiều metadata khác, gồm `aud`, là tùy chọn. AS và RS cần hợp đồng nhất quán để B không bao giờ coi việc introspection trả HTTP 200 là bằng chứng token dành cho B.

## 3. Nguồn gốc lỗi: những con đường đưa token tới sai API

| Tình huống | Vì sao xảy ra | Hệ quả nếu RS không kiểm audience |
| --- | --- | --- |
| **Client chọn nhầm token** | Ứng dụng giữ nhiều access token và gửi T-orders tới billing | Dùng lại credential ngoài phạm vi được cấp |
| **Chuyển tiếp token qua microservice** | Service A tự gắn bearer token của client vào request sang B | B nhận token chỉ dành cho A |
| **Gateway xác minh chưa đủ** | Gateway kiểm `active` nhưng không kiểm resource đích | Backend B tin nhầm kết quả “đã xác thực” |
| **Scope trùng tên giữa các API** | A và B cùng có scope `read` hoặc `data.read` | Scope bị dùng như bằng chứng resource |
| **Nhiều môi trường** | Token staging được gửi tới API production | Vượt ranh giới môi trường nếu issuer/audience không tách |
| **Sai cấu hình expected audience** | RS lấy audience kỳ vọng từ HTTP `Host`/URL do caller điều khiển | Kẻ tấn công ảnh hưởng điều kiện so khớp |
| **Cache dùng chung sai ngữ cảnh** | Kết quả introspection của A bị tái sử dụng cho B | B dùng một quyết định vốn chỉ hợp lệ ở A |
| **Nhầm access token với ID token** | API tin JWT có `aud=client_id` là token truy cập API | Token-type confusion |

Lỗi có thể là **bug tích hợp** hoặc **hành vi cố ý nhằm thay thế token** (*token substitution*). RS không nên phụ thuộc vào ý định của client: kiểm tra audience là yêu cầu tại **bên nhận**.

## 4. Hợp đồng giữa Authorization Server và Resource Server

Để nhận biết token sai audience, AS và RS cần thống nhất cách biểu diễn **resource đích**:

| Nội dung hợp đồng | Câu hỏi kỹ thuật cần trả lời |
| --- | --- |
| **Audience identifier** | `orders-api`, URI `https://orders.example.test/` hay một ID đã đăng ký khác? |
| **Issuer/AS tin cậy** | API chấp nhận token từ những AS nào và qua endpoint nào? |
| **Phản hồi introspection** | AS có trả `aud` dạng chuỗi/mảng không, hay lọc token sai resource thành `active: false`? |
| **Quyền của introspection caller** | RS phải dùng danh tính nào để AS xác định resource mà nó đại diện? |
| **Token nhiều audience** | Được hỗ trợ không? Nếu có, scope và chính sách cho từng API là gì? |
| **Môi trường/phiên bản** | Staging, production, phiên bản API và alias được tách hoặc liên kết thế nào? |
| **Thu hồi/cache** | Mức trễ thu hồi chấp nhận, TTL cache và cơ chế invalidation là gì? |

Khi dùng URI làm audience, **không tự làm mờ định danh** bằng phép so khớp hostname suffix, bỏ path hoặc xóa dấu slash cuối tùy tiện. Ví dụ:

```text
Expected: https://orders.example.test/
Received: https://orders.example.test.attacker.test/
```

Hai giá trị trên **không bằng nhau**. Tương tự, `orders-api` không tự tương đương `orders-api-v2` hay `orders-api-staging`. Nếu cần alias, phải có **mapping rõ ràng trong cấu hình tin cậy**, không tự suy ra từ chuỗi client cung cấp.

## 5. AS quyết định audience khi phát hành token

Trong OAuth 2.0, client có thể yêu cầu scope; với **Resource Indicators (RFC 8707)**, client có thể dùng tham số `resource` để nêu resource đích **nếu AS hỗ trợ**. Nhưng `resource` là **đề nghị**, còn audience được cấp là **kết quả chính sách của AS**.

Ví dụ request Client Credentials (credential chỉ là placeholder):

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <client-credential-placeholder>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=orders.read&resource=https%3A%2F%2Forders.example.test%2F
```

AS phải kiểm tra:

1. Client được xác thực hợp lệ, có quyền dùng grant này.
2. Resource URI nhận diện được, thuộc tập AS hỗ trợ và client được phép yêu cầu.
3. Scope `orders.read` tương ứng với resource và được cấp theo chính sách của client/grant.
4. Audience thực tế sẽ dùng trong token được ánh xạ chuẩn, ví dụ `orders-api`.
5. Thời hạn và ràng buộc của token phù hợp rủi ro; opaque token được sinh ngẫu nhiên và metadata được lưu bền vững.

AS **không được cấp audience tùy ý** chỉ vì request chứa URI. Nếu client muốn token cho một resource không được phép, AS phải từ chối theo chính sách/lỗi giao thức phù hợp, chẳng hạn `invalid_target` khi áp dụng RFC 8707.

Một token response thành công có thể là:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "opq_demo_TOrders7",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "orders.read"
}
```

Token trong ví dụ không phải credential thật. OAuth 2.0 token response **không bắt buộc có trường `aud`**; AS vẫn phải ràng buộc audience ở metadata nội bộ hoặc biểu diễn token. Client không được kết luận “không có `aud` trong response thì token dùng được ở mọi API”.

## 6. Opaque token không thể được client “sửa audience”

Một opaque bearer token đúng nghĩa là giá trị bí mật được sinh an toàn, không được client chỉnh sửa để đổi quyền. Ví dụ bản ghi AS:

```json
{
  "lookup_key": "hmac_fingerprint_example",
  "client_id": "sales-portal",
  "subject": "user-123",
  "audiences": ["orders-api"],
  "scopes": ["orders.read"],
  "expires_at": "2026-12-05T10:15:00Z",
  "revoked_at": null,
  "state": "active"
}
```

Đây là **bản ghi nội bộ**, không phải payload decode được từ token. `lookup_key` có thể là fingerprint/HMAC để AS tra token mà không lưu bearer secret thô; các trường `audiences` và `scopes` không nằm trong chuỗi raw.

| Client thử làm gì? | Kết quả bảo mật |
| --- | --- |
| Thay vài ký tự của T-orders cho giống `billing` | Không thay đổi quyền; thông thường AS không nhận ra token mới |
| Gửi `X-Audience: billing-api` | Chỉ là header do client tự khai, **không thay metadata được cấp** |
| Thêm `scope=invoices.read` vào query/body API | Không làm token có scope mới |
| Gửi token T-orders tới billing-api | Billing phải từ chối khi không có bằng chứng audience phù hợp |
| Xin access token mới cho billing-api qua grant hợp lệ | AS có thể cấp token mới **nếu có quyền** |

Không để client, gateway không đáng tin hoặc backend phụ thuộc vào HTTP request body để **ghi đè audience đã được AS cấp**. Khi cần đổi resource, phải có quyết định cấp quyền mới từ AS hoặc cơ chế được ủy quyền.

## 7. Quy trình kiểm tra audience tại Resource Server

Với opaque token, RS thường:

```mermaid
flowchart TD
    A["Nhận HTTPS request + Bearer access token"] --> B{"Credential đúng cú pháp và được hỗ trợ?"}
    B -- "Không" --> X["Từ chối request"]
    B -- "Có" --> C["Introspection đã xác thực / cache tin cậy còn TTL"]
    C --> D{"Xác minh được trạng thái token?"}
    D -- "AS unavailable, không có cache" --> U["Không cấp quyền; lỗi phụ thuộc"]
    D -- "active=false" --> E["401 invalid_token"]
    D -- "active=true" --> F{"Có bằng chứng audience phù hợp?"}
    F -- "Không" --> E
    F -- "Có" --> G{"Scope cần thiết có đủ?"}
    G -- "Không" --> H["403 insufficient_scope"]
    G -- "Có" --> I{"Chủ thể có quyền trên tài nguyên/tenant?"}
    I -- "Không" --> J["403 hoặc 404 theo chính sách"]
    I -- "Có" --> K["Xử lý request"]
```

**Trình tự và ranh giới tin cậy:**

1. Trích **một** bearer credential theo quy tắc HTTP đã chấp nhận; không nhận token từ nhiều nguồn mơ hồ.
2. Lấy kết quả introspection từ **đúng AS tin cậy**, xác thực kênh và danh tính RS, hoặc dùng cache đã xác minh còn hạn.
3. Kiểm tra `active: true` (Boolean thật), hạn, ràng buộc sender/token type nếu hệ thống áp dụng.
4. Kiểm tra audience **tại RS đang xử lý request**, bằng expected audience lấy từ **cấu hình phía máy chủ**, không từ `Host`, header tự khai, query string hoặc request body.
5. Đọc `scope` đáng tin cậy và kiểm tra theo method/route/operation, rồi kiểm tra ownership/tenant/quyền nghiệp vụ.
6. Trả lỗi đúng bản chất, không tiết lộ raw token hoặc audience của token thuộc resource khác.

Nếu gateway thực hiện kiểm tra thay backend, phải bảo vệ **trust boundary**: backend không được cho phép client gọi trực tiếp mà vượt gateway; các header khẳng định đã xác minh identity/scope/audience phải được gateway ghi đè và truyền qua kênh đã xác thực. Service tự nhận Bearer token trực tiếp vẫn cần kiểm tra audience.

## 8. Khi introspection trả `active: true` nhưng audience khác

Ví dụ client gửi:

```http
GET /v1/invoices/77 HTTP/1.1
Host: billing.example.test
Authorization: Bearer opq_demo_TOrders7
```

RS `billing-api` có thể introspect:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <rs-credential-placeholder>
Content-Type: application/x-www-form-urlencoded

token=opq_demo_TOrders7&token_type_hint=access_token
```

Đây chỉ là mẫu cú pháp; AS phải xác thực bên gọi và không cho RS bất kỳ dò token của bên khác. Nếu AS trả metadata theo hợp đồng cho B:

```json
{
  "active": true,
  "aud": "orders-api",
  "scope": "orders.read",
  "client_id": "sales-portal",
  "exp": 1999999999
}
```

B phải từ chối vì expected audience là `billing-api`. Không có bước “scope gần giống nhau nên chấp nhận”; `orders.read` cũng không cho phép đọc hóa đơn. Nếu AS áp dụng lọc theo caller và chỉ trả:

```json
{"active": false}
```

B cũng từ chối, **không cần biết audience thực tế**. RFC 7662 cho phép AS hạn chế thông tin introspection theo quyền caller; response `active: false` không phải cơ chế để kẻ khác dò lý do token không hoạt động.

**Quan trọng:** HTTP `200` từ introspection endpoint chỉ là status của request introspection được xử lý; nó không có nghĩa access token đang hợp lệ cho API này. RS cần kiểm tra **nội dung phản hồi** và ngữ cảnh resource.

## 9. Kiểm audience kiểu chuỗi/mảng: mã mẫu có giới hạn rõ

Trong metadata được cung cấp qua introspection, `aud` có thể là **một chuỗi** hoặc **danh sách chuỗi**. Nếu RS có hợp đồng yêu cầu audience, các giá trị thiếu, rỗng, sai kiểu hoặc không khớp phải bị từ chối.

Mã Python dưới đây mô tả riêng phép kiểm tra audience khi metadata **đã đến từ AS được xác thực**:

```python
from typing import Any


def normalize_audience_claim(value: Any) -> frozenset[str] | None:
    """Chỉ chuyển kiểu JSON hợp lệ thành tập audience; không đổi chuỗi."""
    if isinstance(value, str):
        return frozenset({value}) if value else None

    if isinstance(value, list):
        if not value or any(not isinstance(x, str) or not x for x in value):
            return None
        return frozenset(value)

    return None


def audience_matches_verified_metadata(
    metadata: dict[str, Any],
    expected_audience: str,
) -> bool:
    # metadata phải đến từ adapter introspection được bảo vệ.
    if metadata.get("active") is not True:
        return False
    if not isinstance(expected_audience, str) or not expected_audience:
        return False

    audiences = normalize_audience_claim(metadata.get("aud"))
    if audiences is None:
        return False
    return expected_audience in audiences


orders_token = {
    "active": True,
    "aud": "orders-api",
    "scope": "orders.read",
}

assert audience_matches_verified_metadata(orders_token, "orders-api")
assert not audience_matches_verified_metadata(orders_token, "billing-api")
assert not audience_matches_verified_metadata(
    {"active": True, "scope": "orders.read"}, "orders-api"
)
```

Hàm không xác thực token và **không tự cho phép truy cập**: nó chưa kiểm tra `exp`, issuer, cache TTL, scope, chủ thể, tenant, credential binding hoặc quyền đối tượng. Trong triển khai thật, metadata phải đến từ adapter tin cậy và được kiểm tra schema; `expected_audience` là **cấu hình hằng tin cậy** của RS, không phải tham số do client quyết định.

**Không dùng** so khớp chuỗi con:

```python
# SAI: "orders-api" in "orders-api-staging" cho True.
if expected_audience in metadata["aud"]:
    allow_request()
```

Trường `aud` dạng chuỗi phải được so sánh **nguyên giá trị**, còn dạng mảng phải so khớp **từng phần tử**. Việc URL-normalization hay case-folding chỉ được chấp nhận khi có quy tắc ánh xạ đáng tin cậy đã được AS/RS thiết kế trước.

## 10. Đừng đánh đồng sai audience với thiếu scope

| Tình huống ở `orders-api` | Active? | Audience | Scope | Kết quả |
| --- | --- | --- | --- | --- |
| T-orders có `orders.read` | Có | Đúng | Đủ | Tiếp tục xét quyền tài nguyên |
| Token dành cho `billing-api`, có `orders.read` | Có | **Sai** | Có thể “đủ” theo tên | **Từ chối token sai audience** |
| T-orders chỉ có `orders.write`, request GET | Có | Đúng | **Thiếu `orders.read`** | `403 insufficient_scope` theo policy |
| T-orders bị revoked | Không | Có thể đúng | Có thể còn giá trị cũ | `401 invalid_token` |
| T-orders có scope đúng nhưng user không thuộc tenant | Có | Đúng | Đủ | Từ chối ở lớp authorization nghiệp vụ |

**Audience** bảo vệ *đích sử dụng token*. **Scope** giới hạn *hành động được cấp*. **Kiểm tra quyền đối tượng** xác định *người dùng/client có được thao tác trên bản ghi cụ thể*. Bỏ qua bất kỳ lớp nào đều có thể làm rộng quyền truy cập.

Quy tắc kiểm tra theo HTTP method/route phải tường minh. Ví dụ `GET /orders/42` cần `orders.read`, `POST /orders` cần `orders.write`; OAuth không mặc định `orders.write` bao hàm `orders.read`. Khi RS có cả JWT và opaque token, **policy audience/scope/quyền phải nhất quán**, chỉ khác cách lấy và xác minh metadata.

## 11. Dùng token sai audience trong chuỗi microservice

Một anti-pattern phổ biến: gateway nhận token dành cho `orders-api`, `orders-api` cần gọi `billing-api` nên chuyển tiếp **nguyên bearer token** của client.

```text
Client --[T-orders, aud=orders-api]--> orders-api
orders-api --[T-orders, aud=orders-api]--> billing-api   # SAI ĐÍCH
```

Không phải vì cả hai service đều thuộc cùng tổ chức mà token mặc nhiên được chia sẻ. Bất kỳ service nào nhận bearer token còn hạn đều có thể phát lại token ở những audience được cấp; việc chuyển tiếp không kiểm soát làm tăng khả năng lộ credential.

### Hướng xử lý: xin token mới đúng audience

Nếu AS hỗ trợ **OAuth 2.0 Token Exchange (RFC 8693)** và chính sách cho phép, `orders-api` có thể yêu cầu token mới dành cho `billing-api`. AS phải xác thực bên thực hiện exchange, kiểm tra ngữ cảnh ủy quyền, token nguồn, quyền chuyển tiếp và **resource đích**.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant A as orders-api
    participant AS as Authorization Server
    participant B as billing-api
    C->>A: Bearer T-orders (aud=orders-api)
    A->>A: Xác minh token và quyền ban đầu
    A->>AS: Token exchange đã xác thực, xin aud=billing-api
    AS->>AS: Kiểm tra delegation, client, grant, scope, resource
    AS-->>A: T-billing mới, aud=billing-api
    A->>B: Bearer T-billing
    B->>AS: Introspect T-billing (khi dùng opaque token)
    AS-->>B: active=true, aud=billing-api, scope phù hợp
    B->>B: Kiểm tra scope và quyền hóa đơn
    B-->>A: Kết quả
    A-->>C: Kết quả được phép
```

Token exchange **không tự động được phép**; AS có thể từ chối nếu chuỗi ủy quyền không cho phép A thay mặt client gọi B. Phương án khác là client/backend xin các token audience hẹp riêng, hoặc sử dụng credential của chính service phù hợp với chính sách. **Không đổi audience bằng cách chỉnh raw opaque token** hoặc tự đổi `aud` trong JWT rồi ký bằng khóa không có thẩm quyền.

## 12. Multi-audience token: ngoại lệ cần chủ đích

Một access token có thể được AS chủ động cấp cho nhiều RS khi hệ thống và profile token cho phép, ví dụ:

```json
{
  "active": true,
  "aud": ["orders-api", "reporting-api"],
  "scope": "orders.read reports.read"
}
```

Khi đó `orders-api` và `reporting-api` đều có thể **qua bước audience**, nhưng mỗi API vẫn phải kiểm tra scope mà mình hiểu và phân quyền trên dữ liệu. Token không được dùng ở `billing-api` nếu B không nằm trong tập audience.

Các đánh đổi:

- **Phạm vi tác động rộng hơn:** nếu bearer token lộ tại một resource, kẻ giữ token có thể thử trình ở resource khác cùng audience.
- **Scope có thể bị hiểu nhầm:** hai API không nhất thiết có cùng từ điển scope, nhất là scope chung tên như `read`.
- **Thu hồi chung:** khi một token dùng ở nhiều resource, việc thu hồi và cache invalidation cần nhất quán ở tất cả RS.
- **Ranh giới tin cậy:** không phát multi-audience token giữa các API có mức tin cậy khác nhau chỉ để giảm số lần xin token.

**Khuyến nghị kiến trúc:** cân nhắc **token audience hẹp, riêng cho từng RS** khi yêu cầu bảo vệ dữ liệu hoặc ranh giới dịch vụ khác nhau. Multi-audience chỉ nên dùng khi AS và mọi RS đã thống nhất chi tiết về scope, xác minh và rủi ro.

## 13. Sai audience với JWT: cùng mục tiêu, khác nơi xác minh

Với JWT access token, claim `aud` nằm trong token có cấu trúc. RS phải **xác minh chữ ký, issuer, thuật toán, loại token/profile và thời hạn** rồi mới tin `aud`. Việc decode payload base64url và đọc `aud` **không phải xác minh**.

| Khía cạnh | Opaque token | JWT access token |
| --- | --- | --- |
| Nguồn audience đáng tin | AS introspection/nguồn xác minh được bảo vệ | Claim `aud` sau khi xác minh chữ ký và điều kiện tin cậy |
| RS tự đọc audience từ raw token? | Thông thường không | Có thể đọc, nhưng chỉ tin sau xác minh |
| AS có thể báo thu hồi sau phát hành? | Có thể trả `active: false`; RS vẫn chịu giới hạn cache | Chữ ký hợp lệ không tự phản ánh thu hồi; cần cơ chế khác nếu muốn thu hồi sớm |
| Cách từ chối token sai audience | Không có bằng chứng token dành cho RS → từ chối | `aud` không khớp cấu hình RS → từ chối |
| Có thể bỏ qua scope/quyền bản ghi khi audience đúng? | Không | Không |

Đối với JWT access token theo **RFC 9068**, RS cần xác minh token theo profile được áp dụng và ngăn nhầm **ID token** hoặc JWT dành cho API khác. JWT có ba phần không tự chứng minh đó là access token hợp lệ; JWT ký thông thường cũng **không được mã hóa bí mật payload**.

## 14. Cache introspection có thể che khuất lỗi audience

RS có thể cache metadata introspection để giảm độ trễ, nhưng cache sai ngữ cảnh có thể khiến API chấp nhận nhầm token.

**Ví dụ sai:** `orders-api` đã introspect T-orders và ghi một entry “valid=true”. `billing-api` tra chung cache theo raw token rồi coi “valid=true” là đủ. Kết quả bị dùng lại **không có audience, issuer và quyền của RS**. Đây là lỗi thiết kế cache, không phải token đã tự đổi audience.

Thiết kế phù hợp:

1. Cache **metadata đáng tin cậy** chứ không chỉ Boolean `valid`, trừ khi cấu trúc cache được ràng buộc chặt với RS, issuer, audience, scope/policy thích hợp.
2. Cache key có thể sử dụng **token fingerprint/HMAC được bảo vệ**, cùng issuer và ngữ cảnh RS/caller theo chính sách. Không để raw bearer token trong log, metric label hoặc cache key dễ quan sát.
3. Nếu AS **lọc `active` theo danh tính introspection caller**, không được dùng kết quả của caller A để quyết định cho caller B.
4. RS luôn kiểm tra **expected audience từ cấu hình tin cậy** trên kết quả lấy từ cache; tiếp tục kiểm tra scope và quyền đối tượng.
5. TTL không vượt thời hạn sống token còn lại khi có `exp`, phải nằm trong giới hạn rủi ro thu hồi; invalidation chủ động nếu cần.
6. Không kéo dài cache đã hết TTL chỉ vì AS timeout, trừ ngoại lệ được đánh giá, phê duyệt và giới hạn rõ ràng.

### Timeline: thu hồi token không đồng nghĩa sửa audience

| Mốc giả định | Tại AS | Tại RS |
| --- | --- | --- |
| 09:00:00 | T-orders active, `aud=orders-api` | Orders introspect và cache 20 giây |
| 09:00:05 | AS thu hồi T-orders | Orders có thể chưa biết vì cache còn TTL |
| 09:00:10 | T-orders đã bị thu hồi | Orders có thể dùng cache cũ; **Billing vẫn phải từ chối vì audience** |
| 09:00:20 trở đi | T-orders inactive | Orders xác minh lại hoặc nhận invalidation để từ chối |

TTL 20 giây chỉ là ví dụ. **Khả năng dùng cache cũ không cấp thêm audience cho token**; ngay cả kết quả `active: true` còn trong TTL cũng phải qua kiểm tra audience tại API hiện tại.

## 15. Xử lý lỗi HTTP: phân biệt invalid token, thiếu scope và AS lỗi

Bearer Token Usage (**RFC 6750**) có các mã như `invalid_request`, `invalid_token`, `insufficient_scope`. Khi access token **không dành cho API hiện tại**, RS thường từ chối như token không hợp lệ trong ngữ cảnh RS này:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="billing-api", error="invalid_token"
```

Không nên công bố `aud=orders-api` của token sai đích cho bất kỳ caller không được phép nào. Những trường hợp khác:

| Điều RS quan sát | Bản chất | Phản hồi thường gặp |
| --- | --- | --- |
| Thiếu bearer token | Chưa có credential | `401` với Bearer challenge |
| Token sai audience hoặc thiếu bằng chứng audience bắt buộc | Token không hợp lệ **đối với RS này** | `401 invalid_token` |
| Token được AS xác định `active: false` | Token không còn được công nhận | `401 invalid_token` |
| Token active, đúng audience nhưng thiếu scope | Thiếu quyền thao tác | `403 insufficient_scope` |
| Audience/scope đúng nhưng không có quyền với tenant/record | Phân quyền nghiệp vụ từ chối | `403` hoặc `404` theo policy |
| AS timeout/5xx, không có cache hợp lệ | **Chưa xác minh được** | Không cấp quyền; có thể `503 Service Unavailable` |

Ví dụ thiếu scope tại đúng RS:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders.write"
```

**Đừng nhầm AS không phản hồi với `active: false`.** Khi AS lỗi, RS chưa có kết quả xác minh mới, không được tự tạo `active: true` hoặc mặc định cho phép. Rate limit, timeout, retry có giới hạn và circuit breaker giúp chống quá tải introspection; availability luôn phải được cân bằng với yêu cầu bảo vệ token.

## 16. Kiểm thử token sai audience trong thực tế

Giả định `orders-api` chỉ chấp nhận audience `orders-api`, `billing-api` chỉ chấp nhận `billing-api`. Kết quả bên dưới là kỳ vọng của **chính sách API được mô tả**, không phải mọi hệ thống OAuth đều dùng cùng một HTTP status trong mọi tình huống.

| Kiểm thử | Kỳ vọng |
| --- | --- |
| T-orders (`aud=orders-api`) gọi Orders, có scope/quyền | Qua bước audience, tiếp tục kiểm tra và có thể trả `200` |
| T-orders gọi Billing | **Từ chối sai audience**, không để scope vượt ranh giới |
| T-billing gọi Orders | **Từ chối sai audience** |
| `aud=orders-api-staging` gọi Orders production | Từ chối nếu audience không có trong cấu hình production |
| `aud="orders-api-test"` khi RS mong `orders-api` | Từ chối, không dùng substring |
| `aud="https://orders.example.test.attacker.test/"` khi mong URI thật | Từ chối, không dùng suffix hostname |
| `aud` bị thiếu nhưng RS yêu cầu field | Từ chối; không coi thiếu audience là mọi API |
| `aud=[]` hoặc `aud=""` | Từ chối metadata không đủ |
| `aud=[123,"orders-api"]` | Từ chối dữ liệu sai kiểu |
| `aud=["orders-api","reporting-api"]` | Chỉ qua bước audience tại những RS có tên và hỗ trợ multi-audience |
| `active=false`, `aud=orders-api` | Từ chối vì token không hoạt động |
| Audience đúng nhưng scope thiếu | `403 insufficient_scope` |
| Audience và scope đúng nhưng tenant không được phép | Từ chối do authorization nghiệp vụ |
| Billing introspect token dành Orders nhưng AS trả `active=false` theo quyền caller | Billing từ chối, không yêu cầu biết audience thật |
| Introspection timeout và không có cache còn TTL | Không cấp quyền, có thể trả `503` |
| Metadata cache từ issuer/caller khác được đưa vào Billing | Không dùng kết quả sai ranh giới tin cậy |
| Gateway bảo vệ nhưng backend nhận được request trực tiếp | Test bảo đảm không có đường bypass kiểm audience |
| Có token raw trong URL/log/trace do debug lỗi sai audience | Redaction/test bảo mật phải phát hiện |

### Một kịch bản kiểm thử xuyên tầng

1. AS cấp opaque access token cho `orders-api`, scope `orders.read`, TTL 15 phút.
2. Client gọi `orders-api`; RS introspect và xác minh audience rồi mới thực hiện policy dữ liệu.
3. Client hoặc một service chuyển tiếp token sang `billing-api`; B phải từ chối, dù `orders-api` đã từng chấp nhận token.
4. Điều chỉnh gateway, thử cả đường gọi B trực tiếp và qua gateway để bảo đảm không bypass audience.
5. Thử khi introspection được cache, khi token bị thu hồi và khi AS không sẵn sàng; kết quả **không được trở thành cho phép mặc định**.
6. Dùng correlation ID và event audit để biết lý do từ chối, nhưng **không ghi raw bearer credential**.

## 17. Checklist kiến trúc phòng ngừa sai audience

- AS có danh sách resource được đăng ký và **không cấp audience bất kỳ do client đề xuất** mà chưa kiểm tra grant/client/chính sách.
- Client và SDK có cơ chế **chọn access token theo resource** thay vì lưu một “global token” dùng cho mọi API.
- Mỗi RS có **expected audience tin cậy**, không lấy trực tiếp từ HTTP `Host`, URL hay trường request do client kiểm soát.
- Với opaque token, RS lấy dữ liệu qua introspection được xác thực/ủy quyền hoặc cache đáng tin cậy; hiểu rõ khi nào AS lọc `active: false` theo caller.
- Nếu AS trả `aud`, RS kiểm tra **đúng kiểu và so khớp nguyên giá trị**; nếu không trả, phải có ràng buộc resource tương đương theo hợp đồng đã xác minh.
- RS kiểm tra **active, audience, scope, hạn và quyền trên tài nguyên** như các điều kiện riêng biệt.
- Mọi gateway, service và đường vào trực tiếp đều có ranh giới xác thực/phân quyền được bảo vệ.
- Khi service A cần gọi B, dùng credential đúng audience B hoặc **token exchange được AS cho phép**, không chuyển tiếp bừa bearer token của A.
- Multi-audience token chỉ dùng khi có lý do thiết kế và đánh giá rủi ro, scope, thu hồi, cache ở mọi RS.
- Cache introspection phân biệt issuer và caller/resource theo chính sách, có TTL, invalidation và bảo vệ bearer secret.
- API trả lỗi đúng: sai audience thường `401 invalid_token`; thiếu scope tại đúng RS `403 insufficient_scope`; AS unavailable không có cache hợp lệ không cấp quyền.
- Negative tests bao gồm token sai API, sai môi trường, nhầm ID token/JWT, cache chéo RS, missing `aud`, sai scope, thu hồi và timeout.

### Câu hỏi tự kiểm tra

1. Vì sao một opaque token có `active: true` vẫn có thể bị `billing-api` từ chối?
2. `client_id=sales-portal` có chứng minh token được dùng tại `orders-api` hay `billing-api` không?
3. Khi AS không công bố `aud` trong introspection, RS cần thỏa thuận điều gì để không mặc định cho phép?
4. Vì sao so khớp substring `orders-api` trong `orders-api-staging` là nguy hiểm?
5. Một backend có thể chuyển tiếp nguyên token của client dành cho A sang B không? Hướng xử lý nào an toàn hơn?
6. Lỗi sai audience khác `insufficient_scope` như thế nào?
7. Introspection cache có thể làm phát sinh lỗi cross-resource token confusion theo cách nào?
8. Khi AS timeout, RS có thể dựa vào việc token “có vẻ đúng format” để cho phép không?

**Ghi nhớ:** **token dùng sai audience là token được trình tới Resource Server ngoài phạm vi được cấp**, kể cả khi token còn hoạt động và có scope. Với opaque token, AS quyết định và lưu audience; RS dùng introspection đáng tin cậy hoặc cơ chế ràng buộc resource tương đương để xác minh. Kiểm tra audience phải được thực hiện tại ranh giới của từng API, độc lập với scope và quyền dữ liệu. Thiết kế token audience hẹp, token exchange có kiểm soát, cache đúng ngữ cảnh và fail-closed khi thiếu bằng chứng sẽ giảm rủi ro token bị dùng sai đích.

**Tài liệu chuẩn tham khảo:** RFC 6749 (OAuth 2.0 Authorization Framework); RFC 6750 (OAuth 2.0 Bearer Token Usage); RFC 7662 (OAuth 2.0 Token Introspection); RFC 8707 (Resource Indicators for OAuth 2.0); RFC 8693 (OAuth 2.0 Token Exchange); RFC 7519 (JSON Web Token); RFC 9068 (JWT Profile for OAuth 2.0 Access Tokens); RFC 7009 (OAuth 2.0 Token Revocation); RFC 9700 (OAuth 2.0 Security Best Current Practice).
