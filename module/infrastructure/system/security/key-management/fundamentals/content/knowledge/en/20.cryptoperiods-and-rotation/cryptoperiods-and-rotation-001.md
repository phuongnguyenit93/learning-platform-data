# What is a Cryptoperiod

> **Chapter:** Cryptoperiods and rotation  
> **Module:** SECURITY_KEY_MANAGEMENT_FUNDAMENTALS — Cryptographic Key Management Fundamentals

## 1. What is a Cryptoperiod?

A **cryptoperiod** is **the time span during which a cryptographic key is authorized for use by authorized entities for specified cryptographic operations**. This concept helps an organization answer: *Until when is a key allowed to protect new data? When must use of that key stop? Can it continue to be used to decrypt, unwrap, or verify old data?*

In key management, the important question is not only **how many bits strong a key is**, but also **how long it is used, for what purpose, with how much data, and under what trust conditions**. An AES-256 key generated from a CSPRNG can still become a risk when reused without control, stored for too long, exposed through an application, or kept in use after policies or algorithms change.

Following the common division used in key management guidance such as **NIST SP 800-57**, a cryptoperiod can be described by an **originator-usage period** (the period during which the key is allowed to apply new cryptographic protection) and a **recipient-usage period** (the period during which the key is allowed to process or remove existing protection), with exact semantics depending on the key type and operation.

**Example:** a KEK `orders-kek/v4` can:

- Be **generated on 2026-12-01** but only **activated on 2026-12-05**.
- Be allowed to **wrap new DEKs** from 2026-12-05 until before 2027-03-05.
- Thereafter **not be allowed to wrap new DEKs**, yet still be allowed to **unwrap old DEKs** until before 2027-09-05 to support rewrapping, restores, and historical data, if key state/provider/policy permits.
- Be **revoked immediately** if there is evidence of key compromise, regardless of the scheduled expiration date.
- Be **destroyed** only after dependencies, backup/retention, and legal requirements have been addressed, or upon an intentional crypto-erasure decision.

Thus, **a cryptoperiod is not simply "a key has a 90-day lifetime"**, nor does expiration automatically mean deleting the key immediately.

### Learning Objectives

After this lesson, you will be able to:

1. State the definition of a cryptoperiod and why key usage duration must be bounded.
2. Distinguish **originator/recipient usage**, generation date, activation date, certificate validity, data retention, rotation, and revocation.
3. Choose a cryptoperiod based on **key class, algorithm, purpose, threat model, usage volume, HSM/KMS, backup, and incident impact**.
4. Design a state machine and **policy gate** that checks time, key state, operation, tenant, and permissions before using a key.
5. Understand **why rotation does not automatically eliminate all risks**, and when to rewrap or re-encrypt.
6. Apply a **Java 17** example, key inventory metadata, auditing, runbooks, and self-check questions.

## 2. Why Do Cryptographic Keys Need a Cryptoperiod?

### 2.1. Limiting the Exposure and Abuse Window

The longer a secret key exists, the more opportunities there are for exposure via **memory dumps, logs, misconfigured IAM permissions, snapshots, key exports, backups, compromised hosts, or insider abuse**. Planned replacement of key material helps limit **the ongoing generation of new data dependent on an old key**, though it does not retroactively make old data safe once the old key has already been exposed.

**A cryptoperiod is a risk-reduction measure, not proof that a key has never been compromised.** A key used for 1 hour can still be leaked in the first minute.

### 2.2. Limiting Usage Volume and Algorithm Bounds

Some schemes have **usage limits**: amount of encrypted data, number of messages, number of operations, or a requirement **never to reuse a nonce**. For example, AES-GCM requires never repeating a **(key, nonce)** pair across independent encryptions; reaching the designed nonce/usage threshold can force rotation **earlier than the scheduled calendar expiration date**.

**There is no rule that "AES-256 is secure so it can be used indefinitely."** Time and usage volume are two distinct dimensions of policy.

### 2.3. Responding to System and Trust Changes

Policy may have to change when:

- An algorithm, key size, or provider is no longer approved.
- A flaw is discovered in HSM firmware or KMS configuration.
- A recipient or workload is offboarded, loses authorization, or changes trust domain.
- A tenant changes data residency or data classification.
- A key version is suspected of compromise even before the scheduled rotation date.

### 2.4. Avoiding Permanently Forgotten Keys

Without tracking cryptoperiods, a secret can persist for years under the name `current-key`, with no one knowing the key owner, scope, backups, or how many ciphertexts depend on it. Setting **expiration + owner + alerts + rotation plan** turns key management into an auditable process.

## 3. Distinguishing Related Time Concepts

| Term | Meaning | Synonymous with cryptoperiod? |
| --- | --- | --- |
| **`generatedAt` / creation time** | Time when the key material was created | No; the key may not yet be active |
| **`importedAt`** | Time when the material was imported into the KMS/HSM | No; the generation source may be elsewhere and earlier |
| **`activationAt`** | Earliest time the key is permitted to operate under policy | One boundary that can be used to start a cryptoperiod |
| **Originator-usage period** | Period for applying new protection: encrypt, wrap, MAC/sign new data… | A commonly used component of a cryptoperiod |
| **Recipient-usage period** | Period for processing/removing old protection: decrypt, unwrap, verify… | A commonly used component; semantics depend on operation |
| **`newUseUntil`** | Cutoff for **creating new protection** under internal policy | End boundary of originator use in this design |
| **`oldUseUntil`** | Cutoff for old use under policy, if applicable | End boundary of recipient use in this design |
| **Rotation** | Switching to **new key material/version** for new use | An action, not a time interval |
| **Retirement/deactivation** | Stopping new use or stopping a group of operations | A lifecycle state/action |
| **Revocation** | Withdrawing authorization or trust due to an incident or condition | Can occur before the scheduled cryptoperiod |
| **Destruction** | Destroying key material per appropriate semantics and evidence | Not automatically permitted when the new-use period ends |
| **Data retention** | Duration for which data must be retained | Can be much longer than the cryptoperiod |
| **Certificate validity** | `notBefore/notAfter` of an X.509 certificate | Not synonymous with the time a key is allowed to sign new data |
| **Session/token TTL** | Lifetime of a session, token, or grant | Different from key material lifetime; may be shorter |

### 3.1. A Key Can Expire for New Protection Yet Still Need to Exist

A DEK that encrypted a document yesterday may still be needed to decrypt it 5 years later if the record has a 5-year retention requirement. That **does not mean the DEK should be used to encrypt every new document for 5 years**.

A KEK may stop wrapping new DEKs after 3 months yet must support unwrapping old wrapped DEKs until migration completes and restore capability is assured. **The cryptoperiod for new operations differs from the key retention requirement for reading old data.**

### 3.2. Cryptoperiods Are Not Automatically Calculated from `createdAt`

A key can be **pre-generated** and held in `PRE_ACTIVE` for a while to prepare rollout. Therefore, `createdAt + duration` is not automatically `newUseUntil` if policy defines the period starting from `activationAt` or another event.

### 3.3. Retained Data Does Not Require Keeping the Private Key Online

For digital signatures, the **public key/certificate and historical verification information** can be retained long-term for verification while the **private signing key** is retired/destroyed per policy. Do not use "still verifying historical signatures" as an excuse to keep a private signing key permanently enabled with `Sign` permission.

## 4. Originator-Usage Period and Recipient-Usage Period

This is the most important pair of concepts in this lesson.

### 4.1. Originator-Usage Period: When Can New Protection Be Created?

Depending on key purpose:

- **AES DEK:** allowed to encrypt additional new plaintext with the DEK.
- **KEK:** allowed to wrap additional new DEKs.
- **HMAC key:** allowed to generate new MACs.
- **Private signing key:** allowed to generate new signatures.
- **Key agreement key:** allowed to participate in new key establishments per profile.

Once it ends, the system **must not create any additional cryptographic outputs under that key version**, even if the key still exists to process historical data.

### 4.2. Recipient-Usage Period: When Can Old Protection Be Processed?

Depending on key type:

- **AES DEK:** allowed to decrypt valid old ciphertexts.
- **KEK:** allowed to unwrap old DEKs.
- **HMAC key:** may be allowed to verify old MACs.
- **Asymmetric verification:** use the trusted public key to verify historical signatures per digital signature/PKI policy.

**Do not mechanically apply identical two-phase periods to every key.** Ephemeral key agreement keys have very short lifetimes; a signing public key may be kept for historical verification after the private key stops signing; a provider may not distinguish `Wrap` and `Unwrap` under a `Disabled` key status.

### 4.3. Timeline Illustration

~~~mermaid
gantt
    title KEK Example: New-Wrap and Old-Unwrap Periods
    dateFormat YYYY-MM-DD
    axisFormat %Y-%m
    section Key v4
    PRE_ACTIVE          :a1, 2026-12-01, 4d
    WRAP_NEW + UNWRAP   :active, a2, 2026-12-05, 90d
    UNWRAP_OLD (if policy allows) :a3, after a2, 184d
    section Successor
    Prepare KEK v5      :b1, 2027-02-15, 18d
    KEK v5 new wraps    :active, b2, 2027-03-05, 180d
~~~

