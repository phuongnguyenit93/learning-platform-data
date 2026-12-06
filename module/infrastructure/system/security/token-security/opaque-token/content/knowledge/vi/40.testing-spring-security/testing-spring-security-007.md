# Test custom introspector trong Spring Security: kiểm thử chính sách opaque access token đến HTTP API

Khi Spring Security Resource Server dùng **opaque access token**, interface `OpaqueTokenIntrospector` là ranh giới quan trọng giữa **Bearer credential chưa được tin cậy** và **`OAuth2AuthenticatedPrincipal` có thể được đưa vào Spring Security**. Resource Server (RS) thường gửi access token đến **Authorization Server (AS)** theo **RFC 7662 Token Introspection**. Nhiều dự án phải tùy biến introspector để kiểm thêm `aud`, ánh xạ `scope` thành authorities, giới hạn client/tenant, dùng cache an toàn hoặc xử lý lỗi AS. Mỗi thay đổi này đều có thể làm một token không hợp lệ được chấp nhận nếu không được kiểm thử đúng tầng.

**Test custom introspector** không chỉ là mock phương thức `introspect()` để trả principal, rồi gọi controller và thấy HTTP 200. Bài kiểm thử cần chứng minh **implementation production** giữ đúng quan hệ: AS trả `active:true` → metadata được xác minh → áp policy của Resource Server → Authentication có quyền phù hợp; AS trả `active:false`, token sai audience, payload sai contract hoặc AS không khả dụng → **không có principal hợp lệ được tạo**. Khi kiểm HTTP, cần chứng minh Spring Security **đã wire đúng custom introspector** chứ không chạy một bean/default khác.

Bài thuộc chương **Testing Spring Security**, module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**: hiểu opaque token trong OAuth 2.0, so sánh với JWT, introspection, scope/audience, expiration/revocation, caching và failure handling. Nội dung tập trung **viết và kiểm thử custom `OpaqueTokenIntrospector` trong Spring Security Servlet/MVC**, kèm JUnit 5, Mockito, MockMvc, WireMock và integration/chaos test. Tên host, token, principal, secret và dữ liệu đều là **synthetic fixtures**; không sử dụng access token production.

> **Bất biến cốt lõi:** Custom introspector **không được tự coi chuỗi Bearer là principal hợp lệ**. Nó chỉ được trả `OAuth2AuthenticatedPrincipal` sau khi có kết quả xác minh đáng tin và policy đã đạt. `BadOpaqueTokenException` biểu thị token không được công nhận theo chính sách; **lỗi mạng, credential của RS hoặc AS unavailable không được “biến” thành kết luận token inactive**, càng không được fail-open.

## 1. Kết quả học tập và thế nào là một bài test đạt

Sau bài học, người học có thể:

1. Chỉ ra vị trí `OpaqueTokenIntrospector`, `OpaqueTokenAuthenticationProvider` và `BearerTokenAuthenticationFilter` trong Servlet filter chain.
2. Đặt **hợp đồng kiểm thử** cho delegate, audience, authority mapping, principal attributes, error classification và cache.
3. Viết custom introspector dùng **decorator pattern**, không tự phát minh token validation.
4. Dùng fake delegate/Mockito để kiểm số lần gọi, đúng raw token và kết quả/exception.
5. Dùng JUnit 5 test exact audience, invalid scopes, client credentials, tenant, expiry và missing metadata.
6. Dùng MockMvc với **raw `Authorization: Bearer ...`** đi qua real filter chain thay vì giả `Authentication`.
7. Dùng WireMock làm AS stub để xác nhận POST form introspection, RS caller authentication, response parsing và mapping.
8. Chứng minh AS `HTTP 200 {"active":false}` khác AS `HTTP 401` do secret RS sai; kiểm fallback fail-closed.
9. Test custom cache decorator: absolute TTL, per-RS cache namespace, revoke SLO, race và outage.
10. Viết regression test có **security outcome**: không thực thi controller/transaction khi token bị từ chối.

**Tiêu chí pass** phải trả lời rõ:

| Cần chứng minh | Assertion |
| --- | --- |
| Delegate thực sự được gọi? | Verify token được gửi đúng 1 lần khi cache miss; không lộ token ra nơi khác |
| Token inactive bị chặn? | Ném `BadOpaqueTokenException` ở introspector, HTTP 401 `invalid_token` |
| Wrong audience bị chặn? | AS **active:true**, `aud` sai, custom guard ném exception |
| Token đúng được ánh xạ đúng? | Principal name/attributes/authorities phù hợp, không cộng quyền trái policy |
| AS outage được phân loại đúng? | Không tạo Authentication, không gắn nhãn user token revoked |
| Bean được Spring dùng thật? | HTTP Bearer test + AS request/spy chứng minh chain gọi wrapper |
| Nghiệp vụ an toàn? | Protected handler không chạy và DB/queue không đổi khi bị từ chối |
| Cache an toàn? | Không dùng stale positive, không trộn metadata giữa issuers/RS/tenants |

## 2. Kiến trúc thực thi: custom introspector nằm ở đâu?

```mermaid
flowchart TD
    R["HTTP Authorization: Bearer T"] --> RES["BearerTokenResolver"]
    RES --> F["BearerTokenAuthenticationFilter"]
    F --> A["AuthenticationManager"]
    A --> P["OpaqueTokenAuthenticationProvider"]
    P --> C["Custom OpaqueTokenIntrospector"]
    C --> CACHE{"Validated cache hit?"}
    CACHE -- "No" --> DELEGATE["AS-backed OpaqueTokenIntrospector"]
    DELEGATE --> AS["Authorization Server RFC7662"]
    AS --> DELEGATE
    DELEGATE --> POLICY["aud/exp/client policy"]
    CACHE -- "Yes" --> POLICY
    POLICY --> PRINCIPAL["OAuth2AuthenticatedPrincipal"]
    PRINCIPAL --> P
    P --> AUTH["BearerTokenAuthentication"]
    AUTH --> SCTX["SecurityContext"]
    SCTX --> METHOD["Scope + Method + Object Authorization"]
    METHOD --> HANDLER["Controller / business service"]
```

Khi delegate hoặc policy **từ chối**, luồng phải **dừng trước business handler**. Khi AS không khả dụng, không được “lấy principal từ request header” để làm đường dự phòng.

**Các tầng có trách nhiệm khác nhau:**

- **BearerTokenResolver:** đọc credential từ HTTP, reject header sai/mơ hồ.
- **OpaqueTokenIntrospector:** xác minh token và trả verified principal hoặc failure.
- **OpaqueTokenAuthenticationProvider:** biến principal thành `BearerTokenAuthentication`.
- **SecurityFilterChain / AuthorizationManager:** kiểm route, HTTP method, `SCOPE_...`.
- **Domain/service layer:** kiểm owner, tenant, trạng thái object và chính sách nghiệp vụ.

**Đừng làm bài test tầng controller rồi suy ra introspection đã hoạt động.** `with(opaqueToken())` tạo authentication giả; custom introspector có thể chưa hề được gọi.

## 3. Vì sao cần custom introspector?

Spring Security có implementation introspection chuẩn, nhưng ứng dụng có thể cần ràng buộc thêm:

| Nhu cầu | Ví dụ | Test cần có |
| --- | --- | --- |
| **Audience admission** | RS Orders chỉ nhận `aud=orders-api` | `active:true` + wrong aud vẫn 401 |
| **Issuer/trust mapping** | Không đưa opaque token đến AS không tin cậy | Không SSRF/cross-AS token disclosure |
| **Scope/authority converter** | `orders.read` → `SCOPE_orders.read` | Không tự sinh `ROLE_ADMIN` |
| **Client identity** | Chỉ client `batch-sync` được gọi endpoint sync | Wrong client deny, khác end-user identity |
| **Principal type** | Client Credentials không giả `sub` của user | Service token không vượt user-only operation |
| **Attribute projection** | Không cho controller thấy dữ liệu riêng của AS | Chỉ giữ attribute cho phép, typed schema |
| **Tenant policy** | Token tenant phải có nguồn đáng tin | Client `X-Tenant` không đổi token tenant |
| **Cache** | Giảm AS load nhưng tôn trọng revocation SLO | Positive/negative TTL, isolation, race |
| **Resilience** | AS có timeout và circuit breaker | Không fail-open, không retry storm |
| **Audit** | Đếm invalid vs AS unavailable | Không log token/secret/PII |

**Không nhất thiết nhồi mọi thứ vào một class.** Tách decorator theo trách nhiệm sẽ dễ test hơn:

```text
AS-backed introspector
    -> safe caching decorator (nếu có)
    -> audience/token metadata admission
    -> authority projection/conversion
    -> verified principal

Request-level DPoP/mTLS proof + object authorization
    -> các lớp riêng ngoài introspection caching
```

**Thứ tự decorator quan trọng:** nếu cache chứa principal **đã map theo policy**, cache key phải có policy/RS caller context; nếu cache chứa metadata verified từ AS, **vẫn phải áp audience guard sau mỗi hit**. Test cả hai trường hợp.

## 4. RFC 7662 và hợp đồng `OpaqueTokenIntrospector`

