# Trường `username` trong OAuth 2.0 Token Introspection Response

Trong chương **Introspection response** của module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**, bài này giải thích chính xác vai trò của trường **`username`** trong phản hồi **OAuth 2.0 Token Introspection** theo **RFC 7662**. Khi Resource Server (RS) nhận **opaque access token**, nó không đọc được quyền hay danh tính từ chuỗi token mà phải hỏi **Authorization Server (AS)** về trạng thái và metadata được phép nhận. `username` có thể xuất hiện trong phần metadata đó, nhưng **không phải trường bắt buộc và không phải bằng chứng đủ để phân quyền**.

Bài học tập trung vào ý nghĩa của `username`, sự khác biệt với `sub` và `client_id`, các trường hợp trường này vắng mặt, yêu cầu bảo vệ dữ liệu cá nhân, tác động của việc đổi tên đăng nhập và caching, cùng cách xây dựng Resource Server xử lý token an toàn qua scope, audience, thời hạn và thu hồi.

Sau khi học, bạn có thể giải thích khi nào nên dùng `username`, khi nào phải dùng định danh ổn định khác, xử lý phản hồi introspection có hoặc không có `username`, và tránh các lỗi đồng nhất danh tính khi API bảo vệ tài nguyên.

## 1. `username` là trường gì?

**RFC 7662, mục 2.2**, định nghĩa `username` là một trường **tùy chọn** trong phản hồi introspection: một định danh **dễ đọc đối với con người** dành cho **Resource Owner đã ủy quyền cho token**.

Ví dụ AS nhận request introspection từ Orders API và trả:

```json
{
  "active": true,
  "client_id": "orders-web",
  "username": "linh.nguyen",
  "sub": "user-8742",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "iss": "https://auth.example.test",
  "exp": 1893456900
}
```

Trong ví dụ này:

- `username: "linh.nguyen"` là nhãn nhận diện **dễ đọc** của Resource Owner; cách đặt tên do AS và hệ thống danh tính quyết định.
- `sub: "user-8742"` là định danh chủ thể theo hợp đồng AS, thường phù hợp hơn cho liên kết danh tính máy xử lý.
- `client_id: "orders-web"` là ứng dụng OAuth đã được cấp token, **không phải** tên người dùng.
- `active: true` cho biết AS xem token còn hoạt động trong ngữ cảnh introspection.
- `scope` và `aud` hỗ trợ RS quyết định token có phù hợp với thao tác và API hay không.
- `exp` là Unix timestamp tính theo **giây**; giá trị trên chỉ minh họa.

**Không có quy tắc OAuth bắt buộc `username` phải là email, tên tài khoản đăng nhập, tên đầy đủ, hoặc phải giống `sub`.** AS có thể trả biệt danh, tên đăng nhập nội bộ hoặc một nhãn dễ đọc theo chính sách; Resource Server phải dựa vào hợp đồng tích hợp để hiểu giá trị cụ thể.

> **Nguyên tắc chính:** `username` hữu ích để **hiển thị hoặc cung cấp ngữ cảnh thân thiện với con người** khi được phép; nó không thay thế việc xác minh `active`, audience, scope và quyền trên từng tài nguyên.

## 2. Vị trí của `username` trong luồng opaque token

Opaque access token thường là một chuỗi ngẫu nhiên mà client và RS không được tự suy diễn cấu trúc. Khi gọi API, client xuất trình token, còn RS dùng introspection để lấy bằng chứng tin cậy.

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant RS as Orders API (Resource Server)
    participant AS as Authorization Server
    participant TS as Token / Grant Store
    participant DB as Orders Database

    C->>RS: GET /v1/orders/123 + Bearer opaque-token
    RS->>AS: POST /introspect, token + xác thực riêng của RS
    AS->>TS: Tra token, grant, expiry, revoked, phạm vi
    TS-->>AS: Trạng thái và metadata
    AS-->>RS: active, sub, username, client_id, scope, aud, exp
    alt active=false hoặc xác minh thất bại
        RS-->>C: Từ chối hoặc lỗi tạm thời phù hợp
    else Token active và đủ điều kiện cho API
        RS->>RS: Kiểm tra audience, scope và principal tin cậy
        RS->>DB: Kiểm tra quyền đối với order 123
        DB-->>RS: Quyết định và dữ liệu được phép
        RS-->>C: Kết quả API theo chính sách
    end
```

**`username` chỉ là một trường metadata trong phản hồi; nó không phải opaque token và không phải credential để gửi cho AS.** RS có thể nhận token hợp lệ dù AS không trả `username`.

### 2.1. Request introspection

Theo RFC 7662, RS gửi token đến introspection endpoint đã cấu hình qua TLS, thường dùng `POST` với `application/x-www-form-urlencoded`:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <credential-rieng-cua-resource-server>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opaque-example-token&token_type_hint=access_token
```

