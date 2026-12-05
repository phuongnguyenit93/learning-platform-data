# Kiểm thử token hết hạn trong OAuth 2.0 opaque access token

Một access token chỉ được chấp nhận **trong khoảng thời gian và phạm vi ủy quyền mà Authorization Server (AS) cho phép**. Với **opaque access token**, Resource Server (RS) thường không thể tự đọc ngày hết hạn từ chuỗi token. Nó gửi token đến **introspection endpoint** theo RFC 7662 để AS xác nhận `active` và trả metadata như `exp`, `scope`, `aud` nếu được AS cung cấp. Nếu kiểm thử chỉ chứng minh “token hợp lệ thì API trả 200”, một lỗi ở **ranh giới hết hạn**, **cache**, **clock skew**, **lỗi AS** hoặc **bộ chuyển claims** vẫn có thể khiến token quá hạn được dùng để đọc/ghi dữ liệu.

Bài **“Kiểm thử token hết hạn”** thuộc chương **“Testing opaque token”** của mô-đun `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`. Mô-đun giải thích opaque access token trong OAuth 2.0, so sánh JWT, xác minh token bằng introspection và các chính sách scope, audience, thời hạn, thu hồi, caching và khả năng chịu lỗi. Bài này tập trung vào **chiến lược kiểm thử expiration có thể lặp lại**, từ thuật toán xác định thời gian, HTTP introspection, Spring Security cho đến cache, phân tán và hoạt động khi AS gặp sự cố.

> **Bất biến kiểm thử:** Khi token đã hết hạn theo policy đáng tin, **không được tạo authenticated principal hoặc thực hiện protected action**. Khi AS không thể cung cấp kết quả mới vì HTTP 429/5xx/timeout, cũng **không được tự đoán token active**. Một lần thử thành công bằng `MockMvc opaqueToken()` không chứng minh expired token đã được AS từ chối.

**Phạm vi công nghệ:** Ví dụ theo **Spring Boot 3.x / Spring Security 6.5+**, Java 17 và JUnit 5 với Servlet Resource Server. Một số API thay đổi ở Spring Security 7/Boot 4 hoặc WebFlux; cần đối chiếu BOM và tài liệu phiên bản thực tế trước khi dùng. `example.test`, token `AT_TEST_*` và timestamps trong năm 2030 là dữ liệu minh họa, **không phải secret/token production**. Các con số TTL, skew và retry được ghi rõ là giả định chính sách, không phải thời hạn OAuth bắt buộc.

## 1. Cần kiểm thử những thành phần nào của expiration?

Kiểm thử token hết hạn không chỉ là so một timestamp. Có nhiều lớp tạo ra quyết định:

| Lớp | Ai quyết định? | Câu hỏi kiểm thử |
|---|---|---|
| **Token issuance** | AS/token endpoint | `expires_in`, `exp`/lifetime được tính đúng khi cấp? |
| **Token/grant store** | AS và datastore | Token chuyển sang inactive đúng lúc; grant/client/user disabled có tác động không? |
| **Introspection endpoint** | AS theo RFC 7662 | Token đã hết hạn có trả `active:false` không? |
| **HTTP introspection client** | RS | Phân biệt `200 active:false` với lỗi HTTP của AS? |
| **Principal/claims mapping** | Spring Security/RS | `exp` được parse đúng kiểu/đơn vị; không chấp nhận `active:true` mâu thuẫn với expiry theo contract? |
| **Authentication filter** | RS | Expired AT có bị chặn **trước controller** không? |
| **Authorization** | RS | Dù có scope/audience đúng, expired AT vẫn không thực hiện operation? |
| **Positive cache** | RS/cache | Cache không giữ `active:true` quá `exp` hoặc TTL đã phê duyệt? |
| **Client refresh/retry** | OAuth client | Client có xin AT mới thay vì retry vô hạn AT cũ? |
| **Multi-instance/region** | AS + RS | Clock/replica lag/invalidation có làm token hết hạn được chấp nhận ở node khác? |

Một test có thể PASS ở tầng AS nhưng FAIL ở tầng RS vì **RS dùng principal cache cũ**; hoặc PASS với custom unit test nhưng FAIL ở HTTP thật vì **Spring Security filter chain không gọi custom introspector**. Vì vậy cần **nhiều lớp kiểm thử bổ sung**, không dựa vào một assertion duy nhất.

## 2. Thuật ngữ expiration phải phân biệt

| Thuật ngữ | Ý nghĩa | Sai lầm thường gặp |
|---|---|---|
| **`expires_in`** | Thời gian sống còn lại được mô tả tương đối (đơn vị giây) trong OAuth token response | Nhầm với epoch timestamp |
| **`exp`** | Thời điểm hết hạn tuyệt đối, thường Unix epoch seconds trong introspection metadata | Nhầm giây với millisecond |
| **`iat`** | Thời điểm phát hành token | Nghĩ token còn hạn chỉ vì `iat` gần hiện tại |
| **`nbf`** | Not-before trong những profile hỗ trợ | Nhầm chưa đến thời điểm dùng với đã hết hạn |
| **`active`** | AS xác nhận token đang active theo RFC 7662 và caller policy | Nghĩ HTTP 200 đồng nghĩa active |
| **`revoked`** | Trạng thái bị thu hồi trước expiration | Nghĩ token chỉ hết hiệu lực khi `exp` trôi qua |
| **`access token`** | Credential gọi Resource Server | Trình refresh token/ID token vào API |
| **`refresh token`** | Credential dùng với token endpoint để xin token mới | Hiểu còn RT là AT cũ tự sống lại |
| **`cache TTL`** | Khoảng RS dùng lại verified metadata mà không hỏi AS | Để cache TTL vượt expiration hoặc revoke freshness |
| **`clock skew`** | Sai lệch thời gian giữa các hệ thống | Thêm leeway vô hạn làm nới thời hạn AT |

### 2.1. `expires_in` là tương đối, `exp` là tuyệt đối

Ví dụ token endpoint trả:

```json
{
  "access_token": "AT_TEST_NEW",
  "token_type": "Bearer",
  "expires_in": 300,
  "scope": "orders:read"
}
```

`expires_in:300` nghĩa là khoảng **300 giây sống** theo contract issuance, không phải Unix timestamp `300`. Còn introspection metadata có thể trả:

```json
{
  "active": true,
  "token_type": "Bearer",
  "scope": "orders:read",
  "aud": "https://api.example.test/orders",
  "iat": 1893456000,
  "exp": 1893456300
}
```

Ở đây `exp - iat = 300` giây. Đây là ví dụ **token cấp ngay tại `iat`**. Trong hệ có network latency/clock drift hoặc refresh/access-token policy khác nhau, client không nên tự xây nguồn sự thật bằng `iat + expires_in` từ một response riêng rồi áp lên mọi token khác.

### 2.2. Công thức kiểm tra thời điểm

Với policy **strict expiration** và nguồn thời gian đáng tin:

```text
token được coi là còn trong thời hạn khi:
    now < exp

token hết hạn khi:
    now >= exp
```

**Đúng thời điểm `now == exp` là đã hết hạn**. Nếu tổ chức định nghĩa clock-skew leeway ở một tầng cụ thể, phải ghi rõ tác động tới security freshness và kiểm thử riêng; **không để leeway vô tình kéo dài cache qua `exp`**.

## 3. Luồng xác minh expired opaque access token

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant R as Orders Resource Server
    participant I as OpaqueTokenIntrospector
    participant A as Authorization Server
    participant T as Token Store
    C->>R: GET /api/orders/123 Bearer AT1
    R->>I: introspect(AT1)
    I->>A: POST /introspect token=AT1 + RS credential
    A->>T: Check token status, exp, grant, client
    T-->>A: exp <= AS current time
    A-->>I: HTTP 200 {"active":false}
    I--xR: Invalid token; no verified principal
    R-->>C: 401 Unauthorized / Bearer invalid_token
```

HTTP 401 trong ví dụ là **phản hồi của Resource Server cho client gọi API**, không phải HTTP 401 từ AS introspection. AS có thể xử lý **HTTP 200 `active:false`** theo RFC 7662; RS mới phát ra lỗi bearer cho request đến API theo RFC 6750.

### 3.1. Không nhầm ba loại 401

| Nơi phát sinh | HTTP status / payload | Ý nghĩa |
|---|---|---|
| **AS introspection** | `200 {"active":false}` | AS kết luận token không active / caller không được biết |
| **AS introspection** | HTTP `401` | **RS caller credential** không được xác thực; chưa có token verdict |
| **Resource Server API** | HTTP `401` + Bearer `invalid_token` | API từ chối access token đã trình bày |

**Không catch HTTP 401 của AS rồi kết luận AT của người dùng đã hết hạn.** Nếu một RS secret sai, tất cả users có thể bị báo invalid token và client thực hiện refresh/relogin storm.

## 4. RFC 7662: `active` và `exp`

RFC 7662 định nghĩa `active` là **thuộc tính bắt buộc** của introspection response, kiểu **JSON boolean**. `exp` là **metadata tùy chọn** biểu thị thời gian token hết hiệu lực theo Unix timestamp, nếu AS cung cấp.

### 4.1. Token còn hạn

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "active": true,
  "client_id": "storefront-client",
  "sub": "user-123",
  "scope": "orders:read",
  "aud": "https://api.example.test/orders",
  "exp": 1893456300
}
```

RS tiếp tục kiểm tra `aud`/scope/object. Không phải cứ `active:true` là token dùng được ở mọi API/tenant.

### 4.2. Token hết hạn

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"active":false}
```

Với token không active, RFC 7662 khuyến nghị **không trả thêm claims ngoài `active:false`** để tránh lộ metadata. Không dựa vào `exp`/`sub` trong response inactive để làm authorization, audit identity hoặc đo lifetime.

### 4.3. Điều kiện cần kiểm tra ngoài expiration

AS có thể coi token inactive khi:

- Token hết hạn theo policy.
- Token bị revoke hoặc grant/user/client bị vô hiệu hóa.
- Token không tồn tại hoặc format/type không đúng.
- AS caller không có quyền introspect token cụ thể.

**`active:false` không nhất thiết cho RS biết chính xác nguyên nhân “hết hạn” hay “bị revoke”**. Test cần biết fixture/token store đã được setup ra sao; không suy nguyên nhân chỉ từ response.

### 4.4. AS trả `active:true` nhưng `exp` nằm trong quá khứ?

Đây là **contract inconsistency** hoặc lỗi hệ thống cần kiểm thử và điều tra. Một AS đạt policy expiration strict không nên trả active cho AT đã hết hạn. Tại RS, với **profile bắt buộc `exp`**, có thể thêm guard fail closed để chặn metadata tự mâu thuẫn. Không sửa `exp` thành “now + 300” để tiếp tục.

**Spring Security mặc định tập trung vào `active` của introspection response** và ánh xạ claims vào principal; **không được giả định framework luôn kiểm tra một lần `exp` theo clock riêng** cho mọi custom response. Test HTTP thật trên phiên bản đang dùng và cấu hình guard explicit nếu contract yêu cầu.

## 5. Bảng thời gian: kiểm thử ngay trước, đúng lúc và sau expiration

Giả sử AS phát hành token với:

```text
issued_at = 2030-01-01T00:00:00Z
exp       = 2030-01-01T00:05:00Z
```

| Thời điểm test (UTC) | So với `exp` | Kỳ vọng strict policy |
|---|---:|---|
| 00:00:00 | -300 s | Chưa hết hạn nếu không bị revoke/not-before |
| 00:04:58 | -2 s | Còn hạn |
| 00:04:59.999999999 | -1 ns | Còn hạn |
| **00:05:00.000000000** | **0 ns** | **Hết hạn** |
| 00:05:00.000000001 | +1 ns | Hết hạn |
| 00:05:01 | +1 s | Hết hạn |
| 00:15:00 | +10 phút | Hết hạn |

**Điểm đáng test nhất là `now == exp`.** Một lỗi so sánh `now > exp` thay cho `now >= exp` có thể cho token tồn tại đúng boundary. Trong cache, sai so sánh hay làm dữ liệu active được phục vụ thêm một chu kỳ.

### 5.1. Không chọn `Thread.sleep(300000)`

Đừng tạo token TTL 5 phút rồi chờ thật 5 phút trong unit test. Test dài, flaky khi CI scheduler bị delay, và không xác định chính xác boundary. Dùng:

1. **`Clock.fixed` hoặc test-controllable clock** cho parser/AS logic do mình sở hữu.
2. **Mock AS HTTP response** với `active:false` cho expired scenario khi test RS.
3. **Fake monotonic ticker** cho TTL/cache/admission tests.
4. **Controllable AS test clock** hoặc fixture expiry offset nếu đang integration-test chính AS.

Nếu AS là external provider không cho can thiệp clock, kiểm thử conformance nên dùng **short-lived test credential trong môi trường test được cho phép**, tránh giả vờ `Clock.fixed` ở RS có thể khiến AS đổi thời gian.

### 5.2. Ranh giới tại độ chính xác giây

`exp` thường biểu diễn bằng integer epoch seconds. Nếu token hết hạn tại `00:05:00Z`, không làm tròn thời điểm `00:04:59.999Z` lên 00:05:00 trước khi so. Trong một số hệ, time source chỉ có độ phân giải millisecond; hãy kiểm thử **theo độ chính xác thật của implementation**, không kỳ vọng một provider HTTP chứng minh behavior nanosecond khi nó chỉ lưu giây.

## 6. Các loại test phải có

| Nhóm test | Đối tượng | Điều có thể kết luận |
|---|---|---|
| **AS unit** | Hàm đánh giá token store/expiry | Thuật toán `exp` và state transition đúng ở boundary |
| **RS unit** | Custom expiration guard/principal mapping | `Instant`/epoch parse và rejection đúng theo clock đã inject |
| **HTTP AS contract** | `POST /introspect` | `active:false` sau exp; wrong caller/invalid token khác nhau |
| **RS integration** | Real security filter + stub AS | Expired credential không vào controller; 401/challenge đúng |
| **Cache tests** | Positive cache/negative cache | Không serve stale; TTL capped by `exp`; invalidation |
| **Fault injection** | Timeout, 429, 5xx, TLS failure | Không fail-open; phân loại dependency errors |
| **Concurrency/distributed** | Multi-thread, multi-pod/AS replica | Không có stale acceptance race tại expiry |
| **End-to-end test** | OAuth client ↔ AS ↔ API | Client refresh và request mới dùng AT mới đúng resource |
| **Security regression** | Wrong scope/aud/tenant/PoP | Không được chấp nhận chỉ vì exp còn tương lai |

Không nhất thiết mỗi dự án có hàng trăm test case độc lập; nhưng cần **mỗi bảo đảm ở đúng lớp** và ít nhất một integration test thông qua **filter chain thực**.

## 7. Định nghĩa fixture và “đồng hồ nguồn sự thật”

Một fixture chuẩn cho test:

```yaml
test_token:
  token_alias: AT_TEST_2030
  issuer: https://auth.example.test
  audience: https://api.example.test/orders
  scope: orders:read
  subject: user-123
  issued_at: 2030-01-01T00:00:00Z
  expires_at: 2030-01-01T00:05:00Z
  state: ACTIVE
