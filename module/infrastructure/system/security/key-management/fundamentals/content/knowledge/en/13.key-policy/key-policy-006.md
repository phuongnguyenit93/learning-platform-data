# Cryptoperiod policy — Policies governing cryptographic key usage timeframes

In the **Key policy** chapter of the **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS** module, **cryptoperiod policy** defines **the time span during which a cryptographic key is permitted to be used for each purpose and operation**. This goes beyond adding an `expiresAt` date to a database. Policy must also answer: *which key may create new protection until when, who may use it, whether legacy decryption/verification remains allowed afterward, when keys rotate, and under what conditions key material may be destroyed?*

Cryptoperiod directly shapes the **key lifecycle from generation, provisioning, storage, usage, rotation, and revocation through destruction**. An overly long period extends the exposure window if a key is abused and enlarges the volume of affected data upon compromise. An overly short period without a transition plan can break token signing, make backups unreadable, or trigger widespread outages. The goal is **reducing risk while still supporting legitimate data-processing timeframes**.

This lesson links cryptoperiods to symmetric and asymmetric cryptography, digital signatures, HMAC, KMS/HSM, envelope encryption, DEKs/KEKs, IAM, auditing, and operational procedures. The focus is on **designing, enforcing, and verifying timeframe policies**, rather than searching for one magic lifetime number for all keys.

## 1. Learning objectives

After this lesson, you can:

- Explain **cryptoperiod** and distinguish the timeframe for **creating new protection** from that for **processing previously protected data**.
- Distinguish `createdAt`, `activatedAt`, `rotationDueAt`, `protectionExpiresAt`, `processingUntil`, `deactivatedAt`, `destroyAfter`, certificate validity, and token expiration.
- Choose durations based on **key type, algorithm, purpose, data lifecycle, threat model, usage frequency, and recoverability**.
- Design per-operation policies: when to allow `Encrypt`, `Wrap`, `Sign`, `GenerateMac`, `Decrypt`, `Unwrap`, or `Verify`.
- Plan **rotation**, transitioning to `DEACTIVATED`, preserving historical data processing, archiving, and destroying keys once dependencies clear.
- Apply an illustrative **Java 17** policy gate while recognizing why application checks do not replace IAM/KMS/HSM.
- Build alerting, auditing, incident response, and tests so policy actually holds in practice.

## 2. What is a cryptoperiod?

A **cryptoperiod** is the time span during which a cryptographic key is **authorized for use in a specific cryptographic function**. The critical phrase is **authorized for use**, not "the API still works" or "the key bytes still exist."

Policy can model two distinct windows:

- **Protection / originator-usage period**: the phase when a key may **create new protection**, such as encrypting new data, wrapping new DEKs, or generating new MACs or signatures.
- **Processing / recipient-usage period**: the phase when the key or related verification material may still **process historical objects**, such as decrypting old ciphertexts, unwrapping old DEKs, or verifying already-issued signatures.

The terms *originator-usage period* and *recipient-usage period* appear frequently in key management guidance, yet concrete operation names must be interpreted per **key type and protocol**. For asymmetric signatures, the private signing key serves the signing window, whereas the public verification key may need to survive much longer. Never apply the exact same model mechanically across every primitive.

```text
Time ------------------------------------------------------------>

Key generated
    |
    v
    [ PRE-ACTIVE ] [ ACTIVE / PROTECTION ] [ DEACTIVATED / HISTORICAL ] [ END ]
                    ^                     ^                              ^
                    |                     |                              |
                activatedAt        protectionExpiresAt            processingUntil
                      |                    |
                      +--- may create new protection
                                           +--- historical processing only per policy

Archive, legal hold, and destruction are separate decisions.
```

**Example:** KEK `billing-kek-v1` is allowed to wrap new DEKs until 2026-12-01. Afterward, services may only **unwrap previously wrapped DEKs** for authorized records, while new data uses KEK `v2`. Once all wrapped DEKs are safely rewrapped, the organization may no longer need to retain the old KEK. If immutable backups still hold DEKs wrapped under v1, v1 recovery capability may need to persist longer.

### 2.1. Related but non-synonymous concepts

| Term | What it describes | Automatically permits key destruction? |
| --- | --- | --- |
| **Key lifetime** | Total time key material exists from creation until destruction. | No. May exceed the authorized usage window. |
| **Protection cryptoperiod** | Window allowed to create new cryptographic protection. | No. Historical data may still require processing. |
| **Processing / verification period** | Window during which old data still needs decryption, unwrapping, or verification. | No. Must evaluate retention, backups, legal holds, and dependencies. |
| **Rotation due date** | Operational deadline to prepare or cut over to a new key. | No. Rotation may happen prior to usage expiry. |
| **Certificate validity** | `NotBefore`–`NotAfter` interval of an X.509 certificate. | No. Certificates and raw keys have distinct lifecycles. |
| **Token expiration** | Lifetime of a specific JWT, session, or bearer token. | No. Tokens and signing keys have different lifetimes. |
| **Secret TTL** | Lifetime of a credential or secret issued for a function. | Not necessarily. Depends on secret type and dependencies. |
| **Data retention** | How long business objects must be preserved. | Not directly. May require preserving decryption or verification evidence. |
| **Scheduled destruction** | Planned date to destroy key material. | Only a schedule; destruction conditions must be satisfied. |

**Foundational rule:** reaching an expiry timestamp **does not imply** historical `Decrypt`, `Unwrap`, or `Verify` must stop immediately; nor does it imply historical access continues indefinitely.

## 3. Scoping policy by key purpose

A cryptoperiod policy makes sense only when bound to **key type, purpose, and trust domain**.

| Key type | New-protection operations that must expire | Historical operations that may remain needed | Risk notes |
| --- | --- | --- | --- |
| **AES DEK** | `Encrypt` new objects or messages under the old DEK. | `Decrypt` old ciphertexts with valid permissions and AEAD tag. | DEK exposure can expose all data encrypted under it. |
| **Symmetric KEK** | `Wrap` new DEKs under the old KEK. | `Unwrap` historical wrapped DEKs until rewrap/retention completes. | Premature KEK deletion can render backups unreadable. |
| **HMAC key** | Create new MACs/tags. | `VerifyMac` old messages within defined window with anti-replay. | Anyone holding the secret can forge tags even if policy says verify-only. |
| **Private signing key** | `Sign` new tokens, documents, or artifacts. | Private key is usually unnecessary to verify old signatures. | Abusing `Sign` rights yields valid forged signatures. |
| **Public verification key** | Does not directly create new signatures. | Verify historical signatures with proper issuer/trust/evidence. | Public keys are non-secret yet **must be origin-authenticated**. |
| **RSA/KEM recipient private key** | Allowing new encryptions/encapsulations to its public key per policy. | `Decrypt`/`Decapsulate` old ciphertexts while dependencies remain. | Long-lived private key exposure can compromise previously harvested ciphertexts. |
| **Ephemeral ECDH key** | Establishing new sessions using an old ephemeral key. | Usually unnecessary once the session ends. | Keeping ephemeral private keys too long weakens forward secrecy. |
| **Root/KDF key** | Deriving new child keys for an expired purpose. | May need to re-derive old child keys if design depends on it. | Root key compromise typically has wide impact. |
| **Password pepper** | Creating new password verifiers under an old pepper version. | May need to verify old verifiers during migration. | Losing pepper blocks logins; leaking pepper increases offline risk. |

