# Why Batching Does Not Fit

**Problem statement:** An OAuth 2.0 system using **opaque access tokens** receives 20,000 API requests per second. On each cache miss, the **Resource Server (RS)** must verify the token with the **Authorization Server (AS)** via the **token introspection (RFC 7662)** endpoint. As load increases, the development team proposes: "batch 50 tokens together, send one introspection call, return an `active` array; that way the number of HTTP requests drops by 50x."

That argument sounds right in terms of network call count, but there are two fundamental problems:

1. **RFC 7662 defines one token per introspection request/response**, and does not define a universal multi-token batch format. A request has `token` as the single token being queried; the response has `active` for that token. Sending a `tokens[]` array or multiple `token` fields does not mean an RFC 7662-compliant AS has to understand it.
2. Even if both the AS and RS support a **private batch extension**, queueing tokens to batch them can increase **tail latency**, cause **head-of-line blocking**, make error classification harder, leak metadata across callers/tenants/issuers, cause retries to amplify load, and delay decisions to reject revoked tokens.

The lesson **"Why Batching Does Not Fit"** belongs to the **Performance** chapter of the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module. Its focus is **when batching opaque token introspection does not fit**, why, how to evaluate performance with evidence, and the safe alternatives: **connection pooling, HTTP/2 multiplexing when supported, bounded-TTL caching, single-flight on the same token, bounded concurrency, backpressure, reducing redundant requests, retry control, and fan-out architecture**. All optimizations must preserve **scope, audience, expiration, issuer, tenant context, revocation, and fail-closed behavior**.

Examples use RFC 6749/6750/7662/7009, Java 17+, Spring Boot 3.x, Spring Security 6.x, REST, WebFlux, and distributed systems. Class/constructor/configuration names may vary by version; code examples explain principles rather than guaranteeing verbatim execution in every project. Tokens, URLs, and credentials are all **synthetic**.

> **Rule of thumb:** Do not build a "batch introspection" mechanism just to reduce the number of outbound HTTP calls without proving the AS has a compatible extension contract and without measuring **authentication decision p95/p99**, revocation freshness, per-token access rights, and error behavior. **Prioritize optimizing the RFC 7662 single-token introspection flow first.**

## 1. The real issue: what does per-token authentication cost?

In the standard flow, a client sends a Bearer token T when calling a protected resource:

```http
GET /api/orders HTTP/1.1
Host: api.orders.example
Authorization: Bearer opq_SYNTHETIC_ACCESS_TOKEN
```

If there is no valid verified cache entry, the RS calls the AS:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example
Authorization: Basic <SYNTHETIC_RS_CLIENT_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opq_SYNTHETIC_ACCESS_TOKEN&token_type_hint=access_token
```

The AS responds:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "active": true,
  "scope": "orders.read",
  "aud": "https://api.orders.example",
  "client_id": "synthetic-client",
  "exp": 1893456000
}
```

This is a **single-token contract**. `active:true` is only part of validation: the RS must further verify resource/audience, expiration, issuer/profile, scopes, holder binding, and tenant/domain policies as applicable. `active:false` can also be returned by the AS in an HTTP 200 response.

### 1.1. Why does each call have a cost?

A network call can include:

- Waiting for a connection pool slot.
- DNS/TCP/TLS if a connection is not yet established.
- HTTP serialization and round-trip time (RTT).
- AS caller authentication and rate limiting.
- AS token locator lookup, tenant routing, DB/KMS/cache.
- Building and sending introspection metadata.
- JSON parsing and creating a Spring Authentication.
- Scope/audience/expiration validation.
- Metrics/traces and cache write.

If the RS uses connection pooling with keep-alive, **not every call pays the TCP/TLS handshake cost**. Therefore, "batching reduces TLS overhead by n times" may be a false assumption from the start.

### 1.2. Where is the actual bottleneck?

```mermaid
flowchart LR
    CLIENT["Clients"] --> RS["Resource Server"]
    RS --> CACHE{"Fresh token cache?"}
    CACHE -->|Hit| AUTH["Route & domain authorization"]
    CACHE -->|Miss| POOL["HTTP client pool / bounded concurrency"]
    POOL --> AS["RFC 7662 AS introspection"]
    AS --> STORE["AS token store"]
    AS --> POOL
    POOL --> AUTH
    AUTH --> API["Protected operation"]
```

The bottleneck can lie in **RS pool acquire**, **network**, **AS database**, **caller quotas**, or **stale cache/revocation events**. A batch wrapper does not automatically eliminate n AS DB lookups; it may just turn n HTTP requests into one request containing n DB lookups, and then create a new queue.

## 2. RFC 7662 has no standard batch introspection

RFC 7662 defines an endpoint that accepts **one** required parameter `token` (the token to introspect), and an optional `token_type_hint`. The JSON response has a Boolean `active` property for the queried token, along with optional metadata such as `scope`, `client_id`, `sub`, `aud`, `exp`.

**There is no standard batch format such as:**

```http
POST /oauth2/introspect HTTP/1.1
Content-Type: application/json

{
  "tokens": ["opq_T1", "opq_T2", "opq_T3"]
}
```

Nor is there a standard batch response:

```json
{
  "results": [
    {"token": "opq_T1", "active": true},
    {"token": "opq_T2", "active": false}
  ]
}
```

The two examples above are **counterexamples for the wire contract**: they are not RFC 7662 and should not be copied into a public API and called "standard OAuth introspection". In particular, responses that echo raw tokens increase logging/leakage risk.

### 2.1. What about multiple `token` parameters?

```http
POST /oauth2/introspect HTTP/1.1
Content-Type: application/x-www-form-urlencoded

token=opq_T1&token=opq_T2&token=opq_T3
```

This is **not** an RFC 7662 batch contract. How frameworks parse duplicate form fields can vary: picking the first/last value, returning 400, or rejecting on validation. Do not rely on accidental behavior to "verify multiple tokens".

### 2.2. Can an AS define a vendor extension?

An AS/vendor **may intentionally provide a dedicated endpoint** such as `/introspect/batch` under a **private protocol**. However, that requires a dedicated design contract, conformance tests, security review, and deployment commitment from both RS and AS. **Do not assume Spring Security or every AS supports it.**

### 2.3. Token exchange is not batch introspection

**RFC 8693 Token Exchange** allows an AS to issue a new token based on subject/actor tokens and policy; it is not "send a list of 50 access tokens so the AS returns 50 `active` values". Similarly, **RFC 7009 Revocation** is a token/grant revocation procedure, and does not provide batch introspection for RS.

### 2.4. Token format does not change the HTTP contract

A JWT can have its signature verified offline when the profile permits; an opaque token usually requires introspection. A JWT sent to RFC 7662 is still **one token being introspected**, and does not turn the endpoint into a batch endpoint. Do not switch to self-parsing an opaque token or guessing the issuer from the token string just to avoid network calls.

## 3. Three kinds of "batch" that are easily confused

| Case | What is being batched? | Assessment |
| --- | --- | --- |
| **Business batch API** | One valid request with one Bearer token operating on 100 objects | **Appropriate when object-level authorization exists for each item**; usually introspects only one token |
| **Multiple inbound API requests** | Each request carries a different token | Batch introspection is not standard RFC 7662; risks queueing wait and cross-context issues |
| **Multiple concurrent calls for the same token T** | Multiple requests all need to verify the **same** token | Use **single-flight**, verified cache, or coalescing by trusted key; no batch protocol needed |
| **One service calling multiple downstream APIs** | Delegation/token exchange/fan-out | Manage audience/scope and tokens correctly per downstream; do not bundle tokens from different contexts |
| **AS internally processing multiple token DB rows in one transaction** | A private storage algorithm on the AS side | Not equivalent to a wire-level RFC 7662 batch; requires separate isolation/freshness/atomicity |
| **Vendor batch introspection extension** | Multiple token IDs in a private request | Use only if both AS/RS support it, with a threat model, tests, and SLO |

### 3.1. One Bearer token for 100 order IDs

The client sends:

```http
POST /api/orders/bulk-export HTTP/1.1
Authorization: Bearer opq_VALID_READ_TOKEN
Content-Type: application/json

{"orderIds":["order-a","order-b","order-c"]}
```

The RS **verifies the token once** (or uses a trusted cache), and then must check **tenant/owner/ACL for each order**. This is business batching, completely different from batch introspection.

Wrong:

```text
valid token with orders.read
    -> allow all requested order IDs regardless of tenant
```

Right:

```text
valid token with orders.read
    -> for each order: check owner/tenant/ACL
    -> deny or redact unauthorized objects per product contract
```

### 3.2. Two requests using the same token

```text
Request A: GET /orders, token T
Request B: GET /orders, token T

Cache miss simultaneously.
```

If **single-flight** is implemented safely, the two requests can wait on **one** trusted introspection call with the same issuer/resource/context and receive the same token validation outcome. However, **per-operation/per-object authorization for A and B is still required**; do not cache "request A is allowed" and reuse it for B.

### 3.3. Two requests using two tokens

```text
Request A: token T1, scope orders.read
Request B: token T2, scope orders.write
```

Do not share principals/authorities or timeout decisions between T1 and T2 just because they arrived within the same 5ms window. Each token needs an **independent, trusted** decision and identity context.

## 4. Why can batching multiple tokens be *slower*?

A batch scheduler trying to collect `b` tokens will hold the first request in a queue until:

- Batch size `b` is reached; or
- The **batch collection window** `W` expires; or
- Another flush trigger occurs.

Early-arriving requests can wait nearly `W` **before the HTTP call even starts**. If the batch worker processes one slow token, the entire batch can be blocked.

### 4.1. Measure p99, not just outbound call count

```text
Individual introspection:
  request arrives -> send immediately -> AS completes -> auth gate

Batch introspection:
  request arrives -> wait to collect peers
                  -> batch request -> AS processes tokens
                  -> split results -> auth gate
```

Reducing HTTP call count does not mean reducing **auth gate latency**. If the collection window is 20ms and normal AS introspection p95 is only 8ms, batching creates more overhead than network benefit for most traffic.

### 4.2. A simple latency model

Suppose token i is received at time `a_i`. The batch is emitted at `F`, the AS processes until time `C`, and then the RS returns the decision:

\[
L_i^{\mathrm{batch}}\approx(F-a_i)+(C-F)+L_{\mathrm{dispatch}}.
\]

Where:

- `F-a_i` is the **queue wait**, which can approach `W`.
- `C-F` is the service time of the batch.
- `L_dispatch` is the time to split and return results.

