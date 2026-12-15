# HMAC at the API Gateway: Verifying Signatures at the Proxy Boundary Without Distorting HTTP Requests

> **Chapter:** Gateways and Proxies  
> **Lesson:** HMAC at the API Gateway  
> **Module:** `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` — authenticating HTTP requests with HMAC using a shared secret and a canonical request containing method, URI, headers, and/or body per the signing contract; replay protection via timestamp/nonce, key rotation management, gateway/proxy testing, and separating authentication from authorization.

This lesson explains **how to place HTTP HMAC authentication at an API gateway** and pass trusted results to downstream services. Examples focus on Java 17+, a pure-Java verifier for readability and testing, and **Spring Cloud Gateway on WebFlux** to illustrate the reactive gateway boundary; do not assume every gateway product ships complete built-in HMAC capabilities. Spring MVC/Servlet on the backend is a different integration model—never substitute Servlet `SecurityFilterChain` for WebFlux `SecurityWebFilterChain`.

## 1. Scenario: Signed Correctly at the Client, Yet Returning 401 Through the Gateway

A payment partner calls:

```http
POST /v1/tenants/merchant-a/payments?orderId=42 HTTP/1.1
Host: api.example.test
Content-Type: application/json
Idempotency-Key: payment-order-42
X-Key-Id: merchant-a-k2
X-Timestamp: 1767225600
X-Nonce: 87a3d56ea72d40af89f5b68cb3e831d4
X-Signature: v1=<BASE64URL_HMAC_SHA256_TAG>

{"amount":100000,"currency":"VND"}
```

Between the client and the payment service sits a gateway:

```text
Client
  POST https://api.example.test/v1/tenants/merchant-a/payments?orderId=42
     Host: api.example.test
     X-Signature: v1=...
            |
            v
   TLS / API Gateway / WAF
     * Terminate TLS
     * Rewrite path /v1/... -> /internal/payments
     * Change Host to payments.svc.cluster.local
     * Normalize/forward headers
     * Maybe decompress/re-serialize body
            |
            v
   Payment service
     POST /internal/payments?orderId=42
     Host: payments.svc.cluster.local
```

If a backend verifier constructs the signing input from `/internal/payments` and `payments.svc.cluster.local` while the client signed `/v1/tenants/merchant-a/payments` and `api.example.test`, the signature is **mathematically valid at the client** yet **mismatches at the backend**.

The solution is **not** dropping path/Host/body from HMAC just to eliminate 401s. Doing so can make one signature usable across different hosts, resources, or operations. Instead, define the **trust boundary and the exact signed representation** before gateway rewrites occur.

### Learning Objectives

After this lesson, learners will be able to:

1. Choose where HMAC verification resides—**gateway** or **backend**—and evaluate security/operational trade-offs.
2. Design a canonical HTTP request containing method, authority, URI path/query, headers, and body digest signed with HmacSHA256.
3. Understand HTTP/1.1↔HTTP/2 translations, TLS termination, URL rewrites, forwarded headers, header coalescing, and body buffering.
4. Configure gateway filter ordering and routing so every sensitive endpoint passes through HMAC.
5. Look up credentials by key ID in a trusted registry, checking key state, revocation, and key rotation.
6. Validate timestamp freshness and **claim nonces atomically** in a shared store before forwarding requests.
7. Propagate verified principal/tenant to the backend via mTLS or signed assertions with audience/expiry, never trusting raw client headers.
8. Distinguish HMAC authentication from **authorization by action/tenant/resource**.
9. Handle request body streaming/buffering, content length, backpressure, and infrastructure failures **fail-closed**.
10. Write cross-language tests executed through real gateways and multi-instance/failover topologies.

## 2. The Gateway in the Threat Model

### 2.1. Entities and Trust Levels

| Component | What can be trusted? | What must NOT be trusted? |
| --- | --- | --- |
| Internet client | May possess the shared secret of **its own provisioned credential**. | Claimed tenant, admin privileges, raw `X-Verified-Principal`, arbitrary path. |
| TLS termination gateway | The connection it terminated itself and the canonical request it actually received. | `Forwarded` / `X-Forwarded-*` headers sent by public callers before sanitization. |
| Credential registry | Mapping `keyId → credentialId/principal/tenant/secretRef/state`. | Key ID acting on its own as a principal or business permission. |
| Replay store | Atomic first-claim determining whether a credential's nonce is fresh. | Local per-pod caches lacking cross-instance consistency. |
| API gateway → backend | Identity assertion issued by the gateway over an authenticated trust channel. | A plain header merely named `X-Verified-Principal` being treated as sufficient. |
| Backend service | Resource owner, tenant policy, business permissions, and idempotency. | "Gateway verified HMAC" implying every payment is authorized. |

The gateway can **be trusted for authentication**, yet the backend remains responsible for business permissions, tenant ownership, and side effects; a service must never be granted access merely because `X-Key-Id` carries a tenant-prefixed name.

### 2.2. What Can an Attacker Do?

- Hold a real key for **tenant A** and deliberately create a valid HMAC signature for a request targeting tenant B; if the backend checks only "signature valid" without checking ownership/grants, authorization is bypassed.
- Send two different `X-Key-Id` or `X-Timestamp` headers; the gateway picks the first while the backend picks the last.
- Send `X-Forwarded-Host: admin.example.test` to spoof how signed authority is determined.
- Replay an HTTP request with a valid signature to **two gateway instances** before the store synchronizes.
- Pick Host, path, or query forms that gateway and backend parse differently.
- Alter body or `Content-Encoding` if a component is signed yet transformed after verification and before business logic.
- Inject a forged `X-Verified-Principal: administrator`; if the gateway fails to strip it, the backend trusts it mistakenly.
- Use an old credential just marked REVOKED while another region has not yet received the revocation event.
- Abuse large uploads or slow clients to pin entire bodies in RAM and cause DoS.
- Exploit `OPTIONS`, health routes, encoded slashes, wildcards, or default routes to bypass the HMAC filter.

**Trust-boundary invariant:** Only after verifying key state, exact signed request, timestamp, nonce, and required policies may the gateway mint an identity assertion. Whenever any mandatory condition cannot be verified, the gateway **must not forward the request to business logic**.

## 3. Two Placement Architectures: Gateway Verify vs. Backend Verify

### 3.1. Option A — Gateway as Authoritative HMAC Verifier

```mermaid
sequenceDiagram
    participant C as Signed Client
    participant G as Gateway
    participant K as Credential Registry / Secret Manager
    participant N as Shared Replay Store
    participant B as Backend
    C->>G: Signed HTTP POST + raw body
    G->>G: Validate ingress / canonical request
    G->>K: Lookup keyId + secret + status + identity
    K-->>G: Trusted credential metadata
    G->>G: HMAC tag + timestamp freshness
    G->>N: Atomic claim credentialId:nonce
    N-->>G: New attempt
    G->>G: Create signed internal identity assertion
    G->>B: Forward request + assertion over authenticated channel
    B->>B: Verify assertion, check action/tenant/resource
    B-->>C: Business response
```

Advantages:

- Single HMAC verification point shared across services, simplifying key distribution and key rotation.
- Rejects invalid signatures **before** load reaches backends.
- Enables edge rate limits, request size policies, telemetry, and anti-replay.
- Backends do not need to hold shared secrets for all external clients.

Risks that must be mitigated:

- The gateway is a privileged **authentication authority**; compromising the gateway or assertion-issuing key has a large blast radius.
- Must prevent route bypasses, default-allow rules, and incorrect filter-chain ordering.
- Backends must trust **only assertions proving issuer provenance, audience, lifetime, and integrity**; never trust raw headers.
- The gateway must read the body (when the body is signed), introducing memory, latency, and backpressure concerns; streaming requires dedicated design.
- Shared credential and nonce stores require bounded latency, capacity planning, and fail-closed policies.

### 3.2. Option B — Gateway Forwards, Backend Verifies

```mermaid
sequenceDiagram
    participant C as Signed Client
    participant G as Gateway
    participant B as Backend HMAC verifier
    participant K as Credential Registry
    participant N as Shared Replay Store
    C->>G: Signed request on external target
    G->>G: Validate framing / preserve signed input
    G->>B: Original target/headers/body semantics
    B->>K: Lookup keyId
    K-->>B: Credential + secret/state
    B->>B: HMAC + freshness
    B->>N: Atomic claim
    N-->>B: New
    B->>B: Authorization + idempotency
```

Advantage: the backend directly owns the trust boundary for signed business semantics, and the gateway handles minimal secrets/crypto. Drawback: every backend needs a trusted verifier, distributing secrets is harder, and keeping contracts and latency uniform across services is more difficult.

**Mandatory condition:** The gateway must not silently rewrite covered components before the backend verifies, unless the original signed target is passed via **trusted metadata** and the backend applies the exact same byte-level contract.

### 3.3. Decision Table

| Aspect | Gateway verifies | Backend verifies |
| --- | --- | --- |
| Where client shared secrets live | Gateway / credential authority | Backend / verifier service |
| Must gateway buffer body to sign/verify? | Yes, if covered body is verified at edge. | Not necessarily, though body bytes must be preserved. |
| Where atomic nonce claim occurs | Gateway, **once**. | Backend, **once**. |
| What backend uses for principal | Internal authenticated assertion / mTLS peer. | Local verifier / SecurityContext outcome. |
| Proxy path rewrite after verification | Allowed if backend relies on **verified original target/context** for permissions without target confusion. | Allowed only when backend receives guaranteed accurate original target. |
| Centralization of key management | High | More distributed |
| Missing secret/nonce store failure | Edge fails closed | Backend fails closed |
| Business authorization/idempotency | **Remains at backend** | **Remains at backend** |

**Never choose** "gateway verifies and backend verifies with both claiming the nonce" as a naive defense-in-depth default: the first step claims the nonce and the second step rejects it as a replay. If two layers must verify each other, distinguish the **gateway HMAC claim** from **backend trust assertion verification**, or define an explicit single-authority protocol.

## 4. HTTP Semantic Components and Proxy Transformations

### 4.1. Method, Scheme, Authority, Path, and Query

An Internet-facing request may be:

```text
POST https://api.example.test/v1/tenants/merchant-a/payments?orderId=42
```

Meanwhile, the backend observes:

```text
POST http://payments.internal:8080/internal/payments?orderId=42
```

With HTTPS termination at the gateway:

- **External scheme** is `https`, yet the internal connection may be `http` or mTLS.
- **External authority** from `Host`/`:authority` differs from internal `Host`.
- **External path** may have a prefix stripped or be mapped to a new route.
- **Query** may be reordered, decoded/re-encoded, or duplicate parameters coalesced.
- **HTTP/2** uses pseudo-header fields `:method`, `:scheme`, `:authority`, `:path`; HTTP/1.1 uses request-line/`Host`. Sign **agreed semantic components**, not raw wire framing.

### 4.2. Header Canonicalization Must Pin Both Names and Values

| Scenario | Risk | Recommended policy |
| --- | --- | --- |
| `X-Key-Id` and `x-key-id` | Header names are case-insensitive. | Lowercase **names** during canonicalization; reject duplicate occurrences. |
| Value with leading/trailing OWS | SDKs and gateways handle whitespace differently. | Specify trim/collapse rules clearly; fixtures in this lesson reject out-of-spec OWS. |
| `Content-Type` added by framework after signing | Value changes. | Sign after all covered headers and body are finalized. |
| Duplicate `X-Nonce`/`X-Timestamp` | Gateway verifies first, backend uses last. | Reject at ingress prior to coalescing. |
| `Forwarded`/`X-Forwarded-Host` from Internet | Caller dictates original authority. | Strip inbound values; accept metadata only from trusted proxies. |
| Hop-by-hop headers | Altered per proxy; inconsistent signing semantics. | Avoid arbitrarily signing hop-by-hop fields; sign covered end-to-end semantics. |
| Multi-value headers | Ordering/merging varies across HTTP stacks. | Define exact combine rules or reject for security-critical fields. |

### 4.3. Bodies Can Change Even When JSON Is "Identical"

```json
{"amount":100000,"currency":"VND"}
```

and:

```json
{ "currency": "VND", "amount": 100000 }
```

may be equivalent as domain objects, yet **differ in raw bytes**, yielding different SHA-256 body digests. When signing `SHA256(rawBodyBytes)`, the gateway must not parse and re-serialize JSON before the verifier or before business logic without an explicit representation contract.

Other transformations: gzip/decompression, chunked transfer decoding, charsets, Unicode normalization, line-ending conversions, multipart parsing, and body-stream middleware.

### 4.4. Matrix of Body Verification Points and Paths

| Verification point | Signing body representation | Risk if unverified |
| --- | --- | --- |
| Gateway before decompression | Wire message body bytes per contract (excluding transfer framing). | Backend receives decompressed content differing from signed bytes; bind semantics and decoding. |
| Gateway after decompression | Decoded bytes per agreed contract. | Clients signing compressed bytes will mismatch; content-encoding confusion. |
| Backend after gateway rewrite | Post-proxy bytes. | Client-signed original body differs from what backend receives. |
| Gateway verifies raw bytes, then backend parses | Integrity-verified raw bytes. | Parser ambiguity (duplicate JSON keys / type coercion) must still be rejected by schema. |

For a straightforward HMAC payment API, **choosing a stable content representation, bounding body size, forbidding unsupported content encodings, and signing exact body bytes** is easiest to implement and test.

## 5. Sample HMAC Signing Contract at the API Gateway

This illustrative contract is named `GATEWAY-HMAC-V1`; it is **not** a universal HTTP signing standard or a built-in feature of every gateway.

### 5.1. HTTP Request Fixture

```http
POST /v1/tenants/merchant-a/payments?orderId=42 HTTP/1.1
Host: api.example.test
Content-Type: application/json
Idempotency-Key: payment-order-42
X-Key-Id: merchant-a-k2
X-Timestamp: 1767225600
X-Nonce: 87a3d56ea72d40af89f5b68cb3e831d4
X-Signature: v1=<43_BASE64URL_CHARACTERS>

{"amount":100000,"currency":"VND"}
```

This contract requires:

- Method `POST`.
- External authority `api.example.test`, derived from the **trusted ingress request target**; never trust raw Internet-supplied forwarded headers.
- Path `/v1/tenants/{tenant}/payments` with a lowercase ASCII tenant slug.
- Query **exactly** `orderId=42` in the fixture; production must implement real canonical query construction or reject unsupported forms.
- `Content-Type: application/json`, rejecting any `Content-Encoding` outside policy.
- `Idempotency-Key`, `X-Key-Id`, `X-Timestamp`, and `X-Nonce` with exactly one value per header.
- Body 0–64 KiB in this demo; SHA-256 computed over the exact byte array received at the gateway.
- Signature `v1=` + 32-byte raw HMAC-SHA256 tag encoded as **unpadded** Base64URL (43 characters after prefix).
- Global-unique key ID → exactly one credential; registry stores `principalId`, `tenantId`, `secretRef`, state, and revision.
- Nonce of 128 CSPRNG bits on the client encoded as 32 lowercase hex chars; fresh signed timestamp in Unix epoch seconds.

### 5.2. Canonical Bytes

```text
POST
api.example.test
/v1/tenants/merchant-a/payments
orderId=42
content-type:application/json
idempotency-key:payment-order-42
x-key-id:merchant-a-k2
x-nonce:87a3d56ea72d40af89f5b68cb3e831d4
x-timestamp:1767225600
content-type;idempotency-key;x-key-id;x-nonce;x-timestamp
<SHA256_HEX_OF_EXACT_RAW_BODY>
```

