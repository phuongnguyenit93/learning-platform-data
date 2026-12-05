# Audience là gì trong OAuth 2.0 và opaque access token?

> **Chương:** Audience
> **Bài học:** Audience là gì
> **Bối cảnh:** OAuth 2.0 sử dụng opaque access token; Resource Server (RS) thường xác minh trạng thái và metadata bằng Token Introspection tại Authorization Server (AS).
> **Mục tiêu:** Hiểu audience xác định token được cấp cho API/tài nguyên nào, phân biệt với scope, client ID và chủ thể; biết cách cấp, truyền, xác minh và hạn chế token theo đúng đích.

## 1. Audience trả lời câu hỏi nào?

Một client được cấp access token để gọi **Orders API**. Nếu client lấy cùng access token đó gửi đến **Payments API**, Payments API có nên chấp nhận không? **Không**, nếu token chỉ được cấp cho Orders API.

**Audience** là tập những bên nhận dự kiến của access token, thường là **Resource Server hoặc tài nguyên được bảo vệ** mà token được phép sử dụng. Audience trả lời câu hỏi:

> **“Access token này được phát hành để trình tại API hoặc tài nguyên nào?”**

Ví dụ:

```text
Orders API audience:   https://api.example.com/orders
Payments API audience: https://api.example.com/payments

Token A: aud = Orders API, scope = orders:read
Token B: aud = Payments API, scope = payments:create
```

Token A không được dùng tại Payments API, dù nó chưa hết hạn và Authorization Server cho biết nó đang hoạt động. Token B cũng không phải credential để đọc đơn hàng ở Orders API.

**Audience chỉ là điều kiện về đích nhận, không phải giấy phép truy cập mọi chức năng của đích đó.** RS còn phải kiểm trạng thái token, thời hạn, scope, các ràng buộc bảo mật và quyền trên đối tượng cụ thể.

## 2. Vì sao audience là một ranh giới bảo mật?

Một bearer access token bị đánh cắp có thể được người khác trình lại nếu không có ràng buộc người trình. Nếu token được các API chấp nhận chỉ vì `active: true`, một token bị lộ ở API ít nhạy cảm có thể bị lạm dụng tại API nhạy cảm hơn.

Audience giới hạn **nơi credential có thể được chấp nhận**:

- Token cho Orders chỉ dùng tại Orders, không được mặc nhiên đi sang Payments.
- Một token dành cho môi trường thử nghiệm không nên được sử dụng ở API production nếu hai môi trường có audience tách biệt.
- Một token dành cho dịch vụ báo cáo không nên được dùng để gọi dịch vụ quản trị chỉ vì có scope `read` tương tự.
- Khi một dịch vụ làm trung gian gọi dịch vụ khác, nó không được tự chuyển tiếp token sai audience đến downstream.

Nếu RS **không kiểm audience**, có thể xuất hiện lỗi *cross-resource token misuse* hoặc *token substitution*: một token hợp lệ đối với tài nguyên A bị chấp nhận sai tại B.

Audience giúp thu hẹp phạm vi tác hại nhưng **không chống đánh cắp token**, không xác thực riêng người đang trình bearer token và không thay thế kiểm tra scope/tenant/owner.

## 3. Vai trò của audience trong luồng OAuth 2.0

Bốn thành phần cần phân biệt là:

| Thành phần | Ví dụ | Trách nhiệm |
| --- | --- | --- |
| **Client** | `storefront-web` | Xin token theo grant hợp lệ, gửi token đến đúng API |
| **Authorization Server** | `https://auth.example.com` | Quyết định client/grant được nhận token cho resource nào |
| **Resource Server** | Orders API, Payments API | Xác minh token được cấp cho **chính mình** |
| **Resource Owner / subject** | `customer-42` | Chủ thể được token đại diện trong một số grant |

```mermaid
flowchart LR
    C[Client storefront-web] -->|Xin token cho Orders| AS[Authorization Server]
    AS -->|Token T: audience Orders| C
    C -->|Bearer T| O[Orders API]
    C -.->|Bearer T: sai đích| P[Payments API]
    O -->|Introspection T| AS
    P -->|Introspection T nếu nhận| AS
```

AS lựa chọn audience theo **client, grant, resource được yêu cầu và chính sách**. RS dùng audience từ nguồn tin cậy để so sánh với audience mà nó chấp nhận. Client không thể thay đổi audience bằng cách gửi chuỗi token tới một URL khác.

## 4. Audience khác scope ở điểm nào?

Đây là hai chiều riêng của quyền hạn:

- **Audience:** token có thể sử dụng **ở đâu**?
- **Scope:** token được cấp quyền **làm gì**?

| Thuộc tính | Audience | Scope |
| --- | --- | --- |
| Câu hỏi chính | Token dành cho RS/tài nguyên nào? | Token được cấp loại hành động nào? |
| Ví dụ | `https://api.example.com/orders` | `orders:read` |
| Bên quyết định | AS theo resource/grant/policy | AS theo grant/policy |
| Bên sử dụng | RS so khớp ID của mình | RS đối chiếu endpoint và hành động |
| Sai điều kiện | Token không hợp lệ cho RS hiện tại | Token hợp lệ nhưng thiếu phạm vi quyền |
| Có thay thế ACL? | Không | Không |