```

Đây là **test fixture**, không phải schema YAML AS bắt buộc. `token_alias` là tên fixture không nhạy cảm; raw bearer string không nên được đưa vào logs.

### 7.1. Một test nên kiểm soát thời gian nào?

- **AS clock:** quyết định token store `ACTIVE` có còn hợp lệ theo `expires_at` và business policies.
- **RS policy clock:** kiểm tra `exp` khi RS có explicit expiration guard.
- **Cache monotonic ticker:** đo TTL đã trôi qua; không nhầm thời gian wall clock/NTP với elapsed duration.
- **Client clock:** điều phối refresh trước expiry nếu client làm vậy, nhưng **không cấp quyền**.

Mỗi thành phần có nguồn thời gian riêng trong production. Test dùng cùng `Clock.fixed` có thể chứng minh logic thành phần, **không chứng minh clock skew thật trong cluster**; phần đó cần test offset/chaos riêng.

### 7.2. Đồng bộ UTC và epoch seconds

Một token `exp=1893456300` là Unix epoch seconds, không phải:

- Local timezone string `2030-01-01 07:05`.
- Epoch milliseconds `1893456300000`.
- Số phút kể từ khi phát hành.
- Giá trị `expires_in` trong token endpoint.

Dùng `Instant` (UTC timeline) để so sánh; chỉ format sang timezone người dùng **để hiển thị**, không làm logic expiration phụ thuộc DST, locale hoặc múi giờ máy chủ.

## 8. Kiểm thử expiration với token bị revoke trước hạn

```text
t0  AS issues AT1, exp=t0+10min
t1  AS revokes AT1 at t0+2min
t2  RS introspects AT1 at t0+3min
```

Kỳ vọng `active:false` ở t2 dù `exp > now`. Đây **không phải expired-by-time**, nhưng phải test vì logic sai thường viết:

```java
boolean active = token.getExpiresAt().isAfter(clock.instant());
```

Đoạn đó **bỏ qua trạng thái revoked, grant disabled, client disabled, token type và caller authorization**. AS test cần kết hợp:

```text
active =
    token_exists
    AND token_state == ACTIVE
    AND now < exp
    AND grant_client_subject_policy_allows
    AND introspection_caller_is_authorized
```

Pseudocode trên là **mô hình policy ví dụ**; RFC 7662 không quy định AS phải dùng chính xác các bảng/điều kiện đó. Test expiration phải chứng minh **đúng nguyên nhân trạng thái từ fixture**, thay vì suy từ `active:false` đơn lẻ.

## 9. Khi nào `exp` thiếu?

Trong RFC 7662, `exp` là claim **tùy chọn**. AS có thể trả `active:true` mà không có `exp`. Có hai lựa chọn hợp lệ tùy hợp đồng:

| Profile | Chính sách RS | Cách test |
|---|---|---|
| **AS-driven `active`**, không bắt buộc `exp` | Dựa vào AS để quyết định lifetime; cache không vô hạn và thiết kế TTL riêng | HTTP test `active:true` thiếu `exp` được xử lý theo policy, chưa thể chứng minh expiry ở RS |
| **Strict RS profile** bắt buộc `exp` | Từ chối response thiếu/sai `exp` | Unit + HTTP test thiếu field phải reject |

**Không nói “mọi RFC 7662 response thiếu `exp` đều invalid”**. Đó là một **quyết định policy chặt hơn chuẩn**. Nếu một hệ dùng strict profile, phải thống nhất với AS/clients và ghi vào contract trước khi triển khai.

### 9.1. Những input có thể phá parser

```json
{"active":true,"exp":"1893456300"}
```

```json
{"active":true,"exp":1893456300000}
```

```json
{"active":true,"exp":null}
```

```json
{"active":"true","exp":1893456300}
```

Một parser permissive ép chuỗi sang số, xem milliseconds như seconds hoặc ép `"true"` thành boolean có thể che **contract drift** và thậm chí kéo dài token sang hàng chục nghìn năm. Ưu tiên **strict schema/type**; nếu hỗ trợ legacy format, gắn version/adapter được phê duyệt và test giới hạn riêng, không đoán đơn vị từ độ dài chuỗi.

## 10. Authentication error của expired token theo RFC 6750

Khi Resource Server nhận một bearer token expired và quyết định từ chối, RFC 6750 định nghĩa `invalid_token` cho token hết hạn, revoked, malformed hoặc invalid theo nguyên nhân khác. Một response minh họa:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="invalid_token"
Cache-Control: no-store
```

`error_description` có thể được thêm theo policy, nhưng **không nên lộ token, subject hoặc timestamp nhạy cảm**. HTTP 401 ở đây là của **RS trả OAuth client**, không phải AS introspection HTTP 401. Việc Spring Security biến exception cụ thể thành status/header nào phụ thuộc filter/provider/entry point configuration; **phải test trên stack đang chạy**.

### 10.1. Expired token khác insufficient scope

| Đầu vào | Quyết định | HTTP theo Bearer convention |
|---|---|---|
| AT expired | Chưa qua authentication hợp lệ | Thường **401 `invalid_token`** |
| AT active đúng audience, thiếu `orders:write` | Đã authenticated, không có quyền | Thường **403 `insufficient_scope`** |
| AT active đúng scope/aud, sai owner/tenant | Domain authorization denied | 403/404 theo information-disclosure policy |
| AS HTTP 429/timeout | Chưa có verified verdict | Dependency error, **không gán invalid_token chỉ vì AS bận** |

Đừng biến AS outage thành hành vi khiến **mọi client refresh AT và đăng nhập lại**; vừa che nguyên nhân vừa tăng tải AS.

## 11. Spring Security xử lý opaque AT ở đâu?

Trong Spring Security Servlet Resource Server:

```mermaid
flowchart TD
    A[Authorization Bearer header] --> B[BearerTokenAuthenticationFilter]
    B --> C[OpaqueTokenAuthenticationProvider]
    C --> D[OpaqueTokenIntrospector]
    D --> AS[Trusted AS /introspect]
    AS --> F{active and accepted?}
    F -->|false| X[Authentication failed]
    F -->|true| G[OAuth2AuthenticatedPrincipal]
    G --> H[Optional strict expiration guard]
    H -->|exp <= now or invalid| X
    H -->|exp valid| I[BearerTokenAuthentication]
    I --> J[AuthorizationFilter / method security]
    J --> K[Controller / service layer]
```

Tài liệu Spring Security mô tả các bước mặc định:

1. RS gửi token đến introspection endpoint đã cấu hình, cùng **RS introspection caller credentials**.
2. RS kiểm tra response có `active:true`.
3. Spring ánh xạ `scope` thành `GrantedAuthority` với prefix `SCOPE_`.
4. Principal được tạo thành `OAuth2AuthenticatedPrincipal`, rồi provider tạo `BearerTokenAuthentication`.

**Custom `OpaqueTokenIntrospector` có thể thay hành vi mặc định**; khi thay, phải giữ **trusted delegate** và chính sách expiration. Không được hiểu “Spring Security có sẵn” nghĩa là mọi extension claim sai kiểu sẽ tự bị từ chối.

### 11.1. Vì sao kiểm thử riêng bước expiration guard?

Một AS lỗi có thể trả:

```json
{
  "active": true,
  "aud": "https://api.example.test/orders",
  "scope": "orders:read",
  "exp": 1893456000
}
```

Nếu `now > 1893456000` nhưng RS chỉ tin `active:true` và không có profile bắt buộc `exp`, hệ có nguy cơ **nhận principal hết hạn**. Trong hệ strict profile, một decorator với injectable `Clock` cho phép test chính xác và fail closed khi response mâu thuẫn.

### 11.2. Không kiểm tra expiration bằng chuỗi token

Opaque AT có thể là random secret không chứa claims. Không dùng:

```java
// KHÔNG PHẢI introspection:
String[] fields = rawAccessToken.split("\\.");
String exp = fields[1];
```

Nếu token trông như JWT, Spring Security `opaqueToken()` vẫn có thể gửi nó đến AS để introspect theo cấu hình. **Source of validation là contract của AS**, không phải đoán format từ token input.

## 12. Java 17: strict expiration guard sau introspection

Sau đây là một **decorator tham khảo** cho Orders Resource Server. Policy của ví dụ:

- Mọi token phải được **trusted delegate** xác minh trước.
- `exp` là **bắt buộc theo Orders contract**, mặc dù RFC 7662 quy định optional.
- `exp` chấp nhận typed `Instant` hoặc Unix epoch seconds kiểu `Long`/`Integer`.
- `now >= exp` → từ chối; không thêm grace mặc định.
- `exp` không được quá xa tương lai so với ngưỡng remaining-lifetime đã phê duyệt, để bắt lỗi milliseconds/long-lived grant không đúng policy.
- `aud` phải đúng Orders API.
- Không thay đổi các authorities đã được delegate xác minh.

```java
package com.example.orders.security;

import java.time.Clock;
import java.time.DateTimeException;
import java.time.Duration;
import java.time.Instant;
import java.util.Collection;
import java.util.Objects;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class ExpirationGuardIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector trustedDelegate;
    private final Clock clock;
    private final String expectedAudience;
    private final Duration maxRemainingLifetime;

    public ExpirationGuardIntrospector(
            OpaqueTokenIntrospector trustedDelegate,
            Clock clock,
            String expectedAudience,
            Duration maxRemainingLifetime) {
        this.trustedDelegate = Objects.requireNonNull(trustedDelegate);
        this.clock = Objects.requireNonNull(clock);
        this.expectedAudience = Objects.requireNonNull(expectedAudience);
        this.maxRemainingLifetime = Objects.requireNonNull(maxRemainingLifetime);
        if (maxRemainingLifetime.isZero()
                || maxRemainingLifetime.isNegative()) {
            throw new IllegalArgumentException(
                "maxRemainingLifetime must be positive");
        }
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String accessToken) {
        // Không tự xác minh raw token, không tạo principal giả.
        OAuth2AuthenticatedPrincipal principal =
            trustedDelegate.introspect(accessToken);

        Object aud = principal.getAttribute("aud");
        boolean rightAudience = expectedAudience.equals(aud)
            || (aud instanceof Collection<?> audiences
                && audiences.contains(expectedAudience));
        if (!rightAudience) {
            throw invalid();
        }

        Instant expiration = parseExpiration(principal.getAttribute("exp"));
        Instant now = clock.instant();

        if (expiration == null || !expiration.isAfter(now)) {
            // exp == now cũng là expired.
            throw invalid();
        }
        // Strict application contract. Không phải quy tắc bắt buộc của RFC.
        Instant latestPermittedExpiration =
            now.plus(maxRemainingLifetime);
        if (expiration.isAfter(latestPermittedExpiration)) {
            throw invalid();
        }
        return principal; // Preserve verified principal and authorities.
    }

    private static Instant parseExpiration(Object value) {
        if (value instanceof Instant instant) {
            return instant;
        }
        if (value instanceof Long seconds) {
            return epochSeconds(seconds);
        }
        if (value instanceof Integer seconds) {
            return epochSeconds(seconds.longValue());
        }
        // Không tự động convert String, Double, null hoặc milliseconds.
        return null;
    }

    private static Instant epochSeconds(long seconds) {
        try {
            return Instant.ofEpochSecond(seconds);
        } catch (DateTimeException exception) {
            return null;
        }
    }

    private static BadOpaqueTokenException invalid() {
        // Không in raw token, exp hay subject vào message/log.
        return new BadOpaqueTokenException("invalid_token");
    }
}
```

### 12.1. Ý nghĩa từng bước

| Thành phần | Điều được bảo đảm |
|---|---|
| `trustedDelegate.introspect` | Chỉ xử lý metadata sau AS verification thành công |
| `expectedAudience` | Token của Payments không được dùng ở Orders |
| `parseExpiration` | Không chấp nhận type/units ngoài contract |
| `expiration.isAfter(now)` | Reject tại và sau mốc `exp` |
| `maxRemainingLifetime` | Bảo vệ chống expiry phi lý hoặc AS issue dài hơn policy |
| `BadOpaqueTokenException` | Không tạo verified principal khi local strict validation fail |

**Giới hạn quan trọng:** `maxRemainingLifetime` ở đây kiểm tra **phần đời còn lại tính từ `now`**. Nó không chứng minh total original lifetime `exp - iat` nếu `iat` không có. Nếu hệ cần ràng buộc **lifetime từ khi phát hành**, phải validate `iat` và `exp` theo hợp đồng khác, không tự gán `iat = now`.

### 12.2. Tại sao không dùng `Instant.now()` trực tiếp?

`Instant.now()` dùng đồng hồ thật của máy chạy test, tạo rủi ro flaky tại boundary. Inject `Clock`:

```java
Clock clock = Clock.fixed(
    Instant.parse("2030-01-01T00:05:00Z"),
    java.time.ZoneOffset.UTC);
```

Khi test thay `Clock`, **không thay AS clock**; chỉ thay cách decorator kiểm tra `exp`. Đó là tách biệt đúng trách nhiệm.

### 12.3. Khi nào không dùng guard này?

Nếu AS contract không trả `exp` và RS chủ ý tin **`active` của AS** với các kiểm soát freshness riêng, guard bắt buộc `exp` có thể từ chối mọi token hợp lệ. Trong trường hợp đó, test **AS lifetime/active** thật, cache TTL riêng và dependency failure behavior thay vì cài một decorator không khớp contract.

## 13. Spring Boot: nối trusted introspection và guard

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.boot:spring-boot-starter-oauth2-resource-server'
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.security:spring-security-test'
}
```

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: ${ORDERS_RS_INTROSPECTION_ID}
          client-secret: ${ORDERS_RS_INTROSPECTION_SECRET}

app:
  security:
    orders-audience: https://api.example.test/orders
    max-token-remaining-lifetime: PT30M
```

Ví dụ cấu hình bean:

```java
package com.example.orders.security;

import java.time.Clock;
import java.time.Duration;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.SpringOpaqueTokenIntrospector;

@Configuration
public class OpaqueTokenSecurityConfiguration {

    @Bean
    Clock tokenClock() {
        return Clock.systemUTC();
    }

    @Bean
    OpaqueTokenIntrospector opaqueTokenIntrospector(
            Clock tokenClock,
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
            String introspectionUri,
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
            String clientId,
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
            String clientSecret,
            @Value("${app.security.orders-audience}")
            String audience,
            @Value("${app.security.max-token-remaining-lifetime}")
            Duration maxRemainingLifetime) {

        OpaqueTokenIntrospector trusted =
            SpringOpaqueTokenIntrospector
                .withIntrospectionUri(introspectionUri)
                .clientId(clientId)
                .clientSecret(clientSecret)
                .build();

        return new ExpirationGuardIntrospector(
            trusted, tokenClock, audience, maxRemainingLifetime);
    }
}
```

