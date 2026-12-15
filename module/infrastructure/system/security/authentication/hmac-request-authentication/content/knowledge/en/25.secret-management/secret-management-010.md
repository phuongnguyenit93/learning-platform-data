# Auditing Secret Access in HMAC HTTP Request Authentication Systems

> **Chapter:** Secret management  
> **Topic:** Audit secret access  
> **Module scope:** `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` — Designing HTTP request authentication using HMAC with a shared secret and a canonical request protecting method, URI, headers, or body; signature verification, replay protection via timestamp/nonce, key rotation management, proxy/gateway testing, and distinguishing authentication from authorization.

## 1. What Is Auditing Secret Access and Why Is It Needed?

In HMAC request authentication, the **shared secret** is the confidential value that both the requesting client and verifying server can use to compute HMAC tags. If an attacker obtains the secret, they can **craft new requests** with fresh timestamps and nonces, compute valid HMACs, and submit requests as a legitimate credential holder. Therefore, the system must know **who can retrieve secrets, who retrieved them, which version, via which path, when, and with what outcome**.

**Auditing secret access** means recording a security trail of actions that access, manage, or use secrets, such as:

- A workload calling Secret Manager to read a **plaintext shared secret**.
- A workload calling KMS `Decrypt`/`Unwrap` to extract key material from an encrypted blob.
- An application reading **key metadata** (owner/state/secret version) without reading plaintext.
- A verifier using a secret **already cached** in RAM to compute an HMAC.
- IAM/KMS denying a secret read due to missing permissions.
- Operators executing break-glass access, or automation rotating/revoking keys.
- Credential material being exported/backed up/restored, or a secret version being destroyed.
- Audit sinks failing, queues lagging, or logs shipping to long-term forensic storage.

Audits must answer: **who is the actor**, **which target/version**, **what operation and purpose**, **what decision/outcome**, **server time and correlation**, **whether the event originated from platform or application**, and **whether records are stored durably and tamper-evidently**.

**Auditing does not replace IAM or HMAC checks.** A `SECRET_READ_ALLOWED` log only states an operation was permitted; it does not prove a specific HTTP request matched its MAC. Conversely, a valid HMAC request does not prove who directly called Secret Manager.

### 1.1. Example of Two Very Different Identities

~~~text
Client merchant-17
  -> sends signed POST /v1/orders?mode=commit
     Authorization: HMAC-SHA256 client_id="merchant-17",
                    key_id="k-2026-11", signature="..."
     X-Timestamp: 1795824000
     X-Nonce: b75sZVQmhTBcfnX-bNbGqw
  -> API Gateway
  -> HMAC Verifier running with identity svc-hmac-verifier-prod
        |
        +-- Lookup key record by audience/client/key ID
        +-- Secret Manager GetSecretValue (cache miss)
        |     actorPrincipal=svc-hmac-verifier-prod
        |     targetSecretVersion=secret-record-17/v7
        +-- Compute HMAC-SHA256
        +-- Check signed timestamp, atomic nonce reserve
        +-- Authenticated principal=merchant-17
  -> Authorization: is merchant-17 permitted action/resource?
~~~

The **Secret Manager access** event has actor **workload `svc-hmac-verifier-prod`**, never automatically `merchant-17`. The merchant is only an **HMAC client** claimed in the request prior to MAC matching, while `verifiedClientId=merchant-17` is established only after authentication. Even a request with a bad MAC can cause the verifier to **read the candidate secret to test the MAC**; the Secret Manager access event is still a genuine workload event.

Conversely, many HMAC requests can reuse the same **cached** secret without triggering new Secret Manager API calls; platform logs do not count every in-process secret usage.

### 1.2. Distinct Audit Layers

| Layer | Question | What cannot be concluded from this layer alone |
|---|---|---|
| **Secret access audit** | Which workload/human read, unwrapped, or managed secrets? | How many valid signed HTTP requests succeeded |
| **HMAC authentication audit** | Which messages passed MAC/freshness/nonce? | Who called Secret Manager or holds business permissions |
| **Authorization audit** | Which principal was permitted which action/resource/tenant? | Whether the business transaction actually committed |
| **Business ledger** | Which side effects were durably recorded? | Whether anyone read secrets in the background |
| **Metrics/telemetry** | Latency, cache hits, Secret Manager error/rate counts? | Complete tamper-evident audit evidence |
| **Key lifecycle audit** | Who rotated/revoked/granted secret access? | Whether all secret copies in RAM were erased |

HMAC is a MAC mechanism using a **shared secret**: both sender and verifier/key custodian can compute tags. **Never describe HMAC audits as absolute non-repudiation** like asymmetric digital signatures.

### 1.3. Learning Objectives

After this lesson, learners can:

1. Classify **plaintext reads**, metadata lookups, KMS decrypts, cache hits, and key management operations.
2. Distinguish the **secret-access actor** (workload/human) from the **HMAC client principal**.
3. Design audit schemas with provenance, actor, secret record/version, purpose, stage, outcome, and trusted correlation.
4. Enforce IAM least privilege, audience/tenant isolation, separation of duties, and break-glass controls.
5. Record cache usage / secret leases without misrepresenting them as Secret Manager API calls.
6. Track rotation/revocation and handle stale caches, policy versions, and KMS failures.
7. Avoid logging plaintext, raw `Authorization`, full HMAC tags, secret-derived material, and PII.
8. Implement a Java 17 HMAC demo featuring secret access audits, caching, key policies, timestamps/nonces, and tests.
9. Test audit sink outages, multi-node setups, gateway rewrites, key compromise, and revoked-key traffic.
10. Articulate log-integrity limits, attribution boundaries, and when reconciliation is required.

## 2. Secret Inventory: Distinguishing Metadata, Material, and Versions

### 2.1. Illustrative Key Record

~~~text
Trusted HMAC key metadata:
  audience             = orders-api-production
  clientId             = merchant-17
  publicKeyId           = k-2026-11
  immutableRecordId    = key-record-017
  secretVersionId      = v7
  keyState             = ACTIVE
  verifyUntilEpochSec  = server-managed deadline (if needed)
  allowedPurpose       = HMAC_VERIFY
  secretLocator        = opaque provider reference

Sensitive material:
  hmacSharedSecret     = 32 random bytes (NEVER put in audit)
~~~

`publicKeyId` here is merely the **key identifier in the HMAC protocol**, not an asymmetric public key. Secret material is the bytes passed as the key to `javax.crypto.Mac`.

A **KMS wrapping key** may encrypt/decrypt an encrypted HMAC-secret blob; it is **distinct from the HMAC shared secret**. Audits must separate `kmsWrappingKeyId`, `hmacCredentialKeyId`, and `secretVersionId`. Collapsing all three into a single `keyId` field corrupts investigations when keys rotate independently.

### 2.2. Each Access Type Carries Distinct Meaning

| Operation | Is plaintext returned? | Expected audit trail |
|---|---|---|
| Lookup key metadata | Not necessarily | Lookup outcome, audience, key state |
| Read key version/state | No | Metadata-access event if required |
| `GetSecretValue` | **Yes** | Material read + actor, resource version, outcome |
| KMS `Decrypt` / `Unwrap` | **Possibly** | KMS operation, wrapping key, context, actor |
| In-process cache hit | Returns secret already in RAM | **Application `CACHE_USE`**; never pretend it's a new platform read |
| HMAC `Mac.init`/`doFinal` | Uses key in-process | Request authentication outcome; never log key |
| Rotate/revoke/version change | Alters policy or material | Management actor, target, prior/new state |
| Secret access denied | No | Actor, target, policy decision, reason category |
| Break-glass access | Possibly | MFA/approval/ticket, alert, emergency scope |
| Export/backup/restore | Possibly | High-risk operation, protected backup, actor |
| Delete/destroy version | Returns no plaintext yet high impact | Destructive control-plane event |

**Never equate Secret Manager read counts with authenticated request counts.** One process can use a cache for thousands of MAC computations; a warm-up fetch may happen with zero incoming requests.

### 2.3. Paths That Can Touch Plaintext

~~~text
Production verifier -> Secret Manager / KMS
Production verifier -> protected in-memory cache
Provisioning service -> secret creation / one-time client delivery
Rotation controller -> new version creation + cutover
Operations -> break-glass guarded read
Backup/restore -> encrypted secret snapshot or sensitive restore path
Debug tooling -> SHOULD NOT dump bytes
Logs and crash dumps -> SHOULD NOT expose process memory secrets
~~~

Inventory both **direct paths** and **side paths**: environment variables, mounted files, container secrets, JVM heap dumps, debuggers, APM/exception capture, build/CI logs, and backups. Enabling provider audits does not prevent plaintext already copied out of the provider from leaking.

### 2.4. Namespace and Ownership

| Metadata | Rule |
|---|---|
| `audience` | Service-controlled value, never taken from self-asserted HTTP `Host` |
| `clientId` | Key owner in trusted store |
| `keyId` | Selector from signed request; lookup must verify owner |
| `immutableRecordId` | Opaque ID, never reused when changing secrets |
| `versionId` | Mandatory to identify exact key material version in audits |
| `environment` / `region` | Prod/staging never share read permissions |
| `accessPolicyVersion` | Explains why access was allowed or denied |
| `allowedPurpose` | `HMAC_VERIFY`/`ROTATE`/`PROVISION` have distinct permissions |
| `verifyUntil` / `revokedAt` | Server-owned time, never taken from client timestamps |
| `retentionPolicyId` | Serves forensics/compliance, independent of nonce TTL |

## 3. Who Has Permission to Read Secrets?

### 3.1. Workload IAM Principal Differs from HTTP Client ID

An external request may declare:

~~~http
Authorization: HMAC-SHA256 client_id="merchant-17", key_id="k-2026-11", signature="..."
~~~

Meanwhile the Secret Manager API call records:

~~~text
actorId=svc-hmac-verifier-prod
operation=GetSecretValue
target=secret-record-017/v7
iamDecision=ALLOW
~~~

If an audit says `merchant-17 accessed secret-record-017` from the provider event, that identifies **the wrong actor**. Merchants normally lack permission to call the server's Secret Manager. You may record `associatedRequestClientClaim=merchant-17` for correlation, marked **UNVERIFIED** before MAC matching, and never alter the actor of the provider event.

Typical actors:

- `WORKLOAD`: verifier running under a specific workload identity.
- `AUTOMATION`: rotation controller, provisioning service.
- `HUMAN`: operator with SSO/MFA accessing via approved paths.
- `BREAK_GLASS`: human/service using time-limited emergency privileges.
- `DELEGATED`: on-behalf-of actor only when the delegation/trust chain is verified.

Never trust `X-Forwarded-For`, `User-Agent`, or `X-Verified-Client` sent by Internet clients to determine who called Secret Manager.

### 3.2. Least Privilege and Separation of Duties

A reasonable policy for a production verifier:

~~~text
Actor: svc-hmac-verifier-prod
Allow:
  read HMAC_VERIFY secret versions
  only environment=production
  only audience=orders-api-production
  only approved resource paths/roles

Deny:
  read unrelated tenants/audiences without explicit scope
  list/export all organizational secrets
  create/delete/rotate secret versions
  edit IAM policy
  disable/alter audit retention
  read staging secrets without authorized role
~~~

Real policies use IAM resource conditions, workload identity, KMS encryption context, mTLS/service identity, and policy engines. **Never trust a client-sent `purpose=HMAC_VERIFY` header**: purpose must originate from server-controlled code paths and workload permissions.

Separate duties: the verifier fetches secrets only to verify, the rotation service manages versions, audit viewers only read events, audit writers cannot alter history, and break-glass approvers are distinct from executors.

### 3.3. Three Threat Scenarios

**Attacker claims victim's key ID.** An attacker sends `client_id=victim` with a forged MAC. The verifier may actually call Secret Manager to fetch the candidate secret to compute the MAC; the **material read event with actor=verifier workload** is accurate, while `claimedClientId=victim` in request audit remains unverified. Never attribute the read to the victim.

