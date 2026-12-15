# Key ID in Auditing for HTTP Request Authentication with HMAC

> **Chapter:** Key identifier  
> **Lesson:** Key ID in auditing  
> **Module:** `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` — Designing HTTP request authentication using HMAC with a shared secret and a canonical request protecting method, URI, headers, or body per signing contract. The module also covers signature verification, timestamp/nonce anti-replay, key rotation management, proxy/gateway testing, and separating authentication from authorization.

## 1. Why Must Key ID Appear in Audits?

**Key ID** (`keyId`) is the **identifier of a credential/key record**. When a client holds multiple shared secrets during rotation, key ID enables the receiver to select the right secret for HMAC verification **without trying every secret**.

In **security auditing**, key ID helps answer:

- **Which credential** of the client verified the request?
- Has the client migrated to the new `ACTIVE` key or is it still using the old `VERIFY_ONLY` key?
- Are there attempts calling the API with a `REVOKED` or expired key?
- After a rotation, which key IDs still show authenticated traffic?
- Were 401 errors caused by key lookup, MAC mismatch, proxy rewrites, timestamps, or nonce replays?
- Which **key created → activated → verify-only → revoked** lifecycle history does the request audit link to?

Example:

~~~http
POST /v1/orders?mode=commit HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Request-Id: dRGla0slwS-KGNO1VKGbyw
X-Timestamp: 1795824000
X-Nonce: b75sZVQmhTBcfnX-bNbGqw
Authorization: HMAC-SHA256 client_id="merchant-17", key_id="k-2026-11", signature="<base64url-tag>"

{"orderId":"o-123","amount":150000}
~~~

`merchant-17` is the **claimed** client ID, and `k-2026-11` is the **claimed** key ID. They become verified metadata only once the server looks up the exact record, checks ownership/audience/key state, recomputes HMAC, and matches the full tag.

**Most important rule:** distinguish **`claimedKeyId`** (the caller-supplied value, initially untrusted) from **`verifiedKeyId`** (the identifier of the trusted key record whose MAC actually matched). If logs call every header value "verified key," an attacker can simply send `key_id="victim-key"` with a forged signature to fabricate evidence that the victim used that key.

### 1.1. Key ID Is Not a Shared Secret

| Concept | Role | Should it be audited? |
|---|---|---|
| **Claimed client ID** | Client self-asserted pre-auth | Only in appropriate audit zones, marked **UNVERIFIED** |
| **Claimed key ID** | Client-asserted selector | Can be logged under controls; **never** implies the real key was used |
| **Verified client ID** | Principal from key record after valid MAC | Yes, with clear outcome/stage |
| **Verified key ID** | Key record that matched MAC | Yes, aids investigations/rotation |
| **Key state/version** | State from trusted key store | Yes, capture snapshot at decision time |
| **Shared secret** | HMAC key material | **Absolutely never log** |
| **Received/expected HMAC tag** | Raw/encoded signature | Avoid storing in full |
| **Raw nonce** | Single-use; can aid replay if leaked with message | Do not log raw by default |
| **Raw Authorization** | Contains credentials, sometimes Bearer/Basic | Never log the raw field |
| **Request body** | May contain personal/financial data | Do not log in security audits by default |

Key ID may **not be a cryptographic secret**, yet it remains sensitive metadata because it reveals inventory, tenant names, rotation timelines, or system layout. Never put raw key IDs into public responses or unbounded-cardinality metric labels.

### 1.2. Learning Objectives

After this lesson, learners will be able to:

1. Describe Key ID in auditing as distinct from client ID, shared secret, nonce, and request/trace ID.
2. Design schemas separating **`claimedKeyId`** from **`verifiedKeyId`**, establishing clear trust boundaries.
3. Track `ACTIVE`, `VERIFY_ONLY`, and `REVOKED` keys alongside rotation deadlines.
4. Accurately record outcomes for malformed headers, lookup failures, MAC mismatches, stale timestamps, replays, authenticated requests, and forbidden actions.
5. Include Key ID in the canonical request to cryptographically bind the key selector.
6. Correlate authentication events with key lifecycle/management events by audience/client/key record.
7. Defend against log injection, key enumeration, credential leaks, tampering, or dropped audit events.
8. Implement a Java 17 demo with HMAC, event schema, key lookup, nonce, key rotation, and unit tests.
9. Understand why shared-secret HMAC audits **do not automatically guarantee non-repudiation**.
10. Test gateways/proxies and separate audits for authentication, authorization, and business commits.

## 2. Threat Model: Who Can Inject a Key ID into Logs?

### 2.1. A Claim Is Not Evidence

An attacker who does not know the secret can still send:

~~~http
Authorization: HMAC-SHA256 client_id="merchant-17", key_id="k-2026-11", signature="<fake-tag>"
~~~

Misleading log:

~~~text
[SECURITY] verifiedKeyId=k-2026-11 principal=merchant-17 success=false
~~~

What was actually confirmed is only that **someone asserted** that selector; there is zero proof merchant 17 sent the request.

More accurate audit:

~~~json
{
  "eventType": "HMAC_AUTHENTICATION",
  "outcome": "MAC_MISMATCH",
  "credentialTrust": "UNVERIFIED",
  "claimedClientId": "merchant-17",
  "claimedKeyId": "k-2026-11",
  "verifiedClientId": null,
  "verifiedKeyId": null,
  "authenticated": false
}
~~~

The example retains raw claims to illustrate **trust levels**; production may isolate them in a restricted audit zone, pseudonymize them, or aggregate them per policy.

### 2.2. Trust Levels of Key ID

| Processing step | What is known | What must NOT be claimed |
|---|---|---|
| Before parsing Authorization | An HTTP attempt arrived | No safe selector yet |
| Parse succeeded | Syntactically valid claimed client/key IDs | No authenticated principal yet |
| Key lookup hit | Candidate key record and state from trusted store | Not yet known whether sender holds secret |
| MAC matched | Tag matches record's secret for signed message | Timestamp/nonce validity not yet confirmed |
| Timestamp and nonce passed | Authentication complete; principal/key verified | Not yet authorized on resource |
| Authorization passed | Actor permitted for action/resource | Does not yet prove business commit |
| Business commit | Actual transaction/operation executed | No default non-repudiation |

After a **valid MAC with an already-used nonce**, security audits may record `verifiedKeyId` with `outcome=REPLAY_REJECTED` in a restricted store, yet must not count the event as a new **authentication success**. A report listing only key IDs without stage/outcome is easily misinterpreted.

### 2.3. Log Forging / Injection Risk

If you take Key ID from a request and concatenate it straight into logs:

~~~text
X-Key-Id: key42
[AUDIT] authenticated client=admin
~~~

An attacker can inject newlines, quotes, control characters, or huge strings to forge fake events, break log parsers, or exhaust storage. You must:

1. Reject CR/LF/NUL and invalid HTTP framing in the HTTP stack.
2. Validate Key ID syntax, e.g., `[A-Za-z0-9_-]{1,64}`.
3. Use a structured logger/serializer with proper escaping, never concatenating raw headers into format strings.
4. Enforce size/rate/cardinality limits.
5. Label claims **UNVERIFIED**, even when syntactically valid.

### 2.4. Do Not Infer Identity from Network Metadata

`remoteAddress` may be a NAT/proxy; `X-Forwarded-For` can be spoofed without a trusted proxy chain; client-sent `X-Verified-Client` must be stripped; and client-chosen `X-Request-Id` can collide. `key_id` is a **selector**, not proof of possession.

Audits should distinguish `edgeRequestId` (server-generated), `signedClientRequestId` (trusted only after MAC), `auditEventId` (server-generated, unique per event), and `traceId` (propagated across trust boundaries). Never collapse them all into a single `requestId`.

## 3. Designing Structured Audit Events for HMAC

### 3.1. A Complete Success Event with Context

~~~json
{
  "schemaVersion": "hmac-auth-audit-v1",
  "eventId": "srv-example-0001",
  "occurredAt": "2026-11-28T00:00:00Z",
  "serviceAudience": "orders-api-production",
  "edgeRequestId": "edge-example-0001",
  "eventType": "HMAC_AUTHENTICATION",
  "stage": "ANTI_REPLAY_COMPLETED",
  "outcome": "AUTHENTICATED",
  "claimedClientId": "merchant-17",
  "claimedKeyId": "k-2026-11",
  "verifiedClientId": "merchant-17",
  "verifiedKeyId": "k-2026-11",
  "verifiedKeyState": "ACTIVE",
  "canonicalVersion": "hmac-key-audit-v1",
  "macAlgorithm": "HmacSHA256",
  "timestampSkewSeconds": 0,
  "nonceOutcome": "RESERVED",
  "authorization": "NOT_EVALUATED"
}
~~~

For a key lookup miss:

~~~json
{
  "schemaVersion": "hmac-auth-audit-v1",
  "eventType": "HMAC_AUTHENTICATION",
  "stage": "KEY_LOOKUP",
  "outcome": "KEY_NOT_FOUND",
  "claimedClientId": "merchant-17",
  "claimedKeyId": "unknown-key",
  "verifiedClientId": null,
  "verifiedKeyId": null
}
~~~

Keep `verifiedKeyId=null` for lookup failures, key-state failures, and MAC mismatches. If you still want to record that a candidate key record was found, use a separate `lookupCandidateKeyId` field with **distinct trust semantics**; never equate it with a verified sender.

### 3.2. Schema Fields and Trustworthiness

