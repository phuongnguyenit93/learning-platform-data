# Investigating security logs during HMAC HTTP request authentication incidents

## 1. Objective: from a 401 line to an evidence-backed conclusion

In the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module, clients generate HMAC signatures with a **shared secret** over a **canonical request** per signing contract (HTTP method, URI/path/query, signed headers, and/or hash of raw body). The server selects a key by key ID/version, reconstructs the canonical request, verifies the HMAC, checks timestamp and nonce against replay, and creates an authenticated principal. **Authorization** is the next step, independent of signature validity.

When production shows elevated `401 Unauthorized`, some `403 Forbidden`, or sudden partner failures, reading one log line and concluding "under attack" or "client signed wrong" is insufficient. Possible causes include:

- Client misconfigured secret, signed headers, Base64, or canonical URI.
- Gateway rewrote path/query/host, normalized headers, or altered body encoding.
- Client retried with an old timestamp/nonce and was rightly blocked by anti-replay.
- Key rotation overlap ended while a client kept using a revoked key.
- Key store/nonce store became unavailable; server **failed closed** with infrastructure errors.
- An application deliberately probed key IDs, tested signatures, or sent anomalous traffic.
- HMAC authenticated successfully, yet authorization policy or tenant ownership denied access.
- Signs of shared secret exposure with validly signed requests originating from anomalous sources.

**Security log investigation** is collecting, correlating, classifying, and verifying **security events** to reconstruct what happened, assess impact, and decide response actions. The goal is not just finding a string in logs, but avoiding false inferences about **who authenticated**, **why requests were blocked**, and **whether data/business operations were affected**.

After this lesson, learners should be able to:

1. Design an event schema useful for investigation without containing HMAC secrets or sensitive data.
2. Distinguish **client-claimed key IDs** from **server-verified key IDs/principals**.
3. Build timelines by request ID, trace ID, route, and timestamps across gateways, services, and key/nonce stores.
4. Distinguish authentication failures (`401`), authorization denials (`403`), and dependency outages (`5xx`).
5. Investigate replays, canonicalization mismatches, key rotations, and suspected credential compromises.
6. Write aggregation queries, correlate metrics/traces, and evaluate evidence reliability.
7. Execute evidence preservation, containment, remediation, and post-remediation verification.
8. Test logging in Spring Security Servlet/MVC and WebFlux so incident response has accurate data.

## 2. How do security logs, audit logs, access logs, traces, and metrics differ?

A single data source rarely answers every investigative question.

| Source | Example data | Investigative value | Limitations |
| --- | --- | --- | --- |
| **Security event log** | `hmac.auth.rejected`, `replay_detected`, `authorization.denied` | Identifies **security decisions** | Can have gaps if loggers/collectors drop data |
| **Audit log** | Verified credential, applied policy/version, request ID | Tracks accountable actions | Requires access and integrity protection |
| **HTTP access log** | Method, route, response status, edge hop, latency | Counts traffic and confirms requests hit gateway/service | Status alone does not pinpoint exact HMAC cause |
| **Distributed trace** | Spans at gateway, verifier, key lookup, nonce reserve | Shows request path and per-hop latency | Sampling/cancellations can omit portions |
| **Metrics** | `401`/`403`/`5xx` rates, replays, signature mismatches, store timeouts | Detects trends and incident scope | Insufficient to trace individual requests |
| **Deployment/config events** | Releases, gateway configs, key policies, rotation cutoffs | Correlates incidents with system changes | Change records alone do not prove causation |
| **Key/nonce store telemetry** | Lookup latency, reserve timeouts/conflicts, replication | Finds infra errors, races, and failovers | Often lacks client identity if properly designed |

A `401` in access logs only proves the HTTP layer **attempted to return** that status; it cannot prove a bad signature, revoked key, or attack. Similarly, `hmac.auth.accepted` does not prove authorization `allowed` nor that the controller completed a transaction.

**Investigative rule:** establish *event origin*, *trust boundaries*, *completeness*, and *semantics* before using any event as evidence.

## 3. Threat model for the investigation process itself

Logs are sensitive assets. Attackers don't only try to bypass HMAC; they may try to **falsify evidence** or **steal credentials via investigative tooling**.

Risks include:

1. **Identity spoofing in logs:** attacker sends another partner's `X-Key-Id`. If logs blindly write "partner-A attempted access", investigators may misattribute.
2. **Log injection:** headers/paths contain control characters or encodings that forge log lines after parser decoding.
3. **Log flooding:** millions of distinct key IDs/nonces/paths exhaust storage, spike cardinality, or drown critical events.
4. **Data leaks from debug logs:** developers print shared secrets, expected signatures, raw `Authorization`, or canonical requests carrying customer data.
5. **Log/trace loss:** collector outages, sampling, pipeline drops, clock skew, or pod restarts create evidence gaps.
6. **Proxy metadata manipulation:** clients spoof `Forwarded`/`X-Original-URI`, misleading timelines or canonical targets.
7. **Evidence tampering/deletion:** overly broad log access, short retention, or missing export trails.

Incident response therefore carries **dual requirements**: logs must be informative enough to analyze, and all collected data/pipelines must preserve **confidentiality, integrity, and access control**.

## 4. Unverified Key ID is not a verified identity

This is the most important distinction in HMAC investigations.

Example Internet-originated request:

```http
POST /api/orders HTTP/1.1
X-Key-Id: partner-acme-v3
X-Request-Timestamp: 1795834800
X-Request-Nonce: request-unknown-0001
X-Signature: <client-supplied-signature>
```

Before the server checks HMAC, `partner-acme-v3` is only a **value any attacker can self-declare**. Even if the server finds a matching key record, that **still does not prove** the credential owner sent the request. Only after signature, timestamp, nonce, and key policy all pass does the server have grounds to build a principal from the **trusted credential record**.

