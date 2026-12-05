# Kiểm tra token hợp lệ trong hệ thống opaque access token

Một ứng dụng có thể gửi chuỗi access token hợp lệ về mặt cú pháp nhưng **không còn quyền truy cập API**: token đã hết hạn, bị thu hồi, dành cho Resource Server khác hoặc không có scope yêu cầu. Vì vậy, **kiểm tra token hợp lệ** (*token validation*) là công việc bắt buộc trước khi Resource Server xử lý request có yêu cầu xác thực.

Trong OAuth 2.0, **opaque access token** là token mà client và Resource Server **không được dựa vào cấu trúc chuỗi để tự suy diễn nội dung hoặc hiệu lực**. Để xác minh, Resource Server cần hỏi **Authorization Server** qua **OAuth 2.0 Token Introspection (RFC 7662)**, hoặc sử dụng cơ chế tra cứu trạng thái đáng tin được hệ thống thiết kế. Đây là khác biệt cốt lõi so với JWT access token ký số, vốn có thể được xác minh chữ ký và claims ngay tại API.

Bài học thuộc chương **Định dạng opaque token**, tập trung vào câu hỏi: **Resource Server cần thực hiện những phép kiểm tra nào để xác nhận một opaque token thực sự còn hiệu lực và có thể được dùng cho request hiện tại?** Nội dung cũng đề cập scope, audience, thời hạn, thu hồi, caching và khả năng chịu lỗi để xây dựng hệ thống xác minh token an toàn.

## 1. “Token hợp lệ” thực sự có nghĩa gì?

Giả sử một client gọi:

```http
GET /v1/orders/ord-123 HTTP/1.1
Host: api.orders.example
Authorization: Bearer opq_7p8XcN4v...opaque...
```

Để đưa ra quyết định, cần phân biệt hai tầng:

**Tầng 1 — Token validation:** Resource Server cần biết token có được một Authorization Server tin cậy công nhận không, còn hoạt động không, có dành cho API này không, có thỏa các ràng buộc về thời gian và cách sử dụng không.

**Tầng 2 — Request authorization:** Khi token đã hợp lệ, Resource Server tiếp tục kiểm tra client/chủ thể có scope tương ứng và thực sự được truy cập **đơn hàng `ord-123`** theo chính sách quyền của hệ thống hay không.

Một token **`active: true` chưa đủ để kết luận ALLOW**. Tương tự, chủ thể là chủ sở hữu đơn hàng cũng không được truy cập bằng token giả, hết hạn hoặc có audience của API khác.

### 1.1. Các câu hỏi cần trả lời trước khi cho phép truy cập

| Điều kiện | Câu hỏi | Nguồn xác minh |
| --- | --- | --- |
| Nguồn phát hành đáng tin | Token được hệ thống AS mà API tin cậy xác minh chứ? | Kênh introspection tin cậy, cấu hình issuer/AS |
| Trạng thái | Token có đang hoạt động? | `active` trong kết quả introspection hoặc trạng thái có thẩm quyền |
| Audience | Token được dự định dùng cho API hiện tại? | `aud` hoặc ràng buộc tương đương theo hợp đồng AS–RS |
| Scope | Token có quyền cho loại thao tác yêu cầu? | `scope` đã xác minh |
| Thời gian | Token chưa hết hạn/chưa vượt giới hạn đã định? | Trạng thái AS, `exp` nếu có, các quy tắc thời gian |
| Chủ thể/client | Token đại diện cho subject/client nào? | `sub`, `client_id` hoặc nguồn tin cậy phù hợp |
| Ràng buộc người trình token | Token có yêu cầu mTLS/DPoP hoặc điều kiện khác không? | Metadata/binding được xác minh và bằng chứng tương ứng |
| Quyền tài nguyên | Subject/client được truy cập bản ghi cụ thể không? | ACL, RBAC/ABAC/ReBAC, tenant và chính sách nghiệp vụ |

Không phải mọi trường trong bảng đều là trường bắt buộc của **mỗi phản hồi introspection**. Nhưng **mọi điều kiện mà API cần để ra quyết định phải có bằng chứng đáng tin**, nếu thiếu thì từ chối.

## 2. Vì sao không thể xác minh opaque token bằng cách đọc chuỗi?

Một opaque token có thể là chuỗi tham chiếu ngẫu nhiên, chẳng hạn:

```text
opq_7p8XcN4vQz5b2...opaque-random-value...
```

Authorization Server có thể dùng giá trị đó để tìm bản ghi phía server:

```text
Token lookup key
    |
    v
Authorization Server / Token Store
    |-- client_id: reporting-client
    |-- subject: user-42
    |-- audience: https://api.orders.example
    |-- scope: orders.read
    |-- expires_at: ...
    |-- state: active / revoked
```

Đây là **mô hình lưu trữ minh họa**, không phải định dạng chuẩn bắt buộc. Một AS có thể lưu hash token, dùng kho phân tán hoặc một định dạng nội bộ không công khai.

