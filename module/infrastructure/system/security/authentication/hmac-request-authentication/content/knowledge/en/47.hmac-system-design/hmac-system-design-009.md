# Choosing Error Semantics in HMAC HTTP Authentication System Design

## 1. Why Error Semantics Is a Security Architecture Decision

In the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module, clients send HTTP requests carrying an HMAC signature computed with a shared secret over a **canonical request**. The signing contract specifies method, URI/query, signed headers, and/or body digest, typically accompanied by key ID, timestamp, and nonce. The server must verify the right secret, prevent replay, manage key rotation, handle proxies/gateways, and separate **authentication** from **authorization**.

An implementation can compute HMACs accurately yet still be systemically flawed if every exception returns 401, or if it returns overly verbose details like `KEY_EXISTS_BUT_NONCE_USED` to an unauthenticated caller. The same 401 status could arise from a bad MAC, revoked credential, stale timestamp, nonce replay, or Redis outage; yet **these causes do not carry the same meaning** and must not trigger identical retry, alerting, or incident responses.

**Error semantics** encompasses decisions about:

- **Nature** of the failure: HTTP syntax, authentication, authorization, anti-replay, rate limiting, dependency, or business logic.
- **HTTP status** and appropriate security challenges.
- **Public error body/code** safe to expose to callers.
- **Internal reason** precise enough for operations/testing without creating an oracle.
- **Retry policy**: should the caller fix the signature, refresh the nonce, wait for infra, or stop retrying?
- **Side-effect invariants**: on rejection, is a principal created, nonce consumed, or business logic run?
- **Consistency** across gateways, Spring MVC, WebFlux, regions, and signing suite versions.

Example:

~~~http
POST /api/hmac/payments HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Client-Id: partner-a
X-Key-Id: partner-a-prod-k004
X-Signing-Suite: hmac-v1-sha256
X-Timestamp: 2026-11-28T04:00:00Z
X-Nonce: 84a9b6c3-764e-40e3-a9b2-154fdb154f79
X-Signature: <base64-mac>

{"paymentId":"pay-401","amount":250000}
~~~

If this request is resent **verbatim**, the MAC remains mathematically valid, yet the nonce is already claimed so authentication must be blocked. If Redis is unavailable, the server **does not know** whether the request was already used; that is an infrastructure outage, not a proven `replay`. If HMAC and nonce pass yet `partner-a` lacks grants to create payments for `tenant-b`, that is an **authorization failure**.

### Learning Outcomes

After completing **Choosing Error Semantics** in the **HMAC System Design** chapter, learners can:

1. Classify every failure into its exact processing layer.
2. Build a stable public contract without leaking key, nonce, or secret states.
3. Decide when to use 400, 401, 403/404, 409, 413, 415, 429, 503, and related status codes.
4. Distinguish `INVALID_SIGNATURE`, `REPLAY_DETECTED`, and `REPLAY_STORE_UNAVAILABLE` in telemetry.
5. Define retry/idempotency rules without opening anti-replay bypasses.
6. Implement mappings for Spring Security Servlet and WebFlux.
7. Design test suites verifying status, body, challenge, nonce state, principal, and business effects.

## 2. Error Semantics Must Satisfy Five Goals Simultaneously

| Goal | Meaning | Common Pitfall |
| --- | --- | --- |
| **Security** | Never leak secrets, key existence, or nonce/replay state | Returning `UNKNOWN_KEY` publicly distinct from `BAD_MAC` |
| **HTTP correctness** | Status reflects the true failing layer | Returning 403 for all bad signatures, or 401 for Redis outages |
| **Client usability** | Callers know whether to fix requests or retry safely | Returning 400 for everything, lacking documentation |
| **Operations** | Internal reasons/traces are clear enough to remediate | Logging only "unauthorized" with zero diagnostic detail |
| **Consistency** | Gateway/backend/regions share one contract | Gateway turns 401 into 500 or returns a secret in the body |

A strong design uses **two information channels**:

**Public channel (public contract):** coarse-grained, stable, never confirming existence of keys, tenants, or nonces. For example: `AUTHENTICATION_FAILED`, `REQUEST_INVALID`, `AUTHENTICATION_UNAVAILABLE`.

**Controlled internal channel:** `internal reason` codes such as `SIGNATURE_MISMATCH`, `TIMESTAMP_OUT_OF_WINDOW`, `REPLAY_DETECTED`, `CREDENTIAL_REVOKED`, `REPLAY_STORE_UNKNOWN`. This feeds audits, counters, and test fixtures; never reflect all internal reasons verbatim into HTTP responses.

No single status mapping fits every API: if a public contract has legacy compatibility needs or routes mix authentication schemes, establish a consistent mapping **per API boundary**. The choices below form a **reasoned illustrative profile**, not a universal standard for custom HMAC.

## 3. Placing Errors at the Exact Pipeline Stage

~~~mermaid
flowchart TD
    A["Ingress HTTP request"] --> B{"Protected route? Valid HTTP framing & size?"}
    B -->|Bad framing| C["400; never enters verifier"]
    B -->|Body too large| D["413; resource limit"]
    B -->|Valid| E["Strict HMAC envelope parse"]
    E -->|Syntax error| F["400 or generic 401 per policy"]
    E -->|Valid| G["Exact key ID + credential state + suite policy"]
    G -->|Invalid| H["Generic 401; never leak key state"]
    G -->|Store unavailable| I["503; fail closed"]
    G -->|Allowed| J["Canonical bytes + HMAC compare"]
    J -->|MAC invalid| H
    J -->|MAC valid| K["Timestamp window / nonce format"]
    K -->|Invalid| H
    K -->|Valid| L["Atomic nonce claim after MAC"]
    L -->|ALREADY_USED| H
    L -->|UNKNOWN/timeout| I
    L -->|FIRST_USE| M["Create trusted principal"]
    M --> N{"Authorization tenant/action/resource"}
    N -->|Deny| O["403 or 404 per resource-hiding policy"]
    N -->|Allow| P["Business validation + idempotency"]
    P -->|Conflict| Q["409 per contract"]
    P -->|Pass| R["Execute business; return domain result"]
~~~

Every branch requires an **internal reason**, without necessarily exposing distinct public statuses. Note that a pipeline may check timestamp format/window **before MAC** to reject malformed/stale inputs early; however, **never claim the nonce before MAC validation passes**, preventing nonce poisoning. Actual ordering balances latency, resource cost, and oracle risks and must be explicitly specified.

### Invariants That Must Never Be Violated

- Without a **valid MAC and first-use nonce**, never create an authenticated principal.
- Replay store `UNKNOWN` must never become `FIRST_USE`, even to boost availability.
- Authorization never auto-passes merely because HMAC passed.
- Failures on a protected route must never fall through to an **unprotected** route/controller lacking security filters.
- Never trigger business side effects before authentication and authorization complete.
- Never catch a failure and try another key ID or signing suite to "rescue" a request.

## 4. Internal Taxonomy: Do Not Lump Every Error Into BAD_CREDENTIALS

An internal classification enum can organize errors into these groups:

| Group | Example Internal Reasons | Originating Layer |
| --- | --- | --- |
| `TRANSPORT_PARSE` | `INVALID_HTTP_FRAMING`, `DUPLICATE_SIGNED_HEADER` | Gateway/HTTP adapter |
| `REQUEST_LIMIT` | `BODY_TOO_LARGE`, `HEADER_LIMIT_EXCEEDED` | Ingress/body capture |
| `AUTH_ENVELOPE` | `MISSING_SIGNATURE`, `INVALID_BASE64`, `UNSUPPORTED_SUITE` | HMAC parser |
| `CREDENTIAL_POLICY` | `KEY_NOT_FOUND`, `KEY_DISABLED`, `KEY_REVOKED` | Registry/policy |
| `CRYPTO_VERIFY` | `SIGNATURE_MISMATCH`, `CANONICAL_CONTRACT_MISMATCH` | MAC verifier/conformance |
| `FRESHNESS` | `TIMESTAMP_MALFORMED`, `TIMESTAMP_OUT_OF_WINDOW` | Clock validator |
| `REPLAY` | `REPLAY_DETECTED` | Atomic nonce store: ALREADY_USED |
| `AUTH_DEPENDENCY` | `CREDENTIAL_STORE_UNAVAILABLE`, `REPLAY_STORE_UNKNOWN` | Registry/Redis/HSM |
| `AUTHORIZATION` | `INSUFFICIENT_SCOPE`, `TENANT_DENIED`, `RESOURCE_HIDDEN` | Authorization layer |
| `RATE_LIMIT` | `RATE_LIMIT_EXCEEDED` | Admission/rate limiter |
| `DOMAIN` | `IDEMPOTENCY_PAYLOAD_CONFLICT`, `VALIDATION_FAILED` | Business service |
| `SERVER_ERROR` | `UNEXPECTED_INTERNAL_ERROR` | Application/runtime |

**Do not confuse `CANONICAL_CONTRACT_MISMATCH` with what the server can actually know from a live request.** A server observing a MAC mismatch usually **does not know** whether the client signed the wrong path, body, or headers. Granular mismatch labels belong only where test harnesses or trusted diagnostics hold byte-level evidence.

### Four Minimum States for Nonce Claiming

~~~text
FIRST_USE         -> May proceed to authz.
ALREADY_USED      -> Authentication rejected, internal REPLAY_DETECTED.
UNKNOWN           -> Dependency failure, fail closed.
NOT_EXECUTED      -> Claim skipped because MAC/credential/timestamp failed.
~~~

`NOT_EXECUTED` matters so tests can catch nonce poisoning: requests with invalid MACs must never touch replay state. Logging only `401` fails to reveal whether the nonce was wrongly claimed earlier.

## 5. HTTP Status Decision Table — A Reference Policy

