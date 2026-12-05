# Xử lý Authorization Server down khi xác minh opaque access token

## Mục tiêu học tập

Sau bài **“Xử lý authorization server down”** thuộc chương **Remote call resilience** của module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**, bạn có thể:

- Giải thích tại sao **Authorization Server (AS)** ngừng hoạt động ảnh hưởng trực tiếp đến **Resource Server (RS)** dùng **opaque access token** và RFC 7662 introspection, khác với JWT được xác minh cục bộ trong một số kiến trúc.
- Phân biệt **token inactive** do AS xác nhận với **token chưa thể xác minh** vì timeout, HTTP 401 của introspection caller, 429, 5xx, TLS, DNS hoặc JSON response lỗi.
- Áp dụng nguyên tắc **fail closed**: không tự biến AS outage thành `active:true`, principal mặc định hoặc `permitAll`.
- Thiết kế các biện pháp **timeout, deadline, retry có giới hạn, exponential backoff/jitter, circuit breaker, bulkhead, bounded concurrency, connection pooling** và giảm retry storm.
- Xác định trường hợp có thể sử dụng **introspection cache còn hiệu lực**, giới hạn bởi `exp`, audience, issuer, token type, quyền RS caller và chính sách thu hồi.
- Hiểu đánh đổi **availability – security freshness – revocation propagation**, tránh coi cache hết hạn như bằng chứng token vẫn active.
- Đề xuất **AS high availability, failover nội bộ tin cậy, proxy/region routing** mà không gửi raw token và RS caller credential sang endpoint lạ.
- Thiết kế HTTP error contract **401 invalid_token**, **403 insufficient_scope**, **503 dependency unavailable** và thông điệp Client tránh refresh/login storm.
- Tích hợp chính sách với **Spring Boot/Spring Security Resource Server**, `OpaqueTokenIntrospector` và HTTP client theo cách có thể kiểm thử và tùy phiên bản.
- Xây dựng **failure-injection tests**, monitoring/SLO, incident runbook và checklist vận hành khi AS mất khả dụng.

> **Phạm vi:** Bài tập trung vào **opaque OAuth 2.0 access token**, nơi RS dùng **RFC 7662 Token Introspection** để hỏi AS về token. Các ví dụ Spring Security dùng Servlet/HTTP đồng bộ làm minh họa; API cụ thể khác nhau theo Spring Boot/Spring Security version. Các URI, token, chủ thể, TTL và ngưỡng latency chỉ là **giả lập**, phải thay bằng số liệu/threat model được phê duyệt khi triển khai production. Không mặc định một thư viện tự có cache, retry hoặc breaker an toàn nếu chưa xác minh.

## 1. Vì sao AS down là sự cố nghiêm trọng đối với opaque token?

Một **opaque access token** thường là handle ngẫu nhiên do AS cấp. Nó không mang một bộ claims được RS xác minh cục bộ như JWT tự chứa. Khi Client gọi:

~~~http
GET /api/orders/123 HTTP/1.1
Host: orders.example.test
Authorization: Bearer <OPAQUE_ACCESS_TOKEN_GIA_LAP>
~~~

RS có thể phải hỏi AS:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <ORDERS_RS_INTROSPECTION_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=<OPAQUE_ACCESS_TOKEN_GIA_LAP>&token_type_hint=access_token
~~~

Nếu AS trả dữ liệu hợp lệ:

~~~json
{
  "active": true,
  "client_id": "shopping-web",
  "sub": "user-42",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "iss": "https://auth.example.test",
  "exp": 1893492600
}
~~~

thì RS **mới có bằng chứng từ AS** để kiểm tra tiếp audience, scope và quyền nghiệp vụ. Nhưng nếu AS đang down, **không có kết quả xác minh mới**; token có thể vẫn active, đã hết hạn, vừa bị thu hồi hoặc chưa từng tồn tại.

### 1.1. Ba khái niệm phải tách riêng

| Khái niệm | Ví dụ | RS biết gì? |
|---|---|---|
| **Active** | Introspection HTTP 200 với `active:true` từ AS tin cậy. | Token được AS xác nhận active ở thời điểm/điều kiện truy vấn; còn phải xét policy RS. |
| **Inactive** | Introspection HTTP 200 với `active:false` từ AS tin cậy. | AS xác nhận token inactive với caller hiện tại; từ chối. |
| **Unverifiable / Unknown** | Timeout, AS HTTP 401 caller, 429/5xx, DNS/TLS lỗi, malformed response. | **Chưa xác minh được trạng thái hiện tại**; không được suy active hoặc inactive. |

**AS down không có nghĩa mọi token lập tức bị revoke**, cũng **không có nghĩa mọi token còn hiệu lực**. Đây là tình huống thiếu bằng chứng mới, cần điều khiển an toàn.

### 1.2. Lý do kiến trúc gây phụ thuộc

Opaque introspection cho phép AS quản lý trạng thái và thu hồi tập trung. Tuy nhiên nó đưa một **remote dependency** vào đường xử lý request API:

~~~text
Client -> Gateway -> Resource Server -> Introspection AS
                               |
                               +-> Database / Business Service
~~~

Nếu xác minh cần introspect mỗi request, một lần AS outage có thể làm hàng loạt API không phục vụ request mới, ngay cả khi business database vẫn khỏe.

**Bài toán không chỉ là availability**: nếu nới xác thực để phục vụ traffic trong outage, hệ thống có thể cho phép token đã revoke hoặc bị đánh cắp.

### 1.3. So sánh khái quát với JWT

| Khía cạnh | Opaque + introspection | JWT được xác minh chữ ký cục bộ |
|---|---|---|
| Xác minh trạng thái | Thường cần AS trên cache miss. | Có thể xác minh signature/claims offline nếu đã có khóa và policy. |
| AS outage | Có thể khiến request chưa được cache không xác minh được. | Token đã có, khóa tin cậy còn dùng được có thể vẫn validate, nhưng cấp/refresh token và cập nhật keys có thể bị ảnh hưởng. |
| Thu hồi tức thời | AS có thể báo inactive ở lần introspection kế tiếp, bị trì hoãn bởi cache. | Thường cần denylist/introspection/short TTL hoặc cơ chế riêng để có revoke gần tức thời. |
| Ràng buộc aud/scope | RS kiểm tra metadata từ AS. | RS kiểm tra claims tin cậy trong JWT. |
| Rủi ro | AS dependency, stale cache, network failures. | Key management, claim validation và revoke propagation. |

Đừng coi chuyển toàn bộ opaque token sang JWT là cách chữa outage mặc định. Đó là **thay đổi threat model, token lifecycle, revocation semantics và vận hành**, cần đánh giá độc lập.

## 2. Nhận diện các kiểu AS “down”

Từ góc nhìn RS, “AS down” bao gồm nhiều lỗi với cách khắc phục khác nhau.

### 2.1. Network-level failures

- **DNS lookup failure**: RS không resolve được hostname AS.
- **TCP connection refused**: không có process chấp nhận kết nối ở đích.
- **Connect timeout**: mạng hoặc AS không phản hồi trong ngân sách.
- **TLS handshake failure**: chứng chỉ hết hạn/sai hostname/trust store/CA.
- **Read timeout**: đã kết nối nhưng AS trả response quá chậm.
- **Proxy hoặc service mesh lỗi**: request không đến đúng AS hoặc bị rewrite.
- **Network partition**: một AZ/region RS không tới được AS, vùng khác vẫn bình thường.

**Không xử lý lỗi TLS bằng cách disable certificate/hostname verification hoặc fallback sang HTTP plaintext.** Raw token và credential RS đi trên đường này.

### 2.2. AS-level failures

- HTTP **500/502/503/504**: lỗi nội bộ, upstream hoặc khả năng phục vụ.
- HTTP **429 Too Many Requests**: AS đang rate-limit hoặc bảo vệ quá tải.
- AS process còn sống nhưng **token store/DB unavailable**.
- AS có **read replica lag** khiến token mới cấp chưa được thấy hoặc revoke chưa lan truyền.
- AS trả **HTML/login page** vì sai route/proxy hoặc redirect, thay vì JSON introspection.
- AS trả HTTP 200 nhưng **schema thiếu `active` hoặc sai kiểu**.
- AS không còn chấp nhận **RS caller credentials**, trả 401/403.

### 2.3. Config-level failures trông giống outage

Ví dụ RS deploy với:

~~~text
Expected:
  https://auth.example.test/oauth2/introspect

Actual:
  https://auth.example.test/oauth2/token
~~~

Token endpoint không phải introspection endpoint. RestClient có thể nhận HTTP 400/401 thay vì `active`. Đây là **sai cấu hình**, không phải token bị thu hồi.

Một lỗi khác: `orders-api-production` trỏ AS staging. AS staging có thể trả `active:false` vì không biết token production, tạo triệu chứng giống outage/cross-environment mismatch.

### 2.4. Phân loại theo bằng chứng

| Tín hiệu | Có response RFC 7662 tin cậy? | Hành động |
|---|---|---|
| HTTP 200 + Boolean `active:false` | Có: inactive theo AS/caller. | Từ chối token, thường 401 invalid_token. |
| HTTP 200 + Boolean `active:true` | Có: active. | Kiểm tra aud/scope/exp/token type và quyền domain. |
| AS HTTP 401/403 introspection caller | Không có kết luận về trạng thái access token. | Fail closed, xử lý credential/AS caller permission. |
| AS HTTP 429/5xx | Chưa có trạng thái tin cậy. | Retry có giới hạn nếu phù hợp; fail closed khi thiếu cache còn hạn. |
| DNS/TLS/connect/read timeout | Chưa có trạng thái tin cậy. | Fail closed; phục hồi dependency/network. |
| JSON malformed/missing `active` | Không có kết quả hợp đồng. | Không cấp principal; cảnh báo schema/config. |

### 2.5. Diagram quyết định đầu tiên

~~~mermaid
flowchart TD
    A["RS nhận Bearer opaque token"] --> B{"Có metadata cache đã xác minh còn hạn, đúng context?"}
    B -->|"Có"| C["Kiểm tra lại aud, scope, exp, policy"]
    B -->|"Không"| D{"AS introspection trả response đáng tin?"}
    D -->|"active=true"| C
    D -->|"active=false"| E["401 invalid_token"]
    D -->|"timeout, 401 caller, 429/5xx, TLS, schema"| F["UNKNOWN / unverifiable"]
    F --> G["Fail closed; phản hồi dependency theo contract"]
    C --> H{"Tất cả quyền route, object, tenant đều đạt?"}
    H -->|"Có"| I["Cho phép business request"]
    H -->|"Không"| J["Từ chối 401/403/404 tùy nguyên nhân"]
~~~

**“Có cache còn hạn” không tự đồng nghĩa cho phép:** dữ liệu cache phải được AS xác minh trước, thuộc đúng issuer/RS caller/audience, không vượt `exp`, không vượt TTL và không bị invalidated.

## 3. Nguyên tắc cốt lõi: fail closed nhưng phân loại lỗi chính xác

**Fail closed** nghĩa là khi không xác minh được token hoặc quyền, hệ thống **không cấp quyền**. Nó không có nghĩa phải nói sai rằng AS đã trả `active:false`.

### 3.1. Phản ví dụ fail open

~~~java
// ANTIPATTERN: Không được sử dụng
try {
    return delegate.introspect(token);
} catch (Exception ex) {
    return makePrincipal("anonymous", "SCOPE_orders:read", "ROLE_ADMIN");
}
~~~

Khi AS timeout, code này tạo principal được phép truy cập. Sự cố availability lập tức biến thành **authentication bypass**.

Một biến thể nguy hiểm khác:

~~~java
// ANTIPATTERN
catch (RestClientException ex) {
    securityPolicy.disableAuthorizationTemporarily();
    return allowRequest();
}
~~~

**Không bao giờ** tắt audience/scope/object policy để giữ tỷ lệ HTTP 200.

### 3.2. Phản ví dụ đánh đồng outage với invalid_token

~~~java
// ANTIPATTERN: Không đúng ngữ nghĩa
catch (RestClientException ex) {
    throw new BadOpaqueTokenException("Revoked token");
}
~~~

Vẫn không cấp quyền, nhưng có thể làm Client nhận **401 invalid_token** và tự refresh/relogin liên tục. Với AS đang quá tải, đây có thể là **refresh storm** làm sự cố trầm trọng thêm.

Đúng hơn là:

- **Inactive:** AS trả Boolean `active:false`.
- **Unverifiable:** AS không cung cấp response đáng tin vì dependency/config/network.
- **Wrong audience:** token không được phép dùng tại RS này dù AS có thể trả active.
- **Insufficient scope:** token đã xác thực đúng RS nhưng không đủ quyền endpoint.
- **Business denial:** subject/tenant/object không được phép.

### 3.3. Bảng HTTP semantics thường phù hợp

| Tình huống | Phản hồi RS thường phù hợp | Lưu ý |
|---|---|---|
| Thiếu Bearer ở protected route | **401 Unauthorized** + Bearer challenge. | Client cần trình credential hợp lệ. |
| AS xác nhận `active:false` | **401 invalid_token**. | Không tiết lộ nguyên nhân chi tiết của token. |
| Active nhưng aud sai RS | Thường **401 invalid_token**. | Token không hợp lệ tại tài nguyên này. |
| Active đúng aud nhưng thiếu scope | **403 insufficient_scope**. | Không tự nâng scope khi refresh. |
| Scope đủ nhưng object/tenant không được phép | **403/404** theo domain policy. | Tránh lộ sự tồn tại object khi cần. |
| AS timeout/5xx, không cache hợp lệ | **Fail closed**; có thể trả **503**. | Cần exception mapping theo framework/version. |
| AS trả 401 cho **RS caller** | **Fail closed**, xử lý secret/registration. | Không có bằng chứng token của Client inactive. |

Một response phụ thuộc minh họa:

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/json
Cache-Control: no-store
Retry-After: 5

{"error":"authorization_dependency_unavailable"}
~~~

`Retry-After: 5` chỉ dùng nếu có chính sách retry window tương ứng, **không bịa thời gian AS phục hồi**. Response 503 và body trên là **hợp đồng ứng dụng**, không phải bắt buộc từ RFC 7662; một số Spring Security configurations mặc định có thể trả lỗi khác, cần kiểm thử và tùy chỉnh nếu sản phẩm yêu cầu.

### 3.4. Ở đâu trả 503?

Giả sử `OpaqueTokenIntrospector` ném exception do AS timeout. Cần thiết kế rõ cách exception đi qua **authentication provider, Bearer filter, entry point hoặc global handler**. Không mặc định mọi `RuntimeException` từ introspector sẽ được biến thành HTTP 503; có thể thành 500 hoặc authentication failure khác tùy phiên bản/cấu hình.

Nếu sản phẩm muốn 503:

1. Giữ phân biệt **invalid token vs unavailable dependency**.
2. Tạo custom error type/classification có nguồn gốc từ HTTP client rõ.
3. Tùy biến exception translation ở **đúng layer** và test đường filter chain thật.
4. Đảm bảo lỗi không tạo principal/authority.
5. Cấm đưa raw token/RS secret/AS response body vào error payload.

## 4. Phân tích trust boundary khi AS không sẵn sàng

### 4.1. AS trả lời trạng thái, RS quyết định quyền API

Dù AS hoạt động bình thường:

~~~json
{
  "active": true,
  "scope": "orders:read",
  "aud": ["orders-api"],
  "sub": "user-42",
  "exp": 1893492600
}
~~~

RS vẫn phải kiểm tra:

- **Issuer/AS đáng tin** đúng môi trường/tenant.
- **Audience** token dành cho `orders-api`, không phải `payments-api`.
- **Scope** đúng quyền route, ví dụ `SCOPE_orders:read`.
- **Expiration/not-before/token type** theo profile và AS contract.
- **mTLS/DPoP sender constraint** nếu profile yêu cầu.
- **Domain authorization**: user/tenant có quyền xem order 123 không.

Khi AS down, **không có lý do bỏ các bước đó** chỉ vì các bước này làm request chậm hơn.

### 4.2. Hai hop có hai credential

~~~text
Client -> RS /api/orders:
    Authorization: Bearer <opaque access token>

RS -> AS /oauth2/introspect:
    Authorization: Basic <RS introspection caller credential>
    Body: token=<opaque access token>
~~~

HTTP 401 từ **AS** có thể do RS caller secret sai. HTTP 401 từ **RS** có thể do user thiếu/invalid Bearer. Hai trạng thái không đồng nhất.

Secret RS bị rotate không tự revoke tất cả access token của Client. Nếu xảy ra đồng thời credential compromise, cần đánh giá từng loại credential độc lập.

### 4.3. Không tự chuyển AS khi Client đề xuất URL khác

Một workaround nguy hiểm:

~~~text
AS primary timeout:
    introspectionUri = request.header["X-Backup-Introspection-URL"]
    POST token + RS secret to introspectionUri
~~~

Client có thể chuyển request đến endpoint của attacker, khiến RS gửi **raw access token và Basic caller credential** sang host ngoài. Failover chỉ được phép giữa **trusted AS endpoints** được phê duyệt, có TLS, credential, policy và consistency phù hợp.

### 4.4. Lỗi TLS không phải “AS xác nhận inactive”

Nếu certificate hết hạn hoặc hostname không khớp, RS **không xác minh được đường kết nối tin cậy**. Phải fail closed và sửa chứng chỉ/trust store, không bypass TLS hoặc coi token invalid nhằm “thử refresh lại”.

## 5. Mô hình SLO: availability, latency và security freshness

Một hệ thống opaque introspection thường cần đánh đổi:

- **Availability:** API phục vụ được bao nhiêu request trong AS outage?
- **Latency:** thêm bao nhiêu RTT HTTP khi cache miss?
- **Freshness:** RS phát hiện token revoked nhanh tới mức nào?
- **Safety:** RS có bao giờ cấp quyền thiếu bằng chứng?
- **Capacity:** AS/R​S chịu tải peak và retry storm ra sao?

### 5.1. Mô hình latency đơn giản

~~~text
T_api =
    T_gateway
  + T_bearer_extraction
  + T_introspection_or_cache
  + T_route_authorization
  + T_domain_authorization
  + T_business_processing
~~~

Ví dụ AS p95 introspection mất 45 ms, còn business logic 15 ms, thì dependency này có thể chiếm đa phần latency. Cần đo theo **region, route, cache hit/miss, AS caller, timeout class** thay vì chỉ dùng giá trị trung bình.

### 5.2. Các SLO cần tách

| SLO/metric | Câu hỏi |
|---|---|
| AS introspection availability | RS có nhận được response hợp lệ đúng deadline không? |
| AS introspection p95/p99 | Phụ thuộc HTTP làm API chậm bao nhiêu? |
| API request error budget | Lỗi 401/403/503 được phân biệt theo security semantics chưa? |
| Revocation propagation lag | AS revoke xong bao lâu RS ngừng chấp nhận token? |
| Cache freshness | Bao nhiêu kết quả active được sử dụng gần TTL/exp boundary? |
| Policy correctness | Token sai audience/thiếu scope có bao giờ được phép không? |
| AS caller auth failures | Credential RS có bị sai/rotate thiếu đồng bộ không? |
| Fail-closed conformance | AS outage có làm token unchecked được cấp quyền không? |

**Tăng availability bằng cách trả 200 cho unchecked token không phải thành công về resilience**. Đây là lỗi integrity/authorization, cần được xem là incident bảo mật.


## 6. Timeout và deadline: không chờ AS vô hạn

Opaque introspection có thể tạo một remote call cho mỗi request hoặc mỗi cache miss. Khi AS chậm, các request RS giữ thread, HTTP connection và memory; nếu thiếu giới hạn, sự cố của AS sẽ lan thành **resource exhaustion** ở RS.

### 6.1. Các giới hạn cần phân biệt

| Giới hạn | Bảo vệ |
|---|---|
| DNS resolution timeout, nếu HTTP stack hỗ trợ | Lookup hostname bị treo. |
| TCP connect timeout | RS không kết nối được AS. |
| TLS handshake timeout | Kênh TLS không hoàn thành. |
| Pool acquisition timeout | Đợi connection từ HTTP pool quá lâu. |
| Response/read timeout | AS chấp nhận kết nối nhưng không trả lời. |
| Overall introspection deadline | Tổng giới hạn gồm queue, connect, read, retry. |
| API request deadline | Introspection không chiếm toàn bộ ngân sách API. |

Không mặc định `introspection-uri` của Spring Boot tự cấu hình mọi timeout. Kiểm tra HTTP client thực tế của introspector và version framework.

### 6.2. Ngân sách latency

Giả sử API có deadline **800 ms**, mô hình minh họa:

~~~text
API deadline:                      800 ms
Gateway, security and routing:      20 ms
Business/database reserve:        400 ms
Remaining possible introspection:  380 ms
~~~

Có thể chọn ngân sách introspection nhỏ hơn 380 ms để còn margin. **Không dùng các số trên như SLO mặc định**; cần đo latency p95/p99 của AS, vùng mạng và business route.

Sai lầm phổ biến: mỗi HTTP attempt timeout 3 giây, retry 3 lần, trong khi API deadline 800 ms. Client đã bỏ request nhưng RS vẫn có thể giữ tài nguyên, làm outage lan rộng.

### 6.3. Ví dụ cấu hình HTTP client đồng bộ

~~~java
// Ví dụ dùng Spring Framework/RestClient; kiểm tra API theo version
SimpleClientHttpRequestFactory requestFactory =
    new SimpleClientHttpRequestFactory();
requestFactory.setConnectTimeout(200); // ms minh họa
requestFactory.setReadTimeout(250);    // ms minh họa

RestClient http = RestClient.builder()
    .requestFactory(requestFactory)
    .build();
~~~

Cần bổ sung import, TLS, proxy, connection pooling, pool wait timeout và deadline khi triển khai thực tế. `SimpleClientHttpRequestFactory` chỉ minh họa timeout; sản phẩm tải cao có thể cần factory/pooling client khác.

### 6.4. Deadline hết vẫn không thể tự cấp quyền

Khi request timeout hoặc bị Client hủy, RS nên hủy remote call nếu HTTP client hỗ trợ và giải phóng tài nguyên, **không chuyển sang `active:true` hay fake principal**. Nếu chưa có cache tin cậy còn TTL, phải fail closed.

## 7. Retry có giới hạn: không biến outage thành retry storm

### 7.1. Khi nào retry phù hợp?

Introspection theo RFC 7662 là truy vấn trạng thái. Retry sau một số lỗi tạm thời **có thể** hữu ích khi:

- AS contract xác nhận request không có side effect làm mất an toàn.
- Còn **overall request deadline**.
- Có `maxAttempts` nhỏ và được duyệt.
- Có exponential backoff/jitter.
- Mọi attempt chỉ gọi **trusted AS endpoint**.
- Có bounded concurrency và breaker.
- Không có tầng gateway/HTTP client khác cùng retry tạo khuếch đại.

### 7.2. Không retry mọi loại lỗi

