# Máy chủ resource (Resource Server) trong OAuth 2.0

Trong chương **Thành phần hệ thống** của module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**, bài này tìm hiểu **Resource Server (RS)** — máy chủ bảo vệ API và dữ liệu — khi hệ thống sử dụng **opaque access token** trong OAuth 2.0. Trọng tâm là cách RS nhận bearer token, xác minh hiệu lực qua **token introspection** với Authorization Server (AS), kiểm tra **scope, audience, thời hạn, trạng thái thu hồi**, áp dụng quyền trên từng tài nguyên và thiết kế **caching, giám sát, khả năng chịu lỗi** an toàn.

Mục tiêu sau bài học:

- Hiểu ranh giới trách nhiệm của Resource Server so với Client và Authorization Server.
- Xây dựng luồng xử lý một API request mang opaque access token, từ đọc header đến trả kết quả.
- Phân biệt **authentication của token** với **authorization đối với thao tác và đối tượng dữ liệu**.
- Thiết kế RS chấp nhận đúng token, xử lý lỗi introspection, cache có giới hạn và tránh cấp quyền khi không thể xác minh.

## 1. Resource Server là gì và bảo vệ điều gì?

Theo mô hình OAuth 2.0, **Resource Server** là máy chủ lưu trữ/cung cấp **protected resources** và có khả năng nhận, xử lý yêu cầu truy cập tài nguyên được bảo vệ bằng access token. Trong kiến trúc hiện đại, RS thường là REST API, GraphQL API, microservice, gateway bảo vệ API hoặc dịch vụ dữ liệu.

Ví dụ hệ thống bán hàng có:

| Thành phần | Ví dụ | Vai trò |
| --- | --- | --- |
| Client | Web Frontend hoặc Inventory Worker | Xin token theo OAuth grant và gửi access token khi gọi API |
| Authorization Server (AS) | `https://auth.example.test` | Cấp token, quản lý trạng thái token và cung cấp introspection endpoint |
| Resource Server (RS) | `https://orders.example.test` | Bảo vệ endpoint và dữ liệu đơn hàng |
| Protected resource | `GET /v1/orders/123` | Trả đơn hàng nếu token và quyền truy cập phù hợp |

**Điểm cốt lõi:** RS là nơi thực hiện quyết định cho phép truy cập tài nguyên cụ thể. AS cấp token và cung cấp căn cứ xác minh; một token hợp lệ **không mặc nhiên** cho phép mọi thao tác trên RS.

### 1.1. RS thường làm gì?

1. Nhận API request qua HTTPS và xác định endpoint nào cần quyền gì.
2. Trích xuất access token từ phương thức truyền được hỗ trợ, phổ biến là header `Authorization: Bearer ...`.
3. Xác minh token bằng **introspection** (đối với opaque token trong kiến trúc bài này).
4. Kiểm tra token còn hoạt động, dành cho API nào, có scope nào và các điều kiện xác minh khác.
5. Áp dụng **quyền nghiệp vụ**: client/người dùng có được đọc bản ghi/tenant này hay không?
6. Chỉ trả dữ liệu hoặc thực hiện thay đổi khi toàn bộ chính sách cho phép.
7. Ghi audit, giới hạn tải và xử lý lỗi mà không làm rò rỉ token hoặc dữ liệu nhạy cảm.

### 1.2. RS không được mặc định làm gì?

RS **không phải** nơi tự ý cấp access token. RS cũng không nên:

- Tin rằng token hợp lệ chỉ vì header có chuỗi `Bearer`.
- Cố giải mã một opaque token như JWT rồi lấy metadata làm căn cứ cho phép.
- Tin scope, user ID, tenant ID hoặc client ID do client tự gửi trong JSON/header request mà không đối chiếu dữ liệu tin cậy.
- Cho phép mọi request chỉ vì `active: true`, bỏ qua audience và quyền đối với đối tượng.
- Tự biến lỗi kết nối với AS thành quyết định token hợp lệ.

Với JWT access token, RS có thể xác minh chữ ký và claims cục bộ; với **opaque access token**, RS dùng cơ chế tra cứu/xác minh đáng tin cậy đã thỏa thuận với AS. Đó là hai mô hình xác minh khác nhau, không phải hai OAuth grant khác nhau.

## 2. Luồng RS xử lý request có opaque access token

Giả sử ứng dụng được cấp opaque token với scope `orders:read` dành cho `orders-api`. Client gọi:

```http
GET /v1/orders/123 HTTP/1.1
Host: orders.example.test
Authorization: Bearer opaque-random-value
Accept: application/json
```

Luồng điển hình:

```mermaid
sequenceDiagram
    autonumber
    participant Client as OAuth Client
    participant RS as Orders API (Resource Server)
    participant AS as Authorization Server
    participant Store as Token Store
    participant Policy as Policy / Order DB

    Client->>RS: GET /orders/123 + Bearer opaque token
    RS->>RS: Đọc header, kiểm tra request và cache
    alt Có introspection cache còn hiệu lực
        RS->>RS: Dùng metadata đã xác minh trong giới hạn TTL
    else Cache miss hoặc hết TTL
        RS->>AS: POST /introspect (token + RS authentication)
        AS->>Store: Kiểm tra token và trạng thái
        Store-->>AS: Trạng thái/metadata
        AS-->>RS: active, aud, scope, client_id, sub, exp ...
    end
    alt Token không hợp lệ hoặc sai audience
        RS-->>Client: Từ chối (401 hoặc lỗi phù hợp)
    else Token hợp lệ cho API
        RS->>Policy: Có quyền orders:read với order 123 không?
        alt Đủ quyền
            Policy-->>RS: Có
            RS-->>Client: 200 OK + dữ liệu được phép
        else Không đủ quyền
            Policy-->>RS: Không
            RS-->>Client: 403 Forbidden hoặc phản hồi che giấu tài nguyên
        end
    end
```

