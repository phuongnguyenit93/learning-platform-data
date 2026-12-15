# Parallel Verification During HTTP HMAC Authentication Migration

## 1. Why Is Parallel Verification Needed?

In the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module, an HTTP request is signed with **HMAC and a shared secret** over a canonical request containing the method, URI/query, signed headers, and/or body digest per contract. The server verifies the signature, credential/key ID, timestamp, and anti-replay nonce before establishing a principal; authorization over tenant, action, and resource remains a separate step.

When changing authentication mechanics, a system serving production partners cannot abruptly switch all traffic from the old verifier to the new verifier. Differences can lurk in **canonicalization**, key lookup, MAC algorithm, signature format, gateway/proxy handling, or clock/replay rules. Simply deploying and waiting for real clients to hit 401 risks outages or bypass windows.

**Parallel/shadow verification** passes **the same observed request** through two evaluators to measure parity before changing which side holds decision authority. Distinguish these concepts:

- **Primary verifier:** the **sole** verifier authorized to decide authentication and drive nonce claiming/principal establishment in production.
- **Shadow verifier:** the second verifier running in observation mode, emitting **internal outcomes** for comparison without affecting the HTTP response, claiming production nonces, or causing side effects.
- **Dual-signature protocol:** the client explicitly sends **two independent signature proofs** per a defined contract; this is a different protocol from running two implementations over a single signature.
- **Dual acceptance:** a policy permitting two protocols during an intentional overlap, scoped by client/key/route/version—**not** an arbitrary "pass if either verifier passes" fallback.

This lesson in the **Migration** chapter focuses on safely migrating from an old verifier to a new one using shadow evaluation, canaries, feature flags, and test evidence while preserving request integrity, anti-replay, key rotation, gateway trust, and authorization.

### Learning outcomes

After this lesson, learners will be able to:

1. Choose a primary/shadow architecture with a single source of authentication authority.
2. Distinguish cases where a single signature can be compared from cases requiring an **independent V2 signature**.
3. Design outcome classifications (`MATCH`, `DIVERGENCE`, `NOT_EVALUABLE`, `SHADOW_ERROR`) without leaking decisions.
4. Prevent double-claiming nonces or letting shadow trigger false replays.
5. Implement Java 17/Spring Security 6 with side-effect-free shadow evaluation.
6. Test canonical method/URI/headers/body across gateways, key rotation, timestamps, and tenancy.
7. Establish migration gates, canary/rollback controls, and bypass-detecting metrics/alerts.

## 2. Illustrative Problem: V1 → V2

Suppose a system has two verifiers:

| Property | V1 (currently enforcing) | V2 (planned replacement) |
| --- | --- | --- |
| Protocol identifier | `hmac-v1-sha256` | `hmac-v2-sha256` |
| HMAC | HmacSHA256 | HmacSHA256 |
| Canonicalization | Legacy path/query handling | Explicit raw-target rules |
| Signed headers | Method + path + timestamp + body hash | Method + raw target + key ID + signed headers + timestamp + nonce + body hash |
| Key lookup | Legacy client ID or key ID | Provisioned exact key ID/version |
| Replay | Timestamp-only or legacy nonce policy | Timestamp + atomic nonce claim |
| Gateway | May rewrite requests | Explicit external/internal target contract |
| State | Production primary | Shadow observation, no authorization granted |

**The problem:** a V1 signature cannot turn into a V2 signature when canonical bytes and signed-field coverage differ. If the client sends only `X-Signature-V1`, the V2 shadow verifier lacks **V2 proof** to conclude the request is "V2 valid." It can validate input parsing, assess canonical compatibility, or compute expected MACs in test harnesses, but must not record `V2_VERIFIED` solely from a V1 proof.

Another plan might transition from `HmacSHA256` to `HmacSHA512` or from K3 to K4. Whenever the **algorithm, secret, or canonical contract** changes, a V2 signer must produce a **dedicated MAC** to validate V2 end-to-end.

### Matrix of comparable cases

| Change | Reuse one signature across both verifiers? | Valid conclusion |
| --- | --- | --- |
| Code refactor keeping identical contract, key, MAC | **Yes** | Compare verifier outputs on the same evidence |
| Execution location change (gateway → backend), identical proof/bytes | Conditional | Compare at the agreed trust boundary |
| Raw URI extraction change with unchanged contract | Conditional | Positive/negative tests check byte parity |
| Canonical contract change V1→V2 | **No** for verifying V2 validity | Requires separate V2 signature or golden fixture |
| Key change K3→K4 | **No** | Requires HMAC signed with K4; new key ID |
| Algorithm change HmacSHA256→HmacSHA512 | **No** | Requires dedicated V2 MAC with proper length/encoding |
| Adding nonce in V2 when V1 did not sign nonce | **No** | Client must sign the nonce in V2 |
| Post-auth authorization change | Not purely HMAC | Test authz policy independently |

## 3. Threat Model When Running Two Verifiers Simultaneously

The greatest risk is **inadvertently adding an acceptance path**.

~~~mermaid
flowchart LR
    C["Client HTTP request"] --> G["Gateway / HMAC adapter"]
    G --> S["Immutable request evidence"]
    S --> P["Primary verifier"]
    S -. "Bounded copy" .-> H["Shadow evaluator"]
    P --> R["Single atomic nonce claim"]
    R --> A["Authenticated principal"]
    A --> Z["Authorization + business"]
    H --> M["Outcome comparison, metrics, audit"]
    H -. "MUST NOT decide" .-> X["No business / no shared nonce write"]
~~~

Failure modes to defend against:

- Code uses `primaryPass || shadowPass`; requests rejected by V1 get accepted due to a bug in V2.
- The new verifier tries all secrets/key versions to "help clients migrate," creating key fallback.
- Shadow calls the replay store `SET NX` before primary, causing **valid requests** to fail with false replay.
- Primary succeeds and shadow then invokes the full verifier, triggering replay and reporting false divergence on dashboards.
- Shadow throws an exception causing production traffic to return 500/503 even though primary succeeded.
- Shadow deserializes or buffers unbounded request bodies, causing DoS/latency spikes.
- Shadow writes an `Authentication` into the shared `SecurityContextHolder`/Reactor Context.
- Clients alter `X-Signing-Version` when the protocol selector is not bound by HMAC.
- The gateway rewrites URIs or gzips bodies between paths, making observed divergences mere instrumentation artifacts.
- Debug/test dumps retain secrets, raw bodies, and signatures that enable replay.
- Indefinite dual acceptance creates **downgrade**; revoked V1 keys "resurrect" via fallback.

**Boundary:** shadow is a migration verification tool, **never a source of authentication trust**.

## 4. Three Operating Modes Must Be Explicitly Named

| Mode | Decision owner | Shadow behavior | Purpose |
| --- | --- | --- | --- |
| `V1_ENFORCE_ONLY` | V1 | None | Pre-migration baseline |
| `V1_ENFORCE_V2_SHADOW` | V1 | V2 read-only evaluation | Pre-canary comparison |
| `V2_ENFORCE_V1_SHADOW` | V2 | V1 read-only, no fallback | Post-cutover regression tracking |
| `V2_ENFORCE_ONLY` | V2 | None | Migration complete |
| `CONTROLLED_DUAL_ACCEPT` | Versioned policy selecting one specific suite | No arbitrary fallback | Deadline-bounded dual suite support |

`CONTROLLED_DUAL_ACCEPT` is a special case: the request declares **one signed version**, and the server selects **exactly one verifier** via route/credential allowlists; V1 requests pass only while policy still permits V1. It is never `V1.verify || V2.verify`.

### Unsafe patterns

~~~java
// WRONG: shadow becomes an authentication bypass path.
boolean accepted =
    oldVerifier.verify(request) || newVerifier.verify(request);
if (accepted) {
    chain.doFilter(request, response);
}
~~~

Also avoid:

~~~java
// WRONG: falling back to V1 when V2 fails without policy/version binding.
try {
    return verifyV2(request);
} catch (BadCredentialsException e) {
    return verifyV1(request);
}
~~~