The milestones and durations in the diagram are **hypothetical policy examples**, not standard limits applicable to every key. When a key is compromised, do not continue `UNWRAP_OLD` simply because it is still within the planned window; incident response is required.

### 4.4. Half-Open Intervals

A convenient way to define this in policy is:

\[
\mathrm{originatorAllowed}(t)\iff
  activationAt\leq t<newUseUntil
\]

\[
\mathrm{recipientAllowed}(t)\iff
  activationAt\leq t<oldUseUntil
\]

Under this convention, an operation **at the exact `newUseUntil` instant is already denied**. However, these two formulas express only **time**. Actual authorization also depends on **key state, identity/IAM, tenant/purpose, provider state, revocation, usage counters, and policy revision**.

## 5. A Cryptoperiod Is a Policy Attribute, Not a Universal Number

There is no single duration suitable for every key and every system. Selecting the period must be based on **key type, algorithm, usage volume, required protection duration, rotation capability, sensitivity level, and applicable organizational/standard requirements**.

### 5.1. Factors That Typically Shorten the Period

- The key is used to **protect highly sensitive data** with severe impact if compromised.
- Very large numbers of messages/data are encrypted or signed under the same key.
- The key appears in plaintext across many hosts/processes or third parties.
- There is risk of nonce reuse, exceeding quotas/usage limits, or side-channel leakage of keying material.
- The environment is high-risk for intrusion, or many people/processes have key-operation privileges.
- The algorithm/provider/hardware is nearing end-of-support or showing signs of weakness.
- Automated rotation is feasible at low operational cost.

### 5.2. Factors That Lengthen the Recipient Period Without Extending the Originator Period

- Ciphertext data must be **retained/restored for many years**.
- Backups/snapshots/archives hold `wrapped DEK` blobs under an old key version.
- Historical digital signatures must remain verifiable years later.
- There is a long transition or offboarding phase requiring reading old documents.

**Do not allow new encryption/signing/wrapping with a key forever just because data retention is long.** Instead, preserve **controlled historical processing capability**, or rewrap/re-encrypt when appropriate.

### 5.3. Realistic Assurance of HSM/KMS

A non-extractable KEK in an HSM reduces raw-key export risk, but **the `Unwrap` API can still be abused**. Therefore, cryptoperiod length also depends on IAM, auditing, approvals, isolation, provider assurances, and rapid revocation capability.

**FIPS validation does not by itself dictate a key's expiration period**, nor does it prove that every external application or gateway outside the HSM complies.

## 6. Cryptoperiod by Key Class

| Key Class | Originator Use | Recipient/Old Use | Key Decisions |
| --- | --- | --- | --- |
| **AES-GCM DEK** | Encrypt new data within allowed scope | Decrypt historical ciphertext | Nonce uniqueness, usage limits, dependent data, re-encryption |
| **KEK / wrapping key** | Wrap new DEKs | Unwrap old DEKs to read/rewrap/restore | Wrapped DEK count, backups, provider policy |
| **HMAC key** | Generate MAC for new messages/tokens | Verify MAC of old messages/tokens | Token/message TTL, replay, key ID/version |
| **Private signing key** | Sign new artifacts | Typically not needed to verify; private key can retire | PKI, authorization, signature timestamps, compromise |
| **Public verification key** | Does not sign; used to verify per trust policy | Verify current/historical signatures while trusted | Certificate status, key binding, revocation, LTV |
| **Session traffic key** | Encrypt/MAC within valid session/epoch | Decrypt for the matching session/epoch while needed | Nonce/sequence limits, rekey, forward secrecy |
| **Long-term key agreement key** | Establish new secrets per profile | Process/recover session per protocol, if any | Peer authentication, reuse, and compromise |
| **Ephemeral (EC)DHE key** | Single handshake or very narrow scope | Usually not retained long-term | Best-effort deletion, transcript binding |
| **Device PSK** | Protect/initialize sessions within device scope | Verify/decrypt old protocol if policy allows | Device offboarding, unique PSK, mass rotation |
| **Password-derived key / pepper** | Protect new secrets per design | Check/recover old data for migration | KDF, password lifetime, pepper rotation |
| **Root CA / private root key** | Sign new certificates per policy | Verify chains using public trust anchor | Ceremonies, HSM, issuance windows, trust retirement |
| **Root KEK / backup wrapping key** | Wrap subordinate keys / new backups | Restore old backups | Blast radius, quorum, archival, and DR |

### 6.1. Do Not Equate All Key Classes with "90-Day Rotation"

An **ephemeral TLS traffic key** may be used for only a single session; a **private CA key** has its own key ceremony and trust lifetime; a **per-object DEK** may encrypt exactly one object and never need to create new protection again. Slapping one number onto everything ignores real-world risk.

### 6.2. Data Protection Lifetime Can Exceed Key Encryption Lifetime

If a document is encrypted in 2026 and must be retained until 2033, the system needs a strategy for DEKs/KEKs and key versions so it remains readable in subsequent years. Cryptoperiod **does not mean** "encryption stops working" when the new-use period ends; ciphertext may remain protected by a retired key, with risks that must be governed.

## 7. Time Is Not Enough: Usage, Nonce, and Operation Limits

A design relying solely on `now < expiry` can be unsafe if a key is used **too many times** within a short interval.

### 7.1. Nonce Uniqueness Under the Same DEK

AES-GCM requires avoiding reuse of **(key, nonce)**. With random 96-bit nonces and `q` independent encryptions, the collision probability is approximately, within the appropriate approximation domain:

\[
P_{\mathrm{collision}}\approx\frac{q(q-1)}{2^{97}}
\]

This is a **simple birthday-bound model**, not an overall security guarantee for AES-GCM. Real systems must consider **scheme limits, IV construction, tag length, total data volume, entropy source, number of encryptions, and applicable technical recommendations**. If using counters, collisions across nodes, instances, and restores must be prevented.

**Conclusion:** when the usage/nonce budget is reached, rotate the DEK immediately; **do not wait for the calendar expiration date**.

### 7.2. Signing, MAC, and Operation Quotas

A signing/HMAC key may have an operation count or exposure-risk threshold; a KMS has API rate/call quotas. Systems should track:

- `encryptOperations` / `wrappedDekCount` / `signOperations`.
- `messagesOrBytesProtected` per cryptographic profile.
- `nonceAllocationState` or collision-risk indicators.
- Key material usage from provider audits where available.
- `lastUsedAt` and divergence between application-side usage and KMS usage.

**A KMS quota for load throttling is not automatically a cryptographic usage limit.** Both may be necessary.

### 7.3. Policy with Multiple Termination Conditions

A practical rule:

~~~text
STOP_NEW_USE(key) if ANY occurs:
 - now >= newUseUntil;
 - key state is no longer ACTIVE;
 - compromise/revocation;
 - usage/nonce limit reached;
 - algorithm/provider/key size is no longer approved;
 - missing owner/policy approval or tenant/purpose mismatch.
~~~

Do not use a single **`expired=false` flag** to bypass the remaining conditions.

## 8. Milestones in the Key Lifecycle

A key can pass through multiple states independent of expiration time:

~~~mermaid
flowchart TD
    Need[Key owner + policy + cryptoperiod] --> Generate[GENERATE / IMPORT]
    Generate --> Register[INVENTORY + provenance + approval]
    Register --> Pre[PRE_ACTIVE / pending activation]
    Pre --> Active[ACTIVE: valid operation, time, usage]
    Active --> Retired[RETIRED: stop new-use]
    Active --> Suspended[SUSPENDED / COMPROMISED]
    Retired --> Recover[UNWRAP/DECRYPT OLD if policy allows]
    Suspended --> Incident[Incident response + impact assessment]
    Recover --> Dependencies[Check ciphertexts, wrapped DEKs, backups]
    Incident --> Dependencies
    Dependencies --> Destroy[DESTROYED when conditions are met]
    Active --> Rotation[ROTATION: create new successor]
    Rotation --> Register
~~~

### 8.1. PRE_ACTIVE

The key has been generated and registered, but **is not yet permitted to serve new operations**. This is the phase to prepare key distribution, test permissions, public keys/JWKS, certificates, and HSM replication.

### 8.2. ACTIVE

The key may only be used when **the policy time gate, key state, and IAM/operation authorization** all permit it. For example, a private signing key that is active for new `Sign` operations does not mean it is permitted for `Decrypt` or `Export`.

### 8.3. RETIRED

In this lesson's model, `RETIRED` means **creating new protection is prohibited**, while **processing old data may be permitted** per policy. This is a business/registry model, not a universal API state across all KMS providers.

### 8.4. SUSPENDED/REVOKED/COMPROMISED

If a key is suspected of compromise, operations must be **blocked or restricted according to the incident** and affected data/recipients assessed. Do not automatically use the planned period to "allow unwrap until quarter-end" while raw-key compromise risk remains unaddressed.

### 8.5. DESTROYED

Key material is destroyed with appropriate evidence and provider semantics. Destroying a key can render data unrecoverable; beforehand, **wrapped DEKs, backups, legal holds, recovery, certificate/trust dependencies, and approvals** must be evaluated.

## 9. How Does Cryptoperiod Differ from Rotation?

**Cryptoperiod is the policy governing the permitted usage window of a key**; **rotation is the action of transitioning to new key material/version**. The two concepts are linked, not synonymous.