- Tham số `token` chứa access token mà client đã đưa cho RS.
- `token_type_hint=access_token` là gợi ý **tùy chọn**, không phải cách chứng minh token hợp lệ.
- Header `Authorization` trong request **này** chứa thông tin xác thực của RS với AS, khác với bearer token client gửi cho Orders API.
- AS chỉ nên trả metadata mà caller được phép nhận. Không để request từ client chọn một URL introspection tùy ý, vì điều đó có thể làm lộ bearer token.

### 2.2. Phản hồi có `username`

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": true,
  "username": "linh.nguyen",
  "sub": "user-8742",
  "client_id": "orders-web",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1893456900
}
```

Đây là **phản hồi minh họa**, không phải mẫu cố định mọi AS phải trả. Trong RFC 7662, **`active` là trường bắt buộc**; `username`, `sub`, `client_id`, `scope`, `aud`, `exp` và các metadata khác có điều kiện xuất hiện theo hồ sơ token và chính sách AS.

### 2.3. Phản hồi không có `username`

```json
{
  "active": true,
  "sub": "user-8742",
  "client_id": "orders-web",
  "scope": "orders:read",
  "aud": ["orders-api"]
}
```

Phản hồi trên **vẫn có thể hoàn toàn hợp lệ**. Không có `username` **không đồng nghĩa** token không hoạt động, người dùng chưa đăng nhập hoặc AS không xác minh được chủ thể. Nếu API không cần hiển thị tên, RS có thể tiếp tục xử lý sau khi các điều kiện xác minh và phân quyền khác đã đạt.

## 3. So sánh `username`, `sub` và `client_id`

Ba trường có ý nghĩa khác nhau; nhầm chúng có thể dẫn tới lỗi nhận diện hoặc cấp quyền nhầm người.

| Trường | Ý nghĩa theo introspection | Thường dùng cho | Không nên mặc định |
| --- | --- | --- | --- |
| `username` | Định danh dễ đọc cho Resource Owner đã ủy quyền token | Hiển thị, thông tin giao diện hoặc audit có kiểm soát | Bất biến, duy nhất toàn hệ thống, là email đã xác thực |
| `sub` | Chủ thể của token; thường là định danh máy xử lý của Resource Owner | Ánh xạ principal/subject theo hợp đồng AS | Có mặt trong mọi token, là username, duy nhất giữa mọi issuer |
| `client_id` | Định danh OAuth client xin/nhận token | Xác định ứng dụng, kiểm tra chính sách client | Đại diện một người dùng cuối |
| `iss` nếu có | Định danh issuer của token | Giới hạn không gian tên danh tính khi hợp đồng cung cấp | Tự có trong mọi response RFC 7662 |
| `scope` | Phạm vi quyền của token | Đối chiếu thao tác endpoint | Quyền trên mọi bản ghi dữ liệu |
| `aud` | Tài nguyên/API đích của token | Ngăn dùng token ở API khác | Có thể bỏ qua chỉ vì `active=true` |

### 3.1. Vì sao `username` thường không phải khóa định danh ổn định?

Giả sử hai tài khoản thuộc hai tenant đều có username `admin`. Nếu ứng dụng sử dụng mỗi chuỗi `admin` làm khóa quyền, hai người khác nhau có thể bị gộp thành một danh tính.

Tương tự, người dùng `linh.nguyen` có thể đổi tên đăng nhập thành `linh.tran` mà vẫn là **cùng một chủ thể**. Username cũng có thể bị tái sử dụng sau khi tài khoản cũ bị xóa, nếu hệ thống quản lý danh tính cho phép.

Vì vậy, khi xác định quyền sở hữu đơn hàng, nên dùng một định danh chủ thể được AS và RS thỏa thuận là phù hợp, thường gắn với **issuer + `sub`** hoặc định danh nội bộ bất biến được ánh xạ an toàn. Việc `sub` có tính ổn định hoặc duy nhất trong phạm vi nào phải căn cứ vào hợp đồng định danh; OAuth introspection **không biến mọi `sub` thành ID toàn cục tuyệt đối**.

Ví dụ:

```text
issuer = https://auth.example.test
sub    = user-8742
username ban đầu = linh.nguyen
username sau đổi = linh.tran

