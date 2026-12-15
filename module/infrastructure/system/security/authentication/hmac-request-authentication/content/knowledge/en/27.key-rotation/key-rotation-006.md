# Client rollout during HMAC request authentication key rotation

## 1. Client rollout is the hardest step of key rotation in distributed systems

In the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module, the client holds a **shared secret** and signs HTTP requests using HMAC over a **canonical request**: HTTP method, raw URI/query, signed headers, and/or digest of the raw body. The server selects the right credential by `keyId`, reconstructs the canonical bytes, verifies the HMAC, checks timestamp/nonce for anti-replay, checks key lifecycle, and finally enforces **authorization** on the actual resource.

**Key rotation** is not merely creating a new secret on the server. When you have multiple client instances, mobile releases, batch workers, multiple regions, proxies/gateways, and long-running services, they **do not switch keys at the same instant**. The **“Client rollout”** topic in the **“Key rotation”** chapter answers the question:

> How do we migrate **the entire client fleet** from the old key to the new key without disrupting legitimate requests, without accepting revoked credentials, without opening replay/downgrade holes, and without generating duplicate side effects on retries?

Suppose application `cli_checkout_42` currently uses:

```text
Old credential:
    keyId          = kid_checkout_v7
    secret         = S7 (32 random bytes)
    algorithm      = HmacSHA256
    audience       = payments-api/prod
    canonical      = HMAC-REQUEST/ROLLOUT-V1

New credential:
    keyId          = kid_checkout_v8
    secret         = S8 (32 random bytes, S8 != S7)
    algorithm      = HmacSHA256
    audience       = payments-api/prod
    canonical      = HMAC-REQUEST/ROLLOUT-V1

Both key records map to:
    clientId       = cli_checkout_42
    principalId    = service:merchant-42-checkout
```

Client fleet:

```text
Singapore API client instances       40 replicas
Vietnam API client instances         24 replicas
Scheduled payment jobs                8 workers
Long-running partner integration      6 connectors
Disaster recovery client pool         4 warm standbys

All use the same logical registered client but deploy independently.
```

If the server revokes v7 **before** clients hold v8 and switch to using it, clients still signing v7 suffer widespread `401` errors. If clients start signing v8 **before** verifiers load v8 metadata/secret, valid signatures get rejected due to unknown key ID. If the server tries *any key* when a signature fails to “avoid disrupting rollout”, we open the door to **downgrades, key confusion, and ineffective revocation**.

Therefore, client rollout requires **a clear sequence, a bounded overlap window, measured readiness, conditional pause/rollback capability, and verified decommissioning**.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish **rotation of signing secret**, **rotation of key-encryption key**, and **protocol/canonical version migration**.
2. Build a **server-first, client-canary, progressive rollout, cutover, verify-only grace, revoke** plan.
3. Distinguish server credential state from each client instance's `primary signing key` selection.
4. Implement **atomic configuration snapshots**, preventing mixing `keyId=v8` with `secret=S7` within a single signing attempt.
5. Design a Java 17+ SDK using `SecureRandom`, `Mac`, `Clock`, `HttpClient`, and frozen body snapshots.
6. Keep timestamp, nonce, canonical bytes, replay domain, and idempotency safe when retrying across key versions.
7. Distinguish **permitted rollback** from “probing the old key when HMAC fails” or “reopening a revoked key”.
8. Implement per-cohort/key-version telemetry, deadlines, and stop/go rollout gates.
9. Test old/new clients, gateways/proxies, multiple replicas/regions, clock skew, in-flight requests, and compromise incidents.

## 2. Four distinct version types to keep separate

An HMAC request can involve **four different lifecycles**:

| Component | Example | What is needed when it changes? |
| --- | --- | --- |
| **Signing key version** | `kid_checkout_v7` → `kid_checkout_v8`, S7 → S8 | Provision new secret, change client signing profile, server verifies both in controlled fashion, eventually retire v7. |
| **Canonical protocol version** | `ROLLOUT-V1` → `ROLLOUT-V2` | Changes byte-level contract; requires golden vectors, server/client support for the new version, and a separate migration policy. |
| **Encryption-at-rest / KEK version** | `KMS KEK-4` → `KMS KEK-5` | Can rewrap DEK or re-encrypt secret **without changing the raw HMAC secret**; clients usually need no rollout. |
| **Client application/config revision** | SDK release 3.4 → 3.5 or config generation 128 → 129 | Controlled deploy/hot reload; may change primary key selection without necessarily creating a new secret. |

For instance, an ops team rotates a KMS wrapping key, yet S7 remains S7. **That is not credential rotation** if the raw HMAC secret leaked from a client. An attacker holding S7 can still sign new requests as long as the server accepts v7.

Conversely, changing `keyId` while **reusing S7** is not true secret rotation either. With the same secret in two records and different `keyId`s, someone holding S7 can forge HMACs for the new ID if they know the canonicalization rules.

### 2.1 Each key ID represents a distinct material identity

Lesson invariants:

```text
keyId(v7)   -> exactly one immutable key record -> secret S7
keyId(v8)   -> exactly one immutable key record -> secret S8

S7 != S8, independently generated.
A client has multiple key records, but each key record has one owner.
Never rebind keyId(v7) to S8.
Never transfer keyId(v7) to a different client.
Never try all candidate secrets after an HMAC mismatch.
```

The server derives `clientId`, `principalId`, `audience`, `algorithm`, `canonicalVersion`, and `secretRef` from the **trusted registry**, never inferring owner from a `keyId` prefix or an unauthenticated `X-Client-Id`.

### 2.2 Old key may remain ACTIVE during canary

During phased rollout, client A has switched to v8 while client B still uses v7. The server must have states allowing **both v7 and v8** to verify simultaneously. Simple model used in this lesson:

- `STAGED`: v8 is provisioned but **not yet verified**.
- `ACTIVE`: server allows verifying the key within its validity window; clients are permitted to select it as signing key if provisioned and rollout policy permits.
- `VERIFY_ONLY`: server continues verifying v7 requests already in-flight/draining; clients **must stop creating new signing attempts** with v7.
- `REVOKED`: reject v7 regardless of request timestamp; never revive the key.

During **phased canary**, both v7 and v8 can temporarily be `ACTIVE` on the server: **client cohort config** decides which instances sign with v8. Only once all cohorts have cut over and evidence shows no new v7 attempts are being created do you move v7 to `VERIFY_ONLY` for a short approved period.

If a system uses a state model allowing only **one active signing key** on the server, represent `verifyAllowed` and `newSigningPreferred` separately or design parallel credential grants. **Do not force one simple state to do two jobs and end up rejecting clients arbitrarily.**

## 3. Trust boundaries in client rollout

```mermaid
flowchart LR
    A[Security control plane] -->|Provision S8 + metadata| K[Trusted key registry + KMS/Vault]
    A -->|Signed/authorized rollout policy| C[Client config distribution]
    C --> D[Client fleet: v7/v8 per instance]
    D -->|HTTPS + HMAC request with keyId| G[Gateway / ingress]
    G --> V[Exact keyId verifier]
    V --> K
    V --> R[Atomic nonce store]
    V --> P[Authenticated principal + current authorization]
    P --> B[Business service + idempotency]
    O[Operator] -->|Approve, observe, pause, revoke| A
```

Two **control planes** must be distinguished:

1. **Credential management plane:** who can create/activate/revoke key IDs, who receives S8, validity intervals, audience, and states. Must enforce strong authentication/authorization, auditing, approvals, and secure secret delivery.
2. **Client rollout plane:** which instances/cohorts **are permitted to pick v8 for signing** at a given time, which config revision, and when rollback to v7 is allowed. The rollout plane **must not** override server revocation or transfer key ownership.

The HTTP business plane still runs HMAC, timestamp/nonce, and authorization normally. A request carrying `X-HMAC-Key-Id: kid_checkout_v8` cannot force the server to “create key v8 if missing”. It is only a selector to try an existing record.

### 3.1 Client must not build secret paths from metadata URLs

Wrong:

```text
rolloutFlag: v8
client computes secretRef = "vault/keys/" + keyId
client fetches arbitrary secret based on server response
```

Right:

- Client secret S8 is provisioned over a secure channel **for that exact client identity**; an appropriate client secret manager/keystore may be used.
- The client picks a **signing profile governed by local authorization/config** containing `keyId` + secret handle + algorithm + audience + canonical version.
- The server fetches secrets via trusted `secretRef` from the key registry, not via a URI chosen by the request.
- Each profile is configured as a unit so key ID and secret from two versions are never mixed.

### 3.2 Rollout flags are not authentication mechanisms

Do not send:

```http
X-Rollout-Cohort: canary
X-Key-Rotation-Override: force-old
```

and let the verifier skip HMAC or accept a `REVOKED` key. Cohort is **operational metadata** controlled by the trusted control plane; Internet requests have no authority to override backend policy. If a header affects request semantics, it needs a signed contract and still never overrides metadata policy.

### 3.3 Why is TLS still required?

HMAC request signing **does not encrypt request contents**, and a leaked signed request can be replayed if its nonce is unused or the replay store has a gap. Distribution of S8 must travel over an **authenticated and encrypted channel**, never plaintext email, query parameters, logs, or an unauthenticated HTTP endpoint.

Raw v7/v8 secrets must never be emitted to telemetry to measure rollout. **Key ID may be logged per policy**, though it is a selector that can reveal partner/sensitive metadata and should not be used as an unbounded-cardinality metric label prior to authentication.

## 4. Inventorying the client fleet before pressing the canary button

**You cannot complete a rollout without knowing who is still signing with the old key.** An application is not just pods running in Kubernetes; there may be:

- API service replicas across zones/regions, blue/green or shadow deployments;
- Scheduled/cron workers running every few hours, queue consumers with very long retry backoffs;
- Serverless functions, mobile/desktop apps, offline devices, or partner SDKs outside your infrastructure;
- Dormant disaster-recovery standbys, autoscaling templates/AMIs/VM images baking in the old key;
- Third-party integrations with independent release cycles;
- Canary/QA tools, maintenance jobs, batch imports, or scripts with dedicated credentials;
- **In-flight** requests or gateway-buffered/retry-queued requests holding snapshots of old signed attempts.

### 4.1 Minimum inventory

