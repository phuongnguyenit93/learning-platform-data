# Defining a Threat Model for an HMAC HTTP Request Authentication System

## 1. The Design Problem: Who Is HMAC Authentication Defending Against?

In the **HMAC System Design** chapter, the **Define Threat Model** step lays the foundation before choosing an algorithm, writing a filter, or deploying Redis to store nonces. An HMAC can be computed cryptographically correctly and the API can still be insecure: a route might bypass the filter, a gateway might trust forged headers, a client might sign a different request than the one the server processes, or a signed request might be replayed within the validity window. Therefore, it is necessary to determine **which assets need protection, what attackers can do, where the trust boundaries lie, and which specific threat each control prevents**.

This lesson belongs to the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module and aims to design HTTP request authentication using **HMAC with a shared secret**, over a **canonical request** consisting of method, URI, headers, and/or body according to the signing contract; verify signatures, prevent replay with timestamps/nonces, manage key rotation, test proxies/gateways, and separate **authentication** from **authorization**.

A **threat model** is not a pre-made list of vulnerabilities copied into documentation. It is a testable hypothesis about a specific system: adversarial actors, entry points, assets, data crossing trust boundaries, feasible attack paths, impact, mitigations, and **residual risk**.

After this lesson, learners can:

- Bound the scope and identify the assets, security goals, and business requirements of an HMAC-signed API.
- Classify adversaries without the secret, adversaries who know the secret, insiders, callers through a proxy, compromised clients, and compromised internal components.
- Draw a data-flow diagram, identify where HMAC is verified, and recognize places where headers/client identity should not be trusted.
- Use STRIDE and abuse cases to find threats targeting canonicalization, body, timestamp/nonce, key lookup/rotation, and authorization.
- Select security invariants and turn them into architecture, code guards, negative tests, metrics, and runbooks.
- Build a risk register with owners and evidence of risk acceptance/mitigation instead of making a generic statement that "having HMAC makes it safe."

**Starting principle:** HMAC proves that a request was generated using a valid shared key and that the **bytes actually signed** have not been altered, under the assumption that the key remains secret. It **does not encrypt data by itself, does not prevent replay, does not grant business permissions, and does not prove non-repudiation** between parties that share the same key.

## 2. Defining Scope and Assumptions

Every threat model needs to state its scope before analysis. Running example:

- A partner calls `POST /api/v1/orders?source=partner` over HTTPS.
- The client is issued a `clientId`, `keyId`, and a dedicated shared secret per credential scope.
- The client signs the canonical request with HMAC-SHA256, sending `X-Timestamp`, `X-Nonce`, and `X-Signature`.
- The gateway terminates TLS, may rewrite the URI, and forwards the request to two Spring Security instances.
- The backend checks the HMAC, key state, timestamp, and nonce on a shared Redis; Spring Security then creates a principal and checks `orders:write` before creating the order.
- There are other data-reading APIs, some public health endpoints, and retry behavior across the gateway/client.

**These assumptions are purely an educational model**, not a verified actual configuration of any system. For a real project, they must be replaced with the actual deployment diagram, HMAC contract, key store type, ingress, number of regions, and current business policies.

### 2.1. In Scope / Out of Scope

| Group | In Scope for This Lesson | Boundaries to Record Separately |
| --- | --- | --- |
| Client signer | Credential selection, canonical request, signing, and sending exact bytes. | How the OS stores secrets and platform-specific secure enclaves may need a separate threat model. |
| Public HTTP ingress | TLS, gateway path/Host rewrite, rate limiting, identity forwarding. | Volumetric DDoS at large network infrastructure scale requires coordination with network/platform teams. |
| HMAC verifier | Parser, key lookup, signature comparison, freshness, replay. | HMAC/JCA primitives are assumed to be implemented correctly, though known-answer tests are still needed. |
| Spring Security | Filter chain, principal, authorities, error handling. | Other business logic such as fraud, payments, and fine-grained permission checks require separate analysis. |
| Key/replay dependencies | Credential lifecycle, KMS/secret store, Redis atomicity/TTL/failover. | Full cloud account compromise cannot be solved by HMAC code alone. |
| Observability | Audits, metrics, logs that do not leak secrets/nonces/bodies. | SIEM infrastructure and evidence retention workflows require organizational policy. |
| Data operations | Test orders, idempotency, side-effect guards. | Cross-system transaction guarantees require a dedicated data/transaction model. |

Declaring something "out of scope" does not mean "no risk." For example, a key leaked from a client machine lies outside server control, yet the server's threat model **must still describe the impact and controls such as revocation, rate limiting, and least privilege**.

### 2.2. Questions That Shape the Design

1. Does the API serve B2B server-to-server, mobile apps, or browsers? **Secrets embedded in end-user apps/browsers cannot be treated as durable secrets**.
2. Which data changes business outcomes: path, query, body, tenant-selection header, region, scope, or idempotency key?
3. Do the client and server control the exact same canonicalization method, or are there third-party SDKs and different proxies?
4. Who owns the shared secret? Who has permission to rotate/revoke it? How long does it live, and through what channel is the key provisioned?
5. Is HMAC verified **at the gateway**, **at the backend**, or at both layers? Does the backend have an entry path that bypasses the gateway?
6. Are there multiple verifier nodes/regions? Is there a consistent shared nonce store?
7. What are the latency and availability requirements if Redis/the key store fails? Can it return 503, or is a safe HA design required?
8. Do HTTP requests have side effects? How are retries/idempotency handled?
9. Are there legal/audit requirements needing non-repudiation? **Shared-key HMAC does not satisfy cryptographic non-repudiation between two parties that both know the key**.
10. Do old and new HMAC contracts coexist? Are minimum suite, key state, and sunset enforced uniformly?

## 3. Assets to Protect and Security Properties

A threat model should link assets to concrete consequences. Do not just list "API" or "Redis."

| Asset | Security Goal | Impact When Compromised |
| --- | --- | --- |
| HMAC shared secret | **Confidentiality** and integrity throughout the credential lifecycle. | Anyone knowing the key can sign new requests impersonating a legitimate client. |
| Mapping `clientId/keyId → secret/tenant` | Binding and isolation between customers. | Cross-tenant authentication, wrong principal, or wrong permissions. |
| Canonical request contract | Integrity of method, target, signed headers, and body. | A signed request can be interpreted as a different action. |
| Timestamp/nonce | Freshness, uniqueness, and replay resistance. | A signed request can trigger multiple side effects. |
| Replay store state | Atomicity, consistency, and sufficient retention time. | Races, eviction/failover, or short TTL allow nonce reuse. |
| Authentication decision | Only requests passing proper verification create a principal. | Signature bypass at a route, filter, or gateway. |
| Authorization policy and authorities | Correct permissions for the right principal/tenant. | A client with a read-only key performs write transactions. |
| Business operation/transaction ledger | Integrity, availability, idempotency. | Duplicate orders, unauthorized transactions, corrupted data. |
| HTTP/TLS channel and gateway assertion | Confidentiality in transit, trusted identity at the service boundary. | Forged headers, data eavesdropping, proxy spoofing. |
| Audit/logs/metrics | Integrity and minimizing sensitive data exposure. | Missing incident evidence, leaked secrets, or replay material. |
| Availability of key store/Redis/verifier | Availability **without failing open**. | Outage or bypass when the system prioritizes 2xx at all costs. |

### 3.1. Testable Security Goals

Examples using quantitative/logical invariants:

- **A1 — Authentication:** No request within the protected scope produces a business side effect before HMAC, key state, timestamp, and nonce are valid.
- **A2 — Signed integrity:** Modifying a **signed** field in method/URI/header/body while keeping the old MAC must not result in successful authentication.
- **A3 — Client isolation:** Tenant B's credential must never create Tenant A's principal/authorities.
- **A4 — Replay:** For a given nonce within the proper namespace/window, **at most one** request is accepted past the guard across the entire verifier fleet.
- **A5 — Revocation:** A `REVOKED` key must not authenticate beyond the policy-allowed stale-cache bound (if any).
- **A6 — Authorization:** An authenticated request lacking the required authority must not execute the forbidden operation; HTTP status is typically `403`.
- **A7 — Failure safety:** When the key/nonce cannot be properly verified, protected operations **fail closed**.
- **A8 — Trust boundary:** Client-asserted headers like `X-Authenticated-Client` cannot replace an HMAC decision verified by the gateway/backend.
- **A9 — Non-disclosure:** Logs/metrics/traces do not expose secrets, raw signatures/nonces, full canonical messages, or sensitive bodies.