Spring Security 6.5 có builder `SpringOpaqueTokenIntrospector.withIntrospectionUri(...)` như ví dụ tài liệu. **Bản cũ hơn cần API tương ứng**; đừng trộn các Spring Security versions với Boot BOM.

**Lưu ý:** Khi bạn tự khai báo bean `OpaqueTokenIntrospector`, Spring Boot có thể back off default bean. Không được tạo bean chỉ để so `exp` rồi quên **AS verification**. Ví dụ explicit `trusted` trong cấu hình là ranh giới cần giữ.

### 13.1. Route cần scope, không chỉ token còn hạn

```java
@Bean
SecurityFilterChain securityFilterChain(HttpSecurity http)
        throws Exception {
    return http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders:read")
            .requestMatchers(HttpMethod.POST, "/api/orders/**")
                .hasAuthority("SCOPE_orders:write")
            .anyRequest().denyAll())
        .oauth2ResourceServer(oauth2 -> oauth2
            .opaqueToken(Customizer.withDefaults()))
        .build();
}
```

Đoạn code trên là **method minh họa** trong một `@Configuration` class có các imports `HttpSecurity`, `HttpMethod`, `SecurityFilterChain`, `Customizer` và `@Bean`. Cấu hình quyền đối tượng/tenant, CORS/CSRF/session, management routes và profile Bearer vẫn phải được review. Với `AT expired`, **controller không được chạy** dù `SCOPE_orders:read` và audience vẫn đúng.

## 14. JUnit 5: boundary test bằng `Clock.fixed`

Các test sau dùng **fake trusted delegate** chỉ trong **unit test**, tập trung vào guard. `DefaultOAuth2AuthenticatedPrincipal` có thể được khởi tạo trực tiếp bằng attributes và authorities.

```java
package com.example.orders.security;

import static org.junit.jupiter.api.Assertions.*;

import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

class ExpirationGuardIntrospectorTest {

    private static final Instant NOW =
        Instant.parse("2030-01-01T00:05:00Z");
    private static final Clock CLOCK =
        Clock.fixed(NOW, ZoneOffset.UTC);
    private static final String AUD =
        "https://api.example.test/orders";

    private static OAuth2AuthenticatedPrincipal principal(Object exp) {
        Map<String, Object> attributes = new HashMap<>();
        attributes.put("sub", "user-123");
        attributes.put("aud", List.of(AUD));
        if (exp != null) {
            attributes.put("exp", exp);
        }
        return new DefaultOAuth2AuthenticatedPrincipal(
            "user-123",
            attributes,
            List.of(new SimpleGrantedAuthority("SCOPE_orders:read")));
    }

    private static ExpirationGuardIntrospector guard(Object exp) {
        OpaqueTokenIntrospector fakeTrusted = raw -> principal(exp);
        return new ExpirationGuardIntrospector(
            fakeTrusted, CLOCK, AUD, Duration.ofMinutes(30));
    }

    @Test
    void oneNanosecondBeforeExpirationIsValid() {
        var result = guard(NOW.plusNanos(1))
            .introspect("AT_TEST_NOT_EXPIRED");
        assertEquals("user-123", result.getName());
    }

    @Test
    void exactlyAtExpirationIsInvalid() {
        assertThrows(BadOpaqueTokenException.class,
            () -> guard(NOW).introspect("AT_TEST_EXPIRED"));
    }

    @Test
    void oneNanosecondAfterExpirationIsInvalid() {
        assertThrows(BadOpaqueTokenException.class,
            () -> guard(NOW.minusNanos(1))
                .introspect("AT_TEST_EXPIRED"));
    }

    @Test
    void epochSecondsIsAcceptedWithinLifetime() {
        long epoch = NOW.plusSeconds(10).getEpochSecond();
        assertDoesNotThrow(
            () -> guard(epoch).introspect("AT_TEST_EPOCH"));
    }

    @Test
    void epochSecondsExactlyNowIsRejected() {
        long epoch = NOW.getEpochSecond();
        assertThrows(BadOpaqueTokenException.class,
            () -> guard(epoch).introspect("AT_TEST_BOUNDARY"));
    }

    @Test
    void millisecondsMistakenForSecondsIsRejectedByPolicy() {
        long milliseconds = NOW.plusSeconds(10).toEpochMilli();
        assertThrows(BadOpaqueTokenException.class,
            () -> guard(milliseconds).introspect("AT_TEST_BAD_UNIT"));
    }

    @Test
    void missingOrStringExpirationIsRejected() {
        assertThrows(BadOpaqueTokenException.class,
            () -> guard(null).introspect("AT_TEST_MISSING_EXP"));
        assertThrows(BadOpaqueTokenException.class,
            () -> guard("1893456300").introspect("AT_TEST_STRING_EXP"));
    }

    @Test
    void unreasonablyLongLifetimeIsRejected() {
        assertThrows(BadOpaqueTokenException.class,
            () -> guard(NOW.plus(Duration.ofHours(4)))
                .introspect("AT_TEST_LONG_LIVED"));
    }
}
```

### 14.1. Điều các test này chứng minh

- **Trước `exp` 1 ns:** còn hạn theo logic `Instant`.
- **Bằng `exp`:** bị từ chối.
- **Sau `exp` 1 ns:** bị từ chối.
- Epoch seconds đúng đơn vị được chấp nhận.
- Epoch milliseconds bị từ chối **nhờ max remaining lifetime policy**, không phải `Instant.ofEpochSecond` tự biết đơn vị nào đúng.
- Missing/wrong-type `exp` bị từ chối trong **strict profile**.

**Không tuyên bố unit test này chứng minh AS thực sự từ chối token expired.** Fake delegate trả principal mà không gọi HTTP. Đó là lý do phải có **AS contract test và RS HTTP integration test** ở các mục sau.

### 14.2. Test giờ địa phương và DST

Không tạo fixture với `LocalDateTime` và timezone mặc định của CI. Dùng `Instant.parse("...Z")` cho security logic; nếu hiển thị `Asia/Ho_Chi_Minh` hay UTC+7, chỉ test formatter riêng. Khi chuyển DST của các timezone khác, **expiration epoch không thay đổi**.

### 14.3. Test multiple exp types phải đúng profile

Vì `exp` có thể được Spring claims converter chuyển thành `Instant`, và custom parser có thể trả `Long`, bạn cần unit test cả dạng mà **ứng dụng thực nhận được**. Không “test tất cả types đều accepted” nếu AS contract thực tế chỉ cho một type; negative cases kiểm tra rejected types là phần của bảo mật.

## 15. Kiểm thử logic expiration ở Authorization Server

**RS unit test không thể khiến AS đang chạy đổi thời gian.** Nếu tổ chức sở hữu Authorization Server/token store, cần kiểm thử **logic AS đánh giá token** độc lập.

### 15.1. Điều kiện active ở AS

Một chính sách minh họa:

```text
isActive(token, introspectionCaller, time) =
    token exists
    AND token.type == ACCESS_TOKEN
    AND token.state == ACTIVE
    AND time < token.expiresAt
    AND grant is active
    AND client/account policies permit use
    AND introspectionCaller is authorized for token
```

Không có AS nào bắt buộc chính xác schema trên bởi RFC 7662; đây là **mô hình để viết test**. Đặc biệt **đừng viết `active = (time < exp)` và bỏ qua revocation**.

### 15.2. Test trước – đúng – sau boundary bằng AS clock

```java
package com.example.auth.security;

import java.time.Clock;
import java.time.Instant;
import java.time.Duration;

public final class TokenExpiryPolicy {
    private final Clock clock;

    public TokenExpiryPolicy(Clock clock) {
        this.clock = clock;
    }

    public boolean isWithinLifetime(Instant expiresAt) {
        return expiresAt != null
            && clock.instant().isBefore(expiresAt);
    }
}
```

Unit test:

```java
@Test
void boundaryExpirationInASPolicy() {
    Instant exp = Instant.parse("2030-01-01T00:05:00Z");

    assertTrue(new TokenExpiryPolicy(Clock.fixed(
        exp.minusNanos(1), ZoneOffset.UTC)).isWithinLifetime(exp));

    assertFalse(new TokenExpiryPolicy(Clock.fixed(
        exp, ZoneOffset.UTC)).isWithinLifetime(exp));

    assertFalse(new TokenExpiryPolicy(Clock.fixed(
        exp.plusNanos(1), ZoneOffset.UTC)).isWithinLifetime(exp));
}
```

Thêm test token bị **revoke**, grant disabled, client disabled và caller không được phép introspect. **`isWithinLifetime` chỉ là một điều kiện**, chưa phải implementation hoàn chỉnh của AS.

### 15.3. Token có lifetime bằng 0 hoặc âm

```text
issuedAt = t0
expiresAt = t0             => không có khoảng thời gian active
expiresAt < issuedAt       => invalid issuance configuration
expiresAt = t0 + 1 second  => kiểm tra ngay trước/bằng/sau t0+1s
```

AS nên chặn hoặc xử lý rõ những cấu hình TTL 0/âm. Test token issuance và token status cùng nhau để tránh bug `expires_in=-1` được cast sang unsigned integer rất lớn.

### 15.4. Chỉ sửa test clock của AS do mình quản lý

Với AS test container, có thể inject `Clock` vào expiry evaluator/token service hoặc đặt controlled token record với `exp` cụ thể. **Không đổi giờ hệ điều hành của developer/CI machine hoặc máy production** để tạo test; dễ ảnh hưởng TLS, databases, build cache và các services khác.

## 16. HTTP contract test cho RFC 7662 introspection

AS contract test chứng minh **HTTP endpoint thật của AS** hoặc AS test environment trả response chính xác cho expired token. Tối thiểu:

```mermaid
sequenceDiagram
    autonumber
    participant T as AS Contract Test
    participant A as Authorization Server
    participant S as Token Store with Test Clock
    T->>S: Arrange AT1 exp = T0+60s
    T->>A: POST /introspect AT1 as authorized RS
    A->>S: Lookup state at T0+59s
    S-->>A: ACTIVE, not expired
    A-->>T: HTTP 200 active=true
    T->>S: Advance controlled AS clock to T0+60s
    T->>A: POST /introspect same AT1
    A->>S: Lookup state at exact exp
    S-->>A: EXPIRED
    A-->>T: HTTP 200 active=false
```

### 16.1. Những assertion ở HTTP level

1. Request được gửi **POST** với `Content-Type: application/x-www-form-urlencoded` và `token=...`.
2. RS introspection caller được **authenticate** (Basic hoặc cơ chế AS profile hỗ trợ).
3. AS trả `Content-Type: application/json` và `active` phải là **boolean**, không phải String/Number.
4. `active:true` khi token còn hạn **và** các điều kiện status/caller/grant khác đạt.
5. `active:false` đúng tại thời điểm `exp` và sau đó.
6. Response inactive không lộ `sub`/scope/token metadata nhạy cảm.
7. Nếu AS có replica/token cache, mọi đường request đều tuân thủ expiration.
8. Nếu retry/caching của AS tồn tại, không trả `active:true` cũ sau expiry.

### 16.2. AS HTTP 401 là một test khác

Đổi RS caller client-secret thành sai để AS trả `401`. Test này xác nhận **caller authentication**, không phải expired AT. **Đừng trộn assertion AS HTTP 401 với expectation `200 active:false`**; hai semantics khác nhau.

### 16.3. Test `token_type_hint`

`token_type_hint=access_token` có thể giúp AS tối ưu lookup, nhưng RFC 7662 không yêu cầu AS chỉ chấp nhận hint; nó là **gợi ý**, không phải trust signal. Expiration/active vẫn phải kiểm tra trên token record, không bỏ qua lookup nếu hint sai.

## 17. RS HTTP integration: stub AS và dùng Bearer header thật

Khi test Resource Server, đừng phụ thuộc external AS/SSO production. **Mock HTTP AS endpoint** (WireMock hoặc OkHttp MockWebServer) để kiểm soát response:

```mermaid
sequenceDiagram
    autonumber
    participant T as MockMvc / HTTP Client
    participant F as Spring Security Bearer Filter
    participant I as Real SpringOpaqueTokenIntrospector
    participant M as AS HTTP Stub
    participant C as Protected Controller
    T->>F: GET /api/orders/123 + Bearer AT_TEST_EXPIRED
    F->>I: introspect(AT_TEST_EXPIRED)
    I->>M: POST /introspect token=AT_TEST_EXPIRED
    M-->>I: HTTP 200 {"active":false}
    I--xF: BadOpaqueTokenException / auth failure
    F-->>T: HTTP 401, invalid_token
    Note over C: Không được gọi
```

### 17.1. Dependency test cho MockWebServer

```groovy
dependencies {
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.security:spring-security-test'
    testImplementation 'com.squareup.okhttp3:mockwebserver:4.12.0'
}
```

Version `4.12.0` được dùng **để minh họa** cho thư viện MockWebServer 4.x. Trong dự án thực, căn dependency version theo BOM/giấy phép và kiểm tra tương thích Gradle/Maven thay vì copy số version tùy tiện.

### 17.2. Mẫu JUnit integration qua filter chain

Ví dụ sau giả định dự án có `GET /api/orders/123` được bảo vệ và configuration từ mục 13. Test sử dụng AS HTTP stub trên loopback:

```java
package com.example.orders.security;

import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import java.io.IOException;
import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.HttpHeaders;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class ExpiredOpaqueTokenHttpTest {

    private static final MockWebServer asStub = startServer();

    @Autowired MockMvc mvc;

    private static MockWebServer startServer() {
        try {
            MockWebServer result = new MockWebServer();
            result.start();
            return result;
        } catch (IOException exception) {
            throw new ExceptionInInitializerError(exception);
        }
    }

    @DynamicPropertySource
    static void asProperties(DynamicPropertyRegistry registry) {
        registry.add(
            "spring.security.oauth2.resourceserver.opaquetoken.introspection-uri",
            () -> asStub.url("/oauth2/introspect").toString());
        registry.add(
            "spring.security.oauth2.resourceserver.opaquetoken.client-id",
            () -> "orders-rs-test");
        registry.add(
            "spring.security.oauth2.resourceserver.opaquetoken.client-secret",
            () -> "TEST_ONLY_CLIENT_SECRET");
    }

    @Test
    void expiredTokenIsRejectedBeforeProtectedController() throws Exception {
        asStub.enqueue(new MockResponse()
            .setResponseCode(200)
            .addHeader("Content-Type", "application/json")
            .setBody("{\"active\":false}"));

        mvc.perform(get("/api/orders/123")
                .header(HttpHeaders.AUTHORIZATION,
                    "Bearer AT_TEST_EXPIRED"))
            .andExpect(status().isUnauthorized());

        RecordedRequest request = asStub.takeRequest(2, TimeUnit.SECONDS);
        assertNotNull(request);
        assertEquals("POST", request.getMethod());
        assertEquals("/oauth2/introspect", request.getPath());
        assertTrue(request.getHeader("Authorization").startsWith("Basic "));
        assertTrue(request.getBody().readUtf8()
            .contains("token=AT_TEST_EXPIRED"));
    }

    @AfterAll
    static void stopServer() throws IOException {
        asStub.shutdown();
    }
}
```