| Information | Example | Why is it needed? |
| --- | --- | --- |
| Logical client ID / owner | `cli_checkout_42` / Merchant 42 | Know who receives S8 and who can approve. |
| Active Key IDs | `kid_checkout_v7` | Identify where v7 is still being signed. |
| Region / service / workload | `vn-prod/payment-worker` | Identify all relevant ingresses/replicas. |
| Deployment artifact | `checkout-sdk:3.4.2` | Catch old images that would revive after autoscaling. |
| Config generation | `cfg-128` | Distinguish “received S8” from “switched primary signing key”. |
| Secret delivery channel | Managed secret store / partner portal | Prove S8 reached the right entity. |
| Observed signed keyId | v7 or v8 post-HMAC pass | Measure actual adoption, not just config declarations. |
| SLO, retry deadline, longest idle time | P99 batch idle 48 hours | Size observation and grace windows. |
| Owner/contact & fallback runbook | Security/on-call/partner liaison | Handle failed cohorts, compromise, rollback. |
| Cutover/retire gates | `>=99.99% v8 for 48h` *per policy* | Never decommission based solely on overall percentage. |

Figures like `99.99%` and `48h` are **operational examples**, not mandatory standards for every system. A client running once a week may require a much longer confirmation window or a dedicated heartbeat/provisioning attestation.

### 4.2 Each cohort requires a source of evidence

To declare “cohort X has moved to v8”, require at least:

1. Config/artifact reports having received the **new generation** and having the S8 profile provisioned;
2. **Genuinely HMAC-verified requests** with key v8 observed from that cohort;
3. HMAC/time/nonce/5xx error rates stay below thresholds;
4. Zero v7 traffic in the cohort over an interval covering workload cycles and retry backlogs;
5. Owner confirmation for clients outside your control (partner SDKs/offline).

**Never take unverified key IDs** sent by attackers as proof that a client upgraded: forged requests can skew adoption metrics. Tie cohorts to verified principal/workload identities with bounded cardinality.

## 5. Runbook: server-first → client rollout → old-key retirement

This is the **default sequence when there is no evidence the old key was compromised**. For exposed keys, the emergency revocation workflow differs and prioritizes security over availability.

### 5.1 Key states

```mermaid
flowchart TD
    A[Prepare: inventory + S8 STAGED] --> B[Server: can verify S8 in all regions]
    B --> C[Distribute S8 securely to authorized clients]
    C --> D[Canary: small client cohort signs with v8]
    D --> E{HMAC/replay/business SLO pass?}
    E -- No --> P[Pause rollout; diagnose; controlled rollback if v7 eligible]
    E -- Yes --> F[Progressive ramp: cohorts/waves]
    F --> G[Cutover: all new attempts should use v8]
    G --> H[Evidence: no legitimate v7 signers or pending backlog]
    H --> I[Old v7 VERIFY_ONLY for bounded in-flight grace]
    I --> J[Old v7 REVOKED/expired + audit + cleanup]
    P --> D
```

**A. Prepare (without changing client primary yet):**

- Authenticated/authorized security admin issues a **new** S8, never cloning S7; creates a new key ID with the same client owner and exact audience/algorithm/version.
- Store S8 via Vault/KMS/HSM securely; key v8 is `STAGED`; verify integrity, policy metadata, regional replication, and test-only fixtures.
- Audit compatibility of client SDKs, proxies/gateways, keyId length/format, base64 signatures, clock skew, and body sizes.
- Align on plan, owners, rollout cohorts, stop conditions, rollback gate, and incident contacts.

**B. Server readiness before client cutover:**

- Add v8 to the registry, set `verifyNotBefore`, activate, and ensure **every ingress can verify** v8 with secret S8.
- Key v7 remains verified; during canary/ramp, unmigrated clients are still allowed to sign v7.
- Test cross-region/layer: a test client credential or controlled probe with a valid HMAC verifies across all verifier paths. Never leak S8 into test logs.

**C. Secure distribution:**

- Deliver S8 to the exact client identity over an authenticated/authorized channel; do not force every instance to start signing v8 immediately upon receiving the secret.
- Clients store v7/v8 key profiles **separately** with proper cache/vault ACLs and integrity-checked config revisions.
- Separate **availability of the new key** from **selection of the new signing key**: readiness first, switch later.

**D. Canary:**

- Only a few known cohorts select v8 to create new signatures. The rest continue using v7 during overlap.
- Observe HMAC-verified metrics per key/cohort, invalid signature categories, replay collisions, authz denials, and business idempotency.
- Gate on both error rate **and** sample/cycle coverage; if anomalies appear, pause to diagnose.

**E. Progressive ramp:**

- Expand by region/workload/partner using versioned rollout generations.
- Wait for sufficient evidence in the current cohort before opening the next.
- Do not let the entire fleet hit KMS/secret manager or reboot/hot-reload simultaneously.

**F. Global cutover and retirement:**

- Once no legitimate clients create new v7 attempts, move v7 to `VERIFY_ONLY` to drain attempts **already signed before cutover** (within TTL and acceptance policy).
- After bounded grace and confirming offline/batch/DR clients, set v7 to `REVOKED`; propagate revocation, verify all regions, and retain tombstones/audits.
- Purge S7 from client configs, old images, and secret stores/backups per retention/legal policy; never reuse v7's key ID or material.

### 5.2 Server-first does not mean the server probes every key

The server may hold **two records**, v7 and v8, in the registry. Each request still declares **one key ID**, and the verifier reads **only the corresponding record**:

```text
Request keyId=v7 -> metadata v7 -> secret S7 -> one HMAC verification
Request keyId=v8 -> metadata v8 -> secret S8 -> one HMAC verification

No:
    try S7, then S8
    accept any MAC that matches
    fallback algorithm=HmacSHA1
    use previous canonical version when new one fails
```

Accepting two key IDs concurrently during overlap is an **intentional policy**, not **weakening signature enforcement**. Each record has its own verify window, status, revision, audience, and `secretRef`.

## 6. Designing overlap, grace, and decommissioning windows

The rotation schedule must consider **at least** six intervals:

| Interval | Function | Where to derive it from? |
| --- | --- | --- |
| Provisioning lead time | Server/client receive S8 | Secret delivery, approvals, partner lead time. |
| Server propagation time | All verifiers see v8 and permission to verify | Registry/KMS/cache/region SLO. |
| Client rollout duration | Each cohort actually signs v8 | Fleet inventory, release windows, offline cycles. |
| Request freshness window | How long a signed attempt is accepted | Timestamp policy, e.g., `[-300s,+30s]`. |
| Maximum in-flight/buffer time | How long gateways may hold bodies/requests | Uploads, queues, proxies, request timeouts. |
| Business retry/idempotency horizon | How long a payment intent needs deduplication on retries | API contract, payment provider, durable state. |

**Do not blindly set “grace = 5 minutes” just because the timestamp window is 5 minutes.** If a batch client has not switched yet, grace does not solve that: it is still an **active v7 signer**, so you must finish rolling it out, isolate it, or intentionally stop serving it before setting v7 to `VERIFY_ONLY`. Once all clients have switched, grace for **in-flight** requests can be sized from signed freshness, queue timeouts, and clock error, with an explicit acceptance cutoff.

### 6.1 Two distinct windows

- **Overlap window:** **both v7 and v8 are verified by the server**, and depending on cohort, clients may sign v7 or v8. Used during staged rollout.
- **Drain/verify-only grace:** **no new signing attempts are generated under v7**; the server continues verifying pre-cutover v7 requests up to a deadline. Used after cutover.

If v7 is **compromised**, do not keep it verify-only just to protect availability: an attacker also holds S7 and can sign fresh requests. Apply **emergency revocation** and accept that some slow/offline clients will error until reprovisioned with a new credential.

### 6.2 Sample timeline table

```text
D-14     Inventory: all client cohorts + owner contacts
D-10     Provision S8, key v8 STAGED; independent test-only vectors
D-7      Activate v8 server-side in all regions
D-6      Distribute S8 to client secret stores, primary still v7
D-5      Canary 1% signed attempts or selected non-critical clients
D-4      Canary passed -> 5%, then 25% with explicit gates
D-2      Expand to 50%, 95%, 100% by verified cohorts
D0       All new signing attempts SHOULD use v8; last signer evidence
D+1      Old v7 -> VERIFY_ONLY only after no active legitimate v7 signer
D+2      Verify-only grace ends; v7 REVOKED + cache invalidation
D+3      Audit, delete residual access under retention policy
```

Milestones `D-14…D+3` are a **scenario**, not a universal standard. A partner offline for 90 days or a device lacking remote provisioning **cannot** safely follow a 3-day schedule; you may need credential expiration, explicit re-enrollment, or another approved compatibility policy.

## 7. Example HMAC contract: ROLLOUT-V1 signing key ID and idempotency key

To test client rollout independently, we define an **illustrative contract** `HMAC-REQUEST/ROLLOUT-V1`. This is a lesson contract, **not a mandatory format across all APIs or AWS**.

### 7.1 Illustrative request for a payment intent

```http
POST /v1/payments?mode=instant HTTP/1.1
Host: payments.example.test
Content-Type: application/json
Idempotency-Key: pay-intent-2026-00017
X-HMAC-Key-Id: kid_checkout_v8
X-HMAC-Timestamp: 1796083200
X-HMAC-Nonce: 7d46b2dd65d618a32ba74de99da88d80
X-HMAC-Signed-Headers: content-type;idempotency-key;x-hmac-key-id;x-hmac-nonce;x-hmac-timestamp
X-HMAC-Signature: <base64-standard-full-hmac-sha256>

{"amountMinor":125000,"currency":"VND","beneficiaryId":"b-7"}
```

Timestamp `1796083200` is a fixture for `2026-12-01T00:00:00Z`. Live requests must use **current epoch seconds** within the configured freshness window. `X-HMAC-Signature` is a placeholder; the body is defined as the **exact UTF-8 bytes of the JSON above, with no trailing LF**.

### 7.2 Mandatory fields and rules

