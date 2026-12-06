# TestSecurityContext trong Spring Security: thiết lập và kiểm thử SecurityContext cho opaque access token

Khi viết test Spring Security, developer cần kiểm soát **ai đang được xác thực**, **Authentication có kiểu nào**, **principal chứa thông tin gì**, **các GrantedAuthority ra sao** và **SecurityContext được tạo/xóa ở thời điểm nào**. Những câu hỏi này đặc biệt quan trọng khi API sử dụng **opaque access token**: sau introspection thành công, Spring Security Resource Server thường tạo `BearerTokenAuthentication` với principal `OAuth2AuthenticatedPrincipal` và authorities như `SCOPE_orders:read`. Một test dùng user/password giả không nhất thiết mô phỏng được kiểu principal này.

Bài **“TestSecurityContext”** thuộc chương **“Testing Spring Security”** của mô-đun `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`. Phạm vi mô-đun là OAuth 2.0 opaque access token, phân biệt với JWT, cách Resource Server xác minh token qua introspection, kiểm tra scope, audience, thời hạn, thu hồi, caching và khả năng chịu lỗi. Bài này hướng dẫn cách **tạo SecurityContext an toàn, có thể tái sử dụng trong kiểm thử**, đồng thời phân biệt **unit/method authorization tests** với **HTTP authentication/integration tests** có introspection thật.

> **Điểm phân biệt tên gọi:** “TestSecurityContext” là **chủ đề về SecurityContext dùng trong test**, không phải một class chuẩn riêng có tên chính xác `TestSecurityContext` trong Spring Security 6.5. Các API thực sự cần nắm là `SecurityContext`, `SecurityContextHolder`, `TestSecurityContextHolder`, `@WithSecurityContext`, `WithSecurityContextFactory` và `WithSecurityContextTestExecutionListener`. Đặc biệt, tạo context giả **không chứng minh** opaque access token đã được AS xác minh.

**Phiên bản minh họa:** Java 17, JUnit Jupiter 5, Spring Boot 3.x và Spring Security 6.5 Servlet stack. Khi dùng Spring Security 7/Boot 4 hoặc WebFlux, hãy tra tài liệu/BOM tương ứng; `ReactiveSecurityContextHolder` và reactive test APIs có cơ chế context riêng. Các token, user IDs, audience và tenants trong bài chỉ là **fixture test**, không dùng credential thực.

## 1. `SecurityContext` lưu thông tin gì?

`SecurityContext` là một interface nhỏ có `getAuthentication()` và `setAuthentication(Authentication)`. `Authentication` diễn tả principal, credentials, authorities và trạng thái authenticated.

```mermaid
flowchart LR
    A[SecurityContextHolder] --> B[SecurityContext]
    B --> C[Authentication]
    C --> D[Principal]
    C --> E[GrantedAuthorities]
    C --> F[Credentials / Details]
    D --> G[OAuth2AuthenticatedPrincipal]
    E --> H[SCOPE_orders:read]
    C --> I[BearerTokenAuthentication]
```

Trong một RS dùng opaque token, luồng production điển hình:

```mermaid
sequenceDiagram
    autonumber
    participant C as HTTP Client
    participant F as BearerTokenAuthenticationFilter
    participant P as OpaqueTokenAuthenticationProvider
    participant A as Authorization Server
    participant H as SecurityContextHolder
    participant S as Protected Service
    C->>F: Authorization: Bearer AT1
    F->>P: Authentication request
    P->>A: Introspection via OpaqueTokenIntrospector
    A-->>P: active=true, scope, aud, exp
    P-->>F: BearerTokenAuthentication
    F->>H: Set authenticated SecurityContext
    F->>S: Execute authorized request
    S->>H: Read current Authentication
```

Trong test, ta có thể **thay phần đầu luồng bằng một SecurityContext giả đã được kiểm soát** để kiểm tra logic authorization. Nhưng khi cần xác minh header Bearer, HTTP introspection, revocation, expiry hoặc lỗi AS, **không thể thay tất cả bằng context giả rồi tuyên bố authentication an toàn**.

### 1.1. Bốn thành phần cần phân biệt

| Khái niệm | Interface/class | Vai trò |
|---|---|---|
| `SecurityContext` | `org.springframework.security.core.context.SecurityContext` | Giữ `Authentication` hiện tại |
| `SecurityContextHolder` | `org.springframework.security.core.context.SecurityContextHolder` | Truy cập context trong luồng thực thi servlet; mặc định dựa ThreadLocal |
| `TestSecurityContextHolder` | `org.springframework.security.test.context.TestSecurityContextHolder` | Quản lý context test và phối hợp MockMvc post-processor |
| `WithSecurityContextTestExecutionListener` | `org.springframework.security.test.context.support.WithSecurityContextTestExecutionListener` | Tạo/xóa context từ các annotations test |

`TestSecurityContextHolder` là **test-only**, thuộc `spring-security-test`. Không import nó vào production runtime hoặc lấy test helper làm authentication provider.

### 1.2. Authentication không đồng nghĩa authorization

`Authentication.isAuthenticated() == true` chỉ cho biết object Authentication được đánh dấu xác thực trong mô hình hiện hành. Một endpoint vẫn phải kiểm tra **scope, audience, tenant, owner, business permission**. Trong test, `authenticated=true` có thể do ta **tự tạo**; không phải một chứng cứ AS đã thấy token và trả `active:true`.

## 2. Sơ đồ các nhóm kiểm thử và vị trí TestSecurityContext

| Mục tiêu | Công cụ thuận tiện | Có gọi AS? |
|---|---|---|
| Unit test domain authorization | `SecurityContextHolder` với context tự tạo | Không |
| Method security `@PreAuthorize` | `@WithMockUser` / custom `@WithSecurityContext` | Không |
| Controller lấy opaque principal | `MockMvc.with(opaqueToken())` | Thường không |
| Kiểm tra context của một MockMvc request | `with(testSecurityContext())` / `with(securityContext(...))` | Không tự gọi AS |
| Kiểm tra bearer extraction + provider/filter | Real HTTP `Authorization: Bearer` + AS HTTP stub | Có request introspection tới stub |
| Kiểm tra AS token lifetime/revocation | AS/token-store contract/integration tests | Có kiểm tra AS thật/test AS |
| Kiểm tra request qua mạng đến server đang chạy | HTTP client + test Bearer | Có nếu server cấu hình introspection |

**Quy tắc:** “Mock context” nghĩa là **test bắt đầu ở trạng thái đã xác thực**. “Introspection integration” nghĩa là **test buộc hệ thống tự xác minh bearer token**. Cả hai cần thiết, nhưng không thay thế nhau.

## 3. Cài dependency `spring-security-test`

Ví dụ Gradle Groovy DSL:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.boot:spring-boot-starter-security'
    implementation 'org.springframework.boot:spring-boot-starter-oauth2-resource-server'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.security:spring-security-test'
}
```

Với Maven:

```xml
<dependency>
  <groupId>org.springframework.security</groupId>
  <artifactId>spring-security-test</artifactId>
  <scope>test</scope>
</dependency>
```

Trong dự án Spring Boot, nên để **BOM quản lý phiên bản** của `spring-security-test` phù hợp Spring Security runtime. Không dùng nhiều major/minor Spring Security khác nhau chỉ để có một test helper mới.

### 3.1. Một test không cần tạo access token thật

Khi test `@PreAuthorize("hasAuthority('SCOPE_orders:read')")`, không nhất thiết tạo OAuth grant, token store, AS test server. Một **fake verified principal** có đúng kiểu/authorities đủ chứng minh biểu thức authorization của service. Ngược lại, test hết hạn/revoked token phải đi qua **AS/real introspection path** hoặc validator được test độc lập.

## 4. Vòng đời `SecurityContext` trong test

`WithSecurityContextTestExecutionListener` đọc `@WithMockUser`/`@WithUserDetails`/custom `@WithSecurityContext` trên test method hoặc class:

```mermaid
sequenceDiagram
    autonumber
    participant J as JUnit Test Lifecycle
    participant L as WithSecurityContextTestExecutionListener
    participant T as TestSecurityContextHolder
    participant H as SecurityContextHolder
    J->>L: beforeTestMethod
    L->>T: Set context from annotation factory
    T->>H: Set same context
    J->>J: @BeforeEach and test method
    J->>L: afterTestMethod
    L->>T: clearContext
    T->>H: clearContext
```

Mặc định, listener tạo context tại `beforeTestMethod`, tức là **trước JUnit `@BeforeEach`**. Có thể đổi sang `TEST_EXECUTION` để tạo **sau `@BeforeEach` nhưng trước test method**. Sau test, listener dọn cả test holder lẫn regular holder.

### 4.1. Vì sao cleanup quan trọng?

`SecurityContextHolder` mặc định gắn với thread. JUnit worker threads, executor threads và web filters có thể dùng lại thread; context không được xóa có thể **rò principal giữa các tests**:

```text
Test A: SecurityContext = user with SCOPE_payments:refund
Test B: expected anonymous
Bug: Test A forgot clearContext()
Test B sees an old privileged Authentication
```

Test B có thể PASS sai (false positive) hoặc chỉ FAIL khi CI chạy theo thứ tự khác. **Test isolation** là một bất biến, không phải “làm sạch cho đẹp”.

### 4.2. ThreadLocal không tự đi sang mọi thread

Nếu service chạy `@Async`, `CompletableFuture`, executor hoặc Reactor publisher, context test thread không mặc nhiên có ở execution thread khác. **Đừng dùng test chỉ chạy đồng bộ để kết luận async production path có principal**. Khi test concurrency, xác định explicit propagation và cleanup policy.

## 5. `@WithMockUser`: cách ngắn nhất để test quyền cơ bản

```java
import org.junit.jupiter.api.Test;
import org.springframework.security.test.context.support.WithMockUser;

class SimpleAuthorizationExample {

    @Test
    @WithMockUser(username = "alice", roles = "USER")
    void anAuthenticatedUserCanInvokeProtectedMethod() {
        // Test body runs with a mock UsernamePasswordAuthenticationToken.
    }
}
```

Đây là ví dụ cú pháp annotation, **để nó có hiệu lực cần Spring TestContext integration** (`@SpringBootTest`, `@ExtendWith(SpringExtension.class)` với `@ContextConfiguration`, hoặc test slice cấu hình hợp lệ) và Spring Security test listener. Một class JUnit POJO thuần không có Spring TestContext **không tự chạy listener**.

### 5.1. `roles` và `authorities` không giống nhau

```java
@WithMockUser(username = "alice", roles = "ADMIN")
// => authority "ROLE_ADMIN"

