# Kết luận validation: từ bằng chứng token đến quyết định truy cập an toàn

## 1. “Kết luận validation” nghĩa là gì?

Khi **Resource Server (RS)** nhận một request kèm OAuth 2.0 access token, mục tiêu cuối cùng không đơn thuần là trả lời “chuỗi token trông có hợp lệ không?”, mà là quyết định **có đủ bằng chứng đáng tin để xử lý hành động đang được yêu cầu hay không**.

Với **opaque access token**, RS không đọc được quyền hạn bằng cách giải mã chuỗi. RS thường hỏi **Authorization Server (AS)** qua **token introspection** (RFC 7662). AS có thể xác nhận token đang hoạt động bằng `active=true` và cung cấp metadata, nhưng điều đó **chưa đủ** để RS cho phép request: token còn phải đúng issuer/tài nguyên đích (**audience**), đúng thời gian, đủ **scope** và đáp ứng **quyền nghiệp vụ**.

Chẳng hạn, một token đang hoạt động và có `scope=tasks:read` nhưng được cấp cho `billing-api` không thể dùng để gọi `tasks-api`. Ngược lại, token dành cho `tasks-api` có thể được xác minh thành công nhưng người dùng vẫn không được xem công việc thuộc dự án của người khác.

Trong module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**, bài này kết nối việc cấp token, introspection, xác minh và vòng đời token thành một **kết luận có thể thực thi ở API**. Phần quan trọng nhất là không đánh đồng:

1. **Token được xác minh**: RS có bằng chứng token là access token được chấp nhận từ nguồn tin cậy cho API này.
2. **Request được ủy quyền**: token đã được xác minh, đủ scope và chủ thể có quyền thực hiện hành động cụ thể.
3. **Không thể xác minh**: RS thiếu bằng chứng vì AS, mạng, cache hoặc dữ liệu phản hồi gặp lỗi. Trạng thái này **không** có nghĩa token tự động hợp lệ hay chắc chắn đã bị thu hồi.

> **Nguyên tắc an toàn:** Không cho phép truy cập khi chưa có bằng chứng xác minh còn đáng tin và quyết định phân quyền hợp lệ. Lỗi không xác minh được phải được xử lý theo **fail closed**, nhưng cần được phân loại riêng để vận hành và Client không hiểu nhầm.

## 2. Ba tầng kết luận cần tách riêng

Một thiết kế tốt tách thành ba tầng: **token verification**, **API authorization** và **HTTP response mapping**.

| Tầng | Câu hỏi | Ví dụ kết luận |
|---|---|---|
| **Tầng 1: Xác minh token** | Có xác minh được token từ AS/issuer tin cậy và dành cho RS này không? | `VERIFIED`, `REJECTED`, `INDETERMINATE`. |
| **Tầng 2: Phân quyền request** | Với ngữ cảnh token đã xác minh, request có đúng scope và quyền trên tài nguyên không? | `PERMIT`, `DENY`, `INDETERMINATE`. |
| **Tầng 3: Phản hồi API** | RS trả dữ liệu hay lỗi HTTP nào cho Client? | `2xx`, `401`, `403`, `404` hoặc lỗi dịch vụ `5xx` phù hợp. |

Một **kết luận token verification** không nên chứa sẵn câu trả lời “được đọc mọi task”; nó chỉ cung cấp ngữ cảnh đáng tin cho lớp phân quyền.

### 2.1. Ba trạng thái kết luận kỹ thuật của token

| Trạng thái | Ý nghĩa | RS có được cho phép request ngay? |
|---|---|---|
| **`VERIFIED`** | Đã xác minh đủ điều kiện về nguồn, trạng thái, audience, loại token và thời hạn theo hợp đồng. | **Chưa**; phải kiểm scope và quyền nghiệp vụ. |
| **`REJECTED`** | Đã có bằng chứng tin cậy rằng token không đáp ứng policy: `active=false`, sai audience, hết hạn, JWT chữ ký sai… | **Không**. Thường trả `401` ở tầng xác thực. |
| **`INDETERMINATE`** | Không thu được kết quả tin cậy do timeout/5xx/TLS lỗi, dữ liệu phản hồi sai schema hoặc phụ thuộc xác minh không khả dụng. | **Không** khi không có cache còn hiệu lực. Trả lỗi dịch vụ phù hợp, đồng thời cảnh báo vận hành. |

Không nên dùng Boolean `isValid` duy nhất nếu ứng dụng cần phân biệt token thực sự sai và hệ thống đang gặp lỗi xác minh. Hai trường hợp đều không được **PERMIT**, nhưng có cách xử lý, retry, số liệu và thông báo khác nhau.

### 2.2. Kết luận sau khi phân quyền

Với token đã `VERIFIED`:

- **`PERMIT`:** audience đúng, scope đủ và chính sách tài nguyên/tenant/ownership cũng cho phép.
- **`DENY_INSUFFICIENT_SCOPE`:** token hợp lệ cho RS nhưng thiếu scope của hành động, thường ánh xạ thành `403 insufficient_scope`.
- **`DENY_RESOURCE_POLICY`:** token đủ scope nhưng subject/service không được thao tác trên bản ghi cụ thể; trả `403` hoặc `404` theo chính sách tránh tiết lộ sự tồn tại tài nguyên.
- **`INDETERMINATE_POLICY`:** không thể xác minh một điều kiện quyền bắt buộc (ví dụ dịch vụ quyền động đang lỗi); fail closed với lỗi dịch vụ thích hợp, **không** mặc định cho phép.

Kết luận cuối cùng cho request chỉ có thể là **cho phép** khi *mọi điều kiện bắt buộc* đều vượt qua.

## 3. Nguồn bằng chứng cho kết luận validation

### 3.1. Opaque access token: introspection

Với opaque token, RS thường gửi token tới endpoint introspection tin cậy và xác thực với AS bằng credential/cơ chế thích hợp.

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <credential-rieng-cua-resource-server>
Content-Type: application/x-www-form-urlencoded

token=opq_7c2_example&token_type_hint=access_token
```

Nếu AS trả response thành công như sau:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "active": true,
  "scope": "tasks:read",
  "client_id": "tasks-web",
  "sub": "user-42",
  "aud": "https://tasks-api.example.com",
  "iss": "https://auth.example.com",
  "exp": 1893456000,
  "token_type": "Bearer"
}
```

RS có **đầu vào tin cậy để tiếp tục đánh giá**, chứ chưa mặc định đã `PERMIT`. Các metadata ngoài `active` là tùy chọn theo RFC 7662. Hợp đồng AS–RS phải quy định trường nào **bắt buộc** đối với API, cách diễn giải kiểu dữ liệu và hành vi khi trường bị thiếu.

