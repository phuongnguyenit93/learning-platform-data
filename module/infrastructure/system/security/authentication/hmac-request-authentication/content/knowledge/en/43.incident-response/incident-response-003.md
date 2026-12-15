# Replay incident: detecting, isolating, and recovering when HTTP HMAC requests are replayed

## 1. Opening scenario and objectives

An integrating partner sends `POST /integrations/transfers` with `X-Key-Id`, `X-Timestamp`, `X-Nonce`, and `X-Signature`. The server successfully verifies the HMAC signature, records the transaction, and returns the result. A few minutes later, the system receives multiple requests with the exact same timestamp, nonce, and signature. Some requests are rejected, yet several transactions are still created twice across two different deployment regions.

This is a **replay incident** worth investigating: a validly signed message can be resent to repeat an action, even though the replaying party **does not need to know the shared secret**. HMAC proves integrity and key possession at the time the MAC was created, but **does not by itself guarantee a message is accepted only once**.

This lesson belongs to the **Incident response** chapter, topic **Replay incident**, in the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module. The module focuses on authenticating HTTP requests with a shared secret and canonical request protecting method, URI, signed headers, or body; preventing replay with timestamp/nonce, handling key rotation, gateways/proxies, and distinguishing authentication from authorization.

After this lesson, learners will be able to:

- Recognize evidence of replay and distinguish it from legitimate retries and idempotency incidents.
- Assess impact on data/funds/transactions based on **actual side effects**, not just `401` counts.
- Perform triage, containment, evidence preservation, recovery, and post-incident review in a safe order.
- Verify atomic nonce stores, timestamp windows, clock skew, multi-instance/multi-region setups, and key lifecycles.
- Design audits, metrics, runbooks, and Java/Spring MVC/WebFlux tests for replay incidents.
- Keep the system **fail closed** when anti-replay protection loses its ability to protect.

## 2. What is replay? Distinguishing it from retry and idempotency

Suppose the client properly signed the following request:

```text
method:       POST
target:       /integrations/transfers
keyId:        partner-a-v2
timestamp:    2026-11-28T03:15:00Z
nonce:        n-01abc...
bodySha256:   SHA256(exact-body-bytes)
signature:    Base64(HMAC-SHA256(sharedSecret, canonicalRequest))
```

If someone resends the **same signed message** while the server still considers the timestamp valid, the HMAC comparison can still succeed. If the server does not remember used nonces, both requests can enter business logic.

| Phenomenon | Needs a new signature? | Role of nonce/idempotency | How to evaluate |
| --- | --- | --- | --- |
| **Verbatim replay of a signed request** | No | Previously used nonce must be blocked | Suspicious or retry bug; do not allow re-execution |
| **HTTP retry with re-signing** | May have new timestamp/nonce and MAC | New nonce; idempotency key stays the same for same business intent | May be valid under API contract |
| **Idempotent business retry** | Each attempt must still be authenticated | Idempotency store prevents duplicating side effects | Does not replace HMAC or nonce checks |
| **Two distinct requests with identical body** | Each request is signed separately | Nonce usually differs; idempotency follows business intent | Not automatically treated as an attack |
| **Valid HMAC but insufficient permissions** | Signature may be valid | Not directly related to replay | Authorization denies, typically `403` |

**Crucial distinction:** a nonce is proof of freshness in authentication; an idempotency key is a key coordinating business effects. A request with a new nonce but the same idempotency key can be a legitimate retry; a request with an old nonce but a new idempotency key must still be blocked by anti-replay. Do not treat `request_id` or `trace_id` as a nonce.

In incident response, **high `NONCE_REPLAY` counts do not automatically prove an attacker**: an SDK may retry the exact HTTP request after a timeout; the network may replay at some middleware; or malicious activity may be occurring. Keep these hypotheses in parallel until evidence resolves them.

## 3. Protection boundary: replay cannot be solved by MAC comparison alone

A safe HMAC pipeline typically has these steps:

```mermaid
flowchart TD
    A["HTTP request"] --> B["Parse + validate format/size"]
    B --> C["Look up active key version"]
    C --> D["Build canonical request from actual request"]
    D --> E{"MAC valid?"}
    E -- "No" --> F["401; no principal/side effect"]
    E -- "Yes" --> G{"Timestamp within allowed window?"}
    G -- "No" --> H["401; freshness reason"]
    G -- "Yes" --> I{"Atomic nonce claim succeeds?"}
    I -- "Already exists" --> J["401; NONCE_REPLAY"]
    I -- "Store error" --> K["Fail closed; infrastructure error"]
    I -- "Not yet present" --> L["Authentication succeeds"]
    L --> M{"Has authority + matching tenant?"}
    M -- "No" --> N["403/404 per policy"]
    M -- "Yes" --> O["Business handler"]
```

This is an illustrative sequence. Cheap **format/timestamp validation** steps can run before MAC computation to reduce load, but those values must not be trusted as authenticated proof. **Do not claim a nonce before verifying a valid MAC** if doing so allows an attacker using a self-declared key ID/nonce to "burn" nonces belonging to legitimate clients.

Conditions that must not be overlooked during an incident:

1. The canonical request must properly sign the agreed **method, URI/query, signed headers, and body/digest**; altering the body must break the MAC.
2. `X-Timestamp` and `X-Nonce` must be **inside the MAC-protected data**, not merely auxiliary headers read by the server.
3. `X-Key-Id` selects an active secret from the registry; it does not by itself prove client identity.
4. The nonce store must perform an **atomic insert-if-absent** across all instances able to accept requests.
5. After authentication, `GrantedAuthority`, tenant/ownership, and business policy must still be checked separately.

