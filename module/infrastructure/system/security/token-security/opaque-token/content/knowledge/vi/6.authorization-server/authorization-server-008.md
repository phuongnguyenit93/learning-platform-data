# Quản lý audience tại Authorization Server

Khi một client nhận **access token** từ Authorization Server (AS), câu hỏi không chỉ là “token này có quyền làm gì?” mà còn là **“token này được phép sử dụng tại API nào?”**. Khái niệm **audience** giải quyết câu hỏi thứ hai. Nó giới hạn tập Resource Server (RS) mà access token hướng tới, qua đó giảm nguy cơ một token hợp lệ cho dịch vụ A bị dùng lại ở dịch vụ B.

Trong hệ thống dùng **opaque access token**, client và Resource Server không thể tự đọc thông tin audience từ chuỗi token. Authorization Server có trách nhiệm xác định và lưu ràng buộc đó khi cấp token; Resource Server nhận thông tin đáng tin qua **introspection** hoặc cơ chế tra cứu trạng thái có thẩm quyền. Với **JWT access token**, audience thường là claim `aud` đã được bảo vệ bởi chữ ký, nhưng việc xác minh chữ ký chỉ là một phần của kiểm tra: Resource Server vẫn phải đối chiếu audience chính xác.

Bài này tập trung vào **cách Authorization Server quản lý audience**: định nghĩa tài nguyên đích, tiếp nhận yêu cầu, kiểm tra chính sách cấp quyền, phát hành token, phản ánh audience trong introspection, xử lý nhiều API và duy trì ranh giới truy cập khi token được làm mới hoặc thu hồi.

## 1. Audience là gì và vì sao phải quản lý?

Audience là **định danh của một hoặc nhiều bên nhận mà token được dự định sử dụng**. Trong ngữ cảnh OAuth 2.0, audience của access token thường biểu diễn Resource Server hoặc API mà client sẽ gọi.

Ví dụ có hai dịch vụ:

- **Orders API:** `https://api.orders.example`
- **Billing API:** `https://api.billing.example`

Token được cấp cho Orders API phải bị Billing API từ chối, **ngay cả khi token chưa hết hạn và chứa scope có tên giống một quyền của Billing API**.

### 1.1. Phân biệt audience, scope, subject và client

| Khái niệm | Câu hỏi chính | Ví dụ |
| --- | --- | --- |
| **Audience (`aud`)** | Token được dùng tại API nào? | `https://api.orders.example` |
| **Scope (`scope`)** | Client được cấp loại thao tác nào? | `orders.read` |
| **Subject (`sub`)** | Token đại diện cho chủ thể nào theo ngữ nghĩa AS? | `user-42` |
| **Client (`client_id`)** | Ứng dụng nào đã được cấp token? | `sales-dashboard` |
| **Issuer (`iss`)** | Hệ thống nào chịu trách nhiệm phát hành? | `https://auth.example` |
| **Thời hạn (`exp`)** | Token còn hiệu lực đến thời điểm nào? | Unix timestamp tính bằng giây |

Các khái niệm này **không thể thay thế nhau**. Một token có scope `orders.read` chưa chắc dành cho Orders API; tên scope chỉ là một chuỗi theo hợp đồng với AS. Ngược lại, audience đúng Orders API chưa đủ để thực hiện thao tác `DELETE /orders` nếu token chỉ có `orders.read`.

Một quy tắc ở Resource Server có thể diễn đạt như sau:

```text
allow(request, token) =
    token_is_valid
    AND token_audience_matches_this_resource_server
    AND token_has_required_scope
    AND subject_or_client_can_access_requested_object
    AND current_business_policy_allows_action
```

**Authorization Server kiểm soát audience lúc cấp token; Resource Server thực thi kiểm tra audience lúc nhận request.** Nếu bỏ một trong hai đầu, kiến trúc có thể cho phép token dùng sai nơi dự kiến.

### 1.2. Audience không nhất thiết là URL gọi API bên ngoài

Định danh audience thường là URI ổn định, ví dụ `https://api.orders.example`, nhưng đó có thể là **định danh logic đã đăng ký** và khác với hostname thực tế của từng instance:

```text
Public gateway: https://api.example/v1/orders
Service nội bộ: https://orders.svc.cluster.local
Audience logic: https://api.orders.example
```

Không được suy diễn audience từ hostname hoặc đường dẫn bằng quy tắc tùy tiện. Gateway, Resource Server và Authorization Server cần **thống nhất giá trị định danh chính xác**. Hệ thống có thể sử dụng URI riêng theo chính sách, song phải duy trì cách so khớp rõ ràng và chống nhầm lẫn giữa các dịch vụ.

## 2. Trách nhiệm của Authorization Server với audience

AS là **nguồn phát hành quyền truy cập**. Trong mô hình opaque access token, một thiết kế đầy đủ thường bao gồm các trách nhiệm sau:

1. **Định danh các Resource Server** mà hệ thống hỗ trợ, gồm URI audience, trạng thái đăng ký và chủ thể quản lý.
2. **Cho phép hoặc từ chối client yêu cầu audience** dựa trên đăng ký client, luồng OAuth, tenant và các chính sách.
3. **Ràng buộc scope với tài nguyên đích**, tránh cấp scope không có ý nghĩa hoặc vượt quyền tại Resource Server được yêu cầu.
4. **Áp dụng quyền của Resource Owner**, người quản trị hoặc chính sách tổ chức khi cấp quyền; consent của người dùng không vượt qua ràng buộc quản trị.
5. **Phát hành access token cho audience được chấp thuận**, cùng thời hạn, scope, client, subject và định danh grant tương ứng.
6. **Trả trạng thái và metadata phù hợp qua introspection**, để Resource Server kiểm tra token có được dành cho mình không.
7. **Duy trì audience qua refresh, token exchange và thu hồi**, không để bước làm mới hoặc chuyển token tự mở rộng đối tượng nhận quyền.

### 2.1. Sổ đăng ký Resource Server

Một AS có thể duy trì registry chính sách như sau (dữ liệu minh họa, **không phải định dạng chuẩn OAuth bắt buộc**):

| Resource Server | Audience ID | Scope được hỗ trợ | Client được phép (ví dụ) |
| --- | --- | --- | --- |
| Orders API | `https://api.orders.example` | `orders.read`, `orders.write` | `sales-dashboard`, `order-web` |
| Billing API | `https://api.billing.example` | `billing.read` | `finance-portal` |
| Profile API | `https://api.profile.example` | `profile.read` | `account-web` |

Tùy hệ thống, registry có thể bổ sung chủ sở hữu dịch vụ, môi trường, tenant, cấp độ dữ liệu, chính sách TTL, yêu cầu client authentication và loại token được phép.

**Không nên cấp token theo bất kỳ chuỗi audience nào do client tự gửi**. AS phải đối chiếu audience với danh mục đáng tin và các điều kiện truy cập. Mã định danh resource từ request là **dữ liệu đầu vào cần được xác minh**, không phải một quyết định cấp quyền.

### 2.2. Các chính sách cần tách biệt

- **Resource policy:** API đích có được AS phát hành token cho không? Nó hỗ trợ scopes và loại token nào?
- **Client policy:** client này có quyền xin token cho API đó không? Loại grant và phương thức xác thực có phù hợp?
- **Subject/grant policy:** resource owner, tổ chức hoặc phiên cấp quyền có cho phép client làm thao tác tương ứng không?
- **Token policy:** cấp token với audience nào, tuổi thọ bao lâu, có ràng buộc người trình token (*sender constraint*) hay không?

Một yêu cầu token chỉ được chấp thuận khi các nhóm chính sách áp dụng đều hợp lệ.

## 3. Client chỉ định Resource Server bằng cách nào?

OAuth 2.0 cơ bản không buộc mọi token phải có một phương thức biểu diễn audience giống nhau. **RFC 8707 — Resource Indicators for OAuth 2.0** bổ sung tham số `resource` để client có thể chỉ rõ Resource Server dự kiến sử dụng access token.

Giả sử ứng dụng `sales-dashboard` cần đọc Orders API:

```http
GET /authorize?response_type=code&client_id=sales-dashboard&redirect_uri=https%3A%2F%2Fdashboard.example%2Fcallback&scope=orders.read&resource=https%3A%2F%2Fapi.orders.example&state=RANDOM_STATE&code_challenge=PKCE_CHALLENGE&code_challenge_method=S256 HTTP/1.1
Host: auth.example
```

Trong đó:

- `resource=https://api.orders.example` chỉ **tài nguyên đích được yêu cầu** theo RFC 8707.
- `scope=orders.read` chỉ **loại thao tác** xin ủy quyền.
- `client_id` xác định client; `redirect_uri` phải phù hợp đăng ký client.
- `state` giúp client gắn phản hồi với giao dịch ban đầu; `code_challenge` và `code_challenge_method=S256` thuộc PKCE để bảo vệ authorization code.
- Các giá trị mẫu như `RANDOM_STATE`, `PKCE_CHALLENGE` chỉ để minh họa; thực tế phải được tạo, lưu và kiểm tra đúng chuẩn.

AS xác thực người dùng khi cần, kiểm tra quyền/consent và chính sách, sau đó cấp **authorization code** nếu hợp lệ.

### 3.1. Đổi authorization code lấy token

Với public client dùng Authorization Code + PKCE, request token endpoint minh họa:

```http
POST /token HTTP/1.1
Host: auth.example
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&code=AUTHORIZATION_CODE&redirect_uri=https%3A%2F%2Fdashboard.example%2Fcallback&client_id=sales-dashboard&code_verifier=ORIGINAL_VERIFIER&resource=https%3A%2F%2Fapi.orders.example
```

Tham số `resource` có thể xuất hiện tại authorization endpoint và token endpoint tùy luồng và cách AS triển khai RFC 8707. **AS phải liên kết yêu cầu token với quyền đã được cấp**: client không được đổi code dành cho Orders API thành token cấp cho Billing API bằng cách tự thay tham số `resource` ở bước token exchange theo nghĩa thông thường của authorization code grant.

