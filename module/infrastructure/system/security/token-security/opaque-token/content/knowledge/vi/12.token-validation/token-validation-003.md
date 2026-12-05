# Kiểm tra token active tại Resource Server

Trong hệ thống dùng **opaque access token** của OAuth 2.0, Resource Server (RS) nhận một chuỗi token nhưng **không thể tự xác minh trạng thái chỉ bằng cách đọc chuỗi đó**. Trước khi xử lý yêu cầu, RS phải có bằng chứng rằng token đang hoạt động (*active*) từ **Authorization Server (AS)** hoặc một nguồn trạng thái có thẩm quyền được thiết kế tương đương. Cách giao tiếp tiêu chuẩn là **OAuth 2.0 Token Introspection (RFC 7662)**.

Bài học **“Kiểm tra token active”** tập trung vào **quy trình kiểm tra thực tế**: nhận token, gọi introspection an toàn, phân biệt kết quả active/inactive với lỗi mạng, kiểm tra audience, scope, hạn dùng và quyền đối tượng, sử dụng cache có giới hạn, xử lý thu hồi và tổ chức kiểm thử. Việc phân biệt opaque access token với JWT access token cũng giúp hiểu tại sao cùng là “kiểm tra hợp lệ” nhưng cơ chế có thể khác nhau.

> **Nguyên tắc trung tâm:** Chỉ `active === true` từ nguồn đáng tin mới cho phép RS **tiếp tục xác minh**; không bao giờ coi riêng `active: true` là đủ để cho phép truy cập dữ liệu.

## 1. Kiểm tra active nằm ở bước nào?

Một client gửi access token trong request:

```http
GET /v1/orders/ord-123 HTTP/1.1
Host: api.orders.example
Authorization: Bearer opq_Kv9z2q...example...
```

Để trả kết quả an toàn, RS cần hoàn thành **hai nhóm kiểm tra**:

1. **Token validation**: token có được AS tin cậy công nhận là đang hoạt động không, token có dành cho Orders API không, có còn hạn, thỏa điều kiện ràng buộc người trình token và có metadata cần thiết không?
2. **Request authorization**: token có scope `orders.read` không, chủ thể/client có quyền xem **đơn `ord-123`** thuộc tenant tương ứng không, các điều kiện nghiệp vụ hiện thời có cho phép không?

**Active** thuộc nhóm đầu. Một opaque token đang hoạt động nhưng có audience của Billing API **không được chấp nhận tại Orders API**. Tương tự, token hợp lệ và đủ `orders.read` vẫn có thể bị từ chối vì chủ thể không được xem đơn hàng cụ thể.

### 1.1. Phân biệt bốn trạng thái vận hành

| Trạng thái RS nhìn thấy | Ý nghĩa | Hành động |
| --- | --- | --- |
| **ACTIVE** | AS xác nhận `active` đúng boolean `true` qua kết quả hợp lệ | Tiếp tục kiểm tra audience, scope, hạn, quyền dữ liệu |
| **INACTIVE** | AS trả kết quả thành công với `active: false` | Từ chối token |
| **UNAVAILABLE** | AS lỗi mạng, timeout, 5xx, lỗi xác thực caller; chưa có kết quả token đáng tin | Không cấp quyền; dùng cache còn hạn nếu chính sách cho phép, nếu không báo lỗi dịch vụ |
| **INVALID_RESPONSE** | Phản hồi HTTP/JSON không đúng hợp đồng, `active` thiếu hoặc sai kiểu | Không cấp quyền; ghi nhận lỗi tích hợp |

Bốn trạng thái này giúp tránh hai lỗi nguy hiểm: **coi timeout là token inactive** (che khuất lỗi hệ thống), hoặc **coi timeout là active** (mở quyền khi AS gặp sự cố).

## 2. Những thành phần tham gia

| Thành phần | Trách nhiệm trong việc kiểm tra active |
| --- | --- |
| **Client** | Nhận access token và gửi nó đến API theo cách được hỗ trợ, thường là Bearer header qua TLS |
| **Authorization Server** | Phát hành token, quản lý trạng thái, hạn, thu hồi, grant và trả kết quả introspection |
| **Resource Server** | Gọi nguồn xác minh tin cậy, kiểm tra active và metadata, thực thi chính sách truy cập |
| **API gateway** (tùy kiến trúc) | Có thể thay RS kiểm tra token tại biên; phải chuyển ngữ cảnh đã xác minh sang backend qua kênh tin cậy |
| **Cache introspection** (tùy kiến trúc) | Giảm số lần gọi AS nhưng phải có TTL và ngữ cảnh xác minh phù hợp |
| **Policy/permission store** | Xác định chủ thể thực sự có quyền trên đối tượng API, ngoài phạm vi active |