**Compromised workload identity.** A stolen service token reads secrets from an unusual pod/host/region. Platform audits need actor, source, operation, version, status, and policy; pair with workload attestation, rate limiting, and alerts. Missing request correlation does not by itself prove an attack: background warm-ups, key rotations, or maintenance may be legitimate.

**Debug or log leak.** The app serializes `byte[]`/`SecretKeySpec` or `Authorization` headers into traces/logs. Initial Secret Manager access obeyed IAM, yet the secret leaked anyway. Require redaction, linting/reviews, secret scanning, and incident response; never rely solely on Secret Manager audits.

## 4. Event Taxonomy and Audit Schema Design

### 4.1. Distinguishing Events by Operation and Provenance

| Event type | Emitter | Meaning |
|---|---|---|
| `SECRET_MATERIAL_READ_ALLOWED` | Provider/adapter | Plaintext returned per policy |
| `SECRET_MATERIAL_READ_DENIED` | Provider/adapter | Read request denied |
| `SECRET_MATERIAL_READ_ERROR` | Provider/adapter | Provider error/timeout |
| `SECRET_UNWRAP_ALLOWED` | KMS/adapter | Key unwrap/decrypt succeeded |
| `SECRET_CACHE_HIT` | Application | Material served from cache, **not a new provider read** |
| `SECRET_CACHE_MISS` | Application | Not in cache; fetch not yet guaranteed to succeed |
| `SECRET_CACHE_EVICTED` | Application | Entry evicted due to TTL/rotation |
| `SECRET_VERSION_REFRESHED` | Application | Cache loaded exact new version |
| `SECRET_ACCESS_POLICY_DENIED` | IAM/policy | Actor/resource/action disallowed |
| `SECRET_ACCESS_GRANT_CHANGED` | Management | Read access granted/revoked |
| `KEY_ROTATION_STARTED/COMPLETED` | Management | Material/version replacement and rollout |
| `KEY_REVOKED` | Management | Credential no longer accepted for verification |
| `BREAK_GLASS_SECRET_ACCESS` | Guarded control plane | Emergency access with ticket/MFA |
| `HMAC_MAC_VERIFIED` | Verifier | MAC valid; freshness/nonce not yet implied |
| `HMAC_AUTHENTICATED` | Verifier | MAC, timestamp, and nonce all passed |
| `HMAC_AUTHZ_DENIED` | Authorization | Authenticated, yet lacks resource permission |

**Never lump everything under one label `SECRET_ACCESSED`** for reads, cache hits, metadata lookups, and HMAC verification: each serves different investigative questions.

### 4.2. Two JSON Examples with Different Provenance

Platform-origin secret read:

~~~json
{
  "schemaVersion": "hmac-secret-audit-v1",
  "eventId": "platform-0001",
  "occurredAt": "2026-11-28T03:00:00Z",
  "eventType": "SECRET_MATERIAL_READ_ALLOWED",
  "provenance": "SECRET_MANAGER_PLATFORM",
  "actorType": "WORKLOAD",
  "actorId": "svc-hmac-verifier-prod",
  "operation": "GetSecretValue",
  "outcome": "ALLOWED",
  "targetSecretRecordId": "secret-record-017",
  "targetVersionId": "v7",
  "targetAudience": "orders-api-production",
  "purpose": "HMAC_VERIFY",
  "environment": "production",
  "requestCorrelationId": "edge-req-123",
  "policyDecisionId": "access-policy-v5"
}
~~~

Application-origin cache event:

~~~json
{
  "schemaVersion": "hmac-secret-audit-v1",
  "eventId": "app-0002",
  "occurredAt": "2026-11-28T03:00:01Z",
  "eventType": "SECRET_CACHE_HIT",
  "provenance": "APPLICATION",
  "actorType": "WORKLOAD",
  "actorId": "svc-hmac-verifier-prod",
  "operation": "HMAC_VERIFY",
  "outcome": "USED_CACHED_MATERIAL",
  "targetSecretRecordId": "secret-record-017",
  "targetVersionId": "v7",
  "requestCorrelationId": "edge-req-124"
}
~~~

These values are **illustrative**, making no claim of compatibility with a specific provider API. `provenance=APPLICATION` must never be set to `SECRET_MANAGER_PLATFORM` to make events appear “more trustworthy.” Events must carry accurate provenance and matching integrity controls.

### 4.3. Where Each Field Originates

| Field | Source | Trust boundary |
|---|---|---|
| `eventId` | Generated by provider or server | Deduplicate exporter retries |
| `occurredAt` | UTC wall-clock at emitter | Never use client-signed timestamp as event time |
| `ingestedAt` | Audit sink | Measures lag, never replaces `occurredAt` |
| `provenance` | Trusted source connector/config | `PLATFORM` differs from `APPLICATION` |
| `actorId` / `actorType` | Caller's IAM identity | Never take HMAC client ID as Secret Manager actor |
| `operation` / `outcome` | Provider response or code path | Separates read/cache/verify/denied/error |
| `targetSecretRecordId` / `versionId` | Trusted secret inventory | Contains no plaintext secret |
| `targetAudience` | Server config/key metadata | Never trust raw `Host`/`X-Audience` |
| `claimedClientId` / `claimedKeyId` | HTTP request, if needed | **UNVERIFIED** prior to HMAC |
| `verifiedClientId` | Verifier post full authn | Never replaces actor of provider read |
| `requestCorrelationId` | Trusted gateway/edge | May be null on background reads |
| `policyDecisionId` | IAM/access policy | Identifies rule/version |
| `cacheOutcome` | Application cache | Never assume provider emits an event |
| `errorCategory` | Sanitized code | Never serialize exceptions containing secrets |
| `durationNanos` | Monotonic timer | Not an epoch timestamp |

Constrain event fields to **investigative needs**, never dumping full requests. Even raw body hashes can leak information over small domains despite containing no plaintext; never assume SHA-256 of PII is anonymous.

### 4.4. One Request Can Produce Three Actors/Outcomes

~~~text
Event 1: SECRET_MATERIAL_READ_ALLOWED
  actor            = svc-hmac-verifier-prod
  provenance       = SECRET_MANAGER_PLATFORM
  target           = secret-record-017/v7
  requestCorrelation=edge-req-123

Event 2: HMAC_AUTHENTICATED
  claimedClientId  = merchant-17
  verifiedClientId = merchant-17
  verifiedKeyId    = k-2026-11
  requestCorrelation=edge-req-123

Event 3: AUTHORIZATION_DENIED
  principal        = merchant-17 (authenticated)
  resourceOwner    = merchant-42 (read from trusted DB)
  requestCorrelation=edge-req-123
~~~

`SECRET_MATERIAL_READ_ALLOWED` does not guarantee Event 2 passes; `HMAC_AUTHENTICATED` does not grant permission in Event 3.

## 5. Secret Access, HMAC, and Nonce Pipeline

~~~mermaid
sequenceDiagram
    participant C as HMAC Client
    participant G as Gateway
    participant V as HMAC Verifier
    participant M as Key Metadata Store
    participant S as Secret Manager / KMS
    participant N as Shared Nonce Store
    participant L as Audit Sink
    participant B as Authorization
    C->>G: Method/target/headers/body + HMAC
    G->>G: Reject malformed/duplicate fields, edgeRequestId
    G->>V: Signed fields and trusted correlation
    V->>M: Lookup audience/client/keyId
    M-->>V: Key record/state/version
    V->>S: Authorized material read or cache lookup
    S-->>V: Secret material when allowed
    S->>L: Platform material-read event (if fetched)
    V->>L: App secret-use/cache event
    V->>V: Compute HMAC-SHA256, verify tag
    V->>V: Timestamp freshness
    V->>N: Atomic reserve nonce per authenticated client
    N-->>V: Reserved or replay
    V->>L: Terminal request-authentication event
    V->>B: Verified principal only if authn passed
    B->>L: Resource authorization event
~~~

### 5.1. Reference Canonical Signing Contract

In this lesson, an illustrative contract `hmac-secret-audit-v1` has **10 lines**:

| Line | Signed component | Rule |
|---|---|---|
| 1 | Version | `hmac-secret-audit-v1` |
| 2 | Audience | `orders-api-production` |
| 3 | Method | `POST` |
| 4 | Raw target | `/v1/orders?mode=commit` |
| 5 | Content-Type | Canonical `application/json` |
| 6 | Client ID | Claimed selector, bound to key record |
| 7 | Key ID | Selects trusted secret record |
| 8 | Timestamp | Canonical ASCII Unix epoch **seconds** |
| 9 | Nonce | 16-byte CSPRNG / unpadded Base64URL |
| 10 | Body digest | SHA-256 of raw body bytes, lowercase hex |

Joined by **LF (`\n`)**, no trailing LF, UTF-8 encoded. HMAC-SHA-256 produces a **32-byte** tag; unpadded Base64URL encodes to 43 characters. Never sign the raw `Authorization` header carrying the signature itself due to self-reference. Never use `Host` or raw client-supplied `X-Audience` to pick secrets outside policy.

~~~text
hmac-secret-audit-v1
orders-api-production
POST
/v1/orders?mode=commit
application/json
merchant-17
k-2026-11
1795824000
b75sZVQmhTBcfnX-bNbGqw
<sha256-hex-of-raw-request-body>
~~~

The last line is a placeholder. The sample timestamp illustrates syntax and is not automatically fresh at runtime. This contract **differs from** RFC 9421 HTTP Message Signatures.

### 5.2. Key Policy and Safe Ordering

A secure pipeline:

1. HTTP adapter rejects duplicate signed headers, enforces size limits, and preserves raw target/body per contract.
2. Looks up candidate record `(audience, claimedClientId, claimedKeyId)` in the trusted key store.
3. Checks key state against server clock: `ACTIVE`/`VERIFY_ONLY` within validity, `REVOKED` rejected.
4. If the secret is needed, checks workload IAM and fetches the **exact version** from Secret Manager/KMS or valid cache.
5. Emits/ensures audit of **material read/use** with workload actor and accurate provenance.
6. Builds canonical bytes, computes HMAC, and compares full tags with `MessageDigest.isEqual`.
7. Checks timestamp within window and reserves nonce **atomically after MAC matches**, scoped by `(audience, authenticatedClientId, nonce)`.
8. Only after authn passes does it establish the principal and run **authorization by action/resource/tenant**.
9. Records terminal authentication outcome and authorization event; never mixes secret access with business commits.

A system may pre-check timestamp format/freshness early to save secret-fetch cost, while keeping semantics intact: **reading a secret is not a valid MAC**, **a lookup hit is not a material read**, and **a valid MAC is not authorization**.

### 5.3. Nonce TTL and Secret Cache TTL Are Two Different Things

Suppose timestamps are accepted when `now - 300 <= t <= now + 300`. For a given signed timestamp `t`, the total acceptance interval from `t - 300` to `t + 300` spans **600 seconds**. Nonce TTL must cover the entire interval plus margin if stored from earliest claim; e.g., `660 seconds`. Redis `SET key 1 NX EX 660` performs **atomic insert + expiry**, unlike `PX 660` (660 milliseconds); `PX 660000` equals 660 seconds.

**Secret cache TTL** serves performance/rotation and cannot be copied from nonce TTL. A `REVOKED` secret must be rejected per key-status policy even if cached plaintext remains; enforce invalidation/revalidation, version pinning, and evaluated eventual consistency.

### 5.4. Failure Policies

| Failure | What must never be done | Remediation |
|---|---|---|
| Secret Manager IAM DENIED | Use default/fallback secret | Fail closed, log denied event |
| KMS decrypt ERROR | Try any other secret | Fail closed, sanitized error |
| Stale secret cache after revoke | Accept old key because bytes exist | Check trusted state / invalidate cache |
| Nonce store unavailable | Skip replay check | Fail closed if nonce is mandatory |
| Mandatory audit sink down | Report “audited” when only in RAM | Fail closed or durable outbox per policy |
| Audit queue lag | Silently drop events | Alert/backpressure/retry/dedup |
| Key metadata lookup miss | Try all secrets | Reject; no cross-tenant scanning |
| Client sends fake key ID | Attribute read event to fake client | Keep claimed vs. verified and workload actor distinct |