Instead, **decision policy** selects the authoritative suite and verifier before MAC verification; shadow only measures.

## 5. Invariant Design: One Decision, One Nonce Claim, One Principal

A safe migration preserves these invariants:

1. Each inbound request has **at most one authoritative authentication decision**.
2. Each accepted signed request makes **one production nonce claim path**; shadow creates no additional claims.
3. Only primary publishes the authenticated principal into `SecurityContext` or Reactor Context.
4. Authorization depends on the authenticated principal, never on shadow results.
5. A request rejected by primary **must never** be "rescued" by shadow.
6. Key state, secret, and suite policy are checked by **exact key ID** and active approval.
7. Timestamp/nonce, key ID/suite version must be signed per the active contract.
8. Gateways/proxies must deliver the contract's exact canonical target/body bytes to the verifier.
9. Shadow failures never cause production to fail open; shadow operational errors must be **isolated and recorded**.
10. Any **intentional** change to acceptance policy must be reviewed, versioned, and evaluated separately.

Item 9 has a nuance: **shadow failures may be ignored as observations** when primary decides independently; this does not mean ignoring failures in **primary's** nonce store or secret manager. If primary lacks its nonce store, it must fail closed even if shadow reports pass.

## 6. Authentication Flow and Execution Order

~~~mermaid
sequenceDiagram
    participant C as Client
    participant F as HMAC Adapter
    participant P as Primary Verifier
    participant N as Production Nonce Store
    participant H as Shadow Evaluator
    participant M as Metrics
    participant B as Business
    C->>F: Signed HTTP request
    F->>F: Bounded raw body capture + parsed evidence
    F->>P: Authenticate primary proof/policy
    P->>N: Claim nonce only after MAC valid
    N-->>P: FIRST_USE / ALREADY_USED / UNKNOWN
    P-->>F: Authoritative accepted or rejected
    F-->>H: Sanitized snapshot / bounded shadow task
    H-->>M: Pure evaluation outcome; no replay writes
    alt primary accepted and authz allowed
        F->>B: Continue once
    else primary denied or dependency unavailable
        F-->>C: 401 / 503 per contract
    end
~~~

This diagram shows a **logical flow**; shadow may run concurrently or after primary depending on the model. To avoid impacting production latency, shadow can run bounded asynchronously or over sampled traffic, while **never sending raw secrets/bodies to untrusted queues/logs**.

Both evaluations must share the same time and context source: identical raw method/URI/headers/body, identical observed timestamp, and a pinned policy/key revision (or separate recorded revisions to explain divergence). Never assume two reads of a secret registry at different instants return identical key state.

### Never let shadow touch the authenticated context

In Servlet, `SecurityContextHolder` binds to the execution thread/context by default; shadow must never set or clear primary's principal. In WebFlux, `ReactiveSecurityContextHolder` uses Reactor Context; the shadow observer receives only the required immutable evidence and never mutates the authenticated context or invokes handlers.

## 7. How Does Parallel Verification Differ from Dual-Signature?

**Shadow verifier without protocol change:** both implementations understand `HMAC-REQUEST-V1` and the same key K4. The client sends one signature. Both sides compute the expected MAC from the same canonical bytes and compare; this is true parity testing.

**Shadow verifier across protocol changes:** V2 adds a signed nonce or changes the body digest. A V1 signature authenticates only a V1 message. To test whether V2 passes, the client must send a **V2 signature** or an independently signed V2 conformance fixture. Example:

~~~http
POST /api/hmac/orders HTTP/1.1
X-Key-Id-V1: partner-a-k3
X-Signature-V1: <signature-under-K3-and-V1>
X-Key-Id-V2: partner-a-k4
X-Signing-Version-V2: HMAC-REQUEST-V2
X-Timestamp: 2026-11-28T04:00:00Z
X-Nonce: 45859ac6-a453-43a5-8d42-33d7566b7f73
X-Signature-V2: <signature-under-K4-and-V2>
Content-Type: application/json

{"orderId":"o-401"}
~~~

This is an **illustrative dual-signature protocol**, not a complete RFC/HTTP contract. You must pin down:

- Do both signatures sign the same method/target/body bytes?
- Are K3/V1 and K4/V2 bound to **the same principal/client and authorized audience** in the registry?
- How are version, key ID, timestamp, and nonce HMAC-bound inside **each signature**?
- Which signature headers are excluded from canonical bytes to avoid circularity?
- If one signature is stripped, does the parser reject or apply which policy?
- If the gateway rewrites the URI, which target does each verifier inspect?
- Are header length/count limits and anti-duplicate/header-confusion guards enforced?
- Does **primary** claim the production nonce once while shadow avoids production nonce writes?
- When the V2 client switches to primary, must requests carry valid V2 proof with no V1 fallback?

Do not sign the entire header block including both signature headers circularly. Use shared canonical core fields with versioned domain separators, or an explicit signed manifest/binding, backed by independent golden vectors.

## 8. When Only V1 Signature Is Present: V2 Outcome Must Be NOT_EVALUABLE

When a legacy client sends only `X-Signature-V1`:

| Question | Can V2 shadow conclude? |
| --- | --- |
| Does V2 raw target parsing succeed? | Yes |
| Does V2 body digest match golden bytes? | Yes, if a fixture/known expected exists |
| Is the V2 key ID provisioned? | Readable from registry, if permitted |
| Do timestamp/nonce match V2 syntax? | Checkable read-only |
| Is the V2 signature valid? | **No**, without a V2 signature |
| Can the new nonce be atomically claimed? | **No** via read-only shadow |
| Would V2 authentication succeed in production? | **Cannot be claimed** |

Do not count `V2_VALID` merely because the server computed `HMAC(K4, C_V2)` without **a client-sent V2 signature to compare against**. Anyone holding the server secret can compute the expected MAC; that proves nothing about whether the client signs V2 correctly.

One way to raise migration signal quality is deploying an SDK that sends both V1/V2 signatures in approved canaries, letting shadow verify the **V2 proof**. Clients that have not implemented V2 are classified separately as `NOT_EVALUABLE`, not counted as divergences.

## 9. Comparison Outcomes Need Explicit Semantics

An evaluator can return:

~~~java
enum CryptoOutcome {
    VALID,
    INVALID_SIGNATURE,
    INVALID_INPUT,
    UNKNOWN_CREDENTIAL,
    DISABLED_CREDENTIAL,
    UNSUPPORTED_SUITE,
    NOT_EVALUABLE,
    EVALUATION_ERROR
}

enum ParallelComparison {
    MATCH_VALID,
    MATCH_REJECTED,
    DIVERGENCE_PRIMARY_ONLY,
    DIVERGENCE_SHADOW_ONLY,
    NOT_COMPARABLE,
    SHADOW_ERROR
}
~~~

These names are internal models, not public HTTP codes. When comparing **the same proof** under the same eligibility policy, `VALID/VALID` or `INVALID/INVALID` indicates parity.

With **two intentionally different V1/V2 proofs**, `primary VALID, shadow INVALID` can indicate a **migration readiness issue**, without proving a verifier bug: perhaps the V2 key is unprovisioned, the SDK mis-canonicalized V2, a signed header is missing, or policy disallows V2.

Never add `NOT_EVALUABLE` into the denominator of "V2 signature mismatch rate" in a way that makes rollout readiness look artificially good. Track **coverage** separately:

\[
coverage_{\mathrm{shadow}}
=\frac{\text{requests with sufficient V2 proof evaluated successfully}}
{\text{requests in cohort eligible for V2 evaluation}}
\]

Compare divergences only on subsets with sufficient evidence, matching semantics, and aligned policy revisions.

## 10. Java 17: Separating Pure Cryptographic Evaluation from Nonce Claiming

To keep shadow from writing to the replay store, split the API:

~~~java
import java.time.Instant;
import java.util.Arrays;

