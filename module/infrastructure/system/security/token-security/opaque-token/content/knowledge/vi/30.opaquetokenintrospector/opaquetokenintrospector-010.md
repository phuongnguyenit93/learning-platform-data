# Kiểm thử OpaqueTokenIntrospector trong Spring Security: từ unit test đến hợp đồng HTTP RFC 7662

> **Chương:** OpaqueTokenIntrospector  
> **Bài học:** Kiểm thử introspector  
> **Ngữ cảnh:** OAuth 2.0 opaque access token trong Spring Boot/Spring Security Servlet Resource Server. Resource Server (RS) nhận Bearer token, dùng `OpaqueTokenIntrospector` để xác minh với Authorization Server (AS), sau đó kiểm scope, audience, thời hạn, thu hồi và quyền tài nguyên.  
> **Mục tiêu:** Biết chính xác tầng nào được kiểm bởi `opaqueToken()` test support, mock bean và HTTP stub; xây test hợp lệ/không hợp lệ theo RFC 7662; kiểm fail-closed khi AS lỗi; xác nhận ánh xạ `SCOPE_`, audience/issuer/tenant và sender binding; kiểm cache, revocation, concurrency, logs và khả năng tương thích giữa các phiên bản Spring.

## 1. Tại sao cần kiểm thử introspector riêng?

`OpaqueTokenIntrospector` là điểm nối giữa **chuỗi Bearer token mà client gửi tới API** và **quyết định tin cậy của AS**. Một lỗi tại đây có thể khiến RS:

- Chấp nhận token đã bị revoke hoặc đã hết hạn.
- Nhầm HTTP `200 OK` từ AS thành token hợp lệ dù JSON chứa `"active":false`.
- Chấp nhận token có audience của Billing khi đang xử lý Orders.
- Cấp quyền `orders:write` cho token chỉ có `orders:read`.
- Cho phép tất cả request khi AS bị timeout.
- Dùng sai client credentials, gửi token đến AS/test host không đáng tin.
- Cache trạng thái `active:true` quá lâu hoặc lẫn dữ liệu giữa tenants.
- Đưa raw token, `sub` hoặc nội dung introspection vào logs và traces.

Một test controller đơn giản với mock principal **không chứng minh** các hành vi trên được triển khai đúng.

Trong bài này, “kiểm thử introspector” nghĩa là **kiểm đúng hợp đồng nhận token, gọi/diễn giải introspection, chuyển metadata thành principal và không cho request vượt quyền**, từ lớp unit đến một đường HTTP gần giống production.

## 2. Introspector nằm ở đâu trong đường xác thực?

```mermaid
flowchart TD
    C[Client gửi Authorization: Bearer T] --> F[BearerTokenAuthenticationFilter]
    F --> M[AuthenticationManager]
    M --> P[OpaqueTokenAuthenticationProvider]
    P --> I[OpaqueTokenIntrospector]
    I --> H[SpringOpaqueTokenIntrospector HTTP client]
    H --> AS[Authorization Server /introspect]
    AS --> H
    H --> I
    I --> P
    P --> A[BearerTokenAuthentication + SCOPE authorities]
    A --> Z[AuthorizationFilter / method security]
    Z --> B[Controller / owner tenant ACL]
```

Các tầng test cần phân biệt:

| Tầng | Đối tượng được test | Có HTTP introspection thật/stub không? |
| --- | --- | --- |
| **Unit introspector** | `OpaqueTokenIntrospector.introspect(T)` / wrapper validator | Không, trừ khi chủ động dùng HTTP |
| **MockMvc với `opaqueToken()`** | HTTP authorization rules, principal và authorities giả lập | **Không**, test post-processor dựng Authentication |
| **MockMvc + mock `OpaqueTokenIntrospector`** | Bearer header → filter → provider → introspector mock → authorization | **Không gọi AS qua HTTP**, nhưng đã qua chain thật |
| **MockMvc + HTTP stub AS** | SpringOpaqueTokenIntrospector gửi POST, credentials, parse JSON, filter/provider | **Có**, tới HTTP stub kiểm soát trong test |
| **End-to-end AS staging** | Kết nối TLS, registration, token lifecycle, revoke và gateway thực | Có, tới AS tích hợp được ủy quyền |

**Test nào đi qua tầng nào phải được ghi rõ.** Nếu ghi “introspection được kiểm thử” trong báo cáo nhưng chỉ dùng `.with(opaqueToken())`, kết luận đó quá rộng.

## 3. Hợp đồng gốc của RFC 7662

[RFC 7662](https://www.rfc-editor.org/rfc/rfc7662.html) định nghĩa token introspection cho AS và protected resource.

Ví dụ RS gửi request:

```http
POST /oauth/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <rs-introspection-credentials>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=<opaque-token-T>&token_type_hint=access_token
```

AS có thể trả token hợp lệ:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": true,
  "sub": "orders-subject-42",
  "client_id": "storefront-web",
  "scope": "orders:read",
  "aud": ["https://api.example.com/orders"],
  "iss": "https://auth.example.com",
  "exp": 1893492900
}
```

Hoặc:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active":false}
```

**`active` là trường bắt buộc**. Các trường còn lại là tùy chọn theo RFC, nhưng có thể **bắt buộc trong hợp đồng bảo mật riêng của RS** (ví dụ Orders bắt buộc kiểm `aud` và `scope`).

Một query introspection hợp lệ từ RS đã được phép hỏi token, nhưng token expired/revoked/unknown hoặc không được RS xem, nhận **`200 {"active":false}`**. Trái lại, **credential của chính RS gọi introspection bị sai** là lỗi xác thực ở introspection endpoint, có thể là HTTP `401`. Không gộp hai điều kiện vào một loại lỗi.

## 4. Mục tiêu test: trạng thái, metadata và quyết định truy cập

Một testcase có ba tầng kết quả:

1. **AS/Introspector:** nhận định token usable hay không; metadata đúng không?
2. **Spring Security Authentication:** có tạo `BearerTokenAuthentication`, principal và `GrantedAuthority` đúng không?
3. **RS Authorization:** có cho phép endpoint và resource owner/tenant cụ thể không?

Ví dụ:

```text
Token A:
  active=true
  scope=orders:read
  aud=Orders
  sub=alice

GET /api/orders/123:
  nếu order owner=alice => có thể cho phép.

POST /api/orders:
  cần orders:write => 403 dù token active.

GET /api/orders/999:
  nếu owner=bob => 403/404 theo policy dù scope đúng.
```

Một test chỉ assert `active:true` hoặc `200 OK` ở introspection chưa chứng minh authorization cuối cùng đúng. Phải thiết kế test có cả **positive path** và **negative paths**.

## 5. Test pyramid đề xuất

```mermaid
flowchart BT
    U[Unit: validator, metadata shape, exception mapping] --> W[Spring MVC: Bearer header + mocked introspector]
    W --> H[HTTP contract: WireMock/MockWebServer AS]
    H --> S[Staging E2E: real AS and revoke]
```

Đặc điểm:

| Nhóm | Tốc độ | Bắt được lỗi gì? | Không bắt được lỗi gì? |
| --- | --- | --- | --- |
| Unit | Rất nhanh | Logic audience/issuer, missing claims, mapping | HTTP transport và filter wiring |
| `opaqueToken()` test | Nhanh | Controller/method authorization theo principal giả | Introspection HTTP, Bearer extraction |
| Mock introspector bean | Trung bình | Spring filter/provider wiring, 401/403, authorities | Wire format, Basic credentials, parsing AS JSON |
| HTTP stub contract | Trung bình | POST/body/header, response JSON, lỗi HTTP, TLS tùy test | Registration/AS state thật |
| E2E AS staging | Chậm hơn | Lifecycle/revoke, real network, issuer, secrets rotation | Mọi edge case parser nếu không chủ động tạo fixture |

**Không dùng một kiểu test để thay thế tất cả.** Unit tests nhiều nhưng thiếu HTTP contract vẫn có thể dẫn tới production sai `Authorization` header hoặc gửi token vào URL.

## 6. Khai báo các fixtures an toàn

Đặt **token giả không giống production** trong tests:

| Fixture ID | Nội dung/đáp ứng AS | Dùng kiểm |
| --- | --- | --- |
| `token-orders-read` | `active:true`, `scope=orders:read`, `aud=Orders` | Auth success, GET Orders |
| `token-orders-write` | `active:true`, `scope=orders:write`, `aud=Orders` | POST/viết |
| `token-billing-only` | `active:true`, `scope=billing:read`, `aud=Billing` | Audience mismatch |
| `token-revoked` | `active:false` | Revocation |
| `token-expired` | `active:false` hoặc `exp` quá khứ theo AS contract | Expiry |
| `token-unknown` | `active:false` | Unknown token |
| `token-missing-sub` | `active:true` nhưng không có `sub` | Fail closed nếu endpoint cần owner |
| `token-missing-aud` | `active:true` nhưng không có `aud` | Fail closed khi audience required |
| `token-no-scope` | `active:true` không có scope | Không sinh quyền nhạy cảm |
| `token-dpop-bound` | `active:true`, `cnf.jkt` | Test sender constraint riêng |
| `token-mtls-bound` | `active:true`, `cnf.x5t#S256` | Test certificate check riêng |

