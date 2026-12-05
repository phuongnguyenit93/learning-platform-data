# Decorate OpaqueTokenIntrospector trong Spring Security: thêm policy mà không phá xác thực token

**Decorate introspector** là kỹ thuật bọc một đối tượng `OpaqueTokenIntrospector` bằng một đối tượng khác **cùng interface**, để bổ sung kiểm tra hoặc xử lý metadata mà vẫn **ủy quyền việc xác minh token gốc** cho introspector đáng tin cậy. Đây là mẫu **Decorator Pattern**, đặc biệt hữu ích khi xây **Spring Security OAuth 2.0 Resource Server** dùng **opaque access token**: sau khi Authorization Server (AS) trả kết quả **introspection (RFC 7662)**, Resource Server (RS) thường cần kiểm **audience, client policy, expiration, attributes và authority mapping** trước khi coi request được xác thực.

Trong module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**, access token dạng opaque không tự chứa payload mà RS có thể giải mã như JWT. AS giữ trạng thái phát hành, scope, audience, thời hạn và thu hồi; introspector kiểm token bằng một kết nối đáng tin tới AS. **Decorator chỉ thêm lớp quyết định của RS** — không thay việc kiểm `active` của AS, không tự tạo token hợp lệ và không được làm mất nghĩa của lỗi xác minh.

Điểm mấu chốt là **phân biệt kiểm tra metadata tin cậy sau introspection với tạo authentication từ dữ liệu client tự khai**. Nếu một wrapper tin `X-Audience`, `X-User-ID` hoặc `X-Role` do caller gửi thì hệ thống có thể cho qua token sai đích dù gọi introspection đúng.

> **Bất biến:** `delegate.introspect(token)` phải **xác minh token** trước; decorator chỉ chấp nhận principal từ delegate đáng tin, tiếp tục **thu hẹp** policy hoặc ánh xạ quyền theo quy tắc được kiểm soát, rồi trả một `OAuth2AuthenticatedPrincipal`. Một lỗi kết nối AS **không** biến thành token hợp lệ; một token `active:false` **không** được “cứu” bằng cách tạo principal mới.

## 1. Vì sao cần decorator khi đã có OpaqueTokenIntrospector?

Spring Security đã hỗ trợ opaque Bearer Resource Server với `oauth2ResourceServer().opaqueToken()`. Tuy nhiên, **AS introspection** và **RS authorization** có trách nhiệm khác nhau:

| Lớp | Câu hỏi | Thành phần phù hợp |
| --- | --- | --- |
| **AS** | Token có tồn tại, active, chưa bị thu hồi, hợp lệ cho caller introspection không? | AS token store và endpoint RFC 7662 |
| **Delegate introspector** | Kết quả introspection có được lấy và diễn giải từ AS đáng tin không? | `SpringOpaqueTokenIntrospector` hoặc implementation chuẩn |
| **Decorator RS policy** | Token này có dành cho **RS hiện tại**, chưa quá hạn theo contract, có attributes cần thiết không? | `OpaqueTokenIntrospector` decorator |
| **Spring Security authorization** | Endpoint yêu cầu authority nào? | `authorizeHttpRequests`, `@PreAuthorize` |
| **Domain authorization** | Principal có được đọc chính đơn hàng/tenant này không? | Service/database policy |
| **Sender constraint** | Request hiện tại có PoP proof khớp key/certificate đã bind với token không? | DPoP/mTLS request-level validator |

Decorator hữu ích khi có **một hoặc nhiều RS dùng chung cách introspection nhưng policy khác nhau**. Ví dụ, `orders-api` chỉ nhận `aud=orders-api` và một số client đã được duyệt, còn `billing-api` chỉ nhận `aud=billing-api`. Cả hai có thể dùng cùng AS nhưng **không được sử dụng token của nhau**.

Decorator cũng cho phép giữ một implementation introspection đã được thư viện kiểm thử, thay vì tự gọi HTTP rồi tự parse response và tự tạo `Authentication` theo cách dễ sai.

## 2. Interface contract: đầu vào, đầu ra và các trạng thái lỗi

Hình dạng quan trọng của API (minh họa):

```java
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public interface OpaqueTokenIntrospector {
    OAuth2AuthenticatedPrincipal introspect(String token);
}
```

Đây là **tóm lược chữ ký trọng tâm** để học; interface trong thư viện có thể có thêm khai báo/kế thừa tùy phiên bản.

**Đầu vào:** một chuỗi raw access token mà Resource Server nhận được. Token là **credential nhạy cảm** dù opaque và có entropy cao. Không log nó, không đưa vào URL/metric label và không gửi tới bất kỳ AS nào do caller tự chỉ định.

**Đầu ra thành công:** `OAuth2AuthenticatedPrincipal` chứa attributes và `GrantedAuthority` do delegate ánh xạ từ **introspection response đã xác minh**, chẳng hạn:

```json
{
  "active": true,
  "sub": "user-123",
  "client_id": "sales-portal",
  "aud": "orders-api",
  "scope": "orders.read",
  "exp": 1999999999
}
```

Lưu ý theo **RFC 7662**: `active` là trường bắt buộc của response; `sub`, `client_id`, `aud`, `scope` và `exp` là **tùy chọn theo chuẩn**. Nhưng nếu RS yêu cầu field nào để ra quyết định thì **AS–RS contract phải cung cấp** hoặc RS cần một nguồn tin cậy thay thế.

**Đầu ra lỗi:** khi token không hoạt động/sai hoặc introspection không thể thực hiện, introspector **ném exception**, không trả principal đại diện cho “anonymous” để security filter hiểu là authenticated.

**Phân biệt hai loại lỗi trong thiết kế:**

1. **Token bị từ chối theo policy**: không active, sai audience, thiếu claim bắt buộc hoặc metadata không đạt điều kiện.
2. **Không xác minh được**: AS timeout, lỗi TLS, sai credential introspection caller, response malformed hoặc infrastructure unavailable.

Cả hai **không được cấp quyền**, nhưng hệ thống cần phân loại đúng để trả 401/503 và quan sát vận hành phù hợp.

## 3. Kiến trúc Decorator Pattern và luồng xác thực

```mermaid
flowchart LR
    C["Client gửi Bearer T1"] --> BF["BearerTokenAuthenticationFilter"]
    BF --> DP["Decorator: RS policy"]
    DP --> DL["Delegate: SpringOpaqueTokenIntrospector"]
    DL --> AS["Authorization Server /introspect"]
    AS --> DL
    DL --> DP
    DP --> Q{"aud/exp/attributes hợp lệ?"}
    Q -- "Không" --> X["Throw: token rejected"]
    Q -- "Có" --> PP["OAuth2AuthenticatedPrincipal"]
    PP --> A["BearerTokenAuthentication"]
    A --> SC["SecurityContext"]
    SC --> AU["Scope + object authorization"]
```

Lúc chạy:

1. Spring Security filter lấy **một Bearer access token** từ nguồn được phép, thường `Authorization` trên HTTPS.
2. `AuthenticationManager`/provider gọi **decorated introspector**.
3. Decorator gọi `delegate.introspect(T1)`.
4. Delegate thực hiện introspection qua AS, kiểm điều kiện cơ bản và tạo principal/authorities.
5. Decorator kiểm **RS-specific policy** trên principal **đã được delegate xác thực**.
6. Nếu đạt, decorator trả principal (hoặc bản sao được bổ sung metadata/authority hợp lệ).
7. Framework tạo `BearerTokenAuthentication`, đặt vào `SecurityContext` và chạy authorization.

**Không được** để decorator trả principal **trước** khi gọi delegate chỉ vì token “trông giống token”, prefix hợp lệ, đã thấy trong log hoặc có thể decode Base64. Như vậy là bypass AS.

## 4. Invariants cần bảo vệ khi bọc introspector

Một wrapper đúng phải giữ các bất biến:

| Invariant | Biểu hiện trong code | Phản ví dụ sai |
| --- | --- | --- |
| **AS là nguồn trạng thái** | Delegate được gọi và exception không bị nuốt | `catch (...) { return trustedPrincipal; }` |
| **Expected audience đáng tin** | `orders-api` lấy từ config server | Lấy từ `X-Audience` của caller |
| **Không tự nới scope** | Giữ nguyên/thu hẹp authorities đã xác minh | Tự thêm `ROLE_ADMIN` từ query/header |
| **Metadata có schema hợp lệ** | Kiểm kiểu dữ liệu, null, tập giá trị | `String.valueOf(aud).contains("orders")` |
| **Thiếu dữ liệu = không đủ bằng chứng** | Token bị từ chối nếu thiếu `aud` bắt buộc | Nếu `aud` null thì cho phép |
| **Không biến lỗi AS thành invalid/active tùy tiện** | Phân biệt lỗi token với network failure | Mọi exception đều trả `active:true` |
| **Không lộ token/PII** | Log outcome, correlation ID | Log raw `token` và `principal.getAttributes()` |
| **Không thay request-level validation** | DPoP/mTLS proof kiểm mỗi request | Introspection có `cnf` thì coi như proof hợp lệ |

**Decorator là điểm tốt để kiểm các điều kiện token-level**, không nên trở thành “nơi làm mọi authorization”. Quyền trên một bản ghi cụ thể cần kiểm ở service/database, vì introspector thường **không biết** order ID, tenant từ đường dẫn hoặc trạng thái nghiệp vụ.

## 5. Decorator đầu tiên: kiểm audience theo kiểu dữ liệu

Yêu cầu: `orders-api` chỉ chấp nhận token có audience khớp chính xác `orders-api`. Từ AS, `aud` có thể xuất hiện như **chuỗi** hoặc **danh sách** tùy profile/hợp đồng.

Mẫu triển khai (Spring Security 6.x/7.x với các kiểu interface tương ứng):

```java
package example.security;

import java.util.Collection;
import java.util.Objects;

import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class AudienceGuardingIntrospector implements OpaqueTokenIntrospector {
    private final OpaqueTokenIntrospector delegate;
    private final String expectedAudience;

    public AudienceGuardingIntrospector(
            OpaqueTokenIntrospector delegate, String expectedAudience) {
        this.delegate = Objects.requireNonNull(delegate);
        if (expectedAudience == null || expectedAudience.isBlank()) {
            throw new IllegalArgumentException("Expected audience is required");
        }
        this.expectedAudience = expectedAudience;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        // Delegate bắt buộc kiểm token trước; exceptions phải được giữ nguyên.
        OAuth2AuthenticatedPrincipal principal = delegate.introspect(token);
        if (principal == null) {
            throw new BadOpaqueTokenException("No verified principal");
        }

        Object rawAudience = principal.getAttribute("aud");
        if (!matchesAudience(rawAudience, expectedAudience)) {
            throw new BadOpaqueTokenException("Token audience is not accepted");
        }
        return principal;
    }

    private static boolean matchesAudience(Object raw, String expected) {
        if (raw instanceof String audience) {
            return expected.equals(audience);
        }
        if (raw instanceof Collection<?> audiences) {
            // Strict contract: tất cả audience members phải là string.
            if (audiences.isEmpty()) {
                return false;
            }
            for (Object item : audiences) {
                if (!(item instanceof String value) || value.isBlank()) {
                    return false;
                }
            }
            return audiences.contains(expected);
        }
        return false; // thiếu, null hoặc sai type => không chấp nhận.
    }
}
```

**Tại sao không dùng `aud.contains(...)` trên String?** Vì `"orders-api".contains("orders")` là true, trong khi OAuth audience là **định danh**, không phải substring. Không dùng `equalsIgnoreCase` nếu policy xác định audience phân biệt hoa/thường. Không dùng `Host`/`X-Forwarded-Host` làm expected audience mà không có cấu hình trusted proxy phù hợp.

**Nếu AS không trả `aud`**, đây là lỗi **hợp đồng validation** đối với RS yêu cầu audience. Chặn request, làm việc với AS để cung cấp audience hoặc chọn cơ chế AS trả `active:false` cho introspection caller không thuộc audience; **không sửa bằng cách bỏ audience check**.

## 6. Wiring trong Spring Boot: delegate và bean decorator

Ví dụ cấu hình property cho Spring Boot Resource Server:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: orders-api-introspection
          client-secret: ${INTROSPECTION_CLIENT_SECRET}
app:
  security:
    expected-audience: orders-api
```

**Không lưu client secret thật trong YAML hoặc repository.** `orders-api-introspection` là credential **RS dùng để hỏi AS**, khác với `client_id` trong token của OAuth client gọi API.

Một bean cấu hình theo **Spring Security 6.5+**, sử dụng builder của `SpringOpaqueTokenIntrospector`:

```java
package example.security;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.SpringOpaqueTokenIntrospector;

@Configuration
class OpaqueIntrospectionConfiguration {

