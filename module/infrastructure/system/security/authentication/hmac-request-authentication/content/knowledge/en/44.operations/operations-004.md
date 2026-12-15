# Secret Rotation: Operating Shared-Secret Rotation for HTTP Request Authentication with HMAC

## 1. Objective: Replacing Credentials Without Introducing Vulnerabilities or Unplanned Downtime

In the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module, every HTTP request is signed by the client with **HMAC** using a shared secret; the server builds a **canonical request** per the contract—typically protecting the method, URI/query, selected headers, and body or body digest—then compares the signature. The system must also prevent replay via timestamps/nonces, manage key versions, handle gateways/proxies, and **distinguish authentication from authorization**.

Suppose partner `partner-fulfillment` signs requests with key `fulfillment-2026a`. The current secret has been in use for a long time and is nearing policy expiration. Operations needs to issue a new secret `fulfillment-2026b`, guide the partner through a controlled transition, and **stop accepting the old secret at a defined time**. Turning off the old key too early triggers mass `401` errors for the partner. Keeping the old key indefinitely turns "rotating keys" into merely adding a new secret without reducing the old credential's risk.

**Secret rotation** is a full credential-lifecycle operational process: preparation, generating/distributing the new secret, activation, shifting traffic, ending overlap, revoking the old key, verification, and archiving evidence. It is **not** simply swapping an environment variable and restarting a service.

This lesson belongs to the **Operations** chapter and focuses on operational actions, change control, coordination responsibilities, and verification criteria for safe secret rotation on an HMAC system serving live traffic.

After completing this lesson, you will be able to:

- Design the **PREPARED → ACTIVE → RETIRING → REVOKED** lifecycle and a time-bounded overlap.
- Distinguish planned rotation from emergency revocation upon suspected compromise.
- Bind `key ID` to **exactly one secret version**, client/tenant, and trusted server-side policy.
- Protect key ID, timestamp, nonce, method/URI, and body integrity in the canonical request.
- Build runbooks spanning client SDKs, secret managers, Spring MVC/WebFlux, gateways, and multi-region deployments.
- Test cutoffs, cache invalidation, cross-version nonce replay, dependency failures, and authorization.
- Establish telemetry/auditing and exit criteria: **the old secret is genuinely no longer accepted**.

## 2. Distinguishing Entities Often Lumped Together as "Keys"

| Concept | Example | Function | Is It an Authenticated Identity? |
|---|---|---|---|
| `client ID` | `partner-fulfillment` | Registered application identity after verification | Yes, **after valid MAC** |
| `tenant ID` | `tenant-b` | Data/organization boundary from registry | Does not self-grant permissions |
| `key ID` | `fulfillment-2026b` | Locates exact key version | **No** when merely read from header |
| `shared secret` | 256-bit random bytes | Cryptographic material to compute/verify HMAC | Must never be exposed or logged |
| `algorithm suite` | `HmacSHA256` | Defines MAC primitive and output requirements | No |
| `canonical contract version` | `HMAC-REQ-V2` | Specifies exact signed bytes | No |
| `X-Timestamp`, `X-Nonce` | Signing time and single-use random value | Anti-replay; must be protected by MAC | Does not replace principal |
| `idempotency key` | `transfer-req-17` | Prevents duplicate side effects for one business intent | Does not replace nonce |

**Secret rotation differs from algorithm upgrades**: under the same `HmacSHA256` and same canonical request contract, keys `2026a` and `2026b` can coexist during a migration window. Moving from `HmacSHA1` to `HmacSHA256` is **algorithm agility**; it may be combined with secret rotation but requires separate policies and tests. Changing URI/query normalization or signed headers is also a separate contract change.

The Key ID is a **public lookup hint**; it need not remain secret like the shared secret, yet it must never be used to infer authentication or permissions. An attacker can supply `X-Key-Id: fulfillment-2026b` without knowing the secret.

## 3. Two Rotation Modes Requiring Different Runbooks

### 3.1. Periodic Rotation

Used when a secret nears expiration, policy mandates periodic replacement, or the organization wants to limit credential exposure duration. Goal: **no unnecessary disruption**; prepare the new secret, deliver it to the client over a protected channel, allow a brief overlap, and deactivate the old key cleanly at cutoff.

### 3.2. Emergency Rotation / Revocation

Used when there is evidence or reasonable suspicion that a shared secret leaked, a key-management account was compromised, a host was breached, or a key was used to sign unauthorized requests. Primary goal: **block usage of the at-risk credential**. There may be **zero overlap** or a drastically shortened transition window, accepting controlled disruption and triggering incident response.

| Decision | Periodic Rotation | Emergency |
|---|---|---|
| Client preparation | Scheduled with advance notice | Immediate; secure notification |
| Dual-key overlap | Permitted until cutoff | Off by default; risk-assessed |
| Old key revocation | After migration and verification | Potentially **immediate** |
| Cached old key handling | Invalidate at cutoff | Emergency invalidate; fail closed if policy uncertain |
| Business continuity | Canary/partner-by-partner rollout | Contain sensitive routes if required |
| Investigation | Audit trail of change process | Preserve forensic evidence and assess impact |

Never apply a "wait for every client to migrate before revoking" runbook to a severely compromised key. Conversely, abruptly revoking without notice during routine periodic rotation can cause outages for partners that have not yet ingested the new secret.

## 4. Lifecycle of a Key Version

```mermaid
flowchart LR
    A["PREPARED\nsecret generated & stored securely"] --> B["ACTIVE\npermitted for authentication"]
    B --> C["RETIRING\nbounded acceptance\nnot issued to new signers"]
    C --> D["REVOKED\nMAC not accepted"]
    A -. "Cancel before activation" .-> D
    B -. "Compromise / emergency" .-> D
```

| State | Can Be Provided to Client to Start Signing? | Does Backend Verify New Requests? |
|---|---|---|
| `PREPARED` | Only if distribution/activation workflow permits; not used for production signing yet | **No** prior to activation |
| `ACTIVE` | Yes, per client/key policy | Yes, within effective window |
| `RETIRING` | Discouraged for new signing | Yes **until cutoff**, if policy allows |
| `REVOKED` | No | **No**, even if MAC is mathematically valid |

In practice, you can separate **primary signing key** on the client side from **accepted verification keys** on the server side. During overlap, the server accepts two key versions while the client proactively switches to the **new key as primary**. A key can jump directly from `ACTIVE` to `REVOKED` during an incident.

