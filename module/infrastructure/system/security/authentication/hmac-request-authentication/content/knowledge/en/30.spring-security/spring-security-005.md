# SecurityContext

## 1. Why Does HMAC Request Authentication Require Understanding SecurityContext?

In a Java system using **Spring Security**, an HTTP request with a **valid HMAC** does not automatically tell Spring Security who the caller is. HMAC is only **cryptographic proof**: the sender used a credential's shared secret to sign a canonical request. Spring Security needs an **authenticated `Authentication` object** inside **`SecurityContext`** so that authorization layers, controllers, and auditing can identify the principal and its corresponding permissions.

Look at the two distinct steps:

```text
STEP 1 — HMAC request verification:
  HTTP method / URI / signed headers / body bytes
      + clientId / keyId / timestamp / nonce / tag
      + secret corresponding to the exact credential
    -> verify signature + anti-replay
    -> VerifiedCaller (tenant, principal, scopes from trusted source)

STEP 2 — Spring Security integration:
  VerifiedCaller
    -> Authentication authenticated=true
    -> SecurityContext
    -> SecurityContextHolder (during request processing)
    -> authorization / @AuthenticationPrincipal / audit
```

If an application **places `Authentication` into `SecurityContextHolder` before the MAC is checked**, an attacker can pick an arbitrary `X-Client-Id` or `X-Tenant-Id` and unintentionally be treated by the application as logged in. This is an **authentication bypass**, not a username display bug.

The lesson **"SecurityContext"** belongs to the **Spring Security** chapter of the **`SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION`** module, focusing on designing HTTP request authentication using HMAC with a shared secret and a canonical request comprising method, URI, headers, or body per a signing contract; signature verification, anti-replay via timestamp/nonce, key rotation management, proxy/gateway testing, and distinguishing authentication from authorization.

**Learning objectives:**

- Explain the roles of `SecurityContext`, `SecurityContextHolder`, `Authentication`, `principal`, `credentials`, and `authorities`.
- Know **exactly when** to set or withhold authentication in the security context inside an HTTP HMAC filter.
- Design **stateless** integration: never store HMAC authentication in `HttpSession`, and never reuse principals from prior requests.
- Separate **crypto verification**, **replay prevention**, **authentication adapter**, and **authorization**.
- Implement `OncePerRequestFilter`, `SecurityFilterChain`, and HMAC-backed `Authentication` using Java 17 and the `jakarta.servlet` Servlet API.
- Handle exact request bodies, duplicate signed headers, proxy rewriting, key rotation, and tenant scoping.
- Distinguish **401 Unauthorized** from **403 Forbidden**, and check thread-local behavior, async dispatch, and context cleanup.
- Write tests using Spring Security test helpers and MockMvc to prove there is no authentication leakage.

**Core invariant:** a `SecurityContext` is trusted **only when it holds an `Authentication` constructed from a fully verified credential**, never taking identity, roles, or scopes directly from a self-declared client header.

## 2. How Do SecurityContext, Authentication, and SecurityContextHolder Differ?

Commonly confused Spring Security concepts:

| Concept | What It Holds / What It Is Used For | In HMAC Authentication |
| --- | --- | --- |
| `SecurityContext` | A security context, primarily holding an `Authentication` | Wraps the verified principal for a single processing pass |
| `Authentication` | Principal, credentials, authorities, details, authentication state | Object created after MAC/freshness/replay checks pass |
| `principal` | Identity of the user or service caller | Retrieved by the server from a **trusted credential catalog** |
| `credentials` | Proof used for authentication, typically password/token | No need to keep the **raw HMAC secret** or full tag after verification |
| `authorities` | Server-confirmed permissions/roles | E.g., `payments:create`, never taken from `X-Role` |
| `SecurityContextHolder` | API for retrieving/setting the current execution thread's security context | MVC/controllers/method security read from here |
| `SecurityContextRepository` | Mechanism to load/persist context across requests, sessions, or other sources | Stateless HMAC typically uses `NullSecurityContextRepository` |
| `SecurityFilterChain` | Ordered chain of security filters matched to requests | Attaches the HMAC filter and authorization rules |
| `AuthenticationEntryPoint` | Response when a request is unauthenticated | Typically 401 for invalid/missing MAC |
| `AccessDeniedHandler` | Response when a request is authenticated but lacks permission | Typically 403 |

Reading the current context:

```java
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContextHolder;

Authentication authentication =
        SecurityContextHolder.getContext().getAuthentication();
```

The `Authentication` object may be `null`, an anonymous authentication, or an authenticated implementation. **Do not rely solely on `getAuthentication() != null` to conclude a valid HMAC was present.**

### 2.1. Authentication Has Two Roles: Request and Result

Some Spring Security mechanisms pass an **unauthenticated** `Authentication` into `AuthenticationManager` and receive an **authenticated** `Authentication` back from an `AuthenticationProvider`.

```text
Authentication request (isAuthenticated=false)
    -> AuthenticationManager / AuthenticationProvider
    -> Authentication result (isAuthenticated=true)
    -> SecurityContext
```

An HMAC filter that invokes a verification service directly can also construct a **trusted authenticated token** directly after the service verifies the request, if the system does not use a separate `AuthenticationProvider`. In either pattern, **never treat the fact that a token constructor succeeded as cryptographic proof**.

### 2.2. The HMAC Secret Is Not the Principal

If a credential has metadata:

```text
tenantId     = tenant-42
clientId     = client-api
keyId        = k-2026-11
principalId  = svc-payments-42
secret       = [32 protected raw bytes]
authorities  = payments:create, payments:read
```

After HMAC verification, `principal` can carry `tenantId, clientId, principalId`. **Never put the secret into principal, credentials, authorities, details, HTTP responses, or security event logs.**

The raw key used to check the MAC must have a short lifetime and dedicated key storage/rotation; it **does not belong in `SecurityContext`**.

## 3. Where Does SecurityContext Live During a Servlet Request?

In a standard Spring Security servlet application, `SecurityContextHolder` uses the **`MODE_THREADLOCAL`** strategy by default. The context is valid for **the current processing thread**, set up and cleared by security filters along the request lifecycle.

```mermaid
sequenceDiagram
    autonumber
    participant C as HTTP Client
    participant P as Servlet container
    participant S as Spring Security filter chain
    participant V as HMAC verification service
    participant R as Controller/Service
    C->>P: Signed HTTP request
    P->>S: SecurityContextHolderFilter / chain setup
    S->>V: Validate canonical MAC + freshness + nonce
    V-->>S: VerifiedCaller or rejection
    S->>S: Create Authentication and fresh SecurityContext
    S->>R: Continue filter chain + authorization
    R->>R: Read principal/authorities from SecurityContext
    R-->>S: Response
    S->>S: Clear context when request finishes
    S-->>C: HTTP status/response
```

**Important:** `SecurityContextHolder` **is not a global map storing logins for all clients**. Request B running on the same servlet thread after Request A must not inherit Principal A. If the application spawns its own threads or uses an executor, it needs an explicit propagation strategy.

### 3.1. Role of SecurityContextHolderFilter

In modern Spring Security servlet configurations, `SecurityContextHolderFilter` is responsible for loading context from `SecurityContextRepository` into the holder per request and clearing the holder upon completion. **Saving context back into the repository** may require an explicit action depending on the filter and configuration.

For stateless HMAC APIs, there is usually **no need to save `SecurityContext` for subsequent requests**, because each subsequent request must carry its own signature/timestamp/nonce and be verified anew.

### 3.2. ThreadLocal Is Not a Request ID

ThreadLocal binds data to **the executing thread**, not to an HTTP request by definition. Servlet thread pools reuse threads. Therefore:

- Set the context **only after** verification succeeds.
- Ensure **cleanup** at the end of the execution path, including when exceptions occur.
- Never use a `static Authentication currentUser` or a global principal cache.
- Never enable `MODE_GLOBAL` in a multi-user/multi-tenant backend.
- Never treat `MODE_INHERITABLETHREADLOCAL` as an automatic solution for executors/thread pools.

## 4. Common Mistake: Setting Context Before Verifying HMAC

**Dangerous** example:

```java
// DO NOT DO THIS: X-Client-Id can be sent by any caller.
String clientId = request.getHeader("X-Client-Id");

var token = new UsernamePasswordAuthenticationToken(
        clientId, null,
        java.util.List.of(
                new SimpleGrantedAuthority("payments:create")));

SecurityContextHolder.getContext()
        .setAuthentication(token);

// Checking HMAC afterward? Too late.
```

This snippet assigns `payments:create` from an unverified ID. An attacker only needs to declare a `clientId` to receive that role if authorization runs in between or if verification fails without cleaning up the context.

**Safe sequence:**

```text
1. HTTP strict parse / input limits.
2. Lookup candidate key by clientId/keyId (not yet authenticated).
3. Verify key ownership, purpose, status, key rotation policy.
4. Canonicalize request from method/path/query/headers/raw body.
5. HMAC-SHA-256 expected vs supplied raw tag (constant-time compare).
6. Verify signed timestamp within window.
7. Atomic reserve nonce in replay store.
8. Obtain trusted principal/authorities from verified record.
9. Create authenticated Authentication + fresh SecurityContext.
10. Continue Spring Security chain; execute authorization.
```

Syntax/window checks may run early to mitigate DoS, but you must **never** set the principal or reserve the nonce before a valid HMAC.

## 5. HMAC Authentication and Spring Authorization Are Separate Layers

Suppose `client-42` signs a request with a valid MAC to:

```http
POST /v1/payments?merchantId=m-99 HTTP/1.1
X-Client-Id: client-42
X-Key-Id: k-demo-01
X-Timestamp: 1795856400
X-Nonce: AAAAAAAAAAAAAAAAAAAAAA
X-Signature: <base64-sha256-hmac>
```

The server may authenticate principal `svc-payments-42`, yet that principal is only authorized to create payments for merchant `m-42`.

**Authentication layer:** may succeed (the client knows its own valid key).

**Authorization layer:** must deny if merchant `m-99` is outside the principal's scope.

```text
Authentication result:
  tenantId: tenant-42
  principalId: svc-payments-42
  authorities: [payments:create]

Authorization decision:
  POST /v1/payments for merchantId=m-99
  -> DENY if principal does not own/manage merchant m-99
```

`hasAuthority("payments:create")` only checks operation-type permission; multi-tenant systems need **resource-level policy** as well, such as `@PreAuthorize` invoking an authorization service that checks tenant/merchant ownership.

## 6. 401 and 403: Authentication Errors vs. Authorization Errors

| Scenario | Does Context Hold an Authenticated HMAC Principal? | Typical HTTP Status |
| --- | --- | --- |
| Missing signature on an HMAC-required endpoint | No | **401** |
| Invalid Base64 signature / MAC mismatch | No | **401** |
| Nonexistent or revoked Key ID | No | **401** (uniform public error) |
| Expired timestamp or nonce replay | No | **401** (or uniform policy error) |
| Secret store unavailable, unable to verify | No | **503** or appropriate infrastructure error, **never** accept |
| Valid HMAC, missing `payments:create` | Yes | **403** |
| Valid HMAC, has `payments:create`, wrong merchant | Yes | **403** |
| Body exceeds request-size policy | No | **413** |
| Malformed HTTP request | No | **400** if per API contract; still never set principal |

Never let an HMAC filter set authentication and then throw an unhandled `AuthenticationException`, causing the framework to return the wrong error or leave an unintended context behind.

### 6.1. Spring Security Filter Order Affects Exception Handling

`ExceptionTranslationFilter` primarily translates `AuthenticationException`/`AccessDeniedException` thrown **downstream of it** in the security filter chain. If a custom HMAC filter runs **ahead** of it, an exception thrown directly by that filter may **not** be converted to 401 as you expect.

There are two clear approaches:

- Have the filter invoke `AuthenticationEntryPoint.commence(...)` directly on authentication failure and **stop the chain**; or
- Design filter/provider/exception handling at the right position and test the actual order.

In this lesson, **the filter calls `AuthenticationEntryPoint` directly** to avoid depending on assumptions about where `ExceptionTranslationFilter` sits.

### 6.2. Do Not Reveal Key Existence Details to Attackers

The public error contract should be uniform across unknown client/key, bad MAC, revoked key, and similar authentication errors:

```json
{"error":"invalid_hmac_authentication"}
```

Details like `unknown_key`, `key_revoked`, `timestamp_stale`, and `nonce_reused` can be recorded in **access-controlled internal metrics/audit logs**, without exposing raw secrets or expected tags.

## 7. HMAC APIs Should Be Stateless: Do Not Store Authentication in Sessions

In machine-to-machine applications that do not use cookie-based login, every HTTP attempt must carry **its own signature**; one successful request does not let the next request skip HMAC.

```text
Request 1: valid MAC, nonce N1 -> authenticated principal 42
Request 2: no MAC, same TCP connection -> 401
Request 3: invalid MAC, same servlet thread -> 401
Request 4: valid MAC, nonce N2 -> authenticated principal 42
```

If `SecurityContext` were saved into `HttpSession` and automatically restored for Request 2, the system could degrade into **session authentication**, violating the HMAC-per-request contract.

Typical decisions applied:

- `SessionCreationPolicy.STATELESS` for HMAC routes.
- `NullSecurityContextRepository` when policy specifies **neither persisting nor restoring context across sessions**.
- Disable `formLogin` and `httpBasic` for **HMAC-only chains** when not used.
- Configure `csrf.disable()` only when the API truly **does not use browser cookies/sessions for authentication**; if mixing cookie auth with HMAC, design CSRF separately.
- Even with a stateless `SecurityContext`, **the replay store still requires shared state** for nonces; "stateless authentication" does **not** mean skipping anti-replay.

### 7.1. NullSecurityContextRepository Does Not Make HMAC Valid by Itself

`NullSecurityContextRepository` only governs context persistence; it **does not** verify signatures, timestamps, or nonces. Similarly, `STATELESS` does not mean requests are protected if the custom filter lacks validation.

### 7.2. Why Not Cache SecurityContext by clientId?

A map such as `Map<String, SecurityContext>` keyed by client ID can allow another request **to borrow identity/authorities** just by sharing a header. With HMAC, each request must be verified with a **message-specific MAC**. You may cache **key metadata/material** per policy, but **never use a cached successful authentication from an old request** to trust a new request.

## 8. Placing the HMAC Filter in the Spring Security Filter Chain

An illustrative configuration using **Spring Security servlet-style configuration** (matching `SecurityFilterChain`/`HttpSecurity` APIs in modern configuration style). The example targets **synchronous, backend-to-backend HTTP APIs**, excluding browser/session authentication or WebFlux.

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.web.AuthenticationEntryPoint;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.context.NullSecurityContextRepository;
import org.springframework.security.web.authentication.UsernamePasswordAuthenticationFilter;

@Configuration
public class HmacSecurityConfigV1 {