record SignedRequestEvidence(
    String clientId,
    String keyId,
    String suiteId,
    String method,
    String rawTarget,
    String timestamp,
    String nonce,
    byte[] canonicalBytes,
    byte[] signatureBytes
) {
    SignedRequestEvidence {
        // Clone to prevent mutable bytes from changing after capture.
        canonicalBytes = canonicalBytes.clone();
        signatureBytes = signatureBytes.clone();
    }

    @Override
    public byte[] canonicalBytes() {
        return canonicalBytes.clone();
    }

    @Override
    public byte[] signatureBytes() {
        return signatureBytes.clone();
    }
}

record CryptoEvaluation(
    CryptoOutcome outcome,
    String credentialRevision,
    String canonicalContract
) {}

interface PureHmacEvaluator {
    // NO nonce claim, auth context, or side effects.
    CryptoEvaluation evaluate(
        SignedRequestEvidence evidence,
        Instant referenceTime
    );
}

interface AtomicNonceClaimer {
    // Called ONLY by the authoritative path.
    boolean firstUse(String credentialId, String nonce);
}
~~~

**Note:** These are illustrative types. In production, `canonicalBytes` must be **constructed server-side from the raw HTTP request** per contract; never trust a client-supplied canonical byte field. Does `SignedRequestEvidence` store secrets? **No**. It holds signatures/canonical bytes, which can still be sensitive data; pass it to the shadow evaluator only within a protected trust boundary, never to general analytics pipelines.

Cloning bytes in the `record` prevents post-capture mutation at the cost of extra allocations. For large bodies, use request-scoped immutable evidence or size-bounded digests/references rather than unbounded raw body copies. Never enqueue raw payment payloads onto arbitrary shadow queues.

## 11. Java 17: Primary Decides, Shadow Only Measures

The minimal example below shows where side effects belong. In a full system, `PureHmacEvaluator` must also verify `ACTIVE` credential state, exact key ID, signing suite, key freshness, and canonical bytes; primary timestamp/nonce handling requires dedicated validation.

~~~java
import java.time.Clock;

record PrimaryDecision(
    boolean authenticated,
    String reason
) {}

final class ParallelHmacAuthentication {
    private final PureHmacEvaluator primary;
    private final PureHmacEvaluator shadow;
    private final AtomicNonceClaimer nonceStore;
    private final ShadowOutcomeSink sink;
    private final Clock clock;

    ParallelHmacAuthentication(
            PureHmacEvaluator primary,
            PureHmacEvaluator shadow,
            AtomicNonceClaimer nonceStore,
            ShadowOutcomeSink sink,
            Clock clock) {
        this.primary = primary;
        this.shadow = shadow;
        this.nonceStore = nonceStore;
        this.sink = sink;
        this.clock = clock;
    }

    PrimaryDecision authenticate(
            SignedRequestEvidence evidence,
            String trustedCredentialId) {
        var observedAt = clock.instant();

        // Primary evaluates the policy-selected signing proof.
        CryptoEvaluation p = primary.evaluate(
            evidence, observedAt);

        // Shadow is side-effect-free; never affects response,
        // principal, or production nonces.
        try {
            CryptoEvaluation s = shadow.evaluate(
                evidence, observedAt);
            sink.record(p, s); // bounded, sanitized metrics
        } catch (RuntimeException ignored) {
            sink.recordShadowFailure(); // no sensitive data
        }

        if (p.outcome() != CryptoOutcome.VALID) {
            return new PrimaryDecision(
                false, "authentication_failed");
        }

        // Example assumes freshness and ACTIVE credential state
        // were accurately verified by primary.evaluate.
        boolean firstUse = nonceStore.firstUse(
            trustedCredentialId, evidence.nonce());

        if (!firstUse) {
            return new PrimaryDecision(false, "replay");
        }

        return new PrimaryDecision(true, "authenticated");
    }
}

interface ShadowOutcomeSink {
    void record(CryptoEvaluation primary,
                CryptoEvaluation shadow);
    void recordShadowFailure();
}
~~~

**This is a skeleton**, not a complete production-safe implementation: it does not handle `UNKNOWN` from the nonce store (a boolean cannot represent timeouts), principal construction, request binding of `trustedCredentialId`, or authorization, and synchronous shadow execution before nonce claiming adds latency. Production requires:

- Replay claims returning **FIRST_USE / ALREADY_USED / UNKNOWN** to fail closed.
- `trustedCredentialId` resolved from the registry after valid MAC, never from client headers.
- A non-blocking, non-throwing shadow sink on the request path with timeouts/bulkheads and sampling.
- Selecting **exactly one primary** per versioned request/route policy.
- Clear snapshot byte ownership and lifecycle management if shadow runs asynchronously.
- Providing **matching proofs** to shadow and primary; never assuming V1 proof suffices for V2.
- Read-only credential access for shadow if needed, with zero writes to audit/replay stores.

The example intentionally isolates the core principle: **primary decides, shadow only observes**.

## 12. Should Shadow Run Before, After, or Concurrently?

There are four options:

| Strategy | Benefits | Risks/conditions |
| --- | --- | --- |
| Sync shadow before response | Immediate result, easy to compare with primary | Increases p95/p99; exceptions must be isolated |
| Sync shadow after primary evaluation | Directly compares primary outcomes | Can block response path; needs latency budget |
| Bounded async shadow | Minimizes user-facing latency | Queue overflow, cancellation, snapshot/lifecycle management |
| Offline conformance/replay traffic | Zero impact on production hot path | Privacy, freshness, and nonce reproducibility |

**Async** does not mean spawning a thread per request or pushing bodies onto unbounded queues. A well-behaved observer has:

- Bounded queue/concurrency, sample rate, and per-route budgets.
- Timeout/shadow drop counters with zero impact on authentication decisions.
- Read-only credential access with least-privilege IAM.
- No logging of secrets, expected MACs, full signatures, or raw bodies.
- No calls to business handlers, webhooks, or event producers.
- A **shadow-only** circuit breaker; primary errors still fail closed.
- Bounded correlation IDs/bucket labels, never raw client/tenant identifiers as metric labels.

If migrating nonce-store logic (Redis driver/namespace), atomicity cannot be verified via pure shadow alone. You need dedicated **integration/fault-injection** tests with an isolated store and real replay contention.

## 13. Double-Claiming Nonces: A Critical Trap in Parallel Verification

Suppose a valid request with nonce `N` has a valid MAC under both verifiers. If both run full `authenticate()` and hit the same Redis key:

~~~text
Primary: SET hmac:nonce:(K4,N) NX → FIRST_USE
Shadow:  SET hmac:nonce:(K4,N) NX → ALREADY_USED
~~~

Shadow reports "replay detected" even though this is **the same inbound request**. Reversing execution order is worse:

~~~text
Shadow:  FIRST_USE
Primary: ALREADY_USED → legitimate request gets 401
~~~

If the code uses `primaryPass || shadowPass`, shadow could accept a request primary rightly rejected, creating a bypass. Neither outcome is acceptable.

### Implementation rules

1. Read-only MAC/canonical/suite/credential verification can run in parallel.
2. Read-only timestamp validation can run using the same `observedAt`.
3. Production nonce claims occur **exactly once** on the authoritative path.
4. Shadow must never write to the production nonce namespace.
5. If shadow uses a simulated store, results represent dry-run tests only and **do not** prove atomic replay guarantees.
6. For nonce-store migrations (Redis A→B), design a dedicated plan specifying **which store is authoritative**, any dual-write/mirroring rules, and the consistency model; never treat two independent `SET NX` calls as a single atomic decision.
7. If the primary nonce store returns `UNKNOWN`/timeout, fail closed; a shadow `FIRST_USE` must never rescue the request.

A thorough test asserts **actual claim count = 1** for an accepted request, even with shadow enabled and retry/error dispatching active.

## 14. Timestamp and Key-State Parity: Never Compare Results Across Different Instants

Two verifiers can disagree **without any canonicalization bug** if they evaluate under different conditions:

| Difference | Example | Impact |
| --- | --- | --- |
| Clock | Primary checks at 04:00:00; shadow processes at 04:06:00 | Timestamp just expired |
| Key revision | Primary sees K4 ACTIVE; shadow reads after REVOKED | Expected time-based policy divergence |
| Allowlist | Primary permits V1; shadow accepts only V2 | Expected migration delta |
| Credential cache | Primary caches revision 11, shadow reads revision 12 | Stale state needing separate assessment |
| Canonical target | Primary signs external URI, shadow uses internal URI | Proxy/canonical mismatch |
| Body bytes | Shadow reads body after stream was consumed | Empty hash or byte corruption |
| Nonce store | Primary claimed N; shadow queries N afterward | "Already used" is natural state |
| Signed proof | V1 has old MAC; V2 lacks signature | `NOT_EVALUABLE`, not invalid |

For fair comparison, capture an **immutable request snapshot** at one clear ingress boundary with a shared `observedAt` and record policy/key revision metadata. If dynamic registries prevent pinning identical revisions, tag mismatches as `POLICY_REVISION_DIFFERENT` or `NOT_COMPARABLE` rather than counting them as V2 cryptographic failures.

### Timestamp validation

Suppose the server accepts:

\[
|t_{\mathrm{server}}-t_{\mathrm{signed}}|\le W
\]

Both implementations must use **the same W, precision, inclusive/exclusive boundaries, and Clock source** for parity tests. With `W=5 minutes` and `Clock.fixed(2026-11-28T04:00:00Z)`, test 03:55:00, 04:05:00, and ±1 second boundaries to catch drift. Production may rely on NTP/monotonic durations, but must not confuse wall-clock request latency measurements with timestamp policy.

### Credential revocation

Shadow might discover via a fresh provider read that K3 is `REVOKED` while primary caches `ACTIVE`. That is a **security signal requiring immediate action**, not a reason to silently promote shadow to decision owner. When primary fails freshness guarantees on key state, **fix or fail-closed primary** through controlled remediation rather than waiting for a "parity threshold" before blocking a revoked key.

## 15. Key Rotation and Verifier Migration Are Two Separate Axes

Key rotation (`K3→K4`) and verifier refactoring (`Implementation A→B`) are separate changes. Separate them to isolate root causes:

| Activity | Key ID | Secret | Canonical contract | Verifier |
| --- | --- | --- | --- | --- |
| Baseline | K3 | S3 | V1 | A primary |
| Refactor parity | K3 | S3 | V1 | A primary + B shadow |
| Verifier cutover | K3 | S3 | V1 | B primary |
| Key rotate | K4 | S4 | V1 | B primary, time-bounded K3 overlap |
| Contract migrate | Provisioned K4/V2 key | S4 or dedicated V2 key per policy | V2 | B V2 primary |

This order is not mandatory for every system, but it isolates faults cleanly. When both canonical contract and keys must change together, use a multi-axis test matrix and **two independent signatures**, never treating the old signature as equivalent to the new one.

### Exact key lookup is an invariant

If an HTTP request declares `X-Key-Id: partner-a-k4`, the verifier must use only the secret bound to K4:

~~~java
// WRONG: falling back to K3 if K4 fails to match.
for (Credential c : registry.allForClient(clientId)) {
    if (verifyMac(c.secret(), request)) {
        return authenticated(clientId);
    }
}
~~~

Correct logic:

~~~text
parse exact keyId K4
  -> registry.getExact(K4)
  -> check key ACTIVE + suite allowed + owner identity
  -> MAC verify using ONLY key for K4
  -> timestamp/nonce check
  -> authenticated principal
~~~

For a credential in `REVOKED` state, even a mathematically valid MAC must be rejected. Shadow must never try revoked keys and report "pass" as a production recovery option.

### Replay namespace across key/version changes

If nonces are scoped to `(credentialId, nonce)`, K3 and K4 have independent namespaces. If the same logical client can generate equivalent proofs across versions, decide whether to scope by `(clientId, nonce)` or signed request digest; document this in the threat model rather than changing it silently during migration. Even with separate namespaces, SDKs must generate a **fresh nonce per request attempt**.

## 16. Spring MVC/SecurityFilterChain: Where to Hook Shadow

A typical Servlet flow looks like:

~~~text
Spring Security 6 / Servlet
  OncePerRequestFilter
    -> bounded raw-body capture/replayable wrapper
    -> parse canonical signed evidence + version/key ID
    -> AuthenticationManager / HmacAuthenticationProvider
         -> PRIMARY cryptographic evaluation
         -> exact key state + timestamp
         -> ONE atomic nonce claim
         -> principal
    -> AuthorizationManager / tenant-resource policy
    -> MVC controller

  Shadow observer (read-only)
    -> copy immutable/sanitized evidence from same request
    -> evaluate second implementation/second proof if present
    -> bounded metrics; no SecurityContext writes or nonce claim
~~~

A clean implementation places **migration orchestration** in one centralized service rather than registering two HMAC filters that both read the body or call `AuthenticationManager`. If two `OncePerRequestFilter` beans are registered, or one filter is registered both globally as a Servlet filter and inside `SecurityFilterChain`, request R1 can claim its nonce twice and fail even with a valid key.

**Test route matching** so security filters do not guard one route while leaving an alias controller unprotected. When a request has a body, the filter must replay the exact bytes to `@RequestBody`, without assuming `ContentCachingRequestWrapper` automatically rewinds a consumed stream.

### Exception semantics

An `AuthenticationException` thrown before `DispatcherServlet` is not necessarily caught by `@RestControllerAdvice`. Production paths rely on `AuthenticationEntryPoint` or an authentication failure handler. Shadow exceptions should be caught at the observer boundary and recorded in internal metrics, **never** turning primary responses into 401 or 500.

Likewise, failures in **primary** secret managers or nonce stores must fail closed (typically 503 per contract), never suppressed as "shadow timeout, ignored."

## 17. Java 17/JUnit 5: Testing That Shadow Never Relaxes Enforcement

This example directly tests `ParallelHmacAuthentication` from Section 11. It uses a fake clock and an in-memory counter; it **verifies orchestration only**, not HMAC-SHA256 or production Redis behavior.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

class ParallelHmacAuthenticationTest {
    private final Clock fixedClock = Clock.fixed(
        Instant.parse("2026-11-28T04:00:00Z"),
        ZoneOffset.UTC);

    private SignedRequestEvidence fixture() {
        return new SignedRequestEvidence(
            "partner-a", "partner-a-k4",
            "hmac-v1-sha256", "POST",
            "/api/orders", "2026-11-28T04:00:00Z",
            "58fa55f1-bd5a-4735-8ad2-1d2a207f7d33",
            "canonical-test-bytes".getBytes(
                java.nio.charset.StandardCharsets.UTF_8),
            new byte[32]
        );
    }

    private static class TestSink implements ShadowOutcomeSink {
        int comparisons;
        int failures;

        @Override
        public void record(CryptoEvaluation p, CryptoEvaluation s) {
            comparisons++;
        }

        @Override
        public void recordShadowFailure() {
            failures++;
        }
    }

    @Test
    void shadowValidCannotOverridePrimaryReject() {
        AtomicInteger nonceCalls = new AtomicInteger();
        PureHmacEvaluator primary = (e, at) ->
            new CryptoEvaluation(
                CryptoOutcome.INVALID_SIGNATURE, "r7", "V1");
        PureHmacEvaluator shadow = (e, at) ->
            new CryptoEvaluation(
                CryptoOutcome.VALID, "r7", "V1");
        AtomicNonceClaimer nonceStore = (id, nonce) -> {
            nonceCalls.incrementAndGet();
            return true;
        };
        TestSink sink = new TestSink();

        var subject = new ParallelHmacAuthentication(
            primary, shadow, nonceStore, sink, fixedClock);

        PrimaryDecision decision =
            subject.authenticate(fixture(), "cred-7f31");

        assertFalse(decision.authenticated());
        assertEquals(0, nonceCalls.get());
        assertEquals(1, sink.comparisons);
    }

