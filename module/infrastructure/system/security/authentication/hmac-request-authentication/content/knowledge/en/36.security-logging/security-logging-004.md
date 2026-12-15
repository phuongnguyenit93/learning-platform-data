# Logging Request IDs in HTTP HMAC Authentication: Tracing Requests Without Losing Trust Boundaries

> **Chapter:** Security logging  
> **Lesson:** Log request ID  
> **Module:** `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION`  
> **Scope:** HTTP request authentication via HMAC with shared secrets, canonical requests signing method/URI/headers/body, signature verification, timestamp/nonce anti-replay, key rotation, gateways/proxies, and separating authentication from authorization.

A **Request ID** is a correlation identifier that locates all records associated with **a single request attempt passing through the system**. In HTTP HMAC, it is especially critical when a request may be rejected **before a trusted principal exists**, when a single request traverses gateways and multiple services, or when investigating replay/credential rotation while **prohibiting logging secrets, signatures, or sensitive bodies**.

This lesson uses **Java 17+, Spring Boot 3.x, Spring MVC/Servlet, and Spring Security 6.x**. Extended sections cover gateways and WebFlux. This is a **guide to request-ID logging**, not a full replacement for an HMAC verifier. Code samples implement correlation logging only and assume a dedicated HMAC filter/provider handles verification per the signing contract. APIs may vary across Spring versions: use a compatible dependency BOM and verify your actual project configuration.

## 1. Why Does an HMAC API Need a Request ID?

Consider a payment request:

```http
POST /api/hmac/v1/tenants/merchant-a/payments HTTP/1.1
Host: api.example.test
Content-Type: application/json
Idempotency-Key: payment-order-42
X-Key-Id: merchant-a-k2
X-Timestamp: 1767225600
X-Nonce: 87a3d56ea72d40af89f5b68cb3e831d4
X-Signature: v1=<BASE64URL_HMAC_TAG>

{"amount":100000,"currency":"VND"}
```

If the server responds:

```http
HTTP/1.1 401 Unauthorized
Content-Type: application/json
Cache-Control: no-store
X-Request-ID: 39a8c4ea-7b74-4f7f-9aa1-71ff7e85937d

{"error":"unauthenticated"}
```

The client can quote `X-Request-ID` in a support ticket instead of sending a full signature, secret, or complete payment payload. Operators locate events across the gateway, HMAC verifier, and backend using **the same ID** to determine whether the request:

- Entered which gateway, matched which route, and underwent any proxy rewrites?
- Passed signature verification or was rejected due to malformed input, unknown key, stale timestamp, or replay?
- Authenticated successfully yet lacked authority, tenant, or resource permissions?
- Reached a business/idempotency transaction or not?
- Triggered which upstream requests and HTTP responses?
- Involved retries, network timeouts, key rotation, or multi-region errors?

**Without a request ID:** Operators must search by approximate timestamp, IP, key ID, or even ask customers to resend secrets/signatures—hard to correlate and hazardous for data exposure.

**With a request ID:** We get a **log join point**, yet **never proof of authentication or authorization**. A UUID-looking string does not prove a request came from a legitimate client.

### Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **request ID**, **trace ID/span ID**, **HMAC nonce**, **Idempotency-Key**, **credential ID**, **key ID**, **tenant ID**, and **business operation ID**.
2. Establish a request-ID generation policy at **trusted ingress**, preventing callers from imposing raw `X-Request-ID` values onto server logs.
3. Log the request ID **before authentication** so 400/401/413/503 errors all carry a lookup ID.
4. Use a Servlet filter and `MDC` to attach request IDs to structured logs while cleaning up upon thread reuse.
5. Record authn/authz/replay outcomes without logging shared secrets, expected HMACs, raw signatures, sensitive bodies, or spoofed principals.
6. Propagate request IDs between gateway and backend over a **trusted channel**, without treating them as identity assertions.
7. Design relationships among request ID ↔ retry attempts ↔ idempotent business outcomes ↔ distributed tracing.
8. Identify log injection, cardinality explosions, ID collisions, privacy leaks, missing/duplicate fields, and metadata spoofing.
9. Test `MockMvc`, reverse proxies, error dispatches, async/ThreadLocal cleanup, and multi-instance behavior.
10. Build a logging checklist, retention/access controls, and an incident playbook for HMAC APIs.

## 2. Semantics: Many IDs That Must Not Be Collapsed Into One

| Value | Unit Identified | Who Should Create It? | Lifetime / Usage | Replaces HMAC Authentication? |
| --- | --- | --- | --- | --- |
| **Request ID** | One observed HTTP ingress request/attempt. | Gateway/server at trusted ingress. | Joins gateway/auth/backend logs; returned to client for support. | **No**. |
| **Trace ID** | Entire distributed trace, possibly spanning multiple HTTP calls. | Tracing instrumentation; may accept remote parent per policy. | Links spans per W3C Trace Context; sampling differs from request logs. | No. |
| **Span ID** | A single operation within a trace. | Tracer. | Locates individual HTTP/gRPC/DB operations. | No. |
| **HMAC nonce** | One signing attempt within a credential's namespace. | Signing client; covered by HMAC. | Atomic single-use + TTL matching freshness window. | No; an anti-replay component. |
| **Idempotency-Key** | One business intent across multiple HTTP attempts. | Client per business workflow; **signed**. | Durable reservation; returns prior result on valid retries. | No. |
| **`X-Key-Id`** | Selector to look up an HMAC credential. | Sent by client; mapping checked by registry. | Rotatable; not an authority. | No; header itself is untrusted. |
| **Credential ID** | Immutable identifier of a credential in the registry. | Server control plane. | Nonce namespace, audit, revoke/rotate. | Trusted only after registry + HMAC checks. |
| **Principal ID** | Verified identity of a service/client. | Server credential registry. | Authorization, audit, quotas; never inferred from raw headers. | Is the **result** of authentication. |
| **Tenant ID** | Target or verified tenant. | Caller may specify target; registry/policy proves grant. | Resource isolation and authorization. | No. |
| **Operation/payment ID** | An accepted/committed business transaction. | Backend business layer. | Reconciliation, PSP/outbox, durable audit. | No. |
| **Gateway assertion ID (JWT `jti`)** | An internal assertion issued by the gateway. | Gateway issuer. | Token replay/binding per policy. | Not synonymous with request ID. |

**Retry after response timeout example:**

```text
Attempt #1:
  request_id     = req-1 (generated by gateway)
  key_id         = merchant-a-k1
  nonce          = N1
  idempotency_key= payment-order-42
  operation_id   = payment-2026-42 (created in business layer)
  outcome        = COMMITTED but response lost

Attempt #2:
  request_id     = req-2 (NEW, because it is a new HTTP ingress attempt)
  key_id         = merchant-a-k2 (after rotation)
  nonce          = N2 (NEW)
  idempotency_key= payment-order-42 (KEPT)
  operation_id   = payment-2026-42 (RETURNS PRIOR OUTCOME)
  outcome        = IDEMPOTENT_REPLAY
```

**Never reuse request ID as a nonce**: a server-generated request ID created **after** the client signs is normally absent from the HMAC, whereas a nonce must be client-signed and single-use for replay protection. Never use request ID as `Idempotency-Key` because every network retry receives a new ID and would cause duplicate side effects.

**Never use trace ID as a credential ID**: trace context is observability metadata that a remote client may control or influence per propagation policy; it never authenticates a caller.

## 3. Threat Model When Receiving Request IDs from the Internet

A request ID looks harmless, yet if logs or proxies trust it unconditionally, an attacker can exploit it for:

1. **Log injection:** Sending `X-Request-ID: ok\nSECURITY_EVENT user=admin decision=allow` to forge log lines.
2. **Correlation spoofing:** Sending a known request ID from someone else's ticket to mix two different tenants' requests in a single log query.
3. **High-cardinality abuse:** Sending megabyte-long strings or millions of unique IDs to blow up log storage and metric labels.
4. **Truncation collision:** Sending many IDs sharing a prefix so a system truncating to 32 characters treats them as identical.
5. **Header parser differentials:** Sending two `X-Request-ID` headers where the proxy picks the first and the backend picks the last.
6. **Unicode tricks:** Sending Unicode control/homoglyph/RTL characters that mislead dashboards, terminals, or alerts.
7. **Fake upstream trust:** Sending self-asserted `X-Verified-Principal`, `traceparent`, or `X-Forwarded-For` to skew log queries and identity.
8. **Privacy tracking:** Reusing a static ID across calls or embedding emails/order/tenant IDs as correlation tokens for unauthorized cross-linking.
9. **ID-based authorization:** Exploiting applications that grant read access to records/payments merely for knowing a request ID.
10. **Audit tampering:** Deleting or altering timelines if logs lack write/retention protections against attackers or insiders.

**Principle:** Request ID is **observability metadata**, never a shared secret, bearer token, replay nonce, resource authorization proof, or value that the client is allowed to dictate.

### 3.1. Log Injection Example

**Unsafe:**

```java
log.info("requestId=" + request.getHeader("X-Request-ID")
        + " HMAC rejected");
```

An attacker can inject newlines/control text into headers if an HTTP parser layer fails to reject them, or feed characters with special meaning to a log sink. Even if a logging framework escapes certain characters, never assume every exporter or SIEM behaves identically.

**Safer:** The gateway generates its own ID via CSPRNG/UUIDv4; place only the **server-generated ID** into MDC/logs, and use structured fields with an allowlist. If preserving client correlation is needed, validate length/grammar, label it `untrusted_client_correlation_id`, **never replace the server ID**, and never allow it to control the log template.

### 3.2. Where to Place the Trust Boundary

```mermaid
flowchart TD
    A["Internet client<br/>Possibly spoofed X-Request-ID"] --> B["Trusted ingress / gateway"]
    B --> C["Strip incoming internal identity and request-id headers"]
    C --> D["Mint new server request ID"]
    D --> E["Set response X-Request-ID; attach to request context"]
    E --> F["HMAC validation: keyId / signature / timestamp / nonce"]
    F -->|Reject| G["Security log with server request ID<br/>generic 4xx/503 response"]
    F -->|Accept| H["Verified principal / tenant / grants"]
    H --> I["Issue trusted internal assertion<br/>carry request ID with provenance"]
    I --> J["Backend verifies assertion and resource authorization"]
    J --> K["Business/idempotency log joined by request ID"]
```

At a **public gateway**, mint a fresh request ID **for every inbound request attempt**. On a **backend reachable only via a trusted gateway**, you may continue using the gateway-issued ID **once provenance is verified**, while creating separate local span/backend invocation IDs as needed.

### 3.3. Should Client-Sent `X-Request-ID` Be Accepted?

There are three explicit policies:

| Policy | Description | Recommendation |
| --- | --- | --- |
| **Server-owned (default)** | Ignore/strip inbound `X-Request-ID`, mint a random UUIDv4; return the new ID to the caller. | **Simple and safe** for public HMAC APIs. |
| **Dual identifiers** | Mint a server ID and preserve a validated client correlation ID in a **separate field** labeled untrusted. | Useful for B2B support when clearly justified. |
| **Trusted upstream ID** | Keep only IDs from an **authenticated gateway/load balancer** stripped/overwritten at external ingress. | Sound between internal components; never for raw Internet input. |

If the client wants an ID covered by the HMAC signature, the client must create it **before signing**, include it in the signed headers list, and sign the exact bytes. If the gateway mints an ID **after** client signing, never retroactively add that ID to signing input and demand the client sign a field that did not exist. These are **two distinct contracts** and must not be mixed.

## 4. Request-ID Contract for an HMAC System

A simple, testable contract:

```yaml
requestId:
  source: trusted_ingress
  generation: UUIDv4
  format: lowercase-hyphenated-uuid-v4
  length: 36
  header: X-Request-ID
  servletAttribute: security.request_id
  logField: request_id
  clientSuppliedXRequestId: ignored_and_replaced
  response: always_set_when_response_reaches_this_filter
  perNetworkAttempt: fresh
  linkedToSignedNonce: false
  linkedToIdempotencyKey: only_in_audited_business_events
  secretOrIdentityProof: false
```

