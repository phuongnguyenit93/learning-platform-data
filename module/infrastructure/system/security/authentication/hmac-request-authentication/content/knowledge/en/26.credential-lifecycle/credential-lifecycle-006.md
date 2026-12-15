# Credential Suspension: Temporarily Suspending Credentials in HMAC HTTP Request Authentication

## 1. What Is Credential Suspension?

**Credential suspension** is the decision to **temporarily stop accepting a credential** for request authentication, even when the Key ID exists, the shared secret is valid, and the computed HMAC signature matches completely. Unlike deletion or permanent revocation, suspension can be **resumed** once the suspending condition is resolved and an authorized party confirms the credential remains trustworthy.

The **Credential suspension** lesson belongs to the **Credential lifecycle** chapter of the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module. The module teaches how to design HTTP request authentication using **HMAC with a shared secret** and a canonical request containing HTTP method, URI, and signed headers or body; verifying signatures, preventing replay via timestamp/nonce, managing key rotation, testing proxies/gateways, and **distinguishing authentication from authorization**. In this context, the suspended status must be a **server-side credential registry decision**, never a self-asserted client header.

Suppose a partner is authorized to call a payment creation API:

```http
POST /v1/payments?dryRun=false HTTP/1.1
Host: api.example.test
Content-Type: application/json
Idempotency-Key: 550e8400-e29b-41d4-a716-446655440000
X-Key-Id: kid_AAAAAAAAAAAAAAAAAAAAAA
X-Signature-Version: hmac-suspension-v1
X-Timestamp: 2026-11-28T10:00:00Z
X-Nonce: AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
X-Signature: <64 lowercase hex characters>

{"paymentId":"P-42","amount":90000,"currency":"VND"}
```

`kid_A...` and the all-`A` nonce here are **structural placeholders only**, lacking entropy suitable for real systems. Production must use provisioned Key IDs, fresh CSPRNG nonces per attempt, and real MACs computed from shared secrets.

Suppose the security team **suspends this credential at 10:01:00 UTC** because anomalous activity is not yet explained. When a request arrives at 10:01:02:

- The Key ID can still resolve to the credential record.
- The client may still hold the shared secret and compute a **valid MAC**.
- The timestamp still falls inside the 5-minute window; the nonce may be completely fresh.
- Yet **the credential is `SUSPENDED`**, so the server **never issues a verified principal** and **never executes the payment**.

This is the core requirement: **a valid HMAC proves possession of the corresponding secret, not that the credential is currently permitted for use at verification time**.

### Which Situations Call for Suspension?

| Situation | Why Consider Suspension? | Next Step |
| --- | --- | --- |
| Unusual traffic burst from an integration | Need to halt new request acceptance while investigating without concluding secret leakage yet. | Investigate, reconcile audits; resume if still trusted or revoke if compromised. |
| Partner requests "pause integration" | They want to pause API credentials while keeping provisioning details for recovery. | Verify requester identity, log reason, and follow resume workflow. |
| Operational or compliance verification incomplete | Temporarily lock credential usage without deleting the business account. | Complete checks, obtain approval and audit before resuming. |
| Repeated rate-limit abuse | May need a temporary block while handling an incident. | Distinguish rate limiting from suspension; avoid flipping state every second. |
| Suspected secret exposure | Suspension acts as initial containment. | **Prioritize revoke/rotate** if suspicion is substantiated; never auto-resume a leaked secret. |
| Billing/contract hold | Need to halt a credential or product per commercial policy. | Separate credential suspension from business authorization/entitlement; never silently grant permissions on resume. |

## 2. Distinguishing Suspension, Expiration, Revocation, Rotation, and Authorization

| Concept | Characteristic | Can the same secret be reused? |
| --- | --- | --- |
| **ACTIVE** | Credential permitted to authenticate requests, if unexpired and in scope. | Yes, when HMAC/time/nonce pass. |
| **SUSPENDED** | Temporarily **not** allowed to authenticate; record kept for investigation/controlled recovery. | **No while suspended**; usable only after an approved resume. |
| **REVOKED** | Revoked; a terminal state in this lesson's contract. | **No**; continuing requires issuing a new credential/secret. |
| **NOT_YET_VALID** | Issued yet before `notBefore`; time-based eligibility, not necessarily a distinct lifecycle state. | No before activation time. |
| **EXPIRED** | Reached `acceptUntil` / `expiresAt`; disallowed past expiration. | No past expiration; must issue a new credential. |
| **ROTATION** | Issuing `K2`/`ID2` and migrating clients off `K1`/`ID1` with bounded overlap. | `K1` remains usable **if `ACTIVE` and unexpired**; `SUSPENDED`/`REVOKED` states still apply. |
| **AUTHORIZATION DENIED** | Caller may be authenticated, yet lacks permissions for the action/resource. | Secret may remain `ACTIVE`; does not mean suspending the credential. |
| **RATE LIMITED** | Traffic quota exceeded per policy. | Credential can remain `ACTIVE`; request throttled/rejected at another layer. |

Example: `merchant-a` has two Key IDs `ID1` and `ID2` mapping to the same **verified principal**. If only **`ID1` is `SUSPENDED`**, requests signed with `ID2` can still authenticate if `ID2` is permitted, unless policy requires **suspending the entire principal/account**. Never assume suspending one credential automatically locks all credentials of that principal.

Conversely, if the goal is **halting all access for a principal**, changing the status of a single Key ID is insufficient; you need an account/principal entitlement policy or explicitly scoped bulk credential suspension.

### Suspension Is Not Simply Deleting the Secret

Deleting the secret on suspension makes resuming hard to control and can accidentally turn a "temporary pause" into an unintended "revocation." Keeping the secret protected in a vault makes sense if it **remains trustworthy**, while the server still blocks the credential in **`SUSPENDED` state**. If the secret is suspected of leakage, "keeping it around to make resuming convenient" is not a safe reason to re-enable the credential.

## 3. Illustrative Credential State Model

This lesson uses **lifecycle states persisted in the registry**:

```text
ACTIVE | SUSPENDED | REVOKED
```

And two time bounds:

```text
notBefore <= serverNow < acceptUntil
```

`NOT_YET_VALID` and `EXPIRED` are **validity states derived from UTC time**. They do not necessarily require mutating a database enum column when the clock crosses the boundary.

```mermaid
flowchart TD
    P["Credential provisioned / registered"] --> A["ACTIVE per policy upon reaching notBefore"]
    A -->|Admin pause / investigate| S["SUSPENDED"]
    S -->|Approved resume, secret still trusted| A
    A -->|Compromise / terminate| R["REVOKED (terminal)"]
    S -->|Compromise confirmed / permanent close| R
    R --> X["Do not recover same credential; issue new Key ID + secret"]
    A --> T["Time gate: notBefore <= now < acceptUntil"]
    T -->|Outside window| D["Do not authenticate: not-yet-valid / expired"]
    S --> D2["Do not authenticate even if time window is valid"]
```

### Which State Transitions Are Allowed?

| Current | Control-plane command | Outcome per lesson profile | Rationale |
| --- | --- | --- | --- |
| `ACTIVE` | `suspend(reason, expectedRevision)` | `SUSPENDED`, revision increments. | Pause, retain record and audit reason. |
| `SUSPENDED` | `resume(approved, expectedRevision)` | `ACTIVE`, revision increments **if reason permits**. | Recover only after investigation/approval. |
| `SUSPENDED` due to **suspected secret compromise** | `resume` | **Reject** per sample security policy. | Never reuse a potentially leaked secret; rotate/revoke. |
| `ACTIVE` | `revoke(expectedRevision)` | `REVOKED`, revision increments. | Revoke. |
| `SUSPENDED` | `revoke(expectedRevision)` | `REVOKED`, revision increments. | Terminate an untrusted or unneeded credential. |
| `REVOKED` | `resume` or `suspend` | **Reject**. | `REVOKED` is terminal, no resurrection. |
| `SUSPENDED` | `suspend` again | Return conflict or idempotent status per published control-plane API. | Prevent silently overwriting reasons/approvals. |
| `ACTIVE` | `resume` | Reject or no-op per contract; this lesson rejects. | Control plane must have explicit semantics. |

**The source of truth is the server-side registry**, never a client-sent `X-Credential-Status: active`. Every suspend/resume/revoke action must be **authorized, audited, and atomically updated by version/revision**.

### Why Require `policyRevision`?

Suppose two operators act concurrently:

```text
T0: Credential C, state=ACTIVE, revision=8
Admin A: suspends C (from revision 8)
Admin B: resumes C from a stale screen showing revision 8
T1: Admin A updates to SUSPENDED, revision=9
T2: Admin B must NOT overwrite ACTIVE based on snapshot revision=8
```

Use **compare-and-swap** or conditional updates `WHERE revision = :expectedRevision`, incrementing revision on a successful transition. On version mismatch, return a conflict and require the operator to reload fresh state. For security-sensitive operations, **approval and reason** must also be bound to the audited transition event.

## 4. At What Instant Is Suspension Checked?

A common mistake: `X-Timestamp` is a **client-declared, HMAC-signed** timestamp, not the source deciding whether a credential is `ACTIVE` or `SUSPENDED`. Always use the **server clock and authoritative state** at verification time.

```text
Client signs at       09:59:58Z   credential C is still ACTIVE
Security suspends at  10:00:00Z   C transitions to SUSPENDED
Server receives at    10:00:02Z   valid MAC, fresh timestamp

Verdict = REJECT (C is SUSPENDED at verification time)
```

Never let "requests signed before suspension" bypass suspension by default. If a product has special requirements to honor in-flight requests received before cutoff, design explicit **trust boundaries, acceptance points, and auditing** rather than ignoring status on individual nodes.

### Typical Request Processing Order

```mermaid
flowchart TD
    A["HTTP ingress: size, method, target, header lines"] --> B["Strict parse key ID, version, timestamp, nonce"]
    B --> C["Lookup exact credential in trusted registry"]
    C --> D{"ACTIVE? Within credential validity? Right audience/scope?"}
    D -->|No| X["Reject / no verified principal"]
    D -->|Yes| E["Canonical request + HmacSHA256"]
    E --> F{"Full MAC matches?"}
    F -->|No| X
    F -->|Yes| G{"Timestamp fresh?"}
    G -->|No| X
    G -->|Yes| H["Atomic nonce claim in shared replay cache"]
    H --> I{"Claim succeeded?"}
    I -->|No / unknown| X
    I -->|Yes| J["Recheck credential revision/state if policy requires"]
    J --> K{"Still ACTIVE / same revision?"}
    K -->|No| X
    K -->|Yes| L["Verified principal -> authorization"]
    L --> M["Idempotency + business transaction"]
```

**Do not claim nonces for requests rejected upfront due to `SUSPENDED` or bad MAC**, preventing attackers without the secret from polluting replay caches. If a request already claimed a nonce and was then rejected because the credential changed state mid-flight, **never delete the nonce to "compensate"**; doing so could reopen a replay window while the request remains valid.

### Does Checking Twice Eliminate Every Race?

**No.** Reading state before MAC and re-reading just before the handler only **narrows** the race window: a suspension can still arrive **after the final check** and **before business commit**. If the system promises "every side effect starting after a committed suspension is blocked," coordinate at an **atomic/linearizable decision point**—for example, gateway admission and backend work tokens fenced by policy epoch, transactions validating version alongside DB commits, or appropriate locking/fencing. For side effects on external payment providers, also add downstream idempotency and reconciliation.

The Java code below performs a **pre-check and revision recheck**, while explicitly noting this **does not prove global atomic suspension** across a distributed network.

## 5. Why Does a "Valid MAC" Still Fail for a Suspended Credential?

HMAC-SHA256 verifies:

```text
expectedMac = HMAC-SHA256(sharedSecret, canonicalRequestBytes)
receivedMac = strictHexDecode(X-Signature)
macMatches = constantTimeEquals(expectedMac, receivedMac)
```

