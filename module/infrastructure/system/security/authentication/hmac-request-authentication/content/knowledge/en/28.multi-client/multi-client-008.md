# Unregistered Clients in Multi-Client HMAC Request Authentication

## Learning Objectives

The **Multi-client** chapter examines an HTTP API using **HMAC with a shared secret** to authenticate multiple applications, internal services, or partners. The **Unregistered client** topic addresses the scenario where the server receives a request carrying a sender-claimed `clientId` and `keyId`, yet **no valid credential record exists for that client** in the registry for that API and environment. A proper design must reject authentication—never assuming the request belongs to a registered client, never picking a default secret, and never silently auto-enrolling a client merely because it sent an HMAC signature.

This lesson belongs to module `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION`: designing HTTP request authentication using HMAC with a shared secret and a **canonical request** containing method, URI, headers, or body per signing contract; verifying signatures, preventing replays with timestamps/nonces, managing key rotation, testing proxies/gateways, and separating **authentication** from **authorization**.

After this lesson, you can:

- Distinguish an **unregistered client**, a **registered client with an unknown key ID**, an **inactive/revoked credential**, a **bad MAC**, an **unavailable registry**, and an **authenticated principal lacking permissions**.
- Explain why `clientId`/`keyId` in `Authorization` are **merely unverified claims**, not proof that a client exists or is authorized.
- Design a registry keyed by **(audience, clientId, keyId)** that supplies raw secrets strictly from matched records and rejects when absent, instead of using default/shared fallback secrets.
- Define an **HMAC-SHA256 canonical request** binding client ID, key ID, service audience, method, raw URI, body hash, Idempotency-Key, timestamp, and nonce.
- Handle HTTP error responses, logging/rate limiting, and **client enumeration/timing oracle** risks when checking nonexistent IDs.
- Design **enrollment/provisioning** around an independent trust anchor, distinct from sending an unauthenticated HTTP request.
- Enforce fail-closed policy when the credential registry fails, synchronize state across nodes/regions, authorize tenants after HMAC passes, and apply principal-scoped replay protection.
- Practice in Java 17 across valid clients, unregistered clients, unknown key IDs, revoked keys, bad MACs, duplicate headers, registry outages, replays, and cross-tenant authorization failures.
- Build an integration test suite verifying **authentication rejection**, **zero business side effects**, and **no registry information leakage**.

## 1. What does “unregistered client” actually mean?

### 1.1. Multi-client API context

Suppose `payments-api-prod` serves three clients:

| Audience | Client ID | Key ID | Raw secret in vault | Principal | Status |
| --- | --- | --- | --- | --- | --- |
| `payments-api-prod` | `merchant-a-worker` | `kid_a1` | Secret A (undisclosed) | `svc-merchant-a` | ACTIVE |
| `payments-api-prod` | `merchant-b-worker` | `kid_b1` | Independent Secret B | `svc-merchant-b` | ACTIVE |
| `payments-api-prod` | `settlement-job` | `kid_s1` | Independent Secret S | `svc-settlement` | ACTIVE |

A party sends:

```http
POST /v1/payouts?tenant=merchant-c HTTP/1.1
Host: payments.example.test
Content-Type: application/json
Authorization: HMAC-SHA256 clientId="merchant-c-worker", keyId="kid_c1", timestamp="1700000000", nonce="<nonce-base64url>", signature="<mac-base64url>"
Idempotency-Key: <operation-id-base64url>
X-Content-SHA256: <body-hash-base64url>

{"amount":120000,"currency":"VND"}
```

`merchant-c-worker` **has no credential record** in `payments-api-prod`'s authority. Even though the headers include every field and a string that looks like a signature, the server **does not know any valid secret belonging to this client** to check the MAC. It must **reject authentication**—never silently create a record or let the request proceed to business logic.

`<...>` values and timestamp `1700000000` are strictly **placeholders/test fixtures**, not currently valid requests. The `HMAC-SHA256` scheme is a **lesson-specific custom contract**, not a universal default of HTTP servers.

### 1.2. What does the server know before verification?

Right after parsing the request, the server **only knows** the sender claimed:

```text
claimedClientId = "merchant-c-worker"
claimedKeyId    = "kid_c1"
claimedMAC      = "<43-char-base64url>"
claimedTime     = "1700000000"
claimedNonce    = "<22-char-base64url>"
```

There is no proof that `merchant-c-worker` was ever registered, received a secret from the organization, or is permitted to pay out for `merchant-c`. **IDs are untrusted data** that any HTTP client can populate.

Proper model:

```text
Untrusted HTTP bytes
    -> strict parse
    -> candidate credential lookup
    -> authoritative key record & raw secret
    -> HMAC verification + freshness + atomic replay check
    -> authenticated principal
    -> authorization for effective operation
    -> business idempotency/transaction
```

If lookup returns **no record**, the chain stops before a successful HMAC check. There is no “default principal” to continue with.

### 1.3. “Unregistered” does not automatically mean “attacker”

Many real-world causes exist:

- A new partner has not finished onboarding or received credentials from the issuer.
- A client mistakenly copied a **staging** `clientId`/`keyId` into **production**.
- An ID typo involving letter case, hyphens, whitespace, or encoding.
- A new key was created in the provisioning service yet **has not activated/replicated** to verifiers.
- An old client keeps sending traffic after its credentials were revoked/purged per retention.
- An external party really is trying to spoof or enumerate client IDs.

The server should treat all unauthenticated requests **equally in security enforcement**, while internal operations can classify causes via access-restricted logs. Never infer intent from a single request, and never weaken checks to “help a new partner call the API”.

## 2. Accurately distinguishing error classes in a multi-client system

### 2.1. Classification table for verifiers and support

| Scenario | Registry / crypto | Right conclusion | Action |
| --- | --- | --- | --- |
| **Unregistered client** | No valid client principal/credential in this audience | Identity cannot be proved | Reject authentication; direct to separate onboarding, never auto-issue a secret. |
| **Registered client, unknown key ID** | Client exists yet `(audience, clientId, keyId)` is absent | Cannot select a valid secret | Reject; inspect internal rotation/configuration. |
| **Key ISSUED but not ACTIVE** | Record exists yet policy forbids verification | Not usable yet | Reject even if signer holds the raw secret. |
| **Key REVOKED or expired** | Record exists yet status/deadline forbids verification | Credential invalidated | Reject; never fall back to an old secret. |
| **Bad MAC** | Valid record exists yet expected MAC ≠ supplied MAC | Fails to prove knowledge of secret/exact request bytes | Reject; never try all other keys. |
| **Timestamp too old / too far ahead** | MAC may match, yet signedAt is outside freshness | Attempt invalid in time | Reject; never widen the window indefinitely. |
| **Nonce already claimed** | Valid MAC yet signed attempt reuses nonce | Replay/reuse per contract | Reject attempt. |
| **Registry error/timeout** | Cannot confirm current record/status | **Not proof the client does not exist** | Fail closed, surface dependency incident, return operational error per policy. |
| **Valid MAC yet missing permissions** | Principal authenticated, scope/tenant disallowed | **Authorization** failure | Do not execute on resource; typically return 403 per API. |

**Important:** `UNKNOWN_CLIENT`, `UNKNOWN_KEY`, and `BAD_MAC` are **internal** investigation codes. Public endpoints should use **one generic authentication error message**, avoiding turning the API into an oracle answering “does this client ID exist?”.

### 2.2. HTTP 401 and 403 are not interchangeable for the verifier

- **401 Unauthorized** in HTTP semantics means the request lacks valid authentication credentials for the resource and normally includes a `WWW-Authenticate` challenge matching the scheme. Despite its name, 401 is primarily an **authentication** error, not business permission denial.
- **403 Forbidden** usually fits when the server identified the principal yet **disallows** the action/resource; depending on the API, a server may choose another response to hide resource existence.
- **503 Service Unavailable** may be returned when the registry/KMS/auth dependency is down; this is an **availability failure** and should not falsely report “unknown client” as if the registry confirmed absence. Exact status codes belong in API policy.
- **400 Bad Request** fits malformed HTTP framing/header grammar before authentication, though threat models may unify public errors for malformed credentials.

Example custom challenge:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: HMAC-SHA256 realm="payments-api-prod"
Content-Type: application/problem+json

{"type":"about:blank","title":"Authentication failed","status":401}
```

`WWW-Authenticate` here illustrates a custom scheme and **does not** cause standard HTTP clients to automatically sign HMACs. Never return publicly:

```json
{"error":"unknown-client","clientId":"merchant-c-worker",
 "knownClients":["merchant-a-worker","merchant-b-worker"]}
```

Never leak client lists, secret references, key statuses, expected MACs, tenant names, or “which key ID to try”.

### 2.3. Never return 403 before establishing an authenticated principal

Without a credential record, the server has no verified principal to declare “this principal lacks permission”. A common bug:

```text
if tenantFromUrl not in clientIdString:
    return 403
else if credential unknown:
    return 401
```

This both mixes self-asserted IDs with authorization and leaks client–tenant relationships. Instead, evaluate authorization strictly from the **principal on the verified credential** and the effective tenant after authentication passes.

## 3. Client and credential lookup architecture

### 3.1. Separating client registry, credential record, and secret manager

```mermaid
flowchart TD
    A["HTTP request with clientId, keyId and HMAC"] --> P["Strict parser / validation"]
    P --> L["Credential lookup: expectedAudience + clientId + keyId"]
    L --> D{"Valid record exists?"}
    D -->|Missing| U["Authentication denied: unknown client/key"]
    D -->|Registry unavailable| O["Fail closed / dependency failure"]
    D -->|Found| K["Policy: ACTIVE/RETIRING + deadline + algorithm"]
    K -->|Invalid| U
    K -->|Permitted| S["Secret manager / HSM-backed service"]
    S --> V["Reconstruct canonical + HMAC compare"]
    V -->|MAC fail| U
    V -->|MAC pass| N["Timestamp freshness + atomic nonce claim"]
    N -->|Fail| U
    N -->|Pass| C["Authenticated principal + scopes"]
    C --> Z["Authorization: tenant, resource, action"]
    Z --> B["Business idempotency / transaction"]
