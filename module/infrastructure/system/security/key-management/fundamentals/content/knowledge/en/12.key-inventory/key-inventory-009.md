# Expiration Time — Key Expiration Milestones in Key Inventory

Within the **Key inventory** chapter of the **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS** module, **expiration time** is a recorded milestone defining **when a cryptographic key is no longer permitted for a designated purpose or policy**. It is one of the most critical fields in a *key inventory*: if an organization does not know which keys are nearing expiration, who owns them, what data they protect, and whether replacements exist, rotation and revocation become reactive.

However, "key expired" **does not mean "all operations using the key must stop,"** and certainly does not mean "destroy the key immediately." A **private signing key** may expire for issuing new signatures while its public key remains needed to verify historical signatures; a **KEK** may stop wrapping new DEKs while still needed to unwrap DEKs from backups; an **AES DEK** may stop encrypting new data while still needed to decrypt stored records. Furthermore, **expirations of certificates, JWTs, API secrets, and key material** are distinct concepts even when related.

This lesson connects key-expiration tracking to the **key lifecycle from creation, provisioning, storage, usage, and rotation to revocation and destruction**, uniting symmetric/asymmetric cryptography, digital signatures, KMS/HSM, envelope encryption, IAM, and auditing.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain `expiration time` in **key inventory** and distinguish it from `activationTime`, `rotationDueAt`, `deactivatedAt`, `retentionUntil`, and `destroyAfter`.
- Distinguish **protection cryptoperiod**, historical processing/verification lifetimes, certificate validity, and token expiration.
- Define precisely which operations are blocked on expiration: `Encrypt`, `Sign`, `Wrap`, `GenerateMac`, or establishing new sessions.
- Design an inventory schema incorporating **key ID/version, purpose, owner, algorithm, state, expiration**, ciphertext links, and trusted time sources.
- Build workflows for **pre-expiration alerting, key rotation, and post-cutover verification** across DEK/KEK, signing keys, HMAC keys, and recipient keys.
- Use Java 17 `Instant`, `Clock`, and policy rules to check expiration consistently while avoiding timezone skew and boundary bugs.
- Handle expired-key incidents where historical data must still be read without allowing stale keys to protect new writes.

## 2. What Does Expiration Time Actually Describe?

At the inventory level, an `expiresAt` field typically answers: **starting from when is a key barred from continuing a specific set of operations?** Yet that operation set must be spelled out explicitly in **key policy**; otherwise `expiresAt` becomes ambiguous, causing one system to reject `Sign` while another rejects `Verify` too.

For example, consider a signing key generated 2026-01-01, activated 2026-01-02, and valid for signing until 2026-07-01:

```text
2026-01-01           2026-01-02                2026-07-01
    |                     |                         |
    v                     v                         v
 Generated             Activated               Signing expires
    |---------------------|=========================|
                           Allowed to sign new objects

After 2026-07-01:
  - Creating new signatures with this private signing key is forbidden.
  - Previously created signatures may still need the public key to verify.
  - Retention periods for evidence/certificates need not match 07-01.
```

The dates above merely illustrate phrasing; persisted systems need **full timestamps, explicit timezones, and exact boundary operators**.

### 2.1. Three Commonly Conflated Timeframes

| Concept | Question Answered | Example |
| --- | --- | --- |
| **Protection cryptoperiod** | Until when may the key create **new cryptographic protections**? | Allow `Sign` or `Encrypt` until `protectionExpiresAt`. |
| **Processing / verification lifetime** | Until when may or must old data be **decrypted/verified**? | KEK remains usable for `Unwrap` on historical wrapped DEKs; public key continues `Verify`. |
| **Retention / destruction schedule** | How long must **keys/evidence be kept** before destruction is allowed? | Retain KEK until dependent backups clear and legal holds end. |

These three dates cannot be auto-derived from one another. **Never set `destroyAt = protectionExpiresAt`** without first inventorying dependent data.

### 2.2. Distinguishing Metadata Milestones

| Suggested Inventory Field | Meaning | Is It "Expiration"? |
| --- | --- | --- |
| `createdAt` | When key material or key record was created. | No. |
| `activatedAt` | When usage starts per policy. | No; marks start of usage window. |
| `notBefore` | Earliest effective boundary per policy/protocol. | No; lower bound. |
| `rotationDueAt` | Operational target date to **stage or switch keys**. | Not necessarily; often earlier than hard cutoff. |
| `protectionExpiresAt` | Cutoff **ending creation of new protections**. | **Yes**, when business defines expiration that way. |
| `processingUntil` | Cutoff for supporting historical data reads per policy. | A separate expiration requiring its own rules. |
| `deactivatedAt` | Actual timestamp when state transitioned to deactivated. | An observed event; may occur before or after cutoff. |
| `certificateNotAfter` | PKI X.509 certificate expiration. | Yes, yet it is **certificate expiry**, not raw key expiry. |
| `tokenExpiresAt` | Expiration of a specific JWT or session token. | Yes, yet it is **token expiry**, not signing-key expiry. |
| `retentionReviewAt` | Scheduled check on keeping vs. destroying key/records. | Does not authorize deletion on its own. |
| `scheduledDeletionAt` | Scheduled deletion timestamp in KMS. | Execution schedule for destruction, often with a waiting window. |
| `destroyedAt` | Timestamp confirming destruction within governed scope. | Historical event, not a future expiration. |

These field names are an **illustrative schema**, not identical attribute names across every KMS/HSM vendor.

## 3. Expiration Time Is Not Automatically Key State

