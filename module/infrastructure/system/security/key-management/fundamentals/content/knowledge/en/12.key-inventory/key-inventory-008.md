# Activation Time

> **Chapter:** Key inventory  
> **Module:** SECURITY_KEY_MANAGEMENT_FUNDAMENTALS — Cryptographic Key Management Fundamentals

## 1. What Is Activation Time?

**Activation time** is the **timestamp from which a key or key version may begin to be used** for specified cryptographic purposes, **provided all other policy conditions are satisfied**. In a key management system, activation time is typically a critical metadata field in the **key inventory**.

For example, security creates `payment-kek-v3` ahead of time on 2026-11-28 and sets `activationAt = 2026-12-01T00:00:00Z`. The key already exists and may already be loaded into the HSM, yet **must not be used to wrap new DEKs before activation time**. At the scheduled moment, if the key state is permitted, policy is approved, and applications pick the right version, authorized operations begin using it.

**Activation time is not a promise that the key automatically becomes usable at that exact second.** If preconditions remain unmet—such as state still at `PRE_ACTIVE`, missing IAM grants, HSM unavailability, or unsynced policy—the system must **deny usage** rather than bypassing controls simply because the clock ticked past the boundary.

In a secure key management model, the minimum conditions typically resemble:

~~~text
Key usage permitted at time T
    = exact key ID/version
    AND state permits operation
    AND T >= activationAt
    AND T < expiration for that operation
    AND key usage / algorithm matches
    AND valid IAM/KMS/HSM permissions
    AND valid business authorization for resource/tenant
    AND not suspended/revoked/compromised per policy
~~~

**Focus of this lesson:** understand `activationAt` in the key inventory, integrate it into the **generate → provision → activate → use → rotate → deactivate/revoke → destroy** lifecycle, and enforce controls so timestamps hold genuine authority in distributed systems.

## 2. Distinguishing Commonly Confused Timestamps

A key inventory tracks multiple timestamps. Collapsing them into one `createdAt` or `validUntil` field leads to using keys at the wrong time.

| Attribute | Meaning | Same as Activation Time? |
| --- | --- | --- |
| **`generatedAt` / `createdAt`** | When key material or the managed object was created | **No**: a key can be created ahead of time before use is allowed |
| **`importedAt` / `provisionedAt`** | When loaded into KMS/HSM or provisioned to workloads | **No**: existing at the destination does not mean activated |
| **`activationAt`** | Earliest scheduled time usage is permitted by policy | **Topic of this lesson**; does not override state or authorization |
| **`activatedAt` / `activationConfirmedAt`** | When actual activation transition succeeded with evidence | May be **later** than `activationAt`; separate for auditing |
| **`firstUsedAt`** | First observed cryptographic operation | Can lag activation by hours or days |
| **`newUseUntil` / `deactivationAt`** | Cutoff ending creation of new cryptographic protections | **No**: marks the end of one usage phase |
| **`oldUseUntil`** | Cutoff ending historical decrypt/unwrap/verify per policy | Typically occurs after `newUseUntil` |
| **`revokedAt` / `compromisedAt`** | When trust/use was revoked or compromise recorded | Handled **independently**; can terminate rights ahead of schedule |
| **`destroyedAt`** | When platform-assured key-material destruction completed | Not an activation milestone |
| **`certificate.notBefore`** | Start of **X.509 certificate** validity | Related, yet **not** `activationAt` for all key operations |

**Remember:** `activationAt` expresses **policy intent**, whereas `activatedAt` expresses an **observed historical transition**. If a system uses only one field, explicitly document whether it means **scheduled effective time** or **actual transition time**; never mix the two meanings.

### 2.1. Example: One Key Across Multiple Milestones

~~~text
2026-11-28 09:00Z  generatedAt       — KMS generates kek-v3
2026-11-28 09:05Z  provisionedAt     — policy assigned, registered in inventory
2026-12-01 00:00Z  activationAt      — earliest time permitted for new Wrap
2026-12-01 00:00Z  activatedAt       — controller confirms activation succeeded
2026-12-01 00:02Z  firstUsedAt       — first live request uses key
2027-03-01 00:00Z  newUseUntil       — stop new Wrap; v4 becomes primary
2027-09-01 00:00Z  oldUseUntil       — end historical Unwrap window
                   destroyedAt       — only after backup checks and approval
~~~

These dates are **illustrative**, not universal lifetime requirements. In practice, actual transitions may slip or fail due to operational issues; scheduled activations require monitoring and failure handling.

## 3. Where Does Activation Time Sit in a Key Inventory?

A **key inventory** is a queryable, auditable catalog of organization-managed keys. It should answer: **what is this key, who owns it, where does it reside, what purpose does it serve, when does it take effect, how long is it valid, and who may use it?**

### 3.1. Useful Minimum Metadata

