# Máy chủ cấp quyền

## 1. Máy chủ cấp quyền là thành phần nào?

Trong kiến trúc OAuth 2.0, **máy chủ cấp quyền** (*Authorization Server*, viết tắt **AS**) là thành phần tiếp nhận và xử lý các luồng ủy quyền, **phát hành access token** cho client và áp dụng chính sách cấp quyền. Với hệ thống sử dụng **opaque access token**, AS thường còn duy trì trạng thái token và cung cấp dịch vụ **token introspection** để Resource Server kiểm tra token đang có hiệu lực hay không.

Ví dụ: ứng dụng quản lý kho `inventory-web` cần gọi API `GET /api/items`. AS xác thực các bên theo grant được sử dụng, xác định quyền `inventory.read`, audience của Inventory API và thời hạn, rồi trả access token. Inventory API là **Resource Server (RS)**: nó không thể đọc quyền từ chuỗi opaque mà phải kiểm tra token qua introspection hoặc một cơ chế trạng thái đáng tin cậy được thống nhất với AS.

Phân biệt vai trò trong một request:

| Thành phần | Trách nhiệm chính | Điều không nên giả định |
| --- | --- | --- |
| **Resource Owner** | Chủ thể sở hữu hoặc có quyền cấp quyền truy cập tài nguyên, thường là người dùng | Không phải mọi grant đều có người dùng cuối |
| **Client** | Xin và trình access token cho API | Client không tự xác nhận token còn hiệu lực thay RS |
| **Authorization Server** | Xử lý ủy quyền và phát hành token, áp dụng chính sách, quản lý trạng thái cấp phát | AS không mặc nhiên quyết định quyền trên từng bản ghi nghiệp vụ |
| **Resource Server** | Xác minh token và thực thi chính sách truy cập tại API | `active: true` không có nghĩa được truy cập mọi dữ liệu |
| **Identity Provider (nếu có)** | Hỗ trợ xác thực danh tính người dùng | IdP không nhất thiết cùng tiến trình/hệ thống với AS |

OAuth 2.0 định nghĩa **ủy quyền truy cập tài nguyên**; khi client cần xác thực người dùng và thông tin đăng nhập theo chuẩn, **OpenID Connect (OIDC)** bổ sung các cơ chế như ID token. Access token không thay thế ID token.

Trong bài học của module `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`, trọng tâm là máy chủ cấp quyền vận hành ra sao để opaque token được phát hành, introspect, giới hạn scope/audience, hết hạn và thu hồi an toàn, đồng thời giảm độ trễ và điểm lỗi của hệ thống.

## 2. Đặt AS trong sơ đồ kiến trúc

~~~mermaid
flowchart LR
    U[Người dùng / dịch vụ]
    C[OAuth Client]
    A[Authorization Server]
    I[Identity Provider, nếu có]
    S[(Token / Grant Store)]
    R[Resource Server: Inventory API]
    B[(Dữ liệu nghiệp vụ)]

    U --> C
    C -->|Xin quyền / lấy token| A
    A <-->|Xác thực người dùng khi cần| I
    A <-->|Lưu và tra trạng thái| S
    C -->|Bearer opaque token| R
    R -->|Introspection qua kênh đáng tin cậy| A
    R -->|Kiểm tra quyền trên dữ liệu| B
~~~

Có **hai đường giao tiếp** cần phân biệt:

1. **Đường cấp phát (issuance path):** client trao đổi với AS để được cấp access token theo grant hợp lệ, ví dụ Authorization Code + PKCE hoặc Client Credentials.
2. **Đường sử dụng và xác minh (resource path):** client gửi token đến RS; RS tra cứu AS qua introspection nếu cần rồi quyết định request có được phép hay không.

Việc AS, IdP và Token Store nằm trong cùng một ứng dụng hay tách thành nhiều dịch vụ là quyết định triển khai. Ranh giới trách nhiệm vẫn cần rõ ràng: **AS phát biểu trạng thái và quyền đã cấp của token; RS thực thi quyền đối với endpoint và đối tượng dữ liệu cụ thể**.

### Ranh giới tin cậy

- Client và dữ liệu do client cung cấp không được mặc định đáng tin. AS phải xác nhận `client_id`, phương thức xác thực client nếu yêu cầu, grant, redirect URI, scope và các ràng buộc khác.
- RS chỉ hỏi **introspection endpoint đã cấu hình của AS tin cậy**; không tự lấy URL introspection từ token hoặc request của client.
- Introspection là giao tiếp **server-to-server qua HTTPS**; AS phải xác thực và phân quyền caller được truy vấn token.
- AS có thể tin IdP để xác thực danh tính, nhưng phải xác định chính sách cấp token và ràng buộc grant phù hợp. Không lấy dữ liệu đăng nhập chưa xác minh làm căn cứ cấp quyền.
- Kết quả introspection phải được giới hạn cho RS phù hợp và không tiết lộ metadata nhạy cảm hơn nhu cầu truy cập.