Ví dụ nếu API bắt buộc `aud` nhưng response không có `aud`, RS **không được tự tạo audience** từ `Host` do Client gửi để lấp chỗ trống.

### 3.2. Phản hồi `active=false` là từ chối token

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": false
}
```

Đây là response introspection **thành công về giao thức** nhưng mang **kết luận token không hoạt động**. RS từ chối request. Không tự suy đoán lý do: token có thể hết hạn, đã bị thu hồi, không tồn tại hoặc AS không được phép tiết lộ thông tin cho RS.

`active` phải là **Boolean**. `"active":"true"` hoặc `"active":1` là sai schema, không được ép kiểu rồi cho phép.

### 3.3. Lỗi endpoint không phải `active=false`

```http
HTTP/1.1 503 Service Unavailable
Content-Type: application/json

{
  "error": "temporarily_unavailable"
}
```

Hoặc RS có thể gặp timeout, lỗi TLS, response HTML hay thông tin xác thực RS với AS bị từ chối. Đây là trạng thái **không thu được kết quả introspection đáng tin**, không phải response `active=false` hợp lệ. RS phải xử lý như `INDETERMINATE`: fail closed; có thể dùng kết quả cache **còn hạn theo chính sách** nếu tồn tại, còn không trả lỗi dịch vụ phù hợp.

### 3.4. JWT access token: bằng chứng xác minh khác

Với JWT access token được cấu hình để xác minh cục bộ, RS phải xác minh:

- JWT thuộc **profile access token** được chấp nhận (ví dụ RFC 9068), không phải ID token bị dùng nhầm.
- Chữ ký dùng thuật toán nằm trong **allowlist**, public key lấy từ issuer/JWKS **đã cấu hình tin cậy**, không từ URL bất kỳ do token chỉ định.
- `iss`, `aud`, `exp`, `nbf` nếu có, token type và các claims bắt buộc đáp ứng hợp đồng.
- Nếu token là **sender-constrained** (ví dụ mTLS hoặc DPoP), bằng chứng sở hữu khóa/chứng chỉ phải được xác minh theo giao thức, không chỉ đọc một claim.

**Giải mã JWT để nhìn `scope` hay `aud` không phải xác minh**. Một JWT có chữ ký đúng nhưng sai audience vẫn bị **REJECTED**. So sánh với opaque: JWT có thể xác minh cục bộ, nhưng revocation trước `exp` sẽ cần cơ chế kiểm tra trạng thái bổ sung nếu policy đòi phản ánh tức thời.

## 4. Mô hình quyết định cuối cùng tại Resource Server

```mermaid
flowchart TD
    A[Nhận request có Bearer token] --> B{Token được hỗ trợ và có đúng một giá trị?}
    B -->|Không| U[REJECTED: 401]
    B -->|Có| C[Chọn bộ xác minh theo cấu hình tin cậy]
    C --> D{Có bằng chứng xác minh còn hiệu lực?}
    D -->|Lỗi hệ thống, không có cache hợp lệ| Z[INDETERMINATE: fail closed]
    D -->|Bằng chứng cho thấy token sai| U
    D -->|Có| E{Nguồn, audience, loại và thời hạn hợp lệ?}
    E -->|Không| U
    E -->|Có| F[Token VERIFIED]
    F --> G{Scope đủ cho action?}
    G -->|Không| X[DENY_SCOPE: 403]
    G -->|Có| H{Quyền tài nguyên / tenant đủ?}
    H -->|Không| Y[DENY_RESOURCE: 403 hoặc 404]
    H -->|Không thể kiểm do lỗi hệ thống| Z
    H -->|Có| I[PERMIT: xử lý request]
```

Sơ đồ minh họa quy trình ra quyết định, không yêu cầu tất cả thư viện thực thi từng bước theo đúng thứ tự hình vẽ. **Điều kiện quyết định mới là bắt buộc:** thiếu bất kỳ điều kiện xác minh hoặc phân quyền nào mà policy yêu cầu thì request không được tiếp tục.

### 4.1. Dữ liệu đầu vào chính sách RS

RS nên có các thông tin **được quản lý bên server**, không lấy từ header tùy ý của người gọi:

```yaml
# Cấu hình minh họa, không phải schema chuẩn của RFC.
resourceServer:
  trustedAuthorizationServer: https://auth.example.com
  introspectionEndpoint: https://auth.example.com/oauth2/introspect
  acceptedTokenProfiles:
    - opaque_bearer
  expectedAudiences:
    - https://tasks-api.example.com
  routes:
    GET:/v1/tasks:
      requiredScopes: [tasks:read]
    POST:/v1/tasks:
      requiredScopes: [tasks:write]
  requireAudience: true
  failClosed: true
  maxPositiveIntrospectionCacheTtlSeconds: 15
```

Ví dụ không chứa credential introspection. Credential phải ở kho bí mật/secret manager, dùng TLS và phương thức AS hỗ trợ. Việc đặt `failClosed=true` trong file **chỉ biểu diễn ý định thiết kế**, không thay được kiểm thử xử lý lỗi thực tế.

### 4.2. Những điều kiện cần kết luận

| Điều kiện | Opaque token (qua introspection) | JWT access token |
|---|---|---|
| **AS/issuer tin cậy** | Chỉ gọi endpoint đã cấu hình, xác thực RS và kiểm tra issuer theo hợp đồng. | Chỉ tin issuer đã cấu hình; xác minh chữ ký bằng khóa tin cậy của issuer. |
| **Trạng thái token** | `active=true` kiểu Boolean từ response thành công, hoặc cache hợp lệ. | Chữ ký và claims hợp lệ; trạng thái thu hồi bổ sung khi policy yêu cầu. |
| **Token profile/type** | Chỉ nhận access token/cơ chế bearer được RS chấp nhận. | Kiểm `typ`/profile access token; không nhận ID token thay access token. |
| **Audience** | So `aud` được AS công bố với expected audience. | So claim `aud` **sau** khi chữ ký đã được xác minh. |
| **Thời hạn** | Tôn trọng `exp` khi được cung cấp/yêu cầu; không cache vượt expiration. | Kiểm `exp`, `nbf` và clock skew có giới hạn theo profile. |
| **Scope** | Parse `scope` từ metadata AS đáng tin thành tập quyền chính xác. | Parse scope đã được AS ký theo profile, không tự suy luận quyền. |
| **Quyền trên tài nguyên** | RS kiểm ownership/project/tenant/permission hiện hành. | Cùng chính sách tài nguyên; JWT không thay thế kiểm tra này. |

RFC 7662 yêu cầu trường `active`; các metadata khác là tùy chọn theo tiêu chuẩn. Tuy vậy, **nếu RS cần trường nào để đưa ra kết luận an toàn thì phải ràng buộc trường ấy thành bắt buộc trong hợp đồng tích hợp**. Không áp dụng mặc định “thiếu scope/audience thì cho phép tất cả”.

## 5. Phân biệt `VERIFIED` với `PERMIT` bằng ví dụ

Giả sử RS là `https://tasks-api.example.com`; API có hai route:

- `GET /v1/tasks` cần `tasks:read`.
- `POST /v1/tasks` cần `tasks:write`.

AS introspection trả:

```json
{
  "active": true,
  "iss": "https://auth.example.com",
  "aud": "https://tasks-api.example.com",
  "scope": "tasks:read",
  "sub": "user-42",
  "client_id": "tasks-web",
  "exp": 1893456000
}
```

Sau khi RS kiểm issuer, audience, trạng thái, thời hạn và profile:

| Request | Kết luận verification | Kiểm tra quyền | Kết luận request |
|---|---|---|---|
| `GET /v1/tasks` của dự án mà user được xem | `VERIFIED` | Scope đọc và ownership đều đạt | `PERMIT`, có thể trả `200`. |
| `POST /v1/tasks` | `VERIFIED` | Thiếu `tasks:write` | `DENY_INSUFFICIENT_SCOPE`, thường `403`. |
| `GET /v1/tasks/secret` của dự án khác | `VERIFIED` | Thiếu quyền trên bản ghi | `DENY_RESOURCE_POLICY`, `403`/`404` theo policy. |
| `GET /v1/tasks` khi token hết hạn | `REJECTED` | Không được thực hiện | `401 invalid_token`. |
| `GET /v1/tasks` khi AS introspection timeout, cache miss | `INDETERMINATE` | Chưa thể xác minh | Fail closed, lỗi dịch vụ như `503`. |

**Đặc biệt:** token dành cho `billing-api` mà có `tasks:read` **không đạt `VERIFIED` tại Tasks API**, dù scope là chuỗi đúng. Audience phải được kiểm độc lập với scope.

## 6. Đề xuất giao diện kết luận nội bộ rõ ràng

Nếu mọi lớp API chỉ nhận Boolean `valid`, các phần mềm khác nhau dễ hiểu sai và xử lý lỗi không nhất quán. Có thể chuẩn hóa kết quả dưới dạng **kiểu dữ liệu phân biệt** (discriminated outcome).

Ví dụ cấu trúc logic:

```text
TokenValidationOutcome =
  VERIFIED {
    trusted_issuer,
    validated_audiences,
    granted_scopes,
    subject_or_service,
    client_id,
    expires_at_if_available,
    validated_at,
    token_profile,
    optional_binding_context
  }
  | REJECTED {
    reason_code
  }
  | INDETERMINATE {
    reason_code,
    dependency
  }

RequestAuthorizationOutcome =
  PERMIT
  | DENY_INSUFFICIENT_SCOPE
  | DENY_RESOURCE_POLICY
  | INDETERMINATE_POLICY
```

Các cấu trúc trên chỉ là **mẫu thiết kế nội bộ**, không phải định dạng response chuẩn của RFC 7662.

### 6.1. Dữ liệu chỉ xuất hiện khi đã xác minh

Phần `VERIFIED` mới được phép chứa security context được API sử dụng. Không tạo một object `VerifiedTokenContext` từ JSON body do Client gửi, từ JWT chưa xác minh, hoặc từ một introspection response có `active="true"` sai kiểu.

Với token service-to-service qua Client Credentials, `subject_or_service` phải thể hiện đúng ngữ nghĩa của grant; **không tự gán `sub` là người dùng**. Có thể dựa vào `client_id` và metadata được AS xác nhận để áp dụng service policy.

### 6.2. Mã lý do phục vụ vận hành

| Mã nội bộ gợi ý | Nhóm | Ví dụ nguyên nhân |
|---|---|---|
| `TOKEN_MISSING` | `REJECTED` | Không có Bearer token. |
| `TOKEN_INACTIVE` | `REJECTED` | AS trả `active=false`. |
| `TOKEN_EXPIRED` | `REJECTED` | Hết `exp` theo policy tin cậy. |
| `TOKEN_WRONG_AUDIENCE` | `REJECTED` | Token dành cho API khác. |
| `TOKEN_UNTRUSTED_ISSUER` | `REJECTED` | AS/issuer không được tin. |
| `TOKEN_PROFILE_INVALID` | `REJECTED` | Dùng ID token/loại token sai hoặc JWT chữ ký/claims sai. |
| `INSUFFICIENT_SCOPE` | `DENY` | Token hợp lệ nhưng không có quyền của endpoint. |
| `RESOURCE_ACCESS_DENIED` | `DENY` | Không được truy cập task/tenant đó. |
| `INTROSPECTION_UNAVAILABLE` | `INDETERMINATE` | Timeout, lỗi TLS hoặc upstream `5xx`. |
| `INTROSPECTION_SCHEMA_ERROR` | `INDETERMINATE` | Response HTTP thành công nhưng JSON sai schema. |
| `POLICY_DEPENDENCY_UNAVAILABLE` | `INDETERMINATE_POLICY` | Hệ thống quyền bắt buộc tạm không khả dụng. |

Mã trên là **tên gợi ý**, không phải mã OAuth chuẩn. Không đưa đầy đủ mã lý do nhạy cảm vào HTTP response cho người gọi ngoài; dùng **log an toàn và telemetry** để phục vụ chẩn đoán. Một token `active=false` chỉ cho phép kết luận `TOKEN_INACTIVE`, **không** cho phép suy ra chắc `TOKEN_REVOKED` hay `TOKEN_UNKNOWN`.

## 7. Pseudocode tổng hợp kết luận validation

Pseudocode sau phân biệt rõ kết quả xác minh và kết quả phân quyền. Các hàm phải được hiện thực bằng thư viện OAuth/JWT đã kiểm soát cấu hình, không sao chép trực tiếp làm mã production.