Những điều **không chứng minh** opaque token hợp lệ:

- Chuỗi có độ dài “trông đúng”, tiền tố `opq_` hoặc chỉ gồm ký tự Base64URL.
- Token có hai dấu chấm hoặc giống JWT về hình dạng.
- Client giải mã được một phần chuỗi và đọc thấy `scope` hoặc `sub`.
- Token từng hoạt động trước đây nhưng không có kết quả xác minh còn hạn.
- Token không có `exp` trong chuỗi nên được suy ra là không hết hạn.

**Opaque** mô tả ranh giới xử lý: bên nhận không biết hoặc không nên sử dụng cấu trúc nội bộ để ra quyết định. Nó không đồng nghĩa token luôn là chuỗi ngẫu nhiên hoàn toàn, cũng không tự bảo đảm token được tạo an toàn. **Authorization Server phải phát hành token có tính khó đoán/không thể giả mạo theo cơ chế được triển khai**; Resource Server phải xác minh trạng thái qua nguồn tin cậy.

### 2.1. Không tin định dạng, nhưng vẫn phải lọc input

Resource Server nên kiểm tra token có mặt, đúng sơ đồ `Bearer`, không vượt kích thước và không gây lỗi khi xử lý. Đây là **kiểm tra cú pháp và giới hạn tài nguyên**, không thay thế validation.

Ví dụ:

```text
"opq_abc..."     -> Có thể hợp cú pháp, nhưng chưa biết còn hiệu lực
"anything"       -> Chuỗi bất kỳ, không được cấp quyền
""               -> Không có credential hợp lệ
"Bearer Bearer"  -> Header/token malformed
```

Đừng dùng quy tắc độ dài, prefix hay regex của một triển khai AS để **tự cấp quyền**. Nếu cần chặn input xấu trước introspection để giảm tải, hãy coi đó là bước lọc nhằm **từ chối sớm**, không phải cơ chế chứng thực.

## 3. Luồng xác minh bằng OAuth 2.0 Token Introspection

**RFC 7662** chuẩn hóa cách một thành phần được ủy quyền hỏi Authorization Server về trạng thái và metadata của token.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant RS as Resource Server
    participant AS as Authorization Server
    C->>RS: GET /orders/ord-123 + Bearer opaque token
    RS->>RS: Kiểm tra route/header và cache
    opt Cache miss hoặc cần trạng thái mới
        RS->>AS: POST /introspect, xác thực RS
        AS->>AS: Tra token, hạn, thu hồi, policy
        AS-->>RS: active + metadata được phép tiết lộ
    end
    RS->>RS: Kiểm tra active, aud, scope, exp, binding
    alt Token không hợp lệ hoặc sai phạm vi
        RS-->>C: 401 / 403 theo nguyên nhân
    else Token và scope hợp lệ
        RS->>RS: Kiểm tra quyền trên ord-123
        alt Có quyền tài nguyên
            RS-->>C: 200 OK
        else Không có quyền tài nguyên
            RS-->>C: 403 / 404 theo chính sách
        end
    end
```

### 3.1. Request introspection

Ví dụ Resource Server dùng một client credential được AS cấp:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example
Authorization: Basic <resource-server-credentials>
Content-Type: application/x-www-form-urlencoded

token=opq_7p8XcN4vQz5b2...opaque...&token_type_hint=access_token
```

Các điểm quan trọng:

1. `POST` với nội dung kiểu **`application/x-www-form-urlencoded`** theo RFC 7662; token cần được encode đúng quy tắc form.
2. `token` là tham số bắt buộc chứa token cần tra cứu.
3. `token_type_hint` là gợi ý tùy chọn (ví dụ `access_token`), **không phải bằng chứng token đúng loại**.
4. Resource Server phải **xác thực với AS bằng cơ chế được phép**, như confidential client authentication hoặc mTLS, và chỉ được nhận metadata trong phạm vi cho phép.
5. Endpoint introspection phải là **URL đáng tin cậy được cấu hình từ trước**, không phải URL lấy từ header/token do client gửi.
6. Dùng **HTTPS/TLS**, kiểm tra chứng chỉ và giới hạn timeout. Không đặt Bearer token hoặc thông tin xác thực RS trong query string hay log.

Với hệ thống có API gateway, gateway có thể đảm nhiệm introspection thay RS nếu thiết kế ranh giới tin cậy rõ ràng. Dù vậy, backend vẫn phải kiểm tra quyền tài nguyên hoặc xác minh bằng chứng đã được gateway bảo vệ.

### 3.2. Phản hồi cho token đang hoạt động

