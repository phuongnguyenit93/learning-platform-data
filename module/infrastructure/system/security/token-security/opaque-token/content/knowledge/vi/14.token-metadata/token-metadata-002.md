# Audience metadata trong opaque access token

Một **opaque access token** có thể đang hoạt động, chưa hết hạn và được cấp scope `orders.read`, nhưng vẫn **không được phép dùng tại Billing API**. Nguyên nhân là token được phát hành cho một **đối tượng nhận** (*audience*) khác. Trong hệ thống OAuth 2.0 có nhiều Resource Server, metadata về audience giúp mỗi API xác định **token này có thực sự được dành cho mình không**, thay vì chỉ kiểm tra token có tồn tại và còn `active`.

Bài học thuộc chương **Token metadata** và tập trung vào **Audience metadata**: ý nghĩa của `aud`, nguồn phát hành và cách Resource Server nhận nó khi sử dụng opaque token, mối quan hệ với tham số `resource` của RFC 8707, biểu diễn một hoặc nhiều audience, quy tắc so khớp, lỗi cấu hình, cache và thu hồi. Mục tiêu là thiết kế validation an toàn khi các API cùng tin một Authorization Server nhưng **không có cùng phạm vi quyền**.

> **Quy tắc cốt lõi:** `active: true` chứng minh token đang hoạt động theo Authorization Server; **audience phù hợp** chứng minh token được dự định sử dụng tại Resource Server hiện tại. Hai điều kiện này độc lập và đều cần được xét trước khi cấp quyền.

## 1. Audience metadata là gì?

**Audience** là định danh của một hoặc nhiều bên nhận mà token được dự định sử dụng. Đối với access token, bên nhận thường là một **Resource Server**, API hoặc một nhóm tài nguyên logic đã được nhà phát hành xác định.

Trong nội dung metadata của token, audience thường được biểu diễn bằng thuộc tính **`aud`**.

Ví dụ:

```json
{
  "active": true,
  "aud": "https://api.orders.example",
  "scope": "orders.read",
  "client_id": "sales-dashboard",
  "sub": "user-42",
  "exp": 1893456000
}
```

Phản hồi trên nói rằng, theo Authorization Server, token đang hoạt động và được dự định dùng cho Resource Server có định danh `https://api.orders.example`. Nó **không** nói rằng mọi API trên tên miền `example` đều được phép chấp nhận token.

Các định danh ở đây chỉ là ví dụ. Trong hệ thống thực, các bên phải **thống nhất trước** giá trị audience cụ thể và chính sách sử dụng.

### 1.1. So sánh `aud` với các metadata khác

| Metadata | Câu hỏi nó trả lời | Ví dụ |
| --- | --- | --- |
| `active` | Token hiện có đang hoạt động theo AS? | `true` |
| **`aud`** | **Token được dự định dùng ở Resource Server nào?** | `https://api.orders.example` |
| `scope` | Token được cấp những loại thao tác nào? | `orders.read orders.export` |
| `iss` | Bên nào phát hành token? | `https://auth.example` |
| `client_id` | Client nào nhận token? | `sales-dashboard` |
| `sub` | Token nói về chủ thể nào theo grant/profile? | `user-42` |
| `exp` | Token hết hạn vào thời điểm nào? | Unix timestamp |
| `token_type` | Token dùng theo loại/cơ chế nào? | `Bearer` |

**Audience không phải scope.** Scope có thể cho biết quyền đọc đơn hàng, nhưng không chỉ ra token được dùng tại mọi API có thao tác đọc. Ngược lại, audience đúng Orders API không tự cấp quyền xóa đơn nếu thiếu scope và chính sách tương ứng.

**Audience cũng không phải client ID.** `client_id` xác định bên được cấp token; `aud` xác định bên dự kiến nhận và xử lý token. Trong mô hình client–server thông thường, đó là hai bên khác nhau.

### 1.2. Định danh audience không phải lúc nào cũng là URL request

Giả sử client gọi API qua gateway:

```text
URL công khai: https://api.example/v1/orders/123
Gateway route: /v1/orders/*
Backend:       orders-service.internal
Audience ID:   https://api.orders.example
```

Audience có thể là URI **định danh logic** của Orders API, không nhất thiết bằng hostname nội bộ, URL gateway công khai hay URL của một bản ghi cụ thể. Nếu gateway thay đổi route nhưng Resource Server logic không thay đổi, audience có thể giữ nguyên.

Không suy đoán audience bằng cách lấy hostname hoặc prefix từ đường dẫn. **AS, gateway và RS phải dùng cùng danh mục audience đáng tin**.

## 2. Audience metadata của opaque token đến từ đâu?

Opaque token là một chuỗi không cho phép bên nhận tự đọc claims và coi chúng là dữ liệu có thẩm quyền.

```text
opq_jB3q8N5s...opaque-reference-value...
```

Khi phát hành token, Authorization Server có thể lưu một bản ghi trạng thái nội bộ chứa audience và các thuộc tính liên quan. Resource Server nhận lại metadata được AS chấp thuận qua **OAuth 2.0 Token Introspection (RFC 7662)** hoặc một cơ chế lookup trạng thái có thẩm quyền được triển khai riêng.