    @Test
    void primaryValidClaimsOnceEvenIfShadowRejects() {
        AtomicInteger nonceCalls = new AtomicInteger();
        PureHmacEvaluator primary = (e, at) ->
            new CryptoEvaluation(
                CryptoOutcome.VALID, "r7", "V1");
        PureHmacEvaluator shadow = (e, at) ->
            new CryptoEvaluation(
                CryptoOutcome.INVALID_SIGNATURE, "r7", "V1");
        AtomicNonceClaimer nonceStore = (id, nonce) -> {
            nonceCalls.incrementAndGet();
            return true;
        };

        var subject = new ParallelHmacAuthentication(
            primary, shadow, nonceStore,
            new TestSink(), fixedClock);

        assertTrue(subject.authenticate(
            fixture(), "cred-7f31").authenticated());
        assertEquals(1, nonceCalls.get());
    }

    @Test
    void shadowExceptionNeverAuthenticatesRequest() {
        AtomicInteger nonceCalls = new AtomicInteger();
        PureHmacEvaluator primary = (e, at) ->
            new CryptoEvaluation(
                CryptoOutcome.INVALID_SIGNATURE, "r7", "V1");
        PureHmacEvaluator shadow = (e, at) -> {
            throw new IllegalStateException("shadow_unavailable");
        };
        AtomicNonceClaimer nonceStore = (id, nonce) -> {
            nonceCalls.incrementAndGet();
            return true;
        };
        TestSink sink = new TestSink();

        var subject = new ParallelHmacAuthentication(
            primary, shadow, nonceStore, sink, fixedClock);

        assertFalse(subject.authenticate(
            fixture(), "cred-7f31").authenticated());
        assertEquals(0, nonceCalls.get());
        assertEquals(1, sink.failures);
    }
}
~~~

**Limitations:** the fixture uses synthetic byte arrays rather than real HMAC signatures; this unit test protects **decision authority**, not cryptographic correctness. Separate tests must cover an independent signer, golden canonical bytes, wrong secrets, timestamps/nonces, and key lifecycles.

### Side-effect-free assertions must be explicit

Use Mockito spies in integration tests to assert:

~~~java
// Assertion pattern once spies are injected into production adapters.
verify(productionNonceStore, times(1)).claim(any(), any());
verify(shadowNonceStore, never()).claim(any(), any());
verify(paymentService, times(1)).createPayment(any());
~~~

Adapt assertions to the architecture: if shadow holds no reference to the nonce store, `verifyNoInteractions(...)` is an even stronger check. Never evaluate the same request twice through the full `AuthenticationManager` expecting shadow to behave read-only on its own.

## 18. Spring WebFlux: Reactive Shadow and Body Lifecycle

In WebFlux, `ServerHttpRequest.getBody()` is a `Flux<DataBuffer>`. You cannot arbitrarily subscribe twice to the raw body and expect both verifiers to receive the same bytes. If a filter consumes the raw body to hash it, downstream controllers need a safe replay mechanism; pooled `DataBuffer` instances have explicit release/cancellation lifecycles.

A sound reactive flow:

1. Capture raw body bytes via **bounded capture** or a reviewed streaming strategy.
2. Enforce size limits **on actual received bytes**, never trusting `Content-Length` alone.
3. Build request-scoped immutable `BodyEvidence` holding length/body digest and a replayable body source if needed by the controller.
4. Both pure evaluators read only this shared evidence, never subscribing directly to the HTTP request body.
5. Primary performs the nonce claim via a reactive Redis driver after MAC validation.
6. Shadow emits metrics only, without mutating Reactor Context, secrets, or key state.
7. Release pooled buffers on complete/error/cancel; never cache unbounded `Flux<DataBuffer>`.
8. If shadow uses sampling, avoid unnecessary full-body copying for unsampled requests.

### Reactor pseudo-flow

~~~java
// Reactor pseudocode diagram; types belong to the application.
return captureBodyBounded(exchange, MAX_BODY_BYTES)
    .flatMap(evidence ->
        primaryEvaluate(evidence)
            .flatMap(primary -> {
                // Side-effect-free shadow with bounded execution.
                submitShadowObservation(evidence, primary);

                if (!primary.cryptoValid()) {
                    return Mono.error(
                        new BadCredentialsException(
                            "authentication_failed"));
                }

                // Single nonce claim on the authoritative path.
                return atomicNonceStore.claim(
                        primary.credentialId(),
                        evidence.nonce())
                    .flatMap(result -> switch (result) {
                        case FIRST_USE -> Mono.just(
                            primary.authentication());
                        case ALREADY_USED -> Mono.error(
                            new BadCredentialsException(
                                "authentication_failed"));
                        case UNKNOWN -> Mono.error(
                            new AuthenticationServiceException(
                                "replay_store_unavailable"));
                    });
            })
    );
~~~

This is **pseudocode**, not copy-pasteable Spring code: `submitShadowObservation` needs clear snapshot ownership, error isolation, and non-blocking execution. Authentication/authorization contexts must be populated using proper reactive security primitives; primary dependency `Mono.error` signals must fail closed. Never write `onErrorResume(error -> verifyV1())` when V2 fails.

If primary and shadow share a pooled buffer and one releases early, the other may read corrupted data. During migration, byte preservation and memory safety outweigh saving small allocations.

## 19. Gateways and Reverse Proxies: Comparing at the Right Trust Boundary

Distinguish two architectures:

**A. Gateway is the HMAC verifier.** The gateway verifies signature, key state, timestamp/nonce, and claims replay. The backend receives the principal via **mTLS or a signed internal assertion** validated for issuer/audience/expiry/method/target/body binding. Shadow may run in the gateway or a canary gateway, but must never mint assertions if primary rejects.

**B. Backend is the HMAC verifier.** The gateway forwards the request to the backend. An explicit contract must define the external/internal raw request-target across URI rewrites, header normalization, content encoding, and body handling.

~~~mermaid
flowchart TD
    C["Client signs raw external request"] --> G["Gateway"]
    G --> P["Primary verifier at edge or backend"]
    G -. "Snapshot at same trust boundary" .-> S["Shadow verifier"]
    P --> N["Single authoritative nonce claim"]
    N --> B["Backend authorization"]
    S --> M["Comparison + route/version metrics"]
~~~

### Scenarios to test

| Gateway transform | Parity risk |
| --- | --- |
| `/public/v1/orders` → `/internal/orders` | Primary and shadow sign/verify different URIs |
| Query reorder | Raw target changes |
| `%2F` ↔ `%2f` | Percent-encoded octets differ |
| HTTP/1.1 → HTTP/2 | Pseudo-headers and target/host handling differ |
| Header OWS/comma joining | Duplicate signed headers handled inconsistently |
| gzip decompress/recompress | Raw body digest changes |
| Chunked transfer framing | Must not confuse transport chunks with payload |
| `X-Forwarded-Host`, `X-Original-URI` | Headers from Internet clients can be spoofed |
| Direct backend route | Can bypass gateway verifier |
| Gateway credential cache | Stale revocation policy across versions |

**Positive controls through the actual gateway are mandatory:** V1 primary must accept valid requests with the same target/body; V2 shadow needs V2 proof to evaluate full V2. If both fail due to a proxy rewrite, that does not prove migration parity.

### Never duplicate business requests

A dangerous "traffic mirroring" pattern sends the shadow request through **the business handler/payment service**. Mirroring a payment-creation POST to backend B can trigger double side effects even when both verifiers work properly.

Shadow must execute only the **authentication-evaluation code path**, never invoking controllers, DB writes, message publishers, or outbound APIs. If you must simulate full end-to-end requests to a shadow environment, use isolated fake dependencies and test datasets—never route real production payments.

## 20. Migrating Canonicalization and Signing Suites

Three migration types are common:

### 20.1. Changing implementation while keeping the wire contract

Both evaluators accept `HMAC-REQUEST-V1`, K4, and the V1 signature. This is the simplest comparison: `VALID` in primary must match shadow when credential, policy, and clock align. Byte-level golden vectors pinpoint query, header, or body mismatches.