```

A system may keep **ClientDirectory** and **CredentialRegistry** separate. ClientDirectory tracks whether a client has been approved and onboarded; CredentialRegistry holds key IDs/versions and secret references for that client. Ultimately, the **HMAC verifier still needs an exact permitted credential record**, not merely an existing client row.

### 3.2. Use a composite key per audience

Minimal lookup:

```text
credential = registry.lookup(
    expectedAudience,    // From server config/route, NOT a trusted claim.
    claimedClientId,     // Untrusted routing hint
    claimedKeyId         // Untrusted routing hint
)
```

Examples:

| Audience | Client ID | Key ID | Outcome |
| --- | --- | --- | --- |
| `payments-api-prod` | `merchant-a-worker` | `kid_primary` | Valid if status/MAC/policy pass. |
| `payments-api-prod` | `merchant-b-worker` | `kid_primary` | **Identical key ID text**, yet separate secret B and different principal. |
| `payments-api-staging` | `merchant-a-worker` | `kid_primary` | Different audience and potentially different secret. |
| `payments-api-prod` | `merchant-c-worker` | `kid_primary` | No record ⇒ does not authenticate. |

Looking up by `keyId` alone risks picking another client's secret or the wrong environment. Deriving audience from a caller-asserted header untied to trusted service identity allows staging clients to probe production.

### 3.3. Three rules never to skip

**No record → no key to authenticate.**

```java
// Pseudocode
Credential credential =
        registry.lookup(audience, claimedClientId, claimedKeyId);
if (credential == null) {
    return authenticationDenied();
}
```

**Never use a default/global fallback secret.**

```java
// WRONG: a fallback HMAC key for unregistered clients.
byte[] secret = credential != null
        ? credential.secret()
        : DEFAULT_HMAC_SECRET;
```

This is a critical flaw: anyone holding the default key can self-assert any `clientId` and sign requests; if the server derives its principal from that claim, it enables **identity spoofing**. Even before leaking, a shared default key widens blast radius and destroys per-client authorization.

**Never try all client secrets until one MAC matches.**

```text
for secret in everyRegisteredClientSecret:
    if HMAC(secret, canonical) == suppliedMac:
        accept claimedClientId
```

Scanning every key amplifies CPU/DoS, widens timing/key-oracle surfaces, and can misattribute identity if a MAC matches another client's secret. The verifier must **use only the exact secret record for `(audience, clientId, keyId)`** and build the principal from that verified record.

### 3.4. Without an HMAC secret, you cannot “tentatively verify a signature”

Some designs try to “use the signature to recognize a client even before registration”. With shared-secret HMAC, signatures carry no public key or independently verifiable identity. You cannot prove the sender owns a system credential **before an issued, trusted verification key exists**.

Separate enrollment protocols may use certificates, workload identity, mTLS, OAuth client credentials, or human/admin approval—those are **different trust anchors**, not treating a MAC lacking a registry record as proof of a valid client.

## 4. Authorization header and canonical contract for multiple clients

### 4.1. Custom HMAC scheme for this lesson

Define a `multi-client-v1` contract using HMAC-SHA256:

```http
Authorization: HMAC-SHA256 clientId="merchant-a-worker", keyId="kid_primary", timestamp="1700000000", nonce="<22-char-base64url>", signature="<43-char-base64url>"
```

| Parameter | Accepted value syntax | Meaning |
| --- | --- | --- |
| `clientId` | `[A-Za-z0-9_-]{1,64}` | **Claimed** identity, untrusted before MAC. |
| `keyId` | `[A-Za-z0-9_-]{1,64}` | Client's key record ID, case-sensitive. |
| `timestamp` | `[1-9][0-9]{0,11}` | Canonical decimal Unix epoch seconds. |
| `nonce` | `[A-Za-z0-9_-]{22}`, canonical 16-byte Base64URL | Attempt-specific replay protection. |
| `signature` | `[A-Za-z0-9_-]{43}`, canonical 32-byte Base64URL | HMAC-SHA256 MAC over canonical bytes. |

Auth-param **names** and scheme name are matched case-insensitively per HTTP authentication syntax, while client ID, key ID, nonce, and signature **values are case-sensitive** per contract.

The example accepts only values from a quoted ASCII allowlist, disallowing commas, escapes, or Unicode inside auth-param values. This is an **intentional subset**, not a general parser for all HTTP authentication schemes. Expanding the grammar requires a full parser rather than naive `String.split(",")`.

### 4.2. 12-line canonical request, excluding the signature from input

Request:

```http
POST /v1/payouts?tenant=merchant-a HTTP/1.1
Host: payments.example.test
Content-Type: application/json
Authorization: HMAC-SHA256 clientId="merchant-a-worker", keyId="kid_primary", timestamp="1700000000", nonce="<nonce>", signature="<mac>"
Idempotency-Key: <operation-id>
X-Content-SHA256: <sha256-body>

{"amount":50000,"currency":"VND"}
```

Canonical `multi-client-v1` has **12 UTF-8 lines**, joined by LF `\n`, with no trailing LF:

```text
HMAC-SHA256
multi-client-v1
payments-api-prod
merchant-a-worker
kid_primary
POST
/v1/payouts?tenant=merchant-a
application/json
<sha256-exact-body-base64url>
<idempotency-key-base64url>
1700000000
<nonce-base64url>
```

| Line | Field | Binding |
| --- | --- | --- |
| 1 | HMAC-SHA256 | Algorithm pinning, no downgrade. |
| 2 | `multi-client-v1` | Versioned canonical contract. |
| 3 | `payments-api-prod` | Server-policy audience, prevents cross-service use. |
| **4** | **`clientId`** | Binds claimed client ID into HMAC. |
| **5** | **`keyId`** | Binds exact key record into HMAC. |
| 6–7 | Method, raw request-target | Exact per transport contract; prevents changing resource/tenant. |
| 8–9 | Content-Type, SHA-256 of exact body | Never transforms JSON and re-hashes from object. |
| 10 | Idempotency-Key | Stable operation identity across retries. |
| 11–12 | Timestamp, nonce | Freshness and replay protection per signed attempt. |

Formula:

```text
bodyHash = Base64URL_NoPadding(SHA256(exactBodyBytes))
canonical = UTF8(join("\n", twelveFields))
signature = Base64URL_NoPadding(
    HMAC-SHA256(rawSecretFor(audience, clientId, keyId), canonical)
)
```

**Do not** feed the full `Authorization` text (which contains `signature` itself) into HMAC input, as that creates a circular dependency. The parser extracts the signed fields, and the verifier uses the **actually received method/raw URI/content type/body bytes** and matching registry record to reconstruct the canonical text. `Idempotency-Key` affects side effects and therefore **belongs in the canonical contract** when used.

### 4.3. Never derive authority from a self-asserted clientId

A dangerous bug:

```text
if request.clientId == "merchant-a-worker":
    authorize(tenant="merchant-a")
else:
    authorize(defaultTenant="merchant-b")
```

Even if `clientId` looks like a tenant name, it remains unverified data. Only after HMAC verifies with the secret from a valid record should `authenticatedPrincipal` and `allowedTenants` be read from the registry/policy:

```text
claimedClientId -> credential lookup -> valid HMAC
               -> registry.principalId -> tenant authorization
```

A client can rename or rotate `keyId` while keeping the same principal; **authorization must not couple tightly to key ID strings**.

## 5. Rejecting unregistered clients: ordering and fail-closed handling

### 5.1. An explicit processing sequence

```text
1. HTTP adapter:
   - Reject invalid framing, duplicate Authorization, Content-Type,
     Idempotency-Key, or X-Content-SHA256 per contract.
   - Bound header/body lengths and block injection/ambiguous parsing.

2. Strict parse:
   - Require HMAC-SHA256 scheme and exact required auth-params.
   - Reject duplicate parameter names (keyId and KEYID are also duplicates).
   - Validate clientId/keyId grammar, timestamp, nonce, signature.
   - All parsed clientId/keyId remain UNTRUSTED.

3. Credential lookup:
   - Use server's expectedAudience; find exact (audience, clientId, keyId).
   - Missing record -> reject authentication.
   - Store unavailable -> fail closed, report internal dependency failure.

4. Credential policy:
   - Check ACTIVE/RETIRING, notBefore/verifyUntil, algorithm/version.
   - REVOKED/expired/ISSUED -> reject.

5. Cryptography:
   - Recompute body SHA-256 over exact bytes.
   - Rebuild canonical from received request including clientId/keyId.
   - HMAC-SHA256 with raw secret from exact record.
   - Strict-decode supplied MAC to 32 bytes.
   - Compare via MessageDigest.isEqual.

6. Attempt anti-replay:
   - Check timestamp against server Clock.
   - Atomically claim nonce scoped by audience + authenticated principal.
   - Replay/bad window/store unavailable -> reject.