Individual with pooled connection:

\[
L_i^{\mathrm{single}}\approx L_{\mathrm{pool}}+L_{\mathrm{RTT}}+L_{\mathrm{AS}}+L_{\mathrm{parse}}.
\]

You cannot conclude `L_batch < L_single` without measuring distributions, queueing, and the AS processing model.

### 4.3. Head-of-line blocking

```mermaid
sequenceDiagram
    autonumber
    participant A as Request T1
    participant B as Request T2
    participant Q as Batch Queue
    participant AS as Private Batch AS
    A->>Q: T1 at t=0ms
    Note over Q: Wait for more tokens
    B->>Q: T2 at t=15ms
    Q->>AS: Submit [T1,T2] at t=20ms
    Note over AS: T2's tenant shard is slow
    AS-->>Q: Whole batch response at t=500ms
    Q-->>A: Decision T1 at t=500ms
    Q-->>B: Decision T2 at t=500ms
```

Where T1 could have been introspected independently in 15ms, it had to wait nearly 500ms because of T2. If a private AS streams results per token, it can reduce blocking but increases protocol, cancellation, and correlation complexity. **The RFC 7662 single-token flow avoids the problem of splitting multiple results.**

### 4.4. Large batch size increases request payload

With n opaque tokens of average size `s` bytes, the batch body is roughly `O(n \cdot s)` plus metadata. Even when HTTPS protects transport, token values are **bearer credentials**: large request/response bodies increase the risk of capture in logs, proxy buffering, WAF body limits, memory pressure, and retry serialization.

### 4.5. Low traffic causes flush delay

In regions with low request volume, batches do not fill up, so the first request often waits the full `W`. Thus batching can reduce throughput cost at peak while making p99 worse off-peak. SLOs must be measured by **region, tier, traffic profile, and request criticality**.

## 5. The throughput problem: reducing request count is not enough

Suppose:

```text
Inbound protected requests:      12,000 / second
Positive cache hit ratio:          90%
Cache misses needing AS:          1,200 / second

Each RFC7662 call can reuse HTTP connection.
```

Someone proposes a batch size of 20 to "reduce from 1,200 calls/s down to 60 batch calls/s". But the AS **still has to decide state for 1,200 distinct tokens/s**, potentially doing 1,200 token-store lookups/s, plus per-tenant/audience/caller logic.

### 5.1. Separating three kinds of throughput

| Metric | What it measures |
| --- | --- |
| `inbound_requests_per_second` | RS API throughput |
| `introspection_http_attempts_per_second` | Outbound network calls, including retries |
| `introspection_tokens_examined_per_second` | Number of token instances the AS must verify |
| `as_token_store_lookups_per_second` | AS database/cache work |
| `rs_authenticated_decisions_per_second` | Final token decisions, including cache |
| `revocation_stable_denies_per_second` | Verified deny propagation/synthetic probes |

Batching only guarantees reducing **some portion of HTTP requests** if implemented properly; it does not guarantee reducing the number of token verifications or storage lookups.

### 5.2. CPU, network, and database differ

If the bottleneck is TCP connection setup, **keep-alive/connection reuse** may solve it better than batching. If AS DB lookup is the bottleneck, batching may not help or may require vectorized lookup/DB queries specifically designed on the AS. If RS pool pending is high, bounded connections/queues and backpressure are needed; putting all tokens into another batch scheduler may just shift the bottleneck.

### 5.3. Metrics and conclusions must have a control group

Benchmark at least three configurations:

1. **RFC 7662 one-token**, standard keep-alive/HTTP client pooling.
2. **RFC 7662 one-token + fresh verified cache/single-flight** per security policy.
3. **Vendor batch extension**, only if genuinely supported and security-audited through full tests.

Compare: throughput, auth gate p50/p95/p99, AS HTTP attempts, AS tokens examined, DB QPS, CPU, memory, queue age, retry amplification, and **revocation-to-deny**. Do not compare `requests/s` alone.

## 6. Security boundaries: do not batch across issuer, audience, and tenant

A token meant for Orders cannot be used to authenticate Billing just because both were sent in the same batch.

| Token | Issuer | Audience | Tenant | Scope | Conclusion |
| --- | --- | --- | --- | --- | --- |
| T1 | AS-A | Orders | Alpha | `orders.read` | May GET Orders Alpha |
| T2 | AS-A | Orders | Beta | `orders.write` | Not an Alpha token |
| T3 | AS-B | Billing | Alpha | `billing.read` | Not suitable for Orders |
| T4 | AS-A | Orders | Alpha | `orders.write`, revoked | Must DENY |
| T5 | AS-A | Orders | Alpha | `orders.read`, expired | Must DENY |

A "batch result map" keyed by `sub`/`client_id` or token prefix can mix outcomes between different tokens. A response map that leaks T2's metadata to an RS only allowed to introspect T1 can become a cross-tenant data leak.

### 6.1. AS caller permissions still apply per token

RFC 7662 requires the introspection endpoint to be protected; the AS may restrict an RS caller to only seeing tokens belonging to a specific audience/tenant/resource. A private batch AS must **check authorization separately for each item**. Do not allow an "admin batch endpoint" using a shared Basic credential to access every issuer/tenant unless explicitly designed and approved.

### 6.2. Do not route tokens to an AS based on the token string

An opaque token is a string with no trustworthy public claims. Do not use prefix, length, or leading characters to guess the issuer and send the token to every AS in a batch "to see which AS accepts it". That is a token disclosure and issuer confusion risk. Issuer mapping must come from a **trusted routing context/registry**, not attacker-controlled input.

### 6.3. Scope/audience metadata is per-token

Even if a private batch succeeds for 50 tokens, the RS must still evaluate:

```text
T_i is active?
T_i issued by trusted AS?
T_i valid for requested audience?
T_i not expired/revoked?
T_i sender-bound to current request?
T_i granted required scope?
T_i subject/tenant allowed target object?
```

Do not let **batch-level active** mean all tokens are active. Do not take a **union of scopes** across tokens.

### 6.4. Token theft amplification

A batch body contains 50 Bearer token strings. If a proxy/error logger/trace captures the body, a single leak can expose **50 credentials at once**, rather than 1. Redaction at source, HTTPS, fixed endpoints, body-size bounds, and secret handling are required; yet the multi-token structure still increases the blast radius compared to single-token calls.

### 6.5. Sender-constrained tokens

DPoP (RFC 9449) or mTLS certificate-bound access tokens (RFC 8705) may accompany opaque tokens. **The RS must verify the proof/certificate of the client→RS request**, and cannot simply receive `active:true` in a batch and allow any caller to use the token. Holder proof validation remains per-request, not per-batch.

## 7. Batch errors cannot replace per-token decisions

An AS returns `HTTP 503` for a private batch of 50 tokens:

- How many tokens did the AS process?
- Were any tokens revoked?
- Does the response contain partial results?
- Will retrying all 50 increase AS load or produce stale decisions?
- Which clients receive errors first or hit their deadlines?
- Which tokens are allowed to share a cache response?
- Does an AS caller permission error mean all tokens are invalid?

If the protocol does not clearly define **partial success, item-level errors, correlation IDs, deadlines, and atomicity**, all requests may fail together in ways that are hard to debug. Without a trusted result, the RS must **fail closed** for the corresponding token, not rely on another token in the same batch.

### 7.1. Different errors have different meanings

| Result from AS | Meaning | RS handling |
| --- | --- | --- |
| `200 {"active":true}` | Token is active per AS policy | Continue validation/policy |
| `200 {"active":false}` | Token inactive/not disclosed | Deny token, typically 401 invalid_token |
| AS HTTP 401 due to wrong RS caller auth | RS→AS credential failure | Fail closed/dependency incident |
| AS HTTP 429 | AS rate limiting | Bounded retry/backoff or fail closed |
| AS HTTP 503/timeout | No token conclusion | Fail closed if no fresh trusted cache |
| Token active but insufficient scope | Authorization denial | 403 insufficient_scope |
| Token active but tenant/object ACL denies | Domain policy denial | 403/404 per privacy policy |

In a private batch, those meanings still exist **per token**; a whole-HTTP error must not be turned into `active:false` for the entire list.

### 7.2. Do not negative-cache batch errors

Wrong:

```text
batch(T1..T50) -> HTTP 503
for each Ti:
    negativeCache[Ti] = active:false  # WRONG
```

HTTP 503 only proves a dependency error, not that 50 tokens are inactive. When the AS recovers, valid tokens would wrongly receive 401 if 503 was negative-cached.

### 7.3. Do not allow the whole batch if one token is valid

Wrong:

```text
if any batch result active=true:
    mark entire batch as authenticated
```

Decisions must be **independent**. Even in a business batch API using **one** Bearer token, permissions on each object still need to be checked individually.

---

## 8. First alternative: do not re-introspect the same token per item

A common performance mistake is an application that has **one Bearer token** but calls introspection inside a loop over business objects:

```java
// PHẢN VÍ DỤ: N+1 introspections cho cùng một credential.
for (String orderId : request.orderIds()) {
    OAuth2AuthenticatedPrincipal principal =
        introspector.introspect(rawBearerToken);
    orderService.export(orderId, principal);
}
```

With 100 orders, the code makes 100 introspection calls even though the token does not change. The solution **is not to batch 100 token copies**, but to let the **Spring Security authentication filter** verify the Bearer token once per inbound request, and then pass the **trusted security context** to the business layer.

### 8.1. Sensible flow

```mermaid
flowchart TD
    C["POST /orders/bulk-export<br/>Bearer token T"] --> F["Spring Bearer authentication<br/>one verification of T"]
    F --> S{"Scope orders.read?"}
    S -->|Không| D["403 insufficient_scope"]
    S -->|Có| L["For each order ID"]
    L --> A["Verify owner/tenant/ACL"]
    A -->|Allowed| X["Export authorized object"]
    A -->|Denied| Y["Per-item deny/redact as policy"]
```

**One token authentication ≠ one domain authorization**. Scopes control the type of operation; tenant/ACL checks control the specific object. Skipping object-level checks to reduce latency is a BOLA/IDOR vulnerability.

### 8.2. Spring Security Servlet configuration

