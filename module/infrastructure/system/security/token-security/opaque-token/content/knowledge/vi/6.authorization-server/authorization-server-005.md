# Authorization Server cấp access token trong OAuth 2.0

Trong OAuth 2.0, **Authorization Server (AS)** chịu trách nhiệm đánh giá một yêu cầu cấp quyền, quyết định client có được cấp quyền truy cập hay không, rồi **phát hành access token** để client trình cho **Resource Server (RS)**. Nếu token được phát hành ở dạng **opaque**, client và RS không thể tự suy ra thông tin ủy quyền đáng tin cậy bằng cách đọc chuỗi token. AS cần lưu giữ hoặc quản lý ánh xạ từ token tới trạng thái và metadata; RS thường xác minh qua **token introspection**.

Bài học này thuộc chương **Authorization Server** của module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**. Trọng tâm là quy trình **cấp access token an toàn**: xác minh client và grant, xác định subject/scope/audience, sinh opaque token có entropy cao, lưu trạng thái, trả token đúng giao thức, kiểm soát thời hạn, refresh, thu hồi và đảm bảo việc introspection sau đó phản ánh quyết định của AS.

## 1. Cấp access token là quyết định ủy quyền, không chỉ là sinh chuỗi ngẫu nhiên

Giả sử một ứng dụng `sales-portal` muốn gọi `orders-api` để đọc đơn hàng. Trước khi cấp token, AS phải xác định ít nhất:

- **Ai yêu cầu?** Client nào đang gọi token endpoint, được đăng ký với cơ chế xác thực nào, và có được phép dùng grant tương ứng không?
- **Được cấp quyền từ đâu?** Với Authorization Code, yêu cầu phải dựa trên một authorization code hợp lệ và các ràng buộc trong giao dịch ủy quyền; với Client Credentials, quyền dựa trên chính sách dành cho client.
- **Token đại diện cho ai?** Chủ thể là người dùng, tổ chức, service hay ngữ cảnh khác? Không được tự cho rằng mọi access token đều có người dùng đăng nhập.
- **Được thực hiện việc gì?** Scope thực sự được cho phép có thể **nhỏ hơn** scope client yêu cầu.
- **Được dùng ở đâu?** Audience/resource phải phù hợp API nhận token và chính sách AS, không phải một giá trị tùy ý do client áp đặt.
- **Được dùng đến khi nào?** Thời hạn và các điều kiện hủy hiệu lực phải phù hợp rủi ro và chính sách.

Chỉ khi các điều kiện được thỏa mãn, AS mới phát hành access token và trả về qua kênh được bảo vệ. Nếu không đạt, token endpoint trả lỗi thích hợp, **không phát hành token với quyền mặc định rộng hơn**.

| Thành phần | Vai trò trong thời điểm phát hành |
| --- | --- |
| Client | Gửi yêu cầu lấy token theo grant đã được phép sử dụng và bảo vệ kết quả nhận được. |
| Authorization Server | Xác minh request, client/grant, quyết định scope/audience, sinh token, lưu hiệu lực và trả response. |
| Resource Owner | Có thể tham gia đăng nhập/đồng ý cấp quyền trong luồng có người dùng; không tham gia trong mọi loại grant. |
| Resource Server | Không phát hành token; nhận và xác minh token về sau trước khi bảo vệ tài nguyên. |

## 2. Luồng tổng quát từ grant đến access token

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant AS as Authorization Server
    participant DB as Token State Store
    participant RS as Resource Server
    C->>AS: POST /token (grant + thông tin cần thiết)
    AS->>AS: Xác thực client nếu cần; kiểm tra grant và ràng buộc
    AS->>AS: Tính scope, audience, subject, thời hạn
    AS->>AS: Sinh opaque access token bằng CSPRNG
    AS->>DB: Lưu fingerprint/token handle và metadata (atomic)
    DB-->>AS: Lưu thành công
    AS-->>C: 200 access_token, token_type, expires_in, scope
    C->>RS: Authorization: Bearer opaque-token
    RS->>AS: Introspection (RS được cấp quyền)
    AS->>DB: Tra trạng thái token
    DB-->>AS: Chưa hết hạn, chưa bị thu hồi, metadata
    AS-->>RS: active + metadata phù hợp
    RS->>RS: Kiểm tra aud, scope, quyền truy cập tài nguyên
