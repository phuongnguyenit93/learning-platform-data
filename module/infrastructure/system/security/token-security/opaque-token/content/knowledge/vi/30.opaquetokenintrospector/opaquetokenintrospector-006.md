# Tạo Authentication với OpaqueTokenIntrospector trong Spring Security

Trong OAuth 2.0, client gọi **Resource Server (RS)** bằng **access token**. Với **opaque token**, chuỗi credential thường chỉ là bí mật ngẫu nhiên, không chứa các claims có thể tự kiểm tra như một JWT. RS có thể gọi **Authorization Server (AS)** qua **OAuth 2.0 Token Introspection (RFC 7662)** để biết token có `active` hay không, được cấp cho `aud` nào, có `scope` gì và hết hạn vào thời điểm nào.

Khi dùng **Spring Security OAuth2 Resource Server**, câu hỏi “**Tạo Authentication**” dễ bị hiểu sai: **`OpaqueTokenIntrospector` không tự trả về một đối tượng `Authentication`**. Giao diện của nó có phương thức **`OAuth2AuthenticatedPrincipal introspect(String token)`**, nghĩa là **kiểm tra token và trả một principal đã được xác minh**. Sau đó **`OpaqueTokenAuthenticationProvider`** nhận kết quả và dùng **`OpaqueTokenAuthenticationConverter`** để tạo đối tượng **`BearerTokenAuthentication`** (mặc định). Cuối cùng **`BearerTokenAuthenticationFilter`** đưa authentication thành công vào **`SecurityContextHolder`** để Spring Security quyết định authorization.

Đây là chủ đề **“Tạo Authentication”** thuộc chương **OpaqueTokenIntrospector** của mô-đun `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`. Bài hướng dẫn cơ chế Spring Security tạo Authentication từ một opaque access token đã được AS xác minh, phân biệt principal/credentials/authorities, cách tùy chỉnh mapping đúng lớp, đọc SecurityContext trong controller, bảo vệ audience/scope/tenant, xử lý expiration/revocation/cache và kiểm thử. Mục tiêu là **hiểu và kiểm soát pipeline có sẵn của framework**, không viết lại hệ thống xác thực OAuth từ đầu.

> **Phiên bản tham chiếu:** Ví dụ chính dùng **Spring Boot 3.x / Spring Security 6.5** ở Servlet/Spring MVC. Spring Security 7.x có thay đổi chi tiết như hỗ trợ **authentication factors** (chẳng hạn `FACTOR_BEARER`); cần đối chiếu API của phiên bản đang chạy khi thay converter. Các đoạn WebFlux được nêu riêng vì dùng API reactive khác. Mọi URI/credential/example token là dữ liệu minh họa, không dùng trong production.

## 1. Ba lớp cần phân biệt: introspection, authentication và authorization

| Lớp | Câu hỏi | Thành phần tiêu biểu |
|---|---|---|
| **Introspection/validation** | “Token này do AS đáng tin xác nhận còn hiệu lực không, metadata là gì?” | `OpaqueTokenIntrospector` |
| **Authentication creation** | “Từ token đã xác minh, framework tạo đối tượng nhận diện caller nào?” | `OpaqueTokenAuthenticationProvider`, `OpaqueTokenAuthenticationConverter` |
| **Authorization** | “Caller đã xác thực có quyền truy cập route/tài nguyên cụ thể không?” | `authorizeHttpRequests`, `@PreAuthorize`, domain authorization |

**`active:true` không đồng nghĩa được phép làm mọi việc.** Một token còn hiệu lực vẫn có thể sai audience, thiếu scope, sai tenant hoặc không có quyền với object nghiệp vụ.

### 1.1. Opaque token và JWT có thể dùng cùng mô hình Authorization

Với JWT, Spring Security có thể dùng `JwtDecoder` để xác minh chữ ký/issuer/claims rồi tạo `JwtAuthenticationToken`. Với opaque token, nó thường dùng `OpaqueTokenIntrospector`, sau đó tạo `BearerTokenAuthentication`. **Cả hai đều cho Spring một `Authentication`** để các rule như `authenticated()` hoặc `hasAuthority(...)` hoạt động, nhưng nguồn tin cậy và kiểu principal khác nhau.

### 1.2. Không nhầm việc tạo đối tượng Java với xác thực thành công

Java code hoàn toàn có thể `new UsernamePasswordAuthenticationToken(...)`, `new BearerTokenAuthentication(...)` hoặc tạo `OAuth2AuthenticatedPrincipal`. **Việc tạo instance không chứng minh token hợp lệ**. Chỉ đối tượng đã đi qua chuỗi xác minh đáng tin và được provider/filter chấp nhận mới là Authentication được phép dùng để cấp quyền. Không tự biến bất kỳ input từ client thành authenticated principal.

## 2. Luồng đầy đủ: từ Bearer header đến SecurityContext

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant F as BearerTokenAuthenticationFilter
    participant M as AuthenticationManager / ProviderManager
    participant P as OpaqueTokenAuthenticationProvider
    participant I as OpaqueTokenIntrospector
    participant A as Authorization Server
    participant S as SecurityContextHolder
    participant R as Controller / Service
    C->>F: GET /api/orders/123 + Authorization: Bearer AT1
    F->>F: Extract token, tạo BearerTokenAuthenticationToken (chưa xác thực)
    F->>M: authenticate(unauthenticated token)
    M->>P: Chọn provider phù hợp
    P->>I: introspect("AT1")
    I->>A: RFC 7662 introspection + RS credential
    A-->>I: active=true, scope, aud, sub, exp...
    I-->>P: OAuth2AuthenticatedPrincipal đã xác minh
    P->>P: Converter tạo BearerTokenAuthentication
    P-->>M: Authentication thành công
    M-->>F: Authentication thành công
    F->>S: Lưu Authentication vào SecurityContext
    F->>R: Tiếp tục filter chain/authorization và handler
    R-->>C: Response sau khi kiểm tra quyền
```

**Điểm bảo mật quan trọng:** Spring **không** đưa token raw vào controller rồi yêu cầu controller tự gọi AS. Việc xác minh thường diễn ra trong **Spring Security filter chain**, trước khi request vào controller. Nếu xác minh thất bại, filter không đưa Authentication giả vào SecurityContext.

### 2.1. Luồng thất bại

```mermaid
flowchart TD
    A[Request đến RS] --> B{Có Bearer token hợp lệ về định dạng?}
    B -->|Không| X[Authentication challenge / từ chối]
    B -->|Có| C[BearerTokenAuthenticationToken]
    C --> D[OpaqueTokenAuthenticationProvider]
    D --> E{Introspection có kết quả đáng tin?}
    E -->|Không, timeout/5xx| U[Fail closed: lỗi dependency]
    E -->|Có| F{active=true và policy token đạt?}
    F -->|Không| X
    F -->|Có| G[Authentication thành công]
    G --> H[SecurityContext]
    H --> I{Route/scope/object policy đạt?}
    I -->|Không| Y[403/404 theo policy]
    I -->|Có| Z[Controller/service được chạy]
```

Đừng gọi exception từ AS timeout là bằng chứng `active:false`. **Fail closed** nghĩa là không cấp quyền khi không xác minh được; HTTP status có thể cần được chuẩn hóa theo hợp đồng API (ví dụ 503 cho AS outage) bằng security-layer failure handling.

## 3. Các kiểu dữ liệu Spring Security cần biết

| Kiểu | Trách nhiệm | Thời điểm tồn tại |
|---|---|---|
| `BearerTokenAuthenticationToken` | Chứa Bearer credential chưa xác thực để đưa vào `AuthenticationManager` | Ngay sau khi filter lấy token từ request |
| `OpaqueTokenIntrospector` | Contract xác minh `String token` và trả verified principal | Bên trong provider |
| `OAuth2AuthenticatedPrincipal` | Principal với name, attributes, authorities đã được trusted introspector chấp nhận | Sau introspection |
| `OpaqueTokenAuthenticationProvider` | Xác thực `BearerTokenAuthenticationToken` bằng introspector | Bên trong provider chain |
| `OpaqueTokenAuthenticationConverter` | Chuyển token raw + verified principal thành `Authentication` | Sau introspection thành công |
| `BearerTokenAuthentication` | `Authentication` mặc định đại diện Bearer AT đã được chấp nhận | Sau authentication |
| `OAuth2AccessToken` | Biểu diễn credential/token type, issuedAt/expiresAt/scopes | Bên trong `BearerTokenAuthentication` |
| `SecurityContext` | Lưu Authentication của request đang xử lý | Khi filter xác thực thành công |
| `GrantedAuthority` | Đơn vị quyền đã map (thường `SCOPE_...`) | Trong principal/Authentication |

**Ba tầng dữ liệu không đồng nhất:** `OAuth2AuthenticatedPrincipal` chứa attributes và authorities, `BearerTokenAuthentication` là đối tượng xác thực hoàn chỉnh, còn `OAuth2AccessToken` là biểu diễn access token credential đã được framework chấp nhận. **Không đặt nguyên raw bearer token vào API response, JSON logging hoặc audit record chỉ vì `Authentication` có thể tham chiếu token.**

## 4. Contract của `OpaqueTokenIntrospector`

Giao diện quan trọng trong package:

```java
package org.springframework.security.oauth2.server.resource.introspection;

public interface OpaqueTokenIntrospector {
    OAuth2AuthenticatedPrincipal introspect(String token);
}
```

Đoạn này là **dạng rút gọn mô tả chữ ký phương thức**. Một implementation hợp lệ:

1. Nhận token raw chỉ ở vùng tin cậy của server.
2. Xác minh token với AS/introspection hoặc token backing store **đáng tin**.
3. Đọc `active` và metadata theo hợp đồng.
4. **Trả `OAuth2AuthenticatedPrincipal` chỉ khi token được coi là hợp lệ**.
5. **Ném exception phù hợp khi token inactive, metadata sai hoặc AS không xác minh được**; không trả principal giả.

### 4.1. Trả principal nghĩa là đã xác minh thành công

```text
OpaqueTokenIntrospector.introspect("AT1")
    -> OAuth2AuthenticatedPrincipal  : token được chấp nhận
    -> exception                     : token không được chấp nhận
                                        hoặc không thể kiểm tra đáng tin
```

Không có kiểu trả `Optional.empty` hay `boolean active` trong contract chuẩn. **Một custom introspector trả principal không cần xác minh `active` là một lỗ hổng nghiêm trọng.**

### 4.2. Phân biệt `DefaultOAuth2AuthenticatedPrincipal` với `BearerTokenAuthentication`

`DefaultOAuth2AuthenticatedPrincipal` là implementation giúp tạo **principal** có attributes và authorities. Nó **không tự tương đương** Authentication được filter chấp nhận. Provider sẽ dùng principal này để tạo một Authentication sau khi validation đã hoàn tất.

## 5. Bật Resource Server để framework tạo Authentication tự động

Với Spring Boot 3.x/Spring MVC, thêm dependency:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.boot:spring-boot-starter-oauth2-resource-server'
}
```