### 20.2. Changing the canonical request V1→V2

For instance, V1 does not sign `X-Nonce`, whereas V2 signs nonce and key ID. **Never** compare a V1 HMAC against a MAC recomputed over canonical V2 and label the mismatch a bug. Plan:

1. Publish a V2 contract with version/domain separation.
2. Create independent golden canonical bytes/signatures.
3. Have the SDK send **V1 proof + V2 proof** in canary if both sides agree on a dual-sign protocol.
4. Primary checks V1; shadow evaluates V2 proof read-only.
5. Filter to the cohort providing V2 proof with matching key/route policy in the registry.
6. Monitor V2 compatibility and resolve explained mismatches.
7. Promote V2 to primary for the canary; run V1 as read-only shadow.
8. Enforce V2 and retire V1 by deadline.

### 20.3. Changing HMAC algorithm or secret/key version

Between V1 `HmacSHA256` and V2 `HmacSHA512`, MAC length, encoding, and key material can differ. Provision a **dedicated V2 secret**, rather than making the V2 verifier accept truncated client SHA-256 outputs. Key rotation should issue new key IDs instead of mutating "K4 points sometimes to S4, sometimes to S5." If deriving keys from a master key, use a security-reviewed KDF with domain separation—never homegrown string concatenation.

### No "verify one MAC against two secrets and OR"

If a request declares K4, the verifier must fetch **one exact key record**, never trying K3 or K5 when K4 mismatches. Having multiple `ACTIVE` keys during overlap does not permit a request to match arbitrary server secrets.

## 21. Rollout: From Baseline to Cutover and Retirement

A migration plan with concrete checkpoints:

| Phase | Primary | Shadow | Client capability | Gate to advance |
| --- | --- | --- | --- | --- |
| 0 — Baseline | V1 | None | V1 | Security regression and golden V1 pass |
| 1 — Shadow start | V1 | V2 read-only | V1; canary V2 proof if contract changes | Zero shadow side effects, observability ready |
| 2 — Compatibility | V1 | V2 | Expanding dual-proof cohort | Sufficient coverage and mismatches explained |
| 3 — V2 canary | V2 for provisioned cohort | V1 read-only | V2 keys + signer active | Auth/replay/authz/concurrency E2E pass |
| 4 — Expand V2 | V2 per policy | Sampled V1 | Partners migrate on schedule | p95/p99/error budget met, no bypass |
| 5 — Enforce V2 | V2 | V1 audit-only if needed | V1 disabled for migrated clients | Valid V1 MAC rejected per policy |
| 6 — Retire | V2 | Off | V2 | Zero V1 accepted outside policy |

**Capability discovery is informational only:** metadata advertising `preferred=V2` does not mean V1 is blocked, nor does it guarantee every gateway already supports V2. Deploy end-to-end and provision V2 credentials **before** requiring clients to send V2.

### Assign migration owners and SLOs

Assign explicit owners: security owner (threat model), SDK owner (dual proof), API owner (HTTP contract), platform owner (gateway/Redis), operations owner (rollback). Define measurable targets, such as:

- Sufficient shadow-evaluable rate across the selected cohort.
- Zero *unexplained* divergences on required tests and security-critical routes.
- Zero replay double-claims or shadow business side effects.
- p95/p99 latency and CPU/heap budgets within measured limits.
- Zero V1 acceptances once denied by policy.
- Key revocation and multi-region consistency verified.

**Never blindly rely on a threshold like "99.9% shadow match":** the remaining 0.1% could be a bug allowing cross-tenant access or MAC bypass. Security-critical divergences must be investigated and block release.

## 22. Canary Selection and Server-Controlled Feature Flags

Canaries must be selected **server-side** via controlled client/credential/route allowlists, version policies, and release cohorts—never by trusting arbitrary external headers like `X-Use-New-Auth: true`.

Illustrative policy:

~~~yaml
migrationPolicy:
  revision: r21
  routes:
    orders:
      primary: V1
      shadow: V2
      shadowSampleRate: 0.10
  canary:
    enabledCredentialIds:
      - cred-test-101
      - cred-test-102
    primary: V2
  fallbackToOtherVerifierOnMacFailure: false
  productionNonceClaimers: 1
~~~

This YAML is **illustrative**, not a loaded workspace configuration file. `enabledCredentialIds` must come from a trusted registry/flag service and be matched after lookup; never let clients inject arbitrary canary IDs.

### Two distinct flag classes

- **Observability toggle:** turns shadow on/off to shed overhead; never changes acceptance policy.
- **Security policy toggle:** switches primary or enables suites; security-impacting change requiring approval, auditing, rollback rules, and consistent distribution.

Never place an HMAC-bypass "kill switch" on a generic operational flag. If V2 causes an incident, roll back primary under approved policy or halt the route; never pass unsigned requests in production to preserve availability.

## 23. Rollback: Safe Reversion Without Resurrecting Revoked Keys or Suites

A migration rollback might be triggered by:

- A V2 canonicalizer bug causing valid clients to get 401.
- V2 body capture failing when gateways use gzip.
- Stale V2 credential caches.
- V2 replay-store latency spiking p99.
- A region missing the required key/policy version deployment.

Rollback decisions must evaluate:

1. **Does policy still permit V1?**
2. Did the V1 verifier have a security bug forcing its retirement?
3. Are K3/V1 keys already `REVOKED`?
4. Will nonce state still protect V1 requests upon reverting?
5. Can clients already moved to V2 revert to V1 under the agreed minimum suite?
6. Are backfill/gateway consistency and authz policies still intact?

If V1 was disabled due to a security incident, **do not automatically roll back to V1** even if V2 breaks; prefer failing closed, fixing V2, or applying a security-reviewed mitigation. Letting clients automatically fall back to V1 after a V2 401 is a dangerous downgrade path.

### Rolling back replay-store topology too

If V2 introduced a new replay namespace, reverting to V1 can expose replay risks if nonce state was not maintained across scopes. Rollback tests must verify not just V1 HTTP 2xx responses, but that **previously used nonces remain rejected**, revoked keys fail, and tenant authorization holds steady.

## 24. Response Semantics and Privacy When Verifiers Disagree

**Only primary** may influence the HTTP response:

| Primary outcome | Shadow outcome | Response/business action | What to record |
| --- | --- | --- | --- |
| Valid + nonce first-use | Valid | Proceeds to authorization/business | Parity pass |
| Invalid MAC | Valid | 401, **must not proceed** | Critical divergence |
| Valid + nonce first-use | Invalid | Follows primary, authz proceeds | Compatibility gap |
| Invalid MAC | Invalid | 401 | Reject parity, record reasons |
| Valid MAC + replay used | Valid crypto | 401 replay | Shadow does not grant bypass |
| Credential store unavailable | Shadow valid | 503 primary fail-closed | Dependency issue |
| Primary valid + authz deny | Shadow valid | 403/404 per policy | Authorization independent |
| Primary valid | Shadow timeout | Follows primary | `SHADOW_ERROR` and alert |
| Unsupported V2 proof | V2 NOT_EVALUABLE | Follows primary | Insufficient coverage |

In this table, shadow `Valid` means **pure cryptographic/eligibility evaluation**, not proof of atomic nonce claim or authorization. To avoid confusion, name metrics `shadow_crypto_valid` rather than `shadow_authenticated`.

Illustrative public response for primary authentication failure:

~~~http
HTTP/1.1 401 Unauthorized
Content-Type: application/problem+json
Cache-Control: no-store
WWW-Authenticate: HMAC realm="api"

{
  "type": "about:blank",
  "title": "Unauthorized",
  "status": 401,
  "detail": "Authentication is required or invalid.",
  "code": "AUTHENTICATION_FAILED"
}
~~~

Use the `HMAC realm="api"` challenge only if the application **explicitly defines that scheme**; it is not a built-in Spring Security feature. Never expose expected MACs, raw secrets, full canonical bytes, or "shadow V2 says valid" in public responses, as doing so creates credential/replay oracles.

