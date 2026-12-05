# Vai trò Resource Server trong OAuth 2.0

**Resource Server (RS)** là thành phần sở hữu hoặc cung cấp **tài nguyên được bảo vệ** trong OAuth 2.0. Khi một client gọi API bằng access token, RS là nơi quyết định yêu cầu đó có được đi tiếp đến dữ liệu hoặc thao tác nghiệp vụ hay không. Ví dụ, `Orders API` là Resource Server bảo vệ đơn hàng; `Documents API` bảo vệ tài liệu; `Payments API` bảo vệ các thao tác thanh toán.

Trong module `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`, trọng tâm là **opaque access token**: một token mà RS không thể tự rút ra metadata đáng tin cậy chỉ bằng cách đọc chuỗi token. RS thường xác minh token với **Authorization Server (AS)** bằng *token introspection*, sau đó tự thực thi quy tắc `scope`, `audience`, thời hạn và **quyền trên từng tài nguyên**. Thiết kế RS còn phải xử lý thu hồi token, cache kết quả xác minh và sự cố kết nối với AS.

Bài thuộc chương **Resource Server**, với câu hỏi trung tâm: **Resource Server chịu trách nhiệm chính xác ở bước nào, tin ai, từ chối khi nào và bảo vệ dữ liệu như thế nào?**

## 1. Resource Server trong bốn vai trò OAuth 2.0

OAuth 2.0 phân biệt các vai trò:

| Vai trò | Trách nhiệm | Ví dụ trong ứng dụng bán hàng |
|---|---|---|
| **Resource Owner** | Chủ thể có quyền cấp phép truy cập tài nguyên; thường là người dùng | Người sở hữu các đơn hàng |
| **Client** | Ứng dụng xin access token và gọi tài nguyên được bảo vệ | Ứng dụng web/mobile bán hàng |
| **Authorization Server (AS)** | Thực hiện quy trình ủy quyền phù hợp, phát hành token và quản lý trạng thái token | `https://auth.example.com` |
| **Resource Server (RS)** | Cung cấp API/tài nguyên và thực thi kiểm tra token cùng quyền truy cập | `https://api.example.com/orders` |

Một hệ thống có thể triển khai AS và RS trong cùng sản phẩm hoặc trên các máy chủ khác nhau. **Vai trò logic vẫn khác nhau:** AS là bên cấp và xác nhận trạng thái access token; RS là bên phải bảo vệ tài nguyên mà token được mang đến.

### Luồng từ cấp token đến truy cập tài nguyên

```mermaid
sequenceDiagram
    autonumber
    actor U as Resource Owner
    participant C as OAuth Client
    participant AS as Authorization Server
    participant RS as Resource Server (Orders API)
    U->>C: Yêu cầu xem đơn hàng
    C->>AS: Thực hiện luồng OAuth thích hợp
    AS-->>C: Opaque access token
    C->>RS: GET /orders/ord-42 + Bearer token
    RS->>AS: Introspection nếu chưa có kết quả cache còn hạn
    AS-->>RS: active, scope, aud, sub, exp... theo chính sách
    RS->>RS: Xác minh token và quyền trên ord-42
    RS-->>C: 200, 401, 403 hoặc lỗi thích hợp
```

Sơ đồ mô tả tình huống có resource owner tương tác. Với **client credentials grant**, client có thể là một dịch vụ máy–máy, không có người dùng tương tác; RS sẽ thực thi quyền của client/principal phù hợp, không mặc định phải có `sub` chỉ một người dùng cuối.

> **Không đánh đồng đăng nhập và quyền gọi API.** Việc client đã đăng nhập hoặc đã nhận token từ AS chưa chứng minh nó được phép thực hiện mọi hành động trên mọi đối tượng tại RS.

## 2. Ba trách nhiệm không thể bỏ qua của Resource Server

Về mặt bảo mật, RS là **điểm thực thi chính sách truy cập** (*Policy Enforcement Point*) cho tài nguyên của nó. Ba tầng kiểm tra cần tách biệt:

1. **Xác minh access token:** Có một bằng chứng đáng tin cậy rằng token đang hoạt động, đến từ AS được chấp nhận và đáp ứng điều kiện sử dụng?
2. **Kiểm tra phạm vi quyền:** Token dành cho RS này (`audience`) và có `scope` tương ứng với thao tác hiện tại không?
3. **Phân quyền theo tài nguyên cụ thể:** Chủ thể hoặc client có quyền đọc, sửa, xóa bản ghi đang được yêu cầu không?