Lines are joined with LF `\n`, **with no trailing newline**:

```text
signingBytes = UTF8("HMAC-SHA256/GATEWAY-HMAC-V1\n" + canonicalRequest)
rawTag       = HMAC-SHA256(K_of_selectedKeyId, signingBytes)
X-Signature  = "v1=" + Base64URLNoPadding(rawTag)
```

**Why the prefix?** Domain separation and contract versioning, preventing identical bytes from being misused across schemes. This is a custom design, not `RFC 9421`; if standard interoperability is required, consider HTTP Message Signatures rather than inventing bespoke variants.

### 5.3. Fields That Must Never Be Dropped When Changing Gateways

- **Method/URI/authority** whenever they affect operation, tenant, or destination.
- **Key ID** so the selector cannot be swapped while reusing a tag.
- **Timestamp and nonce** so freshness/replay metadata cannot be altered after signing.
- **Idempotency-Key** if it governs business operation grouping.
- **Body digest** when the body carries amount, account, recipient, or impactful business parameters.
- **Selected headers** such as `Content-Type` if parsers/backends interpret payloads based on them.

If a proxy alters any of these fields, fix transport/verification per contract rather than "dropping fields from the signing input for convenience."

## 6. Key Storage and Credential Lifecycle at the Gateway

An HMAC key must never become a "global shared secret for all clients." Registry design:

```text
external key ID (client supplies)        trusted directory              secret manager
merchant-a-k1                  -> cred-A-1, principal A, tenant A -> secretRef A1
merchant-a-k2                  -> cred-A-2, principal A, tenant A -> secretRef A2
merchant-b-k1                  -> cred-B-1, principal B, tenant B -> secretRef B1
```

| State | May gateway verify? | Should client sign new requests? |
| --- | --- | --- |
| `PREPARED` | No, except in dedicated canary scopes. | No. |
| `ACTIVE` | Yes, if tag, freshness, and replay pass. | Yes. |
| `VERIFY_ONLY` | Yes until `verifyUntil`, unless compromised/revoked. | No; used for in-flight overlap. |
| `REVOKED` | **No**, even if the client has the secret and valid tag. | No. |

**Secure key management:**

- Generate each shared secret with sufficient CSPRNG entropy; e.g., 32 random bytes for HmacSHA256.
- Provision secrets via Vault/KMS/secret manager with workload identity, least-privilege ACLs, auditing, and retention.
- **Never** concatenate raw Key IDs directly into Vault paths (`"kv/" + rawKeyId`).
- Key rotation uses **distinct K1/K2 key IDs** and immutable secret references rather than overwriting in place to prevent confusion.
- Emergency revocation requires propagation/fencing across all gateways; caching a registry snapshot indefinitely can resurrect revoked keys.
- Never brute-force all secret versions when a signature fails; one key ID selects one credential policy.
- Tenant A can sign a request targeting tenant B; the gateway may enforce coarse tenant binding, yet the backend must still perform resource-level authorization.
- Never log raw secrets, Vault tokens, full signatures, or key bytes; audit by credential identity/revision and outcome category.

### 6.1. Revocation and Caching

If region A receives `k1 REVOKED` while region B still caches `k1 ACTIVE`, a k1 request can authenticate at B despite control-plane revocation. For security-sensitive revocations:

1. Design the registry with **monotonic revisions/epochs**.
2. Broadcast deny/revoke state across all gateways with bounded freshness or admission fencing.
3. Isolate nodes/regions that have not met safety coverage.
4. Never allow expired caches to mint authenticated principals if the backend authority is unreachable.
5. Whenever key eligibility cannot be proved, **fail closed**, unless a bounded cache is explicitly defined by policy while preserving revocation semantics.

**This cannot be solved simply by reading the registry twice in the same request:** revocation can occur between the last read and downstream admission. Revocation SLAs must account for in-flight requests and unreachable gateways.

---

## 7. Timestamp and Nonce at the Gateway: Cross-Node Anti-Replay

An HTTP HMAC signature **does not inherently forbid re-sending** the same request. If an attacker captures a request with a valid tag and replays it within a window, a verifier may still compute the matching HMAC.

### 7.1. Freshness Window

Sign timestamp `T` as **Unix epoch seconds** (UTC instant); the gateway reads current clock `N`. Choose past window `P` and future allowance `F`:

\[
N-P\le T\le N+F
\]

Equivalently, signed timestamp `T` is valid when:

\[
T-F\le N\le T+P
\]

Example with `P=F=300` seconds and `T=2026-01-01T00:00:00Z`:

| Server time | Outcome |
| --- | --- |
| `T - 301s` | Prior to future allowance; reject. |
| `T - 300s` | Lower boundary; freshness passes. |
| `T` | Freshness passes. |
| `T + 300s` | Upper boundary; freshness passes. |
| `T + 301s` | Expired; reject. |

`P`/`F` and `NONCE_MARGIN` are fixture policies only; production must balance clock skew, network latency, liveness, recovery, and replay risk.

**Timestamp must be signed.** Never read a fresh `X-Timestamp` injected by a proxy while skipping signature checks; clock synchronization between client and gateway is a separate operational concern.

### 7.2. Replay Store and Correct TTL

If a request is claimed at `N=T-F` (earliest arrival), the nonce must remain protected until at least `T+P` (final expiration). Therefore:

```text
replayNamespace = (stableCredentialIdentity, nonce)
replayExpiresAt = T + P + safetyMargin
remainingTtl    = replayExpiresAt - currentTrustedServerTime
```

**Do not set TTL=300 seconds from the earliest claim**: the request could remain fresh after the nonce record expires. Never reset or purge replay records during key rotations or client-signer rollbacks.

Example shared atomic store operation:

```text
SET replay:cred-A2:<nonce>
    "<opaque marker>"
    NX
    PX <computedRemainingTtlMs>
```

This is **Redis command pseudocode**, not a complete production command. Converting `expiresAt - now` to milliseconds requires overflow protection, strictly positive TTLs, retention margins, and handling dropped network replies. `NX` must be genuinely atomic at the authoritative store; if two regions use eventually consistent stores and both accept the same nonce, global anti-replay fails.

### 7.3. One Nonce Claim Point, Not Two

```text
BAD:
  Gateway verifies HMAC and SETNX(credA:N) => success.
  Backend verifies again and SETNX(credA:N) => duplicate => rejects.

GOOD:
  Gateway verifies HMAC and claims nonce exactly once.
  Backend verifies gateway assertion & business authorization.
```

If choosing a backend verifier, **do not** let the gateway claim the nonce beforehand. Never rely solely on a per-instance local `ConcurrentHashMap` at gateways; concurrent replays across gateways would succeed.

### 7.4. Legitimate Retries Differ From Replays

```text
POST #1:
  X-Key-Id: merchant-a-k1
  X-Timestamp: T1
  X-Nonce: N1
  Idempotency-Key: payment-order-42
  Outcome: payment P42 committed, HTTP response lost.

POST #2 after retry/rotation:
  X-Key-Id: merchant-a-k2
  X-Timestamp: T2 (NEW)
  X-Nonce: N2 (NEW)
  Idempotency-Key: payment-order-42 (SAME)
  Outcome: HMAC valid, replay valid, business returns existing P42.
```

The **replay store** blocks repeating the same signing attempt; the **idempotency store** prevents the same business intent from causing duplicate side effects. Idempotency scoping should key on **stable authenticated principal + authorized tenant + operation + key**, not solely HMAC key ID; rotating k1→k2 must not create a new transaction namespace.

## 8. Admission Pipeline: From HTTP Ingress to Verified Identity

A sound HMAC gateway executes steps in a deliberate order:

```mermaid
flowchart TD
    A["Public HTTPS request"] --> B{"Valid TLS / route / Host / framing?"}
    B -->|No| R1["Reject at ingress"]
    B -->|Yes| C["Strip untrusted internal identity headers"]
    C --> D{"Exact security headers and bounded body?"}
    D -->|No| R2["400 / 413, no forward"]
    D -->|Yes| E["Select exactly one keyId from strict grammar"]
    E --> F["Trusted credential registry + secretRef"]
    F --> G{"ACTIVE or VERIFY_ONLY, not revoked?"}
    G -->|No| R3["401 / 503, no forward"]
    G -->|Yes| H["Compute canonical bytes / HmacSHA256"]
    H --> I{"Constant-time tag match?"}
    I -->|No| R4["401, no nonce claim"]
    I -->|Yes| J{"Signed timestamp fresh?"}
    J -->|No| R5["401, no nonce claim"]
    J -->|Yes| K["Shared atomic nonce claim"]
    K -->|Already used| R6["401 replay, no forward"]
    K -->|Store unavailable| R7["503 fail closed"]
    K -->|New| L["Verified principal + tenant + credential"]
    L --> M["Issue scoped internal identity assertion"]
    M --> N["Forward to authorized backend over protected channel"]
    N --> O["Backend verify assertion + resource authorization"]
    O --> P["Idempotency / business side effect"]
```

### 8.1. Denial-of-Service Defense Before Secret Lookup

Before HMAC is verified, callers can send arbitrary key IDs, huge bodies, or slow streams. Enforce:

- Limits on TCP/TLS connections, HTTP header sizes, request body sizes, and request timeouts at ingress.
- Reject malformed URI/Host, duplicate security fields, and excessive headers before secret lookups.
- Pre-authentication rate limits based on IP, network/routing identity, or anti-abuse anonymous buckets; **never use a raw tenant header to drain tenant B's quota**.
- Apply tenant/principal quotas only after authentication from the verified identity.
- Bounded concurrency and backpressure for blocking credential and nonce stores; never block the Reactor event loop with blocking JDBC/Vault clients.
- Never turn an "unknown key lookup" into an arbitrary Vault path lookup from raw input; read a trusted registry keyed by validated opaque key ID.

### 8.2. Fail Closed and Error Codes

| Scenario | Gateway outcome | Suggested HTTP status |
| --- | --- | --- |
| Method/URI/header violates contract | Malformed | 400 or 4xx per contract. |
| Body exceeds limit | Payload too large | 413. |
| Missing keyId/signature | Unauthenticated | 401 per API contract. |
| Unknown key, REVOKED, tag mismatch | Unauthenticated | Generic 401; never reveal key state. |
| Out-of-window timestamp or used nonce | Stale / replay | 401/4xx per contract; no forward. |
| Credential directory / Vault / nonce store timeout | Cannot verify | 503, **fail closed**. |
| Authenticated but lacks tenant/action permission | Forbidden | 403 or 404 masking at backend. |
| Idempotency fingerprint conflict | Business conflict | 409 per API contract. |
| Backend unreachable after gateway claimed nonce | Upstream failure | 502/503; retry with fresh nonce + same idem key. |

**Never return the "expected HMAC tag," `secretRef`, or key state** to the Internet. Internal logs record separate reason codes (`unknown_key`, `invalid_tag`, `stale`, `replay`, `revoked`), while client responses stay generic enough to prevent enumeration.

### 8.3. When Nonce Claim Succeeds Before Gateway Can Forward

This can occur:

```text
Gateway verifies HMAC → nonce claimed
Gateway crashes / network partitions before backend receives request
Client retries identical HTTP request => replay rejected
```

That is the correct anti-replay behavior: a nonce represents **a single signing attempt**, not a guarantee the request created a business effect. The client must issue a **new attempt** (fresh timestamp, nonce, and signature) while keeping `Idempotency-Key`. Never "undo a nonce" on upstream timeout, because it is unknown whether the request was forwarded or committed. Backend idempotency decides whether to return the prior result.

## 9. Propagating Identity From Gateway to Backend: More Than Just Adding a Header

After verification, the gateway knows:

```text
Verified principalId   = partner-service-42
Verified tenantId      = merchant-a
Verified credentialId  = cred-A2
Verified authMethod    = HMAC-SHA256/GATEWAY-HMAC-V1
Verified original path = /v1/tenants/merchant-a/payments
Verified method        = POST
Verified body digest   = SHA256(rawBody)
Verified timestamp     = 1767225600
```

**Next problem:** With what proof can the backend trust this data when a client could send identically named headers itself?

### 9.1. Wrong Way — Raw Trusted-Looking Headers

```http
X-Verified-Principal: admin
X-Verified-Tenant: merchant-b
X-Verified-Auth: HMAC
```

If an Internet client sends these three fields and the gateway forwards them unmodified, a backend reading them may grant wrong permissions **without any HMAC**. Renaming headers to `X-Internal-*` or `X-Authenticated-*` does not create a trust boundary.

### 9.2. Right Way — Sanitize + Internal Attestation + Authenticated Transport

Mandatory conditions:

1. **Strip** all inbound headers resembling internal identity/verified attributes at the gateway before routing.
2. Only a trusted gateway, after HMAC passes, mints an assertion using a **dedicated issuer key** (never reuse client HMAC shared secrets for backend trust).
3. The gateway→backend channel is protected by mTLS/workload identity or strong network isolation; the backend authenticates both **source workload** and cryptographic assertion per trust model.
4. Assertions carry **issuer, audience, subject, tenant, credential, authentication method, issued-at, short expiry, unique ID**, and optional signed-target/body digest bindings if the backend relies on them for authorization.
5. Backend **verifies signature, algorithm allowlist, issuer, audience, and expiry, rejecting `alg=none`**, never merely Base64-decoding JWTs.
6. Backend checks actions, grants, tenant, and resources against authoritative data; never trust `payments:create` merely because the client declared it.
7. Backend has no direct-to-service access path bypassing identity verification.
8. If an assertion is missing, corrupted, expired, or the issuer key store is unavailable, **fail closed**.

Illustrative claims (not a real signed JWT):

```json
{
  "iss": "https://gateway-issuer.internal.example.test",
  "aud": "payments-backend",
  "sub": "partner-service-42",
  "tenant_id": "merchant-a",
  "credential_id": "cred-A2",
  "auth_method": "HMAC-SHA256/GATEWAY-HMAC-V1",
  "auth_time": 1767225600,
  "iat": 1767225601,
  "exp": 1767225631,
  "jti": "gateway-assertion-unique-id",
  "method": "POST",
  "original_target": "/v1/tenants/merchant-a/payments?orderId=42",
  "body_sha256": "<LOWERCASE_HEX_OF_SIGNED_RAW_BODY>"
}
```

**Claims are illustrative only**; `exp`/`iat` and dummy domains are not production config. Never embed raw shared secrets or full HMAC signatures in assertions. Issuer keys require their own rotation/revocation policy, independent of per-client HMAC credentials.

### 9.3. Binding Assertions to the Backend Request When Necessary

A verified identity assertion containing only `sub/tenant` without binding to method/target/body can be reused across **any request**. Replaying that token to a different operation within its short lifetime can have severe impact. Depending on the threat model:

- Bind service-specific audience, short lifetimes, and `jti`/replay defenses where needed.
- Bind method + original target + body digest or canonical request digest inside the assertion.
- Backend verifies that fields used in authorization still match the **post-routing** request, with trusted original-target mappings when paths are rewritten.
- Never reuse assertions across distinct retry requests; never let the gateway forward tenant A's assertion to route/service B.
- Accept issuer identities only from allowlisted workloads/mTLS peers and pinned signing algorithms.

