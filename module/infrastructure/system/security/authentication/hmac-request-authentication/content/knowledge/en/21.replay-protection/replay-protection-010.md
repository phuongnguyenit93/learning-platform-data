# Replay investigation: analyzing evidence, tracing, and remediating HTTP HMAC incidents

When a system records `NONCE_REPLAY`, you cannot immediately assert an attacker is present. The exact same signal can stem from **an attacker replaying a request**, a client auto-retrying after timeout, gateway duplicate delivery, multiple tiers re-verifying the same nonce, or an inconsistent nonce store. Conversely, **zero replay alerts does not prove the system is safe**: if two gateways both accept the same nonce due to a race or lost store state, there is no rejection left to log.

**Replay investigation** is the process of collecting and correlating evidence across HTTP ingress, HMAC verifiers, credential registries, clocks, nonce stores, API gateways, and business systems to answer: *Which requests were sent/received? What was verified? Where was the nonce claimed? How many times did execution reach business logic? What is the most likely root cause and what residual risk remains?*

This lesson belongs to the **Replay protection** chapter of module `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION`. The module teaches designing HTTP request authentication via **shared secrets**, canonical requests signing method, URI, headers, or body per contract, verifying signatures, preventing replay with timestamps/nonces, managing key rotation, testing proxies/gateways, and separating **authentication** from **authorization**. This lesson focuses **not only on blocking replays**, but on **systematic, evidence-driven replay investigation without guesswork**.

## 1. Learning objectives

After this lesson, you can:

1. Recognize signals of `NONCE_REPLAY`, duplicate business actions, claim conflicts, clock skew, and store outages; distinguish **signals**, **hypotheses**, and **conclusions**.
2. Construct a **cross-system timeline** by request ID, nonce fingerprint, credential, signed timestamp, verification point, and side-effect state.
3. Diagnose root causes: true replays, legitimate retries, proxy retries, duplicate headers, **check-then-put races**, overly short nonce TTLs, failover/eviction, audience misrouting, clock drift, and key rotation.
4. Verify the ordering **MAC → freshness → atomic nonce claim → authenticated principal → authorization → business handler**.
5. Identify which evidence to preserve and how to log **without exposing secrets, full signatures, sensitive raw bodies, or unnecessary nonces**.
6. Write a Java 17 program to **analyze sanitized audit evidence**, group events sharing a nonce, and separate blocked replays from **double-accept** or **double business commit** risks.
7. Propose containment, remediation, regression tests, and post-fix monitoring.
8. Distinguish **request authentication**, **replay protection**, and **business idempotency** when writing incident reports.

## 2. Precisely defining the investigation problem

In HMAC request authentication, a signed request typically contains:

```http
POST /v1/orders?channel=partner HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Key-Id: partner-a-202611
X-Timestamp: 2026-11-28T02:00:00Z
X-Nonce: Zq8DxKtUokcwPGNj3d_yvQ
X-Signature: v1=<BASE64_HMAC_SHA256_FULL_TAG>

{"sku":"BK-42","quantity":2}
```

The signature is computed over **canonical request bytes** per contract. If an attacker captures a verbatim request copy, they can re-send it **without knowing the shared secret**. Because the signed bytes are unchanged, the HMAC remains valid.

Protection mechanisms typically require:

- **Signed timestamp** within a time window, e.g., ±300 seconds relative to the server clock.
- **Signed nonce** must be fresh within `(audience, keyId)` or a defined principal scope.
- **Atomic nonce claim** occurs in a shared store after MAC/freshness and before side effects.
- **Audience/method/raw URI/body digest** are signed to stop action tampering or cross-environment replay.
- **ACTIVE credential** and key policy must be verified; a revoked key must never be accepted just because its MAC once matched.

During investigation, distinguish these observed states:

| Observed state | What does it mean? | What has it not proven? |
| --- | --- | --- |
| Signature Base64 parses cleanly | Header matches wire encoding. | **Does not prove** HMAC is valid. |
| `MAC_VALID` | **Signed** components match the selected secret. | Does not prove freshness, unused nonce, or permissions. |
| `TIMESTAMP_FRESH` | Signed timestamp falls within the window. | Does not prove the request was never used before. |
| `NONCE_ALREADY_EXISTS` | Store reports the nonce key was previously claimed. | **Does not prove an attacker**; client/proxy retries emit the same signal. |
| `NONCE_CLAIMED` | One verifier was permitted to proceed after successful claim. | Does not prove business logic committed. |
| `BUSINESS_COMMITTED` | A side effect was persisted at the business layer. | Cannot infer every commit came from replaying the same nonce. |
| `CLAIM_OUTCOME_UNKNOWN` | Uncertain whether the store operation succeeded before timeout. | Must never treat the request as safe to continue processing. |

**Investigation rule:** from a single `401 replay` log line, never conclude "damage occurred" or "attacker X did it." You need an **independent chain of evidence** spanning request ingress, nonce claims, and business state.

## 3. Incident patterns commonly confused with replay

| Symptom | Possible bug/attack | Distinguishing clue to look for |
| --- | --- | --- |
| Same `nonce`, `keyId`, and canonical digest received twice | Verbatim replay; client/proxy retry; queue redelivery. | Request IDs, source paths, transport logs, claim outcomes, retry settings. |
| Two requests with different nonces yet same order intent | Legitimate retry at authn layer, missing **idempotency**. | `Idempotency-Key`, business intent ID, transaction/unique constraints. |
| Two verifiers both report claim success for the same nonce | Race, split store, failover key loss, inconsistent namespace, or faulty audit. | Storage commands/results, instance/region, retention, exact replay namespace. |
| Nonce reported duplicate yet initial attempt missing | Missing logs, initial attempt outside retention, client RNG bug, hit different gateway. | Log coverage, time spans, key-space scope, data completeness. |
| `MAC_INVALID` followed by `MAC_VALID` with same nonce | Forged request trying to occupy nonce; proxy mutation; SDK bug. | Verify bad MAC **never claims nonces**. |
| Sharp spike in `EXPIRED`/`TOO_EARLY` | NTP/clock skew, millisecond timestamps, queue delay, timezones. | Signed timestamp vs. **verifier clock**. |
| `REPLAY` at backend right after gateway verified successfully | Both gateway and backend may be **claiming the same nonce twice**. | Ownership of nonce claim step and inter-tier trust contract. |
| Old request accepted after Redis restart | Lost nonce state, eviction, too-short TTL, or partition. | Failover logs, key expiry, persistence/replication policies. |
| MAC fails only in one region/route | Proxy rewrote method/URI/query/header/body, or mismatched key registry/version. | Canonical byte test vectors at each trust point. |
| Many signatures with same key and target across regions | Normal traffic or cross-region replay. | Audience, principal, credential deployment, nonce namespace, business traces. |

