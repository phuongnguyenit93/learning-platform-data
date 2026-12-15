# Authentication Manager in Spring Security for HMAC Request Authentication

## 1. What Problem Does AuthenticationManager Solve?

In Spring Security, an HTTP request passes through the **SecurityFilterChain** before reaching a controller. For HMAC authentication, the filter receives fields such as key ID, timestamp, nonce, and signature, yet the filter itself should not contain all the logic for locating secrets, checking credential state, building canonical requests, and evaluating replay. Spring Security provides the **AuthenticationManager** interface to execute authentication decisions under a unified contract:

~~~java
public interface AuthenticationManager {
    Authentication authenticate(Authentication authentication)
        throws AuthenticationException;
}
~~~

The input is an **untrusted** `Authentication` object. The output on success is an authenticated `Authentication` containing a server-determined principal and authorities. On failure, the authentication mechanism throws an `AuthenticationException`. `AuthenticationManager` is the interface; `ProviderManager` is a common implementation that delegates to a list of `AuthenticationProvider`s.

For the **SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION** module, we need to authenticate HTTP requests using a shared secret and a clearly defined canonical request: method, URI, selected headers, and body/body digest. Beyond a valid HMAC, the system must verify the timestamp, nonce against replay, credential state during key rotation, client/tenant relationships, and consistency across proxies/gateways. `AuthenticationManager` places those **authentication** steps into a testable, reusable pipeline, while **authorization** still checks endpoint permissions after authentication succeeds.

### Business Example

The `POST /api/hmac/payments` API is called by Partner A using key ID `partner-a-k4`. The partner generates an `HmacSHA256` signature with K4 over the canonical request per contract. The server needs to know:

1. Which key ID, client/tenant, timestamp, and nonce does the request claim?
2. Does credential `partner-a-k4` exist, belong to the right partner, and remain ACTIVE?
3. Did the server reconstruct **the exact signed bytes**, or were they rewritten by a gateway?
4. Does the HMAC match the secret for that exact key ID?
5. Is the timestamp still within the acceptance window and is the nonce unused?
6. If authentication succeeds, is Partner A permitted to create this payment?

Questions 1–5 belong to the authentication pipeline. Question 6 belongs to business authorization. A request with a valid HMAC signature **does not automatically have permission** to call every API.

## 2. Spring Security Components to Distinguish

| Component | Role in the HMAC Solution |
| --- | --- |
| `SecurityFilterChain` | Selects and runs the filter set matching the HTTP path |
| `OncePerRequestFilter` | Adapter that extracts data from `HttpServletRequest`, invokes the manager, and binds the authentication result |
| `Authentication` | Unauthenticated input token and authenticated result object |
| `AuthenticationManager` | Interface that accepts a token and decides authentication |
| `ProviderManager` | Delegates the request to a provider supporting that token type |
| `AuthenticationProvider` | Executes a specific authentication method; here, HMAC request authentication |
| `SecurityContextHolder` | Holds the `SecurityContext` for the active processing thread |
| `AuthenticationEntryPoint` | Generates the HTTP response for authentication failure/absence, typically 401 |
| `AuthorizationManager` / `authorizeHttpRequests` | Evaluates permissions after an authenticated principal is established |
| `CredentialRegistry` / secret manager | Stores key → client mappings, states, secret references, and key lifecycle |
| `ReplayStore` | Atomically records nonces and enforces the anti-replay window |

Processing diagram:

~~~mermaid
flowchart TD
    A["HTTP request"] --> B["SecurityFilterChain"]
    B --> C["HmacAuthenticationFilter"]
    C --> D["AuthenticationManager.authenticate(untrusted token)"]
    D --> E["ProviderManager"]
    E --> F["HmacAuthenticationProvider"]
    F --> G["Look up credential, state, secret"]
    G --> H["Canonical request + HMAC + timestamp + nonce"]
    H --> I{"Succeeded?"}
    I -->|No| X["AuthenticationException → 401"]
    I -->|Yes| J["Authenticated Authentication"]
    J --> K["SecurityContextHolder"]
    K --> L["AuthorizationManager"]
    L --> M{"Authorized?"}
    M -->|No| Y["403 or resource-hiding response per policy"]
    M -->|Yes| N["Controller + service"]
~~~

**AuthenticationManager is not an authorization manager.** Returning `isAuthenticated() == true` means the server verified identity via HMAC; it does not guarantee the principal is allowed to access the requested tenant, resource, or operation.

## 3. How Does ProviderManager Select a Provider?

`ProviderManager` holds one or more `AuthenticationProvider`s. Each provider has two main methods:

~~~java
public interface AuthenticationProvider {
    Authentication authenticate(Authentication authentication)
        throws AuthenticationException;

    boolean supports(Class<?> authentication);
}
~~~

`supports(...)` indicates whether the provider **can accept that token class**. It does not assert that the signature is valid, the key exists, or the request will succeed.

