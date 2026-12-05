# Trường `token_type` trong OAuth 2.0 Introspection Response

Trong hệ thống OAuth 2.0 sử dụng **opaque access token**, Resource Server thường không thể tự giải mã token để biết quyền truy cập, thời hạn và trạng thái thu hồi. Nó gửi token đến **introspection endpoint** của Authorization Server (AS) theo RFC 7662, nhận phản hồi JSON và đánh giá token trước khi xử lý request nghiệp vụ.

Một trường đáng chú ý trong phản hồi này là **`token_type`**. Trường đó cho biết **loại/cơ chế sử dụng token** theo quy ước OAuth 2.0, chẳng hạn `Bearer`. Tuy vậy, **`token_type` không chứng minh token còn hiệu lực, không tự xác nhận scope/audience và không nói token là opaque hay JWT**. Nó cũng **khác với `token_type_hint`** mà Resource Server gửi trong request introspection.

RFC 7662 quy định **`active` là trường bắt buộc**, còn **`token_type` là trường tùy chọn**. Vì vậy, một Resource Server an toàn cần biết cách sử dụng trường này khi có mặt, khi vắng mặt, khi xuất hiện giá trị lạ hoặc khi token có ràng buộc DPoP/mTLS. Bài học sẽ đi qua ví dụ HTTP, sơ đồ luồng xác minh, bảng quyết định, pseudocode, cache, thu hồi và bộ kiểm thử.

## 1. `token_type` nằm ở đâu trong luồng introspection?

Xét ứng dụng `Orders Portal` có opaque access token cho `Orders API`. Client trình bày token theo cơ chế Bearer; Orders API kiểm tra với Authorization Server và quyết định quyền truy cập.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant R as Orders API / Resource Server
    participant A as Authorization Server
    C->>R: GET /orders + Authorization: Bearer AT1
    R->>A: POST /introspect (token=AT1, RS xác thực riêng)
    A->>A: Xác minh RS và trạng thái token
    A-->>R: active=true, token_type=Bearer, aud, scope, exp
    R->>R: Kiểm tra active, token_type, aud, scope, exp
    R->>R: Kiểm tra quyền dữ liệu và tenant
    R-->>C: Cho phép hoặc từ chối
```

Các thành phần có trách nhiệm khác nhau:

- **Client:** gửi access token cho đúng Resource Server bằng phương thức token được cấp.
- **Resource Server:** chỉ tin dữ liệu introspection từ AS được cấu hình; kiểm tra `token_type` và quyền liên quan đến request.
- **Authorization Server:** xác thực/phân quyền bên gọi introspection, kiểm tra trạng thái token và chỉ công bố metadata cần thiết.
- **Token/Grant Store:** có thể lưu metadata như client, subject, scope, audience, hạn dùng và trạng thái thu hồi.

**Lỗi cần tránh:** API nhìn thấy `token_type="Bearer"` rồi chấp nhận request ngay. Bearer chỉ nói cách trình bày credential; token vẫn có thể hết hạn, bị thu hồi, sai audience hoặc thiếu scope.

## 2. Định nghĩa của trường `token_type` trong RFC 7662

Theo RFC 7662, `token_type` trong introspection response là loại token theo định nghĩa tại OAuth 2.0 (RFC 6749, mục 5.1). Khi có mặt:

1. Nó là một **JSON string**.
2. Nó mô tả **cơ chế sử dụng** token; ví dụ thông dụng là `Bearer`.
3. Nó là **trường tùy chọn**, không được RFC 7662 yêu cầu cho mọi token `active=true`.
4. Nó **không thay thế** `active`, `scope`, `aud`, `exp`, issuer và chính sách quyền nghiệp vụ.
5. Nó **không xác định** token đang có định dạng chuỗi opaque hay JWT tự chứa.

Theo quy ước OAuth 2.0, **giá trị tên loại token không phân biệt chữ hoa/chữ thường**. Chẳng hạn `Bearer` và `bearer` biểu thị cùng loại. Tuy nhiên, **tên thuộc tính JSON** `token_type` phải được parser đọc đúng; không nên chấp nhận tùy tiện các tên trường như `Token_Type` hoặc `tokenType` nếu hợp đồng không định nghĩa.

### Ví dụ phản hồi introspection

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": true,
  "token_type": "Bearer",
  "client_id": "orders-portal",
  "sub": "user-123",
  "aud": "orders-api",
  "scope": "orders:read",
  "exp": 1796400600
}
```