principal tin cậy: (issuer, sub)
hiển thị:          username hiện tại nếu được phép
```

**Không lấy `username` làm khóa liên kết dữ liệu nhạy cảm khi nó có thể thay đổi, trùng nhau hoặc tái sử dụng.**

### 3.2. `sub` không phải lúc nào cũng có

RFC 7662 cũng định nghĩa `sub` là trường **tùy chọn**. Nếu endpoint bắt buộc phải biết danh tính người dùng, RS phải định nghĩa một hợp đồng trả principal đáng tin cậy với AS. Khi không nhận đủ dữ liệu để xác minh quyền trên tài nguyên, RS **phải từ chối thao tác cần danh tính đó**; không tự điền `sub` bằng `username` rồi coi là đã giải quyết.

### 3.3. `client_id` là ứng dụng, không phải người dùng

`client_id: "orders-web"` chỉ xác định OAuth client. Nhiều người dùng có thể sử dụng cùng một client. Do đó, việc nhóm dữ liệu theo mỗi `client_id` không giúp phân biệt ai sở hữu đơn hàng.

Với Client Credentials Grant, token thường đại diện **quyền của workload** thay vì một người dùng đăng nhập. RS phải dùng chính sách service principal/client phù hợp, không lấy `client_id` hoặc `username` để giả mạo danh tính user.

## 4. `username` có bắt buộc khi token active không?

**Không.** Trường `username` là **OPTIONAL** theo RFC 7662, kể cả khi `active=true`.

AS có thể không trả `username` vì:

1. Token không gắn với một Resource Owner là người dùng tương tác.
2. AS chỉ cung cấp `sub` hoặc một định danh máy xử lý theo profile.
3. Resource Server không được phép thấy một định danh dễ đọc do chính sách quyền riêng tư.
4. AS được thiết kế không lưu username trong metadata token.
5. Hợp đồng tích hợp không có nhu cầu dùng username và muốn giảm dữ liệu trả về.

RS **không nên coi thiếu `username` là lỗi giao thức mặc định**. Nếu một endpoint cần hiển thị tên, giao diện có thể sử dụng nhãn dự phòng hoặc tra cứu hồ sơ người dùng qua dịch vụ được cấp quyền, theo đúng yêu cầu quyền riêng tư. Nếu chính sách nghiệp vụ thật sự yêu cầu một thuộc tính riêng, cần thỏa thuận với AS về metadata cần thiết và cách xử lý khi thiếu, thay vì giả định RFC bắt buộc phải có.

### Bảng trường hợp

| Kết quả introspection | `username` | Cách RS xử lý |
| --- | --- | --- |
| `active: true`, đủ `aud` và `scope`, có principal tin cậy | Có | Có thể dùng làm nhãn hiển thị sau khi kiểm tra quyền |
| `active: true`, đủ thông tin xác minh khác | Không có | Tiếp tục kiểm tra quyền; không mặc định token sai |
| `active: true`, không có danh tính mà endpoint cần để kiểm tra owner | Có hoặc không | Không cho qua kiểm tra quyền tài nguyên |
| `active: false` | Thường không kèm metadata | Từ chối token, không dùng username cũ |
| Introspection timeout hoặc HTTP `5xx` | Không có kết quả xác minh mới | Dùng cache còn hiệu lực theo policy hoặc từ chối tạm thời |
| `username` có kiểu không phù hợp, ví dụ object | Không hợp lệ với hợp đồng đã định | Không tin giá trị đó; xử lý lỗi metadata, tránh cấp quyền dựa vào nó |

## 5. Response `active: false` không dùng để tìm kiếm username

Theo RFC 7662, với token không hoạt động hoặc không được phép xác minh trong ngữ cảnh caller, AS trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": false
}
```

**HTTP 200 ở đây nghĩa là endpoint introspection xử lý yêu cầu thành công, không phải token hợp lệ.** AS không nên tiết lộ thêm metadata về token inactive để hạn chế việc dùng introspection như công cụ dò xem token hoặc tài khoản nào có tồn tại.

Vì thế RS **không được**:

- Tiếp tục dùng `username` từ một cache cũ khi AS đã xác nhận `active: false`.
- Gửi token ngẫu nhiên hàng loạt đến introspection để tìm username hay kiểm tra tài khoản.
- Tự tạo `username` khi token không tồn tại và coi đó là danh tính đã xác minh.
- Trả cho client thông tin chi tiết về một tài khoản chỉ vì bearer token không hợp lệ.

RS nên trả `401 Unauthorized` hoặc kết quả từ chối tương ứng cho API request cần token. Chi tiết về lý do token inactive không nên bị tiết lộ quá mức cho caller.

## 6. Trường `username` và Client Credentials Grant

Một ví dụ machine-to-machine:

- **Metrics Worker** dùng `client_credentials` để xin opaque access token.
- AS cấp token cho client `metrics-worker-prod`, scope `metrics:write`, audience `metrics-api`.
- Token không liên quan đến một người dùng vừa tương tác với authorization endpoint.

Phản hồi introspection có thể là:

```json
{
  "active": true,
  "client_id": "metrics-worker-prod",
  "scope": "metrics:write",
  "aud": ["metrics-api"],
  "exp": 1893456900
}
```

Việc không có `username` là bình thường. Một số AS có thể mô hình hóa service principal và trả thêm `sub` theo profile riêng. RS phải xử lý principal dựa trên **loại ủy quyền và hợp đồng danh tính**, không suy ra rằng thiếu username là request vô danh cần được tự động cho phép.

| Ngữ cảnh | Nhận diện phù hợp | Sai lầm cần tránh |
| --- | --- | --- |
| Authorization Code Grant nhân danh người dùng | Chủ thể từ AS (thường `sub`) và issuer/tenant tin cậy | Lấy mỗi username làm định danh duy nhất |
| Client Credentials Grant | Danh tính client/service principal theo hợp đồng | Tạo user giả từ `client_id` |
| Token không có đủ metadata để quyết định quyền | Không cho phép hành động cần quyền đó | Coi mọi `active:true` đều có quyền |
| Không cần tên hiển thị | Không cần đọc `username` | Yêu cầu AS tiết lộ dữ liệu không cần thiết |