When the manager receives a token, it inspects providers supporting that token type. A provider can return an authenticated `Authentication` or report an error. In multi-provider setups, returning `null` or throwing certain exceptions may cause `ProviderManager` to try another provider according to its rules; account-status exceptions may stop the chain early. Therefore, if the goal is **a single HMAC contract**, configure a manager with an explicit HMAC provider and never build a mechanism that "tries every secret/key version sequentially" across multiple providers.

Example:

~~~java
@Bean
AuthenticationManager hmacAuthenticationManager(
        HmacAuthenticationProvider hmacProvider) {
    return new ProviderManager(List.of(hmacProvider));
}
~~~

In an application with form login, bearer tokens, and HMAC, each path should use its **appropriate filter chain/manager**. Do not reuse `UsernamePasswordAuthenticationToken` as the HMAC input just to "reuse" a username/password provider, as that blurs the type of evidence being verified and may allow unrelated providers to handle the request.

### Three Misconceptions to Avoid

- **`supports()` does not replace credential verification.** It only checks the class type.
- **`AuthenticationManager` does not read HTTP requests directly.** A filter or adapter must construct the token from the request.
- **The manager's result does not enter `SecurityContextHolder` automatically when called directly from a custom filter.** The filter must place the authenticated result into the context before passing the request downstream.

## 4. The HMAC Request Contract as Input to the Manager

Suppose the API requires:

~~~http
POST /api/hmac/payments?currency=VND HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Client-Id: partner-a
X-Key-Id: partner-a-k4
X-Tenant-Id: tenant-a
X-Timestamp: 2026-11-28T04:00:00Z
X-Nonce: a63f79d2-e2fc-4a4b-9f97-3a9bcfd14ce8
X-Signature: <base64-hmac-sha256>

{"amount":250000}
~~~

The signature string in the example is a **placeholder**, not a verifiable HMAC vector. A signing contract `HMAC-REQUEST-V1` might choose these UTF-8 lines:

~~~text
HMAC-REQUEST-V1
POST
/api/hmac/payments?currency=VND
partner-a
partner-a-k4
tenant-a
2026-11-28T04:00:00Z
a63f79d2-e2fc-4a4b-9f97-3a9bcfd14ce8
<sha256-hex-of-body-bytes>
~~~

You must specify line breaks, trailing-character rules, body hash algorithm, path/query canonicalization, handling of duplicate query keys, duplicate headers, and raw body bytes. If `X-Key-Id` or `X-Tenant-Id` affects authentication or routing, they must be consistently bound into the signing contract. Signing the tenant ID **does not** mean the client is authorized to access that tenant: tenant ownership and policy checks are still required.

Illustrative formula:

\[
S = \operatorname{Base64}
\left(\operatorname{HMAC\mbox{-}SHA256}
(K_{\text{partner-a-k4}},\ \operatorname{UTF8}(\text{canonicalRequest}))\right)
\]

The server must use the exact secret of `partner-a-k4` for verification. Never try K3, K2, or "the latest key" when K4's signature fails; key rotation may allow multiple ACTIVE versions, yet each request must explicitly identify the exact version used to sign.

### Why Is the HTTP Adapter Critical?

`AuthenticationManager` operates on Java objects, not directly on `HttpServletRequest`. The adapter/filter layer must:

- Enforce request and header size limits, rejecting malformed key IDs, timestamps, and nonces.
- Detect duplicate headers and ambiguous representations rather than arbitrarily picking one value.
- Build the canonical URI per contract, accounting for `contextPath`, query strings, percent-encoding, and gateway rewrites.
- Hash **actual raw bytes** of the request body rather than re-serializing JSON and assuming the bytes match the client.
- Allow controllers/services to still read the body after the adapter verifies HMAC. If the filter consumes the input stream, use a size-bounded replayable request wrapper or verify at a layer sharing the same body bytes.
- Never trust client-supplied `X-Original-URI` or `X-Forwarded-Host`. Use forwarded metadata only from a trusted gateway under a tested signing contract.

`ContentCachingRequestWrapper` caches only bytes **that have already been read**; wrapping the request neither guarantees the entire body is cached yet nor automatically makes the stream replayable downstream after consumption. If the verifier needs the body before the controller, design a proper replayable wrapper/buffer and enforce size caps.

## 5. Defining an Unauthenticated HMAC Token

Use a dedicated token type so `ProviderManager` routes to the right provider. Initially, the token carries only **client-submitted proof** and canonical values built by the trusted HTTP layer; it must not contain client-declared authorities.

Java 17 / Spring Security 6 example:

~~~java
import java.util.List;
import java.util.Objects;
import org.springframework.security.authentication.AbstractAuthenticationToken;

record HmacEvidence(
    String keyId,
    String claimedClientId,
    String requestedTenantId,
    String timestamp,
    String nonce,
    String signatureBase64,
    String canonicalRequest
) {}

public final class HmacAuthenticationToken
        extends AbstractAuthenticationToken {

    private final HmacEvidence evidence;

    public HmacAuthenticationToken(HmacEvidence evidence) {
        super(List.of());
        this.evidence = Objects.requireNonNull(evidence);
        super.setAuthenticated(false);
    }

    public HmacEvidence evidence() {
        return evidence;
    }

    @Override
    public Object getPrincipal() {
        // This is only the identity CLAIMED in the request.
        return evidence.claimedClientId();
    }

    @Override
    public Object getCredentials() {
        return evidence.signatureBase64();
    }
}
~~~