## 3. Các thành phần logic bên trong AS

Một máy chủ cấp quyền triển khai cho opaque token có thể chia thành những phần chức năng sau:

~~~mermaid
flowchart TD
    AE[Authorization endpoint] --> PE[Policy và consent]
    AE --> CS[Authorization code store]
    TE[Token endpoint] --> CV[Grant + client validator]
    TE --> TS[Token service]
    CV --> PE
    CS --> CV
    TS --> DS[(Token / Grant Store)]
    IE[Introspection endpoint] --> RV[RS authenticator / authorizer]
    RV --> DS
    RE[Revocation endpoint, nếu hỗ trợ] --> RCV[Client / token validator]
    RCV --> DS
    CR[(Client Registry)] --> AE
    CR --> CV
    CR --> RV
    CR --> RCV
~~~

| Thành phần logic | Công việc chính | Điểm an ninh quan trọng |
| --- | --- | --- |
| **Client Registry** | Lưu client, redirect URI, grant, scope tối đa, phương thức xác thực được phép | Không chấp nhận redirect URI tùy ý; quản lý vòng đời client credential |
| **Authorization endpoint** | Xử lý yêu cầu ủy quyền, đăng nhập/consent nếu cần, phát hành authorization code | Bảo vệ `state`, redirect URI, code một lần và PKCE |
| **Policy/Consent** | Tính quyền thực sự được cấp từ yêu cầu, người dùng, client và chính sách tổ chức | Không tự động cấp toàn bộ scope do client yêu cầu |
| **Token endpoint** | Đổi code/refresh token hoặc xử lý grant khác để cấp token | Xác thực client khi phù hợp; kiểm tra ràng buộc grant |
| **Token service** | Sinh opaque token khó đoán, xác định scope, audience, thời hạn, chủ thể | Dùng CSPRNG; hạn chế scope và thời hạn |
| **Token/Grant Store** | Tra cứu token, trạng thái thu hồi/hết hạn, grant và phiên liên quan | Tính nhất quán, bảo vệ dữ liệu, kiểm soát sao lưu |
| **Introspection endpoint** | Trả trạng thái token và metadata cần thiết theo RFC 7662 | Chỉ phục vụ RS được phép; không tiết lộ dữ liệu dư thừa |
| **Revocation endpoint** | Nhận yêu cầu thu hồi token theo RFC 7009 khi được hỗ trợ | Kiểm tra client, xử lý trạng thái nhất quán |
| **Audit/Monitoring** | Ghi sự kiện cấp, kiểm tra, thu hồi và lỗi hệ thống | Không ghi bearer token/secret thô vào log |

Đây là **mô hình thiết kế**, không phải danh sách dịch vụ vật lý hoặc endpoint bắt buộc của mọi Authorization Server. Ví dụ, OAuth 2.0 không bắt buộc tất cả AS đều hỗ trợ introspection, revocation hay chung một cách lưu token.

## 4. Những endpoint mà một máy chủ cấp quyền thường cung cấp

Các đường dẫn dưới đây là **ví dụ**. OAuth 2.0 quy định hành vi giao thức, không bắt buộc endpoint có tên đường dẫn cố định.

| Endpoint/khả năng | Ai sử dụng? | Mục đích | Căn cứ giao thức |
| --- | --- | --- | --- |
| `/oauth2/authorize` | Trình duyệt thông qua client | Người dùng thực hiện bước ủy quyền; cấp authorization code | OAuth 2.0, RFC 6749 |
| `/oauth2/token` | Client | Đổi code, dùng client credentials hoặc refresh token để lấy token | OAuth 2.0, RFC 6749 |
| `/oauth2/introspect` | RS hoặc caller được cho phép | Hỏi AS về hiệu lực và metadata của token | RFC 7662, **mở rộng tùy hỗ trợ** |
| `/oauth2/revoke` | Client được phép | Thu hồi token theo chính sách | RFC 7009, **mở rộng tùy hỗ trợ** |
| `/.well-known/oauth-authorization-server` | Client/RS hoặc công cụ cấu hình tin cậy | Công bố metadata của AS, endpoint và các khả năng hỗ trợ | RFC 8414, **nếu triển khai** |

Đối với RS dùng opaque token, cần biết chính xác địa chỉ introspection, phương thức xác thực RS, các trường metadata AS cung cấp và hành vi lỗi. Những giá trị này phải xuất phát từ **cấu hình đáng tin cậy hoặc cơ chế khám phá metadata được xác minh**, không phải dữ liệu tùy ý do người gửi token kiểm soát.

### Phân biệt xác thực client với xác thực RS