Introspection request:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <orders-rs-test-credential>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opq_test_001&token_type_hint=access_token
```

Hai response chuẩn để test:

```json
{
  "active": true,
  "sub": "user-42",
  "aud": ["orders-api"],
  "scope": "orders.read orders.write",
  "client_id": "sales-portal",
  "exp": 1999999999
}
```

```json
{"active":false}
```

**RFC 7662:** field `active` là Boolean bắt buộc; `aud`, `scope`, `exp`, `sub`, `client_id` tùy chọn theo contract. Nếu RS bắt buộc có `aud`, phải **fail-closed khi thiếu**; không tự bịa từ Host/URL. AS có thể trả `active:false` cho token inactive/unknown hoặc caller không được xem token; không đủ căn cứ kết luận “chắc chắn đã revoke”.

**Phân biệt ba nhóm lỗi**:

| AS/RS condition | Kết luận | Hành vi custom introspector |
| --- | --- | --- |
| AS `HTTP 200 active:true`, policy hợp lệ | Verified token | Trả principal đã giới hạn quyền |
| AS `HTTP 200 active:false` | Token không được AS công nhận | Ném `BadOpaqueTokenException` |
| AS active:true nhưng `aud`/policy sai | Không hợp lệ cho RS | Ném `BadOpaqueTokenException` |
| AS HTTP 401 vì **credential introspection của RS** sai | **Không có token verdict** | Propagate lỗi dịch vụ/xác minh, không ném “expired token” |
| AS timeout/TLS/5xx | **Không có token verdict** | Lỗi dependency/fail-closed |
| HTTP 200 nhưng JSON `active` malformed | Protocol/schema failure | Không principal, không coi là active |

Trong Spring Security Servlet, provider thường chuyển `BadOpaqueTokenException` sang `InvalidBearerTokenException`, và các `OAuth2IntrospectionException` khác sang `AuthenticationServiceException`. **Kiểm loại exception thực tế trong version đang dùng**, không assert dựa vào message.

## 5. Test pyramid: tầng nào kiểm được điều gì?

| Tầng | Công cụ | Bằng chứng | Chưa thể chứng minh |
| --- | --- | --- | --- |
| **Pure unit** | JUnit fake delegate | Exact aud, mapping, exception | SecurityFilterChain/HTTP |
| **Interaction unit** | Mockito spy/verify | Delegate được gọi, đúng token, không gọi lại | AS HTTP format |
| **Provider unit** | `OpaqueTokenAuthenticationProvider` | Mapping verified principal / errors | HTTP 401/challenge |
| **MockMvc component** | SpringBootTest + real Bearer header | SecurityFilterChain gọi wrapper, route deny | AS transport nếu delegate fake |
| **AS-stub integration** | WireMock/MockWebServer | POST introspect, auth caller, active false/true parser | AS production token DB |
| **AS contract** | Test issuer/grant/revoke | Issuance-to-introspection lifecycle | Hạ tầng production đa vùng |
| **E2E** | Gateway + nhiều RS | Audience isolation, hop/challenge, side effects | Mọi race nếu không có fault control |
| **Chaos/concurrency** | Fake clock, latch, Redis test env | Cache/revocation/outage safety | Đủ quyền nghiệp vụ nếu không test object |

**Quy tắc vàng:** Với **mỗi custom behavior**, có **unit test nhắm chính policy** và **ít nhất một integration test chứng minh behavior được gắn vào đường request thực**.

## 6. Fixtures: token không chứa dữ liệu đáng tin, AS stub quyết định metadata

| Token synthetic | AS response | Expected custom outcome |
| --- | --- | --- |
| `T_ORDERS_READ` | active:true, aud=orders-api, scope=orders.read | Success + `SCOPE_orders.read` |
| `T_ORDERS_WRITE` | active:true, aud=orders-api, scope=orders.write | Success, không tự thêm read |
| `T_BILLING_WITH_ORDER_SCOPE` | active:true, aud=billing-api, scope=orders.read | **Wrong audience deny** |
| `T_MULTI_AUD` | active:true, aud=[orders-api,billing-api] | Theo recipient-set policy |
| `T_NO_AUD` | active:true, aud missing | Deny nếu aud mandatory |
| `T_BAD_AUD` | active:true, aud=[orders-api,17] | Deny malformed |
| `T_NO_SCOPE` | active:true, aud=orders-api, scope empty/missing | Principal có zero scopes; route deny |
| `T_REVOKED` | `active:false` | Deny invalid token |
| `T_EXPIRED` | `active:false` hoặc exp quá khứ theo AS policy | Deny |
| `T_UNKNOWN` | `active:false` | Deny |
| `T_CLIENT_CC` | active:true, aud=orders-api, client_id=batch-worker | Client/service semantics, không giả user |
| `T_AS_DOWN` | Timeout/HTTP 503 | Verification unavailable, không principal |
| `T_AS_AUTH_FAIL` | AS HTTP 401 với RS caller credential sai | Không phân loại như user token invalid |

**Mỗi test nên kiểm cả dữ liệu đúng và “near miss”.** Ví dụ `aud=orders-api-staging` phải **không match** `orders-api`; hai token cùng `sub` khác scope/audience phải không lấy nhầm cache.

## 7. Ví dụ custom policy: kiểm exact audience và delegate một lần

Một implementation tối giản, **không tự giải mã opaque token**:

```java
package example.security;

import java.util.Collection;
import java.util.Objects;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class AudiencePolicyIntrospector implements OpaqueTokenIntrospector {
    private final OpaqueTokenIntrospector delegate;
    private final String expectedAudience;

    public AudiencePolicyIntrospector(
            OpaqueTokenIntrospector delegate, String expectedAudience) {
        this.delegate = Objects.requireNonNull(delegate, "delegate");
        if (expectedAudience == null || expectedAudience.isBlank()) {
            throw new IllegalArgumentException("expectedAudience required");
        }
        this.expectedAudience = expectedAudience;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        OAuth2AuthenticatedPrincipal p = delegate.introspect(token);
        if (p == null || !matches(p.getAttribute("aud"))) {
            throw new BadOpaqueTokenException(
                "Access token is invalid for this resource");
        }
        return p;
    }

    private boolean matches(Object aud) {
        if (aud instanceof String one) {
            return expectedAudience.equals(one);
        }
        if (aud instanceof Collection<?> values && !values.isEmpty()) {
            for (Object value : values) {
                if (!(value instanceof String s) || s.isBlank()) {
                    return false; // Reject schema không đồng nhất.
                }
            }
            return values.contains(expectedAudience);
        }
        return false; // missing/null/number/object/empty => reject.
    }
}
```

**Đây là membership policy**, không có nghĩa multi-audience Bearer token luôn được phép; AS/RS có thể yêu cầu **single recipient** hoặc allowlist recipients. Để test điều đó, thêm một predicate riêng theo operation/profile.

**Tách trách nhiệm**: `AudiencePolicyIntrospector` chỉ kiểm đã verified metadata và không biến scope thành role. Delegate là nguồn AS introspection (hoặc verified cache). Không dùng giá trị `X-Audience` từ request để đặt expected audience.

## 8. Test pure unit không cần Mockito: fake delegate theo attribute

JUnit 5 giả verified principal do delegate trả:

```java
package example.security;

import static org.junit.jupiter.api.Assertions.*;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

class AudiencePolicyIntrospectorTest {

    private OpaqueTokenIntrospector asWithAud(Object aud) {
        return token -> {
            Map<String, Object> attributes = new HashMap<>();
            attributes.put("sub", "user-42");
            if (aud != null) attributes.put("aud", aud);
            return new DefaultOAuth2AuthenticatedPrincipal(
                "user-42", attributes, List.of());
        };
    }

    @Test
    void acceptsExactSingleAudience() {
        var policy = new AudiencePolicyIntrospector(
            asWithAud("orders-api"), "orders-api");
        assertEquals("user-42", policy.introspect("T_ORDERS_READ").getName());
    }

    @Test
    void rejectsOtherResourceEvenWithVerifiedPrincipal() {
        var policy = new AudiencePolicyIntrospector(
            asWithAud("billing-api"), "orders-api");
        assertThrows(BadOpaqueTokenException.class,
            () -> policy.introspect("T_BILLING_WITH_ORDER_SCOPE"));
    }

    @Test
    void substringDoesNotMatch() {
        var policy = new AudiencePolicyIntrospector(
            asWithAud("orders-api-v2"), "orders-api");
        assertThrows(BadOpaqueTokenException.class,
            () -> policy.introspect("T_SUBSTRING"));
    }

    @Test
    void supportsCollectionOfAudienceStrings() {
        var policy = new AudiencePolicyIntrospector(
            asWithAud(List.of("orders-api", "billing-api")), "orders-api");
        assertNotNull(policy.introspect("T_MULTI_AUD"));
    }

    @Test
    void rejectsMixedTypeCollection() {
        var policy = new AudiencePolicyIntrospector(
            asWithAud(List.of("orders-api", 123)), "orders-api");
        assertThrows(BadOpaqueTokenException.class,
            () -> policy.introspect("T_MALFORMED_AUD"));
    }

    @Test
    void rejectsMissingAudience() {
        var policy = new AudiencePolicyIntrospector(
            asWithAud(null), "orders-api");
        assertThrows(BadOpaqueTokenException.class,
            () -> policy.introspect("T_NO_AUD"));
    }
}
```

**Nên thêm cases:** `aud=""`, `[]`, `null`, `42`, map, list chứa null, wrong URI path/port/case, expected audience cấu hình rỗng. **Không thêm `ROLE_USER` tự động chỉ vì `sub` có giá trị**.

## 9. Mockito: kiểm đúng tương tác với delegate

```java
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

class AudienceDelegateInteractionTest {

    @Test
    void delegatesExactlyOnceWithTheUnmodifiedOpaqueToken() {
        OpaqueTokenIntrospector delegate =
            mock(OpaqueTokenIntrospector.class);
        var verified = new DefaultOAuth2AuthenticatedPrincipal(
            "user-42",
            Map.of("sub", "user-42", "aud", "orders-api"),
            List.of());
        when(delegate.introspect("opq_test_literal_T")).thenReturn(verified);

        var underTest =
            new AudiencePolicyIntrospector(delegate, "orders-api");
        assertSame(verified, underTest.introspect("opq_test_literal_T"));

        verify(delegate, times(1)).introspect("opq_test_literal_T");
        verifyNoMoreInteractions(delegate);
    }

    @Test
    void wrongAudienceStillInvokesDelegateBeforeRejecting() {
        OpaqueTokenIntrospector delegate =
            mock(OpaqueTokenIntrospector.class);
        var verified = new DefaultOAuth2AuthenticatedPrincipal(
            "user-42", Map.of("aud", "billing-api"), List.of());
        when(delegate.introspect("T_OTHER")).thenReturn(verified);

        var underTest =
            new AudiencePolicyIntrospector(delegate, "orders-api");
        assertThrows(
            org.springframework.security.oauth2.server.resource.introspection
                .BadOpaqueTokenException.class,
            () -> underTest.introspect("T_OTHER"));
        verify(delegate).introspect("T_OTHER");
        verifyNoMoreInteractions(delegate);
    }
}
```

**Mục đích verify:** không đưa token sang endpoint khác, không rewrite/truncate token, không gọi AS nhiều lần vô ý ở một invocation đơn lẻ. Khi có caching/retry layer, **số lần gọi delegate thay đổi theo policy**, cần test riêng chứ không ép `times(1)` cho mọi request.

**Tuyệt đối không snapshot/log raw token thật**. Synthetic token trong test có thể được assert như literal; production logs phải redact.

## 10. Unit test propagation: inactive khác AS unavailable

```java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OAuth2IntrospectionException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

class AudienceFailurePropagationTest {
    @Test
    void keepsInactiveVerdictAsInvalidToken() {
        OpaqueTokenIntrospector inactive = token -> {
            throw new BadOpaqueTokenException("Inactive");
        };
        var underTest = new AudiencePolicyIntrospector(
            inactive, "orders-api");
        assertThrows(BadOpaqueTokenException.class,
            () -> underTest.introspect("T_INACTIVE"));
    }

    @Test
    void keepsAsDependencyErrorDistinctFromInvalidToken() {
        OpaqueTokenIntrospector unavailable = token -> {
            throw new OAuth2IntrospectionException("AS timeout");
        };
        var underTest = new AudiencePolicyIntrospector(
            unavailable, "orders-api");
        var ex = assertThrows(OAuth2IntrospectionException.class,
            () -> underTest.introspect("T_UNVERIFIED"));
        assertFalse(ex instanceof BadOpaqueTokenException);
    }

    @Test
    void nullVerifiedPrincipalDoesNotBecomeSuccess() {
        OpaqueTokenIntrospector broken = token -> null;
        var underTest = new AudiencePolicyIntrospector(
            broken, "orders-api");
        assertThrows(BadOpaqueTokenException.class,
            () -> underTest.introspect("T_NULL"));
    }
}
```

**Lưu ý thiết kế:** một delegate trả `null` là vi phạm contract của một AS-backed verifier. Ví dụ guard trên **từ chối** null bằng `BadOpaqueTokenException` để fail closed; ứng dụng có thể muốn phân loại riêng là **protocol/implementation failure** thay vì token invalid. Quan trọng là **không trả authenticated principal** và phải có test yêu cầu đúng error mapping đã chọn.

**Không nên viết**:

```java
// SAI: làm mất sự phân biệt giữa token invalid và AS outage.
try {
    return delegate.introspect(token);
} catch (Exception e) {
    return new DefaultOAuth2AuthenticatedPrincipal(
        "guest", Map.of(), List.of());
}
```

## 11. Kiểm thử provider: từ BadOpaqueTokenException đến InvalidBearerTokenException

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import org.junit.jupiter.api.Test;
import org.springframework.security.authentication.AuthenticationServiceException;
import org.springframework.security.oauth2.server.resource.InvalidBearerTokenException;
import org.springframework.security.oauth2.server.resource.authentication.BearerTokenAuthenticationToken;
import org.springframework.security.oauth2.server.resource.authentication.OpaqueTokenAuthenticationProvider;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OAuth2IntrospectionException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

class CustomIntrospectorProviderTest {
    @Test
    void invalidTokenMapsToInvalidBearer() {
        OpaqueTokenIntrospector invalid = token -> {
            throw new BadOpaqueTokenException("Inactive");
        };
        var provider = new OpaqueTokenAuthenticationProvider(invalid);
        assertThrows(InvalidBearerTokenException.class,
            () -> provider.authenticate(
                new BearerTokenAuthenticationToken("T_REVOKED")));
    }

    @Test
    void dependencyFailureMapsToServiceException() {
        OpaqueTokenIntrospector unavailable = token -> {
            throw new OAuth2IntrospectionException("AS timeout");
        };
        var provider = new OpaqueTokenAuthenticationProvider(unavailable);
        assertThrows(AuthenticationServiceException.class,
            () -> provider.authenticate(
                new BearerTokenAuthenticationToken("T_AS_DOWN")));
    }
}
```