**UUIDv4 example:**

```text
39a8c4ea-7b74-4f7f-9aa1-71ff7e85937d
```

Java's `UUID.randomUUID()` generates a version-4 UUID backed by strong randomness suitable for identifiers. With 122 random bits in UUIDv4, collision probability is negligible given a sound implementation; **uniqueness is probabilistic, not a database constraint**. If absolute uniqueness is required in an audit store, enforce unique constraints/handling. Never build predictable/colliding IDs from `System.currentTimeMillis()` concatenated with IP/key ID or per-process counters.

### 4.1. When Should the Request ID Be Created?

As early as possible at trusted ingress, **before**:

- Looking up the HMAC credential/key ID.
- Decoding the signature or checking the canonical request.
- Checking timestamp/nonce.
- Parsing the body into a business DTO.
- Running authorization or business side effects.

This ensures 400/401/413/503 errors all have a request ID. For requests rejected **before reaching the application** (TLS handshake failures, malformed HTTP framing, WAF drops, early rate limits), **Java filters do not run**: the gateway/WAF must mint and log its own ID at that layer; never claim "every request has an app request ID."

### 4.2. Response Headers and Support Conventions

```http
HTTP/1.1 401 Unauthorized
X-Request-ID: 39a8c4ea-7b74-4f7f-9aa1-71ff7e85937d
Cache-Control: no-store
Content-Type: application/json

{"error":"unauthenticated"}
```

You may include the request ID in the response body if desired by the API contract:

```json
{"error":"unauthenticated",
 "request_id":"39a8c4ea-7b74-4f7f-9aa1-71ff7e85937d"}
```

Never place expected HMACs, `secretRef`, full signatures, raw nonces, or full business payloads into error bodies. Request ID is a **support lookup key**, and permission to view corresponding logs must still be checked via independent identity/authorization—knowing an ID **does not** grant access to another tenant's audit trail.

### 4.3. Request ID with HTTP Caching and Public Endpoints

- For APIs returning sensitive data, responses may require `Cache-Control: no-store` per policy (as in the 401 example).
- `X-Request-ID` is response metadata and must not be used as a default cache key unless explicitly required by contract.
- If CORS requires browser JavaScript to read the header, allowlist specifically `Access-Control-Expose-Headers: X-Request-ID`; do not confuse CORS with authentication.
- If a reverse proxy performs multiple upstream retries for a single **client ingress attempt**, you can retain the **gateway request ID** across upstream retries and add `upstream_attempt_no`/`span_id` per retry. When the client itself sends a new HTTP request, the gateway generates a **new request ID**.

## 5. Does Request ID Belong in the Canonical HMAC Request?

There is no single answer; choose a policy **before** releasing client/server signing SDKs.

### 5.1. Design A — Server ID Created Post-Signing, **Not** Covered

This is the choice used in this lesson's code examples.

```text
Client signing:
  POST
  external authority
  raw path
  canonical query
  signed content-type/key-id/timestamp/nonce/idempotency
  sha256(raw body)

At gateway AFTER client sent request:
  request_id = UUIDv4 generated by gateway
  attach to logs, response, internal trusted propagation
  DO NOT add request_id to client HMAC string-to-sign
```

**Pros:** Client signing SDKs do not need to know server IDs. Correlation is independent of cryptographic proof; the gateway can generate IDs before HMAC to log every failure.

**Risk to mitigate:** If the backend accepts request ID from the gateway as a plain header over an unprotected channel, a direct client could spoof the header. Authenticate the gateway workload or identity assertion; request ID itself is not trust proof.

### 5.2. Design B — Client-Supplied ID as a Covered Header

```text
X-Client-Request-ID: client-4a7c...
signedHeaders = ...;x-client-request-id;...
HMAC signs the EXACT client-created ID
gateway separately mints server-owned X-Request-ID
```

**Pros:** The gateway proves the client correlation field was not altered in transit across proxies.

**Limitations:** Any client holding secret `K_A` can pick **any** syntactically valid client request ID and sign it validly. Being a "signed field" does not turn that ID into a server-issued audit ID, an access grant, or proof of uniqueness. Keep the server ID separate.

### 5.3. Comparison Table

| Field | Who Creates It | Covered by Client HMAC? | Role |
| --- | --- | --- | --- |
| `X-Request-ID` | Trusted gateway | **No** in contract A. | Server audit/support correlation. |
| `X-Client-Request-ID` (optional) | Client | Yes if design B permits and it is in the signed header list. | Client support correlation; still untrusted identity. |
| `X-Nonce` | Client via CSPRNG | **Yes**. | Replay detection, single-use per credential. |
| `Idempotency-Key` | Client per business intent | **Yes**. | Business deduplication across retries. |
| `X-Timestamp` | Client at signing time | **Yes**. | Freshness. |
| `X-Key-Id` | Client | **Yes**. | Credential selector; prevents swapping. |
| `X-Gateway-Assertion` | Gateway post-verification | Not in client signature. | Internal authenticated delegation; must be verified by backend. |

### 5.4. Why Can't Request ID Replace the Nonce?

A valid nonce must be bound by HMAC and atomically claimed within a key namespace; a server-generated request ID arrives **after** signing, can change across gateways, or be reused across upstream retries under one parent request. Conflating them can:

- Accept an old replay because the server generated a fresh request ID.
- Reject a valid upstream retry because the ID stayed the same.
- Misalign replay TTL relative to the signed timestamp.
- Mix request IDs across key rotations and tenant grants.
- Let untrusted headers occupy the nonce namespace.

**Correct approach:** Keep the HMAC nonce independent with an anti-replay store; use request ID strictly for correlation.

## 6. Logging Architecture for HMAC: Attach ID Before Authn, Add Identity After Authn

```mermaid
sequenceDiagram
    participant C as HTTP client
    participant G as Gateway / trusted ingress
    participant R as Request ID filter
    participant H as HMAC filter/verifier
    participant N as Shared replay store
    participant A as Authorization
    participant B as Controller/Business
    C->>G: HTTP request; optional spoofed X-Request-ID
    G->>G: Validate HTTP / strip spoofable internal fields
    G->>R: Sanitized request / trusted metadata
    R->>R: Generate UUIDv4 + put in MDC
    R->>H: requestId in server context
    H->>H: Parse/verify HMAC + credential state + freshness
    H->>N: Atomic nonce claim when proof valid
    alt authentication rejected
        H-->>G: 400/401/503 with same request ID
    else HMAC verified
        H->>A: Verified principal + authorities
        A->>B: Authorized request
        B->>B: Idempotency + resource ownership
        B-->>G: Business response
    end
    G-->>C: Response X-Request-ID
```

### 6.1. Minimum Events

| Event Type | Timing | Allowed Fields |
| --- | --- | --- |
| `http.ingress.received` | After minting server request ID. | `request_id`, `route_template` (server), `method`, `ingress_node`, `timestamp`; external client ID only if validated and labeled untrusted. |
| `hmac.authentication.rejected` | Parser/key/HMAC/freshness/nonce fails. | `request_id`, `result=DENY`, `reason_code` enum, HTTP status, latency; **never** attach unverified principal. |
| `hmac.authentication.accepted` | Signature/state/timestamp/nonce all pass. | `request_id`, verified `principal_id`/`tenant_id`/`credential_id`, key revision, auth_method, latency. |
| `authorization.denied` | Principal verified but unauthorized. | `request_id`, verified principal/tenant, route/action, `policy_id`, deny reason category. |
| `business.idempotency.reused` | Valid retry; prior result returned. | `request_id`, immutable `business_operation_id`, verified tenant/principal, outcome. |
| `http.response.sent` | Response produced. | `request_id`, `route_template`, HTTP status, total latency, upstream attempt count. |
| `credential.rotation/revoke` | Control plane modifies key lifecycle. | Actor identity, credential ID/revision, event ID, approval, target service; separate from per-request logs. |

**Do not emit a false accepted event:** finding `keyId` in the registry or running the HMAC primitive without checking revoked keys or nonces is not enough to log `authentication.accepted`. Log ACCEPT only when the entire verification policy passes.

### 6.2. A Rejected Request Is Still Valuable for Investigation

Before authentication, no trusted principal/tenant exists. Security logs **must not** record:

```json
{"request_id":"...",
 "principal_id":"merchant-a",
 "tenant_id":"merchant-a",
 "outcome":"AUTHENTICATED"}
```

merely because `X-Key-Id: merchant-a-k2` looks familiar. Better:

```json
{"request_id":"39a8c4ea-7b74-4f7f-9aa1-71ff7e85937d",
 "event":"hmac.authentication",
 "outcome":"REJECTED",
 "reason_code":"INVALID_SIGNATURE",
 "route":"/api/hmac/v1/tenants/{tenantId}/payments",
 "principal_verified":false,
 "status":401}
```

This is a **sample event**, not a guarantee that the logger codec automatically converts every `log.info` into JSON. Configure JSON/structured log encoders and schemas in production.

### 6.3. HMAC Failures Differ from 403

Authentication and authorization must be observed separately:

```text
request_id=R1, HMAC invalid:
  authn outcome=REJECTED, status=401
  no verified principal, no authorization decision, no business effect

request_id=R2, HMAC valid but insufficient authority:
  authn outcome=ACCEPTED, verified_principal=service-A
  authz outcome=DENIED, status=403
  no business effect

request_id=R3, HMAC valid and allowed:
  authn outcome=ACCEPTED
  authz outcome=ALLOWED
  idem outcome=COMMITTED or REUSED
  final http status=201 or 200
```

Request ID joins these three event types; it **does not replace** event/stage/trust_level classification.

---

## 7. Java 17 / Spring MVC: Generating the Server ID Before Spring Security

In Spring Boot Servlet, you can register **a dedicated container filter for request ID** running before Spring Security. The pattern below uses `FilterRegistrationBean` to control ordering/dispatcher types and avoid placing the same filter in both the Servlet chain and Spring Security's `http.addFilterBefore(...)`.

**Pick one model:** `RequestIdFilter` below is a *container filter*, while the HMAC authentication filter is a *Spring Security filter*. **Do not** also add `RequestIdFilter` to `SecurityFilterChain`, as it could execute twice or mishandle context.

### 7.1. `RequestIdFilter.java`

```java
package com.example.hmaclogging;

import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletRequestWrapper;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.util.Collections;
import java.util.Enumeration;
import java.util.List;
import java.util.UUID;
import org.slf4j.MDC;
import org.springframework.web.filter.OncePerRequestFilter;

public final class RequestIdFilter extends OncePerRequestFilter {
    public static final String ATTRIBUTE = "security.request_id";
    public static final String HEADER = "X-Request-ID";
    public static final String MDC_KEY = "request_id";

    @Override
    protected void doFilterInternal(
            HttpServletRequest req,
            HttpServletResponse resp,
            FilterChain chain) throws ServletException, IOException {

        // Server-owned ID: ALWAYS fresh at this trust boundary.
        // UUID.randomUUID() creates a UUIDv4 backed by secure randomness.
        String requestId = UUID.randomUUID().toString();

        // Store BEFORE downstream HMAC authentication can reject.
        req.setAttribute(ATTRIBUTE, requestId);
        resp.setHeader(HEADER, requestId);

        // Do not let @RequestHeader("X-Request-ID") read
        // an untrusted client header inside this servlet chain.
        HttpServletRequest safeRequest =
                new RequestIdHeaderWrapper(req, requestId);

        // MDC is thread-bound. Restore prior state even when
        // security filter/controller fails or thread is reused.
        String previous = MDC.get(MDC_KEY);
        MDC.put(MDC_KEY, requestId);
        try {
            chain.doFilter(safeRequest, resp);
        } finally {
            if (previous == null) {
                MDC.remove(MDC_KEY);
            } else {
                MDC.put(MDC_KEY, previous);
            }
        }
    }

    static final class RequestIdHeaderWrapper
            extends HttpServletRequestWrapper {
        private final String requestId;

        RequestIdHeaderWrapper(
                HttpServletRequest original, String requestId) {
            super(original);
            this.requestId = requestId;
        }

        @Override
        public String getHeader(String name) {
            return HEADER.equalsIgnoreCase(name)
                    ? requestId
                    : super.getHeader(name);
        }

        @Override
        public Enumeration<String> getHeaders(String name) {
            if (HEADER.equalsIgnoreCase(name)) {
                return Collections.enumeration(List.of(requestId));
            }
            return super.getHeaders(name);
        }

        @Override
        public Enumeration<String> getHeaderNames() {
            List<String> names =
                new java.util.ArrayList<>(
                    Collections.list(super.getHeaderNames()));
            names.removeIf(n -> HEADER.equalsIgnoreCase(n));
            names.add(HEADER);
            return Collections.enumeration(names);
        }
    }
}
```