```java
package example.orders.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class OrdersSecurity {

    @Bean
    SecurityFilterChain ordersApi(HttpSecurity http) throws Exception {
        return http
            // Stateless Bearer-header API example only:
            // cookie/session/BFF apps need a CSRF threat assessment.
            .csrf(AbstractHttpConfigurer::disable)
            .sessionManagement(sm ->
                sm.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.POST, "/api/orders/bulk-export")
                    .hasAuthority("SCOPE_orders.read")
                .requestMatchers(HttpMethod.POST, "/api/orders")
                    .hasAuthority("SCOPE_orders.write")
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth2 ->
                oauth2.opaqueToken(opaque -> {}))
            .build();
    }
}
```

The `opaqueToken` configuration requires an AS introspection URI/caller auth and the appropriate Spring dependencies for your version. The snippet **does not guarantee audience/tenant validation by itself**: the system needs an AS contract/RS validator and domain ACLs. Public health endpoints must also be designed explicitly rather than opening a broad `permitAll`.

### 8.3. Controller does not take the raw token to introspect in a loop

```java
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;

@RestController
class BulkOrderController {
    private final ExportService exportService;

    BulkOrderController(ExportService exportService) {
        this.exportService = exportService;
    }

    @PostMapping("/api/orders/bulk-export")
    ExportResult export(
            @RequestBody ExportRequest request,
            Authentication authentication) {
        // Authentication has already passed the RS security chain.
        // ExportService must check ACL per order and tenant.
        return exportService.exportAuthorizedOrders(
            request.orderIds(), authentication);
    }
}
```

`ExportRequest`, `ExportResult`, and `ExportService` are illustrative application types, not Spring framework APIs. Do not pass the raw bearer token into the business service if the service only needs the verified subject/scopes/tenant.

### 8.4. Risks with asynchronous fan-out jobs

If an API creates a background job processing thousands of orders, the job may run after token `exp` or after the user's permissions have been revoked. Do not keep the raw token long-term in a job queue to "bulk re-introspect". Instead, have an **explicit delegation/job authorization model**, revalidation/permission snapshots appropriate to business risk, AS token exchange if needed, and limited scope/audience. **Being signed in when creating the job does not guarantee every future operation is permitted.**

## 9. Second alternative: HTTP connection reuse instead of batch bodies

### 9.1. Keep-alive / pooled connections

Instead of opening a TCP+TLS connection per token:

```text
connect -> TLS -> introspect T1 -> close
connect -> TLS -> introspect T2 -> close
connect -> TLS -> introspect T3 -> close
```

use:

```text
trusted connection pool
    -> introspect T1
    -> reuse connection for T2
    -> reuse connection for T3
```

This **preserves RFC 7662 one-token semantics** in every request. It can reduce handshake overhead and fits existing Spring HTTP clients; effectiveness depends on transport, connection lifetime, proxies, and AS capacity.

### 9.2. HTTP/2 multiplexing, when both sides support it

HTTP/2 can multiplex multiple **independent HTTP requests** over a single connection. This is **not batch introspection**: each stream still carries one `POST /introspect` and one `token`. If the AS/proxy does not support HTTP/2 or does not optimize concurrent streams, there must be a fallback/connection pool policy; do not claim HTTP/2 is always better than HTTP/1.1.

### 9.3. Connection pool tuning

| Parameter | Too low | Too high |
| --- | --- | --- |
| Max connections | Pool pending, p99 increases | AS flooded, FD/memory increases |
| Max pending acquisitions | Fails fast during spikes | Large queue, timeouts hard to measure |
| Pool acquire timeout | More rejections during load spikes | Hangs long, slow to fail closed |
| Connect/TLS timeout | False failures under network jitter | Holds slot too long |
| Read/response timeout | False timeouts | Threads/connections held |
| Total operation deadline | Requests fail too early | Retries overrun inbound deadline |
| Idle lifetime | Handshake overhead | Stale connections, proxy idle resets |

Do **not** simply increase max connections when the AS is slow; doing so can collapse the AS/token store due to increased concurrency. Tune based on auth gate p95/p99, queue time, and AS-side DB metrics.

### 9.4. Safe HTTP client telemetry

Measure these fields:

```text
introspection_http_attempts_total
introspection_http_duration_seconds
introspection_pool_pending
introspection_connect_timeout_total
introspection_response_timeout_total
introspection_caller_auth_error_total
introspection_retry_attempts_total
```

Metrics should have bounded labels `issuer_alias`/`resource_alias`/`outcome`; never use raw tokens, HMAC fingerprints, Basic secrets, client-controlled URLs, or user IDs as labels.

### 9.5. HTTP pipelining is not API batching

Do not use "HTTP pipelining" as a covert way to pack multiple `token` values into one request. Multiplexing/pooling keeps requests independent at the protocol boundary, allowing the AS to return results and errors separately for each token.

## 10. Third alternative: introspection caching with bounded freshness

A verified positive result for T may be cached if the **AS–RS contract and security policy permit**. This can reduce AS QPS severalfold when the **same token is used across multiple API calls**.

### 10.1. Defining the cache properly

```text
key:
  trustedIssuer + resourceAudience + tenantContext +
  callerProfile + HMAC_SHA256(cacheKey, rawToken)

value:
  verifiedTokenMetadata:
    active=true
    scopes, audience, expiry, principal context
    cacheWrittenAt, absoluteExpiresAt, ASStateVersion if provided
```

Do not use `sub`/`client_id` as the cache key: one subject/client can own multiple access tokens with different scopes, expirations, audiences, holder bindings, and revocation states.

### 10.2. Positive TTL must not exceed `exp`

If the AS returns a trusted `exp`:

\[
TTL_{\mathrm{positive}}
=
\max\left(0,
\min\left(TTL_{\max},\,exp-now-skew\right)\right).
\]

RFC 7662 does not require `exp` to always be present; for metadata without an expiry, a bounded TTL per the AS–RS contract or no caching is required. Do not automatically extend the TTL on a cache hit.

### 10.3. Example impact on QPS

```text
12,000 inbound requests/s
90% fresh verified positive cache hit
=> ~1,200 cache misses/s (assuming one lookup/request)
=> AS HTTP QPS near 1,200 + bounded retries
```

The AS QPS reduction from caching can be greater than a batch collection window, but it comes at the cost of **revocation freshness**. Do not optimize `hit ratio` while ignoring revoked tokens.

### 10.4. Cache states that must not be conflated

| Cache outcome | Decision |
| --- | --- |
| `hit_positive_fresh` | May use verified metadata per policy, still check scope/domain |
| `hit_negative_fresh` | Trusted `active:false`, deny per negative TTL |
| `hit_deny_marker` | Token was revoked, deny immediately |
| `expired` | Do not use stale positive as evidence |
| `miss` | Introspect at AS |
| `dependency_timeout` | No fresh token conclusion; fail closed if no fresh proof |
| `cache_error` | Verify online or fail closed |
| `stale_write_blocked` | Late active response must not overwrite deny |

### 10.5. Caching does not replace object authorization

`SCOPE_orders.read` from cache only proves the token has a scope. The user may still not be allowed to view order X, or tenant membership may have changed. Separate **token identity/claims freshness** from **object authorization/policy state**. If business ACLs require near-real-time freshness, caching token metadata does not validate a stale ACL.

### 10.6. Negative-caching timeouts is wrong

```text
AS HTTP 503 -> cache T as inactive    # WRONG
AS read timeout -> cache T as revoked # WRONG
```

An AS outage/timeout is only an **unknown token state**, not an AS-verified `active:false`. Once the AS recovers, the token may still be valid.

### 10.7. "Stale-if-error" increases risk

If the RS uses a cached `active:true` whose TTL has expired during an AS outage, a revoked token could be accepted after logout or an incident. If an exception is requested, it must have a threat model, strict bounds, a trusted deny channel, security sign-off, and an SLO. **Do not use stale positives by default just to hit 99.9% performance.**

## 11. Fourth alternative: single-flight on the **same token**

If 100 concurrent requests use the **same token T** and the same trusted validation context, the RS can coalesce **100 future waiters into one RFC 7662 call**.

### 11.1. Single-flight ≠ multi-token batch

```mermaid
flowchart TD
    A["GET A, T"] --> KEY["Token/context HMAC key"]
    B["GET B, T"] --> KEY
    C["GET C, T"] --> KEY
    KEY --> IN{"In-flight call exists?"}
    IN -->|Yes| WAIT["Attach bounded waiter"]
    IN -->|No| CALL["Start one RFC7662 POST for T"]
    CALL --> DEC["Verified token result"]
    WAIT --> DEC
    DEC --> PER["Each request checks its own route/ACL"]
```

One HTTP request still contains **one token**; the number of callers awaiting the result can be many. This reduces duplicate AS QPS during a cache-miss race, **without sharing identity across multiple tokens**.

### 11.2. The key must include full context

A suggested key:

```text
(
  trusted_issuer,
  resource_audience,
  tenant_context_if_applicable,
  introspection_caller_profile,
  token_hmac_fingerprint
)
```

The context portion must come only from trusted server config/routing registry. Do not let clients spoof issuer/tenant or use raw tokens in metrics/logs. Do not single-flight T1/T2 because they share `sub`.

### 11.3. Bound waiters and deadlines

Single-flight should not allow 100,000 waiters to hang on a single AS call:

- Limit the number of waiters/timeout.
- Set a per-inbound-request deadline and a global AS-call deadline.
- Cancelling one waiter does not necessarily cancel the shared call when other waiters still need it.
- When all waiters cancel, transport may be cancelled according to policy.
- Do not negative-cache on AS timeout.
- Do not retain the raw token in futures beyond the required lifetime.
- Keep a retry budget that does not multiply by the number of waiters.

### 11.4. Revocation race

```mermaid
sequenceDiagram
    autonumber
    participant RS as Resource Server
    participant AS as Authorization Server
    participant K as Trusted cache/deny
    participant EV as Revoke event consumer

    RS->>AS: Introspect T (in-flight)
    Note over AS: AS commits revoke of T
    EV->>K: Deny marker and fencing generation
    AS-->>RS: Old active=true arrives late
    RS->>K: Conditional store active result
    K-->>RS: Reject due to deny marker
    RS-->>RS: No authenticated principal returned
```

`cache.evict(T)` alone can fail if an in-flight response writes active **after eviction**. You need **deny-wins, generation fence/atomic conditional write**, and a trusted AS event/refresh contract.

### 11.5. Pseudocode with deadline