### "Replay detected" does not mean "replay succeeded"

If the nonce store returns `EXISTS` and the gateway **rejects before the business handler**, that was a **blocked** replay/duplicate event. If the backend also executed a side effect a second time, verify **which request caused that side effect**, whether it truly carried the same nonce or was a **new authenticated request with a different nonce**.

A replay alert may indicate **the defense working properly**. Conversely, a duplicate order does not automatically prove the nonce store failed: the client may have sent **two attempts with distinct nonces**.

## 4. Investigation preflight: scoping and preserving evidence

Upon receiving an alert or report of "replayed requests," bound the scope before hunting culprits:

1. **Service/audience:** production or staging? `orders-api-prod` or another audience? Are secrets/registries shared?
2. **Credential:** which key ID, which verified client/principal, ACTIVE/REVOKED state at each point in time?
3. **Action:** method, raw target, executed route, side-effect type, affected tenant/resource.
4. **Time span:** server receive time, signed timestamp, clock skew, and log/store retention.
5. **Verification point:** edge, gateway, sidecar, backend? Are multiple layers claiming nonces redundantly?
6. **Blast radius:** single request, one client SDK version, one region, or multiple gateways post-deploy?
7. **Business state:** did side effects commit? Can reconciliation establish actual impact?
8. **Evidence integrity:** which log sources exist, are request/trace IDs intact or sampled out? Are node clocks synchronized?

### Preserving proper evidence

Retain forensic/audit data per organizational policy: ingress events, verifier decisions, store claim outcomes, config/deployment versions, historical key registry state, gateway changes, DB transactions/audits, and clock-health metrics. Record **source, collection time, completeness, and access permissions**, ensuring proper retention.

**Never paste shared secrets, full production signatures, PII-containing raw bodies, or Authorization headers into shared tickets/chats** for debugging convenience. Use redacted data, audit-keyed fingerprints, and dummy test vectors. When raw request samples must be captured for security investigations, follow approved evidence-handling workflows with encryption, restricted access, and retention limits.

## 5. Know the HMAC contract before analyzing logs

Never judge `MAC_VALID` by how *you think* a request should be signed. Establish the **exact contract active** at the time of the incident.

This lesson uses illustrative contract `HMAC-SHA256-V1`:

| Component | Rule |
| --- | --- |
| Algorithm | `HmacSHA256`, full 32-byte tag. |
| Signature wire | `X-Signature: v1=<Padded standard Base64>`, 44 Base64 chars / 47 total with prefix. |
| Audience | `orders-api-prod`, fixed line in signing string. |
| Method | Exact `POST` (test endpoint). |
| Raw request target | Exact `/v1/orders?channel=partner`. |
| Signed headers | `Content-Type`, `X-Key-Id`, `X-Timestamp`, `X-Nonce`; lowercase names, fixed order. |
| Content-Type | `application/json`, single field value. |
| Content-Encoding | **Must not be present** in V1. |
| Body digest | SHA-256 over **raw HTTP content bytes** (post-framing, pre-JSON parsing), lowercase hex. |
| Timestamp | UTC `YYYY-MM-DDTHH:mm:ssZ`, `±300s` window against verifier clock. |
| Nonce | 16 random bytes, unpadded Base64URL (22 chars), signed. |
| Canonical encoding | UTF-8, LF (`\n`) delimited, no trailing LF. |

Canonical request:

```text
HMAC-SHA256-V1
orders-api-prod
POST
/v1/orders?channel=partner
content-type:application/json
x-key-id:partner-a-202611
x-timestamp:2026-11-28T02:00:00Z
x-nonce:Zq8DxKtUokcwPGNj3d_yvQ
sha256:<LOWERCASE_HEX_SHA256_RAW_BODY>
```

`<...>` is only a placeholder; neither a real digest nor a real MAC. Client and server compute:

\[
\begin{aligned}
d &= \operatorname{SHA256}(\mathrm{rawBodyBytes}),\\
C &= \operatorname{UTF8}(\mathrm{canonicalRequest\ containing\ hex}(d)),\\
T &= \operatorname{HMAC}_{\mathrm{SHA256}}(K,C),\\
S &= \texttt{v1=} \Vert \operatorname{Base64}_{\mathrm{standard,padded}}(T).
\end{aligned}
\]

**To debug mismatches:** compare field order, **canonical bytes**, signed timestamp/nonce, and **body hash** using **test data**, without directly logging real canonical payloads. "Lookalike" JSON, "semantically equivalent" URIs, or right-length Base64 signatures **do not prove** identical signing bytes.

### Canonicalization and replay are separate layers

Altering a single raw body byte while keeping the signature usually yields a **MAC mismatch**, not a successful replay. When all signed data matches and is re-sent, the MAC passes; replay controls must **reject using nonce/timestamp**, not by tweaking JSON canonicalization.

## 6. Designing audit events sufficient to build a timeline

A `NONCE_REPLAY` entry containing only a timestamp and the word "duplicate" is insufficient. Record **stably formatted events** at decision points with policy-approved values.

| Suggested field | Dummy example | Investigation purpose |
| --- | --- | --- |
| `request_id` | `req-A1` | Distinguishes each HTTP ingress receipt. |
| `trace_id` | `trace-41` | Links gateway → backend → database/queue. |
| `received_at_utc` | `2026-11-28T02:00:10Z` | Verifier timeline, clock comparison. |
| `gateway_id` / `region` | `gw-sg-01` | Exposes node/region divergence. |
| `audience` / `scheme_version` | `orders-api-prod` / `HMAC-SHA256-V1` | Separates environments and protocols. |
| `credential_alias` | `partner-a (pseudonym)` | Groups events by **verified** credential or filtered lookup label. |
| `signed_timestamp` or `clock_delta_seconds` | `2026-11-28T02:00:00Z` / `+10` | Checks freshness; data still needs retention rules. |
| `nonce_fingerprint` | `hmac(auditKey, namespace+nonce)[:16]` | Correlates same-nonce requests without logging raw nonces. |
| `canonical_fingerprint` | `hmac(auditKey, canonicalBytes)[:16]` | Spots identical signed payloads across sends. |
| `mac_status` | `VALID` / `INVALID` | Separates signing failures from replays. |
| `freshness_status` | `FRESH` / `EXPIRED` | Verifies pre-claim timestamp checks. |
| `nonce_claim_status` | `INSERTED` / `EXISTS` / `ERROR` / `NOT_ATTEMPTED` | Replay-protection decision point. |
| `auth_result` | `AUTHENTICATED` / `REJECTED` / `UNAVAILABLE` | Invariant: no principal issued on failure. |
| `business_intent_id` (if any) | `intent-742` | Distinguishes business retries from same-nonce replays. |
| `business_effect` | `COMMITTED` / `NOT_STARTED` / `UNKNOWN` | Establishes actual impact rather than guessing from HTTP status. |
| `config_version` / `store_cluster` | `auth-v1.8` / `redis-a` | Ties failures to rollouts, shards, failovers. |