**Key points:**

- Request ID is created **before** HMAC; even requests missing `X-Signature` receive the ID once they enter the filter.
- `req.setAttribute` is a server-local channel; values never come from client HTTP headers.
- The request wrapper **replaces downstream Servlet observation of `X-Request-ID`**, covering `getHeader`, `getHeaders`, and `getHeaderNames`.
- The response header is set early. If downstream overrides the header or the response is replaced by a container/error dispatch, integration tests and separate enforcement configuration are needed.
- `MDC` applies only to the **current thread**; `finally` restores the exact prior state as soon as the synchronous dispatch finishes.
- `OncePerRequestFilter` does not mean an entire logical request spanning async/error dispatches always runs once in every scenario. This sample registers only for `REQUEST` dispatch to keep the boundary clear.
- If a project registers `RequestIdFilter` as a bean inside the Spring Security chain instead of the Servlet container, re-evaluate ordering relative to Spring Security authentication/exception filters. Do not copy both approaches simultaneously.

### 7.2. `RequestIdServletConfiguration.java`

```java
package com.example.hmaclogging;

import jakarta.servlet.DispatcherType;
import java.util.EnumSet;
import org.springframework.boot.web.servlet.FilterRegistrationBean;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.Ordered;

@Configuration
public class RequestIdServletConfiguration {

    @Bean
    FilterRegistrationBean<RequestIdFilter> requestIdRegistration() {
        FilterRegistrationBean<RequestIdFilter> reg =
            new FilterRegistrationBean<>(new RequestIdFilter());

        // Before Spring Security proxy in typical Boot setup;
        // confirm actual filter registrations in integration tests.
        reg.setOrder(Ordered.HIGHEST_PRECEDENCE);
        reg.setDispatcherTypes(
            EnumSet.of(DispatcherType.REQUEST));
        reg.addUrlPatterns("/*");
        reg.setName("trustedRequestId");
        return reg;
    }
}
```

Do not simultaneously annotate `RequestIdFilter` with `@Component` and declare a second `@Bean FilterRegistrationBean`. The filter registration in this example **does not** participate in HMAC signing input and **does not** claim nonces.

**Ordering Note:** Although `Ordered.HIGHEST_PRECEDENCE` targets running ahead of Spring Security's Boot filter registration, other container/WAF filters may still run earlier and reject requests; verify the real chain in staging and never claim every 400/TLS error will carry an ID.

### 7.3. Reading Request ID from Servlet Attribute, Never from Raw Header

```java
package com.example.hmaclogging;

import jakarta.servlet.http.HttpServletRequest;

public final class RequestIds {
    private RequestIds() {}

    public static String requiredServerId(HttpServletRequest request) {
        Object value = request.getAttribute(
            RequestIdFilter.ATTRIBUTE);

        if (!(value instanceof String id)
                || !id.matches(
                    "[0-9a-f]{8}-[0-9a-f]{4}-4"
                    + "[0-9a-f]{3}-[89ab][0-9a-f]{3}-"
                    + "[0-9a-f]{12}")) {
            // Do not silently trust unvalidated request headers.
            throw new IllegalStateException(
                "Trusted request ID filter not applied");
        }
        return id;
    }
}
```

`UUID.randomUUID()` produces a lowercase canonical UUIDv4 string, so the strict version/variant regex does not need to accept arbitrary client IDs. A missing attribute indicates an **integration/configuration defect**—never silently read `request.getHeader("X-Request-ID")` and treat it as trusted. In production, ensure routes lacking the filter are blocked and log an internal misconfiguration event.

### 7.4. Why Use `UUID.randomUUID()` Instead of the HMAC `nonce`?

Request ID is minted **even when the client lacks a valid nonce**. It must bear no relation to key ID or tenant to prevent information leakage and cross-linking. The HMAC nonce is chosen by the client and **signed**, requiring single-use atomic verification; request ID is not replay protection.

### 7.5. Limitations of a Synchronous Filter

This pattern covers synchronous MVC `REQUEST` dispatches. If the application uses:

- Servlet `ASYNC`, `Callable`, `DeferredResult`, `CompletableFuture`.
- Error dispatches or cross-thread executors.
- Reactive WebFlux/Netty.
- Servlet container filters outside Spring Security.
- A tracing agent managing MDC on its own.

you must add corresponding context propagation and cleanup. Never turn `MDC` into a global static mutable map. Never rely on `MDC.get("request_id")` as the sole source inside an async worker lacking context propagation.

## 8. Structured Audit Events: Request ID Is the Join Key, Not the Payload

### 8.1. Use a Stable Schema

Minimal event:

```json
{
  "schema_version": 1,
  "event": "hmac.authentication",
  "timestamp": "2026-01-01T00:00:00Z",
  "request_id": "39a8c4ea-7b74-4f7f-9aa1-71ff7e85937d",
  "service": "payments-api",
  "environment": "test",
  "route": "/api/hmac/v1/tenants/{tenantId}/payments",
  "stage": "authentication",
  "outcome": "REJECTED",
  "reason_code": "INVALID_SIGNATURE",
  "http_status": 401,
  "principal_verified": false
}
```

This is an **illustrative schema**; the timestamp and route are fixtures. Use consistent field names across gateway, verifier, backend, and audit pipeline, and bump the schema version on changes.

**Field classification by trust:**

| Field | Status Before HMAC | After HMAC |
| --- | --- | --- |
| `request_id` | Trusted **if generated by ingress server** and attribute/context cannot be overridden by client. | Remains correlation metadata only. |
| `route_template` | Server-defined; safe to log. | Server-defined; safe to log. |
| `method`/`request_target` | Untrusted HTTP input; log method + route template, avoid raw URI/query. | HMAC-covered components have contract integrity but are not necessarily safe to log raw. |
| `X-Key-Id` | Untrusted; usable for abuse analytics per policy without assigning identity. | Registry bound credential; log masked credentialId/revision instead of raw keyId when possible. |
| `tenant_id` from URL/header | **Claimed**; do not log as verified tenant. | Log only verified/authorized tenant under access control. |
| `principal_id` | **Absent**. | Present after credential + signature + freshness/nonce pass. |
| `reason_code` | Server-defined fixed enum. | Can be detailed internally while returning generic responses to callers. |
| `X-Signature`/shared secret | **Do not log**. | **Do not log**. |
| Raw request body | **Do not log** if containing sensitive data. | **Do not log** even though validly signed. |
| `X-Nonce`/timestamp | Untrusted until signature verified; usable in controlled incident debugging per policy. | Do not use as request correlation key; log digest/age bucket when needed, never high-cardinality labels. |

### 8.2. SLF4J 2.x Structured Key-Value Logging

```java
package com.example.hmaclogging;

import jakarta.servlet.http.HttpServletRequest;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public final class HmacSecurityAudit {
    private static final Logger LOG =
        LoggerFactory.getLogger(HmacSecurityAudit.class);

    // Internal enums are never taken from raw client headers.
    public enum Reason {
        MISSING_CREDENTIAL,
        MALFORMED_REQUEST,
        INVALID_SIGNATURE,
        STALE_TIMESTAMP,
        REPLAY_DETECTED,
        CREDENTIAL_REVOKED,
        VERIFIER_UNAVAILABLE
    }

    public enum Outcome { ACCEPTED, REJECTED }

    private HmacSecurityAudit() {}

    public static void rejected(
            HttpServletRequest request, Reason reason,
            int status, long latencyMillis) {
        String id = RequestIds.requiredServerId(request);

        LOG.atWarn()
            .addKeyValue("event", "hmac.authentication")
            .addKeyValue("request_id", id)
            .addKeyValue("route",
                "/api/hmac/v1/tenants/{tenantId}/payments")
            .addKeyValue("outcome", Outcome.REJECTED.name())
            .addKeyValue("reason_code", reason.name())
            .addKeyValue("principal_verified", false)
            .addKeyValue("http_status", status)
            .addKeyValue("latency_ms", latencyMillis)
            .log("security authentication decision");
    }

    public static void accepted(
            HttpServletRequest request,
            VerifiedHmacAuditPrincipal verified,
            long latencyMillis) {
        String id = RequestIds.requiredServerId(request);

        LOG.atInfo()
            .addKeyValue("event", "hmac.authentication")
            .addKeyValue("request_id", id)
            .addKeyValue("route",
                "/api/hmac/v1/tenants/{tenantId}/payments")
            .addKeyValue("outcome", Outcome.ACCEPTED.name())
            .addKeyValue("principal_verified", true)
            // Pseudonymize/limit sensitive IDs per policy.
            .addKeyValue("credential_id", verified.credentialId())
            .addKeyValue("principal_id", verified.principalId())
            .addKeyValue("tenant_id", verified.tenantId())
            .addKeyValue("credential_revision",
                verified.credentialRevision())
            .addKeyValue("latency_ms", latencyMillis)
            .log("security authentication decision");
    }
}

// Construct ONLY in trusted authentication code AFTER signature,
// timestamp, nonce and credential-state checks succeeded.
record VerifiedHmacAuditPrincipal(
        String credentialId,
        String principalId,
        String tenantId,
        long credentialRevision) {}
```

**Implementation notes:**

- `event`, `route`, `outcome`, and `reason_code` are **fixed server-side values**, mitigating log injection and high cardinality.
- Registry IDs become trusted identities **after verification**, yet may still be PII/pseudonymous identifiers requiring masking, access controls, and retention limits.
- `SLF4J 2.x LoggingEventBuilder.addKeyValue` produces **key-value pairs**; whether log output is JSON depends on the formatter/encoder, Logback config, and collector. Do not claim this code configures JSON logging by itself.
- Keep request ID in MDC so all layers get correlation, yet still include `request_id` explicitly in structured audit events so the schema does not depend solely on global MDC.
- `HmacSecurityAudit.rejected(...)` must only be called with a server-side reason enum; never pass crypto/SQL/Vault exception messages or full HTTP headers to the logger.
- Never log "authentication accepted" solely because the HMAC primitive matched: credential state, freshness, and atomic nonce policy must all pass.

### 8.3. Calling the Audit Logger at the Right Time

```text
RequestIdFilter sets trusted server request_id
    ↓
HMAC filter parses strict signing contract
    ↓ invalid structure
  HmacSecurityAudit.rejected(reason=MALFORMED_REQUEST)
  Generic response; NO trusted principal
    ↓
Credential lookup + HMAC + freshness + nonce
    ↓ invalid/replay/unavailable
  HmacSecurityAudit.rejected(...)
  Generic response; NO business action
    ↓ verified
  HmacSecurityAudit.accepted(VerifiedHmacAuditPrincipal)
  Spring SecurityContext <- trusted Authentication
    ↓
AuthorizationFilter / method-security
    ↓ deny
  authorization.denied log, same request_id
    ↓ allow
  Controller/business log, same request_id
```

You may emit the rejection log **before returning the HTTP status**, but avoid logging an unsanitized `Exception` whose `toString` might contain `secretRef`, headers, or body. Use reason code enums.

### 8.4. Infrastructure Failures Must Not Become "Invalid Key" Operationally

If the Redis nonce store times out:

- **Client:** `503 verification_unavailable` or equivalent generic error contract.
- **Internal audit:** `outcome=REJECTED`, `reason_code=VERIFIER_UNAVAILABLE`, `request_id`.
- **Action:** Do not invoke the payment backend; do not fall back to a local nonce map bypassing distributed anti-replay.
- **Metric:** Increment `hmac_verification_dependency_error_total{dependency="nonce_store"}` with a **fixed dependency label**, never using request ID as a label.