A **database timestamp** does not halt key operations on its own. If a workload retains direct `Encrypt` or `Sign` access on the KMS, it can keep calling the API even after `expiresAt` passes in the registry. Distinguish four layers:

- **Policy timestamp**: e.g., `protectionExpiresAt = 2026-12-01T00:00:00Z`.
- **Logical key inventory state**: `ACTIVE`, `DEACTIVATED`, `SUSPENDED`, `COMPROMISED`, `ARCHIVED`, `DESTROYED` per organizational architecture.
- **KMS/HSM provider state**: enabled/disabled flags, IAM policies, scheduled deletion, pending-import status, and provider-enforced operation bounds.
- **Business authorization**: whether an actor may use the key to sign a given object or decrypt a given tenant.

```mermaid
flowchart TD
    A["Key inventory: purpose + protectionExpiresAt"] --> B{"Expired?"}
    B -->|"No"| C["Check IAM, tenant, algorithm, key state"]
    C --> D["Allow new operation if all valid"]
    B -->|"Yes"| E["Deny new protection"]
    E --> F{"Historical data processing needed?"}
    F -->|"Yes"| G["Allow Decrypt/Unwrap/Verify only per historical policy"]
    F -->|"No"| H["Assess archive/destroy"]
    G --> H
    D --> I["Audit + metrics"]
    G --> I
    E --> I
```

**Never equate expiration with a blanket disable.** Calling `DisableKey` in many KMSes blocks **both decrypt and encrypt**; using it to halt new writes without preserving a historical-read path can break decryption of legacy data.

### 3.1. Expired, Deactivated, Suspended, Revoked, Destroyed

| Event / State | Common Cause | Typical Impact |
| --- | --- | --- |
| **Expired per policy** | Reached `protectionExpiresAt`. | Bars new protections; technical state transition might not have run yet. |
| **Deactivated** | Key exited new-protection phase. | Bars new `Encrypt`/`Sign`; historical read/verify may remain open. |
| **Suspended** | Paused for investigation or ops. | Often blocks all operations depending on risk, beyond simple expiry. |
| **Compromised** | Private/secret key suspected leaked or abused. | Triggers incident response; expiry does not recover lost secrecy. |
| **Certificate revoked** | PKI revokes trust in certificate. | Verifiers must apply revocation policy and historical signing-time evidence. |
| **Destroyed** | Key material eliminated. | Secret-key decrypt/unwrap stops permanently; public key can still verify. |

**Expiration and key compromise are separate issues.** If a key leaks before `expiresAt`, never wait for the scheduled expiration date to respond.

## 4. Expiration Time Varies by Key Type

You cannot apply one uniform cutoff action across every type of key.

| Key Type | What Must Stop at End of Protection Cryptoperiod | What May Still Be Required |
| --- | --- | --- |
| **AES DEK** | Encrypting new objects/messages under the old DEK. | Decrypting old ciphertexts until deleted or re-encrypted. |
| **Symmetric KEK** | Wrapping new DEKs under the old KEK. | Unwrapping historical DEKs or rewrapping onto a new KEK. |
| **HMAC key** | Generating new MAC tags under the old secret. | Verifying recent old tags in a bounded window with anti-replay. |
| **Private signing key** | Signing new JWTs, documents, manifests. | Private key usually unneeded to verify old signatures. |
| **Public verification key** | Does not directly hold a signing-creation limit. | Verifying old signatures and trust evidence as long as needed. |
| **RSA/KEM recipient private key** | Acting as target for **new** key establishment/hybrid encryption per policy. | Decrypting/decapsulating ciphertexts previously sent to the old public key. |
| **Ephemeral ECDH private key** | Reuse across new sessions after session ends. | Typically discarded immediately post-handshake. |
| **Root/KDF key** | Deriving new child keys for an expired purpose. | Re-deriving old child keys if architecture requires. |

For instance, when `JWT-sign-v3` expires for signing, the issuer switches to `v4`, yet JWKS may keep publishing **public key v3** long enough to verify valid unexpired tokens. Conversely, if an **HMAC webhook key** expires, the verifier still needs **the secret itself** during any overlap window—raising risk if that secret leaks.

### 4.1. Certificate Expiration Differs from Private Key Expiration

X.509 certificates carry `NotBefore` and `NotAfter`, bounding **PKI certificate validity** rather than commanding private-key self-destruction. Depending on the system, the underlying key pair may persist, retire, or receive a new certificate.

Long-term document signatures issued before certificate expiry may need **signing-time proof and certificate status at that time** for archival verification. Never rely on `certificateNotAfter` alone to destroy a private key or invalidate all historical signatures. Likewise, a signer-claimed `signedAt` field **does not become a trusted timestamp**.

### 4.2. JWT Expiration Differs from Signing Key Expiration

In JWT/JWS:

- The `exp` claim governs **the token's lifetime**, enforced by verifiers.
- `kid` selects a candidate public key **from a trusted issuer's key set**, never proving trust by itself.
- `signingKey.protectionExpiresAt` governs **until when the issuer may sign new tokens** with that private key.
- JWKS/public keys may stay published **past signing expiry**, factoring in max token TTL, clock skew, JWKS caching, and revocation policy.

**Never treat token `kid` as an arbitrary URL to fetch untrusted keys.** Verifiers must enforce trusted issuers, algorithm allowlists, `aud`, `iss`, `exp`, `nbf`, and trust policies.

## 5. Designing an Inventory Schema with Clear Expiration Semantics

An inventory record must go beyond `keyName` and `expirationDate`. It should answer: **which key, located where, owned by whom, serving what purpose, expiring when, replaced by what, used by whom, and with what open dependencies?**

Illustrative **logical schema** (not vendor-specific JSON):

