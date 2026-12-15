# Request Reconciliation During HTTP HMAC Authentication Migration

## 1. Problem: Successful Migration Means More Than "Zero 401 Errors"

The `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module designs HTTP request authentication via **HMAC with a shared secret**, signing a **canonical request** built from the HTTP method, URI/query, headers, and/or body per contract. The receiver selects candidate keys, checks the signature, enforces timestamp/nonce anti-replay, tracks key rotation, handles proxies/gateways, and separates **authentication** from **authorization**.

When migrating from a legacy auth scheme to HMAC, upgrading canonicalization from v1 to v2, adding algorithms, or moving verification from backend to gateway, requests can be processed differently even when final HTTP status codes match. For instance:

- The old backend accepts a request using key A; the new verifier returns 401 because the post-reverse-proxy canonical path differs from the path the client signed.
- Both return 200, yet the new system assigns the wrong principal or tenant, introducing a **cross-tenant authorization** flaw.
- A gateway retries a POST already processed by the backend; the second attempt is blocked by the replay guard while business logic already executed one side effect, leaving the caller seeing only a timeout.
- Logs report 10,000 valid requests, yet 100 are missing from reconciliation reports due to late or sampled events.
- A *shadow* evaluator shares the live nonce store with the real verifier; the second evaluation consumes the nonce and causes legitimate requests to fail.

**Request reconciliation** is the discipline of **correlating, checking, and explaining evidence** across clients, gateways, verifiers, authorization, and business execution to determine whether behavioral differences **before and after migration** are expected, non-comparable, or bugs requiring remediation.

This lesson belongs to the **Migration** chapter, focusing directly on **request reconciliation**. Upon completing it, learners will be able to:

1. Establish baselines and define reconciliation units for HTTP HMAC without equating an HTTP request to a business operation.
2. Distinguish **canonical bytes**, signature validity, policy acceptance, anti-replay, authorization, and side effects.
3. Design **read-only shadow verification** that consumes zero nonces, creates no `Authentication`, and leaves the live path untouched.
4. Design event schemas, trusted correlation IDs, join keys, reconciliation states, and late-arriving data windows.
5. Use golden vectors, Java/JUnit, Spring MVC, and WebFlux to validate intentional compatibility.
6. Interpret divergence reports, set canary/rollout quality gates, and roll back without lowering security.
7. Protect secrets, raw canonical requests, nonces, signatures, PII, and tenant identifiers in logs and metrics.

> In this lesson, `legacy` refers to the path currently serving production traffic, and `candidate` refers to the new path under evaluation. These are **deployment roles**, not assumptions that legacy is insecure or candidate is bug-free. Versions, routes, keys, and thresholds are examples and must be bound to your project's HMAC contract and policy.

## 2. What to Reconcile: Six Outcome Layers That Cannot Be Collapsed Into One

### 2.1. Each layer has its own meaning and source of truth

| Layer | Reconciliation question | Source of evidence |
| --- | --- | --- |
| **Ingress/routing** | Which requests actually traversed the gateway and reached which backend? | Trusted edge logs, routing/trace IDs |
| **Canonicalization** | Did the **signed bytes** match each version's contract? | Golden fixtures, canonicalizer output in test environments |
| **HMAC/key policy** | Did the signature match an allowed key at verification time? | Verifier reason codes, key/client policy revisions |
| **Freshness/replay** | Was the timestamp valid and the nonce unused? | Clock/policy and atomic nonce reservation outcomes |
| **Authorization** | Did the verified principal hold permission for the tenant, route, and resource? | Authorization decisions/audits |
| **Business/response** | Were the exact expected side effects created and responses delivered? | Idempotency/transaction logs, response delivery telemetry |

A `200` or `401` status alone cannot prove all six layers agree. In particular, **`401`** can result from missing signature, bad MAC, revoked key, expired timestamp, or nonce replay; **`403`** usually means authorization denied post-auth, though a gateway/WAF can also block pre-backend. Retain **stage + internal reason code** to explain every outcome.

### 2.2. Never use the signature as a join ID

An HMAC signature is a credential-derived artifact, not a correlation ID:

- Two requests with identical canonical bytes and keys can yield identical MACs.
- A re-signed request with a fresh nonce/timestamp has a different MAC despite identical business intent.
- Raw signatures are sensitive; logging them can enable replay while requests remain within the freshness window.
- Changing algorithm or canonical version changes the signature for the same logical command.

Use a **trusted ingress-generated request correlation ID**, a trusted business `operationId`/`idempotencyKey`, and **unique event IDs** for reconciliation.

### 2.3. Defining reconciliation units

```text
Request attempt:
  One HTTP invocation received by ingress and processed through the security pipeline.

Signed request:
  The method, target, signed headers, raw body, and signature
  bound by the HMAC contract.

Logical business operation:
  A single business action (e.g., create order) that a client may retry
  across multiple distinct signed requests.

Reconciliation event:
  One piece of evidence emitted by one stage of one request attempt;
  event transport may use at-least-once delivery.
```

A caller-retried POST can produce **two request attempts**, one or two signatures, and still **at most one logical operation** when an idempotency contract is enforced. Reconciling only by successful POST counts misses this distinction.

## 3. Establish the Migration Contract Before Collecting Data

### 3.1. Inventory axes that may change

| Axis | Legacy | Candidate | What to pin/reconcile |
| --- | --- | --- | --- |
| Verify point | Backend Spring MVC | Gateway or Spring WebFlux | Who holds authority to create `Authentication`? |
| Canonical version | `HMAC-V1` | `HMAC-V2` | Raw path/query, signed headers, body bytes, LF, and encoding |
| HMAC algorithm | HMAC-SHA256 | HMAC-SHA512 (if needed) | Algorithm allowlist, output length, algorithm binding |
| Key version | `key-A1` RETIRING | `key-A2` ACTIVE | Owner/tenant/allowed-algorithm mapping, rotation overlap |
| Timestamp | ISO-8601 UTC | ISO-8601 UTC/epoch per contract | Precision, skew, and signed fields |
| Nonce scope | Verified client | Verified client | Atomicity and TTL across versions/keys |
| Authorization | Old service policy | New policy engine | Principal/authorities/tenant mapping |
| Gateway | HTTP/1.1 path rewrite | HTTP/2, header normalization | Signed representation at verification point |

If keys, canonicalization, and verification location all change simultaneously, a `401` spike is hard to root-cause. **Separate axes** or isolate cohorts cleanly so accountability is unambiguous.

### 3.2. Define support matrix and expected deltas

```text
MigrationProfile LEGACY_V1:
  acceptedUntil       : approved cutoff timestamp
  canonicalVersion    : HMAC-V1
  keyFamily           : key A1 within allowed overlap
  routeScope          : defined legacy route set

MigrationProfile CANDIDATE_V2:
  activationCondition : key/policy + client SDK ready
  canonicalVersion    : HMAC-V2
  keyFamily           : key A2 ACTIVE
  requiredSignedFields: tenant, timestamp, nonce, method, target, body