If any of the above fails, re-evaluate the incident's blast radius rather than merely counting replay logs.

## 4. Incident detection signals

Common indicators:

- `hmac.auth.failure` with reason `nonce_replay` spikes rapidly.
- Two or more `auth.success` events for the same **verified client + nonce** when policy requires unique nonces.
- The same operation/transaction executes multiple times even though the contract allows only once.
- `401` spikes after client retry or gateway changes; most show `nonce_replay` or `timestamp_invalid`.
- One deployment region accepts a request already blocked by another region; split nonce stores or replication lag.
- Nonce store returns timeouts/`5xx`, experiences failover or eviction; afterward multiple requests with the same nonce succeed.
- `X-Timestamp` near window edges; clock drift or nonce TTL configured shorter than the acceptance interval.
- Unusual HTTP traffic surge accompanied by duplicate signatures within a short timeframe.

### 4.1. Recommended metric schema

| Illustrative metric | Recommended labels | Meaning |
| --- | --- | --- |
| `hmac_auth_attempts_total` | `service`, `route`, `outcome`, `environment` | Every attempt has exactly one outcome |
| `hmac_auth_failures_total` | `service`, `reason`, `route` | Distinguish bad MAC, replay, timestamp, unusable key |
| `hmac_nonce_claims_total` | `service`, `result=claimed/replayed/error` | Inspect atomic claim outcomes |
| `hmac_nonce_store_seconds` | `service`, `operation` | Dependency latency |
| `hmac_auth_dependency_errors_total` | `dependency=nonce_store/key_store` | Infrastructure failures |
| `hmac_authorization_denied_total` | `service`, `route`, `policy_class` | Distinguish `403` from authentication failures |

Do not put **raw nonces, signatures, key IDs, request IDs, trace IDs, or unbounded client IDs** into Prometheus labels. These values have very high cardinality and can leak information. Per-client/per-request details belong in **access-controlled security audit logs**, using verified references.

### 4.2. Illustrative PromQL alerts

Assuming the exporter actually provides `hmac_auth_failures_total`:

```promql
sum by (service, environment) (
  rate(hmac_auth_failures_total{
    environment="prod",
    reason="nonce_replay"
  }[5m])
)
```

This is **replay failures per second**; an increase alone is insufficient to conclude side effects were duplicated. Correlate with `auth.success` rate, transaction outcomes, and nonce store latency/errors. Alert thresholds must depend on baselines, sample sizes, traffic cycles, and business requirements; a retry bug from an SDK does not necessarily carry the same severity as duplicate financial transactions executing.

Example alert rules with thresholds **for illustration**:

```yaml
groups:
  - name: hmac-replay-incidents
    rules:
      - alert: HmacNonceReplaySpike
        expr: |
          sum by (service, environment) (
            rate(hmac_auth_failures_total{
              environment="prod", reason="nonce_replay"
            }[5m])
          ) > 1
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Replay failures increased at {{ $labels.service }}"

      - alert: HmacNonceStoreErrors
        expr: |
          sum by (service, environment) (
            rate(hmac_auth_dependency_errors_total{
              environment="prod", dependency="nonce_store"
            }[5m])
          ) > 0.1
        for: 2m
        labels:
          severity: critical
        annotations:
          summary: "Nonce store experiencing errors at {{ $labels.service }}"
```

Metric and label names vary by exporter; inspect actual Micrometer/Prometheus output. Alongside error alerts, include **scrape target down/absent metric** alerts: missing data does not mean the system is free of replays.

## 5. First 15-minute triage: confirm the incident before changing config

The response runbook should assign an **incident commander**, **security/auth owner**, **infrastructure owner**, and **business impact assessor** per organizational structure. An initial sequence:

| Order | Check | Expected evidence |
| --- | --- | --- |
| 1 | Is the alert real and is scraping still active? | Curves for `nonce_replay`, attempts, dependency errors, onset time |
| 2 | Is the issue only `401`s or are there `auth.success` events with duplicate nonces? | Security audit by request ID and restricted nonce reference |
| 3 | Were business side effects duplicated? | Correlate transaction IDs, idempotency records, queues, DB ledgers |
| 4 | Did it appear after any deploy? | Client SDK/gateway history, nonce TTL config, Redis cluster, key rotation |
| 5 | Which routes/regions/instances are affected? | Route key, region, pod version, load balancer/traces |
| 6 | Is it limited to a single verified client? | Verified client reference, not self-declared headers |
| 7 | Is the nonce store atomic and retaining data? | Health, persistence/failover, eviction, replication lag |
| 8 | Are clocks skewed between nodes/gateways? | NTP/clock offsets, timestamp distribution |

Do not rush to **flush the entire nonce store** to "unblock stuck requests". If used-nonce markers are lost, the server may re-accept earlier requests still within the timestamp window.

During triage, ask these distinct questions:

- **Replay attempt:** are repeated requests being sent?
- **Replay rejection:** are repeated requests blocked before the controller?
- **Replay success:** did any repeated request authenticate and pass authorization?
- **Duplicate effect:** was business logic executed twice?

These four conclusions differ. A high `NONCE_REPLAY` metric is sometimes evidence that **the defense is working**, not evidence that a double charge occurred.

## 6. Severity classification and impact scoping

Incident severity depends on **actual risk and impact**, not just error counts:

| Example level | Scenario | Action |
| --- | --- | --- |
| Routine investigation | Many `NONCE_REPLAY`s, all rejected, no side effects | Find retry/gateway cause; monitor |
| Elevated | Nonce store unstable/failing, many clients getting `503`, verifier failing closed | Safely restore availability with incident owner |
| Severe | Two requests with same nonce accepted by backend, damage not yet determined | Immediate containment, bound time window and routes |
| Critical | Sensitive side effects duplicated, suspected credential leak or widespread exploit | Activate security incident and business recovery procedures |

These are **triage examples**, not replacements for internal severity definitions. On a transfer endpoint, impact differs from reading a public report; if callers can reuse a signature across multiple routes due to broken canonicalization, blast radius can exceed a single nonce collision.

**Important boundary:** successful replay of a signed request does not by itself prove the shared secret was stolen. An attacker can capture a **request signature and needed payload** without knowing the key. Conversely, if multiple **distinct** requests are validly signed without authorization, investigate secret compromise, SDK exposure, or signing system access.

## 7. Containment: block repeats while staying fail closed

When there are signs of successful replay, containment must prioritize **preventing further side effects** without lowering defenses:

1. **Selectively throttle or pause sensitive endpoints** (gateway rules, server-side feature flags, rate-limit/deny rules) if risk of continued financial/data loss is high. Record approver, scope, and timestamp.
2. **Do not disable MAC, timestamp, nonce, or key status checks.** Such changes can turn a blocked replay wave into an exploit.
3. **Restore atomic nonce claiming** before reopening business flows. If the store is unavailable, reject/`503` per policy rather than "allow if cache miss".
4. **Rate-limit at the edge** by trusted route/client reference and abuse indicators; do not use a self-declared `X-Client-Id` header to block a partner as if authenticated.
5. **Preserve evidence**: do not delete logs, nonce records, or audit trails just for quick remediation.
6. **Consider revoking/rotating keys** when credential exposure is evidenced or directed by security; rotation can affect multiple clients and does not replace atomic replay protection.
7. **Close bypass paths**: direct backend endpoints, failover regions, legacy verifiers, or gateways passing through unsigned/internal identity headers.

### 7.1. When the nonce store fails: what does fail closed mean?

If an atomic `claim` operation times out, loses connection, or has an uncertain commit state, the system **must not assume the nonce is unused**. It must return an appropriate infrastructure error, typically `503 Service Unavailable`, and prevent the handler from executing side effects.

A network timeout outcome can be **ambiguous**: Redis may have written the nonce while the response was lost. Retrying the exact same request when the store recovers may be treated as a replay. Therefore the runbook must instruct clients to **generate a new timestamp/nonce, re-sign**, and use an **idempotency key** per contract so business operations are not duplicated.

### 7.2. When in-flight data integrity is at risk

If a sensitive financial endpoint may have duplicated transactions, it may be necessary to pause related processing queues/settlements and switch to controlled review mode. **Do not unilaterally delete or reverse transactions** before verifying ledger state and business policy; compensating transactions can introduce additional impact.

## 8. Designing an atomic nonce store

An implementation must ensure: for each **nonce scope defined by contract**, at most one request with a valid MAC can **successfully claim** within the anti-replay window.

The key can be defined by `verifiedClientId + nonce` if the contract requires nonce uniqueness across all key versions of the same client. It can also be namespaced by API/operation if approved by the threat model; do not blindly include `keyId` in the scope and inadvertently allow duplicate nonces across key rotations.

Redis example:

```text
SET replay:<opaque-nonce-reference> "1" NX PX <ttl-milliseconds>
```

- `NX` writes only if the key does not exist.
- `PX` sets TTL in milliseconds.
- Success → nonce claimed; nil returned because key exists → replay.
- Timeout/connection error → **infrastructure error**, not treated as a fresh nonce.

**Protecting data stored in keys:** avoid storing raw nonces/sensitive client IDs directly when avoidable; derive `opaque-nonce-reference` via a dedicated keyed HMAC for the replay namespace, e.g., `HMAC-SHA256(storeNamespaceKey, encodeLengthPrefixed(clientId, nonce))`. The key used for references **differs** from the shared secret signing HTTP requests. Encoding must be unambiguous, the key managed by a secret manager, and rotation planned so it does not accidentally break detection of older nonces.

### 8.1. TTL must be long enough

Suppose the verifier accepts timestamps when:

```text
abs(serverNow - signedTimestamp) <= allowedSkew
```

A request can be accepted earliest near `signedTimestamp - allowedSkew` and latest near `signedTimestamp + allowedSkew`. Thus, if setting a fixed TTL from **first claim**, a conservative duration is **at least `2 * allowedSkew + margin`**, depending on boundary rules, latency, and committed clock drift. Alternatively, compute expiry from `signedTimestamp + allowedSkew + safetyMargin`, ensuring the store retains the marker until that request is no longer eligible for freshness.

This reasoning follows a **specific timestamp contract**, not a universal TTL for all systems. If the contract permits asymmetric/future timestamps or long queue delays, derive TTL from the **longest acceptance span**. Too short a TTL can let the same nonce become "fresh" again before the timestamp window closes.

### 8.2. Do not use check-then-set

```text
// WRONG under concurrency:
if (!cache.exists(key)) {
    cache.put(key, true);
    acceptRequest();
}
```

Two instances can both see "not present" and both accept. Use an atomic conditional insert, transaction/unique constraint, or equivalent primitive with appropriate consistency.

**Do not equate "Redis is running" with "global uniqueness is guaranteed":** failover, async replication, cluster partitions, or multi-region active-active setups can drop or delay nonce markers. Test specifically against the topology that can receive the same client request.