Client có thể là **public client** (như ứng dụng trình duyệt/mobile) không giữ được secret, hoặc **confidential client** (như backend service) có phương thức xác thực đáng tin cậy. Trong khi đó, **Resource Server gọi introspection là một caller riêng**, thường cần thông tin xác thực và quyền hạn chỉ dành cho introspection.

Không đặt `introspection_client_secret` vào trình duyệt. Không tái sử dụng vô tội vạ một credential cho tất cả RS; việc cấp credential riêng giúp kiểm soát quyền truy vấn, giới hạn ảnh hưởng khi lộ và hỗ trợ kiểm toán.

## 5. AS xử lý yêu cầu cấp opaque access token

Ví dụ cho ứng dụng có người dùng sử dụng **Authorization Code + PKCE**, một grant phổ biến trong OAuth 2.0 hiện đại:

~~~mermaid
sequenceDiagram
    autonumber
    participant U as Người dùng
    participant C as Client
    participant AS as Authorization Server
    participant ST as Token Store
    C->>C: Sinh state, code_verifier, code_challenge
    C->>AS: /authorize + client_id + scope + PKCE
    AS->>U: Xác thực và xin consent nếu cần
    U-->>AS: Hoàn thành bước ủy quyền
    AS-->>C: Authorization code (qua redirect URI hợp lệ)
    C->>AS: /token + code + code_verifier
    AS->>AS: Kiểm tra code, PKCE, client, grant và quyền
    AS->>ST: Lưu token, grant, scope, audience, exp
    AS-->>C: Opaque access token + expires_in
~~~

AS phải xác nhận authorization code còn hạn, **chỉ dùng một lần**, ràng buộc đúng client/redirect URI và kiểm tra PKCE. Đối với confidential client, PKCE không thay cho client authentication khi AS yêu cầu xác thực client.

Yêu cầu đổi authorization code lấy token (minh họa public client):

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&
code=<one-time-code>&
client_id=inventory-web&
redirect_uri=https%3A%2F%2Fapp.example.com%2Fcallback&
code_verifier=<original-verifier>
~~~

Phản hồi minh họa:

~~~json
{
  "access_token": "ot_Z62m...illustrative-random-handle",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "inventory.read"
}
~~~

Các chuỗi trong ví dụ **không phải credential hợp lệ**. `expires_in: 900` là thời hạn 900 giây trong ví dụ, không phải một giá trị cố định do chuẩn bắt buộc. AS có thể cấp refresh token tùy loại grant, client và chính sách.

### Client Credentials: không phải token nào cũng đại diện cho người dùng

Một backend dùng `client_credentials` có thể xin token gọi Inventory API dưới danh nghĩa của **chính dịch vụ**:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Authorization: Basic <registered-confidential-client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=inventory.read
~~~

AS cần xác thực client và xác minh client được phép dùng grant/scope/resource đó. RS không nên giả định mọi opaque token có `sub` đại diện cho người dùng cuối; danh tính caller có thể là dịch vụ.

## 6. Sinh và lưu opaque reference token

Trong triển khai **reference token**, AS tạo một chuỗi khó đoán và giữ trạng thái tương ứng trong Token Store. Chuỗi đó **không chứa claim mà RS có thể tự kiểm tra**, và cũng không nhất thiết là dữ liệu được mã hóa.

Mã giả:

~~~text
raw_token    = BASE64URL(CSPRNG(32 bytes))
lookup_index = HMAC_SHA256(server_lookup_secret, raw_token)

tokenStore[lookup_index] = {
    grant_id: "grant-781",
    client_id: "inventory-web",
    subject_id: "user-42",
    scopes: ["inventory.read"],
    audience: ["https://api.example.com/inventory"],
    issued_at: now,
    expires_at: now + 900 seconds,
    revoked_at: null,
    token_type: "Bearer"
}

return { access_token: raw_token, token_type: "Bearer", expires_in: 900 }
~~~

- **CSPRNG** tạo token có entropy cao để không thể đoán từ user ID, timestamp hay mã tuần tự. Ví dụ 32 byte ngẫu nhiên cung cấp khoảng 256 bit entropy trước khi mã hóa Base64url.
- Lưu **HMAC/digest có khóa** làm chỉ mục có thể giảm nguy cơ lộ token sử dụng được ngay nếu dữ liệu bị truy cập trái phép; vẫn phải bảo vệ khóa HMAC, backup và dữ liệu metadata.
- Liên kết token với **grant** hỗ trợ thu hồi từng token hoặc toàn bộ phiên/grant theo chính sách.
- **Scope** thể hiện quyền thao tác đã cấp. **Audience** giới hạn RS mà token được phát hành cho. Token không tự động được chấp nhận ở API khác cùng tổ chức.
- Bản ghi nên chứa **hạn dùng**, thông tin phục vụ thu hồi và dấu vết kiểm toán tối thiểu; chỉ lưu dữ liệu cá nhân thật sự cần thiết.