```

A divergence can be **expected**: a v1 request accepted by legacy is intentionally rejected by v2-only candidate **after cutoff**. However, mark a divergence `EXPECTED_POLICY_DELTA` only when backed by a **specific migration rule, effective time, and approval**—never apply it blanket-style to every new 401/403.

### 3.3. Security invariants across the entire migration

1. Zero **fail-open** paths when HMAC, key metadata, or nonce stores are inconclusive.
2. Never try multiple keys, algorithms, or canonicalizations "until a MAC matches" to rescue requests.
3. Identity/authorities always come from trusted registries/policies, never client-declared headers.
4. Every request checks timestamp and performs **atomic nonce reservation** at **one authoritative point**.
5. Revoked clients/keys are never reopened by rollbacks or stale gateway/caches outside policy.
6. Candidate/shadow never grants `Authentication` or access rights.
7. Business idempotency still holds across client retries after timeouts or key/version upgrades.

**Violating any security invariant halts migration**, even when HTTP 200 rates and latencies look healthy.

## 4. Reconciliation Architecture: Source of Truth, Shadow, and Event Pipeline

```mermaid
flowchart LR
    A["Client HTTP request"] --> B["Trusted ingress: correlation ID"]
    B --> C["Active verifier"]
    C --> D["Key/Client policy"]
    C --> E["Atomic nonce store"]
    C --> F{"Authn decision"}
    F -- "PASS" --> G["Authorization"]
    G --> H["Business handler"]
    F -- "REJECT/ERROR" --> I["Authn response"]
    B --> J["Bounded observation / shadow probe"]
    J --> K["Read-only candidate verification"]
    C --> L["Active authn event"]
    K --> M["Candidate observation event"]
    G --> N["Authz event"]
    H --> O["Business/idempotency event"]
    L --> P["Reconciliation processor"]
    M --> P
    N --> P
    O --> P
    P --> Q["Mismatch classification + dashboards"]
```

In this architecture:

- **Active verifier** is the sole authority deciding whether a request is accepted.
- **Shadow candidate** only observes within protocol limits. It never writes nonces, builds principals, mutates `SecurityContext`, or invokes controllers.
- **Reconciliation processor** joins events and evaluates divergences against a versioned contract.
- **Business events** verify side-effect counts rather than relying solely on authentication logs.

### 4.1. When can shadow not verify independently?

A critical boundary: **an HMAC-V1 signature is normally invalid against HMAC-V2 canonical bytes**. If a client sends only a v1 signature, the v2 candidate **lacks evidence** to conclude "the v2 verifier is broken" simply because HMAC-V2 rejects it.

Three strategies:

| Strategy | What can be compared? | What cannot be inferred? |
| --- | --- | --- |
| **Golden request fixtures** | V1/v2 canonical bytes and MACs against independent expecteds | Does not prove live runtime behavior |
| **Canary client signing valid v2** | Candidate end-to-end with traffic built per v2 contract | Does not automatically reflect all legacy consumers |
| **Controlled dual-sign pilot** | Two signatures computed independently per two contracts | Must not imply two live auth-granting paths |
| **Passive legacy observation** | Volume, routing, parse errors, key policy, metadata safety | Cannot confirm v2 signature validity without a v2 signature |

In a **dual-sign pilot**, when a request carries both v1 and v2 signatures, both must be specified as **distinct, versioned, identity-bound, and field-bound**, guarding against substitution, duplicates, and downgrades. Only **one** active path grants access; the shadow signature opens no extra authn path. Dual signing carries risk, needs security review, and belongs primarily in controlled tests/canaries.

### 4.2. Never compare apples to oranges across layers

Wrong:

```text
Active HMAC-V1: AUTHENTICATED
Shadow HMAC-V2 on same V1 MAC: SIGNATURE_INVALID
=> Conclude candidate bug
```

Right:

```text
Active HMAC-V1: AUTHENTICATED
Shadow HMAC-V2: NOT_APPLICABLE (lacks v2-signed credential)
=> Compare only compatible stages, and test v2 via v2 fixtures/canaries.
```

Likewise, shadow must not call the nonce store to attempt a second reservation; the second attempt fails due to **self-inflicted replay**, revealing nothing about real clients.

## 5. Establishing Correlation and Tracing One Request

### 5.1. Identifiers at each boundary

| ID | How generated | Purpose | Do not confuse with |
| --- | --- | --- | --- |
| `trustedRequestId` | Trusted gateway or server, protected from client overwrite | Join stages of a single attempt | Nonce or signature |
| `eventId` | Unique per security/business event by producer | Deduplicate event delivery | Request ID |
| `traceId` | Distributed tracing under trust policy | Follow multi-service/hop flow | Authenticated identity |
| `trustedClientRef` | Key registry after MAC/key validation | Per-client audit analytics | Unverified `X-Client-Id` |
| `businessOperationRef` | Business/transaction ID once accepted | Reconcile side effects and idempotency | HTTP attempt |
| `nonce` | Client-generated and included in signed bytes | Anti-replay | Logging correlation key |

If clients send `X-Request-Id`, ingress must validate/strip/overwrite it or generate an explicit **server-generated ID**. Never blindly trust caller-supplied IDs, as attackers can force collisions or pollute reports.

### 5.2. One request across hops

```mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant V as HMAC verifier
    participant R as Reconciliation
    participant B as Business service
    C->>G: Signed POST (keyId, timestamp, nonce, MAC)
    G->>G: Generate trustedRequestId = r-123
    G->>V: Forward per signed-target contract + r-123
    V->>V: Key/MAC/client/freshness/nonce
    V-->>R: Authn event (r-123, outcome, policy revision)
    V->>B: Only if authenticated and authorized
    B-->>R: Business event (r-123, operationRef, result)
    V-->>G: HTTP response
    G-->>R: Edge response delivery event
    G-->>C: Response or transport error