Với opaque token, **Authorization Server giữ hoặc truy xuất trạng thái có thẩm quyền**. RS chỉ nhìn thấy chuỗi `opq_...`; prefix, độ dài hoặc ký tự của chuỗi không phải bằng chứng token còn hiệu lực.

### 2.1. Opaque token khác JWT ở đâu?

- **Opaque access token:** thông thường RS gọi introspection hoặc tra cứu trạng thái có thẩm quyền để biết token active.
- **JWT access token dạng JWS ký số:** RS có thể kiểm tra chữ ký, issuer, audience, `exp` và các claims bằng khóa tin cậy ở tại API. **Verify chữ ký và `exp` không tự chứng minh token chưa bị thu hồi**, nếu không có kiểm tra trạng thái bổ sung.
- **JWT cũng có thể được introspect**, và opaque token có thể dùng lookup nội bộ đáng tin thay HTTP. Khác biệt chính là **nguồn chứng cứ** mà RS sử dụng, không phải mỗi loại token chỉ hỗ trợ duy nhất một mô hình triển khai.

Bài này tập trung vào **opaque token + introspection**, vì đây là quy trình điển hình trong mô-đun.

## 3. Luồng end-to-end kiểm tra token active

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant RS as Orders Resource Server
    participant CACHE as Introspection Cache
    participant AS as Authorization Server
    participant DB as Order/Policy Store
    C->>RS: GET /orders/ord-123 + Bearer opaque token
    RS->>RS: Parse một Bearer token, xác định route policy
    RS->>CACHE: Tra cứu theo token và ngữ cảnh RS
    alt Cache hit hợp lệ
        CACHE-->>RS: active + metadata còn hạn
    else Không có cache hợp lệ
        RS->>AS: POST /introspect (RS xác thực với AS)
        AS->>AS: Kiểm tra tồn tại, hạn, revoke và policy
        AS-->>RS: HTTP 200 + active + metadata
        RS->>CACHE: Lưu có TTL giới hạn nếu chính sách cho phép
    end
    alt active không phải boolean true
        RS-->>C: Không cho phép (401)
    else active true
        RS->>RS: Kiểm tra audience, scope, thời hạn, binding
        RS->>DB: Kiểm tra owner, tenant, quan hệ quyền với ord-123
        alt Đủ tất cả điều kiện
            DB-->>RS: ALLOW
            RS-->>C: 200 OK
        else Không đủ điều kiện
            DB-->>RS: DENY
            RS-->>C: 401 / 403 / 404 phù hợp
        end
    end
```

Nếu introspection **không khả dụng** và không có cache còn hạn được chính sách chấp nhận, luồng dừng **trước khi cho phép truy cập**, thường trả lỗi phụ thuộc như 503. Trường hợp đó **không được** rơi vào nhánh active.

## 4. Tạo yêu cầu introspection đúng chuẩn

Một opaque token ví dụ:

```text
opq_Kv9z2q...opaque-random-value...
```

RS dùng endpoint đã cấu hình tin cậy:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example
Content-Type: application/x-www-form-urlencoded
Accept: application/json
Authorization: Basic <base64(resource-server-id:secret)>

token=opq_Kv9z2q...opaque-random-value...&token_type_hint=access_token
```

Điểm cần nhớ theo **RFC 7662**:

- `token` là tham số **bắt buộc**; dữ liệu trong request body phải được **form-encode đúng cách**.
- `token_type_hint` là tham số **tùy chọn**, dùng như gợi ý tra cứu; **không xác thực** rằng token đúng loại.
- Endpoint introspection cần **bảo vệ bằng TLS**; AS xác thực/ủy quyền RS hoặc caller thích hợp trước khi tiết lộ trạng thái và metadata token.
- `Authorization: Basic` chỉ là **một ví dụ** xác thực confidential client. Một AS có thể dùng mTLS, private-key JWT hoặc phương thức khác theo hợp đồng.
- **Không lấy introspection URL từ input của client hoặc từ bản thân token**. URL này phải nằm trong cấu hình đáng tin.
- Không ghi credential, access token hoặc phần thân introspection nhạy cảm vào log, tracing, query URL.

Nếu AS không cho phép RS đó introspect một token hoặc loại metadata nhất định, RS **không được tự bỏ qua kết quả** để cấp quyền.

## 5. Đọc response: `active` phải là boolean

### 5.1. Token đang hoạt động

