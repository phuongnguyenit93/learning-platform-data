# Exposed Secret

## 1. Context: The Shared Secret Is HMAC's Root of Trust

In **HMAC HTTP request authentication**, the client and server share a **shared secret**. The client produces a signature by applying HMAC (such as HMAC-SHA256) to a **canonical request**; the server retrieves the secret matching the client/key ID, reconstructs the same canonical request, and verifies the signature. The signing contract typically covers the HTTP method, URI/query, selected headers, and the body or body hash.

In the **Threat Model** chapter, this lesson examines what happens when the **secret is exposed** to an unauthorized party. This is more severe than an attacker merely eavesdropping on one signed request: anyone holding the secret can **forge valid signatures for new requests**, choosing fresh timestamps and nonces themselves.

After this lesson, you should be able to:

- Describe the conditions leading to secret exposure, trust boundaries, and *blast radius*.
- Distinguish **secret**, **key ID**, **client ID**, **signature**, and canonical request contents.
- Explain accurately the roles and limits of TLS, HMAC, timestamps, nonces, and idempotency once a secret is exposed.
- Design **emergency revocation** differently from **routine key rotation**.
- Verify rejection of revoked keys across proxies/gateways and multiple instances; separate **authentication** from **authorization**.
- Plan detection, response, testing, and post-incident recovery.

Running example: partner `merchant-42` is provisioned a secret to call `POST /v1/transfers`. The server authenticates using headers `X-Client-Id`, `X-Key-Id`, `X-Timestamp`, `X-Nonce`, and `X-Signature`. Values are illustrative only, not real credentials.

## 2. Assets to Protect and Attacker Capabilities

### What Is the Secret, and What Is Not?

| Component | Meaning | Can It Be Public? |
| --- | --- | --- |
| **Shared secret** | Key bytes fed into HMAC; whoever holds the key can generate matching signatures | **No**. Only the client and authorized server verification components |
| **Client ID** | Identifier of the client/partner in the system | Generally non-secret; does not prove identity |
| **Key ID / `kid`** | Identifier of a key version for server lookup | Generally non-secret; does not contain the secret itself |
| **HMAC signature** | Output of signing a specific canonical request | Not a secret; yet a request + signature copy can enable replay if other controls are weak |
| **Timestamp / nonce** | Anti-reuse metadata for old requests, which must be included in signed data | Not a secret; server must verify freshness and single use |
| **Canonical request** | Standardized representation of method, URI, headers, and body per contract | Does not replace TLS for protecting HTTP content confidentiality |

Example signature computation rule:

```text
canonical =
    METHOD + "\n"
  + RAW_PATH + "\n"
  + CANONICAL_QUERY + "\n"
  + SELECTED_SIGNED_HEADERS + "\n"
  + SHA256_HEX(BODY_BYTES)

signature = BASE64URL(HMAC_SHA256(shared_secret, UTF8(canonical)))
```

This is a **contract schema**, not a universal standard across all APIs. Both sides must agree precisely on URI/query/header normalization, body hashing, encoding, and line delimiters. `X-Client-Id`, `X-Key-Id`, `X-Timestamp`, and `X-Nonce` also belong in `SELECTED_SIGNED_HEADERS` in this example contract.

**Threat assumption:** the attacker has obtained the **exact secret currently accepted by the server**, knows or infers the canonicalization contract, and can send HTTP requests to the API. They do not necessarily have server shell access, a break in the HMAC algorithm, or database access.

### Where Leaks Happen

Secrets can leak on both the **client side** and the **server side**:

- Committing secrets to Git, config files, `.env`, mobile apps, container images, or build artifacts; copying into public or overly permissive internal repositories.
- Printing secrets into logs, traces, error messages, CI/CD commands, shell history, debug screens, or customer support tools.
- Unauthorized access to secret managers, KMS/HSM policies, backups, CI runners, service accounts, or workload environment variables.
- Compromised client/partner hosts, process memory dumps, crash dumps, or overly broad operational access.
- Sharing **one secret** across multiple partners, tenants, production/staging environments, or purposes; a single leak widens the blast radius.

**Finding a secret-like string in logs does not by itself prove the key was exploited.** Yet if there is evidence a real secret left the trust zone, you must treat it as **potentially in use**; do not wait for forged requests to be caught by signature checks, because their signatures will validate.

