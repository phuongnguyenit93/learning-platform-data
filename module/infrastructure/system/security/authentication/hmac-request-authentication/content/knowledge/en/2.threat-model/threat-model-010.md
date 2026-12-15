# Trust Boundary Assumptions in the HMAC Request Authentication Threat Model

## Learning Objectives

After this lesson, you can:

- Identify **trust boundaries** along the path of an HTTP request from client, through reverse proxy/API gateway, to verifier and application.
- Distinguish **security assumptions**, **properties genuinely guaranteed by HMAC**, and **items that must be verified via configuration or testing**.
- Recognize when untrusted data (headers, URI, body, `clientId`, `keyId`) transitions into an **authenticated identity**.
- Analyze the risks of an exposed secret, inconsistent canonical requests, gateway request mutations, non-atomic nonce stores, and backends trusting spoofed headers.
- Design defenses at each boundary, including TLS, key management, replay protection, key rotation, and independent authorization.

> **Scope:** This lesson belongs to the **Threat Model** chapter of module `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION`. Examples use HMAC-SHA256 with a shared secret and a canonical request covering method, URI, headers/body per signing contract. The specific example contract is illustrative only; each system must explicitly define its own contract version.

## 1. What Is a Trust Boundary in an HMAC System?

A **trust boundary** is the point where data or operations cross from a domain with one security assurance level to another. Crossing an internal network, a process, an API gateway, a secret store, or a tenant can all cross a trust boundary. A call sitting “inside a VPC” or running “behind a gateway” does not automatically become trustworthy.

In HMAC HTTP authentication, three distinct stages must be separated:

1. **Before verification:** every byte arriving from the client or network—including `X-Client-Id`, `X-Key-Id`, `X-Timestamp`, `X-Nonce`, and `X-Signature`—is **untrusted input**.
2. **After HMAC and companion checks:** the verifier can confirm the request was created by **a party capable of using the matching key**, that signed fields match the contract, and that the request satisfies timestamp/nonce policies. This outcome is only a bounded assertion.
3. **After authorization:** only then does the application decide whether the authenticated identity has permission to perform that action on the **specific resource/tenant**.

The boundary between (1) and (2) is where the **authentication context** is established (e.g., `principal = partner-17`). The boundary between (2) and (3) is where the application enforces **authorization**. Conflating the two causes bugs like “valid signature means allowed to operate on someone else's account.”

### A Typical Boundary Diagram

```mermaid
flowchart LR
    C["Client / partner<br/>Holds its own secret"]
    I["Internet / transit network"]
    G["Public ingress<br/>TLS termination / reverse proxy"]
    V["HMAC verifier<br/>Canonicalize, compare signature, check replay"]
    A["Backend<br/>Authorization and business logic"]
    K[("Secret store<br/>Keys by clientId + keyId")]
    N[("Nonce store<br/>Atomic insert + TTL")]

    C -->|"B1: Untrusted request"| I
    I -->|"B2: TLS + request bytes"| G
    G -->|"B3: Controlled internal hop"| V
    V -->|"B4: Authenticated principal"| A
    V <-->|"B5: Scoped key lookup"| K
    V <-->|"B6: Atomic nonce write"| N
```

Labels B1–B6 name **the boundaries to examine**, not implying either side of any network is inherently safe. If the verifier sits inside the gateway, B3 is a logical boundary inside the gateway. If the gateway merely forwards requests and the verifier runs on the backend, B3 is a real service-to-service connection that must be protected.

## 2. Assets, Threat Actors, and Attacker Capabilities

To state trust assumptions accurately, identify **what is being protected** before discussing technology.

| Asset / Property | What Must Be Preserved | Consequence if Lost |
|---|---|---|
| Shared secret `K` | Confidentiality, isolation per client/tenant/environment; revocable | Anyone obtaining `K` can forge new valid signatures |
| Canonical request contract | Identical interpretation of method, URI, headers, body before/after proxy | One meaning signed, another executed; verification bugs or bypasses |
| Authenticated identity `principal` | Never assigned from untrusted headers; matches key owner | Client or tenant impersonation |
| Replay state `(clientId, nonce)` | Consistency, atomic operations, adequate retention | Replaying fund-transfer/order-creation requests |
| Business permissions | Only the appropriate principal can act on matching resources | Accessing or modifying another tenant's data |
| Audit, clocks, key status | Traceability, time synchronization, blocking revoked keys | Attacks go undetected; expired requests/revoked keys accepted |

Threat actors may be external internet users, an untrusted partner integration, an attacker who compromised a client, personnel with access to logs/secrets, or a misconfigured proxy/backend component. Never assume attackers send only well-formed requests.

