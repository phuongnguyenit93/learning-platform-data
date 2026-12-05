# Converter, AuthenticationManager, and provider used by a filter

In Spring Security, a filter may see an authentication header, yet that alone is not enough to declare the request logged in. The filter must identify the incoming data properly, convert it into an **untrusted authentication request**, pass that request to the component that checks credentials, and only use the verified result to continue HTTP processing.

In the **Custom Filters and Mechanisms** chapter of the `SPRING_SECURITY_TESTING` module, this lesson focuses on the three contracts that determine whether a custom authentication mechanism is sound:

1. **Converter** reads the HTTP request and creates an input `Authentication`.
2. **`AuthenticationManager`** coordinates authentication.
3. **`AuthenticationProvider`** verifies credentials and returns a valid `Authentication` or fails.

A truly valuable test must prove that data flows through those exact three components, handles success and failure according to contract, and blocks requests lacking permissions from reaching the controller. We will use an illustrative `X-API-Key` mechanism on Spring Security Servlet with `MockMvc`, then contrast it with `WebTestClient` and Reactive Security.

## 1. Three independent responsibilities in the authentication flow

Suppose a client calls:

```http
GET /api/me HTTP/1.1
Host: localhost
X-API-Key: local-test-key-only
```

The application has a custom filter dedicated to handling the `X-API-Key` header. A sound processing flow is:

```mermaid
sequenceDiagram
    participant C as MockMvc / HTTP Client
    participant F as AuthenticationFilter
    participant V as AuthenticationConverter
    participant M as AuthenticationManager
    participant P as AuthenticationProvider
    participant A as API Controller
    C->>F: GET /api/me + X-API-Key
    F->>V: convert(request)
    V-->>F: Unauthenticated ApiKeyAuthenticationToken
    F->>M: authenticate(authentication)
    M->>P: supports? then authenticate
    alt Valid API key
        P-->>M: Authenticated Authentication + authorities
        M-->>F: Authentication succeeded
        F->>F: Write SecurityContext / success handling
        F->>A: Continue filter chain
        A-->>C: 200 OK
    else Invalid API key
        P-->>M: BadCredentialsException
        M-->>F: AuthenticationException
        F-->>C: 401 Unauthorized via failure handler
    end
```

Each object has a distinct responsibility:

| Component | Input | Output | What it must NOT do |
| --- | --- | --- | --- |
| `AuthenticationConverter` | `HttpServletRequest` | Unauthenticated `Authentication`, `null`, or `AuthenticationException` | Verify secrets itself or set `isAuthenticated=true` |
| `AuthenticationFilter` | Request, converter, manager | Coordinates authentication and success/failure handling | Hardcode role rules or blindly trust headers |
| `AuthenticationManager` | Input `Authentication` | Authenticated `Authentication` or exception | Assume every token uses the same provider |
| `ProviderManager` | A set of `AuthenticationProvider` instances | Invokes a provider that supports the token type | Invoke providers that do not support the token |
| `AuthenticationProvider` | Credentials or unauthenticated token | Authentication with principal/authorities or `AuthenticationException` | Trust client-supplied data without verification |
| `AuthorizationFilter` | Post-authentication `Authentication` + request | Allow or block according to policy | Replace credential verification |

**Authentication** answers "who has been verified?". **Authorization** answers "is that identity allowed to perform this action?". Therefore, 401 from missing/invalid credentials and 403 from insufficient permissions are two branches that must be tested separately. A request with an invalid CSRF token can also receive 403 before reaching authentication depending on configuration.

### 1.1. A converter is not a provider

For the same HTTP header:

```http
X-API-Key: wrong-key
```

The converter can still create an `ApiKeyAuthenticationToken` with `isAuthenticated() == false`. It is the provider's job to determine whether that key is valid. If the converter turns every non-blank string into a user with `ROLE_ADMIN`, the application has bypassed credential checking.

A converter typically has three outcomes:

- **No credentials:** returns `null` so the filter falls through to another mechanism or lets authorization handle an unauthenticated request.
- **Syntactically valid credentials:** returns an *unauthenticated* token for the manager to decide.
- **Malformed credentials:** throws an appropriate `AuthenticationException`; the filter/failure handler decides the HTTP response.

"Missing header" differs from "empty or duplicate header". Both may yield HTTP 401 on a protected API, but tests should distinguish which branch reached the provider and which branch was rejected before authentication.

## 2. What data does an Authentication token represent?

The `Authentication` interface represents both an **authentication request** and an **authentication result**. Before authentication, credentials are *untrusted* input. After authentication, the principal and authorities may be used by downstream steps.

A simple model:

| Property | Before authentication | After authentication |
| --- | --- | --- |
| `principal` | Unknown or self-asserted info | Client identity verified by provider |
| `credentials` | Raw API key sent by client | Should be erased or omitted from the result |
| `authorities` | Empty / untrusted | Authorities granted by a trusted source |
| `isAuthenticated()` | `false` | `true`, after provider succeeds |

A custom token allows `AuthenticationProvider.supports(...)` to match the right type without interfering with built-in HTTP Basic, form login, or JWT mechanisms.

### 2.1. Creating ApiKeyAuthenticationToken for the exercise

The example uses Java 17 and Spring Security 6.x. This is a fixture simulating API-key authentication; in a real product, keys must be stored and looked up securely per dedicated policy.