## 3. Attack Chain When a Secret Is Exposed

```mermaid
flowchart TD
    A["Secret version K1 is exposed"] --> B["Attacker crafts a new HTTP request"]
    B --> C["Picks a valid timestamp and unused nonce"]
    C --> D["Computes HMAC-SHA256 with K1"]
    D --> E["API/gateway receives request"]
    E --> F{"Is K1 still allowed for verification?"}
    F -- "Yes" --> G["Signature validates; timestamp/nonce checks can also pass"]
    F -- "No: revoked" --> R["Reject authentication"]
    G --> H["Check authorization, limits, and business rules"]
    H --> I["Allow or deny action per policy"]
```

Suppose the legitimate client sends:

```http
POST /v1/transfers HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Client-Id: merchant-42
X-Key-Id: k-2026-11
X-Timestamp: <unix-epoch-seconds>
X-Nonce: <unique-random-value>
X-Signature: <base64url-hmac>

{"transferId":"tr-100","amount":250000,"currency":"VND"}
```

If an attacker holds the secret for `merchant-42/k-2026-11`, they can build a **different request** (e.g., changing the recipient or amount within API limits), pick a timestamp inside the valid window, generate a fresh nonce, and **re-sign everything**—method, URI, selected headers, and body. On a server that has not revoked the key, HMAC verification succeeds.

This is the critical difference from a **replay attack**:

- **Standard replay:** the attacker preserves an existing request/signature untouched. Timestamps bound the usage window; one-time nonces block resending.
- **Exposed secret:** the attacker generates **brand-new** requests/signatures, each with a new timestamp and nonce. Freshness, nonce, and HMAC checks can all pass.
- **Action scope:** after authentication, the server must still resolve the true principal and check permissions on the resource/action. If that principal holds overly broad privileges, damage can still be severe.

**HMAC is a symmetric-key mechanism:** both the legitimate signer and the verifying server holding the secret can compute HMACs. When a valid HMAC record appears, the signature alone **cannot prove which key holder generated it**. Therefore, never treat HMAC as *non-repudiation* evidence.

## 4. Which Defenses Still Hold and Which Are No Longer Enough

| Mechanism | When Secret Is Uncompromised | When Secret Is Exposed |
| --- | --- | --- |
| **HMAC-SHA256** | Detects tampering in signed fields; proves sender holds the secret | Attacker also holds the secret and can forge valid signatures. Switching HMAC algorithms while keeping the leaked secret **fixes nothing** |
| **HTTPS/TLS** | Protects confidentiality and integrity in transit between TLS endpoints | Continues protecting transit, yet cannot retrieve a secret leaked via Git/logs/compromised host or at TLS termination |
| **Signed timestamp** | Bounds the usage window of old signatures | Secret holder signs fresh timestamps, so a time window alone does not block them |
| **One-time nonce** | Blocks reusing the exact signed request if recorded atomically | Secret holder generates fresh nonces. Nonces remain needed against ordinary replay, yet **do not stop forgery with a leaked secret** |
| **Key ID** | Selects the right key version, supports rotation | Key ID is non-secret; attacker holding secret and key ID can still sign |
| **Key revocation** | Disables an issued credential | **Direct control to cut off valid signing ability** using the leaked secret, provided every verifier enforces it promptly |
| **Authorization, limits, approvals, antifraud** | Constrains actions post-authentication | Still caps damage from a compromised credential if policy avoids over-provisioning |
| **Idempotency / unique transaction ID** | Prevents processing the same operation twice | Reduces duplicate errors or transactions; **does not stop** someone with the secret from creating new transactions with different IDs |

A common mistake is shrinking the timestamp window from 5 minutes to 30 seconds, or scaling up the Redis nonce store, and declaring the incident resolved. Those measures **do not eliminate the ability to forge signatures** while the secret remains accepted. You must revoke the leaked key and inspect affected business permissions.

## 5. Assessing the Blast Radius

Once a secret is known to be exposed, first determine **what that secret unlocks**.