**Hai lớp kiểm tra độc lập:**

- **Token validation:** AS xác nhận token còn hoạt động và cung cấp metadata tin cậy; RS xác minh audience và điều kiện token tương ứng.
- **Authorization tại RS:** Dựa trên scope, client/subject, tenant và quyền thực tế của tài nguyên để quyết định có trả đơn hàng số `123` hay không.

Một hệ thống có thể kết hợp xác minh token và phân quyền trong middleware, nhưng không được xóa bỏ lớp kiểm tra quyền nghiệp vụ chỉ vì middleware đã xác minh token.

## 3. RS nhận access token như thế nào?

Với bearer access token, **RFC 6750** chuẩn hóa cách client truyền token, trong đó header Authorization được dùng phổ biến:

```http
Authorization: Bearer <access-token>
```

RS cần:

- Chỉ xử lý request nhạy cảm qua **HTTPS**; tránh truyền bearer token trên kênh không được mã hóa.
- Chấp nhận đúng phương thức truyền token được API công bố. Nếu cùng request chứa nhiều phương thức truyền token hoặc token mâu thuẫn, từ chối thay vì tự chọn giá trị có lợi.
- Parse header cẩn thận: kiểm tra sự hiện diện, cú pháp, kích thước, ký tự và giới hạn tài nguyên xử lý; bảo vệ khỏi lỗi parser hoặc HTTP header injection.
- Không ghi nguyên token vào access log, distributed trace, crash report, metric, URL hoặc thông điệp lỗi.
- Phân biệt thiếu token, token sai và token hợp lệ nhưng thiếu quyền để tạo phản hồi phù hợp.

Theo RFC 6750, bearer token có thể được truyền bằng một số cách khác trong điều kiện giới hạn, nhưng **truyền bằng query parameter là lựa chọn không được khuyến nghị** do URL dễ bị lưu trong log, lịch sử và hệ thống giám sát. Với API mới, nên quy định gửi bearer token qua Authorization header.

### Token lấy ở đâu?

Client xin token từ AS bằng OAuth grant tương ứng, ví dụ Authorization Code với PKCE hoặc Client Credentials. **Resource Server không được tin vào `client_id` tự khai trong request API thay cho access token**. Bằng chứng quyền truy cập là credential được AS cấp và các kiểm tra tiếp theo.

Đối với request không mang credential hợp lệ, RS từ chối trước khi thực hiện thay đổi dữ liệu. Không được gọi logic nghiệp vụ có side effect rồi mới chạy middleware xác minh token.

## 4. RS kiểm tra opaque token bằng introspection

Vì opaque token không có nội dung mà RS có thể tự xác minh, RS thường dùng **OAuth 2.0 Token Introspection** theo **RFC 7662**.

### 4.1. Gọi introspection endpoint

Ví dụ:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <credential-rieng-cua-resource-server>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opaque-random-value&token_type_hint=access_token
```

Trong đó:

- `token` là opaque access token RS vừa nhận từ client.
- `token_type_hint=access_token` là gợi ý **tùy chọn**; AS không được mặc định tin token chỉ dựa vào hint.
- Header `Authorization: Basic ...` ở request trên là **credential của RS dùng để xác thực với AS**, khác với bearer token client mang đến Orders API.
- RS phải gọi **endpoint tin cậy đã cấu hình**, sử dụng TLS và cơ chế xác thực/phân quyền mà AS yêu cầu.

AS có thể hỗ trợ xác thực RS bằng mTLS, Basic authentication hoặc cơ chế riêng được thỏa thuận. Không nhúng secret thật vào code hoặc log; credential dùng cho introspection phải được quản lý như secret dịch vụ.

### 4.2. Phản hồi token hợp lệ

Nếu token còn hoạt động, AS có thể trả:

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

`iat` và `exp` ở đây là Unix timestamps (giây), chỉ để minh họa cấu trúc. **RFC 7662 quy định `active` là trường bắt buộc; những trường khác phụ thuộc chính sách AS và quyền truy cập metadata của RS.**

Khi RS nhận `active: true`, điều đó có nghĩa **AS xem token còn hoạt động trong ngữ cảnh introspection**. RS vẫn phải xác minh token phù hợp với API và đủ quyền thực hiện hành động yêu cầu.

### 4.3. Phản hồi token không hoạt động

Nếu token không tồn tại, hết hạn, bị thu hồi, không dành cho caller hoặc không đáp ứng chính sách AS, AS có thể trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
```

Ở đây `200 OK` nghĩa là **yêu cầu introspection thành công**, còn token **không hoạt động**. RS không được dùng token để truy cập tài nguyên.

Các trường hợp sau hoàn toàn khác:

- **`401 Unauthorized` tại introspection endpoint:** RS có thể xác thực với AS thất bại; phải xem đây là lỗi cấu hình/xác thực của RS với AS.
- **HTTP `5xx` hoặc timeout:** Không kiểm tra được token tại thời điểm đó.
- **Phản hồi sai cấu trúc, thiếu `active`, sai kiểu dữ liệu hoặc nguồn không tin cậy:** Xác minh thất bại.