7. Authenticated principal -> authorization -> business transaction.
```

Whether timestamp freshness runs before or after MAC can vary by threat model and resource limits, provided no privileges are granted before MAC; **never claim a nonce or establish an authenticated principal before verifying the MAC**. In the Java demo, freshness is checked before HMAC to save work on stale timestamps, without treating a valid timestamp as proof of registration.

### 5.2. Distinguishing NOT_FOUND from dependency failures

A registry query has at least three outcome classes:

```text
FOUND(record)
NOT_FOUND (lookup succeeded, credential definitively absent)
UNAVAILABLE / TIMEOUT / STALE_UNTRUSTED
```

Never write:

```java
// WRONG: every exception is treated as an unregistered client.
try {
    return registry.lookup(audience, clientId, keyId);
} catch (Exception ignored) {
    return null; // Cannot tell outage from genuine absence.
}
```

If the registry times out, valid clients get misreported as unknown while operations misses the availability outage. Worse, some implementations turn lookup failures into a fallback secret “to keep the service running”.

Safe policy: **cannot prove credential validity → do not authenticate**. Return `503`/retryable dependency error with bounded backoff, and **never open an authentication path with a default secret**. If policy permits caching during registry outages, require **signed/authoritative revocation state, bounded validity, and explicit stale-cache risk acceptance**; especially for revoked credentials, never honor stale caches violating SLA.

### 5.3. Never let clients self-register on a side-effecting endpoint

A bootstrap flaw:

```text
if clientId not found:
    registry.create(clientId, keyId, secretFromRequest)
    accept(request)
```

This turns an unauthenticated HTTP request into a **provisioning authority**. Anyone can supply their own secret, become a “registered client”, and invoke the endpoint.

**Enrollment must be a separate workflow** with independent identity/approval. Regular HMAC requests must only verify against authority-issued credentials, never creating credentials from request-supplied data.

## 6. Unregistered clients and preventing enumeration and timing oracles

### 6.1. Why should public responses not reveal ID existence?

If an API returns:

```text
clientId missing             -> 404 Client unknown
clientId exists, keyId wrong -> 401 Unknown keyId
keyId exists, MAC wrong      -> 401 Invalid signature for known key
```

outsiders can probe thousands of client IDs to **enumerate partners**, infer environment naming, track key rotation states, or correlate leaked metadata. Client IDs are usually not secrets, yet enumeration aids targeted attacks and social engineering.

Use a uniform public response for unauthenticated credentials:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: HMAC-SHA256 realm="payments-api-prod"
Cache-Control: no-store
Content-Type: application/problem+json

{"type":"about:blank","title":"Authentication failed","status":401}
```

In access-controlled internal logs, record the **error category** and correlation ID—such as `NO_CREDENTIAL_RECORD` or `BAD_MAC`—while avoiding dumping client lists, raw `Authorization`, secrets, expected MACs, or PII. Never expose `registry.lookup(...).toString()` in responses.

### 6.2. Timing differences can become an oracle

When no record exists, the verifier often returns quickly. When a record exists, the server fetches the secret, hashes the body, and computes the HMAC, altering latency. An adversary sampling repeatedly may infer whether a client ID or key ID is registered, depending on network noise and threat model.

**You cannot truly solve this by sleeping a fixed number of milliseconds.** Load balancers, caches, GC, secret managers, and gateways introduce timing noise. Appropriate mitigations include:

- Rate limits, input size caps, concurrent lookup caps, per-source quotas, and registry protection.
- Omitting exact unknown-client/key/status reasons from HTTP responses.
- Using **`MessageDigest.isEqual`** on raw MAC bytes when a valid credential exists.
- Considering a **dummy HMAC with a fixed independent server-side dummy key** on the `NOT_FOUND` path to reduce coarse timing differences between found/not-found, if threat modeling and performance reviews call for it.
- Ensuring the dummy HMAC can **never lead to authentication success** or yield an authenticated principal for an unregistered client.
- Alerting on anomalous lookup misses, especially sequential ID scans or distributed probing.

Dummy HMAC is only a **narrow timing-leak mitigation**. It does not make the entire endpoint constant-time and can be abused to burn CPU without traffic limits.

### 6.3. Separating public responses from internal diagnostics

Layered structure:

```text
Public HTTP verdict:
  401 Authentication failed
  403 Forbidden (principal authenticated yet lacks permission)
  503 Authentication service unavailable (dependency outage)

Private audit/metric category:
  UNKNOWN_CLIENT
  UNKNOWN_KEY
  INACTIVE_CREDENTIAL
  REVOKED_CREDENTIAL
  BAD_MAC
  BAD_TIMESTAMP
  REPLAY_NONCE
  REGISTRY_UNAVAILABLE
  AUTHORIZATION_DENIED
```

Even internal categories need a **scope/tracing privacy policy**. Metrics should use error buckets rather than full `clientId`/`keyId` values as high-cardinality labels. Avoid public dashboards listing every registered customer.

## 7. Registering legitimate clients: separating onboarding and credential issuance from HMAC requests

### 7.1. Why must enrollment have a different trust anchor?

A new client **does not yet hold a system-issued shared secret**, so it cannot prove registration eligibility via an HMAC on the business API. If the API auto-issues credentials whenever a client claims an ID, attackers can register impersonations and gain privileges.

An enrollment workflow typically relies on one or more independent mechanisms:

- Human/organizational approval tied to a partner contract.
- Platform workload identity, mTLS with a trusted certificate, or an issued OAuth/OIDC identity.
- Change/approval tickets with pre-defined owner, scopes, and tenants.
- An authenticated provisioning channel delivering the secret **once** to the right client.

Not all mechanisms are required simultaneously; the choice depends on the organization and threat model. The **common rule** is that registration rights and secret delivery must never be derived from an unauthenticated HMAC request.

### 7.2. Minimal onboarding state machine

```mermaid
stateDiagram-v2
    [*] --> REQUESTED: Client requests registration via another trusted channel
    REQUESTED --> APPROVED: Verify identity, owner, and scope
    REQUESTED --> REJECTED: Fails policy
    APPROVED --> PROVISIONED: Generate ID, secret, store in protected registry
    PROVISIONED --> ACTIVE: Deliver and activate after validation
    ACTIVE --> RETIRING: Planned key rotation
    RETIRING --> REVOKED: Cutover or revoke
    ACTIVE --> REVOKED: Emergency compromise/revocation
    PROVISIONED --> REVOKED: Cancel unused credential
```

`REQUESTED` or `PROVISIONED` **is not ACTIVE**. If a new partner was approved yet has not received its key or verifiers are not ready, requests using the unactivated `keyId` must be rejected. Never let requests pass just because a ticket says “onboarding soon”.

### 7.3. Least-privilege provisioning workflow

1. **Verify the partner/workload** via an independent mechanism. Approve `audience`, `principalId`, tenant, and actions; never let clients self-attach `role=admin`.
2. **Assign `clientId`** in the proper namespace with unique ownership.
3. **Generate an opaque `keyId`** and an **independent raw HMAC secret** using a CSPRNG; never use IDs or Base64URL text as secrets.
4. **Store the raw secret securely** (secret manager, KMS/HSM-backed service, or least-privilege store). Registry maps `(audience, clientId, keyId) → secretReference + principal + scopes + status`.
5. **Deliver the credential over a protected channel**, limiting view count and never logging secrets in UI/gateway/CI.
6. **Activate at the proper time**, syncing to all verifiers; test a real signed request in test/canary.
7. **Test authorization:** valid client succeeds in its allowed tenant and fails in another tenant; onboarding “succeeding” never grants access to every resource.
8. **Configure lifecycle:** rotation deadlines, revocation, auditing, config/approval history, and support procedures.

### 7.4. Registration races and eventual consistency

Suppose the issuer just created client C in the primary registry, yet one region has not received the key:

```text
T0  Registry primary: (payments-api-prod, C, K) -> ACTIVE
T1  Gateway region A: registry revision 21 -> FOUND
T1  Gateway region B: registry revision 20 -> NOT_FOUND
T2  Client C sends two requests through load balancer
    -> Region A accepts if HMAC matches
    -> Region B rejects "Authentication failed"
```

This can be a **propagation/rollout** issue rather than proof C is unapproved or malicious. Right approach:

- Do not announce “client ready” until expected verifiers/regions **have received the credential** and passed checks.
- Track registry revisions/generations to verify synchronization; canary before live traffic.
- Distinguish `NOT_FOUND` from a **trusted authority** vs. `NOT_FOUND` from a **stale replica without freshness guarantees**.
- Bound negative caching of unknown IDs during onboarding with sensible TTLs/invalidation.
- While a region lags, route to ready regions per policy or return controlled retryable errors; **never use a fallback secret**.
- For key revocation/compromise, **stale ACTIVE** is far more dangerous than false unknown: pick revocation SLAs and consistency accordingly, failing closed when state cannot be proved.

### 7.5. Managing multiple clients and multiple key IDs under one principal

A registered client can hold K_old and K_new during rotation. Client ID stays constant; key ID changes per version:

```text
ClientDirectory:
  merchant-a-worker -> principal=svc-merchant-a

CredentialRegistry:
  (payments-api-prod, merchant-a-worker, K_old) -> RETIRING
  (payments-api-prod, merchant-a-worker, K_new) -> ACTIVE
```

**Do not treat an unknown key ID as a new client** when the client already holds other keys; for authentication, requests claiming K_unknown must still be rejected. **Never try K_old/K_new for a request asserting K_unknown**. To debug, the client should inspect its key ID and key status through an authenticated admin channel.

## 8. Java 17: registered and unregistered clients through one shared verifier

`MultiClientUnknownDemo.java` models HTTP requests using Java records. It opens no sockets; instead `WireRequest` preserves a **list of `Authorization` field lines** to detect duplicate headers, and `Operation` holds method/raw URI/Content-Type/body/Idempotency-Key.

Core goals:

- Registered clients `merchant-a-worker` and `merchant-b-worker` can share the **same key ID text** `kid_shared` while having **independent secrets** and distinct principals/tenants.
- `merchant-c-worker` generates its own secret and signs a **mathematically valid** HMAC with its own secret, yet **has no registry record** ⇒ authentication is rejected.
- Changing `clientId` from A to B while keeping A's signature must fail, even with identical key ID text.
- `ISSUED`/`REVOKED` keys must be rejected even if HMACs compute from raw secrets.
- Registry unavailable errors must never turn into “allow unknown client” or a default key.
- Valid MAC establishes only the authenticated principal for tenant checks; it never permits payouts in another tenant.
- Timestamps/nonces are checked, claiming nonces only after valid MAC; the demo uses RAM and is **not production-ready**.