```

A backend-generated 200 that **the gateway failed to deliver to the caller** differs from "handler never ran." That scenario triggers retries; reconciliation must link **attempts** to one **business operation** via idempotency.

### 5.3. Reconciling without storing raw signatures

Never log:

```text
sharedSecret
X-Hmac-Signature / expected signature
raw nonce
full canonical request
raw signed body containing sensitive data
client-supplied raw tenant/ID in metric labels
```

When comparing canonical representations in **test fixtures**, expected bytes can be stored because all data is synthetic. In production, if a fingerprint is needed to group mismatches, consider a **dedicated HMAC telemetry key**, domain-separated, with its own rotation, retention, and ACLs, applied only to approved non-sensitive metadata. **Public SHA-256 hashes of low-entropy canonical requests can leak data** via dictionary guessing; hashing alone is not automatically safe. Fingerprints never replace byte-level evidence from test environments.

## 6. Golden Vectors: Reconciling Canonical Bytes by Contract

### 6.1. Start from a known-answer test

For HMAC-SHA256, RFC 4231 test case 1 uses key byte `0x0b` repeated 20 times and ASCII message `Hi There`:

```text
HMAC-SHA256:
b0344c61d8db38535ca8afceaf0bf12b881dc200c9833da726e9376c2e32cff7
```

This vector tests the **HMAC primitive**, not HTTP canonicalization. Next, build fixtures covering:

- Exact HTTP method, raw target/path/query, signed headers, and raw body bytes.
- Header name/value representation and signed header order.
- UTF-8 or byte encoding, `LF`/`CRLF`, and trailing newline rules.
- Body digest algorithm and digest/MAC encodings.
- Signed `keyId`, algorithm/protocol version, timestamp, and nonce.
- **Independently computed/approved** expected canonical bytes and expected MAC.

### 6.2. Two versions do not need identical canonical bytes

For example, v1 signs only:

```text
HMAC-V1
POST
/public/orders?tenant=t1&include=items
content-type:application/json
x-hmac-key-id:test-key-01
x-hmac-nonce:nonce-01
x-hmac-timestamp:2026-11-28T00:00:00Z
<sha256-body-hex>
```

V2 adds signed tenant, domain separator, and a **published** query normalization rule:

```text
HMAC-V2
POST
/public/orders?include=items&tenant=t1
content-type:application/json
x-hmac-key-id:test-key-01
x-hmac-nonce:nonce-01
x-hmac-timestamp:2026-11-28T00:00:00Z
x-hmac-version:v2
x-tenant-id:t1
<sha256-body-hex>
```

Both snippets are **format schemas**, with `<sha256-body-hex>` as placeholder—not yet complete test vectors with expected MACs. Differing bytes are **expected** because the two protocols differ. Proper tests assert:

```text
actualCanonicalV1 == approvedGoldenCanonicalV1
actualCanonicalV2 == approvedGoldenCanonicalV2
```

not:

```text
actualCanonicalV1 == actualCanonicalV2
```

If v2 changes query sorting, specify repeated query params, empty values, `+`/`%20`, percent-encoding case, and Unicode handling. Never coerce into `Map<String,String>` and drop duplicate values.

### 6.3. Mutation tests isolate mismatch causes

| Mutated input | Evidence to check |
| --- | --- |
| `POST` → `PUT` | If method is signed, old MAC must fail |
| Extra slash in raw path | V1/v2 use exact contract target |
| Query order changed | V1 raw query vs v2 rule-based normalization |
| `Content-Type` gains charset | Whether signed header canonicalization differs |
| JSON body field order changed | When hashing raw bytes, body digest must differ |
| Header name casing over HTTP/2 | Canonical names lowercased if contract requires |
| Timestamp/nonce changed | Old signature no longer matches |
| Duplicate HMAC headers | Edge/verifier rejects per single-value policy |
| Protocol version altered | Rejected when MAC/version binding mismatches |

Gateway canonicalization bugs can cause **false rejects**. Never "fix" them by dropping method/path/body checks; identify the trusted representation and generate golden fixtures from that exact contract.

## 7. Shadow Verification: Observing Without Side Effects

### 7.1. What limits must shadow verification obey?

**A candidate verifier in shadow mode must never:**

1. Call `nonceStore.reserve(...)` in the active verifier's production namespace.
2. Invoke controllers/services or create business transactions.
3. Populate `Authentication`/`SecurityContext`/`ReactiveSecurityContextHolder` for the real request.
4. Alter the real request's HTTP response, status, body, or routing.
5. Pick fallback keys/algorithms to inflate pass rates.
6. Write raw shared secrets, signatures, nonces, or bodies to events/logs.
7. Cause real traffic to lose availability on shadow errors outside approved experiment policy.

Shadow may run **parsing, canonicalization, key metadata/policy lookup, and HMAC comparison** over a bounded in-memory snapshot. However, because replay checking mutates state, **full live anti-replay parity cannot run against the same nonce**. Split checks as follows:

| Check | Active path | Shadow path |
| --- | --- | --- |
| Parse signed fields | Yes | Yes, read-only |
| Canonicalize | Yes | Yes, read-only |
| Resolve key/client policy | Yes, approved source | Read-only at pinned policy revision |
| HMAC comparison | Yes | Yes, if matching credential/signature exists |
| Timestamp check | Yes | Uses shared trusted time snapshot; never mutates clock |
| **Reserve nonce** | **Yes**, once at authoritative point | **Never** touches production namespace |
| Create Authentication | Yes, after all checks pass | **No** |
| Authorization side effects | Post-authn, per policy | Dry-run only if engine is truly read-only |
| Business writes | Yes, per authz/idempotency | **No** |

To truly test a candidate replay guard, use **synthetic requests in staging** or an **isolated replay store** with identical semantics, testing concurrency and failover. A read-only non-atomic `nonceStore.contains(...)` call **does not prove** the candidate reserves safely; mark that stage `NOT_EVALUATED` or `REUSED_ACTIVE_DECISION` as appropriate.

### 7.2. Data collection for shadow can introduce security risks

To verify HMAC, shadow may temporarily handle raw body bytes, signed headers, signatures, and key material in memory. Even unlogged, these remain **sensitive data**. Bounds:

- Cap request body size and memory retention duration.
- Cap shadow executor concurrency/queue size; when exhausted, **drop observations** without blocking real requests and increment `OBSERVATION_DROPPED`.
- Never enqueue raw bodies/credentials onto message buses or persistent stores.
- Never retain long-lived references to `HttpServletRequest`, `DataBuffer`, or `ServerWebExchange`.
- Enforce dedicated least-privilege secret provider permissions, timeouts, and cancellation for shadow.
- For sensitive payloads, prefer **test-only synthetic traffic** over mirroring production payloads if policy forbids mirroring.

Emit only **data-minimized** reconciliation events after shadow completes; events must omit canonical bytes, bodies, and signatures.

### 7.3. When shadow failures are valid outcomes

```text
Shadow outcome:
  PASS                  : All permitted stages evaluated and succeeded
  REJECT                : Evaluated and rejected with internal reason code
  NOT_APPLICABLE        : Missing matching signature/contract to test
  NOT_EVALUATED         : Stage requires state mutation or unavailable data
  OBSERVATION_ERROR     : Shadow dependency/timeout failed
  OBSERVATION_DROPPED   : Intentionally shed due to budget/queue/sampling policy
```

Never count `NOT_APPLICABLE` or `OBSERVATION_DROPPED` in the "matched" total. They represent **coverage gaps** that dashboards must surface transparently.

## 8. Divergence Classification and Comparison Rules

### 8.1. Compare only decisions at the same scope

An event needs more than `accepted=true/false`. Capture:

```text
stage = CRYPTO_AND_KEY_POLICY
profile = HMAC-V2 / HS256 / policy revision 42
credentialPresent = true
verifiedPrincipalRef = opaque reference (only if MAC passed)
decision = ACCEPT | REJECT | ERROR | NOT_EVALUATED
reason = bounded enum
```

If the active event covers replay/authorization while shadow covers only crypto/key checks, **do not compare those two decisions as the same layer**. Split active observations into `ACTIVE_CRYPTO_DECISION` and `ACTIVE_FINAL_AUTHN_DECISION`, matching shadow to its equivalent stage.

### 8.2. Outcome classification

| Class | Example | Action |
| --- | --- | --- |
| `MATCH_ACCEPT` | Both accept at **same profile/stage** with same verified client | Compatibility evidence; active still handles nonce/authz |
| `MATCH_REJECT` | Both reject an invalid fixture at the same stage | Track reason distributions; not independent proof of every check |
| `EXPECTED_POLICY_DELTA` | V1 rejected post-cutoff per approved rule | Report explicit rule ID, time, cohort |
| `UNEXPECTED_NEW_REJECT` | Active accepts valid fixture, candidate rejects | Potential outage on cutover |
| `UNEXPECTED_NEW_ACCEPT` | Active rejects dangerous request, candidate accepts | **Top security priority**; block promotion |
| `IDENTITY_OR_SCOPE_MISMATCH` | Both pass MAC yet principal/tenant/grants differ | **Top security priority**; check cross-tenant/authz |
| `NOT_COMPARABLE` | V1 client did not send v2 signature | Exclude from pass/fail; increases coverage gap |
| `OBSERVATION_ERROR` | Shadow timeout, missing event, or policy revision mismatch | Debug instrumentation/dependency; do not infer from 200 |
| `INCOMPLETE_EVIDENCE` | Missing gateway event or late arrival | Wait for watermark / investigate data loss |
| `DUPLICATE_SIDE_EFFECT` | Two attempts created two transactions violating idempotency | Business/security priority |

**Allowed deltas** must be matched only against **approved rules**, never broad wildcards like "any legacy HS256 request might differ, ignore."

### 8.3. Reason classification by stage

```text
PARSE:
  MISSING_SIGNATURE, DUPLICATE_HMAC_HEADER, MALFORMED_TIMESTAMP

CRYPTO/KEY:
  UNSUPPORTED_VERSION, SIGNATURE_INVALID, KEY_NOT_FOUND,
  KEY_REVOKED, CLIENT_REVOKED, ALGORITHM_NOT_ALLOWED

FRESHNESS/REPLAY:
  TIMESTAMP_OUT_OF_WINDOW, NONCE_REPLAY, NONCE_STORE_UNAVAILABLE

AUTHORIZATION:
  AUTHORITY_MISSING, TENANT_ACCESS_DENIED, RESOURCE_ACCESS_DENIED