| Group | Example Fields | Why Needed? |
| --- | --- | --- |
| Identity | `keyId`, `keyVersion`, `alias` | Separate logical key from specific material version |
| Ownership | `owner`, `tenant`, `environment`, `service` | Prevent cross-tenant or staging/production mix-ups |
| Algorithm | `algorithm`, `keySize`, `curve` | Check compatibility and strength policy |
| Purpose | `keyUsage`: `ENCRYPT`, `DECRYPT`, `WRAP`, `UNWRAP`, `SIGN`, `VERIFY` | Prevent cross-purpose misuse |
| State | `lifecycleState`, `primaryForNewUse` | Separate ACTIVE from which version is primary default |
| Timestamps | `createdAt`, **`activationAt`**, `newUseUntil`, `oldUseUntil` | Enforce operation-specific cryptoperiods |
| Incidents | `suspendedAt`, `revokedAt`, `compromiseReason` | Emergency blocking and investigation |
| Location | `kmsKeyRef`, `hsmPartition`, `keyStoreRef` | Target the right system holding key material |
| Approval | `policyVersion`, `approvedBy`, `activatedAt` | Change control and activation evidence |
| Audit | `lastUsedAt`, `operationCount`, `updatedAt` | Detect drift and usage limits |
| Dependencies | `wrappedDekCount`, `dependentServices`, `backupRefs` | Prepare rotation, retirement, and destruction |

**Inventory is not a place to store plaintext private keys or DEKs.** Store metadata, identifiers, and references to keystores/KMS/HSM. Still, protect inventory data from tampering: if an attacker alters `activationAt` or `primaryForNewUse`, they can trick systems into using unapproved or retired keys.

### 3.2. Example Record

~~~json
{
  "keyId": "billing-kek",
  "keyVersion": "v3",
  "owner": "billing-service",
  "tenantScope": "production",
  "algorithm": "AES-256",
  "purpose": ["WRAP", "UNWRAP"],
  "lifecycleState": "PRE_ACTIVE",
  "primaryForNewUse": false,
  "createdAt": "2026-11-28T09:00:00Z",
  "activationAt": "2026-12-01T00:00:00Z",
  "newUseUntil": "2027-03-01T00:00:00Z",
  "oldUseUntil": "2027-09-01T00:00:00Z",
  "kmsKeyRef": "kms://billing/keys/billing-kek/v3",
  "policyRevision": 17,
  "approvedBy": "key-governance-workflow"
}
~~~

This illustrative record **contains no secret keys**. The `kms://...` URI is a dummy string, **not a universal KMS format**. `AES-256` describes the key broadly; exact wrapping algorithms must be defined explicitly by KMS/HSM APIs and policy.

Notice `activationAt` lies in the future while the key **remains `PRE_ACTIVE` and non-primary**. A scheduled job may promote state/primary only after validating all preconditions—never letting timestamp alone bypass approvals.

## 4. Key Lifecycle and State Machine

Activation schedules tie closely to state, yet **state and timestamps are two independent control dimensions**.

~~~mermaid
flowchart TD
    G[Generated] --> P[Provisioned / Pre-active]
    P --> A{Reached activationAt and meets policy?}
    A -->|No| P
    A -->|Yes, confirmed| ACT[Active]
    ACT --> R[Retired / Deactivated]
    ACT --> S[Suspended]
    S -->|Approved recovery| ACT
    ACT --> C[Revoked / Compromised]
    S --> C
    R --> C
    R --> D[Destroyed per retention]
    C --> D
~~~

This diagram is a **conceptual model**, not the literal state machine of AWS KMS, Google Cloud KMS, Azure Key Vault, or any specific HSM. A platform may expose only `Enabled/Disabled/PendingDeletion`, requiring applications to track **custom cryptoperiods** to decide which version signs or encrypts new data.

### 4.1. Two Cases Requiring Rejection

**Case A — Time arrived, permission missing:** `now >= activationAt`, yet state remains `PRE_ACTIVE` or approvals/cutover failed to complete. **Deny the operation** and alert on the incomplete activation job.

**Case B — State Active, too early:** an admin enabled the key object ahead of schedule. If business policy enforces `now < activationAt`, **still reject new protection operations**.

Thus, **`ACTIVE` and `now >= activationAt` must both hold** whenever policy defines an activation boundary—in addition to IAM, purpose, tenant, usage limits, and revocation checks.

### 4.2. Primary Version Is Not the Same as Active

A system may keep both `v2` and `v3` usable for legacy reads while designating **only `v3` as primary** for `WRAP_NEW`. Promoting a primary version is an **orchestration change** with explicit effectivity; it is not always the key material's first activation.

Never decrypt legacy records via a `current` alias that already shifted elsewhere. Ciphertexts or wrapped DEKs must carry a trusted **key ID/version** in their format to select the exact key that protected them.

## 5. Activation Time, Cryptoperiod, and Usage Windows

**Cryptoperiod** is the span during which a key may perform designated operations. Activation time typically marks the **start of the originator-usage period**—when creating **new cryptographic protections** is allowed—subject to policy and key type.

Separate two windows:

- **Originator-usage period:** new encryption, wrapping new DEKs, signing new documents.
- **Recipient-usage period:** decrypting existing ciphertexts, unwrapping old DEKs, or checking historical signatures/evidence per policy.

~~~text
UTC Time       ---------------------------------------------------->

Generated   Activation                         New-use ends        Old-use ends
    |           |                                     |                   |
    v           v                                     v                   v
 [Pre-active] [ACTIVE: ENCRYPT/WRAP/SIGN NEW] [RETIRED: DECRYPT/UNWRAP OLD] [Stop]
             |<----- originator-usage ----->|<------ recipient-only ---->|

Note: VERIFY on historical signatures requires dedicated trust policies and time evidence.
~~~

### 5.1. Half-Open Intervals

To eliminate ambiguity right on the boundary, use **half-open intervals**:

\[
\text{new-use allowed} \iff activationAt \le now < newUseUntil
\]

\[
\text{old-use allowed} \iff activationAt \le now < oldUseUntil
\]