### 8.1. Complete Java 17 code

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.Arrays;
import java.util.Base64;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class MultiClientUnknownDemo {
    private static final String AUDIENCE = "payments-api-prod";
    private static final long PAST = 300L;
    private static final long FUTURE = 60L;

    private static final Pattern ID =
            Pattern.compile("[A-Za-z0-9_-]{1,64}");
    private static final Pattern EPOCH =
            Pattern.compile("[1-9][0-9]{0,11}");
    private static final Pattern TARGET =
            Pattern.compile("/v1/payouts\\?tenant=[A-Za-z0-9_-]{1,64}");

    // Accepts only auth-param subset with quoted ASCII-safe values.
    private static final Pattern SCHEME = Pattern.compile(
            "(?i)^HMAC-SHA256[ \\t]+(.+)$");
    private static final Pattern PARAM = Pattern.compile(
            "^[ \\t]*([A-Za-z][A-Za-z0-9_-]*)[ \\t]*"
            + "=[ \\t]*\"([A-Za-z0-9_-]+)\"[ \\t]*$");

    private static final Base64.Encoder ENCODER =
            Base64.getUrlEncoder().withoutPadding();
    private static final Base64.Decoder DECODER =
            Base64.getUrlDecoder();

    private MultiClientUnknownDemo() {}

    enum Status { ISSUED, ACTIVE, REVOKED }
    enum Verdict {
        ACCEPTED,
        INVALID_INPUT,             // HTTP adapter/parser
        AUTHENTICATION_FAILED,     // Unknown client/key, revoked, bad MAC
        OUTSIDE_WINDOW,            // Timestamp policy
        REPLAYED,                  // Nonce already claimed
        FORBIDDEN,                 // Authenticated but no tenant permission
        DEPENDENCY_UNAVAILABLE     // Registry unavailable
    }

    record CredentialKey(
            String audience, String clientId, String keyId) {}

    record Credential(
            CredentialKey key, String principalId,
            String allowedTenant, byte[] rawSecret, Status status) {
        Credential {
            rawSecret = Objects.requireNonNull(rawSecret).clone();
        }
        @Override public byte[] rawSecret() {
            return rawSecret.clone();
        }
    }

    record Operation(
            String method, String rawTarget, String contentType,
            byte[] body, String idempotencyKey) {
        Operation {
            body = Objects.requireNonNull(body).clone();
        }
        @Override public byte[] body() {
            return body.clone();
        }
    }

    record AuthFields(
            String clientId, String keyId, String timestamp,
            String nonce, String signature) {}

    record WireRequest(
            Operation operation, List<String> authorizationHeaders,
            String bodyHashHeader) {
        WireRequest {
            authorizationHeaders =
                    List.copyOf(authorizationHeaders);
        }
    }

    static final class RegistryUnavailable
            extends RuntimeException {
        RegistryUnavailable() {
            super("Credential registry unavailable");
        }
    }

    static final class CredentialRegistry {
        private final ConcurrentMap<CredentialKey, Credential> entries =
                new ConcurrentHashMap<>();
        private volatile boolean available = true;

        void register(Credential credential) {
            if (entries.putIfAbsent(
                    credential.key(), credential) != null) {
                throw new IllegalArgumentException(
                        "Duplicate credential record");
            }
        }

        Credential lookup(CredentialKey key) {
            if (!available) {
                throw new RegistryUnavailable();
            }
            return entries.get(key);
        }

        void setAvailable(boolean next) {
            available = next;
        }
        // Demo only: no secret manager, replication, status revision.
    }

    static final class DemoNonceStore {
        private final Set<String> used =
                ConcurrentHashMap.newKeySet();

        boolean claim(String principal, String nonce) {
            return used.add(AUDIENCE + "|" + principal + "|" + nonce);
        }
        // No TTL/durability/failover, single JVM only.
    }

    static byte[] randomBytes(SecureRandom random, int count) {
        byte[] result = new byte[count];
        random.nextBytes(result);
        return result;
    }

    static String freshNonce(SecureRandom random) {
        byte[] bytes = randomBytes(random, 16);
        String text = ENCODER.encodeToString(bytes);
        Arrays.fill(bytes, (byte) 0);
        return text;
    }

    static byte[] strictB64(
            String text, int expectedText, int expectedBytes) {
        if (text == null || text.length() != expectedText
                || !text.matches("[A-Za-z0-9_-]+")) {
            throw new IllegalArgumentException(
                    "Invalid Base64URL text");
        }
        byte[] decoded = DECODER.decode(text);
        if (decoded.length != expectedBytes
                || !ENCODER.encodeToString(decoded).equals(text)) {
            throw new IllegalArgumentException(
                    "Noncanonical Base64URL");
        }
        return decoded;
    }

    static void validateOperation(Operation op) {
        if (op == null || !"POST".equals(op.method())
                || op.rawTarget() == null
                || !TARGET.matcher(op.rawTarget()).matches()
                || !"application/json".equals(op.contentType())) {
            throw new IllegalArgumentException(
                    "Wrong method/URI/content type");
        }
        if (op.body().length == 0 || op.body().length > 1_048_576) {
            throw new IllegalArgumentException("Invalid body size");
        }
        strictB64(op.idempotencyKey(), 22, 16);
    }

    static AuthFields parseAuthorization(List<String> fields) {
        if (fields == null || fields.size() != 1
                || fields.get(0) == null) {
            throw new IllegalArgumentException(
                    "Exactly one Authorization field required");
        }
        String value = fields.get(0);
        if (value.length() > 512) {
            throw new IllegalArgumentException("Auth field too long");
        }
        for (int i = 0; i < value.length(); i++) {
            char c = value.charAt(i);
            if (c > 126 || (c < 32 && c != '\t')) {
                throw new IllegalArgumentException(
                        "Unsafe Authorization character");
            }
        }
        Matcher scheme = SCHEME.matcher(value);
        if (!scheme.matches()) {
            throw new IllegalArgumentException(
                    "Unsupported authentication scheme");
        }

        // Under this contract, quoted values cannot contain commas/escapes.
        String[] parts = scheme.group(1).split(",", -1);
        if (parts.length != 5) {
            throw new IllegalArgumentException(
                    "Exactly five auth-params required");
        }
        Map<String, String> params = new HashMap<>();
        Set<String> allowed = Set.of(
                "clientid", "keyid", "timestamp", "nonce", "signature");
        for (String part : parts) {
            Matcher param = PARAM.matcher(part);
            if (!param.matches()) {
                throw new IllegalArgumentException(
                        "Malformed auth-param");
            }
            String name =
                    param.group(1).toLowerCase(Locale.ROOT);
            if (!allowed.contains(name)
                    || params.putIfAbsent(
                            name, param.group(2)) != null) {
                throw new IllegalArgumentException(
                        "Unknown or duplicate auth-param");
            }
        }

        AuthFields auth = new AuthFields(
                params.get("clientid"),
                params.get("keyid"),
                params.get("timestamp"),
                params.get("nonce"),
                params.get("signature"));
        if (auth.clientId() == null
                || !ID.matcher(auth.clientId()).matches()
                || auth.keyId() == null
                || !ID.matcher(auth.keyId()).matches()
                || auth.timestamp() == null
                || !EPOCH.matcher(auth.timestamp()).matches()) {
            throw new IllegalArgumentException(
                    "Invalid client/key/timestamp");
        }
        strictB64(auth.nonce(), 22, 16);
        strictB64(auth.signature(), 43, 32);
        return auth;
    }

    static byte[] sha256(byte[] raw)
            throws GeneralSecurityException {
        return MessageDigest.getInstance("SHA-256").digest(raw);
    }

    static String canonical(
            Operation op, AuthFields auth, String bodyHash) {
        validateOperation(op);
        if (!ID.matcher(auth.clientId()).matches()
                || !ID.matcher(auth.keyId()).matches()
                || !EPOCH.matcher(auth.timestamp()).matches()) {
            throw new IllegalArgumentException("Bad auth fields");
        }
        strictB64(auth.nonce(), 22, 16);
        strictB64(bodyHash, 43, 32);
        return String.join("\n",
                "HMAC-SHA256",
                "multi-client-v1",
                AUDIENCE,
                auth.clientId(),  // MAC binds claimed client identity.
                auth.keyId(),     // MAC binds selected key record.
                op.method(),
                op.rawTarget(),
                op.contentType(),
                bodyHash,
                op.idempotencyKey(),
                auth.timestamp(),
                auth.nonce());
        // 12 UTF-8 lines joined with LF, no terminal LF.
    }

    static byte[] hmac(byte[] secret, String canonicalText)
            throws GeneralSecurityException {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));
        return mac.doFinal(
                canonicalText.getBytes(StandardCharsets.UTF_8));
    }

    static String authHeader(AuthFields auth) {
        return "HMAC-SHA256 "
                + "clientId=\"" + auth.clientId() + "\", "
                + "keyId=\"" + auth.keyId() + "\", "
                + "timestamp=\"" + auth.timestamp() + "\", "
                + "nonce=\"" + auth.nonce() + "\", "
                + "signature=\"" + auth.signature() + "\"";
    }

    // Signer only simulates the algorithm. An unregistered client can
    // compute a MAC with its own secret, yet the verifier distrusts it.
    static WireRequest sign(
            Credential credential, Operation operation,
            Clock clock, SecureRandom random)
            throws GeneralSecurityException {
        validateOperation(operation);
        String timestamp = Long.toString(
                Instant.now(clock).getEpochSecond());
        String nonce = freshNonce(random);
        String bodyHash = ENCODER.encodeToString(
                sha256(operation.body()));

        AuthFields unsigned = new AuthFields(
                credential.key().clientId(),
                credential.key().keyId(),
                timestamp, nonce, "");
        String signature = ENCODER.encodeToString(
                hmac(credential.rawSecret(),
                        canonical(operation, unsigned, bodyHash)));
        AuthFields signed = new AuthFields(
                unsigned.clientId(), unsigned.keyId(),
                timestamp, nonce, signature);
        return new WireRequest(
                operation, List.of(authHeader(signed)), bodyHash);
    }

    static Verdict verify(
            WireRequest received, CredentialRegistry registry,
            Clock serverClock, DemoNonceStore nonces)
            throws GeneralSecurityException {
        try {
            validateOperation(received.operation());
            AuthFields auth =
                    parseAuthorization(received.authorizationHeaders());

            // clientId/keyId are untrusted: used for lookup only.
            CredentialKey lookup = new CredentialKey(
                    AUDIENCE, auth.clientId(), auth.keyId());
            Credential record = registry.lookup(lookup);
            if (record == null || record.status() != Status.ACTIVE) {
                // No default secret, never try another client's key.
                return Verdict.AUTHENTICATION_FAILED;
            }

            long now = Instant.now(serverClock).getEpochSecond();
            long signedAt = Long.parseLong(auth.timestamp());
            if (signedAt < Math.subtractExact(now, PAST)
                    || signedAt > Math.addExact(now, FUTURE)) {
                return Verdict.OUTSIDE_WINDOW;
            }

            byte[] actualDigest = sha256(
                    received.operation().body());
            byte[] declaredDigest =
                    strictB64(received.bodyHashHeader(), 43, 32);
            if (!MessageDigest.isEqual(
                    actualDigest, declaredDigest)) {
                return Verdict.AUTHENTICATION_FAILED;
            }

            String expectedBodyHash =
                    ENCODER.encodeToString(actualDigest);
            byte[] expectedMac = hmac(
                    record.rawSecret(),
                    canonical(received.operation(),
                            auth, expectedBodyHash));
            byte[] suppliedMac =
                    strictB64(auth.signature(), 43, 32);
            if (!MessageDigest.isEqual(expectedMac, suppliedMac)) {
                return Verdict.AUTHENTICATION_FAILED;
            }

            // Only a valid MAC yields principal and claims nonce.
            if (!nonces.claim(record.principalId(), auth.nonce())) {
                return Verdict.REPLAYED;
            }

            String rawTarget = received.operation().rawTarget();
            String tenant = rawTarget.substring(
                    rawTarget.indexOf("tenant=") + "tenant=".length());
            if (!record.allowedTenant().equals(tenant)) {
                return Verdict.FORBIDDEN;
            }
            return Verdict.ACCEPTED;
        } catch (RegistryUnavailable ex) {
            // DO NOT pretend unknown client, DO NOT fallback.
            return Verdict.DEPENDENCY_UNAVAILABLE;
        } catch (IllegalArgumentException | ArithmeticException ex) {
            return Verdict.INVALID_INPUT;
        }
    }

    static Verdict handle(
            WireRequest received, CredentialRegistry registry,
            Clock clock, DemoNonceStore nonceStore,
            AtomicInteger demoPayoutCount)
            throws GeneralSecurityException {
        Verdict verdict = verify(
                received, registry, clock, nonceStore);
        if (verdict == Verdict.ACCEPTED) {
            // Simulates side effect only; NO idempotency store here.
            demoPayoutCount.incrementAndGet();
        }
        return verdict;
    }

    static Clock at(long timestamp) {
        return Clock.fixed(
                Instant.ofEpochSecond(timestamp), ZoneOffset.UTC);
    }

    static Credential sample(
            SecureRandom random, String client, String keyId,
            String principal, String tenant, Status status) {
        return new Credential(
                new CredentialKey(AUDIENCE, client, keyId),
                principal, tenant, randomBytes(random, 32), status);
    }

    public static void main(String[] args)
            throws GeneralSecurityException {
        long t0 = 1_700_000_000L; // Test fixture, not current time.
        SecureRandom random = new SecureRandom();
        Clock clock = at(t0);
        CredentialRegistry registry = new CredentialRegistry();
        DemoNonceStore nonces = new DemoNonceStore();
        AtomicInteger payoutCount = new AtomicInteger();

        // Two registered clients share SAME text keyId yet differ in secret.
        Credential clientA = sample(random,
                "merchant-a-worker", "kid_shared",
                "svc-merchant-a", "merchant-a", Status.ACTIVE);
        Credential clientB = sample(random,
                "merchant-b-worker", "kid_shared",
                "svc-merchant-b", "merchant-b", Status.ACTIVE);
        registry.register(clientA);
        registry.register(clientB);

        Operation operationA = new Operation(
                "POST", "/v1/payouts?tenant=merchant-a",
                "application/json",
                "{\"amount\":50000,\"currency\":\"VND\"}"
                        .getBytes(StandardCharsets.UTF_8),
                freshNonce(random));

        WireRequest validA =
                sign(clientA, operationA, clock, random);
        System.out.println("Registered client A: "
                + handle(validA, registry, clock, nonces, payoutCount));

        // Client B has same keyId text yet different secret/principal/tenant.
        Operation ownOperationB = new Operation(
                "POST", "/v1/payouts?tenant=merchant-b",
                "application/json", operationA.body(), freshNonce(random));
        WireRequest validB = sign(clientB, ownOperationB, clock, random);
        System.out.println("Registered client B: "
                + verify(validB, registry, clock, nonces));

        // HMAC generated by client C itself may be mathematically valid,
        // yet C is not registered by issuer -> cannot authenticate.
        Credential clientCUnregistered = sample(random,
                "merchant-c-worker", "kid_c1",
                "svc-merchant-c", "merchant-c", Status.ACTIVE);
        WireRequest unknown =
                sign(clientCUnregistered, operationA, clock, random);
        int countBeforeUnknown = payoutCount.get();
        System.out.println("Unregistered client C: "
                + handle(unknown, registry,
                        clock, nonces, payoutCount));
        System.out.println("Unknown client caused no payout: "
                + (payoutCount.get() == countBeforeUnknown));

        // Registered client claiming a keyId absent from the registry.
        WireRequest unknownKey = new WireRequest(
                operationA,
                List.of(validA.authorizationHeaders().get(0)
                        .replace("keyId=\"kid_shared\"",
                                 "keyId=\"kid_missing\"")),
                validA.bodyHashHeader());
        System.out.println("Unknown keyId for A: "
                + verify(unknownKey, registry, clock, nonces));

        // Both A and B share keyId text. Changing clientId while keeping
        // A's signature must not resolve into B's credential.
        WireRequest changedClient = new WireRequest(
                operationA,
                List.of(validA.authorizationHeaders().get(0)
                        .replace("clientId=\"merchant-a-worker\"",
                                 "clientId=\"merchant-b-worker\"")),
                validA.bodyHashHeader());
        System.out.println("Changed claimed clientId: "
                + verify(changedClient, registry, clock, nonces));

        Credential revoked = sample(random,
                "blocked-worker", "kid_blocked",
                "svc-blocked", "merchant-a", Status.REVOKED);
        registry.register(revoked);
        System.out.println("Revoked credential: "
                + verify(sign(revoked, operationA, clock, random),
                        registry, clock, nonces));

        // Same signed attempt with same nonce is replayed.
        System.out.println("Replay registered attempt: "
                + verify(validA, registry, clock, nonces));

        // Client A signs validly yet requests unauthorized tenant B.
        Operation operationB = new Operation(
                operationA.method(),
                "/v1/payouts?tenant=merchant-b",
                operationA.contentType(), operationA.body(),
                operationA.idempotencyKey());
        System.out.println("Valid MAC, tenant forbidden: "
                + verify(sign(clientA, operationB, clock, random),
                        registry, clock, nonces));

        // Two Authorization fields create ambiguity.
        WireRequest duplicateHeader = new WireRequest(
                operationA,
                List.of(validA.authorizationHeaders().get(0),
                        validA.authorizationHeaders().get(0)),
                validA.bodyHashHeader());
        System.out.println("Duplicate Authorization: "
                + verify(duplicateHeader, registry, clock, nonces));

        WireRequest duplicateParam = new WireRequest(
                operationA, List.of(validA.authorizationHeaders().get(0)
                        + ", CLIENTID=\"merchant-a-worker\""),
                validA.bodyHashHeader());
        System.out.println("Duplicate auth-param: "
                + verify(duplicateParam, registry, clock, nonces));

        WireRequest tooOld = sign(
                clientA, operationA, at(t0 - 400), random);
        System.out.println("Expired timestamp: "
                + verify(tooOld, registry, clock, nonces));

        // Never treat a registry outage as an unknown client.
        WireRequest duringOutage =
                sign(clientA, operationA, clock, random);
        registry.setAvailable(false);
        System.out.println("Registry outage: "
                + verify(duringOutage, registry, clock, nonces));
        registry.setAvailable(true);
        System.out.println("After registry recovery: "
                + verify(duringOutage, registry, clock, nonces));

        System.out.println("Mock payout count (A only): "
                + payoutCount.get());
    }
}
```

Expected output (actual raw secrets/nonces are randomly generated):

```text
Registered client A: ACCEPTED
Registered client B: ACCEPTED
Unregistered client C: AUTHENTICATION_FAILED
Unknown client caused no payout: true
Unknown keyId for A: AUTHENTICATION_FAILED
Changed claimed clientId: AUTHENTICATION_FAILED
Revoked credential: AUTHENTICATION_FAILED
Replay registered attempt: REPLAYED
Valid MAC, tenant forbidden: FORBIDDEN
Duplicate Authorization: INVALID_INPUT
Duplicate auth-param: INVALID_INPUT
Expired timestamp: OUTSIDE_WINDOW
Registry outage: DEPENDENCY_UNAVAILABLE
After registry recovery: ACCEPTED
Mock payout count (A only): 1
```

### 8.2. Why can an unregistered client not “self-prove” with HMAC?

This block is the crux:

```java
CredentialKey lookup = new CredentialKey(
        AUDIENCE, auth.clientId(), auth.keyId());
