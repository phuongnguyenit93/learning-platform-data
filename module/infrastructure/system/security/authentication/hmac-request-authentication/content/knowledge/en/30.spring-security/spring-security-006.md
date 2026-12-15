# Authenticated Principal in Spring Security for HMAC HTTP Request Authentication

## Learning Objectives

Within the **Spring Security** chapter, the **Authenticated Principal** lesson explains how to bring an **HMAC-authenticated identity** into Spring Security's security model: starting from an HTTP request carrying untrusted `clientId`/`keyId`, through selecting the shared secret of the exact credential, canonical request construction, HMAC verification, and timestamp/nonce anti-replay, to creating an authenticated `Authentication` inside `SecurityContext` so controllers and services can enforce permissions.

This lesson belongs to the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module: designing HTTP request authentication via HMAC with a shared secret, signing method/URI/headers or body under a canonical contract, verifying signatures, preventing replay, managing key rotation, testing proxies/gateways, and **distinguishing authentication from authorization**. Examples use **Java 17, Spring Boot 3 / Spring Security 6, Servlet stack (`jakarta.servlet`)** as the illustrative context; do not assume a standard HMAC authentication library is built into Spring Security.

After this lesson, you will be able to:

- Distinguish **claimed client ID**, **credential key ID**, **authenticated principal**, **authorities**, and **tenant/resource permissions**.
- Describe accurately when an `Authentication` with `isAuthenticated() == true` may be created and why headers like `X-User`, `clientId`, or an unverified signature cannot be trusted.
- Understand the roles of `SecurityContextHolder`, `SecurityContext`, `Authentication.getPrincipal()`, `getAuthorities()`, and `@AuthenticationPrincipal` across the request lifecycle.
- Place an HMAC verifier into `SecurityFilterChain` at the right position, handle 401/403 and dependency failures, and avoid double filter execution or another chain accidentally bypassing HMAC.
- Construct an immutable principal from a **MAC-verified registry record**, without putting raw shared secrets, expected MACs, or the `Authorization` header into the principal.
- Design a canonical HMAC-SHA256 contract including audience, client ID, key ID, method, raw URI, Content-Type, body digest, Idempotency-Key, timestamp, and nonce.
- Use `Mac`, `SecretKeySpec`, `MessageDigest.isEqual`, timestamp windows, and **atomic nonce claims** to drive authentication decisions.
- Understand how to preserve the request body for controllers, gateway/proxy consistency, and the limitations of `ContentCachingRequestWrapper`.
- Practice configuration, filters, verifiers, controllers, and negative tests with Spring Security 6.
- Distinguish an **authenticated principal** from a **principal authorized for a specific tenant/action/resource**, including during key rotation and request retries.

## 1. How Does HMAC Authentication Produce a Principal?

### 1.1. A Claimed Identity Is Not a Proven Identity

A client might send:

```http
POST /api/hmac/v1/payouts?tenant=merchant-a HTTP/1.1
Host: payments.example.test
Content-Type: application/json
Authorization: HMAC-SHA256 clientId="payout-worker", keyId="kid_2026_11", timestamp="<epoch>", nonce="<nonce-b64url>", signature="<mac-b64url>"
Idempotency-Key: <operation-id-b64url>
X-Content-SHA256: <body-digest-b64url>

{"amount":120000,"currency":"VND"}
```

Fields inside `Authorization` prior to verification are merely **caller-supplied claims**. An outsider can put `clientId="payout-worker"`, compute a MAC with their own key, or copy a key ID from logs. **No field proves identity on its own**, and `clientId` **never becomes a principal automatically**.

The server must execute:

```text
Untrusted HTTP bytes
   |
   v
Parse + validate unique Authorization, method, raw URI, headers, body
   |
   v
Lookup (expectedAudience, claimedClientId, claimedKeyId)
   |
   v
Trusted credential record:
  sharedSecretReference + keyStatus + principalId + allowedAuthorities
   |
   v
Recreate canonical bytes + HMAC-SHA256 + compare raw MAC bytes
   |
   v
Timestamp freshness + nonce atomic claim (anti-replay)
   |
   v
Create AUTHENTICATED Authentication with trusted principal
   |
   v
SecurityContextHolder -> SecurityFilterChain -> controller/service
   |
   v
Authorization for tenant/resource/action -> business operation
```

**No registry record, REVOKED key, invalid MAC, out-of-window timestamp, or used nonce → never create an authenticated principal.** Never use a default secret on lookup failure, and never create a valid `SecurityContext` based solely on `clientId`.

### 1.2. Authentication, Principal, and Authorization Are Not Synonymous

| Concept | Example | Meaning |
| --- | --- | --- |
| Claimed identity | `clientId=payout-worker` from header | Untrusted input used to look up a credential. |
| Key identifier | `keyId=kid_2026_11` | Selects a secret/version record, not the raw secret. |
| Authenticated principal | `principalId=svc-payout-worker` from registry after valid MAC | Subject proven to be using a valid credential per policy. |
| Authorities | `payouts:create` granted by policy registry | Coarse permissions used by Spring Security at route/method level. |
| Tenant authorization | `svc-payout-worker` permitted to create payouts in `merchant-a` | Specific check by tenant/action/resource and current policy. |
| Business idempotency | Has `(principal, tenant, operationId)` already committed? | Prevents duplicate side effects; does not authenticate the client. |

A principal may hold `payouts:create` on Tenant A without holding it on Tenant B. A valid HMAC on a URL containing `tenant=B` **does not turn Tenant A's permissions into Tenant B's permissions**.

### 1.3. Identity Should Remain Stable Across Key Rotation

Example:

```text
Credential old:
  audience=payments-api-prod
  clientId=payout-worker
  keyId=K_old
  principalId=svc-payout-worker
  status=RETIRING

Credential new:
  audience=payments-api-prod
  clientId=payout-worker
  keyId=K_new
  principalId=svc-payout-worker
  status=ACTIVE
```

When the client switches from `K_old` to `K_new`, **the authenticated principal can remain the same `svc-payout-worker`**. Do not use `keyId` as the principal when business permissions belong to a service account, because rotation could accidentally alter tenant scopes or idempotency namespaces.

Conversely, if provisioning policy intentionally changes the principal when changing credentials, that is an **identity/permission change**, not merely rotation; it must be approved and tested.

## 2. Spring Security's `Authentication` Model

### 2.1. What Do the Fields Mean?

An `Authentication` typically exposes:

```java
Authentication authentication =
        SecurityContextHolder.getContext().getAuthentication();

Object principal = authentication.getPrincipal();
Object credentials = authentication.getCredentials();
Collection<? extends GrantedAuthority> authorities =
        authentication.getAuthorities();
boolean authenticated = authentication.isAuthenticated();
Object details = authentication.getDetails();
```

In an HMAC integration:

| Spring Security API | Desired Design |
| --- | --- |
| `getPrincipal()` | Immutable identity object taken from the **verified credential record**, not a raw client ID string blindly. |
| `getCredentials()` | `null` (or erased) **after verification**; never retain shared secrets or HMAC signatures in context. |
| `getAuthorities()` | Trusted `GrantedAuthority` instances from policy/registry, never taken directly from a header like `scope=admin`. |
| `isAuthenticated()` | `true` **only when the verifier succeeded and the caller is permitted to use the credential**. |
| `getDetails()` | If needed, only redacted/audit-safe request metadata; never store full Authorization or secrets. |

Spring Security **does not natively understand this lesson's custom HMAC scheme**. The developer is responsible for translating a verified HMAC result into a proper `Authentication`; the framework then uses `AuthorizationManager`, method security, and `@AuthenticationPrincipal`.

### 2.2. Principal Is Not the Shared Secret

You can define a clear type:

```java
public record HmacPrincipal(
        String principalId,
        String clientId,
        String audience,
        String keyId
) {}
```

`principalId` is the registered business/service-account identity, while `clientId` and `keyId` assist with auditing/lifecycle. **Never store `byte[] secret`, DEK/KEK, private tokens, expected HMACs, or passwords inside `HmacPrincipal`.**

Depending on the system, the principal might carry a default tenant or claims issued by the *server*. However, if tenant permissions change frequently, **query the authorization policy at the point of use**; never treat a principal snapshot as a permanent permission grant.

### 2.3. Constructing `Authentication` After Verification Succeeds

In Spring Security 6, one straightforward approach is:

```java
List<GrantedAuthority> granted =
        verifiedAuthorities.stream()
                .map(SimpleGrantedAuthority::new)
                .map(x -> (GrantedAuthority) x)
                .toList();

HmacPrincipal principal = new HmacPrincipal(
        verifiedPrincipalId,
        verifiedClientId,
        "payments-api-prod",
        verifiedKeyId);

// Call ONLY AFTER key status, MAC, timestamp, and nonce all pass.
Authentication authentication =
        UsernamePasswordAuthenticationToken.authenticated(
                principal,
                null,       // Never place raw secret into SecurityContext.
                granted
        );

SecurityContext context =
        SecurityContextHolder.createEmptyContext();
context.setAuthentication(authentication);
SecurityContextHolder.setContext(context);
```

Here, `UsernamePasswordAuthenticationToken` is **merely a carrier** for the HMAC-verified principal and authorities. The class name does **not** mean the request uses username/password authentication. If the system needs stronger scheme separation, you can write a custom `HmacAuthenticationToken` extending `AbstractAuthenticationToken`, ensuring the authenticated state is set only by a trusted verifier/`AuthenticationProvider`.

Never call the `.authenticated(...)` factory **immediately after parsing headers**; that bypasses HMAC. If using the `AuthenticationManager`/`AuthenticationProvider` pattern, pass an **unauthenticated request token** to the manager and let only the approved provider return an authenticated token after verification.

### 2.4. Do Not Use `isAuthenticated()` Alone to Determine Trust

In Spring Security, certain tokens representing **anonymous authentication** can report `isAuthenticated() == true` by implementation, even though `AuthorizationManager` still distinguishes anonymous callers from authenticated users. Therefore:

```java
// ERROR-PRONE: an anonymous token can have isAuthenticated() == true.
Authentication a =
        SecurityContextHolder.getContext().getAuthentication();
if (a != null && a.isAuthenticated()) {
    // Do not conclude from this alone that this is an HMAC-authenticated principal.
}
```

Use `authorizeHttpRequests(...authenticated())` and/or explicitly check for `HmacPrincipal` in HMAC-only APIs. For concrete authorization, always evaluate `principalId` and scopes from the authenticated record rather than inferring rights from a boolean.

## 3. SecurityContext Lifecycle and HMAC Filter Position

### 3.1. `SecurityContextHolder` Is Bound by Default to Execution Context