### 9.1. Proper Rotation

A typical rotation includes:

1. **Generate new key material** within an approved boundary using a CSPRNG/KMS/HSM.
2. Assign a new **key ID/version**, owner, purpose, policy, cryptoperiod, and audit references.
3. Prepare IAM, backup/DR, dependent services/recipients, and activate.
4. Switch `primaryForNewUse` from the old version to the new one.
5. Prohibit new-use on the old version when its period ends.
6. Handle old ciphertexts/wrapped DEKs/tokens/signatures per the recipient period and migration plan.
7. Retire/destroy the old version once no valid dependencies remain or another valid decision applies.

**Renaming the `current` alias, renaming a variable, or updating `createdAt` does not replace key material.**

### 9.2. Scheduled Rotation vs. Emergency Rotation

**Scheduled rotation:** based on cryptoperiod, usage, and planning to proactively reduce risk. **Emergency rotation:** triggered by suspected key compromise, entropy misconfiguration, provider compromise, key loss, or trust revocation; may require **re-encryption** and incident/legal response, not merely setting a new key for future data.

### 9.3. Rotation Does Not Undo Exposed Data

If an attacker already holds the **DEK and ciphertext**, switching to a new KEK or merely rewrapping the DEK **does not revoke** that raw DEK copy. If the attacker holds the old KEK and an old wrapped DEK, they can still unwrap offline. When key material may have been exposed, evaluate **new DEK + re-encryption**, accessed data, and copied backups/ciphertexts.

## 10. Example Timeline: KEK, DEK, and Backups

Suppose a system stores long-term payment records. KEK `payments-kek/v4` is created on **2026-12-01** and activated on **2026-12-05**.

| Hypothetical Timestamp | Event | Permitted Actions |
| --- | --- | --- |
| **2026-12-01** | Generate KEK `v4` in HSM/KMS | Provisioning/pre-active only |
| **2026-12-05** | Activate `v4` | Wrap new DEKs and unwrap old DEKs per authorization |
| **2027-02-15** | Generate successor `v5` | Prepare grants, audit, backups, canary |
| **2027-03-05** | Switch primary to `v5` | `v4` cannot wrap new; may unwrap old |
| **2027-03 to 2027-08** | Rewrap DEKs protected by `v4` | Read using exact key version, verified migration |
| **2027-09-05** | Planned end of `v4` old-use | Close only if ciphertexts and backup/retention are handled |
| **After dependency sign-off** | Destroy `v4` per policy | No remaining permissions or old material |

### 10.1. An Important Reality: Backups Can Outlive the Plan

If a 2026 backup contains `wrappedDEK=Wrap(KEK_v4, DEK_A)`, destroying `KEK_v4` before the backup can be restored via an alternative plan will lose the ability to decrypt the backup. **A cryptoperiod does not justify ignoring the existence of backups.**

### 10.2. What Does "Old-Use Ended" Mean If Old Ciphertexts Remain?

In a properly governed system, by `oldUseUntil` there must be **completed migration/rewrap/re-encryption, a decision that the old data is no longer needed, or an approved exception**. You do not simply run a cron job to delete the key on that date without a dependency preflight.

### 10.3. Data Retention and Cryptoperiod Are Two Independent Axes

An invoice table may be retained for **7 years**, while a KEK wraps new DEKs for only **a few months per hypothetical policy**. Managing multiple key versions and rewrapping allows bounding new-use while still meeting retention. None of the example durations here constitute a "universal 90/180-day standard recommendation" for all organizations.

## 11. Envelope Encryption: Cryptoperiods at Two Key Tiers

In **envelope encryption**, a DEK encrypts data and a KEK wraps the DEK. Because there are **two tiers**, **two separate cryptoperiods and dependencies** must be governed.

~~~mermaid
sequenceDiagram
    participant Data as Data service
    participant Policy as Policy/IAM
    participant KMS as KMS/HSM holding KEK
    participant Store as Database
    Data->>Policy: Check tenant/purpose + DEK/KEK new-use policy
    Policy-->>Data: Allow encrypt + active KEK version
    Data->>Data: Generate DEK + AEAD Encrypt, unique nonce
    Data->>KMS: Wrap DEK with KEK v5
    KMS-->>Data: Wrapped DEK + provider key ref
    Data->>Store: Ciphertext/tag/nonce + wrapped DEK + KEK version
    Note over Data,Store: New DEK may stop encrypting after 1 object
    Data->>Policy: Later check read authz + old-use policy
    Policy-->>Data: Allow decrypt old data
    Data->>KMS: Unwrap using record's exact KEK version
    KMS-->>Data: DEK or protected operation per API
    Data->>Data: AEAD Decrypt + verify tag/AAD
~~~

### 11.1. DEK Cryptoperiod by Scope

A **per-object DEK** can be generated and used to encrypt exactly one object, after which it never needs permission for new encryption; its **recipient/decrypt period** depends on the object's retention. A **per-tenant DEK** shared across many records usually requires tighter time limits, operation counts, data volume bounds, and nonce strategy.

### 11.2. KEK Cryptoperiod for Wrapping

KEK `v4` may expire for **wrapping new DEKs** while still needing to **unwrap old DEKs** for migration. In many KMS systems, the `Disabled` key state blocks **both wrap and unwrap**, so do not use `Disable` to simulate "decrypt-only" if the provider does not support it. Instead, enforce **operation-level policy and primary version**, combined with actual provider state.

### 11.3. Rewrap vs. Re-Encrypt

~~~text
REWRAP (KEK rotation, DEK still trusted)
  ciphertext = AEAD_Encrypt(DEK_old, data)   // unchanged
  wrappedDEK = Wrap(KEK_new, DEK_old)        // change KEK layer

RE-ENCRYPT (DEK rotation or compromised DEK)
  DEK_new <- CSPRNG/KMS
  ciphertextNew = AEAD_Encrypt(DEK_new, data, nonceNew)
  wrappedDEKNew = Wrap(KEK_new, DEK_new)
~~~

**Rewrapping does not make an old DEK stronger.** If the DEK was exposed or had weak entropy, changing the KEK and rewrapping does not remediate that risk.

## 12. Cryptoperiod and Digital Signatures, Certificates, and PKI

For a **private signing key**, the originator period is the window during which **new signatures** may be created. Once the key stops signing, the **public verification key** can continue to be used to verify historical signatures per trust policy.

### 12.1. Distinguishing PKI Milestones

| Milestone | Meaning |
| --- | --- |
| `keyGeneratedAt` | Private/public key pair was generated |
| `signingActivationAt` | Start of permission for new `Sign` under signing service policy |
| `certificate.notBefore` | Certificate validity start per X.509 |
| `certificate.notAfter` | Certificate validity expiration |
| `signingNewUseUntil` | Private key stops signing new items |
| `certificateRevokedAt` | Certificate revoked via CA mechanism |
| `trustedTimestampAt` | Time evidence bound to the signature in an appropriate scheme |
| `verificationTime` | Time when the relying party validates the signature/trust chain |

**`certificate.notAfter` does not mean the private key is destroyed**; nor does it automatically solve **verifying signatures created before expiration**, especially when the certificate has already expired at verification time.

### 12.2. A Valid Signature Verification Does Not Prove Timely Signing

`Signature.verify() == true` only tells you **the signature mathematically matches the public key and data** under the scheme used. It **does not prove** when the signature was created, whether the signer was authorized, or whether the certificate was unrevoked. For signatures needing long-term historical protection, consider **trusted timestamps, validation data, certificate chains, CRL/OCSP, key usage, archival validation, and legal policy**.

### 12.3. HMAC and Legacy-Version Tokens

An HMAC key may generate new tokens until `newUseUntil`, and then remain usable to **verify old tokens** until the last token TTL expires. When using a key for HS256 JWTs or HMAC API tokens:

- Tokens must carry a **key ID/version** or reliable routing mechanism.
- Signers must not sign new tokens with a retired version.
- Verifiers accept old versions only within the **recipient period, token `exp`, issuer/audience, and revocation policy**.
- If the key is compromised, do not keep verifying normally just because token TTLs have not expired.

**JWT token expiry is not the signing key's cryptoperiod.** Both boundaries must be checked independently.

## 13. Cryptoperiod for Sessions, TLS, and Key Agreement

Keys used in session protocols have **different lifetimes and usage limits** from long-term storage keys.

### 13.1. Session Traffic Keys

In TLS 1.3, traffic secrets/keys are derived via a **standard key schedule**; keying material changes can occur on handshake/new connection or via key update mechanisms. AEAD, nonce/sequence, and protocol limits may require **key update/rekey before session timeout**.

Do not arbitrarily pick "rotate TLS traffic keys every 90 days" for a long-lived session while ignoring **record/sequence limits**. Use a maintained TLS stack and appropriate session/algorithm policies.

### 13.2. Ephemeral ECDHE/X25519 Keys

An ephemeral private key may be used for only one handshake or a very narrow protocol scope. It may **not be stored long-term in a central key inventory** per session; an organization can record the protocol/provider profile, session policy, and necessary audit without logging raw session keys.

### 13.3. Key Agreement Does Not Authenticate Peers by Itself