Credential record = registry.lookup(lookup);
if (record == null || record.status() != Status.ACTIVE) {
    return Verdict.AUTHENTICATION_FAILED;
}
```

Client C knows its own secret C and computes `HMAC(S_C, M)` mathematically correctly. Yet the authority **has never issued/registered S_C** for identity C. The server cannot turn a self-signed tag into proof that C belongs to the system. Nor may it use a default secret, read a raw secret sent in the request, or auto-create a registry record.

### 8.3. Matching key ID text yet distinct identities must stay independent

Two records:

```text
(payments-api-prod, merchant-a-worker, kid_shared) -> rawSecret A
(payments-api-prod, merchant-b-worker, kid_shared) -> rawSecret B
```

A request signed with A whose `clientId` was mutated to B looks up **secret B**; the canonical string contains **clientId B**, so the expected MAC differs from the old MAC and verification fails. If secrets A and B were mistakenly issued identically, **signing `clientId` in canonical** still binds identity yet **cannot compensate for reusing the same shared secret**; independent raw secrets must be provisioned.

### 8.4. Internal demo responses differ from production HTTP

The `Verdict` enum makes the educational demo easy to observe. In public production systems, `AUTHENTICATION_FAILED` errors should map to a uniform response, hiding whether the client or key was unknown. `DEPENDENCY_UNAVAILABLE` should trigger operational alerts and an appropriate status (e.g., 503), **never letting the request proceed**.

`DemoNonceStore` has no TTL, persistence, or cross-node consistency; `CredentialRegistry` lacks a secret manager, key-rotation lifecycle, and replication. The code does not yet validate HTTP framing, duplicate non-Authorization headers, dynamic principal role scopes, or transactional idempotency. `handle` merely increments a **simulated counter** on acceptance and does not represent a safe payment API.

Never turn `ACCEPTED` into a real payout without an **atomic idempotency store**, full business authorization, transaction control, and downstream side-effect safeguards.

## 9. Multi-client: proxies/gateways and trust boundaries

### 9.1. Never accept self-asserted client identity from proxies or callers

An HTTP gateway might forward an authenticated identity to the backend via an internal header:

```http
X-Authenticated-Principal: svc-merchant-a
X-Verified-Key-Id: kid_shared
```

If the gateway **did not verify HMAC**, or the backend trusts that header straight from the Internet, anyone can send `X-Authenticated-Principal: svc-merchant-a` to impersonate. Choose a clean model:

- **Edge verifier:** gateway strictly parses `Authorization`, looks up `(audience, clientId, keyId)`, checks MAC/timestamp/nonce, builds the principal from the record, then strips any Internet-supplied internal headers and forwards verified metadata over a tamper-resistant channel (mTLS or an integrity-protected authenticated internal connection).
- **Backend verifier:** gateway forwards the **signed raw request data** or trusted original metadata intact, never replacing `Authorization` with Bearer/Basic while expecting the backend to verify the original HMAC.
- **Delegation/translation:** if the edge exchanges HMAC for an internal credential/token, define a **dedicated protocol** with audience/principal binding, TTL, permissions, auditing, and proof of origin. Never treat the initial header's `clientId` string as already verified.

Specifically, **an unregistered client cannot become a registered client by adding `X-Client-Id`**. User-controlled headers are merely inputs to the verifier; they carry no authority to insert records or authenticate.

### 9.2. The same URI can be interpreted differently between gateway and backend

Suppose the signer signs:

```text
POST /public/v1/payouts?tenant=merchant-a
Body bytes B1, Content-Type application/json
```

Yet the gateway forwards:

```text
POST /internal/v1/payouts?tenant=merchant-a
Body bytes B2 after transformation
```

If the backend verifier computes HMAC over `/internal/...` and B2, the MAC mismatches, **even when the credential exists**. Never misdiagnose every MAC mismatch as an “unregistered client” or issue a new secret to paper over canonicalization bugs.

Conversely, if the gateway verifies the original raw URI while the backend executes on **another tenant** due to route rewriting, authentication success does not guarantee **authorization for the effective tenant**. The backend must bind identity and effective operation at the checked trust boundary.

### 9.3. Unknown-client floods must be stopped before expensive crypto paths

Hundreds of thousands of requests with random `clientId`s can cause:

- Registry cache misses, query load, and connection-pool exhaustion.
- Excessive Secret Manager/KMS lookups if queries are unbounded.
- Extreme tracing/logging cardinality.
- CPU spikes if dummy HMACs run without rate limits.
- Filling the nonce store if the server claims nonces **before MAC**, even when the client does not exist.

Mitigations:

```text
Edge limits:
    request/header/body sizes
    per-source / per-network / API route rate limit
    max concurrent auth lookups + timeouts
    allowed authentication scheme + strict grammar