If old-use rights begin at activation, the second rule captures that window alongside **state and operation checks**. After `newUseUntil`, the key stops creating new ciphertexts even if legacy decryption stays open. At **exactly `newUseUntil`**, new-protection requests must fail.

Never cram all boundaries into a single `expiresAt` field, which either **destroys keys too early** or **allows creating new data with stale keys too long**.

### 5.2. Digital Signing Key Example

A private signing key may sign only between `activationAt` and `newUseUntil`. Afterward, verifiers still need the **public key/certificate** to check historical signatures. However:

1. **`Signature.verify() = true`** proves only mathematical validity against that public key and exact message bytes.
2. Verify **public key ↔ signer binding**, certificate validity, key usage, and revocation status.
3. Proving a signature was made **within the permitted window** may require a **trusted timestamp** or independent time evidence; a signer-asserted `signedAt` field is insufficient.
4. Key/certificate compromise or revocation can alter historical trust decisions per policy.

**Never use an inventory key's `activationAt` as standalone proof of when a signature was actually created.**

### 5.3. Session Key Example

TLS/SSH traffic keys live briefly and activate via **handshake/key schedules**. Most systems do not need a separate inventory record per traffic key. Inventory governs **long-term keys, PSKs, ticket keys, signing keys/certs, or TLS stack policies**, leaving ephemeral traffic secrets to protocol internals.

Never replace **TLS handshake authentication** or TLS 1.3 key-update mechanics with an inventory timestamp.

## 6. Preparing and Activating a Key Version

Scheduled activation must be an **observable, precondition-gated workflow**, not a naive cron job flipping `isActive = true`.

### 6.1. Pre-Activation Preflight

| Condition | Checks to Perform |
| --- | --- |
| Key material | Generated via approved RNG/provider/KMS/HSM, proper strength and algorithm |
| Purpose | `WRAP`, `UNWRAP`, `SIGN`, `ENCRYPT`, etc. assigned per policy |
| Ownership | Valid owner, tenant, environment, and authorized workload list |
| Storage | Key resides inside approved boundary; raw export restricted |
| IAM | Least-privilege principals/roles; admin and usage separated |
| Metadata | Accurate key ID/version, `activationAt`, cryptoperiod, policy revision |
| Cutover path | Apps distinguish primary-for-new from old-version-for-decrypt |
| Data compatibility | Can read legacy ciphertexts/wrapped DEKs, key references, and backups |
| Observability | State-transition audits, canary metrics per version, error alerts |
| Approval | Change approved by authorized workflow/entity |

### 6.2. Auditable Activation Sequence

~~~mermaid
sequenceDiagram
    participant Admin as Key governance
    participant Inventory as Key inventory / policy
    participant KMS as KMS/HSM
    participant Scheduler as Activation controller
    participant App as Application
    Admin->>KMS: Generate or import new key version
    KMS-->>Admin: Key reference + live state
    Admin->>Inventory: Record metadata, activationAt, policyRevision
    Admin->>Inventory: Approve activation plan
    Scheduler->>Inventory: Read policy/version and trusted time
    Scheduler->>Scheduler: Verify now >= activationAt and all preconditions
    Scheduler->>KMS: Enable/allow operations per API
    KMS-->>Scheduler: Result / failure
    Scheduler->>Inventory: Commit ACTIVE and primary mapping under control
    Inventory-->>App: Versioned event + effectivity
    App->>Inventory: Revalidate before new operation
    App->>KMS: Execute per key version, IAM, and policy
~~~

This depicts a **logical workflow**; not every infrastructure supports atomic transactions across KMS, inventory, and event buses. Design **idempotent retries, guarded state transitions, safe rollbacks, and drift detection**.

**If KMS fails or inventory is out of sync**, never mark activation complete just because the scheduler ran. While activation remains incomplete, apps must neither prematurely adopt the new key nor silently fall back to disallowed keys. Alert, retry per policy, and safeguard data.

## 7. Activation Time in Planned Rotation

A safe rotation strategy typically includes an **overlap window**:

1. Provision `key-v2` **before `activationAt`** to allow testing and metadata/public-key distribution.
2. Distribute trust/readiness for the new key version to verifiers/consumers **before signing or encrypting with it**, where architecture permits.
3. Once time arrives and preconditions pass, activate `key-v2` and promote **primary for new use** to `v2`.
4. Stop `key-v1` for **ENCRYPT/WRAP/SIGN_NEW**, retaining historical read/verify per policy.
5. Rewrap/re-encrypt dependent data, validate backups, and monitor calls still hitting the old version.
6. Revoke old permissions and destroy key material per retention **only once zero dependencies remain**.

### 7.1. Illustrative KEK Cutover Schedule

| UTC Time | `kek-v1` | `kek-v2` |
| --- | --- | --- |
| 2026-11-28 09:00 | Primary, wrap/unwrap | Created, pre-active |
| 2026-12-01 00:00 | Stop new wrap; controlled unwrap-old | Activated; promoted to primary for new wrap |
| 2027-03-01 00:00 | Approaching planned end of old-data window | Continues wrap/unwrap per policy |
| After migration/backup clearance | Destroyed via approved procedure | Managed under its own cryptoperiod |

**Never assume activating `v2` immediately prevents `v1` from decrypting.** Historical decryption usually remains needed until migrations or retention complete; conversely, if `v1` is compromised, handle it via **incident response rather than routine rotation**.

### 7.2. Aliases and Key Versions Must Stay Unambiguous