| HTTP | When Appropriate in an HMAC API | Do Not Confuse With |
| --- | --- | --- |
| **400 Bad Request** | Framing, duplicate headers, malformed envelope grammar per contract | Do not default every bad MAC to 400 |
| **401 Unauthorized** | Missing/invalid auth evidence: bad MAC, ineligible key, bad timestamp, replayed nonce | Never use when server lost Redis/vault |
| **403 Forbidden** | Authenticated principal lacks action/tenant/resource permissions | Never use for revoked key or bad MAC |
| **404 Not Found** | Nonexistent resource or existence intentionally hidden per access policy | Never turn all authn failures into 404 |
| **409 Conflict** | Business idempotency key reused with different payload/principal binding | Never treat nonce replay as business conflict |
| **413 Content Too Large** | Body exceeds size limit prior to verification | Never hash truncated body and authenticate |
| **415 Unsupported Media Type** | Route rejects unsupported content type | Never label MAC mismatch as 415 |
| **422 Unprocessable Content** | Domain validation fails after request is parsed | Never assign to bad signatures |
| **429 Too Many Requests** | Rate/quota exceeded per admission policy | Never use for replay-store outages |
| **500 Internal Server Error** | Unexpected bug; never leak stack/secrets | Never return expected MAC details |
| **502/504** | Gateway upstream connection error or timeout at proper boundary | Never use to report wrong secrets |
| **503 Service Unavailable** | Auth dependency unavailable/unknown; must fail closed | Never allow unsigned fallback |

Status codes do not replace a **response schema contract**. If clients must distinguish safely retryable 503s from 401s requiring credential/signing fixes, publish public codes and retry guidance that reveal no sensitive data.

**Note on 401:** per HTTP semantics, 401 pairs with an authentication challenge, so servers should emit an appropriate `WWW-Authenticate` header. Custom HMAC has no universal standard challenge; if emitting `HMAC realm="api"`, **define the exact scheme** and client handling. Never fabricate fake challenges pretending Spring Security supports them natively.

## 6. Minimalist Public Responses, Rich Internal Reasons

A safe `401` response **when the API publishes the matching HMAC scheme**:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: HMAC realm="api"
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "about:blank",
  "title": "Unauthorized",
  "status": 401,
  "detail": "Authentication is required or invalid.",
  "code": "AUTHENTICATION_FAILED",
  "requestId": "req-57a2"
}
~~~

If the API supports multiple schemes or needs another challenge, align `WWW-Authenticate` with that API's authentication spec. This example is a **custom HMAC contract**, not an out-of-the-box standard endpoint/challenge.

The server can write an **internal audit** using a sanitized correlation ID:

~~~json
{
  "event": "HMAC_AUTHENTICATION_FAILED",
  "reason": "REPLAY_DETECTED",
  "route": "payments_create",
  "credentialRevision": "rev-17",
  "requestId": "req-57a2",
  "outcome": "REJECTED"
}
~~~

This metadata is illustrative; never log secrets, raw signatures, bodies, or canonical bytes. Even `credentialRevision` requires access control, retention bounds, and justification. Never put raw key IDs, tenants, or clients into Prometheus labels.

### Public Details to Avoid Returning

~~~json
{
  "error": "NONCE_USED_FOR_EXISTING_KEY",
  "keyId": "partner-a-prod-k004",
  "expectedSignature": "SECRET-DERIVED-MAC",
  "serverCanonicalBytes": "POST\n...",
  "serverClock": "2026-11-28T04:00:00.123456Z"
}
~~~

Such responses aid reconnaissance: confirming key existence, prior nonce usage, active algorithms/contracts, and helping attackers tune requests. **Never return expected MACs, secrets, full canonical bytes, replay namespaces, credential states, or untrusted full paths.**

Exposing granular `serverClock` on authn errors should also be avoided without a supporting threat model and clock-sync mechanism. Clients already have timestamp-window docs and signer SDKs; public 401s should not act as a sensitive debug channel.

## 7. Preventing Credential Oracles and Nonce Oracles

An `oracle` exists when an attacker can infer restricted state from responses, statuses, bodies, headers, or timing.

Examples of unsafe differentiation:

| Input | Unsafe Response | Risk |
| --- | --- | --- |
| Nonexistent Key ID | `404 UNKNOWN_KEY` | Key ID enumeration |
| Existing Key ID, wrong MAC | `401 BAD_SIGNATURE` | Confirms key existence by comparison |
| Revoked Key ID | `403 REVOKED_KEY` | Leaks key lifecycle state |
| Valid MAC, used nonce | `409 NONCE_EXISTS` | Exposes replay state on public API |
| Key lookup error | `401 BAD_KEY` | Masks infra incident and causes futile retries |

A profile can return **public 401 AUTHENTICATION_FAILED** uniformly across missing/unknown/revoked keys, MAC mismatches, invalid/out-of-window timestamps, and replays, while keeping internal reasons distinct for triage.

**Nuance:** if an API already exposes key lifecycle info to **authenticated clients** via an authorized management API, that detail belongs in the **separate admin channel**—not leaked on public HMAC-protected endpoints.

### Timing Side Channels

Returning a uniform 401 does not automatically make cases indistinguishable. An unknown key might return early whereas a known key runs HMAC, body hashing, and Redis; statistical latency measurement could reveal state.

Mitigations depending on threat model:

- Keep response shapes/statuses identical across sensitive credential errors.
- Bound rates, body sizes, and request budgets.
- Compare MAC bytes with a timing-resistant API like `MessageDigest.isEqual`; never claim the **entire pipeline** is constant-time.
- Never fall back through multiple keys/algorithms to "equalize timing."
- Measure timing and enumeration exposure in test environments.
- For unknown keys, consider bounded dummy work **if the threat model requires it**, ensuring it creates no DoS vector and never treats a dummy secret as real.

An entire HTTP stack has no strict constant-time guarantee; the goal is minimizing leakage within practical bounds and monitoring probing.

## 8. 401: Identifying Authentication Failure Without Guiding Bypass

In stateful HMAC models, the following typically share a generic 401:

- Missing credentials/signature on an HMAC-required route.
- Invalid signature encoding or wrong signature length for the suite.
- Key ID missing from registry, not ACTIVE, expired, or revoked.
- Suite ID/key version disallowed for the credential/route.
- MAC does not match canonical bytes or the exact key ID's secret.
- Timestamp out of window or invalidly formatted in the auth proof.
- Nonce violates grammar or is already claimed.
- Client/credential disabled prior to principal creation.

**Never** treat all 401s as the same root cause inside the SDK. Clients should know 401 means **no authenticated identity**; safe remediation is checking signer/key config, clock, nonce generation, and contract via authorized debug channels.

An SDK **must never switch HMAC-SHA512→HMAC-SHA256**, retry an older key, disable body hashing, or drop nonces simply on receiving 401. That is an algorithm/key downgrade.

### 401 Should Not Arise After Principal Creation

If HMAC passes, first-use nonce is claimed, and the principal is authenticated—yet lacks `SCOPE_PAYMENT_CREATE`—return 403 (or 404 under resource-hiding), never 401 that tricks the caller into signing a futile retry.

## 9. Freshness Errors Are Authentication Failures, Not Proven Replays

For a profile accepting timestamps in a symmetric window:

\[
t_{\mathrm{server}}-W \le t_{\mathrm{signed}}
\le t_{\mathrm{server}}+W
\]

Example `W = 5 minutes`:

| Signed Timestamp, Clock=04:00:00Z | Internal Reason | Public |
| --- | --- | --- |
| 03:54:59Z | `TIMESTAMP_OUT_OF_WINDOW` | Generic 401 |
| 03:55:00Z | Valid (inclusive boundary) | Continue verification |
| 04:00:00Z | Valid | Continue verification |
| 04:05:00Z | Valid (inclusive boundary) | Continue verification |
| 04:05:01Z | `TIMESTAMP_OUT_OF_WINDOW` | Generic 401 |
| Wrong format/time zone per contract | `TIMESTAMP_MALFORMED` | Generic 401 |

This is an **illustrative policy**; contracts may permit only past timestamps or define different boundaries. Tests must use `Clock.fixed` rather than wall-clock time for golden fixtures.

If an old request returns 401 **because the timestamp expired**, that proves nothing about the nonce guard blocking replay. Test replays **while the timestamp remains valid**, observing internal `REPLAY_DETECTED`.

### Client Retries Under Clock Skew

Do not let clients probe 401s to guess exact server time and re-sign with stepping offsets. Guide NTP/UTC synchronization and provide validated signer SDKs; deeper troubleshooting belongs in authenticated support/admin workflows.

When a client retries after fixing its clock, it must generate a **fresh nonce** and new signature while preserving business idempotency. Never reuse stale nonces/signatures or edit timestamps while keeping old signatures.

## 10. Replay: When 401, When 409, When 503?

Three scenarios look similar to clients yet belong to different layers:

| Scenario | Server Evidence | Conclusion | Suggested Public Status |
| --- | --- | --- | --- |
| Identical signed request, nonce already claimed | Valid MAC, Redis returns `ALREADY_USED` | **Authentication replay** | Generic 401 |
| Redis times out on claim request | Unknown whether nonce was written | **Authentication unavailable** | 503 |
| Client retries with fresh nonce, same idempotency key, different payload | New auth passed, business key conflict | **Business conflict** | 409 |

**Never** return 409 solely because a nonce was already used. Nonces prevent authentication-proof replay, not business resource conflicts under idempotency semantics. Conversely, a valid fresh-nonce request colliding on a business key can return a cached business outcome or 409 **after** passing authentication and authorization.

### TTL and Status When Nonces Expire

Under a ±W timestamp window, nonce records must survive at least until the proof is no longer accepted. Measuring TTL from claim time, a conservative setting is:

\[
TTL_{\mathrm{nonce}} \ge 2W+\varepsilon
\]

with margin `ε` for calculated clock skew and timing precision. With W=5 minutes, an illustrative config is 11 minutes; **not a universal rule for all APIs**.

If a record evicts early, the server can treat a replay as first-use. That is a **security violation**, not a client conflict solvable via 409. Fault-injection and retention tests are required.

## 11. Dependency Failures: Return 503 Without Pretending the Signature Failed

If the server depends on a credential registry, secret manager/KMS/HSM, or shared replay store to authenticate, those dependencies sit inside the **security boundary**. When they fail:

- Never treat "no response" from the registry as "key not found."
- Never turn Redis `UNKNOWN` into `FIRST_USE`.
- Never use a fallback/global secret to let requests through.
- Never try another algorithm because an HSM/provider is unavailable.
- Never create an authenticated principal without complete decisive proof.

Illustrative public response:

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "about:blank",
  "title": "Service Unavailable",
  "status": 503,
  "detail": "Authentication is temporarily unavailable.",
  "code": "AUTHENTICATION_UNAVAILABLE",
  "requestId": "req-57a3"
}
~~~

`Retry-After` helps when the server has a **reasonable, publishable recovery estimate**; do not invent a fixed value when outage duration is unknown. On sensitive POSTs, clients must account for the **unknown outcome** of the prior attempt rather than blindly retrying business actions without idempotency.

### The Nonce Claim "Lost ACK" Failure

~~~mermaid
sequenceDiagram
    participant V as HMAC Verifier
    participant R as Redis Primary
    participant B as Business
    V->>R: SET replayKey 1 NX PX TTL
    R->>R: May have written nonce
    R--xV: Response dropped / timeout
    V-->>V: Claim result UNKNOWN
    Note over B: Business must NOT be called
    V-->>V: 503 fail closed
~~~

If a gateway receives an upstream 503, it must never rewrite it to 401 `INVALID_SIGNATURE` and hide the outage. **Dependency failures** must surface as availability issues for monitoring/SLOs without exposing vault/Redis hostnames to callers.

### Caution Around 500/502/504

At a reverse proxy, 502 or 504 can reflect upstream connection or timeout failures. Inside the app, an `AuthenticationServiceException` caused by an unavailable nonce/secret store often maps to 503. Every boundary need not return the exact same code, yet an **end-to-end contract** and crisp audit reasons are needed so support distinguishes infra outages from bad credentials.

## 12. 403 or 404: Valid HMAC Without Permission

Most server-to-server HMAC APIs follow this sequence:

~~~text
HMAC + credential ACTIVE + timestamp + nonce first-use
    -> authenticatedPrincipal(clientId, ownerTenant, grants)
    -> authorization(route, requestedTenant, resourceId)
    -> business
~~~

A valid signature stops `X-Tenant-Id` from being altered **after signing**, yet does not prove the client is entitled to the requested tenant. A principal `partner-a` belonging to `tenant-a` can validly sign a request querying `tenant-b`; that is **authentication pass, authorization deny**.

| Scenario | Decision | Public |
| --- | --- | --- |
| No valid authentication | No principal created | 401 |
| Authenticated principal lacks `PAYMENT_CREATE` | Deny action | 403 |
| Principal lacks grant for `tenant-b` | Deny tenant | 403 or 404 per policy |
| Resource ID does not exist | Resource lookup | 404 |
| Resource exists in another tenant, hiding policy active | Do not confirm resource existence | 404 |
| Resource exists, principal authorized | Execute business | Domain response |

### When Should 404 Hide Resource Existence?

If another tenant's resources have guessable IDs, returning 403 for real IDs and 404 for nonexistent IDs creates a **resource enumeration oracle**. A policy can return 404 both when a resource does not exist and when the caller cannot view it. Ensure:

- Identical response shape/status per policy for equivalent callers.
- Zero existence leakage via body, timing, ETag, cache, or headers.
- Restricted internal logging of `TENANT_DENIED` or `RESOURCE_HIDDEN`.
- Never fetch another tenant's resource directly prior to enforcing tenant-scoped queries.

**Do not force every authorization failure to 404.** For action-level permissions on visible resources, 403 is usually clearer and more accurate.

### Is the Nonce Consumed When Authorization Denies?

When nonces are claimed prior to authorization, requests receiving 403/404 still consume the nonce. That is consistent: the authentication proof was used. Once permissions are fixed or when retrying, the client must mint a fresh timestamp, nonce, and signature rather than clearing the old nonce.

## 13. 400: Malformed HTTP/Headers and the Parse-vs-Authn Boundary

An HMAC server distinguishes two error classes:

**HTTP framing/syntax errors independent of any secret:** malformed request lines, conflicting `Content-Length`, `Transfer-Encoding` ambiguity, header count/length overflows, duplicate security headers, or unparseable encodings. Typically `400 Bad Request` or the matching limit status.

**Valid HTTP requests with bad authentication proof:** wrong key ID, MAC mismatch, out-of-window timestamp, used nonce. Typically generic `401`.

Borderline cases like non-Base64 `X-Signature` or missing `X-Key-Id` can map to 400 or 401 per the **public contract**, provided it is consistent and forms no credential oracle.

### Duplicate Signed Headers

~~~http
POST /api/hmac/payments HTTP/1.1
X-Key-Id: partner-a-prod-k004
X-Key-Id: partner-b-prod-k007
X-Timestamp: 2026-11-28T04:00:00Z
X-Nonce: nonce-example
X-Signature: ...
~~~

If the gateway takes `first` while Spring takes `last`, the verifier could compute HMAC under a different key or bind the wrong identity. For security-critical fields, enforce **reject duplicate/ambiguous input**, never picking arbitrarily by implementation. Never "fix" mismatches by trying both canonicalizations.

### 400 Must Never Lead to Route Bypass

Some application routers dispatch malformed signed requests to error controllers or fallback routes **lacking protection**, inadvertently running business logic. Ensure:

- Protected routes never drop authn across handler mapping edge cases.
- Parsers/security filters handle errors before business logic.
- Gateway and backend agree on framing, target normalization, and duplicate headers.
- Zero request-smuggling ambiguity creating two different requests across two trust boundaries.

Tests need a positive control on the same route: if a client signed properly yet proxy rewrites broke it, R1 may already have returned 401, so R2 also returning 401 fails to prove the replay guard works.

## 14. 413 and 415: Resource and Media-Type Errors Before Computing HMAC

Servers cap raw bodies, header counts, and signed metadata so attackers cannot exhaust memory/CPU before authentication.

### Oversized Body

If a route caps bodies at 1 MiB, a 2 MiB raw payload must be rejected at the limit, typically `413 Content Too Large`. Never:

- Buffer the entire payload unboundedly before noticing the limit.
- Truncate at 1 MiB, hash the slice, and authenticate.
- Proceed into business logic with a truncated body.
- Claim a nonce before capturing full valid signed body bytes/MAC.

In WebFlux, use bounded aggregation/streaming with backpressure and release `DataBuffer` on error/cancel; Servlet can use a bounded wrapper/filter. Limits must count **actual bytes** and handle missing/lying `Content-Length`.

### Unsupported Content-Type

`415 Unsupported Media Type` fits when an endpoint accepts only `application/json` and the caller sends `text/plain`. If `Content-Type` is a signed header, the server must agree on the **exact signed value**. Never rewrite `Content-Type` and verify under a different canonical representation.

### `422` Errors Post-Authentication

A request with valid MAC/nonce, supported media type, and valid JSON that violates domain validation can return 422 (per contract). That is a **business/content failure**; the nonce stays consumed and must not be rolled back to let callers resend the old signature. Fixing the payload requires re-signing with a fresh nonce.

## 15. 429: Rate Limiting, Admission Control, and Anti-Replay

`429 Too Many Requests` tells callers they exceeded quota/rate policies. It can trigger pre-auth (by IP/gateway identity) or post-auth (by authenticated client identity).

| Limiter Position | Trusted Identity | Notes |
| --- | --- | --- |
| Pre-auth | IP/connection/gateway workload | IPs may be NATed/shared/spoofed if forwarded headers are blindly trusted |
| Post-auth | Registry-resolved principal/client | MAC/timestamp/nonce must pass before trusting identity |
| Business quota | Tenant/action/resource grant | Tied to authorization/business rules |

**429 is not replay rejection.** A repeated request blocked early by a 429 limiter never reaches nonce checks, so anti-replay tests must run unthrottled or assert **internal claim outcomes**.

If throttling runs post-authentication, the nonce is typically already claimed when 429 returns. If pre-MAC, the nonce usually stays unclaimed. Publish this **behavior for SDK retry logic**. Never let SDKs reuse the same signed nonce "because it only returned 429," ignoring cases where the nonce was already claimed.

### Retry-After

When determinable, `Retry-After` on 429 helps clients back off. HMAC retries must still sign a **fresh request with a fresh timestamp/nonce** per policy; side-effecting POSTs must preserve the business idempotency key and check prior outcomes. Never use `Retry-After` as an excuse to downgrade algorithms or keys.

## 16. 409: Business Idempotency Conflicts Are Not HMAC Replays

A payment request may pass authentication and fail to return its response. A valid client retry needs:

~~~text
Business intent: CREATE_PAYMENT(pay-401)
Idempotency-Key: intent-pay-401

Attempt 1:
  Timestamp T1, nonce N1, signature HMAC1
  HTTP response dropped; business outcome may have committed

Attempt 2:
  Fresh timestamp T2, fresh nonce N2, fresh signature HMAC2
  Idempotency-Key remains intent-pay-401
  Server may return cached result if payload/principal match
~~~

An **exact replay of Attempt 1** carrying N1 must be rejected at authentication (generic 401), never reaching the idempotency handler.

Distinguishing outcomes:

| Scenario | HMAC + Nonce | Business Check | Public |
| --- | --- | --- | --- |
| Initial R1 | Valid MAC, fresh N1 | New intent | Business 2xx/201/202 |
| Exact replay of R1 | Valid MAC, used N1 | **Never runs** | 401 |
| R2 same intent, fresh N2, same payload/principal | Auth passes | May return stored result | 2xx per contract |
| R3 same intent, fresh N3, different payload | Auth passes | Binding conflict | 409 |
| R4 same intent key, different tenant/action | Auth passes | Deny or conflict by identity binding | 403/404/409 per policy |

`Idempotency-Key` must be HMAC-protected or otherwise bound to principal, tenant, action, and body digest against tampering. The idempotency store must be atomic/transactional with business side effects; nonce stores **cannot** guarantee exactly-once business execution alone.

### Unknown Outcome When Response Drops