The goals above must be accompanied by concrete tests; a table saying "Security goals: yes" has insufficient verification value.

## 4. Attacker Capabilities and Goals

A threat model must state **what capabilities an attacker has**, avoiding the contradiction of assuming they lack the key while analyzing every action as if they already own the server.

### 4.1. Adversary Categories

| Actor | What They Can Do | What Should Not Be Assumed by Default |
| --- | --- | --- |
| Internet caller without secret | Send arbitrary HTTP requests, alter method/URI/headers/body, measure status/latency, spam nonce/key IDs, probe other routes. | Cannot forge a valid MAC for a secret key with sufficient entropy, under cryptographic assumptions. |
| Adversary with a captured signed request | Replay bytes/requests, attempt races across multiple nodes, and trigger gateway retries. | Cannot modify a signed body and keep a valid tag if HMAC is implemented properly. |
| Compromised client/partner or leaked key | Generate **new** valid MACs, fresh timestamps, and fresh nonces within the key's scope. | HMAC alone cannot distinguish a legitimate client from an attacker holding the same key. |
| Legitimate but malicious client | Sign requests against business intent; probe other APIs/tenants, abuse rates, send valid inputs to trigger errors. | A "valid MAC" does not mean the request is **authorized**. |
| Controller of untrusted network/proxy | Delay, drop, replay captured bytes, tamper with headers if there is plaintext or a weak trust boundary. | When TLS is properly verified, do not assume a MITM can easily read/modify content. |
| Insider with access to logs/CI/secrets | May read improperly stored secrets, alter configs/verifiers, or issue new credentials depending on privileges. | HMAC does not protect against excessive administrative privileges without separation of duties/audit. |
| Compromised gateway or service account | Can forge identity assertions if the backend trusts the gateway unconditionally. | Security of edge verification depends on securing and authenticating the gateway→backend hop. |
| Load-generating adversary | Oversized bodies/headers, many key lookup misses, replay-store contention, attempting CPU/memory exhaustion. | Does not need the secret to attack availability. |

### 4.2. Attacker Goals

- **Impersonate a client** to create or read data.
- **Alter the meaning of an authenticated request**: change payment recipient, tenant, route, quantity, or body.
- **Replay** a signed request to duplicate an action.
- **Escalate privileges** when holding a valid credential restricted to a single operation.
- **Leak the secret** through logs, exceptions, CI, snapshots, debug endpoints, or telemetry.
- **Weaken the scheme** via downgrade, key fallback, body/signature truncation, or unsigned fields.
- **Cause denial of service** via resource exhaustion or disrupting the key/replay store.
- **Hide actions** through incomplete audits, spoofed IDs, or filter-bypassing routes.

Attacker capabilities change with assumptions. If the shared secret has been leaked, switch to a **credential-compromise threat model**; do not keep claiming HMAC protects identity just because the tag still "verifies."

## 5. Data-Flow Diagram and Trust Boundaries

Place components accurately on the execution diagram, clearly indicating where data transitions from **untrusted** to **verified**.

```mermaid
flowchart LR
    C["Client / external caller"]
    G["TLS gateway / WAF"]
    V["Spring Security HMAC verifier"]
    K[("Credential store / key cache")]
    N[("Shared atomic nonce store")]
    A["Authorization"]
    H["Business handler"]
    D[("Business DB")]
    O[("Audit / observability")]

    C -->|"HTTPS signed request"| G
    G -->|"Forwarded HTTP; possibly rewritten"| V
    V <-->|"Lookup scoped key + state"| K
    V <-->|"Atomic nonce reserve"| N
    V -->|"Verified Authentication"| A
    A -->|"Authorized request"| H
    H --> D
    V -.-> O
    A -.-> O
    H -.-> O
```

**Key trust boundaries:**

1. **Internet → TLS gateway:** all headers/body/query/client ID/key ID sent by the caller are untrusted. TLS protects transport when peer verification is proper, but does not grant a business principal.
2. **Gateway → backend:** even when the gateway is trusted, the backend must authenticate the **gateway origin and metadata semantics**. `X-Forwarded-*`, `Forwarded`, `X-Original-URI`, or `X-Authenticated-Client` sent by an Internet caller cannot be trusted merely by name.
3. **Verifier → credential store:** key lookup relies on unauthenticated lookup hints; the result must be bound to server-side client/tenant and key state.
4. **Verifier → nonce store:** only the nonce of a request that has passed MAC/key/freshness checks may be reserved; the store must be atomic, shared, and protected from premature eviction.
5. **Verifier → authorization:** only now can an authenticated principal be created; authorities come from server-side mapping, not by copying client-sent `X-Roles` or body fields.
6. **Service → logs/metrics/audit:** logs are a separate data channel that may have broader access or longer retention; sensitive data must be actively minimized.
7. **Deploy/control plane → verifier:** configs, policies, key revocations, and routing can change outside code; administrative access control, auditing, and drift checks are required.

### 5.1. Two Different Verification Architectures

**Backend verification:** The gateway only terminates TLS and forwards; the backend reconstructs the canonical request and checks key/MAC/freshness/nonce before creating the principal. The biggest risks are usually proxy rewrites erasing the raw target/signed headers, or a backend route skipping the security chain.

**Gateway verification:** The gateway verifies HMAC **before rewriting** and passes a trusted identity assertion to the backend. The biggest risk is the backend having direct access or accepting forged assertions from callers. The gateway→backend path must be protected (e.g., mTLS + service authorization), untrusted identity headers must be stripped/overwritten, and the assertion must be bound to request/audience/policy; the backend still enforces authorization.

Either design can be valid if trust boundaries are clear. **Do not** assume "TLS termination = HMAC authentication."

## 6. STRIDE Methodology for HMAC HTTP

STRIDE is a way to systematize threat questions. It need not be treated as an exhaustive checklist of all risks; each case still requires describing the asset, precondition, attack path, impact, and control.

| STRIDE | Threat in HMAC Requests | Core Control |
| --- | --- | --- |
| **S — Spoofing** | Spoofing `clientId`, cross-tenant key lookup, forged identity headers, leaked secret. | Keyed HMAC binding, scoped credential lookup, trusted gateway assertion, revocation/rotation. |
| **T — Tampering** | Changing method/path/query/signed headers/body after signing; gateway parser disagrees with backend. | Byte-level canonical contract, signing all critical fields, validating parser consistency, TLS. |
| **R — Repudiation** | Partner denies sending a request or audit cannot link the action. | Audit with trusted IDs and decision events; explicitly document that shared-secret HMAC **does not** provide cryptographic non-repudiation. |
| **I — Information disclosure** | Secrets in logs/CI, raw body/query exposure, key dump, attacker reading responses. | Secret manager, least privilege, TLS, redaction/allowlist logging, authorization on read resources. |
| **D — Denial of service** | Large body hashing/buffering, key enumeration, Redis contention, time-skew floods. | Input limits, rate/quotas, bounded work, TTL caching, backpressure, capacity planning, fail-closed. |
| **E — Elevation of privilege** | Valid MAC but insufficient permissions still creates transactions, filter bypass, forged role headers. | Proper `SecurityFilterChain`, principal from verified key, explicit authorization, negative tests. |

### Supplementary Categorization

Threats from the supply chain, cloud configuration, dependency failures, privacy, and recovery can also be examined. STRIDE does not replace testing replay or rotation: those two risks cut across multiple categories and must be addressed **explicitly**.

## 7. Attack Tree: How Can an Operation Be Executed Unauthorizedly?

Suppose the attacker's goal is to **create an order at an endpoint restricted to authenticated partners**.

```mermaid
flowchart TD
    X["Business operation executed without valid HMAC authorization"]
    X --> A["A. Request is treated as authenticated"]
    X --> B["B. Authorization/route guard is bypassed"]

    A --> A1["Steal shared secret and sign anew"]
    A --> A2["Replay signed request when nonce guard is weak"]
    A --> A3["Signature bypass via filter/feature flag"]
    A --> A4["Forge identity assertion from gateway"]
    A --> A5["Parser/canonicalization confusion"]

    B --> B1["Role/scope taken from untrusted header"]
    B --> B2["Endpoint permitAll / wrong matcher"]
    B --> B3["Method/route alias misses policy"]
```