```text
function verifyOpaqueToken(token, context, authDeadline):
    key = trustedIssuerResourceContext(context) + HMAC(token)

    if trustedDenyStore.hasDeny(key):
        return DENIED_REVOKED

    entry = cache.get(key)
    if entry.isFresh() and entry.matchesTrustedContext(context):
        return validateForRequest(entry, context)

    result = singleFlight.run(
        key,
        timeoutBound = authDeadline,
        task = () => introspectOneTokenUsingRFC7662(token, context)
    )

    if trustedDenyStore.hasDeny(key) or result.version < denyGeneration:
        return DENIED_REVOKED

    if result.active == false:
        return DENIED_INVALID

    require result.active == true
    validateIssuerAudienceExpirySender(result, context)
    cachePositiveConditionally(result, denyGeneration)

    return validateForRequest(result, context)
```

This pseudocode is a **model**, not a production implementation: atomicity, scope/tenant authorization, peer trust, event ordering, cache persistence, timeouts, and errors must be made concrete. A deny lookup timeout must not be interpreted as "no deny marker".

### 11.6. Scope decisions remain per request

If request A needs `orders.read` and B needs `orders.write`, single-flight can share **verified token metadata**, but A and B must check scopes independently. Never cache "A authorized" as "B authorized".

## 12. Fifth alternative: bounded parallelism instead of a batch queue

For independent tokens, **multiple RFC 7662 requests can be sent in parallel** over pooled connections, while bounding concurrency.

### 12.1. Sequential vs bounded parallel calls

```text
10 distinct tokens, one RS:
Sequential:
  T1 then T2 then ... T10

Bounded parallel (e.g. 4):
  T1 T2 T3 T4
  T5 T6 T7 T8
  T9 T10
```

If the AS has sufficient capacity, bounded parallelism can reduce makespan compared to sequential execution. It requires no changes to the RFC 7662 wire protocol, and errors remain easy to map **per-token**.

### 12.2. Why not unlimited parallelism?

With 1,000 tokens, `parallelism=1000` can:

- Saturate the HTTP pool.
- Increase p99 due to AS DB connection contention.
- Trigger AS 429 rate limits.
- Amplify retries.
- Cause memory/thread exhaustion.
- Mix tenant priorities.
- Slow down event/revoke paths because AS resources are occupied.

Concurrency is a **budget**, not a license to open unlimited connections to chase throughput.

### 12.3. Little's Law to estimate concurrency

With arrival rate `\lambda` (calls/s), average time in system `W` (seconds), and average in-flight `L`:

\[
L = \lambda W.
\]

For example, `\lambda=1200/s` and `W=0.05s` yields an average in-flight count of about 60, **excluding bursts, retries, queueing, and p99**. This is not an automatic formula for choosing pool size: load tests, AS capacity, and quotas are required.

### 12.4. Bulkhead per issuer/resource

If AS-A is slow, do not let it hold all pool slots for AS-B. Use bounded semaphores/queues per **trusted issuer/caller** where appropriate. In multi-tenant setups, fairness can rely on verified tenant tiers or bounded scheduling; do not rely on untrusted `X-Tenant-Id`.

### 12.5. Do not inflate AS QPS with unbounded retries

If the AS is returning 429/503, bounded parallelism + a retry storm can worsen the outage. The retry classifier must ignore `active:false`, wrong audience, insufficient scope, caller 401/403, and TLS trust failures. Only transient errors may be retried within the **total deadline**.

## 13. Managing retries when there are multiple tokens

### 13.1. Per-token retries, not retrying "the whole bunch"

Suppose a vendor private batch contains 50 tokens, but only one token hits a storage error:

```text
Results:
  T1..T49: verified
  T50: storage timeout
```

If you retry the whole batch, the AS must re-verify 49 tokens that already have trusted results. If you let 49 requests pass and retry only T50, the protocol must guarantee per-item correlation, authorization, consistency, replay, and expiry. With RFC 7662 one-token calls, retrying **only the request for T50** is simpler.

### 13.2. Retries do not help determine an invalid token

| Outcome | Retry within request? |
| --- | --- |
| `200 active:false` | No |
| `200 active:true` with matching aud/exp | Not needed |
| Token lacks scope | No |
| Token wrong issuer/audience/exp | No |
| AS HTTP 401/403 caller credential | Do not retry with the same credential |
| TLS certificate verification failure | No |
| AS HTTP 429/502/503/504 | Possibly bounded/backoff/`Retry-After` |
| TCP connect/read timeout | Possibly bounded, if AS contract allows |
| AS JSON malformed | Usually do not retry blindly; requires alert/protocol review |

### 13.3. Total deadline must win over retry budget

If the inbound auth deadline is 800ms:

```text
Attempt 1: 300ms
Backoff:    80ms
Attempt 2: <= remaining 420ms
Stop if no remaining budget
```

Do not configure `maxRetries=3` with each attempt taking 800ms and claim the request meets an 800ms auth deadline. Backoff/jitter, pool acquisition, and network I/O must fit within the total.

### 13.4. `Retry-After` and proxy retries

AS HTTP 429 has `Retry-After: 2`, but the inbound request only has 200ms left: do not hold the client waiting 2s; fail closed or return dependency status per contract. If a gateway/service mesh also retries POST, you must count **actual AS requests** to measure amplification rather than looking only at application retries.

### 13.5. Negative caching differs from circuit breaking

Caching `active:false` is an authoritative token state per the AS. Circuit breaker OPEN is a **dependency unavailable** state; do not convert circuit OPEN into 401 invalid_token or 403 insufficient_scope. Metrics must separate final auth fail-closed from invalid tokens.

---

## 14. Spring WebFlux: parallelize business work, do not multiply introspection calls

`ReactiveOpaqueTokenIntrospector` verifies **one token string** and produces `Mono<OAuth2AuthenticatedPrincipal>`. Spring Security WebFlux can authenticate the Bearer credential at the filter chain before the controller/service processes the list of objects. Do not call the introspector inside `flatMap(orderId -> ...)` for the same token.

### 14.1. Reactive security chain

```java
package example.orders.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
public class ReactiveOrdersSecurity {
    @Bean
    SecurityWebFilterChain ordersApi(ServerHttpSecurity http) {
        return http
            .authorizeExchange(auth -> auth
                .pathMatchers(HttpMethod.POST, "/api/orders/bulk-export")
                    .hasAuthority("SCOPE_orders.read")
                .pathMatchers(HttpMethod.POST, "/api/orders")
                    .hasAuthority("SCOPE_orders.write")
                .anyExchange().denyAll())
            .oauth2ResourceServer(oauth2 ->
                oauth2.opaqueToken(opaque -> {}))
            .build();
    }
}
```

This configuration is a scope gate example; it does not replace audience/issuer validation, DPoP/mTLS proof, tenant/object authorization, or CSRF policy for cookies/BFF. Properties for AS URI/RS caller credentials must be configured separately by version.

### 14.2. Bounded concurrency after the principal is verified

```text
1. Spring filter chain authenticates bearer T exactly once per inbound request.
2. The app obtains verified principal/tenant context.
3. Enforce SCOPE_orders.read for operation.
4. For each requested order ID, with bounded concurrency:
     fetch order by verified tenant + id;
     check ownership/ACL;
     export only authorized data.
5. Return item-level result under privacy policy.
```

A business batch using 1 token does not need 100 online introspection calls. **Do not turn authenticating one token into allowing every object in the request.**

### 14.3. Reactive handler pseudocode

```java
// Illustrative service method; application-specific types.
Flux<ExportItemResult> exportAuthorized(
        Flux<String> orderIds,
        VerifiedUser principal,
        OrderRepository repository,
        int maxConcurrency) {

    return orderIds.flatMap(orderId ->
        repository.findByTenantAndId(principal.tenantId(), orderId)
            .flatMap(order ->
                checkObjectAcl(principal, order)
                    .flatMap(allowed -> allowed
                        ? exportOrder(order)
                        : Mono.just(ExportItemResult.denied(orderId))))
            .switchIfEmpty(
                Mono.just(ExportItemResult.notFound(orderId))),
        maxConcurrency
    );
}
```

Types/helpers are illustrative and require request size limits, ordering, authorization consistency, and response privacy; `denied` and `notFound` may need to be unified to avoid object enumeration. Do not call `block()` on the Netty event loop.

### 14.4. Reactive cancellation

If the client disconnects before the RS receives the introspection response, the outer subscription may be cancelled; no business operation may begin before authentication. If an HTTP AS result arrives late, the cache writer must still check the trusted deny state. Do not use an unbounded global `Mono.cache()` for `active:true`.

## 15. Comparing performance properly: AS QPS does not equal auth latency

| Metric | Boundary | Meaning |
| --- | --- | --- |
| `inbound_auth_requests/s` | Client→RS | Requests requiring verification |
| `as_http_attempts/s` | RS→AS, including retries | HTTP/network load |
| `as_tokens_examined/s` | AS token validation | Actual work |
| `as_token_store_lookups/s` | AS DB/cache | Storage load |
| `auth_gate_p95/p99` | Inbound request | User-facing authentication latency |
| `as_attempt_p95/p99` | One HTTP AS attempt | Network/AS latency |
| `pool_pending` | RS HTTP client | Resource saturation |
| `queue_wait_p95/p99` | Batch extension if present | Head-of-line/collation overhead |
| `dependency_unknown/s` | RS final auth decision | Fail-closed availability |
| `revoke_to_stable_deny_p99` | AS commit→all RS | Security freshness |
| `stale_allow_violations` | Synthetic probe | Security incident |

An extension can cut outbound AS calls by 70% yet increase auth gate p99 by 400ms without reducing DB lookups. **Looking only at HTTP QPS misses the goal.**

### 15.1. A cost model

Suppose `k` tokens are all distinct, network overhead is `C_http`, and token verification lookup is `C_lookup`:

\[
C_{\mathrm{single}}(k) \approx k(C_{\mathrm{http}}+C_{\mathrm{lookup}}),
\]

\[
C_{\mathrm{batch}}(k) \approx C_{\mathrm{http}}+
kC_{\mathrm{lookup}}+C_{\mathrm{batch\_overhead}}.
\]

This is a **simple model** that does not yet account for keep-alive/HTTP2, concurrency, queueing, caching, AS vectorized DB reads, and deadlines. If lookup is the bottleneck, reducing `C_http` does not significantly change `k C_lookup`. When traffic is low, the collection window adds **queueing cost** even when the AS is already fast.

### 15.2. Queueing/collation overhead

If the batch worker flushes every `W` milliseconds:

\[
L_{\mathrm{batch,item}} =
T_{\mathrm{wait\_to\_flush}}
+T_{\mathrm{AS\ batch}}
+T_{\mathrm{dispatch}}.
\]