```

Trong thực tế, xác thực client có thể xảy ra ở một tầng riêng; các bước phát hành và ghi token có thể do nhiều dịch vụ thực hiện. Tuy vậy, yêu cầu cốt lõi là **không trả thành công token mà hệ thống xác minh về sau không thể nhận diện**. Nếu lưu trạng thái phát hành thất bại, AS phải trả lỗi và không xác nhận token là dùng được.

## 3. Những grant thường gặp và bằng chứng AS cần kiểm tra

OAuth 2.0 quy định nhiều cơ chế cấp quyền (authorization grant). Token endpoint không được chấp nhận grant chỉ vì request ghi đúng tên `grant_type`.

### 3.1. Authorization Code kết hợp PKCE

Thích hợp cho ứng dụng có người dùng, bao gồm web app và nhiều public client. Người dùng được chuyển tới authorization endpoint; sau khi đăng nhập và phê duyệt theo chính sách, client nhận **authorization code** rồi đổi code lấy access token.

Ví dụ token request (giá trị giả):

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&code=code_example_once&redirect_uri=https%3A%2F%2Fapp.example.test%2Fcallback&client_id=sales-portal&code_verifier=example-pkce-verifier
```

**Ví dụ minh họa cú pháp, không phải một giao dịch PKCE chạy được**: `code_verifier` thực tế phải đáp ứng yêu cầu độ dài/bảng ký tự và khớp `code_challenge` đã gửi khi bắt đầu ủy quyền. Các điều kiện quan trọng AS phải kiểm tra:

1. Code tồn tại, **chưa sử dụng**, chưa hết hạn và được cấp cho **đúng client**.
2. `redirect_uri` trong yêu cầu đổi code (khi cần theo giao dịch) khớp giá trị đã ràng buộc lúc ủy quyền; callback và redirect được xác thực chặt chẽ.
3. **PKCE**: tính lại challenge từ `code_verifier` theo phương thức đã ràng buộc, ưu tiên `S256`; từ chối khi verifier không hợp lệ.
4. Xác thực confidential client theo phương thức đã đăng ký; đối với public client, `client_id` **không phải bằng chứng bí mật** để xác thực client.
5. Code được **tiêu thụ một lần** một cách nguyên tử, tránh hai request đồng thời cùng đổi được một code.
6. Token phát hành chỉ phản ánh subject, scope, audience và các ràng buộc đã được phê duyệt trong giao dịch ủy quyền.

Nếu code đã hết hạn, sai client, sai PKCE hoặc đã dùng, AS trả lỗi phù hợp (thường là `invalid_grant`). Không trả lý do nội bộ hoặc nội dung bí mật của code cho bên gọi.

### 3.2. Client Credentials

Backend service có thể xin token để gọi API **nhân danh chính ứng dụng**, không có bước người dùng cho phép theo thời gian thực:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <base64url-khong-phai-vi-du-bat-buoc>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=inventory.read
```

Header trên là placeholder mô tả vị trí thông tin xác thực, **không phải chuỗi Basic hợp lệ**; khi triển khai, `Basic` dùng base64 chuẩn của cặp `client_id:client_secret` đã mã hóa theo quy tắc HTTP Basic, hoặc dùng một phương thức xác thực client khác được AS đăng ký (ví dụ `private_key_jwt`/mTLS). Client Credentials thường dành cho **confidential clients** có thể xác thực đáng tin cậy.

AS phải xác thực client, kiểm tra client có quyền dùng `client_credentials`, scope nào được cấp và audience nào được phép truy cập. Không tự gán subject là người dùng bất kỳ; nếu phát hành claim chủ thể, diễn giải nhất quán theo kiểu service/client của hệ thống.

### 3.3. Refresh Token

Nếu client được cấp refresh token và chính sách cho phép làm mới, client gửi refresh token tới **token endpoint** để lấy access token mới:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=refresh_example_secret&client_id=sales-portal
```