AS nên trả **JSON chỉ có `active:false`** cho inactive token trong test hợp đồng privacy; không yêu cầu AS tiết lộ lý do revoke/expiry cho RS.

Không hardcode hoặc copy **access token thật, refresh token, client secret thật hoặc email người dùng** vào fixtures hay snapshot test.

## 7. Một điểm cần hiểu: mock principal không giống test introspection

Spring Security Test có:

```java
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.opaqueToken;
```

Trong source Java, **import phải ở một dòng**; ở đây có thể viết đầy đủ:

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.opaqueToken;
```

Sử dụng:

```java
mvc.perform(get("/api/orders/123").with(opaqueToken()))
   .andExpect(status().isOk());
```

`opaqueToken()` **gắn một `BearerTokenAuthentication` giả vào request security context**. Nó không chứng minh AS đã nhận token, cũng không chứng minh `OpaqueTokenIntrospector` đã parse `active`.

Vì vậy:

- Dùng `opaqueToken()` cho controller/method security tests.
- Dùng `Authorization: Bearer ...` với mock introspector để test Spring authentication pipeline.
- Dùng HTTP stub AS để test `SpringOpaqueTokenIntrospector` và wire-level contract.
- Dùng real AS staging khi cần kiểm revoke/lifecycle.

**Cấm báo “đã test introspector thành công” chỉ từ một test có `.with(opaqueToken())`.**

## 8. Chuẩn bị dependencies cho các mức test

Một ứng dụng Spring Boot thường cần Resource Server starter và test support:

```groovy
dependencies {
    implementation "org.springframework.boot:spring-boot-starter-oauth2-resource-server"
    testImplementation "org.springframework.boot:spring-boot-starter-test"
    testImplementation "org.springframework.security:spring-security-test"

    // Chỉ khi cần HTTP stub WireMock:
    testImplementation "org.wiremock:wiremock:<approved-test-version>"
}
```

`<approved-test-version>` là placeholder bắt buộc thay bằng phiên bản hợp lệ trong dependency management của dự án. Không coi đó là version có thể resolve từ Gradle.

Đối với Maven:

```xml
<dependency>
  <groupId>org.springframework.security</groupId>
  <artifactId>spring-security-test</artifactId>
  <scope>test</scope>
</dependency>
```

Spring Boot 3.x, 4.x và Spring Security 6.x, 7.x có khác biệt package/API. **Không trộn code test 7.x với ứng dụng 6.2 mà chưa đối chiếu BOM/Javadoc**. Bài dùng Java 17+ với vài snippet về Spring Framework 6.2+; chỗ khác biệt được ghi rõ.

Không đưa test-only HTTP stub server hoặc mock introspector vào production dependencies.

## 9. Unit test thuần cho contract OpaqueTokenIntrospector

Interface ở Servlet resource server:

```java
package org.springframework.security.oauth2.server.resource.introspection;

public interface OpaqueTokenIntrospector {
    OAuth2AuthenticatedPrincipal introspect(String token);
}
```

Một fake nhỏ giúp unit test logic **không tạo network**:

```java
final class FixtureIntrospector implements OpaqueTokenIntrospector {

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        if (!"token-orders-read".equals(token)) {
            throw new BadOpaqueTokenException("Inactive test token");
        }

        Map<String, Object> attrs = Map.of(
            "sub", "orders-user-42",
            "scope", "orders:read",
            "aud", List.of("https://api.example.com/orders"),
            "iss", "https://auth.example.com",
            "exp", 1893492900L
        );

        return new DefaultOAuth2AuthenticatedPrincipal(
            "orders-user-42",
            attrs,
            List.of(new SimpleGrantedAuthority("SCOPE_orders:read"))
        );
    }
}
```

Trong ví dụ, cần imports từ `java.util` và Spring Security; đây là **fixture test-only**, không phải implementation introspector production.

Một số quyết định:

- Token không hợp lệ làm `introspect` thất bại bằng `BadOpaqueTokenException`.
- Test principal đã có `GrantedAuthority` tương ứng. Đây là hành vi **do fake tự định nghĩa**, không chứng minh parser HTTP của Spring.
- `exp` trong ví dụ là timestamp tương lai giả định đối với test; khi viết tests thời gian dài, nên tạo thời gian từ `Clock` giả thay vì dựa một mốc cố định.

Test case:

```java
class FixtureIntrospectorTest {

    private final OpaqueTokenIntrospector introspector =
        new FixtureIntrospector();

    @Test
    void knownTokenHasExpectedPrincipal() {
        OAuth2AuthenticatedPrincipal p =
            introspector.introspect("token-orders-read");

        assertEquals("orders-user-42", p.getName());
        assertEquals("orders:read", p.getAttribute("scope"));
        assertTrue(p.getAuthorities().contains(
            new SimpleGrantedAuthority("SCOPE_orders:read")
        ));
    }

    @Test
    void unknownTokenNeverBecomesAuthenticated() {
        assertThrows(BadOpaqueTokenException.class,
            () -> introspector.introspect("token-unknown"));
    }
}
```

Unit test này tốt để kiểm fixture/logic cục bộ, **không thay test HTTP 200/`active:false` của AS**.

## 10. Viết validator audience như một wrapper test được

Một RS Orders phải từ chối token dành riêng cho Billing, kể cả AS trả `active:true`. Nếu AS đã áp audience theo caller, contract phải chứng minh điều đó; nếu RS tự kiểm, có thể dùng wrapper:

```java
public final class AudienceCheckingIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;
    private final String expectedAudience;

    public AudienceCheckingIntrospector(
            OpaqueTokenIntrospector delegate,
            String expectedAudience) {
        this.delegate = Objects.requireNonNull(delegate);
        this.expectedAudience = Objects.requireNonNull(expectedAudience);
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        OAuth2AuthenticatedPrincipal principal = delegate.introspect(token);

        Object audience = principal.getAttribute("aud");

        boolean matches = (audience instanceof String value
                && value.equals(expectedAudience))
            || (audience instanceof Collection<?> values
                && values.contains(expectedAudience));

        if (!matches) {
            throw new BadOpaqueTokenException("Wrong audience");
        }

        return principal;
    }
}
```

Các import chính (đặt đúng trong Java file):

```java
import java.util.Collection;
import java.util.Objects;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
```

**Nếu `aud` vắng hoặc sai kiểu, wrapper fail closed.** Nếu AS trả audience là chuỗi hoặc collection, cả hai được xử lý. Không so substring kiểu `"api/orders".contains(...)`.

Wrapper không tự kiểm `iss`, expiry, tenant hoặc sender constraint; muốn đạt contract đầy đủ cần lớp validation riêng.

## 11. Unit test audience có đủ nhánh không?

Thay vì chỉ test token đúng audience, kiểm cả:

| `aud` từ principal | Expected audience | Kết quả |
| --- | --- | --- |
| Chuỗi `https://api.example.com/orders` | Orders | Cho qua |
| List gồm Orders và Reports | Orders | Cho qua nếu multi-audience được policy phép |
| Chuỗi Billing | Orders | Từ chối |
| List chỉ có Billing | Orders | Từ chối |
| Không có `aud` | Orders | Từ chối |
| `aud: 42` | Orders | Từ chối |
| Chuỗi `https://api.example.com/orders-admin` | Orders | Từ chối |
| Chuỗi khác chữ hoa/port/path | Orders | Từ chối trừ khi contract chuẩn hóa explicit |

Pseudocode JUnit với Mockito:

```java
@Test
void refusesBillingOnlyToken() {
    OpaqueTokenIntrospector remote = mock(OpaqueTokenIntrospector.class);

    OAuth2AuthenticatedPrincipal billing = new DefaultOAuth2AuthenticatedPrincipal(
        "u-42",
        Map.of("aud", List.of("https://api.example.com/billing")),
        List.of()
    );

    when(remote.introspect("token-billing")).thenReturn(billing);

    var orders = new AudienceCheckingIntrospector(
        remote, "https://api.example.com/orders"
    );

    assertThrows(BadOpaqueTokenException.class,
        () -> orders.introspect("token-billing"));

    verify(remote).introspect("token-billing");
}
```

`mock`/`when`/`verify` là Mockito APIs; ví dụ cần imports. Test đúng logic **được phát triển bởi ứng dụng**, không tự khẳng định Spring Security built-in kiểm audience theo cách này.

## 12. Test issuer và tenant tương tự, nhưng không đánh đồng với audience

Trong multi-issuer hoặc multi-tenant system, các điều kiện độc lập:

- `iss` phải nằm trong tập issuer tin cậy cho RS và đúng AS đang được gọi.
- `aud` phải khớp tài nguyên Orders hiện tại.
- `tenant` (nếu có) phải khớp tenant ranh giới của request/token theo contract.
- `client_id` của OAuth client không thay thế `sub` người dùng hoặc ID của RS.
- `scope` phải cấp đúng hành động, không phải chỉ có `active:true`.