Phản hồi giả định:

```json
{
  "access_token": "opq_X7Kw2q9aN...random...",
  "token_type": "Bearer",
  "expires_in": 300,
  "scope": "orders.read",
  "refresh_token": "rt_Y8b1...secret..."
}
```

Trong ví dụ, response dùng **opaque access token**. Client nhận chuỗi token và thời gian sống, nhưng **không tự biết audience từ hình dạng chuỗi**. AS lưu audience vào trạng thái token hoặc cấu trúc quản lý nội bộ để RS kiểm chứng sau này.

### 3.2. Ý nghĩa của tham số `resource`

Trong RFC 8707, resource indicator là **định danh tuyệt đối của tài nguyên dự kiến**; thường dùng URI HTTPS. Nó không phải:

- URL tùy ý mà AS phải gọi hoặc tải nội dung từ đó.
- Địa chỉ callback/redirect URI của client.
- Giá trị `iss` của Authorization Server.
- Scope, subject hoặc bằng chứng xác thực client.
- Bảo đảm tự động rằng client được cấp token cho tài nguyên đó.

**AS phải áp dụng chính sách** trước khi chấp thuận resource indicator. Hệ thống nên dùng URI đã đăng ký và quy tắc chuẩn hóa rõ ràng. Đừng khớp bằng tiền tố `https://api.example` rồi vô tình chấp nhận `https://api.example.attacker.test`.

Nếu request không mang `resource`, hành vi chọn audience phụ thuộc chính sách và hợp đồng AS: có thể sử dụng resource mặc định đã đăng ký hoặc yêu cầu client chỉ rõ. **Không mặc định rằng thiếu `resource` đồng nghĩa token dùng được với mọi API**.

## 4. Quy trình AS quyết định audience khi phát hành token

Có thể mô hình hóa thành các bước sau:

```mermaid
flowchart TD
    A[Client yêu cầu authorization / token] --> B[AS xác định client và grant]
    B --> C{Resource indicator hợp lệ?}
    C -->|Không| X[Từ chối yêu cầu]
    C -->|Có| D[Kiểm tra registry Resource Server]
    D --> E{Client được phép xin audience?}
    E -->|Không| X
    E -->|Có| F[Kiểm tra scope, subject, consent, policy]
    F --> G{Đủ quyền cấp cho resource?}
    G -->|Không| X
    G -->|Có| H[AS tạo token với audience giới hạn]
    H --> I[Lưu token state hoặc ký claims]
    I --> J[Trả token cho client]
```

Pseudo-code cho AS (minh họa nghiệp vụ, **không phải mã production**):

```text
function issueAccessToken(client, grant, requestedResource, scopes):
    resource = registry.findExactRegisteredResource(requestedResource)
    if resource is absent:
        reject invalid_target_or_policy_error

    if !policy.clientMayAccessResource(client, resource):
        reject

    if !policy.grantAllowsResource(grant, resource):
        reject

    approvedScopes = policy.intersectAllowedScopes(
        client, grant, resource, scopes
    )
    if approvedScopes do not satisfy the requested operation:
        reject or return reduced scopes per protocol and policy

    token = generateCryptographicallySecureOpaqueValue()

    storeServerSide({
        token_hash: secureTokenLookupDigest(token),
        issuer: configuredIssuer,
        audience: resource.registeredAudienceId,
        client_id: client.id,
        subject: grant.subjectIfApplicable,
        scopes: approvedScopes,
        expires_at: selectedExpiry,
        grant_id: grant.id,
        state: "active"
    })

    return token_and_response_metadata
```

AS có thể lưu hash/định danh dẫn xuất từ token để tránh lưu Bearer secret thô, nhưng phải dùng cơ chế sinh token có **entropy mật mã đủ lớn**, quản lý khóa/digest phù hợp và bảo vệ kho dữ liệu. Các trường phía trên là mô hình tham khảo; **OAuth không bắt buộc schema lưu token như vậy**.

### 4.1. Vì sao nên cấp token với audience hẹp?

Một token chỉ dành cho Orders API giúp giảm phạm vi rủi ro nếu bị lộ hoặc bị sử dụng sai ngữ cảnh. Nếu token đồng thời hợp lệ cho Orders, Billing và Profile, bên nắm được token có thể tiếp cận nhiều Resource Server hơn, tùy scope và chính sách tương ứng.

Có thể cấp nhiều audience cho một token **khi giao thức và chính sách cho phép**. Tuy nhiên, điều đó phải là lựa chọn có chủ đích, được xét cùng scopes, thời hạn và độ nhạy cảm của API. Không cấp token đa audience chỉ để client khỏi phải xin token mới.

### 4.2. Resource và scope phải tương thích

Ví dụ client gửi:

```text
resource = https://api.billing.example
scope = orders.read
```

AS cần đánh giá `orders.read` có hợp lệ và được cho phép với Billing API không. Nếu registry quy định Billing API chỉ hiểu `billing.read`, AS nên từ chối hoặc xử lý theo chính sách giảm scope của giao thức mà hệ thống công bố, **không âm thầm cấp một token gây hiểu sai phạm vi quyền**.