```mermaid
flowchart LR
    C["Client<br/>Bearer opaque token"] --> RS["Orders Resource Server"]
    RS -->|"POST /introspect<br/>xác thực RS"| AS["Authorization Server"]
    AS --> STORE[("Token state / metadata")]
    STORE --> AS
    AS -->|"active, aud, scope, exp..."| RS
    RS --> P{"Audience của Orders<br/>có khớp?"}
    P -->|Không| DENY[Từ chối]
    P -->|Có| AUTH["Kiểm tra scope và<br/>quyền tài nguyên"]
```

Một mô hình lưu trữ tham khảo ở AS:

```text
token_lookup_key: hash-of-opaque-token
issuer:           https://auth.example
client_id:        sales-dashboard
subject:          user-42
audiences:        [https://api.orders.example]
scopes:           [orders.read]
expires_at:       ...
state:            active
grant_id:         grant-123
```

Đây **không phải schema OAuth bắt buộc**. Một AS có thể dùng kho token tập trung, cache phân tán, định danh dẫn xuất từ token hoặc cơ chế nội bộ khác. Điều quan trọng là **metadata audience phải được gắn với quyền mà AS đã thực sự cấp**, không được tạo tùy ý tại RS từ header do client gửi.

### 2.1. Luồng introspection điển hình

Request client gửi vào Orders API:

```http
GET /orders/123 HTTP/1.1
Host: api.orders.example
Authorization: Bearer opq_jB3q8N5s...opaque-reference-value...
```

RS hỏi AS:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example
Content-Type: application/x-www-form-urlencoded
Accept: application/json
Authorization: Basic <resource-server-credentials>

token=opq_jB3q8N5s...opaque-reference-value...&token_type_hint=access_token
```

AS trả phản hồi minh họa:

```json
{
  "active": true,
  "token_type": "Bearer",
  "iss": "https://auth.example",
  "aud": "https://api.orders.example",
  "scope": "orders.read",
  "client_id": "sales-dashboard",
  "sub": "user-42",
  "exp": 1893456000
}
```

Các yêu cầu bảo mật với introspection:

1. Endpoint phải được **cấu hình sẵn và đáng tin cậy**, không lấy URL từ token hay request của client.
2. Dùng **HTTPS/TLS** với xác minh chứng chỉ và các yêu cầu trust tương ứng.
3. AS phải **xác thực và phân quyền caller** introspection theo cơ chế được hỗ trợ, ví dụ confidential client authentication hoặc mTLS.
4. RS chỉ chấp nhận metadata từ phản hồi hợp lệ của AS; không coi header `X-Audience`, cookie hoặc query parameter do client tự khai là nguồn tin cậy.
5. Không đưa Bearer token, client secret hay toàn bộ phản hồi introspection nhạy cảm vào log.
6. Khi AS không thể xác minh hoặc trả phản hồi sai, RS không được tự “điền” audience thuận lợi để cấp quyền.

### 2.2. `aud` có bắt buộc trong RFC 7662 không?

**Không.** Trong phản hồi introspection thành công, RFC 7662 yêu cầu trường **`active`**; còn `aud` là **metadata tùy chọn**. Điều đó tạo một khác biệt cần nhớ:

- Một phản hồi như `{"active": true}` có thể hợp lệ về **cấu trúc giao thức introspection**.
- Nhưng một Orders API có yêu cầu chống token dùng chéo giữa các Resource Server **không thể dựa vào `active: true` một mình để cho phép truy cập**.
- Nếu RS cần kiểm tra audience, nó phải nhận `aud` hoặc một **ràng buộc tương đương đáng tin** đã được quy định rõ trong hợp đồng AS–RS.
- Khi thiếu bằng chứng audience bắt buộc, phải **fail closed** thay vì ngầm hiểu token dùng được ở mọi API.

Vì vậy, khi tích hợp với AS, không chỉ hỏi “AS có hỗ trợ introspection không?” mà phải hỏi “AS có trả metadata audience đủ tin cậy và nhất quán cho Resource Server này không?”.

## 3. Biểu diễn audience: một giá trị hay nhiều giá trị?

Audience có thể được biểu diễn bằng **một định danh** hoặc **một tập định danh**, tùy loại token và hợp đồng metadata. RFC 7662 mô tả `aud` là định danh dịch vụ hoặc danh sách định danh dịch vụ được dự định nhận token.

Ví dụ một audience:

```json
{
  "active": true,
  "aud": "https://api.orders.example"
}
```

Ví dụ nhiều audience theo quy ước JSON array:

```json
{
  "active": true,
  "aud": [
    "https://api.orders.example",
    "https://api.reporting.example"
  ]
}
```

Khi thiết kế parser, cần thống nhất rõ:

- AS có dùng **chuỗi**, **mảng chuỗi**, hay hỗ trợ cả hai?
- Có chấp nhận danh sách rỗng không? Với API cần audience, danh sách rỗng **không đủ căn cứ cấp quyền**.
- Kiểu dữ liệu phần tử là gì? `null`, object hoặc số không phải audience string hợp lệ.
- Có cần giới hạn số lượng, độ dài và loại URI không?
- Giá trị so khớp có được chuẩn hóa theo quy tắc nào hay không?

**Không tự biến mọi loại dữ liệu thành chuỗi** để so khớp; ví dụ JSON object `{"value": "..."}` không phải một audience string chỉ vì nó chứa thuộc tính `value`.

### 3.1. Kiểm tra audience chính xác

RS xác định **expected audience** từ cấu hình tin cậy:

```text
expectedAudience = "https://api.orders.example"
```

Một phép so khớp đúng về ý nghĩa:

```text
tokenAudiences = normalizeTrustedAudClaim(response.aud)
if expectedAudience not in tokenAudiences:
    deny