In the Servlet stack, `SecurityContextHolder` defaults to a strategy tied to **the current thread** (typically `MODE_THREADLOCAL`). Spring Security sets up, reads, and clears the context along the filter-chain lifecycle. Consequently:

- Request A's principal **must never leak** to Request B on a pooled thread.
- Create a **fresh `SecurityContext`** once verification completes rather than mutating a global instance shared across requests.
- After the request, Spring Security must clear the context; custom filters should also handle cleanup consistently with the dispatch model and avoid leaving thread-local identities behind after exceptions.
- With async tasks, thread hopping, or reactive stacks, `ThreadLocal` does not automatically propagate accurately; use framework-supported context propagation or pass identity/tenant context explicitly.
- With **WebFlux**, the reactive `ReactiveSecurityContextHolder` differs from this Servlet filter; do not port `OncePerRequestFilter` verbatim into a reactive pipeline.

### 3.2. `SecurityContextHolderFilter` and `SecurityContextRepository`

In a stateless API configuration, the HMAC filter should sit after infrastructure filters that initialize the security context and before authorization. A `SecurityContext` is created for **the current request**, not persisted to `HttpSession` by default.

In Spring Security 6, `SecurityContextHolderFilter` uses an **explicit save** model via `SecurityContextRepository`; placing a context into the holder for downstream filters/controllers **does not automatically persist it across requests**. For per-request HMAC signing, not maintaining a session is the intended design.

If the application has multiple `SecurityFilterChain`s for web/browser, JWT, and HMAC, control **chain matchers**, ordering, and per-path auth methods carefully. Never let a `permitAll()`/form-login chain or bearer fallback allow an HMAC route to execute without checking the MAC.

### 3.3. Filter Position in `SecurityFilterChain`

```mermaid
sequenceDiagram
    autonumber
    participant C as HTTP client
    participant H as Spring Security filter chain
    participant F as HMAC OncePerRequestFilter
    participant V as HMAC Verifier + Registry
    participant N as Nonce Store
    participant A as AuthorizationManager
    participant B as Controller / Service
    C->>H: POST signed request
    H->>F: SecurityContext prepared
    F->>V: Parse, select key, reconstruct canonical, verify HMAC
    V->>N: Atomic claim nonce after MAC
    alt MAC / policy / freshness / nonce fail
        F-->>C: 401 / dependency error, NO principal created
    else HMAC authenticated
        V-->>F: Verified principal + server-issued authorities
        F->>H: Set Authentication into request SecurityContext
        H->>A: Check authenticated + required authority
        alt No authority
            A-->>C: 403 (or policy response)
        else Authorized
            H->>B: @AuthenticationPrincipal HmacPrincipal
            B->>B: Tenant/resource authorization + idempotency
            B-->>C: API outcome
        end
    end
```

`OncePerRequestFilter` prevents unintended duplicate execution within certain dispatch types; it **does not replace replay detection**. A signed request sent a second time is a **separate HTTP request** and must still be blocked by the nonce store.

### 3.4. Do Not Rely on `ExceptionTranslationFilter` to Catch Exceptions from Every Position

A custom HMAC filter placed **before `AnonymousAuthenticationFilter`** also sits **before `ExceptionTranslationFilter`** in standard filter ordering. Exceptions thrown directly out of that HMAC filter are **not guaranteed** to reach `ExceptionTranslationFilter` (which catches exceptions only from filters **downstream** of it during `chain.doFilter`).

Therefore, the filter handles HMAC-stage failures itself via `AuthenticationEntryPoint` or `AuthenticationFailureHandler`, while `AccessDeniedHandler`/`ExceptionTranslationFilter` handles authorization exceptions raised downstream. Do not throw `BadCredentialsException` expecting another part of the chain to return 401 unless you have verified the exact position.

## 4. Canonical Request Ensuring the Principal Is Bound to the Right Request

### 4.1. Illustrative Contract `spring-principal-v1`

To remain self-contained, this lesson uses an educational HMAC-SHA256 contract for:

```http
POST /api/hmac/v1/payouts?tenant=merchant-a HTTP/1.1
Host: payments.example.test
Content-Type: application/json
Authorization: HMAC-SHA256 clientId="payout-worker", keyId="kid_2026_11", timestamp="<epoch-seconds>", nonce="<22-char-base64url>", signature="<43-char-base64url>"
Idempotency-Key: <22-char-base64url>
X-Content-SHA256: <43-char-base64url>

{"amount":120000,"currency":"VND"}
```

Specific rules of the example:

1. Accepts only HTTP `POST` with raw target `/api/hmac/v1/payouts?tenant=[a-z0-9-]{1,32}`, a **single** `tenant` parameter, no extra/duplicate parameters, and no ambiguous percent-encoding.
2. Signed Content-Type is **exact text `application/json`**; the body is hashed over **the exact transmitted bytes**, never parsed/re-serialized as JSON before hashing.
3. The `Authorization` header must appear as **exactly one field line**, containing the five auth-params in the specified format; `clientId` and `keyId` follow strict grammars; duplicate `keyId`/`KEYID` params are rejected.
4. `Idempotency-Key` is unpadded Base64URL text of 16 bytes; kept unchanged when retrying the same logical operation, unlike the fresh nonce per signed attempt.
5. Timestamp is Unix epoch seconds in canonical decimal; nonce is Base64URL of 16 CSPRNG bytes; signature is Base64URL of raw 32-byte HMAC-SHA256.
6. Audience comes from server configuration `payments-api-prod`, **never** from a caller-declared header.
7. Canonicalization, algorithm, and auth scheme **are pinned**; no fallback to `HmacSHA1`, `none`, or other secrets.

Canonical **12 UTF-8 lines**, joined by `LF`, **no trailing LF**:

```text
HMAC-SHA256
spring-principal-v1
payments-api-prod
payout-worker
kid_2026_11
POST
/api/hmac/v1/payouts?tenant=merchant-a
application/json
<base64url-sha256-exact-body>
<idempotency-key>
<unix-timestamp>
<nonce-base64url>
```

| Line | Component | Why Sign It? |
| --- | --- | --- |
| 1–2 | Algorithm and canonical version | Prevents scheme/version confusion. |
| 3 | Audience | Prevents using credentials across wrong services/environments. |
| 4 | Claimed client ID | Prevents transferring a MAC from Client A to Client B. |
| 5 | Key ID | Prevents swapping key records while keeping an old MAC. |
| 6–7 | HTTP method and raw target | Binds action, URI, and requested tenant. |
| 8–9 | Content-Type and exact body hash | Prevents tampering with request content. |
| 10 | Idempotency-Key | Prevents altering operation identity after signing. |
| 11–12 | Timestamp and nonce | Binds attempt/time into the MAC alongside freshness/replay checks. |

```text
bodyHashText = Base64URL_NoPadding(SHA256(exactBodyBytes))
canonicalBytes = UTF8(join("\n", 12 fields))
macBytes = HMAC-SHA256(rawSecretFor(audience, clientId, keyId),
                       canonicalBytes)
signature = Base64URL_NoPadding(macBytes)
```

The MAC value must be decoded to **32 bytes** and compared using `MessageDigest.isEqual(expectedBytes, suppliedBytes)`. Using `String.equals` or `Arrays.equals` on MAC strings is not an appropriate constant-time comparison.

### 4.2. Bind `clientId` and `keyId` Before Creating a Principal

A request tampered with by an attacker:

```text
Original signed:
  clientId=payout-worker
  keyId=K_old
  signature=MAC_old

Tampered:
  clientId=admin-service
  keyId=K_admin
  signature=MAC_old  (kept unchanged)
```

The verifier must look up exact `(audience,admin-service,K_admin)` and compute HMAC over the new canonical string. The old MAC is invalid; `admin-service` principal cannot be created. If the key ID does not exist, never iterate over all raw secrets to "discover a matching user."

When key rotation keeps `K_old`/`K_new` for the same principal, each request declares **one permitted key ID**. The signer uses the matching secret/version and signs the key ID; the verifier never takes key IDs from response text or untrusted proxy headers.

### 4.3. Servlet API and Raw Request-Target Are Not Always Equivalent to Network Bytes

`request.getRequestURI()` and `request.getQueryString()` reflect what **the Servlet container** exposes, which does not automatically prove it equals the **original raw request-target** before a reverse proxy/gateway. `Host`/`:authority`, percent-encoding, URL rewrites, routing prefixes, and body transformations may occur at ingress.

Therefore, the example below **assumes** HMAC is verified at a point aligned with the signer, with an empty context path, no gateway rewrites, and URI/query preserved per contract. In production:

- Verify at the gateway **before rewriting**, or pass trusted original metadata to the backend over an authenticated, integrity-protected channel.
- Never trust `X-Original-URI`/`X-Forwarded-Host` from the Internet.
- Specify exact URI encoding, duplicate queries, content encoding, header normalization, and host/audience binding.
- Test through the real ingress path, not solely MockMvc bypassing the gateway.
- Never "fix" MAC mismatches by removing method/URI/body from the canonical string.

## 5. Identity in `SecurityContext` Must Contain No Secrets

### 5.1. Defining an Immutable Identity Object

Example:

```java
public record HmacPrincipal(
        String principalId,
        String clientId,
        String audience,
        String keyId
) {}
```

Principles:

- `principalId` and principal mapping come from a **trusted credential registry**, never from client-added `X-Principal-Id` or `scope`.
- `keyId` is strictly for auditing/lifecycle/credential selection; it may change during rotation while the principal stays the same.
- `audience` must match the API/environment receiving the request.
- **Never store `rawSecret`, `SecretKey`, full signature, nonce, or body** inside the principal.
- If using `Authentication.getDetails()`, never put raw `Authorization` or HTTP headers containing secrets/tokens inside it.
- Keep the object immutable so a business filter cannot mutate the active request's principal.

### 5.2. Authorities Differ from Per-Tenant Permissions

A verified record might provide:

```text
principal=svc-payout-worker
authorities=["payouts:create", "reports:read"]
allowedTenants:
  merchant-a -> payouts:create
  merchant-b -> reports:read
```

`@PreAuthorize("hasAuthority('payouts:create')")` checks only the coarse authority. For `tenant=merchant-b`, you must still evaluate `tenantPolicy.allow(svc-payout-worker,merchant-b,payouts:create)` and specific resource permissions.

Never trust a client claiming `tenant=merchant-a` or `scope=admin` simply because those claims **were signed with the client's own secret**: HMAC proves a holder of that secret produced the claims, not that the server issuer granted those permissions.

### 5.3. Lifetime of the Principal

An authenticated principal in an HTTP request's context:

- Does not automatically persist into the next request under stateless HMAC (the client must re-sign every request).
- Is not responsible for invalidating a long-lived cached `Authentication` when a credential is revoked.
- Does not automatically propagate reliably to other executor threads without safe context propagation.
- Must not be serialized into a "trusted header" sent downstream unless the receiver verifies origin, audience, TTL, and integrity.
- Must not bypass authorization in asynchronous business operations merely because the originating HTTP request carried a valid HMAC.

## 6. Designing `SecurityFilterChain` for HMAC Endpoints

### 6.1. Configuration Goals

In a Spring Security 6 / Boot 3 Servlet application:

- Dedicate a specific `SecurityFilterChain` for `/api/hmac/**`, configured as **stateless**.
- Run the HMAC filter only inside that chain; do not register it as a **global Servlet Filter** outside Spring Security.
- Use `AuthorizationManager` to require a valid `Authentication` and minimum authorities.
- Use a uniform `AuthenticationEntryPoint` for missing/invalid HMAC, and `AccessDeniedHandler` for downstream permission denials.
- Handle errors occurring **inside the HMAC filter** right in the filter rather than expecting a downstream `ExceptionTranslationFilter` to catch them.
- Never use `permitAll` for state-changing endpoints, and never rely on `SecurityContextHolder.getContext().getAuthentication() != null` to identify an HMAC principal.
- For machine-to-machine endpoints free of browser cookies/sessions, CSRF may be disabled **only inside this dedicated chain after CSRF threat-model analysis**; never disable CSRF casually for browser endpoints.

### 6.2. Example Configuration

The snippet below uses the filter/verifier from the following section. `HmacApiFilter` is instantiated **directly inside `SecurityFilterChain`**, not annotated `@Component` or exposed as a global `@Bean Filter`, preventing Boot from registering it a second time.

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.AuthenticationEntryPoint;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.authentication.AnonymousAuthenticationFilter;

@Configuration
@EnableWebSecurity
@EnableMethodSecurity
class SecurityConfig {

    @Bean
    @Order(1)
    SecurityFilterChain hmacChain(
            HttpSecurity http, HmacVerifier verifier) throws Exception {
        AuthenticationEntryPoint unauthorized =
                (request, response, cause) -> {
                    response.setHeader(
                            "WWW-Authenticate",
                            "HMAC-SHA256 realm=\"payments-api-prod\"");
                    response.sendError(
                            401, "Authentication failed");
                };

        http.securityMatcher("/api/hmac/**")
                .csrf(AbstractHttpConfigurer::disable)
                .sessionManagement(session ->
                        session.sessionCreationPolicy(
                                SessionCreationPolicy.STATELESS))
                .requestCache(cache -> cache.disable())
                .exceptionHandling(ex -> ex
                        .authenticationEntryPoint(unauthorized)
                        .accessDeniedHandler(
                                (request, response, cause) ->
                                        response.sendError(403)))
                .authorizeHttpRequests(auth -> auth
                        .requestMatchers(
                                HttpMethod.POST,
                                "/api/hmac/v1/payouts")
                        .hasAuthority("payouts:create")
                        .anyRequest().authenticated())
                .addFilterBefore(
                        new HmacApiFilter(verifier, unauthorized),
                        AnonymousAuthenticationFilter.class);

        return http.build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain otherRoutes(HttpSecurity http)
            throws Exception {
        // Fail-closed demo: routes outside the HMAC chain
        // do not default open to permitAll.
        http.authorizeHttpRequests(auth ->
                auth.anyRequest().denyAll());
        return http.build();
    }
}
```

Notes:

- `securityMatcher` partitions **the chain**, while `requestMatchers` inside `authorizeHttpRequests` sets **permissions** for endpoints handled by that chain. Verify path matching relative to actual context path and servlet mappings.
- `addFilterBefore(..., AnonymousAuthenticationFilter.class)` anchors the HMAC filter ahead of anonymous and authorization filters. Exact ordering also depends on other custom filters, so inspect the live filter chain during integration.
- If a separate JWT/Bearer chain exists, keep matchers and ordering separate; failed HMAC requests must never fall through to another auth method due to overly broad chain matching.
- The fallback `denyAll()` illustrates *deny by default*; real applications can insert explicitly configured chains for health endpoints, admin routes, or web login.

## 7. Java 17: Credential Model, Principal, and HMAC Verifier

The code below is **a deliberately educational Servlet/Spring Security 6 example**. It assumes all types reside in the same package of a Spring Boot 3 project with `spring-boot-starter-web` and `spring-boot-starter-security`. To focus on the **authenticated principal**, interfaces to the credential registry, nonce store, and business authorization are kept as **contracts**; production must supply implementations with proper access control, consistency, auditing, and secret management.

### 7.1. Trusted Data Types from the Registry

```java
import java.time.Duration;
import java.util.Arrays;
import java.util.Optional;
import java.util.Set;
import org.springframework.security.core.GrantedAuthority;

record HmacPrincipal(
        String principalId, String clientId,
        String audience, String keyId) {}

enum KeyState {
    ISSUED, ACTIVE, RETIRING, REVOKED
}

record HmacCredential(
        String audience,
        String clientId,
        String keyId,
        String principalId,
        byte[] rawSecret,
        KeyState state,
        long notBeforeEpochSeconds,
        long verifyUntilEpochSeconds,
        Set<String> authorities) {

    HmacCredential {
        rawSecret = rawSecret.clone();
        authorities = Set.copyOf(authorities);
    }

    @Override
    public byte[] rawSecret() {
        return rawSecret.clone();
    }
}

interface CredentialRegistry {
    // expectedAudience is a trusted value determined by the backend.
    Optional<HmacCredential> find(
            String expectedAudience, String clientId, String keyId);
}

interface NonceStore {
    // Atomic claim-once across the entire verifier fleet.
    // False if nonce already claimed; infrastructure failure -> throw exception.
    boolean claimOnce(
            String expectedAudience,
            String principalId,
            String nonce,
            Duration timeToLive);
}

final class RegistryUnavailableException
        extends RuntimeException {
    RegistryUnavailableException(String message) {
        super(message);
    }
}

final class NonceStoreUnavailableException
        extends RuntimeException {
    NonceStoreUnavailableException(String message) {
        super(message);
    }
}

record VerifiedHmacIdentity(
        HmacPrincipal principal,
        Set<String> authorities) {

    VerifiedHmacIdentity {
        authorities = Set.copyOf(authorities);
    }
}
```

**Why is the principal a separate record?**

- `HmacCredential` is **internal security data**, carrying raw secrets, status, and policy; it must never enter `SecurityContext`.
- `VerifiedHmacIdentity` is strictly the **verified output** returned by the verifier.
- `HmacPrincipal` holds only the required identity/metadata; never expose raw HMAC keys to controllers or logs.
- `authorities` are loaded from server policy (e.g., `payouts:create`), never from a field appended to the request by the caller.
- `clientId` and `keyId` can be spoofed prior to verification; **only after lookup + valid MAC** do they become trusted metadata of the credential used.

**Note on Java memory:** `byte[]` is cloned to avoid sharing direct array references; Java/JCA providers do not guarantee absolute zeroization of all raw key copies. Production should prefer secret managers/KMS/HSM per architecture and restrict heap dumps, logs, and key-copy lifetimes.

### 7.2. Verifier: Checking Credential Policy Before Creating Identity

```java
import jakarta.servlet.http.HttpServletRequest;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.Arrays;
import java.util.Base64;
import java.util.Collections;
import java.util.List;
import java.util.Locale;
import java.util.Optional;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import org.springframework.security.authentication.AuthenticationServiceException;
import org.springframework.security.authentication.BadCredentialsException;
import org.springframework.stereotype.Service;

@Service
final class HmacVerifier {
    private static final String AUDIENCE = "payments-api-prod";
    private static final long MAX_PAST_SECONDS = 300L;
    private static final long MAX_FUTURE_SECONDS = 60L;
    private static final Duration NONCE_TTL =
            Duration.ofSeconds(370L);  // 300+60+10 (illustrative).

    // Accepts only a single published form, with case-insensitive auth
    // scheme/param names but CASE-SENSITIVE clientId/keyId VALUES.
    // Exactly five params in this contract's order; reject others.
    private static final Pattern AUTH = Pattern.compile(
            "^(?i:HMAC-SHA256) "
            + "(?i:clientId)=\"([A-Za-z0-9_-]{1,64})\", "
            + "(?i:keyId)=\"([A-Za-z0-9_-]{1,64})\", "
            + "(?i:timestamp)=\"([1-9][0-9]{0,11})\", "
            + "(?i:nonce)=\"([A-Za-z0-9_-]{22})\", "
            + "(?i:signature)=\"([A-Za-z0-9_-]{43})\"$");

    private static final Pattern TARGET = Pattern.compile(
            "/api/hmac/v1/payouts\\?tenant=[a-z0-9-]{1,32}");

    private static final Base64.Encoder B64 =
            Base64.getUrlEncoder().withoutPadding();
    private static final Base64.Decoder B64_DEC =
            Base64.getUrlDecoder();

    private final CredentialRegistry registry;
    private final NonceStore nonces;
    private final Clock clock;

    HmacVerifier(
            CredentialRegistry registry,
            NonceStore nonces,
            Clock clock) {
        this.registry = registry;
        this.nonces = nonces;
        this.clock = clock;
    }