| Verification Question | Why It Matters |
| --- | --- |
| Is the secret **unique per client/tenant**? | If shared, credentials for multiple partners may need revocation; distinguishing the culprit from HMAC alone becomes difficult |
| Is the secret **isolated per environment**? | A staging key reused in production lets a lower-environment leak impact production |
| Is the secret **scoped per API/purpose/permission**? | A key valid for both status reads and money transfers has a larger blast radius than a read-only key |
| Which Key ID, version, activation/expiry window? | Identifies the exact credential to lock, copies in circulation, and the potential abuse window |
| Does the verifier sit at the gateway, service, or both? Is there **key caching**? | Revoking in the secret manager is insufficient if instances retain a cache allowing the old key |
| Are there webhooks, retry queues, long-running jobs, or offline clients? | They may keep sending requests with the old credential post-revocation; a cutover plan is needed |
| Which principals, scopes, and sensitive business operations bind to the key? | Identifies resources/transactions requiring audit, suspension, or re-approval |

Good design uses **distinct secrets per client, environment, and risk-differentiated purpose**, restricts privileges of the principal bound to the key, and ensures keys can be disabled independently. If it is unclear which copies leaked, expand investigation/rotation scope proportionally to evidence; never assume one named key ID is the entire problem.

### Trust Boundary Between Key and Principal

The server **must never** trust `X-Client-Id` merely because the request carries that header. An attacker can fill in any client ID. The verifier must:

1. Look up the credential by the pair `(clientId, keyId)` in a trusted store; **never** look up a secret by global key ID and allow arbitrary client claims.
2. Verify the credential was actually issued for this principal/client, this environment, and this purpose, is within its validity window, and is not revoked.
3. Verify the HMAC over a canonical request containing `X-Client-Id` and `X-Key-Id` along with all security-relevant fields.
4. Assign the principal **from the verified credential record**, never from arbitrary headers.
5. Run authorization based on principal, scope, action, resource, and business rules.

Even when a secret leaks, steps 4–5 prevent an abused credential from **claiming to be another client** or acting outside its granted privileges, provided policies and constraints are enforced correctly.

## 6. Emergency Key Revocation vs. Routine Rotation

### Distinguishing the Two Processes

**Routine rotation:** No indication of key compromise; a short overlap window may be needed for clients to pick up and start signing with the new key. During this window, the server accepts **two distinct key IDs** under an explicit time policy. At cutoff, the old key expires.

**Emergency revocation due to suspected secret leak:** The old key is **no longer trustworthy**. Do not leave it enabled under a dual-key grace period; the old key must be marked `REVOKED` or `DISABLED` and rejected at **every verification point**. If issuing a new key takes time, temporarily suspend sensitive operations for the affected client to stay safe.

Example credential lifecycle:

```mermaid
stateDiagram-v2
    [*] --> ISSUED: Issue secret/kid
    ISSUED --> ACTIVE: Client activates
    ACTIVE --> DEPRECATED: Routine rotation
    DEPRECATED --> RETIRED: Transition window ends
    ACTIVE --> REVOKED: Exposed/suspected leak
    DEPRECATED --> REVOKED: Exposed/suspected leak
    ISSUED --> REVOKED: Exposed/suspected leak
    REVOKED --> [*]
    RETIRED --> [*]
```

| Status | Allowed to Verify New Requests? | Notes |
| --- | --- | --- |
| `ISSUED` | By policy, typically **not yet** | Provisioned but not yet activated |
| `ACTIVE` | **Yes**, if within validity window and matching client/scope | Normal active state |
| `DEPRECATED` | **Conditionally**, only for healthy rotation | Must have a concrete end date; never use for suspected leaked keys |
| `REVOKED` | **No** | Must reject even if signature and timestamp are valid |
| `RETIRED` | **No** | End of life; key material may be purged per retention policy |

On incoming requests, the client sends the public `X-Key-Id`. The server retrieves the **exact** specified record; never try all old secrets until a signature matches and never silently fall back to another key. Key ID and client ID must be in the signing contract; key ID must never dictate permissions or trust level by itself.

### Recovery Sequence After Detecting a Leaked Key

