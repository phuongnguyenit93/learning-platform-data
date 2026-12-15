# Why rotation is needed

## 1. What problem does key rotation solve in HMAC HTTP authentication?

In an HTTP request authentication system using **HMAC with a shared secret**, a client signs a canonical request containing the method, URI, selected headers, and body or body digest. The server retrieves the client's exact secret to recompute the HMAC, checks the timestamp/nonce, and only then establishes the principal and performs authorization. Both sides know the **same secret**; therefore, anyone who obtains the secret can also generate new requests with a valid HMAC within that credential's scope.

**Key rotation** is the process of replacing the active credential/key material with **a new, independent secret**, gradually migrating clients and verifiers to the new key, and then ceasing to accept the old key according to an explicit policy and deadline.

```text
Before rotation:
    client merchant-42 --- HMAC(secret-A) ---> verifier accepts key-A

During migration:
    old client ----- key-A -------------------> verifier (A still permitted)
    new client ----- key-B -------------------> verifier (B ready)

After rotation:
    client merchant-42 --- HMAC(secret-B) ---> verifier accepts key-B
    any request using key-A ------------------> verifier REJECTS
```

The goal is **not** to make key A “safe” after it has been exposed, nor does it by itself improve the strength of HMAC-SHA256. Rotation primarily **limits how long a secret continues to hold value**, reduces the fallout from overly long-lived access, reduces operational risk from immutable credentials, and establishes a response path when compromise is detected.

The lesson **Why rotation is needed** belongs to the *Key rotation* chapter in the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module. The module scope covers signing/verifying HTTP requests with HMAC and canonical method/URI/header/body, replay protection via timestamp/nonce, secret/key lifecycle management, gateway/proxy testing, and distinguishing **authentication** from **authorization**. Therefore, the question “why?” cannot be answered merely with “to improve security”: we must explain **which risks decrease, which risks remain, which conditions make rotation actually effective, and how to prove it with tests**.

After this lesson, you will be able to:

- Analyze the consequences when an HMAC secret lives too long in SDKs, services, CI, configs, memory dumps, or backups.
- Distinguish **scheduled rotation**, **emergency rotation due to compromise**, **revocation**, **expiration**, **reprovisioning**, and **algorithm replacement**.
- Explain why credentials need a **key ID, owner, expiration, status**, and a version independent of the protocol version.
- Design an **overlap** window that avoids abrupt service disruption without extending the old secret's risk indefinitely.
- Prove that the verifier selects the secret by the **signed key ID**, rather than trying every secret or creating a principal from an unauthenticated identifier.
- Keep replay nonces, idempotency, and authorization **correct across rotation**, even when the key ID changes.
- Build a Java 17 lab and test golden HMAC vectors for two key versions, key revocation, and cross-key replay.
- Reason through trade-offs among migration duration, client count, gateway/secret manager dependencies, and incident recovery.

**Core thesis:** a rotation policy is meaningful only when the new key is independent, distributed securely, the old key stops being accepted on schedule, and the entire system preserves authentication/authorization boundaries. **Merely creating secret B while continuing to accept secret A forever does not meaningfully reduce the risk from A.**

## 2. Risks of a shared secret that never changes

### 2.1. What does secret exposure mean for HMAC?

HMAC-SHA256 is a **symmetric message authentication code**. If an attacker knows the shared secret, they can construct a canonical request themselves:

```http
POST /v1/transfers?currency=VND HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Client-Id: merchant-42
X-Key-Id: key-2026-a
X-Timestamp: 1790000015
X-Nonce: QEFCQ0RFRkdISUpLTE1OTw
X-Idempotency-Key: transfer-009
X-Signature: <base64url-hmac-tag>

{"transferId":"tr-009","amount":250000,"toAccount":"acct-7"}
```

If key A is still `ACTIVE` or still verified during migration, an attacker holding key A can **sign a brand-new request with a fresh timestamp, fresh nonce, and valid HMAC**. Timestamp/nonce only block **replay of an old request**, not the creation of new requests once the attacker knows the secret.

This also explains why HMAC **does not provide non-repudiation like an asymmetric digital signature**: both client and server hold the same secret. Audit data remains important, but HMAC itself does not uniquely identify which party generated the tag.

### 2.2. Places where a secret can be exposed

| Risk source | Example | Consequence if key is not rotated |
| --- | --- | --- |
| **CI/CD and build artifacts** | Environment variables, pipeline logs, misconfigurations | Old secret remains usable long after the build ends |
| **Source/config repositories** | Secret committed in `.env`/YAML, pull requests | Copies remain in git history/clones |
| **Runtime memory/diagnostics** | Heap dumps, crash reports, debug endpoints | Active credentials can be extracted |
| **Backups/snapshots** | Raw secrets in DB snapshots or decryptable backups | Key exposed from long-lived archives |
| **Client infrastructure** | Compromised merchant server | Attacker forges signatures on the client's behalf |
| **Internal access** | Staff/vendors with overly broad secret read access | Access remains useful after the engagement ends |
| **Credential provisioning** | Secret re-sent over an insecure channel | Confidentiality cannot be restored just by renaming the key ID |
| **Staff/system transitions** | Legacy SDKs, vendors, or gateways | Old key keeps an unmanaged trust path open |
| **Lack of inventory** | One secret shared across environments/clients | Unclear where revocation is needed |

**Rotation does not replace secret management.** If secret B continues to be logged just like secret A, the system merely swaps one exposed secret for another secret that will also be exposed. It must be paired with: least privilege, a secret manager, encrypted storage/backups, redaction, secure provisioning, and access reviews.

### 2.3. The longer a key lives, the larger its exposure history

If a shared secret exists for many years:

- An old incident may have exposed the secret without detection.
- Previously authorized staff or systems may still retain copies.
- Old backups may contain a key that is still valid right now.
- It becomes hard to know for certain which systems are still using the key.
- When emergency revocation is needed, there is no tested client rollover process.

Scheduled rotation **does not prove** every old copy has been deleted everywhere, but it renders those copies **unable to authenticate once the old key is genuinely revoked**. That is the critical benefit of a lifecycle with an end point.

## 3. Which risks does rotation reduce, and which does it not?

### 3.1. Four primary security/operational benefits

**Benefit 1 — Bounds the useful lifetime of an exposed credential.**

Suppose an attacker obtains key A on day 20. If the system accepts key A forever, the attacker can sign new requests indefinitely until the key is discovered/revoked. If key A is revoked on day 30 as part of a genuinely completed rotation, the window to abuse key A ends at that point (aside from other side effects/tokens/trust paths). **What decreases is the usable lifetime of the key**, not the probability that the key was already exposed.

**Benefit 2 — Planned transitions instead of a “big bang” during an incident.**

A system that already has dual key IDs, key provisioning, overlap window policy, and failover tests can issue key B, migrate clients, and revoke A using a familiar procedure. When a compromise occurs, execution can be faster and less error-prone than designing rotation for the first time during a crisis.

**Benefit 3 — Tightening privileges and credential lifecycles.**

Rotation creates a checkpoint to inventory owners, environments, granted scopes, client status, expiration dates, and backups. When combined with **per-client/per-environment/per-purpose credentials**, the impact of an exposed key is bounded to that principal and its corresponding privileges. **Rotating a single shared key used by all clients still leaves a massive blast radius**.

**Benefit 4 — Migrating off legacy storage or procedures.**

When migrating secret managers/KMS, changing provisioning flows, removing keys from legacy configs, or changing operations teams, rotation lets you issue a new key via the current trust path and sever the old path. This supports hygiene and auditing, though it does not automatically prove every old copy has been erased.

### 3.2. What rotation does NOT solve on its own

| Issue | Why rotation is not enough | Additional controls |
| --- | --- | --- |
| Secret B is also leaked | Old logging/provisioning bug still exists | Redaction, secrets manager, IAM, client hardening |
| Attacker already charged before key A was revoked | Committed side effects do not auto-reverse | Incident response, ledger/reconciliation |
| Nonce store is lost | Signed requests can still be replayed while that key remains valid | Durable atomic nonce store / fail-closed |
| Signature canonicalization omits resource | Requests can tamper with unsigned fields | Signed component contract, security tests |
| Client has valid HMAC but lacks permission | The key only proves credential possession | Authorization by principal/action/resource |
| A client accidentally reuses an idempotency key for a different intent | HMAC does not by itself distinguish business intent | Stable operation fingerprint, idempotency policy |
| Key A remains accepted in an infinite overlap | Old secret is never truly invalidated | Deadline + verified retirement/revocation |
| Shared secret used across hundreds of clients | Key leak affects every client | Per-client keys, tenant isolation, limited scopes |
| KMS/credential store outage | Cannot look up secret or decrypt | HA, cache policy, tested DR/reprovision |
| Attacker has runtime access to a valid verifier | Secret rotation does not remove runtime privileges | Workload identity, authorization, access review |

**Common failure:** a team measures “number of new secrets generated” and concludes rotation works, while the verifier keeps A in `accept=true` mode, the SDK still sends A, and the server does not monitor traffic by key ID.

### 3.3. Rotation and revocation are not synonymous