A **realistic attacker model** for a public API should allow the attacker to:

- Craft arbitrary methods, paths, queries, headers, bodies, timestamps, nonces, key IDs, and signatures; send duplicate headers or unusual URL encodings.
- Replay any observed request whenever possible; send concurrent copies to multiple replicas.
- Control **one** legitimate client account and know **that client's own key**, attempting to access another tenant's data.
- Exploit request-handling differences across CDN, reverse proxy, HTTP libraries, verifier, and backend.
- Generate high load, probe nonexistent key IDs, or try filling the nonce store.

Depending on system scope, the attacker may also have compromised a secret. In that case, the rational goal is **containing blast radius and revoking the key**, rather than claiming HMAC still stops forgery.

## 3. What HMAC Actually Guarantees — and What It Does Not

Given a sufficiently strong `K`, proper algorithm, and consistent canonical request:

- A valid signature proves the HMAC creator **had access to a key** accepted by the verifier.
- The **bytes/fields present in the signed string** are bound to the signature; modifying any signed part typically causes verification to fail.
- The signature itself **does not encrypt** the body, does not protect confidentiality in transit, does not prove a request is “fresh” without timestamp/nonce, and does not grant permission to execute operations.
- Because both client and verifier hold `K`, an HMAC signature **does not uniquely prove who signed** (no asymmetric non-repudiation).
- HMAC does not prove the request was handled properly downstream of the verifier. The hop from verifier to backend is another boundary.

One assumption requiring verification is: **every field influencing security/business decisions falls within signing coverage**. If the API authorizes using `X-Tenant-Id` while the verifier neither signs it nor matches it against the authenticated principal, an attacker can alter `X-Tenant-Id` after signing.

## 4. Mapping Assumptions Across Trust Boundaries

The table below frames each boundary as a **specific assumption that can fail**, naming concrete evidence needed instead of vague claims like “internal network is trusted.”

| Boundary | Conditionally Accepted Assumption | How to Prove / Control | If Assumption Fails |
|---|---|---|---|
| **B1 — Client / runtime** | Secret is unexposed; right key used for right client and environment | Secret manager, least privilege, audits, no logging/committing, revocation process | Anyone holding key signs arbitrary requests in that scope |
| **B2 — Public network → ingress** | TLS terminates at the right protected endpoint; ingress bounds malformed requests and sizes | HTTPS, TLS config, cert checks, body/header size limits, rate limits | Data eavesdropping, request tampering, resource abuse |
| **B3 — Ingress → verifier** | Bytes verified correspond semantically to the request backend processes; hop cannot be spoofed | Clear canonical contract, rewrite tests, mTLS/ACLs on hop, trusted proxy list | Path A signed while path B runs; identity headers injected |
| **B4 — Verifier → backend** | Principal and signed data are not client-injected or altered in flight; backend verifies context source | Strip/overwrite identity headers at ingress, trusted link, block direct backend calls, separate authz | Backend trusts spoofed identity or skips tenant checks |
| **B5 — Verifier → key store** | Key lookup picks exact secret by client, key ID, and environment; rotation/revocation propagates promptly | ACLs, encryption, version identifiers, no cross-key trial loops, cache invalidation | Tenant A's key accepted for tenant B; revoked key still accepted |
| **B6 — Verifier → nonce store** | All verifiers see the same replay state; “insert if absent” is atomic | Shared store, `SET NX`/conditional insert, sufficient TTL, store error policy | Two replicas accept the same nonce; replays execute |

**Rule for reading the table:** the “Assumption” column states a condition of the model, **not proof** that it holds in your system. Only when matching controls and test results exist may architectural decisions rely on that assumption.

## 5. Trust Boundary of Identity and Shared Keys

### 5.1. `clientId` and `keyId` Begin as Lookup Inputs Only

Example request:

```http
POST /v1/payments HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Client-Id: merchant-A
X-Key-Id: key-2026-11
X-Timestamp: 1795830000
X-Nonce: cba48d23b1954fd3b07c4e089bb54ee5
X-Signature: <base64url-hmac>

{"merchantId":"merchant-A","amount":100000}
```

Any client can send these headers. The verifier **must not trust** that `X-Client-Id: merchant-A` proves the caller is merchant A. This data only identifies a candidate key after syntax and input-bounds validation.

A key record might look logically like:

```text
(clientId=merchant-A, keyId=key-2026-11, env=production)
    -> secretRef, state=ACTIVE, permissionsRef, notAfter
```

