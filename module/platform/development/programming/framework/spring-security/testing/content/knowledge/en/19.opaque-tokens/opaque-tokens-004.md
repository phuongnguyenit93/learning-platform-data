# Limitations of Helpers That Do Not Call the Introspection Endpoint

In Spring Security **Opaque token** testing, two outcomes can look very similar from the outside: a request carrying an authenticated identity returns `200 OK` from the API, or a request actually sends a Bearer token and is verified by the **resource server** through **token introspection**. These two scenarios mean different things.

`spring-security-test` provides `SecurityMockMvcRequestPostProcessors.opaqueToken()` to simulate a `BearerTokenAuthentication`. The helper makes testing scope-based authorization, principal attributes, and controller behavior fast and reliable. However, it **does not send the token to the introspection endpoint** and **does not call `OpaqueTokenIntrospector.introspect()`**. Therefore, a passing test using `with(opaqueToken())` does not prove that an access token is still active, unrevoked, recognized by the authorization server, or holds real scopes.

This lesson belongs to the `SPRING_SECURITY_TESTING` module, where learners verify authentication, authorization, and HTTP protection using `spring-security-test` in Servlet/Reactive applications. The focus here is **MockMvc for Servlet applications**; the end of the lesson compares it with WebTestClient/Reactive to avoid confusing similar helpers.

After studying this lesson, you will be able to:

- Clearly explain what the `opaqueToken()` helper simulates and which steps it skips.
- Choose between testing authorization with a mocked principal and testing the Bearer token flow through `OpaqueTokenIntrospector`.
- Use `MockMvc` to send `Authorization: Bearer ...`, stub introspection results, and verify that `introspect(rawToken)` is invoked.
- Distinguish 401 caused by a rejected token, 403 caused by missing scopes, and 200 when the token is accepted.
- Know when an HTTP stub for the introspection endpoint is needed instead of just mocking a Java interface.

## 1. What is an opaque token and why is introspection needed?

Unlike a JWT that usually contains claims readable and verifiable by a decoder, an **opaque access token** is treated by the resource server as a string that does not self-explain its permissions or status. The resource server needs a trusted source of truth to know whether the token is valid and what permissions it holds. With Spring Security OAuth2 Resource Server, that source is typically an **OAuth 2.0 Token Introspection Endpoint** per RFC 7662.

For example, a client calls the API:

```http
GET /api/me HTTP/1.1
Authorization: Bearer opq-7b9c-client-token
```

The resource server extracts the string `opq-7b9c-client-token` and requests introspection. In a typical implementation, the server sends an HTTP POST to the authorization server, usually with client credentials dedicated to introspection:

```http
POST /oauth2/introspect HTTP/1.1
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <resource-server-client-credentials>

token=opq-7b9c-client-token
```

A response for an active token might look like:

```json
{
  "active": true,
  "sub": "alice",
  "scope": "profile orders.read",
  "client_id": "mobile-app",
  "exp": 1799999999
}
```

A token that is no longer valid may be represented as:

```json
{
  "active": false
}
```

Two details are easy to confuse:

1. The introspection endpoint can return **HTTP 200** with `"active": false`. This **does not mean the API is allowed to return 200**; the resource server must reject that Bearer token.
2. The `Authorization: Bearer ...` header is what the client sends to the resource server. The `Authorization: Basic ...` header in the introspection example is how the **resource server authenticates to the authorization server**. These are two separate connections with two separate purposes.

In a real application, `OpaqueTokenIntrospector` may use HTTP to retrieve active status, subject, scopes, and other attributes. It converts a valid result into an `OAuth2AuthenticatedPrincipal` so Spring Security can build the authentication and perform authorization.

### Flow when a request carries a real Bearer token