AS có thể trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "active": true,
  "token_type": "Bearer",
  "client_id": "reporting-client",
  "sub": "user-42",
  "scope": "orders.read",
  "aud": "https://api.orders.example",
  "iss": "https://auth.example",
  "exp": 1893456000
}
```

Trong đó:

| Trường | Ý nghĩa và cách dùng |
| --- | --- |
| **`active`** | Trạng thái token theo AS; **bắt buộc** trong phản hồi introspection thành công |
| **`token_type`** | Loại token, ví dụ `Bearer`; kiểm tra nếu API/hợp đồng yêu cầu |
| **`client_id`** | Client được phát hành token; không đồng nhất với Resource Owner |
| **`sub`** | Subject, thường là người dùng trong luồng có user; có thể là client ở luồng máy với máy |
| **`scope`** | Chuỗi scope được cấp, thường cách nhau bằng dấu cách |
| **`aud`** | Resource Server/token audience được dự định sử dụng |
| **`iss`** | Issuer, nếu được AS trả; có thể kiểm tra theo hợp đồng |
| **`exp`** | Mốc hết hạn theo Unix timestamp tính bằng **giây**, nếu được trả |

**Chỉ `active` là trường bắt buộc theo RFC 7662.** Các trường khác là metadata phụ thuộc vào AS, token, quyền của caller và cấu hình hệ thống. RS phải biết **trường nào là bắt buộc trong hợp đồng của API của mình**. Nếu thiếu metadata quyết định truy cập mà không có nguồn tin cậy thay thế, **không được cho phép**.

Lưu ý: header `Cache-Control: no-store` ở ví dụ là chính sách bảo vệ nội dung nhạy cảm trên đường truyền HTTP; nó **không phải chỉ thị để bỏ qua mọi thiết kế cache nội bộ của RS**. Nếu triển khai cache introspection riêng, phải thiết kế và kiểm soát cache ở tầng ứng dụng với TTL, quyền truy cập và chính sách thu hồi phù hợp.

### 3.3. Token không hoạt động

AS có thể trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
```

Các trường hợp dẫn đến kết quả không hoạt động có thể gồm token không tồn tại, hết hạn, bị thu hồi hoặc không hợp lệ trong ngữ cảnh Resource Server. AS có thể không tiết lộ lý do cụ thể nhằm tránh rò rỉ thông tin token.

**Đừng nhầm HTTP 200 với token hợp lệ.** Trạng thái của introspection request thành công và giá trị `active` của token là hai điều khác nhau:

- `HTTP 200 + {"active": true}`: token đang hoạt động theo thông tin AS, **tiếp tục** các điều kiện audience/scope/quyền.
- `HTTP 200 + {"active": false}`: **từ chối** token.
- `HTTP 200` nhưng thiếu `active` hoặc sai kiểu: phản hồi không thỏa hợp đồng, **không cấp quyền**.
- `HTTP 401` do **RS xác thực thất bại với introspection endpoint**: lỗi tích hợp/chứng thực RS, **không kết luận token người dùng sai**.
- `HTTP 5xx`, timeout hoặc lỗi TLS: thiếu bằng chứng mới, cần xử lý như **lỗi phụ thuộc**, không tự động `active: true`.

## 4. Quy trình validation theo từng lớp

Một Resource Server an toàn có thể triển khai chuỗi điều kiện theo thứ tự:

```mermaid
flowchart TD
    A[Nhận request API bảo vệ] --> B{Header Bearer hợp lệ về cú pháp?}
    B -->|Không| X[401: Không có token hợp lệ]
    B -->|Có| C[Kiểm tra cache còn hạn hoặc introspection]
    C --> D{Xác minh trạng thái đáng tin được không?}
    D -->|Không - dependency lỗi| Y[Không cấp quyền; lỗi dịch vụ phù hợp]
    D -->|Có| E{active === true?}
    E -->|Không| X
    E -->|Có| F{Audience đúng Resource Server?}
    F -->|Không| X
    F -->|Có| G{Thời hạn và binding hợp lệ?}
    G -->|Không| X
    G -->|Có| H{Đủ scope cho thao tác?}
    H -->|Không| Z[403: Insufficient scope]
    H -->|Có| I{Được quyền với tài nguyên cụ thể?}
    I -->|Không| W[403 hoặc 404]
    I -->|Có| J[ALLOW và chỉ trả dữ liệu được phép]
```

Điểm cần lưu ý là **các nhánh từ chối phải kết thúc request trước khi truy cập/ghi dữ liệu được bảo vệ**. Cache, gateway và tầng business authorization cần phối hợp sao cho một bước lỗi không khiến đường xử lý vô tình rơi vào nhánh ALLOW.

### 4.1. Kiểm tra `active` đúng kiểu

Một lỗi tinh vi trong ngôn ngữ lập trình có ép kiểu yếu:

```text
if introspection.active:
    allow  // SAI nếu "false" là chuỗi được coi truthy
```

Điều kiện cần là **giá trị JSON boolean `true`**, không phải chuỗi `"true"` hoặc một giá trị truthy bất kỳ:

```text
if introspection.active is exactly boolean true:
    continue_validation
else:
    reject_token
```

### 4.2. Kiểm tra audience độc lập với scope

Giả sử một token đang hoạt động có:

```json
{
  "active": true,
  "aud": "https://api.billing.example",
  "scope": "orders.read",
  "sub": "user-42"
}
```

Token này **không được chấp nhận tại Orders API** vì `aud` là Billing API, bất kể scope có chuỗi `orders.read`. Audience là **đích nhận token**, scope là **quyền thao tác**. Cả hai phải được so khớp theo hợp đồng rõ ràng.

Không so khớp audience bằng prefix:

```text
expected = "https://api.orders.example"
received = "https://api.orders.example.attacker.test"

received.startsWith(expected) == true   // SAI nếu dùng để cho phép
received == expected                     // Đúng ý nghĩa đối chiếu chính xác
```

Một số hợp đồng có thể cho phép nhiều audience. Khi đó RS kiểm tra **tập audience đã xác minh có chứa đúng audience được đăng ký của RS**. Nếu introspection thiếu `aud` mà API cần chứng minh điều kiện này, phải dựa vào **ràng buộc đáng tin tương đương** hoặc từ chối.

### 4.3. Kiểm tra scope chính xác

Ví dụ `GET /orders/{id}` yêu cầu `orders.read`. Kết quả introspection:

```json
{
  "active": true,
  "aud": "https://api.orders.example",
  "scope": "orders.read orders.export"
}
```

RS cần tách scope thành các phần tử độc lập và so khớp **chính xác**:

```text
required_scope = "orders.read"
granted_scopes = split_on_spaces(response.scope)

if required_scope in granted_scopes:
    continue
else:
    reject_insufficient_scope
```

**Không dùng `response.scope.includes("read")`.** Scope `orders.read.private` hoặc `billing.read` không mặc nhiên cấp `orders.read`. Với endpoint cần nhiều scope, policy phải phân biệt điều kiện **tất cả** hay **ít nhất một** scope, không áp dụng một phép kiểm tra chung thiếu rõ ràng.

### 4.4. Thời hạn và thời điểm có hiệu lực

AS thường đã cân nhắc hạn token khi trả `active`, nhưng RS vẫn phải tuân thủ những metadata và điều kiện thời gian mà hợp đồng của mình yêu cầu. Ví dụ `exp` có thể dùng để tính **giới hạn TTL cache**.

```text
exp = 1893456000  // Unix seconds
now = trusted_current_time_seconds

if now >= exp:
    reject_token
```

Không nhầm `exp` với `expires_in` (số giây còn hiệu lực khi AS cấp token). Nếu token/binding có các điều kiện thời gian bổ sung, RS kiểm tra đúng quy tắc hoặc dựa vào AS theo hợp đồng.

## 5. Scope không thay thế quyền trên bản ghi

Sau khi token được xác minh active, đúng audience, còn hạn và có scope `orders.read`, request:

```http
GET /v1/orders/ord-999 HTTP/1.1
Host: api.orders.example
Authorization: Bearer opq_7p8XcN4v...opaque...
```

vẫn phải bị từ chối nếu `user-42` không được xem `ord-999`.

Một biểu thức phân quyền tham khảo:

```text
canReadOrder(principal, order):
    return (
        principal.scopes containsExactly "orders.read"
        AND order.tenantId in principal.allowedTenants
        AND (
            order.ownerId == principal.subject
            OR sharingPolicy.isReader(principal.subject, order.id)
            OR businessPolicy.hasApprovedSupportAccess(principal, order)
        )
    )
```

Token chỉ xác nhận **giới hạn ủy nhiệm** và ngữ cảnh chủ thể. Resource Server còn phải thực thi **RBAC, ABAC, ReBAC**, ACL hoặc chính sách nghiệp vụ phù hợp. Bỏ bước này tạo lỗ hổng *Broken Object Level Authorization* (BOLA): kẻ tấn công chỉ thay ID trong URL để đọc dữ liệu của người khác.

Với multi-tenant, cần kiểm tra tenant ở nơi có thẩm quyền. **Không tin `X-Tenant-Id` do client tự gửi** làm bằng chứng chủ thể có quyền trên tenant đó.

### 5.1. So sánh kết quả ở một endpoint

| Kết quả introspection / chính sách | Kết luận |
| --- | --- |
| `active: false` | Token không hợp lệ → từ chối |
| `active: true`, `aud` của API khác | Không dành cho RS hiện tại → từ chối |
| `active: true`, audience đúng, thiếu `orders.read` | Thiếu quyền thao tác → từ chối |
| `active: true`, audience/scope đúng, subject không có quyền trên order | Thiếu quyền đối tượng → từ chối |
| `active: true`, audience/scope đúng, subject có quyền và chính sách nghiệp vụ thỏa mãn | **Cho phép** |
| Introspection lỗi, không có dữ liệu xác minh còn hạn | **Không cho phép**, xử lý như lỗi phụ thuộc |

## 6. Caching introspection: tốc độ và độ mới của trạng thái