1. **Activate response and contain.** Record detection source, client/key ID, environment, timestamp, and components that may hold the secret. Restrict access to evidence; never copy secrets into tickets, chats, or reports.
2. **Block use of the suspected credential.** Mark the key `REVOKED` at the primary source; pause the affected client/sensitive endpoints if fast revocation is not yet guaranteed. Ensure all gateways, replicas, and caches enforce the new state, even when components are isolated or disconnected.
3. **Issue a new secret over a secure channel.** Generate the key via a CSPRNG; assign a new `kid` scoped to principal/scope and environment. Deliver the secret via a secret manager or an authenticated, encrypted channel with restricted recipients.
4. **Controlled recovery.** Client switches to the new key; test one valid request, one old-key request, one spoofed client ID request, and one replay request. Re-enable sensitive operations only after authentication and authorization checks pass.
5. **Investigate and remediate root cause.** Locate everywhere the secret appeared (repos, logs, hosts, CI/CD, backups), remove copies from active access paths, fix permissions and configs, and scan for similar copies. Removing from Git HEAD alone is insufficient if the secret sits in history, clones, caches, or artifacts; revoking the key is what halts usage.
6. **Audit impact.** Query requests/transactions using the affected key during the potential exposure window; cross-check timestamps, IPs/devices, behaviors, idempotency IDs, permissions, and anomalous changes. A valid HMAC signature **does not prove** the request originated from the legitimate partner.
7. **Post-recovery monitoring.** Alert on requests using revoked keys, confirm caches converged, review long-lived permissions and rotation procedures. For financial or sensitive asset transactions, perform appropriate business reconciliation and approval.

**Common implementation pitfall:** changing the secret value in the secret manager while verifiers cache the old secret in memory for hours. The system keeps accepting the attacker's signatures until the cache expires. The design needs **revocation status** queried or distributed reliably, immediate invalidation, and verified convergence time. For sensitive endpoints, if revocation status cannot be confirmed, reject rather than falling back on stale allow-cache data.

## 7. Verifier Design Pattern Safe for Key Rotation

The pseudocode below focuses on **key state checks**. Canonicalization, HMAC, and the nonce store must be implemented under a dedicated, rigorous contract before production use.

```text
verify(request):
    parse request; reject malformed or duplicate signed headers
    enforce request size and canonicalization limits

    clientId = request.signedHeader("X-Client-Id")
    keyId    = request.signedHeader("X-Key-Id")
    record   = credentialStore.lookup(clientId, keyId)

    if record is missing or record.ownerClientId != clientId:
        reject authentication
    if record.state not in {ACTIVE, DEPRECATED_ALLOWED}:
        reject authentication
    if record.environment != currentEnvironment:
        reject authentication
    if now outside record.validityInterval:
        reject authentication

    canonical = canonicalizeExactlyAsContract(request)
    expected = HMAC_SHA256(record.secretBytes, canonical)
    if !constantTimeEqual(expected, decodeSignature(request)):
        reject authentication
    if !timestampInAllowedWindow(request.signedTimestamp):
        reject authentication
    if !atomicClaimNonce(clientId, request.signedNonce, suitableTtl):
        reject authentication

    principal = record.ownerClientId
    authorize(principal, request.action, request.resource, record.scopes)
    executeBusinessActionWithIdempotencyProtection()
```

In production applications, `DEPRECATED_ALLOWED` must be disallowed when compromise is suspected; `validityInterval` covers start/end bounds per trusted server clock. `atomicClaimNonce` must use a shared store with atomic operations across instances. If the revocation status store or nonce store fails, **fail closed** for sensitive business operations.

### Generating a Secret in Java

The example below generates **32 random bytes (256 bits)** via `SecureRandom` and hands them to a hypothetical secret manager interface. This illustrates key generation and provisioning, not a full secret manager implementation:

```java
import java.security.SecureRandom;
import java.util.Arrays;

public final class SecretProvisioning {
    public interface SecretManager {
        // Must enforce connection security, authorization, audit, and encryption at rest.
        void storeNewVersion(String clientId, String keyId, byte[] secret);
    }

    public static void issueNewKey(
            SecretManager manager, String clientId, String newKeyId) {
        byte[] secret = new byte[32];
        new SecureRandom().nextBytes(secret);
        try {
            manager.storeNewVersion(clientId, newKeyId, secret);
        } finally {
            // Reduces lifetime of the local key array copy;
            // does not guarantee wiping all copies in the JVM/OS.
            Arrays.fill(secret, (byte) 0);
        }
    }
}
```

Never print secrets to `stdout`, logs, or arbitrary HTTP responses. Clients must receive keys via a dedicated, authenticated, encrypted, and audited provisioning workflow. You may use a secret manager/KMS/HSM with proper key management APIs; with HMAC, every component holding the raw secret must be considered inside the trust boundary. Never use UUIDs, timestamps, or guessable strings as secrets; `X-Key-Id` is merely a lookup label, not an entropy source.