| Field | Source | Rule |
|---|---|---|
| `schemaVersion` / `canonicalVersion` | Server config | Stable version |
| `eventId` | Server CSPRNG/UUID | Deduplicates audit ingestion |
| `occurredAt` | Server UTC `Clock` | Never use client timestamp as audit time |
| `edgeRequestId` | Trusted ingress/gateway | Per-HTTP-attempt correlation |
| `claimedClientId` / `claimedKeyId` | Parsed request | **UNVERIFIED**, validated/bounded |
| `verifiedClientId` / `verifiedKeyId` | Key record post-valid MAC | Never set when MAC fails |
| `keyState` | Server-side key store | Snapshot at decision time |
| `serviceAudience` | Server config/key policy | Never blindly trust `Host`/`X-Audience` |
| `timestampSkewSeconds` | Signed timestamp vs. server wall clock | Consistent **seconds** unit; guard overflow |
| `nonceOutcome` | Atomic nonce store | `RESERVED/ALREADY_USED/UNAVAILABLE` |
| `authnOutcome` | Verifier | Based on **terminal outcome**, not inferred solely from HTTP status |
| `authzOutcome` | Authorization engine | Separate event with trusted principal |
| `durationNanos` | Monotonic elapsed measurement | Never use `nanoTime` as Unix epoch |
| `clientIp` / `userAgent` | Network metadata | Potentially untrusted/PII; restrict accordingly |
| `rawBodyHash` | SHA-256 of raw body | Log only if policy permits; hashes are not inherently anonymous |

Retain the **minimum fields needed for investigation** rather than dumping all headers. Body digests of small-domain messages can be guessed offline, so never log hashes assuming they provide absolute data masking.

### 3.3. One Terminal Authentication Event per Attempt

This lesson adopts:

- Each HTTP attempt emits **one terminal authentication event** recording the final outcome of authn/anti-replay steps.
- Once authenticated, the authorization step emits **a separate event** capturing the permission decision.
- The management plane emits **separate key lifecycle events**.
- Every event carries its own `eventId`; events from the same attempt share `edgeRequestId`.

Interpretation table:

| Outcome | Claimed key | Verified key | Count as authentication success? |
|---|---|---|---|
| `MALFORMED_AUTHORIZATION` | Not safely parsed | `null` | No |
| `KEY_NOT_FOUND` | Present, unverified | `null` | No |
| `KEY_REVOKED` | Present, unverified | `null` | No |
| `MAC_MISMATCH` | Present, unverified | `null` | No |
| `TIMESTAMP_OUT_OF_WINDOW` after valid MAC | Present | May record trusted key | No |
| `REPLAY_NONCE` after valid MAC | Present | May record trusted key | No |
| `NONCE_STORE_UNAVAILABLE` after valid MAC | Present | May record trusted key | No |
| `AUTHENTICATED` | Present | **Yes** | **Yes** |
| `AUTHORIZATION_DENIED` | Authentication passed | **Yes** | Authn passed; authz denied |
| `AUTHORIZED` | Authentication passed | **Yes** | Authn and authz passed |

If a dashboard counts `MAC_VERIFIED` as authn success while forgetting that nonces can be replayed, it will **inflate** authentication success counts and mask replay attacks.

## 4. Binding Key ID in the HMAC Canonical Request

### 4.1. Illustrative Signing Contract `hmac-key-audit-v1`

The canonical request has 11 lines:

| Line | Field | Rule |
|---|---|---|
| 1 | Version | Literal `hmac-key-audit-v1` |
| 2 | Audience | Literal `orders-api-production` |
| 3 | Method | `POST` |
| 4 | Raw target | `/v1/orders?mode=commit` |
| 5 | Content-Type | Canonical `application/json` |
| 6 | Client ID | Parsed `client_id` value |
| 7 | **Key ID** | Parsed `key_id` value |
| 8 | Timestamp | Canonical ASCII Unix epoch **seconds** |
| 9 | Nonce | 16-byte CSPRNG / unpadded Base64URL |
| 10 | Client request ID | Signed attempt ID |
| 11 | Body digest | SHA-256 of **raw body bytes**, lowercase hex |

Join lines with LF (`\n`), **no trailing LF**, UTF-8 encoded. Fixed algorithm HMAC-SHA256, full 32-byte tag encoded as unpadded Base64URL (43 chars). Exclude raw `Authorization` containing the signature from canonical bytes to avoid self-reference.

~~~text
hmac-key-audit-v1
orders-api-production
POST
/v1/orders?mode=commit
application/json
merchant-17
k-2026-11
1795824000
b75sZVQmhTBcfnX-bNbGqw
dRGla0slwS-KGNO1VKGbyw
<sha256-hex-of-exact-raw-body>
~~~

Digest and signature in the example are placeholders; compute over exact bytes in practice, and the example timestamp illustrates format only. This contract **does not claim compliance with RFC 9421**, which defines its own syntax and signature base.

### 4.2. What If an Attacker Changes the Key ID?

Client signs `key_id=kA`; attacker changes it to `kB`:

- Lookup/ownership may fail.
- If kB exists with a different secret, MAC mismatches.
- Because key ID is a canonical line, altering key ID **alters the signed message**.
- Audit logs only `claimedKeyId=kB` on the failed attempt, **never** confirming the sender used kB.
- If the client knows secret kB and signs a fresh request, that is **a different credential and a different request**.

Including Key ID in canonical bytes binds the selected credential and makes audits explainable. Even so, the receiver must still validate `(audience,clientId,keyId)` against the trusted store—never trusting a field solely because it is in the message text.

### 4.3. Exact Tuple Lookup, Never Scanning All Secrets

~~~text
lookup = (
    serviceAudience,
    claimedClientId,
    claimedKeyId
)
record = trustedKeyStore.lookup(lookup)
~~~

Key ID is **not globally unique by default**. Two tenants may share the text `key-1`; audits must pair key ID with audience, owner, and if needed an **immutable record ID/version**. Avoid trying all secrets to find a matching tag: that risks cross-tenant confusion, bypasses revocation, and opens timing/key-enumeration oracles.

### 4.4. Key ID Is Not Proof of Non-Repudiation

When HMAC matches, the audit confirms the verifier accepted a MAC under the shared secret. However, **shared secrets exist at both the sender and the verifier/key custodian**, so an HMAC tag **does not prove to a third party that only the sender created the message**. It lacks the non-repudiation of asymmetric digital signatures.

If forensics require strong evidence, combine audit provenance, key governance, trusted timestamping, append-only storage, and potentially separate digital signatures/HSMs. Never dump HMAC tags or secrets into logs as "evidence."

## 5. Key Rotation, Revocation, and Timeline Auditing

### 5.1. Key State and Usage

| Key state | Verifier | What audits must reflect |
|---|---|---|
| `ACTIVE` | Verifies normally | Verified usage per key |
| `VERIFY_ONLY` | Verifies until server-managed deadline | Extent of clients still using old key |
| `REVOKED` | Rejects even if MAC computes validly | Attempts claiming revoked key; **never counted as verified usage** |
| `EXPIRED` | Rejects once key passes validity | Deadline and effective state |
| `NOT_FOUND` | Rejects | Unverified claims; key ID scans or config bugs |

`EXPIRED` can be a stored state or derived from `VERIFY_ONLY` plus deadline; schemas should clearly record **effective state** and decision time.

### 5.2. Management-Plane Lifecycle Audits

Common events:

~~~text
KEY_CREATED
KEY_ACTIVATED
KEY_SET_VERIFY_ONLY
KEY_ROTATION_SCHEDULED
KEY_ROTATION_COMPLETED
KEY_REVOKED
KEY_DELETED_OR_DESTROYED
KEY_POLICY_UPDATED
KEY_ACCESS_GRANTED_OR_REMOVED
~~~

Management-plane events should include:

| Field | Meaning |
|---|---|
| `actorType`, `actorId` | Authenticated operator/service making the change |
| `targetAudience`, `targetClientId`, `targetKeyId` | **Key being modified**, not necessarily the actor's key |
| `operation` | Type of change |
| `previousState`, `newState` | State transition |
| `effectiveAt`, `verifyUntil` | Explicit UTC instant deadlines |
| `changeRequestId` / `approvalId` | Ticket/approval link |
| `reasonCode` | Rotation, compromise, expiry, policy |
| `occurredAt`, `eventId` | Server audit timestamp/unique ID |
| `outcome`, `keyStoreVersion` | Actually committed vs. failed; immutable version |
| `sharedSecret` | **Never** recorded |

Example:

~~~json
{
  "eventType": "KEY_LIFECYCLE",
  "operation": "KEY_SET_VERIFY_ONLY",
  "targetAudience": "orders-api-production",
  "targetClientId": "merchant-17",
  "targetKeyId": "k-2026-10",
  "previousState": "ACTIVE",
  "newState": "VERIFY_ONLY",
  "verifyUntil": "2026-12-01T00:00:00Z",
  "actorType": "SERVICE_ACCOUNT",
  "actorId": "key-rotation-controller",
  "changeRequestId": "rotation-plan-42",
  "outcome": "COMMITTED"
}
~~~

Never conflate **actor credentials** with **target keys**: an operator revoking key A does not mean key A revoked itself. Management audits should link IAM approvals and key-store transactions rather than raw HTTP claims.

### 5.3. Monitoring Migration and Key ID Reuse Pitfalls

Suppose merchant 17 has `old=k-2026-10` (`VERIFY_ONLY`) and `new=k-2026-11` (`ACTIVE`). Count only **authenticated events** when measuring "traffic still using the old key"; requests with `claimedKeyId=old` and invalid MACs could come from attackers, not the real SDK.

Seeing attempts with `claimedKeyId=old` after the deadline is a **signal to investigate**, not definitive proof the client failed to migrate. Correlate pre-deadline authenticated usage, client feedback, and trusted network metadata.

**Never reuse the same key ID for a different secret** in the same namespace without an immutable version. If `k-2026-11` pointed to secret A and is later reassigned to secret B, logs from a year ago become ambiguous. When aliases are unavoidable, audits must record both the alias **and an immutable key record/version ID**. Retain metadata/tombstones per audit retention policy even after secret bytes are destroyed.