Test matrix:

```text
active=true + Orders audience + correct issuer + correct tenant -> eligible.
active=true + Orders audience + wrong issuer                 -> reject.
active=true + Billing audience + correct issuer              -> reject.
active=true + correct audience + other tenant                -> reject.
active=true + correct metadata but missing owner of order   -> reject.
```

Không tự tin `iss` trong unauthenticated header/request. Nếu response không có `iss` theo contract, issuer có thể được ràng buộc qua endpoint introspection đã cấu hình hoặc cơ chế AS khác, **nhưng phải nêu rõ bằng chứng và test**.

Nếu dùng pairwise `sub` theo RS/tenant, xác minh tính ổn định trong RS và **không** yêu cầu cùng `sub` giữa Orders/Billing khi chính sách privacy cố ý tách chúng.

## 13. Test mapping scope và GrantedAuthority

Với introspection response:

```json
{
  "active": true,
  "scope": "orders:read orders:write",
  "sub": "orders-user-42"
}
```

Spring Security opaque resource server thường chuyển từng scope thành authority:

```text
SCOPE_orders:read
SCOPE_orders:write
```

Các assert cần có:

1. `orders:read` dẫn tới `SCOPE_orders:read`.
2. Không tự tạo `SCOPE_orders:write` khi response không chứa quyền đó.
3. Scope rỗng hoặc thiếu → không có quyền nhạy cảm.
4. Tên `roles`/`groups` tùy biến không tự được coi là scope.
5. Nếu ứng dụng dùng custom converter, test mapping tại đúng converter/provider.
6. Thử scope lạ và dữ liệu sai kiểu: parser phải từ chối/giảm quyền theo contract, không nâng quyền.

Một request có token hợp lệ nhưng thiếu `orders:write` là **đã xác thực, thiếu authorization**; tùy handler và endpoint, kết quả thường `403`, khác `401` token không hợp lệ.

## 14. Test nhanh controller với `opaqueToken()`

Theo Spring Security Test, cách ngắn để tạo principal:

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.opaqueToken;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@Test
void readEndpointAllowsInjectedOpaquePrincipal() throws Exception {
    mvc.perform(get("/api/orders/123")
            .with(opaqueToken()
                .authorities(new SimpleGrantedAuthority("SCOPE_orders:read"))))
       .andExpect(status().isOk());
}
```

Muốn gắn principal custom:

```java
OAuth2AuthenticatedPrincipal principal =
    new DefaultOAuth2AuthenticatedPrincipal(
        "orders-user-42",
        Map.of(
            "sub", "orders-user-42",
            "aud", List.of("https://api.example.com/orders")
        ),
        List.of(new SimpleGrantedAuthority("SCOPE_orders:read"))
    );

mvc.perform(get("/api/orders/123")
        .with(opaqueToken().principal(principal)))
   .andExpect(status().isOk());
```

Trong các đoạn này, `/api/orders/123` và controller/owner fixture **giả định tồn tại**; test phải tạo đúng dữ liệu để response 200 thực sự đúng.

**Giới hạn bắt buộc ghi trong test:** `opaqueToken()` không gọi `OpaqueTokenIntrospector`. Nó không chứng minh AS credential, JSON `active`, HTTP POST, audience validation ở custom introspector hay parser response.

## 15. Vì sao test dùng `opaqueToken()` có thể tạo cảm giác an toàn giả?

Ví dụ:

```java
mvc.perform(get("/api/orders/123")
        .with(opaqueToken()
            .authorities(new SimpleGrantedAuthority("SCOPE_orders:read"))))
   .andExpect(status().isOk());
```

Test này có thể pass ngay cả khi:

- Production `introspection-uri` trỏ sai host.
- AS trả `{"active":false}` cho token thật.
- `OpaqueTokenIntrospector` bị cấu hình chấp nhận token không có `aud`.
- `DefaultBearerTokenResolver` nhận query token ngoài ý muốn.
- RS client secret sai.
- AS timeout trong production.

Nó kiểm authorization với **Authentication được tạo sẵn**. Giá trị của nó là nhanh và cô lập controller/method security; không phải vô dụng.

Cách trình bày báo cáo đúng:

```text
PASS: controller authorization for an injected opaque principal.
NOT TESTED: HTTP bearer extraction, introspection network,
            AS active status, token metadata parsing and binding.
```

Một bộ test hoàn chỉnh **kết hợp** `opaqueToken()` với ít nhất một integration test dùng raw Bearer header.

## 16. MockMvc đi qua BearerTokenAuthenticationFilter thật

Để kiểm Spring Security filter/provider path, gửi HTTP header thật và mock `OpaqueTokenIntrospector`.

Với Spring Framework 6.2+ (ví dụ Boot 3.4+ hoặc Boot 4.x), có thể dùng `@MockitoBean`:

```java
@SpringBootTest
@AutoConfigureMockMvc
class OrdersBearerFlowIT {

    @Autowired
    MockMvc mvc;

    @MockitoBean
    OpaqueTokenIntrospector introspector;

    @Test
    void bearerHeaderReachesIntrospector() throws Exception {
        OAuth2AuthenticatedPrincipal principal =
            new DefaultOAuth2AuthenticatedPrincipal(
                "orders-user-42",
                Map.of(
                    "sub", "orders-user-42",
                    "scope", "orders:read",
                    "aud", List.of("https://api.example.com/orders")
                ),
                List.of(
                    new SimpleGrantedAuthority("SCOPE_orders:read")
                )
            );

        when(introspector.introspect("token-orders-read"))
            .thenReturn(principal);

        mvc.perform(get("/api/orders/123")
                .header("Authorization", "Bearer token-orders-read"))
           .andExpect(status().isOk());

        verify(introspector).introspect("token-orders-read");
    }
}
```

Các import tiêu biểu:

```java
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;
```

**Lưu ý phiên bản:** `@MockitoBean` thuộc Spring Framework 6.2+; Spring Boot/Spring Framework cũ hơn thường dùng `@MockBean` của Spring Boot. Boot 4 có một số package test auto-config thay đổi, nên đối chiếu BOM của dự án trước khi copy import. Code trên là **mẫu hướng dẫn**, không được tuyên bố đã compile vì bài STEP 4 không chạy build/tests.

### Điều kiện để test có ý nghĩa

- `MockMvc` phải nạp **Spring Security filter chain**.
- App có `oauth2ResourceServer(...opaqueToken(...))` và endpoint thực.
- Bean được mock là **bean thực sự provider sử dụng**, không phải bean mới không được kết nối; nếu bean names/DSL override khác nhau, xác minh bằng `verify(introspector)`.
- Resource owner/tenant fixture cho phép `orders-user-42` đọc order 123.
- Nếu app yêu cầu thêm issuer/audience, mock principal phải mang claim phù hợp.

## 17. MockBean, MockitoBean và độ tin cậy của mock replacement

Các cách override bean thay đổi theo Spring release:

| Cách | Môi trường thường gặp | Lưu ý |
| --- | --- | --- |
| `@MockBean` | Spring Boot 3.x cũ | Có thể deprecated trên các release mới |
| `@MockitoBean` | Spring Framework 6.2+ | Override bean cho test context |
| `@TestConfiguration` + `@Primary` | Nhiều phiên bản | Cần import/scan đúng, tránh bean ambiguity |
| DSL `.introspector(custom)` | Test/application-specific | Có thể thay toàn bộ bean auto-config |

**Không chỉ assert HTTP status; hãy `verify(mock).introspect(token)`** để biết mock được gọi thật. Nếu `verify` thất bại mà request vẫn 200, có thể một filter/authorization khác đang cho qua.

Với `@MockitoBean`, option `enforceOverride=true` giúp test fail nếu dự kiến override một bean nhưng không có bean đó. Nhưng nếu ứng dụng tạo introspector qua auto-config có điều kiện hoặc test context slice khác, cần xác định bean lifecycle trước khi bật option.

Mocking không nên làm thay đổi behavior của ứng dụng production. Chỉ giữ annotation/fixtures trong test source.

## 18. Test invalid token bằng mock introspector

Trường hợp token sai:

```java
@Test
void inactiveTokenIsRejected() throws Exception {
    when(introspector.introspect("token-revoked"))
        .thenThrow(new BadOpaqueTokenException("Inactive token"));

    mvc.perform(get("/api/orders/123")
            .header("Authorization", "Bearer token-revoked"))
       .andExpect(status().isUnauthorized());

    verify(introspector).introspect("token-revoked");
}
```

`BadOpaqueTokenException` là ngoại lệ của Spring Security resource-server introspection. Spring authentication provider/filter xử lý đường lỗi theo configuration, thường thành **401** với Bearer challenge.

Đây là test quan trọng nhưng có giới hạn: nó **không chứng minh parser HTTP của `SpringOpaqueTokenIntrospector` biến `{"active":false}` thành lỗi**. Phần đó cần HTTP stub test ở tầng tiếp theo.

Không tạo `DefaultOAuth2AuthenticatedPrincipal` thành công cho token revoked, rồi hy vọng controller tự nhớ kiểm `active`. Logic inactive phải khiến authentication không được tạo.

## 19. Test phân biệt token không hợp lệ và token thiếu quyền

Có ba tình huống:

| Token | Request | Kỳ vọng |
| --- | --- | --- |
| Không có Bearer token | GET endpoint bắt `authenticated` | Thường `401` |
| Token inactive/revoked | GET Orders | Thường `401 invalid_token` |
| Token active chỉ có `orders:read` | POST Orders yêu cầu `orders:write` | Thường `403 insufficient_scope` |
| Token active có scope nhưng sai owner | GET order của user khác | `403` hoặc `404` theo policy |

Nếu dùng `MockMvc`, một test phù hợp:

```java
@Test
void readTokenCannotCallWriteEndpoint() throws Exception {
    givenIntrospectionFor("token-orders-read",
        "orders-user-42", "orders:read");

    mvc.perform(post("/api/orders")
            .header("Authorization", "Bearer token-orders-read")
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"item\":\"book\"}"))
       .andExpect(status().isForbidden());
}
```

`givenIntrospectionFor` là **helper giả định của test**, không phải Spring API. Chú ý CSRF configuration: nếu API dùng cookie/session, `POST` có thể bị chặn bởi CSRF trước authorization; cần phân biệt lỗi CSRF với thiếu scope. Trong API **Bearer-only stateless** đã có chính sách CSRF phù hợp, test mới đo đúng insufficient_scope.

Không “sửa test 403” bằng cách tắt toàn bộ authorization hoặc thêm `SCOPE_orders:write` cho fake principal; phải kiểm lý do thật.

## 20. HTTP stub: test chính SpringOpaqueTokenIntrospector

Khi muốn kiểm **wire contract**, đừng mock `OpaqueTokenIntrospector`. Hãy dùng implementation thật với một AS stub.

Một server test như **WireMock** có thể chạy tại `http://127.0.0.1:<random-port>`. Chỉ trong test mới được dùng loopback HTTP; staging/prod phải dùng TLS đúng trust.