Resource Server vẫn cần xét các điều kiện sau:

- `active` đúng kiểu boolean và có giá trị `true`.
- `token_type` tương thích với cách token được trình bày trong request và chính sách của API.
- `aud` phù hợp với `orders-api`.
- `scope` bao gồm `orders:read`.
- Thời hạn `exp` và các ràng buộc khác thỏa chính sách.
- `user-123` có quyền đọc **đơn hàng cụ thể**, không chỉ có scope tổng quát.

**Chú ý:** `active` là trường duy nhất RFC 7662 bắt buộc. `aud`, `scope`, `exp` và `token_type` có thể tùy chọn theo tiêu chuẩn, nhưng **API được phép và nên yêu cầu chúng theo hợp đồng riêng** khi cần để ra quyết định an toàn.

## 3. Đừng nhầm `token_type` với các khái niệm gần giống

| Khái niệm | Vị trí | Giá trị ví dụ | Ý nghĩa thực sự |
|---|---|---|---|
| **`token_type`** | Introspection response | `Bearer` | Cách sử dụng/cơ chế trình bày token đã được AS công bố |
| **`token_type`** | Token endpoint response | `Bearer`, `DPoP` tùy profile | Cách client sử dụng access token vừa được cấp |
| **`token_type_hint`** | **Introspection request** | `access_token` hoặc `refresh_token` | Gợi ý AS tra cứu loại credential nào |
| **Loại credential** | Chính sách OAuth/OIDC | Access token, refresh token, ID token | Mục đích của token, không đồng nhất với `Bearer` |
| **Định dạng token** | Cách biểu diễn | Opaque, JWT/JWS, JWE | Cấu trúc dữ liệu, không đồng nhất với cơ chế sử dụng |
| **Sender constraint** | Ràng buộc bảo mật | `cnf.jkt` hoặc `cnf["x5t#S256"]` | Chứng minh quyền sở hữu khóa/chứng thư nếu được yêu cầu |

### 3.1. `token_type_hint` trong request không phải `token_type` trong response

Request introspection thường có dạng:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <resource-server-credentials>
Content-Type: application/x-www-form-urlencoded

token=<opaque-access-token>&token_type_hint=access_token
```

Trong request này, `token_type_hint=access_token` chỉ là **gợi ý cho AS** về mục đích của token đang kiểm tra. Theo RFC 7662, AS có thể bỏ qua hint nếu cần; đây không phải một bằng chứng mật mã. Response có thể trả `token_type="Bearer"`, không phải `"access_token"`.

**Không yêu cầu hai trường có giá trị giống nhau.** `access_token` là tên loại credential trong `token_type_hint`; `Bearer` là tên kiểu sử dụng token trong `token_type`.

### 3.2. `token_type` không cho biết opaque hay JWT

```text
Opaque access token:
    "9JxUo...<chuoi-ngau-nhien>"
    token_type = "Bearer"

JWT access token:
    "<header>.<payload>.<signature>"
    token_type = "Bearer"