**Warning:** if the gateway rewrites the body after minting an assertion over the original bytes, the backend must understand the binding between original and received bodies. The cleanest design is **never modifying a signed body**, avoiding verifying payload A while processing payload B.

### 9.4. Gateway Authn Does Not Replace Backend Authz

```text
Gateway says:
  HMAC valid for credential cred-A2
  principal=service-A, tenant=merchant-a
  method=POST, path=/v1/tenants/merchant-b/payments

Backend asks:
  Does service-A have payments:create on merchant-b?
  Does orderId=42 belong to merchant-b?
  Does amount/beneficiary comply with merchant-b policy?
  Has Idempotency-Key already committed?
```

**If the principal holds permissions only for merchant-a, the backend must deny requests targeting merchant-b** even though client A validly signed the request to merchant-b. The gateway may reject coarse tenant mismatches early to shed load, yet backend resource authorization remains mandatory.

## 10. Route Matching and Filter Ordering: Zero Shortcuts Around HMAC

A gateway typically defines multiple routes:

```text
/public/health             -> health-backend      (no client HMAC, narrow)
/v1/tenants/{t}/payments   -> payment-backend     (HMAC mandatory)
/internal/admin/**         -> admin-backend       (NOT public)
/v1/partners/**            -> partner-backend     (separate auth policy)
unmatched                  -> explicit 404/403
```

**Hazards:**

- Route predicates that are too narrow—e.g., matching `/v1/payments` while the controller also serves `/v1/payments/`.
- A gateway filter attached to one route while a catch-all route forwards to the same backend without authentication.
- An allowlisted health/admin path accidentally prefix-matching a payment path.
- Route rewrites running **before** the HMAC canonicalizer while clients sign the external target.
- Filter ordering constructing an authenticated identity from raw headers before HMAC runs.
- A custom `GlobalFilter` returning `chain.filter(exchange)` for requests that fail a naive match, when the route still reaches payments under an alternate path.
- Direct calls reaching the backend and bypassing the gateway.

### 10.1. Route Coverage Invariant

For the set of HMAC-required endpoints `H`, ensure:

\[
\forall r\in H,\quad
\operatorname{routeToBusiness}(r)
\Rightarrow \operatorname{hmacAuthenticated}(r)
\]

Never rely solely on "route `/v1/tenants/**` has an HMAC filter." Test encoded slashes, trailing slashes, duplicate slashes, alternate hosts, forwards/rewrites, URL normalization, and HTTP/2 path mapping.

### 10.2. Gateway Filters Are Not Spring Security Servlet Filters

Spring Cloud Gateway uses WebFlux/Gateway `GlobalFilter` / `GatewayFilter` and routing filters; Spring Security WebFlux uses `SecurityWebFilterChain`. Their lifecycles and ordering differ from Servlet `OncePerRequestFilter`.

- `GlobalFilter` runs inside the gateway filter chain **after a route has matched** in Spring Cloud Gateway Server WebFlux; it does not automatically enforce HTTP security for unrouted requests.
- `GatewayFilter` can be attached to a route, yet **every route targeting the same backend** must be protected.
- Spring Security WebFlux `SecurityWebFilterChain` can enforce authentication/authorization at the WebFilter level, though custom HMAC request-body handling must fit reactive streams properly.
- Never copy thread-local Servlet `SecurityContextHolder` patterns into Reactor/WebFlux expecting the principal to propagate automatically.
- With blocking Redis/Vault/JDBC clients, never block the Netty event loop; use async/reactive APIs or appropriately bounded schedulers.

**Scope of the Java examples below:** they use a simple WebFlux `GlobalFilter` to illustrate raw-body buffering, verification, and forwarding, not a complete ingress WAF, trusted assertion issuer, routing policy, and distributed consistency layer.

## 11. Multi-Tenant, Scopes, and Business Idempotency Across Gateways

### 11.1. Tenant in the URI Is Only a Requested Target

Example:

```text
Request path:       /v1/tenants/merchant-b/payments
X-Key-Id:           merchant-a-k2
Credential owner:   principal service-A, tenant merchant-a
Signature:          HMAC(K_A2, request to merchant-b) -> VALID
```

The HMAC is valid because the holder of K_A2 can sign any request bytes. That does not mean K_A2 is authorized to act on merchant-b.

The gateway can verify `requestedTenant == credential.tenantId` for **per-tenant credentials**; if a principal holds delegated grants across multiple tenants, authorization must evaluate grants for the exact action/scope rather than simple equality. The backend always verifies actual resource ownership against the authorized tenant.

### 11.2. Idempotency Namespace

```text
idempotencyKey =
  (authenticatedPrincipal, verifiedTenant, operation, Idempotency-Key)
```

Do not use `(X-Key-Id, Idempotency-Key)` because rotating k1→k2 could cause duplicate payments. Do not use `(raw X-Tenant-Id, Idempotency-Key)` because callers could shift tenant inputs to probe or pollute cache namespaces. Never perform business idempotency lookups before authentication and authorization, as that can leak prior responses.

### 11.3. Quotas and Rate Limits

Pre-HMAC: IP, connection, and anonymous allowlist controls to mitigate abuse. Post-HMAC: principal and verified-tenant quotas. If you read `X-Tenant-Id=merchant-b` from attacker A before authentication to deduct quota, A can exhaust B's quota without access to B.

### 11.4. HMAC Keys Are Not Backend JWT Signing Keys

The HMAC key shared between client and gateway is a symmetric secret for signing requests. Assertions/JWTs between gateway and backend belong to **a separate trust domain** with distinct audience, issuer, short expiry, and independent key management. Never reuse client K_A to sign internal identity tokens, as client A could then impersonate the gateway.

## 12. Monitoring and Operations at the Gateway

| Metric / log category | Purpose |
| --- | --- |
| `hmac_gateway_auth_success_total` | Requests passing verification by route/client class. |
| `hmac_gateway_invalid_tag_total` | Mismatches between client and gateway signing inputs. |
| `hmac_gateway_malformed_total` | Duplicate headers, missing fields, malformed URIs/signatures. |
| `hmac_gateway_stale_timestamp_total` | Clock skew, delayed deliveries, or replay attempts. |
| `hmac_gateway_nonce_replay_total` | Replayed signing attempts or concurrent claims. |
| `hmac_gateway_key_rejected_total` | Revoked, unknown, prepared, or expired credentials. |
| `hmac_gateway_credential_lookup_error_total` | Vault/registry outages or ACL failures. |
| `hmac_gateway_replay_store_error_total` | Redis/SQL claim failures requiring fail-closed rejection. |
| `hmac_gateway_body_buffer_rejected_total` | Oversized bodies, slow clients, rate abuse. |
| `gateway_route_auth_coverage_gap_total` | Routes to sensitive backends missing HMAC enforcement. |
| `gateway_assertion_issue_failed_total` | Internal issuer/token service unavailability. |
| `backend_assertion_invalid_total` | Invalid token issuer, audience, signature, or binding. |
| `backend_resource_forbidden_total` | HMAC passed, permission/tenant/resource denied. |
| `gateway_credential_revision_lag_seconds` | Regions/caches lagging behind revocation state. |
| `gateway_hmac_latency_seconds` | Latency of canonicalization, HMAC, registry, and nonce store. |

**Never log** raw secrets, Vault tokens, expected tags, full `X-Signature`, full sensitive bodies, authorization tokens, or internal assertion headers. Key ID/tenant may be masked or placed in access-controlled audit logs, avoiding high-cardinality metric labels and enumeration.

### 12.1. Quick Runbook When 401s Spike After a Gateway Release

1. Determine whether failures occur at **gateway verification** or **backend assertion/authorization**; do not lump everything together as 401.
2. Compare client and gateway signing input bytes over **public test fixtures**, covering method, authority, path, query, headers, and body SHA-256.
3. Compare raw external target against post-rewrite target; check `Host`/`:authority`/`X-Forwarded-*` provenance.
4. Check for duplicate security headers and header merging at WAF/edge layers.
5. Check whether the gateway transforms `Content-Type`, gzip, or JSON bodies.
6. Check key ID registry bindings, environment, key state, and cache revisions.
7. Check server time/clock skew and the nonce replay store; look for double-claims caused by duplicate filter registration.
8. Roll back gateway code/config if the root cause is a rewrite regression; **never disable HMAC or drop signed fields**.
9. If a secret is compromised, revoke/roll-forward per incident process; **never** re-enable a REVOKED key just to stop 401s.
10. After fixing, canary with both HMAC-valid and HMAC-invalid fixtures; negative tests must continue rejecting.

---

## 13. Java 17+: Simulating the Gateway HMAC Verifier (Offline, Framework-Free)

Before writing a live WebFlux filter, extract cryptography, freshness, replay, and credential policies into a standalone **pure-Java core** testable with `Clock.fixed`. This avoids coupling crypto logic to a framework version or implicit body/header transformations.

The example below demonstrates:

- A credential registry with **global-unique** key IDs returning trusted principal/tenant/secret/state.
- Full 32-byte HmacSHA256 with `v1=` + unpadded Base64URL signature formatting.
- Canonical method, authority, path, query, signed headers, and raw body digest.
- Strict signed-metadata grammar, exact target fixtures, and body size bounds.
- Timestamp freshness of ±300 seconds and nonce TTL `T+P+margin`.
- Single-JVM atomic replay store (demo only).
- Gateway returning **VerifiedIdentity**; backend checks tenant/action/resource separately.
- A request validly signed by client A for tenant B stays HMAC-valid, yet **backend authorization denies**.
- `REVOKED` credentials are rejected even when the HMAC is mathematically valid.
- Two concurrent attempts with the same nonce across two threads: only one passes in a single JVM.
- Credential registry or replay store failures return `UNAVAILABLE` without minting an identity.