Credential lookup:
    bounded cache for negative results, with onboarding-appropriate TTL
    bulkheads/circuit breakers for registry
    no KMS lookup for non-existent records
    no global fallback key, no full-registry scan

Replay store:
    claim nonce only AFTER successful MAC with registered credential

Observability:
    aggregate unknown-client rate; sample logs
    do not create a time series per arbitrary claimed clientId
```

Do not use “filtering out clientIds absent from a static known list” as the sole security control: lists go stale, and legitimate provisioning must continue working. The authoritative registry and credential policy govern access.

## 10. Replays, retries, key rotation, and unregistered clients

### 10.1. Unauthenticated clients have no trusted nonce identity

The nonce store should scope by **authenticated principal**, such as:

```text
nonceScope = (expectedAudience, credentialRecord.principalId, nonce)
```

If an unregistered client's request is rejected at lookup, the server has no valid principal to claim a nonce. Using raw external `clientId` as a nonce namespace lets an attacker allocate countless fake keys to bloat memory or collide on a victim's ID.

For the same reason, **never insert unknown-client requests into the business idempotency store** merely because they carry `Idempotency-Key`. Operation keys only have meaning inside the **namespace of an authenticated principal**; prior to that they are untrusted data.

### 10.2. When a client finishes onboarding and retries

Suppose:

```text
T1: C is not yet registered by the issuer.
    Request #1 claims clientId=C, keyId=K -> 401.
    Zero business commit.

T2: Issuer approves C and provisions new credential K_new/S_new.

T3: Client sends request #2:
    clientId=C, keyId=K_new,
    fresh timestamp, fresh nonce,
    fresh MAC computed with S_new.
```

Request #1 **does not retroactively become valid** just because client C later appears in the registry. It was never authenticated and must not be queued for blind replay once C receives a secret. The client must issue a **fresh signed attempt** conforming to the current contract and authorization.

If request #1 was actually from an already-registered client where regional registry lag caused a false unknown, resolve the consistency issue; **never assume** whether the request committed if the system shows desynchronization. For side-effecting APIs, check operation status and idempotency at the authoritative source.

### 10.3. Rotation: client exists yet key ID is unknown

During planned rotation:

```text
Registered Client C:
  K_old / S_old -> RETIRING, until cutover
  K_new / S_new -> ISSUED or ACTIVE
```

If a verifier has not received K_new yet, requests with `clientId=C, keyId=K_new` may be internally classified as `UNKNOWN_KEY`. That is never a reason to enable K_new by **skipping policy checks** or trying all of C's secrets. K_new is accepted only after the record **has been activated by the authority and propagated** to verifiers per plan.

When retrying after rotation:

- Pick the key ID and corresponding secret **currently permitted for signing**.
- Keep the same `Idempotency-Key` for the **same logical operation**, if supported by the API.
- Generate a fresh timestamp/nonce and re-sign the canonical string with the new key ID.
- Business idempotency namespaces should key on **stable principal/audience/operation key**, not tightly coupled to key ID.
- Check authorization on the current attempt, even when returning a prior stored result.

### 10.4. Credential status and client registration are two distinct layers

A client may be **registered**, yet all its keys are `REVOKED`. That **grants zero API access** merely because `ClientDirectory.exists(clientId)` returns true. In some systems, client records stay around for auditing after credentials are revoked; the verifier must validate **an allowed credential and valid MAC**.

Conversely, an unregistered client can send a `keyId` matching another client's record; that grants it no identity. In a composite registry, `(audience, C_unknown, K_existing)` still yields no record and the request is rejected.

## 11. Troubleshooting and onboarding operations guide

### 11.1. Scenario: partner reports “received secret yet always getting 401”

A runbook that never exposes secrets can follow this order:

```text
RUNBOOK: HMAC client onboarding 401

1. Verify API endpoint/audience:
   - Production or staging? Which host/route?
   - Where does the gateway verify? Any proxy rewrites?

2. Verify provisioning ONLY via authenticated admin channels:
   - Client ID / principal ownership / approval.
   - Credential key ID in the exact audience.
   - Status ISSUED/ACTIVE/RETIRING/REVOKED?
   - notBefore, verifyUntil, policy revision.

3. Verify propagation:
   - Do all verifier regions hold the record?
   - Is a negative cache holding a stale NOT_FOUND?
   - Which secret reference/version is allowed to load?

4. Verify signer:
   - Is client using exact pair keyId + raw secret?
   - Is secret Base64URL-decoded to bytes rather than used as raw Base64 text?
   - Do canonical contract version and algorithm match server?
   - Are signed method, raw target, Content-Type, body hash, timestamp/nonce,
     and Idempotency-Key exact?

5. Verify crypto and replay:
   - 43-char Base64URL MAC, strict decode?
   - Server clock/skew and nonce reuse?
   - Is client retrying the exact old Authorization header?