```json
{
  "keyId": "billing/kek-v3",
  "providerKeyRef": "kms://region-a/account-x/key/uuid-v3",
  "version": "3",
  "owner": "billing-security",
  "environment": "production",
  "tenantScope": "billing",
  "purpose": "wrap-dek",
  "algorithm": "AES-256",
  "origin": "provider-generated",
  "state": "ACTIVE",
  "createdAt": "2026-01-10T09:00:00Z",
  "activatedAt": "2026-01-15T00:00:00Z",
  "rotationDueAt": "2026-11-15T00:00:00Z",
  "protectionExpiresAt": "2026-12-01T00:00:00Z",
  "processingUntil": null,
  "retentionReviewAt": "2027-03-01T00:00:00Z",
  "replacementKeyId": "billing/kek-v4",
  "dependencyManifestRef": "inventory/billing/kek-v3/dependencies",
  "policyVersion": 8,
  "lastReconciledAt": "2026-11-28T00:00:00Z",
  "metadataSource": "kms-plus-approved-registry"
}
```

**Note:** `processingUntil: null` must carry explicit policy semantics—such as "undetermined due to active dependencies"—**never automatically interpreted as perpetual decryption permission**. `providerKeyRef` is a dummy reference, not a live KMS address. Never store plaintext keys or DEKs in inventory.

### 5.1. Essential Field Groups and Sources of Truth

| Metadata Group | Examples | Trusted Sources to Consider |
| --- | --- | --- |
| **Identity** | Actual key ID, version, provider ref, aliases | KMS/HSM plus internal registry; avoid relying solely on mutable aliases. |
| **Classification** | Algorithm, key type, size/curve, purpose, exportability | Provider metadata and approved policy. |
| **Ownership** | Owner, service, environment, tenant | Controlled CMDB/asset registry and IAM. |
| **Lifecycle** | State, created/activated/deactivatedAt | Governance events, audits, and key registry. |
| **Policy Deadlines** | `rotationDueAt`, `protectionExpiresAt`, `processingUntil` | Policy version and approvals; never guess from key name. |
| **Dependencies** | DEKs/wrapped objects, backup manifests, JWKS/cert consumers | Data inventory, object metadata, service dependencies. |
| **Operations** | Last used, last reconciled, alert owner, incident ref | Appropriately retained audits/telemetry. |
| **Compliance** | Retention, legal hold, deletion approval | Records policy and approved workflows. |

**Never conflate `alias` with `actualKeyId`.** An alias like `current-signing` can switch from v3 to v4. Historical ciphertexts/signatures need the **actual key** that protected them, not just the active alias.

### 5.2. Which Timestamp Is Authoritative?

Inventories aggregate KMS/HSM, trust registries, PKI, apps, and backup systems—whose expiration meanings can diverge:

- **Provider expiration**: some platforms set expiry on imported key material, certificates, or service-managed lifetimes. Never assume every KMS has `expiresAt` or automatically blocks every operation past that date.
- **Policy expiration**: organization sets `protectionExpiresAt` per cryptoperiod/purpose independently of provider features.
- **Observed effective state**: what operations do live IAM, aliases, and key state currently allow?
- **Certificate/JWT expiration**: expiry of individual credentials or artifacts, not automatically updating the key registry.

Track `source`, `policyVersion`, `lastReconciledAt`, reconciliation status, and **drift** alerts. If policy says expired while KMS still permits `Sign`, treat it as a **control failure to fix**, not "still valid because the API succeeded."

## 6. Defining Unambiguous Time Comparisons

When enforcing `expiresAt`, define a **half-open** validity interval:

\[
[\text{activatedAt}, \text{protectionExpiresAt})
\]

That is, new protection operations are permitted only when:

\[
\text{activatedAt} \leq \text{now} < \text{protectionExpiresAt}
\]

At the **exact instant `protectionExpiresAt`**, new-creation permission **expires**. This avoids the off-by-one bug where a request arriving right at midnight passes a `<=` expiration check.

### 6.1. UTC, Timezones, and DST

- Persist timestamps in **UTC** (e.g., `2026-12-01T00:00:00Z`) or explicit offset formats.
- Use **`Instant`** for machine-to-machine security checks; convert to local timezones only for display.
- Avoid bare dates like `2026-12-01` lacking "start of day or end of day, and in which timezone?"
- When policy specifies end-of-business-day in a local region, **pre-convert to `Instant`** respecting DST/calendar rules so individual nodes never interpret locally.
- Synchronize server clocks and monitor drift. Never trust client-supplied `now` for authorization.
- Specify **protocol-specific clock skew** explicitly; never silently pad expiration windows with global grace periods for new writes.

### 6.2. Pre-Expiration Warnings vs. Overdue Usage

Alerts can trigger at **90/30/7 days** or cadences suited to rotation frequency. These are **operational examples**, not universal rules; short-lived session keys or multi-day certs require tailored schedules.

A **grace period** for historical data (e.g., verifying recently issued tokens) must never mean allowing **new signing** past `protectionExpiresAt`. Separate permissions:

```text
now < protectionExpiresAt:
  Sign/Encrypt new -> check IAM/purpose/state

now >= protectionExpiresAt:
  Sign/Encrypt new -> DENY

Historical Verify/Decrypt:
  Decided independently per processing policy,
  verified object metadata, and business authorization.
```

## 7. Scheduling Alerts and Rotations from Inventory

An inventory delivers value when it drives proactive rotation, not passive reporting.