Đây là **mô hình nội bộ minh họa**, không phải schema được OAuth 2.0 bắt buộc. AS thực tế có thể dùng Redis, SQL, một kho phân tán hoặc dịch vụ quản lý token riêng; lựa chọn phải đáp ứng nhu cầu nhất quán và an toàn của hệ thống.

### Thứ tự cấp token và tính nhất quán

Trong luồng phát hành, token cần được lưu thành công trước khi trả cho client. Nếu AS trả token nhưng việc lưu trạng thái thất bại, RS có thể luôn thấy `active: false`, gây lỗi khó truy vết. Với hạ tầng phân tán, phải xác định mức nhất quán phù hợp giữa đường **ghi token** và đường **introspection**; ví dụ replication chậm có thể khiến token mới phát hành tạm thời không tìm thấy ở một vùng khác.

Ngược lại, không tạo token có hiệu lực chỉ dựa trên request chưa hoàn tất xác thực/ủy quyền. Phải bảo vệ tính nguyên tử của việc sử dụng authorization code một lần để tránh phát hành nhiều token do code replay ngoài chính sách.

## 7. Introspection: AS trả lời Resource Server

Khi nhận opaque token, RS thường gọi **introspection endpoint theo RFC 7662** để AS trả trạng thái và một tập metadata đã được phép tiết lộ.

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant RS as Inventory API
    participant AS as Authorization Server
    participant TS as Token Store
    C->>RS: GET /api/items + Bearer token
    RS->>AS: POST /introspect + token + xác thực RS
    AS->>AS: Xác thực và phân quyền RS
    AS->>TS: Tra cứu hiệu lực, exp, revoked, grant
    TS-->>AS: Token metadata
    AS-->>RS: active + scope + aud + sub/client...
    RS->>RS: Kiểm tra audience, scope và quyền dữ liệu
    RS-->>C: 200 / 401 / 403
~~~

Yêu cầu introspection minh họa:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <registered-rs-credentials>
Content-Type: application/x-www-form-urlencoded

token=<opaque-access-token>&token_type_hint=access_token
~~~

`token_type_hint` chỉ là **gợi ý tùy chọn**. AS không được xem nó là bằng chứng về loại hoặc hiệu lực token. RS phải sử dụng TLS và thông tin xác thực phù hợp; không cung cấp secret introspection cho client bên ngoài.

Kết quả introspection tích cực:

~~~json
{
  "active": true,
  "client_id": "inventory-web",
  "sub": "user-42",
  "scope": "inventory.read",
  "aud": ["https://api.example.com/inventory"],
  "iss": "https://auth.example.com",
  "token_type": "Bearer",
  "iat": 1893455100,
  "exp": 1893456000
}
~~~

Trong RFC 7662, **`active` là trường Boolean cốt lõi**. Các trường như `scope`, `sub`, `client_id`, `aud`, `iss` và `exp` là metadata tùy chọn, có thể không được AS trả nếu không có dữ liệu hoặc chính sách không cho phép tiết lộ. Trong ví dụ, `iat` và `exp` là **Unix timestamp tính bằng giây**; `scope` là chuỗi các tên scope phân cách bằng dấu cách nếu có nhiều quyền.

Nếu token không tồn tại, đã hết hạn, đã thu hồi hoặc không được phép tiết lộ trạng thái cho caller, phản hồi có thể là:

~~~json
{
  "active": false
}
~~~

**HTTP 200 không chứng minh token hợp lệ:** introspection có thể xử lý thành công yêu cầu HTTP nhưng trả `active: false`. Ngược lại, timeout, TLS error, 5xx hoặc lỗi xác thực caller là **lỗi xác minh/endpoint**, không đồng nghĩa token đã được đánh giá là vô hiệu.

### AS nên áp dụng quy tắc gì khi xử lý introspection?

Một thuật toán nội bộ minh họa:

~~~text
function introspect(token, rs_identity):
    require valid_resource_server_authentication(rs_identity)
    require rs_identity.is_allowed_to_introspect

    record = tokenStore.find(HMAC_SHA256(server_lookup_secret, token))
    if record does_not_exist:
        return {active: false}
    if record.revoked_at != null:
        return {active: false}
    if now >= record.expires_at:
        return {active: false}
    if record.grant_or_client_is_disabled:
        return {active: false}
    if not rs_identity.may_see_this_token(record):
        return {active: false}

    return policy_filtered_metadata(record, rs_identity, active=true)
~~~

AS cần **xác thực RS** và giới hạn caller có quyền tra cứu metadata tương ứng. Quy tắc `may_see_this_token` có thể gắn với audience, tenant, client hoặc chính sách chia sẻ dữ liệu. Không tiết lộ email, số điện thoại hoặc dữ liệu ngoài mục đích xác minh nếu RS chỉ cần `active`, `sub`, `scope` và `aud`.