An alias `billing-kek-current` may switch to `v2` upon activation. However:

- **New data** may use the primary alias after validating state, policy, and time.
- **Old data** must reference the exact key ID/version that wrapped the DEK or encrypted the payload.
- **Never use an alias now pointing to `v2` to decrypt a payload encrypted under `v1`** unless the provider handles versioning internally.
- **Never trust a client-supplied `version`** to authorize decrypting another tenant's data.

During alias cutovers, standardize **source of truth**, effective timestamps, and cache invalidation so Node A and Node B do not split between `v1` and `v2` past plan.

## 8. Activation Carries Different Operational Meanings by Key Type

| Key Type | What Activation Enables | What Must Be Managed |
| --- | --- | --- |
| **AES DEK** | Begin encrypting new records with DEK per policy | Nonce uniqueness, data scope, DEK rotation, backups |
| **KEK in KMS/HSM** | Permit wrap/unwrap per policy and key version | IAM, primary alias, old wrapped DEKs, rewrapping |
| **Private signing key** | Permitted to generate new signatures | Certificates, public key distribution, cryptoperiod, signer auth |
| **Public verification key** | Eligible for inclusion in **trusted key sets per policy** | Identity binding, issuer, chain, trust-store/JWKS caching |
| **PSK / HMAC key** | Peers permitted to begin using new secret version | Secure provisioning, peer sync, replay protection, rotation |
| **Private decryption key** | Enabled for decrypt/unwrap per policy | Data encrypted to public key, retention, non-exportability |
| **TLS ticket key** | Permitted to issue or process tickets per server key schedule | Cross-node sync, ticket lifetimes, revocation/session handling |

### 8.1. KMS/HSM Activation Is Not Uniform Across All APIs

A **KMS** tracks states like `Enabled`, `Disabled`, `PendingDeletion` and manages versions/aliases in vendor-specific ways. Some platforms support start/end dates on **certain materials or policies**, while others do not toggle activation by timestamp automatically.

If the API lacks native `activationAt` enforcement at use time, build an **inventory/policy service**—understanding app-level policies cannot replace **KMS/HSM enforcement** and must mitigate TOCTOU. Never assume every cloud provider offers a universal "schedule activation" button across all key types.

### 8.2. X.509 Certificate `notBefore` Differs from Activation

TLS/PKI certificates carry `notBefore` and `notAfter`. Certificates/public keys can be **issued and distributed early** so clients warm caches, yet **must never be treated as valid prior to `notBefore`** in PKIX validation. Likewise, reaching `notBefore` **does not automatically grant `Sign`** in an HSM, verify hostnames/issuers, or authorize unapproved keys.

Where both **certificate validity** and **key activation policy** apply, accept signatures/connections only when **every applicable constraint passes**. Never backdate `activationAt` to bypass an unready certificate.

### 8.3. JWT/JWKS and Signing Key Activation

A JWT issuer may **publish a new public key in JWKS prior to signing** with the corresponding private key so verifiers refresh caches. On cutover:

- Tokens must specify an appropriate `kid`; `kid` is solely a selector within a **trusted issuer's key set**.
- Verifiers check `iss`, `aud`, `exp`, signature, and allowed algorithms.
- Old public keys remain in JWKS long enough to validate **unexpired** legacy tokens per policy.
- If the old key is **compromised**, handle **emergency revocation differently from normal rotation**, potentially rejecting related tokens immediately.

**A public key appearing in JWKS proves neither that its private key is Active nor that a token was signed at a trusted time.**

## 9. UTC Time, Precision, and Trusted Clocks

### 9.1. Use Absolute Instants

In Java, **`Instant`** models an exact point on the UTC timeline—ideal for `activationAt`. Avoid timezone-less strings like `2026-12-01 07:00`, which multi-region nodes interpret inconsistently.

~~~text
activationAt = 2026-12-01T00:00:00Z

Equivalent in UTC+07:00:
             2026-12-01 07:00:00+07:00
~~~

If business requires "starting at 00:00 Hanoi time," **convert from calendar timezone to `Instant` before saving**—never slap `Z` onto local wall time. For DST-observing timezones, ambiguous or nonexistent local times require explicit conversion policies.

### 9.2. Clock Skew and Time Sources

If Node A runs 30 seconds fast, it may use a key **ahead of schedule**. If Node B runs slow, it may use an old key **past cutoff**. Mitigations:

- Synchronize server clocks using reliable operational infrastructure.
- Define an **authoritative decision point**; never trust client-supplied request clocks.
- Monitor clock drift and define thresholds/alerts when skew exceeds tolerance.
- Never silently pad activation windows with generic `grace` margins that violate security boundaries.
- For sensitive systems, enforce policies close to cryptographic execution while accounting for distributed clock limits.

**Digital signatures do not prove signing time merely because inventory records `activationAt`.** Historical proof requires **trusted timestamps/evidence**, never just a signer-claimed `now`.

### 9.3. Decisions When Time Is Uncertain

If trusted time sources or policy services fail critically, new-protection writes should not **fall back to arbitrary timestamps or legacy keys**. Define fail-closed vs. fail-safe behavior explicitly by risk tier and availability requirements, paired with recovery runbooks.

## 10. Scheduled Activation in Distributed Systems

A scheduler may commit a state flip, yet **having every node switch key versions cleanly** requires control-plane/data-plane synchronization.