```java
import java.util.Collection;
import java.util.List;

import org.springframework.security.authentication.AbstractAuthenticationToken;
import org.springframework.security.core.GrantedAuthority;

public final class ApiKeyAuthenticationToken
        extends AbstractAuthenticationToken {

    private final String principal;
    private String credentials;

    private ApiKeyAuthenticationToken(
            String principal,
            String credentials,
            Collection<? extends GrantedAuthority> authorities,
            boolean authenticated) {

        super(authorities);
        this.principal = principal;
        this.credentials = credentials;
        super.setAuthenticated(authenticated);
    }

    public static ApiKeyAuthenticationToken presented(String rawKey) {
        return new ApiKeyAuthenticationToken(
            null, rawKey, List.of(), false
        );
    }

    public static ApiKeyAuthenticationToken trusted(
            String clientId,
            Collection<? extends GrantedAuthority> authorities) {

        return new ApiKeyAuthenticationToken(
            clientId, null, authorities, true
        );
    }

    @Override
    public Object getPrincipal() {
        return principal;
    }

    @Override
    public Object getCredentials() {
        return credentials;
    }

    // Only the trusted() factory can take the super setAuthenticated(true)
    // path, preventing external code from marking a token trusted itself.
    @Override
    public void setAuthenticated(boolean authenticated) {
        if (authenticated) {
            throw new IllegalArgumentException(
                "Authentication must be created by a trusted provider"
            );
        }
        super.setAuthenticated(false);
    }

    @Override
    public void eraseCredentials() {
        super.eraseCredentials();
        this.credentials = null;
    }
}
```

Here `presented(rawKey)` builds an unauthenticated token. `trusted(clientId, authorities)` is intended for code that has already verified the key inside a provider. Never expose the raw key through `getName()`, responses, or logs.

**Understand the limit of the illustrative factory:** The factory pattern only clarifies the contract in this example. Calling a method named `trusted()` is not a security boundary by itself if arbitrary application code can invoke that factory. Ensure only trusted code after credential verification creates authenticated results; never let controllers or converters use it to bypass the provider.

## 3. Writing a converter that only reads the header

In Servlet applications, `org.springframework.security.web.authentication.AuthenticationConverter` has the method:

```java
Authentication convert(HttpServletRequest request);
```

We use the `X-API-Key` header. The converter does not query a database or decide roles.

```java
import java.util.Enumeration;

import jakarta.servlet.http.HttpServletRequest;
import org.springframework.security.authentication.BadCredentialsException;
import org.springframework.security.core.Authentication;
import org.springframework.security.web.authentication.AuthenticationConverter;

public final class ApiKeyHeaderConverter
        implements AuthenticationConverter {

    private static final String HEADER = "X-API-Key";

    @Override
    public Authentication convert(HttpServletRequest request) {
        Enumeration<String> headers = request.getHeaders(HEADER);

        if (headers == null || !headers.hasMoreElements()) {
            return null; // No API key: do not initiate auth.
        }

        String rawKey = headers.nextElement();

        // Reject blank headers or multiple headers with the same name.
        if (headers.hasMoreElements()
                || rawKey == null
                || rawKey.isBlank()) {
            throw new BadCredentialsException(
                "Invalid API key header"
            );
        }

        return ApiKeyAuthenticationToken.presented(rawKey);
    }
}
```

In most Servlet implementations, `getHeaders()` returns an enumeration rather than `null`; the null check here is simply defensive coding. Two header values with the same name may be merged into one header by the server depending on the connector or proxy; if protecting against ambiguity is a requirement, test at a real HTTP entry point and verify header-parsing policies of external infrastructure.

This converter intentionally does **not** do the following:

- Does not call `SecurityContextHolder.getContext().setAuthentication(...)`.
- Does not set `isAuthenticated(true)`.
- Does not pre-assign `ROLE_ADMIN` or `ROLE_USER`.
- Does not write 200/401 or redirects directly.
- Does not read sessions/tokens from cookies when the endpoint is only expecting `X-API-Key`.

If the converter receives a syntactically valid header whose key does not exist, it still returns an unauthenticated token; the provider will reject it in the next step.

### 3.1. Unit testing the converter

Converter unit tests can use `MockHttpServletRequest` without starting a Spring context:

```java
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.security.authentication.BadCredentialsException;

import static org.assertj.core.api.Assertions.*;
import static org.junit.jupiter.api.Assertions.assertThrows;

class ApiKeyHeaderConverterTest {

    private final ApiKeyHeaderConverter converter =
        new ApiKeyHeaderConverter();

    @Test
    void noHeaderReturnsNull() {
        MockHttpServletRequest request =
            new MockHttpServletRequest("GET", "/api/me");

        assertThat(converter.convert(request)).isNull();
    }

    @Test
    void headerCreatesUnauthenticatedToken() {
        MockHttpServletRequest request =
            new MockHttpServletRequest("GET", "/api/me");
        request.addHeader("X-API-Key", "unverified-value");

        var token = converter.convert(request);

        assertThat(token)
            .isInstanceOf(ApiKeyAuthenticationToken.class);
        assertThat(token.isAuthenticated()).isFalse();
        assertThat(token.getCredentials())
            .isEqualTo("unverified-value");
        assertThat(token.getAuthorities()).isEmpty();
    }

    @Test
    void blankHeaderIsRejectedAsMalformed() {
        MockHttpServletRequest request =
            new MockHttpServletRequest("GET", "/api/me");
        request.addHeader("X-API-Key", "  ");

        assertThrows(BadCredentialsException.class,
            () -> converter.convert(request));
    }
}
```

These tests answer "how does the converter interpret the request?". They do **not** yet prove that the key is authenticated, which provider is chosen, or what HTTP status is returned. Those belong to manager/provider and filter-chain integration tests.