@WithMockUser(username = "alice", authorities = "SCOPE_orders:read")
// => authority "SCOPE_orders:read" (không tự thêm ROLE_)
```

Đối với OAuth 2.0 Resource Server, scope thường được map thành `SCOPE_...`. Nếu muốn test `hasAuthority("SCOPE_orders:read")`, dùng `authorities` thay vì `roles`. `roles="orders:read"` sẽ tạo `ROLE_orders:read` và **không đáp ứng** policy scope.

### 5.2. `@WithMockUser` không mô phỏng opaque principal

Theo Spring Security, `@WithMockUser` tạo `UsernamePasswordAuthenticationToken` với `UserDetails` của Spring; nó không tự tạo `BearerTokenAuthentication`, `OAuth2AuthenticatedPrincipal` hoặc token attributes `aud`/`exp`/`tenant_id`. Nếu controller/service cast sang `BearerTokenAuthentication` hoặc lấy OAuth-specific attributes, test sai kiểu có thể PASS giả hoặc ném ClassCastException. Dùng custom `@WithSecurityContext` hoặc `opaqueToken()` phù hợp hơn.

## 6. `@WithAnonymousUser` và test không có Authentication

Hai trường hợp khác nhau:

1. `@WithAnonymousUser` tạo **anonymous Authentication** cho method test.
2. Không có context authentication (`getAuthentication() == null`) là trường hợp chưa có Authentication được set ở test thread.

Trong servlet HTTP filter chain, `AnonymousAuthenticationFilter` có thể tạo anonymous token cho request. Do đó **đừng kỳ vọng `getAuthentication() == null` bên trong controller với anonymous request**, trừ khi filter chain được cấu hình khác.

```java
@Test
@WithAnonymousUser
void anonymousCannotAccessProtectedMethod() {
    // Assert AccessDeniedException or the configured method-security
    // exception contract. Do not assert an OAuth introspection call.
}
```

### 6.1. Kết quả 401 và 403 cần đúng lớp

Trong HTTP:

- **401** thường ứng với chưa xác thực/invalid bearer credential.
- **403** thường ứng với principal authenticated nhưng thiếu scope/quyền.

Trong **method-security unit test**, framework có thể ném exception (`AuthenticationCredentialsNotFoundException`, `AccessDeniedException`) thay vì trả HTTP status. HTTP status chỉ xuất hiện khi có MVC/filter/error translation. Test cả hai nhưng không trộn expected result.

## 7. `@WithUserDetails`: khi principal là UserDetails thật

`@WithUserDetails` lấy user qua `UserDetailsService` đã đăng ký:

```java
@Test
@WithUserDetails(value = "alice", userDetailsServiceBeanName = "users")
void methodSecuredWithUserDetailsPrincipal() {
    // Principal được load từ bean "users" theo test context.
}
```

Khác `@WithMockUser`, user `alice` **phải tồn tại trong test UserDetailsService**. Công cụ này hữu ích với ứng dụng login truyền thống/custom `UserDetails`, nhưng **không nên dùng thay opaque-token introspection** nếu app thực nhận `BearerTokenAuthentication`. Một opaque RS có thể **không có UserDetailsService** nào; cố thêm bean giả chỉ để test sẽ làm mô hình sai thực tế.

## 8. `TestSecurityContextHolder`: vì sao có riêng một holder cho test?

`org.springframework.security.test.context.TestSecurityContextHolder` có các static methods:

| Method | Tác dụng |
|---|---|
| `getContext()` | Lấy context từ test holder |
| `setContext(SecurityContext)` | Set context cho cả test holder và standard holder |
| `setAuthentication(Authentication)` | Tạo context chứa authentication và set cho cả hai |
| `clearContext()` | Xóa context trong **cả** test holder và standard holder |

Trong MockMvc, security filters có thể **đọc lại context từ SecurityContextRepository/request** rồi xóa `SecurityContextHolder` ở cuối request. Vì vậy **chỉ** `SecurityContextHolder.setContext(...)` ở test thread không bảo đảm request dùng đúng context đó. `TestSecurityContextHolder` cùng `testSecurityContext()` request post-processor là cầu nối được Spring Security test hỗ trợ.

### 8.1. Test thủ công bằng `setAuthentication`

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.test.context.TestSecurityContextHolder;

class TestSecurityContextHolderExample {

    @AfterEach
    void cleanup() {
        TestSecurityContextHolder.clearContext();
    }

    @Test
    void createsAndClearsTestAuthentication() {
        var authentication =
            UsernamePasswordAuthenticationToken.authenticated(
                "alice",
                "TEST_ONLY_NO_REAL_PASSWORD",
                java.util.List.of());

        TestSecurityContextHolder.setAuthentication(authentication);

        assertEquals("alice",
            TestSecurityContextHolder.getContext()
                .getAuthentication().getName());
        assertEquals("alice",
            SecurityContextHolder.getContext()
                .getAuthentication().getName());

        TestSecurityContextHolder.clearContext();
        assertNull(SecurityContextHolder.getContext().getAuthentication());
    }
}
```

**Mục đích:** Kiểm tra test holder lifecycle, **không** kiểm tra user `alice` đã được một authentication provider thật xác minh. Đừng lưu password/token production trong test context.

### 8.2. Vì sao nên tạo context mới?

Không lấy một `SecurityContext` mutable dùng chung qua nhiều tests. Cách an toàn hơn:

```java
SecurityContext context = SecurityContextHolder.createEmptyContext();
context.setAuthentication(testAuthentication);
TestSecurityContextHolder.setContext(context);
```

Làm vậy giúp test có context độc lập; tránh sửa `Authentication` trong một context dùng chung khiến thread/test khác thấy state mới.

## 9. `@WithSecurityContext`: tạo annotation riêng mô phỏng opaque principal

Trong Spring Security Test, `@WithSecurityContext` là **meta-annotation** dùng để định nghĩa annotation kiểm thử mới. Nó trỏ đến `WithSecurityContextFactory<A>`, factory tạo một `SecurityContext` đúng kiểu cho test.

### 9.1. Luồng tạo context khi dùng annotation tùy chỉnh

```mermaid
sequenceDiagram
    autonumber
    participant J as JUnit / Spring Test
    participant L as WithSecurityContextTestExecutionListener
    participant F as WithMockOpaqueTokenFactory
    participant H as TestSecurityContextHolder
    participant S as Secured Service
    J->>L: Find @WithMockOpaqueToken
    L->>F: createSecurityContext(annotation)
    F-->>L: SecurityContext with BearerTokenAuthentication
    L->>H: Set test context
    J->>S: Invoke proxied @PreAuthorize method
    S-->>J: Authorized or AccessDeniedException
    J->>L: afterTestMethod
    L->>H: clear
```

### 9.2. Viết annotation `@WithMockOpaqueToken`

Đặt trong **test source set** (`src/test/java`), không trong production code:

```java
package com.example.orders.testsecurity;

import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import org.springframework.security.test.context.support.WithSecurityContext;

@Target({ElementType.METHOD, ElementType.TYPE})
@Retention(RetentionPolicy.RUNTIME)
@WithSecurityContext(factory = WithMockOpaqueTokenFactory.class)
public @interface WithMockOpaqueToken {
    String subject() default "customer-123";
    String tenant() default "tenant-blue";
    String audience() default "https://api.example.test/orders";
    String[] scopes() default {"orders:read"};
}
```

**Những field trên là fixture input được test sở hữu.** Chúng không chứng minh AS đã cấp token hay membership/grant đã được xác minh. Phân tách annotation này khỏi security/production configuration để không đưa test identities vào runtime.

### 9.3. Factory trả `BearerTokenAuthentication` đúng kiểu

```java
package com.example.orders.testsecurity;

import java.time.Instant;
import java.util.Arrays;
import java.util.List;
import java.util.Map;
import java.util.Set;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.core.context.SecurityContext;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AccessToken;
import org.springframework.security.oauth2.server.resource.authentication.BearerTokenAuthentication;
import org.springframework.security.test.context.support.WithSecurityContextFactory;

public final class WithMockOpaqueTokenFactory
        implements WithSecurityContextFactory<WithMockOpaqueToken> {

    @Override
    public SecurityContext createSecurityContext(
            WithMockOpaqueToken annotation) {

        Set<String> scopes = Set.copyOf(Arrays.asList(annotation.scopes()));
        List<GrantedAuthority> authorities = scopes.stream()
            .map(scope -> (GrantedAuthority)
                new SimpleGrantedAuthority("SCOPE_" + scope))
            .toList();

        var attributes = Map.<String, Object>of(
            "sub", annotation.subject(),
            "tenant_id", annotation.tenant(),
            "aud", List.of(annotation.audience()),
            "scope", String.join(" ", scopes)
        );

        var principal = new DefaultOAuth2AuthenticatedPrincipal(
            annotation.subject(), attributes, authorities);

        var token = new OAuth2AccessToken(
            OAuth2AccessToken.TokenType.BEARER,
            "DUMMY_TEST_ONLY_NOT_AS_ISSUED",
            Instant.parse("2030-01-01T00:00:00Z"),
            Instant.parse("2030-01-01T00:05:00Z"),
            scopes);

        Authentication authentication =
            new BearerTokenAuthentication(principal, token, authorities);

        SecurityContext context = SecurityContextHolder.createEmptyContext();
        context.setAuthentication(authentication);
        return context;
    }
}
```

Với JDK 17, `Stream.toList()` có sẵn. `Set.copyOf` sẽ loại duplicate scopes; **nếu bài test cần phát hiện duplicate/invalid scope thì viết validation test riêng cho mapper production**. Token `DUMMY_TEST_ONLY_NOT_AS_ISSUED` không được AS phát hành và timestamps chỉ phục vụ tạo object. **Không dùng factory để test expiration/`active:false`** vì tạo Authentication thủ công đã bypass AS.

### 9.4. Khác biệt quan trọng với `@WithMockUser`

| Thuộc tính | `@WithMockUser` | `@WithMockOpaqueToken` tùy chỉnh |
|---|---|---|
| `Authentication` class | `UsernamePasswordAuthenticationToken` | `BearerTokenAuthentication` |
| Principal | Spring `User` | `OAuth2AuthenticatedPrincipal` |
| Scopes | Có thể đặt authority thủ công | Map thành `SCOPE_...` |
| `aud` / `tenant_id` attributes | Không mặc định | Có theo fixture |
| AS introspection | Không | Không |
| Mục tiêu | Role-based/method auth chung | Method/domain policy mong opaque principal |

**Tạo đúng kiểu principal giúp test gần với runtime hơn nhưng không làm test thành end-to-end.**

## 10. Kiểm thử method security với `@WithMockOpaqueToken`

Ví dụ một service:

```java
package com.example.orders.service;

import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

@Service
public class OrdersAccessService {

    @PreAuthorize("hasAuthority('SCOPE_orders:read')")
    public String readSummary() {
        return "orders-visible";
    }

    @PreAuthorize("hasAuthority('SCOPE_orders:write')")
    public String submitOrder() {
        return "order-created";
    }
}
```

Test dùng Spring TestContext và **service bean proxy**:

```java
package com.example.orders.security;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import com.example.orders.service.OrdersAccessService;
import com.example.orders.testsecurity.WithMockOpaqueToken;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.access.AccessDeniedException;

@SpringBootTest
class OrdersMethodSecurityTest {

    @Autowired OrdersAccessService orders;

    @Test
    @WithMockOpaqueToken(scopes = {"orders:read"})
    void readerCanRead() {
        assertEquals("orders-visible", orders.readSummary());
    }

    @Test
    @WithMockOpaqueToken(scopes = {"orders:read"})
    void readerCannotWrite() {
        assertThrows(AccessDeniedException.class, orders::submitOrder);
    }

    @Test
    @WithMockOpaqueToken(scopes = {"orders:write"})
    void writerCanSubmit() {
        assertEquals("order-created", orders.submitOrder());
    }
}
```

**Điều kiện để ví dụ chạy:** Ứng dụng bật `@EnableMethodSecurity` (hoặc equivalent configuration), quét `OrdersAccessService` và Spring TestContext đã kích hoạt Spring Security test listeners. Nếu gọi `new OrdersAccessService().submitOrder()` trực tiếp thay vì injected proxied bean, `@PreAuthorize` có thể **không được áp dụng**; test PASS như vậy là **false positive nguy hiểm**.

### 10.1. Không kiểm thử “đúng scope” mà bỏ wrong audience

Service ở trên chỉ xét `SCOPE_orders:read/write`. Nếu production có audience/tenant guard trong introspection và controller, nó **không tự chạy** trong method security test trên. Cần test riêng:

- `aud=payments`, `scope=orders:read` → RS reject bằng audience guard.
- `tenant=red` nhưng requested tenant=blue → domain authorization reject.
- `sub` đúng nhưng không sở hữu order → object access deny.

`@WithMockOpaqueToken` là công cụ cho **các tầng policy được gọi trong test**, không bảo đảm những tầng khác tự xuất hiện.

## 11. Lifecycle `setupBefore`: trước `@BeforeEach` hay trước test method?

Annotation `@WithMockUser` và `@WithSecurityContext` hỗ trợ `setupBefore`:

```java
import org.springframework.security.test.context.support.TestExecutionEvent;
import org.springframework.security.test.context.support.WithMockUser;

@Test
@WithMockUser(
    username = "alice",
    setupBefore = TestExecutionEvent.TEST_EXECUTION)
void userContextAppearsAfterBeforeEach() {
    // Context được setup sau @BeforeEach, trước test method.
}
```

| Chế độ | Thời điểm tạo context | Hữu ích khi |
|---|---|---|
| `TEST_METHOD` (mặc định) | Listener `beforeTestMethod`, trước `@BeforeEach` | Setup method cũng cần test principal |
| `TEST_EXECUTION` | Listener `beforeTestExecution`, sau `@BeforeEach` | Muốn setup chạy anonymous/không có annotation context |

### 11.1. Custom annotation chuyển tiếp `setupBefore`

Nếu cần chọn thời điểm trên `@WithMockOpaqueToken`, có thể bổ sung attribute và dùng alias mapping theo Spring:

```java
import org.springframework.core.annotation.AliasFor;
import org.springframework.security.test.context.support.TestExecutionEvent;
import org.springframework.security.test.context.support.WithSecurityContext;

// Inside @WithMockOpaqueToken annotation:
@AliasFor(annotation = WithSecurityContext.class,
          attribute = "setupBefore")
TestExecutionEvent setupBefore() default TestExecutionEvent.TEST_METHOD;
```

Đoạn trên là **phần bổ sung vào annotation ở mục 9**, không phải khai báo method độc lập ở top-level Java class. Với test chỉ cần default lifecycle, **không cần alias**.

### 11.2. Test context setup không đồng nghĩa setup AS

`TEST_EXECUTION` chỉ thay lúc test listener gắn principal vào `SecurityContextHolder`. Nó **không thay** AS token lifetime, không gọi introspection, và không làm Spring Security filter tự kiểm tra `exp`.

## 12. JUnit 5 và việc dọn context giữa tests

Khi dùng annotation Spring Security Test đúng cách, `WithSecurityContextTestExecutionListener` sẽ clear sau mỗi method. Với code tự gọi `TestSecurityContextHolder.setContext(...)` hoặc `SecurityContextHolder.setContext(...)`, nên có cleanup explicit:

```java
@AfterEach
void clearTestSecurityState() {
    TestSecurityContextHolder.clearContext();
    // Nếu test code dùng custom thread-local tenant context,
    // phải clear context riêng đó nữa.
}
```

**Không dùng `SecurityContextHolder.setStrategyName(MODE_INHERITABLETHREADLOCAL)` để “fix” test concurrency mà không review**: chiến lược này có thể ảnh hưởng các test khác và không phải giải pháp chung cho thread pools/reactive flows.

### 12.1. Tránh dùng global/static context fixture chung

Sai:

```java
static final SecurityContext SHARED_CONTEXT =
    SecurityContextHolder.createEmptyContext();

// Mỗi test mutate SHARED_CONTEXT.setAuthentication(...).
```

Đúng: mỗi test/factory tạo **new empty SecurityContext** và một Authentication mới. Không reuse mutable SecurityContext giữa class-level fixtures có test chạy song song.

### 12.2. @BeforeEach đọc context có thể không như bạn nghĩ

Nếu method có `@WithMockUser(setupBefore=TEST_EXECUTION)`, `@BeforeEach` chạy **trước khi annotation context được gắn**. Test nên assert đúng lifecycle đang dùng, không phụ thuộc thứ tự tình cờ hoặc class-level annotation bị method-level override.

## 13. `TestSecurityContextHolder` và một MockMvc request

Khi test controller với `MockMvc`, context trong **test thread** không luôn tương đương context trong **request processing**. `SecurityMockMvcRequestPostProcessors.testSecurityContext()` dùng `TestSecurityContextHolder` để đưa context test vào request.

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.testSecurityContext;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

// Trong test đã có @WithMockOpaqueToken và @Autowired MockMvc:
mvc.perform(get("/api/orders/me").with(testSecurityContext()))
   .andExpect(status().isOk());
```

**Bắt buộc** tích hợp Spring Security test với MockMvc. Với cấu hình thủ công:

```java
import static org.springframework.security.test.web.servlet.setup.SecurityMockMvcConfigurers.springSecurity;

MockMvc mvc = MockMvcBuilders.webAppContextSetup(webApplicationContext)
    .apply(springSecurity())
    .build();
```

Với Spring Boot `@SpringBootTest @AutoConfigureMockMvc`, MockMvc thường đã được cấu hình cùng filter chain; hãy kiểm tra setup thực tế. Nếu dùng `MockMvcBuilders.standaloneSetup(...)`, filter/security integration **không tự xuất hiện**.

### 13.1. Vì sao chỉ `SecurityContextHolder.setContext(...)` chưa đủ?

Trong web filter chain, context có thể được khởi tạo lại từ `SecurityContextRepository`; sau request, filter có thể clear holder. `TestSecurityContextHolder` giữ context test qua nhiều MockMvc requests khi được dùng đúng post-processor, còn `SecurityContextHolder` có thể đã bị request filter dọn sạch.

### 13.2. Hai requests cùng một annotation

```java
@Test
@WithMockOpaqueToken(scopes = {"orders:read"})
void twoRequestsCanUseTheConfiguredTestIdentity() throws Exception {
    mvc.perform(get("/api/orders/me").with(testSecurityContext()))
       .andExpect(status().isOk());

    mvc.perform(get("/api/orders/me").with(testSecurityContext()))
       .andExpect(status().isOk());
}
```

**Giả định:** Controller `/api/orders/me` tồn tại và trả 200 cho principal fixture. Test dùng **preauthenticated context giả** cho hai request; nó không chứng minh bearer extraction, introspection caching, refresh token hoặc stateless session behavior.

## 14. `with(securityContext(...))` cho context riêng theo request

Nếu cần hai requests chạy với identities khác nhau trong cùng test, có thể truyền context explicit:

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.securityContext;

SecurityContext alice = SecurityContextHolder.createEmptyContext();
alice.setAuthentication(aliceAuthentication);

SecurityContext bob = SecurityContextHolder.createEmptyContext();
bob.setAuthentication(bobAuthentication);

mvc.perform(get("/api/orders/me").with(securityContext(alice)))
   .andExpect(status().isOk());

mvc.perform(get("/api/orders/me").with(securityContext(bob)))
   .andExpect(status().isOk());
```

**`aliceAuthentication` và `bobAuthentication` phải được tạo từ test-only fixtures** và có kiểu/authorities phù hợp với controller. Đặt context theo request tốt hơn thay đổi một ThreadLocal global liên tục rồi đoán filter sẽ dùng user nào.

### 14.1. `authentication(authentication)` đơn giản hơn khi chỉ cần Authentication

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.authentication;

mvc.perform(get("/api/orders/me")
    .with(authentication(testBearerAuthentication)));
```

`authentication(...)` giúp test dùng Authentication object explicit mà không phải tự tạo SecurityContext. Nhưng cũng là **bypass real authentication**, nên chỉ dùng cho authorization tests.

### 14.2. Không lẫn `with(user(...))` và opaque token

`with(user("alice"))` mô phỏng một `UsernamePasswordAuthenticationToken`, còn `with(opaqueToken())` mô phỏng `BearerTokenAuthentication`. Nếu controller lấy `@AuthenticationPrincipal OAuth2AuthenticatedPrincipal` hoặc `BearerTokenAuthentication`, dùng loại thứ hai hoặc custom `securityContext(...)` đúng runtime type.

## 15. `with(opaqueToken())`: lựa chọn ngắn gọn cho controller tests

Spring Security có `SecurityMockMvcRequestPostProcessors.opaqueToken()`:

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.opaqueToken;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;
import org.springframework.security.core.authority.SimpleGrantedAuthority;

mvc.perform(get("/api/orders/123").with(
        opaqueToken()
            .authorities(
                new SimpleGrantedAuthority("SCOPE_orders:read"))
            .attributes(attrs -> {
                attrs.put("sub", "customer-123");
                attrs.put("aud",
                    java.util.List.of("https://api.example.test/orders"));
                attrs.put("tenant_id", "tenant-blue");
            })))
   .andExpect(status().isOk());
```

Với controller lấy `BearerTokenAuthentication` hoặc `@AuthenticationPrincipal OAuth2AuthenticatedPrincipal`, request processor này mô phỏng đúng **hình dạng Authentication** hơn `@WithMockUser`. Controller phải tồn tại và tenant/object policy test fixture phải cho phép.

### 15.1. Điều gì được kiểm thử?

- Controller/method security đọc đúng OAuth principal.
- `SCOPE_orders:read` được route policy chấp nhận.
- `aud`/`tenant_id`/`sub` được business code sử dụng đúng **nếu chính logic đó được gọi trong request**.
- DTO không vô tình expose toàn bộ `principal.getAttributes()`.

### 15.2. Điều gì **không** được kiểm thử?

- Token giả có tồn tại trong AS token store hay không.
- AS trả `active:true` hay `active:false`.
- HTTP introspection, TLS, Basic/client credentials.
- Token hết hạn/revoked, audience filtering **nằm trong custom introspector**.
- Positive cache TTL, invalidation, AS outages.

Đây là lý do cần **cặp tests**: một nhóm `opaqueToken()` cho authorization, một nhóm **Bearer header thật + stub AS** cho authentication.

## 16. `opaqueToken().principal(...)` khi principal có hình dạng riêng

Nếu app sử dụng `user_name` làm principal name thay `sub`:

```java
import java.util.Map;
import java.util.List;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.core.authority.SimpleGrantedAuthority;

var authorities = List.of(
    new SimpleGrantedAuthority("SCOPE_orders:read"));

var principal = new DefaultOAuth2AuthenticatedPrincipal(
    "orders-operator",
    Map.<String, Object>of(
        "user_name", "orders-operator",
        "aud", List.of("https://api.example.test/orders")),
    authorities);

mvc.perform(get("/api/orders/me")
    .with(opaqueToken().principal(principal)))
    .andExpect(status().isOk());
```

Nhớ rằng `principal(...)` và `authorities(...)` có thể ảnh hưởng nhau theo thứ tự cấu hình post-processor; để chắc chắn test custom principal và expected authorities, **assert trên Authentication trong request** và kiểm tra source API version. Không dùng principal giả có quyền rộng hơn dữ liệu AS thực tế.

## 17. Kiểm thử tenant-aware method security bằng verified-claim fixture

Giả sử API nhận token opaque có extension claim `tenant_id=tenant-blue` sau khi introspection. Method policy cần chắc rằng caller có `SCOPE_orders:read` **và** request đang nhắm tenant phù hợp:

```java
package com.example.orders.security;

import org.springframework.security.core.Authentication;
import org.springframework.security.oauth2.server.resource.authentication.BearerTokenAuthentication;
import org.springframework.stereotype.Component;

@Component("tenantOrderPolicy")
public class TenantOrderPolicy {

    public boolean canRead(Authentication authentication,
                           String requestedTenantId) {
        if (!(authentication instanceof BearerTokenAuthentication bearer)
                || !authentication.isAuthenticated()) {
            return false;
        }

        boolean hasReadScope = authentication.getAuthorities().stream()
            .anyMatch(authority ->
                authority.getAuthority().equals("SCOPE_orders:read"));

        Object verifiedTenant = bearer.getTokenAttributes().get("tenant_id");
        return hasReadScope
            && requestedTenantId != null
            && requestedTenantId.equals(verifiedTenant);
    }
}
```

Một service được bảo vệ:

```java
@Service
public class TenantOrdersService {

    @PreAuthorize("@tenantOrderPolicy.canRead(authentication, #tenantId)")
    public String listOrders(String tenantId) {
        return "only-" + tenantId;
    }
}
```

Và test:

```java
@SpringBootTest
class TenantOrdersMethodSecurityTest {

    @Autowired TenantOrdersService service;

    @Test
    @WithMockOpaqueToken(
        tenant = "tenant-blue",
        scopes = {"orders:read"})
    void blueTokenCanSelectBlue() {
        assertEquals("only-tenant-blue",
            service.listOrders("tenant-blue"));
    }

    @Test
    @WithMockOpaqueToken(
        tenant = "tenant-blue",
        scopes = {"orders:read"})
    void blueTokenCannotSelectRed() {
        assertThrows(AccessDeniedException.class,
            () -> service.listOrders("tenant-red"));
    }
}
```

Trong ví dụ, imports tương ứng gồm JUnit assertions/Test, Spring `@Autowired`, `@Service`, `@PreAuthorize` và `@SpringBootTest` cùng custom annotation. **Điều kiện:** Method security phải được kích hoạt trong test ApplicationContext, và các service được gọi qua Spring AOP proxy.

### 17.1. Thực tế còn cần kiểm soát object-level authorization

Tenant match chỉ là lớp đầu. Order `123` có thể thuộc tenant Blue nhưng subject `customer-123` không phải owner. Production còn cần query/policy xác minh `orderId + tenantId + owner/ACL`. Trong test, giả principal có `tenant_id=blue` **không tự bảo đảm** database query đã lọc tenant.

### 17.2. Test không được tự coi claim do factory tạo là verified

`WithMockOpaqueTokenFactory` đặt `tenant_id` vào principal mà **không qua AS**. Test domain policy giả định upstream verification đúng; HTTP integration test phải chứng minh production introspector **chỉ cấp principal từ AS `active:true` với đúng audience/tenant/expiry**.

## 18. Kiểm thử Authentication type và principal attributes

Một test có thể thỏa `hasAuthority(...)` nhưng vẫn sai runtime type, ví dụ dùng `@WithMockUser(authorities="SCOPE_orders:read")`. Nếu production service lấy `BearerTokenAuthentication`, cần assert class:

```java
@Test
@WithMockOpaqueToken
void testContextHasBearerTokenAuthentication() {
    var authentication = SecurityContextHolder.getContext()
        .getAuthentication();

    assertInstanceOf(BearerTokenAuthentication.class, authentication);
    var bearer = (BearerTokenAuthentication) authentication;

    assertEquals("customer-123",
        bearer.getTokenAttributes().get("sub"));
    assertEquals("tenant-blue",
        bearer.getTokenAttributes().get("tenant_id"));
    assertTrue(bearer.getAuthorities().stream()
        .anyMatch(a -> a.getAuthority().equals("SCOPE_orders:read")));
}
```

Đoạn code đặt trong class test dùng Spring TestContext listener; imports JUnit, `SecurityContextHolder`, `BearerTokenAuthentication` và annotation fixture tương ứng.

### 18.1. `Authentication.getName()` không thay claim mapping

Một số AS trả `sub`, một số có profile trả `user_name` và Spring principal name được tùy biến. Nếu service cần issuer-qualified identity/tenant, phải kiểm thử **contract attributes và principal name**; không suy rằng `authentication.getName()` luôn bằng raw `sub`.

### 18.2. Không nhét raw production bearer token vào fixture

`BearerTokenAuthentication` có thể giữ một `OAuth2AccessToken` trong `getCredentials()`. Nếu test chứa real bearer AT, các assertion failure logs, `toString()` hoặc reporter có thể vô tình lộ credential. Sử dụng string giả như `DUMMY_TEST_ONLY_NOT_AS_ISSUED` và không snapshot nguyên Authentication.