```

Cả hai đều có thể là bearer token. Opaque token thường cần introspection/nguồn trạng thái tin cậy; JWT tự chứa có thể được kiểm tra chữ ký và claims cục bộ. **`token_type` không thay thế bước xác minh đó.**

### 3.3. Khác với `typ` trong JWT

Header JOSE của JWT có thể chứa `typ`, ví dụ `at+jwt` theo RFC 9068 để biểu thị loại đối tượng JWT. Đây **không phải** `token_type` của OAuth. Không được dùng `typ` từ một JWT chưa xác minh để thay cho phản hồi introspection hoặc chứng cứ token hợp lệ.

## 4. Giá trị `Bearer` và ý nghĩa bảo mật

**Bearer token** theo RFC 6750 là credential mà bên sở hữu token có thể trình bày để truy cập tài nguyên theo quyền được cấp, không cần chứng minh quyền sở hữu một khóa mật mã gắn riêng với token như cơ chế proof-of-possession thuần túy.

Client thường gửi:

```http
GET /orders/123 HTTP/1.1
Host: orders.example.test
Authorization: Bearer opaque-AT-orders
```

AS có thể trả giá trị chữ thường:

```json
{
  "active": true,
  "token_type": "bearer",
  "aud": "orders-api",
  "scope": "orders:read",
  "exp": 1796400600
}
```

API có thể chuẩn hóa `bearer` thành `Bearer` trong bộ xử lý loại token. Nhưng **không được** vì thấy tên Bearer mà bỏ qua `active`, scope, audience hay quyền trên đối tượng.

### Bảo vệ bearer token

- Chỉ truyền bearer access token qua **TLS** và gửi đến đúng API.
- Không đặt token trong URL/query string hoặc log; tránh rò rỉ qua lịch sử, proxy, tracing, exception.
- Giới hạn TTL, audience, scope theo quyền được cấp.
- Cấu hình introspection cache có thời hạn và cơ chế thu hồi phù hợp.
- Khi cần chống replay mạnh hơn, cân nhắc sender-constrained access token.

**Entropy cao bảo vệ trước việc đoán token**, nhưng không bảo vệ bearer token đã bị sao chép. `token_type="Bearer"` cũng không chứng minh token không bị đánh cắp.

## 5. DPoP: khi `token_type` gắn với proof sở hữu khóa

OAuth 2.0 DPoP (RFC 9449) cho phép phát hành access token được **ràng buộc với khóa công khai của client**. Trong token response của luồng này, AS dùng loại `DPoP` để client biết cơ chế phải sử dụng. Trong hệ thống introspection có công bố loại DPoP theo hợp đồng, Resource Server có thể nhận `token_type="DPoP"`.

Điều này **không có nghĩa chỉ cần đọc `token_type` để xác minh DPoP**. Resource Server phải:

1. Biết khóa đã được token ràng buộc, ví dụ metadata `cnf.jkt` chứa thumbprint khóa công khai theo profile.
2. Yêu cầu client gửi token bằng scheme DPoP và proof phù hợp.
3. Xác minh chữ ký proof, HTTP method `htm`, target URI `htu`, thời điểm `iat`, `jti` chống replay, `ath` ràng buộc với access token và nonce khi được yêu cầu.
4. Đối chiếu khóa của proof với khóa trong metadata token.
5. Kiểm tra tiếp `active`, audience, scope, thời hạn và quyền nghiệp vụ.

Ví dụ request:

```http
GET /orders/123 HTTP/1.1
Host: orders.example.test
Authorization: DPoP <dpop-bound-access-token>
DPoP: <signed-proof-jwt>
```

Ví dụ response introspection **trong hệ thống hỗ trợ trả metadata DPoP**:

```json
{
  "active": true,
  "token_type": "DPoP",
  "aud": "orders-api",
  "scope": "orders:read",
  "cnf": {
    "jkt": "<jwk-thumbprint>"
  },
  "exp": 1796400600
}
```

Nếu API chỉ hỗ trợ Bearer, nó phải **từ chối DPoP token không được hỗ trợ**, không bỏ qua proof và coi DPoP như Bearer. Nếu API hỗ trợ cả hai, cần ngăn client chọn đường yếu hơn khi token yêu cầu proof.

### 5.1. mTLS-bound access token có thể vẫn mang `Bearer`

Theo RFC 8705, access token có thể được ràng buộc với chứng thư client mTLS; metadata xác nhận ràng buộc có thể chứa `cnf` và `x5t#S256`. Tùy hợp đồng, `token_type` vẫn có thể là `Bearer` dù Resource Server **phải kiểm tra ràng buộc chứng thư trong kết nối/request**.