```mermaid
sequenceDiagram
    participant C as Client / MockMvc
    participant F as BearerTokenAuthenticationFilter
    participant P as OpaqueTokenAuthenticationProvider
    participant I as OpaqueTokenIntrospector
    participant S as Authorization Server
    participant A as API controller
    C->>F: Authorization: Bearer opq-...
    F->>P: Authenticate token string
    P->>I: introspect(token)
    I->>S: HTTP POST introspection (real implementation)
    alt Token active
        S-->>I: active=true, sub, scope...
        I-->>P: OAuth2AuthenticatedPrincipal
        P-->>F: BearerTokenAuthentication
        F->>A: Authenticated request
        A-->>C: 200, or 403 if missing permissions
    else Token inactive/invalid
        S-->>I: active=false
        I-->>P: Reject token
        P-->>F: Authentication error
        F-->>C: 401 Unauthorized
    end
```

This diagram illustrates a **real introspector implementation performing network communication**. When `OpaqueTokenIntrospector` is a Mockito mock, the arrow from the introspector to the authorization server **does not happen**. When using the `opaqueToken()` helper, the path through `BearerTokenAuthenticationFilter` to the introspector is also skipped.

## 2. What does the `opaqueToken()` helper actually do?

In MockMvc, the familiar syntax is:

```java
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.opaqueToken;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.get;

mockMvc.perform(get("/api/me")
    .with(opaqueToken()));
```

`opaqueToken()` is a **test library request post-processor**. It prepares a mocked authentication with an `OAuth2AuthenticatedPrincipal`, token, and authorities so the request is processed as authenticated. It does not check passwords, send HTTP introspection requests, query `active` status, check revocation, or verify any signatures.

The helper's defaults are convenient for quick tests, but whenever an explicit subject/scope is needed, configure attributes or authorities directly:

```java
mockMvc.perform(get("/api/me")
    .with(opaqueToken()
        .attributes(attrs -> attrs.put("sub", "alice"))));

mockMvc.perform(get("/api/orders")
    .with(opaqueToken()
        .authorities(
            new SimpleGrantedAuthority("SCOPE_orders.read")
        )));
```

These examples set data **directly in the test**. The declared scope is not the result of an authorization server issuing and validating a token. Any 200/403 assertion using these requests is evidence of **authorization with a mocked identity**, not of token introspection capability.

The following table helps choose the right tool:

| Tool | How is authentication created? | Calls `introspect(token)`? | What it can prove |
| --- | --- | --- | --- |
| `with(opaqueToken())` | Attaches a pre-built test `BearerTokenAuthentication` | **No** | Access rules and how the API reads the principal/authorities |
| `with(opaqueToken().authorities(...))` | Attaches a test-chosen authority list | **No** | Allow/deny behavior by scope |
| `@WithMockUser` | Attaches a mocked user, typically `UsernamePasswordAuthenticationToken` | **No** | Rules applied to a mocked user/role |
| `GET ...` + `Authorization: Bearer token` + mock `OpaqueTokenIntrospector` | Filter chain calls the mocked Java interface | **Yes, at the interface level** | 200/401/403 outcomes when the introspector returns a principal or throws an error |
| `GET ...` + Bearer header + real HTTP introspector + local stub server | Filter chain calls real introspector; introspector sends HTTP to stub | **Yes, including HTTP** | URL, method, credentials, body, parsing `active`/scope, and API response |

**Principle:** Choose the test layer according to what you need to verify. The helper is not "wrong"; it intentionally bypasses the introspection flow so authorization tests stay focused and have minimal dependencies.

## 3. Example Servlet API protected by an opaque token

To observe the difference, use a Spring Boot Servlet application with the corresponding dependencies. With Gradle and Spring Boot dependency management:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.boot:spring-boot-starter-security'
    implementation 'org.springframework.boot:spring-boot-starter-oauth2-resource-server'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.security:spring-security-test'
}
```

### 3.1. Security configuration

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class OpaqueApiSecurityConfig {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/api/orders")
                    .hasAuthority("SCOPE_orders.read")
                .requestMatchers("/api/**").authenticated()
                .anyRequest().permitAll()
            )
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS)
            )
            .oauth2ResourceServer(oauth2 -> oauth2
                .opaqueToken(Customizer.withDefaults())
            );

        return http.build();
    }
}
```