Never take a **KEK** lifetime and apply it blindly to all **DEKs**, nor take a **JWT** expiration to set the lifetime of a **private signing key**. Those artifacts interact, yet have distinct lifecycles.

### 3.1. Separating tenants, environments, and purposes

A signing key for `payments-prod` must never be arbitrarily reused for `developer-test` or `artifact-release`. Separating keys narrows the **blast radius** when one domain is breached and lets cryptoperiods match real risk models.

Example partitioning:

```text
payments/prod/signing/v4     -> signs payment vouchers
identity/prod/jwt/v7        -> signs access tokens
billing/prod/kek/v3         -> wraps invoice DEKs
partner/acme/webhook/v2     -> HMAC for a single partner

Each key tracks:
  keyId + algorithm + owner + purpose + policyVersion
  activatedAt + protectionExpiresAt + rotationDueAt
  historical policy + dependencies + audit
```

This is a logical naming pattern. **Key IDs are not secrets** and do not prove a workload is authorized to use a key.

## 4. Choosing cryptoperiod duration by risk

**There is no single default duration valid for every algorithm, key, and organization.** Cryptoperiods must derive from threat models, business needs, algorithms, and operational realities; where mandatory standards or compliance obligations apply, policy must reflect them.

Factors to evaluate:

1. **Key type and operation:** DEKs, KEKs, private signing keys, HMAC keys, and session establishment keys carry different compromise impacts.
2. **Data sensitivity:** customer records, payments, identity data, long-term vouchers, or transient caches.
3. **Volume of data/transactions under one key:** object counts, byte totals, `Encrypt`/`Sign` counts, and number of entities reaching the key.
4. **Algorithmic strength and protocol limits:** key size, algorithm deprecation, data/nonce ceilings, PKI constraints, and supported algorithms.
5. **How the key is held:** a non-exportable private key in an HSM/KMS differs from a secret loaded into many workload memories; yet non-exportability still cannot stop unauthorized `Sign` calls if permissions are compromised.
6. **Exposure frequency:** hot-path keys, untrusted clients, offline batch jobs, or HSM-only usage.
7. **Rotation feasibility:** how quickly new keys distribute, public keys publish, or old ciphertexts rewrap/re-encrypt.
8. **Availability requirements:** losing a key can disrupt services, break backup decryption, or sever historical verification chains.
9. **Data value duration:** how long data must remain confidential and retained; whether ciphertexts could be harvested for future decryption.
10. **Physical and organizational risks:** admin access, backups, tenant count, KMS/HSM reliability, incident response, and auditability.
11. **Legal/industry obligations:** retention durations, legally recognized signatures, approval rules, certifications, and internal policies.
12. **Compensating controls:** key usage budgets, rate limits, approvals, auditing, access boundaries, domain separation, and nonce controls.

### 4.1. Decision matrix — not a standard lifetime table

| Scenario | Questions to answer before setting duration | Design direction |
| --- | --- | --- |
| **Per-object DEK** | How much data does one DEK encrypt? Will the object receive further writes? | Bound usage scope; new-protection period can end right after encryption completes. |
| **Service KEK** | How many DEKs are wrapped? How do rewrap, backup, and restore work? | Schedule rotation ahead of expiry and track historical wrapped DEKs. |
| **JWT signing key** | What are max token TTL, JWKS cache TTL, clock skew, and issuer/verifier count? | Rotate per signing policy; maintain verification overlap separate from signing expiry. |
| **Long-term document signing key** | Is there trusted signing-time proof and how long must signatures remain verifiable? | Separate signing window; retain public key/cert/trust evidence longer as needed. |
| **HMAC webhook** | How quickly do partners deploy new keys, and is anti-replay enforced? | Coordinate bounded overlap, separating MAC creation from verification phases. |
| **KEM recipient key** | Does data have long-term confidentiality value? Is "harvest now, decrypt later" a threat? | Evaluate algorithms, post-quantum/hybrid transitions, private key lifecycles, and old data. |
| **Session key** | How long do sessions last, and are rekeying/forward secrecy supported? | Use session-establishment protocols; never retain ephemeral keys unnecessarily. |

The table **does not** dictate "KEKs must last 365 days" or "private signing keys are always 90 days." Whenever concrete numbers appear in internal documents, record explicitly that **they are organization-specific risk-based decisions**, who approved them, and when they are reviewed.

### 4.2. Usage limits alongside time limits

A key may need to stop **before its calendar deadline** upon hitting cryptographic or risk usage limits. Therefore cryptoperiod policy may include **early termination triggers**:

```text
key usable for new protection iff:
  state == ACTIVE
  now within allowed time window
  operation within capabilities and purpose
  principal/tenant authorized
  usageCount / dataVolume / nonceBudget within policy
  key not compromised or suspended
  no emergency stop active
```

For **AES-GCM**, encryption counts, nonce length, nonce allocation strategy, and mode limits are critical: **never rely solely on an expiry date** while allowing unlimited messages under one key. Nonces must never repeat under the same key. For signatures and KMS, enforce rate limits, payload constraints, and business authorization too.

## 5. How should time policies be represented?

Separate **planned milestones**, **actual milestones**, and **historical data milestones**.

| Attribute | Meaning | Source of truth |
| --- | --- | --- |
| `createdAt` | Timestamp when key pair/material was generated. | KMS/HSM/provider or key generation audit. |
| `activatedAt` | Earliest time creating new protection is permitted. | Key registry + change/approval. |
| `rotationDueAt` | Operational deadline to prepare/switch keys. | Policy owner/security. |
| `protectionExpiresAt` | **Cutoff blocking creation of new protection**. | Approved and enforced policy. |
| `deactivatedAt` | Timestamp when state transition actually occurred. | State transition event/audit. |
| `processingUntil` | Deadline for historical object processing per policy. | Data retention and crypto policy; may need review. |
| `archiveReviewAt` | Milestone to reassess retaining secrets/evidence. | Records/security policy. |
| `destroyAfter` | Earliest date destruction may be considered if conditions clear. | Retention approval and dependency review. |
| `destroyedAt` | Verified and recorded destruction timestamp. | Provider/HSM destruction evidence. |