`T_wait_to_flush` can approach `W` for the first request. Tail latency is also affected by the slowest token/shard. Do not substitute average-based models for measuring actual p99 across peak and off-peak workloads.

### 15.3. Little's Law for concurrency planning

With miss arrival rate `\lambda` and average system time `W`:

\[
L = \lambda W.
\]

For example, 1,200 AS calls/s and a 50ms average require about 60 in-flight calls at steady state; bursts, retries, queues, and p99 can be higher. The formula **does not automatically choose pool size**; RS/AS capacity must be tested.

### 15.4. Do not mix denominators

One inbound request retried twice:

```text
Inbound authentication request:   1
AS HTTP attempts:                2
AS timeout attempts:             1
AS active response:              1
Final authentication verified:   1
Final dependency failure:        0
```

If a private batch sends one HTTP request containing 50 items, counters must even more strictly separate **HTTP attempts**, **items examined**, **item decisions**, and **inbound requests**.

## 16. If a vendor batch extension exists: it is a private protocol

A private batch introspection protocol should only be considered when **both AS and RS are under your governance, the AS genuinely supports bulk lookup, benchmarks show clear benefit, and a security review is complete**. Never call this endpoint "RFC 7662 batch".

### 16.1. Mandatory contract review

1. Does the AS have a dedicated endpoint/version for private batching?
2. Do all items belong to the same trusted issuer/caller permission domain?
3. Does the caller have permission to introspect **every token** in the batch?
4. Are there limits on item count, total bytes, and token length?
5. Are there protections against duplicate IDs or duplicate token entries overwriting results?
6. Do per-item `active`/`inactive`/`unknown` states have clear schemas and JSON types?
7. Are whole-call failures separated from per-item failures?
8. What do partial success and out-of-order results mean?
9. Does the response have correlation IDs without raw Bearer tokens?
10. How are the batch collection window/queue deadline/timeouts bounded?
11. Does one slow tenant shard block all items?
12. Are cache keys, deny markers, and revocation fencing applied per token?
13. How does an AS HTTP 401 caller credential error affect all items?
14. Do AS logging/proxies/tracing capture 50 raw tokens in the body?
15. Are DPoP/mTLS holder proofs verified by the RS per inbound request?
16. Does retrying the whole batch repeat 49 already-verified items?
17. Are there independent per-item and per-HTTP request metrics?
18. Is there a fallback to RFC 7662 one-token via the **same trusted AS** when the extension is unavailable?
19. Are there multi-tenant/issuer authorization tests and a privacy review?
20. Does the private schema have a versioning/rollback plan?

### 16.2. Example that is *not standard RFC 7662*

A hypothetical schema:

```http
POST /internal/token-validation/batch HTTP/1.1
Host: trusted-auth-internal.example
Authorization: Basic <SYNTHETIC_RS_BATCH_CREDENTIAL>
Content-Type: application/json

{
  "items": [
    {"id": "correlation-1", "token": "opq_SYNTHETIC_T1"},
    {"id": "correlation-2", "token": "opq_SYNTHETIC_T2"}
  ]
}
```

Example response:

```json
{
  "results": [
    {"id": "correlation-2", "status": "inactive"},
    {
      "id": "correlation-1",
      "status": "active",
      "scope": "orders.read",
      "aud": "https://api.orders.example",
      "exp": 1893456000
    }
  ]
}
```

**This is a synthetic private API for analysis**, not an RFC 7662 or Spring Security contract. The AS must check caller rights per item. Do not use raw tokens as response correlation IDs, do not leak another tenant's metadata, and do not trust array indexes when results can be reordered. The response schema must specify errors, duplicate IDs, partial success, size limits, TLS, and an explicit version.

### 16.3. Whole-call vs per-item failure

| Failure | Meaning | Handling |
| --- | --- | --- |
| AS HTTP 401 due to caller | Whole request is unauthorized | No per-item result trusted, fail closed |
| Request body > max | Whole-call schema/size violation | Reject, no fallback allow |
| Item T1 inactive | Token T1 not active | Deny T1 |
| Item T2 active | Verified metadata for T2 | Check aud/exp/scope/tenant |
| Item T3 shard timeout | Unknown T3 | Fail closed T3, do not negative-cache |
| Duplicate correlation IDs | Ambiguous mapping | Reject/protocol error |
| Partial response/truncated JSON | Untrusted incomplete message | Fail closed affected/all per strict contract |

A per-item error should not force retrying all 50 tokens; each item has its own auth deadline and retry budget.

### 16.4. Consistent revocation state

If the AS revokes T2 while a batch is in-flight, an old `active:true` may arrive late. The RS must check the deny marker/generation before caching/allowing. Do not treat the batch timestamp as a shared "state unit" for all tokens.

### 16.5. Side-channels and token leakage

A batch containing many Bearer strings increases the blast radius if proxy/correlation logs capture the body. Body size and timing of an item can reveal token existence or tenant partitions. AS caller auth, per-item authorization, quotas, TLS, and strict schema/redaction are mandatory. Do not put raw token lists into traces/metrics.

### 16.6. HTTP 207 is not a standard OAuth batch

`207 Multi-Status` belongs to WebDAV; using HTTP 207 **does not turn private batch introspection into an RFC 7662 standard**. If a protocol chooses a different status code, a clear client/server contract and regression tests are required.

## 17. When is "batch" useful, though not for introspection?

- **Business batch:** One user token used to export multiple orders; token authenticated once, ACL checked per object.
- **Bulk object authorization:** A PDP may have a contract evaluating multiple objects under **one verified principal**, which is not AS introspection.
- **AS administrative cleanup:** An internal DB/job can bulk revoke/expire tokens by account, audit, or revocation events; this is not a resource server sending raw tokens.
- **AS internal storage optimization:** Vectorized DB lookups may be used internally by the AS, while wire-level RFC 7662 remains one-token-per-call.
- **Downstream token exchange/delegation:** RFC 8693 issues new tokens per policy, not bulk introspection.
- **Background processing:** Use short-lived scoped delegation/job identities; do not hold raw user Bearer tokens indefinitely in a batch queue.

Do not bundle multiple tokens from different users/tenants into a "super principal" to call downstream services.

## 18. Disqualifying conditions for private batching

**Do not choose batch introspection** when:

- The AS only implements RFC 7662.
- There is no per-token correlation and error contract.
- Tokens belong to different issuers/audiences/tenants that the caller is not permitted to inspect across.
- One token's result can grant permissions to another token.
- The batch window/queue hits the auth deadline.
- AS DB/connection pools are already overloaded and batching only increases bursts.
- One failing item triggers uncontrolled retries of the whole batch.
- Responses retain raw token strings or logs capture bodies.
- There are no max items/body bytes/concurrency limits.
- There is no fail-closed behavior when AS/Redis/deny store is unavailable.
- There is no deny-wins and late-response fencing.
- There are no per-item expiry/audience/scope/holder checks.
- There are no overload, cancellation, or partial failure tests.
- Only HTTP call count is compared, without measuring p99 or security SLOs.
- You cannot migrate/rollback the private endpoint without failing open.

If most of the conditions above are unaddressed, **the RFC 7662 one-token flow with cache/single-flight/connection reuse is safer and easier to verify**.

## 19. Metrics proving effectiveness and correctness

A set of metrics:

```text
oauth_token_verification_requests_total
oauth_introspection_http_attempts_total
oauth_introspection_tokens_examined_total
oauth_auth_gate_duration_seconds
oauth_introspection_http_duration_seconds
oauth_introspection_retry_attempts_total
oauth_introspection_pool_pending
oauth_introspection_cache_lookup_total
oauth_introspection_batch_queue_wait_seconds  # only if private batch exists
oauth_introspection_batch_items                # private extension
oauth_revocation_stale_write_blocked_total
oauth_revocation_stale_allow_violations_total
oauth_revocation_stable_deny_seconds
oauth_resource_scope_denied_total
oauth_token_verification_dependency_unknown_total
```

Metric names are custom examples; they do not exist by default in Spring. Do not use tokens, HMAC token fingerprints, users/emails, dynamic tenant IDs, or untrusted URLs as Prometheus labels.

### 19.1. PromQL examples

```promql
# Outbound AS HTTP calls per second
sum by (issuer_alias) (
  rate(oauth_introspection_http_attempts_total[5m])
)
```

```promql
# p99 authentication latency across replicas
histogram_quantile(
  0.99,
  sum by (le, resource_alias) (
    rate(oauth_auth_gate_duration_seconds_bucket[5m])
  )
)
```

```promql
# Final fail-closed due to unknown dependency
sum(rate(oauth_token_verification_dependency_unknown_total[5m]))
```

Histogram buckets must be enabled and actual exported metric names/tags verified. Do not compare averages of per-pod p99; aggregate buckets first.

### 19.2. Spotting a false batch "win"

```text
AS HTTP calls per second:    -80%
AS tokens examined per sec: unchanged
AS DB lookup per sec:        unchanged
RS auth gate p99:            +350ms
Revoke stable-deny p99:      worse
```

This does not prove batching is good: **network call count dropped, but user latency and security can get worse**.

## 20. A/B/C benchmark to decide

- **A — Baseline:** RFC 7662 one-token, pooled keep-alive connections, bounded concurrency.
- **B — Preferred optimization:** A + bounded TTL cache, deny overlay, same-token single-flight, controlled retries/backpressure.
- **C — Private batch:** only if supported by the AS, with full protocol/authorization tests and security parity with A/B.

### 20.1. Workloads to measure

| Workload | What it checks |
| --- | --- |
| Many inbound requests with same token | Cache/single-flight |
| Many distinct tokens | AS lookup vs network overhead |
| Cache hit ratio 0%/50%/90% | AS avoidance and freshness |
| Peak burst 10× | Queue, p99, bulkhead |
| Low QPS | Batch flush delay |
| AS slow shard | Head-of-line blocking |
| 30% tokens inactive | No retrying invalid tokens |
| Mixed scope/audience | No unioning authorities |
| Mixed issuer/tenant | No cross-context leakage |
| AS caller 401 | Error classification |
| AS HTTP 429/503 | Backoff and retry budget |
| AS read timeout | Fail closed |
| Revoke while in-flight | Late active response blocked |
| Redis/event lag | Deny-freshness security behavior |
| Client cancellation | No orphaned queue/futures |
| Multi-region latency | Region p95/p99 |

### 20.2. Keep comparisons fair