**Evaluation time uses the server's clock**, never a client-supplied timestamp to extend key validity. Requests signed before cutoff that arrive after cutoff must generally be rejected per active policy; if an in-flight exception is needed, its duration and risk must be explicitly bounded.

## 5. Trust Boundaries and Rotation Architecture

```mermaid
flowchart LR
    O["Operator / approved workflow"] --> S["Secret manager / KMS"]
    S --> R["Credential registry\nkeyId, clientId, status, time"]
    S --> C["Client SDK\nsecurely provisioned secret"]
    C --> G["Gateway / proxy"]
    G --> V["Spring Security\nHMAC verifier"]
    V --> R
    V --> N["Shared atomic nonce store"]
    V --> A["Authorization + handler"]
    R -. "revocation events / refresh" .-> V
```

Responsibilities must be explicit:

1. **Secret manager**: generates/stores secrets per approved workflow, stores protected, enforces least-privilege access, and logs who creates/reads/revokes. If keys live in a non-exportable HSM/provider, signers/verifiers must integrate the appropriate provider API; never assume every key exports as raw bytes.
2. **Credential registry**: maps `key ID → key version + client/tenant + allowed algorithm + status/effective window`; never let clients supply this metadata.
3. **Client SDK/partner**: selects the newly provisioned key, signs requests per canonical contract, and generates fresh timestamp/nonce per attempt per contract.
4. **Gateway**: preserves signed fields consistently or verifies prior to rewrite; never injects/modifies HMAC proofs after client signing.
5. **Backend verifier**: looks up only the **declared key ID**, validates status and MAC; never tries every stored secret to "rescue" a request.
6. **Nonce store**: records used tokens atomically, shared across all verification points capable of receiving the same request.
7. **Security audit**: logs authentication outcomes and rotation events without exposing secrets or full signatures.

Organizations may verify at the gateway or backend. If the gateway verifies and forwards identity, the backend may trust internal assertions only over mTLS or equivalent authenticated channels; the gateway must strip self-declared "verified client" headers coming from the Internet.

## 6. Key ID, MAC, and Canonical Request Must Be Bound

Illustrative signing contract for an order creation request:

```http
POST /integrations/orders?source=partner HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Key-Id: fulfillment-2026b
X-Timestamp: 2026-11-28T03:15:00Z
X-Nonce: nonce-sample-0000001
X-Signature: <base64-hmac-sha256>

{"orderId":"O-17","amount":125000}
```

Example canonical bytes using UTF-8 with LF line separators and no trailing LF:

```text
HMAC-REQ-V2
POST
/integrations/orders?source=partner
x-key-id:fulfillment-2026b
x-timestamp:2026-11-28T03:15:00Z
x-nonce:nonce-sample-0000001
content-type:application/json
sha256-body:<lowercase-hex-digest-of-body-bytes>
```

This is an **illustrative application contract**, not a universal HMAC format for all APIs. You must specify exact signed header ordering, duplicate headers, OWS, URI/query encoding, body digest, content type, signature encoding, and proxy handling. Values inside `<...>` are placeholders, not usable credentials.

During rotation, `fulfillment-2026a` and `fulfillment-2026b` must correspond to **two distinct secrets**. When a client signs with secret A, swapping `X-Key-Id` to B **without re-signing** must be rejected. Even if secrets A and B were accidentally configured identically, signing **the key ID itself** prevents swapping version identities via simple header tampering; nonetheless, avoid reusing secrets across versions from the start.

Requirements unchanged by rotation:

- MAC must still protect method, URI/query, signed headers, and body per contract.
- Timestamp and nonce remain **inside the MAC**, never unsigned.
- `X-Signature` is the HMAC output, never fed back into its own input.
- Never use `X-Key-Id` or `X-Client-Id` as the principal before MAC and key status succeed.
- Never fall back to the old secret when a signature under the new key ID fails.

## 7. Generating New Secrets Safely

An HMAC secret must possess **strong entropy**. For `HmacSHA256`, 32 random bytes (256 bits) from a CSPRNG is a common choice; never build secrets from guessable passwords, dates, manually assembled UUIDs, or hashes of public IDs.

Java snippet solely to illustrate drawing bytes from a CSPRNG:

```java
import java.security.SecureRandom;
import java.util.Arrays;

byte[] candidate = new byte[32];
new SecureRandom().nextBytes(candidate);

// Transfer candidate to secret vault via authorized, audited API.
// Never log or commit to source control.
try {
    secretProvisioner.storeNewVersion("fulfillment-2026b", candidate);
} finally {
    Arrays.fill(candidate, (byte) 0);
}
```

`secretProvisioner` is an application/operations abstraction, **not a built-in Java/Spring API**. In real operations, prefer letting the secret manager/KMS generate the key directly inside the protected secret environment if available. Zeroing `candidate` only shortens retention of one copy in application memory; it **does not guarantee** the JVM, provider, serializer, or secret manager wiped every copy.

**Do not generate a new secret on each backend restart.** Credentials must have stable identity/version and lifecycle across instances; generating random secrets per pod causes clients to sign with keys unknown to other pods.

### 7.1. Distributing the Secret to the Client

New secrets should be delivered through an authenticated, protected credential-management channel—such as an MFA-protected integration portal, authorized provisioning API, secret manager sync between trusted systems, or equivalent secure workflow. Where one-time display is permitted, recovery must rely on **creating a new key version**, never emailing or chatting secrets over unprotected channels.

Audit who/which application was issued the key, when, target client ID, and key ID—**never** log the raw secret. Never place secrets in URLs/queries, tickets, CI logs, commits, container images, metric labels, or tracing baggage. Apply least privilege and separation of duties across requester, approver, and executor based on risk.

### 7.2. Secret Storage and Encryption

Store secrets per your secret-management system's policy—encrypted at rest and in transit, with restricted read/verify permissions, access auditing, and backup/restore plans. If the backend needs raw keys to compute `Mac`, grant access to key material via a protected channel; if using HSM/non-exportable keys, use a provider capable of computing MAC without exporting secrets. **Never place raw key material into the Redis nonce store** or uncontrolled gateway configurations.

## 8. Planned Rotation: Bounded Zero-Downtime Procedure

Reference timeline:

```text
T-14 days: Inventory, notify partners, confirm deadline
T-7  days: Create new key PREPARED, deliver securely, run contract tests
T-5  days: Activate v2, canary testing, backend dual-accepts v1/v2
T-3  days: Client switches primary signer to v2, monitor auth success
T    day : Cutoff v1: RETIRING -> REVOKED per policy
T+1  day : E2E test blocking v1, inspect logs/metrics, evict stale caches
Afterward: Clean up secret material per retention and change record
```

