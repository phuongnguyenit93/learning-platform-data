# Verifying Both the Rejection Response and That Business Logic Was Not Invoked

An API returning **401 Unauthorized** or **403 Forbidden** does not automatically prove that a dangerous request was blocked before mutating data. Under certain misconfigurations, business code can run before an error is translated into an HTTP response. Security tests therefore need two independent assertions: **the right rejection response** and **that the protected business operation was never invoked**.

This lesson belongs to the **JWT and Real Tokens** chapter of the **SPRING_SECURITY_TESTING** module. The module aims to verify authentication, authorization, and HTTP protection on Servlet and Reactive using `spring-security-test`, `MockMvc`, `WebTestClient`, SecurityContext, and mocked or real JWT/OAuth2/OIDC tokens. Here we focus on Spring Security Servlet: sending a **real signed JWT** in the `Authorization: Bearer` header, decoding it with a real `JwtDecoder`, and using `MockMvc` and Mockito to verify the entire rejection behavior. At the end, we contrast this with WebFlux.

## 1. Two Distinct Questions in a Rejection Test

Suppose an API accepts orders via `POST /api/orders`. Only accounts with the `SCOPE_orders.write` authority may place an order. When a token is invalid or lacks permissions, a good test must answer:

1. **Did HTTP reject it properly?** Unauthenticated requests should typically receive `401`; authenticated users lacking permissions should receive `403`.
2. **Was business logic actually blocked?** `OrderService.place(...)` must not execute, preventing unintended order creation or downstream commands.

Example of an incomplete test case:

```java
mvc.perform(post("/api/orders")
        .header("Authorization", "Bearer " + tokenThieuQuyen)
        .contentType(MediaType.APPLICATION_JSON)
        .content("{\"sku\":\"BOOK-1\",\"quantity\":2}"))
    .andExpect(status().isForbidden());
```

This snippet checks only the HTTP output. It does not verify that `OrderService` was never called. Conversely, calling only `verifyNoInteractions(orderService)` does not prove the system returned the right `401` or `403`, or that the response included the appropriate bearer token headers.

The target test should follow this structure:

```java
mvc.perform(/* request that must be rejected */)
    .andExpect(status().isForbidden());

verifyNoInteractions(orderService);
```

With **JWT and real tokens**, add one more condition: the token goes through the bearer filter and is verified by the real decoder, rather than attaching a mock `Authentication` directly to the request.

### Distinguishing 401 and 403

| Request State | Meaning | Typical Response |
| --- | --- | --- |
| No bearer token when endpoint requires authentication | Unauthenticated | `401 Unauthorized` |
| Token with altered signature or signed with another key | Authentication failed | `401 Unauthorized` |
| Expired token, not-yet-valid token, or wrong configured issuer | Authentication failed | `401 Unauthorized` |
| Valid token lacking `SCOPE_orders.write` | Authenticated, insufficient permission | `403 Forbidden` |
| Valid token carrying `SCOPE_orders.write` | Allowed to reach controller | Business response, e.g., `201 Created` |

Exact outcomes depend on `AuthenticationEntryPoint`, `AccessDeniedHandler`, and application policy; the table above describes Spring Security OAuth2 Resource Server defaults for bearer APIs.

## 2. Request Path: Filters Must Block Before the Controller

In a Servlet application using Spring Security Resource Server, the simplified flow is:

```mermaid
flowchart TD
    A[MockMvc: POST /api/orders with Bearer JWT] --> B[BearerTokenAuthenticationFilter]
    B --> C[JwtAuthenticationProvider]
    C --> D[JwtDecoder: signature and claims]
    D --> E{JWT valid?}
    E -- No --> F[401 Unauthorized]
    E -- Yes --> G[JWT to Authentication and authorities]
    G --> H{Has SCOPE_orders.write?}
    H -- No --> I[403 Forbidden]
    H -- Yes --> J[OrderController]
    J --> K[OrderService.place]
    K --> L[201 Created]
```

The goal in the `401` and `403` branches is **never reaching `OrderService.place`**. The security layer must decide before order-placing business code runs.

`jwt()` in `spring-security-test` is very useful for fast policy checks, yet it typically pre-builds a `JwtAuthenticationToken` for the request. It does not prove that the bearer filter actually decodes and verifies token signatures. To test **real tokens**, send a three-part JWT string in the `Authorization` header and use a real `JwtDecoder` configured with a **test public key**.