## 6. Caches, Leases, and Interpreting Secret Access Audits

### 6.1. One Material Read Can Serve Thousands of HMAC Requests

Suppose the verifier processes 1,000 HTTP attempts in one minute, loading the secret version once and caching it in-process:

~~~text
Secret Manager platform:
  SECRET_MATERIAL_READ_ALLOWED = 1

Verifier application:
  SECRET_CACHE_MISS = 1
  SECRET_CACHE_HIT = 999
  MAC verification attempts = 1000
  HMAC_AUTHENTICATED = 990
  MAC_MISMATCH / STALE / REPLAY = 10
~~~

Never conclude only one HTTP request was signed because you see only **one** `GetSecretValue`. Conversely, cache warm-ups may read secrets with **zero requests**. Reconcile counters alongside each event's type and provenance.

### 6.2. Cache Keys Must Include Immutable Secret Version

A sound cache key:

~~~text
CacheKey(
    audience="orders-api-production",
    ownerClientId="merchant-17",
    hmacKeyId="k-2026-11",
    immutableSecretVersionId="v7"
)
~~~

Caching solely by `keyId` lets two tenants sharing the string `key-1` accidentally read the wrong secret. Caching by a mutable alias “latest” without pinning the immutable version can cause verifiers A and B to verify different bytes under the same key ID during rotation.

**Lesson contract:** HMAC selector binds to **trusted key metadata**, metadata picks the **exact secret version**, and caches must never let a `REVOKED` key verify just because material stays in RAM.

### 6.3. Memory Handling Is Not a Magic Eraser

In Java, you can hold secrets in `byte[]` and attempt to wipe app-owned copies after use:

~~~java
byte[] secretCopy = acquireSecretForOneVerification();
try {
    Mac mac = Mac.getInstance("HmacSHA256");
    mac.init(new SecretKeySpec(secretCopy, "HmacSHA256"));
    byte[] tag = mac.doFinal(canonicalBytes);
} finally {
    Arrays.fill(secretCopy, (byte) 0);
}
~~~

Yet `SecretKeySpec` and crypto providers can make internal copies; Java GC, JIT, and heap/core dumps can retain copies. **Never claim `Arrays.fill` guarantees erasing every secret bit from RAM.** Minimize retention time, avoid immutable `String`s, protect process memory/heap dumps, restrict debugger attachment, and use HSM/KMS MAC operations directly if architecture and key policies allow.

If the HMAC secret lives solely in an HSM and the provider executes MACs via an opaque key handle, the application never receives plaintext; audits should then emit **`MAC/Verify operation by key handle`** rather than `SECRET_MATERIAL_READ_ALLOWED`. That is a distinct architecture requiring verification of provider primitives, performance, quotas, and usage policies.

### 6.4. Cache Invalidation During Key Rotation

During rotation you might have:

~~~text
k-old / secret-version=v6 / VERIFY_ONLY until D
k-new / secret-version=v7 / ACTIVE

At D:
  k-old -> REVOKED or VERIFY_ONLY expired
  invalidate cached v6
  all verifiers must enforce new policy
~~~

Because `X-Timestamp` is signed by the client, a request timestamped “before D” **cannot** bypass current revocation. The server relies on trusted clocks and key state. Cached material still existing in RAM **does not grant** authority to verify with it.

Ways to reduce stale-key risk:
- Key-state revalidation or versioned policy snapshots with bounded TTLs and emergency invalidation.
- Push invalidation/revocation to workers where infrastructure supports it, with a bounded propagation SLO.
- Never fall back to secret-version v6 when fetching v7 times out.
- Audit cache refreshes/invalidations with distinct actor/version/outcome.
- Test multi-AZ/region cutover and failover.

### 6.5. Log Volume and Access Rights for Cache Events

Logging `SECRET_CACHE_HIT` on **every HMAC attempt** can create massive log volumes. If policy requires auditing every secret use, provision a high-throughput audit pipeline with clear semantics. If policy audits only **material retrievals and admin actions** while expressing cache uses via metrics/aggregates, explicitly document that those aggregates **are not a complete per-use forensic trail**.

**Sampling metrics is not sampling mandatory audits.** Determine event volume and granularity from your threat model, compliance mandates, cost, and traceability — never silently drop audit events under high load.

## 7. Audit Sinks, Tamper Resistance, and Privacy

### 7.1. Data to Strictly Avoid Logging

~~~text
DO NOT LOG:
  plaintext hmac shared secret
  encrypted secret blob with accessible decrypt context (unless approved)
  KMS decrypted plaintext bytes
  raw Authorization value / bearer tokens
  expected or received full HMAC tag
  body carrying personal or payment data
  secret environment-variable value
  raw nonce by default
  session cookies and service account credentials
  stack trace carrying sensitive request material
~~~

Even `sha256(secret)` in logs becomes a long-lived secret fingerprint enabling unintended correlation. Use **opaque immutable record/version IDs**. When cross-event linking is needed without exposing tenant/key IDs in SIEM, use pseudonyms/keyed digests under a **separate** logging secret key governed by access and retention policies.

### 7.2. Preventing Log Injection

Key ID, client ID, `X-Request-Id`, `User-Agent`, and `traceparent` come from HTTP and can be attacker-controlled prior to verification. Never concatenate raw inputs into log lines like:

~~~text
logger.info("keyId=" + rawHeader + " result=" + result)
~~~

Defenses:
1. HTTP parser rejects CR/LF/NUL/invalid obs-fold and duplicate signed headers.
2. Validate selector grammar, e.g., `[A-Za-z0-9_-]{1,64}`, enforcing size limits before key lookup.
3. Use structured serializers with escaping; never manually concatenate JSON values.
4. Label `claimedKeyId` as **UNVERIFIED**; assign verified identity only from trusted key records after MAC matches.
5. Rate-limit malformed requests and never build metric labels from raw attacker-chosen values.
6. In dashboards, distinguish `claims seen` from `verified key usage`.

### 7.3. Platform-Origin and Application-Origin Must Not Be Equated

**Platform audit events** confirm which IAM identity called `GetSecretValue`/`Decrypt` and what the provider returned. They have strong provenance at the **API boundary**, yet miss accesses served from application cache.

**Application audit events** supply request correlation, cache hits, HMAC verification, and post-authn principals. They add business context, yet if a process is compromised its emitted logs may be forged or suppressed before reaching the sink.

During forensics, correlate:
- Provider Secret Manager/KMS API call events and IAM grant changes.
- App cache refresh/use events.
- Terminal HMAC authentication/anti-replay events.
- Key lifecycle/revocation management events.
- Resource authorization actions and business ledgers.

Never assume **no secret leaked** simply because the provider logged no fresh reads: previously leaked copies or cached material may still be in use.

### 7.4. Integrity, Availability, and Retention

A reliable audit pipeline needs:
- Append-only/immutable or WORM storage where required.
- Separated write, read, delete, and policy-edit permissions; operators cannot erase their own access trails.
- TLS/mTLS/emitter identity and authenticated ingestion.
- Unique `eventId` / ingestion deduplication, event timestamp, and ingestion timestamp.
- Durable queues/outbox/retry/backoff/dead-letter handling and alerts when audit sinks lag or go down.
- Encryption at rest, access reviews, retention, and legal holds.
- Optional hash-chaining or batch signing using an independently managed key when tamper evidence is required.
- Dashboards comparing expected access counts vs. observed provider/app events within observability tolerances.
- Tests for log loss during failover, backpressure, restarts, and multi-region events.

**Fail-closed policy depends on security requirements:** if regulations/policies require durable auditing **before releasing plaintext**, never return secrets when the sink is unavailable. If asynchronous queuing is approved, use a **durable queue/outbox** guaranteeing eventual delivery; never call `System.out.println` a durable security audit.

### 7.5. Auditing Key Rotation Differs from Auditing Request Authentication

A management-plane event has a distinct actor and target:

~~~json
{
  "eventType": "KEY_REVOKED",
  "actorType": "AUTOMATION",
  "actorId": "rotation-controller",
  "targetClientId": "merchant-17",
  "targetKeyId": "k-old",
  "targetSecretVersion": "v6",
  "previousState": "VERIFY_ONLY",
  "newState": "REVOKED",
  "reasonCode": "ROTATION_COMPLETE",
  "approvalId": "change-2026-042",
  "outcome": "COMMITTED"
}
~~~

`actorId=rotation-controller` performs the management action; `targetKeyId=k-old` is the modified object. Never log as if “the key revoked itself.” Retain immutable version metadata/tombstones for forensics even after plaintext is destroyed per policy.

## 8. Integrating Secret Manager/KMS Audits Into Investigations

### 8.1. Typical Event Chain

~~~mermaid
flowchart TD
    A["Ingress receives signed HMAC request"] --> B["Read metadata key state"]
    B --> C{"Secret cache hit?"}
    C -->|No| D["Secret Manager material fetch"]
    C -->|Yes| E["Application CACHE_HIT audit/telemetry"]
    D --> F["Provider-origin access audit"]
    F --> G["Application verifier"]
    E --> G
    G --> H{"MAC matches?"}
    H -->|No| I["Authentication MAC_MISMATCH"]
    H -->|Yes| J{"Timestamp + nonce valid?"}
    J -->|No| K["STALE / REPLAY rejected"]
    J -->|Yes| L["AUTHENTICATED principal"]
    L --> M{"Authorized resource?"}
    M -->|No| N["AUTHORIZATION_DENIED"]
    M -->|Yes| O["Business operation / idempotency"]
~~~

### 8.2. Correlation IDs in Their Proper Roles

| Identifier | Source | Purpose |
|---|---|---|
| `edgeRequestId` | Trusted ingress | Correlates HTTP attempt across gateway/verifier |
| `providerRequestId` | KMS/Secret Manager | Correlates provider API operation |
| `auditEventId` | Emitter/sink | Idempotent ingestion |
| `actorWorkloadId` | IAM identity | Who called the provider |
| `claimedClientId` | HTTP sender | Unverified until MAC matches |
| `verifiedClientId` | HMAC verifier | Principal of signed request |
| `secretRecordId/versionId` | Secret inventory | Exact material/version |
| `hmacKeyId` | Credential selector | Not secret material |
| `kmsWrappingKeyId` | Provider crypto key | Not confused with HMAC selector |
| `traceId` | Tracing subsystem | Context-dependent; may originate from client |
| `idempotencyKey` | Client logical operation | Never replaces nonce; avoid raw logging if sensitive |

If a gateway mutates an `X-Request-Id` covered by canonical HMAC, MAC fails. Use a **dedicated server `edgeRequestId`**, keep signed client request IDs intact, and pass internal correlation over trusted channels. Strip Internet-supplied `X-Verified-Client`.

### 8.3. Common Misinterpretations of Telemetry

| Observation | Wrong inference | Better inference |
|---|---|---|
| 1 platform read, 5,000 HMAC successes | 4,999 read logs missing | Likely 4,999 cache hits; check app policy |
| 50 platform reads, 0 HMAC successes | 50 requests authenticated | May be warm-ups, failed MACs, rotation, or probing |
| Secret read by `svc-verifier`, claimed client merchant A | Merchant A called Secret Manager directly | Actor is verifier; claim A is unverified |
| Zero provider reads after revocation | Nobody holds old secret | RAM caches/copies may still exist |
| App logged `SECRET_CACHE_HIT` | Provider returned plaintext on this attempt | Cache use is not a platform material read |
| Key state REVOKED yet MAC tag matches | Accept since secret is right | Key policy **denies** |
| HTTP request authenticated | Business action committed | Still needs authorization/ledger/idempotency |
| KMS logs show `Decrypt` success | Shared secret cannot leak | Plaintext may have reached workload; need least privilege and memory controls |

## 9. Java 17 Demo: Secret Access Auditing, Caching, and HMAC Verifier

The example below illustrates **an end-to-end flow in one JVM**. It uses Java 17/JCA, `SecureRandom`, `Clock.fixed`, `ConcurrentHashMap`, `Mac`, and `MessageDigest.isEqual`, requiring **no Spring or external libraries outside the JDK**.