These milestones are a **hypothetical schedule**; overlap length depends on actual requirements, SDK update capability, risk profile, and support agreements. There is no single mandatory overlap duration across all systems.

### Step 1 — Inventory and Dependency Analysis

Identify clients/tenants, active key IDs, application owners, SDK versions, endpoints, HMAC verifiers at gateways/backends, environments, and deployment regions. Find bypass paths such as webhook adapters, batch jobs, legacy filters, or failover regions; a single un-updated route might keep accepting old keys.

Inspect **verified audit logs** to see which clients still use the old version. Do not assume every request declaring `X-Key-Id` represents legitimate traffic from that client.

### Step 2 — Approval and Preparation

Create a change record: rotation objective, UTC activation/cutoff timestamps, approver, implementer, expected impact, safe rollback plan, client notifications, and success criteria. Generate a **different secret** for the new key ID, register metadata, and store it in the secret manager.

Synchronize key metadata across regions. `PREPARED` keys must not verify production traffic prior to activation; canary tests may use test environments or explicitly approved routes/partners.

### Step 3 — Activate the New Key Before Switching the Client

The server enables verification for the new key in `ACTIVE` state within the permitted client/policy scope. **Do not switch SDKs to sign with the new key before the backend can accept it** at every intended ingress point.

During this stage, the server may accept key A (`RETIRING`) and B (`ACTIVE`); this does not mean the server "tries A then B." Each request carries one key ID, and the verifier looks up that exact version and computes the MAC solely for it.

### Step 4 — Switch the Client-Side Signer

The partner/SDK switches its **primary signing key** to the new key. Each HTTP attempt must generate timestamp/nonce per contract, construct the canonical request, and sign using the secret matching the current `X-Key-Id`. Test end-to-end through the gateway for both `GET` and `POST`/payload APIs.

When retrying after a timeout, do not replay the exact signed request if anti-replay requires a fresh nonce; generate a new timestamp/nonce/MAC and preserve the **business idempotency key** to prevent duplicate business effects where supported by the API.

### Step 5 — Monitor Migration and Enforce Cutoff

Monitor **successfully authenticated** requests by old/new key, `401` rates, `MAC_MISMATCH`, `KEY_UNUSABLE`, `TIMESTAMP_INVALID`, `NONCE_REPLAY`, key registry/nonce store latency, and `5xx` errors. Prior to cutoff, identify clients still relying on the old key and contact their owners.

Do not extend overlap indefinitely just because "no errors are visible yet." If an extension is necessary, require formal approval, a new expiration time, and a documented reason in the audit log.

### Step 6 — Revoke the Old Key

At cutoff per **server clock**, transition the old key to `REVOKED` and/or enforce an expired `acceptedUntil`. Ensure gateways, backends, caches, and all regions have received the updated policy. **Even mathematically valid HMACs under the old key must be rejected.**

Do not delete the secret immediately before confirming all dependency/caching paths are handled; conversely, keeping a secret for archive/audit is never a justification to keep accepting it.

### Step 7 — Verify, Clean Up, and Close Change

Actively probe with the old key and a valid signature across each ingress path: it must fail authentication; valid new-key requests must continue succeeding. Verify cache invalidation, auditing, retry behavior, and side effects. Destroy/retire old key material per retention/forensics policy and close the change record with verification evidence.

## 9. Emergency Rotation: Prioritize Containment, Never Hold Overlap Out of Habit

When a secret is suspected compromised, execution order must align with risk and credential replacement capacity:

1. **Trigger incident response**, identify at-risk clients/keys/routes/tenants, freeze evidence, and assign decision makers.
2. **Block the suspect credential** at trusted verification points; revoke immediately when warranted, temporarily halting sensitive endpoints rather than accepting the old key if needed.
3. **Lock down all regions/gateways**: update policy and disable direct backend paths that bypass ingress. If key status cannot be confirmed from the registry, fail closed.
4. **Provision the new secret over a separate protected channel**; do not push the new secret into the compromised channel/host until the root cause is resolved.
5. **Restore client and business operations cleanly**, using the new key while ensuring nonce store and idempotency operate properly.
6. **Investigate audits/side effects**: an exposed credential lets an attacker sign **new requests with fresh nonces**, not merely replay old requests.
7. **Monitor and post-incident review**: verify old key rejection, watch for ongoing leakage indicators, and document root cause.

If a key leaked, **rotation alone cannot cure a compromised issuance pipeline**. Fix leaked provisioning channels, secret read permissions, hosts, SDKs, or CI secrets; otherwise the new secret will be stolen too.

Any exception to "allow the old key for a few extra hours" during a compromise requires explicit security approval, tight scoping to key/client/route, and a mandatory cutoff. Never flip a `skipHmac=true` flag to save SLA.

## 10. Data Model for Credential Lifecycle

A server-side metadata record might look like:

```yaml
clientId: partner-fulfillment
tenantId: tenant-b
keyVersions:
  - keyId: fulfillment-2026a
    algorithm: HmacSHA256
    status: RETIRING
    notBefore: "2026-01-01T00:00:00Z"
    acceptedUntil: "2026-12-05T00:00:00Z"
    secretRef: "secret-manager://hmac/fulfillment/2026a"
  - keyId: fulfillment-2026b
    algorithm: HmacSHA256
    status: ACTIVE
    notBefore: "2026-11-28T00:00:00Z"
    acceptedUntil: "2027-12-05T00:00:00Z"
    secretRef: "secret-manager://hmac/fulfillment/2026b"
```

This is **YAML illustrating an internal configuration model**, not a standard Spring Security format. `secretRef` is a mock URI **containing no raw secret**. In real systems, store metadata and key references in a protected store with consistency/versioning, approvals, and auditing.

Invariants to enforce:

- Key IDs are **unique within registry scope**; never reuse an ID for a new secret.
- A key version explicitly specifies its algorithm suite, client/tenant, effective window, and state.
- `PREPARED` or `REVOKED` keys cannot verify requests.
- `RETIRING` has an acceptance deadline; the server blocks after cutoff.
- Registry/cache must never return another version's secret when key ID is missing or wrong.
- `REVOKED` state overrides stale timestamps or cached material.
- Secrets and access policies should not be pushed to components that do not need them.

**Do not confuse key ID, client ID, and tenant ID.** Two key IDs can belong to the same rotating client; after a valid MAC, the principal retains the same client ID and tenant from the current registry. A self-declared `X-Client-Id` header never replaces trusted registry lookup.