**Không được suy ra `active: true` từ việc AS đang lỗi.** RS phải phân biệt kết quả âm tính hợp lệ của introspection với lỗi vận hành không có kết quả xác minh.

## 5. Tin ai và tin đến mức nào?

Khi triển khai nhiều API và nhiều AS, việc biết **ai xác nhận token** quan trọng không kém giá trị `active`.

### 5.1. Chỉ hỏi AS được cấu hình đáng tin cậy

RS phải xác định AS/issuer tin cậy bằng cấu hình hoặc cách ánh xạ có kiểm soát. Không lấy một URL tùy ý từ token opaque hoặc request của client rồi gửi token đi introspect; cách đó có thể làm rò rỉ bearer token sang máy chủ của kẻ tấn công.

Nếu RS chấp nhận token từ nhiều AS, cần định nghĩa rõ cách ánh xạ từng tập token đến issuer/AS, cách chống token confusion và trường hợp kết quả từ AS này không thể dùng để tin token do AS khác cấp. Với opaque token **không tự mang issuer có thể tin được**, không nên suy issuer bằng cách giải mã chuỗi.

### 5.2. Phân quyền caller của introspection

AS nên xác thực RS và giới hạn loại token/metadata mà RS được phép xem. Một RS chỉ phục vụ Orders API không nhất thiết có quyền introspect metadata của token dành cho Payments API.

RS không thể dùng credential của một workload bất kỳ để truy cập introspection endpoint nếu AS chỉ cấp quyền cho danh tính RS riêng. Thông tin trả về phải được đối xử như dữ liệu nhạy cảm, vì có thể chứa user ID, client ID, scope và thông tin về grant.

### 5.3. Không lấy dữ liệu request làm metadata xác minh

Nếu một request API mang:

```http
X-User-Id: admin
X-Tenant-Id: tenant-B
Authorization: Bearer opaque-random-value
```

thì `X-User-Id` và `X-Tenant-Id` là dữ liệu **client có thể tự điền**, không phải bằng chứng danh tính. RS có thể dùng tenant trong URL/header làm **đối tượng được yêu cầu**, nhưng phải xác minh client/subject có quyền trên tenant đó theo chính sách tin cậy.

## 6. Scope, audience và quyền trên đối tượng là ba lớp bảo vệ

Giả sử AS đã cấp access token với:

```json
{
  "active": true,
  "sub": "user-123",
  "client_id": "orders-web",
  "scope": "orders:read",
  "aud": ["orders-api"]
}
```

Token có thể hợp lệ, nhưng RS vẫn cần kiểm tra từng điều kiện.

| Kiểm tra | Câu hỏi | Tình huống từ chối |
| --- | --- | --- |
| **Active** | Token còn hoạt động không? | `active: false` |
| **Audience** | Token dành cho API này không? | `aud=["billing-api"]` khi gọi Orders API |
| **Scope** | Token được cấp quyền thao tác này không? | `orders:read` nhưng gọi `DELETE /orders/123` |
| **Subject/client** | Chủ thể nào đang yêu cầu? | Token cấp cho workload khác |
| **Object-level authorization** | Chủ thể có quyền với bản ghi này không? | `user-123` đọc đơn hàng của `user-456` |
| **Tenant boundary** | Token/chủ thể được thao tác trong tenant này không? | Client tenant A truy cập tenant B |
| **Chính sách nghiệp vụ** | Có ràng buộc bổ sung không? | Đơn hàng đã khóa, không được cập nhật |

### 6.1. Audience ngăn token dùng sai API

Một token có `aud=["orders-api"]` được thiết kế cho Orders API. Billing API phải từ chối token đó ngay cả khi introspection cho kết quả `active: true`.

AS có thể dùng **Resource Indicators** theo RFC 8707 để client yêu cầu token cho resource cụ thể lúc cấp. Hợp đồng giữa AS và RS phải xác định audience nào được chấp nhận, cách chuẩn hóa định danh API và xử lý khi thiếu metadata.

Nếu hệ thống yêu cầu kiểm tra `aud` nhưng introspection không trả trường này, RS **không được tự giả định audience hợp lệ**. Cần thay đổi hợp đồng AS/RS hoặc chọn phương thức xác minh khác có căn cứ đủ tin cậy.

### 6.2. Scope không thay thế quyền đối với dữ liệu cụ thể

Scope `orders:read` chỉ thể hiện loại hành động được cấp. Nó không tự cho phép đọc mọi đơn hàng trong hệ thống.

Ví dụ:

```text
token: active=true, scope=orders:read, aud=orders-api, sub=user-123
request: GET /v1/orders/456
order#456.owner_id = user-456
result: DENY
```

Ngay cả khi token active, audience đúng và scope đủ, RS phải từ chối vì `user-123` không có quyền đọc đơn hàng của `user-456` theo chính sách ví dụ.

Điều này đặc biệt quan trọng đối với API đa tenant. Cần kiểm tra `tenant_id` tại tầng truy vấn hoặc policy gần tài nguyên, không chỉ đặt filter ở frontend.

### 6.3. Token của client credentials không tự đại diện người dùng

Với OAuth 2.0 Client Credentials Grant, token đại diện quyền của **client/workload** theo hợp đồng AS. Trường `sub` có thể không có hoặc biểu diễn service principal. RS không nên mặc định mọi token đều đại diện người dùng cuối.