### 5.1. Cấu hình `application.yml`

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: orders-resource-server
          client-secret: <INJECTED_FROM_SECRET_MANAGER>
```

`client-id/client-secret` ở đây là **credential của RS để xác thực với introspection endpoint**, không phải token của người dùng. Placeholder trong YAML phải được thay bằng **secret injection runtime**, không commit secret thật vào repository hoặc bật actuator/logging để lộ.

### 5.2. SecurityFilterChain (Servlet)

```java
package com.example.orders.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class SecurityConfig {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .requestMatchers(HttpMethod.POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:write")
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth2 -> oauth2
                .opaqueToken(Customizer.withDefaults()));
        return http.build();
    }
}
```

**Lưu ý:** Mẫu trên **chưa cấu hình CSRF** vì chính sách tùy threat model. Nếu ứng dụng là pure bearer-only stateless API, có thể cân nhắc `sessionCreationPolicy(STATELESS)` và tắt CSRF **khi chắc chắn không dùng cookie/session browser làm credential**. Nếu có cookie-based authentication hoặc BFF, giữ/thiết kế CSRF protection. Route health và Actuator cần policy riêng; `denyAll` sẽ chặn mọi route khác.

### 5.3. Không phải code controller tạo Authentication

Khi client gửi `Authorization: Bearer AT1`, `BearerTokenAuthenticationFilter` đi qua provider chain và trả authenticated object trước controller. Không cần controller gọi `new BearerTokenAuthentication(...)` hoặc gọi `introspect(...)` thủ công.

## 6. Token request và introspection response minh họa

Client gọi:

```http
GET /api/orders/123 HTTP/1.1
Host: orders.example.test
Authorization: Bearer AT1-opaque-demo
```

RS/AS trao đổi theo RFC 7662, ví dụ:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <RS-CREDENTIAL-ONLY>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=AT1-opaque-demo&token_type_hint=access_token
```

AS trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "active": true,
  "scope": "orders:read orders:write",
  "client_id": "orders-portal",
  "sub": "employee-123",
  "aud": "orders-api",
  "token_type": "Bearer",
  "iat": 1796461200,
  "exp": 1796461800
}
```

Thời điểm Unix ở ví dụ là **dữ liệu minh họa**, không dùng để tạo request thật. Trong RFC 7662, `active` là trường bắt buộc; `scope`, `client_id`, `sub`, `aud`, `iat`, `exp` ... là metadata tùy chọn theo chuẩn, vì vậy **AS–RS contract** phải đảm bảo các trường mà API cần.

### 6.1. Principal và Authentication hình thành như thế nào?

```text
Introspection result:
  active   = true
  sub      = employee-123
  scope    = orders:read orders:write
  aud      = orders-api

OpaqueTokenIntrospector trả OAuth2AuthenticatedPrincipal:
  name        = employee-123 (khi sub có mặt)
  attributes  = dữ liệu introspection theo contract
  authorities = SCOPE_orders:read, SCOPE_orders:write

OpaqueTokenAuthenticationProvider/Converter tạo Authentication:
  type           = BearerTokenAuthentication (mặc định)
  principal      = OAuth2AuthenticatedPrincipal
  credentials    = OAuth2AccessToken đã kiểm chứng
  authorities    = các quyền được map
  authenticated  = true
```

**Authentication có thể chứa raw token trong phần credential** ở phía server; không serialize toàn bộ Authentication vào log hay response JSON.

## 7. Phân biệt `principal`, `credentials`, `authorities` và `details`

| Thuộc tính của `Authentication` | Trong opaque flow điển hình | Không được dùng để suy điều gì |
|---|---|---|
| `getPrincipal()` | `OAuth2AuthenticatedPrincipal` với name/attributes | “Mọi thuộc tính do client gửi đều đáng tin” |
| `getCredentials()` / token accessor | Biểu diễn credential/token đã được xác minh, thường `OAuth2AccessToken` | “Được phép log toàn bộ token” |
| `getAuthorities()` | `GrantedAuthority` như `SCOPE_orders:read` | “Scope thay thế owner/tenant policy” |
| `isAuthenticated()` | `true` khi provider/filter xác thực thành công | “Access token còn active vĩnh viễn” |
| `getDetails()` | Request context hoặc details do framework/provider gắn | “Details luôn an toàn để xuất log” |
| `getName()` | Thường map từ `sub` nếu có | “`sub` tự là email hoặc ID toàn cục” |

Đối với phiên bản Spring Security có **factor-based authz**, authority set có thể chứa **`FACTOR_BEARER`** ngoài authorities theo scope. Đây là dấu hiệu mô hình của framework chứ **không phải một scope do AS cấp**. Không dựa vào một số lượng authorities cố định giữa Spring Security 6.5 và 7.x.

### 7.1. Principal name có thể không như kỳ vọng nếu AS thiếu `sub`

Spring Security tài liệu mô tả `Authentication#getName` map theo claim `sub` **nếu có**. Không nên mặc định mọi client-credentials token có `sub` đại diện cho người dùng. Với client credentials, API có thể dùng `client_id` và actor/service identity đã xác minh; cần xác định một **principal naming policy** rõ ràng trong AS–RS contract, tránh tự gán một username có thể trùng tenant/issuer.

### 7.2. Token type không phải role

`token_type=Bearer` mô tả cách trình bày token. `SCOPE_orders:read` là authority phân quyền. `ROLE_ADMIN` có semantics khác và chỉ nên xuất hiện nếu đã có trusted mapping từ AS/policy, không do request header tự khai.

## 8. Từ `scope` sang `GrantedAuthority`

Đối với opaque introspection, Spring Security mặc định đọc `scope` từ kết quả đã được AS xác minh rồi chuyển mỗi scope thành authority với prefix **`SCOPE_`**.

Ví dụ metadata:

```json
{
  "active": true,
  "sub": "employee-123",
  "scope": "orders:read orders:write",
  "aud": "orders-api"
}
```

Authorities:

```text
SCOPE_orders:read
SCOPE_orders:write
```

| Token scope do AS cấp | Spring authority thông thường | Dùng ở policy |
|---|---|---|
| `orders:read` | `SCOPE_orders:read` | `hasAuthority("SCOPE_orders:read")` |
| `orders:write` | `SCOPE_orders:write` | `hasAuthority("SCOPE_orders:write")` |
| `payments:refund` | `SCOPE_payments:refund` | Chỉ khi Payments API cũng đúng audience và policy |

**Không dùng `hasRole("orders:read")` khi chưa có trusted role mapping**, vì `hasRole` thường áp dụng prefix `ROLE_`. Scope không có tính phân cấp tự động: `orders:write` **không tự suy** `orders:read`, và `orders:read-all` không tương đương `orders:read`.

### 8.1. Scope thường là chuỗi phân tách bằng dấu cách

Trong RFC 6749, scope request/response thường được biểu diễn bằng các token phân tách bằng dấu cách; RFC 7662 cũng dùng `scope` tương ứng. Spring Security sẽ chuyển đổi response sang các scope authorities theo implementation. Khi tự viết mapper:

- Xử lý **chuẩn exact match** chứ không dùng `contains("read")`.
- Không tự chuyển chữ hoa/chữ thường nếu AS contract không cho phép.
- Tránh authority name injection từ claims ngoài hợp đồng.
- Không tự thêm scope không được AS cấp khi token ở sai audience hoặc client chưa được phép.
- Nếu thiếu `scope` mà endpoint bắt buộc scope, yêu cầu `hasAuthority` phải từ chối.

### 8.2. Principal authorities và authentication authorities

`OAuth2AuthenticatedPrincipal#getAuthorities()` là các quyền mà introspector/mapping đã xác định; `BearerTokenAuthentication#getAuthorities()` là quyền mà authorization framework xét. Trong default flow, chúng thường tương ứng, nhưng **custom `OpaqueTokenAuthenticationConverter` có thể tạo tập authorities khác**. Khi thay converter, phải kiểm tra **cả hai chỗ** để không vô tình nâng quyền hoặc bỏ authority dùng cho authentication factor.

## 9. `BearerTokenAuthentication` được tạo khi nào?

Spring Security chính thức mô tả pipeline như sau:

1. `BearerTokenAuthenticationFilter` tạo `BearerTokenAuthenticationToken` chứa token **chưa xác thực**.
2. `AuthenticationManager` chọn `OpaqueTokenAuthenticationProvider`.
3. Provider gọi `OpaqueTokenIntrospector.introspect(rawToken)`.
4. Nếu introspection thành công, provider dùng `OpaqueTokenAuthenticationConverter` để tạo authenticated object.
5. Kiểu mặc định là **`BearerTokenAuthentication`**, chứa `OAuth2AuthenticatedPrincipal` và `OAuth2AccessToken` credentials.
6. Filter cập nhật `SecurityContextHolder` và chuyển tới authorization/handler.

**Cần phân biệt hai lớp cùng chứa chữ “BearerTokenAuthentication”:**

```text
BearerTokenAuthenticationToken
    = yêu cầu xác thực, có raw credential, chưa được tin cậy

BearerTokenAuthentication
    = kết quả xác thực sau introspection và provider conversion
```

Chỉ nhìn tên lớp có thể khiến developer tưởng request mang token là đã được xác thực; thực tế **provider phải xác minh**.

### 9.1. `isAuthenticated()` có ý nghĩa trong request

Với một `BearerTokenAuthentication` được tạo đúng trong provider pipeline, `isAuthenticated()` cho biết Spring coi request đã xác thực. Điều đó **không bảo đảm token còn active ở thời điểm tương lai**. Với API stateless, request mới phải qua validation/caching policy tương ứng; không dùng một Authentication được lưu lâu để thay introspection trong mọi request sau.

### 9.2. Credential không được mang sang hệ khác tùy tiện

`BearerTokenAuthentication` có thể giữ access token raw (thông qua `OAuth2AccessToken`). Không:

- Serialize `Authentication` làm body của API.
- Đưa `getCredentials()` vào application log/exception.
- Forward `Authentication#getToken()` tới downstream khác audience.
- Cất `SecurityContext` đầy đủ vào Redis/cache nghiệp vụ chỉ vì tiện.
- Dùng token raw làm metric label hoặc message của queue.