If an ECDH public key is not authenticated, MITM attacks remain possible even if the key-agreement key is short-lived. Cryptoperiods must be paired with **peer authentication, transcript binding, KDF/key separation, and key usage**.

### 13.4. PSKs and Device Keys

A PSK stored on an IoT device might live for months or years due to replacement logistics, but **rotation difficulty cannot be an excuse for default indefinite use**. Define per-device scope, rekey protocol, firmware/attestation, expiry, offboarding, and an incident plan. Sharing one PSK across thousands of devices makes revocation and incident blast radius much larger.

## 14. When Key Material Is Generated, Distributed, Stored, and Used Across Multiple Places

**A cryptoperiod belongs to specific material/version and operations/policy**, not merely an alias name or file path.

### 14.1. Generation Source and Creation Time

A key generated in an HSM on Dec 1, imported into another KMS on Dec 3, and activated on Dec 5 must have **generatedAt, importedAt, and activationAt** distinguished. Do not record `importedAt` as "time generated in target KMS" if the material already existed earlier at the source.

### 14.2. Distribution and Recipients

A recipient may be issued a wrapped DEK or KMS grant within an allowed window. **Recipient authorization expiry** may be shorter than or independent of the key cryptoperiod. After offboarding, the fact that a key is still active does not mean the recipient still has permission.

**Revoking a grant or certificate does not erase a raw DEK the recipient already received**, nor does it erase copied ciphertexts. When future access must be prevented, consider a new DEK/re-encryption and data access controls.

### 14.3. Memory, Cache, and Snapshots

Key material can remain in application RAM even after the key state transitions to retired. Caches, drift windows, and provider/native library memory exist. Policy needs TTL/caching scope, best-effort zeroization, security logs, and an invalidation plan. **Do not assume `state=RETIRED` in a database means all copies of the secret are gone.**

### 14.4. HSM/KMS Boundaries

If a KEK is generated and kept in an HSM as non-extractable, the organization must still monitor **`Wrap/Unwrap` call permissions**, PIN/session principals, operator approvals, and key usage. With an HSM or managed KMS, verify **supported provider operations** before claiming "new wraps blocked, old unwraps still allowed."

## 15. Designing an Enforceable Cryptoperiod Policy

A policy document stating "KEK rotates every 90 days" is insufficient if it omits **start time, blocked actions, exception conditions, accountable owners, and enforcement paths**.

### 15.1. Minimum Policy Attributes

| Attribute | Example | Rationale |
| --- | --- | --- |
| `keyId`, `version` | `billing-kek/v4` | Target exact material rather than alias |
| `keyClass` | `KEK` | Distinguish KEK/DEK/signing/HMAC |
| `owner` | `payments-security` | Accountability for decisions/rotation |
| `tenantScope` | `production/tenant-42` | Prevent cross-tenant usage |
| `algorithm/profile` | `AES-256-KW` | Approved scheme and strength |
| `generatedAt` | `2026-12-01T00:00:00Z` | Provenance |
| `activationAt` | `2026-12-05T00:00:00Z` | Start of authorized use |
| `newUseUntil` | `2027-03-05T00:00:00Z` | End of `WRAP_NEW` |
| `oldUseUntil` | `2027-09-05T00:00:00Z` | Planned end of `UNWRAP_OLD` |
| `maxNewUseOperations` | Value from risk/algorithm profile | Stop over-limit use before time expires |
| `allowedOperations` | `WRAP_NEW`, `UNWRAP_OLD` | Key usage separation |
| `lifecycleState` | `ACTIVE` / `RETIRED` / ... | State-based operation gating |
| `policyRevision` | `42` | Guard against stale configuration |
| `providerRef` | KMS key version reference | Link execution key and evidence |
| `rotationOwner/planRef` | Approved procedure | Avoid scrambling to find owners at expiration |
| `dependencySummary` | Wrapped DEKs/backups | Preflight before retire/destroy |

### 15.2. Sample JSON

~~~json
{
  "keyId": "billing-kek",
  "keyVersion": "v4",
  "keyClass": "KEY_ENCRYPTION_KEY",
  "ownerTeam": "payments-security",
  "tenantScope": "production/tenant-42",
  "algorithm": "AES-256-KW",
  "providerKeyRef": "kms://example/billing-kek/v4",
  "generatedAt": "2026-12-01T00:00:00Z",
  "activationAt": "2026-12-05T00:00:00Z",
  "newUseUntil": "2027-03-05T00:00:00Z",
  "oldUseUntil": "2027-09-05T00:00:00Z",
  "allowedNewOperations": ["WRAP_NEW"],
  "allowedOldOperations": ["UNWRAP_OLD"],
  "lifecycleState": "PRE_ACTIVE",
  "maxNewUseOperations": 1000000,
  "policyRevision": 42,
  "rotationPlanRef": "KEY-ROTATION-2027-014",
  "auditEvidenceRef": "audit-generation-00281"
}
~~~

This is an **illustrative schema**, not a standard KMS format. The key reference `kms://example/...` is a placeholder. `maxNewUseOperations` merely illustrates an **organization-defined cap**, not a universal cryptographic bound of AES-KW.

At the time this lesson was authored (2026-11-28), the sample key is still **PRE_ACTIVE**, because both its generation and activation dates are in the future. Do not label a key `ACTIVE` merely because an inventory record was created.

### 15.3. Policy Invariants

- `activationAt < newUseUntil <= oldUseUntil` in this **two-phase model**. Some key types do not have a recipient period in that form and need an appropriate schema.
- `keyId/version` and `providerKeyRef` must point to the same actual material.
- When a key is `COMPROMISED/REVOKED/DESTROYED`, no planned period automatically authorizes `Unwrap`.
- When policy changes, **revision and approval** must be recorded rather than silently rewriting history.
- Key usage requires **authenticated principal, tenant/resource/purpose authorization** in addition to time bounds.
- `createdAt` must not be overwritten by `importedAt` or inventory ingestion timestamps.
- `oldUseUntil` must not be extended indefinitely just because "backups are lying around" without data-owner/retention review.

### 15.4. Separating Current Policy from History

A policy may be amended after review; never overwrite an old `newUseUntil` in logs as if that deadline had **always existed**. Store **append-only policy history/events** with approver, reason, and effective time; the current inventory is only a view of the approved state.

## 16. Where Should Cryptoperiods Be Enforced?

**A policy written in a wiki does not protect keys if the execution path bypasses it.** Identify the boundaries that can genuinely block cryptographic operations.

### 16.1. Three Layers of Control

~~~mermaid
flowchart LR
    Request[Request: principal + tenant + operation] --> Auth[Application resource authorization]
    Auth --> Policy[Cryptoperiod/usage policy gate]
    Policy --> Broker[Key operation broker]
    Broker --> KMS[KMS/HSM API + IAM + key state]
    Policy --> Audit[Protected audit]
    Broker --> Audit
    KMS --> Audit
    Inventory[Key inventory + policy revision] --> Policy
    Monitor[Alerts on expiry/usage/compromise] --> Inventory
~~~

1. **Application authorization:** which data/tenant/resource does the caller have permission for?
2. **Key operation policy gate:** is the key version permitted for `Encrypt/Wrap/Sign` or `Decrypt/Unwrap/Verify` at that time, with remaining usage budget and valid state?
3. **KMS/HSM IAM/provider controls:** does the principal have operation permission and is the key still usable at the provider?

**Any single layer cannot fully replace the other two.** The KMS may not understand user invoice records; the application may not know the raw KEK was revoked at the HSM; the registry can go stale if clients cache it.

### 16.2. Providers May Not Match Originator/Recipient Period Semantics

A KMS key in the `Disabled` state may reject **both `Encrypt` and `Decrypt`**. To retire new ciphertext creation while still decrypting old data, **design application policy, IAM/grants, or separate key versions** according to vendor-supported capabilities. Do not assume an API has an `UNWRAP_ONLY` mode unless vendor documentation confirms it.

### 16.3. Preventing Bypass Paths

If all requests pass through an API gateway but another service account has direct KMS permissions, an attacker could bypass the application policy gate. For high-risk operations:

- Only **approved execution brokers/principals** have KMS permissions.
- Separate `Wrap`, `Unwrap`, `Sign`, `Delete`, and `Export` under least privilege.
- Apply provider-level key policies, grants, and conditions where supported.
- Audit directly at the KMS/HSM to detect operations that did not go through the broker.
- Policy changes, period extensions, root-key exports, and destruction require **separation of duties / quorum approval** per risk tier.

## 17. Java 17: Checking Cryptoperiod Before Wrap/Unwrap

The following example builds a **self-contained policy gate**, illustrating why time alone is insufficient. The code **does not generate, export, or unwrap secrets**: it decides whether **a request to use a specific KEK version** is permitted to proceed to the KMS/HSM.

It checks:

- `Clock/Instant` in UTC, **half-open** intervals.
- Key state `ACTIVE` or `RETIRED` according to operation.
- `WRAP_NEW` denied at/after `newUseUntil`.
- `UNWRAP_OLD` permitted only before `oldUseUntil` and while the key is **not compromised**.
- Tenant, identity/authorization, provider state, operation allowlist, and **usage budget**.
- `WRAP_NEW` disallowed once the key is `RETIRED`.