## 9. Multi-instance and multi-region: which region accepted?

A common failure pattern:

```mermaid
flowchart LR
    C["Client / replayed request"] --> LB["Load balancer"]
    LB --> A["API region A"]
    LB --> B["API region B"]
    A --> NA["Nonce cache A"]
    B --> NB["Nonce cache B"]
    NA -. "replication lag" .-> NB
    A --> BA["Business write"]
    B --> BB["Business write"]
```

With separate caches or asynchronous replication, both A and B can treat the same nonce as fresh. If the business write also lacks an idempotency constraint, side effects can be duplicated.

Investigate in order:

1. Do all ingress points use the **same nonce namespace and consistency model**?
2. Are TTLs and eviction policies identical across regions? Did failover lose unreplicated keys?
3. Are there direct backend call paths bypassing the gateway/nonce store?
4. Did key rotation/canonical protocol versioning create two unintended replay scopes?
5. Did replay timing coincide with resizing, region shifting, or nonce cache restarts?

Fixes depend on architecture: **one shared atomic store**, routing to a controlled consistency domain, or business-layer transaction/unique constraints as defense-in-depth. If global uniqueness cannot be guaranteed, constrain request acceptance scope so two independent regions cannot process the same nonce; do not claim active-active safety merely because each region has its own Redis.

## 10. Clock skew and timestamp windows in replay investigations

Client-signed timestamps must be checked by the server using a **trusted clock**. Bugs that easily cause false positives or widen the replay window:

- Client sends epoch **milliseconds** while server interprets seconds.
- SDK sends local time without offset while server parses it as UTC.
- One node drifts significantly relative to NTP, causing the same request to succeed on one node and fail `401` on another.
- Allowed skew is widened dramatically to "reduce integration errors".
- Timestamp sits outside the MAC, allowing modification without the secret.
- Nonce TTL expires before the timestamp becomes invalid.

At minimum, the incident timeline must record **server receipt time**, the parsed/validated signed timestamp, and clock/NTP status per node. Never use the client-supplied timestamp as proof of when the request arrived.

**Do not respond by infinitely widening the freshness window.** If real clock drift exists, fix clocks, SDK formatting, gateway delays, and retry policies; adjust skew only after security review because wider windows give replays longer usable lifetimes.

## 11. Gateways/proxies and capturing signed requests

HMAC requests pass through TLS termination, load balancers, API gateways, and proxies. Distinguish:

| Possibility | Signal | Investigation |
| --- | --- | --- |
| Gateway retries verbatim `POST` after timeout | Same MAC/nonce sent to backend multiple times | Inspect gateway retry policy, response timeouts, initial side effects |
| Client SDK retries verbatim payload with old signature | `NONCE_REPLAY` spikes matching a release | Inspect retry interceptor, timestamp/nonce regeneration |
| Proxy rewrites path/headers causing MAC mismatch | `MAC_MISMATCH` spikes, not necessarily replay | Compare canonicalization contract at exact trust boundary |
| Gateway verifies HMAC while backend trusts self-declared headers | Possible authentication bypass | Trust only gateway-protected verified assertions; scrub Internet headers |
| `X-Nonce` header stripped or duplicated | Malformed `401` spikes or wrong replay state | Test H1/H2/H3, duplicate handling, and hop-by-hop filtering |
| Someone replays an observed request | Same signed bytes arrive from a different source/path | Correlate audits with permitted infrastructure data and policy |

**"Same signature" alone is insufficient:** a protocol can yield matching signatures if canonical inputs match; check **nonce/timestamp/route/authenticated client** and side-effect evidence. Conversely, an attacker with a leaked secret can sign fresh requests with fresh nonces, which will not appear as `NONCE_REPLAY`. During investigation, do not narrow hypotheses to a single counter.

Ensure canonical requests verify actual method, URI/query, signed headers, and body bytes. Never disable MAC checks to "debug replay". If the gateway is the sole verifier, the backend must receive identity via a trusted internal channel rather than a client-sent `X-Verified-Client`.

## 12. Audit and forensic evidence: sufficient without leaking credentials

Security logging is useful when an investigation can link events together:

```json
{
  "event": "hmac.auth.failure",
  "time": "2026-11-28T03:15:18Z",
  "request_id": "req-7af2",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "route": "integrations.transfers.create",
  "auth_stage": "freshness",
  "outcome": "failure",
  "reason": "NONCE_REPLAY",
  "client_ref": "unknown",
  "status": 401
}
```

`client_ref=unknown` is the prudent choice when the audit cannot establish identity. If the verifier already checked the MAC with an active key before detecting the duplicate nonce, the system may log a **verified client reference with explicit trust level** per audit policy, but must never infer a verified client from `X-Key-Id` on a request lacking a valid MAC.

Success events and business data:

```json
{
  "event": "hmac.auth.success",
  "request_id": "req-7af1",
  "route": "integrations.transfers.create",
  "client_ref": "partner-reporting",
  "outcome": "success"
}
```

To correlate multiple attempts using the same nonce without storing raw nonces, use a **nonce reference** computed with a separate audit HMAC key using unambiguous encoding, bounded scope, and appropriate retention. Similarly, a signature fingerprint for correlation (if truly needed) must follow a security-reviewed design, never raw client MACs written into logs.

**Do not log into audits/incident tickets:**