```text
function validateOpaqueToken(bearerToken, asContract, now):
    if bearerToken is absent or malformed:
        return REJECTED(TOKEN_MISSING_OR_MALFORMED)

    cached = findTrustedCacheEntry(bearerToken, asContract.context)
    if cached is fresh and acceptableUnderCachePolicy:
        data = cached.verifiedMetadata
    else:
        upstream = callAuthenticatedIntrospection(
            endpoint = asContract.trustedEndpoint,
            token = bearerToken,
            deadline = asContract.timeout
        )

        if upstream has TLS/network/HTTP/authentication error:
            return INDETERMINATE(INTROSPECTION_UNAVAILABLE)

        if upstream.body is not a bounded valid JSON object
           or upstream.body.active is not Boolean:
            return INDETERMINATE(INTROSPECTION_SCHEMA_ERROR)

        data = upstream.body

    if data.active != true:
        return REJECTED(TOKEN_INACTIVE)

    if not metadataMeetsRequiredContract(data, asContract):
        return REJECTED(TOKEN_CONTRACT_NOT_MET)

    if not isApprovedIssuer(data.iss, asContract):
        return REJECTED(TOKEN_UNTRUSTED_ISSUER)

    if not exactAudienceMatches(data.aud, asContract.expectedAudiences):
        return REJECTED(TOKEN_WRONG_AUDIENCE)

    if not tokenTypeAndTimeAreAcceptable(data, now, asContract):
        return REJECTED(TOKEN_EXPIRED_OR_WRONG_TYPE)

    context = normalizeVerifiedContext(data, asContract)
    return VERIFIED(context)


function authorizeRequest(request, routePolicy):
    result = validateOpaqueToken(
        extractSingleBearerToken(request),
        routePolicy.asContract,
        trustedNow()
    )

    if result is REJECTED:
        return HTTP_401_INVALID_TOKEN

    if result is INDETERMINATE:
        return HTTP_503_SERVICE_UNAVAILABLE  // fail closed

    verified = result.context

    if not exactRequiredScopesSatisfied(
        verified.grantedScopes, routePolicy.requiredScopes
    ):
        return HTTP_403_INSUFFICIENT_SCOPE

    decision = evaluateObjectAndTenantPolicy(verified, request)
    if decision is DENY:
        return HTTP_403_OR_404_AS_POLICY_REQUIRES
    if decision is INDETERMINATE:
        return HTTP_503_SERVICE_UNAVAILABLE

    return EXECUTE_AUTHORIZED_OPERATION
```

**Chú ý hai điểm thiết kế:**

1. Với **cache hit**, metadata vẫn phải được kiểm lại theo expected audience, route scope và thời hạn **của request hiện tại**. Không cache kết luận “request được phép ở mọi API”.
2. Khi thiếu metadata bắt buộc, kết quả có thể được ghi là `REJECTED` theo policy hoặc `INDETERMINATE` do lỗi hợp đồng AS, tùy nguyên nhân đã biết. **Cả hai đều không được PERMIT**. Nên thống nhất taxonomy để Client và người vận hành không hiểu sai.

## 8. Kết luận validation và HTTP status

**HTTP response** là cách công bố kết quả ra ngoài; không nên chứa toàn bộ reasoning hoặc metadata của token. Các mapping thông dụng theo RFC 6750 và hợp đồng API:

| Kết luận | Mã HTTP thường dùng | Ví dụ phản hồi | Ý nghĩa cho Client |
|---|---|---|---|
| Token thiếu/không được chấp nhận cho API | `401 Unauthorized` | Bearer challenge, có thể `invalid_token`. | Cần token hợp lệ phù hợp API; có thể cần xin lại token/đăng nhập. |
| Token hợp lệ nhưng thiếu scope | `403 Forbidden` | `insufficient_scope`, có thể nêu scope cần thiết theo policy. | Không có đủ quyền; refresh thông thường không tự tăng scope. |
| Token hợp lệ nhưng thiếu quyền trên bản ghi | `403` hoặc `404` | Body chung không lộ dữ liệu nội bộ. | Không được thực hiện hành động đối với resource. |
| Introspection/policy bắt buộc bị lỗi | `503 Service Unavailable` hoặc lỗi `5xx` tương thích | Thông báo tạm thời không thể xử lý. | Có thể retry có kiểm soát; token chưa được kết luận là invalid. |
| Token đã xác minh, đủ mọi quyền | `2xx` hoặc mã thành công theo API | Dữ liệu/tác động nghiệp vụ. | Request được xử lý hợp lệ. |

### 8.1. Thiếu token

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="tasks-api"
Cache-Control: no-store
```

### 8.2. Token bị từ chối

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="invalid_token"
Cache-Control: no-store
```

Không cần phân biệt công khai “token bị revoke”, “tài khoản bị khóa” hay “token chỉ dùng cho Billing” nếu thông tin đó tạo rủi ro tiết lộ.

### 8.3. Token hợp lệ nhưng thiếu scope

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope", scope="tasks:write"
Cache-Control: no-store
```

Việc tiết lộ tên scope cần thiết phải phù hợp chính sách API. Không để Client suy đoán rằng thêm chuỗi `tasks:write` vào request sẽ cấp được quyền; scope phải đến từ AS.

### 8.4. Không xác minh được do lỗi AS

```http
HTTP/1.1 503 Service Unavailable
Content-Type: application/json
Cache-Control: no-store

{
  "error": "service_temporarily_unavailable",
  "message": "Cannot complete authorization verification."
}
```

Ví dụ trên là **định dạng lỗi API tùy biến**, không phải lỗi OAuth chuẩn bắt buộc. Nó cho phép phân biệt sự cố hệ thống với token không hợp lệ, mà không công bố credential hoặc nội dung phản hồi introspection.

## 9. Kết luận theo scope, audience và quyền nghiệp vụ

### 9.1. Scope phải kiểm theo phần tử chính xác

RS không được dùng so khớp chuỗi con:

```text
// Sai:
"tasks:read-all".contains("tasks:read") == true

// Đúng về nguyên tắc:
splitScopesIntoExactSet("tasks:read-all")
    .contains("tasks:read") == false
```

`scope=tasks:read` cho phép kiểm điều kiện loại thao tác đọc; **không** tự tạo quyền đọc mọi task. Việc `tasks:write` có bao gồm `tasks:read` hay không phải được định nghĩa tường minh trong hợp đồng policy, không suy luận bằng tên.

### 9.2. Audience phải do chính RS quyết định

Một token có `aud=https://tasks-api.example.com.evil.test` không được coi là audience của `https://tasks-api.example.com`. Chỉ dùng **định danh chính xác** hoặc alias được cấu hình tường minh, không so prefix/substring hay tin header `X-Expected-Audience` do Client tự gửi.

Nếu `aud` là mảng, RS kiểm theo hợp đồng: có thể chấp nhận khi mảng chứa audience được phê duyệt, hoặc yêu cầu token **single-audience** để giảm rủi ro chia sẻ token. Không ép kiểu object/null thành audience hợp lệ.

### 9.3. Phân quyền dữ liệu cần chủ thể đúng ngữ cảnh

Với Authorization Code + PKCE, `sub` thường gắn với người dùng; với Client Credentials, token đại diện quyền Client/service. Một kết luận `VERIFIED` phải giữ đủ ngữ cảnh `client_id`, `sub` và loại grant/profile nếu cần, để lớp quyền không gán nhầm service thành người dùng.

Ví dụ token `tasks:read` có thể dùng để đọc danh sách của dự án A nhưng không phải dự án B. **RS** phải kiểm membership/tenant/ownership dựa trên nguồn dữ liệu chính sách tin cậy; một chuỗi scope không mô tả đầy đủ quyền ở cấp bản ghi.