    VerifiedHmacIdentity verify(
            HttpServletRequest request, byte[] exactBody) {
        try {
            if (!"POST".equals(request.getMethod())) {
                throw rejected();
            }
            if (!request.getContextPath().isEmpty()) {
                // This demo assumes a root deployment context.
                throw rejected();
            }
            String target = request.getRequestURI()
                    + "?" + request.getQueryString();
            if (!TARGET.matcher(target).matches()) {
                // Catches duplicate/extra queries, percent-encoding,
                // null query, and unsupported raw targets.
                throw rejected();
            }

            String contentType = oneHeader(
                    request, "Content-Type", 64);
            if (!"application/json".equals(contentType)) {
                throw rejected();
            }

            String authorization = oneHeader(
                    request, "Authorization", 512);
            Matcher auth = AUTH.matcher(authorization);
            if (!auth.matches()) {
                throw rejected();
            }
            String clientId = auth.group(1);
            String keyId = auth.group(2);
            String timestampText = auth.group(3);
            String nonceText = auth.group(4);
            String signatureText = auth.group(5);

            String operationId = oneHeader(
                    request, "Idempotency-Key", 64);
            strictB64(operationId, 22, 16);
            String declaredBodyHash = oneHeader(
                    request, "X-Content-SHA256", 64);
            byte[] declaredHash =
                    strictB64(declaredBodyHash, 43, 32);

            // clientId/keyId are untrusted lookup hints.
            Optional<HmacCredential> found =
                    registry.find(AUDIENCE, clientId, keyId);
            if (found.isEmpty()) {
                // No default secret; never try all keys.
                throw rejected();
            }
            HmacCredential credential = found.get();
            if (!AUDIENCE.equals(credential.audience())
                    || !clientId.equals(credential.clientId())
                    || !keyId.equals(credential.keyId())) {
                throw rejected();
            }

            long now = Instant.now(clock).getEpochSecond();
            if (!mayVerify(credential, now)) {
                throw rejected(); // ISSUED/REVOKED/outside lifetime.
            }
            long signedAt = Long.parseLong(timestampText);
            if (signedAt < Math.subtractExact(
                        now, MAX_PAST_SECONDS)
                    || signedAt > Math.addExact(
                        now, MAX_FUTURE_SECONDS)) {
                throw rejected();
            }

            // Hash over exact binary body, never re-serialize JSON.
            byte[] computedHash = MessageDigest
                    .getInstance("SHA-256").digest(exactBody);
            if (!MessageDigest.isEqual(
                    computedHash, declaredHash)) {
                throw rejected();
            }

            // Exact 12 LF-delimited lines, no trailing LF.
            String canonical = String.join("\n",
                    "HMAC-SHA256",
                    "spring-principal-v1",
                    AUDIENCE,
                    clientId,
                    keyId,
                    request.getMethod(),
                    target,
                    contentType,
                    B64.encodeToString(computedHash),
                    operationId,
                    timestampText,
                    nonceText);

            byte[] expectedMac;
            byte[] rawKey = credential.rawSecret();
            try {
                Mac mac = Mac.getInstance("HmacSHA256");
                mac.init(new SecretKeySpec(
                        rawKey, "HmacSHA256"));
                expectedMac = mac.doFinal(
                        canonical.getBytes(StandardCharsets.UTF_8));
            } finally {
                Arrays.fill(rawKey, (byte) 0); // Best effort.
            }

            byte[] suppliedMac =
                    strictB64(signatureText, 43, 32);
            if (!MessageDigest.isEqual(
                    expectedMac, suppliedMac)) {
                throw rejected();
            }

            // Only AFTER valid MAC claim nonce for authenticated
            // principal; never use untrusted keyId as namespace.
            if (!nonces.claimOnce(
                    AUDIENCE, credential.principalId(),
                    nonceText, NONCE_TTL)) {
                throw rejected();  // Replay.
            }

            HmacPrincipal principal = new HmacPrincipal(
                    credential.principalId(),
                    credential.clientId(),
                    credential.audience(),
                    credential.keyId());

            return new VerifiedHmacIdentity(
                    principal, credential.authorities());

        } catch (RegistryUnavailableException
                 | NonceStoreUnavailableException ex) {
            // Infrastructure failure: fail closed, distinct from unknown ID.
            throw new AuthenticationServiceException(
                    "Authentication dependency unavailable", ex);
        } catch (GeneralSecurityException ex) {
            throw new AuthenticationServiceException(
                    "HMAC provider unavailable", ex);
        } catch (IllegalArgumentException
                 | ArithmeticException ex) {
            // Parse/encoding/time error: never create principal.
            throw rejected();
        }
    }

    private static boolean mayVerify(
            HmacCredential credential, long now) {
        boolean statusOk = credential.state() == KeyState.ACTIVE
                || credential.state() == KeyState.RETIRING;
        return statusOk
                && credential.notBeforeEpochSeconds() <= now
                && now < credential.verifyUntilEpochSeconds();
    }

    private static String oneHeader(
            HttpServletRequest request,
            String headerName, int maximumLength) {
        List<String> values = Collections.list(
                request.getHeaders(headerName));
        if (values.size() != 1 || values.get(0) == null
                || values.get(0).isBlank()
                || values.get(0).length() > maximumLength) {
            throw rejected();
        }
        return values.get(0);
    }

    private static byte[] strictB64(
            String text, int expectedChars, int expectedBytes) {
        if (text == null || text.length() != expectedChars
                || !text.matches("[A-Za-z0-9_-]+")) {
            throw rejected();
        }
        byte[] bytes = B64_DEC.decode(text);
        if (bytes.length != expectedBytes
                || !B64.encodeToString(bytes).equals(text)) {
            throw rejected(); // Reject noncanonical pad bits.
        }
        return bytes;
    }

    private static BadCredentialsException rejected() {
        return new BadCredentialsException(
                "HMAC authentication failed");
    }
}
```

**Points that must be clearly understood:**

1. `AUTH` is a parser for an **intentionally fixed subset** of the custom scheme, not a general HTTP Authentication header parser. It requires the five auth-params in exact order while allowing case variations in scheme/param **names** (without altering client ID/key ID **values**). If flexible grammar is needed, use a dedicated parser and reject duplicates case-insensitively.
2. `oneHeader` counts field values to reject duplicate `Authorization`, `Content-Type`, `Idempotency-Key`, and `X-Content-SHA256`. **The HTTP adapter/edge must still block framing ambiguity** or proxies coalescing headers irreversibly; the Servlet API alone cannot expose all raw wire forms.
3. `registry.find` must return a record matching **exact audience/clientId/keyId**; `REVOKED` state must be blocked by authoritative policy. Missing records never justify falling back to another key.
4. `credential.authorities()` are **server-issued** permissions, yet **tenant/object authorization must still be enforced separately**.
5. `MessageDigest.isEqual` is used on 32-byte binary MACs; **constant-time MAC comparison does not mean the entire HTTP verifier executes in constant time**, especially between known/unknown keys or registry failures. Restricting public error details, rate limiting, and key-enumeration defenses remain necessary.
6. `NONCE_TTL=370s` illustrates past=300s, future=60s, margin=10s **from claim time**; production requires sufficient consistency and durability. If failover loses an acknowledged nonce, a signed attempt could be replayed within the freshness window.
7. `Math.addExact`/`subtractExact` prevent overflow; the outer `catch` turns parse/overflow failures into authentication failure, **never** creating a principal.
8. `rawKey` is cloned and cleared in a temporary array after computation; this is **not an absolute zeroization guarantee** under the JVM/JCA.
9. `statusOk` is a point-in-time snapshot at lookup. Production must handle revocation propagation races and caching; if authoritative state cannot be trusted, fail closed rather than accepting `ACTIVE` from a stale replica.

### 7.3. Configuring Infrastructure Beans and Clock

`HmacVerifier` is instantiated by Spring via `@Service`, yet **requires** implementations for `CredentialRegistry` and `NonceStore`. These are interfaces in the example, **not beans that appear automatically**. Production can use a secret manager/credential DB plus Redis with atomic claims, or a stronger-consistency store depending on the threat model.

```java
import java.time.Clock;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class HmacClockConfig {
    @Bean
    Clock hmacClock() {
        return Clock.systemUTC();
    }
}
```

In unit tests, replace `Clock.systemUTC()` with `Clock.fixed(...)` to test timestamp boundaries without depending on wall-clock time. In multi-node production, synchronize clocks and monitor drift; never widen the freshness window indefinitely to paper over clock skew.

A test `NonceStore` might use `ConcurrentHashMap.newKeySet()`, but it has **no** TTL, persistence, or atomic cross-node claiming. Never treat JVM memory as a production anti-replay solution.

### 7.4. What Happens When a Client Self-Declares `principalId`?

If the sender adds:

```http
X-Principal-Id: svc-admin
X-Authorities: payouts:create,users:admin
```

`HmacVerifier` **ignores them** when constructing principal/authorities. If the API allows those headers through, the backend/gateway must ensure they carry no authentication meaning or must **strip** them at the trust boundary. In designs using trusted delegation, accept internally asserted identities only over channels with provenance proof (such as mTLS or signed delegation with audience/TTL) and reject metadata injected by Internet clients.

## 8. HMAC Servlet Filter: Setting `SecurityContext` and Preserving Request Body

### 8.1. The Double-Read Body Problem

To compute `SHA-256(exactBody)`, the HMAC filter must read the body **before** the controller. However, `HttpServletRequest.getInputStream()` is normally a single-read stream; if the filter consumes the body and calls `filterChain.doFilter(request, response)` with the original request, the controller's `@RequestBody` may receive an empty body or fail parsing.

Spring's `ContentCachingRequestWrapper` **only caches bytes as the request body is read**; it **does not by default turn `getInputStream()` into a stream that automatically replays from the beginning for the controller**. Do not wrap with `ContentCachingRequestWrapper` alone assuming arbitrary re-reads will work.

An illustrative approach for **blocking Servlet requests with small bodies** is a wrapper that actively buffers up to a cap and provides a fresh `getInputStream()` per call. For streaming/async/nonblocking bodies, a dedicated reviewed solution is needed to preserve servlet read semantics and avoid excessive RAM consumption.

### 8.2. Body-Reading Wrapper with Hard Limit

```java
import jakarta.servlet.ReadListener;
import jakarta.servlet.ServletInputStream;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletRequestWrapper;
import java.io.BufferedReader;
import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;

final class BodyTooLargeException
        extends RuntimeException {}

final class BufferedBodyRequest
        extends HttpServletRequestWrapper {
    static final int MAX_BODY_BYTES = 1_048_576;
    private final byte[] body;

    BufferedBodyRequest(HttpServletRequest request)
            throws IOException {
        super(request);

        // Content-Length may be missing/spoofed; bound ACTUAL bytes
        // read from the stream rather than trusting header length alone.
        body = request.getInputStream().readNBytes(
                MAX_BODY_BYTES + 1);
        if (body.length > MAX_BODY_BYTES) {
            throw new BodyTooLargeException();
        }
    }

    byte[] exactBodyBytes() {
        return body.clone();
    }

    @Override
    public ServletInputStream getInputStream() {
        ByteArrayInputStream source =
                new ByteArrayInputStream(body);

        // Supports blocking I/O only for illustration; does NOT support
        // servlet async ReadListener or non-blocking dispatch.
        return new ServletInputStream() {
            @Override public int read() {
                return source.read();
            }

            @Override
            public int read(byte[] b, int off, int len) {
                return source.read(b, off, len);
            }

            @Override public boolean isFinished() {
                return source.available() == 0;
            }

            @Override public boolean isReady() {
                return true;
            }

            @Override
            public void setReadListener(ReadListener listener) {
                throw new UnsupportedOperationException(
                        "Demo supports only blocking Servlet I/O");
            }
        };
    }

    @Override
    public BufferedReader getReader() {
        return new BufferedReader(new InputStreamReader(
                getInputStream(), StandardCharsets.UTF_8));
    }

    @Override public int getContentLength() {
        return body.length;
    }

    @Override public long getContentLengthLong() {
        return body.length;
    }
}
```

In production:

- Enforce header/body size limits at **the gateway/container** before requests reach the app; the wrapper is only defense in depth.
- For file uploads or streaming/chunked bodies, consider hashed streaming at a trusted edge or an integrity-protected digest/transport contract instead of buffering gigabytes in RAM.
- Enforce consistent request encoding/Content-Type/charset; `getReader()` above hardcodes UTF-8 for the demo.
- Never log bodies, especially requests containing amounts, PII, or tokens.
- If the controller needs the body, pass **the buffered wrapper instance itself** down the chain; never pass the original request back.
- For async/nonblocking servlets, use a wrapper implementing `ReadListener` per contract or another approach instead of copying this simple wrapper.

### 8.3. Filter Setting the Principal in Context Only When Valid

```java
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.util.List;
import org.springframework.security.authentication.AuthenticationServiceException;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.context.SecurityContext;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.web.AuthenticationEntryPoint;
import org.springframework.security.core.AuthenticationException;
import org.springframework.web.filter.OncePerRequestFilter;

final class HmacApiFilter extends OncePerRequestFilter {
    private final HmacVerifier verifier;
    private final AuthenticationEntryPoint entryPoint;