Suspending **does not necessarily change secret bytes**. The client can still compute the exact same `receivedMac` as before. **Lifecycle state** is a policy gate **outside HMAC mathematics**:

```text
authenticated =
    credentialFound
    AND credentialActiveAtServerDecision
    AND notBefore <= serverNow < acceptUntil
    AND audience/route/version allowed
    AND HMAC full signature valid
    AND timestamp fresh
    AND nonce claimed atomically
```

Only after passing authentication is `VerifiedPrincipal`/security context created. **Authorization** is a separate step: is this principal permitted to invoke `POST /v1/payments`, charge that account, or stay within transaction limits?

An anti-pattern:

```java
// WRONG: MAC matches so treat credential as authorized despite SUSPENDED state.
if (MessageDigest.isEqual(expectedMac, receivedMac)) {
    return principal;
}
```

You must verify **credential state** and permissions from the **server-side registry**, not just the MAC. This also means that while a credential is `SUSPENDED`, the client **re-signing with a fresh nonce** will not bypass the block. The client can only wait for an approved resume or be **provisioned a separate credential upon approval**.

### Credential-Level vs. Principal-Level Suspension

Suppose:

```text
principal merchant-a
    credential ID1 -> SUSPENDED
    credential ID2 -> ACTIVE
```

- **Credential-level suspension:** only `ID1` is blocked; `ID2` can continue if validly issued and the account has no further restrictions. Used to investigate a misconfigured integration or pause a single API key.
- **Principal/account-level suspension:** blocks all credentials belonging to `merchant-a`, requiring a **separate policy gate** so the client cannot route around via `ID2`.
- **Route/audience suspension:** disables permissions on a specific endpoint or audience in policy without necessarily suspending the whole credential.

You must **define the suspended target** in the control plane, audits, and API error mappings. Never use the term "account suspended" for an operation that only changes **a single Key ID**; that causes dangerous confusion during incident response.

## 6. Suspension Management APIs Belong to the Control Plane, Not the Data Plane

`POST /v1/payments` is the **data plane**, where clients use credentials to sign requests. `suspendCredential`, `resumeCredential`, and `revokeCredential` belong to the **control plane**, callable only by authenticated and authorized administrators/operators/services.

Pseudocode for a control-plane operation:

```text
suspendCredential(
  immutableCredentialId,
  expectedPolicyRevision,
  suspensionReason,
  actorIdentity,
  approvalReference,
  requestId
):
  require role/permission "credentials.suspend" for that principal/scope
  require reason in allowed enum
  require audit context; approval if policy requires
  atomically change ACTIVE -> SUSPENDED if revision still expected
  increment revision, store reason/time/actor
  emit durable audit event / outbox
  propagate policy invalidation to verifiers
  return state + new revision
```

Similarly, `resumeCredential` must enforce:

- **Re-confirming the actor's identity and authorization**, never letting the suspended credential authenticate to resume itself.
- **Reason and incident-resolution evidence**, distinguishing administrative pause from suspected compromise.
- **Condition that the secret remains trusted**; if compromise is suspected, revoke/rotate instead of resuming.
- **Expected revision**; never overwrite newer changes made by the security team.
- **Re-validating `notBefore`, `expiresAt`, tenant/account policy, and scope**; resuming never extends credential expiry or grants new permissions.
- **Auditing, change tickets/approvals as required**, and confirming policy updates reach all verifiers.

### Avoid Confusing "Resume" with "Rotate"

**Resuming** `C1` means **continuing to use `C1`'s same Key ID/secret** once trust is confirmed. **Rotating** means **issuing a different secret and different Key ID**, potentially keeping `C1` suspended/revoked.

If `C1` was suspended for **suspected secret compromise**, resuming `C1` risks letting an attacker continue signing HMACs. In this lesson's profile, reason `SUSPECTED_COMPROMISE` **cannot be resumed**; you must revoke `C1` and issue a new credential `C2` through an authenticated provisioning workflow.

### Should Suspension Auto-Expire After 15 Minutes?

It depends on the cause and threat model. Suspension for **traffic/quota overload** likely calls for circuit breakers/rate limiting rather than lifecycle state. Suspension for **suspected secret compromise** must never auto-expire on a timer. If a product supports `suspendedUntil` for administrative holds, define who approves it, what audits are logged, and how authoritative status updates; never assume a timer expiring proves the secret is safe.

In this lesson, all resumes are **explicit** and post-approval; **never auto-resume** from a header, signed timestamp, or client clock.

## 7. HMAC-SUSPENSION-V1 Contract: Signed Key ID and Server-Only State

To link credential suspension to HTTP request authentication, we define the **`hmac-suspension-v1`** profile, **strictly an illustrative lesson contract**, not a built-in HTTP standard.

```http
POST /v1/payments?dryRun=false HTTP/1.1
Host: api.example.test
Content-Type: application/json
Idempotency-Key: 550e8400-e29b-41d4-a716-446655440000
X-Key-Id: kid_AAAAAAAAAAAAAAAAAAAAAA
X-Signature-Version: hmac-suspension-v1
X-Timestamp: 2026-11-28T10:00:00Z
X-Nonce: AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
X-Signature: <64 lowercase hex characters>

{"paymentId":"P-42","amount":90000,"currency":"VND"}
```

### Signing and Verification Rules

| Component | Lesson Contract Rule |
| --- | --- |
| Method and target | `POST` and raw target `/v1/payments?dryRun=false`; never reorder query/path after signing. |
| Audience | `https://api.example.test` from trusted routing config; credential must be scoped to this audience. |
| Body | Non-empty UTF-8 JSON, max 1 MiB in demo, no `Content-Encoding`; sign SHA-256 digest of **body bytes after transfer framing yet before JSON parsing**. |
| `Content-Type` | Exactly one validated `application/json`. |
| `Idempotency-Key` | Exactly one lowercase UUID v4, signed; kept constant across retries of the same logical payment. |
| `X-Key-Id` | Exactly one field; opaque `kid_` + unpadded Base64URL of 16 random bytes, case-sensitive exact lookup. |
| `X-Signature-Version` | `hmac-suspension-v1` maps to the canonical schema and `HmacSHA256`; never let clients pick arbitrary algorithms. |
| `X-Timestamp` | UTC `YYYY-MM-DDTHH:mm:ssZ`, signed, `MAX_AGE=300s`, `MAX_FUTURE_SKEW=30s`, both bounds inclusive. |
| `X-Nonce` | 24 random CSPRNG bytes, unpadded Base64URL (32 chars); fresh per HTTP attempt, signed. |
| `X-Signature` | 64 lowercase hex chars of the full 32-byte HMAC-SHA256; this field itself is **excluded** from canonical bytes. |
| Field lines | Case-insensitive field names, each signed field appears on **exactly one field line**; reject duplicates before framework merging. |
| Canonical framing | Lines joined by LF `0A`, UTF-8 encoded, **no trailing LF**; signed header names in lowercase. |

Canonical message:

```text
HMAC-SUSPENSION-V1
POST
https://api.example.test
/v1/payments?dryRun=false
content-type:application/json
idempotency-key:550e8400-e29b-41d4-a716-446655440000
x-key-id:kid_AAAAAAAAAAAAAAAAAAAAAA
x-signature-version:hmac-suspension-v1
x-timestamp:2026-11-28T10:00:00Z
x-nonce:AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
<64 lowercase hex characters of SHA-256(bodyBytes)>
```

The last line is a **placeholder** that must be replaced with the actual digest, **without signing `<`/`>`**. The client computes:

```text
bodyDigest = SHA-256(bodyBytes)
canonicalBytes = UTF8(fixed canonical lines with bodyDigestHex)
signature = lowercaseHex(HMAC-SHA256(sharedSecretForKeyId, canonicalBytes))
```

**Credential state is not decided by the client and never carried in the request.** No signed `X-Credential-Status: ACTIVE` header can override authoritative status. If a caller swaps Key IDs to evade suspension without knowing the other secret, HMAC fails; if the caller actually holds another **active** credential, blocking the entire principal must be enforced by a separate policy.

### Clients Can Still Sign While a Credential Is Suspended

This is a key property of symmetric HMAC secrets: **suspension does not erase the client's knowledge** of the secret. An un-updated SDK may continue signing and sending requests with the suspended Key ID. The verifier must **fail closed**, never forwarding the request to handlers and never falling back to another Key ID/secret when the suspended record's HMAC cannot be accepted.

### Why Never "Try All Secrets"?

During rotation, two credentials `K1`/`ID1` and `K2`/`ID2` coexist. If `ID1` is suspended, a request claiming **`ID1`** must never be retried against `K2` or other secrets and accepted as `ID2`:

```text
Client sends X-Key-Id: ID1
server -> exact lookup(ID1)
if state(ID1) != ACTIVE -> REJECT
else -> verify HMAC only with secret(ID1)
```

Fallback scanning breaks identity, state, permission scope, and audit boundaries; it can allow a suspended credential to access the system through another ID's secret.

## 8. Timestamp, Nonce, and Idempotency Do Not Replace Suspension

A request arriving from a suspended credential may have:

```text
MAC VALID                  true
timestampFresh             true
nonceNeverUsed             true
credentialState            SUSPENDED
result                     REJECT
```

When resuming a credential after an administrative pause, **never replay an old request over 5 minutes old**, even if its HMAC is valid. The client must construct a **new request attempt** with a fresh timestamp/nonce/MAC. If it is the same logical payment, the client keeps the **`Idempotency-Key`** so the server does not double-create the payment when the prior outcome was uncertain.

### Should Nonces Be Retained Across Suspend/Resume?

- If a request is blocked **upfront because it is `SUSPENDED`**, do not claim the nonce: the cache should be reserved for requests passing credential policy/MAC/time window to prevent nonce poisoning.
- If a request passed MAC and **already claimed its nonce** before suspension occurred mid-flight, the cache entry **stays until TTL expires**; never delete nonces on suspend/resume.
- Upon resume, requests that already claimed a nonce without completing business processing must retry with a **fresh nonce**, never replaying the old request.
- The nonce cache must be **shared across nodes** with atomic insert-if-absent and TTL covering the time window; an in-memory map is a simulation only.
- Never treat stale cache entries as "credential active": **key lifecycle** must be checked independently.

### Suspension and Business Idempotency

Suppose attempt A for payment `P-42` succeeded prior to suspension, yet the response was lost. After resume, the client sends attempt B for the same payment with the **same idempotency key**, yet fresh timestamp/nonce/MAC. The idempotency store scoped by **verified principal + action + key** must return the previous outcome without creating a second payment. Rotating Key IDs must also not break the idempotency scope of the same principal.

### A Subtlety: Requests Signed While Suspended Could Pass After Resume

Under this illustrative HMAC profile, **the server does not claim nonces** for requests rejected solely because the credential is `SUSPENDED`. Consequently, if the credential is resumed quickly, a request signed before or during suspension whose **nonce was not yet consumed** and whose **timestamp remains inside the 300-second window** can pass verification **after resume**. This **does not mean it was permitted while suspended**: the authentication decision occurs at **the instant the server evaluates the request post-resume**, when the state is `ACTIVE`.

```text
10:00:00  C becomes SUSPENDED
10:00:30  Client signs R with timestamp=10:00:30, nonce=N (valid MAC)
10:00:31  R arrives at server: SUSPENDED -> reject, N not claimed
10:01:00  Authorized operator RESUMES C
10:01:01  Same R arrives at server: ACTIVE, timestamp fresh, N unclaimed
           -> under simple HMAC-SUSPENSION-V1, may ACCEPT
```

**Client recommendation:** after resume, construct a fresh HTTP attempt with fresh timestamp/nonce/HMAC rather than replaying the old request. However, a **client recommendation does not enforce a server-side security invariant**. If your threat model requires that requests signed prior to resume **must never be accepted post-resume**, add a **signature-bound epoch/generation mechanism**:

- The server increments a **credential admission epoch** on suspend/resume and distributes the current epoch to authenticated clients via the provisioning/control plane.
- The client includes `X-Credential-Epoch` inside the **HMAC-signed canonical request**, and the server requires that epoch to **exactly match the current authoritative epoch** post-resume.
- Requests carrying an old epoch fail even if timestamp/nonce remain valid. Altering the epoch header alone while keeping the old signature fails with MAC mismatch.
- The epoch itself **is not a secret** and does not replace checking state, HMAC, timestamp, nonce, or authorization; an active secret holder can still sign **new** attempts under the new epoch.

If choosing the epoch variant, publish a distinct signature profile/version and golden fixtures (e.g., `hmac-suspension-v2`), never silently adding headers to V1 canonical bytes while claiming V1 clients remain compatible. **The Java demo below implements V1 without a signed epoch**, explicitly illustrating the difference between "rejected while `SUSPENDED`" and "permanently invalidating every pre-resume signed request."

## 9. Java 17+: State Machine and HMAC Verifier Respecting `SUSPENDED`

Below is a **standalone Java 17** class named `CredentialSuspensionDemo.java`. It combines a control-plane state machine with data-plane HMAC verification to answer the core question: **what happens when the MAC is valid yet the credential is `SUSPENDED`?**

Components illustrated:

1. **Provisioning:** server generates an opaque Key ID and **independent** secret from `SecureRandom`, registering the record with principal, audience, allowed route/version, and lifetime.
2. **Control plane:** `suspend`, `resume`, and `revoke` use **expected revision** with `ConcurrentHashMap.compute` to prevent stale updates in **one JVM**; `SUSPECTED_COMPROMISE` cannot be resumed.
3. **Client signing:** each attempt uses a fresh timestamp/nonce; Key ID, idempotency key, and body digest are signed components.
4. **Server verification:** strict header parsing, exact Key ID lookup, credential state/time/scope check, HMAC-SHA256, constant-time MAC comparison, freshness, and nonce claim; after claiming, rechecks **policy revision**.
5. **Test cases:** `ACTIVE` PASS, `SUSPENDED` rejected even with valid client signing, approved resume, replay, stale timestamp, revocation, second credential on same principal, duplicate headers, tampering, outages, and state changing **mid-verification**.