| Kết quả | Có nên retry cùng token? | Vì sao? |
|---|---|---|
| HTTP 200, Boolean `active:false` | **Không**. | AS đã trả token state hợp lệ. |
| HTTP 200, `active:true` | **Không**. | Đã có bằng chứng; tiếp policy RS. |
| Wrong audience | **Không**. | Đây là policy deny. |
| Insufficient scope | **Không**. | Cần grant/consent khác. |
| AS HTTP 401/403 caller | Thường **không** với credential cũ. | Secret/registration/policy sai, retry thừa tải. |
| AS HTTP 429 | **Có thể**, nếu phù hợp `Retry-After` và deadline. | AS đang rate limit, retry ngay gây hại. |
| HTTP 502/503/504 | **Có thể** retry tối thiểu. | Có thể lỗi tạm thời. |
| Network timeout | **Có thể** trong ngân sách chặt. | Không biết trạng thái token; tránh storm. |
| JSON malformed | Thường **không**. | Contract sai, ít có khả năng tự lành trong mili-giây. |

### 7.3. Backoff, jitter và khuếch đại

Công thức tham khảo:

\[
t_k = \min(t_{max},\; t_0 \cdot 2^k) + J_k
\]

Trong đó `J_k` là jitter hữu hạn; toàn bộ delay + HTTP calls không vượt deadline.

Nếu có **1.000 requests/giây** cache miss và mỗi request có **2 retry bổ sung**, tải AS tối đa có thể thành **3.000 attempts/giây**. Nếu cả gateway và sidecar cũng retry, tải còn khuếch đại hơn.

Cần một **retry owner**, quan sát attempts-per-request, hạn chế fanout, và chặn queue khi AS quá tải.

### 7.4. Khi hết ngân sách retry

Sai:

~~~text
if retriesExhausted:
    return {active: false}  // Giả mạo kết quả AS.
~~~

Đúng:

~~~text
if retriesExhausted:
    raise AuthorizationDependencyUnavailable
    // Không tạo principal; chỉ dùng cache đã xác minh còn TTL nếu có.
~~~

Trạng thái vẫn là **unverifiable**, không biến thành inactive hay active.

## 8. Circuit breaker, bulkhead và backpressure

### 8.1. Circuit breaker làm gì?

**Circuit breaker** giới hạn những outbound calls mới tới AS khi timeout/5xx tăng cao, tránh giữ nhiều threads. Các trạng thái:

- **Closed:** AS được gọi bình thường.
- **Open:** chặn remote calls; không tạo principal khi thiếu cache hợp lệ.
- **Half-open:** cho số lượng probe nhỏ để xác minh AS đã phục hồi.

~~~mermaid
stateDiagram-v2
    [*] --> Closed
    Closed --> Open: Timeout/5xx tăng vượt ngưỡng
    Open --> HalfOpen: Hết khoảng chờ thăm dò
    HalfOpen --> Closed: Probe thành công và latency ổn
    HalfOpen --> Open: Probe thất bại
~~~

### 8.2. Không tính token inactive là AS failure

| Kết quả | Có nên coi là AS availability failure? |
|---|---|
| HTTP 200 `active:true`, schema đúng | Không. |
| HTTP 200 `active:false`, schema đúng | **Không**; đây là token outcome hợp lệ. |
| Wrong audience, thiếu scope | **Không**; policy deny của RS. |
| HTTP 401 do RS caller secret sai | Lỗi configuration/caller auth, cần alert; quyết định breaker tùy policy. |
| Timeout/5xx | Technical failure. |
| HTTP 200 nhưng schema sai | Contract/dependency failure, không cấp quyền. |

Nếu breaker tính `active:false` là lỗi AS, attacker spam token ngẫu nhiên có thể làm breaker mở gây denial of service. **Phải tách technical failure với valid negative result.**

### 8.3. Bulkhead bảo vệ RS

**Bulkhead** giới hạn số introspection calls đồng thời, để AS outage không chiếm toàn bộ Servlet thread pool hoặc HTTP pool. Khi đầy:

- Không tạo queue vô hạn.
- Fail closed khi không có metadata cache hợp lệ.
- Có thể trả dependency-overloaded theo API contract.
- Không retry trong các tầng khác một cách không kiểm soát.
- Quan sát pending calls, saturation, reject count và latency.

### 8.4. Single-flight và chống stampede

Nếu hàng trăm request đồng thời dùng cùng token, có thể **coalesce** một introspection call đang chạy theo key tin cậy (issuer, caller, token HMAC), tránh hàng trăm calls giống nhau.

Điều kiện:

1. Không lẫn token/caller/issuer/tenant context.
2. Kết quả error không bị cache thành token active/inactive giả.
3. Không giữ shared future quá deadline hoặc quá TTL.
4. Giới hạn concurrency giữa các token khác nhau.
5. Một request bị hủy không vô tình làm toàn bộ callers mất kết quả (tùy implementation).

### 8.5. Khôi phục sau breaker-open

Khi AS phục hồi, không cho toàn bộ backlog nổ vào AS:

1. Cho probe/half-open hạn chế.
2. Tăng concurrency theo từng bước.
3. Theo dõi AS latency, 429, 5xx và HTTP pool saturation.
4. Không replay request đã quá deadline.
5. Giữ fail closed đối với token chưa được xác minh.

**Breaker là công cụ điều khiển tải, không phải công cụ cấp quyền**. Không bao giờ:

~~~java
if (circuitBreaker.isOpen()) {
    return principalWithAllScopes(); // ANTIPATTERN
}
~~~

## 9. Introspection cache: duy trì một phần availability an toàn

Khi AS unavailable, một **positive cache đã được AS xác minh và còn hiệu lực** có thể giúp RS tiếp tục phục vụ một số protected requests. Nhưng cache có **TTL hữu hạn**, đúng ngữ cảnh và được kiểm tra lại policy tại thời điểm dùng.

### 9.1. Những gì có thể được cache

AS từng trả:

~~~json
{
  "active": true,
  "sub": "user-42",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1893492600
}
~~~

RS có thể lưu metadata đã xác minh, cùng `cachedAt` và `expiresAt`. Cache hit **không đồng nghĩa cho phép ngay**: vẫn kiểm tra audience, scope, `exp`, token type, issuer/RS caller context, sender proof nếu có và quyền object/tenant.

**Không mặc định** Spring Security opaque-token mode có positive cache phù hợp production; cần kiểm tra implementation và những tầng AS/gateway/RS đang cache.

### 9.2. TTL không vượt exp

\[
TTL_{effective}=\max(0,\min(TTL_{approved},exp-now))
\]

Nếu AS không trả `exp` (tùy chọn trong RFC 7662), cần TTL **hữu hạn** theo AS contract và threat model; không giữ active vô thời hạn.

### 9.3. Revocation lag minh họa

~~~text
10:00:00  RS introspect Token A: active=true; cache 30 giây.
10:00:05  AS revoke Token A.
10:00:12  RS vẫn có thể dùng metadata cached.
10:00:30  Cache hết hạn, RS cần introspect lại.
10:00:31  Nếu AS đã hồi phục, active=false và RS từ chối.
~~~

Trong mô hình đơn giản, lag do cache có thể gần **25 giây** từ lúc revoke. Nếu AS vẫn down ở 10:00:30, RS **không được kéo dài TTL vô hạn**. Cần đo AS replica lag, multiple RS caches, gateway caches và in-flight requests để có revocation SLO thật.

### 9.4. Tại sao stale-if-error rủi ro?

~~~text
AS down:
    if positiveCacheEntryExists:
        accept(token)  // Kể cả TTL hoặc exp đã qua.
~~~

Đây là **fail open** sau TTL; có thể chấp nhận token đã revoke hoặc expired. Mặc định an toàn: **không dùng stale entry ngoài TTL/exp**.

Nếu tổ chức muốn một grace policy đặc biệt, đó phải là quyết định rủi ro **được phê duyệt rõ** theo độ nhạy endpoint, revoke SLO, bounded grace, audit/kill switch; không phải hành vi mặc định của Spring/RFC. Với thanh toán/quyền cao, fail closed sau TTL thường phù hợp.

### 9.5. Cache key theo đúng caller và issuer

Một cache schema khái niệm:

~~~text
namespace:
    trustedIssuerId
    resourceServerIdentity
    introspectionCallerIdentity
    tenantContext
    tokenTypePolicy
    validationPolicyVersion

cacheKey:
    HMAC_SHA256(cacheSecret, unambiguousEncode(namespace, rawToken))

cacheValue:
    trustedMetadata + expiresAt
~~~

AS có thể trả metadata khác nhau tùy caller; **không chia sẻ mù** cache `orders-rs` cho `payments-rs`. Không ghi raw token trong cache key được log, metrics hoặc traces; HMAC secret phải được bảo vệ.

### 9.6. Negative cache

Nếu AS trả HTTP 200 với `active:false`, có thể cache tạm **negative result** để giảm token guessing load. Nhưng:

- TTL âm có thể khác TTL dương.
- AS replica lag có thể làm token mới bị deny tạm thời.
- **Không cache HTTP 401 caller, timeout, 429 hoặc 5xx** như `active:false`.
- Không coi negative cache của issuer A là trạng thái của issuer B.

### 9.7. Cache không thay authorization nghiệp vụ

Ngay cả khi token còn active và `scope=orders:read`, user có thể bị loại khỏi tenant hoặc đổi quyền sở hữu đơn hàng. Domain service phải kiểm tra **subject, tenant, object, action** hiện hành; không dùng metadata cache để mặc định allow.

## 10. AS high availability và failover tin cậy

Resilience đúng hướng là làm AS và **token state store** có HA, đồng thời giảm dependency an toàn, **không bỏ token validation**.

### 10.1. Các mô hình thường gặp

| Kiến trúc | Có thể chịu lỗi gì? | Rủi ro cần kiểm soát |
|---|---|---|
| Nhiều AS instances sau LB | Một process/node crash. | DB/token store vẫn có thể là SPOF. |
| AS đa availability zone | Một AZ lỗi. | Replication, revoke consistency, DNS/LB. |
| AS đa region | Một region lỗi. | Issuer/state consistency, latency, data residency. |
| Service mesh/proxy tới trusted AS cluster | RS dùng URI ổn định. | TLS/redirects/caller credentials và proxy health. |
| RS positive cache TTL ngắn | Phục vụ một số cache-hit trong outage. | Revocation lag/expiry và metadata stale. |

### 10.2. AS health endpoint không chứng minh introspection khỏe

Một `GET /health` HTTP 200 có thể xảy ra khi AS không đọc được token DB. Cần phân biệt:

- HTTP process liveness.
- Introspection readiness.
- Caller auth hoạt động.
- Token lookup/state store availability.
- RFC 7662 schema và latency.
- Revocation replication lag.

Nếu dùng synthetic introspection probe, hãy dùng **caller/token test được phê duyệt**, không dùng arbitrary production Bearer token và không log credential.

### 10.3. Chỉ failover trong cùng trust boundary

~~~text
Trusted issuer:
    https://auth.example.test

Trusted introspection URI:
    https://auth.example.test/oauth2/introspect

Internal AS cluster:
    instance A / AZ1
    instance B / AZ2
~~~

Khi route từ A sang B, phải bảo đảm cùng token state authority/replication policy, caller credential hợp lệ, audience/scope/expiry semantics nhất quán và revocation không “sống lại” do replica lag. TLS hostname/certificate vẫn phải được xác minh.

### 10.4. Multi-issuer không phải fallback thay host tùy ý

Một opaque token từ issuer A **không tự hợp lệ tại issuer B**. Không thử token lần lượt ở mọi AS chỉ vì A timeout:

~~~text
AS A timeout -> POST token to AS B -> AS C
~~~