6. Verify authz:
   - Is client granted target scope/action/tenant?
   - Does effective resource differ from signed target after gateway rewrite?

7. Never:
   - Ask partner to send raw secret in tickets/chat.
   - Auto-register clients when requests return 401.
   - Disable MAC/nonce/credential status "to unblock testing".
```

Good internal logs record `correlationId`, `route/audience`, `registryRevision`, `errorCategory`, and a policy-redacted fingerprint of the client ID. **You never need to log the expected MAC or full `Authorization`** to investigate.

### 11.2. When registry reports NOT_FOUND yet issuer confirms provisioned

Hypotheses to check:

| Hypothesis | Symptom | Resolution |
| --- | --- | --- |
| Wrong audience | Client uses staging key against prod | Fix target config and provision in right environment; never loosen canonical rules arbitrarily. |
| Wrong ID character casing | `merchant-A` ≠ `merchant-a` | Preserve exact case; verify SDK config, no silent lowercasing. |
| Key not yet ACTIVE | Record is ISSUED/PENDING | Complete activation workflow; do not bypass status. |
| Regional registry stale | Revision lags behind authority | Wait/reroute/repair propagation per policy; never fall back. |
| Stale negative cache | `NOT_FOUND` cached prior to provisioning | Proper invalidation/TTL; test onboarding readiness. |
| Wrong secret bytes | Bad MAC despite existing record | Decode raw secret properly; compare test vectors **without leaking secrets**. |
| Gateway alters header/URI/body | MAC or scheme mismatch | Fix verification point or forwarding contract. |
| Credential revoked | Mathematically valid MAC yet disallowed | Never auto-reactivate; issue new credential per policy. |
| Issuer assigned wrong principal | Record exists yet tenant/permission wrong | Fix enrollment/policy with audit; never trust claimed tenant. |

In multi-node systems, **false unknown** is an availability bug. Yet “fixing” it by accepting unknown IDs is a far worse **authentication** vulnerability.

### 11.3. Telemetry needed without exposing client lists

| Suggested signal | Goal |
| --- | --- |
| `hmac_auth_attempt_total{outcome="success|failed"}` | Track authentication trends. |
| `hmac_auth_failure_total{category="unknown|bad_mac|revoked|replay"}` | Internal diagnosis without exposing IDs. |
| `hmac_registry_lookup_total{result="found|not_found|unavailable"}` | Detect dependency errors and unknown-client floods. |
| `hmac_registry_revision` per verifier | Spot nodes/regions missing new clients. |
| `hmac_onboarding_activation_lag_seconds` | Measure lag from provisioning to readiness. |
| `hmac_nonce_claim_failure_total` | Detect replays or nonce-store failures. |
| `hmac_authz_denied_total{route=...}` | Separate authorization from authentication. |
| `hmac_key_rotation_status` | Track ACTIVE/RETIRING/REVOKED keys. |

Metric names are illustrative, not a mandatory API contract. Never attach arbitrary IDs from unauthenticated requests as labels, as that causes **cardinality explosions** and metadata leaks. Log suppression/rate limiting must preserve baseline investigative evidence during brute-force floods.

## 12. Threat model: bypass paths around unknown-client errors

| Attack / mistake | Scenario | Defense |
| --- | --- | --- |
| **Default secret fallback** | Client missing ⇒ verifier uses shared default key. | Missing record → reject; never fall back. |
| **Dynamic self-registration** | Request carrying self-asserted secret gets added to registry. | Provision via independent workflow verifying identity/scopes. |
| **Client ID spoofing** | Header claims client A while signing with secret B. | Composite lookup, signed clientId, record-exact secret. |
| **Key ID collision** | Clients A and B share keyId text. | Lookup includes audience/clientId/keyId. |
| **Cross-environment credential use** | Staging client calls production. | Audience binding, environment-separated registries and secrets. |
| **Enumeration** | Attacker probes timing/error differences for unknown client/key/MAC. | Uniform public errors, rate limits, timing review. |
| **CPU/registry exhaustion** | Flood of fake IDs triggers lookups/KMS/dummy MACs. | Input caps, bounded lookups, rate controls, bulkheads. |
| **Nonce-store DoS** | Claiming nonces for every unauthenticated ID. | Claim only AFTER valid MAC against a registered credential. |
| **Registration race** | Primary knows new client yet region does not. | Readiness gates, revisions, cache invalidation. |
| **Stale-revocation accept** | Region stays ACTIVE after authority revokes. | Revocation propagation, fail closed per threat model. |
| **Malformed Authorization** | Duplicate fields/params make proxy and backend disagree. | Strict parse, reject ambiguity. |
| **Header principal spoofing** | Internet caller sends `X-Authenticated-Principal`. | Strip/distrust external headers, trusted delegation. |
| **Gateway URI rewrite** | MAC passes on target A while backend executes B. | Bind signed request and effective operation. |
| **Weak/shared secrets** | Multiple clients share raw secrets or guessable values. | Independent CSPRNG secrets, rotation, secret manager, unique mapping. |
| **Algorithm downgrade** | Client picks SHA-1/none or tries multiple schemes. | Pin HMAC-SHA256/version, no fallback. |
| **Authorization confusion** | Valid MAC accesses another tenant. | Policy from authenticated principal, never claimed ID. |
| **Replay/retry confusion** | Client resends signed attempt or changes operation ID. | Atomic nonce claims, stable business `Idempotency-Key`. |
| **Registry outage fail-open** | Lookup timeout turns into allow-default. | Distinguish `NOT_FOUND`/`UNAVAILABLE`, fail closed. |

### 12.1. Three boundaries that must never blur

```text
Boundary A: "Does the credential exist in the authority?"
    -> Registered? Right audience/clientId/keyId and status?

Boundary B: "Was the request truly signed by that credential's secret?"
    -> Exact canonical HMAC, timestamp freshness, nonce claim.

Boundary C: "Is the authenticated principal allowed to do this?"
    -> Scope, tenant, effective resource, action, and policy.
```

**Without A**, you cannot verify B against a system credential. **With A yet failing B**, there is no authenticated principal. **Passing A and B yet failing C** must still reject side effects. Idempotency guarantees one operation does not repeat across multiple valid attempts, and **cannot repair A, B, or C**.

## 13. Unregistered client test matrix

The test suite must cover **parser**, **credential registry**, **HMAC**, **nonce/timestamp**, **authorization**, and **business side effects**, rather than asserting HTTP status codes alone. Tests for unavailable registries/replication must be integration or fault-injection tests, never relying solely on an in-memory `HashMap`.

| Test case | Input / condition | Expected result |
| --- | --- | --- |
| Registered client A | ACTIVE credential, secret A, valid canonical | Authenticates as principal A; proceeds to authz. |
| Registered client B | Same key ID text as A, distinct secret B | Looks up B cleanly, never mixes principal A. |
| **Unregistered client C** | Self-claims clientId/keyId, self-signs with secret C | Rejects authentication; **zero business side effects**. |
| Client C knows A's clientId | Claims ID A yet signs with secret C | HMAC fails against secret A; does not authenticate A. |
| Client C knows A's keyId | Claims ID C + keyId A | Composite lookup finds no record; rejects. |
| Client A claims nonexistent key ID | `(audience,A,K_unknown)` | Rejects; never randomly tries K_old or K_new. |
| Client A omits key ID | Authorization lacks `keyId` | Parse rejects; never falls back to default key. |
| Client A has ISSUED key | Mathematically valid MAC yet unactivated key | Rejects per credential policy. |
| Client A has REVOKED key | Mathematically valid MAC from old secret | Rejects; never revives key. |
| Key past notAfter | Record exists yet outside validity | Rejects before business execution. |
| Client ID differing case | `Merchant-A` instead of `merchant-a` | Different ID per contract; never lowercases value. |
| Auth-param name differing case | `CLIENTID` / `KEYID` | Parser accepts name, preserves value case. |
| Duplicate auth-param name | `clientId=A, CLIENTID=B` | Rejects duplicate by case-insensitive name. |
| Duplicate Authorization field | Two field lines | Rejects; never picks first/last. |
| Different Authorization scheme | `Bearer` or `Basic` | Rejects on HMAC endpoint; no fallback. |
| Unknown auth-param | `algorithm=none` / `scope=admin` | Rejects per contract; no privilege escalation. |
| Header value contains CR/LF | Header injection/obs-fold outside policy | Rejected at HTTP adapter/parser. |
| Client ID exceeds 64 chars | Long string, regex fails | Rejected before registry lookup. |
| Bad MAC encoding | Base64URL padding, noncanonical text, wrong length | Rejected; never performs loose string MAC checks. |
| Mutate clientId after signing | Keep signature A, swap ID to B | Rejects, even with identical key ID text. |
| Mutate keyId after signing | Keep old MAC, edit keyId only | Rejects HMAC/key selection. |
| Body altered after signing | Different JSON whitespace/byte | Digest/HMAC rejects. |
| URI or query altered | Different tenant/method/raw target | HMAC/canonical contract rejects. |
| Wrong audience | Staging key calls prod | Fails lookup or MAC mismatches. |
| Valid MAC, unauthorized tenant | Principal A calls tenant B | Authorization denies; no payout for B. |
| Replay valid attempt | Reuse same MAC/timestamp/nonce | Rejects already-claimed nonce. |
| Unknown client replay | C sends self-computed MAC repeatedly | Does not claim nonce for nonexistent principal; rejects and rate-limits. |
| Timestamp too old | HMAC may match | Freshness rejects; never widens window. |
| Timestamp too far in future | HMAC may match | Freshness rejects. |
| Nonce store unavailable | Registered client with valid MAC | Fails closed; never skips replay check. |
| Registry NOT_FOUND from authority | Lookup succeeded, no record | Authentication fails; no default secret. |
| Registry TIMEOUT | Cannot distinguish existence | Fails closed; reports appropriate dependency unavailable. |
| Stale negative cache | Client just provisioned yet cache holds NOT_FOUND | Tests invalidation/TTL; never accepts unknown. |
| Stale verifier region | Primary ACTIVE, replica lacks key | Gates rollout/routing properly; never accepts without record. |
| Stale revocation replication | Region B stays ACTIVE after revocation | Rejects revoked key per revocation SLA. |
| Unknown-client flood | Flood of random clientIds | Bounded resource usage, rate limits, non-exploding metric cardinality. |
| Error enumeration | Probe known vs. unknown IDs | Public response hides directory/exact status. |
| Proxy principal injection | Caller sends `X-Authenticated-Principal` | Backend ignores user metadata; trusts only verified delegation. |
| Proxy request rewrite | Signed external target differs from internal target | Verifies exact trust boundary or MAC rejects. |
| POST retry after lost response | Same operation key, fresh nonce/HMAC | Never commits side effect twice. |
| Key rotation and retry | K_old → K_new, same principal/operation | Authenticates right key; business dedup not keyed by keyId. |
| Returning stored result to another client | Same Idempotency-Key yet different principal | Cannot read another client's cached outcome. |

### 13.1. Cross-SDK test vector suite

A test-secret vector suite should include:

1. Audience and two `(clientId, keyId)` pairs sharing identical key ID text yet holding **two independent raw secrets**.
2. Unregistered client C with a self-generated fake secret, **never provisioned** into the registry.
3. Method/raw request-target, Content-Type, exact body bytes, and Base64URL body SHA-256.
4. Idempotency-Key, timestamp, nonce, and canonical `multi-client-v1` of exact 12 UTF-8 lines, LF with no trailing LF.
5. Expected 32-byte raw HMAC-SHA256 and 43-char Base64URL for each registered client.
6. Negative vectors mutating clientId/keyId while keeping signature, plus an unknown-client vector with a **mathematically valid self-computed MAC**.
7. Registry status snapshots (ACTIVE/ISSUED/REVOKED), expected public/internal verdicts, timestamp windows, and nonce claim outcomes.
8. Test cases sending the same client/key to **another audience** to prove cross-service isolation.

Vectors must never contain production secrets, real payment data, PII, or live expected MACs. They exist to catch byte/encoding bugs across Java, Go, Node.js, and gateway SDKs, not as an operational secret vault.

### 13.2. Testing operational failure responses

In staging, simulate:

```text
Scenario: onboarding accidentally skipped region B