This snippet focuses on the input token. In a real application, each `public` top-level type belongs in its own Java file; `HmacEvidence` can be package-private. No `HmacAuthenticationToken` may be treated as trusted merely because `getPrincipal()` returns a client ID.

`canonicalRequest` **must never come from a string directly supplied by the client**. It must be constructed in the adapter from the actual HTTP request according to the approved signing contract. If upstream callers could inject an arbitrary "canonical" string into the provider, an attacker could supply a string different from the request executed by the controller.

To limit leakage, the successful token should retain only the trusted principal and authorities. Never store shared secrets in `Authentication`, `SecurityContext`, exceptions, MDC, or HTTP responses. HMAC signatures are also sensitive verification data; avoid logging them directly.

## 6. HmacAuthenticationProvider: The Core Authentication Decision

An HMAC provider receives an untrusted token, looks up the exact credential, evaluates its state, verifies the signature, and enforces anti-replay. It then returns an authenticated `Authentication`.

The sample below uses application interfaces to keep responsibilities clear. `HmacEvidence` and `HmacAuthenticationToken` above are inputs; `CredentialRegistry`, `HmacSignatureVerifier`, and `ReplayGuard` are supplied by the implementation team.

~~~java
import java.time.Clock;
import java.time.Instant;
import java.util.List;
import java.util.Optional;
import org.springframework.security.authentication.AuthenticationProvider;
import org.springframework.security.authentication.BadCredentialsException;
import org.springframework.security.authentication.CredentialsExpiredException;
import org.springframework.security.authentication.DisabledException;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.authority.SimpleGrantedAuthority;

enum KeyState {
    PENDING, ACTIVE, SUSPENDED, REVOKED, RETIRED
}

record HmacCredential(
    String keyId,
    String clientId,
    String ownerTenantId,
    String secretRef,
    boolean clientEnabled,
    boolean tenantEnabled,
    KeyState keyState,
    Instant validFrom,
    Instant expiresAt
) {}

record HmacPrincipal(
    String clientId,
    String ownerTenantId,
    String requestedTenantId,
    String keyId
) {}

interface CredentialRegistry {
    Optional<HmacCredential> findByKeyId(String keyId);
}

interface HmacSignatureVerifier {
    // Fetches secretRef from secret store and builds canonical bytes per contract.
    boolean verify(
        String secretRef,
        String canonicalRequest,
        String signatureBase64
    );
}

interface ReplayGuard {
    // Validates timestamp and atomically records nonce cluster-wide.
    boolean acceptIfFresh(
        String keyId,
        String timestamp,
        String nonce,
        Instant serverNow
    );
}

public final class HmacAuthenticationProvider
        implements AuthenticationProvider {

    private final CredentialRegistry registry;
    private final HmacSignatureVerifier verifier;
    private final ReplayGuard replayGuard;
    private final Clock clock;

    public HmacAuthenticationProvider(
            CredentialRegistry registry,
            HmacSignatureVerifier verifier,
            ReplayGuard replayGuard,
            Clock clock) {
        this.registry = registry;
        this.verifier = verifier;
        this.replayGuard = replayGuard;
        this.clock = clock;
    }

    @Override
    public boolean supports(Class<?> authentication) {
        return HmacAuthenticationToken.class
            .isAssignableFrom(authentication);
    }

    @Override
    public Authentication authenticate(Authentication authentication) {
        HmacEvidence proof =
            ((HmacAuthenticationToken) authentication).evidence();

        HmacCredential key = registry.findByKeyId(proof.keyId())
            .orElseThrow(() ->
                new BadCredentialsException("authentication_failed"));

        if (!key.clientId().equals(proof.claimedClientId())) {
            throw new BadCredentialsException("authentication_failed");
        }

        if (!key.clientEnabled() || !key.tenantEnabled()) {
            throw new DisabledException("authentication_failed");
        }

        if (key.keyState() != KeyState.ACTIVE) {
            throw new BadCredentialsException("authentication_failed");
        }

        Instant now = clock.instant();
        if (now.isBefore(key.validFrom())
                || !now.isBefore(key.expiresAt())) {
            throw new CredentialsExpiredException(
                "authentication_failed");
        }

        if (!verifier.verify(
                key.secretRef(),
                proof.canonicalRequest(),
                proof.signatureBase64())) {
            throw new BadCredentialsException("authentication_failed");
        }

        if (!replayGuard.acceptIfFresh(
                key.keyId(), proof.timestamp(),
                proof.nonce(), now)) {
            throw new BadCredentialsException("authentication_failed");
        }

        // The requested tenant is included in the HMAC-signed data.
        // It does NOT automatically become an authorized tenant; authorization
        // must verify owner/grant/action/resource before business execution.
        HmacPrincipal principal = new HmacPrincipal(
            key.clientId(),
            key.ownerTenantId(),
            proof.requestedTenantId(),
            key.keyId()
        );

        return UsernamePasswordAuthenticationToken.authenticated(
            principal,
            null,
            List.of(new SimpleGrantedAuthority("ROLE_HMAC_CLIENT"))
        );
    }
}
~~~