The tree describes **potential paths that can lead to the outcome**, not which paths exist in a real system. During a workshop, each branch should be verified against actual configuration/flows and a safe test:

- `A1` → check key provisioning, secret storage, revocation behavior, and least privilege.
- `A2` → check shared atomic nonce store, TTL, and multi-node concurrent replay.
- `A3`/`B2` → check full security chain, public route allowlist, and handler side effects.
- `A4` → check trust boundaries, TLS/mTLS, ingress ACLs, and header stripping/overwriting.
- `A5` → check golden vectors and gateway request-target/header/body behavior.
- `B1`/`B3` → check server-side authority mapping and all HTTP methods/aliases.

**A valid HMAC signature is not sufficient to permit a business action.** Even someone holding a restricted key must still be constrained by authority, tenant, and business rules.

## 8. Risk Register: Context-Driven Prioritization

An operational threat model needs a **risk register** with IDs, impacts, evidence, mitigations, and owners. The illustrative scoring below uses Likelihood/Impact from 1–5, `Risk = L × I`; this is **not a mandatory scoring standard or an empirical probability**.

| ID | Threat / Precondition | Impact | Illustrative L×I | Mitigation and Required Test |
| --- | --- | --- | ---: | --- |
| `T01` | Secret leaked via CI/logs/config | Forge signed requests within credential scope | 4×5=20 | Secret manager, log scanning, rotation/revocation, revoked-key test. |
| `T02` | Meaningful method/path/query not signed | Alter operation/target after signing | 3×5=15 | Signed-field threat review; method/URI mutation tests. |
| `T03` | DTO signed while HTTP sends different raw body | MAC does not protect actual payload | 3×4=12 | Hash exact body bytes, body/gateway regression tests. |
| `T04` | Duplicate header/query parsed differently across hops | Signed request carries a different meaning | 3×5=15 | Reject ambiguity, strict canonicalization, smuggling tests. |
| `T05` | Local nonce or check-then-set | Concurrent replay across multiple nodes | 4×5=20 | Shared atomic reserve, multi-node race test. |
| `T06` | Nonce TTL shorter than freshness window | Replay after nonce expires | 3×5=15 | TTL proof + boundary tests + Redis capacity. |
| `T07` | Redis unavailable and verifier fails open | Unprotected requests accepted without replay check | 3×5=15 | Fail-closed fault injection/alerts. |
| `T08` | Revoked key cached too long | Compromised key still accepted | 4×5=20 | Invalidation/TTL/SLA, revoke-under-load tests. |
| `T09` | Gateway identity header trusted unconditionally | Fake principal without MAC | 3×5=15 | Trusted gateway mTLS, header stripping, direct-access tests. |
| `T10` | Security chain matcher/feature flag skips route | Unsigned request enters handler | 4×5=20 | Deny-by-default, route inventory, full-chain tests. |
| `T11` | Conflating authentication and authorization | Read-only credential performs write | 3×5=15 | Server-derived authorities, 403/side-effect tests. |
| `T12` | Uncontrolled HMAC suite/version fallback | Legacy/invalid scheme gets used | 3×4=12 | Exact allowlist, key-suite binding, downgrade tests. |
| `T13` | Client/server clock skew and mishandling | False rejects or weak replay window | 3×4=12 | Clock health, fixed-clock tests, TTL margin. |
| `T14` | Unbounded body/headers before verification | CPU/memory/Redis exhaustion | 4×4=16 | Input limits, bounded buffering, rate limits, load tests. |
| `T15` | Logging raw signature/nonce/body | Replay material/PII leaked, forensic risk | 4×4=16 | Safe logging policy, scans/audits. |
| `T16` | Binary/Redis rollback loses security state | Old key/suite resurrected or replay state lost | 3×5=15 | Security policy floor, recovery runbook, negative rollback tests. |

Scores are **assumed for teaching prioritization**; real teams must calibrate them by exposure, partner count, transaction value, attacker ability to capture requests, existing controls, and legal impact. A risk with Impact 5 may need immediate action even if its likelihood is not yet measured.

### 8.1. Missing Columns When Taking the Risk Register to Production

Every real-world risk entry should add: asset, trust boundary, attacker capability, owner, detection, existing controls, residual risk, deadline, evidence path, test ID, deployment version, and approver. Do not mark a risk "mitigated" if only a ticket exists that has not been deployed and tested.

## 9. Threat: Canonical Request Does Not Cover Enough Data

HMAC protects only **the bytes actually included in the message over which the MAC is computed**. An API might "sign requests" yet actually sign only method + timestamp, omitting path, query, or body. If the target or a header determines the account, tenant, or operation, omitting it from signed fields can allow changing the request's meaning while the signature remains valid.

### 9.1. Choosing Signing Scope by Business Impact

| Component | Example Risk When Unsigned | Design Guidance |
| --- | --- | --- |
| HTTP method | `GET` turned into `POST`/`DELETE` under valid routing. | Sign the method using a fixed grammar. |
| Path | `/accounts/A` changed to `/accounts/B`. | Sign the public request-target or specified canonical target. |
| Query | Alter `amount`, `tenant`, `redirect`, `page`, or resource-selection params. | Sign the entire query under clear rules; do not drop duplicate keys. |
| Host/authority | Switch virtual host/tenant/routing destination. | If authority is security-relevant, bind public authority from a trusted source. |
| Selected headers | `Content-Type`, `X-Tenant`, idempotency key, or business-impacting headers. | Sign an explicit signed-header list; reject ambiguous duplicates. |
| Body | Alter JSON amount, recipient, SKU, or file contents. | Sign the digest of **raw entity bytes** or bytes under an explicit canonical-body contract. |
| Version/algorithm | Attempt to switch suite or canonical rules. | Bind suite/version into canonical bytes and a server allowlist. |
| Timestamp/nonce | Alter freshness metadata to replay. | Must be signed with the request and checked separately for freshness. |
| Client/key ID | Reassign a signature to another client/tenant. | Sign IDs, scope key lookup properly, and do not create a principal before verification. |

Not every API needs to sign **every header**; HTTP hops may add hop-by-hop headers. However, any field affecting a business/security decision must be evaluated, documenting why it is signed or why it is not. Never use an "unsigned header" as input for authority or recipient account selection.

### 9.2. Canonicalization Is a Protocol, Not `toString()`

Both sides must agree on:

- Raw URI vs. normalized URI; query ordering and percent-encoding rules.
- Handling of `%2F` vs. `/`, `%20` vs. `+`, and uppercase/lowercase percent escapes.
- Duplicate query parameters, empty values, and trailing `?` without a query.
- Case-insensitive header names, signed header order, and handling of OWS/duplicate values.
- UTF-8 encoding, Unicode normalization policy, LF `0x0A` vs. CRLF `0x0D0A`, and trailing newline.
- Which body bytes are hashed: entity bytes after transfer framing, before or after content-encoding per contract.
- Scheme/authority and whether verification occurs before or after gateway rewrites.
- Signature encoding (hex/Base64, padding, tag length) and versioning.

**Do not use a `Map<String,String>` to canonicalize queries that may have duplicate keys** if the contract needs to preserve multi-values. Do not deserialize JSON and re-serialize it assuming the body matches the original bytes.

## 10. Example Signature Contract for Threat Modeling

To establish a consistent fixture, we define an illustrative scheme `HMAC-V1`. **This is not a Spring Security default format**, so real systems must publish their own contract and generate independent golden vectors.

### 10.1. Fields on the Wire

```http
POST /api/v1/orders?source=partner HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Hmac-Version: HMAC-V1
X-Client-Id: partner-a
X-Key-Id: key-a-2026-11
X-Timestamp: 2026-11-28T03:00:00Z
X-Nonce: 8f247364-7d4b-479e-8c36-b640f1ad39a0
X-Signature: <base64-full-tag-from-test-secret>

{"sku":"P100","quantity":2}
```