Ví dụ Inventory Worker có scope `orders:read` để tổng hợp báo cáo theo tenant được cấp. RS phải kiểm tra quyền của client tương ứng, thay vì tạo một user giả định từ `client_id` rồi cấp toàn bộ quyền người dùng.

## 7. Thuật toán kiểm tra tại Resource Server

Một pipeline xử lý thực dụng:

```mermaid
flowchart TD
    A["API request vào RS"] --> B{"Bearer token hợp lệ về cú pháp?"}
    B -->|Không| U["401 Unauthorized"]
    B -->|Có| C{"Có metadata đã xác minh còn hạn?"}
    C -->|Có| D["Đọc cache an toàn"]
    C -->|Không| E["Introspect với AS tin cậy"]
    E --> F{"Introspection hoàn tất và hợp lệ?"}
    F -->|Không, lỗi mạng/protocol| S["503 hoặc lỗi tạm thời; không cấp quyền"]
    F -->|Có| D
    D --> G{"active=true, audience đúng?"}
    G -->|Không| U
    G -->|Có| H{"Scope đủ?"}
    H -->|Không| V["403 Forbidden"]
    H -->|Có| I{"Policy tài nguyên/tenant cho phép?"}
    I -->|Không| V
    I -->|Có| J["Chạy business handler và trả dữ liệu"]
```

Ví dụ pseudocode:

```text
function handleGetOrder(request):
    bearerToken = parseSingleBearerToken(request.Authorization)
    if bearerToken is missing_or_malformed:
        return unauthorized()

    evidence = introspectOrReadValidCache(bearerToken)
    if evidence is unavailable_or_untrusted:
        return temporarilyUnavailable()   # không suy ra token hợp lệ

    if evidence.active is not true:
        return unauthorized()

    if not audienceContains(evidence.aud, "orders-api"):
        return unauthorized()

    if not splitScopes(evidence.scope).contains("orders:read"):
        return forbidden()

    order = orders.findById(request.path.orderId)
    if order does not exist:
        return notFound()

    if not policy.canReadOrder(
        principal = trustedIdentity(evidence.sub, evidence.client_id),
        order = order,
        tenant = order.tenantId
    ):
        return forbiddenOrConcealedNotFound()

    return ok(order)
```

Đây là **pseudocode khái niệm**, không phải hàm chuẩn của thư viện cụ thể. `audienceContains` phải xử lý đúng định dạng trả về theo hợp đồng AS; `splitScopes` tách các scope **theo dấu cách** khi `scope` là chuỗi của RFC 7662, không dùng phép tìm substring. `trustedIdentity` không được tự biến một `client_id` thành tài khoản người dùng có quyền cao.

Trong production, thứ tự tra cứu bản ghi và phân quyền có thể được tối ưu để tránh rò rỉ sự tồn tại tài nguyên; phải bảo đảm truy vấn dữ liệu chỉ có side effect khi đã qua kiểm tra cần thiết. Không cho phép logic truy cập nằm rải rác mà bỏ sót endpoint mới.

## 8. RS nên trả lỗi HTTP như thế nào?

Với bearer token, **RFC 6750** mô tả cơ chế phản hồi qua `WWW-Authenticate: Bearer`. Các trường hợp phổ biến:

| Tình huống | Phản hồi API thường gặp | Lưu ý |
| --- | --- | --- |
| Thiếu bearer token ở endpoint bắt buộc xác thực | `401 Unauthorized` | Kèm challenge `WWW-Authenticate: Bearer` |
| Token sai, hết hạn, thu hồi, không được chấp nhận | `401 Unauthorized` | Có thể dùng `error="invalid_token"` |
| Token hợp lệ nhưng thiếu scope | `403 Forbidden` | Có thể dùng `error="insufficient_scope"` và scope yêu cầu |
| Token active nhưng sai audience | Từ chối, thường `401` với `invalid_token` theo chính sách API | Không chuyển thành quyền của API hiện tại |
| Token hợp lệ nhưng không được phép truy cập bản ghi | `403 Forbidden` hoặc `404 Not Found` nếu cần che sự tồn tại | Quyết định theo contract và chính sách rò rỉ thông tin |
| RS không thể xác minh do AS timeout, không có cache hợp lệ | Thường `503 Service Unavailable` | **Không phải** bằng chứng token sai hay đúng |
| RS tự xác thực tới introspection endpoint thất bại | Lỗi vận hành/cấu hình; trả lỗi tạm thời | Không chuyển lỗi này thành quyền truy cập |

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

Phản hồi lỗi nên đủ để client biết cách khắc phục nhưng không tiết lộ chi tiết token của người khác, trạng thái grant bí mật hoặc cấu trúc kho dữ liệu. Với request thiếu credential, challenge nên tránh mã `error` không cần thiết theo hướng dẫn RFC 6750. Mã `400 Bad Request` cũng có thể phù hợp với `invalid_request` trong các trường hợp bearer token được gửi sai quy tắc.

**Phân biệt rõ trách nhiệm:** mã HTTP của **introspection endpoint** và mã HTTP mà **Resource Server trả cho Client** thuộc hai giao tiếp khác nhau. Ví dụ AS có thể trả HTTP 200 cùng `active: false`; RS chuyển thành HTTP 401 khi xử lý API request.

## 9. Cache introspection mà không mất khả năng kiểm soát

Nếu RS gọi AS cho mọi request, độ trễ và tải introspection tăng theo lượng API traffic. RS thường cache **kết quả xác minh** trong thời gian ngắn. Cache là một quyết định bảo mật, không chỉ là tối ưu hiệu năng.