> A real signed JWT in this lesson is a token signed with a locally generated test key. It is neither a user token nor a key from a real identity provider. Only claims and signatures accepted by the configured decoder are valid in this test scenario.

## 3. Sample Application: Protected Order-Creation Endpoint

The example uses Java 17+, Spring Boot 3.x with Spring Security 6.x, `spring-boot-starter-web`, `spring-boot-starter-oauth2-resource-server`, `spring-boot-starter-test`, and `spring-security-test`. `@MockitoBean` APIs belong to Spring Framework 6.2+/Spring Boot 3.4+; projects on older versions may need the corresponding `@MockBean`.

Defining the business contract and controller:

```java
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

record OrderRequest(String sku, int quantity) {}
record OrderReceipt(String id) {}

interface OrderService {
    OrderReceipt place(String sku, int quantity);
}

@RestController
@RequestMapping("/api/orders")
class OrderController {
    private final OrderService orderService;

    OrderController(OrderService orderService) {
        this.orderService = orderService;
    }

    @PostMapping
    ResponseEntity<OrderReceipt> place(@RequestBody OrderRequest request) {
        OrderReceipt receipt =
                orderService.place(request.sku(), request.quantity());
        return ResponseEntity.status(HttpStatus.CREATED).body(receipt);
    }
}
```

In a real application, `OrderService` has an implementation calling a database or downstream system. In the tests below, `@MockitoBean` supplies a mock at the business boundary so we can cleanly observe whether the method was invoked. When integrating into an existing project, mock the service that the controller actually calls.

Security configuration dedicated to the `/api/**` endpoints:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class OrderApiSecurity {

    @Bean
    @Order(1)
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        return http
            .securityMatcher("/api/**")
            .csrf(csrf -> csrf.disable())
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.POST, "/api/orders")
                    .hasAuthority("SCOPE_orders.write")
                .anyRequest().authenticated()
            )
            .oauth2ResourceServer(oauth2 -> oauth2
                .jwt(jwt -> { })
            )
            .build();
    }
}
```

Here:

- `securityMatcher("/api/**")` scopes this chain to the API, handy when the app also uses form login on another chain.
- `hasAuthority("SCOPE_orders.write")` matches the exact authority produced by the default `JwtGrantedAuthoritiesConverter` from the `orders.write` scope.
- `SessionCreationPolicy.STATELESS` fits a per-request bearer token model.
- `.oauth2ResourceServer(...jwt...)` enables bearer extraction and `JwtDecoder`.
- `csrf.disable()` in the example **applies solely to a pure bearer API that does not rely on browser cookies/sessions**. If endpoints support cookies or browser-automatic credentials, evaluate CSRF separately; never disable it app-wide just to get past a CSRF `403` in tests.

Before interpreting a `403` as a missing scope, verify the request **was not rejected earlier by CSRF**. If CSRF is enabled, a POST lacking a CSRF token can return `403` before the JWT is ever checked. Comparing headers and authentication checks across test cases helps separate the causes.

## 4. Generating RS256-Signed JWTs with Test Keys and Real Decoding

To test tampered signatures, expired tokens, and wrong issuers, we need a **test RSA key pair** and a real `NimbusJwtDecoder`. The decoder trusts only this pair's public key; `NimbusJwtEncoder` signs tokens with the private key. Keys are generated in memory when tests start—never commit production keys or sensitive tokens to the repository.

The following `@TestConfiguration` supplies both the encoder for minting test JWTs and the decoder used by Resource Server. If your application already defines a `JwtDecoder` bean, marking the test bean `@Primary` prioritizes the test decoder for type-based autowiring; verify whether your app uses any named-bean wiring or inline decoder construction.

```java
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.NoSuchAlgorithmException;
import java.security.interfaces.RSAPrivateKey;
import java.security.interfaces.RSAPublicKey;

import com.nimbusds.jose.jwk.JWKSet;
import com.nimbusds.jose.jwk.RSAKey;
import com.nimbusds.jose.jwk.source.ImmutableJWKSet;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Primary;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.oauth2.jwt.JwtEncoder;
import org.springframework.security.oauth2.jwt.JwtValidators;
import org.springframework.security.oauth2.jwt.NimbusJwtDecoder;
import org.springframework.security.oauth2.jwt.NimbusJwtEncoder;

@TestConfiguration(proxyBeanMethods = false)
class JwtTestKeys {
    static final String ISSUER = "https://issuer.test.example";
    private static final KeyPair TRUSTED_KEYS = newRsaKeyPair();