RFC 7662 không quy định một thuật toán nội bộ bắt buộc. Ví dụ trên minh họa các tiêu chí thường dùng, giúp kiểm soát trạng thái, quyền truy vấn và mức độ tiết lộ dữ liệu.

### Điều RS phải làm sau introspection

Một AS trả `active: true` **chưa cấp phép cho mọi request**. RS còn phải:

1. Tin cậy đúng AS và kết nối/nguồn phản hồi; nếu chính sách yêu cầu `iss`, xác minh issuer.
2. Kiểm tra token dành cho chính API thông qua **audience** hoặc cơ chế ràng buộc tin cậy được thống nhất với AS.
3. Kiểm tra **scope** cần cho endpoint, ví dụ `inventory.read` khác `inventory.write`.
4. Kiểm tra thời hạn và các ràng buộc khác áp dụng, kể cả `exp` nếu có và sender-constraining khi được triển khai.
5. Kiểm tra **quyền nghiệp vụ** đối với tài nguyên cụ thể, ví dụ người dùng có quyền xem kho số 12 hay không.

Thực tế thường trả **401** khi thiếu/không chấp nhận được token, **403** khi token đã được xác nhận nhưng quyền không đủ; nếu AS tạm thời không xác minh được token, RS có thể trả **503** hoặc lỗi hạ tầng phù hợp. Cần phân biệt lỗi nghiệp vụ, lỗi xác thực và lỗi hạ tầng để tránh làm sai cơ chế retry và giám sát.

## 8. Scope, audience và chính sách cấp quyền tại AS

AS là nơi **giới hạn quyền được phát hành**, không đơn thuần sao chép toàn bộ scope client yêu cầu.

Ví dụ:

~~~text
Client yêu cầu:       "inventory.read inventory.write"
Quyền client cho phép: "inventory.read inventory.write"
Quyền người dùng cấp: "inventory.read"
Chính sách tổ chức:   "inventory.read"

Access token được cấp:
  scope = "inventory.read"
  aud   = ["https://api.example.com/inventory"]
~~~

| Quy tắc | Lý do | Kết quả |
| --- | --- | --- |
| **Giới hạn scope tối thiểu** | Tránh cấp khả năng thao tác không cần thiết | Token xem kho không tự cho phép sửa kho |
| **Gắn audience cụ thể** | Tránh token được phát cho API A bị chấp nhận tại API B | Inventory token không hợp lệ cho Billing API |
| **Ràng buộc client/grant** | Không để client xin quyền ngoài đăng ký hoặc bỏ qua sự đồng ý | AS kiểm tra chính sách trước khi phát hành |
| **Không nhầm quyền token với quyền bản ghi** | Scope mô tả khả năng chung, không thể hiện đầy đủ ACL của mỗi đối tượng | RS xác minh chủ sở hữu/vai trò trên dữ liệu |
| **Giảm metadata trong token và introspection** | Hạn chế rò rỉ thông tin, đặc biệt với nhiều RS | Chỉ tiết lộ dữ liệu cần cho API |

RFC 8707 giới thiệu **resource indicator** giúp client chỉ định tài nguyên dự định truy cập bằng tham số `resource`, nếu AS hỗ trợ. AS cần áp dụng chính sách nhất quán giữa resource yêu cầu, audience token được cấp và quyền RS được chấp nhận.

Không dùng tên scope làm thay cho xác thực caller hoặc suy ra audience từ hostname của request client gửi đến AS. RS phải xác minh đúng **hợp đồng token** đã cấu hình với AS.

## 9. Thời hạn, refresh và thu hồi do AS quản lý

Máy chủ cấp quyền có thể quản lý token qua một số trạng thái logic:

~~~mermaid
stateDiagram-v2
    [*] --> Active: Cấp phát hợp lệ
    Active --> Expired: Hết hạn
    Active --> Revoked: Thu hồi
    Active --> Disabled: Grant / client không còn được phép
    Expired --> [*]
    Revoked --> [*]
    Disabled --> [*]
~~~

**Hết hạn:** AS lưu hoặc tính `expires_at`. Khi hạn đã qua, introspection phải phản ánh token không còn hoạt động, kể cả bản ghi vật lý chưa bị dọn.

**Refresh token:** nếu AS cấp refresh token và grant cho phép, client có thể xin access token mới mà không lặp lại toàn bộ quá trình tương tác người dùng. AS cần kiểm tra client binding, trạng thái grant và giới hạn quyền của token được cấp mới. Với public client, các khuyến nghị hiện đại yêu cầu biện pháp chống refresh token replay như **rotation** hoặc **sender-constrained refresh token**; chính sách xử lý reuse phải được xác định.