```

Không dùng phép kiểm tra tiền tố hoặc chuỗi con:

```text
receivedAudience = "https://api.orders.example.attacker.test"

receivedAudience.startsWith("https://api.orders.example") == true
// Nhưng token KHÔNG dành cho Orders API.
```

Trừ khi hệ thống định nghĩa rõ quy tắc chuẩn hóa, nên so khớp **chính xác định danh đã đăng ký**. Cẩn trọng với trailing slash, chữ hoa/chữ thường, scheme, port, path và alias. Không tự nới lỏng so khớp chỉ vì hai URI “trông gần giống”.

### 3.2. Có nên cấp một token cho nhiều Resource Server?

**Có thể**, nếu AS và chính sách cho phép. Nhưng không phải lúc nào cũng nên.

| Chính sách | Ưu điểm | Rủi ro/đánh đổi |
| --- | --- | --- |
| **Một audience/token** | Giới hạn token theo từng API; dễ hiểu phạm vi rủi ro | Client có thể cần nhiều token cho các API khác nhau |
| **Nhiều audience/token** | Một token có thể được dùng ở một nhóm API dự định | Tăng phạm vi tác động nếu token bị lộ; phải đánh giá scope trên từng resource |
| **Audience chung cho API facade** | Đơn giản với một Resource Server logic trước nhiều backend | Gateway phải thực thi phân tách route và backend phải tin gateway đúng cách |

Một token đa audience vẫn phải **đủ scope và quyền theo chính sách của từng API**. Nếu Orders và Billing cùng chấp nhận một token, AS cần chủ động đánh giá lý do cấp quyền tới cả hai, không mặc định rằng việc chúng dùng chung AS khiến chúng có thể chia sẻ mọi token.

Nguyên tắc thiết kế: **audience càng rộng, bề mặt sử dụng lại token càng lớn**. Nên ưu tiên audience hẹp khi có thể, đặc biệt giữa các miền nghiệp vụ có dữ liệu nhạy cảm khác nhau.

## 4. AS quyết định audience từ lúc cấp token như thế nào?

Audience không chỉ là một trường được AS “thêm vào sau” trong introspection. Nó phản ánh **quyết định cấp token**.

Một quá trình điển hình:

```mermaid
flowchart TD
    A[Client xin token cho resource] --> B[AS xác định client và grant]
    B --> C{Resource được đăng ký và cho phép?}
    C -->|Không| X[Từ chối hoặc xử lý theo policy]
    C -->|Có| D{Scope và subject/grant hợp lệ?}
    D -->|Không| X
    D -->|Có| E[AS chọn audience được phê duyệt]
    E --> F[AS phát hành opaque token]
    F --> G[Lưu audience cùng trạng thái token]
    G --> H[RS nhận aud qua introspection]
```

AS cần có **registry/resource policy** xác định những Resource Server nào được hỗ trợ và client nào được xin token cho chúng. Nếu client gửi chuỗi audience lạ, AS không được mặc định cấp token theo bất kỳ giá trị nào được yêu cầu.

### 4.1. `resource` theo RFC 8707 và `aud` có giống nhau không?

**RFC 8707 — Resource Indicators for OAuth 2.0** định nghĩa tham số **`resource`**, cho phép client chỉ rõ Resource Server dự kiến được sử dụng trong luồng cấp token.

Ví dụ tại token endpoint, trong luồng mà AS hỗ trợ cách dùng đó:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <client-credentials>

grant_type=client_credentials&scope=orders.read&resource=https%3A%2F%2Fapi.orders.example
```

`resource` là **giá trị client yêu cầu**. Nó không phải bằng chứng rằng client thực sự có quyền đối với resource.

Sau khi kiểm tra client, grant, scope và chính sách, AS có thể phát hành token với audience đã được chấp thuận. Audience đó được lưu trong metadata token hoặc xuất hiện dưới dạng claim `aud` trong JWT tùy token format.

Cần phân biệt rõ:

| Thời điểm | Trường/khái niệm | Ai kiểm soát? |
| --- | --- | --- |
| Client xin quyền | `resource` | Client đề xuất tài nguyên đích; AS phải xác minh |
| AS ra quyết định cấp quyền | Approved audience | AS xác định tài nguyên được phép dựa trên chính sách |
| AS lưu/phát hành token | Audience binding | AS ràng buộc token với audience được phê duyệt |
| RS introspect opaque token | `aud` trong metadata | AS trả metadata tin cậy theo hợp đồng |
| RS xử lý request | Expected audience | RS/gateway lấy từ cấu hình route/resource đáng tin và đối chiếu |

Không nên nói `resource` và `aud` **luôn là hai chuỗi bằng nhau trong mọi triển khai**: AS có thể áp dụng alias/canonical resource identifier hoặc chính sách ánh xạ có chủ đích. Điều bắt buộc là **hợp đồng ánh xạ rõ ràng, không cho client tự biến đổi để mở rộng audience**.

### 4.2. Khi client không gửi `resource`

Không phải mọi hệ thống đều dùng RFC 8707 hoặc buộc client gửi `resource` trong mọi request. AS có thể có **default resource** theo đăng ký client hoặc chính sách, hoặc yêu cầu client chỉ rõ.

**Không được suy luận** rằng thiếu resource indicator tương đương token dành cho tất cả API. Nếu hệ thống đang hỗ trợ nhiều RS, cần tài liệu hóa chính xác audience mặc định và các trường hợp phải từ chối vì không xác định được đích nhận.