If the connection drops **after** business commit, the caller does not know whether the transaction succeeded. Seeing a 5xx/timeout never proves "the server did nothing." Rely on idempotency keys, authorized status lookups, or reconciliation. Never advise retrying old signed requests by deleting nonces server-side.

## 17. Error Precedence: When One Request Has Multiple Flaws

A single request might simultaneously have:

- Oversized body.
- Expired timestamp.
- Bad signature.
- Revoked Key ID.
- Unauthorized tenant.
- Unavailable Redis.

Do not build a naive "error order" that evaluates everything and returns the first detailed failure—that wastes resources and opens oracles. Establish an **error precedence policy** anchored to layers and resource bounds:

1. **Ingress security:** reject invalid HTTP framing, smuggling, or oversized headers/bodies immediately.
2. **Auth envelope grammar:** reject ambiguous/malformed envelope fields per API contract.
3. **Credential/key/suite eligibility:** exact lookup without leaking key existence.
4. **MAC proof:** compute over server-constructed canonical bytes; failure → generic 401.
5. **Freshness and atomic replay:** timestamp validation and nonce claim post-MAC; map per table.
6. **Authorization:** runs only on an authenticated principal.
7. **Business:** media/content/idempotency/domain checks per route policy; never reach business prior to authn.

Timestamp grammar/window may be checked before MAC to shed load, yet **never claim nonces on bad MACs**. Whether media-type/body-size runs in step 1 or later depends on ingress/resource policies; preserve **fail-closed and zero business side effects** in all cases.

### An Observability Principle for Failures

**Internal reasons must report only what the server actually knows.** When Redis fails to connect, never log `REPLAY_DETECTED`. When only a MAC mismatch is observed, do not log `CLIENT_SIGNED_WRONG_URI` unless diagnostic golden bytes actually prove it.

## 18. Key Rotation and Algorithm Agility: Preserving Error Semantics During Overlap

During a K3/K4 overlap, the server may allow both keys to be ACTIVE:

| Request | Credential Policy | Authentication Outcome |
| --- | --- | --- |
| Header K4, MAC with secret K4 | K4 ACTIVE | Passes if nonce is fresh |
| Header K4, MAC with secret K3 | K4 ACTIVE | Generic **401**, MAC mismatch |
| Header K3, MAC with secret K3 | K3 ACTIVE in grace | Passes per policy |
| Header K3, valid MAC K3 | K3 REVOKED | Generic **401**, no resurrection |
| Header K4, disallowed suite V1 | K4 allows V2 only | Generic **401**, no fallback |
| HSM provider unavailable | Cannot compute MAC | **503** dependency, not "bad signature" |

Never iterate across all secrets/suites to find a matching MAC—that invites key confusion and downgrades. Bind `X-Key-Id` and suite selector in the signature or a security-reviewed versioned contract.

### Downgrade and Error Messages

Clients must never receive `401 SIGNATURE_FAILED` and automatically retry an older V1 secret. Overly specific errors like "key K4 only accepts V1" feed migration intel to attackers. Upgrade guidance belongs in **authenticated provisioning/management channels**, safe capability metadata, and deprecation notices—not responses to invalid signatures on protected APIs.

### Key Revocation vs. Availability

When the credential registry authoritatively reports `REVOKED` → generic 401. When the registry **times out or returns data of unverifiable freshness** → 503/fail closed per security requirements; never report `KEY_NOT_FOUND`. That distinction is vital during incident response.

## 19. Gateways/Proxies: One HTTP Status Can Mutate Across Hops

Two topologies:

**Gateway verifies HMAC:** gateway runs MAC/timestamp/nonce claims, passing a trusted identity assertion to the backend via mTLS/signed internal assertion. Backend **rejects** client-sent `X-Authenticated-Client`. Gateway returns or forwards accurate public errors on failed authn and never mints assertions for replayed requests.

**Backend verifies HMAC:** gateway forwards signed headers/body/URI per contract. If the gateway rewrites `/public/payments` → `/internal/payments`, the canonical target must be explicitly defined. Backend never blindly trusts caller-sent `X-Original-URI`.

~~~mermaid
flowchart LR
    C["HMAC client"] --> G["Gateway/WAF"]
    G --> V["HMAC verifier"]
    V --> N[("Atomic nonce authority")]
    V --> A["Authorization"]
    A --> B["Business"]
    V -. "Internal reason enum" .-> T["Security audit/metrics"]
    G -. "Public status contract" .-> C
~~~

### What Can Proxies Break?

| Scenario | Consequence |
| --- | --- |
| Gateway turns backend 401 into 200 + JSON "error" | Client misinterprets outcome, may retry/read wrong |
| Gateway turns Redis 503 into 401 | Hides dependency outage; clients pointlessly rotate keys |
| Gateway returns 502 HTML exposing upstream internals | Leaks topology/log data |
| CDN caches authn/authorization responses | Leaks data or serves stale errors out of context |
| Proxy normalizes signed path/body off-contract | MAC mismatches falsely blamed on "bad secret" |
| Gateway and backend emit different challenge schemes | SDKs cannot parse responses uniformly |
| Both gateway and backend claim client nonce twice | First valid request gets flagged as replay |
| Client injects identity/forwarded headers | Authentication/tenant policy bypass |

Apply `Cache-Control: no-store` to sensitive authentication errors; align caching, cookies, and auth headers on protected responses. Upstream errors must emit **sanitized** public bodies without stack traces or hostnames; send traces/correlation IDs strictly through ACL-protected internal channels.

### Note on 502/504

A gateway experiencing genuine upstream connect failures or timeouts may emit 502/504 per its own semantics. Do not force those into 401 "for uniformity"; they are not evidence of invalid client credentials. SDKs should distinguish 5xx/timeouts from 401 and perform idempotent retries.

## 20. Standardizing Public Error Schemas with Problem Details

You can base public responses on **Problem Details for HTTP APIs** (RFC 9457), paired with a documented, versioned custom `code`:

~~~json
{
  "type": "about:blank",
  "title": "Unauthorized",
  "status": 401,
  "detail": "Authentication is required or invalid.",
  "code": "AUTHENTICATION_FAILED",
  "requestId": "req-57a2"
}
~~~

`type`, `title`, `status`, and `detail` come from Problem Details; `code` and `requestId` are API **extensions**. When `type="about:blank"`, `title` typically matches the HTTP status phrase; for custom types, publish stable organization-owned documentation URIs.

### Recommended Response Profile

| HTTP Status | Public Code | Safe Detail |
| --- | --- | --- |
| 400 | `REQUEST_INVALID` | "Request syntax is invalid." |
| 401 | `AUTHENTICATION_FAILED` | "Authentication is required or invalid." |
| 403 | `ACCESS_DENIED` | "You are not permitted to perform this operation." |
| 404 | `RESOURCE_NOT_FOUND` | "Resource was not found." |
| 409 | `IDEMPOTENCY_CONFLICT` | "The request conflicts with a previously recorded operation." |
| 413 | `REQUEST_TOO_LARGE` | "Request exceeds the supported size." |
| 415 | `MEDIA_TYPE_UNSUPPORTED` | "Content type is not supported." |
| 422 | `VALIDATION_FAILED` | "Request content failed validation." |
| 429 | `RATE_LIMITED` | "Request rate limit exceeded." |
| 500 | `INTERNAL_ERROR` | "The service could not process this request." |
| 503 | `AUTHENTICATION_UNAVAILABLE` | "Authentication is temporarily unavailable." |

You do not need identical `code` strings for auth-dependency 503s vs. business-dependency 503s if the API defines distinct semantics, yet keep codes **restrained** so internal topology stays opaque. For `404` resource hiding, **never** expose `RESOURCE_IN_OTHER_TENANT` publicly.

### Policy Headers

- `Content-Type: application/problem+json` for Problem Details payloads.
- `Cache-Control: no-store` on sensitive/authenticated workflow failures.
- Appropriate `WWW-Authenticate` on 401 if the API uses a challenge scheme.
- `Retry-After` on 429/503 when reliable retry guidance exists.
- Server-generated or strictly validated correlation `requestId`, never echoing unbounded raw user headers.

Never serialize stack traces, exception classes, token-bearing raw URIs/queries, key IDs, signatures, or expected digests into public JSON.

## 21. Java 17: Mapping Internal Reasons to the Public Contract

Place the mapping in a **pure, side-effect-free** class so Servlet and WebFlux adapters share and unit-test it consistently.

~~~java
enum HmacFailure {
    MALFORMED_HTTP,
    INVALID_SECURITY_ENVELOPE,
    BODY_TOO_LARGE,
    MEDIA_TYPE_UNSUPPORTED,
    RATE_LIMIT_EXCEEDED,

    KEY_UNKNOWN,
    KEY_DISABLED,
    KEY_REVOKED,
    SUITE_DISALLOWED,
    SIGNATURE_MISMATCH,
    TIMESTAMP_INVALID,
    NONCE_REPLAYED,

    CREDENTIAL_STORE_UNAVAILABLE,
    NONCE_STORE_UNKNOWN,
    CRYPTO_RUNTIME_UNAVAILABLE,

    ACCESS_DENIED,
    RESOURCE_HIDDEN,
    IDEMPOTENCY_CONFLICT,
    DOMAIN_VALIDATION_FAILED,
    INTERNAL_ERROR
}

record PublicProblem(
    int status,
    String code,
    String title,
    String detail,
    boolean authenticationChallenge
) {}

final class HmacErrorPolicy {
    private HmacErrorPolicy() {}

