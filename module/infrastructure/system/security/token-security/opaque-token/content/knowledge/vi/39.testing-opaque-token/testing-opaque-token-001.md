# Kiểm thử token active: xác minh opaque access token từ Authorization Server đến Resource Server

**Chương:** Testing opaque token  
**Bài học:** Kiểm thử token active  
**Module:** SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN  
**Ngôn ngữ:** Tiếng Việt

Một **opaque access token** thường chỉ là một chuỗi khó đoán: Resource Server (RS) không thể dựa vào định dạng token để tự kết luận token còn hiệu lực, thuộc ai, được cấp scope nào hay đã bị thu hồi chưa. Trong OAuth 2.0, RS có thể gọi **Token Introspection** (RFC 7662) tại **Authorization Server (AS)** để xác minh token. Trong học phần này, kiểm thử **token active** nghĩa là kiểm chứng một cách có hệ thống rằng **AS có thẩm quyền trả kết quả `active: true` cho token thử nghiệm**, RS xử lý kết quả ấy đúng contract, và quyền truy cập API chỉ được cấp khi các điều kiện bảo mật khác cũng thỏa mãn.

Bài học không dừng ở một assertion `response.statusCode == 200` hay một mock `token -> principal`. Chúng ta sẽ xây **test oracle**, test fixtures, test các trường hợp thành công/sai, kiểm HTTP và Spring Security, kiểm cache/revocation, rồi đánh giá cả rủi ro sender-constrained token, nhiều RS và tình huống AS gặp sự cố.

> **Quy tắc:** `active: true` là **kết quả xác minh trạng thái token theo ngữ cảnh introspection của AS tại một thời điểm**; nó không chứng minh token đúng audience của mọi RS, đủ scope cho mọi hành động, thuộc đúng tenant/object hay có bằng chứng DPoP/mTLS hợp lệ trên request hiện tại.

**Phạm vi ví dụ:** Java 17+, Spring Boot 3.x/Spring Security 6.x, JUnit 5, REST/MockMvc và WireMock-style HTTP test doubles. Tên implementation/constructor cụ thể có thể thay đổi giữa các phiên bản Spring; phải kiểm Javadoc và chạy trong dependency của dự án. Dữ liệu, token và tên miền đều là **synthetic test data**. Không sử dụng production access token hoặc client credentials trong tài liệu, fixtures hay logs.

## Mục tiêu học tập

1. Nêu chính xác ý nghĩa của `active` theo RFC 7662 và các trường metadata không bắt buộc theo chuẩn.
2. Phân biệt **token activation**, **authentication thành công**, **authorization tại API** và **sender proof trên request**.
3. Viết test oracle cho token active mà không nhầm HTTP 200 với `active:true`.
4. Tổ chức test ở tầng pure unit, AS HTTP contract, Spring Security integration, E2E và chaos/revocation.
5. Tạo fixtures có issuer, audience, scope, expiry, subject/client identity và clock kiểm soát được.
6. Test token active nhưng sai issuer/audience/expiry/scope và phân biệt HTTP 401 với 403.
7. Test AS introspection caller authentication, TLS, form encoding, metadata projection và error taxonomy.
8. Tận dụng mock `OpaqueTokenIntrospector` và Spring Security test helpers **đúng phạm vi**, biết khi nào mock che mất lỗ hổng.
9. Test positive cache hit/miss, cửa sổ stale sau revoke và fail-closed khi AS/cache không khả dụng.
10. Xây ma trận hành vi, kịch bản Gherkin, runbook và acceptance criteria cho môi trường có nhiều Resource Server.

---

## 1. “Token active” thực sự nghĩa là gì?

Theo RFC 7662, AS nhận một token qua introspection endpoint, xác thực/quyền của **introspection caller**, kiểm trạng thái token theo policy và trả JSON với trường **`active` kiểu boolean**.

Ví dụ token đang hoạt động:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": true,
  "iss": "https://auth.example.test",
  "sub": "user-42",
  "client_id": "orders-web",
  "aud": ["orders-api"],
  "scope": "orders:read",
  "exp": 1893456900
}
```

Ví dụ token không hoạt động:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
```

**Điểm cần test:** HTTP 200 chỉ nói introspection HTTP request đã được xử lý. Hai response trên có **cùng HTTP status**, nhưng kết luận xác thực phải **khác nhau hoàn toàn**.

### 1.1. Active là kết quả theo thời điểm, không phải cam kết mãi mãi

Một token có thể active tại `t0`, bị revoke tại `t1` và thành inactive ở lần introspection `t2`. Ngay cả token `exp` xa trong tương lai cũng có thể bị revoke trước hạn.

Một kết quả active tại một AS replica cũng cần được đánh giá theo **consistency** của AS; replica chậm đồng bộ có thể tạm trả trạng thái cũ.

### 1.2. Active không có nghĩa “đủ quyền”

Bảng phân biệt:

| Kết quả | Ý nghĩa | Cần kiểm gì tiếp? |
| --- | --- | --- |
| `active:true` | AS xác minh trạng thái token hợp lệ cho caller theo policy | Issuer, audience, thời hạn, scope, binding và domain policy |
| `active:false` | AS không xem token hoạt động/không thể tiết lộ như active | RS từ chối credential |
| HTTP 401 từ introspection endpoint | RS caller auth có vấn đề | Không coi token inactive có thẩm quyền |
| HTTP 403 từ introspection endpoint | Caller có thể thiếu quyền introspect | Không cấp principal |
| HTTP 429/503/timeout từ AS | Chưa có verdict token mới | Fail closed nếu không có evidence fresh hợp lệ |
| Cached `active:true` còn hạn | Evidence từ trước còn trong TTL policy | Vẫn kiểm expiry, proof và authorization |
| Scope thiếu | Token có thể active nhưng không đủ grant | HTTP 403 tại protected API khi phù hợp |
| Wrong audience | Token không đúng resource | Reject authentication cho RS |

### 1.3. RFC 7662 yêu cầu field nào?

Trong **introspection response**, field `active` là bắt buộc. Các field như `scope`, `client_id`, `username`, `token_type`, `exp`, `iat`, `nbf`, `sub`, `aud`, `iss` và `jti` được RFC mô tả nhưng có thể **tùy chọn**. AS có thể giới hạn metadata theo caller authorization.

Vì vậy một bài test kiểu “mọi introspection response không có `iss` đều vi phạm RFC” là **sai**. Nhưng Orders API **được quyền định nghĩa policy riêng** rằng token chỉ được accept khi có issuer/audience/expiry; khi thiếu field, **RS từ chối theo AS–RS contract**, không quy lỗi thành vi phạm RFC.

## 2. Tách bốn ranh giới khi viết test

```mermaid
flowchart TD
    C["HTTP Client với opaque token T"] --> F["BearerTokenAuthenticationFilter"]
    F --> M["AuthenticationManager / Provider"]
    M --> INT["OpaqueTokenIntrospector"]
    INT --> AS["Authorization Server /introspect"]
    AS -->|"active + metadata"| INT
    INT --> VAL["RS validates issuer, audience, exp, token profile"]
    VAL --> PRINC["OAuth2AuthenticatedPrincipal + authorities"]
    PRINC --> AUTHZ["Route/method scope authorization"]
    AUTHZ --> OWN["Tenant/owner/object-level policy"]
    OWN --> RESULT["Protected business handler"]
```

**Bốn câu hỏi độc lập:**

1. **AS validation:** AS có trả đúng `active` cho token không? Caller có được phép hỏi không?
2. **RS authentication:** RS có thực sự xác minh token với AS và áp issuer/audience/expiry/profile đúng không?
3. **API authorization:** HTTP route/method có kiểm đúng `SCOPE_*` và quyền trên resource không?
4. **Request sender proof:** mTLS/DPoP token có đúng chứng chỉ/proof của request hiện tại không?

Một unit test `assertEquals(true, response.active())` mới chứng minh **một phần** câu hỏi đầu. Nó không chứng minh ba bước còn lại.

### 2.1. Kết quả thành công phải có bằng chứng đi qua đúng lớp

Một HTTP 200 từ Orders API có thể xuất hiện vì:
- Token active và mọi policy đều pass (**đúng**).
- Route vô tình bị `permitAll` (**sai**).
- Test bỏ security filters (**sai**).
- `@WithMockUser` đã inject Authentication sẵn, không gọi introspection (**không test được active**).
- Cache dùng stale `active:true` quá TTL (**sai**).
- RS mock delegate trả principal dù token thật active=false (**sai** nếu đang claim integration coverage).

Mỗi test phải nêu rõ **lớp nào đã được kiểm và lớp nào đã bị mock**.

## 3. Chọn test oracle trước khi chọn công cụ

**Test oracle** là câu trả lời có thẩm quyền về kết quả mong đợi. Với active-token tests, oracle nên gồm:

- **Token state được tạo ở AS test store:** issued/active/revoked/expired.
- **Expected introspection response:** `active:true/false` và metadata theo caller.
- **RS trust contract:** issuer nào, audience nào, `exp` có bắt buộc không, token profile nào.
- **API authorization policy:** scope cần cho route, tenant/object ownership.
- **Time model:** fixed/controlled clock và thời điểm revoke commit.
- **Caching policy:** TTL tối đa, cache deadline, revocation SLA.
- **Error taxonomy:** AS 401 caller, 429/503, malformed response không phải token verdict.

### 3.1. Oracle sai thường gặp

```text
Test name: "should accept active token"
Setup: stub OpaqueTokenIntrospector -> principal
Assertion: GET /api/orders returns 200

What it proves:
    route works with a trusted mock principal.

What it does NOT prove:
    AS introspection endpoint returned active=true,
    HTTP caller credentials work,
    AS active=false is rejected,
    issuer/audience/expiry were validated.
```

Một test như vậy vẫn hữu ích cho route authorization, nhưng **đừng đặt nhãn end-to-end introspection test**.

### 3.2. Tên test phản ánh assertion

Tên tốt:
- `introspectionHttp200ActiveTrueReturnsVerifiedPrincipal`.
- `inactiveFalseDoesNotCreateAuthentication`.
- `activeWrongAudienceRejectedByOrders`.
- `activeReadScopeCannotPostOrder`.
- `asTimeoutAfterCacheExpiryFailsClosed`.

Tên mơ hồ:
- `tokenWorks`.
- `securityOk`.
- `activeResponse200` (không kiểm giá trị `active`).
- `cacheSuccess` (không kiểm TTL hoặc revoke).

## 4. Test pyramid phù hợp opaque token

| Tầng | Dùng để chứng minh | Thường mock gì? | Không chứng minh |
| --- | --- | --- | --- |
| **Pure unit** | Parse metadata, issuer/audience/exp/scope, mapping authority | AS delegate trả principal giả | Transport và AS protocol |
| **AS endpoint contract** | RFC 7662 POST, caller auth, JSON `active`, errors | AS token store có thể fake | Toàn bộ Spring filter/method policy |
| **Spring Security integration** | Bearer filter → introspector → principal → route security | AS HTTP bằng WireMock/AS test | Production AS state consistency |
| **AS+RS E2E** | Issuance → introspect active → API → revoke → deny | Hạn chế mocks | Full-scale multi-region failure |
| **Chaos/performance** | AS/Redis outage, token spraying, cache stale, lag | Controlled fault injection | Business logic nếu fixtures hẹp |
| **Security/Privacy** | No fail-open, no token leakage, PoP replay | Synthetic credentials/proofs | “Mọi lỗ hổng đã được loại trừ” |

**Thực hành:** nhiều unit tests rất nhanh, vài contract tests đủ phân biệt protocol semantics, một bộ integration test đi qua Bearer filter, rồi các tests revocation/caching/chaos chọn lọc theo risk.

## 5. Test fixtures: dựng token và metadata có kiểm soát

Dùng các **synthetic opaque tokens** ngẫu nhiên; tên ví dụ có thể đọc được cho dễ phân biệt nhưng không phải token production.

```text
T_ACTIVE_READ
T_ACTIVE_WRITE
T_ACTIVE_NO_SCOPE
T_ACTIVE_WRONG_AUD
T_ACTIVE_WRONG_ISS
T_ACTIVE_EXPIRED
T_ACTIVE_NEAR_EXPIRY
T_INACTIVE
T_REVOKED
T_UNKNOWN
T_CLIENT_CREDENTIALS
T_MTLS_BOUND
T_DPOP_BOUND
T_MALFORMED_RESPONSE
```

### 5.1. Cố định thời gian

Đặt `t0 = 2030-01-01T00:00:00Z` trong unit tests:

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

static final Instant T0 =
    Instant.parse("2030-01-01T00:00:00Z");