If the key ID does not exist: **generic 401 to client**; internal reason may be `MISSING_CREDENTIAL`/`UNKNOWN_KEY` per policy, without turning logs into a public key-enumeration oracle.

## 9. Binding Request ID to Spring Security Authentication Outcomes

A typical design:

```mermaid
flowchart LR
    A["RequestIdFilter<br/>Servlet container"] --> B["FilterChainProxy<br/>SecurityFilterChain"]
    B --> C["HMAC authentication filter"]
    C --> D["Verifier<br/>HMAC + timestamp + nonce"]
    D -->|Reject| E["HmacSecurityAudit.rejected<br/>request_id only"]
    D -->|Accept| F["Authenticated principal + authorities"]
    F --> G["SecurityContextHolder"]
    G --> H["AuthorizationFilter"]
    H -->|Deny| I["authorization.denied<br/>same request_id"]
    H -->|Allow| J["Controller + business<br/>same request_id"]
```

### 9.1. Spring Security Filters and Container Filters Must Have Separate Responsibilities

| Filter | Responsibility | Must Not Do |
| --- | --- | --- |
| `RequestIdFilter` | Mint server ID, response header, request attribute, MDC. | Do not look up secrets, issue principals, or claim nonces. |
| `HmacAuthenticationFilter` | Strict parse, full HMAC/credential/freshness/nonce, create `Authentication`, audit outcome. | Do not use raw request ID to authenticate or as a business key. |
| `AuthorizationFilter` | HTTP authority checks. | Do not replace per-resource ownership checks. |
| Servlet/MVC controller | Parse DTO/bind verified principal, call service. | Do not trust `X-Key-Id` or `X-Request-ID` as identity. |
| Application service | Tenant/resource policy, idempotency, business transactions. | Do not trigger side effects prior to authorization. |

**Do not annotate an authentication filter with `@Component` and simultaneously register it in both the Servlet container and `http.addFilterBefore(...)`**. Request ID and HMAC filters can be two distinct objects, each registered once in its proper chain.

### 9.2. When to Log Principal/Tenant?

Only after authentication **completely succeeds**. For HMAC, this typically includes:

1. Strict Key ID grammar and lookup resolving exactly one credential.
2. Credential state `ACTIVE`/`VERIFY_ONLY`, unexpired, and not `REVOKED`.
3. Canonical request method, URI/query, headers, and raw body digest matching the contract.
4. Full HMAC tag compared byte-for-byte with `MessageDigest.isEqual`.
5. Signed timestamp within the freshness window.
6. Signed nonce atomically claimed and previously unused.
7. Verified principal/tenant/grants retrieved from trusted registry/policy.

**Even then**, the principal may lack permission for the resource. Log `authn=ACCEPTED` and `authz=DENIED` separately with the same `request_id` so authentication failures are never confused with authorization failures.

### 9.3. Error Status Mapping

| HTTP | Stage | Logs Should Include | Must Not Include |
| --- | --- | --- | --- |
| `400` | Malformed method/headers/URI/request ID format per policy | server `request_id`, `MALFORMED_REQUEST`, route/template. | Full malformed header text, forged IDs. |
| `401` | Missing/invalid HMAC, revoked credential, stale/replay | server `request_id`, authn reject category. | Expected tag, raw signature, raw secret. |
| `403` | Authn passed but missing action/tenant/resource permission | `request_id` + **verified** principal/tenant + action category. | Raw claimed tenant used in place of trusted tenant. |
| `409` | Idempotency fingerprint conflict | `request_id` + authorized business operation context. | Raw sensitive payload/fingerprint contents. |
| `413` | Body exceeds limit | `request_id` + size bucket, route. | Body bytes/sensitive content. |
| `429` | Rate limited | `request_id`, quota policy ID, clear trusted/untrusted attribution. | Unverified raw tenant presented as verified user. |
| `503` | Credential/nonce store unavailable | `request_id` + dependency class, retry metadata. | Secret manager tokens/raw stack traces to public clients. |

### 9.4. Request ID Does Not Grant Permission to Read Logs

A lookup API `GET /support/logs/{requestId}` must require authentication and authorization of the **viewer**:

```text
support agent has valid identity
    + authorized support scope for tenant
    + request_id is valid server-issued format
    + row/resource owner belongs to permitted tenant
    + every access audited
        → may see a REDACTED subset of events
```

Never run `WHERE request_id = ?` and hand back every log to anyone possessing the ID. Request ID can appear in responses and client tickets; it is a **lookup key**, not a bearer secret.

## 10. Distributed Tracing: `traceparent` Has a Different Role from Request ID

W3C Trace Context defines `traceparent` as:

```text
00-4bf92f3577b34da6a3ce929d0e0e473-00f067aa0ba902b7-01
```

- Trace ID: 16 bytes, typically represented as 32 hex characters.
- Parent ID/span ID: 8 bytes, typically 16 hex characters.
- Flags: sampling metadata.
- `tracestate` carries vendor-specific details per contract and may hold untrusted data from remote parents.

**Do not equate request ID = trace ID** in all cases: a single trace can span multiple HTTP calls, retries, async jobs, and spans. Request ID tracks one **ingress attempt**. To link them:

```json
{
  "request_id": "39a8c4ea-7b74-4f7f-9aa1-71ff7e85937d",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e473",
  "span_id": "00f067aa0ba902b7",
  "event": "hmac.authentication",
  "outcome": "REJECTED"
}
```

A client can pass a syntactically valid `traceparent`, yet it is **not** an identity source. If remote trace context is accepted, still validate syntax, route trust policy, and sampling/resource limits. Avoid placing arbitrary `baggage` containing secrets/PII into logs.

### 10.1. Correlation When Distributed Tracing Is Sampled

If a trace is dropped due to sampling, **security audit logs must still retain the request ID** and critical security decisions per retention policy. Never assume `sample=off` means you can discard replay or credential-rejection logs.

Sampling must be policy-driven: high-frequency events may be aggregated, while critical deny/revoke/incident events need adequate audit coverage without turning log volume into a DoS amplifier.

### 10.2. HTTP Retries and Upstream Attempts

```text
Internet inbound request R1 (gateway request_id = 39a8...)
    |
    +-- backend attempt #1, span_id=S1 -> connection timeout
    |
    +-- backend attempt #2, span_id=S2 -> success (only if safe retry)
    |
    +-- final client response X-Request-ID=39a8...

Client retry of same business intent:
    new Internet inbound request R2 (new request_id)
    new HMAC nonce + timestamp + signature
    SAME Idempotency-Key/payment operation
```

Do not automatically retry side-effecting POSTs at the gateway after timeouts without business idempotency/reconciliation guarantees. Request ID helps observe retries; **it does not prevent double charges by itself**.

## 11. Propagating Request IDs Across Gateway/Backend Without Creating Vulnerabilities

### 11.1. Propagation Diagram

```mermaid
sequenceDiagram
    participant C as Internet Client
    participant G as TLS Gateway
    participant I as Internal Assertion Issuer
    participant B as Backend Resource Server
    participant S as Service/Database
    C->>G: POST + HMAC + optional spoofed X-Request-ID
    G->>G: Strip spoofed header; mint server ID R1
    G->>G: Verify HMAC, signed time and atomic nonce
    G->>I: Trusted identity + R1 + signed-request binding
    I-->>G: Signed short-lived assertion
    G->>B: Over mTLS: X-Request-ID=R1 + assertion
    B->>B: Verify gateway identity/issuer/audience/expiry/binding
    B->>B: Bind trusted R1 to backend log context
    B->>S: Verified principal and authorized tenant/resource
    S-->>C: Response with gateway R1
```

**Crucial point:** The backend must never trust an `X-Request-ID` sent directly by a client; it may treat a gateway-forwarded value as **trusted correlation** only when the gateway source is authenticated, headers are sanitized, and/or the request ID is bound inside an assertion the backend verifies.

### 11.2. Do Not Treat `X-Request-ID` as a Signed Gateway Identity Assertion

Illustrative token payload:

```json
{
  "iss": "https://gateway-issuer.internal.example.test",
  "aud": "payments-backend",
  "sub": "service-merchant-a",
  "tenant_id": "merchant-a",
  "credential_id": "cred-A2",
  "request_id": "39a8c4ea-7b74-4f7f-9aa1-71ff7e85937d",
  "method": "POST",
  "original_target": "/v1/tenants/merchant-a/payments?orderId=42",
  "body_sha256": "<DIGEST_OF_VERIFIED_BODY>",
  "iat": 1767225601,
  "exp": 1767225631,
  "jti": "unique-assertion-id"
}
```

This **is not a signed JWT**. With a real JWT, the backend must verify signature, algorithm allowlist, issuer, audience, expiry, gateway mTLS peer, request binding, and service authorization. When the assertion contains `request_id`, the backend matches it against the sanitized forwarded `X-Request-ID` or prefers the verified claim as authoritative internal correlation. A request ID inside a token does not grant resource permissions by itself.

### 11.3. Backend Mints Its Own ID When No Trusted Upstream Exists

If a backend exposes its own public ingress or cannot authenticate the provenance of `X-Request-ID`:

- Mint a **local backend request ID**.
- Never treat the raw forwarded ID as a trusted `request_id`.
- You may log `upstream_request_id_untrusted` **only after validation** and clear untrusted labeling, or omit it.
- If the backend subsequently validates a gateway internal assertion, link `gateway_request_id` from the **verified claim** to `backend_request_id`.
- If both services must share one authoritative ID, verify the trusted peer/assertion **before** the backend binds that ID to security logs.

### 11.4. Log Context Over Message Queues

When a request produces an async event:

```text
HTTP request_id=R1 → payment_command_id=P42 → Kafka event_id=E1
                                          → consumer process_id=C1
```

Do not copy raw HTTP MDC maps into event headers. Carry **approved non-sensitive correlation fields** with appropriate integrity/provenance; the consumer authenticates the message producer/ACL/schema, then logs `origin_request_id`, `event_id`, and `consumer_processing_id` with trust labels. Queue retries receive a **new processing ID**, while the business operation ID stays constant.

## 12. Testing the Request-ID Filter with MockMvc: Anti-Spoofing and Cleanup

Use `MockMvc` with a sample MVC controller and the **real `RequestIdFilter`**, without mocking a verifier. These tests **only prove request-ID behavior**; follow up with integration tests alongside the real HMAC filter, Spring Security, and gateway.

### 12.1. `RequestIdFilterTest.java`

Example using JUnit 5, Spring Test, and Spring MVC. `RequestIdFilter` and `RequestIds` were shown in Section 7.