Nếu cần gọi downstream API thay mặt caller, thiết kế token exchange/delegation đúng audience hoặc service credential được AS cấp quyền; không lấy raw bearer từ SecurityContext rồi tự động forward tới mọi service.

## 10. Đọc Authentication đã được tạo trong controller

Sau khi filter đã thành công, controller có thể nhận trực tiếp `BearerTokenAuthentication`:

```java
package com.example.orders.api;

import java.util.Map;
import org.springframework.security.oauth2.server.resource.authentication.BearerTokenAuthentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class WhoAmIController {

    @GetMapping("/api/whoami")
    public Map<String, String> whoAmI(BearerTokenAuthentication authentication) {
        return Map.of(
            "name", authentication.getName(),
            "authenticated", Boolean.toString(authentication.isAuthenticated())
        );
    }
}
```

**Chú ý:** Ví dụ SecurityFilterChain mục 5 đang `anyRequest().denyAll()` cho route chưa đăng ký. Muốn thực hiện `GET /api/whoami`, phải thêm policy cho route này (ví dụ `requestMatchers(HttpMethod.GET, "/api/whoami").authenticated()`) trước rule `denyAll`.

### 10.1. Dùng `@AuthenticationPrincipal`

```java
package com.example.orders.api;

import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class PrincipalController {

    @GetMapping("/api/principal-name")
    String principalName(
            @AuthenticationPrincipal OAuth2AuthenticatedPrincipal principal) {
        return principal.getName();
    }
}
```

Chỉ trả những trường caller được phép biết; **không trả `principal.getAttributes()` nguyên vẹn**. Introspection metadata có thể chứa `sub`, `client_id`, `scope`, subject/session IDs hoặc thông tin nội bộ khác.

### 10.2. Dùng `SecurityContextHolder` trong service đồng bộ

```java
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContextHolder;

Authentication authentication =
    SecurityContextHolder.getContext().getAuthentication();

if (authentication == null || !authentication.isAuthenticated()) {
    throw new IllegalStateException("AUTHENTICATION_REQUIRED");
}

String callerName = authentication.getName();
```

Trong business service, thường tốt hơn khi **truyền một authenticated caller ID/permission context đã được xác minh** hoặc dùng method security, thay vì để mọi lớp tùy ý đọc ThreadLocal. Nếu sử dụng async tasks, default `SecurityContextHolder` có ngữ cảnh theo luồng; việc đổi thread có thể làm mất context trừ khi dùng cơ chế propagation phù hợp.

### 10.3. `@PreAuthorize` kiểm tra method

```java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

@Service
public class OrderReadService {

    @PreAuthorize("hasAuthority('SCOPE_orders:read')")
    public void assertReadableByAuthenticatedCaller(String orderId) {
        // Vẫn kiểm tra tenant/owner của orderId trong service.
    }
}
```

Để annotation có hiệu lực cần bật `@EnableMethodSecurity` và gọi qua Spring-managed proxy tương ứng. **Method security không thay kiểm tra quyền đối tượng trong dữ liệu nghiệp vụ**.

## 11. Custom introspector: thêm audience guard đúng vị trí

**Audience (`aud`) cho biết token được cấp cho resource nào.** Nếu Orders RS nhận token có `aud=payments-api`, token có thể vẫn `active:true` và có scope giống tên Orders nhưng **không được phép dùng tại Orders**.

Default opaque introspection giúp xác minh AS và map scope, nhưng **đừng mặc định nó biết audience bắt buộc của mỗi API**. Có thể viết **decorator** cho verified introspector:

```java
package com.example.orders.security;

import java.util.Collection;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class AudienceCheckingIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;
    private final String requiredAudience;

    public AudienceCheckingIntrospector(
            OpaqueTokenIntrospector delegate, String requiredAudience) {
        this.delegate = delegate;
        this.requiredAudience = requiredAudience;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        // BẮT BUỘC: delegate phải xác minh token với AS tin cậy.
        OAuth2AuthenticatedPrincipal verified = delegate.introspect(token);

        Object aud = verified.getAttribute("aud");
        boolean correctAudience =
                requiredAudience.equals(aud)
                || (aud instanceof Collection<?> values
                    && values.contains(requiredAudience));

        if (!correctAudience) {
            // Không đưa token hoặc metadata nhạy cảm vào error message.
            throw new BadOpaqueTokenException("invalid_token");
        }
        return verified;
    }
}
```

**Vì sao decorator cần gọi delegate trước?** `aud` trong principal chỉ đáng tin khi metadata đến từ AS đã được xác minh. Không thể đọc `aud` từ một header `X-Audience` do client tự khai rồi tạo principal có authority.

### 11.1. Cấu hình bean dùng `SpringOpaqueTokenIntrospector`

Ví dụ Spring Boot 3.x/Spring Security 6.5+:

```java
package com.example.orders.security;

import org.springframework.boot.autoconfigure.security.oauth2.resource.OAuth2ResourceServerProperties;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.SpringOpaqueTokenIntrospector;

@Configuration
public class IntrospectionConfig {

    @Bean
    OpaqueTokenIntrospector opaqueIntrospector(
            OAuth2ResourceServerProperties props) {
        var config = props.getOpaquetoken();

        OpaqueTokenIntrospector delegate =
            SpringOpaqueTokenIntrospector
                .withIntrospectionUri(config.getIntrospectionUri())
                .clientId(config.getClientId())
                .clientSecret(config.getClientSecret())
                .build();

        return new AudienceCheckingIntrospector(delegate, "orders-api");
    }
}
```

**Chú ý phiên bản:** Cấu trúc ví dụ minh họa cách lấy cấu hình từ **Spring Boot 3.x**, với `OAuth2ResourceServerProperties` ở package `org.springframework.boot.autoconfigure.security.oauth2.resource`. Sang **Spring Boot 4.x**, package của lớp properties được tổ chức lại; cần đối chiếu phiên bản thực tế. `SpringOpaqueTokenIntrospector.withIntrospectionUri(...)` bắt đầu có từ **Spring Security 6.5**; trong 6.0–6.4 nên dùng API sẵn có của phiên bản hoặc Boot auto-configuration.

**Quan trọng:** Định nghĩa `@Bean OpaqueTokenIntrospector` sẽ thay thế default auto-configured introspector mà Spring Boot có thể tạo. Nếu custom bean quên delegate hoặc tạo dummy principal, ứng dụng có thể chấp nhận token không được AS cấp. Không thêm bean thứ hai cùng kiểu mà không xác định lựa chọn bean rõ ràng.

## 12. Custom authority mapping: vẫn giữ validated principal

Một AS có thể trả scope theo tên riêng hoặc thêm claim quyền nghiệp vụ. Nếu muốn map authority, thường nên **trang trí `OAuth2AuthenticatedPrincipal` được delegate trả về**, rồi để provider tạo `BearerTokenAuthentication` mặc định.

Ví dụ chỉ map một scope cũ sang một scope mới **được chính RS phê duyệt**, giữ các authorities vốn có:

```java
package com.example.orders.security;

import java.util.ArrayList;
import java.util.Collection;
import java.util.List;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class AuthorityMappingIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;

    public AuthorityMappingIntrospector(OpaqueTokenIntrospector delegate) {
        this.delegate = delegate;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        OAuth2AuthenticatedPrincipal verified = delegate.introspect(token);
        List<GrantedAuthority> mapped =
            new ArrayList<>(verified.getAuthorities());

        boolean legacyScopePresent = mapped.stream()
            .anyMatch(a -> "SCOPE_order.read".equals(a.getAuthority()));

        if (legacyScopePresent) {
            // Alias đã được tổ chức phê duyệt; KHÔNG suy theo substring.
            mapped.add(new SimpleGrantedAuthority("SCOPE_orders:read"));
        }

        return new DefaultOAuth2AuthenticatedPrincipal(
            verified.getName(), verified.getAttributes(), mapped);
    }
}
```

**Ranh giới an ninh:** Đây là chuyển đổi quyền **đã được AS cấp** theo mapping cụ thể, không phải cấp thêm role admin cho bất cứ ai có claim `role=admin` tùy ý. Khi đổi audience/issuer, một alias ở client A không được tự chuyển sang quyền ở resource B. Mapping phải được review, test và version hóa.

### 12.1. Không ghi đè mất authorities gốc

Nếu mapper tạo danh sách mới chỉ có `ROLE_USER`, nó có thể làm `hasAuthority("SCOPE_orders:read")` không còn hoạt động, hoặc khiến API chỉ dựa trên role quá rộng. Giữ authorities hợp lệ, thêm mapping trong whitelist, và test chính xác từng endpoint.

### 12.2. Sử dụng `OAuth2IntrospectionClaimNames`

Spring Security có các hằng tên claim như `OAuth2IntrospectionClaimNames.SCOPE`, `EXP` hoặc `SUB` để tránh lỗi gõ. Khi xử lý `scope`, cần hiểu implementation có thể đã chuẩn hóa thành **collection** trong principal; không mặc định giá trị lấy từ `principal.getAttribute("scope")` luôn là một raw String giống JSON response.

## 13. Thay `OpaqueTokenAuthenticationConverter` khi thực sự cần

**`OpaqueTokenAuthenticationConverter`** có contract:

```java
// Rút gọn để làm rõ chữ ký API Spring Security 5.8+:
Authentication convert(
    String introspectedToken,
    OAuth2AuthenticatedPrincipal authenticatedPrincipal
);
```

Converter được gọi **sau khi introspector xác nhận token**. `introspectedToken` là giá trị raw bearer AT; `authenticatedPrincipal` là metadata đã được kiểm tra. Nó có thể tạo custom `Authentication` nếu ứng dụng có lý do rõ ràng, nhưng trong phần lớn trường hợp **chỉ cần custom introspector cho principal/authority mapping** là đủ.

### 13.1. Khi nào nên dùng converter?

| Nhu cầu | Nên thay thành phần nào? |
|---|---|
| Thêm kiểm tra audience, tenant hoặc `exp` bắt buộc | Decorator `OpaqueTokenIntrospector`, trước khi tạo Authentication |
| Đổi alias scope / thêm authorities đã phê duyệt | Decorator introspector hoặc converter theo policy |
| Muốn tạo `Authentication` subtype riêng có contract rõ | `OpaqueTokenAuthenticationConverter` |
| Chỉ đọc user ID ở controller | Không cần converter; dùng `BearerTokenAuthentication` / `@AuthenticationPrincipal` |
| Muốn cache introspection | Decorator introspector có TTL/revocation policy; **không dùng converter** |
| Muốn bỏ qua active check và tạo principal giả | **Không bao giờ** |

### 13.2. Pseudocode tạo Authentication thủ công