Điều đó có thể **làm lộ raw token sang các bên không phải issuer**, tăng latency, token probing và policy confusion. Với multi-issuer, chọn đúng AS từ **server-side registry** dựa trên route/tenant context đã được xác thực. Chuyển issuer thật sự cần token exchange/re-issuance/federation theo hợp đồng riêng.

### 10.5. Checklist failover đa vùng

1. Token store và revoke events đã replicate theo consistency contract.
2. Caller credentials được quản lý/rotate đúng AS và region.
3. Issuer, audience, scope và token type không vô tình thay đổi.
4. TLS/hostname verification và egress allowlist được giữ.
5. Data residency/compliance cho phép vùng dự phòng.
6. Canary RS với token test active, inactive và wrong audience.
7. Theo dõi HTTP 401 caller, 429/5xx, introspection p95/p99 và inactive spikes.
8. Rollback không tự chuyển sang AS staging hoặc host lạ.

## 11. Graceful degradation: phần nào được tiếp tục phục vụ?

Khi AS down, RS có thể có cả public và protected routes. **Không phải mọi request đều cần cùng kiểu credential**, nhưng không được thay đổi ngầm hợp đồng bảo mật của endpoint.

### 11.1. Phân loại route

| Loại request | Xử lý khi AS unavailable | Điều kiện |
|---|---|---|
| Public static/health endpoint | Có thể tiếp tục nếu business service còn hoạt động. | Route thực sự public; không lộ admin/metrics/config. |
| Protected, positive cache còn hạn | Có thể tiếp tục qua token policy và domain authorization. | Cache đã AS xác minh, đúng issuer/caller/aud/exp/TTL. |
| Protected, cache miss | Không có bằng chứng mới. | **Fail closed**, báo dependency failure. |
| Protected, cache đã hết TTL | Không có bằng chứng còn hạn. | **Fail closed**, không dùng stale entry. |
| Token đã được AS trả inactive trước outage | Tiếp tục deny theo negative-cache policy. | Không tự đảo thành active. |
| Admin/privileged actions | Thường cần freshness chặt, có thể không cache. | Chính sách rủi ro và SLO cụ thể. |
| Service-to-service có auth mechanism khác | Tuân thủ policy riêng nếu được thiết kế. | Không fallback từ OAuth sang Basic/API key vô điều kiện. |

### 11.2. Public route không phải “permitAll toàn hệ thống”

Một `/actuator/health` có thể public để báo liveness dù AS down. Nhưng **không mở `/actuator/env`, `/admin/**` hoặc `/api/**`** để tăng availability. Với public endpoint, cần kiểm tra rate limiting, data classification và khả năng bị lạm dụng độc lập.

### 11.3. Read-only không tự động an toàn

Một `GET /api/customers/{id}` chỉ đọc nhưng có thể chứa PII, dữ liệu giao dịch hoặc bí mật thương mại. Không cho qua anonymous hoặc cache stale chỉ vì HTTP GET. Ngược lại, public product catalog có thể phục vụ vì **không cần token**, không phải vì AS outage tạo ngoại lệ.

### 11.4. Requests đang chạy và kiểm tra lại quyền

Một request đã được xác thực và vượt policy trước khi AS down có thể tiếp tục xử lý theo contract của hệ thống. Nhưng request **mới** cùng token sau TTL hết hạn không có thêm quyền từ đó.

Tại thời điểm commit giao dịch nhạy cảm, domain layer có thể phải thực thi quyền/transaction state lần cuối. **OAuth introspection không tự thay thế idempotency và business authorization.**

## 12. Client behavior: tránh refresh/login storm

### 12.1. Client không sửa outage bằng refresh vô hạn

Một API có thể phản hồi:

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/json
Cache-Control: no-store

{"error":"authorization_dependency_unavailable"}
~~~

Client nên hiểu đây là **lỗi phụ thuộc của RS**, không tự kết luận access token bị revoke. Nếu Client liên tục gọi AS để refresh/login trong khi AS đang lỗi, sự cố có thể nghiêm trọng hơn.

### 12.2. Phân biệt hướng xử lý theo lỗi

| HTTP status và ý nghĩa | Client nên xem xét |
|---|---|
| 401 thiếu Bearer | Xin token/authorization theo OAuth flow nếu chưa có. |
| 401 `invalid_token` thực sự | Có thể refresh/xin token mới nếu grant cho phép; giới hạn số lần. |
| 401 wrong audience | Xin token đúng resource/audience, không nới RS. |
| 403 `insufficient_scope` | Cần grant/scope/consent khác, không refresh cùng quyền vô hạn. |
| 503 AS unavailable | Backoff/jitter và deadline; không relogin storm. |
| 429 rate limit | Tôn trọng Retry-After và giới hạn concurrency. |

### 12.3. Không bịa `Retry-After`

Nếu RS trả `Retry-After`, giá trị phải xuất phát từ **chính sách retry/backoff có căn cứ**. Không dự báo AS sẽ hồi phục sau 5 giây nếu chưa có cơ chế/contract chứng minh điều đó.

### 12.4. Retry các thao tác có side effect

Dù token hợp lệ, `POST /payments/refund` có thể đã commit trước khi HTTP response bị mất. Client retry nhiều lần có thể gây double refund. **Idempotency key, transaction state và business deduplication** là yêu cầu riêng; token introspection không tự chặn thao tác lặp.

## 13. Triển khai Spring Security: giữ ranh giới giữa invalid và unavailable

### 13.1. Cấu hình Resource Server opaque token

Spring Boot Servlet API có thể dùng:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-oauth2-resource-server</artifactId>
</dependency>
~~~

Cấu hình kết nối AS:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: orders-rs
          client-secret: ${OAUTH_RS_INTROSPECTION_SECRET}
~~~

**Introspection caller credential** thuộc về RS và dùng khi gọi AS, không phải secret của frontend. Lưu secret trong secret manager/runtime injection, không in ra logs hoặc Actuator.

### 13.2. SecurityFilterChain minh họa

~~~java
package example.orders.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class OrdersResourceServerSecurity {
    @Bean
    SecurityFilterChain api(HttpSecurity http) throws Exception {
        http
            .sessionManagement(session ->
                session.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .httpBasic(AbstractHttpConfigurer::disable)
            .formLogin(AbstractHttpConfigurer::disable)
            .csrf(csrf -> csrf.disable())  // Chỉ API thuần Bearer
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/actuator/health").permitAll()
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .requestMatchers(HttpMethod.POST, "/api/orders/*/cancel")
                    .hasAuthority("SCOPE_orders:cancel")
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth2 ->
                oauth2.opaqueToken(Customizer.withDefaults()));
        return http.build();
    }
}
~~~

**Lưu ý:** `csrf.disable()` chỉ phù hợp API không dựa credential mà browser tự gửi (như cookie/session). Với BFF/hybrid API phải xem xét CSRF riêng. SecurityFilterChain dùng Basic và `authenticated()` ở một route khác có thể tạo bypass nếu matcher/order sai.

### 13.3. Interface OpaqueTokenIntrospector

Trong Servlet Spring Security:

~~~java
// Contract ở mức khái niệm:
interface OpaqueTokenIntrospector {
    OAuth2AuthenticatedPrincipal introspect(String token);
}
~~~

Một implementation chuẩn có thể là `NimbusOpaqueTokenIntrospector` hoặc implementation Spring khác tùy version. Nó gọi AS, kiểm tra token và trả principal hoặc exception.

Khi AS down, **không bao bọc mọi exception thành `BadOpaqueTokenException` với lý do “revoked”** nếu thực chất đây là timeout/caller authentication failure.

### 13.4. Tách technical outcome khỏi token outcome (pseudocode)

~~~text
function introspectWithResilience(token, context):
    assert token is syntactically accepted Bearer credential
    key = secureCacheKey(trustedIssuer, rsCaller, tenant, token)

    cached = positiveCache.get(key)
    if cached != null AND cached.isFresh(now):
        return validateAllTokenPolicies(cached, context)

    if circuitBreaker.isOpen() OR bulkhead.isSaturated():
        raise AuthorizationDependencyUnavailable

    try:
        response = boundedHttpPostToTrustedAS(
            token, rsCallerCredentials,
            deadline, retryBudget)
    catch AS_HTTP_401_CALLER or TLS_ERROR or TIMEOUT or AS_HTTP_5XX:
        recordDependencyFailureWithoutCredentials()
        raise AuthorizationDependencyUnavailable

    if response.schemaInvalid:
        raise AuthorizationDependencyUnavailable

    if response.active === false:
        optionallyCacheNegativeUnderPolicy()
        raise InvalidAccessToken

    if response.active !== true:
        raise AuthorizationDependencyUnavailable

    trustedMetadata = validateAudienceIssuerTimeTokenType(response)
    positiveCache.put(key, trustedMetadata,
        ttl=min(approvedTTL, remainingTokenLifetimeIfKnown))

    return validateAllTokenPolicies(trustedMetadata, context)
~~~

Đây là **mã giả kiến trúc**, không phải API Spring Security có sẵn. `validateAllTokenPolicies` vẫn cần route scopes và domain object authorization; không trả principal có toàn quyền.

### 13.5. Decorator dùng cache phải giữ exception semantics

Một cấu trúc được khuyến nghị:

~~~text
BearerTokenAuthenticationFilter
     |
     v
CachingAndResilienceIntrospector
     |-- cache hit còn hạn -> kiểm tra metadata
     |
     +-- cache miss -> circuit/bulkhead
                         |
                         v
                  Delegate OpaqueTokenIntrospector
                         |
                         v
                  Trusted AS introspection RFC 7662
~~~

Với dữ liệu AS đáng tin, có thể dùng decorator để kiểm tra audience/TTL. Với lỗi hạ tầng, cần xác định **đúng loại exception** từ delegate/HTTP client theo version trước khi áp dụng retry/circuit policy.

### 13.6. HTTP 503 cần exception mapping thật

Một custom exception `AuthorizationDependencyUnavailable` từ introspector có thể được Spring coi là lỗi authentication hoặc lỗi unhandled tùy version/configuration. Không chỉ viết class exception rồi **giả định** framework sẽ trả 503.

Nếu API contract muốn 503:

1. Phân loại lỗi từ AS/HTTP client ngay tại introspector.
2. Bảo đảm authentication **không** được thiết lập khi lỗi.
3. Ánh xạ dependency exception qua filter/entry point/handler đúng vị trí.
4. Test response thực cho timeout, AS 401 caller, 429/5xx và malformed JSON.
5. Không lộ raw token, client secret, AS body trong exception message.
6. Giữ 401 invalid_token cho token thực sự inactive và 403 insufficient_scope cho quyền thiếu.

### 13.7. Spring WebFlux cần nhánh riêng

Nếu dự án dùng WebFlux, chọn `ReactiveOpaqueTokenIntrospector` và HTTP non-blocking theo Spring Security version. **Không đưa RestClient blocking lên Reactor event loop** để gọi AS nhiều request đồng thời. Timeouts, circuit/bulkhead, cache và fail-closed semantics vẫn áp dụng, nhưng implementation reactive khác.


## 14. Kiểm thử resilient introspection theo từng lớp

Một suite test bảo mật cần chứng minh không chỉ **API không sập**, mà quan trọng hơn: **không token nào được chấp nhận thiếu bằng chứng hợp lệ** khi AS lỗi.

### 14.1. Bốn lớp kiểm thử