### 13.1. `GatewayHmacVerifierDemo.java`

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.Arrays;
import java.util.Base64;
import java.util.HexFormat;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.concurrent.Callable;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class GatewayHmacVerifierDemo {
    private static final HexFormat HEX = HexFormat.of();
    private static final long PAST = 300;
    private static final long FUTURE = 300;
    private static final long NONCE_MARGIN = 60;
    private static final String PREFIX =
        "HMAC-SHA256/GATEWAY-HMAC-V1\n";
    private static final String SIGNED_NAMES =
        "content-type;idempotency-key;x-key-id;"
        + "x-nonce;x-timestamp";
    private static final String TENANT_SLUG =
        "[a-z0-9](?:[a-z0-9-]{0,30}[a-z0-9])?";
    private static final Pattern PATH =
        Pattern.compile(
            "^/v1/tenants/(" + TENANT_SLUG + ")/payments$");

    private GatewayHmacVerifierDemo() {}

    enum KeyState {
        PREPARED, ACTIVE, VERIFY_ONLY, REVOKED
    }

    enum Decision {
        ACCEPT, MALFORMED, UNAUTHENTICATED,
        STALE, REPLAY, UNAVAILABLE
    }

    record Credential(
            String keyId,
            String credentialId,
            String principalId,
            String tenantId,
            KeyState state,
            long verifyUntil,
            byte[] secret,
            Set<String> authorities) {
        Credential {
            Objects.requireNonNull(keyId);
            Objects.requireNonNull(credentialId);
            Objects.requireNonNull(principalId);
            Objects.requireNonNull(tenantId);
            Objects.requireNonNull(state);
            Objects.requireNonNull(secret);
            Objects.requireNonNull(authorities);
            secret = secret.clone();
            authorities = Set.copyOf(authorities);
        }

        @Override
        public byte[] secret() {
            return secret.clone();
        }
    }

    interface CredentialDirectory {
        Credential lookup(String keyId);
    }

    static final class LocalDirectory implements CredentialDirectory {
        private final ConcurrentHashMap<String, Credential> keys =
            new ConcurrentHashMap<>();
        volatile boolean unavailable;

        void put(Credential c) {
            keys.put(c.keyId(), c);
        }

        @Override
        public Credential lookup(String keyId) {
            if (unavailable) {
                throw new IllegalStateException(
                    "Credential registry unavailable");
            }
            return keys.get(keyId);
        }
    }

    interface ReplayStore {
        boolean claim(String scopedNonce, long expiry, long now);
    }

    // Not distributed; only for demonstrating atomicity in a JVM.
    static final class LocalReplayStore implements ReplayStore {
        private final ConcurrentHashMap<String, Long> seen =
            new ConcurrentHashMap<>();
        volatile boolean unavailable;

        @Override
        public boolean claim(
                String scopedNonce, long expiry, long now) {
            if (unavailable) {
                throw new IllegalStateException("Nonce store down");
            }
            if (expiry <= now) {
                throw new IllegalStateException(
                    "Replay expiry already passed");
            }
            AtomicBoolean claimed = new AtomicBoolean(false);
            seen.compute(scopedNonce, (k, previousExpiry) -> {
                if (previousExpiry == null
                        || previousExpiry <= now) {
                    claimed.set(true);
                    return expiry;
                }
                return previousExpiry;
            });
            return claimed.get();
        }
    }

    record SignedRequest(
            String method,
            String authority,
            String rawPath,
            String rawQuery,
            String contentType,
            String idempotencyKey,
            String keyId,
            String timestamp,
            String nonce,
            byte[] rawBody,
            String signature) {
        SignedRequest {
            Objects.requireNonNull(method);
            Objects.requireNonNull(authority);
            Objects.requireNonNull(rawPath);
            Objects.requireNonNull(rawQuery);
            Objects.requireNonNull(contentType);
            Objects.requireNonNull(idempotencyKey);
            Objects.requireNonNull(keyId);
            Objects.requireNonNull(timestamp);
            Objects.requireNonNull(nonce);
            Objects.requireNonNull(rawBody);
            Objects.requireNonNull(signature);
            rawBody = rawBody.clone();
        }
        @Override
        public byte[] rawBody() {
            return rawBody.clone();
        }
    }

    record VerifiedIdentity(
            String credentialId,
            String principalId,
            String tenantId,
            String targetTenant,
            Set<String> authorities) {
        VerifiedIdentity {
            authorities = Set.copyOf(authorities);
        }
    }

    record Result(Decision decision, VerifiedIdentity identity) {}

    static String targetTenant(SignedRequest request) {
        Matcher m = PATH.matcher(request.rawPath());
        if (!m.matches()) {
            throw new IllegalArgumentException(
                "Invalid signed route");
        }
        return m.group(1);
    }

    static void validate(SignedRequest r) {
        if (!"POST".equals(r.method())
                || !"api.example.test".equals(r.authority())
                || !"orderId=42".equals(r.rawQuery())
                || !"application/json".equals(r.contentType())
                || !r.idempotencyKey()
                    .matches("[A-Za-z0-9._-]{1,64}")
                || !r.keyId().matches("[A-Za-z0-9._-]{1,64}")
                || !r.timestamp().matches("[1-9][0-9]{9,10}")
                || !r.nonce().matches("[0-9a-f]{32}")
                || r.rawBody().length > 64 * 1024) {
            throw new IllegalArgumentException(
                "Noncanonical request grammar");
        }
        targetTenant(r);
    }

    static String canonical(SignedRequest r)
            throws GeneralSecurityException {
        validate(r);
        byte[] bodyHash = MessageDigest.getInstance("SHA-256")
            .digest(r.rawBody());

        return String.join("\n",
            r.method(),
            r.authority(),
            r.rawPath(),
            r.rawQuery(),
            "content-type:" + r.contentType(),
            "idempotency-key:" + r.idempotencyKey(),
            "x-key-id:" + r.keyId(),
            "x-nonce:" + r.nonce(),
            "x-timestamp:" + r.timestamp(),
            SIGNED_NAMES,
            HEX.formatHex(bodyHash));
    }

    static byte[] hmac(SignedRequest r, byte[] secret)
            throws GeneralSecurityException {
        if (secret.length != 32) {
            throw new IllegalStateException(
                "Test credential has incorrect key size");
        }
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));
        return mac.doFinal((PREFIX + canonical(r))
            .getBytes(StandardCharsets.UTF_8));
    }

    static String encodeTag(byte[] tag) {
        if (tag.length != 32) {
            throw new IllegalArgumentException(
                "Expected full HMAC-SHA256 tag");
        }
        return "v1=" + Base64.getUrlEncoder()
            .withoutPadding().encodeToString(tag);
    }

    static byte[] decodeTag(String text) {
        if (!text.matches("v1=[A-Za-z0-9_-]{43}")) {
            throw new IllegalArgumentException(
                "Invalid signature grammar");
        }
        String b64 = text.substring(3);
        byte[] tag = Base64.getUrlDecoder().decode(b64);
        if (tag.length != 32
                || !b64.equals(Base64.getUrlEncoder()
                    .withoutPadding().encodeToString(tag))) {
            throw new IllegalArgumentException(
                "Noncanonical Base64URL signature");
        }
        return tag;
    }

    // The client has its own provisioned secret; only demo shares
    // test bytes in the same JVM to generate signed fixtures.
    static SignedRequest sign(
            String tenant,
            String keyId,
            String timestamp,
            String nonce,
            String idempotencyKey,
            String json,
            byte[] clientSecret)
            throws GeneralSecurityException {
        SignedRequest unsigned = new SignedRequest(
            "POST", "api.example.test",
            "/v1/tenants/" + tenant + "/payments",
            "orderId=42",
            "application/json",
            idempotencyKey,
            keyId, timestamp, nonce,
            json.getBytes(StandardCharsets.UTF_8),
            "");
        return new SignedRequest(
            unsigned.method(), unsigned.authority(),
            unsigned.rawPath(), unsigned.rawQuery(),
            unsigned.contentType(), unsigned.idempotencyKey(),
            unsigned.keyId(), unsigned.timestamp(),
            unsigned.nonce(), unsigned.rawBody(),
            encodeTag(hmac(unsigned, clientSecret)));
    }

    static Result reject(Decision decision) {
        return new Result(decision, null);
    }

    static Result verify(
            SignedRequest r,
            CredentialDirectory directory,
            ReplayStore replay,
            Clock clock) {

        byte[] supplied;
        try {
            validate(r);
            supplied = decodeTag(r.signature());
        } catch (IllegalArgumentException malformed) {
            return reject(Decision.MALFORMED);
        }

        Credential credential;
        try {
            credential = directory.lookup(r.keyId());
        } catch (RuntimeException unavailable) {
            return reject(Decision.UNAVAILABLE);
        }

        if (credential == null
                || !credential.keyId().equals(r.keyId())) {
            return reject(Decision.UNAUTHENTICATED);
        }

        long now = clock.instant().getEpochSecond();
        if ((credential.state() != KeyState.ACTIVE
                && credential.state() != KeyState.VERIFY_ONLY)
                || (credential.state() == KeyState.VERIFY_ONLY
                    && now > credential.verifyUntil())) {
            return reject(Decision.UNAUTHENTICATED);
        }

        byte[] secret = credential.secret();
        byte[] expected;
        try {
            expected = hmac(r, secret);
        } catch (GeneralSecurityException
                | IllegalStateException error) {
            return reject(Decision.UNAVAILABLE);
        } finally {
            // Best effort. JCA may make other internal copies.
            Arrays.fill(secret, (byte) 0);
        }

        if (!MessageDigest.isEqual(expected, supplied)) {
            return reject(Decision.UNAUTHENTICATED);
        }

        long t;
        try {
            t = Long.parseLong(r.timestamp());
        } catch (NumberFormatException invalid) {
            return reject(Decision.MALFORMED);
        }
        if (t < now - PAST || t > now + FUTURE) {
            return reject(Decision.STALE);
        }

        long expiry;
        try {
            expiry = Math.addExact(
                Math.addExact(t, PAST), NONCE_MARGIN);
        } catch (ArithmeticException overflow) {
            return reject(Decision.MALFORMED);
        }

        String nonceKey = credential.credentialId()
            + ":" + r.nonce();
        boolean claimed;
        try {
            claimed = replay.claim(nonceKey, expiry, now);
        } catch (RuntimeException unavailable) {
            return reject(Decision.UNAVAILABLE);
        }
        if (!claimed) {
            return reject(Decision.REPLAY);
        }

        return new Result(
            Decision.ACCEPT,
            new VerifiedIdentity(
                credential.credentialId(),
                credential.principalId(),
                credential.tenantId(),
                targetTenant(r),
                credential.authorities()));
    }

    // This belongs to a backend authorization policy, not HMAC.
    static boolean mayCreatePayment(VerifiedIdentity identity) {
        return identity != null
            && identity.authorities().contains("payments:create")
            && identity.tenantId().equals(identity.targetTenant());
    }

    private static void assertDecision(
            Result r, Decision expected) {
        if (r.decision() != expected) {
            throw new AssertionError(
                "Expected " + expected + " but saw " + r.decision());
        }
        if (expected != Decision.ACCEPT && r.identity() != null) {
            throw new AssertionError(
                "Rejected request leaked a verified identity");
        }
    }

    private static void check(boolean condition, String reason) {
        if (!condition) throw new AssertionError(reason);
    }

    public static void main(String[] args) throws Exception {
        // PUBLIC FIXTURE SECRETS. NEVER deploy to a real gateway.
        byte[] kA1 = HEX.parseHex(
            "000102030405060708090a0b0c0d0e0f"
            + "101112131415161718191a1b1c1d1e1f");
        byte[] kA2 = HEX.parseHex(
            "f0e0d0c0b0a090807060504030201000"
            + "ffeeddccbbaa99887766554433221100");
        byte[] kB1 = HEX.parseHex(
            "101112131415161718191a1b1c1d1e1f"
            + "202122232425262728292a2b2c2d2e2f");
        byte[] kRevoked = HEX.parseHex(
            "ffeeddbbccaa99887766554433221100"
            + "00112233445566778899aabbccddeeff");

        LocalDirectory directory = new LocalDirectory();
        directory.put(new Credential(
            "merchant-a-k1", "cred-A1",
            "service-A", "merchant-a",
            KeyState.VERIFY_ONLY, 1767226200L,
            kA1, Set.of("payments:create")));
        directory.put(new Credential(
            "merchant-a-k2", "cred-A2",
            "service-A", "merchant-a",
            KeyState.ACTIVE, Long.MAX_VALUE,
            kA2, Set.of("payments:create")));
        directory.put(new Credential(
            "merchant-b-k1", "cred-B1",
            "service-B", "merchant-b",
            KeyState.ACTIVE, Long.MAX_VALUE,
            kB1, Set.of("payments:create")));
        directory.put(new Credential(
            "merchant-a-revoked", "cred-R",
            "service-A", "merchant-a",
            KeyState.REVOKED, 0,
            kRevoked, Set.of("payments:create")));

        Clock fixed = Clock.fixed(
            Instant.ofEpochSecond(1767225600L),
            ZoneOffset.UTC);
        String json =
            "{\"amount\":100000,\"currency\":\"VND\"}";
        String t = "1767225600";
        LocalReplayStore store = new LocalReplayStore();

        SignedRequest a = sign(
            "merchant-a", "merchant-a-k1", t,
            "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
            "payment-order-42", json, kA1);
        Result first = verify(a, directory, store, fixed);
        assertDecision(first, Decision.ACCEPT);
        check(mayCreatePayment(first.identity()),
            "Tenant A should be allowed");
        assertDecision(
            verify(a, directory, store, fixed),
            Decision.REPLAY);

        // Same textual nonce in another credential namespace is fine.
        SignedRequest b = sign(
            "merchant-b", "merchant-b-k1", t,
            "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
            "payment-order-42", json, kB1);
        Result otherTenant = verify(b, directory, store, fixed);
        assertDecision(otherTenant, Decision.ACCEPT);
        check(mayCreatePayment(otherTenant.identity()),
            "Tenant B should be allowed");

        // CRITICAL: Client A signs tenant B with its real K_A.
        // HMAC can be valid; backend authorization MUST deny.
        SignedRequest aTargetsB = sign(
            "merchant-b", "merchant-a-k2", t,
            "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb",
            "payment-order-43", json, kA2);
        Result crossTenant =
            verify(aTargetsB, directory, store, fixed);
        assertDecision(crossTenant, Decision.ACCEPT);
        check(!mayCreatePayment(crossTenant.identity()),
            "Cross-tenant authorization bypass");

        // Tamper path AFTER signing, retaining old tag.
        SignedRequest signedA = sign(
            "merchant-a", "merchant-a-k2", t,
            "cccccccccccccccccccccccccccccccc",
            "payment-order-44", json, kA2);
        SignedRequest tamperedPath = new SignedRequest(
            signedA.method(), signedA.authority(),
            "/v1/tenants/merchant-b/payments",
            signedA.rawQuery(), signedA.contentType(),
            signedA.idempotencyKey(), signedA.keyId(),
            signedA.timestamp(), signedA.nonce(),
            signedA.rawBody(), signedA.signature());
        assertDecision(
            verify(tamperedPath, directory, store, fixed),
            Decision.UNAUTHENTICATED);

        // Wrong secret for declared keyId.
        SignedRequest wrongKey = sign(
            "merchant-a", "merchant-a-k2", t,
            "dddddddddddddddddddddddddddddddd",
            "payment-order-45", json, kB1);
        assertDecision(
            verify(wrongKey, directory, store, fixed),
            Decision.UNAUTHENTICATED);

        // Revoked credential must never authenticate.
        SignedRequest revoked = sign(
            "merchant-a", "merchant-a-revoked", t,
            "eeeeeeeeeeeeeeeeeeeeeeeeeeeeeeee",
            "payment-order-46", json, kRevoked);
        assertDecision(
            verify(revoked, directory, store, fixed),
            Decision.UNAUTHENTICATED);

        // Past-window boundary: t-301 is rejected.
        SignedRequest stale = sign(
            "merchant-a", "merchant-a-k2", "1767225299",
            "ffffffffffffffffffffffffffffffff",
            "payment-order-47", json, kA2);
        assertDecision(
            verify(stale, directory, store, fixed),
            Decision.STALE);

        // A retry uses a NEW nonce and keeps idem key.
        SignedRequest rotatedRetry = sign(
            "merchant-a", "merchant-a-k2", t,
            "11111111111111111111111111111111",
            "payment-order-42", json, kA2);
        Result retry = verify(rotatedRetry, directory, store, fixed);
        assertDecision(retry, Decision.ACCEPT);
        String idem1 = first.identity().principalId() + ":"
            + first.identity().tenantId() + ":payments:create:"
            + a.idempotencyKey();
        String idem2 = retry.identity().principalId() + ":"
            + retry.identity().tenantId() + ":payments:create:"
            + rotatedRetry.idempotencyKey();
        check(idem1.equals(idem2),
            "Rotation must not reset business idempotency");

        // Credential registry outage: fail closed.
        directory.unavailable = true;
        assertDecision(
            verify(signedA, directory, new LocalReplayStore(), fixed),
            Decision.UNAVAILABLE);
        directory.unavailable = false;

        // Nonce store outage: fail closed.
        LocalReplayStore offlineReplay = new LocalReplayStore();
        offlineReplay.unavailable = true;
        assertDecision(
            verify(signedA, directory, offlineReplay, fixed),
            Decision.UNAVAILABLE);

        // Concurrent copies of one signed attempt:
        // one ACCEPT and one REPLAY, within THIS JVM only.
        SignedRequest concurrent = sign(
            "merchant-a", "merchant-a-k2", t,
            "22222222222222222222222222222222",
            "payment-order-race", json, kA2);
        LocalReplayStore racingStore = new LocalReplayStore();
        ExecutorService pool = Executors.newFixedThreadPool(2);
        CountDownLatch ready = new CountDownLatch(2);
        CountDownLatch go = new CountDownLatch(1);
        Callable<Decision> work = () -> {
            ready.countDown();
            go.await();
            return verify(concurrent, directory, racingStore, fixed)
                .decision();
        };
        try {
            Future<Decision> left = pool.submit(work);
            Future<Decision> right = pool.submit(work);
            check(ready.await(5, TimeUnit.SECONDS),
                "Racing workers did not start");
            go.countDown();
            Decision d1 = left.get(5, TimeUnit.SECONDS);
            Decision d2 = right.get(5, TimeUnit.SECONDS);
            check(
                (d1 == Decision.ACCEPT && d2 == Decision.REPLAY)
                || (d2 == Decision.ACCEPT && d1 == Decision.REPLAY),
                "Nonce claim was not atomic");
        } finally {
            go.countDown();
            pool.shutdownNow();
        }

        System.out.println(
            "PASS: gateway HMAC, replay, identity and tenant isolation");
    }
}
```

### 13.2. How to Run the Lab

Save the file as `GatewayHmacVerifierDemo.java` and use JDK 17+:

```bash
javac GatewayHmacVerifierDemo.java
java GatewayHmacVerifierDemo
```

Expected output **if actually compiled and run successfully**:

```text
PASS: gateway HMAC, replay, identity and tenant isolation
```

**Do not claim this snippet was executed in STEP 4.** This is a documentation lesson, not a build/test run. The literal secrets are **public test keys**—never provision them to customers.

### 13.3. Limitations of the Sample Program

1. No real HTTP ingress: `SignedRequest` simulates a field set already parsed and strictly validated from HTTP; it does not test header coalescing or HTTP smuggling.
2. No real reverse proxy: `authority` and `rawPath` are supplied by fixture code, proving nothing about provenance of `Host` or forwarded metadata.
3. `LocalReplayStore` is atomic within **one JVM** only; production needs shared claims across all gateways eligible for the same key.
4. `CredentialDirectory` is in-memory only, lacking Vault ACLs, revocation epochs, or distributed cache invalidation.
5. `mayCreatePayment` is a simple coarse tenant/action check; production backends must check resource ownership and dynamic grants.
6. `sign(...)` and `verify(...)` share the same canonical helper, so add **independent golden vectors** to catch shared bugs between signer and verifier.
7. No gateway issuer/assertion signing; that is a separate trust domain covered in Section 9 and the adapter below.
8. Code uses fixture timestamps and `Clock.fixed`; production uses a synchronized UTC clock with skew monitoring.
9. No idempotency or payment persistence; `idem1==idem2` illustrates the namespace only.
10. `Credential.secret()` clones and zeros local copies best-effort; the JCA/JVM may retain unzeroed copies, so secret managers and process isolation remain essential.

### 13.4. Why Isn't `mayCreatePayment` Called Inside the Verifier?

Placing authorization after verified identity clarifies that `aTargetsB` **passed HMAC** yet still **was denied permission to create a payment for tenant B**. Production may place coarse tenant binding in the gateway to block early, while backend authorization (resource owner/operation/tenant grants) remains the final authority.

### 13.5. When Should HMAC Be Checked Before Timestamp?

This example checks grammar and key policy then HMAC **before** checking freshness and claiming the nonce. Doing so stops bad-tag requests from "burning" legitimate nonces. Systems may reject out-of-window timestamps earlier to save compute if they ensure attackers gain no problematic oracle and no replay state is written before proof; document the order explicitly and test negative cases.

---

## 14. Spring Cloud Gateway WebFlux: Gateway Filter Verifying HMAC Over the Raw Body

In Spring Cloud Gateway **Server WebFlux**, code typically uses `GlobalFilter` or `GatewayFilter`, `ServerWebExchange`, Reactor `Mono`/`Flux`, and `DataBuffer`. Never use Spring MVC's Servlet `OncePerRequestFilter` or thread-local `SecurityContextHolder` inside a reactive gateway.

The snippet below is a Spring Cloud Gateway Server WebFlux **integration sketch**, not a copy-paste production project. Pick a Spring Cloud BOM compatible with your Spring Boot version and verify packages, APIs, and filter ordering in your exact version. This demo supports only JSON bodies up to 64 KiB—not streaming file uploads, WebSockets, gRPC, or custom non-blocking downstream body parsers.

### 14.1. Route Coverage Must Be Configured First

```text
payment-hmac
  path /v1/tenants/{tenant}/payments
  -> payments-backend
  -> must pass HMAC, nonce and identity assertion