## 11. Java: A Policy Gate Independent of MAC Calculation

An essential design principle is checking key lifecycle **before** using it to verify HMAC. Java 17 example:

```java
import java.time.Instant;
import javax.crypto.SecretKey;

public enum KeyLifecycle {
    PREPARED,
    ACTIVE,
    RETIRING,
    REVOKED
}

public record HmacKeyVersion(
        String keyId,
        String clientId,
        String tenantId,
        String algorithm,
        KeyLifecycle lifecycle,
        Instant notBefore,
        Instant acceptedUntil,
        SecretKey secretKey) {

    public boolean canVerifyAt(Instant now) {
        boolean allowedState = lifecycle == KeyLifecycle.ACTIVE
                || lifecycle == KeyLifecycle.RETIRING;
        return allowedState
                && !now.isBefore(notBefore)
                && now.isBefore(acceptedUntil);
    }
}
```

`acceptedUntil` has **exclusive** semantics: at the exact cutoff instant, the old secret **is no longer permitted**. `now` must come from a controlled server clock. The example uses `SecretKey` to avoid storing raw secrets as `String`; key objects and providers still have memory lifecycles to manage. In production, validate all metadata in constructors/policy loaders so unexpected states or `null` cannot break logic.

Calling `canVerifyAt` on **stale cached** metadata does not guarantee the latest revocation has been seen. The registry needs consistency guarantees, TTL/invalidation, and disconnection handling aligned with revocation requirements, especially during compromise.

### 11.1. Verifier Using Exactly One Key Version

```java
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.time.Clock;
import java.time.Instant;
import java.util.Base64;
import javax.crypto.Mac;
import org.springframework.security.authentication.BadCredentialsException;

public final class RotatingHmacVerifier {
    private final HmacKeyRegistry registry;
    private final HmacCanonicalizer canonicalizer;
    private final HmacReplayGuard replayGuard;
    private final Clock clock;

    public RotatingHmacVerifier(
            HmacKeyRegistry registry,
            HmacCanonicalizer canonicalizer,
            HmacReplayGuard replayGuard,
            Clock clock) {
        this.registry = registry;
        this.canonicalizer = canonicalizer;
        this.replayGuard = replayGuard;
        this.clock = clock;
    }

    public VerifiedClient verify(HmacEvidence evidence) {
        // HTTP boundary parser must validate single-valued headers,
        // required fields, size/encoding, and signature format.
        Instant now = clock.instant();
        HmacKeyVersion key = registry.findCurrent(evidence.keyId())
                .orElseThrow(() -> new BadCredentialsException(
                        "Invalid HMAC credentials"));

        if (!key.canVerifyAt(now)
                || !"HmacSHA256".equals(key.algorithm())) {
            throw new BadCredentialsException(
                    "Invalid HMAC credentials");
        }

        final byte[] received;
        try {
            received = Base64.getDecoder().decode(
                    evidence.signatureBase64());
        } catch (IllegalArgumentException ex) {
            throw new BadCredentialsException(
                    "Invalid HMAC credentials");
        }
        if (received.length != 32) {
            throw new BadCredentialsException(
                    "Invalid HMAC credentials");
        }

        // Only the server-side encoder builds canonical bytes from the actual request.
        // keyId, timestamp, nonce, method, URI, signed headers/body
        // must be bound per the HMAC contract.
        byte[] canonical = canonicalizer.encode(evidence);
        final byte[] expected;
        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(key.secretKey());
            expected = mac.doFinal(canonical);
        } catch (GeneralSecurityException ex) {
            throw new HmacCryptoUnavailableException(
                    "HMAC provider failed", ex);
        }
        if (!MessageDigest.isEqual(expected, received)) {
            throw new BadCredentialsException(
                    "Invalid HMAC credentials");
        }

        // Possession of the exact key version's secret is proven;
        // must check timestamp and claim nonce before any side effects.
        VerifiedClient client =
                new VerifiedClient(key.clientId(), key.tenantId());
        replayGuard.checkAndClaim(
                client.clientId(), evidence.timestamp(), evidence.nonce(), now);
        return client;
    }
}
```

This is an **architectural guidance example** requiring application interfaces `HmacKeyRegistry`, `HmacCanonicalizer`, `HmacReplayGuard`, `HmacEvidence`, `VerifiedClient`, and corresponding infrastructure exceptions. It is not standalone production copy-paste code. `registry.findCurrent` must read **current policy/key metadata** with designed consistency, never silently serving stale pre-revocation snapshots.

Security gates in the example:

1. `evidence.keyId()` is a lookup hint; select **one** key version only. Never try the old secret if the MAC under the declared ID fails.
2. `key.canVerifyAt(now)` blocks `PREPARED`/`REVOKED` and post-cutoff requests **before computing MAC**.
3. Compute HMAC with a local `Mac` instance per verification; never share mutable `Mac` across threads.
4. Use `MessageDigest.isEqual` to compare bytes; Base64 signatures must decode to exactly 32 bytes for full HMAC-SHA-256.
5. Build canonical bytes from the real request per contract; never accept client-supplied canonical strings.
6. A valid MAC **is not enough**: timestamp and atomic nonce claim must also succeed.
7. Unavailable registry/nonce store or crypto provider failure → **fail closed** with an appropriate server error; never treat as valid credentials.

If algorithm agility requires multiple suites, use an **allowlist enum + key-suite binding**; never pass arbitrary `X-Algorithm` directly to `Mac.getInstance(...)`. Secret rotation **is not a covert algorithm upgrade mechanism**.

## 12. Old and New Keys Must Not Accidentally Create Two Replay Namespaces

A common mistake during key rotation:

```text
nonceKey = keyId + ":" + nonce

Request A: keyId=fulfillment-2026a, nonce=N -> CLAIMED
Request B: keyId=fulfillment-2026b, nonce=N -> CLAIMED again
```

If the contract requires nonces to be **unique per client** across key versions, keying replay by `keyId + nonce` splits one protection domain into two. Scope by **verified client ID + nonce** (and API/tenant namespace when the contract allows), only after MAC succeeds. Nonces must carry sufficient entropy; **re-signed retries** must generate new nonces per policy.

A logical design:

```text
replayReference = HMAC-SHA256(
    replayNamespaceKey,
    lengthPrefix(verifiedClientId) || lengthPrefix(nonce)
)

atomicInsertIfAbsent(replayReference, expiresAt)
```