## 4. Provider responsible for verifying the API key

`AuthenticationProvider` has two methods:

```java
Authentication authenticate(Authentication authentication)
    throws AuthenticationException;

boolean supports(Class<?> authentication);
```

`supports(...)` declares which `Authentication` type the provider can handle. `authenticate(...)` validates credentials and returns an authenticated `Authentication` or throws `AuthenticationException`.

Example creating `ApiKeyAuthenticationProvider` with a key used only in the test environment:

```java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.List;

import org.springframework.security.authentication.AuthenticationProvider;
import org.springframework.security.authentication.BadCredentialsException;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.authority.SimpleGrantedAuthority;

public final class ApiKeyAuthenticationProvider
        implements AuthenticationProvider {

    private final byte[] expectedKey;

    public ApiKeyAuthenticationProvider(String keyForLocalTest) {
        this.expectedKey =
            keyForLocalTest.getBytes(StandardCharsets.UTF_8);
    }

    @Override
    public Authentication authenticate(Authentication authentication) {
        if (!(authentication instanceof ApiKeyAuthenticationToken)) {
            return null;
        }

        Object credentials = authentication.getCredentials();

        if (!(credentials instanceof String rawKey)) {
            throw new BadCredentialsException("Invalid API key");
        }

        byte[] candidate =
            rawKey.getBytes(StandardCharsets.UTF_8);

        boolean matches =
            MessageDigest.isEqual(candidate, expectedKey);

        if (!matches) {
            throw new BadCredentialsException("Invalid API key");
        }

        return ApiKeyAuthenticationToken.trusted(
            "integration-client",
            List.of(
                new SimpleGrantedAuthority("ROLE_CLIENT")
            )
        );
    }

    @Override
    public boolean supports(Class<?> authenticationType) {
        return ApiKeyAuthenticationToken.class
            .isAssignableFrom(authenticationType);
    }
}
```

In tests, the fixed key `local-test-key-only` keeps outcomes deterministic. In production, never hardcode secrets in source code; use secret configuration, a credential store, hashing/lookup with an appropriate policy, and rotation/revocation mechanisms. Comparing two raw key byte arrays with `MessageDigest.isEqual(...)` only illustrates avoiding naive string comparison; it does **not** replace secure API key storage design in production.

Four properties to verify on the provider:

1. Accepts the exact `ApiKeyAuthenticationToken` type.
2. Rejects invalid keys with `BadCredentialsException`.
3. For a valid key, returns an `Authentication` with `isAuthenticated() == true`.
4. Grants only authorities derived from trusted logic, never from a client-supplied role list.

### 4.1. Testing the provider directly

```java
import org.junit.jupiter.api.Test;
import org.springframework.security.authentication.BadCredentialsException;

import static org.assertj.core.api.Assertions.*;
import static org.junit.jupiter.api.Assertions.assertThrows;

class ApiKeyAuthenticationProviderTest {

    private final ApiKeyAuthenticationProvider provider =
        new ApiKeyAuthenticationProvider("local-test-key-only");

    @Test
    void acceptsCorrectKeyAndBuildsTrustedPrincipal() {
        var attempt =
            ApiKeyAuthenticationToken.presented(
                "local-test-key-only"
            );

        var result = provider.authenticate(attempt);

        assertThat(result.isAuthenticated()).isTrue();
        assertThat(result.getName())
            .isEqualTo("integration-client");
        assertThat(result.getAuthorities())
            .extracting("authority")
            .containsExactly("ROLE_CLIENT");
        assertThat(result.getCredentials()).isNull();
    }

    @Test
    void rejectsWrongKey() {
        assertThrows(BadCredentialsException.class,
            () -> provider.authenticate(
                ApiKeyAuthenticationToken.presented("wrong")
            ));
    }

    @Test
    void onlySupportsCustomAuthenticationToken() {
        assertThat(provider.supports(
            ApiKeyAuthenticationToken.class
        )).isTrue();

        assertThat(provider.supports(
            org.springframework.security.authentication
                .UsernamePasswordAuthenticationToken.class
        )).isFalse();
    }
}
```

Provider tests do not need `MockMvc`. When catching a `supports(...)` bug or wrong role assignment, small focused tests usually pinpoint the cause faster than integration tests running the entire filter chain.

## 5. How AuthenticationManager and ProviderManager coordinate

`AuthenticationManager` is an interface with one main method:

```java
Authentication authenticate(Authentication authentication)
    throws AuthenticationException;
```

`ProviderManager` is a common implementation: it manages a list of `AuthenticationProvider` instances, tries providers where `supports(...) == true`, and returns the matching result or reports authentication failure.

Example:

```java
import java.util.List;

import org.springframework.security.authentication.AuthenticationManager;
import org.springframework.security.authentication.ProviderManager;

AuthenticationProvider apiKeyProvider =
    new ApiKeyAuthenticationProvider("local-test-key-only");

AuthenticationManager manager =
    new ProviderManager(List.of(apiKeyProvider));

Authentication verified = manager.authenticate(
    ApiKeyAuthenticationToken.presented("local-test-key-only")
);
```

When there are multiple providers:

```java
AuthenticationManager manager = new ProviderManager(
    List.of(apiKeyProvider, anotherAuthenticationProvider)
);
```

A provider should not accept a token type it does not support, and if it cannot handle the request it may return `null` so the manager tries another provider. A provider detecting invalid credentials usually throws `BadCredentialsException`. Specific exceptions such as disabled or locked accounts can halt the provider loop according to `ProviderManager`'s rules; do not assume every error continues through the whole list.