    @Bean
    OpaqueTokenIntrospector opaqueTokenIntrospector(
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
        String uri,
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
        String clientId,
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
        String clientSecret,
        @Value("${app.security.expected-audience}")
        String expectedAudience
    ) {
        OpaqueTokenIntrospector delegate = SpringOpaqueTokenIntrospector
            .withIntrospectionUri(uri)
            .clientId(clientId)
            .clientSecret(clientSecret)
            .build();

        return new AudienceGuardingIntrospector(delegate, expectedAudience);
    }
}
```

**Đọc kỹ điều kiện phiên bản:** `SpringOpaqueTokenIntrospector.withIntrospectionUri(...)` là builder có ở các bản Spring Security **6.5+**; với phiên bản khác, dùng constructor/factory/HTTP client theo tài liệu của **chính phiên bản**. Nếu AS dùng `private_key_jwt` hoặc mTLS thay vì Basic client authentication, cấu hình delegate phải tương thích AS; **không ép dùng `clientSecret` nếu hợp đồng AS không dùng**.

### Bean hay cấu hình trực tiếp DSL?

Có hai kiểu wiring chính:

1. Khai báo **một bean** `OpaqueTokenIntrospector` để Resource Server auto-config sử dụng khi phù hợp.
2. Gắn trực tiếp introspector qua `oauth2ResourceServer(oauth2 -> oauth2.opaqueToken(opaque -> opaque.introspector(...)))` khi cấu hình chain.

**Tránh cấu hình hai đường không đồng nhất**: có bean decorator nhưng filter chain lại dùng delegate thô, hoặc có hai chains với introspector khác nhau mà không chủ ý. Phải có integration test chứng minh **request thật đi qua decorator**.

## 7. Thêm kiểm expiration/issued-at nhưng không tái tạo vai trò AS

`exp` và `iat` có thể xuất hiện trong introspection, nhưng theo RFC 7662 **không phải mọi response đều bắt buộc có**. Nếu AS–RS contract yêu cầu expiration, decorator có thể kiểm `exp` để fail-closed nếu thiếu.

**Đặc biệt chú ý kiểu dữ liệu:** sau khi parse từ JSON, metadata có thể được thư viện ánh xạ thành `Instant` hoặc `Number` tùy implementation/phiên bản. Một kiểm tra chỉ ép `Long` có thể từ chối nhầm token hợp lệ. Không “sửa” bằng cách chuyển mọi object sang string rồi parse tùy tiện.

```java
import java.time.Clock;
import java.time.Instant;
import java.util.Objects;

import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class ExpiryGuardingIntrospector implements OpaqueTokenIntrospector {
    private final OpaqueTokenIntrospector delegate;
    private final Clock clock;

    public ExpiryGuardingIntrospector(OpaqueTokenIntrospector delegate, Clock clock) {
        this.delegate = Objects.requireNonNull(delegate);
        this.clock = Objects.requireNonNull(clock);
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        OAuth2AuthenticatedPrincipal principal = delegate.introspect(token);
        if (principal == null) {
            throw new BadOpaqueTokenException("No principal");
        }

        Instant expiration = expirationOf(principal.getAttribute("exp"));
        if (expiration == null || !Instant.now(clock).isBefore(expiration)) {
            throw new BadOpaqueTokenException("Token expired or lacks expiry");
        }
        return principal;
    }

    private static Instant expirationOf(Object value) {
        if (value instanceof Instant instant) {
            return instant;
        }
        if (value instanceof Long seconds) {
            return Instant.ofEpochSecond(seconds);
        }
        if (value instanceof Integer seconds) {
            return Instant.ofEpochSecond(seconds.longValue());
        }
        return null; // schema rõ ràng, không suy diễn từ string.
    }
}
```

**Đây là policy RS minh họa**, không phải yêu cầu RFC 7662 rằng `exp` luôn phải có. Để chấp nhận thêm kiểu `Number` khác, phải định nghĩa schema đúng và giới hạn miền giá trị/tràn số. Nếu AS quy định không gửi `exp`, RS có thể chọn validation contract khác **có thẩm quyền** thay vì tự sáng tạo ngày hết hạn.

**Không lấy `exp` từ JWT đã decode bởi client** rồi trộn vào metadata introspection. Opaque token không có claim tự đọc đáng tin; giá trị đến từ AS hoặc nguồn tin cậy tương đương.

## 8. `iss`, multi-issuer và ranh giới tin cậy của delegate

Một RS có thể chấp nhận token từ **nhiều AS**. Decorator giúp áp issuer policy, nhưng có một bẫy:

- `iss` là một metadata **tùy chọn** trong introspection thông thường, không phải trường bắt buộc của RFC 7662.
- Một số AS có thể **không trả `iss`**, hoặc trả theo profile riêng.
- Tên issuer đúng **không đủ** nếu endpoint introspection không được xác thực, dùng TLS sai hoặc AS bị caller điều khiển.

**Thiết kế đơn issuer:** RS cấu hình đúng endpoint và credential của một AS tin cậy. Nếu AS không công bố `iss`, **tính tin cậy đến từ delegate/transport và cấu hình issuer binding**, không phải từ việc ép thêm giá trị do client gửi.

**Thiết kế multi-issuer:** cần chọn introspection endpoint/credential từ **cấu hình server và quy tắc chọn issuer đáng tin**. Opaque token không có issuer claim tự decode, nên không thể đọc token rồi “tự nhận ra issuer”. Có thể cần namespace token, route theo client/grant, token registry, hoặc token exchange với chính sách AS; không quét mọi AS tùy ý đến khi một nơi trả `active:true`.

| Thiết kế | Rủi ro | Cách kiểm |
| --- | --- | --- |
| AS endpoint do header `X-Issuer` quyết định | SSRF, trust confusion, token exfiltration | Dùng allowlist cấu hình server và authenticated mapping |
| Cho token gửi tới nhiều AS liên tiếp | Credential bị phơi lộ cho AS không sở hữu | Một token chỉ được gửi tới issuer xác định |
| `iss` từ response không được xác minh nguồn | Có thể bị tự khai | TLS/client auth + trusted delegate |
| RS bỏ qua audience vì issuer đúng | Token của dịch vụ khác được dùng sai | Kiểm cả audience và scope |
| Cache chỉ theo raw token thiếu issuer context | Cross-issuer collision/metadata confusion | Cache key gồm issuer + caller context |

**Decorator không sửa được một delegate đang gọi nhầm AS**. Phải khóa trust boundary từ tầng cấu hình.

## 9. Tùy biến authority mapping: không biến metadata thành đặc quyền

Spring Security opaque Resource Server thường ánh xạ `scope` thành `GrantedAuthority` tiền tố `SCOPE_`.

Ví dụ:

```json
{
  "active": true,
  "scope": "orders.read orders.write",
  "aud": "orders-api"
}
```

```text
scope=orders.read  -> SCOPE_orders.read
scope=orders.write -> SCOPE_orders.write
```

Một decorator có thể bổ sung authority **được suy ra từ thuộc tính AS đã xác minh và policy RS đáng tin**. Ví dụ RS có whitelist `client_id` của client service được phép dùng nhóm route riêng; tuy nhiên không được tự thêm `ROLE_ADMIN` chỉ vì client gửi `X-Role: admin`.

### Nguyên tắc khi tạo principal mới

```java
import java.util.LinkedHashSet;
import java.util.Map;
import java.util.Set;

import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;

// Chỉ là fragment: trustedClientId và allowlist do AS/RS xác minh.
Set<GrantedAuthority> result =
    new LinkedHashSet<>(verifiedPrincipal.getAuthorities());

if (approvedClientAllowlist.contains(trustedClientId)
        && hasExactAuthority(verifiedPrincipal, "SCOPE_orders.read")) {
    result.add(new SimpleGrantedAuthority("APPROVED_ORDERS_READER"));
}

Map<String, Object> copiedAttributes =
    Map.copyOf(verifiedPrincipal.getAttributes());