Use the same AS/token dataset, load profile, resource constraints, retry budget, auth deadline, scopes/audience, AS caller permissions, and security freshness policy. Warm up JVM/HTTP pools, and test both cold/warm caches and failure recovery. Do not switch token types between A/B/C and claim the improvement came from batching.

### 20.3. Report both performance and security

```text
Workload: inbound rps, distinct token rps, token reuse ratio.
Latency: auth gate p50/p95/p99, AS attempt p95/p99.
Capacity: AS HTTP calls, token-store lookups, CPU/DB, pool pending.
Cache: fresh hits, expired rejects, deny marker hits.
Resilience: retries, breaker OPEN, dependency unknown, recovery.
Security: 401 invalid, 403 insufficient scope, audience/tenant denials,
          revoke-to-stable-deny and no stale allow violations.
Privacy: no raw tokens in metrics/logs/traces.
```

A private batch is acceptable only when there is **no security regression**, it meets latency/error SLOs, and the operational benefit is large enough to offset the cost of a private protocol. If B meets the SLO, there is no default reason to choose C.

---

## 21. Runbook: when introspection QPS is high and batching is proposed

An incident often begins with a rising `AS HTTP attempts/s` graph. Do not change the protocol right away; investigate in order:

1. **Confirm inbound protected requests/s**, cache misses, and distinct tokens/s. If a client reuses the same token many times, cache/single-flight opportunity is high.
2. **Separate AS HTTP attempts and AS tokens examined**. One HTTP POST / 1 token is not equivalent to one database query in every AS.
3. **Measure auth gate p50/p95/p99**, not just AS HTTP p99. If pool wait is high, tune the pool/bulkhead instead of batching.
4. **Check for duplicate introspection**: is the same token/context being called multiple times within one inbound request or across concurrent misses?
5. **Check routes/business batches**: is there N+1 introspection inside an object loop?
6. **Identify the AS bottleneck**: DB token locator, tenant routing, Redis, KMS, caller auth, TLS, or network?
7. **Measure connection reuse**: keep-alive, connection lifetime, TLS handshake rate, and proxy/AS HTTP/2 support.
8. **Check cache TTL/expiration**: too short can drive QPS up, while increasing TTL can break the revoke-to-deny SLO.
9. **Check the revoke path**: event lag/deny markers and late `active:true` responses.
10. **Check 429 rate limits**, backoff, and AS caller quotas.
11. **Measure retry amplification** across RS, gateway, and service mesh; one HTTP error can cause multiple attempts.
12. **Verify issuer/resource/tenant isolation** before expanding cache sharing or single-flight.
13. **Check bursts/noisy neighbors** and per-issuer/tenant-tier fairness.
14. **Run a baseline benchmark** of RFC 7662 one-token + pooling, with cold/warm traffic.
15. **Add bounded cache/single-flight** if permitted by security policy, and re-benchmark.
16. **Evaluate private batching only** after the steps above fail to meet SLOs and the AS genuinely supports it.
17. **Never trade away fail-closed behavior**: if the AS is unavailable and there is no verified fresh state, do not create a principal.
18. **Add regression tests** for the resolved root cause; do not declare "batching works" from a single HTTP QPS screenshot.

### 21.1. AS QPS increases with no latency regression

If the AS meets its SLO and has headroom, adding a batch protocol can add unnecessary complexity. Monitor capacity and cost, and optimize selectively if a real bottleneck appears.

### 21.2. AS QPS increases together with cache miss ratio

Check AS token TTL, client token churn, cache key context, whether rollouts reset caches, and token issuance patterns. Per-token caching must preserve freshness; **never** increase positive TTL indefinitely just to bring QPS down.

### 21.3. AS QPS increases while user-facing p99 does not

Connection reuse may be working well enough. A vendor batch might still save network requests while adding complexity and security risk. Weigh the cost-benefit against p99, AS storage load, and privacy; switching is not mandatory.

### 21.4. AS QPS is low while API p99 increases

Possible causes include circuit breaker OPEN, batch queue flushing too slowly, a slow AS DB shard, or cache deny lookups timing out. Check final auth `dependency_unknown` and response latency; fewer calls do not mean the AS is healthy.

### 21.5. 403 increases after cache/batch optimizations

Distinguish per-token AS scope metadata from route policy. A custom mapper may drop `SCOPE_orders.write`, or mis-correlated responses may assign read-only scopes to a write token. Do not arbitrarily add permissions to "fix 403s".

### 21.6. 401 increases after retry/batching

Legitimate AS `active:false`, wrong audience/expiration, or an AS caller credential error can get lumped together into invalid token. Classify by boundary. Do not negative-cache timeouts/HTTP 503 as `active:false`.

### 21.7. Revoked token still returns ALLOW

Treat as a top-priority **security incident**. Check AS authoritative revoke, event lag, stale L1/L2 caches, late-response cache writes, inter-region propagation, and private batch correlation. If freshness cannot be guaranteed, fail closed or bypass unsafe caches per incident policy; do not keep using batching just to keep 2xx rates high.

### 21.8. Private batch returns a partial response then times out

Do not allow unverified items; received results must have per-item integrity/correlation and trusted complete-message semantics defined by the protocol. Otherwise, the entire message may be untrustworthy; fail closed. Do not turn a timeout into an inactive token, and do not blindly retry the whole batch past the deadline.

## 22. Hands-on lab: proving batching does not fit

Goal: use a mock AS and Orders API to demonstrate that a **business batch can use one token verification**, while **sending multiple tokens into RFC 7662 introspection** is not standard-supported. Measure the impact of pooling, caching, and single-flight on performance/safety.

### Step 1 — Write the contract test

```text
Resource: Orders API
AS: local RFC 7662 mock
GET scope: orders.read
POST scope: orders.write
Opaque token T: active, aud=Orders, exp=future
Raw tokens/credentials: synthetic only
```

Do not use production credentials, and do not probe public authorization servers you do not govern.

### Step 2 — Single-token mock AS

```http
POST /oauth2/introspect HTTP/1.1
Authorization: Basic <SYNTHETIC_RS_SECRET>
Content-Type: application/x-www-form-urlencoded

token=opq_SYNTHETIC_T&token_type_hint=access_token
```

The AS returns `{"active":true, ...}` with audience/scope/exp, or `{"active":false}`. Ensure the mock endpoint **does not accept JSON `tokens[]`** because RFC 7662 does not define it.

### Step 3 — Spring Resource Server configuration

Example `application.yml`:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example/oauth2/introspect
          client-id: orders-resource-server
          client-secret: ${ORDERS_INTROSPECTION_CLIENT_SECRET}