When a manager finds no suitable provider, you may get an error like `ProviderNotFoundException`. This is usually a provider/token-class wiring issue rather than a "wrong password". Tests should include a case proving the manager has the right provider registered rather than only expecting a generic HTTP code.

### 5.1. Testing that the manager actually calls the provider

```java
import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.security.authentication.ProviderManager;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.spy;
import static org.mockito.Mockito.verify;
import static org.mockito.ArgumentMatchers.any;

@Test
void providerManagerDelegatesToSupportingProvider() {
    ApiKeyAuthenticationProvider provider = spy(
        new ApiKeyAuthenticationProvider("local-test-key-only")
    );

    ProviderManager manager =
        new ProviderManager(List.of(provider));

    var result = manager.authenticate(
        ApiKeyAuthenticationToken.presented(
            "local-test-key-only"
        )
    );

    assertThat(result.isAuthenticated()).isTrue();
    verify(provider).authenticate(
        any(ApiKeyAuthenticationToken.class)
    );
}
```

This test proves the manager invokes the provider, but does **not** prove the HTTP filter ran the converter or returned 401/403 properly. That is why a `MockMvc` integration test is also needed.

## 6. Assembling converter, manager, and provider into AuthenticationFilter

In Spring Security Servlet, `AuthenticationFilter` accepts an `AuthenticationManager` and an `AuthenticationConverter`. It can be wired into a `SecurityFilterChain`, handling authentication outcomes via `AuthenticationSuccessHandler` / `AuthenticationFailureHandler`.

The following example covers `/api/**` requests. A valid API key populates the security context and lets the request continue to the authorization filter and controller. An invalid API key returns 401.

```java
import java.io.IOException;
import java.util.List;

import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.authentication.AuthenticationManager;
import org.springframework.security.authentication.ProviderManager;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.core.Authentication;
import org.springframework.security.authentication.AuthenticationProvider;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.authentication.AuthenticationFilter;
import org.springframework.security.web.authentication.AuthenticationSuccessHandler;
import org.springframework.security.web.authentication.UsernamePasswordAuthenticationFilter;

@Configuration
class ApiKeySecurityConfig {

    @Bean
    AuthenticationProvider apiKeyProvider() {
        // Fixed value ONLY for test demonstration.
        return new ApiKeyAuthenticationProvider(
            "local-test-key-only"
        );
    }

    @Bean
    SecurityFilterChain apiChain(
            HttpSecurity http,
            AuthenticationProvider apiKeyProvider) throws Exception {

        AuthenticationManager manager =
            new ProviderManager(List.of(apiKeyProvider));

        AuthenticationFilter apiKeyFilter =
            new AuthenticationFilter(
                manager, new ApiKeyHeaderConverter()
            );

        apiKeyFilter.setRequestMatcher(
            request -> request.getServletPath().startsWith("/api/")
        );

        apiKeyFilter.setFailureHandler(
            (request, response, exception) ->
                response.sendError(
                    HttpServletResponse.SC_UNAUTHORIZED
                )
        );

        // AuthenticationFilter needs to continue the chain for API requests.
        // The handler includes a 4-parameter overload taking FilterChain.
        apiKeyFilter.setSuccessHandler(
            new AuthenticationSuccessHandler() {

                @Override
                public void onAuthenticationSuccess(
                        HttpServletRequest request,
                        HttpServletResponse response,
                        Authentication authentication) {
                    // The 3-parameter handler is not called by the filter
                    // on the success path illustrated below.
                }

                @Override
                public void onAuthenticationSuccess(
                        HttpServletRequest request,
                        HttpServletResponse response,
                        FilterChain chain,
                        Authentication authentication)
                        throws IOException, ServletException {

                    chain.doFilter(request, response);
                }
            }
        );

        http
            .securityMatcher("/api/**")
            .sessionManagement(session -> session
                .sessionCreationPolicy(
                    SessionCreationPolicy.STATELESS
                )
            )
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/api/public").permitAll()
                .requestMatchers("/api/admin").hasRole("ADMIN")
                .anyRequest().authenticated()
            )
            .exceptionHandling(errors -> errors
                .authenticationEntryPoint(
                    (request, response, exception) ->
                        response.sendError(
                            HttpServletResponse.SC_UNAUTHORIZED
                        )
                )
            )
            .addFilterBefore(
                apiKeyFilter,
                UsernamePasswordAuthenticationFilter.class
            );

        return http.build();
    }
}
```

**Why specify a success handler?** A traditional login filter might redirect or complete the response itself after authentication. For an API filter that needs to keep processing `GET /api/me`, the handler must forward the request after Spring Security populates the security context. The snippet uses the `AuthenticationSuccessHandler.onAuthenticationSuccess(..., FilterChain, ...)` overload in Spring Security 6.x. If implementing against another version or a custom filter subclass, confirm that version's success handler contract and avoid calling `chain.doFilter(...)` twice.

`sessionCreationPolicy(STATELESS)` fits an API key sent on every request. It does not turn the key into a browser session. In applications using multiple authentication mechanisms, creating a dedicated manager for the filter helps avoid accidentally routing a custom token to a manager lacking a matching provider. If the application already has a dedicated manager or `AuthenticationManagerResolver<HttpServletRequest>`, use that design per your security configuration ownership.

**Do not annotate the filter with `@Component` while also adding it with `http.addFilterBefore(...)`** if Spring Boot will auto-register it as a global Servlet filter. Doing so can cause the filter to run twice or in the wrong position. When a filter is instantiated inside `SecurityFilterChain` as shown here, it does not need to be registered as a separate Servlet filter bean.