**Các exception classes, constructors và mapping có thể thay đổi giữa Spring Security releases**. Tách **test provider** khỏi **HTTP entry point test** để khi nâng framework biết chính xác behavior nào thay đổi.

## 12. Test attribute/authority mapping: verified không có nghĩa “muốn thêm quyền gì cũng được”

Một custom introspector có thể convert `scope`/metadata thành authorities. Sai sót ở converter là **privilege escalation**.

**Quy tắc gợi ý:** Chỉ chuyển các scopes đã được AS xác minh và policy RS cho phép; không diễn giải request header `X-Role`, `sub` hoặc `client_id` thành quyền quản trị. Spring Security Resource Server thường ánh xạ scopes thành `SCOPE_...`; nếu tự map phải test đầy đủ.

Ví dụ converter minh họa, **giữ nguyên các verified claims còn lại**:

```java
package example.security;

import java.util.ArrayList;
import java.util.Collection;
import java.util.LinkedHashSet;
import java.util.Map;
import java.util.Set;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class AllowedScopeProjector implements OpaqueTokenIntrospector {
    private final OpaqueTokenIntrospector delegate;
    private final Set<String> supportedScopes;

    public AllowedScopeProjector(
            OpaqueTokenIntrospector delegate, Set<String> supportedScopes) {
        this.delegate = delegate;
        this.supportedScopes = Set.copyOf(supportedScopes);
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        OAuth2AuthenticatedPrincipal p = delegate.introspect(token);
        if (p == null) {
            throw new BadOpaqueTokenException("Invalid access token");
        }
        Object claim = p.getAttribute("scope");
        Set<String> scopes = parseScope(claim);
        Collection<GrantedAuthority> authorities = new ArrayList<>();
        for (String scope : scopes) {
            if (supportedScopes.contains(scope)) {
                authorities.add(new SimpleGrantedAuthority("SCOPE_" + scope));
            }
        }
        Map<String, Object> verifiedAttrs = Map.copyOf(p.getAttributes());
        return new DefaultOAuth2AuthenticatedPrincipal(
            p.getName(), verifiedAttrs, authorities);
    }

    private static Set<String> parseScope(Object claim) {
        if (claim == null) return Set.of(); // Scope optional.
        if (claim instanceof String s) {
            if (s.isBlank()) return Set.of();
            Set<String> items = new LinkedHashSet<>();
            for (String part : s.split(" ")) {
                if (!part.isBlank()) items.add(part);
            }
            return items;
        }
        if (claim instanceof Collection<?> list) {
            Set<String> items = new LinkedHashSet<>();
            for (Object value : list) {
                if (!(value instanceof String str) || str.isBlank()
                        || str.indexOf(' ') >= 0) {
                    throw new BadOpaqueTokenException("Malformed scope");
                }
                items.add(str);
            }
            return items;
        }
        throw new BadOpaqueTokenException("Malformed scope");
    }
}
```

**Đây là profile minh họa**: AS RFC 7662 thường trả `scope` dạng space-delimited string; một số Spring delegates có thể chuẩn hóa thành collection. Production cần validate đúng grammar/canonicalization và loại bỏ authorities không mong muốn. `Map.copyOf` từ chối null trong attributes; nếu AS profile cho phép null thì cần xử lý schema trước, không mặc định converter sẽ chịu mọi payload.

**Không nên tự map `scope=admin` → `ROLE_ADMIN`** nếu không có contract cho phép. Một `SCOPE_orders.read` không đồng nghĩa quyền sở hữu mọi order.

## 13. JUnit cho authority projection: scope không được biến thành role ngoài hợp đồng

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import java.util.Map;
import java.util.Set;
import org.junit.jupiter.api.Test;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

class AllowedScopeProjectorTest {
    private OpaqueTokenIntrospector withScope(Object scope) {
        return token -> new DefaultOAuth2AuthenticatedPrincipal(
            "user-42", Map.of("sub", "user-42", "scope", scope),
            List.of());
    }

    @Test
    void acceptsOnlyAllowedVerifiedScopes() {
        var projector = new AllowedScopeProjector(
            withScope("orders.read billing.pay orders.read"),
            Set.of("orders.read", "orders.write"));

        var principal = projector.introspect("T1");
        assertEquals(1, principal.getAuthorities().size());
        assertTrue(principal.getAuthorities().stream()
            .anyMatch(a -> a.getAuthority().equals("SCOPE_orders.read")));
        assertFalse(principal.getAuthorities().stream()
            .anyMatch(a -> a.getAuthority().equals("ROLE_ADMIN")));
    }

    @Test
    void handlesCollectionRepresentationAfterFrameworkNormalization() {
        var projector = new AllowedScopeProjector(
            withScope(List.of("orders.write", "orders.read")),
            Set.of("orders.read", "orders.write"));
        assertEquals(2,
            projector.introspect("T2").getAuthorities().size());
    }

    @Test
    void missingScopeDoesNotCreateImplicitAuthority() {
        OpaqueTokenIntrospector noScope = token ->
            new DefaultOAuth2AuthenticatedPrincipal(
                "user-42", Map.of("sub", "user-42"), List.of());
        var projector = new AllowedScopeProjector(
            noScope, Set.of("orders.read"));
        assertTrue(projector.introspect("T3").getAuthorities().isEmpty());
    }
}
```

**Test `withScope` chỉ truyền giá trị non-null** (vì `Map.of` không nhận null). Nếu cần test `scope=null`, tạo mutable map hoặc bỏ claim, không ghi `Map.of("scope", null)` rồi tưởng lỗi đó do introspector.

**Cẩn thận với converter nhiều lớp:** Nếu AS delegate đã trả `SCOPE_...` authorities rồi custom projector **cộng dồn** thay vì tái tạo theo allowlist, scope không mong muốn có thể lọt lại. Test kiểm **exact set** authorities thay vì chỉ “có `SCOPE_orders.read`”.

## 14. Principal identity và type: user token khác client credentials token

Không phải token nào cũng đại diện người dùng. Với `client_credentials`, token thường đại diện OAuth client/service, có thể không có end-user `sub` theo AS profile.

| AS metadata | Principal cần bảo toàn | Negative test |
| --- | --- | --- |
| `sub=user-42`, `client_id=sales-portal` | End-user theo trusted claim | Không lấy `client_id` thay `sub` |
| `client_id=batch-worker`, không có `sub` | Service identity theo policy | Không tự cấp `user-42` hoặc ROLE_USER |
| `sub=user-42`, `tenant=tenant-a` | Subject và tenant đáng tin | Không tin `X-Tenant: tenant-b` |
| `act`/actor claims theo token exchange profile | Actor và subject phân biệt | Không “flatten” thành một người dùng |
| `scope=orders.read` | `SCOPE_orders.read` nếu policy cho phép | Không tự thêm write/admin |
| `exp` quá khứ khi RS bắt buộc expiry | Token-level reject | Không tạo principal vì aud đúng |

**Test không được chỉ assert `principal.getName() != null`**. Phải assert nguồn name, ý nghĩa identity và domain authorization theo loại grant. Một service token có đủ audience và scope `orders.sync` không tự được phép đọc dữ liệu cá nhân của user.

### Ví dụ test principal identity

```java
// Fragment: underTest là projector production nhận delegate đã verified.
var principal = underTest.introspect("T_CLIENT_CC");
assertEquals("batch-worker", principal.getAttribute("client_id"));
assertFalse(principal.getAuthorities().stream()
    .anyMatch(a -> a.getAuthority().equals("ROLE_ADMIN")));
// Với endpoint user-only, còn phải có authz guard phân biệt service principal.
```

**Bảo mật thông tin:** Không đưa tất cả AS metadata vào controller chỉ vì framework cho phép `principal.getAttributes()`. Nếu cần projection tối thiểu, test các field **được giữ** và **bị loại bỏ**; bảo đảm không làm mất issuer/tenant/binding context cần cho policy tiếp theo.

## 15. Cấu hình Spring Boot và dependencies test theo phiên bản

Ví dụ Spring Boot property config cho Orders RS:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: orders-rs-introspection
          client-secret: ${ORDERS_RS_INTROSPECTION_SECRET}
app:
  security:
    expected-audience: orders-api
```

**Các dependencies thường cần**:

- `spring-boot-starter-security` và `spring-boot-starter-oauth2-resource-server`.
- `spring-boot-starter-test` (JUnit 5, Mockito, Spring Test theo BOM).
- `spring-security-test` để dùng security test helpers.
- WireMock cho AS-stub HTTP integration (artifact phụ thuộc major version và JUnit 5 compatibility).

Ví dụ Maven **fragment không gắn version cố định**:

```xml
<dependencies>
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
</dependencies>
```

**Không đưa WireMock version bất kỳ vào project chỉ vì ví dụ**: chọn phiên bản phù hợp Java, Spring Boot BOM và test framework thực tế. Code mẫu dưới đây dùng API WireMock `WireMockServer`/DSL phổ biến; dependency thực cần được kiểm trong build/QA sau STEP 4.

**`client-id`/`client-secret` là credential của RS để hỏi AS**, khác với `client_id` trong introspection metadata (OAuth client được cấp token). Test caller authentication phải dùng **test-only secret**, không ghi production credentials vào source.

## 16. Bean wiring: custom wrapper phải thật sự được Resource Server sử dụng

Một bean mẫu cho Spring Security hỗ trợ `SpringOpaqueTokenIntrospector.withIntrospectionUri(...)` (đối chiếu 6.5+/stack dự án):

```java
package example.security;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.SpringOpaqueTokenIntrospector;

@Configuration
class OrdersIntrospectionConfiguration {
    @Bean
    OpaqueTokenIntrospector opaqueTokenIntrospector(
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
            String introspectionUri,
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
            String rsClientId,
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
            String rsClientSecret,
            @Value("${app.security.expected-audience}")
            String expectedAudience) {

        OpaqueTokenIntrospector asDelegate = SpringOpaqueTokenIntrospector
            .withIntrospectionUri(introspectionUri)
            .clientId(rsClientId)
            .clientSecret(rsClientSecret)
            .build();

        return new AudiencePolicyIntrospector(asDelegate, expectedAudience);
    }
}
```

**Thực tế có thể thêm scope converter/cache decorator**:

```java
// Pseudocode thành phần: mỗi decorator có test riêng.
OpaqueTokenIntrospector chain =
    new AudiencePolicyIntrospector(asDelegate, expectedAudience);
// chain = new AllowedScopeProjector(chain, supportedScopes);
// chain = new CacheDecorator(chain, boundedTtlAndContext);
return chain;
```