~~~mermaid
flowchart LR
    Clock[Trusted time] --> Controller[Activation controller]
    Policy[Inventory + policyRevision + approval] --> Controller
    Controller --> KMS[KMS/HSM / Key registry]
    Controller --> Event[Versioned activation event]
    Event --> A[Region A]
    Event --> B[Region B]
    Event --> C[Region C / workers]
    A --> Use[Encrypt / Sign / Wrap new]
    B --> Use
    C --> Use
    KMS --> Use
    Audit[Audit + propagation metrics] --> Controller
    Event --> Audit
~~~

### 10.1. Common Failure Modes

**Scenario 1 — Early activation:** an instance switches primary before `activationAt` due to caching or clock skew, producing ciphertexts/signatures with an unapproved key.

**Scenario 2 — Missed activation:** the scheduled job fails at cutover. Unmonitored systems either linger on old keys or halt writes; establish **approved fallback/alerting rules**.

**Scenario 3 — Split state:** inventory reads `ACTIVE` while KMS stays `Disabled`, causing failures; conversely, KMS `Enabled` while inventory is pre-active still forbids usage.

**Scenario 4 — Stale cache/alias:** Node A uses `v2` while Node B caches `v1`. Once `v1` passes `newUseUntil`, Node B violates policy.

**Scenario 5 — Queued batches or retries:** a job enqueued pre-activation retries post-cutover. Define **key selection by execution time**, never a client-forged timestamp.

### 10.2. Safeguards

- Maintain a **monotonically increasing `policyRevision`** checked at enforcement points.
- Give activation events an **event ID**, timestamp, key/version, from/to state, revision, and authenticated source signatures where appropriate.
- Make consumers **idempotent** so replayed or out-of-order events never roll back policy.
- Use active **cache invalidation** and risk-appropriate TTLs.
- Run **canaries** and negative tests in one region before global rollout.
- Audit the **actual key ID/version used** rather than only the requested alias.
- Reconcile inventory, KMS/HSM, registries, schedulers, and offline nodes regularly.

In particular, **TOCTOU (time-of-check to time-of-use)** happens when an app checks activation early and key state/permissions change before KMS execution. Enforce close to **the point of key use**, never relying exclusively on stale cached flags.

## 11. Java 17: Checking Activation Time Before Key Use

This example models key inventory metadata and **policy rules across state, time, purpose, and primary version**. It avoids real `AES-GCM` or KMS calls, focusing on policy gating and **boundary test cases**.

~~~java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.EnumSet;
import java.util.Set;

public final class KeyActivationPolicyDemo {
    enum State {
        PRE_ACTIVE, ACTIVE, RETIRED, SUSPENDED, REVOKED, DESTROYED
    }

    enum Operation {
        ENCRYPT_NEW, WRAP_NEW, SIGN_NEW, DECRYPT_OLD, UNWRAP_OLD
    }

    record KeyEntry(
            String keyId,
            String keyVersion,
            State state,
            Instant createdAt,
            Instant activationAt,
            Instant newUseUntil,
            Instant oldUseUntil,
            Instant revokedAt,
            boolean primaryForNewUse,
            Set<Operation> allowedOperations,
            long policyRevision) {
        KeyEntry {
            if (keyId == null || keyId.isBlank()
                    || keyVersion == null || keyVersion.isBlank()
                    || state == null || createdAt == null
                    || activationAt == null || newUseUntil == null
                    || oldUseUntil == null || allowedOperations == null
                    || policyRevision < 1
                    || createdAt.isAfter(activationAt)
                    || !activationAt.isBefore(newUseUntil)
                    || newUseUntil.isAfter(oldUseUntil)) {
                throw new IllegalArgumentException("Invalid inventory entry");
            }
            allowedOperations = Set.copyOf(allowedOperations);
        }
    }

    static boolean mayUse(KeyEntry key, Operation op, Instant now) {
        if (key == null || op == null || now == null
                || !key.allowedOperations().contains(op)
                || now.isBefore(key.activationAt())) {
            return false;
        }
        if (key.state() == State.PRE_ACTIVE
                || key.state() == State.SUSPENDED
                || key.state() == State.REVOKED
                || key.state() == State.DESTROYED
                || (key.revokedAt() != null
                    && !now.isBefore(key.revokedAt()))) {
            return false;
        }

        return switch (op) {
            case ENCRYPT_NEW, WRAP_NEW, SIGN_NEW ->
                    key.state() == State.ACTIVE
                    && key.primaryForNewUse()
                    && now.isBefore(key.newUseUntil());

            case DECRYPT_OLD, UNWRAP_OLD ->
                    (key.state() == State.ACTIVE
                            || key.state() == State.RETIRED)
                    && now.isBefore(key.oldUseUntil());
        };
    }