    @Bean
    SecurityFilterChain hmacApiChain(
            HttpSecurity http,
            HmacVerificationService verifier)
            throws Exception {

        AuthenticationEntryPoint entryPoint =
                (request, response, exception) -> {
                    SecurityContextHolder.clearContext();
                    response.setStatus(401);
                    response.setContentType("application/json");
                    response.getWriter().write(
                            "{\"error\":\"invalid_hmac_authentication\"}");
                };

        // Instantiate filter inside the chain; do NOT also register
        // it as a global Servlet Filter/Component.
        var filter = new HmacAuthenticationFilterV1(
                verifier, entryPoint);

        http
            .securityMatcher("/v1/**")
            .sessionManagement(sm -> sm.sessionCreationPolicy(
                    SessionCreationPolicy.STATELESS))
            .securityContext(sc -> sc.securityContextRepository(
                    new NullSecurityContextRepository()))
            .csrf(AbstractHttpConfigurer::disable)
            .httpBasic(AbstractHttpConfigurer::disable)
            .formLogin(AbstractHttpConfigurer::disable)
            .exceptionHandling(ex -> ex
                    .authenticationEntryPoint(entryPoint)
                    .accessDeniedHandler((request, response, denied) ->
                            response.sendError(403)))
            .authorizeHttpRequests(auth -> auth
                    .requestMatchers(
                            HttpMethod.POST, "/v1/payments")
                        .hasAuthority("payments:create")
                    .anyRequest().authenticated())
            .addFilterBefore(
                    filter, UsernamePasswordAuthenticationFilter.class);

        return http.build();
    }
}
```

**Explanation:**

- `securityMatcher("/v1/**")` scopes the chain to those API routes. Never assume endpoints outside `/v1/**` are protected by this chain; configure **separate chains** for actuator/health/admin and a default-deny policy per product requirements.
- `STATELESS` + `NullSecurityContextRepository` prevent restoring context via `HttpSession`.
- `addFilterBefore(..., UsernamePasswordAuthenticationFilter.class)` uses a well-known anchor in the servlet security chain. Verify the actual Spring Security filter order when multiple custom filters exist.
- For a backend-only HMAC chain without browser cookie auth, `csrf.disable()` may be appropriate; **never copy it into browser session applications**.
- `entryPoint` returns 401 on authentication failure; `accessDeniedHandler` returns 403 when an authenticated principal lacks permission. Controllers/method security can enforce resource-level checks.
- The filter is created via `new` inside `SecurityFilterChain`, **not annotated `@Component`**, so Spring Boot does not auto-register it **a second time at the servlet container level**.
- If the application has multiple `SecurityFilterChain`s, define appropriate `@Order`/matchers and ensure requests **never fall through to an unintended chain**.

### 8.1. Why Not Create a Global Filter with `@Component` and Also Call `addFilterBefore`?

A `Filter` bean auto-registered by Spring Boot can execute **outside** `FilterChainProxy`; if also added to the Spring Security chain, the filter may run twice or at the wrong position/dispatch, causing **double nonce reservation** or incorrect context state.

If the filter must be managed as a bean, use `FilterRegistrationBean` with `enabled=false` to suppress global servlet registration, then register it strictly once in the Spring Security chain. In this lesson, instantiating the filter inside the configuration is simpler.

## 9. Defining Principal and VerifiedCaller from a Trusted Source

An authenticated principal should be a **strongly typed object**, not the full credential record containing the raw secret.

```java
import java.security.Principal;
import java.util.List;
import java.util.Objects;
import org.springframework.security.core.GrantedAuthority;

public final class HmacIdentityV1 {
    private HmacIdentityV1() {}

    public record HmacPrincipal(
            String tenantId,
            String principalId,
            String clientId) implements Principal {

        public HmacPrincipal {
            Objects.requireNonNull(tenantId);
            Objects.requireNonNull(principalId);
            Objects.requireNonNull(clientId);
            if (tenantId.isBlank()
                    || principalId.isBlank()
                    || clientId.isBlank()) {
                throw new IllegalArgumentException(
                        "Invalid authenticated identity");
            }
        }

        @Override public String getName() {
            // No need for a globally unique string if principal/tenant
            // structure is always kept separate in authz.
            return tenantId + ":" + principalId;
        }
    }

    public record VerifiedCaller(
            HmacPrincipal principal,
            String keyId,
            List<GrantedAuthority> authorities) {

        public VerifiedCaller {
            Objects.requireNonNull(principal);
            Objects.requireNonNull(keyId);
            Objects.requireNonNull(authorities);
            if (keyId.isBlank()) {
                throw new IllegalArgumentException(
                        "Missing verified key ID");
            }
            // Defensive copy; do not trust mutable lists from other layers.
            authorities = List.copyOf(authorities);
        }
    }
}
```

**Authoritative sources of fields:**

- `tenantId`, `principalId`, and ownership come from the **trusted credential catalog** after MAC verification.
- `keyId` was bound into the canonical request and matches the verified record.
- `authorities` come from the trusted authorization store/policy, **never** from self-declared `X-Roles`/`X-Scopes`.
- Never include `sharedSecret`, `SecretKeySpec`, or the full HMAC tag in `HmacPrincipal` or `VerifiedCaller`.

### 9.1. Authorities Are Trusted Data, Yet Can Go Stale

A credential may live for weeks; a principal's `payments:create` permission may be revoked at any moment. Never snapshot permissions once at key creation and hold them until secret rotation. Maintain **authorization policy versioning/cache invalidation** so revoked permissions take effect within SLA, even while the MAC remains valid.

## 10. Decoupling the HMAC Verification Service from Spring Context

The filter should not handle everything itself, especially secret storage, canonicalization, anti-replay, and authorization. Create a **verification service** returning a verified result:

```java
import jakarta.servlet.http.HttpServletRequest;

public interface HmacVerificationService {
    // Contract: returns ONLY if credential lookup/owner,
    // full HMAC tag, timestamp freshness, and atomic
    // replay reservation have all succeeded.
    HmacIdentityV1.VerifiedCaller verify(
            HttpServletRequest request, byte[] rawBody);
}
```

Illustrative contract exceptions:

```java
public class HmacRejectedException
        extends RuntimeException {

    public HmacRejectedException() {
        super("Invalid HMAC authentication");
    }
}

public class HmacVerificationUnavailableException
        extends RuntimeException {

    public HmacVerificationUnavailableException(
            String safeReason, Throwable cause) {
        super(safeReason, cause);
    }
}
```

**Expectations:**

- `HmacRejectedException` for missing/malformed signatures, unknown/revoked keys, bad MAC, expired timestamps, or nonce replay.
- `HmacVerificationUnavailableException` when Vault/KMS/replay store is unavailable; **must never** create a success `Authentication`.
- `VerifiedCaller` is returned only after validating HMAC with canonical method/URI/signed headers/body, timestamp/nonce, and key lifecycle.
- The filter only converts `VerifiedCaller` into a Spring `Authentication` and invokes the chain.
- Resource authorization is decided by `authorizeHttpRequests`/method security/service layer, never placed inside the HMAC verifier as a bypass rule.

### 10.1. Verification Failures Must Fail Closed

Never implement fallbacks such as:

```java
// WRONG: if Vault times out, let the request through.
try {
    return verifyHmac(...);
} catch (Exception backendFailure) {
    return new VerifiedCaller(
            principalFromRequestHeader,
            keyIdFromRequest,
            List.of(new SimpleGrantedAuthority("admin")));
}
```

If verification cannot complete, **there is no authenticated principal**. You may return a 503 infrastructure error so the caller can retry, but never grant a "temporary login."

## 11. Body Buffering: Hash Exact Raw Body While Keeping It Readable by Controllers

Canonical requests can include `SHA-256(raw HTTP body bytes)`. An HTTP request body from `ServletInputStream` normally **cannot be read repeatedly indefinitely**. If the HMAC filter drains the body and passes the original request down to Spring MVC, `@RequestBody` may receive an empty body.

A commonly misunderstood wrapper is `ContentCachingRequestWrapper`: it **caches bytes as they are read**, but does not automatically guarantee downstream readers get a **replayable** input stream after upstream code consumes the whole stream.

**Safe contract for small, synchronous-body endpoints (sync-only):**

1. Ingress bounds `Content-Length`/stream byte count.
2. The filter reads **exact raw bytes** up to the maximum allowed size; never parse and re-serialize JSON prior to signing.
3. The wrapper holds a byte array copy and supplies fresh `getInputStream()` instances downstream.
4. Verification computes SHA-256 over **those exact same bytes**.
5. If the body is too large, return 413 **before creating a `SecurityContext`**.
6. For async I/O, streaming uploads, multipart, or very large bodies, a **different design** is required; never blindly copy the sync-only wrapper below.

### 11.1. `ReplayableBodyRequestV1` for Sync-Only Servlets

```java
import java.io.BufferedReader;
import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.io.InputStreamReader;
import java.nio.charset.Charset;
import java.nio.charset.StandardCharsets;
import jakarta.servlet.ReadListener;
import jakarta.servlet.ServletInputStream;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletRequestWrapper;

public final class ReplayableBodyRequestV1
        extends HttpServletRequestWrapper {

    public static final int MAX_BYTES = 1024 * 1024;
    private final byte[] body;

    public static final class BodyTooLargeException
            extends IOException {
        public BodyTooLargeException() {
            super("Request body exceeds HMAC size limit");
        }
    }

    public ReplayableBodyRequestV1(HttpServletRequest source)
            throws IOException {
        super(source);

        // Read at most LIMIT+1 bytes; never allocate unbounded memory
        // based on an untrusted Content-Length.
        byte[] read = source.getInputStream()
                .readNBytes(MAX_BYTES + 1);

        if (read.length > MAX_BYTES) {
            throw new BodyTooLargeException();
        }
        this.body = read;
    }

    public byte[] copyRawBody() {
        return body.clone();
    }

    @Override public int getContentLength() {
        return body.length;
    }

    @Override public long getContentLengthLong() {
        return body.length;
    }

    @Override public ServletInputStream getInputStream() {
        ByteArrayInputStream replay =
                new ByteArrayInputStream(body);

        return new ServletInputStream() {
            @Override public int read() {
                return replay.read();
            }

            @Override public boolean isFinished() {
                return replay.available() == 0;
            }

            @Override public boolean isReady() {
                return true;
            }

            @Override public void setReadListener(
                    ReadListener listener) {
                // Example supports blocking/synchronous IO only.
                // Async servlet IO requires a separate listener contract.
                throw new IllegalStateException(
                        "Async reads are not supported by V1");
            }
        };
    }

    @Override public BufferedReader getReader()
            throws IOException {
        String supplied = getCharacterEncoding();
        Charset charset = supplied == null
                ? StandardCharsets.UTF_8
                : Charset.forName(supplied);
        return new BufferedReader(
                new InputStreamReader(getInputStream(), charset));
    }
}
```

**Use this example only for sync-only JSON APIs.** The wrapper retains the body on the heap and creates a clone for the verifier; protect logging/heap dumps and enforce realistic size caps. For async/nonblocking I/O, implement `ReadListener`/dispatch semantics per the Servlet specification, or use a different pipeline.

### 11.2. Body Hash Differs from JSON Canonicalization

If the contract signs **the hash of raw body bytes**, payloads with identical JSON meaning but different whitespace/key ordering/encoding have **different hashes**. Do not parse JSON and re-serialize with `ObjectMapper` in the verifier unless the signing contract specifies **exact JSON canonicalization**.

The request body on the wire and the body used for HMAC must be a single consistent byte sequence across the gateway and controller.

## 12. `OncePerRequestFilter`: Set Authentication Only After Verification Succeeds

Filter example using `HmacVerificationService` from section 10 and `ReplayableBodyRequestV1` from section 11:

```java
import java.io.IOException;
import java.util.Arrays;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.security.authentication.BadCredentialsException;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContext;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.web.AuthenticationEntryPoint;
import org.springframework.web.filter.OncePerRequestFilter;

public final class HmacAuthenticationFilterV1
        extends OncePerRequestFilter {

    private final HmacVerificationService verifier;
    private final AuthenticationEntryPoint entryPoint;

    public HmacAuthenticationFilterV1(
            HmacVerificationService verifier,
            AuthenticationEntryPoint entryPoint) {
        this.verifier = java.util.Objects.requireNonNull(verifier);
        this.entryPoint =
                java.util.Objects.requireNonNull(entryPoint);
    }

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain chain)
            throws ServletException, IOException {

        // SecurityContextHolderFilter handles overall lifecycle,
        // yet clearing explicitly here prevents leaks on failure.
        SecurityContextHolder.clearContext();

        final ReplayableBodyRequestV1 wrapped;
        try {
            wrapped = new ReplayableBodyRequestV1(request);
        } catch (ReplayableBodyRequestV1.BodyTooLargeException large) {
            SecurityContextHolder.clearContext();
            response.sendError(413);
            return;
        }

        byte[] bodyForVerifier = wrapped.copyRawBody();

        try {
            HmacIdentityV1.VerifiedCaller verified;
            try {
                // Contract: MAC + key policy + freshness
                // + atomic replay must PASS before returning.
                verified = verifier.verify(wrapped, bodyForVerifier);
            } catch (HmacRejectedException rejected) {
                SecurityContextHolder.clearContext();
                entryPoint.commence(wrapped, response,
                        new BadCredentialsException(
                                "Invalid HMAC credential"));
                return;
            } catch (HmacVerificationUnavailableException down) {
                SecurityContextHolder.clearContext();
                response.sendError(503,
                        "Authentication service unavailable");
                return;
            }

            if (verified == null) {
                SecurityContextHolder.clearContext();
                entryPoint.commence(wrapped, response,
                        new BadCredentialsException(
                                "Invalid HMAC credential"));
                return;
            }

            // ONLY TRUSTED verification results may create the token.
            // credentials=null so neither key nor tag is stored in context.
            Authentication authentication =
                    UsernamePasswordAuthenticationToken.authenticated(
                            verified.principal(),
                            null,
                            verified.authorities());

            SecurityContext context =
                    SecurityContextHolder.createEmptyContext();
            context.setAuthentication(authentication);
            SecurityContextHolder.setContext(context);

            // Authorization rules and controllers read context
            // on the current processing thread.
            chain.doFilter(wrapped, response);
        } finally {
            Arrays.fill(bodyForVerifier, (byte) 0);
            SecurityContextHolder.clearContext();
        }
    }
}
```

**Important:**

- The filter **does not use `X-Client-Id` as the principal**. It consumes only `VerifiedCaller` returned by the verification service after checking the secret for the right credential.
- Use `createEmptyContext()` rather than mutating a shared context instance that might be held/cached by a repository.
- Set `credentials=null`; **never** pass raw secrets or full HMAC tags into the token.
- `UsernamePasswordAuthenticationToken.authenticated(...)` is called only in **the successful verification branch**. The class name does not mean we authenticate with passwords.
- `chain.doFilter` receives `wrapped`, not the original request, so MVC can re-read the exact body bytes.
- Clear `SecurityContextHolder` in `finally` even if downstream throws an exception.
- If the verifier throws an unexpected runtime exception, the context is still cleared and the request **does not** continue processing. Exception/5xx mapping policy belongs at the servlet error boundary; **never** turn unknown errors into success.
- Because the filter runs **before** `ExceptionTranslationFilter` in this illustrative setup, authentication errors are handled directly via `entryPoint.commence`.

### 12.1. Why Zero Out `bodyForVerifier`?

`bodyForVerifier` may hold sensitive business data cloned from the wrapper. `Arrays.fill` is **best effort**; the raw body in the wrapper still lives until GC and copies may exist in servlet/MVC buffers. Never claim zeroization erases every copy of data in the JVM.

### 12.2. When Should You Not Use This Filter?

- Large/streaming/multipart request bodies.
- Async servlet I/O or nonblocking `ReadListener`.
- Mixed authentication chains with cookies/sessions/OAuth2 where HMAC is only one option.
- Gateways that already verified HMAC so the backend receives only a **protected internal identity assertion**.
- WebFlux/reactive applications (use `WebFilter` and Reactor Context).

In those cases, keep the invariant **"set trusted `Authentication` only after verification"**, while choosing an adapter suited to the execution model.

## 13. Verification Service: Binding Key ID and MAC to Canonical Bytes

The filter only handles Spring Security context. The HMAC verification service itself must still enforce the protocol.

An illustrative signing contract **HMAC-SPRING-SECURITY-V1**:

```text
HMAC-SPRING-SECURITY-V1
POST
/v1/payments
merchantId=m-42
content-type:application/json
client-id:client-42
key-id:k-demo-01
x-timestamp:1795856400
x-nonce:AAAAAAAAAAAAAAAAAAAAAA
<lowercase-hex-SHA256(raw-body)>
```

This is **10 lines**, LF-delimited, with no trailing LF. `method`, `path`, `query`, `Content-Type`, client/key IDs, timestamp, nonce, and body bytes must come from the **actual received HTTP request** under a published canonical contract.

### 13.1. Domain-Layer Verification Pipeline

```mermaid
flowchart TD
    A[HTTP signed request] --> B[Strict parse + body bound + duplicate header guard]
    B --> C[Validate clientId/keyId/timestamp/nonce/signature]
    C --> D[Resolve trusted key descriptor by scope]
    D --> E{State active/verify-only and time valid?}
    E -- No --> X[Reject, no SecurityContext Authentication]
    E -- Yes --> F[Get secret material or HSM MAC]
    F --> G[Canonicalize actual method/URI/headers/body]
    G --> H[HMAC-SHA256 compare full tag]
    H --> I{MAC matches?}
    I -- No --> X
    I -- Yes --> J[Timestamp freshness window]
    J --> K[Atomic nonce reserve by authenticated principal]
    K --> L{Nonce fresh?}
    L -- No --> X
    L -- Yes --> M[VerifiedCaller from catalog + authorities]
    M --> N[Set Authentication in fresh SecurityContext]
    N --> O[Spring authorization + resource access checks]
```

**Note on key rotation:** requests with `keyId=k-old` must be verified using **the exact secret k-old** if the key is still `VERIFY_ONLY` within grace; never try every secret or fall back when a key is `REVOKED`. Session/stateless context settings do not override key lifecycle rules.

### 13.2. Nonce Must Be Reserved Before Creating Context

If HMAC matches but the nonce has already been used:

```text
HMAC matches = true
ReplayStore.reserveOnce(principal, nonce) = false
-> HmacRejectedException
-> no authenticated SecurityContext
-> 401 / API-specific auth error
```

Never set an authenticated context and check replay downstream, because other filters or controllers might already begin processing.

## 14. Golden HMAC Test Vector to Confirm Domain Verifier Output

**Public test-only data**—never use as a production credential:

```text
Raw key, 32 bytes, HEX:
00112233445566778899aabbccddeeff00112233445566778899aabbccddeeff

JSON body (56 UTF-8 bytes, no final newline):
{"orderId":"O-42","amountMinor":250000,"currency":"VND"}

SHA-256 body, lowercase HEX:
eaeb86c57439a64c80d023bc882535c45ebfcabb7617add8d2a628637faab41a
```

Canonical request **10 LF-delimited lines, 243 UTF-8 bytes**:

```text
HMAC-SPRING-SECURITY-V1
POST
/v1/payments
merchantId=m-42
content-type:application/json
client-id:client-42
key-id:k-demo-01
x-timestamp:1795856400
x-nonce:AAAAAAAAAAAAAAAAAAAAAA
eaeb86c57439a64c80d023bc882535c45ebfcabb7617add8d2a628637faab41a
```

Full HMAC-SHA-256 tag:

```text
Expected HEX (32 bytes):
a777b90704850d0b1cec5dc9bb90b9be274e8fc3a27abac668f974903753c6a1

Expected Base64 Basic padded (44 ASCII chars):
p3e5BwSFDQsc7F3Ju5C5vidOj8OierrGaPl0kDdTxqE=
```

These values were **independently computed from exact raw bytes** to serve as a golden vector. They catch mismatches in canonical strings, body bytes, secret encoding, algorithm, or Base64 encoding.

### 14.1. A Valid HMAC Alone Does Not Mean Set Context

Even if the tag matches the golden vector, if that key is `REVOKED`, the timestamp is expired, or the nonce was already used, `HmacVerificationService.verify` must reject and **must not return `VerifiedCaller`**.

Timestamp `1795856400` and the all-`A` nonce are **fixed fixtures**; production requires fresh timestamps and a new CSPRNG nonce per HTTP attempt.

### 14.2. Java 17 Test Vector Independent of Spring Security

```java
import static org.junit.jupiter.api.Assertions.*;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.Base64;
import java.util.HexFormat;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import org.junit.jupiter.api.Test;

class HmacSpringSecurityV1VectorTest {

    @Test
    void canonicalAndTagMatchIndependentFixture()
            throws Exception {

        byte[] body = (
                "{\"orderId\":\"O-42\","
                + "\"amountMinor\":250000,"
                + "\"currency\":\"VND\"}"
        ).getBytes(StandardCharsets.UTF_8);

        assertEquals(56, body.length);

        String digest = HexFormat.of().formatHex(
                MessageDigest.getInstance("SHA-256").digest(body));

        assertEquals(
                "eaeb86c57439a64c80d023bc882535c45ebfcabb7617add8d2a628637faab41a",
                digest);

        byte[] canonical = String.join("\n",
                "HMAC-SPRING-SECURITY-V1",
                "POST",
                "/v1/payments",
                "merchantId=m-42",
                "content-type:application/json",
                "client-id:client-42",
                "key-id:k-demo-01",
                "x-timestamp:1795856400",
                "x-nonce:AAAAAAAAAAAAAAAAAAAAAA",
                digest)
                .getBytes(StandardCharsets.UTF_8);

        assertEquals(243, canonical.length);

        byte[] key = HexFormat.of().parseHex(
                "00112233445566778899aabbccddeeff"
                + "00112233445566778899aabbccddeeff");

        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(key, "HmacSHA256"));
        byte[] tag = mac.doFinal(canonical);

        assertEquals(
                "a777b90704850d0b1cec5dc9bb90b9be274e8fc3a27abac668f974903753c6a1",
                HexFormat.of().formatHex(tag));

        assertEquals(
                "p3e5BwSFDQsc7F3Ju5C5vidOj8OierrGaPl0kDdTxqE=",
                Base64.getEncoder().encodeToString(tag));
    }
}
```

This test vector exercises the Java crypto API and **does not verify `SecurityContext` itself**. The MockMvc sections below verify when Spring Security publishes the authenticated principal.

## 15. Preventing Duplicate Headers and Untrusted Request Identity

HMAC canonicalization easily breaks if the gateway, servlet container, and verifier interpret a header differently.

Example:

```http
X-Client-Id: client-42
x-client-id: client-99
```

If the gateway uses the first value to check the MAC while the backend uses the last value to identify the principal, the system suffers from **identity confusion**.

For fields required by the protocol to have **strictly one value** (client ID, key ID, timestamp, nonce, signature), the HTTP adapter should:

- Reject duplicate header fields, including case variants in header names.
- Reject values containing delimiters or control characters violating the contract.
- Explicitly define whether combined values are allowed; by default this profile **forbids** them.
- Never trim/normalize headers outside the canonical contract.
- Bound header/body sizes and route paths.
- Never trust `X-Authenticated-Principal`/`X-Role` sent from the Internet.

### 15.1. Illustrative Singleton Header Check

```java
import java.util.ArrayList;
import java.util.Collections;
import jakarta.servlet.http.HttpServletRequest;

public final class SignedHeaderReaderV1 {
    private SignedHeaderReaderV1() {}

    public static String one(
            HttpServletRequest request, String headerName) {
        var enumeration = request.getHeaders(headerName);
        if (enumeration == null) {
            throw new HmacRejectedException();
        }
        var values = Collections.list(enumeration);

        if (values.size() != 1) {
            throw new HmacRejectedException();
        }
        String value = values.get(0);
        if (value == null || value.isBlank()
                || value.indexOf('\r') >= 0
                || value.indexOf('\n') >= 0) {
            throw new HmacRejectedException();
        }
        return value;
    }
}
```

**Important limitation:** once a proxy/container has **merged duplicate fields into a single string**, `getHeaders` can no longer prove the wire request had a single field. Require **ingress/gateway to reject ambiguities prior to normalization** and test end-to-end. This snippet is only one defensive layer at the servlet adapter.

### 15.2. Multi-Tenant Metadata Must Match the Authenticated Principal

`X-Tenant-Id` may help select the candidate secret, yet `VerifiedCaller.principal.tenantId` must come from the **trusted record after MAC**. If the path targets tenant-99 while the HMAC principal belongs to tenant-42, authorization must deny; under a strict contract, the verifier can reject immediately on canonical signed tenant/path mismatch.

Never accept self-declared roles:

```http
X-Roles: ROLE_ADMIN
X-Permissions: payments:create,users:delete
```

These headers **never become `GrantedAuthority`s**, even if an attacker attaches a valid signature from a low-privilege client. Authorities must originate from server-side policy.


## 16. Controller Consumes Principal from SecurityContext, Not from Headers

After the HMAC filter places `Authentication` into `SecurityContextHolder`, Spring MVC can inject the principal into controllers using `@AuthenticationPrincipal`.

Example:

```java
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/v1")
public final class PaymentControllerV1 {
    private final PaymentService paymentService;

    public PaymentControllerV1(PaymentService paymentService) {
        this.paymentService = paymentService;
    }

    public record PaymentInput(
            String orderId, long amountMinor, String currency) {}

    @PostMapping("/payments")
    public ResponseEntity<String> createPayment(
            @AuthenticationPrincipal
            HmacIdentityV1.HmacPrincipal principal,
            @RequestParam String merchantId,
            @RequestBody PaymentInput body) {

        // principal was constructed from HMAC VerifiedCaller,
        // NOT from request.getHeader("X-Client-Id").
        String paymentId = paymentService.create(
                principal, merchantId, body);
        return ResponseEntity.ok(paymentId);
    }

    public interface PaymentService {
        String create(
                HmacIdentityV1.HmacPrincipal principal,
                String merchantId, PaymentInput body);
    }
}
```

For `@AuthenticationPrincipal` to return the right object, `Authentication.getPrincipal()` must contain the `HmacIdentityV1.HmacPrincipal` attached by the filter. Without an authenticated principal, the endpoint must be blocked by the chain before the controller runs.

**Never write:**

```java
@PostMapping("/payments")
public String insecure(
        @RequestHeader("X-Client-Id") String clientId,
        @RequestBody PaymentInput input) {
    // WRONG if clientId is trusted as the business principal.
    return paymentService.payAsClient(clientId, input);
}
```

An Internet-supplied header does not become a trusted identity merely by being named `X-Client-Id`. Even if the filter signs that header, the controller should still rely on **the verified, record-bound principal** to prevent bypasses on endpoints missing filters or behind misconfigured gateways.

### 16.1. `Authentication#getName` and Principal Type

Because `HmacPrincipal` implements `java.security.Principal`, `Authentication.getName()` can supply a suitable name string. However, **authorization should not parse the tenant out of a concatenated name string** when a principal record with separate fields is available.

Prefer:

```java
var authentication =
        SecurityContextHolder.getContext().getAuthentication();

if (authentication != null
        && authentication.getPrincipal()
                instanceof HmacIdentityV1.HmacPrincipal principal) {
    String tenantId = principal.tenantId();
    String clientId = principal.clientId();
    String principalId = principal.principalId();
}
```

On entry points outside the HMAC chain, `Authentication` may be a different type. Check types or design explicit security chains before casting.

## 17. Method Security and Resource-Level Authorization

In the sample `SecurityFilterChain`, `hasAuthority("payments:create")` only verifies operation-type permission. To prevent a client in Tenant A from creating a payment for Tenant B's merchant, **resource-owner-based authorization** is required.

Enable method security per application needs:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;

@Configuration
@EnableMethodSecurity
public class HmacMethodSecurityConfigV1 {}
```

Authorization bean:

```java
import org.springframework.stereotype.Component;

@Component("merchantPolicy")
public final class MerchantPolicyV1 {
    private final MerchantOwnershipStore ownership;

    public MerchantPolicyV1(MerchantOwnershipStore ownership) {
        this.ownership = ownership;
    }

    public boolean mayCreatePayment(
            HmacIdentityV1.HmacPrincipal principal,
            String merchantId) {

        if (principal == null || merchantId == null
                || !merchantId.matches("m-[0-9]{1,12}")) {
            return false;
        }

        // Tenant/client/principal from Authentication
        // is verified against the policy/source of truth.
        return ownership.isAllowed(
                principal.tenantId(),
                principal.principalId(),
                merchantId,
                "payments:create");
    }

    public interface MerchantOwnershipStore {
        boolean isAllowed(
                String tenantId,
                String principalId,
                String merchantId,
                String permission);
    }
}
```

At the service layer:

```java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

@Service
public class AuthorizedPaymentServiceV1 {

    @PreAuthorize(
        "hasAuthority('payments:create') && "
      + "@merchantPolicy.mayCreatePayment("
      + "authentication.principal, #merchantId)")

    public String createPayment(
            String merchantId, PaymentControllerV1.PaymentInput body) {
        // Runs ONLY after HMAC auth + resource authorization pass.
        return "payment-created";
    }
}
```

**Notes:**

- `@PreAuthorize` executes via Spring method-security proxy interception; **self-invocation** within the same bean can bypass the proxy, so design service invocation boundaries accordingly.
- Permissions in `Authentication.authorities` must come from **trusted policy**, never from request headers.
- For tenant/resource authorization, consult authoritative ownership data rather than merely comparing `principal.tenantId` against a caller-supplied JSON field.
- Business permissions can change without rotating keys; maintain separate cache/policy invalidation.
- If method security is disabled or annotations fail to apply due to bean wiring, **never** assume the HMAC filter alone enforced every permission.

### 17.1. Never Let the HMAC Filter Auto-Grant Admin Rights

Wrong:

```java
if (signatureMatches) {
    authorities = List.of(
        new SimpleGrantedAuthority("ROLE_ADMIN"));
}
```

A matching MAC proves **possession of the credential's secret**. Roles, scopes, and merchant ownership must be mapped from a **trusted client registration/authorization service**, never defaulting to maximum privileges.

## 18. SecurityContext and Key Rotation

A client may hold two key versions during a planned rotation:

```text
tenant-42/client-api
  k-2026-10: VERIFY_ONLY, valid until grace deadline
  k-2026-11: CURRENT_SIGNER
```

On each request, the verifier resolves the key version from the signed `clientId/keyId`; if the key is still verify-eligible and the MAC is valid, both A and B can produce **the same principal**:

```text
Request A:
  HMAC(secret A, canonical request A)
  -> principal = tenant-42 / svc-payments-42

Request B:
  HMAC(secret B, canonical request B)
  -> principal = tenant-42 / svc-payments-42
```

**The key version changes while the authenticated principal can remain stable.** That is why controllers should not treat `keyId` as the identity or idempotency scope. `keyId` can be retained as **safe audit metadata** in the verified result, whereas resource authorization relies on principal, tenant, and policy.

### 18.1. A Revoked Key Must Never Produce a Successful SecurityContext

```text
MAC(secret A, canonical) matches = true
Key A state                  = REVOKED

HmacVerificationService.verify(...) -> reject
HmacAuthenticationFilterV1         -> no authenticated context, 401
```

A mathematically valid MAC does not override **credential lifecycle policy**. If a verifier node caches stale state, it could accept A after revocation; enforce **cache invalidation/short TTL/authoritative revocation checks** per SLA.

### 18.2. Do Not Create Sessions to Support Key Rotation

When a client switches from A to B between two HTTP attempts, there is no need to retain Request A's `Authentication` in a session. Request B verifies using B, then creates a **fresh context** containing the same principal if policy permits.

Never use `SecurityContext` as a key cache, current-key pointer, or secret manager.

## 19. Async Servlets, Executors, and ThreadLocal Context Propagation

`SecurityContextHolder` uses ThreadLocal by default in standard servlet applications, so the following code **cannot safely assume** the context will appear inside another worker thread:

```java
import java.util.concurrent.CompletableFuture;

CompletableFuture.runAsync(() -> {
    var auth = SecurityContextHolder
            .getContext().getAuthentication();

    // May be null or lack the original context.
    // Never read tenant directly from HTTP headers here.
});
```

### 19.1. When Context Must Be Propagated to a Task

Spring Security provides helpers such as `DelegatingSecurityContextRunnable`, `DelegatingSecurityContextCallable`, and `DelegatingSecurityContextExecutor` to **intentionally capture/propagate context** and clear the context on the target thread upon completion.

Illustrative example:

```java
import java.util.concurrent.Executor;
import org.springframework.security.concurrent.DelegatingSecurityContextExecutor;
import org.springframework.security.core.context.SecurityContextHolder;

public final class HmacContextTaskDispatchV1 {
    public static void enqueueWithContext(
            Executor underlyingExecutor,
            Runnable work) {

        var secured = new DelegatingSecurityContextExecutor(
                underlyingExecutor);

        // Submit while the request's SecurityContext is still valid.
        secured.execute(work);
    }
}
```

**Caution:** propagating context **does not automatically extend authorization**. If a task executes after the HTTP request finishes, roles/tenant permissions might already be revoked. For long-running tasks, use **explicit immutable job identities + server-side reauthorization** or a dedicated service account per threat model, rather than implicitly treating an old request context as permanent permission.

### 19.2. Do Not Switch Casually to `MODE_INHERITABLETHREADLOCAL`

`MODE_INHERITABLETHREADLOCAL` can copy values when **new child threads are spawned**, yet **thread pools** reuse worker threads, causing stale timing or missing cleanup. It is not a universal solution for `@Async`/`CompletableFuture`.

### 19.3. `OncePerRequestFilter` and Dispatches

`OncePerRequestFilter` behaves per **request dispatch** and exposes hooks for async/error dispatches. This lesson's example intentionally supports **sync-only** and does not handle `ReadListener`. Never assume the filter automatically re-executes properly on every async/error thread.

For async HTTP, design explicit propagation/security context lifecycles, and test response re-dispatch and exception paths. Never store a verified principal in a mutable global field of the filter to "share" across threads.

### 19.4. WebFlux Does Not Use the Same Servlet Approach

Reactive applications use **`SecurityWebFilterChain`**, `WebFilter`, and `ReactiveSecurityContextHolder` (Reactor Context), rather than `OncePerRequestFilter` + servlet ThreadLocal as the primary mechanism.

Do not copy the servlet filter above directly into Spring WebFlux expecting context propagation to work. The HMAC verifier can still share **canonicalization logic and secret key policy**, yet the adapter, body handling, and security context propagation follow a different architecture.

## 20. Testing the Filter: Context Exists in the Chain, Cleared After the Request

To test `SecurityContext` attachment in isolation, you can use a **unit-test-only** fake verifier returning a fixed `VerifiedCaller`. This is **not a production verification service**, as it does not check real signatures.

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.List;
import java.util.concurrent.atomic.AtomicBoolean;
import jakarta.servlet.FilterChain;
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.security.authentication.BadCredentialsException;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.web.AuthenticationEntryPoint;

class HmacAuthenticationFilterV1Test {

    private static final AuthenticationEntryPoint ENTRY_POINT =
            (request, response, ex) -> response.sendError(401);

    private static HmacIdentityV1.VerifiedCaller trustedTestResult() {
        return new HmacIdentityV1.VerifiedCaller(
                new HmacIdentityV1.HmacPrincipal(
                        "tenant-42", "svc-payments-42", "client-42"),
                "k-demo-01",
                List.of(new SimpleGrantedAuthority(
                        "payments:create")));
    }

    @Test
    void verifiedCallerIsVisibleOnlyWithinFilterChain()
            throws Exception {

        // Intentional stub: tests filter/context, NOT HMAC.
        HmacVerificationService fake =
                (request, body) -> trustedTestResult();

        var filter = new HmacAuthenticationFilterV1(
                fake, ENTRY_POINT);

        var request = new MockHttpServletRequest(
                "POST", "/v1/payments");
        request.setContentType("application/json");
        request.setContent("{}".getBytes(
                java.nio.charset.StandardCharsets.UTF_8));
        var response = new MockHttpServletResponse();

        AtomicBoolean reached = new AtomicBoolean();
        FilterChain chain = (req, res) -> {
            reached.set(true);
            var auth = SecurityContextHolder
                    .getContext().getAuthentication();

            assertNotNull(auth);
            assertTrue(auth.isAuthenticated());
            assertNull(auth.getCredentials());
            assertEquals(
                    "tenant-42:svc-payments-42",
                    auth.getName());
            assertTrue(auth.getAuthorities().stream()
                    .anyMatch(a -> a.getAuthority()
                            .equals("payments:create")));
        };

        filter.doFilter(request, response, chain);

        assertTrue(reached.get());
        assertNull(SecurityContextHolder.getContext()
                .getAuthentication(),
                "Authentication must not leak after request");
    }

    @Test
    void failedVerificationNeverExposesAuthentication()
            throws Exception {

        HmacVerificationService fake =
                (request, body) -> {
                    throw new HmacRejectedException();
                };
        var filter = new HmacAuthenticationFilterV1(
                fake, ENTRY_POINT);

        var request = new MockHttpServletRequest(
                "POST", "/v1/payments");
        var response = new MockHttpServletResponse();

        FilterChain mustNotRun = (req, res) ->
                fail("Invalid HMAC must stop the chain");

        filter.doFilter(request, response, mustNotRun);

        assertEquals(401, response.getStatus());
        assertNull(SecurityContextHolder.getContext()
                .getAuthentication());
    }

    @Test
    void unavailableVerifierMustFailClosed()
            throws Exception {

        HmacVerificationService fake =
                (request, body) -> {
                    throw new HmacVerificationUnavailableException(
                            "backend unavailable", null);
                };

        var filter = new HmacAuthenticationFilterV1(
                fake, ENTRY_POINT);
        var response = new MockHttpServletResponse();

        filter.doFilter(
                new MockHttpServletRequest(
                        "POST", "/v1/payments"),
                response,
                (req, res) -> fail("Must not run business code"));

        assertEquals(503, response.getStatus());
        assertNull(SecurityContextHolder.getContext()
                .getAuthentication());
    }
}
```

**Limitation:** a fixed `fake verifier` tests only **Spring context integration**. Keep it separate from Golden HMAC tests and end-to-end integration tests; never conflate the two kinds of evidence.

### 20.1. Testing Two Consecutive Requests on the Same Thread

Add a sequence test:

```text
Request 1: fake verifier SUCCESS -> context visible in downstream
Request 1 end -> SecurityContextHolder empty
Request 2: fake verifier REJECT -> chain not called, response 401
Request 2 end -> SecurityContextHolder empty
```

This is a vital test because servlet containers **reuse worker threads**. If a context remains on the thread after an exception, the next request could see the previous request's principal.

## 21. Testing MockMvc/Spring Security Chain: Authentication vs. Authorization

Filter unit tests do not cover `SecurityFilterChain`, `authorizeHttpRequests`, or `@PreAuthorize`. For Spring MVC, add tests running **the real Spring Security filter chain**, using:

- `@SpringBootTest` + `@AutoConfigureMockMvc` to verify application wiring.
- `@WebMvcTest` importing security configuration and appropriate dependency mocks.
- `MockMvcBuilders.webAppContextSetup(...).apply(springSecurity())` when configuring manually.
- `spring-security-test` for context assertions and test helpers.

**Note:** `@WithMockUser` or `SecurityMockMvcRequestPostProcessors.user(...)` helps test **authorization**, yet they **pre-populate a mock authentication**, and therefore **do not prove the HMAC filter verifies real requests**. For HMAC E2E, send truly signed requests through the filter and verify against the verifier/nonce store.

### 21.1. Cases Required in MockMvc

| Request | HMAC Verification | Authorities | Expectation |
| --- | --- | --- | --- |
| Missing HMAC | Reject | — | 401; controller does not run |
| Invalid MAC | Reject | — | 401; no principal set |
| Nonce replay | Reject | — | 401; request has no side effects |
| Revoked key | Reject | — | 401; no context created |
| Secret store down | Unavailable | — | 503 or policy error, never accept |
| Valid MAC | Verified | `payments:create` | Passes route authorization |
| Valid MAC | Verified | Lacks `payments:create` | 403 |
| Valid MAC, valid role | Verified | `payments:create` | 403 if merchant ownership fails |
| Altered body | Reject | — | 401; body never reaches controller |
| HTTP body too large | Reject | — | 413 |
| Request A ok then Request B missing MAC | B rejected | — | 401, does not inherit A's auth |
| Header claim `X-Roles: ROLE_ADMIN` | MAC still valid with low-scope credential | `payments:read` | Cannot self-elevate roles |
| Gateway route tenant mismatches signed tenant | Reject | — | 401/400 per contract |
| Request with old `VERIFY_ONLY` key ID in grace | Verified if MAC/freshness valid | Trusted policy | May proceed |
| Request with old `REVOKED` key ID | Reject | — | 401 even when tag matches |

### 21.2. Verifying SecurityContext Is Not Persisted in Session

A solid integration test sends **two consecutive requests sharing a session/cookie context** (if a client happens to send cookies):

1. Request A with valid HMAC returns 2xx/4xx business status depending on payload.
2. Request B **with no signature** replays A's cookie/session.
3. B must return **401**, never restoring an authenticated HMAC principal from `HttpSession`.

Also verify `SessionCreationPolicy.STATELESS` is applied to the right security chain and no other filter inadvertently persists context/session.

## 22. Key State, Nonce, and SecurityContext Under Concurrency Failures

### 22.1. Nonce Reservation Race

Two requests with identical `(authenticated principal, nonce)` arrive at two API pods:

```mermaid
sequenceDiagram
    participant R1 as Request 1 / Node A
    participant R2 as Request 2 / Node B
    participant S as Atomic replay store
    R1->>R1: Valid HMAC
    R2->>R2: Valid HMAC
    R1->>S: SET NX replay(principal,N1)
    R2->>S: SET NX replay(principal,N1)
    S-->>R1: accepted
    S-->>R2: duplicate
    R1->>R1: Create authenticated SecurityContext
    R2->>R2: No authenticated context, return 401
```

Never use a local `HashSet` when multiple nodes receive signed requests; the replay store must support **atomic insert-if-absent** with a TTL matching the timestamp window. A duplicate request must **never** enter the controller with a principal verified on another node.

### 22.2. Tenant Scoping of Nonces

If `principalId` is not globally unique, the replay key must be scoped by tenant:

```text
replayKey = (
  protocolVersion,
  authenticatedTenantId,
  authenticatedPrincipalId,
  nonce
)
```

Do not include `keyId` by default if single-use nonce policy applies across key rotation for the same principal. A new key ID must not give a replayed request an opening to reuse an old nonce.

### 22.3. Rotation and Caching

When key A transitions `VERIFY_ONLY → REVOKED`, the verifier must stop accepting A within the revocation SLA, even if a JVM caches raw secret A. If A were still verified on one node and a context built, Spring Security authorization **would not automatically know key A was revoked**; hence key lifecycle state must be checked **before creating `Authentication`**.

### 22.4. Idempotency After Rotation

A payment retry can use key B, a new timestamp/nonce, and a new signature while **retaining the `Idempotency-Key` for the same business intent**. Anti-replay decides whether an HTTP attempt is replayed; business idempotency prevents double charges. `SecurityContext` holds only the current attempt's principal/authorities, never acting as an idempotency ledger.

## 23. Gateway Trust Boundary and SecurityContext

A common architecture:

```text
Client
  |
  v
CDN/WAF
  |
  v
API Gateway (public path)
  |
  +-- Option A: verify HMAC here
  |
  v
Spring Boot backend
  |
  +-- Option B: verify HMAC here (trusted public request metadata)
  |
  v
Business service
```

### 23.1. If Verifying HMAC at the Gateway

The gateway can generate an **internal identity assertion** (e.g., signed metadata or mTLS-protected header) for the backend. The Spring Security backend needs a dedicated adapter that authenticates **the gateway's identity and assertion** before constructing `Authentication`.

**Never** read directly:

```java
// WRONG: Internet clients can send this header themselves.
String principal = request.getHeader(
        "X-Authenticated-Principal");
SecurityContextHolder.getContext().setAuthentication(
        someTrustedToken(principal));
```

The gateway must **strip** all incoming identity assertion headers, protect backend routes from direct Internet access, and internally sign/verify assertions or use an equivalent trust mechanism.

### 23.2. If Verifying HMAC at the Backend

A reverse proxy may rewrite `/v1/payments` to `/internal/payments`. The backend needs a **gateway-protected source of the public raw request target**, or must verify before rewriting. Never read client-sent `X-Original-URI` as trusted data for computing canonical requests.

### 23.3. Never Reserve the Same Nonce Twice

If the gateway already verifies and reserves the nonce and the backend runs full `HmacVerificationService` again, the backend will reject valid requests as replays. Establish **one authentication boundary** or isolate internal assertion trust so you never accidentally run two nonce consumers in the same pipeline.

### 23.4. Identity and Authority Headers Are Not Trusted Merely Because of TLS

TLS to the API gateway only protects **transport**; it does not mean Internet clients are permitted to set arbitrary identity headers. Distinguish **client-to-gateway TLS**, **gateway-to-backend mTLS/service identity**, and **verified principal assertions**.

## 24. Common Failures When Using SecurityContext with HMAC

| Symptom | Likely Cause | How to Check |
| --- | --- | --- |
| 401 despite valid HMAC | Filter didn't run on matching chain | Check `securityMatcher`/filter order |
| 401 when calling controller with `@RequestBody` | Filter read body, controller sees empty body | Use replayable body contract |
| 403 after verification | Missing authority or resource-level permission | Check trusted authorities/tenant ownership |
| Controller sees prior request's principal | ThreadLocal not cleared or bad context cache | Check `finally`/`SecurityContextHolderFilter` |
| Request missing signature still passes | Old session/anonymous/fallback chain trusted | Check STATELESS, chain precedence, entry point |
| MAC passes at gateway, fails at backend | Rewritten path/query/headers/body | Inspect public canonical contract |
| Two requests with same nonce both accepted | Replay store non-atomic / not multi-node | Concurrency integration test |
| Valid HMAC with revoked key still passes | Stale cache / missing key state check | Check revocation SLA / ledger |
| 401 in one region, 2xx in another after rotation | Key metadata/secret propagation out of sync | Region readiness / cache invalidation |
| Nonce N1 reserved at gateway, backend reports replay | Double verification | Pick a single boundary |
| 403 even though token carries authorities | Authority string mismatch or method security mismatch | Check exact `GrantedAuthority` naming |
| Role determined by header | Broken trust boundary | Use verified policy/catalog |
| Context disappears inside `CompletableFuture` | ThreadLocal not propagated | Explicit controlled propagation/reauthorization |
| Stale context in executor | Context captured too long / no cleanup | Delegating executor or job identity |
| CSRF disabled while app uses cookie login | Mixed browser and machine API auth | Separate chains, restore proper CSRF |
| Filter executes twice | Auto servlet bean registration + security chain registration | Register only in chain / disable global registration |
| Secret appears in logs | Debug exception / `Authentication.toString` | Redact metadata; omit secrets from tokens |

### 24.1. Proper Logging Without Leaking HMAC Secrets

Safe to log:

```text
requestId=R123
result=AUTHENTICATED
tenantId=tenant-42
principalId=svc-payments-42
keyId=k-demo-01
canonicalProfile=HMAC-SPRING-SECURITY-V1
authzResult=DENIED
```

Never log raw HMAC keys, Base64 secret text, expected tags, full raw auth headers, or sensitive request payloads indiscriminately. Key IDs and principals may also be sensitive and must follow retention/PII policies.

## 25. SecurityContext Integration Test Matrix

### 25.1. Unit Tests for Filter and Context Lifecycle

| ID | Scenario | Expectation |
| --- | --- | --- |
| U01 | Verifier returns valid `VerifiedCaller` | Sets authenticated token inside chain |
| U02 | Token holds typed principal record | `@AuthenticationPrincipal` reads right tenant/client |
| U03 | Token has `credentials=null` | Does not store raw secret/tag |
| U04 | Authorities from trusted record | Does not read from `X-Roles` |
| U05 | HMAC rejected | 401, chain not invoked |
| U06 | Verifier unavailable | 503/fail closed, chain not invoked |
| U07 | Body exceeds limit | 413, context not set |
| U08 | Exact-byte body | Controller reads intact body |
| U09 | Downstream chain throws exception | `finally` clears ThreadLocal |
| U10 | Two consecutive requests on same thread | Second request does not receive first request's auth |
| U11 | Revoked key | No `VerifiedCaller`/context |
| U12 | Nonce replay | No context |
| U13 | Full 32-byte HMAC tag | Parser/verification accepts if MAC matches |
| U14 | Truncated HMAC tag | Rejected |
| U15 | Body altered after signing | Rejected |
| U16 | Key ID altered after signing | Rejected |
| U17 | Client ID altered after signing | Rejected |
| U18 | Timestamp outside window | Rejected |
| U19 | Noncanonical Base64 signature | Rejected |
| U20 | Spoofed role/tenant input | Cannot elevate role or switch tenant |
| U21 | `SecurityContextHolder` initially holds stale token | Filter clears then verifies anew |
| U22 | No verified principal on failure path | Authentication is null/untrusted |

### 25.2. Integration/MockMvc Tests

| ID | Scenario | Expectation |
| --- | --- | --- |
| I01 | Valid HMAC request, scope `payments:create` | Enters controller per route policy |
| I02 | Valid HMAC, missing `payments:create` | 403 |
| I03 | Valid HMAC, wrong merchant ownership | 403 |
| I04 | Unsigned request sending cookie from prior request | 401 |
| I05 | Anonymous caller injects `X-Authenticated-Principal` | Not authenticated |
| I06 | Filter chain misses a sensitive endpoint | Test catches route bypass |
| I07 | HMAC filter bean registered twice | Test catches double nonce reservation |
| I08 | HTTP duplicate `X-Client-Id` | Rejected at ingress/adapter |
| I09 | HTTP duplicate `X-Key-Id` | Rejected |
| I10 | HTTP duplicate signature | Rejected |
| I11 | Gateway rewritten URI | MAC mismatch or trusted metadata flow |
| I12 | Content-Type normalized outside contract | Rejected or proper canonical policy |
| I13 | Different JSON body whitespace | Follows raw-body hash contract |
| I14 | Key `VERIFY_ONLY` within grace | Accepted if policy/MAC/freshness pass |
| I15 | Key `REVOKED` | Rejected even if MAC matches |
| I16 | Nonce N1 sent concurrently to 2 pods | Only one reservation succeeds |
| I17 | Cross-tenant nonce with identical principal name | Replay scope isolated by tenant |
| I18 | Secret store timeout | Fail closed |
| I19 | Redis replay store timeout | Business logic not invoked |
| I20 | Multi-region key rotation state skew | Test propagation/alerting |
| I21 | Auth context in async task | Follows explicit propagation policy |
| I22 | Long-lived async task after request | Does not automatically rely on stale rights |
| I23 | Gateway verifies and backend consumes nonce again | Test catches double consumption |
| I24 | `@PreAuthorize` self-invocation bypassing proxy | Security test catches bad call path |
| I25 | Valid HMAC request produces 500 response | Next request does not retain old auth |
| I26 | Backend receives protected identity assertion with bad signature | Rejected |
| I27 | Replayed with still-valid timestamp | 401, no side effects |
| I28 | Payment retry with fresh nonce and same Idempotency-Key | Single business operation |
| I29 | Key material swapped under same key ID | MAC mismatch/rotation policy rejection |
| I30 | Test using `@WithMockUser` | Asserts authz only, never used as HMAC proof |

### 25.3. Fault Injection for Spring Chain and Context Lifecycle

```text
F1. Secret manager times out after header parse, before MAC.
F2. Valid MAC, but Redis reserveOnce times out.
F3. Replay reserveOnce returns duplicate.
F4. Downstream controller throws RuntimeException after context set.
F5. A request fails 401, then the servlet thread is reused for a new request.
F6. Proxy rewrites signed path in one region.
F7. One region holds stale ACTIVE metadata after revocation.
F8. Async task runs after HTTP request ends and key was just revoked.
F9. HmacAuthenticationFilterV1 accidentally registered twice.
F10. SecurityFilterChain matcher misses a new payment endpoint.
F11. Sending X-Roles: ROLE_ADMIN on a request with a low-privilege principal's MAC.
F12. Reusing Idempotency-Key across tenants.
```

Every test must assert **whether the request created an authenticated `SecurityContext`**, **which crypto/replay evidence was checked**, **whether context leaked to another request/thread**, and **whether business authorization was enforced**.

## 26. Code Review Checklist for HMAC SecurityContext

A PR integrating HMAC with Spring Security must verify:

- [ ] `SecurityFilterChain` protects **every route requiring HMAC**.
- [ ] `OncePerRequestFilter` executes only once inside the security chain; no double servlet registration.
- [ ] `Authentication` is created **only after** full-tag HMAC validation, key ownership/lifecycle, freshness, and atomic replay reservation.
- [ ] `clientId`/`keyId`/`tenantId` from headers are treated as **untrusted lookup hints** prior to MAC.
- [ ] Principal and authorities originate from trusted key/authorization records.
- [ ] `SecurityContextHolder.createEmptyContext()` sets a fresh context; never share a mutable instance.
- [ ] `credentials=null` or no raw key/signature retained in context.
- [ ] Filter clears the holder on success, failure, and exception paths.
- [ ] Header-auth API uses `STATELESS` + `NullSecurityContextRepository` when policy disallows persistence.
- [ ] Never trust an old session/cookie to replace per-request HMAC signatures.
- [ ] CSRF is decided per authentication mechanism, never disabled globally when browser cookie auth exists.
- [ ] Body is hashed from **raw bytes** and MVC re-reads the exact same content.
- [ ] Body/header/query size limits and duplicate signed headers are enforced at ingress/adapter.
- [ ] 401 for authentication failure, 403 for authenticated-but-denied, 503 for verification infrastructure unavailable per contract.
- [ ] Spring `@PreAuthorize` or resource policy enforces merchant/tenant ownership independently of MAC.
- [ ] Authentication does not survive into async workers unless context is intentionally propagated or a dedicated service identity is established.
- [ ] WebFlux uses reactive `SecurityContext` instead of servlet filters.
- [ ] Key rotation/grace/revocation caches are not bypassed by context/session persistence.
- [ ] Request retries generate fresh timestamp/nonce/signature; business Idempotency-Key stays stable for the same intent.
- [ ] Key caches do not leak across clients/tenants; nonce store is atomic across all verifier nodes.
- [ ] Gateway identity assertions are protected; Internet-supplied auth headers are never trusted.
- [ ] Golden vectors and MockMvc/Servlet integration tests keep responsibilities distinct.
- [ ] Logs/audits never contain raw secrets, expected MACs, or full sensitive signed requests.

## 27. Hands-On Exercise: Protecting a Spring Boot API with HMAC

A payment API is built on Java 17, Spring MVC, and Spring Security. Partner `client-42` calls `POST /v1/payments` with HMAC over canonical method/path/query/headers/body. The system includes a secret manager, key catalog, Redis replay store, API gateway, and two regions.

**Questions:**

1. What does `SecurityContext` store? What is `SecurityContextHolder` used for?
2. In HMAC authentication, when is `setAuthentication` allowed?
3. Why shouldn't `X-Client-Id` be used as the authenticated principal prior to MAC?
4. Should `credentials` in a Spring Security token retain the production shared secret?
5. Should the `payments:create` authority come from a header or from what source?
6. Which storage mode does `SecurityContextHolder` use by default in a servlet app?
7. Why do thread pools pose a principal leakage risk if the holder is not cleared?
8. How does `NullSecurityContextRepository` differ from the nonce replay store?
9. Request A succeeds, then Request B lacks a MAC on the same session: what must B return?
10. How does an invalid HMAC signature error differ from missing merchant permission in HTTP status?
11. Should a custom filter placed before `ExceptionTranslationFilter` rely entirely on the exception translator?
12. Why shouldn't a filter read the body and then forward the original request to `@RequestBody`?
13. Does `ContentCachingRequestWrapper` automatically replay the body once the input stream is exhausted?
14. If a JSON payload has identical field values but different whitespace, what happens to the raw body hash?
15. Why must key ID, client ID, and request target be signed?
16. Can a `VERIFY_ONLY` key with a valid MAC within grace create a principal?
17. Does a `REVOKED` key with a valid MAC create an authenticated context?
18. Why should nonce reservation complete before creating the context?
19. Two requests with the same nonce arrive at two pods; what must the replay store outcome be?
20. Why is `@WithMockUser` insufficient to prove HMAC verification works?
21. What is the risk of annotating a filter with `@Component` while also calling `addFilterBefore`?
22. How does `@AuthenticationPrincipal` differ from reading `X-Client-Id` in a controller?
23. Does `@PreAuthorize` guarantee every call within the same bean via self-invocation is intercepted?
24. If a principal has `payments:create` but lacks permission for merchant `m-99`, what is the result?
25. Why isn't `MODE_INHERITABLETHREADLOCAL` an automatic fix for thread pools?
26. In WebFlux, should you use servlet ThreadLocal `SecurityContextHolder` or Reactor Context?
27. When an API gateway verifies HMAC, under what conditions may the backend trust an identity header?
28. If both the gateway and backend reserve the nonce, what can happen?
29. On retry across rotation A→B, which fields change and which stay the same for the same business intent?
30. Name three negative tests proving context never leaks to subsequent requests.

### Suggested Answers

1. `SecurityContext` holds `Authentication`; the holder provides access to it within the processing scope.
2. Only after credential policy, full MAC, freshness, and atomic nonce checks all pass.
3. Headers are unauthenticated and can be forged by any attacker.
4. No; keys/tags do not belong in the context.
5. Trusted credential catalog / authorization policy.
6. Usually `MODE_THREADLOCAL`.
7. Reused threads may observe stale context without cleanup.
8. The repository handles context persistence; the replay store records single-use nonces and is still required for stateless APIs.
9. **401**.
10. Invalid MAC is **401**; authenticated but lacking permission is **403**.
11. Not by default; the filter can invoke the entry point directly depending on ordering.
12. The body stream is consumed; MVC cannot re-read it without a replayable wrapper.
13. It does not guarantee full replayability automatically.
14. The hash differs because raw bytes differ, unless the contract specifies another JSON canonicalization.
15. To bind identity/key/version and target to the MAC.
16. Yes, if policy still permits verification and the request passes all checks.
17. No, revocation rejects before an authenticated context is created.
18. Replayed requests must never be treated as authenticated or cause business side effects.
19. Only one `reserveOnce` succeeds; the other request is rejected.
20. Because it pre-sets `Authentication` without passing a real signature through the verifier.
21. Risks double registration / double nonce reservation.
22. The principal is verified from `SecurityContext`; the header is untrusted input.
23. Not by default; self-invocation can bypass proxy interception.
24. Authorization returns **403**.
25. Pooled threads do not spawn a new child thread per task, so cleanup/propagation is not guaranteed.
26. Use reactive `ReactiveSecurityContextHolder`/Reactor Context.
27. Only when the gateway has verified, stripped spoofed Internet headers, and internal hops are authenticated/protected.
28. The backend treats a valid request as a replay because the gateway already consumed the nonce.
29. New key ID/secret, timestamp, nonce, and MAC; the same intent keeps `Idempotency-Key`.
30. Success followed by missing MAC, failure followed by success, downstream exception followed by next request; always assert no stale `Authentication`.

## 28. Summary

**`SecurityContext` is the bridge** between verifying an HTTP request's HMAC and Spring Security's principal/authorization model. A valid signature has authentication meaning only when the server uses **the right shared secret of the right credential**, canonicalizes method/URI/signed headers/raw body bytes properly, and validates full HMAC-SHA-256, timestamp, nonce, and key lifecycle.

In the **Spring MVC servlet API**, `SecurityContextHolder` normally stores context per ThreadLocal; the filter must create a **fresh `SecurityContext` and authenticated `Authentication` after success**, never promoting unverified `clientId/keyId/tenantId` headers into principals. The context must be cleared on every execution path; HMAC-per-request APIs typically require **STATELESS + NullSecurityContextRepository** rather than session persistence.

Distinguish clearly: **authentication** establishes trusted principal/authorities; **authorization** checks `payments:create`, merchant/tenant/resource rights; **replay protection** blocks reused nonces; **idempotency** prevents duplicate business side effects. Spring Security does not guarantee those properties merely because `SecurityContextHolder.getContext().getAuthentication() != null`.

For production readiness, verify with **golden HMAC vectors, MockMvc/security filter integration, concurrency replay tests, key rotation/revocation, proxy/gateway trust, async context propagation, and no-leak tests across requests**. A sound design ensures each request is **independently proven**, assigned context **at the right moment**, **authorized within its proper scope**, and **leaves no identity behind for other requests**.