**Important limitations:** this is a **single-JVM** simulation. Its registry, audits, and nonce cache **are neither durable nor distributed and lack persistent revocation guarantees**. `Request` assumes a trusted HTTP adapter already captured field lines, raw request target, and body snapshot; the demo does not implement HTTP parsing, TLS/mTLS, distributed transactions, databases, KMS, or business handlers.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import java.time.format.DateTimeParseException;
import java.time.temporal.ChronoUnit;
import java.util.ArrayList;
import java.util.Base64;
import java.util.HashMap;
import java.util.HexFormat;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicBoolean;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class CredentialSuspensionDemo {
    private static final String VERSION = "hmac-suspension-v1";
    private static final String AUDIENCE = "https://api.example.test";
    private static final String TARGET = "/v1/payments?dryRun=false";
    private static final String TYPE = "application/json";
    private static final HexFormat HEX = HexFormat.of();
    private static final Duration MAX_AGE = Duration.ofSeconds(300);
    private static final Duration FUTURE_SKEW = Duration.ofSeconds(30);
    private static final Duration NONCE_TTL = Duration.ofSeconds(360);
    private static final Set<String> REQUIRED_HEADERS = Set.of(
            "content-type", "idempotency-key", "x-key-id",
            "x-signature-version", "x-timestamp", "x-nonce",
            "x-signature");

    public enum Lifecycle { ACTIVE, SUSPENDED, REVOKED }
    public enum SuspendReason {
        ADMIN_HOLD, CLIENT_REQUEST, SUSPECTED_COMPROMISE
    }
    public enum Verdict {
        ACCEPTED, MALFORMED, UNKNOWN_KEY, INACTIVE,
        OUT_OF_SCOPE, BAD_MAC, STALE_TIMESTAMP,
        FUTURE_TIMESTAMP, REPLAY, STORE_UNAVAILABLE, POLICY_CHANGED
    }

    public record FieldLine(String name, String value) {}

    // Immutable snapshot; copies body so signer/verifier see exact same bytes.
    public record Request(
            String method, String rawTarget, String trustedAudience,
            List<FieldLine> headers, byte[] body) {
        public Request {
            headers = headers == null ? null : List.copyOf(headers);
            body = body == null ? null : body.clone();
        }
        @Override public byte[] body() {
            return body == null ? null : body.clone();
        }
    }

    public record ClientKey(String keyId, byte[] secret) {
        public ClientKey {
            secret = secret == null ? null : secret.clone();
        }
        @Override public byte[] secret() {
            return secret == null ? null : secret.clone();
        }
    }

    // Server-side credential record. secret is never returned over HTTP.
    public record Credential(
            String keyId, String immutableId, String principalId,
            byte[] secret, Lifecycle lifecycle, SuspendReason reason,
            long revision, Instant notBefore, Instant expiresAt,
            String audience, Set<String> allowedTargets,
            Set<String> allowedVersions) {
        public Credential {
            secret = secret == null ? null : secret.clone();
            allowedTargets = Set.copyOf(allowedTargets);
            allowedVersions = Set.copyOf(allowedVersions);
        }
        @Override public byte[] secret() {
            return secret == null ? null : secret.clone();
        }
        public Credential changed(
                Lifecycle next, SuspendReason why) {
            return new Credential(keyId, immutableId, principalId,
                    secret, next, why, revision + 1,
                    notBefore, expiresAt, audience,
                    allowedTargets, allowedVersions);
        }
    }

    public record Verified(
            String principalId, String credentialId,
            long policyRevision, String idempotencyKey, byte[] body) {
        public Verified {
            body = body.clone();
        }
        @Override public byte[] body() { return body.clone(); }
    }

    public record Verification(Verdict verdict, Verified verified) {
        static Verification denied(Verdict why) {
            return new Verification(why, null);
        }
        static Verification accepted(Verified verified) {
            return new Verification(Verdict.ACCEPTED, verified);
        }
    }

    public static final class CredentialRegistry {
        private final ConcurrentHashMap<String, Credential> records =
                new ConcurrentHashMap<>();

        // Illustrates single-JVM provisioning only; K1 secret independent of ID1.
        public ClientKey provision(
                String principal, SecureRandom random,
                Instant notBefore, Instant expiresAt) {
            Objects.requireNonNull(principal);
            Objects.requireNonNull(random);
            if (notBefore == null || expiresAt == null
                    || !notBefore.isBefore(expiresAt)) {
                throw new IllegalArgumentException("Invalid lifetime");
            }
            for (int i = 0; i < 8; i++) {
                byte[] opaque = new byte[16];
                byte[] secret = new byte[32];
                random.nextBytes(opaque);
                random.nextBytes(secret);
                String keyId = "kid_" + Base64.getUrlEncoder()
                        .withoutPadding().encodeToString(opaque);
                Credential record = new Credential(
                        keyId, keyId, principal, secret,
                        Lifecycle.ACTIVE, null, 0, notBefore,
                        expiresAt, AUDIENCE,
                        Set.of(TARGET), Set.of(VERSION));
                if (records.putIfAbsent(keyId, record) == null) {
                    return new ClientKey(keyId, secret);
                }
            }
            throw new IllegalStateException("Key ID collision");
        }

        public Credential findExact(String keyId) {
            return keyId == null ? null : records.get(keyId);
        }

        // Atomic update per key with optimistic expected revision.
        public Credential suspend(
                String keyId, long expectedRevision,
                SuspendReason reason) {
            Objects.requireNonNull(reason, "suspension reason");
            return records.compute(keyId, (id, old) -> {
                if (old == null) {
                    throw new IllegalArgumentException("Unknown key ID");
                }
                if (old.revision() != expectedRevision) {
                    throw new IllegalStateException("Revision conflict");
                }
                if (old.lifecycle() != Lifecycle.ACTIVE) {
                    throw new IllegalStateException("Not ACTIVE");
                }
                return old.changed(Lifecycle.SUSPENDED, reason);
            });
        }

        public Credential resume(
                String keyId, long expectedRevision, Instant serverNow) {
            Objects.requireNonNull(serverNow, "server time");
            return records.compute(keyId, (id, old) -> {
                if (old == null) {
                    throw new IllegalArgumentException("Unknown key ID");
                }
                if (old.revision() != expectedRevision) {
                    throw new IllegalStateException("Revision conflict");
                }
                if (old.lifecycle() != Lifecycle.SUSPENDED) {
                    throw new IllegalStateException("Not SUSPENDED");
                }
                if (old.reason() == SuspendReason.SUSPECTED_COMPROMISE) {
                    throw new IllegalStateException(
                            "Compromised secret requires rotation/revoke");
                }
                if (serverNow.isBefore(old.notBefore())
                        || !serverNow.isBefore(old.expiresAt())) {
                    throw new IllegalStateException(
                            "Credential outside validity period");
                }
                return old.changed(Lifecycle.ACTIVE, null);
            });
        }

        public Credential revoke(String keyId, long expectedRevision) {
            return records.compute(keyId, (id, old) -> {
                if (old == null) {
                    throw new IllegalArgumentException("Unknown key ID");
                }
                if (old.revision() != expectedRevision) {
                    throw new IllegalStateException("Revision conflict");
                }
                if (old.lifecycle() == Lifecycle.REVOKED) {
                    throw new IllegalStateException("Already REVOKED");
                }
                return old.changed(Lifecycle.REVOKED, old.reason());
            });
        }
    }

    private record NonceKey(
            String credentialId, String nonce) {}

    public static final class StoreUnavailableException extends Exception {
        public StoreUnavailableException(String message) {
            super(message);
        }
    }

    public interface NonceStore {
        boolean claim(
                String credentialId, String nonce,
                Instant now, Duration ttl) throws StoreUnavailableException;
    }

    // Guarantees atomicity only within one JVM; production uses shared store.
    public static final class InMemoryNonceStore implements NonceStore {
        private final ConcurrentHashMap<NonceKey, Instant> used =
                new ConcurrentHashMap<>();

        @Override public boolean claim(
                String credentialId, String nonce,
                Instant now, Duration ttl) {
            if (ttl.isNegative() || ttl.isZero()) {
                throw new IllegalArgumentException("Bad nonce TTL");
            }
            AtomicBoolean inserted = new AtomicBoolean(false);
            used.compute(new NonceKey(credentialId, nonce),
                    (key, previousExpiry) -> {
                if (previousExpiry == null
                        || !previousExpiry.isAfter(now)) {
                    inserted.set(true);
                    return now.plus(ttl);
                }
                return previousExpiry;
            });
            return inserted.get();
        }
    }

    private static String trimOws(String value) {
        int start = 0, end = value.length();
        while (start < end && (value.charAt(start) == ' '
                || value.charAt(start) == '\t')) start++;
        while (end > start && (value.charAt(end - 1) == ' '
                || value.charAt(end - 1) == '\t')) end--;
        return value.substring(start, end);
    }

    // HTTP adapter must preserve every field line, including duplicates.
    private static Map<String, String> readHeaders(
            List<FieldLine> rawLines) {
        if (rawLines == null) {
            throw new IllegalArgumentException("Missing headers");
        }
        Map<String, String> values = new HashMap<>();
        for (FieldLine h : rawLines) {
            if (h == null || h.name() == null || h.value() == null
                    || !h.name().matches("[A-Za-z0-9-]{1,128}")) {
                throw new IllegalArgumentException("Malformed header");
            }
            String name = h.name().toLowerCase(Locale.ROOT);
            // Demo accepts only the exact signed fields and optional Host.
            if (!REQUIRED_HEADERS.contains(name)
                    && !"host".equals(name)) {
                throw new IllegalArgumentException(
                        "Unsupported header");
            }
            String value = trimOws(h.value());
            for (int i = 0; i < value.length(); i++) {
                char c = value.charAt(i);
                if (c < 0x20 || c > 0x7e) {
                    throw new IllegalArgumentException(
                            "Control/non-ASCII header value");
                }
            }
            if (REQUIRED_HEADERS.contains(name)
                    && values.putIfAbsent(name, value) != null) {
                throw new IllegalArgumentException(
                        "Duplicate signed header");
            }
        }
        if (!values.keySet().equals(REQUIRED_HEADERS)) {
            throw new IllegalArgumentException(
                    "Missing signed header");
        }
        return Map.copyOf(values);
    }

    private static boolean canonicalKeyId(String value) {
        if (value == null
                || !value.matches("kid_[A-Za-z0-9_-]{22}")) {
            return false;
        }
        String token = value.substring(4);
        try {
            byte[] decoded = Base64.getUrlDecoder().decode(token);
            return decoded.length == 16
                    && token.equals(Base64.getUrlEncoder()
                            .withoutPadding().encodeToString(decoded));
        } catch (IllegalArgumentException bad) {
            return false;
        }
    }

    private static boolean canonicalNonce(String value) {
        if (value == null
                || !value.matches("[A-Za-z0-9_-]{32}")) {
            return false;
        }
        try {
            byte[] decoded = Base64.getUrlDecoder().decode(value);
            return decoded.length == 24
                    && value.equals(Base64.getUrlEncoder()
                            .withoutPadding().encodeToString(decoded));
        } catch (IllegalArgumentException bad) {
            return false;
        }
    }

    private static Instant parseTimestamp(String value) {
        if (value == null || !value.matches(
                "[0-9]{4}-[0-9]{2}-[0-9]{2}T"
                + "[0-9]{2}:[0-9]{2}:[0-9]{2}Z")) {
            throw new IllegalArgumentException("Bad UTC timestamp");
        }
        try {
            Instant parsed = Instant.parse(value);
            if (parsed.getNano() != 0
                    || !parsed.toString().equals(value)) {
                throw new IllegalArgumentException(
                        "Noncanonical timestamp");
            }
            return parsed;
        } catch (DateTimeParseException invalid) {
            throw new IllegalArgumentException(
                    "Invalid timestamp", invalid);
        }
    }

    private static boolean validFields(Map<String, String> fields) {
        return TYPE.equals(fields.get("content-type"))
                && fields.get("idempotency-key").matches(
                    "[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-"
                    + "[89ab][0-9a-f]{3}-[0-9a-f]{12}")
                && canonicalKeyId(fields.get("x-key-id"))
                && VERSION.equals(fields.get("x-signature-version"))
                && canonicalNonce(fields.get("x-nonce"))
                && fields.get("x-signature")
                        .matches("[0-9a-f]{64}");
    }

    private static byte[] canonicalBytes(
            Request request, Map<String, String> fields)
            throws GeneralSecurityException {
        String bodyDigest = HEX.formatHex(
                MessageDigest.getInstance("SHA-256")
                        .digest(request.body()));
        String text = String.join("\n",
                "HMAC-SUSPENSION-V1",
                request.method(),
                AUDIENCE,
                request.rawTarget(),
                "content-type:" + fields.get("content-type"),
                "idempotency-key:" + fields.get("idempotency-key"),
                "x-key-id:" + fields.get("x-key-id"),
                "x-signature-version:"
                        + fields.get("x-signature-version"),
                "x-timestamp:" + fields.get("x-timestamp"),
                "x-nonce:" + fields.get("x-nonce"),
                bodyDigest);
        return text.getBytes(StandardCharsets.UTF_8);
    }

    private static byte[] hmac(
            byte[] secret, byte[] canonical)
            throws GeneralSecurityException {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));
        return mac.doFinal(canonical);
    }

    // Client already provisioned with Key ID / secret pair.
    public static Request sign(
            ClientKey client, String idempotencyKey, byte[] body,
            Instant now, SecureRandom random)
            throws GeneralSecurityException {
        if (client == null || !canonicalKeyId(client.keyId())
                || client.secret() == null
                || client.secret().length < 32
                || random == null || now == null
                || idempotencyKey == null
                || !idempotencyKey.matches(
                    "[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-"
                    + "[89ab][0-9a-f]{3}-[0-9a-f]{12}")
                || body == null || body.length == 0
                || body.length > 1_048_576) {
            throw new IllegalArgumentException("Invalid signer inputs");
        }
        byte[] nonceBytes = new byte[24];
        random.nextBytes(nonceBytes);
        String nonce = Base64.getUrlEncoder()
                .withoutPadding().encodeToString(nonceBytes);
        String timestamp = now.truncatedTo(
                ChronoUnit.SECONDS).toString();

        List<FieldLine> lines = new ArrayList<>(List.of(
                new FieldLine("Content-Type", TYPE),
                new FieldLine("Idempotency-Key", idempotencyKey),
                new FieldLine("X-Key-Id", client.keyId()),
                new FieldLine("X-Signature-Version", VERSION),
                new FieldLine("X-Timestamp", timestamp),
                new FieldLine("X-Nonce", nonce)));
        Request unsigned = new Request(
                "POST", TARGET, AUDIENCE, lines, body);
        Map<String, String> signed = Map.of(
                "content-type", TYPE,
                "idempotency-key", idempotencyKey,
                "x-key-id", client.keyId(),
                "x-signature-version", VERSION,
                "x-timestamp", timestamp,
                "x-nonce", nonce);
        String signature = HEX.formatHex(hmac(
                client.secret(), canonicalBytes(unsigned, signed)));
        lines.add(new FieldLine("X-Signature", signature));
        return new Request("POST", TARGET, AUDIENCE, lines, body);
    }

    public static Verification verify(
            Request request, CredentialRegistry registry,
            NonceStore nonceStore, Clock clock)
            throws GeneralSecurityException {
        if (request == null || registry == null
                || nonceStore == null || clock == null
                || request.method() == null || request.rawTarget() == null
                || request.trustedAudience() == null
                || request.body() == null) {
            return Verification.denied(Verdict.MALFORMED);
        }
        if (!"POST".equals(request.method())
                || !TARGET.equals(request.rawTarget())
                || !AUDIENCE.equals(request.trustedAudience())
                || request.body().length == 0
                || request.body().length > 1_048_576) {
            return Verification.denied(Verdict.MALFORMED);
        }

        Map<String, String> fields;
        Instant issuedAt;
        try {
            fields = readHeaders(request.headers());
            if (!validFields(fields)) {
                return Verification.denied(Verdict.MALFORMED);
            }
            issuedAt = parseTimestamp(fields.get("x-timestamp"));
        } catch (IllegalArgumentException invalid) {
            return Verification.denied(Verdict.MALFORMED);
        }

        String requestedKeyId = fields.get("x-key-id");
        Credential initial = registry.findExact(requestedKeyId);
        if (initial == null) {
            return Verification.denied(Verdict.UNKNOWN_KEY);
        }
        Instant serverNow = clock.instant(); // single now snapshot
        if (initial.lifecycle() != Lifecycle.ACTIVE
                || serverNow.isBefore(initial.notBefore())
                || !serverNow.isBefore(initial.expiresAt())) {
            return Verification.denied(Verdict.INACTIVE);
        }
        if (!requestedKeyId.equals(initial.keyId())
                || !AUDIENCE.equals(initial.audience())
                || !initial.allowedTargets().contains(TARGET)
                || !initial.allowedVersions().contains(VERSION)
                || initial.principalId() == null) {
            return Verification.denied(Verdict.OUT_OF_SCOPE);
        }
        byte[] secret = initial.secret();
        if (secret == null || secret.length < 32) {
            return Verification.denied(Verdict.INACTIVE);
        }

        byte[] expected = hmac(
                secret, canonicalBytes(request, fields));
        byte[] received = HEX.parseHex(fields.get("x-signature"));
        if (expected.length != 32 || received.length != 32
                || !MessageDigest.isEqual(expected, received)) {
            return Verification.denied(Verdict.BAD_MAC);
        }
        if (issuedAt.isBefore(serverNow.minus(MAX_AGE))) {
            return Verification.denied(Verdict.STALE_TIMESTAMP);
        }
        if (issuedAt.isAfter(serverNow.plus(FUTURE_SKEW))) {
            return Verification.denied(Verdict.FUTURE_TIMESTAMP);
        }

        try {
            if (!nonceStore.claim(
                    initial.immutableId(), fields.get("x-nonce"),
                    serverNow, NONCE_TTL)) {
                return Verification.denied(Verdict.REPLAY);
            }
        } catch (StoreUnavailableException unavailable) {
            return Verification.denied(Verdict.STORE_UNAVAILABLE);
        }

        // Recheck state after nonce claim to catch interleaved
        // suspend/resume/revoke calls. Never delete claimed nonce.
        Credential latest = registry.findExact(requestedKeyId);
        if (latest == null || latest.lifecycle() != Lifecycle.ACTIVE
                || latest.revision() != initial.revision()
                || serverNow.isBefore(latest.notBefore())
                || !serverNow.isBefore(latest.expiresAt())) {
            return Verification.denied(Verdict.POLICY_CHANGED);
        }
        return Verification.accepted(new Verified(
                initial.principalId(), initial.immutableId(),
                latest.revision(), fields.get("idempotency-key"),
                request.body()));
        // Handler must still enforce authorization and business idempotency.
    }

    private static Request withChangedKeyId(
            Request original, String newKeyId) {
        List<FieldLine> changed = new ArrayList<>();
        for (FieldLine h : original.headers()) {
            if ("x-key-id".equalsIgnoreCase(h.name())) {
                changed.add(new FieldLine(h.name(), newKeyId));
            } else {
                changed.add(h);
            }
        }
        return new Request(original.method(), original.rawTarget(),
                original.trustedAudience(), changed, original.body());
    }

    private static void expect(
            String testName, Verification actual, Verdict wanted) {
        if (actual.verdict() != wanted) {
            throw new AssertionError(
                    testName + ": wanted " + wanted
                            + ", received " + actual.verdict());
        }
        System.out.println(testName + ": " + actual.verdict());
    }

    private static void expectConflict(Runnable action) {
        try {
            action.run();
            throw new AssertionError("Expected lifecycle conflict");
        } catch (IllegalStateException correct) {
            System.out.println("Invalid transition: REJECTED");
        }
    }

    public static void main(String[] args) throws Exception {
        SecureRandom random = new SecureRandom();
        CredentialRegistry registry = new CredentialRegistry();
        NonceStore nonces = new InMemoryNonceStore();
        Instant t0 = Instant.parse("2026-11-28T10:00:00Z");
        Instant beforeActivation = t0.minusSeconds(86_400);
        Instant expiry = t0.plusSeconds(86_400);
        String idemKey = UUID.randomUUID().toString();
        byte[] body = (
                "{\"paymentId\":\"P-42\",\"amount\":90000,"
                + "\"currency\":\"VND\"}")
                .getBytes(StandardCharsets.UTF_8);

        // Two credentials with distinct Key IDs/secrets under same principal.
        ClientKey k1 = registry.provision(
                "merchant-a", random, beforeActivation, expiry);
        ClientKey k2 = registry.provision(
                "merchant-a", random, beforeActivation, expiry);
        if (k1.keyId().equals(k2.keyId())) {
            throw new AssertionError("Key IDs must be unique");
        }

        Request first = sign(k1, idemKey, body, t0, random);
        Clock clock0 = Clock.fixed(t0, ZoneOffset.UTC);
        expect("Initially ACTIVE",
                verify(first, registry, nonces, clock0),
                Verdict.ACCEPTED);

        // Administrative suspension: request can be mathematically validly
        // signed yet MUST NOT authenticate.
        Credential suspended = registry.suspend(
                k1.keyId(), 0, SuspendReason.ADMIN_HOLD);
        if (suspended.revision() != 1
                || suspended.lifecycle() != Lifecycle.SUSPENDED) {
            throw new AssertionError("Suspension transition failed");
        }
        Instant t1 = t0.plusSeconds(1);
        Request duringPause = sign(k1, idemKey, body, t1, random);
        expect("Signed during SUSPENDED",
                verify(duringPause, registry, nonces,
                        Clock.fixed(t1, ZoneOffset.UTC)),
                Verdict.INACTIVE);

        // Stale control plane revision=0 cannot overwrite revision=1.
        expectConflict(() -> registry.resume(k1.keyId(), 0, t1));
        Credential resumed = registry.resume(k1.keyId(), 1, t1);
        if (resumed.lifecycle() != Lifecycle.ACTIVE
                || resumed.revision() != 2) {
            throw new AssertionError("Resume transition failed");
        }

        // Valid retry uses a NEW request attempt after resume.
        Instant t2 = t0.plusSeconds(2);
        Request afterResume = sign(k1, idemKey, body, t2, random);
        Clock clock2 = Clock.fixed(t2, ZoneOffset.UTC);
        expect("After approved RESUME",
                verify(afterResume, registry, nonces, clock2),
                Verdict.ACCEPTED);
        expect("Same nonce replay",
                verify(afterResume, registry, nonces, clock2),
                Verdict.REPLAY);

        // Valid MAC still cannot save a stale timestamp.
        Request stale = sign(
                k1, idemKey, body, t0.minusSeconds(301), random);
        expect("301 seconds old",
                verify(stale, registry, nonces, clock0),
                Verdict.STALE_TIMESTAMP);
        Request future = sign(
                k1, idemKey, body, t0.plusSeconds(31), random);
        expect("31 seconds future",
                verify(future, registry, nonces, clock0),
                Verdict.FUTURE_TIMESTAMP);

        // Swapped Key ID keeping old HMAC: signed field cannot be altered.
        Request swapped = withChangedKeyId(
                afterResume, k2.keyId());
        expect("Swapped signed Key ID",
                verify(swapped, registry, nonces, clock2),
                Verdict.BAD_MAC);

        // Valid Key ID1 yet mistakenly signed with Key ID2's secret.
        Request mismatched = sign(
                new ClientKey(k1.keyId(), k2.secret()),
                idemKey, body, t2.plusSeconds(1), random);
        expect("Wrong Key ID / secret pair",
                verify(mismatched, registry, nonces,
                        Clock.fixed(t2.plusSeconds(1), ZoneOffset.UTC)),
                Verdict.BAD_MAC);

        // Duplicated signed header even with different casing.
        List<FieldLine> duplicated = new ArrayList<>(afterResume.headers());
        duplicated.add(new FieldLine("x-key-id", k1.keyId()));
        Request duplicate = new Request(
                afterResume.method(), afterResume.rawTarget(),
                afterResume.trustedAudience(), duplicated,
                afterResume.body());
        expect("Duplicate X-Key-Id",
                verify(duplicate, registry, nonces, clock2),
                Verdict.MALFORMED);

        // Cache failure: handler must not execute.
        NonceStore unavailable = (id, nonce, now, ttl) -> {
            throw new StoreUnavailableException("Storage unavailable");
        };
        Request forOutage = sign(
                k2, idemKey, body, t2.plusSeconds(2), random);
        expect("Replay store outage",
                verify(forOutage, registry, unavailable,
                        Clock.fixed(t2.plusSeconds(2), ZoneOffset.UTC)),
                Verdict.STORE_UNAVAILABLE);

        // Simulate suspend occurring right AFTER atomic nonce claim,
        // before revision recheck. Request must not authenticate.
        Instant raceTime = t2.plusSeconds(3);
        Request racing = sign(k1, idemKey, body, raceTime, random);
        NonceStore changesPolicy = (id, nonce, now, ttl) -> {
            boolean first = nonces.claim(id, nonce, now, ttl);
            registry.suspend(
                    k1.keyId(), 2, SuspendReason.ADMIN_HOLD);
            return first;
        };
        expect("Suspend during verification",
                verify(racing, registry, changesPolicy,
                        Clock.fixed(raceTime, ZoneOffset.UTC)),
                Verdict.POLICY_CHANGED);

        // Only a NEW request attempt after resume may be tried.
        Credential activeAgain = registry.resume(
                k1.keyId(), 3, raceTime);
        if (activeAgain.revision() != 4) {
            throw new AssertionError("Unexpected policy revision");
        }

        // Suspected compromise cannot be resumed with the same secret.
        Credential suspicious = registry.suspend(
                k1.keyId(), 4, SuspendReason.SUSPECTED_COMPROMISE);
        expectConflict(() -> registry.resume(
                k1.keyId(), suspicious.revision(), raceTime));
        registry.revoke(k1.keyId(), suspicious.revision());
        Request revokedRequest = sign(
                k1, idemKey, body, t2.plusSeconds(4), random);
        expect("Revoked K1",
                verify(revokedRequest, registry, nonces,
                        Clock.fixed(t2.plusSeconds(4), ZoneOffset.UTC)),
                Verdict.INACTIVE);
        expectConflict(() -> registry.resume(
                k1.keyId(), 6, raceTime)); // REVOKED is terminal.

        // Newly issued K2 still maps to the same principal.
        Request stillActive = sign(
                k2, idemKey, body, t2.plusSeconds(5), random);
        Verification acceptedK2 = verify(
                stillActive, registry, nonces,
                Clock.fixed(t2.plusSeconds(5), ZoneOffset.UTC));
        expect("Another active credential",
                acceptedK2, Verdict.ACCEPTED);
        if (!"merchant-a".equals(
                acceptedK2.verified().principalId())) {
            throw new AssertionError("Principal mapping incorrect");
        }
        System.out.println("Note: business authorization still required.");
    }
}
```

### Reading the Output: What Proves Suspension Actually Works?

| Case | Can HMAC be valid? | Lifecycle / other condition | Internal Verdict |
| --- | --- | --- | --- |
| First `K1` request, `ACTIVE` | Yes | Fresh nonce | `ACCEPTED`. |
| New request signed with `K1` after `suspend(ADMIN_HOLD)` | **Yes** | `K1` is `SUSPENDED` | `INACTIVE`; no verified identity returned. |
| Operator `resume` with stale revision | Irrelevant | Revision changed | Conflict, state unchanged. |
| `resume` with right revision, allowed reason; new attempt | Yes | `ACTIVE`, fresh nonce | `ACCEPTED`. |
| Replaying an already-accepted attempt | Yes | Nonce already claimed | `REPLAY`. |
| Request older than 300 seconds | Yes | Stale timestamp | `STALE_TIMESTAMP`. |
| Swap Key ID keeping old MAC | No | Looks up `K2` yet MAC is `K1` | `BAD_MAC`. |
| Nonce claimed right as security suspends `K1` | Yes | Policy revision changed after claim | `POLICY_CHANGED`, handler not called. |
| `resume` when reason is suspected leak | Irrelevant | `SUSPECTED_COMPROMISE` | Conflict; requires revoke/rotate. |
| `K1` `REVOKED` yet client can still sign | Yes | Terminal state | `INACTIVE`. |
| `K2` of same principal still `ACTIVE` | Yes | No principal-level block | May be `ACCEPTED`; authorization still separate. |

### Why Does the Demo Use `expectedRevision`?

`ConcurrentHashMap.compute` ensures **atomic state updates for a single key within one JVM**. Combining it with revision prevents operators A and B from overwriting each other on stale snapshots:

```text
ACTIVE rev0
  suspend(Admin hold, expected rev0) -> SUSPENDED rev1
  resume(expected rev0)             -> CONFLICT
  resume(expected rev1)             -> ACTIVE rev2
