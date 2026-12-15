# 401 Unauthorized in HTTP Request Authentication with HMAC

## 1. Lesson Objectives

This lesson belongs to the **Error semantics** chapter in the **SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION** module. This module designs HTTP request authentication using **HMAC and a shared secret**, based on a canonical request consisting of the method, URI, headers, or body according to the signing contract; the system must also prevent replay using timestamps/nonces, manage key rotation, test requests passing through a gateway/proxy, and distinguish **authentication** from **authorization**.

The core question of this lesson is: **when must an HTTP request receive `401 Unauthorized`, what is that response allowed to disclose, and how do we return 401 properly in a Java/Spring application?**

After this lesson, learners will be able to:

- Explain the true meaning of HTTP 401, including the `WWW-Authenticate` requirement, rather than inferring from the historical name “Unauthorized”.
- Classify scenarios involving missing, invalid, expired, or replayed HMAC authentication credentials; distinguish them from 400, 403, 413, 429, and 5xx.
- Design a consistent error body that assists clients and operations without exposing key existence, detailed verification reasons, or sensitive data.
- Connect errors from the HMAC verifier to `AuthenticationEntryPoint` or `ServerAuthenticationEntryPoint` in Spring Security, avoiding swallowing infrastructure errors and avoiding sending the response twice.
- Write tests covering HTTP status, challenge headers, error body, and logs/metrics, and ensure business handlers do not execute when authentication fails.

## 2. “401 Unauthorized” Is Actually About Authentication

The reason phrase “Unauthorized” is easily confused with “lacking permission”. Under current HTTP semantics, **401** means the request has not been applied because it **lacks valid authentication credentials** for the target resource. The sender may retry **with new/valid credentials**.

**403 Forbidden** is used when the server understood the request and refuses to perform the action; in authenticated APIs, the typical case is **the client is already authenticated but lacks permission** for the action/resource. HTTP does not require the server to explain why access is forbidden; the system may use 404 to avoid disclosing the existence of certain resources, under a consistent policy.

Examples:

- Client `partner-a` does not send `X-Key-Id` and `X-Signature`, while `POST /partner/orders` requires HMAC: **401**.
- Client sends an HMAC signature that does not match the canonical request: **401**.
- Client sends a valid signature, but `partner-a` is only allowed to read orders for tenant A and attempts to modify an order for tenant B: **403** (or 404 if a resource-hiding policy is applied).
- Client sends a valid HMAC, but the body exceeds the API's size limit: **413 Content Too Large**—do not turn every error into 401.

The distinction lies in the decision at the **authentication boundary** and the **authorization boundary**:

```mermaid
flowchart TD
    A["Request arrives at HMAC-protected API"] --> B{"Valid HMAC credentials?"}
    B -- "No / cannot verify" --> C["401 + WWW-Authenticate"]
    B -- "Yes" --> D["Authenticated principal"]
    D --> E{"Allowed to perform action?"}
    E -- "No" --> F["403 (or 404 per policy)"]
    E -- "Yes" --> G["Business handler"]
```

The diagram above illustrates the main authentication/authorization flow. Credential-independent errors (malformed HTTP requests, overload, unavailable nonce store, etc.) follow different HTTP status branches, classified in the next section.

### 2.1. `WWW-Authenticate` Is Part of 401

HTTP requires a **401** response to include a `WWW-Authenticate` header field containing **at least one challenge applicable to the resource**. The challenge describes the authentication mechanism accepted by the server. Here is an example for an API with a **custom HMAC contract**:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: HMAC realm="partner-api"
Content-Type: application/problem+json
Cache-Control: no-store