Một phản hồi minh họa:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": true,
  "token_type": "Bearer",
  "client_id": "sales-dashboard",
  "sub": "user-42",
  "scope": "orders.read orders.export",
  "aud": "https://api.orders.example",
  "iss": "https://auth.example",
  "exp": 1893456000,
  "iat": 1893455700
}
```

**`active` là trường duy nhất bắt buộc trong phản hồi introspection thành công theo RFC 7662**; các trường còn lại là metadata tùy token, cấu hình, quyền của caller và hợp đồng AS–RS.

Các câu hỏi RS vẫn phải trả lời:

- **`aud`**: token có dành cho `https://api.orders.example` không?
- **`scope`**: request cần `orders.read`, token có scope này như **một phần tử độc lập** không?
- **`sub` / `client_id`**: subject và client có phù hợp grant/policy không?
- **`exp`** (nếu có): token có quá hạn chưa, cache có vượt thời hạn token không?
- **Các thuộc tính bổ sung**: tenant, trạng thái phiên, sender binding, nếu hợp đồng yêu cầu.

Nếu RS cần `aud` hoặc `scope` nhưng response không cung cấp và không có **bằng chứng đáng tin khác** theo hợp đồng, RS **phải từ chối**, không suy ra “được phép” từ `active: true`.

### 5.2. Token không hoạt động

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": false
}
```

Đây là **request introspection thành công**, nhưng token **không được phép dùng**. Lý do có thể là token không tồn tại, đã hết hạn, bị thu hồi, hoặc AS không coi token là active trong ngữ cảnh caller. **Không thể suy ra lý do chính xác chỉ từ `active: false`**.

Theo RFC 7662, AS có thể chủ động **không tiết lộ thêm metadata** của token không hoạt động, để giảm nguy cơ dò token.

### 5.3. So khớp kiểu dữ liệu: không ép kiểu tùy tiện

| Giá trị phản hồi | Có thể coi là active? | Lý do |
| --- | --- | --- |
| `{"active": true}` | Có, nhưng cần kiểm tra các điều kiện còn lại | JSON boolean `true` |
| `{"active": false}` | Không | JSON boolean `false` |
| `{"active": "true"}` | Không | Chuỗi, không phải boolean |
| `{"active": "false"}` | Không | Chuỗi có thể bị coi truthy ở một số ngôn ngữ |
| `{"active": 1}` | Không | Số, sai hợp đồng |
| `{"active": null}` | Không | Không xác nhận active |
| `{}` | Không | Thiếu trường bắt buộc |
| JSON sai định dạng | Không | Chưa có response introspection đáng tin |

Ví dụ lỗi:

```javascript
// Sai: chuỗi "false" có thể được coi là truthy.
if (response.active) {
  return allow();
}
```

Nguyên tắc đúng:

```javascript
if (response.active !== true) {
  return deny();
}
return continueWithAudienceScopeAndObjectPolicy();
```

Ngay cả khi `response.active === true`, RS phải xác nhận **response đó đến từ AS tin cậy và được giải mã/kiểm tra an toàn**, không phải JSON do client gửi.

## 6. Phân biệt token inactive và lỗi introspection

Đây là phần thường gây nhầm trong triển khai thực tế. Nếu AS trả HTTP 200 với `active: false`, token bị từ chối theo kết quả validation. Nếu AS **không thể trả kết quả thành công**, RS không nên coi đó là một token inactive chắc chắn, và tuyệt đối không coi token active.

| Kết quả gọi AS | Trạng thái logic | Cách xử lý |
| --- | --- | --- |
| HTTP 200, JSON hợp lệ, `active: true` | ACTIVE | Kiểm tra audience, scope, hạn và quyền tài nguyên |
| HTTP 200, JSON hợp lệ, `active: false` | INACTIVE | Từ chối token |
| HTTP 200, thiếu `active` hoặc sai kiểu | INVALID_RESPONSE | Không cấp quyền, ghi cảnh báo vi phạm hợp đồng |
| HTTP 401/403 từ introspection | UNAVAILABLE/CONFIGURATION_ERROR | Không cấp quyền, kiểm tra xác thực/quyền của RS |
| HTTP 5xx, timeout, DNS/TLS lỗi | UNAVAILABLE | Không cấp quyền nếu không có cache còn hạn được phép |
| HTTP 200, body không phải JSON hợp lệ | INVALID_RESPONSE | Không cấp quyền |
| Cache đã quá hạn, AS không truy cập được | UNAVAILABLE | Không dùng cache cũ để allow |

**Phản hồi HTTP 401 của introspection** thường liên quan đến credential hoặc quyền gọi AS của **RS**, không tự chứng minh token người dùng bị thu hồi. Phân biệt sự cố dependency với `active: false` giúp vận hành chính xác mà vẫn **fail closed**.

### 6.1. Phản hồi cho client nên là gì?

- **Token không hợp lệ/inactive**: thường `401 Unauthorized` với Bearer challenge theo **RFC 6750**.
- **Token hợp lệ nhưng thiếu scope**: thường `403 Forbidden` và `insufficient_scope`.
- **Token hợp lệ nhưng thiếu quyền trên đối tượng**: `403` hoặc `404` theo chính sách tránh tiết lộ tài nguyên.
- **AS hoặc hệ thống xác minh không khả dụng**: có thể trả `503 Service Unavailable`; tuyệt đối không cho truy cập khi thiếu bằng chứng.

Ví dụ token inactive:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
```