**Implementation warning:** the `authenticated/authorized` flags in the sample are **simulated results from a trusted security context**, never taken directly from a client request. Counters and state in the example **lack distributed transactions**, so production must use atomic/race-safe enforcement at the KMS/broker/DB plus auditing.

~~~java
import java.time.Clock;
import java.time.Instant;
import java.util.Objects;
import java.util.Set;

public final class CryptoperiodPolicyDemo {
    enum Operation { WRAP_NEW, UNWRAP_OLD }
    enum State {
        PRE_ACTIVE, ACTIVE, RETIRED,
        SUSPENDED, COMPROMISED, DESTROYED
    }

    record KeyPolicy(
            String keyId,
            String keyVersion,
            String tenant,
            Instant activationAt,
            Instant newUseUntil,
            Instant oldUseUntil,
            Set<Operation> allowedOperations,
            long maxNewUseOperations,
            long currentNewUseOperations,
            State state,
            int policyRevision,
            boolean providerEnabled) {
        KeyPolicy {
            if (keyId == null || keyId.isBlank()
                    || keyVersion == null || keyVersion.isBlank()
                    || tenant == null || tenant.isBlank()
                    || activationAt == null
                    || newUseUntil == null || oldUseUntil == null
                    || !activationAt.isBefore(newUseUntil)
                    || oldUseUntil.isBefore(newUseUntil)
                    || allowedOperations == null
                    || allowedOperations.isEmpty()
                    || maxNewUseOperations <= 0
                    || currentNewUseOperations < 0
                    || policyRevision <= 0
                    || state == null) {
                throw new IllegalArgumentException("Invalid key policy");
            }
            allowedOperations = Set.copyOf(allowedOperations);
        }
    }

    // authenticated/authorized values must come from the auth service,
    // not user-supplied fields.
    record UseRequest(
            String requestedKeyId,
            String requestedKeyVersion,
            String tenant,
            Operation operation,
            boolean authenticated,
            boolean authorized) {}

    record Decision(boolean allowed, String reasonCode) {
        static Decision allow() {
            return new Decision(true, "ALLOW");
        }
        static Decision deny(String code) {
            return new Decision(false, code);
        }
    }

    static Decision evaluate(
            KeyPolicy key, UseRequest request, Instant now) {
        Objects.requireNonNull(key);
        Objects.requireNonNull(request);
        Objects.requireNonNull(now);
        if (!request.authenticated() || !request.authorized()) {
            return Decision.deny("IDENTITY_OR_PERMISSION");
        }
        if (!key.keyId().equals(request.requestedKeyId())
                || !key.keyVersion().equals(request.requestedKeyVersion())
                || !key.tenant().equals(request.tenant())) {
            return Decision.deny("KEY_OR_TENANT_MISMATCH");
        }
        if (request.operation() == null
                || !key.allowedOperations().contains(request.operation())) {
            return Decision.deny("OPERATION_NOT_PERMITTED");
        }
        if (!key.providerEnabled()) {
            return Decision.deny("PROVIDER_DISABLED");
        }
        if (key.state() == State.SUSPENDED
                || key.state() == State.COMPROMISED
                || key.state() == State.DESTROYED
                || key.state() == State.PRE_ACTIVE) {
            return Decision.deny("KEY_STATE_DENIED");
        }
        if (now.isBefore(key.activationAt())) {
            return Decision.deny("NOT_YET_ACTIVE");
        }

        if (request.operation() == Operation.WRAP_NEW) {
            if (key.state() != State.ACTIVE) {
                return Decision.deny("NOT_ACTIVE_FOR_NEW_USE");
            }
            if (!now.isBefore(key.newUseUntil())) {
                return Decision.deny("NEW_USE_PERIOD_ENDED");
            }
            if (key.currentNewUseOperations()
                    >= key.maxNewUseOperations()) {
                return Decision.deny("USAGE_BUDGET_EXHAUSTED");
            }
            return Decision.allow();
        }

        // UNWRAP_OLD: ACTIVE or RETIRED may both be permitted per policy.
        if (!now.isBefore(key.oldUseUntil())) {
            return Decision.deny("OLD_USE_PERIOD_ENDED");
        }
        return Decision.allow();
    }

    static void requireAllowed(
            KeyPolicy key, UseRequest req, Clock clock) {
        Decision decision = evaluate(key, req, clock.instant());
        if (!decision.allowed()) {
            // Internally audit reasonCode; externally return minimal error.
            throw new SecurityException(
                    "Cryptoperiod/key policy denied: "
                    + decision.reasonCode());
        }
        // In a real system: verify IAM/provider/key state close to execution;
        // only then does the broker call KMS/HSM with the exact key version.
    }

    static void expectAllowed(
            KeyPolicy key, UseRequest request, String utcInstant,
            boolean expected) {
        boolean actual = evaluate(
                key, request, Instant.parse(utcInstant)).allowed();
        if (actual != expected) {
            throw new AssertionError(
                    "Expected allowed=" + expected + ", got " + actual);
        }
    }

    public static void main(String[] args) {
        KeyPolicy active = new KeyPolicy(
                "billing-kek", "v4", "tenant-42",
                Instant.parse("2026-12-05T00:00:00Z"),
                Instant.parse("2027-03-05T00:00:00Z"),
                Instant.parse("2027-09-05T00:00:00Z"),
                Set.of(Operation.WRAP_NEW, Operation.UNWRAP_OLD),
                1000L, 10L, State.ACTIVE, 42, true);

        UseRequest wrap = new UseRequest(
                "billing-kek", "v4", "tenant-42",
                Operation.WRAP_NEW, true, true);
        UseRequest unwrap = new UseRequest(
                "billing-kek", "v4", "tenant-42",
                Operation.UNWRAP_OLD, true, true);

        expectAllowed(active, wrap, "2026-12-04T23:59:59Z", false);
        expectAllowed(active, wrap, "2026-12-05T00:00:00Z", true);
        expectAllowed(active, wrap, "2027-03-04T23:59:59Z", true);
        expectAllowed(active, wrap, "2027-03-05T00:00:00Z", false);
        expectAllowed(active, unwrap, "2027-03-05T00:00:00Z", true);
        expectAllowed(active, unwrap, "2027-09-05T00:00:00Z", false);

        KeyPolicy retired = new KeyPolicy(
                active.keyId(), active.keyVersion(), active.tenant(),
                active.activationAt(), active.newUseUntil(),
                active.oldUseUntil(), active.allowedOperations(),
                active.maxNewUseOperations(),
                active.currentNewUseOperations(),
                State.RETIRED, active.policyRevision(), true);
        expectAllowed(retired, wrap, "2027-03-06T00:00:00Z", false);
        expectAllowed(retired, unwrap, "2027-03-06T00:00:00Z", true);

        KeyPolicy compromised = new KeyPolicy(
                active.keyId(), active.keyVersion(), active.tenant(),
                active.activationAt(), active.newUseUntil(),
                active.oldUseUntil(), active.allowedOperations(),
                active.maxNewUseOperations(),
                active.currentNewUseOperations(),
                State.COMPROMISED, active.policyRevision(), true);
        expectAllowed(
                compromised, unwrap, "2027-03-06T00:00:00Z", false);

        UseRequest wrongTenant = new UseRequest(
                "billing-kek", "v4", "tenant-99",
                Operation.UNWRAP_OLD, true, true);
        expectAllowed(active, wrongTenant, "2027-01-10T00:00:00Z", false);

        // Clock injection supports testing at the exact boundary.
        Clock boundaryClock = Clock.fixed(
                Instant.parse("2027-03-05T00:00:00Z"),
                java.time.ZoneOffset.UTC);
        try {
            requireAllowed(active, wrap, boundaryClock);
            throw new AssertionError("Boundary wrap was accepted");
        } catch (SecurityException expected) {
            // PASS: policy denies wrap at exact newUseUntil.
        }

        System.out.println("Cryptoperiod policy demo: PASS");
    }
}
~~~

### 17.1. Running and Reading Results

Save the Java code into `CryptoperiodPolicyDemo.java` in a Java 17 learning environment and compile/run it as a standalone class. No KMS/HSM installation is needed because **the code only evaluates metadata/decisions** without accessing raw keys.

When run, all expected checks pass and print:

~~~text
Cryptoperiod policy demo: PASS
~~~

### 17.2. Important Limitations of the Demo

1. **Not a production authorization system.** The boolean `authorized` must be granted and verified by **IAM/resource policy**; never supplied by the client.
2. **Not atomic usage accounting.** Two workers could both see `current=999` and allow wrapping if counters are only read from cache. Production needs **atomic reserve/increment**, provider/broker enforcement where available, and reconciliation.
3. **Provider state can change between check and use.** Verify at the execution boundary and block direct bypasses to the KMS.
4. **Internal reason codes can be sensitive.** Do not disclose the existence/non-existence of a key version or tenant to unauthorized callers.
5. **Does not model every key class.** Public-key `VERIFY`, TLS traffic keys, and HMAC have different semantics. Use dedicated policies rather than forcing every key into two `WRAP/UNWRAP` operations.
6. **Does not address distributed clock uncertainty** beyond using `Instant` and `Clock`. Time synchronization and clock-drift monitoring are required.
7. **Does not modify real key state in a KMS/HSM**; the policy gate is an application layer and requires additional IAM/HSM enforcement.