- Shared secrets, secret rotation material, full `Authorization`, or raw `X-Signature`.
- Full canonical requests containing sensitive queries/bodies, raw order bodies, or personal data.
- Raw nonces and signatures together with full timestamps if doing so risks enabling replay within the window.
- `Exception.getMessage()`/stack traces containing sensitive headers or raw forwarded identities.

Evidence to retain in an access-controlled investigative store: request IDs, normalized routes, server timestamps, node/region, deployment version, nonce references, atomic claim outcomes, key states, and business transaction IDs. If sensitive evidence must be preserved for legal purposes, apply approved retention, encryption, access restrictions, and chain-of-custody procedures.

## 13. Determining exact business impact

A `NONCE_REPLAY` alert does not answer "how many transactions were duplicated?".

Verification workflow:

1. Determine the **suspected window** from receipt times, nonce store incident boundaries, deployments/failovers, and allowed timestamp skew.
2. List routes with side effects (transfers, order creation, webhook fulfillment, token issuance, etc.) vs. read-only routes.
3. From verified audit events, correlate `request_id`, `client_ref`, `transaction_id`, and business state.
4. Check whether there were **two commits** or merely two HTTP attempts against one record.
5. Check downstream jobs, event buses, outbox/inbox tables, idempotency ledgers, and external providers so effects outside the primary database are not missed.
6. Separate items into **committed**, **pending**, **rolled back**, **compensated**, and **unverified**.

If a transaction was processed multiple times, remediation may require **compensating actions** per business policy; do not delete evidence or mutate ledgers directly. Disabling keys or closing endpoints **does not automatically reverse** completed side effects.

### 13.1. Replay and idempotency require two distinct controls

| Control | What it blocks | What it does not block |
| --- | --- | --- |
| HMAC + canonical body/method/URI | Request tampering without the secret | Replaying a signed message while still valid |
| Timestamp window | Overly old or far-future signatures | Replaying within the window |
| Atomic nonce store | Reusing a nonce within protected scope | **Newly signed** requests with fresh nonces and the same business intent |
| Business idempotency key + unique constraint | Duplicating side effects of one intent | Forged requests or bad MACs |
| Authorization/tenant policy | Unauthorized actions despite valid MAC | Replay of an otherwise authorized action |

Placing each control in its proper scope avoids fixing the wrong layer. If anti-replay already blocked every repeated request yet business logic still created two transactions from one request due to internal retries, the bug is in **idempotency/transaction semantics**, not the nonce store.

## 14. Java: a clear, fail-closed anti-replay gate

Example separating signature verification, freshness, and atomic claim:

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import org.springframework.security.authentication.BadCredentialsException;

public record VerifiedHmacIdentity(
        String clientId,
        String tenantId,
        String keyVersion) {}

public interface AtomicNonceStore {
    enum ClaimResult { CLAIMED, ALREADY_USED }

    // Infrastructure errors must be thrown separately, never default to CLAIMED.
    ClaimResult claim(
            String trustedClientId,
            String nonce,
            Instant expiresAt);
}

public final class HmacReplayGuard {
    private final AtomicNonceStore nonceStore;
    private final Clock clock;
    private final Duration allowedSkew;
    private final Duration safetyMargin;

    public HmacReplayGuard(
            AtomicNonceStore nonceStore,
            Clock clock,
            Duration allowedSkew,
            Duration safetyMargin) {
        this.nonceStore = nonceStore;
        this.clock = clock;
        this.allowedSkew = allowedSkew;
        this.safetyMargin = safetyMargin;
    }

    public void verifyFreshnessAndClaim(
            VerifiedHmacIdentity verified,
            Instant signedTimestamp,
            String nonce) {
        // Caller MUST verify MAC and key status before invoking.
        Instant now = clock.instant();

        if (signedTimestamp.isBefore(now.minus(allowedSkew))
                || signedTimestamp.isAfter(now.plus(allowedSkew))) {
            throw new BadCredentialsException(
                    "Invalid HMAC authentication");
        }
        // Nonce syntax/entropy contract must be validated in parser.
        Instant expiresAt = signedTimestamp
                .plus(allowedSkew)
                .plus(safetyMargin);

        AtomicNonceStore.ClaimResult result =
                nonceStore.claim(verified.clientId(), nonce, expiresAt);
        if (result == AtomicNonceStore.ClaimResult.CLAIMED) {
            return;
        }
        if (result == AtomicNonceStore.ClaimResult.ALREADY_USED) {
            throw new BadCredentialsException(
                    "Invalid HMAC authentication");
        }
        // Null or out-of-contract state is an infrastructure error:
        // never treat it as a fresh nonce.
        throw new IllegalStateException(
                "Invalid response from nonce store");
    }
}
```

This is an **illustrative skeleton**, not a complete application. The caller must construct the canonical request per contract (method, URI, signed headers, and body digest), look up the key version, compute `Mac.getInstance("HmacSHA256")` with the matching secret, decode/compare the MAC using `MessageDigest.isEqual`, and only then invoke the guard. `AtomicNonceStore` is an application interface requiring a genuinely atomic implementation; `ClaimResult` must never return `null`, missing results, or "false success".

**Important note on expiry:** implementers must calculate the actual TTL as `expiresAt - clockNow` from a consistent clock source, ensuring TTL covers the window; handle skew between application and store, invalid/overflow TTLs, and expiration consistency. `signedTimestamp` is MAC-bound, yet must not be used alone for protection if the MAC is invalid.

If `nonceStore.claim` throws a connection error, map it to a **fail-closed** infrastructure error (typically `503`), never `ALREADY_USED` or `CLAIMED`. If code retries `claim` on timeout, account for uncertain commit states; retrying the original request can become a replay and must not justify bypassing the guard.

## 15. Spring MVC and Spring WebFlux in incident response

### 15.1. Spring MVC

A custom `OncePerRequestFilter`/`AuthenticationProvider` can:

1. Parse and validate headers/canonical bytes per contract.
2. Have `AuthenticationManager` verify HMAC and key version.
3. Check timestamp/atomic nonce claim.
4. Create `Authentication` with trusted principal/authorities and attach to `SecurityContextHolder`.
5. Call `FilterChain` and let authorization/controllers proceed.

When `BadCredentialsException` occurs due to nonce replay, the filter must clear the security context, invoke the authentication entry point, and not run the controller. With `@Async`/Servlet async, never let side effects run on another thread **before** authentication completes.

```java
// Pseudocode for handling at the security boundary:
VerifiedHmacIdentity identity;
try {
    identity = signatureVerifier.verify(request);
    replayGuard.verifyFreshnessAndClaim(
            identity, parsedTimestamp, parsedNonce);
} catch (AuthenticationException ex) {
    SecurityContextHolder.clearContext();
    entryPoint.commence(request, response, ex); // typically 401
    return;
}

