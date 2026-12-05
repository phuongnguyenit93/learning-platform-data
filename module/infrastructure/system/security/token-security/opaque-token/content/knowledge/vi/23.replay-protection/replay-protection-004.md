# Giới hạn audience để giảm replay của opaque access token

## Mục tiêu bài học

Sau bài **“Giới hạn audience”** thuộc chương **“Replay protection”**, bạn có thể:

- Giải thích tấn công **token replay** và **cross-resource token substitution** trong hệ thống OAuth 2.0 dùng opaque access token.
- Nêu rõ **audience restriction bảo vệ được gì** và giới hạn của nó: token dành cho API A không được API B chấp nhận, nhưng token Bearer bị lộ vẫn có thể bị phát lại **tại chính API A** nếu chưa có ràng buộc khác.
- Phân biệt **audience**, **scope**, **issuer**, **client_id**, **subject** và **quyền nghiệp vụ trên đối tượng cụ thể**.
- Sử dụng khái niệm **resource indicator** theo RFC 8707 khi Client xin token; hiểu Authorization Server (AS) phải **quyết định audience thực cấp**, không tin giá trị do Client tự khai ở Resource Server (RS).
- Mô tả RS xác nhận audience của **opaque access token** qua **RFC 7662 Token Introspection**, trong đó `active: true` chưa đủ cho phép request.
- Thiết kế audience hẹp cho các API, gateway, microservices và đường gọi service-to-service; tránh forward token sang một RS không phải đích được cấp.
- Nhận diện nhu cầu dùng **sender-constrained access token** như mTLS-bound token theo RFC 8705 hoặc DPoP theo RFC 9449 khi cần hạn chế việc kẻ đánh cắp token phát lại ngay ở đúng audience.
- Đánh giá rủi ro multi-audience, caching, thu hồi, thời hạn, lỗi introspection và sự cố triển khai nhiều vùng.
- Áp dụng runbook, ma trận kiểm thử và chỉ số quan sát để phát hiện và giới hạn cross-API token replay.

## 1. Vấn đề: token hợp lệ bị gửi đến sai tài nguyên

Hãy tưởng tượng một hệ thống có ba API:

| Resource Server | Chức năng | Audience logic |
|---|---|---|
| **orders-api** | Xem, tạo và hủy đơn hàng | `orders-api` |
| **payments-api** | Xem thanh toán, thu tiền và hoàn tiền | `payments-api` |
| **inventory-api** | Xem và điều chỉnh tồn kho | `inventory-api` |

**Authorization Server** phát một opaque Bearer token cho ứng dụng xem đơn hàng. Token có metadata:

~~~json
{
  "active": true,
  "client_id": "shopping-web",
  "sub": "user-42",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1893492600
}
~~~

Nếu token bị lộ, kẻ tấn công có thể thử trình nó cho cả orders-api và payments-api. Nếu **payments-api chỉ nhìn `active: true` và không kiểm tra audience**, payments-api có nguy cơ chấp nhận một token **không được phát hành cho chính nó**.

Đó là một dạng **cross-resource token replay/token substitution**: một credential hợp lệ ở ngữ cảnh A được đưa sang ngữ cảnh B để tìm cách vượt qua ranh giới tin cậy.

**Audience restriction** ngăn tình huống này bằng nguyên tắc: *Mỗi RS chỉ chấp nhận token có ràng buộc audience tin cậy dành cho chính RS hoặc tài nguyên mà nó phục vụ.*

### 1.1. Cùng một token, hai nơi sử dụng khác nhau

~~~text
Token O:
  active = true
  aud    = ["orders-api"]
  scope  = "orders:read"

Request 1:
  GET /orders/123
  Host: orders-api
  => Qua được bước audience, còn phải kiểm tra scope và quyền đơn hàng.

Request 2:
  GET /payments/456
  Host: payments-api
  => Bị từ chối ở bước audience, dù Token O còn active.

Request 3:
  GET /orders/999
  Host: orders-api
  => Audience đúng, nhưng vẫn phải kiểm tra user-42 có quyền xem đơn 999.
~~~

**Hai kết luận khác nhau:** Giới hạn audience **giảm phạm vi dịch vụ mà token có thể bị phát lại**, nhưng **không bảo đảm request tại đúng audience là do người giữ token hợp pháp gửi**.

## 2. Replay là gì và audience hạn chế được đến đâu?

### 2.1. Bearer token là credential có thể bị trình lại

Theo [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750), bên đang sở hữu Bearer token có thể trình token để xin truy cập, không cần chứng minh đang giữ một khóa riêng khác nếu không có cơ chế sender constraint bổ sung.

Một kịch bản:

1. shopping-web xin opaque access token cho orders-api.
2. Token lộ qua log proxy, XSS, máy bị xâm phạm hoặc kênh truyền không an toàn.
3. Attacker sao chép giá trị token.
4. Attacker thử gọi orders-api và payments-api.
5. Nếu RS kiểm tra audience nghiêm ngặt, payments-api từ chối vì không phải đích token.
6. **orders-api vẫn có nguy cơ chấp nhận** token nếu token chưa hết hạn/thu hồi, có scope phù hợp và attacker chọn được đối tượng nằm trong quyền được cấp.

Audience không cung cấp **proof of possession** của Client ban đầu; nó chỉ ràng buộc **đích** token được dùng.

### 2.2. Phân loại replay để chọn biện pháp đúng

| Kiểu tấn công | Ví dụ | Audience restriction có tác dụng? | Cần bảo vệ thêm |
|---|---|---|---|
| **Cross-API replay** | Token cấp cho orders-api được gửi sang payments-api. | **Có**, nếu payments-api kiểm tra audience đúng. | Scope và quyền đối tượng, AS/RS trust boundary. |
| **Cross-environment replay** | Token cho staging bị gửi sang production. | **Có**, khi audience/issuer tách biệt và kiểm tra chính xác. | Isolation môi trường, cấu hình issuer, khóa/AS riêng nếu thích hợp. |
| **Same-audience Bearer replay** | Token orders-api bị đánh cắp rồi dùng lại tại orders-api. | **Không đủ**. | Token TTL, sender constraint, thu hồi, chống lộ token, phát hiện bất thường. |
| **Replay một request nghiệp vụ** | Gửi lại lệnh thanh toán/hoàn tiền với token hợp lệ. | **Không** chặn được chỉ nhờ audience. | Idempotency key, transaction state, chống duplicate, policy nghiệp vụ. |
| **Refresh-token replay** | RT1 đã dùng bị dùng lại để xin access token mới. | Không phải vấn đề audience access token thuần túy. | Refresh token rotation/sender constraint, reuse detection. |
| **DPoP proof replay** | Proof JWT bị gửi lại cho cùng endpoint. | Audience access token không đủ. | Kiểm tra proof `jti`, `iat`, `htm`, `htu`, nonce theo RFC 9449. |

Vì thế, hãy **phát biểu mục tiêu bảo mật cụ thể**: “Không dùng được token orders-api ở payments-api” khác với “Không dùng được token orders-api bị lộ tại orders-api”.

## 3. Audience, scope và subject là những trục độc lập

Bốn câu hỏi tối thiểu khi RS xử lý Bearer request:

| Câu hỏi | Cơ chế | Ví dụ |
|---|---|---|
| **Token do nguồn tin cậy xác nhận đang hoạt động?** | `active`, issuer/AS, thời hạn, trạng thái thu hồi | AS trả `active: true`. |
| **Token dành cho API này?** | **Audience** | `aud=["orders-api"]` tại orders-api. |
| **Token được phép thực hiện hành động nào?** | **Scope** | `scope="orders:read"` cho GET đơn hàng. |
| **Client/chủ thể có quyền trên bản ghi nào?** | Tenant/object authorization | user-42 không được xem đơn thuộc user-99. |

**`client_id`** cho biết Client được AS ghi nhận khi cấp token. **`sub`** biểu diễn chủ thể theo grant/profile. **`iss`** nhận diện bên phát hành. Không thuộc tính nào thay cho phép kiểm tra audience.

Ví dụ các lỗi suy luận:

- `scope=orders:read` **không tự chứng minh** audience là orders-api.
- Token có `aud=orders-api` **không mặc nhiên** có scope hủy đơn.
- Cùng `iss` hoặc `client_id` **không có nghĩa** mọi RS tin AS đều được dùng token.
- Token active và đúng audience/scope **không mặc nhiên** được đọc mọi bản ghi cùng API.

### 3.1. Mô hình quyết định cho một RS

~~~text
ALLOW(request) =
    trustedIntrospectionResult
    AND activeIsExactlyTrue
    AND timeConstraintsValid
    AND receivingResourceServerIsInAllowedAudience
    AND endpointScopePolicySatisfied
    AND senderConstraintValidIfRequired
    AND objectAndTenantAuthorizationSatisfied
~~~

Biểu thức trên là **mô hình khái niệm**. Tùy loại API còn có thể cần kiểm tra session, `nbf`, đặc điểm grant, hạn mức giao dịch, trạng thái thanh toán và risk policy.

**Audience nên được kiểm tra trước khi tin metadata scope để cấp quyền**. Một scope đúng tên vẫn không thể “cứu” một token gửi nhầm API.

## 4. Opaque access token được ràng buộc audience ở đâu?

Một opaque access token thường là **handle khó đoán**. Resource Server không cần và không nên suy đoán audience từ tiền tố hoặc độ dài token.

~~~text
Client nhận:
    access_token = opq_<random-secret>

AS quản lý trạng thái:
    token_lookup_key
    client_id
    subject/grant
    scopes
    audiences
    expiration/revocation
    sender-binding (nếu có)

RS nhận Bearer token:
    xác minh qua AS introspection
    đối chiếu audience của chính mình
~~~

Không có định dạng opaque token bắt buộc mang sẵn `aud` trong chuỗi. Audience có thể nằm ở token database, grant state, session hoặc nguồn trạng thái khác của AS.

### 4.1. Ví dụ AS lưu metadata

~~~json
{
  "token_id": "internal-record-782",
  "client_id": "shopping-web",
  "subject_id": "user-42",
  "audiences": ["orders-api"],
  "scopes": ["orders:read"],
  "issued_at": "2030-01-01T10:00:00Z",
  "expires_at": "2030-01-01T10:10:00Z",
  "revoked_at": null
}
~~~

Đây là **lược đồ minh họa**, không phải mẫu dữ liệu chuẩn OAuth. Trong production, không dùng internal ID tuần tự hoặc khóa có thể đoán làm raw Bearer token. Token nên sinh bằng **CSPRNG** và lưu lookup key/digest có bảo vệ theo thiết kế AS.

### 4.2. Audience là thuộc tính AS cấp, không phải header Client tự đặt

Nếu Client gửi:

~~~http
GET /payments/456 HTTP/1.1
Host: api.example.test
Authorization: Bearer opq_example_orders_token
X-Audience: payments-api
X-Scopes: payments:refund
~~~

payments-api **không được tin** hai header `X-Audience` và `X-Scopes` do Client tự gắn. Chúng không thay đổi metadata đã được AS cấp.

Audience phải được xác minh từ **nguồn tin cậy**; gateway muốn chuyển metadata tới backend phải có cơ chế bảo đảm header/identity context **không thể bị Client giả mạo**.

## 5. Client yêu cầu resource đích với RFC 8707

[RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707) định nghĩa tham số **`resource`** để Client biểu diễn tài nguyên đích khi tương tác với AS, nếu AS hỗ trợ.

Ví dụ confidential Client xin token bằng client credentials grant:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <client-authentication>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=client_credentials&scope=orders%3Aread&resource=https%3A%2F%2Fapi.example.test%2Forders
~~~

Trong đó:

- **`grant_type`** chỉ loại grant đang dùng.
- **`scope=orders:read`** là phạm vi quyền **được yêu cầu**.
- **`resource=https://api.example.test/orders`** là **Resource Server/tài nguyên đích được yêu cầu**.
- AS xác thực Client và xem xét **Client có được phép xin token cho resource và scope đó hay không**.
- AS **quyết định audience/metadata thực cấp**, có thể từ chối yêu cầu sai resource hoặc thu hẹp scope.

`resource` theo RFC 8707 thường được biểu diễn bằng **URI tuyệt đối, không có fragment**. Một AS có thể ánh xạ URI này sang định danh audience logic như `orders-api` theo **hợp đồng AS–RS**. Không có quy tắc chung rằng URI phải xuất hiện nguyên văn trong trường `aud` của mọi triển khai.

### 5.1. `resource` không phải quyền tự cấp

Client có thể gửi:

~~~text
resource = https://api.example.test/payments
scope    = payments:refund
~~~

Điều đó **không có nghĩa AS phải cấp** quyền refund. AS có thể từ chối vì Client không được phép gọi payments-api hoặc không được cấp `payments:refund`.

Không tin `resource` trên token request như chứng cứ client đã được ủy quyền. Đó là **yêu cầu đầu vào**, và chính sách AS mới là nguồn quyết định.

### 5.2. Không phải AS nào cũng hỗ trợ `resource`

Một số sản phẩm OAuth dùng cơ chế đăng ký audience riêng, hoặc extension `audience` không thuộc RFC 8707. Khi thiết kế:

1. Xác định các tham số **AS thực sự hỗ trợ**.
2. Khai báo danh mục resource/audience trên AS và RS.
3. Chỉ định cách ánh xạ URI → audience ID nếu có.
4. Không tự thêm tham số `audience` rồi coi đó là hành vi chuẩn của mọi AS.
5. Không bao giờ để Client chọn một audience “tổng quát” không được AS phê duyệt.

### 5.3. Một token theo một resource làm giảm blast radius

So sánh các phương án:

| Phương án | Nơi có thể trình token hợp lệ | Đánh đổi |
|---|---|---|
| Token O chỉ có `aud=["orders-api"]` | orders-api. | Ít nơi có thể replay, nhưng Client phải xin token khác cho API khác. |
| Token P chỉ có `aud=["payments-api"]` | payments-api. | Giới hạn lộ token ở API nhạy cảm khác. |
| Token có `aud=["orders-api","payments-api"]` | Cả hai RS nếu scope/policy phù hợp. | Phạm vi replay tăng, cần chính sách resource-specific chặt. |
| Token không có audience đáng tin và RS không kiểm tra | Không có ranh giới đích rõ. | Nguy cơ cross-resource token substitution; **không nên triển khai**. |

**Ưu tiên audience hẹp theo nhu cầu thực tế**. Không phải lúc nào một audience/token cũng bắt buộc; nhưng nếu multi-audience, cần đánh giá việc một token bị lộ ảnh hưởng **tất cả RS** mà nó được cấp.

## 6. Resource Server xác minh audience qua RFC 7662

Với opaque access token, RS thường hỏi AS bằng [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662). Đây là **kênh giữa các thành phần được AS xác thực/ủy quyền**, không phải nơi để SPA tự gửi secret introspection của RS.

### 6.1. Request introspection

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <credential-rieng-cua-orders-api>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opq_example_orders_token&token_type_hint=access_token
~~~

- Tham số **`token`** là bắt buộc; giá trị thực phải **form-encode** đúng.
- **`token_type_hint`** chỉ là gợi ý tùy chọn, không tự xác minh token type.
- Credential introspection thuộc **RS**, không phải client secret của ứng dụng shopping-web.
- RS phải dùng endpoint AS từ **cấu hình tin cậy**, xác minh TLS và không gửi Bearer token tới một URL do Client chỉ định.
- Không log raw token, request body introspection, credential RS hoặc HTTP Authorization header.

### 6.2. Introspection response cho token hợp lệ

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": true,
  "client_id": "shopping-web",
  "sub": "user-42",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "iss": "https://auth.example.test",
  "exp": 1893492600,
  "token_type": "Bearer"
}
~~~

Theo RFC 7662:

- **`active`** là trường **bắt buộc**, kiểu **Boolean**.
- **`scope`, `aud`, `iss`, `exp`** và các metadata khác là **tùy chọn**.
- **`scope`**, nếu có, là **chuỗi** scope-token phân cách bằng dấu cách.
- **`aud`**, nếu có, nhận diện audience dự kiến của token theo hợp đồng/kiểu dữ liệu chuẩn áp dụng.
- **`active: true`** chỉ xác nhận AS coi token đang hoạt động theo chính sách tại thời điểm truy vấn; **không tự cho phép mọi API**.

**Không tự suy thiếu `aud` = được mọi RS chấp nhận.** Nếu chính sách API bắt buộc audience, RS phải có bằng chứng tin cậy khác được thiết kế rõ ràng hoặc **từ chối**.

### 6.3. Token inactive và bên hỏi không được tiết lộ metadata

Khi token không tồn tại, hết hạn, bị thu hồi hoặc AS không cho RS biết thông tin về token này, AS có thể trả:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
~~~

Một AS có thể **không tiết lộ audience của token cấp cho API A** khi API B introspect nó; thay vào đó trả `active:false`. Do đó, RS không được yêu cầu AS luôn phải hiển thị metadata của token không thuộc quyền tra cứu.

**HTTP 200 của introspection không đồng nghĩa token active**. RS phải đọc đúng Boolean `active`, kiểm tra audience và scope theo policy.

Nếu introspection trả **HTTP 401/403 vì credential RS sai**, timeout, 429 hoặc 5xx, đó là **lỗi xác minh/khả dụng**, không phải một kết luận token `active:false` hay `active:true`.

### 6.4. Ví dụ thuật toán kiểm tra tại RS

~~~text
authorizeRequest(request, routePolicy):
    token = extractSingleBearerToken(request)
    if token missing:
        return 401 Bearer challenge

    try:
        info = trustedIntrospectionOrApprovedCache(token, receivingRS)
        validateResponseSchema(info)
    catch as_timeout, as_auth_failure, invalid_response, as_unavailable:
        failClosedWithDependencyError()

    if info.active is not exactly true:
        return 401 invalid_token

    if not trustedAudienceContains(info.aud, receivingRS.audienceId):
        return 401 invalid_token

    if info.exp exists and now >= info.exp:
        return 401 invalid_token

    if not routePolicy.scopesSatisfiedBy(info.scope):
        return 403 insufficient_scope

    if not senderBindingValidWhenRequired(token, request, info):
        return 401 invalid_token

    if not objectAuthorizationAllows(info, request.resource):
        return 403 or 404 according to policy

    return processRequest()
~~~

Đây là **mã giả**, cần bổ sung kiểm tra issuer/AS, `nbf`, loại token, client/grant, nhiều AS, hạn mức và retry/cache phù hợp triển khai. **Sai audience thường được xử lý như token không hợp lệ đối với RS hiện tại**, trong khi token hợp lệ, đúng audience nhưng thiếu scope thường là **403 insufficient_scope**.

## 7. Kiểm tra audience chính xác, không dùng so khớp gần đúng

Audience thường được định danh bằng chuỗi hoặc URI. Một sai lầm nguy hiểm:

~~~javascript
// SAI: token cho orders-api-test có thể bị nhận ở orders-api.
if (introspection.aud.startsWith("orders-api")) {
  allow();
}
~~~

Tương tự, không dùng:

~~~text
tokenAudience.includes(expectedAudience)
host.endsWith("example.test")
audience.startsWith("https://api.example.test")
~~~

để tự suy audience đúng. Các cách trên có thể tạo **cross-environment/cross-resource audience confusion**.

### 7.1. So khớp theo tập audience chuẩn hóa

Ví dụ TypeScript minh họa một **hợp đồng AS–RS đã quy định** rằng `aud` là string hoặc array string:

~~~typescript
type IntrospectionMetadata = {
  active: boolean;
  aud?: string | string[];
  scope?: string;
  exp?: number;
  iss?: string;
};

function parseAudiences(raw: unknown): Set<string> {
  if (typeof raw === "string" && raw.length > 0) {
    return new Set([raw]);
  }
  if (Array.isArray(raw) && raw.length > 0 &&
      raw.every((s) => typeof s === "string" && s.length > 0)) {
    return new Set(raw);
  }
  throw new Error("audience_missing_or_invalid");
}

function audienceMatches(
  raw: unknown,
  expectedAudience: string
): boolean {
  return parseAudiences(raw).has(expectedAudience);
}

console.log(audienceMatches(["orders-api"], "orders-api")); // true
console.log(audienceMatches(["orders-api-test"], "orders-api")); // false
console.log(audienceMatches(["payments-api"], "orders-api")); // false
~~~

Đoạn code chỉ kiểm tra audience **đã nhận qua kết quả introspection tin cậy**. Nó không tự xác minh AS, token, thời hạn hay scope. **Không lấy `expectedAudience` từ một header do Client tự đưa.** RS phải biết audience của chính nó từ cấu hình bảo vệ, có thể theo từng route nếu gateway phục vụ nhiều API.

### 7.2. Scope không dùng chuỗi con