### 17.3. Additional Test Cases Needed for Implementation

Beyond the boundaries:

- Valid key ID/token but **different key version**.
- Unauthenticated principal or revoked IAM permissions.
- Prohibited `EXPORT` or `DELETE` operations.
- Provider disabled even though the registry says `ACTIVE`.
- Current usage equal to max usage.
- Key status `SUSPENDED`, `COMPROMISED`, `DESTROYED`.
- Stale policy revision or unapproved key generation/import.
- Retries/timeouts when an operation was just processed by the provider.
- Clock skew between gateway, workers, and KMS audit logs.

## 18. Clocks, UTC, and Time Boundaries in Distributed Systems

A cryptoperiod is meaningful only if the system agrees on **the exact instant considered valid**.

### 18.1. Use `Instant`/UTC

Record timestamps in ISO 8601 UTC:

~~~text
activationAt  = 2026-12-05T00:00:00Z
newUseUntil   = 2027-03-05T00:00:00Z
oldUseUntil   = 2027-09-05T00:00:00Z
~~~

Do not use `2027-03-05 07:00` without a timezone in multi-region systems. Java `LocalDateTime` carries no offset/timezone; `Instant` is better suited for comparing absolute points in time.

### 18.2. Clock Skew and Timestamp Source

Two nodes can differ by milliseconds or seconds. Right on the `newUseUntil` boundary, one node may allow while another denies, causing **inconsistent enforcement**. Synchronize time, monitor drift alerts, and define a clear **trusted clock source at the enforcement point**. Do not rely on caller-supplied timestamps.

### 18.3. Measuring Elapsed Durations vs. Determining Deadlines

A monotonic clock is appropriate for measuring **elapsed duration within the same process**; it does not represent UTC calendar time across machines. Monotonic time can be used for timeouts/retries, whereas **cryptoperiod deadlines** must rely on an appropriately authenticated/governed time source.

### 18.4. No Arbitrary Grace Periods

Some systems need a buffer for clock drift or rollout, but **never silently add 5 minutes after `newUseUntil` to keep signing/wrapping**. If a grace period is needed, it must be explicitly defined in policy, approved per risk tier, and enforced consistently; in a key compromise, scheduled grace does not apply.

## 19. Automation and Pre-Expiration Rotation Planning

A design that only alerts **on the exact day a cryptoperiod expires** is usually too late, because generating a successor, granting IAM permissions, distributing public keys, migrating data, and testing restores still remain.

### 19.1. Preparation Milestones

~~~mermaid
flowchart LR
    Discover[Inventory keys + owners + deadlines] --> Plan[Plan rotation + dependency scan]
    Plan --> Generate[Generate successor + provenance]
    Generate --> Validate[Pre-active tests, provider/IAM, backups]
    Validate --> Activate[Cutover primary for new use]
    Activate --> Migrate[Rewrap / re-encrypt + audit]
    Migrate --> Restore[Restore/verification rehearsal]
    Restore --> Retire[Retire old key; deny new use]
    Retire --> Destroy[Destroy when dependencies permit]
~~~

A real workflow needs an owner, approvals, a migration window, a rollback plan, a canary, and audit links. Successor deployment lead time should be calculated **far enough ahead of `newUseUntil` to complete required steps**; no single "7 days ahead" lead time fits every key class.

### 19.2. Event-Driven Rotation

Beyond scheduled dates, early rotation may be triggered when:

- A usage/nonce threshold is reached.
- HSM/KMS key rotation policy or cryptographic profile changes.
- A provider/firmware advisory affects key generation.
- Owner/tenant boundaries change, or a recipient is offboarded.
- An anomaly or compromise is confirmed.

### 19.3. Idempotency and Rollback

A rotation job may be retried after a timeout. Ensure:

- A `rotationOperationId` and exact old/new key refs.
- Idempotent key creation APIs where provider-supported; otherwise reconcile key objects before retrying.
- **CAS/transactions** when updating `primaryForNewUse`, wrapped DEKs, and metadata versions.
- Canary decrypt/verify for both new and old versions.
- A rollback plan that never reverts to a **revoked/compromised key**.

## 20. Key Inventory and Auditing for Cryptoperiods

Cryptoperiod governance requires an inventory capable of answering: **which version is allowed to do what at what time, how much has it been used, who owns it, and what data still depends on it**.

### 20.1. Key Inventory Fields

| Group | Examples | Meaning |
| --- | --- | --- |
| Key identity | `keyId`, `version`, `keyClass` | Exact material |
| Source | `generationMethod`, `providerKeyRef`, `generatedAt` | Provenance and security boundary |
| Purpose | `algorithm`, `allowedOperations`, `tenantScope` | Cryptographic scope |
| Time | `activationAt`, `newUseUntil`, `oldUseUntil` | Usage periods |
| State | `PRE_ACTIVE/ACTIVE/RETIRED/REVOKED/DESTROYED` | Lifecycle enforcement |
| Usage | `wrapCount`, `encryptCount`, `lastUsedAt` | Limits and anomalies |
| Governance | `ownerTeam`, `policyRevision`, `approvalRef` | Accountability/controls |
| Dependencies | `wrappedDekCount`, `backupRefs`, `consumers` | Rewrap/restore/destruction |
| Evidence | `providerAuditRef`, `rotationPlanRef` | Auditing |

### 20.2. Sample Audit Event

~~~json
{
  "eventType": "KEY_OPERATION_DENIED",
  "keyId": "billing-kek",
  "keyVersion": "v4",
  "operation": "WRAP_NEW",
  "principal": "billing-data-service",
  "tenantScope": "production/tenant-42",
  "policyRevision": 42,
  "reasonCode": "NEW_USE_PERIOD_ENDED",
  "evaluatedAt": "2027-03-05T00:00:00Z",
  "keyState": "RETIRED",
  "providerRef": "kms://example/billing-kek/v4",
  "operationId": "wrap-request-00281",
  "auditSequence": 18372
}
~~~

**This is an example**, not a vendor-standard log format. Real logs must not claim the provider denied an operation if only the application layer denied it; separate `APPLICATION_POLICY_DENIED` from `PROVIDER_DENIED` according to evidence source.

### 20.3. Do Not Log Key Material

Audits only need **key reference/version, principal, operation, scope, timestamp, policy revision, and outcome**. **Do not log raw DEKs, KEKs, private keys, seeds, HMAC keys, PSKs, bearer tokens, or plaintext.** Even tenant/key path metadata can be sensitive and requires access control.

### 20.4. Integrity of History

If an attacker can alter `newUseUntil` and the audit log, they can legitimize use of an old key. Require **append-only or tamper-evident auditing**, access control over policy/timestamp edits, independent provider logs, and revision checks. Storing a SHA-256 digest alongside an event **does not make a log immutable** if an attacker can modify both.

## 21. Metrics and Alerts to Monitor

| Metric / Alert | Meaning |
| --- | --- |
| `keysWithoutOwner` | Unclear who is responsible for rotation |
| `keysMissingCryptoperiod` | No clear deadlines or hard limits |
| `newUseDeadlineSoon` | Approaching end of new encrypt/wrap/sign window |
| `successorNotReady` | New key not yet provisioned/IAM-granted/activated |
| `newUseAfterDeadline` | Evidence of policy violation |
| `oldUseAfterDeadline` | Old-use operation beyond permitted period |
| `revokedKeyUsed` | Bypass or stale policy |
| `usageThresholdNear` | Approaching operation/nonce/keying limits |
| `unexpectedProviderKeyState` | Inventory and KMS/HSM out of sync |
| `oldKeyCiphertextDependencies` | Many records/DEKs/backups still using old key |
| `rewrapOrReencryptBacklog` | Migration slow or failing |
| `restoreFailureWithOldKey` | Backups unreadable after rotation |
| `rotationApprovalOverdue` | Quorum/owner approval lagging |
| `cryptoperiodPolicyDrift` | Revision/clock/IAM mismatch across nodes |

### 21.1. Why a "3 Days Left" Alert Is Insufficient

A root CA key or a KEK protecting billions of DEKs may require **many preparation/testing steps**; a per-object DEK can rotate almost instantaneously. Alert lead times must be based on **migration duration, impact, error budget, and operational structure**, not hardcoded for all key types.

### 21.2. Where Does the Data Come From?

The application can log `policyGateDecision`, the KMS/HSM logs actual operations, the inventory stores key state, and the database stores ciphertext key versions. Cross-check these sources rather than blindly trusting an in-app incremented counter.

## 22. When a Cryptoperiod Is Exceeded or a Key Is Compromised

A key may be used beyond its cryptoperiod due to **a bypass path, stale deployment, clock error, overly broad admin grants, or manual intervention**. Classify the incident before acting.

### 22.1. Use After `newUseUntil`

1. **Block new-use** at the broker and provider as supported.
2. Identify **key ID/version, operation, timestamps, principal, and number of ciphertexts/documents** created in violation of policy.
3. Check **clock skew**, policy revisions, IAM bypasses, and state-transition bugs.
4. Generate/activate a successor if none exists, without silently switching to a weak algorithm or key.
5. Evaluate whether objects created past the deadline need rewrapping, re-encryption, or re-signing.
6. Fix rules, add boundary tests, and run an independent audit.