## 25. Observability: Dashboards for Parity and Readiness

A migration dashboard should separate these signals:

| Signal | Bounded labels | Purpose |
| --- | --- | --- |
| `hmac_primary_decisions_total` | route, suite, outcome, reason | Acceptance/security baseline |
| `hmac_shadow_evaluations_total` | route, suite, outcome | Shadow coverage and errors |
| `hmac_parallel_comparisons_total` | route, primaryVersion, shadowVersion, result | Divergence distribution |
| `hmac_shadow_skipped_total` | route, reason | Sampling, overload, missing V2 proof |
| `hmac_shadow_duration` | route, suite | CPU/latency overhead |
| `hmac_nonce_claim_total` | outcome | Primary claims, double-claim detection |
| `hmac_policy_revision` | region, revisionGroup | Cache/deployment convergence |
| `hmac_key_state_errors` | reason | Revocation/key lookup issues |

Use `route` from a route template/allowlist and version/suite from enums. Never use raw client IDs, key IDs, tenant IDs, nonces, signatures, raw targets, full body digests, or request IDs as **metric labels**. Correlation IDs belong in ACL-protected audits/traces, not high-cardinality Prometheus labels.

### Name divergences honestly

A verifier observing a signature mismatch **cannot definitively know** whether URI, key, or body caused it. Assign a component-level cause only when backed by grounded diagnostics in test harnesses or trusted traces. Use a neutral `SIGNATURE_MISMATCH` enum and investigate using independent conformance data.

Track `shadowCoverage = evaluated / eligible` for the target cohort alongside `NOT_EVALUABLE` and `SHADOW_ERROR` separately. A high match rate when only 5% of requests carry V2 signatures is insufficient evidence for cutover.

### Shadow performance cost

Hashing the body twice over raw bytes and running duplicate secret lookups increases CPU and allocations. With 1 MiB bodies and 1,000 in-flight requests, each extra copy of raw body bytes consumes roughly 1 GiB of memory. Therefore:

- Enforce body size limits and bounded shadow sampling.
- When both share the same digest contract, share a trusted **read-only** request-scoped digest.
- When V1/V2 use different digests, compute each properly without retaining unbounded body copies.
- Break down p95/p99 across body reading, digesting, credential lookup, replay store, and downstream latency.
- When shadow is overloaded, **drop and record metrics**; never relax authentication or disable primary crypto.

## 26. Parallel Verification Test Matrix

| ID | Fixture / behavior | Expected outcome |
| --- | --- | --- |
| MIG-01 | Primary V1 valid, shadow V1 clone valid | MATCH_VALID; nonce claimed once |
| MIG-02 | Primary invalid MAC, shadow reports valid | HTTP 401; no override |
| MIG-03 | Primary valid, shadow invalid | Primary still decides; divergence recorded |
| MIG-04 | Primary invalid, shadow invalid | 401; no principal |
| MIG-05 | Shadow throws exception | Primary result unchanged; SHADOW_ERROR recorded |
| MIG-06 | Shadow timeout | Does not block indefinitely; metrics/drop recorded |
| MIG-07 | Shadow returns NOT_EVALUABLE | Not counted as signature mismatch |
| MIG-08 | Only V1 signature present, V2 requires V2 proof | V2 NOT_EVALUABLE, not "V2 passed" |
| MIG-09 | Client sends valid dual-sign V1+V2 | Primary V1 passes; V2 crypto evaluation passes |
| MIG-10 | Dual-sign V1 valid, V2 wrong secret | Primary follows V1; V2 mismatches with no side effects |
| MIG-11 | Dual-sign V2 valid, V1 revoked key | V1 cannot be accepted via fallback |
| MIG-12 | Modify signed version header, keep MAC | Rejected, no downgrade |
| MIG-13 | V2 key ID K4 signed with K3 | Rejected, never tries old secret |
| MIG-14 | K3 REVOKED, valid V1 signature | Policy rejects despite mathematically valid MAC |
| MIG-15 | Request body tampered after client signing | Signature mismatch |
| MIG-16 | JSON whitespace/property order changed | Raw-body digest mismatch per contract |
| MIG-17 | Query order changed | Follows V1/V2 contract, never auto-repairs |
| MIG-18 | Percent-encoding case changed | Tests raw-target byte parity |
| MIG-19 | Duplicate signed headers | Rejects ambiguity before evaluation |
| MIG-20 | Gateway external/internal URI rewrite | Positive control for each verifier per trust boundary |
| MIG-21 | HTTP/1.1↔HTTP/2 through proxy | Published canonical parity maintained |
| MIG-22 | gzip decompress/recompress | Body bytes/digest match contract or reject |
| MIG-23 | Bounded body limit +1 byte | 413; no unbounded shadow buffering |
| MIG-24 | WebFlux body split into varying chunks | Digest independent of chunk boundaries |
| MIG-25 | WebFlux request cancel/error | Releases DataBuffers; no auth success |
| MIG-26 | Double filter registration | R1 never claims nonce twice |
| MIG-27 | Shadow calls production replay store | Test FAILS: violates no-shadow-claim invariant |
| MIG-28 | Primary nonce FIRST_USE, shadow crypto valid | One production claim, request proceeds to authz |
| MIG-29 | Primary nonce ALREADY_USED, shadow crypto valid | 401; no business execution |
| MIG-30 | Primary nonce UNKNOWN, shadow valid | 503/fail closed; shadow does not rescue request |
| MIG-31 | Timestamp at ±W boundary, shared observedAt | No skew between separate Clocks |
| MIG-32 | Primary/shadow policy revisions differ | Classified NOT_COMPARABLE; investigate cache |
| MIG-33 | Credential disabled between evaluations | Do not misreport as cryptographic mismatch |
| MIG-34 | V1→V2 suites same client, nonce reused | Enforces published shared replay scope |
| MIG-35 | 100 concurrent signed requests with same nonce | At most one claim succeeds globally |
| MIG-36 | Redis replication/failover | No double-acceptance violating security guarantee |
| MIG-37 | Spring MVC @RequestBody after capture | Receives exact raw bytes, not empty body |
| MIG-38 | Reactive SecurityContext across requests | No principal leakage |
| MIG-39 | Primary HMAC passes, tenant B lacks grant | 403/404; shadow grants no permissions |
| MIG-40 | Shadow mirrors request to business handler | Test FAILS: business side effects must be zero |
| MIG-41 | Primary signature invalid, shadow valid | Zero DB/event/email side effects |
| MIG-42 | Toggle shadow on/off | Accepted/rejected request populations unchanged |
| MIG-43 | V2 canary with suite enabled/provisioned | V2 primary passes, V1 shadow read-only |
| MIG-44 | V2 canary with V2 proof missing | Rejected per V2 policy, no fallback |
| MIG-45 | V1 disabled after deadline | Valid V1 MAC rejected across all gateways |
| MIG-46 | App rollback with V1 key revoked | V1/key never resurrected |
| MIG-47 | 10% shadow sampling | Coverage/sample counts accurate; never extrapolated blindly |
| MIG-48 | Shadow queue overloaded | Drops/metrics recorded; primary unaffected |
| MIG-49 | Shadow attempts to mutate SecurityContext | Test FAILS, principal must come solely from primary |
| MIG-50 | Public 401 leaks expected MAC/secret | Test FAILS, information disclosure |
| MIG-51 | Shadow logs raw body/signature/nonce | Test FAILS, replay/privacy risk |
| MIG-52 | Spoofed gateway header `X-Authenticated-Client` | Cannot bypass HMAC/mTLS trust |
| MIG-53 | Direct backend request bypassing gateway verifier | Blocked by trust policy |
| MIG-54 | Primary accepted but payment returns 500 | Nonce stays claimed, never auto-rolled back |
| MIG-55 | Client retries intent with fresh nonce | Idempotency prevents duplicate business effects |
| MIG-56 | Stale V1/V2 policy cache | Test detects revocation/convergence violation |