**Important:** `processingUntil` is not a blanket license to read all old data until that date. Business authorization, tenant scope, trusted metadata, valid tags/signatures, and storage conditions still apply.

### 5.1. Validity intervals and boundary rules

Use a **half-open interval** for new-protection eligibility:

```text
activatedAt <= now < protectionExpiresAt
```

At the **exact instant** `protectionExpiresAt`, the key **is expired** for new `Encrypt`, `Sign`, `Wrap`, or MAC creation. Never use `now <= protectionExpiresAt` when policy defines the end boundary as **exclusive**.

- Store timestamps in **UTC `Instant`** (e.g., `2026-12-01T00:00:00Z`), never ambiguous local date strings.
- Specify authoritative server clocks, clock sync, and per-protocol clock skew policies.
- For long-running transactions, define the evaluation point: request intake, grant issuance, or cryptographic completion.
- Account for IAM/policy caches, multi-region rollouts, and in-flight operations started before expiry that finish afterward.
- A grace period for **verifying old tokens** must never allow **signing new tokens** past expiry.

### 5.2. Illustrative policy record

```json
{
  "schemaVersion": 2,
  "keyId": "billing/prod/kek-v3",
  "providerKeyRef": "kms://example/region/key/uuid-v3",
  "keyType": "SYMMETRIC_KEK",
  "algorithm": "AES-256",
  "purpose": "wrap-billing-dek",
  "tenantScope": "billing",
  "owner": "billing-security",
  "state": "ACTIVE",
  "activatedAt": "2026-01-15T00:00:00Z",
  "rotationDueAt": "2026-11-15T00:00:00Z",
  "protectionExpiresAt": "2026-12-01T00:00:00Z",
  "processingUntil": "2028-12-01T00:00:00Z",
  "archiveReviewAt": "2027-12-01T00:00:00Z",
  "replacementKeyId": "billing/prod/kek-v4",
  "dependencyManifestRef": "billing/kek-v3/dependencies",
  "policyVersion": 9,
  "lastApprovedChangeId": "chg-2026-042"
}
```

**This is a hypothetical learning schema, not a standard KMS format.** The dates only illustrate how fields relate. A long `processingUntil` **does not force** keeping the real KEK until 2028 if all wrapped DEKs have been rewrapped and verified free of v3 dependencies.

Every permission-affecting field requires a **source of truth, edit access control, versioning, and audit**. Never let clients submit a JSON asserting `protectionExpiresAt` or `policyVersion` to extend key privileges.

## 6. Key states and their impact on cryptoperiods

A typical logical lifecycle:

```mermaid
flowchart TD
    A["PLANNED / PRE-ACTIVE"] --> B["ACTIVE: protection period"]
    B -->|"Expiry or rotation"| C["DEACTIVATED: historical processing only"]
    B -->|"Investigation, suspected leak"| S["SUSPENDED / COMPROMISED"]
    C -->|"Exposure indicators found"| S
    C -->|"Dependencies remain"| R["ARCHIVED / CONTROLLED RETENTION"]
    R -->|"Approved recovery"| H["Historical decrypt/unwrap"]
    H --> R
    C -->|"Dependencies & retention cleared"| D["DESTROYED"]
    R -->|"Dependencies & retention cleared"| D
    S -->|"Incident response, migration"| D
```

This diagram is an **architectural convention**, not a universal state machine across all KMS/HSM products. Some systems allow restoring `SUSPENDED` once proven safe; `COMPROMISED` must never silently revert to `ACTIVE` via a database edit.

### 6.1. Expired vs. deactivated, disabled, revoked, and destroyed

| Term | Primary consequence | Do not infer |
| --- | --- | --- |
| **Expired per cryptoperiod policy** | No longer permitted to **create new protection**. | That the key is disabled in KMS or automatically deleted. |
| **Deactivated** | Planned state transition stopping new protection. | That historical data processing is impossible. |
| **Disabled in KMS** | Provider may block all or some operations. | That the system can still decrypt old data; inspect the API. |
| **Certificate revoked** | PKI trust changed via revocation mechanism. | That the private key was erased or all historical signatures are forged. |
| **Compromised** | Suspected key leak or abused usage rights. | That routine rotation or waiting for expiry suffices. |
| **Destroyed** | Key material eliminated within managed scope. | That old ciphertexts remain decryptable without replacement paths/keys. |

**An expiry field in a key registry is not enforcement if KMS still executes prohibited calls.** Enforce at **actual cryptographic call sites**: key policy, IAM, policy-gated signing/encryption services, or HSM capabilities where supported.

## 7. Designing per-operation and historical data policies

Example logical permission matrix:

```text
When ACTIVE and within protection cryptoperiod:
  ENCRYPT_NEW       -> Conditional allow
  WRAP_NEW          -> Conditional allow
  SIGN_NEW          -> Conditional allow
  MAC_CREATE        -> Conditional allow
  DECRYPT_HISTORIC  -> Conditional allow
  UNWRAP_HISTORIC   -> Conditional allow
  VERIFY_HISTORIC   -> Conditional allow

When DEACTIVATED or past protectionExpiresAt:
  ENCRYPT_NEW       -> DENY
  WRAP_NEW          -> DENY
  SIGN_NEW          -> DENY
  MAC_CREATE        -> DENY
  NEW_KEY_AGREEMENT -> DENY
  DECRYPT_HISTORIC  -> Allow only with authenticated history + IAM
  UNWRAP_HISTORIC   -> Allow only with authenticated history + IAM
  VERIFY_HISTORIC   -> Allow only with valid trust/evidence/policy

When COMPROMISED or DESTROYED:
  Normal business operations -> DENY
  Forensics/recovery          -> Separate incident workflow
```

**You cannot enforce "HMAC verify-only" if the processor can read the raw HMAC secret**: cryptographically, anyone holding the secret can compute new tags. To restrict to verification, use an execution boundary/API that hides the secret and grants no MAC-creation path, paired with auditing and anti-replay. With **public-key signatures**, verifiers hold only the public key and cannot forge signatures without the private key.