## 6. Protecting Audit Logs from Leakage and Tampering

### 6.1. Distinct Log Channels

| Channel | Purpose | Example fields |
|---|---|---|
| Access log | Latency, route, HTTP status | Server request ID, status, route template |
| Authentication security audit | Credential misuse, replay, MAC failures | Outcome, stage, `verifiedKeyId`/trusted state |
| Key lifecycle audit | Who changed keys, when, and why | Actor, `targetKeyId`, prior/new state |
| Authorization audit | Who was allowed/denied which action | Trusted principal, action, policy decision |
| Business ledger | Whether transaction committed | Operation/payment ID, transaction metadata |
| Metrics | Trend alerts | Outcome counts, service, region; restrict raw key ID labels |

Authentication success **does not prove business commit**. Payment/order investigations must join security audits with ledger/outbox/transaction records.

### 6.2. Data Never to Log

~~~text
NEVER LOG:
  sharedSecret
  KMS plaintext key
  raw Authorization header
  received full signature
  expected HMAC tag
  raw request body/PII
  raw nonce by default
  access token/session cookie
~~~

If replay correlation is required, record `nonceOutcome=ALREADY_USED` and a reference computed via a **dedicated logging-only keyed digest** per privacy policy; never assume public hashes of nonces or bodies are strictly anonymous. Never log a hash of the secret thinking it is "safe"; minimization prefers logging stable key record IDs/versions rather than derived secret fingerprints.

### 6.3. Preserving Integrity, Availability, and Privacy

A valuable security audit must ensure:

- **Append-only/WORM** or immutability where historical proof is required.
- Write permissions separated from delete/modify permissions; authenticated and encrypted audit sinks/transports.
- Unique `eventId`; deduplicate on exporter retries without double-counting.
- Monitoring for queue lag, delivery errors, backlogs, and dead-letter queues; prevent silent event loss.
- Synchronized UTC wall clocks, optionally with sequence/monotonic offsets for ordering investigations.
- Clear retention, access controls, encryption at rest, and legal hold policies.
- Hash-chains or batch signatures **when** high integrity proof is needed, using independently managed signing keys.
- Restrict raw `claimedKeyId` in shared metrics/SIEMs to prevent key enumeration and cardinality explosions.

**Sink-failure policy must be an explicit system decision:** if durable auditing before transactions is mandatory, sink failure must halt processing safely (fail closed); if asynchronous, use durable queues/outboxes/alerts and handle gaps. Never treat `System.out.println` as production security auditing.

### 6.4. Audit Timestamps Differ from Signed Timestamps

- `occurredAt`: server UTC wall clock (e.g., `Clock.systemUTC().instant()`).
- `signedTimestamp`: client claim, Unix epoch seconds, covered in HMAC canonical bytes.
- `durationNanos`: use `System.nanoTime()` for elapsed duration; its origin is not epoch.
- `keyEffectiveAt`: deadlines from the server-managed key store, **never sourced from client time**.

You can compute skew in seconds after parsing the timestamp while guarding overflow (`Math.subtractExact` or explicit bounds). Verifier node clocks should be synchronized, and event-time vs. ingestion-time should be distinguished in distributed systems.

## 7. Gateways, Proxies, and End-to-End Key ID Auditing

~~~mermaid
sequenceDiagram
    participant C as Client SDK
    participant G as Gateway / WAF
    participant V as HMAC Verifier
    participant K as Key Store
    participant N as Shared Nonce Store
    participant L as Audit Sink
    participant A as Authorization
    C->>C: keyId, canonical request, HMAC
    C->>G: Authorization + timestamp + nonce + signed request
    G->>G: Generate edgeRequestId, reject duplicate fields
    G->>V: Preserved signed content + trusted edgeRequestId
    V->>K: Lookup audience/client/keyId
    K-->>V: Key record, state, secret
    V->>V: Verify MAC; trustedKeyId only after MAC match
    V->>V: Verify timestamp seconds
    V->>N: Atomic reserve nonce per client
    N-->>V: Reserved or replay
    V->>L: Terminal authentication event
    V->>A: Principal if anti-replay passes
    A->>L: Separate authorization event
~~~

### 7.1. Gateway Transformations to Test

| Transformation | Risk | Mitigation |
|---|---|---|
| Gateway alters `key_id` or `X-Key-Id` | Wrong lookup, MAC failure | Never rewrite signed selectors |
| Proxy lowercases key ID value | Case-sensitive key altered | Only field names are case-insensitive; values follow contract |
| Gateway accepts `X-Verified-Key-Id` from client | Attacker injects fake "verified" metadata | Strip untrusted headers; use trusted internal channel |
| Merges duplicate Authorization/Key-ID fields | Backend/WAF pick different values | Reject duplicates at ingress |
| Rewrites raw URI/query/body | HMAC mismatch; hard forensic matching | Lock down canonicalization and verification boundary |
| CDN caches ahead of verifier | Bypasses authn/authz | Enforce proper cache policy; never bypass |
| Skewed gateway clock | Corrupted audit timelines, false freshness rejects | UTC/NTP and clock skew monitoring |
| Verifier A/B hold divergent key caches | One node revoked, another still verifies | Key-store consistency/versioning/cutover |
| Local or eventual-only nonce stores | Replays accepted across nodes | Shared atomic store / fail closed |
| Debug middleware logs raw Authorization | Leaks tags/metadata | Redact at framework/edge |
| Proxy replaces signed request ID for tracing | MAC fails and correlation mismatches | Generate **separate `edgeRequestId`** without rewriting signed ID |

### 7.2. Using Distinct Request IDs for Their Intended Roles

A request travels from client through CDN, WAF, and API gateway to verifier and business handler. Separate:

- `edgeRequestId`: **generated by trusted gateway**, unique per HTTP attempt.
- `signedClientRequestId`: sent by client and signed; trusted only post-HMAC.
- `auditEventId`: unique per audit event, supporting pipeline deduplication.
- `traceId`: trace context per trust rules; if accepted from client, must be validated.
- `idempotencyKey`: when present, stable across retries of one logical operation; never replaces nonce.

Example retry across key rotation:

~~~text
Attempt 1: keyId=old, nonce=N1, timestamp=T1, requestId=R1, MAC=S1
Attempt 2: keyId=new, nonce=N2, timestamp=T2, requestId=R2, MAC=S2
           idempotencyKey=I stays unchanged (if same operation)
~~~

These may be **two successful authentications yet only one business transaction**. Never infer "duplicate payment" solely from two different `verifiedKeyId` values. The illustrative nonce scope is `(audience, authenticatedClientId, nonce)`, **excluding key ID**, so rotation does not reset replay protection.

## 8. Java 17: Verifying HMAC and Emitting Properly Trusted Audits

The following Java 17 example uses **standard JCA** and in-memory structures within a single JVM, requiring no Spring, Gradle, or external libraries. Rather than building production HTTP middleware, it focuses on **deciding when a key ID may be recorded as verified**.

Features:

- Custom `Authorization`: `HMAC-SHA256 client_id="...", key_id="...", signature="..."`, parsing **exactly one** header.
- Request containing method, raw target, Content-Type, **epoch seconds** timestamp, 16-byte Base64URL nonce, signed client request ID, and raw body.
- Canonical HMAC `hmac-key-audit-v1` with 11 lines, body SHA-256, 32-byte secret, and 32-byte tag.
- `MessageDigest.isEqual` after strict unpadded Base64URL decode (43 chars).
- Key lookup `(audience, claimedClientId, claimedKeyId)` handling `ACTIVE`, `VERIFY_ONLY`, and `REVOKED`.
- Audit sink recording **one terminal authentication event per attempt**, with separate fields for claimed and verified IDs.
- Timestamp ±300 seconds, nonce scoped per **authenticated client**, atomic reservation via `ConcurrentHashMap.compute`.
- Independent authorization event using only the authenticated principal.
- Tests for forged MACs, non-existent keys, revoked keys, stale requests, nonce replays, key rotation, two clients sharing a nonce, and concurrent requests.

**Note:** `InMemoryAuditSink` is a non-durable demo; `LocalNonceStore` is atomic only within one JVM with no background cleanup. Production needs a controlled persistent audit sink and a shared atomic nonce store.

### 8.1. Source Code `KeyIdAuditHmacDemo.java`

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
import java.util.HexFormat;
import java.util.List;
import java.util.Map;
import java.util.HashMap;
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

public final class KeyIdAuditHmacDemo {
    private static final String AUDIENCE = "orders-api-production";
    private static final String VERSION = "hmac-key-audit-v1";
    private static final String HMAC_ALGORITHM = "HmacSHA256";
    private static final long WINDOW_SECONDS = 300L;
    private static final long NONCE_TTL_SECONDS = 660L;

    private static final Pattern AUTH_PATTERN = Pattern.compile(
            "(?i:HMAC-SHA256) "
            + "(?i:client_id)=\"([A-Za-z0-9_-]{1,64})\", "
            + "(?i:key_id)=\"([A-Za-z0-9_-]{1,64})\", "
            + "(?i:signature)=\"([A-Za-z0-9_-]{43})\"");

    private KeyIdAuditHmacDemo() {}