| Field | ROLLOUT-V1 rule |
| --- | --- |
| Algorithm | `HmacSHA256`, full 32-byte raw tag, 44-character standard padded Base64. |
| Canonical version | `HMAC-REQUEST/ROLLOUT-V1`, pinned by key metadata at the verifier. |
| HTTP method | Actual received `POST`; no method override. |
| Raw target | Origin-form `/v1/payments?mode=instant`; do not auto-decode/sort query. |
| Audience | `payments-api/prod` from server config/key metadata; never taken from untrusted Host. |
| Content-Type | Exactly one, canonical value `application/json`. |
| Idempotency-Key | Exactly one, ASCII `[A-Za-z0-9._:-]{8,128}`, **kept stable** across retries of the same intent. |
| X-HMAC-Key-Id | Exactly one, ASCII `[A-Za-z0-9._:-]{1,96}`; **signed**, changes when switching v7→v8. |
| X-HMAC-Timestamp | Unix epoch **seconds**, canonical ASCII, signed inside MAC. |
| X-HMAC-Nonce | Fresh 128-bit random per signed attempt, 32 lowercase hex chars, signed inside MAC. |
| Signed-header manifest | Exact pinned list, lowercase + fixed order. |
| Body | Raw application bytes after HTTP framing; demo forbids Content-Encoding/gateway body transforms. |
| Body-size | Decimal raw byte count, never taken from client `Content-Length`. |
| Body-sha256 | Lowercase hex `SHA-256(raw bytes)`. |
| Canonical bytes | **13 lines** UTF-8, joined by LF `0x0A`, **no trailing LF**. |
| Replay scope | `(authenticatedClientId, audience, nonce)`, **not partitioned by keyId**. |
| Business idempotency | `(authenticatedClientId, audience, idempotencyKey)` + fingerprint of method/target/content-type/body; separate durable commit. |

**Never omit the signed `Idempotency-Key`** when retrying a payment: if middleware auto-generates a new idempotency key per attempt, two requests with different nonces/keys can create **two payments** even though both HMACs are valid. Other contract versions must redesign signed fields and fingerprints explicitly, never silently adding or dropping fields.

### 7.3 Exact 13 canonical lines

```text
HMAC-REQUEST/ROLLOUT-V1
HMAC-SHA256
POST
/v1/payments?mode=instant
audience:payments-api/prod
content-type:application/json
idempotency-key:pay-intent-2026-00017
x-hmac-key-id:kid_checkout_v8
x-hmac-nonce:7d46b2dd65d618a32ba74de99da88d80
x-hmac-timestamp:1796083200
signed-headers:content-type;idempotency-key;x-hmac-key-id;x-hmac-nonce;x-hmac-timestamp
body-size:<actual-byte-count>
body-sha256:<sha256-lowercase-hex-of-exact-raw-body>
```

Both `<...>` placeholders must be computed from the actual transmitted `body byte[]` and substituted before HMAC. No line contains raw `X-HMAC-Signature` because that is the **output** of HMAC and must not sign itself.

```text
rawBody = freeze(UTF8(serializedJSON))
bodyHash = lowercase_hex(SHA256(rawBody))
canonicalText = joinLF(exactly13Lines, noFinalLF)
tagBytes = HMAC_SHA256(secretSelectedByKeyId, UTF8(canonicalText))
signature = Base64StandardPadded(tagBytes)
```

The verifier must reconstruct the **13 lines** from the **actually received** request and policy metadata, never trusting a canonical blob submitted by the client.

### 7.4 What changes when switching from v7 to v8?

```text
Same business intent:
   Idempotency-Key = pay-intent-2026-00017   STABLE
   Method          = POST                    STABLE
   Raw target      = /v1/payments?mode=instant
   Body bytes      = exact same snapshot     STABLE

Attempt A before client cutover:
   keyId           = kid_checkout_v7
   secret          = S7
   nonce           = N7
   timestamp       = T7
   HMAC            = HMAC(S7, canonicalWithKeyIdV7AndN7AndT7)

Attempt B after client cutover (retry of same intent):
   keyId           = kid_checkout_v8
   secret          = S8
   nonce           = NEW N8
   timestamp       = NEW T8
   HMAC            = HMAC(S8, canonicalWithKeyIdV8AndN8AndT8)
```

**Do not keep signature S7 and only swap key ID to v8.** Key ID is a signed canonical line, v8 has a different secret, and the signature must be recomputed. **Never reuse nonce N7** when signing attempt B, because the replay domain tracks client/audience across key rotation.

## 8. Go/no-go gates for each rollout wave

Counting “how many pods have deployed” is **insufficient** to measure key adoption. An instance with v8 config may still sign v7 due to an SDK cache or middleware reading headers from stale environment variables.

### 8.1 Metrics verified by the verifier

| Metric / signal | What must it prove? | Caution |
| --- | --- | --- |
| `hmac_verified_requests_by_key_version` | Requests **passing MAC** actually under v7/v8 | Label by bounded version/cohort, never raw attacker keyId. |
| `hmac_invalid_signature_rate` | Are new mismatches appearing in the v8 cohort? | Distinguish bad canonical, wrong secret, proxy rewrite; never expose MAC to client. |
| `hmac_unknown_key_rate` | Did a client sign v8 before server readiness? | Internal traces only; untrusted keyId is not an identity. |
| `hmac_timestamp_out_of_window` | Did hot reload break clock/timestamp? | Check clock/gateway buffering health; do not widen window. |
| `hmac_nonce_duplicate` | Did SDK accidentally retain old N on profile switch? | Do not assume attacker automatically; still reject replay. |
| `hmac_key_revocation_lag` | After revoking v7, did all regions stop accepting it? | Measure **decisions**, not just event publication. |
| `client_rollout_generation_healthy` | Which workloads received the config generation and v8 secret handle? | Based on attestation/authenticated telemetry. |
| `client_old_key_usage_last_seen` | Which instances still sign v7? | Must account for batch/offline workload schedules. |
| `payment_idempotency_conflict/in_progress` | Are retries during rotation duplicating intents? | Idempotency fingerprint excludes nonce/keyId. |
| `business_duplicate_effect_detected` | Are double payments occurring? | Measure business commits/provider charges, not just HTTP 200. |
| `kms_secret_unavailable` | Unable to load new secret config? | Never fall back to default secret; gate rollout. |
| `authorization_denied` | Did client permissions unexpectedly change post-rotation? | Key rotation **never grants new permissions**. |

### 8.2 Illustrative gate

A wave PASSES only when:

- The server verified test-only v8 requests across **all ingress paths/regions** for the cohort.
- Most/expected instances of the cohort send v8-verified requests within the observation cycle.
- Invalid HMAC/unknown key spikes **do not exceed approved alert thresholds** above baseline.
- Timestamp/nonce failure rates and gateway route errors show no abnormal increase.
- Business payment commit/authorization/idempotency metrics remain healthy.
- Rollback from the current wave remains permitted per v7 key state, with a runbook and on-call owner.
- No **security incident** requires emergency revocation of v7 or v8.

Sample readout:

```text
Wave VN payment API, 24 replicas, generation=cfg-129
  24/24 report config applied
  24/24 have verified v8 requests
  old-v7 verified attempts last 30 min = 0
  v8 HMAC invalid rate ~= baseline
  idempotency duplicate effects = 0
  all regions KMS/replay store healthy

Decision: proceed to next wave (if approved policy gates).
```

Symbols like `~=` or “baseline” are descriptive, not proof of live metrics. Idle clients may **emit zero requests in 30 minutes**; verify them over their workload cycle or with an authorized probe capable of running.

### 8.3 Pause, rollback, and emergency revoke are three distinct operations

| Operation | When? | Safety conditions |
| --- | --- | --- |
| **Pause** | A wave hits errors; hold current state | Do not open additional cohorts; key policies remain unchanged. |
| **Rollback client selection** | v8 has config/SDK bugs; v7 **not compromised, not revoked**, still verified by server | Re-select v7 at control plane via new config generation, logged/audited; **never auto-switch keys on 401**. |
| **Emergency revoke** | v7 or v8 exposed/spoofed | Revoke immediately per security policy despite disruption; do not keep verify-only grace for availability. |
| **Server policy rollback** | Registry mis-updated without compromise | Approved change, audited/CAS; never override REVOKED or open auth bypass. |
| **Retry business request** | Network timeout/503 after sending | Fresh HMAC attempt, stable idempotency key, bounded backoff; not synonymous with credential rollback. |

A client SDK **must not** “try v8, get 401, and auto-resend with v7”, because 401 could stem from a bad HMAC, revoked key, stale timestamp, duplicate nonce, missing permissions, or an attack; auto-trying the old key creates a downgrade oracle and risks repeating side effects. **Rollback is a controlled operational decision**, not secret guessing in a request handler.

## 9. Client configuration must preserve integrity and per-attempt snapshots

Suppose two config fields are updated independently:

```text
Thread A sees keyId = kid_checkout_v8
Thread B has not updated secret, still S7
Thread A signs canonical with v8 but using S7
Result: MAC mismatch, request fails.
```

In a multi-threaded client, config rollout must swap **an entire immutable profile atomically**. Each signed attempt must take:

```text
keyId + secretHandle + audience + algorithm + canonicalVersion
    from ONE trusted signing profile snapshot.
```

### 9.1 Designing `SigningProfile`

Logic sketch:

```text
SigningProfile generation cfg-128:
    primaryKey = (kid_checkout_v7, SecretHandle(S7))
    signingVersion = ROLLOUT-V1
    audience = payments-api/prod

SigningProfile generation cfg-129:
    primaryKey = (kid_checkout_v8, SecretHandle(S8))
    signingVersion = ROLLOUT-V1
    audience = payments-api/prod

Each request:
    profile = atomicRef.get()          // one snapshot
    serialize/freeze body              // immutable byte snapshot
    timestamp = current epoch seconds
    nonce = SecureRandom(16 bytes)     // new per attempt
    canonical = build with profile.keyId
    mac = HMAC(profile.secret, canonical)
    send exactly the bytes/headers signed
```

**Disallow** callers from injecting a `keyId` mismatched with the secret. Config revisions must also be authenticated from a trusted distribution channel (mTLS, signed config, scoped secret store/IAM), never read from an HTTP response header `X-Recommended-Key-Id` that could be forged on the wire.

### 9.2 Hot reload can occur between retries

A single business intent can experience:

```text
Attempt 1: before cutover
  key v7, nonce N1, timestamp T1, idempotency key I, body B

Attempt 2: after cutover
  key v8, nonce N2, timestamp T2, idempotency key I, body B
```

These are **two separate HMAC attempts**, yet **one business intent**. Security requirements:

- Do not reuse N1; the client+audience nonce store scope is not partitioned by key ID.
- Do not modify `Idempotency-Key` when retrying the same operation.
- Do not re-serialize JSON payload B2 from a Map instead of snapshot B; if the fingerprint changes, the server must return conflict.
- Do not pair MAC v7 with canonical v8.
- Do not change key version between computing the MAC and building HTTP headers.