```java
package com.example.hmaclogging;

import jakarta.servlet.Filter;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.util.UUID;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.slf4j.MDC;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RestController;
import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

class RequestIdFilterTest {
    private MockMvc mvc;

    @BeforeEach
    void setup() {
        mvc = MockMvcBuilders
            .standaloneSetup(new EchoController())
            .addFilters(new RequestIdFilter())
            .build();
    }

    @RestController
    static class EchoController {
        @GetMapping(value = "/echo", produces = "text/plain")
        public String echo(
                @RequestHeader("X-Request-ID") String header,
                HttpServletRequest request) {
            String attribute = RequestIds.requiredServerId(request);
            String mdc = MDC.get(RequestIdFilter.MDC_KEY);

            // Simple test fixture only: no secrets in response.
            return header + "|" + attribute + "|" + mdc;
        }
    }

    @Test
    void serverReplacesClientSuppliedId() throws Exception {
        MvcResult result = mvc.perform(
                get("/echo")
                    .header("X-Request-ID", "fake-attacker-1")
                    .accept(MediaType.TEXT_PLAIN))
            .andExpect(status().isOk())
            .andReturn();

        String assigned = result.getResponse()
            .getHeader("X-Request-ID");

        assertNotNull(assigned);
        assertEquals(4, UUID.fromString(assigned).version());
        assertNotEquals("fake-attacker-1", assigned);
        assertEquals(
            assigned + "|" + assigned + "|" + assigned,
            result.getResponse().getContentAsString());
    }

    @Test
    void duplicateClientIdDoesNotControlTrustedId()
            throws Exception {
        MvcResult result = mvc.perform(
                get("/echo")
                    .header("X-Request-ID",
                        "client-first", "client-second"))
            .andExpect(status().isOk())
            .andReturn();

        String assigned = result.getResponse()
            .getHeader("X-Request-ID");

        assertNotEquals("client-first", assigned);
        assertNotEquals("client-second", assigned);
        assertEquals(4, UUID.fromString(assigned).version());
    }

    @Test
    void eachInboundAttemptGetsNewId() throws Exception {
        String id1 = mvc.perform(get("/echo"))
            .andReturn().getResponse().getHeader("X-Request-ID");
        String id2 = mvc.perform(get("/echo"))
            .andReturn().getResponse().getHeader("X-Request-ID");

        assertNotNull(id1);
        assertNotNull(id2);
        assertNotEquals(id1, id2);
    }

    @Test
    void mdcIsRestoredAfterRequest() throws Exception {
        String prior = MDC.get(RequestIdFilter.MDC_KEY);
        try {
            MDC.put(RequestIdFilter.MDC_KEY, "outer-context");
            mvc.perform(get("/echo"))
                .andExpect(status().isOk());

            // Servlet filter must restore whatever was present.
            assertEquals(
                "outer-context",
                MDC.get(RequestIdFilter.MDC_KEY));
        } finally {
            if (prior == null) {
                MDC.remove(RequestIdFilter.MDC_KEY);
            } else {
                MDC.put(RequestIdFilter.MDC_KEY, prior);
            }
        }
    }

    @Test
    void rejectedBeforeControllerStillHasRequestId()
            throws Exception {
        // Simulates an HMAC filter rejecting a request before MVC.
        Filter reject = (req, resp, chain) -> {
            ((HttpServletResponse) resp).setStatus(401);
        };

        MockMvc withRejection = MockMvcBuilders
            .standaloneSetup(new EchoController())
            .addFilters(new RequestIdFilter(), reject)
            .build();

        MvcResult result = withRejection.perform(
                get("/echo")
                    .header("X-Request-ID", "attacker-provided"))
            .andExpect(status().isUnauthorized())
            .andReturn();

        String id = result.getResponse()
            .getHeader("X-Request-ID");
        assertNotNull(id);
        assertEquals(4, UUID.fromString(id).version());
        assertNotEquals("attacker-provided", id);
        assertEquals("", result.getResponse().getContentAsString());
    }
}
```

**These tests do not verify HMAC**, because the `reject` filter simply simulates returning 401. What they prove is that **a request ID is still issued even when a security filter rejects before the controller**, and that MDC does not leak across requests. With real HMAC, add tests covering invalid signatures, revoked credentials, stale nonces, 503 dependency outages, and 403 authorization.

### 12.2. Pitfall with Unit Tests Mocking Security Context

```java
@WithMockUser(authorities = "payments:create")
```

does not substitute for an HMAC request signature. If a test setup bypasses `FilterChainProxy` or disables the custom HMAC filter, a mock user can make endpoints pass even though the production HMAC policy was never exercised. Use `@SpringBootTest + @AutoConfigureMockMvc` or full security filter chain tests to prove **HMAC + request-ID logging integration**.

### 12.3. Testing the Entire Chain 401 → Logs → Response Header

A sound integration test should verify:

```text
Client:
  X-Request-ID: attacker-claim
  X-Key-Id: merchant-a-k2
  X-Signature: invalid

Gateway/Servlet:
  New trusted request ID = 39a8...
  HMAC rejects (no verified principal)
  Structured audit event request_id=39a8...
  Response X-Request-ID=39a8...

Assertions:
  response.status == 401
  response.X-Request-ID matches server UUIDv4
  logged request_id == response.X-Request-ID
  logged principal_verified == false
  raw signature/secret/body not in logs
  controller/paymentSideEffects == 0
  MDC in reused servlet thread restored
```

Log assertions can use a controlled in-memory appender/test log sink **without secrets**, asserting against schema/structured fields rather than string-matching guessed text layouts. If logs flow through an asynchronous appender, ensure context capture occurs when the event is published.

## 13. MDC in Async Servlet and WebFlux: Do Not Misuse ThreadLocal

### 13.1. Synchronous Servlet

In synchronous MVC, `MDC.put("request_id", id)` before `chain.doFilter` and `finally MDC.remove` (or restoring the prior value) is the right pattern. If downstream throws an exception, `finally` still runs.

**However**, Servlet error dispatches can run under a different dispatcher type. The `FilterRegistrationBean` sample registers only `DispatcherType.REQUEST`, so `MDC` is not automatically repopulated during `ERROR` dispatches. If an error controller needs logging correlation, read the **trusted servlet request attribute** created earlier, configure a deliberate dispatcher policy, and test it; do not mint arbitrary new UUIDs for the same request's error dispatch.

### 13.2. `Callable`, `DeferredResult`, and Executors

```java
@GetMapping("/status")
public java.util.concurrent.Callable<String> status() {
    return () -> "done";
}
```

`Callable` can run on a different worker thread. Because MDC is thread-local, it **does not transfer automatically** to the worker. Copying the entire MDC map blindly from the request thread can accidentally carry PII, stale identity, or secret-related fields into a thread pool; forgetting to clear it leaks request A's ID into task B.

**Pick one of two sound approaches:**

1. **Pass request ID as an immutable value** (e.g., a task parameter or typed correlation context), set the scope inside the worker, and restore/clear in `finally`.
2. Use **configured context-propagation instrumentation** from Spring/Micrometer/tracing with an explicit key allowlist, testing async tasks, rejections, and cancellations.

Example manually scoping a task:

```java
package com.example.hmaclogging;

import java.util.concurrent.Callable;
import org.slf4j.MDC;

public final class CorrelationTasks {
    private CorrelationTasks() {}

    public static <T> Callable<T> withRequestId(
            String trustedId, Callable<T> task) {
        if (trustedId == null
                || !trustedId.matches(
                    "[0-9a-f]{8}-[0-9a-f]{4}-4"
                    + "[0-9a-f]{3}-[89ab][0-9a-f]{3}-"
                    + "[0-9a-f]{12}")) {
            throw new IllegalArgumentException(
                "Invalid trusted request ID");
        }

        return () -> {
            String previous = MDC.get("request_id");
            MDC.put("request_id", trustedId);
            try {
                return task.call();
            } finally {
                if (previous == null) {
                    MDC.remove("request_id");
                } else {
                    MDC.put("request_id", previous);
                }
            }
        };
    }
}
```

**Never pass an `Authentication` containing secrets or an entire mutable `SecurityContext`** solely as a logging workaround. Request ID may accompany a task as metadata, whereas security principals/resource grants require dedicated context propagation or reauthorization with clear provenance.

### 13.3. Reactive WebFlux / Spring Cloud Gateway

In Reactor, ThreadLocal `MDC` **is not a reliable context carrier across async operators**. Use Reactor `Context`, Micrometer Tracing/Context Propagation, or equivalent instrumentation to populate request IDs in log formats when signals run on varying threads.

A WebFlux `WebFilter` minting an ID at **trusted ingress**:

```java
package com.example.hmaclogging;

import java.util.UUID;
import org.springframework.core.Ordered;
import org.springframework.core.annotation.Order;
import org.springframework.http.server.reactive.ServerHttpRequest;
import org.springframework.stereotype.Component;
import org.springframework.web.server.ServerWebExchange;
import org.springframework.web.server.WebFilter;
import org.springframework.web.server.WebFilterChain;
import reactor.core.publisher.Mono;

@Component
@Order(Ordered.HIGHEST_PRECEDENCE)
public final class ReactiveRequestIdWebFilter implements WebFilter {
    static final String ATTRIBUTE = "security.request_id";

    @Override
    public Mono<Void> filter(
            ServerWebExchange exchange,
            WebFilterChain chain) {
        String id = UUID.randomUUID().toString();

        ServerHttpRequest clean = exchange.getRequest()
            .mutate()
            .headers(h -> h.remove("X-Request-ID"))
            .build();

        ServerWebExchange withContext = exchange.mutate()
            .request(clean)
            .build();

        withContext.getAttributes().put(ATTRIBUTE, id);
        withContext.getResponse().getHeaders()
            .set("X-Request-ID", id);

        return chain.filter(withContext)
            // Reactor Context, NOT automatically SLF4J MDC.
            .contextWrite(ctx -> ctx.put(ATTRIBUTE, id));
    }
}
```

This is a **WebFlux boundary sample**; it does not yet implement backend propagation or JSON log instrumentation. In Spring Cloud Gateway, `GatewayFilter`s run only on matched routes; a `WebFilter` executes earlier in the WebFlux chain yet still does not observe TLS/WAF failures dropped before the reactive server.

**Security requirements match Servlet:**

- Strip raw inbound request ID/identity headers from the Internet at trusted ingress.
- Mint an ID once per inbound HTTP attempt.
- Set the response ID early and preserve it across gateway rejections, body-size errors, and normal responses.
- Never place client-sent IDs straight into Reactor Context as trusted identities.
- Never copy an entire `MDC` map across async boundaries.
- Never construct a principal from a request ID.
- Forward request IDs to the backend only over a **trusted, authenticated** channel/assertion; the backend checks provenance.

### 13.4. `CompletableFuture` and Schedulers

If an asynchronous task continues after the HTTP response is sent, its events can still carry `origin_request_id` for auditing, while also minting a separate **`job_execution_id`** or **`processing_id`**. Request ID must not be held like an indefinite session identity, nor automatically extend a principal's authorization simply because the ID matches.

## 14. Reliability, Privacy, and Logging Cost

### 14.1. Never Put Request ID into Metric Labels

**Wrong:**

```text
hmac_auth_failures_total{
    request_id="39a8c4ea-7b74-4f7f-9aa1-71ff7e85937d",
    tenant="raw-from-request"
} 1
```

Each request ID is virtually unique, causing Prometheus/OpenTelemetry metrics to spawn **one time series per request**. This is a high-cardinality explosion, causing high costs or metric pipeline outages.

**Better:**

```text
hmac_auth_failures_total{
    service="payments-api",
    route="/api/hmac/v1/tenants/{tenantId}/payments",
    reason="INVALID_SIGNATURE",
    environment="prod"
} 1
```

Keep request IDs in **logs/traces/audit records**, not as dimensions on aggregate metrics. Tenant ID, raw key ID, client IP, and full URI/query are also usually inappropriate as generic metric labels due to privacy/cardinality; add them only with strict justification and quotas.

### 14.2. Data That Must Never Be Logged

| Data | Why Not Log It |
| --- | --- |
| Shared HMAC secret (bytes, Base64, hex) | Key exposure breaks authentication integrity, enabling forged signatures. |
| Expected HMAC / full request `X-Signature` | Increases risk of proof/oracle confusion, replay, and unwanted data linkage. |
| Vault token, AppRole SecretID, KMS credentials | Grants access to the secret manager. |
| HTTP Authorization bearer token / raw gateway assertion JWT | May be replayable if unbound; exposes sensitive claims. |
| Full payment body / account numbers / personal details | Privacy, regulatory, and security risk. |
| Raw client `X-Request-ID` | Log injection/spoofing and high cardinality. |
| Raw header dumps/query strings | May contain authentication material or sensitive search parameters. |
| Full exception stack traces returned to callers | Discloses internal infrastructure, key paths, and schemas. |

To debug canonicalization, **use non-sensitive test fixtures** and compare canonical bytes in a controlled environment. In production, log only policy-approved aggregate digests/categories with short retention and strict access controls—never log direct HMAC signing bytes containing payment data.

### 14.3. Audit Events Must Be Protected Against Modification or Deletion

Request ID only joins records; **it does not prove log integrity**. For security-critical logging:

- Ship events over TLS/mTLS to a trusted collector with service/agent authentication.
- Restrict write/delete permissions; separate operators from security auditors.
- Set retention and access controls according to data classification, regulatory duties, and threat model.
- Use append-only/WORM storage and tamper-evident hashing/signing/ledgers where auditing requires them.
- Monitor delivery failures, queue backlogs, dropped events, clock skew, and schema parse errors.
- Synchronize server clocks and store UTC timestamps + trace/span/request IDs to determine chronological order. Request IDs carry no temporal order.
- If the logging pipeline goes down, define an explicit policy for **critical audit admission**: some workflows must fail closed or use a durable queue prior to side effects; do not claim every debug log outage must halt the entire API.

### 14.4. Multi-Tenant Logs Must Enforce Authorization

A support operator for tenant A who learns a tenant B request ID from a ticket or shared screenshot **must not be permitted to view** B's security events or PII. A random identifier does not replace authentication/authorization in a log viewer.

Recommendations:

- Tenant-scoped log indices/views or query filters enforced by a policy engine.
- Mask principal/credential IDs based on the accessor's role.
- Separate key rotation/revocation audits (control plane) from HTTP request events.
- Audit **who queried which logs** when accessing sensitive security events.
- Enforce data lifecycle policies to delete/redact data per role and retention period while preserving essential incident evidence per legal/security policy.

## 15. Operational Scenario: Tracing a 401 During Key Rotation from k1 to k2

### 15.1. Sample Timeline

```text
T0: Server gateway receives request R1
    request_id=R1
    claimed keyId=merchant-a-k1 (untrusted until verified)
    authn=REJECTED; reason=STALE_TIMESTAMP
    response=401

T1: Client retries with keyId k2, nonce N2 and fresh timestamp
    request_id=R2 (fresh)
    authn=ACCEPTED; verified credentialId=cred-A2
    authz=ALLOWED
    idempotency=REUSED; paymentId=P42
    response=200

T2: Security operator searches R1 then R2
    Finds independent request IDs connected by
    authenticated principal, authorized tenant and
    a durable business operation ID (restricted logs).

T3: Customer support receives only sanitized summary:
    R1 expired; R2 succeeded without duplicate payment.
```

**Lesson:** `R1` and `R2` do not need to match; they are two HTTP attempts. Tracing may or may not share a parent span; **`Idempotency-Key`** lets the business layer recognize the same intent while the nonce always differs.

### 15.2. Debugging 401 Without Asking Customers for Shared Secrets

Safe support-request template:

```text
Please provide the X-Request-ID from the response,
approximate send time (UTC), endpoint/method,
and status code.

Do not send shared secrets, full HMAC signatures,
Authorization tokens, or sensitive payment data.
```

Operations queries `request_id` in the logs. When analyzing a signing mismatch, use golden fixtures/SDK diagnostics for byte-level canonicalization checks without logging production secrets. If no ID exists because a WAF blocked the request before the app, check the gateway/WAF event ID, timestamp, route, and network source per policy.

### 15.3. Runbook for Investigating a Request ID Changed Across Hops

1. Determine whether the ID was self-asserted by the client or issued by trusted server ingress.
2. Compare the response `X-Request-ID` with the gateway ingress `request_id`.
3. Verify the gateway stripped incoming `X-Request-ID` and internal identity headers prior to routing.
4. Check whether service→service propagation uses an authenticated mTLS peer or verified assertion binding.
5. Check whether the backend minted a new ID because it did not trust upstream; if so, correlate using `gateway_request_id` **after** authentication.
6. Inspect header coalescing/duplicates across HTTP/1.1, HTTP/2, and routing layers.
7. Review access logs before/after HMAC alongside `authn/authorization/idempotency` mappings.
8. Check for leaked/empty MDC across async flows or thread reuse; never assume raw headers are authoritative.
9. Check for sampled/dropped logs, JSON encoder schema mismatches, collector backlogs, and clock skew.
10. Fix the trust boundary and add regression tests; never ask clients for secrets or bypass HMAC to "make debugging easier."

---

## 16. Request-ID Logging Test Matrix for HTTP HMAC (90 Scenarios)

The matrix below emphasizes **accurate correlation**, **identity verified at the right time**, **zero sensitive data leakage**, and **no context leakage across requests**. Split tests by layer: Java/Servlet filter, Spring Security HMAC integration, gateway HTTP traffic, distributed tracing/collector, and multi-instance operations.

| # | Scenario | Expected Result |
| --- | --- | --- |
| 1 | Public request sends no `X-Request-ID`. | Gateway/server mints UUIDv4, returns response header, logs events with same ID. |
| 2 | Client sends `X-Request-ID: forged-1`. | Not echoed as trusted ID; fresh server ID minted. |
| 3 | Client sends syntactically valid UUIDv4. | Server still mints its own ID per server-owned policy. |
| 4 | Client sends two `X-Request-ID` headers. | Stripped/replaced at ingress; neither first nor last chosen as authoritative. |
| 5 | Client sends ID with CRLF forging log lines. | Rejected at HTTP ingress or raw header never logged. |
| 6 | Client sends ID with Unicode RTL/homoglyphs. | Never placed in trusted logs/MDC; replaced by sanitized server ID. |
| 7 | Client sends excessively long ID. | Ingress limits apply; never logged or stored raw. |
| 8 | Client sends `X-Request-ID` with mixed upper/lowercase field names. | Names are case-insensitive; caller cannot create two trusted identities. |
| 9 | Caller sends ID containing tenant/email/order number. | Not used as server ID; does not act as PII tracker. |
| 10 | One million requests from multiple clients. | IDs are well distributed, storage/metrics bounded, zero collisions in test set. |
| 11 | Two sequential requests on the same Servlet worker thread. | Different IDs; MDC never leaks from prior request. |
| 12 | Two concurrent requests on two threads. | Each request gets its own ID; no cross-contamination. |
| 13 | Downstream filter throws an exception. | `finally` restores MDC; error pipeline gets ID per policy. |
| 14 | Outer logging context already had an MDC key before the filter. | Filter restores previous value after the request. |
| 15 | `MDC` had no key before the request. | Key is removed after the request. |
| 16 | Nested filter accidentally reuses `request_id`. | Review/priority guard catches it; trusted ID is not silently overwritten. |
| 17 | Filter is registered twice. | Regression catches double invocation/overwriting; registration fixed. |
| 18 | HMAC filter rejects with 401 before controller. | Response still has server ID; audit rejection carries same ID. |
| 19 | Malformed method/headers rejected 400 in HMAC filter. | Has ID if past request-ID filter; no verified principal. |
| 20 | Body exceeds limit, returns 413 in Servlet filter. | Has ID if request-ID filter ran; body not logged. |
| 21 | Credential registry/Vault timeout 503. | Has ID, event `reason=VERIFIER_UNAVAILABLE`, `secretRef` not logged. |
| 22 | TLS handshake fails before HTTP/application. | WAF/gateway event ID at that layer; no fabricated app request ID. |
| 23 | WAF drops before Servlet container. | WAF-generated correlation/audit; app logs may not exist. |
| 24 | Client receives 401 without HMAC debug details. | Only generic error + safe request ID. |
| 25 | Downstream controller overwrites response `X-Request-ID`. | Contract regression catches it, ensuring consistent response ID. |
| 26 | Async error dispatch loses MDC. | Request attribute/propagation strategy supplies ID per policy; no arbitrary new ID. |
| 27 | Servlet `Callable` hops to a worker thread. | Explicit context propagation; never uses stale MDC. |
| 28 | Async worker is cancelled/times out. | Scoped `finally` clears/restores; request A does not leak to task B. |
| 29 | `CompletableFuture` continues after HTTP response. | Keeps `origin_request_id` with provenance; issues separate processing ID. |
| 30 | Reactor pipeline switches schedulers repeatedly. | Reactor Context/tracing instrumentation keeps ID; does not rely on naive MDC. |
| 31 | WebFlux `WebFilter` mints ID at trusted ingress. | Response/attributes accurate; raw client header stripped. |
| 32 | Gateway `GlobalFilter` runs after path rewrite. | Request ID remains valid; HMAC canonical signing handles original target separately. |
| 33 | Gateway route does not match, returns 404. | ID from ingress boundary if filter ran; not forwarded. |
| 34 | Gateway retries backend twice for one inbound request. | One external request ID; separate upstream attempt/span IDs. |
| 35 | Client retries entire HTTP request a second time. | New external request ID; business `Idempotency-Key` preserved. |
| 36 | Client retries but resends old nonce/signature. | Replay rejected, with a new server request ID for investigation. |
| 37 | Legitimate retry with new nonce + same idem key. | Two distinct request IDs, one business operation ID. |
| 38 | Key rotation K1→K2 mid-retry. | Different request IDs; principal/tenant/business operation correlation intact. |
| 39 | Client uses request ID as `X-Nonce`. | Test/protocol review catches semantic confusion; client-signed nonce must be single-use. |
| 40 | Business layer uses request ID as `Idempotency-Key`. | Design test catches duplicate side effects across retries. |
| 41 | HMAC signer adds gateway-created `X-Request-ID` to signed headers. | Contract fails; signer cannot sign a value the server has not minted yet. |
| 42 | Client sends signed `X-Client-Request-ID` under contract B. | Gateway verifies client correlation integrity while still minting a separate server request ID. |
| 43 | Gateway alters signed client correlation post-signing. | HMAC mismatch because the field is covered. |
| 44 | Proxy rewrites `Host/path` post-signing. | HMAC mismatch per contract; request ID does not fix signature. |
| 45 | Proxy/Servlet see different duplicate signed `X-Key-Id` values. | Reject canonical ambiguity before business logic; log server ID. |
| 46 | Raw `X-Key-Id` unknown. | Log generic authn reason with request ID; assign no principal. |
| 47 | Key ID appears to belong to tenant A but signature is wrong. | Never log tenant A as verified tenant. |
| 48 | Raw HMAC tag valid but credential `REVOKED`. | Authn REJECTED event, no `principal_verified=true`. |
| 49 | Valid HMAC but stale timestamp. | Authn REJECTED event, same request ID, no principal. |
| 50 | Valid HMAC but nonce already claimed. | Replay reason logged, fresh request ID for replay attempt; no business effect. |
| 51 | Valid HMAC, fresh nonce, sufficient authority. | Authn ACCEPTED event with verified principal/tenant + request ID. |
| 52 | Authn passes but missing `payments:create`. | Separate authz DENIED event, 403, same request ID. |
| 53 | Principal A validly signs request targeting tenant B. | Authn may ACCEPT, resource authz DENY; target B not logged as verified grant. |
| 54 | DB resource row belongs to tenant B, path says tenant A. | Business deny; audit shows principal A + target category without leaking row B. |
| 55 | Verify fails due to unavailable nonce store. | 503, no business effect, no false ACCEPT event. |
| 56 | Nonce store failover returns ambiguous claim. | Payment not created; event `category=UNAVAILABLE` with request ID. |
| 57 | Both upstream gateway and backend claim nonce. | Detect false replay via logs; fix authoritative claim point. |
| 58 | Gateway issues assertion containing signed `request_id` claim. | Backend verifies assertion and links ID with verified provenance. |
| 59 | Internet caller sends fake `X-Gateway-Assertion`. | Stripped/rejected; request ID inside fake assertion never treated as trusted. |
| 60 | Gateway assertion has valid signature but wrong audience. | Backend rejects; does not link principal from wrong-audience token. |
| 61 | Expired assertion. | Backend rejects; request ID cannot bypass token expiry. |
| 62 | Direct access to backend bypassing gateway. | Network/identity policy denies; local ID minted if investigation needed. |
| 63 | Backend receives both trusted gateway ID and local backend ID. | Correlated with explicit source labels; two namespaces never mixed. |
| 64 | JWT/Traceparent from Internet shares request ID of another tenant. | Never turned into principal or resource permission. |
| 65 | Client-controlled `traceparent`, sampling off. | Security audit events still carry server request ID. |
| 66 | Trace has multiple spans and HTTP requests. | Shared Trace ID may be valid; request IDs follow independent attempts. |
| 67 | Trace baggage contains secret/token. | Raw baggage never logged/exported; sanitized per policy. |
| 68 | Log pattern/JSON encoder changes between gateway and backend. | Schema contract preserves `request_id` and event fields. |
| 69 | Logger calls `addKeyValue` but backend pattern omits `%kvp`. | Integration test catches missing structured fields; encoder fixed. |
| 70 | Exception message contains Vault path/token. | Never logged directly in public events; sanitized/handled internally under control. |
| 71 | Appender receives raw request headers on authn reject. | Security test fails; enforce allowlist fields, no raw body/signature. |
| 72 | `request_id` placed in Prometheus label. | Cardinality test fails; remove ID from metric dimensions. |
| 73 | Raw client keyId/tenant placed in metric labels. | Reject/normalize labels; prevent attacker cardinality explosion. |
| 74 | Security logs dropped due to collector queue overload. | Monitoring/alerting and durable queue/fail policy per audit requirements. |
| 75 | Event delivery unencrypted or collector unauthenticated. | Security control fails; enable TLS/mTLS/ACL. |
| 76 | Operator without tenant B scope queries B's request ID. | Access denied; search attempt audited. |
| 77 | Support sees request ID in tenant A ticket. | Sees only sanitized tenant-A events with proper authz. |
| 78 | Request ID exposed in public response. | Cannot be used as bearer credential/resource-access token. |
| 79 | System-minted request ID embeds email/tenant ID. | Privacy policy fails; use opaque random UUIDv4. |
| 80 | Logs contain full HMAC signature, expected tag, or `secretRef`. | DLP/security regression fails; redact/drop fields. |
| 81 | Log UTC clocks skew across two regions. | Monitor NTP/skew; never infer temporal order from request ID. |
| 82 | Idempotency key reused after business timeout. | Search multiple request IDs via authorized business operation ID. |
| 83 | PSP committed but backend response lost. | Audit timeline joins request ID with durable payment/outbox ID; no duplicate. |
| 84 | Gateway body rewrite causes HMAC mismatch. | Request ID queries both ingress/proxy and authn decision without logging body. |
| 85 | HTTP/1.1→HTTP/2 field casing/rewrite. | Correlation ID preserved; HMAC signing bytes still follow protocol. |
| 86 | Error dispatch creates a second request ID. | Integration test catches it; original attempt's ID retained per policy. |
| 87 | Spring Security filter order shifts on upgrade. | Request-ID filter stays ahead of HMAC rejection and MDC cleanup remains intact. |
| 88 | OpenTelemetry SDK changes trace/span field mapping. | Independent request ID field still logged; schema tests pass. |
| 89 | Key compromised; operator revokes k1 and investigates attempts. | Request IDs + credential revision/revoke events linked via authorized audit. |
| 90 | Logging/secret/replay dependencies all undergo chaos testing. | No fail-open authentication; critical events audited per resilience policy. |