## 19. Test quyền âm: “thiếu scope” phải bị từ chối

Chỉ test happy path rất dễ tạo false confidence. Với Orders:

| Test context | Operation | Kỳ vọng |
|---|---|---|
| `SCOPE_orders:read` | GET Orders | Được phép nếu object policy qua |
| `SCOPE_orders:read` | POST Orders | Từ chối |
| `SCOPE_orders:write` | POST Orders | Có thể được phép nếu policy cho |
| `SCOPE_payments:read` | GET Orders | Từ chối |
| Không authorities | GET Orders | Từ chối |
| `ROLE_ADMIN` nhưng không `SCOPE_orders:read` | GET Orders | Từ chối nếu scope required |
| `SCOPE_orders:read`, tenant Red cho object Blue | GET Blue Orders | Từ chối |
| `SCOPE_orders:read`, audience Payments | Orders API | Từ chối **khi audience guard thực sự được gọi** |
| `active:false` | Any protected route | Từ chối ở **real introspector/filter test**, không phải factory |

### 19.1. Test `roles` không thay `authorities`

`@WithMockUser(roles="ADMIN")` có `ROLE_ADMIN`. Nếu method policy dùng `hasAuthority("SCOPE_orders:write")`, test này **phải bị từ chối**. Nếu pass, kiểm tra method security có bị tắt, bean có được proxy không, hoặc route có rule `permitAll` khác.

### 19.2. Tránh đặt `anyRequest().permitAll()` để làm test pass

Lỗi thường gặp là test không nạp được SecurityFilterChain, developer sửa thành `anyRequest().permitAll()` để controller trả 200. Khi đó tests không kiểm tra gì về bảo mật. Phải import cấu hình an ninh thực hoặc một cấu hình test **tương đương về rule**, và có assertions cho negative cases.

## 20. TestSecurityContext và Spring MVC authorization

Một bộ `MockMvc` tests nên có **ít nhất hai nhóm**:

1. **Request với context giả:** dùng `opaqueToken()`/`testSecurityContext()` để test route scope, controller attributes và domain policy.
2. **Request không được tiêm context:** dùng header `Authorization: Bearer AT_TEST_*` và AS HTTP stub để kiểm tra Bearer filter, provider, introspection, error mapping.

```mermaid
flowchart LR
    T[Test Client]
    T -->|with opaqueToken test post-processor| M[Preauthenticated MockMvc Request]
    M --> A[Authorization and Controller]
    T -->|Authorization Bearer header| F[Real Bearer Filter]
    F --> I[Real Introspector HTTP client]
    I --> AS[Mock AS /introspect]
    AS --> V[Verified or rejected principal]
    V --> A
```

### 20.1. Không kết hợp cùng lúc context giả và header bearer để test AS

Sai về mục tiêu kiểm thử:

```java
mvc.perform(get("/api/orders/123")
    .header("Authorization", "Bearer AT_TEST_EXPIRED")
    .with(opaqueToken().authorities(
        new SimpleGrantedAuthority("SCOPE_orders:read"))))
    .andExpect(status().isOk());
```

Test như vậy có thể PASS nhờ **context giả** chứ không nhờ expired token được AS chấp nhận. Nếu muốn kiểm tra token hết hạn, **bỏ `with(opaqueToken())`**, bảo đảm request có Bearer header thật và xác minh stub AS nhận `POST /introspect`.

### 20.2. Nhận biết filter chain chưa chạy

Dấu hiệu:

- Request không Bearer vẫn vào controller của route protected.
- `@WithMockUser` test PASS dù SecurityFilterChain chưa được attach.
- 403/401 không có `WWW-Authenticate` như contract.
- Stub AS không nhận request nào dù test gửi Bearer AT.

Kiểm tra `@AutoConfigureMockMvc(addFilters = true)`/Spring Security MockMvc configuration, matcher paths và việc app nạp đúng `SecurityFilterChain`. Không tin một status 200 đơn lẻ để suy filter đã hoạt động.

## 21. HTTP introspection integration: Request mang Bearer thật

Một cách phân tầng là **fake AS ở HTTP boundary** bằng WireMock/MockWebServer, còn giữ **Spring Security provider/filter** thật:

```mermaid
sequenceDiagram
    autonumber
    participant T as HTTP/MockMvc Test
    participant F as BearerTokenAuthenticationFilter
    participant I as SpringOpaqueTokenIntrospector
    participant A as Stub Authorization Server
    participant C as Controller
    T->>F: GET /orders + Bearer AT_TEST_VALID
    F->>I: introspect(AT_TEST_VALID)
    I->>A: POST /introspect + RS client credential
    A-->>I: HTTP 200 active=true, aud=orders, scope=orders:read
    I-->>F: OAuth2AuthenticatedPrincipal
    F->>C: BearerTokenAuthentication in SecurityContext
    C-->>T: Authorized response
```

Ngược lại với expired/revoked AT:

```mermaid
sequenceDiagram
    participant T as Test HTTP Client
    participant F as Real Security Filter
    participant I as Introspection Client
    participant A as Stub Authorization Server
    participant C as Protected Controller
    T->>F: Bearer AT_TEST_INACTIVE
    F->>I: introspect
    I->>A: POST /introspect
    A-->>I: HTTP 200 {"active":false}
    I--xF: Authentication failure
    F-->>T: 401 invalid_token
    Note over C: Not invoked
```

**Quan trọng:** `TestSecurityContextHolder` không xuất hiện trong đường xác thực này; test đang kiểm tra **production authentication path**.

### 21.1. Kết quả cần assert

- Request mang Bearer được filter trích xuất đúng, không parse raw opaque AT thành JWT.
- Stub AS thấy `POST /introspect` với `token=AT_TEST_VALID`.
- RS caller authentication dùng **credential thử nghiệm riêng của service**, không dùng user token làm client credential.
- `active:true` tạo đúng `BearerTokenAuthentication`/authorities.
- `active:false` không tạo principal và không vào controller.
- Scope/audience/tenant/expiry guards được thực thi nếu production đặt tại introspector/authorization layer.
- Không có token hay introspection client secret trong response/logs.

## 22. Java integration test với `OpaqueTokenIntrospector` được mock: lớp giữa

Nếu chưa cần test HTTP transport, có thể giữ **filter/provider thật** nhưng mock **bean `OpaqueTokenIntrospector`**. Trong Spring Framework 6.2+/Spring Boot tương ứng, sử dụng `@MockitoBean`; phiên bản cũ có `@MockBean` của Spring Boot (đã deprecated trong các phiên bản mới):

```java
package com.example.orders.security;

import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class OrdersBearerFilterTest {

    @Autowired MockMvc mvc;

    @MockitoBean OpaqueTokenIntrospector introspector;

    @Test
    void headerBearerReachesTheIntrospector() throws Exception {
        var attrs = Map.<String, Object>of(
            "sub", "customer-123",
            "scope", "orders:read",
            "aud", List.of("https://api.example.test/orders"));
        var principal = new DefaultOAuth2AuthenticatedPrincipal(
            "customer-123",
            attrs,
            List.of(new SimpleGrantedAuthority("SCOPE_orders:read")));

        when(introspector.introspect("AT_TEST_VALID"))
            .thenReturn(principal);

        mvc.perform(get("/api/orders/123")
                .header("Authorization", "Bearer AT_TEST_VALID"))
            .andExpect(status().isOk());

        verify(introspector).introspect("AT_TEST_VALID");
    }
}
```

**Điều kiện:** Một route `GET /api/orders/123` tồn tại và domain test fixture trả 200. Test này chứng minh **Bearer filter đã chuyển token đến introspector bean và dùng principal**; **không** chứng minh HTTP AS, TLS, Basic credentials, JSON parser, revocation, expiry hoặc token store. Nếu application có custom introspector decorator, `@MockitoBean` thay bean đó có thể **bỏ qua decorator**; dùng HTTP integration hoặc wiring test khác để kiểm chứng guard production.

### 22.1. Lựa chọn level test phù hợp

| Level | Thay thế bằng fake | Vẫn kiểm tra thật |
|---|---|---|
| `@WithMockOpaqueToken` | Toàn bộ authentication | Method authorization |
| `with(opaqueToken())` | Authentication của MockMvc request | Route/controller/domain policy |
| `@MockitoBean OpaqueTokenIntrospector` | Introspection result | Bearer filter/provider wiring |
| HTTP stub AS | AS server/token store | Outbound introspection HTTP client, parser, filter, AS error handling |
| AS test deployment | Không hoặc token store fixture | AS expiration/revocation và RS E2E interaction |

Không có một mức test nào vừa rẻ như unit vừa chứng minh toàn bộ OAuth authentication system. Nên có cả **test cô lập** và **một số integration paths bắt buộc**.

## 23. `@WithSecurityContext` và AS errors: tuyệt đối không đồng nhất

Các lỗi AS phải được kiểm thử bằng **real HTTP/introspection path** hoặc actual introspector:

| AS trả về | Ý nghĩa | Kỳ vọng |
|---|---|---|
| `200 {"active":true}` | Token được xác minh active | Tạo principal rồi kiểm tra aud/scope |
| `200 {"active":false}` | Token inactive / RS caller không được biết | Không tạo Authentication |
| HTTP `401` | RS caller credential lỗi | Fail closed, integration alert |
| HTTP `403` | Caller không đủ quyền introspect | Fail closed |
| HTTP `429` | Rate limit AS/caller | Không giả định token valid/expired |
| HTTP `503`/timeout | Dependency failure | Fail closed; không serve stale |
| TLS/JSON lỗi | Không có trusted response | Fail closed |

`@WithMockUser`, custom `@WithSecurityContext` hoặc `opaqueToken()` **đặt sẵn Authentication** nên không tự tái hiện những lỗi này. Test dùng `@WithMockOpaqueToken` để mong nhận HTTP 401 vì AS `active:false` là **sai tầng**.

### 23.1. Outward API status không mặc định giống AS status

AS HTTP 401 (RS caller credential sai) **không nhất thiết** biến thành API HTTP 401 invalid token; AS 429 không tự buộc RS trả API 429. Spring Security error translation phụ thuộc filter/provider/entry point theo version/custom code. Nếu API contract cần status cụ thể (ví dụ 503 khi AS unavailable), kiểm tra **HTTP response thực**, không chỉ exception của decorator.

## 24. Tạo SecurityContext thủ công cho unit test thuần Java

Trong unit test không khởi động Spring TestContext, có thể tạo context trực tiếp:

```java
package com.example.orders.security;

import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.List;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.context.SecurityContext;
import org.springframework.security.core.context.SecurityContextHolder;

class PlainJavaSecurityContextTest {

    @AfterEach
    void clearThreadContext() {
        SecurityContextHolder.clearContext();
    }

    @Test
    void aUnitUnderTestCanReadContext() {
        var authentication = UsernamePasswordAuthenticationToken
            .authenticated("alice", "TEST_ONLY", List.of());
        SecurityContext context =
            SecurityContextHolder.createEmptyContext();
        context.setAuthentication(authentication);
        SecurityContextHolder.setContext(context);

        assertEquals("alice",
            SecurityContextHolder.getContext()
                .getAuthentication().getName());
    }
}
```

**Đây là unit test của logic đọc ThreadLocal**, không test `@PreAuthorize` nếu service không được gọi qua Spring proxy. Trong test không bật `WithSecurityContextTestExecutionListener`, phải cleanup `SecurityContextHolder` bằng tay; nếu đồng thời dùng `TestSecurityContextHolder` thì dùng `TestSecurityContextHolder.clearContext()` để dọn cả hai.

### 24.1. Tại sao cần phân biệt authenticated flag?

Một `UsernamePasswordAuthenticationToken` được tạo bằng constructor hai tham số `(principal, credentials)` thường ở trạng thái **unauthenticated**; factory `UsernamePasswordAuthenticationToken.authenticated(...)` với authorities đặt trạng thái authenticated. Trong test, hãy chọn đúng trạng thái cần mô phỏng.

```java
var preAuthentication =
    UsernamePasswordAuthenticationToken.unauthenticated(
        "alice", "TEST_ONLY");

var postAuthentication =
    UsernamePasswordAuthenticationToken.authenticated(
        "alice", "TEST_ONLY", List.of());
```

**Không biến unauthenticated token thành verified principal chỉ bằng một assertion.** Với opaque token production, Authentication phải đến từ provider sau introspection hợp lệ.

## 25. SecurityContext không phải bằng chứng của token's cryptographic/security validity

Với opaque AT, một principal fake có thể chứa:

```json
{
  "sub": "user-123",
  "tenant_id": "tenant-blue",
  "aud": "https://api.example.test/orders",
  "scope": "orders:read",
  "exp": 1
}
```

Trong test `@WithMockOpaqueToken`, `SecurityContext` vẫn có thể được tạo thành authenticated dù `exp=1` hoặc token alias không tồn tại, vì **factory không gọi AS**. Chính vì vậy:

- Test class dùng fake context để xác minh **authorization logic nhận principal đã verified**.
- Test custom introspector riêng để xác minh **AS active/expiry/audience/scope mapping**.
- Test filter chain bằng **real Bearer header + stub AS** để chứng minh principal không được tạo từ expired/revoked AT.
- Test AS token store/evaluator nếu sở hữu AS.

**Không đặt `@WithMockOpaqueToken` lên test có tên “expiredTokenIsRejected” rồi suy rằng expiration enforcement đã được kiểm tra.**

### 25.1. Phân biệt Bearer, DPoP và mTLS-bound token

Tạo `BearerTokenAuthentication` test giả **không xác minh DPoP proof** (`htm`, `htu`, `jti`, `iat`, `ath`, `cnf.jkt`) hoặc mTLS certificate binding `cnf["x5t#S256"]`. Sender-constrained AT phải có **HTTP integration/security filter tests riêng**; đừng xem `getAuthorities()` của fake principal là proof possession.

## 26. Test object-level authorization sau khi đã authenticated

Giả sử `@WithMockOpaqueToken(tenant="tenant-blue")` cho phép vào service nhưng user `customer-123` không sở hữu order `order-red-987`. Controller/method policy có thể bị lừa nếu chỉ kiểm tra tenant string mà không query object.

```text
Principal:
  sub = customer-123
  tenant = tenant-blue
  authority = SCOPE_orders:read

Data:
  order-blue-123: tenant-blue, owner=customer-123
  order-blue-456: tenant-blue, owner=customer-999
  order-red-987:  tenant-red, owner=customer-123
```

| Request object | Kỳ vọng |
|---|---|
| `order-blue-123` | Có thể được đọc nếu business state cho phép |
| `order-blue-456` | Deny nếu owner policy bắt buộc |
| `order-red-987` | Deny dù cùng `sub` |
| Object không tồn tại | 404 theo policy, không leak ID |
| Batch chứa object Blue + Red | Không trả object Red hoặc không thực hiện batch theo contract |

Test dữ liệu **phải assert database/result/side effects**, không chỉ HTTP 200/403. Một endpoint có thể đọc sai row rồi ném exception sau đó; response 403 **không chứng minh không có data leak nội bộ**.

### 26.1. Không dùng fake principal như nguồn membership thực

Nếu production có external membership/permissions service, test business policy có thể mock membership response theo fixture. Nhưng **test cấp phát/revoke membership thực** cần kiểm tra AS/authorization system riêng. SecurityContext đã tạo chỉ biểu diễn **input state** cho policy, không phải dữ liệu gốc đáng tin ở runtime.

## 27. Test annotation trên class và override ở method

`@WithMockUser` hoặc custom annotation có thể đặt ở class để dùng chung cho nhiều tests:

```java
@SpringBootTest
@WithMockUser(username = "reader",
    authorities = "SCOPE_orders:read")
class OrdersServiceAuthorizationTests {

    @Test
    void readsAsDefaultReader() { /* ... */ }

    @Test
    @WithAnonymousUser
    void anonymousIsDenied() { /* ... */ }
}
```

Test listener tìm annotation ở **method trước**, nếu không thấy mới tìm ở class. Vì vậy method-level `@WithAnonymousUser` có thể override class-level identity. Test nên có case không auth và sai scope để tránh **class-level role quá rộng** làm mọi test PASS.

### 27.1. Tránh lớp test có `@WithMockUser(roles="ADMIN")` quá rộng

Nếu cả lớp dùng ADMIN, developer có thể vô tình bỏ qua các case user bình thường không có `SCOPE_orders:write`. Dùng default **least-privilege** hoặc per-method test identities, nhất là đối với API thanh toán/thu hồi/quản lý quyền.

### 27.2. Meta-annotations không phải runtime policy

`@WithMockOpaqueToken` chỉ hoạt động trong test listener. Đừng đưa annotation này vào production endpoint như một cách khai báo “authentication required”; runtime security thuộc `SecurityFilterChain`, provider, introspector, method/domain policies.

## 28. Chạy song song: tránh SecurityContext leak giữa test methods

`TestSecurityContextHolder` và `SecurityContextHolder` chủ yếu liên quan **context của thread hiện tại**. Với JUnit parallel execution, các test có thể chạy trên thread khác nhau và frameworks có thể tái sử dụng threads.

### 28.1. Sai lầm: biến `static` dùng chung để giữ context

```java
static SecurityContext SHARED = SecurityContextHolder.createEmptyContext();

// Test A:
SHARED.setAuthentication(adminAuthentication);

// Test B:
SHARED.setAuthentication(readerAuthentication);
```

Hai test có thể mutate cùng object dù thread holders khác nhau. Giải pháp:

- Mỗi test tạo **new SecurityContext** và **new Authentication**.
- Không giữ mutable principal/attributes Map toàn hệ nếu test có thể sửa.
- Cleanup sau test và sau task async.
- Tránh global `SecurityContextHolder.setStrategyName(...)` trong test parallel.
- Nếu đổi SecurityContextHolder strategy ở test riêng, restore đúng strategy và **không** cho suite parallel ảnh hưởng.

### 28.2. Test không được phụ thuộc thứ tự

Một test “anonymous denied” phải chạy đúng dù test “admin allowed” chạy trước hay sau. Để phát hiện leak, có thể cho suite chạy **đảo thứ tự/randomized order** và thực thi với parallel settings tương ứng, nhưng phải **giữ test isolation**, không chỉ làm các tests pass bằng `@DirtiesContext`.

### 28.3. `@DirtiesContext` không tự dọn ThreadLocal của executor tùy chỉnh

`@DirtiesContext` yêu cầu Spring TestContext thay ApplicationContext cache, **không phải** cách bảo đảm ThreadLocal/tenant context từ một thread pool bất kỳ đã được dọn. Với custom executor/queue, test cần inspect cleanup ở chính thread thực thi.

## 29. Async: SecurityContext không tự đi sang executor thread

Giả sử test method:

```text
test thread: Authentication = customer-123
background executor thread: SecurityContext may be empty
```

Với `SecurityContextHolder` strategy mặc định `MODE_THREADLOCAL`, context **không tự truyền** sang thread mới trong thread pool. Spring Security có các wrappers như `DelegatingSecurityContextRunnable`, `DelegatingSecurityContextExecutor` và `DelegatingSecurityContextAsyncTaskExecutor` giúp truyền/dọn context theo cấu hình; nhưng phải test thật các async boundaries.

### 29.1. Unit test cho default ThreadLocal behavior

```java
@Test
void defaultThreadLocalDoesNotAutomaticallyPropagate() throws Exception {
    var executor = java.util.concurrent.Executors.newSingleThreadExecutor();
    try {
        TestSecurityContextHolder.setAuthentication(
            UsernamePasswordAuthenticationToken.authenticated(
                "alice", "TEST_ONLY", java.util.List.of()));

        var actual = executor.submit(() ->
            SecurityContextHolder.getContext().getAuthentication()).get();

        assertNull(actual);
    } finally {
        executor.shutdownNow();
        TestSecurityContextHolder.clearContext();
    }
}
```

**Điều kiện:** SecurityContextHolder strategy đang là **MODE_THREADLOCAL** (mặc định) và executor thread mới chưa có context. Nếu dự án đã thay strategy hoặc task decorator, expectation có thể khác. Đoạn code là ví dụ test có thể đặt trong class với JUnit imports/test annotation.

### 29.2. Với propagation wrapper, phải test cleanup

```text
Given:
    Test thread has verified fake principal A.
When:
    Executor task is submitted with explicit security context propagation.
Then:
    Inside task, principal A is visible.
And:
    After task completes, worker thread has no leftover principal A
    (or previous context restored according to wrapper contract).
```

**Đừng test chỉ visibility mà bỏ cleanup**: một thread pool tái sử dụng cùng worker cho tenants A/B có thể gây lộ quyền nếu context được giữ.

### 29.3. Async request sau token expiry

Nếu request ingress hợp lệ trước `exp` rồi enqueue background job chạy sau `exp`, không được mặc định dùng serialized user AT cho worker. Domain contract có thể yêu cầu service identity/delegated token, authorization snapshot được audit hoặc reauthorization tại execution. Test business action boundary riêng; fake TestSecurityContext không chứng minh AT còn hạn trong worker.

## 30. Reactor/WebFlux: không dùng Servlet TestSecurityContextHolder thay reactive context

Reactive execution dùng **Reactor Context**, khác ThreadLocal servlet. Với reactive method security, Spring Security docs đề cập `ReactorContextTestExecutionListener` để populate `ReactiveSecurityContextHolder`.

```text
Servlet/JUnit thread:
    SecurityContextHolder
    TestSecurityContextHolder
    MockMvc

Reactive chain:
    ReactiveSecurityContextHolder
    WebTestClient / Reactor Context
    StepVerifier
```

### 30.1. Conceptual reactive test

```java
var authentication =
    UsernamePasswordAuthenticationToken.authenticated(
        "test-user", "TEST_ONLY", java.util.List.of());

StepVerifier.create(
    ReactiveSecurityContextHolder.getContext()
        .map(context -> context.getAuthentication().getName())
        .contextWrite(
            ReactiveSecurityContextHolder.withAuthentication(
                authentication)))
    .expectNext("test-user")
    .verifyComplete();
```

Đoạn trên mô phỏng **một Reactor chain explicit context**; imports từ Reactor Test và Spring Security reactive tương ứng. **Không coi `TestSecurityContextHolder` trong Servlet test thread là nguồn tự truyền principal vào reactive publishers.** Với WebFlux Resource Server opaque token, dùng `ReactiveOpaqueTokenIntrospector`/`WebTestClient` và integration tests riêng.

### 30.2. Reactive test cũng cần negative cases

Test thiếu context, caller thiếu scope, publisher đổi scheduler, cancellation và cleanup. Nếu producer subscribe ngoài chain `contextWrite(...)`, context có thể không nằm ở vị trí bạn nghĩ. Không sửa bằng global mutable singleton để “cho test pass”.

## 31. Kiểm thử `SecurityContext` sau MockMvc request

Một câu hỏi phổ biến: “Tại sao `SecurityContextHolder.getContext().getAuthentication()` lại null sau khi `mvc.perform()` đã trả 200?”

Spring Security web filter có thể **clear context ở cuối request**. Một số test cần tiếp tục truy vấn repository với Spring Security-aware SpEL sau request; Spring Security có `SecurityMockMvcResultHandlers.exportTestSecurityContext()`:

```java
import static org.springframework.security.test.web.servlet.response.SecurityMockMvcResultHandlers.exportTestSecurityContext;

mvc.perform(get("/api/orders/me")
    .with(testSecurityContext()))
    .andDo(exportTestSecurityContext())
    .andExpect(status().isOk());

// Test code after request can inspect a restored context if configured.
```

**Không dùng export chỉ để “giữ user đăng nhập lâu hơn” trong test**. Nó phục vụ tình huống test cần tái tạo context sau HTTP request; phải cleanup sau test. Nếu repository không cần context, tốt hơn dùng explicit ID và tránh side effects ThreadLocal.

### 31.1. Không dùng context sau request làm chứng cứ token được introspect

`exportTestSecurityContext()` không xác minh AS/token store. Nếu request dùng `with(opaqueToken())`, context được export vẫn là **context giả**. Cần test có Bearer header và AS stub để chứng minh real verification.

## 32. Dùng Spring Security MockMvc ResultMatchers để assert authentication

Không chỉ kiểm tra HTTP status. `SecurityMockMvcResultMatchers` cung cấp:

```java
import static org.springframework.security.test.web.servlet.response.SecurityMockMvcResultMatchers.authenticated;
import static org.springframework.security.test.web.servlet.response.SecurityMockMvcResultMatchers.unauthenticated;

mvc.perform(get("/api/orders/me")
        .with(opaqueToken().principal(testPrincipal)))
    .andExpect(status().isOk())
    .andExpect(authenticated().withUsername("customer-123"));
```

Trong ví dụ, `testPrincipal` là `OAuth2AuthenticatedPrincipal` có `getName() == "customer-123"`, được tạo ở test source set. Assertion `authenticated()` kiểm tra trạng thái request, **không** chứng minh AS introspection nếu bạn đã chủ động đặt principal giả.

### 32.1. Test unauthenticated trên real token failure

```java
// Stub AS responds HTTP 200 {"active":false} to AT_TEST_INACTIVE.
mvc.perform(get("/api/orders/me")
        .header("Authorization", "Bearer AT_TEST_INACTIVE"))
    .andExpect(status().isUnauthorized())
    .andExpect(unauthenticated());
```

**Điều kiện:** AS HTTP stub thật sự được cấu hình trên Resource Server, security filter hoạt động và request **không có `with(opaqueToken())`**. Test còn phải xác minh stub nhận `POST /introspect` và controller không chạy.

### 32.2. Không dùng `authenticated().withRoles(...)` để chứng minh scope