INFRA:
  KEY_REGISTRY_UNAVAILABLE, POLICY_REVISION_STALE,
  SHADOW_TIMEOUT, EVENT_DELIVERY_DELAYED
```

These reason codes are **illustrative internal enums**, not public API responses. A `KEY_REGISTRY_UNAVAILABLE` error is a dependency failure that **must fail closed**; never map it to `SIGNATURE_INVALID` and obscure migration diagnostics.

## 9. Java: Pure Reconciliation Model Isolated from SecurityContext

To keep shadow from touching live requests, keep classification in a **pure component** operating solely on emitted observations.

### 9.1. Stage and observation models

```java
enum ProbeStage {
    CRYPTO_AND_KEY_POLICY,
    FRESHNESS,
    REPLAY,
    AUTHORIZATION
}

enum ProbeDecision {
    ACCEPT, REJECT, ERROR, NOT_EVALUATED, NOT_APPLICABLE
}

record ProbeObservation(
    String trustedRequestId,
    String profileId,
    ProbeStage stage,
    ProbeDecision decision,
    String reasonCode,
    String verifiedClientRef,
    long policyRevision
) {}

enum ReconciliationClass {
    MATCH_ACCEPT,
    MATCH_REJECT,
    EXPECTED_POLICY_DELTA,
    UNEXPECTED_NEW_REJECT,
    UNEXPECTED_NEW_ACCEPT,
    IDENTITY_OR_SCOPE_MISMATCH,
    NOT_COMPARABLE,
    OBSERVATION_ERROR
}
```

`verifiedClientRef` is populated from the registry **only after signature verification passes**. Real implementations may also compare `verifiedTenantRef` or normalized authorities in memory without exporting them as metric labels. `policyRevision` catches cases where the two paths read policies from different points in time.

### 9.2. Reconciler checking comparability and expected rules

```java
import java.util.Objects;

final class HmacObservationReconciler {

    ReconciliationClass classify(
        ProbeObservation active,
        ProbeObservation candidate,
        boolean equivalentContractStage,
        boolean approvedPolicyDelta
    ) {
        if (!Objects.equals(
                active.trustedRequestId(),
                candidate.trustedRequestId())) {
            return ReconciliationClass.NOT_COMPARABLE;
        }

        if (!equivalentContractStage ||
            active.stage() != candidate.stage() ||
            active.policyRevision() != candidate.policyRevision() ||
            candidate.decision() == ProbeDecision.NOT_APPLICABLE ||
            candidate.decision() == ProbeDecision.NOT_EVALUATED) {
            return ReconciliationClass.NOT_COMPARABLE;
        }

        if (active.decision() == ProbeDecision.ERROR ||
            candidate.decision() == ProbeDecision.ERROR) {
            return ReconciliationClass.OBSERVATION_ERROR;
        }
        if (active.decision() == ProbeDecision.NOT_APPLICABLE ||
            active.decision() == ProbeDecision.NOT_EVALUATED) {
            return ReconciliationClass.NOT_COMPARABLE;
        }

        if (active.decision() == candidate.decision()) {
            if (active.decision() == ProbeDecision.ACCEPT) {
                if (active.verifiedClientRef() == null ||
                    candidate.verifiedClientRef() == null ||
                    !Objects.equals(
                        active.verifiedClientRef(),
                        candidate.verifiedClientRef())) {
                    return ReconciliationClass.IDENTITY_OR_SCOPE_MISMATCH;
                }
                return ReconciliationClass.MATCH_ACCEPT;
            }
            return ReconciliationClass.MATCH_REJECT;
        }

        if (active.decision() == ProbeDecision.REJECT &&
            candidate.decision() == ProbeDecision.ACCEPT) {
            // Safety-first: every new-accept needs dedicated security review,
            // never masked by a broad expected-delta flag.
            return ReconciliationClass.UNEXPECTED_NEW_ACCEPT;
        }
        if (approvedPolicyDelta) {
            return ReconciliationClass.EXPECTED_POLICY_DELTA;
        }
        return ReconciliationClass.UNEXPECTED_NEW_REJECT;
    }
}
```

This code is a **classification model**, not full-system safety proof. In practice:

- `approvedPolicyDelta` must never come from request input; look it up by **versioned, approved migration rule ID** scoped to endpoint/client/time.
- `equivalentContractStage` must be set by test/migration planners, not assumed true merely from identical HTTP statuses.
- Do not return `MATCH_REJECT` when both branches reject for **conflicting reasons** where policy requires reason equality; split out `REJECT_REASON_MISMATCH` if finer resolution is needed.
- Compare **principal, tenant, authorities, and key policy scope** across all defined fields, not just `verifiedClientRef`.
- In this safety-first example, candidate `ACCEPT` when active `REJECT` always classifies as `UNEXPECTED_NEW_ACCEPT` to mandate security review even if a migration rule exists, preventing overly broad `approvedPolicyDelta` flags from masking bad accepts. If a real system intentionally expands access, govern it through a bounded approval workflow before treating new accepts as safe.

### 9.3. Never store request secrets in event objects

In Java, `ProbeObservation` is a **sanitized summary**, holding no shared secrets, key bytes, signatures, nonces, or raw bodies. Shadow APIs may access those bytes **strictly in transient memory** during verification and release references with the request lifecycle. Do not assume GC immediately scrubs `byte[]`; minimize scope, prevent heap dumps, and follow secret-handling policies.

## 10. Spring MVC: Integrating Observation Without Altering Authentication

### 10.1. Which layer holds responsibility?

A Spring Security MVC app typically has a `OncePerRequestFilter`/`AuthenticationFilter` and an `HmacRequestVerifier`. During migration:

1. Active verifier remains the **sole authority** producing `Authentication`.
2. Reconciliation consumes the **active outcome** after the filter executes, keyed by ingress correlation ID.
3. For shadow crypto, isolate a **read-only verifier** with clear key-policy/nonce semantics, bounded budgets, and no `filterChain.doFilter` call.
4. Observation failures emit `OBSERVATION_ERROR` and never flip active authn accept/reject outcomes.
5. When **active** key registries or nonce stores fail, still fail closed per policy; never "rescue" requests using shadow outcomes from another environment.

### 10.2. Example separating active decision from telemetry

```java
// Application-service pseudocode: interfaces are app-defined,
// NOT built-in Spring Security APIs.
final class HmacAuthnMigrationFacade {
    private final ActiveHmacAuthenticator active;
    private final ReconciliationObserver observer;