Theo [RFC 6749, mục 3.3](https://www.rfc-editor.org/rfc/rfc6749#section-3.3), scope-token phân cách bằng dấu SPACE, tên scope phân biệt hoa/thường.

~~~text
scope="orders:read:any" không tự chứa scope-token "orders:read".
scope="Orders:Read" không bằng "orders:read".
scope="orders:write" không mặc nhiên bao hàm "orders:read".
~~~

Khi audience đúng, RS vẫn phải so khớp scope-token **exact match** hoặc policy AND/OR tường minh; không được `string.includes("read")` để cấp quyền.

## 8. Thiết kế audience cho môi trường và các miền tin cậy

Một hệ thống thường có dev, staging, production và nhiều tenant. **Giới hạn audience phải phục vụ việc tách ranh giới**, không chỉ tách các API trong cùng môi trường.

### 8.1. Cross-environment token replay

Giả sử:

~~~text
STAGING:
  issuer  = https://auth-staging.example.test
  aud     = orders-api-staging

PRODUCTION:
  issuer  = https://auth.example.test
  aud     = orders-api-production
~~~

orders-api production phải chỉ tin issuer/AS đã cấu hình cho production và audience production chính xác. Không chấp nhận token staging chỉ vì tên client_id hoặc scope giống production.

Nếu cố ý dùng chung AS cho nhiều môi trường, cần phân tách audience/resource, Client registration, quyền và vùng dữ liệu rõ ràng. **Cùng issuer không cho phép bỏ qua audience**.

### 8.2. Multi-tenant có thể cần thêm ràng buộc

Một token có audience `inventory-api` không tự có quyền truy cập tenant-B nếu Client chỉ được cấp quyền cho tenant-A.

Các lựa chọn kiến trúc:

- Audience riêng cho **Resource Server**, kết hợp tenant claim/policy/ACL đáng tin;
- Audience/resource riêng theo từng tenant khi threat model và cấu hình thực sự đòi;
- Token exchange hoặc xin token mới cho tenant/resource thích hợp;
- Ứng dụng RS kiểm soát tenant isolation tại lớp truy vấn database.

Không dùng tenant ID trong URL hoặc header do Client tự khai như bằng chứng quyền. **Audience không thay quyền đối tượng hoặc tenant isolation.**

### 8.3. Audience ở mức service hay endpoint?

Thông thường audience tương ứng **một Resource Server hoặc một ranh giới tài nguyên**; scope và chính sách endpoint xác định thao tác bên trong.

~~~text
aud = orders-api
scope = orders:read
GET /orders/123 -> có thể đủ scope, vẫn cần object check

aud = orders-api
scope = orders:read
POST /orders/123/cancel -> thiếu orders:cancel
~~~

Có thể thiết kế audience chi tiết hơn khi thực sự có các miền bảo mật tách biệt, nhưng **không nhất thiết mỗi URL/HTTP route phải có audience riêng**. Quá nhiều audience có thể làm Client khó xin/cached token và gây lỗi cấu hình; quá ít audience có thể mở rộng bề mặt replay. Cân bằng theo ranh giới Resource Server, ownership, dữ liệu và mức rủi ro.

## 9. Multi-audience: khi nào một token được nhận tại nhiều API?

Một AS có thể cấp token với nhiều audience nếu chính sách cho phép. Ví dụ:

~~~json
{
  "active": true,
  "scope": "orders:read inventory:read",
  "aud": ["orders-api", "inventory-api"],
  "client_id": "reporting-worker"
}
~~~

Trong trường hợp đó, token có thể được **cả orders-api và inventory-api xem xét**. Nhưng từng RS vẫn phải xác minh `active`, đúng audience của mình, scope theo endpoint và quyền nghiệp vụ. **Multi-audience không có nghĩa một scope được áp dụng như nhau ở mọi API.**

### 9.1. Lý do hạn chế multi-audience

Nếu token trên lộ, attacker có thể thử cả hai API. Một token chỉ có `aud=["orders-api"]` sẽ bị inventory-api từ chối ở lớp audience.

| Tiêu chí | Token mỗi API một audience | Một token nhiều audience |
|---|---|---|
| **Blast radius nếu token lộ** | Giới hạn theo một RS/resource đã được cấp. | Có thể ảnh hưởng nhiều RS/resource. |
| **Quản lý Client token** | Cần phân tách token theo audience, scope. | Có thể bớt số token nhưng tăng quyền tổng hợp. |
| **Kiểm soát cấp quyền tại AS** | Rõ ràng từng resource được cấp. | Phải kiểm tra quyền của Client đối với mọi resource. |
| **Kiểm soát tại RS** | Check audience đơn và scope của API. | Check đúng audience trong danh sách, policy từng API. |
| **Thu hồi riêng theo API** | Có thể vô hiệu token chỉ dành cho một API. | Thu hồi toàn token ảnh hưởng nhiều API. |
| **Rủi ro token substitution** | Thấp hơn khi RS kiểm tra đúng. | Bề mặt trình token hợp lệ rộng hơn theo cấp quyền. |

**Khuyến nghị thiết kế:** Với payments/refund và các thao tác nhạy cảm, ưu tiên token hẹp có audience riêng và scope tối thiểu. Chỉ dùng multi-audience khi có nhu cầu được chứng minh, đánh giá threat model và AS/RS có hợp đồng rõ.

### 9.2. Multi-audience không được hình thành do Client tự nối chuỗi

Không tin một giá trị:

~~~http
X-Requested-Audience: orders-api,payments-api
~~~

trong request tới RS làm quyền mở rộng. Audience phải được **AS xác nhận trong token state**; RS không có quyền “nâng audience” sau khi thấy một header tự khai.

Ngay cả trong token request theo RFC 8707, Client có thể yêu cầu nhiều resource nhưng **AS phải cho phép theo chính sách**; không mặc định được cấp tất cả.

### 9.3. Hợp đồng scope cho multi-audience

Một hệ thống cần định nghĩa scope nào ứng với API nào:

~~~text
orders-api:
    orders:read
    orders:create

inventory-api:
    inventory:read
    inventory:adjust

payments-api:
    payments:read
    payments:refund
~~~

Từng RS phải có catalog scope rõ ràng. **Không diễn giải một scope chung `read` thành quyền đọc mọi API** chỉ vì token mang nhiều audience. Nếu scope được dùng chung có chủ đích, định nghĩa ý nghĩa cho từng RS và nguy cơ quyền chồng chéo.

## 10. Gateway và microservices: đừng làm mất audience boundary

Trong nhiều hệ thống, Client gửi token tới **API Gateway**, sau đó gateway định tuyến đến orders-api hoặc payments-api. Tên miền có thể giống nhau:

~~~text
https://api.example.test/orders/...
https://api.example.test/payments/...
~~~

Nhưng **cùng hostname không có nghĩa cùng audience**. Bên bảo vệ cần biết request đã được định tuyến tới **Resource Server/resource nào**.

~~~mermaid
flowchart LR
    C["Client"] -->|"Bearer token"| G["API Gateway"]
    G -->|"Route /orders"| O["orders-api"]
    G -->|"Route /payments"| P["payments-api"]
    G -->|"Introspection nếu được giao nhiệm vụ"| AS["Authorization Server"]
    O -->|"Introspection hoặc context tin cậy"| AS
    P -->|"Introspection hoặc context tin cậy"| AS
~~~

### 10.1. Hai cách xác minh tại gateway

**Mô hình A — RS tự xác minh:**

1. Gateway định tuyến request qua kênh nội bộ đã bảo vệ.
2. orders-api nhận token, xác minh qua AS introspection.
3. orders-api so sánh audience với `orders-api`, kiểm tra scope/ACL.
4. payments-api làm tương tự với audience riêng.

**Mô hình B — Gateway xác minh thay một phần cho RS:**

1. Gateway xác định route/resource theo cấu hình tin cậy.
2. Gateway introspect và kiểm tra audience của **API đích**, không chỉ audience chung của gateway.
3. Gateway truyền identity/authorization context đến backend qua **kênh được xác thực/bảo vệ**.
4. Backend chỉ tin metadata từ gateway có xác thực, vẫn thực thi quyền nghiệp vụ trên dữ liệu.
5. Mọi đường truy cập trực tiếp bypass gateway phải được chặn hoặc có bảo vệ tương đương.

**Sai lầm nguy hiểm:** Gateway chỉ kiểm tra `active:true` một lần, sau đó forward header `X-User`, `X-Scopes` và cho mọi backend chấp nhận mà không ràng buộc token với RS cụ thể.

### 10.2. Không tin header do Client giả mạo

Nếu Client có thể gửi:

~~~http
X-Verified-Audience: payments-api
X-Verified-Scope: payments:refund
~~~

và backend tin chúng như kết quả xác thực, attacker có thể bỏ qua audience. Cần:

- Strip các header nhạy cảm từ request ngoài trước khi gateway gán lại;
- Kênh gateway–backend tin cậy, xác thực và giới hạn network;
- Có integrity/authentication của context nội bộ khi kiến trúc yêu cầu;
- RS/backend chỉ dùng claims đã được xác minh, không dùng dữ liệu tự khai;
- Test đường bypass trực tiếp và các reverse proxy trung gian.

### 10.3. Service-to-service không tự forward token

Xét đường gọi:

~~~text
shopping-web
    |
    | Token O (aud=orders-api, scope=orders:read)
    v
orders-api
    |
    | orders-api cần hỏi payments-api
    v
payments-api
~~~

**orders-api không được chỉ chuyển Token O sang payments-api** và mong payments-api chấp nhận. Đó là mẫu cross-resource replay sai audience.

Khi orders-api cần gọi payments-api, có thể:

1. Dùng **client credentials** nếu yêu cầu thực sự thuộc quyền của workload orders-api và chính sách AS cho phép.
2. Dùng [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693) hoặc cơ chế on-behalf-of được hỗ trợ nếu cần chuyển tiếp ngữ cảnh người dùng, để AS phát token mới **đúng audience của payments-api** và scope tối thiểu.
3. Thiết kế delegation/policy riêng có chứng cứ actor/subject và quyền tương ứng nếu hệ thống hỗ trợ.

Token exchange không tự nâng quyền: AS phải xét Client, resource, chủ thể, actor, grant và scope. Không phải mọi AS hỗ trợ RFC 8693.

### 10.4. Phân biệt “đường gọi” với “đích audience”

Một token gửi đến gateway hostname `api.example.test` không nên được coi có audience mọi backend chỉ vì **network destination** là gateway. Khi kiểm tra audience phải phân biệt:

- Gateway có thể là RS độc lập khi **tự sở hữu tài nguyên**;
- Gateway cũng có thể chỉ là reverse proxy bảo vệ resource của orders-api;
- Một token audience gateway-only có thể **không đủ bằng chứng** cho backend payments-api nếu hợp đồng không ràng buộc audience thực tế.

Giải pháp không nhất thiết mỗi backend phải trực tiếp gọi AS; nhưng **chuỗi chứng cứ audience tới từng tài nguyên đích phải rõ ràng và không thể bị giả mạo**.

## 11. Giới hạn audience không ngăn replay trong cùng RS

Đây là giới hạn thường bị hiểu sai. Giả sử Token O:

~~~text
active = true
aud    = orders-api
scope  = orders:read
type   = Bearer
~~~

Attacker có giá trị Bearer token. Nếu gửi token tới orders-api ở một máy khác, **audience vẫn khớp**. RS có thể từ chối nếu token đã bị thu hồi, hết hạn, không đủ scope hoặc object access; nhưng **chính audience không chứng minh request do Client hợp pháp gửi**.

### 11.1. Hình dung giới hạn

~~~mermaid
flowchart TD
    T["Attacker sở hữu Bearer Token O bị lộ"] --> A["Gửi Token O sang payments-api"]
    T --> B["Gửi Token O sang orders-api"]
    A --> C{"aud có payments-api?"}
    C -->|"Không"| D["Từ chối cross-API replay"]
    B --> E{"aud có orders-api?"}
    E -->|"Có"| F["Tiếp tục kiểm tra active, scope, quyền dữ liệu"]
    F --> G{"Có sender constraint hợp lệ?"}
    G -->|"Không yêu cầu"| H["Bearer replay vẫn có thể xảy ra"]
    G -->|"Có yêu cầu, proof thiếu/sai"| I["Từ chối request"]
    G -->|"Proof hợp lệ"| J["Tiếp tục policy nghiệp vụ"]
~~~

**Audience ngăn một dạng phát lại theo đích**, không phải mọi dạng phát lại token. Vì thế “opaque token + audience” là một lớp phòng vệ, không phải hệ thống chống replay hoàn chỉnh.

### 11.2. Biện pháp bổ sung cho Bearer token

- Bảo vệ token khỏi lộ: TLS, Authorization header, không ghi log, redaction, chống XSS.
- Token có lifetime phù hợp, scope/audience hẹp và quyền dữ liệu tối thiểu.
- Thu hồi kịp thời, TTL introspection cache phù hợp yêu cầu và đo độ trễ.
- Giám sát dùng token từ vị trí/thiết bị bất thường; không dựa duy nhất vào IP/User-Agent làm chứng cứ mạnh.
- Với API nhạy cảm, cân nhắc **sender-constrained access token** như mTLS-bound hoặc DPoP-bound.
- Với hành động thay đổi trạng thái, cần **idempotency key, ràng buộc transaction và phát hiện request lặp**; token binding không thay thế an toàn nghiệp vụ.

### 11.3. Cùng audience cũng có thể có quyền object khác nhau

Một request dùng token `orders:read` để xem đơn 123 hợp lệ không có nghĩa được xem đơn 999. RS phải kiểm tra **user/tenant/object**; tên scope không đại diện mọi bản ghi.

Điều này giúp giới hạn tác hại ngay khi token bị lộ tại đúng RS: attacker chỉ có thể thử những thao tác nằm trong **scope và quyền nghiệp vụ** mà AS/RS đã cấp, trừ khi còn có lỗ hổng ở các lớp khác.

## 12. Sender-constrained access token với mTLS theo RFC 8705

[RFC 8705](https://www.rfc-editor.org/rfc/rfc8705) mô tả **mutual-TLS Client Authentication and Certificate-Bound Access Tokens**. Với certificate-bound access token, token được ràng buộc với một **chứng chỉ khóa công khai** của bên giữ token.

Ý tưởng:

1. Client xác lập kết nối **mTLS** bằng chứng chỉ và khóa riêng tương ứng.
2. AS cấp access token **được ràng buộc** với chứng chỉ (ví dụ thumbprint trong metadata `cnf` theo profile).
3. Client gọi RS với token và thực hiện mTLS phù hợp.
4. RS xác minh **ràng buộc giữa token và chứng chỉ phía Client thực sự trình**.
5. Token bị đánh cắp nhưng attacker không có khóa riêng/chứng chỉ phù hợp sẽ khó dùng lại ở đúng RS.

### 12.1. Tại RS cần kiểm tra gì?

Một introspection response có thể mang ràng buộc chứng chỉ, tùy cấu hình và thông tin AS trả:

~~~json
{
  "active": true,
  "aud": ["payments-api"],
  "scope": "payments:refund",
  "cnf": {
    "x5t#S256": "BASE64URL_SHA256_CERT_THUMBPRINT_EXAMPLE"
  }
}
~~~

Đây là **ví dụ cấu trúc**, không phải giá trị thumbprint thực. RS phải kiểm tra chứng chỉ phía Client đã dùng ở kết nối TLS phù hợp, không tin header `X-Client-Cert` do người gọi từ Internet tự gửi.

**Chỉ thấy `cnf` không đủ**: RS cần kiểm tra bằng chứng bên gửi thực tế, đồng thời vẫn kiểm tra audience, scope, active, expiry và quyền đối tượng.

### 12.2. Khi có reverse proxy hoặc TLS termination

Nếu mTLS terminate tại gateway, backend RS có thể không trực tiếp thấy chứng chỉ Client. Khi đó cần một **ranh giới xác thực tin cậy giữa gateway và backend** để truyền kết quả mTLS và token binding, có bảo vệ chống header spoofing và bypass.

Nếu triển khai sai, attacker có thể gửi header giả chứng chỉ và vượt qua mục đích sender binding. Cần kiểm thử cả kết nối trực tiếp, proxy, các vùng và failover.

### 12.3. Hạn chế của mTLS

- Quản trị chứng chỉ/khóa riêng và renewal tăng chi phí vận hành.
- Một số thiết bị/browser/network path khó dùng mTLS như backend workload.
- Nếu khóa riêng hoặc chính máy Client bị chiếm quyền, khả năng chống replay giảm.
- **mTLS-bound token không thay đổi việc audience phải chính xác**; có khóa đúng vẫn không được gọi API ngoài audience.

**mTLS chống phát lại theo bằng chứng bên gửi; audience chống phát lại sang đích không được cấp.** Hai lớp bổ sung cho nhau.

## 13. Sender-constrained access token với DPoP theo RFC 9449

[RFC 9449 — Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449) cung cấp cơ chế Client tạo **proof JWT có chữ ký** gắn với khóa công khai, HTTP method/URI và các ràng buộc khác. AS có thể cấp access token **ràng buộc với khóa DPoP**, còn RS xác minh proof khi sử dụng token.

**DPoP không chỉ là thêm một header bất kỳ vào Bearer token.** Phải triển khai đúng token type, proof và ràng buộc `cnf`/public key theo profile.

### 13.1. Thành phần chính của DPoP proof

| Thành phần | Vai trò |
|---|---|
| **Khóa public/private của Client** | Client dùng khóa riêng ký proof; AS/RS ràng buộc token với khóa công khai. |
| **`htm`** | HTTP method được proof ràng buộc, ví dụ GET. |
| **`htu`** | URI đích theo quy tắc DPoP (không gồm query/fragment theo profile). |
| **`iat`** | Thời gian phát hành proof, hỗ trợ giới hạn độ mới. |
| **`jti`** | ID duy nhất cho proof, dùng phát hiện/reject proof replay trong cửa sổ chấp nhận. |
| **`ath`** | Hash access token khi proof dùng để trình access token tới RS, liên kết proof với token cụ thể. |
| **`nonce`** | Có thể được AS/RS yêu cầu theo cơ chế DPoP nonce để tăng bảo vệ replay. |
| **`cnf.jkt`** | Thumbprint public key trong metadata của token bị ràng buộc theo profile. |

Khi dùng proof ở resource request, RS cần kiểm tra chữ ký, public key, `htm`, `htu`, `iat`, `jti`, `ath`, nonce khi yêu cầu và tương quan khóa với token.

### 13.2. Ví dụ request DPoP-bound token

~~~http
GET /orders/123 HTTP/1.1
Host: api.example.test
Authorization: DPoP <opaque-access-token-duoc-rang-buoc>
DPoP: <signed-proof-jwt>
~~~

Đây là ví dụ cấu trúc, không phải proof JWT thực. Một bearer token thường dùng `Authorization: Bearer`; **DPoP token phải được xử lý theo scheme/profile tương ứng**. Không để RS chấp nhận fallback không ràng buộc chỉ vì Client quên proof.

### 13.3. DPoP chống phát lại proof như thế nào?

Giả sử attacker sao chép access token nhưng không có khóa riêng DPoP: attacker không thể tự tạo proof mới hợp lệ cho RS. Nếu attacker sao chép **cả một proof cũ**, việc phát lại bị giới hạn bởi:

- Proof ràng buộc với method/URI cụ thể;
- Proof có `ath` ràng buộc access token;
- RS kiểm tra `iat`/nonce theo policy;
- RS dùng **`jti` replay cache** và từ chối proof đã được chấp nhận trước trong cửa sổ phù hợp.

**Thiếu kiểm tra `jti` hoặc cửa sổ thời gian có thể khiến một proof bị phát lại ở cùng endpoint.** DPoP yêu cầu xử lý replay riêng; một access token có `aud` đúng không thay thế replay cache.

### 13.4. DPoP không ngăn được mọi tấn công từ môi trường Client đã bị kiểm soát

Nếu XSS/malware điều khiển được ứng dụng hợp lệ hoặc sử dụng khóa riêng để ký proof, attacker có thể tạo các request hợp lệ trong thời gian xâm nhập. Khóa không xuất được từ WebCrypto/keystore có thể giảm nguy cơ **trích xuất khóa**, nhưng không luôn ngăn việc **lạm dụng khả năng ký**.

Vẫn cần chống XSS, bảo vệ refresh token, scope/audience hẹp, session control, thu hồi, kiểm tra nghiệp vụ và giám sát bất thường.

### 13.5. Audience và DPoP vẫn phải kiểm tra độc lập

Một DPoP proof được ký chính xác cho `GET /payments/456` **không biến token audience orders-api thành token cho payments-api**. Trước khi thực thi, RS cần cả:

~~~text
active == true
AND aud contains payments-api
AND scope covers required payment action
AND DPoP proof signature, method, URI, time, jti, ath and key binding valid
AND object/tenant policy permits request
~~~

Đây là lý do **giới hạn audience** và **sender constraint** là hai lớp phòng vệ khác nhau, không thay thế nhau.

## 14. Expiration, revocation và cache: giới hạn cửa sổ replay

Audience restriction không thay đổi thời gian sống của token. Một token audience hẹp vẫn có thể bị phát lại tại đúng RS trong khi còn hạn, chưa bị thu hồi và không có sender constraint hợp lệ.

### 14.1. Cửa sổ replay theo thời gian

Giả sử AS cấp token lúc **10:00**, hạn **10:10**, audience orders-api:

| Thời điểm | AS và RS | Tác động |
|---|---|---|
| 10:00 | Token active, đúng audience. | Client có thể gọi orders-api theo quyền cấp. |
| 10:03 | Token bị lộ. | Attacker có thể thử same-audience replay. |
| 10:05 | AS chưa thu hồi. | Audience chỉ chặn thử sang API khác. |
| 10:06 | AS thu hồi token. | RS phải nhận biết trạng thái mới; có thể có cache. |
| 10:10 | Token hết hạn. | RS không được chấp nhận khi expiration đã qua. |

Token ngắn hạn giảm **thời gian lạm dụng có thể xảy ra**, nhưng không ngăn attacker gửi request ngay sau khi đánh cắp token. Cần kết hợp thu hồi, sender binding, giới hạn scope và quyền dữ liệu.

### 14.2. Introspection cache và TTL

RS có thể cache metadata introspection `active:true` để giảm độ trễ/tải AS. Ví dụ RS cache lúc 10:00:00 với TTL 30 giây, AS thu hồi ở 10:00:05. RS có thể còn thấy kết quả active cũ trong gần **25 giây** theo policy cache.

Khi AS trả `exp`:

~~~text
remainingLifetime = max(0, exp - nowUnixSeconds)
positiveCacheTTL = min(configuredMaxTTL, remainingLifetime)
~~~

Nếu AS không trả `exp`, cache cần TTL **hữu hạn** theo hợp đồng. Không để một token tiếp tục hợp lệ chỉ vì AS không phản hồi hoặc Client vừa xin token khác.

### 14.3. Cache phải gắn với ngữ cảnh Resource Server

AS có thể **giới hạn metadata introspection theo caller RS**. Một token được AS tiết lộ cho orders-api không đồng nghĩa payments-api được nhận cùng dữ liệu. Bởi vậy cache cần cách ly theo issuer/AS, RS identity, tenant và ngữ cảnh quyền tra cứu khi cần.

~~~text
cacheKey = HMAC(cacheSecret,
  encodeUnambiguously(issuerId, rsId, tenantContext, rawToken)
)
~~~

Đây là **mã giả**. Không log token thô, cache key bí mật hoặc đưa token vào nhãn metric. Không dùng một cache global `active:true` chung cho mọi RS rồi bỏ qua kiểm tra audience.

### 14.4. Khi route/policy thay đổi

Nếu gateway chuyển `/reports` từ orders-api sang reporting-api, quyết định `allow=true` đã cache từ policy cũ **không tự dùng được** cho resource mới. Hãy đánh giá lại audience/scope với chính sách hiện hành hoặc invalidate cache quyết định theo policy version.

### 14.5. Độ trễ thu hồi nhiều tầng

[RFC 7009](https://www.rfc-editor.org/rfc/rfc7009) định nghĩa cơ chế thu hồi khi AS hỗ trợ. Nhưng thời gian nhận biết tại RS có thể bao gồm:

- AS commit trạng thái revoked/grant;
- DB replica hoặc đồng bộ liên vùng;
- AS token-state cache;
- Gateway/RS introspection cache;
- Event invalidation và các request đang xử lý.

**Không cam kết “thu hồi tức thì” chỉ vì opaque token được introspect**; cần đo đường chậm nhất và thiết kế TTL/invalidation tương ứng.

## 15. Phân biệt sai audience, thiếu scope và không xác minh được

| Điều kiện | Quyết định | HTTP thường phù hợp |
|---|---|---|
| Thiếu Bearer token | Chưa có credential. | **401** Bearer challenge. |
| AS trả `active:false` | Token inactive theo AS/caller. | **401 invalid_token**. |
| Token active nhưng `aud` không khớp RS | Token không hợp lệ tại RS này. | **401 invalid_token** thường phù hợp. |
| Token active, đúng audience, thiếu scope | Không đủ quyền endpoint. | **403 insufficient_scope**. |
| Token đủ scope nhưng sai tenant/object | Không đủ quyền nghiệp vụ. | **403/404** theo policy. |
| DPoP/mTLS-bound token thiếu proof hoặc binding sai | Sender constraint không đạt. | Từ chối theo profile, thường nhánh **401**. |
| AS timeout/5xx/schema sai | **UNVERIFIABLE**, không có kết quả tin cậy. | Có thể **503** lỗi phụ thuộc. |
| AS introspection trả 401 vì credential của RS sai | Lỗi xác thực RS với AS. | Không kết luận token inactive; **fail closed**. |
| Có cache còn hạn và đúng ngữ cảnh khi AS lỗi | Được dùng metadata cache theo policy. | Tiếp tục kiểm tra audience/scope/expiry. |
| Chỉ có cache quá hạn | Không có bằng chứng còn hạn. | Không cho qua; thường **503** khi phụ thuộc lỗi. |

Ví dụ token sai audience:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="payments-api", error="invalid_token"
Cache-Control: no-store
~~~

Ví dụ thiếu scope:

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="payments-api", error="insufficient_scope", scope="payments:refund"
Cache-Control: no-store
~~~

Ví dụ RS không introspect được do AS lỗi:

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/json
Cache-Control: no-store

{"error":"authorization_dependency_unavailable"}
~~~

Body HTTP 503 chỉ là **quy ước minh họa của API**, không phải body bắt buộc của RFC 7662.

**HTTP 401 từ AS trả RS vì credential introspection sai khác hoàn toàn HTTP 401 từ RS trả Client vì token invalid.** Không chuyển lỗi AS thành sự kiện đăng nhập lại hoặc refresh hàng loạt ở Client.

RS có thể dùng timeout, retry có giới hạn/backoff, circuit breaker và single-flight để chống quá tải AS; các biện pháp này **không tạo quyền truy cập** khi chưa xác minh được token.

## 16. Case study: chống replay giữa orders-api và payments-api

### 16.1. Bối cảnh

Một hệ thống có:

- **AS:** auth.example.test.
- **Client:** shopping-web.
- **RS O:** orders-api, audience `orders-api`.
- **RS P:** payments-api, audience `payments-api`.
- **Token:** opaque Bearer token có thời hạn ngắn.
- **Scope:** `orders:read`, `payments:read`, `payments:refund` tùy hành động.

AS cấp ba token độc lập trong ví dụ:

| Token | Audience | Scope | Mục đích |
|---|---|---|---|
| O | orders-api | orders:read | Đọc đơn hàng. |
| P | payments-api | payments:read | Đọc thanh toán. |
| R | payments-api | payments:refund | Yêu cầu hoàn tiền theo quy trình. |

### 16.2. Luồng hợp lệ và thử token sai API

~~~mermaid
sequenceDiagram
    autonumber
    participant C as shopping-web
    participant AS as Authorization Server
    participant O as orders-api
    participant P as payments-api

    C->>AS: Xin Token O cho orders resource, scope=orders:read
    AS-->>C: Opaque Token O
    C->>O: GET /orders/123 + Bearer Token O
    O->>AS: Introspection Token O
    AS-->>O: active=true, aud=[orders-api], scope=orders:read
    O->>O: Kiểm tra audience/scope/quyền đơn hàng
    O-->>C: 200 nếu đủ quyền

    C->>P: GET /payments/456 + Bearer Token O (sai audience)
    P->>AS: Introspection Token O
    AS-->>P: active=false hoặc metadata bị giới hạn
    P->>P: Không có bằng chứng audience payments-api
    P-->>C: Từ chối request

    C->>AS: Xin Token P cho payments resource
    AS-->>C: Opaque Token P
    C->>P: GET /payments/456 + Bearer Token P
    P->>AS: Introspection Token P
    AS-->>P: active=true, aud=[payments-api], scope=payments:read
    P-->>C: 200 nếu quyền đối tượng đạt
~~~

AS có thể trả `active:false` thay vì tiết lộ Token O cho caller P. Nếu trả metadata có audience orders-api thì P vẫn **phải từ chối** vì không chứa audience của nó.

### 16.3. Ba phép thử replay

**Thử A — Token O gửi sang payments-api:**

~~~text
Request: GET /payments/456 + Token O
Token O: aud=orders-api
Expected: payments-api
Result: REJECT do wrong audience
~~~

**Thử B — Token O bị đánh cắp, gửi lại orders-api:**

~~~text
Request: GET /orders/123 + Token O
Token O: aud=orders-api, scope=orders:read, active=true
Result: Audience đúng; Bearer replay CÓ THỂ thành công
        nếu không có sender constraint và object policy cũng đạt
~~~

**Thử C — Token O dùng hủy đơn:**

~~~text
Request: POST /orders/123/cancel + Token O
Token O: aud=orders-api, scope=orders:read
Required: orders:cancel
Result: REJECT do insufficient_scope
~~~

**Kết luận:** Audience chặn A, scope chặn C; hai lớp này **không tự chặn B**. Với trường hợp B cần giảm rủi ro lộ credential, sender constraint hoặc thu hồi token theo threat model.

### 16.4. Khi dùng DPoP-bound token

Nếu Token O được phát hành theo DPoP và RS thực thi proof validation đúng chuẩn, attacker chỉ lấy token nhưng không có private key **không thể tự tạo proof hợp lệ** cho orders-api.

Tuy nhiên, một attacker điều khiển môi trường Client có thể còn truy cập khả năng ký hoặc thực hiện request qua ứng dụng. RS vẫn phải kiểm tra audience, scope, proof và quyền đối tượng; DPoP không phải cách tự động loại bỏ mọi replay.

## 17. Kiểm soát vận hành và phát hiện lạm dụng

### 17.1. Danh mục audience cần được quản trị

Một tổ chức nên có bảng chuẩn cho mỗi RS:

| Thuộc tính | Ví dụ | Ý nghĩa |
|---|---|---|
| RS owner | Nhóm orders | Chịu trách nhiệm ranh giới tài nguyên. |
| Trusted AS/issuer | auth-prod | Không chấp nhận issuer tùy ý từ Client. |
| Expected audience | orders-api | So khớp chính xác. |
| Resource indicator | https://api.example.test/orders | Hợp đồng xin token tại AS. |
| Scope catalog | orders:read, orders:cancel | Quyền từng endpoint. |
| Introspection caller | orders-rs | Ai được AS cho xem metadata token. |
| Token lifetime | 10 phút (ví dụ) | Giới hạn cửa sổ token có thể bị dùng. |
| Max RS cache TTL | 10 giây (ví dụ) | Giới hạn độ trễ nhận biết revocation. |
| Sender constraint | mTLS/DPoP nếu có | Giảm same-audience replay. |
| Object/tenant policy | mayReadOrder | Chặn truy cập dữ liệu không được phép. |

Khi thêm API mới, đăng ký audience rõ ràng và kiểm thử rằng token của các API khác **không tự hợp lệ ở API mới**.

### 17.2. Metric và tín hiệu cảnh báo

Nên giám sát:

- Wrong-audience rejection theo RS/issuer/môi trường.
- API 401 invalid_token, 403 insufficient_scope và 503 introspection outage.
- Token issuance cho resource/scope ngoài dự kiến, request multi-audience bất thường.
- DPoP `jti` replay, `htm`/`htu` mismatch, `ath` mismatch, mTLS certificate-binding mismatch.
- AS 429/5xx, introspection latency p95/p99 và cache hit ratio.
- Độ trễ thu hồi token tới mọi RS và replication lag của AS.
- Gateway bypass, header spoofing hoặc định tuyến sai audience.
- Dấu hiệu cùng credential được sử dụng bất thường từ nhiều vị trí, **không coi IP/User-Agent là bằng chứng sender authentication mạnh**.

**Không log raw token, refresh token, secret RS, DPoP private key hay header Authorization.** Có thể tương quan bằng định danh nội bộ hoặc fingerprint dẫn xuất có khóa, quyền hạn/retention thích hợp.

### 17.3. Runbook khi phát hiện cross-resource replay

1. **Xác định** token được cấp bởi AS nào, audience thật, RS nhận, client_id/grant và thời điểm.
2. **Khoanh vùng** các route/gateway/backend có thể đã bỏ qua audience hoặc bị spoof header.
3. **Ngăn lạm dụng:** sửa policy, chặn bypass, cân nhắc revoke token/grant nếu có dấu hiệu token lộ.
4. **Đánh giá cache:** bảo đảm kết quả introspection active cũ không quá TTL, invalidate theo cơ chế tin cậy khi có.
5. **Đánh giá dữ liệu bị truy cập:** scope, object/tenant, thao tác đã thực hiện và khả năng replay nghiệp vụ.
6. **Điều tra nguồn lộ token:** logs, frontend XSS, proxy, telemetry, secret handling.
7. **Kiểm thử regression:** audience sai, issuer sai, proof sai, cache cũ, direct backend bypass và multi-audience.
8. **Hậu kiểm:** cập nhật catalog audience, metrics, security SLO và quy trình triển khai.

Không mặc định mọi wrong-audience request đều là tấn công; có thể là bug token cache của Client. Tuy nhiên, dấu hiệu này vẫn cần được phân tích theo tần suất, nguồn và mức rủi ro.

## 18. Ma trận kiểm thử audience restriction và replay

| Tình huống | Kết quả mong đợi |
|---|---|
| Token active, đúng orders-api audience, GET orders | Qua bước audience; còn scope/ACL. |
| Token active, audience orders-api, gửi tới payments-api | **Từ chối** do wrong audience. |
| Token scope payments:read nhưng audience orders-api, gửi payments-api | Từ chối dù scope cùng tên endpoint. |
| Token đúng audience, thiếu scope | 403 insufficient_scope khi phù hợp. |
| Token đúng audience/scope nhưng khác tenant/object | Từ chối theo quyền dữ liệu. |
| Token có hai audience O và I, gửi inventory-api | Qua audience nếu được cấp; vẫn kiểm tra scope/policy. |
| Token audience orders-api-test gửi orders-api | Từ chối; không dùng prefix match. |
| Token thiếu `aud` nhưng RS yêu cầu audience | Không mặc định cho qua. |
| AS trả `active:false` | Từ chối token, thường 401. |
| AS trả HTTP 200 với `active:"true"` string | Sai schema; không cấp quyền. |
| AS từ chối credential introspection của RS | Không gán token inactive; fail closed. |
| AS timeout và cache hết TTL | Không cấp quyền; có thể 503. |
| AS timeout, cache của RS khác còn active | Không dùng metadata sai ngữ cảnh. |
| RS cache active lâu hơn `exp` | Không được chấp nhận token expired. |
| RS cache active sau khi AS revoke | Rủi ro bị giới hạn bởi TTL/SLO đã phê duyệt. |
| Gateway chỉ check active, bỏ qua route audience | Test phát hiện lỗ hổng; phải chặn sai audience. |
| Client gửi header `X-Verified-Audience` giả | Gateway strip/không tin; backend từ chối. |
| Attacker gọi backend trực tiếp bỏ gateway | Không được bypass policy. |
| Service A forward Token A audience A tới Service B | B từ chối; cần token audience B. |
| Client xin resource không được phép theo RFC 8707 | AS từ chối hoặc thu hẹp theo policy. |
| Attacker replay Bearer token ngay tại đúng audience | Audience không tự ngăn; kiểm tra binding/TTL/revoke/ACL. |
| DPoP-bound token không có proof | RS từ chối. |
| DPoP proof ký bằng khóa không gắn token | RS từ chối. |
| DPoP proof có `htm`, `htu` hoặc `ath` sai | RS từ chối. |
| DPoP proof có `jti` tái dùng trong cửa sổ | RS từ chối replay. |
| mTLS-bound token dùng chứng chỉ khác binding | RS từ chối. |
| Reverse proxy chuyển header client-cert giả | Không coi header Client tự đưa là bằng chứng mTLS. |
| Token thiếu sender proof nhưng endpoint bắt buộc proof | Từ chối; không tự downgrade sang Bearer. |
| Lặp payment request có token hợp lệ | Idempotency/transaction policy ngăn thực hiện nghiệp vụ trùng. |
| Token staging gửi production | Từ chối theo issuer/audience boundary. |

## 19. Những hiểu nhầm thường gặp

| Hiểu nhầm | Cách hiểu đúng |
|---|---|
| “Audience là cơ chế chống mọi replay.” | Nó hạn chế **RS được nhận token**, không tự chặn same-audience replay. |
| “Một token active dùng được mọi API tin AS.” | Mỗi RS cần audience đúng mình. |
| “Scope payments:refund chứng minh audience payments-api.” | Scope và audience độc lập. |
| “Cùng issuer/client_id là cùng audience.” | Một AS/Client có thể có token cho nhiều tài nguyên khác nhau. |
| “So khớp gần đúng audience là được.” | Phải exact match/ánh xạ đáng tin. |
| “Client gửi resource thì AS bắt buộc phải cấp.” | AS quyết định quyền theo chính sách. |
| “Opaque token không kiểm tra được audience vì không chứa JWT.” | AS có thể trả audience qua introspection. |
| “Introspection HTTP 200 nghĩa token active.” | Cần `active` Boolean và mọi ràng buộc khác. |
| “Thiếu aud nghĩa token dùng mọi nơi.” | Không có bằng chứng audience không thể mặc định mở quyền. |
| “Multi-audience luôn tốt vì ít token hơn.” | Nó mở rộng bề mặt replay khi token lộ. |
| “Gateway đã kiểm tra là backend tin mọi header.” | Phải bảo vệ trust boundary và ràng buộc audience API đích. |
| “Service A có thể forward nguyên token sang Service B.” | Token A không tự được cấp cho B. |
| “mTLS/DPoP thay thế audience.” | Sender constraint và audience bảo vệ các chiều khác nhau. |
| “DPoP có chữ ký nên không cần replay cache.” | RS phải kiểm tra `jti`, thời gian/nonce theo profile. |
| “Audience đúng nghĩa attacker không dùng được token bị lộ.” | Same-audience Bearer replay vẫn có thể xảy ra. |
| “AS revoke nghĩa mọi RS chặn ngay.” | Cache/replica/event có thể làm trễ. |
| “AS lỗi thì cho qua giữ uptime.” | Không có xác minh tin cậy thì fail closed. |
| “Idempotency không cần khi token có DPoP.” | Proof bảo vệ token use; nghiệp vụ vẫn phải chống request lặp. |

## 20. Câu hỏi tự kiểm tra

1. Cross-resource token replay là gì? Khác gì với same-audience Bearer replay?
2. Vì sao token audience orders-api không được trình tại payments-api dù chung AS?
3. Vì sao một Bearer token bị lộ có thể bị replay ngay tại orders-api dù audience đúng?
4. Phân biệt issuer, audience, scope, client_id và subject theo ví dụ đơn hàng.
5. Tham số `resource` theo RFC 8707 dùng để yêu cầu gì và ai quyết định thực cấp?
6. AS trả `active:true`, `aud=["orders-api"]`; payments-api phải làm gì?
7. Khi introspection thiếu `aud`, RS bắt buộc kiểm tra audience cần xử lý ra sao?
8. Vì sao `startsWith("orders-api")` là cách so khớp nguy hiểm?
9. Multi-audience làm tăng blast radius token bị lộ như thế nào?
10. Token đúng audience nhưng thiếu scope cần phản hồi thế nào?
11. Token đúng scope nhưng khác tenant/owner của object thì sao?
12. Gateway chỉ check token active và không kiểm tra audience theo route nguy hiểm thế nào?
13. Vì sao không nên forward token audience A sang Service B? Có những lựa chọn nào?
14. mTLS-bound token ràng buộc token với chứng chỉ Client theo cách nào?
15. DPoP proof có `htm`, `htu`, `iat`, `jti`, `ath` để làm gì?
16. Vì sao RS phải có DPoP proof replay detection chứ không chỉ kiểm tra chữ ký?
17. Khi malware có thể sử dụng khóa ký DPoP trong ứng dụng, DPoP còn giới hạn gì?
18. RS cache `active:true` TTL 30 giây; AS revoke sau 5 giây. Rủi ro tồn tại thêm bao lâu trong ví dụ?
19. Phân biệt 401 invalid_token, 403 insufficient_scope và 503 introspection unavailable.
20. Tại sao payment API vẫn cần idempotency khi token đã có audience và DPoP?
21. Hãy thiết kế audience riêng cho dev/staging/prod có cùng tên scope mà không cho token qua môi trường khác.
22. Đề xuất test đảm bảo Token O không thể được payments-api chấp nhận qua gateway **hoặc** backend trực tiếp.
23. Khi một token có multi-audience, từng RS còn phải kiểm tra những quyền nào?
24. Khi AS không hoạt động và cache RS hết hạn, vì sao không thể cho qua dựa trên kết quả cũ?

**Ghi nhớ:** **Giới hạn audience** là bảo vệ **chống replay sang tài nguyên khác**: token cho RS A không được RS B chấp nhận. Với **opaque access token**, RS có thể xác minh audience qua **RFC 7662 introspection**; `active:true` chưa đủ cho phép request. Nhưng audience **không tự chống same-audience Bearer replay**. Khi rủi ro yêu cầu, cần kết hợp bảo vệ token, hạn/thu hồi/cache, scope và quyền object, **mTLS-bound token hoặc DPoP** và cơ chế chống lặp nghiệp vụ. Các ranh giới này phải được thực thi nhất quán từ AS qua gateway tới mọi RS.

## Tài liệu tham khảo

- [RFC 6749 — OAuth 2.0 Authorization Framework, mục 3.3 Scope](https://www.rfc-editor.org/rfc/rfc6749#section-3.3)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693)
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)