`withRoles("ADMIN")` làm việc với `ROLE_ADMIN`. Để kiểm tra OAuth scopes, hãy assert authorities `SCOPE_...` bằng matchers/inspection tương ứng hoặc kiểm thử route `hasAuthority`. Role từ `@WithMockUser` không tự biến thành `SCOPE_...`.

## 33. Khác biệt giữa HTTP authorization lỗi và method-security exception

`@PreAuthorize` chạy ở method proxy có thể ném `AccessDeniedException` hoặc một subclass. Khi request đi qua Spring MVC SecurityFilterChain, exception translation có thể chuyển nó thành HTTP 403 hoặc 401 theo authentication state.

| Layer | Test input | Assert |
|---|---|---|
| Method-security unit | `@WithMockOpaqueToken(scopes={"orders:read"})` gọi write method | `assertThrows(AccessDeniedException...)` |
| MockMvc preauthenticated | `.with(opaqueToken())` thiếu scope | HTTP 403 (và không mutate) |
| MockMvc real bearer | AS `active:false` | HTTP 401/`invalid_token` theo entry point |
| MockMvc real bearer | AS `active:true` thiếu scope | HTTP 403/insufficient scope theo policy |
| AS transport error | AS HTTP 503/timeout | Fail closed và outward status do filter-level handler quyết định |

Nếu method unit test kỳ vọng một HTTP status, test đang **nhầm abstraction layer**. Ngược lại, HTTP 403 không tự chứng minh controller không có side effect trước exception; assert operation/repository invocations.

## 34. Request chứa Bearer header khi test class có `@WithMockUser`

Đây là nguồn false positives:

```java
@SpringBootTest
@AutoConfigureMockMvc
@WithMockUser(roles = "ADMIN")
class AuthenticationIntegrationTest {

    @Test
    void wronglyNamedExpiredTokenTest() throws Exception {
        mvc.perform(get("/api/orders/123")
                .header("Authorization", "Bearer AT_TEST_EXPIRED"))
            .andExpect(status().isOk());
    }
}
```

**Anti-pattern:** Test class được set một **authenticated ADMIN context** trước request. Phụ thuộc filter/chain và precedence của test principal, request có thể được cho qua mà không dùng token expired như test mong muốn. Kết luận “expired token accepted” hoặc “expired token rejected” từ cấu hình trộn như vậy đều thiếu cơ sở.

**Thực hành tốt hơn:** Tách class:

- `OrdersAuthorizationWithFakePrincipalTest`: dùng `@WithMockOpaqueToken` / `opaqueToken()`.
- `OrdersBearerAuthenticationIntegrationTest`: **không có** class-level mock user, gửi Bearer header thật, stub AS, assert outbound call và no side effects.

Đặc biệt, nếu test anonymous trong class `@WithMockUser`, dùng `@WithAnonymousUser` theo listener hoặc tạo test class không có default user.

## 35. Kiểm thử security filter chain được nạp đúng

Những lỗi không liên quan trực tiếp AS nhưng làm test vô nghĩa:

1. `@AutoConfigureMockMvc(addFilters=false)` bỏ toàn bộ servlet filters, gồm Spring Security.
2. `standaloneSetup(controller)` không gắn `springSecurity()` hoặc `FilterChainProxy`.
3. `@WebMvcTest` không import đúng SecurityFilterChain cần test.
4. `@TestConfiguration` vô tình tạo `permitAll` chain thay production chain.
5. Hai `SecurityFilterChain` có `@Order`/`securityMatcher` sai khiến route rơi vào default permissive chain.
6. `@WithMockUser` vô tình bù cho thiếu filter và che lỗ hổng anonymous.
7. Test gọi method bằng `new Service()` thay Spring-managed proxy, bỏ qua `@PreAuthorize`.

### 35.1. Smoke test đảm bảo route private thật sự private

```java
@Test
void anonymousCannotReadOrders() throws Exception {
    mvc.perform(get("/api/orders/123"))
        .andExpect(status().isUnauthorized());
}
```

**Lưu ý:** HTTP 401 là mong đợi với Bearer-only protected API theo cấu hình; nếu ứng dụng có form login hay redirect policy, status khác và cần test contract rõ. Test phải **không có class-level `@WithMockUser`/default request authenticated**.

### 35.2. Smoke test scope đúng và sai

```java
@Test
void readScopeAllowsReadButNotWrite() throws Exception {
    var reader = opaqueToken().authorities(
        new SimpleGrantedAuthority("SCOPE_orders:read"));

    mvc.perform(get("/api/orders/123").with(reader))
        .andExpect(status().isOk());

    mvc.perform(post("/api/orders/123").with(
            opaqueToken().authorities(
                new SimpleGrantedAuthority("SCOPE_orders:read"))))
        .andExpect(status().isForbidden());
}
```

Đoạn trên giả định POST endpoint tồn tại và CSRF policy cho Bearer-only API đã được cấu hình/test đúng. Với cookie/session auth, POST có thể bị 403 vì CSRF trước khi đánh giá scope. **Đừng tắt CSRF tùy tiện chỉ để nhìn đúng status**; dùng `csrf()` post-processor hoặc cấu hình API đúng threat model.

## 36. SecurityContext và CSRF không phải một bài toán

`SecurityContext` mô tả ai đang authenticated; CSRF chống việc browser gửi request thay mặt user theo cơ chế cookie/session. Một test:

```java
mvc.perform(post("/api/orders")
    .with(user("alice").roles("USER")))
    .andExpect(status().isForbidden());
```

Có thể bị từ chối **vì CSRF token thiếu**, không phải vì thiếu scope. Test muốn phân biệt cần:

- Với cookie/session UI, dùng `with(csrf())` rồi assert authorization.
- Với stateless Bearer-only API, cấu hình CSRF theo kiến trúc thực (không dựa vào cookie), rồi test negative CSRF/Authorization paths phù hợp.
- Ghi rõ reason category từ test fixtures; không suy mọi 403 đều thiếu scope.

`@WithMockOpaqueToken` hay `opaqueToken()` không tự tạo CSRF token cho các requests mutating.

## 37. Vì sao test cache/revocation không dùng TestSecurityContextHolder

Opaque token có lợi thế AS quản lý trạng thái token qua introspection. Nếu RS dùng positive caching:

```text
t0: AT1 is active, AS introspection => true
t1: AS revokes AT1
t2: RS cache still has positive metadata within approved TTL
t3: Cache expired, RS re-introspects => active=false
```

**Factory tạo SecurityContext giả sẽ luôn thành công bất kể AS revoke lúc nào.** Vì vậy:

- Test cache key theo token fingerprint+issuer+RS caller/resource context.
- Test cache TTL không vượt `exp` khi có field này (RFC 7662).
- Test `active:false` sau revoke qua AS HTTP stub/real AS.
- Test fail closed nếu AS timeout khi positive cache hết hạn.
- Test token không hồi sinh do client refresh grant.
- Đo revocation-to-denial SLO ở từng RS replica.

### 37.1. Expiration boundary test

```text
AT exp = T0

AS test clock at T0-1ms => active=true if otherwise valid
AS test clock at T0     => active=false
AS test clock at T0+1ms => active=false

RS must not use cached active=true beyond T0.
```

`TestSecurityContextHolder` không thể điều khiển AS clock, cache TTL hoặc token store. Dùng `Clock.fixed` trong code do bạn sở hữu và test HTTP AS contract khi cần.

## 38. Multi-tenant và multi-audience tests bằng context giả

Giả sử principal từ AS có:

```json
{
  "sub": "user-123",
  "tenant_id": "tenant-blue",
  "aud": "https://api.example.test/orders",
  "scope": "orders:read"
}
```

Test contexts:

| Principal giả | Request | Expected method/domain policy |
|---|---|---|
| Blue, Orders, read | Blue Orders GET | Có thể allowed |
| Blue, Orders, read | Red Orders GET | Deny tenant |
| Blue, Orders, read | Blue Orders POST | Deny scope |
| Blue, Payments, read | Orders GET | Test audience guard **nếu guard nằm trong layer được gọi** |
| Red, Orders, write | Blue Orders POST | Deny tenant |
| Blue, Orders, read | Order ID thuộc Red | Deny BOLA |

**Nếu audience guard chỉ nằm trong `OpaqueTokenIntrospector`**, mock principal **không gọi guard**. Bảng trên chỉ kiểm chứng audience ở domain/method layer nếu app có bổ sung logic đó. HTTP AS stub test mới chứng minh guard trong introspection production.

### 38.1. Một API có nhiều issuer

Một user `sub=123` ở AS-A không tự là cùng user `sub=123` ở AS-B. Custom test fixture nên cho phép xác định issuer alias/namespace khi domain logic cần, còn real introspection phải dùng **allowlisted AS endpoints**. Không dùng header client `X-Issuer` để gửi raw bearer tới arbitrary URL trong production.

## 39. Bảo mật fixture và logs

Test code có thể xuất hiện trong CI artifacts, stack traces, coverage reports và developer machines. Những điều không nên làm:

- Nhúng raw production AT/RT, mTLS client private key hoặc introspection secret trong test annotation.
- In `SecurityContextHolder.getContext().getAuthentication()` đầy đủ ra logs.
- Serialize `OAuth2AuthenticatedPrincipal.getAttributes()` ra test snapshots không được kiểm soát.
- Dùng `access_token` thực trong Postman exports, commit hoặc issue tickets.
- Dùng `sub`, email hoặc token fingerprint làm Prometheus metric labels.
- Dùng mock principal có `ROLE_ADMIN` mặc định cho mọi test vì tiện.

**Dữ liệu an toàn:** token aliases `AT_TEST_ONLY`, UUID/subject giả, domain `example.test`, fixed timestamps và local AS stub credentials chỉ cho CI.

### 39.1. Sentinel test chống credential logging

```text
Authorization: Bearer AT_TEST_SENTINEL_DO_NOT_LOG_F24
```

Với HTTP integration test, gửi sentinel qua Bearer header, sau đó quét test logs/trace capture đã được phép để bảo đảm raw string **không xuất hiện**. Không dùng token thật làm sentinel.

## 40. Ma trận kiểm thử `TestSecurityContext` và opaque token

Từng test phải ghi rõ **level** và **security invariant** để tránh nhầm PASS của mock context với PASS của authentication production.