**Per-attempt pinning** does not pin one key across the entire business intent's lifetime; it guarantees **coherence within a single transmission**. Changing keys across attempts is valid if v8 is provisioned/activated and the server's idempotency scope stays stable.

## 10. Java 17+: Client SDK using atomic signing profiles and fresh nonces

The example below implements the **client-side signer for ROLLOUT-V1**. An instance receives `SigningProfile` from **trusted secret/config distribution**, holds it in an `AtomicReference`, and captures **one immutable profile** per signed attempt. Config generations increase monotonically; the SDK never swaps the primary key on an HTTP 401.

This is a **pedagogical sample** without S7/S8 distribution, IAM, HSM, rate limiting, or KMS. It illustrates the single most critical client-rollout invariant: **never mix key ID and secret across generations**, freeze body bytes, and re-sign fresh nonce/timestamp per attempt.

### 10.1 `ClientRolloutSignerV1` — complete signer implementation

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.time.Clock;
import java.util.Base64;
import java.util.HexFormat;
import java.util.Map;
import java.util.Objects;
import java.util.concurrent.atomic.AtomicReference;
import javax.crypto.Mac;
import javax.crypto.SecretKey;

public final class ClientRolloutSignerV1 {
    public static final String AUDIENCE = "payments-api/prod";
    public static final String CANONICAL_VERSION =
            "HMAC-REQUEST/ROLLOUT-V1";
    public static final String RAW_TARGET =
            "/v1/payments?mode=instant";
    public static final String SIGNED_MANIFEST =
            "content-type;idempotency-key;x-hmac-key-id;"
          + "x-hmac-nonce;x-hmac-timestamp";

    private static final SecureRandom RANDOM = new SecureRandom();

    // Profile is built from a PROTECTED config source.
    // Never build a new profile from server HTTP response headers.
    public record SigningProfile(
            long configRevision,
            String keyId,
            SecretKey signingKey) {

        public SigningProfile {
            if (configRevision < 1
                    || keyId == null
                    || !keyId.matches("[A-Za-z0-9._:-]{1,96}")
                    || signingKey == null
                    || !"HmacSHA256".equals(signingKey.getAlgorithm())) {
                throw new IllegalArgumentException(
                        "Invalid trusted HMAC signing profile");
            }
        }
    }

    public record SignedAttempt(
            long configRevision,
            String keyId,
            String rawTarget,
            byte[] body,
            Map<String, String> headers) {

        public SignedAttempt {
            Objects.requireNonNull(keyId);
            Objects.requireNonNull(rawTarget);
            body = Objects.requireNonNull(body).clone();
            headers = Map.copyOf(Objects.requireNonNull(headers));
        }

        @Override
        public byte[] body() {
            return body.clone();
        }
    }

    private final AtomicReference<SigningProfile> active;

    public ClientRolloutSignerV1(SigningProfile initial) {
        active = new AtomicReference<>(Objects.requireNonNull(initial));
    }

    /**
     * Caller MUST verify trust/authorization/integrity of the config.
     * Permits applying a new config with a higher revision.
     * Never rolls back by "trying the old key" on HMAC failure.
     */
    public boolean installTrustedProfile(SigningProfile next) {
        Objects.requireNonNull(next);
        while (true) {
            SigningProfile previous = active.get();
            if (next.configRevision() <= previous.configRevision()) {
                return false; // stale/out-of-order config generation
            }
            if (active.compareAndSet(previous, next)) {
                return true; // atomic switch of whole keyId+secret profile
            }
        }
    }

    /**
     * Each invocation creates a new signed attempt.
     * stableIntentKey and stableBody must remain unchanged when retrying
     * the SAME business intent; every attempt gets a fresh nonce.
     */
    public SignedAttempt signNewAttempt(
            byte[] stableBody,
            String stableIntentKey,
            Clock clientClock) {

        Objects.requireNonNull(stableBody);
        Objects.requireNonNull(clientClock);
        if (stableIntentKey == null
                || !stableIntentKey.matches(
                        "[A-Za-z0-9._:-]{8,128}")) {
            throw new IllegalArgumentException(
                    "Invalid business idempotency key");
        }

        // ONE snapshot for ALL signing and HTTP headers of the attempt.
        SigningProfile selected = active.get();
        byte[] bodySnapshot = stableBody.clone();

        byte[] randomNonce = new byte[16];
        RANDOM.nextBytes(randomNonce);
        String nonce = HexFormat.of().formatHex(randomNonce);
        String timestamp = Long.toString(
                clientClock.instant().getEpochSecond());

        final String digest;
        final String signature;
        try {
            digest = HexFormat.of().formatHex(
                    MessageDigest.getInstance("SHA-256")
                            .digest(bodySnapshot));

            String canonical = String.join("\n",
                    CANONICAL_VERSION,
                    "HMAC-SHA256",
                    "POST",
                    RAW_TARGET,
                    "audience:" + AUDIENCE,
                    "content-type:application/json",
                    "idempotency-key:" + stableIntentKey,
                    "x-hmac-key-id:" + selected.keyId(),
                    "x-hmac-nonce:" + nonce,
                    "x-hmac-timestamp:" + timestamp,
                    "signed-headers:" + SIGNED_MANIFEST,
                    "body-size:" + bodySnapshot.length,
                    "body-sha256:" + digest);

            byte[] canonicalBytes =
                    canonical.getBytes(StandardCharsets.UTF_8);

            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(selected.signingKey());
            byte[] fullTag = mac.doFinal(canonicalBytes);
            signature = Base64.getEncoder().encodeToString(fullTag);
        } catch (GeneralSecurityException cryptoFailure) {
            throw new IllegalStateException(
                    "HMAC signing unavailable", cryptoFailure);
        }

        Map<String, String> signedHeaders = Map.of(
                "Content-Type", "application/json",
                "Idempotency-Key", stableIntentKey,
                "X-HMAC-Key-Id", selected.keyId(),
                "X-HMAC-Nonce", nonce,
                "X-HMAC-Timestamp", timestamp,
                "X-HMAC-Signed-Headers", SIGNED_MANIFEST,
                "X-HMAC-Signature", signature);

        return new SignedAttempt(
                selected.configRevision(),
                selected.keyId(),
                RAW_TARGET,
                bodySnapshot,
                signedHeaders);
    }
}
```

**Important design points:**

1. `SigningProfile` bundles `keyId` and the **exact secret handle**; `AtomicReference.get()` captures **one immutable record**. Even if another thread installs v8 mid-signing, the in-flight attempt finishes with the exact profile it picked.
2. `configRevision` increases monotonically. `installTrustedProfile` only blocks **out-of-order updates inside the JVM**; the method itself **does not authenticate the config publisher**. Callers require mTLS/signed config/secret ACLs and approvals beforehand.
3. `RANDOM.nextBytes(16)` creates a **fresh 128-bit nonce per invocation**, never derived from key ID, config generation, or timestamp.
4. `stableBody.clone()` guarantees the digest and transmitted HTTP body originate from the same snapshot. If a client re-serializes JSON on every retry, the fingerprint can drift despite identical business intent.
5. `stableIntentKey` is supplied **once per business intent** by the caller and preserved across retries, even as `keyId` moves from v7→v8.
6. `String.join("\n", ...)` yields **13 canonical lines** with no trailing LF; body size is byte length and hash is lowercase SHA-256.
7. `X-HMAC-Key-Id` is signed alongside nonce/timestamp/`Idempotency-Key`, never swapping the header after computing the signature.
8. `SecretKey` is a credential object supplied by the trust store; the code never logs or calls `getEncoded()` on raw bytes. Real systems must bound secret lifetime and clear memory per policy.
9. Never enable `HttpClient` auto-retries or interceptors that mutate signed headers after HMAC without re-signing per contract.
10. Rolling back v8→v7 is **technically** installing a v7 profile with a higher `configRevision`, but only once **operators confirm v7 is still valid and uncompromised**; `installTrustedProfile` does not make that policy decision.
11. The code is scoped to one endpoint/manifest; supporting additional endpoints/HTTP methods requires a versioned signed-fields parser/contract, **never** mutating query/route bytes arbitrarily.

### 10.2 Sending requests with Java 17 `HttpClient`

Assume the caller holds a `ClientRolloutSignerV1 signer` and a persisted `String intentKey` for the business operation. `stableBody` must exist before the retry loop:

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Clock;
import java.time.Duration;

byte[] stableBody =
        ("{\"amountMinor\":125000,\"currency\":\"VND\","
         + "\"beneficiaryId\":\"b-7\"}")
            .getBytes(StandardCharsets.UTF_8);

String intentKey = "pay-intent-2026-00017";

ClientRolloutSignerV1.SignedAttempt signed =
        signer.signNewAttempt(
                stableBody,
                intentKey,
                Clock.systemUTC());

HttpClient client = HttpClient.newBuilder()
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

HttpRequest.Builder request = HttpRequest.newBuilder(
        URI.create("https://payments.example.test"
                + signed.rawTarget()))
        .timeout(Duration.ofSeconds(15))
        .POST(HttpRequest.BodyPublishers.ofByteArray(signed.body()));

signed.headers().forEach(request::header);

try {
    HttpResponse<String> response = client.send(
            request.build(),
            HttpResponse.BodyHandlers.ofString());

    // Accept results strictly per HTTP + business contract.
    // Never switch to old key merely because status is 401.
    handleResponseAccordingToContract(response);
} catch (InterruptedException interrupted) {
    Thread.currentThread().interrupt();
    // Do not assume server did not commit; reconcile intent.
    markIntentOutcomeUnknown(intentKey);
} catch (IOException ambiguousNetworkFailure) {
    // Unknown outcome: keep intentKey, sign fresh attempt if retry safe.
    markIntentOutcomeUnknown(intentKey);
}
```

`handleResponseAccordingToContract` and `markIntentOutcomeUnknown` are **illustrative application methods**, not part of the JDK. `HttpClient` in Java 17 does not yet support direct `try-with-resources`; reuse the client instance per lifecycle guidelines. This snippet does not implement retry/backoff logic—that belongs to endpoint/business policy.

### 10.3 Testing atomicity of profile switching

Test concept:

```text
Given:
   trusted profile p7: keyId=v7, secret=S7, configRevision=128
   trusted profile p8: keyId=v8, secret=S8, configRevision=129
   signing requests concurrent with installTrustedProfile(p8)

For every generated attempt:
   either:
      keyId=v7 AND HMAC verifies under S7, not S8
   or:
      keyId=v8 AND HMAC verifies under S8, not S7

Never:
   keyId=v8 + HMAC computed with S7
   keyId=v7 + HMAC computed with S8
```