**Investigative fingerprints are not authentication signatures.** You can compute `HMAC-SHA256` with a **separate audit key** and retain a long enough prefix (e.g., 128 bits) to correlate events per policy. Never use client shared secrets to generate log fingerprints, never distribute the audit key widely, and never accept requests based on fingerprints.

In particular, never log raw nonces, MACs, digests of sensitive data, or raw bodies by default. Unkeyed hashes of low-entropy fields (e.g., order numbers) can still leak via guessing; a **separate keyed audit HMAC** is safer for authorized correlation. If rotating audit keys, plan versioning/bridging across investigation windows.

### Never attribute an attacker from IP or User-Agent alone

NAT, proxies, CDNs, egress gateways, and retry middleware can make one client appear across many IPs; conversely, many users share one IP. IP/ASN, User-Agent, mTLS client identity, and network location are **supporting signals**, not standalone proof of which actor replayed a request. Investigations must reconcile **authentication, store, and execution evidence** before assessing origin.

## 7. Building a timeline: an example with blocked replays

Suppose policy allows signed timestamps within `±300` seconds for a request signed at `T=02:00:00Z`. All events below are **synthetic**:

| UTC received | Request ID | Gateway | Nonce FP | Canonical FP | MAC / Freshness | Claim | Business |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `02:00:10Z` | `req-101` | `gw-a` | `N-77` | `C-18` | VALID / FRESH | **INSERTED** | **COMMITTED** one order. |
| `02:00:11Z` | `req-102` | `gw-b` | `N-77` | `C-18` | VALID / FRESH | **EXISTS** | **NOT_STARTED**. |
| `02:00:12Z` | `req-103` | `gw-a` | `N-77` | `C-18` | VALID / FRESH | **EXISTS** | **NOT_STARTED**. |
| `02:00:20Z` | `req-104` | `gw-a` | `N-88` | `C-27` | VALID / FRESH | **INSERTED** | Requires idempotency check. |
| `02:05:01Z` | `req-105` | `gw-b` | `N-77` | `C-18` | VALID / **EXPIRED** | NOT_ATTEMPTED | NOT_STARTED. |

Within the scope of **available logs**, we can conclude:

- `req-102` and `req-103` are two **duplicate receipts with identical nonce and canonical fingerprint**, blocked by the store.
- The table **does not prove** `req-102`/`req-103` came from an attacker; they could stem from retries/queues or malicious replay.
- `req-104` carries a fresh nonce, so it is **not a same-nonce replay**, though it may still be a **duplicate business intent** if its business intent matches `req-101`.
- `req-105` failed freshness before claiming. Never require a nonce store to keep keys forever past when requests can no longer be accepted.

**Log ordering is bounded evidence:** if `gw-a`'s clock drifts 2 seconds from `gw-b`, sorting strictly by `received_at_utc` can invert order. Claim stores/DBs may also use independent timestamps; account for clock skew and prioritize event IDs/transaction sequences when determining which request actually won the claim.

## 8. Step-by-step investigation workflow

```mermaid
flowchart TD
    A["Alert: replay / duplicate action / anomalous nonce"] --> B["Scope incident + preserve logs/evidence"]
    B --> C["Extract request IDs, credential/audience, nonce/canonical fingerprints"]
    C --> D{"Did verifier evaluate MAC as valid?"}
    D -->|No / unknown| E["Investigate format/key/canonicalization; do not call confirmed replay"]
    D -->|Yes| F{"Timestamp fresh against real clock?"}
    F -->|No| G["Check expired/clock skew/queue delay"]
    F -->|Yes| H{"Nonce claim outcome?"}
    H -->|EXISTS| I["Replay/duplicate blocked; trace client/proxy/attacker source"]
    H -->|INSERTED| J["Check if multiple INSERTED exist for same replay key"]
    H -->|ERROR/UNKNOWN| K["Fail closed; investigate store outage/failover"]
    J --> L{"Duplicate business commits?"}
    I --> L
    K --> L
    L --> M["Assess impact + containment + RCA + regression tests"]
```

### Step 1 — Verify whether the alert reflects an actual received request

Check whether the alert came from the verifier itself or a dashboard estimating from HTTP `401` responses. APIs may use `401` for **invalid signatures, expired timestamps, unknown credentials, or nonce replays**. A spike in `401`s **is not enough to conclude replay**.

Pull request IDs, trace IDs, internal reason codes, and event emitters. Check if the logging pipeline **delivered duplicate log events** on retry (at-least-once delivery); two identical audit rows with the same event ID do not imply two HTTP attempts.

### Step 2 — Verify credentials and the canonical contract

Look up policy/version and credential state **at the time of the incident**, not just current state. During key rotation, the same client can send with two ACTIVE key IDs. If a key was revoked, authentication must reject before issuing a principal.

For MAC mismatches, check method, raw target/query, header names/values, content coding, UTF-8, raw body digest, and audience using **non-sensitive test vectors**. Never "try multiple keys or URIs until one matches" in production verifiers to test hypotheses.

### Step 3 — Compare signed timestamp against actual clock at receipt point

Compute `clock_delta = receivedAt - signedTimestamp` at the endpoint's exact precision and policy. If timestamps are UTC `Z`, never assume dashboard local time is UTC. Inspect NTP/chrony, drift, leap corrections, queue delays, and where the HTTP filter reads `now`.

Distinguish `MAC_VALID + EXPIRED` from `MAC_INVALID`: having a proxy edit timestamps to "help freshen requests" merely breaks the MAC. Once a request expires, the client must create a new attempt with a fresh nonce and re-sign.

### Step 4 — Inspect nonce claim outcomes, not just current `GET key`

A current `GET` returning nil has multiple explanations: key was never claimed, key **expired right on schedule**, was evicted, lost in failover, or you queried the wrong shard/namespace. History cannot be inferred solely from present state.

Cross-check **atomic claim responses at receipt time**, cluster/namespace configs, recorded expiry/TTL, store events, snapshot/failover logs, and version policies. For Redis, verify whether clients/gateways actually ran `SET NX PX` on **the same key**. For DBs, inspect unique constraints and transaction commits.

### Step 5 — Reconstruct the backend effect chain

Inspect authorization, business request IDs, `Idempotency-Key` if present, DB transaction IDs, order/payment IDs, and events/outboxes. Never rely solely on HTTP status codes: a gateway may return a timeout while the backend committed, or a client may receive a `201` twice across connection retries.

Confirm **how many side effects occurred**, and whether they belong to the same intent or same replay key. If two commits occurred, prioritize business impact control/reconciliation via authorized procedures.

### Step 6 — Classify by evidence confidence