### 6.1. Creating the protected endpoints

```java
import java.security.Principal;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class ApiKeyDemoController {

    @GetMapping("/api/me")
    String me(Principal principal) {
        return principal.getName();
    }

    @GetMapping("/api/admin")
    String admin() {
        return "admin-only";
    }

    @GetMapping("/api/public")
    String publicInfo() {
        return "public";
    }
}
```

The controller returns the name verified by the provider, never the raw API key. The `/api/admin` endpoint requires `ROLE_ADMIN`, while the illustrative provider only grants `ROLE_CLIENT`, producing a **403 after successful authentication** test case.

## 7. MockMvc proves requests traverse the full pipeline

In a Spring Boot Servlet app, `@SpringBootTest` and `@AutoConfigureMockMvc` run controllers together with the configured security filter chain. Do not use `@AutoConfigureMockMvc(addFilters = false)` in these tests.

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class ApiKeyFilterHttpTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void validKeyCreatesIdentityAndReachesController()
            throws Exception {
        mockMvc.perform(get("/api/me")
                .header("X-API-Key", "local-test-key-only"))
            .andExpect(status().isOk())
            .andExpect(content().string("integration-client"));
    }

    @Test
    void invalidKeyIsRejectedBeforeController() throws Exception {
        mockMvc.perform(get("/api/me")
                .header("X-API-Key", "wrong-key"))
            .andExpect(status().isUnauthorized());
    }

    @Test
    void missingKeyIsRejectedAsAnonymous() throws Exception {
        mockMvc.perform(get("/api/me"))
            .andExpect(status().isUnauthorized());
    }

    @Test
    void blankKeyIsRejected() throws Exception {
        mockMvc.perform(get("/api/me")
                .header("X-API-Key", " "))
            .andExpect(status().isUnauthorized());
    }

    @Test
    void authenticatedClientWithoutAdminRoleGetsForbidden()
            throws Exception {
        mockMvc.perform(get("/api/admin")
                .header("X-API-Key", "local-test-key-only"))
            .andExpect(status().isForbidden());
    }

    @Test
    void publicEndpointDoesNotRequireApiKey() throws Exception {
        mockMvc.perform(get("/api/public"))
            .andExpect(status().isOk())
            .andExpect(content().string("public"));
    }
}
```

This test suite exercises the **in-JVM Servlet HTTP pipeline**. It does not open TCP/TLS sockets; to verify reverse proxies, header normalization, or TLS, use an HTTP client against a real server. However, for a Spring MVC filter chain, MockMvc is the right tool to catch converter/manager/provider wiring bugs and 401/403 policy errors.

### 7.1. Why test all of 200, 401, and 403?

| Request | Converter | Provider | Authorization | Expected |
| --- | --- | --- | --- | --- |
| `/api/me` + valid key | Creates token | Authenticates, grants `ROLE_CLIENT` | `authenticated()` allows | **200**, client name |
| `/api/me` + invalid key | Creates token | `BadCredentialsException` | Never reaches controller | **401** |
| `/api/me` no header | `null` | Not invoked | Blocked as anonymous | **401** |
| `/api/me` + blank header | Throws `BadCredentialsException` | Not invoked | Blocked by failure handler | **401** |
| `/api/admin` + valid key | Creates token | Authentication succeeds | Lacks `ROLE_ADMIN` | **403** |
| `/api/public` no key | `null` | Not invoked | `permitAll()` | **200** |

Each row has a specific responsibility. If you only write `@WithMockUser(roles = "CLIENT")` on the `/api/me` test, 200 can appear without the provider ever running. That is useful for testing authorization, but **it does not prove the key in the HTTP header was verified**.

## 8. Using Mockito to confirm the filter invokes the converter and manager

Beyond integration tests, you can verify `AuthenticationFilter`'s own orchestration contract in a small test. This test replaces the converter and manager with mocks, so its sole goal is confirming that **the filter invokes the right dependencies and forwards the right `Authentication`**, not testing provider logic.

```java
import jakarta.servlet.FilterChain;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.security.authentication.AuthenticationManager;
import org.springframework.security.core.Authentication;
import org.springframework.security.web.authentication.AuthenticationConverter;
import org.springframework.security.web.authentication.AuthenticationFilter;
import org.springframework.security.web.authentication.AuthenticationSuccessHandler;

import static org.mockito.Mockito.*;

class AuthenticationFilterDelegationTest {