static final Clock TEST_CLOCK =
    Clock.fixed(T0, ZoneOffset.UTC);
```

Tạo `exp` từ `T0.plusSeconds(300)`. Không hardcode `exp=1893456900` trong test sẽ chạy qua nhiều năm mà không có clock contract; hardcoded expiry có thể đến ngày hết hạn rồi khiến test fail không chủ đích.

### 5.2. Mỗi token chỉ khác một điều kiện khi kiểm một predicate

Ví dụ test wrong audience nên giữ:
- `active=true`;
- issuer đúng;
- `exp` ở tương lai;
- scope hợp lệ;
- identity hợp lệ;
- riêng `aud=["billing-api"]` thay vì `orders-api`.

Như vậy nếu test thất bại, ta biết **audience check** là nguyên nhân chứ không phải expiry hoặc scope.

### 5.3. Bảng fixture chuẩn

| Fixture | AS active? | Issuer | Audience | Scope | Exp | Expected tại Orders |
| --- | --- | --- | --- | --- | --- | --- |
| `T_ACTIVE_READ` | true | trusted | orders-api | orders:read | future | Authentication pass; GET có thể pass |
| `T_ACTIVE_WRITE` | true | trusted | orders-api | orders:write | future | POST có thể pass |
| `T_ACTIVE_NO_SCOPE` | true | trusted | orders-api | absent | future | Authenticated; route cần scope 403 |
| `T_ACTIVE_WRONG_AUD` | true | trusted | billing-api | orders:read | future | Reject credential cho Orders |
| `T_ACTIVE_WRONG_ISS` | true | untrusted | orders-api | orders:read | future | Reject |
| `T_ACTIVE_EXPIRED` | true (inconsistent/stale AS) | trusted | orders-api | orders:read | past | RS reject theo contract |
| `T_INACTIVE` | false | irrelevant | irrelevant | irrelevant | irrelevant | No Authentication |
| `T_REVOKED` | false sau revoke | trusted | orders-api | orders:read | future | No Authentication sau freshness boundary |
| `T_CLIENT_CREDENTIALS` | true | trusted | orders-api | orders:sync | future | Workload profile riêng |
| `T_MTLS_BOUND` | true | trusted | billing-api | payments:read | future | Chỉ route binding-aware |
| `T_DPOP_BOUND` | true | trusted | reports-api | reports:read | future | DPoP request proof required |

`active:true` đi cùng `exp` quá khứ có thể là dữ liệu AS/replica sai contract hoặc fixture cố tình mâu thuẫn; nếu RS có policy expiry, test phải từ chối.

## 6. AS introspection request: những điều test phải quan sát

Một RFC 7662 request điển hình:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <SYNTHETIC_RS_INTROSPECTION_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=<FORM_ENCODED_SYNTHETIC_OPAQUE_TOKEN>&token_type_hint=access_token
```

Test assertions:

1. **POST**, không dùng GET query với bearer token.
2. `Content-Type: application/x-www-form-urlencoded` và token được encode đúng.
3. Có `token`; `token_type_hint` optional là gợi ý, **không thay AS token validation**.
4. Introspection endpoint **từ trusted configuration**, không bị client tự chọn qua `X-Issuer`/`X-URL`.
5. RS caller authentication đúng AS contract: Basic, private-key JWT, mTLS… theo thiết kế.
6. HTTPS/TLS hostname và CA trust; không trust-all.
7. Redirect sang host lạ không mang theo raw token/caller secret.
8. Response JSON `active` là boolean, không parse string “true”.
9. Không log form body `token=...` hay `Authorization` RS secret.
10. Response metadata chỉ có các fields caller được phép nhìn.

### 6.1. RS introspection caller khác OAuth client trình Bearer token

Có hai credentials:

```text
HTTP client --> RS:
    Authorization: Bearer <OPAQUE_ACCESS_TOKEN>

RS --> AS:
    Authorization: Basic <RS_CLIENT_ID:RS_CLIENT_SECRET>
    POST form token=<OPAQUE_ACCESS_TOKEN>
```

Test không được dùng access token của user làm Basic secret của RS. AS có thể áp permissions theo **RS caller**; một token có thể không được công bố active cho caller không đủ quyền.

### 6.2. TLS trong test

HTTP loopback (`127.0.0.1`) với WireMock có thể phù hợp cho unit/integration isolated process; **không** coi một HTTP loopback test là bằng chứng production TLS đã được cấu hình đúng. Thêm staging TLS tests hoặc HTTPS test server có truststore để kiểm hostname/CA/mTLS.

## 7. Bảng state transition: active → inactive

```mermaid
stateDiagram-v2
    [*] --> Issued: AS phát hành access token
    Issued --> Active: AS lưu grants/token state
    Active --> Revoked: Revoke token/grant
    Active --> Expired: exp <= now
    Active --> Disabled: user/client/grant policy invalid
    Revoked --> [*]
    Expired --> [*]
    Disabled --> [*]
```

Sơ đồ là mô hình giảng dạy; một AS có thể gộp “Issued/Active” hay đánh giá `active` qua bảng grant/consent khác nhau. Không giả định tất cả AS đều có các cột `state=REVOKED`, `state=DISABLED`.

### 7.1. Test chuyển trạng thái

```text
1. Issue token T by test AS, record token reference.
2. Introspect T -> active:true.
3. Call Orders with T -> authentication passes; scope policy may pass.
4. Revoke T via authorized RFC 7009/test admin interface.
5. Introspect T again from AS -> active:false.
6. Call Orders after allowed cache/replication window -> deny.
7. Verify no new positive cache entry after authoritative inactive verdict.
```

**Phân biệt hai mốc:** AS `active:false` sau revoke và RS bắt đầu deny có thể khác thời điểm do positive cache/AS replicas. Khi test end-to-end, ghi timestamps để đo **revocation enforcement lag** thay vì chỉ test AS response.

## 8. Test response active:true ở AS contract layer

### 8.1. JSON active có metadata đủ contract Orders

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "aud": ["orders-api"],
  "sub": "user-42",
  "client_id": "orders-web",
  "scope": "orders:read",
  "exp": 1893456900
}
```

Test nên xác nhận:
- JSON `active` đúng kiểu boolean true;
- `exp` là NumericDate (Unix seconds) tại wire;
- `aud` biểu thị resource được phép theo AS contract;
- `scope` là một **space-delimited string** ở RFC 7662 wire representation (nếu AS contract theo chuẩn), dù adapter Java có thể normalize;
- subject/client identity phù hợp flow;
- caller được AS ủy quyền mới thấy các fields cần thiết.

### 8.2. JSON active:false tối thiểu

```json
{"active":false}
```

Không buộc AS phải gửi `sub` hay `scope` cho inactive token. Nhiều AS cố tình không tiết lộ metadata khi token không active hoặc caller không đủ quyền.

### 8.3. Sai kiểu `active`

```json
{"active":"true"}
```

```json
{"active":1}
```

```json
{"scope":"orders:read"}
```

Đều **không phải response active hợp lệ theo contract RFC 7662**. Không dùng truthy coercion như `Boolean.valueOf(String.valueOf(raw))` hoặc `if (response.get("active"))` trong JavaScript để chấp nhận số/chuỗi.

### 8.4. Những field optional không thể tự coi missing là “full access”

Một token `active:true` nhưng không có `scope` **không được** cấp `SCOPE_orders:read` theo mặc định. AS có thể cấp token không có scope, nhưng route cần scope vẫn phải deny. Tương tự, `aud` missing theo chuẩn không cho phép RS bỏ audience policy nếu project contract yêu cầu audience.

## 9. Test expiry, clock skew và thời gian ở biên

RFC 7662 `exp` là **NumericDate Unix seconds** khi được trả. Spring adapter có thể chuyển thành `Instant`.

### 9.1. Ma trận thời gian

| now so với exp | Kỳ vọng khi RS bắt buộc exp |
| --- | --- |
| `now < exp` | Có thể hợp lệ nếu điều kiện khác đạt |
| `now == exp` | Expired, reject |
| `now > exp` | Expired, reject |
| `exp` vắng mặt | Reject theo Orders policy; RFC không bắt buộc field |
| `exp` là String lạ | Reject sai type/profile |
| `exp` là milliseconds bị coi seconds | Test phát hiện units sai |
| `nbf` ở tương lai | Không accept khi RS policy/AS contract yêu cầu hiệu lực từ nbf |
| `iat` xa trong tương lai | Alert/reject theo profile; không dùng như exp |
| Clock lệch vượt margin | Test clock-health/freshness, không bypass security |

### 9.2. `exp` bằng now

```java
Instant exp = Instant.parse("2030-01-01T00:00:00Z");
Instant now = Instant.parse("2030-01-01T00:00:00Z");

boolean valid = now.isBefore(exp); // false
```

Không dùng `!now.isAfter(exp)` để vô tình chấp nhận đúng thời điểm expiry.

### 9.3. Lệch đồng hồ

AS và RS nên đồng bộ thời gian; nếu cho phép leeway, nó phải được định nghĩa rõ trong policy và test. **Đừng âm thầm kéo dài `exp`** khi chỉ để làm một test “xanh”. Với cache, thường nên **trừ safety margin khỏi TTL** để tránh cache vượt expiry.

### 9.4. Test clock injection

Dùng `Clock.fixed` hoặc một `MutableTestClock` trong policy/TTL code; không viết tests dựa vào `Thread.sleep(60000)` vì chậm/flaky, không đủ bao phủ các boundary.

## 10. Test issuer và audience: active không đồng nghĩa đúng RS

Giả sử AS phát token:

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "aud": ["billing-api"],
  "scope": "payments:read",
  "exp": 1893456900
}
```

Orders nhận token này phải **reject** dù AS nói active. Đó là mục tiêu của **resource-specific access tokens**.

### 10.1. Các trường hợp issuer

- `iss` đúng, exact match với trusted issuer.
- `iss` thiếu trong contract Orders → reject.
- `iss` khác trusted issuer → reject.
- `iss` có trailing slash/case khác mà contract không cho phép → không normalize tùy ý.
- Token thuộc AS B nhưng RS route chỉ trust AS A → không gửi token tới AS do client tự chọn.
- AS URL config bị SSRF qua `X-Issuer` hoặc metadata chưa xác minh → test fail.

### 10.2. Các trường hợp audience

- `aud` là String `orders-api` nếu AS adapter/profile hỗ trợ → accept.
- `aud` là collection chứa `orders-api` → accept.
- `aud` chỉ `billing-api` → reject.
- `aud` empty/missing/sai type → reject theo contract Orders.
- `aud=["orders-api","billing-api"]` → chỉ accept khi AS/RS contract cho phép multi-audience; scope và policy vẫn tách.
- `aud` uppercase/lowercase khác literal → không tự coi bằng nếu contract không cho phép.

### 10.3. Audience check khác scope check

Một token `aud=billing-api` nhưng `scope=orders:read` vẫn không hợp lệ cho Orders nếu issuer/audience contract không cho phép. Test phải giữ audience validator **độc lập** với scope mapper.

## 11. Test scope → GrantedAuthority không nâng quyền

Spring Security opaque Resource Server thường sử dụng authorities dạng `SCOPE_<scope>`, ví dụ:

```text
AS verified:
    scope = "orders:read orders:write"

Spring principal authorities:
    SCOPE_orders:read
    SCOPE_orders:write
```

**Không** có lý do tạo `ROLE_ADMIN` từ `client_id`, `username`, email, HTTP header hoặc token `active:true`.

### 11.1. Scope boundary tests

| Scope | `GET /api/orders` yêu cầu read | `POST /api/orders` yêu cầu write |
| --- | --- | --- |
| `orders:read` | Pass scope check | Deny scope check |
| `orders:write` | Deny nếu route đòi read riêng | Pass scope check |
| `orders:read orders:write` | Pass | Pass |
| `orders:reader` | Deny | Deny |
| `ORDERS:READ` | Deny nếu names case-sensitive | Deny |
| `payments:approve` | Deny | Deny |
| Missing/empty | Deny | Deny |

Thao tác ghi/read thật còn phụ thuộc object/tenant/domain policy, không chỉ authority.

### 11.2. Exact matching, không tìm substring

**Sai:** `scopeString.contains("orders:read")`, vì `orders:reader` cũng chứa prefix `orders:read`.

**Đúng:** parse space-separated tokens theo contract rồi so **exact equals**. Một scope có thể chứa các ký tự theo OAuth scope-token syntax rộng hơn những naming conventions của dự án; nếu áp regex riêng, phải công bố là **application policy**, không phải RFC requirements toàn cục.