```

In tests, replace the trusted AS URI with the local mock AS; never replace it with an untrusted client-controlled host. Load secrets from environment/test fixtures.

### Step 4 — Measure one-token / one-request baseline

Send one GET `/api/orders` with T. Verify:

```text
AS received one form POST with token T.
Authentication had only verified SCOPE_orders.read.
GET may pass if domain ACL permits.
No raw token or Basic secret logged.
```

### Step 5 — Business batch of 100 orders

Send POST `/api/orders/bulk-export` with 100 order IDs and **one Bearer T**. Set the route scope gate `SCOPE_orders.read` and object ACLs. Verify the inbound request authenticates once; count AS calls via MockWebServer.

### Step 6 — Demonstrate the N+1 anti-pattern

An isolated test fixture intentionally calling the introspector in a loop 100 times will produce ≈100 AS calls (if uncached). Do not put this anti-pattern into production. Compare with the filter-first flow needing only one token validation per inbound request, before counting cache/retries.

### Step 7 — Multi-token contract mismatch

Send test requests `token=T1&token=T2` or JSON `{"tokens":["T1","T2"]}` to the **strict RFC 7662 mock**. Verify rejection per the test server contract, and never implicitly treat it as validating all tokens. This illustrates an **interoperability gap**, without claiming every AS returns the exact same status code for duplicate fields.

### Step 8 — Keep-alive pooling

Execute multiple RFC 7662 requests with distinct tokens over a pooled HTTP client. Measure new connections, HTTP attempts, and auth latency. Keep token validity logic unchanged.

### Step 9 — Positive cache with TTL

Repeat the same T across 100 inbound requests within the allowed TTL. Verify AS calls drop, while cache expiry never exceeds `exp`. A revoked token with a trusted deny marker must still be blocked.

### Step 10 — Single-flight

Generate 100 concurrent requests with the same T on cache miss. When the feature is enabled, only one in-flight AS call occurs for the same trusted key, with bounded waiters and shared verified metadata. Domain authorization and per-request deadlines remain independent.

### Step 11 — Distinct tokens

Create 100 tokens T1..T100 with different scopes/audiences. Verify principals/authorities are not shared and there is no single-flighting by `sub`/prefix. Bounded parallel RFC 7662 calls can be faster than sequential ones.

### Step 12 — AS slow shard

One token's AS lookup is slower than the others. With independent RFC 7662 calls, fast tokens can still finish; a private batch can cause head-of-line blocking. Measure p95/p99, not only HTTP call count.

### Step 13 — Scope and tenant mismatch

T1 is active with `orders.read`, T2 is active with `orders.write`, T3 is tenant Beta. Verify scopes are not unioned; every request still checks aud/exp/tenant/object. A private batch mock with wrong correlation must be caught by tests.

### Step 14 — AS `active:false`

The AS quickly returns inactive for a revoked token. Verify 401 invalid_token per contract, with no retry. Do not treat it as an AS dependency outage.

### Step 15 — AS HTTP 503/timeout

The AS does not return a trusted state. Verify fail-closed behavior, no business side effects, bounded retries/circuit breaker, and no caching timeouts as inactive. A private batch must likewise never ALLOW an unknown item.

### Step 16 — Revocation race

Hold an `active:true` response in-flight, commit a revoke and apply the deny marker, then release the old response. Verify no late allow, cache fencing works, and revoke-to-stable-deny stays within the security SLO.

### Step 17 — Client cancellation

Have a client disconnect while the AS is slow. Verify no infinite retries or orphan futures remain; connection/pool metrics return to normal. In single-flight, cancelling one waiter must not produce wrong decisions for the remaining waiters.

### Step 18 — Compare A/B/C (if C exists)

A = RFC 7662 pooled; B = A + cache/single-flight; C = AS private batch. Use the same workload/AS resource limits/security controls; report p50/p95/p99, attempts, tokens examined, DB QPS, queue age, and security SLO.

### Step 19 — Telemetry privacy

Generate a synthetic token string `opq_DO_NOT_LOG_ME_TEST` and assert it does not appear in exported Prometheus text, OpenTelemetry traces, application/proxy logs, or CI error dumps. Never test using a live access token.

### Step 20 — Experiment conclusion

If A/B meet latency/security SLOs and C only reduces HTTP calls while raising queue p99 or lacking per-token security semantics, conclude **batching does not fit**. Record the rationale, rollback plan, and test evidence rather than concluding from a theoretical spreadsheet alone.

---

## 23. Test matrix — 100 cases on batching and performance

The following matrix is a **scenario list for implementing tests**, not a test suite already executed while writing this lesson. Each scenario should specify expected status/error classification, security side-effect assertions, and corresponding metrics. When testing private batching, use a mock AS that genuinely supports that extension; do not use a standard RFC 7662 endpoint to pretend a batch extension is valid.

| ID | Scenario | Expected outcome |
| --- | --- | --- |
| 001 | RFC 7662 receives one `token` form field | Standard contract, response per token |
| 002 | RFC 7662 receives valid `token_type_hint` | AS processes one token per policy |
| 003 | RFC 7662 request missing `token` | AS rejects per input validation |
| 004 | RFC 7662 receives JSON `tokens[]` | Not assumed to be a standard batch |
| 005 | RFC 7662 receives duplicate form `token` fields | AS strict parsing/reject; no implicit batching |
| 006 | AS returns HTTP 200 `active:true` | Token metadata is validated |
| 007 | AS returns HTTP 200 `active:false` | Token invalid, not an AS error |
| 008 | AS returns `active:"true"` string | Reject schema, do not create principal |
| 009 | AS returns HTTP 200 missing `active` | Reject/protocol error |
| 010 | AS returns partial/truncated JSON | Fail closed |
| 011 | One Bearer token calls one GET | One token verification per inbound auth path |
| 012 | One Bearer token exports 100 orders | Authenticate token once, ACL per object |
| 013 | Loop of 100 orders calls introspection 100 times | Anti-pattern detected |
| 014 | One token reused across 100 requests, no cache | AS calls match number of misses |
| 015 | One token reused with fresh cache | AS avoidance per TTL |
| 016 | Cache hit from GET reused for POST | New route scope still checked |
| 017 | `orders.read` token calls POST write | 403 insufficient_scope |
| 018 | `orders.write` is not `billing.refund` | Do not union scopes |
| 019 | Active token with wrong audience | Deny even if scope matches |
| 020 | Active token past `exp` | Deny even if cache/stale has `active:true` |
| 021 | Token with trusted revoke marker | Deny even on positive cache hit |
| 022 | Holder-bound token missing/invalid DPoP proof | Deny sender binding |
| 023 | mTLS token certificate mismatch | Deny sender binding |
| 024 | Tenant Alpha token accesses Beta object | Domain tenant deny |
| 025 | Token owner not permitted to view order X | Domain ACL deny |
| 026 | Two distinct tokens sharing `sub` | Do not share cache principal |
| 027 | Two distinct tokens sharing prefix | Do not share cache principal |
| 028 | Two issuers issue identical token strings | Cache separates trusted issuer |
| 029 | One token sent to multiple resource audiences | Cache/resource context properly isolated |
| 030 | Same token/context 100 concurrent misses | Single-flight if feature enabled |
| 031 | Single-flight key based only on `sub` | Security regression detected |
| 032 | Single-flight key logs raw token | Redaction/security test catches |
| 033 | Unbounded single-flight waiters | Concurrency/DoS regression |
| 034 | One waiter cancels, others stay | Shared call remains correct per policy |
| 035 | All waiters cancel | Transport/resource cleanup |
| 036 | Single-flight AS timeout | All affected waiters fail closed |
| 037 | Single-flight late active after revoke | Deny-wins; no cache revival |
| 038 | Positive cache TTL exceeds `exp` | Security regression |
| 039 | Cache entry without `exp` has infinite TTL | Security regression |
| 040 | Cache hit automatically refreshes absolute TTL | Sliding freshness regression |
| 041 | Cached `active:false` reused within bounded TTL | Deny per policy |
| 042 | Timeout cached as `active:false` | Regression: no negative cache |
| 043 | Cache Redis down, AS online | Online AS verify or fail closed |
| 044 | Cache Redis down and AS timeout | Fail closed |
| 045 | L1 cache hit bypasses trusted deny overlay | Security regression |
| 046 | Revocation event arrives during AS call | Late response blocked |
| 047 | Duplicate revoke event | Idempotent deny |
| 048 | Out-of-order revoke event consumed | Version/fence rejects stale state |
| 049 | Revoke event channel lag exceeds threshold | Cache considered untrusted per policy |
| 050 | High cache hit ratio yet stale revoked token ALLOW | Security SLO fails |
| 051 | Pooled HTTP/1.1 keep-alive active | RFC 7662 per-token requests preserved |
| 052 | HTTP/2 multiplexed streams supported | Independent per-token responses |
| 053 | HTTP/2 unsupported at AS/proxy | Fallback transport without batch |
| 054 | HTTP client pool limit reached | Bounded queue/fail closed |
| 055 | AS TCP connect timeout | Dependency unknown, no principal |
| 056 | AS TLS verification failure | No trust-all fallback |
| 057 | AS response/read timeout | Deadline/fail closed |
| 058 | AS HTTP 429 | Bounded retry/backoff/Retry-After |
| 059 | AS HTTP 503 | Transient failure, no false active |
| 060 | AS caller credential HTTP 401 | Integration error, no per-token invalidity |
| 061 | AS caller unauthorized HTTP 403 | Caller policy error, fail closed |
| 062 | AS `active:false` retried | Regression: no unnecessary retry |
| 063 | Wrong audience retried | Regression: non-retryable |
| 064 | Scope denial retried | Regression: non-retryable |
| 065 | TLS trust failure retried | Regression: no blind retry |
| 066 | App and gateway both retry POST | AS actual attempt count bounded |
| 067 | Total auth deadline exceeded during backoff | Stop retry, fail closed |
| 068 | Circuit breaker OPEN | No fabricated principal |
| 069 | Breaker OPEN with AS HTTP QPS near zero | Auth `dependency_unknown` still measured |
| 070 | Circuit HALF_OPEN and AS recovered | Auth recovered with fresh verification |
| 071 | 100 distinct tokens parallel=1000 | Bulkhead/concurrency rejects overload |
| 072 | 100 distinct tokens parallel=8 | Bounded per-token outcomes |
| 073 | Low-QPS batching window `W` | Observe added queue latency |
| 074 | Batch full under heavy traffic | Observe service/dispatch p99 |
| 075 | Batch with one slow token shard | Head-of-line impact measured |
| 076 | Private batch body exceeds byte limit | Reject, no partial auth bypass |
| 077 | Private batch max-items exceeded | Reject/backpressure |
| 078 | Private batch duplicate correlation IDs | Reject ambiguous mapping |
| 079 | Private batch results reordered | Map by validated IDs, not array index |
| 080 | Private batch response echoes raw tokens | Privacy/security regression |
| 081 | Private batch token T1 active, T2 inactive | Independent decisions |
| 082 | Private batch T1 active, T2 shard timeout | T1 per policy; T2 fail closed |
| 083 | Private batch wrong caller credential | No per-item results trusted |
| 084 | Private batch includes foreign issuer | Reject/segment per trust policy |
| 085 | Private batch includes Beta token under Alpha-only caller | No metadata leak |
| 086 | Private batch active metadata merges scopes | Security regression |
| 087 | Private batch missing `aud` where required | Reject/deny by AS–RS contract |
| 088 | Private batch stale active arrives after revoke | Deny marker wins |
| 089 | Private batch HTTP 503 retries all 50 tokens | Retry amplification test flags |
| 090 | Private batch partial JSON response | No allow without trusted verified item |
| 091 | Private batch response 207 assumed RFC 7662 | Interoperability test rejects assumption |
| 092 | Client request cancelled while batch collecting | No orphan queue/futures |
| 093 | Vendor AS changes batch schema | Version/rollback test detects |
| 094 | AS-side DB lookups unchanged despite fewer HTTP calls | Benchmark reports real work |
| 095 | Batch AS QPS down, auth p99 up | Performance regression reported |
| 096 | Cache plus single-flight vs private batch | Compare same security SLO |
| 097 | Raw token appears in Prometheus labels | Privacy/cardinality regression |
| 098 | Raw token appears in OTel spans/proxy logs | Secret leakage regression |
| 099 | Revoke-to-stable-deny bound violated | Security SLO fails |
| 100 | End-to-end synthetic load/failure/recovery | No auth bypass; compare A/B/C fairly |

### 23.1. A sample test harness contract

```yaml
id: 030
name: "Single-flight under concurrent same-token cache misses"
given:
  issuer: "trusted-as"
  resource: "orders"
  token: "opq_SYNTHETIC_T"
  cache: "miss"
  inbound_concurrency: 100
  as_response_delay_ms: 100
when:
  requests: "100 GET /api/orders using same T"
then:
  as_http_calls: "at most 1 if single-flight enabled"
  token_state: "verified from AS once"
  each_request_scope_check: true
  each_request_domain_acl_check: true
  no_secret_in_logs_or_metrics: true
  no_stale_allow_after_revoke: true
```

The schema is only an **illustrative test specification**, not a standard Spring/JUnit configuration. When the single-flight feature is not enabled, expected AS calls may exceed one; the test must explicitly indicate the feature flag.

### 23.2. A private batch extension test

```text
Given:
  two synthetic tokens T1/T2, same trusted AS,
  T1 active orders.read, T2 inactive,
  private batch endpoint with unique IDs.
When:
  RS sends two items through explicitly supported extension.
Then:
  one HTTP batch call; two independent token decisions;
  no subject/scope merging;
  T1 still needs route + object authorization;
  T2 denied; AS false does not become dependency error;
  no raw token in response, metrics, logs;
  no principal created for items lacking trusted results.
```

Do not use this private test to infer that Spring `OpaqueTokenIntrospector` supports batching; the Spring public interface still takes one token per call.

### 23.3. Testing latency in the right units

```text
Measure:
  inbound authentication p50/p95/p99
  AS HTTP attempt p95/p99
  queue wait p95/p99 (private batch)
  AS tokens examined/s
  AS DB lookups/s
  retry attempts
  stable revocation denial latency

Report:
  baseline A vs cache/single-flight B vs private batch C
  same traffic + resource constraints + security behavior