```mermaid
sequenceDiagram
    autonumber
    participant T as JUnit/MockMvc
    participant RS as Spring Resource Server
    participant I as SpringOpaqueTokenIntrospector
    participant Stub as WireMock AS
    T->>RS: GET /api/orders/123 Bearer token-orders-read
    RS->>I: introspect(token-orders-read)
    I->>Stub: POST /oauth/introspect, Basic RS credential, token body
    Stub-->>I: 200 active=true, scope/aud/sub
    I-->>RS: OAuth2AuthenticatedPrincipal
    RS-->>T: 200 nếu đủ scope + owner
```

Test phải đo:

- HTTP method là **POST**.
- `Content-Type: application/x-www-form-urlencoded`.
- Body có `token=T` (và hint nếu app cấu hình).
- Có credential của RS trên request tới AS.
- URI không chứa `?token=T`.
- `active:false` khiến introspection thất bại.
- Scope được parser map thành `GrantedAuthority`.
- Không có raw token trong access logs/metrics.
- Timeout, HTTP 401/429/500, JSON sai không được chuyển thành authenticated principal.

WireMock/MockWebServer **không** phải thư viện Spring Security bắt buộc; chọn một theo test stack của dự án.

## 21. Ví dụ WireMock với dynamic port

Pseudocode gần Java/JUnit 5:

```java
@SpringBootTest
@AutoConfigureMockMvc
class HttpIntrospectionContractIT {

    static final WireMockServer as =
        new WireMockServer(options().dynamicPort());

    static {
        as.start();
    }

    @Autowired
    MockMvc mvc;

    @DynamicPropertySource
    static void properties(DynamicPropertyRegistry registry) {
        registry.add(
            "spring.security.oauth2.resourceserver.opaquetoken.introspection-uri",
            () -> as.baseUrl() + "/oauth/introspect"
        );
        registry.add(
            "spring.security.oauth2.resourceserver.opaquetoken.client-id",
            () -> "orders-rs-test"
        );
        registry.add(
            "spring.security.oauth2.resourceserver.opaquetoken.client-secret",
            () -> "local-fixture-secret"
        );
    }

    @AfterAll
    static void stopStub() {
        as.stop();
    }

    @BeforeEach
    void resetStub() {
        as.resetAll();
    }

    @Test
    void activeTokenIsSubmittedByPost() throws Exception {
        as.stubFor(post(urlEqualTo("/oauth/introspect"))
            .withHeader("Authorization", matching("Basic .+"))
            .withRequestBody(containing("token=token-orders-read"))
            .willReturn(okJson("""
              {
                "active": true,
                "sub": "orders-user-42",
                "scope": "orders:read",
                "aud": ["https://api.example.com/orders"]
              }
              """)));

        mvc.perform(get("/api/orders/123")
                .header("Authorization", "Bearer token-orders-read"))
           .andExpect(status().isOk());

        as.verify(postRequestedFor(urlEqualTo("/oauth/introspect"))
            .withRequestBody(containing("token=token-orders-read")));
    }
}
```

**Đây là skeleton minh họa**, không phải test file đầy đủ:

- Cần WireMock 3.x/JUnit/MockMvc imports đúng.
- Sử dụng WireMock static DSL hoặc `as.stubFor`/`as.verify` nhất quán.
- `@DynamicPropertySource` được Spring Test xử lý khi tạo context; static server phải chạy **trước**.
- Stub cần cấu hình controller, security chain, owner data phù hợp.
- Nếu app đã định nghĩa custom `OpaqueTokenIntrospector` bean, các properties có thể **không được dùng**; test phải xác minh bean thực sự là `SpringOpaqueTokenIntrospector` hoặc decorator sử dụng URI này.
- API Boot test autoconfigure package có khác biệt giữa major versions; tra phiên bản thực tế.
- Test example không bật TLS bởi vì loopback server của test. E2E staging phải kiểm TLS/hostname riêng.

**Tín hiệu thành công không chỉ là GET 200:** WireMock phải ghi nhận đúng HTTP request mà introspector đã gửi.

## 22. Kiểm chính xác credential Basic của RS

Trong test contract, header:

```http
Authorization: Basic <base64-encoded-client-id-and-secret>
```

thuộc **RS khi gọi AS introspection**, khác hoàn toàn:

```http
Authorization: Bearer token-orders-read
```

thuộc **client khi gọi RS**.

Test an toàn nên xác nhận credential phù hợp mà không log giá trị thật:

- RS dùng credential test-only `orders-rs-test`.
- Header tới AS không phải Bearer token của user.
- Secret được đưa từ test properties/fixture, không hardcode production key.
- Request body không chứa RS client secret.
- URL/query không chứa token hoặc secret.
- Header không được forward sang endpoint ngoài stub/AS tin cậy.

**Lưu ý Spring Security 6.5/7:** Builder `SpringOpaqueTokenIntrospector.withIntrospectionUri(uri).clientId(rawId).clientSecret(rawSecret).build()` xử lý encoding credential cho Basic authentication; input là **raw/unencoded** ID và secret. Các dự án nâng từ API cũ cần test case có dấu `+`, `:`, `%` hoặc ký tự đặc biệt theo hợp đồng để tránh double encoding và lỗi AS authentication.

Không assert secret bằng cách in toàn bộ request vào test failure output của CI; có thể so khớp nội bộ trong matcher rồi chỉ báo pass/fail.

## 23. Test JSON `active:false` phải đi qua HTTP parser

Mock AS trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active":false}
```

Test phải kiểm:

1. HTTP introspection trả **200** vì request được AS xử lý hợp lệ.
2. `SpringOpaqueTokenIntrospector` **không** trả principal authenticated.
3. Spring Resource Server từ chối Bearer token tại API.
4. Không trả metadata `sub`, `reason` hoặc `client_id` cho inactive token.
5. Log không bị gắn nhãn “AS down” khi thực tế AS đã xác nhận token inactive.

Một assertion ở HTTP stub test:

```java
as.stubFor(post(urlEqualTo("/oauth/introspect"))
    .willReturn(okJson("{\"active\":false}")));

mvc.perform(get("/api/orders/123")
        .header("Authorization", "Bearer token-revoked"))
   .andExpect(status().isUnauthorized());

as.verify(postRequestedFor(urlEqualTo("/oauth/introspect"))
    .withRequestBody(containing("token=token-revoked")));
```

Nếu test báo 200 dù AS trả `active:false`, cần kiểm **đường validation bị bypass**: custom introspector, mock bean còn tồn tại, filter chain mismatch hoặc endpoint `permitAll`.

## 24. Phân biệt AS 401 với inactive token trong tests

Hai kết quả HTTP rất khác:

**A — User token inactive**

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active":false}
```