### 11.3. Không dùng `hasRole("orders:read")`

`hasRole` có mặc định role prefix trong Spring Security, không giống `hasAuthority("SCOPE_orders:read")`. Test route configuration phải bám đúng semantics API đang dùng và version Spring. Tránh tự tạo `ROLE_orders:read` rồi nhầm với OAuth scope.

## 12. Test chủ thể: user token khác Client Credentials token

Không phải mọi access token đều đại diện một human user.

**User flow:**

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "sub": "user-42",
  "client_id": "orders-web",
  "aud": ["orders-api"],
  "scope": "orders:read",
  "exp": 1893456900
}
```

**Client Credentials workload flow:**

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "client_id": "reports-batch-worker",
  "aud": ["reports-api"],
  "scope": "reports:read",
  "exp": 1893456900
}
```

### 12.1. Những điều cần test

- User flow dùng `(iss, sub)` nếu contract xác định stable human subject.
- Workload flow dùng `(iss, client_id)` hoặc workload subject contract, không tự bịa `sub=guest`.
- `client_id` ở user flow là OAuth client app, không mặc nhiên là end user.
- `sub` có thể được AS dùng cho nhiều token profiles; không chỉ dựa field presence để đoán loại grant, hãy dùng **AS token profile contract**.
- Nếu RS route chỉ cho user tokens, workload token active vẫn phải bị policy từ chối.
- Nếu route chỉ cho workload tokens, user token active không tự đủ.
- Cùng `sub` string từ hai issuers không phải cùng identity; cache/Directory keys phải namespace theo issuer.

## 13. Chuẩn bị Spring Boot Resource Server cho test

Ví dụ Orders API dùng opaque token introspection và JUnit 5. Các dependencies sau có tính minh họa: dự án phải khóa phiên bản tương thích trong dependency management/BOM; đặc biệt `org.wiremock:wiremock` cần khai báo version rõ nếu BOM đang dùng không quản lý artifact đó.

```xml
<dependencies>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-security</artifactId>
  </dependency>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-oauth2-resource-server</artifactId>
  </dependency>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-test</artifactId>
    <scope>test</scope>
  </dependency>
  <dependency>
    <groupId>org.springframework.security</groupId>
    <artifactId>spring-security-test</artifactId>
    <scope>test</scope>
  </dependency>
  <dependency>
    <groupId>org.wiremock</groupId>
    <artifactId>wiremock</artifactId>
    <scope>test</scope>
  </dependency>
</dependencies>
```

### 13.1. AS connection properties

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: orders-resource-server
          client-secret: ${OAUTH2_RS_INTROSPECTION_SECRET}
```

`client-id` và `client-secret` là **credentials của RS dùng gọi AS introspection**, không phải end-user token. Inject qua secret manager/runtime, không commit secrets thật vào code/fixtures.

### 13.2. SecurityFilterChain

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

@Configuration
class OrdersSecurityConfiguration {

    @Bean
    SecurityFilterChain ordersApi(
            HttpSecurity http,
            OpaqueTokenIntrospector validator) throws Exception {

        return http
            .securityMatcher("/api/orders/**")
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .requestMatchers(HttpMethod.POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:write")
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth2 -> oauth2
                .opaqueToken(opaque -> opaque.introspector(validator)))
            .build();
    }
}
```

Các routes ngoài `/api/orders/**` cần chain riêng hoặc default-deny. Test chain ordering; `permitAll` route rộng có thể bắt trước endpoint bảo vệ. CSRF phải được xét theo ứng dụng dùng bearer-only hay browser cookie/session; **đừng tắt CSRF toàn ứng dụng chỉ để POST test xanh**.

### 13.3. Custom bean có thể thay auto-configuration

Khi app cung cấp `OpaqueTokenIntrospector` bean riêng, Spring Boot có thể không tạo default AS-backed bean. Tránh viết `@Bean custom(OpaqueTokenIntrospector delegate)` với dependency cùng type chưa định danh, vì có thể circular dependency. Tạo AS-backed delegate tường minh rồi bọc validator và test startup/actual filter chain.

## 14. Java: validator sau AS introspection

Lớp này **không tự xác minh `active`**. Nó **bắt buộc** delegate đáng tin đã thực hiện RFC 7662 và chỉ trả `OAuth2AuthenticatedPrincipal` nếu token active. Nó kiểm issuer/audience/expiry, từ chối bound token trong profile Bearer-only, rồi ánh xạ scopes hợp lệ cho Orders.

```java
import java.time.Clock;
import java.time.DateTimeException;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Collection;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class OrdersActiveValidator
        implements OpaqueTokenIntrospector {

    private static final Set<String> ORDER_SCOPES =
        Set.of("orders:read", "orders:write");

    private final OpaqueTokenIntrospector asDelegate;
    private final Clock clock;
    private final String trustedIssuer;
    private final String expectedAudience;

    public OrdersActiveValidator(
            OpaqueTokenIntrospector asDelegate,
            Clock clock,
            String trustedIssuer,
            String expectedAudience) {
        this.asDelegate = Objects.requireNonNull(asDelegate);
        this.clock = Objects.requireNonNull(clock);
        this.trustedIssuer = Objects.requireNonNull(trustedIssuer);
        this.expectedAudience = Objects.requireNonNull(expectedAudience);
        if (trustedIssuer.isBlank() || expectedAudience.isBlank()) {
            throw new IllegalArgumentException(
                "Issuer and audience must be configured");
        }
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        if (token == null || token.isBlank()) {
            throw new BadOpaqueTokenException("Missing token");
        }

        // AS-backed delegate PHẢI reject active:false và AS outage.
        OAuth2AuthenticatedPrincipal verified =
            asDelegate.introspect(token);

        if (verified == null) {
            throw new BadOpaqueTokenException("No verified principal");
        }
        Object rawIssuer = verified.getAttribute("iss");
        if (!(rawIssuer instanceof String issuer)
                || !trustedIssuer.equals(issuer)) {
            throw new BadOpaqueTokenException("Wrong issuer");
        }
        if (!audienceMatches(
                verified.getAttribute("aud"), expectedAudience)) {
            throw new BadOpaqueTokenException("Wrong audience");
        }

        Instant exp = parseExpiry(verified.getAttribute("exp"));
        if (exp == null || !clock.instant().isBefore(exp)) {
            throw new BadOpaqueTokenException(
                "Missing or expired token exp");
        }

        // Bearer-only illustrative policy. Bound token phải dùng
        // pipeline request-level proof verification riêng.
        if (verified.getAttribute("cnf") != null) {
            throw new BadOpaqueTokenException(
                "Sender-constrained token needs proof");
        }

        String subject = asString(verified.getAttribute("sub"));
        String clientId =
            asString(verified.getAttribute("client_id"));
        String name = subject != null ? subject : clientId;

        if (name == null) {
            throw new BadOpaqueTokenException(
                "Expected trusted subject or client_id");
        }

        Set<String> scopes =
            parseScopes(verified.getAttribute("scope"));
        Set<String> allowed = new LinkedHashSet<>();
        List<GrantedAuthority> authorities = new ArrayList<>();
        for (String scope : ORDER_SCOPES) {
            if (scopes.contains(scope)) {
                allowed.add(scope);
                authorities.add(
                    new SimpleGrantedAuthority("SCOPE_" + scope));
            }
        }

        // Không copy full AS response, email/username/ROLE_ADMIN.
        Map<String, Object> attrs = new LinkedHashMap<>();
        attrs.put("iss", trustedIssuer);
        attrs.put("aud", List.of(expectedAudience));
        attrs.put("exp", exp);
        attrs.put("scope", String.join(" ", allowed));
        if (subject != null) attrs.put("sub", subject);
        if (clientId != null) attrs.put("client_id", clientId);

        return new DefaultOAuth2AuthenticatedPrincipal(
            name, attrs, authorities);
    }

    static boolean audienceMatches(Object raw, String expected) {
        if (raw instanceof String s) return expected.equals(s);
        if (raw instanceof Collection<?> collection) {
            return collection.stream().anyMatch(
                entry -> entry instanceof String s &&
                    expected.equals(s));
        }
        return false;
    }

    static Instant parseExpiry(Object raw) {
        try {
            if (raw instanceof Instant exp) return exp;
            if (raw instanceof Long s)
                return Instant.ofEpochSecond(s);
            if (raw instanceof Integer s)
                return Instant.ofEpochSecond(s.longValue());
        } catch (DateTimeException ex) {
            throw new BadOpaqueTokenException("Invalid expiry");
        }
        return null;
    }

    static Set<String> parseScopes(Object raw) {
        if (raw == null) return Set.of();

        Set<String> result = new LinkedHashSet<>();
        if (raw instanceof String s) {
            if (s.isBlank()) return result;
            for (String scope : s.trim().split(" +")) {
                validateScope(scope);
                result.add(scope);
            }
            return result;
        }
        if (raw instanceof Collection<?> values) {
            for (Object item : values) {
                if (!(item instanceof String scope)) {
                    throw new BadOpaqueTokenException(
                        "Invalid scope representation");
                }
                validateScope(scope);
                result.add(scope);
            }
            return result;
        }
        throw new BadOpaqueTokenException(
            "Invalid scope metadata type");
    }

    private static String asString(Object raw) {
        return raw instanceof String s && !s.isBlank()
            ? s : null;
    }

    private static void validateScope(String s) {
        // Orders naming policy, HẸP hơn RFC 6749 scope-token.
        if (!s.matches("[A-Za-z0-9:._-]+")) {
            throw new BadOpaqueTokenException(
                "Invalid Orders scope syntax");
        }
    }
}
```

### 14.1. Không kỳ vọng principal nhất thiết chứa `active`

Một AS-backed `OpaqueTokenIntrospector` thường kiểm `active:true` rồi mới trả `OAuth2AuthenticatedPrincipal`, nhưng field `active` có thể không còn trong `principal.getAttributes()` theo implementation. Test phải xác minh **delegate chỉ trả principal cho active true**, không ép mọi principal phải chứa `active=true` như một thuộc tính bắt buộc.

### 14.2. Vì sao wrapper validate tiếp?

AS `active:true` có thể thuộc resource khác. RFC 7662 không bắt buộc mọi AS trả `iss`/`aud`/`exp`, nhưng **Orders contract yêu cầu chúng**. Không có các bằng chứng ấy thì không được xác thực Orders. Validator có thể **giảm** quyền qua intersection scope, không được thêm scope chưa cấp.

### 14.3. Không đưa test stub vào production

```java
OpaqueTokenIntrospector unsafe = token ->
    new DefaultOAuth2AuthenticatedPrincipal(
        "admin",
        Map.of("scope", "orders:read orders:write"),
        List.of(new SimpleGrantedAuthority("SCOPE_orders:write")));
```

Đây là **anti-pattern**: mọi token rác cũng thành principal. Unit fake delegate phải chỉ tồn tại trong test; production bean phải luôn dùng AS-backed verifier.

### 14.4. Phạm vi của validator minh họa

Ví dụ chỉ có bearer-only profile, không kiểm `nbf`/`iat` hoặc token lifecycle khác, không giới hạn size metadata/HTTP body và không bao gồm cache. Production cần contract, bounds, proof verifier và error translation riêng. Regex scope chỉ là naming convention của Orders chứ không phải syntax RFC áp cho mọi OAuth ecosystem.

## 15. Unit tests: token active vẫn không được nâng quyền

Dùng JUnit 5 và synthetic verified principal, không gọi AS HTTP.

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.stream.Collectors;
import org.junit.jupiter.api.Test;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import static org.junit.jupiter.api.Assertions.*;

class OrdersActiveValidatorTest {

    private static final Instant NOW =
        Instant.parse("2030-01-01T00:00:00Z");
    private static final Clock CLOCK =
        Clock.fixed(NOW, ZoneOffset.UTC);

    static OAuth2AuthenticatedPrincipal metadata(
            Object audience, String scope, Instant exp) {
        return new DefaultOAuth2AuthenticatedPrincipal(
            "user-42",
            Map.of(
                "iss", "https://auth.example.test",
                "aud", audience,
                "sub", "user-42",
                "scope", scope,
                "exp", exp),
            List.of(new SimpleGrantedAuthority("ROLE_ADMIN")));
    }

    static OrdersActiveValidator validator(
            OpaqueTokenIntrospector delegate) {
        return new OrdersActiveValidator(
            delegate, CLOCK,
            "https://auth.example.test", "orders-api");
    }