Unit tests should use **test-only `SecretKeySpec`s** and an independent canonical verifier; never print secrets or full `Authorization`/signatures to logs. For deterministic golden vectors, inject `Clock.fixed` and a **separate test nonce provider** (`SecureRandom` remains mandatory in production); verify both `keyId` and frozen body bytes together.

## 11. Server-side readiness: verifying two keys without weakening policy

Client rollout is safe only when the backend holds complete metadata **for each key ID**.

### 11.1 Trusted credential records

```text
key registry:
  keyId=kid_checkout_v7
    clientId=cli_checkout_42
    principal=service:merchant-42-checkout
    secretRef=vault://.../kid_checkout_v7
    algorithm=HmacSHA256
    canonical=HMAC-REQUEST/ROLLOUT-V1
    audience=payments-api/prod
    status=ACTIVE during rollout
    verifyUntil=oldKeyDeadline

  keyId=kid_checkout_v8
    clientId=cli_checkout_42
    principal=service:merchant-42-checkout
    secretRef=vault://.../kid_checkout_v8
    algorithm=HmacSHA256
    canonical=HMAC-REQUEST/ROLLOUT-V1
    audience=payments-api/prod
    status=ACTIVE after server readiness
    verifyNotBefore=activationTime
```

**Key v8 must be distributed to the exact client**, and the server must know exact S8. If a client uses S8 with keyId v7, or the server maps keyId v8 to an alias of S7, signatures violate policy and key attribution.

### 11.2 Sample server pipeline

```java
// PSEUDOCODE: not all types below belong to the JDK.
ValidatedRequest req = ingress.parseStrict(http);
// One each: keyId, timestamp, nonce, signature, signed manifest,
// Content-Type, Idempotency-Key; reject duplicate/framing ambiguity.

String wireKeyId = req.uniqueHeader("X-HMAC-Key-Id");
KeyRecord key = registry.exactLookup(wireKeyId);

if (key == null
        || !key.mayVerifyNow()
        || !"HmacSHA256".equals(key.algorithm())
        || !"HMAC-REQUEST/ROLLOUT-V1"
            .equals(key.canonicalVersion())
        || !"payments-api/prod".equals(key.audience())) {
    rejectAuthenticationGeneric();
    return;
}

ClientRecord client = clients.exactLookup(key.clientId());
if (client == null || !client.enabled()) {
    rejectAuthenticationGeneric();
    return;
}

// secretRef is trusted metadata, never concatenated from wireKeyId.
SecretKey keyMaterial =
        secretProvider.loadTrusted(key.secretRef());
byte[] canonical = canonicalizer.buildActualRolloutV1(
        req, key); // 13 exact UTF8 LF lines, no trailing LF

if (!constantTimeFullHmacSha256.verify(
        keyMaterial, canonical, req.signature())) {
    rejectAuthenticationGeneric();
    return;
}

// Check current status/revision after long body upload if needed.
if (!clockHealth.healthy()
        || !freshness.accepts(req.signedTimestamp(), clock.instant())
        || !registry.stillCurrentAndVerifiable(key)
        || !clients.stillEnabled(client)) {
    rejectAuthenticationOrUnavailable();
    return;
}

// Cross-version anti-replay namespace is clientId + audience + nonce.
NonceReservation nonce = nonceStore.atomicReserve(
        client.clientId(), key.audience(),
        req.signedNonce(), configuredNonceTtl);

if (nonce != NonceReservation.INSERTED) {
    rejectReplayOrNonceStoreUnavailable();
    return;
}

// Authentication only proves key ownership, not resource permission.
Principal principal = identity.fromVerifiedKeyAndClient(key, client);
if (!authorization.canCreatePayment(
        principal, req.actualTenant(), req.actualResource())) {
    rejectForbidden();
    return;
}

// Verified, signed Idempotency-Key enters a separate durable store.
// Its identity/fingerprint MUST NOT include volatile keyId/nonce.
businessIdempotency.executeOrRecover(
        principal, req.signedIdempotencyKey(),
        req.method(), req.rawTarget(),
        req.contentType(), req.rawBodyBytes());
```

`canonicalizer.buildActualRolloutV1` is an **illustrative method name**, not an existing API. Real implementations must validate the exact manifest, byte-level URI/body contract, and key ID; never trust a client-supplied canonical blob. **Never reserve the nonce before MAC passes**, because an attacker holding a real key ID without the secret could poison the nonce store.

### 11.3 Metadata states during canary and verify-only

| Stage | Key v7 | Key v8 | Expected server behavior |
| --- | --- | --- | --- |
| Provision | ACTIVE | STAGED | v7 requests pass; v8 requests rejected. |
| Server ready | ACTIVE | ACTIVE | Exact lookup for each key; both can verify. |
| Client canary/ramp | ACTIVE | ACTIVE | v7/v8 requests pass if MAC/time/nonce/current metadata pass. |
| Full cutover | Temporarily ACTIVE for unconfirmed signers | ACTIVE | Do not move v7 to `VERIFY_ONLY` while legitimate signers still emit new attempts. |
| In-flight drain | `VERIFY_ONLY` until deadline | ACTIVE | Server can verify old attempts within freshness; clients instructed to stop signing v7. |
| Retired | `REVOKED`/expired | ACTIVE | v7 rejected even if MAC is valid and timestamp fresh. |

**Important:** the server cannot cryptographically prove a v7 request received during `VERIFY_ONLY` was actually signed **before** cutover; anyone holding S7 can still fill in a signed timestamp inside the freshness window. `VERIFY_ONLY` is an **operational policy and eligibility state**, not cryptographic proof of signing time. Therefore grace must be finite, never used for compromised keys, and must continue checking timestamps/nonces.

### 11.4 Never cache key status indefinitely

Key v7 is revoked in the control plane, while region B's cache still says `ACTIVE`. An attacker holding S7 can keep signing v7 and get accepted at B. Requirements:

- Revisions/state versions, cache invalidation, and rechecks aligned with the revocation SLO;
- Bounded metadata freshness; if current status cannot be confirmed, fail closed;
- Conflict rules favoring `REVOKED` over stale `ACTIVE`; never use last-write-wins that would roll back revocation;
- Secret cache keyed by exact `keyId`/material version, never aliasing `currentSecretForClient`;
- Test revocation during long body streams, proxy queues, and DNS/failover events.

An `ACTIVE` `KeyRecord` never authorizes a client to create a payment for another tenant; authorization still checks the actual resource after authentication.

## 12. Retries, replay, and idempotency while two keys coexist

Client rollouts and network failures often happen together. **Changing an HMAC key does not change the identity of a business intent**.

### 12.1 Timeout across cutover diagram

```text
Client                                     API / verifier + DB
  |
  | Attempt 1:
  |   keyId=v7, nonce=N1, timestamp=T1
  |   Idempotency-Key=I, body=B
  |--------------------------------------------> HMAC v7 PASS
  |                                              reserve N1
  |                                              create payment P-501
  |                     [response lost]           commit I -> P-501
  X
  |
  | config hot reload: primary key now v8
  |
  | Attempt 2:
  |   keyId=v8, nonce=N2, timestamp=T2
  |   Idempotency-Key=I, body=B
  |--------------------------------------------> HMAC v8 PASS
  |                                              reserve N2
  |                                              find I already COMMITTED
  |<---------- return P-501 after current authz --
```

A new v8 attempt can pass HMAC even though the original v7 request already created the payment. **The server must deduplicate business intents**, never interpreting “new key version = new payment”. If idempotency store identity uses `(clientId, keyId, idempotencyKey)`, two key versions create **two namespaces** and can double-charge. In this example, the scope must be:

```text
business intent:
    (authenticatedClientId, audience, Idempotency-Key)

fingerprint:
    (method, rawTarget, contentType, rawBodySha256)

NOT:
    (keyId, timestamp, nonce, signature)
```

**Never use an unsigned idempotency key** to return cached payment results; the ROLLOUT-V1 contract signs it inside canonical lines and the header manifest.

### 12.2 Exact signed-request retry vs. fresh attempt retry

| Retry | Key ID | Nonce | Signature | Anti-replay | Business outcome |
| --- | --- | --- | --- | --- | --- |
| Resend **exact** already-reserved attempt | v7 | N1 | S1 | Duplicate → reject replay | Do not infer whether effect committed. |
| Sign fresh attempt with same key | v7 | N2 | S2 | Fresh if v7 still allowed | Idempotency dedupes by `I`. |
| Sign fresh attempt after cutover | v8 | N3 | S3 | Fresh if v8 ACTIVE | **Same `I`**, no second payment created. |
| Sign fresh attempt with **REVOKED old key** | v7 | N4 | S4 | Authentication rejects before business | Never use grace to revive v7. |
| Sign fresh attempt but change `Idempotency-Key` | v8 | N5 | S5 | Auth may pass | **Different intent**, risk of double effect on SDK bug. |
| Sign fresh attempt with different body, same `I` | v8 | N6 | S6 | Auth may pass | Idempotency fingerprint conflict; never treat B2 as B1. |

### 12.3 Never infer outcomes from HTTP timeouts

A lost response, 502/503/504, or network reset **does not prove the server failed to commit**. For side-effecting endpoints:

- Durably persist the intent key, body snapshot, operation ID, and retry deadline on the client;
- Retry a **fresh attempt** if the business contract allows, preserving the intent key and payload fingerprint;
- For `PENDING/UNKNOWN` at a downstream payment provider, reconcile before initiating another external effect;
- Use bounded retries + exponential backoff with jitter + `Retry-After` per policy;
- Never automatically switch to v7 when the server returns 401 for v8; diagnose the cause at the control plane;
- Clients may switch signing profiles across attempts, but each attempt must capture a coherent profile snapshot.

**At-most-once effects** require unique business operations/DB transactions/provider idempotency; they do not come automatically from HMAC, nonces, or key rotation. Replay guards protect signed attempts; idempotency protects business intents.

### 12.4 Nonce TTL must still cover old/new credentials

With freshness accepting `serverNow - 300 <= T <= serverNow + 30`, max clock error ±5s, and a 20s safety margin, sample TTL:

```text
minimumNonceTtl >= maxPastAge + maxFutureAllowance
                   + 2*maxClockError + safetyMargin

                >= 300 + 30 + 10 + 20 = 360 seconds
```