### 4.3. Khi client làm mới token

Nếu client dùng refresh token để xin access token mới, AS phải kiểm tra request có **mở rộng resource/audience hoặc scope vượt quyền được cấp trước đó** không.

Ví dụ một grant chỉ cho Orders API không được âm thầm biến thành token cho Billing API chỉ vì client thay `resource` trong request refresh. Thay đổi đối tượng nhận có thể cần **quyền mới hoặc quy trình được AS cho phép**.

Tương tự, khi một service cần gọi API khác thay mặt chủ thể, nên cân nhắc **OAuth 2.0 Token Exchange (RFC 8693)** hoặc cơ chế service-to-service riêng để AS phát hành token đúng audience đích. Không tự chuyển tiếp token dành cho service A tới service B nếu B không phải audience được cấp.

## 5. Quy trình kiểm tra audience tại Resource Server

Tại Orders API, một pipeline điển hình:

1. Xác định **route bảo vệ** và expected audience từ cấu hình.
2. Nhận một Bearer token hợp lệ về cú pháp, áp dụng giới hạn kích thước và thời gian xử lý.
3. Xác minh token opaque qua **introspection được xác thực** hoặc cache còn hạn, đúng ngữ cảnh.
4. Yêu cầu phản hồi thành công chứa **`active === true`**.
5. Đọc `aud` theo hợp đồng schema; kiểm tra expected audience **khớp một giá trị được cấp**.
6. Kiểm tra token còn trong thời hạn và các điều kiện sender constraint nếu có.
7. Kiểm tra `scope` phù hợp phương thức/route.
8. Kiểm tra **chủ thể, client, tenant và quyền trên tài nguyên cụ thể**.
9. Chỉ cho phép khi tất cả điều kiện bắt buộc đều thỏa; ngược lại từ chối theo chính sách.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant O as Orders API
    participant AS as Authorization Server
    C->>O: GET /orders/ord-123 + opaque token
    O->>AS: POST /introspect (đúng AS, RS auth)
    AS-->>O: active=true, aud=Orders, scope=orders.read
    O->>O: So khớp audience và scope
    O->>O: Kiểm tra quyền của principal trên ord-123
    alt Tất cả điều kiện đúng
        O-->>C: 200 + dữ liệu được phép
    else Audience sai
        O-->>C: Từ chối token
    else Scope/đối tượng không đủ quyền
        O-->>C: 403 / 404 theo chính sách
    end
```

### 5.1. Pseudocode parser và kiểm tra `aud`

Đây là pseudocode, không phải thư viện production:

```text
function parseAudienceMetadata(rawAud):
    if rawAud is string and not empty:
        return setOf(rawAud)

    if rawAud is array:
        if rawAud is empty:
            return INVALID
        if any element is not a nonempty string:
            return INVALID
        if array exceeds allowed size or limits:
            return INVALID
        return setOfElements(rawAud)

    return INVALID

function validateOpaqueTokenForRoute(token, route):
    response = introspectViaTrustedASOrValidContextCache(token, route.context)

    if response is UNAVAILABLE:
        return DENY_WITH_DEPENDENCY_ERROR

    if response.active is not exactly boolean true:
        return DENY_INVALID_TOKEN

    audiences = parseAudienceMetadata(response.aud)
    if audiences is INVALID:
        return DENY_INVALID_TOKEN  // trừ khi có binding đáng tin tương đương

    expected = trustedRouteConfiguration(route).audienceId
    if expected not in audiences:
        return DENY_INVALID_TOKEN

    if not tokenTimeAndBindingValid(response):
        return DENY_INVALID_TOKEN

    if not requiredScopesPresentExactly(response.scope, route.requiredScopes):
        return DENY_INSUFFICIENT_SCOPE

    return CONTINUE_TO_RESOURCE_AUTHORIZATION
```

Quan trọng:

- `route.context` là cấu hình tin cậy của RS/gateway, **không phải audience do client tự gửi**.
- Cần xử lý riêng **UNAVAILABLE** (timeout, lỗi AS, HTTP status bất thường) so với **INACTIVE** (`active: false`). Không biến timeout thành ALLOW.
- `parseAudienceMetadata` nghiêm ngặt để tránh lỗi ép kiểu, nhưng schema thực tế phải tuân theo hợp đồng đã thống nhất. Nếu AS không cung cấp `aud`, cơ chế thay thế phải rõ ràng và có bảo đảm tin cậy tương đương.
- So khớp audience là **một bước validation**, không thay thế scope hay kiểm tra quyền dữ liệu.

### 5.2. Vì sao kiểm tra audience phải độc lập với scope?

Tưởng tượng token:

```json
{
  "active": true,
  "aud": "https://api.billing.example",
  "scope": "orders.read"
}
```

Nếu Orders API chỉ tìm `scope=orders.read` và bỏ qua `aud`, nó có thể **chấp nhận token được cấp cho Billing API**. Đây là dạng **cross-resource token replay**: token hợp lệ ở một nơi bị trình ở nơi khác và nhận quyền không đúng đích.

Ngược lại, token có audience Orders đúng nhưng scope `orders.read` **không được dùng để DELETE order** nếu cần `orders.delete`.

| `active` | Audience Orders? | Scope thao tác? | Quyền đối tượng? | Kết quả |
| --- | --- | --- | --- | --- |
| `false` | Không quan trọng | Không quan trọng | Không quan trọng | Từ chối token |
| `true` | Không | Có | Có | **Từ chối token** |
| `true` | Có | Không | Có | Từ chối thao tác |
| `true` | Có | Có | Không | Từ chối tài nguyên |
| `true` | Có | Có | Có | Có thể cho phép, nếu các điều kiện khác đạt |

## 6. Trường hợp nhiều Resource Server cùng dùng một AS

Giả sử ba API đều tin `https://auth.example`:

| Resource Server | Audience ID | Scope ví dụ |
| --- | --- | --- |
| Orders API | `https://api.orders.example` | `orders.read` |
| Billing API | `https://api.billing.example` | `billing.read` |
| Profile API | `https://api.profile.example` | `profile.read` |

Cùng issuer **không** đồng nghĩa cùng audience. Orders API phải từ chối token chỉ dành cho Billing API, dù token còn hạn và AS phản hồi `active: true`.

### 6.1. Tình huống token bị trình sai API

Client nhận:

```json
{
  "active": true,
  "aud": "https://api.orders.example",
  "scope": "orders.read",
  "sub": "user-42"
}
```

Nếu client cố gọi:

```http
GET /invoices/inv-123 HTTP/1.1
Host: api.billing.example
Authorization: Bearer opq_orders_token_example
```

Billing API phải kiểm tra expected audience `https://api.billing.example`. Vì không xuất hiện trong token audiences, request bị từ chối.

AS **cũng có thể** thực thi chính sách introspection theo caller và báo token không hoạt động hoặc hạn chế metadata cho RS không được phép. Tuy nhiên, RS **không nên bỏ kiểm tra audience chỉ vì tin rằng AS sẽ luôn tự chặn toàn bộ token chéo API**; hãy xác định rõ hợp đồng.

### 6.2. Khi gateway nhận request cho nhiều backend

```text
https://api.example/orders/*  -> Orders Service
https://api.example/billing/* -> Billing Service
```

Có thể triển khai:

**Cách A — Audience riêng cho backend:** gateway chọn route và kiểm tra `aud` tương ứng; backend tiếp tục xác thực ngữ cảnh gateway và quyền đối tượng.

**Cách B — Audience logic chung của API facade:** gateway là Resource Server logic và áp chính sách route, scope; backend phụ thuộc vào hợp đồng tin cậy nội bộ. Cách này có thể phù hợp nhưng cần đánh giá nguy cơ phạm vi token quá rộng.

Trong cả hai trường hợp:

- **Không dùng header audience do client đưa để quyết định route được bảo vệ.**
- Gateway phải **xóa/ghi đè header danh tính tự khai** trước khi chuyển tiếp metadata đã xác minh.
- Backend cần xác thực **nguồn gateway** (mTLS/service identity, token nội bộ có chữ ký, mạng được kiểm soát) và không cho gọi trực tiếp qua đường bypass.
- Backend vẫn kiểm tra owner, tenant, ACL và quyền nghiệp vụ của tài nguyên.

### 6.3. Multi-tenant: audience đúng chưa đủ

Một token dành cho Orders API có thể chỉ được dùng trong **tenant A**. Token có audience Orders không đồng nghĩa được truy cập mọi tenant hoặc mọi đơn hàng.

```text
ALLOW =
    tokenActive
    AND audienceMatchesOrders
    AND containsExactScope("orders.read")
    AND verifiedTenantAllowsRequestedOrder
    AND subjectHasPermissionOnOrder
```

Thông tin tenant phải đến từ AS, nguồn quyền đáng tin hoặc cơ chế policy được chứng thực. Không lấy `tenant_id` do client tự khai làm bằng chứng quyền.

## 7. So sánh audience metadata của opaque token và JWT

Dù đều nói về audience, cách Resource Server nhận bằng chứng có thể khác nhau.

| Khía cạnh | Opaque access token | JWT access token có chữ ký (JWS) |
| --- | --- | --- |
| Token chứa audience ở đâu? | Trong metadata/trạng thái do AS quản lý | Thường trong claim `aud` được ký |
| RS đọc audience như thế nào? | Introspection hoặc tra cứu trạng thái tin cậy | Đọc claims **sau khi xác minh chữ ký** |
| Nguồn tin cậy | AS/introspection được xác thực, kết quả đúng ngữ cảnh | Issuer, thuật toán/khóa ký, profile và claims hợp lệ |
| Thu hồi trước hạn | AS có thể trả `active: false` ở lần kiểm tra mới | Chữ ký/`exp` offline không tự biết đã thu hồi |
| Cache | Kết quả introspection có TTL; có thể bị stale | Thường cache JWKS/khóa, token tự kiểm tra lại claims |
| Lỗi đặc trưng | Tin `active: true` nhưng bỏ qua `aud`; cache sai caller | Chỉ decode payload, verify chữ ký nhưng quên `aud` |
| Điều kiện cuối | Scope và quyền tài nguyên luôn phải kiểm tra | Scope và quyền tài nguyên luôn phải kiểm tra |

Theo **RFC 7519**, `aud` của JWT có thể là một string hoặc array của strings. Với JWT access token theo profile **RFC 9068**, Resource Server phải kiểm tra token được cấp cho audience mà nó đại diện, cùng những điều kiện profile liên quan.