Structure:

- `MockSecretProvider` simulates Secret Manager. It checks **workload actor** and emits `MOCK_PROVIDER/SECRET_MATERIAL_READ_ALLOWED` or `READ_DENIED` **before returning plaintext** per mandatory audit policy.
- `SecretCache` caches secrets by immutable `SecretRef(recordId,versionId)` and emits **application-origin CACHE_MISS/CACHE_HIT**; never pretends cache hits are provider reads.
- `SecretLease` holds a short-lived copy closed via `try-with-resources` with **best-effort zeroization**.
- Key metadata stays separate from material, looking up `(audience,clientId,keyId)` and checking `ACTIVE/VERIFY_ONLY/REVOKED`.
- Custom parser for `Authorization: HMAC-SHA256 client_id="...", key_id="...", signature="..."`, strict unpadded Base64URL tags **43 chars / 32 bytes**.
- 10-line canonical request, full HMAC-SHA256, ±300s timestamp, nonce scoped by **authenticated client**, and atomic nonce store.
- Terminal authentication audit separates **`claimedKeyId`** and **`verifiedKeyId`**; verified ID appears only after MAC passes, including when nonce replay rejects.
- `AuditSink` includes an unavailable toggle to simulate **fail closed** when mandatory auditing fails.
- Tests cover provider read vs. cache hit, forged MAC, revoked key, stale timestamp, replay, cross-client nonces, 8 concurrent requests, and separate authorization.

**Exact scope:** `MOCK_PROVIDER` is a **simulated Java provider**, not real AWS/GCP/Azure logs. Both app audits and mock provider audits go into one `InMemoryAuditSink` for inspection. Production requires real workload identity, provider audit logs, and durable sinks.

### 9.1. Complete Java Code: `SecretAccessAuditDemo.java`