    @Bean
    @Primary
    JwtDecoder testJwtDecoder() {
        NimbusJwtDecoder decoder = NimbusJwtDecoder
            .withPublicKey((RSAPublicKey) TRUSTED_KEYS.getPublic())
            .build();
        decoder.setJwtValidator(
            JwtValidators.createDefaultWithIssuer(ISSUER));
        return decoder;
    }

    @Bean
    JwtEncoder testJwtEncoder() {
        return encoderFor(TRUSTED_KEYS);
    }

    static JwtEncoder encoderFor(KeyPair keys) {
        RSAKey jwk = new RSAKey.Builder((RSAPublicKey) keys.getPublic())
            .privateKey((RSAPrivateKey) keys.getPrivate())
            .keyID("test-rsa-key")
            .build();
        return new NimbusJwtEncoder(
            new ImmutableJWKSet<>(new JWKSet(jwk)));
    }

    static KeyPair newRsaKeyPair() {
        try {
            KeyPairGenerator generator = KeyPairGenerator.getInstance("RSA");
            generator.initialize(2048);
            return generator.generateKeyPair();
        } catch (NoSuchAlgorithmException exception) {
            throw new IllegalStateException(exception);
        }
    }
}
```

The JWT generation uses Spring Security's `JwtClaimsSet` and `JwsHeader`:

```java
import java.time.Instant;

import org.springframework.security.oauth2.jose.jws.SignatureAlgorithm;
import org.springframework.security.oauth2.jwt.JwtClaimsSet;
import org.springframework.security.oauth2.jwt.JwtEncoder;
import org.springframework.security.oauth2.jwt.JwtEncoderParameters;
import org.springframework.security.oauth2.jwt.JwsHeader;

// Utility method placed inside the test class in the next section.
private String signedToken(JwtEncoder signer, String issuer, String scope,
                           Instant issuedAt, Instant expiresAt) {
    JwtClaimsSet claims = JwtClaimsSet.builder()
        .issuer(issuer)
        .subject("alice-42")
        .issuedAt(issuedAt)
        .expiresAt(expiresAt)
        .claim("scope", scope)
        .build();

    JwsHeader header = JwsHeader.with(SignatureAlgorithm.RS256)
        .keyId("test-rsa-key")
        .build();

    return signer.encode(JwtEncoderParameters.from(header, claims))
        .getTokenValue();
}
```

The token returned by this helper is a **compact JWS JWT** with three segments: `base64url(header).base64url(payload).base64url(signature)`. With a real `JwtDecoder`, you cannot modify `scope` or `exp` in the payload after signing and still have it accepted: modifying content breaks the signature.

Across test cases:

- **Valid:** signed with `TRUSTED_KEYS`, exact issuer, future `exp`, and `scope: "orders.write"`.
- **Insufficient permission:** validly signed and unexpired, but `scope: "orders.read"`.
- **Expired:** validly signed, but `exp` far in the past, beyond validator clock skew.
- **Wrong issuer:** validly signed, but `iss` differs from the issuer accepted by the decoder.
- **Invalid signature:** signed with a different RSA key pair; decoder trusts only the original public key so it must reject.

## 5. MockMvc: Testing Each Rejection Branch and Verifying OrderService Is Never Called

Place the code below inside the same Spring Boot test class and import `JwtTestKeys`. `@AutoConfigureMockMvc` creates `MockMvc` wired with the application context's Spring Security filters; requests send real bearer headers and **do not** use `.with(jwt())` to inject a pre-built `Authentication`.

```java
import java.time.Instant;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Import;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.security.oauth2.jwt.JwtEncoder;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;

import static org.hamcrest.Matchers.containsString;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
@Import(JwtTestKeys.class)
class RealJwtRejectionTest {
    private static final String BODY =
        "{\"sku\":\"BOOK-1\",\"quantity\":2}";

    @Autowired MockMvc mvc;
    @Autowired JwtEncoder testJwtEncoder;
    @MockitoBean OrderService orderService;

    private String validToken(String scope) {
        Instant now = Instant.now();
        return signedToken(testJwtEncoder, JwtTestKeys.ISSUER, scope,
                           now.minusSeconds(10), now.plusSeconds(600));
    }

    // Paste the full signedToken(...) method from section 4 into this class.