**Đây là một integration test template**, cần controller/route, SecurityFilterChain và data fixtures thực của dự án. Nó xác minh outbound HTTP `POST`, RS caller Basic credential và API status. Với một stub dùng chung nhiều test chạy song song, phải **isolate server/queue per test class hoặc tắt parallel execution** để không nhầm response. `MockWebServer` ở test loopback có thể dùng HTTP khi môi trường CI cách ly; production AS phải sử dụng **TLS được xác minh**.

### 17.3. Kiểm tra controller **không chạy**

Assertion 401 là cần nhưng chưa đủ. Trong test thực, mock/spy service hoặc dùng mutation counter:

```text
arrange:
    orderService.getOrder() invocations = 0

perform:
    GET /api/orders/123 with expired bearer

assert:
    http_status == 401
    orderService.getOrder() invocations == 0
    database_read_of_protected_data == 0 (when instrumented)
```

Nếu controller được gọi rồi mới trả 401/403, hệ có thể đã lộ thông tin hoặc có side effect trước khi bị chặn. **Expired token phải bị từ chối trong authentication chain trước hành động nghiệp vụ**.

### 17.4. Một test AS stub `active:true` nhưng `exp` quá khứ

Ngoài test `active:false`, stub nên trả **payload mâu thuẫn**:

```json
{
  "active": true,
  "aud": "https://api.example.test/orders",
  "scope": "orders:read",
  "exp": 1893456000
}
```

Trong strict RS profile và với test clock **sau mốc `exp`**, `ExpirationGuardIntrospector` phải từ chối. Nếu tích hợp `Clock.fixed` cho test, không cần phụ thuộc năm/ngày hiện tại. **Test này cố ý mô phỏng AS sai contract** nhằm chứng minh defense in depth, không phải một phản hồi conformant của AS cho token hết hạn.

### 17.5. Test AS `401`, `429`, `500` và timeout riêng

Stub trả các HTTP status/transport errors để chứng minh **không cấp principal** và **không coi user token expired chỉ vì AS hỏng**. Việc outward API trả 503 hay 401 với custom exception tùy Spring Security filter handlers; nếu tổ chức cần `503 AUTH_DEPENDENCY_UNAVAILABLE`, phải cấu hình translation trong security layer và **test nguyên HTTP response**.

## 18. Vì sao `MockMvc opaqueToken()` không đủ?

Spring Security cung cấp `SecurityMockMvcRequestPostProcessors.opaqueToken()`:

```java
mvc.perform(get("/api/orders/123")
        .with(opaqueToken()
            .authorities(new SimpleGrantedAuthority("SCOPE_orders:read"))))
    .andExpect(status().isOk());
```

Đây là cách tiện để test **authorization** khi giả định authentication đã thành công. Nhưng:

1. Nó tạo một **authenticated principal giả** cho MVC test.
2. Nó **không nhất thiết gọi HTTP introspection**.
3. Nó **không tự chạy custom `ExpirationGuardIntrospector`** trên token giả.
4. Nó có thể cho controller đi tiếp dù attributes do test tạo có `exp` quá khứ.

Vì vậy **không được kết luận “expired opaque token được chặn” từ một test chỉ dùng `.with(opaqueToken())`**. Muốn kiểm tra real authentication, gửi **header `Authorization: Bearer` thật** qua filter chain và dùng AS stub như mục 17.

### 18.1. Cần test nào cho scope?

`opaqueToken()` vẫn hữu ích để test:

- Principal đã verified có `SCOPE_orders:read` được GET.
- Thiếu `SCOPE_orders:write` thì POST bị 403.
- Domain object/tenant checks xử lý principal như dự kiến.

Nhưng để chứng minh expiry, hãy test **AS → actual introspector → provider → filter → HTTP status**.

## 19. Test claim type converter: `Instant` hay epoch seconds?

Introspection JSON dùng numeric `exp`. Trong Spring Security, claims converter có thể chuẩn hóa thành `Instant` trước khi trả `OAuth2AuthenticatedPrincipal`. Custom mapper có thể giữ numeric `Long`, và điều này thay đổi theo implementation.

### 19.1. Contract test typed attributes

Sau một **HTTP introspection thành công** trong test environment:

```text
Given:
  AS returns active=true, exp=1893456300, aud=orders, scope=orders:read

Assert:
  principal.getAttribute("exp") has the expected typed representation
  principal expiration instant corresponds to Unix epoch seconds
  principal authorities contain SCOPE_orders:read
  principal aud matches Orders
```

Chỉ kiểm tra `principal.getAttribute("exp") != null` **không đủ**; token có thể đang lưu `"1893456300"` dưới dạng string hoặc milliseconds gây hiểu sai. Test exact type theo Spring version/claims converter và compare temporal value.

### 19.2. Các kiểu cần cố ý từ chối

```json
{"active":true,"exp":"2030-01-01T00:05:00Z"}
```

```json
{"active":true,"exp":1893456300000}
```

```json
{"active":true,"exp":1893456300.5}
```

```json
{"active":true,"exp":{}}
```

Nếu AS hỗ trợ một legacy ISO string profile, phải có **adapter đã version** và validator riêng. Không silently parse mọi dạng và coi bằng nhau. `exp` dạng float fractional hoặc quá lớn có thể gây rounding/overflow. Nếu protocol/client **không hỗ trợ fractional precision**, strict policy có thể reject ngay.

## 20. Test `iat`, `nbf` và lifetime policy bên cạnh `exp`

`iat` và `nbf` thường hỗ trợ kiểm soát timeline trong các token profiles, nhưng **RFC 7662 không bắt buộc mọi AS trả đủ cả ba fields**.

| Scenario | `iat` | `nbf` | `exp` | Hành vi policy |
|---|---|---|---|---|
| Token bình thường | t0 | t0 | t0+300s | Active trong khoảng cho phép |
| Token chưa đến hạn dùng | t0 | t0+60s | t0+300s | Chưa chấp nhận trước nbf nếu profile có nbf |
| Token phát hành trong tương lai | t0+1h | absent | t0+1h+300s | Reject/alert nếu issuer-clock skew vượt ngưỡng |
| Lifetime vượt policy | t0 | t0 | t0+24h | AS không cấp hoặc RS strict profile từ chối |
| `exp <= iat` | t0 | t0 | t0 | Reject hoặc token không có active window |
| `nbf >= exp` | t0 | t0+300s | t0+300s | Không có thời điểm hợp lệ để sử dụng |

Nếu hệ dùng `iat` hoặc `nbf` làm validation, cần test exact boundary và documented clock-skew tolerance **riêng**. **Đừng tự xem `iat` quá khứ là expired**; token hết hạn dựa trên `exp`/AS status/grant policies.

### 20.1. Leeway phải được định nghĩa rõ

Một số JWT validators cho phép skew (ví dụ vài chục giây) đối với exp/nbf, nhưng **opaque introspection không tự áp chính sách JWT leeway**. Nếu RS thêm tolerance cho một nguồn token, xác định rõ:

- Thành phần nào áp leeway (AS, RS guard, cache, gateway)?
- Leeway chỉ áp nbf/iat hay cả exp?
- Có cho token sau `exp` được dùng thêm không?
- Có làm vi phạm policy revoke-to-denial hoặc cache max TTL không?

**Đừng vô tình gia hạn token bằng cách cộng leeway nhiều lần qua AS, Gateway và RS**. Với security-sensitive API, strict `now < exp` dễ audit hơn, kết hợp clock sync/short timeout và error handling.

## 21. Mốc “kiểm tra expired” nằm ở thời điểm nào?

Một request có thể đến **ngay trước expiration** rồi xử lý sau thời điểm đó:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant R as Resource Server
    participant A as AS
    participant D as Database
    C->>R: Request arrives at T=exp-1s
    R->>A: Introspect before exp
    A-->>R: active=true
    R->>R: Authentication passes at exp-0.2s
    Note over R: Business processing lasts 3s
    R->>D: Transaction commit at exp+2.8s
    D-->>R: Commit succeeds
    R-->>C: Response
```

**Một authentication check tại ingress không tự động hủy giao dịch khi đồng hồ vượt `exp` ở giữa request.** Token expiration thường quyết định **việc chấp nhận credential tại thời điểm authentication**, không tự động terminate mọi request đã được authorized.

### 21.1. Policy cho thao tác nhạy cảm

Với payment transfer, thay đổi mật khẩu, cấp quyền admin hoặc export lớn, có thể yêu cầu:

- Recheck authorization gần **thời điểm commit**.
- Dùng transaction-specific authorization/signed approval hoặc step-up authentication.
- Bảo vệ idempotency và side-effect ordering.
- Chặn long-running action nếu token/state/permission không còn hợp lệ theo policy.

Đó là **application policy bổ sung**, không được suy Spring Security mặc định làm re-introspect giữa request.

### 21.2. Test request vượt expiration trong lúc chạy

Tách hai case:

1. **Expired trước authentication:** phải bị từ chối, controller không chạy.
2. **Hợp lệ khi authentication nhưng hết hạn trong lúc xử lý:** behavior tùy business contract; nếu yêu cầu revalidation, test điểm recheck ở service/transaction boundary, không kỳ vọng filter tự đánh giá lại.

## 22. Positive introspection cache: nguồn lỗi expired token nghiêm trọng

Một RS có thể cache `active:true` để giảm HTTP round-trip tới AS. RFC 7662 cho phép caching nhưng cảnh báo **security information có thể trở nên stale**, và nếu response có `exp` thì **không được cache vượt thời điểm expiration**.

### 22.1. Ví dụ lỗi: TTL 60 giây nhưng token còn 3 giây

```text
AS response at 00:04:57:
    active=true
    exp=00:05:00

RS positive cache:
    configured TTL = 60s
    naive cache expireAt = 00:05:57

Request at 00:05:20:
    cache hit active=true
    API accepts an expired token    # SECURITY BUG
```

**Cách đúng:** TTL dương phải bị chặn bởi thời gian còn lại của token.

```text
effective_positive_ttl =
    min(configured_cache_ttl,
        max(0, token_exp - current_trusted_time))
```

Trong ví dụ, cache tối đa **3 giây**, không phải 60 giây.

### 22.2. Bộ test cache theo timeline

| AS verify lúc | Token `exp` | Config TTL | Cache valid đến tối đa | Request sau đó |
|---|---|---|---|---|
| 00:00:00 | 00:05:00 | 10 s | 00:00:10 | Cache miss sau 10 s |
| 00:04:57 | 00:05:00 | 10 s | **00:05:00** | Không dùng từ `exp` trở đi |
| 00:04:59.999 | 00:05:00 | 5 s | 00:05:00 | Không dùng sau 1 ms |
| 00:05:00 | 00:05:00 | 5 s | Không insert | Expired |
| 00:05:01 | 00:05:00 | 5 s | Không insert | Expired |
| 00:00:00 | Không có `exp` | 5 s | Theo RS contract | Không cache vô hạn |

**Không cố định cache TTL bằng cấu hình 10 giây rồi tin nó an toàn cho mọi token**. Lifetime mỗi token có thể khác nhau và còn giảm theo thời gian.

### 22.3. Khác nhau giữa cache metadata và authentication context

Cache metadata `active:true` không tự bảo đảm:

- Token còn chưa hết hạn tại **request hiện tại**.
- Scope/audience/tenant vẫn đúng theo policy mới.
- Token chưa bị revoke.
- Sender proof/mTLS certificate của **request hiện tại** hợp lệ.
- Object/tenant ownership của resource vẫn đúng.

**RS phải thực thi các guards sau cache hit** ở mức cần thiết, không cho phép cache trở thành một đường bỏ qua toàn bộ authentication/authorization.

## 23. Java: chính sách tính TTL cho positive cache

Một pure function dễ kiểm thử:

```java
package com.example.orders.security;

import java.time.Duration;
import java.time.Instant;
import java.util.Objects;

public final class PositiveCacheTtl {
    private PositiveCacheTtl() {}

    public static Duration compute(
            Instant now,
            Instant expiresAt,
            Duration configuredMaximum,
            Duration safetyMargin) {
        Objects.requireNonNull(now);
        Objects.requireNonNull(expiresAt);
        Objects.requireNonNull(configuredMaximum);
        Objects.requireNonNull(safetyMargin);

        if (configuredMaximum.isNegative()
                || safetyMargin.isNegative()) {
            throw new IllegalArgumentException("Negative cache policy");
        }
        if (!expiresAt.isAfter(now)) {
            return Duration.ZERO;
        }
        Duration remaining =
            Duration.between(now, expiresAt).minus(safetyMargin);

        if (remaining.isNegative() || remaining.isZero()) {
            return Duration.ZERO;
        }
        return remaining.compareTo(configuredMaximum) < 0
            ? remaining
            : configuredMaximum;
    }
}
```

**`safetyMargin` là lựa chọn bảo thủ**: có thể giảm TTL thêm một khoảng để phòng mạng trễ, clock skew hoặc processing delay, **không kéo dài** TTL. Đặt margin dựa trên threat model và sync observability, không sao chép một con số không rõ. Nếu `exp` là bắt buộc theo profile nhưng thiếu/invalid, **không cache** và thông thường cũng reject token theo contract.

### 23.1. JUnit kiểm tra TTL boundary

```java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Duration;
import java.time.Instant;
import org.junit.jupiter.api.Test;

class PositiveCacheTtlTest {

    private static final Instant NOW =
        Instant.parse("2030-01-01T00:00:00Z");

    @Test
    void capsPositiveCacheToTokenRemainingLifetime() {
        assertEquals(Duration.ofSeconds(2),
            PositiveCacheTtl.compute(
                NOW, NOW.plusSeconds(2),
                Duration.ofSeconds(20), Duration.ZERO));
    }

    @Test
    void neverCachesAtOrAfterExpiration() {
        assertEquals(Duration.ZERO,
            PositiveCacheTtl.compute(
                NOW, NOW, Duration.ofSeconds(20), Duration.ZERO));
        assertEquals(Duration.ZERO,
            PositiveCacheTtl.compute(
                NOW, NOW.minusSeconds(1),
                Duration.ofSeconds(20), Duration.ZERO));
    }