    static PublicProblem map(HmacFailure failure) {
        return switch (failure) {
            case MALFORMED_HTTP ->
                problem(400, "REQUEST_INVALID",
                    "Bad Request",
                    "Request syntax is invalid.", false);

            case BODY_TOO_LARGE ->
                problem(413, "REQUEST_TOO_LARGE",
                    "Content Too Large",
                    "Request exceeds the supported size.", false);

            case MEDIA_TYPE_UNSUPPORTED ->
                problem(415, "MEDIA_TYPE_UNSUPPORTED",
                    "Unsupported Media Type",
                    "Content type is not supported.", false);

            case RATE_LIMIT_EXCEEDED ->
                problem(429, "RATE_LIMITED",
                    "Too Many Requests",
                    "Request rate limit exceeded.", false);

            case KEY_UNKNOWN, KEY_DISABLED, KEY_REVOKED,
                 INVALID_SECURITY_ENVELOPE, SUITE_DISALLOWED,
                 SIGNATURE_MISMATCH, TIMESTAMP_INVALID,
                 NONCE_REPLAYED ->
                problem(401, "AUTHENTICATION_FAILED",
                    "Unauthorized",
                    "Authentication is required or invalid.", true);

            case CREDENTIAL_STORE_UNAVAILABLE,
                 NONCE_STORE_UNKNOWN,
                 CRYPTO_RUNTIME_UNAVAILABLE ->
                problem(503, "AUTHENTICATION_UNAVAILABLE",
                    "Service Unavailable",
                    "Authentication is temporarily unavailable.",
                    false);

            case ACCESS_DENIED ->
                problem(403, "ACCESS_DENIED",
                    "Forbidden",
                    "You are not permitted to perform this operation.",
                    false);

            case RESOURCE_HIDDEN ->
                problem(404, "RESOURCE_NOT_FOUND",
                    "Not Found",
                    "Resource was not found.", false);

            case IDEMPOTENCY_CONFLICT ->
                problem(409, "IDEMPOTENCY_CONFLICT",
                    "Conflict",
                    "The request conflicts with an existing operation.",
                    false);

            case DOMAIN_VALIDATION_FAILED ->
                problem(422, "VALIDATION_FAILED",
                    "Unprocessable Content",
                    "Request content failed validation.", false);

            case INTERNAL_ERROR ->
                problem(500, "INTERNAL_ERROR",
                    "Internal Server Error",
                    "The service could not process this request.", false);
        };
    }

    private static PublicProblem problem(
            int status, String code, String title,
            String detail, boolean challenge) {
        return new PublicProblem(
            status, code, title, detail, challenge);
    }
}
~~~

**Intentional design:** multiple internal failures collapse onto `AUTHENTICATION_FAILED`. `MALFORMED_HTTP` uses 400 in this profile, though an API can map `INVALID_SECURITY_ENVELOPE` to 400 instead of 401 if contract and threat model warrant it. Any adjustment requires **review** and test updates, never publicly distinguishing key existence.

### Never Source This Enum from Untrusted Input

`HmacFailure` must be emitted solely by **internal security adapters/providers**—never accept an `X-Failure-Reason` header from a client and map it. Nor should `PublicProblem` ever include internal reasons, raw exception messages, or secret-derived values.

### Never Swallow Redis Failures

~~~java
// WRONG: turns a dependency outage into blaming the client.
try {
    return nonceStore.claim(key);
} catch (RuntimeException ex) {
    throw new BadCredentialsException("bad_signature");
}

// RIGHT CLASSIFICATION: authentication is unavailable.
try {
    return nonceStore.claim(key);
} catch (RuntimeException ex) {
    throw new HmacServiceUnavailableException(
        HmacFailure.NONCE_STORE_UNKNOWN);
}
~~~

`HmacServiceUnavailableException` is a project-defined class (or equivalent exception type), not a built-in API. Production requires audit events, circuit breaker policies, and consistent adapter error handling so raw exceptions never escape publicly.

## 22. Spring Security Servlet: AuthenticationEntryPoint and AccessDeniedHandler

In Spring MVC / Spring Security 6, HMAC filters can throw `AuthenticationException` **before requests reach `DispatcherServlet`**. `@RestControllerAdvice` does not automatically handle all filter-chain errors. Authentication errors therefore belong in a proper **security entry point / failure handler**.

### AuthenticationEntryPoint Example

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.util.LinkedHashMap;
import java.util.Map;
import org.springframework.http.MediaType;
import org.springframework.security.core.AuthenticationException;
import org.springframework.security.web.AuthenticationEntryPoint;

final class HmacProblemEntryPoint implements AuthenticationEntryPoint {
    private final ObjectMapper objectMapper;

    HmacProblemEntryPoint(ObjectMapper objectMapper) {
        this.objectMapper = objectMapper;
    }

    @Override
    public void commence(
            HttpServletRequest request,
            HttpServletResponse response,
            AuthenticationException cause)
            throws IOException {
        // Entry point handles authentication failures only;
        // never route infrastructure outages here as 401.
        PublicProblem p =
            HmacErrorPolicy.map(HmacFailure.SIGNATURE_MISMATCH);

        response.setStatus(p.status());
        response.setContentType(
            "application/problem+json");
        response.setCharacterEncoding("UTF-8");
        response.setHeader("Cache-Control", "no-store");

        // Use only when the API defines this HMAC scheme.
        response.setHeader(
            "WWW-Authenticate", "HMAC realm=\"api\"");

        String requestId =
            String.valueOf(request.getAttribute("trustedRequestId"));
        // Production: requestId is generated/sanitized server-side;
        // never reflect raw headers from the client.

        Map<String, Object> payload = new LinkedHashMap<>();
        payload.put("type", "about:blank");
        payload.put("title", p.title());
        payload.put("status", p.status());
        payload.put("detail", p.detail());
        payload.put("code", p.code());
        payload.put("requestId", requestId);

        objectMapper.writeValue(
            response.getOutputStream(), payload);
    }
}
~~~

**Limitations and notes:**

- This is a **401 adapter**, not a global handler for every `HmacFailure`. Redis/vault/provider outages must route through a **503 fail-closed** path rather than forcing everything into `AuthenticationEntryPoint`.
- `trustedRequestId` must be assigned and bounded by trusted middleware. If absent, generate a server-side ID; using `String.valueOf(null)` here merely illustrates a missing fallback.
- `WWW-Authenticate: HMAC realm="api"` applies only when the application defines that scheme explicitly.
- Never put `cause.getMessage()` or raw exceptions into the payload.
- Once a response is committed, handlers cannot safely change status/body; authentication must finish before writing responses.

### AccessDeniedHandler

For authenticated principals lacking scope/tenant grants, use `AccessDeniedHandler` to emit 403 or resource-hiding 404 per policy. Never reuse the 401 entry point to mask an already-authenticated principal:

~~~java
// Pseudocode: authorization policy must distinguish
// action denied from resource existence hiding.
if (principalAuthenticated && !authorized) {
    var p = HmacErrorPolicy.map(
        hideResourceExistence
            ? HmacFailure.RESOURCE_HIDDEN
            : HmacFailure.ACCESS_DENIED);
    writeProblemResponse(response, p);
}
~~~

`writeProblemResponse` is a project helper; serialize standard bodies with `no-store` and never leak resource existence via logs or public responses.

### Placement in SecurityFilterChain

~~~java
// Spring Security 6 Servlet configuration snippet.
// Integrate route matchers, actual HMAC filter,
// and other application exception handlers.
http.exceptionHandling(ex -> ex
    .authenticationEntryPoint(hmacProblemEntryPoint)
    .accessDeniedHandler(hmacAccessDeniedHandler));
~~~

If the HMAC filter sits before `ExceptionTranslationFilter`, the filter itself may need to catch and delegate to the entry point; never assume one handler catches exceptions at arbitrary filter positions. Test using `@SpringBootTest` + `@AutoConfigureMockMvc` with the **real filter chain**, not standalone controllers.

## 23. Spring WebFlux: ServerAuthenticationEntryPoint and Reactive Errors

In Spring WebFlux, authentication runs inside `SecurityWebFilterChain` and often uses `ReactiveAuthenticationManager`. Errors bypass `DispatcherServlet` and must be handled within the reactive security chain, especially when claiming nonces with `ReactiveStringRedisTemplate`.

### 401 Entry Point Example

~~~java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.nio.charset.StandardCharsets;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.UUID;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.security.core.AuthenticationException;
import org.springframework.security.web.server.ServerAuthenticationEntryPoint;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

final class HmacReactiveEntryPoint
        implements ServerAuthenticationEntryPoint {

    private final ObjectMapper mapper;

    HmacReactiveEntryPoint(ObjectMapper mapper) {
        this.mapper = mapper;
    }

    @Override
    public Mono<Void> commence(
            ServerWebExchange exchange,
            AuthenticationException ignored) {

        var response = exchange.getResponse();
        if (response.isCommitted()) {
            return Mono.empty();
        }

        PublicProblem problem =
            HmacErrorPolicy.map(HmacFailure.SIGNATURE_MISMATCH);

        response.setStatusCode(HttpStatus.UNAUTHORIZED);
        response.getHeaders().setContentType(
            MediaType.parseMediaType("application/problem+json"));
        response.getHeaders().setCacheControl("no-store");

        // Use only when the API defines the HMAC challenge.
        response.getHeaders().set(
            HttpHeaders.WWW_AUTHENTICATE, "HMAC realm=\"api\"");

        Map<String, Object> payload = new LinkedHashMap<>();
        payload.put("type", "about:blank");
        payload.put("title", problem.title());
        payload.put("status", problem.status());
        payload.put("detail", problem.detail());
        payload.put("code", problem.code());

        // Use server-generated ID rather than reflecting
        // unbounded user-supplied strings.
        payload.put("requestId",
            UUID.randomUUID().toString());

        final byte[] bytes;
        try {
            bytes = mapper.writeValueAsBytes(payload);
        } catch (JsonProcessingException ex) {
            return Mono.error(ex);
        }

        var buffer = response.bufferFactory().wrap(bytes);
        return response.writeWith(Mono.just(buffer));
    }
}
~~~

This adapter is **specifically for 401 authentication failures**. Never send Redis-timeout `AuthenticationServiceException`s into generic 401 handling. Dependency errors need a **503 fail-closed** mapping at a defined layer (failure handler or pre-commit exception mapper) without dropping reactive context.

### Reactive-Specific Hazards