**B — Credential của RS gọi AS bị từ chối**

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="introspection"
```

Test case B cần đảm bảo:

- Không tạo `OAuth2AuthenticatedPrincipal` hợp lệ.
- Không thay `401` của AS bằng “token revoked” trong audit.
- Không fallback sang xác thực “accept any Bearer”.
- Response tới client không leak AS client ID/secret hoặc request body.
- Metric phân biệt authentication failure của RS ở AS với user token inactive.

**Public HTTP status của RS** khi AS credential sai phụ thuộc Spring exception mapping/application handler: có thể là 5xx hoặc status khác được xử lý có kiểm soát, **không cần cứng nhắc assert 401**. Assert cốt lõi là **request được bảo vệ không trả nội dung và không được authenticate**.

Theo RFC 7662, nếu caller RS được phép introspect endpoint nhưng không được phép xem **token cụ thể**, AS phải trả `active:false` thay vì tiết lộ lý do. Thêm test token out-of-audience ở AS stub theo policy đó.

## 25. Test response malformed và các trạng thái AS khác

Những ca lỗi đáng đưa vào suite:

| HTTP AS | Body | Hành vi RS cần bảo đảm |
| --- | --- | --- |
| 200 | `{"active":true,...}` đủ metadata | Xác thực nếu toàn bộ checks đạt |
| 200 | `{"active":false}` | Không xác thực |
| 200 | `{}` | Không xác thực; `active` bắt buộc |
| 200 | `{"active":"true"}` | Không chấp nhận kiểu sai như boolean đúng |
| 200 | `{"active":null}` | Không chấp nhận |
| 200 | JSON cắt dở | Không xác thực |
| 200 | Content-Type sai | Theo parser/contract, không được fail open |
| 200 | `{"active":true}` thiếu `aud` khi RS bắt buộc | Reject do validator |
| 200 | `{"active":true,"exp":...}` quá khứ | Theo AS/RS expiry contract, không chấp nhận |
| 401 | RS credential sai | Lỗi AS integration, fail closed |
| 403 | RS thiếu quyền introspection | Lỗi AS integration, fail closed |
| 429 | Rate limited | Không trả dữ liệu protected, backoff có giới hạn |
| 500/503 | AS lỗi | Không trả dữ liệu protected |
| Timeout | Không có response đáng tin | Không trả dữ liệu protected |
| TLS/certificate error | Không thiết lập trust | Không tắt certificate validation |

**Điều cần test là invariant an ninh**; thông báo lỗi cuối ở API có thể khác nhau tùy Spring version, exception handler và gateway.

Không viết fake AS “trả `active=true` khi gặp lỗi” vì sẽ không phát hiện production fail-open.

## 26. Test dữ liệu metadata có kiểu khác nhau

RFC 7662 cho nhiều fields tùy chọn; dữ liệu từ AS cần được parse/validate theo contract.

Ví dụ `aud` có thể là string hoặc list:

```json
{"active":true,"aud":"https://api.example.com/orders","scope":"orders:read"}
```

```json
{"active":true,"aud":["https://api.example.com/orders"],"scope":"orders:read"}
```

Nếu custom validator chỉ chấp nhận list thì case string bị từ chối dù AS hợp lệ; nếu validator tự convert mọi object bằng `toString()`, có thể bỏ lọt dữ liệu sai.

Các ca cần kiểm:

- `scope` là chuỗi phân cách space theo RFC 7662, `orders:read orders:write`.
- `aud` string/list theo AS contract, không substring-match.
- `sub` có thể vắng với machine-to-machine token; chỉ yêu cầu khi endpoint cần user identity.
- `client_id` chỉ là OAuth client, không dùng thay user ID.
- `exp`/`iat`/`nbf` là numeric timestamp theo chuẩn; không chấp nhận cấu trúc sai nếu validator yêu cầu.
- `iss` được tin cậy theo AS config và issuer rules.
- `cnf` nếu token DPoP/mTLS-bound phải được kiểm riêng theo profile.

Nếu test chỉ có một response JSON “đẹp”, parser có thể lỗi khi AS/issuer khác trả shape hợp lệ nhưng hơi khác.

## 27. Test expiry và not-before bằng Clock giả

Các test thời gian không nên dùng:

```java
Thread.sleep(2000);
```

Vì chậm, flaky và không kiểm ranh giới chính xác. Với validator do ứng dụng viết, inject `java.time.Clock` để test:

```java
Clock fixed = Clock.fixed(
    Instant.parse("2030-01-01T10:00:00Z"),
    ZoneOffset.UTC
);
```

Test các mốc:

| `exp` / `nbf` | Thời gian giả | Kỳ vọng |
| --- | --- | --- |
| `exp = now + 60s` | now | Hợp lệ nếu điều kiện khác đạt |
| `exp = now` | now | Expired; reject |
| `exp = now - 1s` | now | Reject |
| `nbf = now + 10s` | now | Chưa usable |
| `nbf = now` | now | Có thể usable |
| `nbf = now - 1s` | now | Có thể usable |
| Token revoked trước exp | now | AS trả inactive, reject |
| Token thiếu exp | now | Xử lý theo contract AS/RS; không mặc nhiên cache vô hạn |

Trong RFC 7662, AS có trách nhiệm xác định `active` theo trạng thái của token, thường gồm time window/revocation. Nếu ứng dụng có validator `exp`/`nbf` riêng, test đúng ranh giới để phòng AS sai cấu hình.

**Không khẳng định SpringOpaqueTokenIntrospector built-in tự kiểm toàn bộ `aud`/`nbf`/`exp` theo chính sách ứng dụng**. Các ràng buộc ngoài `active` phải được xác nhận qua AS contract hoặc RS custom logic.

## 28. Test caching introspection và revocation

Nếu ứng dụng có cache wrapper quanh introspector, test cả hiệu năng và đúng đắn:

```text
10:00:00 Token T -> AS active=true, expires=10:10.
10:00:01 RS cache active=true TTL=5s.
10:00:02 AS revoke T.
10:00:03 Request khác dùng T -> có thể hit stale cache.
10:00:06 TTL hết -> AS active=false -> RS từ chối.
```

**Điểm học:** opaque token cho phép AS thay đổi trạng thái, nhưng cache có thể tạo **revocation visibility window**.

Test phải assert:

- Cache miss → gọi delegate đúng một lần.
- Cache hit trong TTL → policy cho phép dùng cached value.
- Hết TTL → introspect lại.
- `exp` sớm hơn TTL config → cache dừng trước `exp`.
- Invalidation event/revoke → entry mất hiệu lực nếu kiến trúc hỗ trợ.
- Lỗi AS không được cache là `active:true`.
- Token không rõ có thể có negative cache policy, phải hiểu rằng token `nbf` trong tương lai có thể thay trạng thái.
- Không lưu raw token vào cache key/log; dùng HMAC hoặc bí danh được bảo vệ.
- Response per-RS/tenant không được dùng lại ở context khác.

Nếu không có custom cache, đừng viết test kỳ vọng `SpringOpaqueTokenIntrospector` tự cache. Caching là **thiết kế ứng dụng**, cần test chính thành phần đó.

## 29. Cache test không sleep: fake clock và call counter

Một mô hình dễ test:

```java
final class MutableClock extends Clock {
    private Instant now = Instant.parse("2030-01-01T10:00:00Z");

    void advance(Duration duration) {
        now = now.plus(duration);
    }

    @Override
    public ZoneId getZone() {
        return ZoneOffset.UTC;
    }

    @Override
    public Clock withZone(ZoneId zone) {
        return Clock.fixed(now, zone);
    }

    @Override
    public Instant instant() {
        return now;
    }
}
```

Ở test, fake/cache wrapper được inject `Clock` và một `AtomicInteger calls`:

```text
first call: delegate.calls = 1
same T within TTL: delegate.calls = 1
clock.advance(TTL + epsilon)
same T after TTL: delegate.calls = 2
AS now returns inactive: access denied
```

Với nhiều replicas, còn phải test shared cache consistency, distributed invalidation và race conditions; fake clock trong một JVM **không chứng minh** production Redis/cluster hoạt động đúng.

Không dùng `Thread.sleep` để đo kiểm mốc TTL chỉ vì dễ viết; có thể phát sinh flaky test khi CI chậm hoặc scheduling jitter.

## 30. Cache isolation: issuer, Resource Server và tenant

Một bug nghiêm trọng:

```text
cache[HMAC(T)] = active=true + scope=orders:read + sub=orders-user.

Billing introspect T:
  cache hit returns Orders metadata
  -> Billing thấy dữ liệu Orders hoặc dùng nhầm quyền.
```

Cache key cần gắn **ngữ cảnh tin cậy** của caller, ví dụ:

```text
issuer_id | resource_server_id | tenant_id | policy_version
    | HMAC(K_cache, raw_access_token)