A rigorous report should distinguish confidence tiers:

- **Observed duplicate attempt blocked:** matching nonce fingerprint, valid MAC, second claim `EXISTS`, zero second side effect within logged scope.
- **Suspected third-party replay:** differing access sources **and** duplicate request evidence, yet attribution remains uncertain.
- **Suspected replay-control bypass:** multiple `INSERTED` outcomes for the same replay key within the same window, or two commits following accepted states; inspect loss/races/namespaces.
- **Retry/idempotency issue:** distinct nonces, distinct signatures, same business intent, producing duplicate side effects.
- **Inconclusive:** missing logs, unmeasured clock skew, unknown store outcomes, or absent historical registry/policy state.

**Never escalate to "confirmed attack" solely from a `NONCE_REPLAY` code.**

## 9. Root-cause diagnosis matrix

| Key evidence | Primary hypothesis | What to rule out |
| --- | --- | --- |
| Valid MAC, same nonce/keyId/canonical FP, first INSERTED, second EXISTS | Duplicate attempt was blocked. | Client retry, proxy retry, attacker replay, duplicate logs. |
| Two INSERTED for **same replay key** on two gateways | Unshared store, broken atomicity/retention. | Duplicate audit event? Different audience/key namespace? |
| Two INSERTED separated by Redis restart/failover | Lost nonce state or too-short TTL. | Did policy clock legitimately expire right on time? |
| Different nonce keys yet same body + business intent | Idempotency/retry issue, not same-nonce replay. | Did user genuinely intend two separate transactions? |
| Nonce EXISTS at backend right after edge success | Two tiers redundantly claiming the same nonce once. | Is the backend legitimately verifying a different credential/audience? |
| `NONCE_REPLAY` concentrated in one SDK version | Buggy retry logic or broken nonce generator. | Concurrent external abuse? Cloned CSPRNG seed/state? |
| Sharp `EXPIRED` rise in one region only | Clock drift or queue delay. | Valid client timestamp format? NTP/clock health? |
| `INVALID_SIGNATURE` spike after gateway deploy | Rewritten raw target/body/signed headers or key registry mismatch. | Did client SDK just change serializer? |
| Key ID changed during rotation, same client sends | Replay namespace split by key ID or credential mismatch. | Same business intent across two credentials? |
| Nonce store logs show no claim yet business committed | Verifier bypass, missing audit, or legacy path. | Sampled logs? Side effect from a different request? |

**Key point:** a *claim conflict* often shows the store blocking replays correctly; a *double claim success* on the same key is a severe bug. Still, confirm both successes genuinely targeted the **same namespace/key** from two distinct HTTP attempts rather than duplicate log events.

## 10. Investigating races and store consistency

A race-prone design:

```java
// UNSAFE across threads / gateways:
if (!nonceStore.contains(nonceKey)) {
    nonceStore.put(nonceKey, expiresAt);
    processBusinessRequest();
}
```

Two gateways can both read "absent" and both write/proceed. Logs on a single node alone cannot prove cluster-wide uniqueness.

### Traces to look for

- Two `nonce_claim_status=INSERTED` records sharing a **replay key fingerprint** yet different `request_id`s.
- Two gateways pointing at **different Redis endpoints, database primaries, namespace prefixes, or tenant scopes**.
- Claims implemented via `GET` then `SET`/`INSERT` rather than an atomic command.
- Store keys evicted or cleaned up before expiry.
- Timeouts occurring after the claim write committed yet before the caller received the response.
- An instance falling back to local memory during distributed store outages.
- Stale read-replica queries used to decide before inserting.

### Atomic claim structure

Descriptive Redis command:

```text
SET replay:v1:orders-api-prod:<keyId>:<nonce> used NX PX <ttlMs>
```

`NX` writes only when absent; `PX` attaches TTL. **An atomic command is necessary**, yet insufficient to guarantee replay protection across failures: eviction, persistence, failover, replication, partitions, and routing still matter. With a database, an atomic **unique constraint**/insert on `(audience,keyId,nonce)` may fit if stronger durability is needed.

**Investigating timeouts:** if a store call returns an error or it is unknown whether the write finished, the request must **fail closed** with zero side effects. Never treat timeouts as "nonce absent" to proceed, and never blindly retry the claim and run business logic without confirming the initial state.

## 11. Nonce TTL and checking time gaps

The illustrative contract accepts timestamp `T` when:

\[
\mathrm{now}-P \le T \le \mathrm{now}+F,
\]

where `P = 300s` for past and `F = 300s` for future, both bounds **inclusive**.

A timestamp `T` can be accepted earliest at `T-F` and latest at `T+P`. If the server claims the nonce at earliest arrival, it must retain the nonce until at least:

\[
\mathrm{nonceExpiresAt}=T+P+\mathrm{safetyMargin}.
\]

### Example of checking wrong TTL

```text
Signed timestamp T:               2026-11-28T02:05:30Z
Earliest server receive:          2026-11-28T02:00:30Z  (T - 300s)
Latest server acceptance:         2026-11-28T02:10:30Z  (T + 300s)
Store sets 300s TTL from receipt: key vanishes at 02:05:30Z
Risk window:                      02:05:30Z → 02:10:30Z
Correct TTL must hold until:      past 02:10:30Z + margin
```

From earliest receipt to latest acceptance spans **600 seconds** under a ±300s policy. Hence when investigating **an old request accepted again**, carefully audit TTL calculation: `300s from now` differs completely from `signedTimestamp + allowedPast + margin`.

If the store uses relative TTLs, compute `ttl = expiresAt - serverNow`, round safely, guard against overflow, and guard against TTL=0 while a boundary timestamp remains fresh. Understand the store's own expiration rules and clock rather than assuming alignment with app clocks.

### An entry expiring after the request is no longer valid

The store lacking a nonce hours later **does not by itself prove a bug**. Once a request is `EXPIRED`, the verifier must reject **before attempting to claim the nonce**, so old entries can be cleaned up normally. Investigations need historical timelines to distinguish **valid cleanup** from **premature deletion**.

## 12. Reconciling retries, idempotency, and business side effects

This area causes the most false conclusions.

| Event | Nonce | Signature | Business intent | Replay-control outcome |
| --- | --- | --- | --- | --- |
| Client sends first request | `N1` | `S1` | `Order-742` | Claimed if fresh. |
| Gateway re-sends **verbatim request** | **`N1`** | **`S1`** | `Order-742` | **REPLAY** if first was claimed. |
| Client deliberately retries per contract | **`N2`** | **`S2`** | **`Order-742`** | Can authenticate, since nonce is fresh. |
| Client places a second order | `N3` | `S3` | `Order-743` | Can authenticate and process. |
| Attacker alters body while keeping old tag | `N1` | `S1` | Any | **MAC mismatch**, not an accepted replay. |