```text
convert(raw_token, verified_principal):
    # Chỉ được gọi bởi provider sau verified introspection.
    require verified_principal is trusted and satisfies metadata contract
    issued_at = parse_trusted_iat(verified_principal)
    expires_at = parse_trusted_exp(verified_principal)
    require expires_at is later than now per policy

    credentials = OAuth2AccessToken(
        TokenType.BEARER,
        raw_token,
        issued_at,
        expires_at,
        approved_scopes
    )
    authorities = map_authorities_from_trusted_metadata()
    preserve_required_framework_authentication_factors()

    return BearerTokenAuthentication(
        verified_principal,
        credentials,
        authorities
    )
```

Đây là **pseudocode**, không phải method có thể paste nguyên vào Java. Với **Spring Security 7.x**, cần đặc biệt chú ý **`FACTOR_BEARER`** và các authentication factors do framework/provider mặc định quản lý. Custom converter bỏ mất marker này có thể ảnh hưởng các policy MFA/factor-based authorization. **Không thay converter chỉ để đổi tên principal**; cách đó tạo thêm trách nhiệm bảo mật không cần thiết.

### 13.3. Dựng một `BearerTokenAuthentication` trong unit test

Để hiểu cấu trúc đối tượng, có thể tự dựng **fake authentication cho test cô lập** bằng **test token giả**, không đưa logic này vào request handler production:

```java
import java.time.Instant;
import java.util.List;
import java.util.Map;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AccessToken;
import org.springframework.security.oauth2.server.resource.authentication.BearerTokenAuthentication;

var authorities = List.of(
    new SimpleGrantedAuthority("SCOPE_orders:read"));

var principal = new DefaultOAuth2AuthenticatedPrincipal(
    "employee-123",
    Map.of("sub", "employee-123", "aud", "orders-api"),
    authorities);

var accessToken = new OAuth2AccessToken(
    OAuth2AccessToken.TokenType.BEARER,
    "FAKE_TOKEN_FOR_UNIT_TESTS_ONLY",
    Instant.parse("2030-01-01T00:00:00Z"),
    Instant.parse("2030-01-01T01:00:00Z"));

var authentication =
    new BearerTokenAuthentication(principal, accessToken, authorities);
```

**Đây là ví dụ cấu trúc trong một method test Java (có `var`), không phải toàn bộ source file hoàn chỉnh.** Nó **không thực hiện introspection**, nên **không thể dùng làm bằng chứng token hợp lệ**. Trong production, cứ để `OpaqueTokenAuthenticationProvider` tạo Authentication sau validation.

## 14. Vòng đời `SecurityContext`: Authentication được lưu ở đâu?

Trong **Servlet stack**, sau khi provider xác thực thành công, `BearerTokenAuthenticationFilter` đưa `Authentication` vào `SecurityContext` cho phần còn lại của request. `SecurityContextHolder` thường sử dụng cơ chế gắn context với **luồng đang xử lý**, nên controller, method security và các filter sau đó truy cập được kết quả.

```text
HTTP request 1:
  Bearer AT1
  -> introspection / trusted cache according to configured policy
  -> BearerTokenAuthentication
  -> SecurityContext for request 1
  -> controller / service / response

HTTP request 2:
  Bearer AT1 again
  -> authentication pipeline again or bounded validated-cache policy
  -> new request-scoped SecurityContext
```

### 14.1. Resource Server stateless không phải “không có SecurityContext”

**Stateless** nghĩa là API không dựa trên HTTP session để duy trì đăng nhập giữa các request theo thiết kế. Spring vẫn cần **`SecurityContext` của request hiện tại** để method security/authorization hoạt động. Đừng suy rằng `SessionCreationPolicy.STATELESS` làm mất Authentication; nó thay chính sách session, không tắt SecurityContext cho request.

### 14.2. Không lưu toàn bộ Authentication tùy tiện trong session/cache

`BearerTokenAuthentication` có thể chứa access token raw và metadata cá nhân; serialize nó vào Redis hoặc lưu vô thời hạn làm tăng bề mặt token theft/privacy. Nếu cần giữ quyết định authentication tạm thời, phải thiết kế TTL, encryption, audience/issuer binding và revocation invalidation riêng; mặc định nên dựa vào filter chain hiện hành.

### 14.3. Async, scheduler và task executor

Khi xử lý `@Async`, `CompletableFuture` hoặc task executor, công việc có thể chuyển sang luồng khác. **SecurityContext mặc định không tự đi theo mọi task**. Sử dụng cơ chế `DelegatingSecurityContextExecutor`, `DelegatingSecurityContextRunnable` hoặc integration được Spring hỗ trợ **khi cần** và đánh giá data exposure/lifetime; không copy raw Bearer header vào ThreadLocal tự viết rồi quên xóa.

Một background job cũng không nhất thiết nên chạy bằng token của user từ request đã kết thúc. Nếu job kéo dài, cần identity/delegation phù hợp và token có audience, TTL, quyền được cấp rõ ràng.

## 15. Metadata không hợp lệ và Authentication phải thất bại

RFC 7662 response cho opaque token có thể như sau:

```json
{"active": false}
```

**`active:false` phải dẫn đến authentication failure**, không tạo principal có authorities rỗng rồi coi `isAuthenticated=true`. Đó là sự khác biệt giữa “token inactive” và “token active nhưng thiếu scope”.

### 15.1. Các trạng thái cần phân biệt

| Đầu vào / sự cố | Ý nghĩa | Kết quả an toàn |
|---|---|---|
| Không có Bearer token | Không có credential cho route bảo vệ | 401/challenge phù hợp |
| AT có format sai/nhập nhằng | Không có một credential hợp lệ | Từ chối |
| AS trả `200 {"active":false}` | Không xác nhận token active | Authentication failure, thường 401 |
| AS trả `active:true`, scope không đủ | Authentication có thể thành công nhưng authorization không đủ | Thường 403/`insufficient_scope` |
| AS trả `active:true`, audience sai | Token không dành cho API này | Policy validation từ chối, không tạo Authentication được sử dụng |
| AS trả `active:true` nhưng thiếu metadata bắt buộc | Không thể đánh giá chính sách API | Fail closed theo contract |
| AS introspection HTTP 401 | Thường là credential RS đối với AS bị từ chối | Lỗi tích hợp; không coi user token bị revoke |
| AS timeout/HTTP 5xx | Không có kết quả mới đáng tin | Cache còn hạn nếu policy cho phép, nếu không fail closed |
| Malformed introspection JSON | Không thể tin response | Không tạo Authentication |
| AS trả dữ liệu giả mạo không qua TLS hoặc issuer đáng tin | Mất ranh giới tin cậy | Không chấp nhận response |

**`active:true` và `exp` là hai lớp metadata có liên quan nhưng không thay nhau.** AS phải tính trạng thái dựa trên expiry/revoke/grant policy; nếu RS cần `exp` để enforce TTL hoặc cache, nên có hợp đồng bắt buộc field này.

### 15.2. Kiểm tra `exp` ở decorator khi API yêu cầu

Có những AS chỉ trả `active` mà không trả `exp` vì `exp` là trường tùy chọn ở RFC 7662. Nếu Orders RS yêu cầu một deadline rõ để quản lý cache, custom introspector có thể từ chối khi metadata không đủ:

```java
import java.time.Clock;
import java.time.Instant;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;

static Instant parseInstantClaim(Object value) {
    if (value instanceof Instant instant) {
        return instant;
    }
    if (value instanceof Number number) {
        return Instant.ofEpochSecond(number.longValue());
    }
    return null;
}

// Trong decorator introspect(), CHỈ sau delegate.introspect(token):
OAuth2AuthenticatedPrincipal verified = delegate.introspect(token);
Instant expiration = parseInstantClaim(verified.getAttribute("exp"));
if (expiration == null || !expiration.isAfter(Clock.systemUTC().instant())) {
    throw new BadOpaqueTokenException("invalid_token");
}
return verified;
```

Đây là **đoạn code rút gọn ở trong một class**, chưa phải source Java đầy đủ; mục đích minh họa policy. `iat`, `exp` có thể đã được Spring chuyển thành `Instant` tùy implementation. Dùng một clock được inject trong unit test để kiểm tra biên thời gian rõ ràng; không tự chuyển milliseconds thành epoch seconds nếu contract không quy định.

### 15.3. Không tự cho thêm thời hạn

Sai:

```text
if principal.exp is missing:
    principal.exp = now + 24h
    authentication = success
```

Nếu contract không có expiry, cần quy tắc đã phê duyệt về validation/TTL; **RS không có quyền tự phát hành thời hạn mới cho token của AS**.

## 16. Aud, scope, subject và tenant: Authentication đúng chưa đủ

Giả sử AS trả:

```json
{
  "active": true,
  "client_id": "orders-portal",
  "sub": "employee-123",
  "aud": "orders-api",
  "scope": "orders:read",
  "exp": 1893456000
}
```

Framework tạo Authentication được coi là authenticated; route `GET /api/orders/123` có thể qua rule `SCOPE_orders:read`. Nhưng còn câu hỏi:

- `employee-123` có quyền đọc đơn hàng `123` không?
- Đơn hàng `123` thuộc tenant nào?
- Token có đại diện user hay service account?
- `client_id` có nằm trong danh sách client được phép đọc Orders không, nếu policy yêu cầu?
- User/client/grant có bị disable sau khi AS đánh giá token không?

Không dùng `Authentication#getName()` để suy mặc định tenant. Cùng `sub` string có thể tồn tại ở nhiều issuer/tenant; xác định danh tính theo **issuer/tenant/sub mapping** đáng tin. **Authorization trên object vẫn phải được service/domain policy thực thi**, bên cạnh scope.

### 16.1. Bảo vệ khỏi token substitution

Nếu client trình bày AT có `aud=payments-api` tại Orders API và RS không kiểm tra audience, Authentication có thể được tạo từ token còn active nhưng **không đúng resource**. Decorator mục 11 phải từ chối trước khi filter đưa Authentication vào SecurityContext.

### 16.2. Scope ALL-of và ANY-of

Ví dụ endpoint cần `orders:read` và `orders:export`:

```text
ALL_OF required = orders:read, orders:export
token granted    = orders:read
result           = DENY
```

Spring Security có thể dùng expression/method policy kết hợp `hasAuthority(...)`:

```java
@PreAuthorize(
    "hasAuthority('SCOPE_orders:read') and " +
    "hasAuthority('SCOPE_orders:export')"
)
public void exportOrders() {
    // Thực hiện business action sau object/tenant checks.
}
```

Đừng hiểu `hasAnyAuthority(...)` là ALL-of; nó là OR/ANY-of. Scope `orders:read-all` không tự bao gồm `orders:read` nếu policy không định nghĩa cụ thể.