```mermaid
flowchart TD
    S["Scheduler scans governed keys"] --> R["Reconcile provider + policy + dependencies"]
    R --> C{"Metadata complete and fresh?"}
    C -->|"No"| E["Alert missing owner/expiry/drift"]
    C -->|"Yes"| T["Compute time-to-expiry via UTC Instant"]
    T --> U{"Protection cryptoperiod expired?"}
    U -->|"Yes"| F["Block new protection + incident/workflow"]
    U -->|"No"| W{"Within alert threshold?"}
    W -->|"Yes"| N["Notify owner + rotation ticket"]
    W -->|"No"| M["Monitor and re-check"]
    N --> P["Provision new key, ready consumers"]
    P --> Q["Cut over new writes/signs"]
    Q --> V["Verify historical read/verify + audit"]
    V --> D["Deactivate old key + retain per dependencies"]
```

### 7.1. Responsibilities of an Alerting Job

1. **Read authorized inventory** including `actualKeyId`, owner, state, expiration, source, and reconciliation timestamp.
2. **Exclude or branch cleanly** on destroyed keys per policy; compromised keys go through incident workflows rather than routine reminders.
3. **Compute remaining duration** via trusted server clocks, handling already-expired keys.
4. **Emit actionable notifications**: key ref, purpose, deadline, blast radius, dependencies, replacement readiness.
5. **Deduplicate alerts** by key ID/version and threshold so scheduler runs do not spam thousands of identical emails.
6. **Escalate** when expiration nears without a replacement key or owner sign-off.
7. **Reconcile live state** at providers and app boundaries to verify new `Sign`/`Encrypt` is truly blocked at expiry.
8. **Audit** all edits to `expiresAt`, policy changes, extension exceptions, and rotation tasks.

Never let an alerting job automatically **delete keys** because `expiresAt <= now`. Destruction is a separate approved action requiring proof that no data or backups remain dependent.

### 7.2. Sample Monitoring Inventory Table

| Key ID | Purpose | Protection Expires | Owner | Operational Status |
| --- | --- | --- | --- | --- |
| `payments/sign-v4` | Sign new payment orders | `2027-01-15T00:00:00Z` | Identity/security team | Schedule v5 creation and early public key publication. |
| `billing/kek-v3` | Wrap new invoice DEKs | `2026-12-01T00:00:00Z` | Billing security | Prepare cutover to v4; inventory tracks legacy wrapped DEKs. |
| `partners/acme-hmac-v2` | Generate webhook MAC | `2026-12-10T00:00:00Z` | Partner integration | Coordinate key ID and overlap window with partner. |
| `archive/dek-v1` | Decrypt stored records | **New protection expired** | Records/security team | Archive; historical decrypt only under approval. |

Dates and key names here are **fictitious examples**, not live enterprise data.

## 8. Java 17: Checking Expiration and Pre-Expiry Alerts

Java 17 provides `Instant`, `Duration`, `Clock`, and `record` for testable time policies. The snippet below:

- Allows **new protection** only while `ACTIVE` within `[activeFrom, protectionExpiresAt)`.
- Computes alert levels from `rotationDueAt` and lead time.
- Emphasizes that **historical processing is a separate decision**, not implicitly allowed post-expiry.
- Skips real KMS/crypto APIs, illustrating a pure **policy gate**.

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.Objects;

public final class KeyExpirationDemo {
    enum State { PENDING, ACTIVE, DEACTIVATED, SUSPENDED, COMPROMISED, DESTROYED }
    enum Alert { NONE, ROTATION_DUE, EXPIRING_SOON, EXPIRED }

    record KeyMetadata(
            String actualKeyId,
            String purpose,
            State state,
            Instant activeFrom,
            Instant rotationDueAt,
            Instant protectionExpiresAt) {
        KeyMetadata {
            Objects.requireNonNull(actualKeyId);
            Objects.requireNonNull(purpose);
            Objects.requireNonNull(state);
            Objects.requireNonNull(activeFrom);
            Objects.requireNonNull(rotationDueAt);
            Objects.requireNonNull(protectionExpiresAt);
            if (!activeFrom.isBefore(protectionExpiresAt)) {
                throw new IllegalArgumentException("Invalid cryptoperiod");
            }
        }
    }

    static boolean mayCreateNewProtection(KeyMetadata key, Clock clock) {
        Instant now = clock.instant(); // Decisions rely on server clock
        return key.state() == State.ACTIVE
                && !now.isBefore(key.activeFrom()) // now >= activeFrom
                && now.isBefore(key.protectionExpiresAt()); // now < expiry
    }

    static Alert alert(KeyMetadata key, Clock clock, Duration leadTime) {
        Instant now = clock.instant();
        if (!now.isBefore(key.protectionExpiresAt())) {
            return Alert.EXPIRED;
        }
        if (!now.plus(leadTime).isBefore(key.protectionExpiresAt())) {
            return Alert.EXPIRING_SOON;
        }
        if (!now.isBefore(key.rotationDueAt())) {
            return Alert.ROTATION_DUE;
        }
        return Alert.NONE;
    }