Vì vậy, không suy ra “`token_type=Bearer` nghĩa là token không có sender constraint”. **Cách dùng token và cơ chế ràng buộc khóa** cần được đánh giá cùng nhau.

## 6. `token_type` vắng mặt: trường tùy chọn không phải quyền mặc định

RFC 7662 cho phép introspection response đang hoạt động **không chứa `token_type`**:

```json
{
  "active": true,
  "aud": "orders-api",
  "scope": "orders:read",
  "exp": 1796400600
}
```

Thiếu trường tùy chọn không tự làm phản hồi sai chuẩn. Tuy nhiên, Resource Server phải có **quy tắc tin cậy**:

| Hợp đồng AS/API | Khi `token_type` thiếu | Hành động phù hợp |
|---|---|---|
| API chỉ hỗ trợ Bearer, AS bảo đảm mọi access token cho audience này chỉ được sử dụng theo Bearer, không có ràng buộc khác | Đã có cơ sở bên ngoài response để xác định loại | Có thể xét tiếp các điều kiện nếu hợp đồng rõ ràng và đáng tin |
| API phải phân biệt Bearer với DPoP bằng introspection | Không có dữ kiện cần để chọn proof | **Từ chối**, trừ khi có nguồn xác minh khác được thiết kế |
| Hợp đồng nội bộ quy định AS luôn trả `token_type` | Vi phạm hợp đồng tích hợp | **Từ chối** và ghi lỗi contract |
| `active=false` và không có `token_type` | Bình thường: token không hoạt động | Từ chối token; không yêu cầu trường tùy chọn |

API **không được tự động mặc định Bearer** trong mô hình có thể tồn tại DPoP/mTLS khi không biết token có ràng buộc nào. Nếu đã có một hợp đồng tin cậy chỉ có Bearer, API đang dựa vào **hợp đồng đó**, chứ không suy ra dữ kiện từ một trường không tồn tại.

### 6.1. Phân biệt vắng mặt và sai kiểu

Các phản hồi sau có trường `token_type` sai kiểu:

```json
{"active": true, "token_type": null}
```

```json
{"active": true, "token_type": 123}
```

```json
{"active": true, "token_type": {"scheme": "Bearer"}}
```

Không ép kiểu các giá trị này thành string để chấp nhận. `token_type="access_token"` cũng không tương đương `Bearer`: đây thường là tên credential dùng trong **`token_type_hint`**, không phải tên cơ chế trình bày được API hỗ trợ.

## 7. Ma trận quyết định kiểm tra `token_type`

| `active` | `token_type` | Phương thức trình bày | Kết quả |
|---|---|---|---|
| Boolean `false` | Không có | Bất kỳ | **Từ chối**; không cần metadata tùy chọn |
| Boolean `true` | `Bearer` | `Authorization: Bearer ...` | Xét tiếp audience/scope/hạn dùng/quyền |
| Boolean `true` | `bearer` | Bearer | Cùng nghĩa với `Bearer`, xét tiếp quyền |
| Boolean `true` | `DPoP` | DPoP kèm proof đúng | Chỉ xét tiếp khi API triển khai/kiểm chứng DPoP |
| Boolean `true` | `DPoP` | Bearer không có proof | **Từ chối**, không downgrade |
| Boolean `true` | `Bearer` | DPoP request | Từ chối nếu không khớp hợp đồng trình bày |
| Boolean `true` | `UnknownType` | Bất kỳ | Từ chối loại chưa được cho phép |
| Boolean `true` | Thiếu | Bearer | Chỉ dựa vào **hợp đồng AS/API đáng tin** nếu có |
| Boolean `true` | `null`, number, object | Bất kỳ | Từ chối theo lỗi schema/contract |
| String `"true"` | `Bearer` | Bearer | Từ chối vì `active` phải là boolean |

### Quy tắc chuẩn hóa