**Không nhầm access token với ID token** chỉ vì cả hai có thể là JWT và có claim `aud`. ID token thuộc ngữ cảnh chứng thực OpenID Connect và thường có audience là client; nó không tự là access token hợp lệ để gọi một API bảo vệ.

## 8. Caching introspection có thể ảnh hưởng audience metadata như thế nào?

Caching kết quả introspection giúp giảm round trip tới AS và cải thiện latency. Nhưng nó khiến RS dùng **ảnh chụp trạng thái tại thời điểm cache được tạo**, kể cả audience metadata và trạng thái `active`.

### 8.1. Cache kết quả theo đúng ngữ cảnh

Một cache key tham khảo:

```text
cacheKey = HMAC(cacheKeySecret, rawOpaqueToken)
           + configuredIssuerNamespace
           + introspectionCallerOrResourceContext
```

Đây là ý tưởng triển khai, không phải cấu trúc bắt buộc. Hai điểm bảo mật quan trọng:

1. **Không ghi raw Bearer token trong cache key dễ bị log/metrics thu thập**; có thể dùng HMAC hoặc định danh dẫn xuất phù hợp, bảo vệ cache.
2. **Không dùng kết quả đã nhận cho caller/resource A để tự cấp quyền ở caller/resource B** nếu AS giới hạn metadata theo caller hoặc chính sách audience. Nếu có chia sẻ cache, phải chứng minh ngữ cảnh được xác minh tương đương và vẫn so khớp audience cho từng request.

### 8.2. TTL và thời hạn token

Khi phản hồi có `exp`:

```text
remaining = max(0, exp - now - clockSkewMargin)
cacheTtl  = min(configuredMaxTtl, remaining)
```

Các giá trị sử dụng cùng đơn vị Unix seconds. Nếu AS không trả `exp`, RS cần TTL hữu hạn theo hợp đồng hoặc không cache các kết quả active ở tác vụ nhạy cảm.

**Không dùng cache quá hạn** để cho phép token khi AS gặp lỗi. Cache `active: true` không bảo đảm token vẫn hoạt động ở hiện tại nếu đã bị thu hồi hoặc grant bị thay đổi.

### 8.3. Audience có thể thay đổi sau khi cấp token không?

Một token được phát hành với audience xác định nên có **ngữ nghĩa quyền ổn định** theo hợp đồng. Tuy nhiên, AS có thể đổi chính sách, vô hiệu hóa grant, chặn Resource Server hoặc thu hồi token. Một số triển khai introspection có thể phản ánh trạng thái/policy hiện hành khác với lúc cấp.

Với hệ thống nghiêm ngặt, không nên “chuyển” một token đang tồn tại sang audience rộng hơn chỉ bằng việc thay config tại RS hay ghi đè metadata trong cache. Nếu cần cấp token cho Resource Server mới, **nên thực hiện quyết định cấp quyền mới**, ví dụ token exchange hoặc luồng xin token phù hợp.

**Cache invalidation** có thể được dùng khi AS thu hồi token hoặc thay đổi chính sách liên quan, nhưng phải xử lý nhiều replica, sự kiện gửi trùng, mất sự kiện và thứ tự cập nhật. Độ trễ cache quyết định khi nào RS thực sự ngừng chấp nhận token đã mất hiệu lực.

### 8.4. Ví dụ thu hồi khi cache còn hạn

| Thời điểm | Sự kiện | Hành vi có thể xảy ra |
| --- | --- | --- |
| 10:00:00 | RS introspect và cache `active: true, aud: Orders` trong 30 giây | Token đủ điều kiện kiểm tra audience Orders |
| 10:00:02 | AS thu hồi token | Trạng thái AS chuyển inactive |
| 10:00:10 | Client gửi lại token đến Orders API | RS có thể vẫn dùng cache cũ nếu chính sách cho phép |
| 10:00:30 | Cache hết hạn, RS introspect lại | Nhận `active: false`, từ chối |

TTL 30 giây chỉ là ví dụ. Với API yêu cầu thu hồi hiệu lực trong **5 giây**, TTL dài hơn mà không có invalidation chủ động là không đủ.

## 9. Fail closed khi audience metadata thiếu hoặc AS gặp lỗi

Khi RS không có đủ bằng chứng về audience, giải pháp an toàn là **không cấp quyền**. Song cần phân biệt **token bị từ chối** với **hạ tầng xác minh không hoạt động**.

| Tình huống | Ý nghĩa | Xử lý |
| --- | --- | --- |
| `active: false` | AS báo token không hoạt động | Từ chối token |
| `active: true`, `aud` đúng | Đạt điều kiện audience | Tiếp tục scope/quyền tài nguyên |
| `active: true`, `aud` sai | Token không dành cho API này | Từ chối token |
| `active: true`, `aud` thiếu | Thiếu metadata tùy chọn theo RFC nhưng có thể bắt buộc theo hợp đồng | Không cấp quyền trừ khi có binding tin cậy tương đương |
| `aud` là object/số hoặc mảng sai kiểu | Phản hồi không đúng schema AS–RS | Không cấp quyền; ghi cảnh báo |
| AS timeout/HTTP 5xx, không có cache còn hạn | Không có bằng chứng hiện hành | Không cấp quyền; lỗi dependency |
| AS trả HTTP 401 vì RS credential sai | Lỗi caller introspection | Không cấp quyền; điều tra tích hợp |
| Cache metadata hết hạn, AS lỗi | Kết quả cũ không còn là bằng chứng cho phép | Không dùng cache quá hạn |
| Gateway chuyển `X-Audience` do client tự khai | Metadata không có nguồn đáng tin | Không được tin |
| Token đúng audience nhưng thiếu scope | Chưa đủ quyền thao tác | Từ chối 403 khi phù hợp |