{"type":"about:blank","title":"Unauthorized","status":401,"detail":"Authentication is required or invalid."}
```

In the example above, `HMAC` is a **system-defined scheme name**. It is not by default a universal standard across all HTTP SDKs: the development team must document how clients construct headers, the canonical request, and the signature, as well as how to handle the challenge. `realm="partner-api"` only describes the protection scope and does not disclose secrets or account details. If the system supports multiple schemes, the challenge must reflect the schemes that actually apply; do not inject `Basic` or `Bearer` simply because a library provides them if the endpoint only supports HMAC.

Many HMAC systems use `X-Key-Id`, `X-Timestamp`, `X-Nonce`, and `X-Signature` headers instead of `Authorization`. That **does not remove the obligation to design an appropriate challenge when returning 401**. You cannot simply send an error JSON body and treat it as complete HTTP semantics. Using a custom scheme name in `WWW-Authenticate` must be standardized in the **internal/partner API contract**, including how intermediary clients handle it.

Note: 401 is **not** an instruction telling the client to resend the **exact same signed request**. With replay protection, a valid retry requires a new timestamp/nonce and must re-sign the canonical request; never return the secret in the response.

## 3. Identifying HMAC Failures That Lead to 401

An HMAC verifier typically must check multiple constraints simultaneously:

1. The endpoint requires HMAC and the request provides all authentication fields specified by the contract.
2. `keyId` is properly formatted; looking it up yields an active credential matching the client/tenant/hop scope.
3. Timestamp is a valid value and lies within the accepted clock skew window.
4. Nonce is properly formatted and unused; anti-replay requires an **atomic claim** on a store shared across instances.
5. The canonical request is constructed in **one exact format** from the method, raw URI/query, signed headers, and SHA-256 of the actual received body bytes.
6. The HMAC-SHA256 signature is decoded properly and matches the MAC computed using the shared secret associated with that credential.
7. Only when all authentication conditions are satisfied does the system create the `Authentication`/principal and proceed to authorization.

For an HMAC API, the following scenarios are typically grouped under **401** when the failure pertains to authentication information or the validity of the HMAC proof:

| Scenario | Reason Authentication Failed | HTTP |
|---|---|---|
| Missing `X-Key-Id`, `X-Signature`, or required signing protocol fields | Incomplete credential set | 401 |
| Non-existent, disabled, or expired `keyId` | No corresponding active credential | 401 |
| Wrong signature, unsupported algorithm/version, or corrupted Base64 | Failed to prove possession of the shared secret per contract | 401 |
| Body hash does not match bytes received by server | Request integrity proof failed | 401 |
| Timestamp skew exceeds window | Request ineligible for authentication under time policy | 401 |
| Nonce already used within the same credential namespace | Replayed request per anti-replay mechanism | 401 |
| Canonical request differs due to raw path/query/header after proxy rewrite | MAC cannot be verified on the request at the verification point | 401 |
| Duplicate signature header, invalid value, or non-conforming representation | No single reliable way to interpret credentials | 401 if rule belongs to auth contract |

For **malformed authentication field** cases, the API must define a consistent rule between 400 and 401: if the error is an **invalid HMAC credential**, using 401 preserves “unauthenticated” semantics and facilitates a uniform safe response. If **the entire HTTP request is syntactically invalid**, the request-target cannot be parsed, or it violates HTTP at the transport level, the HTTP server/gateway may reject it with 400 before the HMAC filter is invoked. Do not force every HTTP parser response into 401.

### 3.1. Do Not Claim the Nonce Before Verifying the Signature

If using Redis, a common anti-replay approach is claiming the nonce with an atomic command (for example, `SET key 1 NX EX ttl`). **Claim only after the MAC is valid**; doing it too early allows an attacker who knows a key ID/nonce to “burn” a client's valid nonce without possessing the secret.

Minimum sequence:

```text
Parse headers with size/count limits
    ↓
Validate timestamp, nonce format, and key ID
    ↓
Look up active credential
    ↓
Compute body digest, build canonical request
    ↓
Compute MAC with secret and compare securely
    ↓
Atomically claim nonce shared across all nodes
    ↓