**Nếu cache bọc phía ngoài audience guard**, record có thể chứa principal đã authorize theo policy hiện hành; cache key **phải gắn expected audience/policy version**, và test sau policy change. Nếu cache nằm bên trong guard, guard cần được gọi **trên mọi cache hit**.

**Failure mode về Spring bean:**

- Một `@Bean OpaqueTokenIntrospector` mới có thể khiến auto-configuration back off, nhưng không tự bảo đảm bean đang được `SecurityFilterChain` dùng nếu chain gọi `.introspector(other)`.
- Nếu có nhiều beans/chains, matcher/order có thể chọn chain không có opaque security.
- Nếu có test `@MockBean`/`@MockitoBean` thay bean wrapper, integration test có thể bypass policy.
- Spring Boot/WebFlux khác Servlet; không áp Servlet-specific DSL cho reactive app.

**Cách xác minh duy nhất đáng tin là test request HTTP qua actual filter chain**, chứng minh AS stub nhận token và wrong-audience token bị chặn.

## 17. SecurityFilterChain với opaque Resource Server và route-scoped authorities

```java
package example.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class OrdersSecurityChain {
    @Bean
    SecurityFilterChain ordersSecurity(HttpSecurity http) throws Exception {
        return http
            // Chỉ với API Bearer-only, không auth bằng browser cookies.
            .csrf(csrf -> csrf.disable())
            .sessionManagement(s -> s
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/health/liveness").permitAll()
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.read")
                .requestMatchers(HttpMethod.POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.write")
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth2 -> oauth2
                .opaqueToken(Customizer.withDefaults()))
            .build();
    }
}
```

**Đừng nhầm hai lớp:**

1. Custom introspector xác minh **token và token-level policy** như audience, expiry.
2. Authorization rules kiểm **operation scopes**, rồi domain code kiểm **object owner/tenant**.

Một token có `active:true, aud=orders-api` nhưng không có `orders.write` phải **không** được POST. Một token có đúng scope nhưng sai audience phải bị từ chối **trước** authorization. Không có policy nào thay các lớp còn lại.

## 18. `opaqueToken()` test helper có thể đánh lừa người viết test

Ví dụ Spring Security Test:

```java
// Chỉ test controller authorization sau khi đã có Authentication.
mvc.perform(get("/api/orders/42")
        .with(opaqueToken().authorities(
            new SimpleGrantedAuthority("SCOPE_orders.read"))))
    .andExpect(status().isOk());
```

`with(opaqueToken())` đặt một **authenticated principal giả**. Nó **không** chứng minh:

- Raw Bearer header được parse đúng.
- `OpaqueTokenAuthenticationProvider` được gọi.
- AS đã introspect token.
- Custom audience/expiry/client guard chạy.
- Spring Security đã wire custom bean.
- Cache đúng caller/policy.
- AS errors được map thành 401/503 đúng.

**Vì vậy:** dùng `with(opaqueToken())` cho scope/ownership test sau authentication; dùng **`Authorization: Bearer T_SYNTHETIC`** với filter chain và stub/fake delegate cho **custom introspector test**.

## 19. MockMvc component test: HTTP Bearer đi qua custom introspector

Một test Spring Boot đầy đủ về mặt định hướng (app có `/api/orders/42` và security chain theo mục 17):

```java
package example.security;

import static org.hamcrest.Matchers.containsString;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import java.util.List;
import java.util.Map;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.context.annotation.Primary;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
@Import(CustomIntrospectorHttpTest.TestIntrospection.class)
class CustomIntrospectorHttpTest {
    @Autowired MockMvc mvc;
    @Autowired AtomicInteger delegateCalls;

    @TestConfiguration
    static class TestIntrospection {
        @Bean AtomicInteger delegateCalls() { return new AtomicInteger(); }

        @Bean @Primary
        OpaqueTokenIntrospector testPolicy(AtomicInteger delegateCalls) {
            OpaqueTokenIntrospector fakeAs = token -> {
                delegateCalls.incrementAndGet();
                if ("T_REVOKED".equals(token)) {
                    throw new BadOpaqueTokenException("Inactive");
                }
                String aud = "T_BILLING".equals(token)
                    ? "billing-api" : "orders-api";
                return new DefaultOAuth2AuthenticatedPrincipal(
                    "user-42",
                    Map.of("sub", "user-42", "aud", aud,
                           "scope", "orders.read"),
                    List.of(new SimpleGrantedAuthority("SCOPE_orders.read")));
            };
            return new AudiencePolicyIntrospector(fakeAs, "orders-api");
        }
    }

    @Test
    void wrongAudienceReturns401AndUsesPolicyBean() throws Exception {
        int before = delegateCalls.get();
        mvc.perform(get("/api/orders/42")
                .header("Authorization", "Bearer T_BILLING"))
            .andExpect(status().isUnauthorized())
            .andExpect(header().string(
                "WWW-Authenticate", containsString("invalid_token")));
        org.junit.jupiter.api.Assertions.assertEquals(
            before + 1, delegateCalls.get());
    }

    @Test
    void revokedTokenReturns401() throws Exception {
        mvc.perform(get("/api/orders/42")
                .header("Authorization", "Bearer T_REVOKED"))
            .andExpect(status().isUnauthorized());
    }
}
```

**Giới hạn và điều kiện quan trọng:**

- Nếu production app đã đăng ký một `OpaqueTokenIntrospector` có cùng bean name, không dùng `@Primary` và mặc nhiên tin nó thay đúng bean; cần test context cấu hình thay thế tương thích Boot version. Đặt cùng bean name có thể tạo bean override error.
- Nếu `SecurityFilterChain` gắn introspector trực tiếp bằng DSL, `@Primary` cũng **không bảo đảm** test wrapper được dùng. Lúc đó test cần thay chain configuration theo chủ đích.
- `delegateCalls` làm test dễ thấy filter đã gọi fake, nhưng **test negative vẫn cần positive control** với T_ORDERS và domain fixture phù hợp.
- Không chạy parallel test methods dùng shared state/caches nếu chưa isolate; `AtomicInteger` chỉ làm phép tăng thread-safe, không đảm bảo isolation giữa test methods.
- Test fake không chứng minh **AS HTTP protocol**. Cần WireMock ở mục sau.

## 20. WireMock AS stub: kiểm HTTP introspection và policy guard thật

Để chứng minh application dùng **custom wrapper + delegate AS qua network**, tạo AS stub nội bộ:

```mermaid
sequenceDiagram
    autonumber
    participant T as Integration test
    participant RS as Spring Orders Resource Server
    participant W as WireMock AS
    T->>RS: Bearer T_BILLING (HTTP)
    RS->>W: POST /introspect, test RS Basic credential
    W-->>RS: HTTP 200 active=true, aud=billing-api, scope=orders.read
    RS->>RS: Custom policy rejects wrong aud
    RS-->>T: 401 Bearer invalid_token
    T->>W: Verify actual request and caller
```

### SpringBootTest + WireMock

```java
import static com.github.tomakehurst.wiremock.client.WireMock.*;
import static com.github.tomakehurst.wiremock.core.WireMockConfiguration.options;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import com.github.tomakehurst.wiremock.WireMockServer;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class CustomIntrospectorAsStubTest {
    static final WireMockServer AS =
        new WireMockServer(options().dynamicPort());
    static { AS.start(); }

    @Autowired MockMvc mvc;

    @DynamicPropertySource
    static void asProperties(DynamicPropertyRegistry registry) {
        registry.add(
            "spring.security.oauth2.resourceserver.opaquetoken.introspection-uri",
            () -> AS.baseUrl() + "/introspect");
        registry.add(
            "spring.security.oauth2.resourceserver.opaquetoken.client-id",
            () -> "orders-rs-test");
        registry.add(
            "spring.security.oauth2.resourceserver.opaquetoken.client-secret",
            () -> "test-only-secret");
        registry.add("app.security.expected-audience", () -> "orders-api");
    }

    @BeforeEach
    void reset() { AS.resetAll(); }

    @AfterAll
    static void stop() { AS.stop(); }

    @Test
    void activeButWrongAudienceIsRejectedAtRs() throws Exception {
        AS.stubFor(post(urlEqualTo("/introspect"))
            .withRequestBody(containing("token=T_BILLING"))
            .willReturn(okJson(
                "{\"active\":true,\"sub\":\"user-42\","
              + "\"aud\":\"billing-api\",\"scope\":\"orders.read\"}")));

        mvc.perform(get("/api/orders/42")
                .header("Authorization", "Bearer T_BILLING"))
            .andExpect(status().isUnauthorized());

        AS.verify(1, postRequestedFor(urlEqualTo("/introspect"))
            .withRequestBody(containing("token=T_BILLING"))
            .withHeader("Authorization", matching("Basic .+")));
    }

    @Test
    void inactiveTokenIsRejected() throws Exception {
        AS.stubFor(post(urlEqualTo("/introspect"))
            .withRequestBody(containing("token=T_REVOKED"))
            .willReturn(okJson("{\"active\":false}")));
        mvc.perform(get("/api/orders/42")
                .header("Authorization", "Bearer T_REVOKED"))
            .andExpect(status().isUnauthorized());
    }
}
```

**Để test có giá trị:**

1. AS thực sự nhận `POST` từ **SpringOpaqueTokenIntrospector delegate** (hoặc real HTTP delegate tương ứng), và không có caching hit từ test khác.
2. Khi AS trả **`active:true + aud sai + scope hợp lệ cho route`**, denial phải đến từ wrapper, không phải missing scope.
3. AS request có đúng introspection caller credential (test-only) và `Content-Type: application/x-www-form-urlencoded`; `matching("Basic .+")` chỉ chứng minh scheme, **cần exact credential contract test riêng**.
4. `containing("token=T_BILLING")` minh họa, nhưng có thể match substring; robust test nên parse form URL-encoded và so exact token field/encoding.
5. Test AS 200 `active:false` độc lập với test HTTP 401 do RS caller auth fail.
6. Test này cần production-style bean wiring (mục 16) thực sự sử dụng AS URL từ `@DynamicPropertySource`. Nếu bean hardcode URI, verify request count sẽ phát hiện.
7. AS stub dùng HTTP local test; production phải dùng TLS validation và trusted endpoint. Không biến HTTP local thành cấu hình production.

## 21. AS client authentication: hai loại 401 không được nhầm nhau

Một custom introspector có thể trả wrong outcome nếu xử lý AS HTTP 401 không đúng:

```mermaid
sequenceDiagram
    autonumber
    participant Client as OAuth Client
    participant RS as Resource Server
    participant AS as Authorization Server
    Client->>RS: Bearer T1
    RS->>AS: Introspect T1 with WRONG RS secret
    AS-->>RS: HTTP 401 Unauthorized
    Note over RS: No token verdict. Do not label T1 revoked.
    RS-->>Client: No Authentication; 503 if custom mapping
```

**AS `HTTP 200 {"active":false}`** là **kết luận token không active** trong query hợp lệ. **AS HTTP 401** có thể nghĩa credential của chính RS gọi introspection bị từ chối theo RFC 7662 mục 2.3. Hai case đều không cấp quyền, nhưng khác **alerting, negative cache, client retry, incident response**.

Test AS stub:

| WireMock response | Expected custom/provider outcome |
| --- | --- |
| HTTP 200, `{"active":false}` | Token invalid → 401 Bearer `invalid_token` |
| HTTP 200, `{"active":true,"aud":"billing-api"}` | Custom guard rejects → thường 401 |
| HTTP 401 cho RS Basic secret | Verification dependency error; **không kết luận user token invalid** |
| HTTP 403 do RS caller thiếu quyền | Dependency/caller policy failure |
| HTTP 429/500/503 | Dependency unavailable, không fail-open |
| Timeout/TLS hostname mismatch | Không principal, không disable TLS |
| HTTP 200 JSON `{"active":"true"}` | Reject malformed schema/protocol, không mặc nhiên allow |

**HTTP 503 không mặc định ở mọi Spring Security version**. Nếu muốn mapping lỗi dependency thành 503, cần custom `AuthenticationEntryPoint`/failure handler theo chain và integration test actual behavior. **Không trả principal giả** để tránh 503.

## 22. Test exception → HTTP semantics với entry point và denied handler

| Input | Authentication / authorization | Client-facing expectation |
| --- | --- | --- |
| Không Bearer credential | No authenticated principal | 401 + `WWW-Authenticate: Bearer`, thường không `invalid_token` |
| Inactive token | `BadOpaqueTokenException` | 401 `invalid_token` |
| Active nhưng wrong audience | Custom `BadOpaqueTokenException` | Thường 401 `invalid_token` |
| Active, đúng aud nhưng thiếu `orders.read` | Authenticated, authorization denied | 403 `insufficient_scope`/403 |
| Active, đúng aud/scope nhưng sai tenant/owner | Domain policy denied | 403/404 theo business contract |
| Duplicate malformed Bearer headers | Resolver invalid request | 400 `invalid_request` theo strict policy |
| AS unavailable, cache miss | `AuthenticationServiceException` hoặc dạng tương ứng | Fail closed; 5xx/503 nếu custom handler |

**Không tự viết `@ControllerAdvice` rồi kỳ vọng bắt được authentication errors trong filter chain**. Spring Security có `BearerTokenAuthenticationEntryPoint` và `BearerTokenAccessDeniedHandler`; custom wiring phải kiểm response 401/403 thực tế và không làm mất `WWW-Authenticate`. `Error_description`/log không nên chứa raw token, `sub` hoặc AS secret.

## 23. End-to-end security outcome: không controller, không DB side effect

Một status 401 **không đủ** nếu ứng dụng/edge đã xử lý tác vụ trước khi trả lỗi:

```java
// Fragment test tích hợp với test repository/endpoint của dự án.
@Test
void wrongAudienceMustNotApproveOrder() throws Exception {
    var before = orderRepository.findSnapshot(42L);

    mvc.perform(post("/api/orders/42/approve")
            .header("Authorization", "Bearer T_BILLING"))
        .andExpect(status().isUnauthorized());

    var after = orderRepository.findSnapshot(42L);
    assertEquals(before, after);
    // Có thể spy verify orderService.approveOrder(...) never() được gọi.
}
```

**Đây là fragment domain-specific**, không phải API của Spring. Dự án cần chuẩn bị order fixture, test transaction/DB, event outbox và security matcher đúng path.

**Các negative assertions nên có:**

- Không chạy controller method (spy/verification hoặc in-memory invocation counter).
- Không thay DB row, version hoặc audit business record.
- Không publish event/queue/payment/email.
- Không thiết lập session SecurityContext chứa authenticated principal sau failure.
- Không làm lộ principal attributes/raw Bearer token qua response, log hoặc tracing.

**Test dương đối chứng:** same endpoint với T_ORDERS hợp lệ, đúng scope/owner, route thực sự có thể hoạt động theo policy. Nếu tất cả request đều 401 vì app lỗi, negative test đơn lẻ sẽ xanh giả.

## 24. Caching decorator: giảm tải AS nhưng không đổi tính đúng

Custom introspector thường cần **positive cache** để giảm độ trễ introspection. Nhưng một verified principal được cache **không tự trở thành hợp lệ vĩnh viễn**:

```mermaid
flowchart TD
    TOKEN["Bearer T"] --> KEY["HMAC fingerprint + trusted namespace"]
    KEY --> CACHE{"Cache record hợp lệ?"}
    CACHE -- "Hit + còn absolute TTL" --> POLICY["Re-check current RS aud/scope/objects"]
    CACHE -- "Miss/expired" --> AS["AS introspection"]
    AS -- "active:true" --> TTL["Compute bounded absolute expiry"]
    TTL --> CACHEWRITE["Cache verified projection theo policy"]
    CACHEWRITE --> POLICY
    AS -- "active:false" --> DENY["BadOpaqueTokenException"]
    AS -- "timeout/5xx" --> FAIL["Verification unavailable; no principal"]
```

**Hợp đồng cache cần test trước code:**

| Điều kiện | Kỳ vọng |
| --- | --- |
| First request T1, cache miss | Delegate được gọi; verify metadata/aud |
| Second request T1 trong TTL, same RS context | Có thể cache hit; vẫn áp token/domain policies |
| T1 cache positive vượt `exp` | Không được dùng |
| T1 cache positive vượt revoke budget | Không được dùng |
| T1 hết TTL, AS timeout | Không stale-extend, không principal |
| T2 cùng `sub` nhưng token string khác | Khác key, không reuse T1 |
| Same T1 tại Billing với khác expected aud | Không reuse Orders policy projection |
| AS `active:false` | Có thể negative cache ngắn, không positive |
| AS outage | Không negative cache như `active:false` |
| Key/payload schema version khác | Bỏ cache/revalidate, không deserialize bừa |

**Quan trọng:** Nếu Redis chỉ là optimization, Redis outage + AS khỏe có thể gọi thẳng AS. Nếu Redis còn là **authoritative revocation ledger**, fallback bỏ Redis có thể **bypass revoke**, phải fail closed hoặc dùng nguồn xác minh có thẩm quyền tương đương.

## 25. Khóa cache: HMAC token fingerprint và phân vùng theo ngữ cảnh

Mô hình namespace:

```text
CacheKey(
  trustedIssuerId,
  authenticatedIntrospectionCallerId,
  expectedResourceId,
  policyProjectionVersion,
  HMAC-SHA256(cacheKeySecret, opaqueAccessToken)
)
```

**Không lưu raw Bearer token trong Redis key, logs hoặc metrics**; raw token là credential. HMAC key phải là secret quản lý vòng đời được phép; dùng hash thường không khóa có thể tăng khả năng liên kết/đoán trong một số profile.

### Test phân vùng metadata

1. Orders và Billing introspect cùng raw token bằng hai caller credentials: AS có thể trả **metadata khác nhau** theo RFC 7662.
2. Hai calls không được chia sẻ cached principal/authorities khi `expectedResourceId` khác.
3. Nếu Orders/Billing dùng **cùng introspection caller** do lỗi cấu hình, cache vẫn phải tách theo `expectedResourceId`.
4. Policy version mới không được đọc record đã map authority theo version cũ.
5. Token T1 và T2 có cùng `sub` nhưng khác aud/scope/expiry không được trùng key.
6. AS issuer A và issuer B có cùng test token literal vẫn phải tách namespace.
7. Giá trị cache được xác thực schema/provenance/absolute expiry trước khi dùng. HMAC key không tự bảo vệ cache value; cần Redis ACL/TLS, codec validation, MAC/AEAD khi trust boundary cần.

**Không tạo cache key bằng `token.hashCode()` hoặc `principal.getName()`**. `hashCode` không có thuộc tính bảo mật, còn principal có thể null/trùng/được tái định danh.

## 26. TTL, clock và kiểm thử giới hạn expiration

Khi AS trả `exp`, **RFC 7662 không cho cache introspection response quá thời điểm token hết hạn**. Trong hệ thực còn có **max cache TTL**, **revocation SLO budget** và **clock-skew safety**.

Định nghĩa:

```text
verifiedAt = instant AS evidence được chấp nhận
tokenExpiresAt = exp nếu bắt buộc trong AS profile
policyDeadline = verifiedAt + maxPositiveTtl
revokeDeadline = verifiedAt + cachePortionOfRevocationSlo
cacheDeadline = MIN(tokenExpiresAt - safetySkew,
                    policyDeadline, revokeDeadline)

cacheRemaining = MAX(0, cacheDeadline - clock.now())
Never reset cacheDeadline when read or retrying a write.
```

**Đừng đặt cachePortionOfRevocationSlo bằng toàn bộ SLO** rồi còn cộng AS replica/event lag. Cần phân chia budget giữa cache, AS, event, clock và network.

### Unit test với fixed clock

```java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

class PositiveCacheExpiryTest {
    static boolean canUse(Instant deadline, Clock clock) {
        return deadline != null && Instant.now(clock).isBefore(deadline);
    }

    @Test
    void cacheIsInvalidAtAbsoluteDeadline() {
        Instant end = Instant.parse("2026-12-05T10:00:10Z");
        assertTrue(canUse(end,
            Clock.fixed(end.minusMillis(1), ZoneOffset.UTC)));
        assertFalse(canUse(end,
            Clock.fixed(end, ZoneOffset.UTC)));
        assertFalse(canUse(end,
            Clock.fixed(end.plusMillis(1), ZoneOffset.UTC)));
    }

    @Test
    void durationMustNotBeNegativeOrZeroForRedisPositiveSet() {
        Instant end = Instant.parse("2026-12-05T10:00:10Z");
        Clock clock = Clock.fixed(end, ZoneOffset.UTC);
        Duration remaining = Duration.between(
            Instant.now(clock), end);
        assertTrue(remaining.isZero() || remaining.isNegative());
    }
}
```

**Test này là ví dụ clock-policy**, chưa thực hiện Redis `SET`. Integration test cần kiểm implementation thật tính **absolute deadline một lần**, tính TTL sát lúc ghi và không kéo dài qua retries; nếu encode mất thời gian thì điều chỉnh thời gian còn lại thay vì cộng TTL mới.

**`exp` là field tùy chọn của RFC 7662**, nhưng nếu RS không thể đáp ứng cache expiration/revoke policy khi `exp` thiếu, phải disable positive cache hoặc có contract thay thế; không mặc nhiên coi token không bao giờ hết hạn.

## 27. Revoke khi có cache: test state transition thay vì fake hai kết quả rời rạc

```mermaid
sequenceDiagram
    autonumber
    participant C as Test client
    participant RS as Spring RS
    participant CACHE as Cache
    participant AS as Authorization Server test
    C->>RS: Bearer T_REVOKABLE
    RS->>AS: Introspect T_REVOKABLE
    AS-->>RS: active=true, aud=orders-api
    RS->>CACHE: Positive cache bounded TTL
    RS-->>C: Authorized if scope/object correct
    C->>AS: RFC7009 revoke / test AS action
    AS->>AS: Commit inactive state
    C->>RS: Bearer T_REVOKABLE again
    RS->>CACHE: Check expiry/invalidation
    CACHE-->>RS: Miss or valid residual evidence
    RS->>AS: Re-introspect when needed
    AS-->>RS: active=false
    RS-->>C: 401 invalid_token
```

**Các phép đo cần thực hiện:**

- Token `T_REVOKABLE` **active** trước revoke và bị từ chối sau khi AS/invalidation hội tụ.
- Nếu cache policy cho phép stale window, đo thời gian từ **AS commit revoke đến RS cuối cùng từ chối**, so với approved revoke SLO.
- Không reset positive TTL do request lặp lại.
- Không cache AS timeout dưới dạng negative `active:false`.
- **Không dùng token khác T2 cùng user** để thỏa test T1 revoke.
- Không giả định revoke original token tự revoke mọi exchanged token hoặc refresh family nếu AS policy không quy định.
- Negative cache nếu bật có hạn ngắn và context partition đúng.