OAuth2AuthenticatedPrincipal mapped = new DefaultOAuth2AuthenticatedPrincipal(
    verifiedPrincipal.getName(), copiedAttributes, result
);
```

**Fragment không thể chạy độc lập**: các biến và hàm trợ giúp cần được định nghĩa. Trong production nên dùng **immutability** phù hợp, sao chép attributes/authorities có kiểm soát, không làm mất `sub`, `aud`, `exp` hoặc `cnf` đang được các policy khác cần. `Map.copyOf` không chấp nhận null keys/values; nếu AS profile có null thì phải **xử lý/loại bỏ theo schema**, không truyền null tùy tiện.

Nếu không cần thay đổi authority, **trả nguyên principal** từ delegate là lựa chọn đơn giản và ít rủi ro nhất. Khi thêm quyền mới, phải có **test chứng minh policy** và đánh giá privilege escalation.

## 10. Kiểm scope/client theo policy và khi nào không nên làm trong decorator

Scope là điều kiện authorization quan trọng. Có ba cách thường dùng:

| Cách | Nơi kiểm | Phù hợp khi |
| --- | --- | --- |
| **`hasAuthority("SCOPE_orders.read")`** | `SecurityFilterChain` | Quyền theo HTTP method/path |
| **`@PreAuthorize`** | Spring-managed service method | Quyền phụ thuộc operation và service boundary |
| **Decorator introspector** | Token-level admission policy | RS tuyệt đối không nhận một token thiếu thuộc tính cơ bản hoặc client ngoài allowlist |

Ví dụ một API có routes read và write. **Không nên** đặt yêu cầu `SCOPE_orders.write` trong decorator cho **mọi request**, nếu như vậy token `orders.read` không thể đọc dữ liệu mặc dù đúng quyền. Hãy để **route/method authorization** kiểm scope theo operation.

Decorator thích hợp để chặn **token không thuộc RS**, token thiếu trường bắt buộc, token từ client bị cấm trên **toàn RS**, hoặc token có chính sách deny tập trung.

**Client Credentials khác end-user delegation**:

- `client_id` là OAuth client được cấp token; có thể cần áp per-client policy.
- `sub` có thể là user ID, client ID hoặc vắng mặt tùy grant/profile.
- Nếu endpoint đòi quyền user đối với order, token không có user subject **không** tự trở thành `user=client_id`.
- `client_id` trong metadata từ AS khác **credential của RS khi gọi introspection**.

## 11. Kết hợp nhiều decorators: thứ tự có thể ảnh hưởng bảo mật

Giả sử cần các lớp:

1. **Transport introspector**: thực sự hỏi AS.
2. **State cache**: lưu response đã được xác minh trong TTL và caller context phù hợp.
3. **Audience check**: kiểm token thuộc RS.
4. **Expiry check**: áp hợp đồng thời hạn.
5. **Authority mapping**: ánh xạ quyền đã cấp.
6. **Observability**: đo outcome, latency mà không lộ credential.

Mẫu kết hợp (pseudocode, lớp `Caching...`/`Mapping...`/`Metrics...` do ứng dụng định nghĩa):

```java
OpaqueTokenIntrospector rawAs = createTrustedIntrospector();

OpaqueTokenIntrospector cached =
    new CachingIntrospector(rawAs, cachePolicy);
OpaqueTokenIntrospector audienceChecked =
    new AudienceGuardingIntrospector(cached, "orders-api");
OpaqueTokenIntrospector expiryChecked =
    new ExpiryGuardingIntrospector(audienceChecked, clock);
OpaqueTokenIntrospector mapped =
    new ControlledAuthorityMappingIntrospector(expiryChecked, policy);
OpaqueTokenIntrospector observed =
    new MetricsIntrospector(mapped, safeMetricsRecorder);
```

**Lớp và helper bên ngoài `AudienceGuardingIntrospector`/`ExpiryGuardingIntrospector` chỉ là ví dụ cấu trúc**, không phải class sẵn có của Spring Security.

**Tại sao cache nên được xem xét kỹ về vị trí?**

- Nếu cache **bên trong** audience/expiry decorator, các policy đó **được kiểm lại mỗi request** kể cả khi raw introspection metadata đến từ cache.
- Nếu cache **bên ngoài** cả policy, bạn có thể tái dùng kết quả principal đã được phép trước khi **policy version/audience/expiry thay đổi**.
- Cả hai cách đều cần cache TTL, revoke SLO và immutable values; vị trí bên trong giúp tách **AS state caching** khỏi **RS-specific admission policy**.

Không có thứ tự chung đúng với mọi ứng dụng. Điều bắt buộc là **lớp policy không bị bypass bởi cache hoặc exception fallback**, và mỗi nguồn metadata được dùng theo trust boundary được phê duyệt.

## 12. Revocation, expiration và cache: decorator không tự cập nhật state

Opaque token thường được ưu tiên khi RS muốn xác minh trạng thái token online. Nhưng một decorator tự nó **không làm token được thu hồi tức thì**.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client / attacker
    participant RS as Decorated introspector
    participant Cache as Introspection cache
    participant AS as Authorization Server
    C->>RS: Request #1 với T1
    RS->>Cache: Cache miss
    RS->>AS: POST introspect T1
    AS-->>RS: active=true, exp, aud, scope
    RS->>Cache: Lưu metadata có TTL
    RS-->>C: Tiếp tục authorization
    AS->>AS: Revoke T1 (commit)
    C->>RS: Request #2 với T1
    RS->>Cache: Cache hit trước revoke
    Cache-->>RS: active=true (có thể stale trong TTL)
    RS->>RS: Decorator kiểm lại aud/exp/policy
    Note over RS: Có thể còn cho phép đến khi TTL hết
    C->>RS: Request #3 sau TTL/invalidation
    RS->>AS: Introspect lại
    AS-->>RS: active=false
    RS-->>C: 401 invalid_token
```

**Thời hạn (TTL) cache không được tự vượt `exp` của token** nếu `exp` có và được contract yêu cầu. TTL còn phải phù hợp **SLO thu hồi** và threat model. Khi AS outage, **không gia hạn vô thời hạn** `active:true` để giữ availability.

### Cache key và privacy

Không dùng raw token trong log/metric label. Một cache key có thể dùng:

```text
cacheKey = (
    issuerId,
    authenticatedIntrospectionCallerId,
    policyProjectionVersion,
    HMAC(cacheKeySecret, rawAccessToken)
)
```

Đây là **ý tưởng triển khai**, không phải API hay cấu trúc bắt buộc trong RFC. Nếu AS trả metadata khác nhau theo RS caller, cache **phải phân tách** theo caller/policy. Chỉ cache theo token rồi chia sẻ principal giàu metadata giữa các RS có thể **lộ `sub`, `client_id`, scope, audience** hoặc cho qua sai chính sách.

**Một cached principal không thay được DPoP/mTLS proof trên request mới**. PoP luôn cần kiểm sở hữu khóa tại lúc sử dụng token.