~~~java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Base64;
import java.util.HashMap;
import java.util.HexFormat;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentLinkedQueue;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class SecretAccessAuditDemo {
    private static final String VERSION = "hmac-secret-audit-v1";
    private static final String AUDIENCE = "orders-api-production";
    private static final String WORKLOAD = "svc-hmac-verifier-prod";
    private static final String ALGORITHM = "HmacSHA256";
    private static final long WINDOW_SECONDS = 300L;
    private static final long NONCE_TTL_SECONDS = 660L;
    private static final long SECRET_CACHE_TTL_SECONDS = 120L;

    private static final Pattern AUTH = Pattern.compile(
            "(?i:HMAC-SHA256) "
          + "(?i:client_id)=\"([A-Za-z0-9_-]{1,64})\", "
          + "(?i:key_id)=\"([A-Za-z0-9_-]{1,64})\", "
          + "(?i:signature)=\"([A-Za-z0-9_-]{43})\"");

    private SecretAccessAuditDemo() {}

    public record KeyRef(String audience, String clientId, String keyId) {}
    public record SecretRef(String recordId, String versionId) {}
    public enum KeyState { ACTIVE, VERIFY_ONLY, REVOKED }

    public record KeyMetadata(
            KeyRef ref, SecretRef secretRef, KeyState state,
            long verifyUntilEpochSeconds) {}

    public record Request(
            String method, String rawTarget, String contentType,
            String timestamp, String nonce, byte[] rawBody) {
        public Request {
            if (rawBody == null) {
                throw new IllegalArgumentException("Missing raw body");
            }
            rawBody = rawBody.clone();
        }
        @Override
        public byte[] rawBody() {
            return rawBody.clone();
        }
    }

    public record Credential(
            String clientId, String keyId, String signature) {}

    // Audit holds metadata only, NEVER secret/tag/body.
    public record AuditEvent(
            String eventId, Instant at, String eventType,
            String provenance, String actorId,
            String targetRecordId, String targetVersionId,
            String edgeRequestId, String claimedClientId,
            String claimedKeyId, String verifiedClientId,
            String verifiedKeyId, String outcome) {}

    public static final class AuditUnavailable
            extends RuntimeException {
        AuditUnavailable() {
            super("Mandatory audit sink unavailable");
        }
    }

    public interface AuditSink {
        void append(AuditEvent event);
    }

    // DEMO, not durable/immutable; tests fail-closed via toggle.
    public static final class InMemoryAuditSink
            implements AuditSink {
        private final ConcurrentLinkedQueue<AuditEvent> events =
                new ConcurrentLinkedQueue<>();
        private final AtomicBoolean available =
                new AtomicBoolean(true);

        public void setAvailable(boolean up) {
            available.set(up);
        }

        @Override
        public void append(AuditEvent event) {
            if (!available.get()) throw new AuditUnavailable();
            events.add(event);
        }

        public List<AuditEvent> snapshot() {
            return List.copyOf(events);
        }
    }

    private static String id(SecureRandom rng) {
        byte[] raw = new byte[16];
        rng.nextBytes(raw);
        return Base64.getUrlEncoder().withoutPadding()
                .encodeToString(raw);
    }

    private static AuditEvent event(
            String type, String provenance, String actor,
            SecretRef secret, String edge, Credential claim,
            KeyMetadata verified, String outcome,
            Clock clock, SecureRandom rng) {
        return new AuditEvent(
                id(rng), clock.instant(), type, provenance, actor,
                secret == null ? null : secret.recordId(),
                secret == null ? null : secret.versionId(),
                edge,
                claim == null ? null : claim.clientId(),
                claim == null ? null : claim.keyId(),
                verified == null ? null : verified.ref().clientId(),
                verified == null ? null : verified.ref().keyId(),
                outcome);
    }

    public static final class MockSecretProvider {
        private final ConcurrentHashMap<SecretRef, byte[]> values =
                new ConcurrentHashMap<>();

        public void register(SecretRef ref, byte[] secret) {
            if (ref == null || secret == null || secret.length != 32) {
                throw new IllegalArgumentException("Demo needs 32 bytes");
            }
            values.put(ref, secret.clone());
        }

        // App-side simulation of platform-origin audit, NOT real cloud log.
        // Audited before returning material; fail closed on sink failure.
        public byte[] read(
                SecretRef ref, String actor, String edge,
                AuditSink sink, Clock clock, SecureRandom rng) {
            if (!WORKLOAD.equals(actor)) {
                sink.append(event(
                        "SECRET_MATERIAL_READ_DENIED",
                        "MOCK_PROVIDER", actor, ref, edge,
                        null, null, "DENIED",
                        clock, rng));
                throw new SecurityException("Secret access denied");
            }
            byte[] secret = values.get(ref);
            if (secret == null) {
                sink.append(event(
                        "SECRET_MATERIAL_READ_ERROR",
                        "MOCK_PROVIDER", actor, ref, edge,
                        null, null, "NOT_FOUND",
                        clock, rng));
                throw new IllegalStateException(
                        "Secret version unavailable");
            }
            sink.append(event(
                    "SECRET_MATERIAL_READ_ALLOWED",
                    "MOCK_PROVIDER", actor, ref, edge,
                    null, null, "ALLOWED",
                    clock, rng));
            return secret.clone();  // Material only after audit success.
        }
    }

    // Holds copy for a single HMAC operation only; best-effort zeroize.
    public static final class SecretLease implements AutoCloseable {
        private final byte[] material;
        private boolean closed;

        SecretLease(byte[] ownedMaterial) {
            material = ownedMaterial;
        }

        public byte[] calculateMac(byte[] canonical)
                throws GeneralSecurityException {
            if (closed || canonical == null) {
                throw new IllegalStateException("Closed secret lease");
            }
            Mac engine = Mac.getInstance(ALGORITHM);
            engine.init(new SecretKeySpec(material, ALGORITHM));
            return engine.doFinal(canonical);
        }

        @Override
        public void close() {
            Arrays.fill(material, (byte) 0);
            closed = true;
        }
    }

    private static final class CachedValue {
        final byte[] material;
        final long expiresAt;
        CachedValue(byte[] material, long expiresAt) {
            this.material = material;
            this.expiresAt = expiresAt;
        }
    }

    public static final class SecretCache implements AutoCloseable {
        private final Map<SecretRef, CachedValue> entries =
                new HashMap<>();
        private boolean closed;

        // Synchronized for consistent demo within ONE JVM.
        // No distributed cache, KMS IAM, or global invalidation.
        public synchronized SecretLease acquire(
                SecretRef ref, long nowSeconds,
                String actor, String edge,
                MockSecretProvider provider, AuditSink sink,
                Clock clock, SecureRandom rng) {
            if (closed) throw new IllegalStateException("Cache closed");
            CachedValue cached = entries.get(ref);
            if (cached != null && cached.expiresAt > nowSeconds) {
                sink.append(event(
                        "SECRET_CACHE_HIT", "APPLICATION", actor,
                        ref, edge, null, null, "USED_CACHED_MATERIAL",
                        clock, rng));
                return new SecretLease(cached.material.clone());
            }

            // Do not keep expired bytes in cache. Eviction auditing
            // must be designed separately in production.
            if (cached != null) {
                entries.remove(ref);
                Arrays.fill(cached.material, (byte) 0);
            }
            sink.append(event(
                    "SECRET_CACHE_MISS", "APPLICATION", actor,
                    ref, edge, null, null, "NEEDS_FETCH",
                    clock, rng));
            byte[] fetched = provider.read(
                    ref, actor, edge, sink, clock, rng);
            entries.put(ref, new CachedValue(
                    fetched.clone(),
                    Math.addExact(nowSeconds, SECRET_CACHE_TTL_SECONDS)));
            return new SecretLease(fetched);
        }

        public synchronized void invalidate(SecretRef ref) {
            CachedValue prior = entries.remove(ref);
            if (prior != null) {
                Arrays.fill(prior.material, (byte) 0);
            }
        }

        @Override
        public synchronized void close() {
            for (CachedValue value : entries.values()) {
                Arrays.fill(value.material, (byte) 0);
            }
            entries.clear();
            closed = true;
        }
    }

    public record NonceScope(
            String audience, String verifiedClientId, String nonce) {}

    public static final class NonceStore {
        private final ConcurrentHashMap<NonceScope, Long> expiries =
                new ConcurrentHashMap<>();

        public boolean reserve(
                NonceScope key, long nowSeconds, long ttlSeconds) {
            AtomicBoolean inserted = new AtomicBoolean(false);
            expiries.compute(key, (scope, expiry) -> {
                if (expiry != null && expiry > nowSeconds) {
                    return expiry;
                }
                inserted.set(true);
                return Math.addExact(nowSeconds, ttlSeconds);
            });
            return inserted.get();
        }
    }

    public enum Outcome {
        AUTHENTICATED, BAD_AUTHORIZATION, KEY_NOT_FOUND,
        KEY_REVOKED, KEY_EXPIRED, BAD_REQUEST,
        TIMESTAMP_OUT_OF_WINDOW, MAC_MISMATCH,
        REPLAY_NONCE, SECRET_ACCESS_ERROR,
        AUDIT_UNAVAILABLE, INTERNAL_ERROR
    }

    public record AuthResult(
            Outcome outcome, String verifiedClientId,
            String verifiedKeyId, String edgeRequestId) {}

    public static Credential parseAuthorization(List<String> values) {
        if (values == null || values.size() != 1) {
            throw new IllegalArgumentException(
                    "Exactly one Authorization field required");
        }
        String raw = values.get(0);
        if (raw == null || raw.length() > 300) {
            throw new IllegalArgumentException("Bad Authorization size");
        }
        Matcher m = AUTH.matcher(raw);
        if (!m.matches()) {
            throw new IllegalArgumentException(
                    "Unsupported/ambiguous HMAC credential");
        }
        return new Credential(m.group(1), m.group(2), m.group(3));
    }

    private static String nonce(String text) {
        if (text == null || !text.matches("[A-Za-z0-9_-]{22}")) {
            throw new IllegalArgumentException("Bad nonce");
        }
        final byte[] raw;
        try {
            raw = Base64.getUrlDecoder().decode(text);
        } catch (IllegalArgumentException invalid) {
            throw new IllegalArgumentException("Malformed nonce", invalid);
        }
        if (raw.length != 16
                || !Base64.getUrlEncoder().withoutPadding()
                        .encodeToString(raw).equals(text)) {
            throw new IllegalArgumentException("Non-canonical nonce");
        }
        return text;
    }

    private static byte[] decodeTag(String text) {
        if (text == null || !text.matches("[A-Za-z0-9_-]{43}")) {
            throw new IllegalArgumentException("Bad signature format");
        }
        final byte[] raw;
        try {
            raw = Base64.getUrlDecoder().decode(text);
        } catch (IllegalArgumentException invalid) {
            throw new IllegalArgumentException("Malformed tag", invalid);
        }
        if (raw.length != 32
                || !Base64.getUrlEncoder().withoutPadding()
                        .encodeToString(raw).equals(text)) {
            throw new IllegalArgumentException("Non-canonical tag");
        }
        return raw;
    }

    private static long parseTimestamp(String text) {
        if (text == null || !text.matches("[1-9][0-9]{0,18}")) {
            throw new IllegalArgumentException(
                    "Timestamp must be Unix epoch seconds");
        }
        try {
            return Long.parseLong(text);
        } catch (NumberFormatException overflow) {
            throw new IllegalArgumentException("Timestamp overflow");
        }
    }

    private static boolean fresh(String text, long now) {
        try {
            long delta = Math.subtractExact(
                    parseTimestamp(text), now);
            return delta >= -WINDOW_SECONDS
                    && delta <= WINDOW_SECONDS;
        } catch (IllegalArgumentException | ArithmeticException error) {
            return false;
        }
    }

    public static byte[] canonicalBytes(
            Request r, String clientId, String keyId)
            throws GeneralSecurityException {
        if (r == null || !"POST".equals(r.method())
                || r.rawTarget() == null
                || !r.rawTarget().matches(
                        "/v1/orders\\?mode=(?:commit|preview)")) {
            throw new IllegalArgumentException("Unsupported method/URI");
        }
        if (r.contentType() == null
                || !"application/json".equals(
                        r.contentType().trim().toLowerCase(
                                java.util.Locale.ROOT))) {
            throw new IllegalArgumentException("Bad Content-Type");
        }
        if (clientId == null
                || !clientId.matches("[A-Za-z0-9_-]{1,64}")
                || keyId == null
                || !keyId.matches("[A-Za-z0-9_-]{1,64}")) {
            throw new IllegalArgumentException("Bad identity");
        }
        parseTimestamp(r.timestamp());
        String signedNonce = nonce(r.nonce());
        byte[] body = r.rawBody();
        if (body.length > 65536) {
            throw new IllegalArgumentException("Body too large");
        }
        String bodyHex = HexFormat.of().formatHex(
                MessageDigest.getInstance("SHA-256").digest(body));
        String canonical = String.join("\n",
                VERSION, AUDIENCE, r.method(), r.rawTarget(),
                "application/json", clientId, keyId,
                r.timestamp(), signedNonce, bodyHex);
        return canonical.getBytes(StandardCharsets.UTF_8);
    }

    private static byte[] hmac(byte[] secret, byte[] bytes)
            throws GeneralSecurityException {
        Mac engine = Mac.getInstance(ALGORITHM);
        engine.init(new SecretKeySpec(secret, ALGORITHM));
        return engine.doFinal(bytes);
    }

    // Test-only signing: sender knows secret too; never put in audit.
    public static String sign(
            Request r, KeyRef key, byte[] senderSecret)
            throws GeneralSecurityException {
        byte[] tag = hmac(senderSecret,
                canonicalBytes(r, key.clientId(), key.keyId()));
        String encoded = Base64.getUrlEncoder().withoutPadding()
                .encodeToString(tag);
        return "HMAC-SHA256 client_id=\""
                + key.clientId()
                + "\", key_id=\""
                + key.keyId()
                + "\", signature=\"" + encoded + "\"";
    }

    private static boolean keyCanVerify(
            KeyMetadata meta, long nowSeconds) {
        return meta != null
                && meta.ref() != null
                && AUDIENCE.equals(meta.ref().audience())
                && (meta.state() == KeyState.ACTIVE
                    || (meta.state() == KeyState.VERIFY_ONLY
                        && nowSeconds <=
                                meta.verifyUntilEpochSeconds()));
    }

    private static AuthResult finish(
            Outcome outcome, Credential claimed,
            KeyMetadata macVerified,
            String edge, AuditSink sink, Clock clock,
            SecureRandom rng) {
        try {
            sink.append(event(
                    "HMAC_AUTHENTICATION", "APPLICATION",
                    WORKLOAD,
                    macVerified == null ? null :
                            macVerified.secretRef(),
                    edge, claimed, macVerified,
                    outcome.name(), clock, rng));
        } catch (AuditUnavailable auditError) {
            // Do not assert event was audited or authenticated.
            return new AuthResult(
                    Outcome.AUDIT_UNAVAILABLE, null, null, edge);
        }
        if (outcome != Outcome.AUTHENTICATED) {
            return new AuthResult(outcome, null, null, edge);
        }
        return new AuthResult(
                outcome, macVerified.ref().clientId(),
                macVerified.ref().keyId(), edge);
    }

    public static AuthResult authenticate(
            Request r, List<String> authValues,
            Map<KeyRef, KeyMetadata> metadata,
            MockSecretProvider provider, SecretCache cache,
            NonceStore nonces, AuditSink sink,
            Clock clock, SecureRandom rng) {
        String edge = id(rng); // Server-generated attempt correlation.
        Credential claim;
        try {
            claim = parseAuthorization(authValues);
        } catch (IllegalArgumentException invalid) {
            return finish(Outcome.BAD_AUTHORIZATION, null, null,
                    edge, sink, clock, rng);
        }

        KeyRef lookup = new KeyRef(
                AUDIENCE, claim.clientId(), claim.keyId());
        KeyMetadata key = metadata.get(lookup);
        if (key == null) {
            return finish(Outcome.KEY_NOT_FOUND, claim, null,
                    edge, sink, clock, rng);
        }
        long now = clock.instant().getEpochSecond();
        if (!keyCanVerify(key, now)) {
            Outcome cause = key.state() == KeyState.REVOKED
                    ? Outcome.KEY_REVOKED : Outcome.KEY_EXPIRED;
            return finish(cause, claim, null,
                    edge, sink, clock, rng);
        }
        if (r == null) {
            return finish(Outcome.BAD_REQUEST, claim, null,
                    edge, sink, clock, rng);
        }
        if (!fresh(r.timestamp(), now)) {
            return finish(Outcome.TIMESTAMP_OUT_OF_WINDOW,
                    claim, null, edge, sink, clock, rng);
        }

        final byte[] received;
        final byte[] canonical;
        try {
            received = decodeTag(claim.signature());
            canonical = canonicalBytes(
                    r, claim.clientId(), claim.keyId());
        } catch (IllegalArgumentException invalid) {
            return finish(Outcome.BAD_REQUEST, claim, null,
                    edge, sink, clock, rng);
        } catch (GeneralSecurityException failure) {
            return finish(Outcome.INTERNAL_ERROR, claim, null,
                    edge, sink, clock, rng);
        }

        final byte[] expected;
        try (SecretLease lease = cache.acquire(
                key.secretRef(), now, WORKLOAD, edge,
                provider, sink, clock, rng)) {
            expected = lease.calculateMac(canonical);
        } catch (AuditUnavailable noAudit) {
            return new AuthResult(
                    Outcome.AUDIT_UNAVAILABLE, null, null, edge);
        } catch (GeneralSecurityException cryptoError) {
            return finish(Outcome.INTERNAL_ERROR, claim, null,
                    edge, sink, clock, rng);
        } catch (RuntimeException accessError) {
            return finish(Outcome.SECRET_ACCESS_ERROR, claim, null,
                    edge, sink, clock, rng);
        }

        if (!MessageDigest.isEqual(expected, received)) {
            return finish(Outcome.MAC_MISMATCH, claim, null,
                    edge, sink, clock, rng);
        }

        // Only from here can metadata be considered MAC-verified.
        NonceScope scope = new NonceScope(
                key.ref().audience(), key.ref().clientId(),
                r.nonce());
        final boolean reserved;
        try {
            reserved = nonces.reserve(
                    scope, now, NONCE_TTL_SECONDS);
        } catch (RuntimeException storeError) {
            return finish(Outcome.INTERNAL_ERROR, claim, key,
                    edge, sink, clock, rng);
        }
        return finish(
                reserved ? Outcome.AUTHENTICATED :
                        Outcome.REPLAY_NONCE,
                claim, key, edge, sink, clock, rng);
    }

    // Independent business authorization; owner read from trusted database.
    public static boolean authorize(
            AuthResult authn, String ownerFromDb,
            AuditSink sink, Clock clock, SecureRandom rng) {
        if (authn == null
                || authn.outcome() != Outcome.AUTHENTICATED) {
            return false;
        }
        boolean allowed =
                authn.verifiedClientId().equals(ownerFromDb);
        sink.append(new AuditEvent(
                id(rng), clock.instant(), "AUTHORIZATION",
                "APPLICATION", authn.verifiedClientId(),
                null, null, authn.edgeRequestId(),
                null, null, authn.verifiedClientId(),
                authn.verifiedKeyId(),
                allowed ? "ALLOWED" : "DENIED"));
        return allowed;
    }

    private static void require(boolean ok, String label) {
        if (!ok) throw new AssertionError(label);
    }

    private static void knownAnswer()
            throws GeneralSecurityException {
        // RFC 4231 Test Case 1 (HMAC-SHA-256).
        byte[] secret = new byte[20];
        Arrays.fill(secret, (byte) 0x0B);
        String actual = HexFormat.of().formatHex(
                hmac(secret, "Hi There".getBytes(
                        StandardCharsets.US_ASCII)));
        require(actual.equals(
                "b0344c61d8db38535ca8afceaf0bf12b"
              + "881dc200c9833da726e9376c2e32cff7"),
                "HMAC RFC4231 known-answer");
    }

    private static Request request(
            long timestamp, String nonce, byte[] body) {
        return new Request(
                "POST", "/v1/orders?mode=commit",
                "application/json", Long.toString(timestamp),
                nonce, body);
    }

    private static void race(
            Request request, String header,
            Map<KeyRef, KeyMetadata> metadata,
            MockSecretProvider provider,
            SecretCache cache, AuditSink sink,
            Clock clock, SecureRandom rng) throws Exception {
        int workers = 8;
        NonceStore shared = new NonceStore();
        ExecutorService pool =
                Executors.newFixedThreadPool(workers);
        CountDownLatch ready = new CountDownLatch(workers);
        CountDownLatch start = new CountDownLatch(1);
        List<Future<AuthResult>> futures = new ArrayList<>();
        try {
            for (int i = 0; i < workers; i++) {
                futures.add(pool.submit(() -> {
                    ready.countDown();
                    start.await();
                    return authenticate(
                            request, List.of(header), metadata,
                            provider, cache, shared, sink, clock, rng);
                }));
            }
            require(ready.await(10, TimeUnit.SECONDS),
                    "Workers ready");
            start.countDown();
            int accepted = 0, replayed = 0;
            for (Future<AuthResult> f : futures) {
                Outcome kind = f.get().outcome();
                if (kind == Outcome.AUTHENTICATED) accepted++;
                if (kind == Outcome.REPLAY_NONCE) replayed++;
            }
            require(accepted == 1, "Exactly one nonce winner");
            require(replayed == workers - 1,
                    "Every duplicate rejected");
        } finally {
            start.countDown();
            pool.shutdownNow();
        }
    }

    public static void main(String[] args) throws Exception {
        knownAnswer();
        SecureRandom rng = new SecureRandom();
        Clock clock = Clock.fixed(
                Instant.parse("2026-11-28T00:00:00Z"),
                ZoneOffset.UTC);
        long now = clock.instant().getEpochSecond();
        InMemoryAuditSink sink = new InMemoryAuditSink();
        MockSecretProvider provider = new MockSecretProvider();
        Map<KeyRef, KeyMetadata> keys = new HashMap<>();
        NonceStore nonces = new NonceStore();

        KeyRef old = new KeyRef(
                AUDIENCE, "merchant-17", "k-old");
        KeyRef current = new KeyRef(
                AUDIENCE, "merchant-17", "k-new");
        KeyRef other = new KeyRef(
                AUDIENCE, "merchant-42", "k-42");
        SecretRef oldVersion =
                new SecretRef("secret-017", "v6");
        SecretRef newVersion =
                new SecretRef("secret-017", "v7");
        SecretRef otherVersion =
                new SecretRef("secret-042", "v1");

        byte[] oldSecret = new byte[32];
        byte[] newSecret = new byte[32];
        byte[] otherSecret = new byte[32];
        rng.nextBytes(oldSecret);
        rng.nextBytes(newSecret);
        rng.nextBytes(otherSecret);
        provider.register(oldVersion, oldSecret);
        provider.register(newVersion, newSecret);
        provider.register(otherVersion, otherSecret);

        keys.put(old, new KeyMetadata(
                old, oldVersion, KeyState.VERIFY_ONLY, now + 120));
        keys.put(current, new KeyMetadata(
                current, newVersion, KeyState.ACTIVE, 0));
        keys.put(other, new KeyMetadata(
                other, otherVersion, KeyState.ACTIVE, 0));

        byte[] body = "{\"orderId\":\"o-123\",\"amount\":150000}"
                .getBytes(StandardCharsets.UTF_8);
        try (SecretCache cache = new SecretCache()) {
            Request first = request(now, id(rng), body);
            String oldHeader = sign(first, old, oldSecret);
            AuthResult r1 = authenticate(first, List.of(oldHeader),
                    keys, provider, cache, nonces, sink, clock, rng);
            require(r1.outcome() == Outcome.AUTHENTICATED,
                    "Old key VERIFY_ONLY accepted");
            require("k-old".equals(r1.verifiedKeyId()),
                    "Verified key ID is trusted metadata");

            // Mathematically valid MAC replay, nonce already used.
            AuthResult replay = authenticate(first,
                    List.of(oldHeader), keys, provider, cache,
                    nonces, sink, clock, rng);
            require(replay.outcome() == Outcome.REPLAY_NONCE,
                    "Same nonce rejected");
            require(replay.verifiedClientId() == null,
                    "Replay does not create authenticated principal");

            // New key for same client does not reset nonce scope.
            require(authenticate(first,
                    List.of(sign(first, current, newSecret)),
                    keys, provider, cache, nonces, sink, clock, rng)
                    .outcome() == Outcome.REPLAY_NONCE,
                    "Cross-key same-client replay rejected");

            // Another client with own secret may reuse the same nonce.
            require(authenticate(first,
                    List.of(sign(first, other, otherSecret)),
                    keys, provider, cache, nonces, sink, clock, rng)
                    .outcome() == Outcome.AUTHENTICATED,
                    "Per-client nonce isolation");

            // Bad MAC must not reserve nonce.
            Request protectedRequest = request(now, id(rng), body);
            String good = sign(
                    protectedRequest, current, newSecret);
            Credential credential =
                    parseAuthorization(List.of(good));
            byte[] tamperedTag = decodeTag(
                    credential.signature());
            tamperedTag[0] ^= 1;
            String badSignature = Base64.getUrlEncoder()
                    .withoutPadding()
                    .encodeToString(tamperedTag);
            String bad = good.replace(
                    credential.signature(), badSignature);
            AuthResult wrong = authenticate(
                    protectedRequest, List.of(bad), keys,
                    provider, cache, nonces, sink, clock, rng);
            require(wrong.outcome() == Outcome.MAC_MISMATCH,
                    "Wrong MAC rejected");
            require(authenticate(protectedRequest,
                    List.of(good), keys, provider, cache, nonces,
                    sink, clock, rng).outcome()
                    == Outcome.AUTHENTICATED,
                    "Forged request did not poison nonce");

            // REVOKED key must fail even while plaintext stays cached.
            keys.put(old, new KeyMetadata(
                    old, oldVersion, KeyState.REVOKED, 0));
            Request staleKey = request(now, id(rng), body);
            require(authenticate(staleKey,
                    List.of(sign(staleKey, old, oldSecret)),
                    keys, provider, cache, nonces, sink,
                    clock, rng).outcome() == Outcome.KEY_REVOKED,
                    "Revoked key fails with cached bytes");

            Request tooOld = request(now - 301, id(rng), body);
            require(authenticate(tooOld,
                    List.of(sign(tooOld, current, newSecret)),
                    keys, provider, cache, nonces, sink,
                    clock, rng).outcome()
                    == Outcome.TIMESTAMP_OUT_OF_WINDOW,
                    "Stale timestamp rejected");

            // Provider access by unauthorized actor.
            boolean denied = false;
            try {
                byte[] unused = provider.read(
                        oldVersion, "unauthorized-workload",
                        id(rng), sink, clock, rng);
                Arrays.fill(unused, (byte) 0);
            } catch (SecurityException expected) {
                denied = true;
            }
            require(denied, "Unauthorized workload cannot read");

            // Unavailable sink must block material use/authentication.
            Request noAudit = request(now, id(rng), body);
            String noAuditHeader = sign(
                    noAudit, current, newSecret);
            sink.setAvailable(false);
            AuthResult blocked = authenticate(
                    noAudit, List.of(noAuditHeader), keys,
                    provider, cache, nonces, sink, clock, rng);
            require(blocked.outcome() == Outcome.AUDIT_UNAVAILABLE,
                    "Mandatory audit failure must fail closed");
            sink.setAvailable(true);
            require(authenticate(noAudit,
                    List.of(noAuditHeader), keys,
                    provider, cache, nonces, sink, clock, rng)
                    .outcome() == Outcome.AUTHENTICATED,
                    "No nonce reserved when access audit failed");

            // Business authorization separate from authentication.
            require(!authorize(r1, "merchant-42",
                    sink, clock, rng), "Other tenant denied");
            require(authorize(r1, "merchant-17",
                    sink, clock, rng), "Owner authorized");

            Request racing = request(now, id(rng), body);
            race(racing, sign(racing, current, newSecret),
                    keys, provider, cache, sink, clock, rng);

            List<AuditEvent> events = sink.snapshot();
            long reads = events.stream()
                    .filter(e -> e.eventType().equals(
                            "SECRET_MATERIAL_READ_ALLOWED"))
                    .count();
            long hits = events.stream()
                    .filter(e -> e.eventType().equals(
                            "SECRET_CACHE_HIT")).count();
            require(reads >= 3 && hits >= 1,
                    "Distinct provider read and application cache hit");
            require(events.stream().anyMatch(
                    e -> e.eventType().equals(
                            "SECRET_MATERIAL_READ_DENIED")),
                    "Denied provider access audited");

            for (AuditEvent e : events) {
                if ("MAC_MISMATCH".equals(e.outcome())
                        || "KEY_REVOKED".equals(e.outcome())
                        || "KEY_NOT_FOUND".equals(e.outcome())) {
                    require(e.verifiedKeyId() == null,
                            "Failed MAC/key never becomes verified ID");
                }
                if ("REPLAY_NONCE".equals(e.outcome())) {
                    require(e.verifiedKeyId() != null,
                            "MAC matched but replay rejected");
                }
            }
            String auditText = events.toString();
            require(!auditText.contains(
                    HexFormat.of().formatHex(newSecret)),
                    "No plaintext secret in audit");
            require(!auditText.contains(
                    credential.signature()),
                    "No full HMAC tag in audit");
            require(!auditText.contains("\"orderId\""),
                    "No raw body in audit");
        }
        Arrays.fill(oldSecret, (byte) 0);
        Arrays.fill(newSecret, (byte) 0);
        Arrays.fill(otherSecret, (byte) 0);
        System.out.println("PASS HMAC secret access audit tests");
    }
}
~~~