    public static void main(String[] args) {
        KeyMetadata key = new KeyMetadata(
                "billing/kek-v3", "wrap-dek", State.ACTIVE,
                Instant.parse("2026-01-15T00:00:00Z"),
                Instant.parse("2026-11-15T00:00:00Z"),
                Instant.parse("2026-12-01T00:00:00Z"));

        Clock before = Clock.fixed(
                Instant.parse("2026-11-28T12:00:00Z"), java.time.ZoneOffset.UTC);
        Clock atExpiry = Clock.fixed(
                Instant.parse("2026-12-01T00:00:00Z"), java.time.ZoneOffset.UTC);

        System.out.println("Before expiry: " +
                mayCreateNewProtection(key, before));   // true
        System.out.println("At expiry: " +
                mayCreateNewProtection(key, atExpiry)); // false
        System.out.println("Alert before: " +
                alert(key, before, Duration.ofDays(7))); // EXPIRING_SOON
        System.out.println("Alert at expiry: " +
                alert(key, atExpiry, Duration.ofDays(7))); // EXPIRED

        // Historical Decrypt/Unwrap eligibility must NOT be inferred above.
        // Separate policy and IAM belong at the crypto/KMS execution point.
    }
}
```

**Expected output:**

```text
Before expiry: true
At expiry: false
Alert before: EXPIRING_SOON
Alert at expiry: EXPIRED
```

### 8.1. Example Limitations

- `State.ACTIVE` and time bounds are **insufficient** alone for production encryption/signing rights. Verify actor, tenant, key purpose, algorithm, capability, approvals, and live KMS/HSM permissions.
- `Clock.fixed` keeps tests deterministic; production uses a **managed server clock** such as `Clock.systemUTC()` with drift monitoring.
- The demo omits **cross-region clock skew, policy caching, TOCTOU**, and in-flight requests spanning the cutoff boundary. Define exact check-time and execution-point semantics.
- `now.plus(leadTime)` assumes policy-configured non-negative `leadTime`; production must guard against negative or overflowing untrusted inputs.
- `alert` never transitions keys to `DEACTIVATED`, calls `DisableKey`, or deletes keys—those belong in **approved workflows**.
- Alert calculation reflects only the metadata snapshot read. If records are stale or lack owners, **raise inventory quality alerts** rather than assuming zero alerts means safe.
- Java alone does not enforce provider key limits. Pair policy gates with IAM, key policies, or execution-point APIs.

## 9. Pre-Expiration Rotation for DEK/KEK and Envelope Encryption

A storage architecture uses:

```text
Plaintext ---- AES-GCM(DEK-v3) ----> data ciphertext + tag + nonce
                      |
                      +---- Wrap with KEK-v2 ----> wrapped DEK

Inventory:
  DEK-v3: protectionExpiresAt (stop encrypting new records after cutoff)
  KEK-v2: protectionExpiresAt (stop wrapping new DEKs after cutoff)
```

**The two keys can expire on different schedules** and trigger different workflows:

- **DEK expires for protection:** stop encrypting new records under the old DEK. If legacy data remains needed, keep decryption available or schedule re-encryption.
- **KEK expires for protection:** stop wrapping new DEKs under the old KEK. Legacy wrapped DEKs may still need unwrapping or rewrapping prior to KEK destruction.
- **KEK rotation:** can rewrap the same DEK under a new KEK without rewriting payload ciphertexts.
- **DEK rotation:** replacing the content-protecting DEK typically requires re-encrypting payloads with a new DEK, nonce, and tag.

**KEK expiry does not destroy DEKs**, and DEK expiry does not immediately revoke decryption rights over historical ciphertexts.

### 9.1. Pre-Expiration Runbook for a KEK

1. **T-90/T-30 per policy:** inventory enumerates expiring KEKs plus all dependent wrapped DEKs, backups, regions, and owners.
2. Generate a **new KEK** in KMS/HSM via approved procedures; register key ID/version, purpose, and permissions.
3. Cut over all wrap writers/services—including queues, batch jobs, and secondary regions—to the new KEK.
4. Confirm records persist the **actual wrapping KEK reference**, not just a `current` alias.
5. Block new `Wrap` calls on the old KEK at enforcement points; if keeping historical `Unwrap`, narrow grants by workload/tenant/object.
6. Rewrap legacy DEKs where supported by policy and infrastructure; process in checkpointed, rollback-safe batches.
7. Test restoring ciphertexts from backups/cold storage prior to scheduling old KEK deletion.
8. Log audit trail: actor, `oldKeyId`, `newKeyId`, migrated counts, remaining dependencies, outcome, and approval.

**Never call `DisableKey` blindly** if it breaks `Decrypt`/`Unwrap`. On suspected **KEK compromise**, routine rotation and rewrapping alone may fall short if an attacker already unwrapped old DEKs; assess re-encrypting under new DEKs and historical exposure.

## 10. Pre-Expiration Rotation for Signing Keys and Certificates

### 10.1. JWT Signing Keys

An issuer runs `auth-sign-v2` with a `protectionExpiresAt` cutoff:

```mermaid
sequenceDiagram
    participant Admin as Key administrator
    participant KMS as KMS/HSM
    participant Issuer as Token issuer
    participant JWKS as Trusted JWKS
    participant Verify as Verifier
    Admin->>KMS: Create key pair v3 and test sign/verify
    KMS-->>Admin: actual keyId v3 + public key
    Admin->>JWKS: Publish public v3 alongside v2
    Verify->>JWKS: Refresh cache
    JWKS-->>Verify: public v2 + public v3
    Admin->>Issuer: Cut over new token signing to v3
    Issuer-->>Verify: New token kid=v3
    Verify->>Verify: Verify v3 per issuer/policy
    Admin->>KMS: Disable new Sign on v2 before or at expiry
    Note over Verify: Old v2 tokens may stay valid per TTL
    Admin->>JWKS: Retire v2 after TTL, cache, and policy clear