```

Test:

1. Orders hỏi T: delegate trả Orders projection.
2. Billing hỏi T: **không** hit Orders projection.
3. Tenant A hỏi T: không trả `sub` của tenant B.
4. Issuer staging và production không dùng chung token cache.
5. Policy version thay đổi làm cache cũ bị invalidate.
6. Không lộ raw token trong cache key/debug dumps.
7. Đảm bảo authorization metadata chỉ từ caller đã xác thực, không lấy `resource_server_id` tùy tiện từ query/header client.

**HMAC fingerprint vẫn là dữ liệu nhạy cảm có thể liên kết requests**; key HMAC phải được bảo vệ, retention phải hữu hạn và metrics không nên dùng token fingerprint làm high-cardinality label.

## 31. Thử mạng lỗi: timeout, connection refused và AS overload

Một contract test không chỉ có responses tức thời. Dùng HTTP stub để mô phỏng:

- Connect timeout.
- Read timeout/response delay.
- Connection reset.
- HTTP 429 với retry indication.
- HTTP 503/500.
- Invalid TLS server certificate.
- Redirect tới host khác.
- AS trả partial body rồi disconnect.

Mục tiêu:

```text
AS unavailable / no trusted result
  -> no authenticated principal from that request
  -> no business data response
  -> bounded retries, bounded latency
  -> operational error metric without raw token
```

**Không tự yêu cầu public HTTP API luôn trả 401 khi AS timeout**: đây là lỗi không thể xác minh, khác với AS đã xác nhận `active:false`. Tùy handler, RS có thể trả 503 hay 5xx; test nên assert nội dung bảo vệ không bị trả về và lỗi được phân loại đúng.

Cũng không tự “chuyển sang kiểm JWT offline” hoặc `acceptBearerTemporarily()` nếu kiến trúc đang yêu cầu introspection và chưa có security policy cho fallback.

## 32. Thử timeout và retry budget định lượng

Giả sử ứng dụng yêu cầu:

```text
connect timeout = 1s
read timeout = 2s
max attempts = 2
total introspection budget <= 4s
circuit breaker opens after sustained failures
```

Đây là **ví dụ SLO**, không phải mặc định Spring Security.

Test assertions:

- Không có retry vô hạn.
- Số lần AS stub nhận request ≤ policy.
- Request không kéo dài vô hạn khi AS treo.
- Trễ vượt budget → fail closed.
- Retry không gửi bearer token tới host mới qua redirect.
- Circuit breaker không biến failure thành principal hợp lệ.
- Khi AS hồi phục, hệ thống có thể xác minh lại token đúng (không cache `active:true` tưởng tượng).

Nếu dùng `RestClient`/`RestTemplate`/HTTP connector custom, test phải đảm bảo **chính introspector production dùng client này**. Đặt YAML `app.security.introspection.timeout: 2s` mà chưa bind/use ở code **không chứng minh timeout đang hoạt động**.

## 33. Bài toán concurrency: 100 requests cùng một opaque token

Giả sử 100 concurrent requests đều mang T, cache đang trống. Nếu mỗi request gọi AS, RS có thể gây **introspection stampede**.

Test multi-thread:

1. Dùng `CountDownLatch` đồng thời khởi động nhiều calls.
2. Đảm bảo `OpaqueTokenIntrospector`/wrapper thread-safe.
3. Cache có thể dùng single-flight nếu policy đã thiết kế.
4. Kết quả cho tất cả request phải có **cùng chính sách xác thực**, không bị race làm bỏ check.
5. Nếu AS trả inactive giữa chừng, không trả principal active từ dữ liệu chưa xác minh.
6. Nếu cache invalidate khi revoke, requests kế tiếp phải quan sát trạng thái mới theo SLA.
7. Không trộn response của T1 với T2.
8. Connection pool và timeout không làm thread pool/resource exhaustion không giới hạn.

Cần xem **tính nhất quán và ranh giới lỗi**, không chỉ đếm delegate calls. Single-flight là một tối ưu tùy chọn; nếu không có, test nên đo QPS/latency và xác nhận không fail open.

## 34. Test quyền riêng tư của metadata introspection

Một `OAuth2AuthenticatedPrincipal` có thể chứa:

```json
{
  "active": true,
  "sub": "orders-sub-42",
  "client_id": "storefront-web",
  "scope": "orders:read",
  "aud": ["https://api.example.com/orders"],
  "exp": 1893492900,
  "username": "alice@example.com"
}
```

Không được tự serialize `principal.getAttributes()` ra response API hoặc log để debug.

Test nên xác nhận:

- Controller chỉ trả DTO dữ liệu được phép, không toàn bộ introspection response.
- Logs không chứa raw opaque token, `Authorization` header, AS client secret.
- Nếu `username`/email không cần, RS không sử dụng/phát tán nó.
- Nếu AS per-RS projection, Orders không thấy fields Billing.
- `sub` pseudonymous per-RS/tenant không bị ánh xạ sai.
- Error response không tiết lộ token record hoặc reason AS internal.
- Cache TTL và backup retention phù hợp.

Một snapshot test “full introspection response” lưu email/user ID thật có thể tự tạo **privacy leakage mới**. Dùng fake data và assert những fields được phép tồn tại thay vì snapshot mọi metadata.

## 35. Token binding: kiểm thử introspector chưa đủ kiểm DPoP/mTLS

Nếu opaque access token là sender-constrained:

- Với **DPoP** (RFC 9449), RS cần kiểm DPoP proof signature, `jti`, `htm`, `htu`, `ath` và public key thumbprint khớp `cnf.jkt`.
- Với **mTLS certificate-bound** token (RFC 8705), RS phải kiểm client certificate/peer thumbprint khớp `cnf.x5t#S256`.
- Introspection `active:true` chỉ xác nhận trạng thái và trả metadata confirmation, **không chứng minh request hiện tại sở hữu private key**.

Ví dụ metadata:

```json
{
  "active": true,
  "aud": ["https://api.example.com/orders"],
  "scope": "orders:read",
  "cnf": {
    "jkt": "<bound-public-key-thumbprint>"
  }
}
```

Test:

| Đường test | Kỳ vọng |
| --- | --- |
| Introspection trả `cnf.jkt` | Parser giữ đúng metadata theo contract |
| Request DPoP proof ký sai key | RS từ chối |
| Request có token T nhưng không có proof | RS từ chối nếu T bound DPoP |
| Request mTLS-bound nhưng peer cert khác | RS từ chối |
| Introspection missing `cnf` khi binding required | Fail closed |

**Không kết luận DPoP/mTLS được test chỉ vì `OpaqueTokenIntrospector` trả principal.** Sender binding thường nằm ở layer kiểm proof/TLS riêng; Spring Bearer resource server mặc định không làm tất cả kiểm đó.

## 36. Multi-issuer và multi-tenant introspection

Khi AS không chỉ có một issuer:

```text
tenant-A -> https://auth-a.example.com/introspect
tenant-B -> https://auth-b.example.com/introspect
```

Test phải chứng minh:

- Request tenant A không làm RS gửi token tới AS tenant B.
- Không tin `iss` từ chuỗi opaque token hoặc query client tự khai.
- `AuthenticationManagerResolver` hoặc routing custom được thiết kế với **trusted tenant context**.
- RS credentials, TLS trust và cache namespace tách theo issuer/tenant.
- Token của AS staging không được nhận bởi production RS.
- Một tenant không được introspect tokens của tenant khác.
- Metadata `sub`/scope/audience không leak chéo tenants.
- Failure của một AS không biến toàn hệ thống thành bearer accept-all.

Với opaque token RS không thể suy issuer từ payload một cách đáng tin. Routing phải dựa trên cấu hình và tenant context đã xác minh, hoặc một contract đã được phê duyệt.

## 37. Kiểm thử reactive stack: khác Servlet API

| Thành phần | Servlet | WebFlux |
| --- | --- | --- |
| Security builder | `HttpSecurity` | `ServerHttpSecurity` |
| Introspector | `OpaqueTokenIntrospector` | `ReactiveOpaqueTokenIntrospector` |
| Security chain | `SecurityFilterChain` | `SecurityWebFilterChain` |
| HTTP test | `MockMvc` | `WebTestClient` |
| Principal context | `SecurityContextHolder` | Reactor security context |

Đừng copy một test chỉ dùng `MockMvc` sang WebFlux rồi gọi đó là coverage cho reactive introspector.

Một test reactive minh họa:

```java
webTestClient.get()
    .uri("/api/orders/123")
    .headers(headers -> headers.setBearerAuth("token-orders-read"))
    .exchange()
    .expectStatus().isOk();
```

Chỉ có ý nghĩa là introspection thật/mocked đúng khi `ReactiveOpaqueTokenIntrospector` đã được gắn vào `SecurityWebFilterChain` và test server dùng cấu hình phù hợp.

Reactive errors có thể được biểu diễn bằng `Mono.error(...)`; timeout/cancellation cần test theo Reactor lifecycle. Không bọc `Blocking OpaqueTokenIntrospector` trực tiếp vào event loop không kiểm soát.

## 38. Test từ chối Bearer token ở query và header mơ hồ

`DefaultBearerTokenResolver` mặc định nhận Bearer token ở `Authorization` header, **không bật query/form parameter**.