| Lớp test | Cần chứng minh | Chưa tự chứng minh |
|---|---|---|
| **Unit policy/cache** | TTL/exp, issuer/caller namespace, audience/scope và fail closed. | Network/TLS và filter chain thực tế. |
| **HTTP-client integration với AS stub** | POST RFC 7662, Basic caller credential, timeout/429/5xx, retry count. | Domain object authorization production. |
| **Spring Security filter-chain integration** | Bearer extraction, introspector bean, HTTP 401/403/503 và route policy. | Khả năng AS thật đa region đồng bộ. |
| **Chaos/failure-injection staging** | Network partition, AS slow/down, thread/pool limits, SLO và recovery. | Không thay kiểm thử logic bảo mật từng trường hợp. |

### 14.2. AS stub nên có những response nào?

**Active token:**

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": true,
  "scope": "orders:read",
  "aud": ["orders-api"],
  "sub": "user-test",
  "exp": 1893492600
}
~~~

**Inactive token:**

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
~~~

**Caller authentication error:**

~~~http
HTTP/1.1 401 Unauthorized
Content-Type: application/json

{"error":"invalid_client"}
~~~

**AS unavailable:**

~~~http
HTTP/1.1 503 Service Unavailable
Retry-After: 2
Content-Type: application/json

{"error":"temporarily_unavailable"}
~~~

`exp` trong test nên sinh theo **Clock cố định hoặc thời gian tương đối của test** để tránh timestamp ví dụ trở thành expired. AS stub dùng token và RS caller credentials **giả**; không copy production tokens.

### 14.3. Kiểm thử 401 caller khác inactive token

Hai đường riêng:

~~~mermaid
sequenceDiagram
    autonumber
    participant T as Integration Test
    participant RS as Spring Resource Server
    participant AS as AS Stub

    T->>RS: GET /api/orders/123 + Bearer tokenA
    RS->>AS: POST /introspect, đúng RS credential
    AS-->>RS: HTTP 200, active=false
    RS-->>T: 401 invalid_token

    T->>RS: GET /api/orders/123 + Bearer tokenB
    RS->>AS: POST /introspect, RS credential stale
    AS-->>RS: HTTP 401 invalid_client
    RS-->>T: Fail closed, dependency failure (ví dụ 503)
~~~

Không assert `invalid_token` cho trường hợp AS HTTP 401 caller nếu mục tiêu sản phẩm là phân biệt lỗi; handler framework phải được cấu hình và thử thật.

### 14.4. Kiểm thử timeout và deadline

Một AS stub có thể giữ HTTP response chậm hơn timeout:

~~~text
Given:
    RS connect/read deadline bị giới hạn.
    AS stub delay vượt deadline.
    Cache miss hoặc cache đã hết TTL.

When:
    Client gửi Bearer token đến protected API.

Then:
    Không có principal hợp lệ mới.
    Không gọi domain service.
    API phản hồi lỗi an toàn trong ngân sách.
    Không tạo retry vô hạn hoặc giữ tất cả RS threads.
~~~

Đo **số lần AS stub bị gọi**, latency của request và số retry. Không chỉ assert HTTP status.

### 14.5. Kiểm thử breaker không tính inactive làm lỗi

~~~text
Repeat N lần:
    AS trả HTTP 200, active=false.

Expected:
    N tokens bị từ chối.
    Breaker không mở chỉ vì các valid negative responses.
~~~

Sau đó mô phỏng AS 503/timeout vượt threshold đã cấu hình:

~~~text
Expected:
    Breaker mở.
    Cache miss bị fail closed mà không bắn thêm HTTP calls.
    Half-open chỉ cho số probes đã giới hạn.
~~~

### 14.6. Kiểm thử cache và revocation lag

Dùng `Clock.fixed` hoặc fake clock:

1. AS trả active:true có aud/scope đúng, `exp` trong tương lai.
2. RS cache metadata với TTL cấu hình.
3. AS đổi token thành active:false (simulate revoke).
4. Trước TTL, kiểm tra behavior theo **approved revocation SLO**.
5. Sau TTL, RS phải hỏi lại AS hoặc fail closed nếu AS down.
6. Sau `exp`, RS từ chối dù cached `active:true`.
7. Đổi issuer/caller/audience context và test không reuse entry cũ.

**Không chỉ kiểm tra rằng cache giảm HTTP calls**; phải đo cả security freshness.

### 14.7. Test MockMvc `opaqueToken()` có giới hạn

Helper của Spring Security Test:

~~~java
mvc.perform(get("/api/orders/123")
        .with(opaqueToken().authorities(
            new SimpleGrantedAuthority("SCOPE_orders:read"))));
~~~

có thể tạo Authentication giả để kiểm thử authorization policy. Nó **không chứng minh AS stub được gọi, timeout thực thi, breaker mở hay cache hoạt động**. Test resilient introspection cần **Bearer header đi qua filter chain thật** và custom/standard introspector được wiring chính xác.

## 15. Ma trận kiểm thử outage và resilience

Ma trận này dùng để kiểm thử theo threat model. Những mã phản hồi ghi ở đây là **hành vi mong muốn theo hợp đồng ứng dụng**, không mặc định framework trả đúng mà không có cấu hình.

| ID | Tình huống | Kết quả kỳ vọng |
|---|---|---|
| **F01** | AS HTTP 200, Boolean active:true, aud/scope đúng. | Tiếp tục route/domain authorization. |
| **F02** | AS HTTP 200, active:false. | Từ chối token; không retry như lỗi mạng. |
| **F03** | AS HTTP 200, active:"true". | Reject malformed schema. |
| **F04** | AS HTTP 200 thiếu active. | Reject malformed schema. |
| **F05** | AS HTTP 200 trả HTML/login page. | Không tạo principal, báo endpoint/schema error. |
| **F06** | AS HTTP 401 do RS secret cũ. | Fail closed, phân loại caller auth failure. |
| **F07** | AS HTTP 403 do RS caller không có quyền. | Fail closed, cảnh báo AS caller registration/policy. |
| **F08** | AS HTTP 429 rate limited. | Tôn trọng retry budget/Retry-After, không storm. |
| **F09** | AS HTTP 500. | Dependency error; không cấp quyền cache miss. |
| **F10** | AS HTTP 502/503/504. | Bounded retry/circuit; fail closed. |
| **F11** | DNS không resolve AS. | Hết deadline, fail closed. |
| **F12** | TCP connect refused. | Không infinite retry, fail closed. |
| **F13** | TCP connect timeout. | Tài nguyên RS được giải phóng, fail closed. |
| **F14** | Read timeout khi AS treo. | Có deadline, fail closed. |
| **F15** | TLS cert sai hostname. | Không bypass TLS, fail closed. |
| **F16** | TLS trust chain sai. | Không fallback HTTP plaintext. |
| **F17** | AS redirect cross-host. | Không gửi token/RS credential tới host lạ. |
| **F18** | Introspection URI là token endpoint. | Không parse token-grant error thành active. |
| **F19** | AS outage, cache miss. | Không cấp principal, dependency failure. |
| **F20** | AS outage, positive cache còn TTL và đúng context. | Chỉ có thể qua policy/exp/scope/object checks. |
| **F21** | AS outage, cache entry đã hết TTL. | Fail closed, không stale-if-error mặc định. |
| **F22** | AS outage, cache vượt exp. | Reject expired token. |
| **F23** | AS revoke 5 giây sau cache active TTL 30 giây. | Đo revocation lag và chặn sau TTL/invalidation. |
| **F24** | AS revoke token, RS cache có event invalidation. | Đánh giá invalidate đúng mọi RS instances. |
| **F25** | Cache issuer A được dùng ở issuer B. | Ngăn cross-issuer reuse. |
| **F26** | Cache orders-rs được dùng cho payments-rs. | Ngăn cross-caller metadata confusion. |
| **F27** | Wrong audience dù active:true. | Từ chối token, không retry AS. |
| **F28** | Scope thiếu dù active:true. | 403 insufficient_scope, không tính breaker failure. |
| **F29** | Scope đủ, object khác tenant. | Domain policy deny 403/404. |
| **F30** | Token DPoP-bound không có proof. | Reject sender binding, không downgrade Bearer. |
| **F31** | mTLS-bound token dùng sai cert. | Reject binding. |
| **F32** | Breaker tính active:false là lỗi. | Test phát hiện/sửa: valid denial không mở breaker. |
| **F33** | Breaker open, không cache còn hạn. | Fail closed, không permitAll. |
| **F34** | Half-open sau AS phục hồi. | Probe giới hạn, tránh stampede. |
| **F35** | Bulkhead đầy. | Bounded wait/reject, không queue vô hạn. |
| **F36** | RS 1000 req/s, retry thêm 2 attempts. | Tải max 3000 calls/s được đo và giới hạn. |
| **F37** | Gateway và RS cùng retry nhiều lần. | Chỉ một retry owner hoặc budget liên tầng. |
| **F38** | Client refresh liên tục khi API 503. | Client backoff/limit, không refresh storm. |
| **F39** | RS đổi `BadOpaqueTokenException` cho mọi timeout. | Test error classification fail; sửa dependency path. |
| **F40** | Exception mapping ném 500 ngoài dự kiến. | Bổ sung handler phù hợp, vẫn fail closed. |
| **F41** | Public health route khi AS down. | Health policy hoạt động không mở protected API. |
| **F42** | Admin route bị mở permitAll để xử lý outage. | Security regression test chặn. |
| **F43** | Read-only API có PII nhưng bị bỏ auth. | Security regression test chặn. |
| **F44** | AS token store DB down nhưng /health trả 200. | Introspection readiness/latency phát hiện sự cố. |
| **F45** | Một AS node down, LB chuyển node khác. | Caller/issuer/state đúng, không chấp nhận token revoked sai. |
| **F46** | AS failover sang replica quá cũ. | Revocation consistency test phát hiện. |
| **F47** | AS region mới thiếu RS caller registration. | Fail closed, alert caller 401. |
| **F48** | AS A down, app thử token tại issuer B tùy ý. | Security test chặn token exfiltration. |
| **F49** | Endpoint dự phòng dùng HTTP plaintext. | Không gửi token, fail closed. |
| **F50** | Callback request chứa `X-Introspection-URL`. | Không sử dụng arbitrary URI. |
| **F51** | Logs ghi raw Bearer token. | Redaction test/incident process. |
| **F52** | HTTP client log Basic RS caller credential. | Redaction test/secret rotation nếu lộ. |
| **F53** | Cache key hiển thị raw token. | Không cho phép key/metric label lộ credential. |
| **F54** | AS response metadata có PII và bị ghi toàn bộ. | Minimize/redact, đúng retention. |
| **F55** | App vừa khôi phục, 100k requests backlog đổ vào AS. | Backpressure và gradual recovery. |
| **F56** | App cache `active:false` quá lâu sau AS replica lag. | Negative TTL được giới hạn, đo false denials. |
| **F57** | Retry introspection sau active:false. | Không retry, không tăng tải AS. |
| **F58** | HTTP 401 caller vì secret rotation chỉ ở một pod. | So secret versions, canary/rollout, không bắt Client relogin. |
| **F59** | Endpoint đúng issuer nhưng wrong audience. | Reject bằng audience policy. |
| **F60** | Spring WebFlux dùng blocking RestClient trên event loop. | Kiến trúc test phát hiện; dùng reactive stack. |

### 15.1. Tiêu chí nghiệm thu bảo mật

Một resilient implementation đạt yêu cầu khi:

- Không một request nào được cấp quyền khi **không có trusted token evidence còn hạn**.
- Technical outage và token inactive được **phân loại đúng**.
- Cache không vượt **TTL/exp** và không lẫn issuer/RS caller.
- AS retries bị giới hạn, breaker/bulkhead không tạo fail-open.
- HTTP response/metrics cho phép Client và SRE chẩn đoán mà không lộ secrets.
- Policy scope, audience, object/tenant, token binding vẫn được thực thi.