Create principal → authorization
```

In some architectures, the exact ordering of format checks, key lookup, and body reading may be optimized for resource usage, provided it creates no unsafe side effects and never passes an unauthenticated request to a handler. A Redis timeout/disconnect **does not mean the nonce was duplicated**: it is an infrastructure dependency error, must fail closed, and must be handled separately.

## 4. Decision Table: 401 or Another Status Code?

Do not write a `catch (Exception) { return 401; }`, as it hides programming bugs, network failures, and nonce store outages.

| Condition | Typically Appropriate Response | Classification Hint |
|---|---|---|
| Missing/invalid HMAC proof | **401 Unauthorized** | Authentication failure |
| Valid HMAC, principal lacks scope/permission on tenant or resource | **403 Forbidden** | Authorization failure |
| Malformed HTTP request independent of signing (e.g., unparseable request-target syntax) | **400 Bad Request** | Malformed request |
| Body exceeds infrastructure/API limit | **413 Content Too Large** | Payload/resource limit |
| Rate limit exceeded for IP/client/route | **429 Too Many Requests** | Throttling; may send `Retry-After` |
| Credential/nonce store temporarily unavailable | **503 Service Unavailable** or appropriate 5xx | Fail closed; do not turn infra outage into “wrong secret” |
| Unexpected internal processing error (bug, response serialization error, etc.) | **500 Internal Server Error** | Server error; must have logs/correlation |
| Proxy/gateway fails to receive valid response from upstream | **502 Bad Gateway** at gateway | Upstream communication failure; do not blame client |
| Request hits an endpoint that does not require HMAC | Per route policy (may be public or use another scheme) | Do not force HMAC 401 app-wide |
| Valid signature, but object/resource does not exist | **404 Not Found** | Not an authentication error |

**Note on 503:** if a request cannot be verified because the nonce/credential store is unavailable, do not proceed assuming it is “probably valid”. The client status may be **503**, with `Retry-After` when a reasonable estimate exists; showing a generic infrastructure error does not require exposing Redis/KMS/Vault internals. Some systems mask details at the edge per policy, yet must still measure and classify the true cause in telemetry.

**Note on 403:** successful authentication **does not** automatically grant authorization. If the shared secret belongs to tenant A while the request requires modifying tenant B's data, a valid HMAC only identifies who sent the request; the authorization layer must still deny it.

**Note on 401 vs 404:** when a resource exists but must not be revealed to an unauthorized party, the API may return 404 under a fixed, tested policy to avoid creating an object-ID enumeration oracle. Never vary randomly between 401/403/404 based on key ID or signature values, as that easily leaks information.

## 5. Designing a Safe Error Response

A good response has three properties: **contract consistency**, **enough information for the client to know it must re-authenticate**, and **no oracle** for attackers guessing keys or signatures.

### 5.1. One Uniform Response for All Authentication Failure Reasons

Example in `application/problem+json` format, compatible with HTTP Problem Details structure:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: HMAC realm="partner-api"
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-Id: req-e0c7a1

{
  "type": "about:blank",
  "title": "Unauthorized",
  "status": 401,
  "detail": "Authentication is required or invalid.",
  "requestId": "req-e0c7a1"
}
```

`requestId` is a custom extension field defined by the API to correlate internal logs; it is **not** a mandatory standard field of Problem Details. A custom `type` URL may be used, but only if that URL describes a general error category and is actively maintained. `Cache-Control: no-store` reduces the risk of caching responses containing authentication context; still, secrets/signatures must never be placed in the response.

Keep the **same HTTP status, generic message content, and body shape** for the following failures: non-existent key, revoked key, wrong MAC, invalid timestamp, duplicate nonce. Clients do not need internal root causes to use the API safely: they can synchronize their clock, refresh the nonce, re-sign, and consult integration docs. If support requires extra context, use a request ID or a public error code that **does not distinguish secrets**.

### 5.2. Information That Must Not Appear in a 401 Response

Do not return:

- `sharedSecret`, `expectedSignature`, key material, raw payloads with sensitive data, or the full canonical string.
- “Key `partner-42` exists but is expired”, “this nonce has already been recorded”, “signature only failed on body hash”, “this tenant has no key”.
- Exact timing configurations precise enough to optimize attacks, active key ID lists, or detailed rotation state.
- Full stack traces, configuration file paths, Redis/KMS/Vault service names, or filter/gateway implementation details.

Be aware that **response timing** and network behavior can also create side channels. Compare MACs using a constant-time-oriented comparison function such as `MessageDigest.isEqual(byte[], byte[])` after enforcing a fixed signature length; avoid branching that returns different information per key ID. Even with safe MAC comparison, **the entire HMAC pipeline is not inherently constant-time** (e.g., key lookup, body reading). Apply rate limits, input size limits, telemetry, and non-existent key handling policies to mitigate risk.