    @Test
    void activeReadMapsOnlyReadAndDoesNotCopyAdminRole() {
        var result = validator(token -> metadata(
            List.of("orders-api"), "orders:read",
            NOW.plusSeconds(300))).introspect("T_ACTIVE_READ");

        Set<String> auth = result.getAuthorities().stream()
            .map(a -> a.getAuthority())
            .collect(Collectors.toSet());

        assertEquals(Set.of("SCOPE_orders:read"), auth);
        assertFalse(auth.contains("ROLE_ADMIN"));
        assertFalse(auth.contains("SCOPE_orders:write"));
        assertEquals("user-42", result.getName());
    }

    @Test
    void wrongAudienceRejectsDespiteActiveDelegate() {
        assertThrows(BadOpaqueTokenException.class, () ->
            validator(token -> metadata(
                List.of("billing-api"), "orders:read",
                NOW.plusSeconds(300)))
            .introspect("T_ACTIVE_WRONG_AUD"));
    }

    @Test
    void expiresAtExactBoundaryRejects() {
        assertThrows(BadOpaqueTokenException.class, () ->
            validator(token -> metadata(
                List.of("orders-api"), "orders:read", NOW))
            .introspect("T_EXPIRED"));
    }

    @Test
    void similarScopeDoesNotMatchRead() {
        var result = validator(token -> metadata(
            List.of("orders-api"), "orders:reader",
            NOW.plusSeconds(300))).introspect("T_SIMILAR");
        assertTrue(result.getAuthorities().isEmpty());
    }

    @Test
    void delegateInactiveFailureNeverCreatesPrincipal() {
        AtomicInteger calls = new AtomicInteger();
        var validator = validator(token -> {
            calls.incrementAndGet();
            throw new BadOpaqueTokenException("AS says inactive");
        });
        assertThrows(BadOpaqueTokenException.class, () ->
            validator.introspect("T_INACTIVE"));
        assertEquals(1, calls.get());
    }
}
```

### 15.1. Những assertions không nên bỏ

- Wrong issuer/audience/exp bị từ chối trước khi tạo authorities.
- `orders:reader` không thành `orders:read`.
- Missing scope tạo **không có scope authority**, không default read.
- Delegate `ROLE_ADMIN` không được copy vào Orders.
- Exp đúng `now` bị reject.
- Delegate inactive/error không tạo principal.
- Principal name dựa trên verified identity, không phải HTTP header.
- Scope pass **không thay** tenant/order ownership policy.

### 15.2. Test thiếu attribute mà không làm fixture crash

`Map.of` không cho null, nên để test missing `iss`, `aud` hay `exp` hãy tạo mutable `HashMap` rồi `remove(field)` trước khi dựng principal. Nếu fixture ném NullPointerException do `Map.of("exp", null)`, đó **không** chứng minh validator xử lý missing metadata đúng.

## 16. HTTP contract tests với WireMock-style AS

Tầng này kiểm **RFC 7662 POST thật** của AS-backed delegate. HTTP loopback chỉ phù hợp test isolated, không chứng minh production TLS trust.

### 16.1. Positive test `active:true`

Ví dụ với API WireMock 3.x phổ biến:

```java
import com.github.tomakehurst.wiremock.WireMockServer;
import org.junit.jupiter.api.Test;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.NimbusOpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import java.time.Instant;
import static com.github.tomakehurst.wiremock.client.WireMock.*;
import static org.junit.jupiter.api.Assertions.*;

class IntrospectionHttpContractTest {
    @Test
    void activeTrueFromAsReturnsPrincipal() {
        WireMockServer as = new WireMockServer(
            wireMockConfig().dynamicPort());
        as.start();
        try {
            long exp = Instant.now()
                .plusSeconds(300).getEpochSecond();

            String json = """
                {
                  "active": true,
                  "iss": "https://auth.example.test",
                  "sub": "user-42",
                  "aud": ["orders-api"],
                  "scope": "orders:read",
                  "exp": %d
                }
                """.formatted(exp);

            as.stubFor(post(urlEqualTo("/introspect"))
                .willReturn(okJson(json)));

            OpaqueTokenIntrospector delegate =
                new NimbusOpaqueTokenIntrospector(
                    as.baseUrl() + "/introspect",
                    "orders-rs",
                    "synthetic-test-secret");

            OAuth2AuthenticatedPrincipal principal =
                delegate.introspect("synthetic-active-token");

            assertNotNull(principal);
            assertEquals("user-42",
                principal.getAttribute("sub"));

            as.verify(1, postRequestedFor(
                urlEqualTo("/introspect"))
                .withRequestBody(
                    containing("token=synthetic-active-token")));
        } finally {
            as.stop();
        }
    }
}
```

Một số phiên bản Spring Security đã thay/deprecate `NimbusOpaqueTokenIntrospector`; hãy đối chiếu Javadoc và thay bằng implementation được version thực tế hỗ trợ. Test trên chỉ chứng minh HTTP contract với **AS stub**, không chứng minh AS production thực sự phát hành hay revoke token.

### 16.2. Negative test `active:false`

```java
// Trích đoạn trong test đã có WireMockServer as đang chạy.
as.stubFor(post(urlEqualTo("/introspect"))
    .willReturn(okJson("{\"active\":false}")));

OpaqueTokenIntrospector delegate =
    new NimbusOpaqueTokenIntrospector(
        as.baseUrl() + "/introspect",
        "orders-rs", "synthetic-test-secret");

assertThrows(BadOpaqueTokenException.class, () ->
    delegate.introspect("synthetic-inactive-token"));
```

Import `BadOpaqueTokenException` theo Spring Security version. Implementation khác có thể ném exception con khác trong họ OAuth2 authentication; **assert điều bất biến là không trả authenticated principal**, không phụ thuộc duy nhất loại exception không ổn định.

### 16.3. Những assertions HTTP quan trọng

Test `POST`, `Content-Type: application/x-www-form-urlencoded`, token form-encoded đúng (đặc biệt `+`, `&`, `=`), caller authorization đúng scheme, endpoint từ trusted config. Test wrong caller credentials → HTTP 401, lỗi này **không phải token inactive verdict**. Test malformed JSON, `active:"true"` và HTTP 429/503/timeout → không tạo principal. Không ghi raw token/secret vào logs.

### 16.4. Gắn wrapper sau HTTP delegate

AS stub trả `active:true` với `aud=billing-api`: HTTP delegate có thể trả principal nhưng `OrdersActiveValidator` **phải reject**. Với `aud=orders-api`, `exp` tương lai, scope `orders:reader`: validator có thể trả principal không có `SCOPE_orders:read`, route GET phải 403.

## 17. Spring Security Test helper `opaqueToken()`: dùng đúng phạm vi

Spring Security Test có post-processor `opaqueToken()` tạo synthetic authentication trong MockMvc:

```java
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.opaqueToken;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

// Trong Spring-enabled MockMvc test với business fixture hợp lệ.
mockMvc.perform(get("/api/orders/123")
        .with(opaqueToken().authorities(
            new SimpleGrantedAuthority("SCOPE_orders:read"))))
    .andExpect(status().isOk());
```

**`with(opaqueToken())` thường chèn sẵn Authentication vào test SecurityContext**, không nhất thiết gửi Bearer HTTP header hay gọi AS-backed introspector. Nó test route/authority/method policy, **không** chứng minh AS trả active true, false bị reject, caller credentials/TLS được dùng hay revocation/cache hoạt động.

Tương tự, `@WithMockUser` thường tạo `UsernamePasswordAuthenticationToken` thay vì opaque-token principal; nó có thể kiểm role rules nhưng không phải end-to-end token test. Khi controller dùng `@AuthenticationPrincipal OAuth2AuthenticatedPrincipal`, nên dùng synthetic `opaqueToken()` cho unit-ish MVC test và **Bearer HTTP integration** cho đường xác minh thật.

## 18. MockMvc qua Bearer filter thật

Một HTTP integration test cần đi qua **BearerTokenAuthenticationFilter → AuthenticationProvider → AS-backed OpaqueTokenIntrospector → OAuth2AuthenticatedPrincipal → authorization**.

### 18.1. Luồng kiểm thử

```mermaid
sequenceDiagram
    autonumber
    participant T as JUnit/MockMvc
    participant RS as Spring Orders Resource Server
    participant AS as WireMock / Test AS
    T->>AS: Stub active=true for T_ACTIVE_READ
    T->>RS: GET /api/orders/123 + Authorization Bearer T
    RS->>AS: POST /introspect T with RS caller credential
    AS-->>RS: active=true, aud=orders-api, scope=orders:read, exp
    RS->>RS: Validate issuer/aud/exp, map SCOPE_orders:read
    RS->>RS: Check order/tenant ownership
    RS-->>T: 200 for authorized test order
    T->>AS: Verify introspection request count and body
```

### 18.2. HTTP assertions

```java
// PSEUDOCODE: Spring Boot @SpringBootTest + @AutoConfigureMockMvc,
// real SecurityFilterChain, AS HTTP stub và Orders domain fixtures.
// Không dùng .with(opaqueToken()) trong các requests này.

mockMvc.perform(get("/api/orders/123")
        .header("Authorization", "Bearer synthetic-active-read"))
    .andExpect(status().isOk());

mockMvc.perform(post("/api/orders/123")
        .header("Authorization", "Bearer synthetic-active-read"))
    .andExpect(status().isForbidden());

mockMvc.perform(get("/api/orders/123")
        .header("Authorization", "Bearer synthetic-inactive"))
    .andExpect(status().isUnauthorized());

mockMvc.perform(get("/api/orders/other-tenant-order")
        .header("Authorization", "Bearer synthetic-active-read"))
    .andExpect(status().isForbidden());