### 9.4. Khi hệ thống quyền nghiệp vụ bị lỗi

Nếu API buộc phải kiểm membership hiện hành nhưng dịch vụ permission tạm ngưng, kết luận **không** thể là `PERMIT`. Có thể sử dụng cache permission còn hiệu lực trong giới hạn được phê duyệt, hoặc trả lỗi dịch vụ theo policy. Đừng đánh đồng `DENY_RESOURCE_POLICY` (đã xác định thiếu quyền) với `INDETERMINATE_POLICY` (chưa thể xác định).

## 10. Thời hạn, thu hồi và độ tươi của kết luận

Kết luận validation có một **thời điểm đánh giá**. Token được xác minh thành công lúc 10:00 không có nghĩa mãi được chấp nhận, vì:

- Token có thể hết hạn tại `exp`.
- AS có thể thu hồi token trước hạn (RFC 7009).
- Scope/grant/permission có thể bị thay đổi theo chính sách.
- Cache RS có thể tiếp tục giữ kết quả `active=true` trong một khoảng thời gian, làm chậm phát hiện thay đổi.

Vì vậy một bộ máy validation cần phân biệt **bằng chứng đang mới** và **bằng chứng đã cũ**.

### 10.1. TTL cache dương

Khi `exp` được AS cung cấp tin cậy, một giới hạn minh họa:

```text
remaining_seconds = exp - trusted_now_seconds

positive_cache_ttl = max(
  0,
  min(policy_max_cache_seconds, remaining_seconds - safety_margin_seconds)
)
```

Không cache `VERIFIED` quá hạn token, và không coi chính `expires_in` mà Client tự gửi là bằng chứng. Khi AS không cung cấp `exp` nhưng hợp đồng cho phép, TTL cache tối đa phải thận trọng và có giới hạn riêng; **không cache vô hạn**.

### 10.2. Cache metadata, không cache “cho phép mọi route”

Nên phân vùng cache theo AS/issuer, tenant và ngữ cảnh quyền của introspection client; tránh dùng chung cache cho các nguồn không có cùng mức tin cậy.

```text
cache_key:
  secure_digest_of_token
  + trusted_as_partition
  + introspection_visibility_context

cache_value:
  active
  verified_audience
  verified_scope
  expiration
  issuer_if_provided
  fetched_at
  valid_until
  policy_version_if_applicable

every_request:
  assert cache is fresh
  assert expected audience matches this route/API
  assert scope satisfies this action
  assert resource/tenant policy allows
```

Một token `aud=tasks-api` được cache `active=true` ở Tasks API **không** được mặc định dùng ở Billing API. RS Billing vẫn phải kiểm audience của mình.

### 10.3. Độ trễ thu hồi

Ví dụ:

```text
10:00:00 RS introspect token -> active=true; cache 15 giây
10:00:05 AS ghi nhận revocation
10:00:07 Request đến RS; cache active=true còn sống
10:00:15 Cache hết hạn; introspection mới -> active=false
```

Từ 10:00:05 đến khoảng 10:00:15 tồn tại cửa sổ chậm phát hiện thu hồi nếu không có invalidation. Nếu nghiệp vụ cam kết thu hồi được phản ánh trong 5 giây, cache 15 giây không có cơ chế invalidation được bảo đảm là **không đạt**.

### 10.4. Đừng cho phép stale-on-error ngoài chính sách

Một số cache HTTP hỗ trợ trả nội dung cũ khi upstream lỗi. Với introspection, **stale `active=true` là rủi ro bảo mật**. Nếu cache đã hết hạn, timeout của AS không được tự động kéo dài entry. Chỉ dùng phương án degraded mode nếu có **chính sách được phân tích và phê duyệt cụ thể**; mặc định là fail closed.

### 10.5. Request đang chạy khi token bị revoke

Một request có thể đã được `PERMIT` trước thời điểm AS ghi revoke. Revocation không tự dừng transaction đã được xử lý. Với hành động nhạy cảm kéo dài, RS có thể cần tái kiểm tra quyền gần thời điểm commit hoặc cơ chế khóa/ủy quyền nghiệp vụ riêng. Kết luận validation phải có **phạm vi thời điểm** và không được trình bày là bảo đảm cho mọi sự kiện tương lai.

## 11. Kết luận khi gặp lỗi không mong đợi

| Tình huống | Trạng thái token verification | Vì sao không được cho qua? |
|---|---|---|
| AS trả HTTP 200, JSON `{"active":false}` | `REJECTED` | AS đã đánh giá token không hoạt động. |
| AS trả HTTP 200, `{"active":"true"}` | `INDETERMINATE` hoặc lỗi hợp đồng bị từ chối theo policy | `active` sai kiểu Boolean; response không đáng tin để cấp quyền. |
| AS trả HTTP 500 | `INDETERMINATE` | Lỗi dịch vụ, không có đánh giá token đáng tin. |
| RS gọi introspection bị timeout | `INDETERMINATE` | Token có thể còn hoạt động hoặc không; RS chưa biết. |
| RS authentication với AS thất bại | `INDETERMINATE` | Không có kết quả introspection hợp lệ; cần sửa cấu hình credential. |
| Response `active=true`, thiếu `aud` bắt buộc | `REJECTED` theo policy hoặc lỗi tích hợp | Không chứng minh token dành cho RS hiện tại. |
| Response `active=true`, `aud` khác API | `REJECTED` | Token không dành cho RS. |
| Response `active=true`, `exp` quá hạn rõ ràng | `REJECTED` | Không được nới hạn vì AS trả active mâu thuẫn. |
| JWT chữ ký sai hoặc `alg` không được phép | `REJECTED` | Claims chưa đáng tin. |
| JWT hợp lệ nhưng có `aud` khác API | `REJECTED` | Không đủ bằng chứng sử dụng token ở RS này. |
| Token đúng, dịch vụ membership không khả dụng | `VERIFIED`, authorization `INDETERMINATE_POLICY` | Chưa có bằng chứng quyền trên object. |
| Token đúng, scope thiếu | `VERIFIED`, authorization `DENY_INSUFFICIENT_SCOPE` | Không đủ quyền cho hành động. |

**Phân loại nội bộ có thể khác** tùy hệ thống nhưng quyết định an toàn phải nhất quán: token/metadata không đạt yêu cầu hoặc bằng chứng chưa có thì **không PERMIT**. Không che giấu lỗi 5xx bằng cách biến mọi lỗi thành `401 invalid_token` vì như vậy Client có thể cố đăng nhập lại vô ích và telemetry không phát hiện hạ tầng hỏng.

## 12. Những rủi ro khi chỉ dựa vào kết luận Boolean

### 12.1. `isValid=true` nhưng không kiểm audience