## 17. Opaque introspection so với JWT decoder trong tạo Authentication

| Hạng mục | Opaque introspection | JWT validation |
|---|---|---|
| Công cụ xác minh Spring điển hình | `OpaqueTokenIntrospector` | `JwtDecoder` |
| Nguồn metadata | AS response qua RFC 7662 hoặc backing store tin cậy | JWT claims/issuer/keys theo profile |
| Provider | `OpaqueTokenAuthenticationProvider` | `JwtAuthenticationProvider` |
| Authentication mặc định | `BearerTokenAuthentication` | `JwtAuthenticationToken` |
| Principal mặc định | `OAuth2AuthenticatedPrincipal` | `Jwt` |
| Scope authority điển hình | `SCOPE_...` | `SCOPE_...` |
| Revocation trước `exp` | Có thể hỏi trạng thái AS; cache có độ trễ | Cần thêm state/denylist/epoch/short TTL nếu cần revoke tức thời |
| Rủi ro token bị lộ | Bearer AT có thể replay | Bearer JWT có thể replay |
| Authentication object có quyền truy cập? | Có, sau validation | Có, sau validation |

**Opaque không tự động là PoP token** và JWT cũng không tự động là bearer hay sender-constrained trong mọi trường hợp. Profile token, cách presentation và bằng chứng sở hữu khóa phải được AS/RS thống nhất.

### 17.1. Đừng đoán token type bằng số dấu chấm

`BearerTokenAuthenticationFilter` nhận chuỗi Bearer. Nếu bạn cấu hình opaque introspection, Spring sẽ đưa chuỗi đó đến AS theo contract, **kể cả chuỗi trông giống JWT**. Một hệ có thể introspect JWT để có trạng thái thu hồi, nhưng không được tự parse claims rồi bỏ AS khi introspection timeout.

### 17.2. Không dùng ID token làm access token

OpenID Connect **ID token** phục vụ ngữ cảnh xác thực danh tính ở client, không phải OAuth access credential chung cho RS. Nếu RS tự biến ID token thành bearer Authentication vì thấy `sub` và `scope` quen thuộc, có thể tạo token confusion. Chỉ chấp nhận loại token mà AS–RS contract/phân loại token cho phép.

## 18. Revocation và caching: Authentication không sống mãi

**Opaque token thường có lợi thế** vì AS có thể đánh dấu token `REVOKED` và trả `active:false` qua introspection trước `exp`. Nhưng RS có thể dùng **positive introspection cache** để giảm latency.

```mermaid
sequenceDiagram
    participant C as Client
    participant R as Resource Server
    participant K as Introspection Cache
    participant A as Authorization Server
    C->>R: Bearer AT1
    R->>A: Introspect AT1
    A-->>R: active=true, exp, scope, aud
    R->>K: Cache verified principal trong TTL
    Note over A: Security revokes AT1
    C->>R: Bearer AT1 lần nữa
    R->>K: Cache lookup
    K-->>R: Stale active=true nếu còn TTL
    R->>A: Introspect sau TTL/invalidation
    A-->>R: active=false
    R-->>C: Từ chối request
```

### 18.1. Cache cái gì?

Nên cache **kết quả xác minh token/verified principal metadata** (nếu policy cho phép), không cache đối tượng `Authentication` “vĩnh viễn” chứa raw credential và quyền vào mọi ngữ cảnh.

| Thành phần | Có thể lưu gì? | Giới hạn |
|---|---|---|
| `OpaqueTokenIntrospector` wrapper cache | Metadata active, scope, aud, exp, principal | TTL, revoke invalidation, issuer/resource context |
| `SecurityContext` request | Authentication của request hiện tại | Không đồng nhất với distributed positive cache |
| RS authorization cache | Quyền object ngắn hạn nếu có nhu cầu | Thay đổi tenant/ACL/grant và revocation |
| Replay cache DPoP | `jti` đã dùng | Proof time window, atomic replay check |

**Caching introspection không thay kiểm tra DPoP proof/mTLS certificate trên request mới** nếu token sender-constrained.

### 18.2. Giới hạn TTL

```text
positive_cache_ttl =
    min(configured_ttl, max(0, token_exp - now))
```

Ví dụ cache policy 15 giây, token còn 4 giây: cache dương **không vượt 4 giây**. Nếu `exp` thiếu mà RS yêu cầu deadline tuyệt đối, cần policy fail-closed hoặc nguồn deadline đáng tin khác; không đoán từ độ dài opaque token.

### 18.3. AS timeout và cache hết hạn

Khi AS không khả dụng và không có cache hợp lệ, `OpaqueTokenIntrospector` không thể xác nhận một principal mới. **Không trả principal giả** để giữ availability. Nên trả lỗi dịch vụ thích hợp và quan sát `AS_UNAVAILABLE`; không ghi raw token/RS credentials trong exception.

### 18.4. Cache phải tách issuer/resource

Nếu Orders và Payments có AS, audience hoặc rules khác nhau, **không dùng lại một entry verified principal chỉ vì token string trùng**. Cache key nên ràng buộc token fingerprint/HMAC, trusted AS/issuer, resource/audience và phiên bản policy khi thích hợp. Không lưu raw bearer token làm key trong Redis/log khi có thể tránh.

## 19. DPoP/mTLS: default Bearer Authentication chưa đủ

DPoP (RFC 9449) và mTLS certificate-bound access tokens (RFC 8705) có thể dùng cùng **opaque token**. AS có thể trả confirmation metadata qua introspection:

```json
{
  "active": true,
  "scope": "orders:read",
  "aud": "orders-api",
  "cnf": {
    "jkt": "<JWK-THUMBPRINT>"
  }
}
```

**Default opaque `BearerTokenAuthentication` không tự chứng minh DPoP key ownership.** Với DPoP, client dùng `Authorization: DPoP ...` và header proof; RS phải xác minh chữ ký, thumbprint, `htm`, `htu`, `iat`, `jti`, `ath` và nonce nếu áp dụng. Spring Security 7 có thêm các component/profile liên quan nhưng cần đối chiếu version/support thực tế; không dùng `opaqueToken()` đơn lẻ thay toàn bộ proof validation.

Với mTLS-bound token, header HTTP vẫn có thể là `Authorization: Bearer ...`, nhưng RS/gateway cần xác minh **client certificate ở kết nối TLS** và đối chiếu thumbprint `cnf["x5t#S256"]`. Chỉ tin certificate context từ proxy/gateway đã xác thực, không tin header `X-Client-Cert` do client Internet tự đặt.

**Không downgrade token có sender constraint thành bearer thuần** khi thiếu proof/certificate. Một `OAuth2AuthenticatedPrincipal` trả về từ AS chỉ chứa metadata binding; RS phải kiểm tra bằng chứng của **request hiện tại**.

## 20. Reactive/WebFlux tạo Authentication như thế nào?

WebFlux dùng chuỗi reactive riêng:

| Spring MVC/Servlet | Spring WebFlux |
|---|---|
| `HttpSecurity` | `ServerHttpSecurity` |
| `SecurityFilterChain` | `SecurityWebFilterChain` |
| `OpaqueTokenIntrospector` | `ReactiveOpaqueTokenIntrospector` |
| `OAuth2AuthenticatedPrincipal introspect(String)` | `Mono<OAuth2AuthenticatedPrincipal> introspect(String)` |
| `SecurityContextHolder` thread context | Reactor context / reactive security context |
| `@AuthenticationPrincipal` trong MVC | `@AuthenticationPrincipal` trong WebFlux handler |

Một Reactive implementation tối giản có dạng:

```java
import java.util.Collection;
import reactor.core.publisher.Mono;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.ReactiveOpaqueTokenIntrospector;

public final class ReactiveAudienceCheckingIntrospector
        implements ReactiveOpaqueTokenIntrospector {

    private final ReactiveOpaqueTokenIntrospector delegate;

    public ReactiveAudienceCheckingIntrospector(
            ReactiveOpaqueTokenIntrospector delegate) {
        this.delegate = delegate;
    }

    @Override
    public Mono<OAuth2AuthenticatedPrincipal> introspect(String token) {
        return delegate.introspect(token).flatMap(principal -> {
            Object aud = principal.getAttribute("aud");
            boolean allowed = "orders-api".equals(aud)
                || (aud instanceof Collection<?> values
                    && values.contains("orders-api"));
            return allowed ? Mono.just(principal)
                : Mono.error(new BadOpaqueTokenException("invalid_token"));
        });
    }
}
```

**Đây là implementation mẫu của một decorator reactive**, chưa có bean để cấu hình `delegate` từ AS; phải cung cấp `SpringReactiveOpaqueTokenIntrospector` hoặc implementation đáng tin của phiên bản đang dùng. Trong WebFlux **không chặn event loop bằng introspection HTTP đồng bộ** hoặc dùng Servlet `SecurityContextHolder` như cách propagate context chính.

### 20.1. Cấu hình WebFlux security chain

```java
@Bean
SecurityWebFilterChain securityWebFilterChain(ServerHttpSecurity http) {
    return http
        .authorizeExchange(exchanges -> exchanges
            .pathMatchers("/api/**").authenticated()
            .anyExchange().denyAll())
        .oauth2ResourceServer(oauth2 ->
            oauth2.opaqueToken(Customizer.withDefaults()))
        .build();
}
```

Đoạn này **chỉ xác nhận authentication**, chưa có scope/audience/tenant policy và cần imports/`@Configuration` phù hợp. Đừng dùng `SecurityFilterChain` và `SecurityWebFilterChain` trộn lẫn trong cùng một ví dụ mà không xác định stack của dự án.

## 21. Unit test: provider thực sự trả `BearerTokenAuthentication`

Để kiểm tra **quá trình tạo Authentication**, có thể test trực tiếp `OpaqueTokenAuthenticationProvider` với một `OpaqueTokenIntrospector` giả **chỉ dùng trong unit test**.

Ví dụ JUnit 5, Spring Security 6.5:

```java
package com.example.orders.security;

import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.authentication.BearerTokenAuthentication;
import org.springframework.security.oauth2.server.resource.authentication.BearerTokenAuthenticationToken;
import org.springframework.security.oauth2.server.resource.authentication.OpaqueTokenAuthenticationProvider;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

class OpaqueAuthenticationProviderTest {

    @Test
    void verifiedPrincipalBecomesBearerTokenAuthentication() {
        OAuth2AuthenticatedPrincipal verified =
            new DefaultOAuth2AuthenticatedPrincipal(
                "employee-123",
                Map.of(
                    "sub", "employee-123",
                    "aud", "orders-api",
                    "scope", List.of("orders:read")
                ),
                List.of(new SimpleGrantedAuthority("SCOPE_orders:read"))
            );

        // FAKE verified result for UNIT TEST ONLY.
        // Trong production không được trả principal mà chưa introspect AS.
        OpaqueTokenIntrospector trustedStub = token -> verified;
        var provider = new OpaqueTokenAuthenticationProvider(trustedStub);

        Authentication result = provider.authenticate(
            new BearerTokenAuthenticationToken("FAKE_AT_UNIT_TEST"));

        assertInstanceOf(BearerTokenAuthentication.class, result);
        assertTrue(result.isAuthenticated());
        assertEquals("employee-123", result.getName());
        assertTrue(result.getAuthorities().stream().anyMatch(
            a -> "SCOPE_orders:read".equals(a.getAuthority())));
        assertSame(verified, result.getPrincipal());
    }
}
```

**Giá trị của test:** nó khẳng định provider tạo kiểu Authentication đúng và giữ principal/authority được đưa vào. **Giới hạn:** stub trả principal đã được “giả sử là verified”, nên **không kiểm tra HTTP introspection, `active`/`exp`, revocation, AS credential hoặc audience guard**.

### 21.1. Unit test decorator từ chối audience sai

```java
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.List;
import java.util.Map;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

OpaqueTokenIntrospector verifiedStub = token ->
    new DefaultOAuth2AuthenticatedPrincipal(
        "employee-123",
        Map.of("sub", "employee-123", "aud", "payments-api"),
        List.of());

var guarded = new AudienceCheckingIntrospector(
    verifiedStub, "orders-api");

assertThrows(BadOpaqueTokenException.class,
    () -> guarded.introspect("FAKE_TOKEN"));
```

Đây là đoạn code bên trong method test. Nếu implementation trả principal có `aud` sai, decorator **không** biến nó thành Authentication hợp lệ. Ngoài test negative, thêm test positive với `aud` là chuỗi hoặc collection chứa đúng `orders-api`.

### 21.2. Test principal shape và authorities tách biệt

| Phần cần assert | Cách kiểm tra |
|---|---|
| Introspector trả principal | `getName()`, `getAttributes()`, `getAuthorities()` |
| Provider trả Authentication | `instanceof BearerTokenAuthentication` |
| Authentication thành công | `isAuthenticated() == true` |
| Quyền scope | Có `SCOPE_orders:read`, không có `SCOPE_orders:write` nếu AS không cấp |
| Name mapping | Trùng `sub` hoặc policy identity đã duyệt |
| Audience policy | Sai `aud` làm introspector ném exception |
| Expiration policy | Thiếu/hết `exp` bị từ chối khi contract yêu cầu |
| Không có raw leak | Logger/response không chứa `FAKE_AT_UNIT_TEST` |

Nếu chuyển sang Spring Security 7, **assert quyền theo scope và các factor authorities** có thể cần điều chỉnh; không viết test cứng “chính xác chỉ có một authority” trên mọi version.

## 22. MockMvc `opaqueToken()`: tiện nhưng khác introspection thật

`spring-security-test` có request post-processor `opaqueToken()` để giả lập xác thực trong test MVC:

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.opaqueToken;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class OrderRouteSecurityTest {
    @Autowired MockMvc mvc;

    @Test
    void canReadWithScope() throws Exception {
        mvc.perform(get("/api/orders/123").with(
                opaqueToken().authorities(
                    new SimpleGrantedAuthority("SCOPE_orders:read"))))
            .andExpect(status().isOk());
    }
}
```

**Đoạn test này giả định endpoint `/api/orders/123` tồn tại, business layer của fixture cho phép đọc và test context được cấu hình chính xác**. Nếu controller trả status khác theo nghiệp vụ, điều chỉnh assertion. Nó **không** đi qua HTTP introspection thật, nên không chứng minh `client-secret`, AS URL, response parser, `active:false` và policy của custom introspector được thực thi.

### 22.1. Kiểm tra 401/403 đúng

- Request **không có Bearer token** tới route bảo vệ thường bị challenge **401**.
- Token được xác thực nhưng **thiếu scope** thường bị từ chối **403**.
- Token **inactive/revoked** không được biến thành principal để rồi trả 403; đó là **authentication failure**.
- AS timeout không chứng minh token inactive; status outward có thể cần **503** theo hợp đồng do security-layer handler cấu hình/test.

**Không viết một test duy nhất “200 OK với `opaqueToken()`” rồi kết luận Resource Server đã an toàn.**

## 23. HTTP integration test: chạy qua filter, provider và AS stub

Một integration test quan trọng phải gửi **Bearer header thật** đến ứng dụng test và để `OpaqueTokenIntrospector` gọi **AS stub/mocked HTTP server** qua mạng thử nghiệm.

```mermaid
sequenceDiagram
    autonumber
    participant T as Test Client
    participant F as Spring Security Filter
    participant P as Opaque Token Provider
    participant I as Real Introspector
    participant M as Mock AS /introspect
    T->>F: Authorization: Bearer FAKE-AT
    F->>P: BearerTokenAuthenticationToken
    P->>I: introspect(FAKE-AT)
    I->>M: POST /introspect + test RS credential
    M-->>I: HTTP 200, active=true, aud, scope, sub, exp
    I-->>P: Verified principal
    P-->>F: BearerTokenAuthentication
    F-->>T: Protected HTTP result / status