The signature placeholder is illustrative only. Never present a fake tag as a golden vector; a proper golden vector must contain a **test key with no real privileges** and an independently computed expected tag.

### 10.2. Canonical Request Structure

Example V1 uses **10 lines**, joined by a single LF, with **no trailing LF**:

```text
HMAC-V1
POST
/api/v1/orders?source=partner
authority:api.example.test
content-type:application/json
x-client-id:partner-a
x-key-id:key-a-2026-11
x-timestamp:2026-11-28T03:00:00Z
x-nonce:8f247364-7d4b-479e-8c36-b640f1ad39a0
body-sha256:<64 lowercase hex chars of SHA-256 raw body>
```

One version line, one method line, one target line, and seven field lines equal **10 lines**. Version, client ID, key ID, timestamp, and nonce are all MAC-protected. V1 uses `HmacSHA256` with a full **32-byte** tag, transmitted as standard padded Base64. The body digest is the SHA-256 of the exact bytes sent over HTTP, not of a parsed JSON object.

For example, JSON `{"a":1}` and `{ "a": 1 }` differ in bytes and thus yield different digests. A 0-byte body has SHA-256 hex:

```text
e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
```

**Threat to test:** client signs bytes A while backend processes bytes B. When a reverse proxy or body wrapper is present, the verifier and handler **must share the exact same byte source per contract**. If the handler reads a different payload, a valid MAC is no longer evidence for the executed action.

### 10.3. Golden Vectors Without a Shared Oracle

Store a fixed dummy secret, input request bytes, expected canonical bytes, body SHA-256, and expected HMAC tag. At least one signer/reference implementation must be **independent** of the production verifier; do not let the test signer and server both call a buggy canonicalizer and both pass.

Changing a trailing LF, query order, or header parsing must be **caught by contract tests**. If a change is intentional, version it rather than blindly updating expected values.

## 11. Threat: Signature Bypass via Routes and Security Chains

An application can have a rock-solid HMAC verifier yet **a route fails to pass through it**.

Common failure paths:

- Multiple `SecurityFilterChain` beans with different `securityMatcher`s; a public chain matches before the protected chain.
- A new route or alias `/api/v2/orders` is omitted from the old matcher.
- The filter is disabled via a feature flag/test configuration or runs only on certain HTTP methods.
- Overly broad `permitAll`, or new endpoints lack deny-by-default.
- Basic/session/JWT creates a principal beforehand so `authenticated()` is satisfied, even though the route specifically requires **HMAC**.
- A custom filter throws an exception, but an error handler lets it pass through or business side effects ran before auth.
- The filter is registered in both the Servlet container and Spring Security, causing double verification so the nonce gets flagged as replay and operations teams "temporarily disable" the guard.
- In a reactive pipeline, `switchIfEmpty(chain.filter(exchange))` or `onErrorResume(... -> chain.filter(exchange))` turns verification failure into success.

### 11.1. Invariant for Spring Security

**A protected handler must execute only when a verified HMAC result matching the required scheme is present.** Do not rely solely on `Authentication.isAuthenticated()` if multiple authentication mechanisms can reach the route.

In Spring MVC, a custom `OncePerRequestFilter`/`AuthenticationProvider` must be placed accurately in the `SecurityFilterChain`, with failures mapped via an appropriate handler. `ExceptionTranslationFilter` does not automatically catch every exception at every filter position; the full chain must be tested. In WebFlux, `AuthenticationWebFilter`/custom `WebFilter` must compose asynchronous verification, preserve the Reactor Context, and await completion before downstream execution.

### 11.2. A Conceptual Policy Skeleton

```java
@Bean
SecurityFilterChain partnerApi(
        HttpSecurity http,
        HmacAuthenticationFilter hmacFilter) throws Exception {

    http
        .sessionManagement(sm -> sm.sessionCreationPolicy(
            SessionCreationPolicy.STATELESS))
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/health/live").permitAll()
            .requestMatchers("/api/partner/**").authenticated()
            .anyRequest().denyAll())
        .addFilterBefore(hmacFilter, AuthorizationFilter.class);

    return http.build();
}
```

**This is not yet a complete configuration**, because `HmacAuthenticationFilter` is not defined here. The filter must enforce the dedicated HMAC policy for protected routes, handle public route exceptions, create the principal **only after MAC/key/freshness/nonce checks**, and provide consistent failure handling. `permitAll` is only an authorization rule; it **does not automatically prevent a custom filter from running**.

For the order creation endpoint, authorization by server-side credential authority—such as `orders:write`—must also be added. If JWT/session auth are also active, test that those credentials **cannot substitute** for HMAC when a route requires signed requests.

## 12. Threat: Replay and Race Conditions Across Verifiers

### 12.1. Why a Valid MAC Can Still Be Dangerous

HMAC has no memory. An attacker who obtains a signed request can resend it identically and the MAC will still validate. An HTTP server cannot always tell by itself which arrival is the first.

An anti-replay design typically combines:

- A signed timestamp and a finite freshness window.
- A signed nonce with sufficient uniqueness within the proper scope.
- A store shared across all verifier nodes supporting **atomic insert-if-absent**.
- A TTL longer than the entire interval during which the request can still be accepted.
- Fail-closed behavior when the store is unavailable or untrusted.

### 12.2. The Check-Then-Set Trap

```text
// Unsafe if executed as two separate commands:
IF NOT EXISTS(replayKey):
    SET(replayKey, "used")
    ACCEPT()
```

Nodes A and B may both see the key as absent and both allow the request through. A store API supporting atomic operations such as Redis:

```text
SET replay:<credential-scope>:<nonce> 1 NX PX <ttlMillis>
```

This is an **illustrative** command requiring `NX` and expiry in the same atomic operation while checking the return value. If a timeout occurs after Redis writes but the response is lost, the verifier **must not conclude the nonce is unreserved and let the request proceed**; it must fail closed or use a proven recoverable design.

### 12.3. TTL Must Cover the Entire Freshness Window

Suppose the server accepts timestamps up to **300 seconds in the past** and **30 seconds in the future**. A request first accepted when its timestamp is at the +30s boundary could still be accepted for nearly the next 330 seconds on the same clock. A nonce TTL of 300 seconds leaves a **replay gap**.

Conservative estimate:

```text
minimumTTL >= maxPast + maxFuture
              + maxRelativeVerifierClockSkew
              + operationalMargin
```

This formula is a capacity-planning framework; it must be validated against the verifier/replay store's time semantics and allowed bounds. A long TTL is insufficient if Redis loses state on eviction/failover; the system must monitor resources and handle untrusted states via containment/fail-closed behavior.

### 12.4. A Nonce Is Not an Idempotency Key

Two requests with **different nonces** and valid signatures can still trigger two order creations. Preventing double execution on retries requires a **business idempotency key**, database transaction/unique constraints, or an appropriate reconciliation mechanism. Nonces prevent the same signed request from being replayed; idempotency prevents the same business intent from being re-executed.

## 13. Threat: Timestamp, Clock Skew, and Latency

Timestamps must be signed and checked against a **trusted server clock**. A client with a skewed clock or a request queued for several minutes may get a 401 without being an attacker. However, widening the time window to improve availability increases replay exposure if the nonce guard is weak.

The threat model must specify:

- Signed timestamp format (e.g., UTC `yyyy-MM-dd'T'HH:mm:ss'Z'`, without guessing offsets/epoch milliseconds).
- `maxPast` and `maxFuture` with boundary rules, per actual policy.
- Accepted clock skew across client, server, gateway, and verifier nodes.
- Time synchronization/monitoring source and handling when a node's clock becomes untrusted.
- Nonce TTL accounting for `maxPast + maxFuture + relative skew`.
- Queueing, retries, load shedding, and network delays that can expire signed requests.

For a fixture with `now=03:00:00Z`, `maxPast=300s`, and `maxFuture=30s`:

| Signed Timestamp | Illustrative Freshness Outcome |
| --- | --- |
| `02:55:00Z` | VALID at lower boundary |
| `02:54:59Z` | EXPIRED |
| `03:00:30Z` | VALID at upper boundary |
| `03:00:31Z` | TOO_FAR_IN_FUTURE |