public-health
  path /health
  -> readiness handler
  -> narrowly allowed without HMAC

any-other-route
  -> forbidden until separately reviewed
```

`payment-hmac` and `public-health` are **application-defined route IDs**, not built-in features. When gateway route definitions are written in YAML or Java DSL, ensure **no alternate route** or URL rewrite creates a path to the payment backend bypassing HMAC.

### 14.2. Contracts for Backend Adapters

```java
package com.example.gatewayhmac;

import reactor.core.publisher.Mono;

record CapturedHmacRequest(
        String method, String authority, String path,
        String query, String contentType, String idempotencyKey,
        String keyId, String timestamp, String nonce,
        String signature, byte[] rawBody) {
    CapturedHmacRequest {
        rawBody = rawBody.clone();
    }
    @Override public byte[] rawBody() {
        return rawBody.clone();
    }
}

record VerifiedGatewayIdentity(
        String credentialId,
        String principalId,
        String tenantId,
        long registryRevision) {}

// Must verify trusted credential/state, full HMAC, freshness,
// shared atomic nonce claim. Must be nonblocking on event loop.
interface GatewayAuthenticator {
    Mono<VerifiedGatewayIdentity> authenticate(
        CapturedHmacRequest request);
}

// Creates a SIGNED internal assertion with issuer/audience/expiry
// and signed request binding, using a distinct issuer key.
interface GatewayAssertionIssuer {
    Mono<String> issue(
        VerifiedGatewayIdentity verified,
        CapturedHmacRequest originalRequest);
}
```

In production, `GatewayAuthenticator` calls a credential directory with revocation policies, byte-level HmacSHA256 verification, a synchronized clock, and a shared atomic nonce store. `GatewayAssertionIssuer` must not simply concatenate `"principal="+id` into a string: it must sign the assertion with a dedicated key only after HMAC passes, and the backend must verify it.

### 14.3. `HmacAtGatewayFilter.java`

```java
package com.example.gatewayhmac;

import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.Objects;
import java.util.regex.Pattern;
import org.springframework.cloud.gateway.filter.GatewayFilterChain;
import org.springframework.cloud.gateway.filter.GlobalFilter;
import org.springframework.cloud.gateway.route.Route;
import org.springframework.core.Ordered;
import org.springframework.core.io.buffer.DataBuffer;
import org.springframework.core.io.buffer.DataBufferLimitException;
import org.springframework.core.io.buffer.DataBufferUtils;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpMethod;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.server.reactive.ServerHttpRequest;
import org.springframework.http.server.reactive.ServerHttpRequestDecorator;
import org.springframework.stereotype.Component;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

import static org.springframework.cloud.gateway.support.ServerWebExchangeUtils
    .GATEWAY_ROUTE_ATTR;

@Component
public final class HmacAtGatewayFilter
        implements GlobalFilter, Ordered {
    private static final int MAX_BODY = 64 * 1024;
    private static final Pattern TARGET = Pattern.compile(
        "^/v1/tenants/[a-z0-9](?:[a-z0-9-]{0,30}[a-z0-9])?"
        + "/payments$");

    private final GatewayAuthenticator authenticator;
    private final GatewayAssertionIssuer issuer;

    public HmacAtGatewayFilter(
            GatewayAuthenticator authenticator,
            GatewayAssertionIssuer issuer) {
        this.authenticator = Objects.requireNonNull(authenticator);
        this.issuer = Objects.requireNonNull(issuer);
    }

    @Override public int getOrder() {
        // EXAMPLE only. Inspect actual global/route filter order.
        return -10000;
    }

    @Override
    public Mono<Void> filter(
            ServerWebExchange exchange,
            GatewayFilterChain chain) {

        // Untrusted identity headers may be supplied by Internet.
        // Remove them even when the request is for a public route.
        ServerHttpRequest clean =
            exchange.getRequest().mutate().headers(h -> {
                h.remove("X-Gateway-Assertion");
                h.remove("X-Verified-Principal");
                h.remove("X-Verified-Tenant");
                // HMAC-only route must not fall back to a client
                // Bearer token or cookie-based backend session.
                h.remove(HttpHeaders.AUTHORIZATION);
                h.remove(HttpHeaders.COOKIE);
            }).build();

        ServerWebExchange cleanedExchange =
            exchange.mutate().request(clean).build();

        Route route = exchange.getAttribute(GATEWAY_ROUTE_ATTR);
        if (route == null) {
            return reject(exchange, HttpStatus.NOT_FOUND,
                "route_not_found");
        }
        if ("public-health".equals(route.getId())) {
            return chain.filter(cleanedExchange);
        }
        if (!"payment-hmac".equals(route.getId())) {
            return reject(exchange, HttpStatus.FORBIDDEN,
                "route_not_authorized");
        }

        SignedFields fields;
        try {
            fields = validateFields(clean);
        } catch (GatewayAuthFailure bad) {
            return reject(exchange, bad.status, bad.publicCode);
        }

        if (clean.getHeaders().getContentLength() > MAX_BODY) {
            return reject(exchange, HttpStatus.PAYLOAD_TOO_LARGE,
                "payload_too_large");
        }

        // PREPARATION PHASE only: buffer -> verify -> issue.
        Mono<AuthResult> prepared =
            DataBufferUtils.join(clean.getBody(), MAX_BODY)
                .map(buffer -> {
                    try {
                        byte[] bytes =
                            new byte[buffer.readableByteCount()];
                        buffer.read(bytes);
                        return bytes;
                    } finally {
                        DataBufferUtils.release(buffer);
                    }
                })
                .defaultIfEmpty(new byte[0])
                .flatMap(body -> {
                    CapturedHmacRequest proof =
                        new CapturedHmacRequest(
                            "POST", fields.authority(),
                            fields.path(), fields.query(),
                            fields.contentType(),
                            fields.idempotencyKey(),
                            fields.keyId(), fields.timestamp(),
                            fields.nonce(), fields.signature(), body);

                    return authenticator.authenticate(proof)
                        .flatMap(identity ->
                            issuer.issue(identity, proof)
                                .map(token ->
                                    AuthResult.success(body, token)));
                })
                .switchIfEmpty(Mono.just(AuthResult.failure(
                    HttpStatus.SERVICE_UNAVAILABLE,
                    "verification_unavailable")))
                .onErrorResume(DataBufferLimitException.class,
                    err -> Mono.just(AuthResult.failure(
                        HttpStatus.PAYLOAD_TOO_LARGE,
                        "payload_too_large")))
                .onErrorResume(GatewayAuthFailure.class,
                    err -> Mono.just(AuthResult.failure(
                        err.status, err.publicCode)))
                .onErrorResume(Exception.class,
                    err -> Mono.just(AuthResult.failure(
                        HttpStatus.SERVICE_UNAVAILABLE,
                        "verification_unavailable")));

        return prepared.flatMap(outcome -> {
            if (outcome.status() != null) {
                return reject(exchange,
                    outcome.status(), outcome.publicCode());
            }

            ServerHttpRequest withAssertion =
                clean.mutate().headers(h -> h.set(
                    "X-Gateway-Assertion", outcome.assertion()))
                .build();

            byte[] verifiedBody = outcome.body();
            ServerHttpRequest replayBody =
                new ServerHttpRequestDecorator(withAssertion) {
                    @Override
                    public Flux<DataBuffer> getBody() {
                        // New DataBuffer per subscription.
                        return Flux.defer(() -> Flux.just(
                            exchange.getResponse()
                                .bufferFactory().wrap(
                                    verifiedBody.clone())));
                    }

                    @Override
                    public HttpHeaders getHeaders() {
                        HttpHeaders copy = new HttpHeaders();
                        copy.putAll(super.getHeaders());
                        copy.remove(HttpHeaders.TRANSFER_ENCODING);
                        copy.setContentLength(verifiedBody.length);
                        return copy;
                    }
                };

            // Downstream errors are NOT caught as HMAC failures.
            return chain.filter(
                cleanedExchange.mutate()
                    .request(replayBody).build());
        });
    }

    private static SignedFields validateFields(ServerHttpRequest req) {
        if (req.getMethod() != HttpMethod.POST
                || !TARGET.matcher(
                    req.getURI().getRawPath()).matches()
                || !"orderId=42".equals(
                    req.getURI().getRawQuery())) {
            throw new GatewayAuthFailure(
                HttpStatus.BAD_REQUEST, "malformed_request");
        }

        // Host alone is NOT a trusted source if the edge has not
        // validated TLS/SNI and stripped untrusted Forwarded headers.
        InetSocketAddress host = req.getHeaders().getHost();
        if (host == null
                || !"api.example.test".equalsIgnoreCase(
                    host.getHostString())) {
            throw new GatewayAuthFailure(
                HttpStatus.BAD_REQUEST, "malformed_request");
        }
        int port = host.getPort();
        if (port != 0 && port != -1 && port != 443) {
            throw new GatewayAuthFailure(
                HttpStatus.BAD_REQUEST, "malformed_request");
        }

        HttpHeaders headers = req.getHeaders();
        String type = one(headers, "Content-Type", false);
        if (!"application/json".equals(type)
                || headers.containsKey("Content-Encoding")) {
            throw new GatewayAuthFailure(
                HttpStatus.BAD_REQUEST, "malformed_request");
        }

        String id = one(headers, "X-Key-Id", true);
        String tag = one(headers, "X-Signature", true);
        String t = one(headers, "X-Timestamp", false);
        String nonce = one(headers, "X-Nonce", false);
        String idem = one(headers, "Idempotency-Key", false);

        if (t == null || nonce == null || idem == null
                || !id.matches("[A-Za-z0-9._-]{1,64}")
                || !tag.matches("v1=[A-Za-z0-9_-]{43}")
                || !t.matches("[1-9][0-9]{9,10}")
                || !nonce.matches("[0-9a-f]{32}")
                || !idem.matches("[A-Za-z0-9._-]{1,64}")) {
            throw new GatewayAuthFailure(
                HttpStatus.BAD_REQUEST, "malformed_request");
        }

        return new SignedFields(
            "api.example.test",
            req.getURI().getRawPath(),
            req.getURI().getRawQuery(),
            type, idem, id, t, nonce, tag);
    }

    private static String one(
            HttpHeaders headers, String name, boolean credential) {
        List<String> values = headers.get(name);
        if (values == null || values.isEmpty()) {
            if (credential) {
                throw new GatewayAuthFailure(
                    HttpStatus.UNAUTHORIZED, "unauthenticated");
            }
            return null;
        }
        if (values.size() != 1) {
            throw new GatewayAuthFailure(
                HttpStatus.BAD_REQUEST, "malformed_request");
        }
        String value = values.get(0);
        if (value == null || value.isEmpty()
                || value.length() > 1024
                || !value.equals(value.strip())) {
            throw new GatewayAuthFailure(
                HttpStatus.BAD_REQUEST, "malformed_request");
        }
        for (int i = 0; i < value.length(); i++) {
            char c = value.charAt(i);
            if (c < 0x20 || c > 0x7e) {
                throw new GatewayAuthFailure(
                    HttpStatus.BAD_REQUEST, "malformed_request");
            }
        }
        return value;
    }

    private static Mono<Void> reject(
            ServerWebExchange exchange,
            HttpStatus status, String safeCode) {
        var response = exchange.getResponse();
        response.setStatusCode(status);
        response.getHeaders().setContentType(
            MediaType.APPLICATION_JSON);
        response.getHeaders().setCacheControl("no-store");

        byte[] json =
            ("{\"error\":\"" + safeCode + "\"}")
                .getBytes(StandardCharsets.UTF_8);
        return response.writeWith(Mono.just(
            response.bufferFactory().wrap(json)));
    }

    private record SignedFields(
        String authority, String path, String query,
        String contentType, String idempotencyKey,
        String keyId, String timestamp, String nonce,
        String signature) {}

    private record AuthResult(
        byte[] body, String assertion,
        HttpStatus status, String publicCode) {
        static AuthResult success(byte[] body, String assertion) {
            return new AuthResult(
                body.clone(), assertion, null, null);
        }
        static AuthResult failure(
                HttpStatus status, String code) {
            return new AuthResult(null, null, status, code);
        }
        @Override public byte[] body() {
            return body == null ? null : body.clone();
        }
    }
}

final class GatewayAuthFailure extends RuntimeException {
    final HttpStatus status;
    final String publicCode;

    GatewayAuthFailure(HttpStatus status, String code) {
        this.status = status;
        this.publicCode = code;
    }
}
```

### 14.4. Why Split **Preparation** and **Downstream Forwarding**?

The `prepared` phase covers body buffering, HMAC+nonce verification, and assertion issuance. It **catches authentication failures** before forwarding the request. `chain.filter(...)` is invoked only when `AuthResult` succeeds and is **not** wrapped by the verifier's `onErrorResume(Throwable)`; otherwise, a backend error after committing the response could be rewritten into a 503 "verification unavailable."

### 14.5. Body Buffering in WebFlux Is Not Free

- `DataBufferUtils.join(body, MAX_BODY)` performs bounded aggregation and errors when the body exceeds the cap. `DataBufferUtils.release` in `finally` returns pooled buffers after copying.
- `ServerHttpRequestDecorator.getBody()` returns a **fresh DataBuffer per subscription**, avoiding reuse of a released reference-counted buffer.
- Post-replay `Content-Length` is updated to the actual byte count while removing `Transfer-Encoding` to avoid conflicts. Test with Netty, HTTP/1.1↔HTTP/2, and real gateway routing filters.
- 64 KiB × 5,000 concurrent requests already requires ~**320 MiB** of raw bytes, excluding copies, pooled buffers, and overhead. Enforce rate limits, concurrency caps, timeouts, and backpressure.
- Never apply this code verbatim to multi-gigabyte uploads, streaming bodies, gRPC, or WebSockets; design incremental verification, spooling, and side-effect admission accordingly.

### 14.6. Three Constraints Not Solved by the Filter Class Alone

1. `getOrder()=-10000` is illustrative only. **Inspect the actual ordered gateway filters** so HMAC sees the external target/body before rewrites. `GlobalFilter` does not automatically protect unmatched requests.
2. `GatewayAuthenticator` and `GatewayAssertionIssuer` lack production implementations here. Key registries, revocation, shared nonce stores, signed audience-bound assertions, and auditing are required—never write a stub that always returns a principal.
3. The backend must still verify `X-Gateway-Assertion` and trust the gateway workload rather than accepting raw headers directly. Route and backend network exposure must block bypasses.

---

## 15. Spring MVC Backend Verifying Gateway Identity Assertions

When the gateway is the sole external HMAC verifier, the backend **must not read `X-Key-Id` to mint a principal**, nor trust an `X-Gateway-Assertion` without verifying it. The backend requires its own **internal authentication scheme**, such as a signed JWT from the gateway issuer over an authenticated mTLS connection.

### 15.1. Trust Contract

Suppose the gateway issuer is `https://gateway-issuer.internal.example.test`. Assertion:

```json
{
  "iss": "https://gateway-issuer.internal.example.test",
  "aud": ["payments-backend"],
  "sub": "service-merchant-a",
  "credential_id": "cred-A2",
  "tenant_id": "merchant-a",
  "auth_method": "HMAC-SHA256/GATEWAY-HMAC-V1",
  "iat": 1767225601,
  "exp": 1767225631,
  "jti": "assertion-unique-123",
  "method": "POST",
  "original_target": "/v1/tenants/merchant-a/payments?orderId=42",
  "body_sha256": "<SHA256_HEX_OF_RAW_REQUEST_BODY>"
}
```

These are **unsigned sample claims**. The backend must:

1. Verify the JWT cryptographic signature with trusted issuer keys, **pin allowed JWS algorithms**, and support issuer key rotation.
2. Check `iss`, `aud`, `exp`, and `nbf/iat` with bounded clock skew and short lifetimes.
3. Verify the peer workload is an authorized gateway (mTLS/network identity); never accept assertions from Internet callers via direct backend paths.
4. Verify `method`, signed original target, and body digest **match the operation executed by the backend**, especially after route rewrites.
5. Check `jti`/replay or sender binding when required by the risk model; never allow assertions to be reused across different requests.
6. Extract principal/tenant from the **verified JWT**, never from raw `X-Verified-Principal` or client-supplied `X-Tenant-Id`.
7. Enforce authorization by **action, current grants, tenant, and resource owner**; a gateway-signed JWT never waives ownership checks.
8. Fail closed when tokens are invalid, issuer keys are unavailable, or trust boundaries cannot be verified.

### 15.2. Illustrative Spring Security Resource Server Configuration

When using JWTs as identity assertions, a Servlet-stack backend can declare a dedicated `SecurityFilterChain` extracting the bearer token from the **internal header** `X-Gateway-Assertion`. This is one approach; production still requires mTLS/source restrictions and request binding.

```java
package com.example.payments;

import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.security.oauth2.core.DelegatingOAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2TokenValidatorResult;
import org.springframework.security.oauth2.jose.jws.SignatureAlgorithm;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.oauth2.jwt.JwtValidators;
import org.springframework.security.oauth2.jwt.NimbusJwtDecoder;
import org.springframework.security.oauth2.server.resource.web
    .HeaderBearerTokenResolver;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class GatewayAssertionSecurityConfig {
    private static final String ISSUER =
        "https://gateway-issuer.internal.example.test";
    private static final String JWKS =
        "https://gateway-issuer.internal.example.test/jwks";

    @Bean
    JwtDecoder internalGatewayJwtDecoder() {
        NimbusJwtDecoder decoder =
            NimbusJwtDecoder.withJwkSetUri(JWKS)
                .jwsAlgorithm(SignatureAlgorithm.RS256)
                .build();

        OAuth2TokenValidator<Jwt> audience = jwt -> {
            if (jwt.getAudience().contains("payments-backend")) {
                return OAuth2TokenValidatorResult.success();
            }
            return OAuth2TokenValidatorResult.failure(
                new OAuth2Error(
                    "invalid_token", "Wrong audience", null));
        };

        decoder.setJwtValidator(
            new DelegatingOAuth2TokenValidator<>(
                JwtValidators.createDefaultWithIssuer(ISSUER),
                audience));
        return decoder;
    }

    @Bean
    @Order(1)
    SecurityFilterChain gatewayAssertedApis(
            HttpSecurity http) throws Exception {
        http
            .securityMatcher("/internal/payments/**")
            .csrf(csrf -> csrf.disable())
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .oauth2ResourceServer(oauth -> oauth
                .bearerTokenResolver(
                    new HeaderBearerTokenResolver(
                        "X-Gateway-Assertion"))
                .jwt(Customizer.withDefaults()))
            .authorizeHttpRequests(auth -> auth
                .anyRequest().authenticated());
        return http.build();
    }

    @Bean
    @Order(99)
    SecurityFilterChain denyUnknownRoutes(HttpSecurity http)
            throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .anyRequest().denyAll())
            .build();
    }
}
```

**To compile this snippet:** the project requires Spring Boot/Spring Security Web MVC and OAuth2 Resource Server + JOSE dependencies from a matching BOM, plus appropriate trust stores. This sample is **not production-complete**: it validates JWT signature/issuer/audience/time via resource-server config, yet **does not check** peer mTLS, `jti` replay, signed method/original-target/body binding, or business grants. Implement and test those checks separately before permitting side effects. Never hard-code private issuer signing keys, never configure `JwtDecoder` with `alg=none`, and never skip validation just because traffic is "internal."

### 15.3. Receiving Verified JWT Claims in a Controller

After Resource Server authentication, the verified `Jwt` can be injected from the security context:

```java
@PostMapping("/internal/payments/create")
public ResponseEntity<?> create(
        @AuthenticationPrincipal Jwt jwt,
        @RequestBody byte[] rawBody) {

    String principal = jwt.getSubject();
    String tenant = jwt.getClaimAsString("tenant_id");

    // Illustrative only: before business, validate:
    // - authenticated gateway peer identity;
    // - method / original-target / body digest binding;
    // - current principal grants, tenant and resource owner;
    // - idempotency reservation / payment transaction.
    throw new UnsupportedOperationException(
        "Implement trusted assertion binding + business policy");
}
```

**Do not ship this controller sketch to production as a payment handler.** It underscores that JWT `sub/tenant` are only **verified claims**, while authorization and resource ownership remain separate steps. For byte-level binding, an adapter must hash **the exact raw body bytes read by business logic** and match `body_sha256`; if the gateway rewrites the body, resolve the mismatch rather than dropping the check.

### 15.4. What If the Backend Is WebFlux Instead of Spring MVC?

Use `SecurityWebFilterChain`, Reactive Resource Server, and principals in the Reactor Context—never Servlet `SecurityFilterChain` in a Netty WebFlux app. The trust invariants for issuer, audience, request binding, tenant, and resource stay identical.

## 16. Multi-Layer Testing Strategy: A Single 200 Response Is Not Enough

### 16.1. Golden Vectors Decoupling Client Signer From Gateway Verifier

A test like:

```text
tag = gatewayVerifier.sign(request)
assert gatewayVerifier.verify(request, tag)
```

can pass even when both signer and verifier share the same canonicalization bug. Build an independent fixture containing:

```yaml
contract: GATEWAY-HMAC-V1
method: POST
authority: api.example.test
rawPath: /v1/tenants/merchant-a/payments
rawQuery: orderId=42
contentType: application/json
idempotencyKey: payment-order-42
keyId: merchant-a-k2
timestamp: "1767225600"
nonce: 87a3d56ea72d40af89f5b68cb3e831d4
bodyUtf8: '{"amount":100000,"currency":"VND"}'
testKeyHex: '<PUBLIC_TEST_KEY_ONLY>'
expectedBodySha256Hex: '<TO_BE_CALCULATED_INDEPENDENTLY>'
expectedCanonicalUtf8Hex: '<TO_BE_CALCULATED_INDEPENDENTLY>'
expectedStringToSignUtf8Hex: '<TO_BE_CALCULATED_INDEPENDENTLY>'
expectedFullHmacHex: '<TO_BE_CALCULATED_INDEPENDENTLY>'
expectedWireSignature: '<TO_BE_CALCULATED_INDEPENDENTLY>'
```

This is a **golden fixture template**, not a populated test vector. When publishing an SDK, compute expected byte arrays using an independent implementation (Java + Go/Python/etc.) and store them—never treat `<...>` placeholders as verified outcomes.

### 16.2. Four Testing Layers

| Layer | What it tests | What it does NOT prove |
| --- | --- | --- |
| **Core Java** | Canonical bytes, HmacSHA256, key state, nonce TTL, tenant policy. | HTTP parser/proxy routing and network concurrency. |
| **Gateway WebFlux** | Global/route filter ordering, bounded body join/replay, header sanitization, error handling, assertion issuance. | Real TLS/HTTP2/Envoy/NGINX behavior when using mocked exchanges. |
| **Staging end-to-end** | Client → TLS proxy/WAF → gateway → backend; raw original target, path/Host rewrites, HTTP version shifts. | Multi-region failover if tested against a single node. |
| **Chaos/multi-region** | Concurrent replay claims, store partitions/timeouts, revocation propagation, stale regional caches, upstream retries. | Complete operational security if real policies aren't measured. |

### 16.3. Tests That Expose Route Bypasses

- Payment route with trailing slash and encoded slash/percent-encoding.
- Alternate hostname pointing to the same payment backend.
- `HEAD`/`OPTIONS`/`GET` requests on the same path.
- Route rewrite before HMAC filter vs. after HMAC filter.
- A second route accidentally forwarding to `payment-backend` without passing `payment-hmac`.
- Direct Internet or internal backend bypass via secondary service, NodePort, or load balancer.
- Caller sending a syntactically valid `X-Gateway-Assertion` **not signed by the gateway**.
- Caller sending Bearer/Cookie credentials to probe fallback auth mechanisms on an HMAC-only backend.
- A signed request whose nonce was claimed in region A concurrently replayed to region B.
- Issuer assertion meant for `payments-backend` replayed to `admin-backend` (audience mismatch).
- Gateway exception after claiming nonce but before forwarding; legitimate retry uses a fresh nonce and same `Idempotency-Key`.

### 16.4. Body Consistency Tests

Hash raw bytes at the **point the signer freezes them** and at the **point the gateway verifies** using public fixtures. Then confirm on the backend that the handler receives the exact assertion-bound body. Test:

- UTF-8 Unicode (no out-of-contract normalization).
- Whitespace, line endings, duplicate JSON keys.
- JSON field ordering and numbers.
- Empty body, zero content-length, chunked vs. content-length.
- Gzip/content-encoding rejected or explicitly handled.
- Exact 64 KiB and 64 KiB + 1.
- Request body publisher subscribed once vs. multiple times.
- `DataBuffer` release after both successful and failed verifications.
- Slow clients/timeouts, partial bodies, mid-stream connection resets.
- HTTP/1.1 and HTTP/2 gateway/decorator behavior.

## 17. Common Incidents: Symptoms, Causes, and Fixes

| Symptom | Likely cause | Verification / remediation |
| --- | --- | --- |
| 401s spike right after a gateway release. | Rewrote authority, path/query, or body after signing. | Compare golden canonical bytes pre/post proxy; roll back code/config rather than loosening signatures. |
| 401 on HTTP/2 only. | `:authority`/`:path` mapping differs from HTTP/1.1, or duplicate header handling. | Test both protocols against identical fixtures. |
| 401 in one region only. | Stale credential cache, clock skew, or key rotation not rolled out. | Compare registry epoch, UTC clocks, and `secretRef`. |
| HMAC passes yet backend returns 401. | Missing/invalid internal assertion, audience/issuer mismatch, or mTLS peer failure. | Separate gateway authn metrics from backend resource-server metrics. |
| Backend receives attacker-supplied principal. | Gateway failed to strip incoming trusted headers or backend directly exposed. | Strip headers, enforce mTLS/network isolation, verify issuer, run negative tests. |
| Backend receives empty body. | Gateway filter consumed reactive body without replaying properly. | Test `DataBufferUtils.join` + decorated body publisher. |
| OOM/latency spikes on body uploads. | Unbounded buffering/concurrency, or blocking Vault/Redis calls on event loop. | Cap bytes/concurrency, rate-limit, use async clients and backpressure. |
| First request rejected as replay. | Gateway/backend double-claim or filter registered twice. | Trace single authoritative nonce claim point. |
| Replays succeed across two gateways. | Per-instance map or eventual replication lacking atomicity. | Shared atomic store and cross-node concurrency tests. |
| Revoked credential still accepted. | Stale cache, region partition, or backup restore. | Revision/fencing/deny propagation, fail closed. |
| Retried POST creates duplicate payment. | Idempotency key varies by keyId, non-durable record, or PSP timeout ambiguity. | Stable principal+tenant scope, unique reservation store, reconciliation. |
| 503 when Redis/Vault is down. | Cannot verify safely. | Expected fail-closed behavior; restore dependencies rather than bypassing. |
| 403 despite valid HMAC. | Principal lacks tenant/resource permission. | Check business authorization logs; never tell callers to adjust signatures to escalate privileges. |
| CORS `OPTIONS` preflight blocked. | Route/filter authn does not distinguish preflight. | Set CORS policy at the right boundary while keeping HMAC mandatory for POST. |
| Gateway issues assertion yet backend body digest mismatches. | Post-verification body rewrite or flawed binding design. | Preserve raw body or design a verified representation contract. |
| `X-Gateway-Assertion` reused on another route. | Missing audience/method/path binding and `jti` policy. | Short-lived audience-bound assertions with request binding/replay controls. |

### 17.1. Ordered Incident Troubleshooting Workflow

1. **Isolate the trust boundary**: did HMAC fail at the gateway or did assertion/authorization fail at the backend?
2. Compare request targets and signed byte arrays across client and gateway using **public fixtures**, never logging production payment bodies or secrets.
3. Inspect original `Host`/`:authority`, TLS/SNI, `Forwarded` provenance, proxy stripping, and rewrite rules.
4. Inspect duplicate security headers, query ambiguity, and content encoding.
5. Inspect key ID mappings, state, secret manager ACLs, rotation overlap, and revocation epoch.
6. Inspect signed timestamps, clock skew, nonce TTL, and replay store availability/consistency.
7. Inspect filter ordering, route coverage, bypass paths, and direct backend exposure.
8. Inspect assertion issuer keys, audience, expiry, body binding, and backend JWT validation.
9. Inspect business resource authorization and idempotency—never conflate with gateway HMAC.
10. Remediate layer by layer, canary positive/negative tests, document incident timeline, and avoid fail-open workarounds.

---

## 18. API Gateway HMAC Test Matrix: 90 Scenarios

This matrix verifies more than HTTP status codes. Measure whether the request was **forwarded to the backend**, whether the backend received a **trusted authenticated principal**, whether the replay store claimed properly, and whether **zero business side effects** occurred upon failure.