    HmacApiFilter(
            HmacVerifier verifier,
            AuthenticationEntryPoint entryPoint) {
        this.verifier = verifier;
        this.entryPoint = entryPoint;
    }

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain chain) throws ServletException, IOException {

        // Catch ONLY VERIFY errors, never AuthorizationExceptions
        // thrown later inside chain.doFilter.
        final BufferedBodyRequest replayable;
        final VerifiedHmacIdentity identity;
        try {
            replayable = new BufferedBodyRequest(request);
            identity = verifier.verify(
                    replayable, replayable.exactBodyBytes());
        } catch (BodyTooLargeException tooLarge) {
            response.sendError(413);
            return;
        } catch (AuthenticationServiceException outage) {
            response.sendError(
                    503, "Authentication service unavailable");
            return;
        } catch (AuthenticationException denied) {
            entryPoint.commence(request, response, denied);
            return;
        }

        List<GrantedAuthority> granted =
                identity.authorities().stream()
                        .map(SimpleGrantedAuthority::new)
                        .map(a -> (GrantedAuthority) a)
                        .toList();
        Authentication authenticated =
                UsernamePasswordAuthenticationToken.authenticated(
                        identity.principal(), null, granted);

        try {
            SecurityContext context =
                    SecurityContextHolder.createEmptyContext();
            context.setAuthentication(authenticated);
            SecurityContextHolder.setContext(context);

            // Controller reads the exact buffered body.
            // Downstream authorization errors are not mapped to 401.
            chain.doFilter(replayable, response);
        } finally {
            SecurityContextHolder.clearContext();
        }
    }
}
```

The filter above is **not** a `@Component`/`@Bean Filter`: it is added **solely** by `SecurityFilterChain`. If you intentionally make it a `@Bean` for injection, Spring Boot may auto-register it outside `springSecurityFilterChain`; disable Servlet registration or configure exact single registration.

**Exception handling note:** the filter catches `AuthenticationException` only from `verifier.verify`, never wrapping `chain.doFilter` in a catch that turns all errors into 401. Downstream authorization errors are handled by `ExceptionTranslationFilter`, `AccessDeniedHandler`, or appropriate MVC exception handling. Always check whether the response is already committed when writing custom error handlers.

### 8.4. Catch Authentication Errors Only Before Invoking Downstream

The `HmacApiFilter` version above separates two stages: **verify and handle the filter's own errors**, and only then **set `SecurityContext`, call `chain.doFilter`, and clear context in `finally`**. This separation avoids turning `AccessDeniedException` thrown by controllers/services into authentication failures and prevents sending 401 after downstream code has started writing the response.

This is the **recommended handling pattern** inside `doFilterInternal`: only errors in the **verification step** go through the entry point; downstream authorization failures are left to `ExceptionTranslationFilter`, `AccessDeniedHandler`, or the appropriate MVC layer. It also prevents accidentally catching `AuthenticationException` thrown by another component after the response is committed.

If using `AuthenticationManager`/`AuthenticationProvider`, the filter can pass an `UnauthenticatedHmacToken` to the manager; the **provider** performs all checks and returns an authenticated token only on success. Whether implemented directly in the filter or via a provider, **there must be no path** from self-declared headers to `SecurityContext` prior to MAC/freshness/replay checks.

## 9. Controllers and Services Using `@AuthenticationPrincipal`

### 9.1. Retrieving the Principal After a Valid HMAC Request

Once the filter succeeds, a controller can receive the principal:

```java
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

interface TenantAuthorization {
    boolean may(
            String principalId, String tenantId, String action);
}

interface PayoutService {
    // Provides atomic idempotency, tenant-safe transactions, and
    // durable outcome handling in the real implementation.
    ResponseEntity<?> createIdempotently(
            String principalId, String tenantId,
            String operationId, byte[] body);
}

@RestController
@RequestMapping("/api/hmac/v1")
class PayoutController {
    private final TenantAuthorization tenantPolicy;
    private final PayoutService payoutService;

    PayoutController(
            TenantAuthorization tenantPolicy,
            PayoutService payoutService) {
        this.tenantPolicy = tenantPolicy;
        this.payoutService = payoutService;
    }

    @PostMapping("/payouts")
    @PreAuthorize("hasAuthority('payouts:create')")
    ResponseEntity<?> createPayout(
            @AuthenticationPrincipal HmacPrincipal principal,
            @RequestParam("tenant") String tenant,
            @RequestHeader("Idempotency-Key") String operationId,
            @RequestBody byte[] exactBody) {

        // Never treat a null principal as having passed authentication.
        if (principal == null) {
            throw new AccessDeniedException(
                    "HMAC principal not available");
        }

        // Coarse authority in @PreAuthorize does NOT mean every
        // tenant is permitted to create payouts.
        if (!tenantPolicy.may(
                principal.principalId(), tenant,
                "payouts:create")) {
            throw new AccessDeniedException(
                    "Tenant action not permitted");
        }

        return payoutService.createIdempotently(
                principal.principalId(),
                tenant,
                operationId,
                exactBody);
    }
}
```

Here, `@AuthenticationPrincipal` does not **verify the MAC itself**. It merely extracts `Authentication.getPrincipal()` from the context built by the filter. Ensure **the endpoint traverses only the right HMAC chain**, preventing principals from other auth methods from substituting when the API requires HMAC-specific assurance.

An alternative is injecting `Authentication authentication` into the controller:

```java
@PostMapping("/whoami")
Map<String, Object> whoami(Authentication authentication) {
    HmacPrincipal p = (HmacPrincipal) authentication.getPrincipal();
    return Map.of("principalId", p.principalId(),
                  "clientId", p.clientId());
}
```

This snippet illustrates **API usage only**; do not add a `/whoami` endpoint to a default production HMAC policy. The endpoint receives `Authentication` from the framework without needing to call `SecurityContextHolder` in every business method. Never cast blindly if a route accepts multiple authentication token types; use explicit type checks or `@AuthenticationPrincipal`.

### 9.2. `Authentication.getName()` and Principal Name

If you put an `HmacPrincipal` record inside `UsernamePasswordAuthenticationToken`, `getName()` may not return `principalId` as expected, depending on how Spring Security derives the name from the principal type. Therefore:

- For business policies, **use `((HmacPrincipal) auth.getPrincipal()).principalId()`** or a standard service helper.
- If downstream libraries require `Authentication.getName()` to return `principalId`, make `HmacPrincipal` implement `java.security.Principal` with `getName()`, or use a custom token overriding `getName()`.
- Never rely on `toString()` of a token/record as an identity key in databases, audits, or idempotency.
- Never turn `keyId` into `getName()` for convenience: key IDs rotate while the principal stays the same.

Example principal supporting a stable name:

```java
import java.security.Principal;

public record HmacPrincipal(
        String principalId,
        String clientId,
        String audience,
        String keyId
) implements Principal {

    @Override
    public String getName() {
        return principalId;
    }
}
```

The two `HmacPrincipal` versions in this document are **alternative variants**; do not place both in the same project. If choosing the version implementing `Principal`, use it consistently across filter, controller, and tests.

### 9.3. Authentication Tokens Must Not Be Used as Idempotency Keys

Wrong:

```java
// Wrong: keyId changes on rotation, breaking business dedup.
String cacheKey = principal.keyId() + ":" + operationId;
```

Better:

```text
business idempotency scope =
    (audience, authenticatedPrincipalId, authorizedTenant, operationId)

business fingerprint =
    (method, effective URI/tenant, exact semantic body hash, action)
```

A valid retry may pick `K_new` after `K_old` passes grace, with a **new** nonce/timestamp/signature, while keeping `operationId` and the logical operation unchanged. Never let Spring principal metadata `keyId` alter business deduplication.

### 9.4. Tenant Routing Uses the Verified Principal

If `tenant` is taken from query/path, it is the **requested tenant**. Even when the query is signed and the MAC passes, a valid client can still **sign a request for another tenant** using its own shared secret. Only server policy decides which tenants are allowed.

```text
POST /api/hmac/v1/payouts?tenant=merchant-a
    HMAC valid -> principal svc-payout-worker
    tenantPolicy(svc-payout-worker, merchant-a, payouts:create) = ALLOW
    -> business route tenant A

POST /api/hmac/v1/payouts?tenant=merchant-b
    HMAC valid -> principal svc-payout-worker
    tenantPolicy(svc-payout-worker, merchant-b, payouts:create) = DENY
    -> 403, do not execute payout B
```

Downstream `PayoutService` must still verify **resource ownership, tenant isolation, and transaction/idempotency**. If report/payout IDs can collide across tenants, queries/caches require a tenant predicate rather than `WHERE payout_id=:id` alone.

## 10. Mistakes When Establishing an Authenticated Principal

### 10.1. Trusting Client ID Instead of the HMAC Result

```java
// WRONG: user input is elevated into an authenticated identity.
String clientId = request.getHeader("X-Client-Id");
Authentication auth =
    UsernamePasswordAuthenticationToken.authenticated(
            clientId, null, List.of());
SecurityContextHolder.getContext().setAuthentication(auth);
```

An attacker only needs to set the header to turn themselves into a "principal" in Spring Security's eyes. If the business layer checks only `authentication.isAuthenticated()`, the flaw is even worse.

**Fix:** strict-parse HMAC, look up the credential, verify body/canonical/MAC/freshness/replay, and **only then** build the token from the system-issued record.

### 10.2. Placing Raw HMAC Secret into the Token's `credentials`

```java
// WRONG: SecurityContext may be traced/serialized/printed in debug output.
Authentication auth =
    UsernamePasswordAuthenticationToken.authenticated(
            trustedPrincipal, rawHmacSecret, authorities);
