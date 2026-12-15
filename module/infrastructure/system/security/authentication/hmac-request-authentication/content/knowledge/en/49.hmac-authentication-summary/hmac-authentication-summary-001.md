# Concept Map: Summary of HTTP Request Authentication with HMAC

## 1. How to Read the Concept Map

The `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module aims to design HTTP request authentication using **HMAC with a shared secret**, constructing a **canonical request** from the method, URI, signed headers, and/or body according to a signing contract; verifying the signature, preventing replay using timestamps/nonces, managing key rotation, testing proxies/gateways, and distinguishing authentication from authorization.

The **Concept Map** lesson in the **HMAC Authentication Summary** chapter synthesizes the concepts and **causal relationships** of the entire system, rather than merely listing terminology. Each branch answers three questions: *what does that component protect, what does it depend on, and what failure occurs when the link breaks?*

**A concise mental model:**

> Authentication succeeds when the server knows **who is using a valid key**, proves **the signature covers the exact bytes**, proves **the proof is fresh and has not been used**, and then binds the identity from a trusted registry to the request. Authorization is the decision of **what that identity is allowed to do**.

However, HMAC does not encrypt the content; TLS protects the transport channel. HMAC with a shared secret also does not inherently provide **non-repudiation** like asymmetric digital signatures: both the client and the server possessing the secret are capable of generating the MAC.

### Map Conventions

| Symbol / Link | Meaning |
| --- | --- |
| **A → B** | B depends on the result or trusted information from A |
| **A ≠ B** | Two concepts that are often confused but solve different problems |
| **A + B** | Must be combined to achieve the security property |
| **Candidate → Verified** | Client-declared data is verified and bound to a principal |
| **First-use** | Nonce is atomically claimed successfully |
| **Fail closed** | When verification conditions cannot be fully satisfied, do not grant an authenticated principal |
| **Trust boundary** | Where data from an untrusted source must be controlled and re-verified |

Brief example: `keyId` from an HTTP request is only a **candidate selector**; the client is not trusted simply by declaring an existing key ID. Authentication proof only exists when the server looks up the exact credential, checks its status/owner/suite, and verifies that the HMAC matches under that secret. Only then come timestamp, nonce, and authorization.

## 2. Overall Map: From HTTP Bytes to Business Decisions

~~~mermaid
flowchart TD
    C["Trusted client / workload"] --> K["Credential and shared secret"]
    C --> R["Original HTTP request"]
    R --> CAN["Versioned canonical request bytes"]
    K --> MAC["HMAC(secret, canonical bytes)"]
    CAN --> MAC
    MAC --> SIG["HMAC signature / signature encoding"]
    SIG --> WIRE["Signed HTTP request over HTTPS"]
    R --> WIRE

    WIRE --> GW["Gateway / reverse proxy"]
    GW --> PARSE["Bounded HTTP parser + trust boundary"]
    PARSE --> SELECT["Exact key ID + signing suite + policy"]
    SELECT --> VERIFY["Build canonical bytes and verify MAC"]
    VERIFY --> FRESH["Check timestamp / freshness"]
    FRESH --> REPLAY["Atomic nonce claim / shared replay state"]
    REPLAY --> PRINCIPAL["Authenticated principal from registry"]
    PRINCIPAL --> AUTHZ["Authorization tenant / action / resource"]
    AUTHZ --> BIZ["Business execution + idempotency"]
    BIZ --> RESP["HTTP response"]

    REG["Credential lifecycle / vault / revocation"] --> SELECT
    CLOCK["Clock & window policy"] --> FRESH
    STORE["Consistent replay store + TTL"] --> REPLAY
    POLICY["Permission / delegation / resource ownership"] --> AUTHZ
    OBS["Audit / metrics / tests / incident runbooks"] -.-> VERIFY
    OBS -.-> REPLAY
    OBS -.-> AUTHZ
    OBS -.-> RESP
~~~

This is a **conceptual path**, not a mandate that all deployments must place the HMAC verifier at the backend: a gateway can verify and send a trusted assertion downstream to the backend. What is mandatory is defining **who owns the authentication decision**, who claims the nonce, who validates the forwarded identity, and whether the signing/verifying components share the same understanding of canonical bytes.

### A Set of Logical Conditions

An authentication attempt can be modeled as accepted when:

\[
A =
C_{\mathrm{active}}
\land S_{\mathrm{allowed}}
\land M_{\mathrm{valid}}
\land T_{\mathrm{valid}}
\land N_{\mathrm{firstUse}}
\]

Where:

- `C_active`: credential is valid, matches client/owner/key version, and has not been revoked.
- `S_allowed`: signing suite/version is permitted by server/route/credential policy.
- `M_valid`: MAC matches over the canonical bytes reconstructed by the server.
- `T_valid`: signed timestamp falls within the freshness window.
- `N_firstUse`: atomic nonce claim returns `FIRST_USE` within the defined replay scope.

If the server cannot determine any component due to a dependency outage (for example, Redis timeout), it **must not default it to TRUE**; it must fail closed. Even when `A=true`, the business layer still requires:

\[
Execute = A \land Authorization(principal, action, resource)
\]

Business idempotency is an **additional** control, not part of the definition of MAC validity or nonce first-use.

## 3. Three Questions That Must Not Be Conflated: Secret, Proof, Permission

One of the most important relationships on the map:

~~~mermaid
flowchart LR
    S["Secret K on client/server"] --> P["Proof: HMAC on request"]
    P --> I["Authentication: verified principal"]
    I --> Z["Authorization: is there a grant?"]
    Z --> E["Business intent & side effects"]

    T["Timestamp + nonce state"] --> I
    R["Credential registry ACTIVE/REVOKED"] --> I
    A["Tenant/resource policy"] --> Z
    D["Idempotency key + transaction"] --> E
~~~

| Question | Decision Layer | Critical Data | What Must Not Be Inferred |
| --- | --- | --- | --- |
| Who owns this key? | Credential provisioning/registry | Key ID, secret, client owner, status | Secret exists ≠ valid request |
| Was the request actually signed and not replayed? | Authentication | Canonical bytes, MAC, signed timestamp, nonce claim | Valid MAC ≠ resource permission |
| Does the principal have permission to call the API with this data? | Authorization | Principal, tenant grant, action, resource owner | Signed tenant header ≠ granted tenant |
| Has the business intent already been processed? | Business idempotency | Idempotency key, payload binding, transaction state | Fresh nonce ≠ new intent |

**Example:** `partner-a` has secret K4 belonging to tenant-a. The client can produce a valid MAC for a request declaring `X-Tenant-Id: tenant-b`. If the tenant ID is a signed field, HMAC proves the request **was not modified after signing**, not that `partner-a` is authorized to act on tenant-b. Authorization must check the grant before processing.

Similarly, a payment request with a valid MAC and a fresh nonce can still carry the same business idempotency key as a previously succeeded attempt: authentication passes for the new attempt, while the business layer decides whether to return the cached result, reject as a conflict, or handle per contract.

## 4. Cryptography Branch: How HMAC, Hashing, Encoding, and TLS Relate

### Core Concepts

HMAC is a **message authentication code** using secret key `K`:

\[
tag = \operatorname{HMAC}_{K}(\operatorname{canonicalize}(request))
\]

A system commonly uses `HmacSHA256` with a strong random secret. If the contract requires a body hash, it can compute:

\[
bodyDigest=\operatorname{SHA256}(rawBodyBytes)
\]

and place the digest into the canonical request. These are **two operations with different purposes**:

- **SHA-256 body digest**: represents the body content in the signed string; the digest itself **has no secret**.
- **HMAC-SHA256**: binds the secret into the MAC over the canonical request; proves integrity and knowledge of the secret.
- **Base64/hex**: merely wire encoding of bytes, **not security encryption**.
- **TLS/HTTPS**: protects the transport channel, peer identity, and data in transit; HMAC protects the **signed fields** at the application level, but does not replace TLS.

### Distinction Map

| Component | Protects | Does Not Solve |
| --- | --- | --- |
| SHA-256(body) | Body integrity when **bound by HMAC** | Who the client is, secret, replay |
| HMAC-SHA256 | Integrity/authenticity for canonical bytes | Confidentiality, replay, tenant grant |
| Base64(signature) | Transmitting MAC bytes in an HTTP header | Encryption |
| HTTPS/TLS | Transport confidentiality/integrity and server/peer authentication depending on mode | Automatic nonce checking or business idempotency |
| CSPRNG | Generating keys and nonces with high entropy | Server-side atomic used-once state |
| Constant-time compare | Reducing timing leakage when comparing MACs | Making the entire HTTP stack constant-time |
| KMS/HSM/secret manager | Managing/restricting access to key material | Canonicalization and authorization logic |

A request with a valid HMAC can still be copied after TLS termination in a gateway or log. Therefore **TLS + HMAC + timestamp/nonce** are complementary layers, not substitutes for each other.

### Misconceptions to Strike Out

- "Using SHA-512 eliminates the need for a nonce": false; a strong MAC algorithm does not prevent replay.
- "We already have a body digest, no need to sign the digest": false; a digest has no secret, so an attacker can alter the body and recompute a new digest.
- "Base64 is secret encryption": false; it can be decoded directly.
- "Having HMAC provides non-repudiation": false with a **shared secret**; both sides know the secret.
- "The secret must be a 64-character string": false; keys are bytes, and entropy and generation policy are what matter.

## 5. Canonicalization Branch: What Is Signed and Under Which Rules?

Two systems with the same secret and the same HMAC algorithm that **canonicalize differently** will compute different tags. This is a common cause of 401 responses across SDKs, gateways, or frameworks.

~~~mermaid
flowchart TD
    R["Raw HTTP request at trust boundary"] --> M["Method"]
    R --> U["Request-target URI + query"]
    R --> H["Signed header names/values"]
    R --> B["Raw body bytes"]
    R --> F["Timestamp, nonce, key ID, suite ID"]
    M --> C["Versioned canonical encoder"]
    U --> C
    H --> C
    B --> HASH["Body digest per contract"]
    HASH --> C
    F --> C
    C --> BYTES["Exact UTF-8 bytes / LF / escaping"]
    BYTES --> MAC["HMAC(secret, canonicalBytes)"]
~~~

### Example Contract

A custom profile might specify the canonical text:

~~~text
HMAC-REQUEST-V1
hmac-v1-sha256
POST
/api/hmac/orders?currency=VND
application/json
partner-a
partner-a-prod-k004
2026-11-28T04:00:00Z
84a9b6c3-764e-40e3-a9b2-154fdb154f79
<lowercase-sha256-hex-of-raw-body>
~~~

Lines use **UTF-8, LF (0x0A), no trailing LF**, and the body digest value is a **placeholder**, not a computed MAC vector. A project's specific contract may differ: there is no single HMAC canonical format applicable to every HTTP API.

**Properties that must be locked down precisely:**

| Component | Mandatory Questions |
| --- | --- |
| Method | Uppercase? At which point is the raw method taken? |
| Path | Sign the external or internal path after proxy rewrite? |
| Query | Preserve raw order or sort? How are duplicate params handled? |
| Percent encoding | Are `%2F` and `%2f` equivalent per contract? |
| Header names | Lowercase before signing? Which headers are included? |
| Header values | Trim OWS? Merge duplicates? Reject ambiguous ones? |
| Body | Sign compressed, decompressed, or raw bytes after transfer decoding? |
| Content-Type | Are media type and charset signed? |
| Timestamp | UTC format, precision, timezone, signed field? |
| Nonce | Encoding, length, syntax, signed? |
| Key ID/suite | Included in canonical bytes to prevent confusion/downgrade? |
| Signature | Padded Base64, Base64url, or hex? Exact length? |
| Version | Which canonical contract of the signing suite? |

### JSON Boundary

Two JSON payloads representing the same object with different whitespace or property order can have **different raw bytes**:

~~~json
{"id":1,"amount":250000}
~~~

~~~json
{
  "amount": 250000,
  "id": 1
}
~~~

If the contract signs **raw body bytes**, these two payloads do not share the same digest. Do not parse and re-serialize JSON to "fix" a signature mismatch, unless the protocol is explicitly **designed and versioned** to sign a specific JSON canonicalization standard.

### Header Ambiguity

If a client sends two `X-Key-Id` or `X-Timestamp` headers, the proxy and application may choose first vs. last differently. For security-critical signed headers, the default should be to **reject duplicate/ambiguous input**, rather than trying multiple interpretations until the MAC passes.

## 6. Credential Branch: Key ID, Secret, Principal, and Lifecycle

~~~mermaid
flowchart LR
    ON["Approved onboarding"] --> GEN["CSPRNG generates secret K"]
    GEN --> VAULT["Vault/KMS/HSM"]
    GEN --> META["Credential registry"]
    META --> ID["keyId + credentialId + owner client/tenant"]
    META --> STATE["PENDING / ACTIVE / GRACE / REVOKED"]
    META --> SUITE["Signing suite grants"]
    VAULT --> VERIFY["Exact secret lookup"]
    ID --> VERIFY
    STATE --> VERIFY
    SUITE --> VERIFY
    VERIFY --> PR["Trusted principal after MAC + replay"]
~~~

### Distinct Entities

| Term | Role | Critical Distinction |
| --- | --- | --- |
| `clientId` | Application/partner ID | Merely a claim until verified by registry+MAC |
| `keyId` | Selects key/version | Typically not a secret; does not prove identity on its own |
| `credentialId` | Internal record | Server-side audit/replay namespace |
| `secret` | HMAC key material | Secret held by both client and server; never logged |
| `ownerTenant` | Key owner from registry | Never taken from an unauthenticated tenant header |
| `signingSuite` | Allowed MAC+canonical version | Runtime support ≠ credential grant |
| `principal` | Authenticated identity | Created only after MAC and anti-replay pass |
| `grants` | Access permissions | Decided separately by authorization |

### Stateful Lifecycle

~~~text
REQUESTED -> APPROVED -> GENERATED -> PENDING_DELIVERY
    -> PENDING_ACTIVATION -> ACTIVE -> GRACE -> REVOKED
                               |                 ^
                               +-> EXPIRED ------+
~~~

The state machine is only a reference model; names and transitions are product-defined. A `REVOKED` or `EXPIRED` key must be rejected **even if the MAC is mathematically valid**. Rotation should issue a **new key ID/version** with a managed overlap; never "overwrite" secret K4 in place or fall back to trying secret K3 when the request declares K4.

### How to Provision Secrets Safely

- Secrets are generated by a **CSPRNG**, e.g., 32 random bytes for HMAC-SHA256 per policy.
- Each credential/client/environment/suite has independent key material when appropriate.
- Secrets reside in a vault/KMS/HSM with least-privilege IAM, TLS in transit, and access auditing.
- Distribute via **one-time authenticated retrieval** or secure provisioning, never sent via email, tickets, or query URLs.
- Clients prove key possession (PoP challenge) if the workflow requires it; activation follows approval and policy.
- Never embed shared secrets in public JavaScript, browser, or mobile bundles because shared secrets cannot be kept confidential on public clients.
- Key leak → revoke/rotate; merely deleting from Git/logs is insufficient.

## 7. Signing Suite Branch: Algorithm Agility as Controlled Change

A `signing suite` should bundle the **MAC primitive, canonicalization, body digest, encoding, and replay policy** into a tested version. For example:

| Suite | MAC | Canonical Contract | Key Policy |
| --- | --- | --- | --- |
| `hmac-v1-sha256` | `HmacSHA256` | `HMAC-REQUEST-V1` | K3/V1 enabled during overlap |
| `hmac-v2-sha512` | `HmacSHA512` | `HMAC-REQUEST-V2` | K4/V2 provisioned, allowed by route |

The server may have an `HmacSHA512` provider available, yet credential K3 has not provisioned a V2 key; thus V2 must not be accepted merely because the client declares V2.

~~~text
effectiveAllowedSuites
  = runtimeCapabilities
  ∩ deployedImplementations
  ∩ globalSecurityPolicy
  ∩ routePolicy
  ∩ credentialGrant
~~~

**Never automatically fall back** from V2 to V1 when a MAC mismatches or Redis errors. If a migration includes a dual-acceptance phase, the server selects **the single signed suite allowed by policy for that credential**, rather than trying `old.verify || new.verify`.

### Downgrade Bug on the Map

~~~mermaid
flowchart TD
    A["Client signs suite V2 / key K4"] --> B["Server selects V2 per allowlist"]
    B --> C{"V2 MAC/credential valid?"}
    C -->|Yes| D["Proceed to timestamp + nonce"]
    C -->|No| X["Reject, no fallback"]
    C -. "WRONG: try V1/K3" .-> V["Downgrade / algorithm confusion"]
~~~

When migrating canonicalization or MAC versions, **independent golden vectors** are required, and **dual signatures** may be needed if running a V2 shadow check. A V1 signature does not imply V2 validity when bytes, keys, or algorithms differ.

## 8. Freshness Branch: Timestamps Do Not Replace Nonces

A request with a valid HMAC that is sent again still has the **exact same valid MAC**. To bound replay, you typically need:

\[
Freshness = TimestampWithinWindow \land NonceFirstUse
\]

| Concept | Answers | What Is Missing If Used Alone? |
| --- | --- | --- |
| Signed timestamp | Is the request within the accepted time window? | Does not prove it has not been used within the window |
| Signed nonce | Which attempt identifier does this proof carry? | Requires a used-once store |
| Atomic nonce claim | Is the nonce fresh within the defined scope? | Requires signed binding, expiry, and consistency |
| Replay TTL | Retain state until the signature expires? | Does not fix cross-node/failover gaps |
| Client retry | Does one business intent have a new attempt? | Needs a new nonce and a separate idempotency key |

A random 128-bit nonce is unlikely to **collide by chance**, but an exact replay reuses the very same nonce N already observed. Nonce randomness **does not make the server automatically remember** having seen N.

### Timestamp-Only Is an Anti-Pattern

For example, with a `±5 minute` window: R1 signed at 04:00 is accepted, and an identical copy R2 sent at 04:01 is still within the window. If the server checks only timestamp+HMAC, both are authenticated.

If the nonce is not included in the canonical bytes, an attacker can change `X-Nonce: N1` to `N2` and keep the old MAC. Therefore **both the timestamp and nonce must be bound into the signature**.

### Ordering That Prevents Nonce Poisoning

~~~mermaid
flowchart TD
    R["Request"] --> P["Parse/limit"]
    P --> T["Validate timestamp format/window"]
    T --> C["Resolve exact credential + canonical bytes"]
    C --> M{"MAC valid?"}
    M -->|No| X["Reject; DO NOT record nonce"]
    M -->|Yes| N["Atomic claim nonce"]
    N -->|FIRST_USE| A["Authentication pass"]
    N -->|ALREADY_USED| B["Replay rejected"]
    N -->|UNKNOWN| U["Fail closed"]
~~~

If the nonce is recorded before MAC verification, an attacker without the secret can pre-occupy the legitimate client's nonce N (if guessed or observed), causing the genuine request to be rejected: **nonce poisoning**.

## 9. Replay Store Branch: Atomicity, Scope, TTL, and Consistency

The **replay store** is the authority deciding whether a nonce has already been used. A common Redis primitive is:

~~~redis
SET hmac:nonce:<opaque-digest-of-scope-and-nonce> 1 NX PX 660000
~~~

`SET NX PX` uses a single conditional insert with TTL, instead of `GET` followed by `SET` which creates a race condition. `660000` ms = 11 minutes is **illustrative** and only valid if it matches the acceptance window and margin of the deployed profile.

### Key Scope

A replay key should be bound to the **trusted identity** provided by the registry:

~~~text
replayScope = credentialIdFromTrustedRegistry
replayKey   = digest(encodeLengthPrefixed(scope, signedNonce))
~~~

`digest` is merely an opaque key encoding, not a substitute for MAC security. Use length-prefixed encoding to avoid tuple ambiguity. Scope choices carry trade-offs:

| Scope | What Is Blocked? | Must Be Evaluated |
| --- | --- | --- |
| `credentialId + nonce` | A nonce cannot be reused on that credential | Key rotation gets its own namespace |
| `trustedClientId + nonce` | Can block across key versions of the same client | Granularity, traffic, availability |
| `credentialId + suiteId + nonce` | Only within the same suite | May allow cross-suite replay |
| `clientProvidedTenant + nonce` | Depends on an untrusted claim | Risk of bypass if tenant changes |
| `IP + nonce` | Depends on IP/proxy | Does not represent true identity |

### TTL Must Cover the Entire Validity Window

With a symmetric timestamp window `±W`, a request signed at the future edge can remain valid for nearly **2W** after the first claim. Therefore, if TTL is measured from claim time, a conservative configuration is:

\[
TTL_{\mathrm{nonce}} \ge 2W+\epsilon
\]

with margin `ε` for clock precision/skew and operational policy. With `W=5 minutes`, **11 minutes** can serve as an example. If policy accepts only past timestamps or binds expiry to the signed time, the calculation differs; you must **prove retention**, rather than copying 11 minutes blindly for every product.

### Claim States and Consequences

| Outcome | Is First-Use Guaranteed? | Action |
| --- | --- | --- |
| `FIRST_USE` | Yes within the committed consistency model | May proceed to principal/authz |
| `ALREADY_USED` | Nonce was already stored | Reject authentication/replay |
| `UNKNOWN` / timeout / lost ACK | **No** | Fail closed, typically 503 |
| Store down | Cannot verify | Fail closed; no local fallback |
| Key evicted early | Replay state lost | Security incident/retention violation |

**Redis replication/failover and multi-region** setups do not automatically guarantee a global at-most-one claim simply because `SET NX` ran on a single primary. Consistency, loss-of-ACK, eviction, failover, and region partitions must be designed and tested against the stated security guarantee.

## 10. Spring Security Branch: Authentication First, Authorization Second

Spring Security provides an **authentication/authorization pipeline**, but **does not define a generic HMAC request signing protocol out of the box**. The application must build a filter/provider for the specific HMAC suite, request canonicalizer, key registry, and replay guard, and integrate them into the security chain.

~~~mermaid
flowchart LR
    A["HTTP security filter / WebFilter"] --> P["AuthenticationManager / ReactiveAuthenticationManager"]
    P --> C["Credential + MAC + freshness"]
    C --> N["Atomic nonce claim"]
    N --> I["Authentication principal"]
    I --> S["SecurityContext / Reactor Context"]
    S --> Z["AuthorizationManager / policy"]
    Z --> H["Controller / handler"]
~~~

### Spring MVC / Servlet

| Class | Function | Points of Attention |
| --- | --- | --- |
| `OncePerRequestFilter` | Reads envelope/HMAC headers/body per route | Avoid double registration; control dispatch |
| Bounded request wrapper | Preserves raw body bytes for verification and downstream reading | Do not buffer unboundedly; downstream must read exact bytes |
| `AuthenticationManager` | Coordinates `AuthenticationProvider` | Reject immediately when proof is invalid |
| `AuthenticationProvider` | Key lookup, policy, MAC, timestamp, nonce | Do not try multiple keys/algorithms |
| `AuthenticationEntryPoint` | Returns authentication error | Safe 401, HMAC challenge if defined by API |
| `AccessDeniedHandler` | Returns authorization error | 403/404 per policy |
| `SecurityContextHolder` | Holds authenticated principal for the request | Do not trust client-declared headers |

If the filter sits **before** `DispatcherServlet`, `@RestControllerAdvice` does not by default catch exceptions from every filter. The HMAC filter must be positioned and wired to Spring Security failure handling properly, or forward exceptions to the entry point as configured.

### Spring WebFlux

| Class | Function | Attention |
| --- | --- | --- |
| `SecurityWebFilterChain` | Reactive security routing | Match protected routes accurately |
| `ReactiveAuthenticationManager` | Verifies HMAC asynchronously | Never `block()` on the event loop |
| `Flux<DataBuffer>` | Raw request body | Bounded capture, release/cancel, replay downstream |
| Reactive Redis client | Atomic nonce claim | Compose into chain, never fire-and-forget `subscribe()` |
| `ServerAuthenticationEntryPoint` | Maps authentication failure | Do not turn a Redis outage into a bad MAC |
| `ReactiveSecurityContextHolder` | Request-scoped identity | Never leak context across requests |

There is no valid reason to consider authentication passed before the nonce store confirms `FIRST_USE`. A `Mono<Authentication>` must never emit a principal when the claim returns `UNKNOWN`.

### Recommended Integration Architecture

Separate the **HTTP adapter**, **pure MAC verifier**, **credential policy**, **freshness validator**, **replay store**, and **Spring Security adapter**. This enables testing each branch of the concept map independently and keeps business controllers unaware of MAC/HMAC details.

## 11. Gateway/Proxy Branch: Who Authenticates, Who Owns the Nonce?

In real systems, requests rarely go straight from client to controller. There may be a CDN, WAF, API gateway, ingress, reverse proxy, and backend. Each layer can normalize URIs, signed headers, content encoding, and trust context.

~~~mermaid
flowchart LR
    C["Client signs external request"] --> G["Gateway / TLS termination"]
    G --> H["HMAC verification at gateway or backend"]
    H --> R[("Authoritative replay store")]
    H --> P["Trusted identity"]
    P --> B["Backend authorization"]
    B --> A["Application"]
~~~

### Model A: Gateway Verifies HMAC

The gateway verifies the MAC, key state, timestamp, and **claims the nonce**. The backend does not necessarily hold raw client secrets; it receives a **trusted identity assertion** protected by mTLS/workload identity or an internal signature with issuer, audience, expiration, and request binding.

Relationship map:

~~~text
Client HMAC proof
    -> Gateway verify + claim nonce
    -> Trusted internal identity assertion
    -> Backend verify assertion + authorization
    -> Business
~~~

**Conditions:** clients must not be able to send `X-Authenticated-Client` themselves and have the backend trust it. The gateway must strip/reject forwarded identity headers from the Internet; the backend accepts assertions only from the trusted gateway. If the gateway already claimed the client nonce, the backend **must not claim the same nonce again** on the same replay key. The internal assertion may need its own `jti`/anti-replay mechanism.

### Model B: Backend Verifies HMAC

The gateway only forwards the signed request to the backend; the backend uses secrets from vault/registry to verify. In that case:

- Canonical method/URI must be defined from the **external** or **internal** target.
- Header normalization and duplicate signed headers must be consistent.
- Body transformations (JSON rewrite, gzip decompression, transfer decoding) must strictly follow the contract.
- Direct backend bypass around the gateway must not bypass security filters or trust controls.
- Multi-gateway traffic must use a consistent replay authority.

### Failure Explanation Scenario

~~~text
Client signs:     POST /public/orders?currency=VND
Gateway forwards: POST /internal/orders?currency=VND
Backend verifies: /internal/orders?currency=VND
~~~

If the contract requires signing the **external target**, a MAC mismatch is expected: the server is building different bytes. The fix is to have the definition/verifier trust the external target via a **trusted ingress mechanism**, not by accepting any `X-Original-URI` sent by an Internet client or "trying other paths until one passes."

## 12. Tenant Branch: A Signed Request Is Different From an Authorized Request

**Authentication** answers "who owns the credential that signed the request?". **Authorization** answers "is that principal allowed to perform this action/resource/tenant operation?".

~~~mermaid
flowchart TD
    H["Signed request: clientId=partner-a, tenant=b"] --> V["HMAC + timestamp + nonce"]
    V --> I["Principal from registry: partner-a, ownerTenant=a"]
    I --> A{"Has grant tenant-b + action + resource?"}
    A -->|No| X["403/404 per policy"]
    A -->|Yes| B["Business handler"]
~~~

Even if `tenant=b` is signed by HMAC, it remains merely an **unmodified claim**. The server must check that claim against grants from a trusted system: scopes, roles, delegation, and resource ownership. Never set `SecurityContext` tenant from a header before authn, and never infer permissions from key ID string patterns.

### Pairs to Distinguish

| Concept Pair | Not Equivalent Because |
| --- | --- |
| `keyId` ≠ `principal` | Key ID is a lookup selector; principal exists only after verification |
| `clientId` ≠ `tenantGrant` | One client can serve multiple tenants per policy |
| `signedTenant` ≠ `authorizedTenant` | Claim integrity does not grant permission |
| `role/authority` ≠ HMAC signature | Roles come from policy, not from MAC bytes |
| `403` ≠ `401` | 403 typically applies when authenticated but lacking permission |
| `404` ≠ "unauthorized" in every API | May be used to hide resource existence per policy |

### A 4-Request Scenario

1. **R1:** K4 ACTIVE, valid MAC, fresh N1, tenant-a has grant → authentication and authorization pass.
2. **R2:** Exact replay of R1 → authentication rejects, even though tenant-a has grant.
3. **R3:** K4 valid, fresh N3, tenant-b has no grant → authentication passes, authorization denies 403/404.
4. **R4:** Client changes tenant-a→tenant-b keeping the old MAC → MAC mismatch if tenant is a signed field.

Four distinct outcomes cannot be explained merely by asking "whether the HMAC was valid."

## 13. HTTP Error Semantics Branch: Which Layer Owns the Error?

Choosing error semantics is an architectural decision, not just polishing JSON responses.

| Scenario | Decision Layer | Suggested Public HTTP | Internal Reason |
| --- | --- | --- | --- |
| Malformed HTTP framing, duplicate signed header | Parsing/protocol | 400 | `MALFORMED_HMAC_ENVELOPE` |
| Body exceeds limit | Resource limit | 413 | `BODY_TOO_LARGE` |
| Unsupported media type | API contract | 415 | `UNSUPPORTED_MEDIA_TYPE` |
| Key missing or revoked | Authentication | Generic 401 | `KEY_NOT_FOUND` / `CREDENTIAL_REVOKED` |
| Invalid signature | Authentication | Generic 401 | `SIGNATURE_MISMATCH` |
| Timestamp outside window | Authentication/freshness | Generic 401 | `TIMESTAMP_OUT_OF_WINDOW` |
| Nonce already used | Authentication/replay | Generic 401 | `REPLAY_DETECTED` |
| Redis/secret manager unknown/unavailable | Auth dependency | 503, fail closed | `AUTH_DEPENDENCY_UNAVAILABLE` |
| Principal lacks tenant/action permission | Authorization | 403/404 per policy | `ACCESS_DENIED` |
| Same idempotency key, different payload | Domain/business | 409 | `IDEMPOTENCY_CONFLICT` |
| Exceeded rate/quota | Admission | 429 | `RATE_LIMIT_EXCEEDED` |
| Unexpected application bug | Runtime | 500 | `INTERNAL_ERROR` |

This is a **reference profile**; 400/401 for an invalid envelope, 403/404 for resource hiding, or gateway 5xx codes may vary by contract, but must remain **consistent and secure**.

### Public vs. Internal Reasons

A public 401 response should avoid confirming whether a key ID exists, whether a secret was revoked, or whether a nonce was already used. It can return:

~~~http
HTTP/1.1 401 Unauthorized
Content-Type: application/problem+json
Cache-Control: no-store
WWW-Authenticate: HMAC realm="api"

{
  "type": "about:blank",
  "title": "Unauthorized",
  "status": 401,
  "code": "AUTHENTICATION_FAILED",
  "detail": "Authentication is required or invalid."
}
~~~

This is an **illustrative custom challenge profile**: use `WWW-Authenticate: HMAC realm="api"` only when the application **has defined that scheme**. Spring Security does not have a single standard HMAC challenge applicable to every application. `code` is an extension field when using Problem Details (RFC 9457).

### Three Similar-Looking Reasons, Three Different Treatments

~~~text
R1: signature mismatch       -> 401, client fixes signer/key.
R2: nonce already used       -> 401, do not replay; retry needs a fresh nonce.
R3: Redis timeout / UNKNOWN  -> 503, fail closed, address availability.
~~~

Do not return `409` for authentication nonce replay; `409` is appropriate for conflicts in **business idempotency** after authentication has passed. Do not return 401 for a Redis timeout and mislead the client into rotating keys needlessly. Never turn 503 into "accept anyway."

### Oracles and Timing

Distinct responses between `unknown key` and `known key bad MAC` can create a **credential enumeration oracle**. Public status/body/headers should be minimal; internal logs record reason enums, and never log raw key material, expected MAC, full signatures, or canonical bytes. `MessageDigest.isEqual` helps compare MACs appropriately, but does not make the **entire HTTP pipeline** constant-time.

## 14. Retry Branch: Anti-Replay Nonce Differs From Business Idempotency

A client may fail to receive a response due to a timeout even though the server already executed the POST. If the client retries with **the exact same signature/nonce**, the replay guard will reject it, and that is the correct behavior.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as HMAC Server
    participant N as Nonce Store
    participant B as Business / Idempotency
    C->>S: POST intent I, timestamp T1, nonce N1, MAC1
    S->>N: Claim N1
    N-->>S: FIRST_USE
    S->>B: Execute I / save idempotency result
    S--xC: Response lost
    C->>S: Retry intent I, timestamp T2, nonce N2, MAC2
    S->>N: Claim N2
    N-->>S: FIRST_USE
    S->>B: Same idempotency key & payload binding
    B-->>C: Stored result, no duplicated intent
~~~

### Concepts to Place Side by Side

| Concept | Key Used | Purpose |
| --- | --- | --- |
| HTTP request nonce | Signed nonce + trusted credential/client scope | Prevent *the same authentication evidence* from being used twice |
| Business idempotency key | Principal/tenant/action/intent + request binding | Prevent *the same business intent* from creating two side effects |
| Transaction ID | DB/outbox/payment transaction | Record business state/atomicity |
| Correlation ID | Tracing | Log correlation, does not prevent replay |
| Timestamp | Freshness | Bound signature age, not used-once |

**Do not use requestId/correlationId as a nonce by default** unless uniqueness, signed binding, and lifecycle are guaranteed. Never use the HMAC nonce as an idempotency key: a properly secured retry **requires a new nonce**, whereas the same business intent **requires the same idempotency key**.

### Consequences of Claiming the Nonce Before a 500 Error

When a nonce has been successfully claimed but the controller/DB returns 500, the server should not delete the nonce so the client can resend the same signed request. A side effect might have already occurred before the failure. The client signs a new attempt, retains the idempotency key if the intent is unchanged, and uses status lookup/reconciliation if needed.

## 15. Operations Branch: Provisioning, Rotating, Revoking, and Observing Credentials

An HMAC system is not just verifier code. It also encompasses a **provisioning workflow** and operational security responsibilities.

~~~mermaid
flowchart TD
    R["Request credential"] --> A["Verify identity + approve scope"]
    A --> G["Generate independent high-entropy secret"]
    G --> V["Store in Vault / KMS / HSM"]
    V --> D["Secure one-time retrieval"]
    D --> P["Proof of possession / activation"]
    P --> O["ACTIVE credential + exact key ID"]
    O --> S["Signed requests + audit"]
    S --> N["Rotation: new key ID & secret"]
    N --> G2["Provision / canary / overlap"]
    G2 --> X["Revoke old key"]
    O --> I["Incident: credential compromise"]
    I --> X
~~~

### A Minimal Runbook

1. Verify partner/workload identity and authority to request key issuance.
2. Lock down environment, signing suite, allowed routes/audience, and tenant grants.
3. Generate secret with CSPRNG/KMS; do not rely on `UUID` or timestamp as key material.
4. Store secret in a secret manager with IAM/audit; metadata registry holds key ID/reference and status.
5. Distribute via an authenticated channel, one-time retrieval, or approved method; never put secrets in tickets/chat/URLs.
6. Activate per approval/PoP and `notBefore`/`notAfter` policy.
7. Test signed requests: **positive** and wrong-MAC/replay/tenant negative cases.
8. Rotate using a **new key ID**, bounded overlap, then revoke the old key.
9. On secret leak: revoke immediately per incident policy, invalidate caches, investigate blast radius, and provision a new key.
10. Monitor credential/key state convergence across gateways/regions.

### Dangerous Operational Mistakes

- "Secret K3 leaked, so we just deleted the commit": the key has not been revoked.
- "K4 had a valid MAC, so K3 should also be tried": introduces key fallback/downgrade.
- "K3 is revoked, but one pod still caches ACTIVE": a security incident requiring freshness verification.
- "Gateway A has V2, B does not, yet V2 is advertised globally": capability mismatch.
- "On Redis outage, use a local nonce HashSet": fails open relative to the global replay guarantee.

## 16. Monitoring Branch: Which Signals Prove the System Works?

Observability is only useful when tied to the **stages and goals** of the concept map.

| Operational Question | Signal / Metric Logic | What to Avoid |
| --- | --- | --- |
| Are client signature errors rising? | `hmac_auth_attempts_total{reason="signature_mismatch"}` | Guessing a specific canonical cause without evidence |
| Are nonces being claimed properly? | `hmac_nonce_claims_total{outcome=...}` | Counting 401s as proof of replay defense |
| Are Redis/vault errors happening? | `hmac_auth_dependency_errors_total` | Mapping them to client invalid 401 |
| Can a revoked key still pass? | Revoked-key synthetic probes and audit decisions | Simply trusting that a revoke event was sent |
| Do gateways/regions share policy? | Capability/policy revision per region | Advertising a suite not yet deployed everywhere |
| Are cross-tenant denials occurring? | `hmac_authz_denied_total{reason=...}` | Logging raw tenant IDs into Prometheus labels |
| Is body/HMAC CPU-heavy? | Stage latency p95/p99, body-size distribution | Hashing unbounded bodies before size limits |
| Are business retries duplicating? | Idempotency conflicts + DB/outbox consistency | Using nonce metrics instead of business metrics |
| Is the error contract drifting? | Public status/code by route/gateway | Relying on hard-to-parse upstream HTML errors |

Metric labels should be restricted to bounded sets like `route template`, `suite enum`, `result`, `reason enum`, and region. **Never use** raw secrets, key IDs, client IDs, tenant IDs, nonces, full signatures, raw URIs/bodies, or request IDs as labels.

### Three Alerts That Must Have Runbooks

- **Nonce UNKNOWN yet HTTP 2xx:** potential fail-open; prioritize investigating the security boundary.
- **Revoked credential still authenticated:** cache/state propagation violation.
- **Exact replay synthetic probe accepted twice:** broken replay guarantee; do not wait for a business double-charge to act.

### Logging and Privacy

To debug canonical mismatches, log the stage, signing suite version, size/route template, controlled correlation ID, and reason enum. Never print the full signed request, expected MAC, or secret into production logs: a still-valid set of request headers+body+signature can be used to replay.

## 17. Testing Map: Proving Every Link Instead of Only HTTP 2xx

A single **valid R1** test proves very little without negative tests. The test suite must prove the **causal links**:

~~~mermaid
flowchart TD
    A["Raw request fixture"] --> B["Golden canonical bytes"]
    B --> C["Independent HMAC test vector"]
    C --> D["HTTP filter/provider integration"]
    D --> E["Atomic nonce + concurrency tests"]
    E --> F["Gateway/region E2E"]
    F --> G["Fault injection / incident rehearsal"]
    D --> H["Tenant/resource authorization"]
    H --> I["No unauthorized business side effect"]
~~~

### Test Pyramid

| Layer | What Must Be Proven | Examples |
| --- | --- | --- |
| Cryptographic unit | Exact MAC bytes, encoding, fixed key | HMAC-SHA256 known-answer vector |
| Canonical contract | Client/server produce exact same bytes | URI/query/header/body golden fixtures |
| Policy unit | Key/suite/tenant permissions accurate | K4 active, K3 revoked, V2 not provisioned |
| Replay unit | Bad MAC does not claim; R2 rejected | Fake atomic store + fixed Clock |
| Redis integration | SET NX TTL + UNKNOWN fail closed | Real Redis test environment |
| Spring MVC/WebFlux | Filter chain/context/body accurate | MockMvc, WebTestClient |
| Gateway E2E | Raw target/trusted headers/proxy parity | External path, gzip, HTTP/2 |
| Distributed | Single first-use across protected scope | Concurrent requests across pods/regions |
| Failure injection | Vault/Redis timeout, lost ACK, failover | No principal/business on UNKNOWN |
| Security regression | Key revoke, downgrade, authz, privacy | Revoke propagation/cross-tenant tests |

### Positive Control Before Negative Assertions

If you only send a request with a bad signature and receive 401, that test still passes when the filter **always returns 401**, or when the key has not been provisioned yet. For replay:

~~~text
1. Provision test K4 ACTIVE, fixed Clock, and an independent golden signer.
2. R1: signed request with fresh nonce N1, valid MAC -> pass.
3. R2: exact copy of R1 within window -> authentication reject.
4. Assert R2 internal REPLAY_DETECTED, no second business side effect.
5. R3: invalid MAC, fresh nonce N3 -> reject, store does not claim N3.
6. R4: valid MAC, keep N3 -> FIRST_USE; detects nonce poisoning.
~~~

Only then expand to multi-instance, cross-region, TTL boundary, gateway rewrite, Redis timeout, and credential revocation tests. In multi-tenant tests, a valid HMAC + fresh nonce with a denied tenant grant must return an **authorization failure**, not an authn failure.

## 18. Architecture Choice Branch: Which Decisions Impact the Most Branches?

An architecture review should frame choices as **decision records**:

| Decision | Option A | Option B | Points to Evaluate |
| --- | --- | --- | --- |
| Where is HMAC verified? | Gateway | Backend | Trust boundary, secrets, internal assertion |
| What is the replay scope? | Credential | Client principal | Key rotation/cross-key replay |
| Which nonce store? | Shared Redis | Strongly consistent service/DB | Atomicity, TTL, failover, p99 |
| Where is canonical target taken? | External path | Internal path | Proxy rewrite, signed metadata trust |
| How is the body signed? | Raw-body digest | Versioned canonical structured body | Interoperability, streaming, security |
| How is suite migration done? | Server-chosen allowlist | Dual-protocol phase | No downgrade, key grants, test vectors |
| How are secrets stored? | Vault/KMS | HSM key handle | IAM, performance, operational burden |
| How detailed are public auth errors? | Generic 401 | Detailed errors via authenticated management | Credential/nonce oracle, SDK support |
| How are retry side effects handled? | Idempotency key | Status lookup/reconciliation | Unknown outcome after timeout |
| Regional replay guarantee? | Region-bound | Global | Routing, partition, consistency, availability |

No single answer is optimal for every system. However, **mandatory invariants** must not change regardless of choice: no secret leaks, exact key lookup, signed canonical fields, no nonce poisoning, fail closed, independent authorization, and no business execution before authentication.

### Abbreviated ADR Example

~~~text
Decision: HMAC verification at API Gateway
Scope: partner server-to-server payment API
Signing contract: HMAC-REQUEST-V2, versioned canonical raw target
Key lookup: exact key ID from trusted credential registry
Replay: atomic shared store, scope=(credentialId, signedNonce)
Nonce claim: gateway after MAC verified
Internal identity: mTLS + signed assertion with request binding
Authorization: backend principal/tenant/resource policy
Failure policy: generic 401 authn; 503 replay unknown; 403/404 authz
Rollback: cannot restore revoked keys or fail-open nonce behavior
Evidence: conformance vectors, concurrency and failover E2E
~~~

This is an **example ADR**, not representative of a specific deployment. If the backend is allowed to receive direct traffic bypassing the gateway, bypass routes must be protected or HMAC verification moved to the backend.

## 19. Code Model: Which Parts Should Be Separated Into Interfaces?

To translate the concept map into Java 17 / Spring Security code, avoid a `GodFilter` that handles everything from HTTP parsing to Redis, authorities, and business logic:

~~~java
import java.time.Instant;
import java.util.Set;

record HmacEnvelope(
    String keyId,
    String suiteId,
    String timestamp,
    String nonce,
    byte[] receivedSignature
) {}

record TrustedCredential(
    String credentialId,
    String clientId,
    String ownerTenant,
    String signingSuite,
    boolean active,
    Set<String> grants
) {}

enum ReplayOutcome {
    FIRST_USE, ALREADY_USED, UNKNOWN
}

interface CredentialResolver {
    TrustedCredential findExactKeyId(String keyId);
}

interface CanonicalRequestBuilder {
    byte[] build(HttpRequestEvidence request,
                 HmacEnvelope envelope,
                 String signingSuite);
}

interface MacVerifier {
    boolean matches(TrustedCredential credential,
                    byte[] canonicalBytes,
                    byte[] receivedSignature);
}

interface FreshnessValidator {
    boolean withinWindow(String signedTimestamp,
                         Instant observedAt);
}

interface ReplayClaimStore {
    ReplayOutcome claim(String trustedCredentialId,
                        String validatedNonce);
}

interface AuthorizationPolicy {
    boolean permits(TrustedCredential principal,
                    String requestedTenant,
                    String action,
                    String resourceId);
}
~~~

`HttpRequestEvidence` is a **project abstraction** representing method, raw target, bounded signed headers, and raw body/digest extracted from the real HTTP request; it is not a standard Java class. `TrustedCredential.grants` is only an example data model. Never allow a client to pass `TrustedCredential` directly as a trusted source.

### Conceptual Orchestration Flow

~~~text
parseBoundedHttpRequest(request)
  -> parseStrictHmacEnvelope(request)
  -> resolveExactCredential(keyId)
  -> check ACTIVE + allowed suite + audience
  -> serverBuildCanonicalBytes(...)
  -> verify MAC using exact secret
  -> validate timestamp, signed nonce grammar
  -> atomic claim trusted scope + nonce
     FIRST_USE -> create authenticated principal
     ALREADY_USED -> authentication reject
     UNKNOWN -> fail closed / dependency unavailable
  -> authorize principal + tenant + action + resource
  -> execute business with idempotency
~~~

### Non-Negotiable Constraints

- The MAC verifier uses only **the single key selected by exact key ID** and a suite permitted by policy.
- The replay store is called **only after** the MAC matches.
- Do not use `boolean firstUse` if you need to distinguish timeout/`UNKNOWN`.
- Any store/dependency error must be mapped with a typed outcome, never swallowed into success.
- **Authentication result differs from Authorization decision**.
- Do not use `HmacEnvelope` from the request to grant a principal without verification.
- Key material goes through a vault/HSM abstraction; never log or expose `secretBytes`.

## 20. Tracing a Real Request: From HTTP to Final Decision

Suppose partner `partner-a` has been issued key `K4`, signing suite `HMAC-REQUEST-V1`, and permission to create orders for tenant-a.

~~~http
POST /api/hmac/orders?currency=VND HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Client-Id: partner-a
X-Key-Id: partner-a-prod-k004
X-Signing-Suite: hmac-v1-sha256
X-Timestamp: 2026-11-28T04:00:00Z
X-Nonce: 84a9b6c3-764e-40e3-a9b2-154fdb154f79
X-Tenant-Id: tenant-a
X-Signature: <base64-signature>
Idempotency-Key: order-intent-401

{"orderId":"o-401","amount":250000}
~~~

The request above is **illustrative** and has no real MAC. A contract-compliant signer/verifier must specify whether `Idempotency-Key` and `X-Tenant-Id` belong to the signed scope; for sensitive business APIs, bind both **business intent and tenant claim** into the signature or an equivalent reviewed protection mechanism.

### Trace Through 12 Checkpoints

| # | Checkpoint | Decision | If Wrong |
| --- | --- | --- | --- |
| 1 | HTTPS ingress | Peer, route, framing valid | Block before business |
| 2 | Body/header limits | Within size/count limits | 400/413 per contract |
| 3 | Strict HMAC envelope | Single key ID, suite, timestamp, nonce, signature | Reject ambiguous input |
| 4 | Exact credential lookup | K4 ACTIVE, matching owner/environment | Generic authentication failure |
| 5 | Suite policy | Suite allowed by server/route/K4 | Reject; no fallback |
| 6 | Canonical request | Method, raw target, signed fields, body digest match | MAC mismatch |
| 7 | HMAC verification | MAC matches secret of exact key version | Generic 401 |
| 8 | Freshness | Signed timestamp within window | Generic 401 |
| 9 | Replay authority | Atomic claim (trusted scope, N) `FIRST_USE` | 401 replay or 503 `UNKNOWN` |
| 10 | Principal | Identity fetched from trusted registry | Do not create if authn fails |
| 11 | Authorization | Tenant-a + CREATE_ORDER allowed | 403/404 if denied |
| 12 | Business | Has intent already been processed? | Result/idempotency conflict |

R1 passes step 9 with `FIRST_USE`; R2 copying the exact method, target, signed headers, body, timestamp, nonce, and signature **still has a valid MAC**, yet step 9 must return `ALREADY_USED`. R2 must never reach business execution. If the store returns `UNKNOWN`, the server does not know whether the nonce was used: **fail closed** instead of arbitrarily assigning FALSE/TRUE.

### Map of a Request Failing Multiple Conditions

If the body is oversized, the timestamp is expired, the MAC is wrong, and the requested tenant is not granted at the same time, the server **does not need to evaluate every error and return the first detail**. Reject in order of ingress limits, grammar, credential/MAC, freshness/replay, and then authorization. An authn failure must stop immediately and never reach tenant/resource lookup or business execution.

## 21. Anti-Pattern Map: Which Link Broke?

| Anti-Pattern | Missing/Broken Relationship | Consequence |
| --- | --- | --- |
| Sign only the body | Method/URI not bound in HMAC | Endpoint/operation substitution |
| Trust canonical bytes sent by client | Server does not rebuild from raw request | Signature is not bound to actual HTTP |
| Parse then re-serialize JSON when signing raw bytes | Body digest drift | False 401 or parser confusion |
| `Mac.getInstance(userHeader)` | Suite lacks allowlist | Algorithm confusion |
| Try all secrets until one matches | Key ID not exact | Revoked/old key still passes |
| Key REVOKED yet MAC passes | State not checked | Leaked key remains effective |
| Timestamp-only | Missing used-once | Replay within window |
| Unsigned nonce | Nonce not included in MAC | Swap nonce to bypass replay store |
| Claim nonce before MAC | Unverified data recorded | Nonce poisoning |
| `GET nonce` then `SET nonce` | Missing atomic claim | Double-accept under concurrency |
| Local cache per pod | Replay authority not shared | Cross-node replay |
| TTL shorter than signature validity | Nonce state expires too early | Replay before signature expires |
| Redis timeout → success | First-use not proven | Fail-open |
| Trust `X-Tenant-Id` as a grant | Integrity confused with authorization | Cross-tenant exposure |
| Gateway + backend both claim client nonce | Two owners of state | False replay on R1 itself |
| Client retries with exact same signature | Attempt reuses nonce | Continuous 401s or bypass if unguarded |
| Shadow verifier grants principal | Extra acceptance path | Downgrade |
| Log secrets / full signed requests | Proof can be exposed | Compromise/replay |
| Map all exceptions → 401 | Outage treated as bad credential | Masks incident |
| Business duplicate ignored via idempotency | Intent confused with auth evidence | Replay still reaches controller |

**How to use:** when a failure occurs, locate the **broken link** instead of patching symptoms by removing a header from signing, enabling key fallbacks, or wiping the nonce store.

## 22. Diagnostic Map by Status and Internal Signals

~~~mermaid
flowchart TD
    A["HTTP request failed"] --> B{"Public status?"}
    B -->|400/413/415| P["HTTP envelope, signed-header duplication, media/size"]
    B -->|401| C{"Does a positive golden request on same route pass?"}
    C -->|No| D["Key ACTIVE? Signing suite? Canonical bytes? Clock?"]
    C -->|Yes| E["MAC mismatch / freshness / nonce state"]
    B -->|403/404| F["Principal, tenant grants, resource authorization"]
    B -->|409| G["Business idempotency and payload binding"]
    B -->|429| H["Rate limiter + retry placement"]
    B -->|5xx| I["Redis/vault/HSM, proxy status translation"]
    E --> J{"Internal reason?"}
    J -->|REPLAY_DETECTED| K["Retry reuse, double filter, cross-node replay"]
    J -->|SIGNATURE_MISMATCH| L["SDK/gateway canonical URI/header/body/key"]
~~~

| Symptom | Check | What Not to Do |
| --- | --- | --- |
| Always 401 right after key issuance | K4 ACTIVE, suite/route, signer golden vector | Print secrets to logs |
| 401 only after proxy rollout | External/internal target, query/body transform | Randomly try multiple canonical versions |
| R1 passes, R2 gets 401 | Replay claim `ALREADY_USED` | Delete nonce for "easier retries" |
| Both R1 and R2 get 401 | Does the positive control pass? | Assume replay defense is proven |
| Redis timeout yet HTTP 2xx | Fail-open branch | Ignore because of SLO |
| Revoked key still accepted | Policy/cache revision across all regions | Re-enable the key |
| HMAC valid, tenant-b data returned | Authorization and resource scoping | Change hash algorithm |
| Multiple payment rows | Idempotency/outbox and anti-replay | Rely solely on a rate limiter |
| WebFlux heap/direct memory growing | Bounded DataBuffer capture/release | Buffer unboundedly to debug |
| Fails only on HTTP/2 or gzip | Raw target/header/body bytes | Remove body from MAC |

Audits may log **route template**, stage, signing suite enum, trusted request correlation ID, credential policy revision with ACLs, and internal reason. Never put raw secrets, MACs, signatures, bodies, nonces, queries containing tokens, or key/tenant/client IDs into high-cardinality metric labels.

## 23. Java 17: Tying the HMAC Formula to a Primitive Helper

The snippet below **only** illustrates MAC calculation, wire encoding validation, and MAC byte comparison; it is **not a complete HTTP authenticator**.

~~~java
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.Base64;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

final class HmacSha256Primitive {
    private HmacSha256Primitive() {}

    static byte[] sign(byte[] secret, byte[] bytes) {
        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(
                secret, "HmacSHA256"));
            return mac.doFinal(bytes);
        } catch (GeneralSecurityException ex) {
            throw new IllegalStateException(
                "hmac_runtime_unavailable", ex);
        }
    }

    static boolean matches(
            byte[] secret,
            byte[] serverCanonicalBytes,
            String receivedBase64) {
        byte[] supplied;
        try {
            supplied = Base64.getDecoder().decode(receivedBase64);
        } catch (IllegalArgumentException ex) {
            return false;
        }
        if (supplied.length != 32) return false;

        // In this profile: canonical padded RFC4648 Base64.
        if (!Base64.getEncoder().encodeToString(supplied)
                .equals(receivedBase64)) {
            return false;
        }

        byte[] expected = sign(secret, serverCanonicalBytes);
        return MessageDigest.isEqual(expected, supplied);
    }
}
~~~

Conditions for using this helper properly:

- `serverCanonicalBytes` must be built by the server from the real HTTP request per versioned contract, never trusting a canonical string submitted by the client.
- `secret` is obtained after exact key ID lookup / credential state / suite policy, and never logged.
- `Mac` is mutable; do not share an instance across threads.
- Runtime/provider failures must fail closed, never falling back to a weak algorithm.
- The helper does not perform timestamp, nonce, authorization, principal, or body size checks.
- For non-exportable HSM keys, use a provider/key-handle API instead of forcing raw `byte[]` export.

### Public Known-Answer Vector

With `key=20 bytes 0x0b` and ASCII message `Hi There`, expected HMAC-SHA256 hex:

~~~text
b0344c61d8db38535ca8afceaf0bf12b881dc200c9833da726e9376c2e32cff7
~~~

This is a **primitive** test, not an HTTP signed request vector. The HTTP contract must have expected canonical UTF-8 bytes and a MAC independently computed from another signer implementation.

## 24. JUnit 5: Testing Each Link With Evidence

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.nio.charset.StandardCharsets;
import java.util.HexFormat;
import org.junit.jupiter.api.Test;

class HmacConceptMapTest {
    @Test
    void knownAnswerMatchesHmacSha256() {
        byte[] key = new byte[20];
        java.util.Arrays.fill(key, (byte) 0x0b);
        byte[] data = "Hi There"
            .getBytes(StandardCharsets.US_ASCII);

        byte[] mac = HmacSha256Primitive.sign(key, data);
        assertEquals(
            "b0344c61d8db38535ca8afceaf0bf12b881dc200c9833da726e9376c2e32cff7",
            HexFormat.of().formatHex(mac));
    }

    @Test
    void tamperCanonicalBytesBreaksSignature() {
        byte[] key = "test-key-only"
            .getBytes(StandardCharsets.UTF_8);
        byte[] source = "POST\n/api/orders\n{}"
            .getBytes(StandardCharsets.UTF_8);
        byte[] tampered = "POST\n/api/payments\n{}"
            .getBytes(StandardCharsets.UTF_8);
        String signature =
            java.util.Base64.getEncoder().encodeToString(
                HmacSha256Primitive.sign(key, source));

        assertTrue(HmacSha256Primitive.matches(
            key, source, signature));
        assertFalse(HmacSha256Primitive.matches(
            key, tampered, signature));
    }

    @Test
    void malformedSignatureEncodingIsRejected() {
        byte[] key = "test-key-only".getBytes(
            StandardCharsets.UTF_8);
        assertFalse(HmacSha256Primitive.matches(
            key, new byte[0], "!not-base64!"));
    }
}
~~~

The tests above prove **primitive and byte integrity**, not replay or tenant permissions. To verify those two links, use a fake `Clock` + nonce store in unit tests, real Redis in integration tests, and the Spring Security filter chain in end-to-end tests.

### Essential 3-Test Suite

~~~text
POS-1:
  K4 ACTIVE, valid MAC, valid timestamp, fresh nonce N1.
  -> FIRST_USE, authenticated principal from registry.

REPLAY-2:
  Resend exact POS-1 within timestamp window.
  -> ALREADY_USED, no second business side effect.

POISON-3:
  Send invalid MAC with fresh nonce N3.
  -> Authentication reject, nonce claim count = 0.
  Then send valid MAC with N3.
  -> FIRST_USE, no nonce poisoning.
~~~

To prove distributed protection, run 100 concurrent copies across multiple pods/gateways and inject faults for Redis timeout, lost ACK, and failover. A fake `ConcurrentHashMap` in the same JVM does not prove multi-region consistency.

## 25. 50-Link Matrix for Review and Testing

| ID | Link | Assertion |
| --- | --- | --- |
| MAP-01 | CSPRNG → secret | Key entropy/length policy met |
| MAP-02 | Key ID → registry | Exact credential lookup |
| MAP-03 | Registry → principal | Identity not taken from self-declared headers |
| MAP-04 | Key state → authentication | REVOKED does not pass even with valid MAC |
| MAP-05 | Credential → signing suite | Ungranted suite rejected |
| MAP-06 | Runtime → capability | Provider present ≠ allowed by policy |
| MAP-07 | Method → MAC | Changing method causes mismatch |
| MAP-08 | URI/query → MAC | Changing raw target causes mismatch |
| MAP-09 | Signed headers → MAC | Tampering detected |
| MAP-10 | Raw body → digest | Byte change alters digest |
| MAP-11 | Digest → canonical | Actual body hash included in signed bytes |
| MAP-12 | Suite selector → MAC | Header tampering cannot downgrade |
| MAP-13 | Key ID → MAC | Changing K4→K3 does not fall back |
| MAP-14 | Timestamp → MAC | Changing timestamp keeping MAC rejects |
| MAP-15 | Nonce → MAC | Changing nonce keeping MAC rejects |
| MAP-16 | UTF-8/LF → canonical | Client/server golden bytes parity |
| MAP-17 | JSON bytes → body digest | Whitespace changes digest per contract |
| MAP-18 | Header duplicates → parser | Reject ambiguity |
| MAP-19 | Body limit → parser | 413; never hash truncated body |
| MAP-20 | Signature Base64 → MAC bytes | Reject malformed/wrong length |
| MAP-21 | MAC compare → authn | Signature mismatch yields no principal |
| MAP-22 | Clock → freshness | ±window boundaries match contract |
| MAP-23 | Client nonce → attempt | Fresh nonce per attempt |
| MAP-24 | Bad MAC → nonce store | Claim calls = 0 |
| MAP-25 | First-use → authn | R1 claims exactly once |
| MAP-26 | Same proof → replay | R2 rejected within window |
| MAP-27 | Concurrent claims → atomicity | 100 copies yield only 1 FIRST_USE |
| MAP-28 | TTL → signature lifetime | Nonce record does not expire early |
| MAP-29 | Store outage → fail closed | UNKNOWN never becomes success |
| MAP-30 | Multiple pods → nonce authority | R2 via node B still rejected |
| MAP-31 | Regions → consistency | Matches stated security guarantee |
| MAP-32 | Gateway → canonical target | External/internal contract honored |
| MAP-33 | Gateway → internal identity | Spoofed forwarded headers untrusted |
| MAP-34 | Backend ingress → trust | Cannot bypass gateway HMAC |
| MAP-35 | WebFlux chunks → digest | Chunk segmentation does not alter hash |
| MAP-36 | WebFlux cancel → resource | DataBuffer released, no early claim |
| MAP-37 | Servlet filter → controller | Raw body replayed accurately |
| MAP-38 | Filter dispatch → nonce | No double-claim on request |
| MAP-39 | Principal → tenant grant | Cross-tenant denied 403/404 |
| MAP-40 | Signed tenant → integrity | Tampered tenant fails MAC |
| MAP-41 | New nonce → same intent | Idempotency prevents duplicate business action |
| MAP-42 | Old nonce → replay | Never reaches domain handler |
| MAP-43 | Key rotation → exact version | K4 does not try K3 |
| MAP-44 | Revoke → propagation | Every node rejects revoked key |
| MAP-45 | Suite migration → policy | No OR-ing verifiers or downgrades |
| MAP-46 | Public error → privacy | No expected MAC/key existence leaked |
| MAP-47 | Redis UNKNOWN → response | 503, not masked as 401/2xx |
| MAP-48 | Authorization deny → response | 403/404, not authn 401 |
| MAP-49 | Monitoring → safe metadata | No secrets/high-cardinality labels |
| MAP-50 | Incident → recovery | Revoke/rotate, probes, no stale accept |

**Positive control matters more than test count:** before sending negative requests, the same key/route/clock must have R1 genuinely pass. If both R1 and R2 return 401 because the gateway rewrote the path, you cannot conclude the replay guard works.

## 26. Case Study Exercise: Find the Broken Nodes on the Map

A Spring Boot 3 system has the following characteristics:

~~~text
Key K4 ACTIVE for partner-a, tenant-a
Gateway: /public/payments -> /internal/payments
Gateway trusts X-Authenticated-Client from client request
Backend verifier signs internal path instead of external
Verifier has ±5 minute timestamp, but checks only nonce format
Business trusts X-Tenant-Id as effective tenant
Retry SDK resends exact same nonce/signature
Redis outage -> local in-memory fallback
Rotation overwrites new secret onto the same key ID K4
~~~

Identify the broken nodes and explain:

1. Why must the external/internal target be locked in the canonical contract?
2. How does a gateway identity header need trusted assertion/mTLS?
3. Does a valid HMAC prove the request has not been used before?
4. How does valid nonce format differ from atomic first-use?
5. Why does a signed tenant header not grant tenant permission?
6. What risk does a client retrying with the same nonce pose?
7. Does a local fallback preserve global replay guarantees?
8. How does rotating on the same key ID make verifier/key lifecycle ambiguous?
9. If Redis returns `UNKNOWN`, how should fail-closed and response classification work?
10. Which test suite proves a replayed request causes no second business side effect?
11. If the secret is leaked, is anti-replay sufficient to replace revocation?
12. Why does a MAC helper unit test not prove end-to-end Spring Security safety?

**Solution direction:** versioned canonical raw-target contract, exact key lookup, shared atomic replay authority, MAC-first claim, independent tenant authorization, fresh nonce + same idempotency key on retries, revoke/rotate with new key ID, fail closed, golden vectors, and E2E tests through the gateway. Never fix by "trying multiple paths/secrets until the signature matches."

## 27. Self-Check Questions by Relationship

### Fundamentals Group

1. In what guarantees does HMAC differ from a SHA-256 digest and TLS?
2. Why does shared-secret HMAC not provide non-repudiation?
3. How does a Base64 signature differ from the raw secret?
4. Why might client and server compute different tags even with the same K and `HmacSHA256`?
5. How does a client-sent key ID differ from an authenticated principal?
6. Does runtime support for suite V2 mean every credential is allowed to use V2?

### Systems Group

7. Which fields should a canonical request for a payment API sign, and why?
8. How do timestamp, nonce, TTL, and atomic claim complement each other?
9. What attack does claiming a nonce before MAC verification enable?
10. When Gateway A verifies HMAC, through what mechanism does the backend trust the identity?
11. When V1 and V2 coexist, why not try `v1.verify || v2.verify`?
12. When Redis failover loses a write, does `SET NX` alone guarantee global at-most-once?

### Operations Group

13. Do both R1 and R2 returning 401 prove replay protection?
14. How does Redis `UNKNOWN` differ semantically from nonce `ALREADY_USED`?
15. When HMAC passes but tenant is denied, which layer is responsible?
16. What should a business intent retry preserve and what should it change?
17. How must a revoked key still accepted on one node be handled?
18. When 401s happen only on a new gateway, what data should be collected?
19. Should a 503 auth dependency failure be disguised as a 401 to be "more secure"?
20. What should logs contain to debug without becoming a replay source?

**Self-grading rubric:** a strong answer must identify the **decision owner**, **trust boundary**, **failure mode**, and **verification test**, rather than merely saying "turn on Redis" or "add Spring Security."

## 28. Summary Checklist and Takeaway Map

### Protocol and Cryptography

- [ ] Fixed suite/version with a clear canonical contract; never select algorithms arbitrarily from HTTP.
- [ ] Method, raw URI/query, signed headers/body digest, and critical metadata are bound by HMAC.
- [ ] Client/server have golden canonical bytes, encoding, and MAC vectors.
- [ ] Proxy rewrites/content encoding do not cause the verifier to use wrong signed bytes.
- [ ] HMAC is not confused with encryption, anti-replay, or authorization.
- [ ] Key ID maps to one exact credential/version; no fallback keys/suites.

### Keys and Replay Protection

- [ ] Secrets are generated by CSPRNG and kept in vault/KMS/HSM with least privilege.
- [ ] Credential ACTIVE/REVOKED/expired/owner/tenant/suite policy is checked.
- [ ] Timestamp/nonce are **signed** and use proper window/grammar.
- [ ] Nonce claim is atomic after valid MAC, avoiding nonce poisoning.
- [ ] Replay scope comes from trusted identity; TTL covers full signature lifetime.
- [ ] Store outage/`UNKNOWN` → fail closed; multi-node/region/failover tested.
- [ ] Principal is created only after authenticated first-use; tenant/action/resource authorization is independent.

### Spring, Gateway, Operations

- [ ] MVC/WebFlux filter chain covers exact routes, with no double filter or unprotected fallback.
- [ ] Body capture is bounded; Servlet body replay and WebFlux `DataBuffer` lifecycle are sound.
- [ ] Gateway/backend have explicit trust boundaries and internal identity assertions.
- [ ] Only one authoritative place claims the client nonce.
- [ ] HTTP errors distinguish authn 401, authz 403/404, business 409, and dependency 503.
- [ ] SDK retries use a fresh nonce/signature and the old business idempotency key for the same intent.
- [ ] Key rotation/revocation, suite migration, and policy caches do not open downgrades.
- [ ] Audits/metrics do not leak secrets, raw signatures, nonces/bodies, or dynamic labels.
- [ ] On-call/runbooks exist for replay breaches, revoked-key acceptance, and dependency failures.

### Testing Evidence

- [ ] Known-answer HMAC tests and golden canonical vectors PASS.
- [ ] Valid R1 passes via production-like path; R2 exact replay is rejected within window.
- [ ] Bad MAC does not claim nonce; valid MAC with same nonce remains first-use.
- [ ] Multi-node concurrency yields only one `FIRST_USE` within the protected scope.
- [ ] Auth dependency `UNKNOWN` creates no principal or business side effect.
- [ ] Valid HMAC with unauthorized tenant is denied per policy.
- [ ] Revoked key, disallowed suite, and identity-header spoofing are blocked.
- [ ] Tests verify stage/internal reason/nonce state/context/side effects, not just HTTP status.

### 10-Core-Nodes Map

~~~mermaid
flowchart TD
    A["1. Workload + shared secret"]
    B["2. Canonical HTTP request contract"]
    C["3. HMAC on exact bytes"]
    D["4. Credential state + suite policy"]
    E["5. Signed timestamp freshness"]
    F["6. Signed nonce + atomic replay claim"]
    G["7. Authenticated principal"]
    H["8. Tenant/action/resource authorization"]
    I["9. Business idempotency"]
    J["10. Gateway, tests, monitoring, rotation"]
    A --> B --> C --> D --> E --> F --> G --> H --> I
    J -. "Operate and protect" .-> D
    J -. "Test" .-> F
    J -. "Observe" .-> H
~~~

**Conclusion:** HMAC protects the **signed bytes**; the credential registry decides **who owns the key and whether it is still allowed**; timestamp + nonce answer **whether the request is fresh and unused**; Spring Security establishes the **authenticated principal**; authorization answers **what the principal may do**; idempotency answers **whether the business intent has already completed**. Gateways, testing, and operations must preserve every link across instances, regions, and releases.

When encountering a real bug, locate the corresponding node, identify which input was trusted prior to verification, which decision failed open, and which test proves the state. That is how to use the **HMAC authentication concept map** as an architecture review tool, not just a glossary cheat sheet.