### 9.1. Cache cái gì và dùng khóa nào?

Cache có thể lưu metadata đã xác minh: `active`, `aud`, `scope`, `client_id`, `sub`, `exp` và một số trường mà policy cần. Chỉ lưu trường tối thiểu, bảo vệ dữ liệu cache và đặt TTL.

Không dùng raw bearer token làm key hiển thị trong Redis monitoring hoặc log. Có thể dẫn xuất khóa bằng `HMAC(secret_cache, raw_token)`, kết hợp định danh AS/RS và phiên bản chính sách:

```text
cache_key =
  "introspect:" +
  authorization_server_id + ":" +
  resource_server_id + ":" +
  policy_version + ":" +
  hex(HMAC_SHA256(cache_secret, raw_access_token))
```

Đây là mô hình triển khai; HMAC secret phải được giữ bí mật và quản lý rotation. Nếu cùng token được chấp nhận bởi nhiều RS, không tự chia sẻ kết quả cache không có ràng buộc ngữ cảnh, nhất là khi AS giới hạn metadata theo caller của introspection.

### 9.2. Giới hạn TTL bằng thời hạn token

Với kết quả `active: true` và `exp` có giá trị, TTL hiệu quả có thể tính:

```text
remaining = exp - trusted_now - clock_safety_margin
cache_ttl = max(0, min(configured_positive_ttl, remaining))
```

Ví dụ: TTL cấu hình 20 giây nhưng token chỉ còn 7 giây thì cache không được tiếp tục dùng trong 20 giây. Nếu `exp` không có trong response, RS phải tuân theo chính sách TTL dựa trên hợp đồng AS và giới hạn rủi ro; không coi metadata thiếu hạn dùng nghĩa là token không bao giờ hết hạn.

**Cache `active: false`** có thể hữu ích khi bị tấn công bằng token sai, nhưng nên rất ngắn và cân nhắc trường hợp cấp token mới chưa kịp đồng bộ tới nút introspection.

**Không cache timeout/5xx/protocol error như kết quả `active: true`.** Lỗi mạng không tương đương với xác nhận token còn hiệu lực.

### 9.3. Cửa sổ trễ thu hồi

Giả sử AS phát hành token sống 15 phút. RS introspect lúc `10:00:00`, được `active: true` và cache 15 giây. AS thu hồi token lúc `10:00:01`.

Nếu không có cơ chế xóa cache, request vào RS lúc `10:00:02` **có thể còn được chấp nhận** bằng kết quả cache cũ. Sau khi cache hết hạn, RS cần introspect lại và nhận `active: false` nếu trạng thái đã đồng bộ.

Thời gian trễ thực tế còn phụ thuộc replica, sự kiện invalidation và thời điểm request. Vì vậy không nên tuyên bố “opaque token bị thu hồi là RS chặn lập tức” khi kiến trúc có cache.

Giải pháp tùy mức rủi ro:

- TTL ngắn hơn cho thao tác có tác động lớn.
- Phát sự kiện revoke để chủ động invalidate cache tại các RS.
- Đọc trạng thái nhất quán hơn cho endpoint nhạy cảm.
- Tái introspect tại thời điểm quyết định nhạy cảm theo policy đã thiết kế.

Cần xác định **giới hạn trễ thu hồi** trong yêu cầu hệ thống, thử nghiệm bằng đo đạc và có phương án khi sự kiện invalidation đến chậm/mất.

## 10. Resource Server hoạt động khi AS lỗi như thế nào?

Opaque token tạo sự phụ thuộc: nếu không có kết quả cache hợp lệ, RS thường phải liên hệ AS để xác minh token. Đây là một phần của **critical path** của API.

### Phân loại sự cố

| Sự cố | RS có biết token hợp lệ không? | Cách xử lý an toàn |
| --- | --- | --- |
| AS trả `active: false` hợp lệ | Biết token không hoạt động | Từ chối |
| AS trả `active: true` có metadata đủ điều kiện | Có căn cứ xác minh | Tiếp tục kiểm tra audience/scope/policy |
| AS timeout/connection refused | Không có xác minh mới | Dùng cache còn hạn theo chính sách, nếu không có thì từ chối tạm thời |
| AS trả JSON sai hoặc thiếu `active` | Không có kết quả hợp lệ | Không tự cho qua |
| Credential introspection của RS hết hạn/sai | RS không xác thực được với AS | Báo sự cố, sửa cấu hình/rotation, không cho qua |
| Token store phía AS chưa thấy token mới vì replica chậm | Có thể trả `active: false` theo trạng thái RS nhìn thấy | Từ chối; giải quyết vấn đề consistency ở kiến trúc AS |
| Cache kết quả active đã hết TTL | Bằng chứng cũ không đủ theo chính sách | Introspect lại hoặc trả lỗi tạm thời |

**Fail closed** là mặc định: khi không thể xác minh và không có bằng chứng còn hiệu lực, RS không cấp quyền truy cập. Nếu một hệ thống chủ động dùng cache đã quá TTL khi outage, đó là ngoại lệ **chấp nhận rủi ro được thiết kế riêng**, cần giới hạn tài nguyên, thời gian, giám sát và phê duyệt; không phải hành vi mặc định của OAuth hay introspection.

### Khả năng chịu lỗi ở mức kỹ thuật