```

### 23.1. Một AS stub response thành công

```json
{
  "active": true,
  "client_id": "orders-portal",
  "sub": "employee-123",
  "aud": "orders-api",
  "scope": "orders:read",
  "exp": 1893456000
}
```

Test cần chứng minh:

1. AS stub nhận **POST** đúng `/introspect`.
2. Form body chứa `token=FAKE-AT`, không tự nhầm với Bearer credential RS.
3. Request dùng **introspection client authentication** đúng cấu hình test.
4. `OpaqueTokenIntrospector` trả principal với `sub`/scope/audience đáng tin.
5. Provider tạo `BearerTokenAuthentication` và route `SCOPE_orders:read` được xét.
6. Không có raw token hoặc RS credential trong logs/tracing/public response.

### 23.2. AS stub response inactive

```json
{"active": false}
```

Test bảo đảm provider không tạo Authentication được chấp nhận, controller không thực thi, request bảo vệ trả lỗi phù hợp.

### 23.3. AS stub response sai audience

```json
{
  "active": true,
  "scope": "orders:read",
  "aud": "payments-api",
  "exp": 1893456000
}
```

Test phải từ chối request ở **AudienceCheckingIntrospector**. Nếu nó vẫn vào controller, một trong hai lỗi có thể xảy ra: custom bean chưa được nối vào filter chain hoặc code guard không được gọi.

### 23.4. AS stub response thiếu scope

```json
{
  "active": true,
  "aud": "orders-api",
  "scope": "orders:read",
  "exp": 1893456000
}
```

GET route đọc có thể đi tiếp; POST route yêu cầu `SCOPE_orders:write` phải bị từ chối bởi authorization. Đây là **phân biệt authentication với authorization** dễ kiểm chứng nhất.

### 23.5. AS stub lỗi hạ tầng

Mô phỏng HTTP `401` do RS credentials sai, `429` rate limit, `500/503`, network timeout, malformed JSON. Mục tiêu:

- Không tạo authenticated principal khi không có introspection kết quả tin cậy.
- Error classification rõ token inactive vs AS caller auth lỗi vs outage.
- Không retry vô hạn hoặc gây request storm.
- Không ghi raw AT/`client_secret` trong HTTP client exception.
- Test status outward theo custom security error handling, không giả định default framework luôn trả 503.

## 24. Trường hợp thực tế: Orders API có role của client nhưng token sai audience

Giả sử cùng AS phục vụ **Orders** và **Payments**. Một token có:

```json
{
  "active": true,
  "client_id": "orders-portal",
  "sub": "employee-123",
  "aud": "payments-api",
  "scope": "orders:read"
}
```

Nếu introspector chỉ kiểm tra `active:true` rồi provider tạo `SCOPE_orders:read`, Orders API có thể cho request đi qua URL matcher **nếu không có audience policy**. Việc này minh họa nguy cơ **token substitution**.

**Sửa đúng lớp:** Decorator kiểm tra `aud=orders-api` trước khi trả principal. `OAuth2AuthenticatedPrincipal` chỉ được phát ra khi token có thể dùng tại resource này. Provider sau đó tạo BearerTokenAuthentication, và Spring authorization tiếp tục kiểm tra scope.

Không xử lý bằng cách tạo `ROLE_ORDERS` cho mọi token có `client_id=orders-portal`: client identity không thay audience của AT.

## 25. Trường hợp thực tế: một service principal không có user `sub`

Backend job dùng `client_credentials` và AS trả:

```json
{
  "active": true,
  "client_id": "warehouse-sync",
  "aud": "inventory-api",
  "scope": "inventory:read",
  "exp": 1893456000
}
```

Trong một số AS contract, token service-to-service **không mang subject là người dùng**. Do đó:

- Không giả lập `sub=user-unknown` rồi coi là người dùng hợp lệ.
- Kiểm tra `client_id` theo workload identity khi policy yêu cầu.
- Định nghĩa application principal naming rõ ràng nếu nghiệp vụ cần hiển thị/tổ chức audit.
- Không cấp quyền object của người dùng thật chỉ từ client ID.
- Nếu downstream cần hành động “thay mặt user”, dùng token exchange/delegation phù hợp, không tự sửa Authentication thành user identity.

Một custom introspector có thể tạo principal name phù hợp **sau khi verified metadata** (ví dụ `client:warehouse-sync`), nhưng tên đó là **nhãn identity trong phạm vi policy**, không chứng minh user principal hoặc quyền tự động.

## 26. Trường hợp thực tế: token đã revoke nhưng cache còn positive

AS ghi `AT1.status=REVOKED` vì token bị lộ. Một RS đang cache verified principal trong 20 giây:

```text
t0:  introspect AT1 -> active=true -> cache principal 20s
t5:  AS revoke AT1
t6:  RS vẫn lấy cached principal -> có thể tạo Authentication
t20: cache TTL hết, introspect AT1 -> active=false -> reject
```

**Tạo Authentication từ cached verified principal không đồng nghĩa trạng thái AS hiện tại vẫn active**. Hệ thống phải định nghĩa **revocation-to-denial SLO**, TTL phù hợp và invalidation khi cần. Khi có DPoP/mTLS, vẫn phải xác minh sender mỗi request; cache principal không thay proof checking.

Với các API quyền cao, có thể chọn cache rất ngắn hoặc introspection trực tiếp mỗi request, đánh đổi latency/AS availability; đó là quyết định vận hành, không phải mặc định cho mọi hệ.

## 27. Quan sát pipeline mà không lộ credential

### 27.1. Metrics hữu ích

| Metric/event | Giá trị chẩn đoán |
|---|---|
| `introspection_requests_total` | Bao nhiêu request thực sự gọi AS |
| `introspection_latency_p95_p99` | Điểm nghẽn tạo Authentication |
| `introspection_active_false_total` | Token bị AS đánh giá inactive |
| `introspection_transport_error_total` | Lỗi timeout/TLS/5xx |
| `introspection_caller_unauthorized_total` | Credential RS bị AS từ chối |
| `authentication_success_total` | Provider tạo Authentication thành công |
| `authentication_failure_total` | Filter/provider từ chối credential |
| `authorization_scope_denied_total` | Authentication đạt nhưng scope không đủ |
| `authorization_audience_denied_total` | Token active nhưng sai resource |
| `authorization_object_denied_total` | Caller đúng scope nhưng không có quyền object |
| `positive_cache_hit_total` | Chỉ khi RS có caching custom |
| `revocation_to_denial_seconds` | Độ trễ chặn token revoked trên RS thật |
| `sender_proof_failure_total` | DPoP/mTLS verification failure khi áp dụng |

### 27.2. Không log đối tượng Authentication nguyên vẹn

Không an toàn:

```java
log.info("authentication={}", authentication);
log.info("principal={}", authentication.getPrincipal());
log.info("credentials={}", authentication.getCredentials());
```

Các lệnh trên có thể làm lộ raw AT hoặc metadata định danh tùy implementation/formatter. Tốt hơn:

```java
log.info(
    "event=AUTHORIZATION_DECISION code={} route={} requestId={}",
    safeDecisionCode,
    approvedRouteTemplate,
    verifiedRequestId
);
```

`safeDecisionCode`, `approvedRouteTemplate` và `verifiedRequestId` là các giá trị **đã được ứng dụng kiểm soát**; không dùng raw input không sanitize để điền vào log.

Nếu cần correlate token qua nhiều request, dùng HMAC fingerprint nội bộ có quản lý key và retention, **không log raw token** hoặc dùng fingerprint như bearer credential mới.

## 28. Chẩn đoán các lỗi thường gặp

| Triệu chứng | Điểm cần kiểm tra |
|---|---|
| `OpaqueTokenIntrospector` bean không chạy | Filter chain chưa bật `opaqueToken(...)` hoặc DSL dùng introspector khác |
| Dựng custom bean xong tất cả AT đều được chấp nhận | Custom introspector không delegate AS, trả principal vô điều kiện |
| `Authentication` null ở controller | Request chưa đi qua authenticated filter hoặc SecurityContext không được propagate |
| `Authentication` là `BearerTokenAuthenticationToken` chưa xác thực | Đang đọc token request thay vì authentication result |
| Principal name null/không như mong muốn | AS thiếu `sub` hoặc identity mapping chưa định nghĩa |
| `SCOPE_orders:read` không xuất hiện | AS scope field khác contract, converter map sai hoặc principal bị thay |
| `ROLE_USER` có nhưng scope check 403 | `ROLE_` không thay `SCOPE_` |
| AS `active:true` nhưng route vẫn 403 | Scope hoặc quyền object/method security không đạt |
| Token Payments đi được vào Orders | Thiếu audience guard hoặc guard không được nối vào filter chain |
| AS introspection HTTP 401 | Client ID/secret của RS hoặc introspection caller policy sai |
| AS timeout mà API trả 401 | Error translation có thể gộp outage; cần test/fix security-layer handling |
| Access token được revoke nhưng vẫn đi qua | Positive cache, replica lag hoặc token vẫn active theo AS |
| Dùng `JwtDecoder` khi token opaque | Nhầm validation mode, cần introspection contract |
| `@PreAuthorize` không được áp dụng | Chưa bật method security hoặc gọi self-invocation |
| Spring Security 7 factor policy lỗi sau thay converter | Custom converter không giữ marker/authority theo factor contract |
| Reactive handler không có Authentication | Dùng ThreadLocal Servlet thay Reactor context hoặc chạy nhầm stack |
| Custom introspector compile lỗi | Dùng builder API phiên bản mới trên Spring Security cũ; kiểm tra BOM |

### 28.1. Cách kiểm tra thứ tự khi API không hoạt động

```text
1. Request có đúng một Bearer Authorization header?
2. Route có match đúng SecurityFilterChain?
3. Opaque mode có được bật không?
4. OpaqueTokenIntrospector đang dùng bean nào?
5. AS introspection endpoint có nhận request đúng URI/credential?
6. AS trả active=true hay lỗi/inactive?
7. Audience guard có chạy và field có đúng contract?
8. Principal name/attributes/authorities sau introspect ra sao?
9. Provider có tạo BearerTokenAuthentication không?
10. Filter có đưa nó vào SecurityContext không?
11. Endpoint/method scope policy có đạt không?
12. Object/tenant permission có đạt không?
```

**Không bật full HTTP wire logging chứa `Authorization` hoặc `token=...` để debug production**. Dùng fake token tại test environment và event code/request ID an toàn.

## 29. Ma trận kiểm thử đầy đủ: từ raw token đến Authentication và authorization

Mọi ca kiểm thử cần định nghĩa rõ **đang thử introspector, provider, filter chain hay business policy**. Một test Authentication thành công không tự chứng minh mọi quyền nghiệp vụ đều đúng.

| Ca kiểm thử | Điều kiện | Kỳ vọng |
|---|---|---|
| Không có Bearer token | GET route được bảo vệ, không Authorization | 401/challenge phù hợp |
| Authorization malformed | Sai scheme/định dạng nhập nhằng | Từ chối, không tạo Authentication |
| Header trùng | Hai Authorization credentials | Từ chối an toàn theo Bearer resolver policy |
| Opaque AT hợp lệ | AS trả `active:true` | `OpaqueTokenIntrospector` trả principal |
| Opaque AT không hợp lệ | AS trả `active:false` | Không trả principal; request bị từ chối |
| AT hết hạn | AS trả inactive hoặc `exp` policy bác bỏ | Không tạo Authentication được dùng |
| AT bị revoke | Token state revoked tại AS | Introspection inactive; RS chặn trong SLO |
| Grant bị revoke | AS không còn công nhận grant | `active:false` theo AS policy |
| Client bị disabled | AS áp client policy vào token state | Không cho token cũ tiếp tục được cấp quyền khi policy yêu cầu |
| Scope một giá trị | `scope=orders:read` | Có `SCOPE_orders:read` |
| Scope nhiều giá trị | `scope=orders:read orders:write` | Có cả hai authorities |
| Scope rỗng | Token active, scope không đủ | Authentication có thể có nhưng authorization scope thất bại |
| Scope exact match | `orders:read-all` vs `orders:read` | Không cho qua nếu chỉ match prefix/substr |
| Role-prefix confusion | `ROLE_orders:read` thay `SCOPE_orders:read` | Scope rule không tự chấp nhận |
| Sai audience | `aud=payments-api` gọi Orders | Decorator từ chối |
| Audience dạng collection | `aud` có hoặc không có `orders-api` | So sánh membership chính xác |
| Thiếu audience | Contract Orders bắt buộc `aud` | Fail closed |
| Đúng `client_id`, sai audience | Token active của client quen thuộc | Không thay aud bằng client ID |
| `sub` user | User token có subject | `Authentication#getName` theo contract |
| Không có `sub` | Service token client_credentials | Không tự gán user identity thiếu căn cứ |
| `tenant_id` không khớp object | Scope và aud đều đúng | Domain authorization từ chối |
| Introspector trả principal an toàn | `active:true` verified | Provider tạo `BearerTokenAuthentication` |
| Introspector trả principal giả từ raw input | Không gọi AS | **Security test phải phát hiện cấu hình nguy hiểm** |
| Custom principal name | Mapper dựa trusted metadata | Không nâng quyền hoặc làm trùng issuer/tenant |
| Custom authorities | Alias scope được whitelist | Không cấp authority không có căn cứ |
| Custom converter | Được cài đặt rõ | Kết quả đúng kiểu và factor authorities của version |
| `BearerTokenAuthenticationToken` | Trước provider | Chưa được coi authenticated |
| `BearerTokenAuthentication` | Sau provider thành công | Authentication có principal, authorities, credentials |
| `SecurityContextHolder` | Servlet controller sau filter | Authentication thuộc request hiện tại |
| Async task | Chuyển sang executor khác | Không rò context; propagate qua cơ chế được hỗ trợ nếu cần |
| MockMvc `opaqueToken()` | Test scope rule | Không gọi AS thật; ghi rõ giới hạn |
| HTTP integration stub | AS trả `active:true` | Filter/provider/introspector thực sự được gọi |
| HTTP integration inactive | AS trả `active:false` | 401 khi phù hợp, controller không chạy |
| Introspection 401 | RS credential sai | Lỗi tích hợp, không suy bearer AT revoked |
| Introspection 429 | AS quá tải | Fail closed hoặc bounded retry theo policy |
| Introspection 500/timeout | Không có cache đáng tin còn hạn | Không tạo Authentication; lỗi dịch vụ |
| Malformed JSON | AS response không có boolean `active` | Từ chối, không phát minh metadata |
| Cache positive trước revoke | AS revoke khi cache còn TTL | Đo revocation-to-denial |
| Positive TTL gần `exp` | Token còn 4 giây | TTL không vượt `exp` |
| Cache nhầm resource | Cache Orders dùng cho Payments | Không chấp nhận cross-resource |
| DPoP-bound token thiếu proof | Chỉ raw token đã rò | Không hạ cấp thành Bearer |
| mTLS-bound token sai cert | Introspection active và `cnf` có cert khác | Từ chối sender mismatch |
| Spring Security 7 factor | Có `FACTOR_BEARER` theo framework | Custom converter không làm hỏng factor policy |
| JWT trong opaque mode | Token string có dấu chấm | Xác minh theo introspection contract, không tự chuyển sang JWT decoder |
| ID token nhầm AT | Client gửi OIDC ID token tới API | Từ chối theo token type/audience/profile |
| Không log credentials | Request có fake token sentinel | Không có raw token/RS secret trong log/APM |
| Response riêng tư | Controller đọc principal | Không serialize nguyên attributes hoặc Authentication |
| Startup config | Thiếu AS URI/RS secret | Không âm thầm chọn AS khác hoặc allow all |
| Multiple security chains | Route có nhiều matcher | Chọn đúng chain và provider |

### 29.1. Bộ test cần chạy trên phiên bản Spring đang sử dụng