AS phải kiểm tra refresh token có thật, còn hạn, chưa bị thu hồi, ràng buộc đúng client và các ràng buộc bổ sung đã thiết kế. Nếu sử dụng refresh token rotation, việc đổi refresh token cũ lấy token mới phải có **cơ chế nguyên tử và phát hiện tái sử dụng** phù hợp. Scope trong lần refresh không được **mở rộng quá phạm vi đã được cấp** chỉ bằng cách client thay request; AS có thể cấp lại phạm vi hẹp hơn do chính sách thay đổi.

Refresh token **không gửi tới Resource Server**. Không phải mọi grant hoặc client đều được cấp refresh token, ví dụ phản hồi Client Credentials thường không nên có refresh token theo OAuth 2.0.

## 4. AS xác định scope và audience trước khi cấp

Scope và audience là hai trục độc lập:

- **Scope**: hành động client được phép yêu cầu, chẳng hạn `orders.read`, `orders.write`.
- **Audience/resource**: API được dự kiến chấp nhận token, chẳng hạn `orders-api`. Audience có thể là định danh hoặc URI tùy hợp đồng AS/RS.

Ví dụ client yêu cầu `orders.read orders.write` nhưng đã được phê duyệt chỉ `orders.read`. AS phải cấp đúng phạm vi hợp lệ, hoặc từ chối nếu không thể đáp ứng chính sách. AS không được sao chép nguyên scope client gửi mà bỏ qua quyền đã cấp.

| Đầu vào | AS phải đối chiếu với | Kết quả cấp quyền |
| --- | --- | --- |
| Client yêu cầu scope | Scope client được đăng ký, đồng ý của người dùng, quyền hiện hành, chính sách nghiệp vụ | Tập scope được cấp, không mở rộng ngoài quyền hợp lệ |
| Client yêu cầu resource | Resource mà client có quyền yêu cầu và AS quản lý | Audience cụ thể, được RS tương ứng nhận biết |
| Chủ thể/người dùng | Giao dịch đăng nhập và ủy quyền, nhóm/quyền tổ chức và các ràng buộc | `sub`/ngữ cảnh chủ thể đáng tin cậy |
| Chính sách thời hạn | Loại client, grant, dữ liệu/động tác rủi ro, yêu cầu thu hồi | `issued_at`, `expires_at`, giới hạn phiên |

Nếu AS hỗ trợ **OAuth 2.0 Resource Indicators (RFC 8707)**, client có thể truyền `resource` để chỉ đích API, ví dụ:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=orders.read&resource=https%3A%2F%2Forders.example.test%2F
```

Request này chỉ minh họa trường `resource`; còn cần **xác thực client thực tế** theo cơ chế được đăng ký. AS không buộc phải hỗ trợ RFC 8707; nếu hỗ trợ, phải kiểm tra đích được phép và ánh xạ sang audience thống nhất. Không lấy URL bất kỳ do client gửi rồi mặc định cấp quyền cho mọi Resource Server.

**Quy tắc quan trọng:** Resource Server không được xem `scope=orders.read` là quyền đọc mọi đơn hàng. API vẫn phải kiểm tra tenant, quyền sở hữu bản ghi và chính sách truy cập tại thời điểm gọi.

## 5. Sinh opaque access token an toàn

Với opaque token, giá trị token nên là một **secret không đoán được**, được tạo từ bộ sinh số ngẫu nhiên mật mã (CSPRNG). Giá trị có entropy cao, không chứa thông tin cá nhân và không có quan hệ suy đoán được giữa các token.

Quy trình khái niệm:

1. Sau khi chấp thuận grant, sinh ít nhất **256 bit ngẫu nhiên** (một lựa chọn bảo thủ cho token bearer).
2. Mã hóa thành chuỗi URL-safe (ví dụ base64url không padding) hoặc định dạng token mà AS quy định. Ví dụ từ 32 byte ngẫu nhiên thường tạo 43 ký tự base64url.
3. Kiểm tra ràng buộc tính duy nhất ở tầng lưu trữ; nếu có va chạm cực hiếm, sinh lại và xử lý lỗi an toàn.
4. Không ghép `client_id`, email, quyền, `user_id` hoặc thời điểm phát hành dạng dễ đoán thành token raw nếu không có thiết kế bảo mật được đánh giá.
5. Chỉ trả token cho client **sau khi** metadata bắt buộc đã được ghi nhận thành công.

Ví dụ mã giả dùng các primitive mật mã có sẵn của runtime:

```text
function issueOpaqueAccessToken(approvedGrant):
    policy = resolveEffectivePolicy(approvedGrant)
    assert policy.clientAllowed
    assert policy.scopesAllowed
    assert policy.audienceAllowed

    rawToken = secureRandomBytes(32)
    tokenValue = base64urlNoPadding(rawToken)
    lookupKey = HMAC_SHA256(serverSecret, tokenValue)

    record = {
        lookupKey: lookupKey,
        clientId: policy.clientId,
        subject: policy.subject,
        scopes: policy.scopes,
        audiences: policy.audiences,
        issuedAt: now(),
        expiresAt: now() + policy.ttl,
        revokedAt: null,
        status: "active",
        grantContext: policy.boundContext
    }

    persistAtomically(record)  // thất bại: không trả token
    return { access_token: tokenValue, token_type: "Bearer",
             expires_in: policy.ttl, scope: join(policy.scopes, " ") }