Introspection trực tiếp trên mỗi request tạo thêm một round trip tới AS. Điều này cải thiện độ mới của trạng thái nhưng làm tăng latency và phụ thuộc vào hạ tầng AS. **Caching kết quả introspection** giúp giảm tải, song có thể trì hoãn việc phát hiện token đã bị thu hồi.

### 6.1. Một ví dụ về cửa sổ thu hồi

| Thời điểm | Sự kiện | Rủi ro |
| --- | --- | --- |
| 10:00:00 | RS introspect token, nhận `active: true` và cache 30 giây | Token đang được chấp nhận |
| 10:00:01 | AS thu hồi token | Trạng thái AS đã thay đổi |
| 10:00:15 | Token cũ được gửi đến RS | RS **có thể vẫn chấp nhận** vì cache còn hạn |
| 10:00:30 | Cache hết hạn; RS hỏi lại AS | Nhận `active: false`, từ chối |

Nếu mục tiêu là chặn token đã thu hồi trong **5 giây**, cache 30 giây mà không có invalidation **không đáp ứng yêu cầu**. Đây là lựa chọn kiến trúc, không phải thuộc tính tự nhiên của “opaque”.

### 6.2. TTL cho kết quả `active: true`

Một cách giới hạn TTL khi phản hồi có `exp`:

```text
remaining_seconds = max(0, exp - now - clock_skew_margin)
ttl_seconds = min(max_cache_ttl_seconds, remaining_seconds)
```

- `max_cache_ttl_seconds` là giới hạn của hệ thống dựa trên độ trễ thu hồi chấp nhận được.
- `exp` và `now` đều dùng Unix seconds. Đồng hồ của các node cần đồng bộ.
- Khi `exp` không được trả, phải có **TTL tối đa hữu hạn** hoặc không cache phản hồi tích cực ở đường xử lý nhạy cảm.
- Không sử dụng kết quả cache đã quá hạn khi AS bị lỗi.
- Các chính sách cần thu hồi gần thời gian thực có thể yêu cầu introspection mới hoặc invalidation chủ động.

**Chỉ cache kết quả token validation, không tự cache luôn kết luận ALLOW ở mức tài nguyên**. Quyền sở hữu, chia sẻ, tenant và trạng thái đơn hàng có thể thay đổi độc lập với token.

### 6.3. Cache key và ngữ cảnh xác minh

Một khóa cache tham khảo:

```text
cacheKey = HMAC(cacheSecret, rawAccessToken)
           + issuerNamespace
           + resourceServerOrIntrospectionCallerContext
```

Đây là mô hình minh họa, không phải schema bắt buộc. Mục đích là tránh log chuỗi Bearer token nguyên văn trong cache key, đồng thời **không dùng kết quả introspection của API A làm bằng chứng cho API B** khi metadata/trạng thái phụ thuộc ngữ cảnh caller.

Một hệ thống dùng cache tập trung cần bảo vệ dữ liệu cache, phân quyền truy cập, đặt TTL đúng và tránh trả metadata của token cho các dịch vụ không được phép biết.

### 6.4. Invalidation khi thu hồi

Nếu AS phát sự kiện token/grant bị thu hồi, RS/gateway có thể làm mất hiệu lực cache ngay. Cần xử lý:

1. Thực thi trên **tất cả replica** và region liên quan.
2. Sự kiện bị **gửi trùng**, mất thứ tự hoặc tới muộn: thao tác phải idempotent và tránh phục hồi trạng thái cũ.
3. Sự kiện bị mất: vẫn có TTL hữu hạn và cơ chế reconcile.
4. Bảo vệ kênh sự kiện: không chấp nhận lệnh invalidation hoặc metadata từ nguồn lạ.
5. Theo dõi **độ trễ từ lúc AS commit thu hồi đến khi RS từ chối token**.

## 7. Điều gì xảy ra khi Authorization Server không khả dụng?

Khi AS timeout, lỗi DNS, TLS, trả HTTP 5xx, hoặc RS không thể xác thực với introspection endpoint, **không có bằng chứng mới để cho phép token**.

| Trường hợp | Hành vi an toàn |
| --- | --- |
| AS phản hồi `active: false` | Từ chối token |
| AS phản hồi `active: true` và metadata đầy đủ | Tiếp tục kiểm tra audience/scope/quyền đối tượng |
| AS phản hồi thiếu `active` | Từ chối, báo lỗi hợp đồng tích hợp |
| AS timeout, có cache còn hạn đúng ngữ cảnh | Có thể dùng theo chính sách chấp nhận độ trễ thu hồi |
| AS timeout, cache không có hoặc đã hết hạn | **Không cấp quyền**; trả lỗi dịch vụ phù hợp |
| RS xác thực với AS thất bại | **Không cấp quyền**, kiểm tra credential/cấu hình |
| AS trả `active: true` nhưng thiếu metadata bắt buộc | Từ chối hoặc xác minh từ nguồn tin cậy khác đã thiết kế |
| Hệ thống cache gặp sự cố | Tiếp tục introspect nếu khả dụng, hoặc fail closed |