- **Rotation:** creating a new secret, shifting usage, and scheduling termination of the old key.
- **Revocation:** immediately or by policy rejecting a key that is no longer permitted; can occur **without** a replacement key if a credential is compromised.
- **Expiration:** a key automatically expires after `expiresAt`; verifiers must enforce it on every node.
- **Reprovisioning:** distributing a new credential to the client over an authenticated/authorized channel.
- **Cryptographic algorithm migration:** replacing HMAC-SHA256 with a new primitive or protocol; requires its own contract/version and evaluation, not just swapping raw keys.

An exposure of key A **should not** keep A active for days just for a smooth client cutover if attacker risk is high. For confirmed compromises, you typically must **prioritize revoking A rapidly**, accepting controlled disruption and reprovisioning customers. Overlap suits **scheduled rotation with no signs of secret exposure**, not a safety exception for compromised keys.

## 4. When is rotation needed?

### 4.1. Scheduled rotation and event-driven rotation

| Trigger | Example | Objective/action |
| --- | --- | --- |
| **Scheduled per policy** | At an interval chosen by the organization | Bound credential lifetime; rehearse migration |
| **Secret exposed or suspected exposed** | Logs/artifact/endpoint compromise | Revoke affected keys, issue new ones, investigate abuse |
| **Personnel/access changes** | Vendor/admin leaves the project | Review and replace credentials that had exposure |
| **System compromise** | Client host or secret manager compromise | Rotate affected scope after remediating the leak source |
| **Trust infrastructure migration** | Switching KMS/secret manager/gateway | Cut old distribution path and validate the new path |
| **Credential approaching expiry** | `expiresAt` approaching | Provision new key to avoid outage |
| **Blast-radius reduction** | Moving from global shared secret to per-client keys | Partition credentials and policies |
| **Security incident/policy update** | Old HMAC contract lacks sufficient signed fields | Usually requires **protocol migration**; rotation alone is insufficient |

There is no universal “every 30 days is secure” number for all systems. Choose the cadence based on **exposure**, where the secret is stored, distribution method, client update speed, number of credentials, compliance requirements, and emergency revocation capability.

For HMAC keys stored in relatively static client backends, lifetimes may be longer than short-lived tokens, but they should still have **expiration/revocation and a rotation runbook**. For high-exposure keys, consider shorter key lifetimes, workload identity, or alternative authentication mechanisms.

### 4.2. Post-compromise rotation must be treated as an incident

When key A is exposed:

1. **Assess scope**: environment, owner, key ID, IP/caller, API/action, and exposure duration.
2. **Stop the leak source** (e.g., logging bug, CI artifacts, compromised host). Issuing B while the leak remains open can expose B as well.
3. **Revoke or stop trusting A** promptly according to severity, even if clients have not upgraded yet.
4. **Issue B independently and randomly** via trusted provisioning; do not derive B from A via arbitrary transformations.
5. **Invalidate caches** and verify every gateway/region rejects A.
6. **Monitor/reconcile** requests/transactions that may have been signed with A.
7. **Establish recovery conditions** for disrupted clients without allowing fallback to A.
8. **Preserve evidence** and audit records per policy, without pasting the old secret into incident tickets.

Changing the key ID while keeping the **same raw secret** is not rotation of key material. Similarly, bumping `protocolVersion` from 1 to 2 while still using secret A may not stop an attacker who already holds A from forging requests, unless the protocol/key policy genuinely revokes A and changes the trust boundary.

## 5. Key lifecycle stages and why overlap is needed

### 5.1. Illustrative lifecycle

```mermaid
stateDiagram-v2
    [*] --> GENERATED: Generate independent secret B
    GENERATED --> PREPARED: Stored server-side, not yet accepting requests
    PREPARED --> ACTIVE: Client holds key B, server enables B
    ACTIVE --> VERIFY_ONLY: Scheduled replacement by C / client stops selecting B
    VERIFY_ONLY --> REVOKED: Deadline or incident
    ACTIVE --> REVOKED: Emergency compromise
    REVOKED --> RETIRED: End of retention/forensic policy
    RETIRED --> [*]
```

These states are a **lesson model**, not a mandatory standard. In particular, `VERIFY_ONLY` means **the server continues accepting valid HMAC requests using the old key during the transition phase**, while the client SDK is instructed **not to select this key to sign new requests**. The server cannot tell whether a client intentionally signed a new request using a key that is still verified; to block it completely, transition the key to `REVOKED` or let it expire.

| State | Client allowed to sign? | Server allowed to verify? | Meaning |
| --- | --- | --- | --- |
| `GENERATED` | Not yet | No | New key generated in trusted secret store |
| `PREPARED` | Not yet (or controlled provisioning) | No | Key distributed/prepared for rollout |
| `ACTIVE` | Yes | Yes | Key permitted for normal use |
| `VERIFY_ONLY` | SDK should stop selecting | Yes, until deadline | Controlled overlap period |
| `REVOKED` | No | **No** | Never grant principal even if MAC is valid |
| `RETIRED` | No | **No** | Material handled per retention/deletion policy |

Simpler designs are possible using `ACTIVE/REVOKED` plus `notBefore/expiresAt` and `preferredForSigning` metadata. What matters is **well-defined and tested behavior**, not the specific state names.

### 5.2. Why not disable A the instant B is enabled?

If a system has many merchant clients, each client has its own rollout cadence. Disabling A immediately can cause HMAC requests from un-reprovisioned clients to be rejected, causing an outage.

An overlap window allows:

```text
t0:    key A ACTIVE, key B GENERATED/PREPARED
t1:    key B ACTIVE, key A VERIFY_ONLY (server still verifies A)
t2:    client SDK primarily signs with B
t3:    confirm no legitimate A traffic remains; revoke A
t4:    clear old server key caches/backups per retention
```

However, the longer the overlap, **the longer key A remains usable by an attacker** if A was exposed. Trade-off:

\[
\text{risk reduction} \propto \text{actually ceasing to accept the old key}
\]

This is a conceptual relationship, **not** a quantitative probability. Quantifying risk requires a dedicated threat model and incident data. Designers must choose the deadline based on **client upgrade capacity and risk tolerance**, with a rollback plan that **never falls back to a compromised key**.

### 5.3. Why keep two key IDs instead of swapping the secret under one ID?

If a single `KeyId=merchant-42-key` holds raw secret A yesterday and B today:

- In-flight requests may have been signed with A while the verifier reads B.
- Gateway A's cache holds A while gateway B already holds B, causing intermittent failures.
- Audits struggle to tell which version a request used.
- Client and server can get out of sync with no explicit per-credential overlap.
- When revoking A, it is hard to distinguish an A signature from a B signature via metadata.

Use **immutable key IDs per material version**:

```text
merchant-42:
  key-2026-a -> secret-A (status VERIFY_ONLY, retirement deadline)
  key-2026-b -> secret-B (status ACTIVE)

Client sends a specific KeyId in the signed request.
Verifier looks up exact (environment, claimedClientId, keyId) and verifies.
```

**Never** use the same key ID for two raw secrets and “try A first, then B” on HMAC mismatch. Trying multiple secrets increases cost, creates timing differences, and hides provisioning/version bugs.

## 6. Good key rotation must be tied to ownership and scope

### 6.1. One shared secret across all clients: a structural weakness

Suppose every merchant uses the same secret `GLOBAL_HMAC_SECRET`. If any single merchant leaks the secret, an attacker could sign requests on behalf of **many** merchants if the server trusts a self-declared client ID. Rotating the entire secret only causes a widespread outage without fixing the flawed scope design.

A better design:

```text
credential identity = (environment, clientId, keyId)

prod / merchant-42 / key-2026-a -> secret-A42
prod / merchant-42 / key-2026-b -> secret-B42
prod / merchant-73 / key-2026-b -> secret-B73 (different, independent)
staging / merchant-42 / key-2026-b -> secret-S42 (different, independent)
```

A new key should be generated using a **CSPRNG** (e.g., 32 random bytes for HMAC-SHA256 in the lab), not derived from timestamps, user passwords, or `newKey = SHA256(oldKey)` as an ad-hoc rotation protocol. When key A is compromised, using an **independent** key B prevents an attacker holding A from deriving B.

### 6.2. Verified principal is not the self-claimed ClientId

A client may send:

```http
X-Client-Id: merchant-42
X-Key-Id: key-2026-b
X-Signature: <tag>
```

At parse time, these are only **untrusted lookup selectors**. The server must fetch the credential record from a trusted store, check `record.owner = claimed client ID`, the right environment, active/valid key state, and allowed algorithm before comparing the MAC. **Only after HMAC matches and freshness/replay policy passes** does the verifier grant `VerifiedPrincipal("merchant-42")`.

Never treat `X-Key-Id` as a role; never use key ID or client ID as proof of endpoint authorization. A credential belonging to the right client may still not be authorized to transfer funds from another client's account.

### 6.3. Why sign both KeyId and ClientId?

If key IDs are sent in headers but **omitted from the canonical signed input**, an attacker might try swapping selectors to cause **key confusion**, creating routing/identity inconsistencies between gateway and backend or exploiting raw secret reuse across two records.

This lesson's signing contract:

```text
x-client-id:merchant-42
x-key-id:key-2026-b
```

Key B's HMAC is computed over the **exact string containing key ID B**. Changing `KeyId` after signing causes a MAC mismatch (or credential lookup failure), producing no verified principal.