`oauth2ResourceServer(...opaqueToken(...))` registers Bearer token authentication via opaque introspection. The application needs an appropriate `OpaqueTokenIntrospector` bean. In production, this bean can be auto-configured by Spring Boot from a URI/credentials or declared by the application. In tests, this bean can be replaced with a mock to control the result without calling an authorization server.

Do not disable the entire security filter chain to make tests pass. The GET requests in this example do not trigger extra CSRF requirements, allowing us to focus on authentication/authorization.

### 3.2. Controller to distinguish identity and scope

```java
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class OpaqueApiController {

    @GetMapping("/api/me")
    String me(Authentication authentication) {
        return authentication.getName();
    }

    @GetMapping("/api/orders")
    String orders() {
        return "orders-visible";
    }
}
```

At `/api/me`, the response body reflects the principal name created by Spring Security. The `/api/orders` endpoint requires `SCOPE_orders.read`, so an authenticated principal lacking that scope is still denied with 403.

## 4. Testing with the helper: 200 does not prove introspection

Use a Spring Boot test with `MockMvc` and `@MockitoBean` to observe whether the introspector is called. `@MockitoBean` is available in Spring Framework 6.2+, typically used from Spring Boot 3.4 onward. For older versions, choose a compatible bean mocking mechanism, such as `@MockBean` when supported.

The following example sets a specific principal, making the body easy to assert:

```java
import java.util.List;
import java.util.Map;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;

import static org.mockito.Mockito.verifyNoInteractions;
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.opaqueToken;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class OpaqueTokenHelperTest {

    @Autowired
    MockMvc mockMvc;

    @MockitoBean
    OpaqueTokenIntrospector introspector;

    @Test
    void helperProvidesIdentityWithoutCallingIntrospector()
            throws Exception {
        OAuth2AuthenticatedPrincipal principal =
            new DefaultOAuth2AuthenticatedPrincipal(
                "alice",
                Map.of("sub", "alice"),
                List.of(
                    new SimpleGrantedAuthority("SCOPE_profile")
                )
            );

        mockMvc.perform(get("/api/me")
                .with(opaqueToken().principal(principal)))
            .andExpect(status().isOk())
            .andExpect(content().string("alice"));

        verifyNoInteractions(introspector);
    }
}
```

The result looks "logged in": `GET /api/me` returns 200 and Alice is the principal. However, `verifyNoInteractions(introspector)` proves that no token verification took place through the introspector. There is no reason to wait for an authorization server, nor any place that checks `active=false`.

This test is still useful for verifying whether the endpoint reads the identity properly. But if an acceptance criterion says "revoked tokens must be blocked," using the helper like this is the **wrong test layer**.

### 4.1. Using the helper to test scope-based permissions

Continuing in the same class, add:

```java
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.opaqueToken;

@Test
void helperMaySimulateAllowedScope() throws Exception {
    mockMvc.perform(get("/api/orders")
            .with(opaqueToken().authorities(
                new SimpleGrantedAuthority("SCOPE_orders.read")
            )))
        .andExpect(status().isOk())
        .andExpect(content().string("orders-visible"));

    verifyNoInteractions(introspector);
}

@Test
void helperMaySimulateInsufficientScope() throws Exception {
    mockMvc.perform(get("/api/orders")
            .with(opaqueToken().authorities(
                new SimpleGrantedAuthority("SCOPE_profile")
            )))
        .andExpect(status().isForbidden());

    verifyNoInteractions(introspector);
}
```

These two tests prove that the `hasAuthority("SCOPE_orders.read")` rule blocks or permits according to the authorities attached to the authentication by the test. They do **not** prove that the introspection endpoint returns the right `scope`, nor do they prove that scopes were extracted and mapped from a real JSON response.