**Proving historical status cannot rely solely on client-asserted `createdAt`.** Historical data needs verified metadata, trusted manifests/timestamps, authorized repository objects, real key references, and valid tags/signatures. Verify **business authorization** too, not merely ciphertext math.

## 8. Java 17: cryptoperiod policy gate

The example below models usage deadlines and separates **new protection** from **historical processing**. Timestamps use `Instant` and `Clock` for deterministic testing right at expiry boundaries.

This is a **policy illustration**, not a KMS or encryption implementation. State, identity, `historicalObjectVerified`, and capabilities **must come from trusted server-side sources**, never verbatim from unauthenticated requests.

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.EnumSet;
import java.util.Objects;
import java.util.Set;

public final class CryptoperiodPolicyDemo {
    enum State { ACTIVE, DEACTIVATED, SUSPENDED, COMPROMISED, DESTROYED }

    enum Operation {
        ENCRYPT_NEW, WRAP_NEW, SIGN_NEW, MAC_CREATE,
        DECRYPT_OLD, UNWRAP_OLD, VERIFY_OLD
    }

    record KeyPolicy(
            String keyId,
            State state,
            Instant activatedAt,
            Instant protectionExpiresAt,
            Instant processingUntil,
            Set<Operation> allowedOperations) {
        KeyPolicy {
            Objects.requireNonNull(keyId);
            Objects.requireNonNull(state);
            Objects.requireNonNull(activatedAt);
            Objects.requireNonNull(protectionExpiresAt);
            Objects.requireNonNull(processingUntil);
            allowedOperations = Set.copyOf(allowedOperations);
            if (!activatedAt.isBefore(protectionExpiresAt)
                    || processingUntil.isBefore(protectionExpiresAt)) {
                throw new IllegalArgumentException("Invalid key periods");
            }
        }
    }

    // Result of server-side authentication/authorization and historical
    // object verification. Never construct this from client-sent flags.
    record TrustedContext(
            boolean authorizedPrincipal,
            boolean correctTenantAndPurpose,
            boolean historicalObjectVerified) {}

    static boolean isNewProtection(Operation op) {
        return switch (op) {
            case ENCRYPT_NEW, WRAP_NEW, SIGN_NEW, MAC_CREATE -> true;
            case DECRYPT_OLD, UNWRAP_OLD, VERIFY_OLD -> false;
        };
    }

    static boolean allowed(
            KeyPolicy key, Operation op, TrustedContext ctx, Clock clock) {
        if (!ctx.authorizedPrincipal() || !ctx.correctTenantAndPurpose()
                || !key.allowedOperations().contains(op)) {
            return false;
        }

        Instant now = clock.instant();
        if (now.isBefore(key.activatedAt())) {
            return false;
        }

        if (isNewProtection(op)) {
            return key.state() == State.ACTIVE
                    && now.isBefore(key.protectionExpiresAt());
        }

        // Only decrypt/unwrap/verify verified historical objects.
        return (key.state() == State.ACTIVE
                     || key.state() == State.DEACTIVATED)
                && ctx.historicalObjectVerified()
                && now.isBefore(key.processingUntil());
    }

    public static void main(String[] args) {
        KeyPolicy oldKek = new KeyPolicy(
                "billing/kek-v3",
                State.ACTIVE,
                Instant.parse("2026-01-15T00:00:00Z"),
                Instant.parse("2026-12-01T00:00:00Z"),
                Instant.parse("2028-12-01T00:00:00Z"),
                EnumSet.of(Operation.WRAP_NEW, Operation.UNWRAP_OLD));

        TrustedContext authorized = new TrustedContext(true, true, true);
        Clock before = Clock.fixed(
                Instant.parse("2026-11-30T23:59:59Z"), ZoneOffset.UTC);
        Clock atExpiry = Clock.fixed(
                Instant.parse("2026-12-01T00:00:00Z"), ZoneOffset.UTC);

        System.out.println("Wrap before expiry: " +
                allowed(oldKek, Operation.WRAP_NEW, authorized, before));
        System.out.println("Wrap at expiry: " +
                allowed(oldKek, Operation.WRAP_NEW, authorized, atExpiry));
        System.out.println("Historical unwrap at expiry: " +
                allowed(oldKek, Operation.UNWRAP_OLD, authorized, atExpiry));

        TrustedContext unproven = new TrustedContext(true, true, false);
        System.out.println("Unproven historical unwrap: " +
                allowed(oldKek, Operation.UNWRAP_OLD, unproven, atExpiry));
    }
}
```

Expected output:

```text
Wrap before expiry: true
Wrap at expiry: false
Historical unwrap at expiry: true
Unproven historical unwrap: false
```

### 8.1. Limitations of the example

- `State.ACTIVE` plus `now < protectionExpiresAt` **is not sufficient** to grant access in production. Verify IAM, tenant, key type, algorithm, real `keyId`, usage budget, business approval, and compromise status.
- `processingUntil` in the demo is the **cutoff for historical processing**; data read prior to that cutoff must still sit within valid scope. **Legal holds** and separate retention permissions may apply.
- `Clock.fixed` is for tests. Production uses managed server clocks with drift monitoring, never client-supplied `now`.
- Java code cannot stop another workload from calling KMS **directly**. Enforce policies at the real enforcement points, test for bypasses, and verify IAM.
- `trustedContext.historicalObjectVerified` is an assumed logical proof; it must be substantiated from trusted metadata/tags/manifests, not a client-provided boolean.
- Address **TOCTOU** (*time-of-check to time-of-use*): a key may expire or be revoked between the check and cryptographic execution. Govern policy/grant versions, decision points, and auditing architecturally.
- `EnumSet`/capabilities only simulate **operation** rights; never grant `Sign` and `Decrypt` indiscriminately across all key types.
- Real KMS lifecycles may lack a built-in "write disabled, historical decrypt enabled" mode; designs may require role separation, proxies, key aliases, or migrations.

## 9. Cryptoperiod policies for DEKs, KEKs, and envelope encryption

In **envelope encryption**, data is encrypted with a **DEK**, while a **KEK** in KMS/HSM protects the DEK. Cryptoperiod policy must govern **two distinct lifecycles**.

```mermaid
sequenceDiagram
    participant App as Writer service
    participant KMS as KMS/HSM
    participant Store as Data store
    App->>KMS: GenerateDataKey under current KEK
    KMS-->>App: Plaintext DEK + wrapped DEK per API
    App->>App: AES-GCM encrypt with DEK + nonce per policy
    App->>Store: Ciphertext/tag/nonce + wrapped DEK + actual key ref
    Note over App,KMS: Old KEK reaches protection cryptoperiod expiry
    App->>KMS: New DEK uses new KEK
    Note over Store: Old data still holds DEK wrapped under old KEK
    App->>KMS: Authorized historical unwrap/rewrap
    KMS-->>App: Result per API/provider