Một request có thể vượt qua tầng 1 nhưng bị từ chối ở tầng 2 hoặc 3. Ví dụ, token còn hiệu lực và có `orders:read` vẫn không cho người dùng A xem đơn hàng riêng của người dùng B.

```mermaid
flowchart TD
    A["Client gửi request và access token"] --> B{"Token được xác minh hợp lệ?"}
    B -- Không --> X["Từ chối token / xử lý lỗi xác minh"]
    B -- Có --> C{"Đúng audience, đủ scope?"}
    C -- Không --> Y["Từ chối vì không đủ điều kiện"]
    C -- Có --> D{"Được phép trên tài nguyên cụ thể?"}
    D -- Không --> Z["Từ chối theo chính sách nghiệp vụ"]
    D -- Có --> E["Thực hiện thao tác và trả dữ liệu được phép"]
```

**AS không thay RS quyết định quyền trên từng đơn hàng** nếu AS không có toàn bộ dữ liệu và chính sách nghiệp vụ đó. Ngược lại, RS không nên tự suy đoán trạng thái token chỉ từ một chuỗi opaque không thể kiểm tra được.

## 3. Những phần việc cụ thể của RS trong một request

Một RS thường được tổ chức thành các khối trách nhiệm:

| Khối | Công việc | Ví dụ |
|---|---|---|
| **HTTP entry point** | Nhận request, xác định endpoint cần bảo vệ, đọc token đúng cơ chế | `GET /orders/ord-42` với `Authorization: Bearer ...` |
| **Token verifier** | Xác minh opaque token qua introspection hoặc kết quả cache còn hiệu lực | Đọc `active`, `aud`, `scope`, `exp` từ AS tin cậy |
| **Principal resolver** | Chuyển metadata đã xác minh thành danh tính/ngữ cảnh tin cậy | `sub = user-123`, `client_id = storefront` |
| **Authorization policy** | So khớp scope, audience, tenant và quyền nghiệp vụ | `orders:read`, `tenant-7`, ownership |
| **Business service/data layer** | Chỉ xử lý khi quyền đã đạt; tránh lọt dữ liệu qua truy vấn và response | Truy vấn đơn hàng thuộc tenant được phép |
| **Security observability** | Ghi nhận lỗi, độ trễ, audit và sự kiện truy cập mà không lộ token | `request_id`, `policy_result`, `introspection_latency` |

Các thành phần có thể nằm cùng ứng dụng, ở middleware hoặc gateway. Điều quan trọng là **đủ kiểm tra xảy ra trước khi dữ liệu nhạy cảm được trả**, và không có tuyến phụ bỏ qua chúng.

### Nhận access token đúng cách

Với bearer token theo RFC 6750, RS thường đọc từ header:

```http
GET /orders/ord-42 HTTP/1.1
Host: api.example.com
Authorization: Bearer opq_Q7x92pL5cU...
Accept: application/json
```

RS phải xử lý trường hợp header thiếu, không đúng cú pháp, nhiều nguồn token mâu thuẫn hoặc scheme không được hỗ trợ. Tránh truyền bearer token qua query string vì URL dễ đi vào history, log, analytics hoặc referrer. **Luôn sử dụng TLS** để bảo vệ token trên đường truyền.

Không lấy identity, scope hoặc vai trò từ header do client tự dựng như `X-User-Id` hay `X-Role` để bỏ qua bước xác minh. Nếu gateway đã xác minh và truyền identity xuống backend, RS cần **mô hình tin cậy giữa gateway và backend**: đường truyền có xác thực, header đầu vào được làm sạch, không cho client đi thẳng vào backend và chính sách ủy quyền có thể kiểm chứng.

## 4. Vì sao opaque token làm vai trò xác minh của RS rõ hơn?

Một opaque access token có thể trông như:

```text
opq_Q7x92pL5cU0vR3sM...
```

RS **không thể tin rằng chuỗi này tự chứng minh** chủ thể, thời hạn, audience hay scope. Metadata được AS quản lý hoặc xác minh bằng cơ chế có thẩm quyền. Một cách phổ biến là **RFC 7662 — OAuth 2.0 Token Introspection**.

RS gọi introspection endpoint đã cấu hình của AS:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <credentials-cua-resource-server>
Content-Type: application/x-www-form-urlencoded