### Selecting test tiers

- **Unit:** MIG-01–08, 12–19, 27–34, 42, 49; verify orchestration and contract.
- **Spring integration:** MIG-09–11, 23–26, 35, 37–41, 43–44, 54–55; filter/provider/nonce/DB.
- **Gateway E2E:** MIG-20–22, 45–46, 52–53; proxy/region/identity.
- **Fault injection:** MIG-06, 30, 32–33, 36, 47–48, 56; dependencies and scaling.
- **Privacy/audit:** MIG-50–51; logs/traces/public responses.

Never rely solely on a `401` response as proof of anti-downgrade: every negative case must pair with a **positive control on the same route, clock, and registry** to rule out environment issues.

## 27. Failure Injection and Migration Stop Criteria

A solid migration gate defines **explicit stop conditions**. Examples:

| Event | Action |
| --- | --- |
| Primary rejects request that shadow passes due to bypass bug | Block cutover, investigate, never open fallback |
| Shadow canonical bytes mismatch on a gateway | Keep V1 primary, fix proxy contract |
| High shadow timeouts/queue overflows | Lower sampling, leave primary untouched |
| Low V2 valid rate because SDK lacks dual-sign | Classify `NOT_EVALUABLE`, complete SDK rollout |
| V2 secret/key unprovisioned | Do not advertise capability for that credential |
| V2 nonce store timeout | Canary fails closed; never rescue with V1 primary once V2 enforced |
| Revoked key accepted on any node | Incident, disable route/credential, do not wait on match rate |
| Cross-tenant authorization gap | Halt rollout, assess data exposure |
| Valid V1 MAC still accepted after retirement | Security violation, fix policy convergence |
| Shadow produces business side effects | Disable shadow immediately, investigate duplicate operations |

**Never roll back a security fix merely to hit an SLO** if rollback reopens a proven vulnerability. Prefer disabling shadow, rolling back code without weakening policy, or failing closed on affected routes.

### Bounded "parallelism"

Two concurrent evaluators do not yield a fair comparison if they read different credential revisions or clocks. In parity tests, pin immutable evidence and a common evaluation time. In live rollouts, instrument revisions and classify mismatches rather than trying to synchronize by shipping secrets or canonical bodies to poorly secured telemetry systems.

## 28. Analysis Exercise: 100% Shadow Pass Yet Production Remains Vulnerable

A team is migrating from V1 to V2 on Spring Boot 3 + gateway:

~~~text
Primary V1:
  key K3, HmacSHA256
  signs method + normalized URI + body digest
  Redis namespace hmac:nonce:v1

Shadow V2:
  key K4, HmacSHA512
  signs raw URI + signed headers + timestamp/nonce + body digest
  runs a second AuthenticationManager on the same HTTP request
  Redis namespace hmac:nonce:v2

Partner SDK:
  still sends only X-Signature-V1, no V2 proof yet

Gateway:
  rewrites /public/orders → /internal/orders

Metrics:
  shadow_pass = true whenever server computes expected V2 HMAC
  "100% shadow compatible"
~~~

A pull request proposes:

~~~java
Authentication a = verifyV1(request);
Authentication b = verifyV2(request);
return (a != null) ? a : b;
~~~

Answer the following:

1. Why is counting `shadow_pass` without a V2 signature wrong?
2. Why does V2 using K4/HmacSHA512 require an independent proof from V1?
3. How can shadow invoking the full `AuthenticationManager` affect nonces?
4. Do two separate Redis namespaces `v1`/`v2` create cross-version replay exposure?
5. Why is `a != null ? a : b` a fallback/downgrade flaw?
6. How does the gateway URI rewrite create false divergence?
7. What defines the primary authentication decision owner?
8. How should effective suite policy and key grants be configured for a canary?
9. Should mirrored requests run through the real payment service?
10. How must metrics separate `NOT_EVALUABLE`, `INVALID`, and `SHADOW_ERROR`?
11. If V2 primary hits a Redis failure, may the V1 shadow result allow the request through?
12. When V2 MAC succeeds but tenant B lacks a grant, is the HTTP response an authentication or authorization concern?
13. Why is updating metadata `preferred=V2` insufficient to deprecate V1?
14. Which tests prove cutover neither increases side effects nor resurrects revoked K3?

**Guidance:** require the SDK to send a **real signed V2 proof**, establish independent V1/V2 canonical vectors; primary is the sole decision owner and shadow evaluates crypto read-only; production nonce claims happen once in the authoritative store. Fix the gateway contract, enforce exact key ID lookup, govern canaries via server policy, and keep authorization separate. Cut over only after coverage and security-critical divergences are fully accounted for.

## 29. Parallel Verification Implementation Checklist

- [ ] Explicit migration goal: verifier refactor, canonicalization change, key change, or MAC algorithm change.
- [ ] Verifiers compare outcomes meaningfully only when proof/contract/key/policy match; otherwise require an independent V2 signature.
- [ ] Primary is the **sole authoritative authentication decision owner**; shadow opens no acceptance paths.
- [ ] No `old.verify || new.verify` or "try alternate key/suite" on MAC failure.
- [ ] Signing version/key ID headers are signed inside the canonical request or equivalently securely bound.
- [ ] Exact key ID lookup with zero resurrection of `REVOKED`/disabled keys.
- [ ] Immutable request evidence captures method/raw target/signed headers/raw body digest at the proper trust boundary.
- [ ] Bounded body capture; accurate Servlet body replay; proper WebFlux `DataBuffer` release/cancellation.
- [ ] Shadow writes no production nonces, creates no principals, and mutates neither `SecurityContext` nor Reactor Context.
- [ ] Production nonce claim occurs **exactly once** after valid MAC, atomically, failing closed on `UNKNOWN`.
- [ ] Timestamp checks share `observedAt`/fixed `Clock` for parity; revision mismatches are marked non-comparable.
- [ ] Shadow exceptions/timeouts/overloads are isolated and never turn primary rejects into accepts.
- [ ] No request mirroring into production business handlers, DB writes, queues, payments, or emails.
- [ ] V1/V2 dual-proof protocol is versioned, preventing header ambiguity and canonicalization gaps.
- [ ] Valid HMAC still undergoes independent tenant/action/resource authorization.
- [ ] Real conformance tests cover gateway external/internal URI rewrites, gzip, HTTP/2, and forwarded headers.
- [ ] Never trust client-supplied identity/forwarded headers; backend verifies gateway mTLS/signed assertions.
- [ ] Positive controls, golden canonical vectors, and an independent signer exist—not just HTTP 401 checks.
- [ ] `NOT_EVALUABLE`, `SHADOW_ERROR`, and policy mismatches are tracked separately from cryptographic divergence.
- [ ] Bounded metric labels; never log raw secrets, full signatures, nonces, canonical requests, or sensitive bodies.
- [ ] Shadow sampling/circuit breakers enforce memory/concurrency budgets without weakening security boundaries.
- [ ] Canaries are controlled by server policy/credential cohorts, never client headers.
- [ ] V2 deployed and provisioned before advertising; V2 primary enabled only for ready credentials/routes.
- [ ] Concurrency, multi-node, Redis failover, and rollback replay-state tests match security guarantees.
- [ ] Key rotation/revocation and suite migration have deadlines, audits, and no old-secret fallback.
- [ ] Cutover gates require investigating security-critical divergences, not merely high match rates.
- [ ] Rollbacks never disable emergency security policies or reopen revoked V1/keys.
- [ ] Runbooks, on-call procedures, alerts, and regression tests verified before production rollout.

**Safe parallel verification is not having two verifiers and accepting whichever passes.** It is a **controlled measurement mechanism**: primary owns decisions and nonce claims; shadow evaluates shared evidence or independent V2 proofs read-only with zero side effects. Only after proving canonical parity, key/suite eligibility, replay safety, gateway consistency, and authorization boundaries should decision authority shift to V2 by cohort and V1 be retired on schedule.