```

Authentication credentials do not need the raw secret after HMAC verification. Pass `null`, zero temporary buffers within platform capabilities, and never log full tokens. If using a custom `HmacAuthenticationToken`, restrict `toString()` and serialization and omit secrets from fields.

### 10.3. Granting Authorities from Headers Not Approved by the Issuer

```http
X-Roles: ROLE_ADMIN
X-Scopes: payouts:create,clients:delete
```

```java
// WRONG: the caller grants permissions to itself.
List<GrantedAuthority> authorities =
    parseScopesFromUntrustedHeader(request.getHeader("X-Scopes"));
```

Even if the header is inside the canonical request and the HMAC matches, a client can **write a new scope header and sign it itself**. HMAC protects request origin **per credential**, not whether those claims were issued by the server. Use only scopes/roles from a trusted registry/authorization policy or an independently verified token signed by another issuer.

### 10.4. Setting Context Before Replay Protection

```text
BAD sequence:
  valid HMAC -> SecurityContext.authenticated=true
  -> controller business side effect
  -> nonce store claim afterwards
```

If two requests with the same timestamp/nonce arrive concurrently, both can trigger side effects before replay is detected. Claim the nonce **atomically before business execution** and after MAC validation (so unauthenticated attackers cannot exhaust the nonce namespace). For side effects like payouts, nonces alone are not enough: **business idempotency** is needed for retries with different nonces.

### 10.5. Thread-Local Leaks or Manual Context Reuse

```java
// WRONG: global context reused across requests.
static final SecurityContext GLOBAL =
        SecurityContextHolder.createEmptyContext();
```

`SecurityContext` must be scoped per request/execution; never reuse a shared object. If a filter sets context and fails to clear it on exception or thread reuse, Client B risks seeing Principal A. Spring Security already manages lifecycle; custom filters must follow it rather than bypassing the chain.

### 10.6. Anonymous Tokens Can Break Manual Checks

`isAuthenticated() == true` is not equivalent to "authenticated via HMAC." Code like:

```java
Authentication auth =
        SecurityContextHolder.getContext().getAuthentication();
if (auth != null && auth.isAuthenticated()) {
    allowAllPayouts();
}
```

is a potential authorization bypass even without HMAC. Use `SecurityFilterChain` and/or `@PreAuthorize` with required authorities, check principal type and tenant/resource policies, and forbid `permitAll` on HMAC endpoints.

### 10.7. Trusting `X-Authenticated-Principal` After Proxy Rewrites

When a gateway verifies HMAC at the edge and forwards internal headers to the backend:

```http
X-Authenticated-Principal: svc-payout-worker
X-Verified-Tenant: merchant-a
```

If the backend accepts these headers directly from the Internet or from a proxy that fails to strip client-supplied copies, callers can spoof them. Require mTLS/short-lived signed delegation/a trusted network boundary, strip untrusted headers, and bind the principal to **effective resource/tenant**. Never treat the mere presence of a header as successful authentication.

### 10.8. Letting the HMAC Filter Become a Global Servlet Filter

When both:

```java
@Component
class HmacApiFilter extends OncePerRequestFilter { ... }
```

and `http.addFilterBefore(hmacApiFilter, ...)` exist, Spring Boot may auto-register the filter in the Servlet container outside `springSecurityFilterChain`. Consequences include double filter execution, early body consumption, uninitialized `SecurityContext`, or duplicate nonce claims.

Prefer **instantiating the filter strictly inside `SecurityFilterChain`** as shown, or if a bean is required, disable Servlet auto-registration per your Boot version. Verify filter ordering on the actual deployment rather than guessing from annotations.

## 11. Authentication Failures, Authorization Denials, and System Errors

### 11.1. Controlled Response Mapping

| Scenario | Proper Classification | Reference Response |
| --- | --- | --- |
| Missing `Authorization` | Unauthenticated | 401 + appropriate HMAC challenge. |
| Client/key ID has no record | Unauthenticated | Generic 401, never leak key list. |
| Key ISSUED/REVOKED/outside verify window | Unauthenticated | Generic 401, **never** create principal. |
| Noncanonical header/MAC | Invalid/unauthenticated request | 401 or 400 per contract, never leak expected MAC. |
| Body digest or MAC mismatch | Unauthenticated | Generic 401, never try all keys. |
| Timestamp outside freshness | Unauthenticated | Generic 401, never widen window arbitrarily. |
| Duplicate nonce | Replay / failed authentication attempt | 401 or policy error, no side effects. |
| Credential registry/nonce store timeout | **Dependency unavailable** | 503/safe failure, never treat as unknown client. |
| Valid HMAC but missing authority | Authorization denied | 403 via access handler. |
| Valid HMAC, sufficient authority, wrong tenant | Authorization denied | 403/404 per API resource-concealment policy. |
| Valid HMAC, same Idempotency-Key with different payload | Business operation conflict | 409 per business contract. |
| Valid HMAC, backend tenant missing | Routing/configuration failure | Controlled 503/5xx, never fall back to another tenant. |

Return only public messages necessary for client handling. Internally, record `reasonCategory`, `correlationId`, `policyRevision`, and hashed/redacted identifiers per policy; never print raw secrets, expected MACs, full `Authorization` headers, or PII bodies.

### 11.2. Distinguishing `401` and `403` Right on the Spring Security Chain

For a request that has not proven its HMAC, **never** set an authenticated principal causing Spring to return 403 instead of 401. A 403 can mislead operators into thinking the client authenticated yet lacked permissions. Conversely, if HMAC passes while `payouts:create` is missing, never turn it into `BadCredentialsException` and return 401: that is **authorization**, not an HMAC failure.

For endpoints hiding resource existence, some policies choose 404 over 403. Regardless of status code, the backend must guarantee **no side effects** when access is denied.

### 11.3. Never "Fix" an Outage by Failing Open

```text
If registry is unresponsive:
  DO NOT use DEFAULT_SECRET.
  DO NOT set Authentication(true) to keep service running.

If nonce store is lost:
  DO NOT allow bypassing anti-replay.

If key is REVOKED:
  DO NOT use backup/cached secret to authenticate.

If gateway alters raw target:
  DO NOT drop URI from canonical just to make MAC match.
```

Such "availability rescues" destroy the entire meaning of an authenticated principal. When the system cannot prove a request carries a valid credential and passes anti-replay per contract, it must **reject or degrade service in a controlled manner**.

## 12. Timestamp, Nonce, and Key Rotation in Spring Security

### 12.1. Freshness Must Rely on the Server Clock

If using:

```text
serverNow - P <= clientTimestamp <= serverNow + F
P=300 seconds, F=60 seconds
```

A signed request with timestamp `t` can be accepted from `t-F` through `t+P`, meaning a nonce claimed at the early edge must be remembered for at least **P+F=360 seconds**, plus a suitable margin (e.g., 370-second TTL).

Spring Security **does not provide a built-in nonce store for custom HMAC**. `NonceStore.claimOnce` must be atomic across the chosen namespace, e.g., `(audience, authenticatedPrincipalId, nonce)`, with TTL and durability/consistency matching multiple verifier instances. If Redis failover loses an acknowledged nonce, old requests could be accepted again within the freshness window.

### 12.2. Key Rotation and Authenticated Principal

Planned rotation might look like:

```text
Client signing key:
  K_new ACTIVE

Server allowed verify keys:
  K_old RETIRING, until T_cutoff (exclusive)
  K_new ACTIVE
```

The verifier reads `keyId` from the signed `Authorization`, looks up **the single matching record**, verifies state, and checks HMAC with the corresponding secret. `keyId` is inside the canonical string; never try every secret until a MAC matches.

If `K_old` and `K_new` both map to `principalId=svc-payout-worker`, Spring receives **the same authenticated principal** even though `keyId` metadata differs. Idempotency scope and tenant policy must remain stable per principal, never resetting solely due to rotation.

When `K_old` is `REVOKED`, an HMAC computed with `S_old` may still be mathematically valid, yet **must never produce an authenticated principal**. Never let a revoked key enter context via stale caches or backup rollbacks.

### 12.3. Retrying a Signed Request Must Create a New Signed Attempt

Example:

```text
Attempt 1:
  keyId=K_old
  timestamp=T1
  nonce=N1
  idempotencyKey=OP-42
  signature=HMAC(S_old, canonical(..., K_old, T1, N1, OP-42))

Attempt 2 after retry/rotation:
  keyId=K_new
  timestamp=T2 (new)
  nonce=N2 (new)
  idempotencyKey=OP-42 (preserves logical operation)
  signature=HMAC(S_new, canonical(..., K_new, T2, N2, OP-42))
```

A gateway that automatically retries **the exact `Authorization`** after nonce `N1` was claimed will be replay-rejected. Place signer-aware retries in the client SDK rather than disabling nonce checks. A payout API also requires atomic idempotency/transactions at the business layer so Attempt 2 does not create a new side effect if Attempt 1 committed before its response was lost.

## 13. Testing Spring Security: Principal Exists Only After HMAC Succeeds

### 13.1. Three Coordinated Testing Levels

**Unit tests for `HmacVerifier`**: use fake `CredentialRegistry`, `NonceStore`, and `Clock.fixed`; test canonical bytes, MAC, key status, freshness, nonce claims, and returning `VerifiedHmacIdentity`. No web server startup required.

**Spring Security/MockMvc integration tests**: use `@SpringBootTest`, `@AutoConfigureMockMvc`, and `spring-security-test` to ensure real requests traverse **the exact filter chain**. Verify `401`/`403`/`503`, context holds the right principal, controller body remains intact, and the filter does not run twice.

**End-to-end gateway tests**: send requests through the real reverse proxy/ingress, testing raw request target, authorization header, Content-Type/body bytes, clocks, key rotation, and multi-node nonce stores. MockMvc alone misses many proxy/HTTP framing issues.

### 13.2. What to Assert Beyond HTTP Status

Example test workflow:

```text
Fixture:
  audience=payments-api-prod
  clientId=payout-worker
  keyId=K1
  secret=S1 (32 bytes CSPRNG, test-only)
  principal=svc-payout-worker
  authorities=[payouts:create]
  allowedTenants=[merchant-a]
  clock=t0=1700000000

