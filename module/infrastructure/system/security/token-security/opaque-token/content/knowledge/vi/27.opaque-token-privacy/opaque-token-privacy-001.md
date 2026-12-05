# Dữ liệu nhận dạng trong token: thiết kế quyền riêng tư cho OAuth 2.0 opaque access token

## 1. Vì sao token có thể trở thành dữ liệu nhận dạng?

Một ứng dụng khách gọi API với **opaque access token**:

```http
GET /orders/42 HTTP/1.1
Host: orders-api.example.test
Authorization: Bearer otk_example_8mZ2
Accept: application/json
```

Nhìn chuỗi `otk_example_8mZ2`, người quan sát không biết ngay tên, email hoặc số điện thoại của chủ tài khoản. Tuy nhiên, điều đó **không có nghĩa token không liên quan đến danh tính hoặc không mang rủi ro quyền riêng tư**. Authorization Server (AS) có thể ánh xạ chuỗi ấy tới **subject**, Client, tenant, grant, scope, audience và lịch sử sử dụng. Resource Server (RS) có thể nhận những metadata tương ứng qua **OAuth 2.0 Token Introspection (RFC 7662)**.

Nếu một token xuất hiện trong log nhiều ngày, người có quyền đọc log có thể **liên kết các hành động** ngay cả khi không biết tên thật. Nếu phản hồi introspection trả cả email, số điện thoại, tên người dùng và nhóm quyền, một RS không cần các thuộc tính đó có thể vô tình nhận và lưu một lượng dữ liệu cá nhân không cần thiết.

Trong chương **Privacy**, bài **“Dữ liệu nhận dạng trong token”** thuộc module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**, mục tiêu là hiểu cách thiết kế **opaque access token** an toàn, khác biệt với **JWT**, và cách RS xác minh token bằng introspection mà vẫn hạn chế thu thập, tiết lộ, liên kết và lưu giữ dữ liệu nhận dạng. Các quyết định về **scope, audience, expiration, revocation, cache và khả năng chịu lỗi** đều ảnh hưởng quyền riêng tư.

> **Nguyên tắc:** Opaque token là **cách biểu diễn credential**, không tự động là cơ chế ẩn danh. Hãy giảm dữ liệu nhận dạng ngay từ **giá trị token**, **token store**, **introspection response**, **cache**, **audit** và **API nghiệp vụ**. Mỗi bên chỉ nên được thấy dữ liệu thực sự cần cho quyết định được phép thực hiện.

## 2. Những loại dữ liệu cần phân biệt

| Loại dữ liệu | Ví dụ | Rủi ro |
| --- | --- | --- |
| **Định danh trực tiếp** | Email, số điện thoại, họ tên, số giấy tờ | Nhận diện cá nhân dễ dàng; bị tiết lộ khi token/metadata lộ |
| **Định danh gián tiếp** | `sub`, ID nội bộ, tenant ID, device ID | Có thể liên kết đến người cụ thể qua hệ thống khác |
| **Credential bí mật** | Raw access token, refresh token, authorization code | Có thể sử dụng để truy cập hoặc xin credential mới |
| **Authorization metadata** | `scope`, `aud`, role, permission | Tiết lộ cấu trúc quyền, vai trò, dịch vụ hoặc mục đích xử lý |
| **Dữ liệu hành vi** | Thời gian/route truy cập, Client, IP, token fingerprint | Theo dõi và liên kết hoạt động theo thời gian |
| **Dữ liệu bảo mật** | `auth_time`, `amr`, sự kiện revoke, risk score | Tiết lộ trạng thái xác thực hoặc điều tra an ninh |
| **Dữ liệu bí mật của hệ thống** | Client secret, private key, HMAC key | Nếu lộ, kẻ tấn công có thể giả mạo hoặc mở rộng tấn công |

**Dữ liệu cá nhân không chỉ là tên và email**. Một ID giả danh (*pseudonymous identifier*) vẫn có thể là dữ liệu liên quan tới một người có thể được nhận diện thông qua thông tin bổ sung. Việc không đưa tên vào token **không biến mọi dấu vết liên quan thành dữ liệu ẩn danh tuyệt đối**.

Đặc biệt, **raw bearer token vừa là dữ liệu nhạy cảm vừa là credential có thể sử dụng**. Không thể chỉ áp dụng quy tắc “che PII” rồi cho phép log nguyên `Authorization` header.

## 3. Ba câu hỏi quan trọng cho thiết kế riêng tư

Trước khi chọn token format, cần trả lời:

1. **Ai có thể nhìn thấy dữ liệu?** Client, browser, mobile SDK, reverse proxy, RS, AS, log platform, SIEM, bên xử lý dữ liệu, người vận hành?
2. **Họ thực sự cần dữ liệu nào?** RS đọc đơn hàng cần biết một principal có quyền với đơn hàng cụ thể, không nhất thiết cần ngày sinh hoặc số điện thoại.
3. **Dữ liệu có thể bị liên kết trong bao lâu và giữa những nơi nào?** Một `sub` ổn định trên mười RS, kết hợp IP/timestamp, có thể tạo hồ sơ hoạt động rộng hơn mục tiêu ban đầu.

Đánh giá quyền riêng tư nên xét cả **bản thân token** và **mọi bề mặt có thể ánh xạ token tới danh tính**. Chỉ chuyển PII từ JWT sang introspection database mà vẫn để tất cả RS đọc toàn bộ thông tin **không đạt data minimization**.

## 4. Opaque token khác JWT về việc lộ dữ liệu nhận dạng

Hai hình thức access token được dùng phổ biến:

| Tiêu chí | **Opaque access token** | **JWT access token dạng JWS** |
| --- | --- | --- |
| Giá trị token | Thường là chuỗi tham chiếu ngẫu nhiên, không có cấu trúc công khai | Header/payload/chữ ký có cấu trúc |
| Client/RS đọc claim từ token | Không nên suy claim bằng cách parse giá trị | Có thể đọc header/payload sau Base64URL decode |
| Claim lộ cho người có bản sao token | Không mặc nhiên hiển thị, **nếu token được thiết kế không nhúng dữ liệu** | Các claim của JWS **không được mã hóa** chỉ vì có chữ ký |
| Xác minh hiệu lực | Thường qua AS introspection hoặc hợp đồng xác minh khác | RS thường verify chữ ký và claims cục bộ |
| Thu hồi trước `exp` | AS có thể trả `active:false` nếu RS thấy trạng thái mới | Cần trạng thái/denylist hoặc cơ chế tương đương nếu muốn chặn sớm |
| Privacy rủi ro chính | Token–identity mapping, introspection, logs/cache | Claims lộ từ token, copy token, logs, claims quá rộng |
| Tính riêng tư mặc định | **Không tự động** | **Không tự động** |

Ví dụ JWT access token **đã được ký nhưng chưa được mã hóa** có payload:

```json
{
  "iss": "https://auth.example.test",
  "sub": "user-123",
  "aud": "https://orders-api.example.test",
  "scope": "orders.read",
  "email": "user@example.test",
  "exp": 1893456000
}
```

Người có bản sao token JWS có thể **đọc claim mà không cần biết khóa ký**, bởi Base64URL là **encoding, không phải encryption**. Chữ ký giúp kiểm **integrity và issuer authenticity** khi verifier thực hiện đúng, nhưng **không giữ bí mật payload**.

**JWE** có thể mã hóa nội dung JWT theo profile thích hợp; vì vậy không được nói “mọi JWT đều đọc được”. Ngược lại, một opaque token bị thiết kế dưới dạng `user-123|tenant-17|secret` hoặc `Base64(email:random)` vẫn **lộ định danh** dù được gọi là “opaque”.

**Quan trọng:** JWT format không quyết định quyền truy cập. RS vẫn phải kiểm chữ ký, issuer, audience, expiration, scope và authorization nghiệp vụ; không tin một JSON payload chưa xác minh.

## 5. Opaque token nên là chuỗi tham chiếu khó đoán, không phải bản ghi người dùng thu nhỏ

Một opaque access token lý tưởng về mặt bảo vệ định danh là **chuỗi khó đoán**, không tiết lộ tên, email, subject, tenant, scope hoặc thời hạn bằng cách nhìn cấu trúc.