| Log attribute | Source | When trusted? |
| --- | --- | --- |
| `key_id_present` | HTTP parser | Safe before auth, boolean only |
| `claimed_key_id` | Client-sent header | **Never treat as authenticated identity**; do not log raw by default |
| `key_id_syntax_valid` | Parser/grammar | Shows syntax only, not whether key exists |
| `key_lookup_result` | Trusted registry | Internal metadata aiding investigation; never expose in responses |
| `verified_key_tag` | Pseudonym from verified **stored key record** | Emit only on authentication accepted events |
| `verified_client_tag` | Server-side mapped client identity | Only after full authentication |
| `principal/authorities` | Server policy post-auth | Used in authorization and access-controlled audits |
| `source_ip` | Network metadata | May be ingress/proxy/NAT IP; **not proof of key ownership** |

**Never emit** `verified_key_tag` on bad-signature events merely because key lookup matched. To cluster brute-force attempts naming one credential in failed requests, use a separate policy-governed label clearly marked **claimed/unverified** and limit broad dashboard exposure. In many systems, `key_id_present`, route, source class, and reason code suffice for initial triage.

### 4.1. Pseudonymization differs from hashing the secret

To correlate verified credentials, derive `verified_key_tag` from the stored key ID using a **dedicated logging key** managed by the secret manager. Never hash or HMAC the **HTTP signing shared secret** directly to create log fingerprints.

Using a tag does not make it "privacy-harmless": activity across requests remains linkable. Enforce retention, access controls, and tag-key rotation; never use tags as unbounded-cardinality Prometheus labels.

## 5. Event taxonomy: standardize event names before an incident

An event schema should be defined via system enums/allowlists, never arbitrarily built from exception messages.

| Event | When emitted | Meaning |
| --- | --- | --- |
| `hmac.auth.rejected` | Missing/bad credential, signature mismatch, bad timestamp, replay | **Authentication failed**; no verified principal exists |
| `hmac.auth.accepted` | HMAC, timestamp, atomic nonce, and key state all valid | Principal authenticated; permissions not yet confirmed |
| `hmac.auth.unavailable` | Key/nonce store or verifier dependency cannot decide safely | **Fail closed**; typically returns `5xx` |
| `hmac.authz.denied` | Authenticated principal lacks permissions/tenant policy | Authorization denied; typically `403` |
| `hmac.authz.allowed` | Policy allows | Authorized to enter business logic |
| `hmac.credential.rotated` | Credential lifecycle altered via admin channel | Admin event, not HTTP client authentication |
| `hmac.credential.revoked` | Secret/key version revoked | Correlate against requests arriving post-cutoff |
| `hmac.policy.changed` | Canonical protocol/algorithm/signed-header policy changed | Helps correlate signature errors |
| `hmac.audit.pipeline.degraded` | Audit sink lost ability to write per policy | Bounds reliability of current logs |

**Important note:** `accepted` must be emitted **only after all authentication checks complete**. A matching MAC with a replayed nonce or revoked key must still reject. Never emit "accepted" and then "rejected" for the same request simply because nonce checks run after MAC comparison.

### 5.1. Controlled reason code classification

| Internal `reason_code` | Cause | Typical HTTP | Investigative interpretation |
| --- | --- | --- | --- |
| `missing_credential` | Required auth header absent | `401` | Possible client/gateway issue or scanning |
| `malformed_credential` | Header fails grammar, duplicate, oversized | `400`/`401` per contract | Signature not even verified |
| `invalid_credentials` | Unknown/invalid key or bad signature per public policy | `401` | Does not assert key owner sent it |
| `signature_mismatch` | Expected MAC did not match | `401` | Inspect signed bytes/canonical version without dumping bytes |
| `timestamp_out_of_window` | Request too old/future beyond window | Typically `401` | Possible clock skew or replay |
| `replay_detected` | Nonce already reserved per policy | Typically `401` | Possible legitimate retry or replay attack |
| `unsupported_algorithm` | Disallowed algorithm/protocol | `401`/`400` | Investigate downgrade or migration |
| `credential_revoked` | Credential no longer valid | Generic `401` | Track cutoff; do not leak revocation to Internet |
| `key_store_unavailable` | Cannot safely look up key | `503`/`5xx` | Outage, **do not** treat as bad client signing |
| `nonce_store_unavailable` | Cannot guarantee anti-replay | `503`/`5xx` | Outage, do not label as replay |
| `insufficient_authority` | Valid principal lacking scope | `403` | Investigate IAM/tenant/policy, not HMAC bug |

Public responses may **collapse multiple reasons** into a generic auth error to prevent key-enumeration oracles. Internal logs retain detailed codes only if policy permits and read access is restricted.

## 6. Designing structured security events without logging secrets

Sample event for successful authentication:

```json
{
  "event_type": "hmac.auth.accepted",
  "event_time": "2026-11-28T04:10:00.150Z",
  "service": "order-api",
  "environment": "production",
  "request_id": "req-91b5",
  "trace_id": "c0ffee77d0c0ffee",
  "route_template": "/api/orders/{id}",
  "http_method": "GET",
  "canonical_contract_version": "hmac-v2",
  "algorithm_class": "hmac_sha256",
  "verified_key_tag": "kt1:507cbe9e7e4d0a73",
  "key_lifecycle_class": "active",
  "auth_outcome": "accepted",
  "authz_outcome": "not_evaluated"
}
```

The above is **illustrative fake data**. `authz_outcome=not_evaluated` clarifies authorization has not run yet. A subsequent denial event shares `request_id` with a different `event_type`:

```json
{
  "event_type": "hmac.authz.denied",
  "event_time": "2026-11-28T04:10:00.155Z",
  "request_id": "req-91b5",
  "route_template": "/api/orders/{id}",
  "verified_key_tag": "kt1:507cbe9e7e4d0a73",
  "reason_code": "insufficient_authority",
  "http_status": 403
}
```

Event when authentication is rejected:

```json
{
  "event_type": "hmac.auth.rejected",
  "event_time": "2026-11-28T04:10:02.009Z",
  "request_id": "req-91b6",
  "route_template": "/api/orders/{id}",
  "key_id_present": true,
  "signature_present": true,
  "reason_code": "signature_mismatch",
  "auth_outcome": "rejected",
  "http_status": 401
}
```

**Do not add** `verified_key_tag` to the event above, because the verifier did not verify the credential. If an HTTP proxy/service applies a different status, distinguish `http_status_planned` (decided by security handler) from `http_status_sent` or edge-observed status. A client closing the connection before receiving the response does not erase the server's rejection decision.