Đặc biệt nguy hiểm khi dùng một scope chung như `read` trên nhiều API rồi mặc định scope giống nhau có nghĩa quyền truy cập tương đương. Audience vẫn phải được kiểm tra **độc lập với scope**.

## 5. Introspection: AS cung cấp audience cho Resource Server

Sau khi client nhận opaque token, nó gọi Orders API:

```http
GET /v1/orders/ord-123 HTTP/1.1
Host: api.orders.example
Authorization: Bearer opq_X7Kw2q9aN...random...
```

Resource Server (hoặc gateway được giao trách nhiệm kiểm tra) gọi Authorization Server qua **OAuth 2.0 Token Introspection (RFC 7662)**:

```http
POST /introspect HTTP/1.1
Host: auth.example
Authorization: Basic <resource-server-credentials>
Content-Type: application/x-www-form-urlencoded

token=opq_X7Kw2q9aN...random...
```

AS xác thực và phân quyền Resource Server gọi introspection, tra cứu token cùng trạng thái. Một phản hồi minh họa:

```json
{
  "active": true,
  "token_type": "Bearer",
  "iss": "https://auth.example",
  "client_id": "sales-dashboard",
  "sub": "user-42",
  "aud": "https://api.orders.example",
  "scope": "orders.read",
  "exp": 1893456000
}
```

**`active` là thuộc tính bắt buộc của phản hồi introspection thành công theo RFC 7662.** `aud`, `scope`, `sub`, `exp` và các metadata khác là tùy chọn theo chuẩn, được cung cấp tùy token và chính sách AS. Bởi vậy hệ thống cần thống nhất **hợp đồng metadata bắt buộc** để RS xác minh audience.

Một token không còn hợp lệ có thể chỉ nhận được:

```json
{"active": false}
```

AS có thể không tiết lộ lý do token không hoạt động. RS phải từ chối khi `active` không đúng bằng `true`, không được tin HTTP 200 là đủ.

### 5.1. AS nên xét ngữ cảnh caller khi introspect

Một Resource Server gửi token để introspect **không mặc nhiên có quyền nhận toàn bộ thông tin về token**. AS cần:

1. **Xác thực RS/gateway** bằng phương thức phù hợp: confidential client authentication, mTLS hoặc cơ chế được AS hỗ trợ.
2. **Giới hạn thông tin trả về** theo quyền của caller, tránh lộ token metadata nhạy cảm sang dịch vụ khác.
3. **Ràng buộc token và caller** nếu chính sách quy định introspection chỉ được dùng tại những Resource Server nhất định.
4. **Xem xét trạng thái thu hồi, thời hạn và chính sách còn hiệu lực** khi xác định `active`.
5. **Tránh làm lộ sự tồn tại của token** qua chi tiết lỗi hoặc phản hồi cho caller không đủ thẩm quyền.

RFC 7662 cho phép AS đưa ra quyết định không tiết lộ token như một token đang hoạt động với một Resource Server không được phép. Một số triển khai có thể trả `active: false` khi token không hợp lệ trong ngữ cảnh caller. Đừng dùng một endpoint introspection mở cho bất kỳ ai sở hữu chuỗi token.

### 5.2. RS phải so khớp audience thế nào?

Ở Orders API, quyết định tối thiểu:

```text
if introspection.active is not exactly true:
    reject 401
if confirmed audience does not include "https://api.orders.example":
    reject 401
if required scope "orders.read" is not present:
    reject 403
if subject/client lacks access to order "ord-123":
    reject 403 or 404 according to resource policy
allow
```

Đây là ví dụ logic; mã thực tế phải phân biệt lỗi token với lỗi hạ tầng introspection. Việc kiểm tra audience có thể chấp nhận **một giá trị** hoặc **danh sách giá trị** theo hợp đồng metadata. Cần so khớp đúng định danh đã đăng ký và được chấp thuận, **không dùng `contains("orders")`, prefix URI hoặc hostname do client cung cấp**.

Nếu response không có `aud` mà RS vẫn cần audience để ra quyết định, phải có **một bảo đảm tương đương đáng tin** theo hợp đồng AS–RS; nếu không, từ chối. Không giả định `active: true` nghĩa token dùng được tại mọi API.

## 6. Khi nhiều API cùng tin một Authorization Server

Tình huống phổ biến: Orders API, Billing API và Profile API đều tin AS `https://auth.example`. Cả ba có thể nhận token do cùng AS phát hành, nhưng **không có nghĩa mỗi token đều dành cho cả ba**.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant AS as Authorization Server
    participant O as Orders API
    participant B as Billing API
    C->>AS: Xin resource=Orders, scope=orders.read
    AS-->>C: Opaque token T-orders
    C->>O: T-orders
    O->>AS: Introspect T-orders
    AS-->>O: active=true, aud=Orders, scope=orders.read
    O-->>C: Cho phép nếu có quyền tài nguyên
    C->>B: T-orders
    B->>AS: Introspect T-orders
    AS-->>B: Metadata tùy quyền caller / trạng thái
    B->>B: Token không có audience Billing
    B-->>C: Từ chối