    @Test
    void filterPassesConvertedTokenToManager() throws Exception {
        AuthenticationConverter converter =
            mock(AuthenticationConverter.class);
        AuthenticationManager manager =
            mock(AuthenticationManager.class);
        FilterChain chain = mock(FilterChain.class);

        MockHttpServletRequest request =
            new MockHttpServletRequest("GET", "/api/me");
        MockHttpServletResponse response =
            new MockHttpServletResponse();

        Authentication attempt =
            ApiKeyAuthenticationToken.presented("test-key");
        Authentication verified =
            ApiKeyAuthenticationToken.trusted(
                "client-a",
                java.util.List.of(
                    new org.springframework.security.core.authority
                        .SimpleGrantedAuthority("ROLE_CLIENT")
                )
            );

        when(converter.convert(request)).thenReturn(attempt);
        when(manager.authenticate(attempt)).thenReturn(verified);

        AuthenticationFilter filter =
            new AuthenticationFilter(manager, converter);
        filter.setRequestMatcher(req -> true);
        filter.setSuccessHandler(new AuthenticationSuccessHandler() {

            @Override
            public void onAuthenticationSuccess(
                    HttpServletRequest req,
                    HttpServletResponse res,
                    Authentication authentication) {
            }

            @Override
            public void onAuthenticationSuccess(
                    HttpServletRequest req,
                    HttpServletResponse res,
                    FilterChain filterChain,
                    Authentication authentication)
                    throws java.io.IOException,
                           jakarta.servlet.ServletException {
                filterChain.doFilter(req, res);
            }
        });

        filter.doFilter(request, response, chain);

        verify(converter).convert(request);
        verify(manager).authenticate(attempt);
        verify(chain).doFilter(request, response);
    }
}
```

A small test like this is useful when writing a new filter or swapping out a converter. It catches cases where the filter fails to call the manager, passes the wrong token, or forgets to continue the downstream chain upon success.

**Limitation:** `manager` above is a Mockito mock. The test still passes even if the real provider is misconfigured; therefore, it complements provider unit tests and MockMvc integration tests rather than replacing them.

### 8.1. Testing that the filter skips the manager when converter returns null

```java
@Test
void noConvertedAuthenticationSkipsManager() throws Exception {
    AuthenticationConverter converter =
        mock(AuthenticationConverter.class);
    AuthenticationManager manager =
        mock(AuthenticationManager.class);
    FilterChain chain = mock(FilterChain.class);

    MockHttpServletRequest request =
        new MockHttpServletRequest("GET", "/api/public");
    MockHttpServletResponse response =
        new MockHttpServletResponse();

    when(converter.convert(request)).thenReturn(null);

    AuthenticationFilter filter =
        new AuthenticationFilter(manager, converter);
    filter.setRequestMatcher(req -> true);

    filter.doFilter(request, response, chain);

    verify(converter).convert(request);
    verifyNoInteractions(manager);
    verify(chain).doFilter(request, response);
}
```

In this snippet, imports and Mockito static imports match the previous test. The test proves the filter **does not authenticate when the converter creates no token**, though it does not test whether `/api/public` is permitted; that belongs to authorization configuration and requires a MockMvc integration test.

## 9. Distinguishing converter, provider, and authorization failures

When testing custom authentication, many errors manifest as HTTP 401/403, making it easy to draw the wrong conclusion.

| Failure point | Example | How far did execution get? | How to handle |
| --- | --- | --- | --- |
| Missing header | Converter returns `null` | Filter → converter; skips manager | Request is anonymous; authorization/entry point decides |
| Blank/malformed header | Converter throws `BadCredentialsException` | Stops before manager/provider | Failure handler can return 401 |
| Valid header, non-existent key | Provider throws `BadCredentialsException` | Converter → manager → provider | 401 |
| Provider does not support token | `supports() == false`, no other provider | Manager finds no matching provider | Configuration error / `ProviderNotFoundException` |
| Valid credentials | Provider returns authenticated token | Full pipeline | Proceeds to authorization filter |
| Authenticated, insufficient role | `ROLE_CLIENT` accesses `hasRole("ADMIN")` | Provider succeeds, authorization denies | 403 |
| Invalid CSRF token on CSRF-protected POST | CSRF filter blocks request | May stop before custom authentication | 403; do not blame the API key |
| DB/secret-store failure | Provider cannot look up key | Reached provider, infrastructure failed | Handle per system error policy; do not treat as bad credentials |

**Do not return 403 when the client sends an invalid key** simply because the endpoint has a role rule. If the client is not authenticated, the primary branch is authentication failure. Conversely, a valid key lacking the required role must be recognized as authentication success and authorization failure.

When a positive test fails, trace systematically:

1. Did the filter actually run on that URL?
2. Did the converter read the header and create the right token type?
3. Was the manager invoked with that token?
4. Does the provider's `supports()` match that token class?
5. Did the provider return an authenticated principal and authorities?
6. Did the success handler continue the filter chain per contract?
7. Do authorization rules permit those authorities?

A test suite combining converter/provider unit tests, filter delegation tests, and MockMvc integration pinpoints the failing layer much faster than a generic HTTP assertion.

## 10. SecurityContext and when a request counts as authenticated

Once the manager returns a valid authentication, the filter must make that result visible in the security context so downstream `AuthorizationFilter`, controllers, or method security can use it. Built-in filters like `AuthenticationFilter` manage success/failure lifecycles and persist the context according to configuration.

If you write a custom `OncePerRequestFilter` from scratch, you must handle those responsibilities manually: setting and clearing the security context at the right time, choosing a `SecurityContextRepository` when cross-request persistence is needed, handling exceptions via an entry point or failure handler, and ensuring no context leaks from a previous request. This increases the risk of security flaws or lost sessions.

**Never construct an authenticated Authentication by short-circuiting:**

```java
// Incorrect semantics if credentials have not been verified:
Authentication trusted = ApiKeyAuthenticationToken.trusted(
    request.getHeader("X-API-Key"),
    List.of(new SimpleGrantedAuthority("ROLE_ADMIN"))
);
SecurityContextHolder.getContext().setAuthentication(trusted);
```

This snippet both uses the raw API key as the principal and grants a role directly from unverified input. It can cause a test to pass `200 OK` without the provider ever running.

Similarly, a test using:

```java
mockMvc.perform(get("/api/me")
    .with(user("integration-client").roles("CLIENT")))
    .andExpect(status().isOk());