1. Đặt **timeout** có giới hạn cho kết nối và phản hồi introspection, phù hợp SLA của API.
2. Dùng **connection pool**, giới hạn concurrent requests, **circuit breaker** và rate limit để tránh RS làm AS quá tải.
3. Retry chỉ khi phù hợp với loại lỗi, có **backoff và jitter**, giới hạn số lần; tránh retry liên tục khiến timeout lan sang mọi API request.
4. Dùng cache còn hợp lệ, áp dụng **single-flight/request coalescing** cho nhiều request cùng token để tránh cùng introspect một token.
5. Triển khai AS nhiều instance, endpoint HA và kho trạng thái dùng chung; xác định yêu cầu consistency cho token mới phát hành và vừa thu hồi.
6. Theo dõi độ trễ đầu cuối từ API request đến quyết định cấp quyền, không chỉ thời gian phản hồi AS.

Không đặt retry đồng loạt không giới hạn trên tất cả RS instance. Hệ thống có thể tự gây “retry storm” và làm AS hồi phục chậm hơn.

## 11. Triển khai kiểm tra token ở API Gateway hay từng service?

Một hệ thống có thể có Gateway, Orders API, Billing API và các microservice. Đâu là Resource Server?

**Resource Server là vai trò bảo vệ tài nguyên**, không nhất thiết là một máy vật lý. Một API gateway có thể đảm nhận bước xác minh đầu vào; tuy nhiên service xử lý dữ liệu vẫn cần bảo đảm quyền phù hợp với tài nguyên nó cung cấp.

```mermaid
flowchart LR
    C["Client + opaque access token"] --> G["API Gateway: kiểm tra token sơ bộ"]
    G --> O["Orders API: quyền orders + từng đơn hàng"]
    G --> B["Billing API: quyền billing + từng hóa đơn"]
    G --> R["Reports API: quyền reports + tenant"]
    G --> AS["Authorization Server: introspection"]
```

### Kiến trúc A — RS tự introspect

Mỗi API gọi AS hoặc cache kết quả introspection riêng. Ưu điểm: chính sách audience và scope nằm gần API; service tự bảo vệ trước bypass Gateway. Nhược điểm: nhiều service cùng quản lý credential introspection, cache và client library; dễ tăng tải AS.

### Kiến trúc B — Gateway introspect, chuyển ngữ cảnh tin cậy

Gateway xác minh token, sau đó chuyển các thuộc tính xác thực đến service qua **kênh nội bộ đã xác thực** và cách đóng gói chống giả mạo (ví dụ service mesh/mTLS, header được gateway ghi đè sau khi xóa header do client gửi hoặc assertion đã ký). Ưu điểm: tập trung một phần logic xác minh. Rủi ro: service tin header mà client có thể tự đặt, đường đi bypass gateway hoặc metadata bị dùng sai audience.

Nếu chọn mô hình này, mỗi service vẫn cần:

- Chỉ chấp nhận ngữ cảnh do thành phần tin cậy gửi đến; xác thực kết nối và ràng buộc nguồn.
- Kiểm tra scope/audience hoặc thuộc tính tương đương theo hợp đồng riêng của service.
- Thực thi phân quyền trên bản ghi/tenant, không giao toàn bộ quyền nghiệp vụ cho Gateway.
- Xác định rõ lúc nào service phải tự introspect hoặc xác thực assertion nội bộ.

Một số hệ thống dùng kết hợp: gateway kiểm tra sơ bộ và service tự xác minh ở thao tác nhạy cảm. Quyết định phụ thuộc trust boundary, tải và khả năng vận hành.

## 12. Nhiều Resource Server dùng chung một Authorization Server

Giả sử một AS cấp token cho Orders API và Billing API:

| RS | Audience được chấp nhận | Scope minh họa |
| --- | --- | --- |
| Orders API | `orders-api` | `orders:read`, `orders:write` |
| Billing API | `billing-api` | `invoices:read`, `invoices:pay` |

Một token có `active: true` và `aud=["orders-api"]` không được sử dụng ở Billing API. Thậm chí token có `scope="invoices:read"` nhưng audience sai cũng không đủ điều kiện.

Nếu chấp nhận nhiều audience, AS và các RS cần thiết kế rõ phạm vi token vì **token dùng tại nhiều API tăng tác động khi bị lộ**. Với OAuth 2.0 Resource Indicators, client có thể xin access token riêng cho từng resource được phép, thay vì phát token rộng cho mọi API.

**Không chuyển tiếp bearer token tùy tiện giữa các service.** Khi Orders API gọi Billing API, cần xác định cơ chế đúng: Orders API có credential riêng để xin token với audience Billing, hoặc cơ chế token exchange/delegation nếu cần bảo toàn ngữ cảnh người dùng và các bên đều hỗ trợ. Chuyển nguyên token Orders sang Billing có thể tạo lỗi audience hoặc rủi ro confused deputy.

### Multi-tenant và phân quyền object-level

Một token dành cho Reports API có `scope="reports:read"` không đủ để chứng minh client được đọc mọi tenant. RS phải ánh xạ danh tính đã xác minh tới tenant/đơn vị nghiệp vụ theo policy, và thực hiện lọc dữ liệu ở server.

Ví dụ khi client gọi `GET /reports?tenant=B`, tham số `tenant=B` là **yêu cầu truy cập**, không phải bằng chứng được ủy quyền. RS cần kiểm tra client/subject có thực sự được đọc tenant B.

## 13. RS với opaque token khác RS với JWT như thế nào?