```text
if type(token_type) != JSON_STRING:
    reject
if equals_ignore_case(token_type, "Bearer"):
    usage_scheme = BEARER
else if equals_ignore_case(token_type, "DPoP") and DPoP_supported:
    usage_scheme = DPOP
else:
    reject_unsupported_type
```

Không dùng `startsWith("Bearer")` hay `contains("bearer")` để chấp nhận `BearerLegacy`/`FakeBearer`. Chỉ nhận **giá trị được định nghĩa và được API hỗ trợ**; nếu có token type riêng, cần hợp đồng tích hợp và kiểm thử riêng.

## 8. Ví dụ HTTP đầy đủ

### 8.1. Client gửi token tới Orders API

```http
GET /orders/123 HTTP/1.1
Host: orders.example.test
Authorization: Bearer opaque-AT-orders-123
```

### 8.2. Resource Server gửi request introspection

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <resource-server-credentials>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opaque-AT-orders-123&token_type_hint=access_token
```

Ở request này, `Authorization: Basic ...` là **credential của Resource Server**; `token=...` là **token của client cần kiểm tra**. Giao tiếp phải qua TLS, xác minh đúng AS và form-encode token đúng cách. Không gửi bearer token đến endpoint không đáng tin hoặc để client chọn URL introspection.

### 8.3. AS trả kết quả

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": true,
  "token_type": "Bearer",
  "client_id": "orders-portal",
  "sub": "user-123",
  "aud": "orders-api",
  "scope": "orders:read",
  "exp": 1796400600
}
```

API phải kiểm tra theo thứ tự: AS đáng tin → `active === true` → `token_type` và cách trình bày phù hợp → ràng buộc sender constraint nếu có → `aud` và `scope` → `exp`/trạng thái → quyền trên **đơn hàng 123**. HTTP 200 của introspection **không** phải lệnh cho phép API trả HTTP 200.

### 8.4. Khi token không còn hiệu lực

```json
{"active": false}
```

Không có `token_type` là bình thường. Resource Server từ chối access token; với Bearer API, thường trả `401 Unauthorized` và `invalid_token` theo RFC 6750 khi phù hợp.

## 9. Phân biệt lỗi introspection với trạng thái token

| Kết quả phía AS | Ý nghĩa | API nên làm gì? |
|---|---|---|
| HTTP 200, `active=true`, `token_type=Bearer` | AS cho biết token đang hoạt động và kiểu sử dụng | Kiểm tra tiếp quyền |
| HTTP 200, `active=false` | Token không hoạt động hoặc không được công bố trạng thái | Từ chối credential |
| HTTP 200, `active=true`, loại không hỗ trợ | Không thể áp dụng đúng cơ chế bảo mật | Từ chối an toàn |
| HTTP 401/403 từ introspection | Resource Server có thể xác thực/phân quyền gọi AS sai | Lỗi tích hợp, **không** kết luận token user bị revoke |
| HTTP 429, 5xx, timeout | Không có dữ liệu xác minh mới đáng tin | Cache còn hạn theo policy hoặc **fail closed** |
| HTTP 200, JSON có `active="true"` | Sai kiểu dữ liệu bắt buộc | Không cho phép token |

Phía Resource Server, mã lỗi thường phân biệt:

- **401:** thiếu token, token inactive/hết hạn, loại hoặc audience không được chấp nhận theo hợp đồng.
- **403:** token đã xác minh nhưng thiếu scope hoặc quyền nghiệp vụ.
- **503:** introspection không khả dụng và không có cache đáng tin còn hạn, tùy hợp đồng API.

Không biến timeout thành `active:false` như một kết luận đã được AS xác minh; càng không biến timeout thành `active:true` để giữ availability.

## 10. Pseudocode: xác minh `token_type` tại API

Giả mã sau chỉ mô tả logic, không thay thế việc triển khai TLS, JSON parser, credential Resource Server, sender proof và chính sách nghiệp vụ:

```text
authorize(request, required_aud, required_scope):
    incoming_scheme, token = extract_one_authorization_credential(request)
    if token missing or malformed:
        return HTTP_401

    response = introspect_or_reuse_valid_cache(
        token, configured_AS, resource_server_credentials
    )
    if response.unavailable:
        return HTTP_503  # Không cho phép token chưa xác minh.
    if response.http_status != 200 or invalid_json(response.body):
        return HTTP_503

    metadata = response.body
    if type(metadata.active) != BOOLEAN:
        return REJECT_CONTRACT_ERROR
    if metadata.active == false:
        return HTTP_401

    if token_type_present(metadata):
        if type(metadata.token_type) != STRING:
            return REJECT_CONTRACT_ERROR
        usage = map_supported_type(metadata.token_type)
        if usage == UNKNOWN:
            return HTTP_401
    else:
        usage = determine_type_from_explicit_trusted_AS_contract()
        if usage == UNKNOWN:
            return REJECT_CONTRACT_ERROR

    if usage does_not_match incoming_scheme:
        return HTTP_401

    if sender_binding_required(metadata, trusted_contract):
        if not verify_proof_or_certificate(request, metadata):
            return HTTP_401

    if expired_or_not_yet_valid(metadata, trusted_contract):
        return HTTP_401
    if not audience_contains(metadata.aud, required_aud):
        return HTTP_401
    if not scope_contains(metadata.scope, required_scope):
        return HTTP_403
    if not authorized_for_business_object(metadata.sub, request):
        return HTTP_403_OR_404_PER_POLICY
    return ALLOW
```

**Điều kiện:** `introspect_or_reuse_valid_cache` phải trả dữ liệu **từ AS tin cậy hoặc cache trong TTL hợp lệ**. Nếu API có chính sách riêng về `exp` bắt buộc, thiếu `exp` phải bị xử lý theo chính sách đó. Mỗi request DPoP/mTLS vẫn cần bằng chứng mới/khớp trên request hiện tại.

## 11. Cache introspection có chứa `token_type`

Resource Server có thể cache phản hồi `active=true` để giảm độ trễ và tải tới AS. Nhưng **`token_type` không được cache như một giấy phép truy cập độc lập**.

Sai:

```text
Request đầu: AS trả active=true, token_type=Bearer.
Request sau: tìm thấy cache token_type=Bearer -> cho phép ngay.
```

Đúng: cache chỉ tái sử dụng **kết quả xác minh** trong TTL và vẫn yêu cầu kiểm tra `active`, `aud`, `scope`, thời hạn và quyền nghiệp vụ.

### 11.1. Giới hạn TTL

Khi introspection response có `exp`, TTL dương nên được giới hạn:

```text
cache_ttl = min(policy_ttl, max(0, token_exp - now))
```

Nếu token chỉ còn 4 giây mà policy TTL 15 giây, cache không được tồn tại quá hạn token. Nếu `exp` vắng mặt, API cần giới hạn TTL riêng đủ chặt hoặc từ chối khi chính sách bắt buộc có `exp`.

Cache key nên tính đến token và ngữ cảnh AS/Resource Server đáng tin; không log raw bearer token hoặc dùng token nguyên văn trong dashboard/metric label. Có thể dùng fingerprint/HMAC làm khóa cache trong một thiết kế phù hợp.

### 11.2. Thu hồi và sender constraint khi dùng cache

Nếu AS thu hồi token khi API còn cache `active=true`, API có thể tiếp tục chấp nhận token trong phần TTL còn lại. Đó là **độ trễ thu hồi**, cần được đo và giảm bằng TTL, invalidation hoặc kiểm tra trạng thái mới ở thao tác nhạy cảm.

Cache metadata `token_type=DPoP` và `cnf.jkt` **không thay** việc xác minh **DPoP proof của từng request**. Tương tự, cache của mTLS-bound token không thay kiểm tra chứng thư gắn với request/kết nối hiện tại.

## 12. Tình huống thực tế: Orders API hỗ trợ Bearer và DPoP