```

Đây là **test harness fragment**, chưa có controller/config đầy đủ. Phải gắn AS stub URL vào test bean và xác nhận introspector thực sự dùng stub đó. Wrong-tenant có thể trả 404 thay 403 theo data disclosure policy của API.

### 18.3. Cảnh báo: POST 403 có thể do CSRF

Nếu Spring Security bật CSRF cho route POST, request có thể bị chặn trước scope check. Muốn test `insufficient_scope`, cần giữ CSRF hợp lệ **nếu application policy yêu cầu** và dùng object fixture đúng quyền. Đừng tắt CSRF trong mọi hệ thống chỉ vì một test không xanh.

### 18.4. Cảnh báo: permitAll có thể che mất introspection

Một GET route public sẽ trả 200 kể cả không gửi token; negative test **không Authorization** và **inactive token** trên đúng endpoint là bắt buộc. Nếu AS HTTP stub không nhận request nào nhưng test active vẫn pass, cần kiểm SecurityFilterChain matcher ordering, permitAll và injected test principal.

## 19. Test active:true nhưng metadata sai hoặc thiếu

Tạo các AS stubs độc lập:

| AS verdict | Metadata khác biệt | Orders expected |
| --- | --- | --- |
| true | `iss` sai | Reject |
| true | `iss` missing, Orders yêu cầu | Reject theo local contract |
| true | `aud=["billing-api"]` | Reject |
| true | `aud` missing hoặc malformed | Reject theo local contract |
| true | `exp` quá hạn | Reject |
| true | `exp` bằng now | Reject |
| true | `scope="orders:reader"` | Không grant read |
| true | `scope` absent | Không grant scope mặc định |
| true | `scope` có Billing role | Không map Billing grant sang Orders |
| true | `sub`/`client_id` đều absent | Reject nếu identity bắt buộc |
| true | `cnf` nhưng Bearer-only verifier | Reject bound token hoặc dùng PoP-aware pipeline |
| true | `nbf` tương lai | Reject nếu contract yêu cầu `nbf` |
| true | PII fields ngoài allowlist | Không expose/copy vào public response |
| true | `active` dạng String `"true"` | Protocol/schema error |

**Chú ý:** RFC 7662 không bắt buộc `iss/aud/exp/scope/sub`. “Reject” ở đây là do **Orders AS–RS contract** và chính sách resource của ví dụ. Không gán lỗi RFC cho AS chỉ vì một optional field không có.

### 19.1. Test kiểu dữ liệu

- `active` phải boolean.
- `exp` tại RFC wire là NumericDate Unix seconds; Java adapter có thể normalize thành `Instant`.
- `aud` thường String hoặc collection theo adapter/profile; không chấp nhận Map lạ như audience.
- `scope` string space-delimited theo RFC; Java adapter có thể normalize thành collection.
- Không dùng `String.valueOf(null)`, `toString()` hay truthy conversion để cấp quyền từ malformed metadata.

### 19.2. Test bounds

AS response có thể bị lỗi hoặc bị tấn công nếu proxy/AS compromise: test maximum JSON size, collection lengths, scope count, subject length, nested claims depth, read timeout và HTTP status/headers. Không dump raw token hoặc full response vào error logs khi parser reject.

## 20. Test HTTP error taxonomy và fail-closed

Test từng lỗi ở cả **AS HTTP contract** và **RS protected route**:

| Tình huống | Token verdict đáng tin? | Hành vi đúng |
| --- | --- | --- |
| AS HTTP 200 `active:true`, metadata đạt contract | Có active evidence | Tạo principal rồi kiểm authorization |
| AS HTTP 200 `active:false` | Inactive | Không tạo principal |
| AS HTTP 401 vì RS caller secret sai | Không | Alert caller authentication, fail closed |
| AS HTTP 403 vì caller thiếu quyền introspect | Không | Không leak metadata hoặc cấp principal |
| AS HTTP 429 | Không | Không cache như active/inactive |
| AS HTTP 500/503 | Không | Fail closed khi cache miss/expired |
| AS timeout | Không | Bounded timeout/retry, không tạo principal |
| AS TLS trust failure | Không | Không disable hostname/CA verification |
| AS malformed JSON | Không | Không tin response |
| AS trả `active:"true"` | Không | Reject schema |
| AS trả active đúng, thiếu scope | Active | Authentication có thể pass nhưng protected route 403 |
| AS trả active đúng, wrong audience | Không hợp lệ cho Orders | Reject tại RS |
| Cached positive còn fresh trong TTL | Có evidence cũ hữu hạn | Chỉ dùng theo policy, không gia hạn |
| Cached positive expired và AS down | Không có evidence mới | Fail closed |

### 20.1. Không cache AS outage thành `active:false`

AS timeout không phải token inactive verdict có thẩm quyền. Nếu app biến mọi exception thành inactive, sẽ tạo sai lệch audit, có thể cache âm nhầm và che sự cố. Dùng reason enums riêng cho `inactive`, `caller_auth_failed`, `as_unavailable`, `protocol_error`.

### 20.2. 401/403/503 của protected API

- Token inactive/expired/wrong context: thường 401 hoặc error theo Bearer entry point.
- Active, đúng context nhưng thiếu scope: thường 403 `insufficient_scope` theo RFC 6750 khi thích hợp.
- Wrong tenant/owner: 403 hoặc 404 theo privacy policy.
- AS unavailable: có thể 503 bằng custom translation; **đừng khẳng định Spring mặc định luôn trả 503**.

Điều quan trọng hơn status code là **không có protected business operation chạy khi thiếu bằng chứng**. Tests cần kiểm side effects/DB writes bằng 0 nếu auth bị từ chối.

## 21. Test positive cache active response

Nếu RS cache kết quả introspection `active:true`, một token có thể được chấp nhận từ **evidence còn hạn**, không gọi AS trên mọi request. Đây là trade-off giữa latency/AS load và revocation lag.

### 21.1. Công thức TTL

Giả sử token có `exp` và chính sách giới hạn `ttlRs`, `ttlAs` (nếu AS contract có), `ttlRisk`, `margin`:

\[
TTL_{\mathrm{active}} \leq
\max\left(0, \min\left(
ttlRs, ttlAs, ttlRisk, exp-now-margin
\right)\right)
\]

Nếu `ttlAs` không được công bố, không invent một số AS “chuẩn” trong code; chọn min của các giới hạn **có thẩm quyền** còn lại. Với cache chứa principal đã làm giàu membership, phải tính thêm **membership TTL**.

### 21.2. Những trường hợp cần test

```text
Same token T, no cache entry:
    AS called once, valid active result cached under TTL.

Same T, within TTL:
    Cache hit, AS call count unchanged.

Different token T2:
    Separate HMAC key; AS called for T2.

T near exp:
    Cache TTL shortened; never exceeds exp.

T exp reached:
    Cache entry rejected even if backend eviction delayed.

T revoked after cache insert:
    Cache may be stale until deadline; measure SLA.

T cache expired, AS active=false:
    No new positive cache entry; request denied.

T cache expired, AS timeout:
    Fail closed; never extend stale active.

AS HTTP 503:
    No active/negative verdict created from transport error.
```

### 21.3. Cache deadline phải tuyệt đối

Một Redis L2 entry tạo lúc 10:00:00 với `cacheUntil=10:00:05` được L1 của pod khác đọc lúc 10:00:04 thì **L1 TTL tối đa còn một giây**, không được khởi tạo 5 giây mới. Test không chỉ Redis TTL mà còn absolute timestamp guard.

### 21.4. Cache key không chứa raw token

Một key có thể là:

```text
trusted_issuer + ":" +
rs_caller_identity + ":" +
expected_audience + ":" +
token_profile + ":" +
policy_version + ":" +
HEX(HMAC_SHA256(cache_secret, raw_token))
```

Test cache keys không chứa raw bearer token; HMAC secret riêng cho cache, không lấy từ AS caller secret. Với multi-RS, key/ACL phải phân biệt Orders/Billing/Reports, tránh lấy Orders `active:true` cấp quyền tại Billing.

### 21.5. Cảnh báo `active:true` không đồng nghĩa cache luôn được phép

AS có thể có caching contract riêng hoặc response `Cache-Control: no-store` với HTTP semantics; không xây cache vi phạm policy. Nếu AS không cho phép cache hoặc resource yêu cầu fresh state, test xác minh **không positive-cache**.

## 22. Test revocation và eventual consistency

### 22.1. Timeline kiểm thử

```mermaid
sequenceDiagram
    autonumber
    participant CL as Client
    participant RS as Orders RS
    participant AS as Authorization Server
    CL->>RS: Bearer T lúc t0
    RS->>AS: Introspect T
    AS-->>RS: active=true
    Note over RS: Positive cache deadline t0+5s
    CL->>AS: Authorized token revoke at t1
    AS-->>CL: Revoke acknowledged
    CL->>RS: Reuse T lúc t1+1s
    Note over RS: Có thể stale trong TTL policy
    CL->>RS: Reuse T after cache deadline
    RS->>AS: Re-introspect T
    AS-->>RS: active=false
    RS-->>CL: Reject
```

**Không viết test yêu cầu RS deny ngay lập tức** khi system policy cố ý cho cache TTL 5 giây, trừ khi có reliable push invalidation/strong consistency đáp ứng yêu cầu. Phải đo đúng **SLO đã cam kết**; nếu SLO là 1 giây mà TTL 5 giây không có invalidation, đó là kiến trúc cần sửa, không phải test nên “nới”.

### 22.2. AS active false không tự đảm bảo mọi RS đã deny

Nếu RS giữ cached active hoặc AS replica stale, AS primary có thể trả false trong khi RS region khác vẫn accept. Test E2E cần:
1. Revoke commit timestamp.
2. AS read replica responses.
3. Request ở từng RS pod/region.
4. First deny timestamp của từng region.
5. Max lag và outliers so SLO.
6. Cache invalidation event delivery/loss nếu có.

### 22.3. Stale-fill race test

```text
1. AS stub receives introspection and delays active=true response.
2. AS authoritative store commits revoke T.
3. Cache invalidation removes positive entry T.
4. Release delayed active=true response to an RS instance.
5. Observe whether RS writes stale positive entry after invalidation.
6. If state_version/tombstone/fencing exists, assert it blocks stale SET.
7. Otherwise document residual stale window and risk policy.
```

RFC 7662 **không bắt buộc AS trả version đơn điệu**. Không tự gắn `state_version=1` do RS bịa rồi tuyên bố đã chống được AS replica stale.

### 22.4. Clock, sleep và test flakiness

Dùng controllable clock/ticker và deterministic barriers cho TTL/revoke, tránh `Thread.sleep` dài và dựa vào wall clock. Integration test có thể dùng bounded eventual assertions với timeout rõ, nhưng **không dùng “eventually” vô hạn** khiến hệ thống luôn pass dù vi phạm revoke SLO.

## 23. Nhiều Resource Server: active ở Orders không chứng minh active ở Billing

Một AS có thể giới hạn introspection response theo **authenticated RS caller**. Dù cùng token string:
- `orders-rs` được quyền xem metadata Orders.
- `billing-rs` có thể không được hỏi token Orders hoặc nhìn metadata khác.
- `reports-rs` có workload/profile riêng.

### 23.1. Test đúng trust context

| Fixture | Orders | Billing | Reports |
| --- | --- | --- | --- |
| Token audience chỉ Orders | Có thể accept sau policy | Reject | Reject |
| Token audience chỉ Billing | Reject | Có thể accept sau policy + mTLS | Reject |
| Token audience chỉ Reports | Reject | Reject | Có thể accept theo workload policy |
| Token multi-audience | Check exact audience + scope | Check exact audience + proof | Check exact audience + scope |
| Same token, different AS caller | Không share principal tùy ý | Không đọc Orders cache | Không đọc Billing cache |

### 23.2. Test cache isolation

- Same token string, issuer khác → cache keys khác.
- Same token, RS caller/audience khác → cache keys khác.
- Policy version thay → cache entry cũ không dùng.
- Orders cache principal có `SCOPE_orders:read` không thể đưa nguyên sang Billing.
- Redis shared cluster chỉ dùng được khi có per-RS namespaces, ACL và verified metadata projection.
- Cross-region cache không reset absolute deadline khi chuyển entries.

### 23.3. Issuer routing là server decision

Opaque token có thể không chứa issuer parse được. Đừng lấy `X-Issuer` do client tự khai để gửi raw token tới AS URL tùy ý; test chống SSRF/token exfiltration. Multi-AS cần trusted registry/routing hoặc chains được cấu hình tường minh.

## 24. Token active và mTLS/DPoP: kiểm proof mỗi request

`active:true` của sender-constrained token **không đủ**. AS có thể trả `cnf` metadata, ví dụ:

**mTLS-bound token:**

```json
{
  "active": true,
  "aud": ["billing-api"],
  "scope": "payments:read",
  "cnf": {"x5t#S256": "BASE64URL_CERT_THUMBPRINT"}
}
```

**DPoP-bound token:**

```json
{
  "active": true,
  "aud": ["reports-api"],
  "scope": "reports:read",
  "cnf": {"jkt": "BASE64URL_JWK_THUMBPRINT"}
}
```

### 24.1. mTLS-bound test cases

- Token active, `cnf.x5t#S256` khớp chứng chỉ client đã verify ở request → profile có thể pass.
- Certificate mismatch → reject dù active.
- Certificate missing → reject bound route.
- Client tự khai `X-Client-Cert` nhưng gateway chưa verify → reject.
- Client cert hợp lệ trên `RS→AS` introspection caller connection **không chứng minh** token của `Client→RS` được trình đúng sender.

### 24.2. DPoP test cases

- Proof signature/JWK đúng, `cnf.jkt` khớp, `htm`/`htu`/`iat`/`ath` hợp lệ, `jti` chưa dùng → eligible.
- `ath` không khớp access token → reject.
- Proof method/URL mismatch → reject.
- `jti` replay trong window → reject (phải test across RS instances nếu store distributed).
- Missing proof/invalid signature → reject.
- Cache hit cho token metadata nhưng proof mới sai → vẫn reject.

### 24.3. Giới hạn của `OpaqueTokenIntrospector.introspect(String)`

Interface chỉ nhận chuỗi token, không tự có verified TLS certificate/DPoP proof của current request. Token cache có thể giữ binding metadata, **proof validation phải đi theo request pipeline**. Ví dụ `OrdersActiveValidator` ở phần 14 chủ động reject `cnf` trong Bearer-only profile để không vô tình downgrade.

## 25. Test resilience và token spraying

### 25.1. Các lỗi đồng thời

| Tình huống | Assertion |
| --- | --- |
| AS down và không có cached evidence fresh | Fail closed |
| AS down nhưng positive cache còn trong TTL hợp lệ | Có thể dùng theo policy; không extend |
| Redis down, AS khỏe | Có thể introspect trực tiếp |
| Redis và AS cùng down | Không tạo Authentication thành công |
| AS 429 liên tiếp | Bounded retry; không retry storm |
| AS 401 caller credential sai | Alert, không âm thầm accept |
| HTTP timeout quá deadline | Không vào business handler |
| 1.000 requests cùng token | Local single-flight có thể giảm duplicate AS calls |
| 1.000 token strings khác nhau | Rate/inflight limits bảo vệ AS |
| AS response malformed/huge | Reject/limit parser |
| L1 cache stale sau L2 invalidate | Absolute cacheUntil vẫn được tôn trọng |
| AS replica stale sau revoke | Test đo end-to-end lag |

### 25.2. Single-flight không chống token ngẫu nhiên

Cache `get(key, loader)` có thể gộp request cùng token trong **một cache instance/JVM**; không tự gộp xuyên pods và không có tác dụng với 1.000 token khác nhau. Test rate limit/AS caller quotas/deadline riêng.