## 13. Exception handling: lỗi token khác lỗi AS unavailable

Trong introspector, xử lý exception sai là lỗi bảo mật hoặc gây outage khó chẩn đoán:

| Trạng thái | Ý nghĩa | Hành vi ở decorator |
| --- | --- | --- |
| Delegate công nhận token, decorator phát hiện sai audience | Token không dành cho RS | Throw policy rejection, thường dẫn đến 401 |
| Delegate từ chối `active:false` | Token không hợp lệ | Propagate rejection, **không** tự tạo principal |
| AS không phản hồi / TLS failure | Không có bằng chứng token active | Propagate verification failure, **không** fail-open |
| AS từ chối credential introspection caller | RS cấu hình/cấp quyền sai | Không retry vô hạn, cảnh báo vận hành |
| Response AS malformed hoặc thiếu required field | Không xác minh đủ | Fail closed, phân loại invalid response |
| Principal thiếu metadata policy bắt buộc | Không chứng minh điều kiện RS | Throw rejection theo hợp đồng |

**Một anti-pattern nguy hiểm:**

```java
// TUYỆT ĐỐI KHÔNG DÙNG:
try {
    return delegate.introspect(token);
} catch (Exception error) {
    return principalFromUnverifiedToken(token);  // fail-open
}
```

Một anti-pattern khác làm sai vận hành:

```java
// SAI: biến mọi outage thành token invalid mà không phân loại.
try {
    return delegate.introspect(token);
} catch (RuntimeException error) {
    throw new BadOpaqueTokenException("Invalid token");
}
```

Trong triển khai, các loại exception và mapping HTTP phụ thuộc Spring Security version, `AuthenticationEntryPoint` và `ExceptionTranslationFilter`. Một `BadOpaqueTokenException` về token có thể dẫn tới Bearer `invalid_token`; lỗi AS/network **không nên mặc định đổi thành token revoked**. Hãy xây exception handling **có kiểm thử**, phân loại dependency unavailable riêng (có thể `503`), và không lộ nội dung credential qua error response.

## 14. Timeout, retry và circuit breaker cho introspection

Decorator không thay thế việc cấu hình HTTP client ổn định khi RS cần hỏi AS.

| Cơ chế | Rủi ro nếu sai | Hướng kiểm |
| --- | --- | --- |
| Connect/read timeout | Request API treo khi AS chậm | Có latency budget, timeout hữu hạn |
| Connection pool | Hết sockets/threads khi spike | Capacity và back-pressure theo tải |
| Retry/backoff | Retry storm làm AS outage nặng hơn | Giới hạn số lần, backoff, không retry lỗi credential vô hạn |
| Circuit breaker | Mở circuit rồi tự coi token active | Circuit open = verification unavailable, **không cấp quyền** |
| Introspection cache | Dùng metadata stale quá lâu | TTL, revoke SLO, cache key context |
| Secret rotation | RS dùng client secret cũ | Cutover có kiểm soát, không log secret |
| AS rate limit | Quota exhausted làm API không khả dụng | Monitor, capacity plan, không bỏ xác thực |

**Không có timeout tối ưu cố định cho mọi hệ thống.** Xác định giới hạn từ SLO endpoint và budget dành cho network, AS, database. Nếu xác minh token không thực hiện được và không có cached result còn hợp lệ theo policy, RS **không cấp quyền**, kể cả khi đáp 503 gây gián đoạn tạm thời.

## 15. Sender-constrained tokens: vì sao decorator không thay request-level PoP?

Một opaque access token có thể bị ràng buộc với khóa/chứng chỉ:

- **DPoP (RFC 9449):** AS lưu metadata `cnf.jkt` của public key; client gửi **DPoP proof JWT** ký bằng private key cho **request hiện tại**, có `htm`, `htu`, `iat`, `jti`, `ath` và nonce khi được yêu cầu.
- **mTLS certificate-bound (RFC 8705):** AS lưu `cnf["x5t#S256"]`; RS xác minh **client certificate/private-key possession** tại TLS/trusted gateway và so thumbprint với token metadata.

```mermaid
flowchart TD
    T["Opaque access token T1"] --> I["Introspector trả active, aud, scope, cnf"]
    R["HTTP request hiện tại"] --> P["DPoP proof hoặc mTLS certificate"]
    I --> M{"Binding cnf khớp proof/cert?"}
    P --> M
    M -- "Không" --> NO["Từ chối"]
    M -- "Có" --> AU["Kiểm scope, audience, object policy"]
```

**Decorator nhận `introspect(String token)`**, không tự nhận `HttpServletRequest`. Vì vậy, **không đủ context để tự xác minh DPoP `htu/htm/jti` hay TLS client certificate của request hiện tại** theo cách đúng chỉ trong interface này. Cần một authentication/filter/validator request-aware **được tích hợp với Spring Security** và contract AS–RS.

**Không cài một ThreadLocal request hack không có cleanup** để “nhét” DPoP validation vào introspector rồi coi đã chuẩn. Nếu muốn dùng request-aware authentication, hãy thiết kế phù hợp framework, proxy trust boundaries và negative tests.

Một token `active:true` có `cnf.jkt` nhưng **không có DPoP proof** vẫn phải bị từ chối nếu policy yêu cầu sender constraint; không downgrade sang Bearer. Ngược lại, với opaque Bearer token thuần, không tự đòi DPoP nếu AS chưa cấp token loại đó và contract không yêu cầu.

## 16. Privacy và audit: decorator dễ làm lộ metadata nếu log sai

Vì decorator thấy `token` raw và principal attributes, nó là điểm dễ lộ bí mật nếu dùng logging vô tư.

```java
// SAI - có thể ghi raw bearer secret và PII:
log.debug("Token {} has principal {}", token, principal);

// NÊN - chỉ log outcome/metadata vận hành tối thiểu:
log.info("Opaque validation outcome={} component={}",
         "wrong_audience", "orders-api");
```

Trong production, nên dùng structured logs với **correlation ID, route template, outcome, latency và AS dependency status**. Không ghi:

- Raw `Authorization` header, access/refresh token, client secret;
- Toàn bộ `OAuth2AuthenticatedPrincipal`/`Authentication` hoặc `getTokenAttributes()`;
- DPoP proof JWT hoặc private key;
- `sub`, `client_id`, tenant, raw `cnf` thumbprint trong public metrics;
- Full HTTP URL nếu có query chứa credential.

**Metrics labels** phải có số lượng giá trị giới hạn; không dùng token fingerprint, user ID hoặc client ID tùy ý làm label high-cardinality.

**RFC 7662 cho phép giảm metadata theo introspection caller.** Decorator không tự “hoàn nguyên” trường AS cố ý ẩn bằng cách dò qua endpoint khác, và không đưa metadata của RS A sang RS B qua cache chung. Privacy và authorization phải đồng thời đúng.

## 17. Đơn vị kiểm thử: audience decorator không cần AS thật