| # | Scenario | Expected outcome |
| --- | --- | --- |
| 1 | POST to `payment-hmac` route, valid HMAC, fresh nonce. | Gateway verifies, claims nonce once, backend receives valid assertion. |
| 2 | POST missing `X-Key-Id`. | 401; not forwarded. |
| 3 | POST missing `X-Signature`. | 401; not forwarded. |
| 4 | `X-Signature` wrong prefix/version. | Reject grammar; never try schemes outside allowlist. |
| 5 | `X-Signature` length != 43 Base64URL chars after `v1=`. | Reject; never accept truncated tags. |
| 6 | `X-Signature` uses Base64 `+`/`/` or padding `=`. | Reject noncanonical encoding per contract. |
| 7 | 32-byte tag differs by one byte despite valid grammar. | Constant-time raw tag comparison rejects. |
| 8 | Caller swaps `X-Key-Id` after signing while keeping tag. | Reject HMAC/credential mapping. |
| 9 | Caller signs with K_A while declaring K_B's keyId. | Reject; never fall back to K_A. |
| 10 | Unknown key ID with valid format. | Generic authn rejection; never construct Vault path from it. |
| 11 | Unknown key ID containing `../`, slashes, Unicode/control chars. | Reject on strict grammar prior to lookup. |
| 12 | HTTP method changed `POST→PUT` after signing. | Reject/route deny; signature not reusable. |
| 13 | External authority changed `api.example.test→admin.example.test`. | Reject authority binding. |
| 14 | Internal proxy swaps Host while gateway verifies at external boundary. | External authority verified accurately; backend assertion still binds target. |
| 15 | Gateway alters external Host **before** verification outside contract. | HMAC mismatch / explicit policy rejection. |
| 16 | Client injects forged `X-Forwarded-Host`. | Strip/ignore untrusted forwarded metadata. |
| 17 | Proxy trusts raw `Forwarded` from Internet. | Security negative test exposes bypass; fix ingress trust policy. |
| 18 | Route path changed `/tenants/A→/tenants/B` after signing. | Reject HMAC or verify at original target boundary. |
| 19 | Trailing slash `/payments/`. | Must not create an alternate route bypassing HMAC. |
| 20 | Percent-encoded slash/`..` in path. | Reject ambiguity or canonicalize consistently per contract. |
| 21 | Encoded Unicode/homoglyph tenant slug. | Strict ASCII slug rejects; no tenant confusion. |
| 22 | Query `orderId=42→orderId=43`. | Signature mismatches if modified after signing. |
| 23 | Duplicate query `orderId=42&orderId=43`. | Reject ambiguity; never pick first/last differently. |
| 24 | Reordered/percent-encoded query outside contract. | Mismatch or policy-defined canonicalization. |
| 25 | Header name `X-Key-Id` → `x-key-id`, single occurrence. | Case-insensitive HTTP name; semantics preserved. |
| 26 | Two `X-Key-Id` occurrences with differing casing. | Reject at ingress before coalescing. |
| 27 | Two `X-Signature` occurrences. | Reject; never pick an arbitrary signature. |
| 28 | Two `X-Timestamp`/`X-Nonce` occurrences. | Reject duplicate security fields. |
| 29 | Two `Idempotency-Key`/`Content-Type` occurrences. | Reject per 1-value contract. |
| 30 | Header value contains CRLF/control/out-of-grammar OWS. | Reject; prevent header injection. |
| 31 | `Content-Type` added/modified by framework after signing. | Reject/mismatch signed header. |
| 32 | `Content-Encoding: gzip` when contract permits plain JSON only. | Reject before verify/forward. |
| 33 | JSON whitespace/field order altered after signing. | Raw-body hash mismatch. |
| 34 | Amount/recipient altered in JSON while keeping tag. | HMAC mismatch; zero business execution. |
| 35 | UTF-8 Unicode text normalized differently before verifier. | Reject/mismatch; never silently canonicalize body. |
| 36 | 0-byte body (if route semantics permit). | Matches empty-body SHA-256; schema/business policy checks next. |
| 37 | Body exactly 64 KiB. | Buffered within limit; HMAC/schema checks still apply. |
| 38 | Body 64 KiB+1 with Content-Length. | 413; never read/forward past limit. |
| 39 | Oversized body with missing/wrong Content-Length. | `DataBufferUtils.join(max)` blocks, returns 413. |
| 40 | Chunked transfer decoding / HTTP/2 DATA frames. | Sign exact message body representation, not transfer framing. |
| 41 | Gateway verifier consumes body and downstream receives empty. | Regression test fails; decorator must replay signed bytes. |
| 42 | Released `DataBuffer` replayed across multiple subscriptions. | Test catches buffer lifecycle bug; allocate fresh buffer per subscription. |
| 43 | 5,000 concurrent requests buffering bodies. | Enforce memory/concurrency quotas; no OOM. |
| 44 | Slow client stalls body stream / drips bytes. | Request timeouts, backpressure, and rate limits trigger. |
| 45 | Client disconnects mid-body buffering. | No assertion issued; resources released. |
| 46 | `PREPARED` credential with mathematically valid HMAC. | Cannot authenticate production traffic. |
| 47 | `ACTIVE` credential, right secret and HMAC. | Authenticates if freshness/replay pass. |
| 48 | `VERIFY_ONLY` before deadline. | Verifies in-flight overlap traffic. |
| 49 | `VERIFY_ONLY` past deadline. | Reject even if tag matches. |
| 50 | `REVOKED` while Vault cache still holds secret bytes. | Reject authn; possession of secret never grants access. |
| 51 | K1 compromised; rotation controller attempts rollback to K1. | Reject rollback; roll forward to K3 or fail closed. |
| 52 | Rotate k1→k2 sharing principal and tenant. | Stable identity/grants preserved; idem scope does not reset. |
| 53 | Duplicate Key ID across two tenants. | Global-unique constraint blocks; no ambiguous lookup. |
| 54 | Gateway secret manager/Vault unavailable. | 503/fail closed; no default key. |
| 55 | Registry returns malformed/wrong-length secret material. | Reject/unavailable; never scan old Vault KV versions. |
| 56 | Region A knows k1 REVOKED while region B caches ACTIVE. | Test exposes stale acceptance; apply fencing/deny policy. |
| 57 | Signed timestamp in milliseconds instead of seconds. | Reject grammar/freshness. |
| 58 | Timestamp `T-301s` relative to server now `T`. | Reject stale. |
| 59 | Timestamp `T-300s`. | Freshness boundary accepted if HMAC/nonce valid. |
| 60 | Timestamp `T+300s`. | Future-skew boundary accepted if HMAC/nonce valid. |
| 61 | Timestamp `T+301s`. | Reject future timestamp. |
| 62 | Timestamp altered after signing. | HMAC mismatch. |
| 63 | Nonce altered after signing. | HMAC mismatch. |
| 64 | Exact signed attempt nonce repeated. | Atomic replay store rejects before forwarding. |
| 65 | Identical nonce string across two independent credential IDs. | No false replay when namespaced per credential. |
| 66 | Two gateways claim same credential+nonce concurrently. | Exactly one accepted via shared atomic store. |
| 67 | Two regions only eventually replicate nonce claims. | Test exposes double accept; fix consistency/routing. |
| 68 | Nonce TTL computed as `now+P` when request arrives early. | Replay window reopens; test fails—fix to `T+P+margin`. |
| 69 | Replay store timeout/partition. | 503/fail closed; never forward. |
| 70 | Gateway claims nonce then crashes before forwarding. | Exact retry attempt rejected; retry with fresh nonce+same idem key succeeds. |
| 71 | Both gateway and backend claim the same nonce. | Detect false replay; pick one authoritative claim point. |
| 72 | Internet caller sends `X-Verified-Principal=admin`. | Gateway strips; backend ignores caller input. |
| 73 | Internet caller sends forged `X-Gateway-Assertion`. | Gateway strips; backend rejects unsigned/invalid token. |
| 74 | Caller sends `Authorization: Bearer ...` to bypass HMAC-only route. | Never fall back to another auth scheme; strip/deny. |
| 75 | Gateway mints valid signed assertion for payment backend. | Backend verifies crypto/iss/aud/expiry/peer/binding. |
| 76 | Assertion signed with `alg=none` or disallowed algorithm. | Backend rejects. |
| 77 | JWT issuer valid yet `audience=admin-backend`. | Payments backend rejects. |
| 78 | Expired JWT or invalid future/`iat` policy. | Backend rejects. |
| 79 | JWT with `method=POST` reused on GET/DELETE. | Request binding check rejects. |
| 80 | JWT bound to body hash A, downstream body is B. | Backend rejects; zero side effects. |
| 81 | Gateway assertion replayed directly to backend port from Internet. | mTLS/network policy and token validation reject. |
| 82 | Gateway issuer key rotates while backend JWKS cache is stale. | Bounded key overlap, valid issuer key refresh / fail closed. |
| 83 | K_A validly signs request targeting tenant B. | HMAC passes yet tenant/resource authorization denies. |
| 84 | Principal lacks `payments:create`. | 403/404 policy; no payment created. |
| 85 | Business order belongs to a different tenant than route tenant. | Backend DB ownership check denies. |
| 86 | Payment retried with k2, fresh nonce, same Idempotency-Key. | Prior result returned; no duplicate payment. |
| 87 | Retried with same Idempotency-Key yet different amount. | Fingerprint conflict; 409 per contract. |
| 88 | Payment route added under alternate host/path without HMAC. | Route coverage test fails; never forward publicly. |
| 89 | Public health route accidentally matches admin/payment URL. | Test fails; fix exact matcher and deny fallback. |
| 90 | Upgrade Spring Cloud Gateway / HTTP client / Netty / proxy version. | Full signing, filter ordering, body, assertion, replay, and authz regression tests pass. |

### 18.1. Assert **Zero Forwarding**, Not Just Status Codes

In negative tests, instrument a fake backend counter or correlation-ID tracker. Expected results:

```text
bad HMAC         -> forwarded_to_payment_backend = 0
stale timestamp  -> forwarded_to_payment_backend = 0
replay           -> forwarded_to_payment_backend = 0
revoked key      -> forwarded_to_payment_backend = 0
nonce store down -> forwarded_to_payment_backend = 0
valid HMAC       -> forwarded_to_payment_backend = 1
valid HMAC but unauthorized tenant
                 -> authenticated at gateway,
                    authorization rejects at backend,
                    business_effects = 0
```

Also assert that zero `X-Gateway-Assertion` headers are emitted on HMAC-invalid requests, and that every forwarded request uses an assertion signer **independent of client HMAC keys**.

### 18.2. Comparing "HMAC Correctly Signed" vs. "Authorized"

An especially critical regression test:

```text
keyId = merchant-a-k2
K     = K_A2 (owned by merchant A)
path  = /v1/tenants/merchant-b/payments
tag   = HMAC(K_A2, signed request for tenant B)

HMAC verification: PASS (proves A's key signed those bytes)
Tenant authorization: DENY (A has no rights to B)
Business effects: ZERO
```

If a test asserts only "HMAC passes" and the controller creates a payment for tenant B, the system has a cross-tenant authorization bug, not a cryptography bug.

## 19. Gateway HMAC Implementation Checklist

### Ingress, Routing, and Canonicalization

- [ ] Defined exact external signing target (scheme/authority/path/query) and trust boundary.
- [ ] TLS, `Host`/`:authority`/SNI policies at ingress; never trust raw Internet `Forwarded` headers.
- [ ] Route coverage: no alternate path, host, or default route to protected backends bypasses HMAC.
- [ ] HMAC filter executes before URL/body rewrites affecting signing inputs, or verifies at another boundary with proof of the original target.
- [ ] Strict single-value security headers; reject duplicate occurrences before coalescing.
- [ ] Contract specifies LF newlines, UTF-8, query canonicalization, header names/values, and body representation.
- [ ] HMAC body digest covers exact bytes; controllers/backends never reinterpret payloads differently post-verification.
- [ ] Bounded request body, concurrency, connection timeouts, rate limits, and backpressure.
- [ ] CORS preflight, health, and management endpoints strictly allowlisted; payment POSTs never exposed outside policy.

### Credentials, Freshness, and Anti-Replay

- [ ] Global-unique Key ID lookup → trusted immutable credential identity/principal/tenant/status/secretRef.
- [ ] Shared secrets never derived from raw headers/paths; secret manager uses workload identity and least privilege.
- [ ] Full 32-byte raw HmacSHA256 tag, strict unpadded Base64URL + version prefix.
- [ ] Raw tag bytes compared via `MessageDigest.isEqual`; computed tags never logged.
- [ ] Timestamp, nonce, and keyId are signed; epoch seconds and clock skew policy enforced.
- [ ] Replay nonce claimed after HMAC/freshness, atomically across **all serving gateways**.
- [ ] Nonce TTL ≥ `signedTimestamp + pastWindow + margin`, never reset by key rotation.
- [ ] `PREPARED`/`REVOKED` rejected; `VERIFY_ONLY` has a deadline; emergency revocations propagate/fence.
- [ ] Key rotation K1/K2 uses separate credential/key IDs; never brute-force all secrets on tag mismatch.
- [ ] Registry/nonce-store/issuer failures **fail closed** without forwarding.

### Internal Assertions and Business Logic

- [ ] Gateway strips client-supplied `X-Gateway-Assertion`, `X-Verified-*`, and disallowed auth schemes.
- [ ] Gateway mints signed assertions with a **separate issuer key**, binding audience/issuer/expiry/method/target/body.
- [ ] Backend verifies JWT signature/alg/iss/aud/exp/request binding and checks authenticated gateway peer/mTLS.
- [ ] Backend exposes no direct public ingress bypassing assertions; enforce network policies and test bypass routes.
- [ ] Backend never re-claims the external attempt's nonce.
- [ ] Backend checks action permissions, tenant membership, business resource ownership, and DB predicates.
- [ ] Idempotency scope keys on authenticated principal/tenant/operation, never using keyId as identity.
- [ ] Retries after timeout carry fresh timestamp/nonce/signature with stable `Idempotency-Key`.
- [ ] Business idempotency is durable with unique reservations, outbox, and PSP reconciliation.

### QA, Operations, and Incident Response

- [ ] Independent-implementation golden vectors for method/authority/URI/header/body, SHA-256, and HMAC.
- [ ] Unit tests for verifier, WebFlux gateway tests, staging HTTPS/HTTP2 tests, and multi-region chaos tests.
- [ ] Tests for `DataBuffer` release, body replay, 64 KiB boundary, and slow-client controls.
- [ ] Tests verifying invalid/REVOKED/stale/replayed requests send **0 requests** to business logic.
- [ ] Separate monitoring for HMAC-authn, assertion-authn, business authz, idempotency, and store health.
- [ ] Audit principal/credential/revision/route without logging secrets, full signatures, or sensitive bodies.
- [ ] Runbooks for gateway code/config rollback and emergency key revocation/roll-forward with approvals.
- [ ] Security regressions run on every gateway, filter-order, path-rewrite, or Spring Cloud version change.

---

## 20. Hands-On Exercises

### Exercise A — Choosing Verification Point and Trust Boundaries

A SaaS runs two backends, `payments` and `reports`, behind a gateway. The gateway terminates TLS, rewrites `/v1/payments` to `/internal/payments`, and replaces external `Host`.

**Task:** Draw two diagrams: A (gateway verifies) and B (backend verifies). Identify who holds HMAC secrets, who computes canonical bytes, who claims nonces, who issues/verifies internal identity, and where resource authorization runs.

**Acceptance criteria:** exactly **one authoritative nonce claim**, zero path bypasses, no dropping method/target/body from signing just because of rewrites, and backend never trusts raw `X-Verified-*`.