**Architectural reading of the snippet:** when `authenticate` succeeds, the principal and authority come from **server-side registry/policy**, not from self-declared headers. `ROLE_HMAC_CLIENT` only indicates "authenticated via HMAC"; it does not grant access to every tenant or endpoint. You must enforce owner tenant, delegated grants, resources, and actions during authorization. In models disallowing delegation, policy can require `requestedTenantId == ownerTenantId` right before business processing.

This sample code omits real registry implementations, canonical byte construction from requests, revocation state synchronization, nonce store TTLs, and infrastructure exception handling. Those steps must be fully specified in a production system.

### Credential State and Rotation

A credential can be in `ACTIVE`, `PENDING`, `SUSPENDED`, `REVOKED`, or `RETIRED`. Checking `keyState == ACTIVE` is insufficient if `expiresAt` has passed, or if `revokedAt`/denylist checks apply. Revocation policies must be evaluated from **a sufficiently fresh state source**. If the registry marks K3 as `REVOKED` while a gateway still caches `ACTIVE`, the provider may wrongly accept requests until the cache expires. Revocation propagation latency must be measured and bounded.

Key rotation may keep K3 and K4 simultaneously `ACTIVE` during a transition window. The provider must still look up **the exact key ID** from the request and use its corresponding secret; never compute HMACs sequentially across all keys of the same client. If K3 is suspected compromised, marking K3 `REVOKED` must block new requests even when their signature, timestamp, and nonce are valid.

### Order of Anti-Replay and HMAC Verification

`ReplayGuard.acceptIfFresh` is called after the HMAC signature passes, so callers without the secret cannot easily reserve a legitimate client's nonces in advance. It must:

- Parse the timestamp per contract format and validate the window against server time.
- Perform a **cluster-wide atomic** insert-if-absent nonce write shared across verifiers.
- Construct the replay key from at least credential/key ID and nonce; if scoped by tenant, enforce clear rules and prevent changing the tenant to replay a request.
- Set a TTL covering **the entire period during which the signature could still be accepted**. With a symmetric ±5-minute window, a fixed TTL typically needs at least 10 minutes plus a safety margin, or a TTL computed from `timestamp + window`.
- When the replay store is unavailable, reject under a fail-closed policy rather than allowing requests through by default.

`ReplayGuard` can also validate timestamp syntax/window before HMAC to reject malformed requests early, yet **recording the nonce** should happen only after signature verification.

## 7. Separating HMAC Cryptography into a Testable Verifier

An HMAC verifier function should have a clear contract: take `secretRef`, server-constructed canonical bytes, and the Base64 signature from the request; return `true` only when the signature matches. The example below illustrates only the cryptographic operation (not wired to a real secret manager):

~~~java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.Base64;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

final class HmacSha256 {
    private HmacSha256() {}

    static boolean matches(
            byte[] secret,
            String canonicalRequest,
            String signatureBase64) {

        if (secret == null || secret.length == 0
                || canonicalRequest == null
                || signatureBase64 == null
                || signatureBase64.length() > 128) {
            return false;
        }

        byte[] supplied;
        try {
            supplied = Base64.getDecoder().decode(signatureBase64);
        } catch (IllegalArgumentException ex) {
            return false;
        }

        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(secret, "HmacSHA256"));
            byte[] expected = mac.doFinal(
                canonicalRequest.getBytes(StandardCharsets.UTF_8)
            );
            return supplied.length == expected.length
                && MessageDigest.isEqual(supplied, expected);
        } catch (GeneralSecurityException ex) {
            throw new IllegalStateException(
                "HMAC verifier unavailable", ex);
        }
    }
}
~~~

`MessageDigest.isEqual` is used to avoid early-exit character-by-character comparisons at the first mismatch. Validate signature length and format before decoding to avoid wasting resources. HMAC keys must be generated from a cryptographic random source and managed in a secret store; never place plaintext secrets in Java source code, exceptions, metrics, or logs.

If the verifier reads secrets as `byte[]`, clarify which object owns the array so memory can be cleared when appropriate without corrupting a shared secret cache. Never share one secret across multiple tenants or key versions just to reduce management overhead.

## 8. Custom Filter Calling AuthenticationManager

The filter bridges HTTP and Spring Security. It must construct an unauthenticated token, call `AuthenticationManager.authenticate(...)`, and place only a successful result into `SecurityContextHolder`.

The following template illustrates the structure. `HmacRequestExtractor` handles parsing, canonicalization, and keeping the body readable; full servlet input stream handling is omitted here.

~~~java
import java.io.IOException;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.security.authentication.AuthenticationManager;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.AuthenticationException;
import org.springframework.security.core.context.SecurityContext;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.web.AuthenticationEntryPoint;
import org.springframework.web.filter.OncePerRequestFilter;