| Khía cạnh | Opaque access token + introspection | JWT access token xác minh cục bộ |
| --- | --- | --- |
| RS hiểu nội dung token? | Không; metadata đến từ AS qua introspection/cơ chế tra cứu tin cậy | Có thể đọc claims sau khi kiểm chứng chữ ký và chính sách |
| Cách kiểm tra hiệu lực | Gọi introspection hoặc dùng metadata đã được cache hợp lệ | Kiểm chứng signature, issuer, audience, `exp`, `nbf`, thuật toán và claim |
| Phụ thuộc mạng trên mỗi request | Có thể có, khi cache miss | Thường không cần gọi AS nếu đủ khóa/config để xác minh |
| Thu hồi trước hạn | AS thay đổi trạng thái, nhưng RS cache có thể làm chậm hiệu lực | Thường cần TTL ngắn, denylist hoặc một bước tra cứu bổ sung |
| Nguy cơ sai cấu hình | RS tin `active: true` mà bỏ qua scope/aud; cache quá lâu; lỗi AS fail open | RS chấp nhận sai thuật toán/issuer/audience; khóa cũ; claim không hợp lệ |
| Chi phí vận hành | HA, latency, token store, introspection credential và cache | Phân phối/rotation khóa ký, chính sách claim và xử lý revocation |
| Chịu lỗi | RS có thể cần AS khi cache miss | RS vẫn xác minh được khi AS tạm lỗi nếu khóa/config còn tin cậy |

Cần nhớ: **JWT không đồng nghĩa “không có trạng thái ở toàn hệ thống”**. Một hệ thống dùng JWT có thể duy trì danh sách thu hồi hoặc trạng thái phiên; còn opaque token không tự động an toàn nếu RS tin sai audience/scope hoặc cache vô hạn.

Với JWT, tiêu chuẩn phù hợp cho JWT access token là **RFC 9068**. Với opaque token và introspection, trọng tâm là **RFC 7662**. RS cần biết token type được hỗ trợ và áp dụng đúng cơ chế xác minh theo hợp đồng, không tự thử từng decoder cho mọi chuỗi nhận được.

## 14. Bảo mật Resource Server

### 14.1. Chống đánh cắp và sử dụng lại bearer token

Bearer token là credential có thể bị lạm dụng nếu bị sao chép. RS nên:

- Sử dụng TLS đầu cuối tại các điểm tin cậy thích hợp và hạn chế traffic nội bộ không được bảo vệ.
- Loại bỏ token khỏi access log, analytics, APM và error report.
- Giới hạn quyền truy cập vào introspection metadata cache và cấu hình credential RS.
- Kiểm soát CORS, CSRF và nơi lưu token ở client theo kiểu ứng dụng; **CORS không thay thế xác thực token**.
- Rate limit API, đặc biệt với endpoint tốn tài nguyên hoặc nhạy cảm.
- Giảm kích thước phản hồi lỗi để không tiết lộ sự tồn tại hoặc metadata token của người khác.

### 14.2. Token ràng buộc người gửi (sender-constrained)

Nếu AS cấp token có ràng buộc người gửi, RS còn phải xác minh bằng chứng tương ứng:

- **mTLS-bound access token:** RS đối chiếu ràng buộc chứng chỉ client trong thông tin token với chứng chỉ từ kết nối TLS đã được xác thực theo hợp đồng. RFC 8705 định nghĩa cơ chế.
- **DPoP-bound access token:** RS kiểm tra DPoP proof (chữ ký, binding với access token, phương thức, URI, thời điểm, chống replay và các điều kiện profile) theo RFC 9449.

Chỉ xác minh `active: true` mà bỏ qua sender constraint có thể biến token có bảo vệ ràng buộc thành bearer token yếu hơn dự định. Việc chọn cơ chế sender-constrained phải được triển khai nhất quán ở AS, client, gateway và RS.

### 14.3. Tránh sai lầm phân quyền phổ biến

| Lỗi | Hậu quả | Cách phòng |
| --- | --- | --- |
| Chỉ kiểm tra có `Authorization` header | Token giả cũng được chấp nhận | Bắt buộc xác minh token |
| Tin vào một chuỗi opaque decode được | Nhận claim không đáng tin | Chỉ tin introspection từ AS |
| Bỏ qua audience | Token của API A dùng được tại API B | Ràng buộc và kiểm tra audience |
| So scope bằng substring | Có thể hiểu sai quyền | Tách scope thành token riêng biệt |
| Chỉ kiểm tra scope, không kiểm tra object/tenant | IDOR/BOLA, đọc dữ liệu trái phép | Policy trên từng tài nguyên |
| Cache introspection không giới hạn | Token thu hồi vẫn được dùng lâu | TTL chặn bởi `exp`, invalidation |
| AS timeout thì tiếp tục cho qua | Request chưa xác minh vẫn thành công | Fail closed khi không có cache hợp lệ |
| Service tin header principal do client tự gửi | Giả mạo danh tính nội bộ | Trust boundary, xác thực nguồn, xóa/ghi đè header |
| Log bearer token hoặc introspection secret | Rò rỉ credential | Mask/redact, quyền truy cập log |
| Dùng token của workload như user token | Lẫn quyền dịch vụ và quyền người dùng | Thiết kế principal theo grant và hợp đồng AS |

## 15. Kiểm thử và quan sát RS trong thực tế

### 15.1. Các trường hợp kiểm thử tối thiểu

Giả sử `GET /v1/orders/123` yêu cầu `aud=orders-api`, `scope=orders:read` và chủ thể có quyền đọc order 123:

| Tình huống thử | Kết quả kỳ vọng |
| --- | --- |
| Không có bearer token | `401` |
| Token ngẫu nhiên không tồn tại | AS trả `active:false`; RS trả `401` |
| Token đã hết hạn hoặc bị thu hồi | RS từ chối |
| Token active, scope `orders:write` nhưng thiếu `orders:read` | `403` |
| Token active, audience `billing-api` | RS từ chối |
| Token active, scope/audience hợp lệ nhưng không sở hữu order 123 | `403` hoặc `404` theo policy |
| Token active, caller có quyền đọc order 123 | `200` và dữ liệu đúng phạm vi |
| AS trả HTTP `200` nhưng không có trường `active` | RS coi introspection không hợp lệ, không cho qua |
| AS trả HTTP `503` hoặc timeout, không có cache hợp lệ | RS không cấp quyền; thường trả `503` |
| Token vừa bị thu hồi, RS đang cache `active:true` | Hành vi theo TTL/invalidation đã tài liệu hóa và được đo |
| Header chứa hai bearer token mâu thuẫn | RS từ chối request |
| Gateway gửi `X-User-Id` nhưng request bypass gateway | Service không tin header không được bảo vệ |

Các trường hợp kiểm thử này giúp phát hiện sai sót ở **biên tin cậy**, nơi nhiều lỗi phân quyền thực tế xuất hiện.

### 15.2. Chỉ số vận hành nên theo dõi

- Số lượng API request theo mã `401`, `403`, `503` và endpoint.
- Tỷ lệ introspection thành công, `active:false`, timeout, `5xx`, lỗi client authentication của RS.
- p50/p95/p99 latency của introspection và tổng thời gian xử lý API.
- Cache hit/miss, TTL hiệu quả, số cache entry bị invalidate do thu hồi.
- Tỷ lệ từ chối do audience, scope và object-level policy (không chứa dữ liệu riêng tư).
- Độ trễ từ khi AS thu hồi token đến khi RS chặn token, kể cả khi nhiều instance và cache.
- Lượng request đồng thời tới AS, queue depth, circuit breaker state và retry rate.

Metric và trace cần có **cardinality có kiểm soát**. Không đưa token gốc, client secret hoặc ID nhạy cảm vào metric label. Có thể dùng request ID hoặc fingerprint dẫn xuất một chiều để tương quan sự cố theo chính sách bảo mật.

## 16. Tình huống tổng hợp: Orders API và Billing API

**Bối cảnh:** Một ứng dụng web có quyền đọc đơn hàng của `user-123`, được AS cấp opaque access token:

```text
active    = true
client_id = orders-web
sub       = user-123
scope     = orders:read
aud       = [orders-api]
expires   = 15 phút kể từ khi phát hành
```

**Chuỗi sự kiện:**

1. Client gọi `GET https://orders.example.test/v1/orders/123` với bearer token.
2. Orders API introspect qua HTTPS bằng credential riêng của RS và nhận `active: true` cùng metadata.
3. Orders API xác minh `aud=orders-api`, scope `orders:read` và đơn hàng 123 thuộc `user-123`. API trả dữ liệu.
4. Client thử dùng **cùng token** tại `https://billing.example.test/v1/invoices`. Billing API từ chối vì token không có audience `billing-api`.
5. Client thử đọc `/v1/orders/456` thuộc `user-456`. Orders API từ chối do **thiếu quyền trên bản ghi**, dù `active`, `aud` và `scope` vẫn hợp lệ.
6. AS thu hồi token sau sự cố mất thiết bị. Nếu Orders API vừa cache kết quả active trong 10 giây, yêu cầu tiếp theo **có thể** còn được chấp nhận trong khoảng cache chưa hết hạn, trừ khi đã invalidate.
7. Khi cache hết TTL, Orders API introspect lại và nhận `active: false`. API trả `401`; nếu lúc đó AS timeout và không có cache còn hạn, Orders API không cho qua và trả lỗi tạm thời.

Tình huống này minh họa ba trách nhiệm khác nhau: **AS quyết định hiệu lực token**, **RS xác minh token và audience/scope**, còn **RS hoặc hệ thống policy nghiệp vụ quyết định quyền đối với từng bản ghi**. Cache và tính nhất quán dữ liệu quyết định độ cập nhật của bằng chứng mà RS đang sử dụng.

## 17. Ghi nhớ

**Resource Server bảo vệ tài nguyên, không chỉ kiểm tra token.** Với opaque access token, RS cần lấy kết quả xác minh từ Authorization Server đáng tin cậy (thường qua RFC 7662 introspection), phân biệt `active: false` với lỗi mạng và tiếp tục kiểm tra **audience, scope, chủ thể/client và quyền trên tài nguyên**.

Một RS an toàn cần có **HTTPS, quản lý credential introspection, cache TTL có giới hạn, khả năng thu hồi, fail-closed, chống giả mạo ngữ cảnh nội bộ, giám sát và xử lý sự cố**. Các yếu tố này phải hoạt động cùng nhau; bỏ qua một lớp có thể khiến token hợp lệ cho một mục đích bị sử dụng ở nơi khác hoặc với quyền rộng hơn dự định.

### Tài liệu chuẩn để đọc thêm

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): vai trò Resource Server và OAuth authorization.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): truyền bearer token và thông báo lỗi tại RS.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): kiểm tra trạng thái và metadata của access token.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): thu hồi token từ phía AS.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): giới hạn audience của token theo resource.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): cách RS xử lý access token có dạng JWT.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): access token ràng buộc chứng chỉ.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): sender-constrained tokens và xác minh DPoP proof.