The verifier uses the exact key belonging to that tuple to check HMAC over a **canonical request that includes both client ID and key ID**. Only on success does it establish principal `merchant-A`. Never include fallback paths like “if key missing, try default key” or “try every key until one signature matches.”

**Core assumption:** each client/tenant uses isolated keys. If all tenants share one global secret, anyone holding that global secret can impersonate any tenant by changing `clientId`; that choice dramatically widens incident blast radius.

### 5.2. Management and Secret Distribution Boundary

When provisioning or rotating keys, another boundary appears: **control plane** (creating/managing/revoking keys) → **data plane** (processes signing or verifying requests).

Questions the threat model must answer:

- Who can create or view secrets; do humans ever need to see raw secrets?
- Over what channel are keys provisioned, and to which client, environment, and usage scopes are they bound?
- Who can change `ACTIVE`, `VERIFY_ONLY`, `DISABLED` states? How fast do state changes reach verifier caches?
- Can one client swap `keyId` to trick the verifier into using another tenant's key? If so, that is an authorization mapping bug.
- Can backups, crash dumps, logs, or test environments expose production keys?

**Key rotation provides no security if verifiers keep accepting revoked keys indefinitely** due to caches lacking invalidation or expiry.

## 6. Trust Boundary Between Canonical Request and Executed Request

This boundary is especially critical in systems with proxies/gateways. Suppose the client signs:

```text
POST
/v1/orders?tenant=A
host:api.example.test
x-client-id:merchant-A
x-timestamp:1795830000
x-nonce:cba48d23b1954fd3b07c4e089bb54ee5
body-sha256:<digest-of-original-body>
```

This is a format example only (not a universal standard). Verifier and client must agree on byte encoding, line ordering, LF delimiters, URI/header normalization, body hashing, and signing contract version.

Risks arise if:

- A proxy strips an `/api` prefix, collapses `//`, decodes `%2F`, reorders query parameters, or adds headers used by the backend for authorization.
- The verifier signs/hashes one body while the backend receives a body parsed and re-serialized, decompressed, or transformed.
- The verifier reads the first header value while the backend reads the last value when two `X-Tenant-Id` headers are sent.
- The gateway trusts a client-supplied `X-Forwarded-Host`, diverging the signed host from the routed host.
- The verifier signs `GET /resources?id=1` yet the backend selects the resource from an unsigned field such as `X-Resource-Id`.

**Invariant to maintain:** the backend must execute operations based solely on the exact information validated by the verifier and subjected to appropriate policy checks. Any intentional transformation must follow deterministic rules inside the trusted domain without altering the security semantics of signed fields.

### Two Common Design Patterns

**Option A — Verify at ingress prior to rewriting.** The gateway verifies using the exact request-target and body received from the client per signing contract; it then attaches a trusted identity context and forwards over a protected internal channel. This option must prevent unauthorized alterations **after** verification and ensure the backend cannot be reached directly, bypassing the gateway.

**Option B — Verify at the backend behind the gateway.** The gateway must forward signed components intact or transmit a protected, trusted canonical representation. Headers like `Forwarded`/`X-Original-URI` may be trusted only when generated and overwritten by an authorized proxy; the backend must prevent clients from injecting same-named headers.

Neither option is inherently safe by default. The threat model must explicitly document **verification point, rewrite point, and how the segment between them is protected**.

## 7. Replay Across Time Boundaries and Replicas

HMAC verifies content, yet a valid request's signature remains valid if an attacker resends the exact request. Anti-replay rests on additional assumptions:

1. `timestamp` and `nonce` **are signed**, strictly formatted, and scoped to client/key per contract.
2. Client and server clocks stay close enough for the acceptance window, e.g., `±300s` (policy-dependent value).
3. Nonces are sufficiently unpredictable and checked in a **shared store** across every replica handling the principal's requests.
4. Once HMAC validates, the system records the nonce via **atomic insert-if-absent**; duplicate requests are blocked.
5. Nonce TTL covers the *entire period requests with that timestamp remain valid*, including clock skew and earliest receipt; too-short TTLs allow replays within the valid window.
6. When the nonce store is unavailable, sensitive endpoints must have an explicit failure policy; **fail closed** (rejecting rather than skipping replay checks) is the safe default.

### Race Between Two Verifiers

```mermaid
sequenceDiagram
    participant X as Attacker / Client
    participant V1 as Verifier 1
    participant V2 as Verifier 2
    participant N as Shared nonce store
    X->>V1: Valid request, nonce=N
    X->>V2: Replayed request, nonce=N
    V1->>V1: HMAC valid
    V2->>V2: HMAC valid
    V1->>N: insert-if-absent(clientId, N)
    V2->>N: insert-if-absent(clientId, N)
    N-->>V1: inserted = true
    N-->>V2: inserted = false
    Note over V1,V2: Only one request proceeds
```