Các request negative:

```http
GET /api/orders/123?access_token=token-orders-read HTTP/1.1
Host: orders.example.com
```

```http
GET /api/orders/123 HTTP/1.1
Host: orders.example.com
Authorization: Basic <credentials>
```

Kỳ vọng ở một API **Bearer-only và endpoint cần auth**: không coi hai request này là Bearer authentication hợp lệ.

Cũng test:

- Header `Authorization: Bearer` thiếu token.
- Bearer token chứa ký tự không hợp lệ.
- Multiple `Authorization` headers/transport ambiguity.
- Header có Bearer và query token đồng thời theo resolver policy.
- Case-insensitive scheme handling theo RFC 6750.
- Proxy strip/mutate `Authorization`.
- Không log raw token trong URL hoặc request headers.

Đừng bật query parameter chỉ để một test legacy pass: đó là đường rò bearer token qua URL, logs, referrer và monitoring.

## 39. Ma trận kiểm thử bắt buộc cho introspector

| Lớp | Ca kiểm | Kỳ vọng |
| --- | --- | --- |
| **Unit** | Valid token fake | Principal đúng |
| Unit | Unknown token fake | `BadOpaqueTokenException` |
| Unit | `aud` string đúng | Pass |
| Unit | `aud` list đúng | Pass |
| Unit | `aud` Billing khi Orders required | Reject |
| Unit | Thiếu `aud` khi required | Reject |
| Unit | `aud` sai kiểu | Reject |
| Unit | `iss` sai issuer | Reject |
| Unit | `tenant` sai | Reject |
| Unit | Thiếu `sub` khi endpoint owner check cần | Reject |
| Unit | Scope rỗng | Không có quyền nhạy cảm |
| Unit | Scope lạ/sai kiểu | Không tự cấp quyền |
| **MockMvc test support** | `opaqueToken()` + `SCOPE_orders:read` | Kiểm route/method security |
| MockMvc support | Principal custom | Controller thấy đúng attributes |
| **MockMvc filter** | Header Bearer đúng | Provider gọi introspector |
| MockMvc filter | Header không có Bearer | 401 nếu endpoint bắt buộc |
| MockMvc filter | Bad token | 401 hoặc failure handler phù hợp |
| MockMvc filter | Token active thiếu scope | 403 khi cần write |
| MockMvc filter | Wrong owner/tenant | 403/404 theo policy |
| MockMvc filter | Mock introspector không được gọi nhưng test 200 | Test phải fail bằng verify |
| **HTTP stub** | POST form tới `/introspect` | AS stub nhận đúng token |
| HTTP stub | RS Basic credential | Đúng, không log secret |
| HTTP stub | `200 active:true` | Principal/authorities đúng |
| HTTP stub | `200 active:false` | Không xác thực |
| HTTP stub | `200 {}` | Không xác thực |
| HTTP stub | `active:"true"` | Không chấp nhận kiểu sai |
| HTTP stub | JSON malformed | Không xác thực |
| HTTP stub | AS HTTP 401/403 | Không fail open |
| HTTP stub | AS 429/500/503 | Không fail open |
| HTTP stub | Network timeout | Không fail open |
| HTTP stub | HTTP redirect sang host lạ | Không forward credentials/token |
| HTTP stub | Special chars trong RS client secret | Đúng encoding theo Spring version |
| HTTP stub | Token đưa vào query | Không được phép |
| **Security** | `active:true`, audience Billing | Từ chối ở Orders |
| Security | `active:true`, scope write thiếu | Từ chối |
| Security | `active:true`, `exp` trong quá khứ | Theo contract, không usable |
| Security | `nbf` trong tương lai | Không usable |
| Security | Revoke T | Không dùng sau window được phép |
| **Cache** | Miss rồi hit trong TTL | Gọi delegate theo policy |
| Cache | TTL quá `exp` | Bị giới hạn |
| Cache | Revocation event | Invalidate đúng |
| Cache | Orders/Billing cùng token | Không lẫn metadata |
| Cache | Tenant A/B | Không lẫn metadata |
| Cache | AS outage với cache expired | Fail closed |
| **Concurrency** | 100 requests cùng T | Không race gây allow sai |
| Concurrency | Cache stampede | Không khuếch đại vô hạn |
| **Privacy** | Logs chứa Bearer/secret | Test phát hiện và fail |
| Privacy | Controller trả nguyên attributes | Test phát hiện và fail |
| **Binding** | DPoP token thiếu proof | Reject khi policy required |
| Binding | mTLS token cert sai | Reject khi policy required |
| **Reactive** | WebFlux reactive introspector | Test bằng WebTestClient |
| **E2E** | AS thật issue/use/revoke | Trạng thái RS đổi theo SLA |
| E2E | Token từ issuer khác | Từ chối |
| E2E | Credential rotation | Không tạo bypass |

Không nhất thiết mọi project có đủ tất cả ca, nhưng **bộ tối thiểu** phải bao phủ token hợp lệ, inactive, sai audience/scope, RS credential hỏng, AS outage, raw Bearer pipeline và revoke/cache theo chính sách.

## 40. Ví dụ hệ thống Orders: test case xuyên suốt

Một hệ thống:

```text
Issuer:     https://auth.example.com
Introspect: https://auth.example.com/oauth/introspect
RS:         https://api.example.com/orders
Grant:      opaque access token, audience Orders
Scope:      orders:read / orders:write
Owner:      sub and tenant from verified principal
```

Thiết kế test end-to-end:

**Test A — GET hợp lệ**

AS trả `active:true`, `aud=Orders`, `scope=orders:read`, `sub=alice`. Order 123 thuộc alice/tenant A. Request được phép.

**Test B — Thiếu scope**

Cùng token gọi `POST /api/orders` cần `orders:write`. Spring authorization trả thiếu quyền; không dùng quyền có trong username/client_id để tự nâng cấp.

**Test C — Sai audience**

AS trả `active:true` nhưng `aud=Billing`. Audience validator từ chối, dù token có một scope tên giống Orders.

**Test D — Sai owner**

AS trả metadata hợp lệ và đúng scope, nhưng order 999 thuộc bob. Business ACL từ chối.

**Test E — Revoked**

AS trả `active:false`. Introspector không tạo principal, API từ chối.

**Test F — AS lỗi 401**

Credential RS gửi tới AS sai. RS không trả dữ liệu đơn hàng; audit ghi hạ tầng `introspection_caller_auth_failed`, không ghi “token revoked”.

**Test G — Cache cũ**

Sau revoke, Requests có thể thấy `active:true` cached trong TTL đã phê duyệt; test đo window, rồi đảm bảo request sau TTL bị từ chối.

**Test H — Privacy**

Không có raw T, client secret hoặc JSON introspection đầy đủ trong response/log.

Mỗi test phải mô tả **dữ liệu fixture**, **tầng được kiểm** và **assertion bảo mật**. Nếu dùng `opaqueToken()` trong test A nhưng muốn chứng minh POST introspection của Spring, hãy thêm HTTP stub test riêng.

## 41. Anti-pattern kiểm thử: những kết quả xanh nhưng thiếu bằng chứng

| Anti-pattern | Vấn đề | Cách sửa |
| --- | --- | --- |
| Chỉ dùng `@WithMockUser` | Không qua opaque token pipeline | Dùng Bearer header + introspector |
| Chỉ dùng `opaqueToken()` | Bỏ qua AS/introspection | Bổ sung HTTP contract tests |
| Mock `active:true` cho mọi token | Không kiểm invalid/revoke | Fixture allowlist + negative cases |
| HTTP stub trả body mà không verify POST | Có thể call sai endpoint/method | Assert request line, form body, credential |
| Assert duy nhất `status().isOk()` | Không xác minh principal/authority/owner | Verify introspector, response identity/ACL |
| Stub toàn bộ `AuthenticationManager` | Có thể bỏ qua provider/validation | Mock ở introspector/AS boundary |
| Test AS timeout nhưng handler trả 200 placeholder | Che lỗi fail-open | Assert protected data không trả |
| Dùng production token trong CI | Rò credential | Test-only synthetic tokens |
| Log full request/response khi test fail | Lộ secret và PII | Redact logs/traces |
| `Thread.sleep` để test TTL | Slow/flaky | Clock giả |
| Revoke test nhưng cache TTL 0 trong mọi môi trường | Bỏ sót behavior prod cache | Test cache wrapper thực với TTL |
| Cache key chỉ token | Cross-RS/tenant leak | Namespace policy/tenant/issuer |
| Đổi `@MockitoBean` nhưng mock không dùng | Test pass do đường khác | Verify invocation/bean wiring |
| HTTP 401 AS bị xem là `active:false` | Sai semantics | Tách AS credential failure |
| Không kiểm `aud` vì `active:true` | Token substitution | Fail-closed audience validator |
| Dùng JWT decoder test cho opaque | Test nhầm validation strategy | Test `OpaqueTokenIntrospector` path |
| Gắn DPoP `cnf` vào principal và gọi là done | Chưa verify proof | Sender-binding negative tests |