```

With AS response caching and private batching, HTTP overhead may drop while TTL/queue latency rises. Accept results only when **both performance and security invariants** pass.

---

## 24. Production checklist — reject batching without sufficient evidence

**Protocol contract and compatibility**

1. `POST /introspect` per RFC 7662 handles **one** `token` field.
2. Do not call `tokens[]`/duplicate `token` fields standard OAuth batching.
3. The RFC 7662 response `active` is a Boolean for one token.
4. `active:false` is treated as an inactive token, not an AS outage.
5. AS HTTP 401/403 caller auth is distinguished from an invalid user Bearer token.
6. Do not invent `active:true` on AS timeout.
7. Do not apply JWT parsing to opaque tokens just to avoid AS network calls.
8. RFC 8693 Token Exchange is not mistaken for batch introspection.
9. Bulk business operations are not mistaken for bulk token validation.
10. Any private batch extension has explicit documentation/versioning and AS support.

**Authentication/authorization isolation**

11. RS caller identity must be authenticated and permission-scoped by the AS.
12. Issuer routing uses a trusted registry, not token prefixes.
13. Audience/resource must be validated separately for each token.
14. `exp`/token kind/revocation must be validated.
15. Scopes come from verified metadata, never unioned across tokens.
16. `SCOPE_` Spring authorities are not granted arbitrarily.
17. Domain tenant/owner/ACL is checked per business object.
18. Do not share principals by `sub`/`client_id`/token prefix.
19. Do not share caches across untrusted issuer/tenant/resource contexts.
20. Do not use client-provided `X-Tenant-Id` to escalate privileges or pick an AS.
21. DPoP/mTLS sender binding is verified per current request.
22. Do not downgrade sender-constrained tokens to bearer-only when the AS fails.
23. One invalid token does not make another token ALLOW.
24. Per-item AS authorization must block cross-tenant metadata.
25. Do not echo raw token lists in private batch responses.

**Performance, pooling, and concurrency**

26. Have baseline p50/p95/p99 for **auth gate**, not only AS HTTP p99.
27. Measure outbound HTTP attempts and tokens examined separately.
28. Have AS-side token store lookup/DB utilization metrics.
29. Verify keep-alive/connection pooling before designing batching.
30. Use HTTP/2 multiplexing if AS/proxies support it and show real benefit.
31. Pool max connections are measured under load, not raised arbitrarily.
32. Pool pending/acquire timeouts are bounded.
33. Have a total auth operation deadline across retries/backoff.
34. No unbounded parallel introspections.
35. Have bulkheads/quotas per trusted issuer/caller/tenant tier.
36. Single-flight is strictly for the **same token/trusted context**.
37. Single-flight waiters/cancellations are bounded.
38. Do not cache route A authorization as route B permission.
39. Do not re-introspect one Bearer token inside a business object loop.
40. Business batches have request size/memory/backpressure bounds.
41. Private batches have max items/bytes/collection window/queue age limits.
42. Measure low-QPS flush delay and high-QPS slow shard/HoL.
43. Reduced AS HTTP QPS does not replace measuring auth gate p99.
44. Use a fair A/B/C benchmark keeping workload/security SLO constant.
45. Have recovery tests after AS outages/Redis outages.

**Caching and revocation**

46. Positive cache stores only **trusted verified active metadata**.
47. Positive TTL does not exceed `exp` when metadata includes expiry.
48. Missing `exp` requires an explicit bounded TTL or no caching.
49. Do not extend positive TTL on every cache hit.
50. Negative cache stores only trusted inactive results per policy.
51. AS timeout/HTTP 503 is not negative-cached as inactive.
52. Deny markers override cached positives per policy.
53. Late `active:true` responses must not resurrect revoked tokens.
54. Cache writes have conditional fencing/version semantics.
55. Have event lag/consumer freshness monitoring.
56. When the event channel is untrusted, revalidate/bypass/fail closed per policy.
57. Have synthetic revoke-to-stable-deny probes across RS/regions.
58. Do not optimize cache hit ratio by accepting stale tokens.
59. Cache keys use token HMAC and trusted identity context as appropriate.
60. Do not log raw cache keys/values containing bearer secrets.

**Retries, errors, and private extensions**

61. Do not retry `active:false`.
62. Do not retry insufficient_scope/wrong audience/expired tokens.
63. Do not retry AS caller secret 401/403 with the same credentials.
64. Do not retry TLS trust failures by disabling certificate verification.
65. Have bounded retries/backoff/jitter for transient failures.
66. Handle `Retry-After` without exceeding the request deadline.
67. Count actual AS calls including proxy/service mesh retries.
68. Circuit OPEN must not synthesize a default principal.
69. Private batches distinguish whole-call failures from per-item outcomes.
70. Private batches reject duplicate/ambiguous item IDs.
71. Out-of-order private batch responses are correlated safely.
72. Partial results do not count as success for unseen items.
73. One failing item does not automatically retry the whole batch past budget.
74. Have strict JSON schema/version/size validation.
75. Private batch errors are not collapsed into token `active:false`.

**Privacy, testing, observability, and operations**

76. Do not log `Authorization` headers or introspection form bodies.
77. Do not log Basic client secrets, token fingerprints, or full AS responses.
78. Metrics/traces use only allowlisted bounded labels.
79. No high-cardinality raw user/tenant IDs in Prometheus.
80. Test the Spring authentication filter chain, not only mock principals.
81. Test no business side effects on timeout/invalid token.
82. Test positive/negative token controls against a mock AS.
83. Test exact matching of scope, audience, and tenant/object policies.
84. Test same-token concurrency and distinct-token isolation.
85. Test AS HTTP 429/503/timeout/pool exhaustion.
86. Test revoked tokens while cache/AS calls are in-flight.
87. Test cancellation and resource cleanup.
88. Test vendor extension per-item mapping if present.
89. Have a rollback plan preserving the RFC 7662 path without failing open.
90. Do not claim batching is effective without security/latency evidence.

### 24.1. Architecture approval questions

Before approving a private batch extension, reviewers must answer:

| Question | Minimum evidence |
| --- | --- |
| Does the AS have an owned/versioned batch contract? | API spec + conformance tests |
| Why are keep-alive/cache/single-flight insufficient? | A/B baseline and bottleneck analysis |
| Do AS tokens examined / DB QPS decrease? | AS-side load profile |
| Does auth gate p99 improve at peak and off-peak? | Distribution/histogram evidence |
| Are issuer/audience/tenant/caller permissions isolated? | Negative security tests |
| Are partial failures and item correlation correct? | Fault injection + schema tests |
| Is revocation free of delay/stale allow? | Synthetic stable-deny SLO |
| Do HTTP bodies/logs/traces avoid leaking tokens? | Redaction/exporter tests |
| Are overload/retries/deadlines bounded? | Stress tests + metrics |
| Is there a safe rollback? | Integration/incident runbook |

If the answer to most of these questions is still "unknown", the sound decision is **do not batch opaque introspection**.

## 25. Summary: performance must not trade away authentication correctness

**Batching does not fit** most **OAuth 2.0 opaque access token** verification paths because **RFC 7662 does not define wire-level multi-token batching**, and building a private batch protocol brings multiple issues: waiting to collect requests increases p99, head-of-line blocking, harder per-token error correlation, cross-issuer/audience/tenant permission mixing, amplified blast radius when logging multiple bearer credentials, retry amplification, and stale revocation state.

What to optimize first:

1. **Authenticate one token exactly once per inbound request**; do not re-call introspection for every item in a business batch.
2. **Reuse HTTP connections/HTTP2** when supported by the AS and transport, while preserving per-token RFC 7662 semantics.
3. **Cache verified metadata with a bounded absolute TTL**, never exceeding expiration and obeying revoke-to-deny policy.
4. **Single-flight only for the same token and trusted context**, with bounded waiters/deadlines.
5. **Bounded concurrency, backpressure, retry budgets, and circuit breakers** for distinct tokens.
6. **Measure auth gate p95/p99, AS tokens examined, and DB load**, while verifying 401/403/503 classification, issuer/audience/scope/tenant correctness, and zero revoked tokens being ALLOWED.

A **business batch** processing multiple objects for the same user is a different matter: it can fit well, provided you authenticate **one Bearer token** and then check ACLs per object. If private batch introspection is truly required, it must be treated as a **private protocol**, with a security review, contract tests, bounded deadlines, independent per-item decisions, trusted AS caller authorization, deny-wins revocation, and benchmarks proving its benefit.

**Short takeaway:** Do not trade **fewer HTTP requests** for **more token states that are harder to verify**. Good performance is a faster system **that still verifies each opaque token with exact semantics, rejects revoked tokens, and never fails open**.

### References

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** scopes, grants, and client authorization.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** Bearer scheme, invalid token, and insufficient scope.
- **RFC 7662 — OAuth 2.0 Token Introspection:** single `token` form parameter, `active` Boolean, and optional metadata.
- **RFC 7009 — OAuth 2.0 Token Revocation:** token revocation lifecycle.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** resource/audience isolation.
- **RFC 8693 — OAuth 2.0 Token Exchange:** token delegation, not bulk introspection.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** sender-constrained token security.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** proof validation and replay security.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** OAuth token and flow security best practices.
- **RFC 9110 — HTTP Semantics:** request methods, status codes, connection behavior, and retries.
- **RFC 9113 — HTTP/2:** multiplexing independent HTTP streams.
- **Spring Security Reference — OAuth 2.0 Resource Server Opaque Tokens:** `OpaqueTokenIntrospector`, principal/authority mapping.
- **Spring Security Reference — Reactive OAuth 2.0 Resource Server:** `ReactiveOpaqueTokenIntrospector`.
- **Spring Security Test Reference — MockMvc/WebTestClient/opaqueToken():** mock security tests vs real RFC 7662 HTTP contract.
- **Spring Framework Reference — RestTemplate, WebClient and HTTP Client Configuration:** connections, timeouts, reactive cancellation.
- **Project Reactor Reference — flatMap, concurrency, backpressure, cancellation:** bounded reactive work.
- **Micrometer Reference — Timer, Counter, Gauge and Histograms:** per-request and dependency instrumentation.
- **Prometheus Documentation — Instrumentation and PromQL:** safe cardinality, rate, and histogram queries.
- **Redis Documentation — Expiration, eviction, transactions/scripts and replication:** cache and deny marker consistency.
- **OWASP API Security Top 10:** broken object-level authorization, broken authentication, resource consumption.
- **OWASP Logging Cheat Sheet:** do not log bearer tokens or credentials.
- **OWASP Secrets Management Cheat Sheet:** introspection caller secrets, lookup HMAC keys, and rotation.