**Grant type và token format là hai trục khác nhau.** Token từ Authorization Code hoặc Client Credentials đều có thể là opaque; còn `username` là metadata tùy chọn của introspection, không phải đặc điểm bắt buộc của một grant.

## 7. `username` không thay thế scope, audience hay object-level authorization

Giả sử AS trả:

```json
{
  "active": true,
  "username": "linh.nguyen",
  "sub": "user-8742",
  "client_id": "orders-web",
  "scope": "orders:read",
  "aud": ["orders-api"]
}
```

RS nhận `GET /v1/orders/123` cần kiểm tra:

1. Token được AS tin cậy xác nhận `active=true` hoặc RS có kết quả introspection cache còn hợp lệ.
2. `aud` phù hợp Orders API.
3. `scope` chứa chính xác `orders:read`.
4. Principal tin cậy, ví dụ chủ thể `user-8742` trong namespace của AS, có quyền đọc **đơn hàng 123**.
5. Các điều kiện nghiệp vụ khác như tenant, trạng thái đơn hàng và quyền theo vai trò đều được đáp ứng.

**`username="linh.nguyen"` không chứng minh người này sở hữu đơn hàng 123.** Nó có thể hỗ trợ hiển thị “Đơn hàng của linh.nguyen” sau khi tất cả kiểm tra quyền đã đạt và policy cho phép sử dụng tên.

### BOLA/IDOR vẫn có thể xảy ra khi username đúng

Ví dụ:

```text
Đã xác minh:
  active=true
  sub=user-8742
  username=linh.nguyen
  scope=orders:read
  aud=orders-api

Yêu cầu:
  GET /orders/456

Dữ liệu phía server:
  order 456 thuộc subject=user-9999

Kết quả:
  DENY (403 hoặc 404 theo chính sách)
```

Nếu RS chỉ kiểm tra username đã được AS xác thực rồi cho đọc bản ghi có ID bất kỳ, ứng dụng vẫn có lỗ hổng **Broken Object Level Authorization (BOLA)**.

### Username client gửi không có giá trị xác minh

Một caller có thể gửi:

```http
GET /v1/orders/123 HTTP/1.1
Host: orders.example.test
Authorization: Bearer opaque-token-value
X-Username: admin
```

`X-Username: admin` là dữ liệu do client tự khai. RS **không được** lấy nó làm metadata OAuth đã được AS xác nhận. Header từ gateway cũng cần bảo vệ bằng trust boundary, xác thực nguồn và cơ chế chống giả mạo; không tin mọi header có tên giống dữ liệu định danh.

## 8. Triển khai tại Resource Server: xử lý `username` như trường hiển thị

Một thiết kế tốt tách hai khâu: **xác minh và phân quyền** dùng dữ liệu nhận diện tin cậy; **trình bày** có thể sử dụng `username` khi thực sự cần.

```mermaid
flowchart TD
    A["RS nhận Bearer token"] --> B["Introspect token với AS tin cậy"]
    B --> C{"Introspection hợp lệ?"}
    C -->|Không| X["Không cấp quyền; lỗi tạm thời"]
    C -->|Có| D{"active=true?"}
    D -->|Không| U["401 Unauthorized"]
    D -->|Có| E{"Audience và scope phù hợp?"}
    E -->|Không| V["Từ chối theo hợp đồng API"]
    E -->|Có| F{"Có principal và quyền trên tài nguyên?"}
    F -->|Không| V
    F -->|Có| G["Thực thi API/đọc dữ liệu được phép"]
    G --> H["Nếu cần, hiển thị username đã được phép dùng"]
```

### Ví dụ TypeScript với metadata đã xác minh

Đoạn code dưới đây chỉ minh họa **logic đánh giá metadata sau khi introspection đã thành công**. Hàm không tự thực hiện HTTP, không xác thực AS hay lấy dữ liệu đối tượng. Khi triển khai production, chính sách audience/issuer và xử lý kiểu dữ liệu phải được cấu hình cho AS thực tế.

```typescript
type Introspection = {
  active: boolean;
  username?: string;
  sub?: string;
  client_id?: string;
  scope?: string;
  aud?: string | string[];
  iss?: string;
  exp?: number;
};

type Principal = {
  issuer: string;
  subject: string;
};

type Decision =
  | { allowed: true; principal: Principal; displayUsername?: string }
  | { allowed: false; reason: "invalid_token" | "insufficient_scope" };

function authorizeOrdersRead(
  response: Introspection,
  trustedAsIssuer: string,
  nowSeconds: number
): Decision {
  if (response.active !== true) {
    return { allowed: false, reason: "invalid_token" };
  }

  // 'iss' có thể không được AS trả. Nếu có thì phải phù hợp
  // với AS được cấu hình đã cung cấp introspection response.
  if (response.iss !== undefined && response.iss !== trustedAsIssuer) {
    return { allowed: false, reason: "invalid_token" };
  }

  const audiences =
    typeof response.aud === "string"
      ? [response.aud]
      : Array.isArray(response.aud) ? response.aud : [];

  if (!audiences.includes("orders-api")) {
    return { allowed: false, reason: "invalid_token" };
  }

  if (response.exp !== undefined) {
    if (!Number.isFinite(response.exp) || nowSeconds >= response.exp) {
      return { allowed: false, reason: "invalid_token" };
    }
  }

  const scopes = new Set(
    (response.scope ?? "").trim().split(/\s+/).filter(Boolean)
  );
  if (!scopes.has("orders:read")) {
    return { allowed: false, reason: "insufficient_scope" };
  }

  // Endpoint này cần subject là người dùng đã xác minh.
  // Không dùng username hoặc client_id thay thế khi thiếu sub.
  if (typeof response.sub !== "string" || response.sub.length === 0) {
    return { allowed: false, reason: "invalid_token" };
  }

  const displayUsername =
    typeof response.username === "string"
      ? response.username
      : undefined;

  return {
    allowed: true,
    principal: { issuer: trustedAsIssuer, subject: response.sub },
    displayUsername
  };
}
```