- Issuer provisions client C, K_new, S_new in primary registry.
- Region A has new registry revision -> C's HMAC passes.
- Region B lacks record -> C gets authentication failure.
- Never let C through at B.
- Operator syncs/routes properly; negative tests keep key state intact.

Scenario: registry unreachable

- Registered A sends fresh request with genuine HMAC.
- Registry lookup returns TIMEOUT/UNAVAILABLE.
- Server never uses default key and never accepts the request.
- Dependency alert fires; never reports A as unregistered.

Scenario: attacker uses A's client ID

- Client X lacks secret A, sends clientId=A and A's keyId.
- Verifier looks up A properly, yet MAC mismatches.
- Never assigns principal A, claims nonce, or creates payout.
```

Tests must assert **side-effect execution**: total payouts/orders/messages after a rejected request must equal the count before, not merely check that an error response returned.

## 14. Step-by-step hands-on lab

Build a model API `POST /v1/payouts?tenant={tenantId}` with three clients A/B/C:

1. **Define client registry:** store `(audience, clientId, keyId)`, authenticated principal, secret reference, status, and scopes/allowed tenants. Document namespaces for `clientId` and `keyId`.
2. **Provision credentials for A/B:** give each a distinct 32-byte CSPRNG secret; intentionally assign both the same key ID text `kid_shared` to test composite lookup. Do not register C.
3. **Separate onboarding workflow:** client C can register only when an independent trust anchor/owner approval confirms identity; never let the payout endpoint auto-issue keys.
4. **Write Authorization parser:** require one field, scheme `HMAC-SHA256`, exact five auth-params, reject duplicate/unknown/invalid chars, and keep client ID and key ID values case-sensitive.
5. **Build canonical string:** 12-line `multi-client-v1` with audience, clientId, keyId, method/raw URI, content type, body SHA-256, Idempotency-Key, timestamp, and nonce.
6. **Build signer:** use `javax.crypto.Mac` with raw secret, SHA-256 over exact body bytes, and unpadded Base64URL. Never embed raw secrets in `keyId`.
7. **Write verifier:** exact composite-key lookup, ACTIVE/deadline policy, server-built canonical string, strict-decode 32-byte MAC, and `MessageDigest.isEqual`. Missing record means authentication failed.
8. **Test client C:** self-sign an HMAC-SHA256 with unprovisioned secret C. Confirm the request fails and leaves database/business counters untouched.
9. **Test impersonation:** swap A to B in Authorization while keeping A's signature; since both share the same key ID text, MAC and composite lookup must catch it.
10. **Test revoked/issued keys:** record exists yet verification is disallowed. Never equate secret presence in the registry with acceptance.
11. **Add anti-replay:** Unix-seconds timestamp, 16-byte CSPRNG nonce, atomic nonce claim by `(audience, authenticatedPrincipal, nonce)`; never claim nonces for unregistered C.
12. **Distinguish errors:** map unknown client, unknown key, and invalid MAC to appropriate public responses; registry timeouts return dependency failure and fail closed; authz denies after valid MAC.
13. **Test duplicate headers/params:** two Authorization fields, duplicate `clientId` and `CLIENTID`; reject both before registry lookup.
14. **Simulate onboarding C:** issuer approves and provisions C via an independent channel; regions A/B sync, then C sends a **fresh signed attempt**. Never auto-replay previously rejected requests.
15. **Test gateway:** header stripping, Bearer plugins, raw path rewrites, and attacker-sent internal principal headers.
16. **Test rotation:** A holds K_old/K_new; unknown key IDs never fall back; REVOKED status overrides valid MACs. Idempotency holds by principal across key changes on retries.
17. **Load test:** send bursts of fake client IDs; measure lookup latency, CPU, rate limiting, negative caches, and metric cardinality; never log secrets or raw Authorization.
18. **Write runbook:** separate onboarding-approval roles from verifiers, explain how to check policy revisions, and resolve false unknowns without weakening security.

**Self-assessment questions:**

- Why can a client producing a mathematically valid HMAC with its own secret still be considered unregistered?
- Is `clientId` in Authorization an authenticated principal immediately upon parsing?
- When two clients share the same `keyId` yet hold different secrets, which fields must the verifier look up by?
- Why must an unknown client never fall back to a shared default secret?
- Why is “try all secrets” wrong even if a matching MAC is eventually found?
- If a client is approved in onboarding yet its key is not ACTIVE, may it call the business API?
- Why should a registry timeout never be swallowed as NOT_FOUND, much less allow the request?
- Why do public responses that distinguish unknown client, unknown key, and bad MAC create an enumeration oracle?
- Why must nonces from unknown-client requests never be claimed as nonces of an authenticated principal?
- Does a valid HMAC after onboarding automatically grant permission on another tenant?
- When region A knows client C while region B does not, is that a cryptography issue or a provisioning consistency issue?
- How do retries of a POST after a lost response use Idempotency-Key and nonces if the client just rotated keys?

## 15. References

- **RFC 2104 — HMAC: Keyed-Hashing for Message Authentication:** HMAC with shared secrets; HMAC has no independently verifiable public key.
- **RFC 4231 — Identifiers and Test Vectors for HMAC-SHA Algorithms:** HMAC-SHA256 test vectors.
- **RFC 4648 — The Base16, Base32, and Base64 Data Encodings:** unpadded Base64URL for nonces, body hashes, and MACs; encoding is not encryption.
- **RFC 9110 — HTTP Semantics:** Authorization, WWW-Authenticate, 401, 403, HTTP method/URI semantics, and request fields.
- **RFC 9421 — HTTP Message Signatures:** standardized HTTP signature protocol **distinct** from this lesson's custom `multi-client-v1`; do not assume compatibility.
- **NIST SP 800-57 Part 1 — Recommendation for Key Management:** key lifecycles, provisioning, storage, rotation, and revocation.
- **OWASP Authentication Cheat Sheet:** generic authentication failures, rate limiting, and protecting authentication flows.
- **OWASP Secrets Management Cheat Sheet:** issuing, distributing, protecting, rotating, and revoking shared secrets.
- **Java SE 17 API — `javax.crypto.Mac`, `javax.crypto.spec.SecretKeySpec`, `java.security.MessageDigest`, `java.security.SecureRandom`, `java.time.Clock`, `java.util.Base64`:** primitives used across signer/verifier/tests.
- **Documentation for your credential registry, API gateway, and secret manager:** enrollment/readiness semantics, multi-region replication, key statuses, header forwarding, and outage handling vary across platforms.

## 16. Conclusion

**An unregistered client** is a sender **lacking an authority-issued and permitted credential record in the target audience**, so HMAC request authentication **cannot verify its identity**, no matter how valid the headers look or whether it computed a MAC with its own secret. `clientId` and `keyId` are merely **untrusted lookup hints** until the server looks up `(audience, clientId, keyId)` and verifies the MAC.

Multi-client systems must **reject safely when no record exists**, provide no default key, never fall back across other clients' secrets, never auto-register on business requests, and never treat registry outages as permission to bypass. Enrollment requires a separate trust anchor; gateways and regions must preserve exact credential policy and identity; timestamps/nonces block replays and `Idempotency-Key` prevents duplicate operations once authentication succeeds. Finally, **a valid HMAC authenticates the credential and request bytes, never granting permissions**: authorization must always verify authenticated principal, tenant, resource, and action before any side effect.