**Operational detail:** distinguish *proactive* key rotation from *post-incident* rotation. When compromise is suspected, the old key must be disabled; merely adding a new key and leaving the old one active for a few days still lets the attacker sign requests.

## 8. Proxy/Gateway and Multi-Layer Authentication

Systems typically form a chain:

```mermaid
flowchart LR
    C["Partner holding key"] -->|"TLS + HMAC"| G["API Gateway"]
    G -->|"Protected internal channel"| S["Service"]
    V["Secret manager / key state"] --> G
    V --> S
    G -->|"Verified principal"| S
```

Design consistency across layers is essential:

- **Verification point:** define whether the gateway or the service verifies HMAC and on **which request form**. A gateway may rewrite paths, normalize queries, alter headers, or transform bodies. If both sides build different canonical forms, valid requests fail; unsigned fields can be abused if they influence identity/permissions.
- **Internal principal trust:** if the gateway injects a header like `X-Verified-Client` for the service, the gateway must **strip any same-named header sent by external clients** before setting the verified value. The service trusts the header only over an origin-authenticated internal channel; never skip protection merely because the header is present.
- **Synchronized revocation:** every verifier must reject a revoked `kid`; check service-side caches, autoscaled instances, failover proxies, and alternate deployment regions. Stale cache updates leave doors open for attackers.
- **Protect secrets at every hop:** HTTPS protects traffic only over the encrypted segment; secrets must never travel in normal requests. Restrict secret read access at the gateway/service and log viewing permissions after TLS decryption.
- **Key ID and canonical request:** key ID, client ID, and fields governing routing/authorization must be bound into the signed message. Never treat client-supplied `X-Forwarded-*` headers as authentication sources unless the proxy normalizes and controls them.

When a key is exposed, a validly signed request can pass through the gateway without a single tampered byte. Therefore, post-authentication controls at the service (permissions, rate limits, quotas, approvals) remain crucial.

## 9. Detection and Security Observability

### Warning Signals

- Secret scanning tools detect keys in commits, images, artifacts, logs, or config repositories.
- Secret manager audit logs record key reads/access outside expected roles, times, or workloads.
- HMAC-valid requests arriving from unusual network origins, regions, call rates, APIs, or resource sets for that partner.
- Sudden spikes in transaction volume, anomalous new transaction IDs, changed recipients, or surges in authorization/quota errors.
- Requests using a **REVOKED key ID** after revocation time, indicating an unmigrated client or attempts to use the old key.

**Legitimate requests and attacker-signed requests cannot be distinguished conclusively by HMAC alone** when both possess the secret. IP, User-Agent, network location, and behavioral anomalies are investigative signals, not standalone proof of identity.

### What Should and Should Not Be Logged?

May be logged: request ID, client ID, key ID, credential state, authn/authz decision, HTTP status, server timestamp, normalized endpoint, internal error code, and rate-limit indicators. Enforce view permissions, retention limits, and personal data controls.

Never log: shared secrets, environment variables containing keys, memory dumps, full sensitive bodies, or unnecessary auth headers. If signature tracing is strictly required for engineering diagnostics, restrict/mask per policy and avoid retaining full request + signature copies usable for replay. Public error responses should return generic authentication failures without leaking secrets or key lookup details.

## 10. Incident Simulation Lab

### Setup

In a test environment free of real data, provision two clients `merchant-42` and `merchant-73`, each with an independent `kid` and secret. Use a `POST /v1/transfers` endpoint enforcing HMAC-SHA256, ±5-minute timestamp, one-time nonce, authorization, and a key state store. Keep keys `ACTIVE`, behind a gateway and at least two service instances sharing the revocation mechanism.

Use the **test secret** of `merchant-42` to simulate the attacker. Never use production keys or expose real keys.