```

### 9.1. DEK cryptoperiod

If each DEK encrypts only **one object**, its protection cryptoperiod can be very short; **key lifetime** or unwrap/decrypt eligibility can span the data retention period.

If a DEK encrypts multiple records, set **both time limits and usage limits**. Especially for AES-GCM, enforce **per-key unique nonces** and data volume limits; a one-year lifetime does not excuse nonce collision risk.

### 9.2. KEK cryptoperiod

When KEK `v3` expires for new wraps:

1. **Generate KEK v4** in KMS/HSM via supported mechanisms.
2. Switch writers to `v4` ahead of cutoff; update aliases/configs consistently.
3. **Block new wraps with v3**, while retaining historical `Unwrap` within needed scope and window if provider/policy permit.
4. **Rewrap** legacy DEKs under `v4`, with checkpoints, integrity checks, and auditing.
5. Check immutable backups, DR regions, cold storage, and offline systems before destroying v3.
6. Once no valid dependencies remain, execute archiving/destruction per policy.

**Rewrap** keeps the same DEK so payload ciphertexts can remain unchanged. **Re-encrypt** uses a fresh DEK, normally rewriting ciphertext/tag/nonce. If a **DEK leaked**, rewrapping it under a new KEK **does not restore** confidentiality. If a **KEK leaked** and attackers captured old wrapped DEKs, assess impacted DEKs/data; routine rotation alone does not undo prior damage.

### 9.3. Why not rely solely on KMS `DisableKey`?

Some key-disable APIs block **both Encrypt and Decrypt/Unwrap**. A policy wanting "no new wraps, still unwrap legacy data" must verify **operation-level authorization capabilities** of the provider and IAM.

If the provider lacks native support, architectural options include:

- Routing through a policy-gated service while blocking direct bypass calls;
- Separating writer roles from recovery roles;
- Rewrapping all dependent data **before** disabling the key completely;
- Using an alternate key hierarchy/migration with adequate security assurance.

Never assume switching a dynamic alias from v3 to v4 automatically revokes permissions on raw key v3 everywhere.

## 10. Cryptoperiods for digital signatures, JWKS, and PKI

### 10.1. Signing keys and public verification keys

```mermaid
sequenceDiagram
    participant Sec as Security admin
    participant KMS as KMS/HSM
    participant Issuer as Issuer/Signer
    participant Trust as JWKS / Trust registry
    participant Verifier as Verifier
    Sec->>KMS: Generate signing key v2
    KMS-->>Sec: keyId v2 + public key v2
    Sec->>Trust: Publish public v2 alongside v1
    Verifier->>Trust: Refresh trusted keys
    Trust-->>Verifier: v1, v2
    Sec->>Issuer: Switch new signing to v2
    Issuer-->>Verifier: JWT kid=v2 or artifact signed by v2
    Sec->>KMS: Block new Sign with v1 at cryptoperiod cutoff
    Note over Verifier: Verifier still needs public v1 for valid old items
    Sec->>Trust: Remove v1 once verification dependencies end
```

In **JWT/JWS**, at least three lifetimes exist:

- **Signing key protection cryptoperiod**: when the issuer may sign **new tokens** with that private key.
- **Token `exp`**: when **each token** expires; often much shorter than the key's cryptoperiod.
- **Verification overlap**: how long verifiers must retain the old public key due to token TTLs, JWKS caches, clock skew, and policy.

A JWT signed with an older key must still pass **issuer `iss`, audience `aud`, `exp`, `nbf`, signature, `alg` allowlist, and session state**. `kid` only picks candidate keys **from the trusted key set**; never trust token-supplied `kid`, `jku`, or URLs to fetch an attacker's public key.

For **long-lived signatures**, preserve **trusted signing-time proof**, trust/certificate chains, revocation info, and historical verification policy. Never treat a self-asserted `signedAt` field as independent time proof. The private signing key **does not need to be retained solely to verify** already-issued signatures.

### 10.2. Certificate validity is a separate milestone

X.509 certificates carry `NotBefore` and `NotAfter`. Certificate expiration does not mean the private key was destroyed. Conversely, a private key may be retired or replaced **before** its certificate expires.

For PKI/TLS, policy must govern:

- Certificate validity windows and renewal timing;
- Trust in CAs/trust anchors, certificate chains, key usage/EKU;
- Appropriate certificate revocation checks;
- Where certificates are actually deployed and endpoints still serving old bundles;
- Whether key pairs are regenerated or reused per policy.

If a private key is **compromised**, never wait for certificate `NotAfter` to respond.

## 11. Cryptoperiods for HMAC and key establishment

### 11.1. HMAC keys

HMAC uses a **symmetric** secret; the MAC generator and verifier normally share the secret or use split HSM/KMS capabilities.

```text
Before rotation:
  Sender creates new MAC with key v1
  Receiver verifies with key v1

During coordinated overlap window:
  Sender creates new MAC with v2
  Receiver may accept v1/v2 per policy
  Requests include keyId, timestamp, nonce/requestId protected by MAC

After cutoff:
  Block creating new MACs with v1
  Only verify v1 for valid historical requests in strict window
  Once dependencies end, revoke/destroy v1
```

**Anti-replay is an independent requirement**: a valid tag from an old request can be replayed. Retaining secret v1 past cutoff for verification increases risk of unauthorized tag creation, so tighten scope, window, permissions, trusted metadata, and idempotency.

### 11.2. Ephemeral ECDH, KEM, and forward secrecy

For **ECDH/X25519** or KEM/HPKE, key lifetimes depend on the protocol:

- **Ephemeral keys** should exist only for the designed session/agreement; never archive private ephemeral keys when no longer needed.
- **Static recipient private keys** may need to decapsulate old ciphertexts; if compromised later, previously harvested ciphertexts could be decrypted under that usage model, so do not assume **forward secrecy** automatically.
- **KDF/HKDF** consumes input secrets per the protocol's key schedule and domain separation; root key and session key cryptoperiods are separate decisions.
- **Hybrid classical + post-quantum** must use evaluated protocols/combiners, never replacing cryptoperiod discipline by ad-hoc concatenation of two secrets.

When long-term confidentiality faces "harvest now, decrypt later" risk, algorithm selection and private key lifecycles belong to **cryptographic agility**, not rotation schedules alone.

## 12. From policy to an operational rotation plan

A cryptoperiod policy is incomplete when it only writes down expiry dates. It needs **lead time, owners, dependency inventories, and technical gates**.

```mermaid
flowchart TD
    I["Inventory: keyId/purpose/owner/cryptoperiod"] --> M["Reconcile KMS/HSM and usage paths"]
    M --> A{"rotationDueAt reached?"}
    A -->|"No"| W["Monitor usage budget and alerts"]
    A -->|"Yes"| N["Create replacement key, policy approval"]
    N --> P["Publish public key/metadata, update consumers"]
    P --> C["Switch new Encrypt/Sign/Wrap"]
    C --> V{"Historical read/verify working?"}
    V -->|"No"| R["Approved remediation/rollback"]
    V -->|"Yes"| D["Deactivate old key, block new protection"]
    D --> X["Rewrap/re-encrypt/archive as needed"]
    X --> H["Destroy once dependencies & retention clear"]