token=opq_Q7x92pL5cU0vR3sM...&token_type_hint=access_token
```

Đây là ví dụ. Hệ thống có thể xác thực RS bằng HTTP Basic, mTLS, private-key JWT hoặc cơ chế được AS hỗ trợ. **RS cần được xác thực và có quyền introspect**; endpoint không nên cho bất kỳ ai có chuỗi token tra cứu metadata nhạy cảm. `token_type_hint` là gợi ý loại token, không quyết định hiệu lực.

Một response minh họa:

```json
{
  "active": true,
  "client_id": "storefront-web",
  "sub": "user-123",
  "scope": "orders:read orders:write",
  "aud": "https://api.example.com/orders",
  "iss": "https://auth.example.com",
  "exp": 1924992000,
  "token_type": "Bearer"
}
```

Theo RFC 7662, **`active` là trường cốt lõi**; những trường metadata còn lại là tùy chọn và phụ thuộc hợp đồng AS–RS. `exp` trong ví dụ là Unix timestamp tính theo giây. RS phải biết **trường nào cần thiết cho chính sách của mình** và phải từ chối khi không có bằng chứng đáng tin cậy tương ứng.

Nếu AS xác định token không hoạt động hoặc không được công bố trong ngữ cảnh kiểm tra, response có thể là:

```json
{
  "active": false
}
```

RS không cần suy đoán nguyên nhân chi tiết (không tồn tại, hết hạn, bị thu hồi, bị giới hạn quyền kiểm tra) để quyết định: `active: false` có nghĩa **không được sử dụng token đó để truy cập tài nguyên**.

### HTTP 200 không có nghĩa token hợp lệ

| Kết quả introspection | Diễn giải | RS phải làm gì? |
|---|---|---|
| HTTP 200, `"active": true` | AS xác nhận token đang hoạt động theo ngữ cảnh | Kiểm tra thêm audience, scope, thời gian, quyền nghiệp vụ |
| HTTP 200, `"active": false` | AS không xác nhận token đang hoạt động | Từ chối token |
| HTTP 200, thiếu `active` hoặc `"active": "true"` | Response không phù hợp schema mong đợi | Không cấp quyền; xử lý lỗi xác minh |
| HTTP 401/403 **từ AS** | RS không được xác thực/cấp quyền introspection | Không cấp quyền; báo lỗi phụ thuộc/cấu hình |
| Timeout, HTTP 5xx, lỗi TLS tới AS | Không lấy được quyết định mới tin cậy | Dùng cache còn hạn nếu chính sách cho phép; nếu không thì fail closed |

**Lỗi xác minh khác kết quả token không hoạt động.** Đặc biệt, không chuyển `timeout` thành `active: true` để giữ uptime và cũng không lưu lỗi 5xx vào cache như một kết quả token bị thu hồi.

## 5. Vai trò của scope, audience và principal ở RS

Ba khái niệm sau trả lời ba câu hỏi khác nhau:

| Thuộc tính | Câu hỏi | Hệ quả tại Resource Server |
|---|---|---|
| **`aud` (audience)** | Token được cấp để dùng **ở đâu**? | Chỉ chấp nhận token dành cho API/resource được bảo vệ |
| **`scope`** | Token được cấp **phạm vi thao tác nào**? | Endpoint yêu cầu scope thích hợp |
| **`sub` / `client_id`** | Quyền đang liên quan đến **chủ thể hoặc client nào**? | Xác định principal để áp dụng chính sách dữ liệu |

Ví dụ AS cấp token với:

```json
{
  "active": true,
  "sub": "user-123",
  "client_id": "storefront-web",
  "scope": "orders:read",
  "aud": "https://api.example.com/orders"
}
```

Đối với `GET /orders/ord-42`, RS cần kiểm tra:

- `active` đúng kiểu boolean `true`;
- audience bao gồm Orders API; token chỉ dành cho Billing API không được dùng ở đây;
- danh sách scope có **đúng** `orders:read`;
- `user-123` được phép xem `ord-42`, chẳng hạn thuộc cùng tenant và có quyền sở hữu.

Nếu user gọi `DELETE /orders/ord-42`, RS có thể yêu cầu scope riêng như `orders:delete`. `orders:read` không đủ và không tự bao hàm thao tác xóa.

**Scope không phải quyền truy cập mọi bản ghi.** Scope mô tả phạm vi quyền truy cập được ủy quyền, còn chính sách theo bản ghi cần kiểm tra trong bối cảnh nghiệp vụ. Trong SaaS nhiều tenant, việc có `orders:read` và cùng AS phát hành cũng không cho phép đọc đơn hàng tenant khác.

### Trường metadata thiếu hoặc không nhất quán

AS có thể không trả `aud` hay `sub` trong một số triển khai. RS không được ngầm mặc định chúng có giá trị cho phép. Nếu chính sách bảo mật yêu cầu ràng buộc audience, hợp đồng AS–RS phải cung cấp bằng chứng tương đương và đáng tin cậy; nếu không, **từ chối** là lựa chọn an toàn.

Với client credentials grant, một token có thể đại diện cho ứng dụng và `client_id`, không có người dùng cuối. RS cần phân biệt quyền máy–máy với quyền dựa trên người dùng, thay vì tạo một “user” không có căn cứ.

## 6. Phân quyền theo tài nguyên: phần việc riêng của Resource Server

Hãy xét hệ thống bán hàng phục vụ nhiều cửa hàng. Đơn hàng có dữ liệu:

```json
{
  "id": "ord-42",
  "tenant_id": "tenant-7",
  "owner_user_id": "user-123",
  "total": 450000
}
```

Một request mang token đang hoạt động với `orders:read` vẫn cần đối chiếu `tenant_id` và `owner_user_id`, hoặc các quyền quản trị được định nghĩa rõ. Nếu RS chỉ kiểm tra scope, kẻ tấn công có thể thay `ord-42` thành ID của đơn hàng khác và khai thác lỗi **Broken Object Level Authorization (BOLA/IDOR)**.

Một cách áp dụng chính sách:

```text
may_read_order(principal, order):
    if principal.tenant_id != order.tenant_id:
        return false

    if principal.user_id == order.owner_user_id:
        return true

    if principal.has_business_role("orders_support") and
       principal.role_allows_reading_this_order(order):
        return true

    return false