Nền tảng bán hàng có hai client cùng gọi `Orders API`:

- `Orders Portal` sử dụng opaque Bearer access token.
- `Orders Mobile` sử dụng DPoP-bound access token.
- Authorization Server cung cấp introspection và metadata theo cơ chế token mà từng client được cấp.

| Tình huống | `token_type` từ AS | Client trình bày | Quyết định đúng |
|---|---|---|---|
| Portal có token hợp lệ | Bearer | Bearer, đủ scope/audience | Cho phép khi đủ quyền trên dữ liệu |
| Mobile có token hợp lệ | DPoP | DPoP và proof hợp lệ | Cho phép khi đủ quyền trên dữ liệu |
| Mobile token bị sao chép | DPoP | Bearer không proof | Từ chối |
| Mobile gửi proof sai khóa | DPoP | DPoP proof không hợp lệ | Từ chối |
| Token bị revoke | Thường không có khi `active=false` | Bất kỳ | Từ chối |
| Token active nhưng sai audience | Bearer | Bearer | Từ chối ở Orders API |
| AS tạm mất kết nối | Không có response xác minh mới | Bất kỳ | Cache còn hạn nếu policy cho phép; nếu không fail closed |

Thành công của cơ chế này phụ thuộc việc API **không hạ cấp DPoP thành Bearer**, đồng thời **không coi Bearer là đủ quyền**. Đối với opaque token, introspection giúp API lấy trạng thái và chính sách từ AS, còn API luôn giữ trách nhiệm bảo vệ dữ liệu cụ thể.

## 13. Các ca kiểm thử nên có

| Ca kiểm thử | Dữ liệu đầu vào/response | Kỳ vọng |
|---|---|---|
| Bearer thông thường | `active=true`, `token_type="Bearer"` | Xét tiếp aud/scope/quyền |
| Bearer viết thường | `token_type="bearer"` | Chuẩn hóa đúng theo OAuth |
| Token không hoạt động | `active=false`, thiếu `token_type` | Từ chối mà không yêu cầu trường tùy chọn |
| Thiếu loại token | `active=true`, không có `token_type` | Thực thi đúng chính sách AS/API |
| Trường sai kiểu | `token_type=null` hoặc 123 | Từ chối lỗi contract |
| Loại không biết | `token_type="UnknownType"` | Không chấp nhận |
| Nhầm hint | `token_type="access_token"` | Không coi như Bearer |
| DPoP bị dùng như Bearer | `token_type="DPoP"`, request Bearer | Từ chối chống downgrade |
| DPoP proof giả | `ath`/`htu`/`jti` hoặc khóa không khớp | Từ chối |
| mTLS-bound token | `cnf.x5t#S256` không khớp chứng thư | Từ chối dù `token_type=Bearer` |
| Token còn active nhưng sai aud | `aud=payments-api` | Orders API từ chối |
| Token thiếu scope | Không có `orders:write` cho endpoint ghi | 403 hoặc hợp đồng tương đương |
| Cache gần hết hạn | `exp` còn 3 giây, TTL cấu hình 15 giây | Không cache quá `exp` |
| AS lỗi mạng | Timeout, không cache hợp lệ | Fail closed, lỗi dịch vụ |
| Introspection credential sai | HTTP 401 từ AS | Không đồng nghĩa access token inactive |

Theo dõi thêm tỷ lệ `token_type` không hỗ trợ, lỗi sender proof, cache hit/miss và độ trễ từ lúc AS thu hồi đến khi API từ chối. **Không đưa raw access token, DPoP proof hay credential introspection vào log**.

## 14. Những hiểu lầm phổ biến

**“`token_type` phải có giá trị `access_token`.”** Sai. `access_token` thường dùng trong `token_type_hint`; `token_type` là tên cơ chế như `Bearer`.

**“`token_type="Bearer"` nghĩa là token có định dạng opaque.”** Sai. JWT access token cũng có thể là Bearer.

**“Có `token_type="Bearer"` nghĩa là token đang hợp lệ.”** Sai. Phải kiểm tra `active`, thời hạn và metadata khác.