```

### 12.1. Suggested milestones for a transition

Suppose a **hypothetical KEK** has `protectionExpiresAt=2026-12-01T00:00:00Z`:

| Operational milestone | Tasks | Condition to proceed |
| --- | --- | --- |
| **Pre-cutoff** | Identify owner, wrapped DEKs, backups, service dependencies, and replacement plan. | Reliable inventory, known rollback/recovery. |
| **Prepare** | Create new KEK in KMS/HSM, verify permissions and test unwrap. | New key matches algorithm, policy, and purpose. |
| **Rollout** | Switch writers to new KEK, sync regions/queues/caches. | No writers creating new wrapped DEKs under old key. |
| **Cutoff** | Block `Wrap` on old KEK at enforcement points. | Audits and monitoring confirm enforcement. |
| **Historical phase** | Authorized historical `Unwrap` only; rewrap and test restores. | All migration results verified with checkpoints. |
| **Disposition** | Archive or destroy old KEK after review. | Zero remaining dependencies; retention/legal holds cleared. |

This is a **sample workflow**, not a rigid mandatory timetable. JWT signing keys require JWKS publication and overlap steps; partner HMAC keys require third-party coordination; per-object DEKs may not require scheduled per-object rotation if new writes stop right after creation.

### 12.2. Handling requests executing right at expiry

In a distributed system:

```text
23:59:59.900: writer A is authorized
00:00:00.000: key reaches protection cryptoperiod expiry
00:00:00.200: Encrypt operation completes
```

Policy must decide **when the deadline is evaluated**: at grant issuance, cryptographic start, or completion. You cannot simultaneously claim "zero encryptions happen after cutoff" while ignoring queued or in-flight requests.

Supporting measures:

- Switch writers to the new key **ahead of cutoff**, then drain requests/queues holding the old key.
- Use policy versions, short-lived grants, and cache invalidation.
- Enforce limits at the **crypto operation boundary** or a service holding exclusive KMS permissions.
- Audit acceptance time, execution time, `actualKeyId`, and `policyVersion`.
- Test across regions and workers, not just a single endpoint.

## 13. Controls via KMS/HSM, IAM, and policy-as-code

KMS/HSM protect key material and govern operations, yet **no uniform cryptoperiod capability exists across all providers**. Some services natively support key states or material expiration; others require **applications/registries** to enforce purpose-specific policies.

### 13.1. Enforce policy across three layers

1. **Policy governance:** who sets/changes cryptoperiods, exception criteria, and risk acceptance levels.
2. **Operational control:** registry, schedulers, rotation workflows, inventory, and approvals.
3. **Technical enforcement:** IAM/KMS/HSM key policies, service APIs, authz, tenant checks, and usage-point logging.

With only layer 2, admins or workloads holding direct KMS permissions can still use keys **after the registry marks them expired**.

### 13.2. Sample role separation

| Role | Appropriate permissions | Never grant by default |
| --- | --- | --- |
| **Key owner** | Propose purpose, cryptoperiod, rotation, dependency policy. | Unapproved extensions or raw private key extraction. |
| **Security approver** | Approve deadlines, exceptions, incident policies, and destruction. | Arbitrarily signing business transactions. |
| **Key admin** | Create, activate, deactivate, update policies, run rotations per approved change. | Reading business plaintext unless separately authorized. |
| **Writer/Signer** | `Encrypt`/`Wrap`/`Sign` with current key and valid purpose. | Editing `protectionExpiresAt`, `DeleteKey`, or exporting private keys. |
| **Reader/Verifier** | `Decrypt`/`Unwrap`/`Verify` within granted scope. | Creating new protection with expired keys. |
| **Recovery workflow** | Historical operations with specific approval, window, and object scope. | Unlimited unwrap across all keys/archives. |
| **Auditor** | View state, deadlines, permission changes, key operations, evidence. | Executing `Sign`/`Decrypt` or altering logs. |

**Separating writer and reader permissions** clarifies deactivation, yet is insufficient if both can extract raw keys and call crypto APIs directly. Prefer non-exportable keys, operation-specific grants, service boundaries, and monitoring.

### 13.3. What to audit?

Events worth recording:

- `KEY_POLICY_CREATED`, `CRYPTOPERIOD_SET`, `CRYPTOPERIOD_EXTENDED` with old/new timestamps, reason, and approver;
- `KEY_ROTATION_STARTED`, `KEY_ACTIVATED`, `KEY_DEACTIVATED`, `KEY_ARCHIVED`, `KEY_DESTROYED`;
- post-cutoff `Sign/Encrypt/Wrap` attempts (must be denied) and authorized historical `Decrypt/Unwrap/Verify`;
- alias updates, IAM/key policy edits, tag/nonce lengths, key origin, and provider migrations;
- anomalies: signing spikes, decrypts after months of inactivity, repeated tag errors, or key-state errors.

Logs should include `actor`, `keyId/version`, `operation`, `purpose`, `tenant`, `timestamp`, `policyVersion`, `requestId`, `result`, and relevant change/approval references. **Never log raw DEKs, private keys, HMAC keys, derived secrets, live tokens, or sensitive plaintext**.

## 14. Exceptions and cryptoperiod extensions

A practical reason to request an **extension** is when a new key is not yet rolled out before cutoff. Extending `protectionExpiresAt`, however, **widens exposure** and can violate security policy or algorithmic bounds.

Minimum extension workflow:

1. Owner opens a change request explaining cause, impact, dependency counts, and remediation plan.
2. Security assesses algorithm, elapsed lifetime, permission scope, usage budget, and compromise likelihood.
3. If **compromise is suspected**, never use an extension in place of incident response.
4. Approve only a brief exception window with an **explicit end date**, per applicable authority and obligations.
5. Record `oldExpiry`, `newExpiry`, `approver`, `policyVersion`, `changeId`, rationale, and effective time.
6. Sync enforcement points; verify `Sign/Encrypt` follow the updated policy with no bypasses.
7. Track replacement rollout; never loop extensions indefinitely just to silence alerts.

**Never edit database timestamps directly** while bypassing IAM/KMS policies, approvals, and auditing. An expired policy may have to **remain disallowed from reactivation** via `expiresAt` edits if safety rules mandate a fresh key pair.

## 15. Incidents: key compromise before or after cryptoperiod

Cryptoperiod policy shrinks key exposure windows yet **cannot make an exposed key secret again**.

### 15.1. Compromised DEK

If an attacker obtains `DEK-v1`, deactivation stops new encryption under v1 yet cannot stop the attacker from decrypting old ciphertexts they already hold. Simply **rewrapping** v1 under a new KEK does not create a fresh DEK. Assess **re-encrypting data with a new DEK**, scope of stolen copies, and notification/response duties.

### 15.2. Compromised KEK

If old wrapped DEKs were exfiltrated and KEK v1 leaked, those DEKs can be unwrapped. Switching to a new KEK only protects future key uses; it does not make attackers forget recovered material. Assess both affected DEKs and their underlying data.

### 15.3. Compromised signing key

An attacker can forge valid signatures **outside KMS**, so KMS `Sign` audit logs **will not necessarily show** those forged signatures. Replace the key pair, update trust/JWKS/PKI, review signed tokens/documents, and rely on trusted timestamp evidence for historical verification.

### 15.4. Compromised workload with `Sign` permission

The private key stays non-exportable in the HSM, yet the compromised workload can invoke valid `Sign` calls. Block the credential/workload and audit signed payloads, timestamps, audit trails, and business permissions. **HSM key-export protection alone does not prevent capability abuse.**

### 15.5. Why rotation schedules do not replace incident response

Routine rotation may allow verification/decryption overlap to avoid disruption. When a key is **compromised**, normal acceptance windows may need immediate shortening or emergency blocking. Assess **confidentiality, integrity, authenticity, backups, and historical data**, rather than simply swapping aliases.

## 16. Monitoring and measuring policy effectiveness

Metrics showing whether cryptoperiod policy actually works:

| Metric | Question to answer |
| --- | --- |
| **Key coverage** | How many keys have valid owner, purpose, actual key ID, policy version, and cryptoperiod? |
| **Upcoming expiry** | How many keys near `rotationDueAt` or `protectionExpiresAt` lack a replacement? |
| **Expired-but-active** | Are any keys past expiry still performing `Encrypt/Sign/Wrap`? |
| **Policy drift** | Does the registry state differ from actual KMS/HSM/IAM/alias state? |
| **Post-cutoff usage** | Are new protection calls hitting old keys after cutoff, and from which services/regions? |
| **Historical dependency** | How many ciphertexts, wrapped DEKs, tokens, or documents still need old keys? |
| **Migration progress** | How many objects are rewrapped/re-encrypted, error counts, unmigrated backups? |
| **Restore assurance** | Can backups/DR restore using new/old keys per policy after rotation? |
| **Exception debt** | How many keys run on extended exceptions, extension age, and stalled owners? |
| **Compromise response** | How long to revoke access, replace keys, update trust, and scope affected data? |

Useful alerts go beyond "key expiring soon." They should state **actual key ID, purpose, owner, deadline, dependent systems, replacement status, required action, and impact severity** without exposing secrets.

### 16.1. Advance warnings

Lead times like **90/30/7 days** may suit certain KEKs or long-lived signing keys, yet **are not universal rules**. Short-lived session keys, minute-scale tokens, short certificates, or per-object DEKs require different mechanisms. Policy should tune lead times to **rollout duration, third-party coordination, caches, testing, and approvals**.

A monitoring job should:

- read inventory with proper permissions and check `lastReconciledAt`;
- ensure complete metadata so keys are not missed due to stale caches;
- compute remaining time in UTC using controlled clocks;
- alert owners and escalate when replacements are missing;
- open deadline-tracked tickets without spamming duplicates;
- **never auto-delete keys** merely because their protection cryptoperiod ended.

## 17. Scenario: Java system protecting vouchers, APIs, and webhooks

Consider a payment platform with three service groups:

**Voucher storage service**

- Encrypts invoices with **AES-256-GCM DEKs**, wrapping DEKs under a KMS KEK.
- Each per-object DEK encrypts only that object within a preset window; old ciphertexts remain readable per retention.
- KEK wraps new DEKs during its own protection cryptoperiod; post-rotation, old wrapped DEKs are batch-rewrapped or kept under safe unwrap paths.
- For immutable backups, inventory tracks which KEK versions are required for restore.

**Identity service**

- Uses a private signing key to issue JWTs; public keys publish via a **trusted JWKS**.
- Ahead of signing expiry, generates a new key, pre-publishes it, and switches the signer.
- When the old key expires, stops new `Sign` calls while keeping the old public key during verification overlap.
- Verifiers still enforce `iss`, `aud`, `exp`, `nbf`, and revocation/session policy.

**Webhook service**

- Each partner has a dedicated **HMAC-SHA256 key** with a tag-creation deadline.
- Rotation coordinates both parties, key IDs, and anti-replay.
- Old HMAC keys may remain verifiable in a short window; retaining shared secrets too long raises tag forgery risk.

Sample **policy registry**:

```text
billing/prod/kek-v3:
  newProtection=WRAP
  activatedAt=2026-01-15T00:00:00Z
  protectionExpiresAt=2026-12-01T00:00:00Z
  historical=UNWRAP with trusted object scope