```text
Không nên:
  "user@example.test|orders.read|2030-01-01|secret"
  "tenant-17:user-123:session-456"
  BASE64("user@example.test|random")

Tốt hơn về mặt nguyên tắc:
  CSPRNG -> giá trị tham chiếu ngẫu nhiên đủ entropy
  AS lưu trạng thái và metadata ở phía server
  RS tra hiệu lực qua introspection tin cậy
```

**Đừng nhầm “không đọc được” với “được mã hóa”**. Chuỗi chỉ là opaque đối với bên ngoài nếu thiết kế không có các phần giải mã hoặc suy ngược nhận dạng được. Prefix phân loại token như phiên bản định dạng có thể được dùng theo chính sách, nhưng không nên đưa **user ID, email, số điện thoại hoặc tenant ID dễ đọc** vào prefix.

Nếu cần tra cứu token nhanh, AS có thể dùng **HMAC/digest của token để lookup** thay vì đính định danh người dùng trực tiếp vào chuỗi token.

## 6. Bề mặt lộ dữ liệu trong vòng đời opaque token

```mermaid
flowchart LR
    C[OAuth Client] -->|Token request| A[Authorization Server]
    A -->|Opaque access token| C
    C -->|Authorization header| R[Resource Server]
    R -->|Authenticated introspection| A
    A -->|Token / grant lookup| D[(State store)]
    A -->|Minimal metadata| R
    C -. Debug/error/log leak .-> L[Log / APM / SIEM]
    R -. Request log / cache .-> L
    A -. Audit / operational telemetry .-> L
    R --> P[Business data / object authorization]
```

**Token string không chứa email** chỉ giải quyết **một** đường rò. Các nguồn rò khác:

- Token thô ở **Client storage** hoặc crash report.
- Header `Authorization` bị ghi bởi reverse proxy, API gateway, APM.
- AS token store ánh xạ token tới `sub`/Client/grant.
- Introspection response chứa metadata không cần thiết.
- RS cache nguyên response có nhiều PII và không giới hạn TTL.
- SIEM và audit logs giữ token fingerprint cùng route, IP, timestamp trong thời gian dài.
- API nghiệp vụ dựa vào `sub` để trả dữ liệu và có thể lưu liên kết hồ sơ người dùng.

Mọi đường này cần được xem xét theo **vai trò, mục đích sử dụng và thời gian lưu**.

## 7. Những trường nhận dạng có thể xuất hiện trong introspection RFC 7662

Theo **OAuth 2.0 Token Introspection (RFC 7662)**, một response thành công có **`active` là trường bắt buộc**. Các metadata khác **tùy chọn theo chuẩn** và có thể bắt buộc riêng bởi hợp đồng AS–RS:

| Trường | Ý nghĩa thường gặp | Đánh giá riêng tư |
| --- | --- | --- |
| `active` | Token có hoạt động trong ngữ cảnh AS/caller hay không | Không nhận dạng trực tiếp, nhưng tiết lộ trạng thái credential |
| `sub` | Subject gắn với token | Định danh giả danh; có thể liên kết với danh tính thật |
| `username` | Định danh dễ đọc cho resource owner | Có thể là email/tên tài khoản; tránh nếu không cần |
| `client_id` | OAuth Client được token cấp cho | Tiết lộ Client/app liên quan; có thể phục vụ phân quyền |
| `scope` | Quyền/phạm vi đã cấp | Có thể tiết lộ vai trò, chức năng nhạy cảm |
| `aud` | Bên nhận token được định hướng tới | Tiết lộ API/resource được cấp |
| `iss` | Issuer của token | Bộc lộ trust domain; cần cho validation khi hợp đồng đòi |
| `exp` | Thời hạn kết thúc hiệu lực | Metadata an ninh, hỗ trợ TTL |
| `iat` | Thời điểm phát hành | Có thể liên hệ thời điểm hoạt động |
| `nbf` | Thời điểm bắt đầu được sử dụng | Có thể hỗ trợ chính sách thời gian |
| `jti` | Token identifier khi profile cung cấp | Có thể là ID liên kết request/token |
| `token_type` | Loại token theo metadata | Cần để tránh token type confusion khi áp dụng |

**Không có yêu cầu RFC 7662 rằng phải trả `email`, `phone_number`, `birthdate` hoặc địa chỉ**. Nếu profile ứng dụng muốn cung cấp các trường mở rộng này, đó là **quyết định thiết kế** cần đánh giá dữ liệu, phân quyền, mục đích và retention.

**`sub` và `username` không phải từ đồng nghĩa.** `sub` thường là ID chủ thể trong namespace của issuer; `username` có thể dễ đọc và dễ nhận dạng hơn. Không tự coi `sub` là email, cũng không tự coi `username` là định danh an toàn để chia sẻ tới mọi RS.

## 8. Introspection không phải một endpoint “lấy toàn bộ hồ sơ người dùng”

Một RS muốn xử lý `GET /orders/42` có thể chỉ cần:

- Token `active:true`.
- Issuer và audience đúng hợp đồng.
- Scope `orders.read`.
- Một subject reference đúng namespace để áp dụng object authorization.
- Thời hạn `exp` hoặc cơ chế TTL phù hợp.

Nó **không nhất thiết cần** `email`, `address`, `date_of_birth`, số điện thoại hay danh sách toàn bộ nhóm người dùng.

```http
POST /introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <authorized-resource-server-credentials>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=otk_example_access&token_type_hint=access_token
```

Một response đã giảm dữ liệu:

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "aud": ["https://orders-api.example.test"],
  "scope": "orders.read",
  "sub": "orders-user-ref-8b27",
  "exp": 1893456000
}
```

Nếu `orders-api` không dùng `username` hoặc email, **AS không nên trả chỉ để tiện debug**. Metadata trả về cần bám hợp đồng, **không tự mở rộng toàn bộ dữ liệu có sẵn trong user store**.

Ví dụ là thiết kế minh họa: `orders-user-ref-8b27` là một định danh ứng dụng giả định, **không phải định dạng `sub` bắt buộc theo OAuth**.

## 9. Tại sao `sub` có thể gây liên kết hoạt động?

Giả sử AS cấp hai access token cho cùng user:

```text
Token T1 -> orders-api
  sub = user-global-123

Token T2 -> billing-api
  sub = user-global-123
```

Nếu hai RS chia sẻ logs hoặc gửi telemetry tới một bên thứ ba, bên đó có thể liên kết hoạt động **đọc đơn hàng** với hoạt động **thanh toán** qua cùng `sub` — dù chưa biết tên thật. Nếu một kho khác có bảng `user-global-123 → email`, việc ghép dữ liệu có thể tiết lộ danh tính.

**Định danh ổn định giúp hệ thống hoạt động, nhưng cũng tạo khả năng correlation.** Cần đặt câu hỏi:

- Hai RS có thật sự cần biết đây là **cùng một người**?
- Có cần một **subject reference dùng riêng cho từng RS** hay không?
- Khi nào cần liên kết chéo và ai được phép thực hiện?
- Những tổ chức xử lý dữ liệu khác nhau có thể nhìn thấy cùng ID không?

Tránh dùng `email` làm `sub` vì email có thể thay đổi, dễ nhận diện và tạo liên kết rộng. Một ID ngẫu nhiên không hiển thị email thường tốt hơn, nhưng **nếu ổn định trên toàn hệ thống thì nó vẫn có khả năng liên kết**.

## 10. Subject theo từng audience: giảm khả năng liên kết

Một kiến trúc có thể dùng **pseudonymous subject theo Resource Server**:

```text
AS user_internal_id = 8fd5... (chỉ AS biết)

orders-api:
  sub = orders-user-p89a

billing-api:
  sub = billing-user-k42z

AS có mapping được bảo vệ:
  user_internal_id -> orders-sub
  user_internal_id -> billing-sub
