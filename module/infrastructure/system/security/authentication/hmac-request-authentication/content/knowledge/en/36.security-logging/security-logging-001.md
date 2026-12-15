# Logging Authentication Events for HTTP HMAC: Capturing the Right Events Without Leaking Secrets

## 1. Context and Objectives

In the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module, clients sign HTTP requests with HMAC using a **shared secret**. Both sides must agree on a **canonical request**, consisting of the method, URI/query, signed headers, and/or body according to the contract. The server verifies the signature, prevents replay using timestamp/nonce, manages key lifecycle and rotation, handles requests routed through proxies/gateways, and only then does Spring Security decide what the client is authorized to do.

During implementation, a requirement just as critical as HMAC verification is **logging authentication events**. Operations teams need to answer questions such as:

- How many HMAC requests are accepted or rejected?
- Was a request rejected due to a missing format, invalid signature, expired timestamp, replayed nonce, unacceptable key, or an infrastructure error in the verifier?
- Did a client authenticate successfully and then get denied authorization at the next step?
- Which gateway forwarded the request, and did the failure occur before or after the proxy?
- Did a key rotation or configuration change cause a spike in error rates?

However, improper logging can create a **credential leakage channel**: shared secrets, signatures, nonces, raw bodies, canonical strings containing sensitive data, and the `Authorization` header can leak into centralized logging systems. Therefore, the **"Log authentication events"** topic in the **Security logging** chapter must be designed as part of the security architecture, with minimal data, explicit states, and clear trust boundaries.

After completing this lesson, learners will be able to:

1. Distinguish between an **authentication event**, an **authorization-denied event**, an HTTP access log, and a business audit event.
2. Design a consistent event structure for HMAC success, rejection, and verifier error.
3. Select which information may be logged according to *pre-authentication vs. post-authentication* state.
4. Write structured logs in a Spring Security custom filter without duplicate logging or turning a 403 into a 401.
5. Correlate events across gateways, services, and tracing using a safe correlation ID.
6. Test log redaction, HMAC outcomes, retry/replay, high load, and key rotation.

> **Version Scope:** Java examples are based on Spring Boot 3.x, Spring Security 6.x, and SLF4J 2.x. The main part uses Servlet/Spring MVC; a dedicated section explains Spring WebFlux. Code samples only illustrate event emission points; the HMAC verifier must implement the full algorithm and replay controls according to the actual contract.

## 2. What Is an Authentication Event?

An **authentication event** is a record emitted when the system **reaches a conclusion about an identity/credential** at an authentication boundary. For HMAC, that conclusion is emitted only after the verifier processes the signed method/URI/headers/body, key, timestamp, nonce, and corresponding policy.

It differs from other log types that are frequently mixed together:

| Log/Event Type | Emission Point | Primary Content | Example |
| --- | --- | --- | --- |
| **Authentication success** | HMAC verifier/filter concludes valid | Verified identity and success outcome | `HMAC_AUTHN_SUCCEEDED` |
| **Authentication rejected** | Verifier rejects credential/request | General reason, without attaching an unverified identity | `HMAC_AUTHN_REJECTED` |
| **Authentication infrastructure error** | Unable to conclude due to dependency or internal error | Distinguishes outages from invalid signatures; fail closed | `HMAC_AUTHN_ERROR` |
| **Authorization denied** | After Authentication exists, permission rules deny access | Authenticated principal lacks required authority/scope | `AUTHZ_DENIED` |
| **HTTP access log** | Gateway or server after the response completes | Method, route, HTTP status, latency | `POST /internal/orders → 403` |
| **Business audit event** | Service/domain when executing a business action | Permitted/committed business operation | `ORDER_CREATED` |

For example, a request with a valid signature where the client lacks `ORDER_CREATE` should produce observable records like:

```text
HMAC_AUTHN_SUCCEEDED  client_ref=svc-4c2...  route=POST /internal/orders
AUTHZ_DENIED         client_ref=svc-4c2...  reason=INSUFFICIENT_AUTHORITY
HTTP_ACCESS         route=POST /internal/orders  status=403
```

**Do not log `HMAC_AUTHN_REJECTED` simply because the final HTTP status is 403.** That request already passed HMAC authentication. Conversely, a request missing a signature generally has no trustworthy principal yet and must be logged as an authn rejection, even if the client previously sent `X-Client-Id` in a header.

### 2.1. Event Emission Points in the Processing Chain

```mermaid
flowchart TD
    A["HTTP request arrives at gateway"] --> B["Gateway attaches/generates request ID per policy"]
    B --> C["Spring Security selects HMAC chain"]
    C --> D["Verifier reads signed fields, key, timestamp, nonce"]
    D --> E{"Can verifier reach a conclusion?"}
    E -- "Dependency error" --> F["HMAC_AUTHN_ERROR; fail closed"]
    E -- "Invalid credential" --> G["HMAC_AUTHN_REJECTED; 401"]
    E -- "Valid" --> H["HMAC_AUTHN_SUCCEEDED"]
    H --> I["Place Authentication into SecurityContext"]
    I --> J{"Authorized for route/resource?"}
    J -- "Insufficient permission" --> K["AUTHZ_DENIED; typically 403"]
    J -- "Sufficient permission" --> L["Controller / service"]
    L --> M["Business audit if business action actually occurs"]
    F --> N["HTTP access log / metrics"]
    G --> N
    K --> N
    M --> N
```

An authentication success event **cannot predict the final response**. After authentication succeeds, authorization may return 403; JSON binding may return 400; the service may return 409 or a system error. Therefore, do not insert `http_status=200` into the success event before the controller has run.