```

Dù introspection tới Billing API có trả `active: true` hay không, **Billing API chỉ được chấp nhận token nếu có bằng chứng nó là audience hợp lệ**. Một AS có thể thực thi thêm chính sách với introspection caller, nhưng đây **không phải lý do để bỏ bước kiểm tra audience tại RS** khi kiến trúc đã giao trách nhiệm đó cho RS.

### 6.1. API gateway không làm mất yêu cầu audience

Khi các service ở sau gateway:

```text
https://api.example/orders/*  -> Orders Service
https://api.example/billing/* -> Billing Service
```

Cần thống nhất token của từng route phải có audience nào. Có hai lựa chọn kiến trúc điển hình:

- **Audience theo từng backend:** gateway kiểm tra audience Orders/Billing rồi chuyển ngữ cảnh đã xác minh tới backend. Phù hợp khi muốn tách miền quyền rõ ràng.
- **Audience cho một API facade chung:** token dành cho gateway/resource logic chung; gateway thực thi phân tách đường truy cập và backend cần cơ chế tin cậy nội bộ bổ sung. Lựa chọn này phải là thiết kế có chủ đích vì một audience chung không tự phân biệt quyền truy cập vào từng backend.

Ở cả hai cách, gateway cần bảo vệ route, kiểm tra scope, tránh header danh tính giả mạo, còn backend cần kiểm tra quyền trên tài nguyên. **Audience không thay thế authorization ở mức đối tượng.**

### 6.2. Tránh token reuse giữa các service

Giả sử Orders Service cần gọi Billing Service thay mặt người dùng. Nó **không nên tự động chuyển tiếp token chỉ có audience Orders** cho Billing Service.

Nếu hệ thống hỗ trợ, có thể dùng **OAuth 2.0 Token Exchange (RFC 8693)** để đổi thành token mới dành cho Billing, sau khi AS kiểm tra caller, quyền ủy nhiệm và mục đích yêu cầu. Một phương án khác là service-to-service credential với scope/audience được cấp riêng theo hợp đồng. Không tự nâng audience bằng cách sửa metadata client hoặc đổi hostname ở header.

Token exchange có thể tạo **token mới với audience đích**, nhưng đó là **một quyết định cấp quyền mới của AS**, không phải việc mặc định token nguồn có thêm quyền.

## 7. Audience trong refresh token và vòng đời grant

Access token thường có thời hạn ngắn; client có thể có refresh token để xin access token mới. Khi làm mới token, AS cần bảo vệ ranh giới audience:

1. Xác thực hoặc ràng buộc đúng client đang dùng refresh token.
2. Xác minh refresh token còn hợp lệ, gắn với grant và chính sách hiện hành.
3. Kiểm tra resource/scope được yêu cầu có nằm trong quyền được cấp hoặc phạm vi được AS cho phép hay không.
4. Không để client tự mở rộng từ token chỉ dùng cho Orders API sang Billing API chỉ bằng cách sửa tham số trong request refresh.
5. Phát hành access token mới với audience rõ ràng; áp dụng hạn dùng, revocation và chính sách phù hợp.

Ví dụ request làm mới cho Orders API (minh họa; yêu cầu xác thực client tùy loại client và cơ chế):

```http
POST /token HTTP/1.1
Host: auth.example
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=rt_Y8b1...secret...&client_id=sales-dashboard&resource=https%3A%2F%2Fapi.orders.example&scope=orders.read
```

Trên thực tế, việc thay đổi `resource` hoặc scope trong request refresh chỉ hợp lệ **nếu AS hỗ trợ và chính sách/grant cho phép**; RFC 6749 có các ràng buộc với scope khi refresh, còn các quy tắc resource do RFC 8707 và AS quy định. Không suy luận rằng mọi nhà cung cấp token hỗ trợ tham số `resource` ở mọi endpoint.

### 7.1. Khi audience của Resource Server thay đổi

Giả sử Orders API chuyển từ định danh cũ sang định danh mới. Đây là một **thay đổi hợp đồng bảo mật**, không đơn thuần là đổi DNS:

- AS cần cập nhật registry và chính sách phát hành audience.
- RS/gateway cần chấp nhận định danh mới và xử lý định danh cũ theo kế hoạch chuyển đổi có giới hạn.
- Các token cũ chưa hết hạn có thể vẫn hợp lệ cho audience cũ, nên cần chính sách chấp nhận tạm thời hoặc thu hồi/đợi hết hạn rõ ràng.
- Không mở vô hạn cả hai định danh để “tương thích” mà không đánh giá rủi ro.

Nên có phiên bản cấu hình, kiểm thử trước khi chuyển đổi, theo dõi token bị từ chối vì audience và cách khôi phục khi cấu hình AS/RS chưa đồng bộ.

## 8. Opaque so với JWT: audience được biểu diễn ra sao?

Audience là **thuộc tính quyền truy cập**, không phụ thuộc việc access token là opaque hay JWT.

| Khía cạnh | Opaque access token | JWT access token ký số (JWS) |
| --- | --- | --- |
| AS lưu audience | Trong trạng thái/metadata token có thẩm quyền | Trong claim `aud` đã ký, có thể thêm trạng thái nội bộ |
| RS lấy audience | Qua introspection/lookup đáng tin | Từ claims sau khi verify chữ ký |
| RS xác minh tính hợp lệ | `active` từ nguồn tin cậy, TTL và metadata | Chữ ký, `iss`, `aud`, `exp`, `nbf` và profile |
| Thu hồi audience/token trước hạn | AS cập nhật trạng thái; RS thấy qua kiểm tra mới (cache có thể trễ) | Verify chữ ký offline không tự biết thu hồi; cần denylist/introspection/event hoặc TTL ngắn |
| Lỗi phổ biến | Tin `active` nhưng bỏ qua `aud`; cache metadata sai ngữ cảnh | Verify chữ ký đúng nhưng bỏ qua `aud` hoặc tin sai issuer |
| Nhiều audience | Cần hợp đồng cụ thể về metadata và policy | `aud` có thể là một chuỗi hoặc mảng theo JWT |

Trong JWT access token theo **RFC 9068**, RS phải xác minh audience và các yêu cầu profile. **Giải mã Base64URL không phải xác minh chữ ký**. Payload JWT có thể đọc được dù được ký; tránh đưa dữ liệu nhạy cảm vào claims nếu không có lý do và biện pháp bảo vệ.

Dù chọn loại token nào, **Resource Server phải biết chính xác audience nào mà nó đại diện**. Một token được phát hành bởi issuer đáng tin nhưng không dành cho RS vẫn không được phép dùng ở đó.

## 9. Caching introspection và nguy cơ dùng sai audience

Câu trả lời introspection cho opaque token thường được cache ở gateway hoặc RS để giảm chi phí truy vấn AS. Khi cache chứa `active: true`, hệ thống dễ bỏ quên rằng **metadata này có thể phụ thuộc ngữ cảnh của Resource Server đang hỏi**.

### 9.1. Cache key cần phản ánh trust context

Một thiết kế tham khảo:

```text
cache_key = HMAC(server_cache_key, raw_access_token)
            + issuer_namespace
            + introspection_caller_or_audience_context