Having the `SCOPE_` prefix on scopes is a common Spring Security convention when converting scopes to authorities. When building principals/authorities manually, tests must use the exact authority required by the application's rules. If the application uses a custom authority converter, adjust the tests to match that contract.

## 5. Testing the real Bearer path through MockMvc and a mock introspector

To test whether the application **actually requests introspection** after receiving a Bearer header, do not use `with(opaqueToken())`. Send the header directly:

```java
mockMvc.perform(get("/api/me")
    .header(HttpHeaders.AUTHORIZATION, "Bearer opaque-active"));
```

When `SecurityFilterChain` has an opaque resource server configured, the filter extracts the token string and passes it through `OpaqueTokenAuthenticationProvider`, which calls `OpaqueTokenIntrospector.introspect(rawToken)`. We can mock the introspector interface to provide deterministic results and inspect the processing path.

### 5.1. Creating a test class for the Bearer flow

Here is a standalone example based on the configuration/controller from section 3. All imports are included so learners can extract this test into a separate class.

```java
import java.util.List;
import java.util.Map;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.HttpHeaders;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;

import static org.hamcrest.Matchers.containsString;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;
import static org.springframework.security.test.web.servlet.response
    .SecurityMockMvcResultMatchers.unauthenticated;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class OpaqueTokenIntrospectionFlowTest {

    @Autowired
    MockMvc mockMvc;

    @MockitoBean
    OpaqueTokenIntrospector introspector;

    @Test
    void activeTokenReachesController() throws Exception {
        String rawToken = "opaque-active";

        OAuth2AuthenticatedPrincipal principal =
            new DefaultOAuth2AuthenticatedPrincipal(
                "alice",
                Map.of("sub", "alice", "active", true),
                List.of(
                    new SimpleGrantedAuthority("SCOPE_orders.read")
                )
            );

        when(introspector.introspect(rawToken)).thenReturn(principal);

        mockMvc.perform(get("/api/me")
                .header(HttpHeaders.AUTHORIZATION,
                        "Bearer " + rawToken))
            .andExpect(status().isOk())
            .andExpect(content().string("alice"));

        verify(introspector).introspect(rawToken);
    }

    @Test
    void revokedOrInactiveTokenIsRejected() throws Exception {
        String rawToken = "opaque-revoked";

        when(introspector.introspect(rawToken))
            .thenThrow(new BadOpaqueTokenException(
                "Token is not active"
            ));

        mockMvc.perform(get("/api/me")
                .header(HttpHeaders.AUTHORIZATION,
                        "Bearer " + rawToken))
            .andExpect(status().isUnauthorized())
            .andExpect(header().string(
                HttpHeaders.WWW_AUTHENTICATE,
                containsString("invalid_token")
            ))
            .andExpect(unauthenticated());

        verify(introspector).introspect(rawToken);
    }

    @Test
    void missingTokenIsRejectedBeforeIntrospection() throws Exception {
        mockMvc.perform(get("/api/me"))
            .andExpect(status().isUnauthorized())
            .andExpect(unauthenticated());

        verifyNoInteractions(introspector);
    }
}
```

**Key takeaways:**

- `activeTokenReachesController` proves that the filter passes the exact token to the introspector and uses the returned principal.
- `revokedOrInactiveTokenIsRejected` proves that `BadOpaqueTokenException` from the introspector causes the API to reject with 401 instead of executing the controller.
- `missingTokenIsRejectedBeforeIntrospection` proves that a request without a Bearer token should not call the introspector; 401 in this case has a different cause from 401 due to a rejected token.

`BadOpaqueTokenException` represents the case where introspection concludes the token is invalid. Do not replace it with an arbitrary `RuntimeException` assuming it will map to the same HTTP 401: failures calling the introspection service, credential misconfigurations, or network errors can be **infrastructure errors** requiring different handling.

### 5.2. Distinguishing an active token without permissions