Một lợi ích của Decorator Pattern là có thể **unit test policy mà không gọi mạng**. Ta xây delegate giả trả principal được coi là đã xác minh trong test.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

class AudienceGuardingIntrospectorTest {

    private OpaqueTokenIntrospector delegateWithAudience(Object audience) {
        return token -> new DefaultOAuth2AuthenticatedPrincipal(
            "user-123",
            Map.of("aud", audience, "sub", "user-123"),
            List.of(new SimpleGrantedAuthority("SCOPE_orders.read"))
        );
    }

    @Test
    void acceptsCorrectAudience() {
        OpaqueTokenIntrospector introspector =
            new AudienceGuardingIntrospector(
                delegateWithAudience("orders-api"), "orders-api");
        assertNotNull(introspector.introspect("opq_test_T1"));
    }

    @Test
    void acceptsAudienceListContainingExpectedValue() {
        OpaqueTokenIntrospector introspector =
            new AudienceGuardingIntrospector(
                delegateWithAudience(List.of("orders-api", "billing-api")),
                "orders-api");
        assertNotNull(introspector.introspect("opq_test_T1"));
    }

    @Test
    void rejectsWrongAudienceEvenWithValidScope() {
        OpaqueTokenIntrospector introspector =
            new AudienceGuardingIntrospector(
                delegateWithAudience("billing-api"), "orders-api");
        assertThrows(BadOpaqueTokenException.class,
            () -> introspector.introspect("opq_test_T1"));
    }

    @Test
    void rejectsMissingAudience() {
        OpaqueTokenIntrospector delegate = token ->
            new DefaultOAuth2AuthenticatedPrincipal(
                "user-123",
                Map.of("sub", "user-123"),
                List.of(new SimpleGrantedAuthority("SCOPE_orders.read")));
        OpaqueTokenIntrospector introspector =
            new AudienceGuardingIntrospector(delegate, "orders-api");
        assertThrows(BadOpaqueTokenException.class,
            () -> introspector.introspect("opq_test_T1"));
    }
}
```

`AudienceGuardingIntrospector` là class ở mục 5, có thể đặt trong cùng package test để sử dụng. Unit test còn nên thêm:

- `aud` rỗng, null, number/object, danh sách có phần tử sai kiểu;
- `aud=orders-api-extra` không được match substring;
- delegate ném lỗi token: exception **không bị nuốt**;
- delegate ném lỗi dependency: wrapper **không tạo principal**;
- expected audience rỗng bị từ chối khi khởi tạo;
- principal metadata/authorities không bị wrapper sửa ngoài ý muốn.

**Unit test của decorator không chứng minh AS đã xác minh token.** Delegate trong test là mock/fake; phải tách khỏi integration test.

## 18. Kiểm Boot wiring và SecurityContext: MockMvc có giới hạn

Spring Security Test cung cấp `opaqueToken()` cho MockMvc:

```java
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.opaqueToken;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.status;

// Trích đoạn test, giả định có MockMvc và order fixture.
mvc.perform(get("/api/orders/42").with(opaqueToken()))
   .andExpect(status().isOk());
```

**Cảnh báo:** `with(opaqueToken())` **tạo `Authentication` giả trong test**, thường **không gọi `OpaqueTokenIntrospector`**, vì vậy **không kiểm decorator, audience guard, introspection URI hay revocation**. Nó chỉ có giá trị cho logic controller/authorization với principal mock.

Để kiểm decorator thật được wiring, dùng request HTTP có:

```http
GET /api/orders/42 HTTP/1.1
Host: orders.test.example
Authorization: Bearer opq_test_T1
```

Ứng dụng test phải chạy **SecurityFilterChain thật**, nối tới **AS introspection stub** trả metadata dự đoán. Nếu response của stub có `aud=billing-api`, decorator phải từ chối và protected handler không được gọi.

**Không khẳng định “Bean tồn tại” đồng nghĩa “chain sử dụng bean”**, nhất là khi ứng dụng có nhiều filter chains hoặc cấu hình explicit introspector khác nhau.

## 19. Integration test với AS stub và fault injection

```mermaid
sequenceDiagram
    autonumber
    participant T as Integration Test
    participant RS as Spring Boot + decorator
    participant AS as Mock introspection endpoint
    T->>RS: Bearer opq_test_orders
    RS->>AS: POST /introspect + RS credential
    AS-->>RS: active=true, aud=orders-api
    RS-->>T: 200 nếu scope/object đúng
    T->>RS: Bearer opq_test_billing
    RS->>AS: POST /introspect
    AS-->>RS: active=true, aud=billing-api
    RS-->>T: 401 (policy audience)
    T->>RS: Bearer opq_test_revoked
    RS->>AS: POST /introspect
    AS-->>RS: active=false
    RS-->>T: 401
    T->>RS: Bearer opq_test_unknown khi AS timeout
    RS->>AS: POST /introspect
    AS--xRS: Timeout
    RS-->>T: Không cấp quyền, lỗi dependency theo mapping
```

Một bộ integration tests đúng cần:

1. Xác minh **đúng URI** và phương thức `POST` của introspection từ property/bean đang dùng.
2. Kiểm RS dùng credential của **introspection caller** đã đăng ký, không phải `client_id` của OAuth client được cấp token.
3. Stub trả `active:true` với `aud`, `scope`, `exp` theo contract; kết quả được cấp quyền có điều kiện.
4. Stub trả `active:false` → request 401, không bao giờ có principal được chấp nhận.
5. Token đúng scope nhưng `aud` sai → wrapper từ chối, dù AS active.
6. Token sai scope nhưng audience đúng → authorization layer 403, không hiểu là lỗi AS.
7. Stub trả malformed JSON, thiếu metadata bắt buộc, timeout/5xx/TLS failure → không fail-open.
8. Test cache/revoke thật nếu ứng dụng bổ sung cache.
9. Nếu DPoP/mTLS, test proof ở **request authentication layer**, không chỉ test `cnf` trong response.

**Không dùng token production hoặc client secret thật trong AS stub.** Chỉ dùng credential test có phạm vi và môi trường được phép.

## 20. HTTP status và lỗi thường gặp khi decorate introspector

| Tình huống | Trạng thái logic | Response thường dùng |
| --- | --- | --- |
| Không có access token ở protected endpoint | Chưa xác thực | `401` Bearer challenge |
| AS xác nhận token `active:false` | Token không được công nhận | `401 invalid_token` |
| AS active nhưng `aud` khác RS | Token không dành cho resource | Thường `401 invalid_token` |
| AS active và aud đúng nhưng thiếu scope route | Auth hợp lệ, thiếu quyền | `403 insufficient_scope` |
| AS active/aud/scope đúng nhưng sai tenant | Không đủ quyền domain | `403` hoặc `404` theo policy |
| AS không sẵn sàng, không có cache còn hạn | Chưa xác minh được | Không cho phép; có thể `503` theo error mapping |
| Decorator config expected audience rỗng | Configuration error | Fail startup/health/config check |
| DPoP-bound token thiếu proof | Không chứng minh sender | Từ chối theo DPoP policy, không downgrade |
| mTLS-bound token không có cert đã xác minh | Không chứng minh certificate | Từ chối |

Ví dụ Bearer challenge cho token không hợp lệ:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
```