Nguyên tắc: **mỗi test phải có bằng chứng rằng code path muốn kiểm đã được thực thi**.

## 42. Checklist trước khi coi introspector đã được kiểm thử

### Contract và HTTP client

- [ ] Có test POST `/introspect` với form-urlencoded body.
- [ ] Có test `active:true` và `active:false` từ HTTP stub.
- [ ] Có test AS 401/403/429/5xx, malformed JSON và timeout.
- [ ] RS Basic/client credential được cấu hình đúng, không log.
- [ ] Token không xuất hiện trong query string, URL logs hoặc redirects.
- [ ] Có test TLS/trust/hostname tại integration environment phù hợp.
- [ ] Không sử dụng production secret/token trong fixtures.

### Spring Security integration

- [ ] Có test raw `Authorization: Bearer T` qua `SecurityFilterChain`.
- [ ] `verify(introspector).introspect(T)` hoặc tương đương khẳng định wiring.
- [ ] Có test `opaqueToken()` riêng cho controller/method authorization.
- [ ] Không coi `opaqueToken()` là test introspection.
- [ ] Đúng `SCOPE_` mapping, không tạo authority ngoài grant.
- [ ] Đúng 401 cho token invalid và 403 cho thiếu scope theo policy.
- [ ] Không filter khác tự chấp nhận token khi introspector từ chối.
- [ ] Servlet/Reactive test APIs được tách đúng stack.

### Bảo mật và vận hành

- [ ] Audience/issuer/tenant được kiểm theo trust contract.
- [ ] `exp`/`nbf`/revocation được kiểm ở AS/RS theo trách nhiệm rõ.
- [ ] AS outage không fail open.
- [ ] Cache TTL ≤ expiry và revocation SLO, invalidation được test.
- [ ] Cache cách ly issuer, RS, tenant và policy.
- [ ] Test concurrency không cho race làm chấp nhận token sai.
- [ ] DPoP/mTLS-bound token có proof/certificate tests nếu áp dụng.
- [ ] Principal/claims và logs không tiết lộ raw token/PII không cần.
- [ ] Có E2E staging với AS thật cho issuance/use/revoke.
- [ ] Đã phân biệt tests chạy được trong CI với ví dụ pseudocode cần hoàn thiện.

## 43. Câu hỏi tự kiểm tra

**1. `OpaqueTokenIntrospector` nhận đầu vào và trả gì?**  
Nhận chuỗi access token; nếu hợp lệ trả `OAuth2AuthenticatedPrincipal`, nếu không thì báo lỗi phù hợp.

**2. Dùng `.with(opaqueToken())` có gọi endpoint introspection không?**  
Không. Nó dựng Authentication cho MockMvc request.

**3. Cách test BearerTokenAuthenticationFilter dùng token HTTP thật là gì?**  
Gửi header `Authorization: Bearer T` qua `MockMvc` và mock bean `OpaqueTokenIntrospector`; verify bean được gọi.

**4. Cách test `SpringOpaqueTokenIntrospector` gửi HTTP POST đúng là gì?**  
Dùng WireMock/MockWebServer AS, assert method/form/header/token và response parsing.

**5. Vì sao `200 {"active":false}` phải bị từ chối?**  
HTTP 200 chỉ cho biết introspection request thành công; token vẫn inactive.

**6. AS trả 401 cho RS credential sai khác thế nào với token inactive?**  
Đó là authentication failure giữa RS–AS, không tự chứng minh token người dùng đã revoked.

**7. Token `active:true` nhưng audience sai có thể dùng ở Orders không?**  
Không. RS/AS phải áp audience contract; nếu RS yêu cầu `aud` mà thiếu/sai thì fail closed.

**8. `scope=orders:read` thường thành authority gì?**  
`SCOPE_orders:read`.

**9. Vì sao token active nhưng thiếu `orders:write` nên trả 403?**  
Authentication có thể đúng, nhưng authorization cho hành động viết không đủ.

**10. `BadOpaqueTokenException` được dùng trong test nào?**  
Test đường token không hợp lệ hoặc bị application validator từ chối; không dùng nó để biểu diễn AS outage một cách mù quáng.

**11. Có nên dùng `Thread.sleep` để test cache TTL không?**  
Không ưu tiên; dùng fake `Clock` để kiểm mốc chính xác và giảm flaky tests.

**12. Vì sao cache key cần issuer/RS/tenant?**  
Để không dùng metadata/projection của context khác và tránh cross-tenant disclosure.

**13. AS outage có cho phép token chưa introspect qua không?**  
Không. RS phải fail closed nếu không có kết quả hợp lệ theo policy.

**14. Vì sao test HTTP mock AS vẫn chưa đủ production E2E?**  
Stub không tái tạo đầy đủ registration, TLS, certificate, token state và revocation của AS thật.

**15. Vì sao `active:true` không cho phép tự động đọc order của user khác?**  
Cần owner/tenant/ACL ở business layer.

**16. Nếu test dùng mock introspector nhưng verify không thấy call, cần làm gì?**  
Kiểm `SecurityFilterChain`, resource-server DSL, bean override và matcher; không coi HTTP 200 là bằng chứng đúng.

**17. `@MockitoBean` và `@MockBean` có tương thích mọi version không?**  
Không. Cần theo Spring Framework/Boot version; `@MockitoBean` thuộc Framework 6.2+.

**18. Introspection trả `cnf.jkt` đã đủ chứng minh DPoP chưa?**  
Chưa. RS còn phải kiểm DPoP proof hợp lệ và ràng buộc với token/key.

**19. Các test credential ở AS nên dùng secret nào?**  
Chỉ test-only credential, không dùng production secret.

**20. Dấu hiệu bộ test introspector đáng tin là gì?**  
Nó chứng minh cả valid và invalid paths, request HTTP đúng, caller auth đúng, audience/scope/ACL không bị bỏ qua, fail-closed khi AS hỏng, cache/revocation có giới hạn và không lộ credential.

## 44. Tài liệu tham khảo

- [Spring Security — Testing OAuth 2.0 (MockMvc opaqueToken)](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html): khác biệt giữa `opaqueToken()` test support, injected `BearerTokenAuthentication` và mock introspector.
- [Spring Security — Servlet OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): introspection, `active`, scope/authority mapping, custom `OpaqueTokenIntrospector`.
- [Spring Security — SpringOpaqueTokenIntrospector Javadoc](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/SpringOpaqueTokenIntrospector.html): HTTP introspection implementation và constructor/builder.
- [Spring Security — SpringOpaqueTokenIntrospector.Builder Javadoc](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/SpringOpaqueTokenIntrospector.Builder.html): builder `clientId`/`clientSecret` và tự encoding credential.
- [Spring Security — Migration OAuth 2.0 to 7.0](https://docs.spring.io/spring-security/reference/migration-7/oauth2.html): thay đổi handling credential và API customizations.
- [Spring Framework — @MockitoBean and @MockitoSpyBean](https://docs.spring.io/spring-framework/reference/testing/annotations/integration-spring/annotation-mockitobean.html): mock override Spring test context.
- [Spring Framework — @DynamicPropertySource](https://docs.spring.io/spring-framework/reference/testing/annotations/integration-spring/annotation-dynamicpropertysource.html): inject AS mock URI/port động.
- [Spring Security — BearerTokenAuthenticationFilter Javadoc](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/web/authentication/BearerTokenAuthenticationFilter.html): filter nhận Bearer token qua HTTP.
- [Spring Security — OpaqueTokenAuthenticationProvider Javadoc](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/authentication/OpaqueTokenAuthenticationProvider.html): provider dùng introspector.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html): `active`, caller authentication, inactive response, metadata và caching.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html): transport và `WWW-Authenticate`.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749.html): OAuth roles/grants/token semantics.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009.html): token/grant revocation.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700.html): tránh token replay/leakage và thiết kế audience/scope.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449.html): sender-bound proof verification.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705.html): mTLS-bound token.
- [OWASP OAuth 2.0 Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OAuth2_Cheat_Sheet.html): test bảo vệ OAuth và access token.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): redaction logs và credential privacy.

> **Ghi nhớ:** Kiểm thử `OpaqueTokenIntrospector` phải vượt qua một test chỉ dựng mock principal. **`opaqueToken()` kiểm quyền ở controller, không kiểm HTTP introspection**; `MockMvc` với **Bearer header + mock introspector** kiểm Spring filter/provider wiring; **HTTP stub AS** kiểm POST/form/basic credentials, `active:true/false`, parsing và failures; **staging E2E** kiểm token lifecycle/revocation thật. Trên mọi tầng, **token không hợp lệ, sai audience/scope/tenant, AS outage hoặc metadata thiếu không bao giờ được chuyển thành authenticated principal chỉ vì muốn hệ thống chạy tiếp**. Cache phải có TTL/revocation policy và cách ly theo issuer/RS/tenant; log không lộ token/secret; DPoP/mTLS phải được kiểm ràng buộc ở lớp riêng khi áp dụng.