```

Các giá trị `principal.tenant_id` và role chỉ được lấy từ **nguồn đáng tin cậy**: metadata đã xác minh hoặc cơ sở dữ liệu quyền của RS. Không lấy tenant hay role do client tự khai trong body/header để quyết định.

Ở tầng truy cập dữ liệu, nên **giới hạn query theo tenant/principal khi khả thi** và tiếp tục kiểm tra quyền theo đối tượng. Cách làm này giảm nguy cơ truy vấn quá rộng rồi vô tình trả kết quả chưa lọc, nhưng không thay thế chính sách ứng dụng.

### Quyết định quyền có thể thay đổi trong khi token còn hoạt động

Nhân viên có thể chuyển bộ phận, mất quyền hỗ trợ khách hàng hoặc bị tách khỏi một tenant trước khi token hết hạn. Token vẫn có thể `active: true` và giữ `orders:read`, trong khi quyền đọc đơn hàng cụ thể đã đổi. Vì thế **cache kết quả introspection** không đồng nghĩa **cache kết quả phân quyền nghiệp vụ**; hai loại cache có nguồn, TTL và quy trình invalidation khác nhau.

## 7. Pipeline xử lý mẫu ở một Resource Server

Pseudocode sau minh họa việc **từ chối mặc định** và tách trách nhiệm. Đây không phải một implementation đầy đủ cho framework cụ thể.

```text
GET /orders/{order_id}:

    token = parse_authorization_bearer(request)
    if token missing or malformed:
        return 401 with Bearer challenge

    try:
        state = find_valid_introspection_cache(
            token, trusted_issuer, tenant_context, resource_context
        )
        if state missing:
            state = introspect_via_trusted_as(token)
            cache_according_to_policy(state)
    except IntrospectionUnavailable:
        return 503 (service unavailable, no protected data)

    if state.active is not boolean true:
        return 401 (invalid_token)

    if not issuer_and_tenant_are_trusted(state):
        return 401 (invalid_token)

    if not audience_matches_current_api(state.aud):
        return 401 (invalid_token)

    if not required_time_constraints_hold(state):
        return 401 (invalid_token)

    scopes = parse_exact_scope_set(state.scope)
    if "orders:read" not in scopes:
        return 403 (insufficient_scope)

    principal = resolve_principal_from_trusted_metadata(state)
    order = load_order_scoped_to_allowed_tenant(order_id, principal)

    if order missing or not may_read_order(principal, order):
        return 403 or 404 (according to resource disclosure policy)

    return 200 (authorized order representation)