Hàm trên còn cần **bước authorization đối với đơn hàng cụ thể**: chỉ sau khi dùng cặp `issuer + sub` tra quyền sở hữu/tenant trong cơ sở dữ liệu thì handler mới được trả dữ liệu. `displayUsername` chỉ là một giá trị để giao diện sử dụng nếu chính sách cho phép, cần escape khi hiển thị trong HTML hoặc các ngữ cảnh nguy hiểm.

**Giới hạn quan trọng:** TypeScript type không tự validate JSON từ mạng. Lớp introspection client thực phải parse schema và kiểm tra kiểu dữ liệu (`active` boolean, `aud` dạng phù hợp, `exp` hữu hạn khi có, v.v.), áp dụng timeout và xử lý response không hợp lệ. Nếu hợp đồng AS yêu cầu `exp` hoặc issuer cụ thể, phải từ chối khi thiếu; ví dụ này cho phép thiếu các trường tùy chọn để nhấn mạnh ngữ nghĩa của `username`.

### Quy tắc xử lý username cho giao diện

Một hàm hiển thị có thể dùng:

```text
if username là chuỗi hợp lệ và policy cho phép hiển thị:
    label = username
else:
    label = "Tài khoản"
```

Nhưng **không** áp dụng:

```text
if username vắng mặt:
    principal = "anonymous"
    allowAllResources()
```

Tên hiển thị thiếu không làm xuất hiện quyền truy cập mới, và một tên hiển thị có mặt cũng không phải căn cứ để cấp quyền.

## 9. Thay đổi tên đăng nhập trong vòng đời token

Một Resource Owner có thể đổi username trong khi opaque access token đang còn hạn.

Ví dụ:

| Thời điểm | Sự kiện |
| --- | --- |
| 09:00 | AS cấp token cho `sub=user-8742`, username `linh.nguyen` |
| 09:02 | RS introspect, nhận `username=linh.nguyen` và cache metadata 30 giây |
| 09:10 | Người dùng đổi username thành `linh.tran` |
| 09:11 | RS introspect lại sau khi cache hết hạn |

**RS có thấy username mới hay không phụ thuộc cách AS tạo introspection response**, không phải một bảo đảm chung của RFC 7662:

- **Snapshot tại thời điểm cấp token:** AS lưu username vào metadata token và tiếp tục trả giá trị cũ cho đến khi token hết hạn hoặc được thay thế.
- **Tra cứu động từ hệ thống danh tính:** AS trả tên hiện tại khi introspection, có thể phản ánh đổi tên mà không cần cấp token mới.
- **Cache metadata của AS/RS:** Tên có thể cũ trong khoảng TTL hoặc thời gian đồng bộ, dù AS tra cứu động.

Vì vậy, **không nên dùng `username` để thực hiện thao tác yêu cầu liên kết danh tính bất biến**. Thay đổi username thường chỉ là cập nhật thông tin hiển thị và **không mặc nhiên làm token bị thu hồi**; điều kiện thu hồi token do AS và chính sách bảo mật quy định.

### Khi username bị tái sử dụng

Nếu tài khoản cũ `linh.nguyen` bị xóa và tên đó được gán cho người khác, truy vấn tài nguyên theo string username có thể gộp nhầm lịch sử hai tài khoản. Lưu quyền sở hữu tài nguyên bằng **ID chủ thể phù hợp theo namespace và chính sách danh tính** giúp tránh lỗi này.

## 10. Cache introspection và ảnh hưởng tới `username`

Resource Server có thể cache kết quả introspection nhằm giảm số request gửi tới AS. Khi cache chứa `username`, phải quản lý đồng thời **tính cập nhật thông tin hiển thị** và **tính hợp lệ của access token**.

### 10.1. TTL của cache

Với kết quả `active: true` có `exp`:

```text
remaining = exp - trusted_now - safety_margin
ttl = max(0, min(configured_introspection_ttl, remaining))
```

Ví dụ token còn hạn 12 giây, nhưng TTL cấu hình 30 giây: RS chỉ được dùng metadata cache **trong khoảng hiệu lực còn lại theo chính sách**, không giữ active token quá hạn.