**Dangerous assumption:** "Two `201 Created` responses mean replay protection failed." In reality, if two requests had different nonces, both properly passed authentication. Inspect **idempotency keys, unique business constraints, DB transactions, outboxes, and retry logic**, not just the nonce store.

### Should `Idempotency-Key` be signed?

If an idempotency key affects whether the backend executes side effects, it should be **bound into the canonical request under a clear versioned protocol/endpoint contract**. Never tack a header onto old V1 and expect old signatures to match. An extended contract can require a signed singleton `X-Idempotency-Key`, deduplicating server-side by authenticated principal, method, raw URI, and body fingerprint.

### When business returns 403/422 after nonce claim

The nonce was consumed at the authentication gate. Never "refund" a nonce because authorization denied or JSON validation failed; deleting the entry to retry the old signature opens replays/races. The client must send a new attempt with fresh timestamp/nonce/signature, while idempotency manages business intent if needed.

## 13. Java 17: analyzing audit evidence without logging sensitive data

The example below is **self-contained on Java 17**; it touches no real APIs, Redis, or production secrets. Its goal is to **analyze events already emitted by verifiers**, rather than re-implementing the entire HMAC verifier.

Synthetic events carry:

- `requestId` and verifier receipt time;
- `gatewayId` and redacted `credentialAlias`;
- **`nonceFp`**: stable fingerprint of the replay key using a **separate audit key**;
- **`canonicalFp`**: stable fingerprint of signed canonical bytes;
- MAC, freshness, nonce claim, and side-effect statuses;
- synthetic **business intent** to catch another class of bug: retries creating duplicate business effects.

`ReplayInvestigationDemo` groups by **credential + nonce fingerprint**, alerting if one nonce sees multiple `INSERTED` or `COMMITTED` events; it also groups by business intent to spot two commits across **different nonces**. Outputs serve as **investigative leads**, not proof of an attack actor.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Base64;
import java.util.Comparator;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import java.util.HexFormat;

public final class ReplayInvestigationDemo {
    private ReplayInvestigationDemo() {}

    public enum MacStatus { VALID, INVALID, NOT_CHECKED }
    public enum Freshness { FRESH, EXPIRED, TOO_EARLY, UNKNOWN }
    public enum Claim { INSERTED, EXISTS, ERROR, NOT_ATTEMPTED }
    public enum Effect { COMMITTED, NOT_STARTED, UNKNOWN }

    /**
     * Synthetic audit event. Fields have already been filtered by
     * trusted ingress / verifier instrumentation.
     */
    public record Evidence(
            String requestId,
            Instant receivedAt,
            String gatewayId,
            String credentialAlias,
            String nonceFp,
            String canonicalFp,
            String businessIntent,
            MacStatus mac,
            Freshness freshness,
            Claim claim,
            Effect effect) {}