Ví dụ thiếu scope:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders.read"
Cache-Control: no-store
```

Request không có credential có thể nhận `WWW-Authenticate: Bearer` mà không cần nêu lỗi `invalid_token`. Tránh đưa lý do nội bộ hoặc dữ liệu chủ thể vào nội dung lỗi không cần thiết.

## 7. Các kiểm tra tiếp theo sau `active: true`

### 7.1. Audience phải đúng Resource Server

AS có thể phát hành token cho **Billing API** và token vẫn active:

```json
{
  "active": true,
  "aud": "https://api.billing.example",
  "scope": "orders.read",
  "sub": "user-42"
}
```

Nếu token đó được gửi đến **Orders API**, RS **phải từ chối** vì audience không khớp. `orders.read` trong scope không sửa được sai audience. Scope và audience giải quyết **hai câu hỏi độc lập**: “làm gì?” và “ở đâu?”.

Không dùng phép kiểm tra prefix URI:

```text
expected = "https://api.orders.example"
supplied = "https://api.orders.example.attacker.test"

supplied.startsWith(expected) == true  // Sai nếu dùng để allow
supplied == expected                    // So khớp chính xác theo hợp đồng
```

Nếu hợp đồng cho phép nhiều audience, kiểm tra rằng **một audience đã được xác minh khớp chính xác định danh của RS**. Không tự chấp nhận audience chung hoặc rỗng.

### 7.2. Scope phải đủ cho thao tác

Ví dụ cấu hình:

| Route | Scope cần thiết |
| --- | --- |
| `GET /orders/{id}` | `orders.read` |
| `POST /orders/export` | `orders.export` |
| `DELETE /orders/{id}` | `orders.delete` |

Một response có `scope: "orders.read orders.export"` **không** cho phép DELETE. RS cần tách chuỗi scope theo quy ước và **so khớp nguyên phần tử**; dùng `includes("read")` có thể nhầm `orders.read.private` với `orders.read`.

Nếu nhiều scope được yêu cầu, policy phải ghi rõ **tất cả** hay **một trong số** scopes là đủ. Không áp dụng một phép kiểm tra chung sai ngữ nghĩa.

### 7.3. Thời hạn và clock skew

RS nên tôn trọng thông tin thời gian do AS cung cấp và hợp đồng xác minh. Trường `exp` theo RFC 7662 biểu diễn **Unix timestamp bằng giây** nếu được trả. Trong trường hợp RS dùng `exp`:

```text
if nowEpochSeconds >= exp:
    deny
```

Với opaque token, AS thường đã kiểm tra hạn khi xác định `active`. Tuy nhiên, RS **không được cache `active: true` quá `exp`** hoặc bỏ qua những điều kiện bổ sung đã thỏa thuận. Đồng hồ hệ thống phải được đồng bộ; nếu chấp nhận clock skew thì phải giới hạn nhỏ và nhất quán theo chính sách.

### 7.4. Principal và quyền tài nguyên

Giả sử `sub = user-42`, audience Orders đúng và có `orders.read`. Khi user-42 đọc `ord-999` thuộc tenant B mà người dùng không có quyền, RS phải từ chối dù token đang active.

```text
allowReadOrder =
    validTokenForOrders
    AND hasExactScope("orders.read")
    AND requestedTenantIsAuthorized
    AND (
        order.ownerId == verifiedSubject
        OR relationshipPolicy.grantsRead(verifiedSubject, order)
    )