```

can help verify an endpoint requiring `ROLE_CLIENT`, but does not prove `X-API-Key` was read and verified. In HTTP authentication tests, send the header and let the filter invoke the manager/provider.

### 10.1. Sessions and stateless requests

For API keys or Bearer tokens sent on every request, stateless configuration is usually appropriate. Do not assume that one GET request with an API key creates a session that automatically authenticates subsequent requests. If an application intentionally stores authentication in a session, test the specific `SecurityContextRepository` and session strategy. A follow-up request omitting the header must behave according to the application's stateless/session policy.

## 11. When multiple filters or authentication mechanisms coexist

A Spring Security application may simultaneously support form login for browsers, JWT for REST APIs, and a custom API key for partners.

Key principles:

- Use explicit `SecurityFilterChain` beans and request matchers per area; verify which chain is selected before assuming which provider should run.
- A `ProviderManager` can hold multiple providers; each provider must report `supports(...)` accurately.
- If selecting a manager per request/tenant, you can use `AuthenticationManagerResolver<HttpServletRequest>` when the filter supports a resolver, but validate that tenant selection input cannot let a client steer a request to a weaker manager.
- Never register a custom filter twice, such as both as a global Servlet filter and inside the Spring Security chain.
- To handle standard Bearer JWTs, use Resource Server and its decoder/converter classes; do not hand-roll a JWT-parsing filter just for testing.
- Filter order matters: running too late can let authorization block requests before custom authentication is set; running twice can invoke the provider twice.

In particular, `supports(Class<?>)` only inspects the **authentication token class**, not URLs or HTTP methods. URL matching belongs to the filter/chain; provider selection belongs to the manager. Tests should cover both layers.

## 12. Comparison with Reactive WebFlux

In WebFlux, the same concepts map to corresponding reactive contracts:

| Servlet Security | Reactive Security |
| --- | --- |
| `AuthenticationConverter` | `ServerAuthenticationConverter` |
| `AuthenticationManager` | `ReactiveAuthenticationManager` |
| `AuthenticationFilter` | `AuthenticationWebFilter` |
| `AuthenticationProvider` / `ProviderManager` | Verification logic in reactive manager, optionally coordinating multiple managers per configuration |
| `HttpServletRequest` | `ServerWebExchange` |
| Servlet-style `SecurityContextHolder` | `ReactiveSecurityContextHolder` in Reactor Context |
| `MockMvc` | `WebTestClient` |

In Reactive, the converter returns `Mono<Authentication>`. When credentials are absent, it returns `Mono.empty()`; on invalid input, `Mono.error(new BadCredentialsException(...))`; when present, `Mono.just(...)`. The manager returns `Mono<Authentication>` and **must not block** with `block()` on an event-loop thread just to check a key.

Condensed converter example:

```java
import org.springframework.security.authentication.BadCredentialsException;
import org.springframework.security.core.Authentication;
import org.springframework.security.web.server.authentication.ServerAuthenticationConverter;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

class ReactiveApiKeyConverter
        implements ServerAuthenticationConverter {

    @Override
    public Mono<Authentication> convert(ServerWebExchange exchange) {
        var headers =
            exchange.getRequest().getHeaders().get("X-API-Key");

        if (headers == null || headers.isEmpty()) {
            return Mono.empty();
        }

        if (headers.size() != 1
                || headers.get(0).isBlank()) {
            return Mono.error(
                new BadCredentialsException("Invalid API key header")
            );
        }

        return Mono.just(
            ApiKeyAuthenticationToken.presented(headers.get(0))
        );
    }
}
```

A fixture `ReactiveAuthenticationManager` can authenticate non-blockingly:

```java
import java.util.List;
import org.springframework.security.authentication.BadCredentialsException;
import org.springframework.security.authentication.ReactiveAuthenticationManager;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import reactor.core.publisher.Mono;

ReactiveAuthenticationManager manager = authentication ->
    Mono.defer(() -> {
        if (!(authentication instanceof ApiKeyAuthenticationToken)) {
            return Mono.empty();
        }

        if (!"local-test-key-only".equals(
                authentication.getCredentials())) {
            return Mono.error(
                new BadCredentialsException("Invalid API key")
            );
        }

        return Mono.just(
            ApiKeyAuthenticationToken.trusted(
                "integration-client",
                List.of(
                    new SimpleGrantedAuthority("ROLE_CLIENT")
                )
            )
        );
    });
```

This is strictly **in-memory test-data verification logic**. When looking up keys over a real database or network, use a non-blocking Reactive repository or client so you do not block the event loop. Do not copy a blocking-I/O Servlet `AuthenticationProvider` directly into a Reactive pipeline.

### 12.1. Wiring AuthenticationWebFilter

```java
import org.springframework.security.config.web.server.SecurityWebFiltersOrder;
import org.springframework.security.web.server.authentication.AuthenticationWebFilter;

AuthenticationWebFilter filter =
    new AuthenticationWebFilter(manager);

filter.setServerAuthenticationConverter(
    new ReactiveApiKeyConverter()
);