    /**
     * Keyed correlation tag; auditKey is NOT a client HMAC credential.
     * Truncation to 16 bytes is ONLY for telemetry fingerprinting,
     * never for accepting or authenticating a request.
     */
    public static String auditFingerprint(byte[] auditKey, byte[] data)
            throws GeneralSecurityException {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(auditKey, "HmacSHA256"));
        byte[] tag = mac.doFinal(data);
        return HexFormat.of().formatHex(Arrays.copyOf(tag, 16));
    }

    public static String nonceFingerprint(
            byte[] auditKey, String audience, String keyId, String nonce)
            throws GeneralSecurityException {
        // Data is synthetic; use canonical, length-delimited
        // serialization for general-purpose production namespaces.
        String namespace = audience + "\n" + keyId + "\n" + nonce;
        return auditFingerprint(
                auditKey, namespace.getBytes(StandardCharsets.UTF_8));
    }

    private static String label(String key, List<Evidence> events) {
        // Never log raw nonce / secret / full wire signature.
        return "key=" + key + ", events=" + events.size();
    }

    public static void investigate(List<Evidence> audit) {
        Map<String, List<Evidence>> byNonce = new HashMap<>();
        Map<String, List<Evidence>> byIntent = new HashMap<>();

        for (Evidence e : audit) {
            if (e.nonceFp() != null) {
                String key = e.credentialAlias() + "/" + e.nonceFp();
                byNonce.computeIfAbsent(key, ignored -> new ArrayList<>())
                        .add(e);
            }
            if (e.businessIntent() != null) {
                String key = e.credentialAlias() + "/" + e.businessIntent();
                byIntent.computeIfAbsent(key, ignored -> new ArrayList<>())
                        .add(e);
            }
        }

        System.out.println("=== Nonce investigation ===");
        for (var entry : byNonce.entrySet()) {
            List<Evidence> events = entry.getValue();
            events.sort(Comparator.comparing(Evidence::receivedAt)
                    .thenComparing(Evidence::requestId));
            long inserted = events.stream()
                    .filter(e -> e.claim() == Claim.INSERTED).count();
            long exists = events.stream()
                    .filter(e -> e.claim() == Claim.EXISTS).count();
            long committed = events.stream()
                    .filter(e -> e.effect() == Effect.COMMITTED).count();
            long claimErrors = events.stream()
                    .filter(e -> e.claim() == Claim.ERROR).count();

            if (inserted > 1) {
                System.out.println("CRITICAL investigation: "
                        + label(entry.getKey(), events)
                        + ", claim INSERTED multiple times");
                System.out.println(
                        "  Check store namespace, atomicity, TTL, failover, "
                        + "gateway ownership and audit duplication.");
            } else if (inserted == 1 && exists >= 1) {
                System.out.println("Duplicate attempt(s) blocked: "
                        + label(entry.getKey(), events));
                System.out.println(
                        "  Determine client/proxy retry versus malicious replay "
                        + "using other independent evidence.");
            } else if (exists >= 1) {
                System.out.println("Prior claim not visible in this slice: "
                        + label(entry.getKey(), events));
                System.out.println(
                        "  Check log retention and cross-region tracing.");
            }

            if (committed > 1) {
                System.out.println("CRITICAL business investigation: "
                        + label(entry.getKey(), events)
                        + ", multiple COMMITTED effects on same nonce.");
            }
            if (claimErrors > 0) {
                System.out.println("Store error/unknown outcome: "
                        + label(entry.getKey(), events)
                        + "; verify fail-closed behavior.");
            }
        }

        System.out.println("=== Business intent investigation ===");
        for (var entry : byIntent.entrySet()) {
            List<Evidence> events = entry.getValue();
            long commits = events.stream()
                    .filter(e -> e.effect() == Effect.COMMITTED).count();
            long distinctNonces = events.stream()
                    .filter(e -> e.effect() == Effect.COMMITTED)
                    .map(Evidence::nonceFp).distinct().count();
            if (commits > 1 && distinctNonces > 1) {
                System.out.println("Potential idempotency failure: intent="
                        + entry.getKey() + ", commits=" + commits
                        + ", distinct nonces=" + distinctNonces);
                System.out.println(
                        "  Authentication replay store may be correct; "
                        + "check deduplication and transaction IDs.");
            }
        }
    }

    public static void main(String[] args) throws Exception {
        // Audit key is synthetic and distinct from client shared secrets.
        byte[] auditKey = new byte[32];
        Arrays.fill(auditKey, (byte) 0x61);

        String scope = "orders-api-prod";
        String key = "partner-a-202611";
        String nonce1 = Base64.getUrlEncoder().withoutPadding()
                .encodeToString(new byte[16]); // Synthetic fixture ONLY.
        String nonce2 = Base64.getUrlEncoder().withoutPadding()
                .encodeToString(new byte[] {
                    1, 2, 3, 4, 5, 6, 7, 8,
                    9, 10, 11, 12, 13, 14, 15, 16
                });
        String nonce3 = Base64.getUrlEncoder().withoutPadding()
                .encodeToString(new byte[] {
                    16, 15, 14, 13, 12, 11, 10, 9,
                    8, 7, 6, 5, 4, 3, 2, 1
                });

        String n1 = nonceFingerprint(auditKey, scope, key, nonce1);
        String n2 = nonceFingerprint(auditKey, scope, key, nonce2);
        String n3 = nonceFingerprint(auditKey, scope, key, nonce3);

        String canonical1 = auditFingerprint(auditKey,
                "signed-canonical-fixture-1".getBytes(StandardCharsets.UTF_8));
        String canonical2 = auditFingerprint(auditKey,
                "signed-canonical-fixture-2".getBytes(StandardCharsets.UTF_8));
        String canonical3 = auditFingerprint(auditKey,
                "signed-canonical-fixture-3".getBytes(StandardCharsets.UTF_8));

        List<Evidence> events = new ArrayList<>();
        events.add(new Evidence(
                "req-101", Instant.parse("2026-11-28T02:00:10Z"),
                "gw-a", "partner-a", n1, canonical1, "order-742",
                MacStatus.VALID, Freshness.FRESH, Claim.INSERTED,
                Effect.COMMITTED));
        // Same nonce, same canonical request, different gateway.
        events.add(new Evidence(
                "req-102", Instant.parse("2026-11-28T02:00:11Z"),
                "gw-b", "partner-a", n1, canonical1, "order-742",
                MacStatus.VALID, Freshness.FRESH, Claim.EXISTS,
                Effect.NOT_STARTED));
        // Fresh nonce/signature, same business intent:
        // this can cause a second order without idempotency.
        events.add(new Evidence(
                "req-103", Instant.parse("2026-11-28T02:00:20Z"),
                "gw-a", "partner-a", n2, canonical2, "order-742",
                MacStatus.VALID, Freshness.FRESH, Claim.INSERTED,
                Effect.COMMITTED));
        // Synthetic double-accept finding, not an actual attack.
        events.add(new Evidence(
                "req-104", Instant.parse("2026-11-28T02:01:00Z"),
                "gw-a", "partner-a", n3, canonical3, "order-743",
                MacStatus.VALID, Freshness.FRESH, Claim.INSERTED,
                Effect.COMMITTED));
        events.add(new Evidence(
                "req-105", Instant.parse("2026-11-28T02:01:01Z"),
                "gw-b", "partner-a", n3, canonical3, "order-743",
                MacStatus.VALID, Freshness.FRESH, Claim.INSERTED,
                Effect.COMMITTED));
        investigate(events);

        // Sanity checks on the synthetic input itself.
        if (events.size() != 5
                || n1.equals(n2) || n2.equals(n3)
                || canonical1.equals(canonical2)
                || canonical1.equals(canonical3)
                || canonical2.equals(canonical3)) {
            throw new AssertionError("Invalid replay test fixture");
        }
    }
}
```

### How to read the output

Running `main` on JDK 17 prints **investigative findings**, for example:

```text
=== Nonce investigation ===
Duplicate attempt(s) blocked: key=partner-a/<fingerprint>, events=2
CRITICAL investigation: key=partner-a/<fingerprint>, events=2, claim INSERTED multiple times
CRITICAL business investigation: key=partner-a/<fingerprint>, events=2, multiple COMMITTED effects on same nonce
=== Business intent investigation ===
Potential idempotency failure: intent=partner-a/order-742, commits=2, distinct nonces=2
```

Group ordering can vary because `HashMap` does not guarantee iteration order; `<fingerprint>` is a placeholder for the 32-character hex string computed by the program.

**Crucial interpretation warnings:**

- Two `INSERTED` events in logs **do not constitute absolute proof** that the store accepted twice: they could be duplicate log events, wrong key mapping, or an audit bug. Cross-check storage commands and transaction IDs.
- A business intent having two `COMMITTED` rows does not by itself prove **two real side effects** if the event pipeline duplicated logs. Verify DB ledgers, order IDs, and transactions.
- `auditFingerprint` creates only a **safer correlation tag** for permitted telemetry, **never** for request verification. Client MACs must still be computed from credential secrets and canonical request bytes under a dedicated contract.
- `nonce1` is a zero-byte string created **for the fixture only**; production client nonces must come from a CSPRNG, never hardcoded.
- Events are synthetic, not real system evidence; the code does not touch Redis/DB, verify production MACs, or measure clock skew.
- Audit instrumentation must be **protected from client spoofing**, emitted post-ingress parsing from a clear source of truth. A client-declared header like `X-Replay-Status` is not trustworthy evidence.

## 14. Adding instrumentation to a Java verifier

Audit analysis is only as good as events emitted at the exact **decision boundaries**. The pseudocode snippet below shows where to emit events; this is not a standalone Java class:

```java
// requestView: HTTP adapter already validated framing/duplicate headers.
// credential: registry returned exact ACTIVE credential; keyId does not
// become principal until HMAC/freshness/nonce all succeed.
VerifiedMac mac = verifier.verifyMac(requestView, credential);

if (!mac.isValid()) {
    audit.emitSecurityEvent(
            requestId, "MAC_INVALID", "CLAIM_NOT_ATTEMPTED");
    return authenticationRejected();
}

Instant now = clock.instant();
Freshness freshness = policy.checkSignedTimestamp(
        requestView.signedTimestamp(), now);
if (!freshness.isAcceptable()) {
    audit.emitSecurityEvent(
            requestId, "TIMESTAMP_REJECTED", "CLAIM_NOT_ATTEMPTED");
    return authenticationRejected();
}

String replayKey = replayNamespace.keyFor(
        policy.audience(), credential.id(), requestView.signedNonce());
Instant expiresAt = requestView.signedTimestamp()
        .plus(policy.allowedPast()).plus(policy.margin());