**Tách TTL test và authorization test:** Một token được RS cache active đúng audience vẫn có thể bị domain authorization từ chối do owner/tenant đã đổi. Không cache “đã được xem order-42” như một thuộc tính cố định của token.

## 28. Race: AS trả active trước revoke nhưng cache ghi sau invalidate

Một test quan trọng cho custom caching introspector:

```mermaid
sequenceDiagram
    autonumber
    participant A as RS pod A
    participant AS as AS
    participant E as Revoke event consumer
    participant REDIS as Redis
    participant B as RS pod B
    A->>AS: introspect(T1)
    AS-->>A: active=true (response bị giữ trước cache write)
    AS->>AS: revoke(T1) committed
    AS-->>E: signed/trusted revoke event
    E->>REDIS: generation++ and invalidate/tombstone
    A->>REDIS: Late positive SET(T1)
    Note over REDIS: SET cần CAS + same-generation check
    B->>REDIS: Lookup T1
    REDIS-->>B: No resurrected positive cache
```

**Test muốn bảo đảm invalidation mạnh** nên điều phối bằng latch/barrier:

1. A đọc `generation=g0` và gọi AS, chặn ngay sau AS active response.
2. Test phát revoke event, consumer atomically cập nhật `generation=g1` và tombstone.
3. Cho A thử ghi cached positive với `g0`.
4. Ghi phải bị từ chối bởi CAS/fencing, không resurrect `active:true`.
5. B phải không đọc positive cũ sau event đã áp dụng.

**Giới hạn:** distributed lock giúp giảm cache stampede nhưng **không thay generation/CAS**; Redis failover hoặc event propagation lag có thể làm stale window vượt ý định nếu không có absolute TTL/authoritative ledger. Test cần đặt điều kiện theo hệ thống thực, không tuyên bố tính nhất quán tức thời khi dùng async invalidation.

## 29. AS outage, circuit breaker và retry: custom introspector không được fail-open

**Failure matrix:**

| Dependency condition | Test input | Outcome |
| --- | --- | --- |
| AS khỏe, active true | T_ORDERS | Verified + policy |
| AS khỏe, active false | T_REVOKED | BadOpaqueTokenException → 401 |
| AS trả HTTP 401 do RS caller secret sai | T_UNVERIFIED | Không có token verdict, dependency error |
| AS HTTP 429/500/503 | T_UNVERIFIED | Không principal; bounded retry/backoff |
| AS connect timeout | T_UNVERIFIED | Không principal |
| AS read timeout | T_UNVERIFIED | Không principal |
| AS TLS hostname mismatch | T_UNVERIFIED | Không tắt TLS hostname verification |
| Circuit breaker OPEN | Cache miss | Không gọi AS mới, không principal |
| Circuit breaker OPEN | Positive cache còn hạn và phù hợp policy | Có thể dùng verified evidence, vẫn kiểm aud/scope/object |
| Cache Redis down, AS khỏe | Cache miss | Direct AS nếu cache chỉ optimization |
| Cache Redis down, AS down | Cache miss | Fail-closed |
| Cache TTL expired, AS down | T_ORDERS | Không stale-while-revalidate vô hạn |
| Retry request tới AS B không tin cậy | Token issuer A | **Không** send raw token sang AS B |

**Đừng bắt mọi exception và ném `BadOpaqueTokenException`**. AS outage cần alert/metrics khác token invalid. **Cũng không trả anonymous authenticated principal** để cứu availability; đó là đường fail-open.

### Unit test fallback failure

```java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;
import org.springframework.security.oauth2.server.resource.introspection.OAuth2IntrospectionException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

class IntrospectorFailClosedTest {
    @Test
    void delegateTimeoutNeverProducesDefaultPrincipal() {
        OpaqueTokenIntrospector timedOut = token -> {
            throw new OAuth2IntrospectionException("timeout");
        };
        var underTest = new AudiencePolicyIntrospector(
            timedOut, "orders-api");
        assertThrows(OAuth2IntrospectionException.class,
            () -> underTest.introspect("T_UNKNOWN_STATE"));
    }
}
```

**Test integration** còn phải kiểm HTTP status/challenge mapping theo Spring version. Dependency failure có thể cần custom `AuthenticationEntryPoint` để trả 503; không đoán framework mặc định và không biến AS HTTP 401 thành user logout.

## 30. Schema validation: JSON `active`, `aud`, `scope` và attribute types

Custom introspector không nên **bù đắp lỗi dữ liệu của AS bằng defaults có quyền cao**.

| AS stub payload | Điều cần chứng minh |
| --- | --- |
| `{"active":false,"scope":"orders.admin"}` | Không tạo principal, bất kể scope |
| `{"active":true,"aud":"orders-api"}` | Audience OK, chưa tự có authority |
| `{"active":true,"aud":"billing-api","scope":"orders.read"}` | Reject wrong audience |
| `{"active":true,"aud":null}` | Reject nếu aud mandatory |
| `{"active":true,"aud":[]}` | Reject |
| `{"active":true,"aud":["orders-api",null]}` | Reject malformed |
| `{"active":"true","aud":"orders-api"}` | Reject protocol violation nếu decoder không strict |
| `{"active":1,"aud":"orders-api"}` | Reject non-Boolean active |
| `{"active":true,"scope":123}` | Reject malformed scope if converter requires scope contract |
| `{"active":true,"exp":0}` | Token expired theo time policy |
| `{"active":true,"aud":"orders-api-v2"}` | Không substring match |
| `{"active":true,"scope":"ROLE_ADMIN"}` | Không tự tạo Spring `ROLE_ADMIN` |
| AS trả HTML HTTP 200 | Protocol failure, không principal |
| AS trả empty HTTP 200 | Protocol failure, không principal |

**Một số HTTP/JSON codecs có thể coerce kiểu** (`"true"` → Boolean, number → String) theo cấu hình. Test qua **real AS stub** để biết **actual parser behavior**. Nếu strict validation cần thiết, cấu hình decoder/schema checks chặt hơn; không chỉ test một fake principal đã có kiểu đúng.

**Bảo vệ trước SSRF:** AS introspection endpoint phải đến từ **trusted config**. Custom introspector không được nhận `iss` URL hoặc endpoint từ request header rồi mở HTTP đến đó. Với opaque token, không tự giải mã payload để chọn issuer như JWT.

## 31. Multi-RS tests: cùng token có thể trả metadata khác theo caller

Theo RFC 7662, một AS **có thể thay đổi introspection response theo protected resource caller**. Ví dụ:

```text
Token T1; audience chỉ orders-api.
Orders introspection client -> AS active=true, aud=orders-api.
Billing introspection client -> AS active=false.

Một AS policy khác có thể trả:
Billing introspection client -> AS active=true, aud=orders-api.
=> Billing custom guard bắt buộc reject.
```

**Cả hai AS profiles đều cần test theo contract**:

1. Orders T1 active true, đúng audience → có thể tiếp tục scope/object.
2. Billing T1 active false → deny, không suy token revoked globally.
3. Billing T1 active true nhưng aud Orders → **custom Billing guard** deny.
4. Caller credentials và AS URI của Orders/Billing độc lập hoặc được phân quyền đúng.
5. Redis cached positive của Orders không cho Billing nhận principal.
6. Multi-AS issuer mapping không được thử token tại toàn bộ AS bất kỳ.
7. Token với nhiều audiences chỉ được chấp nhận nếu AS issuance/RS trust policy cho phép; membership đơn thuần chưa đủ.

**RFC 8707 Resource Indicators** có thể giúp xin token đúng target `resource`; RFC 8693 Token Exchange có thể dùng khi service A cần gọi B với token audience B mới. **Không tự forward token audience A sang B** rồi tin rằng B nhận vì đã đăng nhập ở A.

## 32. Sender-bound tokens: DPoP/mTLS proof nằm ngoài `introspect()`

Opaque token có thể mang confirmation metadata:

- **DPoP (RFC 9449):** `cnf.jkt`; request phải kèm DPoP proof JWT với signature, `htm`, `htu`, `iat`, `jti`, `ath`, nonce khi policy yêu cầu, và replay protection.
- **mTLS certificate-bound (RFC 8705):** `cnf["x5t#S256"]`; request TLS client certificate đã xác minh phải khớp thumbprint.

**Custom introspector có thể chuyển `cnf` đã verified** nhưng **không vì thế đã xác minh PoP của HTTP request hiện tại**. `opaqueToken()` cấu hình Bearer-only không tự thành DPoP verifier.

| Token state | Proof/certificate | Assertion |
| --- | --- | --- |
| active=true, aud đúng, DPoP proof đúng | Verified | Có thể tiếp tục scope/object |
| active=true, aud đúng, thiếu DPoP proof | Missing | Reject, không downgrade thành plain Bearer |
| active=true, aud đúng, `ath` sai | Wrong token bound | Reject |
| active=true, aud đúng, `htu` tới Billing nhưng request Orders | Wrong target | Reject |
| active=true, aud đúng, replay `jti` | Replay | Reject |
| active=true, aud sai nhưng proof đúng | Wrong audience | Reject |
| active=false nhưng DPoP proof đúng | Inactive token | Reject |
| mTLS-bound token, cert sai `cnf` | Wrong proof | Reject |
| Client tự gửi `X-Client-Cert` giả | Untrusted header | Reject |

**Tránh test PoP chỉ bằng fake introspector principal**. Cần request-level validation qua filter/handler thực, signing key synthetic và replay state. DPoP có authentication scheme/error semantics riêng; không ép mọi lỗi PoP thành generic Bearer `invalid_token` nếu RFC/profile không quy định.

## 33. Ma trận regression test custom introspector: 70 ca