```

**Active không đồng nghĩa authorized.** Quyền trên bản ghi cần áp dụng ở Resource Server, ví dụ qua RBAC, ABAC, ReBAC hoặc ACL hiện hành. Đừng tin `X-User-Id`/`X-Tenant-Id` do client gửi, và đừng để client tự thay ID trong đường dẫn để xem tài nguyên của người khác (BOLA).

## 8. Quy trình ra quyết định rõ ràng cho mỗi request

```mermaid
flowchart TD
    A[Nhận request tới route bảo vệ] --> B{Bearer token hợp lệ về cú pháp?}
    B -->|Không| X[401: Missing / malformed token]
    B -->|Có| C[Cache còn hạn hoặc introspection]
    C --> D{Có kết quả xác minh đáng tin?}
    D -->|Không| Y[Không cấp quyền; lỗi dependency phù hợp]
    D -->|Có| E{active === boolean true?}
    E -->|Không| X
    E -->|Có| F{Audience, thời hạn, binding hợp lệ?}
    F -->|Không| X
    F -->|Có| G{Đủ scope cho thao tác?}
    G -->|Không| Z[403: Insufficient scope]
    G -->|Có| H{Có quyền với tài nguyên cụ thể?}
    H -->|Không| W[403 hoặc 404]
    H -->|Có| I[ALLOW và chỉ trả dữ liệu được phép]
```

Một nhánh lỗi không được rơi xuyên xuống phần trả dữ liệu. Đặc biệt, **AS không phản hồi** không phải một giá trị `active: true`.

### 8.1. Pseudocode có phân loại kết quả

```text
enum ValidationState:
    ACTIVE
    INACTIVE
    UNAVAILABLE
    INVALID_RESPONSE

function resolveIntrospection(token, callerContext):
    cacheEntry = cache.get(token, callerContext)
    if cacheEntry exists and isUnexpired(cacheEntry):
        return ACTIVE_OR_INACTIVE_FROM_VALID_CACHE(cacheEntry)

    httpResponse = secureCallToConfiguredIntrospectionEndpoint(token)
    if timeout, TLS failure, http 5xx, caller auth failure:
        return UNAVAILABLE

    if httpResponse.status != 200 or body is not valid JSON object:
        return INVALID_RESPONSE

    if body.active is exactly boolean false:
        return INACTIVE
    if body.active is not exactly boolean true:
        return INVALID_RESPONSE

    metadata = validateRequiredMetadataTypesAndConstraints(body)
    if metadata is invalid:
        return INVALID_RESPONSE

    return ACTIVE(metadata)

function handleGetOrder(request):
    token = parseExactlyOneBearerToken(request)
    if token missing or malformed:
        return 401

    validation = resolveIntrospection(token, ORDERS_RS_CONTEXT)

    if validation.state == UNAVAILABLE:
        return 503  // hoặc lỗi dịch vụ theo hợp đồng, không allow
    if validation.state == INVALID_RESPONSE:
        return 503  // lỗi tích hợp AS, không allow
    if validation.state == INACTIVE:
        return 401

    metadata = validation.metadata
    if not audienceConfirmed(metadata, "https://api.orders.example"):
        return 401
    if not tokenTimeAndSenderConstraintSatisfied(metadata, request):
        return 401
    if not scopeContainsExactly(metadata.scope, "orders.read"):
        return 403

    principal = verifiedPrincipal(metadata)
    order = findOrderInAuthorizedTenant(principal, request.orderId)
    if order absent:
        return 404
    if not policy.canReadOrder(principal, order):
        return 403 or 404 based on resource policy

    return 200 with authorized fields