### 25.3. Không fail-open để cải thiện availability

Không làm:

```java
try {
    return asDelegate.introspect(token);
} catch (Exception ex) {
    return fakeActivePrincipal("fallback-admin"); // CỰC KỲ SAI
}
```

Test cố tình làm AS timeout rồi assert **business write không xảy ra**. Nếu app có mode degraded, chỉ có thể phục vụ các route không yêu cầu auth hoặc dùng evidence **đã được policy cho phép và còn fresh**, không tạo grant mới.

## 26. Privacy, logging và test artifacts

### 26.1. Không dùng production token để test

Test token phải từ AS test environment hoặc synthetic stub. Không dán access token vào source code, issue tracker, chat hoặc test reports. Không bật debug logging làm lộ `Authorization: Bearer` hay AS caller `Authorization: Basic`.

### 26.2. Những nơi dễ lộ token khi test

- WireMock request journal, error message và test snapshots.
- HTTP proxy logs, service mesh access logs, APM spans.
- Unit test assertion failure in full response dumps.
- Redis keys và cache values.
- CI uploads of HTTP traces.
- JUnit XML reports chứa bearer header.
- Metrics labels `sub`, token fingerprint, `jti` hoặc DPoP proof `jti`.

### 26.3. Structured log phù hợp

```json
{
  "event": "opaque_token_validation",
  "resource_server": "orders",
  "as_alias": "auth-test",
  "outcome": "active_verified",
  "cache_tier": "none",
  "policy_version": "orders-v7",
  "request_id": "req-531"
}
```

Không ghi raw token, full `OAuth2AuthenticatedPrincipal`, email, `sub` hoặc HMAC fingerprint vào log/metric labels. Nếu audit bắt buộc identity, dùng audit store có ACL/retention riêng.

### 26.4. Test redaction tự động

Cho synthetic marker `TOKEN_TEST_SECRET_MARKER` vào request, chạy test flow và kiểm logs/traces/artifacts đã redact hoặc không chứa marker. **Không kiểm bằng cách dump toàn bộ log có secret ra stdout/CI report**; kết quả test chỉ nên cho biết đường nào leak và mã lỗi an toàn.

## 27. Observability: đo đúng cả token verdict và quyền truy cập

Một test suite tốt cần metrics theo **security semantics**, không chỉ HTTP 200 hay AS QPS.

| Metric minh họa | Dimensions an toàn | Mục tiêu |
| --- | --- | --- |
| `oauth_introspection_requests_total` | AS alias, caller alias, outcome | AS verdict và lỗi |
| `oauth_introspection_duration_seconds` | AS alias, RS | p50/p95/p99 |
| `oauth_active_token_verifications_total` | RS, token profile | Các verified active |
| `oauth_validation_rejections_total` | RS, reason enum | Issuer/audience/exp/schema |
| `oauth_scope_denials_total` | route group, reason | Active nhưng thiếu scope |
| `oauth_as_caller_auth_failures_total` | AS alias, RS | AS 401/403 caller |
| `oauth_as_transport_errors_total` | AS alias, error class | 429/503/timeout/TLS |
| `oauth_positive_cache_hits_total` | RS, cache tier | Fresh cache hits |
| `oauth_positive_cache_stale_rejects_total` | RS, tier | Expired evidence blocked |
| `oauth_revoke_enforcement_lag_seconds` | RS, region | AS commit revoke → RS deny |
| `oauth_sender_proof_failures_total` | RS, proof type | DPoP/mTLS rejects |
| `oauth_introspection_inflight` | RS, AS alias | Capacity protection |
| `oauth_domain_denials_total` | route group, reason | Object/tenant checks |

Không dùng raw token, `sub`, `jti`, tenant, email, DPoP proof `jti` hoặc HMAC fingerprint làm Prometheus labels. Các giá trị đó có thể làm lộ/correlate danh tính và tăng cardinality.

### 27.1. HTTP 200 không phải một metric “token active”

API 200 có thể đến từ `permitAll`, mock Authentication, cache hit fresh hoặc AS-backed introspection. Nếu có instrumentation ở RS, ghi safe source category (`as_verified`, `cache_hit`, `mock_test_only`) và policy outcome mà không lộ token.

### 27.2. Đo revoke end-to-end

```text
t0 = AS commit revoke T
t1 = first observed deny at Orders Singapore
t2 = first observed deny at Orders Frankfurt
t3 = first observed deny at Billing Virginia

Measured global revoke enforcement lag =
    max(t1, t2, t3) - t0
```

Cần synthetic probes đủ thường xuyên, đồng bộ thời gian và theo dõi p95/p99/max; không lấy AS active:false đơn lẻ làm bằng chứng mọi RS đã deny.

### 27.3. Acceptance criteria theo risk policy

Một API read-only có thể cho positive caching TTL ngắn, một payment endpoint có thể cần fresh introspection. Tests phải kiểm **SLO thực sự được owner phê duyệt**, không lấy số giây trong bài làm tiêu chuẩn phổ quát.

## 28. Ma trận 80 trường hợp kiểm thử token active

Bảng này mô tả **test requirements cần triển khai**, không tuyên bố đã chạy 80 automated tests. Khi đưa vào CI, mỗi ID cần test name, fixture, layer, expected outcome, owner và evidence.

| # | Tình huống | Assertion mong đợi |
| ---: | --- | --- |
| 1 | AS HTTP 200 + `active:true` | Verified active candidate |
| 2 | AS HTTP 200 + `active:false` | Không trả authenticated principal |
| 3 | AS HTTP 200 thiếu `active` | Reject response |
| 4 | AS `active:"true"` là String | Reject sai type |
| 5 | AS `active:1` là Number | Reject sai type |
| 6 | AS malformed JSON | Reject/no principal |
| 7 | AS response quá lớn | Size limit/reject |
| 8 | Token random/unknown | Inactive/reject |
| 9 | Token active, trusted issuer | Pass issuer policy |
| 10 | Token active, wrong issuer | Reject |
| 11 | Token active, missing `iss` theo Orders contract | Reject |
| 12 | Token active, đúng Orders audience | Pass audience check |
| 13 | Token active, chỉ Billing audience | Reject tại Orders |
| 14 | Token active, missing `aud` theo Orders contract | Reject |
| 15 | Token active, `aud` collection có Orders | Exact match |
| 16 | Token active, `aud` là Map | Reject schema |
| 17 | Audience đổi chữ hoa/chữ thường | Không normalize tùy tiện |
| 18 | Scope `orders:read` | Chỉ `SCOPE_orders:read` |
| 19 | Scope `orders:write` | Chỉ `SCOPE_orders:write` |
| 20 | Scope `orders:read orders:write` | Đúng hai authorities |
| 21 | Scope `orders:reader` | Không grant read |
| 22 | Scope `ORDERS:READ` | Không match lower-case |
| 23 | Scope missing | Không default permission |
| 24 | Scope empty | Không grant |
| 25 | Scope Collection từ adapter hợp lệ | Parse exact |
| 26 | Scope Object sai type | Reject |
| 27 | Delegate `ROLE_ADMIN` ngoài Orders policy | Không copy role |
| 28 | Active read token gọi POST cần write | 403 scope denial |
| 29 | Active đúng scope nhưng wrong tenant | Domain authorization deny |
| 30 | Active đúng scope nhưng wrong owner | Object authorization deny |
| 31 | Exp tương lai | Pass expiry check |
| 32 | `exp==now` | Reject |
| 33 | Exp quá khứ | Reject |
| 34 | Exp missing theo Orders contract | Reject |
| 35 | Exp Unix seconds ở wire | Normalize đúng |
| 36 | Exp bị hiểu milliseconds | Test phát hiện |
| 37 | Exp String sai type | Reject |
| 38 | `nbf` tương lai với profile yêu cầu nbf | Reject |
| 39 | AS/RS clock skew vượt allowance | Alert/fail theo policy |
| 40 | User token có verified `sub` | Stable issuer-scoped identity |
| 41 | Workload token có verified `client_id` | Workload profile riêng |
| 42 | Human/workload profiles lẫn lộn | Reject policy |
| 43 | Cùng `sub` string khác issuers | Không gộp identities |
| 44 | Bearer header vắng mặt | 401 protected route |
| 45 | Bearer malformed/rỗng | Reject trước handler |
| 46 | Route vô tình `permitAll` | Negative controls bắt lỗi |
| 47 | `@WithMockUser` pass không gọi AS | Không claim introspection coverage |
| 48 | `opaqueToken()` helper pass | Chỉ claim mock authorization coverage |
| 49 | HTTP Bearer thật qua SecurityFilterChain | Delegate introspection được gọi |
| 50 | POST 403 do CSRF | Không nhầm thiếu scope |
| 51 | AS request là POST form-urlencoded | Protocol đúng |
| 52 | Token chứa `+`/`&` trong form body | Encoding đúng |
| 53 | RS introspection caller credentials đúng | AS cho phép |
| 54 | Sai caller secret → AS 401 | Fail closed, không suy inactive |
| 55 | Caller không được phép → AS 403 | Không leak metadata |
| 56 | AS 429 | Unavailable, no fake verdict |
| 57 | AS 503/timeout | Fail closed |
| 58 | AS TLS hostname mismatch | Reject |
| 59 | AS redirect sang host lạ | Không exfiltrate token/secret |
| 60 | Spoofed `X-Issuer` header | Không SSRF |
| 61 | Positive cache miss | AS call/caching theo policy |
| 62 | Same token fresh cache hit | AS count không tăng |
| 63 | Different token | Distinct cache key |
| 64 | Cache quá absolute deadline | Không dùng stale |
| 65 | Cache còn TTL nhưng token `exp` qua | Reject |
| 66 | Token bị revoke khi cache còn fresh | Đo revoke lag/SLA |
| 67 | Cache expired, AS trả inactive | Deny, không positive-cache |
| 68 | Cache expired, AS down | Fail closed |
| 69 | AS timeout không cache thành inactive | Error taxonomy đúng |
| 70 | L2→L1 cache sát expiry | Không reset deadline |
| 71 | Orders cache bị Billing đọc | Context/ACL isolation |
| 72 | Same token string khác issuer | Cache key tách |
| 73 | Active mTLS token, cert sai | Reject request proof |
| 74 | Active mTLS token, cert thiếu | Reject |
| 75 | Active DPoP token, proof thiếu | Reject |
| 76 | DPoP `ath` mismatch | Reject dù active |
| 77 | DPoP `jti` replay across pods | Replay verifier reject |
| 78 | Revoke event trước delayed active cache fill | Bắt stale-fill race |
| 79 | Token spraying unique strings | Rate/concurrency bounds |
| 80 | Logs/CI artifacts chứa raw token | Privacy test fail |

### 28.1. Các nhóm test theo tầng

- **Unit:** issuer/audience/exp/scope/authorities, type/schema, fail-closed wrapper.
- **HTTP contract:** AS `active:true/false`, RS caller authentication, POST form, error codes.
- **Spring integration:** real Bearer header, filter chain, principal, 401/403, domain owner.
- **State/cache:** token issuance/revoke, TTL, stale-fill, AS replica consistency.
- **Security:** mTLS/DPoP proof, SSRF/TLS, privacy/secret redaction.
- **Load/chaos:** AS/Redis outage, token spraying, retry budget, multi-region lag.

**P0 tối thiểu:** active true/false, AS unavailable fail-closed, issuer/audience/expiry, scope non-elevation, protected endpoints, caller secrecy. Với thanh toán/high-risk, revocation/PoP/cache checks cũng phải P0.

## 29. Gherkin: test từ AS verdict đến Resource Server decision