A period violation **does not automatically mean plaintext was leaked**; severity depends on cause, cryptography, usage volume, and threat model.

### 22.2. Raw KEK Compromise

If an attacker holds the old KEK and old wrapped DEKs, they can unwrap offline even after the system **rewraps current records**. Assess **affected DEKs, copied ciphertexts and backups, and data access**, and rotate DEKs/re-encrypt when risk requires. **Rotation does not erase bytes an adversary has already collected.**

### 22.3. Private Signing Key Compromise

Do not merely stop signing new items. **Revoke/replace trust**, determine which signatures may have been forged, check PKI/certificate status and trusted timestamps, and notify affected verifiers/recipients.

### 22.4. Compromised KMS API Credentials

Private/secret keys may remain non-extractable, yet an attacker can call **`Decrypt/Unwrap/Sign`** under valid permissions. Revoke the principal/grants/sessions, reconcile provider audits, identify returned DEKs/plaintexts/signatures, and evaluate key/data rotation according to actual scope.

### 22.5. Do Not Delete Keys Early to Hide Mistakes

Destroying an old key immediately upon discovering out-of-policy usage can destroy forensic evidence or data still needed. Containment should **halt operations, isolate the principal, and preserve audits**, then resolve dependencies and destroy per runbook/approval.

## 23. Backups, Disaster Recovery, and Cryptographic Erasure

**Cryptoperiod policy** and **retention/DR policy** must be designed together.

### 23.1. Restore Testing Is a Prerequisite for Destruction

When destroying an old KEK, check:

- Do databases/backups/snapshots still hold **wrapped DEKs** under that key version?
- Is the KMS/HSM key object replicated/imported/restored into the DR region via a supported mechanism?
- Do key attributes/permissions match the primary environment?
- Do certificates/private signing keys or root keys have valid archive copies?
- Has `Decrypt/Unwrap/Verify` on old data been tested per policy?
- Are there legal holds and evidence retention periods to preserve?

**A failed restore rehearsal is a signal to halt destruction**, not a reason to export a raw KEK to a file.

### 23.2. Do Not Confuse Availability with Lifetime

A key may be `RETIRED` yet still need to exist within the backup/restore boundary; it does not necessarily need to stay **online for every workload**. Depending on the provider, archival/recovery controls, role separation, and operation restrictions can reduce exposure.

### 23.3. Crypto-Erasure

**Cryptographic erasure** renders data unreadable by destroying the required key material, assuming **no recoverable copies of the key/DEK/plaintext remain**. Deleting a KEK in KMS does not prove erasure if raw DEKs exist in backups, RAM dumps, exports, or attacker-held copies.

**Key destruction can be irreversible.** It requires a dependency inventory, data-owner approval, key custodian, audit evidence, and **quorum approval** per risk tier when impact is broad.

## 24. Case Study: Cryptoperiod Management for a Multi-Tenant Invoicing System

Suppose a SaaS provides invoicing for **300 tenants**. Sensitive data is encrypted with per-object DEKs wrapped by **per-tenant KEKs** in a managed KMS. The system must meet long retention requirements, support multi-region DR/backups, and limit blast radius if one workload is compromised.

### Phase A — Assessing the Initial State

The security team discovers:

- Logical key `invoices-kek` has multiple aliases, but the inventory does not track **exact key versions**.
- The application calls `GenerateDataKey` using a KEK that has existed for over two years.
- There is no clear owner for the rotation plan, even though new data is continually encrypted.
- Backups contain old wrapped DEKs, with no recent **restore rehearsal**.
- Application policy checks only `isEnabled`, not `newUseUntil`.
- KMS IAM grants overly broad `Decrypt` permissions to a shared service.

Although all keys live in KMS, the system lacks **cryptoperiod enforcement** and **dependency mapping**.

### Phase B — Setting Policies by Key Class and Tenant

The Key Owner and Data Owner define:

- **Per-object DEK:** used to encrypt one payload; stores wrapped DEK, version, nonce/AAD, and ciphertext. Never reuse a DEK to encrypt new documents out of scope.
- **Per-tenant KEK:** defines start of `WRAP_NEW`, end of `WRAP_NEW`, an `UNWRAP_OLD` phase for migration and backups, plus a usage threshold.
- **Signing key** (if present): separate originator sign period, public verification trust, and certificate lifecycle.
- **KMS principals:** only authorized workloads have `Wrap/Unwrap` for the exact tenant/purpose.
- **Audit:** every operation logs exact key ID/version, principal, tenant, and policy revision; never raw keys.

Timelines are driven by the **risk model and migration constraints**, not copied as "90 days" from another system.

### Phase C — Preparing the Successor

Operations generates KEK `tenant-A/v5` within the approved KMS/HSM boundary and verifies algorithm, entropy/provenance, export policy, IAM, key state, audit, and backup path. The new key is placed in **PRE_ACTIVE**, receiving no production traffic yet.

At the approved time, the key is activated for `WRAP_NEW`, and the application switches the tenant's **primary key version**. The system leaves key IDs on old records untouched.

### Phase D — Controlled Rewrapping

Workers read DEKs still wrapped by `tenant-A/v4` and use the appropriate KMS API to rewrap them under `v5`:

~~~text
Before:
  Data ciphertext = AEAD_Encrypt(DEK_A, invoice_123)
  Wrapped DEK     = Wrap(KEK_v4, DEK_A)

After rewrap:
  Data ciphertext = AEAD_Encrypt(DEK_A, invoice_123)  // unchanged
  Wrapped DEK     = Wrap(KEK_v5, DEK_A)
~~~

The job updates **wrapped DEK + KEK version + metadata** in the same transaction with an **optimistic concurrency guard**, checkpointing, and non-overwriting retries. While migration runs, `v4` is allowed for **`UNWRAP_OLD`** per policy if no compromise is suspected; `WRAP_NEW` is prohibited.

### Phase E — Checking Backups and DR

An old snapshot still holds wrapped DEKs under `v4`. The team **does not destroy `v4`** just because 100% of records in the primary DB have been rewrapped. They verify restore capability, data retention, archive migration, and historical access permissions; if old backups cannot be rewritten, they document a clear decision on safely retaining the old key or updating the retention plan.

### Phase F — Handling a Hypothetical Incident

One month later, an IAM audit detects abuse of a credential with `Unwrap` permission for tenant A. Security:

1. Blocks the principal/grants and related endpoints.
2. Inspects actual KMS operations rather than relying solely on app logs.
3. Identifies which key versions/DEKs were unwrapped and the corresponding data.
4. If DEKs may have been exposed, generates new DEKs and **re-encrypts** the required objects.
5. Does not claim "rotating the KEK fixed everything" if an attacker obtained raw DEKs or old ciphertexts.

**Case study takeaway:** a cryptoperiod is **an enforceable policy on keys/versions/operations, bound to real data and real permissions**. A single expiration date or a `rotated=true` flag is not proof of security.

## 25. Common Mistakes

| Mistake | Consequence | Right Approach |
| --- | --- | --- |
| Treating cryptoperiod = key age from `createdAt` | Inactive keys get miscounted for usage | Define `activationAt` and policy semantics |
| Storing only a single `expiresAt` field | Cannot distinguish encrypt-new from decrypt-old | Originator/recipient usage per key class |
| Treating expiration date as auto-delete date | Backups/ciphertexts can become unreadable | Dependency preflight and destruction plan |
| Applying a blanket "90-day rotation" to all keys | Mismatches signing/backup/ephemeral needs | Risk/usage/algorithm-specific periods |
| Allowing new encryption with a retired key | Grows ciphertexts tied to old key | Block `WRAP_NEW/ENCRYPT_NEW` at enforcement point |
| Assuming KMS `Disabled` means decrypt-only | Restores/unwrapping may be blocked | Verify provider semantics before rollout |
| Checking only `now < newUseUntil` | Ignores revoked/tenant/operation/state | Combine time, IAM, state, and usage budget |
| Relying on client-sent clocks | Can backdate and bypass policy | Trusted server/KMS time, UTC, and drift monitoring |
| Silently adding a grace period past the deadline | Violates approved cryptoperiod | Explicit exception policy, no silent extension |
| Using a key past usage/nonce limits before expiry | Severe cryptographic risk | Usage gates and threshold-based rotation |
| Reusing a nonce under the same AES-GCM key | Severe security failure | Uniqueness strategy, rekey near limits |
| Changing an alias without creating new material | Fake "rotation", unchanged risk | New key generation/version |
| Storing key version only in cache | Cannot decrypt old records after cutover | Persist exact version/provider key ref with ciphertext |
| Only rewrapping a compromised DEK | Attacker can still decrypt | New DEK + re-encryption as needed |
| KEK exposed, rewrapping without checking stolen blobs | Data exposure continues | Incident impact/DEK assessment |
| KMS principal can unwrap across all tenants | Confused deputy, large blast radius | IAM/resource auth, tenant isolation |
| Non-extractable HSM so no audit needed | API misuse goes undetected | Audit actual `Sign/Decrypt/Unwrap` calls |
| Policy exists only in a wiki | Callers bypass, key used past deadline | Gates at service/broker/provider + negative tests |
| Local-only counter for usage limits | Race conditions across nodes | Atomic accounting / provider enforcement |
| Preparing successor only at expiration | Outages or unauthorized extensions | Alerts/rotation plan ahead of deadline |
| Deleting old KEK when primary DB is 100% rewrapped | Backups/DR may become useless | Dependency scan, archives, and restore rehearsal |
| Assuming `Signature.verify()` proves signing time | Accepting forged or untrusted signatures | Timestamps/certificates/revocation/trust policy |
| Dropping old public keys for historical verification | Unable to verify old transactions | Public trust/retention independent of private key |
| Allowing unlogged edits to `policyRevision` | Hard to audit who extended a cryptoperiod | Append-only policy history / quorum |
| Logging raw KEKs/DEKs during debugging | Creates another secret exposure incident | Log metadata and provider evidence only |