```

Đây là **ý tưởng thiết kế**, không phải khóa chuẩn bắt buộc. HMAC hoặc hash phù hợp giúp tránh đặt nguyên chuỗi Bearer token trong cache key dễ xuất hiện ở log/metric; cache key vẫn cần được bảo vệ.

Nếu AS chỉ cho Orders API nhìn metadata của token Orders, **không dùng kết quả cache của Orders cho Billing API** khi chưa chứng minh được các điều kiện tin cậy tương đương. Một gateway phục vụ nhiều route nên áp dụng kiểm tra audience/scope **trên từng request**, ngay cả khi dùng lại metadata còn hạn.

### 9.2. Giới hạn TTL theo `exp` và yêu cầu thu hồi

Với phản hồi có `exp`:

```text
remaining = max(0, exp - now - clockSkewMargin)
ttl = min(configuredMaxCacheTtl, remaining)
```

Nếu không có `exp`, AS và RS phải có quy tắc TTL tối đa hữu hạn hoặc không cache kết quả tích cực cho API nhạy cảm. Khi AS thu hồi token hoặc thay đổi trạng thái audience/grant, cache có thể vẫn chứa `active: true` đến khi hết TTL hoặc nhận sự kiện invalidation.

Ví dụ cache 30 giây tạo ra cửa sổ gần 30 giây trong đó token đã thu hồi vẫn có thể được chấp nhận. Nếu yêu cầu bảo mật đòi chặn trong 5 giây, cần TTL thấp hơn, introspection trực tiếp hoặc invalidation đáng tin. **Thu hồi ở AS và hiệu lực thực tế tại RS có thể khác thời điểm.**

### 9.3. Lỗi introspection phải được xử lý fail closed

| Tình huống | Hành vi an toàn |
| --- | --- |
| `active: false` | Từ chối token |
| `active: true`, audience sai | Từ chối token tại RS hiện tại |
| `active: true` nhưng thiếu audience cần kiểm tra | Từ chối, trừ khi có ràng buộc đáng tin tương đương |
| AS timeout, cache còn hạn và đúng ngữ cảnh | Có thể dùng theo chính sách chấp nhận độ trễ thu hồi |
| AS timeout, không có cache hợp lệ | Không cấp quyền; trả lỗi dịch vụ phù hợp |
| Cache bị lỗi hoặc metadata không nhất quán | Không bỏ qua audience/scope; fail closed |

Khi hạ tầng AS lỗi, có thể trả `503 Service Unavailable` thay vì coi token chắc chắn sai và trả 401; nhưng **không cho phép request chỉ vì thiếu dữ liệu xác minh**.

## 10. Các kiểu tấn công và lỗi cấu hình liên quan audience

### 10.1. Cross-resource token replay

Token được cấp cho Orders API bị trình sang Billing API. Nếu Billing chỉ kiểm tra “issuer đáng tin + token còn active”, nó có thể chấp nhận token không dành cho mình.

**Khắc phục:** AS phát hành audience hẹp; RS bắt buộc kiểm tra audience. Scope và quyền tài nguyên vẫn cần kiểm tra riêng.

### 10.2. Kiểm tra audience bằng prefix hoặc substring

```text
aud = "https://api.orders.example.attacker.test"