    public static void main(String[] args) {
        Instant created = Instant.parse("2026-11-28T09:00:00Z");
        Instant activate = Instant.parse("2026-12-01T00:00:00Z");
        Instant endNew = Instant.parse("2027-03-01T00:00:00Z");
        Instant endOld = Instant.parse("2027-09-01T00:00:00Z");
        Set<Operation> ops = EnumSet.of(
                Operation.WRAP_NEW, Operation.UNWRAP_OLD);

        KeyEntry pending = new KeyEntry(
                "billing-kek", "v3", State.PRE_ACTIVE, created,
                activate, endNew, endOld, null, false, ops, 17);
        KeyEntry active = new KeyEntry(
                "billing-kek", "v3", State.ACTIVE, created,
                activate, endNew, endOld, null, true, ops, 18);
        KeyEntry retired = new KeyEntry(
                "billing-kek", "v3", State.RETIRED, created,
                activate, endNew, endOld, null, false, ops, 19);
        KeyEntry revoked = new KeyEntry(
                "billing-kek", "v3", State.REVOKED, created,
                activate, endNew, endOld,
                Instant.parse("2027-01-20T12:00:00Z"),
                false, ops, 20);

        // Injected Clock keeps boundary tests deterministic across hosts.
        Clock justBefore = Clock.fixed(
                activate.minusNanos(1), ZoneOffset.UTC);
        Clock onBoundary = Clock.fixed(activate, ZoneOffset.UTC);
        Clock afterRotation = Clock.fixed(
                Instant.parse("2027-04-01T00:00:00Z"), ZoneOffset.UTC);

        if (mayUse(active, Operation.WRAP_NEW, Instant.now(justBefore))) {
            throw new AssertionError("Activated too early");
        }
        if (mayUse(pending, Operation.WRAP_NEW, Instant.now(onBoundary))) {
            throw new AssertionError("Pre-active key was accepted");
        }
        if (!mayUse(active, Operation.WRAP_NEW, Instant.now(onBoundary))) {
            throw new AssertionError("Activation boundary rejected");
        }
        if (mayUse(active, Operation.WRAP_NEW, endNew)) {
            throw new AssertionError("New-use period ended");
        }
        if (mayUse(retired, Operation.WRAP_NEW,
                Instant.now(afterRotation))) {
            throw new AssertionError("Retired key still wraps");
        }
        if (!mayUse(retired, Operation.UNWRAP_OLD,
                Instant.now(afterRotation))) {
            throw new AssertionError("Old data unexpectedly unreadable");
        }
        if (mayUse(revoked, Operation.UNWRAP_OLD,
                Instant.parse("2027-01-21T00:00:00Z"))) {
            throw new AssertionError("Revoked key was accepted");
        }
        System.out.println("Activation time policy checks passed");
    }
}
~~~

### 11.1. Key Takeaways from the Code

1. **Use `Instant` over `LocalDateTime`** for absolute effective times; inject `Clock` for deterministic boundary testing rather than hard-coding `now()`.
2. **The half-open interval `[activationAt, newUseUntil)`** permits usage right at activation while denying usage **at** the end cutoff.
3. **State and time are independent checks:** `PRE_ACTIVE` at activation time still fails; `ACTIVE` ahead of activation time also fails.
4. **`primaryForNewUse`** prevents selecting non-primary versions for new writes without blocking `UNWRAP_OLD` on retired versions per demo policy.
5. **`allowedOperations`** prevents cross-purpose use even when Active.
6. **`revokedAt` and `REVOKED`** block usage immediately. Assessing historical signatures requires separate policy/evidence rather than inferring past validity from this function.
7. **`policyRevision`** supports sync metadata; this demo does not yet verify revisions against a source of truth or enforce principal/tenant authorization.

**Important limitation:** this is an **application-level policy gate**, not a replacement for KMS/HSM, PKI, ciphertext ownership validation, or IAM. Production must address **races, clock skew, caching, revocation, failure modes, backups, and key versions**. Never read `activationAt` from a client request to grant access.

## 12. KMS/HSM and Envelope Encryption at Activation Time

In **envelope encryption**, data is encrypted with a **DEK** (Data Encryption Key), which is wrapped by a **KEK** (Key Encryption Key) inside a KMS/HSM or approved wrapping mechanism.

~~~mermaid
sequenceDiagram
    participant Ops as Key governance
    participant Registry as Inventory/policy
    participant KMS as KMS/HSM
    participant App as Data service
    participant DB as Data store
    Ops->>Registry: Schedule activationAt for KEK-v2
    Ops->>KMS: Securely generate/provision KEK-v2
    Registry->>App: Policy v2 shows new key pre-active
    App->>DB: New records still use old primary
    Note over Ops,App: Time reached and preconditions satisfied
    Ops->>Registry: Confirm activation and switch primary
    App->>KMS: Wrap new DEKs with KEK-v2 per IAM
    App->>DB: Store ciphertext + wrapped DEK + key version
    DB-->>App: Legacy record uses KEK-v1
    App->>KMS: Unwrap with KEK-v1 per historical read policy
    KMS-->>App: DEK if permissions/version valid
~~~

When cutting over to a new KEK:

- **New data:** uses the Active key version designated for `WRAP_NEW`.
- **Legacy data:** keeps unwrapping with the exact KEK version that wrapped its DEK if policy allows, or **rewraps** under the new KEK before retiring the old key.
- **If a DEK is compromised:** rewrapping the same DEK under a new KEK **does not change DEK bytes**, requiring a **new DEK and data re-encryption**.
- **If a KEK is compromised alongside old wrapped DEKs:** rewrapping live records **does not erase** wrapped DEK copies already captured by an attacker; evaluate DEK/ciphertext exposure and re-encryption.

**KEK `activationAt` does not alter AES-GCM nonce rules.** When reusing a DEK across multiple ciphertexts, enforce **zero `(key, nonce)` collisions** within limits. When rotating DEKs, store exact version metadata and confirm legacy recoverability.

### Separate KMS Rights from Business Rights

A KMS may grant a workload `Wrap/Unwrap`, yet the application must enforce **exact tenant, resource, and operation**. Conversely, an inventory marking `ACTIVE` does not grant a workload HSM access on its own. Both **KMS policy** and **application authorization** must pass at execution time.