**Thu hồi (revocation):** RFC 7009 định nghĩa một endpoint để client yêu cầu vô hiệu hóa token, khi AS hỗ trợ. AS có thể thu hồi một token, các token cùng grant hoặc cả phiên tùy chính sách. Không suy luận rằng thu hồi một access token tự động thu hồi mọi refresh token liên quan.

Yêu cầu revocation minh họa cho confidential client:

~~~http
POST /oauth2/revoke HTTP/1.1
Host: auth.example.com
Authorization: Basic <registered-client-credentials>
Content-Type: application/x-www-form-urlencoded

token=<token-to-revoke>&token_type_hint=access_token
~~~

Theo RFC 7009, endpoint thường phản hồi thành công theo cùng một cách khi token đã bị thu hồi hoặc không tồn tại, nhằm tránh tiết lộ thông tin về token. Khả năng revocation access token và ảnh hưởng tới token liên quan cần được AS công bố theo khả năng và chính sách.

### Vì sao trạng thái đã thu hồi chưa chắc có hiệu lực tức thì tại RS?

Nếu RS **cache kết quả introspection `active: true`**, nó có thể tiếp tục sử dụng kết quả đó trong TTL cache. AS đổi trạng thái ở Token Store ngay không nhất thiết xóa được cache ở mọi RS. Do đó, hệ thống cần thống nhất **giới hạn độ trễ thu hồi** và cách đạt được giới hạn ấy bằng TTL ngắn, thông báo xóa cache hoặc cơ chế khác.

Với hệ thống đòi hỏi ngừng truy cập gần như tức thì, cần thiết kế đường truyền sự kiện thu hồi, xác minh trạng thái thường xuyên hơn hoặc sender-constrained token theo chính sách; không được mô tả "thu hồi tức thời" nếu RS vẫn sử dụng cache lâu.

## 10. AS với opaque token khác gì AS phát hành JWT?

Cả opaque và JWT đều có thể là **access token** trong OAuth 2.0; khác biệt ảnh hưởng đến trách nhiệm vận hành của AS và cách RS xác minh.

| Khía cạnh | Opaque reference access token | JWT access token ký số |
| --- | --- | --- |
| **Phát hành tại AS** | Sinh chuỗi ngẫu nhiên, lưu bản ghi trạng thái | Tạo claims, ký token; quản lý khóa ký |
| **Thông tin trong chuỗi** | RS không tự đọc được metadata từ chuỗi | Payload JWT JWS thường đọc được bằng Base64url; chữ ký không mã hóa nội dung |
| **Xác minh tại RS** | Thường yêu cầu introspection hoặc tra cứu trạng thái tin cậy | Thường xác minh chữ ký, issuer, audience và các claim offline |
| **Thu hồi trước hạn** | AS đổi trạng thái; RS nhận biết qua introspection hoặc cache được cập nhật | RS xác minh offline không tự biết token vừa bị thu hồi, cần cơ chế bổ sung |
| **Phụ thuộc vận hành** | Token Store, mạng AS–RS, endpoint introspection, cache | Quản lý/phân phối khóa ký, kiểm tra claim và thời hạn |
| **Riêng tư** | Token thường không tiết lộ trực tiếp `sub`/`scope`; introspection vẫn cần bảo vệ | Claim chưa mã hóa được đọc bởi bên giữ token; cần tối thiểu hóa dữ liệu |

Một JWT cũng **có thể được introspect**; không có quy định buộc mọi JWT phải được xác minh offline. Ngược lại, opaque token có thể dùng cơ chế trạng thái riêng ngoài RFC 7662. Khi tích hợp, hai bên phải thỏa thuận **định dạng token và contract xác minh**, tránh RS tự decode opaque token hoặc chấp nhận JWT khi chưa kiểm tra chữ ký.

JWT mã hóa (JWE) là một trường hợp khác: nội dung được che khỏi bên không giữ khóa giải mã nhưng cần quản lý khóa và chính sách bên nhận; không đồng nghĩa với opaque reference token.

## 11. Caching và khả năng chịu lỗi của dịch vụ introspection

Nếu RS gọi AS cho **mỗi request**, tải và độ trễ của AS tăng theo số request tới API. Caching có thể giảm tải nhưng đánh đổi với **độ tươi của trạng thái**.

Giả sử AS/RS thống nhất TTL cache tích cực tối đa **30 giây**, có biên an toàn đồng hồ **3 giây** và AS trả `exp`:

~~~text
ttl = max(0, min(
    30 seconds,
    exp - current_unix_time - 3 seconds
))
~~~

Đây là **tham số ví dụ**, không phải giới hạn do OAuth 2.0 bắt buộc. Nếu token chỉ còn 10 giây tới hạn, RS chỉ được cache tối đa 7 giây theo công thức minh họa. Nếu phản hồi không có `exp`, việc cache phải dựa trên hợp đồng chính sách AS–RS rõ ràng (có thể không cache).