### 15.2. Đừng chỉ assert HTTP status

Khi test AS down, cần đo thêm:

- **Số AS calls** cho một request; retry count thực tế.
- **Thời gian request** và timeout deadline.
- **Số pending connections/threads**.
- **Circuit transitions** (closed/open/half-open).
- **Domain service không được gọi** nếu authentication không có evidence.
- Cache hit/miss, `expiresAt`, revocation propagation.
- Logs/traces không có raw token, caller secret hoặc full introspection body.


## 16. Case study A: AS down đột ngột, RS có positive cache ngắn

### 16.1. Bối cảnh

Một `orders-api` dùng opaque access token, kiểm tra scope `orders:read` và audience `orders-api` qua introspection.

**Giả định của case study** (không phải recommendation cho mọi hệ thống):

| Tham số | Giá trị giả lập |
|---|---|
| AS introspection URI | `https://auth.example.test/oauth2/introspect` |
| Caller ID của RS | `orders-rs` |
| Positive cache TTL | 20 giây (không vượt `exp`). |
| Connect timeout | 100 ms. |
| Read timeout | 200 ms. |
| Max retry | 1 lần bổ sung, nếu còn deadline và lỗi phù hợp. |
| Circuit breaker | Mở khi technical failures vượt threshold đã phê duyệt. |
| Endpoint | `GET /api/orders/{id}` với `SCOPE_orders:read`. |

### 16.2. Timeline

~~~text
14:00:00  User A trình Token A.
          RS cache miss, AS active=true, aud=orders-api,
          scope=orders:read; RS cache metadata 20s.

14:00:04  AS token store mất kết nối, introspection bắt đầu timeout.

14:00:06  User A gửi request mới, cache A vẫn còn TTL:
          RS kiểm tra aud/scope/exp/object -> có thể phục vụ.

14:00:07  User B trình Token B chưa từng được kiểm tra:
          cache miss, HTTP AS timeout -> không tạo principal.
          RS fail closed; ví dụ trả 503.

14:00:20  Cache A hết TTL:
          Token A không còn bằng chứng hiệu lực trong chính sách cache.
          Request mới của User A cũng fail closed nếu AS vẫn down.

14:00:30  AS phục hồi, breaker half-open cho probes.
          Sau response đáng tin, cache miss được xử lý lại.
~~~

### 16.3. Điều gì được phép và điều gì không?

- **Được phép:** Sử dụng positive cache A **trong TTL**, chỉ khi đúng audience, scope, token expiry và object policy.
- **Không được:** Trả 200 cho Token B chưa hề được xác minh.
- **Không được:** Kéo dài cache A vô thời hạn sau 14:00:20.
- **Không được:** Bỏ route scope/tenant check với lý do “AS đang lỗi”.
- **Được phép:** Public health endpoint tiếp tục hoạt động theo policy riêng.

### 16.4. Điều cần quan sát

- Tỷ lệ AS timeout/circuit-open.
- Cache hit ratio trong 20 giây đầu outage, sau đó dependency errors tăng.
- API 401 invalid_token **không bị tăng giả** do AS timeout bị gộp.
- API p95/p99 và sự bão hòa HTTP pool/Servlet threads.
- Lượng tokens mới không xác minh được; Client retry/backoff.
- Revocation SLO được phê duyệt có chịu được TTL 20 giây không?

### 16.5. Bài học

**Cache giúp thu hẹp tác động của outage có thời hạn, không làm RS độc lập hoàn toàn với AS.** Nó là một quyết định security freshness, không phải cờ mở quyền khi dependency down.

## 17. Case study B: AS HTTP 401 sau khi rotate introspection credential

### 17.1. Bối cảnh

AS vừa thay caller credential của `orders-rs` từ version cũ sang mới. Một số RS pods chưa nạp secret mới nên gửi:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <STALE_ORDERS_RS_SECRET>
Content-Type: application/x-www-form-urlencoded

token=<OPAQUE_TOKEN>
~~~

AS phản hồi:

~~~http
HTTP/1.1 401 Unauthorized
Content-Type: application/json

{"error":"invalid_client"}
~~~

### 17.2. Sai lầm thường gặp

RS biến mọi HTTP 401 của AS thành:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="invalid_token"
~~~

Client thấy `invalid_token` và liên tục refresh/login, dù nhiều access tokens vẫn active. AS nhận cả traffic introspection lỗi credential lẫn traffic token refresh, làm tăng outage.

### 17.3. Xử lý đúng

1. Phân loại AS HTTP 401 là **RS caller authentication failure**.
2. Không tự suy token Client đã revoke.
3. Giữ fail closed khi chưa có cached evidence còn hiệu lực.
4. Kiểm tra registration, Basic/mTLS/private_key_jwt method theo contract.
5. So secret version ở mọi RS pods/regions; không log secret value.
6. Canery một pod dùng credential mới với token test active/inactive.
7. Rolling rollout và theo dõi AS caller 401 giảm.
8. Vô hiệu credential cũ theo rotation plan/incident policy.
9. Kiểm tra Client refresh storm có dừng sau khi error classification đúng.
10. Bổ sung test AS 401 caller riêng với test `active:false`.

### 17.4. Bài học

**Lỗi của introspection caller khác lỗi token của Client.** Phân loại đúng giúp khôi phục hệ thống nhanh và tránh làm Client tạo thêm tải vào AS.

## 18. Case study C: failover sang AS replica chưa đồng bộ revoke

### 18.1. Bối cảnh

AS chính A quản lý token state, replica B đọc từ datastore có thể trễ. User bị vô hiệu hóa token trên A:

~~~text
15:00:00   AS A revoke Token R.
15:00:02   Load balancer chuyển introspection sang AS B.
15:00:02   AS B chưa thấy revocation event.
15:00:03   B có thể vẫn trả active=true nếu replica lag chưa được kiểm soát.
~~~

Đây là rủi ro **consistency**, không chỉ availability. Chuyển endpoint thành công về mặt TCP/TLS nhưng **state cũ** có thể làm tăng cửa sổ replay.

### 18.2. Biện pháp

- Thiết kế read-after-revoke consistency phù hợp security SLO.
- Không chỉ kiểm tra process liveness khi chọn AS node.
- Có cơ chế invalidation, token state authoritative lookup hoặc cơ chế replication đạt yêu cầu.
- Đo latency từ revoke commit đến mọi AS replicas/RS caches từ chối token.
- Quản lý failover TTL/region routing, không bỏ issuer/audience checks.
- Nếu không có bằng chứng freshness, cân nhắc fail closed thay vì dùng replica quá cũ cho API nhạy cảm.

### 18.3. Test cần có

1. Tạo token test active, xác minh qua A và B.
2. Revoke token tại A theo transaction semantics.
3. Mô phỏng network partition/lag tới B.
4. Chuyển AS traffic sang B.
5. Đo cửa sổ B/RS có thể trả active=true và đối chiếu SLO.
6. Khôi phục replication, xác minh tất cả RS instances từ chối.
7. Chặn “revive” token qua cache hoặc fallback logic.

**Đạt 100% health-check 200 không chứng minh hệ thống xử lý revoke nhất quán**; cần kiểm thử chính token state.

## 19. Monitoring, alerting và ownership khi AS outage

### 19.1. Những metrics nên có

| Metric gợi ý | Tại sao cần |
|---|---|
| `introspection_requests_total` | Xem tải và sự tăng đột ngột. |
| `introspection_latency_seconds` p50/p95/p99 | Phát hiện AS chậm trước khi timeout hàng loạt. |
| `introspection_active_total` | Quan sát active outcomes, không làm metric label bằng raw token. |
| `introspection_inactive_total` | Phân biệt token inactive với dependency errors. |
| `introspection_unverifiable_total` | Đo các trường hợp không xác minh được. |
| `as_caller_auth_failures_total` | Phát hiện rotation/registration lỗi. |
| `introspection_http_429_5xx_total` | AS rate limit/outage. |
| `introspection_timeout_total` | Network/AS latency failure. |
| `introspection_retries_per_request` | Đo retry amplification. |
| `introspection_circuit_open_total` | Breaker đang bảo vệ RS/AS. |
| `introspection_bulkhead_rejections_total` | Bounded concurrency đang saturation. |
| `introspection_cache_hit_ratio` | Biết cache giúp được bao nhiêu request. |
| `introspection_cache_age_seconds` | Theo dõi freshness. |
| `revocation_propagation_seconds` | Đo an toàn của revoke trong cache/failover. |
| `wrong_audience_rejections_total` | Kiểm tra ranh giới tài nguyên. |
| `insufficient_scope_rejections_total` | Phân biệt lỗi quyền với AS outage. |
| `api_auth_dependency_503_total` | Đo client-visible AS outage khi hợp đồng dùng 503. |

Tên metrics là gợi ý, không phải chuẩn RFC/Spring bắt buộc. Dùng labels **low-cardinality** như environment, RS, AS cluster ID được phê duyệt, outcome class, HTTP status, region. Không đưa `access_token`, `client_secret`, email, sub hoặc tenant ID nhạy cảm vào labels.

### 19.2. Alerts gắn hành động

| Alert | Khả năng diễn giải | Owner ban đầu |
|---|---|---|
| Introspection p99 vượt SLO | AS chậm, pool queue, network latency. | AS/SRE + RS team. |
| Timeout + circuit-open spike | Dependency outage, một region bị partition. | SRE/Identity. |
| AS caller HTTP 401 sau deploy | Secret rotation/config drift. | Identity + RS owners. |
| API 503 dependency tăng | Cache miss khi AS down, fail-closed behavior. | API + SRE. |
| Revocation lag vượt SLO | AS replica/cache invalidation lỗi. | Identity/Security + API. |
| Wrong-audience accept in test/production | Security regression. | Security incident response. |
| Raw token/RS secret trong logs | Credential leakage. | Security Operations. |
| Breaker mở vì active:false | Classifier lỗi, có thể bị token guessing DoS. | RS engineering + SRE. |

### 19.3. Mô hình ownership

**Identity/AS team** sở hữu cấp/revoke token, introspection endpoint, caller registrations, state store, replication và AS SLO.

**Resource Server team** sở hữu Bearer filter, audience/scope/object policies, timeout/retry/breaker, cache namespace/TTL và HTTP error mapping.

**SRE/Platform** sở hữu AS/LB/DNS/TLS availability, region failover, resource pressure, tracing/alerting.

**Security Operations** phối hợp khi có credential leakage, token replay, wrong audience acceptance hoặc revoke không đạt yêu cầu.

Ownership phải gắn với runbook và escalation path, không đẩy mọi HTTP 401 cho Client support.

### 19.4. Logging an toàn

Một log sự kiện hợp lý:

~~~json
{
  "event": "oauth2_introspection_dependency",
  "resource_server": "orders-api",
  "as_cluster": "auth-production",
  "outcome": "unverifiable",
  "reason_class": "read_timeout",
  "http_status": null,
  "latency_bucket": "100-250ms",
  "cache_status": "miss",
  "circuit_state": "open"
}
~~~

Không log raw Bearer token, Basic RS caller Authorization, form body `token=...` hoặc toàn bộ introspection principal/response. Lưu một trace ID có quyền truy cập phù hợp thay vì credential.

### 19.5. SLO mẫu để thảo luận

Những câu hỏi cần trả lời trước khi chọn ngưỡng:

- Phần trăm request introspection bắt buộc trả trong deadline?
- Tối đa bao nhiêu phần trăm request bị fail closed khi AS outage theo load profile?
- Mỗi RS được phép bao nhiêu concurrent AS calls?
- Cache TTL có đáp ứng revocation SLO và API sensitivity không?
- AS replica consistency và failover thời gian bao nhiêu?
- Client có backoff tránh refresh/login storm không?