```

Đây là **mã giả kiến trúc**, không phải thư viện OAuth hoàn chỉnh. Một hệ thống thực tế cần xác định thời gian tại một điểm nhất quán, xử lý lỗi lưu trữ, ánh xạ khóa, giới hạn tốc độ, audit, ràng buộc client và giao dịch refresh/code một lần. `HMAC_SHA256` với secret riêng phía máy chủ là một cách tạo **khóa tra cứu không để lộ token thô**; nếu sử dụng cách khác, vẫn cần chứng minh dữ liệu lưu trữ không làm lộ bearer secret. Không hard-code `serverSecret` trong source code.

### Tại sao nên tránh lưu token thô?

Opaque bearer token là bí mật có thể dùng để gọi API. Nếu database hoặc log bị lộ và lưu token raw, người có bản sao có thể thử trình token còn hiệu lực. AS có thể lưu **fingerprint** (ví dụ HMAC của token dưới khóa riêng) để phục vụ tra cứu; khi introspection nhận token, hệ thống tính cùng fingerprint và tra bản ghi. Bảo vệ khóa HMAC độc lập với database, giới hạn truy cập bản ghi và loại token khỏi log.

Việc dùng fingerprint không thay thế **TLS**, phân quyền database hoặc thu hồi token. Mặt khác, nếu token đã có entropy đủ mạnh, bản băm dùng để tra cứu không làm token trở nên “dễ đoán”; yếu tố quyết định là cách sinh, cất giữ và sử dụng token.

## 6. Metadata tối thiểu và tính nhất quán khi lưu token

Một bản ghi opaque token điển hình cần đủ thông tin để AS xác minh và trả metadata phù hợp cho RS:

| Trường bản ghi (ví dụ) | Ý nghĩa |
| --- | --- |
| `token_hash` / `lookup_key` | Khóa tra token từ giá trị bí mật do client trình. |
| `client_id` | Client được cấp token. |
| `subject` | Chủ thể liên quan nếu có; phải hiểu đúng kiểu grant. |
| `scope` | Quyền được cấp chính thức. |
| `audience` | Resource/API đích. |
| `issued_at`, `expires_at` | Mốc phát hành và hết hạn. |
| `revoked_at` / trạng thái | Trạng thái thu hồi hoặc vô hiệu hóa sớm. |
| `authorization_context` | Ràng buộc theo phiên, grant, tenant, consent hoặc chính sách phù hợp. |
| `binding` (nếu có) | Thông tin ràng buộc sender-constrained token như mTLS/DPoP theo thiết kế. |

Một số hệ thống còn lưu `token_family_id`, phiên đăng nhập, phiên bản chính sách, dấu vết audit hoặc thông tin dùng để xóa theo hạn. Đừng mặc định mọi trường trên phải được trả cho client hoặc RS; **lưu trữ nội bộ** và **dữ liệu introspection** cần được phân quyền riêng.

Các trạng thái cần rõ ràng: **active**, **expired**, **revoked**, có thể kèm suspended hay invalid theo yêu cầu nghiệp vụ. Trạng thái `expired` có thể tính từ thời gian mà không cần cập nhật từng bản ghi theo lịch. Khi thu hồi và introspection xảy ra đồng thời, thiết kế phải xác định tính nhất quán đủ mạnh để đáp ứng yêu cầu độ trễ thu hồi.

## 7. Trả token response đúng OAuth 2.0

Sau khi phát hành thành công, token endpoint thường trả JSON qua HTTPS:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "opq_demo_DYkWd3y7yGL",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "orders.read"
}
```