Khi introspection response không có `exp`, RS phải có TTL chặt theo hợp đồng AS; không suy ra token sống vô hạn. Cache phải ràng buộc token với AS/issuer và Resource Server hoặc ngữ cảnh introspection phù hợp, đặc biệt nếu AS chỉ trả metadata cho caller được phép.

### 10.2. Cửa sổ username cũ khác cửa sổ revocation

Giả sử RS cache `active:true`, `username=linh.nguyen` trong 20 giây. Trong thời gian đó:

- Nếu người dùng **đổi username**, nhãn hiển thị có thể cũ cho đến khi cache hết hạn; đây là vấn đề độ cập nhật UI và dữ liệu cá nhân.
- Nếu AS **thu hồi access token**, RS vẫn có thể chấp nhận token trong phần TTL cache còn lại nếu không có cơ chế invalidation; đây là vấn đề **bảo mật**.
- Nếu quyền sở hữu bản ghi thay đổi, RS vẫn cần kiểm tra chính sách dữ liệu hiện hành; không dùng username trong cache làm lý do bỏ qua kiểm tra quyền.

Các tác động này cần được đánh giá riêng. Không tăng TTL introspection chỉ để giảm số lần hỏi username nếu điều đó làm kéo dài thời gian chấp nhận token bị thu hồi.

### 10.3. Khóa cache không chứa raw token hoặc username nhạy cảm

Một cách dẫn xuất khóa cache minh họa:

```text
key = issuer_id
    + ":" + resource_server_id
    + ":" + policy_version
    + ":" + hex(HMAC_SHA256(cache_secret, raw_access_token))
```

Không dùng raw bearer token làm cache key dễ lộ qua Redis inspection hoặc log. Cũng không dùng riêng `username` làm khóa xác minh token; nhiều token có thể cùng một username, và username có thể trùng, đổi hoặc bị tái sử dụng.

Cache nên giới hạn trường dữ liệu cần thiết. Nếu RS không cần username, tốt hơn là không lưu lại nó.

## 11. Quyền riêng tư: `username` có thể là dữ liệu cá nhân

Một username có thể liên quan tới danh tính thật, địa chỉ email hoặc tài khoản nội bộ. RFC 7662 cho phép AS trả các metadata tùy chọn, nhưng **không yêu cầu tiết lộ mọi thông tin cho mọi Resource Server**.

### AS nên kiểm soát việc cung cấp username

AS cần quyết định dựa trên:

1. **Danh tính của RS/caller introspection:** endpoint được bảo vệ bằng TLS và RS phải được xác thực, phân quyền.
2. **Tài nguyên và audience:** token dành cho Orders API không nên tự động tiết lộ metadata cho một API khác.
3. **Nhu cầu dữ liệu tối thiểu:** RS có thực sự cần tên dễ đọc hay chỉ cần `sub` để kiểm tra quyền?
4. **Mục đích xử lý dữ liệu:** tên có được sử dụng đúng cho mục đích đã xác định và được phép không?
5. **Giới hạn lưu trữ/audit:** thời gian lưu, quyền xem logs, trace và cache.

AS có thể chỉ trả:

```json
{
  "active": true,
  "sub": "user-8742",
  "scope": "orders:read",
  "aud": ["orders-api"]
}
```

và bỏ `username` nếu không cần thiết. Việc lược bỏ có thể giúp giảm bề mặt lộ dữ liệu cá nhân.

### RS không nên sử dụng username như dữ liệu log mặc định

Ví dụ audit **nên ưu tiên** các trường đã được phê duyệt:

```json
{
  "event": "orders.read.denied",
  "request_id": "req-271",
  "issuer_id": "auth-primary",
  "principal_ref": "user-8742",
  "route": "GET /v1/orders/{id}",
  "reason": "object_policy_denied"
}
```

Các ID được ghi log phải tuân theo chính sách bảo vệ dữ liệu của tổ chức; `principal_ref` trong ví dụ cũng có thể là dữ liệu nhạy cảm trong một số bối cảnh.

**Tránh** ghi `access_token`, client secret của RS, toàn bộ introspection JSON hoặc username/email vào log, metric label và URL nếu không có mục đích và quyền rõ ràng. Khi cần phân tích sự cố, sử dụng request ID và định danh audit có kiểm soát.

### Hiển thị username phải an toàn

Ngay cả khi `username` đến từ AS tin cậy, đây vẫn là dữ liệu **không nên coi là HTML hay mã thực thi**. Nếu username có ký tự đặc biệt, giao diện phải encode/escape theo ngữ cảnh hiển thị. Không chèn thẳng username vào HTML, SQL, shell command hoặc đường dẫn file.

Việc RS tin AS **về danh tính đã xác minh** không đồng nghĩa tin mọi chuỗi trả về sẽ an toàn khi ghép trực tiếp vào một ngôn ngữ có cú pháp riêng.

## 12. Username và OpenID Connect: tránh nhầm các claim

Trong hệ thống có OpenID Connect (OIDC), ứng dụng có thể gặp các claim như:

- `preferred_username`: tên mà người dùng muốn dùng để được gọi, không bắt buộc duy nhất.
- `name`: tên đầy đủ hiển thị.
- `email`: địa chỉ email.
- `sub`: subject identifier theo hợp đồng OIDC.

Những claim đó thuộc các profile/endpoint OIDC liên quan. **`username` của RFC 7662 không tự động đồng nghĩa với `preferred_username`, `name` hoặc `email`.** Một AS có thể ánh xạ chúng, nhưng ứng dụng không được mặc định cách ánh xạ tồn tại.

| Trường | Xuất hiện ở đâu | Rủi ro nếu dùng sai |
| --- | --- | --- |
| `username` | Introspection response theo RFC 7662, tùy chọn | Dùng làm ID ổn định hoặc bí mật xác thực |
| `preferred_username` | OIDC claims khi AS hỗ trợ và cấp | Giả định luôn duy nhất/bất biến |
| `email` | OIDC/user profile khi được phép | Giả định email đã xác minh hoặc không thay đổi |
| `sub` | Các hợp đồng định danh/token khác nhau | Bỏ qua namespace/issuer và quy tắc định danh |

Nếu ứng dụng cần hiển thị hồ sơ phong phú, có thể cân nhắc dùng **UserInfo endpoint** hoặc profile service được bảo vệ theo đúng OIDC/ủy quyền hiện hành, thay vì mở rộng introspection thành dịch vụ tra cứu người dùng đại trà.

## 13. HTTP errors: thiếu username khác token inactive và lỗi mạng

RS phải phân biệt các trường hợp:

| Tình huống | Ý nghĩa | Hành vi an toàn |
| --- | --- | --- |
| Introspection `200`, `active=true`, có username | Token được AS xác nhận active; có nhãn tùy chọn | Kiểm tra audience, scope, principal và quyền dữ liệu |
| Introspection `200`, `active=true`, không có username | Token có thể vẫn hợp lệ | Không tự trả `401` chỉ vì thiếu tên |
| Introspection `200`, `active=false` | AS xác nhận token không hoạt động | Từ chối, thường `401` tại RS |
| Introspection HTTP `401` do credential RS không hợp lệ | RS không được xác thực để introspect | Lỗi vận hành/cấu hình, không tự cho phép API |
| Introspection `5xx` hoặc timeout | Không có kết quả xác minh mới | Dùng cache còn hạn theo policy, nếu không thì lỗi tạm thời |
| `active` vắng mặt hoặc sai kiểu | Phản hồi không hợp lệ | Không cấp quyền dựa trên response đó |
| Username là object hoặc array thay vì string | Sai hợp đồng metadata | Không dùng username; nếu thuộc tính bắt buộc theo policy thì từ chối xử lý có phụ thuộc thuộc tính ấy |
| Có username nhưng không có `sub` cho endpoint chỉ dành người dùng | Không đủ định danh máy xử lý theo contract | Từ chối thao tác cần principal |

**RFC 7662 yêu cầu `active` trong phản hồi introspection.** Không được xem “AS trả HTTP 200” hoặc “username tồn tại” là đủ bằng chứng token active.