Các class và API có thay đổi qua các dòng Spring Security. Khi đổi Boot/Security BOM:

1. Chạy unit tests của custom introspector (audience/expiration/authority mapping).
2. Chạy provider test xác nhận `Authentication` type/authorities.
3. Chạy security filter integration test với AS stub.
4. Chạy negative authorization test cho scope và object/tenant.
5. Kiểm tra authentication factors và converter trên Spring Security 7.
6. Kiểm thử timeout, TLS errors và revocation/cache behavior.
7. So sánh error status/`WWW-Authenticate` thực tế, không suy từ mã lỗi ở `@ControllerAdvice`.

## 30. Các nhầm lẫn thường gặp

**“`OpaqueTokenIntrospector` trả `Authentication`.”** Sai. Contract của nó trả `OAuth2AuthenticatedPrincipal`; provider/converter tạo authenticated object.

**“`OAuth2AuthenticatedPrincipal` và `BearerTokenAuthentication` là cùng một class.”** Sai. Một bên đại diện principal/metadata, một bên là kết quả authentication của Spring Security.

**“Cứ gọi `new DefaultOAuth2AuthenticatedPrincipal(...)` là token hợp lệ.”** Sai. Đó là phép tạo Java object; muốn chấp nhận token phải xác minh bằng AS/backing store đáng tin.

**“`BearerTokenAuthenticationToken` là token đã xác thực.”** Sai. Nó là authentication request chứa bearer credential; provider mới trả authenticated result.

**“Có `active:true` thì Spring tự cấp mọi quyền.”** Sai. Scope, audience, object/tenant permission vẫn phải kiểm tra.

**“`client_id` bằng audience.”** Sai. Client được cấp token khác resource mà token được phép dùng.

**“Spring Security luôn kiểm tra `aud` đúng API khi chỉ khai báo `opaquetoken`.”** Không mặc nhiên. Cần policy cụ thể ở custom introspector/authorization.

**“Nếu muốn kiểm tra aud thì phải thay toàn bộ Authentication converter.”** Không. Decorator introspector phù hợp hơn vì có thể từ chối trước khi tạo Authentication.

**“Custom introspector có thể trả principal giả khi AS timeout.”** Không được. Đây là fail-open nguy hiểm.

**“`@AuthenticationPrincipal` tạo user theo mọi request header.”** Sai. Nó chỉ lấy principal từ SecurityContext mà filter/provider đã xác thực.

**“`SCOPE_orders:read` và `ROLE_orders:read` giống nhau.”** Sai. Scope/role là hai mô hình authority khác nhau.

**“`orders:write` tự có `orders:read`.”** Không tự động; muốn hierarchy cần policy rõ ràng.

**“Một client_credentials token chắc chắn có `sub` của user.”** Không. Có thể là machine-to-machine credential; không biến service identity thành user giả.

**“Spring đã đặt Authentication vào SecurityContext nên mọi request sau đều hợp lệ.”** Sai. Authentication thường là ngữ cảnh của request; token validity và revocation có thể thay đổi.

**“`isAuthenticated()` chứng minh token chưa từng bị revoke.”** Không. Nó phản ánh kết quả xác thực của ngữ cảnh hiện tại và cache policy có thể trễ.

**“Cứ cache `BearerTokenAuthentication` vô hạn là tăng hiệu năng.”** Nguy hiểm. Nó có thể chứa credential/PII và stale authorization.

**“Lỗi introspection 401 nghĩa access token user invalid.”** Không nhất thiết; thường là caller RS không được AS xác thực.

**“AS không trả được response thì cứ cho controller chạy.”** Không. Không có validation đáng tin phải fail closed.

**“MockMvc `opaqueToken()` chứng minh cấu hình introspection và client-secret đúng.”** Sai. Nó thường bypass HTTP AS validation.

**“Thay `OpaqueTokenAuthenticationConverter` ở Spring Security 7 không ảnh hưởng yếu tố xác thực.”** Không được giả định; cần bảo toàn/test `FACTOR_BEARER` và factor policy.

**“Token opaque không thể bị lộ thông tin cá nhân.”** Sai. Introspection response và `OAuth2AuthenticatedPrincipal` có thể chứa subject/metadata nhạy cảm.

**“Toàn bộ `Authentication` an toàn để log.”** Sai. Access token raw có thể nằm trong credentials.

**“Đã có `SCOPE_orders:read` thì được đọc mọi đơn hàng.”** Sai. Quyền object và tenant do business layer quyết định.

**“DPoP/mTLS tự kích hoạt khi bật `opaqueToken()`.”** Không mặc nhiên. Sender proof/certificate cần cơ chế enforcement tương ứng.

**“Dùng JWT decoder và opaque introspector như nhau vì đều trả principal.”** Không. Validation source, provider và Authentication type khác nhau.

## 31. Checklist thiết kế và triển khai

1. **Chọn đúng stack/version:** Spring MVC hay WebFlux, Boot 3/Security 6.5 hay Boot 4/Security 7.
2. **Hiểu ranh giới:** introspector xác minh và trả principal; provider/converter tạo Authentication.
3. **Cấu hình Resource Server starter, `opaquetoken.introspection-uri` và RS client credentials** chính xác.
4. **Không hard-code hoặc log introspection secret**, sử dụng secret management/TLS.
5. **Bật `SecurityFilterChain` và `opaqueToken()`** nếu dùng custom security configuration.
6. **Định nghĩa `anyRequest().denyAll()` hoặc rule cuối an toàn** sau các matcher được phê duyệt.
7. **Xác minh AS `active:true`** trước khi bất kỳ principal nào được coi là hợp lệ.
8. **Không tạo trusted principal từ raw token/header không xác minh** trong custom introspector.
9. **Nếu cần audience, dùng trusted decorator** kiểm tra `aud` chính xác; thiếu aud phải fail closed theo contract.
10. **Yêu cầu metadata cần thiết** (`sub`/`client_id`, `exp`, `aud`, `scope`) theo loại token và endpoint.
11. **Ánh xạ scope sang `SCOPE_` authorities** và test quyền thiếu, tránh substring/hierarchy không được duyệt.
12. **Tách service identity và user identity**, không gán user `sub` giả cho client_credentials.
13. **Giữ `OpaqueTokenAuthenticationConverter` mặc định** trừ khi cần custom Authentication type có lý do rõ.
14. **Nếu custom converter, test principal/credentials/authorities/factors**, đặc biệt với Spring Security 7.
15. **Không serialize `BearerTokenAuthentication`/`OAuth2AccessToken` vào log/response**.
16. **Controller chỉ dùng fields cần thiết** từ `OAuth2AuthenticatedPrincipal`.
17. **Áp object/tenant authorization** sau khi scope/audience đạt.
18. **Đánh giá `SecurityContext` qua async/thread/reactive boundary**; propagate an toàn khi thực sự cần.
19. **Phân biệt token inactive, thiếu scope, AS caller 401 và AS outage** trong logic/error metrics.
20. **Fail closed khi introspection không có kết quả tin cậy**, không return principal giả.
21. **Cache introspection có TTL hữu hạn và không vượt `exp`**, ràng buộc issuer/resource/policy.
22. **Có revocation invalidation/SLO**, đo request thực tế bị từ chối sau revoke.
23. **Không hạ cấp sender-constrained token**; DPoP/mTLS yêu cầu proof/cert riêng.
24. **Test `OpaqueTokenAuthenticationProvider` với stub principal**, phân biệt với AS validation test.
25. **Test MockMvc authorization** dùng `opaqueToken()` và ghi rõ nó không introspect HTTP.
26. **Test qua AS stub thật** cho `active=true/false`, audience, scope, timeout và malformed response.
27. **Kiểm tra multi-chain và bean override**, không để filter bypass introspector mong muốn.
28. **Quan sát latency/401/403/AS outage** bằng log/metrics không chứa raw bearer.
29. **Rà soát Boot/Security BOM và package/API khi nâng cấp**; không trộn code của 6.5 và 7.x tùy tiện.
30. **Chứng minh end-to-end:** valid token tạo Authentication đúng, invalid token không tạo Authentication, quyền sai bị từ chối.

## 32. Kết luận

Trong Spring Security, việc **tạo `Authentication` từ opaque access token** gồm nhiều bước có ranh giới rõ ràng: **`BearerTokenAuthenticationFilter` nhận token raw → `OpaqueTokenAuthenticationProvider` dùng `OpaqueTokenIntrospector` xác minh token qua AS/RFC 7662 → `OAuth2AuthenticatedPrincipal` chứa metadata đáng tin → `OpaqueTokenAuthenticationConverter` tạo `BearerTokenAuthentication` → `SecurityContext` lưu kết quả cho authorization**.

**Không trả `OAuth2AuthenticatedPrincipal` trước khi xác minh `active`**, không tạo authenticated object trong controller từ bearer header, và không coi `isAuthenticated=true` là quyền truy cập mọi API. Các chính sách quan trọng như **audience, scope, expiration, tenant/object permission, sender constraint và revocation/cache** phải được gắn đúng lớp. Trong phần lớn dự án, nên **giữ converter mặc định** và mở rộng bằng **custom introspector decorator** đã delegate AS validation nếu cần kiểm tra metadata hoặc map authority. Kết thúc bằng kiểm thử riêng **principal → provider Authentication → SecurityContext → authorization → AS integration**, đặc biệt ở các nhánh từ chối và lỗi hạ tầng.

**Tài liệu tham khảo chính thức:** [Spring Security 6.5 — Servlet Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/6.5/servlet/oauth2/resource-server/opaque-token.html); [Spring Security 7 — Servlet Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/7.0/servlet/oauth2/resource-server/opaque-token.html); [Spring Security — OpaqueTokenIntrospector API](https://docs.spring.io/spring-security/reference/6.5/api/java/org/springframework/security/oauth2/server/resource/introspection/OpaqueTokenIntrospector.html); [Spring Security — OpaqueTokenAuthenticationProvider API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/authentication/OpaqueTokenAuthenticationProvider.html); [Spring Security — OpaqueTokenAuthenticationConverter API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/OpaqueTokenAuthenticationConverter.html); [Spring Security — BearerTokenAuthentication API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/authentication/BearerTokenAuthentication.html); [Spring Security — Reactive Opaque Token](https://docs.spring.io/spring-security/reference/reactive/oauth2/resource-server/opaque-token.html). RFC 6749 (OAuth 2.0 Framework), RFC 6750 (Bearer Token Usage), **RFC 7662 (Token Introspection)**, RFC 7009 (Token Revocation), RFC 8705 (mTLS Certificate-Bound Tokens), RFC 9449 (DPoP), RFC 9700 (OAuth 2.0 Security BCP).