```

Trong thực tế, **thứ tự đọc dữ liệu**, thông tin lỗi và cách xử lý tenant cần tránh rò rỉ sự tồn tại của bản ghi. Một số API dùng 404 thay cho 403 đối với tài nguyên ngoài phạm vi xem. Cần áp dụng nhất quán theo chính sách sản phẩm.

### Mapping lỗi dễ kiểm thử

| Tình huống | Phản hồi API thường phù hợp | Lý do |
|---|---|---|
| Thiếu access token ở endpoint bắt buộc | **401 Unauthorized** | Chưa có bearer credential hợp lệ |
| Token không hợp lệ, hết hạn, `active: false` | **401 Unauthorized** | Không thể dùng token |
| Token hợp lệ nhưng thiếu scope | **403 Forbidden** | Không đủ phạm vi thao tác; có thể dùng `insufficient_scope` |
| Token hợp lệ nhưng không có quyền đối với đơn hàng | **403** hoặc **404** theo chính sách | Không cấp quyền hoặc không tiết lộ đối tượng |
| AS lỗi, cache miss/hết hạn | **503 Service Unavailable** hoặc lỗi dịch vụ phù hợp | Không có kết quả xác minh mới; không cấp quyền |

Theo RFC 6750, RS có thể trả header **`WWW-Authenticate: Bearer`** với thông tin lỗi thích hợp. Ví dụ thiếu scope:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope", scope="orders:read"
Content-Type: application/json

{"error":"insufficient_scope"}
```

**Tránh lộ raw token**, nội dung secret introspection, dữ liệu người dùng hay chi tiết kho token trong thông báo lỗi.

## 8. RS làm gì khi token bị thu hồi hoặc hết hạn?

**Hết hạn** là khi token không còn sử dụng được sau một thời điểm. **Thu hồi** là việc AS kết thúc hiệu lực token sớm, ví dụ khi thiết bị mất, client bị vô hiệu hoặc quyền phiên cần chấm dứt khẩn cấp.

RS cần được thiết kế để **thấy trạng thái mới**. Khi introspection cho token bị thu hồi trả `active: false`, RS từ chối token. Nhưng nếu RS đã cache `active: true`, nó có thể chưa biết sự thay đổi cho tới khi cache hết hạn hoặc bị vô hiệu hóa chủ động.

Giả sử:

```text
10:00:00  RS introspect -> active: true; cache 30 giây
10:00:08  AS thu hồi access token
10:00:20  RS có thể dùng kết quả cache còn hạn
10:00:30  Cache hết hạn
10:00:31  RS introspect lại -> active: false -> từ chối
```

Trong ví dụ, độ trễ phát hiện thu hồi có thể khoảng **23 giây** sau thao tác ở AS, chưa tính đồng bộ trạng thái giữa các node AS. Câu nói “opaque token có thể thu hồi ngay” chỉ đúng ở **nguồn trạng thái**; RS sẽ thực thi thu hồi theo cơ chế **xác minh và cache** đã thiết kế.

### Quy tắc cache cho RS

1. **TTL ngắn và có giới hạn:** nếu `exp` được AS trả và đáng tin cậy, không cache kết quả `active: true` quá hạn token. Một công thức minh họa là `TTL = max(0, min(TTL_policy, exp - now))`, với sai lệch đồng hồ được xử lý theo chính sách.
2. **Khóa cache theo ngữ cảnh:** AS/issuer, tenant, RS/audience và điều kiện ảnh hưởng kết quả kiểm tra phải được phân biệt. Một token được kiểm tra ở Orders API không tự động dùng cùng kết quả cho Billing API.
3. **Không đưa token vào log:** có thể dùng HMAC/fingerprint được bảo vệ làm cache key; bảo vệ cả dữ liệu metadata trong cache.
4. **Tách response âm và lỗi:** `active: false` có thể được cache ngắn theo chính sách; timeout, HTTP 5xx và sai credential RS–AS không phải kết quả âm.
5. **Xóa cache khi thu hồi nếu cần:** sự kiện invalidation đáng tin cậy có thể rút ngắn độ trễ, nhưng phải tính mất sự kiện, replication và xử lý concurrent requests.
6. **Không tái sử dụng quyết định nghiệp vụ tùy tiện:** quyền đọc đơn hàng có thể thay đổi độc lập với token.

Nếu AS trả chỉ thị HTTP cache như `Cache-Control: no-store`, RS phải thiết kế cách sử dụng caching tuân thủ hợp đồng và chính sách HTTP, không tự bỏ qua chỉ để tăng cache hit.

## 9. Khả năng chịu lỗi: Resource Server không được đoán token hợp lệ

Opaque token thường yêu cầu RS truy vấn AS nếu chưa có kết quả introspection còn hạn. Đây là điểm đánh đổi vận hành với JWT access token xác minh cục bộ. Khi AS bị mất kết nối, RS cần biết hành vi đã được chấp thuận:

```mermaid
flowchart TD
    A["Request dùng opaque token"] --> B{"Có kết quả introspection cache còn hạn?"}
    B -- Có --> C["Dùng metadata đã xác minh"]
    B -- Không --> D["Gọi AS qua TLS với timeout"]
    D --> E{"Kết quả?"}
    E -- "active: true" --> C
    E -- "active: false" --> F["Từ chối token"]
    E -- "timeout / 5xx / lỗi xác thực" --> G["Không cho phép; trả lỗi dịch vụ"]
    C --> H["Kiểm tra audience, scope, tenant và quyền tài nguyên"]
    H --> I["Cho phép hoặc từ chối theo chính sách"]
```

**Fail closed** nghĩa là **không cấp quyền khi không có bằng chứng xác minh còn hiệu lực**. Hành vi này không yêu cầu mọi sự cố AS phải biến thành HTTP 401: token không hợp lệ và hệ thống đang không thể xác minh là hai tình huống khác nhau.

RS có thể tăng khả năng chịu lỗi bằng:

- **Timeout** theo ngân sách độ trễ request, retry có giới hạn và backoff.
- **Circuit breaker**, giới hạn số request introspection đồng thời và kết nối dùng chung.
- **Rate limiting** các request mang token rác nhằm bảo vệ AS khỏi bị quá tải.
- **Nhiều instance AS / tuyến kết nối dự phòng** và giám sát các lớp mạng, DNS, TLS, credential.
- **Cache có TTL theo rủi ro nghiệp vụ**, nhận biết rõ giới hạn thu hồi.

Sử dụng cache **quá TTL** khi AS mất kết nối là một quyết định chấp nhận trạng thái cũ có rủi ro, cần được quy định và giới hạn riêng; không bật ngầm ở API nhạy cảm. Nếu yêu cầu hệ thống là xác minh token hoàn toàn offline, nên đánh giá JWT cục bộ và chấp nhận hoặc giải quyết riêng bài toán thu hồi sớm.

## 10. Ranh giới trách nhiệm với gateway, AS và các microservice

RS thường không hoạt động một mình. Trong hệ thống phân tán:

```mermaid
flowchart LR
    C["OAuth Client"] --> G["API Gateway"]
    G --> O["Orders API (RS)"]
    G --> B["Billing API (RS)"]
    O --> A["Authorization Server"]
    B --> A
    O --> DB[("Orders data")]
    B --> BD[("Billing data")]
```

**Gateway** có thể kiểm tra bearer token và chặn request sớm. Nhưng RS hoặc policy service **vẫn cần đủ thông tin đáng tin cậy** để kiểm tra tenant, quyền trên từng record và điều kiện nghiệp vụ. Nếu backend dựa vào identity header do gateway gắn, phải chống client giả mạo header, bảo đảm chỉ gateway có thể gọi backend qua kênh xác thực và xác định rõ ai chịu trách nhiệm tái kiểm tra.

**Authorization Server** cấp token, cung cấp introspection và quản lý trạng thái token. RS không nên đưa logic cấp token, mật khẩu hoặc refresh token vào endpoint nghiệp vụ nếu kiến trúc không yêu cầu. Refresh token thường dùng giữa client và AS để nhận access token mới; RS thường xử lý access token.

**Downstream service:** nếu Orders API gọi Billing API, không mặc định chuyển tiếp token của client sang Billing API. Token có thể chỉ có audience Orders API. Cần một cơ chế ủy quyền phù hợp như access token dành riêng cho Billing API hoặc **OAuth 2.0 Token Exchange** khi hệ thống hỗ trợ và thiết kế đúng.

### Khác biệt với JWT access token

| Câu hỏi | Opaque token + introspection | JWT access token + xác minh cục bộ |
|---|---|---|
| RS biết hiệu lực token bằng cách nào? | Hỏi AS/dịch vụ xác minh tin cậy hoặc dùng cache còn hạn | Xác minh chữ ký và claim bằng khóa/chính sách tin cậy; có thể bổ sung tra trạng thái |
| RS phụ thuộc AS khi xử lý request? | Thường có khi cache miss | Có thể không cần round trip nếu khóa/chính sách đã sẵn sàng |
| Thu hồi sớm? | AS có thể trả `active: false` khi RS kiểm tra lại | Chữ ký hợp lệ không tự phản ánh thu hồi; cần giải pháp thêm |
| RS có phải kiểm tra audience, scope, ACL? | **Có** | **Có** |
| Rủi ro bearer token bị lộ? | Vẫn có nếu token còn hoạt động | Vẫn có nếu token còn hoạt động |