### 5.3. Sharing Internal Reasons via Metrics/Logs, Not via HTTP

The system should log internal events with fields such as:

```json
{
  "event": "hmac_auth_failed",
  "reason": "invalid_mac",
  "requestId": "req-e0c7a1",
  "route": "/partner/orders",
  "hop": "ingress",
  "clientKeyRef": "redacted-or-hashed",
  "httpStatus": 401
}
```

`reason` can belong to a finite set such as `missing_credentials`, `malformed_credentials`, `unknown_or_revoked_key`, `invalid_mac`, `expired_timestamp`, `replayed_nonce`. Do not use arbitrary nonces/key IDs/raw paths as metric labels that cause unbounded cardinality; hashed/redacted key IDs may be logged with controlled log-read permissions. For internal error code `invalid_mac`, never print the expected MAC for “debugging”.

If HMAC failure requests spike after a gateway change, compare the **raw request-target** and body byte digest at observable points in a controlled diagnostic environment—without exposing secrets.

## 6. Handling 401 in Spring Security

In Spring, wire errors from the HMAC verifier into the **authentication failure** mechanism rather than writing HTTP 401 inside a business controller. Controllers should only execute after a request passes both authentication and authorization checks. Entry point selection and filter ordering differ between Spring MVC and WebFlux.

### 6.1. Spring MVC (Servlet Stack)

In Spring Security for Servlet applications:

- An `AuthenticationException` (e.g., `BadCredentialsException`) represents an authentication failure.
- `AuthenticationEntryPoint` generates the response requesting authentication; the security chain's error policy must use an entry point matching the HMAC scheme.
- `AccessDeniedHandler` handles forbidden access when already authenticated (typically 403).
- `ExceptionTranslationFilter` can forward `AuthenticationException` and `AccessDeniedException` from **filters positioned after it in the chain** to the appropriate entry point/handler.

Pay close attention: **a custom filter placed before `ExceptionTranslationFilter` must not assume exceptions are automatically caught by that filter**. The filter must be placed at the proper position, or intentionally invoke an `AuthenticationFailureHandler`/entry point. Do not let an arbitrary `RuntimeException` bubble out expecting the framework to always turn it into 401.

Minimal entry point example (illustrative; do not add verification logic here):

```java
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import org.springframework.http.MediaType;
import org.springframework.security.core.AuthenticationException;
import org.springframework.security.web.AuthenticationEntryPoint;

public final class HmacServletEntryPoint implements AuthenticationEntryPoint {
    private static final String PROBLEM = """
            {"type":"about:blank","title":"Unauthorized","status":401,
             "detail":"Authentication is required or invalid."}
            """;

    @Override
    public void commence(
            HttpServletRequest request,
            HttpServletResponse response,
            AuthenticationException exception) throws IOException {
        if (response.isCommitted()) {
            return; // Log internal anomaly; cannot change status/body.
        }

        response.setStatus(HttpServletResponse.SC_UNAUTHORIZED);
        response.setHeader("WWW-Authenticate", "HMAC realm=\"partner-api\"");
        response.setHeader("Cache-Control", "no-store");
        response.setContentType("application/problem+json");
        response.setCharacterEncoding("UTF-8");
        response.getWriter().write(PROBLEM);
    }
}
```

**Wiring point:** configure `http.exceptionHandling(ex -> ex.authenticationEntryPoint(new HmacServletEntryPoint()))` in the appropriately scoped `SecurityFilterChain`. If the custom HMAC filter uses a separate `AuthenticationFailureHandler`, ensure that handler invokes the same entry point so all authentication failure paths share a unified contract. The example uses `jakarta.servlet` (Spring Framework 6 / Spring Security 6 and above); Servlet versions using `javax.servlet` require corresponding imports.

Do not return 401 at the end of a business handler merely because `SecurityContext` is empty: the security chain's authentication configuration must decide which requests require credentials, where verification runs, and which failures must block the request.