### 6.1. Fields that must never appear in events

**Never log**:

- Shared secrets, raw HMAC key bytes, old/new rotation secrets, secret manager keys.
- Supplied `Authorization`/`X-Signature` and **expected signatures**.
- Verbatim canonical requests containing paths/queries/headers/bodies, raw bodies, or business JSON payloads.
- Raw nonces/timestamps without approved justification; prefer skew buckets and replay reasons.
- Full untrusted client `Forwarded`/`X-Forwarded-*` headers.
- Arbitrary `ex.getMessage()`, `toString()` of config/credential objects, or sensitive stack variables.

Never hash the shared secret to compare key versions in logs. To identify which **key version** was used post-authentication, use an alias/pseudonym from the trusted credential registry without exposing key material.

## 7. Reconstructing multi-hop timelines

An HMAC incident typically involves at least two systems: gateway and service. Additional participants may include secret managers, nonce stores, tracing collectors, and business services.

```mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant H as HMAC Service
    participant K as Key Registry
    participant N as Nonce Store
    participant A as Audit/Log Pipeline
    C->>G: Signed HTTP request
    G->>H: Routed/re-written request + trusted trace context
    H->>K: Resolve key ID/version + policy
    K-->>H: Key record / failure
    H->>H: Canonicalize + verify MAC
    H->>N: Reserve nonce atomically (if MAC/freshness valid)
    N-->>H: New / duplicate / unavailable
    H-->>G: 2xx / 401 / 403 / 5xx
    G-->>C: Response
    G-->>A: Edge request event
    H-->>A: Security decision event
```

The diagram is illustrative: if HMAC fails, the service need not call the nonce store. When errors occur before key lookup, there may be no dependency events.

### 7.1. Choosing canonical timestamps

- Prefer consistent UTC `event_time` formatting with clock accuracy awareness.
- Record collector `ingest_time` **separately** from event occurrence time.
- Monitor clock skew across gateways/pods/Redis; delayed log ingestion does not mean delayed request processing.
- Never order timelines solely by client-sent timestamps: `X-Request-Timestamp` is an **untrusted claim** before HMAC verification.
- In multi-region setups, account for log shipping latency and collectors receiving events out of execution order.

### 7.2. Correlation IDs must come from a trusted source

An Internet-supplied `X-Request-Id` can be arbitrarily set or deliberately collide with another request. Ingress should validate format/length, overwrite, or mint new IDs per policy; downstream uses the normalized ID.

When traces break because a gateway didn't propagate context, correlate using a **combination** of timestamp windows, route templates, hop identities, edge-generated request IDs, and permitted connection/request metadata. Never "guess" two requests are identical merely from matching timestamps and paths.

### 7.3. Example explainable timeline

| UTC | System | Event (abbreviated) | Interpretation |
| --- | --- | --- | --- |
| 04:10:00.000 | Gateway | `request.received req-91b5 /api/orders/42` | Request reaches edge |
| 04:10:00.005 | Service | `hmac.auth.accepted req-91b5` | HMAC + freshness/nonce valid |
| 04:10:00.008 | Service | `hmac.authz.denied req-91b5` | Blocked for insufficient permission |
| 04:10:00.010 | Gateway | `response 403 req-91b5` | Final response is 403 |
| 04:10:02.000 | Gateway | `request.received req-91b6 /api/orders/43` | Second request |
| 04:10:02.009 | Service | `hmac.auth.rejected req-91b6 signature_mismatch` | Failed authentication |
| 04:10:02.012 | Gateway | `response 401 req-91b6` | Final response is 401 |

Two requests with nearby paths are **insufficient** to conclude the same client or hijacking activity. The second request lacks a verified identity. Gather additional evidence: proxy configs, release changes, traffic patterns, API permissions, and audits of authenticated requests.

## 8. First 15-minute triage procedure

The timings below are an **illustrative operational framework**, not a substitute for organizational SLAs/runbooks. Focus on gathering minimum evidence before changing configurations.

### Step 1 — Identify signal type

Where was the incident detected?

- `401`/`403`/`5xx` rate increase on gateway/service?
- `replay_detected` or `signature_mismatch` alert?
- Partner reporting "all requests returning 401" after key rotation?
- SIEM detecting anomalous successful requests for a credential?
- Key/nonce store health failing or logs/traces suddenly missing?

Record alert source, detection time, affected routes/regions/pods, and **verified** impact. Never treat a single `401` event as an attack.

### Step 2 — Preliminary classification

| Observation | Initial investigative direction |
| --- | --- |
| Only `missing_credential` spikes after gateway deploy | Header stripping, filter/security matchers, client config |
| `signature_mismatch` spikes across multiple clients after rewrite | Canonical URI/host/header/body contract |
| `timestamp_out_of_window` spikes across multiple routes | Clock skew, queuing/delays, client timestamp format |
| `replay_detected` spikes for one SDK after retries | Client reusing nonces, retries after timeouts |
| `nonce_store_unavailable`/`key_store_unavailable` spikes | Dependency outage, fail closed, capacity |
| `403` spikes while `hmac.auth.accepted` stays steady | Authority/tenant/resource policy |
| Accepted requests appear after revocation cutoff | Policy/cache invalidation/high-priority security incident |
| Validly signed requests from anomalous sources | Suspected credential compromise; requires deeper verification |

### Step 3 — Preserve scope and evidence

Record UTC time ranges, deployment IDs, gateway config versions, policy changes, trace IDs, and relevant index/log pipelines. Preserve permitted logs before log rotation or retention drops them. If secret exposure is suspected, **do not search for and copy raw secrets into reports**.

### Step 4 — Choose safe mitigations

- Never disable HMAC, timestamp, or nonce checking to "restore 2xx".
- If dependencies cannot verify safely: **fail closed**, return appropriate infrastructure errors, recover services/stores.
- If credential compromise is suspected: activate coordinated credential rotation/revocation runbooks, protect evidence, and notify via right channels.
- If gateway canonical contract is broken: roll back/fix config via change control; validate against test vectors before reopening broad traffic.