### 16.1. Non-Negotiable Assertion Matrix

Testing only `response.getHeader("X-Request-ID") != null` **is not sufficient**. Invariants to assert:

- Server ID **differs** from any raw value sent by an attacker and matches grammar/length/version/entropy policy.
- Response header, request attribute, and structured security events share the **same ID** for a synchronous request.
- Invalid-HMAC requests still carry a request ID, have **no verified principal**, and trigger zero controller/business side effects.
- Valid-HMAC-but-403 requests emit **two separate events** (`authn ACCEPTED` and `authz DENIED`) with the same request ID.
- A client retry receives a new ID; the idempotency/business operation ID matches the intent.
- After a request finishes, `MDC` returns to its pre-filter state, including along exceptional paths.
- Sensitive data **never** enters logs, metrics, or error responses.
- Querying logs by request ID requires **log-viewer authorization**, not mere possession of the ID.
- Gateway/backend correlation is established **after** verifying gateway assertion provenance.
- Multi-node/async/tracing behavior never implicitly relies on thread-local state or raw forwarded headers.

## 17. Checklist for Request-ID Logging in HMAC

### Ingress and Request ID Generation

- [ ] Define explicitly whether request ID is **per-inbound-HTTP-attempt server-owned** or another model; never conflate with trace/nonce/idempotency.
- [ ] Trusted public gateway/server mints an opaque random ID (UUIDv4 or equivalent) without embedding email/tenant/key.
- [ ] Strip/ignore raw `X-Request-ID` from the Internet; if retaining client correlation, use a separate bounded, validated field labeled untrusted.
- [ ] Enforce a strict single-value policy on forwarded internal headers; reject HTTP parser ambiguities at the edge.
- [ ] Set response `X-Request-ID` upon app entry; test 400/401/403/413/503.
- [ ] Document that failures occurring **before the Java filter** are ID'd and logged by the gateway/WAF.
- [ ] Do not include gateway-generated IDs in canonical client HMAC signing input.
- [ ] If client-signed correlation IDs are needed, version the signing contract and keep the **server request ID separate**.

### Spring Security / Java Integration

- [ ] Register `RequestIdFilter` **once** at the Servlet boundary before HMAC, or adopt another reviewed model.
- [ ] Never let a filter auto-register in the container while also adding it to the Spring Security chain.
- [ ] Request attributes and MDC hold the server-generated ID, never raw headers.
- [ ] A request header wrapper overrides `X-Request-ID` in downstream Servlets so controllers never log raw spoofed headers.
- [ ] Restore/clear `MDC` in `finally` on synchronous requests, covering exception paths.
- [ ] Async/WebFlux use proper context propagation; never assume ThreadLocal propagates automatically.
- [ ] HMAC verifier audits `ACCEPTED` **only after** key state, HMAC, timestamp, and atomic nonce pass.
- [ ] Never assign principal/tenant from claimed key ID/path/header prior to authentication.
- [ ] Authorization and idempotency emit distinct events using the same request ID but different stage/outcome.

### Logs, Metrics, Privacy

- [ ] Schema is versioned; event names and reason codes are server-defined enums/fixed values.
- [ ] Structured JSON/kvp encoder is tested; do not rely solely on default SLF4J formatting.
- [ ] Never log shared secrets, raw/expected HMACs, bearer tokens, gateway assertion JWTs, or sensitive bodies.
- [ ] Route templates replace full raw paths/queries where unneeded; principal/tenant/credential IDs are masked per role/policy.
- [ ] Never place request ID in Prometheus/OTel aggregate metric labels.
- [ ] Sampling/aggregation does not drop critical security audit events required by organizational policy.
- [ ] Collector/transport are secured; retention/access control/immutability match the threat model.
- [ ] Support lookups by request ID **require authentication and tenant authorization**, with viewer auditing.
- [ ] Monitor clock skew, data loss, malformed schemas, oversized log records, and log backpressure.

### Gateway/Backend and Operations

- [ ] Trusted gateway strips raw spoofed IDs and internal assertion headers from the Internet.
- [ ] Backend accepts forwarded correlation only from an authenticated gateway peer/verified assertion.
- [ ] If the backend cannot verify upstream provenance, it mints a local ID and links post-verification.
- [ ] Request ID is never used in place of HMAC nonce, Idempotency-Key, key ID, JWT `jti`, or trace ID.
- [ ] Client retries generate new request IDs and new signed nonces with the same business intent key.
- [ ] Multi-hop logs include `request_id`, `trace_id`, `span_id`, and `upstream_attempt_no` as appropriate.
- [ ] Direct-to-backend routes never trust raw `X-Verified-Principal` or raw request ID for auth.
- [ ] Test real gateway HTTP/1.1/HTTP/2, route rewrites, and duplicate headers.
- [ ] On-call runbooks for 401/403/503 triage never ask customers to send secrets/signatures/bodies.
- [ ] When upgrading Spring Security/Gateway/tracing libraries, run the ID/response/MDC/trace regression suite.

---

## 18. Hands-On Exercises

### Exercise A — Generate Request ID at the Right Trust Boundary

Deploy `RequestIdFilter` at Servlet ingress and send three requests: no ID, ID `attacker-123`, and a client-chosen syntactically valid UUIDv4.

**Pass Criteria:** All three responses carry a **new server-generated UUIDv4**, the controller sees the same server ID in request attribute/MDC, and raw client IDs never replace the ID in security logs.

### Exercise B — 401 Before Controller Still Has an ID

Build an HMAC-only `SecurityFilterChain` with a custom authentication filter. Send a request missing `X-Signature` or with an invalid HMAC.

**Pass Criteria:** Returns a generic 401 with `X-Request-ID`; controller is never called; security log records `request_id` and `outcome=REJECTED` with **no verified principal**.

### Exercise C — Log Injection and Duplicate Headers

Send `X-Request-ID` containing CRLF, tabs, Unicode RTL, overly long strings, and duplicate header fields (via HTTP transport tests). Inspect gateway, Servlet filter, JSON log encoder, and error responses.

**Pass Criteria:** Raw input cannot forge audit lines, inflate metric cardinality, or alter the server ID; HTTP parsers may reject before the Java filter and must produce WAF/gateway logs at that layer.

### Exercise D — Valid HMAC but 403

Client merchant A holds a valid key and signs a request targeting tenant B. HMAC passes, but resource permissions fail.

**Pass Criteria:** Emits `authn ACCEPTED` (verified principal A) and `authz DENIED` sharing the request ID; never logs tenant B as a verified grant for A; zero payment side effects.

### Exercise E — Nonce and Idempotency-Key Across Retries

Simulate the first request committing a payment while the response is lost. The client retries with a new nonce/timestamp/signature and the same `Idempotency-Key`, optionally rotating key k1→k2 mid-retry.

**Pass Criteria:** Two distinct request IDs, two HMAC attempts with distinct nonces, one business operation/payment ID; service returns prior outcome without double-charging.

### Exercise F — MDC Never Leaks Across Thread Reuse or Exceptions

Use `MockMvc`, an executor with a small worker-thread pool, and a handler that throws an exception. Inspect MDC before, during, and after the request.

**Pass Criteria:** `MDC.get("request_id")` inside the handler matches the request; after the request, prior state is restored; another task never inherits the old request's ID.

### Exercise G — WebFlux Reactor Context

Put request ID into `ServerWebExchange.attributes` and Reactor `Context`, running a body publisher across multiple schedulers.

**Pass Criteria:** Log instrumentation/tracing reads the right ID from context on every signal; never uses naive `MDC.put` on the event loop or copies raw authentication headers as identity.

### Exercise H — Gateway Signed Assertion

Gateway mints `X-Request-ID` and a signed internal assertion containing the `request_id` claim, `iss`, `aud`, `exp`, and request binding. Backend verifies the assertion via mTLS/allowed issuer.

**Pass Criteria:** Clients cannot supply their own `X-Request-ID`/`X-Gateway-Assertion` to become a principal; backend links ID only from the verified claim post-trust validation and still enforces resource authorization.

### Exercise I — Authorized Log Search

Build an internal endpoint searching security events by request ID with a support role scoped to tenant A. Attempt to query a tenant B ID and a fake UUID of matching grammar.

**Pass Criteria:** Tenant-B lookup is denied/masked, viewer access is audited, request ID cannot act as a bearer token, and query results are redacted per role.

### Exercise J — Metrics & Sampling

Generate 100,000 synthetic request IDs. Compare memory/time-series counts between using a `request_id` label versus using only `service/route/reason` (all fixed/bounded values).

**Pass Criteria:** Zero `request_id` labels in aggregate metrics; security-critical audit events retain lookup IDs per retention policy without turning log collection into a DoS vector.

### Exercise K — 401 Incident After Gateway Rewrite

Reconfigure the gateway so external Host/path differ from internal Host/path. The client signs the canonical external target while the backend verifies the internal target. Trace via server request ID and public fixtures.

**Pass Criteria:** Identify the signed-byte mismatch using logs/test fixtures; fix the trust boundary/canonical request—**never** drop path, body, or nonce signing to silence the 401.

## 19. Self-Check Questions

**Q1.** What is a Request ID in HTTP HMAC?

*Answer:* A correlation identifier used to join records for a single HTTP request/attempt. It is neither cryptographic authentication proof, an authorization grant, nor a secret token.

**Q2.** Why must the request ID be created **before** the HMAC filter?

*Answer:* So requests with missing/invalid signatures, stale timestamps, replays, or verifier outages still carry a lookup ID in logs and responses even when no trusted principal exists.