**“RFC 7662 bắt buộc mọi response active có `token_type`.”** Sai. Đây là trường tùy chọn.

**“Thiếu `token_type` thì luôn cho phép Bearer.”** Sai. Chỉ có thể dựa vào một hợp đồng AS/API đáng tin và rõ ràng; nếu không đủ dữ kiện, từ chối.

**“HTTP 200 của introspection đồng nghĩa API phải trả 200.”** Sai. HTTP 200 có thể chứa `active:false`; ngay cả token active cũng có thể thiếu quyền.

**“Bearer nghĩa là không cần kiểm tra `cnf`.”** Sai. Một số token vẫn có ràng buộc mTLS hoặc sender constraint theo profile.

**“DPoP token có thể gửi dưới dạng Bearer nếu AS báo active.”** Sai. Điều này bỏ qua bằng chứng sở hữu khóa.

**“`token_type` do client tự đặt trong header cũng đáng tin.”** Sai. API chỉ tin AS được cấu hình hoặc hợp đồng xác minh có căn cứ, không tin tuyên bố tự do của client.

## 15. Checklist triển khai và kết luận

### Checklist

1. Định nghĩa **các giá trị `token_type` được hỗ trợ** cho từng Resource Server.
2. Phân biệt `token_type`, `token_type_hint`, access/refresh/ID token và opaque/JWT.
3. Gửi introspection qua TLS đến AS đáng tin, xác thực Resource Server riêng và không log raw token.
4. Kiểm tra `active` đúng kiểu boolean; xử lý `active=false` trước khi xét metadata tùy chọn.
5. Với token active, kiểm tra `token_type` đúng JSON string nếu xuất hiện; chuẩn hóa tên loại theo quy ước OAuth.
6. Nếu trường vắng mặt, thực thi **hợp đồng AS/API** rõ ràng hoặc từ chối khi thiếu dữ kiện.
7. Không chấp nhận loại lạ hoặc cho phép client hạ cấp DPoP thành Bearer.
8. Kiểm tra DPoP proof/mTLS binding khi token và chính sách yêu cầu.
9. Luôn kiểm tra audience, scope, hạn dùng, issuer và quyền trên tài nguyên cụ thể.
10. Cache introspection có TTL giới hạn và chính sách thu hồi; mỗi request vẫn kiểm tra sender proof khi cần.
11. Phân biệt token inactive với HTTP 401 của introspection, timeout hoặc 5xx; fail closed khi không thể xác minh.
12. Kiểm thử đầy đủ trường thiếu/sai kiểu, case-insensitive, downgrade, sender constraint, thu hồi và lỗi dịch vụ.

### Kết luận

**`token_type` trong introspection response** mô tả **loại/cơ chế sử dụng token** mà Authorization Server công bố, thường là `Bearer` và có thể là loại khác theo profile được hỗ trợ như `DPoP`. Đây là trường **tùy chọn** trong RFC 7662, không đồng nghĩa với `token_type_hint`, không phải trạng thái `active` và không xác định token là opaque hay JWT.

Với **opaque access token**, bảo mật được bảo đảm khi Resource Server kết hợp **`active`, loại token hoặc hợp đồng tin cậy, scope, audience, hạn dùng, sender constraint và quyền nghiệp vụ**, đồng thời quản lý đúng cache, thu hồi và xử lý sự cố. Cơ chế này ngăn **token confusion**, **downgrade** và việc chấp nhận token chỉ vì có tên loại quen thuộc.

**Tài liệu chuẩn tham khảo:** RFC 6749 (OAuth 2.0, các mục 5.1 và 7.1), RFC 6750 (Bearer Token Usage), **RFC 7662 (OAuth 2.0 Token Introspection, mục 2.2)**, RFC 8705 (OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens), RFC 9068 (JWT Profile for OAuth 2.0 Access Tokens), RFC 9449 (DPoP) và RFC 9700 (OAuth 2.0 Security Best Current Practice).