```

Lợi ích: nếu chỉ có log của một RS, người đọc **không dễ liên kết** hoạt động với RS khác bằng một `sub` giống hệt. Nhưng cần lưu ý:

1. **Đây là quyết định profile/kiến trúc**, không phải tính năng tự động của mọi OAuth AS.
2. AS phải có mapping đáng tin cho **authorization trên đối tượng**, revoke, incident response và account lifecycle.
3. Không làm thay đổi subject theo mỗi request một cách ngẫu nhiên nếu RS cần một định danh **ổn định trong phạm vi của nó**.
4. Nếu nhiều RS thuộc cùng một **privacy sector** cần chia sẻ danh tính, có thể dùng một pseudonym trong phạm vi sector được phê duyệt.
5. Pseudonym khác nhau **không bảo đảm unlinkability tuyệt đối**: IP, thời gian, Client, hành vi và dữ liệu nghiệp vụ vẫn có thể giúp liên kết.

Trong **OpenID Connect**, khái niệm **pairwise subject identifier** được định nghĩa cho ngữ cảnh OIDC relying parties/sector identifiers. Có thể học nguyên tắc **giảm correlation** từ nó, nhưng không được suy ra rằng OAuth 2.0 opaque introspection tự áp dụng pairwise `sub` cho mọi RS.

## 11. OAuth access token khác OpenID Connect ID token

Một lỗi kiến trúc thường gặp: dùng **ID token** làm **API access token**, hoặc nhồi claims hồ sơ người dùng vào access token chỉ vì Client muốn hiển thị giao diện.

| Artifact | Bên nhận chính | Mục đích | Lưu ý privacy |
| --- | --- | --- | --- |
| **OAuth access token** | Resource Server | Ủy quyền truy cập tài nguyên | Chỉ cung cấp thông tin cần cho authorization ở RS |
| **OpenID Connect ID token** | OpenID Connect Client/Relying Party | Chuyển thông tin sự kiện xác thực danh tính theo OIDC | Có `sub` và các claims theo profile; không phải token để gọi API tùy ý |
| **OIDC UserInfo response** | Client được phép gọi UserInfo Endpoint | Lấy claims người dùng theo scope/consent/policy | Phân quyền và giảm dữ liệu rõ ràng |
| **Refresh token** | Authorization Server | Cấp access token mới theo grant | Không dùng làm định danh công khai hoặc gửi RS |

Nếu giao diện cần tên hiển thị/email, ứng dụng nên dùng **luồng nhận profile có quyền rõ ràng** (chẳng hạn OIDC UserInfo khi áp dụng), thay vì bắt RS nhận email từ mọi API access token.

**OIDC là lớp nhận dạng bổ sung cho OAuth**, không đồng nghĩa mọi OAuth access token chứa user profile. Một flow `client_credentials` có thể hoàn toàn **không đại diện cho người dùng cuối**.

## 12. Tách ba danh tính: subject, Client và Resource Server

Một OAuth token có thể mô tả:

- **`sub`**: chủ thể liên quan tới token, tùy grant/profile.
- **`client_id`**: Client được cấp token.
- **`aud`**: Resource Server hoặc resource mà token hướng tới.

Ví dụ:

```json
{
  "active": true,
  "sub": "orders-user-p89a",
  "client_id": "orders-dashboard",
  "aud": ["https://orders-api.example.test"],
  "scope": "orders.read"
}
```

**Không suy `sub=client_id` hay `client_id=user_id`.** User-bound access token có thể xuất phát từ nhiều Client; Client Credentials token có thể gắn với chính service principal hoặc không có subject người dùng theo profile.

Khi lưu analytics, không tạo mô hình `Client -> một User` một cách mù quáng. Một Client B2B có thể đại diện hàng trăm người, còn một user dùng nhiều Client. Việc trộn các trục này gây **nhận diện sai, liên kết sai và lỗi phân quyền**.

## 13. Issuer và tenant tạo namespace cho định danh

Một `sub` là một giá trị trong **ngữ cảnh issuer/trust domain**. Ví dụ:

```text
Issuer A:
  iss = https://auth-a.example.test
  sub = user-123

Issuer B:
  iss = https://auth-b.example.test
  sub = user-123

Không suy ra đây là cùng một người.
```

Với multi-tenant:

| Thiết kế sai | Hậu quả |
| --- | --- |
| Khóa người dùng chỉ bằng `sub` | Trộn danh tính giữa issuer/tenant |
| Log chỉ `user_id` mà không có issuer context | Liên kết sai các sự kiện từ nguồn độc lập |
| Cache introspection chỉ dùng `sub` | Có thể tái sử dụng metadata cho token/ngữ cảnh khác |
| Dùng tenant ID dễ đọc trực tiếp làm prefix token | Có thể lộ tổ chức, môi trường hoặc đặc tính khách hàng |
| Chia sẻ pseudonym chung nhiều tenant không cần thiết | Mở rộng khả năng correlation |

Tốt hơn: xử lý identity reference theo **issuer + tenant scope + subject pseudonym** dựa trên contract, và chỉ giữ những chiều cần thiết. **Không dùng `sub` đơn lẻ làm bằng chứng phân quyền xuyên issuer**.

## 14. Scope và audience cũng có thể tiết lộ thông tin nhạy cảm

Ngay cả khi không có `sub`, metadata có thể để lộ hoạt động của tổ chức:

```text
scope = "medical.records.read billing.refund hr.payroll.read"
aud   = "https://internal-payroll-api.example.test"
client_id = "employee-benefits-mobile"
```

Các chuỗi trên **không nhất thiết chứa tên người dùng**, nhưng có thể tiết lộ API nhạy cảm, loại workflow, quyền được cấp hoặc quan hệ đối tác.

Giảm lộ:

1. **Audience restriction:** Chỉ cấp token cho resource cần thiết; đừng cấp một token có thể dùng ở toàn bộ API nếu không cần.
2. **Scope tối thiểu:** Chỉ cấp quyền phù hợp request, grant và chính sách.
3. **Introspection theo caller:** RS chỉ được thấy metadata cần để quyết định quyền của RS đó.
4. **Không công bố danh sách quyền toàn tổ chức** trong một token chỉ dùng đọc đơn hàng.
5. **Kiểm scope và audience thực chất tại RS**; không vì muốn ẩn metadata mà bỏ authorization.

**Privacy và authorization hỗ trợ nhau**: ít scope/audience hơn thường giảm cả quyền truy cập bị lạm dụng lẫn lượng metadata bị tiết lộ.

## 15. Introspection theo Resource Server và quyền xem metadata

AS cần bảo vệ **introspection endpoint** bằng xác thực và phân quyền caller. Không phải Client hoặc RS nào biết chuỗi token cũng được nhận toàn bộ metadata.

Một cách chia sẻ tối thiểu:

| Caller được AS xác thực | Token hướng tới | Metadata AS có thể công bố theo policy |
| --- | --- | --- |
| `orders-api` | Audience chứa `orders-api` | `active`, `iss`, `aud`, `scope`, `exp`, subject reference dành cho orders nếu cần |
| `billing-api` | Audience chỉ `orders-api` | Không tiết lộ thông tin riêng không cần thiết; có thể trả `active:false` theo policy |
| `profile-api` | Token được cấp cho profile resource | Chỉ claims đã được phê duyệt cho profile operation |
| Client không được phép introspect | Bất kỳ | Từ chối caller, không cho metadata oracle |
| Security analytics pipeline | Event đã xử lý/redact | Không tự có quyền đọc raw token hay user profile |

RFC 7662 cho phép AS áp dụng chính sách **quyền introspection** và tiết lộ metadata phù hợp. **Không yêu cầu mọi RS nhận cùng một response** hoặc full user profile. Tuy nhiên, mỗi RS phải có hợp đồng đủ thông tin để **xác minh đúng audience, scope, token type và quyền cần thiết**.

### Tránh tạo token enumeration oracle

Nếu một bên trái quyền có thể gửi token bất kỳ và nhận `username`/email của chủ token khi tồn tại, introspection trở thành **dịch vụ tra danh tính**. Cần:

- Xác thực và phân quyền caller.
- Rate limit, audit và xác định token type đúng.
- Trả metadata tối thiểu; không tiết lộ nguyên nhân token inactive cho caller không cần biết.
- Không dùng token value trong đường dẫn URL GET, query hoặc log.

**`active:false` không nhất thiết có nghĩa token không tồn tại**: theo chính sách AS, nó có thể biểu thị token không hoạt động hoặc không được công bố trạng thái trong ngữ cảnh caller. Không tự suy ra thông tin nhạy cảm từ kết quả đó.

## 16. Luồng kiểm tra opaque token với metadata tối thiểu

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant R as orders-api Resource Server
    participant A as Authorization Server
    participant D as Token/grant state
    C->>R: GET /orders/42 + Bearer opaque T1
    R->>A: POST /introspect T1, RS được xác thực
    A->>D: Lookup token digest, grant, audience
    D-->>A: Token state + subject mapping nội bộ
    A->>A: Kiểm caller được xem metadata nào
    A-->>R: active, iss, aud, scope, exp, orders-specific sub
    R->>R: Validate issuer, audience, scope, expiry
    R->>R: Kiểm principal có quyền đơn hàng 42?
    R-->>C: API result hoặc từ chối
```