## 26. Production Cryptoperiod Implementation Checklist

- [ ] Defined **cryptoperiod** per key material/version and permitted operations?
- [ ] Separated **originator-usage** and **recipient-usage** with semantics suited to each key class?
- [ ] Distinguished **creation/import, activation, new-use end, old-use end, retirement, revocation, and destruction**?
- [ ] Avoided applying one generic duration without threat modeling across DEKs, KEKs, signing, HMAC, PSKs, and session keys?
- [ ] Selected durations based on **risk, data lifetime, algorithm/provider, key exposure, operation volume, and policy**?
- [ ] Can usage/nonce/message limits halt key use **before the calendar expiration**?
- [ ] For AES-GCM, ensured **nonce uniqueness** and handled multi-node/VM snapshot/restart cases?
- [ ] Does key inventory retain **exact key ID/version**, owner, purpose, tenant scope, generation provenance, and provider reference?
- [ ] Are timestamps in **UTC/`Instant`**, half-open intervals, with sufficiently reliable clock synchronization?
- [ ] Are `WRAP_NEW/ENCRYPT_NEW/SIGN_NEW` blocked **right at `newUseUntil`**, without arbitrary grace periods?
- [ ] Are `UNWRAP_OLD/DECRYPT_OLD/VERIFY_OLD` governed **separately and consistently with key state/provider/trust policy**?
- [ ] If a key is `COMPROMISED/REVOKED`, do operations stop per runbook **regardless of remaining planned time**?
- [ ] Does the application enforce **resource authorization**, least-privilege IAM, and a policy gate not bypassable by direct KMS calls?
- [ ] Are actual KMS/HSM key states and grants reconciled rather than assuming `Disabled` means decrypt-only?
- [ ] Is there atomic **operation count/usage budget** enforcement for distributed workloads?
- [ ] Is there a **rotation plan** with successor pre-generation/testing ahead of the deadline?
- [ ] Does cutting over the primary key version **preserve key references for old data**?
- [ ] Was **KEK rewrap** vs. **new DEK + re-encryption** chosen based on actual compromise status?
- [ ] Does signing-key rotation account for **PKI/JWKS/public verifiers, certificate validity, revocation, and historical timestamps**?
- [ ] Do TLS/session/PSK keys have **protocol-specific rekey/epoch/record limits** rather than an arbitrary fixed period?
- [ ] Were backups, archives, snapshots, wrapped DEKs, and retained data inventoried before retirement/destruction?
- [ ] Is there a **restore rehearsal** proving old ciphertexts remain readable under policy?
- [ ] Do Key Owner, Data Owner, Security, and KMS Custodian have clear responsibilities and approval/quorum for root keys/destruction?
- [ ] Is there **break-glass containment** to revoke during emergencies without depending on permanent-destruction quorum?
- [ ] Do audit logs capture `keyId/version`, operation, principal, policy revision, timestamp, and outcome **without raw keys/plaintext**?
- [ ] Are there metrics/alerts for **upcoming deadlines, usage thresholds, out-of-policy new-use, old dependency backlogs, and restore failures**?
- [ ] Are there negative tests for pre-activation, exact deadline, post-deadline, wrong tenant, revoked state, stale policy, and disabled provider?
- [ ] Were idempotency, CAS, timeouts, and concurrency tested during rotation/re-encryption?
- [ ] Does every period-extension exception have a **reason, approver, TTL, and audit**, without silently editing timestamps?

## 27. Self-Check Questions

**1. What is a cryptoperiod?**  
It is the time interval during which a key version is authorized for use by authorized entities for specific cryptographic operations. It is neither the physical lifespan of a key nor a file deletion date.

**2. How does the originator-usage period differ from the recipient-usage period?**  
The originator period permits **creating new protection** such as encrypt/wrap/sign; the recipient period permits **processing old protection** such as decrypt/unwrap/verify, when key class and trust policy allow.

**3. Why should a key past `newUseUntil` not be deleted immediately?**  
Ciphertexts, wrapped DEKs, backups, and historical data may still require unwrapping/decryption. Dependencies and migration/retention must be checked before destruction.

**4. If a key is generated on Dec 1 and activated on Dec 5, does its cryptoperiod automatically begin on Dec 1?**  
No. It must follow the **policy definition** and `activationAt`/approved events, not default to creation time.

**5. Can a single 90-day cryptoperiod be used for every key?**  
It should not be. Per-object DEKs, KEKs, root CA keys, HMAC token keys, and ephemeral TLS keys have different risks, operations/usage, and historical-processing lifetimes.

**6. Why might an AES-GCM key need to rotate before its scheduled deadline?**  
Because nonce uniqueness, message/byte/operation limits, and active risks can force retirement earlier than the calendar schedule.

**7. If using a half-open interval, is `WRAP_NEW` permitted when `now == newUseUntil`?**  
No. With `activationAt <= now < newUseUntil`, the exact endpoint is already outside the originator period.

**8. Does a `Disabled` KMS key always allow Decrypt Old while blocking Encrypt New?**  
No. Many providers block all operations when Disabled. Verify capabilities and apply an appropriate operation policy.

**9. Is rotation just switching an alias from `v4` to `v5`?**  
No. True rotation requires **new key material/version**, lifecycle management, cutover, dependency management, and auditing.

**10. When a KEK expires for wrapping new DEKs, can it still unwrap old DEKs?**  
Possibly, **if** it is still within its recipient period, uncompromised, authorized, and supported by the provider. Do not assume every state allows it.

**11. When rotating a KEK and rewrapping DEKs, must data ciphertexts be re-encrypted?**  
Usually not if the DEK remains trusted; only the wrapped DEK layer changes. However, if the DEK was exposed or the AAD/algorithm/data key must change, re-encryption may be required.

**12. If the raw KEK and old wrapped DEKs were stolen, is rewrapping current records enough?**  
No. The attacker can unwrap the old copies offline. Evaluate new DEKs/re-encryption and the impact of copied data.

**13. Why is `Signature.verify()==true` insufficient to prove a signature was created within the signing period?**  
Mathematical verification does not prove signing time or authorization. Trusted timestamps, chains, certificate validity, and revocation policies may be needed.

**14. Is JWT `exp` the cryptoperiod of the HMAC signing key?**  
No. `exp` belongs to a specific token. The signing key has its own window for issuing new tokens and verifying old ones, combined with issuer/audience/revocation checks.

**15. If a worker checks that a counter is below max before calling KMS, is the usage budget guaranteed not to be exceeded?**  
Not when multiple workers run concurrently. **Atomic reservation/increment** or enforcement at the execution point is required.

**16. Why is using the client's clock for cryptoperiod checks dangerous?**  
A client can backdate/forward-date or suffer clock drift. Use time from a trusted enforcement service/provider, with clock synchronization and auditing.

**17. Must a KEK retained for backups stay online with `Wrap` permission?**  
Not necessarily. Recovery/unwrap capability can be retained under provider/capability controls while preventing new protection creation.

**18. When a key is suspected of compromise before `newUseUntil`, can it keep being used until the period ends?**  
No. Containment and incident response may require immediate halt; a planned cryptoperiod never overrides security assessment.

**19. Should a key be destroyed once a rotation job reports 100% rewrapped on the primary DB?**  
Not yet. Check backups/archives/replicas, historical data state, and run a restore rehearsal.

**20. Where must a good cryptoperiod policy live?**  
In governance/inventory **and at enforcement points** (application/broker/KMS/HSM/IAM as appropriate), with auditing, tests, and bypass controls.

## Takeaways

**A cryptoperiod is the authorized time span for using a cryptographic key for specific operations, not merely a key-file expiration date.** Separate **originator-usage** (creating new protection) from **recipient-usage** (processing old protection) per key class, and distinguish **generation date, activation, rotation, retirement, revocation, certificate validity, backup retention, and destruction**. Cryptoperiods must be grounded in **risk, algorithms, usage/nonce limits, DEK–KEK management, PKI/signing/TLS, KMS/HSM semantics, and data dependencies** — never one duration applied blindly to all keys. In production, enforce them with **clear key inventory/versions, policy gates driven by UTC/trusted clocks, IAM and tenant authorization, atomic usage controls, successor preparation, context-appropriate rewrap/re-encrypt, audits, restore tests, and incident response**. The closing rule is: **stop creating new protection on time, retain old-data processing only while authorized and genuinely needed, and never destroy a key before understanding every consequence of losing it**.