    @Test
    void missingBearer_returns401_andDoesNotCallBusiness() throws Exception {
        mvc.perform(post("/api/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content(BODY))
            .andExpect(status().isUnauthorized())
            .andExpect(header().string(HttpHeaders.WWW_AUTHENTICATE,
                                       containsString("Bearer")));

        verifyNoInteractions(orderService);
    }

    @Test
    void insufficientScope_returns403_andDoesNotCallBusiness()
            throws Exception {
        String token = validToken("orders.read");

        mvc.perform(post("/api/orders")
                .header(HttpHeaders.AUTHORIZATION, "Bearer " + token)
                .contentType(MediaType.APPLICATION_JSON)
                .content(BODY))
            .andExpect(status().isForbidden())
            .andExpect(header().string(HttpHeaders.WWW_AUTHENTICATE,
                                       containsString("insufficient_scope")));

        verifyNoInteractions(orderService);
    }

    @Test
    void expiredJwt_returns401_andDoesNotCallBusiness() throws Exception {
        Instant now = Instant.now();
        String expired = signedToken(testJwtEncoder, JwtTestKeys.ISSUER,
            "orders.write", now.minusSeconds(1200), now.minusSeconds(600));

        mvc.perform(post("/api/orders")
                .header(HttpHeaders.AUTHORIZATION, "Bearer " + expired)
                .contentType(MediaType.APPLICATION_JSON)
                .content(BODY))
            .andExpect(status().isUnauthorized());

        verifyNoInteractions(orderService);
    }

    @Test
    void wrongIssuer_returns401_andDoesNotCallBusiness() throws Exception {
        Instant now = Instant.now();
        String wrongIssuer = signedToken(testJwtEncoder,
            "https://other-issuer.test.example", "orders.write",
            now.minusSeconds(10), now.plusSeconds(600));

        mvc.perform(post("/api/orders")
                .header(HttpHeaders.AUTHORIZATION, "Bearer " + wrongIssuer)
                .contentType(MediaType.APPLICATION_JSON)
                .content(BODY))
            .andExpect(status().isUnauthorized());

        verifyNoInteractions(orderService);
    }

    @Test
    void wrongSignature_returns401_andDoesNotCallBusiness()
            throws Exception {
        JwtEncoder untrustedSigner = JwtTestKeys.encoderFor(
            JwtTestKeys.newRsaKeyPair());
        Instant now = Instant.now();
        String foreignSignature = signedToken(untrustedSigner,
            JwtTestKeys.ISSUER, "orders.write",
            now.minusSeconds(10), now.plusSeconds(600));

        mvc.perform(post("/api/orders")
                .header(HttpHeaders.AUTHORIZATION,
                        "Bearer " + foreignSignature)
                .contentType(MediaType.APPLICATION_JSON)
                .content(BODY))
            .andExpect(status().isUnauthorized());

        verifyNoInteractions(orderService);
    }
}
```

The methods in the sample class require **the complete `signedToken(...)` helper from section 4** and its imports. When copying into a project, match the exact issuer, signing algorithm, authority names, and security matchers of the code under test.

### Why Does `verifyNoInteractions` Fit This Goal?

Mockito's `verifyNoInteractions(orderService)` asserts that the mock **received zero method invocations** during the test. If the controller enters `OrderService.place(...)` before failing, this assertion fails even if the final HTTP response is `401` or `403`. In Spring Boot tests, mocks managed by `@MockitoBean` are typically reset between test methods, keeping verification scoped to each test's request.

If you only want to guard against one specific operation, you can write:

```java
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;

verify(orderService, never()).place("BOOK-1", 2);
```

This proves only that **the exact call with those two arguments** did not occur. Another call such as `place("BOOK-2", 2)` could still slip through. If the safety requirement is *never invoke order placement with any arguments*, use:

```java
import static org.mockito.ArgumentMatchers.anyInt;
import static org.mockito.ArgumentMatchers.anyString;

verify(orderService, never()).place(anyString(), anyInt());
```

`verifyNoInteractions` is stronger: it guarantees no method on the mock was called at all. Pick what fits your business contract; if the service exposes benign read methods legitimately called prior to rejection, verify only that **no state-mutating operation** ran.

## 6. Positive Control: Authorized Tokens Must Actually Invoke Business Logic

A test suite containing only rejection tests can stay green if you accidentally configure **deny all requests**. Therefore, you need a positive control with a real signed, unexpired JWT carrying the right issuer and the `orders.write` scope.

Add the following method **to the same `RealJwtRejectionTest` class**:

```java
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoMoreInteractions;
import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;

@Test
void validWriteScope_returns201_andCallsBusinessOnce() throws Exception {
    String token = validToken("orders.write");
    when(orderService.place("BOOK-1", 2))
        .thenReturn(new OrderReceipt("order-100"));

    mvc.perform(post("/api/orders")
            .header(HttpHeaders.AUTHORIZATION, "Bearer " + token)
            .contentType(MediaType.APPLICATION_JSON)
            .content(BODY))
        .andExpect(status().isCreated())
        .andExpect(jsonPath("$.id").value("order-100"));

    verify(orderService, times(1)).place("BOOK-1", 2);
    verifyNoMoreInteractions(orderService);
}
```

This case combines **authorization granted** with **business logic invoked exactly once**. A `201` alone does not prove the service was called, as a controller could return static data; `verify(..., times(1))` proves it. Conversely, seeing the service invoked is not enough to prove the API built the right HTTP response for the client; assert both `201` and the response payload.

With these controls in place, you obtain a clear behavior matrix:

| Scenario | Response | `OrderService.place(...)` |
| --- | --- | --- |
| No bearer token | `401` | Not invoked |
| JWT signed with foreign key | `401` | Not invoked |
| Expired JWT | `401` | Not invoked |
| JWT with wrong issuer | `401` | Not invoked |
| Valid JWT, `scope=orders.read` | `403` | Not invoked |
| Valid JWT, `scope=orders.write` | `201` | Invoked exactly once |

## 7. Interpreting Rejections for the Right Root Cause

To confirm a test genuinely verifies JWTs, do not look solely at `401` or `403`. Before drawing conclusions, check these points:

| Check | Common Discrepancy | How to Catch It |
| --- | --- | --- |
| Filter chain | Test builds `MockMvc` without applying Spring Security filters | Use `@AutoConfigureMockMvc` or `springSecurity()` when configuring manually |
| Token type | `.with(jwt())` pre-builds `Authentication` | Send `Authorization: Bearer <JWS>` header with real `JwtDecoder` |
| CSRF | POST returns `403` for missing CSRF despite valid token scopes | Check CSRF config and verify token authenticated before blaming missing scope |
| Policy | `hasAuthority` uses a different prefix from scope mapping | Match `SCOPE_orders.write` against `scope: "orders.write"` |
| Signature | Tampered token payload still passes test | Ensure the real decoder uses a trusted public key |
| Issuer/expiry | Decoder lacks required validators | Configure and test `JwtValidators.createDefaultWithIssuer(...)` |
| Response | Controller catches error and returns `403` after service already ran | Add `verifyNoInteractions` or check side-effecting operations |
| Multiple chains | Request hits a chain other than the JWT chain | Check `securityMatcher`, `@Order`, and endpoint matching |

### Should You Assert `WWW-Authenticate`?

With OAuth2 Bearer Tokens, the `WWW-Authenticate` header tells clients Bearer authentication applies. When a JWT is invalid, `401` responses typically include `Bearer` with error details such as `invalid_token`; when authenticated but lacking permissions, `403` typically includes `insufficient_scope`. Asserting **a meaningful substring of the header** is more resilient than copying the entire error message string, which can vary across versions.

Example:

```java
.andExpect(status().isUnauthorized())
.andExpect(header().string(HttpHeaders.WWW_AUTHENTICATE,
                           containsString("Bearer")));
```

Never require responses to echo back the token itself or sensitive details. HTTP status codes and challenge headers serve clients, while authentication details belong in secure server logs.

### Why Must Expired Tokens Be Far Enough in the Past?

`JwtTimestampValidator` may allow a clock-skew tolerance between issuer and verifier. Setting `exp` only a couple of seconds in the past can make tests flaky or pass unexpectedly. The example uses `now.minusSeconds(600)` to clear common leeway windows, cleanly exercising the `401` expired-token branch.

### Boundaries of a Test That Verifies No Service Calls

Mockito verifies **invocations on the mock**, which does not by itself prove the entire database, message broker, or external service stayed untouched. In real applications, place mocks/spies at the exact side-effecting boundary you need to protect (mutating service, repository, or event publisher). If alternative code paths can write data without going through that mock, add integration tests observing the DB or emitted events.

Especially with **method security** such as `@PreAuthorize` on a service method, the proxy invocation happens before the method body is blocked. In that case, `verifyNoInteractions` on the wrong mock/proxy can misreport whether mutating logic ran. The pattern in this lesson applies **HTTP authorization in the filter chain before the controller**. When testing method security, observe the side-effecting collaborator *inside* the protected method.

## 8. Mutation Checks: Catching Broken Security Configurations

To evaluate the real strength of your assertions, you can deliberately introduce temporary faults **only in a local test/practice branch**, re-run the suite, and revert:

1. **Remove `hasAuthority("SCOPE_orders.write")`:** the insufficient-scope test must fail; if the service gets called, `verifyNoInteractions` highlights the concrete risk.
2. **Temporarily accept any JWT without signature verification:** invalid-signature or wrong-issuer cases must fail; if tests stay green, requests may not be traversing the intended decoder.
3. **Change policy to `denyAll()`:** all rejection tests may stay green, while the `201` positive control and `verify(...times(1))` must fail.
4. **Have the controller call `orderService.place(...)` before returning `403`:** standalone HTTP assertions may still pass, while `verifyNoInteractions` must fail.
5. **Change `scope` from `orders.write` to `orders.read`:** the token remains validly signed, and `403` is the proper authorization outcome.

The goal is not to break production, of course, but to confirm tests turn red whenever a guaranteed security property is violated.

## 9. Comparing with WebFlux and WebTestClient

Reactive applications do not use Servlet's `MockMvc` and synchronous `JwtDecoder`. Their equivalents are `WebTestClient`, `SecurityWebFilterChain`, `ReactiveJwtDecoder`, and WebFlux web filters. With real signed JWTs, configure `NimbusReactiveJwtDecoder` to trust the test public key, and send the `Authorization: Bearer` header via a `WebTestClient` bound to the application context with its security chain.

Skeleton example of a rejection case on Reactive (assuming `webTestClient`, `realSignedTokenWithoutScope`, and `orderService` are wired in the WebFlux test):

```java
import static org.mockito.Mockito.verifyNoInteractions;

webTestClient.post()
    .uri("/api/orders")
    .headers(headers -> headers.setBearerAuth(realSignedTokenWithoutScope))
    .bodyValue(new OrderRequest("BOOK-1", 2))
    .exchange()
    .expectStatus().isForbidden();

verifyNoInteractions(orderService);
```

The principle matches Servlet: **the rejection status** and **the business collaborator never being called** are two separate assertions. With asynchronous processing, if writes are scheduled outside the reactive chain or on another scheduler, synchronize or complete the pipeline properly before verifying, or use appropriate signal/state observation tools. Reactive testing's `mockJwt()` speeds up permission tests, yet likewise does not prove real JWT signature decoding.

## 10. Hands-On Exercise and Completion Criteria

Extend the sample API with a `POST /api/refunds` endpoint requiring `SCOPE_refunds.write`. Use a `RefundService.issueRefund(...)` collaborator representing refund creation, then write:

1. No bearer token -> `401`, zero interactions on `RefundService`.
2. Valid JWT carrying only `orders.write` -> `403`, zero interactions on `RefundService`.
3. JWT whose payload was altered after signing -> `401`, zero interactions on `RefundService`.
4. Properly signed JWT with matching issuer, unexpired, and `refunds.write` -> success status per contract, `issueRefund(...)` called exactly once.
5. Properly signed JWT whose `exp` is far in the past -> `401`, zero interactions.

When running the tests, verify both **permitted cases** and **rejected cases**. If `.with(jwt())` is used anywhere, state clearly that the test mocks the security context; to verify real signed tokens, include cases sending Bearer JWS strings through the real decoder.

**Completion criteria:** You can explain the difference between `401` and `403`, generate and sign JWTs with test keys, verify signature/expiration/issuer through a real `JwtDecoder`, assert responses with `MockMvc`, and use Mockito to prove that rejected branches **never invoke side-effecting business methods**. On the permitted branch, prove business logic is invoked the exact expected number of times alongside the matching HTTP response.

### References

- [Spring Security — OAuth 2.0 Resource Server JWT](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html): JWT decoding, validators, and scope-to-authority conversion.
- [Spring Security — Testing OAuth 2.0 with MockMvc](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html): scope and limits of the `jwt()` request post-processor.
- [Spring Security — Servlet Authorization](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html): checking permissions before requests reach controllers.
- [Mockito — Verification](https://site.mockito.org/): `verifyNoInteractions`, `never`, `times`, and `verifyNoMoreInteractions`.