| ID | Input / thay đổi cần kiểm | Kỳ vọng |
| --- | --- | --- |
| **CI-01** | Delegate AS active=true, aud Orders, scope read | Trả verified principal có `SCOPE_orders.read` |
| **CI-02** | Delegate active=false / `BadOpaqueTokenException` | Không principal, token invalid |
| **CI-03** | Delegate `OAuth2IntrospectionException` do outage | Không đổi thành token invalid, không principal |
| **CI-04** | Delegate trả null | Không thành success |
| **CI-05** | Delegate active=true, aud Billing | Custom guard reject |
| **CI-06** | Aud `orders-api-staging`, expected `orders-api` | Không substring match |
| **CI-07** | Aud viết hoa khác contract | Không case-fold tùy tiện |
| **CI-08** | Aud là list chứa Orders hợp lệ | Membership đúng nếu multi-aud cho phép |
| **CI-09** | Aud là list chỉ chứa Billing | Reject |
| **CI-10** | Aud list [Orders, number] | Reject malformed schema |
| **CI-11** | Aud list chứa null/map | Reject malformed schema |
| **CI-12** | Aud field missing/null | Fail closed theo policy |
| **CI-13** | Aud empty String/list | Fail closed |
| **CI-14** | Expected aud cấu hình blank | Constructor/startup fail |
| **CI-15** | Multi-audience token, RS single-recipient policy | Reject dù chứa Orders |
| **CI-16** | URI audience khác port/path | Reject nếu không đúng URI mapping |
| **CI-17** | Delegate được gọi một lần trên cache miss | `verify` đúng raw synthetic token |
| **CI-18** | Wrong audience, delegate trả principal thật | Vẫn có delegate call rồi reject |
| **CI-19** | Delegate ném `BadOpaqueTokenException` | Wrapper propagate loại lỗi, không tạo guest |
| **CI-20** | Delegate ném AS timeout exception | Wrapper propagate dependency failure |
| **CI-21** | Scope `orders.read` hợp lệ | Chỉ tạo `SCOPE_orders.read` |
| **CI-22** | Scope `billing.pay` không allowlisted ở Orders | Không tạo Billing authority |
| **CI-23** | Scope duplicated | Authorities không nhân đôi ngoài policy |
| **CI-24** | Scope missing | Không tự thêm quyền mặc định |
| **CI-25** | Scope string/collection representations | Mapping nhất quán theo AS contract |
| **CI-26** | Scope number/object/malformed collection | Reject schema theo converter policy |
| **CI-27** | Scope “admin” không được mapping thành ROLE_ADMIN | Không privilege escalation |
| **CI-28** | Delegate trả sẵn quyền ngoài allowlist | Projection không tái dùng quyền ngoài policy |
| **CI-29** | Token Client Credentials thiếu end-user `sub` | Không giả identity người dùng |
| **CI-30** | `client_id` khác RS introspection caller | Không nhầm hai định danh |
| **CI-31** | Tenant từ header không khớp trusted token/context | Không nâng quyền |
| **CI-32** | Principal attributes chứa PII ngoài allowlist | Không leak ra controller/logs theo projection policy |
| **CI-33** | Provider nhận `BadOpaqueTokenException` | Map `InvalidBearerTokenException` |
| **CI-34** | Provider nhận non-Bad introspection failure | Map `AuthenticationServiceException` theo version |
| **CI-35** | MockMvc request không Bearer | 401 Bearer challenge; custom introspector không tự xử lý token vắng |
| **CI-36** | MockMvc raw Bearer `T_REVOKED` | 401 invalid_token |
| **CI-37** | MockMvc raw Bearer wrong audience | 401/deny trước handler |
| **CI-38** | `with(opaqueToken())` cho 200 nhưng custom bean hỏng | AS-stub/filter-chain test phải phát hiện |
| **CI-39** | Production chain dùng introspector bean khác | HTTP test/AS request spy phát hiện |
| **CI-40** | Multiple SecurityFilterChain có matcher trùng | Test route không bypass guard |
| **CI-41** | Token đúng aud/scope/owner | Positive control route có thể 200 |
| **CI-42** | Token đúng aud nhưng thiếu write scope | 403, không đánh tráo thành 401 |
| **CI-43** | Token đúng aud/scope nhưng object tenant khác | 403/404 domain policy |
| **CI-44** | Wrong aud POST mà DB/event vẫn đổi | Regression fail |
| **CI-45** | AS POST form token field sai encoding | WireMock contract fail |
| **CI-46** | AS request dùng sai RS client credential | Contract/auth failure alert |
| **CI-47** | AS HTTP 200 `active:false` | 401 token invalid |
| **CI-48** | AS HTTP 401 do RS caller secret sai | Dependency failure; không user token invalid |
| **CI-49** | AS HTTP 200 `active` string | Không tạo principal, strict schema check |
| **CI-50** | AS HTTP 200 missing active | Không tạo principal |
| **CI-51** | AS HTTP 200 malformed JSON/HTML | Protocol failure, không principal |
| **CI-52** | AS 429/500/503/TLS/timeout | Fail closed, bounded retry |
| **CI-53** | Redis cache hit verified Orders, đúng policy | Có thể dùng, vẫn kiểm operation/object |
| **CI-54** | Redis cached metadata Billing tại Orders | Reject/wrong context |
| **CI-55** | Redis key chỉ theo `sub` | Test fail vì có thể reuse token khác |
| **CI-56** | Cached record issuer/caller/resource khác | Không reuse |
| **CI-57** | Cached record policy version cũ | Miss/revalidate, không reuse authority projection |
| **CI-58** | Positive cache hết `exp` hoặc TTL | Không sử dụng |
| **CI-59** | Positive cache hit kéo dài TTL | Test fail, absolute deadline không đổi |
| **CI-60** | AS timeout bị negative cache như active:false | Test fail |
| **CI-61** | Revoke token rồi cache hết TTL | RS gọi AS, thấy inactive và reject |
| **CI-62** | Late positive SET sau revoke event | Generation/tombstone CAS ngăn resurrect nếu thiết kế có fencing |
| **CI-63** | Redis outage, AS healthy và cache chỉ optimization | Direct introspection theo policy |
| **CI-64** | Redis down và AS down | Không tạo Authentication |
| **CI-65** | Circuit breaker OPEN, cache miss | Không tạo Authentication |
| **CI-66** | Orders token đưa sang Billing | Billing từ chối wrong audience |
| **CI-67** | Client `X-Issuer` trỏ AS attacker | Không dò/fetch token qua untrusted URL |
| **CI-68** | Sender-bound token có aud đúng nhưng proof sai | DPoP/mTLS validator reject |
| **CI-69** | DPoP proof đúng nhưng token active=false/wrong aud | Không cấp quyền |
| **CI-70** | Error body/log/trace chứa raw token, RS secret hoặc principal PII | Privacy/security regression fail |

**Cách dùng ma trận:** mỗi case có **setup**, **action**, **expected exception/HTTP**, **expected AS calls**, **expected cache effect**, **expected domain side effect**. Không được chỉ assert một status HTTP rồi kết luận chính sách đúng. Với test audience, cố ý để AS `active:true` và scope phù hợp để guard chính là nguyên nhân từ chối.

## 34. Property-based tests và mutation tests để bắt đường đi lạ

Các test có bảng fixture cố định không bảo đảm bắt hết bug dữ liệu. Với test custom introspector, property-based testing mang lại nhiều giá trị:

1. Bất kỳ `aud` **không chứa exact expected audience** → không được trả principal.
2. Bất kỳ `aud` list có non-string/null item → reject theo strict schema contract.
3. Bất kỳ `active:false` từ AS → không dựng Authentication dù response còn `sub`, `scope` hoặc `aud`.
4. Bất kỳ AS outage khi cache miss → không tạo principal.
5. Bất kỳ requested resource/issuer do client khai → không thay trusted config/AS endpoint.
6. Bất kỳ scope không nằm trong allowlist → không trở thành GrantedAuthority.
7. Bất kỳ cache record hết hạn hoặc sai caller/issuer/policy → không được dùng.

Ví dụ dữ liệu fuzz (không gửi vào production AS):

```json
{"active":false,"aud":"orders-api","scope":"orders.admin"}
```

```json
{"active":true,"aud":["orders-api",null],"scope":"orders.read"}
```

```json
{"active":"true","aud":"orders-api","scope":"orders.read"}
```

### Mutation testing

| Mutation giả lập | Test nào bắt được? |
| --- | --- |
| Xóa audience guard | CI-05/CI-37/CI-39 |
| Thay `equals` bằng `contains` | CI-06 |
| Bỏ kiểm list item type | CI-10/CI-11 |
| Thêm `ROLE_ADMIN` khi có bất kỳ scope nào | CI-27/CI-28 |
| Bắt tất cả exception rồi trả guest principal | CI-19/CI-20/CI-52 |
| Bắt AS timeout rồi ném `BadOpaqueTokenException` | CI-20/CI-34/CI-48 |
| Cho phép request ngay khi AS HTTP status 200, không kiểm active | CI-47 |
| Bỏ custom bean khi deploy | CI-38/CI-39 |
| Đổi cache key sang `sub` | CI-55 |
| Gia hạn TTL positive trên cache hit | CI-59 |
| Redis error → allow | CI-64 |
| DPoP token thiếu proof vẫn đi Bearer path | CI-68 |

**Mutation test không được vượt quyền hệ thống**; chạy chỉ với fake AS, token tổng hợp và dữ liệu test. Một mutation test tốt khiến suite **thất bại đúng chỗ**, không chỉ gây exception ngẫu nhiên do syntax.

## 35. Concurrent introspection, race và performance tests

Một custom introspector có cache, retry, HTTP connection pool hay bulkhead có thể bị lỗi khi nhiều requests đồng thời.

| Tải/điều kiện | Kiểm bảo mật | Kiểm hiệu năng/khả dụng |
| --- | --- | --- |
| 100 requests cùng token, 10 pods | Không dùng principal sai/expired | Bounded AS calls nếu có single-flight |
| 100 requests hai token cùng `sub` | Không trộn scopes/aud | Không cache key theo subject |
| Multi-RS dùng chung Redis | Không cross-caller/policy cache | AS caller latency tách metric |
| AS 429 ở một RS | Không retry lan sang AS khác | Backoff/bulkhead |
| AS chậm p99 | Timeout không fail-open | Thread pool/connection pool không cạn |
| Revoke giữa in-flight requests | Chặn stale fill theo policy | Revocation SLO được đo |
| Cache flush cùng lúc nhiều pods | Không bỏ validation | Chống thundering herd |
| TLS certificate rotation của AS | Không tắt TLS verification | Health/error visibility |

**Đừng đặt ngưỡng throughput thiếu căn cứ**. Test cần ghi workload, AS response latency, cache TTL, topology và SLO được duyệt. Bảo mật vẫn phải đúng ở mức tải cao: **0 cross-resource accepted**, **0 fallbacks to default principal**, **0 unauthorized business writes**.

**Test concurrency deterministically:** dùng `CountDownLatch`/barrier để cố định thứ tự AS response, revoke event, cache SET và read; tránh chỉ `Thread.sleep(2000)` rồi “hy vọng” race xảy ra.

## 36. Audit, metrics và bảo vệ bí mật trong test custom introspector

Một custom introspector thường gắn telemetry; cần test **nội dung** telemetry vì nó dễ chứa raw access token:

```json
{
  "event": "oauth.introspection.admission",
  "resource_server": "orders-api",
  "as_cluster": "auth-cluster-a",
  "category": "wrong_audience",
  "outcome": "deny",
  "correlation_id": "req-test-417"
}
```

**Không log**:

- Raw `Authorization: Bearer ...` hoặc Basic introspection credentials.
- Introspection request body `token=...` và response metadata đầy đủ.
- `sub`, email, tenant IDs và `client_id` vào metrics labels nếu không có quyền/lý do.
- HMAC token fingerprint dùng làm cache key vào logs công khai.
- DPoP proof JWT, mTLS private/certificate material hoặc refresh token.

**Metrics gợi ý**:

| Metric | Labels có giới hạn | Ý nghĩa |
| --- | --- | --- |
| `oauth_introspection_total` | RS, AS cluster, outcome enum | AS active/inactive/dependency failure |
| `oauth_introspection_latency_seconds` | RS, AS cluster | Latency/quá tải |
| `oauth_admission_denied_total` | reason enum: wrong_audience/malformed_claim | Policy denial |
| `oauth_cache_hits_total` | RS, positive/negative | Phân tích load/cache |
| `oauth_verification_unavailable_total` | AS cluster, error class enum | AS outage không trộn token invalid |
| `oauth_revocation_lag_seconds` | Region, service | Tốc độ revoke hội tụ |
| `oauth_authorization_denied_total` | route template, reason enum | Scope/object denial sau authn |
| `oauth_sensitive_logging_violation_total` | component enum | Redaction regression |

**Không ghi token, user ID hoặc raw URL query làm metric labels**: vừa tạo high cardinality vừa làm lộ credential/PII. Test log capture/response body phải rà soát redaction nhưng không đưa secret production vào bài test.

## 37. CI/CD: kiểm thử đúng thứ tự và xác định security gates

Một chuỗi kiểm thử gợi ý:

```text
PR fast:
  1. Pure unit: audience/schema/authority projection
  2. Interaction: Mockito correct delegate and error propagation
  3. Provider: invalid vs AS-unavailable exception mapping

PR integration:
  4. MockMvc raw Bearer + SecurityFilterChain
  5. WireMock AS active true/wrong aud and active false
  6. WireMock AS caller HTTP 401, 429/5xx, malformed response
  7. HTTP challenge/authorization + no domain side effects

Pre-release/nightly:
  8. Multi-RS and multi-AS trusted caller contracts
  9. Redis cache context, absolute TTL, revoke transition and stale-fill race
 10. Gateway/header spoofing and service-to-service token forwarding
 11. DPoP/mTLS sender proof tests if relevant
 12. Outage/chaos/load and private telemetry/log redaction
```

**Tối thiểu bắt buộc khi sửa custom introspector:** CI-02, CI-05, CI-17, CI-19, CI-20, CI-21, CI-27, CI-34, CI-37, CI-39, CI-47, CI-48, CI-52, CI-55, CI-60, CI-64, CI-70, cùng positive control đúng audience/scope/owner.

**Phân tách test fixtures:** Dùng synthetic tokens/AS stub nội bộ, test secrets qua CI secret config, không dùng user production. Cô lập Redis namespace; reset WireMock stubs/journal và bean state; giữ AS caller credentials khác nhau cho từng RS. Test không phụ thuộc thứ tự chạy hoặc một global mutable cache.

## 38. Runbook: custom introspector test xanh nhưng production có lỗi

### Bước 1 — Xác định tầng test nào “xanh”

Kiểm xem suite chỉ có `with(opaqueToken())` (controller-level) hay đã chạy **raw HTTP Bearer** qua filter. Nếu custom introspector không được gọi, đó chưa phải một bài test xác minh token.

### Bước 2 — Kiểm bean và SecurityFilterChain

Xác minh app thực sự gắn `OpaqueTokenIntrospector` nào, các `SecurityFilterChain` matchers/order có bị overlap không; có DSL `.introspector(...)` nào bypass custom bean hoặc test `@Primary` che cấu hình sai không.

### Bước 3 — Tách AS response khỏi RS policy

Dùng AS stub trả **`active:true`, scope đủ, nhưng `aud` sai** để test guard. Dùng `active:false` riêng để test inactive. Dùng HTTP 401 từ AS riêng để test RS caller credentials. **Không ghép tất cả thành “401 nghĩa đúng”.**

### Bước 4 — Kiểm exceptions/authority mapping

Custom code có catch `Exception` rồi tạo guest principal hoặc đổi timeout thành `BadOpaqueTokenException` không? Scope converter có map `admin` thành `ROLE_ADMIN`? Principal `sub`/`client_id`/tenant có bị gán nhầm?

### Bước 5 — Kiểm cache, gateway và issuer

Cache key có issuer/RS caller/expected resource/policy không? Positive entry có hết `exp`/TTL không? Có late-write-after-revoke? Gateway có chuyển user-provided `X-Audience`/`X-Authenticated-User` thành trust không? AS URL có thể bị đổi theo request header không?

### Bước 6 — Khống chế, regression và truyền thông

Khôi phục fail-closed policy, sửa wiring/secret/cache và giới hạn blast radius theo issuer/RS/tenant. Nếu credential bị lộ, xử lý revoke/rotate theo quyền. Viết **negative regression** tái hiện đúng bug bằng synthetic token và assert no side effect. Không ghi raw access token/secret vào incident ticket.

## 39. Checklist review custom introspector trước production

- [ ] `OpaqueTokenIntrospector` chỉ trả principal khi có verified AS result/context đúng.
- [ ] Custom code không tự decode opaque token như JWT hoặc tin token prefix.
- [ ] Có positive control: correct aud/scope/owner thực sự hoạt động.
- [ ] Có AS active:true + wrong aud; guard reject độc lập với AS inactive test.
- [ ] `aud` string/list exact match, không substring/implicit case-fold.
- [ ] Missing/null/malformed `aud` fail closed khi profile yêu cầu.
- [ ] Multi-audience token được test theo AS/RS recipient-set policy, không chỉ list membership.
- [ ] `scope` thành GrantedAuthority theo allowlist, không tự cộng role/admin.
- [ ] Client Credentials, end-user token, tenant và actor semantics được kiểm riêng.
- [ ] Unit test fake/Mockito chứng minh delegate nhận đúng token, đúng call count.
- [ ] `BadOpaqueTokenException` propagate đúng; outage không biến thành success hoặc user token invalid.
- [ ] Provider mapping `InvalidBearerTokenException`/`AuthenticationServiceException` được test theo phiên bản Spring.
- [ ] Test HTTP dùng Bearer header thật, không dựa duy nhất vào `with(opaqueToken())`.
- [ ] Custom bean được actual `SecurityFilterChain` sử dụng, kể cả nhiều beans/chains.
- [ ] WireMock AS stub thực sự nhận HTTP POST và đúng RS caller test credential.
- [ ] AS active:false, active:true wrong aud, AS HTTP 401 caller auth, timeout và malformed JSON đều có tests.
- [ ] Wrong token không chạy controller hoặc tạo DB/event/payment side effect.
- [ ] Scope thiếu là authorization 403; object denied theo business policy, không trộn với token 401.
- [ ] Cache key tách trusted issuer, RS caller, expected resource, policy version, HMAC token fingerprint.
- [ ] Positive cache không vượt `exp`/revocation TTL; negative cache không lưu outage thành inactive.
- [ ] Redis failover/revoke race/outage được test nếu dùng distributed cache.
- [ ] Không SSRF/dò nhiều AS với raw token; introspection URL từ trusted server config.
- [ ] DPoP/mTLS token được kiểm sender proof tại request, không chỉ cached `cnf`.
- [ ] Logs/body/metrics redact token, secret, PII và metadata riêng theo caller.
- [ ] Unit/component/AS-stub/E2E/chaos tests có owner, CI gate và runbook rõ ràng.

## 40. Câu hỏi tự kiểm tra

1. `OpaqueTokenIntrospector` nằm ở đâu trong Bearer authentication pipeline?
2. Vì sao test `with(opaqueToken())` xanh không chứng minh custom introspector hoạt động?
3. Trong một test wrong audience, AS stub nên trả `active:false` hay `active:true + aud sai` để cô lập guard?
4. `BadOpaqueTokenException` khác `OAuth2IntrospectionException` không phải BadOpaque ở điểm nào?
5. AS HTTP 401 do RS secret sai có nghĩa user token inactive không?
6. Khi nào custom introspector được phép trả `OAuth2AuthenticatedPrincipal`?
7. `aud=["orders-api","billing-api"]` match Orders có luôn đồng nghĩa được phép không?
8. Vì sao `scope=orders.read` không thay kiểm audience?
9. Mockito `verify(delegate).introspect(token)` chứng minh gì và chưa chứng minh gì?
10. Unit test provider khác HTTP entry point test như thế nào?
11. Nếu app có hai `SecurityFilterChain`, lỗi wiring nào có thể làm guard bị bypass?
12. Cần kiểm những gì ngoài HTTP 401 để chứng minh không có business side effect?
13. Scope converter có thể dẫn tới privilege escalation như thế nào?
14. Vì sao end-user `sub` không tự bằng OAuth `client_id` hoặc RS introspection client ID?
15. Cache key theo `sub` hoặc chỉ HMAC token có thể gây cross-resource lỗi gì?
16. Vì sao phải giữ absolute deadline ở cache record thay vì gia hạn TTL trên mỗi hit?
17. Latch/barrier dùng thế nào để tái hiện stale cache fill sau revocation event?
18. AS timeout và positive cache hết TTL thì RS có được tạo default principal không?
19. DPoP proof được validate ở đâu và vì sao `cnf.jkt` từ introspection chưa đủ?
20. Vì sao không được lấy URL introspection từ `X-Issuer` của request?
21. Có ba bằng chứng nào chứng minh WireMock AS-stub test thực sự chạy custom wrapper?
22. Những mutation tests nào bắt được việc dev bỏ guard hoặc đổi `equals` thành `contains`?
23. Vì sao logging raw token/RS Basic header trong unit test có thể trở thành thói quen nguy hiểm cho production?
24. Khi upgrading Spring Security, những API/mapping nào cần re-run tests?
25. Hãy nêu một chuỗi tests tối thiểu từ unit, provider, HTTP filter đến AS HTTP stub cho một custom introspector.

**Ghi nhớ:** **Test custom introspector phải kiểm implementation thật tại đúng ranh giới trust**, không chỉ fake `Authentication` trong controller. Với OAuth 2.0 opaque access token, **AS-backed delegate xác minh token**, custom policy kiểm **audience, authority projection và context**, rồi Spring Security mới cho phép authentication/authorization. **AS `active:false`, wrong audience, malformed metadata, expired/revoked token hoặc verification unavailable không được tạo principal hợp lệ**; nhưng lỗi AS không được đánh tráo thành user token invalid. Một suite đáng tin phải có **unit + Mockito interaction + provider + real Bearer MockMvc + WireMock AS-stub + cache/revocation/outage/PoP tests** và assertions rằng **không có business side effect** trên đường bị từ chối.

**Tiêu chuẩn và tài liệu tham khảo:**

- RFC 6749 — *The OAuth 2.0 Authorization Framework*: https://www.rfc-editor.org/rfc/rfc6749.html
- RFC 6750 — *OAuth 2.0 Bearer Token Usage*, mục 2–3 về header/challenge: https://www.rfc-editor.org/rfc/rfc6750.html
- RFC 7009 — *OAuth 2.0 Token Revocation*: https://www.rfc-editor.org/rfc/rfc7009.html
- RFC 7662 — *OAuth 2.0 Token Introspection*, mục 2.2, 2.3, 4 và 5: https://www.rfc-editor.org/rfc/rfc7662.html
- RFC 8693 — *OAuth 2.0 Token Exchange*: https://www.rfc-editor.org/rfc/rfc8693.html
- RFC 8705 — *OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens*: https://www.rfc-editor.org/rfc/rfc8705.html
- RFC 8707 — *Resource Indicators for OAuth 2.0*: https://www.rfc-editor.org/rfc/rfc8707.html
- RFC 9110 — *HTTP Semantics*, mục 15.5.2 và WWW-Authenticate: https://www.rfc-editor.org/rfc/rfc9110.html
- RFC 9449 — *OAuth 2.0 Demonstrating Proof of Possession (DPoP)*: https://www.rfc-editor.org/rfc/rfc9449.html
- RFC 9700 — *Best Current Practice for OAuth 2.0 Security*: https://www.rfc-editor.org/rfc/rfc9700.html
- Spring Security — *Servlet OAuth 2.0 Resource Server Opaque Token*: https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html
- Spring Security — *Bearer Token*: https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/bearer-tokens.html
- Spring Security — *Authentication Architecture*: https://docs.spring.io/spring-security/reference/servlet/authentication/architecture.html
- Spring Security — *Testing OAuth 2.0 with MockMvc*: https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html
- Spring Security API — *OpaqueTokenIntrospector*: https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/OpaqueTokenIntrospector.html
- Spring Security API — *BadOpaqueTokenException*: https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/BadOpaqueTokenException.html
- Spring Security API — *OpaqueTokenAuthenticationProvider*: https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/authentication/OpaqueTokenAuthenticationProvider.html
- Spring Security API — *BearerTokenAuthenticationEntryPoint*: https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/web/BearerTokenAuthenticationEntryPoint.html
- WireMock — *Request Matching*: https://wiremock.org/docs/request-matching/
- WireMock — *Stubbing*: https://wiremock.org/docs/stubbing/
- JUnit 5 — *Parameterized Tests*: https://docs.junit.org/current/user-guide/#writing-tests-parameterized-tests