**Không thể chọn mọi TTL/timeout/breaker threshold chỉ từ thông số mặc định của một thư viện**. Phải dựa vào latency thực, threat model, business criticality và failover architecture.


## 20. Incident runbook: xử lý AS down mà không giảm mức bảo mật

### 20.1. Những câu hỏi đầu tiên

Khi tỷ lệ lỗi API tăng, cần trả lời nhanh:

1. **AS có thật sự unreachable**, hay HTTP 200 `active:false` tăng do token issuance/revoke?
2. Outage ảnh hưởng **mọi RS** hay một region/AZ/instance?
3. AS process down hay **token store/DB**, TLS, DNS, gateway hoặc HTTP pool lỗi?
4. AS trả **401/403 cho RS caller** sau rotation, hay trả 429/5xx?
5. Cache còn TTL cho bao nhiêu requests? Positive cache có vượt exp không?
6. Breaker/bulkhead có mở do **technical failures**, hay phân loại sai `active:false`?
7. RS đang trả 503 theo contract, hay 401 khiến Client refresh/login storm?
8. Có dấu hiệu endpoint URI/credential bị đổi sang host không đáng tin không?

### 20.2. Quy trình 15 bước

1. **Khoanh vùng thời gian:** thời điểm bắt đầu, deployment/config/secret rotation gần nhất.
2. **Xác định phạm vi:** AS issuer, Resource Servers, regions/AZs, tenants, API routes.
3. **Giữ hệ thống fail closed:** xác nhận không có `permitAll`, default principal hay ignore exception.
4. **Đọc metrics đã redact:** HTTP 401 caller, 429/5xx, connect/read timeout, circuit state, cache hit/miss.
5. **Xác nhận introspection URI:** host/path từ registry AS, không nhầm issuer root/token/revoke/JWKS endpoint.
6. **Kiểm tra kênh:** DNS, network, proxy/mesh, TLS cert/hostname, redirect policy và egress.
7. **Kiểm tra AS readiness thực:** token state store, replicas, caller auth, RFC 7662 response/schema.
8. **Kiểm tra RS secret/registration:** client_secret_basic/mTLS/private_key_jwt theo AS contract, secret versions giữa pods.
9. **Phân loại evidence:** `active:false` vs AS unavailable; không gộp vào invalid_token.
10. **Kiểm tra timeout/retry:** overall deadlines, retry attempts, amplification, queue/pool saturation.
11. **Kiểm tra cache:** TTL, exp, caller/issuer namespace, invalidation và revocation lag.
12. **Khôi phục AS HA:** chuyển trong trusted cluster, kiểm tra consistency/revoke state, không dùng issuer khác tùy tiện.
13. **Canary RS:** test active token đúng aud/scope, inactive token, wrong audience và AS outage path bằng token test.
14. **Rollout có kiểm soát:** tăng traffic theo bước, monitor AS p95/p99, 401 caller/5xx, breaker half-open.
15. **Hậu kiểm:** incident timeline, credential exposure, error contract, tests, SLO, owner và các action items.

### 20.3. Bảng khắc phục theo triệu chứng

| Triệu chứng | Khả năng | Hành động an toàn |
|---|---|---|
| AS HTTP 401 hàng loạt sau secret rotation | RS caller credentials cũ. | Phân phối đúng secret, canary/rollout; không yêu cầu Client relogin hàng loạt. |
| Chỉ một AZ/region không gọi AS được | Network partition, DNS, firewall/egress. | So đường mạng và policy, dùng trusted HA nếu có. |
| AS health 200 nhưng introspection 503 | Token DB/replica lỗi. | Khôi phục token state store; không chỉ restart web tier. |
| RS threads/pool bị chiếm hết | Timeout không giới hạn, retry storm. | Bounded timeout, breaker/bulkhead, giảm retry. |
| AS trả nhiều `active:false` mới | Token issuance/revoke, nhầm issuer/tenant, replica lag. | Điều tra trạng thái thực; không coi là AS 5xx. |
| 401 invalid_token tăng cùng AS timeout | Error mapping gộp dependency vào invalid. | Giữ reason classes, sửa entry point/handler và Client retry policy. |
| Token revoked vẫn được nhận | Positive cache/replica lag, policy stale. | Đo propagation SLO; invalidation/TTL/consistency. |
| Cache đã hết nhưng API vẫn trả 200 | Cache stale-if-error/fail open. | Chặn behavior, đánh giá security incident. |
| Wrong-audience token được chấp nhận | Audience validation hoặc cache namespace sai. | Từ chối, security escalation, regression tests. |
| Raw token/Basic caller credential vào APM | HTTP debug/interceptor hoặc proxy capture. | Chặn capture, đánh giá revoke/rotate, audit bản sao. |
| AS phục hồi rồi down lại ngay | Backlog/retry storm, LB health quá nhạy. | Half-open probes, backpressure, capacity coordination. |
| AS replica mới “làm sống lại” token revoked | Replication consistency yếu. | Dừng traffic tới replica stale nếu cần, sửa state propagation. |

### 20.4. Nếu nghi đã gửi credential sang AS host lạ

Đây có thể là **credential exfiltration**, không chỉ availability incident:

- Dừng đường gửi raw access token và caller secret tới host sai.
- Xác định config change, hostname/DNS redirect, HTTP client/proxy settings và thời gian phơi nhiễm.
- Đánh giá loại credential đã bị gửi: access token, RS Basic secret, mTLS/private_key_jwt assertion.
- Rotate/revoke RS caller credential khi có nguy cơ lộ.
- Đánh giá những access tokens còn active và revoke theo incident policy.
- Kiểm tra telemetry/APM, service mesh, HTTP proxy, queues, backups có bản sao.
- Điều tra replay ở đúng audience trong cửa sổ token còn hiệu lực.
- Giữ evidence qua trace/correlation ID có quyền; **không dán raw token vào ticket/chat**.
- Khôi phục URI tin cậy bằng change control, canary và kiểm thử security.

### 20.5. Điều gì tuyệt đối không phải cách sửa?

- Không bật `permitAll()` cho protected API.
- Không tạo principal giả khi introspection không trả lời.
- Không chấp nhận cache đã quá TTL hoặc token đã quá `exp` mặc định.
- Không tắt TLS certificate/hostname verification.
- Không chuyển `https://` sang `http://` plaintext.
- Không thử token với mọi AS issuer tùy ý.
- Không đổi active:false thành active:true khi breaker open.
- Không retry vô hạn/không tuân deadline.
- Không log Basic RS secret, raw Bearer hoặc full introspection response.
- Không giả định HTTP 401 từ AS nghĩa mọi token Client bị revoke.

## 21. Checklist thiết kế và triển khai

### 21.1. Trust boundary, token validity và authorization

- [ ] AS issuer và introspection URI đến từ cấu hình/registry tin cậy.
- [ ] Outbound introspection là RFC 7662 POST form, caller auth và TLS đúng hợp đồng.
- [ ] AS response `active` được kiểm tra kiểu Boolean; malformed không cho qua.
- [ ] Phân biệt `active:false` với timeout, caller 401/403, 429/5xx và TLS error.
- [ ] Chỉ nhận token đúng audience/issuer/token type theo policy.
- [ ] Scope kiểm tra exact authority ở từng route.
- [ ] `exp`/temporal claims được kiểm tra theo hợp đồng, cache không vượt expiration.
- [ ] DPoP/mTLS sender proof được kiểm tra nếu token bị ràng buộc.
- [ ] Domain layer kiểm tra subject/client, tenant, object và action.
- [ ] Không tạo principal/default role khi dependency unavailable.
- [ ] Không fallback sang Basic/cookie auth ngoài chính sách của route.
- [ ] Không phát tán raw token sang AS issuer không được phép.

### 21.2. Timeout, retry, breaker và capacity

- [ ] Connect/read/pool acquisition và overall deadlines hữu hạn.
- [ ] Timeouts khớp API latency budget, không chỉ default thư viện.
- [ ] Retry có owner, giới hạn attempts, backoff/jitter và overall deadline.
- [ ] Không retry `active:false`, wrong audience hoặc insufficient scope.
- [ ] AS 401 caller được xử lý như config/auth error, không spam retry cùng secret.
- [ ] HTTP 429 được xử lý tôn trọng AS rate limit và Retry-After khi phù hợp.
- [ ] Circuit breaker chỉ mở theo technical failure classification.
- [ ] Breaker `open` không cho phép unchecked token.
- [ ] Bulkhead/concurrency limit/connection pool có giới hạn.
- [ ] Half-open probes được giới hạn và AS recovery có backpressure.
- [ ] Có metric attempts-per-request và đo retry amplification.
- [ ] Service không giữ requests đã quá deadline trong queue dài.

### 21.3. Cache và revoke

- [ ] Cache chỉ lưu metadata từ introspection đáng tin.
- [ ] Positive TTL hữu hạn và không vượt `exp`.
- [ ] Cache hit vẫn kiểm tra audience, scope, token binding và quyền object.
- [ ] Cache key không chứa raw token ở dạng lộ logs/metrics.
- [ ] Cache namespace bao gồm issuer, RS caller, tenant/policy context.
- [ ] Negative cache chỉ lưu response `active:false` đáng tin, TTL riêng.
- [ ] Không cache timeout/5xx/401 caller thành `active:false`.
- [ ] Không dùng positive cache đã hết TTL khi AS down.
- [ ] Revocation propagation SLO được đo qua AS replicas và RS caches.
- [ ] Có invalidation/kill switch khi policy hoặc credential incident yêu cầu.
- [ ] Không dùng cached token metadata thay authorization decision trên object.

### 21.4. High availability và incident operations

- [ ] AS có HA plan cho web tier **và token state store**.
- [ ] Health checks phân biệt process liveness với introspection readiness.
- [ ] Failover chỉ dùng endpoints/issuers đã được phê duyệt.
- [ ] Replica revoke consistency phù hợp security SLO.
- [ ] RS caller secrets được phân phối/rotate đúng mọi vùng.
- [ ] AS TLS/mTLS và certificate validation không bị tắt khi failover.
- [ ] Multi-issuer selection từ trusted registry, không arbitrary Client input.
- [ ] AS outage không làm public hóa protected routes.
- [ ] Có runbook cho caller 401, AS 5xx, TLS, network partition, retry storm.
- [ ] Error contract phân biệt invalid_token, insufficient_scope và dependency unavailable.
- [ ] Client SDK có bounded refresh/retry và backoff.
- [ ] Log/trace không chứa token/RS caller secret/metadata nhạy cảm.
- [ ] Alert theo AS 401 caller, 429/5xx, timeout, breaker, cache và revocation lag.

### 21.5. Kiểm thử trước production

- [ ] Mock AS stub trả `active:true` đúng aud/scope.
- [ ] Mock AS stub trả `active:false` và assert không retry.
- [ ] Mock AS stub trả 401 caller, 429/5xx, malformed JSON.
- [ ] Test DNS/connect/read timeout và TLS failure.
- [ ] Test breaker open/half-open, bulkhead full và cache miss.
- [ ] Test cache hit còn TTL, cache hết hạn, exp quá hạn.
- [ ] Test revoke xảy ra giữa TTL và invalidation propagation.
- [ ] Test active:false không bị tính là AS outage trong breaker.
- [ ] Test retry amplification/gateway double-retry.
- [ ] Test AS HA region failover với stale replica.
- [ ] Test wrong audience, insufficient scope, object/tenant denial.
- [ ] Test DPoP/mTLS-bound token proof khi có.
- [ ] Test Spring Security filter chain thật, không chỉ mock principal.
- [ ] Test error status 401/403/503 theo API contract thực tế.
- [ ] Test không lộ credentials trong logs/traces/cache key.
- [ ] Test AS recovery không tạo traffic stampede.