record ExtractedHmacRequest(
    HmacEvidence evidence,
    HttpServletRequest replayableRequest
) {}

interface HmacRequestExtractor {
    // Must throw AuthenticationException when request is missing/ambiguous/malformed.
    // replayableRequest preserves business payload for downstream handlers.
    ExtractedHmacRequest extract(HttpServletRequest request)
        throws AuthenticationException;
}

public final class HmacAuthenticationFilter
        extends OncePerRequestFilter {

    private final AuthenticationManager manager;
    private final HmacRequestExtractor extractor;
    private final AuthenticationEntryPoint entryPoint;

    public HmacAuthenticationFilter(
            AuthenticationManager manager,
            HmacRequestExtractor extractor,
            AuthenticationEntryPoint entryPoint) {
        this.manager = manager;
        this.extractor = extractor;
        this.entryPoint = entryPoint;
    }

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain chain)
            throws ServletException, IOException {

        ExtractedHmacRequest parsed;
        Authentication authenticated;

        try {
            parsed = extractor.extract(request);
            var attempt = new HmacAuthenticationToken(parsed.evidence());
            authenticated = manager.authenticate(attempt);
        } catch (AuthenticationException ex) {
            SecurityContextHolder.clearContext();
            entryPoint.commence(request, response, ex);
            return;
        }

        SecurityContext context =
            SecurityContextHolder.createEmptyContext();
        context.setAuthentication(authenticated);
        SecurityContextHolder.setContext(context);

        try {
            chain.doFilter(parsed.replayableRequest(), response);
        } finally {
            SecurityContextHolder.clearContext();
        }
    }
}
~~~

Key point: this is **a filter invoking `AuthenticationManager` directly**. If placed before `ExceptionTranslationFilter`, exceptions raised inside this filter will not automatically be caught by the downstream `ExceptionTranslationFilter`; therefore, the filter catches `AuthenticationException` directly and invokes `AuthenticationEntryPoint`. Infrastructure failures (unavailable registry/vault/replay store) must be mapped explicitly to authentication rejections or failure responses per contract and must **never fail open**.

If using `AbstractAuthenticationProcessingFilter` instead of `OncePerRequestFilter`, the framework provides `attemptAuthentication` along with separate success/failure handlers. Both approaches are valid; stay consistent with your filter chain and test the responses. Never both write a response yourself and let another filter handle the same error again.

**SecurityContext note:** Spring Security manages part of opening/closing the context via `SecurityContextHolderFilter`; custom filters should create a fresh context for the request and prevent contexts from lingering in thread pools. When using async dispatches, inspect how the context is propagated and cleared separately under Spring Security's async support. Being stateless does not mean a context may be reused across requests.

## 9. Configuring `SecurityFilterChain` for a Stateless HMAC API

A configuration targeting Spring Security 6, Java 17:

~~~java
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpStatus;
import org.springframework.security.authentication.AuthenticationManager;
import org.springframework.security.authentication.ProviderManager;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.AuthenticationEntryPoint;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.authentication.HttpStatusEntryPoint;
import org.springframework.security.web.authentication.UsernamePasswordAuthenticationFilter;

@Configuration
class HmacSecurityConfiguration {

    @Bean
    AuthenticationManager hmacAuthenticationManager(
            HmacAuthenticationProvider provider) {
        return new ProviderManager(List.of(provider));
    }

    @Bean
    @Order(1)
    SecurityFilterChain hmacSecurityChain(
            HttpSecurity http,
            AuthenticationManager hmacAuthenticationManager,
            HmacRequestExtractor extractor) throws Exception {

        AuthenticationEntryPoint entryPoint =
            new HttpStatusEntryPoint(HttpStatus.UNAUTHORIZED);

        HmacAuthenticationFilter filter =
            new HmacAuthenticationFilter(
                hmacAuthenticationManager, extractor, entryPoint);

        return http
            .securityMatcher("/api/hmac/**")
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .csrf(csrf -> csrf.disable())
            .exceptionHandling(errors -> errors
                .authenticationEntryPoint(entryPoint))
            .authorizeHttpRequests(authz -> authz
                .anyRequest().authenticated())
            .addFilterBefore(
                filter, UsernamePasswordAuthenticationFilter.class)
            .build();
    }
}
~~~

`HmacAuthenticationProvider` and `HmacRequestExtractor` must be registered as beans or provided by application configuration. This is a structural example for `/api/hmac/**` endpoints; the application may need additional filter chains for other endpoints with explicit `@Order` policies.

**CSRF:** the example disables CSRF only for the chain dedicated to a stateless machine-to-machine API that authenticates every request via HMAC without browser cookies/sessions. If cookie/session endpoints exist, never blindly extend `csrf.disable()` to them. Layers such as TLS, request body limits, safe logging, and API permissions remain mandatory.

**Authorization:** `.anyRequest().authenticated()` only proves the caller is authenticated; it does not check granular permissions. For example, `POST /api/hmac/payments` still requires evaluating `principal, tenant, action=CREATE_PAYMENT, resource` inside an `AuthorizationManager`, policy service, or method security. Never grant `ROLE_ADMIN` to every HMAC client just to bypass a 403.