```

Verification checks:

- New public keys are **published and cached** before the issuer signs with the new private key.
- After v2 expires, no **new tokens** may be signed with v2; an overlap window for legacy tokens never permits new signing.
- Verifiers validate signatures alongside `iss`, `aud`, `exp`, `nbf`, issuer trust, and algorithm allowlists—never trusting `kid` alone.
- If v2's private key is **compromised**, invalidate tokens and rotate trust urgently rather than waiting out normal TTLs.

### 10.2. TLS Certificates and PKI

For TLS or X.509 systems, link in inventory:

```text
certificateId
    -> NotBefore / NotAfter
    -> public key fingerprint
    -> private key reference (if managed)
    -> service hostname/SAN, owner, deployment targets
    -> CA/issuer chain, renewal status, revocation status
```

Pre-`NotAfter` alerts must verify that renewed certificates are **actually deployed and served** across all endpoints, not merely "issued." A renewed certificate may use a **new key pair** or follow policy-specific procedures as an independent PKI decision. Certificate expiration does not imply key-material deletion or invalidate long-term archival signatures automatically.

## 11. HMAC Secrets, Tokens, and Short-Lived Keys

### 11.1. HMAC Webhooks

An HMAC secret shared with a partner needs a coordinated rotation schedule:

```text
Before cutoff:
  sender generates HMAC with secret v1
  receiver verifies with secret v1

Controlled overlap:
  sender switches new tags to secret v2
  receiver accepts v1/v2 within bounded overlap window
  every request includes keyId + timestamp + requestId
  all critical fields sit inside MAC input

After cutoff:
  stop creating new tags with v1
  stop verifying v1 once overlap window closes
  revoke/destroy v1 after dependencies clear
```

When an HMAC key expires, **checking secret validity alone does not stop replay**. Yesterday's valid tag can still be replayed unless you verify timestamps, nonces/request IDs, idempotency, and business permissions. Never trust a request `keyId` unless bound to an authenticated partner/tenant.

### 11.2. Access Tokens, Refresh Tokens, and Session Secrets

Tokens often carry **very different TTLs** than signing keys:

- **JWT access tokens** carry their own `exp`, often orders of magnitude shorter than the signing key's lifetime.
- **Refresh tokens** maintain dedicated rotation, revocation, and storage policies.
- **Session secrets / random bearer tokens** require lifetimes, privilege scopes, transport/storage protection, and revocation.
- **KMS data keys / ephemeral session keys** may live very briefly, making them poor fits for long-term KEK alerting jobs.

Never apply one blanket "30-day pre-expiry alert" to ephemeral keys and multi-year KEKs alike. Classify **key duration classes** and prioritize alerts by impact.

## 12. Handling Legacy Data Post-Expiration

### 12.1. Proving Historical Data Legitimacy

Suppose a DEK expired for new encryption at `T`. If a client submits a ciphertext claiming `createdAt < T`, never blindly accept it as legacy data. An attacker could backdate the timestamp to bypass policy.

Rely instead on:

- Server-recorded object metadata from trusted storage.
- Key ID/algorithm/purpose and version **authenticated** with the envelope.
- AEAD tags and AAD binding tenant, object ID, and schema/version where appropriate.
- Tamper-resistant inventory or event logs recording creation/ingest time.
- Business authorization and historical-processing policies.

**Successful decryption alone does not prove an object predates expiration.** Historical assurance may require manifests, signed logs, and independent trusted timestamps.

### 12.2. Archiving and Destruction

Once a key reaches protection cryptoperiod expiration:

1. Transition the key to **deactivated** per policy, blocking new protections.
2. If ciphertexts or records still require reading, maintain a **controlled read/verify path** or complete migration.
3. For asymmetric signature verification alone, retain **public keys/evidence** rather than private keys.
4. Check **retention reviews** and legal holds; inventory backups and cross-region replicas.
5. **Destroy** only after dependencies and obligations clear, backed by approvals and destruction evidence.

An **expired** key still kept to decrypt backups is **not an "inventory bug"** when properly marked deactivated/archived under a valid historical-read policy. The bug is when **nobody knows why it remains**, or when it can still encrypt/sign new writes past cutoff.

## 13. Inventory Data Quality and Drift Controls

Accurate timestamps mean little if the inventory is **unreliable or incomplete**.

### 13.1. Drift and Anomalies to Detect

| Drift / Anomaly | Risk | Handling |
| --- | --- | --- |
| Key `ACTIVE` yet `protectionExpiresAt < now`. | New data may be created under an expired key. | Block new writes, alert owner, verify KMS/IAM. |
| Missing owner or policy version. | Nobody accountable for rotation or exceptions. | Route to remediation queue; require owner assignment. |
| `createdAt` after `activatedAt`, or expiry before activation. | Corrupted metadata; comparisons may fail. | Validate and quarantine record; never guess fixes. |
| Alias `current` points elsewhere than registry records. | Services may pick wrong key or corrupt audits. | Reconcile actual key IDs and deployment targets. |
| Provider key disabled while registry says `ACTIVE`. | Encrypt/decrypt outage or unmonitored state change. | Investigate drift and reconcile live state. |
| Certificate renewed yet endpoint serves old cert. | Imminent TLS outage despite closed ticket. | Inspect live deployments and served certificates. |
| Stale `lastReconciledAt`. | Expiry alerts miss new keys or state changes. | Enforce sync SLAs and stale-data alerts. |
| Expiring key lacks `replacementKeyId`. | Unprepared rotation. | Escalate prioritized by blast radius. |
| Expired KEK still receiving new `Wrap` calls. | Policy breach; new dependencies pile onto stale key. | Block at KMS/proxy; hunt bypass paths. |
| Key slated for destruction while dependency manifest has objects. | Permanent decryption loss. | Halt destruction, rewrap/re-encrypt, run restore drill. |

### 13.2. Alerts Must Drive Action

Actionable alerts include **key ID/version, purpose, owner, expiration, time remaining, consuming services, impact tier, replacement status, and next steps**. Never include secrets, DEKs, or plaintext in emails, tickets, or telemetry.

For example:

```text
Alert: KEY_EXPIRATION_WITHOUT_REPLACEMENT
Key: billing/kek-v3
Purpose: wrap-dek
Protection expires: 2026-12-01T00:00:00Z
Owner: billing-security
Dependency: 43,000 wrapped DEKs (inventory example)
Action: Create/activate replacement KEK, move new wraps,
        validate historical unwrap, plan rewrap.