### 6.2. Spring WebFlux (Reactive Stack)

Spring Security WebFlux provides `ServerAuthenticationEntryPoint` to generate responses when authentication is required. When using `AuthenticationWebFilter`, authentication errors produced by `ReactiveAuthenticationManager` should be `AuthenticationException`. Configure `ServerAuthenticationEntryPointFailureHandler` to route failures to a unified entry point.

Example using Java 17+, Spring Security WebFlux:

```java
import java.nio.charset.StandardCharsets;

import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.server.reactive.ServerHttpResponse;
import org.springframework.security.core.AuthenticationException;
import org.springframework.security.web.server.ServerAuthenticationEntryPoint;
import org.springframework.web.server.ServerWebExchange;

import reactor.core.publisher.Mono;

public final class HmacReactiveEntryPoint
        implements ServerAuthenticationEntryPoint {

    private static final byte[] BODY = (
            "{\"type\":\"about:blank\","
          + "\"title\":\"Unauthorized\","
          + "\"status\":401,"
          + "\"detail\":\"Authentication is required or invalid.\"}"
    ).getBytes(StandardCharsets.UTF_8);

    @Override
    public Mono<Void> commence(
            ServerWebExchange exchange,
            AuthenticationException error) {

        ServerHttpResponse response = exchange.getResponse();
        if (response.isCommitted()) {
            // Cannot write 401 onto an already committed response.
            return Mono.error(error);
        }

        response.setStatusCode(HttpStatus.UNAUTHORIZED);
        response.getHeaders().set(
                HttpHeaders.WWW_AUTHENTICATE,
                "HMAC realm=\"partner-api\"");
        response.getHeaders().setContentType(
                MediaType.parseMediaType("application/problem+json"));
        response.getHeaders().set(
                HttpHeaders.CACHE_CONTROL, "no-store");

        // Create a fresh DataBuffer when the publisher is subscribed.
        return response.writeWith(Mono.fromSupplier(() ->
                response.bufferFactory().wrap(BODY.clone())));
    }
}
```

To integrate the entry point with a dedicated authentication filter:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.authentication.ReactiveAuthenticationManager;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.SecurityWebFiltersOrder;
import org.springframework.security.web.server.authentication.AuthenticationWebFilter;
import org.springframework.security.web.server.authentication.ServerAuthenticationEntryPointFailureHandler;
import org.springframework.security.web.server.authentication.ServerAuthenticationConverter;
import org.springframework.security.web.server.util.matcher.PathPatternParserServerWebExchangeMatcher;

@Configuration
class PartnerHmacSecurityConfig {