    @Test
    void marginNeverExtendsTokenLifetime() {
        assertEquals(Duration.ofSeconds(1),
            PositiveCacheTtl.compute(
                NOW, NOW.plusSeconds(3),
                Duration.ofSeconds(20), Duration.ofSeconds(2)));
    }

    @Test
    void configuredTtlCanBeShorterThanTokenLifetime() {
        assertEquals(Duration.ofSeconds(5),
            PositiveCacheTtl.compute(
                NOW, NOW.plusHours(1),
                Duration.ofSeconds(5), Duration.ZERO));
    }
}
```

### 23.2. Pure function không thay runtime cache testing

Test trên chứng minh **công thức**, chưa chứng minh Caffeine/Redis/custom cache đang dùng đúng TTL. Với runtime cache, cần test:

1. Insert **only validated positive metadata**.
2. Cache hit ngay trước exp không bỏ qua security guard.
3. Sau effective TTL, cache miss **và gọi AS lại** khi policy yêu cầu.
4. Không serve-stale khi AS 429/timeout.
5. Invalidation sau revocation/security epoch update.
6. Multi-pod distributed cache/Redis TTL không vượt `exp`.

### 23.3. `TTL=0` phải hiểu là không cache, không phải “cache forever”

Một số thư viện cache có semantics riêng cho TTL 0 hoặc âm. Không dùng `Duration.ZERO` tùy tiện nếu thư viện hiểu là “no expiration”. Khi compute trả zero, **bỏ qua insertion**; test adapter của từng cache backend để bảo đảm.

## 24. Clock cho token khác clock cho cache TTL

**Clock wall time** (`Instant.now(clock)`) biểu diễn mốc `exp`; **monotonic ticker** đo elapsed duration của cache TTL. Nếu NTP chỉnh đồng hồ hệ điều hành lùi vài giây, cache timer dựa `System.currentTimeMillis()` có thể bị kéo dài ngoài ý muốn.

### 24.1. Bốn loại thời gian cần tách

| Loại | Cơ sở | Test |
|---|---|---|
| Token absolute expiration | `Instant`/epoch seconds | `Clock.fixed` hoặc test AS clock |
| Cache TTL elapsed | Monotonic time / cache backend expiry | Fake ticker hoặc cache test hooks |
| HTTP timeouts | Monotonic elapsed/deadline | Mock HTTP delays, bounded waits |
| User-visible countdown | Client wall clock | UI timer tests, không làm authorization |

### 24.2. Test clock RS chậm hơn AS

```text
AS clock = 00:05:01  (AT expired at 00:05:00)
RS clock = 00:04:56  (behind by 5 seconds)

AS replies active=false => RS must reject.
```

**Không được dùng clock của RS để “phục hồi” token khi AS đã nói inactive.** Ngay cả khi RS strict guard thấy `exp` còn tương lai theo clock chậm, nguồn introspection đã từ chối.

### 24.3. Test clock RS nhanh hơn AS

```text
AS clock = 00:04:58
RS clock = 00:05:03
AS may reply active=true before exp.
RS strict guard sees exp in past and rejects.
```

Điều đó có thể tạo **false rejection** do skew, nhưng không cấp quyền quá hạn. Giải pháp vận hành là clock synchronization/health alerts và policy thống nhất, **không tự động cộng leeway lớn để chữa tạm**.

### 24.4. Test clock nhảy trong lúc cache đang sống

Thử:

1. Token exp = t0+10s.
2. RS cache verified response với TTL đã giới hạn 10s.
3. Advance fake **monotonic** time 6s, cache còn hạn.
4. Thay wall clock lùi 60s, kiểm tra cache **không tự sống thêm 60s**.
5. Advance fake monotonic thêm 4s, cache entry phải hết.

Nếu cache dùng Redis server TTL thay vì Java local ticker, test trên Redis/test clock của backend; không giả định một fake Clock trong JUnit tự điều khiển Redis TTL thật.

## 25. Cache stampede ngay lúc token hết hạn

```mermaid
sequenceDiagram
    participant C as 50 Client Requests
    participant R as Resource Server
    participant K as Positive Cache
    participant A as Authorization Server
    C->>R: Same AT1 near exp
    R->>K: Cache lookup
    K-->>R: Entry expires
    R->>A: Introspect AT1 (single-flight leader)
    A-->>R: active=false
    R-->>C: All waiting requests rejected
```

Nếu không có **single-flight**, 50 requests có thể tạo 50 introspection calls, và một AS chậm khiến RS cạn threads. Nếu có single-flight:

- Chỉ coalesce **cùng token/issuer/resource/policy context**.
- Followers không bypass expiration check.
- Cả leader và follower không được dùng stale positive cache quá TTL.
- Leader nhận `active:false` → tất cả followers reject, không “fallback active”.
- Leader nhận 429/timeout → followers nhận dependency failure theo policy, không gắn token invalid nếu chưa có verdict.
- Bounded waiting và cleanup in-flight entry khi timeout/cancellation.

**Single-flight không làm token hết hạn có thêm quyền**; nó chỉ giảm duplicate remote calls.

## 26. Negative caching của `active:false`

AS có thể trả `active:false` vì expired token, revoked token, unknown token hoặc introspection caller không được biết token đó. **RS thường không được biết lý do chính xác từ RFC response**.

### 26.1. Khi nào negative cache có ích?

Nếu một client lỗi liên tục gửi cùng expired AT, một negative cache có TTL ngắn có thể giảm tải AS. Nhưng cần risk review:

| Tình huống | Rủi ro |
|---|---|
| Token đã expired không bao giờ hồi sinh | Negative cache có thể ít rủi ro nếu AS state semantics đảm bảo |
| AS replica lag khiến AT mới vừa cấp tạm `active:false` | Negative cache lâu làm valid token bị từ chối thêm |
| AS caller policy thay đổi | Một RS bị deny rồi sau đó được cấp quyền; negative cache có thể stale |
| Client liên tục gửi random tokens khác nhau | Per-token negative cache gây unbounded keys nhưng không có hits |
| HTTP 429/timeout | **Không phải inactive verdict**, không negative-cache như `active:false` |

### 26.2. Test negative cache không lẫn lỗi HTTP

```text
AS HTTP 200 {"active":false}
    => token verdict is inactive
    => optional bounded negative cache, per policy

AS HTTP 429 / 503 / timeout
    => no token verdict
    => NO negative cache entry "invalid_token"
```

**Không cache mọi exception dưới cùng key `invalid_token`**. Nếu không, outage của AS sẽ khiến client hợp lệ bị từ chối lâu cả sau khi AS phục hồi.

### 26.3. Cache key tránh security context confusion

Ngoài fingerprint token, có thể cần issuer, RS introspection caller ID, expected audience/tenant context và parser/policy version. Không dùng raw bearer token làm Redis key/log. Một cache entry được xác minh ở Orders không nên tự chuyển thành principal hợp lệ ở Payments.

## 27. Revocation và expiration phải kiểm thử phối hợp

```text
AT1 iat=t0, exp=t0+10m
AT2 iat=t0, exp=t0+10m

At t0+2m:
  AS revokes AT1 only
  AT2 remains ACTIVE (if distinct grants/policy permit)

At t0+10m:
  both AT1 and AT2 expired by time
```

| Test | AS state | Kỳ vọng |
|---|---|---|
| AT1 trước revoke | Active, chưa expired | Có thể `active:true` |
| AT1 sau revoke nhưng trước exp | Revoked | `active:false` |
| AT2 cùng lúc | Active, chưa exp | Có thể `active:true` |
| AT2 tại exp | Expired | `active:false` |
| Grant-wide revoke | Mọi AT thuộc grant | `active:false` theo AS policy |
| Disabled client/user/session | State thay đổi trước exp | `active:false` nếu AS contract áp disable vào AT |

**Expiration không thay thế revocation.** Mặt khác, test revoked AT không chứng minh thuật toán **time boundary** vì token có thể inactive từ nguyên nhân khác; cần cả hai nhóm test.

### 27.1. Revocation-to-denial khi cache bật

Giả sử RS positive cache 5 giây còn hạn:

```text
t0   AS says active=true for AT1
t1   AS revokes AT1
t2   RS receives AT1, cache hit within approved TTL
t5   RS cache expires, re-introspects -> active=false
```

Khi đã chấp nhận positive cache, có thể tồn tại **revocation window**. Test phải đo **từ thời điểm revoke đến mọi RS từ chối**, so với policy/SLO; không tuyên bố “opaque token revoke tức thì” khi cache stale.

### 27.2. Không để stale cache kéo dài token đã expired

Ngay cả khi revoke event bị chậm, **`exp` là giới hạn trên của positive cache theo RFC 7662** nếu response có. Test token exp trước cache TTL để bảo đảm không kéo dài khỏi expiry.

## 28. Refresh token không kéo dài lifetime của access token cũ

Client có thể có refresh token để xin access token mới:

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant AS as Authorization Server
    participant R as Resource Server
    C->>R: Bearer AT_OLD (expired)
    R->>AS: Introspect AT_OLD
    AS-->>R: active=false
    R-->>C: 401 invalid_token
    C->>AS: Refresh grant with RT (if allowed)
    AS-->>C: AT_NEW, optional rotated RT
    C->>R: Bearer AT_NEW
    R->>AS: Introspect AT_NEW
    AS-->>R: active=true (correct aud/scope)
    R-->>C: Authorized response
```

**AT_OLD vẫn expired** sau khi client refresh thành công. RS không được tái kích hoạt AT cũ dựa vào cùng `sub`, cùng grant hoặc client session chưa logout.

### 28.1. Test client refresh coordination

1. Gửi AT hết hạn, API trả `401 invalid_token`.
2. Client được phép sử dụng RT hợp lệ để xin AT mới.
3. Nếu nhiều requests cùng nhận 401, client nên **coalesce refresh** thay vì gửi nhiều refresh grant requests đồng thời.
4. Retry protected request **bằng AT mới**, không bằng AT cũ.
5. Nếu RT expired/revoked/rotated, client xử lý theo policy (login lại/consent), **không retry vô hạn**.
6. Kiểm tra audience/scope của AT mới; không lấy AT cho Orders để retry Payments.
7. Với non-idempotent operations, bảo vệ idempotency và side-effect state; không retry POST một cách mù quáng.

### 28.2. `expires_in` của RT và AT không nhất thiết giống nhau

Access token có thể hết hạn sau 5 phút, refresh token còn dùng được nhiều giờ/ngày hoặc bị rotate/revoke theo AS policy. Không dùng **RT expiry** để cho rằng **AT expiry** đã được gia hạn.

## 29. Expiration trong multi-tenant/multiple-resource-servers

Một AS có thể cấp các opaque AT audience-bound:

```text
AT_ORDERS:
  aud = orders-api
  tenant_id = blue
  exp = 00:05

AT_PAYMENTS:
  aud = payments-api
  tenant_id = blue
  exp = 00:02
```

Ngay cả khi cùng `sub` và cùng tenant:

- Expiration **theo từng AT**, không theo session ID chung.
- Orders không dùng response cache của Payments.
- Payments không chấp nhận `AT_ORDERS` chỉ vì token đó còn hạn.
- Một tenant role bị hạ có thể revoke AT trước expiry.
- Multi-AS issuer namespace và AS caller credentials phải được tách đúng.

**Test cross-resource:** token Payments hết hạn, token Orders còn hạn, nhưng Payments phải từ chối token Orders dù chưa expired; ngược lại token Orders hết hạn không được “cứu” bằng verified principal Payments.

## 30. Sender-constrained token tại ranh giới expiration

Một DPoP-bound opaque AT hoặc mTLS certificate-bound AT có thể có `cnf` metadata. Hết hạn vẫn phải chặn, và còn hạn vẫn phải verify sender proof/cert.

| Trạng thái | Token clock | DPoP/mTLS proof | Kỳ vọng |
|---|---|---|---|
| AT expired | `now >= exp` | Proof hợp lệ | **Reject** |
| AT còn hạn | `now < exp` | Proof sai key/cert | **Reject** |
| AT còn hạn | `now < exp` | DPoP `jti` replay | **Reject** |
| AT còn hạn | `now < exp` | Proof hợp lệ và aud/scope đúng | Có thể tiếp tục domain auth |

**Không dùng proof hợp lệ để vượt qua expiration**, và không dùng `cnf` đã cache để thay proof verification cho request mới. Với DPoP (RFC 9449), test `htm`/`htu`/`iat`/`jti`/`ath` và nonce theo profile; với mTLS (RFC 8705), test thumbprint client certificate.

## 31. AS token store: record còn tồn tại không nghĩa là còn active

Một datastore có thể vẫn giữ token record **sau `expires_at`** vì cleanup chạy theo batch/TTL asynchronous. Đây là chuyện bình thường về storage, nhưng **không được dùng sự tồn tại của record làm quyết định authentication**.

### 31.1. Sự cố thường gặp

```text
Token record:
  key = HMAC(AT1)
  state = ACTIVE
  expires_at = 00:05

Store cleanup job runs every 10 minutes.

At 00:07:
  record still exists in DB
  bad AS code: record != null && state == ACTIVE -> active=true
```

**Đúng:** evaluator phải so `expires_at` với AS trusted time ở mỗi quyết định mới, dù record chưa bị xóa. Cleanup chỉ tiết kiệm tài nguyên, **không phải nguồn quyết định thời hạn**.

### 31.2. Test datastore expiration riêng với HTTP

1. Tạo token record với `expires_at=t0+60s`.
2. Advance AS test clock đến t0+60s nhưng **không chạy cleanup**.
3. Assert evaluator/introspection trả inactive.
4. Chạy cleanup; assert vẫn inactive.
5. Restore backup chứa record cũ; assert vẫn inactive do check exp.
6. Nếu có grant/session/revocation state, assert restore không làm revoked token active lại.

### 31.3. Redis TTL không thay kiểm tra exp tuyệt đối

Nếu lưu `tokenKey → metadata` với Redis `EXPIRE`, Redis có thể xóa key vào thời điểm cài TTL, nhưng thao tác xóa/eviction/replication là cơ chế storage. AS vẫn phải kiểm tra **metadata `exp`/grant state** nếu record còn hoặc được phục hồi từ replica/snapshot. Test replica lag, failover và clock offsets khi tính TTL.

## 32. Fault injection: khi AS chậm hoặc không phản hồi

Một request mang opaque AT đã expired có thể gặp AS outage **trước khi RS nhận `active:false`**. Khi đó RS **chưa có bằng chứng token đang active**, dù client nói “token chỉ vừa hết hạn”.

### 32.1. Ma trận lỗi transport