Ví dụ một token có:

```json
{
  "aud": ["https://api.example.com/orders"],
  "scope": "orders:read"
}
```

Token có thể được dùng để **xin đọc một đơn** ở Orders API, nhưng không dùng để tạo đơn (`orders:write`) hoặc thanh toán ở Payments API. Ngay cả thao tác đọc cũng bị từ chối nếu người dùng không có quyền với đơn cụ thể.

Ví dụ scope `read` của Orders và `read` của Payments **không đương nhiên có cùng ý nghĩa**. Audience giúp RS tránh lấy một scope từ ngữ cảnh khác làm quyền cho API của mình.

## 5. Audience khác `client_id`, `sub` và `iss`

Một phản hồi introspection minh họa:

```json
{
  "active": true,
  "client_id": "storefront-web",
  "sub": "customer-42",
  "aud": ["https://api.example.com/orders"],
  "iss": "https://auth.example.com",
  "scope": "orders:read",
  "exp": 1893495600
}
```

| Trường | Trả lời câu hỏi | Ví dụ |
| --- | --- | --- |
| `client_id` | OAuth client **nào đã yêu cầu token**? | `storefront-web` |
| `sub` | Token đại diện cho **chủ thể nào**? | `customer-42` |
| **`aud`** | Token dành cho **tài nguyên/RS nào**? | Orders API |
| `iss` | **AS/issuer nào** phát hành token? | `https://auth.example.com` |
| `scope` | Token có **những phạm vi quyền nào**? | `orders:read` |
| `exp` | Token **hết hạn khi nào**? | Unix timestamp |

Một client có thể xin hai token: một cho Orders và một cho Payments. Hai token có cùng `client_id` nhưng khác `aud`. Hai người dùng cùng đăng nhập qua một ứng dụng cũng có thể có cùng `client_id` nhưng khác `sub`.

Đối với `client_credentials`, token thường đại diện cho **workload** thay vì người dùng cuối; `sub` có thể vắng mặt hoặc có ngữ nghĩa riêng. Dù vậy audience vẫn xác định **dịch vụ đích** chứ không phải danh tính client.

## 6. Audience có nằm trong chuỗi opaque token không?

Với **opaque reference token**, chuỗi client nhận thường là một handle ngẫu nhiên:

```text
access_token = "Qq8m1...aT5w"   // Chỉ minh họa
```

Thông tin đích nhận nằm ở trạng thái/metadata do AS quản lý, chẳng hạn:

```json
{
  "token_lookup_key": "<HMAC-of-raw-token>",
  "client_id": "storefront-web",
  "subject_id": "customer-42",
  "audiences": ["https://api.example.com/orders"],
  "scopes": ["orders:read"],
  "expires_at": 1893495600,
  "revoked_at": null
}
```

Đây là **schema logic minh họa**, không phải yêu cầu lưu trữ của RFC. AS có thể dùng database quan hệ, key-value store hoặc kiến trúc khác.

Opaque token **không cần chứa claim có thể đọc được**. RS không được suy audience từ tiền tố, độ dài hoặc các ký tự của token. Để xác minh, RS thường hỏi AS qua **Token Introspection theo RFC 7662**.

**Opaque không có nghĩa là không có audience.** Audience là dữ kiện về quyền cấp token; việc dữ kiện đó không hiện ra trên chuỗi bí mật chỉ thay đổi **cách lấy thông tin**, không thay đổi ngữ nghĩa.

## 7. Ba chuẩn liên quan đến audience

### RFC 8707 – Resource Indicators for OAuth 2.0