```

Counts above are **fictitious examples**, not live system metrics.

## 14. Permissions, Auditing, and Operational Security

### 14.1. Who Can Change Expiration Time?

Altering key expiration is a **high-impact security action**. If a workload can push its own `protectionExpiresAt` from tomorrow to next year, cryptoperiod policy collapses.

Sample separation of roles:

| Role | Appropriate Permissions | Denied by Default |
| --- | --- | --- |
| **Key owner** | Propose cryptoperiod/rotation per use case. | Self-extending expiry without approval. |
| **Security policy approver** | Approve expiry updates, exceptions, risk acceptance. | Reading plaintext secrets unless required. |
| **Key administrator** | Apply approved state/key-policy changes. | Arbitrary business-transaction signing. |
| **Writer/Signer workload** | Use active keys per purpose/tenant. | Editing expiry metadata, policies, or deleting keys. |
| **Reader/Verifier workload** | Process historical data within authorized scope. | Bypassing blocks to protect new writes with expired keys. |
| **Auditor** | Inspect inventory changes, logs, rotation status. | Exporting private keys or modifying grants. |

Audit events to capture:

- `KEY_EXPIRATION_SET` / `KEY_EXPIRATION_CHANGED` with before/after times, requester, and approver;
- `KEY_ROTATION_STARTED`, `KEY_ACTIVATED`, `KEY_DEACTIVATED`, `KEY_DESTROY_SCHEDULED`;
- `Sign/Encrypt/Wrap` attempts against expired keys (both denied calls and detected bypasses);
- Anomalous historical `Decrypt/Unwrap/Verify` post-expiry;
- Changes to IAM, aliases, key policies, certificate/JWKS distribution, and inventory sync sources.

Never log **private keys, HMAC secrets, plaintext DEKs, seeds, sensitive plaintext, or bearer tokens**. Key IDs and metadata may be non-secret yet still require integrity protection and access control.

### 14.2. Expiry Extensions

Sometimes teams miss a rotation deadline and request extending `protectionExpiresAt`. This is **never a free operation**: evaluate justification, algorithm risk, impacted data volume, unpatched systems, shortest viable window, and authoritative approvers.

Proper workflow:

1. Submit a change request detailing rationale and impact.
2. Check for compromise indicators; if suspected, **never substitute an extension for incident response**.
3. Approve a strictly time-bound exception with versioned policy and audit trail.
4. Ensure all enforcement points receive the updated policy consistently.
5. Track the new deadline, escalations, and real rotation delivery.
6. Never chain endless extensions as a substitute for key management.

**Never edit timestamps directly in the database** just to silence alerts without architectural/operational controls.

## 15. Integrated Scenario: Invoicing, Token Issuance, and Webhooks

A Java platform runs three protection flows:

**Flow A — Encrypted invoices:** generates AES-GCM DEKs wrapped under KMS KEKs. Inventory tracks KEK expiry for new `Wrap` and DEK expiry for new `Encrypt`, plus ciphertext and backup dependencies. When a KEK nears expiry, a new KEK is provisioned and writers switch; historical records rewrap appropriately before considering old KEK destruction.

**Flow B — JWTs:** creates signing key pairs in KMS/HSM. Inventory tracks `signing.protectionExpiresAt`, while `exp` belongs to each JWT. The signer cuts over after public keys publish via trusted JWKS. Verifiers validate older tokens per TTL, caching, and policy without retaining private signing keys long-term merely for historical tokens.

**Flow C — Webhooks:** uses per-partner HMAC-SHA256 secrets. Approaching expiry, teams coordinate cutover; senders generate new tags solely with the new secret, while receivers honor old keys briefly inside an anti-replay overlap window.

```text
Daily Key Inventory Tasks:
  - Reconcile actual key IDs, states, and policy timestamps.
  - Compute alerts per purpose, SLA, and owner.
  - Spot expired keys still creating new protections.
  - Track migration/rewrap progress and dependencies.
  - Verify recovery paths before destroying old keys.

Do NOT:
  - Bulk-disable KMS keys upon seeing database expiresAt.
  - Pull public verification keys the instant signing expires.
  - Let a token's longer exp extend the signing key's cryptoperiod.
  - Send raw keys around for operators to "extend" manually.