    @Bean
    SecurityWebFilterChain partnerHmacChain(
            ServerHttpSecurity http,
            ReactiveAuthenticationManager hmacAuthenticationManager,
            ServerAuthenticationConverter hmacAuthenticationConverter) {

        HmacReactiveEntryPoint entryPoint = new HmacReactiveEntryPoint();

        AuthenticationWebFilter hmacFilter =
                new AuthenticationWebFilter(hmacAuthenticationManager);
        hmacFilter.setServerAuthenticationConverter(hmacAuthenticationConverter);
        hmacFilter.setAuthenticationFailureHandler(
                new ServerAuthenticationEntryPointFailureHandler(entryPoint));

        return http
                .securityMatcher(
                        new PathPatternParserServerWebExchangeMatcher("/partner/**"))
                .csrf(ServerHttpSecurity.CsrfSpec::disable)
                .httpBasic(ServerHttpSecurity.HttpBasicSpec::disable)
                .formLogin(ServerHttpSecurity.FormLoginSpec::disable)
                .exceptionHandling(ex ->
                        ex.authenticationEntryPoint(entryPoint))
                .addFilterAt(
                        hmacFilter, SecurityWebFiltersOrder.AUTHENTICATION)
                .authorizeExchange(ex -> ex.anyExchange().authenticated())
                .build();
    }
}
```

In this example, `hmacAuthenticationManager` and `hmacAuthenticationConverter` are **two components the application must implement and register as beans**:

- `ServerAuthenticationConverter` reads headers per the signing contract, enforces duplicate/length limits, and creates an **unauthenticated** authentication token. If credentials are completely absent, the converter may return `Mono.empty()` and the protected route will receive 401 at the authorization step. If authentication data is present but malformed, emit an appropriate `AuthenticationException`.
- `ReactiveAuthenticationManager` verifies the active key, canonical request, MAC, timestamp, and nonce; only when valid does it return an authenticated `Authentication`. In WebFlux, if the signature covers the **body**, the request body must be processed asynchronously and its bytes replayed downstream; passing the body between converter/filter must be carefully designed with memory limits and proper `DataBuffer` release.
- Failures such as “invalid MAC”, unknown key, or nonce replay are mapped to `AuthenticationException` subclasses like `BadCredentialsException`; do not expose those details in public responses.
- Infrastructure failures such as Redis timeout/KMS unavailable must **not** all be turned into `BadCredentialsException`. Let the system error-handling path return the appropriate 503/5xx and emit an alert.
- Place successful authentication into the **Reactor Context** via the security filter mechanism; never rely on `ThreadLocal` or call `block()`/`subscribe()` inside a reactive chain.

If building a custom `WebFilter` instead of `AuthenticationWebFilter`, the custom filter must explicitly invoke the entry point when verification yields `AuthenticationException` (and only if the response is not yet committed), while propagating authentication into `ReactiveSecurityContextHolder` upon success. The filter must be registered **once** at the proper order to avoid double verification causing false nonce replay errors.

**Why avoid setting `response.setStatusCode(401)` in multiple places?** When filters, error handlers, and gateways can all write responses, applications easily hit “response already committed”, wrong Content-Type, missing challenge headers, or partial JSON. A centralized entry point reduces inconsistent states.

### 6.3. Intentional Exception Mapping

Exceptions can be organized by internal failure category while preserving the same public contract:

```text
InvalidHmacSignatureException
ExpiredHmacTimestampException
HmacNonceReplayException
UnknownOrRevokedKeyException
MalformedHmacCredentialsException
        └── AuthenticationException (or mapped here)
                └── Authentication entry point → 401

AuthenticatedButForbiddenException
        └── AccessDeniedException → 403 (per authorization policy)

PayloadTooLargeException
        └── Dedicated error handler → 413

CredentialStoreUnavailableException / ReplayStoreUnavailableException
        └── Infrastructure error handler → 503/5xx
```

Never use `onErrorResume(Throwable.class, error -> 401)` in WebFlux or `catch (Exception)` in a Servlet filter: they can disguise programming bugs, out-of-memory conditions, overload, and timeouts as “client sent an invalid signature”. For internal errors after the response is already committed, log/correlate instead of attempting to write a new status/body.

## 7. Gateways/Proxies and Where 401 Originates

In gateway architectures, you must know **who verifies which signature**:

- **Client → Gateway:** the gateway verifies the client's HMAC over the canonical request at ingress. Missing key, wrong MAC, invalid timestamp, or nonce replay → the gateway can return **401 immediately at ingress** without forwarding to the backend.
- **Gateway → Backend (re-signing):** the gateway verifies the client, applies rewrites, and signs the outbound request with an internal key. The backend verifies the gateway signature, audience, nonce, and signed claims. If invalid → the backend returns **401 for the internal hop**. The gateway must decide how to map the response to the client while preserving internal error classification/traces and without leaking gateway credential details.
- **Pass-through proxy:** if the backend directly verifies the client's signature, any modification to the raw path/query, body, or headers covered by the signing contract can trigger 401. Clearly define the canonicalization boundary and test both client and backend.

Protocol example:

```text
Client signs: POST /public/v1/orders?x=1
Gateway rewrites: POST /internal/orders?x=1
Backend sees original client's HMAC signature

→ If backend builds canonical request on /internal/orders, MAC mismatches.
→ Returning 401 may be authentication-correct, but the root cause is a
  mismatch between gateway config and the signing contract.