### 9.2. Compiling and Running

Save the code as `SecretAccessAuditDemo.java`, using JDK 17 or newer:

~~~bash
javac SecretAccessAuditDemo.java
java SecretAccessAuditDemo
~~~

**Expected** output of the demo:

~~~text
PASS HMAC secret access audit tests
~~~

The code was not executed during Markdown authoring. Actual compilation/execution and specialist QA verification belong to the next pipeline verification step.

### 9.3. Security Meaning of the Program

| Test | Expected |
|---|---|
| Known-answer HMAC-SHA-256 RFC 4231 | JCA computes exact primitive algorithm tag |
| `VERIFY_ONLY` key before deadline | Exact secret version fetched and MAC can pass |
| Verbatim replayed request | Valid MAC, rejected by nonce store |
| Same client's new Key ID reuses nonce | Replay rejected since scope excludes `keyId` |
| Different client uses identical nonce | Valid under per-client namespace with own valid MAC |
| Bad MAC with fresh nonce | Rejected without claiming nonce |
| Real request after forged MAC | Passes without nonce poisoning |
| `REVOKED` key with cached secret | Rejected via metadata/policy before using plaintext |
| 301-second stale timestamp | Rejected even when client knows shared secret |
| Unauthorized actor calls mock provider | Denied event, zero bytes returned |
| Mandatory audit sink down | Request never authenticated |
| Audit sink restored, unreserved nonce | Request processes if still fresh |
| Provider read vs. cache hit | **Two distinct event types with distinct provenance** |
| Cross-tenant resource authorization | Authn passes, authz denies |
| Eight concurrent attempts with same nonce | **One** authn success in a single JVM |
| Audit data model | Contains no raw secret, raw tag, or raw body per demo schema |

### 9.4. What the Code Does Not Prove on Its Own

- **Simulated provider**, not real AWS Secrets Manager, GCP Secret Manager, Azure Key Vault, or KMS audit trails. Production requires reviewing actual provider docs, permissions, and log delivery.
- `InMemoryAuditSink` is **not durable**, not WORM, and lacks integrity proofs; boolean `available` merely simulates fail-closed behavior.
- `SecretCache` is synchronized within **one JVM only**, with no background eviction or cross-process invalidation. The mock provider also holds secret bytes in RAM.
- `SecretLease.close` performs best-effort wiping of its own copy; JCA, GC, and process memory may retain unguaranteed copies.
- In-JVM `NonceStore` provides no atomicity across multiple verifier nodes/regions; require a shared consistent store with real TTLs.
- Key metadata lives pre-populated in RAM, without IAM evaluation, key-store consistency/versioning, mTLS, or live key rotation cutover.
- Demo canonical request contract constrains method/raw target/content-type/body; real HTTP adapters must reject duplicate signed fields and preserve raw bytes through proxies.
- The code uses `Clock.fixed` for deterministic tests; production needs synchronized clocks and trusted server-side timestamps.
- The audit model is not a business ledger; transaction durability/idempotency must be designed separately.
- Tests sharing sign/verify helpers can share canonicalization bugs. Use cross-language golden fixtures and end-to-end tests against real gateways.
- Checking `events.toString()` omits secret strings is only a **sanity check**, not proof that production logging pipelines never leak.

## 10. Secret Access Audit Test Matrix

### 10.1. Separating Material Reads, Cache Access, and HMAC Outcomes