[RFC 8707](https://www.rfc-editor.org/rfc/rfc8707.html) mô tả tham số **`resource`** để client đề nghị resource nơi access token sẽ được sử dụng, trong các luồng được hỗ trợ. AS xét đề nghị này với đăng ký client, grant và chính sách trước khi phát hành token hướng đích.

### RFC 7662 – OAuth 2.0 Token Introspection

[RFC 7662, mục 2.2](https://www.rfc-editor.org/rfc/rfc7662.html#section-2.2) định nghĩa metadata **`aud`** dưới dạng một chuỗi hoặc danh sách chuỗi cho audience của token. **`aud` là trường tùy chọn**; chỉ `active` là trường bắt buộc của introspection response.

### RFC 7519 – JSON Web Token

[RFC 7519, mục 4.1.3](https://www.rfc-editor.org/rfc/rfc7519.html#section-4.1.3) quy định claim **`aud`** cho JWT; bên xử lý JWT phải nhận diện mình là một audience được chấp nhận, nếu không JWT phải bị từ chối.

| Trường | Xuất hiện ở đâu? | Ý nghĩa |
| --- | --- | --- |
| `resource` | Yêu cầu OAuth theo RFC 8707 | Client đề nghị protected resource đích |
| `aud` trong introspection | Metadata AS trả cho RS theo RFC 7662 | Audience của token đang được kiểm tra |
| `aud` trong JWT | Claim token theo RFC 7519 | Đích nhận của JWT, cần kiểm sau xác minh chữ ký |

`resource` và `aud` liên hệ về mục tiêu nhưng **không phải cùng một tham số**. AS phải kiểm resource được yêu cầu rồi quyết định audience của token, chứ không sao chép mọi giá trị client gửi.

## 8. Authorization Server cấp token hướng audience như thế nào?

Một quy trình phát hành thông thường:

1. Nhận request token theo grant hợp lệ và xác thực client khi cần.
2. Xác định resource được yêu cầu hoặc resource mặc định theo cấu hình.
3. Kiểm tra client/grant có quyền với resource đó không.
4. Xác định scope được phép **trong ngữ cảnh resource**; tránh cấp scope không thuộc resource.
5. Chọn lifetime, loại token và các ràng buộc bảo mật.
6. Sinh opaque secret đủ entropy; lưu metadata gồm audience và trạng thái.
7. Trả token **chỉ sau khi ghi trạng thái thành công**.

Ví dụ request với `client_credentials` và Resource Indicator, dùng URL giả định:

```http
POST /oauth/token HTTP/1.1
Host: auth.example.com
Authorization: Basic <registered-client-credentials>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=client_credentials&scope=orders%3Aread&resource=https%3A%2F%2Fapi.example.com%2Forders
```

AS chỉ nên cấp token khi `orders:read` tại Orders resource được client và grant cho phép. Nếu resource đích không được hỗ trợ/chấp thuận, RFC 8707 có lỗi `invalid_target` phù hợp với trường hợp không thể cấp token cho resource được đề nghị.

Ví dụ token endpoint response:

```json
{
  "access_token": "<random-opaque-token>",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "orders:read"
}
```

Token endpoint **không bắt buộc** trả `aud` như một trường chuẩn trong response ở ví dụ này. Đích nhận thực tế được AS quản lý và RS xác minh qua metadata tin cậy.

### Khi client không gửi `resource`

Một AS không triển khai RFC 8707 có thể sử dụng audience mặc định hoặc quy tắc riêng theo client/grant. Cần ghi rõ mặc định này; **không nên coi token thiếu resource indicator là token dùng được ở mọi API**.

## 9. Audience identifier có nhất thiết là URL endpoint không?

**Không.** Audience là **định danh logic của bên nhận**, không nhất thiết trùng toàn bộ URL request.

Ví dụ một Resource Server được cấu hình:

```text
Audience (logic):  https://api.example.com/orders

Các endpoint:
  GET  /orders/123
  POST /orders
  GET  /orders/123/items
```

Cả ba endpoint có thể thuộc cùng protected resource. RS xác minh audience **đúng ID được cấu hình** thay vì so sánh token với từng URL endpoint.

Khi dùng RFC 8707, `resource` được biểu diễn bằng **absolute URI** theo các điều kiện của chuẩn. URI định danh này có thể được AS chuyển thành audience ID nhất quán trong hợp đồng nội bộ. Điều quan trọng là hai bên **thống nhất giá trị nào xác định cùng một resource**.

Ví dụ ba giá trị:

```text
orders-api
https://api.example.com/orders
https://orders.internal.example.com
```

Chúng không tự động đồng nghĩa. Đội thiết kế phải quy định canonical audience được AS phát hành và RS so khớp. Đừng thay audience theo hostname của từng pod/replica nếu không có kế hoạch tương thích.

### Tại sao không so prefix?

```text
Audience hợp lệ: https://api.example.com/orders
Giá trị khác:    https://api.example.com/orders-admin
```

Nếu RS kiểm “bắt đầu bằng `https://api.example.com/orders`” thì hai giá trị có thể bị coi là cùng audience. Đây là lỗi định danh. Phép kiểm audience nên là **so khớp đúng toàn bộ chuỗi đã thống nhất**, không so substring/prefix hoặc tên chứa `orders`.

## 10. Introspection trả audience như thế nào?

Opaque token thường được RS xác minh qua RFC 7662:

```http
POST /oauth/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <resource-server-credentials>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=<opaque-access-token>&token_type_hint=access_token
```

AS xác thực bên gọi introspection, kiểm trạng thái token và chính sách tiết lộ metadata. Với token active, response có thể là:

```json
{
  "active": true,
  "client_id": "storefront-web",
  "sub": "customer-42",
  "scope": "orders:read",
  "aud": ["https://api.example.com/orders"],
  "iss": "https://auth.example.com",
  "iat": 1893492000,
  "exp": 1893495600
}
```

Nếu token không hoạt động, AS có thể trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
```

**HTTP 200 từ introspection chỉ có nghĩa request tra cứu được xử lý**, không nghĩa access token hợp lệ. Trường `active` mới thể hiện trạng thái token.

AS có thể chủ động **không tiết lộ trạng thái/metadata cho một RS không được phép**, ví dụ trả `active: false` theo chính sách. Tuy nhiên RS vẫn cần tự kiểm `aud` khi được cung cấp: **được phép hỏi về token** và **được phép sử dụng token** là hai quyền khác nhau.

## 11. `aud` có thể là một chuỗi hoặc danh sách

RFC 7662 cho phép biểu diễn audience như chuỗi:

```json
{
  "active": true,
  "aud": "https://api.example.com/orders"
}
```

Hoặc danh sách chuỗi:

```json
{
  "active": true,
  "aud": [
    "https://api.example.com/orders",
    "https://api.example.com/reports"
  ]
}
```

Điều kiện của RS là **audience của mình xuất hiện chính xác** trong tập này. Không nên kiểm:

```javascript
// SAI: so khớp chuỗi con có thể gây sai audience.
const accepted = JSON.stringify(info.aud).includes("orders");
```

Một hàm kiểm phù hợp hơn:

```javascript
function audienceMatches(aud, expectedAudience) {
  if (typeof aud === "string") return aud === expectedAudience;

  if (Array.isArray(aud)) {
    return aud.length > 0 &&
      aud.every(value => typeof value === "string") &&
      aud.includes(expectedAudience);
  }

  return false;
}
```

Nếu `aud` không có, số, đối tượng JSON hoặc danh sách chứa phần tử sai kiểu, RS không thể khẳng định token dành cho mình. **`aud` là OPTIONAL theo RFC 7662**, nhưng một RS yêu cầu kiểm audience phải có **hợp đồng AS–RS** đủ metadata và **fail closed** khi hợp đồng không được đáp ứng.

## 12. Kiểm audience tại Resource Server: đủ những bước nào?

Khi một opaque token đến Orders API, RS cần đánh giá các lớp:

1. Token được trình đúng cách (thường `Authorization: Bearer` qua HTTPS).
2. Introspection từ **AS đã cấu hình** thành công; `active` đúng là boolean `true`.
3. Metadata issuer, audience, expiry và not-before phù hợp hợp đồng.
4. `aud` chứa audience Orders API; nếu không, từ chối.
5. Scope đủ cho endpoint, chẳng hạn `orders:read`.
6. Nếu sender-constrained token được dùng, chứng minh DPoP/mTLS phù hợp request.
7. Chủ thể có quyền trên đơn hàng, tenant và trạng thái nghiệp vụ cụ thể.

```mermaid
flowchart TD
    A[RS nhận Bearer token] --> B[Tra introspection hoặc cache hợp lệ]
    B --> C{Kết quả có đáng tin?}
    C -->|Không| D[Từ chối do lỗi xác minh]
    C -->|Có| E{active là true?}
    E -->|Không| F[401 invalid_token]
    E -->|Có| G{aud chứa ID RS?}
    G -->|Không| F
    G -->|Có| H{Issuer, thời hạn và binding đúng?}
    H -->|Không| F
    H -->|Có| I{Scope đủ?}
    I -->|Không| J[403 insufficient_scope]
    I -->|Có| K{Quyền đối tượng đủ?}
    K -->|Không| L[403 hoặc 404]
    K -->|Có| M[Cho phép xử lý]
```

Token có audience đúng nhưng `scope` thiếu sẽ bị từ chối; token đủ scope nhưng audience sai cũng bị từ chối. **Không có bước nào cho phép bỏ qua kiểm audience chỉ vì kết quả introspection active.**

## 13. Pseudocode xác minh audience của Orders API

Ví dụ JavaScript sau mô tả logic quyết định **sau khi** response introspection đã được nhận từ AS tin cậy. Đây không phải toàn bộ middleware HTTP production.

```javascript
const TRUSTED_ISSUER = "https://auth.example.com";
const ORDERS_AUDIENCE = "https://api.example.com/orders";

function isAcceptedAudience(aud) {
  if (typeof aud === "string") return aud === ORDERS_AUDIENCE;
  if (!Array.isArray(aud) || aud.length === 0) return false;
  return aud.every(x => typeof x === "string") &&
         aud.includes(ORDERS_AUDIENCE);
}

function validateOrdersReadAccess(info, nowSeconds) {
  if (!info || info.active !== true) {
    return { allow: false, status: 401, code: "invalid_token" };
  }

  const hasNbf = Object.prototype.hasOwnProperty.call(info, "nbf");
  const validContext =
    info.iss === TRUSTED_ISSUER &&
    isAcceptedAudience(info.aud) &&
    Number.isSafeInteger(info.exp) &&
    nowSeconds < info.exp &&
    (!hasNbf || (
      Number.isSafeInteger(info.nbf) && nowSeconds >= info.nbf
    ));

  if (!validContext) {
    return { allow: false, status: 401, code: "invalid_token" };
  }

  // Trong ví dụ này scope là trường bắt buộc theo hợp đồng AS–RS.
  if (typeof info.scope !== "string") {
    return {
      allow: false,
      status: 503,
      code: "introspection_contract_error"
    };
  }

  const scopes = new Set(info.scope.split(/\s+/).filter(Boolean));
  if (!scopes.has("orders:read")) {
    return { allow: false, status: 403, code: "insufficient_scope" };
  }

  // Chưa cho truy cập tài nguyên: handler còn kiểm owner/tenant/ACL.
  return { allow: true, subject: info.sub ?? null };
}
```

Các giới hạn cần ghi nhớ:

- `iss`, `aud`, `exp` và `scope` là những metadata mà **Orders API trong ví dụ yêu cầu**, không phải mọi trường đều bắt buộc theo RFC 7662.
- Nếu `active: false`, từ chối. Nếu introspection timeout, HTTP 5xx, AS trả HTTP 401 do credential RS sai hoặc JSON lỗi, **không** đẩy vào hàm như một response đã xác minh; adapter phải fail closed và phân biệt lỗi hạ tầng.
- Sai audience thường dẫn tới `401 invalid_token`; token hợp lệ nhưng thiếu scope thường `403 insufficient_scope`. Mã HTTP cụ thể phải phù hợp hợp đồng API.
- Nếu dùng mTLS/DPoP, RS còn kiểm chứng bên trình token; ví dụ chỉ kiểm metadata.
- Không lấy audience từ `X-Token-Audience` hoặc query parameter do client tự gửi.

## 14. Một token có thể dùng cho nhiều Resource Server không?

Có thể, nếu AS **chủ động** cấp multi-audience token và RS được thiết kế để chấp nhận. Tuy nhiên, token một audience thường giúp giới hạn rủi ro rõ hơn.

| Thiết kế | Ưu điểm | Đánh đổi |
| --- | --- | --- |
| **Một token cho một RS** | Dễ hiểu, giảm phạm vi lộ token, kiểm chính sách rõ | Cần token riêng cho API khác |
| Một token cho vài RS tin cậy lẫn nhau | Đỡ phải xin nhiều token | Credential có thể được trình tại nhiều API |
| Token cho một gateway chung | Tập trung xác minh ở ingress | Backend phải xác thực gateway và kiểm quyền theo tuyến |
| Token exchange cho downstream | Mỗi hop dùng token đúng đích, có thể downscope | Cần grant/policy và giao thức hỗ trợ |

RFC 8707 có thể cho phép chỉ định nhiều protected resource trong một số luồng. **AS không bắt buộc chấp nhận mọi tổ hợp resource mà client yêu cầu.** Việc cấp token cho nhiều RS cần đánh giá mối quan hệ scope–resource, vùng tin cậy và tác hại nếu token bị lộ.

Ví dụ cùng scope `read` ở Orders và Payments không có nghĩa một multi-audience token với `read` là đủ rõ về quyền; cần định nghĩa scope không mơ hồ hoặc tách token theo resource.

## 15. Audience trong kiến trúc API Gateway và microservice

Một client gọi gateway, gateway chuyển đến Orders API, Orders API lại cần gọi Payments API:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant G as API Gateway
    participant O as Orders API
    participant AS as Authorization Server
    participant P as Payments API

    C->>G: Token T dành cho Orders
    G->>AS: Introspect T và kiểm tuyến
    AS-->>G: active=true, aud=Orders
    G->>O: Request/principal qua kênh tin cậy
    O->>AS: Xin token cho Payments theo grant hợp lệ
    AS-->>O: Token U có aud=Payments
    O->>P: Trình Token U
    P->>AS: Introspect U
    AS-->>P: active=true, aud=Payments
    P-->>O: Kết quả theo scope/quyền Payments
    O-->>G: Kết quả Orders
    G-->>C: HTTP response
```

Đây là **mô hình minh họa**: Orders API không được phép xin token Payments chỉ vì nó đang là trung gian. AS phải kiểm grant và chính sách; trong các hệ thống phù hợp có thể dùng **[RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693.html)** để xin token với audience/resource mới.

Cần bảo vệ thêm:

- Gateway không tin header `X-User-Id`, `X-Scope` do client gửi; phải xóa/ghi đè và dùng kênh nội bộ xác thực.
- Backend không được lộ một tuyến phụ có thể bỏ qua xác minh ở gateway.
- Dịch vụ downstream không được nhận token sai audience chỉ vì token được chuyển qua mạng nội bộ.
- Một gateway là **audience chung** vẫn cần policy tuyến và phân quyền từng backend; không mặc định có quyền với mọi service sau gateway.

## 16. So sánh audience trong opaque token và JWT

Audience có cùng ý nghĩa “đích nhận dự kiến”, nhưng cách RS thu thập và xác minh khác:

| Nội dung | Opaque reference access token | JWT access token |
| --- | --- | --- |
| Dạng chuỗi | Handle bí mật, không cần chứa claim đọc được | Claim trong payload token có cấu trúc |
| Lấy audience | Metadata từ AS qua introspection/lookup tin cậy | Claim `aud` sau kiểm chữ ký và claim |
| Chữ ký cục bộ | Thường không áp dụng cho random handle | RS phải kiểm đúng chữ ký, thuật toán, khóa |
| Thu hồi trước hạn | AS quản lý trạng thái; RS thấy qua introspection/cache | Cần cơ chế bổ sung nếu chỉ kiểm chữ ký |
| Sai audience | RS từ chối | RS từ chối |
| Lỗi thường gặp | Chỉ kiểm `active` mà quên `aud` | Chỉ kiểm chữ ký mà quên `aud` |

Một JWT có chữ ký hợp lệ **không đồng nghĩa token dành cho mọi API**. Tương tự, `active: true` từ introspection **không đồng nghĩa token được dùng ở RS hiện tại**. Audience là một trong những kiểm tra bắt buộc theo hợp đồng bảo mật của các hệ thống cần giới hạn đích nhận.

JWT vẫn có thể được introspect; opaque token cũng không nhất thiết dùng đúng một schema database. Định dạng token và thiết kế kiểm tra trạng thái là hai lựa chọn liên quan nhưng khác nhau.

## 17. Audience và revocation/caching

Một RS có thể cache phản hồi introspection để giảm số lần liên hệ AS. Cache thường giữ `active`, `aud`, `scope`, `exp` và metadata cần thiết.

Ví dụ:

```text
10:00  RS introspect token T: active=true, aud=Orders.
10:02  AS thu hồi T.
10:03  RS còn cache active=true -> có thể vẫn xem token active.
10:05  Cache hết TTL hoặc được invalidated -> active=false.
```

**Audience và revocation là hai điều kiện độc lập**. Nếu token có audience Payments, Orders API phải từ chối ngay cả khi cache `active: true`. Nếu token có audience Orders nhưng đã revoked, Orders cũng phải từ chối sau khi trạng thái mới được nhìn thấy.

Các lưu ý thực hành:

- Cache token theo khóa an toàn, chẳng hạn HMAC fingerprint; không log raw bearer token.
- Phân biệt issuer/RS hoặc ngữ cảnh truy vấn khi metadata được AS giới hạn theo caller.
- Kiểm audience ở **mỗi request** từ metadata đáng tin, không cache một cờ `authorized=true` chung cho mọi endpoint.
- TTL không được vượt `exp` và phải nằm trong giới hạn chậm thu hồi đã cam kết.
- Cache invalidation giảm độ trễ nhưng phải có TTL hữu hạn nếu sự kiện bị mất.
- Nếu AS lỗi và cache đã hết hạn, RS không được bỏ kiểm audience hoặc cho phép mù quáng.

## 18. Khi audience thiếu hoặc sai: trả lỗi gì?

Theo RFC 7662, `aud` là **tùy chọn**. Đối với RS có yêu cầu bảo vệ audience, thiếu trường này là **thiếu dữ kiện theo hợp đồng triển khai**, không phải mặc định token dành cho mọi RS.

| Tình huống | Bản chất | Xử lý phù hợp |
| --- | --- | --- |
| Token `active: false` | Token inactive hoặc AS không tiết lộ | Từ chối, thường `401 invalid_token` |
| Token active, `aud` chứa ID RS | Audience đúng | Kiểm tiếp scope/thời hạn/ACL |
| Token active, `aud` chỉ chứa API khác | Token không dành cho RS | Thường `401 invalid_token` |
| Token active, `aud` thiếu nhưng RS yêu cầu | Thiếu metadata theo hợp đồng | Fail closed, cảnh báo lỗi tích hợp; mã lỗi tùy API |
| `aud` có kiểu sai | Không đủ metadata tin cậy | Từ chối và ghi lỗi schema |
| Introspection HTTP `401` do credential RS sai | RS không được AS xác thực | Lỗi hạ tầng/cấu hình, không khẳng định token client sai |
| AS timeout/TLS lỗi/`5xx` | Chưa biết trạng thái token | Fail closed; có thể dùng cache **còn hạn** nếu policy cho phép |
| Token audience đúng nhưng thiếu scope | Token hợp lệ thiếu quyền | Thường `403 insufficient_scope` |

Sai audience đã xác minh là lý do từ chối token tại RS. Thiếu metadata do AS không đáp ứng hợp đồng cần phân loại riêng để nhóm vận hành sửa tích hợp, tránh quy kết sai cho client.

Các HTTP error/`WWW-Authenticate` nên áp dụng theo [RFC 6750](https://www.rfc-editor.org/rfc/rfc6750.html) và hợp đồng API. Không trả ra chi tiết nội bộ như token, credential introspection, cấu hình audience bí mật hoặc metadata của người dùng khác.

## 19. Ví dụ thực tế: Checkout dùng Orders và Payments

Giả sử:

```text
Authorization Server: https://auth.example.com
OAuth Client:          checkout-web
Orders audience:       https://api.example.com/orders
Payments audience:     https://api.example.com/payments

Token T1:
  aud    = Orders
  scope  = orders:read orders:write

Token T2:
  aud    = Payments
  scope  = payments:create
```

| Yêu cầu | Token gửi | Audience | Kết quả |
| --- | --- | --- | --- |
| `GET /orders/123` | T1 | Orders | Có thể cho phép sau kiểm owner |
| `POST /orders` | T1 | Orders | Có thể cho phép nếu đủ `orders:write` |
| `POST /payments` | **T1** | **Sai Payments** | **Từ chối** |
| `POST /payments` | T2 | Payments | Có thể cho phép nếu có `payments:create` |
| `GET /orders/123` | **T2** | **Sai Orders** | **Từ chối** |
| `GET /orders/123` | T1 đã revoked | Orders đúng nhưng token inactive | Từ chối |
| `POST /payments` | T2 hết hạn | Payments đúng nhưng expiry sai | Từ chối |

Nếu SDK nhầm T1 sang Payments, kiểm audience ngăn token Orders bị chấp nhận tại API thanh toán. Tuy nhiên token Orders vẫn đã bị gửi nhầm đến một bên không phải đích dự kiến — đó là lý do client nên lưu/chọn token đúng resource ngay từ đầu và không log credential.

Orders API còn phải kiểm `customer-42` có quyền với đơn 123; Payments phải kiểm chính sách thanh toán. **Đúng audience không bảo đảm quyền trên đối tượng nghiệp vụ.**

## 20. Những lỗi audience thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ kiểm `active`, bỏ `aud` | Token API khác có thể được chấp nhận sai | RS kiểm audience của chính mình |
| Nhầm `client_id` là audience | Kiểm sai vai trò | Tách client và resource target |
| Coi scope là audience | Scope tương tự trên hai API bị hiểu nhầm | Kiểm cả hai |
| Cho client tự đặt audience qua header | Dữ liệu không tin cậy | Chỉ lấy metadata đã xác thực từ AS |
| AS cấp token cho mọi `resource` client đề nghị | Client xin quyền sai đích | Kiểm resource theo client/grant/policy |
| So audience bằng prefix hoặc substring | URI gần giống được chấp nhận nhầm | So chính xác ID |
| Dùng URL pod làm audience | Triển khai đổi gây không nhất quán | Dùng định danh logic ổn định |
| Multi-audience mặc định | Tăng phạm vi credential bị lộ | Ưu tiên token theo protected resource |
| Chuyển token Orders xuống Payments | Token sai đích, dễ vi phạm ranh giới | Xin token downstream phù hợp |
| `aud` vắng mặt thì allow | Token không được chứng minh là dành cho RS | Fail closed theo hợp đồng |
| Cache chung không phân biệt issuer/RS | Dùng nhầm metadata khác ngữ cảnh | Phân tách khóa và quyền truy vấn |
| Quên ACL sau khi audience đúng | Có thể đọc đối tượng tenant khác | Kiểm owner/tenant/ACL |

## 21. Ma trận kiểm thử tích hợp

| Trường hợp | Kết quả mong đợi |
| --- | --- |
| Token đúng audience, active, đủ scope | Chuyển sang kiểm quyền nghiệp vụ |
| Token active nhưng audience khác | Từ chối |
| Token audience đúng nhưng thiếu scope | `403 insufficient_scope` nếu phù hợp |
| Token đúng audience nhưng hết hạn | Từ chối |
| `aud` là string đúng ID | Chấp nhận kiểu nếu hợp đồng hỗ trợ |
| `aud` là array string chứa ID | Chấp nhận kiểu nếu hợp đồng hỗ trợ |
| `aud` array có số/null/đối tượng | Từ chối metadata sai kiểu |
| `aud` thiếu nhưng RS bắt buộc cần | Fail closed |
| `aud` dạng `orders-admin`, RS đợi `orders` | Không khớp nhầm |
| Nhiều issuer cấp cùng audience string | Chỉ tin issuer đã cấu hình |
| Client yêu cầu resource không được phép | AS từ chối, không cấp token sai đích |
| Client không gửi `resource` | AS dùng policy mặc định rõ hoặc từ chối |
| Gateway chuyển token sai audience xuống backend | Downstream từ chối hoặc dùng token mới |
| Introspection trả `active: false` | RS từ chối dù `aud` có vẻ đúng |
| Introspection HTTP `401` do RS credential sai | Báo lỗi tích hợp, không kết luận token client sai |
| AS timeout, không có cache hợp lệ | Fail closed |
| Token bị thu hồi trong khi cache còn active | Đo cửa sổ chậm thu hồi |
| Token sender-constrained nhưng proof sai | Từ chối dù đúng audience |
| API khác có scope cùng tên | Không chấp nhận token sai audience |
| Client gửi `X-Audience` giả | RS bỏ qua hoặc gateway xóa header |

Kiểm thử nên có fixture introspection response, giả lập lỗi AS và test end-to-end qua gateway/backend nếu có. Không chỉ kiểm trường hợp token hợp lệ: **những request gửi token đúng định dạng nhưng sai đích** mới chứng minh audience protection hoạt động.

## 22. Checklist production

### Authorization Server

- [ ] Đăng ký/định nghĩa protected resource và audience ID ổn định.
- [ ] Kiểm client, grant và resource trước khi cấp token.
- [ ] Nếu dùng RFC 8707, xử lý `resource` và `invalid_target` phù hợp.
- [ ] Không mặc định token không có resource được dùng ở mọi API.
- [ ] Lưu audience cùng metadata token và trả đúng theo hợp đồng introspection.
- [ ] Quản lý multi-audience có chủ đích; giới hạn scope theo resource.
- [ ] Bảo vệ token store, credential và metadata, không log raw token.

### Resource Server

- [ ] Cấu hình audience của chính RS từ nguồn tin cậy.
- [ ] Xác minh `active`, `iss`, `aud`, expiry và scope theo hợp đồng.
- [ ] So khớp audience chính xác, không so prefix/substring.
- [ ] Từ chối khi audience sai, thiếu hoặc không thể xác minh.
- [ ] Kiểm sender constraint và quyền tài nguyên khi áp dụng.
- [ ] Không nhận audience từ header/query do client khai.
- [ ] Cache introspection có TTL hữu hạn, không vượt expiry.
- [ ] Phân biệt token inactive với lỗi upstream, fail closed khi thiếu bằng chứng.

### Kiến trúc nhiều dịch vụ

- [ ] Gateway và backend có ranh giới xác thực rõ ràng.
- [ ] Không tự chuyển token dành cho RS A sang RS B.
- [ ] Token exchange chỉ diễn ra khi grant và policy cho phép.
- [ ] Đánh giá phạm vi ảnh hưởng khi token multi-audience bị lộ.
- [ ] Test riêng token substitution và audience mismatch.

## 23. Câu hỏi tự kiểm tra

**1. Audience của access token là gì?**

Là tập Resource Server/tài nguyên được dự kiến nhận token. Nó trả lời token **dùng ở đâu**.

**2. Audience khác scope thế nào?**

Audience giới hạn **đích nhận**; scope giới hạn **loại thao tác**. Cả hai đều cần kiểm.

**3. Token active và có `orders:read`, nhưng audience là Payments. Orders API có được nhận không?**

Không. Scope không thay thế audience.

**4. `client_id` có xác định audience không?**

Không. Client ID định danh ứng dụng xin token; audience định danh RS đích.

**5. Resource Server biết audience của opaque reference token bằng cách nào?**

Thường qua metadata introspection từ AS đáng tin cậy hoặc cơ chế lookup tương đương, không qua việc đọc chuỗi token.

**6. `aud` có bắt buộc trong mọi RFC 7662 response không?**

Không. Nhưng RS yêu cầu audience phải có hợp đồng metadata rõ ràng; thiếu dữ liệu thì không được mặc định cho phép.

**7. `resource` theo RFC 8707 và `aud` trong introspection có giống nhau không?**

Không. `resource` là chỉ thị tài nguyên **được đề nghị khi cấp token**; `aud` biểu diễn **đích nhận của token đã cấp**.

**8. Có thể kiểm audience bằng `startsWith` không?**

Không nên. Điều đó có thể nhận nhầm `orders` và `orders-admin`. Dùng exact match ID đã thống nhất.

**9. Tại sao multi-audience token rủi ro hơn token một audience?**

Vì cùng bearer token có thể được trình tại nhiều RS; nếu bị lộ, phạm vi sử dụng có thể rộng hơn.

**10. Orders cần gọi Payments. Có thể chuyển access token audience Orders không?**

Không mặc định. Cần token đúng audience Payments được cấp theo grant phù hợp, có thể qua token exchange khi được hỗ trợ.

**11. Audience đúng và scope đúng có cho phép đọc mọi đơn hàng không?**

Không. Resource Server còn kiểm owner, tenant, ACL và trạng thái nghiệp vụ.

**12. AS introspection timeout, RS không có cache hợp lệ. Có nên cho request qua vì token có vẻ đúng không?**

Không. Phải **fail closed** khi thiếu bằng chứng xác minh.

## 24. Tài liệu tham khảo

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749.html): client, AS, RS, grant, token và scope.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707.html): tham số `resource` và access token hướng protected resource.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html): `aud` trong metadata introspection.
- [RFC 7519 — JSON Web Token](https://www.rfc-editor.org/rfc/rfc7519.html): claim `aud` và nghĩa vụ kiểm audience của bên nhận JWT.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068.html): cấu trúc JWT access token.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html): trình Bearer token và các response lỗi.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693.html): đổi token cho audience/resource downstream.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009.html): thu hồi token trước hạn.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700.html): các thực hành bảo mật OAuth hiện đại.
- [RFC 8705 — Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705.html) và [RFC 9449 — OAuth 2.0 DPoP](https://www.rfc-editor.org/rfc/rfc9449.html): giới hạn việc dùng token bị đánh cắp qua ràng buộc người trình.

> **Ghi nhớ:** Audience xác định **Resource Server/tài nguyên nào được phép nhận access token**. AS cấp token theo grant và resource phù hợp; RS xác minh audience của **chính mình**, kể cả khi introspection trả `active: true`. Với opaque access token, audience thường nằm trong metadata của AS chứ không nằm trong chuỗi bearer. Kiểm audience phải đi cùng scope, expiry, revocation, sender binding và quyền trên tài nguyên cụ thể.