### Multiple Filter Chains and Precedence

Spring Security selects a matching chain in configured order. If the HMAC chain has a misconfigured matcher or a broader chain precedes it, the HMAC filter may never run. Test that:

- `/api/hmac/payments` actually goes through the HMAC chain.
- `/api/public/health` and other routes are not inadvertently forced through HMAC.
- Internal endpoints do not bypass authentication when called directly if they rely on a gateway for verification.
- The system does not accidentally register the HMAC filter both as a global Servlet filter **and** as a security filter, causing double execution and false replay rejections.

If the framework auto-registers a `Filter` bean with the Servlet container, inspect registration to prevent the filter from running outside `SecurityFilterChain`. Some implementations instantiate the filter directly inside the `SecurityFilterChain` bean, as shown above, to constrain its scope.

## 10. Classifying Authentication Failures and HTTP Responses

The provider should raise appropriate `AuthenticationException`s, yet **never expose sensitive causes publicly**. Internal error codes can be used for auditing and alerting.

| Scenario | Internal Handling | External Response |
| --- | --- | --- |
| Missing `X-Key-Id`, duplicate headers | Request extractor rejects | 401 or standardized contract error code |
| Key ID does not exist | `BadCredentialsException` | 401, without confirming key existence |
| Incorrect HMAC signature | `BadCredentialsException` | Generic 401 |
| Credential is REVOKED/RETIRED | State rejection | Generic 401 |
| Client is DISABLED | `DisabledException` or internal code | Generic 401 |
| Credential past `expiresAt` | `CredentialsExpiredException` | Generic 401 |
| Timestamp outside window | Reject stale request | Generic 401 |
| Nonce already used | Reject replay | Generic 401 |
| Valid HMAC, missing API/tenant permission | Authorization denies | Usually 403, or 404 per resource-masking policy |
| Registry/secret manager/replay store failure | Refuse without skipping verification; alert | 401/503 per designed policy, no detail leaks |

`AuthenticationEntryPoint` produces the response when authentication fails. `AccessDeniedHandler` handles insufficient permissions for an authenticated principal. Configure consistently so logs distinguish **authentication** from **authorization**, while ensuring callers cannot probe responses to infer secrets, key versions, or client status.

In exception handling code, avoid catching `Exception` and continuing the chain or attaching a dummy principal "to preserve availability." If authentication backends cannot prove a credential valid, the system must **fail closed**.

### Timing and Log Hygiene

A nonexistent key ID may warrant mitigation to reduce probing via timing differences; do not promise that the entire database/network pipeline is "constant-time." MAC comparison must use timing-safe comparison over exact-length bytes. Rate limiting, bounding processing cost of invalid requests, and monitoring provide additional protection.

Never log signatures, secrets, canonical requests containing sensitive bodies, or raw headers. You may log masked key IDs, authenticated principals, correlation IDs, bounded error codes, and verifier IDs, protected with appropriate read access and retention.

## 11. Testing AuthenticationManager and the HMAC Filter

Three complementary test layers exist:

- **Unit:** provider accepts an HMAC token, looks up credentials, evaluates state/expiry, invokes the verifier and replay guard, and returns a trusted principal/authorities.
- **Contract/crypto:** independent signer and verifier produce identical canonical bytes and signatures; test changes to tenant, URI, query, headers, body, and key versions.
- **Integration/E2E:** `MockMvc` or a real HTTP environment running through `SecurityFilterChain`, proxies/gateways, secret manager/replay store, and authorization to verify responses and side effects.

### Manager/Provider Test Matrix

| Test ID | Condition | Expected Result |
| --- | --- | --- |
| AM-01 | Correct token type, ACTIVE key, valid HMAC, fresh nonce | Provider returns authenticated Authentication with right principal |
| AM-02 | Non-HMAC token | `supports()` false; manager does not route to HMAC provider |
| AM-03 | Key ID does not exist | Authentication fails |
| AM-04 | Wrong HMAC even with ACTIVE key | Authentication fails; nonce is not recorded |
| AM-05 | REVOKED credential | Rejected even when signature is valid |
| AM-06 | DISABLED client/tenant | Rejected regardless of ACTIVE key |
| AM-07 | `serverNow == expiresAt` | Rejected because validity interval is half-open |
| AM-08 | Timestamp outside ±5-minute window | Rejected |
| AM-09 | Valid timestamp but duplicate nonce | Rejected as replay |
| AM-10 | Same nonce sent concurrently through two nodes | Only one nonce insertion succeeds |
| AM-11 | Both K3/K4 ACTIVE during rotation | Each request verified solely with declared version |
| AM-12 | Client declares K4 but signs with K3 secret | HMAC mismatch, no fallback |
| AM-13 | Claimed client mismatches credential owner | Rejected |
| AM-14 | Valid HMAC but missing tenant grant | Authentication may succeed; authorization must deny |
| AM-15 | Registry/vault/replay store unreachable | Fail closed, no business execution |
| AM-16 | Provider succeeds | Authentication does not carry shared secret as credentials |