Giá trị token và `expires_in` ở đây chỉ minh họa. Trong OAuth 2.0, `access_token` và `token_type` là trường bắt buộc ở response cấp token thành công; `expires_in` được khuyến nghị. Nếu scope được cấp **khác scope client yêu cầu**, `scope` phải được trả về để client biết quyền thực tế; AS có thể trả scope cả khi không thay đổi.

Response có thể kèm `refresh_token` **nếu** grant và chính sách cho phép. Refresh token cần được sinh, ràng buộc, lưu và thu hồi theo quy tắc riêng; không đánh đồng nó với access token. Không trả nội dung bí mật, record nội bộ, khóa HMAC hay thông tin không cần thiết.

Nên đặt `Cache-Control: no-store` và `Pragma: no-cache` để các bộ đệm trung gian không lưu response chứa token. AS phải dùng TLS, tránh ghi token ra access log, trace, analytics và xử lý CORS/redirect theo chính sách client đã đăng ký.

## 8. Thời hạn token, rotation và thay đổi quyền

AS lựa chọn thời hạn của access token dựa trên mức rủi ro và yêu cầu nghiệp vụ, chẳng hạn token ngắn hơn cho API nhạy cảm. Không có một thời hạn phổ quát bắt buộc cho mọi hệ thống.

- **Hết hạn (`expires_at`)**: introspection phải phản ánh token không còn hoạt động khi đã quá thời hạn, bất kể client vẫn giữ chuỗi token.
- **Thu hồi trước hạn**: AS có thể đổi trạng thái token do đăng xuất, vi phạm chính sách, chủ tài khoản bị khóa hoặc nghi ngờ rò rỉ token.
- **Refresh token rotation**: client đổi refresh token và có thể được cấp access token mới cùng refresh token mới; AS cần xử lý vòng đời token cũ và phát hiện tái sử dụng theo chính sách.
- **Thay đổi quyền**: nếu người dùng bị rút quyền `orders.read`, hệ thống phải quyết định token cũ bị thu hồi, introspection tính lại trạng thái hay RS kiểm tra quyền động. Không giả định metadata bất biến mãi đến lúc hết hạn là đủ an toàn.
- **Phiên/consent**: nếu token được gắn vào phiên hoặc sự đồng ý của người dùng, cách kết thúc phiên/thu hồi consent phải liên kết với hiệu lực token theo quy định của AS.

Ví dụ AS cấp opaque access token có TTL 15 phút lúc 08:00. Lúc 08:04, người dùng đăng xuất; AS đánh dấu token bị thu hồi. Lời gọi introspection sau đó có thể trả `active: false`. Nhưng nếu RS cache trước đó kết quả `active: true` trong 30 giây, **khả năng chấp nhận token sau thu hồi còn phụ thuộc TTL và chính sách cache của RS**. Vì vậy phải có mục tiêu cụ thể về độ trễ vô hiệu hóa, không chỉ dựa vào việc AS hỗ trợ endpoint thu hồi.

## 9. Mối quan hệ giữa phát hành và introspection

Opaque token không tự chứa claim để RS kiểm chứng độc lập. Theo **RFC 7662**, introspection endpoint giúp thành phần được AS cấp quyền xác định token có đang hoạt động và lấy metadata được phép công bố.

Ví dụ RS gửi:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <xac-thuc-resource-server>
Content-Type: application/x-www-form-urlencoded