**Trong sơ đồ, AS không cần gửi email, số điện thoại, địa chỉ hoặc subject nội bộ toàn cục**. Khi RS cần thông tin bổ sung để quyết định quyền, hệ thống phải thiết kế **nguồn dữ liệu đã được phân quyền**, không mặc định lấy full profile từ introspection.

Đối với một token không hợp lệ, AS có thể trả:

```json
{
  "active": false
}
```

**Không trả `sub` hoặc email kèm `active:false` cho một caller không cần biết**. RS phải từ chối request, không tự dùng `scope`/`sub` đã cache trước đó để mở quyền khi trạng thái đáng tin hiện tại là inactive.

## 17. Dữ liệu tối thiểu theo use case: không có một mẫu chung

| Use case | Những trường thường đủ theo hợp đồng | Không nên trả mặc định |
| --- | --- | --- |
| API đọc đơn hàng user-bound | `active`, `iss`, `aud`, `scope`, `exp`, subject reference dành cho orders | Email, tên đầy đủ, số điện thoại, lịch sử đăng nhập |
| Service-to-service batch job | `active`, Client/service identity, `aud`, `scope`, `exp` | Thông tin người dùng cuối không tồn tại |
| API quản lý thanh toán | Như trên + principal reference/phương thức xác minh có đủ quyền | Đầy đủ hồ sơ khách hàng từ AS |
| API chỉ xác minh token kỹ thuật | `active`, audience, token type, expiry và policy fields | `sub` nếu route thực sự không sử dụng |
| OIDC UserInfo | Claims theo scope/consent/policy của endpoint | Không coi là quyền phổ quát cho mọi RS |
| Security incident investigation | Token fingerprint, issuer/Client/RS, sự kiện cần thiết | Raw tokens, toàn bộ user profile, dữ liệu vĩnh viễn |

Một token có thể được sử dụng cho nhiều endpoint trong **cùng RS**; API cần một **contract authorization nhất quán**. Nếu một endpoint cần email vì mục đích nghiệp vụ, có thể lấy qua một API danh tính được phân quyền theo trường cần thiết, thay vì khiến toàn bộ introspection response luôn chứa email.

## 18. Không để token thành “kênh vận chuyển PII” cho tiện lập trình

Một anti-pattern:

```text
AS phát token/metadata:
  email
  phone_number
  full_address
  birthdate
  customer_tier
  internal_staff_notes
  all_roles
  granted_scopes

RS lưu toàn bộ metadata vào session cache
RS gửi tiếp tất cả trường vào downstream service
```

Hậu quả:

- Một RS bị lộ có thể tiết lộ **dữ liệu nhiều hơn scope nhiệm vụ**.
- Metadata có thể **không cập nhật** khi user thay đổi email hoặc hồ sơ.
- Cùng thông tin được nhân bản qua nhiều cache/log/data lake.
- Việc xử lý yêu cầu xóa/sửa dữ liệu khó hơn do nhiều bản sao.

Thiết kế tốt hơn:

1. Token/introspection chứa **bằng chứng ủy quyền tối thiểu**.
2. Dữ liệu hồ sơ được lấy từ **nguồn có thẩm quyền**, có phân quyền theo nghiệp vụ.
3. Từng service chỉ nhận **trường đủ dùng**, thời gian lưu ngắn hợp lý.
4. Quyền truy cập hồ sơ và quyền dùng API được **kiểm tra riêng**.
5. Tránh tạo “shadow profile database” chỉ từ claims được nhân bản.

Không phải lúc nào phải gọi profile service trên mỗi request; có thể cache các trường tối thiểu có phân quyền/TTL phù hợp. Vấn đề là **phân tách mục đích và giới hạn dữ liệu**, không phải “mọi lookup phải online”.

## 19. Sinh opaque token ngẫu nhiên đủ entropy

**Một token không tiết lộ định danh vẫn có thể không an toàn nếu đoán được.** Ví dụ token bằng `user_id + timestamp` có thể không chứa email nhưng thiếu entropy, làm tăng rủi ro đoán token.

Một lựa chọn minh họa trong Node.js:

```javascript
import { randomBytes } from "node:crypto";

function issueOpaqueReference() {
  // 32 bytes = 256 random bits nếu CSPRNG hoạt động đúng.
  // Base64url chỉ là cách biểu diễn an toàn cho token, không mã hóa dữ liệu.
  return randomBytes(32).toString("base64url");
}

const rawAccessToken = issueOpaqueReference();
// Chỉ trả rawAccessToken cho Client qua token endpoint được bảo vệ.
// KHÔNG log token, không đưa vào URL, không lưu vào analytics.
```

AS còn phải áp dụng:

- **TLS** và quy tắc response không cache credential ở nơi không được phép.
- Token **binding** với Client, grant, audience, scope và thời hạn.
- State/lookup bảo vệ integrity, expiry và revocation.
- Giới hạn token length, xử lý malformed input và chống token type confusion.
- Không dùng token ngẫu nhiên của một môi trường làm secret được phép ở môi trường khác chỉ do dùng chung khóa/kho.

**Token không chứa PII là một yêu cầu riêng; token đủ entropy khó đoán là yêu cầu bảo mật credential riêng.** Cả hai đều cần.

## 20. Hash/HMAC token khi lưu: quyền riêng tư và giới hạn

AS có thể lưu **digest lookup** thay vì raw opaque token:

```text
raw_token = CSPRNG()
lookup_digest = HMAC_SHA256(
  lookup_secret,
  domain_separation || raw_token
)

AS lưu:
  lookup_digest, client_id, subject_reference,
  scope, audience, expires_at, revoked_at, grant_id

Không lưu:
  raw_token ở database/log/backup nếu không cần thiết
```

Ví dụ:

```javascript
import { createHmac, randomBytes } from "node:crypto";

function issueAndDigestToken(lookupSecret) {
  const rawToken = randomBytes(32).toString("base64url");
  const lookupDigest = createHmac("sha256", lookupSecret)
    .update("oauth:opaque-access:v1:", "utf8")
    .update(rawToken, "ascii")
    .digest("hex");

  return {
    // rawToken chỉ được trả ở token issuance response qua HTTPS.
    rawToken,
    // lookupDigest dùng làm khóa tra nội bộ AS.
    lookupDigest
  };
}
```

**Không đồng nhất HMAC với mã hóa hai chiều**: chỉ có digest và secret không giúp tái tạo lại raw token một chiều. HMAC không tự bảo vệ **metadata PII** như `subject_reference` nếu database bị đọc; cần phân quyền, mã hóa at rest khi phù hợp và giảm dữ liệu.

**Chìa khóa lookup HMAC phải được bảo vệ** khỏi ứng dụng không cần thiết. Khi xoay khóa, không thể tính digest mới của một token cũ chỉ từ digest cũ nếu không còn raw token; cần key-version strategy, reissue/revoke hoặc chuyển tiếp an toàn.

## 21. Fingerprint phục vụ audit vẫn là dữ liệu có thể liên kết

Không nên log raw access token, nhưng khi điều tra sự cố cần biết **hai request có dùng cùng credential** hay không. Một hệ thống có thể tính **HMAC fingerprint riêng cho telemetry**, khác khóa AS lookup:

```text
token_ref = HMAC(
  telemetry_key,
  "audit:v1" || issuer || tenant || token_type || raw_token
)
```

**Điều kiện thiết kế**:

- Dùng key tách domain và quản lý tại secret manager.
- Chỉ tính fingerprint trong tiến trình tin cậy, có xử lý độ dài/cú pháp token.
- Hạn chế ai được xem/tra fingerprint, mục đích xử lý và thời gian lưu.
- Không đặt fingerprint theo mỗi token vào **metric label cardinality không giới hạn**.
- Nếu nhiều RS không cần liên kết sự kiện của nhau, có thể **tách fingerprint theo RS/trust domain**.
- Không lộ fingerprint công khai trong error response hoặc client-side analytics nếu không cần.