Reserve atomically in one domain **(clientId, audience, nonce)** across v7 and v8. Do not partition the nonce store by key ID, which allows reusing a nonce across key versions. Redis timeouts/unknown outcomes must **fail closed**; never fall back to a local in-memory map or delete nonces on business 500s.

This model rests on specific clock-error/durability assumptions and **does not** prove replay safety if Redis eviction/failover loses reservations or regions A/B reserve independently.

## 13. Proxies, API gateways, and issues misdiagnosed as “the new key is broken”

### 13.1 Key rotation does not change the canonical HTTP contract

If both v7 and v8 use ROLLOUT-V1, changing key material must not alter:

```text
POST /v1/payments?mode=instant
Content-Type: application/json
Idempotency-Key: pay-intent-2026-00017
bodyBytes = exact same serialized JSON snapshot
```

Yet HTTP stacks/gateways can:

- Decode `%2F` to `/` in paths, sort query params, or change percent-hex casing;
- Rewrite `Host`/`:authority` or HTTP/2 `:path` during protocol translation;
- Coalesce duplicate signed headers differently between gateway and backend;
- Append `charset=utf-8` to `Content-Type`;
- Compress/decompress bodies or re-serialize JSON;
- Auto-redirect a signed POST to a different URL;
- Retry a signed attempt **verbatim**, keeping nonce N1;
- Forward untrusted client headers like `X-Verified-Client`.

If MAC mismatches after rollout, **do not blame S8 first**. Inspect exact bytes and trust boundaries along the **actual path**. A canonicalization bug present since v7 may surface only when a v8 cohort routes through a new gateway/region.

### 13.2 Gateway verifies before rewriting

```text
Client signs actual method+raw URI+headers+body
  -> Gateway verifies HMAC + nonce with trusted registry
  -> Gateway strips forged internal headers
  -> Gateway sends protected authenticated context
  -> Backend authorizes the ACTUAL resource/action it executes
```

The gateway must forward authenticated client/principal and key revision over an **integrity-protected channel** (mTLS, service identity/attestation, and policy), never trusting caller-supplied `X-Verified-Principal` from the Internet. The backend must still authorize against the actual route/tenant, not rely solely on “MAC PASS”.

### 13.3 Backend verifies after rewriting

If the verifier sits behind a proxy, the backend needs **trusted provenance** of the raw origin-form target and signed bytes. Never trust `X-Original-URI` forgeable by Internet clients. If a gateway transforms payloads, the HMAC contract must explicitly cover the protected transformation or reject it.

Two signed inputs that look “equivalent” semantically:

```text
/v1/payments?ref=a%2Fb
/v1/payments?ref=a/b
```

have **different raw bytes**. The verifier must never try both canonical variants to raise pass rates during a new-key rollout. Such fallback opens parser differentials or request smuggling.

### 13.4 Cross-region rollout

Before canarying in region B:

1. Is key v8 and its exact trusted `secretRef` replicated/accessible to region B verifiers?
2. Does region B have the right KMS/Vault IAM grants and stable S8 secret material version?
3. Do region B registry caches see `status=ACTIVE`, `verifyNotBefore`, and audience?
4. Do identical request bodies/raw targets through HTTP/2 gateways produce identical canonical bytes?
5. Does the replay store across A/B enforce a **shared atomic decision** per client+audience?
6. If a request authenticates with v8 in A and retries with v7/v8 in B, are idempotency scope/business DB consistent?
7. Can key revocation events be received and enforced across all regions within SLO?

**Never** begin a client v8 rollout simply because region A verified a test request; a load balancer can route traffic to B at any instant.

## 14. Orchestrating rollout: observability, owners, approvals, and rollback gates

### 14.1 An auditable rollout configuration

Sample control-plane record:

```yaml
# Operational example, NOT real secrets/config.
clientId: cli_checkout_42
oldKeyId: kid_checkout_v7
newKeyId: kid_checkout_v8
targetAudience: payments-api/prod
canonicalVersion: HMAC-REQUEST/ROLLOUT-V1

rolloutGeneration: 129
rolloutState: CANARY
canaryCohorts:
  - vn-prod/api-checkout
  - sg-prod/low-risk-batch
enabledKeyForNewSigning: kid_checkout_v8

serverCompatibility:
  oldKey: ACTIVE
  newKey: ACTIVE

gates:
  requireAllRegionsVerifyNewKey: true
  requireAuthenticatedAdoptionEvidence: true
  requireNoBusinessDuplicateEffect: true
  requireRevocationSloHealthy: true

rollback:
  permittedOnlyWhenOldKeyNotCompromised: true
  requireOperatorApproval: true
  rejectUnknownProfileGeneration: true
```

The rollout record contains no S7/S8, plaintext DEKs, or vault access tokens. `enabledKeyForNewSigning` applies only to **targeted cohorts** and cannot force all clients to adopt the new key merely via metadata on HTTP business traffic.

### 14.2 Operator runbook

**Before starting:**

- Confirm owners and secure channels to issue v8; run staging/prod checks with test-only vectors and gateway simulation.
- Check key states, expiry, service audience, algorithm, signature encoding, and clock synchronization.
- Inventory all cohorts: batch/offline/DR, rollback paths, config revisions, secret delivery.
- Verify cache invalidation/nonce store/idempotency service and alert budgets.
- Set a **hard deadline** to revoke v7; never maintain two active secrets indefinitely unless explicitly authorized by policy.

**During canary/ramp:**

- Install the trusted config generation; track **HMAC-verified** v8 requests, not merely client-claimed keyIds.
- Cover at least one full business cycle or approved synthetic probes for idle workloads.
- On HMAC mismatches, inspect keyId+secret config snapshots, canonical bytes, gateway rewrites, and KMS metadata—**never** disable signature verification.
- If timeouts/503s rise, assess unknown business outcomes and idempotency; never let retries create new intents.

**At cutover:**

- Stop generating v7 signing attempts across all operationally controlled cohorts.
- Wait out evidence for in-flight requests/buffers and contract replay TTLs.
- Move v7 to `VERIFY_ONLY` only once no legitimate active signers remain; the deadline must be finite.
- Revoke v7, recheck all regions/gateways, and purge S7 from runtimes/images/secret stores per retention.
- Audit coverage and incident gaps.

### 14.3 Evidence to declare “rollout complete”

A completion record should include:

```text
clientId / audience / primary new keyId
server registry version and status by region
client config generation(s) installed by cohort
last authenticated v7 usage and coverage of idle workloads
first authenticated v8 usage per cohort
HMAC mismatch, timestamp/nonce, 401/403, key-unavailable rates
business idempotency duplicate-effect count
old key VERIFY_ONLY/REVOKED decision timestamp + revision
revocation propagation SLO evidence
secret cleanup / DR rotation evidence
approver and incident contact
```

Do not assume **“zero v7 requests in the past 10 minutes”** suffices when a cron job runs only on weekends. For devices unable to upgrade, decide explicitly on re-enrollment/expiration/traffic denial; never leave a weak key active forever for unknown clients.

## 15. Incidents: when to roll back vs. when to emergency revoke?

### 15.1 Configuration rollback on technical failure without compromise

Suppose 5% of clients switch to v8 and hit a JSON serialization mismatch. The v8 key/secret remains safe, the server is ready, and v7 is still `ACTIVE`. You can:

1. Pause the wave and halt further canary expansion.
2. Diagnose the canonical mismatch against golden vectors without logging sensitive bodies/secrets.
3. If rollback is permitted, publish **trusted config generation 130** re-selecting signing profile v7 for the affected cohort.
4. Confirm v7 is still **valid** and uncompromised; never reopen a revoked credential.
5. Retry network requests using the **stable signed idempotency key** and a new nonce; never spin up a fresh payment intent.
6. Fix the SDK, test, and re-canary v8 under a higher generation.
7. Audit the reason/owner, key revision, business effects, and failed request counts.

**Config generation rollback** differs from “rolling back key registry state”. If v7 already moved to `VERIFY_ONLY` under a one-way policy disallowing re-activation, never force `REVOKED→ACTIVE`; use an approved recovery path such as issuing **key v9** or a separate approved migration. Never promise rollback is always possible at every stage.

### 15.2 Emergency revoke if v7 is exposed

If an attacker is found to know S7:

- Revoke v7 **per security incident policy**, regardless of canary state; the old secret is no longer trustworthy.
- Ensure all verifiers and gateways stop accepting v7 within the revocation SLO; if unconfirmed, temporarily quarantine affected traffic.
- Issue S8 or v9 **independently randomly** via a secure channel to the exact owner; never copy a compromised secret.
- Never keep verify-only grace for v7 just for lagging clients, because an attacker with S7 can forge fresh timestamps/nonces and MACs.
- Notify client owners to update; restrict business requests until they hold the new key.
- Investigate secret exposure: code/logs/backups/heap dumps, secret manager permissions, and caches.
- Audit requests passing HMAC before/during the incident, authorization violations, and business side effects; “valid MAC” no longer proves the legitimate owner sent the request once the secret leaked.

### 15.3 Emergency revoke if brand-new v8 is exposed

An incomplete rollout can suffer compromise of the **new** key. Do not simply roll back to v7 if v7 was already revoked or also compromised. Consider **issuing v9 and restricting traffic** while revoking v8; never assume “S8 is brand new so it must be safe”. Base decisions on exposure scope, trusted issuer/IAM, and the incident response plan.

### 15.4 Outages never authorize skipping HMAC

If the key registry or KMS has not propagated v8, the server may temporarily be unable to verify. **Fail closed**; never accept empty signatures, default keys, try-all-secrets, or disable nonces during downtime. Fix via **server readiness before client**, valid caches with bounded freshness, and conditional rollback—not by bypassing authentication.

## 16. End-to-end test matrix for Client rollout

A thorough test suite requires **two genuinely distinct secrets** S7/S8, two key IDs, the same authenticated client, multiple cohorts, clock injection, and controlled DB/Redis/KMS failures. Java unit tests for the signer check atomic config; integration tests need real ingress/gateway/key registry/caches. For side effects, count **business commits/provider effects**, not just HTTP responses.