### Exercise B — Canonical Request Across HTTP/1.1 and HTTP/2

Create a client sending:

```http
POST /v1/tenants/merchant-a/payments?orderId=42
Host: api.example.test
Content-Type: application/json
X-Key-Id: merchant-a-k2
X-Timestamp: 1767225600
X-Nonce: 87a3d56ea72d40af89f5b68cb3e831d4
Idempotency-Key: payment-order-42
```

Compute raw-body SHA-256, LF-joined canonical bytes, and HMAC-SHA256 using the K2 fixture; cross-check the Java signer against an independent implementation over both HTTP/1.1 and HTTP/2.

**Acceptance criteria:** altering signed host/path/query/header/body breaks the tag; case-insensitive header **names** cause no false mismatches; duplicate security fields are rejected.

### Exercise C — Anti-Replay Across Two Gateway Instances

Design a shared atomic replay store using Redis or SQL. Send the exact same signed attempt to instances A and B **concurrently**. With `P=F=300s`, and the earliest request arriving at `N=T-300s`, compute the exact expiry.

**Acceptance criteria:** one claim succeeds, one is rejected as replay; TTL lasts through `T+300s+margin`; Redis/SQL outages fail closed without local per-pod fallback.

### Exercise D — Valid HMAC Yet Unauthorized Tenant

Merchant A holds K_A and signs a request targeting `/v1/tenants/merchant-b/payments`. The gateway verifies HMAC and issues an identity assertion for principal A.

**Task:** Backend checks `payments:create`, tenant grants, and order ownership. Write positive and negative tests where A does and does not hold a grant for B.

**Acceptance criteria:** passing HMAC **never** grants permission; unauthorized requests cause zero DB/PSP side effects.

### Exercise E — WebFlux Raw-Body Replay

Write a `GlobalFilter` calling `DataBufferUtils.join(body, 64*1024)`, hashing exact bytes, releasing pooled buffers, and using `ServerHttpRequestDecorator` so the backend reads the identical body. Test JSON with Unicode/whitespace, 64 KiB and 64 KiB+1, slow body publishers, and multiple subscriptions.

**Acceptance criteria:** zero memory leaks, no unbounded OOM, zero forwarding prior to authn; downstream body bytes match signed bytes; never block the Netty event loop with DB calls.

### Exercise F — Internal JWT Assertion Protecting the Backend

Build an assertion signer with an issuer key independent of external HMAC client keys; issue JWTs carrying `iss, aud, sub, tenant, iat, exp, jti, method, original_target, body_sha256`. Configure Resource Server and mTLS/peer restrictions on the backend.

**Acceptance criteria:** reject invalid signatures/`alg`, wrong audience, expired tokens, mismatched body/target, spoofed headers, and direct backend bypasses. Never use external K_A to sign internal JWTs.

### Exercise G — Key Rotation/Revocation and Incident Runbook

Simulate a K1→K2 cutover with 15-minute `VERIFY_ONLY` overlap on K1, followed by revoking K1 due to suspected compromise while one gateway region still caches K1 as `ACTIVE`.

**Acceptance criteria:** never "roll back" to compromised K1; stale regions are isolated/fenced while healthy K2/K3 continue operating per policy; incident owner and approval roles are clearly defined.

### Exercise H — Retrying Payment After Gateway Timeout

Attempt #1 passes HMAC and claims the nonce, backend commits the payment, and the response is lost. Attempt #2 re-signs with a fresh nonce and timestamp—possibly using a new key post-rotation—while retaining `Idempotency-Key`.

**Acceptance criteria:** replaying attempt #1 is rejected; attempt #2 passes HMAC and returns the prior payment outcome; zero double charges; recovery handles external PSP commit/response ambiguity.

### Exercise I — Route Coverage and Gateway Upgrades

Define routes `payment-hmac`, `public-health`, and an intentionally misconfigured catch-all pointing to the payment backend. Write tests sending encoded paths, alternate authorities, other HTTP methods, CORS preflight, and direct backend bypasses.

**Acceptance criteria:** the catch-all misconfiguration is caught; the payment backend cannot process requests lacking gateway-authenticated assertions; tests fail if filter ordering or route filters change.

## 21. Self-Check Questions

**Q1.** Why can an HMAC computed at the client be valid yet still return 401 behind a gateway?

*Answer:* The gateway may alter `Host`/authority, path/query, signed headers, or body representation. The verifier hashes bytes different from the client's signing input. Pin representations and trust boundaries rather than dropping critical fields from the signature.

**Q2.** Does "gateway verifies HMAC" mean the backend needs no security?

*Answer:* No. The backend must verify assertions from the gateway and transport source, then enforce tenant/action/resource authorization and business idempotency.

**Q3.** Can `X-Verified-Principal` be trusted simply because its name includes "Verified"?

*Answer:* No. Internet callers can inject it themselves. The gateway must strip/overwrite it, and the backend must verify signed assertions or authenticated internal channels.

**Q4.** Is it safer if both gateway and backend claim the nonce?

*Answer:* Not by default. The first step claims the nonce successfully, causing the second step to treat a valid request as a replay. Designate a single authoritative replay claim point.

**Q5.** When the gateway verifies, must the backend hold client secret K_A2?

*Answer:* Not necessarily. The backend trusts a signed internal assertion issued by the gateway with an independent issuer key, while still checking assertion provenance and business permissions.

**Q6.** Why must the assertion issuer key never reuse a client HMAC shared key?

*Answer:* A client possessing K_A2 can sign arbitrary data with it. If the backend trusts K_A2 for gateway assertions, that client can impersonate the gateway. Keep the two trust domains separate.

**Q7.** Is a Key ID a principal?

*Answer:* No. A Key ID is a client-supplied selector; only after HMAC succeeds does a trusted registry resolve credential identity, principal, tenant, status, and `secretRef`.

**Q8.** Why sign `X-Key-Id` inside the canonical request?

*Answer:* It binds the selector to the signature so an attacker cannot swap key IDs while keeping an old tag to force the verifier to test another secret.

**Q9.** Why sign URI/path/query/authority?

*Answer:* To prevent altering the endpoint, tenant/resource, or destination while reusing a tag. Handle proxy rewrites via trust boundaries, never by dropping these fields.

**Q10.** How does a raw body differ from a parsed JSON object?

*Answer:* Byte representation includes whitespace, field ordering, encoding, and numeric formatting. HMAC signs exact contract bytes; identical JSON semantics do not imply identical bytes.

**Q11.** Why must duplicate security headers be rejected before coalescing?

*Answer:* Proxies and backends may pick first vs. last or merge differently, creating parser differentials and signature confusion. Once coalesced, raw occurrences may be unrecoverable.

**Q12.** Can `Forwarded`/`X-Forwarded-Host` serve as a trusted authority source?

*Answer:* Only when received from an authenticated trusted proxy after the gateway has stripped Internet inputs and ensured path provenance. Never trust raw client-sent forwarding headers.

**Q13.** What is the freshness formula for signed timestamp `T`?

*Answer:* Given server time `N`, past window `P`, and future allowance `F`: `N-P ≤ T ≤ N+F`. The timestamp must be covered by the signature.

**Q14.** Until when must a nonce record remain alive?

*Answer:* At least `T+P+margin`, not merely `now+P` when claimed early. It must block replays for the entire lifetime during which the signed timestamp remains acceptable.

**Q15.** If a validly signed request is retried verbatim, should the server accept it?

*Answer:* If the nonce was already claimed, reject as a replay. Legitimate business retries require a fresh timestamp, nonce, and signature while preserving `Idempotency-Key` and business intent.

**Q16.** Do two gateways using local `ConcurrentHashMap` instances prevent cross-node replays?

*Answer:* No. A shared atomic store/consistency model—or routing guaranteeing single-use across the serving path—is required.

**Q17.** Can a `REVOKED` key verify if its HMAC is mathematically valid?

*Answer:* No. Credential state is a mandatory authentication condition; compromised secrets must never be resurrected via stale caches or rollbacks.

**Q18.** Why doesn't a `GlobalFilter` in Spring Cloud Gateway automatically guarantee every endpoint passes through HMAC?

*Answer:* It runs within the gateway filter chain for matched routes, while route definitions, ordering, or catch-all routes can introduce bypasses. Verify full route coverage and block direct backend access.

**Q19.** Why must WebFlux pay attention to `DataBufferUtils.release`?

*Answer:* Pooled buffers may require release after reading/copying; leaking or misusing buffers causes memory pressure or corruption. The decorator must emit consistent body bytes downstream.

**Q20.** Why shouldn't blocking JDBC/Vault calls run on the Netty event loop?

*Answer:* Blocking stalls event-loop threads, causing head-of-line blocking, latency spikes, and DoS under load. Use reactive/non-blocking clients or bounded schedulers with backpressure and capacity limits.

**Q21.** If the gateway claimed a nonce and upstream timed out, should it delete the nonce so the client can resend verbatim?

*Answer:* No. The gateway does not know whether upstream committed. Keep the claimed nonce; the client retries with a fresh nonce and stable `Idempotency-Key`, while backend idempotency reconciles the outcome.

**Q22.** If a JWT assertion has a valid signature but `aud` is the admin service, should the payment backend accept it?

*Answer:* No. Audience must match the exact target service, alongside issuer, expiry, algorithm allowlist, and required request bindings.

**Q23.** Can a valid HMAC signed by merchant A targeting merchant B create a payment for B?

*Answer:* Not unless A holds a grant for B. Authentication proves possession of K_A; authorization governs tenant/resource permissions.

**Q24.** Does switching HTTP/1.1 to HTTP/2 at the gateway force HMAC to sign raw HTTP frames?

*Answer:* No. Sign agreed semantic request components, cleanly mapping method/authority/path/headers/body across transports and testing byte-level canonical inputs independently.

**Q25.** Why doesn't `STATELESS` or sessionless HTTP eliminate the replay store?

*Answer:* HTTP security context/session persistence is separate; anti-replay and business idempotency remain required server-side state to stop replays and duplicate transactions.

**Q26.** Why can't `MockMvc` or pure-Java tests alone prove gateway security?

*Answer:* Mock/unit tests do not exercise real TLS, HTTP/2, WAFs, path rewrites, duplicate wire headers, load balancers, or multi-region outages. Staging and chaos tests are required.

**Q27.** When the secrets registry or Vault is unavailable, should the gateway let requests pass so the backend can "verify later"?

*Answer:* Not if the gateway is the authoritative verifier. When unable to authenticate, fail closed; delegate verification only under an explicitly designed and secured backend-verifier architecture, never as an implicit runtime fallback.

**Q28.** Does a 403 after gateway HMAC passes mean the signature failed?

*Answer:* No. 403 typically indicates an authorization/tenant/resource policy denial. Never fix it by randomly re-signing or broadening privileges.

**Q29.** Should rotating keys k1→k2 reset a payment's idempotency namespace?

*Answer:* No. Scope business intent by stable principal+tenant+operation+idempotency key; `keyId` is solely an authentication credential selector.

**Q30.** What is the single most important invariant when moving authentication to an API gateway?

*Answer:* No request reaches business logic without passing authentication per the exact signing contract, freshness/replay checks, and trusted identity delegation; backends must still enforce authorization and idempotency, and any trust-dependency failure must fail closed.

---

## References

The following references support verifying individual technical details. `GATEWAY-HMAC-V1` is a **custom teaching protocol**, not a built-in standard of Spring Cloud Gateway, NGINX, Envoy, or Kong.

- [RFC 2104 — HMAC: Keyed-Hashing for Message Authentication](https://www.rfc-editor.org/rfc/rfc2104): keyed message authentication.
- [RFC 4231 — HMAC-SHA-2 Test Vectors](https://www.rfc-editor.org/rfc/rfc4231): verifying HMAC-SHA256 with known-answer fixtures.
- [RFC 3986 — Uniform Resource Identifier](https://www.rfc-editor.org/rfc/rfc3986): URI authority, path, query, and percent-encoding.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): request methods, field semantics, status codes, and HTTP authentication.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): request-line, `Host`, and message framing.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): pseudo-headers, header fields, and HTTP/2 mapping.
- [RFC 4648 — Base-N Encodings](https://www.rfc-editor.org/rfc/rfc4648): canonical Base64URL encoding.
- [RFC 9421 — HTTP Message Signatures](https://www.rfc-editor.org/rfc/rfc9421): standard for signing HTTP covered components; distinct from custom examples.
- [RFC 7519 — JSON Web Token](https://www.rfc-editor.org/rfc/rfc7519): `iss`, `sub`, `aud`, `exp`, `iat`, `jti` semantics.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): preventing algorithm confusion and JWT trust-boundary mistakes.
- [NIST SP 800-57 Part 1 Rev. 5](https://csrc.nist.gov/pubs/sp/800/57/pt1/r5/final): cryptographic key lifecycles, rotation, and revocation.
- [Spring Cloud Gateway — Reference](https://docs.spring.io/spring-cloud-gateway/reference/): route predicates, global/route filters, Server WebFlux concepts.
- [Spring Framework — WebFlux](https://docs.spring.io/spring-framework/reference/web/webflux.html): reactive request body processing and HTTP stack.
- [Spring Framework — DataBufferUtils Javadoc](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/core/io/buffer/DataBufferUtils.html): body join, limits, and release.
- [Spring Framework — ServerHttpRequestDecorator Javadoc](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/http/server/reactive/ServerHttpRequestDecorator.html): forwarding requests with a fresh body publisher.
- [Spring Security — Reactive Architecture](https://docs.spring.io/spring-security/reference/reactive/architecture.html): `SecurityWebFilterChain` and WebFlux security context.
- [Spring Security — OAuth2 Resource Server JWT](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html): issuer, audience, signature/alg, and JWT decoder.
- [Spring Security — Servlet Architecture](https://docs.spring.io/spring-security/reference/servlet/architecture.html): backend `SecurityFilterChain` and `FilterChainProxy`.
- [OWASP — REST Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html): API authentication, input protection, and transport.
- [OWASP — Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): least privilege and per-resource permissions.
- [Oracle Java SE 17 — `javax.crypto.Mac`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/javax/crypto/Mac.html): HmacSHA256 primitive.
- [Oracle Java SE 17 — `MessageDigest`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/security/MessageDigest.html): SHA-256 and tag-byte comparison.
- [Oracle Java SE 17 — `Clock`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/time/Clock.html): UTC/controlled time sources in tests.
- [HashiCorp Vault — Concepts and Policies](https://developer.hashicorp.com/vault/docs/concepts/policies): least-privilege secret access and auditing.

**Key takeaway:** **An API gateway can serve as the HTTP HMAC authentication point**, yet that is safe only when the **external signed target** is pinned prior to any proxy rewrites, using exact canonical method/authority/path/query/headers/**raw body**, looking up **a single credential** via a trusted key ID, verifying **HMAC + timestamp + nonce** against a shared atomic replay store, and **never forwarding** when any mandatory step fails. The gateway must strip forged Internet identity headers and issue **signed internal assertions using a separate issuer key** over an authenticated channel, leaving the backend to re-verify assertions, enforce action/tenant/resource authorization, and uphold durable business idempotency. Never drop path/body signing to mask proxy bugs, never let gateway and backend both claim the same nonce, never resurrect REVOKED credentials, never expose direct-to-backend bypass routes, and **always fail closed** when reliable authentication proof is absent.