Nếu thiếu scope:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders.write"
```

**Không trả `error_description` chứa `client_id`, `sub`, raw token hoặc introspection secret**. Lỗi chi tiết thuộc security audit được phân quyền. Spring Security không mặc nhiên map mọi timeout ra `503`; cần test/filter/exception handler đúng version để giữ nghĩa lỗi.

## 21. Những anti-pattern cụ thể cần tránh

| Anti-pattern | Hậu quả | Hướng đúng |
| --- | --- | --- |
| Wrapper không gọi delegate | Bỏ qua token active/revoked | Gọi AS introspector trước khi xét policy |
| `catch (Exception)` rồi tạo principal | Fail-open khi AS lỗi | Propagate/fail closed, phân loại dependency |
| AS trả `active:false` nhưng wrapper “lấy từ cache cũ” | Token bị revoke vẫn dùng | TTL/invalidation và contract rõ |
| `aud` so `contains("orders")` | Cho qua audience tương tự nhưng khác | Exact match, type checking |
| Expected audience lấy từ request header | Client tự quyết token dành cho ai | RS server-side config |
| Tự thêm `ROLE_ADMIN` từ `client_id` text chưa kiểm | Privilege escalation | Policy từ AS metadata + allowlist RS |
| Cache ngoài cùng trả principal mà bỏ policy thay đổi | Stale authorization | Cache state có TTL; recheck policy |
| Key cache chỉ theo `sub` hoặc `client_id` | Trộn quyền giữa token khác nhau | Issuer + token fingerprint + caller scope |
| Gộp network outage và token invalid thành cùng negative cache | Từ chối sai/khó điều tra | Phân loại cacheable state vs transport errors |
| Log raw token/attributes để debug | Rò bearer credential và PII | Structured outcome/latency, redaction |
| Decorator coi `cnf` là đã xác minh DPoP | Không có request proof | Request-level PoP validation |
| MockMvc `with(opaqueToken())` được coi là integration test decorator | Decorator chưa hề chạy | HTTP Bearer + AS stub thực |
| Multi-issuer thử mọi AS với raw token | Token exfil/trust confusion | Trusted issuer selection |
| Wrapper đổi principal name mà quên attributes | Authorization khác nhau giữa endpoints | Đảm bảo principal contract/subject nhất quán |
| Decorator bắt buộc scope write cho mọi endpoint | Token read hợp lệ bị từ chối | Scope theo route/service |
| Bean decorator tạo nhưng filter chain dùng raw delegate | Policy audience bị bypass | Explicit wiring và integration tests |

**Khi debug lỗi 401/403**, tách ba tầng: delegate/AS có chấp nhận token không, decorator RS policy có chấp nhận metadata không, rồi authorization layer có chấp nhận action/object không. Không tắt audience check hoặc chuyển route sang `permitAll()` để né lỗi cấu hình.

## 22. Tình huống xuyên suốt: một token, nhiều policy

AS phát hai opaque access token:

```text
T_ORDERS
  client_id = sales-portal
  sub       = user-123
  aud       = orders-api
  scope     = orders.read
  active    = true

T_BILLING
  client_id = sales-portal
  sub       = user-123
  aud       = billing-api
  scope     = billing.read
  active    = true
```

`orders-api` dùng pipeline:

```text
SpringOpaqueTokenIntrospector
  -> Cache active state theo TTL
  -> AudienceGuardingIntrospector(expected="orders-api")
  -> ExpiryGuardingIntrospector
  -> Spring Security route authority + order ownership