| Case | Scenario | Expected outcome |
| --- | --- | --- |
| L01 | Key v8 still `STAGED`, client sends v8 signature. | Reject; never auto-activate from header. |
| L02 | Server activates v8 before client receives S8. | v7 requests still pass; no legitimate v8 traffic yet. |
| L03 | Client signs v8 before region B has v8 metadata. | Region B rejects; gate blocks rolling out to B. |
| L04 | v7/v8 both `ACTIVE` in canary, both MACs valid. | Verifies by exact key ID/secret, same client principal. |
| L05 | v7 key ID with secret S8. | MAC fails; never probe S7/S8. |
| L06 | v8 key ID with secret S7. | MAC fails; no fallback to old key. |
| L07 | S7 and S8 accidentally share identical raw bytes. | Provisioning/review catches secret reuse; reissue. |
| L08 | Two keys for same client, different `audience`. | Reject key for wrong audience even with valid HMAC. |
| L09 | v8 key metadata has different `canonicalVersion` from endpoint. | Reject or route to explicit version migration; never guess. |
| L10 | Client sends `X-HMAC-Algorithm=HmacSHA1`. | Never override pinned `HmacSHA256`; reject unsupported header. |
| L11 | Key ID contains invalid whitespace/CRLF/Unicode. | Strict ingress/parser rejects. |
| L12 | Duplicate `X-HMAC-Key-Id` headers with different casing. | Reject before framework picks first/last. |
| L13 | Duplicate signed `Idempotency-Key` values. | Reject ambiguous request; never cache by arbitrary choice. |
| L14 | v7 marked `VERIFY_ONLY` by server post-cutover. | Verifies during grace if policy/time/nonce pass. |
| L15 | Client still emits new v7 attempts while v7 `VERIFY_ONLY`. | Telemetry/test flags noncompliant cohort; never treat as pre-cutover proof. |
| L16 | v7 `REVOKED`, MAC valid and timestamp fresh. | Reject; never revive via timestamp. |
| L17 | v7 expired at `verifyUntil`. | Reject at exclusive boundary regardless of valid MAC. |
| L18 | Offline client reappears after v7 revocation. | Reject old key; require re-enrollment, never re-enable revoked key. |
| L19 | DR standby uses config generation 128 and S7. | Inventory/probe catches before revoke; update or policy deny. |
| L20 | Batch worker running every 48 hours not upgraded. | Never treat 30 minutes without v7 usage as rollout complete. |
| L21 | Region A gets v8 config/key, region B does not. | Full ingress-path gate blocks cohort expansion. |
| L22 | Key v8 `secretRef` KMS permission denied in region B. | Fail-closed, alert; never use S7 as secret for v8. |
| L23 | Region B registry cache keeps v7 `ACTIVE` after revoke. | Recheck/freshness SLO blocks stale acceptance. |
| L24 | Rotation worker writes `ACTIVE` from stale rev after `REVOKED`. | CAS/revision/state machine blocks revival. |
| L25 | Client config generation 129 arrives before 128 due to reordering. | Older config 128 rejected from install. |
| L26 | Client installs trusted generation 130 rolling back to valid v7. | Atomic switch; every attempt uses one consistent profile. |
| L27 | Untrusted HTTP 401 includes hint `X-Use-Old-Key`. | SDK never auto-switches keys; only control plane may. |
| L28 | 401 caused by wrong v8 HMAC. | Never blind-retry with v7; debug canonical/secret. |
| L29 | 403 insufficient permissions after rotation. | Rotation grants no privileges; authorization denies. |
| L30 | Key v8 MAC valid while client disabled. | Reject; never create authenticated principal. |
| L31 | Signing threads run concurrently with v7→v8 config switch. | Every request uses pure v7+S7 or v8+S8, zero mixing. |
| L32 | `X-HMAC-Key-Id` header altered after signer returns. | MAC mismatch; never accepted. |
| L33 | Body re-serialized with altered whitespace between signing and HTTP send. | SHA-256/HMAC mismatch; require frozen bytes. |
| L34 | Timestamp/nonce reused across retries. | Atomic nonce store blocks replay per scope. |
| L35 | Nonce N used with v7 then v8 for same client. | Duplicate in client+audience replay domain; reject. |
| L36 | Two distinct clients in same tenant randomly generate same nonce. | No cross-blocking if namespaced by client ID. |
| L37 | Nonce store timeout/unknown outcome. | Fail-closed; never fall back to local JVM Map. |
| L38 | Nonce TTL 300s with window `[-300,+30]`. | Test exposes gap; configure TTL for error model. |
| L39 | Multi-region independent Redis stores reserve N concurrently. | Integration test catches double admission; enforce consistency. |
| L40 | Network timeout after v7 payment commit; client retries v8 with same `I`. | Return prior result after current authz; no double-charge. |
| L41 | v8 retry generates a new `Idempotency-Key` due to SDK bug. | Test catches duplicate business intent/effect; fix SDK. |
| L42 | v8 retry reuses `I` but alters JSON body. | Fingerprint conflict; reject second payload. |
| L43 | Idempotency namespace includes `keyId`. | Test catches v7/v8 creating two owners; fix scope. |
| L44 | Payment provider response lost after external charge. | Reconcile/provider idempotency; never issue blind second charge. |
| L45 | Two fresh v7/v8 attempts hit two replicas concurrently for same intent. | Unique claim/transaction permits at most one business effect. |
| L46 | Client 503 retry storm during canary. | Bounded backoff+jitter, rate limits, no signing bypass. |
| L47 | HTTP/2 `:path` normalized by gateway after signing. | Canonical mismatch/reject; never probe decoded URI. |
| L48 | Proxy mutates `Content-Type` adding charset. | Signed header mismatch; test actual path. |
| L49 | Gateway gzips/decompresses body outside ROLLOUT-V1. | Reject transform or version contract; never drop body hash. |
| L50 | Client auto-redirects POST to another host after signing. | Never forward signature; `Redirect.NEVER` or re-sign per policy. |
| L51 | Client sends forged `X-Verified-Principal`. | Strip/overwrite at gateway; backend trusts only verified context. |
| L52 | Staging key ID used on production request. | Reject cross-environment audience. |
| L53 | v8 key issued to right client, signs for out-of-grant tenant. | HMAC may pass; current authorization denies. |
| L54 | Dashboard counts raw `keyId` before HMAC verification for adoption. | Test catches fake adoption inflated by attackers. |
| L55 | Canary sees zero verified v7 events while batch idles for 2 days. | Do not decommission without sufficient workload coverage. |
| L56 | Key v7 leaked during overlap. | Emergency revoke immediately without waiting for grace/canary end. |
| L57 | Key v8 leaked while v7 is also revoked. | Never roll back to revoked key; need v9/re-enrollment. |
| L58 | Rollback permission on v7 expired, client still tries signing S7. | Reject; runbook moves to new key or pauses business. |
| L59 | Rewrap KMS KEK while S7 remains leaked on client. | Does not count as HMAC secret rotation; revoke/reissue. |
| L60 | Clone S7 into S8 with a new keyId. | Security test blocks material reuse; issue independent secret. |
| L61 | Backup restore resurrects REVOKED key v7. | Reconcile revocation log/status before admitting traffic. |
| L62 | Key v8 config applied while secret handle unavailable. | Fail-closed, pause wave; never sign with empty/default key. |
| L63 | Plaintext S7 cached on client after v7 retirement. | Cleanup/revocation test; limit heap dumps and local secret caches. |
| L64 | Post-reload clock drift pushes timestamp +60s past server. | Reject freshness, raise health alert; never auto-widen window. |
| L65 | Verify-only grace extended indefinitely for unknown client. | Policy gate flags risk; choose re-enrollment/deny instead of infinite. |
| L66 | Independent golden vectors in Java/Go/Node clients for S7 and S8. | Each key yields exact 13-line canonical/HMAC tag, signed keyId matches. |
| L67 | Synthetic v8 test passes in A while B lacks KMS grant. | All-region readiness gate fails; canary stays closed. |
| L68 | Server returns cached payment before HMAC/replay/authorization. | Test catches data exposure; never bypass pipeline. |
| L69 | Cohort rolls back via new generation while 100 threads sign. | Zero mixed-profile attempts; every business intent keeps `I`. |
| L70 | Key revoked mid-large-upload with old signed timestamp. | Current key/client recheck before admission rejects. |

### 16.1 What data do golden vectors need?

To test rollout, each fixture needs **two distinct test-only materials**:

```text
Registered client:
    clientId              = cli_checkout_42
    principalId           = service:merchant-42-checkout
    audience              = payments-api/prod
    activeCanonical       = HMAC-REQUEST/ROLLOUT-V1

Credential v7:
    keyId                 = kid_checkout_v7
    secretBytes           = exact_test_only_S7
    metadata              = ACTIVE, valid verify window

Credential v8:
    keyId                 = kid_checkout_v8
    secretBytes           = exact_test_only_S8, different from S7
    metadata              = ACTIVE, valid verify window

HTTP business intent:
    method                = POST
    rawTarget             = /v1/payments?mode=instant
    contentType           = application/json
    idempotencyKey        = pay-intent-2026-00017
    body                  = exact UTF8 JSON bytes, no terminal LF

Attempt v7:
    timestamp             = fixed test epoch seconds
    nonce                 = exact test nonce N7
    canonical             = 13 exact UTF8 LF lines, no trailing LF
    expectedTag           = HMAC_SHA256(S7, canonical)
    expectedBase64        = paddedBase64(expectedTag)

Attempt v8:
    timestamp             = another fixed test epoch seconds
    nonce                 = different test nonce N8
    canonical             = 13 exact UTF8 LF lines, no trailing LF
    expectedTag           = HMAC_SHA256(S8, canonical)
    expectedBase64        = paddedBase64(expectedTag)

Expected business:
    authenticatedPrincipal = same principal for both keys
    replayDomain           = same clientId + audience
    idempotencyDomain      = same clientId + audience + intentKey
```

This is a **fixture template**, not specific precomputed tag numbers. The test suite should contain **independently computed** expected secret/digest/canonical/HMAC bytes, preventing client and server from sharing a buggy canonical builder that passes self-consistent tests. Run through the actual HTTP ingress/proxy rather than only calling internal Java methods.

### 16.2 Concurrency testing and failure injection

A useful simulated workload:

```text
Setup:
  profile p7 loaded, config generation 128
  server accepts v7 and v8 under same client
  test-only secrets S7 != S8
  100 concurrent signing workers with stable business intents

Action:
  security config channel publishes generation 129
  atomically install p8
  inject HTTP delays, timeouts and proxy retry
  inject region B registry lag, Redis failover and client crash

Assertions:
  every individual request uses a coherent keyId+secret snapshot
  valid MAC never requires scanning every secret
  same signed nonce never admitted twice in replay domain
  retry with fresh nonce across keys preserves idempotency intent
  no second business commit for same intent
  no revoked key accepted after authoritative decision deadline
  unauthorized tenant never gets a payment effect
  unknown backend outcome never triggers a second external charge
```