token=opq_demo_DYkWd3y7yGL&token_type_hint=access_token
```

Đây là ví dụ về **vị trí các trường**, không phải request có credential thực. Endpoint introspection phải được bảo vệ; cách xác thực RS tùy cấu hình AS, không nhất thiết là HTTP Basic. Trường `token_type_hint` chỉ là gợi ý, không được tin như bằng chứng token thuộc loại đó.

Phản hồi khi token đang hoạt động có thể là:

```json
{
  "active": true,
  "scope": "orders.read",
  "client_id": "sales-portal",
  "sub": "user-123",
  "aud": "orders-api",
  "token_type": "Bearer",
  "exp": 1795000900
}
```

Mốc `exp` là giá trị giả. **Chỉ `active` là trường cốt lõi** theo RFC 7662; các trường khác tùy cấu hình. AS nên cung cấp đủ metadata mà RS được phép biết để kiểm tra issuer/audience/scope và policy. AS phải giới hạn thông tin trả về theo quyền của bên introspect, tránh cho một RS bất kỳ khám phá token và dữ liệu của resource khác.

Khi token không tồn tại, đã hết hạn, bị thu hồi hoặc RS không được phép biết trạng thái chi tiết, phản hồi phù hợp thường là:

```json
{
  "active": false
}
```

**Resource Server phải tự quyết định phân quyền** sau introspection. AS xác nhận token còn hoạt động và metadata liên quan, nhưng scope `orders.read` không có nghĩa user được đọc mọi đơn hàng; RS cần kiểm tra tenant, chủ sở hữu và quy tắc nghiệp vụ.

## 10. Khi nào AS nên phát hành JWT thay opaque token?

AS có thể phát hành **JWT access token** khi hệ thống yêu cầu RS xác minh chữ ký và claim cục bộ để giảm phụ thuộc introspection. Hai cách tiếp cận có đánh đổi:

| Khía cạnh | Opaque access token | JWT access token |
| --- | --- | --- |
| Phát hành | AS sinh token bí mật, lưu mapping/trạng thái. | AS tạo claim rồi ký bằng khóa ký được bảo vệ. |
| Xác minh ở RS | Thường introspection qua AS hoặc cơ chế kiểm tra tin cậy. | RS xác minh chữ ký bằng khóa tin cậy và kiểm tra claim. |
| Thu hồi | AS có thể trả `active: false`, nhưng RS cache có thể làm chậm nhận biết. | Chữ ký hợp lệ không cho biết việc token bị thu hồi sau phát hành; cần cơ chế bổ sung nếu muốn thu hồi sớm. |
| Riêng tư của metadata | Token raw không tự công khai scope/subject/audience. | JWT ký thông thường có payload đọc được; không nên chứa dữ liệu nhạy cảm. |
| Chi phí vận hành | Kho trạng thái, độ sẵn sàng introspection, cache và chính sách thu hồi. | Quản lý private key, JWKS, rotation, kiểm tra chuẩn JWT và kế hoạch sự cố khóa. |

**Cả hai đều cần audience, scope, thời hạn và xác minh tại RS.** JWT không tự an toàn hơn opaque. Nếu JWT dùng dưới dạng bearer, kẻ lấy được chuỗi token còn hạn vẫn có thể thử phát lại; chữ ký không xác thực bên gửi HTTP.

Nếu dùng JWT access token theo **RFC 9068**, AS và RS phải thống nhất profile token, issuer, audience, typ, thuật toán, khóa, các claim bắt buộc và cách xử lý nhầm loại token. Không được dùng ID token của OpenID Connect thay access token tại API.

## 11. Xử lý lỗi token endpoint an toàn

AS cần từ chối rõ ràng nhưng không làm lộ bí mật hoặc thông tin nội bộ khi phát hành thất bại:

| Mã OAuth | Ví dụ nguyên nhân | Hành vi mong muốn |
| --- | --- | --- |
| `invalid_request` | Thiếu tham số bắt buộc, tham số trùng hoặc sai định dạng. | Trả lỗi client; không phát hành token. |
| `invalid_client` | Client authentication thất bại hoặc không xác định được client cần xác thực. | Trả lỗi phù hợp, thường HTTP 401 khi dùng header xác thực, hạn chế tiết lộ thông tin. |
| `invalid_grant` | Authorization code hết hạn, sai PKCE, đã dùng; refresh token bị thu hồi. | Từ chối grant; không cấp token. |
| `unauthorized_client` | Client không được dùng grant yêu cầu. | Từ chối grant dù client đã xác thực thành công. |
| `unsupported_grant_type` | AS không hỗ trợ grant được nêu. | Không cố đoán grant thay thế. |
| `invalid_scope` | Scope không hợp lệ, không nhận diện được hoặc vượt chính sách. | Từ chối hoặc xử lý phạm vi theo quy tắc giao thức và chính sách đã thống nhất. |
| `invalid_target` (nếu hỗ trợ RFC 8707) | Resource yêu cầu không hợp lệ hoặc không được phép. | Từ chối audience/resource không được hỗ trợ. |

Ví dụ lỗi token endpoint:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "error": "invalid_grant"
}
```