## 9. Log queries: from overview to specific requests

The queries below are **semantic templates** to adapt to OpenSearch/Elasticsearch SQL, BigQuery, ClickHouse, Loki, or your SIEM. Do not assume identical table or column names already exist.

### 9.1. Grouping security decisions over time

```sql
-- Example SQL over a hypothetical event table.
SELECT
    date_trunc('minute', event_time) AS minute_utc,
    event_type,
    reason_code,
    route_template,
    COUNT(*) AS events
FROM security_events
WHERE event_time >= :window_start_utc
  AND event_time < :window_end_utc
  AND service = 'order-api'
  AND event_type IN (
      'hmac.auth.rejected',
      'hmac.auth.unavailable',
      'hmac.authz.denied'
  )
GROUP BY 1, 2, 3, 4
ORDER BY minute_utc, events DESC;
```

`date_trunc` syntax and parameter binding vary by SQL engine. Results show spikes by minute, reason, or route. If logs are sampled/dropped, `COUNT(*)` reflects **captured events**, not true total requests.

### 9.2. Reconstructing timeline by trusted request ID

```sql
SELECT
    event_time,
    ingest_time,
    service,
    component,
    event_type,
    reason_code,
    route_template,
    http_status
FROM security_events
WHERE request_id = :trusted_request_id
ORDER BY event_time, ingest_time;
```

For safety, pass a request ID **generated/normalized by ingress**; if one ID appears across multiple requests due to client spoofing or backend reuse, correlate additional context.

### 9.3. Comparing pre/post deployment

```sql
SELECT
    deployment_version,
    canonical_contract_version,
    reason_code,
    COUNT(*) AS rejected_events
FROM security_events
WHERE event_type = 'hmac.auth.rejected'
  AND event_time >= :window_start_utc
  AND event_time < :window_end_utc
GROUP BY 1, 2, 3
ORDER BY rejected_events DESC;
```

If `signature_mismatch` spikes specifically on a new gateway version, that is **correlation**, not decisive proof. Verify signed path/query/header contracts using test vectors and controlled A/B or rollback.

### 9.4. Supporting metrics with PromQL

Assuming the application **defines** meter `hmac.requests.rejected` exported as `hmac_requests_rejected_total`:

```promql
sum by (reason, route) (
  rate(hmac_requests_rejected_total[5m])
)
```

This metric helps pinpoint when anomalies started. Never put raw key IDs, signatures, nonces, request IDs, or raw URIs into metric labels. Counter resets on pod restarts must be interpreted with `rate()`/`increase()`, not raw cumulative comparisons.

## 10. Investigating 401 spikes: signature mismatch, key state, or canonicalization?

When `401`s spike, separate hypotheses and evidence:

| Hypothesis | Matching signals | Safe verification |
| --- | --- | --- |
| Client using wrong secret/version | Errors clustered on an SDK version or rotation window | Check provisioning/version metadata; test with test credential |
| Gateway altered public path/query | Spikes post-gateway deploy on specific routes | Test signed public target through edge; compare config versions |
| Headers stripped/normalized wrongly | `missing_credential` or mismatch post-proxy | Inspect forwarding policy, signed header set ID |
| Body bytes transformed | Mismatch only on requests with bodies or `Content-Encoding` | Test fake raw body bytes, hash/encoding contract |
| Client clock skewed | `timestamp_out_of_window` rises for an SDK cohort | Sync time, measure controlled skew buckets |
| Client retrying old nonce | `replay_detected` spikes post-timeout/retry | Inspect client retry logic and nonce store outcome |
| Attacker probing credentials | Many malformed/invalid signatures, anomalous traffic patterns | Correlate multiple signals; never attribute by IP alone |
| Key registry/nonce store outage | `hmac.auth.unavailable`/`5xx` | Monitor dependency failures; never mislabel as 401 |

### 10.1. Do not dump canonical requests to debug mismatches

Canonical requests can contain query tokens, signed `Authorization` headers, or body hashes linked to sensitive data. Never print full canonical bytes, expected signatures, or shared secrets. Log instead:

```json
{
  "event_type": "hmac.auth.rejected",
  "reason_code": "signature_mismatch",
  "request_id": "req-4112",
  "route_template": "/api/orders",
  "canonical_contract_version": "hmac-v2",
  "signed_header_set_id": "orders-v2",
  "gateway_route_class": "edge-orders",
  "http_status": 401
}
```

Compare against **golden vectors containing only fake data** and canonicalization configs across client/gateway/service. If deeper data is needed during an approved investigation, use a dedicated sensitive-collection mechanism with strict access and retention; never enable unrestricted debug dumps in production.

### 10.2. 401 counts are not attacker counts

A buggy SDK retrying invalid requests can generate thousands of `401`s per minute. Conversely, an attacker holding a real shared secret can send requests **that authenticate successfully** and never appear on `401` charts. Security analysis must inspect **accepted events** for anomalous sources, timing, and business behavior—not just failures.

## 11. Investigating replays and the nonce store

A valid HMAC request can still be replayed while its timestamp sits within window if an attacker/client resends the exact message. **HMAC does not prevent replay on its own.** The nonce store must track single-use state per appropriate credential scope, typically using atomic primitives like Redis `SET ... NX EX` or database unique constraints.

### 11.1. Information needed from logs/metrics

- `reason_code=replay_detected` and request/trace ID.
- Route template, gateway hop/region, decision timestamp.
- `clock_skew_bucket` instead of raw timestamps where suitable.
- Nonce reservation result `new` / `duplicate` / `unavailable`.
- Nonce store latency, timeouts, memory/evictions, keyspace, and failovers.
- Client retry/version/timeout policy from configs or reliable telemetry.
- If authenticated, verified client/key tag on the preceding accepted event.

**Never log raw nonces by default.** If investigations need to link nonces across two requests, consider a **nonce correlation tag** with explicit domain and lifetime, computed from suitable inputs with a separate logging key only when privacy/security policies permit. A nonce tag is not an authenticated identity; replay-rejected events must never gain "authenticated client" status merely because their nonce/key ID matches an earlier accepted event.

### 11.2. Signals that can mislead