JWT payload đọc được **không có nghĩa đã xác minh**: RS cần kiểm tra chữ ký, thuật toán, issuer, audience, thời gian, khóa phù hợp và profile áp dụng trước khi tin claim. Ngược lại, opaque khó đọc **không tự chống đánh cắp hoặc phát lại**. Có thể cân nhắc sender-constrained access token (mTLS-bound/DPoP) nếu yêu cầu giảm khả năng dùng token bị đánh cắp và các thành phần đều hỗ trợ.

## 11. Tình huống hoàn chỉnh: API tài liệu nhiều tenant

Hệ thống SaaS lưu tài liệu cho các tổ chức. AS cấp opaque access token cho `Documents API`:

```json
{
  "active": true,
  "client_id": "workspace-web",
  "sub": "user-789",
  "scope": "documents:read",
  "aud": "https://api.example.com/documents",
  "exp": 1924992000
}
```

RS nhận yêu cầu:

```http
GET /documents/doc-155 HTTP/1.1
Host: api.example.com
Authorization: Bearer opq_jP7w3Lz0c...
```

Từ dữ liệu nghiệp vụ, `doc-155` thuộc `tenant-9`. RS tra cứu quyền của `user-789` trong tenant và trên tài liệu:

| Điều kiện | Ví dụ | Quyết định |
|---|---|---|
| `active` | `true` | Tiếp tục kiểm tra |
| Audience | `https://api.example.com/documents` | Đúng RS |
| Scope | `documents:read` | Đủ để thử đọc |
| Tenant | Principal thuộc `tenant-9`? | Nếu không, từ chối |
| Quyền trên `doc-155` | Là chủ, thành viên được chia sẻ hoặc vai trò được phép? | Nếu không, từ chối |
| Thời hạn/cache | Token còn hạn, kết quả introspection còn hiệu lực? | Nếu không, xác minh lại hoặc từ chối |

Đối với `GET /documents/doc-155`, nếu mọi điều kiện đạt, RS trả tài liệu. Nếu principal thuộc một tenant khác, RS từ chối dù `active: true` và `documents:read`.

Một thời gian sau, quản trị viên thu hồi token. Từ góc nhìn RS, **yêu cầu tiếp theo sau khi cache hết hạn hoặc nhận invalidation** phải nhận `active: false` và không được cấp quyền. Nếu AS bị lỗi khi RS chưa có cache hợp lệ, RS không cung cấp tài liệu chỉ vì request trước đó thành công.

### Những thông tin RS nên ghi nhận

Để kiểm tra sự cố và audit, RS có thể ghi: `request_id`, endpoint, kết quả policy, loại lỗi, RS/tenant (nếu an toàn), thời gian introspection và cache hit. **Không lưu nguyên bearer token, credential RS–AS, nội dung nhạy cảm của introspection response hay dữ liệu tài liệu trong log bảo mật**. Nếu cần đối chiếu token giữa các hệ thống, dùng fingerprint được tạo an toàn và kiểm soát quyền xem.

## 12. Checklist bảo vệ Resource Server

Khi thiết kế, review hoặc vận hành một RS nhận opaque access token, có thể kiểm tra:

- [ ] Các endpoint bảo vệ tài nguyên đều có cơ chế yêu cầu và kiểm tra access token; không dùng **ID token** hoặc **refresh token** thay thế.
- [ ] Token đi qua TLS, được lấy đúng cách, không rơi vào URL hoặc log.
- [ ] Introspection sử dụng endpoint AS tin cậy, với xác thực/ủy quyền RS và thông tin bí mật được bảo vệ.
- [ ] `active` được kiểm tra đúng kiểu boolean; `active: false`, lỗi giao thức và lỗi hạ tầng không bị biến thành quyền truy cập.
- [ ] RS xác minh issuer/tenant và audience đúng API; không dùng token được cấp cho RS khác.
- [ ] Các endpoint yêu cầu scope cụ thể, so khớp chính xác; không tin scope, role, subject do client tự khai.
- [ ] Chính sách **BOLA/IDOR** được xử lý: kiểm tra quyền trên bản ghi, tenant, ownership và thao tác nghiệp vụ.
- [ ] Cache introspection có TTL và khóa đúng ngữ cảnh, không vượt hạn token; giới hạn phát hiện thu hồi được đo rõ.
- [ ] Có chính sách fail closed với cache miss khi AS lỗi; timeout, retry, circuit breaker và rate limit hợp lý.
- [ ] Gateway, backend và downstream service có ranh giới tin cậy rõ ràng; không chuyển tiếp token đến sai audience.
- [ ] Audit/metrics ghi nhận sự kiện đủ phục vụ vận hành mà không làm lộ token hoặc dữ liệu riêng tư.