Having a valid token **does not** mean having permission for every endpoint. For example, `GET /api/orders` requires `SCOPE_orders.read`, while the principal only has `SCOPE_profile`:

```java
@Test
void activeTokenWithoutRequiredScopeGetsForbidden() throws Exception {
    String rawToken = "opaque-without-orders-scope";

    OAuth2AuthenticatedPrincipal principal =
        new DefaultOAuth2AuthenticatedPrincipal(
            "alice",
            Map.of("sub", "alice", "active", true),
            List.of(new SimpleGrantedAuthority("SCOPE_profile"))
        );

    when(introspector.introspect(rawToken)).thenReturn(principal);

    mockMvc.perform(get("/api/orders")
            .header(HttpHeaders.AUTHORIZATION,
                    "Bearer " + rawToken))
        .andExpect(status().isForbidden());

    verify(introspector).introspect(rawToken);
}
```

Two errors to distinguish:

| Context | Authentication | Typical Outcome |
| --- | --- | --- |
| Introspector rejects token (inactive/revoked) | No valid identity created | **401 Unauthorized** |
| Introspector accepts token, but scope is missing | Authenticated, insufficient authorities | **403 Forbidden** |
| Introspector accepts token and scope is present | Authenticated, authorized | **200 OK** |

Both 401 and 403 can be the right response depending on the cause. If a test attaches `opaqueToken().authorities(...)` directly, it only checks authorization; it does not observe whether the introspector accepts or rejects the token.

### 5.3. Why `verify(introspector)` is still not enough to test the HTTP endpoint

In the test above, `@MockitoBean` replaces the real `OpaqueTokenIntrospector`. Mockito returns values directly inside the JVM, so:

```text
MockMvc -> BearerTokenAuthenticationFilter
        -> OpaqueTokenAuthenticationProvider
        -> Mockito mock OpaqueTokenIntrospector
        -> principal / exception
```

This test verifies that **Spring Security invokes the introspector interface and handles the result properly**. It **has not sent an HTTP POST** to the authorization server. `verify(introspector).introspect(rawToken)` confirms the call at the Java layer, not a real HTTP request.

Therefore, do not report "tested introspection endpoint connectivity" based solely on Mockito's `verify()`.

## 6. When do you need to test the HTTP introspection endpoint itself?

If requirements include verifying the URI, client authentication, form request, JSON `active` field, HTTP error codes, or scope propagation, you must use the **real introspector** with a locally running mock authorization server.

An integration test design might include:

1. Starting a local HTTP stub server (e.g., WireMock or MockWebServer) on a dynamic port.
2. Configuring the opaque resource server with an introspection URI pointing to the stub, along with test client credentials.
3. Using the real `OpaqueTokenIntrospector` bean, without replacing it with `@MockitoBean`.
4. Stubbing an `active=true` response with `sub/scope` and an `active=false` response; if needed, also stubbing 401/500 errors or timeouts from the authorization server.
5. Sending requests via `MockMvc` with `Authorization: Bearer ...`.
6. Asserting **both** the API response **and** the HTTP POST record received by the stub.

With Spring Boot, a conceptual opaque resource server configuration looks like:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: http://localhost:18080/introspect
          client-id: resource-server-test
          client-secret: test-secret-only
```

This is an **illustrative configuration**; in real tests, replace the port with the dynamic port provided by the stub server before Spring initializes the context. Do not commit production client secrets into the repository. Property names may be replaced by a custom-configured `OpaqueTokenIntrospector` bean depending on your architecture.

### 6.1. An HTTP contract to observe

For example, the stub server receives a request:

```http
POST /introspect HTTP/1.1
Authorization: Basic <test-client-credentials>
Content-Type: application/x-www-form-urlencoded

token=opaque-active
```

And returns:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active":true,"sub":"alice","scope":"orders.read"}
```

Then, the expected response for `GET /api/orders` is **200 OK** if the real introspector maps `orders.read` to `SCOPE_orders.read` as configured.