Authentication auth = tokenFactory.authenticated(identity);
SecurityContext context = SecurityContextHolder.createEmptyContext();
context.setAuthentication(auth);
SecurityContextHolder.setContext(context);
try {
    chain.doFilter(request, response);
} finally {
    SecurityContextHolder.clearContext();
}
```

This snippet does **not** by itself handle nonce-store infrastructure exceptions; in an implementation, map them separately to an error handler returning an appropriate server error without continuing the chain. The `catch (AuthenticationException)` scope covers only authentication so downstream authorization failures from `chain.doFilter` are not turned into `401`. `signatureVerifier`, `replayGuard`, `tokenFactory`, and `entryPoint` are application abstractions, not built-in APIs. Handle already-committed responses and filter ordering properly in the Spring Security chain.

### 15.2. Spring WebFlux

WebFlux uses `AuthenticationWebFilter`, `ReactiveAuthenticationManager`, and `ReactiveSecurityContextHolder`. Atomic claims should be **reactive/non-blocking** when the nonce store is over the network. Never call `block()` or manual `subscribe()` on the event loop; the chain must wait for verification + claim to succeed before invoking handlers.

```java
// Reactive sketch: both steps must compose via subscription.
Mono<VerifiedHmacIdentity> verified =
        signatureVerifier.verify(exchange)
            .flatMap(identity ->
                reactiveNonceStore.claim(
                        identity.clientId(),
                        signedNonce,
                        expiresAt)
                    .flatMap(claimed -> {
                        if (!claimed) {
                            return Mono.error(
                                new BadCredentialsException(
                                    "Invalid HMAC authentication"));
                        }
                        return Mono.just(identity);
                    }));