- Never call `block()` or blocking Redis clients on the Netty event loop.
- When capturing HMAC bodies from `Flux<DataBuffer>`, enforce byte caps, handle complete/error/cancel signals, and release pooled buffers.
- Never manually `subscribe()` a replay claim outside the security chain; it can run late or detach from the auth decision.
- `Mono.empty()` from a dropped nonce-store response **must never** count as authentication success.
- Once a response commits, status/body cannot be altered; authentication must finish before streaming business responses.
- `ReactiveSecurityContextHolder` is populated only after MAC/timestamp/nonce pass.
- Shadow verification or audit observers must neither mutate context nor claim the nonce a second time.

### Reactive Claim Must Distinguish Three Outcomes

~~~java
// Reactor pseudocode: project-owned classes/variables.
return verifyMacAndTimestamp(proof)
    .flatMap(verified ->
        nonceStore.claim(
            verified.trustedCredentialId(),
            verified.nonce(),
            verified.ttl())
        .flatMap(result -> switch (result) {
            case FIRST_USE -> Mono.just(
                verified.toAuthentication());
            case ALREADY_USED -> Mono.error(
                new BadCredentialsException(
                    "authentication_failed"));
            case UNKNOWN -> Mono.error(
                new AuthenticationServiceException(
                    "authentication_unavailable"));
        })
    );
~~~

If `nonceStore.claim(...)` emits a reactive error, map it to `AuthenticationServiceException` or the matching internal dependency exception; **never** use `onErrorReturn(FIRST_USE)`. The flow above is pseudocode highlighting semantics, not copy-pasteable production code without the supporting adapters.

## 24. Distinguishing Exception Types and Public Errors: No Catch-All

Sound error policy does not stop at an enum switch; the throwing layers must also classify accurately:

| Source | Exception / Result | Handling Path |
| --- | --- | --- |
| MAC mismatch | Authentication failure | 401 entry point |
| Unknown/revoked credential | Authentication failure | 401 entry point, distinct internal reason |
| Timestamp/nonce replay | Authentication failure | 401 entry point |
| Redis claim timeout | Dependency unavailable | 503 error adapter, fail closed |
| Secret store timeout | Dependency unavailable | 503 error adapter, fail closed |
| Tenant/action denied | Access denied | 403/404 handler per policy |
| Validation/business idempotency | Domain exception | Controller/domain error mapper |
| Unexpected bug | Internal server error | Sanitized 500, alert |
| Gateway upstream timeout | Proxy-level error | 504/502 per boundary |

Two dangerous anti-patterns:

~~~java
// WRONG: every exception turns into BAD_CREDENTIALS.
// Even a Redis outage gets blamed on the client.
catch (Exception ex) {
    throw new BadCredentialsException("signature_invalid");
}

// WRONG: 401 is swallowed and execution proceeds to controller.
catch (AuthenticationException ex) {
    logger.warn("bad auth");
    filterChain.doFilter(request, response);
}
~~~

Right principle: every security failure **terminates the request flow** at an explicit boundary. Only authenticated/authorized branches invoke controllers or downstream handlers. Translate exceptions into public responses **exactly once**, avoiding writing partial bodies and rethrowing so gateways emit conflicting statuses.

### Internal Reasons Need Typed Data, Not Exception-Message Parsing

Never write `if (exception.getMessage().contains("nonce")) ...`. Emit typed exceptions/results (enums) from the verifier carrying route/stage/category metadata, and map them in the policy layer. Never echo `getMessage()` containing key IDs, signing bytes, or secret-store hostnames publicly.

## 25. SDK Documentation: Guiding Correct Client Responses

An HMAC SDK needs an explicit **retry contract**. Saying only "retry on status ≥ 500" is inadequate.

| Response | Meaning to Client | Recommended Behavior |
| --- | --- | --- |
| 400 | Malformed request/contract input | Fix serializer/headers; do not endlessly retry identical request |
| 401 | Auth proof rejected | Inspect key/suite/clock/nonce/canonical contract; never downgrade |
| 403 | Authenticated yet lacks permissions | Request grants/verify tenant; do not reflexively rotate secrets |
| 404 | Resource hidden or absent | Do not infer tenant/resource existence |
| 409 | Idempotency/body binding conflict | Do not invent a new intent key to bypass conflict |
| 413 | Payload exceeds size limit | Reduce size or use supported upload protocol |
| 415 | Incompatible media type | Fix `Content-Type` and re-sign request |
| 422 | Domain validation failed | Fix payload, generate new nonce/signature |
| 429 | Rate limited | Apply backoff/`Retry-After`; sign fresh attempt |
| 500 | Application error | Verify outcome via idempotency/status lookup |
| 502/503/504 | Dependency/gateway failure | Controlled safe retry with fresh nonce; verify business outcome |

### Golden Rule for Retries

Whenever the client starts a **new HTTP attempt**, it must compute a **fresh timestamp, nonce, and HMAC signature** if the contract enforces single-use nonces. When retrying the same business intent, preserve `Idempotency-Key` and its principal/tenant/action/payload binding. That differs from default HTTP client retries that resend **exact raw request bytes** after timeouts; retry middleware must integrate with the HMAC signer.

Never assume "503 means the server did nothing": if the response dropped post-commit, the outcome can still be unknown. Rely on idempotency and reconciliation rather than replaying old signatures.

### Keep Key Lifecycle Out of Public 401s

Provisioning/rotation status—K4 revoked, K5 ready, cutover time—belongs in an **authenticated, authorized** management API, never in public 401 responses to invalid signatures on protected endpoints. That gives SDKs a legitimate remediation path without creating a credential oracle.

## 26. Monitoring, Audits, and Operational SLOs Driven by Error Semantics

Counting raw 401s is not enough. Every failure stage needs a **low-cardinality reason enum** for triage:

| Metric Logic | Bounded Labels | Purpose |
| --- | --- | --- |
| `hmac_auth_attempts_total` | route, outcome, reason | Signature/timestamp/replay errors |
| `hmac_nonce_claims_total` | result | FIRST_USE/ALREADY_USED/UNKNOWN |
| `hmac_auth_dependency_failures_total` | dependency_kind, outcome | Redis/vault/provider outages |
| `hmac_authorization_denied_total` | route, reason | Tenant/scope/resource policy denials |
| `hmac_problem_responses_total` | route, status, code | Public error contract conformance |
| `hmac_signing_suite_attempts_total` | suite, outcome | Migration/rotation tracking |
| `hmac_gateway_error_mappings_total` | upstream_class, public_status | Proxy status parity |
| `hmac_auth_duration_seconds` | route, stage | p50/p95/p99 and dependency latency |

All labels must come from **allowlisted enums or route templates**—never raw paths/queries, client/key/tenant IDs, nonces, signatures, bodies, or request IDs. High-cardinality fields belong in access-controlled traces/audits only if genuinely required and secured.

### Actionable Alerts

- Nonce store `UNKNOWN` climbs while HTTP 2xx continues → sign of **fail-open**.
- Revoked key logs `AUTHENTICATED` → lifecycle/policy cache incident.
- `ALREADY_USED` replay rate spikes post-SDK update → inspect retry nonce reuse or active attack.
- 401 spikes on new gateway while positive signing vectors fail → canonicalization/proxy drift.
- Auth-dependency 503s spike → vault/Redis/provider outage; do not tell customers to rotate keys.
- Tenant 403s spike → grant/authorization change; do not tweak the HMAC signer.
- Exact replay R2 produces a second business effect → security regression.
- Unknown key vs. signature mismatch exhibit sharp response/timing divergence → evaluate oracle exposure.

### SLOs Must Separate Failure Classes

Counting all 401s against service availability turns client misconfigurations into false red SLOs; ignoring all 503s hides **nonce store outages**. Separate:

- **Client-authn failure:** invalid key/MAC/timestamp/replay.
- **Authn infrastructure failure:** nonce store/vault/crypto runtime unavailable.
- **Authorization deny:** intentional policy denial, not infra failure.
- **Server/application failure:** 500/502/503/504 per boundary.
- **Successful authorized business:** 2xx/3xx and product-defined domain outcomes.

Also monitor p95/p99 latency for body digests, key lookups, replay claims, and error serialization; avoid noisy hot-path logging that creates a self-inflicted DoS.

## 27. Testing Specification: Checking Status Codes Alone Is Insufficient

Quality error-semantics tests establish a **positive control** with the same route/credential/Clock, then mutate **one condition** to verify the failure.

Example replay test:

~~~text
Fixture:
  K4 ACTIVE, test-only secret S4
  Clock.fixed(2026-11-28T04:00:00Z)
  HMAC-REQUEST-V1 contract with golden canonical bytes
  Unused nonce N
  Non-production business sandbox

R1:
  signed method, raw URI/query, headers, body digest, T, N
  valid MAC with S4
  → authentication passes, nonce FIRST_USE, business effects ≤ 1

R2:
  exact copy of signed request R1
  T still within window
  → public 401 AUTHENTICATION_FAILED
  → internal REPLAY_DETECTED, nonce ALREADY_USED
  → zero second business side effects
~~~

If R1 itself returned 401 due to an inactive key or proxy rewrite, R2 returning 401 proves nothing. If R2 returns 409 from payment idempotency, the HMAC guard let a replay slip past authentication. Tests must verify the **exact rejection stage**.

### Five Assertion Layers

1. **HTTP contract:** status, content type, challenge, cache headers, code/detail.
2. **Internal classification:** accurate reason, no 401/503 confusion.
3. **Replay/credential state:** nonce claim count and key revision.
4. **Security principal/context:** no authenticated identity when authn fails.
5. **Business effects:** DB rows, outbox, queues, payments, emails unchanged.

On authorization 403/404, the nonce may already be marked used if claimed pre-authz; match assertions to policy. On 400 malformed inputs caught pre-MAC, nonces should normally **stay unclaimed**.

## 28. JUnit 5: Locking Public Error Mapping with Unit Tests