**Do not rely solely on signing KeyId to skip owner checks.** If the same raw key were accidentally copied into two tenants' credentials, an HMAC could match both if the party holding the raw key re-signed the client ID too. **Secret uniqueness/scope and owner mapping** must be protected from provisioning onward.

## 7. Reasoning about trade-offs and quantitative examples

### 7.1. Lifetime vs. overlap

An **illustrative-only** example:

```text
Day 01: issue key A
Day 20: attacker obtains A but remains undetected
Day 28: client begins receiving B, A remains VERIFY_ONLY
Day 30: A is REVOKED across all verifiers

Attacker holding A:
  From day 20 until A is actually rejected: risk of forged signatures.
  After A is completely rejected: can no longer sign valid new requests with A.

If A is never revoked:
  No policy-driven termination point exists for A's validity.
```

This is not a guarantee that an attacker only causes ten days of damage: transaction consequences, credential forwarding, wrongly granted permissions, or secondary tokens may persist longer. Rotation cuts off **the ability to use secret A** per policy, not automatically undo side effects.

### 7.2. Design decisions to negotiate

| Question | If too loose | If too tight | How to balance |
| --- | --- | --- | --- |
| Rotation cadence | Secret lives too long, unknown exposure drags on | Constant client updates, more coordination failures | Threat model, blast radius, automation |
| Overlap duration | Old key stays effective too long | Slow-upgrading clients suffer outage | Telemetry, grace deadline, incident severity |
| Credential state cache TTL | Revoked key still accepted at gateway | Store lookup latency/availability spikes | Push invalidation, revocation SLA, bounded cache |
| Number of active key versions | Harder to track candidates, wider exposure | Lack of rollout flexibility for clients | 1 preferred + 1 legacy with clear expiry |
| Backup retention | Revoked secret still usable if backup leaks | Loss of DR/forensic capability | Encrypted backup + current revocation authority |
| Logging | Unclear which clients still use A | Risks leaking tenant/secret/signature | Filtered Key ID/status metrics, never log secrets |
| Client retry | Improperly reuses old nonce/old key | Retries blocked despite harmless network failure | New nonce/time/HMAC; stable idempotency key |
| Emergency revoke | Slow to cut attacker off from system | Outage for un-reprovisioned clients | Incident playbook, prioritized revoke + recovery |

### 7.3. Metrics proving rotation is truly complete

Do not measure only “key B was issued”. Track:

- Ratio of **authenticated HMAC requests** by key ID `A` vs `B`, with bounded cardinality and access control.
- Count of clients still using A and the timestamp of the last request **successfully verified with A**.
- Count of verifiers/regions showing A's status as `REVOKED` with invalidated key-state caches.
- Post-rollout HMAC mismatch/freshness/replay rejections to catch misconfigured SDKs/clients.
- Time from **compromise detection until every verifier rejects** the affected key.
- Rate of successful restore/DR drills without reactivating old keys.
- Zero duplicate business side effects caused by retry/nonce/idempotency across key changes.

A rotation is considered complete only when **A is rejected on every verification path** and telemetry/negative tests verify it, not when B exists in the database.

## 8. The HTTP-HMAC-ROTATION-V1 contract and two golden vectors

This lesson defines the **`HTTP-HMAC-ROTATION-V1`** protocol to illustrate key rotation at the byte level. It is a **lab contract**, not a universal default HTTP HMAC standard across all products.

### 8.1. Request and signed components

```http
POST /v1/transfers?currency=VND HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Client-Id: merchant-42
X-Key-Id: key-2026-b
X-Timestamp: 1790000015
X-Nonce: QEFCQ0RFRkdISUpLTE1OTw
X-Idempotency-Key: transfer-009
X-Signature: o1cOFqHXA64uf35LeT511owiW9CpttShIPzU6w3CQAU

{"transferId":"tr-009","amount":250000,"toAccount":"acct-7"}
```

Contract rules:

1. Method `POST`, raw path `/v1/transfers`, raw query `currency=VND`, and trusted external authority `api.example.test` are the signed components.
2. Headers `Content-Type`, `X-Client-Id`, `X-Key-Id`, `X-Timestamp`, `X-Nonce`, `X-Idempotency-Key`, and `X-Signature` each occur exactly once. The HTTP adapter **rejects case-insensitive duplicates before coalescing**.
3. Signed header names are canonical lowercase ASCII; **values** of client ID, key ID, and nonce preserve case. Do not silently `trim()` CR/LF or Unicode lookalikes to “fix” input.
4. `Content-Type` is exact `application/json`, timestamp is canonical Unix epoch seconds, nonce is 16 raw bytes Base64url no-padding (22 chars); idempotency key follows the API's grammar.
5. Body digest is lowercase hex SHA-256 of the **exact body bytes**; do not re-parse/re-serialize JSON after signing.
6. HMAC-SHA256 produces **32 raw bytes**, Base64url no-padding encoded as **43 characters**. `X-Signature` is an output and is **not inside the canonical input**.
7. Canonical request consists of **12 lines** joined by LF byte `0x0A`, UTF-8, **no trailing LF**; domain prefix `HTTP-HMAC-ROTATION-V1`.
8. `X-Client-Id` and `X-Key-Id` **are signed**. They are only lookup selectors and do not become a principal before MAC, freshness, and nonce claim succeed.
9. Credential policy specifies owner/environment/key ID/state/algorithm/not-before/expiry. If the MAC fails, **do not try another secret**.
10. Authentication does not grant resource permissions: business authorization and idempotency execute after establishing the verified principal.

### 8.2. Exact 12-line canonical request for key B

```text
HTTP-HMAC-ROTATION-V1
POST
/v1/transfers
currency=VND
authority:api.example.test
content-type:application/json
x-client-id:merchant-42
x-key-id:key-2026-b
x-timestamp:1790000015
x-nonce:QEFCQ0RFRkdISUpLTE1OTw
x-idempotency-key:transfer-009
3904289662ef7c7991a3463e7e771d6b16941fb047c15385befdc3d77d316971
```

The string is **304 UTF-8 bytes**, with no trailing LF. The final line is the SHA-256 hex of the 60-byte JSON body:

```json
{"transferId":"tr-009","amount":250000,"toAccount":"acct-7"}
```

When testing key A, change only the `x-key-id:key-2026-a` line and keep the rest. Using the same nonce across the two **golden cryptographic fixtures** is for comparing inputs; it does **not** mean a real client may use a nonce twice.

### 8.3. Independent golden vectors for secret A and secret B

```text
Key A ID: key-2026-a
Key A raw bytes hex (00..1f):
000102030405060708090a0b0c0d0e0f101112131415161718191a1b1c1d1e1f

Key B ID: key-2026-b
Key B raw bytes hex (20..3f):
202122232425262728292a2b2c2d2e2f303132333435363738393a3b3c3d3e3f

Nonce raw bytes hex (40..4f):
404142434445464748494a4b4c4d4e4f
Nonce Base64url no padding:
QEFCQ0RFRkdISUpLTE1OTw

Body SHA-256 hex:
3904289662ef7c7991a3463e7e771d6b16941fb047c15385befdc3d77d316971

Both canonical requests: 12 lines, 304 bytes UTF-8, LF, no final LF

A, HMAC raw hex:
1f357be84b31bb23efab1e1dc15c471af22b0a5d2658f110e51a3b123ac8fb94
A, Base64url tag:
HzV76EsxuyPvqx4dwVxHGvIrCl0mWPEQ5Ro7EjrI-5Q

B, HMAC raw hex:
a3570e16a1d703ae2e7f7e4b793e75d68c225bd0a9b6d4a120fcd4eb0dc24005
B, Base64url tag:
o1cOFqHXA64uf35LeT511owiW9CpttShIPzU6w3CQAU
```

These tags were computed **independently** using SHA-256/HMAC-SHA256 on the exact canonical input, rather than merely round-tripping `sign()` → `verify()` within one implementation. Golden vectors help catch signers/verifiers that forget to sign `KeyId` or pick the wrong raw key.

**Use these public fixtures only in tests.** Production generates every new key via CSPRNG and a fresh HTTP nonce for every attempt. If you run both A and B requests against the **same replay store** with the same nonce and principal, the second request **must be rejected**, even though both HMACs are mathematically valid. When testing golden tags in isolation, skip the nonce claim.

### 8.4. Distinguishing signed KeyId from verified principal

```text
ClientId = merchant-42             (unauthenticated lookup selector)
KeyId    = key-2026-b               (unauthenticated lookup selector)

Trusted server credential lookup:
  (environment, merchant-42, key-2026-b)
  -> owner merchant-42, algorithm HmacSHA256, status ACTIVE, secret B

Valid HMAC + signed timestamp + atomic nonce claim:
  -> VerifiedPrincipal("merchant-42")

Business authorization:
  -> Is merchant-42 permitted to transfer funds from account X?
```

Signing `KeyId` ensures an attacker cannot swap the selector on the wire while keeping the old tag. However, it **does not** replace checking owner, environment, allowed algorithm, key status, or resource authorization.

## 9. Java 17: signer/verifier using a single key by ID

The `RotationHmacV1` class below demonstrates the sequence **exact credential lookup → key policy → HMAC → timestamp → atomic nonce claim → verified principal**, with no “try-all keys” path.