Signed request A:
  method=POST
  target=/api/hmac/v1/payouts?tenant=merchant-a
  body bytes={"amount":120000,"currency":"VND"}
  operationId=OP1 (16 bytes base64url)
  timestamp=t0
  nonce=N1 (16 bytes base64url)
  signature=HMAC-SHA256(S1, canonical A)
```

Assertions when A is valid:

- `HmacVerifier` performs exactly one `registry.find(payments-api-prod,payout-worker,K1)`.
- `NonceStore.claimOnce(payments-api-prod,svc-payout-worker,N1,ttl)` is called **after valid HMAC**.
- `Authentication.getPrincipal()` is `HmacPrincipal("svc-payout-worker","payout-worker","payments-api-prod","K1")`.
- `Authentication.isAuthenticated()` is `true` and `getCredentials()==null`.
- Authorities come from the trusted record, never from request-sent `X-Authorities`.
- Controller's `@AuthenticationPrincipal` receives **the same principal**; `@RequestBody` still receives the exact body.
- Controller/business runs only if both authority and **tenant policy** ALLOW.
- Context is cleared after the request; subsequent requests do not inherit principals from the thread pool.
- Business idempotency commits the side effect only once across retries of the logical operation.

### 13.3. A Basic Test for Missing Authorization

This example **illustrates the MockMvc portion**; to run in practice, provide fake test beans for `CredentialRegistry`, `NonceStore`, `TenantAuthorization`, and `PayoutService`, and include the application dependencies mentioned earlier.

```java
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet
        .AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class HmacPrincipalHttpTest {
    @Autowired
    MockMvc mvc;

    @Test
    void missingAuthorizationIsNotAuthenticated()
            throws Exception {
        mvc.perform(post("/api/hmac/v1/payouts")
                    .queryParam("tenant", "merchant-a")
                    .contentType(MediaType.APPLICATION_JSON)
                    .content(
                        "{\"amount\":120000,\"currency\":\"VND\"}"))
                .andExpect(status().isUnauthorized());
    }
}
```

This test **does not prove valid HMACs are verified properly**; it only proves missing Authorization is rejected by the HMAC chain. Add tests using **signed fixtures whose HMAC is computed by an independent test helper**, without substituting `@WithMockUser`. `@WithMockUser` simulates a pre-populated `SecurityContext`; relying on it can accidentally bypass full canonical HMAC verification.

### 13.4. Verifying the Principal via a Test Controller

A test controller can capture the principal in a controlled manner:

```java
// Pseudocode for test-only controller/service:
record ObservedPrincipal(
    String principalId, String clientId,
    String audience, String keyId) {}

AtomicReference<ObservedPrincipal> observed = new AtomicReference<>();

// When a valid request reaches the test controller:
HmacPrincipal principal = /* @AuthenticationPrincipal */;
observed.set(new ObservedPrincipal(
    principal.principalId(), principal.clientId(),
    principal.audience(), principal.keyId()));