```

If the KMS suffers an outage right at rotation, the system must have clear **fail-closed** policies, resilience plans, and legacy-read handling. Never spin up an unmanaged KEK, downgrade algorithms, or silently extend lifetimes to work around outages.

## 16. Common Mistakes

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Sharing one `expiresAt` field for certs, tokens, and key material. | Wrong access cutoffs causing outages or over-broad trust. | Separate milestones per object and purpose. |
| Treating `expiresAt` = `destroyAt`. | Loss of ciphertext/backup readability or historical evidence. | Dependency inventory, retention checks, separate destruction approval. |
| Assuming registry expiry blocks KMS automatically. | Authorized services keep signing/encrypting with expired keys. | Enforce at KMS/IAM/proxy and monitor telemetry. |
| Calling `DisableKey` to block new encryption without handling legacy reads. | Historical data outage. | Verify provider behavior; separate read/write policies. |
| Saving timezone-less dates like `2026-12-01` for nodes to interpret. | Inconsistent early/late expirations. | UTC `Instant`, clear boundary rules, explicit timezone conversions. |
| Allowing `now == expiresAt` for new signatures. | Violates cryptoperiod on boundary. | Enforce `now < expiresAt` half-open intervals. |
| Extending expiry without approval/audit just to silence alerts. | Loss of lifecycle governance. | Change approvals, versioned policy, new expiry, rotation SLA. |
| Trusting client-supplied `createdAt` to allow historical decryption. | Backdating and policy bypass. | Server-authenticated metadata and trusted clocks. |
| Tracking only `current` alias without actual key IDs. | Cannot locate keys for old ciphertexts/signatures. | Persist versions, actual key IDs, and references in envelopes. |
| Deleting JWKS public keys right when signing expires. | Valid unexpired tokens fail verification. | Publish-before-use and bounded verification overlap. |
| Letting old HMAC keys verify without replay checks. | Attackers replay valid captured tags. | MAC-protected timestamps, nonces/request IDs, idempotency. |
| Rotating KEK via rewrap and assuming leaked DEKs are safe. | Attacker still decrypts data with captured DEK. | Incident response and DEK replacement/re-encryption as needed. |
| Ignoring backups/cold storage when scheduling destruction. | DR restore failures. | Dependency manifests and restore drills. |
| Expiring-key alerts lacking owner, escalation, or replacement. | Tickets stagnate until production breaks. | Clear owners, SLAs, runbooks, and escalations. |
| Stale inventory reporting "no expiring keys." | Misses new keys or policy changes. | Reconciliation SLAs and stale-metadata alerts. |
| Assuming HSM/KMS solves all lifecycle flaws automatically. | Over-privileged workloads still abuse keys. | Least-privilege IAM, business policies, audits, and monitoring. |

## 17. Checklist for Designing Expiration Time in Key Inventory

1. **Definition:** Does `expiresAt` clearly target protection cryptoperiod, separate from `processingUntil` and `destroyAt`?
2. **Key types:** Are expiry rules tailored for AES DEKs, KEKs, HMAC, signing, recipient/KEM, and session keys?
3. **Time handling:** Are UTC `Instant`, `[activeFrom, expiresAt)` bounds, trusted clocks, and drift rules specified?
4. **Inventory:** Are actual key IDs/versions, owners, purposes, provider refs, algorithms, tenants, states, and metadata sources present?
5. **Source of truth:** Are policy expiry and provider state reconciled, catching drift and stale records?
6. **Alerting:** Do alerts include key-class lead times, owners, escalation, deduplication, and replacement readiness?
7. **Rotation:** Are replacements staged, public keys/certs published before use, and writers cut over cleanly?
8. **Enforcement:** Do all new-protection paths check expiry at execution without stale-cache bypasses?
9. **Historical access:** Can legacy data decrypt/unwrap/verify properly while blocking replay and backdating?
10. **DEK/KEK:** Are rewrap vs. re-encrypt separated, and ciphertexts/backups inventoried before destruction?
11. **IAM:** Who can edit expiry, approve extensions, or rotate/disable/destroy keys? Is separation of duties enforced?
12. **Audit:** Are actor, old/new expiry, policy version, decision, outcome, and request ID logged without secrets?
13. **Incidents:** Do compromised keys trigger incident runbooks instead of waiting for expiry?
14. **Recovery:** Are backup restores and overlap-period signature/token verifications tested?
15. **Destruction:** Does deletion wait for retention/legal hold clearance and approved dependency reviews?

## 18. Self-Check Questions

1. What is `protectionExpiresAt` in a key inventory, and why isn't it equivalent to `destroyedAt`?
2. Distinguish `rotationDueAt`, `deactivatedAt`, `processingUntil`, and `certificateNotAfter`.
3. If `expiresAt = 2026-12-01T00:00:00Z`, is a `Sign` request at that exact instant permitted under a half-open interval?
4. Why might an expired private signing key be destroyed while its public verification key is kept?
5. A JWT has `exp` next year while the signing key expires today. How do those limits interact, and who must block signing new tokens?
6. When a KEK expires for wrapping new keys, why shouldn't you automatically call `DisableKey` if backups still contain DEKs wrapped under it?
7. If inventory shows `ACTIVE` and `protectionExpiresAt` in the past, yet KMS still returns `Sign` success, what kind of issue is this?
8. If a client claims `createdAt` predates expiry, is that enough to allow historical decryption? What evidence is needed?
9. Why shouldn't an identical "30 days before expiry" alert apply to both ephemeral session keys and long-term KEKs?
10. In Java 17, why does `Instant.now().isBefore(expiresAt)` beat string date comparisons or local timezones?
11. What should happen when rotation nears cutoff yet `replacementKeyId` does not exist? Who gets alerted/escalated?
12. When an old HMAC secret remains open for verification only, what controls prevent replaying old requests?
13. After a KEK compromise, is rewrapping DEKs under a new KEK enough to restore data confidentiality?
14. What inventory metadata proves a key expired for new protections yet remains authorized to process legacy data?
15. Why audit **expiry extensions** in addition to auditing `Sign`/`Encrypt` calls?

**Takeaway:** **Expiration time in a key inventory is a control boundary on key usage permissions, not an automated deletion command.** Secure systems separate cutoffs for **creating new protections** from legacy-data processing windows and destruction schedules; record trusted key IDs, purposes, owners, time sources, and metadata; alert ahead of expiry; enforce limits at IAM/KMS; audit exceptions; and keep historical data and signatures cleanly processable across the key lifecycle.