- **Legitimate retry:** client missed the response and resent the signed request with the same nonce; server rightly blocks the repeat.
- **True request replay:** a captured request replayed from another source; requires evidence of replay mechanics rather than inferring from one event.
- **Duplicate client nonce:** buggy SDK RNG/counter causes distinct business requests to reuse nonces.
- **Nonce store outage:** unable to reserve nonces safely; must fail closed with `5xx`, **never** emitting `replay_detected` if the store did not prove duplication.
- **Two-replica race:** `exists()` then `set()` allows two instances to accept the same nonce; low `replay_detected` counts do not prove safety.
- **Wrong TTL/eviction:** nonces are forgotten before the timestamp window closes, enabling re-acceptance.

### 11.3. Reproduction tests to verify hypotheses

```text
A. Validly sign request, fresh nonce N -> accepted.
B. Resend exact same request and N -> rejected as replay.
C. Sign new request with fresh nonce M -> accepted.
D. Two requests with same N on two replicas -> at most one accepted.
E. Disable nonce store in test environment -> fail closed, none accepted.
```

Run on dedicated test fixtures without real partner keys or production data. For side-effecting requests, separate idempotency logic from nonces: **fresh nonces do not stop duplicate business transactions**.

## 12. Investigating key rotation, revocation, and suspected credential leaks

Key rotation typically has `current`, `previous_allowed` during overlap, and `revoked` stages. When a client keeps using an old key past cutoff, signatures computed with the old secret may still be mathematically valid, yet **the server must reject them** per lifecycle policy.

Assessment table:

| Signal | Hypothesis | Verification action |
| --- | --- | --- |
| Rejections spike right after cutoff | Client didn't switch keys, stale policy cache | Check rotation plan, key state in registry |
| Accepted with `previous_allowed` near cutoff | Client still migrating | Contact partner via authenticated channel |
| Accepted after **effective revocation** | Possible cache/invalidation bug or severe policy breach | High-priority investigation, inspect multi-node audits |
| Accepted from anomalous region/route/behavior | Possible credential compromise | Verify source, request patterns, and business actions |
| Bulk unknown key IDs spike | Possible enumeration/probing | Rate limit and validate input; avoid exposing key inventory |
| Secret appears in logs/traces | Credential exposure | Activate incident runbook, rotate/revoke |

**Do not assume a key leaked solely because `401`s rose.** Conversely, once evidence shows a shared secret entered logs/CI artifacts, do not wait for anomalous requests before acting.

### 12.1. If secret exposure is suspected or confirmed

1. Restrict access to logs/artifacts and preserve evidence of where the secret appeared **without duplicating the secret into tickets**.
2. Identify affected credentials and environments via the key store, metadata, and access-controlled records.
3. Prepare new keys via trusted workflows; update clients via secure provisioning mechanisms.
4. **Revoke/rotate** at-risk secrets according to urgency and business impact; shorten overlaps where appropriate.
5. Check key caches, multi-instance setups, and gateways: no instance may accept a revoked key after policy effective time.
6. Re-audit accepted events in the risk window, linking to business operations, permissions, and actual impact; **never attribute perpetrators solely from IP**.
7. Assess backups/log exports/retention and notification obligations per policy.

A secret that once entered logs does not become safe merely by deleting one copy; collectors, snapshots, or backups may retain it. Rotation/revocation is critical to limit ongoing unauthorized signing.

### 12.2. Algorithm migration and downgrade

If an API supports both HMAC-SHA256 and HMAC-SHA512 during migration, logs may include `algorithm_class` from a **server allowlist**. When investigating rejected algorithms, distinguish:

- Unverified `alg` header: merely client request metadata.
- Verifier-accepted algorithm per key policy after authentication: may be logged on accepted events.
- Expired legacy algorithm: must reject, never fall back across algorithms.
- Gateway rewriting `X-HMAC-Alg` or client retrying down to a weaker algorithm after `401`: compare against contract and policy.

Never put arbitrary raw `alg` strings into metric labels, and never try `all keys × all algorithms × all canonical formats` to "rescue" failing requests.

## 13. 403 and authorization: do not blame HMAC

A request with a valid HMAC, fresh timestamp/nonce, and active key can still be denied due to scopes or tenant ownership.

```mermaid
flowchart TD
    A["Request on protected route"] --> B{"HMAC + timestamp + nonce\n+ key state valid?"}
    B -->|No| C["401 auth rejected\nor 5xx on dependency error"]
    B -->|Yes| D["Authentication accepted\nverified identity"]
    D --> E{"Authorities + tenant/resource\npolicy permit?"}
    E -->|No| F["403 authz denied"]
    E -->|Yes| G["Controller/service"]
    G --> H["HTTP 2xx/4xx/5xx per business logic"]
```

For example, after key rotation a client signs validly yet the new credential lacks the `orders:create` authority mapping. Observation:

```text
hmac.auth.accepted -> hmac.authz.denied -> HTTP 403
```

The fix requires checking authority mappings and IAM policy—**not changing HMAC algorithms or secrets**. If policy hides resource existence with `404`, internal logs must record the authorization decision accurately rather than misreading every `404` as a nonexistent route.

Do not log sensitive raw tenant/resource IDs broadly. To investigate cross-tenant access, run access-controlled audit queries on internal metadata rather than exporting full payloads to general dashboards.

## 14. Gateway and canonical request: identifying per-hop errors

Gateways/reverse proxies can alter methods, schemes/hosts, paths, queries, signed headers, or body encodings. A client might sign:

```text
POST https://api.example.test/v1/orders?region=vn
```

while the service receives:

```text
POST http://orders-service:8080/internal/orders?region=vn
```

If the contract signs the public URI, the verifier must know **the exact public request target received at the trusted ingress**, or HMAC must be verified at the edge before rewriting. `Forwarded` does not standardize original path/query; headers like `X-Original-URI` or `X-Forwarded-Prefix` require explicit sanitization/overwriting policies and trust boundaries.

### 14.1. Signals to correlate in logs