| Case | Material source | Authentication result | Audit distinctions required |
|---|---|---|---|
| A1 — Cold cache, ACTIVE key, valid MAC | Secret Manager read | `AUTHENTICATED` if fresh nonce | `SECRET_MATERIAL_READ_ALLOWED` (provider) + `CACHE_MISS` (app) + `HMAC_AUTHENTICATED` (app) |
| A2 — Warm cache, ACTIVE key, valid MAC | Cache hit | `AUTHENTICATED` if fresh nonce | **Never fabricate a new provider read**; `CACHE_HIT` and authn event |
| A3 — Cold cache, bad MAC | Provider read of candidate secret may occur | `MAC_MISMATCH` | Read actor is verifier workload; client claim stays unverified |
| A4 — Warm cache, bad MAC | Cache hit | `MAC_MISMATCH` | App cache-use differs from HMAC authenticated |
| A5 — Nonexistent key | No valid version | `KEY_NOT_FOUND` | Log no successful material read |
| A6 — REVOKED key still in cache | Must not use cached bytes to verify | `KEY_REVOKED` | Terminal key-state event; never accept MAC just because material is cached |
| A7 — VERIFY_ONLY key within deadline | Provider/cache for old version | May authenticate | Log exact version/role to aid migration |
| A8 — VERIFY_ONLY key past deadline | Do not fetch merely to try | `KEY_EXPIRED` | Version/state from trusted metadata |
| A9 — Timestamp too old | May reject before fetch | `TIMESTAMP_OUT_OF_WINDOW` | Never count as authenticated |
| A10 — Nonce already used, valid MAC | Provider read or cache hit | `REPLAY_NONCE` | Secret may have been used, **not an authn success** |
| A11 — Nonce store unavailable | MAC may be valid | Reject / fail closed | `NONCE_STORE_UNAVAILABLE`; zero business execution |
| A12 — Secret Manager access denied | No plaintext received | Reject | Provider `READ_DENIED` with workload actor, zero secrets |
| A13 — Secret Manager timeout | No plaintext received | Reject | Sanitized provider/app `READ_ERROR` |
| A14 — Mandatory audit sink down | Must not return success | Fail closed | Un-auditable status; never claim event persisted |
| A15 — Cache expired, version still active | Provider re-fetches | Per MAC/nonce outcome | `CACHE_MISS` + new provider read |
| A16 — Key rotation to v8 | Provider fetches v8 if cold | Per new key state/secret | `targetVersionId=v8`; never conflate with mutable alias |
| A17 — Key revoked after caching | Material lingers in RAM temporarily | Reject | Revocation policy overrides cache hit |
| A18 — Client B uses same nonce as A | Secret B/version B | May authenticate within own scope | Distinguish authenticated client/audience |
| A19 — Authenticated A calls B's resource | Leaves secret access decision unchanged | `AUTHORIZATION_DENIED` | Authn success yet authz deny |
| A20 — Ambiguous side effect from timeout | Cannot infer from HMAC alone | Requires reconciliation | Authentication audit differs from ledger/idempotency |

Each case needs **independent expected events**, not just checking “logs are non-null.” Specifically, A3 must never be misread as “the client with a bad MAC **read the secret**”: the provider read actor remains the **server workload**, not the self-claimed principal.

### 10.2. Key ID and Version Isolation

Property tests:

- With identical string `keyId=k1` across tenants A and B, metadata lookup must return the **exact audience/client/version**, never fetching the wrong secret.
- For one client with two keys during rotation, a MAC computed with secret v6 never verifies against v7.
- Material read audit `secretRecordId/v6` differs from `secretRecordId/v7`; never log only mutable alias `latest`.
- While revoked version v6 lingers in cache, never use it to accept new requests.
- If a request mutates `key_id` after signing, expected MAC fails or lookup rejects.
- When a workload lacks IAM permission for production version v7, `READ_DENIED` **returns zero secret bytes**.
- Key selection must never iterate sequentially across the secret store, avoiding cross-tenant confusion, timing oracles, and amplification DoS.
- Registering a new key emits **lifecycle events and immutable version metadata**, never reusing record IDs to erase history.

### 10.3. Negative Tests for HTTP/Gateways

| Input / mutation | Risk | Expected |
|---|---|---|
| Two `Authorization` fields | Gateway/backend picks first vs. last | Reject multiplicity before secret lookup |
| Duplicate `X-Nonce` / `X-Timestamp` | Two layers parse differently | Reject |
| Client header `X-Verified-Client: merchant-admin` | Spoofs principal | Strip at ingress; never trust for secret lookup |
| `X-Key-Id` contains CR/LF | Log injection / request smuggling | Reject at HTTP parsing |
| Gateway decodes/reorders query before verification | Canonical bytes change | MAC fails or verify at exact boundary |
| Proxy reserializes JSON body | SHA-256 of raw bytes changes | MAC fails per contract |
| CDN caches response pre-authn | Bypasses verified principal | Disable improper public caching |
| Gateway auto-retries POST with same nonce | Replay triggered | Retries must re-sign fresh timestamp/nonce, keeping idempotency key for same intent |
| Gateway rewrites signed request ID | HMAC fails | Use dedicated server `edgeRequestId` |
| HTTP/1.1↔HTTP/2 mapping | `:method`/`:path` differ from origin-form | Cross-protocol golden fixtures |
| Proxy logs raw `Authorization` | Leaks credentials/tags | Redact before logging |
| Gateway and backend key-state caches diverge | Revoked key still verifies on stale node | Policy/version consistency, invalidation/fail-safe |

**Integration tests** should traverse a production-like path: SDK → TLS/WAF → gateway → verifier → metadata/secret stores → nonce store → authorization. Compare **raw method/target/headers/body** and event IDs across every tier using **non-sensitive test data**.

### 10.4. Load, Concurrency, Multi-AZ, and Failover

1. Send 100 HTTP attempts for the same key into an empty cache. In a single-JVM synchronized demo, only one fetch occurs; in production across multiple nodes, **one fetch per node** may happen per policy. Audits must reflect **actual events**, never promising a cluster-wide count of 1 without distributed single-flighting.
2. Send 100 attempts with fresh nonces: `HMAC_AUTHENTICATED` counts exceed provider reads; metrics must track exact sources.
3. Send 100 attempts with **the same nonce** across multiple verifiers; require **at most one** to succeed via cluster-wide atomic nonce reservation.
4. Revoke a key while multiple nodes hold caches. Within the propagation SLA, all nodes must enforce key-state policy; test stale caches and races.
5. Sever network to Secret Manager: cache hits may proceed **only while key policy and cache lease remain valid**; cache misses must fail closed, never using fallback secrets.
6. Block the audit sink: if auditing is mandatory, release no new material and return no authenticated success; if durable queuing is permitted, verify events actually persisted in the queue.
7. Break KMS decrypt: app logs no ciphertext/plaintext/errors containing material, and never picks another secret “to keep working.”
8. Have the audit exporter retry the same `eventId`: sink must not double-count.
9. Inject clock drift: `occurredAt` stays server time recorded at source, while `X-Timestamp` remains a signed claim.
10. Point a key alias to a new immutable version without mixing old and new material versions in the cache key.
11. Cut provider/access log delivery to SIEM during a regional outage: verify alerts, queue lag, and replay/dedup on recovery.
12. Run concurrent key rotation and request verification: metadata state updates must apply at a consistent boundary.

### 10.5. Audit Sink Failures: Never Muddy the Semantics

A common bug:

~~~text
service:
  result = secretManager.getSecretValue()
  log("READ_ALLOWED")  // logging fails, yet service still returns bytes
  return result
~~~

If policy mandates durable auditing before releasing plaintext, that pattern **violates policy**. Use managed provider audit logs and/or a service with transactional/durable intent logging. The Java example here only illustrates an audit callback **before returning a copy**; it **does not provide an atomic transaction across an external Secret Manager and a real audit sink**. Logging a success event before return proves only that the provider/adapter decided to release material, not that the consumer actually used it.

When proof matters, define stages cleanly:
- `ACCESS_REQUESTED`: an attempt started, possibly without plaintext yet.
- `ACCESS_ALLOWED`: policy permitted it.
- `MATERIAL_DELIVERED`: material left the provider boundary per provider semantics.
- `MATERIAL_USED`: application initiated MAC/decrypt; does not imply MAC match.
- `AUTHENTICATED`: request passed full verifier/freshness/nonce checks.
- `BUSINESS_COMMITTED`: established only from transaction/ledger, never inferred from access events.

Never reuse a single `success=true` across all stages.

## 11. Playbook for Investigating Anomalous Secret Access

### 11.1. Signals to Watch

| Signal | Possible hypothesis | How to verify |
|---|---|---|
| New actor reads many production secrets | Compromised IAM / overly broad permissions | IAM identity, source, policy, change approvals |
| Sudden spike in `GetSecretValue` | Cache flush, autoscaling, lookup attack, or leak | Deployment events, cache miss rates, request outcomes |
| Material reads outside operating hours | Break-glass, scheduled job, or abuse | Ticket/approval, SSO, workload identity |
| Reads of `REVOKED` secrets | Stale config, unauthorized access, testing/rollback | Key lifecycle events, client/cache state |
| App shows cache hits without provider events | Potentially normal | Check cache load history, leases, versions |
| Provider reads ALLOWED while HMACs keep failing | Candidate key lookups from forged traffic or SDK mismatch | Correlation, signed canonical contract, rate limits |
| Authentications with old key after deadline | Stale key-store state | Region/node/version, revocation propagation |
| Audit queue lag / dropped events | Loss of forensic visibility | Exporter health, durable buffer, alerts |
| Raw secret/tag/body spotted in SIEM | Logging leak | Trace sources, lock down access, rotate credential |
| Key ID scanning from Internet | Enumeration/DoS | Claimed vs. verified, throttling, uniform external errors |

### 11.2. Response Workflow for Suspected Shared Secret Exposure

A practical playbook (adapted to org policy):

1. **Detect and triage:** identify event types, provider actor/source, secret record/version, whether plaintext may have been returned, and SIEM/audit retention.
2. **Preserve evidence:** secure platform logs, access-policy edits, key lifecycle metadata, app events, and event IDs in integrity- and access-protected storage.
3. **Contain:** identify affected audiences/clients/key versions and workloads with read access; never paste raw secrets into tickets.
4. **Restrict permissions:** revoke unnecessary IAM grants, disable compromised workload identities/service tokens, apply quotas where appropriate.
5. **Rotate/revoke:** issue new secrets via secure workflows, cut off old secrets, and synchronize key-store state / cache invalidation.
6. **Check for forged requests:** correlate authenticated events, key IDs, timestamp skew, nonce outcomes, and authorization/ledgers; leaked secrets let attackers craft new requests with new nonces.
7. **Remediate leak source:** app logs, environment variables, debug endpoints, heap dumps, CI/CD, backup policies, KMS policies.
8. **Verify recovery:** negative tests with revoked keys, provider `DENIED` for unauthorized actors, multi-node cutover, and audit sink delivery.
9. **Postmortem:** update threat model, IAM least privilege, alert thresholds, incident playbook, and client communications per policy.

**Nonce anti-replay cannot save a compromised secret**: attackers can sign fresh HMACs with fresh timestamps/nonces. Require key revocation and authorization/rate limits, not merely blocking seen nonces.

### 11.3. Break-Glass Audits Must Be Stronger Than Normal Reads

When an operator needs emergency access:

~~~text
actorType             = HUMAN
actorId               = authenticated SSO identity
operation             = BREAK_GLASS_SECRET_ACCESS
targetSecretRecordId  = opaque record identifier
targetVersionId       = immutable version
reasonCode            = INCIDENT_RESPONSE
approvalId            = approved ticket / dual approval if required
sessionId             = restricted emergency session
mfaState              = verified
expiresAt             = short-lived elevation deadline
outcome               = ALLOWED / DENIED / ERROR
notified              = security responders
~~~

Verify authorization before releasing plaintext; bound scope and duration, trigger near-real-time alerts, audit afterwards, and revoke elevation post-incident. Never log merely `actor=admin` — shared roles lack individual accountability.

### 11.4. Evidence Map

| Source | Trustworthiness / question answered | Limitation |
|---|---|---|
| Provider IAM/KMS logs | Which authenticated workload called the provider API? | Misses in-app cache uses |
| Application cache events | Which version did the process use? | Compromised app can forge/drop logs |
| HMAC authentication events | Which requests passed MAC/freshness/nonce? | Shared secrets lack non-repudiation |
| Key lifecycle events | When did key state/policy change, and by whom? | Cannot prove all RAM copies were erased |
| Authorization events | Who had action/resource permission? | Does not prove business commit |
| Business ledger/outbox | Which transactions actually committed? | Does not replace security provenance |
| Change approvals/CI deploys | Did events coincide with a change window? | Must verify approval authenticity |
| Audit integrity proofs | Were event histories altered or deleted? | Depends on how log-signing keys are protected |