```

Do not tell clients to “try another secret” when all partners suddenly receive 401 after a gateway deployment; inspect rewrites, compression, URI encoding, proxy headers, and body reading **before** concluding credentials are broken. Logging the error origin and request ID separates real authentication failures from configuration drift.

With a re-signing gateway, the backend must not blindly read `X-Verified-Client-Id` from an Internet request and grant access. Client/tenant claims must be generated by the gateway and protected by the internal hop signature or equivalent authentication. If the gateway loses connectivity to its credential store, it must not sign on behalf of an unverified request.

### 7.1. Do Not Let the Gateway Corrupt 401 Responses

Some gateways overwrite response bodies/headers or map every 401 into 403/502. Verify through testing that:

- `WWW-Authenticate` remains appropriate at the **client-facing** boundary. Do not forward an internal gateway–backend challenge verbatim if it describes a scheme/key Internet clients cannot use.
- `Cache-Control: no-store` and Content-Type are preserved when a 401 response passes through a proxy.
- Backend 401s caused by an invalid **gateway key** are logged internally as integration incidents; public responses should follow edge error-mapping contracts rather than misleadingly telling clients to rotate personal secrets.
- Reverse proxies do not inject extra `Authorization` headers or alter HMAC headers before the verification point outside the signing contract.

An API may require distinct challenges at each hop; do not mechanically apply `WWW-Authenticate: HMAC realm="partner-api"` to every internal response.

## 8. How Should Clients React to 401?

When receiving 401 from an HMAC API, clients should:

1. Verify they are calling the right endpoint, using the right signing contract version, and still hold a valid credential.
2. Synchronize clocks using a reliable operational mechanism; ensure timestamps use **seconds** if the contract specifies Unix epoch seconds.
3. Generate a **new nonce**, recompute the body digest and canonical request from the exact bytes/method/raw URI/headers to be sent.
4. If retrying, **re-sign** with the new timestamp/nonce. Do not retry infinitely when a credential is revoked or the secret is wrong.
5. Contact operations with the request ID if the issue persists; never attach the shared secret, full signature, or sensitive body to public tickets.

Clients must **not** put secrets in the URL, query string, or debug headers to “check” them. When receiving `401` after a request might have reached the backend, consider idempotency: a request with a new nonce can be treated as a valid second request. HMAC replay prevention and business idempotency are two distinct concerns; operations like order creation or payments require an idempotency key and separate transaction status checks.

For 429 or 503 errors, retry/backoff strategies following `Retry-After` (if present) differ from handling 401. Automatically swapping credentials or spamming re-signed requests every second upon 401 typically worsens failure states.

## 9. Test Matrix for 401

Unit test with an independent signer/verifier and integration test using `MockMvc` (Servlet) or `WebTestClient` (WebFlux). Authentication failure cases must assert **status, challenge header, Content-Type, body, and that the business handler did not execute**.

| Scenario | Expected HTTP | Assertions to Check |
|---|---|---|
| Missing HMAC headers on a signing-required route | 401 | Has `WWW-Authenticate`; generic response; handler does not run |
| Missing one required HMAC field | 401 | Same public response as other invalid credentials |
| Non-existent or revoked Key ID | 401 | Does not leak key existence or revocation reason |
| Wrong signature, wrong body hash, or single-byte body change | 401 | Invalid MAC/digest; no business side effects |
| Timestamp outside window | 401 | Public message does not disclose exact mechanism |
| Same key/nonce already accepted, request resent | 401 | Replay cannot run handler again |
| Two concurrent requests with same key/nonce on two nodes | At most one passes auth, one gets 401 | Nonce store uses atomic op; no two successful claims |
| Valid HMAC, client lacks permission on resource/tenant | 403 or 404 per policy | Not confused with 401; no data accessed |
| Unparseable HTTP request-target | 400 per server/gateway | Not forced into 401 by custom filter |
| Body exceeds configured limit | 413 | Not treated as wrong MAC; no authentication granted |
| Rate limit threshold exceeded | 429 | Not mapped to HMAC failure |
| Redis/nonce store temporarily unavailable | 503/5xx | Does not fail open; error logged as infrastructure |
| Secret store timeout | 503/5xx | No fake 401 emitted; handler not called |
| Proxy rewrite alters signed raw path/query | 401 at verify hop | Diagnosable via non-sensitive trace/digest |
| Gateway re-signs properly; backend verifies key/audience/nonce | Not 401 due to HMAC | Authorization still enforced afterward |
| Valid signature, but wrong gateway–backend audience | 401 at internal hop | Does not leak gateway key details to client |
| HMAC filter registered twice | Test must catch misconfiguration | No false 401 replay from double verification |
| Multiple distinct auth failures across gateway | 401 per public contract | Consistent response body/challenge; no root cause leaked |

Conceptual assertion example:

```java
// With MockMvc (Servlet), testing a request without credentials:
mockMvc.perform(post("/partner/orders")
        .contentType("application/json")
        .content("{\"sku\":\"A7\"}"))
    .andExpect(status().isUnauthorized())
    .andExpect(header().string("WWW-Authenticate", "HMAC realm=\"partner-api\""))
    .andExpect(content().contentTypeCompatibleWith("application/problem+json"))
    .andExpect(jsonPath("$.status").value(401))
    .andExpect(jsonPath("$.detail")
            .value("Authentication is required or invalid."));