    Authentication authenticate(RequestSnapshot request) {
        AuthnAttempt attempt = active.authenticate(request);
        // active.authenticate must perform full MAC, client/key policy,
        // timestamp, and atomic nonce reservation; active errors fail closed.

        observer.tryRecordNonBlocking(
            attempt.reducedObservation(request.trustedRequestId())
        );

        return attempt.authentication();
    }
}
```

This fragment shows **integration flow**, not a standalone compilable snippet. `ReconciliationObserver` accepts only redacted events free of raw signed requests or secrets; recording telemetry never alters decisions. **Active rejections/failures** must also emit events at the authentication filter's exception boundary, not only the happy path shown above. `tryRecordNonBlocking` must be genuinely bounded; publish errors must never authenticate callers when active fails.

To run candidate HMAC computation over raw bytes in-process, isolate it in a dedicated component with **budgets/timeouts and fallback to `NOT_EVALUATED`**, never writing raw bodies to persistent queues. Never use unbounded default `@Async` executors or retain `HttpServletRequest` past the request lifetime.

### 10.3. Filter ordering and exception boundaries

A custom filter running before `ExceptionTranslationFilter` must handle `AuthenticationException` from the **authenticate step** at the right boundary. Never wrap `filterChain.doFilter` and turn every downstream error into `INVALID_SIGNATURE`; that corrupts **reconciliation metrics** and HTTP statuses.

After authentication succeeds, Spring Security/the app still checks `GrantedAuthority`/tenant/resource. A `403` from authorization denial **is not** an HMAC verification failure; emit an independent `AUTHZ_DENIED` event for reconciliation.

### 10.4. Body buffering and raw URI

When the body is signed, the verifier must hash the **exact received raw body bytes**; never deserialize JSON and re-serialize it to "make v1/v2 match." In Servlet, `InputStream` is single-consume: use a safe bounded request wrapper and confirm controllers still read full bytes. For raw URI/query, proxy rewrites and URL decoding can make `request.getRequestURI()` differ from what the client signed. Select the canonical target per **versioned contract** and trusted gateway metadata.

## 11. Spring WebFlux: Reconciliation in the Reactive Pipeline

In WebFlux, `SecurityWebFilterChain` and `ReactiveSecurityContextHolder` pass the principal via **Reactor Context**, not MVC's ThreadLocal `SecurityContextHolder`.

### 11.1. Separate observation and verification

```java
// Pseudocode: verifier emits result only when key/MAC/freshness/nonce PASS.
return reactiveActiveAuthenticator.authenticate(exchange)
    .flatMap(activeResult ->
        reactiveObservationSink.recordBestEffort(
            activeResult.reducedObservation()
        ).onErrorResume(error -> Mono.empty())
         .thenReturn(activeResult)
    )
    .flatMap(activeResult ->
        chain.filter(activeResult.replayableExchange())
            .contextWrite(
                ReactiveSecurityContextHolder.withAuthentication(
                    activeResult.authentication()
                )
            )
    );
```

This shows **flow relationships**; `recordBestEffort(...)` needs **timeouts, budgets, and non-blocking guarantees** where production permits best-effort telemetry. Above, `recordBestEffort` still sits on the **critical path** before `chain.filter`, so **do not use it verbatim if the sink involves unpredictable network I/O**. Better: push the **redacted event** onto a non-blocking **bounded in-memory queue** with dropped-event counters and a dedicated worker; never call arbitrary `subscribe()` on a `Mono` holding raw bodies or secrets.

### 11.2. WebFlux pitfalls that skew reconciliation counts

- Subscribing twice to `Flux<DataBuffer>`, leaving the second reader empty.
- Shadow candidate calling `nonceStore.reserve(...)`, causing real verification to fail.
- `retryWhen` accidentally retrying active verification/nonce reservation.
- Losing Reactor `Context` across thread hops, tagging logs with another request's principal or missing trace IDs.
- Calling blocking key-registry APIs on Netty event loops, creating non-HMAC latency/timeouts.
- Emitting events post-response while referencing an already-disposed `ServerWebExchange`.

Fix: **exactly one active verification**, bounded body buffering/replay, immutable/redacted observations, explicit timeouts, and decoupling event delivery from security decisions. Test client cancellation and retries with identical nonces; never undo nonce reservations just because the caller disconnected.

### 11.3. Candidate must never alter Reactor Context

A shadow pipeline may emit only **observations**, never calling:

```java
ReactiveSecurityContextHolder.withAuthentication(shadowAuthentication)
```

on the live request path. If candidate accidentally swaps principals, tests might see 200 on both paths while another tenant's resource is accessed—an **identity mismatch/security regression**, not a telemetry bug.

## 12. Reconciling Across Gateways, Reverse Proxies, and HTTP Versions

### 12.1. Pick the canonical target perspective

Suppose:

```text
Client signs:  /public/orders?tenant=t1&include=items
Gateway maps:  /internal/orders?tenant=t1&include=items
Backend sees:  /internal/orders?tenant=t1&include=items
```

If legacy verifies at the gateway over the **external target** while candidate verifies at the backend over the **internal target**, path MACs will diverge. Reconciliation must specify the **signing contract at each hop**, rather than comparing `request.getRequestURI()` blindly.

| Scenario | Layer to compare |
| --- | --- |
| Gateway rewrites public → internal path | Signed target source and trusted mapping |
| HTTP/2 lowercase field names | Canonical header name normalization |
| `Content-Type` gains `charset` | Signed header value contract |
| Duplicate signature/key/timestamp headers | Strict single-value policy at every hop |
| Query reordered/percent re-encoded | Raw target vs versioned canonical sort |
| Body decompressed/re-serialized | Raw body digest at verification point |
| Gateway verifies and forwards identity | Authenticated gateway assertion, not client header |
| Retry after upstream timeout | Request attempts vs logical operation/idempotency |

### 12.2. Never trust `X-Verified-Client` from the Internet

If the gateway verifies HMAC and forwards `X-Verified-Client` to the backend, the backend must trust it only over an **authenticated gateway→backend channel** (such as mTLS plus route/network controls), paired with inbound header stripping/overwriting. A client injecting `X-Verified-Client: admin` must never gain a principal when the backend skips signature verification.

When **both gateway and backend verify** during migration, prevent **double nonce reservation** in the same namespace. Designate one authoritative nonce consumer, or use security-reviewed **hop-specific signatures/nonce namespaces**—never simply "ignore nonce errors at the backend."

### 12.3. Check real bypass paths

Canaries passing through the gateway are insufficient if production still allows direct-to-backend routes or secondary ingresses. Reconciliation must identify all points capable of creating `Authentication` and send synthetic probes across every allowed path. Never infer route security from a WAF `403` if direct backend bypasses still accept requests.

## 13. Key Rotation, Algorithm Agility, and Client Revocation

### 13.1. Concurrent mismatch causes

When a new key is `ACTIVE` but one verifier node caches stale metadata, it returns `KEY_NOT_FOUND`; when a client sends `HMAC-V2` to an unupgraded gateway, it gets `UNSUPPORTED_VERSION`. These differ and must be tagged by **source policy revision**.

| Scenario | Legacy | Candidate | Classification |
| --- | --- | --- | --- |
| Key A1 RETIRING within overlap | Accepts if policy permits | Accepts if migration supports | Match or approved policy delta |
| Key A2 ACTIVE, node unaware | May reject | Accepts | `POLICY_PROPAGATION_LAG` / non-comparable across differing revisions |
| Key A1 REVOKED | Rejects | Rejects | Key lifecycle intact |
| Client REVOKED, key A2 still ACTIVE in cache | Rejects | **Must not accept** | Candidate accept = security regression |
| HS256 algorithm banned after cutoff | Rejects | Rejects | Expected policy decision |
| HMAC-V2 signed tenant missing | Do not use v1 on tenant-integrity endpoints | Rejects | Security policy gate |

Never compare "whether both verifiers accept the same key ID" across **different key registry/policy revisions** and treat it as a crypto bug. Reconcile revisions, effective timestamps, cache freshness, and key owners from a trusted source first.

### 13.2. Algorithm header and protocol version are untrusted selectors

Never let callers drive `Mac.getInstance(...)` via raw `X-Hmac-Alg`; use an allowlist bound tightly to signed bytes and policy. Verifiers must never try `HS512` and fall back to `HS256` on MAC failure. Reconciliation may log `ALGORITHM_NOT_ALLOWED`, while public responses must not enumerate active algorithms or keys.

### 13.3. Regional/instance propagation test

Plan:

1. Warm key A1 `ACTIVE` caches at the gateway and two test backend instances.
2. Control plane commits A1 revocation at revision N+1.
3. Intentionally delay event delivery to one lab node.
4. Send synthetic requests signed with A1's test key to each verification point.
5. Compare outcomes against the published **revocation freshness guarantee**; lagging nodes must refresh, fail closed, or drop out of rotation.
6. Allow an old cache load to finish after invalidation to catch stale-write races.

**Cache TTL is not an instant revocation guarantee.** When stricter consistency is required, use authoritative lookups, policy barriers/acks, or fencing with explicit failure models—never just raise TTLs for higher hit ratios.

## 14. Replay, Retries, and Idempotency in Reconciliation

### 14.1. Same request sent twice does not mean identical outcomes

```mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant A as Active verifier
    participant N as Nonce store
    participant B as Business
    C->>G: Signed POST, nonce N
    G->>A: Attempt r-1
    A->>N: Atomic reserve N
    N-->>A: CREATED
    A->>B: Create order idempotency K
    B-->>A: Committed order O-1
    Note over G: Response lost before client receives it
    C->>G: Retry identical signed POST, nonce N
    G->>A: Attempt r-2
    A->>N: Atomic reserve N
    N-->>A: ALREADY_EXISTS
    A-->>G: Replay rejected