`replayNamespaceKey` is separate from the HTTP signing shared secret and protected independently. `lengthPrefix` encodes unambiguous lengths to prevent concatenation collisions. Never use raw nonces or client IDs as metric labels. Rotating the namespace key also requires a **safe dual-lookup/transition plan** while unexpired nonces remain; never swap the reference key and wipe out replay history.

### 12.1. TTL and Timestamps When Multiple Key Versions Are Valid

If requests are accepted when `abs(serverNow - signedTimestamp) <= allowedSkew`, the nonce marker must persist until that timestamp **can no longer be accepted**. A TTL calculated from initial claim time typically needs to span roughly `2 * allowedSkew + margin` in case the first request arrives early, or expiry can be calculated as `signedTimestamp + allowedSkew + margin` with verified clock semantics.

Key rotation **does not allow** disabling the nonce store or purging old nonce markers. Previously signed requests may still fall within the freshness window after the new key activates. If key A is revoked it can no longer verify, yet nonce markers from other valid requests must remain per policy to avoid cross-key/version replay gaps.

### 12.2. In-Flight Requests and Idempotency

During overlap, a client may retry an in-progress operation with key B after initially sending with key A. It must generate a fresh timestamp/nonce and MAC for the new attempt; the **business idempotency key** may remain identical per the API contract. Do not use the nonce as a business idempotency key: their roles, lifecycles, and TTLs differ.

If a request already caused side effects before the client lost the response, letting key B re-sign does not mean executing the business logic twice. An independent business unique constraint/idempotency ledger is required outside HMAC.

## 13. Multi-Instance, Caching, and Revocation Propagation

Transitioning a registry record from `RETIRING` to `REVOKED` only works if **every verification point** enforces that state:

```mermaid
flowchart TD
    R["Credential registry\nversion + status"] --> E["Gateway verifier"]
    R --> A["Backend region A\ncache A"]
    R --> B["Backend region B\ncache B"]
    A --> N["Shared nonce store"]
    B --> N
    E --> A
    E --> B
    X["Rotation cutoff event"] -. "invalidate/refresh" .-> E
    X -. "invalidate/refresh" .-> A
    X -. "invalidate/refresh" .-> B
```

Failure modes:

- **Long cache TTL** causes a pod to continue accepting a revoked key.
- **Lost invalidation event** in a region or during backend failover.
- **Gateway and backend configuration mismatch**: gateway blocks key A while a direct backend route still accepts it.
- **Registry read-replica lag** delays visibility of key status changes unevenly.
- **Deployment rollback** reintroduces an older key/policy snapshot.
- **Old secret material lingering in connection pools, thread-locals, or crypto object caches**; even after policy changes, a code path skipping fresh state checks still verifies.

Operational requirements:

1. Define the **revocation consistency level** required: strong consistency, bounded staleness, or traffic shedding when unmet. During severe compromises, never keep trusting potentially stale caches.
2. Record `policy_version`/`updatedAt` in audits; verify each ingress instance actually applies the new version.
3. Configure proper invalidation/refresh and health checks; test restarts/failover in testing.
4. When key usability cannot be confirmed, **fail closed** per policy; never fall back to the old secret.
5. Maintain an active probe path using a **legacy valid MAC** across all regions to prove cutoff enforcement.

Never use `ThreadLocal<Mac>` or keyed `Mac` pools holding key A permanently for performance: `Mac.reset()` does not erase the secret from the object and does not check key validity. Even if reuse is considered, every verification must enforce lifecycle policy and manage memory/retention.

## 14. Spring MVC and Spring WebFlux During Secret Rotation

| Aspect | Spring MVC | Spring WebFlux |
|---|---|---|
| Verification point | `OncePerRequestFilter`, `AuthenticationManager`/`AuthenticationProvider` | `AuthenticationWebFilter`, `ReactiveAuthenticationManager` |
| Key lookup | Typically synchronous/blocking per driver | Prefer non-blocking/reactive key store client |
| HMAC computation | Local `Mac` per verification | Local `Mac` per reactive stage, unshared across subscriptions |
| Replay claim | Atomic repository operation, explicit timeout | Publisher for atomic claim; never `block()` the event loop |
| Security context | `SecurityContextHolder` after verification | `ReactiveSecurityContextHolder` after verification |
| Cache invalidation | Pod/thread-safe refresh per policy | Same; avoid state cross-contamination across subscriptions |
| HTTP testing | `MockMvc` with real filters | `WebTestClient` with reactive security chain |

### 14.1. Verification Order Must Be Correct

In both MVC and WebFlux:

1. Parse and validate single-valued `X-Key-Id`/`X-Signature` headers, preventing duplicates and injection.
2. Query the registry to verify the key version is within its accepted window and not revoked.
3. Construct canonical bytes from the actual request per contract; compute/compare MAC.
4. Validate anti-replay timestamp/nonce and claim atomically.
5. **Only afterward** build the authenticated principal/authorities; pass to authorization/controller.

Never populate `SecurityContext` from unprotected `X-Client-Id`, `X-Key-Id`, or `X-Verified-Client`. Rotation does not alter permissions: a client with two active keys retains only the authorities granted by server policy.

### 14.2. Do Not Freeze Key Material in Singleton Filters

A `@Component` or `SecurityFilterChain` initialized at startup must not hold a fixed `SecretKey` indefinitely assuming rotation takes effect automatically. Cache only under a **bounded lifecycle policy**, with refresh/invalidation and revocation tests. Even when two keys are accepted concurrently, each request must resolve the key ID from its evidence to fetch the exact version.

In WebFlux, avoid calling `subscribe()` manually inside a `WebFilter` or using `onErrorReturn(true)` on nonce store failures: that can pass unauthenticated requests into controllers. Security decisions must be part of the reactive chain and **complete before business work**.

## 15. Gateway/Proxy: Rotation Does Not Fix Canonicalization Bugs

Suppose the client signs the external path:

```text
POST /public-api/orders?source=partner
X-Key-Id: fulfillment-2026b
```

Gateway rewrites to:

```text
POST /integrations/orders?source=partner
X-Key-Id: fulfillment-2026b
```

If the server verifies on the internal path while the client signs the external path, the signature fails **even when the new secret was distributed properly**. Symptoms look like a rotation failure: `401 MAC_MISMATCH` spikes during key cutover. Never roll back to the old key or strip the URI from signatures to "fix" the mismatch.

E2E checklist during rotation:

- Server and client agree on the **exact canonical contract version** and verification point.
- Gateway does not alter signed `X-Key-Id`, timestamp, nonce, `Content-Type`, or body digest values under the contract.
- If raw path/Host/authority is rewritten, establish a trust boundary and consistent representation.
- HTTP/1.1 `Connection`/hop-by-hop headers can strip `X-Signature`; backend must reject requests missing evidence.
- HTTP/2/3 header lowercase/framing differences; do not sign `Transfer-Encoding` or hop-by-hop fields across hops.
- If the gateway verifies directly, it must enforce key status and cutoffs identically to the backend; internal identity assertions must be protected.

A request validly signed with key B in a unit test **does not prove** the backend behind the gateway receives and verifies identical bytes.

## 16. Error Semantics During Rotation

| Request State | Typical Response | Suggested Audit Reason |
|---|---|---|
| Key ID missing or revoked | `401 Unauthorized` | `KEY_UNUSABLE` (internal) |
| Key A past cutoff despite valid MAC with secret A | `401` | `KEY_RETIRED` |
| Key B active but signature computed with secret A | `401` | `MAC_MISMATCH` |
| Malformed signature or duplicate header | `401` per HMAC credential contract, or HTTP `400` at parser | `MALFORMED_EVIDENCE` |
| Timestamp outside window or nonce replay | `401` | `TIMESTAMP_INVALID` / `NONCE_REPLAY` |
| Valid HMAC with key B but missing `ORDER_CREATE` | `403 Forbidden` | `AUTHZ_DENIED` |
| Valid HMAC but accessing another tenant | `403` or `404` per policy | `TENANT_DENIED` |
| Key registry/nonce store unavailable | Appropriate server error, typically `503` | `DEPENDENCY_ERROR` |
| Rate limited due to brute-force key ID probing | `429 Too Many Requests` | `RATE_LIMITED` |

Public responses should avoid leaking whether a key exists. For example, credential failures may all return `INVALID_REQUEST_AUTHENTICATION` plus a request ID, while detailed reasons stay in internal logs. For `401`, include a `WWW-Authenticate` challenge matching the published HMAC scheme; do not accidentally return `Bearer` on HMAC-only endpoints.

**Do not change `401` to `403`** just because the client used to use the old key: `403` is for authenticated requests lacking permissions. A revoked key can no longer authenticate an identity.

## 17. Observability: Measuring Success by What Is Verified

Useful rotation indicators:

| Signal | Illustrative Metric/Event | Operational Question |
|---|---|---|
| Total attempts by outcome | `hmac_auth_attempts_total` | Is overall traffic disrupted? |
| Successful auth after rotation | Audit `hmac.auth.success` with verified key version | Are partners genuinely using the new key? |
| Invalid signature | `reason=mac_mismatch` | Is the SDK, canonical bytes, or new secret broken? |
| Old key blocked | `reason=key_unusable` / `key_retired` | Is the cutoff enforced? |
| Timestamp/nonce | `timestamp_invalid` / `nonce_replay` | Are client retries/clocks misbehaving? |
| Registry/nonce store errors | `hmac_auth_dependency_errors_total` | Is availability impacting auth? |
| Latency | `hmac_auth_verification_seconds` | Does the new key lookup raise p95/p99? |
| Policy propagation | `policy_version` in audit, config status | Have all nodes applied the cutoff? |

**Never place raw key IDs, nonces, request IDs, trace IDs, signatures, or thousands of partner client IDs into Prometheus labels.** High cardinality degrades metrics storage, and raw evidence exposes sensitive values.

For failed-MAC or unknown-key requests, `X-Key-Id` is only a **presented key ID**, not proof the client owns the secret. Do not trigger alerts claiming "Partner A is signing wrongly" based solely on a self-declared header; correlate verified traffic, secret provisioning, and support channels.

### 17.1. A Reference PromQL Query

```promql
sum by (service, environment, reason) (
  rate(hmac_auth_failures_total{
    environment="prod",
    reason=~"mac_mismatch|key_unusable|key_retired"
  }[5m])
)
```

Metric names depend on your real Micrometer/exporter setup; verify series names on production monitoring before relying on them. This query measures only **failure rates**, not proof that all clients have switched to the new key. Track verified key-version adoption via controlled audits or dedicated reports.

### 17.2. Essential Alerts at Cutoff

At minimum, alert on: abnormal `401` spikes after activation/cutoff, backend failures reading key registry, nonce store errors, any instance still **accepting a revoked key**, or missing telemetry from a region. "Zero old-key errors observed" does not prove every ingress path blocks it: active probing is required.

## 18. Concise Runbook for On-Call Operators

| Phase | Owner | Activity | Success Signal |
|---|---|---|---|
| Plan | Security owner + integration owner | Inventory, risk review, UTC cutoff, notification | Approved change |
| Provision | Credential admin | Create key B distinct from A, register metadata, issue secret | No secret leak, valid audit |
| Activate | API/security platform | Enable verifying B on right ingress; A remains in overlap | Signed B request succeeds |
| Migrate | Client/SDK owner | Switch primary signer to B, test via gateway | Verified successes on B increase |
| Observe | On-call/SRE | Monitor auth failures, nonces, dependencies, routes | No unexplained anomalies |
| Cutoff | Security owner | Revoke A; invalidate caches/policies across all regions | Valid MAC A gets `401` |
| Verify | QA/SRE | Confirm A blocked, B passes, authz unchanged | E2E matrix PASS |
| Cleanup | Credential admin | Destroy old material per retention, close change | No legacy verify paths left |

### 18.1. If Key B Does Not Work

Diagnose **before editing**:

1. Is key B `ACTIVE` in the right registry/region?
2. Is the client using **secret B with key ID B**, or did it change the header while still signing with A?
3. Do canonical contract, body digest, path rewrites, and header forwarding match?
4. Are timestamp/nonce valid? Is the nonce store failing?
5. Are some pods stuck on stale caching/policy versions?

If **before cutoff and there is no compromise**, keep signer A within the approved window while fixing B's deployment. After cutoff, any rollback needs security assessment—do not re-enable revoked key A by default.

### 18.2. If Key A Still Authenticates After Cutoff

Treat this as a **critical control failure**, not a "helpful backward-compatibility feature." Isolate affected pods/regions, registry snapshots, caches, direct backend routes, and legacy verifiers. Block non-compliant acceptance, inspect side effects, escalate alerts per risk, and preserve configuration evidence of the bypass path.

## 19. Rotation Testing: Mandatory Cases