Example unit test skeleton:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import org.springframework.security.authentication.AuthenticationManager;
import org.springframework.security.authentication.BadCredentialsException;
import org.springframework.security.core.Authentication;

class HmacAuthenticationManagerTest {

    private final AuthenticationManager manager = buildTestManager();

    @Test
    void validHmacReturnsAuthenticatedPrincipal() {
        HmacEvidence proof = validSignedEvidence(
            "partner-a-k4", "partner-a", "tenant-a", "nonce-test-01");

        Authentication result =
            manager.authenticate(new HmacAuthenticationToken(proof));

        assertTrue(result.isAuthenticated());
        assertInstanceOf(HmacPrincipal.class, result.getPrincipal());
        assertNull(result.getCredentials());
    }

    @Test
    void wrongSignatureIsRejected() {
        HmacEvidence proof = signedEvidenceWithWrongMac();

        assertThrows(
            BadCredentialsException.class,
            () -> manager.authenticate(new HmacAuthenticationToken(proof))
        );
    }

    // buildTestManager(), validSignedEvidence(), and
    // signedEvidenceWithWrongMac() are project test fixtures.
}
~~~

This is a **test skeleton** requiring fixtures backed by test secrets and a fixed `Clock`. When verifying integration, do not mock `AuthenticationManager` and conclude the entire HMAC setup works; include at least one test suite executing the **real provider, cryptographic verifier, and replay store** against independent test vectors.

### Testing the Filter and SecurityContext

A `MockMvc` test should verify:

1. Missing HMAC headers on a mandatory route → 401, controller does not run.
2. Valid HMAC → controller sees `SecurityContextHolder.getContext().getAuthentication()` authenticated with the registry principal.
3. Invalid HMAC → 401, no authenticated context left behind, controller does not run.
4. Valid signature but principal lacks permission → 403 or resource policy outcome; never misclassified as a signature error.
5. JSON body remains readable in the controller after the filter verifies the signature over **original body bytes**.
6. Two consecutive requests on a reused thread do not leak the prior request's principal/context.
7. A filter does not execute twice and cause a valid nonce to be flagged as a replay.
8. Multiple chain configurations match the HMAC path accurately without blocking unrelated endpoints.

## 12. Proxies/Gateways, Multi-Instance Deployments, and Common Pitfalls

### 12.1. Gateway Rewrites URI While Verifier Uses a Different URI Than Signer

The client signs `/api/hmac/payments?currency=VND`; the proxy alters path or query; the verifier builds different canonical bytes. Result: `SIGNATURE_MISMATCH`. Align the signing point and verification point, trusted forwarded headers, URI normalization rules, and test across the proxy. Never solve this by dropping the URI from the signing contract without assessing impact.

### 12.2. Reading the Body in the Filter Leaves the Controller with an Empty Body

A filter computes SHA-256 via `request.getInputStream().readAllBytes()`, and the controller using `@RequestBody` receives an exhausted stream. Use a size-bounded replayable wrapper/buffer, or an architecture computing digests at one point sharing the exact bytes. E2E tests must prove the controller receives the exact signed content.

### 12.3. Manager Succeeds but Filter Forgets to Set SecurityContext

`authenticate()` returns an authenticated token, yet `SecurityContextHolder` remains empty; authorization may deny or see an old context. The filter must create a new `SecurityContext` and bind the result before letting the request continue.

### 12.4. Provider Grants Authorities Based on Headers

An attacker sends `X-Roles: ADMIN` and signs the HMAC with the valid secret of a standard client. The signature only proves the sender holds the secret; actual permissions must come from server policy. Never derive roles, tenants, or resource permissions solely from client-controlled headers.

### 12.5. Fallback During Key Rotation

The client sends key ID K4, yet the provider tries K3 when K4 fails to match. This masks misconfigurations, undermines revocation control, and opens an out-of-contract acceptance path. Select **the single exact key by ID**; each version has its own secret and its own state.

### 12.6. Per-Instance Nonce Store

A request with a valid HMAC goes first to instance A and is replayed to B; each node checks only a local `HashSet`. B accepts the replay. Use a shared atomic store with a TTL covering the window, and run concurrent/cross-node tests.

### 12.7. Checking Status Only in Long-Lived Caches

A key is `REVOKED` at the source while a gateway caches `ACTIVE` for 60 seconds. Do not call that "instant revocation." Design freshness, invalidation, and a fail-closed policy when fresh state cannot be confirmed. If the requirement is to block all requests starting after revocation commits, use a check with sufficiently strong consistency or reject on disconnect.

### 12.8. Multi-Tenant: Authenticating Then Selecting Tenant from Header

The provider returns a principal owning Tenant A, while downstream code uses `X-Tenant-Id: tenant-b` to query data. This is a confused deputy vulnerability. The target tenant must be inside the signed canonical request **and** have a valid grant, and downstream logic must use only the authorized effective tenant context. A valid HMAC never replaces tenant validation.

## 13. Operational Monitoring and Auditing AuthenticationManager