identity/prod/sign-v2:
  newProtection=SIGN JWT
  protectionExpiresAt=2026-12-10T00:00:00Z
  historical=VERIFY through trusted public keys

partner/acme/hmac-v1:
  newProtection=MAC_CREATE
  protectionExpiresAt=2026-12-15T00:00:00Z
  historical=MAC_VERIFY during approved overlap with replay defense
```

Dates are **hypothetical examples**, not rigid recommendations for cryptoperiod lengths. Each key needs an independent owner, policy version, rotation plan, audit, and dependency inventory.

### 17.1. When KMS is unavailable on rotation day

Never generate a **weak KEK**, log raw DEKs, or fall back to `java.util.Random` because KMS has an outage. Operational plans must pre-define standby regions, approved rollbacks, fail-closed rules, cache/grant lifetimes, and recovery paths. Any extension exception must go through the **risk approval workflow**, not quiet code edits.

## 18. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Applying one cryptoperiod across all DEKs, KEKs, HMACs, and signing keys. | Fails to reflect risk or historical needs. | Classify by key type, purpose, data, and trust model. |
| Equating `protectionExpiresAt` with destruction date. | Breaks decrypt/unwrap of old data or destroys evidence. | Separate protection, processing, retention, and destruction. |
| Setting `expiresAt` only in a database. | KMS keeps allowing new ops if IAM doesn't block them. | Enforce at crypto service/key policy; test bypass paths. |
| Calling `DisableKey` without checking API behavior. | May block historical decrypt/unwrap too. | Test provider semantics and plan recovery/migration. |
| Keeping private signing key merely to verify old signatures. | Prolongs secret lifetime, raises forgery risk. | Keep public key, certificate/trust evidence; destroy private key per policy. |
| Using `kid`/dynamic alias as sole historical key ID. | After rotation, cannot identify which key protected data/signatures. | Persist actual key ID/version with authenticated metadata. |
| Letting old HMAC keys verify forever without anti-replay. | Old MACs can replay or secret can forge tags. | Bounded overlap, replay defense, clear key lifecycle. |
| Treating certificate expiry as key material expiry. | Premature key deletion or misjudging historical signatures. | Manage PKI/trust and cryptoperiods separately. |
| Treating JWT `exp` as the signer's stop-signing deadline. | Token and signing key lifetimes get confused. | Separate token TTL, signing period, and verification overlap. |
| Trusting client-sent `createdAt` to allow historical decrypt. | Objects can be backdated to bypass policy. | Trusted metadata, integrity/AAD, object authorization. |
| Ignoring AES-GCM nonce and data volume budgets. | Cryptographic guarantees weaken before calendar expiry. | Bind usage budgets, uniqueness, and rotation triggers. |
| Not draining queues/caches before cutoff. | Requests create new protection under old key past deadline. | Early publish/rollout, drain, policy versioning, monitoring. |
| Rewrapping a leaked DEK and declaring data secret again. | Attacker still knows the DEK. | Re-encrypt with a fresh DEK as needed post-incident review. |
| Extending key expiry without approval, audit, or rotation plan. | Effectively nullifies cryptoperiod policy. | Exception workflow, short TTL, review, escalation. |
| Destroying KEK while immutable backups hold old wrapped DEKs. | Loss of recoverability. | Dependency inventory, restore drills, migration. |
| Over-trusting KMS/HSM non-exportability. | Authorized workloads can abuse `Sign/Decrypt`. | Least-privilege IAM, business checks, anomaly auditing. |

## 19. Cryptoperiod policy design checklist

1. **Purpose**: does every key have explicit type, algorithm, owner, tenant, environment, and purpose?
2. **Threat model**: were data scope, exposure likelihood, attack models, usage volume, and algorithmic strength evaluated?
3. **Period definitions**: are protection cryptoperiod, historical processing, retention, and destruction separated?
4. **Timestamps**: are `activatedAt`, `rotationDueAt`, `protectionExpiresAt`, `processingUntil`, and trusted UTC clocks used?
5. **Operation policy**: is it explicit which operations stop at expiry and which apply only to historical objects?
6. **Usage budget**: are invocation/byte/nonce or protocol ceilings enforced alongside calendar dates?
7. **Key inventory**: are actual key ID/version, `policyVersion`, owner, dependency manifest, provider reference, and reconciliation tracked?
8. **Rotation**: are lead time, replacement key, publish-before-use, and writer/signer cutover steps defined?
9. **Trust**: do verifiers validate public keys/certificates/JWKS and algorithms instead of trusting arbitrary `kid` values?
10. **KMS/HSM**: is policy enforced in IAM/APIs, not just the registry? Can historical decrypt/unwrap continue if needed?
11. **Historical access**: are ciphertext/tags, signed metadata, business permissions, tenant, and replay defense verified?
12. **Backup/DR**: were wrapped DEKs/cold storage inventoried and restores tested before destroying old keys?
13. **Audit**: are key operations, state changes, extension exceptions, approvals, and policy versions logged without secrets?
14. **Compromise handling**: do suspected compromises trigger a dedicated runbook instead of waiting for expiry or swapping aliases?
15. **Destruction**: are cleared dependencies, retention/legal holds, and approvals verified prior to destruction?
16. **Testing**: were boundary timestamps, race conditions, caches, multi-region setups, provider errors, and deny paths tested?

## 20. Self-check questions

1. How does cryptoperiod differ from key lifetime and data retention? Why can the protection cryptoperiod be shorter than key retention?
2. What is the difference between **originator-usage period** and **recipient-usage period**? How do they manifest for DEKs vs. signing keys?
3. Why is there no single fixed cryptoperiod suitable for all AES, KEK, HMAC, and Ed25519 keys?
4. With `protectionExpiresAt = 2026-12-01T00:00:00Z`, is a `Wrap` request arriving at that exact instant permitted under a half-open interval?
5. A KEK v1 expires for new wraps yet still wraps DEKs in backups. What happens if KMS v1 is completely disabled?
6. Why can KEK rotation normally just rewrap DEKs, whereas a leaked DEK may require re-encryption?
7. A private signing key can no longer sign new items: must the private key be retained to verify old signatures? What else is needed?
8. How can JWT `exp`, certificate `NotAfter`, and signing key `protectionExpiresAt` differ?
9. Why can't client-sent `createdAt` alone prove a ciphertext was created within a valid cryptoperiod?
10. If an old HMAC secret remains active for verification overlap, why are anti-replay and tight permissions essential?
11. If a non-exportable KMS key sits behind a compromised workload with `Sign`, what additional controls are needed?
12. How should caches/policy versions and in-flight requests be handled to prove no new protection occurred after cutoff?
13. When can a cryptoperiod extension be handled as an approved exception vs. triggering incident response?
14. If `protectionExpiresAt` passed yet the provider still allows `Encrypt`, is that an inventory bug, an enforcement bug, or both?
15. Which key inventory and audit fields help an organization prove its cryptoperiod policy is enforced?
16. Why must a key whose time hasn't expired still stop early upon hitting protocol nonce/usage budgets?

**Key takeaway:** **Cryptoperiod policy governs key usage windows by purpose and operation, not merely an expiry date in metadata.** Sound design separates **creating new protection** from **processing historical data**, sets durations by risk and algorithmic bounds, enforces through IAM/KMS/HSM, prepares rotation and migration ahead of cutoffs, audits exceptions, responds immediately to compromises, and destroys key material only after clearing data dependencies and retention obligations.