// Assert after MockMvc.perform(signed request):
assertEquals("svc-payout-worker", observed.get().principalId());
assertEquals("payout-worker", observed.get().clientId());
```

Never put raw secrets or the entire `Authentication` into test logs. For invalid-MAC requests, tests must assert **the controller was never called** and `observed` remained unchanged.

### 13.5. Negative Test Matrix for Authenticated Principal

| Test | Input / Condition | Expected Result |
| --- | --- | --- |
| Valid request | ACTIVE credential, valid MAC, fresh timestamp, new nonce | Authenticated `HmacPrincipal` + accurate authorities. |
| Missing Authorization | Header absent | 401, no principal created. |
| Non-HMAC scheme | Bearer/Basic on HMAC-only route | 401, no fallback to other auth methods. |
| Two Authorization field lines | Duplicate header | 401/400 per contract, never pick first/last. |
| Duplicate keyId auth-param | `keyId=K1, KEYID=K2` | Rejected; no ambiguity. |
| Unknown auth-param | `scope=admin` outside grammar | Rejected; no admin granted. |
| Unknown Client ID | No registry record | 401, no default secret. |
| Unknown Key ID for valid client | `K_unknown` | 401, never try all secrets. |
| Client A claims Client B | Keep A's MAC, change clientId | MAC/credential rejected. |
| Key ID changed after signing | Keep K1 signature, change to K2 | Rejected. |
| ISSUED credential not yet active | Mathematically valid MAC | Not authenticated. |
| REVOKED credential | Valid MAC with old secret | Not authenticated. |
| RETIRING key within grace | Valid MAC and timestamp, server time before cutoff | Can authenticate per policy. |
| Key past `verifyUntil` | Fresh MAC but past verify deadline | 401, never use client timestamp to extend key life. |
| Wrong secret | Signer uses S2 instead of S1 | MAC rejected. |
| Padded Base64URL signature | 44-char text with `=` | Rejected per strict contract. |
| Noncanonical signature pad bits | Decodes to similar bytes yet re-encodes differently | Text rejected. |
| 31/33-byte signature | Wrong binary MAC length | Rejected before MAC comparison. |
| First/last signature byte altered | One HMAC bit flipped | Rejected, no context created. |
| Body hash altered | Header mismatches exact body bytes | Rejected. |
| JSON body whitespace altered | Different bytes even if object semantics match | Rejected unless re-signed. |
| Method POST changed to GET | Method/route changed | Contract/MAC rejected. |
| Raw target changed | `tenant=merchant-a` → `merchant-b` | MAC rejected if old signature kept. |
| Client re-signs for Tenant B | Valid MAC, principal allowed only Tenant A | Authentication passes, **authorization 403**. |
| Spoofed `X-Authorities` header | Client requests elevated permissions | No effect on server authorities. |
| Spoofed `X-Authenticated-Principal` header | Client claims admin | No effect on `HmacPrincipal`. |
| Past timestamp | `signedAt < now-300` | 401, nonce not claimed. |
| Future timestamp | `signedAt > now+60` | 401, nonce not claimed. |
| Malformed timestamp | Milliseconds/negative/overflow | Rejected, no arbitrary timezone conversion. |
| Invalid Base64URL nonce | 15 bytes/string with padding | Rejected. |
| Replayed signed attempt | Same keyId/timestamp/nonce/MAC | Subsequent attempt 401, controller does not run. |
| Nonce reuse across key rotation | Same principal, `K_old` and `K_new` with same nonce | Nonce store rejects second attempt. |
| Nonce store unavailable | Valid MAC but cannot claim atomically | 503/fail closed, no principal created. |
| Registry unavailable | Cannot confirm key status | 503/fail closed, no default key. |
| Stale registry after revocation | Node still holds old key/authority cache | Must reject revoked key per policy/revocation SLA. |
| Principal lacks authority | Valid MAC, lacks `payouts:create` | 403, no payout executed. |
| Principal has authority, disallowed tenant | `tenant=merchant-b` | 403/404 policy, never routed to B. |
| Auth context thread leak | Request B after Request A on same thread | B must never see Principal A. |
| Double-registered filter | Authorization/nonce claimed twice | Test detects; config uses single registration. |
| Body consumed by filter | `@RequestBody` reads empty body | Test fails, wrapper fixed. |
| Body exceeds 1MiB | Stream exceeds limit | 413, never hashed or routed to business. |
| Gateway strips Authorization | Header dropped | Not authenticated. |
| Gateway rewrites URI | Signer/verifier see different raw target | MAC fails or trusted pre-rewrite verification. |
| Gateway transforms body | Exact body bytes altered | Body digest/HMAC fails. |
| App has multiple SecurityFilterChains | HMAC route matches another chain | Negative test ensures HMAC route cannot be `permitAll`. |
| Key rotation same principal | K1 → K2, different raw secrets | `principalId` follows policy; `keyId` metadata updates. |
| Retry after lost response | Stable `operationId`, new nonce/MAC | Payout not created a second time. |
| Resource B shares ID format with A | Authenticated A requests object B | Object-level authorization denies. |
| Authz policy changes during async job | Old request already enqueued | Worker checks context/capabilities/ownership at execution time. |
| Registry fallback bug | Null lookup falls back to `DEFAULT_SECRET` | Test fails; no acceptance path allowed. |

### 13.6. Testing Gateways and Multiple Nodes

Do not conclude "authenticated principal is secure" merely because `HmacVerifier` unit tests pass. In realistic environments:

- Send signed requests through the real ingress/host, over HTTP/1.1 and HTTP/2 if supported.
- Check whether URI path/query, Host/authority, Content-Type, body bytes, and `Authorization` are rewritten or stripped by the proxy.
- Send requests with a new key across multiple verifier replicas/regions; verify all have received the policy revision and secret version.
- Test revoking a key while one region loses registry connectivity; measure revocation propagation and prevent stale `ACTIVE` keys from surviving past SLA.
- Test nonce store failover losing previously claimed data; evaluate replay gaps/quarantine.
- Test `tenant=B` with a valid MAC from Client A; controller/service must deny B.
- Verify 401/403/503 responses contain no unknown key IDs, raw MACs, expected digests, principal secrets, or sensitive resource metadata.

## 14. Observability, Operations, and Troubleshooting

### 14.1. What to Measure Without Leaking Secrets?

| Suggested Metric / Audit Category | Meaning |
| --- | --- |
| `hmac_auth_attempt_total{outcome="success\|fail"}` | HMAC authentication rate. |
| `hmac_auth_failure_total{cause="unknown_key\|bad_mac\|timestamp\|replay"}` | Internal diagnosis while keeping public errors generic. |
| `hmac_registry_lookup_errors_total` | Detects credential registry/secret manager outages. |
| `hmac_nonce_claim_errors_total` | Detects replays and nonce store dependency failures. |
| `hmac_key_status_total{status="active\|retiring\|revoked"}` | Tracks key lifecycle. |
| `hmac_security_context_missing_total` | Detects principals failing to propagate into controllers. |
| `spring_filter_chain_match_total{chain="hmac\|other"}` | Verifies route/chain selection. |
| `hmac_authz_denial_total{action="payouts:create"}` | Distinguishes permission denials from HMAC failures. |
| `hmac_request_body_bytes` | Observes body sizes without logging body content. |
| `credential_policy_revision` | Detects config drift/revocation propagation lag. |

Metric names are **suggestions**, not Spring Security defaults. Avoid placing raw `clientId`, `keyId`, requested nonces, signatures, or sensitive tenants into unbounded-cardinality metric labels. Audits may store correlation IDs, routes, errorCategory, and redacted identifiers under access control; **never** print raw shared secrets or full `Authorization` headers.

### 14.2. A Short Debugging Workflow

```text
1. Did the real request enter the Spring Security HMAC chain?
   - Does matcher hit /api/hmac/**? Is the filter registered only once?
2. HTTP parser:
   - Exactly 1 Authorization? Valid auth params? Content-Type/body?
3. Credential selection:
   - Does audience/clientId/keyId mapping have a record and valid status?
4. HMAC:
   - Do raw secret bytes, algorithm, and 12-line canonical text match?
   - Were raw URI and exact body altered by a gateway?
5. Freshness/replay:
   - Server time, signed timestamp, atomic nonce store claim?
6. SecurityContext:
   - Did the filter create an authenticated token after verification?
   - Is principal of type HmacPrincipal? Is credentials=null?
7. Authorization:
   - Are authorities issued by the registry? Does tenant/resource policy ALLOW?
8. Business:
   - Is Idempotency-Key scoped by principal+tenant?
   - Has the prior attempt's outcome already committed?
9. Multi-region:
   - Policy revision, key rotation, stale caches, nonce failover?
10. Record correlation/error category; never log secrets/mac/sensitive bodies.
```

### 14.3. Common Errors and Where to Fix Them

| Symptom | First Suspect | What Not to Do |
| --- | --- | --- |
| 401 on all requests after release | HMAC chain didn't match, raw target rewritten, signer using wrong secret | Do not enable `permitAll`. |
| MAC passes in unit test, fails at ingress | URI/query/header/body bytes altered by proxy | Do not drop signed fields. |
| Controller receives `principal=null` | Filter didn't set context, wrong filter order, route hit another chain | Do not trust `clientId` from request. |
| Controller receives principal from prior request | Forgot to clear context or global mutable context | Do not reuse `SecurityContext`. |
| Controller receives empty body | Filter read body upfront, wrapper not replayable | Do not drop body integrity. |
| 401 instead of 403 when missing tenant permission | Mixing HMAC failure with authz exception | Do not treat missing permission as bad MAC. |
| 403 on request missing HMAC | Anonymous/matcher/entry point misconfigured | Do not auto-create authenticated tokens. |
| Nonce rejected on first attempt | Filter registered twice, proxy retried identical attempt, nonce reused | Do not disable nonce checks. |
| New client intermittently gets 401 | Verifier registry revision stale / negative cache | Do not fall back to a default key. |
| Revoked key still verifies on one node | Stale status cache / revocation gap | Do not rely on old backup status. |
| 503 when registry is down | Proper dependency-unavailable behavior | Do not accept requests without records. |
| Request from Tenant A returns Tenant B data | Wrong tenant/object authorization or cache key | Do not treat a valid MAC as sufficient permission. |

## 15. Step-by-Step Hands-On Exercise

Build an experimental Spring Boot 3 / Spring Security 6 **Servlet** API:

1. **Create route:** `POST /api/hmac/v1/payouts?tenant=merchant-a` with `Content-Type: application/json`, JSON body bytes, and `Idempotency-Key`.
2. **Define credential record:** `audience,clientId,keyId,principalId,rawSecretRef,keyStatus,notBefore,verifyUntil,authorities`. Separate raw secrets from the principal.
3. **Provision test key:** generate a 32-byte HMAC shared secret and an independent public opaque key ID via `SecureRandom`; store in a test secret store, never hardcoding production keys.
4. **Build canonicalizer:** generate the exact 12 lines of `spring-principal-v1` including signed method, raw URI/tenant, Content-Type, exact body hash, Idempotency-Key, timestamp, and nonce.
5. **Build client signer:** HMAC-SHA256 over canonical UTF-8, unpadded Base64URL, Unix seconds timestamp, fresh 16-byte nonce per attempt.
6. **Build verifier:** strict-parse Authorization, look up `(audience,clientId,keyId)`, check ACTIVE/RETIRING/time window, compare MAC bytes with `MessageDigest.isEqual`, atomic nonce claim.
7. **Design immutable `HmacPrincipal`:** hold only trusted `principalId`/`clientId`/`audience`/`keyId`, with no secret.
8. **Create authenticated token at the right point:** call `UsernamePasswordAuthenticationToken.authenticated(principal,null,serverAuthorities)` **only after** the verifier passes.
9. **Add `OncePerRequestFilter` to `SecurityFilterChain`:** matcher `/api/hmac/**`, stateless, HMAC filter before anonymous and authorization. Ensure the filter is not auto-registered globally in the Servlet container.
10. **Preserve body:** use a buffering wrapper capped at 1MiB or an equivalent tested streaming design; the controller must read the exact bytes the signer signed.
11. **Enable route authority:** require `payouts:create` via `authorizeHttpRequests`/`@PreAuthorize`.
12. **Enable tenant authorization:** Client A has permission for `merchant-a` but not `merchant-b`; a fresh valid HMAC for B must still return 403.
13. **Test missing/invalid HMAC:** 401, no authenticated principal, no business side effects.
14. **Test registry/KMS outage:** 503/fail closed, no fallback.
15. **Test key states:** `ISSUED`/`REVOKED` never authenticate; `RETIRING` works only until `verifyUntil`.
16. **Test timestamp/nonce:** replays and expired timestamps rejected, nonce never claimed before MAC, test with `Clock.fixed`.
17. **Test body bytes:** JSON whitespace, Content-Type, raw target/query, or idempotency header changes after signing must all fail per contract.
18. **Test `SecurityContext`:** exact principal/authorities/`credentials=null` in controller, no leakage to subsequent requests.
19. **Test chain collision:** Bearer tokens or `@WithMockUser` must not silently bypass the HMAC endpoint; verify route matchers and filter order.
20. **Test retries:** new attempt with different nonce/timestamp/MAC and same operation ID; business idempotency prevents a second payout.
21. **Test gateway:** path rewrites, header stripping, body re-serialization, and internal principal header spoofing.
22. **Test multi-node:** shared nonce store, revocation propagation, and key status consistency.
23. **Write runbook and telemetry:** correlate authentication, authorization, dependency failures, and business conflicts without letting keys/Authorization enter logs.

**Self-assessment questions:**

- Why cannot `clientId` inside `Authorization` be treated as an `Authenticated principal` yet?
- Why must an authenticated `Authentication` be created only after HMAC/key status/timestamp/nonce all pass?
- Which fields should `HmacPrincipal` hold, and which fields must it **never** hold?
- How does `SecurityContextHolder` bind identity to a request/thread, and why must the context be cleared when the request ends?
- Does `UsernamePasswordAuthenticationToken.authenticated(...)` mean the request must use username/password?
- Why does `Authentication.isAuthenticated()` alone not prove a request is HMAC-authenticated?
- Does `@AuthenticationPrincipal` verify HMAC itself? Who creates the object it returns?
- Why cannot authorities signed inside a request be treated automatically as server-issued permissions?
- Why doesn't the `payouts:create` authority permit payouts for every tenant?
- Does `ContentCachingRequestWrapper` automatically turn an HTTP body stream into a replayable stream for the controller?
- Why must the HMAC filter handle authentication exceptions occurring before downstream filters?
- Does `ExceptionTranslationFilter` necessarily catch every error thrown from a filter placed ahead of it?
- If the same `keyId` belongs to two different clients, which fields should the registry look up by?
- When keys rotate while the principal stays constant, should the idempotency namespace be keyed to the principal or the key ID?
- How do nonces and `Idempotency-Key` differ during client retries?
- If the registry is unavailable, may you set `SecurityContext` as authenticated to "save the API"?
- If a gateway modifies URI/body after signing, should you fix canonical/trust boundaries or drop signed fields?
- If the controller sees the right principal while the resource belongs to another tenant, which check layer must still run?

## 16. References

- **Spring Security Reference — Servlet Authentication Architecture:** `Authentication`, `AuthenticationManager`, `AuthenticationProvider`, and `SecurityContextHolder`.
- **Spring Security Reference — Servlet Security Architecture:** `SecurityFilterChain`, `FilterChainProxy`, `OncePerRequestFilter` integration, `ExceptionTranslationFilter`, and filter ordering.
- **Spring Security Reference — Authorization:** `authorizeHttpRequests`, `AuthorizationManager`, `@EnableMethodSecurity`, `@PreAuthorize`, and `@AuthenticationPrincipal`.
- **Spring Framework Reference / Servlet API:** `HttpServletRequestWrapper`, `ServletInputStream`, `ContentCachingRequestWrapper`, MVC argument resolution, and async context propagation.
- **RFC 2104 — HMAC: Keyed-Hashing for Message Authentication:** shared-secret MAC and authentication principles.
- **RFC 4231 — Identifiers and Test Vectors for HMAC-SHA Algorithms:** HMAC-SHA256 test vectors.
- **RFC 4648 — Base16, Base32, and Base64 Data Encodings:** canonical Base64URL encoding.
- **RFC 9110 — HTTP Semantics:** Authorization, WWW-Authenticate, 401/403, HTTP method, and URI semantics.
- **RFC 9421 — HTTP Message Signatures:** HTTP signing standard **distinct from** the custom `spring-principal-v1` contract.
- **NIST SP 800-57 Part 1 — Recommendation for Key Management:** key lifecycle, rotation, and revocation.
- **OWASP Authentication Cheat Sheet:** authentication failures, rate limiting, and authentication bypass.
- **OWASP Authorization Cheat Sheet:** deny by default, least privilege, and resource/tenant checks.
- **OWASP Secrets Management Cheat Sheet:** protecting shared secrets, rotation, and incident response.
- **Java SE 17 API:** `javax.crypto.Mac`, `javax.crypto.spec.SecretKeySpec`, `java.security.MessageDigest`, `java.time.Clock`, and `java.util.Base64`.
- **Production secret manager / credential registry / nonce store / API gateway documentation:** behavior of raw bytes, status, revocation, failover, duplicate headers, and trusted delegation.

## 17. Conclusion

**Authenticated principal in Spring Security** is not data copied straight from an HTTP header. It is **the result of successful authentication** after the server selects the exact HMAC shared secret by `(audience,clientId,keyId)`, validates the canonical request/MAC, credential lifecycle, timestamp freshness, and nonce replay protection.

Only when all of those succeed may the HMAC filter construct an authenticated `Authentication` containing **an immutable `HmacPrincipal` and server-issued authorities**, placing it in `SecurityContext` for the current request without carrying the raw secret. `SecurityFilterChain` checks authentication/authorities, while controllers and services must still enforce **tenant, resource, action, and idempotency** prior to side effects. A request with a valid HMAC can still receive **403** if permissions are missing; a revoked key or replayed request must still receive **401** even if the MAC matches mathematically.

In production integration, verify **filter ordering, body replayability, header/canonical consistency across gateways, context cleanup, fail-closed dependency errors, and smooth transitions to new keys during rotation**. Those boundaries ensure Spring Security trusts **the exact proven identity** without confusing caller claims, credential verification, and business authorization.