**Expired-request tests must sign a valid request using the expired timestamp itself**. Mutating the timestamp after signing while keeping the old MAC only tests MAC mismatch. Use Java's `Clock.fixed` in unit/integration tests; never alter the system clock of CI/prod to test.

If no trusted `now` is available because NTP/host clock drift exceeds policy, **do not skip the timestamp check**; take the verifier node out of protected traffic or fail closed according to the designed fault tolerance.

## 14. Threat: Shared Secret Compromise and Credential Lifecycle

### 14.1. Key Leakage Vectors

- Hard-coding secrets in source/repositories, container images, mobile apps, or browser JavaScript.
- CI variables exposed in console output, test artifacts, crash dumps, or tracing.
- Debug logging of full HMAC credentials, request headers, or application configuration.
- Overly broad secret manager permissions; reusing the same credential across tenants/endpoints.
- Exfiltration from a compromised client host or inadequately protected partner machine.
- Snapshots/backups or staging environments copying production keys.
- Keys transmitted via email/chat/tickets or unprotected provisioning endpoints.

A shared secret cannot be fully protected on an untrusted client; if browsers or mobile apps have end users controlling the device, consider alternatives (such as short-lived tokens, OAuth, or device-bound asymmetric keys depending on the threat model), rather than claiming an app-embedded HMAC secret is confidential.

### 14.2. Controls

- Separate credentials per client/tenant, audience/API, and permission scope; never use one secret for everything.
- High-entropy keys from a CSPRNG, not guessable passwords or sample strings.
- Access-controlled secret manager/KMS with encryption at rest/in transit, auditing, and separation of duties.
- Key ID is a **lookup hint**, not proof of identity; lookups must be scope-bound.
- Lifecycle `PREPARED → ACTIVE → VERIFY_ONLY → REVOKED/EXPIRED` per policy; forbid revoked keys even if the MAC computes cleanly.
- Rotation with a finite overlap period, checking cache invalidation/revocation SLAs.
- Do not share stateful JCA `Mac` instances across requests/threads; any controlled reuse must strictly bind key/version and concurrency.
- On key compromise, **revoke/rotate** and audit previously accepted requests; switching from HMAC-SHA256 to SHA512 while keeping the leaked key does not stop forgery.

### 14.3. HMAC and Non-Repudiation

Because **both the client and server know the shared secret**, both can cryptographically generate the tag. An HMAC tag cannot prove to a third party that only the client created the request. If the problem requires legal signatures/non-repudiation, design asymmetric digital signatures, private key protection, auditing, and appropriate legal controls. Do not misrepresent HMAC as a digital signature with non-repudiation.

## 15. Threat: Algorithm Confusion, Downgrade, and Key Binding

During migration, the server might support both HMAC-V1 and V2. Risks arise when the algorithm from a client-supplied header is passed directly into JCA or the verifier tries multiple keys/algorithms until one tag matches.

### Invariants

1. Every request declares a **grammatically defined suite/version**; map it through a server-side allowlist.
2. Suite/version is included in the canonical signed data; changing the version header while keeping the tag must fail.
3. Credential records bind `allowedSuites` per client/key and key state.
4. Verify **only one** permitted suite; never fall back arbitrarily on 401/timeout.
5. Reject `none`, truncated tags, or weak legacy algorithms outside policy.
6. V1 after sunset and revoked keys must be rejected **even when the MAC is valid**.
7. Client minimum-suite policy must also come from trusted provisioning; supporting V1 does not mean every client is allowed to use V1.

```java
// Don't: choose algorithm directly from an untrusted header.
// Mac mac = Mac.getInstance(request.getHeader("X-Hmac-Algorithm"));

// Do: resolve suite via enum/allowlist and credential policy.
HmacSuite suite = HmacSuite.parseExact(
    declaredVersion, declaredAlgorithm);

if (!credential.allowedSuites().contains(suite)) {
    throw new BadCredentialsException("HMAC request rejected");
}
```

`HmacSuite` and `credential` are illustrative project-defined types. Key ID and protocol version are two orthogonal dimensions: rotating a secret does not necessarily require changing the canonical protocol. The threat model must distinguish a key-leak incident from a downgrade vulnerability.

## 16. Threat: HTTP Parsers, Proxies, and Request Smuggling

HMAC offers no protection if the verifier and handler **disagree on which request is being executed**.

### 16.1. Types of Ambiguity to Analyze

| Input/Hop | Risk | Invariant |
| --- | --- | --- |
| Path normalization | `/a/%2e%2e/b`, encoded slashes, or duplicate slashes interpreted differently by gateway and backend. | The URI signed/verified must match the effective URI under the route contract. |
| Query order/duplicates | `a=1&a=2` parsed as first-wins by parser A and last-wins by parser B. | Contract defines raw/normalized form and rejects dangerous ambiguity. |
| Header duplicates/OWS | Two `X-Timestamp`/`Host`/`Content-Type` headers merged differently across parsers. | Reject ambiguous signed headers; do not pick values arbitrarily per hop. |
| Host/authority | Spoofed HTTP/2 `:authority`, HTTP/1.1 `Host`, `X-Forwarded-Host`. | Canonical public authority derived from a trusted source. |
| Method override | `X-HTTP-Method-Override` makes the handler use a different method than signed. | Do not accept overrides outside signed routing policy. |
| Transfer framing | Conflicting `Content-Length`/`Transfer-Encoding` or multiple `Content-Length` headers. | Gateway/backend parse consistently, blocking request smuggling; hash exact entity bytes. |
| Content-Encoding | Proxy gzipping/decompressing alters body bytes. | Clear contract on where body bytes are measured; test transformations. |
| Header canonicalization | Case-insensitive header names, but inconsistent values/duplicates. | Byte-level canonical rules, versioned with golden tests. |
| Error/retry path | Gateway retries a POST that already used its nonce, hitting handler multiple times. | Anti-replay + business idempotency, never bypassed on retry. |

You do not need to publish a request-smuggling exploit chain to address the risk: simply audit known parser discrepancy configurations, input limits, and negative tests in authorized environments.

### 16.2. When the Gateway Verifies Before Rewrite

The gateway must verify HMAC over the **public target**, check nonce/time/key, and pass a **bound assertion** to the backend over an authenticated channel. The backend must reject client-supplied `X-Authenticated-Client` headers and block direct access outside the trust boundary.

If the backend verifies after rewrite, it needs a gateway-protected source for the canonical public target or a fixed contract on the backend target. Never use an arbitrary caller's `X-Original-URI` to "fix" signature mismatches.

## 17. Threat: Body Handling and Resource Exhaustion

A request with a large body requires the server to read/hash bytes before establishing a principal if the body is in the signed fields. Verification can become a **DoS surface** even when the attacker lacks the key.

### 17.1. Input Resource Controls

- Enforce header count/size, URL/query length, body size, and Content-Encoding limits at both the edge and backend.
- Check formats/limits before heavy computation; never allocate buffers based blindly on an untrusted `Content-Length`.
- Bounded buffering/spooling if the handler must re-read the body. In MVC, `ContentCachingRequestWrapper` **does not automatically** make a consumed input stream re-readable.
- In WebFlux, `Flux<DataBuffer>` must be cached/forwarded with bounds and pooled buffers released on complete/error/cancel.
- Limit key lookups and replay store I/O for requests that have not proven a credential.
- Never try multiple algorithms/keys or compare MACs in a way that creates expensive CPU branches controlled by attacker headers.
- Apply rate limiting, concurrency control, backpressure, and deadlines/timeouts per threat model; these supplement, not replace, HMAC.
- Never execute side effects or high-risk business payload decoding prior to verification without a verified architectural justification.

### 17.2. Limitations of Performance Analysis

A `Mac.doFinal()` microbenchmark does not represent the full HTTP path. Major costs can lie in body buffering, SHA-256 digests, credential lookups, Redis RTT, TLS/gateway hops, and GC. Under high load, never **disable the nonce guard or drop body signing** to improve p99 while still advertising the same authentication policy.

## 18. Java: Byte-Level Guard for HMAC

The following Java example illustrates only the **MAC verification primitive** under an assumed HMAC-SHA256 contract. It does not create an authenticated principal or handle timestamps/replay. All prior inputs must be validated by the HTTP parser, and canonical bytes must be built by the **server** per the versioned specification.