### 9.1. Class RotationHmacV1

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.time.Clock;
import java.util.Base64;
import java.util.HexFormat;
import java.util.Optional;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class RotationHmacV1 {
    private static final String CONTEXT = "HTTP-HMAC-ROTATION-V1";
    private static final String HMAC_ALGORITHM = "HmacSHA256";
    private static final long PAST_SECONDS = 300L;
    private static final long FUTURE_SECONDS = 30L;
    private static final long NONCE_MARGIN_SECONDS = 60L;

    public enum KeyState {
        PREPARED, ACTIVE, VERIFY_ONLY, REVOKED
    }

    public record Request(
        String method, String rawPath, String rawQuery,
        String trustedAuthority, String contentType,
        String clientId, String keyId,
        String timestamp, String nonce, String idempotencyKey,
        byte[] exactBody
    ) {
        public Request {
            if (exactBody == null) {
                throw new IllegalArgumentException("Body required");
            }
            exactBody = exactBody.clone();
        }

        @Override
        public byte[] exactBody() {
            return exactBody.clone();
        }
    }

    public record Credential(
        String ownerClientId, String keyId,
        KeyState state, String algorithm,
        long notBefore, long expiresAt, byte[] sharedSecret
    ) {
        public Credential {
            if (sharedSecret == null) {
                throw new IllegalArgumentException("Secret missing");
            }
            sharedSecret = sharedSecret.clone();
        }

        @Override
        public byte[] sharedSecret() {
            return sharedSecret.clone();
        }

        @Override
        public String toString() {
            return "Credential[redacted]";
        }
    }

    public record VerifiedPrincipal(
        String clientId, String verifiedKeyId
    ) {}

    public interface CredentialStore {
        // Caller-provided IDs are only selectors until MAC verifies.
        Optional<Credential> find(
            String environment, String claimedClientId,
            String claimedKeyId);
    }

    public interface NonceStore {
        // Shared, atomic insert-if-absent with expiry.
        // Failure or unknown result MUST fail closed.
        boolean claim(
            String environment, String verifiedClientId,
            byte[] rawNonce, long expiresAtEpochSeconds);
    }

    private RotationHmacV1() {}

    private static void validate(Request r) {
        if (r == null
                || !"POST".equals(r.method())
                || !"/v1/transfers".equals(r.rawPath())
                || !"currency=VND".equals(r.rawQuery())
                || !"api.example.test".equals(r.trustedAuthority())
                || !"application/json".equals(r.contentType())
                || r.exactBody().length > 1_048_576
                || r.clientId() == null
                || !r.clientId().matches("[A-Za-z0-9._-]{1,64}")
                || r.keyId() == null
                || !r.keyId().matches("[A-Za-z0-9._-]{1,64}")
                || r.idempotencyKey() == null
                || !r.idempotencyKey().matches("[A-Za-z0-9._-]{8,64}")
                || r.timestamp() == null
                || !r.timestamp().matches("[1-9][0-9]{0,18}")) {
            throw new IllegalArgumentException(
                "Malformed or unsupported signed components");
        }

        try {
            Long.parseLong(r.timestamp());
        } catch (NumberFormatException invalid) {
            throw new IllegalArgumentException(
                "Timestamp overflow", invalid);
        }
        strictDecode(r.nonce(), 22, 16, "nonce");
    }

    public static byte[] strictDecode(
            String encoded, int encodedLength,
            int rawLength, String field) {
        if (encoded == null || encoded.length() != encodedLength
                || !encoded.matches("[A-Za-z0-9_-]+")) {
            throw new IllegalArgumentException(
                "Invalid " + field + " encoding");
        }
        final byte[] raw;
        try {
            raw = Base64.getUrlDecoder().decode(encoded);
        } catch (IllegalArgumentException invalid) {
            throw new IllegalArgumentException(
                "Malformed " + field, invalid);
        }

        String recoded = Base64.getUrlEncoder().withoutPadding()
            .encodeToString(raw);
        if (raw.length != rawLength || !recoded.equals(encoded)) {
            throw new IllegalArgumentException(
                "Noncanonical " + field);
        }
        return raw;
    }

    private static String bodySha256(Request r)
            throws GeneralSecurityException {
        byte[] digest = MessageDigest.getInstance("SHA-256")
            .digest(r.exactBody());
        return HexFormat.of().formatHex(digest);
    }

    public static byte[] canonicalBytes(Request r)
            throws GeneralSecurityException {
        validate(r);
        String canonical = String.join("\n",
            CONTEXT,
            r.method(),
            r.rawPath(),
            r.rawQuery(),
            "authority:" + r.trustedAuthority(),
            "content-type:" + r.contentType(),
            "x-client-id:" + r.clientId(),
            "x-key-id:" + r.keyId(),
            "x-timestamp:" + r.timestamp(),
            "x-nonce:" + r.nonce(),
            "x-idempotency-key:" + r.idempotencyKey(),
            bodySha256(r)
        );
        return canonical.getBytes(StandardCharsets.UTF_8);
    }

    private static byte[] computeMac(byte[] secret, byte[] canonical)
            throws GeneralSecurityException {
        if (secret == null || secret.length < 32) {
            throw new IllegalStateException(
                "HMAC credential secret weak or missing");
        }
        Mac mac = Mac.getInstance(HMAC_ALGORITHM);
        mac.init(new SecretKeySpec(secret, HMAC_ALGORITHM));
        return mac.doFinal(canonical);
    }

    // Lab only: production SDK chooses current ACTIVE credential
    // and fetches secret from protected provisioning/config.
    public static String signForTest(
            Request request, byte[] rawSecret)
            throws GeneralSecurityException {
        byte[] tag = computeMac(
            rawSecret, canonicalBytes(request));
        return Base64.getUrlEncoder().withoutPadding()
            .encodeToString(tag);
    }

    public static Optional<VerifiedPrincipal> verify(
            Request request, String signature,
            String environment, CredentialStore credentials,
            NonceStore nonceStore, Clock trustedClock
    ) throws GeneralSecurityException {
        byte[] canonical = canonicalBytes(request);
        byte[] supplied = strictDecode(
            signature, 43, 32, "signature");

        Optional<Credential> found = credentials.find(
            environment, request.clientId(), request.keyId());
        if (found.isEmpty()) return Optional.empty();

        Credential c = found.get();
        long now = trustedClock.instant().getEpochSecond();

        // VERIFY_ONLY is still accepted during planned overlap.
        // PREPARED and REVOKED never grant authentication.
        boolean mayVerify =
            c.state() == KeyState.ACTIVE
            || c.state() == KeyState.VERIFY_ONLY;

        if (!mayVerify
                || !request.clientId().equals(c.ownerClientId())
                || !request.keyId().equals(c.keyId())
                || !HMAC_ALGORITHM.equals(c.algorithm())
                || now < c.notBefore()
                || now >= c.expiresAt()) {
            return Optional.empty();
        }

        byte[] expected = computeMac(
            c.sharedSecret(), canonical);
        if (!MessageDigest.isEqual(expected, supplied)) {
            return Optional.empty();
        }

        long signedTs = Long.parseLong(request.timestamp());
        final long oldest, newest, nonceExpiresAt;
        try {
            oldest = Math.subtractExact(now, PAST_SECONDS);
            newest = Math.addExact(now, FUTURE_SECONDS);
            nonceExpiresAt = Math.addExact(
                signedTs, PAST_SECONDS + NONCE_MARGIN_SECONDS);
        } catch (ArithmeticException overflow) {
            throw new IllegalStateException(
                "Unsafe server time arithmetic", overflow);
        }
        if (signedTs < oldest || signedTs > newest) {
            return Optional.empty();
        }

        byte[] nonceBytes = strictDecode(
            request.nonce(), 22, 16, "nonce");

        // Anti-replay namespace excludes keyId: client
        // rotation must not reset the used-nonce history.
        if (!nonceStore.claim(
                environment, c.ownerClientId(),
                nonceBytes, nonceExpiresAt)) {
            return Optional.empty();
        }

        // Authentication only. Resource authorization is separate.
        return Optional.of(new VerifiedPrincipal(
            c.ownerClientId(), c.keyId()));
    }
}
```

### 9.2. Which parts are lab assumptions?

`Request` is a set of semantic fields already validated by an HTTP adapter. Therefore this code **does not** detect duplicate headers if a gateway/framework coalesced them beforehand. Production must reject duplicate signed headers, CRLF/obs-fold, invalid whitespace, oversized requests, and signer/verifier URI/body disagreement.

The adapter must protect the external authority/raw path/query and avoid trusting caller-sent `X-Forwarded-Host`, `X-Original-URI`, or `X-Verified-Client`. If the gateway verifies first, the principal must be forwarded over a trusted internal channel; disallow direct-backend bypass. HTTP/1.1, HTTP/2, and HTTP/3 must agree on the same canonical components per contract.

A real `CredentialStore` needs authoritative state + cache invalidation/propagation upon revocation. A real `NonceStore` needs atomicity over **shared** storage and full TTL; never replace it with a per-process cache. Never catch JCA/KMS/store errors to let a request pass.

A fresh `Mac` instance is created per verification; never share a mutable singleton `Mac` across threads. Raw tags are compared with `MessageDigest.isEqual`, though this **does not** mean the entire HTTP authn pipeline is constant-time.

### 9.3. Why not “try A then B” when the signature fails?

Wrong pseudocode:

```text
for each secret in allServerSecrets:
    if HMAC(secret, canonicalRequest) == submittedTag:
        return verified