## 3. Designing the Event Catalog and Reason Codes

### 3.1. Three Outcomes with Distinct Meanings

Define three clear outcome categories:

- **SUCCEEDED:** The signature and all authentication conditions passed; the verifier returns an authenticated `Authentication`.
- **REJECTED:** The request does not satisfy the HMAC contract. No trusted identity is established, and 401 is typically returned per the API contract.
- **ERROR:** Verification cannot be performed reliably due to a dependency failure, bug, or infrastructure state. Reject the request safely (*fail closed*), but do not count it as an invalid client signature.

A failure due to an unavailable nonce store must be classified as **ERROR**, never turned into success just because "no duplicate nonce was observed." If the API uses 503 for dependency outages or 500 for system errors, response codes must be consistent and separated from internal reason codes.

### 3.2. Short, Server-Controlled Reason Codes

| Outcome | Illustrative Reason Code | Operational Meaning |
| --- | --- | --- |
| REJECTED | `MISSING_CREDENTIALS` | Required headers per contract are missing |
| REJECTED | `MALFORMED_CREDENTIALS` | Header has invalid encoding/format/length or ambiguous values |
| REJECTED | `SIGNATURE_INVALID` | Signature does not match canonical bytes |
| REJECTED | `TIMESTAMP_OUT_OF_WINDOW` | Timestamp is expired or too far in the future |
| REJECTED | `NONCE_REPLAY` | Nonce was already used within the replay-prevention scope |
| REJECTED | `KEY_NOT_ACCEPTED` | Key is not accepted under current policy |
| REJECTED | `CANONICAL_REQUEST_INVALID` | Request cannot be canonicalized according to the contract |
| ERROR | `KEY_STORE_UNAVAILABLE` | Key registry is temporarily unreachable |
| ERROR | `NONCE_STORE_UNAVAILABLE` | Unable to check/record nonce with required atomicity |
| ERROR | `AUTHENTICATOR_INTERNAL_ERROR` | Application error outside the rejection list |
| SUCCEEDED | `VERIFIED` | Signature, freshness, and key have been verified |

This list requires versioning and clear rules: the same error must not be logged as `INVALID_SIGNATURE` in one code path and `BAD_MAC` in another. Do not use `exception.getMessage()` as a reason code or log message, as messages can contain request data, key IDs, URIs, bodies, or underlying library details.

For **public-facing API responses**, you may return only a generic code such as `INVALID_HMAC_REQUEST` for the REJECTED group; specific reasons are kept in access-controlled internal audit logs. Do not disclose whether a key exists, whether a key was revoked, or the expected signature.

### 3.3. How Verification Order Affects Event Semantics

A verifier may select the key, parse canonical data, and check signature, timestamp, and nonce in an order suited for performance and attack resistance. However, the event must reflect the **exact conclusion**:

1. Do not log `SUCCEEDED` merely because the HMAC digest matches if the timestamp has already expired.
2. Do not log `SUCCEEDED` if the nonce has not yet been atomically recorded in the shared store.
3. Do not log `REJECTED` as "invalid signature" when the key registry actually timed out and the key was never retrieved.
4. If a request violates multiple conditions simultaneously, define a rule to select **one primary reason code** consistent with the verifier's evaluation order.
5. A `NONCE_REPLAY` event does not automatically mean a client is attacking: it could also stem from an SDK retrying an old request, a nonce synchronization bug, or duplicate infrastructure delivery. Do not infer an attacker's identity from a single isolated event.

## 4. Event Schema: Sufficient for Diagnostics, Minimal Sensitive Data

An event must have a machine-readable structure for querying, alerting, and correlating across components. Avoid logging free-form strings like:

```text
AUTH FAILED for client=admin key=secret-17 nonce=abc signature=... body=...
```

Replace it with a **fixed schema** containing reviewed fields and allowlisted values.

### 4.1. Recommended Fields

| Field | Example | Source & Security Notes |
| --- | --- | --- |
| `event_type` | `hmac.authentication` | Server-defined constant |
| `event_version` | `1` | Log schema version |
| `outcome` | `SUCCEEDED / REJECTED / ERROR` | Verifier result, not taken from final HTTP status |
| `reason_code` | `VERIFIED / SIGNATURE_INVALID` | Server-side enum/allowlist |
| `timestamp` | Time the server records the event | Server clock, UTC; never replace with client-signed timestamp |
| `request_id` | UUID generated by ingress/app | Created or validated within the trust boundary |
| `trace_id` | Validated, normalized Trace ID | Used for distributed observability; do not blindly trust any `traceparent` |
| `route_id` | `POST /internal/orders` | Declared route template/policy; avoid raw URI |
| `http_method` | `POST` | Normalized method classification; do not log raw path/query |
| `client_ref` | `svc_7d3e` | Assigned only after authentication; should be a pseudonym/opaque reference |
| `tenant_ref` | `tnt_f2b1` | Only when needed and verified; avoid sensitive tenant names |
| `key_family` | `rotating-hmac-v2` | Non-secret metadata from the key registry, not the shared secret |
| `canonicalization_version` | `hmac-v1` | Useful when two clients use different signing versions |
| `duration_ms` | `12` | Measured with a monotonic clock; contains no request content |
| `service` and `instance` | `payments-api`, `pod-...` | For correlation; watch cardinality |
| `http_status` | `401` in rejection event | Only log if status is emitted by that layer itself; do not guess downstream result |