In the revoked token case, the stub returns:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active":false}
```

When the API receives that same opaque token in the Bearer header, the expected outcome is typically **401 Unauthorized**. At the same time, the stub must record having received a POST with parameter `token=opaque-revoked`. This is evidence that neither the `opaqueToken()` helper nor a mocked `OpaqueTokenIntrospector` can provide.

In this kind of test, check at a minimum: the POST method, the introspection path, the `token` form field, test-level client credentials, `active` parsing, and principal/authority mapping. Do not claim an HTTP request occurred if the test only stubs the Java interface.

### 6.2. Limitations of integration tests using a local stub

A local stub tests HTTP integration between the application and a simulated server. It still does not prove that the production authorization server issued the token, applies the right revocation rules, or enforces the full expected scope policy. System/end-to-end tests may need a real authorization server in a controlled test environment.

Some systems have introspection caching, retries, timeouts, or circuit breakers. When those features are enabled, the number of HTTP POST calls may differ from the number of API requests. Expecting "every API request always makes exactly one call" must be grounded in the actual cache configuration and behavior, not inferred from a helper or a single passing test.

## 7. Common false claims in tests

### "I used `opaqueToken()`, so the token was introspected"

Incorrect. `opaqueToken()` only creates an authentication. It is analogous to `with(jwt())` when mocking an authenticated JWT or `@WithMockUser` when mocking a user. No introspection request happens.

### "The test returned 200, so the token has not been revoked"

Incorrect when the test uses the helper. A revoked token can still be pre-attached as a principal in a test. If the goal is to test revocation, at a minimum make the introspector return an invalid token state and prove the request is denied.

### "I mocked the introspector and called `verify()`, so I tested the HTTP connection to the IdP"

Not yet. You verified the interface call from Spring Security. That is a valuable integration test for the filter chain, but it bypasses the HTTP client layer and the real endpoint.

### "401 always proves the introspector rejected the token"

No. A 401 can come from a **missing Bearer header**, a malformed header, hitting a different filter chain, or the entry point's policy. Use `verify(introspector).introspect(rawToken)` to distinguish cases that reached the introspector from cases blocked earlier.

### "403 means the opaque token is invalid"

Usually not. In a typical resource server configuration, 403 means authenticated but lacking an authority. Check whether the token was introspected successfully, which scopes the principal has, and what the rule requires.

### "Mocking a principal with a scope tests scope mapping from the response"

No. When the helper passes `SCOPE_orders.read` directly onto the authentication, parsing `scope` from the JSON introspection response does not occur. Testing this mapping requires the real introspector or dedicated unit tests for the application's conversion logic.

## 8. A test matrix that cleanly separates layers

| Test Case | Request / Data Setup | Introspector interface called? | HTTP introspection endpoint called? | Meaning |
| --- | --- | --- | --- | --- |
| Authorization for `orders.read` | `with(opaqueToken().authorities(...))` | No | No | Rule allows the right authority |
| Authorization when scope is missing | `with(opaqueToken())` with unsuitable authority | No | No | Rule returns 403 |
| Active token, mocked interface | Bearer header + mock returns principal | Yes | No | Filter/provider uses the returned principal |
| Inactive token, mocked interface | Bearer header + `BadOpaqueTokenException` | Yes | No | Resource server rejects with 401 |
| Missing Bearer header | Unauthenticated request | No | No | Entry point blocks the request |
| Active token, HTTP stub | Bearer header + real introspector + stub `active=true` | Yes | Yes, to stub | Request/parsing/authorization work together |
| Revoked token, HTTP stub | Bearer header + real introspector + stub `active=false` | Yes | Yes, to stub | Verifies 401 when HTTP introspection reports inactive |
| Active token on real IdP | Bearer header + end-to-end integration | Yes | Yes, to IdP | System test under real policy |

These cases do not replace one another. A test suite should use the helper for most authorization variants, keep a small group testing Bearer authentication, and include a few HTTP introspection integration tests when the system depends on that connection.

## 9. Notes on the Spring Security filter chain and Reactive

### 9.1. Ensure MockMvc is running filters

With standard `@SpringBootTest` and `@AutoConfigureMockMvc`, requests go through the Servlet filters. If you build `MockMvc` manually from `WebApplicationContext`, you must apply Spring Security:

```java
import static org.springframework.security.test.web.servlet.setup
    .SecurityMockMvcConfigurers.springSecurity;