```

Reconciliation must record:

- Attempt r-1 authenticated, authorized, and created order O-1.
- Attempt r-2 blocked as `NONCE_REPLAY`; zero extra orders created.
- The client may not have observed r-1's outcome due to transport loss.

This is **correct behavior** for replay protection, not a regression just because "two attempts returned different statuses."

### 14.2. Retrying with a fresh signature

Clients can generate a **fresh nonce/timestamp and signature** while preserving `Idempotency-Key` per the API contract. The replay guard allows the fresh request to authenticate, and the **business idempotency layer** returns O-1 instead of creating O-2.

Never treat a nonce as a business idempotency key: a nonce is single-use at the credential layer, whereas an idempotency key represents a logical command retried across valid credentials.

### 14.3. Never synchronize shadow by reserving another nonce

If active already reserved nonce N, shadow hitting the same store receives `ALREADY_EXISTS`—a **measurement error**. If shadow reserves before active, it causes active to reject valid requests. Hence, **shadow has no independent live replay verdict** inside the production namespace; test replay on an isolated store or emit `NOT_EVALUATED`.

### 14.4. Check in-flight jobs across cutover

A request authenticated before key rotation or client revocation might still execute post-cutover. If business rules require "no mutations after revocation time," enforce **credential epoch fencing** or authoritative checks at transaction/job execution rather than solely in the security filter. Reconcile commit/queue events by trusted operation ID and policy revision.

## 15. Event Schema and Late-Arriving Data Pipeline

### 15.1. Example data-minimized event

```json
{
  "eventId": "evt-opaque-01",
  "eventType": "HMAC_AUTHN_OBSERVED",
  "eventVersion": 1,
  "trustedRequestId": "req-opaque-123",
  "profile": "CANDIDATE_V2",
  "observationMode": "READ_ONLY_CRYPTO",
  "stage": "CRYPTO_AND_KEY_POLICY",
  "outcome": "REJECT",
  "reasonCode": "SIGNATURE_INVALID",
  "routeId": "POST_INTERNAL_ORDERS",
  "policyRevision": 42,
  "algorithm": "HS256",
  "recordedAt": "2026-11-28T08:00:01Z"
}
```

This schema is **illustrative**. Omit `signature`, `nonce`, `rawBody`, `canonicalRequest`, raw `keyId`, or arbitrary client labels. Include `trustedClientRef` for audits only from verified outputs inside ACL- and retention-controlled storage.

### 15.2. Event delivery commonly has duplicates and disorder

```text
Ingress event  r-1          arrives 08:00:01
Active authn   r-1          arrives 08:00:02
Business event r-1          arrives 08:00:04
Shadow event   r-1          arrives 08:00:07 (late)
Active authn   r-1 (retry delivery) arrives 08:00:08
```

Reconciliation must never double-count `Active authn r-1` on redelivery. Deduplicate by `eventId` and partition key. For late events, enforce a policy-defined **event-time window/watermark**; before the window closes, classify as `PENDING` instead of permanently marking `MISSING_SHADOW`.

### 15.3. Never treat missing events as 401s

Reasons a shadow event may be absent:

- Request unsampled due to sampling/cost budget.
- Candidate lacked protocol-matching signature → `NOT_APPLICABLE`.
- Shadow queue full → `OBSERVATION_DROPPED`.
- Telemetry failure, delay, or drop at a hop.
- Request blocked by gateway/WAF before backend.

Each requires its own classification. **Observability loss is not proof of authentication rejection**; conversely, low coverage means insufficient evidence for cutover.

### 15.4. Ensuring volume accounting completeness

A cohort report should break down counts cleanly:

```text
trusted ingress received attempts
  ├─ blocked at edge
  ├─ reached active verifier
  │    ├─ active authn accepted
  │    │    ├─ authz granted → business accepted
  │    │    └─ authz denied → 403
  │    ├─ active authn rejected → 401/contract
  │    └─ active dependency error → fail closed/5xx
  └─ observations pending / not sampled / missing
```

Stage totals are comparable only after accounting for **sampling, request retries, duplicate event deliveries, timeouts, and measurement points**. Never infer total `HMAC attempts` from `Controller 201` counts.

## 16. Metrics, Dashboards, and Rollout Quality Thresholds

### 16.1. Core SLIs

| SLI | Formula/definition | Notes |
| --- | --- | --- |
| **Observation coverage** | Comparable observations / eligible sampled attempts | Never count `NOT_APPLICABLE` as matched |
| **Crypto mismatch rate** | Unexpected crypto/key-policy deltas / comparable crypto probes | Requires same stage/profile/policy revision |
| **Unsafe acceptance count** | Candidate accepts when trusted active/policy rejects | Highest security priority |
| **Unexpected reject rate** | Candidate rejects approved valid cases / comparable cases | Signals cutover outage risk |
| **Principal/scope parity** | Requests with identical verified identity/scope / comparable accepted requests | Never log raw identities in labels |
| **Authz difference rate** | Permission differences on fixtures/cohorts | 403 differs from 401 |
| **Duplicate side effects** | Logical operations with multiple commits violating idempotency | Requires business/audit correlation |
| **Policy revision lag** | Delay for nodes to apply new revisions | Critical for revocation/key rotation |
| **Shadow dropped/error rate** | Dropped/errored observations / eligible observations | Coverage and instrumentation health |

Thresholds like `0 unexpected candidate accept` on negative security vectors are typically **hard gates**; permissible non-security deltas require organizational sign-off based on SLOs, volume, and risk. Never lock production thresholds without baselines.

### 16.2. Example metric names and PromQL

An application might emit:

```text
hmac_migration_observations_total{profile,stage,outcome}
hmac_migration_comparisons_total{classification,route_id}
hmac_migration_observation_dropped_total{reason}
hmac_migration_events_pending
hmac_migration_policy_revision_applied{region,component}
hmac_migration_business_duplicate_total{operation_type}
```

These names are **illustrative**, not built-in Spring/Micrometer meters. `profile`, `stage`, `classification`, and `route_id` must be **server-bounded enums/allowlists**—never key IDs, client IDs, nonces, signatures, raw paths/queries, or request IDs as Prometheus labels.

Assuming `hmac_migration_comparisons_total` exists:

```promql
sum(rate(hmac_migration_comparisons_total{
  classification="UNEXPECTED_NEW_REJECT"
}[5m]))
/
clamp_min(
  sum(rate(hmac_migration_comparisons_total{
    classification=~"MATCH_ACCEPT|MATCH_REJECT|EXPECTED_POLICY_DELTA|UNEXPECTED_NEW_REJECT|UNEXPECTED_NEW_ACCEPT|IDENTITY_OR_SCOPE_MISMATCH"
  }[5m])),
  0.000001
)
```

This PromQL illustrates the **unexpected reject ratio across classified comparisons**. Production dashboards must isolate the **comparable denominator**, avoiding adding `NOT_COMPARABLE` and `OBSERVATION_ERROR` as if they were passing checks. For rare but severe security mismatches, never rely solely on 5-minute averages: a single credible event can mandate rollback.

### 16.3. Charts to include during canaries

- Attempts by route/cohort and protocol version.
- Active authn accept/reject/error alongside shadow applicable/NA/dropped.
- Mismatch classifications by security stage.
- Policy revision/refresh age across gateways and verifier regions.
- Nonce replays and nonce store errors (without logging raw nonces).
- `401` vs `403` vs dependency `5xx` with clear gateway/backend attribution.
- Idempotency duplicates and business side-effect counts.
- p50/p95/p99 latencies for verification, key lookup, and end-to-end requests.

Never display an "overall match = 100%" chart if most requests were `NOT_APPLICABLE`; always place coverage charts right beside parity results.

## 17. Test Plan: From Golden Vectors to Canary Traffic

### 17.1. Test environments must be properly isolated

A minimal harness includes:

```text
Client A: key-A1 (RETIRING), key-A2 (ACTIVE)
Client B: key-B1 (ACTIVE)
Client C: REVOKED (keys bound to client state)