## 13. Auditing Activation Time and Essential Alerts

A strong key inventory answers: **who scheduled it, who approved it, when did it actually activate, what state do nodes see, and when did requests first use the new version?**

### 13.1. Sample Audit Event

~~~json
{
  "eventType": "KEY_ACTIVATED",
  "keyId": "billing-kek",
  "keyVersion": "v3",
  "scheduledActivationAt": "2026-12-01T00:00:00Z",
  "actualActivatedAt": "2026-12-01T00:00:02Z",
  "previousState": "PRE_ACTIVE",
  "currentState": "ACTIVE",
  "primaryForNewUse": true,
  "policyRevision": 18,
  "actor": "approved-activation-controller",
  "approvalRef": "KEY-ROTATION-42",
  "result": "SUCCESS"
}
~~~

This illustrative event **contains no key material**. Production audits require **integrity protection, access control, correlation/request IDs, retention policies**, and authentication verifying events come from authorized controllers.

### 13.2. Alerts to Monitor

| Alert | Meaning |
| --- | --- |
| **Activation overdue** | `activationAt` passed yet key stays `PRE_ACTIVE` or disabled in KMS |
| **Early use detected** | `Encrypt/Wrap/Sign` observed prior to activation |
| **Wrong primary version** | New writes still hit legacy key versions past cutover |
| **Policy revision mismatch** | Node/cache or registry carries stale revision |
| **KMS state mismatch** | Inventory says ACTIVE while KMS is Disabled, or vice versa |
| **Missing replacement** | Key nears end of new-use period without a staged successor |
| **Unexpected key use** | Unauthorized principal/tenant invokes operations |
| **Nonce/usage limit** | Usage volume or nonce count nears algorithm limits |
| **Backup dependency** | Key slated for destruction while backups need the old version |

**Never log raw DEKs/KEKs, private keys, PSKs, traffic secrets, plaintext, passwords, or access tokens** as activation proof. Log only **required metadata**: key ID/version, actor, timestamp, operation, verdict, and policy revision.

## 14. Practical Scenario: Scheduled Activation of an Invoice Signing Key

An invoicing platform must cut over its private signing key from `invoice-signing-v8` to `invoice-signing-v9` at **00:00 UTC on 2026-12-01**, while keeping old invoices verifiable.

### Phase A — Before Activation

1. Security generates `v9` inside an HSM under approved algorithms.
2. Public key/certificate `v9` is registered with **issuer → key binding** and distributed to verifiers over trusted channels.
3. Inventory records `activationAt = 2026-12-01T00:00:00Z` and `SIGN_NEW` policy; the private key stays **pre-active**.
4. Verifiers confirm they can load the new version and validate the algorithm, while not yet accepting new signatures before policy activation.
5. Engineering rehearses clocks, rollbacks, HSM `Sign` grants, and canary verification.

### Phase B — At Activation

1. Controller checks trusted clocks to verify time arrived and approvals remain intact.
2. Policy transitions `v9` to **Active** and promotes it to **primary** for new `Sign` operations.
3. `v8` exits its originator-usage period. If the HSM lacks per-operation/per-version enforcement, apply an appropriate compensating enforcement gate.
4. Audits capture scheduled vs. actual activation, key version, and policy revision; automated checks verify new signatures against trusted keys.

### Phase C — Post-Activation

- Newly issued invoices are signed with `v9`.
- Legacy invoices signed under `v8` verify under historical trust policies, potentially requiring **trusted timestamps** and certificate evidence.
- If a node keeps signing with `v8` past cutoff, treat it as a policy/consistency incident rather than automatically validating the invoice.
- If `v8`'s private key leaks, run **revocation/incident response**—never assume scheduled rotation wiped out exposure risk.

### Incident: Multi-Timezone System

A service in Vietnam misreads `2026-12-01T00:00:00Z` as **00:00 local time** and begins signing **7 hours early** relative to UTC because it used timezone-less `LocalDateTime`.

**Fix:** persist UTC `Instant`, display explicitly in UI timezones, and pull timestamps from centralized sources rather than implicit service assumptions. When business truly mandates **00:00 local time**, explicitly convert `ZonedDateTime` to `Instant` before publishing policy.

## 15. Common Mistakes

| Mistake | Risk | Mitigation |
| --- | --- | --- |
| Equating `createdAt` with `activationAt` | Immediate key use before approvals | Separate creation, provisioning, scheduled activation, and actual activation |
| Checking only `now >= activationAt` | Pre-active/suspended/compromised keys remain usable | Also check state, usage, IAM, trust, and policy |
| Checking only `state = ACTIVE` | Keys used prematurely or past cryptoperiod | Combine time windows with operation-level authorization |
| Storing local wall time without timezone | Nodes in other regions cut over early/late | Use UTC `Instant` and explicit timezone conversions |
| Switching primary alias before readiness checks | Clients lack new key/cert; requests fail | Preflight, pre-distribution, canary, controlled commit |
| Using primary alias to decrypt all old ciphertexts | Picks wrong key version | Store key reference/version in payloads |
| Changing state only inside inventory | KMS/HSM or clients hold divergent state | Reconcile against KMS, signers, policy caches, and regions |
| Failing to curb stale caches / TOCTOU | Nodes use keys past cutoff or revocation | Versioned policies and enforcement near usage point |
| Silently padding grace windows | Erodes key validity boundaries | Explicit approved clock-skew/grace policies with audits |
| Recording `firstUsedAt` as activation | Confuses usage event with authorized boundary | Track both planned activation and actual first use |
| Trusting `certificate.notBefore` over key policy | Skips signer IAM, trust binding, cryptoperiod | Enforce certificate and key lifecycle checks together |
| Deleting old keys right after activation | Cannot decrypt/unwrap backups or verify history | Keep recipient policies, rewrap/re-encrypt, verify retention |
| Treating `ACTIVE` as permission for all purposes | Cross-purpose key misuse | Separate `SIGN/WRAP/DECRYPT` with least privilege |
| Backdating `activationAt` after an incident | Corrupts audits and trust history | Immutable history with approved correction records |
| Bumping version without changing key material | Fails to mitigate compromised old material | Rotate actual material and execute incident response |
| Failing to stage successor ahead of cutoff | Outage when new-use period ends | Early alerts, readiness checks, cutover drills |