```gherkin
Feature: Kiểm thử opaque access token active trong OAuth2

  Scenario: Active token hợp lệ cho Orders GET
    Given AS phát hành token T cho orders-api với scope orders:read
    And T chưa hết hạn và user có quyền đọc order 123
    When client gọi GET /api/orders/123 dùng Authorization Bearer T
    Then AS introspection trả active true cho caller đã xác thực
    And RS kiểm issuer, audience, expiry và scope
    And API cho phép truy cập theo business policy

  Scenario: Inactive token không tạo principal
    Given AS trả active false cho token T
    When client gọi protected API với T
    Then RS không tạo authenticated principal
    And business operation không chạy

  Scenario: Token active nhưng sai audience
    Given AS trả active true với aud billing-api
    When token được trình tới Orders
    Then Orders từ chối
    And không copy quyền Billing thành quyền Orders

  Scenario: Token active nhưng thiếu write scope
    Given AS trả active true với scope orders:read
    When client gọi POST protected Orders endpoint
    Then authentication có thể thành công nhưng scope check deny
    And không có database write

  Scenario: Token exp đúng tại now
    Given AS trả active true và exp bằng now của RS
    When RS xác minh token
    Then RS từ chối theo expiry contract
    And không cache active qua exp

  Scenario: RS caller secret sai
    Given AS yêu cầu RS caller authentication
    And RS gửi credentials không hợp lệ
    When RS introspect token T
    Then AS trả caller authentication error
    And RS không diễn giải đó là token inactive
    And handler protected không chạy

  Scenario: AS unavailable và không có evidence fresh
    Given AS trả HTTP 503
    And cache của RS hết hạn hoặc trống
    When client gọi protected API
    Then RS fail closed
    And không cấp quyền mặc định

  Scenario: Positive cache hết deadline
    Given token T active đã được cache tới t0 cộng 5 giây
    When request đến sau cache deadline
    Then RS không phục vụ cached active cũ
    And AS phải xác minh lại hoặc RS từ chối

  Scenario: Revocation sau token active
    Given AS đã xác nhận T active trước revoke
    And AS commit revoke T tại t1
    When RS kiểm lại T sau freshness window
    Then AS trả active false
    And RS từ chối theo revoke SLO

  Scenario: DPoP proof sai với token active
    Given AS trả active true với cnf.jkt
    And request có DPoP proof ath không khớp
    When RS xác minh request
    Then sender proof verifier từ chối

  Scenario: Test helper không thay AS contract
    Given MockMvc dùng opaqueToken post processor
    When scope authorization test thành công
    Then kết quả chỉ chứng minh mocked authorization
    And suite vẫn có test Bearer HTTP thật qua AS introspection

  Scenario: Không rò raw bearer token qua test
    Given client gửi synthetic secret marker token
    When AS và RS thực hiện luồng introspection
    Then logs và CI artifacts không chứa marker thô
    And telemetry chỉ ghi safe reason/outcome
```

Đây là **đặc tả**; phải bổ sung step definitions, synthetic test AS, clock control, HTTP assertions và domain fixtures mới có executable tests.

## 30. Case study: Orders, Billing và Reports

**Kiến trúc giả định:**
- AS `https://auth.example.test` hỗ trợ RFC 7662 và RFC 7009.
- Orders: audience `orders-api`, scopes `orders:read/orders:write`, owner/tenant checks.
- Billing: audience `billing-api`, payment actions, có thể mTLS-bound tokens.
- Reports: audience `reports-api`, Client Credentials workload identity.
- Mỗi RS có authenticated introspection caller identity riêng.

### 30.1. Orders: active đúng và scope đúng

AS trả `active:true` cho T với `iss` trusted, `aud=["orders-api"]`, `scope=orders:read` và `exp` tương lai. Orders introspects, maps `SCOPE_orders:read`, kiểm order owner/tenant và mới trả 200. Test kiểm **AS POST**, principal và business policy.

### 30.2. Billing token active tại Orders

AS trả active:true nhưng `aud=["billing-api"]`. Orders phải reject dù token có scope mạnh. Nếu test chỉ assert active flag rồi cho GET Orders 200, đó là **cross-resource token substitution**.

### 30.3. Reports workload token không có human subject

Token Client Credentials có thể có `client_id` và không có `sub` theo AS contract. Reports phải áp workload identity policy riêng, không tự bịa `sub=guest-user` rồi coi là human tenant. Test profile/routing độc lập.

### 30.4. Revoke và positive cache

AS phát T và sau đó revoke. Một RS có cache TTL có thể tạm dùng verified evidence cũ; test đo từ **revoke commit** đến **mọi RS deny**. Nếu Billing SLO yêu cầu revoke gần tức thì, cache 5 giây mà không có invalidation/consistency guarantee là rủi ro cần sửa, không phải test expectation nên nới.

### 30.5. mTLS-bound Billing token

AS trả `active:true` và `cnf.x5t#S256`. Nếu current request certificate sai hoặc vắng, Billing reject. Test issuer/aud/scope đúng nhưng cert sai để chứng minh **proof check không bị bypass bởi active**.

### 30.6. AS outage

AS timeout, positive cache expired. Orders/Billing/Reports protected routes không xử lý business operation. Các health endpoints public vẫn có thể hoạt động độc lập, nhưng không đồng nghĩa protected API fail-open.

### 30.7. Mock pass trong khi runtime hỏng

Một `with(opaqueToken())` test pass, nhưng RS caller secret đã rotate khiến AS HTTP 401 ở production. Cần bổ sung contract/real Bearer integration và startup synthetic probe; không xóa unit authorization test hữu ích đang có.

### 30.8. Acceptance criteria tổng hợp

- AS `active:true/false` và unavailable được phân biệt rõ.
- Issuer/audience/expiry checks được áp theo contract của từng RS.
- Scope only từ verified AS metadata, không tạo quyền vượt grants.
- Protected routes không chạy khi token thiếu/inactive.
- Tenant/owner/workload policies được kiểm độc lập.
- Bound token proof được kiểm mỗi request.
- Cache TTL và revoke lag phù hợp SLO, không fail-open.
- Caller authentication và privacy đúng per RS.
- Không có raw token/secrets trong logs và test artifacts.
- E2E đo deny thực tại các RS regions, không chỉ AS verdict.

## 31. Anti-patterns khi kiểm thử opaque token active

| Anti-pattern | Rủi ro | Giải pháp |
| --- | --- | --- |
| Assert HTTP 200 từ AS rồi kết luận active | 200 có thể `active:false` | Assert JSON boolean `active` |
| Chỉ assert API 200 | `permitAll`/mock có thể bypass | Test không token, inactive token và Bearer E2E |
| `@WithMockUser` đặt tên `introspectionTest` | Không kiểm AS | AS HTTP contract + Bearer test |
| `opaqueToken()` test rồi suy revoke hoạt động | Helper chèn sẵn principal | Real revoke + cache test |
| Fake introspector trả principal cho mọi token | Fail-open | Runtime delegate AS-backed |
| Active token được coi có mọi scope | Privilege escalation | Exact scope mapping |
| `orders:reader` thành `orders:read` | Substring match | Space-delimited exact compare |
| Copy `ROLE_ADMIN` từ untrusted field | Nâng quyền | Allowlist quyền theo resource |
| Không kiểm `aud` vì `active:true` | Cross-resource substitution | Validate audience |
| Không kiểm `iss` ở multi-AS | Cross-issuer confusion | Trusted issuer policy |
| Dời `exp` tương lai để test pass | Che expiry bug | Fixed clock, boundary tests |
| Nhầm Unix seconds/milliseconds | Validation sai | NumericDate tests |
| Buộc mọi AS trả `sub` | Hiểu sai optional RFC fields | Profile-specific contract |
| AS 503 thành `active:false` | Sai error taxonomy | Unavailable riêng |
| AS 503 thành fake active | Fail-open | Deny/unavailable |
| Caller secret production hardcoded | Token/secret exposure | Secret manager, synthetic fixtures |
| Bỏ TLS hostname check cho production | MITM risk | HTTPS trust test riêng |
| Dùng token production trong unit test | Credential leak | Test AS và synthetic tokens |
| Lộ bearer qua WireMock/CI output | Secret leak | Redaction/retention |
| Cached active vượt `exp` | Expired accepted | Absolute time guard |
| Cache hit skip object authorization | BOLA/IDOR | Per-request domain check |
| Chỉ Redis DEL khi revoke | Stale-fill race | Fencing/AS consistency/TTL |
| DPoP/mTLS active đủ, không proof | Sender constraint downgrade | Request-level verifier |
| CSRF 403 được coi missing scope | Sai coverage | Isolate deny reason |
| Không test route thiếu token | `permitAll` có thể che lỗi | Negative controls |
| Chỉ xem line coverage | Không biết trust boundary | Contract/integration/chaos |
| Không test caller auth per-RS | Metadata leak | AS caller-specific tests |
| Retry verified inactive token liên tục | AS DoS | No retry inactive |
| Không hạn chế token spraying | AS overload | Rate/concurrency budgets |
| Log token fingerprint dưới metric label | Privacy/correlation | Safe reason enums |
| Không version policy/cache schema | Stale authorities | Regression/invalidation |
| Không có revoke SLO | Không biết độ trễ chấp nhận | Define/measure end-to-end |

### 31.1. Negative control cho tính hiệu lực của suite

Nếu đổi AS stub từ `active:true` sang `active:false` nhưng “active tests” vẫn pass, test có thể bypass introspection. Nếu bỏ issuer/audience/expiry checks mà suite không đổi trạng thái, suite chưa chứng minh những trust boundaries đó.

## 32. Lộ trình đưa tests vào CI/CD

### 32.1. Tier 1: Unit tests trên mỗi commit

Chạy metadata type/normalization, issuer/audience exact match, expiry/clock boundaries, scope parsing, no elevation, user/workload profiles, exception taxonomy và TTL functions. Tất cả phải deterministic, không phụ thuộc wall-clock hiện tại hoặc thứ tự tests.

### 32.2. Tier 2: AS contract và Spring integration trên pull request

Chạy:
1. AS `active:true/false`, missing/malformed `active`.
2. POST form-urlencoded và RS caller auth.
3. AS HTTP 401/403/429/503, timeout/TLS failures.
4. Real Bearer header qua đúng SecurityFilterChain.
5. Protected route không token/inactive/wrong aud.
6. Active thiếu scope, tenant/owner policy.
7. Cache hit/miss/expiry khi có cache.
8. Test redaction/raw token không lộ.

Stub phải match **synthetic token ID rõ ràng**; token không biết không được mặc định trả `active:true`.

### 32.3. Tier 3: Staging E2E và scheduled security checks

Chạy authorized test issuance, RFC 7009 revocation và đo RS deny lag; multiple RS/region; mTLS/DPoP valid/invalid proof; AS/cache outages bằng fault injection kiểm soát; token spraying/load; key rotation; AS schema upgrades; logs/metrics audit.

### 32.4. Cleanup và tính tái lập

- Tạo test token/AS state riêng cho mỗi run.
- Không dùng Redis/cache/prod secret của môi trường thật.
- Clean up AS fixtures, WireMock state, Redis namespaces, logs test có token synthetic.
- Dùng fixed clock/mutable test clock, bounded eventually assertion.
- Không để một test sửa state làm test khác pass/fail tùy thứ tự.
- Với concurrency tests, dùng barriers và assertions thời hạn, không chỉ `Thread.sleep`.
- Fault injection vào staging/test environment; production chaos phải theo phê duyệt có kiểm soát.

## 33. Acceptance tests phải có bằng chứng phù hợp

| ID | Tiêu chí | Bằng chứng |
| --- | --- | --- |
| ACT-01 | AS trả active true cho token đã phát hành | HTTP contract với AS test instance |
| ACT-02 | AS trả active false → RS không có principal | AS HTTP integration và handler side effect=0 |
| ACT-03 | Wrong issuer/audience reject | Metadata đúng các field khác, RS policy test |
| ACT-04 | Active thiếu scope không ghi dữ liệu | HTTP 403 đúng reason, DB writes=0 |
| ACT-05 | `now==exp` bị từ chối | Fixed-clock JUnit |
| ACT-06 | AS 503 không fail-open | Simulated 503 + protected handler không chạy |
| ACT-07 | Positive cache TTL không vượt expiry | Controllable clock/ticker tests |
| ACT-08 | Revoke đạt SLO ở mọi RS | Synthetic revoke + regional deny probes |
| ACT-09 | mTLS/DPoP proof bắt buộc từng request | Certificate/proof positive và negative E2E |
| ACT-10 | Không lộ raw token/secret | Synthetic marker scan, safe test report |

Nếu chưa có execution evidence, trạng thái là **NOT_COVERED**, không ghi PASS chỉ vì Markdown đã có hướng dẫn. Unit fake delegate có thể chứng minh validator logic, nhưng không thay HTTP contract/E2E.

### 33.1. Các tiền điều kiện của test 403

Muốn chứng minh thiếu scope, giữ token active, issuer/aud/exp hợp lệ, CSRF đúng contract, user thuộc tenant/order và không bị policy khác chặn trước. Nếu không, một 403 không chứng minh scope validator đã chạy.

### 33.2. Kiểm side effect, không chỉ HTTP status

Khi token inactive/sai scope, kiểm protected handler không được gọi, DB write/queue/payout bằng 0. Với business operations nhạy cảm, status code đúng nhưng side effect vẫn chạy là lỗ hổng nghiêm trọng.

## 34. Runbook khi một token “active” bất thường

### 34.1. Triệu chứng