```java
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.Base64;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

final class HmacSha256Primitive {

    private HmacSha256Primitive() {}

    static boolean verify(
            byte[] sharedSecret,
            byte[] canonicalBytes,
            String signatureBase64)
            throws GeneralSecurityException {

        if (sharedSecret == null || sharedSecret.length == 0
                || canonicalBytes == null
                || signatureBase64 == null
                || signatureBase64.length() > 64) {
            return false;
        }

        byte[] receivedTag;
        try {
            receivedTag =
                Base64.getDecoder().decode(signatureBase64);
        } catch (IllegalArgumentException ex) {
            return false;
        }

        if (receivedTag.length != 32) {
            return false;
        }

        // Demo contract requires standard padded Base64;
        // decoding alone does not verify canonical encoding.
        if (!Base64.getEncoder()
                .encodeToString(receivedTag)
                .equals(signatureBase64)) {
            return false;
        }

        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(
            sharedSecret, "HmacSHA256"));

        byte[] expectedTag = mac.doFinal(canonicalBytes);

        // Do not use Arrays.equals() to compare secret MACs.
        return MessageDigest.isEqual(expectedTag, receivedTag);
    }
}
```

Key security checkpoints:

- The signature length upper bound is only an **illustrative budget** sufficient for a Base64 HMAC-SHA256 tag; the real grammar must specify exact limits and reject duplicate headers beforehand.
- Another strict Base64 parsing approach can be chosen, provided non-contract representations are rejected.
- `MessageDigest.isEqual` avoids early-exit byte comparisons, but **does not** guarantee the entire endpoint is timing-leak-free across key lookups, parse errors, or policy differences.
- `Mac` is stateful and not thread-safe by default; instantiate per use or apply verified thread-safe lifecycle reuse.
- If the secret is fetched via `X-Key-Id`, key lookup must be scoped by client/tenant and key lifecycle. Never log secrets or expected MACs.
- Returning `true` from `verify` **is not enough**: key state, freshness, nonce, and authorization must still be checked before the handler.

### 18.1. Independent Known-Answer Vector for the Primitive

For HMAC-SHA256, a 20-byte key of `0x0b` and ASCII input `Hi There` produce the hex tag:

```text
b0344c61d8db38535ca8afceaf0bf12b
881dc200c9833da726e9376c2e32cff7
```

Concatenate the two lines into 64 hex characters. This vector tests the **HMAC primitive**; it **does not** prove the API's canonical request is right. Independent golden request vectors covering method, URI, headers, and body are also required.

## 19. Java: Fail-Closed Orchestration Design

One way to reduce bypass risk is to separate **unverified** and **verified** types. Only a trusted component may construct a `VerifiedHmacRequest` after all conditions pass.

```java
// Pseudocode: application-defined interfaces/records.
// No path grants access if MAC/key/time/nonce fails.

final class HmacRequestAuthenticator {

    private final CredentialRepository credentials;
    private final HmacRequestVerifier verifier;
    private final TrustedClock clock;
    private final AtomicNonceStore nonceStore;

    VerifiedHmacRequest authenticate(SignedHttpRequest req) {
        // Parse and enforce input limits before calling this service.
        Credential c = credentials.lookupScoped(
            req.claimedClient(), req.keyId());

        c.requireUsableFor(req.signatureSuite());
        verifier.requireValidMac(c.secret(), req);

        Instant now = clock.requireTrustedInstant();
        req.requireFreshAt(now);

        // Nonce is among the MAC-protected fields;
        // TTL must follow freshness + skew policy.
        boolean isNew = nonceStore.reserveIfAbsent(
            c.replayScope(), req.signedNonce(),
            c.requiredNonceTtl());

        if (!isNew) {
            throw new BadCredentialsException("HMAC rejected");
        }

        return VerifiedHmacRequest.fromCredential(c);
    }
}
```

**Pseudocode, not built-in Spring classes.** Exceptions from the credential or replay store **must never be caught and ignored to create a principal**. Production must map store-unavailable conditions to an infrastructure/authentication failure per contract, such as a 503 fail-closed response. Before reserving a nonce, verify nonce grammar/size and ensure fields were MAC-protected; `VerifiedHmacRequest` must carry identity/authorities solely from the server-side credential record.

In MVC/WebFlux, invoke business handlers **only after** `authenticate` succeeds. If another auth mechanism exists, `isAuthenticated=true` alone does not prove the route's **HMAC requirement** was satisfied.

## 20. Negative Tests Turn the Threat Model Into Evidence

A threat model does not end when the risk register is written. Each threat must have a **test capable of proving the control**, ideally through the full chain.

| Test ID | Related Threat | Case Construction | Expected Outcome |
| --- | --- | --- | --- |
| `S01` | `T10` filter/route bypass | Protected request **without a signature**. | Auth rejected; handler/DB unchanged. |
| `S02` | `T02` signed field tampering | Sign method/path A, send method/path B reaching verifier. | MAC mismatch; no side effects. |
| `S03` | `T03` body tampering | Sign raw body A, send raw body B. | MAC mismatch; handler does not run. |
| `S04` | `T04` query/header ambiguity | Duplicate query/signed headers, encoded path. | Rejected by grammar, no parser divergence. |
| `S05` | `T09` gateway assertion spoof | Caller sends `X-Authenticated-Client`. | No principal created; direct backend blocked. |
| `S06` | `T05` nonce race | Two verifiers process the same nonce concurrently. | At most one request accepted. |
| `S07` | `T06` nonce TTL | First accept at future timestamp boundary, retry before freshness expiry. | Replay always rejected. |
| `S08` | `T07` replay store outage | Valid MAC/key/time, Redis timeout. | Fail closed; handler does not run. |
| `S09` | `T08` key revocation | Generate **valid MAC with revoked key**. | Rejected by key state; no principal. |
| `S10` | `T01` client/key scope | Client A claims tenant B using key A's tag. | Tenant B principal not created. |
| `S11` | `T12` algorithm downgrade | V1 suite code exists under V2-only policy. | V1 rejected despite valid MAC. |
| `S12` | `T13` freshness | Valid MAC on expired/future timestamp. | 401 auth failure, no side effects. |
| `S13` | `T11` authorization | Valid MAC/key/time/nonce, missing `orders:write`. | 403; write not executed. |
| `S14` | `T14` resource exhaustion | Huge body, many headers, malformed tag. | Bounded limits/4xx; no OOM or bypass. |
| `S15` | `T15` log leakage | Send input with dummy secret/nonce markers, inspect telemetry. | No sensitive markers in logs/metrics. |
| `S16` | `T16` state rollback | Restore old replay snapshot or old policy in lab. | Replays/revoked keys not accepted. |
| `S17` | Proxy rewrite | Public path/query/authority differs from backend path. | Pass/fail per verification point; no dropped signed fields. |
| `S18` | Alternate authentication | Bearer/session principal on an HMAC-required route. | Cannot bypass HMAC assurance. |
| `S19` | Cancel / partial body | Client sends partial body then disconnects. | No authentication granted, buffers released. |
| `S20` | Retry/idempotency | Gateway retries signed POST after upstream timeout. | No duplicate side effects per business contract. |

### 20.1. Tests Must Prove the Exact Cause

- A request with an expired timestamp whose **timestamp was edited after signing** only tests MAC mismatch, not freshness. You must validly sign using the expired timestamp itself.
- A revoked key with an intentionally wrong tag only tests signature mismatch, not revocation.
- A duplicate nonce returning 429 from a gateway rate limiter before reaching the replay guard does not prove atomicity. Both requests must actually reach the same replay policy.
- Returning 404/405 because a route does not exist does not prove HMAC rejected method/path tampering. Choose a route where the verifier runs and assert the internal reason/spy.
- Returning 401 while the database still created an order is a severe bug; assert **zero side effects**.
- Happy-path signers and verifiers sharing a buggy canonicalizer can produce "false-green tests"; use an **independent reference signer** and golden vectors.

## 21. Spring MVC and WebFlux: Testing Across Security Boundaries

### 21.1. MVC Full-Chain Test

Skeleton example:

```java
@SpringBootTest
@AutoConfigureMockMvc
class HmacThreatModelMvcTest {

    @Autowired MockMvc mvc;

    @Test
    void unsignedOrderRequestIsNotAuthenticated()
            throws Exception {

        mvc.perform(post("/api/partner/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"clientOrderId\":\"lab-001\"}"))
            .andExpect(status().isUnauthorized());

        // In a complete test:
        // assert no OrderService.create()/DB side effects;
        // verify HMAC filter ran with reason MISSING_SIGNATURE.
    }
}
```

This test is only meaningful when the real `SecurityFilterChain` is loaded, the route exists, and it is configured to require HMAC. `MockMvcBuilders.standaloneSetup(...)` without the security chain or `@WithMockUser` can mask bypasses. You must add tests where valid signed requests **are accepted** and signed-but-underprivileged requests **get 403**.

### 21.2. WebFlux Full-Chain Test

```java
webTestClient.post()
    .uri("/api/partner/orders")
    .contentType(MediaType.APPLICATION_JSON)
    .bodyValue("{\"clientOrderId\":\"lab-001\"}")
    .exchange()
    .expectStatus().isUnauthorized();

// Use only when WebTestClient is wired to the real
// SecurityWebFilterChain / HTTP test server;
// also assert no side effects occurred.
```

`WebTestClient.bindToController(...)` alone does not guarantee traversal through the HMAC `SecurityWebFilterChain`. In WebFlux, verify `Flux<DataBuffer>` bodies are read/hashed and forwarded intact to the handler, pooled buffers are released, and the Reactor Context is preserved. Never use `block()` on the event loop to call Redis/key stores; timeouts or cancellations must never fall back to letting the request proceed.

### 21.3. End-to-End Gateway Test

Run a suite of golden vectors through the **public HTTPS ingress** with verified hostname/certificates; test Host/authority, query encoding, signed headers, path rewrites, upstream mTLS, and direct-backend bypass. When testing concurrent replay, run multiple verifier nodes against a shared nonce store rather than mocking a single node.

Testing must be authorized and use dummy credentials/data; do not generate load or probe routes in unapproved environments.

## 22. Observability: Detecting Threats Without Leaking Data

An unobservable bypass might drop HMAC events while business successes rise. Therefore, monitoring must come from **multiple independent points**:

- Gateway: protected route traffic, statuses, upstream routing, and TLS errors.
- Verifier: `accepted/rejected/error`, MAC `match/mismatch`, key state, timestamp/replay reasons.
- Credential/nonce store: lookup latency, invalidations, duplicate/error reserves, TTL/evictions.
- Authorization: 403/allowed decisions by route and authority class.
- Business audit: transaction IDs and side-effect events with trusted request correlation IDs.
- Deployment: policy generation, signer/verifier versions, gateway config revisions.
- Host/runtime: time sync, CPU/GC, memory, event-loop/thread-pool saturation.

### 22.1. Illustrative Audit Event Schema

```json
{
  "event": "hmac.authentication",
  "request_id": "example-2c84d9",
  "route_id": "orders_create",
  "verification_point": "backend",
  "contract_version": "HMAC-V1",
  "outcome": "REJECTED",
  "reason": "SIGNATURE_INVALID",
  "duration_ms": 5
}
```

`request_id` should be generated or normalized by trusted infrastructure rather than trusting unverified client headers as identity. `route_id`/`reason`/`contract_version` should use bounded enums. Never log shared secrets, `X-Signature`, expected MACs, raw nonces, bodies, full canonical text, query strings containing tokens, or unbounded IDs as metric labels.

### 22.2. Indicative PromQL

Assuming the application exports counters with illustrative names:

```promql
sum by (route, reason) (
  rate(hmac_authentication_requests_total{
    outcome="rejected"
  }[5m])
)
```

```promql
sum by (route) (
  increase(hmac_replay_store_errors_total[5m])
)
```

```promql
sum by (route) (
  rate(hmac_signature_verifications_total{
    result="mismatch"
  }[5m])
)
```

Metric names depend on the exporter/Micrometer and are not built-in defaults. A bypass can cause the **filter not to run**, dropping HMAC metrics to 0; detecting this requires cross-checking business operations or ingress audits **outside the filter**. Do not blindly subtract two counters of different scopes and declare a breach if routing includes legitimate gateway verification, retries, or sampling.

## 23. From Threat Model to Security Architecture Decisions

After enumerating threats, architecture requires concrete decisions with owners and verification paths.

| Decision | Threat-Based Rationale | Implementation Evidence |
| --- | --- | --- |
| Sign method + public target + critical headers + body digest | Prevents tampering with action/account/payload. | Signed-field spec and golden/mutation vectors. |
| Scoped key repository, key status, and rotation/revocation | Prevents spoofing/cross-tenant access and key compromise. | Key lifecycle tests, audits, revocation SLA. |
| Nonce + signed timestamp + shared atomic store | Prevents replay and multi-node race conditions. | Concurrent replay/TTL/failover tests. |
| No fail-open on key/replay dependencies | Prevents bypass during infrastructure outages. | Fault-injection and no-side-effect assertions. |
| Mandatory verifier at the right trust boundary | Prevents route/filter/gateway assertion bypasses. | Full-chain MVC/WebFlux and edge tests. |
| Deny-by-default + explicit authorization | Prevents privilege escalation when MAC is valid but permissions lack. | 403 tests, route/authority inventory. |
| Input limits/backpressure/rate quotas | Reduces resource exhaustion before authentication. | Load tests, memory/GC metrics. |
| TLS/mTLS and trusted header policy | Prevents channel disclosure or forged identity headers. | Cert validation, direct-backend tests. |
| Versioned suite policy | Prevents downgrade and algorithm confusion. | Migration matrix, sunset/revoked suite tests. |
| Safe audit + cross-layer correlation | Detects signature bypass and enables investigation. | Log inspection, synthetic negative canaries. |

A **Security Architecture Decision Record (ADR)** should capture: threat ID, chosen option, rejected alternatives, latency/availability trade-offs, residual risks, approver, required tests, and review triggers. A threat model is not a one-time document filed away and forgotten.

## 24. Practical Scenario A: Path Rewrite Across a Gateway

**Context:** Client signs `POST /public/api/v1/orders?source=partner`. The gateway strips the `/public` prefix before forwarding `/api/v1/orders`. The backend uses `request.getRequestURI()` to canonicalize.

**Threat:** Signing the public target while verifying the internal target; developers might be tempted to **omit path from HMAC** or trust a caller-supplied `X-Original-URI` header. Both "fixes" can introduce tampering or request confusion.

**Threat-model exercise:**

1. Identify asset: routing meaning and integrity of the signed target.
2. Identify boundaries: client→gateway, gateway→backend.
3. Identify source authority: either the gateway verifies before rewrite, or the backend receives a gateway-authenticated public URI.
4. Write a positive golden vector through real HTTPS ingress.
5. Write negative tests modifying path/query after signing while keeping the tag.
6. Test forged original-URI/headers and direct backend paths.
7. Record an ADR on verification placement and header trust without adding signed-field exceptions.

**Conclusion:** Path mismatches cannot be solved by silently shrinking MAC coverage.

## 25. Practical Scenario B: Failing Redis Open to Preserve Availability

**Context:** On Redis timeout, code catches the exception and skips nonce reservation. Requests with valid MACs still reach the handler, and the system continues returning 201.

**Threat:** Any signed request still within the freshness window can be replayed across multiple nodes. An attacker **does not need the secret** if they possess a valid captured request.

**Threat-model exercise:**

1. Asset: integrity/idempotency of business operations and anti-replay state.
2. Attacker capability: holds a signed request, can resend during store outages.
3. Trust boundary: verifier→Redis; "fresh nonce" status may only be trusted from a successful atomic reservation.
4. Establish invariant: uncertain store = **no principal created**, no side effects.
5. Fault injection: timeout before/after reservation, failover, eviction, node restart.
6. Verify TTL against the freshness window and relative clock skew.
7. Design outage handling: 503/controlled rejection, alerting, HA/recovery, and business reconciliation.

**Conclusion:** Availability cannot be restored by removing the anti-replay check while still calling it complete HMAC authentication.

## 26. Practical Scenario C: Valid Key, Insufficient Permissions

**Context:** A partner holds a valid HMAC credential for reading inventory. Because the handler only checks `Authentication.isAuthenticated()`, the same client calls `POST /orders` and creates an order.