```

Pseudocode này chỉ minh họa **trình tự và ranh giới quyết định**. Trong production, dùng thư viện HTTP/JSON an toàn; có timeout, giới hạn kích thước response, kiểm tra TLS và credential; không tự chế crypto, không biến ngoại lệ thành ALLOW. Nếu chính sách cho phép dùng cache còn hạn trong lúc AS lỗi, logic cache phải được áp dụng rõ ràng **trước khi trả UNAVAILABLE**, không dùng entry đã hết TTL.

### 8.2. Active là kết quả có thời điểm, không phải lời hứa cho tương lai

Token có thể bị thu hồi ngay sau khi introspection báo active. Vì thế mỗi request cần dùng **bằng chứng chưa quá hạn** và chính sách có độ mới phù hợp, thay vì lưu `active: true` vĩnh viễn trong phiên ứng dụng.

## 9. Cache `active: true`: giới hạn TTL để hỗ trợ thu hồi

Cấp token và thu hồi token thường do AS quyết định. RS có thể cache kết quả introspection để giảm độ trễ nhưng sẽ tạo **cửa sổ chấp nhận token đã bị thu hồi** nếu token bị revoke trong lúc cache vẫn còn hạn.

### 9.1. Ví dụ thời gian

| Thời điểm | Sự kiện | Hành vi có thể xảy ra |
| --- | --- | --- |
| 10:00:00 | RS introspect, nhận `active: true` và cache tối đa 30 giây | Token qua bước active |
| 10:00:01 | AS thu hồi token | Từ lúc này AS có thể trả inactive |
| 10:00:15 | Request mới dùng cùng token | RS có thể dùng cache active và tiếp tục kiểm tra quyền |
| 10:00:30 | Cache hết TTL; RS introspect lại | AS trả `active: false`, RS từ chối |

Số **30 giây** là ví dụ, không phải TTL chuẩn. Với API cần phản ánh thu hồi trong **5 giây**, TTL 30 giây mà không có invalidation chủ động **không đáp ứng mục tiêu**.

### 9.2. Công thức giới hạn cache tích cực

```text
remaining = max(0, exp - now - clockSkewMargin)
ttl = min(configuredMaxPositiveTtl, remaining)
```

- `exp` là mốc hết hạn token (Unix seconds) nếu AS cung cấp.
- `now` dùng cùng đơn vị thời gian và đồng hồ đáng tin.
- `clockSkewMargin` là dự phòng an toàn nếu có lệch đồng hồ.
- `configuredMaxPositiveTtl` phải gắn với yêu cầu thu hồi, độ nhạy cảm API và tải AS.

Nếu AS **không trả `exp`**, RS phải đặt TTL hữu hạn theo hợp đồng, hoặc không cache tích cực cho tác vụ cần trạng thái rất mới. **Không cache token vượt quá thời điểm hết hạn đã biết.**

### 9.3. Cache theo ngữ cảnh đáng tin

Cache key có thể là một định danh dẫn xuất từ token như **HMAC của chuỗi token** cùng namespace issuer/AS và caller/Resource Server context nếu metadata phụ thuộc ngữ cảnh:

```text
cacheKey = HMAC(cacheSecret, rawToken)
         + configuredIssuerId
         + introspectionCallerOrAudienceContext
```

Đây là cách biểu diễn ý tưởng, không phải một schema bắt buộc. Tránh dùng raw Bearer token làm cache key dễ bị ghi lại, và bảo vệ cả giá trị cache vì metadata có thể nhạy cảm.

Đừng lấy kết quả introspection cho **Orders API** rồi mặc định token có thể dùng tại **Billing API**. Cần kiểm tra audience và các điều kiện route **trên mỗi request**, kể cả khi metadata đến từ cache.

### 9.4. Khi nào cần làm mất hiệu lực cache chủ động?

Nếu yêu cầu thu hồi nhanh hơn TTL cho phép, AS có thể gửi sự kiện thu hồi để RS/gateway xóa cache liên quan. Cần xử lý mất sự kiện, trễ đồng bộ, nhiều instance và khác vùng, không để token cũ được cấp quyền vô hạn.

Có thể **negative cache** kết quả `active: false` trong TTL ngắn để tránh tra cứu lặp; nhưng phải giới hạn dung lượng, không biến token ngẫu nhiên thành bão ghi cache, và tuyệt đối **không negative-cache lỗi HTTP 5xx/timeout như thể AS đã khẳng định token inactive**.

## 10. Khả năng chịu lỗi và thiết kế fail closed

Lỗi introspection làm giảm tính sẵn sàng của API; tuy vậy cơ chế xử lý lỗi không được biến rủi ro vận hành thành việc cấp quyền ngoài ý muốn.

| Sự cố | Hành vi |
| --- | --- |
| AS trả `active: false` | Từ chối token |
| AS timeout, không có cache hợp lệ | Không cấp quyền; báo lỗi dịch vụ |
| AS timeout, cache còn hạn và đúng ngữ cảnh | Có thể dùng cache theo chính sách đã xác định; chấp nhận cửa sổ thu hồi |
| AS HTTP 401 do credential RS không đúng | Không cấp quyền; cảnh báo lỗi tích hợp |
| AS HTTP 5xx, TLS hoặc DNS lỗi | Không cấp quyền khi không xác minh được |
| AS trả response sai JSON hoặc thiếu `active` | Không cấp quyền; ghi lỗi hợp đồng |
| Cache server hỏng | Introspect trực tiếp nếu còn khả dụng hoặc fail closed |
| Gateway chuyển metadata không đáng tin | RS phải xác thực gateway hoặc xác minh lại token |
| Policy engine/permission store lỗi | Không mặc định cấp quyền trên tài nguyên |

**Fail closed** là nguyên tắc **không cấp quyền khi bằng chứng bắt buộc thiếu hoặc không đáng tin**. Không nhất thiết tất cả trường hợp lỗi đều trả 401: có thể trả 503 cho dependency failure để client và vận hành biết đó không phải token inactive.

### 10.1. Chống bão introspection

Kẻ tấn công có thể gửi nhiều chuỗi Bearer ngẫu nhiên để ép RS gọi AS liên tục. Cần:

1. Giới hạn kích thước và số lượng header; áp rate limit trước khi gọi introspection.
2. Dùng timeout ngắn có kiểm soát, connection pool và giới hạn số gọi AS đồng thời.
3. Giới hạn retry và dùng backoff/jitter cho lỗi tạm thời; không retry vô hạn trong request path.
4. Dùng request coalescing khi nhiều request mang **cùng token/cache context** chưa có cache.
5. Theo dõi p95/p99 latency, lỗi 5xx, thất bại caller authentication, tỉ lệ cache hit/miss và tỉ lệ `active: false`.
6. Không lưu raw token, client secret hoặc đầy đủ response introspection nhạy cảm trong log/tracing.

## 11. Sender-constrained token và kiểm tra active

**Bearer token** có tính chất: bên nắm chuỗi token có thể trình token trong phạm vi hiệu lực, nếu không có ràng buộc bổ sung. Với token bị ràng buộc người trình (**sender-constrained**), ví dụ mTLS-bound access token hoặc DPoP, `active: true` **chưa đủ**.

Resource Server phải xác minh cả bằng chứng **người đang trình token thực sự sở hữu khóa/chứng chỉ mà token được ràng buộc**:

- **mTLS-bound access token:** kiểm tra chứng chỉ client và ràng buộc token theo profile/hợp đồng.
- **DPoP-bound token:** kiểm tra proof ký, HTTP method/URI, thời gian/nonce khi yêu cầu, liên kết khóa với token và chống replay theo RFC 9449.
- Nếu gateway kết thúc TLS hoặc xác minh DPoP ở biên, backend cần ngữ cảnh/bằng chứng tin cậy; không tự coi token ràng buộc khóa như Bearer không ràng buộc khi chuyển tiếp.

Nếu hệ thống chỉ hỗ trợ Bearer, **không được quảng bá là có kiểm tra sender-constrained token** khi thiếu phần xác minh bằng chứng tương ứng.

## 12. Một tình huống tổng hợp

Giả sử Orders API yêu cầu `orders.read` và audience `https://api.orders.example`.