2 verifier instances + 1 test gateway
shared atomic nonce store
key registry with policy revisions
Clock.fixed in unit/integration tests
test-only shared secrets
golden canonical bytes + expected HMACs
business idempotency fixture
```

**Never use production shared secrets** to build shadow fixtures. Observe aggregate metadata on live traffic within security/privacy policy, and run full byte-level checks using synthetic data in test environments.

### 17.2. Reconciliation matrix

| ID | Scenario | Expected reconciliation |
| --- | --- | --- |
| MIG-01 | Valid V1 fixture, key ACTIVE | Legacy outcome matches golden V1 |
| MIG-02 | Valid V2 fixture, key ACTIVE | Candidate outcome matches golden V2 |
| MIG-03 | V1 request lacking V2 signature | `NOT_COMPARABLE`, never logged as candidate failure |
| MIG-04 | Controlled dual-sign canary with both MACs valid | Crypto parity against both expected fixtures; single authoritative authn |
| MIG-05 | Method changed, signature kept | Rejected at the right stage |
| MIG-06 | Raw query reordered by gateway | Matches contract version; never drops query signing |
| MIG-07 | HTTP/2 lowercase header names | Canonical names match contract |
| MIG-08 | Duplicate `X-Hmac-Key-Id` or signature | Strict rejection at edge/verifier |
| MIG-09 | Raw JSON body field order changed | Old signature fails when hashing raw body |
| MIG-10 | V2 adds signed tenant, caller alters tenant | Rejected, no cross-tenant principal |
| MIG-11 | Low-privilege Client A calls Tenant B resource | `403`/`404` per authz policy, not classified as HMAC failure |
| MIG-12 | Key A1 RETIRING within overlap | Accepted/rejected per active key policy |
| MIG-13 | Key A1 REVOKED, stale node cache | Fails closed or rejects within guarantee |
| MIG-14 | Client C REVOKED while key metadata ACTIVE | No `Authentication` created |
| MIG-15 | HS256 algorithm banned, MAC valid | Rejected by algorithm policy, no fallback |
| MIG-16 | Unknown/duplicate protocol version | Rejected, never guesses legacy default |
| MIG-17 | Expired timestamp | `401`, never confused with invalid signature |
| MIG-18 | Nonce N reserved by active then shadow runs | Shadow **never re-reserves N** |
| MIG-19 | Same nonce N across two active instances | At most one reservation succeeds |
| MIG-20 | Nonce store timeout | Active fails closed; shadow never rescues |
| MIG-21 | Key registry timeout | Active fails closed; distinct error |
| MIG-22 | Gateway retries already-reserved signed POST | Replay rejected, zero second side effects |
| MIG-23 | Business retry with fresh nonce, old idempotency key | One logical operation, multiple HTTP attempts |
| MIG-24 | Business commit succeeds, response lost at proxy | Do not report "unprocessed"; record transport uncertainty |
| MIG-25 | Shadow queue full | Active unchanged, `OBSERVATION_DROPPED` increments |
| MIG-26 | Shadow missing V2 credential | `NOT_APPLICABLE`, not counted as "match" |
| MIG-27 | Active/client identity differs from shadow despite both accepting | `IDENTITY_OR_SCOPE_MISMATCH`, blocks promotion |
| MIG-28 | Duplicate/out-of-order event delivery | Deduplicated by `eventId`, watermark honored |
| MIG-29 | Client key rotation causes policy revision skew | `NOT_COMPARABLE`/propagation lag, not blamed on crypto |
| MIG-30 | Route alias/trailing slash bypasses filter | Security regression, never treated as parity |
| MIG-31 | Spoofed `X-Verified-Client` from gateway or caller | Trust boundary enforced, no bypass |
| MIG-32 | `401`/`403` swapped after deploy | Distinguish authn vs authz via reasons and side effects |
| MIG-33 | Client disconnects after request commits | Business/audit records outcome; retries obey idempotency |
| MIG-34 | Rollback after client/key revocation | Revoked keys/clients and banned algorithms stay rejected |
| MIG-35 | Telemetry contains sentinel secret/nonce/body | Zero sensitive data logged/exported |
| MIG-36 | In-flight job finishes after revocation time | Evaluated against business fencing guarantee |

A suite passing only "MIG-01 PASS and MIG-02 PASS" does not prove migration safety. Especially **MIG-18**, **MIG-27**, **MIG-34**, and **MIG-36** are frequently missed when teams focus solely on lowering `401`s.

### 17.3. JUnit 5 test for pure classifier

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class HmacObservationReconcilerTest {
    private final HmacObservationReconciler reconciler =
        new HmacObservationReconciler();

    @Test
    void candidateRejectingPreviouslyAcceptedFixtureIsUnexpected() {
        var active = observation("req-1", ProbeDecision.ACCEPT, "client-a");
        var candidate = observation(
            "req-1", ProbeDecision.REJECT, null
        );

        assertEquals(
            ReconciliationClass.UNEXPECTED_NEW_REJECT,
            reconciler.classify(active, candidate, true, false)
        );
    }

    @Test
    void candidateAcceptingAnUnsafeRequestIsCritical() {
        var active = observation("req-2", ProbeDecision.REJECT, null);
        var candidate = observation(
            "req-2", ProbeDecision.ACCEPT, "client-a"
        );

        assertEquals(
            ReconciliationClass.UNEXPECTED_NEW_ACCEPT,
            reconciler.classify(active, candidate, true, false)
        );
    }

    @Test
    void absentV2SignatureIsNotAComparison() {
        var active = observation("req-3", ProbeDecision.ACCEPT, "client-a");
        var candidate = observation(
            "req-3", ProbeDecision.NOT_APPLICABLE, null
        );

        assertEquals(
            ReconciliationClass.NOT_COMPARABLE,
            reconciler.classify(active, candidate, true, false)
        );
    }

    @Test
    void acceptedIdentityChangeIsNotSuccessParity() {
        var active = observation("req-4", ProbeDecision.ACCEPT, "client-a");
        var candidate = observation(
            "req-4", ProbeDecision.ACCEPT, "client-b"
        );

        assertEquals(
            ReconciliationClass.IDENTITY_OR_SCOPE_MISMATCH,
            reconciler.classify(active, candidate, true, false)
        );
    }

    private ProbeObservation observation(
        String requestId, ProbeDecision decision, String clientRef
    ) {
        return new ProbeObservation(
            requestId,
            "TEST_PROFILE",
            ProbeStage.CRYPTO_AND_KEY_POLICY,
            decision,
            "TEST_REASON",
            clientRef,
            42L
        );
    }
}
```

This tests the **pure** classifier, not Spring Security or HMAC. Complement it with real requests through `MockMvc`/`WebTestClient`/gateways and **golden vectors**; passing classifier tests alone does not prove signatures, nonces, or permissions work.

## 18. Canary, Reconciliation, and Cutover Process

### 18.1. Phase 0: Baseline and audit