Unit tests with `AtomicReference` prove profiles are not mixed within one process, but **do not prove** KMS distribution, key registry consistency, or “exactly-once” at external providers. Add integration tests with production-like storage/HTTP gateways and active fault injection.

## 17. Case study: 95% v8 rollout success yet duplicate payments occur

A company has three cohorts:

```text
Cohort A: online checkout API, 120 replicas, 24/7
Cohort B: batch settlement, 20 workers, runs every 36 hours
Cohort C: partner offline connector, syncs weekly
```

The HMAC server uses raw target/body digest, timestamp ±window, and a Redis nonce store. The team issues `kid_checkout_v8` for the same client, loads v8 into region A's key registry, and starts rolling out client A. Metrics show **95% of requests declaring keyId v8**, so the team announces “almost completely migrated”. Then:

1. Region B lacks v8 metadata/key material due to a missing KMS grant.
2. SDK on several instances updates `keyId=v8` while retaining `secret=S7` because the two config fields reload separately.
3. A client retries a timed-out payment post-commit; middleware generates a **new `Idempotency-Key`** whenever the key profile changes.
4. Batch cohort B still signs v7; the team switches v7 to `VERIFY_ONLY` before B's next scheduled run.
5. Partner cohort C still embeds S7 inside an old local image; the team lacks inventory/owner tracking.
6. Region B's gateway rewrites queries and compresses bodies on some requests.
7. Key v7 leaks in a partner log, yet the team keeps verify-only grace “to prevent errors”.
8. The dashboard counts **raw `keyId` before HMAC**, allowing attackers spoofing key v8 to make adoption look higher.

Outcome: several clients get 401s from wrong secrets/unknown keys, batch jobs break, and two payment intents are created from one retry because the idempotency key changed.

### 17.1 Diagnose by layer, never patch via signature fallback

| Symptom | Root cause to check | Right fix |
| --- | --- | --- |
| v8 MAC fails on some instances | Key ID v8 paired with secret S7, or canonical mismatch | Atomic signing profile; test keyId+secret consistency; freeze bytes. |
| v8 fails only in region B | Registry/KMS permission, missing metadata/replication | Server-first / all-region readiness; pause v8 cohort until B is ready. |
| v8 rate “95%” yet v7 clients remain | Dashboard reads unverified claims; batch/offline lack coverage | Use authenticated cohort evidence and workload-cycle inventory. |
| Duplicate payment after timeout/cutover | Idempotency key changes with key profile | Signed stable intent key + durable dedup independent of keyId. |
| Batch running v7 fails after `VERIFY_ONLY` | Old signing cohort still active | Never move old key to verify-only before active signers complete cutover. |
| Gateway produces different canonical | Rewrites raw URI/`Content-Type`/body | Pin trust boundary; integration-test; never fall back across canonical variants. |
| v7 secret leaked yet verify grace kept | Credential compromise | Emergency revoke v7, drop grace, issue fresh material. |
| Old config revives from DR/partner | Missing inventory and config revision enforcement | Re-enrollment, deny old key post-revoke, audit cleanup. |

### 17.2 Remediation plan

**Containment phase:**

1. Pause waves and disable any auto-fallback v8→v7 paths.
2. Since S7 leaked, **revoke v7** per incident policy and verify every region rejects it.
3. Block payment side effects from clients lacking valid keys; never disable HMAC/nonces.
4. Reconcile double-committed payment intents, inspect provider transactions/callbacks, and handle the business incident.
5. Audit IAM/secret delivery/log leaks for S8 as well; if S8 is suspected exposed, rotate onward to v9.

**Engineering remediation phase:**

1. Publish a new trusted config generation with **atomic `(keyId, secret handle)`** and a dedicated rollback gate.
2. Fix Redis nonce scope across key versions with TTL covering freshness; fail-closed multi-region.
3. Keep the idempotency key fixed across HMAC attempts; fingerprint excludes keyId/timestamp/nonce.
4. Ensure v8 metadata/secret/KMS grants/caches are ready across all regions before reopening canary.
5. Preserve raw URI/headers/body at the gateway or verify pre-transform; block duplicate headers.
6. Measure adoption strictly via **actual HMAC-verified usage** per cohort, never self-claimed keyIds.
7. Add offline/DR inventory; never wait indefinitely for a revoked v7 key.
8. Check current authorization on actual tenant/resource after verifying v8, including cached idempotency responses.

**Validation phase:**

- Test concurrent config switches, region outages, Redis failover, and HTTP/2 gateway rewrites.
- Verify zero unauthorized business side effects or double payments during v7→v8 retries.
- Audit v7/v8 states/revisions, last verified usage, and retention cleanup.
- Declare rollout complete only upon full cohort coverage and revocation SLO—never from an unverified request percentage.

## 18. Applied exercises and summary

### Exercise 1 — Ordering deployment steps

You have these operations:

```text
A. Revoke v7.
B. Test v8 verified across all regions.
C. Provision independent S8 and stage v8 as STAGED in registry.
D. Activate v8 server-side.
E. Securely distribute v8 profile to authorized clients.
F. Canary and progressive rollout.
G. Switch all new signing attempts to v8.
H. Wait for proof of no remaining legitimate v7 signers, drain in-flight.
I. Set v7 VERIFY_ONLY for a finite window (if old key not compromised).
```

**A sound ordering:** C → D → B → E → F → G → H → I → A. S8 may be distributed earlier if server and client strictly enforce **never signing v8 before the server is ready**. In a v7 compromise incident, **A takes priority** per incident response without waiting for H/I.

### Exercise 2 — Distinguishing valid rollback from downgrade

A client already on v8 receives 401s because region B's key registry is out. You can:

- Fix server readiness/IAM, pause new waves, and retry when safe.
- If v7 **is uncompromised and still ACTIVE**, roll back selection via an integrity-checked, approved config generation.
- **Never** let the SDK try v8 then v7 sequentially on 401 and accept whichever MAC passes.
- **Never** re-activate v7 if already `REVOKED`; issue a new key if recovery is needed.

Explain how each option differs in **trust and auditability**.

### Exercise 3 — Writing concurrency tests

Using `ClientRolloutSignerV1`, configure p7 then p8, generate 1,000 attempts across multiple threads, and swap the profile once mid-signing. With an independent verifier holding test-only S7/S8, assert:

```text
for each attempt:
    if keyId == v7: full HMAC verifies only with S7
    if keyId == v8: full HMAC verifies only with S8

    signed timestamp and nonce are in canonical bytes
    HTTP header values match canonical values
    BodyPublishers send exact frozen body bytes

across retries for same business intent:
    Idempotency-Key is unchanged
    nonce is freshly generated for each signing attempt
    two key versions do not create two business effects
```

Tests must not assume 1,000 random nonces **prove collision probability is zero**; 128-bit collision probability is tiny under a proper CSPRNG, yet replay enforcement ultimately depends on the **atomic nonce store**.

### 18.1 Self-check questions

1. Why is changing `secretRef` of key ID v7 to S8 not a good key rotation?
2. Is Key ID proof of the client, or a selector used before HMAC verification?
3. Why must the server support the new key **before** a cohort starts signing with it?
4. Can two `ACTIVE` credentials exist for the same client during canary? What explicit policy is needed?
5. How does `VERIFY_ONLY` differ from `ACTIVE` and `REVOKED`? Does it prove a request was signed before cutover?
6. Why can't a batch client running every 48 hours be confirmed upgraded from 30 minutes of metrics?
7. Which key should the server use when a request declares `kid_checkout_v8` while its MAC was computed with S7?
8. Why is sequentially trying secrets v7 then v8 to “save” a request an anti-pattern?
9. Which client config fields must update **atomically** to prevent mixing key ID and secret?
10. What does Java's `AtomicReference` guarantee, and what must still be guaranteed by the trusted distribution channel?
11. Why is a fresh 128-bit nonce generated for every signed attempt, including retries after rotation?
12. In ROLLOUT-V1, are `keyId` and `Idempotency-Key` signed inside the canonical string?
13. Which fields should two attempts (v7 and v8) for the same business intent share?
14. Why should the idempotency scope exclude key ID if the goal is preventing double payments during rotation?
15. Why must a v7 signed request replayed within the freshness window be rejected even while the server still accepts v7 during overlap?
16. What property does nonce scope `(clientId, audience, nonce)` provide during rotation?
17. If v7 is exposed, should verify-only grace be kept to avoid downtime?
18. What should a client do upon receiving a 401 with v8: auto-retry v7, or report error/diagnose/controlled rollback?
19. Why can primary selection roll back to v7 **before** v7 is revoked, whereas v7 must never be revived after revocation?
20. How can adoption metrics derived from raw `X-HMAC-Key-Id` be manipulated by an attacker?
21. What conditions are required to declare server readiness across **all regions**?
22. How can a gateway alter raw URI/body causing MAC failures after rollout?
23. Does verifying HMAC at the gateway automatically grant backend resource access?
24. When a key is revoked midway through a 500 MB upload, which current-status check point matters?
25. When the Redis nonce store times out, can we “temporarily waive” it to protect availability?
26. If a client loses the response after a v7 payment commit and retries with v8, how must the server recover the outcome?
27. Why does rewrapping a KMS KEK fail to remediate an HMAC secret S7 leaked from a partner?
28. Which artifacts must be retained in audit logs to prove rollout completion per client/cohort?
29. Why must HMAC golden vectors for v7/v8 be computed by an independent implementation?
30. If a DR standby still holds S7 post-revocation, what is the safe option for that workload?

**Takeaway:** **Client rollout during key rotation** is an **evidence-driven, per-cohort credential distribution and cutover workflow**, not merely swapping a secret on the server. **Provision an independent new secret + new key ID**, enable server verification in all regions first, deliver secrets over a trusted channel, canary/ramp on **HMAC-verified** telemetry, and only then cut over/drain/revoke the old key. Each signed attempt must capture **an atomic signing profile (keyId+secret)**, sign canonical method/raw URI/headers/body plus keyId/timestamp/nonce, and use a fresh nonce; when retrying the same business intent, preserve the signed **`Idempotency-Key`** across key versions. Overlap and rollback are valid only while the old key remains safe/eligible; **never revive compromised/revoked keys** for availability. Proxies/gateways, key registries/KMS, multi-region nonce stores, revocation caches, and authorization on actual resources must all remain **fail-closed** and be tested end-to-end.