    // HTTP adapter must validate duplicate headers and raw bytes beforehand.
    public record Request(
            String method, String rawTarget, String contentType,
            String timestamp, String nonce, String clientRequestId,
            byte[] rawBody) {
        public Request {
            if (rawBody == null) {
                throw new IllegalArgumentException("Missing body");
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

    public record KeyRef(
            String audience, String clientId, String keyId) {}

    public enum KeyState {
        ACTIVE, VERIFY_ONLY, REVOKED
    }

    // Trusted key record. Secret is excluded from audit events.
    public record KeyRecord(
            KeyRef ref, KeyState state,
            long verifyUntilEpochSeconds, byte[] secret) {
        public KeyRecord {
            if (ref == null || state == null || secret == null
                    || secret.length != 32) {
                throw new IllegalArgumentException(
                        "Invalid demo key record");
            }
            secret = secret.clone();
        }

        @Override
        public byte[] secret() {
            return secret.clone();
        }
    }

    public record Principal(
            String clientId, String audience, String verifiedKeyId) {}

    public record NonceScope(
            String audience, String authenticatedClientId,
            String nonce) {}

    public enum Outcome {
        MALFORMED_AUTHORIZATION,
        KEY_NOT_FOUND,
        KEY_REVOKED,
        KEY_EXPIRED,
        MALFORMED_SIGNED_INPUT,
        MAC_MISMATCH,
        TIMESTAMP_OUT_OF_WINDOW,
        REPLAY_NONCE,
        NONCE_STORE_UNAVAILABLE,
        INTERNAL_VERIFICATION_ERROR,
        AUTHENTICATED
    }

    // No secret, signature, raw Authorization, or body.
    // In production, sink must enforce privacy/retention policies.
    public record AuditEvent(
            String eventId, Instant occurredAt,
            String edgeRequestId, String eventType,
            String serviceAudience, String outcome,
            String claimedClientId, String claimedKeyId,
            String verifiedClientId, String verifiedKeyId,
            String lookedUpKeyState, Long timestampSkewSeconds,
            boolean macVerified) {}

    public interface AuditSink {
        void append(AuditEvent event);
    }

    // DEMO: thread-safe, yet NOT durable and NOT WORM.
    public static final class InMemoryAuditSink
            implements AuditSink {
        private final ConcurrentLinkedQueue<AuditEvent> entries =
                new ConcurrentLinkedQueue<>();

        @Override
        public void append(AuditEvent event) {
            entries.add(event);
        }

        public List<AuditEvent> snapshot() {
            return List.copyOf(entries);
        }
    }

    public static final class LocalNonceStore {
        private final ConcurrentHashMap<NonceScope, Long> expiries =
                new ConcurrentHashMap<>();

        public boolean reserve(
                NonceScope scope, long nowSeconds, long ttlSeconds) {
            AtomicBoolean inserted = new AtomicBoolean(false);
            expiries.compute(scope, (key, expiry) -> {
                if (expiry != null && expiry > nowSeconds) {
                    return expiry;
                }
                inserted.set(true);
                return Math.addExact(nowSeconds, ttlSeconds);
            });
            return inserted.get();
        }
    }

    public record AuthResult(
            Outcome outcome, Principal principal,
            String edgeRequestId) {}

    // Mutable context local to ONE attempt; never shared across threads.
    private static final class AuditContext {
        final String edgeRequestId;
        final Instant occurredAt;
        Credential claim;          // UNVERIFIED
        KeyRecord lookedUpRecord;  // Record exists; MAC NOT YET proven.
        KeyRecord macVerifiedKey;  // Set ONLY after valid MAC.
        Long timestampSkewSeconds;

        AuditContext(String edgeRequestId, Instant occurredAt) {
            this.edgeRequestId = edgeRequestId;
            this.occurredAt = occurredAt;
        }
    }

    public static String newId(SecureRandom rng) {
        byte[] bytes = new byte[16];
        rng.nextBytes(bytes);
        return Base64.getUrlEncoder().withoutPadding()
                .encodeToString(bytes);
    }

    public static Credential parseAuthorization(List<String> values) {
        if (values == null || values.size() != 1) {
            throw new IllegalArgumentException(
                    "One Authorization field required");
        }
        String value = values.get(0);
        if (value == null || value.length() > 300) {
            throw new IllegalArgumentException("Bad Authorization length");
        }
        Matcher match = AUTH_PATTERN.matcher(value);
        if (!match.matches()) {
            throw new IllegalArgumentException(
                    "Authorization HMAC grammar mismatch");
        }
        return new Credential(
                match.group(1), match.group(2), match.group(3));
    }

    private static String identifier(String value) {
        if (value == null
                || !value.matches("[A-Za-z0-9_-]{1,64}")) {
            throw new IllegalArgumentException("Invalid client/key ID");
        }
        return value;
    }

    private static String randomField(String value) {
        if (value == null
                || !value.matches("[A-Za-z0-9_-]{22}")) {
            throw new IllegalArgumentException(
                    "Expected 16-byte Base64URL identifier");
        }
        final byte[] raw;
        try {
            raw = Base64.getUrlDecoder().decode(value);
        } catch (IllegalArgumentException ex) {
            throw new IllegalArgumentException("Bad random ID", ex);
        }
        if (raw.length != 16
                || !Base64.getUrlEncoder().withoutPadding()
                    .encodeToString(raw).equals(value)) {
            throw new IllegalArgumentException("Non-canonical ID");
        }
        return value;
    }

    private static long parseEpochSeconds(String value) {
        if (value == null
                || !value.matches("[1-9][0-9]{0,18}")) {
            throw new IllegalArgumentException(
                    "Expected canonical Unix epoch seconds");
        }
        try {
            return Long.parseLong(value);
        } catch (NumberFormatException ex) {
            throw new IllegalArgumentException("Time overflow", ex);
        }
    }

    private static byte[] decodeTagStrict(String signature) {
        if (signature == null
                || !signature.matches("[A-Za-z0-9_-]{43}")) {
            throw new IllegalArgumentException("Bad signature encoding");
        }
        final byte[] tag;
        try {
            tag = Base64.getUrlDecoder().decode(signature);
        } catch (IllegalArgumentException ex) {
            throw new IllegalArgumentException("Bad Base64URL", ex);
        }
        if (tag.length != 32
                || !Base64.getUrlEncoder().withoutPadding()
                    .encodeToString(tag).equals(signature)) {
            throw new IllegalArgumentException("Non-canonical MAC tag");
        }
        return tag;
    }

    private static String canonicalContentType(String input) {
        if (input == null || input.length() > 128
                || input.chars().anyMatch(
                        c -> (c < 0x20 && c != '\t') || c > 0x7E)) {
            throw new IllegalArgumentException("Bad Content-Type");
        }
        String canonical = input.trim()
                .toLowerCase(java.util.Locale.ROOT);
        if (!"application/json".equals(canonical)) {
            throw new IllegalArgumentException(
                    "Only application/json supported");
        }
        return canonical;
    }

    public static byte[] canonicalBytes(
            Request request, String clientId, String keyId)
            throws GeneralSecurityException {
        if (request == null
                || !"POST".equals(request.method())) {
            throw new IllegalArgumentException("Expected POST");
        }
        if (request.rawTarget() == null
                || !request.rawTarget().matches(
                    "/v1/orders\\?mode=(?:commit|preview)")) {
            throw new IllegalArgumentException("Bad raw target");
        }
        String client = identifier(clientId);
        String key = identifier(keyId);
        String timestamp = request.timestamp();
        parseEpochSeconds(timestamp); // Never convert units implicitly.
        String nonce = randomField(request.nonce());
        String requestId = randomField(request.clientRequestId());

        byte[] body = request.rawBody();
        if (body.length > 64 * 1024) {
            throw new IllegalArgumentException("Body too large");
        }
        String bodyHex = HexFormat.of().formatHex(
                MessageDigest.getInstance("SHA-256").digest(body));
        String canonical = String.join("\n",
                VERSION,
                AUDIENCE,
                request.method(),
                request.rawTarget(),
                canonicalContentType(request.contentType()),
                client,
                key,
                timestamp,
                nonce,
                requestId,
                bodyHex);
        return canonical.getBytes(StandardCharsets.UTF_8);
    }

    private static byte[] mac(byte[] secret, byte[] data)
            throws GeneralSecurityException {
        if (secret == null || secret.length == 0 || data == null) {
            throw new IllegalArgumentException("Bad HMAC input");
        }
        Mac engine = Mac.getInstance(HMAC_ALGORITHM);
        engine.init(new SecretKeySpec(secret, HMAC_ALGORITHM));
        return engine.doFinal(data);
    }

    public static String sign(Request r, KeyRecord key)
            throws GeneralSecurityException {
        String tag = Base64.getUrlEncoder().withoutPadding()
                .encodeToString(mac(
                        key.secret(),
                        canonicalBytes(
                                r, key.ref().clientId(),
                                key.ref().keyId())));
        return "HMAC-SHA256 client_id=\""
                + key.ref().clientId()
                + "\", key_id=\""
                + key.ref().keyId()
                + "\", signature=\"" + tag + "\"";
    }

    private static boolean keyMayVerify(KeyRecord record, long now) {
        if (record == null
                || !AUDIENCE.equals(record.ref().audience())) {
            return false;
        }
        return record.state() == KeyState.ACTIVE
                || (record.state() == KeyState.VERIFY_ONLY
                    && now <= record.verifyUntilEpochSeconds());
    }

    // Exactly one terminal authentication event per attempt.
    private static AuthResult finish(
            AuditContext ctx, Outcome outcome,
            AuditSink sink, SecureRandom rng) {
        Credential c = ctx.claim;
        KeyRecord found = ctx.lookedUpRecord;
        KeyRecord verified = ctx.macVerifiedKey;

        AuditEvent entry = new AuditEvent(
                newId(rng),
                ctx.occurredAt,
                ctx.edgeRequestId,
                "HMAC_AUTHENTICATION",
                AUDIENCE,
                outcome.name(),
                c == null ? null : c.clientId(),
                c == null ? null : c.keyId(),
                verified == null ? null : verified.ref().clientId(),
                verified == null ? null : verified.ref().keyId(),
                found == null ? null : found.state().name(),
                ctx.timestampSkewSeconds,
                verified != null);
        sink.append(entry);

        Principal principal = outcome == Outcome.AUTHENTICATED
                ? new Principal(
                        verified.ref().clientId(),
                        verified.ref().audience(),
                        verified.ref().keyId())
                : null;
        return new AuthResult(
                outcome, principal, ctx.edgeRequestId);
    }

    // Demo audit sink does not fail. Production must explicitly choose
    // fail-closed or durable outbox when auditing is mandatory.
    public static AuthResult authenticate(
            Request request, List<String> authorizationValues,
            Map<KeyRef, KeyRecord> keyStore,
            Clock clock, LocalNonceStore nonceStore,
            AuditSink auditSink, SecureRandom rng) {
        if (clock == null || auditSink == null || rng == null) {
            throw new IllegalArgumentException(
                    "Missing server-controlled dependencies");
        }
        AuditContext ctx =
                new AuditContext(newId(rng), clock.instant());

        if (request == null || keyStore == null
                || nonceStore == null) {
            return finish(
                    ctx, Outcome.MALFORMED_SIGNED_INPUT,
                    auditSink, rng);
        }

        try {
            ctx.claim = parseAuthorization(authorizationValues);
        } catch (IllegalArgumentException badHeader) {
            return finish(
                    ctx, Outcome.MALFORMED_AUTHORIZATION,
                    auditSink, rng);
        }

        KeyRef lookup = new KeyRef(
                AUDIENCE, ctx.claim.clientId(), ctx.claim.keyId());
        KeyRecord record = keyStore.get(lookup);
        ctx.lookedUpRecord = record;
        if (record == null) {
            return finish(
                    ctx, Outcome.KEY_NOT_FOUND, auditSink, rng);
        }
        if (record.state() == KeyState.REVOKED) {
            return finish(
                    ctx, Outcome.KEY_REVOKED, auditSink, rng);
        }
        long now = ctx.occurredAt.getEpochSecond();
        if (!keyMayVerify(record, now)) {
            return finish(
                    ctx, Outcome.KEY_EXPIRED, auditSink, rng);
        }

        try {
            byte[] supplied = decodeTagStrict(
                    ctx.claim.signature());
            byte[] expected = mac(
                    record.secret(),
                    canonicalBytes(request,
                            ctx.claim.clientId(),
                            ctx.claim.keyId()));
            if (!MessageDigest.isEqual(expected, supplied)) {
                return finish(
                        ctx, Outcome.MAC_MISMATCH, auditSink, rng);
            }
        } catch (IllegalArgumentException malformed) {
            return finish(
                    ctx, Outcome.MALFORMED_SIGNED_INPUT,
                    auditSink, rng);
        } catch (GeneralSecurityException failure) {
            return finish(
                    ctx, Outcome.INTERNAL_VERIFICATION_ERROR,
                    auditSink, rng);
        }

        // ONLY from this line onward may verifiedKeyId be set!
        ctx.macVerifiedKey = record;
        try {
            long signed = parseEpochSeconds(request.timestamp());
            ctx.timestampSkewSeconds =
                    Math.subtractExact(signed, now);
            long delta = ctx.timestampSkewSeconds;
            if (delta < -WINDOW_SECONDS || delta > WINDOW_SECONDS) {
                return finish(
                        ctx, Outcome.TIMESTAMP_OUT_OF_WINDOW,
                        auditSink, rng);
            }
        } catch (IllegalArgumentException | ArithmeticException ex) {
            return finish(
                    ctx, Outcome.TIMESTAMP_OUT_OF_WINDOW,
                    auditSink, rng);
        }

        // Nonce scope excludes keyId: replay policy spans rotation.
        NonceScope nonceKey = new NonceScope(
                record.ref().audience(),
                record.ref().clientId(),
                request.nonce());
        try {
            if (!nonceStore.reserve(
                    nonceKey, now, NONCE_TTL_SECONDS)) {
                return finish(
                        ctx, Outcome.REPLAY_NONCE, auditSink, rng);
            }
        } catch (RuntimeException storeUnavailable) {
            return finish(
                    ctx, Outcome.NONCE_STORE_UNAVAILABLE,
                    auditSink, rng);
        }
        return finish(ctx, Outcome.AUTHENTICATED, auditSink, rng);
    }

    // Authorization is a separate event; NEVER uses claimed key ID.
    public static boolean authorizeOrder(
            AuthResult authn, String ownerFromTrustedDatabase,
            Clock clock, AuditSink sink, SecureRandom rng) {
        if (authn == null || authn.principal() == null) {
            return false;
        }
        Principal principal = authn.principal();
        boolean allowed = principal.clientId()
                .equals(ownerFromTrustedDatabase);
        sink.append(new AuditEvent(
                newId(rng),
                clock.instant(),
                authn.edgeRequestId(),
                "AUTHORIZATION",
                principal.audience(),
                allowed ? "AUTHORIZED" : "AUTHORIZATION_DENIED",
                null,
                null,
                principal.clientId(),
                principal.verifiedKeyId(),
                null,
                null,
                true));
        return allowed;
    }

    private static Request request(
            long now, String nonce, String requestId,
            String target, byte[] body) {
        return new Request(
                "POST", target, "application/json",
                Long.toString(now), nonce, requestId, body);
    }

    private static void require(boolean ok, String label) {
        if (!ok) throw new AssertionError(label);
    }

    private static void testHmacRfc4231()
            throws GeneralSecurityException {
        // RFC 4231 Test Case 1:
        byte[] key = new byte[20];
        Arrays.fill(key, (byte) 0x0B);
        byte[] data = "Hi There".getBytes(
                StandardCharsets.US_ASCII);
        String expected =
                "b0344c61d8db38535ca8afceaf0bf12b"
              + "881dc200c9833da726e9376c2e32cff7";
        require(HexFormat.of().formatHex(mac(key, data))
                .equals(expected), "HMAC known-answer vector");
    }

    private static void testConcurrentReplay(
            Request r, String header, Map<KeyRef, KeyRecord> keys,
            Clock clock, AuditSink sink, SecureRandom rng)
            throws Exception {
        int threads = 8;
        LocalNonceStore shared = new LocalNonceStore();
        ExecutorService pool =
                Executors.newFixedThreadPool(threads);
        CountDownLatch ready = new CountDownLatch(threads);
        CountDownLatch begin = new CountDownLatch(1);
        List<Future<AuthResult>> answers = new ArrayList<>();
        try {
            for (int i = 0; i < threads; i++) {
                answers.add(pool.submit(() -> {
                    ready.countDown();
                    begin.await();
                    return authenticate(r, List.of(header),
                            keys, clock, shared, sink, rng);
                }));
            }
            require(ready.await(10, TimeUnit.SECONDS),
                    "Threads must be ready");
            begin.countDown();
            int accepted = 0;
            int replayed = 0;
            for (Future<AuthResult> f : answers) {
                Outcome outcome = f.get().outcome();
                if (outcome == Outcome.AUTHENTICATED) accepted++;
                if (outcome == Outcome.REPLAY_NONCE) replayed++;
            }
            require(accepted == 1, "One nonce reservation");
            require(replayed == threads - 1,
                    "All remaining attempts rejected as replay");
        } finally {
            begin.countDown();
            pool.shutdownNow();
        }
    }

    public static void main(String[] args) throws Exception {
        testHmacRfc4231();

        SecureRandom rng = new SecureRandom();
        Clock clock = Clock.fixed(
                Instant.parse("2026-11-28T00:00:00Z"),
                ZoneOffset.UTC);
        long now = clock.instant().getEpochSecond();
        InMemoryAuditSink audit = new InMemoryAuditSink();
        LocalNonceStore nonces = new LocalNonceStore();

        byte[] oldSecret = new byte[32];
        byte[] newSecret = new byte[32];
        byte[] otherSecret = new byte[32];
        rng.nextBytes(oldSecret);
        rng.nextBytes(newSecret);
        rng.nextBytes(otherSecret);

        KeyRecord oldKey = new KeyRecord(
                new KeyRef(AUDIENCE, "merchant-17", "k-old"),
                KeyState.VERIFY_ONLY, now + 120, oldSecret);
        KeyRecord newKey = new KeyRecord(
                new KeyRef(AUDIENCE, "merchant-17", "k-new"),
                KeyState.ACTIVE, 0L, newSecret);
        KeyRecord otherKey = new KeyRecord(
                new KeyRef(AUDIENCE, "merchant-42", "k-42"),
                KeyState.ACTIVE, 0L, otherSecret);
        Map<KeyRef, KeyRecord> keys = new HashMap<>();
        for (KeyRecord k : List.of(oldKey, newKey, otherKey)) {
            keys.put(k.ref(), k);
        }

        byte[] body = "{\"orderId\":\"o-123\",\"amount\":150000}"
                .getBytes(StandardCharsets.UTF_8);
        Request initial = request(
                now, newId(rng), newId(rng),
                "/v1/orders?mode=commit", body);
        String oldHeader = sign(initial, oldKey);

        // Success: verified key may only be logged after MAC + nonce pass.
        AuthResult first = authenticate(initial,
                List.of(oldHeader), keys, clock, nonces, audit, rng);
        require(first.outcome() == Outcome.AUTHENTICATED,
                "Key old VERIFY_ONLY may authenticate");
        require(first.principal() != null
                && "k-old".equals(first.principal().verifiedKeyId()),
                "Authenticated identity includes trusted key ID");

        // Valid HMAC, reused nonce: no new auth success.
        AuthResult replay = authenticate(initial,
                List.of(oldHeader), keys, clock, nonces, audit, rng);
        require(replay.outcome() == Outcome.REPLAY_NONCE,
                "Exact replay rejected");
        require(replay.principal() == null,
                "Replay must not create a principal");

        // New key for same client does not reset nonce namespace.
        AuthResult rotatedReplay = authenticate(initial,
                List.of(sign(initial, newKey)), keys, clock,
                nonces, audit, rng);
        require(rotatedReplay.outcome() == Outcome.REPLAY_NONCE,
                "Cross-key replay rejected");

        // Different authenticated client: same nonce gets separate namespace.
        AuthResult other = authenticate(initial,
                List.of(sign(initial, otherKey)), keys, clock,
                nonces, audit, rng);
        require(other.outcome() == Outcome.AUTHENTICATED,
                "Other client has separate nonce namespace");

        // Candidate key exists, wrong MAC -> verifiedKeyId = null.
        Request wrongMacRequest = request(
                now, newId(rng), newId(rng),
                "/v1/orders?mode=commit", body);
        String good = sign(wrongMacRequest, newKey);
        Credential goodCredential =
                parseAuthorization(List.of(good));
        byte[] wrongTag =
                decodeTagStrict(goodCredential.signature());
        wrongTag[0] ^= 1;
        String forged = Base64.getUrlEncoder().withoutPadding()
                .encodeToString(wrongTag);
        String badHeader = "HMAC-SHA256 client_id=\"merchant-17\""
                + ", key_id=\"k-new\", signature=\"" + forged + "\"";
        AuthResult badMac = authenticate(wrongMacRequest,
                List.of(badHeader), keys, clock, nonces, audit, rng);
        require(badMac.outcome() == Outcome.MAC_MISMATCH,
                "Forged HMAC rejected");
        require(authenticate(wrongMacRequest,
                List.of(good), keys, clock, nonces, audit, rng)
                .outcome() == Outcome.AUTHENTICATED,
                "Bad MAC must not poison nonce");

        // Unknown key ID: claim only, no verified key.
        String unknownHeader = good.replace(
                "key_id=\"k-new\"", "key_id=\"k-missing\"");
        AuthResult missingKey = authenticate(wrongMacRequest,
                List.of(unknownHeader), keys, clock, nonces, audit, rng);
        require(missingKey.outcome() == Outcome.KEY_NOT_FOUND,
                "Unknown key rejected");

        // Revoked key: fails even if sender knows secret to compute valid MAC.
        KeyRecord revoked = new KeyRecord(
                new KeyRef(AUDIENCE, "merchant-17", "k-revoked"),
                KeyState.REVOKED, 0L, newSecret);
        keys.put(revoked.ref(), revoked);
        Request revokedRequest = request(
                now, newId(rng), newId(rng),
                "/v1/orders?mode=commit", body);
        AuthResult revokedResult = authenticate(revokedRequest,
                List.of(sign(revokedRequest, revoked)),
                keys, clock, nonces, audit, rng);
        require(revokedResult.outcome() == Outcome.KEY_REVOKED,
                "Revoked key cannot authenticate");

        // Valid MAC, stale timestamp: MAC-verified key present,
        // yet no authenticated principal.
        Request stale = request(
                now - 301L, newId(rng), newId(rng),
                "/v1/orders?mode=commit", body);
        AuthResult staleResult = authenticate(stale,
                List.of(sign(stale, newKey)), keys, clock,
                nonces, audit, rng);
        require(staleResult.outcome() == Outcome.TIMESTAMP_OUT_OF_WINDOW,
                "Timestamp too old must fail");
        require(staleResult.principal() == null,
                "Stale request must not create principal");

        // Malformed Authorization: no trusted key ID attached.
        AuthResult malformed = authenticate(initial,
                List.of(oldHeader, oldHeader), keys, clock,
                nonces, audit, rng);
        require(malformed.outcome() == Outcome.MALFORMED_AUTHORIZATION,
                "Duplicate Authorization rejected");

        // Valid MAC does not grant permission on another tenant's resource.
        require(!authorizeOrder(
                first, "merchant-42", clock, audit, rng),
                "Authorization denied for another tenant");
        require(authorizeOrder(
                first, "merchant-17", clock, audit, rng),
                "Authorization allowed for owned resource");

        // Concurrent requests sharing key/nonce: one AUTHENTICATED,
        // remaining attempts log REPLAY_NONCE individually.
        Request racing = request(
                now, newId(rng), newId(rng),
                "/v1/orders?mode=commit", body);
        testConcurrentReplay(
                racing, sign(racing, newKey),
                keys, clock, audit, rng);

        // Assert audit semantics: invalid MAC/unknown/revoked
        // MUST NOT carry verifiedKeyId.
        List<AuditEvent> events = audit.snapshot();
        boolean seenBadMac = false;
        boolean seenReplayWithVerifiedKey = false;
        boolean seenAuthnSuccess = false;
        boolean seenAuthzDenied = false;
        for (AuditEvent event : events) {
            if (event.outcome().equals("MAC_MISMATCH")
                    || event.outcome().equals("KEY_NOT_FOUND")
                    || event.outcome().equals("KEY_REVOKED")
                    || event.outcome().equals(
                            "MALFORMED_AUTHORIZATION")) {
                require(event.verifiedKeyId() == null,
                        "Unverified claims must not appear verified");
            }
            if (event.outcome().equals("MAC_MISMATCH")) {
                seenBadMac = true;
            }
            if (event.outcome().equals("REPLAY_NONCE")) {
                require(event.macVerified()
                        && event.verifiedKeyId() != null,
                        "MAC verified but attempt rejected as replay");
                seenReplayWithVerifiedKey = true;
            }
            if (event.outcome().equals("AUTHENTICATED")) {
                require(event.macVerified()
                        && event.verifiedClientId() != null
                        && event.verifiedKeyId() != null,
                        "Successful event must have verified identity");
                seenAuthnSuccess = true;
            }
            if (event.outcome().equals("AUTHORIZATION_DENIED")) {
                seenAuthzDenied = true;
            }
        }
        require(seenBadMac && seenReplayWithVerifiedKey
                && seenAuthnSuccess && seenAuthzDenied,
                "Audit must contain representative outcomes");

        // Demo audit records contain NO secret/HMAC/body.
        String auditText = events.toString();
        require(!auditText.contains(
                HexFormat.of().formatHex(newSecret)),
                "Audit must not contain shared secret");
        require(!auditText.contains(
                goodCredential.signature()),
                "Audit must not contain raw HMAC signature");
        require(!auditText.contains("\"orderId\""),
                "Audit must not contain raw body");

        System.out.println("PASS HMAC Key ID audit/rotation/replay tests");
    }
}
~~~

### 8.2. How to Run

Save the snippet as `KeyIdAuditHmacDemo.java` and run with JDK 17+:

~~~bash
javac KeyIdAuditHmacDemo.java
java KeyIdAuditHmacDemo
~~~

Expected output:

~~~text
PASS HMAC Key ID audit/rotation/replay tests
~~~

### 8.3. Which Tests Directly Prove the Audit Trust Boundary?

| Test | Behavior | Expected audit |
|---|---|---|
| Unexpired `VERIFY_ONLY` old key, valid MAC | Authenticated | `verifiedKeyId=k-old`, `outcome=AUTHENTICATED` |
| Exact request replay | MAC still valid, nonce already used | `verifiedKeyId=k-old`, `outcome=REPLAY_NONCE`, **no new principal** |
| New key for same client reuses nonce | New MAC valid yet replayed | `verifiedKeyId=k-new` + replay outcome |
| Different client with same nonce | Different scope | `verifiedClientId=merchant-42`, authenticated separately |
| Real key, wrong tag | MAC mismatch | `claimedKeyId=k-new`, **`verifiedKeyId=null`** |
| Non-existent key | Lookup fails | `claimedKeyId=k-missing`, **`verifiedKeyId=null`** |
| Revoked key | Key state fails | `outcome=KEY_REVOKED`, **`verifiedKeyId=null`** |
| Stale timestamp, valid MAC | Freshness fails | MAC-verified key may be saved, **not authentication success** |
| Duplicate Authorization | Parse fails | No trusted key attached |
| Authenticated yet resource belongs to another tenant | Authorization denies | Separate `AUTHORIZATION_DENIED` event; authn outcome unchanged |
| Eight concurrent requests with same nonce | Atomic reserve once | **One** `AUTHENTICATED`, all remaining attempts `REPLAY_NONCE` |

### 8.4. What the Example Does Not Implement

- `InMemoryAuditSink` is **not durable**, not encrypted, not WORM, and does not recover across process crashes or exporter disconnects. In practice, explicitly choose **fail-closed or a durable outbox**.
- `LocalNonceStore` is atomic only within **one JVM**, without background eviction, failover resistance, or multi-region consistency; use a shared atomic store with real TTL.
- Demo key records live in RAM without KMS, key versions/tombstones, or formal management-plane audits.
- `parseAuthorization` parses only a custom HMAC v1 syntax subset; it does not replace an HTTP parser checking duplicate headers, request smuggling, framing, and content encodings at the gateway.
- `AuditEvent` is a compact educational record; production needs schema governance, access control, retention, redaction, alerting, and provenance.
- `authenticate` reads time from a fixed injected `Clock`; this does not prove production clocks are synchronized or the pipeline lacks timing oracles.
- `authorizeOrder` checks only a resource owner string from a trusted database; real authorization requires action/resource/tenant roles and a policy engine.
- Signing and verifying with the same canonical helper in tests could mask shared bugs; add **cross-language golden fixtures** and specialized STEP 6 QA.
- Asserting "no secret appears in stringified events" is a **sanity check**, not proof that production logging never leaks credentials.
- Demo route/body restrictions keep focus on Key ID auditing; real APIs need a complete canonicalization contract and testing through HTTP/1.1, HTTP/2, and gateways.

## 9. Key ID Audit Test Matrix

A system can check HMACs accurately and **still write broken audits**. Tests must independently assert both **authentication outcomes** and **audit event contents**.

### 9.1. Key Lookup, MAC, and Identity Trustworthiness

| Case | Description | Auth outcome | `claimedKeyId` | `verifiedKeyId` |
|---|---|---|---|---|
| A1 | Key ACTIVE, valid MAC, fresh nonce | `AUTHENTICATED` | `k-new` | **`k-new`** |
| A2 | Key VERIFY_ONLY before deadline, valid MAC | `AUTHENTICATED` | `k-old` | **`k-old`** |
| A3 | Key VERIFY_ONLY past deadline | `KEY_EXPIRED` | `k-old` | **null** |
| A4 | Key REVOKED, attacker/sender knows old secret | `KEY_REVOKED` | `k-revoked` | **null** |
| A5 | Key ID does not exist | `KEY_NOT_FOUND` | `unknown` | **null** |
| A6 | Key ID belongs to client B, claims client A | Lookup rejects | `key-of-b` | **null** |
| A7 | Candidate key exists, tag wrong on first byte | `MAC_MISMATCH` | `k-new` | **null** |
| A8 | Candidate key exists, tag wrong on last byte | `MAC_MISMATCH` | `k-new` | **null** |
| A9 | Valid MAC, timestamp `now-301` | `TIMESTAMP_OUT_OF_WINDOW` | `k-new` | **May be `k-new`**, yet authenticated=false |
| A10 | Valid MAC, reused nonce | `REPLAY_NONCE` | `k-new` | **May be `k-new`**, yet authenticated=false |
| A11 | Valid MAC, nonce store down | `NONCE_STORE_UNAVAILABLE` | `k-new` | **May be `k-new`**, yet authenticated=false |
| A12 | Authn succeeds, different resource tenant | `AUTHENTICATED` then `AUTHORIZATION_DENIED` | `k-new` | **`k-new`** on authn/authz; no access granted |

In A9–A11, the event can record the **MAC-verified key record** while **emitting no authenticated principal to downstream processing**. If a schema uses `verifiedKeyId` on MAC-verified failures too, `outcome` and `macVerified` fields are mandatory to prevent misreading. An alternative design uses `macVerifiedKeyId` explicitly and sets `authenticatedKeyId` only when all authn/anti-replay checks pass.

### 9.2. Parser/Header Negative Tests

| Request input | Result | Audit |
|---|---|---|
| Missing `Authorization` | Reject | `MALFORMED_AUTHORIZATION`, no verified ID |
| Two Authorization fields | Reject | Never auto-select first/last |
| Duplicate `key_id` in auth-params | Reject | Never log one value as verified |
| Scheme `Bearer` or `HMAC-SHA1` | Reject per custom v1 | No secret/algorithm fallback |
| Client/key ID contains newline, NUL, or whitespace | Reject | Never write raw malformed text to logs |
| Multi-thousand-character Key ID | Reject pre-lookup | Prevent high-cardinality key labels |
| Differently cased Key ID | Look up by **exact case-sensitive value** | Never auto-lowercase ID |
| Two `X-Timestamp` or `X-Nonce` headers | Reject in HTTP adapter | Never log MAC verified if unverified |
| Client-set `X-Request-Id` "admin" | Reject format or keep untrusted claim | `edgeRequestId` must be server-generated |
| Invalid Base64URL or truncated signature | Reject | Never log raw tag |
| Signed URI/body altered via gateway | MAC fails | Record canonical version and stage; omit body |

### 9.3. Integrity/Retention Tests Specific to the Audit Sink

1. Send the same event to the audit pipeline twice due to exporter retries: `eventId` prevents **double counting**.
2. Fill up the audit queue: verify configured **fail-closed** or durable buffering policy, never silently dropping records.
3. Disconnect network to SIEM: local service must not report **durably audited** when data sits only in RAM.
4. Modify an old log file: append-only/WORM or integrity checks must detect tampering.
5. Attempt audit access from an unprivileged service account: must be denied, and the attempt itself can be audited.
6. Send a Key ID containing log control characters: must not forge events or break JSON structure.
7. Search for an unverified claimed Key ID: dashboards must not confuse it with legitimate key usage.
8. Retention expires: secret material may be destroyed, yet audit/metadata key records remain validly interpretable.
9. Key alias points to different versions over time: audits must resolve the immutable record version.
10. Switch from old key to new key across regions: security events must not claim "verified" if a node admitted credentials under an invalidated state.
11. Log injection via `X-Request-Id`, User-Agent, `traceparent`: fields are validated/escaped and trust levels preserved.
12. Verify read permissions on `verifiedKeyId`: operators allowed only access logs must not view tenant-wide key inventories.

## 10. Analyzing Audits by Key ID: Detecting Rotation Progress and Incidents

### 10.1. Count Only Authenticated Usage, Never Claimed Attempts

To see whether an old key is genuinely still used, query logic should resemble:

~~~sql
-- Pseudocode: table/field names illustrative only, not bound to a specific DB.
SELECT
    service_audience,
    verified_client_id,
    verified_key_id,
    COUNT(*) AS successful_authentications
FROM security_audit
WHERE event_type = 'HMAC_AUTHENTICATION'
  AND outcome = 'AUTHENTICATED'
  AND verified_key_id IS NOT NULL
  AND occurred_at >= :window_start
  AND occurred_at < :window_end
GROUP BY service_audience, verified_client_id, verified_key_id;
~~~

**Do not use:**

~~~sql
-- Misleading: attackers freely set claimed_key_id to any key.
SELECT claimed_key_id, COUNT(*)
FROM security_audit
GROUP BY claimed_key_id;
~~~

The latter query can help **count attempts claiming a Key ID**, yet must never be labeled "verified key usage."

### 10.2. Meaningful Alerting Signals

| Signal | What to investigate | Caution in interpretation |
|---|---|---|
| Verified old-key usage rises near verify-only deadline | Un-migrated client? Rolled-back SDK? | Confirm per client and deployment |
| Claimed attempts with `REVOKED` key spike | Attacker probing selectors or stale SDK | Does not yet prove attacker holds secret |
| MAC mismatches spike for valid claimed key | Wrong secret, canonical/gateway drift, attack traffic | Never log expected HMAC to debug |
| `KEY_NOT_FOUND` bursts | Key ID scanning, wrong environment, KMS sync lag | Never leak key existence via public 401s |
| `REPLAY_NONCE` spikes right after SDK retries | SDK resending same nonce/signature | Distinguish legitimate retries from attacks |
| Timestamp skew climbs in one region | Clock drift, NTP fault, long queue delays | Never blindly widen replay windows |
| Verified ID across unexpected audience in same trace | Misrouting, tenant confusion | Check trusted audience key binding |
| Authenticated → `AUTHORIZATION_DENIED` spikes | Missing client permissions or resource enumeration | Authn does not imply authz |
| Audit queue lag / dropped events | Loss of investigative visibility | Prioritize pipeline integrity/availability |
| Management `KEY_REVOKED` mismatches data-plane policy | Stale cache, missed invalidation, cutover race | Correlate key-store version/timestamps |

### 10.3. Investigating a Failed Request

Suppose support reports "merchant-17 just rotated from k-old to k-new and gets 401s." Sequence:

1. Obtain the **server-generated `edgeRequestId`** and UTC time window; never rely solely on client request IDs.
2. Check `eventType`, `outcome`, and `stage`: malformed, lookup, MAC, freshness, replay, or authorization.
3. If `KEY_NOT_FOUND`, inspect the **validated claimed key selector** in authorized logs, audience/tenant mapping, and environment; never try all secrets.
4. If `MAC_MISMATCH`, inspect the canonical request contract, algorithm version, method/raw target/body digest using a **non-sensitive test fixture** and gateway config; never log expected HMACs.
5. If `KEY_REVOKED`/`KEY_EXPIRED`, cross-check management-plane events, effective deadlines, and cached key-store version on the handling node.
6. If `TIMESTAMP_OUT_OF_WINDOW`, compare signed timestamp seconds against the **server UTC clock**; check SDK milliseconds vs. seconds and NTP.
7. If `REPLAY_NONCE`, inspect SDK retries, gateway auto-retries, and atomic store behavior; never tell clients to resend the same signature.
8. If `AUTHENTICATED` yet returning 403, read the **authorization event** by principal/action/resource instead of altering shared secrets.
9. If the request has side effects, check the business ledger and idempotency operation ID before permitting retries.
10. Record the incident/ticket ID and investigation outcome in management audits without mutating historical logs.

### 10.4. Do Not Create a Key/Secret Enumeration Oracle While Debugging

An API should never return:

~~~text
401: key merchant-17/k-2026-11 exists but signature wrong
401: key merchant-17/k-2026-12 does not exist
~~~

These messages expose key inventory. External responses can return a policy-defined generic authentication error; detailed reasons belong in **restricted audits**. Furthermore, latency differences between lookup miss and hit can create a **timing oracle**; weigh threat model, response uniformity, and rate limits, without confusing "trying to equalize branch durations" with achieving true end-to-end constant-time execution.

## 11. Common Key ID Audit Design Mistakes

1. **Writing raw request `keyId` into `verifiedKeyId` before MAC:** allows attackers to fabricate usage in audits.
2. **Failing to separate lookup candidate from MAC-verified key:** a lookup hit does not prove the sender holds the secret.
3. **Counting MAC-verified replays as authentication successes:** inflates metrics and hides replay attacks.
4. **Counting `claimedKeyId` as key traffic:** forged requests distort rotation dashboards.
5. **Omitting audience/client owner:** identical key ID text across tenants gets merged.
6. **Reusing Key IDs for new secrets without record versions:** historical audits become uninterpretable.
7. **Using key ID as a secret or logging secrets to compare:** exposes credential material.
8. **Logging full Authorization headers or HMAC tags:** increases data leak and replay risks.
9. **Logging only HTTP 401/403 without stage/outcome:** hinders triage and conflates authn with authz.
10. **Omitting key ID from the canonical request:** selector can be swapped independently of the message.
11. **Iterating all secrets when key lookup misses:** cross-tenant confusion, timing oracle, DoS.
12. **Ignoring key state/revocation:** mathematically valid MACs still come from disallowed credentials.
13. **Accepting client-supplied `X-Verified-Key-Id` as principal:** bypasses trust boundary.
14. **Retaining unnecessary secret fingerprints in analytics:** introduces sensitive-hash metadata risks.
15. **Concatenating raw Key ID into text logs:** log forging, injection, and parser ambiguity.
16. **Recording client IP/`traceparent` as trusted identity:** proxies/NATs/spoofing distort attribution.
17. **Failing to protect logs from modification/deletion:** attackers can erase tracks of key abuse.
18. **Ignoring audit sink failures:** returning success when mandatory audits are lost.
19. **Missing event ID/deduplication:** exporter retries double-count events.
20. **Unsynchronized UTC clocks across nodes:** distorts rotation timelines and timestamp skew.
21. **Labeling metrics with arbitrary claimed Key IDs:** attacker-driven cardinality explosion.
22. **Conflating management actor with target key:** misinterprets revocation events.
23. **Assuming HMAC gives absolute non-repudiation:** shared secrets are known to multiple parties.
24. **Assuming authenticated means authorized:** a valid Key ID does not grant access to another tenant's resources.

## 12. Practice Exercises

**Exercise 1 — Trust boundary.** A request carries `key_id=kA`; the key store finds kA, yet the HMAC is invalid. May the audit log `verifiedKeyId=kA`? Design appropriate `claimedKeyId` and `verifiedKeyId` fields.

**Exercise 2 — Replay.** The first request has a valid MAC and reserves nonce N. An attacker replays it identically. May `verifiedKeyId` be logged? May `AUTHENTICATED` be logged for the replay? Why are both `stage` and `outcome` required?

**Exercise 3 — Rotation dashboard.** In one hour, there are 3,000 `claimedKeyId=old` attempts yet only 20 `AUTHENTICATED` events with `verifiedKeyId=old`. Which report reflects legitimate usage of the old key?

**Exercise 4 — Revocation.** Key k-old is revoked at 10:00 UTC. A client signs a request with `X-Timestamp`=09:59, arriving at 10:01. Should it be accepted because the client signed before revocation? Why do server time and key state govern?

**Exercise 5 — Log injection.** A key ID contains a newline and the text `AUTHENTICATED admin`. Identify the defense layers: HTTP parsing, grammar, structured logging, and output escaping.

**Exercise 6 — Alias reuse.** Key ID `key-1` previously pointed to secret A and later to secret B. Propose immutable key record/version IDs and metadata retention so forensics can distinguish events from the two eras.

**Exercise 7 — Authn vs. authz.** Client merchant A has a valid MAC, fresh nonce, and verified Key ID, yet requests updating merchant B's order. Write two audit events showing the distinct outcomes.

**Exercise 8 — False key attribution.** An attacker sends 1 million requests claiming `key_id=k-victim` with fake MACs. A dashboard counts `claimedKeyId` and warns the victim their key was used 1 million times. What went wrong? How should such events be reported accurately?

**Exercise 9 — Gateway.** A proxy rewrites `X-Key-Id`/Authorization `key_id` without re-signing. What happens to the MAC? What should and should not be recorded in the security audit?

**Exercise 10 — Shared secrets and non-repudiation.** Why is an audit event containing Key ID and a matching HMAC insufficient to prove to an outside third party that only one organization created the message?

**Exercise 11 — Failover.** Two backend nodes hold differing key-state snapshots: A sees `REVOKED`, B still sees `VERIFY_ONLY`. What audit discrepancies can emerge? Propose key-store consistency/TTL/cutover policies.

**Exercise 12 — Audit loss.** The audit pipeline loses connectivity to the SIEM. When must you fail closed, and when can durable event queuing suffice? Prove events are genuinely persisted or trigger retry/alerting mechanisms.

**Exercise 13 — Java 17.** Extend `AuditEvent` to include an immutable `trustedKeyRecordId` and `keyPolicyVersion`. Ensure those fields are never populated before MAC success and contain no secrets.

**Exercise 14 — Property test.** Generate candidate client/key IDs containing unusual ASCII characters; assert no `AUTHENTICATED` event is emitted if headers are invalid or MACs mismatch. Use test fixtures free of production secrets.

**Exercise 15 — HMAC vs. business ledger.** Two retried requests both authenticate using two different keys with the same idempotency key and commit only one payment. How many authn events should appear in the security audit? How many transactions in the business ledger?

## 13. Implementation Checklist

| Group | Check |
|---|---|
| **Key ID semantics** | Key ID is a selector, not a secret or proof of possession |
| **Claim vs. verified** | `claimedKeyId` and `verifiedKeyId` are distinct fields with explicit trust semantics |
| **Client/audience** | Key lookup and audits bind `(audience, clientId, keyId)`, not bare key ID text |
| **Immutable identity** | Maintain key record ID/version or a strict no-Key-ID-reuse policy |
| **Signed binding** | Key ID, client ID, method, raw URI/query, headers, timestamp, nonce, and body hash are in canonical bytes |
| **Signature** | Full 32-byte HMAC-SHA-256, strict unpadded Base64URL, `MessageDigest.isEqual` |
| **Key state** | `ACTIVE`/`VERIFY_ONLY` deadlines/`REVOKED` enforced via trusted store/server clock |
| **Timestamp** | Canonical Unix epoch seconds, skew window, and overflow handling |
| **Replay** | CSPRNG nonce, atomic per-authenticated-client namespace, TTL covering full time window |
| **Event schema** | Version, server time, event ID, service audience, trusted correlation IDs, outcome, stage |
| **Audit accuracy** | Never count MAC mismatches, lookup hits, or replays as authenticated successes |
| **Authz separation** | Separate event for action/resource policy; never grant rights by Key ID alone |
| **Lifecycle audit** | Separate actor/target, previous/new states, approval/reason, immutable key version |
| **Sensitive data** | Never log shared secrets, raw Authorization, raw full signatures, or raw bodies/nonces by default |
| **Structured logging** | Proper escaping; reject log injection and duplicate/malformed signed headers |
| **Audit durability** | Append-only/integrity, access control, encryption, event delivery/retry/dedup/alerts |
| **Retention/privacy** | Minimal metadata, treat key ID as sensitive per policy, bound cardinality |
| **Gateway** | Never rewrite signed selectors; never trust `X-Verified-Key-Id` from the Internet |
| **Operations** | Monitor legitimate key usage, revoked attempts, old-key migration, SIEM lag |
| **Testing** | HMAC known-answer, invalid claims, tampering, replay, concurrency, rotation, proxy, log sink failure |

## 14. Conclusion

**Key ID in auditing** is not simply "logging the `key_id` value from an HTTP request." In HMAC authentication, you must separate **two distinct data sources**: `claimedKeyId` asserted by the client before authentication and `verifiedKeyId` taken from the trusted key record **only after the MAC matches**. Even when a MAC is valid, audits must still distinguish **fully authenticated requests** from **requests rejected due to timestamps, nonce replays, or authorization**.

A responsible design binds Key ID inside the canonical request, looks up secrets by exact audience/client/key, checks key rotation/revocation against server time, reserves nonces atomically, and emits events with **stage, outcome, trusted correlation IDs, and key state/version**. Logs must be protected from injection, secret/tag leakage, tampering/deletion, event loss, and unauthorized access. Key ID tracking supports investigations and migrations, yet **never turns shared-secret HMAC into a non-repudiation signature** or grants principals access to resources.

**References:**

- [RFC 2104 — HMAC: Keyed-Hashing for Message Authentication](https://www.rfc-editor.org/rfc/rfc2104): HMAC algorithm foundations and shared secrets.
- [RFC 4231 — HMAC-SHA-256 Test Vectors](https://www.rfc-editor.org/rfc/rfc4231): known-answer tests, including Test Case 1.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): Authorization, methods, HTTP fields, authentication semantics.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): framing, request parsing, duplicate fields, and intermediaries.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): pseudo-headers and HTTP/2-to-HTTP/1.1 mapping.
- [RFC 9421 — HTTP Message Signatures](https://www.rfc-editor.org/rfc/rfc9421): a separate HTTP signing standard; `hmac-key-audit-v1` is an illustrative contract only.
- [RFC 4648 — Base-N Encodings](https://www.rfc-editor.org/rfc/rfc4648): Base64URL, padding, and canonical encoding.
- [NIST SP 800-92 — Guide to Computer Security Log Management](https://csrc.nist.gov/pubs/sp/800/92/final): security log management, analysis/retention/audit controls.
- [NIST SP 800-57 Part 1 — Recommendation for Key Management](https://csrc.nist.gov/pubs/sp/800/57/pt1/r5/final): key lifecycle management principles.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): log injection, events to record, and data protection.
- [Java SE 17 — javax.crypto.Mac](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/javax/crypto/Mac.html): JCA HMAC-SHA-256.
- [Java SE 17 — MessageDigest](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/security/MessageDigest.html): SHA-256, `isEqual`.
- [Java SE 17 — SecureRandom](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/security/SecureRandom.html): generating IDs/nonces.
- [Java SE 17 — Clock](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/time/Clock.html): UTC/fixed clocks for audit tests.
- [Java SE 17 — ConcurrentHashMap](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/ConcurrentHashMap.html): atomic `compute` within one JVM, not a replacement for a distributed nonce store.
- [Redis — SET](https://redis.io/docs/latest/commands/set/): reference on `NX`/`EX`/`PX` for atomic nonce reservation per datastore contract.