try {
    // MUST be an atomic operation on the SHARED nonce store.
    ClaimResult claim = nonceStore.claimIfAbsent(replayKey, expiresAt);
    audit.emitClaimResult(
            requestId, replayKey, claim, now, expiresAt);
    if (claim == ClaimResult.EXISTS) {
        return authenticationRejected();
    }
    if (claim != ClaimResult.INSERTED) {
        return authenticationUnavailable(); // Fail closed.
    }
} catch (NonceStoreException error) {
    audit.emitStorageFailure(requestId, "CLAIM_OUTCOME_UNKNOWN");
    return authenticationUnavailable();     // Never issue principal.
}

TrustedPrincipal principal = credential.toPrincipal();
return authenticationSucceeded(principal);
```

**Never put raw replayKey/nonce into default audit logs**: `audit.emitClaimResult` in the sample code should be implemented to **fingerprint/pseudonymize** before persisting. `VerifiedMac`, `Freshness`, `ClaimResult`, and the interfaces are illustrative architectural abstractions.

Two moments to keep distinct when tracing:

- **Authentication accepted:** MAC/freshness/nonce claim succeeded, principal created.
- **Business committed:** authorization allowed and transaction/outbox actually wrote the side effect.

If logs show only `201` at the gateway, you can miss backend commits preceding timeouts or worker reprocessing. Correlate via transaction/outbox IDs rather than assuming status codes are the sole truth.

## 15. Investigative queries and hypothesis verification

### 15.1. SQL on a hypothetical audit table

Suppose the organization maintains a normalized `security_request_audit` table under retention policies. Queries are **illustrative** and must match your real schema and database:

```sql
-- Find nonces with multiple INSERTED claims within a UTC window.
SELECT audience, credential_alias, nonce_fingerprint,
       COUNT(*) AS inserted_events,
       COUNT(DISTINCT request_id) AS distinct_requests
FROM security_request_audit
WHERE received_at_utc >= TIMESTAMP '2026-11-28 02:00:00'
  AND received_at_utc <  TIMESTAMP '2026-11-28 03:00:00'
  AND nonce_claim_status = 'INSERTED'
GROUP BY audience, credential_alias, nonce_fingerprint
HAVING COUNT(DISTINCT request_id) > 1;
```

The results are **groups needing verification**, not automatically confirmed double claims. Inspect event IDs, log duplication, and storage transactions.

```sql
-- Build timeline for an authorized nonce fingerprint query.
SELECT request_id, trace_id, received_at_utc, gateway_id,
       mac_status, freshness_status,
       nonce_claim_status, authentication_result,
       business_intent_id, business_effect
FROM security_request_audit
WHERE audience = 'orders-api-prod'
  AND credential_alias = 'partner-a'
  AND nonce_fingerprint = '<AUDIT_NONCE_FINGERPRINT>'