**Fail closed** nghĩa là không cho request vào đường xử lý dữ liệu khi thiếu căn cứ. Nó không có nghĩa mọi lỗi phải trả 401. Ví dụ **503 Service Unavailable** có thể thích hợp khi introspection tạm thời không khả dụng, trong khi token sai audience được xử lý như token không phù hợp với API.

### 9.1. HTTP error đối với audience mismatch

Theo **RFC 6750**, khi token không được chấp nhận tại Resource Server hiện tại, API thường dùng **401 Unauthorized** với Bearer challenge và `invalid_token` khi phù hợp:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
```

Nếu token hợp lệ cho API nhưng thiếu scope cần thiết, thường dùng **403 Forbidden** với `insufficient_scope`:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders.read"
Cache-Control: no-store
```

Nếu token đúng audience/scope nhưng người dùng không có quyền với một bản ghi cụ thể, API có thể trả 403 hoặc 404 theo chính sách tránh tiết lộ sự tồn tại của tài nguyên.

### 9.2. Bảo vệ AS khỏi yêu cầu giả

Một attacker có thể gửi hàng loạt opaque token ngẫu nhiên vào API, khiến RS introspect mọi request và tạo tải lớn. Cần giới hạn kích thước header, rate limit, timeout, connection pool, giới hạn đồng thời và retry có kiểm soát. Có thể dùng cache tích cực có TTL và negative caching ngắn với giới hạn, nhưng **không được coi lỗi AS thành `active: true`**.

## 10. Các tình huống lỗi hay gặp với audience metadata

### Lỗi 1 — Chỉ kiểm tra `active`

```text
if introspection.active == true:
    allow()  // SAI: chưa kiểm tra audience và quyền.
```

Ngay cả khi AS công nhận token đang hoạt động, token có thể dành cho API khác. RS cần đối chiếu `aud` với expected audience đã đăng ký.

### Lỗi 2 — Tin chuỗi `aud` do client gửi

Client gọi `GET /orders` và thêm `X-Audience: https://api.orders.example`. Header này **không xác thực** audience của access token. Chỉ metadata từ AS/nguồn tin cậy mới có thể dùng để ra quyết định.

### Lỗi 3 — So khớp URI bằng prefix

`https://api.orders.example.attacker.test` bắt đầu bằng `https://api.orders.example` nhưng **không phải cùng audience**. So khớp định danh đúng hoặc quy tắc chuẩn hóa đã thỏa thuận, không dùng substring/prefix.

### Lỗi 4 — Nhầm audience của client với Resource Server

`client_id=sales-dashboard` không nói token có được dùng tại Orders API. `sub=user-42` cũng không nói API nào là đích nhận. Phải kiểm tra `aud` hoặc binding tương đương.

### Lỗi 5 — Dùng một token quá nhiều audience

Token cấp cho Orders và Billing cùng lúc có thể bị lạm dụng ở cả hai API nếu lộ. Cần xác định trường hợp thật sự cần đa audience, cấp scope tối thiểu và giới hạn thời hạn.

### Lỗi 6 — Không phân biệt route ở gateway

Gateway có thể xử lý `/orders/*` và `/billing/*` bằng một parser chung. Nếu chỉ kiểm tra token active rồi forward, token Orders có thể đến Billing không có validation audience. Route policy phải xác định audience đúng.

### Lỗi 7 — Caching sai ngữ cảnh

Một kết quả introspection cho Orders được dùng tại Billing mà không so khớp lại audience hoặc không xét caller context. Cache cần namespace/context và vẫn kiểm tra audience trên mọi request.

### Lỗi 8 — Bỏ qua quyền tài nguyên

Audience đúng Orders và scope `orders.read` không cho user quyền đọc tất cả đơn hàng. RS còn kiểm tra tenant, owner, ACL và chính sách nghiệp vụ hiện tại.

### Lỗi 9 — Đọc `aud` từ token opaque như JWT

Một opaque token không phải dữ liệu claims đáng tin để RS tự parse. Đừng tin đoạn chuỗi có vẻ chứa `aud` hoặc decode một cấu trúc nội bộ không được công bố làm giao thức.

### Lỗi 10 — Dùng `aud` của JWT chưa verify

JWT payload có thể decode được mà không cần khóa; attacker có thể tự tạo payload có `aud` mong muốn. Phải verify chữ ký, issuer, algorithm/key và các claims liên quan **trước** khi tin `aud`.

## 11. Bộ kiểm thử dành cho audience metadata