```

In production, use database **conditional updates + audit/outbox in the same transaction**, or storage with suitable CAS/conditional writes. State mutations and audit events must be reconciled; an audit record stored in a local variable **is not proof** of who suspended/resumed a credential.

### Why Use `MessageDigest.isEqual`?

In the profile, signatures are **64 lowercase hex** → decoded into **32 MAC bytes**. Comparing the full MAC via `MessageDigest.isEqual(expected, received)` avoids short-circuiting on the first mismatched byte like some hand-written comparisons. This **does not make the entire HMAC verifier constant-time** (lookups, status checks, length validation, and network latency still differ). Never log expected MACs or secrets for debugging.

### Race Limitations and Business Side Effects

The revision recheck in the demo only catches a suspension occurring **before the recheck**, not one occurring **right after returning `ACCEPTED`**. For strict cutoff guarantees, the business layer requires **admission/fencing/transaction commit mechanisms consistent** with the lifecycle authority, especially when side effects hit external systems.

`Verified` in the demo **is not an authorization grant**. Callers must still check principal scopes, resource ownership, limits, current entitlements, and idempotency before processing payments.

## 10. Enforcing Suspension Consistently Across Nodes and Regions

In production, an HMAC API may be verified at load balancers, gateways, or backends, each with different credential caches. A `suspend(ID1)` operation is only as safe as promised if **every point still authorized to accept `ID1`** enforces that state within the defined timeframe.

```mermaid
sequenceDiagram
    participant O as Authorized operator
    participant R as Authoritative credential registry
    participant G1 as Gateway A
    participant G2 as Gateway B
    participant B as Business backend

    O->>R: suspend(ID1, expectedRevision=8, reason)
    R->>R: Atomic update SUSPENDED, revision=9 + durable audit
    R-->>O: revision=9, effective time, operationId
    R->>G1: Invalidate / epoch=9
    Note over G2: Cache may still hold ACTIVE rev8 if update lost
    G1->>G1: Reject requests signed with ID1
    G2->>R: Refresh authoritative policy
    R-->>G2: SUSPENDED rev9
    G2->>G2: Reject ID1
    B->>B: Enforce trusted admission/fencing policy
```

### Define "Suspension Effective" Explicitly

A security runbook must answer:

- **When did the control plane commit `SUSPENDED`**? Does the response returned to the operator represent authoritative state?
- **What is the propagation SLA** to gateways/backends/regions? Are ACKs required from all nodes?
- Can a node unable to reach the registry keep using a **cached `ACTIVE`** for some TTL? For sensitive operations, it may have to **fail closed** if the cache exceeds policy freshness.
- Is there a direct backend route bypassing the gateway? Such requests could evade the enforcement point.
- For in-flight requests already admitted prior to suspension, does policy allow completion, cancel, or fence them?
- If suspending **an entire principal**, are other credentials blocked by an account-level authority?

A management API returning `200 OK` "suspended" must never mislead operators into thinking **every region synchronized instantly** if it merely updated one database with asynchronous replication. Documentation must distinguish **committed state**, **propagation acknowledged**, **fully enforced**, and **unknown/partial**.

### Credential Caches Are Often Overlooked

Suppose nodes A and B both cache `ID1`:

```text
T0: A sees ACTIVE rev7; B sees ACTIVE rev7.
T1: Control plane updates SUSPENDED rev8.
T2: A receives invalidation, B loses connectivity.
T3: Request arrives at B with ID1 and valid HMAC.
```

If B admits the request based solely on snapshot `ACTIVE rev7`, suspension **is not yet in effect at B**. You need one of the mechanisms **proven under the threat model**: short cache TTL with bounded staleness, epoch validation, centralized admission, acknowledged push invalidation, commit-time policy gates, or a combination. No distributed network protocol can simultaneously guarantee **always available** and **instant global revocation/suspension** across arbitrary partitions.

### Policy Epochs, Fencing Tokens, and TOCTOU

An advanced pattern:

```text
registry:
    credential ID1 => SUSPENDED, revision=18

gateway:
    verifies MAC and ACTIVE revision=17 (stale)  <- insufficient!

backend:
    require trusted admission epoch >= authoritative policy epoch
    reject old epoch 17 if required by guarantee