Không trả access token một phần khi ghi trạng thái thất bại. Những lỗi hạ tầng nội bộ (database, HSM, KMS, dịch vụ chính sách) cần được phản hồi và giám sát phù hợp; không tự đổi thành “grant hợp lệ” hay thử cấp token không được quản lý. Dùng rate limiting và giám sát để ngăn brute force đối với client authentication, authorization code và refresh token.

## 12. Thiết kế khả năng chịu lỗi của dịch vụ phát hành

Authorization Server là thành phần trung tâm; lỗi tại token endpoint có thể khiến client không xin được token mới ngay cả khi RS còn phục vụ token đã phát hành. Các yêu cầu vận hành quan trọng:

1. **Kho trạng thái bền vững và nhất quán**: ghi token và trạng thái tiêu thụ authorization code/refresh token theo giao dịch phù hợp; tránh cấp trùng do race condition.
2. **Độ sẵn sàng của AS**: có cơ chế dự phòng, giám sát lỗi cấp token, giới hạn retry và timeout; không mở rộng quyền vì hệ thống chính sách tạm thời unavailable.
3. **CSPRNG và quản lý khóa/secret**: chỉ dùng primitive mật mã hệ thống đáng tin cậy, bảo vệ secret HMAC, khóa ký JWT và credential của client.
4. **Dọn dẹp token cũ**: có quy trình xóa trạng thái đã hết hạn theo thời gian lưu cần thiết, đồng thời không xóa sớm dữ liệu phục vụ điều tra hoặc phát hiện refresh-token reuse theo chính sách.
5. **Audit không chứa bí mật**: ghi quyết định cấp/từ chối, client, grant, tài nguyên, thời gian, correlation ID và lý do ở mức an toàn; không ghi raw access token, authorization code hay refresh token.
6. **Đối chiếu phát hành và xác minh**: có metric số token cấp, lỗi token endpoint, số introspection trả `active: false`, độ trễ thu hồi, cache hit tại RS (nếu hệ thống có số liệu).

### Sự cố minh họa: database ghi thất bại sau khi đã sinh token

Giả sử AS sinh một chuỗi opaque ngẫu nhiên, nhưng không thể ghi bản ghi `token_hash` cùng scope/audience/expiration vào kho trạng thái. Nếu AS vẫn trả `200 OK` với token đó, client sẽ nhận một token mà RS không introspect được. Hệ thống tạo ra lỗi khó truy vết và có thể khuyến khích triển khai workaround không an toàn.

**Hành vi đúng:** coi giao dịch cấp token là thất bại, không trả access token, phát sinh audit/metric không chứa secret và để client xử lý lỗi dịch vụ có giới hạn. Nếu request được thử lại, AS phải quản lý an toàn trạng thái authorization code hoặc refresh token một lần; tránh tình huống “token đã cấp nhưng response mất” làm hai nhánh xử lý tạo các token không nhất quán.

## 13. Ví dụ xuyên suốt: cấp opaque access token cho `orders-api`

Giả sử client `sales-portal` đã hoàn thành Authorization Code + PKCE cho người dùng `user-123`, xin `orders.read orders.write` nhưng người dùng chỉ được phê duyệt `orders.read`.