| Sự kiện | Hành vi an toàn của AS | Hành vi phù hợp của RS |
| --- | --- | --- |
| Token tồn tại, chưa hết hạn, chưa thu hồi | Trả `active: true` và metadata cần thiết | Kiểm tra audience/scope/quyền; có thể cache trong TTL hợp lệ |
| Token không tồn tại, hết hạn, bị thu hồi | Trả `active: false` cho yêu cầu introspection hợp lệ | Từ chối token, thường HTTP 401 |
| Introspection quá tải hoặc 5xx | Trả lỗi hạ tầng, tăng khả năng hồi phục và hạn chế tải | Không tự suy ra `active: true`, áp dụng timeout và retry có giới hạn |
| AS không kết nối được, RS có cache còn hiệu lực | Khôi phục dịch vụ; theo dõi độ trễ thu hồi | Có thể dùng cache còn TTL **theo chính sách** |
| AS không kết nối được, RS không có cache hợp lệ | Giám sát và khôi phục dịch vụ | **Fail closed**: từ chối cấp quyền; có thể trả 503 |
| Token bị thu hồi nhưng RS còn cache tích cực | Cập nhật Token Store; phát invalidation nếu thiết kế hỗ trợ | Chỉ chấp nhận tối đa trong TTL/giới hạn độ trễ thu hồi đã thống nhất |

### Các biện pháp vận hành

- **AS HA:** nhiều instance stateless nếu phù hợp, có backend trạng thái nhất quán và cơ chế chuyển vùng an toàn. Cân nhắc replication lag vì token mới có thể bị trả `active: false` nếu replica chưa cập nhật.
- **Giới hạn tải:** rate limit theo caller, connection pooling, timeout, circuit breaker và chống truy vấn không hợp lệ hàng loạt; không để một RS gây mất dịch vụ cho toàn hệ thống.
- **RS cache:** cache theo token **và ngữ cảnh issuer/RS/audience** nếu kết quả introspection phụ thuộc caller; không tái sử dụng kết quả của Inventory API tại Billing API. Hạn chế quyền đọc cache.
- **Negative caching:** `active: false` có thể cache rất ngắn theo chính sách, nhưng lỗi timeout/5xx **không** được xem như kết quả âm. Tránh cache quá lâu gây từ chối nhầm khi dữ liệu đồng bộ chậm.
- **Observability:** giám sát latency p95/p99, tỷ lệ lỗi token/introspection, tỷ lệ `active: false`, throughput, cache hit, thời gian đồng bộ và độ trễ thu hồi. Tách lỗi client khỏi lỗi hạ tầng.
- **Bảo vệ log:** che hoặc loại bỏ bearer token và client secret; ghi ID sự kiện hoặc fingerprint an toàn, không log nguyên phản hồi chứa thông tin cá nhân.

AS thường là **nút phụ thuộc trọng yếu** của hệ thống opaque token. Khả năng chịu lỗi được tạo từ thiết kế của cả AS lẫn RS; không thể chỉ tăng số replica AS mà bỏ qua Token Store, cache và độ nhất quán trạng thái.

## 12. Bảo vệ máy chủ cấp quyền

Một AS không chỉ cần đúng giao thức mà còn cần ranh giới vận hành chặt chẽ.

### Cấu hình và bí mật

Không lưu client secret, khóa ký, khóa HMAC dùng làm chỉ mục token hoặc credential introspection dưới dạng plaintext trong repository hay log. Sử dụng secret manager phù hợp; giới hạn quyền đọc, vòng đời xoay khóa và quy trình thu hồi credential bị lộ.

Client Registry phải phân biệt loại client, grant được phép, redirect URI đã đăng ký, chính sách PKCE, scope và resource/audience được cấp. Không dùng chung một client secret cho tất cả ứng dụng và Resource Server.

### Bảo vệ endpoint và đường truyền

Sử dụng HTTPS cho token, introspection và revocation endpoint; xác thực caller theo khả năng và chính sách. Bảo vệ authorization endpoint chống CSRF, xác minh redirect URI, sử dụng `state` khi phù hợp và Authorization Code + PKCE S256. Không đưa access token vào query string; tránh để token lộ qua URL history, referrer, gateway logs hoặc analytics.

AS cần chuẩn hóa lỗi OAuth 2.0 theo ngữ cảnh mà không tiết lộ quá nhiều thông tin. Không nên trả về "token thuộc người dùng X" cho caller không có quyền introspection; `{"active": false}` thường thích hợp trong trường hợp token không hoạt động/không được phép tiết lộ.

### Giảm dữ liệu và chống lộ thông tin