```

If the backend cannot verify the epoch with sufficient trust and freshness, **do not label** the mechanism global immediate suspension. Some systems use **short-lived leases**, central authorization services, or transactions checking state alongside writing business records. For side effects in external systems, prevent accepting new tasks past cutoff via fencing, and use idempotency/reconciliation for tasks already started.

### What Should Local Memory Be Used For?

`ConcurrentHashMap` is useful in unit tests, temporary metadata caches, and simulating atomic updates **within one JVM**. It is **not an authoritative registry** across instances. After restarts, local caches may be empty or stale; never treat "lookup miss as new/active credential." When the registry or replay store lacks sufficient reliability, **issue no verified identity**.

## 11. Suspension Differs from Credential Revocation/Rotation Under Suspected Compromise

Systems typically encounter three cases:

| Situation | Appropriate Decision | Rationale |
| --- | --- | --- |
| Client wants to pause integration during maintenance, no signs of secret leak. | `SUSPEND`; may `RESUME` after verification/approval. | Secret remains trustworthy and lifecycle needs controlled reversibility. |
| Anomalous traffic, root cause unknown. | `SUSPEND` for containment, investigate immediately. | Block requests while assessing whether the secret leaked. |
| Secret found in public repository/CI log or used unauthorized. | **REVOKE credential and ROTATE secret**; never resume old secret. | Attacker can forge new HMACs, timestamps, and nonces while key stays active. |

**Suspension does not erase an attacker's knowledge of the shared secret.** If a secret leaked, flipping `SUSPENDED → ACTIVE` while keeping `K1` merely reopens the attacker's impersonation window. The proper action is issuing an **independent `K2`/`ID2`**, revoking `K1`/`ID1`, and investigating requests signed during the suspected exposure window.

### Do Not Half-Measure an "Account Freeze" with Suspension

If a principal holds multiple credentials, suspending `ID1` while leaving `ID2` active may be **right** for pausing one integration. Yet for a principal/account-level incident, an attacker could keep using `ID2`. When the goal is freezing the entire account, enforce an **account-level deny policy or bulk revocation/suspension** with consistent enforcement. Record the exact scope in audits and API responses.

### Suspension and Already-Queued Requests

A worker might process a job **authenticated by the gateway before suspension**. That differs from a new HTTP request arriving after suspension. Two distinct business policies exist:

1. **Admission-time policy:** only requests received and authenticated prior to suspension are enqueued; already-trusted internal jobs may complete afterward within business policy limits.
2. **Execution-time policy:** uncommitted jobs must recheck current credential/account policy before executing side effects; suspension may require stopping/canceling and fencing.

Explicitly decide which option applies. If choosing (2), use a **trusted job envelope** carrying verified principal/credential ID, immutable payload, admission revision, and audit metadata; never keep relying on the HTTP client's `X-Timestamp` as the sole indicator of job freshness. For hours-long jobs, workers should not re-validate HTTP HMAC freshness from hours earlier; separate the queue's trust boundary from ingress requests.

```mermaid
sequenceDiagram
    participant C as External client
    participant G as Authenticated ingress
    participant Q as Internal queue
    participant W as Worker
    participant P as Policy authority

    C->>G: Signed HTTP request (Key ID, timestamp, nonce, MAC)
    G->>P: Check ACTIVE state/revision
    P-->>G: ACTIVE, revision=12
    G->>G: Verify HMAC, freshness, atomic nonce
    G->>Q: Verified principal + immutable job + revision=12
    P->>P: SUSPEND credential, revision=13
    Q->>W: Previously accepted job
    alt Execution-time suspension policy
        W->>P: Is job still allowed at revision 13?
        P-->>W: Not allowed
        W->>W: Cancel / hold before side effect
    else Admission-time policy with approved continuation
        W->>W: Execute within trusted job/idempotency controls
    end
```

## 12. HTTP Gateways, Proxies, and Suspension Bypass Cases

The biggest security risk in gateway architectures is **multiple components each assuming they can decide a credential is `ACTIVE`** without synchronized state.

| Scenario | Risk | Defense |
| --- | --- | --- |
| Gateway A sees `SUSPENDED`, gateway B still holds `ACTIVE` snapshot. | Requests hitting B are still accepted. | Revocation/suspension propagation SLO, version checks, conservative fail-closed. |
| Backend has a direct Internet route bypassing the gateway. | Requests evade the enforcement point. | Network policy blocking direct access; service-to-service auth and backend enforcement where needed. |
| Gateway verifies HMAC then injects `X-Verified-Principal`. | Clients can spoof the header if not stripped. | Strip untrusted identity headers; pass metadata over authenticated channels, e.g., mTLS. |
| Proxy lowercases `X-Key-Id` **value**. | Wrong record lookup or canonical HMAC mismatch. | Header **names** case-insensitive, Key ID **values** case-sensitive. |
| Two `X-Key-Id` headers with different casing arrive together. | One layer picks first, another picks last. | Reject duplicate field lines at ingress before merging. |
| Gateway strips or alters timestamp/nonce. | HMAC mismatch or freshness/replay skipped downstream. | Preserve signed headers per contract; never "fix clocks" on stale requests. |
| HTTP/1.1 ↔ HTTP/2/`Host` ↔ `:authority` rewrite. | Inconsistent signed target/audience. | Build trusted logical target/audience and test across all hops. |
| Proxy decompresses or re-serializes JSON. | Body processed differs from signed body digest; parser differential/TOCTOU risk. | Capture one body snapshot and sign/verify exact bytes seen by handler. |
| CDN caches private responses before authentication. | Bypasses `SUSPENDED` status or leaks another principal's result. | Never shared-cache sensitive responses; consider `Cache-Control: no-store`. |
| Gateway returns "ACTIVE" from cache during central suspension. | Turns bounded staleness into authorization bypass. | Control TTL, epochs, and staleness behavior; never assume caches are authoritative. |
| Service B receives internal request with Key ID without verifying gateway identity. | Caller can spoof verified state. | Trust channel + audience binding, never rely on arbitrary HTTP headers. |

### Verify at Gateway or Backend?

**Gateway verifies before rewrite:** gateway preserves raw request semantics, checks Key ID state and HMAC; then forwards **verified principal + credential identity + trusted route + policy revision** over a protected channel. The backend must block direct access, enforce authorization, and recheck revision/current state if execution-time policy applies.

**Backend verifies behind gateway:** gateway must preserve signed headers/body/target per contract, pass individual field lines so duplicates are rejected, and avoid mutating signed values. The backend needs access to the authoritative registry or a cache with guaranteed suspension freshness; never rely on Internet-sent `X-Original-URI` or `X-Verified-Client`.

**Never try another secret when a credential is suspended.** If the same principal has another active credential `ID2`, the caller must explicitly sign a new request using `ID2`'s secret, and authorization/account policy decides whether `ID2` is allowed.

## 13. Database, Auditing, and Atomicity of Suspend/Resume Commands

Example **data schema** in a relational database:

```sql
-- Design illustration, not a production migration.
CREATE TABLE hmac_credentials (
    credential_id     text        PRIMARY KEY,
    key_id            text        NOT NULL UNIQUE,
    principal_id      text        NOT NULL,
    secret_reference  text        NOT NULL,
    lifecycle_state   text        NOT NULL
        CHECK (lifecycle_state IN ('ACTIVE', 'SUSPENDED', 'REVOKED')),
    suspension_reason text,
    policy_revision   bigint      NOT NULL DEFAULT 0,
    not_before        timestamptz NOT NULL,
    accept_until      timestamptz NOT NULL,
    allowed_audience  text        NOT NULL,
    updated_at        timestamptz NOT NULL,
    CHECK (not_before < accept_until)
);

CREATE TABLE credential_policy_events (
    event_id          text        PRIMARY KEY,
    credential_id     text        NOT NULL,
    previous_state    text        NOT NULL,
    new_state         text        NOT NULL,
    old_revision      bigint      NOT NULL,
    new_revision      bigint      NOT NULL,
    actor_id          text        NOT NULL,
    reason_code       text        NOT NULL,
    approval_ref      text,
    happened_at       timestamptz NOT NULL
);
```

In a real database, configure **case-sensitive/binary lookups** for `key_id` if Key IDs are case-sensitive, proper unique constraints, and separate access permissions for registry vs. secret manager. Never store raw plaintext shared secrets in audit tables.

### Compare-and-Swap Status Updates

After the caller passes **control-plane authorization** and reason/approval validation:

```sql
BEGIN;

UPDATE hmac_credentials
SET lifecycle_state = 'SUSPENDED',
    suspension_reason = :validated_reason,
    policy_revision = policy_revision + 1,
    updated_at = now()
WHERE credential_id = :immutable_credential_id
  AND lifecycle_state = 'ACTIVE'
  AND policy_revision = :expected_revision
RETURNING credential_id, policy_revision;

-- Application MUST verify exactly one row was UPDATED.
-- If zero rows: handle conflict / already suspended /
-- revoked / not found; never silently treat as success.
-- Write audit event and transactional outbox event in the SAME transaction.
-- If inserting audit/outbox fails, roll back everything.

COMMIT;
```

The `UPDATE` above **does not automatically write audit/outbox**; the commented steps must be implemented inside the same transaction. Updating state first and writing logs/outboxes in another service later can leave a committed state change with missing evidence and lost invalidations. Use a transactional outbox or equivalent mechanism so **state changes** and **durable propagation events** commit together.

### Resuming Must Be Stricter Than a Reverse UPDATE

```text
resumeCredential(C, expectedRev, actor, approval):
    check current state == SUSPENDED
    check reason NOT IN security-compromise blocked reasons
    check actor has permission for C and principal
    check approval evidence + remediation completion
    check credential still within time validity, scope unchanged
    CAS transition SUSPENDED -> ACTIVE, revision+1
    audit + publish invalidation
```

Resuming **never erases suspension history** from audits, never extends expiry, and never adds permissions. If the reason is `SUSPECTED_COMPROMISE`, this example **forbids resuming**, even for operators with general permissions; incident response and rotation/revocation are required.

### Idempotency of Control-Plane Commands

Admin clients may retry `suspend` after a lost response. Retries must not trigger duplicate transitions or silently overwrite reasons. Use a **control-plane request ID**, expected revision, and stored operation results to return consistent status instead of blindly returning "success" if the record was suspended by a different actor. Avoid reusing data-plane **HMAC request nonces** as idempotency keys for admin commands.

### What to Audit?

| Attribute | Should Log | Should Not Log |
| --- | --- | --- |
| Actor and authorization | Internal actor ID, role/approval context, operation ID. | Passwords, access tokens, raw session secrets. |
| Credential | Immutable internal ID, policy revision, masked scope if needed. | Raw shared secrets, private provisioning material. |
| State transition | `ACTIVE→SUSPENDED`, reason, effective time, from/to revision. | Changes lacking actor/reason when policy requires audit. |
| Propagation | Event ID, region/node ACKs, lag, and timeouts. | Full HMAC signatures or customer payloads. |
| Incident | Case/ticket reference, remediation evidence, revoke/rotate decision. | Sensitive PII or secrets inside tickets/logs. |

Operations teams need a way to confirm **`SUSPENDED` is enforced** at edge/backend, not merely seeing the database row change. Whenever enforcement cannot be confirmed in a region, report **partial/unknown** rather than making unverified claims of "completely locked."

## 14. HTTP Responses and Client Guidance

In the data plane, error responses should be **consistent and avoid credential enumeration**. Example public authentication failure response:

```http
HTTP/1.1 401 Unauthorized
Content-Type: application/problem+json
Cache-Control: no-store
WWW-Authenticate: HMAC-Suspension realm="api.example.test"