```

This is an assertion example; the test project must provide the corresponding security configuration and sample route. Also verify mocked service/controller objects to guarantee **the handler is never invoked** when 401 is returned. For multi-node/Redis tests, simulate two concurrent requests with the same nonce to verify atomic claiming rather than only sending sequentially.

### 9.1. Testing Response Safety

Beyond valid/invalid cases, intentionally test:

- An existing key ID vs. a non-existent key ID: public error responses must be indistinguishable in message/JSON schema.
- Signature off by one byte vs. completely wrong signature: never return the expected MAC or raw canonical string.
- Valid signature with an old timestamp: never emit messages like “nonce never existed” / “key already exists”.
- Duplicate headers, different header-name casing, empty body, UTF-8, JSON field reordering, and queries containing `%2F`: classify errors according to the **signing contract**.
- Response already committed due to streaming: never inject a 401 body mid-payload or trigger a second-response write error.
- After key rotation: revoked old key yields 401; active new key succeeds; rotation history is not disclosed.

## 10. Practice: Design a 401 Contract for a Partner API

Assume an endpoint `POST /partner/payments` where the client signs:

```text
HMAC-V1
POST
/partner/payments
<raw query>
<keyId>
<timestamp>
<nonce>
<SHA-256 of body bytes>
```

Build the verification and error-handling flow per these requirements:

1. Define a **public 401 response** with `WWW-Authenticate`, a generic Problem Details body, `Cache-Control: no-store`, and a request ID.
2. Write checks for active key, timestamp, body digest, MAC, and nonce; claim the nonce only after the MAC is valid. Design exception classes to separate auth failures from infrastructure failures.
3. When the signature is valid, bind the client/tenant identity into the security context and enforce isolated access control: tenant A cannot modify tenant B's payments.
4. Simulate a proxy changing `/partner/payments` to `/internal/payments` before verification; explain why the backend returns 401 when the canonical contract mismatches and propose a fix (without changing status codes to hide the error).
5. Create a test table for these cases: missing signature, revoked key, nonce replay, modified body, missing permission, Redis down. For each case, state the HTTP status, challenge header, and whether the handler executes.

**Self-assessment questions:**

- Why do 401 and 403 differ even though 401's reason phrase is “Unauthorized”?
- When a client sends a wrong HMAC signature, why is returning a uniform safe message better than reporting “this key exists”?
- What role does the `WWW-Authenticate` header play, and how must it be defined when using a custom HMAC scheme?
- Why can a temporarily unavailable nonce store error never be turned into “unused nonce” or “wrong MAC”?
- Why might a request receiving 401 after a gateway rewrite be a configuration bug rather than a wrong client secret?
- Why does retrying after 401 require a new nonce, yet a new nonce does not solve payment idempotency?

**Target outcome:** given an HTTP API requiring HMAC, learners can accurately determine when to return **401 Unauthorized**, ensure consistent challenge and response bodies, prevent sensitive information leaks, maintain separation between 401/403/400/429/5xx, and implement proper authentication error paths in Spring Security even with proxies, nonce replay, and key rotation.
