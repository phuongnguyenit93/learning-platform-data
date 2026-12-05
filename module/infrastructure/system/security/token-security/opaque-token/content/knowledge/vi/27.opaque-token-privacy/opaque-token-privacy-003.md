# Metadata introspection và quyền riêng tư trong OAuth 2.0 opaque access token

> **Chương:** Privacy  
> **Bài học:** Metadata introspection  
> **Bối cảnh:** OAuth 2.0 với opaque access token, Authorization Server (AS), Resource Server (RS), Token Introspection theo RFC 7662 và yêu cầu kiểm scope, audience, thời hạn, thu hồi, caching, khả năng chịu lỗi.  
> **Mục tiêu:** Hiểu metadata introspection tiết lộ thông tin gì; kiểm soát **ai được truy vấn token nào**, **RS nào được nhìn trường nào**, cách sử dụng định danh giả danh theo dịch vụ, giảm rò liên kết người dùng giữa API, bảo vệ log/cache và duy trì quyết định authorization an toàn.

## 1. Metadata introspection là gì?

**Token introspection** là cơ chế để một thành phần được phép, thông thường là Resource Server, hỏi Authorization Server về trạng thái và thông tin liên quan đến một OAuth token. [RFC 7662](https://www.rfc-editor.org/rfc/rfc7662.html) định nghĩa endpoint nhận token và trả một đối tượng JSON có trường bắt buộc `active` cùng những metadata tùy chọn.

Trong hệ thống **opaque access token**, chuỗi token thường không chứa claim mà client hoặc RS có thể đọc trực tiếp. AS lưu trạng thái token/grant và trả metadata cần thiết khi RS introspect. Ví dụ:

```json
{
  "active": true,
  "client_id": "storefront-web",
  "sub": "subject-for-orders-7c4",
  "scope": "orders:read",
  "aud": ["https://api.example.com/orders"],
  "iss": "https://auth.example.com",
  "exp": 1893492900
}
```

RS dùng dữ kiện này để quyết định request có được tiếp tục hay không. **Nhưng response đó cũng làm lộ thông tin về authorization context**, ví dụ chủ thể, client được cấp token, tài nguyên, quyền được phê duyệt và thời điểm hoạt động.

Vấn đề riêng tư nằm ở chỗ: **Một RS cần biết token có quyền gọi API của mình không; RS không nhất thiết cần biết toàn bộ danh tính, toàn bộ scope hay những dịch vụ khác mà token được cấp cho.**

> **Nguyên tắc:** Opaque token giúp tách nội dung token khỏi client và các bên quan sát chuỗi token, nhưng **không tự làm metadata introspection trở nên riêng tư**. Quyền xem metadata phải được AS kiểm soát riêng.

## 2. Ba lớp dữ liệu phải phân biệt

Trong một request truy cập API có ít nhất ba loại thông tin:

| Lớp | Ví dụ | Ai nên nhìn thấy? |
| --- | --- | --- |
| **Raw access token** | Chuỗi opaque `T` | Client giữ token, RS nhận token, AS nhận khi introspect; không đưa vào log |
| **Metadata của token** | `active`, `sub`, `client_id`, `scope`, `aud`, `exp` | Chỉ RS/caller được phép và chỉ các trường cần cho nhiệm vụ |
| **Dữ liệu nghiệp vụ** | Đơn hàng, hóa đơn, số dư, lịch sử giao dịch | Thành phần đã được authorization nghiệp vụ cho phép |

Một hệ thống có thể bảo vệ tốt raw token nhưng vẫn làm lộ dữ liệu qua introspection nếu trả tên người dùng, email hoặc toàn bộ scope cho mọi RS.

Ví dụ không mong muốn:

```json
{
  "active": true,
  "username": "alice@example.com",
  "sub": "global-person-42",
  "scope": "orders:read billing:read health:read",
  "aud": [
    "https://api.example.com/orders",
    "https://api.example.com/billing",
    "https://api.example.com/health"
  ],
  "customer_tier": "sensitive-internal-category"
}
```

Ngay cả khi RS Orders không gọi API Health, response này cho phép nó suy ra **sự tồn tại của những quyền/quan hệ khác** và có thể liên kết người dùng với các dữ liệu từ hệ thống khác.

Thiết kế tốt phải dựa vào **need-to-know**: AS chỉ trả thông tin mà RS thực sự cần để xác minh token và thực hiện authorization.

## 3. Luồng introspection và ranh giới tin cậy

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant O as Orders Resource Server
    participant AS as Authorization Server
    participant S as Token / Grant State

    C->>O: GET /orders/123 + Bearer opaque T
    O->>AS: POST /introspect(token=T) + credential của Orders RS
    AS->>AS: Xác thực Orders RS và quyền introspect
    AS->>S: Tra T, grant, expiry, revocation, audience
    S-->>AS: Token record và các metadata nội bộ
    AS->>AS: Lọc claim theo Orders RS + policy
    AS-->>O: active=true, scope=orders:read, sub giả danh
    O->>O: Kiểm audience, scope, owner, tenant, ACL
    O-->>C: Response nếu được phép
```

**Chủ thể thực hiện introspection là RS**, không phải OAuth client đã nhận access token. Nếu RS dùng client credentials hoặc một access token riêng để gọi AS, credential đó là **quyền truy vấn introspection**, không được xem như token của người dùng.

Các ranh giới:

1. Client giữ token và gửi tới RS qua kênh được bảo vệ.
2. RS chỉ biết token vừa nhận và các thông tin nghiệp vụ cần thiết.
3. AS là nguồn dữ liệu có thẩm quyền để tìm token/grant/authorization context.
4. AS kiểm **danh tính và quyền truy vấn** của RS trước khi trả metadata.
5. AS lọc response dựa trên **RS nào đang hỏi** và **token nào đang được hỏi**.
6. RS chỉ dùng metadata đã được phép xem; không phát tán nguyên response cho browser hoặc downstream service.

**Introspection không phải user profile API.** Việc RS được phép hỏi `active` không mặc nhiên cho nó quyền đọc email, số điện thoại, nhóm khách hàng, lịch sử đăng nhập hoặc mọi role nội bộ của chủ thể.

## 4. Các trường của RFC 7662: trường nào bắt buộc?

[RFC 7662 Mục 2.2](https://www.rfc-editor.org/rfc/rfc7662.html#section-2.2) định nghĩa `active` là **bắt buộc**; nhiều trường còn lại là **tùy chọn**.

| Trường | Trạng thái theo RFC 7662 | Ý nghĩa | Rủi ro riêng tư |
| --- | --- | --- | --- |
| `active` | REQUIRED | Token đang được coi là usable theo AS và ngữ cảnh | Tiết lộ trạng thái tồn tại/hiệu lực nếu không hạn chế caller |
| `scope` | OPTIONAL | Danh sách quyền của token, chuỗi phân cách dấu cách | Tiết lộ các nghiệp vụ, hệ thống hoặc vai trò |
| `client_id` | OPTIONAL | OAuth client đã yêu cầu token | Tiết lộ tích hợp/đối tác mà người dùng dùng |
| `username` | OPTIONAL | Định danh dễ đọc của resource owner | Có thể là email/username, dễ liên kết cá nhân |
| `token_type` | OPTIONAL | Loại token, ví dụ Bearer | Một phần contract kiểm loại token |
| `exp` | OPTIONAL | Unix timestamp hết hạn | Tiết lộ thời gian sống/session behavior |
| `iat` | OPTIONAL | Unix timestamp cấp token | Tiết lộ thời điểm hoạt động |
| `nbf` | OPTIONAL | Thời điểm token bắt đầu usable | Tiết lộ lịch kích hoạt |
| `sub` | OPTIONAL | Định danh chủ thể liên quan token | Có thể là ID toàn cục, tạo khả năng theo dõi đa dịch vụ |
| `aud` | OPTIONAL | Đối tượng nhận token dự kiến | Tiết lộ các protected resources |
| `iss` | OPTIONAL | Authorization Server/issuer | Có thể liên quan cấu trúc trust/tenant |
| `jti` | OPTIONAL | Định danh token | Cho phép liên kết log/truy vấn giữa dịch vụ nếu dùng chung |
| Trường mở rộng | Theo profile/extension | `cnf`, tenant, roles hoặc metadata khác | Có thể làm lộ thông tin vượt nhu cầu RS |

**OPTIONAL không có nghĩa “nên trả tất cả nếu có trong DB”.** Một RS cần `aud` và `scope` cho authorization không có nghĩa nó cần `username`, `iat` và `jti`.

Ngược lại, **minimization không được làm mất dữ kiện an ninh bắt buộc theo contract**. Nếu RS chỉ có thể cho phép khi kiểm đúng audience/scope/binding, thiếu dữ kiện không phải lý do bỏ qua kiểm tra.

## 5. `active` là kết quả kiểm trạng thái, không phải lệnh cấp mọi quyền

Một token có thể active theo AS nhưng vẫn **không đủ quyền** cho endpoint cụ thể.

Ví dụ:

```json
{
  "active": true,
  "scope": "orders:read",
  "aud": ["https://api.example.com/orders"],
  "exp": 1893492900
}
```

Kết quả này **không** cho phép mọi hành động tại Orders API:

- `POST /orders` có thể yêu cầu `orders:write`.
- `GET /orders/other-user` cần kiểm owner/tenant.
- Một số thao tác đòi consent hoặc policy nghiệp vụ bổ sung.
- RS vẫn phải kiểm issuer, thời gian, token type và sender binding nếu cấu hình yêu cầu.

**`active:true` không đồng nghĩa xác thực danh tính người dùng bằng tất cả metadata có trong AS.** Nó cũng không thay thế việc so khớp access token với **RS hiện tại**.

Về riêng tư, giới hạn metadata không làm yếu authorization nếu AS/RS phân chia trách nhiệm rõ: AS kiểm token/grant và quyền introspect; RS kiểm API-specific permissions bằng những trường tối thiểu cần thiết.

## 6. `active:false` và nguyên tắc không tiết lộ lý do

Theo RFC 7662, nếu **introspection request được phép thực hiện** nhưng:

- Token không tồn tại.
- Token đã hết hạn.
- Token đã bị thu hồi.
- Token không hợp lệ trong ngữ cảnh.
- RS **không được phép introspect token cụ thể**.

AS phải trả kết quả introspection với `active:false`.

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active":false}
```

RFC 7662 **SHOULD NOT** bổ sung metadata về token inactive, kể cả lý do inactive. Đây là một biện pháp giảm tiết lộ trạng thái nội bộ.

**Không trả các response công khai kiểu:**

```json
{
  "active": false,
  "reason": "revoked_by_customer",
  "sub": "customer-42",
  "revoked_at": "2030-01-01T10:15:00Z",
  "last_used_ip": "203.0.113.19"
}
```

Một RS không có quyền xem token cụ thể cũng không nên biết token đó thuộc ai hoặc đã được revoke bởi lý do gì. Audit nội bộ có thể giữ reason code với phân quyền riêng; public introspection response nên tối thiểu.

**Lưu ý chính xác về mức bắt buộc:** `active:false` là **MUST** cho request introspection được phép nhưng token không usable/không được tiết lộ; không gửi thêm claims là **SHOULD NOT**, không phải câu chữ `MUST NOT` tuyệt đối trong RFC.

## 7. Phân biệt caller không được xác thực với token bị từ chối introspection

Hai tình huống không được trộn:

| Tình huống | Ví dụ | Phản hồi theo RFC 7662 |
| --- | --- | --- |
| RS gửi credential introspection sai/không đủ quyền gọi endpoint | `Authorization` của RS sai | Lỗi xác thực/phân quyền endpoint, ví dụ HTTP `401` |
| RS đã được phép gọi introspection, token không tồn tại | Hỏi chuỗi T không có trong AS | HTTP `200 {"active":false}` |
| RS đã được phép gọi introspection nhưng không được xem T cụ thể | Billing RS cố hỏi token chỉ dành cho Orders | HTTP `200 {"active":false}` |
| Token đã revoked/expired | Token T từng hợp lệ nhưng giờ inactive | HTTP `200 {"active":false}` |
| RS được phép và token hợp lệ cho RS đó | Metadata được AS chọn lọc | HTTP `200 {"active":true,...}` |

Nếu AS trả `401` vì credential RS sai, **RS không được ghi log “user token revoked”** hoặc coi đây là bằng chứng token người dùng inactive. Đây là lỗi hạ tầng/credential giữa RS và AS.

Nếu AS trả `200 {"active":false}`, RS từ chối access token mà không cần biết nó bị revoke, không tồn tại hay bị AS ẩn vì policy.

Việc phân biệt này giúp giảm **token enumeration** và giảm lượng thông tin AS cung cấp cho caller.

## 8. Xác thực RS và quyền được truy vấn introspection

Introspection endpoint là một **API bảo mật**, không phải endpoint công khai để ai biết token cũng lấy được thông tin người dùng.

[RFC 7662 Mục 4](https://www.rfc-editor.org/rfc/rfc7662.html#section-4) yêu cầu AS **xác thực protected resources** cần truy cập introspection và **nên** chỉ cho phép protected resources được ủy quyền riêng gọi endpoint.

Các phương thức có thể dùng theo triển khai:

- OAuth client authentication cho RS, ví dụ `client_secret_basic`, `private_key_jwt` hoặc mTLS.
- Một access token **riêng** được cấp để gọi introspection, với quyền hạn phù hợp.
- HTTP authentication/transport identity khác được AS chấp nhận.

Dù dùng phương thức nào, cần xác định:

1. **Ai** đang gọi? Một RS instance hay OAuth client được cấp quyền introspect?
2. Caller được xem **loại token** nào?
3. Caller được xem token của **audience/resource/tenant** nào?
4. Caller được xem **trường metadata** nào?
5. Caller được gọi với **tần suất** và hạn mức nào?
6. AS có thể **thu hồi/quay vòng** credential của caller không?
7. Quyền introspection có tách khỏi quyền lấy token cho chính caller không?

**`client_id` trong response** là client mà access token được cấp cho; nó **không** tự là ID của RS đang introspect. Trộn hai định danh này có thể phá kiểm quyền và làm lộ metadata sang client khác.

## 9. Cần hai lớp phân quyền: quyền hỏi token và quyền xem trường

Một thiết kế riêng tư cần kiểm hai câu hỏi độc lập:

**A. Caller có được introspect token T không?**

Ví dụ RS Orders chỉ được introspect token có audience Orders, thuộc issuer và tenant được phép.

**B. Caller được xem những trường nào?**

Ví dụ RS Orders có thể cần `sub` giả danh, `scope` Orders, `aud` Orders và `exp`. Nó không cần `username` thật, scope Health hoặc `last_login_location`.

```mermaid
flowchart TD
    R[RS request introspection] --> AUTH{Caller authenticated + authorized?}
    AUTH -->|Không| E[401 hoặc lỗi endpoint phù hợp]
    AUTH -->|Có| T{Token exists, usable, allowed for caller?}
    T -->|Không| F[200 active=false]
    T -->|Có| P[Project metadata theo RS + tenant + policy]
    P --> M[200 active=true + minimum needed fields]
```

Một AS chỉ kiểm “đúng client secret” rồi trả nguyên token record cho mọi RS sẽ dễ tạo **metadata overexposure**.

**Lọc quyền truy vấn trước, lọc metadata sau.** Không dùng filtering trường để hợp thức hóa một RS vốn không được phép biết token đó tồn tại.

## 10. Phân loại metadata theo độ nhạy và mục đích

Một bảng phân loại tham khảo:

| Dữ liệu | Mục đích thường hợp lệ | Mức rủi ro nếu chia sẻ rộng |
| --- | --- | --- |
| `active` | Quyết định token usable không | Có thể bị dùng để dò token nếu endpoint hở |
| `scope` đã lọc theo RS | Kiểm permission của API hiện tại | Có thể suy ra hành động/quan hệ nghiệp vụ |
| `aud` của RS hiện tại | Ngăn token dùng sai resource | Toàn bộ danh sách audience có thể lộ topology |
| `exp` | Giới hạn lifetime/caching | Tiết lộ thời điểm phiên hết hạn |
| `iss` | Kiểm nguồn tin cậy và tenant issuer | Có thể lộ domain/tenant/AS topology |
| `client_id` | Áp policy theo client được cấp token | Có thể tiết lộ app/đối tác mà người dùng đang dùng |
| `sub` giả danh theo RS | Gắn với owner/tenant/ACL | Vẫn là persistent identifier, có thể liên kết trong RS |
| `username` / email | Hiển thị hoặc tìm user khi thật sự cần | Dễ định danh trực tiếp và kết hợp dữ liệu |
| `iat` / `nbf` | Kiểm thời gian/sự kiện tùy policy | Tiết lộ thời điểm hoạt động |
| `jti` | Dedupe/audit khi cần | Liên kết log token giữa các dịch vụ |
| `tenant_id` | Ranh giới tenant nếu bắt buộc | Có thể tiết lộ cấu trúc khách hàng/quan hệ tổ chức |
| `roles` / `groups` | Quyết định quyền nếu API thật sự cần | Lộ cấu trúc phân quyền hoặc thông tin nội bộ |
| Email/phone/address | Thường không cần cho token validity | Dữ liệu cá nhân trực tiếp, rủi ro cao |
| IP/location/device | Contextual risk nếu có chính sách | Theo dõi hành vi, định vị hoặc suy luận cá nhân |

Không có “phân loại chuẩn” bắt buộc cho mọi ứng dụng. Bảng chỉ giúp trả lời: **Cái gì là cần thiết cho RS này? Ai đã phê duyệt chia sẻ? Có cách ít nhạy cảm hơn không?**

Một field “không phải PII trực tiếp” vẫn có thể nhạy cảm khi được kết hợp với timestamps, scope hoặc tenant.

## 11. `sub` có thể theo dõi người dùng đa dịch vụ

Giả sử AS dùng cùng `sub` cho Orders, Billing và Health:

```text
Orders introspection: sub = global-user-42
Billing introspection: sub = global-user-42
Health introspection:  sub = global-user-42
```

Nếu nhiều RS hoặc đơn vị xử lý log có quyền chia sẻ dữ liệu, `global-user-42` trở thành **khóa nối dữ liệu** giữa dịch vụ. Ngay cả ID ngẫu nhiên không tiết lộ tên thật cũng có thể tạo khả năng liên kết.

Vì vậy RFC 7662 Mục 5 đề cập biện pháp **opaque service-specific strings**, có thể trả **định danh khác nhau cho mỗi protected resource**.

Ví dụ privacy-preserving hơn:

```text
AS internal subject: internal-person-42

Orders RS sees:
  sub = orders-sub-68cf

Billing RS sees:
  sub = billing-sub-901a

Health RS sees:
  sub = health-sub-b2e1
```

Cùng người dùng trong AS nhưng mỗi RS nhìn một định danh giả danh riêng. Không có bảng ánh xạ hoặc bí mật phù hợp, RS Orders không thể tự nối `orders-sub-68cf` với `health-sub-b2e1`.

**Pseudonymous không đồng nghĩa anonymous tuyệt đối.** AS vẫn có thể ánh xạ về người dùng thật; RS cũng có thể gắn ID giả danh với dữ liệu cá nhân mà nó nắm giữ. Vì vậy vẫn cần kiểm soát truy cập, retention và quyền sử dụng dữ liệu.

## 12. Thiết kế pairwise subject identifier

Một cách triển khai là ánh xạ ổn định `internal_subject_id` sang `sub` cho từng RS:

```text
input:
  issuer:             https://auth.example.com
  tenant:             tenant-A
  resource_server_id: orders-api
  subject_internal:   person-42

output:
  pseudonymous_sub:   opaque string specific to orders-api + tenant-A
```

Có hai lựa chọn:

**A. Bảng ánh xạ ngẫu nhiên**

AS sinh một chuỗi ngẫu nhiên cho mỗi cặp (issuer, tenant, RS, subject), lưu map được bảo vệ. Ưu điểm: có thể quản lý key và thay ID theo policy. Nhược điểm: phải giữ mapping state, backup và access controls.

**B. HMAC có domain separation**

AS tính một HMAC từ các thành phần định danh bằng secret nội bộ không xuất ra RS. Ưu điểm: có thể deterministically tái tạo. Nhược điểm: quản lý khóa, thay phiên bản, re-key và nguy cơ correlation nếu dùng sai context.

### Pseudocode Node.js cho HMAC pseudonym

```javascript
import { createHmac } from "node:crypto";

function makeResourceSpecificSubject({
  issuer,
  tenantId,
  resourceId,
  internalSubjectId,
  secretKey
}) {
  // Prefix và length-prefix giúp tách ngữ cảnh / tránh nhập nhằng.
  const values = [
    "oauth-sub-pseudonym-v1",
    issuer,
    tenantId,
    resourceId,
    internalSubjectId
  ];

  const payload = values
    .map(value => String(Buffer.byteLength(value, "utf8")) + ":" + value)
    .join("|");

  const digest = createHmac("sha256", secretKey)
    .update(payload, "utf8")
    .digest("base64url");

  return "psub-v1-" + digest;
}
```

Ví dụ mang tính **minh họa**; ứng dụng phải có key management phù hợp, phiên bản khóa, migration identifier, domain separation, khóa tenant và phân tách issuer.

Không dùng `SHA256(email)` với email làm input mà không có secret: email có không gian đoán được, và hash giống nhau giữa các dịch vụ có thể bị dò/đối chiếu. Không dùng cùng một HMAC input thiếu `resourceId` cho mọi RS nếu mục tiêu là giảm liên kết chéo.

### Cẩn trọng khi đổi khóa

Nếu đổi secret HMAC ngay mà không có kế hoạch, `sub` của cùng người dùng tại Orders sẽ đổi, khiến các bản ghi owner/ACL đang lưu tại Orders không ánh xạ được. Cần kế hoạch key version, migration hoặc mapping ổn định đã đánh giá. **Quyền riêng tư và tính ổn định định danh phải được thiết kế cùng nhau.**

## 13. `username` thường là dữ liệu không cần cho API authorization

RFC 7662 có trường `username` là human-readable identifier. Nhiều hệ thống điền email:

```json
{
  "active": true,
  "username": "alice@example.com",
  "sub": "customer-42",
  "scope": "orders:read"
}
```

Tại Orders API, để kiểm “người gọi có sở hữu order 123 không?”, thường đủ một `sub` hoặc ID giả danh được ánh xạ với owner. Email có thể thay đổi và không nhất thiết là khóa authorization an toàn.

Nguyên tắc:

- Không đưa email, tên đầy đủ hoặc số điện thoại vào introspection vì “SDK có chỗ chứa”.
- Nếu RS cần hiển thị tên người dùng, cân nhắc một **profile API riêng** với scope, consent/policy và auditing phù hợp.
- Nếu nghiệp vụ thật sự cần một thuộc tính cá nhân, chỉ trả thuộc tính đó cho RS có quyền và lý do rõ.
- Không dùng `username` làm surrogate secret hay bằng chứng định danh cao hơn token.
- Không đưa thuộc tính nhạy cảm vào extension fields chỉ để “tiện debug”.

Tránh sao chép đầy đủ user profile từ identity store vào mọi token record. Opaque token store nên giữ **minimum authorization metadata** cần thiết và nguồn tham chiếu phù hợp.

## 14. `client_id` cũng có rủi ro tiết lộ quan hệ dịch vụ

`client_id` cho biết OAuth client được cấp token, không phải người đang thực hiện introspection.

Ví dụ:

```text
client_id = insurance-partner-app
client_id = employee-assistance-app
client_id = patient-portal
```

Một RS không liên quan có thể suy ra người dùng sử dụng ứng dụng/đối tác nào nếu mọi response đều trả `client_id`. Ngay cả khi `client_id` không phải secret, thông tin về quan hệ giữa khách hàng và dịch vụ có thể nhạy cảm.

Biện pháp:

- Chỉ trả `client_id` nếu RS cần áp policy client allowlist, anti-fraud hoặc contract cụ thể.
- Cân nhắc ánh xạ thành **client category**/policy flag ít chi tiết hơn nếu đủ.
- Không dùng `client_id` làm thay thế `sub`/identity người dùng.
- Không kết luận “client_id không phải secret nên có thể log/phát cho mọi nơi”.
- Áp phân quyền theo issuer, tenant và danh tính caller, không chỉ so chuỗi.

Nếu RS cần denylist/allowlist chính xác theo client ID, **không được bỏ trường rồi tự giả định client hợp lệ**. Trường phải tồn tại trong hợp đồng tối thiểu của chính RS đó.

## 15. `scope` có thể làm lộ hoạt động ngoài phạm vi RS

Ví dụ AS có token được cấp nhiều quyền:

```text
scope (internal full set):
  orders:read
  billing:read
  reports:export
```

RS Orders chỉ cần `orders:read`. Nếu AS trả toàn bộ scope, Orders có thể biết subject có quan hệ với Billing/Reports mà không có nhu cầu nghiệp vụ.

RFC 7662 Mục 2.2 cho phép AS **trả phản hồi khác nhau cho những RS khác nhau**, ví dụ giới hạn scopes được trả cho từng protected resource.

Một projection:

```text
Orders introspection:
  scope = "orders:read"

Billing introspection:
  scope = "billing:read"

Reports introspection:
  scope = "reports:export"
```

**Điểm quan trọng:** lọc scope không có nghĩa “tạo quyền mới”. AS chỉ được trả **giao của quyền thực sự được cấp và quyền được phép tiết lộ/sử dụng tại RS hiện tại**.

Nếu token không hề có `orders:read`, AS không được suy/điền scope đó vì Orders RS yêu cầu nó. Nếu RS cần kiểm endpoint `orders:write` mà response chỉ có `orders:read`, RS phải từ chối.

## 16. `aud` và ranh giới không tiết lộ topology

`aud` giúp RS xác định token được cấp cho protected resource nào. Nó cũng có thể tiết lộ thông tin về hạ tầng:

```json
{
  "aud": [
    "https://api.example.com/orders",
    "https://api.example.com/billing",
    "https://internal.example.com/risk-engine"
  ]
}
```

Nếu RS Orders không cần biết Risk Engine tồn tại, AS có thể chỉ cung cấp phần audience liên quan hoặc một chỉ dấu đã được AS xác minh.

Tuy nhiên, phải bảo đảm **kiểm audience được thực hiện đúng tại AS hoặc RS**. Nếu policy của RS đòi metadata `aud` để tự xác minh, cần trả audience phù hợp để nó so khớp. **Không cho phép RS thiếu `aud` rồi bỏ hẳn audience check.**

Một cách thiết kế:

- AS xác định token có hợp lệ **cho caller Orders RS** không.
- Nếu không, trả `active:false` thay vì trả toàn bộ aud.
- Nếu có, trả `aud` tối thiểu được RS dùng để xác minh đúng audience.
- Metadata của RS khác không được lộ nếu không cần.

Không dùng tên miền hoặc route nội bộ trong response nếu chỉ cần một resource identifier ổn định đã được đăng ký và bảo vệ.

## 17. `iat`, `nbf`, `exp` và `jti` là metadata có thể liên kết hành vi

Các trường thời gian được sử dụng cho security:

- `exp`: token hết hạn lúc nào.
- `nbf`: token chỉ được sử dụng từ thời điểm nào.
- `iat`: token được phát hành lúc nào.
- `jti`: định danh token, có thể ổn định qua các request.

Tuy chúng không trực tiếp là email hoặc họ tên, chúng có thể cho phép suy luận:

- Người dùng vừa đăng nhập hoặc vừa refresh token lúc nào.
- Những request ở hai dịch vụ có đến từ cùng token không.
- Token tồn tại bao lâu, được cấp theo loại session nào.
- Mẫu hoạt động theo thời gian nếu kết hợp access logs.

Để bảo vệ riêng tư:

- Nếu RS cần `exp` để giới hạn cache, trả `exp`.
- Nếu không cần `iat`, không đưa vào chỉ vì có sẵn.
- Nếu `jti` chỉ phục vụ audit nội bộ của AS, không bắt buộc cho RS.
- Nếu RS cần token identifier để thực thi chính sách, cân nhắc token reference theo RS hoặc fingerprint nội bộ không lộ raw credential.
- Không chuyển timestamps/`jti` sang analytics mà không có mục đích và retention rõ.

Không giảm độ chính xác timestamps tùy tiện nếu RS phải kiểm time window chính xác; cân bằng privacy với tính đúng đắn authorization.

## 18. Phản hồi khác nhau cho cùng token: một tính năng được RFC cho phép

Một token **được phép dùng tại hơn một resource** có thể có các response introspection khác nhau tùy danh tính RS gọi.

Ví dụ token T được AS cấp hợp lệ cho cả Orders và Billing:

```text
T internal record:
  client_id = storefront-web
  subject_internal = person-42
  audience = [Orders, Billing]
  scope = [orders:read, billing:read]
  expires_at = 10:30
```

Nếu Orders introspects T, AS có thể trả:

```json
{
  "active": true,
  "sub": "orders-sub-68cf",
  "scope": "orders:read",
  "aud": ["https://api.example.com/orders"],
  "iss": "https://auth.example.com",
  "exp": 1893492900
}
```

Nếu Billing introspects cùng T, AS có thể trả:

```json
{
  "active": true,
  "sub": "billing-sub-901a",
  "scope": "billing:read",
  "aud": ["https://api.example.com/billing"],
  "iss": "https://auth.example.com",
  "exp": 1893492900
}
```

**Đây là lựa chọn thiết kế có cơ sở ở RFC 7662**, không phải yêu cầu bắt buộc phải pseudonymize trong tất cả hệ thống. Những trường cần thiết phải được định nghĩa bởi profile AS–RS.

Nếu RS Analytics không thuộc audience và không được quyền biết T:

```json
{"active":false}
```

**Không nên trả `active:true` cho Analytics chỉ vì token còn hạn**, rồi mong Analytics tự nhận ra aud khác. AS đã biết caller không được phép introspect token cụ thể nên phải áp ranh giới truy vấn của nó.

## 19. Bảng quyền metadata theo Resource Server

Một chính sách minh họa:

| Trường | Orders RS | Billing RS | Analytics RS |
| --- | --- | --- | --- |
| `active` | Có | Có | Có nếu caller được phép hỏi token |
| `scope` | Chỉ `orders:*` liên quan | Chỉ `billing:*` liên quan | Không nếu không cần |
| `aud` | Orders ID | Billing ID | Chỉ audience của Analytics nếu hợp lệ |
| `sub` | Pseudonym Orders | Pseudonym Billing | Không, trừ khi có use case được duyệt |
| `client_id` | Khi có allowlist client | Khi policy yêu cầu | Thường không |
| `exp` | Có cho time/cache | Có cho time/cache | Nếu thật sự cần |
| `iat` | Không mặc định | Không mặc định | Không |
| `username` | Không | Không | Không |
| `jti` | Không mặc định | Không mặc định | Không |
| `tenant_id` | Nếu cần tenant isolation | Nếu cần tenant isolation | Nếu được phép và cần |
| `cnf` | Nếu token sender-constrained | Nếu token sender-constrained | Nếu token sender-constrained và caller được phép |

Bảng phải được hiện thực bằng **explicit policy**, không chỉ tên service trong request mà client tự khai. Identity của RS phải được chứng minh bằng credential/mTLS/authorization đáng tin.

**Trường `active` trong bảng không phải quyền cho tất cả token:** nếu RS không có quyền introspect token cụ thể, phản hồi cho request đã được phép gọi endpoint vẫn là `active:false`.

## 20. Ví dụ HTTP introspection với caller identity

Theo RFC 7662, RS gọi bằng HTTP POST form URL-encoded:

```http
POST /oauth/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <orders-RS-authentication-credential>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=<opaque-access-token-T>&token_type_hint=access_token
```

Một response minh họa:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "active": true,
  "scope": "orders:read",
  "sub": "orders-sub-68cf",
  "aud": ["https://api.example.com/orders"],
  "exp": 1893492900
}
```

**Ví dụ có `Cache-Control: no-store` thể hiện cấu hình không muốn HTTP cache giữ response.** RFC 7662 vẫn cho phép một RS **cache introspection theo chính sách**, nhưng khi server đã gửi `no-store` thì các lớp tuân thủ HTTP caching không được lưu như cache thông thường. Nếu hệ thống chủ động dùng security cache, phải có contract/cache policy nhất quán với HTTP directives, phân vùng dữ liệu và bảo đảm không dùng lại response giữa RS khác nhau.

Các điểm cần lưu ý:

- `token` trong form body là raw bearer credential, tuyệt đối không đưa vào query URL hoặc log body.
- `token_type_hint` là **gợi ý loại token**, không phải xác thực hay quyền kiểm metadata. AS phải xử lý hint theo RFC 7662, không được vì hint sai mà bỏ qua tìm loại token được hỗ trợ.
- `Authorization` của RS là credential gọi introspection, không phải token người dùng đang được hỏi.
- HTTPS/TLS và xác minh đúng server certificate là bắt buộc cho kênh.
- AS không tự trả PII chỉ vì caller gửi `Accept: application/json`.

## 21. Nguyên tắc xử lý request ở AS: authentication trước, policy sau

Một pipeline an toàn:

```mermaid
flowchart TD
    START[POST /introspect] --> A[Authenticate RS caller]
    A -->|Fail| E[401 endpoint authentication error]
    A -->|Pass| P[Authorize RS for introspection]
    P -->|Fail| D[Endpoint access denied theo policy]
    P -->|Pass| L[Lookup token + verify AS state]
    L --> V{Token valid AND usable for caller?}
    V -->|No| INACTIVE[200 active=false only]
    V -->|Yes| F[Filter metadata by RS/tenant/purpose]
    F --> ACTIVE[200 active=true + minimum claims]
```

**Không xác thực OAuth client mà chỉ lấy `token` trong body rồi trả profile.** Như vậy endpoint biến thành công cụ dò token/thu thập dữ liệu.

**Không chờ đến bước lọc field để quyết định caller có được phép biết token đang tồn tại không.** Điều kiện “RS được introspect token T” phải được đánh giá trước khi trả `active:true`.

Việc caller được phép **dùng endpoint** nhưng không được phép **xem token cụ thể** dẫn tới `active:false` theo RFC. Còn caller thất bại authentication có lỗi endpoint (ví dụ `401`). Các nhánh trong sơ đồ không mâu thuẫn vì thuộc hai phạm vi authorization khác nhau.

## 22. Mô hình policy projection ở Authorization Server

Một ví dụ JavaScript **pseudocode**:

```javascript
async function introspectForResourceServer(request, deps) {
  // 1. Xác thực RS bằng credential riêng; failure ở đây
  //    là lỗi caller auth, không phải token người dùng inactive.
  const caller = await deps.authenticateIntrospectionCaller(request);
  if (!caller) {
    return { status: 401, body: null };
  }

  if (!deps.callerCanUseIntrospectionEndpoint(caller)) {
    return { status: 403, body: null };
  }

  const rawToken = request.form?.token;
  if (typeof rawToken !== "string" || rawToken.length === 0) {
    return { status: 400, body: { error: "invalid_request" } };
  }

  // 2. Tra opaque token trong store bằng HMAC lookup.
  const tokenRecord = await deps.loadTokenByLookup(
    deps.hmacTokenLookup(rawToken)
  );

  // 3. Caller được dùng endpoint, nhưng không được biết token này
  //    hoặc token không active -> chỉ tiết lộ active=false.
  if (
    !tokenRecord ||
    !deps.isTokenUsableNow(tokenRecord) ||
    !deps.isTokenAllowedForThisResource(tokenRecord, caller)
  ) {
    return { status: 200, body: { active: false } };
  }

  // 4. Đưa ra response TỐI THIỂU theo quyền field của RS.
  const policy = await deps.fieldPolicyFor(caller, tokenRecord);
  const body = {
    active: true,
    scope: deps.allowedScopeForCaller(tokenRecord, caller)
  };

  if (policy.includeAudience) {
    body.aud = [deps.audienceIdentifierFor(caller)];
  }

  if (policy.includeExpiration) {
    body.exp = tokenRecord.expiresAtUnixSeconds;
  }

  if (policy.includeIssuer) {
    body.iss = tokenRecord.issuer;
  }

  if (policy.includeSubject) {
    body.sub = await deps.subjectPseudonymFor(
      tokenRecord.subjectInternalId,
      caller.resourceServerId,
      caller.tenantId
    );
  }

  if (policy.includeClientId) {
    body.client_id = tokenRecord.oauthClientId;
  }

  // cnf chỉ nếu token sender-constrained và RS cần proof binding.
  if (policy.includeConfirmation && tokenRecord.confirmation) {
    body.cnf = deps.projectConfirmationForCaller(
      tokenRecord.confirmation,
      caller
    );
  }

  return { status: 200, body };
}
```

**Đây là pseudocode**, không phải RFC implementation đầy đủ:

- Mọi hàm `deps.*` là abstraction giả định, không phải API OAuth có sẵn.
- `isTokenUsableNow` phải xét expiry, `nbf`, revocation, grant/client policy và các điều kiện áp dụng.
- `isTokenAllowedForThisResource` phải kiểm đúng issuer/tenant/audience/entitlement, không chỉ `client_id` hoặc chuỗi `resourceId` do request tự gửi.
- `allowedScopeForCaller` chỉ trả scope **thực sự được cấp** và liên quan caller.
- Nếu RS cần một trường cho authorization nhưng projection không trả, **RS phải từ chối request**; không tự coi trường vắng là được phép.
- Nếu có authorization failure với endpoint, không nhầm nó với `active:false` của một token cụ thể.
- `cnf` chỉ là profile extension, không phải trường yêu cầu trong mọi RFC 7662 response.

Quan trọng: **AS phải kiểm caller và policy bằng dữ liệu đã được xác thực**, không dựa vào header tự khai `X-Resource-Server: Orders`.

## 23. Một bug projection làm tăng quyền như thế nào?

Giả sử policy viết:

```javascript
const filteredScopes = tokenScopes.filter(scope =>
  scope.startsWith(resourcePrefix)
);
```

Nếu `resourcePrefix` đến từ request của RS hoặc bị cấu hình trùng lặp, filter có thể cho sai kết quả. Ví dụ:

```text
Resource Orders allowed scope prefix = "orders:"
Request caller tự khai prefix = ""
=> Mọi scope đều startsWith("").
=> Response tiết lộ toàn bộ scope.
```

Thiết kế đúng phải:

- Lấy resource identity từ credential đã xác thực của RS.
- Dùng allowlist scope IDs rõ ràng thay vì prefix tùy ý.
- Nếu có wildcard chính thức, định nghĩa matcher/namespace cẩn thận.
- Bảo đảm return scope là giao của **granted scopes** và **allowed scopes** cho caller.
- Test field-level authorization riêng với test token validity.

Một phép lọc sai có thể gây **hai vấn đề**: lộ metadata của RS khác và khiến RS hiểu sai quyền đã được cấp. Vì vậy privacy projection là **một phần của authorization correctness**, không chỉ cosmetic redaction.

## 24. Resource Server cần xử lý metadata thiếu như thế nào?

Data minimization không có nghĩa RS có thể bỏ qua kiểm quyền.

Ví dụ Orders RS nhận:

```json
{
  "active": true,
  "scope": "orders:read",
  "exp": 1893492900
}
```

Nếu Orders policy **bắt buộc** so audience mà AS không trả `aud` hoặc không có ràng buộc audience trong hợp đồng introspection được thực thi tại AS, RS phải **fail closed**. Không suy rằng `active:true` của một token không rõ audience đủ để dùng mọi API.

Một contract tốt ghi rõ:

| Quyết định | Bên kiểm | Metadata cần |
| --- | --- | --- |
| Token thuộc issuer được tin cậy | AS và/hoặc RS | `iss` hoặc issuer được ràng buộc qua endpoint/config |
| Token có audience Orders | AS/RS theo contract | `aud` hoặc AS áp policy per-RS đáng tin |
| Token chưa hết hạn, chưa revoke | AS | `active`, RS có thể dùng `exp` thêm |
| Token có `orders:read` | RS | `scope` hoặc quyền đã được AS xác nhận rõ |
| Token sender-constrained | RS | `cnf` và proof/certificate đáng tin khi cần |
| Caller có quyền xem order 123 | Orders RS | `sub`/tenant/owner mapping và ACL |
| Không lộ email/PII ngoài nhu cầu | AS + RS | Chỉ những fields đã được phê duyệt |

**Không được “minimize” bằng cách bỏ mọi claim nhưng vẫn trả active true cho mọi RS rồi tin rằng API sẽ tự xử lý.** Privacy và security phải được thiết kế cùng nhau.

## 25. Cache introspection: tăng hiệu năng nhưng thêm dữ liệu nhạy cảm

RFC 7662 cho phép RS cache response introspection, với đánh đổi dữ liệu cũ sau revocation. Nhưng cache còn gây vấn đề riêng tư:

- Cache lưu `sub`, `scope`, `client_id`, timestamps ở nhiều bản sao.
- Shared cache có thể làm response của Orders bị đọc/dùng lại bởi Billing.
- Cache key quá rộng có thể trả metadata từ tenant A cho tenant B.
- Snapshot/backup của cache có thể giữ định danh quá hạn cần thiết.
- Incident response có thể bỏ sót các bản sao metadata trong Redis/edge.
- Cache hit logs có thể gián tiếp theo dõi hoạt động của cùng token.

**Không chỉ hỏi “cache TTL bao nhiêu?” mà phải hỏi “cache nào giữ metadata của ai, dùng cho quyết định gì, ai đọc được và dữ liệu xóa lúc nào?”.**

Có thể chọn không cache introspection response ở RS nhạy cảm. Nếu cần cache, phải đảm bảo access controls và TTL theo cả bảo mật token lẫn data minimization.

## 26. Phân vùng cache theo caller, tenant và issuer

Một cache key chỉ dựa vào raw token hoặc một global hash không đủ:

```text
BAD cache key:
  HMAC(T) -> full introspection JSON for whoever asked first

Orders asks T:
  caches Orders projection.

Billing asks same T:
  cache hit returns Orders projection.

=> Lộ identity/scope sai RS, thậm chí sai authorization.
```

Key nên bao gồm **ngữ cảnh authorization đã xác thực**, ví dụ:

```text
cache_partition_key =
  issuer_id
  + caller_resource_id
  + tenant_id
  + policy_version
  + HMAC(K_cache, raw_access_token)
```

`HMAC` thay raw token trong key, nhưng key cache vẫn là dữ liệu nhạy cảm cần kiểm soát. HMAC key phải được bảo vệ; tránh ghi raw token vào cache logs hoặc các công cụ metrics.

Lưu ý:

- **Policy version** thay đổi khi field projection/permissions đổi; invalidate cache cũ.
- **Audience context** phải được thực thi; không chỉ cộng chuỗi tự khai vào key.
- **Issuer** cần xác định từ config đáng tin, không từ dữ liệu client tùy tiện.
- Với cache dùng chung nhiều RS, phải tách namespace và quyền đọc; thường an toàn hơn để từng RS giữ cache riêng.
- Cache TTL phải ≤ `exp - now` nếu AS cung cấp `exp`, đồng thời giới hạn theo yêu cầu revocation, tenant policy và dữ liệu nhạy cảm.
- Nếu token active có thể bị revoke ngay, TTL dài tạo cửa sổ stale.
- Dữ liệu inactive cũng có cache policy khác; không giữ mãi một kết quả vì sau này token pending có thể đạt `nbf` trong một số hệ thống.

## 27. Cache TTL, revocation và privacy retention

Giả sử:

```text
10:00  Orders RS introspects T, active=true, sub=orders-sub-68cf.
10:01  AS revoke T.
10:02  Orders RS còn cache active=true.
10:05  Cache hết TTL và RS introspect lại, active=false.
```

Có hai tác động:

**Security:** RS có thể tiếp tục cho phép T trong một cửa sổ sau revoke nếu chính sách cache cho phép.

**Privacy:** `sub` và metadata cũ vẫn nằm trong cache cho đến lúc xóa/hết retention, thậm chí lâu hơn nếu backup/snapshot giữ lại.

Một công thức TTL minh họa:

```text
ttl = max(0,
  min(configured_max_cache_ttl,
      token_expiry - now - safety_margin,
      privacy_max_retention_for_this_cache))
```

Đây là công thức **minh họa chính sách**, không phải công thức RFC bắt buộc. Nếu có revocation event và cache invalidation, vẫn nên giữ TTL hữu hạn để phòng event mất.

Khi profile introspection đổi sang pairwise `sub` hoặc field filtering chặt hơn, phải purge/migrate cache cũ. **Không để AS đã bỏ email khỏi response nhưng Redis cũ vẫn trả email cho RS.**

## 28. Logging và tracing: tránh biến metadata thành hồ sơ tập trung

Ngay cả khi AS projection đúng, RS có thể log nguyên response:

```text
BAD:
  logger.info("introspection", introspectionResponse)

BAD:
  metric_labels = {
    user: introspectionResponse.sub,
    client: introspectionResponse.client_id,
    scopes: introspectionResponse.scope
  }
```

Hậu quả:

- Metadata bị sao chép vào log, SIEM, APM và dashboard có nhiều người đọc.
- Các dịch vụ chia sẻ `sub` hoặc `jti` có thể liên kết hành vi.
- Metrics có cardinality cực cao và retention dài.
- Dữ liệu đã được AS hạn chế ở API call lại bị lộ qua hệ thống vận hành.
- Security incident phải xử lý nhiều bản sao thông tin hơn.

Thay bằng structured event tối thiểu:

```json
{
  "event": "introspection_authorization_decision",
  "resource_ref": "orders-api",
  "result": "accepted",
  "reason_category": "policy_pass",
  "cache_hit": false,
  "latency_ms": 18,
  "correlation_id": "req-41bd"
}
```

**Không log raw token, `Authorization` header, form body `token` hoặc toàn bộ `sub`/`scope`/`aud` mặc định.** Nếu một cuộc điều tra thật sự cần liên kết sự kiện, dùng ID nội bộ hoặc fingerprint HMAC có giới hạn, quyền đọc cụ thể và thời gian lưu ngắn.

## 29. Token enumeration và oracle metadata

Nếu endpoint `/introspect` không xác thực hoặc response quá chi tiết, attacker có thể thử chuỗi token để tìm:

- Token nào đang hoạt động.
- Token nào bị revoke.
- Token thuộc người dùng nào.
- Token dành cho ứng dụng/RS nào.
- Token có scope nhạy cảm nào.

RFC 7662 yêu cầu cơ chế bảo vệ endpoint và khuyến nghị giảm rò thông tin từ inactive token. Các biện pháp:

1. **Xác thực caller** và chỉ cho phép RS có nhiệm vụ truy vấn.
2. **Authorize token-level**: RS không được introspect token ngoài audience/resource/tenant được phép.
3. **Minimize fields** cho token active.
4. **`active:false` tối thiểu** cho token không tồn tại/inactive/out-of-scope.
5. Rate limit, quotas và phát hiện scanning.
6. Không đưa token vào HTTP GET/query string.
7. Không dùng response timing/size/error description như kênh tiết lộ trạng thái có thể tránh được.
8. Không cho public browser/client tùy ý gọi endpoint chỉ bằng raw access token.

Opaque token cần entropy đủ cao để khó đoán, nhưng **entropy không thay thế endpoint authentication và rate limiting**. Một endpoint trả profile người dùng cho mọi token được submit vẫn là thiết kế rủi ro.

## 30. HTTP transport, POST và quyền truy cập mạng

Introspection request chứa raw access token. Bản thân request cũng là dữ liệu nhạy cảm.

Nên:

- Chỉ dùng HTTPS/TLS đúng trust/hostname validation.
- Dùng POST body `application/x-www-form-urlencoded` theo RFC 7662.
- Tránh GET `/introspect?token=T` vì URL dễ bị log, cache, analytics hoặc referrer.
- Cấm log form body và Authorization credential.
- Giới hạn IP/identity của RS nếu khả thi, nhưng không coi IP allowlist là biện pháp auth duy nhất.
- Không redirect raw-token POST tới host không tin cậy.
- Bảo vệ ingress/service mesh, certificate/private keys và secret rotation.
- Trả response JSON chỉ cho caller được phép; không cấu hình public CORS cho browser đọc introspection.

Ví dụ request **không nên dùng**:

```http
GET /oauth/introspect?token=<opaque-secret-T> HTTP/1.1
Host: auth.example.com
```

Ví dụ đúng hơn:

```http
POST /oauth/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <resource-server-credential>
Content-Type: application/x-www-form-urlencoded

token=<opaque-secret-T>
```

**POST không tự ngăn log body.** Proxy, APM và debug middleware phải được cấu hình không capture credential. Và HTTP 200 introspection không chứng minh token active: RS vẫn cần đọc `active`.

## 31. Contextual introspection: thêm IP/device có thể tăng rủi ro riêng tư

RFC 7662 cho phép các tham số mở rộng của request introspection, ví dụ thông tin về yêu cầu mà client gửi tới RS. AS có thể muốn biết IP của client để đánh giá rủi ro.

Một request mở rộng **không phải RFC base bắt buộc**:

```text
POST /introspect
  token = T
  client_ip = 203.0.113.19
  device_signal = "platform-X"
  resource_action = "orders:read"
```

Lợi ích có thể là policy risk-based. Nhưng AS sẽ nhận được **nhiều thông tin về hoạt động người dùng trên RS**, vượt quá thứ AS biết khi cấp token.

Rủi ro:

- AS xây dựng được chuỗi IP, thời gian và tài nguyên user truy cập.
- Địa chỉ IP/thiết bị có thể liên quan vị trí hoặc nhận diện người dùng.
- AS có thể suy ra hành vi chi tiết nếu được gọi trên từng request.
- Tham số do RS/client tự khai có thể bị giả nếu trust boundary không rõ.
- Dữ liệu mới đi vào logs, analytics, caches hoặc hệ thống chống gian lận bên thứ ba.

**Chỉ gửi contextual attributes khi có mục đích bảo mật cụ thể, đánh giá riêng tư, giới hạn retention và contract giữa AS–RS.** Không mở rộng introspection thành user activity tracking mặc định.

## 32. Tần suất introspection cũng là thông tin hành vi

Ngay cả khi response chỉ có `active`, AS có thể biết:

```text
09:01  Orders RS asks about token T.
09:02  Orders RS asks about token T.
09:04  Billing RS asks about token T.
09:05  Orders RS asks about token T.
```

Nếu AS giữ token lookup key ổn định, nó có thể suy ra **khi nào** và **RS nào** xử lý token đó. Đây là privacy consideration khác với fields được trả trong response.

Các biện pháp cân bằng:

- Chỉ lưu access logs của introspection khi cần cho security/operations.
- Dùng retention và access controls phù hợp.
- Giảm logging raw token hoặc per-user granularity.
- Nếu caching được phép, cân nhắc giảm tần suất gọi AS nhưng phải giữ giới hạn revocation đúng.
- Giám sát theo aggregates/counters thay vì tạo timeline người dùng mặc định.
- Tránh chia sẻ access logs của introspection với bên không có quyền/nhu cầu.

**Cache ít gọi AS hơn có thể giảm khả năng AS quan sát tần suất API**, nhưng lại tăng độ trễ revocation và tạo bản sao metadata tại RS. Đây là đánh đổi thật, không có một cấu hình tối ưu tuyệt đối.

## 33. Multi-tenant và partner RS: privacy boundary nghiêm ngặt hơn

Khi nhiều tổ chức/đối tác dùng một AS, yêu cầu giảm linkability và phân quyền đặc biệt quan trọng.

Ví dụ:

```text
Tenant A:
  Orders RS identity = orders-A
  User internal subject = person-42

Tenant B:
  Orders RS identity = orders-B
  User internal subject = person-42
```

Ngay cả khi cùng con người tồn tại ở cả hai tenant, AS không nên tự chia sẻ cùng `sub` nếu mục tiêu là tách tenant. Pairwise pseudonym cần có **tenant ID đã xác thực** trong phạm vi derivation.

Kiểm:

- RS tenant A không thể introspect token của tenant B.
- Caller không tự chọn `tenant_id` trong form body rồi có quyền mới.
- Scope/audience của các partner được lọc đúng resource.
- Response không trả global username/email/client list/health attributes khi không cần.
- Cache và logs phân vùng theo tenant và RS.
- Contract và chính sách retention rõ đối với partner bên ngoài.
- Key pseudonym hoặc mapping không chia sẻ với RS/partner.
- Có phương án thu hồi credential khi partner bị compromise.

**Multi-tenant bug có thể là privacy breach ngay cả khi attacker không vượt qua OAuth authorization để đọc business data.** Chỉ việc để partner thấy `client_id`, `sub` hoặc scope của tenant khác đã là lộ metadata.

## 34. DPoP/mTLS confirmation metadata cũng cần tối thiểu hóa

Token sender-constrained có thể dùng metadata confirmation:

```json
{
  "active": true,
  "scope": "orders:read",
  "aud": ["https://api.example.com/orders"],
  "cnf": {
    "jkt": "<thumbprint-of-client-public-key>"
  }
}
```

hoặc mTLS-bound token:

```json
{
  "active": true,
  "scope": "payments:create",
  "cnf": {
    "x5t#S256": "<certificate-thumbprint>"
  }
}
```

Đây là thông tin cần thiết để RS **kiểm sender constraint**, không phải thông tin trang trí. **Nếu RS cần `cnf` để bảo vệ token mà AS xóa `cnf` vì data minimization, RS phải fail closed**.

Mặt khác, public key/certificate thumbprint có thể tạo khả năng **liên kết requests hoặc thiết bị** nếu được dùng ổn định giữa nhiều services. Không đưa `cnf` tới những caller không cần/không được phép kiểm token đó. Không gửi toàn bộ client certificate hay public key private material trong introspection nếu chỉ cần một thumbprint đã xác định.

**DPoP proof/HTTP signing không biến token opaque thành token tự động bảo đảm privacy.** AS vẫn thấy metadata và RS vẫn cần quản lý quyền xem response.

## 35. So sánh metadata introspection với JWT access token

| Khía cạnh | Opaque token + introspection | JWT access token chứa claims |
| --- | --- | --- |
| Ai có thể đọc claim ban đầu? | RS cần gọi AS/lookup đáng tin | Bên có JWT có thể đọc payload nếu JWT không mã hóa |
| Kiểm soát fields theo RS | AS có thể trả projection khác nhau cho từng RS | Claim đã nằm trong token; khó thay đổi theo RS mà không phát token khác |
| Trạng thái thu hồi | AS có thể trả inactive theo state mới | RS xác minh offline không tự biết revoke nếu không có state bổ sung |
| Tần suất AS biết token được dùng | AS có thể thấy lần introspect và caller | RS có thể xác minh offline, AS ít thấy request hơn |
| Metadata copy trong RS | Response cache/log có thể chứa thông tin | JWT copy/cache/log cũng có thể tiết lộ claim |
| Khả năng thu hồi claim đã lộ | Có thể ngừng trả thêm, nhưng bản sao cache/log còn tồn tại | JWT đã phát chứa claim không thể thu hồi khỏi mọi bản sao |
| Data minimization | Lọc field động theo caller/policy | Cần phát token theo audience/claim set từ đầu |

**Không kết luận “opaque luôn riêng tư hơn JWT”.** Opaque giúp che claim khỏi bên chỉ thấy token string, nhưng introspection metadata có thể rò qua endpoint/caches. Ngược lại JWT được phát **ít claim, audience cụ thể và lifetime ngắn** vẫn có thể đáp ứng yêu cầu riêng tư tốt hơn một hệ thống introspection quá nhiều dữ liệu.

Điểm quan trọng là **thiết kế disclosure và trust boundaries**, không chỉ định dạng token.

## 36. Quyền riêng tư và khả năng truy vết audit

Security operations đôi khi cần biết token do ai cấp, đã bị revoke vì sao hoặc gắn với grant nào. Đây là nhu cầu hợp lệ ở **kênh audit nội bộ**. Nhưng RS không nhất thiết cần mọi thông tin đó trong response introspection.

Tách hai kênh:

**Kênh runtime của RS**

```json
{
  "active": true,
  "sub": "orders-sub-68cf",
  "scope": "orders:read",
  "aud": ["https://api.example.com/orders"],
  "exp": 1893492900
}
```

**Kênh audit được phân quyền nghiêm**

```json
{
  "event": "oauth_token_introspected",
  "internal_token_ref": "tok-issuer-907",
  "resource_ref": "orders-api",
  "reason_code": "accepted",
  "policy_version": 12,
  "correlation_id": "req-41bd",
  "occurred_at": "2030-01-01T10:00:00Z"
}
```

Audit record sử dụng ID nội bộ, **không phải raw token**. Nếu cần truy cập subject mapping trong điều tra, có thể làm qua service nội bộ riêng, có RBAC, phê duyệt, purpose/retention và audit access.

**Không dùng `introspection` làm endpoint debug để trình bày toàn bộ AS token store.** Nhu cầu điều tra phải được giải quyết ở kênh được bảo vệ, không tăng dữ liệu cho mọi RS khi hoạt động bình thường.

## 37. Xử lý thay đổi policy và yêu cầu xóa/giảm dữ liệu

Giả sử AS đã từng trả email trong `username` cho Orders, sau đó thay đổi policy:

```text
Before:
  active=true, username=alice@example.com

After:
  active=true, sub=orders-sub-68cf
  username omitted
```

Cần xử lý toàn bộ vòng đời:

1. Đổi response projection tại AS.
2. Cập nhật contract RS để dùng pseudonymous `sub` thay vì email.
3. Migrate quyền owner/tenant/ACL đang khóa theo email nếu cần.
4. Invalidate cache introspection cũ đang giữ email.
5. Xem xét logs/APM/analytics đã lưu email và áp retention/remediation.
6. Điều chỉnh audit/observability để không tiếp tục ghi field cũ.
7. Kiểm hệ thống downstream có sao chép metadata hay không.
8. Giới hạn access đến subject mapping và keyring.
9. Test field omission và compatibility theo client/RS phiên bản cũ.

Không thể “xóa email khỏi AS response” mà tự động xóa mọi bản sao tại RS. Chính sách quyền riêng tư phải bao gồm **các bản sao, backup, log và vendor processors**, không chỉ API response mới.

Quy định pháp luật và yêu cầu lưu trữ có thể khác nhau theo tổ chức/khu vực; cần đối chiếu chính sách dữ liệu áp dụng thay vì gán một thời hạn pháp lý chung cho mọi hệ thống.

## 38. Incident response khi introspection lộ metadata

Dấu hiệu sự cố:

- Một RS gọi introspection token của tenant/resource khác.
- HTTP endpoint public trả `active:true` và `username` cho token bất kỳ.
- Log/metric chứa response introspection toàn bộ.
- `sub` toàn cục bị chia sẻ với partner không có quyền.
- Cache Orders trả scope/subject thuộc Billing.
- Caller credential bị lộ và có thể truy vấn hàng loạt token.

Playbook:

1. **Chặn nguồn lộ:** tắt/bảo vệ endpoint, thu hồi credential caller bị compromise, sửa policy caller/token-level.
2. **Giữ bằng chứng có kiểm soát:** request ID, timestamps, phạm vi token/tenant/RS, nhưng không sao chép raw token ra ticket/chat thường.
3. **Xác định dữ liệu đã lộ:** field nào, bao nhiêu RS/caller, trong khoảng thời gian nào.
4. **Giảm thiểu:** loại bỏ field thừa, thay bằng pairwise `sub`, khóa cross-tenant queries.
5. **Làm sạch caches:** purge từng RS namespace/policy version, kiểm backup và log retention.
6. **Đánh giá ảnh hưởng credential:** nếu raw access token/refresh token cũng lộ, revoke token/grant/family phù hợp.
7. **Kiểm security continuity:** RS vẫn kiểm audience/scope/ACL và không fail open sau khi projection thay đổi.
8. **Thông báo/điều tra:** tuân thủ quy trình nội bộ và nghĩa vụ liên quan khi áp dụng.
9. **Regression test:** endpoint auth, field minimization, inactive response và cache isolation.
10. **Giám sát:** bất thường query volume, metadata access và denied introspection.

**Lộ metadata và lộ bearer token là hai loại sự cố có thể chồng lấp.** Nếu chỉ có `sub`/`scope` bị lộ, không tự khẳng định attacker đã có access token. Nếu raw token lộ, không chỉ đổi trường `username` rồi coi đã xử lý xong.

## 39. Tình huống thực tế: Orders, Billing và đối tác Analytics

Giả sử AS có một khách hàng sử dụng Orders và Billing, trong khi Analytics thuộc đối tác bên ngoài.

```text
Issuer:  https://auth.example.com
Tenant:  tenant-A

RS Orders:
  audience = https://api.example.com/orders
  scope    = orders:read
  policy   = cần subject pseudonym để kiểm owner

RS Billing:
  audience = https://api.example.com/billing
  scope    = billing:read
  policy   = cần subject pseudonym riêng để kiểm invoice owner

RS Analytics:
  audience = https://api.partner.example/analytics
  scope    = analytics:write
  policy   = chỉ cần biết token allowed; không cần identity người dùng
```

### Bước A — Client gọi Orders

Client gửi token T1 đến Orders. Orders introspect bằng credential riêng của Orders RS.

AS xác minh T1 hợp lệ cho Orders và trả:

```json
{
  "active": true,
  "sub": "orders-sub-68cf",
  "scope": "orders:read",
  "aud": ["https://api.example.com/orders"],
  "exp": 1893492900
}
```

Orders kiểm `orders:read`, audience và owner của `order-123`. Không có email hay danh sách Billing/Analytics trong response.

### Bước B — Billing hỏi một token không thuộc audience

Billing cố introspect T1, nhưng T1 **chỉ dành cho Orders**. Request gọi endpoint của Billing RS có credential hợp lệ; AS vẫn không cho Billing biết token T1.

```json
{"active":false}
```

Không trả `"reason":"audience_is_orders"` vì điều đó tiết lộ token thuộc Orders.

### Bước C — Token T2 hợp lệ cho Billing

Khi client có token T2 dành cho Billing, AS trả metadata riêng:

```json
{
  "active": true,
  "sub": "billing-sub-901a",
  "scope": "billing:read",
  "aud": ["https://api.example.com/billing"],
  "exp": 1893492900
}
```

Billing dùng pseudonym đó để kiểm invoice owner. Nó không thể tự nối với `orders-sub-68cf` nếu không có mapping được phép.

### Bước D — Analytics hợp lệ nhưng không cần subject

Với một token T3 được cấp thực sự cho Analytics, AS có thể trả:

```json
{
  "active": true,
  "scope": "analytics:write",
  "aud": ["https://api.partner.example/analytics"],
  "exp": 1893492900
}
```

**Không có `sub`, `username`, `client_id` hoặc scopes Orders/Billing** nếu Analytics không cần. Partner nhận đủ dữ liệu để kiểm token, nhưng không tự được quyền lập hồ sơ cá nhân.

Nếu Analytics cần user identity thật sự cho use case được phê duyệt, cần contract/authorization/dữ liệu tối thiểu khác; không tự thêm email vào introspection như đường tắt.

### Bước E — Đánh giá privacy và hiệu lực

| Kiểm thử | Kết quả mong đợi |
| --- | --- |
| Orders hỏi T1 | Chỉ Orders metadata cần thiết |
| Billing hỏi T1 chỉ dành cho Orders | `active:false` |
| Billing hỏi T2 | Chỉ Billing metadata cần thiết |
| Analytics hỏi T3 | Không trả subject/PII không cần |
| Analytics hỏi T1 | `active:false` |
| Cùng subject ở Orders/Billing | `sub` khác nhau theo RS/tenant policy |
| T1 bị revoke | AS trả inactive theo policy; cache RS được invalidated/TTL |
| Orders thiếu scope cần thiết | RS từ chối; không giả định active đồng nghĩa đủ quyền |

## 40. Ma trận kiểm thử privacy cho introspection

| Ca kiểm | Kết quả mong đợi |
| --- | --- |
| RS chưa xác thực gọi endpoint | HTTP `401` hoặc lỗi endpoint phù hợp, không trả token metadata |
| RS credential sai | HTTP `401`, không nhầm với token inactive |
| RS credential đúng nhưng không được phép gọi endpoint | Từ chối quyền endpoint theo policy |
| RS được phép gọi, token không tồn tại | `200 {"active":false}` |
| RS được phép gọi, token revoked | `200 {"active":false}` |
| RS được phép gọi, token expired | `200 {"active":false}` |
| RS được phép gọi, token thuộc RS khác | `200 {"active":false}` |
| Response inactive có `sub`, `reason`, `revoked_at` | Test phát hiện disclosure sai; loại bỏ fields |
| Token active Orders | Response chỉ fields cần cho Orders |
| Token active Billing | Response chỉ fields cần cho Billing |
| Một token đa audience được introspect bởi hai RS hợp lệ | Projection khác nhau theo RS |
| RS tự gửi `resource_server_id=Admin` | AS bỏ qua giá trị không tin cậy |
| RS gửi tenant A nhưng credential thuộc tenant B | Không vượt tenant policy |
| `scope` chứa quyền Health nhưng Orders chỉ cần Orders | Không lộ scope Health |
| `aud` liệt kê Risk Engine không liên quan | Không tiết lộ nếu contract không cần |
| `username` là email mà RS không cần | Omitted |
| `client_id` không cần cho RS | Omitted |
| `jti` không cần cho RS | Omitted |
| Pairwise `sub` cho cùng user khác RS | Không bằng nhau |
| Pairwise `sub` cho hai user cùng RS | Không collision trong thiết kế |
| Pseudonym HMAC thiếu tenant/resource context | Test phát hiện khả năng correlation |
| HMAC key rotation | Mapping/owner ACL được migrate an toàn |
| Opaque token được tra qua AS | Không lộ raw token vào log/metric |
| Introspection request qua HTTP GET query | Bị cấm theo deployment policy |
| Body logging ở proxy/APM | Raw token không bị ghi |
| Response logging ở RS | `sub`/scope không bị log tràn lan |
| Cache chỉ key theo raw token | Test phát hiện cross-RS metadata reuse |
| Cache partition theo RS/tenant/issuer/policy | Không lẫn response |
| Cache TTL vượt `exp` | Bị ngăn |
| Cache active sau revocation | Đo window theo SLA, invalidation/TTL phù hợp |
| Projection giảm trường nhưng cache cũ chưa purge | Regression phát hiện metadata cũ |
| Introspection timeout | RS fail closed; không gọi `active:true` |
| Response `active:true` thiếu audience contract | RS từ chối theo policy |
| RS cần `cnf` nhưng AS không trả | RS fail closed, không bỏ sender binding |
| Extension gửi IP/device data | Kiểm quyền, mục đích và retention |
| Cùng token bị introspect với QPS lớn | Rate limiting, detection và privacy logging |
| Partner Analytics được cấp token hợp lệ | Chỉ claim tối thiểu, không lộ PII |
| Partner bị lộ credential introspection | Revoke/rotate caller credential, giới hạn phạm vi |
| Raw token bị lộ cùng metadata | Xử lý revocation/incident riêng |
| Metadata bị lộ nhưng raw token không lộ | Đánh giá privacy, không suy token compromise vô căn cứ |

Test nên dùng ít nhất **hai RS identities, hai tenants, token đa audience, token ngoài audience, token revoked và cache thật**. Unit test chỉ so một JSON object có `active:true` sẽ bỏ qua phần lớn rủi ro privacy.

## 41. Những sai lầm thường gặp

| Sai lầm | Vì sao sai | Cách sửa |
| --- | --- | --- |
| Mọi RS đều nhận nguyên token record | Rò PII, scope và topology | Field-level projection theo RS |
| Tất cả `sub` là global user ID | Cho phép nối dữ liệu đa dịch vụ | Pseudonym theo RS/tenant khi phù hợp |
| Mặc định trả `username=email` | Lộ identifier trực tiếp không cần | Omit hoặc profile API riêng |
| Endpoint không xác thực caller | Cho phép token scanning/metadata lookup | Authn/authz introspection caller |
| Caller auth sai nhưng trả `active:false` | Che giấu lỗi RS credential, sai semantics | HTTP `401` hoặc lỗi endpoint |
| Token thuộc RS khác nhưng trả `active:true` | Tiết lộ token existence/metadata | `active:false` cho authorized query ngoài phạm vi |
| Inactive response có `reason`/`sub` | Lộ trạng thái nội bộ | Chỉ `active:false` |
| Caller tự gửi tên RS/tenant để chọn projection | Có thể lấy metadata của RS khác | Gắn policy với authenticated caller |
| Scope filtering dùng prefix không kiểm soát | Có thể leak scope hoặc nâng quyền | Allowlist explicit và giao tập quyền |
| Bỏ `aud`/`scope` mà RS vẫn cho qua | Privacy được đổi bằng lỗi authorization | Contract rõ, fail closed nếu thiếu |
| Chỉ cache theo token string | Metadata bị lẫn giữa các RS/tenant | Partition cache theo caller/issuer/tenant |
| Đưa raw token vào cache key/log | Lộ bearer credential | HMAC fingerprint + bảo vệ khóa |
| Cache indefinite | Revocation trễ và dữ liệu giữ lâu | TTL, invalidation và retention |
| Log nguyên introspection JSON | Tạo bản sao PII ở nhiều hệ thống | Structured minimal logging |
| Gửi IP/device mỗi request không đánh giá | AS có thể theo dõi người dùng | Context minimization và purpose control |
| Nghĩ opaque token tự bảo đảm privacy | Metadata có thể lộ qua endpoint/cache | Kiểm trường và caller riêng |
| Nghĩ `active:true` thay kiểm ACL | Cho phép truy cập tài nguyên trái phép | RS kiểm owner/tenant/authorization |
| Nghĩ identifier pseudonymous là anonymous | Vẫn có thể liên kết với data ở RS | Giảm dữ liệu, access control, retention |
| Bỏ `cnf` chỉ để giảm claim | Sender constraint có thể bị bypass | Trả minimum binding data cần thiết |
| AS chỉ thay projection mà không purge cache | RS vẫn thấy metadata cũ | Policy version + cache invalidation |
| Dùng introspection làm user profile API | Lẫn mục đích, tăng PII | Profile endpoint riêng với quyền rõ |

## 42. Checklist triển khai an toàn

### Authorization Server

- [ ] Introspection endpoint được bảo vệ TLS/HTTPS và caller authentication.
- [ ] Caller phải được phép gọi endpoint và được phép introspect token cụ thể.
- [ ] Token ngoài audience/tenant/quyền của RS trả `active:false`.
- [ ] Inactive response không tiết lộ lý do/`sub`/`client_id`.
- [ ] Có field-level policy theo authenticated RS và purpose.
- [ ] `scope`/`aud` projection không tự tạo quyền mới và không lộ resource khác.
- [ ] `sub` dùng service-specific pseudonym nếu cần chống correlation.
- [ ] Không trả `username`/email/PII nếu RS không cần.
- [ ] Chỉ trả `client_id`, `jti`, `iat`, tenant fields khi có mục đích rõ.
- [ ] Nếu token bound, `cnf` được trả đúng cho RS cần kiểm.
- [ ] Có rate limits, audit và phát hiện token enumeration.
- [ ] Không log raw token hoặc full introspection response.
- [ ] Có policy version và quy trình triển khai projection thay đổi.

### Resource Server

- [ ] Chỉ gửi introspection qua kênh AS tin cậy bằng credential riêng của RS.
- [ ] Kiểm `active` là boolean đúng; không coi HTTP `200` là token active.
- [ ] Nếu thiếu audience/scope/binding cần thiết, fail closed.
- [ ] Kiểm expiry, issuer, token type, scope, owner/tenant/ACL đúng contract.
- [ ] Không chuyển response introspection nguyên vẹn tới browser/partner/downstream.
- [ ] Không dùng introspection như API tra cứu email/hồ sơ user.
- [ ] Cache metadata tối thiểu, partition theo RS, issuer, tenant và policy.
- [ ] TTL cache bị giới hạn bởi `exp` và revocation/privacy policy.
- [ ] Logs/metrics không chứa raw token, `sub` hoặc toàn bộ scope theo mặc định.
- [ ] Có test token out-of-scope và credential introspection sai.

### Vận hành/Privacy

- [ ] Có inventory các fields và mục đích của từng RS.
- [ ] Có mapping định danh giả danh đủ an toàn và lifecycle key.
- [ ] Có retention cho cache, logs, audit và backups chứa metadata.
- [ ] Extension gửi IP/device/context được đánh giá riêng.
- [ ] Multi-tenant/partner được phân quyền và tách namespace.
- [ ] Incident response có thể phân biệt metadata leak với token leak.
- [ ] Khi giảm field response, purge cache/giải quyết bản sao cũ.
- [ ] Kiểm thử field privacy, replay/caching, revocation và caller auth end-to-end.

## 43. Câu hỏi tự kiểm tra

**1. Metadata introspection là gì?**  
Là thông tin AS trả cho caller được phép về trạng thái/token authorization context qua RFC 7662.

**2. Trường nào là REQUIRED trong RFC 7662 response?**  
`active`; các trường như `sub`, `scope`, `client_id`, `username`, `aud`, `exp` là OPTIONAL.

**3. Opaque token có bảo đảm AS không tiết lộ metadata không?**  
Không. Token opaque che dữ liệu khỏi người chỉ thấy chuỗi, nhưng introspection vẫn có thể tiết lộ metadata.

**4. Vì sao `username` trong introspection có thể là rủi ro?**  
Nó có thể là email hoặc identifier trực tiếp dù RS chỉ cần ID owner giả danh.

**5. RS không có quyền introspect token T cụ thể thì AS trả gì?**  
Với caller đã được phép gọi endpoint, RFC 7662 yêu cầu `{"active":false}`.

**6. Credential của RS gọi introspection sai thì có phải `active:false` không?**  
Không. Đây là lỗi caller authentication/authorization endpoint, ví dụ HTTP `401`.

**7. Vì sao không nên trả `reason=revoked_by_user` trong inactive response?**  
Nó tiết lộ trạng thái nội bộ và có thể giúp token enumeration.

**8. `client_id` trong response là RS đã gọi introspection phải không?**  
Không. Nó là OAuth client được cấp/đã yêu cầu token, không mặc nhiên là RS caller.

**9. RFC 7662 có cho AS trả response khác nhau theo RS không?**  
Có. AS có thể giảm scope và metadata tiết lộ theo protected resource.

**10. Pairwise `sub` giúp gì?**  
Giảm khả năng RS khác nhau nối dữ liệu của cùng user bằng một global identifier.

**11. Pairwise `sub` có làm dữ liệu hoàn toàn anonymous không?**  
Không. AS có thể ánh xạ về user, RS cũng có thể gắn pseudonym với dữ liệu nghiệp vụ.

**12. Vì sao `scope` là metadata privacy-sensitive?**  
Nó có thể tiết lộ những nghiệp vụ, dịch vụ và quyền user được cấp ngoài nhu cầu RS.

**13. Nếu AS không trả `aud` trong khi RS cần audience check, RS làm gì?**  
Fail closed hoặc dựa vào contract AS đã thực thi audience theo caller; không tự bỏ kiểm audience.

**14. Cache introspection chỉ theo raw token có vấn đề gì?**  
Có thể lẫn projection giữa RS/tenants, làm lộ metadata và sai authorization.

**15. Vì sao phải purge cache khi AS ngừng trả email?**  
Cache có thể tiếp tục lưu/tiết lộ response cũ dù AS đã giảm fields.

**16. RS có nên gửi IP/device của người dùng đến AS trong mọi introspection không?**  
Không mặc định. Chỉ khi có use case, trust boundary, purpose/retention và đánh giá riêng tư phù hợp.

**17. DPoP hoặc mTLS có loại bỏ nhu cầu privacy filtering không?**  
Không. Sender constraint giảm replay bearer token, nhưng introspection metadata vẫn phải giảm theo caller.

**18. Tại sao `active:true` không đủ cho phép đọc một order?**  
RS còn phải kiểm scope, audience, owner/tenant và ACL của order đó.

**19. Tần suất introspection có thể tiết lộ điều gì ngay cả khi response tối thiểu?**  
AS có thể suy luận RS nào và thời điểm nào token được sử dụng.

**20. Nếu raw token không lộ nhưng toàn bộ response chứa email/sub/scope bị log, có phải sự cố bảo mật không?**  
Có thể là **metadata privacy incident**; cần đánh giá phạm vi dữ liệu, người đọc và retention, không tự suy raw token đã bị lộ.

## 44. Tài liệu tham khảo

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html): nguồn chính; Mục 2.2 mô tả fields/response theo caller, Mục 4 bảo vệ endpoint/cache, Mục 5 Privacy Considerations và service-specific subject identifiers.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749.html): client, AS, RS, access token, grant, client authentication và scope.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html): bearer token và yêu cầu bảo vệ credential khi dùng ở HTTP.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009.html): thu hồi token và tác động tới trạng thái introspection.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700.html): best practices bảo vệ access/refresh token, sender constraint, scope/resource và rủi ro hệ thống OAuth.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449.html): sender-constrained tokens, `cnf.jkt` và proof binding.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705.html): mTLS certificate binding và `cnf.x5t#S256`.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707.html): giới hạn tài nguyên/audience.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068.html): đối chiếu claim exposure của JWT access token với opaque/reference token.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519.html): `sub`, `aud`, `iss`, `jti` và timestamp claims.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): tránh ghi PII/credential không cần và quản lý retention.
- [OWASP OAuth 2.0 Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OAuth2_Cheat_Sheet.html): triển khai OAuth security, token handling và audience/scope.

> **Ghi nhớ:** **Metadata introspection là bề mặt tiết lộ dữ liệu, không chỉ là phép kiểm `active`.** RFC 7662 cho AS trả metadata khác nhau theo RS; `active` là trường bắt buộc, nhưng các trường khác cần được lựa chọn theo **mục đích và quyền của caller**. RS không được xem token cụ thể phải nhận `active:false` sau một truy vấn được phép; còn credential introspection sai là lỗi endpoint riêng. **Giảm linkability bằng `sub` giả danh theo RS/tenant, lọc `scope`/`aud`, bỏ `username` và claims không cần, kiểm audience và owner/ACL, chia cache đúng caller/issuer/tenant, hạn chế logs/retention**. Opaque token có ích vì che claim trong chuỗi, nhưng chỉ một **chính sách disclosure xuyên suốt AS–RS–cache–logs** mới thực sự bảo vệ quyền riêng tư.