## 13. Các bài kiểm thử xác nhận vai trò RS

| Trường hợp kiểm thử | Kết quả mong đợi |
|---|---|
| Thiếu token ở endpoint bắt buộc | 401, không trả dữ liệu |
| `active: false` | 401, không thực hiện nghiệp vụ |
| `active: true` nhưng audience dành cho API khác | Từ chối |
| `active: true` nhưng thiếu scope endpoint | 403 với hành vi `insufficient_scope` phù hợp |
| Scope đủ nhưng tài nguyên thuộc tenant khác | Từ chối theo chính sách nghiệp vụ |
| Chỉ thay ID tài liệu sang đối tượng người dùng khác | Không rò dữ liệu BOLA/IDOR |
| AS trả thiếu `active` hoặc chuỗi `"true"` | Không cấp quyền; xử lý response sai schema |
| AS timeout và cache miss/hết hạn | Fail closed, lỗi dịch vụ phù hợp |
| Cache dương còn hạn nhưng token bị thu hồi tại AS | Kiểm chứng cửa sổ chấp nhận cache theo TTL thực tế |
| Cache miss sau thu hồi | Từ chối khi AS trả `active: false` |
| Token được cấp cho tenant hoặc issuer khác | Từ chối và không dùng cache sai ngữ cảnh |
| Gateway chuyển header identity do client tự điền | Header giả mạo không được tin hoặc chuyển tiếp |
| Principal máy–máy không có user `sub` | Áp dụng chính sách client phù hợp, không suy đoán danh tính user |

Kiểm thử thu hồi cần xét **thời điểm cập nhật ở AS**, đồng bộ nhiều vùng và thời điểm hết TTL ở RS. Chỉ kiểm tra API introspection độc lập chưa chứng minh thời gian thu hồi trên toàn hệ thống.

## 14. Câu hỏi tự kiểm tra

**1. AS trả `active: true` nhưng `aud` chỉ cho Billing API; Orders API có được chấp nhận token không?**

Không. Token còn hoạt động chưa đủ; RS phải xác nhận token được cấp cho chính audience của mình.

**2. User có `documents:read` nhưng đang truy cập tài liệu của tenant khác. RS xử lý thế nào?**

Từ chối theo chính sách tài nguyên. Scope không chứng minh quyền đọc mọi tài liệu; phải kiểm tra tenant và ownership/ACL.

**3. Introspection timeout. RS có thể trả dữ liệu vì 2 phút trước token đã `active: true` không?**

Chỉ khi còn **cache được phép sử dụng theo TTL và ngữ cảnh** cùng các kiểm tra quyền khác. Nếu cache đã hết hạn hoặc không có, mặc định fail closed và trả lỗi dịch vụ phù hợp; trạng thái cũ không tự được gia hạn.

**4. Gateway đã xác minh access token. Backend Orders API có thể bỏ qua mọi kiểm tra quyền không?**

Không. Gateway có thể thực thi các kiểm tra chung, nhưng phải có cơ chế đáng tin cậy chuyển ngữ cảnh tới backend. Quyền truy cập từng đơn hàng vẫn phải được thực thi ở nơi đủ thông tin nghiệp vụ, hoặc bởi một policy service tương đương.

**5. JWT có chữ ký hợp lệ khác opaque token ở trách nhiệm phân quyền của RS như thế nào?**

Khác chủ yếu ở **cơ chế xác minh token**. Dù JWT hay opaque, RS vẫn cần kiểm tra issuer, audience, scope, thời hạn và quyền trên tài nguyên cụ thể. Chữ ký JWT không thay thế phân quyền nghiệp vụ.

## Ghi nhớ

**Resource Server là điểm bảo vệ tài nguyên trong OAuth 2.0.** Với opaque access token, RS thường xác minh token qua introspection của Authorization Server, rồi thực thi ranh giới audience, scope và quyền nghiệp vụ trên từng tài nguyên. Trạng thái `active: true` là bước đầu để đánh giá, **không phải giấy phép toàn quyền**. Cách xử lý cache, hết hạn, thu hồi và lỗi AS quyết định liệu RS có giữ đúng ranh giới an toàn khi hệ thống thay đổi hoặc gặp sự cố.

**Tài liệu nền tảng:** [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749); [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750); [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662); [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009); [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068).