Một token do cùng AS cấp có thể dành cho API khác. Chỉ tin `active=true` khiến API chấp nhận token không dành cho mình, dù có `scope=read`.

**Khắc phục:** buộc ràng buộc expected audience riêng cho mỗi RS/route, kiểm exact match sau khi nguồn metadata đã được xác minh.

### 12.2. `isValid=true` nhưng quên kiểm scope

Một token đọc `tasks:read` không thể tự dùng để xóa task cần `tasks:delete`.

**Khắc phục:** tách `VERIFIED` khỏi `PERMIT`; route policy kiểm scope và quyền object sau bước xác minh.

### 12.3. `isValid=false` khi AS timeout

Việc đồng nhất lỗi upstream với token không hợp lệ làm Client nhận 401, thử refresh/login lại liên tục, có thể tăng tải AS khi nó đang gặp sự cố.

**Khắc phục:** kết quả `INDETERMINATE` và phản hồi lỗi dịch vụ phù hợp, có giới hạn retry/circuit breaker.

### 12.4. Parse JWT trước rồi tin claims

Các chuỗi header/payload của JWT đọc được bằng Base64URL, nhưng không được coi là bằng chứng issuer, scope hoặc audience trước khi xác minh chữ ký và profile.

**Khắc phục:** bộ xác minh JWT chuyên dụng, allowlist thuật toán, khóa từ issuer tin cậy, kiểm `iss`/`aud`/`exp`/type.

### 12.5. Fallback từ một bộ xác minh bị từ chối sang bộ khác

Khi đang hỗ trợ opaque và JWT, không được mặc định “JWT fail thì thử introspection, nếu AS trả gì đó thì cho qua” vì có thể tạo đường vòng lách kiểm chữ ký hoặc profile.

**Khắc phục:** phân loại token theo **hợp đồng AS–RS tin cậy**, xác minh đúng profile; không tự chấp nhận bằng dấu chấm/chuỗi giống JWT. Nếu cần hỗ trợ introspection cho JWT, phải thiết kế explicit, không phải fallback dễ dãi.

### 12.6. Cache kết luận `PERMIT` trên mọi tài nguyên

Một request `GET /tasks/1` được cho phép không có nghĩa `GET /tasks/2` cũng được phép. Cache Boolean theo token thiếu route, object và tenant sẽ làm rò dữ liệu.

**Khắc phục:** cache metadata xác minh với TTL phù hợp; kiểm permission trên mỗi yêu cầu hoặc có cache permission riêng với key/context/policy version được bảo vệ.

### 12.7. Token hết hạn nhưng cache vẫn “valid”

Một `active=true` đã lưu trước hạn `exp` không thể được dùng vượt mốc hết hạn. TTL cache phải bị chặn bởi deadline từ AS, không dùng TTL mặc định dài hơn.

**Khắc phục:** kiểm expiration ở thời điểm request và quản lý clock skew có giới hạn; không mở rộng hạn do cache.

## 13. Ví dụ cấu trúc log và telemetry bảo mật

### 13.1. Log nội bộ đã chuẩn hóa

Một event nội bộ có thể biểu diễn:

```json
{
  "request_id": "req-7c2",
  "service": "tasks-api",
  "route_id": "GET:/v1/tasks",
  "verification_outcome": "REJECTED",
  "reason_code": "TOKEN_WRONG_AUDIENCE",
  "authorization_outcome": "NOT_EVALUATED",
  "http_status": 401,
  "introspection_duration_ms": 42,
  "cache_hit": false
}
```

**Không log** raw Bearer token, refresh token, Authorization header, client secret hoặc nguyên JSON introspection chứa subject/claims nhạy cảm. Nếu cần liên kết các lần sử dụng cùng một token để điều tra, dùng định danh hoặc digest có khóa được phê duyệt, giới hạn quyền truy cập và thời hạn lưu giữ.

### 13.2. Chỉ số nên theo dõi

- Phân phối `VERIFIED`/`REJECTED`/`INDETERMINATE` theo API và AS; tách nguyên nhân nội bộ.
- Phân phối `PERMIT`/`DENY_INSUFFICIENT_SCOPE`/`DENY_RESOURCE_POLICY` và lỗi policy dependency.
- Tỷ lệ `401`, `403`, `503` theo thời gian, phân biệt lỗi xác thực/phân quyền/hạ tầng.
- Introspection latency p50/p95/p99, timeout, 4xx/5xx, TLS failure và cache hit/miss.
- Tuổi entry cache dương, TTL thực tế, số sự kiện invalidation bị trễ hoặc mất.
- Độ trễ từ lúc AS revoke đến khi RS thực sự từ chối token trong bài kiểm thử.
- Số trường hợp thiếu metadata yêu cầu, sai issuer/audience hoặc JSON không đúng schema.
- Khác biệt quyết định khi triển khai cùng policy cho opaque token và JWT ở giai đoạn chuyển đổi.

**Không suy đoán `active=false` nghĩa có làn sóng revoke.** Có thể hệ thống bị quét token ngẫu nhiên, token đã hết hạn hoặc RS không được quyền biết metadata. Phân tích sâu chỉ dựa trên nguồn audit đã được bảo vệ ở AS.

## 14. Ma trận kiểm thử kết luận validation

Khi test, cần kiểm **kết luận trung gian** lẫn **HTTP response cuối**, không chỉ “token hợp lệ trả 200”.

| Tình huống | Verification outcome | Authorization outcome | HTTP kỳ vọng |
|---|---|---|---|
| Opaque token active, đúng issuer/aud/exp, đủ scope và quyền object | `VERIFIED` | `PERMIT` | `2xx` theo API. |
| Không có Bearer token | `REJECTED` | Không đánh giá | `401`. |
| AS introspection trả `active=false` | `REJECTED` | Không đánh giá | `401`. |
| AS trả `active="true"` (chuỗi) | `INDETERMINATE`/lỗi schema | Không đánh giá | Fail closed, lỗi tích hợp/hạ tầng phù hợp. |
| Response thiếu `active` | `INDETERMINATE`/lỗi schema | Không đánh giá | Fail closed. |
| Token active nhưng audience sai | `REJECTED` | Không đánh giá | `401`. |
| Token active nhưng issuer không tin cậy | `REJECTED` | Không đánh giá | `401`. |
| Token đã hết `exp` | `REJECTED` | Không đánh giá | `401`. |
| Token đúng nhưng thiếu scope | `VERIFIED` | `DENY_INSUFFICIENT_SCOPE` | `403`. |
| Token đúng, user thiếu quyền trên task | `VERIFIED` | `DENY_RESOURCE_POLICY` | `403`/`404`. |
| AS introspection timeout, cache miss | `INDETERMINATE` | Không đánh giá | `503` hoặc lỗi `5xx` phù hợp. |
| AS trả 5xx, cache còn hợp lệ theo policy | Có thể `VERIFIED` từ cache, rồi kiểm metadata ở request mới | Tùy scope/object | Theo policy, không được vượt TTL. |
| Cache hết hạn dù AS đang lỗi | `INDETERMINATE` | Không đánh giá | Fail closed. |
| AS revoke token, RS chưa invalidated cache | Có thể `VERIFIED` từ cache trong cửa sổ cho phép | Tùy scope/object | Phải nằm trong SLO thu hồi. |
| JWT chữ ký không hợp lệ | `REJECTED` | Không đánh giá | `401`. |
| JWT chữ ký đúng, sai audience | `REJECTED` | Không đánh giá | `401`. |
| ID token dùng như access token | `REJECTED` | Không đánh giá | `401`. |
| Token service-to-service hợp lệ | `VERIFIED` | Kiểm service permission | `2xx` hoặc `403` theo quyền. |
| Token sai tenant dù scope đúng | `VERIFIED` hoặc `REJECTED` theo binding | `DENY_RESOURCE_POLICY` nếu thiếu quyền | Không được trả dữ liệu tenant khác. |
| Policy service outage khi token hợp lệ | `VERIFIED` | `INDETERMINATE_POLICY` | Fail closed, lỗi dịch vụ. |
| Introspection client credential sai | `INDETERMINATE` | Không đánh giá | Lỗi dịch vụ và cảnh báo cấu hình. |