| Tình huống | Test level | Kỳ vọng |
|---|---|---|
| `@WithMockUser` tạo principal | Spring TestContext | `UsernamePasswordAuthenticationToken`, không phải opaque bearer |
| `roles="ADMIN"` | Method test | Có `ROLE_ADMIN`, không tự có `SCOPE_orders:read` |
| `authorities="SCOPE_orders:read"` | Method test | Scope authority đúng string |
| `@WithAnonymousUser` | Method test | Anonymous không qua protected policy |
| Không annotation/test auth | Method test | Không có authenticated user trong test thread |
| `@WithUserDetails("alice")` | Spring TestContext | UserDetailsService tìm thấy test user |
| UserDetails không tồn tại | Spring TestContext | Setup fail, không bịa principal |
| Custom `@WithSecurityContext` | Test listener | Factory được gọi và context được tạo đúng kiểu |
| Factory tạo `BearerTokenAuthentication` | Unit/method | Principal OAuth attributes có đúng fixture |
| Custom annotation scope rỗng | Method policy | Protected read/write bị deny |
| Fake principal đúng scope | Method policy | Cho qua tương ứng role/scope |
| Fake principal sai scope | Method policy | `AccessDeniedException` |
| Fake principal có `ROLE_ADMIN` nhưng thiếu scope | Method policy | Không bypass scope policy |
| Token fixture thiếu `tenant_id` | Domain authorization | Deny nếu policy bắt buộc tenant |
| Token tenant Blue, request tenant Red | Domain policy | Deny |
| Token subject hợp lệ, object khác owner | Domain policy | Deny BOLA/IDOR |
| Token audience Payments tại Orders | Real introspector or explicit audience layer | Reject |
| Bearer authentication giả có `exp` trong quá khứ | Mock context | **Không dùng làm test expiry enforcement** |
| `@WithMockUser` method override class annotation | Listener | Method identity thắng class identity |
| `TEST_METHOD` lifecycle | Listener | Context có trước `@BeforeEach` |
| `TEST_EXECUTION` lifecycle | Listener | Context được set sau `@BeforeEach` |
| Test listener cleanup | TestContext lifecycle | Holder không giữ user khi test kết thúc |
| Manual `TestSecurityContextHolder.setAuthentication` | Unit test | Set cả holder và standard holder |
| Manual `TestSecurityContextHolder.clearContext` | Unit test | Cả hai holders được xóa |
| Shared static SecurityContext | Concurrent test | Test phải phát hiện nguy cơ mutable state bleed |
| Plain ThreadLocal executor | Async test | Không tự chuyển context sang thread pool |
| DelegatingSecurityContextExecutor | Async test | Context được truyền theo policy và cleanup/restore |
| Reactive context | WebFlux test | Dùng `ReactiveSecurityContextHolder`, không Servlet holder |
| MockMvc không tích hợp Spring Security | Configuration test | Test phát hiện thiếu FilterChainProxy |
| MockMvc có `springSecurity()` | MVC test | Filter chain và test post-processors hoạt động |
| `@AutoConfigureMockMvc(addFilters=false)` | Configuration test | Không dùng để khẳng định route protected |
| `with(testSecurityContext())` | MVC test | Dùng principal đã set trong TestSecurityContextHolder |
| `with(securityContext(context))` | MVC test | Chỉ request đó dùng context được truyền |
| `with(authentication(auth))` | MVC test | Request dùng Authentication fixture |
| `with(opaqueToken())` | MVC test | Có `BearerTokenAuthentication` dạng giả |
| `with(opaqueToken())` + scope reader | MVC test | GET allowed theo route policy |
| `with(opaqueToken())` + scope thiếu | MVC test | POST denied theo route policy |
| `with(opaqueToken())` + user attributes | MVC test | Controller nhận `sub`, `tenant_id` đúng |
| `with(opaqueToken())` nhưng fake expired exp | MVC test | Không suy AS expiration được kiểm tra |
| `with(opaqueToken())` + Bearer header invalid | Mixed test | Test cần tách, không dùng làm AS validity |
| `@MockitoBean OpaqueTokenIntrospector` | Filter/provider test | Bearer header gọi mocked introspector |
| Mocked introspector trả principal | Filter/provider test | Authentication được tạo theo mocked verdict |
| Mocked introspector ném BadOpaqueTokenException | Filter/provider test | Không authenticated principal |
| Real HTTP introspection stub trả active:true | Integration | Filter/provider tạo principal rồi áp aud/scope |
| Stub trả `active:false` | Integration | HTTP 401 theo contract, controller không chạy |
| Stub trả `active:"true"` | HTTP contract | Sai type, không cấp quyền |
| Stub trả expired `exp` nhưng `active:true` | Strict profile integration | Guard từ chối |
| Stub trả wrong audience | Integration | Audience guard từ chối |
| Stub trả wrong tenant | Integration/domain | Tenant policy từ chối |
| Stub trả HTTP 401 | Integration | Không kết luận user token expired |
| Stub trả HTTP 429 | Integration | Dependency busy, fail closed |
| Stub trả HTTP 503/timeout | Integration | Không fail-open/stale principal |
| Stub trả malformed JSON | Integration | Không create verified context |
| Introspection client secret sai | Integration | AS từ chối caller; alert config |
| Cache dương quá `exp` | Cache integration | Không serve stale principal |
| Revoke token trước `exp` | AS + RS integration | `active:false` khi freshness requirement đến |
| Many unique fake bearers | Load/fault | AS attempts bị rate limit |
| DPoP token có fake context nhưng không proof | PoP integration | Không được coi là proof validated |
| mTLS cert sai nhưng fake context đúng | mTLS integration | Reject ở real transport/path |
| HTTP method POST thiếu CSRF | MVC | Xác định là CSRF hay scope failure |
| Spring method service gọi bằng `new` | Method test | Test phát hiện proxy bypass |
| Service call qua Spring bean proxy | Method test | `@PreAuthorize` được áp |
| HTTP controller trả 403 sau side effect | Integration | Test phải fail vì side effect xảy ra |
| Nhiều JUnit tests chạy song song | Concurrency | Không cross-test principal leak |
| Multiple MockMvc requests | TestSecurityContextHolder | Context được áp đúng mỗi request |
| `exportTestSecurityContext()` | Result handler | Restore context test khi contract yêu cầu |
| Credential sentinel xuất hiện trong log | Security test | Fail, log redaction chưa đúng |
| Token scope string vs collection mismatch | Mapping test | Không cấp nhầm authorities |
| User subject trùng hai issuers | Domain auth | Không gộp principal identities |

### 40.1. Chia matrix thành các “bằng chứng”

**Nhóm A — Context construction:** Factory tạo context đúng Authentication type, authorities và attributes, được listener set/clear.

**Nhóm B — Method/domain authorization:** Scope/tenant/object permission chỉ cho phép đúng điều kiện.

**Nhóm C — MockMvc request wiring:** `testSecurityContext()`, `opaqueToken()`, security filters và controller hoạt động như dự kiến.

**Nhóm D — Real Bearer authentication:** AS `active`, audience/expiry/revocation, errors và client credentials được test với HTTP stub/AS environment.

**Nhóm E — Isolation/resilience:** Không leak context giữa threads/tests, không cache stale, không fail-open khi AS lỗi.

Một pipeline có test đủ cả năm nhóm mang lại bằng chứng chắc chắn hơn nhiều so với hàng chục test chỉ dùng `@WithMockUser`.

## 41. Hai tình huống điển hình dễ tạo false positive

### 41.1. Tình huống A: test hết hạn token nhưng `opaqueToken()` cho qua

**Bối cảnh:** Developer muốn xác minh token đã hết hạn bị chặn:

```java
@Test
void expiredTokenMustBeRejected() throws Exception {
    mvc.perform(get("/api/orders/123")
        .with(opaqueToken().attributes(attrs ->
            attrs.put("exp", java.time.Instant.EPOCH))))
        .andExpect(status().isUnauthorized());
}
```

Test thường **không thể chứng minh mục tiêu này**, vì `opaqueToken()` đưa request vào trạng thái authenticated; test helper không mặc nhiên chạy AS introspection/exp guard. Nếu route có đúng scope, request có thể trả 200.

**Cách sửa:** Dùng real `Authorization: Bearer AT_TEST_EXPIRED` qua filter, stub AS `active:false`; test thêm trường hợp AS `active:true` với `exp` quá khứ nếu RS strict guard được cấu hình. Assert AS stub có request và controller không chạy.

### 41.2. Tình huống B: `@WithMockUser` có authority scope nhưng sai principal

```java
@WithMockUser(authorities = {"SCOPE_orders:read"})
@Test
void controllerMustReadTenant() {
    // Controller expects OAuth2AuthenticatedPrincipal with tenant_id.
}
```

Scope authorization có thể PASS, nhưng controller cần `@AuthenticationPrincipal OAuth2AuthenticatedPrincipal` nên principal kiểu Spring `User` không phù hợp. **Đừng sửa production controller để cast tùy tiện** chỉ nhằm test; hãy dùng `@WithMockOpaqueToken`/`opaqueToken().attributes(...)` đúng kiểu.

## 42. Tình huống C: class test có principal admin mặc định

```text
class-level @WithMockUser(roles="ADMIN")
  Test 1: checks admin endpoint => PASS
  Test 2: intends check anonymous endpoint => PASS accidentally
  Test 3: intends expired bearer => test context already authenticated
```

Nếu không override identity hoặc không tách tests, test suite có thể **bỏ sót unauthorized access**. Dùng test class riêng hoặc per-method `@WithAnonymousUser`/request-specific context theo contract; real token tests không dùng mock principal.

## 43. Tình huống D: AS trả 429 nhưng test fake principal vẫn cho phép

Giả sử AS bị rate limit, RS có cơ chế retry/circuit breaker. Developer viết `@WithMockOpaqueToken` test và thấy Orders vẫn hoạt động; kết luận resilience tốt. Kết luận này sai: test đã **bỏ qua mọi network dependency**.

Đúng:

1. AS stub trả `429 Retry-After`.
2. Real RS introspector/HTTP client nhận lỗi và thực hiện bounded retry/fail-fast theo policy.
3. Không tạo principal nếu không có verified result còn hạn.
4. Không dùng cached `active:true` đã hết TTL để “cứu” request.
5. Assert protected controller không chạy và metrics/error classification đúng.

**Authorization test với context giả** có thể vẫn được chạy để xác minh service behavior trong trạng thái authenticated; nhưng nó **không đo AS availability**.

## 44. Tình huống E: SecurityContext bị rò khi một executor tái sử dụng thread

```text
Request A (tenant-blue) scheduled task on worker #1
Task A sets SecurityContext manually
Task A finishes but forgets clearContext()

Request B (tenant-red) scheduled on worker #1
Task B reads stale tenant-blue Authentication
```

**Hậu quả:** Một job có thể chạy dưới principal/tenant của request trước, nhất là nếu logic cho phép quyền theo context mặc định. Cần dùng wrapper/context propagation có cleanup/restore, không tự giữ static context; test cùng executor thực sự với các identities trái ngược và assert worker không còn context sau mỗi task.

## 45. Runbook: một Spring Security test bất ngờ PASS khi thiếu quyền

Khi test kỳ vọng 401/403 nhưng trả 200, điều tra theo thứ tự:

1. **Xác nhận test đang kiểm tra authentication hay authorization.** Có dùng `@WithMockUser`/`opaqueToken()` không?
2. Xác nhận URL/method đúng với protected route; path encoded slash/trailing slash có thể khớp matcher khác.
3. Xác nhận `MockMvc` có `FilterChainProxy`/`springSecurity()`, không `addFilters=false`.
4. Xác nhận `SecurityFilterChain` thực đã được import và không bị test config `permitAll` ghi đè.
5. Xác nhận `Authentication` type và authorities thực có gì.
6. Với scope check, phân biệt `ROLE_ADMIN` và `SCOPE_orders:read`.
7. Nếu `@PreAuthorize` không chặn, xác nhận `@EnableMethodSecurity` và service được gọi qua Spring-managed proxy.
8. Kiểm tra class-level annotations/default MockMvc request có injected user không.
9. Kiểm tra `SecurityContextHolder`/`TestSecurityContextHolder` và custom tenant ThreadLocal có bị leak từ test trước.
10. Nếu muốn test opaque AT validity, gửi **Bearer header thật** và assert actual introspector/stub AS call.
11. Nếu test sử dụng `@MockitoBean`, xác định mock có thay custom validator/exp/audience guard và làm mất security behavior không.
12. Nếu outward HTTP status không đúng, xem `AuthenticationEntryPoint`, `AccessDeniedHandler`, CSRF và exception translation ở filter layer.
13. Kiểm tra controller/service/database có side effect trước rejection không.
14. Sau sửa, chạy lại positive và negative tests, không chỉ case đang FAIL.

### 45.1. Khi test bất ngờ FAIL

Đối chiếu:

- User/role/authorities được tạo khi nào (`TEST_METHOD` hoặc `TEST_EXECUTION`)?
- Principal là `UserDetails` hay `OAuth2AuthenticatedPrincipal`?
- Annotation method có override annotation class không?
- AS stub có đang trả response cho request khác vì concurrent queue không?
- Test clock/exp có dùng timestamp quá khứ so với actual runtime không?
- CSRF filter đang reject POST trước route scope không?
- Connection/pool/executor có context stale không?

**Đừng vội “fix” bằng cách thêm ADMIN hoặc `permitAll`**. Hãy tìm component thực sự tạo quyết định.

## 46. Những hiểu lầm cần tránh về TestSecurityContext

**“Spring Security 6.5 có một class tên `TestSecurityContext`.”** Không nên gọi như vậy; các API cần phân biệt là `SecurityContext`, `TestSecurityContextHolder`, `@WithSecurityContext` và test listener.

**“`SecurityContext` tự kiểm tra token OAuth.”** Sai. Nó chứa Authentication; việc xác minh do filter/provider/introspector và policy thực hiện.

**“`Authentication.isAuthenticated()` trong unit test chứng minh AS đã chấp nhận AT.”** Sai. Test có thể tự tạo Authentication được đánh dấu authenticated.

**“`@WithMockUser` là cách chính xác để mô phỏng opaque token.”** Không mặc định. Nó tạo `UsernamePasswordAuthenticationToken`, không phải `BearerTokenAuthentication`.

**“`roles={"ADMIN"}` tạo `SCOPE_orders:read`.”** Sai. Roles được prefix `ROLE_`, còn scopes thường dùng `SCOPE_`.

**“`@WithUserDetails` sẽ tự introspect opaque AT.”** Sai. Nó gọi `UserDetailsService` từ test ApplicationContext.

**“`@WithSecurityContext` có thể đặt lên bất kỳ POJO JUnit test và tự hoạt động.”** Không. Cần Spring TestContext listener.

**“Custom `WithSecurityContextFactory` nên gọi AS production để tạo fixture.”** Không cần cho authorization unit tests và không an toàn. Dùng fixture giả; AS HTTP integration tests tách riêng.

**“`TestSecurityContextHolder.setAuthentication` chỉ set một holder.”** Không. Nó set cả test holder và standard `SecurityContextHolder` theo API.

**“`SecurityContextHolder.setContext` luôn được MockMvc request dùng nguyên trạng.”** Không chắc. Filter/security context repository có thể thay hoặc xóa nó; dùng Spring Security MockMvc integration/post-processors đúng cách.

**“`with(testSecurityContext())` chứng minh request mang Bearer hợp lệ.”** Không. Nó sử dụng context test đã được chuẩn bị.

**“`with(securityContext(...))` và `with(authentication(...))` sẽ gọi AS.”** Không. Chúng cấp context/authentication trực tiếp vào request.

**“`opaqueToken()` gọi introspection endpoint để xin principal.”** Không. Đó là test request post-processor tạo principal giả.