| Signal | Possible hint |
| --- | --- |
| Signature mismatch only post-gateway deploy | Path/query/header rewriting changed |
| Only routes with special URL encoding fail | Raw path vs. decoded/normalized URI contract |
| Only JSON/large bodies fail | Body rewrite, compression, whitespace, or payload handling |
| `Authorization` header present at edge yet missing at service | Header stripping, routing, or security policy |
| Failures when changing host/scheme | Host/proto is a signed field yet proxy metadata is wrong |
| Service gains/loses `Content-Type` | Signed header value mismatch |
| Errors only over HTTP/2 | `:path`/`:authority` translation or HTTP client behavior |

These signals are **investigative hypotheses**. Verify using fake test vectors and E2E gateway tests rather than dumping raw production headers/bodies.

### 14.2. Investigating log loss between gateway and service

Missing service events for an edge request can happen because:

- Gateway blocked the request before upstream.
- Request never reached the service (routing/TLS/network).
- Service crashed/timed out before emitting events.
- Collector dropped/sampled or had clock/ingest lag.
- Request entered a different security chain lacking HMAC audits.

Check gateway routing logs, HTTP completion codes, pod lifecycles, metrics, and trace sampling before concluding an attacker bypassed the verifier.

## 15. Java/Spring Security Servlet: emitting events at the right moment

The example's goal is **strictly separating audit events from raw HTTP requests and secrets**. In Spring MVC, a custom HMAC filter can be a `OncePerRequestFilter` inside `SecurityFilterChain`. Avoid having the verifier log every step and the entry point log a second time.

### 15.1. Typed events and reason codes

```java
public enum HmacAuthReason {
    MISSING_CREDENTIAL,
    INVALID_CREDENTIAL,
    SIGNATURE_MISMATCH,
    TIMESTAMP_OUT_OF_WINDOW,
    REPLAY_DETECTED,
    UNSUPPORTED_ALGORITHM
}

public enum ProtectedRoute {
    ORDERS_CREATE("orders_create"),
    ORDERS_READ("orders_read"),
    OTHER("other");

    private final String tag;
    ProtectedRoute(String tag) { this.tag = tag; }
    public String tag() { return tag; }
}

public final class HmacAudit {
    private static final Logger LOG =
            LoggerFactory.getLogger("security.hmac.audit");

    public void rejected(
            String trustedRequestId,
            ProtectedRoute route,
            HmacAuthReason reason) {

        LOG.warn("event={} request_id={} route={} reason_code={}",
                "hmac.auth.rejected",
                safeRequestId(trustedRequestId),
                route.tag(),
                reason.name().toLowerCase(Locale.ROOT));
    }

    public void accepted(
            String trustedRequestId,
            ProtectedRoute route,
            VerifiedKeyTag verifiedKeyTag) {

        LOG.info("event={} request_id={} route={} verified_key_tag={}",
                "hmac.auth.accepted",
                safeRequestId(trustedRequestId),
                route.tag(),
                verifiedKeyTag.value());
    }

    private static String safeRequestId(String input) {
        if (input == null || !input.matches("[A-Za-z0-9_-]{1,64}")) {
            return "unavailable";
        }
        return input;
    }
}
```

Types like `VerifiedKeyTag` and logger imports are application-provided. **Never** pass `SecretKey`, `byte[] sharedSecret`, `HttpServletRequest`, or arbitrary `Map<String,Object>` to `HmacAudit`. Accept only schema-bounded fields. SLF4J `{}` placeholders do not sanitize data if developers pass raw credentials.

### 15.2. Where to emit accepted/rejected

```java
// Inside custom HMAC filter, illustrating branches.
final VerifiedHmacIdentity verified;
try {
    verified = verifier.verify(request); // MAC + timestamp + atomic nonce
} catch (HmacCredentialException ex) {
    audit.rejected(requestId, route, ex.reason());
    SecurityContextHolder.clearContext();
    entryPoint.commence(request, response, ex);
    return;
}

// verified must hold stored key ID from trusted registry,
// authenticated principal, and request wrapper if body was read.
SecurityContext context = SecurityContextHolder.createEmptyContext();
context.setAuthentication(verified.authentication());
SecurityContextHolder.setContext(context);

audit.accepted(
        requestId,
        route,
        keyTagFactory.fromVerifiedStoredId(verified.storedKeyId()));

// Authn accepted does not mean authz allowed or business succeeded.
chain.doFilter(verified.requestForChain(), response);
```

This is an illustrative fragment, not a standalone class. In real code:

- `verifier.verify(...)` returns success only after **signature, key state, timestamp, and atomic nonce**.
- Nonce/key store timeouts must follow a **separate infrastructure path** (`5xx`/`unavailable`), never caught into `invalid_credentials`.
- If the verifier reads the body, `requestForChain()` must replay **the exact verified bytes**.
- Emit rejected **once**: either the filter emits it or `AuthenticationEntryPoint` does, never both.
- Emit accepted once per **logical request/attempt**; Servlet async/error dispatches can re-invoke filters.
- `chain.doFilter(...)` sits outside `catch(AuthenticationException)` so downstream authorization exceptions never turn into signature mismatches.

### 15.3. MDC must not cross-contaminate logs

In synchronous Servlets, set request ID and verified key tag after authentication:

```java
try (MDC.MDCCloseable rid =
             MDC.putCloseable("request_id", requestId);
     MDC.MDCCloseable kid =
             MDC.putCloseable("verified_key_tag", keyTag.value())) {
    chain.doFilter(requestForChain, response);
}
```

MDC is typically thread-bound; clean up in `finally`/`MDCCloseable`. With async dispatchers/executors, configure propagation/cleanup explicitly. **Never** put shared secrets, raw signatures, or canonical requests into MDC.

## 16. Spring WebFlux: investigating reactive pipelines

In WebFlux, `SecurityWebFilterChain`, `AuthenticationWebFilter`, and `ReactiveAuthenticationManager` typically process HMAC via `Mono`/`Flux`. Never rely on `ThreadLocal` to identify the active request: Reactor can switch threads between operators.

A reactive design can emit events once the verifier finishes:

```java
public Mono<Authentication> authenticate(HmacEvidence evidence) {
    return verifier.verify(evidence)  // Mono<VerifiedHmacIdentity>
            .doOnNext(verified -> audit.accepted(
                    evidence.trustedRequestId(),
                    evidence.protectedRoute(),
                    tagger.fromVerifiedStoredId(
                            verified.storedKeyId())))
            .map(VerifiedHmacIdentity::authentication)
            .doOnError(HmacCredentialException.class, ex ->
                    audit.rejected(
                            evidence.trustedRequestId(),
                            evidence.protectedRoute(),
                            ex.reason()));
}
```

`HmacEvidence`, `VerifiedHmacIdentity`, `verifier`, and `tagger` are hypothetical application APIs. Never take `trustedRequestId()` directly from unvalidated raw client headers. Never log the full `evidence` object since it may hold supplied signatures and bodies.

**Side-effect/reactive semantics notes:**

- `doOnNext` executes only after verification succeeds; the publisher contract must check **atomic nonces** before emitting.
- `doOnError` runs per subscription; `retry()`/resubscription can duplicate events or mutate nonce state. Key audit events by attempt ID or single owner.
- Never call `subscribe()` just to log, and never `block()` on the Netty event loop.
- For `Flux<DataBuffer>` signed bodies, enforce size limits, release pooled buffers properly, and replay exact body bytes downstream.
- Tracing correlation can use Reactor Context with configured context propagation; test to ensure request IDs/key tags never leak across schedulers.
- For blocking audit sinks, use bounded async queues/publishers without blocking the event loop. If auditing is legally mandatory, design durable persistence (e.g., transactional outbox) and fail-closed boundaries accordingly.

## 17. Evidence preservation and chain of custody

Technically sound investigations can still fail if evidence is tampered with or leaks sensitive data.

### 17.1. Minimal-scope preservation

- Record UTC time range, systems, log indices, accessing accounts, and collection rationale.
- Apply approved preservation/retention policies; avoid deleting logs before analysis.
- Record export timestamp, operator/actor, data source, filter query, and schema version.
- Compute a digest (e.g., SHA-256) of the **exported artifact** when integrity verification is required; store the digest separately with chain-of-custody metadata. This **differs** from hashing shared secrets for logging.
- Enforce least privilege, encryption in transit/at rest, and isolate sanitized data from original evidence in a protected store.
- Never send raw logs containing credentials or PII over ordinary chat/tickets; reports use event IDs, statistics, and redacted fields.

### 17.2. Assessing completeness

An investigation sheet should record:

| Source | Time range | Sufficient? | Limitations |
| --- | --- | --- | --- |
| Gateway access logs | UTC start/end | Verified/unknown | Sampling, early-blocked requests |
| HMAC security events | UTC start/end | Verified/unknown | Event sink outages, duplicate attempts |
| Nonce store telemetry | UTC start/end | Verified/unknown | No per-nonce logs, evictions |
| Credential lifecycle audit | UTC start/end | Verified/unknown | Key cache propagation lag |
| Distributed traces | UTC start/end | Verified/unknown | Span sampling/missing context |
| Deployment/config changes | UTC start/end | Verified/unknown | Rollbacks lacking metadata |

Never claim "no suspicious requests" if logs dropped for 20 minutes. Conclusions must separate **checked**, **no evidence found**, **missing evidence**, and **ruled out by testing**.

### 17.3. Avoid corrupting evidence while querying

Never run scripts that modify or delete logs to "clean data" during an investigation. Queries should be read-only. When preparing redacted copies for sharing, keep originals in the protected store per policy and document the redaction process and access permissions.

## 18. Testing security logging reliability

The logging pipeline itself must be tested as a security component. Accurate HMAC coupled with the wrong `reason_code` sends incident response in the wrong direction.

| Test case | HMAC outcome | Expected event |
| --- | --- | --- |
| Missing credential | `401` | `hmac.auth.rejected`, `missing_credential`, no verified tag |
| Spoofed key ID, bad signature | `401` | No authenticated client identity attached |
| Path/body altered after signing | `401` | `signature_mismatch` once reaching verifier |
| Expired timestamp | Typically `401` | `timestamp_out_of_window`, not accepted |
| Replayed nonce | Typically `401` | `replay_detected`, no accepted on repeat |
| Valid HMAC, fresh nonce | Authentication accepted | One `hmac.auth.accepted` with verified tag |
| Valid HMAC, missing authority | `403` | Separate auth accepted and `hmac.authz.denied` |
| Nonce store timeout | `503`/`5xx` | `hmac.auth.unavailable`, never fake replay |
| Key store timeout | `503`/`5xx` | Outage reason, never fake signature mismatch |
| Revoked key | `401` | Rejected, never accepted post-cutoff |
| Key rotation overlap | Per policy | Accepted only with still-permitted key/version |
| Broken gateway rewrite | `401` on mismatch | Safe contract version and gateway route class |
| Duplicate headers/CRLF | `400`/`401` per contract | No log injection or raw headers |
| Slow/disconnected audit collector | Per audit policy | No HMAC bypass, log loss detectable |
| WebFlux retry/cancel | Per verifier | No duplicate accepted or `DataBuffer` leaks |
| Servlet async/error dispatch | Per handler | No double-counted rejected/accepted |
| Secret manager exception containing sentinel | `5xx`, fail closed | Never prints secret/sensitive exception message |

### 18.1. Sentinel testing without production secrets

Use **test-only** secrets, signatures, and body tokens embedding distinct sentinels per source. Capture logs via test appenders/sinks alongside HTTP results, span exporters, and metric registries.

```java
String fakeSecret = "TEST_ONLY_HMAC_SECRET_NEVER_LOG_7281";
String fakeSignature = "TEST_ONLY_SIGNATURE_NEVER_LOG_3921";
String fakeBodyToken = "TEST_ONLY_BODY_TOKEN_NEVER_LOG_6419";

// Exercise fixtures on authn accepted, rejected,
// replay, unavailable key/nonce stores, and 403 authorization paths.

String captured = testLogSink.allText();

assertFalse(captured.contains(fakeSecret));
assertFalse(captured.contains(fakeSignature));
assertFalse(captured.contains(fakeBodyToken));
assertTrue(captured.contains("hmac.auth."));
```