Một fingerprint dài hạn, ổn định trên mọi RS có thể tạo **bộ định danh theo dõi hoạt động** rất mạnh. Đó là lý do **pseudonymization giảm rò credential, không đồng nghĩa xóa toàn bộ rủi ro privacy**.

## 22. Ghi log, tracing và APM: những nơi dễ làm lộ dữ liệu nhất

Các nguồn thường vô tình ghi credential hoặc định danh:

| Bề mặt | Lỗi thường gặp | Kiểm soát |
| --- | --- | --- |
| Reverse proxy access log | Ghi toàn bộ `Authorization` header | Redact header, logging allowlist, access control |
| Error logger | Ghi request body/query có token | Sanitize trước log, không dump input nhạy cảm |
| APM tracing | Auto-capture headers/cookies | Disable capture secret, cấu hình sampling/field allowlist |
| Browser analytics | Đẩy token/user ID làm event property | Không gửi credential, giới hạn identity mapping |
| Mobile crash reports | Đính kèm full session/request state | Redact, chỉ giữ stack/signal cần thiết |
| Support ticket | Sao chép `curl` có token thật | Dùng token giả, cung cấp request ID |
| SQL/debug logs | In `token_digest` và subject mapping | Hạn chế metadata, IAM, retention |
| SIEM/export | Lưu hết introspection response | Log decision/reason code, không log full PII |

Ví dụ event đã được tối giản:

```json
{
  "event_id": "evt-314a",
  "time": "2030-05-01T10:00:00Z",
  "issuer_ref": "primary-issuer",
  "rs_ref": "orders-api",
  "client_ref": "orders-mobile",
  "token_ref": "hmac-fingerprint-internal-only",
  "route_template": "/orders/{id}",
  "decision": "authorized",
  "reason_code": "ACTIVE_SCOPE_AND_OBJECT_ALLOWED",
  "correlation_id": "req-c3d2"
}
```

Tránh log **`/orders/42?email=user@example.test`** nguyên URL nếu hệ thống có thể ghi PII trong path/query. Dùng **route template** và dữ liệu tổng hợp khi đủ.

## 23. Không gửi bearer token trong URL, Referer hoặc redirect

Bearer token trong URL là rủi ro lớn:

```http
GET /orders?access_token=otk_example_secret HTTP/1.1
Host: orders-api.example.test
```

Nó có thể đi vào browser history, reverse proxy log, analytics, crash report hoặc bị lộ qua **Referer** trong một số luồng. Theo **RFC 6750**, truyền bearer token trong URI query là phương thức bị không khuyến nghị và chỉ nên được xét trong những điều kiện hạn chế của profile; thiết kế API hiện đại nên ưu tiên **`Authorization` header qua TLS**, cùng log redaction.

Với **authorization code flow**, tham số `code` xuất hiện ở redirect theo giao thức; đó là một loại credential **khác** access token, phải được bảo vệ bằng **redirect URI, PKCE và chính sách một lần sử dụng**. Đừng vì access token “opaque” mà coi mọi mã/chuỗi liên quan OAuth có thể công khai trong log.

Khi một ứng dụng cần chuyển trạng thái tới browser, dùng **state/nonce được thiết kế đúng mục đích** thay vì nhét token hoặc email vào URL tùy tiện. Không sử dụng `state` như kho chứa hồ sơ người dùng không bảo vệ.

## 24. Cookie, browser storage và mobile storage

Opaque token có thể được lưu ở nhiều nơi. Quyết định privacy/security phụ thuộc Client type và kiến trúc:

- **Browser JavaScript:** Token trong `localStorage` có thể bị script của origin đọc nếu xảy ra XSS; `sessionStorage` cũng không tránh XSS tự động.
- **HttpOnly cookie/BFF:** Có thể giảm việc JS trực tiếp đọc access token khi backend giữ token; vẫn cần bảo vệ CSRF, session fixation, cookie scope, SameSite/Secure và backend storage.
- **Native mobile:** Keychain/Keystore hoặc hệ thống lưu credential an toàn của nền tảng; không log token vào crash report.
- **Server-side confidential Client:** Secret manager/encrypted store với quyền tối thiểu, giới hạn egress, audit; không để token trong source code hoặc environment dump.

Không có câu trả lời một dòng “opaque token nên luôn lưu ở X”. Điều quan trọng là **bên nào có quyền đọc token thô**, liệu attacker có thể sử dụng token nếu nó rò, và **metadata nhận dạng có bị nhân bản theo token** hay không.

Nếu token được **DPoP/mTLS-bound**, bản sao token đơn lẻ có thể khó sử dụng hơn, nhưng **private key, proof, browser origin và dữ liệu introspection vẫn phải được bảo vệ**.

## 25. Cache introspection: metadata tối thiểu, TTL và khả năng liên kết

RS có thể cache introspection để giảm latency và tải AS. Nhưng một response chứa `sub`, email, scope và audience khi được cache trên nhiều RS instance sẽ tạo **nhiều bản sao dữ liệu nhận dạng**.

Những nguyên tắc:

1. **Chỉ cache fields cần cho authorization**, không giữ toàn bộ JSON nếu không cần.
2. **Cache key** gồm token fingerprint an toàn và issuer/RS/tenant/trust context khi ảnh hưởng kết quả.
3. **TTL dương** phải bị giới hạn theo `exp` nếu có, revocation staleness budget và chính sách đồng hồ.
4. **Cache được bảo vệ at rest/in transit**, hạn chế quyền đọc và không dump ra log.
5. **Không gia hạn TTL khi AS timeout**; nếu không xác minh được khi cache hết hạn, RS không cấp quyền.
6. **Invalidation** khi token revoke/issuer bị đình chỉ; tránh giữ subject reference cũ không cần thiết.
7. **Cache dương không đồng nghĩa bỏ object-level authorization** ở mỗi request.

```text
positive_ttl = min(
  configured_max_positive_ttl,
  remaining_token_lifetime_if_known,
  allowed_revocation_staleness,
  privacy_retention_budget,
  other_security_limits
)

if positive_ttl <= 0:
  do_not_cache_positive()
```

**`exp` là optional trong RFC 7662**, nhưng hợp đồng RS có thể bắt buộc. Nếu thiếu `exp`, RS dùng policy TTL bảo thủ đã thống nhất với AS hoặc **không cache**; không lấy thời gian do Client tự khai làm nguồn tin cậy.

TTL ngắn **giảm thời gian lưu**, nhưng không thay thế xóa dữ liệu khỏi log/backups theo retention policy. Còn tùy mã hóa, snapshot, replication và hệ thống observability.

## 26. Revocation, expiration và privacy có quan hệ thế nào?

Khi một access token bị thu hồi:

- **AS** đánh dấu token/grant inactive theo chính sách.
- **RS** phải ngừng chấp nhận token khi introspection hoặc state check phản ánh thay đổi, tùy cache TTL.
- **Client** không còn nên sử dụng token đó và có thể phải xin credential mới theo flow hợp lệ.
- **Token record, cache, audit, logs** có thể vẫn còn dữ liệu được lưu để điều tra và tuân thủ retention.

**Revocation không tự xóa thông tin cá nhân khỏi mọi nơi.** Nó làm token không còn được phép sử dụng, nhưng **bản ghi định danh, audit và backup** phải có chính sách riêng về truy cập, thời gian giữ và xóa.

Ngược lại, khi xử lý yêu cầu xóa/sửa dữ liệu cá nhân, **không được tự xóa bừa token state đang cần xác minh** mà không xét yêu cầu security, chống replay, revocation và tính toàn vẹn authorization. Cần lập bản đồ các bản sao và tìm cách đạt hai mục tiêu: **giảm giữ PII không cần thiết** và **duy trì trạng thái an ninh tối thiểu cần có**.

### Token đã hết hạn còn cần giữ record không?

Có thể giữ **tombstone/digest/metadata tối thiểu** trong giới hạn để phục vụ audit, chống replay, điều tra hoặc đáp ứng nghĩa vụ, thay vì giữ nguyên hồ sơ người dùng. Thời hạn cụ thể là **policy của tổ chức và yêu cầu áp dụng**, không phải một con số chung do RFC 7662 bắt buộc.

## 27. DPoP/mTLS bảo vệ credential nhưng không tự giải quyết quyền riêng tư