AS trả kết quả introspection:

```json
{
  "active": true,
  "sub": "user-42",
  "client_id": "sales-dashboard",
  "scope": "orders.read",
  "aud": "https://api.orders.example",
  "exp": 1893456000
}
```

Client gọi `GET /orders/ord-123`. RS có thể đi qua bước token validation nếu:

- Phản hồi `active: true` từ AS đã được xác minh nguồn gốc.
- Audience là Orders API.
- Scope có `orders.read`.
- Token còn hạn và đáp ứng điều kiện binding nếu có.
- Các metadata chủ thể cần thiết hợp lệ.

**Nhưng** chỉ cho phép trả đơn hàng nếu `user-42` có quyền đọc `ord-123` theo dữ liệu hiện hành. Nếu `ord-123` thuộc người khác và không được chia sẻ, kết quả là **deny**.

Bây giờ giả sử người dùng thu hồi token. AS đổi trạng thái và lần introspection mới trả:

```json
{"active": false}
```

Nếu RS đang dùng cache active 30 giây, API có thể chấp nhận request trong cửa sổ đó nếu không có invalidation. Sau khi cache hết hạn, nó phải từ chối. Tình huống này cho thấy **active checking là quy trình theo thời gian**, không phải một phép kiểm tra đơn lẻ lúc client đăng nhập.

## 13. Bộ kiểm thử cho “Kiểm tra token active”

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Route bảo vệ không có Bearer token | 401 và Bearer challenge |
| Token sai cú pháp, quá dài hoặc header trùng lặp | Từ chối sớm; không gọi AS vô hạn |
| Token opaque ngẫu nhiên, AS trả `active: false` | Từ chối |
| HTTP 200 với `active: false` | Từ chối, không hiểu nhầm HTTP 200 là token hợp lệ |
| HTTP 200 với `active: true`, đúng audience/scope, đủ quyền tài nguyên | ALLOW |
| `active: "false"` (chuỗi) | Từ chối vì sai kiểu |
| `active: 1` hoặc không có trường `active` | Từ chối |
| HTTP 200 nhưng body JSON bị lỗi | Không cấp quyền; báo lỗi tích hợp |
| AS introspection trả HTTP 401 do credential RS sai | Không cấp quyền; cảnh báo cấu hình |
| AS timeout, không có cache hợp lệ | Không cấp quyền, phản hồi lỗi dependency |
| Cache active còn hạn và đúng ngữ cảnh khi AS timeout | Xử lý theo chính sách cache; vẫn kiểm tra aud/scope/quyền |
| Cache quá hạn, AS timeout | Không cấp quyền |
| Token active, `aud` Billing nhưng request Orders | Từ chối |
| Token active, audience đúng nhưng thiếu `orders.read` | Từ chối 403 khi phù hợp |
| Token active, aud/scope đúng nhưng sai tenant hoặc owner | Từ chối 403/404 theo policy |
| Token hết hạn nhưng `active` cache cũ còn hạn cấu hình | Cache không được vượt `exp`; từ chối |
| Token bị thu hồi ngay sau khi cache active | Đo độ trễ thu hồi, invalidation theo SLO |
| Token bị thu hồi, cache đã invalidated | RS introspect lại, nhận inactive và từ chối |
| Token DPoP/mTLS thiếu proof/binding hợp lệ | Từ chối dù `active: true` |
| Nhiều token giả cùng gửi đồng thời | Rate limit/bulkhead bảo vệ AS |
| Resource Server B dùng cache của Resource Server A | Không cấp quyền nếu audience/caller context sai |
| Header `X-User-Id: admin` do client gửi | Không được tin làm subject sau introspection |