A clean pipeline needs visibility into failure causes without exposing secrets.

| Metric / Audit | Purpose |
| --- | --- |
| Authentication success/failure rate by service/region | Measure authentication pipeline health |
| Breakdown of `BAD_SIGNATURE`, `REPLAY`, `KEY_REVOKED`, `EXPIRED` | Investigate client bugs, intrusions, rotations |
| Credential lookup and secret manager latency | Detect slowdowns in auth dependencies |
| Nonce store latency and atomic-insert failure rate | Detect replays or distributed store issues |
| Volume of requests using old key versions during rotation | Track whether clients have migrated |
| Propagation lag of `REVOKED`/`DISABLED` state across gateways | Verify effective revocation time |
| Authorization denials after valid HMAC | Separate permission issues from signature issues |
| Canonicalization mismatches by route/proxy version | Track gateway configuration drift |

Never put high-cardinality raw key IDs, principals, or tenant IDs as unbounded metric labels; use security logs with correlation IDs and proper access controls for per-request investigation. Never record shared secrets, HMAC signatures, sensitive request bodies, or full canonical requests.

Build dashboards separating **authentication failures** (`AuthenticationException`) from **permission denials** (`AccessDeniedException`) so operations teams do not confuse a tenant denial incident with a key rotation error.

## 14. Hands-On Exercise: Spot the Flaws in an AuthenticationManager Flow

A Spring Security application has an HMAC filter running before `UsernamePasswordAuthenticationFilter`. Partner A has K3 `REVOKED` and K4 `ACTIVE`. Gateway X caches `K3=ACTIVE` for 60 seconds. The filter reads the body for signing and calls `authenticationManager.authenticate` with a token containing `X-Key-Id: K3`. The provider tries K3 and, if the signature mismatches, falls back to K4. Afterward, the filter places `principal=partner-a` into `SecurityContextHolder`; the controller uses `X-Tenant-Id` to select the database. Nonces are stored only in each instance's memory.

Identify at least six design flaws and describe the required fixes:

1. Once the registry marks K3 `REVOKED`, what condition ensures Gateway X's cache does not keep accepting K3?
2. Should the provider try K4 when the request claims K3? Why or why not?
3. If the filter has already read the input stream, how do you preserve the exact body for the controller and canonical request?
4. After authenticating `partner-a`, where must the effective tenant source be determined?
5. What must happen when two requests with identical timestamp/nonce hit two instances?
6. If `authenticationManager.authenticate` throws `AuthenticationException` in a filter placed before `ExceptionTranslationFilter`, who builds the response?
7. If the HMAC signature is valid but tenant permission is missing, what should the HTTP status and internal log reflect?

**Hints:** revocation must be enforced via sufficiently fresh state/fail-closed checks; look up the exact key ID with no fallback; canonical body bytes and downstream body require a replayable wrapper; effective tenant must be verified, authorized, and passed via a trusted context; the nonce store must be shared and atomic; the filter must catch authentication failures itself or use a filter with a dedicated failure handler; authorization denied must be distinguished from authentication failed.

## 15. Completion Checklist for Integrating HMAC with AuthenticationManager

Before considering a Spring Security implementation ready, confirm:

- Input HMAC tokens are of an unauthenticated type and contain no client-declared authorities.
- `AuthenticationManager` is wired to the dedicated HMAC `AuthenticationProvider` with no fallback to other secrets.
- The provider uses the exact credential, sufficiently fresh client/key/tenant state, server-clock validity intervals, and secrets protected in a secret manager.
- Canonical requests follow a byte-for-byte signing contract binding required method/URI/headers/body/tenant/key ID; proxies/gateways apply it consistently.
- HMAC is computed with a server-permitted algorithm, signatures are compared in a timing-safe way, and inputs are size-bounded.
- Timestamps/nonces are validated against replay, nonces are atomically recorded cluster-wide after HMAC succeeds, and TTLs are sufficiently long.
- The filter attaches successful `Authentication`s to `SecurityContextHolder`, clears context, and handles `AuthenticationException` at the right boundary.
- Stateless HMAC APIs have an accurate `SecurityFilterChain`, without accidentally imposing CSRF/session settings on unrelated routes.
- Authorization checks principal, effective tenant, action, and resource; a valid HMAC does not grant API permissions by itself.
- The body remains readable after verification; the filter does not run twice; async requests do not leak `SecurityContext`.
- Key rotation, revocation, stale caches, registry/vault/replay store outages, and gateway bypass paths have all been tested.
- Metrics/audits expose failures clearly without leaking secrets, signatures, or sensitive business payloads.

**`AuthenticationManager` coordinates authentication decisions, not all HTTP handling or authorization rules.** For HMAC request authentication, the sound design is: the filter prepares evidence and the canonical request, `AuthenticationManager` selects the HMAC provider, the provider verifies credential/HMAC/replay, the filter stores the authenticated principal in `SecurityContext`, and then Spring Security and the business layer enforce authorization for the specific tenant and resource. When these boundaries are clear, testing and troubleshooting across gateways, multiple clients, key rotations, and distributed systems remain under control.