```

| Bước | Request | Hệ thống quyết định |
| --- | --- | --- |
| **1** | T_ORDERS gọi GET `/orders/42` thuộc user-123 | Delegate active; aud khớp; scope read và ownership đạt → cho phép |
| **2** | T_BILLING gọi GET `/orders/42` | AS vẫn có thể trả active, nhưng **aud sai** → decorator từ chối |
| **3** | T_ORDERS gọi POST `/orders` | Decorator cho qua token-level, **route thiếu `orders.write`** → 403 |
| **4** | T_ORDERS gọi GET order thuộc tenant khác | Aud/scope đúng, **object policy** từ chối |
| **5** | AS revoke T_ORDERS | Delegate sau khi cache hết TTL/invalidation nhận `active:false` → từ chối |
| **6** | AS timeout với token chưa được cache hợp lệ | Không thể xác minh → **không cấp quyền**, phân loại dependency |
| **7** | RS thêm DPoP sender constraint | Introspection metadata một mình không đủ; yêu cầu proof mới mỗi request |

**Bài học:** decorator chặn những token không phù hợp **toàn Resource Server**, còn route/method và service xử lý **quyền thao tác và dữ liệu**. Việc chia lớp khiến code dễ kiểm thử hơn và tránh biến một principal đã xác thực thành “quyền truy cập tất cả”.

## 23. Ma trận kiểm thử cho Decorate introspector

| Test | Kết quả mong đợi |
| --- | --- |
| Delegate trả principal có `aud=orders-api` | Decorator cho qua |
| Delegate trả `aud=billing-api` | Từ chối |
| `aud=orders-api-extra` | Từ chối, không substring |
| `aud` array có `orders-api` | Cho qua nếu schema hợp lệ |
| `aud` array có number/null bên cạnh value đúng | Từ chối theo strict schema |
| `aud` thiếu/null | Từ chối khi contract bắt buộc |
| Expected audience rỗng | Fail constructor/startup |
| Delegate trả null | Không tạo Authentication, từ chối |
| Delegate ném token invalid | Exception không bị nuốt |
| Delegate ném AS timeout/TLS error | Không tự tạo principal |
| Token hết hạn `exp` trong quá khứ | Expiry decorator từ chối |
| `exp` kiểu không hỗ trợ theo contract | Từ chối, không parse tùy tiện |
| Clock lệch trong thử nghiệm | Có `Clock` injectable và policy rõ |
| Principal có scope `orders.read` | Giữ đúng authority `SCOPE_orders.read` |
| Principal thiếu scope write gọi POST | Route/method 403 |
| Scope khác hoa/thường | Không match ngoài ý muốn |
| Tự khai `X-Role: admin` | Không phát sinh quyền mới |
| User A token đúng scope đọc order B | Domain authorization từ chối |
| Client Credentials token gọi user-scoped route | Không giả `sub` |
| Opaque T1 gửi sang issuer khác | Trusted issuer config không gửi bừa raw token |
| RS-B nhận cache metadata riêng của RS-A | Cache caller partition ngăn lộ |
| Token đã revoke, cache hết TTL | Delegate/introspection từ chối |
| Cache bị invalidated ngay | Không dùng stale positive entry |
| AS 200 với `active:false` | Không coi HTTP 200 là token active |
| AS 401 cho RS credential sai | Không fail-open |
| AS timeout, không cache còn hạn | Không cấp quyền; dependency error |
| Bean decorator không được filter chain dùng | Integration test phát hiện |
| MockMvc `with(opaqueToken())` pass nhưng AS test không được gọi | Không tuyên bố decorator đã chạy |
| DPoP-bound token thiếu proof | Request-level validation từ chối |
| mTLS token có cert giả qua forwarded header | Không tin header do client tự tạo |
| Audit event chứa raw token/attributes | Redaction test fail và sửa |
| Nhiều requests đồng thời | Decorator không giữ state per-token trong instance mutable |
| Policy/allowlist thay đổi giữa cache entries | Policy version/invalidation được kiểm |

**Kiểm thử với token synthetic và AS stub được phê duyệt**, không dùng bearer credential thật trong logs/snapshots. Các test về cache/concurrency cần chạy với nhiều node nếu kiến trúc thực có cluster.

## 24. Checklist triển khai và câu hỏi tự kiểm tra

### Checklist triển khai

- Delegate của decorator là **`OpaqueTokenIntrospector` tin cậy** gọi AS qua HTTPS và xác thực RS caller.
- Decorator **luôn gọi delegate trước**; không tạo principal từ token raw hoặc request header.
- AS/RS có contract rõ về `active`, `aud`, `scope`, `exp`, `sub`, `client_id` và `cnf` khi cần.
- Expected audience và issuer mapping đến từ **cấu hình server**, không từ caller.
- Audience so **exact match**, kiểm kiểu dữ liệu và từ chối khi thiếu field bắt buộc.
- Expiration check dùng kiểu dữ liệu/đồng hồ theo contract; không suy TTL vô hạn nếu AS thiếu `exp`.
- Authority mapping từ metadata đã xác minh; không phát sinh đặc quyền từ header/role do client tự khai.
- Scope theo **route/method**, object/tenant policy tại service/database.
- `OpaqueTokenIntrospector` bean được wiring đúng filter chain; không có chain dùng raw delegate ngoài ý muốn.
- Cache metadata nếu có được partition theo issuer/token/caller, TTL và revocation SLO; không cache quyết định PoP request trước.
- Lỗi token khác **AS dependency failure**; cả hai fail closed nhưng mapping HTTP/metrics phải phân biệt.
- HTTP client introspection có TLS verification, timeout, retry limits, connection management và rotation RS credentials.
- DPoP/mTLS token cần **request-level proof/certificate** khớp `cnf`; decorator một mình không giải quyết PoP.
- Log/trace/metrics không chứa bearer token, client secret, principal attributes nhạy cảm, DPoP JWT hoặc raw thumbprint.
- Có unit tests của decorator và integration tests chạy filter chain thực qua AS stub.
- Theo dõi 401/403/dependency errors, audience mismatch, cache hit/TTL và độ trễ thu hồi.

### Câu hỏi tự kiểm tra

1. Vì sao Decorator Pattern phù hợp để thêm audience policy mà không tự viết lại introspection HTTP?
2. `OpaqueTokenIntrospector.introspect()` nhận gì và trả về kiểu gì?
3. Điều gì xảy ra nếu decorator bắt ngoại lệ của AS rồi tự trả principal `authenticated`?
4. Vì sao `aud.contains("orders")` không phải cách kiểm audience an toàn?
5. Khi `aud` thiếu nhưng RS cần audience để chặn token dùng sai đích, phải làm gì?
6. `client_id` của token khác gì credential `client-id` của RS ở cấu hình introspection?
7. Vì sao kiểm `orders.write` trong decorator toàn RS có thể chặn sai GET chỉ cần `orders.read`?
8. Nếu token có `active:true` nhưng `aud=billing-api`, `orders-api` nên làm gì?
9. Khi AS trả `active:false` trong HTTP 200, decorator có được coi token active không?
10. Nếu AS timeout, tại sao ném `BadOpaqueTokenException` cho mọi lỗi có thể làm sai giám sát?
11. Đặt cache **bên trong** audience/expiry decorator khác gì cache **bên ngoài** cả chuỗi?
12. Tại sao cache key cần issuer/caller context, không chỉ user ID?
13. Khi token có `cnf.jkt`, decorator có đủ dữ liệu để kiểm DPoP proof `htu/htm/jti` không?
14. `with(opaqueToken())` trong MockMvc có chạy `AudienceGuardingIntrospector` không?
15. Một integration test nào chứng minh Spring Security đang dùng bean decorator thay vì raw delegate?
16. Khi AS revoke T1, yếu tố nào quyết định độ trễ đến lúc RS từ chối T1?

**Ghi nhớ:** **Decorate introspector** là cách **kế thừa quy trình xác minh opaque token đáng tin** rồi thêm **policy của Resource Server** trước khi Spring Security tạo `Authentication`. Một decorator tốt **gọi delegate trước, kiểm metadata theo contract (đặc biệt audience), giữ nguyên nghĩa lỗi, không cấp quyền từ dữ liệu client tự khai, không làm lộ credential và không bypass bởi cache**. Nó vẫn phải được kết hợp với **scope/method/object authorization, revocation TTL và DPoP/mTLS proof nếu AS cấp sender-constrained token**. **Unit test wrapper chưa đủ**; chỉ integration test đi qua filter chain và AS stub mới chứng minh wiring và xác thực thực sự hoạt động.

**Tài liệu chuẩn và tài liệu Spring Security tham khảo:**

- Spring Security — *Servlet OAuth 2.0 Resource Server Opaque Token*: https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html
- Spring Security — *Servlet Authentication Architecture*: https://docs.spring.io/spring-security/reference/servlet/authentication/architecture.html
- Spring Security — *Authorize HTTP Requests*: https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html
- Spring Security — *Method Security*: https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html
- Spring Security — *Testing OAuth 2.0 with MockMvc*: https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html
- RFC 6749 — *The OAuth 2.0 Authorization Framework*: https://www.rfc-editor.org/rfc/rfc6749.html
- RFC 6750 — *The OAuth 2.0 Bearer Token Usage*: https://www.rfc-editor.org/rfc/rfc6750.html
- RFC 7009 — *OAuth 2.0 Token Revocation*: https://www.rfc-editor.org/rfc/rfc7009.html
- RFC 7662 — *OAuth 2.0 Token Introspection*: https://www.rfc-editor.org/rfc/rfc7662.html
- RFC 8705 — *OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens*: https://www.rfc-editor.org/rfc/rfc8705.html
- RFC 8707 — *Resource Indicators for OAuth 2.0*: https://www.rfc-editor.org/rfc/rfc8707.html
- RFC 9449 — *OAuth 2.0 Demonstrating Proof of Possession (DPoP)*: https://www.rfc-editor.org/rfc/rfc9449.html
- RFC 9700 — *Best Current Practice for OAuth 2.0 Security*: https://www.rfc-editor.org/rfc/rfc9700.html