```

This scales cost with the number of keys, opens a DoS surface, risks mistakenly accepting a revoked key, hides provisioning bugs, and causes **owner/key confusion** if a secret is duplicated across records.

**Correct:** look up one credential by `(environment, claimedClientId, claimedKeyId)` from the trusted store, verify owner/status/algorithm/time, and verify that exact secret. If the MAC fails, **reject**; do not fall back to rescue a misconfigured client. Key IDs should be immutable per raw material version.

## 10. Java 17: golden vectors, overlap, revocation, and cross-key replay

### 10.1. Atomic nonce store within a single process

To test rotation without requiring a real Redis/DB, the lab uses `ConcurrentHashMap.compute`. This is only an **in-JVM test double**; it does not guarantee at-most-once across two gateways holding separate maps or across restarts/failovers that lose state.

```java
import java.time.Clock;
import java.util.Base64;
import java.util.concurrent.ConcurrentHashMap;

public final class RotationInMemoryNonceStoreV1
        implements RotationHmacV1.NonceStore {
    private record ReplayKey(
        String environment,
        String verifiedClientId,
        String canonicalNonce) {}

    private final Clock clock;
    private final ConcurrentHashMap<ReplayKey, Long> expires =
        new ConcurrentHashMap<>();

    public RotationInMemoryNonceStoreV1(Clock clock) {
        this.clock = clock;
    }

    @Override
    public boolean claim(
            String environment, String verifiedClientId,
            byte[] rawNonce, long expiresAtEpochSeconds) {
        long now = clock.instant().getEpochSecond();
        if (environment == null || environment.isEmpty()
                || verifiedClientId == null
                || verifiedClientId.isEmpty()
                || rawNonce == null || rawNonce.length != 16
                || expiresAtEpochSeconds <= now) {
            throw new IllegalStateException(
                "Invalid nonce claim/expiry");
        }

        ReplayKey key = new ReplayKey(
            environment,
            verifiedClientId,
            Base64.getUrlEncoder().withoutPadding()
                .encodeToString(rawNonce));

        final boolean[] claimed = {false};
        expires.compute(key, (k, currentExpiry) -> {
            if (currentExpiry == null || currentExpiry <= now) {
                claimed[0] = true;
                return expiresAtEpochSeconds;
            }
            return currentExpiry;
        });
        return claimed[0];
    }
}
```

Because `ReplayKey` **excludes the key ID**, a request using A that claimed nonce N will cause a request re-signed with B using N to be rejected. This differs from `CredentialStore`: credential lookup **includes** key ID to select a specific raw secret, whereas replay protection is scoped by verified principal.

With production Redis, implement an atomic conditional write bundled with TTL in one operation, such as `SET key value NX PX ttlMs`, and specify the consistency/failover policy. Never run `EXISTS` followed by a separate `SET`, and never fail-open on storage timeout or unknown outcome.

### 10.2. Class RotationChecksV1

A deterministic test suite using `Clock.fixed`, public keys/nonces from the golden vector, verifying **key A is accepted while VERIFY_ONLY but rejected immediately once REVOKED**. Production also needs tests across the actual HTTP gateway and distributed replay store.

```java
import java.nio.charset.StandardCharsets;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.HexFormat;
import java.util.Optional;
import java.util.concurrent.atomic.AtomicInteger;

public final class RotationChecksV1 {
    private static final Clock NOW = Clock.fixed(
        Instant.ofEpochSecond(1790000000L), ZoneOffset.UTC);

    private static final String TAG_A =
        "HzV76EsxuyPvqx4dwVxHGvIrCl0mWPEQ5Ro7EjrI-5Q";
    private static final String TAG_B =
        "o1cOFqHXA64uf35LeT511owiW9CpttShIPzU6w3CQAU";

    private static byte[] secretA() {
        return HexFormat.of().parseHex(
            "000102030405060708090a0b0c0d0e0f"
          + "101112131415161718191a1b1c1d1e1f");
    }

    private static byte[] secretB() {
        return HexFormat.of().parseHex(
            "202122232425262728292a2b2c2d2e2f"
          + "303132333435363738393a3b3c3d3e3f");
    }

    private static RotationHmacV1.Request request(
            String keyId) {
        return new RotationHmacV1.Request(
            "POST", "/v1/transfers", "currency=VND",
            "api.example.test", "application/json",
            "merchant-42", keyId, "1790000015",
            "QEFCQ0RFRkdISUpLTE1OTw", "transfer-009",
            "{\"transferId\":\"tr-009\",\"amount\":250000,"
          + "\"toAccount\":\"acct-7\"}"
                .getBytes(StandardCharsets.UTF_8)
        );
    }

    private static RotationHmacV1.Credential credential(
            String keyId, RotationHmacV1.KeyState state) {
        return new RotationHmacV1.Credential(
            "merchant-42", keyId, state,
            "HmacSHA256", 1789990000L, 1790100000L,
            keyId.endsWith("-a") ? secretA() : secretB()
        );
    }

    private static RotationHmacV1.CredentialStore credentials(
            RotationHmacV1.KeyState oldState) {
        return (env, clientId, keyId) -> {
            if (!"test".equals(env)
                    || !"merchant-42".equals(clientId)) {
                return Optional.empty();
            }
            if ("key-2026-a".equals(keyId)) {
                return Optional.of(
                    credential(keyId, oldState));
            }
            if ("key-2026-b".equals(keyId)) {
                return Optional.of(credential(
                    keyId, RotationHmacV1.KeyState.ACTIVE));
            }
            return Optional.empty();
        };
    }

    private static void check(boolean condition, String message) {
        if (!condition) throw new AssertionError(message);
    }

    public static void main(String[] args) throws Exception {
        var reqA = request("key-2026-a");
        var reqB = request("key-2026-b");

        // Independently computed golden vectors; no replay claim yet.
        check(RotationHmacV1.canonicalBytes(reqA).length == 304,
            "A canonical bytes");
        check(RotationHmacV1.canonicalBytes(reqB).length == 304,
            "B canonical bytes");
        check(TAG_A.equals(
            RotationHmacV1.signForTest(reqA, secretA())),
            "A golden tag mismatch");
        check(TAG_B.equals(
            RotationHmacV1.signForTest(reqB, secretB())),
            "B golden tag mismatch");

        var duringRotation = credentials(
            RotationHmacV1.KeyState.VERIFY_ONLY);

        // Two isolated stores ONLY to test each key's mathematical validity.
        check(RotationHmacV1.verify(
            reqA, TAG_A, "test", duringRotation,
            new RotationInMemoryNonceStoreV1(NOW), NOW).isPresent(),
            "A verify-only should verify during overlap");
        check(RotationHmacV1.verify(
            reqB, TAG_B, "test", duringRotation,
            new RotationInMemoryNonceStoreV1(NOW), NOW).isPresent(),
            "B active should verify");

        // Shared store + same nonce: cross-key replay must fail.
        var shared = new RotationInMemoryNonceStoreV1(NOW);
        check(RotationHmacV1.verify(
            reqA, TAG_A, "test", duringRotation,
            shared, NOW).isPresent(), "First nonce claim");
        check(RotationHmacV1.verify(
            reqB, TAG_B, "test", duringRotation,
            shared, NOW).isEmpty(), "Cross-key nonce reuse");

        // Math HMAC for A remains valid but credential A revoked.
        var afterRevoke = credentials(
            RotationHmacV1.KeyState.REVOKED);
        check(RotationHmacV1.verify(
            reqA, TAG_A, "test", afterRevoke,
            new RotationInMemoryNonceStoreV1(NOW), NOW).isEmpty(),
            "A revoked must fail");
        check(RotationHmacV1.verify(
            reqB, TAG_B, "test", afterRevoke,
            new RotationInMemoryNonceStoreV1(NOW), NOW).isPresent(),
            "B remains accepted after A revocation");

        // Key ID tampering: present B but retain A signature.
        check(RotationHmacV1.verify(
            reqB, TAG_A, "test", afterRevoke,
            new RotationInMemoryNonceStoreV1(NOW), NOW).isEmpty(),
            "KeyId must be part of signed input");

        // Bad MAC must not claim/poison nonce.
        AtomicInteger claimCalls = new AtomicInteger();
        RotationHmacV1.NonceStore spy =
            (env, client, nonce, expiry) -> {
                claimCalls.incrementAndGet();
                return true;
            };
        String tamperedSignature = "A" + TAG_B.substring(1);
        check(RotationHmacV1.verify(
            reqB, tamperedSignature, "test",
            afterRevoke, spy, NOW).isEmpty(),
            "Bad MAC rejected");
        check(claimCalls.get() == 0,
            "Bad MAC must not claim nonce");

        System.out.println(
            "Golden, overlap, revocation, replay checks OK");
    }
}
```

**Test limitations:** the two isolated nonce stores only prove the verification status of each key in the lab; **never** use that isolation in production. The cross-key test uses **a single shared store** to prove the nonce does not reset when key ID changes. `RotationInMemoryNonceStoreV1` is only atomic inside one JVM and does not test network partitions, multi-region, eviction, revoked-key propagation, or business transactions.

### 10.3. Additional tests required for a real system

- Use **two gateways/replicas** and a shared production-like replay store; send concurrent requests with the same nonce after changing KeyId.
- Inject Redis/KMS/credential store failures; requests must not pass when key state or nonce claim is unknown.
- Test cache invalidation: revoke A in the authoritative store, and every replica must reject A within the propagation SLA target; stale gateways **must not accept A**.
- Reprovision B and roll server secrets A→B replica by replica; verify there is no “try A if B mismatches” fallback.
- Alter `X-Key-Id`/`X-Client-Id` headers in raw HTTP after signing while keeping the tag; MAC rejects and business side effect count=0.
- Verify timestamp window boundaries, nonce TTL, and idempotency when the client retries with the **new key B**.

## 11. Key rotation must preserve replay, idempotency, and authorization

### 11.1. Replay namespace by principal, not by key ID

If a client already used `nonce=N` with key A, re-signing a request with B using **the same N** must not be treated as a fresh nonce under the lab policy:

```text
Attempt 1:
  client = merchant-42, key = A, nonce = N
  HMAC_A valid -> claim SUCCESS