| Test Case | Action | Expected Result |
| --- | --- | --- |
| T1: Baseline | `merchant-42` sends valid, in-scope request | Authentication succeeds, business logic runs exactly once |
| T2: Invalid HMAC | Alter body while keeping old signature | Authentication rejected |
| T3: Replay | Resend identical valid request after first attempt | Rejected due to spent nonce |
| T4: Exposed secret | Use the simulated-leaked test secret to sign a **new request**, fresh timestamp, and fresh nonce | **Passes HMAC/freshness/nonce** while key remains `ACTIVE`; demonstrates the risk |
| T5: Revocation | Mark leaked test key `REVOKED`, then sign new request with that key | Rejected even though signature is mathematically valid |
| T6: Emergency rotation | Issue new `kid`, switch client to new key | New key accepted per scope; revoked key always fails |
| T7: Multi-instance | Send old-key requests sequentially to different gateway/service instances | All instances reject; catches stale key caches |
| T8: Principal spoofing | Sign with `merchant-42`'s secret while claiming `X-Client-Id: merchant-73` | Rejected; never gains another client's privileges |
| T9: Least privilege | Use a valid read-only key to call the transfer endpoint | May authenticate yet **rejected by authorization** |
| T10: Rotation expiry | Send request with expired `DEPRECATED` key | Rejected; never falls back to another key |
| T11: Multi-instance replay | Two requests with same nonce hit two instances concurrently | At most one claims the nonce successfully |
| T12: Gateway rewrite | Test path/query/header encoding across gateway before and after rewrite | Canonicalization matches contract; ambiguous inputs rejected |
| T13: Logs and storage | Inspect logs, APM, CI output, and secret manager permissions | No secret/sensitive raw body present; secret read auditing works |

### Scenario A — Timestamp + Nonce Already Present, Is Revocation Still Needed?

A partner's secret leaked in CI logs. The API uses HTTPS and signs method, URI, body, timestamp, and nonce. Timestamp allows ±5 minutes and nonces are stored atomically in Redis.

**Analysis:** someone holding the secret can sign new requests using the current timestamp and an unused nonce. HTTPS, timestamps, and nonces remain necessary yet cannot block forged requests signed with the leaked key. **You must revoke the key**, issue a replacement, review authorization/business controls, and investigate potentially abused requests.

### Scenario B — Add New Key, Keep Old Key Active for 48 More Hours

Operations suspects an old secret was published publicly. To avoid disrupting the partner, they activate a new key while leaving the old key `ACTIVE` for two days.

**Analysis:** that pattern fits **routine rotation without signs of exposure**. During an incident, every minute the old key stays accepted is a minute the attacker can sign new requests. The fix is emergency revocation of the old key, coordinated secure handoff, and pausing sensitive operations if necessary.

### Scenario C — Gateway Revoked It, Backend Instance Still Accepts It

The gateway just updated status to `REVOKED`, yet the service has a 30-minute key cache. Another internal path can reach the service directly, bypassing the gateway.

**Analysis:** revocation is incomplete because the system still has a verification path using stale records. Force every entrypoint through trusted checks, block unauthorized direct calls, distribute invalidations, and test old-key requests on every path. Never trust authentication headers self-supplied by external clients.

## 11. Design and Response Checklist

- **Reduce exposure likelihood:** sufficiently strong random secrets (e.g., 256 bits), no hardcoding, no cross-client/cross-environment reuse, managed via secret manager with least privilege; secret scanning in pipelines.
- **Reduce blast radius:** bind keys to exact client, scope, environment, and purpose; independent business-layer authorization; quotas, approvals, and idempotency for sensitive actions.
- **Verify properly:** HMAC over canonical request with a clear contract, signed headers/key ID/client ID, safe signature comparison, timestamp and nonce checked after key validation.
- **True revocation:** `REVOKED` rejected at every verifier, no fallbacks, no grace period for suspected leaks; monitor cache/propagation convergence and fail closed when status cannot be determined.
- **Safe recovery:** new key ID, new secret delivered over a secure channel, confirm old key is blocked, audit logs/backups/repos, reconcile behavior/transactions, and verify the leak vector is closed.
- **Realistic testing:** cache and multi-instance bugs, gateway rewrites, key cutover, expired keys, principal mismatch, insufficient permissions, concurrent nonces, and simulated exposed-key scenarios.

**Conclusion:** when an HMAC shared secret is exposed, a valid signature can no longer distinguish the legitimate client from an unauthorized key holder. TLS, timestamps, and nonces remain useful against other threats yet **cannot restore trust in a leaked secret**. You must revoke the credential, issue a new key, synchronize state system-wide, and rely on authorization plus business controls to limit impact.