1. Document current signing contracts, routes/methods requiring HMAC, and supported consumers/key versions.
2. Build independent golden vectors and known-failure cases.
3. Identify sources of truth for key/client policy, nonce store, authorization, and business idempotency.
4. Catalog gateway transformations applied to signed fields.
5. Configure trusted correlation IDs, event schemas, redaction, sampling policy, and event-delivery monitoring.
6. Finalize **go/no-go gates** with security and business owners.

### 18.2. Phase 1: Read-only observation

- Enable **read-only** shadow or passive metrics per policy.
- For v1 traffic lacking v2 signatures, mark `NOT_APPLICABLE`; never ask v2 to verify v1 MACs.
- Audit sample bias, dropped observations, policy revision alignment, and event latency.
- Reconcile canonical bytes using **synthetic fixtures**, never by logging raw production payloads.
- Check multiple gateways/regions and route aliases to eliminate blind spots.

### 18.3. Phase 2: Canary signing valid candidate requests

1. Select test clients/tenants or an approved cohort.
2. SDK sends requests following the **exact candidate signature contract**.
3. Only one verifier is active; anti-replay reservation executes once.
4. Monitor HMAC authn, authz, replay, key policy, business idempotency, latency, and response delivery.
5. Verify **canary rollback** never reopens banned keys, clients, or protocols.

For state-changing APIs, never mirror production requests to another business handler to "compare outputs": that executes the command twice. To compare business computations, use **read-only pure functions** or isolated staging/database snapshots.

### 18.4. Phase 3: Ramp-up and cutoff

- Increase traffic gradually by cohort, route, region, and gateway.
- Confirm zero unexpected accepts and zero principal/scope mismatches; approved deltas carry explicit rule IDs.
- Track coverage/lag and catch nodes holding stale key-policy or canonical versions.
- Promote the candidate path to active only after passing gates and approvals.
- Retire legacy by deadline; maintain regression tests proving **legacy is rejected** at cut-over endpoints.
- Keep monitoring post-cutover, as subtle issues surface only when cache TTLs, nonce expiry, and key rotation intersect.

### 18.5. Rollback decisions

**Code rollback** does not authorize **security policy rollback**. If keys are `REVOKED`, clients `SUSPENDED`/`REVOKED`, or v1 algorithms banned due to risk, never re-enable them just to lower `401`s. When no safe serving path exists, choose **fail closed/controlled degradation** and run incident response.

A rollback plan should specify traffic cohorts, the authoritative verifier, nonce namespaces, key state/epochs, migration protocol cutoffs, and post-rollback verification steps.

## 19. Divergence Triage and Incident Playbook

### 19.1. When candidate reject rate spikes

```text
Signal:
  UNEXPECTED_NEW_REJECT rises on POST_INTERNAL_ORDERS.

Triage:
  1. Check denominator: comparable vs high NOT_APPLICABLE?
  2. Compare gateway profile, HTTP version, and canonical target source.
  3. Compare actual vs golden canonical bytes in a test fixture.
  4. Check key/client/policy revisions and clock skew.
  5. Check nonce store: did shadow accidentally reserve?
  6. Separate authn 401, authz 403, dependency 5xx, and edge rejects.

Contain:
  7. Pause canary expansion; never disable HMAC/timestamp/nonce.
  8. Keep active verifier safe; throttle shadow if overloaded.
  9. Fix canonicalization/version/gateway mapping per contract.

Verify:
  10. Run golden vectors, negative tests, proxy, and replay tests.
  11. Re-verify event coverage and policy revision alignment.
```

### 19.2. When candidate accepts requests active/policy rejects

This mismatch is **far more dangerous than false rejects**. Even a single credible event requires priority triage:

1. Block promotion/cutover and mark the security gate failed.
2. Keep raw credentials out of logs; reproduce in a lab using test fixtures.
3. Check whether candidate dropped a signed field, trusted spoofed headers, fell back across algorithms/keys, or misbound tenant/authority.
4. Inspect route matchers, filter ordering, and gateway/direct-backend bypasses.
5. Check key/client revocation freshness and policy revision on the accepting node.
6. Add a regression test for the bug class; re-verify after remediation and review.

Never sweep `UNEXPECTED_NEW_ACCEPT` under `EXPECTED_POLICY_DELTA` using a broad rule. Any intentional policy change permitting a new action requires explicit approval and security review scoped to route/client/time.

### 19.3. When business side-effect counts diverge

Check in order:

- Were there **two HTTP attempts** for one business operation?
- Did the first request commit, lose its response, and trigger a caller retry?
- Did the retry re-sign nonce/timestamp while keeping the right idempotency key?
- Did a gateway/load balancer unsafely retry a POST?
- Did the nonce store lose reservations on failover/eviction?
- Did two instances read the idempotency record concurrently and double-mutate due to missing transactions/unique constraints?
- Was an async job enqueued before client revocation and completed after cutoff?

Do not compare only HTTP `2xx` counts; inspect transaction-level audits, uniqueness/idempotency records, and system side-effect counters.

## 20. Request Reconciliation Implementation Checklist

1. **Separate units:** HTTP attempt, signed request, business operation, audit event—never use signatures as IDs.
2. **Lock migration contract:** method, raw URI/query, signed headers/body, canonicalization version, algorithm, key state, and policy revision.
3. **Pin baseline:** implementation-independent golden canonical bytes and expected HMACs.
4. **Build support matrix:** supported vs unsupported profiles, approved/time-bounded expected policy deltas.
5. **Single active verifier:** read-only shadow writes no nonces, creates no `Authentication`, and causes zero business side effects.
6. **Compare same layers only:** crypto/key, freshness, replay, authorization, and business outcomes are distinct stages.
7. **Flag non-comparable traffic:** V1 signatures do not verify V2; `NOT_APPLICABLE` never counts as a match.
8. **Preserve trust boundaries:** correlation IDs from trusted ingress, principals from registry after MAC, protected forwarded assertions.
9. **Never log sensitive signing data:** secrets, raw MACs, nonces, raw bodies, full canonical requests, and high-cardinality IDs.
10. **Reconcile end-to-end:** ingress→authn→authz→business→response, side effects, and retry/idempotency.
11. **Preserve anti-replay:** atomic once-only nonce reservation, policy-defined client/key scope, no resets during rotation/cutover.
12. **Test key lifecycle:** `STAGED`/`ACTIVE`/`RETIRING`/`REVOKED` plus client-level revocation and cache freshness across all instances.
13. **Test real gateways:** HTTP/1.1/HTTP/2, path rewrites, duplicate headers, `Content-Type`, body transforms, route bypasses.
14. **Monitor coverage:** sampling, dropped shadow observations, late/duplicate audit events, and policy revision drift.
15. **Classify mismatches cleanly:** distinguish expected deltas from unexpected accepts/rejects, identity/scope mismatches, and observation errors.
16. **Verify 401/403/5xx accuracy:** never lump HMAC authn, authorization, and dependency failures together.
17. **Use layered test harnesses:** Java/JUnit, `MockMvc`, `WebTestClient`, multi-instance Redis/nonce stores, controlled fault injection.
18. **Bound shadow:** cap CPU/memory/queues, drop raw credentials after request lifetime, track dropped counters.
19. **Gate canaries on security:** block promotion on any unexpected accept, principal mismatch, replay/bypass, or insufficient coverage.
20. **Roll back without downgrading:** never re-accept banned keys/clients/algorithms, and never disable HMAC to cure false rejects.

**Key takeaway:** **Request reconciliation** in HMAC migration is not merely diffing HTTP status codes or computing signature match rates. You must know **which route each request traversed, which bytes were signed, which key and policy applied, whether the nonce was consumed once, whether principal/authorities matched, and whether business logic executed once**. Compare only equivalent layers under the same contract, and mark missing evidence non-comparable instead of guessing. Keeping **one authoritative authentication path**, read-only shadow, data-minimized audits, and strict security gates lets you cut over without opening new vulnerabilities.