{"type":"about:blank","title":"Authentication failed","status":401}
```

**This is an illustrative response for a product-defined scheme**; `HMAC-Suspension` is not a default standard scheme, and `WWW-Authenticate` must match the actual deployed scheme/challenge. Never emit arbitrary challenges without a corresponding contract or clear internal distinction. Internally, telemetry/audit should still separate exact causes like:

```text
UNKNOWN_KEY
CREDENTIAL_SUSPENDED
CREDENTIAL_REVOKED
CREDENTIAL_EXPIRED
BAD_MAC
STALE_TIMESTAMP
REPLAY_NONCE
OUT_OF_SCOPE
CREDENTIAL_POLICY_STALE
STORE_UNAVAILABLE
```

Externally, however, avoid disclosing `SUSPENDED_CREDENTIAL` if doing so reveals Key ID existence; specific operational diagnostics belong in **authenticated and authorized dashboards/control planes**. HTTP statuses depend on the API contract, typically:

- **400 Bad Request**: malformed HTTP framing or signed headers rejected by ingress.
- **401 Unauthorized**: missing/invalid authentication proof, unacceptable credential, failed freshness/replay per policy.
- **403 Forbidden**: authentication succeeded yet **lacks authorization**, or account/entitlement policy forbids it, depending on API semantics.
- **429 Too Many Requests**: rate limiting, never automatically implying `SUSPENDED`.
- **503 Service Unavailable** or appropriate 5xx class: system cannot decide because registry/nonce store is unavailable, **fail closed**.

### What Should a Client Do When a Credential Is Suspended?

- **Do not** ramp up retry rates or rapidly cycle timestamps/nonces trying to "wake up" the credential: clients cannot alter server-side state.
- Do not downgrade signature algorithms, switch to unsigned routes, or fall back to default secrets.
- Notify operators over an authenticated channel, checking status and remediation instructions in the control plane.
- Once resumed, construct a **new HTTP attempt** with a fresh UTC timestamp/nonce/MAC; for the same logical payment, preserve the idempotency key.
- If the credential was revoked due to suspected compromise, replace it with a **new Key ID and new secret** via provisioning rather than trying to resume `K1`.

### Never Send Secrets or Security State in URL Queries

Avoid endpoints like `GET /resume?keyId=...&secret=...` or letting clients prove authority to resume merely by knowing the Key ID. Key IDs are public identifiers; admin channels require **authentication, authorization, environment-appropriate CSRF/same-origin controls, auditing, and approval policies**. State-changing suspend/resume operations must never use a `GET` susceptible to prefetching.

## 15. Monitoring and Alerting for Credential Suspension

| Metric / Signal | Interpretation | Action |
| --- | --- | --- |
| `credential_state_transitions_total` | Counts of `ACTIVE→SUSPENDED`, `SUSPENDED→ACTIVE`, `→REVOKED` by reason. | Audit operators/automation and spot anomalies. |
| `credential_policy_revision_conflicts_total` | CAS updates hitting stale expected revisions. | Check concurrent admins and stale dashboard state. |
| `hmac_suspended_credential_attempts_total` | Requests using a suspended Key ID. | Distinguish un-notified clients, retry storms, and abuse; never leak secrets. |
| `credential_policy_propagation_lag_seconds` | Time from authoritative update to enforcement points. | Alert when exceeding SLO; shed traffic in unsynced regions if policy demands. |
| `hmac_active_credential_verifications_total` | Verified requests by credential state/version. | Detect requests still accepted past cutoff. |
| `hmac_policy_changed_during_verify_total` | Credential revision changed between verifier reads. | Monitor races and assess stronger fencing needs. |
| `credential_registry_error_total` | Errors reading authoritative state/cache freshness. | Fail closed and trigger incident response. |
| `hmac_nonce_claim_error_total` | Replay store unavailable/uncertain. | Block business side effects from proceeding. |
| `credential_resume_after_approval_total` | Verified/approved resumes. | Audit resume reason, timing, and approver. |
| `unexpected_request_after_suspend_total` | Requests accepted or effects occurring past effective cutoff guarantee. | High-severity security alert; inspect bypasses/caches/fencing. |

Tag metrics by **anonymized internal credential ID**, principal scope, and region with bounded cardinality; avoid raw secrets, unbounded full Key IDs, full signatures, or bodies as metric labels. Never log expected HMAC values, private headers, session tokens, or sensitive payment data.

### Dashboards Needed During an Incident

A useful dashboard displays **authoritative status** and revision, suspension time, reason code, actor/approval, per-region propagation status, ongoing requests hitting the blocked credential, and business effects admitted after cutoff. Avoid showing "`ACTIVE`" from a stale cache without timestamp/version context.

## 16. Common Anti-Patterns

| Anti-pattern | Why It Is Dangerous | Right Approach |
| --- | --- | --- |
| `if (macValid) accept` without checking lifecycle. | `SUSPENDED` credentials still work. | Require `ACTIVE`/validity/scope from server-side policy before issuing identity. |
| Reading state from `X-Credential-State: ACTIVE`. | Caller asserts its own state. | Authoritative registry only; client headers cannot override. |
| Suspending in DB while nodes cache `ACTIVE` indefinitely. | Requests still pass in stale regions. | Bounded policy freshness, invalidation, epochs, fail-closed when needed. |
| `resume` requires only Key ID. | Key ID is public; anyone could restore the credential. | Authenticated/authorized control plane, CAS, approval/audit. |
| Auto-resuming `K1` suspected of compromise after 15 minutes. | Attacker holding `K1` can sign again once timer ends. | Revoke/rotate; never auto-resume compromises. |
| Suspending one API key expecting to block a multi-key principal. | Attacker/client routes around via `ID2`. | Choose explicit credential-level vs. principal-level policy. |
| Post-resume, replaying the exact old signed HTTP attempt. | Risk of nonce reuse, stale timestamp, or duplicate effects. | New attempt with fresh nonce/time/MAC; stable business idempotency key. |
| Flushing the nonce cache on suspend/resume. | Reopens replay window for already-accepted requests. | Keep nonce TTL sufficiently long in a shared atomic store. |
| HMAC omits Key ID. | Key confusion when swapping IDs or falling back. | Bind Key ID into the canonical request. |
| Trying all secrets if Key ID is suspended. | Bypasses state, breaks scope/audit. | Exact lookup of one credential, fail closed. |
| Calling business handler before auth/nonce/policy checks. | Side effects happen even for blocked requests. | Enforce at admission + authorization + idempotency before commit. |
| Doing only pre-check and post-check and calling it "global atomic." | Suspension can occur between post-check and side effect. | Actual transaction/fencing/admission guarantees. |
| Forgetting key rotation when resuming is unsafe. | Leaked secret remains usable. | Issue new Key ID/secret, revoke `K1`. |

## 17. Credential Suspension Test Matrix

To prove a system blocks suspended credentials, you need **golden fixtures with valid MACs**, rather than just sending bad MACs and seeing rejections. A request from a `SUSPENDED` credential can be validly signed by the legitimate signer with the right secret; tests must confirm the server **rejects due to lifecycle state** even when HMAC math succeeds.

Sample fixture:

```text
principal           = merchant-a
keyId               = kid_<canonical test Key ID>
secretBytes         = <test secret, NEVER use production secret>
immutableCredential = cred-42
policyRevision      = 10
lifecycle           = ACTIVE / SUSPENDED / REVOKED
notBefore           = 2026-01-01T00:00:00Z
acceptUntil         = 2027-01-01T00:00:00Z
trustedAudience     = https://api.example.test
method              = POST
target              = /v1/payments?dryRun=false
bodyBytes           = exact UTF-8 test payload bytes
timestamp           = exact canonical UTC string
nonce               = 24 bytes Base64URL no padding
signature           = HmacSHA256(testSecret, canonicalBytes)
serverNow           = fixed Clock.instant()
nonceStore          = fresh / used / error
expectedVerdict     = per-case
```

`<...>` are placeholders in the fixture description, not literal signed values. Tests must compute **actual canonical body digests and MACs**; store expected byte vectors for both client signer and server verifier to catch encoding discrepancies.

| Test Case | Expected |
| --- | --- |
| `ACTIVE`, unexpired, valid HMAC, fresh nonce. | Authentication passes, proceeds to authorization. |
| `ACTIVE` yet bad HMAC. | Reject `BAD_MAC`, do not claim nonce. |
| `ACTIVE` yet timestamp over 300 seconds old. | Reject freshness, do not claim nonce. |
| `ACTIVE`, timestamp 31 seconds in the future. | Reject future skew. |
| `ACTIVE`, replay exact request with same nonce. | Replay cache rejects despite valid MAC. |
| **`SUSPENDED`**, valid HMAC, fresh timestamp, fresh nonce. | **Reject by state**, no verified principal, handler not called. |
| `SUSPENDED`, caller retries repeatedly with new timestamp/nonce/MAC. | Still rejected; never treat new requests as resume. |
| `SUSPENDED`, client sends `X-Credential-State: ACTIVE`. | Self-declared header does not override; reject/ignore per contract. |
| Only `ID1` `SUSPENDED`, `ID2` of same principal still `ACTIVE`. | `ID1` blocked; `ID2` may authenticate per separate policy. |
| Principal/account-level suspension enabled. | Both `ID1` and `ID2` blocked if policy scope requires. |
| `SUSPENDED` due to `ADMIN_HOLD`, resumed with exact revision post-approval. | `ACTIVE` again; **new attempt** may verify if unexpired/authorized. |
| Resumed yet credential already expired. | Demo control plane **rejects resume**; even if enum flips, verifier **still rejects** when `now >= expiresAt`. |
| Request signed while `SUSPENDED`, nonce unclaimed, re-sent right **after resume**. | Under simple V1, **may be accepted** if still fresh; use a new signed credential epoch to invalidate all pre-resume requests. |
| Resume with stale expected revision. | CAS conflict, newer policy not overwritten. |
| Operator sends suspend for already-`SUSPENDED` credential. | Per control-plane contract: clear conflict/idempotent response, never silently overwrite reason. |
| Resume on an already-`ACTIVE` credential. | Reject transition per lesson profile. |
| Resume on a `REVOKED` credential. | Reject; `REVOKED` terminal. |
| `SUSPENDED` due to `SUSPECTED_COMPROMISE`, operator tries to resume. | Reject; force revoke/rotate per profile. |
| `REVOKED` yet MAC still mathematically valid. | Reject credential state. |
| Validly formatted Key ID that does not exist. | Exact lookup miss, never try another credential's secret. |
| `ID1` `SUSPENDED`, verifier tries `K2` when `K1` fails. | Test catches bad fallback; **never try other secrets**. |
| Swap Key ID in signed header keeping old MAC. | Reject key confusion/MAC mismatch or inactive state. |
| HTTP request has two `X-Key-Id` with different casing. | Reject duplicate at ingress before credential lookup. |
| Duplicate signed timestamp/nonce field lines. | Reject duplicate, never pick first/last value. |
| Gateway rewrites raw target or JSON body. | MAC mismatch or contract reject; never bypass suspension. |
| Spoofed `X-Verified-Principal` from Internet caller. | Never grant identity; strip at ingress. |
| Admin suspends `ID1` right after HMAC pre-check yet before nonce claim. | Revision recheck rejects if fresh state read; handler not called. |
| Admin suspends `ID1` **after nonce claim, before final recheck**. | Reject `POLICY_CHANGED`; claimed nonce stays until TTL. |
| Admin suspends **after final recheck, before DB commit**. | Test admission/fencing/transaction guarantees; single double-check is **insufficient**. |
| Rapid admin suspend + resume between two reads. | Revision incremented twice; request holding stale revision rejected under profile recheck. |
| Two admins suspend/resume from same snapshot revision=12. | Only valid conditional update wins; stale operation conflicts. |
| Suspend state committed yet invalidation event misses region B. | Test catches B using stale `ACTIVE`; enforce per propagation SLO / fail-closed policy. |
| Registry times out reading current state. | Fail closed, never use default credentials or expired caches. |
| Nonce store unavailable while credential `ACTIVE`. | Reject/fail closed, no business execution. |
| Credential cache returns stale `ACTIVE` after `SUSPENDED`. | Test catches violation of guarantee; requires epoch/TTL/invalidation. |
| Suspended request served stale private CDN response pre-auth. | Security test catches bypass and disables improper caching. |
| Backend receives request bypassing gateway. | Block via network policy or enforce auth directly with proper trust boundary. |
| Request enqueued prior to suspend, worker runs afterward. | Outcome matches published **admission-time or execution-time policy**, with audit/fencing. |
| Request arrives post-suspension with pre-suspension client timestamp. | Still rejected; never use client timestamp to "resurrect" credential. |
| Post-resume, client replays request with already-used nonce `N1`. | Since `N1` claimed, replay rejects even when `ACTIVE`. |
| Post-resume, client signs new attempt with nonce `N2` and same payment key `I1`. | Auth may pass; **idempotency store** prevents double payment. |
| `K1` suspended and rotated to `ID2`/`K2` on same principal. | `K1` blocked; `K2` governed by its own policy; business identity/authorization intact. |
| Client swaps secret yet keeps sending Key ID `K1`. | HMAC mismatch, no fallback. |
| Business authorization denies `merchant-a` paying account B. | HMAC/credential may be `ACTIVE`, yet **authorization rejects**. |
| Rate limiting 429 on `ACTIVE` credential. | Does not mutate lifecycle state to `SUSPENDED` absent policy. |
| Unauthorized actor sends control-plane suspend command. | Reject and audit, state unchanged. |
| Resume command uses Key ID without admin auth/approval. | Reject; Key ID is a public hint. |
| Audit event / transactional outbox write fails. | Roll back or recover consistently per contract; never lose evidence. |
| Secret confirmed leaked while credential `SUSPENDED`. | Revoke/rotate; never auto-resume on timer. |

### How to Organize the Test Suite

Combine **unit tests** for state machine + revisions, **golden HMAC fixtures** for canonical bytes, **integration tests** on HTTP adapters/gateways, **load/concurrency tests** for nonce claiming, and **failure-injection tests** for registry outages, dropped propagation messages, or region partitions.

Never consider `assert verify(request).isEmpty()` sufficient: prove **why** it was rejected. A proper suspension test sets the credential to `SUSPENDED` while computing the MAC **with the exact secret**, inside the time window, with a fresh nonce, and everything else valid. Only then is the lifecycle gate truly isolated.

### Testing Time Validity Boundaries

Given credential:

```text
notBefore = 2026-11-28T09:00:00Z
expiresAt = 2026-11-28T11:00:00Z
```

The server accepts when `now >= notBefore` and `now < expiresAt`. `11:00:00Z` is the **exclusive boundary** of credential validity, distinct from the **inclusive** `now-300s <= signedTimestamp <= now+30s` boundary of request freshness. Test both policies separately; never substitute the signed timestamp for server verification time when checking lifecycle.

## 18. Practical Exercises

### Exercise A — Valid MAC Yet Suspended Credential

You receive a request:

```text
credential key ID  = ID1
secret             = K1 (client knows K1)
HMAC               = valid
signed timestamp   = serverNow - 2 seconds
nonce              = new
registry state     = SUSPENDED
```

Identify **which steps pass**, which step rejects, and why the handler is never invoked. Try changing `X-Timestamp` or using a fresh nonce and re-signing the MAC; explain why that cannot turn `SUSPENDED` into `ACTIVE`.

### Exercise B — Admin Pause vs. Suspected Compromise

Case 1: a partner proactively pauses an integration for maintenance; after 1 hour, maintenance finishes and they want to re-enable. Case 2: `K1` appeared in a public repository and was deleted after 1 hour. Design a **resume policy** for each case. Why does deleting a secret from a repository fail to prove an attacker never copied `K1`?

### Exercise C — Two Control-Plane Admins

Two admins concurrently read record `ACTIVE rev=8`. Admin A suspends, admin B resumes from the stale snapshot. Write the SQL `UPDATE ... WHERE revision = :expected` and trace the outcome. If B tries to resume at revision 8 after A wrote rev 9, what is the proper behavior?

### Exercise D — Suspend One Key ID or the Entire Principal?

A merchant owns `ID1`, `ID2`, and `ID3`. Operations suspends **`ID1`** because a client job using `ID1` is misbehaving, while other jobs use `ID2`/`ID3`. When is blocking `ID1` enough? When must you escalate to an **account-level deny**? Describe how to audit the decision scope.

### Exercise E — Proxies and Stale Policy Caches

Gateway A observes `SUSPENDED rev13`, while gateway B still holds `ACTIVE rev12`. An attacker has a valid HMAC request. Design a test sending requests to both A and B and a mechanism preventing B from accepting post-suspension requests. Explain the limits of eventual consistency and sticky sessions.

### Exercise F — Interleaved Suspension Mid-Verification

In `CredentialSuspensionDemo`, add a test where `NonceStore.claim` transitions state `ACTIVE→SUSPENDED` immediately after claiming. Why does the `revision` recheck return `POLICY_CHANGED`? If suspension happens **right after** the recheck, what extra mechanism is needed to guard the business commit boundary?

### Exercise G — Retrying a Payment After Resume

A client sent payment `I1` while the credential was `ACTIVE` yet never received a response. The credential was suspended and later resumed. How must the client retry? Contrast the roles of nonce, signed timestamp, HMAC signature, and **`Idempotency-Key` `I1`**. Ensure no double charge occurs if the first payment committed.

### Exercise H — Queues and Jobs Admitted Before Suspension

A webhook was verified by the gateway at 09:58, the credential was suspended at 10:00, and the worker processes the webhook at 10:10. Propose **two distinct valid policies** for already-admitted jobs, detailing authentication boundaries, trusted internal queues, policy epochs, authorization, and business idempotency in each approach.

### Exercise I — Risk of Client Self-Resume

Design an admin API to resume a credential. What must the actor prove? Why are knowing the Key ID, possessing the HMAC shared secret, or sending `X-Credential-State: ACTIVE` **insufficient**? Which events must enter the audit trail?

## 19. Credential Suspension Implementation Checklist

### State, Policy, and Control Plane

- [ ] Explicit lifecycle states: `ACTIVE`, `SUSPENDED`, `REVOKED`; separate `notBefore`/`expiresAt` from persisted registry state.
- [ ] **`SUSPENDED` blocks authentication even with valid HMAC MAC**, fresh timestamp, and unused nonce.
- [ ] `REVOKED` is terminal per contract; never automatically flipped back to `ACTIVE`.
- [ ] Explicitly define **credential-level** vs. **principal/account-level** scope, never confusing suspending one Key ID with locking an entire account.
- [ ] `suspend` and `resume` are callable only via an **authenticated, authorized, audited control plane**, never via self-declared headers.
- [ ] Resuming checks reason/remediation/approval and **that the secret remains trusted**; suspected compromise forces revoke/rotate rather than resume.
- [ ] Never auto-resume on a generic timer without verifying safety conditions.
- [ ] Define explicitly whether signed requests **that haven't claimed a nonce pre-resume** are accepted post-resume; if strict invalidation is required, add a **signed credential epoch** in a new signature profile.
- [ ] Every transition increments `policyRevision`; control-plane writes use **CAS/expected revision** to prevent stale overwrites.
- [ ] State transitions, audit events, and propagation outboxes carry appropriate **atomic/durable guarantees**; never drop evidence.
- [ ] Resuming never silently extends expiry, widens routes/audiences, switches principals, or grants new business permissions.

### HMAC Verifier and HTTP Boundary

- [ ] Key ID is looked up **exactly** in the credential registry with explicit format/case sensitivity; no prefix matching, scanning all secrets, or falling back to other keys.
- [ ] Key ID, signature version, timestamp, nonce, method, target, signed headers, and body digest are bound into the canonical request per profile/version.
- [ ] Use the exact record's shared secret, compute `HmacSHA256` with right byte representation, and compare the **32-byte** MAC via `MessageDigest.isEqual`.
- [ ] Verify credential is `ACTIVE`, matches audience, route/version, and `notBefore <= serverNow < expiresAt`; **server clock** governs state.
- [ ] Never use client-signed `X-Timestamp` as proof the credential "was `ACTIVE` prior to suspension."
- [ ] Enforce two-sided request freshness and CSPRNG nonces; never skip anti-replay just because a credential was recently resumed.
- [ ] Claim nonce only after policy, MAC, and timestamp pass; nonce store uses **atomic insert-if-absent with TTL**.
- [ ] Never delete claimed nonces on suspend/resume or when recheck detects policy change.
- [ ] HTTP adapter blocks missing/duplicate signed headers, request smuggling/ambiguous framing, oversized bodies, and out-of-contract raw URI/proxy normalization.
- [ ] Verifier and handler operate on **the exact same body snapshot and signed target**, avoiding parser differentials/TOCTOU.
- [ ] Never issue a verified identity or invoke business handlers when the credential is `SUSPENDED`, `REVOKED`, expired, or policy is untrusted.
- [ ] Separate **authentication** from **authorization by principal/resource**, rate limiting, and business validation.

### Distributed Systems, Caching, and Operations

- [ ] Authoritative registry provides policy revision/epoch and invalidation/refresh mechanisms across all gateways/backends/regions authorized to admit requests.
- [ ] Publish **effective-time semantics and propagation SLOs**; never claim instant global suspension without backing guarantees.
- [ ] Enforce fail-closed behavior when credential state is too stale, registry is unavailable, or nonce store claim outcome is uncertain.
- [ ] Recheck revision before handler when appropriate, without mistaking a recheck for an absolute guarantee; stricter guarantees need **transaction/fencing/admission boundaries**.
- [ ] Block direct backend bypass of gateways and authenticate internal metadata (verified principal, credential ID, policy revision).
- [ ] Test HTTP/1.1, HTTP/2/HTTP/3, CDN/gateway/proxy rewrites, case-insensitive HTTP header names, and case-sensitive header values.
- [ ] Explicitly design **admission-time** or **execution-time** suspension for async jobs authenticated prior to cutoff.
- [ ] Replay caches must not rely on local `ConcurrentHashMap` in multi-node setups; enforce sufficient TTL without premature eviction.
- [ ] Business idempotency scope stays stable across **verified principal + action + key** when clients retry post-resume or rotate Key IDs.
- [ ] For suspected compromise incidents, halt the credential rapidly, audit processed requests, issue an independent new secret, and never re-enable the old secret.
- [ ] Logs/metrics/audits omit raw secrets, expected MACs, full signatures, and sensitive payloads; restrict visibility into Key ID → principal mappings.
- [ ] Monitor transition/revision conflicts, suspended attempts, propagation lag, policy-changed races, cross-region acceptance, and unexpected business side effects.
- [ ] Specifically test **`SUSPENDED` + valid HMAC**, **approved resume**, **resume blocked due to compromise**, **terminal `REVOKED`**, expiry boundaries, concurrent admins, stale caches, and storage outages.

## 20. Knowledge Summary

**Credential suspension** is a **temporary policy gate** in the HMAC credential lifecycle. It blocks using a Key ID/secret at server verification time, **does not erase the secret**, and does not substitute for revocation/rotation when a secret is compromised.

A request authenticates only when **the credential is `ACTIVE` and valid under server-side policy**, the MAC matches the canonical request, the timestamp is fresh, and the nonce is unused. Suspension cannot be bypassed by changing timestamps, nonces, signature versions, or sending a self-asserted `X-Credential-State: ACTIVE`.

**Resuming** is suitable only for remediable pauses where the secret remains trusted; **`REVOKED`** must be treated as terminal. The control plane needs authorization, expected policy revisions, approvals/auditing, and reliable propagation. In distributed systems, caches and in-flight requests require **fencing or transactional guarantees** matching the "stop processing past cutoff" promise.

**Key takeaway:** **A valid HMAC cannot override `SUSPENDED` state.** The credential lifecycle determines **which secrets are currently permitted**; HMAC verifies **signed request authenticity**; timestamp/nonce prevent replay, while **authorization and idempotency** govern whether a business operation may execute and avoid duplication. Test all layers thoroughly, especially under key rotation, gateways/proxies, multi-region setups, and post-incident resumes.