- Token revoked vẫn gọi API thành công.
- AS trả `active:false` nhưng RS trả 200.
- Token Billing audience được Orders chấp nhận.
- AS HTTP 503 nhưng protected action vẫn chạy.
- Token hết hạn vẫn qua cache.
- mTLS/DPoP token không có proof/cert vẫn accepted.
- Mock unit tests pass nhưng real RS caller authentication fail.

### 34.2. Trình tự điều tra

1. Xác định route/RS/region/policy version và mốc thời gian bằng **safe identifiers**; không yêu cầu raw bearer token trong chat/ticket.
2. Kiểm SecurityFilterChain matcher ordering, `permitAll`/authorization.
3. Kiểm AS URL và caller identity từ trusted config.
4. Kiểm AS authoritative state, revoke commit timestamp và replica lag.
5. Kiểm L1/L2 cache `verifiedAt/cacheUntil/exp`, invalidation và policy version.
6. Kiểm issuer/audience/scope mapping; không suy active từ HTTP 200.
7. Kiểm principal có bị fake/mocked/default admin không.
8. Kiểm current request sender proof nếu bound token.
9. Kiểm domain tenant/owner object authorization và side effects.
10. Tái hiện bằng synthetic token trong test environment, logs đã redact.
11. Đo revoke→deny tại từng RS/region so với SLO.
12. Khắc phục bằng policy/AS consistency/cache TTL/invalidation; **không thêm `permitAll` để xử lý outage**.

### 34.3. Revoke khẩn cấp

- Revoke token/grant tại AS nguồn có thẩm quyền.
- Invalidate positive caches liên quan nếu mapping đáng tin và có quyền thao tác.
- Khi freshness không được bảo đảm, cân nhắc tắt positive cache cho protected routes, nếu AS capacity đáp ứng.
- Kiểm AS replicas không còn trả active stale.
- Dùng synthetic probes xác minh các RS đã deny.
- Giữ audit timeline (revoke commit, cache invalidate, regional deny).
- Điều tra stale-fill race sau Redis DEL; không coi purge một tầng là global revoke completed.

### 34.4. Rollback

Rollback một bản ứng dụng hoặc AS client không được bỏ kiểm issuer/audience/expiry/scope. Không phục hồi fake principal fallback để giữ availability. Sau rollback phải chạy lại AS HTTP contract, Bearer E2E, fault tests và secret/key compatibility checks.

## 35. Checklist: kiểm thử token active đủ tin cậy

### RFC 7662 và Authorization Server

- [ ] Có HTTP contract test POST form-urlencoded gửi synthetic token.
- [ ] `active:true` kiểu boolean tạo principal khi đạt RS contract.
- [ ] `active:false` trên HTTP 200 không tạo authenticated principal.
- [ ] Missing/malformed `active` hoặc JSON bị reject.
- [ ] AS caller authentication và authorization được test (401/403).
- [ ] AS 429/503/timeout/TLS failure không tạo active verdict giả.
- [ ] AS endpoint từ trusted config, không theo `X-Issuer` của client.
- [ ] Optional RFC metadata được phân biệt với required RS policy fields.
- [ ] Request/response logs và CI artifacts không chứa credentials.

### Resource Server và quyền

- [ ] Issuer/audience/exp/nbf (khi áp dụng) được test tại boundaries.
- [ ] Scope map exact thành `SCOPE_*`, không nâng quyền hoặc default read.
- [ ] User/workload identity được phân biệt theo AS profile.
- [ ] Test real HTTP Bearer qua đúng Spring Security filter chain.
- [ ] Negative tests: không token, inactive, wrong issuer, wrong audience, expired.
- [ ] `@WithMockUser`/`opaqueToken()` được gắn nhãn authorization mock tests.
- [ ] Không có route vô tình `permitAll` che protected endpoint.
- [ ] CSRF 403 được phân biệt với missing-scope 403.
- [ ] Tenant/owner/object policy vẫn chạy sau khi token active.
- [ ] Protected handler, DB/queue/payment side effects bằng 0 khi deny.

### Cache, revocation và request proof

- [ ] Positive cache TTL không vượt `exp` và revoke/risk policy.
- [ ] Cache hit vẫn kiểm absolute deadline và resource context.
- [ ] AS unavailable + cache expired fail closed.
- [ ] L1/L2 không gia hạn TTL khi copy entry.
- [ ] Revoke test gồm AS active→inactive và RS deny sau freshness bound.
- [ ] AS replica lag, stale-fill/invalidation race được test theo architecture.
- [ ] Revoke enforcement lag được đo end-to-end ở các RS/regions.
- [ ] DPoP/mTLS proof được verify **từng request** khi token bound.
- [ ] Replay prevention được kiểm xuyên pods nếu dùng DPoP.

### Test operations và privacy

- [ ] Unit/contract/MockMvc/E2E coverage được ghi đúng tầng.
- [ ] Tests dùng synthetic tokens, isolated AS/Redis fixtures và fixed clock.
- [ ] Test AS không mặc định `active:true` cho mọi input.
- [ ] Có chaos tests AS/Redis errors, rate limiting và token spraying.
- [ ] Không raw bearer token, client secret, fingerprint, PII trong telemetry.
- [ ] Có version-pinned regression khi nâng Spring Security/AS contract.
- [ ] Có test owner, release gates, bounded timeouts và runbook.
- [ ] Kết quả PASS dựa trên **execution evidence**, không chỉ tài liệu.

## 36. Câu hỏi tự kiểm tra

1. Với opaque token, RS thường xác minh active bằng cách nào?
2. `active` trong RFC 7662 có kiểu dữ liệu gì?
3. Vì sao HTTP 200 có thể chứa token inactive?
4. AS `active:true` có đủ cho mọi Resource Server không?
5. Các trường `iss`, `aud`, `exp` có bắt buộc theo RFC 7662 không?
6. Khi nào AS–RS contract bắt buộc một field optional?
7. Test oracle gồm những nguồn dữ liệu có thẩm quyền nào?
8. Unit fake delegate chứng minh được điều gì, chưa chứng minh điều gì?
9. AS HTTP contract test khác Spring E2E như thế nào?
10. `@WithMockUser` có chạy opaque introspection không?
11. `opaqueToken()` helper dùng để test gì?
12. Làm sao chứng minh BearerTokenAuthenticationFilter thực sự chạy?
13. Vì sao cần test endpoint không Authorization header?
14. `permitAll` có thể làm test 200 gây hiểu lầm thế nào?
15. Audience check khác scope check như thế nào?
16. `orders:reader` có tương đương `orders:read` không?
17. Vì sao không copy `ROLE_ADMIN` từ arbitrary principal attributes?
18. Token active nhưng thiếu write scope nên bị xử lý ra sao?
19. Token active đủ scope nhưng khác tenant có được đọc object không?
20. `exp` trên RFC wire dùng Unix seconds hay milliseconds?
21. `now==exp` theo expiry contract còn valid không?
22. Test `Clock.fixed` giúp loại flakiness nào?
23. AS 401 do RS caller credential sai có phải `active:false` không?
24. AS 503 và token inactive khác nhau thế nào?
25. Positive cache TTL chịu giới hạn nào?
26. Vì sao không reset `cacheUntil` khi L2→L1?
27. AS revoke xong RS vẫn accept có thể do những lớp nào?
28. Stale-fill race sau invalidation là gì?
29. RFC 7662 có bắt buộc state version không?
30. Vì sao AS replica stale làm giảm cache TTL chưa chắc đủ?
31. DPoP `cnf.jkt` có tự chứng minh request proof không?
32. `ath` ràng buộc DPoP proof với gì?
33. mTLS RS→AS khác mTLS-bound Client→RS thế nào?
34. `X-Client-Cert` do public client gửi có đáng tin không?
35. POST 403 do CSRF khác POST 403 do scope thế nào?
36. Khi test wrong audience, các fixture khác nên giữ ra sao?
37. Vì sao test status phải kiểm business side effect?
38. Cần bảo vệ WireMock journal và CI artifacts như thế nào?
39. Token spraying làm cache miss/AS load tăng vì sao?
40. Single-flight cùng key có giúp nhiều random tokens khác nhau không?
41. User token và Client Credentials token khác về identity ra sao?
42. Cùng `sub` từ issuer khác có phải cùng principal không?
43. Khi nâng Spring Security cần regression tests ở tầng nào?
44. Test AS outage nhưng mock principal pass là bằng chứng gì?
45. Revoke SLA nên đo theo AS hay theo mọi RS?
46. Khi một test không được chạy mà có trong ma trận, trạng thái nào phù hợp?
47. Nếu HTTPS test local dùng HTTP loopback, còn cần test TLS nào?
48. Vì sao không đổi AS endpoint theo client header?
49. Rollback an toàn cần giữ những validation nào?
50. Thế nào là một bộ test token active không fail-open?

## 37. Ghi nhớ

**Kiểm thử token active không đồng nghĩa mock một principal rồi assert HTTP 200.** Opaque access token được AS xác minh qua RFC 7662. RS chỉ nên tạo authenticated principal khi AS-backed introspection đã xác nhận `active:true` và token đạt issuer, audience, expiry/profile policy. Sau đó hệ thống tiếp tục kiểm scope, tenant/object và sender proof ở request hiện tại.

Những bất biến:

- HTTP 200 từ AS **không** tương đương `active:true`; `active` phải là boolean.
- `active:true` không đồng nghĩa có quyền trên mọi API/object.
- AS introspection caller credential khác Bearer credential của OAuth client.
- Optional RFC metadata có thể bắt buộc trong **một AS–RS contract**.
- Scope mapping phải exact, không sinh `ROLE_ADMIN` hoặc `SCOPE_*` chưa được cấp.
- Expiry/revocation/cache đều có time bound; cache không kéo dài token quá `exp`.
- 401 caller error, 429/503/timeout và malformed response **không tạo active verdict**.
- mTLS/DPoP proof được kiểm theo **từng request**, không bị thay bởi cached `active`.
- `@WithMockUser` và `opaqueToken()` hữu ích cho mocked authorization tests nhưng **không thay** AS contract và Bearer E2E.
- Mỗi test PASS phải có execution evidence rõ và chỉ tuyên bố đúng phạm vi đã được kiểm.

```text
Synthetic OAuth token T
    -> AS issue T + /introspect (active true)
    -> RS BearerTokenAuthenticationFilter
    -> AS-backed OpaqueTokenIntrospector
    -> check iss + aud + exp + profile
    -> map verified scope to SCOPE_* authorities
    -> verify mTLS/DPoP sender proof if required
    -> route/method + tenant/object policy
    -> allow legitimate action OR deny
    -> revoke T at AS
    -> observe active false and RS deny across cache/regions
```

**Một bộ test tốt phải chứng minh được cả token hợp lệ được chấp nhận đúng quyền và token sai/hết hạn/bị revoke/chưa xác minh không thể thực hiện hành động được bảo vệ.**

### Tài liệu chuẩn và tham khảo

**OAuth / token security:**

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active`, metadata, caller authorization và caching considerations.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer header, `invalid_token`, `insufficient_scope`.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): scope, client grants và access tokens.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revoke token và grant.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): resource/audience restrictions.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): certificate binding.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): `cnf.jkt`, `ath`, `jti` replay protection.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): token/client security best practices.

**Spring Security và testing:**

- [Spring Security — Servlet OAuth2 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): introspection và custom introspector.
- [Spring Security — Testing OAuth 2.0](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html): MockMvc `opaqueToken()` test helper.
- [Spring Security — Authentication Architecture](https://docs.spring.io/spring-security/reference/servlet/authentication/architecture.html): authentication filters, manager, providers.
- [Spring Security — Authorize HTTP Requests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html): scope/authority rules.
- [Spring Security — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html): method policy.
- [Spring Boot — Spring Security](https://docs.spring.io/spring-boot/reference/web/spring-security.html): boot resource-server configuration.
- [JUnit 5 User Guide](https://junit.org/junit5/docs/current/user-guide/): deterministic unit/integration assertions.
- [WireMock Request Matching](https://wiremock.org/docs/request-matching/): HTTP stubs và protocol assertions.
- [OWASP API Security Top 10 (2023)](https://owasp.org/API-Security/editions/2023/en/0x11-t10/): object-level authorization risks.

*Token strings, secrets, URI, Java snippets, test cases và times là ví dụ. Phải đối chiếu AS–RS contract, version Spring Security/WireMock, chạy tests thật và làm Content QA chuyên môn tại STEP 6. Bài này là nội dung kiến thức được soạn ở STEP 4, không phải kết quả thực thi automated tests hoặc chứng nhận production.*