1. AS kiểm tra authorization code một lần, client và PKCE, cùng thời hạn code; nếu sai thì trả `invalid_grant`.
2. AS đối chiếu chính sách client, consent/quyền người dùng và audience `orders-api`; xác định scope cuối cùng là **`orders.read`**.
3. AS tạo opaque token bằng CSPRNG, ví dụ chuỗi giả `opq_example_QvN3...`; tính khóa tra cứu và ghi metadata: `client_id=sales-portal`, `sub=user-123`, `aud=orders-api`, `scope=orders.read`, `expires_at`, trạng thái hoạt động.
4. Sau khi ghi thành công, AS trả `access_token`, `token_type=Bearer`, `expires_in` và **`scope=orders.read`**, vì scope thực tế khác yêu cầu ban đầu.
5. Client gọi `orders-api` bằng `Authorization: Bearer ...`. RS introspect với AS; AS xác minh fingerprint, thời hạn và trạng thái, rồi trả metadata được phép.
6. RS kiểm tra audience/scope và quyền xem đơn hàng cụ thể trước khi trả dữ liệu. Nếu token bị thu hồi ở phút thứ 2, AS thay trạng thái để introspection tiếp theo phản ánh `active: false`; tốc độ RS ngừng chấp nhận còn tùy cache đã phê duyệt.

### Những sai lầm cần tránh

- Phát token trước khi hoàn thành xác minh grant và ghi trạng thái.
- Dùng `Math.random()`, timestamp, counter hoặc thông tin có thể đoán làm access token.
- Sao chép nguyên `scope`/`resource` do client yêu cầu mà không đối chiếu quyền.
- Dùng refresh token hoặc ID token thay cho access token khi gọi API.
- Để AS trả `active: true` cho token đã hết hạn hoặc bị thu hồi do logic cache/trạng thái sai.
- Cho phép bất kỳ client nào tự introspect token của client khác và xem metadata nhạy cảm.
- Coi sự cố của database/introspection là lý do để bỏ qua xác minh.
- Quên chính sách đối với token đã phát hành khi khóa tài khoản, thu hồi consent hoặc quyền trong tổ chức thay đổi.

## 14. Tự kiểm tra

1. Vì sao việc sinh 256 bit ngẫu nhiên vẫn chưa đủ để **cấp** một opaque access token đúng đắn?
2. AS phải kiểm tra những gì trước khi đổi authorization code lấy access token trong luồng Authorization Code + PKCE?
3. Nếu client xin `orders.read orders.write` nhưng chỉ được cấp `orders.read`, token response cần thể hiện điều gì?
4. Tại sao `audience` không thể được quyết định chỉ bằng URL bất kỳ mà client gửi?
5. Nếu token đã bị thu hồi nhưng RS cache `active: true`, AS và RS phải thống nhất yêu cầu gì về thời gian nhận biết thu hồi?
6. Vì sao lưu fingerprint của opaque bearer token hữu ích hơn lưu chuỗi token thô trong kho trạng thái?
7. Cấp JWT thay opaque token ảnh hưởng thế nào tới hạ tầng khóa, introspection và bài toán thu hồi?
8. Nếu lưu trạng thái token thất bại, Authorization Server nên trả gì và vì sao?

**Ghi nhớ:** phát hành access token là kết quả của **xác minh grant + quyết định quyền + tạo token an toàn + quản lý trạng thái nhất quán**. Với opaque access token, Authorization Server cần phối hợp chặt với Resource Server thông qua introspection để các quyết định về scope, audience, thời hạn và thu hồi được thực thi đúng. Caching và khả năng chịu lỗi phải được thiết kế cùng mức rủi ro chấp nhận được, không phải bổ sung tùy tiện sau khi hệ thống chạy.

**Tài liệu chuẩn tham khảo:** RFC 6749 (OAuth 2.0 Authorization Framework), RFC 6750 (Bearer Token Usage), RFC 7636 (PKCE), RFC 7009 (Token Revocation), RFC 7662 (Token Introspection), RFC 8707 (Resource Indicators), RFC 9068 (JWT Profile for Access Tokens) và RFC 9700 (OAuth 2.0 Security Best Current Practice).