## 16. Activation Time Implementation Checklist

- [ ] Does key inventory separate **key ID, version, alias, owner, tenant, environment, and purpose**?
- [ ] Are `createdAt`, `provisionedAt`, **`activationAt`**, `actualActivatedAt`, `newUseUntil`, and `oldUseUntil` tracked as needed?
- [ ] Is `activationAt` clearly defined as **scheduled effective time**, distinct from first actual use?
- [ ] Are timestamps persisted as `Instant`/UTC with consistent format and precision?
- [ ] Is **`[activationAt, newUseUntil)`** explicitly enforced for creating new protections?
- [ ] Do state and policy **deny by default** when pre-active, suspended, revoked, or compromised?
- [ ] Are key material, algorithm, key usage, IAM, and ownership validated prior to activation?
- [ ] Does activation require approval and store `policyRevision` against rollbacks?
- [ ] Are successor keys and distribution plans for public keys/certs/JWKS/PSKs staged ahead of time?
- [ ] Does the system distinguish **active** from **primary for new use**?
- [ ] Do old payloads retain exact key ID/version, nonce/tag, and restore metadata?
- [ ] Are KMS/HSM state and inventory state reconciled without guessing API semantics?
- [ ] Are clock skew, stale caches, event retries, and TOCTOU mitigated across nodes?
- [ ] Do negative tests cover **pre-activation, exact boundary, post-new-use, wrong state, revoked, and wrong purpose**?
- [ ] Do rotations preserve legacy read windows, backup checks, rewrap/re-encrypt, and retention?
- [ ] Do audits log **scheduled vs. actual activation, actor, approval, key version, operation, and policy revision** without leaking secrets?
- [ ] Are alerts active for overdue activation, early use, stale aliases, missing successors, and usage limits?

## 17. Self-Check Questions

**1. Is activation time the same as key generation time?**  
No. Keys can be created and provisioned earlier; activation is the earliest timestamp policy permits usage within defined bounds.

**2. If `activationAt` arrives while a key remains `PRE_ACTIVE`, can it be used to sign?**  
No. Timestamps never grant permissions alone. State, approvals, usage, IAM, and trust policies must all pass.

**3. What separates `activationAt`, `activatedAt`, and `firstUsedAt`?**  
`activationAt` is planned effective time; `activatedAt` is when activation succeeded; `firstUsedAt` is the first real usage. All three can differ.

**4. Why keep `oldUseUntil` after `newUseUntil`?**  
Because after stopping new encryptions/wraps, systems often still need to decrypt/unwrap older records or restore backups, governed by policy and KMS capabilities.

**5. If a certificate's `notBefore` is today, is the private key automatically allowed to `Sign`?**  
Not necessarily. PKI validity, key activation state, signer IAM, key purpose, and business authorization are independent checks.

**6. After switching the primary alias to `v2`, should you use `v2` to decrypt all old ciphertexts?**  
No. Data should carry its exact key ID/version and decrypt via that version or provider-safe versioning.

**7. Should a node in UTC+07 parse a UTC string into `LocalDateTime` for scheduling?**  
No. Parse `Z` timestamps directly into `Instant`, or explicitly convert business timezone `ZonedDateTime` into `Instant` before saving.

**8. Why doesn't `activationAt` prove a digital signature was created at that time?**  
Because it is merely policy metadata. Proving historical signing times requires trusted timestamps and independent evidence, not signer-declared timestamps.

**9. If a key leaks prior to activation, should you wait until activation to revoke it?**  
No. Block and respond immediately per risk tier—never allow a compromised key to activate because a schedule existed.

**10. Is checking `activationAt` in Java enough to replace KMS/HSM enforcement?**  
No. Enforce at key usage points, IAM, tenant authorization, cache/TOCTOU controls, and live KMS/HSM states.

## Takeaways

**Activation time is the earliest timestamp a key version may become eligible for use under policy—not its creation time, proof of actual activation, or unconditional permission.** The key inventory must store **key ID/version, purpose, state, `activationAt`, cryptoperiods, revocation status, owner, policy revision, and audit evidence**. Distributed systems must handle **UTC/clock skew, schedulers, aliases/primary pointers, KMS/HSM states, stale caches, and TOCTOU**. During rotations, separate **new encrypt/wrap/sign** from **historical decrypt/unwrap/verify**, never destroy keys while backups depend on them, and never trust compromised keys. Tying activation to **symmetric/asymmetric crypto, signatures, DEK/KEK, envelope encryption, IAM, audits, and the full key lifecycle** transforms timely key usage into a verifiable assurance rather than a passive date field.