| Kịch bản | Kết quả mong đợi |
| --- | --- |
| Opaque token active, `aud` đúng Orders, đủ scope và quyền | RS cho phép |
| Opaque token `active: false` dù `aud` đúng | RS từ chối |
| Token active nhưng `aud` Billing gửi vào Orders | RS từ chối |
| `aud` sai kiểu số/object/null | RS không cấp quyền |
| `aud` không xuất hiện, nhưng RS yêu cầu audience và không có binding tương đương | RS không cấp quyền |
| `aud` mảng chứa đúng Orders và một API khác, policy cho phép | RS tiếp tục kiểm tra các điều kiện khác |
| `aud` mảng không chứa Orders | RS từ chối |
| `aud` là mảng rỗng | RS không cấp quyền |
| `aud` mảng có phần tử không phải chuỗi | RS không cấp quyền theo schema chặt chẽ |
| `aud` có hostname `api.orders.example.attacker.test` | Không được match nhờ prefix |
| `aud` có trailing slash khác định danh đăng ký | Chỉ chấp nhận nếu hợp đồng normalization quy định rõ |
| Token đúng audience nhưng thiếu scope `orders.read` | RS từ chối thao tác |
| Token đúng audience/scope nhưng sai tenant hoặc owner | Backend từ chối tài nguyên |
| Client xin `resource` không đăng ký | AS từ chối yêu cầu cấp token |
| Client thay `resource` khi refresh để vượt grant | AS không mở rộng audience trái policy |
| Service A forward token chỉ dành cho A sang B | B từ chối nếu không có audience B |
| Gateway route sang Billing nhưng dùng policy audience Orders | Test phát hiện lỗi cấu hình, không allow sai |
| Cache Orders được sử dụng tại caller Billing | Không bỏ qua so khớp audience/context |
| Token bị thu hồi, cache active còn hạn | Đo độ trễ thu hồi theo TTL/invalidation |
| AS timeout và không có cache đúng hạn | Không cấp quyền, báo lỗi dịch vụ |
| AS HTTP 200 nhưng thiếu `active` | Không cấp quyền |
| JWT ký đúng, `aud` sai | JWT RS từ chối |
| JWT chưa verify nhưng payload chứa `aud` đúng | RS không tin payload |
| Multi-tenant cùng audience Orders nhưng user khác tenant | RS từ chối truy cập chéo tenant |

Nên đo thêm **số audience mismatch**, lỗi thiếu metadata, truy vấn `resource` bất hợp lệ, tỉ lệ cache hit/miss, latency introspection, số trường hợp cross-resource replay và thời gian phản ánh thu hồi ở các RS. Không ghi nguyên văn Bearer token vào audit/tracing.

## 12. Checklist hợp đồng AS–RS về audience

Trước khi đưa hệ thống vào production, thống nhất:

1. **Định danh audience chuẩn:** từng Resource Server có URI/ID nào, có alias không, khi nào thay đổi và do ai quản trị?
2. **Nguồn audience:** AS đăng ký tài nguyên như thế nào; có dùng `resource` theo RFC 8707 không; nếu thiếu `resource` thì chọn mặc định nào?
3. **Quyền yêu cầu:** client/grant/tenant nào được xin token cho audience nào; scope nào hợp lệ trên từng resource?
4. **Định dạng phản hồi:** introspection có trả `aud` không, là string hay array, schema và giới hạn dữ liệu cụ thể?
5. **Caller visibility:** Resource Server nào được introspect token và nhận metadata; việc trả `active` có phụ thuộc caller/audience không?
6. **Validation tại RS:** cách xác định expected audience từ route, cách so khớp chính xác và điều kiện từ chối khi metadata thiếu/sai?
7. **API gateway:** gateway ánh xạ route sang audience ra sao; backend nhận ngữ cảnh tin cậy thế nào; chống đường bypass bằng gì?
8. **Phân quyền bổ sung:** scope, tenant, subject/client và quyền tài nguyên có được kiểm tra độc lập với audience không?
9. **Vòng đời:** token hết hạn/thu hồi/refresh/token exchange có giữ đúng ranh giới audience không?
10. **Cache và chịu lỗi:** TTL, namespace caller, invalidation, giới hạn trễ thu hồi và fail-closed khi AS không khả dụng?
11. **Kiểm thử & quan sát:** negative test sai audience, sai kiểu, đa audience, cache chéo RS, cấu hình gateway và thay đổi định danh?
12. **Bảo vệ dữ liệu:** TLS, xác thực introspection, che token/credential trong log, phân quyền metadata và audit có kiểm soát?

**Kết luận:** Audience metadata trả lời câu hỏi **“access token này được dự định dùng tại Resource Server nào?”**. Với opaque token, Resource Server thường nhận câu trả lời từ **Authorization Server qua introspection**; `aud` là metadata **tùy chọn theo RFC 7662 nhưng có thể bắt buộc theo hợp đồng bảo mật của API**. Chỉ khi token **active, đúng audience, đủ scope, còn hạn và chủ thể có quyền với tài nguyên cụ thể**, Resource Server mới được cho phép request. Caching, thu hồi và xử lý lỗi phải giữ nguyên ranh giới đó, thay vì làm token dùng được ngoài phạm vi đã cấp.

### Tài liệu chuẩn tham khảo

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** các vai trò OAuth, access token, scope và grant.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** Bearer header và các phản hồi `invalid_token`, `insufficient_scope`.
- **RFC 7662 — OAuth 2.0 Token Introspection:** `active` và `aud` trong metadata introspection.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** tham số `resource` và xác định Resource Server dự kiến nhận access token.
- **RFC 8693 — OAuth 2.0 Token Exchange:** cấp token mới cho audience/resource được chấp thuận.
- **RFC 7519 — JSON Web Token (JWT):** ngữ nghĩa claim `aud` của JWT.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** xác minh audience trong JWT access token.
- **RFC 8725 — JSON Web Token Best Current Practices:** xác minh issuer, key, algorithm và audience an toàn.
- **RFC 7009 — OAuth 2.0 Token Revocation:** thu hồi token và cập nhật trạng thái.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** khuyến nghị bảo mật OAuth 2.0.