## 12. Common Mistakes

1. **Attributing Secret Manager reads to HTTP `client_id`:** the true actor is the IAM-authenticated workload/API caller.
2. **Using provider-read counts as HTTP request counts:** caches serve many MAC verifications per fetch.
3. **Tagging app-emitted events with `provenance=PLATFORM`:** fabricates false trust.
4. **Not distinguishing material reads from metadata lookups:** obscures sensitivity levels.
5. **Using one `keyId` field for HMAC keys, KMS wrapping keys, and secret versions:** creates forensic ambiguity.
6. **Omitting immutable versions:** cannot tell which exact secret bytes were returned.
7. **Logging secrets/expected MACs/raw `Authorization` for debugging:** creates self-inflicted leaks.
8. **Putting IAM tokens or Secret Manager credentials in app audits:** credential disclosure.
9. **Giving verifiers list/export/delete access across all secrets:** violates least privilege.
10. **Trusting request `purpose` headers to authorize secret reads:** clients can self-assert them.
11. **Seeing `GetSecretValue ALLOWED` and assuming the client authenticated:** MAC may still mismatch.
12. **Seeing `MAC_VERIFIED` and skipping timestamps/nonces:** replays still have valid tags.
13. **Accepting `REVOKED` keys because cache still holds material:** bypasses key policy.
14. **Setting unbounded cache TTLs with no invalidation:** prolongs abuse of revoked credentials.
15. **Falling back to old secrets on KMS timeouts:** risks using revoked keys or wrong tenants.
16. **Trusting client-supplied `X-Verified-Client`:** spoofs principals and corrupts audits.
17. **Omitting client/key ID from canonical bytes:** lets attackers swap selectors outside the signed message.
18. **Logging only HTTP 401 with no reason/stage:** obscures IAM denied vs. bad MAC vs. stale timestamp.
19. **Using `claimedKeyId` as an unbounded metric label:** lets attackers trigger cardinality explosions.
20. **Concatenating raw headers in loggers without escaping:** enables log injection and parser confusion.
21. **Not testing audit sink outages:** assumes events persisted when only in RAM.
22. **Dropping audits silently under high log volume without policy:** creates guaranteed blind spots.
23. **Treating `Arrays.fill` as total erasure across the JVM:** impossible to guarantee.
24. **Claiming HMAC provides absolute non-repudiation:** both server and client hold the shared secret.
25. **Assuming authn pass equals authz pass:** resource ownership and actions still require checks.
26. **Confusing nonce TTL with secret lease TTL:** different goals and threat windows.
27. **Not auditing break-glass usage or IAM grant edits:** leaves high-risk material reads unexplained.
28. **Not retaining key version tombstones:** forensics cannot interpret logs after rotation/deletion.

## 13. Hands-On Exercises

**Exercise 1 — Actor vs. client.** A request declares `client_id=merchant-a`; verifier `svc-verifier-prod` reads the secret from the provider via IAM and the MAC fails. Who is the actor of `SECRET_MATERIAL_READ_ALLOWED`? In the request audit, is `verifiedClientId` populated or null?

**Exercise 2 — Cache.** A verifier handles 10,000 requests yet calls Secret Manager only 5 times. Are 9,995 audit records necessarily missing? Distinguish per-material-read from per-secret-use requirements.

**Exercise 3 — KMS.** A secret is encrypted by wrapping key K1; the HMAC client has credential key ID C1 and secret version V1. Design an event separating all three IDs so independent rotations never confuse investigations.

**Exercise 4 — Metadata.** The server only looks up key record state and secret locator without decrypting. May it emit `SECRET_MATERIAL_READ_ALLOWED`? What should it log instead?

**Exercise 5 — IAM.** Design a policy for `svc-hmac-verifier-prod` reading only HMAC secrets of the production audience; should it receive `RotateSecret` or `DeleteSecret`?

**Exercise 6 — Denied.** An unauthorized workload calls Secret Manager `GetSecretValue`. Which event fires? How do you verify zero plaintext crossed the controlled boundary?

**Exercise 7 — Audit sink.** If policy mandates durable auditing before releasing material and the sink is down, can cached secrets still be returned? What must the policy define for per-use vs. per-read?

**Exercise 8 — Rotation.** Client A has `VERIFY_ONLY` key old and `ACTIVE` key new. A request using old arrives past deadline while its secret stays cached. What must the authn outcome be?

**Exercise 9 — Replay.** MAC matches and cache hits, yet the nonce was already used. Can `SECRET_CACHE_HIT` be true while `HMAC_AUTHENTICATED` is false? Why?

**Exercise 10 — Canonical request.** Add key ID, audience, and method/raw URI to the signing contract. Why exclude raw `Authorization` containing the signature from canonical bytes?

**Exercise 11 — Gateway.** A proxy rewrites raw queries or JSON bodies. How do HMAC audits vs. cache/provider audits diverge?

**Exercise 12 — Incident.** A break-glass operator reads a secret in production. List the required actor, target version, MFA, approval, duration, reason, outcome, and alerts.

**Exercise 13 — Privacy.** A developer logs `SHA-256(raw secret)` in every event. How is that hash still sensitive metadata? What lower-risk identifier should be used?

**Exercise 14 — Multi-region.** One region revoked a key while another holds cached `ACTIVE` metadata. How do you prevent out-of-policy acceptances? Which version audits are needed?

**Exercise 15 — HSM.** If HMACs run completely inside an HSM via opaque handles so the app never sees plaintext, which operation types replace `SECRET_MATERIAL_READ_ALLOWED` in the event taxonomy?

**Exercise 16 — Audit integrity.** An exporter retries sending the same event twice and the sink stores both. Propose `eventId`/deduplication, append-only integrity, and missing-event alerts.

**Exercise 17 — Java.** Extend the demo with `SecretCache.invalidate` emitting a safe `SECRET_CACHE_EVICTED` event. If the audit sink is down during invalidation, should the cache still wipe the entry? Explain fail-safe behavior.

**Exercise 18 — Attribution.** An HMAC tag matches key v7. Does that prove the merchant alone could have created the request when the server also holds the shared secret? What extra evidence controls are needed?

**Exercise 19 — Idempotency.** A client retries a payment with a fresh nonce/timestamp/HMAC while keeping the old idempotency key. How many authentication audit attempts appear vs. how many commits in the business ledger?

**Exercise 20 — Threat model.** A credential read was permitted for a service account, yet came from an unknown pod. Describe how to investigate using provider audits, workload attestation, deployment logs, IAM policies, and alerts.

## 14. Production Deployment Checklist

| Area | Must verify |
|---|---|
| **Inventory** | Every secret has an opaque immutable record/version ID, audience/client owner, and purpose policy |
| **Identity** | Provider audit actors are workload/human IAM principals, never raw HMAC client claims |
| **IAM** | Least privilege, tenant/environment isolation, workload identity, separated rotate/delete permissions |
| **Material access** | `GetSecretValue`/`Decrypt` record exact provenance, outcome, version, actor, and policy |
| **Cache** | Cache hits distinct from platform reads, keys include immutable versions, explicit TTL/revoke invalidation |
| **Memory** | No `String` secrets, best-effort zeroization, protected heap dumps/debugging |
| **Secret transport** | TLS/mTLS channels, zero plaintext in errors/logs/metrics |
| **Signing contract** | Method, raw URI/query, content type, client/key ID, timestamp, nonce, raw body hash all signed |
| **MAC** | Full 32-byte HMAC-SHA-256 tag, strict Base64URL, `MessageDigest.isEqual` |
| **Key state** | `ACTIVE/VERIFY_ONLY/REVOKED` enforced via server-managed time and trusted store |
| **Replay** | Epoch-second timestamps, CSPRNG nonces, atomic per-authenticated-client store, TTL covering full window |
| **Authn/authz** | Principal established only after MAC/freshness/nonce; resource permissions checked separately |
| **Event schema** | Version, `eventId`, `occurredAt`/`ingestedAt`, actor, provenance, operation/outcome, target/version |
| **Correlation** | Edge request ID, provider request ID, app trace ID with explicit source/trust |
| **Sensitive fields** | Never log secrets, tags, raw `Authorization`, bodies, or tokens |
| **Logging security** | Structured serialization, escaping, bounds, privacy controls, and rate limiting |
| **Durability** | Append-only/immutable when required, durable queues/outboxes, retries/dedup, lag alerts |
| **Break-glass** | MFA, approvals, time-bound elevation, notifications, post-incident review |
| **Key lifecycle** | Created/rotated/revoked/destroyed, actor distinct from target, immutable versions/tombstones |
| **Gateway** | Signed fields preserved, duplicate headers rejected, no trusted client-supplied principal headers |
| **Multi-node** | Clock consistency, key-state propagation, shared nonce atomicity, audit events across all regions |
| **Testing** | Wrong MAC, stale, replay, denied secret reads, sink failures, cache hits/misses, rotation/revocation |
| **Governance** | Audit retention, access reviews, privacy, incident response, controlled exports |

## 15. Conclusion

**Auditing secret access** is not merely adding `logger.info("key read")`. It must answer **which true actor** accessed **which secret record/version**, via **which operation (plaintext/metadata/cache/management)**, with **what outcome**, under **which provenance**, and protected at **what log security level**.

In HMAC request authentication, **the workload reading the secret** and **the HMAC client sending the request** are two different principals. A provider `GetSecretValue` event does not prove a client authenticated; an application `CACHE_HIT` is not a provider read; a matching MAC does not validate timestamps/nonces; and successful authentication grants no blanket permissions across resources. Crucially, secrets can still linger in RAM after revocation or have leaked earlier, so auditing must work alongside IAM, key rotation, cache invalidation, least privilege, incident response, and authorization.

An investigable implementation combines a **clear event taxonomy**, **actor/provenance/immutable secret versions**, **no-secret logging**, **durable tamper-resistant audits**, **atomic anti-replay**, and multi-node/gateway failure tests. HMAC with shared secrets authenticates requests, yet **does not inherently deliver non-repudiation** and never replaces business idempotency or ledgers.

**References:**

- [RFC 2104 — HMAC: Keyed-Hashing for Message Authentication](https://www.rfc-editor.org/rfc/rfc2104): MACs based on shared secrets.
- [RFC 4231 — HMAC-SHA-256 Test Vectors](https://www.rfc-editor.org/rfc/rfc4231): reference values for verifying base HMAC primitives.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): HTTP methods, authorization, and semantics.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): message framing and header parsing.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): pseudo-headers and gateway translations.
- [RFC 9421 — HTTP Message Signatures](https://www.rfc-editor.org/rfc/rfc9421): reference standard, **distinct from** custom contract `hmac-secret-audit-v1`.
- [RFC 4648 — Base-N Encodings](https://www.rfc-editor.org/rfc/rfc4648): Base64URL/padding/canonical encoding.
- [NIST SP 800-92 — Guide to Computer Security Log Management](https://csrc.nist.gov/pubs/sp/800/92/final): building and operating log security.
- [NIST SP 800-57 Part 1 — Recommendation for Key Management](https://csrc.nist.gov/pubs/sp/800/57/pt1/r5/final): key policies and lifecycle.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): what to log/avoid, log injection, log protection.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): access control, management, and secret protection.
- [Java SE 17 — javax.crypto.Mac](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/javax/crypto/Mac.html): JCA `HmacSHA256`.
- [Java SE 17 — MessageDigest](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/security/MessageDigest.html): SHA-256 and `isEqual`.
- [Java SE 17 — SecureRandom](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/security/SecureRandom.html): nonces and event identifiers.
- [Java SE 17 — Clock](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/time/Clock.html): UTC/fixed clocks for testing.
- [Java SE 17 — ConcurrentHashMap](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/ConcurrentHashMap.html): atomic `compute` within a JVM.
- [Redis — SET command](https://redis.io/docs/latest/commands/set/): `NX`, `EX`, and `PX` for atomic nonce stores.