ORDER BY received_at_utc, request_id;
```

`<AUDIT_NONCE_FINGERPRINT>` is a placeholder. Real queries must account for column timezones, node drift, query access controls, and retention.

### 15.2. Redis: checking current TTL never replaces history

In authorized environments, operators can inspect expiration for an **exact known key**:

```text
PTTL replay:v1:orders-api-prod:<keyId>:<nonce>
```

Redis returns remaining milliseconds, or special codes when the key is missing or has no expiry. **However, `PTTL` right now does not tell whether the key ever existed before**. Also, the sample command exposes raw keys/nonces; in production, never paste raw keys into tickets/logs or unprotected channels. Prefer access-controlled operational tooling supporting fingerprint lookups and historical claim audits.

Never "test replaying a production request" by re-sending a side-effecting POST to debug outside an approved test environment and workflow. Use **sandboxes/fixtures** and simulate TTL/clocks when reproducing flaws.

## 16. Containment and remediation when risk is found

When evidence indicates a replay may have caused side effects, prioritize **impact reduction** commensurate with severity and operational authority. Actions may include:

1. **Temporarily block risky execution** on affected endpoints/credentials/regions via rate limits, blocking policies, or feature flags per incident process—avoid taking down the entire system unnecessarily.
2. **Reconcile side effects** in trusted business data sources (ledgers, payments, order DBs), not solely HTTP logs. Identify transactions needing compensation or communication.
3. **Preserve evidence** before altering log configs, rollouts, caches, or nonce stores; record timelines and ownership.
4. **Check for credential compromise**: if evidence shows an attacker signing **new requests** or secret leakage, revoke/rotate keys, update trusted clients, and review scope. Verbatim replays **do not by themselves prove secret theft**.
5. **Fix the real root cause:** atomic claims, shared namespaces, TTL formulas, persistence/eviction, failovers, clock sync, or retry policies. Never resolve by disabling nonce checks.
6. **Add idempotency** for business mutations if duplicate intents can arrive even when every request carries a fresh nonce.
7. **Close bypass paths**: backends accept authenticated principals only from trusted gateways, ignoring client-sent headers; executed routes must match signed requests.
8. **Run regression tests** covering concurrent requests, multi-instance, fault injection, rolling deploys, and post-outage recovery.
9. **Monitor post-rollout**: track `EXISTS/INSERTED/ERROR`, `MAC_INVALID`, `EXPIRED`, retry rates, and committed effects; alert on the invariant *one replay key never has two successful claims*.

**Note:** Never flush the production nonce store as a step to "reset replay errors." Wiping state while signed requests remain fresh **reopens the replay window**. If migrating stores, design a protected rollover preserving retention and failing closed during uncertainty.

## 17. Post-investigation regression tests

| Test case | Evidence/expected result |
| --- | --- |
| Valid HMAC, fresh timestamp, unused nonce | One `INSERTED`, one authentication success before authorization. |
| Verbatim request replayed right after acceptance | MAC still valid, claim `EXISTS`, business logic does not re-run. |
| Same request hits **two gateways simultaneously** | **At most one** claim succeeds on shared store; independent event IDs. |
| Gateway uses non-atomic `GET` then `SET` | Negative test: two claims may succeed; fix with atomic operation. |
| Store times out on claim | `UNAVAILABLE`, fail closed, zero principal/side effects. |
| Redis/DB failover while nonce remains valid | No uniqueness loss per durability policy; otherwise fail closed. |
| TTL of only 300s from earliest receipt under ±300s policy | Negative test: key can expire before timestamp, letting replays pass. |
| TTL = signedTimestamp + allowedPast + margin | Nonce retained past the request's lifetime. |
| Expired request timestamp | `EXPIRED`, claim not attempted; old keys safely cleaned up. |
| Client alters nonce or timestamp keeping signature | `MAC_INVALID`, nonce not claimed. |
| Client retries with fresh nonce and same business intent | Authentication may pass; idempotency prevents duplicate commits. |
| Both gateway and backend claim the same nonce | Test catches misassigned ownership; designate one claim point or coordinated contract. |
| Duplicate `X-Nonce` or `X-Signature` differing in case | Ingress rejects rather than merging/picking one field. |
| Proxy rewrites raw URI, signed headers, or body | Test detects MAC mismatch or trust-boundary violation. |
| Clock skew on one gateway | Freshness and audit diverge; clock monitoring alerts. |
| Key rotation with two ACTIVE credentials | Looks up right secret by key ID; consistent replay key scope. |
| REVOKED credential despite fresh timestamp/nonce | Rejected before issuing authenticated principal. |
| Authenticated yet lacking scope/tenant | `403` or equivalent policy; claimed nonce is not refunded. |
| Audit pipeline emits duplicate events | Analytics deduplicates by event ID; never mistakes two log rows for two HTTP requests. |
| Same canonical FP yet different nonce FP and two business commits | Investigate idempotency rather than blaming the nonce store. |

**Testing must traverse real deployment topology.** A single-JVM Java `synchronized` test proves only local locking; it never proves production Redis clusters, failovers, split-brains, gateway rewrites, or HTTP retries.

## 18. Incident investigation exercises

### Exercise 1 — `NONCE_REPLAY` alert: is it an attacker?

A gateway logs two requests with the same nonce: `req-1` claimed, `req-2` got `EXISTS`. Both originate from the same NAT IP after a client timeout. Can you conclude an attack?

**Suggested answer:** Not yet. There is evidence of a **blocked duplicate attempt**. Correlate retry middleware, traces/headers, network timeouts, and other signals before blaming an attacker. The nonce store may simply be doing its job.

### Exercise 2 — Two `INSERTED` outcomes on two gateways

`gw-a` and `gw-b` both log `INSERTED` for the same credential, nonce fingerprint, and audience within one second, and each backend creates an order. What should you investigate first?

**Suggested answer:** This signals a **critical bypass**. Check for duplicated audit records or namespace mismatches, verify whether both gateways share the same store and atomic claim, inspect Redis failovers/evictions, TTL, and transaction IDs. Also assess business impact.

### Exercise 3 — Timestamp still fresh yet Redis key vanished

A request with a timestamp 300 seconds in the future arrives at earliest receipt, and the nonce store uses a 300-second TTL from receipt. After 301 seconds, the same request is accepted again. Why?

**Suggested answer:** Under a ±300s policy, the request stays fresh up to ~600 seconds after earliest receipt. The nonce was deleted too early. Retain until `signedTimestamp + allowedPast + safetyMargin`.

### Exercise 4 — Two orders created yet distinct nonces

A client sends a POST to create an order, times out, then re-signs with a fresh nonce. Both requests pass authentication and the DB holds two orders. Did the nonce store fail?

**Suggested answer:** **Not necessarily.** A nonce store blocks only replays of **the same attempt/nonce**. This may be an **idempotency failure**; inspect `Idempotency-Key`, business intent, transactions, and retry behavior.

### Exercise 5 — Bad MAC yet logged as "replay"

A gateway claims nonces right upon reading headers, then computes HMAC afterward. An attacker sends a bad-MAC request carrying a nonce spotted in logs. The dashboard logs `NONCE_REPLAY`. Which conclusion is wrong?

**Suggested answer:** Never conclude the request passed authentication. Claiming before HMAC is a design flaw enabling nonce poisoning. Fix the order to claim only after MAC/freshness, and separate internal error codes.

### Exercise 6 — Key rotation and evidence sources

Two key IDs A and B both map to `partner-a`. Two requests share the same body and business intent, each signed by a different key with its own nonce. Does per-key-ID replay protection have to reject the second request?

**Suggested answer:** Not under `(audience,keyId,nonce)` scope. Distinguish **credential-level replay** from **business-level duplication**; if cross-key uniqueness is desired, scope by verified principal or enforce intent-level idempotency.

### Exercise 7 — Attribution from IP alone

A `MAC_VALID` request with a spent nonce arrives from a different IP than the initial request. On-call wants to declare "an attacker breached the client." Is the evidence sufficient?

**Suggested answer:** Not yet. NAT, proxies, and egress gateways can shift IPs; examine request fingerprints, claim history, client SDK logs, auth transport, and other network paths. MACs can still validate on copied requests without secret leakage. Attribution requires corroborating evidence.

## 19. Investigation checklist and summary

When handling a suspected replay incident:

- [ ] Separate **alerts**, **hypotheses**, **conclusions**, and **confirmed impacts**.
- [ ] Bound audience, method/raw route, credential, principal, gateway, time span, and business effect.
- [ ] Preserve request/trace IDs, event IDs, verifier decisions, nonce claim results, store configs/failover logs, and DB transaction evidence.
- [ ] Never paste shared secrets, full signatures, raw bodies, or unnecessary raw nonces into tickets/logs; use pseudonyms/fingerprints per policy.
- [ ] Reconstruct the exact **canonical request contract** and historical credential state before interpreting MACs.
- [ ] Confirm MAC, freshness, and nonce claim are **distinct steps** ordered to prevent nonce poisoning.
- [ ] Group events by **audience + credential + nonce fingerprint**, cross-checking canonical fingerprints and event IDs.
- [ ] Never rely solely on current `PTTL/GET` as historical proof of nonce existence.
- [ ] Audit **atomicity, shared namespaces, TTL, eviction, persistence, replication, failover**, and clock skew.
- [ ] If the same nonce shows two `INSERTED` events, look for real double claims and side-effect risks, not just duplicated log rows.
- [ ] If distinct nonces yet matching business intents commit twice, investigate **idempotency** separately.
- [ ] If requests were blocked with `EXISTS`, investigate retry/attacker origins without attributing prematurely.
- [ ] Confirm principals are emitted only after HMAC/freshness/nonce claim; authorization still validates method, resource, tenant, and scope.
- [ ] When store errors or indeterminate outcomes occur, **fail closed**—never fall back to local memory for replay checks.
- [ ] Enforce key rotation/revocation and audience binding policies; never try multiple secrets/algorithms to "rescue" a signature.
- [ ] After containment/remediation, test **concurrency, multi-region, TTL boundaries, failovers, proxy rewrites, client retries, and business effects**.
- [ ] Write an RCA separating **trigger, root cause, impact, evidence, limits of conclusions, remediation, and verification tests**.

**Conclusion:** **Replay investigation examines a chain of security and business decisions, not merely a duplicate nonce.** An `EXISTS` event indicates a duplicate attempt may have been blocked; two `INSERTED` events on the same replay key or two business commits warrant deeper investigation. Correlate **canonical HMAC evidence, signed timestamps, atomic nonce-store history, gateway topology, and transaction/intent records**, while accounting for clock skew, log duplication, and benign retries. A thorough investigation both pinpoints **what actually happened** and fixes the exact right layer: authentication, replay prevention, idempotency, authorization, or infrastructure.