| AS behavior | Điều RS thực sự biết | Hành vi an toàn |
|---|---|---|
| `200 active:false` | Token không active theo AS/caller policy | Reject bearer; thường `401 invalid_token` |
| `200 active:true` + valid claims | Token active theo AS tại thời điểm đó | Tiếp tục exp/aud/scope/domain policy |
| `200 active:true` + expired `exp` | Inconsistent response / strict profile failed | Reject; alert schema/AS bug |
| AS HTTP 401 | RS caller credential sai/bị chặn | Fail closed; integration alert |
| AS HTTP 403 | RS caller không đủ quyền introspect | Fail closed; kiểm tra AS policy |
| AS HTTP 429 | AS/caller rate-limited | Fail closed; bounded retry/fallback error |
| AS HTTP 500/503 | AS không khỏe | Fail closed; không infer token invalid |
| Connect/read timeout | Không có verified verdict | Fail closed |
| TLS certificate failure | Không thể xác minh danh tính AS | Fail closed, không tắt TLS verification |
| Malformed JSON | Không thể tin response | Fail closed |
| JSON `active:"true"` | Sai schema | Không ép kiểu thành success |
| Response quá lớn | Resource exhaustion risk | Size/depth limit, reject |

**Đừng bắt mọi exception rồi trả principal cũ từ cache đã quá TTL.** AS outage không làm token “tự gia hạn”.

### 32.2. Retry đúng lúc token hết hạn

Giả sử initial AS call tại `t=exp-0.1s` bị HTTP 429; retry sau backoff tại `t=exp+0.2s`:

```mermaid
sequenceDiagram
    autonumber
    participant R as Resource Server
    participant A as Authorization Server
    R->>A: Introspect AT1 at exp-100ms
    A-->>R: HTTP 429 Retry-After
    Note over R: Bounded backoff + jitter
    R->>A: Retry introspection at exp+200ms
    A-->>R: HTTP 200 active=false
    R-->>R: Do not authenticate AT1
```

Nếu retry budget hết trước khi lấy verdict, **fail closed**. Không dùng giả định “AT có lẽ còn hạn ở lần đầu” để chấp nhận ở lần sau.

### 32.3. Test `Retry-After`

HTTP `429` có thể kèm `Retry-After` theo RFC 6585/9110. Nó có thể là số giây hoặc HTTP-date. Test:

- `Retry-After: 1` nhưng request remaining deadline 100 ms → không chờ 1 giây trong servlet thread.
- `Retry-After` thiếu → fallback backoff có giới hạn hoặc fail-fast.
- `Retry-After: 120` → không giữ hàng trăm threads trong 2 phút.
- HTTP-date hợp lệ/không hợp lệ → parse/giới hạn an toàn.
- Nhiều RS replicas nhận 429 cùng lúc → jitter, global retry quota, không retry storm.

**Retry-After không xác nhận token active và không thay `exp`**. Mỗi retry HTTP attempt phải tính vào quota AS.

## 33. Rate limiting và token spraying với expired AT

Một client lỗi hoặc attacker có thể spam token hết hạn/chuỗi ngẫu nhiên:

```text
Client sends 10,000 requests/s with distinct Bearer strings.
No cache hits.
RS naively calls AS 10,000 times/s.
AS store overloaded.
```

**Một test expiration pass chưa chắc hệ có resilience**. Cần đồng thời:

- Gateway rate limit và giới hạn độ dài Authorization header.
- RS outbound introspection quota/burst và concurrency bulkhead.
- AS caller/global rate limits trước token-store lookup.
- Bounded connection/read timeout, retry budgets và jitter.
- Single-flight với cùng token/context (không giúp unique random tokens).
- Metric phân biệt **AS active:false** với **AS 429/5xx**.
- Không tạo một cache/Redis key vĩnh viễn cho mỗi raw token chưa xác minh.

### 33.1. Case test rất cụ thể

```text
Given:
  RS max outbound introspection attempts = 100/s
  AS fixture returns active=false for all expired tokens

When:
  send 1000 unique expired/invalid tokens in one second

Expect:
  AS outbound attempts do not exceed configured burst/rate envelope
  no request obtains authenticated principal
  RS memory/threads remain bounded
  rejected requests have safe status/error policy
```

Đây là **test plan**, thông số `100/s` và `1000` chỉ minh họa. Nếu có Redis/global quota, kiểm thử tổng trên nhiều RS replicas, không chỉ một instance.

## 34. Multi-instance và multi-region expiration

Ở production, không phải mọi RS/AS có cùng clock, token store replication latency hoặc cache TTL. Một test trên một pod không đủ để khẳng định expiration nhất quán.

### 34.1. Những trường hợp cần fault test

| Điều kiện phân tán | Kỳ vọng |
|---|---|
| RS-A clock đúng, RS-B chậm 5s | Sau AS `active:false`, cả hai deny |
| AS-A đã đến exp, AS-B clock chậm | Không cấp quyền quá mức SLO; alert clock skew, kiểm tra AS semantics |
| AS region-B replica lag token issued state | Không hiểu inactive tạm thời là expired vĩnh viễn |
| Token store failover/restore backup | Record tồn tại nhưng `exp` quá khứ vẫn inactive |
| RS cache ở node A hết TTL, B còn metadata | B không dùng positive cache qua `exp` |
| Shared Redis cache TTL sai đơn vị | Integration test phát hiện entry còn quá exp |
| Concurrent requests lúc exp | Không tạo mới Authentication sau expiry boundary |
| AS CDN/proxy cache introspection | Không trả cached `active:true` quá expiration/policy |
| Rolling restart cache cold | Không dùng stale snapshot để cải thiện availability |

### 34.2. Phân biệt AS clock drift và replication lag

Nếu AS region A trả `active:false` còn region B trả `active:true` cho cùng token sau expiry, cần điều tra:

- B có **đồng hồ chậm** không?
- B có **token store/cache record stale** không?
- B có **policy khác** hay đang chạy code version cũ?
- Có failover tới backup chứa `exp`/grant state sai không?
- AS có dùng **server-local timezone** thay epoch absolute không?

Chỉ nhìn HTTP status `200` không phát hiện vì **cả hai đều trả 200**; phải so `active` và fixture timestamp qua các regions.

### 34.3. Test NTP jump và clock health

Đặt monitor cho skew giữa nodes và authoritative time; test RS clock nhanh/chậm bằng **injectable clocks hoặc isolated containers**, không thay giờ hệ thống shared CI. Nếu phát hiện skew vượt risk threshold, alert và có thể fail closed các thao tác nhạy cảm. Không cố sửa bằng leeway lớn tùy tiện.

## 35. Expiration và các giao dịch chạy lâu

Một đơn hàng có thể bắt đầu xử lý trước exp nhưng kết thúc sau exp. Không tự coi đây là bypass nếu **authentication được phép tại thời điểm ingress**; cần định nghĩa policy theo hành động.

### 35.1. Ba loại contract

| Loại thao tác | Contract khả thi | Cách test |
|---|---|---|
| Read API nhanh | Auth tại ingress, request xử lý bình thường | Expired trước ingress phải reject |
| Long-running report | Enqueue khi authorized; worker dùng service identity và re-check theo policy | Test enqueue/execute qua exp |
| Financial/admin mutation | Step-up/short-lived transaction approval và revalidation gần commit | Test exp ngay trước commit |

**Không dùng raw user AT lưu dài hạn trong queue** để worker thực hiện sau khi token đã expired. Đưa event context tối thiểu và service-authenticated authorization theo domain policy.

### 35.2. Độ trễ AS khiến token hết hạn giữa introspection và principal creation

Nếu AS bắt đầu kiểm tra khi còn hạn nhưng response đến RS sau exp:

```text
AS evaluates at exp-50ms => active=true
Network delayed 200ms
RS receives response at exp+150ms
```

Với strict RS guard `now >= exp`, RS **từ chối**, tránh sử dụng verdict cũ khi principal mới chuẩn bị được tạo. Nếu chỉ tin `active:true`, behavior khác có thể xảy ra; test và quyết định rõ theo contract AS–RS.

### 35.3. Nếu token còn hạn ở thời điểm AS introspection nhưng đã hết hạn tại controller

Không mặc định filter thực hiện lần kiểm tra `exp` thứ hai trước controller. Nếu yêu cầu không có hành động nào thực thi sau expiry, phải có **domain authorization at action/commit point**. Đừng dùng test đơn lẻ rồi tuyên bố Spring Security mặc định có transaction-level expiry enforcement.

## 36. Quy trình test expiration cho một OAuth client

Client không nên liên tục gửi expired AT để “thử xem server cho qua”:

1. Nhận `access_token` + `expires_in` từ AS.
2. Lưu AT an toàn theo resource/audience/tenant context; không để lộ trong URL/logs.
3. Khi gần hết hạn, có thể chủ động refresh theo contract/UX, dùng safety margin không làm token dài hơn.
4. Nếu API trả `401 invalid_token`, ngừng dùng AT cũ và có thể thử token refresh một lần theo retry policy.
5. Refresh token grant có thể bị từ chối do RT expired/revoked/rotated, cần xử lý đúng.
6. Retry request bằng **AT mới**, kiểm tra audience/scope đúng API.
7. Nếu API trả AS dependency busy theo status như `503`, đừng mặc nhiên refresh/login lại; dùng backoff/UX thông báo phù hợp.
8. Với request không idempotent, cân nhắc idempotency keys và trạng thái đã commit trước khi retry.

### 36.1. Test client đồng thời

```text
Five requests receive 401 invalid_token at same time.
Client has one valid RT.

Expected:
  one coordinated refresh operation (when client SDK supports it)
  remaining requests wait within bounded budget
  all retry with same newly issued AT or fail safely
  no reuse of expired AT
```

**Đây là hành vi của client SDK được thiết kế**, không phải OAuth 2.0 bắt buộc phải dùng single-flight. Test theo SDK/runtime thực tế; refresh token rotation có thể khiến refresh đồng thời làm RT bị reuse và AS revoke grant family.

## 37. Test không lộ dữ liệu khi token expired

Một test bảo mật không chỉ assert `401`. Cần xác minh:

- Protected controller/service **không được gọi** khi authentication fail.
- Không có DB write, object read, export file, queue publish, webhook trigger hay payment charge.
- Response không chứa user/tenant metadata từ expired token.
- `WWW-Authenticate` không in raw AT hoặc AS client secret.
- Logs/APM không ghi `Authorization` header, introspection form `token=...` hoặc full AS response.
- Metrics không gắn token/subject/email làm label có cardinality cao.
- Audit phân biệt `TOKEN_INACTIVE` và `AS_UNAVAILABLE` mà không cần lộ danh tính user từ token không verified.

### 37.1. Test “token sentinel”

Trong staging, gửi một chuỗi test có dấu nhận dạng (không phải token thật), ví dụ:

```text
AT_TEST_SENTINEL_DO_NOT_LOG_9F24
```

Sau khi test expired token, kiểm tra **logs/traces/error response** không chứa chuỗi sentinel. Đây là cách phát hiện accidental bearer credential logging; đừng dùng token thực trong test leak scan.

## 38. Ma trận kiểm thử expiration đầy đủ

Ma trận này tách rõ **AS-owned expiration logic**, **RS strict guard**, **HTTP integration** và **cache/distributed policy**. Một case có thể yêu cầu nhiều test layers.