For **REJECTED events**, `client_ref` must be empty/`null` unless an identity has been independently verified. The `X-Hmac-Key-Id` header may point to a candidate key, but does not prove key ownership. If operations teams need to group requests by candidate key, use only a **keyed hash dedicated to telemetry**, with restricted access and retention; do not log the raw key ID from the request and treat it as a principal.

### 4.2. Sample JSON

Example of an **authenticated** HMAC request:

```json
{
  "event_type": "hmac.authentication",
  "event_version": 1,
  "outcome": "SUCCEEDED",
  "reason_code": "VERIFIED",
  "request_id": "req-4e99b3bf",
  "route_id": "POST /internal/orders",
  "http_method": "POST",
  "client_ref": "svc_7d3e",
  "tenant_ref": "tnt_f2b1",
  "canonicalization_version": "hmac-v1",
  "duration_ms": 8,
  "service": "orders-api"
}
```

Example of an **unauthenticated** request:

```json
{
  "event_type": "hmac.authentication",
  "event_version": 1,
  "outcome": "REJECTED",
  "reason_code": "SIGNATURE_INVALID",
  "request_id": "req-22a3e5f0",
  "route_id": "POST /internal/orders",
  "http_method": "POST",
  "client_ref": null,
  "duration_ms": 4,
  "service": "orders-api"
}
```

The IDs above are illustrative only and do not represent real data. Let the collector append the logging system's standard timestamp or include a normalized UTC timestamp in the event schema; all layers must align on timezone and format.

### 4.3. Values That Must Never Be Logged by Default

- **Shared secrets / derived secrets / private keys**, secrets in the key registry, HMAC key material, rotated secret versions.
- **Received signature or expected signature** in raw, base64, or hex form. A signature could be reused within the replay window if other conditions are weakly configured; do not include it in logs.
- **Raw nonces** or lists of used nonces. Nonces are anti-replay metadata; logging them raw risks leaking request correlation/sensitive metadata and causes high cardinality. If tracing is truly needed, use a dedicated event ID or protected fingerprint.
- **Full canonical request**, raw URI/query, full request/response headers, JSON body, uploaded files, or body hashes if the hash can be used to guess the payload.
- `Authorization`, cookies, session identifiers, bearer tokens, API keys, signed URLs, forwarded credentials.
- Exception messages and stack traces containing raw input from the parser/verifier. Internal stack traces should only go to restricted-access channels with verified redaction.
- Personal data, payment details, email/phone numbers, tenant names, or granular permissions unnecessary for operational purposes.

Even if the log pipeline performs "masking," do not log secrets and rely solely on regex to strip them. Redaction at the **point of event creation** using an allowlist schema is far more reliable.

## 5. Trust Boundary: What to Log Before and After Authentication?

### 5.1. Before HMAC Is Verified

`X-Client-Id`, `X-Hmac-Key-Id`, `X-Tenant-Id`, `X-Forwarded-For`, and all fields supplied by an internet client are **untrusted input**. Their presence in a request is not sufficient to establish identity.

Prior to authentication success, an event may record:

- `route_id` determined by a declared matcher, e.g., `POST /internal/orders`.
- `request_id` generated or format-validated by a trusted component.
- `outcome=REJECTED` and a server-side reason code.
- Processing duration, service ID, and a source classification label provided by a trusted gateway if truly required.

Do not place untrusted values into the logger's message template, and do not store arbitrary raw paths/queries or exception messages. An abnormal URI may contain newlines, control characters, or PII; writing it directly into text logs risks **log injection** or accidentally forging log lines.

### 5.2. After HMAC Is Verified

Once the verifier has confirmed the key and passed anti-replay checks, you can log the **opaque client reference** returned by the registry. It must reflect the **authenticated principal**, not a self-asserted field trusted prematurely.

Boundary diagram:

```text
HTTP header X-Hmac-Key-Id  -->  look up candidate key (untrusted)
                                      |
                             verify signature/freshness/nonce
                                      |
                                      v
                          trusted principal from key registry
                                      |
                                      v
                      audit client_ref + Authentication
                                      |
                                      v
                  authorization using server-side authorities
```

If you need to pseudonymize `clientId` to investigate across multiple events, use a **separate HMAC with a key dedicated solely to telemetry/audit** over the canonical identifier from the registry. Never use the request-signing shared secret as the pseudonymization key. Truncate the result to a length sufficient to avoid collisions at your system's scale, accompanied by rotation/retention policies and separate access controls; consider whether users should be permitted to map records back to the original identity.

### 5.3. Source IP and Forwarded Metadata

When a backend sits behind a gateway, `request.getRemoteAddr()` is typically the proxy's address, while `X-Forwarded-For` can contain a chain of IPs appended across hops. Do not treat raw `X-Forwarded-For` as the caller's true IP unless trusted proxies, strip/append behavior, and chain-parsing rules are explicitly defined.

If logging request origin is needed, attach this metadata at the trusted ingress gateway or pass a verified origin label. With HMAC, IP is merely an investigative/rate-limiting signal; **it does not prove identity** and cannot substitute for a signature.

## 6. Spring Security Servlet: Emitting Events Directly in the Custom HMAC Authentication Filter

Some applications use `AuthenticationManager`/`AuthenticationProvider`, which have mechanisms to publish `AuthenticationSuccessEvent` and `AbstractAuthenticationFailureEvent` via `AuthenticationEventPublisher` when properly configured. However, **a custom filter that directly invokes a verifier and populates `SecurityContextHolder` is not guaranteed by default to publish those events**. Therefore, the example below explicitly emits events at the point where the verifier reaches its conclusion.