// While building SecurityWebFilterChain:
http.addFilterAt(filter, SecurityWebFiltersOrder.AUTHENTICATION);
```

This illustrates where the converter and reactive manager connect. When building a full WebFlux `SecurityWebFilterChain`, configure the matcher, server authentication entry point / failure / success handlers, and authorization policy; in an API where requests must proceed, the success handler must preserve chain continuation. `AuthenticationWebFilter` uses defaults, yet tests must observe the application's actual HTTP responses rather than inferring from a snippet.

With `WebTestClient`:

- `bindToApplicationContext(...).apply(springSecurity())` tests the Reactive filter chain in memory.
- `bindToServer()` tests HTTP over the network against a real server.
- `mutateWith(mockUser())`, `mockJwt()`, or `mockOAuth2Login()` create mocked authentication to test authorization; they do **not** prove the converter or reactive manager processes real headers.

To verify a custom converter on WebFlux, send requests with the `X-API-Key` header and assert 200/401/403 via `WebTestClient`, alongside unit tests for the converter and manager using `StepVerifier` where needed.

## 13. Testing techniques to avoid false positives

### 13.1. Do not assert only 200

If the filter fails to run while an endpoint is accidentally `permitAll()`, the test still returns 200. Include negative cases **without the header** on protected resources and expect rejection by the entry point. With an invalid key, expect rejection by the provider.

### 13.2. Do not rely solely on @WithMockUser

`@WithMockUser` pre-populates `SecurityContext`. It works for authorization or method security, but does not test a custom mechanism's converter, manager, or provider. Use real headers in requests when verifying a custom filter.

### 13.3. Do not build an authenticated token inside the converter

A converter returning an already-authenticated token with client-supplied roles signals bypassed credential checks. Converter tests should assert `isAuthenticated() == false`; provider tests assert `true` only after verifying the key.

### 13.4. Do not attach a provider to the wrong token class

If `supports()` is wrong, `ProviderManager` can report no provider found even for a valid key. Do not fix it by making the provider support every `Authentication.class` if it only knows how to check API keys. Test `supports(...)` to preserve the boundary between your custom mechanism and Basic/form/JWT.

### 13.5. Do not branch error assertions on arbitrary exception messages

Messages in `BadCredentialsException` may vary by version or handler. For HTTP APIs, verify status codes, response contracts, and security behavior. Avoid returning error payloads containing raw API keys, credential store details, or internal traces.

### 13.6. Do not invoke the provider manually from a controller

A controller calling a provider directly bypasses the filter chain, exception handling, and security context management. For request authentication, let the filter/manager coordinate; to test provider logic, call the provider directly in an intentional **unit test**.

### 13.7. Do not confuse CSRF errors with API key errors

A POST request with CSRF enabled can receive 403 even with a valid API key. When testing custom authentication via POST, supply a valid CSRF token or configure CSRF properly for that endpoint type per policy; never disable CSRF indiscriminately to make a test pass.

### 13.8. Do not assume MockMvc equals networked HTTP

`MockMvc` runs the Servlet filter chain and MVC dispatch inside the JVM. It suffices for testing converter/manager/provider wiring in a Servlet application with filters enabled, but it does not verify TCP connectors, proxies, TLS, or gateways. When those matter, start the server on a test port and use an HTTP client like `WebTestClient.bindToServer()`.

## 14. Complete testing matrix for custom authentication

| Goal | Appropriate test | What to verify |
| --- | --- | --- |
| Missing header | Converter unit test | Returns `null`, manager not called |
| Valid header syntax | Converter unit test | Creates unauthenticated `ApiKeyAuthenticationToken` |
| Blank/duplicate header | Converter unit test | Rejects ambiguous input |
| Provider accepts valid key | Provider unit test | Correct principal, `isAuthenticated=true`, expected authorities |
| Provider rejects invalid key | Provider unit test | `BadCredentialsException` |
| Provider ignores Basic/form tokens | Provider unit test | Accurate `supports(...)` |
| Manager delegates properly | `ProviderManager` + spy unit test | Provider invoked, result returned |
| Filter calls converter/manager | `AuthenticationFilter` + Mockito unit test | `convert()` then `authenticate()` with exact objects |
| Valid API key | `MockMvc` + real filter chain | 200, expected principal in controller |
| Invalid API key | `MockMvc` + real filter chain | 401, controller not reached |
| Missing API key | `MockMvc` + real filter chain | 401 on protected endpoint |
| Authenticated without required role | `MockMvc` + real filter chain | 403 |
| Public endpoint | `MockMvc` + real filter chain | `permitAll()` per policy |
| Authorization only | `@WithMockUser` / `with(user())` | Access permissions, without concluding credential parsing |
| Custom filter on WebFlux | `WebTestClient` + reactive filter chain | Headers, reactive manager, 200/401/403 |
| Real HTTP connector/proxy | HTTP client to test server/gateway | Headers arrive at server and responses cross network |

### Practice exercises

Build an API key mechanism similar to the example and complete the following tasks:

1. Write a converter reading `X-API-Key`. Missing header returns `null`; valid header creates an unauthenticated token; blank header causes an error.
2. Write a provider supporting only `ApiKeyAuthenticationToken`, validating the fixture key and returning principal `integration-client` with `ROLE_CLIENT`.
3. Wire the provider into `ProviderManager`, and the manager plus converter into `AuthenticationFilter`. Verify the filter runs on the right URLs and has proper success/failure handling.
4. Write `MockMvc` tests for 200 with a valid key, 401 with an invalid/missing key, and 403 when an authenticated client accesses a path requiring `ROLE_ADMIN`.
5. Write unit tests proving `converter.convert(...)` returns an unauthenticated token, `provider.supports(...)` is accurate, and the manager calls the provider.
6. Try replacing the request header with `@WithMockUser` and explain why that test **does not prove** the API key mechanism actually works.

**Completion criteria:** Clear evidence exists that the converter **reads the HTTP request**, the manager **receives an untrusted authentication**, the provider **checks credentials and issues trusted authorities**, the filter **feeds the result into the processing flow**, and authorization **still blocks over-privileged access**. When each layer has targeted assertions, the test suite catches wiring mistakes or vulnerabilities in the custom authentication mechanism rather than merely asserting that a controller returns HTTP 200.