| # | Scenario | Expected Result | What to Assert |
|---|---|---|---|
| 1 | Key A `ACTIVE`, valid MAC A | Auth success | Principal A has right client/tenant |
| 2 | Key B `PREPARED`, valid MAC B | `401` | Not accepted before activation |
| 3 | B `ACTIVE`, valid MAC B, fresh nonce | Auth success | Principal/authorities unchanged |
| 4 | A `RETIRING`, before cutoff, valid MAC A | May succeed per policy | Controlled overlap |
| 5 | A exactly at cutoff (exclusive), valid MAC A | `401` | Blocked before business side effects |
| 6 | A `REVOKED`, valid MAC A, fresh timestamp | `401` | Revocation overrides MAC validity |
| 7 | Header `X-Key-Id=B` but signature signed with A | `401` | No fallback to A |
| 8 | Header `X-Key-Id=A` but signature signed with B | `401` | Do not try B |
| 9 | Unknown key ID | `401` | No default key, no key enumeration |
| 10 | Missing/empty/duplicate key ID | `401`/reject per parser contract | Never pick arbitrary first/last header |
| 11 | Valid HMAC B, expired timestamp | `401` | Do not skip freshness during migration |
| 12 | Valid HMAC B, already-used nonce | `401` | No duplicate side effects |
| 13 | MAC A first, MAC B second with same client nonce | Per replay scope contract; usually B blocked | Do not reset replay history on rotation |
| 14 | Two instances concurrently claim same nonce | At most one succeeds | Atomic store, no check-then-set |
| 15 | Key registry or nonce store unavailable | `503`/server failure, fail closed | No fallback to A |
| 16 | B authenticated but missing `ORDER_CREATE` | `403` | Authentication differs from authorization |
| 17 | B validly signed but accessing another tenant | `403/404` | No cross-tenant access |
| 18 | Client signs B across gateway path rewrite | Succeeds per canonical contract or rejects properly | Do not relax MAC |
| 19 | B not yet propagated to region B | Canary catches before full rollout | Do not open traffic erroneously |
| 20 | A `REVOKED` yet one node caches old state | Node rejects per consistency policy | No revocation bypass |
| 21 | Gateway/legacy direct backend still accepts A | Must not happen | E2E across all ingress paths |
| 22 | Pod restart/scale-up during overlap/cutoff | Policy consistent | Does not revert to stale config |
| 23 | Re-signed retry B with same business idempotency key | Valid HMAC, no duplicate business op | Idempotent side effects |
| 24 | Old token/credential appears in logs | Must not happen | Redaction and access control |

### 19.1. Policy Cutoff Unit Test

Define a test clock and two key versions. For simplicity, the snippet below uses `HmacKeyVersion` with a dummy `SecretKey`:

```java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;
import java.time.Instant;
import javax.crypto.spec.SecretKeySpec;
import org.junit.jupiter.api.Test;

class KeyRotationPolicyTest {
    static final Instant CUTOFF =
            Instant.parse("2026-12-05T00:00:00Z");

    @Test
    void retiringKeyStopsBeingAcceptedExactlyAtCutoff() {
        byte[] testBytes = new byte[32]; // Test fixture, not a real key
        var key = new HmacKeyVersion(
                "fulfillment-2026a",
                "partner-fulfillment",
                "tenant-b",
                "HmacSHA256",
                KeyLifecycle.RETIRING,
                Instant.parse("2026-01-01T00:00:00Z"),
                CUTOFF,
                new SecretKeySpec(testBytes, "HmacSHA256"));

        assertTrue(key.canVerifyAt(CUTOFF.minusNanos(1)));
        assertFalse(key.canVerifyAt(CUTOFF));
        assertFalse(key.canVerifyAt(CUTOFF.plusSeconds(1)));
    }

    @Test
    void revokedKeyIsRejectedEvenBeforeCutoff() {
        var key = new HmacKeyVersion(
                "fulfillment-2026a",
                "partner-fulfillment",
                "tenant-b",
                "HmacSHA256",
                KeyLifecycle.REVOKED,
                Instant.parse("2026-01-01T00:00:00Z"),
                CUTOFF,
                new SecretKeySpec(new byte[32], "HmacSHA256"));
        assertFalse(key.canVerifyAt(CUTOFF.minusSeconds(1)));
    }
}
```

The fixed test bytes above are **solely** for object instantiation in lifecycle unit tests—**never use them as operational shared secrets**. Policy tests do not cover full HMAC and nonce behavior; add real signer/verifier tests with distinct A/B keys and independent golden vectors.

### 19.2. MockMvc / WebTestClient

In Spring MVC, use `MockMvc` with real security filters:

```java
@SpringBootTest
@AutoConfigureMockMvc(addFilters = true)
class RotateSecretMvcTest {
    @Autowired MockMvc mockMvc;

    @Test
    void revokedKeyWithValidOldMacCannotCreateOrder() throws Exception {
        // Clock fixed AFTER cutoff; registry has key A REVOKED,
        // key B ACTIVE; nonce store fresh.
        SignedRequest request = testSigner.signWithKeyA(
                "POST", "/integrations/orders",
                "{\"orderId\":\"O-17\"}", "nonce-test-001");

        mockMvc.perform(post("/integrations/orders")
                .headers(request.headers())
                .content(request.body()))
            .andExpect(status().isUnauthorized());

        // Assert spy/repository: no order created, no principal.
    }
}
```

`SignedRequest`, `testSigner`, and registry/clock fixtures are test application code, not Spring APIs. You must sign **validly using key A stored in the test registry** to prove `401` comes from revocation rather than an invalid MAC. Then run a positive control with new key B to verify the security chain and canonical contract work.

In WebFlux, run `WebTestClient` through the real `SecurityWebFilterChain`; test blocking key A and accepting key B after cutoff, as well as nonce store timeouts. Reactive code must compose verification + nonce claim before handlers—never call `subscribe()` manually or `onErrorReturn(true)` on infrastructure errors.

### 19.3. Cross-Region and Gateway E2E

Do not test only a single backend instance. Send both sets of A/B signed requests through the gateway, every region, failover endpoints, and special routes. Transition A to `REVOKED` in the test environment and confirm no pod continues accepting MAC A after the policy effective threshold. Test both warm caches and freshly restarted nodes.

## 20. Operational Safety, Rollback, and Change-Closure Evidence

A rotation should only be marked complete when backed by **measurement and test evidence**:

| Evidence | What It Proves |
|---|---|
| Secret B issued through authorized workflow | Safe provisioning |
| Key B `ACTIVE` at all verification points | No activation/propagation gaps |
| Valid signed request B traverses gateway | SDK, canonical contract, and registry align |
| Valid MAC A rejected after cutoff | **Old key genuinely retired** |
| Unknown/wrong key IDs do not fall back | No key confusion |
| Cross-version replay/nonce tests pass | Rotation did not open replay gaps |
| Cross-tenant and missing-authority `403` intact | Rotation did not alter authorization |
| Registry/nonce store errors fail closed | No availability-driven bypasses |
| Audit/migration dashboards leak no secrets | Observable without exposing credentials |
| Old key material destroyed/archived per retention | Credential lifecycle closed |

**Conditional rollback:** before cutoff, during a planned rotation with no compromise, the client may keep using key A within the approved window while fixing key B bugs. After cutoff or when compromise is suspected, re-enabling A is a **new security change** requiring risk assessment and approval; halting the endpoint may be necessary rather than accepting an untrusted key.

Never treat a dashboard showing "error rate returned to 0" as proof of success without testing that key A is rejected. There may simply be zero A traffic or lost telemetry; also check alerts for scrape target down/no data.

### 20.1. Actions You Must Never Take on Errors

- Never copy shared secrets into logs or tickets for manual comparison.
- Never assign two secrets to one key ID and let the verifier try both.
- Never widen timestamp skew indefinitely or turn off the nonce store to reduce `401` errors.
- Never let a `REVOKED` key pass via a cached `Mac` object.
- Never downgrade all 401 responses to 200/anonymous with business permissions.
- Never clear active nonce markers simply because secrets changed.
- Never transmit key B over the same suspected-compromised channel during an emergency incident.
- Never trust Internet-originated `X-Client-Id` or `X-Verified-Client` headers as authentication proof.

## 21. Lab Exercise: Rotating Secrets for Two HMAC Clients

Lab setup:

- `GET /integrations/orders/{id}` requires `ORDER_READ`.
- `POST /integrations/orders` requires `ORDER_CREATE`.
- `partner-reporting` belongs to `tenant-a`, has only `ORDER_READ`, key `reporting-a` is `RETIRING`, and `reporting-b` is newly `ACTIVE`.
- `partner-fulfillment` belongs to `tenant-b`, has `ORDER_READ` and `ORDER_CREATE`, keys `fulfillment-a` and `fulfillment-b`.

Execute in sequence:

1. **Specify the canonical request** protecting method, raw URI/query, key ID, timestamp, nonce, signed headers, and body digest using HMAC-SHA-256.
2. **Build a test key registry** supporting `PREPARED`/`ACTIVE`/`RETIRING`/`REVOKED`, effective windows, client/tenant, and two independent secrets per version.
3. **Implement the verifier** selecting one exact key ID, checking policy before MAC, comparing via `MessageDigest.isEqual`, and atomically claiming nonces.
4. **Generate two independently verified sets of golden vectors** A/B; test modifying `X-Key-Id` post-signing while keeping the old MAC returns `401`.
5. **Simulate planned rotation**: activate B; allow brief overlap for A; switch signer to B; verify traffic; cut off A.
6. **Use `Clock.fixed`** right before/at/after cutoff; assert key A is rejected and key B succeeds with fresh nonces.
7. **Test cross-key replay** scoped by client; prevent claiming the same nonce twice outside the contract.
8. **Run MockMvc/WebTestClient** with real security chains; `partner-reporting` must not execute `ORDER_CREATE` even when validly signed with key B.
9. **Simulate stale cache and failover**: one node retains stale A metadata and must reject or fail closed per the revocation consistency policy.
10. **Run E2E gateway tests** with URI/header rewrites and H1/H2 if supported; fix canonical mismatches without bypassing authentication.
11. **Simulate emergency**: mark secret A compromised, revoke immediately, close bypass paths, and provision B over a protected channel.
12. **Write the rotation change record**: owner, cutoff, rollback policy, alerts, E2E evidence, and cleanup.

### Self-Check Questions

**1. Is changing the Key ID enough to say the secret has rotated?** No. A genuinely distinct new secret must be securely provisioned, the client must sign with it, and the server must accept that exact version.

**2. Why may the server accept two keys during overlap yet never try both for the same request?** Overlap allows **two distinct key IDs** to be valid temporarily. For any single request, the declared key ID selects one exact secret; fallback causes key confusion and invalidates cutoffs.

**3. Why must the key ID be signed inside the canonical request?** To prevent swapping the declared version while reusing an old MAC; binds the request to the key version per contract.

**4. If a MAC with the old secret is still valid after cutoff, what should the server do?** Reject authentication per lifecycle policy, typically `401`. Mathematical validity does not mean the key remains permitted.

**5. Can an old key cache be used when the registry briefly disconnects?** Only if the architecture/consistency policy guarantees revoked keys cannot be accepted and satisfies the threat model. If current policy cannot be verified, fail closed—especially during emergency rotation.

**6. Can rotating keys discard nonce history?** No, if the contract requires per-client uniqueness across versions. The nonce store provides replay protection independent of key rotation.

**7. If a client signs validly with the new key but lacks `ORDER_CREATE`, can it create an order?** No. Authentication succeeds, while authorization must deny, typically `403`.

**8. If `MAC_MISMATCH` increases after rotation, is the new secret definitely wrong?** No. Causes may include unsynchronized key ID/secret, client signing the wrong canonical path/query/body, gateway rewrites, or nonce/timestamp format errors.

**9. When secret compromise is suspected, should overlap be kept to preserve SLA?** Not by default. Prioritize risk assessment and containment; immediate revocation or halting the endpoint may be necessary.

**10. If zero requests arrive using key A for a week, is A proven rejected?** No. You must send a test request with a **valid MAC A** after cutoff across ingress paths and verify policy rejects it.

## 22. Key Takeaways

**Secret rotation is a stateful credential-lifecycle operation with deadlines and completion evidence.** Issuing a new secret is not the finish line; you must migrate signers, monitor adoption, block the old key at cutoff, invalidate caches/bypasses, and test both planned and emergency paths. Use **unique key IDs per secret version**, a trusted registry, and a single MAC verification path per request—never brute-force multiple secrets when a signature fails.

Rotation must preserve all HTTP HMAC authentication controls: canonical method/URI/signed headers/body, timestamp/nonce anti-replay, key status, proxy/gateway trust boundaries, and post-authentication **authorization/tenant policy**. When the key registry or nonce store is untrustworthy, **fail closed**—never open a path to reuse old secrets just to meet SLA. Conclude a rotation is successful only when **the new key works properly and the old key is proven rejected everywhere protection is required**.