### 14.1. Những test đối kháng quan trọng

- **Token substitution:** dùng token của Billing API ở Tasks API; phải `REJECTED` ngay cả khi `active=true` và scope giống nhau.
- **Scope substring:** `tasks:read-all` không tự khớp `tasks:read`.
- **Header spoofing:** Client thêm `X-Verified-User` hoặc `X-Verified-Audience`; RS không được tin header này như metadata từ AS.
- **JWT tampering:** sửa `aud`/`scope` trong payload mà không ký lại; JWT phải bị từ chối.
- **Malformed introspection:** HTTP 200 nhưng HTML, object thiếu `active`, `active=null` hoặc `aud` sai kiểu; không PERMIT.
- **Race revocation:** response `active=true` cũ đến sau sự kiện invalidation; phải có TTL/phiên bản/cache generation bảo vệ theo SLO.
- **Cross-tenant cache:** cache từ AS/tenant A không được dùng như metadata đã xác minh của AS/tenant B.
- **Clock boundary:** ngay tại `exp` và trước `nbf`; không cho cache kéo dài hạn.
- **Replay sender-constrained token:** chỉ token không đủ; cần bằng chứng DPoP/mTLS đúng nếu profile yêu cầu.

### 14.2. Kiểm thử quyết định giống nhau với opaque và JWT

Nếu hệ thống triển khai đồng thời opaque và JWT access token, cùng **issuer, audience, scope, principal và policy** nên dẫn tới cùng quyết định API. Ví dụ cùng một user không có quyền vào dự án B phải bị chặn ở cả hai nhánh.

Điều **không nhất thiết giống nhau** là khả năng phản ánh revoke tức thời: introspection mới có thể biết trạng thái tại AS, còn JWT offline có thể tiếp tục được chấp nhận đến `exp` nếu không có trạng thái bổ sung. Test phải đối chiếu với **SLO và cơ chế bảo mật của từng nhánh**, không giả định cả hai có cùng thời điểm ngừng chấp nhận.

## 15. Case study: tổng hợp kết luận cho Tasks API

### 15.1. Bối cảnh

Hệ thống có:

- Authorization Server: `https://auth.example.com`.
- Tasks Resource Server: `https://tasks-api.example.com`.
- Billing Resource Server: `https://billing-api.example.com`.
- Client: `tasks-web`.
- API `GET /v1/tasks/{id}` yêu cầu `tasks:read` và quyền đọc task cụ thể.
- Opaque access token được xác minh bằng introspection; RS cache metadata dương tối đa **10 giây** theo chính sách minh họa.

### 15.2. Bốn request khác kết luận

**Trường hợp A — Token đúng, quyền đúng.**

AS trả `active=true`, `aud=tasks-api`, `scope=tasks:read`, `sub=user-42`, expiration còn hạn. Task `t1` thuộc dự án người dùng được đọc.

- Token verification: **`VERIFIED`**.
- Authorization: **`PERMIT`**.
- API: trả dữ liệu của `t1`, thường `200 OK`.

**Trường hợp B — Token đúng nhưng thiếu quyền nghiệp vụ.**

Cùng token, nhưng task `t2` thuộc dự án người dùng không được đọc.

- Token verification: **`VERIFIED`**.
- Authorization: **`DENY_RESOURCE_POLICY`**.
- API: `403` hoặc `404` theo chính sách chống lộ tài nguyên.

**Trường hợp C — Token dành cho Billing API.**

AS trả `active=true` và `scope=tasks:read`, nhưng `aud=https://billing-api.example.com`.

- Token verification tại Tasks API: **`REJECTED`** do sai audience.
- Authorization: **không đánh giá**.
- API: `401 invalid_token`, không gọi logic đọc task.

**Trường hợp D — AS timeout sau khi cache hết hạn.**

RS chưa có kết quả cache được phép sử dụng; AS introspection không phản hồi.

- Token verification: **`INDETERMINATE`**.
- Authorization: **không đánh giá**.
- API: fail closed, ví dụ `503 Service Unavailable`. Không kết luận token bị revoke.

### 15.3. Khi AS thu hồi token

Giả sử token được RS cache `active=true` lúc 10:00:00, AS revoke lúc 10:00:04 và không có sự kiện invalidation. Với TTL 10 giây, RS có thể còn dùng metadata dương tới khoảng 10:00:10 theo policy, dù AS đã coi token không hoạt động. Muốn cam kết chặn trong tối đa 3 giây, **TTL 10 giây không có cơ chế bổ sung đáng tin là không đủ**.

Không nên báo cho người dùng “token đã lập tức vô hiệu ở mọi API” chỉ vì revocation endpoint trả thành công. Thời điểm RS ngừng chấp nhận phụ thuộc TTL, invalidation, replication và request đang chạy.

## 16. Cách review thiết kế kết luận validation

Khi review một Resource Server mới, có thể dùng các câu hỏi sau:

1. **Đầu vào đáng tin nằm ở đâu?** RS introspect qua AS nào, hoặc xác minh JWT bằng issuer/khóa nào? Có chứng thực endpoint và giới hạn quyền introspection không?
2. **“Token valid” đang nghĩa gì?** Chỉ `active=true` hay đã gồm issuer, audience, expiration, token type và ràng buộc người gửi?
3. **Có tách validation với authorization không?** Kiểm scope và quyền object/tenant trên mỗi request như thế nào?
4. **Không có metadata bắt buộc thì sao?** Thiếu `aud` hoặc `scope` có fail closed không?
5. **Có phân biệt invalid token với introspection unavailable không?** `401` và `503` có được phân loại đúng trong metrics không?
6. **Cache sống bao lâu?** TTL có bị chặn bởi `exp` và yêu cầu thu hồi không? Có rủi ro dùng cache chung qua audience/tenant?
7. **JWT có bị nhầm với ID token không?** Đã kiểm chữ ký, issuer, audience, type, algorithm và key trust chưa?
8. **Với thao tác nhạy cảm, khi quyền vừa thay đổi thì sao?** Có chính sách revoke, invalidation, recheck hoặc permission decision gần commit không?
9. **Khi AS/permission service sập, request có đi qua không?** Nếu không có bằng chứng/cache hợp lệ thì phải fail closed.
10. **Có quan sát được kết luận mà không lộ token không?** Log chỉ có reason code, request ID, latency và metadata an toàn; không lưu credential hay raw token.

Không nhất thiết mọi hệ thống dùng cùng một thư viện, cache hoặc mã reason nội bộ. Nhưng **mọi điều kiện an toàn bắt buộc phải được diễn đạt và kiểm thử thành một quyết định cuối cùng rõ ràng**.

## 17. Các nhầm lẫn thường gặp

| Nhận định sai | Kết luận đúng |
|---|---|
| “`active=true` nghĩa request được phép.” | Chỉ là trạng thái token tại AS; còn kiểm audience/scope/quyền tài nguyên. |
| “Kết quả validation chỉ cần Boolean.” | Nên tách `VERIFIED`/`REJECTED`/`INDETERMINATE` để xử lý lỗi đúng. |
| “HTTP 200 của introspection nghĩa valid.” | HTTP 200 có thể chứa `active=false`. |
| “Introspection timeout nghĩa token bị revoke.” | Timeout là **không thể xác minh**, không phải bằng chứng revoke. |
| “Sai audience nhưng đúng scope có thể chấp nhận.” | Audience và scope là hai ràng buộc độc lập. |
| “Có `sub` là biết chắc người dùng.” | Với service token, ý nghĩa subject phụ thuộc grant/profile. |
| “JWT có thể đọc claims là đã được xác minh.” | Phải kiểm chữ ký, issuer, audience, type, expiration. |
| “Cache `allowed=true` dùng chung cho mọi route rất nhanh và an toàn.” | Không; cần kiểm route/action/object và audience ở từng request. |
| “Xóa token phía Client khiến RS từ chối ngay.” | Không; phải có revocation/trạng thái AS và cơ chế cache phù hợp. |
| “AS lỗi thì tạm bỏ validation để giữ hệ thống sống.” | Không có bằng chứng xác minh còn hợp lệ thì **fail closed**. |
| “`401` và `403` dùng thay nhau được.” | `401` thường cho token không được chấp nhận; `403` cho quyền không đủ khi token đã hợp lệ. |
| “Một kết luận `PERMIT` áp dụng cho mọi request sau đó.” | Quyết định gắn với hành động/tài nguyên/ngữ cảnh/thời điểm cụ thể. |

## 18. Câu hỏi tự kiểm tra

**1.** AS trả HTTP 200 và `{"active":false}`. Token verification outcome là gì?  
**Trả lời:** `REJECTED`, không phải `INDETERMINATE`. HTTP request thành công nhưng AS đánh giá token không hoạt động.

**2.** AS trả HTTP 503 và RS không có cache hợp lệ. Có được trả `401 invalid_token` vì “token chắc chắn sai” không?  
**Trả lời:** Không có căn cứ để kết luận token sai. Kết quả là `INDETERMINATE`; fail closed và trả lỗi dịch vụ phù hợp.

**3.** Token có `active=true` và `scope=tasks:read` nhưng `aud=billing-api`. Tasks API có `PERMIT` không?  
**Trả lời:** Không. Sai audience khiến token bị `REJECTED` cho Tasks API trước khi xét scope.

**4.** Token được xác minh `VERIFIED`, có `tasks:read`, nhưng chủ thể không có quyền đọc task của dự án B. Kết luận gì?  
**Trả lời:** `DENY_RESOURCE_POLICY`; xác minh token thành công không đồng nghĩa quyền truy cập trên mọi đối tượng.

**5.** Introspection trả `{"active":"true"}`, trong đó `active` là string. Có thể ép kiểu để tránh lỗi không?  
**Trả lời:** Không. `active` phải là Boolean; xử lý như response sai schema và fail closed.

**6.** RS cache `active=true` đến sau thời điểm `exp`. Có thể tiếp tục sử dụng cache vì AS chưa trả `active=false` lần nữa không?  
**Trả lời:** Không. Cache không được kéo dài expiration; phải kiểm thời hạn tại request và giới hạn TTL.

**7.** Một JWT ký hợp lệ nhưng `aud` là API khác, còn `scope` đủ cho route hiện tại. Kết luận?  
**Trả lời:** `REJECTED` tại API hiện tại vì sai audience; scope đúng không hợp thức hóa token dùng nhầm nơi.

**8.** RS kiểm token thành công, nhưng dịch vụ kiểm quyền object bị lỗi. Có thể coi permission là `DENY` và trả 403 cho mọi Client không?  
**Trả lời:** Vẫn phải fail closed, nhưng về mặt vận hành nên phân biệt `INDETERMINATE_POLICY` với xác định thực sự thiếu quyền; thường phản hồi lỗi dịch vụ phù hợp, không che lỗi hạ tầng thành 403.

## 19. Tài liệu chuẩn tham khảo

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): response `active` và metadata, yêu cầu bảo vệ endpoint.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): header Bearer, `invalid_token`, `insufficient_scope` và lỗi API.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): vai trò AS/Client/RS, access token, grant và scope.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): thu hồi token trước khi hết hạn.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): xác minh JWT access token và phân biệt với các JWT khác.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): cách xử lý JWT an toàn.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): giới hạn audience/resource của access token.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): thực hành bảo mật OAuth, giảm rủi ro token bị sử dụng ngoài dự kiến.

**Kết luận:** Một hệ thống xác minh token an toàn không chỉ đưa ra “true/false”. Nó phân biệt **`VERIFIED`, `REJECTED` và `INDETERMINATE`** ở tầng token, rồi chỉ **`PERMIT`** request khi scope và chính sách dữ liệu đều thỏa. Với opaque access token, quyết định dựa vào introspection đáng tin và cache có giới hạn; với JWT, quyết định dựa vào xác minh chữ ký/claims và trạng thái bổ sung khi cần. **Sai audience, thiếu scope, hết hạn, thu hồi hoặc lỗi không xác minh được đều không được mở đường cho truy cập trái phép.**