MockMvc mockMvc = MockMvcBuilders
    .webAppContextSetup(webApplicationContext)
    .apply(springSecurity())
    .build();
```

If you use `standaloneSetup(controller)` without integrating security filters, or `@AutoConfigureMockMvc(addFilters = false)`, a test sending a Bearer header may call the controller directly without introspecting the token. A minimal sanity check is: a request **without a token** to a protected resource must be blocked.

With multiple `SecurityFilterChain` beans, check the matchers and chain order: the tested endpoint must match the chain that enables `oauth2ResourceServer(...opaqueToken(...))`. If it enters a form-login or JWT chain, the error format and called introspector will differ.

### 9.2. Equivalent in WebFlux and WebTestClient

For Spring Security Reactive, `SecurityMockServerConfigurers.mockOpaqueToken()` from `spring-security-test` serves the same purpose: creating a mocked authentication in `WebTestClient` to test access permissions. This Reactive helper also **does not mean the introspection endpoint was called**.

If you want to test the real opaque-token flow in Reactive, send a Bearer header to a `WebTestClient` wired with the appropriate security filter chain and use `ReactiveOpaqueTokenIntrospector` (mock interface or real implementation depending on the goal). Do not take a conclusion from a Servlet test to claim WebFlux calls the same Java interface, because Servlet's `OpaqueTokenIntrospector` and Reactive's `ReactiveOpaqueTokenIntrospector` are two separate contracts.

### 9.3. Avoid confusing opaque token helpers with JWT helpers

`with(jwt())` creates a mocked JWT authentication; `with(opaqueToken())` creates a mocked opaque-token authentication. Both are useful in authorization tests and both skip actual token verification. If an application has both JWT and opaque resource servers on different chains, requests must hit the right mechanism to test `JwtDecoder` or `OpaqueTokenIntrospector` accordingly.

## 10. Comprehensive practice exercise

Suppose you need to ensure `/api/orders` only allows active tokens with the `orders.read` scope. Build three test types with distinct goals:

1. **Authorization:** Using `with(opaqueToken().authorities(new SimpleGrantedAuthority("SCOPE_orders.read")))` returns 200; omitting the scope returns 403. After each check, verify the introspector was not called.
2. **Authentication through the filter chain:** Send `Authorization: Bearer opaque-active`; stub `introspector.introspect(...)` to return a principal containing `SCOPE_orders.read` and verify 200. For `opaque-revoked`, stub it to throw `BadOpaqueTokenException` and verify 401 along with a Bearer challenge containing `invalid_token`. Verify Mockito received the exact token string.
3. **HTTP introspection communication:** Use the real introspector with a local stub server; return `active=true` and `active=false`, verify the API's 200/401 responses, and confirm the stub received POST requests with `token`, client credentials, and properly handled JSON.

Run a control test by omitting the Bearer header. When the protected endpoint returns 401 **even though the introspector was never called**, you will clearly see why you should not rely on an HTTP 401 assertion alone to conclude "failed introspection was tested."

**Completion criteria:** Learners can run a `with(opaqueToken())` test returning 200 while `verifyNoInteractions(introspector)` still holds; write a Bearer header test that actually invokes `introspect(rawToken)`; and explain why even the second test does not prove an **HTTP request to the introspection endpoint** occurred when using a Mockito mock. Those three pieces of evidence clearly separate the scopes of the helper, the filter/provider, and HTTP integration.