If each verifier writes only to local memory, or the app splits “`GET` then `SET`” into two non-atomic steps, **both requests can be accepted**.

Replay protection also does not replace **idempotency**. A legitimate client sending a new request with a new nonce after a timeout can still create two transactions. Therefore, order- or payment-creating APIs need dedicated idempotency; any `Idempotency-Key` must be bound by signature or trusted context.

## 8. Trust Boundary Between Authentication and Authorization

From the application's perspective:

```text
Untrusted request headers
   |
   v
[HMAC verifier + replay policy]
   |
   | Principal=merchant-A (authenticated)
   v
[Authorization: method, path, tenant, object, scope]
   |
   | Permitted on specific resource
   v
[Business handler]
```

**Illustrative example:** `merchant-A` holds a valid key and sends `POST /v1/merchants/merchant-B/refunds`, properly signing URI and body with A's key. The signature validates because the sender truly holds key A. Yet the action touches merchant B, so the **backend must reject it** based on principal–tenant–resource relationships. Treating logic as “valid signature ⇒ allow refund” is an authorization flaw, not an HMAC flaw.

Likewise, headers like `X-Authenticated-User` or `X-Tenant-Id` supplied by clients do not become trustworthy once a signature passes: a header may fall outside signing coverage, or even if signed, the client could populate arbitrary values. The backend must read the principal from the **protected verifier result** and independently validate every business target.

When a gateway injects identity into an internal header, you must:

- Strip or overwrite same-named internal headers from incoming public-boundary requests.
- Restrict the backend to accept connections solely from authorized proxies/verifiers (ACLs, mTLS, service tokens, or equivalent).
- Block clients from calling internal endpoints directly or fabricating authentication contexts.
- Clarify where the backend checks permissions, including asynchronous/event flows spawned downstream of the request.

## 9. Two Illustrative Attack Chains

### Scenario 1 — Valid Signature Crossing Tenant Boundaries

**Setup:** An API accepts `X-Client-Id`, request HMAC, and `X-Tenant-Id`. The backend reads the target tenant from `X-Tenant-Id`, while the verifier checks only `clientId` against the secret.

1. The attacker legitimately owns client `merchant-A` and knows A's secret.
2. The attacker signs a request with `clientId=merchant-A` while setting `X-Tenant-Id: merchant-B`.
3. The verifier validates the signature and returns success for `merchant-A`.
4. The backend directly trusts `X-Tenant-Id` to select tenant B's resources without matching principal to tenant.

**Broken boundary:** authenticated identity is confused with resource permission; the backend trusts client-chosen business inputs.

**Fix:** the backend must match the authenticated principal against resource owner/tenant and check action scopes; all routing/authorization headers must follow the signing contract and trust policy, not mere signature validity.

### Scenario 2 — Replay Passing Across Two Replicas

**Setup:** Each verifier runs in a separate pod and keeps seen nonces in RAM.

1. A validly signed payment request arrives via the load balancer at pod 1.
2. The attacker resends the exact request inside the timestamp window; the load balancer routes it to pod 2.
3. Pod 2 has never seen that nonce, so it accepts the request despite identical signature and nonce.

**Broken boundary:** the system assumed every replica observed the same spent-nonce state, whereas caches were actually process-local.

**Fix:** use a shared nonce store with atomic insert-if-absent and appropriate retention; add business idempotency to handle retries and prevent duplicate payments/orders.

## 10. Turning Assumptions into Testable Design Requirements

A trust boundary diagram is useful only when each assumption translates into a test with **observable outcomes**.

| Assumption / Invariant | Test or Evidence | Expectation |
|---|---|---|
| Cannot impersonate another client via header alone | Sign with A's key, swap `clientId` or `keyId` to B | Verifier rejects; never tries cross-tenant keys |
| Signing contract covers the action | Mutate method, path, meaningful query, signed host, body, or signed header | Signature rejected; signed action matches executed action |
| No parser ambiguity through proxy | Send duplicate headers, URIs with `%2F`, `+`, repeated query params, different JSON bytes | Reject or canonicalize identically per contract |
| Internal identity cannot be spoofed | Client sends `X-Authenticated-Principal`; attempt direct backend call | Header stripped/overwritten; backend rejects spoofed context |
| TLS/internal hops are protected | Inspect ingress TLS, routing, verifier–backend links, ACLs/mTLS | No path reaches backend bypassing verifier |
| Nonce is global and atomic | Send same nonce concurrently to two replicas; simulate nonce store failure | At most one request passes; fails closed on store error |
| Clocks and time bounds are sound | Too-old/too-future timestamps, malformed timestamps | Rejected before business processing |
| Key rotation preserves isolation | Sign with old key while valid; after `DISABLED`; try another client's key | Only active keys matching exact owner verify |
| Backend authorizes independently | Valid signature for principal A requesting B's resource | HMAC passes, authorization denies |
| Audit does not leak data | Inspect logs, traces, error responses, crash dumps, metrics | No secrets or sensitive data outside policy |