This is pseudocode for an application-provided test sink. Beyond formatted messages, inspect **structured key-value fields**, SLF4J arguments, MDC, JSON encoder output, exception serialization, APM spans, proxy access logs, and CI artifacts. Never dump the entire captured log inside an assertion failure message, as CI reports could accidentally contain the exact sentinel being guarded against.

### 18.2. Testing post-authentication event correctness

```java
@Test
void signedButReplayedRequestMustNotCreateAcceptedEvent() {
    // Fixture creates valid signature, sends same nonce twice.
    // First accepted; second rejected as replay.
    var first = runSignedRequestWithNonce("nonce-replay-test");
    var second = runSameSignedRequest();

    assertEquals(200, first.status());
    assertEquals(401, second.status());
    assertEquals(1, auditSink.count("hmac.auth.accepted"));
    assertEquals(1, auditSink.count("hmac.auth.rejected",
                                   "replay_detected"));
}
```

Helper/return types are hypothetical test-fixture APIs. On side-effecting endpoints, use safe test environments and data; success status may differ from `200` per API. What matters is that accepted audits appear only after the **atomic replay check**, never immediately after MAC comparison.

### 18.3. Testing log injection and cardinality

Fuzz `X-Key-Id`, nonces, queries, and forwarded headers with long values, control/encoded characters, and duplicate fields. Verify event names, `reason_code`, route templates, and metric labels **never derive from raw input**. Do not test solely by scanning formatted strings for newlines; test structured JSON logging encoders for proper escaping too.

## 19. Practice lab: investigating an incident after gateway deployment

Suppose `order-api` protects `POST /api/orders` with HMAC-SHA256. Clients sign method, canonical public URI, `Content-Type`, SHA-256 of raw JSON body, timestamp, and nonce. The gateway rewrites `/v1/orders` to `/internal/orders`. The service runs multiple replicas, looks up key versions in a credential registry, uses an atomic Redis nonce store, and requires the `orders:create` authority.

Hypothetical scenario (all numbers are **learning samples**, not a real incident):

- 04:00 UTC: gateway deploys a new release.
- 04:03 UTC: `signature_mismatch` spikes sharply on the order-creation route.
- 04:05 UTC: several clients report retrying requests and receiving `replay_detected`.
- 04:07 UTC: team discovers a key rotation overlap is also active.
- 04:10 UTC: several `403`s rise following an authority mapping change.
- 04:12 UTC: nonce store telemetry shows increased latency, though outage is not confirmed.

### 19.1. Investigation tasks

1. **Scope:** identify UTC window, deployment regions, gateway/service versions, and affected routes; check whether collectors dropped logs.
2. **Classify:** separate `signature_mismatch`, `replay_detected`, `key_store_unavailable`, `nonce_store_unavailable`, and `insufficient_authority` into distinct groups.
3. **Build timeline:** link edge events to service events via trusted request ID/trace ID without treating raw key ID as identity.
4. **Form hypotheses:** compare canonical public path, rewrite policy, signed header set, and body bytes against **fake test vectors**; never dump production requests.
5. **Investigate replay:** check whether retries reused timestamps/nonces; inspect Redis atomic reservations, timeouts, and TTLs; determine if replay rejections reflect expected behavior.
6. **Investigate rotation:** correlate key states/cutoffs against accepted/rejected events and check cache propagation without reading or logging secrets.
7. **Investigate 403s:** check authenticated principals, `orders:create` authority mappings, and tenant policies.
8. **Assess compromise:** flag suspected compromise only with supporting evidence like secret exposure or anomalous accepted behavior; never blame partners from spoofed key IDs.
9. **Propose mitigations:** controlled gateway fix/rollback, nonce store remediation, client retry updates, or credential migration; never bypass HMAC/anti-replay.
10. **Preserve evidence:** export selected events per policy, recording version/schema, UTC window, integrity digest, accessor, and completeness limits.
11. **Post-remediation verification:** run positive/negative HMAC vectors through the gateway and monitor `401`/`403`/`5xx`, accepted throughput, latency, and replay decisions.
12. **Postmortem:** update runbooks, logging schemas, alerts, gateway/rotation tests, and evidence retention policies.

### 19.2. Short investigation report template

```text
Incident ID:       IR-HMAC-EXAMPLE-001
Window (UTC):      [start, end)
Affected route:    orders_create
Source coverage:   gateway / service / nonce store / key audit
Observed facts:    reason counts, request timeline, deploy IDs
Hypotheses:        canonical path rewrite, client nonce retry,
                   key rotation policy, authorization mapping
Evidence status:   verified / partial / missing per source
Impact:            failed requests, business effects verified separately
Mitigation:        approved change, no HMAC/replay bypass
Credential risk:   no evidence / suspected / confirmed + basis
Next actions:      owner, deadline, validation and follow-up
Sensitive data:    no raw secret/signature/body in report
```

Never write "root cause is the gateway" merely because a deploy coincided with a `401` spike; require test or cross-checked proof. Never write "no compromise" if accepted events or logs from a region remain uncollected.

### 19.3. Lab completion criteria

- Multi-hop timeline built using trusted IDs and time semantics.
- Accurate separation of **401 authentication**, **403 authorization**, and **5xx dependency outage**.
- Never attributed partner identity to requests with unverified spoofed key IDs.
- Distinguished real replays, old-nonce retries, nonce store timeouts, and atomicity/TTL bugs.
- Test evidence covering canonical paths/headers/bodies through the gateway and key rotation policies.
- Zero shared secrets, expected/supplied signatures, raw canonical requests, or customer data in logs/public query exports.
- Reported confidence levels, log gaps, and chain of custody.
- Mitigations preserve HMAC verification, freshness, atomic nonces, and permission checks.
- Regression tests, metrics/alerts, and data-driven closure criteria established.

**Conclusion:** Investigating security logs in HMAC authentication is not merely finding `401`s or counting signature mismatches. It is proving **which trust boundaries requests crossed, at which step they were rejected or accepted, and what evidence backs the conclusion**. A system with clear event schemas, reliable correlation, secret-free logs, accurately observed anti-replay/key lifecycles, and sound evidence preservation enables effective incident response without sacrificing HMAC's own security guarantees.