Test `HmacErrorPolicy` in pure Java without booting a server:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class HmacErrorPolicyTest {
    @Test
    void unknownKeyAndInvalidMacExposeSamePublicContract() {
        PublicProblem unknown =
            HmacErrorPolicy.map(HmacFailure.KEY_UNKNOWN);
        PublicProblem badMac =
            HmacErrorPolicy.map(HmacFailure.SIGNATURE_MISMATCH);

        assertEquals(401, unknown.status());
        assertEquals(unknown.status(), badMac.status());
        assertEquals(unknown.code(), badMac.code());
        assertEquals(unknown.detail(), badMac.detail());
        assertTrue(unknown.authenticationChallenge());
    }

    @Test
    void revokedKeyAndReplayUseGenericAuthenticationError() {
        PublicProblem revoked =
            HmacErrorPolicy.map(HmacFailure.KEY_REVOKED);
        PublicProblem replay =
            HmacErrorPolicy.map(HmacFailure.NONCE_REPLAYED);

        assertEquals("AUTHENTICATION_FAILED", revoked.code());
        assertEquals(revoked.code(), replay.code());
        assertEquals(401, replay.status());
    }

    @Test
    void nonceStoreUnknownNeverBecomesBadCredentials() {
        PublicProblem unavailable =
            HmacErrorPolicy.map(HmacFailure.NONCE_STORE_UNKNOWN);

        assertEquals(503, unavailable.status());
        assertEquals(
            "AUTHENTICATION_UNAVAILABLE",
            unavailable.code());
        assertFalse(unavailable.authenticationChallenge());
    }

    @Test
    void authorizationIsSeparateFromAuthentication() {
        assertEquals(403,
            HmacErrorPolicy.map(
                HmacFailure.ACCESS_DENIED).status());
        assertEquals(404,
            HmacErrorPolicy.map(
                HmacFailure.RESOURCE_HIDDEN).status());
    }

    @Test
    void domainConflictIsNotHmacReplay() {
        assertEquals(409,
            HmacErrorPolicy.map(
                HmacFailure.IDEMPOTENCY_CONFLICT).status());
        assertEquals(401,
            HmacErrorPolicy.map(
                HmacFailure.NONCE_REPLAYED).status());
    }

    @Test
    void oversizedAndMalformedAreDistinguished() {
        assertEquals(413,
            HmacErrorPolicy.map(
                HmacFailure.BODY_TOO_LARGE).status());
        assertEquals(400,
            HmacErrorPolicy.map(
                HmacFailure.MALFORMED_HTTP).status());
    }
}
~~~

These unit tests **lock down only the policy mapping**; they do not prove the verifier emits the right `HmacFailure` or Spring serializes responses accurately. Integration tests across the filter chain and dependency fault injection are still essential.

## 29. Spring Integration: Verifying Handlers, Challenges, and State

### Servlet/MockMvc Test Skeleton

~~~java
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.*;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet
    .AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class HmacErrorSemanticsMvcIT {

    @Autowired MockMvc mvc;
    @Autowired HmacTestFixture fixture;

    @Test
    void unknownKeyAndBadMacReturnSamePublic401()
            throws Exception {
        fixture.useFixedClock("2026-11-28T04:00:00Z");
        var unknownKey = fixture.signedRequestWithUnknownKey();
        var badMac = fixture.signedRequestWithWrongMac();

        mvc.perform(unknownKey)
            .andExpect(status().isUnauthorized())
            .andExpect(header().string(
                "Cache-Control", "no-store"))
            .andExpect(jsonPath("$.code")
                .value("AUTHENTICATION_FAILED"));

        mvc.perform(badMac)
            .andExpect(status().isUnauthorized())
            .andExpect(jsonPath("$.code")
                .value("AUTHENTICATION_FAILED"));
    }

    @Test
    void nonceStoreOutageIs503Not401()
            throws Exception {
        fixture.activateCredential("partner-a-prod-k004");
        fixture.useFixedClock("2026-11-28T04:00:00Z");
        fixture.forceNonceStoreUnknown();

        mvc.perform(fixture.validSignedRequestWithNewNonce())
            .andExpect(status().isServiceUnavailable())
            .andExpect(jsonPath("$.code")
                .value("AUTHENTICATION_UNAVAILABLE"));

        fixture.assertNoBusinessEffects();
    }
}
~~~

This is a **test skeleton**: `HmacTestFixture` and request helpers are project-built rather than provided by Spring. Use an independent signer and test credentials rather than computing expected MACs via the verifier under test. Assert challenges, content types, `no-store`, and absence of internal reasons/raw secrets/signatures in responses.

### WebFlux/WebTestClient Test Skeleton

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive
    .AutoConfigureWebTestClient;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.reactive.server.WebTestClient;

@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@AutoConfigureWebTestClient
class HmacErrorSemanticsWebFluxIT {

    @Autowired WebTestClient client;
    @Autowired HmacTestFixture fixture;

    @Test
    void exactReplayProducesGeneric401Not409() {
        fixture.clearReplayState();
        fixture.useFixedClock("2026-11-28T04:00:00Z");

        var signed = fixture.signedPaymentWithFreshNonce();
        fixture.send(client, signed)
            .expectStatus().is2xxSuccessful();

        fixture.send(client, signed)
            .expectStatus().isUnauthorized()
            .expectBody()
            .jsonPath("$.code")
            .isEqualTo("AUTHENTICATION_FAILED");

        fixture.assertOneBusinessCommit();
    }
}
~~~

This is also a skeleton. In WebFlux, assert Redis errors do not hit `onErrorResume(...firstUse)`, pooled `DataBuffer`s release cleanly, and `ReactiveSecurityContext` never leaks onto subsequent requests.

## 30. Error Semantics Test Matrix

| ID | Scenario | Public Semantics and Required Evidence |
| --- | --- | --- |
| ERR-01 | Missing HMAC signature on protected route | Generic 401; controller never invoked |
| ERR-02 | Unknown key ID | Generic 401, does not reveal key existence |
| ERR-03 | Known key, invalid MAC | 401 body/code identical to ERR-02 |
| ERR-04 | Key REVOKED, valid MAC | Generic 401; no principal |
| ERR-05 | Key DISABLED/EXPIRED | Generic 401; no business execution |
| ERR-06 | Client owner disabled | Generic 401 per policy |
| ERR-07 | Suite disallowed for credential | Generic 401; no fallback |
| ERR-08 | Bad MAC length/Base64 | Generic authn reject per contract |
| ERR-09 | Timestamp too old | 401; internal freshness reason |
| ERR-10 | Timestamp too far in future | 401; internal freshness reason |
| ERR-11 | Malformed timestamp | 401/400 per documented profile |
| ERR-12 | Timestamp/nonce altered after signing | MAC mismatch; nonce not claimed |
| ERR-13 | R1 valid MAC, fresh nonce | Positive authentication pass |
| ERR-14 | R2 exact copy of R1 within window | 401; internal REPLAY_DETECTED |
| ERR-15 | Bad MAC then valid MAC with same nonce | Bad MAC does not poison nonce |
| ERR-16 | Redis returns ALREADY_USED | Generic 401, no business execution |
| ERR-17 | Redis command timeout before commit | 503, fail closed |
| ERR-18 | Redis commit with lost ACK | 503/UNKNOWN, no business execution |
| ERR-19 | Credential registry unavailable | 503, never assume key unknown |
| ERR-20 | Secret store unavailable | 503, never fall back to default secret |
| ERR-21 | HSM/crypto provider unavailable | 503/fail closed, not "bad MAC" |
| ERR-22 | Gateway translates Redis 503 to 401 | Test FAILS: misclassified cause |
| ERR-23 | V1 key revoked, verifier falls back | Test FAILS: key confusion |
| ERR-24 | V2 MAC fails, silently falls back to V1 | Test FAILS: downgrade |
| ERR-25 | Duplicate key ID headers | 400 or generic 401 per contract; no ambiguity |
| ERR-26 | Conflicting Content-Length framing | 400; never reaches business |
| ERR-27 | Excessive signed header count | Bounded rejection; no DoS |
| ERR-28 | Oversized body | 413; never hash truncated body |
| ERR-29 | Unsupported Content-Type | 415 per route policy |
| ERR-30 | Valid JSON, invalid domain values | 422/400 domain validation per contract |
| ERR-31 | Authenticated principal lacks scope | 403 |
| ERR-32 | Principal lacks other-tenant grant | 403/404 per policy |
| ERR-33 | Other-tenant resource hidden with 404 | Body/timing do not leak existence |
| ERR-34 | Nonexistent resource ID | 404 consistent with resource hiding |
| ERR-35 | Body altered while keeping MAC | 401; authentication failure |
| ERR-36 | Signed tenant header altered while keeping MAC | 401; integrity failure |
| ERR-37 | Authenticated duplicate intent key, different payload | 409 business conflict |
| ERR-38 | Exact nonce replay with same idempotency key | 401, never pushed to business 409 |
| ERR-39 | Retry with fresh nonce, same intent/payload | Authn passes, business returns idempotent result |
| ERR-40 | POST retried after timeout, unknown outcome | Zero duplicate side effects |
| ERR-41 | Rate limit triggered pre-HMAC | 429 possible; does not prove replay guard |
| ERR-42 | Rate limit triggered post-authn | 429, nonce semantics documented |
| ERR-43 | Reliable `Retry-After` present | Header parseable, contains no key/secret |
| ERR-44 | Unknown recovery time for `Retry-After` | Do not fabricate ETA |
| ERR-45 | Unknown key vs. bad MAC differ in public body | Test FAILS: credential oracle |
| ERR-46 | Public error includes expected MAC | Test FAILS: secret-derived leak |
| ERR-47 | Public error includes nonce state/key version | Test FAILS per privacy policy |
| ERR-48 | Public JSON includes stack trace/vault URL | Test FAILS |
| ERR-49 | Public error echoes raw requestId/header | Reject/sanitize injection |
| ERR-50 | 401 missing `WWW-Authenticate` per auth contract | Test FAILS challenge semantics |
| ERR-51 | Undefined 401 challenge emitted | Test FAILS interoperability |
| ERR-52 | Servlet exception thrown pre-DispatcherServlet | Handled cleanly by EntryPoint |
| ERR-53 | `AccessDeniedHandler` mistakenly emits 401 | Test FAILS: must use authz semantics |
| ERR-54 | WebFlux `Mono.empty` from Redis treated as authenticated | Test FAILS |
| ERR-55 | WebFlux `DataBuffer` retained after cancel | Test FAILS: resource leak |
| ERR-56 | Gateway rewrites signed external/internal URI | Positive vector passes; negative clearly fails |
| ERR-57 | HTTP/1.1 ↔ HTTP/2 duplicate header disagreement | Ambiguity rejected |
| ERR-58 | Direct backend bypass of gateway trust | Rejected per mTLS/assertion policy |
| ERR-59 | Revoked credential cache stale across region | Security test FAILS |
| ERR-60 | Nonce TTL shorter than signature lifetime | Replay retention test FAILS |
| ERR-61 | Multi-region Redis permits two FIRST_USEs | Violates published global guarantee |
| ERR-62 | 401 spike caused by SDK reusing nonces | Internal replay reason, not blamed on MAC |
| ERR-63 | Auth-dependency 503 ignored by SLO | Monitoring test FAILS |
| ERR-64 | Public error schema altered at gateway | Contract/parity test FAILS |