### 6.1. Defining Outcomes and Safe Fields

Suppose the verifier returns an authenticated `Authentication` containing a principal of the following internal type; `auditClientRef`/`auditTenantRef` are opaque references issued by the registry:

```java
import org.springframework.security.core.Authentication;
import org.springframework.security.core.AuthenticationException;
import jakarta.servlet.http.HttpServletRequest;

record VerifiedHmacPrincipal(
    String clientId,
    String tenantId,
    String auditClientRef,
    String auditTenantRef
) {}

interface HmacRequestVerifier {
    Authentication verify(HttpServletRequest request)
        throws AuthenticationException;
}

enum HmacRejectReason {
    MISSING_CREDENTIALS,
    MALFORMED_CREDENTIALS,
    SIGNATURE_INVALID,
    TIMESTAMP_OUT_OF_WINDOW,
    NONCE_REPLAY,
    KEY_NOT_ACCEPTED,
    CANONICAL_REQUEST_INVALID
}
```

The verifier can throw a dedicated exception carrying a **server-issued reason code**, never concatenating raw request data into the reason:

```java
import org.springframework.security.authentication.BadCredentialsException;

final class HmacRejectedException extends BadCredentialsException {
    private final HmacRejectReason reason;

    HmacRejectedException(HmacRejectReason reason) {
        super("HMAC authentication rejected");
        this.reason = reason;
    }

    HmacRejectReason reason() {
        return reason;
    }
}
```

Other `AuthenticationException` instances can be mapped to a generic `AUTHENTICATION_REJECTED` when a specific reason cannot be assigned. Infrastructure errors should not be converted into `BadCredentialsException` by the verifier; report technical failures separately and **fail closed**.

### 6.2. Structured Logging with SLF4J 2.x

SLF4J 2.x supports key/value event fields via `atInfo()`, `atWarn()`, and `addKeyValue()`. For these fields to actually serialize as JSON, the logging backend/encoder must be configured accordingly; not every default layout outputs key/value fields as JSON.

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.AuthenticationException;
import java.util.concurrent.TimeUnit;

final class HmacAuthenticationAudit {
    private static final Logger LOG =
        LoggerFactory.getLogger(HmacAuthenticationAudit.class);

    // A route_id from policy config, never the raw request URI.
    private static final String ROUTE_ID = "POST /internal/orders";

    void succeeded(
        String requestId,
        Authentication authentication,
        long startedAtNanos
    ) {
        String clientRef = "unattributed";
        String tenantRef = "unattributed";

        if (authentication.getPrincipal() instanceof VerifiedHmacPrincipal p) {
            clientRef = p.auditClientRef();
            tenantRef = p.auditTenantRef();
        }

        LOG.atInfo()
            .addKeyValue("event_type", "hmac.authentication")
            .addKeyValue("event_version", 1)
            .addKeyValue("outcome", "SUCCEEDED")
            .addKeyValue("reason_code", "VERIFIED")
            .addKeyValue("request_id", requestId)
            .addKeyValue("route_id", ROUTE_ID)
            .addKeyValue("client_ref", clientRef)
            .addKeyValue("tenant_ref", tenantRef)
            .addKeyValue("duration_ms", elapsedMs(startedAtNanos))
            .log("HMAC authentication completed");
    }

    void rejected(
        String requestId,
        AuthenticationException exception,
        long startedAtNanos
    ) {
        String reason = exception instanceof HmacRejectedException hmac
            ? hmac.reason().name()
            : "AUTHENTICATION_REJECTED";

        LOG.atWarn()
            .addKeyValue("event_type", "hmac.authentication")
            .addKeyValue("event_version", 1)
            .addKeyValue("outcome", "REJECTED")
            .addKeyValue("reason_code", reason)
            .addKeyValue("request_id", requestId)
            .addKeyValue("route_id", ROUTE_ID)
            .addKeyValue("duration_ms", elapsedMs(startedAtNanos))
            .log("HMAC authentication completed");
    }

    void internalError(String requestId, long startedAtNanos) {
        LOG.atError()
            .addKeyValue("event_type", "hmac.authentication")
            .addKeyValue("event_version", 1)
            .addKeyValue("outcome", "ERROR")
            .addKeyValue("reason_code", "AUTHENTICATOR_INTERNAL_ERROR")
            .addKeyValue("request_id", requestId)
            .addKeyValue("route_id", ROUTE_ID)
            .addKeyValue("duration_ms", elapsedMs(startedAtNanos))
            .log("HMAC authentication could not complete");
    }

    private static long elapsedMs(long startedAtNanos) {
        return TimeUnit.NANOSECONDS.toMillis(
            System.nanoTime() - startedAtNanos
        );
    }
}
```

Here, `client_ref` and `tenant_ref` are taken solely from `VerifiedHmacPrincipal` created by the verifier **after authentication**. If the system lacks a suitable opaque reference, replace them via a pseudonymization service with an explicit policy or omit those fields; never fall back to `request.getHeader("X-Client-Id")`.

### 6.3. Filter Emitting Exactly One Event per Authentication Attempt

Example of an HMAC-signed internal endpoint using a custom Servlet filter:

```java
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.util.UUID;
import org.springframework.security.authentication.BadCredentialsException;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.AuthenticationException;
import org.springframework.security.core.context.SecurityContext;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.web.AuthenticationEntryPoint;
import org.springframework.web.filter.OncePerRequestFilter;