**Fail closed** nghĩa là khi không thể chứng minh điều kiện bắt buộc, API **không xử lý request như đã được cho phép**. Điều đó không đồng nghĩa mọi lỗi đều trả HTTP 401: token thật sự sai thường có 401, còn hạ tầng introspection tạm thời không dùng được có thể trả 503.

### 7.1. Ngăn bão introspection

Khi attacker gửi hàng loạt token giả, mỗi request có thể buộc RS gọi AS. Một số biện pháp:

- Giới hạn kích thước token, số lượng/sự bất thường của header và request rate trước khi introspect.
- Dùng connection pool, timeout ngắn có kiểm soát, giới hạn đồng thời và giới hạn retry với backoff.
- Cân nhắc negative cache **ngắn hạn** cho kết quả `active: false`, với giới hạn kích thước để tránh bị làm đầy bởi token ngẫu nhiên.
- Dùng request coalescing/*single-flight* khi có nhiều request với cùng một token và đồng cache key.
- Không biến lỗi 5xx/timeout thành negative response rồi kết luận token đã bị thu hồi.
- Theo dõi latency, tỉ lệ cache hit, số introspection và tốc độ nhận lỗi từ AS.

## 8. Phản hồi HTTP khi kiểm tra token thất bại

Theo **OAuth 2.0 Bearer Token Usage (RFC 6750)**, Resource Server dùng `WWW-Authenticate` để trả challenge và thông tin lỗi phù hợp.

### 8.1. Thiếu token hoặc token không hợp lệ

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
```

Khi request **không mang bất kỳ thông tin xác thực nào**, RS có thể trả 401 cùng challenge Bearer mà không gắn `error="invalid_token"`.

### 8.2. Token hợp lệ nhưng thiếu scope

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders.read"
Cache-Control: no-store
```

Nếu token hợp lệ và đủ scope nhưng không được xem một bản ghi, API có thể trả **403** hoặc **404** khi cần che giấu sự tồn tại của tài nguyên, theo chính sách nghiệp vụ. Không đưa chi tiết nhạy cảm của tài nguyên không thuộc quyền vào response.

### 8.3. Introspection endpoint lỗi

```http
HTTP/1.1 503 Service Unavailable
Cache-Control: no-store
```

Đây là ví dụ chính sách vận hành, không phải định dạng lỗi bắt buộc cho mọi implementation. Điều cốt lõi là **không cho phép request** khi không có căn cứ xác minh token.

**Không lộ** raw token, client credential introspection hoặc chi tiết nội bộ AS trong response gửi cho caller.

## 9. Pseudocode kiểm tra opaque token an toàn

Đoạn sau biểu diễn đường quyết định tổng quát cho `GET /orders/{id}`. Đây là **pseudocode**, không phải mã triển khai HTTP/mật mã hoàn chỉnh.

```text
function authorizeGetOrder(request):
    routePolicy = strictRoutePolicy("GET", "/orders/{id}")
    if routePolicy missing:
        return denyByDefault()

    token = parseExactlyOneBearerToken(request.Authorization)
    if token missing or malformed or exceedsSizeLimit:
        return 401

    result = introspectFromTrustedASOrUnexpiredContextCache(
        token,
        expectedIssuer = CONFIGURED_AS,
        callerContext = ORDERS_RESOURCE_SERVER
    )

    if result unavailable:
        return 503   // không cho vào backend
    if result.active is not exactly boolean true:
        return 401

    if not audienceConfirmed(result, "https://api.orders.example"):
        return 401
    if not tokenTimeAndSenderBindingValid(result, request):
        return 401
    if requiredIdentityMetadataMissing(result):
        return 401

    grantedScopes = parseScopeTokensExactly(result.scope)
    if "orders.read" not in grantedScopes:
        return 403 with insufficient_scope

    principal = buildVerifiedPrincipal(result)
    order = findOrderInAuthorizedTenant(request.orderId, principal)
    if order absent:
        return 404

    if not businessPolicy.canRead(principal, order):
        return 403 or 404, per resource policy

    return 200 with only fields permitted for principal
```

Trong code thực tế:

- `introspectFromTrustedASOrUnexpiredContextCache` cần TLS, client authentication, timeout, xử lý lỗi và cache có TTL đúng.
- `audienceConfirmed` phải kiểm tra theo hợp đồng AS–RS, không chấp nhận token dành cho service khác.
- `buildVerifiedPrincipal` lấy subject/client từ metadata đáng tin; **không** tin `X-User-Id` hoặc `X-Tenant-Id` của client.
- Nếu API dùng gateway xác minh token, backend phải có cơ chế tin cậy và kiểm tra ngữ cảnh đã được xác thực, không nhận header giả.
- Kiểm tra quyền đối tượng phải áp dụng cho **list/search/export/batch** và thao tác ghi, không chỉ endpoint đọc từng bản ghi.

## 10. Vậy JWT access token được kiểm tra khác thế nào?

Một **JWT access token dạng JWS** có thể được RS xác minh offline nhờ chữ ký:

```text
base64url(header).base64url(payload).base64url(signature)
```

Sau khi verify chữ ký bằng khóa đáng tin, RS kiểm tra **issuer `iss`**, **audience `aud`**, **thời hạn `exp`**, **`nbf` nếu có**, token type/profile, scope và những chính sách khác. Việc **Base64URL-decode** payload mà không verify chữ ký **không phải validation**.

| Khía cạnh | Opaque access token | JWT access token dạng JWS |
| --- | --- | --- |
| Bằng chứng hiệu lực | Introspection/lookup trạng thái từ nguồn tin cậy | Chữ ký mật mã và claims được bảo vệ |
| Phụ thuộc AS trên mỗi request | Thường có nếu không cache | Thường không, nếu đã có khóa tin cậy |
| Thu hồi trước hạn | Có thể thấy ở lần introspection mới; cache gây trễ | Verify chữ ký/`exp` offline không tự biết đã thu hồi |
| Audience và scope | Metadata do AS cung cấp hoặc nguồn đáng tin khác | Claims sau khi xác minh chữ ký |
| Lỗi triển khai nguy hiểm | Tin chuỗi, chỉ đọc HTTP 200, bỏ `active` hoặc audience | Chỉ decode, bỏ verify/issuer/audience/token type |
| Caching | Cache metadata introspection có TTL và ngữ cảnh | Thường cache JWKS/khóa tin cậy, vẫn verify token và claims |
| Quyền tài nguyên | **RS luôn phải kiểm tra** | **RS luôn phải kiểm tra** |

JWT không mặc nhiên an toàn hơn opaque hoặc ngược lại. Chúng khác ở cách **RS xác định niềm tin** và **nhận biết trạng thái hiện hành**. JWT vẫn có thể dùng introspection hoặc denylist để hỗ trợ thu hồi; opaque có thể dùng lookup nội bộ thay vì HTTP introspection nếu kiến trúc có bảo đảm tương đương.

## 11. Các lỗi bảo mật thường gặp

**Lỗi 1 — Tự đọc chuỗi opaque và tin claims.** RS thử Base64-decode hoặc parse JSON từ token. Chuỗi token không phải nguồn xác minh; phải hỏi AS/lookup đáng tin.

**Lỗi 2 — Coi HTTP 200 introspection là token active.** Một kết quả HTTP 200 có thể chứa `{"active": false}`. Phải kiểm tra giá trị boolean `active`.

**Lỗi 3 — Chỉ kiểm tra `active: true`.** Token có thể có audience khác, thiếu scope hoặc không có quyền trên bản ghi. Mỗi request phải qua đầy đủ điều kiện.

**Lỗi 4 — Bỏ qua audience khi các API dùng chung AS.** Token dành cho Billing API có thể bị dùng lại ở Orders API. RS bắt buộc kiểm tra định danh resource của mình.

**Lỗi 5 — Tin kết quả cache quá hạn.** Một token bị thu hồi vẫn có thể được chấp nhận lâu hơn chính sách cho phép. Cache theo TTL hữu hạn và hạn token.

**Lỗi 6 — AS lỗi thì “tạm cho qua”.** Thiếu bằng chứng validation không bao giờ là căn cứ ALLOW. Cần fail closed, giới hạn retry và theo dõi sự cố.

**Lỗi 7 — Introspection endpoint mở cho mọi client.** Kẻ tấn công có thể dò sự tồn tại/trạng thái token. AS phải xác thực và phân quyền caller, giới hạn metadata được trả về.

**Lỗi 8 — Cache introspection không phân biệt ngữ cảnh.** Dữ liệu đã xác minh cho Resource Server A bị tái sử dụng không đúng ở Resource Server B. Cache phải ràng buộc với issuer và context thích hợp, kiểm tra audience trên từng request.

**Lỗi 9 — Tin header danh tính của client.** `X-Verified-User: admin` do attacker tự gửi không phải bằng chứng. Backend phải tin một gateway đã được xác thực hoặc tự validate token.

**Lỗi 10 — Log token nguyên văn.** Bearer token là credential; ai đọc được token có thể sử dụng nó nếu còn hiệu lực. Che header `Authorization`, tránh token trong URL, log, tracing và exception.

## 12. Kiểm thử các trường hợp token hợp lệ và không hợp lệ

| Test case | Kết quả mong đợi |
| --- | --- |
| Không có Bearer token | 401 với Bearer challenge |
| Token sai định dạng hoặc quá lớn | Từ chối, không gây quá tải AS |
| Chuỗi opaque ngẫu nhiên không tồn tại tại AS | Introspection `active: false`, RS từ chối |
| AS trả HTTP 200 + `active: false` | RS từ chối |
| AS trả HTTP 200 thiếu `active` | RS không cấp quyền |
| AS trả `active: "true"` (chuỗi, sai kiểu) | RS từ chối |
| AS trả `active: true`, audience sai | RS từ chối |
| AS trả `active: true`, thiếu scope bắt buộc | RS từ chối thao tác |
| Token đã hết hạn | RS từ chối, không dùng cache kéo dài quá `exp` |
| Token bị thu hồi nhưng cache cũ còn hạn | Đo thời gian chấp nhận theo TTL/SLA, kiểm thử invalidation |
| Token active và đúng aud/scope nhưng subject không có quyền trên bản ghi | RS từ chối 403/404 theo policy |
| Token active và mọi điều kiện đều đạt | RS cho phép đúng dữ liệu được cấp quyền |
| AS timeout, không có cache hợp lệ | RS không cấp quyền; xử lý lỗi dịch vụ |
| AS timeout, cache còn hạn và đúng ngữ cảnh | Dùng theo chính sách cache nếu được phép |
| RS dùng credential introspection sai | Không cấp quyền; phát cảnh báo cấu hình |
| Nhiều token giả tới cùng lúc | Rate limit/bulkhead, không làm sập AS |
| Request trực tiếp vào backend bỏ qua gateway | Bị chặn hoặc backend tự áp dụng xác thực đáng tin |
| Token của tenant A truy cập bản ghi tenant B | RS từ chối |
| Cùng token gọi nhiều API khác audience | Chỉ API có audience hợp lệ mới chấp nhận theo chính sách |
| JWT chữ ký đúng nhưng `aud` sai / hết hạn | RS từ chối khi hỗ trợ JWT |

Ngoài pass/fail, cần đo **p95/p99 introspection latency**, tỉ lệ cache hit, tỉ lệ token bị từ chối vì audience/scope, lỗi AS, tỷ lệ request phụ thuộc dịch vụ và **độ trễ thu hồi hiệu lực tại mọi RS**.

## 13. Checklist triển khai trong Resource Server

1. **Xác định chính xác AS và audience được tin**: endpoint introspection, phương thức xác thực RS, Resource Server ID và các scope hợp lệ.
2. **Giới hạn request đầu vào**: HTTPS, một Bearer header hợp lệ, kích thước token, rate limit và route policy rõ ràng.
3. **Không parse opaque token để lấy claims**: chỉ sử dụng metadata từ nguồn có thẩm quyền.
4. **Kiểm tra `active` theo kiểu boolean**: không dùng HTTP status hoặc truthiness thay thế.
5. **Xác minh audience/scope và metadata bắt buộc**: không mặc định cho qua khi dữ liệu thiếu.
6. **Áp dụng thời hạn, thu hồi và sender constraint** nếu token/profile yêu cầu.
7. **Phân quyền trên đối tượng**: subject/client, tenant, ACL, vai trò, chia sẻ và chính sách nghiệp vụ hiện hành.
8. **Thiết kế cache có hạn**: TTL theo `exp` và SLA thu hồi, namespace theo ngữ cảnh, invalidation nhiều replica khi cần.
9. **Xử lý AS lỗi theo fail closed**: timeout, retry giới hạn, circuit breaker, cache fallback đúng chính sách.
10. **Trả lỗi HTTP rõ nghĩa**: 401 token sai, 403 quyền không đủ, 404 che giấu đối tượng theo policy, 503 khi dependency xác minh gặp lỗi.
11. **Bảo vệ audit/logging**: không lưu raw token, credential hay response nhạy cảm ngoài nơi được phép.
12. **Kiểm thử toàn bộ đường đi**: từ request qua gateway/RS tới dữ liệu và các tình huống revoke, tenant crossing, outage, cache stale.

**Kết luận:** Một opaque access token **không được coi là hợp lệ dựa trên hình dạng chuỗi**. Resource Server phải có kết quả **introspection hoặc tra cứu đáng tin**, xác minh trạng thái `active`, audience, thời hạn, scope và các ràng buộc phù hợp, sau đó đánh giá quyền đối với **tài nguyên cụ thể**. Caching và khả năng chịu lỗi chỉ an toàn khi không biến việc thiếu bằng chứng thành quyền truy cập.

### Tài liệu chuẩn tham khảo

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** access token, scope, vai trò Authorization Server và Resource Server.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** cách sử dụng Bearer token, mã lỗi `invalid_token` và `insufficient_scope`.
- **RFC 7662 — OAuth 2.0 Token Introspection:** yêu cầu/phản hồi introspection và trường `active`.
- **RFC 7009 — OAuth 2.0 Token Revocation:** thu hồi token trước hạn.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** ràng buộc token theo API/resource đích.
- **RFC 7519 — JSON Web Token (JWT):** định dạng JWT và các claims.
- **RFC 8725 — JSON Web Token Best Current Practices:** yêu cầu xác minh JWT an toàn.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** token profile và validation JWT.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** các khuyến nghị bảo mật hiện hành cho OAuth 2.0.