**Q3.** Can a client-supplied raw `X-Request-ID` be used as the trusted request ID?

*Answer:* Not under a server-owned policy. Clients can spoof, inject, or collide IDs. The gateway mints its own ID; if client correlation is desired, store it in a separate field with validation and an untrusted label.

**Q4.** Does `UUID.randomUUID()` create an identity or secret?

*Answer:* It creates a random UUIDv4 for correlation; it does not prove user identity or credential ownership and never replaces authentication/authorization.

**Q5.** Can request ID replace the HMAC nonce?

*Answer:* No. A nonce must be client-signed, scoped to a credential, and claimed atomically; a request ID may be server-generated post-signing and does not represent a single-use cryptographic attempt.

**Q6.** Can request ID replace `Idempotency-Key`?

*Answer:* No. Each HTTP retry typically gets a fresh request ID, whereas `Idempotency-Key` must remain stable across the same business intent to avoid duplicate side effects.

**Q7.** How do key ID and credential ID differ?

*Answer:* `X-Key-Id` is an untrusted selector sent by the caller; credential ID is the trusted registry identity, typically stable for a credential across its lifecycle and logged as verified only after authentication passes.

**Q8.** Must request ID always equal trace ID?

*Answer:* No. A trace ID can span multiple requests and spans; a request ID typically tracks one ingress attempt. Log both fields when available for correlation.

**Q9.** Does a client-sent `traceparent` prove the caller is authenticated?

*Answer:* No. Trace context is for observability and can be influenced by remote clients per propagation policy; never use it as identity proof.

**Q10.** If a client holds an HMAC secret and signs a client correlation header, does that ID become a server-issued audit ID?

*Answer:* No. HMAC protects the integrity of a **client-chosen field**, not server identity or uniqueness; a separate server request ID is still required.

**Q11.** Why not log the raw HMAC signature to debug a 401?

*Answer:* Risk of leaking credential/proof material, replay, or sensitive associations; use fixed reason codes, request IDs, and public golden fixtures instead.

**Q12.** When HMAC fails, can `principalId` from `X-Key-Id` be filled into the audit event?

*Answer:* No. Key ID does not prove the sender possesses the secret; principal/tenant are trusted only after full HMAC, credential state, freshness, and nonce checks pass.

**Q13.** How should a valid HMAC where the principal lacks permission for tenant B be logged?

*Answer:* Authn `ACCEPTED` with verified principal A, authz `DENIED` on requested resource/tenant B per policy, sharing the same server request ID; do not report authentication failure.

**Q14.** Why is `MDC` useful in Spring MVC?

*Answer:* It automatically attaches request ID to synchronous log statements on the same thread, provided it is cleaned up/restored to avoid leaking to other requests.

**Q15.** Is `MDC.remove` in `finally` sufficient if an MDC value already existed before the request?

*Answer:* It could wipe out outer instrumentation context. The safe pattern saves the prior value and restores or removes it according to that prior state.

**Q16.** Does `OncePerRequestFilter` guarantee the same request ID across all async/error dispatches?

*Answer:* Not automatically. Behavior depends on dispatcher types, filter registration, and lifecycle; use request attributes/propagation policies and verify with real tests.

**Q17.** Should the entire `SecurityContext` be passed to a background task just to log the request ID?

*Answer:* No. Pass typed immutable correlation metadata or an allowlisted propagation API; security context and authorization must be handled separately.

**Q18.** In WebFlux, does calling `MDC.put` at the start of a reactive pipeline propagate across all schedulers?

*Answer:* No. Use Reactor Context and properly configured Micrometer/tracing context propagation; never rely on ThreadLocal persisting across async operators.

**Q19.** Why might `X-Request-ID` change across reverse proxies?

*Answer:* Some proxies mint or overwrite correlation IDs. Define an authoritative ingress boundary and hop propagation contract; never infer provenance from header names alone.

**Q20.** When should a backend trust `X-Request-ID` from a gateway?

*Answer:* When upstream is an authenticated trusted gateway, headers were stripped/overwritten per policy, and/or the ID is bound inside a signed identity assertion verified by the backend.

**Q21.** Does a request ID inside a signed JWT gateway assertion grant resource permissions?

*Answer:* No. It is merely integrity-bound correlation metadata; the backend still checks issuer/audience/expiry/peer, method/body binding, principal grants, and resource ownership.

**Q22.** Why should log reason codes be a fixed enum?

*Answer:* It mitigates log injection, bounds cardinality, stabilizes alerts/schemas, and avoids logging raw exception messages containing secrets.

**Q23.** Does SLF4J `addKeyValue` automatically write JSON logs?

*Answer:* Not necessarily. It attaches key-value pairs to the event; output format depends on Logback/encoder/collector configuration. Verify the structured schema in integration tests.

**Q24.** Why not place request ID in a Prometheus metric label?

*Answer:* Every request ID is nearly unique, causing massive time-series cardinality. Keep IDs in logs/traces and use only bounded labels in aggregate metrics.

**Q25.** If a response is lost after payment commit, will a new request ID cause a duplicate payment?

*Answer:* Request ID does not drive business logic. The retry must sign a fresh nonce/timestamp while reusing the same `Idempotency-Key`, and backend durable idempotency returns the prior payment.

**Q26.** When the nonce store times out, should the logger record ACCEPTED or REJECTED?

*Answer:* Validity cannot be proven => fail closed, log `REJECTED`/`UNAVAILABLE`, return 503 per contract, and trigger no business effects.

**Q27.** If a WAF rejects a request before the Servlet container, why didn't the Java filter generate a request ID?

*Answer:* Because the request never entered the application. The WAF/gateway needs its own event/correlation ID at that trust boundary; never assume all HTTP/TLS failures hit the Servlet filter.

**Q28.** If a request ID appears in a ticket, may support view all associated logs?

*Answer:* Only if the support agent is authenticated/authorized for that tenant/role and data is properly redacted per policy; request ID is not an access grant.

**Q29.** Does a request ID prove audit logs have not been tampered with?

*Answer:* No. That requires authenticated log transport, storage ACLs/immutability, retention, and tamper-evident mechanisms matching the threat model.

**Q30.** When a trace is sampled off, should security audits be skipped because there is no span?

*Answer:* No. Critical audit events require independent coverage or dedicated policy; request ID still correlates existing events.

**Q31.** What is the common bug when registering `RequestIdFilter` both as `@Component` and via `FilterRegistrationBean`?

*Answer:* It can cause double registration or inconsistent ordering; register it in one controlled way and test the actual filter chain.

**Q32.** Does logging replace tenant/resource authorization checks?

*Answer:* No. Logging only records decisions; authorization must reject cross-tenant attempts **before any business side effect**, even when HMAC is valid.

**Q33.** If a client sends an overly long ID, should it be truncated and treated as trusted?

*Answer:* No. Truncation can cause collisions and ambiguous logs. Under a server-owned policy, discard raw input and mint a random ID; for optional client IDs, reject/validate before storing in an untrusted field.

**Q34.** Does a request ID log carry exact chronological order?

*Answer:* Random IDs do not encode time. Store UTC timestamps, monotonic elapsed times, and trace/span/operation relationships; monitor clock skew.

**Q35.** What is the most important invariant of request-ID logging in HMAC?

*Answer:* A **server-controlled correlation ID** created prior to authentication, propagated with provenance, and logged alongside stage outcomes **without** serving as authn/authz/replay/idempotency proof and **without** leaking secrets or request context across tenants/threads.

---

## References

The following documents serve as implementation references. Header names and log schemas in this lesson are **illustrative contracts**, not a mandatory request-ID protocol for every gateway product.

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): request fields, status codes, HTTP authentication, and message semantics.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): HTTP framing/headers and parser differential risks.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): header name/value rules and transport mapping.
- [RFC 4122 — UUID](https://www.rfc-editor.org/rfc/rfc4122): historical UUID version semantics; see also RFC 9562 for current updates.
- [RFC 9562 — Universally Unique IDentifiers](https://www.rfc-editor.org/rfc/rfc9562): UUIDv4 uniqueness/entropy representation and UUID variants.
- [W3C Trace Context](https://www.w3.org/TR/trace-context/): `traceparent`, `tracestate`, trace/span IDs, and propagation contract.
- [W3C Baggage](https://www.w3.org/TR/baggage/): baggage propagation and distinction from authenticated identity.
- [Spring Framework — OncePerRequestFilter Javadoc](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/filter/OncePerRequestFilter.html): request dispatchers and filter lifecycle.
- [Spring Boot — Servlet Filters](https://docs.spring.io/spring-boot/reference/web/servlet.html): filter registration/order and Boot Servlet integration.
- [Spring Framework — WebFlux](https://docs.spring.io/spring-framework/reference/web/webflux.html): reactive request lifecycle, WebFilter/Reactive Context.
- [Spring Security — Servlet Architecture](https://docs.spring.io/spring-security/reference/servlet/architecture.html): filter ordering, Spring Security chain, and context.
- [Spring Security — Authentication Architecture](https://docs.spring.io/spring-security/reference/servlet/authentication/architecture.html): `SecurityContextHolder`, `Authentication`, and verified principal.
- [Spring Security — Authorize HTTP Requests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html): separating authentication from authorization.
- [Spring Security — Reactive Architecture](https://docs.spring.io/spring-security/reference/reactive/architecture.html): `SecurityWebFilterChain` and WebFlux security.
- [Spring Cloud Gateway — Reference](https://docs.spring.io/spring-cloud-gateway/reference/): route filters, gateway order, and proxy behavior.
- [SLF4J — MDC Manual](https://www.slf4j.org/manual.html): logging facade, MDC, and structured key-value API.
- [Logback — MDC](https://logback.qos.ch/manual/mdc.html): per-thread mapped diagnostic context, cleanup, and log pattern integration.
- [Logback — Layouts](https://logback.qos.ch/manual/layouts.html): patterns/`%kvp`/`%X` and structured field rendering.
- [Project Reactor — Context](https://projectreactor.io/docs/core/release/reference/advancedFeatures/context.html): per-subscriber context propagation.
- [Micrometer Context Propagation](https://docs.micrometer.io/context-propagation/reference/): ThreadLocal/Reactor context integration.
- [OpenTelemetry — Context](https://opentelemetry.io/docs/concepts/context-propagation/): trace context and service-to-service propagation.
- [OpenTelemetry — Logs](https://opentelemetry.io/docs/specs/otel/logs/data-model/): log record structure, trace/span correlations, and semantic resource attributes.
- [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): log event design, injection defense, privacy, and transport.
- [OWASP — REST Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html): API authentication and secret protection.
- [OWASP — Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): least privilege and per-resource authorization.
- [RFC 2104 — HMAC](https://www.rfc-editor.org/rfc/rfc2104): keyed message authentication (distinct from request correlation ID).
- [RFC 4231 — HMAC-SHA2 Test Vectors](https://www.rfc-editor.org/rfc/rfc4231): verifying the `HmacSHA256` primitive independently of logs.
- [RFC 9421 — HTTP Message Signatures](https://www.rfc-editor.org/rfc/rfc9421): covered components and signed input boundaries.
- [Oracle Java SE 17 — UUID](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/UUID.html): `randomUUID()` generating type-4 UUIDs.
- [Oracle Java SE 17 — SecureRandom](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/security/SecureRandom.html): CSPRNG entropy source in Java.

**Key Takeaway:** In HTTP HMAC, **a request ID is for observability, not authentication**. Generate an `X-Request-ID` issued by **trusted ingress** before HMAC verification, replacing potentially spoofed client values; bind the ID to request attribute/MDC/Reactor Context and clean up context per lifecycle. Log authentication, replay, authorization, and business idempotency events with **the same server-controlled ID**, attaching verified principal/tenant **only after** credential, signature, signed timestamp, and atomic nonce pass. When forwarding to a backend, verify gateway origin and assertion rather than trusting raw headers; never use request ID as HMAC nonce, `Idempotency-Key`, trace ID, key ID, or bearer authorization token. Never log secrets, expected signatures, or raw tokens/bodies; never put request ID into metric labels; and **keep logging structured, access-controlled, and testable even when requests are rejected**.