Ví dụ lỗi API khi token inactive:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
```

Với thiếu scope sau khi token đã xác minh, RS thường trả `403 Forbidden`; với AS timeout và không có cache hợp lệ, có thể trả `503 Service Unavailable`. Quy tắc cụ thể phải nhất quán với API contract và RFC 6750.

## 14. Một tình huống xuyên suốt: đổi username sau khi đã cấp token

**Bối cảnh:** User `user-8742` dùng ứng dụng `orders-web` để đọc đơn hàng. AS cấp opaque access token với scope `orders:read`, audience `orders-api`, TTL 15 phút.

### Diễn biến

1. AS cấp token; tại thời điểm đó username là `linh.nguyen`.
2. Client gọi `GET /v1/orders/123` với bearer token.
3. RS introspect token và nhận `active:true`, `sub=user-8742`, `username=linh.nguyen`, scope/audience phù hợp.
4. RS dùng principal `(issuer, user-8742)` để kiểm tra quyền trên đơn hàng 123. Nếu được phép, API trả dữ liệu; phần giao diện có thể hiển thị `linh.nguyen`.
5. Người dùng đổi username thành `linh.tran`. Nếu AS trả username động, RS có thể nhận tên mới ở lần introspection sau khi cache hết TTL; nếu AS lưu snapshot, token cũ có thể tiếp tục phản ánh tên cũ.
6. Người dùng thử đọc đơn hàng 456 thuộc chủ thể khác. RS **từ chối**, dù token vẫn active và username hiển thị đúng.
7. Quản trị viên thu hồi token. Sau khi cache active hết hạn hoặc được invalidate, introspection trả `active:false` và RS từ chối.
8. Nếu introspection bị timeout trong khi cache đã hết hạn, RS không dùng username trước đó để suy ra token còn hợp lệ; xử lý lỗi tạm thời theo chính sách.

### Phân tích hai cách dùng username

| Cách dùng | Đánh giá |
| --- | --- |
| Hiển thị “Xin chào, linh.nguyen” sau khi đã xác minh và được phép | Phù hợp khi chính sách dữ liệu cho phép và đầu ra được escape |
| Dùng `username` làm khóa chính của bảng đơn hàng | Rủi ro trùng tên, đổi tên, tái sử dụng |
| Lấy `username` từ request và gán làm subject | Không đáng tin; client có thể tự sửa |
| Coi `active:true` cộng username có mặt là đủ để đọc mọi đơn | Sai: thiếu audience/scope/object-level authorization |
| Không lưu username khi API không cần hiển thị | Hợp lý theo nguyên tắc tối thiểu dữ liệu |

## 15. Checklist thiết kế và kiểm thử

Khi tích hợp với một AS mới, RS nên kiểm tra các tình huống sau:

| Trường hợp thử nghiệm | Kỳ vọng |
| --- | --- |
| `active=true`, có username là string | Nhận metadata; kiểm tra tiếp quyền |
| `active=true`, thiếu username | Không tự coi token sai |
| `active=true`, username rỗng | Không dùng làm ID hoặc coi mặc định có quyền |
| `active=true`, username chứa Unicode và ký tự HTML | Hiển thị an toàn, escape theo ngữ cảnh |
| `active=true`, username là object/list | Không tin dữ liệu sai kiểu |
| `active=false` và không có username | Token bị từ chối |
| `active=false` nhưng response lại kèm username | Không dùng username để cấp quyền hoặc tiết lộ danh tính |
| Username trùng nhau giữa hai tenant | Không gộp hai principal |
| Username đổi trong lúc token còn hạn | Quyền trên tài nguyên vẫn ánh xạ theo principal ổn định |
| Username được tái sử dụng bởi tài khoản mới | Lịch sử tài nguyên vẫn thuộc đúng chủ thể cũ |
| Client Credentials Grant, không có username | Áp dụng chính sách service principal/client phù hợp |
| Scope đúng nhưng audience sai API | Từ chối |
| Audience/scope đúng nhưng sai owner/tenant | Từ chối |
| `sub` thiếu ở endpoint bắt buộc user principal | Không tự thay bằng username |
| AS không trả `exp` | Áp dụng TTL/caching theo hợp đồng; không suy token sống vô hạn |
| AS timeout, không có cache còn hiệu lực | Không cấp quyền; lỗi tạm thời |
| Token thu hồi khi RS đang cache active | Hành vi trong cửa sổ TTL/invalidation đã xác định |
| Cố ghi toàn bộ introspection response vào log | Phải được ngăn/redact theo chính sách |
| Caller introspection không được phép xem username | AS không nên tiết lộ metadata không cần thiết |

### Câu hỏi tự kiểm tra

1. Theo RFC 7662, `username` có bắt buộc trong phản hồi có `active: true` không?
2. `username`, `sub` và `client_id` khác nhau ở điểm nào?
3. Vì sao không nên dùng username làm khóa quyền sở hữu đơn hàng?
4. Nếu không có username trong token Client Credentials Grant, RS nên làm gì?
5. AS có thể trả username cũ sau khi người dùng đổi tên không? Vì sao?
6. Trong response `active: false`, RS có nên sử dụng username đã lưu trước đó để hiển thị tài khoản không?
7. Khi RS đã nhận username tin cậy, nó còn phải kiểm tra những điều kiện gì trước khi trả tài nguyên?
8. Vì sao AS có thể cố ý bỏ username khỏi response dành cho một RS?
9. Việc dùng cache introspection ảnh hưởng khác nhau thế nào tới tên hiển thị và hiệu lực thu hồi?
10. Tại sao `preferred_username` của OIDC không nên được tự động coi là `username` của RFC 7662?

## 16. Ghi nhớ

**`username` trong OAuth 2.0 introspection response là trường tùy chọn mô tả một định danh dễ đọc của Resource Owner đã ủy quyền token.** Trường này có thể thuận tiện cho giao diện, nhưng thường không phù hợp làm định danh bất biến hay căn cứ độc lập để phân quyền. Đặc biệt, **thiếu username không có nghĩa token inactive** và **có username không có nghĩa token được dùng cho mọi endpoint**.

Với opaque access token, Resource Server phải lấy trạng thái từ **introspection của AS đáng tin cậy**, kiểm tra `active`, audience, scope, thời hạn và quyền trên tài nguyên theo principal tin cậy. Cần giới hạn việc tiết lộ username, không ghi token hay dữ liệu cá nhân dư thừa, quản lý cache đúng TTL và **không mở quyền khi AS không thể xác minh token**.

### Tài liệu chuẩn tham khảo

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): mục 2.2 về `active`, `username`, `sub`, `client_id` và các metadata.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): OAuth roles, grants và access token.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): truyền bearer token và phản hồi lỗi của Resource Server.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): thu hồi token.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): audience/resource khi cấp token.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): khuyến nghị bảo mật OAuth.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): ý nghĩa các claim `sub`, `preferred_username`, `name` và `email` trong OIDC.