AS lưu nhiều metadata tập trung, vì vậy cần tối thiểu hóa dữ liệu, quyền truy cập RBAC/ABAC, mã hóa dữ liệu tại rest và sao lưu, hạn giữ log có mục đích rõ ràng và audit các thao tác quản trị. Không phát hành token hoặc phản hồi introspection chứa email, số điện thoại, vai trò nội bộ hay thuộc tính cá nhân khi RS không cần.

Nếu token dùng Bearer scheme, **đánh cắp opaque token vẫn có thể dẫn đến truy cập trái phép** dù không decode được token. Xem xét token sống ngắn, phát hiện bất thường và sender-constrained token như mTLS/DPoP khi toàn hệ thống hỗ trợ.

## 13. Ví dụ thiết kế thực tế: một AS phục vụ hai API

Giả sử tổ chức có:

- `https://auth.example.com`: AS quản lý client, grant và opaque token.
- `https://api.example.com/inventory`: Inventory API cần `inventory.read` hoặc `inventory.write`.
- `https://api.example.com/billing`: Billing API cần `billing.read` hoặc `billing.write`.
- `inventory-web`: ứng dụng web có người dùng đăng nhập, sử dụng Authorization Code + PKCE.

Một request thành công đi qua các bước:

1. Client xin quyền `inventory.read` cho Inventory API; AS kiểm tra grant, user/client và giới hạn scope.
2. AS sinh opaque token `A`, lưu audience Inventory, scope `inventory.read`, thời hạn 15 phút, trạng thái active.
3. Client gửi `A` tới Inventory API qua HTTPS.
4. Inventory API hỏi AS qua introspection; AS xác thực Inventory API và trả `active: true` cùng metadata phù hợp.
5. Inventory API xác minh đúng audience, scope và quyền của chủ thể với tài nguyên cần đọc; API mới trả dữ liệu.
6. Nếu client dùng `A` gọi Billing API, Billing API **phải từ chối** do audience không phù hợp, dù token còn `active: true` tại AS.
7. Khi grant bị thu hồi, AS đổi trạng thái; introspection mới phản hồi `active: false`. Các RS phải tuân thủ giới hạn TTL cache đã thống nhất.

### Bộ tình huống cần kiểm thử

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Client xin scope vượt chính sách | AS từ chối hoặc cấp tập scope bị thu hẹp theo hợp đồng và quy tắc OAuth |
| Public client đổi authorization code với `code_verifier` sai | AS từ chối đổi code |
| Opaque token đoán bừa hoặc không tồn tại | AS trả `active: false` khi introspection hợp lệ |
| Token hết hạn hoặc bị thu hồi | AS trả `active: false`; RS từ chối |
| RS không được phép introspect | AS từ chối hoặc không tiết lộ metadata theo chính sách |
| Inventory token gửi đến Billing API | Billing API từ chối do audience không khớp |
| Token có `inventory.read` nhưng endpoint yêu cầu `inventory.write` | RS từ chối, thường HTTP 403 |
| Token đúng scope/audience nhưng người dùng không có quyền với bản ghi | RS từ chối theo phân quyền nghiệp vụ |
| AS vừa cấp token ở vùng A, introspection ở vùng B | Token phải được thấy nhất quán theo cam kết; giám sát lag nếu eventual consistency |
| AS timeout, RS không có cache hợp lệ | RS fail closed, trả lỗi hạ tầng phù hợp; không cấp quyền |
| AS thu hồi token nhưng RS đang cache `active:true` | Việc chấp nhận còn lại không vượt giới hạn TTL/chính sách thu hồi |

### Quyết định kiến trúc cần được ghi thành hợp đồng

Đội xây dựng AS và các đội API nên thống nhất bằng tài liệu cấu hình: issuer đáng tin cậy, URL endpoint, phương thức xác thực RS, định dạng access token, scope, audience, thời hạn, dữ liệu introspection bắt buộc, chính sách cache, yêu cầu độ trễ thu hồi, hành vi lỗi và các chỉ số vận hành.

Đối với hệ thống opaque token, **AS là nguồn sự thật về trạng thái token**; Resource Server là nơi quyết định và thực thi việc truy cập tài nguyên. Ranh giới này cho phép quản lý token tập trung mà vẫn giữ các quy tắc quyền nghiệp vụ gần dữ liệu được bảo vệ.

## Tài liệu chuẩn tham khảo

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): vai trò của Authorization Server, các endpoint, grant và token.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): cách sử dụng Bearer access token tại Resource Server.
- [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636): bảo vệ Authorization Code grant.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): RS truy vấn AS về hiệu lực và metadata token.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): thu hồi token qua endpoint chuẩn.
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414): công bố metadata endpoint và khả năng của AS.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): chỉ định tài nguyên đích khi xin token.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): hướng dẫn bảo mật và hạn chế các luồng OAuth không còn phù hợp.