**DPoP (RFC 9449)** ràng buộc token với public key thumbprint (`cnf.jkt`) và yêu cầu Client ký proof cho request hiện tại. **mTLS certificate-bound token (RFC 8705)** gắn token với chứng chỉ Client (thường qua `cnf["x5t#S256"]`).

Lợi ích: nếu attacker chỉ lấy **raw sender-bound token**, việc sử dụng lại có thể bị chặn khi không có khóa/chứng chỉ tương ứng.

Giới hạn riêng tư:

- RS/AS vẫn có thể biết `sub`, Client, scope và audience qua introspection.
- Public key thumbprint và cert metadata có thể trở thành **dấu hiệu liên kết** nếu dùng ổn định trong phạm vi rộng.
- DPoP `jti`/`iat`/`htu` cùng telemetry có thể tiết lộ chi tiết hoạt động nếu log quá nhiều.
- Nếu Client bị chiếm **cả token và private key**, sender-binding không bảo vệ được khỏi mọi lạm dụng.
- DPoP proof không đồng nghĩa mã hóa nội dung introspection hoặc user profile.

Vì vậy **sender-constraining là lớp chống lạm dụng credential**, còn **data minimization, metadata disclosure policy và retention** giải quyết quyền riêng tư. Cần cả hai khi threat model yêu cầu.

## 28. Scope/consent không phải giấy phép thu thập vô hạn

Một Client được cấp scope `orders.read` chỉ có quyền theo **định nghĩa scope, audience, grant và policy AS/RS**. Không thể suy ra:

- RS được lấy email, số điện thoại hoặc hồ sơ y tế từ AS nếu không cần.
- Log platform được phép lưu mọi `sub` và địa chỉ IP vô hạn.
- Một đối tác có token của RS A được quyền đọc metadata của RS B.
- Security analytics được quyền tái sử dụng dữ liệu người dùng cho mọi mục đích ngoài bảo mật.

**OAuth scope là công cụ phân quyền**, không tự động thay thế tất cả cơ sở pháp lý, thông báo, sự đồng ý hoặc chính sách bảo vệ dữ liệu áp dụng. Những yêu cầu pháp lý cụ thể phụ thuộc hệ thống, khu vực và loại dữ liệu; cần có đánh giá riêng, tránh tự phát biểu rằng một scope đồng nghĩa với “đã consent mọi mục đích”.

## 29. Quyền hạn và object-level authorization không nên dựa vào PII thô

Để quyết định `GET /orders/42`, RS thường không cần email. Một thiết kế:

```text
Introspection:
  active = true
  iss = configured issuer
  aud = orders-api
  scope = orders.read
  sub = orders-user-p89a

Business authorization:
  order 42 belongs_to = orders-user-p89a
  AND tenant policy allows access
```

Nếu đơn hàng lưu user ID nội bộ khác, RS có thể sử dụng **mapping service có quyền hạn** thay vì trao đổi email qua mọi microservice.

**Không coi `sub` là dữ liệu hoàn toàn vô hại**: nó vẫn liên quan tới danh tính và phải được xử lý theo mục đích. Nhưng việc dùng **subject reference tối thiểu** có thể giảm lộ so với email/số điện thoại và hỗ trợ authorization chính xác.

**Phân quyền trên đối tượng vẫn bắt buộc**: `active:true` và `orders.read` không mặc nhiên cho phép đọc **mọi** đơn hàng của mọi tenant. Privacy breach có thể đến từ lỗi object-level access ngay cả khi token không chứa PII.

## 30. Thiết kế AS: phân quyền introspection metadata theo caller

Mã giả JavaScript minh họa cách **AS** chỉ công bố metadata hợp đồng cho một RS đã được xác thực. Ví dụ không thay thế toàn bộ RFC 7662 implementation.

```javascript
async function buildIntrospectionResponse(rawToken, caller, deps) {
  const rs = await deps.authenticateAndAuthorizeIntrospectionCaller(caller);
  if (!rs) {
    throw new Error("unauthorized_introspection_caller");
  }

  // Lookup trong kho state bằng digest/HMAC, không phải parse opaque token.
  const token = await deps.lookupOpaqueToken(rawToken);
  if (!token || !(await deps.isEffectivelyActive(token))) {
    return { active: false };
  }

  // AS có thể quyết định không tiết lộ token state cho RS này,
  // kể cả khi token đang hoạt động cho một audience khác.
  if (!deps.isIntrospectionVisibleToResourceServer(token, rs)) {
    return { active: false };
  }

  const response = {
    active: true,
    iss: token.issuer,
    aud: deps.allowedAudienceMetadata(token, rs),
    scope: deps.allowedScopeMetadata(token, rs),
    exp: token.expiresAtUnixSeconds
  };

  // Chỉ trả subject reference nếu RS cần xử lý quyền theo user.
  if (rs.needsSubjectReference && token.subjectInternalId) {
    response.sub = await deps.pseudonymForResourceServer({
      issuer: token.issuer,
      subjectInternalId: token.subjectInternalId,
      resourceServerId: rs.id
    });
  }

  // Không mặc định đưa email, username, phone, address...
  return response;
}
```

**Điểm cần kiểm tra khi triển khai thực tế:**

- RS caller auth và quyền introspect phải được thực thi trước khi trả metadata.
- `isEffectivelyActive` phải kiểm expiry, revocation, grant/Client state và ràng buộc token cần thiết.
- `aud`/`scope` được trả phải **trung thực và đủ** cho RS xác minh; không “lọc” theo cách làm token có vẻ được cấp cho audience khác.
- Định danh `sub` theo RS phải có mapping ổn định và an toàn cho quy trình object authorization.
- Nếu RS yêu cầu sender-binding `cnf` theo profile, AS cần cung cấp metadata đủ dùng; **không được ẩn binding rồi làm RS fallback sang bearer**.
- Nếu contract bắt buộc `iss`, `aud`, `exp`, không được bỏ chúng vì mục tiêu privacy mà khiến RS mất khả năng xác minh.
- Lỗi kho state/introspection outage **không được tự chuyển thành `active:true`**.

Mã giả chỉ thể hiện **metadata minimization**; một AS production còn cần rate limit, token type validation, client policy, failure handling, cache/version và kiểm thử privacy.

## 31. Thiết kế RS: validation và giữ dữ liệu tối thiểu

RS cần metadata đủ để quyết định quyền, nhưng không nhất thiết giữ nguyên toàn bộ introspection response trong log/session.

```javascript
async function authorizeOrderRead(rawToken, orderId, deps) {
  const meta = await deps.introspectWithTrustedAS(rawToken);

  if (meta?.active !== true ||
      meta.iss !== deps.expectedIssuer ||
      !deps.audienceContains(meta.aud, deps.expectedAudience) ||
      !deps.hasScope(meta.scope, "orders.read") ||
      !deps.withinLifetime(meta)) {
    return { allowed: false, reason: "token_invalid_or_insufficient" };
  }

  // Nếu subject reference là bắt buộc để xác minh đơn hàng,
  // không cho qua khi field bị thiếu.
  if (typeof meta.sub !== "string" || meta.sub.length === 0) {
    return { allowed: false, reason: "subject_reference_missing" };
  }

  const allowed = await deps.orderPolicyCanRead({
    issuer: meta.iss,
    subjectRef: meta.sub,
    orderId
  });

  // Audit chỉ ghi mã quyết định, Client/RS reference và request ID
  // theo policy; không dump meta, rawToken hay email.
  deps.auditMinimalDecision({ allowed, operation: "orders.read" });
  return { allowed, reason: allowed ? "allowed" : "object_forbidden" };
}
```

**Không dùng `meta.sub` do Client gửi trong request body** thay cho subject từ AS tin cậy. Cũng không tin `sub` từ JWT chưa verify chữ ký/claims.

Ví dụ chưa mô tả introspection caller authentication, sender-binding, cache, timeout và rate limits; những bước đó phải được thực thi bởi `introspectWithTrustedAS` và middleware bao quanh. Trong hệ thống thật cần phân biệt **`active:false`** với **AS outage**, không tự phản hồi 401 cho mọi lỗi hạ tầng.

## 32. Lưu trữ và thời hạn: data minimization không dừng ở token issuance

Hệ thống nên có **data inventory**:

| Nơi lưu | Dữ liệu định danh có thể có | Hướng quản trị |
| --- | --- | --- |
| AS token/grant store | Subject mapping, Client, scope, audience, exp | Chỉ dữ liệu cần validation/revocation, IAM, retention |
| AS backup | Snapshot token metadata và key/cấu hình liên quan | Encrypt, access control, backup retention, recovery procedure |
| RS introspection cache | Subject pseudonym, scope, exp, binding `cnf` | TTL ngắn, field allowlist, invalidation |
| Reverse proxy logs | Route, IP, header/request metadata | Redact auth header, hạn chế PII trong path/query |
| APM/SIEM | Token fingerprint, subject refs, event context | Pseudonymize, purpose limit, retention và audit |
| Client local storage | Raw access/refresh token hoặc session cookie | Secret storage, XSS/CSRF controls theo loại Client |
| Business database | Mapping subject ↔ record/customer | Object authorization, data minimization, lifecycle riêng |
| Data warehouse | Event aggregates, nhiều ID có thể join | Hạn chế joins, access permissions, tổng hợp hóa |

**Không có retention 7, 30 hay 90 ngày áp dụng chung cho mọi token và logs.** Cần phân loại theo threat model, yêu cầu kinh doanh, nghĩa vụ pháp lý, khả năng điều tra và mức độ nhận diện.

Việc xóa `sub` khỏi introspection **không tự xóa** `sub` trong bản sao cũ, data lake hoặc backup. Cần quy trình inventory, retention/deletion và kiểm tra hiệu lực.

## 33. Privacy threat model: ai có thể liên kết điều gì?

Một mô hình privacy cần xét **khả năng nhận diện (identifiability)** và **khả năng liên kết (linkability)** cùng với nguy cơ lộ credential.

```mermaid
flowchart TD
    T[Opaque token T1]
    T --> A[AS mapping: subject/client/grant]
    T --> R[RS introspection metadata]
    T --> L[Token fingerprint in logs]
    A --> I[Internal identity record]
    R --> O[Business object access]
    L --> H[Timestamp/IP/route history]
    I --> P[Direct identity if mapping is available]
    O --> Q[Activity by pseudonymous principal]
    H --> Q
    P -. Additional data joins .-> Q
```

Những câu hỏi thực tế:

1. **Bên ngoài** có thể suy user/tenant từ cấu trúc token không?
2. **RS A** có thể nhìn `sub` và kết nối tới `RS B` dù không cần thiết không?
3. **Log operator** có thể liên kết `token_ref` với IP và hành động trong bao lâu?
4. **Đối tác bên thứ ba** có thể lấy metadata introspection ngoài audience được ủy quyền không?
5. **Nhân viên nội bộ** có thể tra subject mapping nếu không thuộc trách nhiệm không?
6. **Kẻ tấn công có dump database** lấy được raw token hay chỉ digest và metadata?
7. **Dữ liệu hồ sơ** có được giữ trong token cache sau khi đã hết mục đích không?
8. **Khi sự cố xảy ra**, audit có đủ chứng cứ mà không cần raw token không?

Một hệ thống đạt bảo mật bearer token nhưng vẫn có thể **xâm phạm quyền riêng tư** nếu ai cũng được join lịch sử hoạt động bằng ID ổn định. Ngược lại, xóa hết subject references có thể **làm mất khả năng kiểm quyền trên bản ghi**. Cần thiết kế hai mục tiêu cùng lúc.

## 34. Case study: orders-api và billing-api chia sẻ một Authorization Server

Giả sử kiến trúc:

- AS `auth.example.test` phát opaque access token cho Client `shop-mobile`.
- `orders-api` xử lý đơn hàng, `billing-api` xử lý thanh toán.
- RS kiểm tra token qua introspection; audit được đẩy tới SIEM tập trung.
- Ban đầu AS trả **`sub=user-global-123` và `email=user@example.test` cho cả hai RS**.

### Vấn đề

Một đội vận hành SIEM có thể join mọi request của cùng user giữa **mua hàng** và **thanh toán** qua `sub`/email. Nếu log bị lộ, người đọc có thể dựng lại hành vi người dùng. Tệ hơn, nếu SIEM ghi raw `Authorization`, attacker có thể thử sử dụng token còn hạn.

### Thiết kế lại

1. **AS phát opaque token đủ entropy**, không chứa email/tenant ID dễ đọc.
2. **Audience-specific token** cho từng API khi luồng cần; không gửi token orders tới billing.
3. Introspection `orders-api` chỉ trả `active`, issuer, audience, scope, exp và **orders-specific subject reference**.
4. Introspection `billing-api` chỉ trả metadata cần cho billing và **billing-specific subject reference** theo mapping của AS.
5. Không gửi email trong introspection nếu RS không cần; hồ sơ lấy qua endpoint business được phân quyền khi cần.
6. **SIEM** giữ request ID, quyết định và fingerprint HMAC với phạm vi/retention rõ; tránh join toàn hệ thống bằng một ID chung nếu không có use case bảo mật chính đáng.
7. RS cache metadata tối thiểu, TTL hữu hạn; invalidate khi revoke.
8. Cả hai RS vẫn **kiểm object-level authorization**, không coi `orders.read`/`billing.read` là quyền đọc mọi record.

### Khi cần tương quan sự cố liên hệ hai dịch vụ

Security team có thể dùng một **identity correlation service có quyền hạn và audit**, thay vì để mọi RS/log operator có sẵn một global subject ID. Bên điều tra chỉ được link cross-service khi có mục đích, quyền và cơ chế giám sát đã được phê duyệt.

**Không hứa unlinkability tuyệt đối**: hành vi, thời gian, IP và những trường nghiệp vụ khác vẫn có thể làm liên kết được; phương án giảm **liên kết dễ dàng qua một ID dùng chung**.

## 35. Ma trận kiểm thử privacy và token security

| Trường hợp | Kỳ vọng |
| --- | --- |
| Opaque token phát từ AS | Không chứa email, tên, phone, global user ID dễ đoán |
| Token được Base64URL decode | Không tạo ra user profile do token không nhúng PII |
| Token được tạo bằng `user_id+timestamp` | Bị loại khỏi thiết kế do dễ đoán/linkable |
| Token từ CSPRNG 32 byte | Có entropy phù hợp và không chứa thuộc tính người dùng |
| DB chỉ có digest/HMAC | Không có raw bearer token tại rest theo thiết kế |
| DB bị đọc trái phép | Đánh giá metadata PII còn lộ dù không có raw token |
| RS không cần email | Introspection không trả email cho caller đó |
| RS cần `sub` để kiểm đối tượng | Trả subject reference phù hợp, không lộ full profile |
| `orders-api` introspect token chỉ dành cho `billing-api` | Không được nhận dữ liệu tùy ý về subject/token đó |
| Caller không được phép introspect | Không nhận token metadata qua endpoint |
| AS trả `active:false` | Không tiết lộ subject/email không cần thiết, RS từ chối |
| Introspection thiếu `aud` theo hợp đồng bắt buộc | RS không tự đoán audience để cấp quyền |
| Introspection thiếu `cnf` khi route bắt buộc sender binding | RS không fallback bearer |
| Hai issuer có `sub` giống nhau | Không trộn danh tính hoặc cache |
| Hai RS dùng ID riêng | Không join dễ dàng bằng global `sub` nếu không được phép |
| Subject pseudonym đổi ngoài kế hoạch | Mapping/authorization không cấp quyền sai user |
| Cùng token gửi nhiều lần | Không coi bearer access token bình thường là refresh replay |
| Sender-bound token bị sao chép không có khóa | RS từ chối khi binding được thực thi đúng |
| `Authorization` header đi qua gateway | Không bị ghi trong access log/APM |
| Token xuất hiện trong URL/query | Kiểm thử lint/security gateway phát hiện và loại |
| Client crash report | Không chứa raw token/secret hoặc full profile |
| Cache introspection | Chỉ lưu allowlisted fields, TTL, có invalidation |
| AS timeout và cache đã hết TTL | RS không cấp quyền, không dùng stale profile |
| RS thiếu scope | Từ chối dù subject/email hợp lệ |
| RS thiếu object entitlement | Từ chối dù token active và scope đúng |
| Token hết hạn/revoked | Không được tiếp tục cấp quyền; privacy cache theo retention |
| Subject mapping bị xóa/sửa | Kiểm tính nhất quán, không trả sang người dùng khác |
| Metrics có nhiều token | Không dùng raw token/fingerprint làm label cardinality vô hạn |
| Analytics cross-tenant | Không link dữ liệu giữa tenant không cần thiết |
| Export audit cho incident | Chỉ các trường cần thiết, có RBAC và audit truy cập |
| Backup retention | Có lịch xóa/khả năng phục hồi phù hợp yêu cầu |
| Client Credentials token | Không tự gắn user PII khi không có user subject |
| JWT JWS chứa email | Kiểm thử phát hiện claim PII không cần thiết trước phát hành |