Attempt 2:
  client = merchant-42, key = B, nonce = N
  HMAC_B valid -> claim DUPLICATE
```

Illustrative replay key:

```text
(environment, verifiedClientId, rawNonceBytes)
```

**Do not include `keyId` in the replay-key tuple** if the goal is single-use nonces **across the client**. Conversely, credential lookup **must** include key ID. The two data structures serve two different invariants.

### 11.2. Nonce TTL must protect the entire timestamp window

Lab example:

```text
pastTolerance = 300 seconds
futureTolerance = 30 seconds
safetyMargin = 60 seconds

serverNow - 300 <= signedTimestamp <= serverNow + 30

nonceExpiresAt = signedTimestamp + 300 + 60
```

If a request is received at the earliest edge `now = signedTimestamp - 30`, the claimed nonce must be retained past `signedTimestamp + 300`. With a 60s margin, the TTL from that edge is **390s**, not just 300s.

This matters when rotation coincides with failover: losing nonce history while the old key is still verified can allow replay of request A even after key B has been issued. Secret rotation does not replace a durable/shared replay store or a fail-closed policy until the old window expires.

### 11.3. Idempotency key stays unchanged across retries with the new key

A transfer committed under key A, but the response was lost on the network. The client retries the same business operation with key B:

```text
Attempt 1:
  KeyId = A, Timestamp = T1, Nonce = N1
  Idempotency-Key = transfer-009
  Body = business intent P
  Signature = HMAC(secretA, canonical(A,T1,N1,P))

Retry:
  KeyId = B, Timestamp = T2, Nonce = N2
  Idempotency-Key = transfer-009       (PRESERVED)
  Body = same business intent P         (PRESERVED)
  Signature = HMAC(secretB, canonical(B,T2,N2,P))
```

The new HMAC is valid and the new nonce is claimed. Then the idempotency store looks up by **(environment, verifiedPrincipal, operation, idempotencyKey)**, not by `keyId`. Matching stable intent fingerprint (method/resource/amount/destination/body semantics) → return the stored result, **do not execute the transfer again**.

If the idempotency namespace accidentally includes `keyId`, requests A and B can create two records and execute the side effect twice. Conversely, retrying with the exact original nonce N1 is a replay and is rejected even with the same idempotency key.

### 11.4. Rotation must not elevate privileges

A verified HMAC proves the caller holds a **valid secret of the verified principal** under current policy, but does not by itself grant resource permissions:

- `merchant-42` holding a valid key B **still cannot** transfer funds from `merchant-73`'s account if business authorization forbids it.
- New key B does not by default carry higher admin privileges than key A.
- Revoked scopes must remain revoked after rotation; never blindly copy previously revoked permissions.
- A key dedicated to statement reads does not become a key for creating payouts.
- When an account is locked or a credential is disabled, issuing a new secret does not automatically unlock the business account.

**Rotation manages credential usability; authorization manages which actions the principal is allowed to perform.**

### 11.5. Authentication protocol Version differs from KeyId

An API may transmit:

```http
Authorization: HMAC Version=1,ClientId=merchant-42,KeyId=key-2026-b,Signature=...
```

`Version=1` is the canonicalization/algorithm contract, whereas `KeyId=key-2026-b` is the **secret version**. Switching A→B can keep `Version=1` if the protocol has not changed.

If protocol V1 has a flaw such as omitting the body or lacking a nonce, **rotating only the raw secret does not fix the flaw**. A protocol migration with signed versions, domain separation, minimum accepted version, and dedicated golden tests is needed. Never auto-fallback to a weak version when the new signature mismatches.

## 12. Rotation across gateways, proxies, secret managers, and multiple regions

### 12.1. Controlled rollout procedure

A runbook for **scheduled rotation with no signs of compromise**:

1. **Inventory key A**: owner/tenant/environment/purpose, algorithm, status/expiry, SDK versions, gateway regions, active client traffic. Never create key B without knowing where A is used.
2. **Define policy**: overlap duration, A revocation deadline, approved scope changes, expected RPO/RTO, canary approach, and rollback **without reopening a compromised key**.
3. **Generate independent key B**: generate 32 bytes (or policy length) via CSPRNG/secret manager, attach a **new immutable key ID**. Never print raw secrets to logs or put them in Git/CI artifacts.
4. **Provision server-side**: store B in `PREPARED` state; verify owner, algorithm, validity, allowed protocol versions, and storage permissions. Never “overwrite the secret inside record A”.
5. **Distribute B to the right client** over an authenticated credential management channel, controlling who can view the secret and how many times it is shown. For clients unable to receive secrets automatically, establish a rollout workflow and deadline.
6. **Enable B / start overlap**: set B `ACTIVE` and A `VERIFY_ONLY` if risk permits. Verifiers continue using **exact key ID lookup**.
7. **Canary and monitor**: send B-signed requests across gateways/regions; verify HMAC, nonce, idempotency, authorization, and HMAC failure metrics. If B fails, fix provisioning/canonicalization; **do not extend A indefinitely**.
8. **Switch client signer preference** to B. Business retries use fresh nonce/timestamp/HMAC while keeping the idempotency key. Never alter body/business intent on retry.
9. **Confirm adoption**: measure requests authenticated with A/B, reconcile against client inventory, and follow up on clients still using A before the deadline. Do not rely solely on the count of keys created.
10. **Verify revocation of A**: set authoritative status `REVOKED`, invalidate caches, and verify all gateways/regions/backends reject A even with a valid tag.
11. **Retire and delete per policy**: never restore A from an encrypted backup as ACTIVE; zeroize secret A in runtime caches where possible, and protect forensic evidence if needed.
12. **Review and rehearse**: record audits, metrics, propagation times, client errors, security exceptions, and automation improvements. Repeat on the rotation calendar.

**Emergency rotation due to compromise** differs from the runbook above in the overlap step: the risk of continuing to accept A can outweigh an outage. Prioritize **revoking A and investigating**, issuing B after remediating the leak source, and blocking SDK fallback to A. Priority depends on severity/threat model and system scope.

### 12.2. “Preferred for signing” and “accepted for verification” are two distinct policies

While both A and B can verify:

```text
Client signer preference:
  B is selected to sign NEW requests

Server verifier acceptance:
  B: ACTIVE
  A: VERIFY_ONLY, up to the legacy deadline at most