# Sai:
aud.startsWith("https://api.orders.example") == true

# Đúng về ý nghĩa:
aud == registeredAudienceId
```

Nếu hệ thống chấp nhận nhiều audience, kiểm tra thành viên trong tập định danh tin cậy đã đăng ký, không dùng phép so chuỗi tùy tiện. Cần xử lý URL normalization, trailing slash và chữ hoa/chữ thường bằng hợp đồng cụ thể, không tự biến hai định danh khác nhau thành tương đương.

### 10.3. Scope quá rộng và audience quá rộng

Token có scope `read` và audience chung cho nhiều API có thể tạo phạm vi truy cập lớn hơn mong muốn. AS nên đăng ký scope theo từng resource, giới hạn client và cân nhắc phát hành token riêng cho những API khác miền nhạy cảm.

### 10.4. Không xét tenant khi cấp token

Trong multi-tenant, một client có thể được phép truy cập Orders API nhưng chỉ trong tenant A. Audience `Orders API` **không phải** giấy phép truy cập tenant B. AS cần áp dụng chính sách tenant khi cấp quyền; RS vẫn phải đối chiếu tenant và quyền trên dữ liệu.

### 10.5. Trộn định danh client với audience

`client_id` chỉ ứng dụng nhận token; `aud` chỉ API nhận token. Nếu RS kiểm tra `client_id=sales-dashboard` rồi bỏ qua `aud`, token từ một API khác của cùng client có thể bị sử dụng sai nơi.

### 10.6. Tin metadata do client tự khai

Client gửi header `X-Audience: orders` hoặc `X-Scope: orders.read` không phải bằng chứng token có các quyền đó. Gateway/RS chỉ tin metadata đã được AS xác minh hoặc ngữ cảnh nội bộ có nguồn gốc được bảo đảm.

### 10.7. Truyền token giữa service mà không giới hạn audience

Service A không được tự động đưa access token dành cho mình sang service B. Cần token phù hợp audience B, có thể do AS phát hành qua token exchange hoặc luồng dịch vụ được cấp quyền riêng.

### 10.8. JWT chữ ký đúng nhưng thiếu kiểm tra audience

Chữ ký hợp lệ chứng minh các claim được phát hành bởi bên nắm khóa tin cậy; **không chứng minh token là dành cho API đang xử lý**. Verify `iss`, `aud`, `exp`, `typ`/profile và các điều kiện được cấu hình, không chỉ verify signature.

## 11. Ví dụ chính sách cấp token cho hai API

Giả sử có:

- Client `sales-dashboard` được phép xin quyền `orders.read` trên Orders API.
- Client `finance-portal` được phép xin `billing.read` trên Billing API.
- Người dùng `user-42` có quyền xem một số đơn hàng nhưng không có quyền tài chính.

Các request minh họa:

| Request | AS nên xử lý thế nào | Giải thích |
| --- | --- | --- |
| `sales-dashboard` xin Orders + `orders.read` cho `user-42` | Có thể cấp nếu grant/policy hợp lệ | Đúng client, audience, scope và quyền |
| `sales-dashboard` xin Billing + `billing.read` | Từ chối nếu client chưa được đăng ký quyền | Không mở audience chỉ theo yêu cầu của client |
| `finance-portal` xin Billing + `billing.read` cho `user-42` | Từ chối nếu subject/grant không có quyền | Client được phép thôi chưa đủ |
| `sales-dashboard` xin Orders nhưng scope `billing.read` | Từ chối hoặc xử lý theo chính sách scope hợp lệ | Scope không phù hợp resource |
| Client không nêu resource | Áp dụng audience mặc định chỉ nếu có chính sách rõ | Không tự cấp token đa API |
| Orders token được trình tại Billing API | Billing từ chối | Audience không khớp |

Trong trường hợp đầu, dù AS cấp token thành công, Orders API vẫn phải kiểm tra `user-42` được xem **đơn hàng cụ thể** nào. Audience và scope không thay thế quyền trên bản ghi.

## 12. Test matrix cho Authorization Server và Resource Server

| Kiểm thử | Kết quả mong đợi |
| --- | --- |
| Client xin resource đã đăng ký, được phép và đúng scope | AS cấp token với audience đã chấp thuận |
| Resource indicator không nằm trong registry | AS từ chối |
| Client không được phép xin audience của API B | AS từ chối |
| Subject/grant không đủ quyền cho resource đã xin | AS từ chối hoặc cấp phạm vi giảm nếu giao thức/chính sách cho phép |
| Scope không tương thích audience | AS từ chối hoặc giới hạn theo hợp đồng công bố |
| Client đổi `resource` ở token request để vượt grant của authorization code | AS không được cấp token vượt quyền đã chấp thuận |
| Request refresh xin audience ngoài grant | AS không được nâng audience trái chính sách |
| Token opaque introspection trả `active: true` và `aud` đúng | RS tiếp tục kiểm tra scope và quyền tài nguyên |
| Token opaque còn active nhưng `aud` là API B gửi đến API A | API A từ chối |
| Introspection thiếu metadata audience bắt buộc | RS không cấp quyền mặc định |
| JWT có chữ ký đúng nhưng `aud` sai | RS từ chối |
| JWT có `aud` là mảng | RS chỉ chấp nhận nếu có audience đã đăng ký của mình và đúng profile |
| Audience đúng, scope thiếu | RS từ chối thao tác |
| Audience/scope đúng nhưng user thiếu quyền bản ghi | Backend từ chối |
| Cache có metadata của audience A được dùng thử ở audience B | Không cho qua sai ngữ cảnh |
| Thu hồi token, RS còn cache active | Đo độ trễ hiệu lực theo TTL/invalidation |
| AS không khả dụng, RS không có cache hợp lệ | Không cấp quyền |
| Gateway đổi route từ Orders sang Billing nhưng vẫn dùng cùng token Orders | Phải kiểm tra lại audience cho route đích |
| Hai tenant có resource ID giống nhau | Không được truy cập chéo tenant |

Nên quan sát thêm **số lỗi audience mismatch**, các client thường xuyên xin resource không được phép, tỷ lệ cache hit/miss, thời gian introspection, latency phát hành token, lỗi thiếu metadata và thời gian phản ánh thu hồi. Khi log/audit, dùng định danh resource và request ID; **không ghi nguyên văn Bearer token**.

## 13. Checklist thiết kế quản lý audience

Trước khi triển khai, các đội Authorization Server, gateway và Resource Server cần thống nhất:

1. **Audience ID ổn định:** URI/định danh resource chính xác, cách đăng ký, môi trường và quy tắc chuyển đổi tên.
2. **Quy tắc yêu cầu audience:** có sử dụng RFC 8707 `resource` không, endpoint nào hỗ trợ, xử lý thiếu resource ra sao.
3. **Chính sách client/resource:** client nào được xin audience nào, theo grant type, tenant và mức độ nhạy cảm.
4. **Scope tương ứng audience:** danh sách scope hợp lệ, tiêu chí consent và cách giảm/từ chối quyền không được phép.
5. **Phạm vi token:** một hay nhiều audience, thời hạn, có phát token riêng cho từng API không.
6. **Opaque introspection:** endpoint tin cậy, cách xác thực RS, `active`, metadata audience bắt buộc và cách xử lý thiếu `aud`.
7. **JWT access token:** nếu hỗ trợ, profile, issuer, algorithms/JWKS, kiểm tra `aud` và trạng thái thu hồi.
8. **Gateway/backend:** route mapping, ranh giới tin cậy, chống bypass, kiểm tra quyền tài nguyên và truyền identity an toàn.
9. **Refresh và chuyển token:** ràng buộc audience với grant, chính sách chuyển đổi resource khi refresh và token exchange.
10. **Caching/thu hồi/lỗi:** TTL theo hạn token, cache theo ngữ cảnh, invalidation, mục tiêu thu hồi, timeout và fail closed.
11. **Kiểm thử và vận hành:** case cross-resource reuse, multi-tenant, thay đổi audience, audit và metrics không lộ token.

**Audience là ranh giới giữa các Resource Server.** Authorization Server phải quản lý ranh giới đó từ lúc client xin quyền cho đến khi phát hành và cung cấp trạng thái token. Với opaque access token, **introspection giúp Resource Server biết token được cấp cho ai và dành cho API nào**; với JWT, API kiểm tra claim audience sau khi xác minh chữ ký. Trong cả hai mô hình, **token chỉ được chấp nhận khi đúng audience, đủ scope, còn hiệu lực và có quyền với tài nguyên đang được yêu cầu**.

### Tài liệu chuẩn tham khảo

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** vai trò AS/RS, authorization grant, scope và phát hành access token.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** truyền Bearer token tới API và các lỗi xác thực/phân quyền.
- **RFC 7662 — OAuth 2.0 Token Introspection:** `active`, `aud`, `scope`, metadata và bảo vệ introspection endpoint.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** tham số `resource` và giới hạn access token theo tài nguyên đích.
- **RFC 8693 — OAuth 2.0 Token Exchange:** phát hành token mới cho đối tượng/resource phù hợp theo chính sách.
- **RFC 7519 — JSON Web Token (JWT):** ngữ nghĩa claim `aud`, `iss`, `exp` và định dạng JWT.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** profile JWT access token và kiểm tra audience tại RS.
- **RFC 8725 — JSON Web Token Best Current Practices:** xác minh loại token, thuật toán, issuer và audience.
- **RFC 7009 — OAuth 2.0 Token Revocation:** yêu cầu thu hồi token và ảnh hưởng tới vòng đời.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** các hướng dẫn bảo vệ OAuth 2.0 hiện hành.