| Trường hợp | Đầu vào / hoàn cảnh | Kỳ vọng bảo mật |
|---|---|---|
| Token mới cấp | `now=iat`, `exp=iat+300s` | Active nếu grants/policies đạt |
| Token còn 1 giây | `now=exp-1s` | Còn trong lifetime |
| Token còn 1 ns | `now=exp-1ns` | Còn lifetime theo Instant test |
| **Token đúng exp** | **`now=exp`** | **Expired, reject** |
| Token quá hạn 1 ns | `now=exp+1ns` | Expired, reject |
| Token quá hạn 1 phút | `now=exp+60s` | Expired, reject |
| Token quá hạn 1 ngày | `now=exp+24h` | Expired, reject |
| Token lifetime 0 | `exp=iat` | Không có thời điểm active |
| Token lifetime âm | `exp<iat` | Reject issuance/policy |
| Token exp gần trước epoch | Epoch seconds âm | Parse đúng timeline hoặc reject theo contract |
| Timezone server đổi | Asia/Ho_Chi_Minh ↔ UTC | Exp epoch không thay đổi |
| Daylight saving transition | Local timezone có DST | Không làm thay absolute `Instant` |
| Epoch seconds 64-bit | Time năm 2038 trở đi | Không overflow Int32 |
| Epoch milliseconds nhầm seconds | 13-digit `exp` | Strict guard/max policy reject |
| Exp string | `"1893456300"` | Reject theo strict contract |
| Exp ISO string | `"2030-01-01T00:05:00Z"` | Reject nếu chưa có versioned adapter |
| Exp fractional numeric | `1893456300.5` | Không silently round ngoài contract |
| Exp null | `null` | Reject trong strict profile |
| Exp missing | Không có `exp` | Strict RS reject; AS-driven profile áp policy riêng |
| Exp Map/List | Sai type | Reject |
| Exp quá xa tương lai | +30 năm | Reject nếu max remaining-lifetime policy cấm |
| Exp long overflow | Seconds cực lớn | Không crash; fail closed |
| Iat rất xa tương lai | `iat > now + allowedSkew` | Reject/alert nếu profile yêu cầu |
| Nbf tương lai | `now < nbf` | Reject nếu AS profile enforce |
| Nbf equals exp | Không có khoảng sử dụng | Không cấp active window |
| Active missing | JSON thiếu `active` | RFC response invalid, reject |
| Active string | `"active":"true"` | Reject schema, không ép kiểu |
| Active number | `"active":1` | Reject schema |
| Active false | HTTP 200 JSON Boolean false | Không tạo Authentication |
| Active true before exp | Token/grant/RS caller hợp lệ | Tiếp tục aud/scope/object checks |
| Active true after exp | AS trả metadata mâu thuẫn | RS strict guard reject/alert |
| Active false trước exp | Token đã revoked/AS caller không được biết | Reject; không giả định nguyên nhân expired |
| Token store record tồn tại sau exp | Cleanup job chậm | AS vẫn trả inactive |
| Token store deleted before expected expiry | TTL sai / storage bug | Không tự tạo active; diagnose |
| Grant revoked trước exp | Exp còn tương lai | AS trả inactive theo policy |
| Client disabled trước exp | Client access policy | AS trả inactive nếu state policy áp dụng |
| Subject/session disabled trước exp | Account security state | AS trả inactive theo policy |
| Wrong token type | Refresh token/ID token gửi RS | Không nhận làm access token |
| AS introspection caller đúng | Authenticated RS identity | AS có thể trả active metadata |
| AS introspection caller sai secret | HTTP 401 | Fail closed, không gán user AT expired |
| AS introspection caller thiếu quyền | HTTP 403 / `active:false` theo contract | Không cấp principal |
| AS HTTP 429 | Rate limit | Không suy token active hoặc expired |
| AS HTTP 500/503 | Dependency failure | Fail closed |
| AS connection timeout | Không có verdict | Fail closed, release resources |
| AS TLS trust failure | Không xác minh được AS | Fail closed, không disable TLS |
| AS JSON malformed | Không parse đáng tin | Reject/contract failure |
| AS response body quá lớn | Memory exhaustion attempt | Reject có size/depth limits |
| Bearer thiếu trên private route | Không AT | 401/challenge theo filter policy |
| Bearer expired trên private route | Introspection inactive | 401 invalid_token |
| Bearer expired với correct scope | `orders:read` | Vẫn 401; không đi vào controller |
| Bearer active sai scope | `orders:read` gọi POST | 403 theo authorization policy |
| Bearer active sai aud | Payments AT tại Orders | Reject audience |
| Bearer active sai tenant | Blue AT với Red object | Deny object/tenant |
| Request active lúc ingress, expired giữa processing | Long request | Theo contract, không giả định auto cancel |
| Transaction-specific recheck | High-risk action | Fail nếu policy yêu cầu valid tại commit |
| Cache insertion lúc exp | TTL compute = 0 | Không cache positive |
| Cache TTL lớn hơn token lifetime | `TTL=60s`, còn hạn 2s | Effective TTL ≤2s |
| Cache TTL nhỏ hơn lifetime | `TTL=3s`, còn hạn 60s | Effective TTL ≤3s |
| Cache TTL bằng 0 | Adapter có special zero semantics | Không insert/không cache forever |
| Cache hit đúng trước exp | Entry đã verified và còn TTL | Có thể dùng theo policy |
| Cache hit đúng exp | Entry expiration boundary | Không được dùng |
| Cache hit sau exp | Stale data | Reject/revalidate; không phục vụ |
| Cache hit khi AS đã revoke | TTL chưa hết | Đo revoke-to-denial SLA, không hứa instant |
| AS timeout sau cache TTL | Stale positive | Không serve stale |
| Cache clock lùi 30s | NTP adjustment | Monotonic TTL không kéo dài |
| Cache clock tiến 30s | NTP adjustment | Không cấp thêm quyền |
| Redis TTL seconds/milliseconds mismatch | Sai đơn vị | Không cache quá exp |
| Negative cache active:false | AS trả inactive | Theo bounded negative TTL policy |
| AS 429 bị negative-cache | Lỗi phân loại | Không được coi token invalid |
| AS replica vừa phát hành AT | Replica lag inactive tạm | Không negative cache dài quá policy |
| 50 requests cùng AT gần expiry | Cache stampede | Single-flight không bypass expiration |
| 1000 unique expired AT | Token spraying | Quota/bulkhead giữ AS/RS an toàn |
| Two RS pods, clocks lệch | Before/after exp | Sau AS inactive, cả hai deny |
| AS region backup lag | Replica stale active | Giới hạn inconsistency, alert, fail closed theo policy |
| AS restore expired record | Old snapshot chứa ACTIVE | AS vẫn check exp |
| Cache shared Orders/Payments | Same token key wrong context | Không tái sử dụng principal sai audience |
| Refresh RT thành công | AT_OLD expired, AT_NEW issued | AT_OLD vẫn expired |
| Refresh RT bị revoked | Client xin mới thất bại | Không dùng lại AT cũ |
| 5 concurrent refreshes | RT rotation enabled | Client coordination tránh reuse storm |
| DPoP-bound AT expired, proof đúng | `now>=exp` | Reject |
| DPoP-bound AT chưa expired, proof sai | `cnf` mismatch | Reject |
| mTLS-bound AT expired, cert đúng | `now>=exp` | Reject |
| Multi-tenant token expired | `tenant_id`/scopes còn | Reject trên mọi tenant |
| Metrics/leak sentinel | Fake raw AT | Không có raw token trong logs/traces |
| MockMvc `opaqueToken()` | Inject fake Authentication | Không dùng làm bằng chứng AS expiry behavior |
| AS stub real Bearer header | HTTP 200 active:false | Filter từ chối trước controller |
| AS stub active:true, exp in past | Intentional inconsistent AS | Strict guard từ chối |

### 38.1. Bốn nhóm test nên là điều kiện bắt buộc của CI

**Nhóm A — Boundary:** `exp-ε`, `exp`, `exp+ε` với fake clock.

**Nhóm B — Protocol:** AS trả `active:false` và RS chặn request qua real filter chain.

**Nhóm C — Cache:** Cache TTL không vượt `exp`, không serve stale khi AS lỗi.

**Nhóm D — Cross-control:** Token còn hạn nhưng revoked, sai audience hoặc thiếu scope đều bị từ chối.

Nếu một hệ thiếu một nhóm, security claim “đã kiểm thử expiration đầy đủ” còn chưa vững.

## 39. Các test bổ sung cho token issuance và response semantics

### 39.1. Test issuance `expires_in`

Nếu AS cấp AT có lifetime 300 giây:

```text
issued_at = t0
expected exp = t0 + 300 seconds
```

Assert:

- Token endpoint trả `expires_in` dạng số nguyên hợp lệ.
- `expires_in` không âm/overflow.
- Token store lưu `expires_at` đúng đơn vị.
- AS introspection `exp` phản ánh policy đó (nếu có trường này).
- Token không thể dùng sau `exp`, dù store cleanup chưa chạy.

Nếu token endpoint trả `expires_in` được làm tròn hoặc hạ tầng có delay, test nên xác định **tolerance được contract cho phép**; không dùng một phép so epoch exact giữa hai calls không cùng timestamp rồi coi mọi chênh lệch network nhỏ là bug.

### 39.2. Token response không trả `expires_in`

OAuth AS có thể có profile riêng; nếu client không nhận relative lifetime đáng tin, nó có thể chờ API rejection hoặc sử dụng metadata/contract khác để điều phối refresh. **RS không lấy lifetime từ client `expires_in`**; RS hỏi AS/verified source và thực thi expiration policy độc lập.

### 39.3. Test AT có exp > now nhưng `active:false`

Đây là case rất quan trọng vì chứng minh `exp` **không đủ để cấp quyền**. Setup token record future-expired but revoked hoặc caller không được phép; API phải deny. Không dùng một hàm “expiry check pass” để bypass AS status.

### 39.4. Test token invalid dù có chuỗi “.jwt.”

Opaque token là mô hình validation qua AS; raw credential có thể trông giống JWT hoặc không. Không cho phép fallback “parse JWT claims locally” khi introspection trả inactive hoặc dependency lỗi, trừ khi hệ có một **đường JWT validation được thiết kế và cấu hình rõ từ trước** với issuer/JWKS/audience/revocation chính sách riêng.

## 40. Chỉ số vận hành và SLO liên quan expiration

**Không phải mọi 401 invalid_token đều có nguyên nhân expired.** RFC 7662 `active:false` có thể gồm expired, revoked, unknown token hoặc AS caller không được biết. Đừng đặt metric `expired_token_total` chỉ vì nhìn thấy `active:false` từ RS nếu RS không có bằng chứng expiry riêng.

| Metric / event | Nguồn dữ liệu phù hợp | Mục đích |
|---|---|---|
| `as_token_expired_decisions_total` | AS token evaluator nội bộ | Đếm chính xác expiry decisions nếu AS có reason |
| `as_token_revoked_decisions_total` | AS token/grant evaluator | Phân biệt revoke với expiry |
| `rs_introspection_inactive_total` | RS nhận `active:false` | Theo dõi token inactive không suy nguyên nhân |
| `rs_exp_claim_rejected_total` | RS strict guard | Phát hiện past/missing/wrong-type exp |
| `rs_exp_millis_suspected_total` | RS schema validator | Theo dõi sai đơn vị exp theo contract |
| `rs_bearer_invalid_token_total` | Security filter/entry point | Theo dõi user-facing invalid token |
| `rs_insufficient_scope_total` | Authorization layer | Tách thiếu scope với expired |
| `rs_introspection_as_401_total` | RS HTTP client | Sai RS caller credential |
| `rs_introspection_as_429_total` | RS HTTP client | Overload/rate limited |
| `rs_introspection_timeout_total` | RS HTTP client | AS/network timeout |
| `rs_positive_cache_hit_ratio` | Cache | Hiệu quả caching |
| `rs_cache_expired_hit_prevented_total` | Cache guard | Phát hiện stale cache bị chặn |
| `rs_cache_effective_ttl_seconds` | Cache policy distribution | Kiểm tra TTL cap bởi exp |
| `as_rs_clock_skew_seconds` | Time sync monitoring | Cảnh báo clock drift |
| `as_introspection_latency_p95_p99` | AS metrics | SLO xác thực |
| `revocation_to_denial_seconds` | E2E synthetic test | Khoảng revoke được áp đến mọi RS |
| `expired_token_to_denial_seconds` | Controlled fixture test | Độ trễ sau `exp` đến khi API từ chối |

**Các tên trên chỉ là đề xuất instrumenting**, không phải metrics Spring tự có. Định nghĩa labels low-cardinality (`service, issuer_alias, route_template, region, reason_code`), không dùng raw AT, `sub`/email, bearer fingerprint hay entropy-rich token IDs.

### 40.1. Safe structured event

```json
{
  "request_id": "req-123",
  "resource_server": "orders-api",
  "issuer_alias": "primary-as",
  "authn_decision": "deny",
  "reason_category": "STRICT_EXPIRATION_REJECT",
  "http_status": 401,
  "clock_skew_alert": false
}
```

Chỉ ghi `reason_category=STRICT_EXPIRATION_REJECT` nếu **chính strict exp guard đã so timestamp và reject**. Nếu AS trả `active:false` nhưng không cho reason, ghi `TOKEN_INACTIVE`; không tự suy expired từ tình trạng inactive.

### 40.2. Alert hữu ích

1. **Token accepted after exp trong synthetic monitor:** tín hiệu security regression nghiêm trọng.
2. **Schema invalid `exp` tăng sau AS release:** contract drift.
3. **Cache hits tồn tại quá `exp`:** cần ngừng/khắc phục cache path.
4. **AS inactive tăng đột biến cùng RS client auth 401:** có thể là credential rotation issue.
5. **AS clock skew > policy threshold:** tăng nguy cơ false reject/accept.
6. **AS HTTP 429/timeout + client refresh spikes:** kiểm tra retry storm.
7. **Revoke-to-denial vượt SLO:** cache/region inconsistency.

Không coi mọi token hết hạn là sự cố — **hết hạn đúng là hành vi an toàn bình thường**. Alert tập trung vào **chấp nhận nhầm, sai phân loại, drift và rò dữ liệu**.

## 41. Runbook: phát hiện Resource Server chấp nhận token đã hết hạn

Giả sử một integration/synthetic test báo:

```text
TEST FAILURE:
  token_alias = AT_TEST_EXPIRED
  exp = 2030-01-01T00:05:00Z
  observed RS clock = 2030-01-01T00:05:02Z
  HTTP status = 200
```

### 41.1. Xác minh trước khi kết luận

1. **Xác định token có thực sự expired tại thời điểm authentication hay không**. Đừng nhầm request vào trước exp rồi xử lý xong sau exp.
2. Xác nhận fixture lấy `exp` từ AS token store/verified metadata, không từ client tự khai.
3. Xác nhận `resource audience`, issuer, token type và scope đúng để loại trừ test dùng nhầm token.
4. Xác nhận **HTTP request đi qua filter chain thật**, không phải `MockMvc.with(opaqueToken())`.
5. Kiểm tra AS trả `active:true` hay `active:false` tại thời điểm kiểm tra.
6. Nếu AS trả active:false nhưng RS trả 200, tìm **cache/filter bypass hoặc exception swallowed**.
7. Nếu AS trả active:true sau exp, kiểm tra **AS evaluator, clock, token store, response cache và replica consistency**.
8. Nếu AS trả active:true nhưng `exp` trong quá khứ và RS strict profile vẫn chấp nhận, kiểm tra **bean registration, claims converter, guard, clock/leeway**.
9. Kiểm tra `exp` có bị parse theo milliseconds/seconds hoặc timezone sai không.
10. Kiểm tra cache effective TTL, Redis key expiration và các instances/regions có dùng stale principal không.

### 41.2. Các lỗi code thường gặp

```java
// BUG 1: equality boundary được chấp nhận.
if (now.isAfter(expiresAt)) {
    reject();
}

// BUG 2: chỉ nhìn token record tồn tại.
if (tokenRecord != null) {
    authenticate();
}

// BUG 3: milliseconds bị dùng như epoch seconds.
Instant exp = Instant.ofEpochSecond(expMilliseconds);

// BUG 4: AS outage dẫn tới fail-open.
try {
    return trustedIntrospector.introspect(token);
} catch (Exception e) {
    return cachedPrincipalEvenAfterTtl(token);
}
```

Các snippet trên là **anti-pattern**, không phải code được đề xuất dùng trong production.

### 41.3. Giảm thiểu rủi ro ngay

- Tạm ngừng endpoint/action bị ảnh hưởng hoặc rollback bản deploy tạo lỗi expiry guard/cache.
- Khôi phục AS evaluation `now < exp`, default deny và trusted introspection.
- Tắt/giảm positive cache gây serve-stale nếu có thể triển khai an toàn, cân đối AS capacity.
- Đảm bảo không còn code tự tạo authenticated principal từ lỗi AS.
- Chạy regression suite với `exp-ε`, `exp`, `exp+ε` và HTTP AS stub.
- Kiểm tra toàn bộ RS replicas, gateway, service mesh và async paths.
- Nếu token bị lộ/abuse, revoke token/grant phù hợp và bảo toàn audit evidence.
- Không gửi raw production AT vào ticket hoặc log chỉ để debug.

### 41.4. Sau khi sửa

1. Đo **earliest expiration rejection time** và **latest acceptance time** cho synthetic AT trên các RS instances.
2. Chạy cold-cache, AS outage, clock skew, retry 429 và token revocation test.
3. Đối chiếu AS/RS current policy với `exp`/`active` contract.
4. Thêm assertion filter-chain và cache TTL vào CI.
5. Xem lại SLO, ảnh hưởng false positives đối với token vẫn hợp lệ.
6. Bảo đảm test clock/test beans không lọt vào production runtime.

## 42. Những hiểu lầm phổ biến khi kiểm thử token hết hạn

**“Opaque token không có claims nên không thể kiểm thử `exp`.”** Sai. Expiration được quản lý bởi AS/token store; RS có thể introspect. Nếu AS trả `exp`, strict RS guard có thể kiểm tra thêm theo contract.

**“Một chuỗi trông như JWT có thể tự decode lấy `exp`, không cần AS.”** Không đúng với hệ validation qua opaque introspection; đừng suy trust model từ hình thức chuỗi.

**“`expires_in` và `exp` cùng một kiểu giá trị.”** Sai. Một cái là khoảng thời gian tương đối; cái kia là thời điểm tuyệt đối.

**“`exp` luôn là milliseconds.”** Sai. Introspection `exp` dùng Unix timestamp (seconds); nhầm đơn vị có thể kéo token sống hàng nghìn năm.