Ngoài các assert, nên đo **thời gian hoàn tất introspection**, số lượng lời gọi AS trên mỗi request, tỷ lệ cache hit, tỷ lệ phản hồi thiếu metadata, **độ trễ thu hồi từ AS đến RS**, và các lỗi bất thường theo issuer/audience. Đừng ghi raw Bearer token khi xây metrics.

## 14. Checklist triển khai

1. **Cấu hình AS tin cậy:** endpoint introspection cố định, HTTPS, phương thức xác thực caller, timeout và giới hạn dữ liệu phản hồi.
2. **Đọc Bearer token an toàn:** giới hạn kích thước, reject header sai/trùng, không nhận token trong URL theo mặc định.
3. **Tách active/inactive khỏi lỗi dependency:** không hiểu HTTP 200 là active; không hiểu timeout là `active: false`; tuyệt đối không fail open.
4. **Kiểm tra boolean:** chỉ `active === true` mới qua bước active.
5. **Kiểm tra phạm vi:** audience đúng API, scope đủ cho thao tác, metadata bắt buộc có nguồn đáng tin.
6. **Kiểm tra thời hạn và ràng buộc:** `exp`, policy thời gian, sender constraint khi áp dụng.
7. **Phân quyền đối tượng:** kiểm tra subject/client, tenant, quan hệ quyền, trạng thái nghiệp vụ; không coi scope là quyền xem mọi dữ liệu.
8. **Caching giới hạn:** TTL không vượt `exp`, khóa theo ngữ cảnh, cache invalidation và đo độ trễ thu hồi.
9. **Xử lý khi AS lỗi:** cache còn hạn chỉ nếu được phép; còn lại deny, trả lỗi dịch vụ phù hợp và cảnh báo.
10. **Chống quá tải:** rate limit, connection pool, bounded retry, circuit breaker, không log token.
11. **Phản hồi HTTP rõ ràng:** 401 token thiếu/không hợp lệ, 403 thiếu scope, 403/404 thiếu quyền đối tượng, 503 phụ thuộc không khả dụng.
12. **Kiểm thử cả kết quả và trạng thái hệ thống:** false/true/sai kiểu, audience mismatch, revoke, timeout, cache stale, đồng bộ nhiều replica và thay đổi quyền.

**Kết luận:** “Kiểm tra token active” không phải chỉ đọc một trường JSON và trả về boolean. Đó là **đường xử lý tin cậy** giữa Client, Resource Server và Authorization Server, trong đó `active: true` xác nhận trạng thái token tại một thời điểm nhưng **không thay thế** audience, scope, hạn, ràng buộc người trình và kiểm tra quyền trên tài nguyên. Khi AS không thể xác minh, RS phải **fail closed**; khi cache, phải chấp nhận và đo rõ cửa sổ thu hồi.

### Tài liệu chuẩn tham khảo

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** các vai trò OAuth, access token, scope và authorization grant.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** `Authorization: Bearer`, `WWW-Authenticate`, `invalid_token` và `insufficient_scope`.
- **RFC 7662 — OAuth 2.0 Token Introspection:** introspection request/response và quy tắc trường `active`.
- **RFC 7009 — OAuth 2.0 Token Revocation:** thu hồi token và ảnh hưởng tới trạng thái hoạt động.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** giới hạn access token theo Resource Server đích.
- **RFC 7519 — JSON Web Token (JWT):** cấu trúc JWT, `exp`, `aud`, `iss`.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** profile JWT access token và các phép xác minh.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** chứng minh ràng buộc khóa của người trình token.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** hướng dẫn bảo mật OAuth 2.0 hiện hành.