Beyond integration tests, monitor **live runtime**: signature mismatch rates per proxy route, clock skew, nonce collisions, usage rate of old key IDs, and secret lookup failures. These metrics detect broken assumptions in production. Never log raw secrets or sensitive bodies to debug HMAC.

### Template for Documenting an Assumption in the Threat Model

```yaml
id: TB-03
boundary: "Ingress -> HMAC verifier"
assumption: "Verifier and backend share identical method, URI, header, and body semantics"
threat: "Proxy path or header rewrite causes canonical request mismatch"
control:
  - "Versioned canonical request contract"
  - "Preserve signed fields or transform under a trusted contract"
  - "Reject duplicate headers and ambiguous values"
evidence:
  - "Integration tests executed through production-like gateway"
  - "Reviewed ingress and route configurations"
owner: "API platform + service team"
failure_policy: "Reject request when a valid canonical form cannot be built"
```

This template is a **documentation schema**, not runnable configuration. Each assumption should have an owner, tests, evidence storage, and a failure policy when guarantees cannot be met.

## 11. Assumptions Frequently Wrong in Implementation

**“With HTTPS, all headers at the backend are trustworthy.”** HTTPS protects one hop between TLS endpoints. When TLS terminates at a gateway, a new hop begins; client-supplied headers do not automatically become gateway-authenticated headers.

**“Inside the internal network, authentication between gateway and backend can be skipped.”** If the backend can be called directly or internal headers spoofed, the HMAC verifier is bypassed entirely. Enforce access paths and service identity authentication.

**“A valid signature proves the user intended that action.”** HMAC proves authority to use a shared secret for the signed message, not personal intent, non-repudiation, or action authorization.

**“Having a timestamp already prevents replay.”** Within the time window, the same request can be resent repeatedly. A shared nonce state or equivalent anti-replay mechanism is required.

**“Changing key ID completes key rotation.”** Rotation must also address provisioning new secrets, old key states, transition windows, cache invalidation, emergency revocation, and audits.

**“Since the verifier signs the body, the backend definitely processes that exact body.”** This holds only when there is an explicit contract on hashed bytes and per-hop transforms, and the backend consumes no unverified extra data.

## 12. Exercise: Drawing Trust Boundaries for a Multi-Tenant System

An e-commerce platform exposes `POST /v1/orders`. Three partners `partner-A`, `partner-B`, and `partner-C` send requests through a CDN, reverse proxy, and gateway; the gateway forwards to two `order-service` replicas. Each partner has a `clientId` and one or two HMAC key versions. `order-service` uses Redis to check nonces and checks order creation permissions per tenant.

Build a **minimal threat model** by:

1. Diagramming trust domains: client, Internet, CDN, reverse proxy, gateway/verifier, Redis nonces, secret store, and backend.
2. Specifying where TLS terminates, where request-target can change, where HMAC is verified, where principal is established, and where tenant authorization runs.
3. Listing at least **six testable assumptions** along with scenarios that break each assumption.
4. Designing tests when partner A signs a request targeting tenant B; two requests with the same nonce arrive concurrently; the proxy alters `Host` or path; an old key is disabled mid-rotation.
5. Deciding policy when Redis is unavailable and when one partner's secret leaks; describing impact on the remaining partners.

**Self-assessment criteria:** A passing answer must show **which data remains untrusted at each point**, conditions required to transition from “unauthenticated request” to “authenticated principal”, the boundary between authentication and authorization, and concrete test evidence for every critical assumption.

---

## Conclusion

In `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION`, **trust boundary assumptions** determine the real-world security of HMAC. HMAC-SHA256 is just one cryptographic calculation; secure HTTP request authentication further requires boundary-sound shared secret distribution, consistent canonical requests across proxies/gateways, anti-replay via timestamps/nonces, effective key rotation/revocation, and backend authorization. Every assumption must tie to a **trust handoff point, concrete control, and verification method**.