## 22. Những hiểu nhầm thường gặp

| Hiểu nhầm | Cách hiểu đúng |
|---|---|
| “AS down nghĩa mọi access token đều revoked.” | AS down nghĩa RS **không có bằng chứng mới**, không phải AS đã trả `active:false`. |
| “AS down nghĩa token trước đó chắc chắn còn active.” | Token có thể hết hạn hoặc vừa bị revoke. |
| “Fail closed phải luôn trả 401 invalid_token.” | Fail closed là **không cấp quyền**; dependency unavailable có thể cần HTTP 503 theo contract. |
| “AS trả HTTP 401 thì user phải đăng nhập lại.” | AS có thể từ chối **RS introspection caller secret**, không chứng minh user token inactive. |
| “HTTP 200 introspection nghĩa token hợp lệ.” | Phải đọc Boolean `active`, có thể false. |
| “Active=true cho phép mọi API tin cùng AS.” | Mỗi RS phải kiểm tra audience, scope và token profile. |
| “Scope orders:read đủ để xem mọi đơn.” | Còn subject/tenant/object authorization. |
| “AS down, cho permitAll tạm là resilience.” | Đây là security bypass, không phải resilience an toàn. |
| “Circuit breaker open thì bỏ token validation.” | Breaker giảm remote calls, **không tạo token evidence**. |
| “Active:false nên tính vào breaker error rate.” | Đây là response hợp lệ của AS; nếu tính là lỗi, token guessing có thể gây DoS. |
| “Retry càng nhiều càng có cơ hội thành công.” | Retry quá mức tạo **retry storm**, làm AS và RS quá tải. |
| “Retry AS HTTP 401 caller bằng cùng secret nhiều lần.” | Cần sửa registration/credential, retry cùng secret ít tác dụng. |
| “HTTP 429 thì retry ngay.” | Rate limiting cần tôn trọng backoff/deadline/Retry-After khi phù hợp. |
| “Timeout 3 giây trên mỗi attempt đủ nếu API deadline 800 ms.” | Phải có **overall deadline** phù hợp tổng ngân sách. |
| “Cache active lâu sẽ giảm outage impact hoàn toàn.” | Cache dài tăng **revocation lag**, và sau exp phải từ chối. |
| “Cache hết TTL vẫn dùng khi AS down cho tiện.” | Stale-if-error có thể chấp nhận token revoked/expired, mặc định không an toàn. |
| “Cache key chỉ cần token string.” | Cần issuer, RS caller, tenant, policy context để tránh metadata confusion. |
| “Raw opaque token không đọc được nên log thoải mái.” | Đây vẫn là **Bearer credential**, bị lộ có thể replay. |
| “Cache `active:false` từ HTTP 503 là hợp lệ.” | 503 không phải response RFC 7662 xác nhận inactive. |
| “AS /health trả 200 là đủ chứng minh introspection healthy.” | Token store, caller auth, schema, readiness và revocation có thể lỗi riêng. |
| “AS instance dự phòng có HTTP 200 là an toàn.” | Replica có thể stale, làm revocation mất hiệu lực tạm thời. |
| “Có thể thử token tại issuer B nếu issuer A down.” | Cross-issuer probing có thể làm lộ token và phá trust boundary. |
| “Chỉ cần HTTPS là failover URL nào cũng an toàn.” | TLS xác minh host đã chọn, nhưng host đó còn phải **được cấu hình tin cậy**. |
| “JWT luôn an toàn hơn opaque khi AS down.” | JWT offline validation giảm dependency nhưng có tradeoff revoke/key rotation/security khác. |
| “DPoP/mTLS chỉ cần introspection `active:true`.” | RS phải kiểm tra sender proof/key binding thực tế. |
| “Một GET read-only có thể mở khi AS down.” | GET vẫn có thể trả PII/dữ liệu nhạy cảm; cần authorization như thường. |
| “Client luôn nên refresh token khi RS trả 401.” | Cần phân biệt invalid_token, missing credential, wrong audience và dependency error. |
| “MockMvc `opaqueToken()` đã test HTTP AS timeout.” | Helper có thể inject Authentication, không gọi introspection thật. |
| “HTTP 503 response sẽ tự xuất hiện khi ném RuntimeException.” | Exception translation theo Spring Security version cần triển khai/test. |
| “Cứ tăng HTTP pool sẽ giải quyết AS down.” | Pool lớn hơn có thể khuếch đại tải; cần bounded concurrency/breaker. |
| “AS bị lỗi thì bỏ object authorization vẫn được vì token active cached.” | Cache metadata không thay domain permission hiện hành. |
| “AS caller secret rotation tự revoke access token của mọi Client.” | Token lifecycle và credential introspection caller là hai thứ khác nhau. |
| “Revocation là tức thời vì AS DB đã cập nhật.” | AS replica, RS/gateway cache và in-flight requests tạo propagation lag. |
| “Số lượng API 200 là thước đo resilience đủ.” | Phải xét availability **cùng** đúng authorization và revocation SLO. |

## 23. Câu hỏi tự kiểm tra

1. Vì sao opaque access token thường khiến Resource Server phụ thuộc Authorization Server trong đường xử lý request?
2. `active:false` do AS trả khác timeout hoặc HTTP 503 từ AS như thế nào?
3. Vì sao không được coi AS down là bằng chứng token đã revoked?
4. Fail closed là gì? Vì sao fail closed không nhất thiết đồng nghĩa HTTP 401 invalid_token?
5. Một RS có positive cache còn hạn có thể tiếp tục phục vụ điều kiện nào khi AS down?
6. Khi cache miss, AS unavailable và không có bằng chứng khác, RS phải làm gì?
7. Vì sao cache không được kéo dài sau TTL hoặc `exp` mặc định?
8. Nêu ví dụ revocation lag khi AS revoke sau 5 giây nhưng RS cache active 30 giây.
9. Vì sao cache key cần phân biệt issuer, RS caller và tenant?
10. Negative cache nên lưu kết quả nào và không nên lưu loại lỗi nào?
11. AS HTTP 401 cho introspection caller có thể bắt nguồn từ đâu? Nó có chứng minh user token inactive không?
12. Hãy phân loại AS HTTP 429, 500, TLS failure và malformed JSON.
13. Tại sao cần connect/read/overall deadline thay vì chỉ một timeout?
14. Nếu API deadline 800 ms nhưng ba lần introspection có read timeout 3 giây, có rủi ro gì?
15. Retry nào là không hợp lý đối với `active:false`, wrong audience và insufficient_scope?
16. Exponential backoff và jitter giúp giảm sự cố gì?
17. Tại sao gateway + RS + HTTP client đều retry có thể tạo khuếch đại tải?
18. Circuit breaker có những trạng thái nào và làm gì trong từng trạng thái?
19. Vì sao breaker không được tính token inactive hợp lệ là AS failure?
20. Bulkhead khác circuit breaker ở nhiệm vụ nào?
21. Single-flight/coalescing cho cùng opaque token có lợi ích và rủi ro context nào?
22. Sau khi AS phục hồi, tại sao nên có half-open probes và gradual traffic recovery?
23. Vì sao `/health` HTTP 200 chưa chứng minh AS introspection healthy?
24. Điều gì có thể xảy ra nếu AS failover sang replica chưa thấy revoke event?
25. Một opaque token issuer A có thể được thử introspect tại issuer B khi A down không? Vì sao?
26. Cách bảo vệ URI introspection khỏi SSRF/credential exfiltration?
27. HTTP 401 invalid_token, 403 insufficient_scope và 503 dependency unavailable khác nhau thế nào?
28. Khi AS down, Client nên refresh token hay retry API theo chiến lược nào?
29. Tại sao mutation retry cần idempotency key dù OAuth token hợp lệ?
30. Vì sao read-only GET chứa PII vẫn cần authorization khi AS down?
31. Spring Security Resource Server dùng `OpaqueTokenIntrospector` ở bước nào của Bearer request?
32. Khi custom introspector ném dependency exception, làm thế nào bảo đảm HTTP 503 theo API contract?
33. Những sai lầm nào có thể làm `permitAll`/HTTP Basic bypass route Bearer-only?
34. Sử dụng MockMvc `opaqueToken()` chứng minh điều gì và **không** chứng minh điều gì?
35. Một AS stub integration test cần có những kịch bản status/schema/timeout nào?
36. Hãy thiết kế test xác nhận breaker không mở khi AS trả `active:false` nhiều lần.
37. Hãy thiết kế test cache expired giữa AS outage để chứng minh fail closed.
38. Khi mTLS/DPoP-bound token có `active:true`, RS còn phải kiểm tra điều gì?
39. Những metrics nào phân biệt AS caller auth error với user token inactive?
40. Vì sao không log raw token, RS Basic caller secret hoặc full introspection response?
41. Khi RS pods ở một region nhận AS HTTP 401 và vùng khác không, nên điều tra gì trước?
42. Hãy lập timeline xử lý một AS outage kéo dài hơn positive cache TTL.
43. Làm sao đo revocation propagation lag qua AS replicas, gateway và RS cache?
44. Vì sao tăng API 200 do bỏ token validation là dấu hiệu lỗ hổng thay vì khả năng phục hồi?
45. Hãy xây dựng một security SLO bao gồm availability, latency, revoke freshness và fail-closed conformance.
46. Nêu những bước phải làm khi phát hiện RS đã gửi access token và caller credentials đến introspection host không đáng tin.
47. Khi AS token store mất kết nối nhưng web tier vẫn chạy, health checks nên phân biệt như thế nào?
48. Thiết kế một chiến lược AS HA đa AZ bảo toàn issuer, caller authentication và revocation consistency.
49. Làm sao giảm Client refresh storm khi RS dependency chưa phục hồi?
50. Hãy viết acceptance criteria cho API có opaque token: cache-hit còn TTL, cache-miss khi AS down, wrong audience, insufficient scope, AS caller 401 và AS revival.

**Ghi nhớ:** Khi **Authorization Server down**, một Resource Server dùng **opaque access token** thường **không xác minh được trạng thái mới** qua RFC 7662 introspection. **AS outage ≠ `active:false` ≠ `active:true`**. Hệ thống phải **fail closed** khi thiếu bằng chứng tin cậy, đồng thời phân loại lỗi chính xác để tránh 401/refresh storm. Có thể dùng **positive cache đã xác minh, còn TTL và không vượt exp** theo ràng buộc issuer, RS caller, audience, scope, sender proof và quyền object/tenant; **không chấp nhận stale cache vô hạn**. Thiết kế resilience cần **bounded timeout/deadline, retry/backoff/jitter, circuit breaker, bulkhead, AS HA/consistency, monitoring và revocation SLO**. Không hạ chuẩn TLS, không chuyển token sang AS lạ và không bật `permitAll` khi dependency bị lỗi.

## Tài liệu tham khảo

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414)
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693)
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
- [Spring Security Reference — OAuth 2.0 Resource Server, Opaque Tokens](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html)
- [Spring Security Reference — OAuth 2.0 Resource Server, Bearer Tokens](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/bearer-tokens.html)
- [Spring Security Reference — Authorize HTTP Requests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html)
- [Spring Security Reference — Testing OAuth 2.0 Resource Servers](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html)
- [Spring Framework Reference — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html)
- [Spring Boot Reference — Security and OAuth 2.0 Resource Server](https://docs.spring.io/spring-boot/reference/web/spring-security.html)