public final class HmacAuditedAuthenticationFilter
    extends OncePerRequestFilter {

    public static final String REQUEST_ID_ATTR =
        HmacAuditedAuthenticationFilter.class.getName() + ".requestId";

    private final HmacRequestVerifier verifier;
    private final AuthenticationEntryPoint entryPoint;
    private final HmacAuthenticationAudit audit;

    public HmacAuditedAuthenticationFilter(
        HmacRequestVerifier verifier,
        AuthenticationEntryPoint entryPoint,
        HmacAuthenticationAudit audit
    ) {
        this.verifier = verifier;
        this.entryPoint = entryPoint;
        this.audit = audit;
    }

    @Override
    protected void doFilterInternal(
        HttpServletRequest request,
        HttpServletResponse response,
        FilterChain chain
    ) throws IOException, ServletException {
        String requestId = UUID.randomUUID().toString();
        // Internal attribute; do not trust request-id header from the internet.
        request.setAttribute(REQUEST_ID_ATTR, requestId);
        response.setHeader("X-Request-Id", requestId);
        long started = System.nanoTime();

        Authentication authentication;
        try {
            authentication = verifier.verify(request);
            if (authentication == null ||
                !authentication.isAuthenticated()) {
                throw new BadCredentialsException(
                    "HMAC authentication required"
                );
            }
        } catch (AuthenticationException rejected) {
            SecurityContextHolder.clearContext();
            audit.rejected(requestId, rejected, started);
            entryPoint.commence(request, response, rejected);
            return;
        } catch (RuntimeException unexpected) {
            SecurityContextHolder.clearContext();
            audit.internalError(requestId, started);
            throw unexpected; // Let error handling return 5xx; do not proceed.
        }

        SecurityContext context =
            SecurityContextHolder.createEmptyContext();
        context.setAuthentication(authentication);
        SecurityContextHolder.setContext(context);

        try {
            audit.succeeded(requestId, authentication, started);
            chain.doFilter(request, response);
        } finally {
            SecurityContextHolder.clearContext();
        }
    }
}
```

Key takeaways:

1. The filter logs **SUCCEEDED only after the verifier concludes all HMAC/freshness/nonce checks are valid**. If the verifier has not safely recorded the nonce, it must not return an authenticated `Authentication`.
2. Only an `AuthenticationException` from the **verifier block** is logged as a rejection. `chain.doFilter(...)` sits **outside** that `try/catch`; therefore, an error from a controller or authorization is never mistakenly logged as an HMAC rejection.
3. When the verifier throws an unexpected technical error, the filter records an **ERROR** event and halts via exception, neither accepting the request nor pretending the signature was invalid.
4. Each authentication execution by the filter produces one event with a server-generated `requestId`. The example does not treat client-supplied raw `X-Request-Id`/`traceparent` as trusted data.
5. `SecurityContext` is populated before authorization and cleared when downstream finishes. The authn success event is independent of authorization or business outcomes.
6. The example assumes the filter runs inside **a dedicated `SecurityFilterChain` for signed endpoints**. Filter registration and dispatcher types must be configured and tested so it does not run twice or duplicate logs during `ERROR`/`ASYNC` redispatches.

**Limitation:** The example uses the raw `HttpServletRequest` to illustrate logging. If the verifier must read the body to compute a digest, use a bounded wrapper and pass a replayable request to the controller before `chain.doFilter(...)`; `ContentCachingRequestWrapper` alone does not guarantee the stream can be replayed after the verifier consumes it.

### 6.4. Wiring into the Spring Security Chain

A concise configuration:

```java
http
    .securityMatcher(hmacRequestMatcher)
    .sessionManagement(session -> session
        .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
    .csrf(AbstractHttpConfigurer::disable)
    .authorizeHttpRequests(auth -> auth
        .requestMatchers(createOrderMatcher)
            .hasAuthority("ORDER_CREATE")
        .anyRequest().denyAll()
    )
    .addFilterBefore(
        new HmacAuditedAuthenticationFilter(verifier, entryPoint, audit),
        UsernamePasswordAuthenticationFilter.class
    );
```

`hmacRequestMatcher` and `createOrderMatcher` are application-defined `RequestMatcher`s that identify endpoints by **method/path**, not by signature headers. If the filter serves only a single route, `ROUTE_ID` in the audit sample can be fixed; when the filter serves multiple routes, derive the **route ID from the matched policy**, never concatenating client-controlled path/query values directly.

`csrf.disable()` is only appropriate for stateless machine-to-machine APIs that do not use cookies/sessions for authentication. Do not simultaneously register the same filter as a `@Component` servlet filter and inside `SecurityFilterChain`, as it may execute twice or on unintended endpoints.

Note: if authentication goes through `AuthenticationManager` and `AuthenticationEventPublisher`, you can reuse Spring Security's event infrastructure. You must choose **one authoritative event emission point** so you do not log both custom events and framework events in parallel for the same decision without a clear distinction.

## 7. 403 Must Be a Separate Authorization Event

A client with a valid key and valid HMAC that lacks `ORDER_CREATE` typically receives **403 Forbidden**. Do not alter the previously emitted event into an authn failure. Log an additional authorization denial event:

```java
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.web.access.AccessDeniedHandler;

AccessDeniedHandler deniedHandler = (request, response, error) -> {
    Authentication authentication =
        SecurityContextHolder.getContext().getAuthentication();

    Object ref = request.getAttribute(
        HmacAuditedAuthenticationFilter.REQUEST_ID_ATTR
    );
    String requestId = ref instanceof String ? (String) ref : "unavailable";

    // audit.authzDenied uses the same requestId, outcome=DENIED,
    // and server-controlled route template/permission code.
    // client_ref is taken only from the verified principal.
    audit.authzDenied(requestId, authentication, "INSUFFICIENT_AUTHORITY");

    response.sendError(HttpServletResponse.SC_FORBIDDEN);
};
```

The snippet above illustrates an **integration point** and assumes `audit` exposes an `authzDenied(...)` method implemented by the application following the same schema. With `ExceptionTranslationFilter`, a rejected anonymous request can be routed to `AuthenticationEntryPoint` rather than `AccessDeniedHandler`; thus, relying solely on external HTTP 403/401 codes is insufficient to infer which internal event occurred.

If controllers/services use method security or tenant-level policies, those can also emit denials; design a dedicated audit channel so the same denial is not logged repeatedly as it bubbles across layers. Do not include the full list of authorities in responses or routine logs. You can log a **fixed policy ID** or internal reason code `TENANT_ACCESS_DENIED` while hiding resource details.

A request with a valid signature but malformed JSON can log **HMAC_AUTHN_SUCCEEDED** and end with **400 Bad Request** during MVC binding; there is neither an authn rejection nor an authz denial if permissions are sufficient. Similarly, an HTTP 403 from a **WAF/gateway** in front of the backend generates no backend authn event: inspect the corresponding edge logs.

## 8. WebFlux: Logging Inside a Reactive Pipeline Without Manual Subscription

Spring WebFlux does not use `HttpServletRequest` or a `ThreadLocal`-based `SecurityContextHolder` as its primary context source. The authenticated principal propagates via the Reactor Context using `ReactiveSecurityContextHolder`, while authentication filters reside in `SecurityWebFilterChain`.

Concise example of **when to log**:

```java
Mono<Authentication> verified = reactiveVerifier.authenticate(exchange)
    .switchIfEmpty(Mono.error(new BadCredentialsException(
        "HMAC authentication required"
    )))
    .flatMap(auth -> auth.isAuthenticated()
        ? Mono.just(auth)
        : Mono.error(new BadCredentialsException("Not authenticated")))
    .doOnNext(auth ->
        audit.succeeded(requestId, auth, startedAtNanos))
    .doOnError(AuthenticationException.class, error ->
        audit.rejected(requestId, error, startedAtNanos))
    .onErrorResume(AuthenticationException.class, error ->
        unauthorized(exchange).then(Mono.empty())
    );

return verified.flatMap(auth ->
    chain.filter(exchange).contextWrite(
        ReactiveSecurityContextHolder.withAuthentication(auth)
    )
);
```

This is an excerpt from a reactive `WebFilter`, assuming variables and the `unauthorized(...)` helper are configured separately. **Important:** `doOnNext` and `doOnError` are attached to the **verifier** publisher, before calling `chain.filter(...)`; if you catch all downstream errors, an `AuthenticationException` from a handler could be mislogged as an HMAC failure.

Do not call `subscribe()` manually inside the filter to write audit logs, and never call `block()` on the Netty event loop. If events are sent to a queue/log service via a reactive API, clearly decide which pipeline the event belongs to, how backpressure and timeouts are handled, and what happens if log emission fails. For HMAC-signed bodies, manage `DataBuffer` lifecycles properly and decorate the request for downstream; do not read the body and leave the handler subscribing to an already-consumed body stream.

If using Spring Security's built-in `AuthenticationWebFilter`, `ReactiveAuthenticationManager`, and success/failure handlers, you can log events in those handlers or a controlled adapter, ensuring **only one authentication conclusion** is emitted per execution. For retried/cancelled streams, beware of side effects: `doOnNext` can execute again if upstream is **resubscribed**. Attach an `event_id`/deduplication policy if the architecture involves retries or at-least-once delivery.

## 9. Correlation Across Client, Gateway, Backend, and Audit Store

### 9.1. Distinguishing Four Identifiers

| Identifier | Scope/Origin | Can It Be Trusted Directly? |
| --- | --- | --- |
| **Client ID** | Declared via key ID and verified by the HMAC registry | Trust **only after** verifier success |
| **HMAC nonce** | Client-generated for replay protection | Do not use as request ID in logs; never log raw by default |
| **Request ID** | Generated by gateway or backend to track an HTTP request | Trust if generated/validated at a trust boundary |
| **Trace ID** | Tracing/distributed context, may originate from client | Can follow across hops; must be validated/bounded and treated as untrusted until boundary |

An anti-replay nonce is usually completely distinct from an idempotency key and a request ID. Logging raw nonces increases cardinality and risks metadata reuse. To correlate multiple retried requests, rely on the `NONCE_REPLAY` reason code, internal event IDs, and controlled policy linkage.

### 9.2. Across Reverse Proxies and Gateways

For example, a request might traverse:

```text
Client -> API Gateway -> Ingress -> Spring Security HMAC filter -> Service
```

A gateway can alter `Host`, URI prefixes, header order/casing, or the body. A `SIGNATURE_INVALID` spike after deploying a new ingress may result from inconsistent canonicalization rather than a client using the wrong secret.

When investigating, cross-reference:

1. Trusted Request ID/Trace ID at each hop.
2. Route template before/after rewrite and **canonicalization version**, logging only sanitized metadata.
3. Preservation status of **signed headers** per policy, without dumping raw headers.
4. Key rotation changes, clock sync, nonce store, and infrastructure errors.
5. Origin of 401/403: gateway, Spring Security filter, authorization, or service.

If a "verified client" header is passed by the gateway to the backend, the gateway must strip any value set by an internet client and generate it only after verification; the connection to the backend must lie inside a trust boundary. The backend must not treat that header value as an `Authentication` without a gateway → backend authentication design.

### 9.3. Correlation IDs and Log Injection

A Request ID or `traceparent` can be deliberately set by a client to a long string containing control characters or PII. At ingress, generate a fresh ID or validate format/length against policy, then pass sanitized information downstream to the backend. The log schema uses normalized values; never concatenate raw headers into a free-form log line.

When using SLF4J MDC, set and **clear** values in a `finally` block at the processing boundary. In WebFlux, ThreadLocal-based MDC does not automatically propagate across thread hops; use the appropriate Reactor Context/tracing bridge. Never store a client principal or request header in a mutable field on a singleton filter.

## 10. Operating the Logging System as a Security Asset

### 10.1. Retention, Access Control, and Integrity

Authentication logs are valuable for investigations but can reveal API structure, client activity windows, and security posture. You should:

- Log only fields required for operational/audit goals; enforce explicit retention schedules per system requirements.
- Segregate permissions for reading, exporting, and searching logs; separate general operations privileges from security investigation privileges.
- Encrypt transport from app → collector, enforce access-controlled storage, and restrict log modification/deletion.
- Enable detection of tampered or lost logs via appropriate mechanisms, such as platform audit trails and immutable storage where required.
- Keep secrets and PII out of the log pipeline from the start; never rely on post-hoc deletion policies to remediate an exposure that already happened.
- Record event versions/schemas so field changes do not break alerts and dashboards.

For systems with strict durable audit requirements, a text `atInfo()` logger is insufficient to guarantee **delivery or durability**. Design a dedicated queue/transactional outbox/audit sink, acknowledgment mechanisms, and a policy for when the audit sink is unavailable. The choice to **fail closed or proceed** must follow business and regulatory requirements; do not blindly make synchronous audit logging a blocking dependency for every request.

### 10.2. Avoiding Logging-Induced DoS

An attacker can send thousands of invalid HMAC requests to trigger a log storm. Never generate a long stack trace or raw payload for every signature mismatch. Instead, use:

- **Counters** by fixed outcome/reason/route.
- Appropriate rate limiting/ingestion tuning and backpressure.
- Aggregation or sampling of high-volume repetitive events where policy permits, while preserving critical security signals.
- Alerts on rates of change and distributions over time windows, avoiding alerting on every single 401.
- Monitoring of log pipeline health and event drop rates.

Never use `keyId`, nonce, raw URI, user input, or request ID as an unbounded-cardinality **metric label**. Dashboards can group by controlled `service`, `route_id`, `outcome`, `reason_code`, and canonicalization version.

### 10.3. Appropriate Metrics

| Metric | Purpose | Labels to Bound |
| --- | --- | --- |
| `hmac_authn_total{outcome,reason_code,route_id}` | Track authentication successes/failures/errors | Allowlisted reason code and route |
| `hmac_authn_duration_seconds` | Track latency of key lookup, signature, and nonce checks | Route and outcome |
| `hmac_nonce_replay_total` | Detect replay attempts or faulty SDK retries | Service/route |
| `hmac_key_rotation_rejection_total` | Identify errors during key transitions | Non-sensitive key family/version |
| `authz_denied_total{policy_id,route_id}` | Track insufficient permissions after HMAC success | Fixed policy ID |
| `audit_sink_delivery_errors_total` | Detect dropped events in the audit system | Destination class, never raw messages |

To compute 401/403 rates, use **HTTP access metrics** or access logs with actual status codes; do not infer 403 solely from `HMAC_AUTHN_SUCCEEDED`. A success event can lead to 201, 400, 403, or 500.

## 11. Testing Authentication Event Logging

### 11.1. Expected Outcome and Event Matrix

| Request/Scenario | HMAC Verdict | Authentication Event | Additional Event / Typical HTTP |
| --- | --- | --- | --- |
| Valid signature, active key, valid timestamp/nonce, sufficient permission | PASS | `SUCCEEDED / VERIFIED` | Business 2xx |
| Valid signature, client lacks `ORDER_CREATE` | PASS | `SUCCEEDED / VERIFIED` | `AUTHZ_DENIED`; 403 |
| Valid signature, invalid JSON body | PASS | `SUCCEEDED / VERIFIED` | MVC validation 400 if authorized |
| Missing `X-Hmac-Signature` | REJECT | `REJECTED / MISSING_CREDENTIALS` | 401 |
| Signature differs from expected digest | REJECT | `REJECTED / SIGNATURE_INVALID` | 401 |
| Timestamp outside window | REJECT | `REJECTED / TIMESTAMP_OUT_OF_WINDOW` | 401 |
| Nonce already used | REJECT | `REJECTED / NONCE_REPLAY` | 401 |
| Key revoked, outside rotation window | REJECT | `REJECTED / KEY_NOT_ACCEPTED` | 401 |
| Signed header has multiple values contrary to contract | REJECT | `REJECTED / MALFORMED_CREDENTIALS` | 401/400 per policy |
| Key registry timeout | ERROR | `ERROR / KEY_STORE_UNAVAILABLE` | 5xx per policy, fail closed |
| Nonce store down | ERROR | `ERROR / NONCE_STORE_UNAVAILABLE` | 5xx per policy, fail closed |
| Gateway/WAF rejects request before app | Did not run | **No backend authn event** | Gateway event; status per policy |
| HTTP request method/path outside HMAC chain | Did not run | No HMAC event from that filter | Fallback policy |
| Same request hits multiple instances due to retry | Evaluated per request | Separate event per verification attempt | Replay prevented by shared nonce store |
| ERROR/ASYNC redispatch | Per dispatcher policy | Do not inadvertently duplicate authn conclusion | Separate event only if an intentional re-verification occurs |

### 11.2. Testing That Logs Contain No Secrets

Asserting HTTP status codes alone is not enough. In unit/integration tests, supply synthetic data containing sensitive sentinels:

```text
SECRET_SENTINEL_DO_NOT_LOG
SIGNATURE_SENTINEL_DO_NOT_LOG
NONCE_SENTINEL_DO_NOT_LOG
RAW_BODY_SENTINEL_DO_NOT_LOG
```

Inject sentinels into signing secrets, signatures/headers, or bodies as appropriate for test fixtures. Capture structured events from a test appender/sink and assert:

- No field or message contains any sentinel, raw signature, secret, nonce, or raw body.
- `outcome` and `reason_code` are contract values, not exception messages.
- Rejected events do not assign `client_ref` from an unverified header.
- Success events take opaque `client_ref` from the trusted principal, never from `X-Client-Id`.
- When HMAC succeeds but authorization fails, there is **one success authn event** and **one denial event** (if policy emits denials), and no authn rejected event.
- Under concurrent requests from multiple clients, events do not mix up request IDs/principals; MDC does not leak across reused threads.

Example assertion at a conceptual level:

```java
String capturedEvents = testAuditSink.serializedEvents();

assertThat(capturedEvents)
    .doesNotContain("SECRET_SENTINEL_DO_NOT_LOG")
    .doesNotContain("SIGNATURE_SENTINEL_DO_NOT_LOG")
    .doesNotContain("NONCE_SENTINEL_DO_NOT_LOG")
    .doesNotContain("RAW_BODY_SENTINEL_DO_NOT_LOG");

assertThat(testAuditSink.eventsFor(requestId))
    .extracting(AuditEvent::outcome)
    .containsExactly("SUCCEEDED");
```

This is pseudocode in a test class with project-defined `testAuditSink`/`AuditEvent`, not a built-in Spring Security API. Always assert against the **final JSON encoder output** to catch formatters or loggers that accidentally print extra exceptions or sensitive MDC fields outside the checked attributes.

### 11.3. End-to-End Testing Through the Filter Chain and Gateway

Test at least the following paths:

1. The Spring Security filter is invoked exactly once for HMAC routes; no duplicate servlet container registration exists.
2. `MockMvc` or `WebTestClient` runs against the real security chain using requests signed by fixtures with a test secret; `@WithMockUser` does not prove HMAC verification works.
3. Valid/invalid signatures, timestamp/nonce failures, and key rotation emit the exact expected events and reasons.
4. Valid HMAC with missing authority returns 403 and **still emits an authn success event**.
5. A controller throwing an exception after authn success does not emit an additional authn rejection.
6. Async/error dispatches do not duplicate events within the same logical request outside defined policy.
7. Gateway URI/Host rewrites, header merging, or body modifications yield events accurately reflecting the verifier's conclusion and clarifying which logs emit at edge vs. backend.
8. Trace/request IDs propagate consistently with valid length/format; spoofed forwarded/client headers never become `client_ref`.
9. When the audit sink is disrupted, the system behaves per policy: tracks errors/drops, fails closed, or degrades gracefully without swallowing security errors.

### 11.4. Checking for Information Leaks via Exceptions

Some libraries include headers or request targets in exception messages. Deliberately test bodies, URIs, and headers containing control characters, overly long strings, or sentinels; verify logs contain no forged newlines, sensitive data, or invalid log fields. For malformed requests, the gateway/container may block them before the application runs, so verify telemetry at the exact hop where the rejection occurs.

## 12. Practical Implementation Workflow

1. **Define the HMAC contract:** method, canonical URI/query, signed headers, body digest, key ID, timestamp, nonce, and version. Emit an authn event only when the verifier reaches a clear conclusion.
2. **Create outcome/reason code enums:** distinguish `SUCCEEDED`, `REJECTED`, and `ERROR`; never map infrastructure failures to invalid signature.
3. **Design an allowlisted event schema:** route template, server timestamp, controlled correlation ID, reason code, latency; attach opaque principal only after authn success.
4. **Redact at the source:** exclude secrets, signatures, raw nonces, canonical requests, full headers/bodies, and uncontrolled exception messages.
5. **Log at the exact point in the filter or authentication manager:** emit when the verifier concludes, prior to authorization; ensure no duplicate logs from filter registration/dispatch or multiple event publishers.
6. **Log authorization denials separately:** keep 401, 403, and business outcomes semantically consistent; avoid guessing authn from the final HTTP status.
7. **Correlate proxy/backend:** enforce trust boundaries for `Forwarded`, request IDs, trace IDs, and gateway-verified headers; distinguish edge errors from backend HMAC failures.
8. **Test events and privacy:** sign requests with fake/test vectors, exercise signature/replay/rotation errors, 403s, exceptions, async flows, and verify sentinels do not escape the encoder.
9. **Operate the audit system:** enforce retention, access controls, integrity, counters, alerting, backpressure, bounded metric cardinality, and a failure policy for log sink outages.

**Key Takeaway:** An **authentication event** must record the **HMAC verification conclusion** and attach an identity only after the server has verified the key, signature, timestamp, and nonce. **403 Forbidden** is a separate authorization conclusion; the final HTTP response does not redefine authn success or failure. Structured logging with controlled fields, protecting shared secrets/signatures/bodies, and correlating requests across gateways with trusted identifiers make incident investigation effective without turning the logging system into a security vulnerability.