**Threat:** Elevation of privilege; **not a signature bypass** if MAC/key/time/nonce are valid. The flaw is in authorization.

**Threat-model exercise:**

1. Determine each credential's authorities from server-side data.
2. Write endpoint policies by operation/tenant/resource: `inventory:read` differs from `orders:write`.
3. Test that HMAC authentication succeeds while authorization returns `403` for the read-only client.
4. Assert the DB creates no order and emits no outbound events.
5. Verify roles/tenants are never taken from `X-Roles`, query parameters, or JSON body fields.

**Conclusion:** "Signed with a shared secret" does not mean authorized for every operation.

## 27. Runbook for Maintaining the Threat Model Across the Lifecycle

A threat model should be reviewed at key milestones:

1. **New API design:** identify signed data, actors, and trust boundaries.
2. **Adding routes/methods/tenants:** update route inventory and negative tests.
3. **Gateway/TLS/proxy changes:** verify canonical targets, trusted forwarding, and direct access.
4. **Spring Security/runtime changes:** verify filter order, MVC/WebFlux body handling, and exception mapping.
5. **Key rotation/revocation or suite changes:** check credential policy, migration/sunset, and rollback security floor.
6. **Redis/nonce schema/TTL changes:** check atomicity, time sync, failover, and state recovery.
7. **Incidents or signature mismatches:** update threat hypotheses from evidence and add regressions.
8. **Business permission/idempotency changes:** update authorization and side-effect impact.
9. **Scaling load / multi-region:** evaluate queueing, concurrency, caches, nonces, and clock drift.
10. **Periodic review:** check owners, open risks, and whether mitigating controls still work post-deploy.

### Short Template for a Threat Entry

```yaml
id: T05
title: Concurrent replay across HMAC verifier nodes
asset: replay_state_and_business_integrity
entry_point: public_https_partner_api
attacker_capability: possesses_a_valid_signed_request
trust_boundary: verifier_to_shared_nonce_store
preconditions:
  - same_nonce_can_arrive_at_two_nodes
  - nonce_reservation_not_atomic_or_not_shared
impact:
  - duplicate_business_side_effect
mitigation:
  - shared_atomic_insert_if_absent
  - ttl_covers_signed_timestamp_acceptance_window
  - fail_closed_when_store_uncertain
validation:
  - multi_node_concurrent_replay_test
  - redis_failover_and_ttl_boundary_test
owner: security_and_platform_team
residual_risk: review_after_evidence
```

This is an **in-lesson template**, not an extra file. Never leave `residual_risk: review_after_evidence` in production documentation and treat it as an accepted risk. The owner must document an evidence-backed assessment and obtain approval per organizational policy.

## 28. HMAC Threat Model Acceptance Checklist

### Scope and Trust Boundaries

- [ ] The system maintains a clear inventory of protected routes/methods, public routes, and owners.
- [ ] The HMAC verification point is known: edge, backend, or both, along with trusted identity assertions.
- [ ] Data flows are diagrammed across client→gateway→verifier→credential/replay→authorization→handler.
- [ ] Attacker capabilities are documented for both **no-key** and **compromised-key** scenarios.
- [ ] Assets, business impact, availability, and sensitive data sources are classified.

### Signed Request and Identity

- [ ] A versioned canonical contract specifies method, URI/query, headers/body, bytes/encoding, and tag.
- [ ] Timestamp, nonce, client/key ID, and suite/version are MAC-protected.
- [ ] Every **unsigned** field capable of influencing routing/authorization/business logic has been analyzed.
- [ ] Duplicate/ambiguous HTTP headers/queries, Content-Encoding, and proxy rewrites are handled explicitly.
- [ ] Credential lookup is scoped by tenant/client/key ID, with key state/allowed suite enforced server-side.
- [ ] Production shared secrets are never embedded in untrusted apps/browsers.
- [ ] HMAC is never represented as providing encryption or non-repudiation.

### Replay, Lifecycle, and Authorization

- [ ] Signed timestamps have a freshness window, time source, and clock skew policy.
- [ ] Shared nonce store is atomic, has proper TTL, and does not fail open on timeout/eviction/state loss.
- [ ] Multi-node concurrency, replay, TTL, and failover all have regression tests.
- [ ] Revocation/rotation and minimum suite policies cannot be accidentally rolled back.
- [ ] Principal is created only after MAC/key/time/nonce validation; permissions come from the server.
- [ ] Valid HMAC without sufficient authority returns 403 with zero side effects.
- [ ] Retried operations have separate business idempotency protection.

### Integration, Telemetry, and Residual Risk

- [ ] Full Spring MVC/WebFlux security chains are tested, including alternate auth/routes.
- [ ] Gateway/TLS/mTLS/direct-backend access and forged forwarded identity headers are tested.
- [ ] Body limits, memory/CPU/Redis timeouts, and backpressure controls are in place.
- [ ] Audits link authentication decisions and business side effects via trusted IDs.
- [ ] Logs do not expose shared secrets, full signatures, raw nonces, or sensitive bodies/canonical strings.
- [ ] STRIDE/risk register entries include owner, impact, mitigations, evidence, and residual risk.
- [ ] Architectural changes and incidents feed back into updating the threat model and test suite.
- [ ] Unverified risks are explicitly recorded rather than marked complete solely because HMAC is present.

## 29. Self-Assessment Questions

1. Why is implementing HMAC-SHA256 properly insufficient on its own to prove an API is secure?
2. Which assets in an HMAC HTTP system must be protected besides the shared secret?
3. What is the difference between an adversary without the secret and an adversary who has obtained the secret?
4. Does HMAC encrypt the body, protect the response, or provide non-repudiation?
5. When can an HTTP field excluded from signed fields enable tampering?
6. Why must the signed raw target and the URI executed by the backend agree semantically?
7. How can duplicate query parameters/header values create parser disagreement risks?
8. What is the trust boundary between a gateway HMAC verifier and a backend that only accepts assertions?
9. Why can caller-sent `X-Authenticated-Client` headers never be trusted?
10. When multiple `SecurityFilterChain`s coexist, how can a route bypass protection?
11. Why does `authenticated()` not necessarily prove **HMAC authentication** was used?
12. With a valid MAC but an old timestamp: should a principal be granted?
13. Why do `EXISTS` followed by `SET` fail to prevent replay across two nodes?
14. With freshness past=300s and future=30s, why can a nonce TTL of 300s be insufficient?
15. When a Redis reserve times out without clarity on whether the nonce was written, why is failing open dangerous?
16. How do nonces differ from business idempotency?
17. If a V1 key leaks, does switching to HMAC-SHA512 while reusing the same secret stop spoofing?
18. Should a revoked key with a valid MAC be accepted? Why or why not?
19. Can an algorithm name from an HTTP header be passed directly into `Mac.getInstance`?
20. Why can hashing a re-serialized JSON object fail to protect the raw HTTP body?
21. What result should a client with a valid secret but missing `orders:write` receive?
22. Where do DoS risks arise before the server knows whether a request has a valid HMAC?
23. Why can tests where signer and verifier share the same canonicalizer give false-green passes?
24. In a threat model, how do you turn a threat into an evidence-backed negative test?
25. Which fields belong in a risk register besides "likelihood" and "impact"?
26. When rolling back a gateway or Redis, which security invariants must be preserved?
27. Why does a 401 response not necessarily prove signature verification actually ran?
28. If the HMAC verification counter drops to 0 while handler successes rise, what must be investigated?
29. Why should the threat model be updated when migrating from Spring MVC to WebFlux or changing TLS termination?
30. Across the three scenarios—gateway rewrite, Redis fail-open, and missing authority—which corresponds to tampering, replay, and authorization risk?

**Remember:** **Defining a threat model** means producing a testable map of **who can do what, across which trust boundaries, against which assets, and with what impact**. For an HMAC system, the model must protect **exact canonical request bytes, scoped credentials, key lifecycle, signed timestamp/nonce replay resistance, gateway identity, and the full Spring Security chain**, while enforcing authorization separately. Turn each hypothesis into invariants, mitigations, and negative/integration tests; fail closed, never leak secrets, and continuously update the risk register after every architectural change.