**Kiểm thử không chỉ là “xác nhận token không đọc được”**. Cần **unit test**, **contract test AS–RS**, kiểm log/APM thực tế, kiểm cache/backup và **thử khả năng liên kết qua ID giữa các RS**. Những kết quả đó mới cho biết dữ liệu nhận dạng có bị phơi ra hoặc nhân bản không.

## 36. Các hiểu lầm thường gặp

1. **“Opaque token nghĩa là không liên quan danh tính.”** Sai: AS thường ánh xạ token tới subject/grant.
2. **“JWT được ký nên không ai đọc được email trong payload.”** Sai với JWS: chữ ký không mã hóa payload.
3. **“Base64 là mã hóa an toàn PII.”** Sai: Base64/Base64URL chỉ là encoding.
4. **“Bỏ email nhưng để global user ID ở mọi RS là hoàn toàn ẩn danh.”** Không: ID có thể liên kết và được ánh xạ lại.
5. **“`sub` trong mọi issuer có thể coi là cùng người.”** Sai: issuer/trust domain là một phần namespace.
6. **“`username` và `sub` luôn giống nhau.”** Không, chúng có vai trò khác nhau.
7. **“RFC 7662 yêu cầu introspection trả email và user profile.”** Sai: `active` bắt buộc, các trường kia tùy chọn/extension theo profile.
8. **“RS được quyền introspect thì đương nhiên được xem mọi metadata của mọi token.”** Không: AS cần caller authorization/disclosure policy.
9. **“Dữ liệu scope/audience không phải privacy concern vì không có tên người.”** Sai: có thể tiết lộ quyền và hoạt động nhạy cảm.
10. **“Token của Client Credentials luôn có `sub` người dùng cuối.”** Không; có thể đại diện service principal.
11. **“OAuth access token có thể dùng thay ID token cho giao diện đăng nhập.”** Không nên; chúng khác audience/mục đích.
12. **“Pairwise `sub` được OAuth introspection áp dụng tự động.”** Không: cần profile/mapping riêng; OIDC định nghĩa pairwise trong ngữ cảnh của nó.
13. **“HMAC token digest xóa hết rủi ro PII trong database.”** Không: metadata người dùng vẫn có thể lộ.
14. **“Token fingerprint không phải dữ liệu liên kết vì không chứa email.”** Sai: nó liên kết các request.
15. **“Chỉ cần không log token ở RS; AS và proxy cứ log đầy đủ.”** Sai: đường rò có thể ở mọi hop.
16. **“Token hết hạn hoặc revoke là dữ liệu tự biến mất khỏi cache và backup.”** Không: cần retention/invalidation.
17. **“DPoP/mTLS giúp user ẩn danh với RS.”** Không: sender binding bảo vệ trình token, không xóa identity metadata.
18. **“Thêm email vào introspection giúp authorization luôn chính xác hơn.”** Không: một subject reference tối thiểu có thể đủ và giảm lộ.
19. **“Scope `orders.read` cho phép RS đọc mọi đơn hàng không cần object check.”** Sai: còn tenant/ownership.
20. **“Đổi `sub` liên tục là tối ưu privacy.”** Không nếu phá mapping và object authorization.
21. **“Có scope/consent là được lưu dữ liệu hành vi mãi mãi.”** Không; mục đích và retention cần đánh giá độc lập.
22. **“AS outage thì nên lấy subject từ Client khai để giữ uptime.”** Sai: không có bằng chứng tin cậy không được cấp quyền.

## 37. Câu hỏi tự kiểm tra

1. Một opaque token ngẫu nhiên không chứa email vẫn có thể là dữ liệu liên quan danh tính như thế nào?
2. Định danh trực tiếp, định danh gián tiếp và bearer credential khác nhau ra sao?
3. Vì sao JWT JWS có thể lộ `email` dù chữ ký hợp lệ? JWE khác gì?
4. Những loại PII nào không nên nhúng vào giá trị opaque token?
5. Token ngẫu nhiên CSPRNG khác token tạo từ user ID và timestamp về cả security lẫn privacy như thế nào?
6. RFC 7662 bắt buộc field gì? `sub`, `username`, `aud`, `exp` có bắt buộc theo chuẩn không?
7. RS đọc đơn hàng có thể cần metadata nào, và vì sao thường không cần email?
8. Vì sao `sub` ổn định trên nhiều RS có thể gây correlation dù không lộ tên thật?
9. Hãy thiết kế hai subject pseudonym cho `orders-api` và `billing-api` cùng trỏ tới một user nội bộ.
10. Subject mapping theo RS có những yêu cầu consistency nào khi revoke hoặc kiểm quyền trên bản ghi?
11. Pairwise subject của OIDC khác yêu cầu mặc định của OAuth opaque token như thế nào?
12. `sub`, `client_id` và `aud` là ba vai trò khác nhau ra sao?
13. Một access token `client_credentials` có nhất thiết có user `sub` không?
14. Vì sao một client ID hoặc scope cũng có thể tiết lộ thông tin nghiệp vụ nhạy cảm?
15. AS làm gì để tránh introspection trở thành token enumeration hoặc user lookup oracle?
16. Khi có `active:false`, RS được phép lấy `sub` đã cache từ trước để tiếp tục cấp quyền không?
17. HMAC digest cho token lookup và fingerprint HMAC cho telemetry khác nhau ở mục đích nào?
18. Vì sao token fingerprint ổn định vẫn cần RBAC, retention và purpose limitation?
19. Những nơi nào thường vô tình ghi `Authorization` header và cách giảm thiểu?
20. Vì sao access token trong URL/query có thể làm lộ qua logs, history hoặc Referer?
21. Cookie HttpOnly/BFF và browser localStorage có đánh đổi bảo mật gì?
22. DPoP/mTLS ngăn được kiểu lộ token nào và không giải quyết privacy metadata nào?
23. Cache introspection nên lưu những field nào và ràng buộc TTL theo gì?
24. Revoke token có đồng nghĩa xóa dữ liệu chủ thể khỏi SIEM và backups không?
25. Với API có scope hợp lệ nhưng truy cập sai tenant, RS cần kiểm thêm gì?
26. Hãy lập data inventory cho AS state store, RS cache, APM và audit.
27. Hãy thiết kế một contract introspection riêng cho RS chỉ đọc đơn hàng, không tiết lộ hồ sơ.
28. Khi AS timeout, tại sao không nên nhận `sub` do Client tự gửi như một workaround?
29. Làm sao phát hiện một JWT access token bị nhúng PII không cần thiết trước release?
30. Trong case study `orders-api` và `billing-api`, privacy cải thiện ở những lớp nào mà không làm mất object authorization?

**Ghi nhớ:** **Dữ liệu nhận dạng trong token** không chỉ là email, họ tên hay số điện thoại. **`sub`, Client/tenant reference, token fingerprint, scope, audience và log hành vi** cũng có thể tạo khả năng nhận diện hoặc liên kết. **Opaque access token** nên là chuỗi tham chiếu **ngẫu nhiên, khó đoán, không nhúng PII**, trong khi **JWT JWS có payload đọc được nếu chỉ được ký mà không mã hóa**. Với **introspection RFC 7662**, AS phải **xác thực và phân quyền RS caller, chỉ công bố metadata cần thiết**; RS vẫn phải kiểm **`active`, issuer, audience, scope, thời hạn, sender-binding khi có và quyền trên tài nguyên**. Dùng **pseudonym theo phạm vi phù hợp, token hashing/HMAC at rest, log redaction, cache TTL/invalidation, retention và privacy threat modeling** để giảm lộ/khả năng liên kết. **Giữ kín token và giảm PII là hai yêu cầu bổ sung nhau, không thay thế nhau.**