// Claim timeouts must propagate as infrastructure errors; never onErrorReturn(true).
```

This snippet assumes `signatureVerifier.verify` has checked MAC/key and timestamp/nonce syntax; `signedNonce` and `expiresAt` are computed/validated per contract. `reactiveNonceStore` is an application interface; the boolean result is the atomic claim outcome and must **never** default to a fallback boolean if the store fails to respond. Test retries/resubscriptions in reactive chains, as a publisher can be resubscribed if the pipeline is misdesigned.

## 16. Reproduction tests and fix verification

The goal is not just "the second request returns `401`". You must prove the first request succeeds per policy, the second request **produces no additional side effects**, and the mechanism holds across the entire deployment topology.

| Test | Setup | What to assert |
| --- | --- | --- |
| Positive control | Valid MAC, valid timestamp, fresh nonce | Authentication succeeds, correct client/tenant |
| Sequential replay | Resend identical signed request | Second returns `401`, no new side effects |
| Concurrent replay | Two simultaneous attempts with same nonce | **At most one** atomic claim succeeds |
| Multi-instance | A and B sharing the same store | Do not both accept the nonce |
| Multi-region | Real topology/failover | Global uniqueness per contract, no split-brain acceptance |
| TTL boundary | Timestamp near window boundary | Nonce is not "forgotten" while window remains valid |
| Expired timestamp | Valid MAC but old timestamp | `401`, no claim/no side effect |
| Far-future timestamp | Valid MAC, skewed timestamp | `401` |
| Bad MAC + real client nonce | Without valid secret | `401`; does not "burn" real client's nonce |
| Store timeout | Atomic claim failure | Fail closed, server error, no business execution |
| Redis eviction/failover | Marker lost or rolled back | System maintains fail-closed/appropriate consistency policy |
| SDK verbatim retry | Request times out and is resent | Retry blocked if claimed; application guides re-signing |
| Re-signed retry, same idempotency key | New nonce/MAC | Anti-replay passes, business not duplicated |
| Key rotation | Two keys of same client | Nonce scoped properly across versions per contract |
| Authz denied | Valid HMAC, missing authority | `403`, no side effect |
| Gateway retry | Gateway resends POST signed bytes | No duplicate side effect |
| Canonical body tamper | Body changed after signing | `401` due to MAC mismatch; nonce not claimed |

### 16.1. JUnit behavioral test example

```java
@Test
void replayOfValidSignedRequestIsRejected() throws Exception {
    // Test fixture with Clock.fixed, key registry, fresh nonce store.
    SignedRequest signed = testSigner.newValidPost(
            "/integrations/transfers",
            "nonce-unique-0001",
            "{\"transferId\":\"T-17\"}");

    var first = testApi.execute(signed);
    var replay = testApi.execute(signed); // preserves MAC/timestamp/nonce

    assertThat(first.status()).isEqualTo(201);
    assertThat(replay.status()).isEqualTo(401);
    assertThat(transferRepository.countById("T-17")).isEqualTo(1L);
}
```

`testSigner`, `testApi`, `SignedRequest`, and `transferRepository` are **application fixtures**, not built into JUnit/Spring. Tests must verify record/outbox event counts, not only HTTP status. If the real endpoint returns `200` instead of `201`, adjust per contract; what matters is the first request is allowed and the second is blocked.

### 16.2. Race-free atomic claim test

```java
@Test
void exactlyOneAtomicClaimWinsForSameClientNonce()
        throws Exception {
    String verifiedClient = "partner-reporting";
    String nonce = "nonce-concurrent-0001";
    Instant expiry = fixedClock.instant().plusSeconds(600);

    // Two tasks started on a barrier in test fixture,
    // but must use production-like nonce store topology.
    List<AtomicNonceStore.ClaimResult> results =
            concurrencyHarness.claimTwiceAtOnce(
                    nonceStore, verifiedClient, nonce, expiry);

    assertThat(results)
            .containsExactlyInAnyOrder(
                    AtomicNonceStore.ClaimResult.CLAIMED,
                    AtomicNonceStore.ClaimResult.ALREADY_USED);
}
```

`concurrencyHarness` is a hypothetical helper; tests need a real environment to prove Redis/DB atomicity rather than mocks. Cross-region/restart tests must verify failure modes under replication lag or failover. The **"at most one" property** still holds even if both attempts fail due to dependency unavailability, though healthy-store atomicity tests should require exactly one `CLAIMED`.

### 16.3. Spring integration tests

In Spring MVC use `MockMvc` with real security filters; in WebFlux use `WebTestClient` with the real `SecurityWebFilterChain`. Inject `Clock.fixed` so timestamp tests do not depend on wall-clock time, and isolate nonce store/test namespaces between tests.

To avoid false positives, a replay test must have a **successful positive control**, followed by sending the exact same request; do not craft a wrong placeholder signature and conclude replay protection works upon seeing `401`. Also assert `auth.failure reason=NONCE_REPLAY` in a test audit sink, rather than `MAC_MISMATCH`/`TIMESTAMP_INVALID`.

## 17. Service recovery and verifying no replay successes remain

Once the root cause is isolated, recovery should have explicit exit criteria:

1. **Fix deployed** at every ingress point, instance, and region; uniform clock/TTL/replay scope configuration.
2. **Nonce store atomicity and consistency verified**; unresolved failure modes must remain traffic-restricted or fail closed.
3. **Test replay requests blocked** sequentially, concurrently, and via gateway; altering body/nonce/timestamp does not make verifiers accept an old MAC.
4. **Business idempotency** prevents duplicate side effects on re-signed retries.
5. **No bypass paths** via legacy keys, self-declared gateway verified headers, unfiltered routes, or workers executing before auth.
6. **Metrics and audits** distinguish replay failures, auth successes, and dependency errors; never use "no alerts" as test evidence.
7. **Business impact reconciled**, with duplicate transactions resolved or having an execution plan.
8. **Partners have clear retry guidance**: fresh nonce, fresh timestamp, fresh MAC, keeping the idempotency key for the same intent when supported by the API.

If shared secret exposure is suspected, recovery requires key revocation/rotation per procedure and checking all clients using the same key. The end of a replay spike does not prove the secret is safe; someone holding the secret can generate new valid requests with fresh nonces.

**Do not wipe the nonce store as an incident reset step.** If the store must be reinitialized, have a plan preventing acceptance of earlier requests within the freshness window—for example, maintaining a long enough deny/recovery window, restoring trusted state, or reopening only after safe conditions are proven; choose based on SLA and threat model.

## 18. Communication and timeline preservation

The incident commander needs a timeline using **server time** and substantiated milestones:

```text
03:12Z  Gateway release begins rollout in region B
03:15Z  Alert nonce_replay spikes
03:17Z  Region B nonce store reports failover
03:21Z  Triage identifies 2 auth.success with same nonce reference
03:25Z  Containment applied to sensitive POSTs in region B
03:40Z  Business side effects and transaction IDs verified
04:10Z  Consistency/routing fixed, canary deployed
04:30Z  E2E replay tests PASS across ingress paths
04:45Z  Controlled reopening + monitoring
```

This is an **illustrative timeline**, not real incident data. In internal/partner communications, separate **confirmed facts**, **under investigation**, and **potential risks**. Never claim "key compromised" solely because replays occurred, nor claim "no impact" before audits finish reconciling transactions.

Information to include in incident updates:

- Affected time window and routes, containment status.
- Observed errors and verified impact, without disclosing credentials.
- Safe workarounds for retries/availability, if any.
- Status of duplicate business effect investigation and support guidance.
- Next update time per organizational procedure and responsible owner.

If sensitive data or financial transactions were affected, coordinate with security, legal/compliance, and business owners per applicable notification obligations. This lesson does not replace each organization's legal procedures.

## 19. Postmortem: fix systemic causes, not just alerts

Common root cause categories:

| Root cause | Detected by | Long-term remediation |
| --- | --- | --- |
| Per-instance local nonce cache | Cross-node accepted replays | Shared atomic store/sufficiently strong partition model |
| Redis async replication rolling back markers | Failover timeline and store data | Proven consistency/failover architecture |
| Check-then-set race | Concurrency stress test | Atomic insert-if-absent |
| TTL shorter than timestamp window | Boundary test | TTL/expiry derived from freshness acceptance |
| Client retrying verbatim signed POST | SDK release + replay logs | Re-signed retries, idempotency keys |
| Gateway retrying POST without idempotency | Gateway traces | Method/contract-safe retry policy |
| Timestamp/nonce excluded from MAC | Canonical vectors/tampering tests | Complete versioned signed contract |
| Multiple key versions unintentionally splitting nonce scope | Cross-version replay tests | Replay namespace scoped by verified client/policy |
| Key/nonce store outage leading to bypass | Failure injection tests | Fail closed, dependency alerts, no fallback |
| Missing business side-effect protection | Duplicate ledger events | Unique constraints and idempotent handlers |

The postmortem must record **root cause, trigger, blast radius, duration, verified side effects, controls that worked, controls that failed, and action items with owners**. Follow-up changes should become tests/regressions/alerts rather than merely adding an unexecuted runbook document.

Improvement metrics can include: time to detect and contain, replay block rate, count of verified duplicate effects, nonce store availability, fail-closed error counts, and multi-region test coverage. Do not make alerts quieter by hiding all `NONCE_REPLAY` events without fixing the cause.

## 20. Practice lab: simulating a controlled replay incident

Simulated API:

- `POST /integrations/transfers` requires `TRANSFER_CREATE`; creates a side effect in the test database.
- `GET /integrations/transfers/{id}` requires `TRANSFER_READ`.
- `partner-reporting` (tenant A) has read permission; `partner-fulfillment` (tenant B) has read and create permissions.
- Each client has an active key version in the registry; keys can be rotated in test scenarios.

Steps to perform:

1. **Specify HMAC contract**: canonical method/URI/signed headers/body digest, with `X-Key-Id`, `X-Timestamp`, and `X-Nonce` properly protected.
2. **Create positive control** using test secret, fixed clock, fresh nonce, and client with `TRANSFER_CREATE`.
3. **Resend identical signed request**: assert `401`, audit `NONCE_REPLAY`, and a single business effect.
4. **Simulate two concurrent instances** sharing an atomic store; prove only one nonce claim succeeds.
5. **Test separate local caches** in the test environment to observe both instances accepting; never deploy this broken model to production.
6. **Simulate nonce store timeout**: assert fail closed, appropriate server error, controller not invoked.
7. **Test TTL boundary and clock skew**: confirm nonce marker does not expire while timestamp remains valid.
8. **Test re-signed retry** with same idempotency key per business contract: no second transfer created.
9. **Test key rotation**: nonce scope spans key versions per policy; revoked keys are rejected.
10. **Run E2E via gateway**: proxy retries/path rewrites, signed header forwarding, and direct backend path.
11. **Build incident timeline** from non-secret audits/metrics, defining containment and recovery criteria.
12. **Write mock postmortem**: root cause, impact, action items, regression tests, and metrics to add.

### Self-check questions

**1. Why can replay still happen with a valid HMAC?** Because a signed request can be resent verbatim; HMAC has no memory of whether a message was already processed.

**2. Is a replay spike always a successful attack?** No. Many blocked repeated requests can indicate replay defenses working; look for `auth.success` with duplicate nonces and actual side effects.

**3. Why can `request_id` or `trace_id` not replace a nonce?** They serve correlation, can be client/gateway-chosen, and do not guarantee cryptographic signing or atomic uniqueness checks.

**4. Should Redis nonce keys be deleted so clients stop getting `401`?** No. Deleting nonce markers can allow earlier requests to be re-accepted within the freshness window.

**5. When the nonce store times out, should the request proceed or return an error?** Fail closed and return an appropriate infrastructure error; never treat a timeout as an unused nonce.

**6. Why is check-then-set insufficient?** Because two instances can concurrently observe the nonce absent and both execute side effects; an atomic claim is required.

**7. How should nonce TTL relate to allowed skew?** It must cover the full span in which a request can be accepted, including when the first arrives early and the replay arrives late; setting TTL equal only to `allowedSkew` from claim time can fall short.

**8. When a client retries after a timeout, should it resend the old signed POST verbatim?** If the nonce was already claimed, the replay must be blocked. Clients should generate a fresh timestamp/nonce/MAC and use an idempotency key for the same intent per API contract.

**9. Are two validly signed requests with fresh nonces creating one transaction necessarily nonce replay?** Not necessarily. That can be duplicate business intent; handle it with idempotency/transaction controls.

**10. Upon seeing successful replay, must the key be revoked immediately?** Assess suspected compromise level; replaying old messages alone does not prove secret exposure. Revoke/rotate per security decision and coordinate containment.

## 21. Key takeaway

**A replay incident is an incident of freshness, uniqueness, and business impact—not just a bad HMAC signature.** Triage must separate repeated attempts, rejected requests, accepted requests, and actual side effects. HMAC signatures protect messages; timestamps bound time; **atomic nonce claims** prevent re-acceptance within the contract scope; idempotency protects business logic from legitimate retries with repeated intent.

In response, **fail closed**, preserve controlled evidence, verify nonce scope/TTL/cross-region consistency, inspect proxy/client retries, clocks, key rotation, and access controls. Recover the service only when replay tests through the real security chain pass, no bypass paths exist, and business effects are reconciled. Finally, convert root causes into concrete tests, monitoring, and runbooks rather than weakening defenses to silence alerts.