```

The verifier cannot tell from `KeyId=A` whether a client is “signing new requests” or merely sending an in-flight request; any HMAC-valid request under A remains valid **during overlap**. Therefore, `VERIFY_ONLY` is a **time-bounded risk-acceptance decision**, not a barrier stopping an attacker who holds A from signing new requests.

Do not make the SDK randomly pick A or B for “load balancing”. Define a preferred key/activation epoch and fall back only under an **explicit production procedure**, never auto-downgrading from B to A on arbitrary authentication errors.

### 12.3. Credential caches and revocation propagation

A verifier may cache record A with status `ACTIVE`. If the authoritative store changes A to `REVOKED` while the cache TTL has an hour remaining, that gateway can still accept requests signed with A. From a security standpoint, **A has not truly been revoked system-wide**.

Controls:

- Bounded short policy cache TTL aligned with the revocation SLA, or event-driven invalidation/versioned push.
- Every credential record carries a generation/`updatedAt`, and caches honor newer state updates.
- Key revocation is **monotonic by policy**: stale snapshots/caches must not revive A; if un-revoking is ever required, use a dedicated workflow—usually issuing a new key instead.
- When the revocation authority is unavailable, choose **fail-closed for sensitive operations**, or an approved availability-vs-risk policy; never pass A simply because a cache once saw it active.
- Integrate negative canary tests from multiple gateways, zones, and regions immediately after revocation.
- Measure time from `revoke event` to `last accepted HMAC by A`; do not measure only “DB row updated”.

### 12.4. Gateways and proxies mutating signed requests

| Gateway/proxy issue | Consequence for rotation | Check |
| --- | --- | --- |
| HTTP/2 lowercases **header names** | `X-Key-Id` becoming `x-key-id` is normal | Consistent canonical header names |
| Proxy lowercases **KeyId value** | May select wrong credential | HMAC mismatch or lookup rejection |
| Duplicate `X-Key-Id` (different case) | Gateway A picks A, backend B picks B | Reject before coalescing |
| Proxy alters `Host`/authority | Signer/verifier hash differs | Consistent trusted external authority |
| URI/path/query rewrite | MAC computed for a different request | Verify at ingress or preserve original trusted representation |
| Middleware alters JSON serialization | Body SHA-256 differs | Compute digest over exact bytes before transform |
| Gateway strips key ID | Service tries all keys or defaults to A | Reject; do not guess |
| CDN/shared cache stores auth result | Old credential may stay trusted | Never cache principal solely by key ID |
| Backend called directly | Bypasses HMAC/revocation | Block network path or enforce equivalent verification |
| Forged forwarded `X-Verified-Client` | Principal spoofed after rotation | Strip external headers; trusted security context |
| Gateway and backend double-claim nonce | Internal retry falsely rejected | Establish **one replay owner** |
| Multi-region divergent secret state | B accepted in one region, A still active in another | Consistency/canary and revocation SLA |

### 12.5. Key backups and disaster recovery after rotation

An encrypted backup from last month may contain A as `ACTIVE`. Today A is `REVOKED`. During disaster recovery:

- Successfully decrypting a backup **does not authorize** flipping A back to `ACTIVE`.
- Reconcile against **authoritative revocation/rotation state** independent of the snapshot.
- Verify whether B was issued, clients migrated to B, and key IDs/versions/owners/KMS references remain aligned.
- If B is lost while clients still use B, restore B **via a verified workflow** or reprovision/rotate to C; never default back to A.
- If the nonce store is lost while A is still verified, signed requests could be replayed: restore replay state or hold fail-closed / drain the window per trusted clock and margin.
- If the idempotency/payment journal is lost, retries with B and a new nonce could duplicate transactions; perform transaction reconciliation.

**Rotation is part of DR readiness**, not merely security hygiene. A backup plan that only knows how to “restore the latest secret it has” without knowing **which key is currently permitted** can cause severe authentication failures.

## 13. Test matrix for “Why rotation is needed”

Each test case should specify: `clientId/keyId`, store state/validity, secret source, raw request/canonical bytes, HMAC outcome, nonce claim count, verified principal, and business side effect count.

### 13.1. Causes and credential lifecycle

| Test | Context | Outcome to prove |
| --- | --- | --- |
| L01 | Issue key B independent of A | Do not reuse or predictably derive B from A |
| L02 | `KeyId=A` with secret A, state `ACTIVE` | Verifies when policy permits |
| L03 | `KeyId=B` with secret B, state `PREPARED` | Server does not verify yet |
| L04 | B `ACTIVE` after activation | B verifies with the exact secret |
| L05 | A `VERIFY_ONLY` in bounded overlap | A still verifies until revoked/expired |
| L06 | A transitions to `REVOKED` | A rejected even with valid tag A |
| L07 | A past `expiresAt` | Rejected after expiry; no auto-extension |
| L08 | B before `notBefore` | Rejected; do not adjust server clock |
| L09 | Client uses B secret while KeyId still A | Rejected; do not try B if A lookup mismatches |
| L10 | Swap raw secret A→B while keeping same KeyId | Test catches rollout/identity ambiguity |
| L11 | Old secret known to be exposed | Emergency revoke, no extended overlap to avoid outage |
| L12 | Secret B appears in logs after rotation | Security regression test must catch it |
| L13 | Global shared secret used across many clients | Blast-radius review fails; recommend per-client keys |
| L14 | Key B issued with broader scope than A outside policy | Authorization/policy review rejects |
| L15 | Rotation only issues B, A never revoked | Completion check must fail |
| L16 | A revoked in one region, another region still ACTIVE | Propagation test must fail |
| L17 | Credential store unavailable during verify | Fail-closed; do not use arbitrary cached A |
| L18 | Key revoked, but old backup records ACTIVE | Restore gate does not revive A |

### 13.2. Canonicalization, signed key ID, and HMAC

| Test | Input | Outcome to prove |
| --- | --- | --- |
| H01 | Canonical fixture `KeyId=B` | 12 lines, **304 UTF-8 bytes** |
| H02 | Exact JSON body bytes | SHA-256 `39042896...316971` |
| H03 | Raw 16-byte nonce `40..4f` | Base64url `QEFCQ0RFRkdISUpLTE1OTw` |
| H04 | `key-2026-a` + test secret A | HMAC `HzV76EsxuyPvqx4dwVxHGvIrCl0mWPEQ5Ro7EjrI-5Q` |
| H05 | `key-2026-b` + test secret B | HMAC `o1cOFqHXA64uf35LeT511owiW9CpttShIPzU6w3CQAU` |
| H06 | Omit `x-key-id` line from canonical input | Golden MAC mismatch |
| H07 | Change KeyId A→B, keep tag A | Reject |
| H08 | Change ClientId, keep tag | Credential owner reject or HMAC fail |
| H09 | Alter amount/body after signing | HMAC fail |
| H10 | Alter method/URI/query/authority | HMAC fail or route reject |
| H11 | HMAC-SHA1/MD5 instead of HMAC-SHA256 | Reject algorithm mismatch |
| H12 | Base64url tag with `=` padding | Reject per V1 encoding |
| H13 | Truncated tag / length != 32 raw bytes | Reject |
| H14 | Non-canonical nonce / length != 16 bytes | Reject before nonce claim |
| H15 | Timestamp too old / too far in future | Reject without claiming nonce |
| H16 | Duplicate `X-Key-Id` differing in case | Ingress rejects; do not pick first/last |
| H17 | Proxy changes case of signed header name | Canonical semantics unchanged |
| H18 | Proxy changes case of **KeyId value** | Lookup/MAC mismatch |
| H19 | Revoked key with mathematically valid HMAC | Authentication rejects due to key state |
| H20 | Bad HMAC, unused nonce | Claim count = 0; nonce not consumed |

### 13.3. Replay, idempotency, concurrency, and rotation

| Test | Scenario | Outcome to prove |
| --- | --- | --- |
| R01 | A uses nonce N first | One atomic claim succeeds |
| R02 | Exact replay of request A | Reject duplicate nonce |
| R03 | Request B re-signed with valid HMAC but reuses N | Reject because replay key excludes KeyId |
| R04 | Key A→B, new nonce N2, new timestamp | Authentication may pass |
| R05 | B retries same business intent, same idempotency key | Return persisted result; no second side effect |
| R06 | Idempotency scope includes KeyId A/B | Negative test catches double execution |
| R07 | Same nonce with another authenticated client | Separate namespaces per policy |
| R08 | Same nonce in staging/prod | Separate namespaces per environment |
| R09 | 32 concurrent signed requests, same nonce/principal | At most one nonce claim succeeds |
| R10 | Two replicas using independent local nonce stores | Integration test catches replay hole |
| R11 | Redis `SET NX` followed by separate `EXPIRE` | Negative test catches non-atomic TTL |
| R12 | Replay store timeout after valid HMAC | Fail-closed; business count=0 |
| R13 | Nonce expires too early within future skew window | Test catches replay gap |
| R14 | Nonce TTL uses `signedTs+past+margin` | Covers the full accepted time interval |
| R15 | Key A revoked between two attempts | Later attempt with A rejected even with fresh nonce |
| R16 | New key B and same idempotency key, different body | Business fingerprint conflict |
| R17 | Lost payment response, retry with key B | No double charge |
| R18 | Rotation occurs between two queue consumers | Only verified principal/authorized side effect executes |
| R19 | Stale credential cache on one node | HMAC A must not pass after enforced revoke |
| R20 | Rotation has both A/B but key IDs alias one raw secret | Credential isolation test catches bad provisioning |

### 13.4. Gateway, DR, and authorization

| Test | Environment/incident | Outcome to prove |
| --- | --- | --- |
| I01 | HTTP/1.1 → HTTP/2, lowercase header names | Canonical field names consistent |
| I02 | Gateway coalesces duplicate `X-Key-Id` | Reject at ingress |
| I03 | Gateway strips KeyId | Reject; do not default to A |
| I04 | Gateway rewrites URI/authority/body | Verify exact signed execution boundary |
| I05 | Gateway A caches A ACTIVE after revocation | Negative test fails if A is still accepted |
| I06 | Revoke A across 3 regions | All 3 reject; measure propagation SLA |
| I07 | Direct backend route bypassing gateway | Blocked or verifies identical credential state |
| I08 | Caller sends `X-Verified-Client: admin` | Cannot spoof principal |
| I09 | Client has key B but lacks resource permission | Authorization rejects |
| I10 | New key B, but old role was revoked | Scope is not auto-restored |
| I11 | Old backup restores A as `ACTIVE` | Anti-rollback state check blocks |
| I12 | DR restores B secret without nonce history | Fail-closed / replay recovery before traffic |
| I13 | DR restores secret, missing idempotency journal | Reconcile business side effects before retries |
| I14 | Gateway accepts secret B, route uses canonical v0 | Golden integration test fails |
| I15 | SDK auto-falls back from B to A after 401 | Test blocks unapproved downgrade |
| I16 | Key B secret placed into staging | Policy catches cross-environment exposure |
| I17 | Secret manager/KMS unavailable | Do not bypass HMAC/revocation |
| I18 | Logs contain raw secret/tag/Authorization | Redaction/security test catches |
| I19 | Key A expires while verifier clocks skew | Clock-health and boundary tests |
| I20 | Incident drill revoking A + reprovisioning B | Measure time-to-revoke and restored safe operations |

**Total of 78 numbered test cases**: 18 L cases, 20 H cases, 20 R cases, and 20 I cases.

### 13.5. Property-based tests and limits of proof

You can test invariants at the property level:

- For every request with `KeyId=A`, the verifier **never tries secret B** if the MAC fails under A.
- For any credential state `REVOKED`, even with a mathematically valid HMAC, **never** return a verified principal.
- For any change to `X-Key-Id` after signing while keeping the tag, the signature must be rejected (barring negligible MAC collision probability).
- For any request signed with key A or B under the same verified principal and unexpired nonce, **at most one atomic claim** succeeds.
- For any retry of the same business intent, nonce/time/signature/key ID may change, but **stable idempotency scope + fingerprint** do not change.
- For any authorization failure, business effects must not execute even if HMAC/key rotation succeeded.
- For any key metadata copied/restored from an old backup, authoritative revoked state must not be reset.
- For every region/gateway, once revocation policy is enforced, key A is no longer verified.

You cannot deduce **absolute randomness** of a CSPRNG or prove zero HMAC collisions from a 10,000-request test. Combine sound primitives, byte-level test vectors, threat modeling, storage consistency, and failure injection.

## 14. Real-world scenarios: root causes, consequences, and fixes

### A. “HMAC-SHA256 is already strong, so no rotation is needed”

A team uses a 32-byte secret for years, arguing that brute-forcing HMAC-SHA256 is impractical.

**Analysis:** Cryptographic strength against key guessing does not protect when a key **is copied from CI logs, memory dumps, or client machines**. Rotation **bounds how long an exposed secret continues to be accepted**, rather than compensating for brute-force weakness.

### B. “Key B has been issued, rotation is done”

The server generates B and new clients sign with B, yet the gateway keeps accepting A forever for compatibility.

**Analysis:** If an attacker has A, they can still sign new requests with A. A deadline, A-usage telemetry, and **revocation/invalidation of A across every verifier** are required. Never treat issuing B as completion.

### C. “Change KeyId while keeping the same raw secret”

The team wants to save provisioning work: create `key-2026-b`, but assign the same secret as A.

**Analysis:** That does not change secret material, so an attacker with A knows B as well. B must be **independently random**; never derive it from A via an arbitrary formula, and never use the key ID as the secret.

### D. “Rotating the key while clients are sending requests”

A client signs requests with A while region 1 has switched its verifier to B and region 2 still expects A. Some requests fail randomly.

**Analysis:** Use **two immutable key IDs** with explicit states during overlap, exact KeyId lookup, coordinated credential rollout, and multi-region canary checks. Never overwrite raw secrets under the same ID and let caches guess.

### E. “Keep a compromised key in VERIFY_ONLY so customers have time”

Secret A is leaked publicly in a repository. The team plans to keep verifying A for seven more days to avoid downtime.

**Analysis:** `VERIFY_ONLY` still accepts any new HMAC created with A during that window, including by attackers. Confirmed compromise requires **prioritizing revocation and reprovisioning**, rather than treating a scheduled overlap plan as safe.

### F. “If key B signature fails, try key A”

A client sends `X-Key-Id: B` but uses secret A because its SDK was not updated. The server tries secret A when HMAC B mismatches.

**Analysis:** This fallback hides provisioning bugs, creates confusion, and risks accepting revoked secrets. The verifier must look up by exact key ID and MAC with **one** secret; on mismatch, reject and have the client fix its signer.

### G. “Rotation makes old nonces fresh again”

A client uses nonce N under A, then re-signs the same request with B keeping nonce N. The replay store is scoped by `(clientId,keyId,nonce)`.

**Analysis:** Same principal + nonce gets two replay keys. If policy mandates single-use nonces across the client, scope by `(environment,verifiedPrincipal,nonce)` without key ID; the second request must be rejected.

### H. “After rotation, a payment retry double-charges”

The first attempt under key A commits a transfer, but the response is lost. The second attempt uses key B with a new timestamp/nonce, while the server stores idempotency records by `(clientId,keyId,idempotencyKey)`.

**Analysis:** Different key IDs create two namespaces and can re-execute the transfer. Idempotency should be scoped by verified principal/operation/key, keeping the **same business intent fingerprint** across rotation. The new nonce lets authentication pass while the business effect happens only once.

### I. “After rotating the secret, does the user get admin access?”

A team binds the new key B to a default admin role because it is a “stronger key”. The authenticated client can now call sensitive APIs.

**Analysis:** Key strength/newness is not a permission. Authorization by principal, scope, account, and resource must stay independent. A new key must not escalate privileges beyond approved policy.

### J. “Revoked A still authenticates due to gateway cache”

The authoritative store marked A `REVOKED`, but an edge gateway holds cached `ACTIVE` status for hours more.

**Analysis:** Revocation has not been enforced system-wide. Implement invalidation/versioned caches, bounded staleness, negative canary tests across all regions, and fail-closed behavior aligned with severity.

### K. “Disaster recovery restore brought A back to life”

Last week's backup had A `ACTIVE`; today A is `REVOKED`. A restore job imports metadata and immediately enables the verifier.

**Analysis:** That is state rollback. Even an encrypted backup with a valid integrity tag can be **older than current revocation policy**. Restore into quarantine, reconcile against authoritative current state, and never re-enable a compromised key.

### L. “Protocol V1 omits the body; just swapping the key is enough”

A service signs method/path but omits the amount in the body. The team rotates A→B thinking requests can no longer be tampered with.

**Analysis:** Rotation changes only the secret, **not the canonical request contract**. If the body governs the transfer and is not signed/integrity-protected, the integrity flaw remains. Fix the signed components/protocol version along with golden tests.

## 15. Key rotation design and acceptance checklist

- [ ] Clearly distinguish **rotation, revocation, expiry, provisioning**, and HMAC protocol/algorithm migration.
- [ ] Maintain inventory per environment/client/purpose, owner, and current key IDs; avoid a shared global secret wherever scopes can be separated.
- [ ] Generate new secrets **independently via CSPRNG** with policy-compliant entropy; never copy or arbitrarily derive from the old secret.
- [ ] Each raw secret material version has its own **immutable key ID**, owner, algorithm, status, not-before, and expires-at.
- [ ] Include key ID and client ID in the **canonical HMAC input**; signers/verifiers have golden byte-level vectors for keys A and B.
- [ ] Verifier performs **exact credential lookup** by environment/client/key ID, never trying all secrets on MAC failure.
- [ ] `PREPARED` and `REVOKED` credentials are never verified; `VERIFY_ONLY` is permitted only up to a controlled deadline.
- [ ] Key revocation is an authoritative decision enforced across all gateways/regions, with cache invalidation and a propagation SLA.
- [ ] Scheduled rotation has an overlap suited to rollout; **compromised keys do not automatically receive an overlap**.
- [ ] SDK/client has an approved process to select the preferred ACTIVE key, update secrets, and roll back without ad-hoc fallback.
- [ ] HTTP/1.1/2/3 and proxies/gateways do not drop duplicate signed headers, alter KeyId values, or mutate request semantics after signing.
- [ ] Signer and verifier agree on method/URI/query, authority, selected headers, and body digest for the **exact executed request**.
- [ ] Nonce remains 16-byte CSPRNG in the lab, timestamp is signed and verified per freshness policy; claim nonce **after valid MAC**.
- [ ] Replay namespace is scoped by verified principal, not accidentally reset on key ID change; shared store is atomic with TTL spanning the full window.
- [ ] Business retries use a **fresh nonce/timestamp/HMAC**, while preserving the same idempotency key and business fingerprint across key rotation.
- [ ] New key B grants no out-of-scope privileges; authorization by verified principal/action/resource remains separate.
- [ ] Credential state in backups/DR cannot reactivate revoked keys; test against current authoritative revocation state.
- [ ] KMS/secret manager and key backups are encrypted with least-privilege access; never log raw secrets, tags, or sensitive requests.
- [ ] Monitor verified A/B traffic, remaining clients on A, HMAC failures, revoked-key rejects, and last accepted time by old key.
- [ ] Test A/B golden vectors (12 lines, 304 bytes), swapping KeyId while keeping tag, revoked A, active B, cross-key replay, and rotation idempotency.
- [ ] Test concurrent/multi-replica nonce claims, failover, network partition, stale credential caches, and direct-backend bypass.
- [ ] Disaster recovery must restore/reconcile credentials, nonces, idempotency, trusted clock, and gateway policy before accepting traffic.
- [ ] Maintain an emergency key compromise runbook; revoke/cut exposure and reprovision before optimizing availability when severity demands.
- [ ] Distinguish “issued a new key” from **completed rotation**: old key is rejected at every verifier with no fallback path remaining.
- [ ] Conduct restore/incident drills and store rollout/revocation/negative test evidence in an access-controlled audit system.

**Conclusion:** *Why is rotation needed?* Because an HMAC shared secret can be exposed from many places outside the cryptographic algorithm, and **a secret that lives too long extends an attacker's ability to forge valid new requests**. Proper rotation bounds the old secret's validity, builds incident-response capability, and improves credential lifecycle governance. However, it is only effective when **the new secret is independent, KeyId is signed, overlap has a deadline, the old key is genuinely revoked on every verifier**, and anti-replay, idempotency, gateway integrity, backup/DR, and **independent authorization** remain intact. These properties must be proven through testing, not merely by generating a new key string.