**“Test gắn cả `with(opaqueToken())` và Bearer header expired vẫn đo expiry tốt.”** Không đáng tin; preauthenticated context có thể bypass real validation.

**“`@WithMockUser(authorities="SCOPE_orders:read")` cho controller `OAuth2AuthenticatedPrincipal` đúng kiểu.”** Không. Authorities có thể đúng, principal type vẫn sai.

**“Fake OAuth principal có `exp` đã qua thì Spring tự reject.”** Không mặc nhiên; fake context không chạy introspection/expiration guard.

**“Fake principal có `aud=orders` nghĩa AS audience validation đã pass.”** Không. Đó là test input không verified.

**“`@WithMockOpaqueToken` là annotation built-in của Spring Security.”** Không. Đó là **annotation custom được định nghĩa trong bài**.

**“Chỉ cần test method trả đúng kết quả để biết `@PreAuthorize` đã chạy.”** Không. Gọi service bằng `new` có thể bypass AOP proxy.

**“Có `@PreAuthorize` thì mọi calls trong cùng bean đều được chặn.”** Không chắc với self-invocation/đường gọi bypass proxy. Cần kiểm thử topology gọi method phù hợp.

**“`@WithAnonymousUser` và `getAuthentication()==null` luôn giống nhau.”** Không. AnonymousAuthenticationToken có thể được tạo trong test/filter chain.

**“Một test 403 chứng minh do thiếu scope.”** Không. Có thể là CSRF, tenant/object policy hoặc access denied handler khác.

**“HTTP AS 401 nghĩa user đã đăng xuất.”** Không nhất thiết; thường là introspection RS caller auth thất bại.

**“AS trả 429 thì được dùng fake SecurityContext cho request production để giữ availability.”** Không. Đó là fail-open.

**“`@MockitoBean OpaqueTokenIntrospector` chứng minh AS client credentials/TLS hoạt động.”** Không. Nó thay dependency introspection bằng mock.

**“Context sau `mvc.perform()` phải còn trong `SecurityContextHolder`.”** Không. Web filters có thể clear ở cuối request.

**“`exportTestSecurityContext()` kiểm tra token đã verified.”** Không. Nó đưa context ra khỏi request về test, không xác minh AS.

**“`@DirtiesContext` tự dọn mọi SecurityContext ở executor threads.”** Không. Nó quản lý Spring TestContext cache, không tự cleanup ThreadLocal tùy chỉnh.

**“Test context mặc định truyền sang mọi async thread.”** Không. Servlet ThreadLocal không tự propagate qua executor thread pools.

**“Có thể dùng Servlet `TestSecurityContextHolder` cho WebFlux.”** Không thay reactive context. WebFlux cần `ReactiveSecurityContextHolder` và reactive test support.

**“Một tenant quyền admin trong test cấp quyền mọi tenant khác.”** Không. Method/domain policy phải kiểm tra quyền theo tenant.

**“JUnit test chạy một mình PASS là đủ, không cần chạy cùng suite.”** Không. Context leakage/parallel-race chỉ xuất hiện trong môi trường suite hoặc khi thread được tái dùng.

**“Không phải test bảo mật nên có thể dùng production bearer token làm fixture.”** Không. Test logs và CI artifacts có thể rò credential.

## 47. Checklist thiết kế kiểm thử SecurityContext cho opaque Resource Server

1. Xác định rõ **đang test context, authorization, filter hay AS introspection**.
2. Phân biệt `SecurityContext`, `SecurityContextHolder`, `TestSecurityContextHolder` và `@WithSecurityContext`.
3. Cài `spring-security-test` trong test scope, cùng version với runtime Spring Security.
4. Dùng JUnit Jupiter với Spring TestContext integration khi muốn annotations test hoạt động.
5. Bật `@EnableMethodSecurity` trong method-security tests phù hợp.
6. Test service thông qua **Spring-managed proxy**, không `new Service()` để kiểm tra `@PreAuthorize`.
7. Dùng `@WithMockUser` cho principal kiểu username/password khi đúng use case.
8. Dùng `authorities="SCOPE_..."` thay `roles` khi test OAuth scopes.
9. Dùng `@WithUserDetails` khi thực sự có UserDetailsService/test user cần load.
10. Dùng `@WithAnonymousUser` và tests không auth theo đúng lifecycle.
11. Với opaque token, dùng `opaqueToken()` hoặc custom `@WithSecurityContext` có `BearerTokenAuthentication`.
12. Tạo custom annotation `@WithMockOpaqueToken` trong **test source set**, không production.
13. Factory tạo **new SecurityContext** và Authentication mới cho mỗi test.
14. Không dùng raw AT/RT production trong factory, fixture hoặc test snapshots.
15. Kiểm tra `Authentication` type, `principal.getName()`, attributes và authorities.
16. Không suy `active`/`exp`/revocation chỉ từ fake OAuth principal.
17. Đặt `setupBefore` rõ nếu `@BeforeEach` cần/không cần test identity.
18. Xóa context sau manual setup bằng `TestSecurityContextHolder.clearContext()`.
19. Đảm bảo Spring TestContext listener đã được kích hoạt; không kỳ vọng plain JUnit POJO tự đọc `@WithMockUser`.
20. Dùng `MockMvc` với `springSecurity()`/`FilterChainProxy` hoặc `@AutoConfigureMockMvc` đúng.
21. Không dùng `addFilters=false` để tuyên bố protected routes an toàn.
22. Khi dùng `with(testSecurityContext())`, xác minh context đã set từ annotation/listener.
23. Khi dùng `with(securityContext(context))`, không reuse mutable context giữa requests/threads.
24. Khi dùng `with(authentication(auth))`, chọn đúng principal type/authorities.
25. Dùng `opaqueToken().attributes(...)` để test controller đọc `sub`, `aud`, `tenant_id`.
26. Dùng `opaqueToken().authorities(...)` để test positive/negative scope policies.
27. Test `ROLE_ADMIN` không tự vượt qua `SCOPE_orders:read` theo API policy.
28. Test tenant Blue token không đọc/ghi Red object, cả với order ID đã biết.
29. Test object owner/ACL độc lập với tenant match và audience.
30. Test anonymous/no Bearer bị từ chối ở private routes.
31. Test controller/service **không có side effect** sau authentication/authorization failure.
32. Nếu dùng `@MockitoBean OpaqueTokenIntrospector`, ghi rõ chỉ test filter/provider wiring.
33. Kiểm tra mock không thay nhầm custom exp/aud/tenant decorator.
34. Có HTTP test gửi **Authorization: Bearer** thật qua SecurityFilterChain.
35. Dùng AS stub trả `active:true` và `active:false`, verify outbound `POST /introspect`.
36. Test AS caller secret sai, 401/429/5xx/timeout và TLS/JSON errors riêng biệt.
37. Không tạo principal khi không có trusted active result; không fail-open.
38. Test `exp` strict boundary/revocation/cache TTL trên AS/introspector thật hoặc unit component thích hợp.
39. Test multiple RS audiences, tenant claims và sender-constrained DPoP/mTLS riêng.
40. Test CSRF cho POST/PUT/DELETE đúng cookie/session threat model; không nhầm CSRF 403 với scope 403.
41. Test class-level default auth không che anonymous/expired bearer tests.
42. Dùng `authenticated()`/`unauthenticated()` request matchers khi hữu ích.
43. Test MockMvc holder được clear/restored giữa nhiều requests.
44. Test parallel JUnit suite không share mutable SecurityContext/Authentication/tenant state.
45. Với `@Async`/executor, test propagation và cleanup ở worker threads.
46. Với WebFlux, dùng reactive test APIs và Reactor Context, không áp Servlet holder.
47. Test logs/APM/metrics không chứa Bearer token hoặc full principal claims.
48. Test với UserDetails/client/issuer/tenant fixtures mang identity giả, không dùng PII thật.
49. Đảm bảo test configuration có fallback deny policy cho routes không khớp matcher.
50. Chạy lại test matrix khi nâng cấp Spring Boot/Security hoặc thay custom introspector/caching.

## 48. Kết luận

**TestSecurityContext** trong Spring Security là kỹ năng **thiết lập, sử dụng và dọn SecurityContext có kiểm soát khi kiểm thử**, chứ không phải một lớp duy nhất tạo ra bảo mật. Các công cụ như **`TestSecurityContextHolder`**, **`@WithSecurityContext`**, **`WithSecurityContextTestExecutionListener`** và các **MockMvc RequestPostProcessors** cho phép developer tạo principal giả phù hợp với từng mục tiêu test. Với opaque access token, **`BearerTokenAuthentication` và `OAuth2AuthenticatedPrincipal`** thường phản ánh runtime chính xác hơn `@WithMockUser` khi controller/service đọc OAuth scopes hoặc attributes.

Tuy nhiên, **một SecurityContext giả là điểm bắt đầu sau authentication, không phải chứng cứ authentication đã xảy ra**. Test `@PreAuthorize`, tenant/object authorization và controller mapping cần fake contexts để nhanh và xác định được hành vi. Song song, cần **HTTP Bearer integration tests qua filter chain thực và AS stub** để chứng minh introspection `active`, audience/scope, expiration, revocation và xử lý lỗi AS đúng, không fail-open.

Hệ kiểm thử đáng tin còn phải đảm bảo **isolation giữa test methods và threads**, context lifecycle đúng trước/sau JUnit callbacks, service được gọi qua AOP proxy, MockMvc thực sự có security filters và CSRF được phân loại riêng. Thành công là khi **test có quyền đúng PASS, test thiếu quyền DENY, token inactive không vào controller, context không rò giữa tests và không cần sử dụng credential thật**. Những bất biến này mới phản ánh an toàn của một OAuth 2.0 Resource Server dùng opaque token.

## 49. Tài liệu tham khảo

- [Spring Security 6.5 — Testing Method Security](https://docs.spring.io/spring-security/reference/6.5/servlet/test/method.html): `@WithMockUser`, `@WithUserDetails`, custom `@WithSecurityContext` và listener lifecycle.
- [Spring Security 6.5 — Setting Up MockMvc](https://docs.spring.io/spring-security/reference/6.5/servlet/test/mockmvc/setup.html): `springSecurity()`, FilterChainProxy và TestSecurityContextHolder integration.
- [Spring Security 6.5 — Running a Test as a User in Spring MVC Test](https://docs.spring.io/spring-security/reference/6.5/servlet/test/mockmvc/authentication.html): `user()`, `authentication()`, `securityContext()` và annotations.
- [Spring Security 6.5 — Testing OAuth 2.0 with MockMvc](https://docs.spring.io/spring-security/reference/6.5/servlet/test/mockmvc/oauth2.html): `opaqueToken()`, authorities, attributes và principal overrides.
- [Spring Security 6.5 — MockMvc Result Matchers](https://docs.spring.io/spring-security/reference/6.5/servlet/test/mockmvc/result-matchers.html): `authenticated()` và `unauthenticated()`.
- [Spring Security 6.5 — MockMvc Result Handlers](https://docs.spring.io/spring-security/reference/6.5/servlet/test/mockmvc/result-handlers.html): `exportTestSecurityContext()`.
- [Spring Security 6.5 — Opaque Token Resource Server](https://docs.spring.io/spring-security/reference/6.5/servlet/oauth2/resource-server/opaque-token.html): introspection flow và `BearerTokenAuthentication`.
- [Spring Security — TestSecurityContextHolder Javadoc](https://docs.spring.io/spring-security/reference/6.5/api/java/org/springframework/security/test/context/TestSecurityContextHolder.html): `getContext`, `setContext`, `setAuthentication` và `clearContext`.
- [Spring Security — WithSecurityContext Javadoc](https://docs.spring.io/spring-security/reference/6.5/api/java/org/springframework/security/test/context/support/WithSecurityContext.html): custom annotation, factory và `setupBefore`.
- [Spring Security — WithSecurityContextTestExecutionListener Javadoc](https://docs.spring.io/spring-security/reference/6.5/api/java/org/springframework/security/test/context/support/WithSecurityContextTestExecutionListener.html): lifecycle hooks và cleanup.
- [Spring Security — SecurityMockMvcRequestPostProcessors Javadoc](https://docs.spring.io/spring-security/reference/6.5/api/java/org/springframework/security/test/web/servlet/request/SecurityMockMvcRequestPostProcessors.html): `opaqueToken()`, `testSecurityContext()`, `securityContext()`.
- [Spring Security — Testing WebFlux](https://docs.spring.io/spring-security/reference/reactive/test/index.html): reactive testing và Reactor context integration.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html): `active`, optional token metadata, caching/security.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html): Bearer HTTP, `invalid_token` và `insufficient_scope`.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707.html): audience restriction.
- [RFC 8705 — OAuth 2.0 Mutual-TLS](https://www.rfc-editor.org/rfc/rfc8705.html): certificate-bound tokens.
- [RFC 9449 — Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449.html): sender-constrained proofs.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700.html): token handling và OAuth attack mitigations.