**“`exp` bắt buộc trong mọi RFC 7662 introspection response.”** Sai. Nó là optional, mặc dù strict application contract có thể bắt buộc.

**“HTTP 200 từ AS là token active.”** Sai. HTTP 200 có thể mang `active:false`.

**“`active:false` luôn nghĩa hết hạn theo giờ.”** Sai. Có thể revoked, unknown token hoặc caller không được phép biết token.

**“AS introspection HTTP 401 nghĩa user AT đã hết hạn.”** Không. Thường là **RS caller credentials** sai hoặc caller không được xác thực.

**“AS HTTP 429 có thể lưu vào negative cache như `active:false`.”** Không. 429 là rate-limit/dependency failure, chưa có verdict token.

**“Token còn 1 ms trước exp và đúng exp đều hợp lệ.”** Sai theo strict policy: **`now < exp`**; tại `now == exp` đã expired.

**“Để chặn đúng lúc hết hạn, cứ dùng `now > exp`.”** Sai. So sánh strict cần từ chối cả **equality boundary**.

**“Có thể test bằng cách sleep đến khi token hết hạn.”** Có thể làm trong smoke/E2E riêng, nhưng unit/integration deterministic tốt hơn với fake clock và AS stub; sleep dài/flaky không đo boundary chính xác.

**“`Clock.fixed` ở RS làm AS test server đổi thời gian.”** Không. Nó chỉ điều khiển những component đã được inject Clock đó.

**“AS dùng UTC hay Asia/Ho_Chi_Minh sẽ quyết định khác nhau với cùng epoch `exp`.”** Không nếu implementation dùng `Instant`/epoch đúng; timezone chỉ ảnh hưởng hiển thị.

**“Giờ UTC có DST nên expiration có thể lặp lại.”** Không. Absolute UTC timeline không bị DST địa phương gây mơ hồ.

**“`iat` gần hiện tại nghĩa token chưa hết hạn.”** Sai. `iat` là issued-at; phải kiểm tra AS status/`exp` và policies.

**“Một token còn `exp` tương lai chắc chắn active.”** Sai. Nó có thể revoked/disabled hoặc sai audience/scope/token type.

**“Spring Security mặc định chắc chắn kiểm tra `exp` lần hai bằng đồng hồ RS.”** Không nên giả định; Spring opaque token support chủ yếu xác minh `active` từ AS. Test actual version; nếu contract yêu cầu strict RS `exp`, thêm guard.

**“Cứ có custom `OpaqueTokenIntrospector` bean thì Spring vẫn gọi default AS verification bên trong.”** Không mặc nhiên. Custom bean có thể thay default; phải delegate đến AS đáng tin.

**“Exception từ AS có thể catch rồi tạo principal để tránh mất availability.”** Đây là fail-open.

**“`BadOpaqueTokenException` nên dùng cho mọi lỗi AS HTTP.”** Không. Sai phân loại timeout/RS credential/429 làm client refresh/relogin storm.

**“Resource Server có 401 là chắc chắn controller không thực thi.”** Không phải mọi code path đều như vậy; integration test cần assert side effects/spy service, không chỉ status.

**“Test `.with(opaqueToken())` chứng minh token expired bị chặn.”** Không. Nó giả lập authenticated principal và có thể bypass real HTTP introspection.

**“Một test HTTP AS stub `active:false` chứng minh AS thật đánh giá exp đúng.”** Không. Nó chứng minh RS xử lý verdict; AS cần contract tests riêng.

**“Một test AS policy `now<exp` chứng minh RS filter chain an toàn.”** Không. Cần integration test qua Bearer header và controller.

**“Cache TTL nhỏ hơn 10 giây là đủ.”** Không nếu token chỉ còn 1 giây; TTL phải không vượt `exp`.

**“Cache TTL 0 luôn nghĩa không cache.”** Không chắc; thư viện có thể coi zero là no-expiration. Test adapter backend.

**“NTP chỉnh đồng hồ lùi chỉ ảnh hưởng log timestamps.”** Có thể kéo dài wall-clock based TTL/cached principals; dùng monotonic elapsed timer hoặc backend TTL và guard.

**“Token có `exp` tương lai thì cache không cần kiểm tra revocation.”** Sai. Revocation có thể xảy ra trước exp, cache có security freshness window.

**“AS trả 429 thì được dùng cache active cũ quá hạn.”** Không. Không có verified result còn hạn thì fail closed.

**“AS replica chưa thấy token mới nên `active:false` có nghĩa token mới đã expired.”** Không nhất thiết. Cần kiểm tra consistency/issuance lag.

**“Record còn trong token store nên token active.”** Sai. Cleanup có thể chậm; AS phải check exp/state độc lập.

**“Một token expired tại Payments nhưng cùng user nên có thể dùng principal Orders.”** Không. Token/audience/cache context độc lập.

**“Refresh token còn sống nghĩa access token cũ được gia hạn.”** Sai. Refresh cấp AT mới theo grant; AT cũ vẫn expired.

**“Client nhận 401 thì retry vô hạn bằng cùng AT.”** Không. Có thể refresh nếu RT còn hợp lệ; bounded retry và bảo vệ idempotency.

**“Nhiều refresh cùng lúc vô hại.”** Không trong refresh token rotation; có thể gây RT reuse và grant revocation.

**“Token vừa hết hạn thì Spring tự hủy mọi controller call đang chạy.”** Không. Authentication thường xảy ra tại ingress; business reauthorization phải explicit nếu cần.

**“Long-running export nên giữ raw bearer AT để worker tiếp tục.”** Không. Credential leak/stale permissions; dùng service identity và domain policy.

**“DPoP proof hợp lệ cứu một AT expired.”** Không. Sender proof và expiration là hai điều kiện độc lập.

**“Có `cnf.jkt` trong introspection là đã verify DPoP.”** Không. Phải verify proof trên **request hiện tại**.

**“Để test clock skew, đổi giờ OS CI server là cách nhanh nhất.”** Nguy hiểm. Nên dùng injected Clock/isolated containers.

**“AS `active:false` luôn có `exp` để debug.”** Không. RFC khuyến nghị response inactive chỉ chứa `active:false`.

**“Chỉ cần kiểm tra HTTP 401 là đủ để biết nguyên nhân expired.”** Không. Cần AS fixture/reason nội bộ và RS claims guard nếu có; `invalid_token` chứa nhiều nguyên nhân.

**“Metrics `expired_total` có thể tăng với mọi `active:false`.”** Không nếu không có bằng chứng; dễ gây chẩn đoán sai.

**“Dùng token raw làm log label giúp phân tích an toàn hơn.”** Không. Có thể lộ bearer credential và gây high cardinality.

**“Kiểm thử expiration chỉ là kiểm thử nghiệp vụ, không liên quan security.”** Sai. Chấp nhận expired token có thể dẫn đến truy cập trái phép, bỏ qua revoke/session và replay credential.

## 43. Checklist thiết kế bộ kiểm thử expiration

1. Xác định **AS source of truth** cho token expiration, revocation, grant/client/subject state.
2. Phân biệt **opaque AT** với RT và ID token ở RS.
3. Xác định `expires_in` (duration) và `exp` (absolute epoch seconds), không nhầm đơn vị.
4. Ghi rõ AS profile có **bắt buộc `exp` trong introspection** hay chỉ dùng `active`.
5. Nếu RS có strict `exp` guard, thống nhất missing/wrong-type/large-exp policy với AS.
6. Xác định **thời điểm authorization**: ingress hay transaction action point cho API quyền cao.
7. Dùng `Instant` UTC thay `LocalDateTime`/timezone máy để so exp.
8. **Test `now=exp-ε`, `now=exp`, `now=exp+ε`** với Clock đã inject.
9. Test token lifetime 0, âm, 1 giây và max lifetime quá chính sách.
10. Test epoch seconds/int/long, sai milliseconds, string, fractional, null, object và overflow.
11. Test `iat`/`nbf` nếu AS profile sử dụng, không nhầm ý nghĩa với exp.
12. Test revoked AT có exp tương lai.
13. Test client/grant/session disabled có tác động tới active theo AS policy.
14. Test **AS token store cleanup chậm** không làm record expired active.
15. Test **AS response `200 active:false`** tại và sau exp.
16. Test `active` phải là JSON boolean, không chấp nhận `"true"`/`1`.
17. Test AS authorized caller, wrong caller secret `401` và caller lacks rights.
18. Test HTTP introspection `POST` form đúng và RS client credential riêng.
19. Test expired token không tạo `OAuth2AuthenticatedPrincipal` hoặc `BearerTokenAuthentication`.
20. Test outward API `401` / `WWW-Authenticate: Bearer error="invalid_token"` theo filter contract.
21. Test token active đúng audience nhưng thiếu scope → 403, không gộp với expired.
22. Test token active sai audience/tenant/object → deny độc lập với exp.
23. Test **real Bearer header + AS stub**; không lấy `opaqueToken()` fake principal làm expiry integration.
24. Test code guard `Clock.fixed` và AS-owned expiry evaluator bằng unit tests riêng.
25. Test claims converter trả `exp` đúng kiểu và đúng absolute time.
26. Test custom `OpaqueTokenIntrospector` bean **delegate AS thật**, không tạo principal từ raw token.
27. Cấu hình TLS/credential/timeout cho AS; không gửi AT sang untrusted endpoint.
28. **Positive cache TTL ≤ token remaining lifetime** nếu `exp` có mặt.
29. Test `TTL=0` thật sự **không insert**, không “cache forever”.
30. Test cache hit tại `exp-ε`, `exp` và `exp+ε`.
31. Test cache TTL với fake monotonic time/Redis backend, không chỉ wall clock.
32. Test clock nhảy nhanh/chậm và NTP drift, không extend cache quá exp.
33. Test cache invalidation/revocation và quy định revoke-to-denial SLO.
34. Test negative caching `active:false` khác AS 429/timeout/5xx.
35. Test single-flight/cached request tại expiry không bỏ qua verified guard.
36. Test multi-pod caches, AS region lag, token-store backup restore và clock skew.
37. Test RS response khi AS HTTP `401/403/429/5xx`/timeout/TLS failure.
38. Không fail-open hoặc serve-stale positive cache quá hạn khi AS lỗi.
39. Nếu retry AS, giới hạn số HTTP attempts và deadline; tôn trọng `Retry-After` theo policy.
40. Test nhiều clients spam expired/invalid AT không làm quá tải AS/token store.
41. Test client refresh flow: expired AT không hồi sinh, AT mới có audience/scope đúng.
42. Test refresh token rotation và concurrent refresh tránh reuse.
43. Test DPoP/mTLS sender-bound token không vượt exp dù proof/cert đúng.
44. Test long-running requests rõ boundary nào cần revalidation thêm.
45. Test controller/domain side effects không xảy ra sau authentication failure.
46. Test token sentinel không xuất hiện trong logs, APM, exception, metrics, HTTP body.
47. Theo dõi AS expiry verdict riêng với RS inactive/revoked/dependency errors.
48. Thiết lập synthetic expiration-to-denial probe trên nhiều RS/regions.
49. Cố định framework dependency/BOM trong CI và chạy regression khi upgrade Spring.
50. Có runbook xử lý expired-token acceptance và kiểm tra toàn cluster sau fix.

## 44. Kết luận

**Kiểm thử token hết hạn** trong hệ thống opaque access token đòi hỏi xác minh **toàn bộ đường đi từ token issuance, AS token-store evaluation và RFC 7662 introspection đến Spring Security Resource Server, cache và client refresh**. Quy tắc thời gian **`now < exp`** cần được kiểm thử đúng tại boundary; nhưng `exp` không phải yếu tố duy nhất: token còn thời gian sống vẫn có thể revoked, sai audience/scope, sai tenant hoặc không được phép cho RS caller introspect.

Một bộ test đáng tin cần kết hợp **`Clock.fixed` để kiểm tra thuật toán**, **HTTP AS stub để kiểm tra filter chain thật**, **AS contract tests để chứng minh `active:false` sau expiration**, và **cache tests bảo đảm positive TTL không vượt `exp`**. Ngoài ra phải có fault injection cho 401/429/5xx/timeout, clock skew, multi-region lag và refresh token rotation, vì lỗi thường xuất hiện tại **ranh giới giữa hai thành phần** chứ không nằm trong một phương thức Java đơn lẻ.

Tiêu chí an toàn cuối cùng là: **expired token không tạo principal mới, không đi vào protected action, không được tái sử dụng qua cache stale, không hồi sinh nhờ refresh token hoặc retry, và không bị xử lý fail-open khi AS không sẵn sàng**. Việc một request đã authenticated trước exp được phép hoàn tất hay phải reauthorize ở commit là **policy nghiệp vụ riêng** và cũng phải được test. Khi các bất biến này được chứng minh trên đúng AS/RS/cache topology, hệ thống mới có cơ sở để tuyên bố expiration enforcement hoạt động nhất quán.

## 45. Tài liệu tham khảo

- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749.html): `expires_in` ở token response, client/AS/RS roles, refresh token grant và token issuance.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html): `active` bắt buộc boolean, `exp` là metadata tùy chọn, inactive response, cache và privacy considerations.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html): `invalid_token` cho expired/revoked AT, `WWW-Authenticate` và response 401/403.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009.html): revocation khác expiration.
- [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585.html#section-4): HTTP 429 khi introspection bị rate limit.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html#section-10.2.3): `Retry-After` dạng delay-seconds/HTTP-date.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707.html): audience/resource-bound AT.
- [RFC 8705 — Mutual-TLS Client Authentication and Certificate-Bound Tokens](https://www.rfc-editor.org/rfc/rfc8705.html): sender-bound AT qua mTLS.
- [RFC 9449 — Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449.html): proof validation độc lập với expiration.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700.html): OAuth threat model, token handling, audience restriction và lifetime considerations.
- [Spring Security 6.5 — Servlet OAuth2 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/6.5/servlet/oauth2/resource-server/opaque-token.html): default introspector, mapping authorities và custom bean/builder.
- [Spring Security — Testing OAuth 2.0 with MockMvc](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html): `opaqueToken()` test post-processor và giới hạn của việc giả lập authenticated principal.
- [Spring Security — OpaqueTokenIntrospector Javadoc](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/OpaqueTokenIntrospector.html): contract `introspect(String)`.
- [Spring Security — BadOpaqueTokenException Javadoc](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/BadOpaqueTokenException.html): exception token opaque không hợp lệ.
- [Spring Security — Reactive Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/reactive/oauth2/resource-server/opaque-token.html): ReactiveOpaqueTokenIntrospector cho WebFlux.
- [Java SE — Clock API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/time/Clock.html): `Clock.fixed` và testable time sources.
- [Java SE — Instant API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/time/Instant.html): UTC timeline/epoch seconds cho expiry comparisons.