### Test Stratification

- **Unit/policy:** ERR-01–12, 15–16, 23–25, 29–38, 45–51; mappings, signed fields, secret-safe output.
- **Spring integration:** ERR-13–22, 27–28, 31–44, 52–55; filters, entry points, Reactor, and business state.
- **Gateway/E2E:** ERR-22, 56–59, 64; forwarded identity, raw targets, HTTP protocol versions, and response rewriting.
- **Distributed/fault injection:** ERR-17–21, 40, 60–61, 63; Redis/secret manager failovers, retries, SLOs.
- **Operations:** ERR-62–63; alert triage, runbooks, and client SDK support.

A single test can span multiple layers; there is no need for one class per ID. What matters is proving **failures are classified accurately without opening unintended auth or business paths**.

## 31. Migrating from a Legacy Error Contract to a New Contract

A legacy system might currently return:

- `400` for all invalid HMACs, including revoked keys and replays.
- `401` for Redis outages.
- `200 {"success":false}` for forbidden tenants.
- `409 NONCE_REUSED` publicly.
- Varying HTML 502s across gateways.

When changing the contract, evaluate **SDK backward compatibility** and automated retry logic. Migration roadmap:

1. **Inventory:** catalog current statuses/bodies/challenges across routes, client SDKs, and gateways.
2. **Define:** approve the internal taxonomy, public code/status map, and privacy constraints.
3. **Golden contract tests:** build fixtures for valid MAC, bad MAC, replay, store outage, tenant denial, and business conflict.
4. **Instrument:** capture internal reasons before changing public behavior; avoid logging secrets.
5. **Client coordination:** update SDK retry/idempotency logic; ensure no suite downgrade on 401.
6. **Canary:** enable the new error adapter for a server-side cohort; monitor 4xx/5xx and client reactions.
7. **Gateway parity:** verify 401/403/503 pass through without bad rewrites or caching.
8. **Rollout:** apply via governed version/route/policy—never let a client header toggle "new auth."
9. **Retire:** remove legacy error fallbacks and test across all verifiers/regions.
10. **Observe:** alert on masked 503s, unknown nonce stores, revoked-key acceptance, and client retry storms.

### One Trap to Specifically Avoid

**Do not flip Redis outages from 401 to 503 while leaving the verifier failing open.** The new status must reflect a **genuine fail-closed decision**. Likewise, a polished 401 handler means nothing if a route bypasses the HMAC filter altogether.

### Does Rollback Preserve Security?

If new serialization code breaks, roll back the response adapter—never **roll back key revocation, anti-replay, or tenant authorization policies**. If the legacy version had a severe public oracle flaw, any rollback requires risk assessment and safe mitigations rather than reopening the flaw just because 4xx counts rose.

## 32. Practical Exercise: Classifying 10 Failures in One System

A Spring Boot 3 service uses an HMAC gateway + shared Redis nonce store. On the same day, on-call observes:

~~~text
A. Client partner-a sends bad signature -> 401 BAD_SIGNATURE
B. Client swaps keyId to a nonexistent ID -> 404 UNKNOWN_KEY
C. Redis times out on SET NX, request gets 401 INVALID_NONCE
D. R1 creates payment; exact replay R2 returns 409 DUPLICATE_PAYMENT
E. Tenant-a validly signs a request reading tenant-b's resource -> 401
F. Gateway B turns backend 503 into 502 HTML + hostname
G. 2 MiB payment body exceeds limit yet is buffered fully before reject
H. Key K3 is revoked yet one pod's cache keeps it ACTIVE; request returns 200
I. Client retries timed-out payment using identical nonce/signature
J. WebFlux filter onErrorResume Redis failure -> Mono.just(FIRST_USE)
~~~

Explain:

1. Why A and B must not return public messages that leak key existence?
2. How C must be classified when Redis outcome is UNKNOWN?
3. How D could mask a broken replay guard?
4. Is E an authentication or authorization failure, and when should 404 be chosen?
5. What error translation and gateway observability does F need?
6. At which stage relative to HMAC body digesting must G enforce limits?
7. What category of security incident is H, and why is it not a "normal cache issue"?
8. How should I retry using a fresh nonce and idempotency key?
9. How does J create authentication success without claiming a nonce?
10. How should public response codes/schemas for A–J be standardized?
11. Which internal reasons should be logged without exposing publicly?
12. Which tests prove **no second side effect** and **no authenticated principal during dependency unavailability**?

**Guidance:** unify key/MAC/replay errors into generic 401; Redis UNKNOWN → 503 fail closed; tenant grants → 403/404 post-authn; identical business intent → dedicated idempotency layer; gateway sanitizes upstream failures; 413 via bounded body capture; revoked keys rejected on every pod. Fix SDK retries to use fresh nonces/signatures while keeping the business idempotency key when intent is unchanged.

## 33. Pre-Production Error Semantics Checklist

- [ ] Internal taxonomy covers framing, HMAC envelope, key state, MAC, timestamp, replay, dependencies, authorization, and business logic.
- [ ] Public HTTP statuses/codes/bodies are versioned and reviewed, never mapped directly from raw exception messages.
- [ ] Unknown/revoked keys, bad MACs, invalid timestamps, and used nonces emit consistent public auth errors per threat model.
- [ ] 401s carry a `WWW-Authenticate` matching the real scheme; fabricated HMAC challenges are not advertised as universal standards.
- [ ] Responses use `application/problem+json`, stable statuses/codes, and `Cache-Control: no-store` where appropriate.
- [ ] Public bodies exclude secrets, expected MACs, full signatures, raw canonical bytes, nonce states, key existence, and stack traces.
- [ ] 400 covers malformed framing/duplicate security headers per contract without leaving request-smuggling ambiguity.
- [ ] 413 rejects oversized bodies prior to unbounded buffering without hashing or trusting truncated bodies.
- [ ] 415/422 apply to media/domain semantics where appropriate, never confused with signature failures.
- [ ] Credential registry/KMS/Redis/HSM timeouts/UNKNOWN **fail closed**, never emitting fake 401s or falling back to default secrets.
- [ ] Used-nonce replays trigger authentication rejection, never business 409; business idempotency conflicts use 409.
- [ ] Timestamp/nonce are signed, freshness-validated, and atomically claimed **after valid MAC**.
- [ ] Nonce claims distinguish `FIRST_USE`/`ALREADY_USED`/`UNKNOWN`/`NOT_EXECUTED` for testing and auditing.
- [ ] TTL retention spans the full signature acceptance window, including clock skew and multi-node guarantees.
- [ ] Authenticated principals derive from exact credential registry lookups, never trusting client-provided identity/tenant headers.
- [ ] Passing HMAC is not enough: tenant/action/resource authorization runs independently with 403/404 per privacy policy.
- [ ] Pre- and post-authn 429 limiters document nonce semantics and SDK retry rules clearly.
- [ ] Every retry generates a fresh timestamp/nonce/signature while preserving business idempotency keys for shared intent.
- [ ] Gateways/proxies preserve signed URI/header/body contracts and do not ambiguously rewrite 401/403/503.
- [ ] Gateway and backend do not claim the same client nonce twice or trust spoofed identity headers.
- [ ] Key rotation/revocation and signing suites never fall back across multiple secrets/algorithms.
- [ ] Servlet `AuthenticationEntryPoint` handles auth failures pre-controller; `AccessDeniedHandler` handles authz.
- [ ] WebFlux `ServerAuthenticationEntryPoint`, reactive nonce claims, and `DataBuffer` lifecycles are tested.
- [ ] Security errors never fall through to fallback/unprotected routes.
- [ ] Internal reasons/audits are access-controlled with low-cardinality metric labels, never leaking key IDs/nonces/signatures.
- [ ] Separate SLOs/alerts track invalid client proofs vs. auth dependency failures.
- [ ] Tests verify 401 anti-oracle behavior and 503 dependency handling, not just status codes.
- [ ] Positive R1 + exact-replay R2 tests within the timestamp window assert nonce state and zero second side effects.
- [ ] Bad MACs do not poison nonces, Redis timeouts create no principals, and revoked keys are never accepted.
- [ ] Contract tests cover MVC/WebFlux, gateway HTTP/1.1↔HTTP/2, tenant masking, and business idempotency.
- [ ] Canary/migration plans include versioned public error policies and SDK compatibility without rolling back security fixes.
- [ ] Incident runbooks guide remediation by **internal reason**, never asking clients to reveal raw shared secrets.

**Choosing error semantics is part of HMAC security design, not merely picking status codes.** A sound system distinguishes authentication failure (401), authorization denial (403/404), business conflict (409), and inability to verify due to dependency failure (503)—while preserving minimalist public responses, actionable internal telemetry, atomic anti-replay, key lifecycle enforcement, gateway trust, and safe retry contracts. The design proves its worth when **every failure stops at the exact right layer, leaks no secrets or state, and produces zero unintended principals or side effects**.

### Nonce Poisoning

The verifier **must never claim a nonce when the MAC is invalid**. If an attacker sends N with a bad MAC and the legitimate client subsequently uses N validly, the legitimate request must still pass first-use. Tests must assert the store remains untouched after a bad MAC, not merely check for 401.
