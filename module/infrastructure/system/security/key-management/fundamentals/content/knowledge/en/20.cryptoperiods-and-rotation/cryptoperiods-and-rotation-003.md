# Usage-Based Rotation — Rotating Keys Based on Actual Consumption

In the **Cryptoperiods and rotation** chapter of the **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS** module, **usage-based key rotation** (*usage-based / invocation-count-based key rotation*) is the strategy of **shifting new cryptographic operations to another key as the current key's usage approaches or reaches an approved threshold**. That threshold may be measured by **number of encryptions, signatures, key wraps, total data volume, allocated nonces, or a combination of these quantities**.

For example, a service uses **AES-GCM** to encrypt data with multiple concurrent workers. Simply scheduling "change DEK every month" is insufficient if traffic unexpectedly spikes and the key exceeds its budget before month-end. Conversely, a lightly used key may still need rotation due to **cryptoperiod**, custodian changes, access revocation, or suspected exposure. Therefore, **usage-based rotation complements time-based rotation rather than replacing it**.

This lesson does not aim to prescribe a single universal number across all algorithms. **Actual limits depend on algorithm/mode, nonce construction, message size, key scope, security strength, security analysis, provider, and organizational policy.** The focus is on **designing triggers, ledgers, orchestration, and key-switch workflows that never breach hard limits**, even under retries, DEK caching, multiple regions, failovers, and backups.

This lesson connects usage-based rotation to the full key lifecycle—from **generation, distribution, storage, usage, rotation, and revocation to destruction**—alongside symmetric/asymmetric cryptography, digital signatures, KMS/HSM, envelope encryption, IAM, key inventory, and auditing.

## 1. Learning Objectives

After completing this lesson, you will be able to:

1. Distinguish **usage-based rotation**, **time-based rotation**, **event-driven rotation**, and **compromise-driven rotation**.
2. Identify **what is actually being counted**: actual key material/version, operation, bytes/blocks, nonce allocations, signing attempts, and unwrap calls.
3. Explain **soft threshold, hard limit, headroom, warning, reservation, and cutover** within a rotation plan.
4. Understand the role of **AES-GCM nonce uniqueness** and why total invocations must be summed across all writers sharing a DEK.
5. Design a durable usage ledger with **atomic reservation, idempotency, fencing epochs, immutable key IDs, and anti-rollback**.
6. Implement the **prepare → activate → cutover → drain → deactivate → retain historical-use → destroy** flow.
7. Distinguish **DEK rotation**, **KEK rotation/rewrap**, **signing-key rotation**, and **HMAC secret rotation** in practice.
8. Spot errors when caching DEKs, when KMS quotas are mistaken for cryptographic budgets, or when regions count independently.
9. Read a **Java 17** example simulating usage-threshold key switching via **atomic CAS within a single JVM** and understand its production limitations.
10. Design negative tests, audits, DR, and runbooks for when limits are exceeded or usage cannot be determined.

## 2. Why Rotate by Usage Count?

### 2.1. Calendar Rotation Does Not Reflect Traffic

A key might be used:

- 100 times on a quiet day;
- 1,000,000 times during a peak spike;
- by multiple containers behind a load balancer;
- by two active-active regions simultaneously;
- by an application using a **DEK cache** so not every encrypt calls the KMS.

If a key policy merely states `rotateAt = 2026-12-31`, invocation counts can vary by orders of magnitude before that date. Usage-based rotation reacts to **actual consumption** instead of assuming a constant usage rate.

### 2.2. Two Categories of Drivers

| Driver | Description | Example |
| --- | --- | --- |
| **Cryptographic constraints** | Bounds stemming from security guarantees of the algorithm/mode or nonce/key usage reliability. | Never reuse a (key, nonce) pair in AES-GCM; cap total invocations/message length per profile. |
| **Risk and operational constraints** | Organization proactively limits blast radius or compromise impact. | Per-object DEKs, capping total data per key; bounding signer transactions per period. |

**Never label an arbitrary product quota as "the mathematical limit of AES-GCM" without basis.** Conversely, never exceed a cryptographic constraint simply because a dashboard treats it as a flexible warning level.

### 2.3. Scenarios That Should Trigger Rotation

```mermaid
flowchart TD
    A["ACTIVE Key: allowed to create new protection"] --> B["Measure count, bytes, nonces, time, and state"]
    B --> C{"Compromise / policy change?"}
    C -->|"Yes"| E["Emergency rotation + incident response"]
    C -->|"No"| D{"Near soft usage threshold or cryptoperiod?"}
    D -->|"Not yet"| B
    D -->|"Yes"| F["Prepare new key + grants + distribution"]
    F --> G["Verify readiness & publish key version"]
    G --> H["Cut over new Encrypt/Sign/Wrap to new key"]
    H --> I["Deny new protection under old key"]
    I --> J["Historical Decrypt/Verify/Unwrap per policy"]
    J --> K["Dependency + backup review"]
    K --> L["Archive/Destroy with approval"]
    B --> M{"Hard cryptographic limit reached?"}
    M -->|"Yes"| N["Fail closed on new protection; use new key if ready"]
```

**Order of precedence:** if a hard limit is mandatory, you cannot permit extra operations on the old key just because the new key is not ready yet. The system needs sufficient headroom to complete cutover before hitting the ceiling, plus pre-designed fail-closed and DR behaviors.

## 3. Distinguishing Usage-Based Rotation from Other Strategies

| Strategy | Trigger | Best Suited When | Watch-Outs |
| --- | --- | --- | --- |
| **Time-based** | Date/key age reached or protection cryptoperiod ends. | Usage rates vary little; periodic policy. | Does not control sudden usage spikes. |
| **Count-based** | Total new operations reach threshold. | Encryption, signing, or wrapping keys see heavy call volume. | Count across all writers; handle retries/races. |
| **Volume-based** | Total bytes/blocks or new data exceeds threshold. | Message sizes vary widely. | Units depend on algorithm, AAD, padding/chunking. |
| **Nonce-budget-based** | Nonce space/range or usage budget nears exhaustion. | AES-GCM and modes requiring nonce uniqueness. | A counter does not automatically make a safe nonce issuer. |
| **Risk/event-driven** | Compromise, IAM misconfiguration, algorithm deprecation, ownership change. | Incident/security events. | May require immediate rotation despite low usage. |
| **Hybrid** | Earliest trigger across time/count/volume/nonce/event. | Production systems with high security requirements. | Multiple signals feeding one consistent enforcement model. |

Example of a **hybrid policy**:

```text
Rotate when the FIRST condition occurs:
  - protectionUntil is reached;
  - newEncryptCalls reaches the policy threshold;
  - protectedBytes reaches the policy threshold;
  - available nonce range is near exhaustion;
  - key is suspected compromised;
  - mandatory algorithm/policy change occurs.
```

**Do not treat illustrative numbers in this lesson as "NIST standards" or "defaults for all KMSs."** Values must be chosen for the specific scheme and threat model with security review.

## 4. What Exactly Must Be Counted?

### 4.1. Invocation Count Is Not HTTP Request Count

One HTTP request can trigger many cryptographic operations. Conversely, one KMS request can generate a DEK that the application then uses in RAM to encrypt many records.

```text
Client request:
  Upload 1 file (10 GB)

Application:
  1 GenerateDataKey call to KMS
  N AEAD Encrypt operations across N chunks

KMS calls = 1
Payload encrypt invocations = N
Protected bytes ≈ 10 GB
```

If the hard budget belongs to the **DEK**, you must count actual encryption operations under that DEK—not just `GenerateDataKey`, HTTP calls, or database writes.

### 4.2. Quantities That May Need Tracking

| Metric | Example Use | Commonly Missed |
| --- | --- | --- |
| **newEncryptCalls** | AES-GCM DEK. | Cache hits, retries, background jobs, multiple workers. |
| **newWrapCalls** | KEK in KMS/HSM. | Rewrap batches, regional migrations, backup workflows. |
| **newSignCalls** | RSA-PSS, ECDSA, Ed25519 signer. | Batch signing, secondary token services, offline signers. |
| **newMacCalls** | HMAC secret. | Webhook delivery and retries across partners. |
| **newDerivedKeys** | HKDF-based key derivation per profile. | Domain separation, output scope, key hierarchy usage. |
| **protectedBytes/blocks** | File, stream, or large-record encryption. | Chunking, AAD length, block units, per-message limits. |
| **nonceReservations** | Counter-based/nonce AES-GCM. | Uncommitted reservations, crashes, VM snapshots, active-active. |
| **verification/decryptionAttempts** | Separate abuse/rate limiting. | Does not always share the new-protection budget. |
| **keyAge** | Cryptoperiod. | Creation, activation, and deactivation times differ. |
| **providerCalls** | KMS/HSM quotas and cost. | Does not capture all offline crypto usage. |

### 4.3. Count Per Key Material or Per Key ID?

Normally, the ledger must bind to the **actual immutable key ID/version**, not just the `current` alias. If a provider creates **replicas sharing the same key material** across two regions, algorithmic bounds tied to the **mathematical key material** may require summing usage across both, even though the two key objects have different names/ARNs.

A single piece of key material may have:

```text
materialIdentity = internal-key-lineage-42
actualKeyId-A    = KMS-A/key-v7
actualKeyId-B    = KMS-B/replica-v7
currentAlias-A   = billing/current
currentAlias-B   = billing/current
```

**An alias can change without changing key material; conversely, different key names can point to the same material.** Key inventory and usage ledgers must capture lineage/replica relationships whenever policy requires a global cryptographic budget.

### 4.4. Counts for Different Operations May Need Separation

A signing key may need a `Sign` budget, whereas `Verify` mainly uses the public key. A KEK may have expired for new `Wrap` operations yet still need to `Unwrap` historical DEKs. A DEK that exhausted its `Encrypt` budget may still be permitted to `Decrypt` stored data.

**Do not lump all API calls into one counter** and destroy the key when it hits the ceiling. Classify **new protection** vs. **historical use**, with separate controls for authentication errors and rate limits.

## 5. Cryptoperiod: How Does Usage-Based Rotation Interact with Time?

### 5.1. Protection Period vs. Historical-Use Period

The **protection cryptoperiod** is the window during which a key is allowed to **create new protection**: encrypt, wrap, sign, or generate MACs depending on purpose. After cutover, the old key may still be needed to:

- `Decrypt` historical ciphertexts;
- `Unwrap` previously wrapped DEKs;
- `Verify` historical signatures with the public key;
- restore dependent backups;
- support forensic investigation/retention under approval.

Hence **rotation does not mean destruction**.

```mermaid
flowchart LR
    P["PRE-ACTIVE"] --> A["ACTIVE — new protection"]
    A --> D["DRAINING — switch writers, bound in-flight"]
    D --> H["DEACTIVATED — historical processing"]
    H --> R["RETAINED/ARCHIVED per dependencies"]
    R --> X["DESTROYED after approval"]
    A -.->|"Compromise"| C["Incident: revoke/contain"]
    D -.->|"Compromise"| C
    H -.->|"Compromise"| C
```

These state names represent a **governance model**, not necessarily actual KMS API states. In particular, a provider's `DisableKey` operation may **block both Encrypt and Decrypt/Unwrap**. To block only new wraps while permitting historical unwraps, design appropriate **IAM grants, broker operation policies, and provider semantics**.

### 5.2. Usage Reaches Threshold Before Expiration Date

Suppose:

```text
Key v3:
  protectionEnd = end of month
  soft usage threshold hit on day 10
  hard usage threshold projected on day 12
```

The controller should create v4 and finish cutover **before day 12**, rather than waiting until month-end. **The time deadline has not arrived**, yet the hybrid policy acts on whichever condition arrives first.

### 5.3. Low-Usage Keys Still Require Time-Based Rotation

A rarely used HMAC secret may not reach its count threshold for years. Yet staff turnover, certificates, algorithms, incidents, or organizational policy may require scheduled rotation. **A count-based strategy does not justify keeping a key indefinitely.**

### 5.4. Exhausting Budget Does Not Mean Immediate Destruction Is Safe

If a DEK encrypted up to its threshold, **ending permission for new encryption** does not affect the requirement to decrypt properly created existing ciphertexts. Likewise, a KEK that hit its wrap budget may still be needed to unwrap backups. Maintain a dependency map and historical-use policy.

## 6. Choosing Soft Thresholds and Hard Limits

### 6.1. Three Threshold Tiers

An operable design includes:

1. **Early-warning threshold:** detects consumption pace approaching budget; opens a ticket/alert.
2. **Preparation threshold:** automatically creates the new key, grants permissions, tests, and distributes to readers.
3. **Hard enforcement limit:** rejects new protection if a reservation would exceed the allowed bound.

Illustrative example (**not standard AES-GCM numbers**):

```text
Hard limit = 1,000,000 new operations

Early warning:
  used >= 700,000

Start rotation:
  used >= 850,000

Critical warning:
  used >= 950,000

Hard reject:
  next reservation would make used > 1,000,000
```

**A system's hard limit must never be chosen just because "one million sounds round."** This is solely an example to teach triggers and off-by-one behavior; production must have cryptographic and operational justification.

### 6.2. Headroom Must Account for Usage Rate and Rollout Time

Let:

- \(L\): approved hard limit.
- \(U\): amount already **reserved/consumed**.
- \(\lambda\): worst-case expected rate of new operations.
- \(T\): time needed to prepare, distribute, confirm, and cut over the new key.
- \(M\): safety margin for bursts, lag, retries, and failures.

An approximate operational condition is:

\[
L-U > \lambda T + M
\]

This is a **capacity planning model**, not a cryptographic security proof. The rate \(\lambda\) can surge suddenly; soft triggers must fire early enough to absorb provisioning latency and lagging regions.

Example:

```text
Remaining budget            = 200,000 calls
Peak observed               = 2,000 calls/minute
Safe rollout estimate       = 60 minutes
Planned burst/safety margin = 50,000 calls

Required headroom = 2,000 * 60 + 50,000 = 170,000 calls

200,000 > 170,000
=> Headroom exists under these assumptions, but keep monitoring.
```

When projections show insufficient headroom, the system may need to **switch immediately to a pre-prepared key**, shed traffic, create new per-object DEKs, or **halt new protection** per policy—rather than arbitrarily raising the hard limit.

### 6.3. Percentages vs. Absolute Counts

Percentages read nicely on dashboards, but **hard enforcement must rely on exact integer values** with matching units and actual key IDs. Computing soft thresholds by percentage must avoid rounding that triggers too late, especially when the hard limit is small. Keep thresholds under the same policy version and audit any changes.

## 7. AES-GCM: Invocation Rotation Must Pair with Nonce Uniqueness

In standard AES-GCM, **reusing the same (key, nonce) pair** to encrypt different messages can severely break confidentiality and authentication. A DEK used over a long period, across regions, or across multiple workers needs an explicit nonce strategy.

### 7.1. Counting Alone Does Not Guarantee Nonce Uniqueness

```text
DEK-X:
  Encrypt #1: nonce = N
  Encrypt #2: nonce = N     <-- dangerous

Usage count = 2
Usage limit is still far away

Yet nonce uniqueness has already failed.
```

A controller seeing `usedCalls < hardLimit` cannot assume the system is safe if the nonce allocator is broken.

### 7.2. Random 96-Bit Nonces and Collision Probability

If nonces are **random, independent, uniformly distributed** 96-bit values with \(q\) invocations under the same key, collision probability is approximately:

\[
P_{\text{collision}} \approx \frac{q(q-1)}{2^{97}}
\]

This is only a birthday approximation for **ideal nonce collision**, not covering every authentication limit of GCM. It **does not** replace applicable standards, data/AAD/tag analysis, and entropy engineering. The total \(q\) must be summed **across all encryptors sharing the same material**, not per individual node.

### 7.3. Counter Nonces: Partitioning and Reuse Prevention

Some designs use counters or per-writer namespaces. In that case:

- **Counter/range allocation** must be unique per actual key material.
- State must **survive crashes**, never resetting upon snapshot restore.
- Two active-active regions must have disjoint nonce domains.
- On leader change, **fence** the old writer before the new writer uses potentially overlapping state.
- If which nonces were issued is unknown, **never reissue the suspect range**.
- A new key starts a new nonce domain tied to its protocol and new key identity.

**Rotating only the KEK that wraps a DEK does not change the payload's (DEK, nonce) pairs.** If the DEK's budget/nonce domain is exhausted, you must rotate the **DEK** for new encryption.

### 7.4. Limits Go Beyond Call Counts

GCM also carries constraints on **per-message length, total processed length, and forgery probability** depending on IV construction, tag length, and profile. A system should track **message count, bytes/blocks, and nonce state**, rather than relying solely on invocation count.

Do not publish a generic "max encrypt calls for AES-GCM" without fixing **IV strategy, tag size, message lengths, and security requirements**. Thresholds must be set **conservatively**, potentially well below the applicable mathematical bound.

## 8. Usage-Based Rotation for DEKs and KEKs

### 8.1. DEK: Rotating the Payload-Protecting Key

For a **DEK — Data Encryption Key**:

- `Encrypt` on payloads consumes that **DEK's** invocation/byte/nonce budget.
- `Decrypt` on old ciphertexts uses the same DEK, typically under a **separate historical-access policy**.
- If a DEK is used once **per object**, its new-protection lifecycle is very narrow and rotation is simpler.
- If a DEK is cached/reused many times, track usage **where cryptography executes**, not just KMS request counts.

Example:

```text
invoice-1 -> DEK-1 -> one payload
invoice-2 -> DEK-2 -> one payload

Or

batch-2026-11 -> DEK-BATCH
  -> multiple payloads/chunks
  -> requires invocation + bytes + nonce usage tracking
```

### 8.2. KEK: Rotating the Key-Wrapping Key

For a **KEK — Key Encryption Key**:

- `Wrap` or `Encrypt` of key material under the KEK consumes the **KEK's usage policy**, per the wrapping scheme.
- Some schemes are **AES Key Wrap (RFC 3394), AES-KWP (RFC 5649)**; limits and nonce semantics differ from AES-GCM.
- If using AES-GCM to protect DEKs, enforce **nonce uniqueness under the KEK**, distinct from each DEK's data nonces.
- A KEK past its protection period may stop wrapping **new DEKs** while still needing historical `Unwrap`.
- In cloud KMSs, **request quotas** are not necessarily **lifetime cryptographic key-usage limits**.

### 8.3. Rewrap Does Not Reset DEK Usage

```mermaid
flowchart LR
    A["Payload ciphertext under DEK-v1"] --> B["wrappedDEK = Wrap KEK-v3"]
    B --> C["Rewrap -> KEK-v4"]
    C --> D["DEK-v1 remains the same material"]
    D --> E["DEK-v1 usage history is preserved"]
    A --> F["Need to change DEK"]
    F --> G["Create DEK-v2 + re-encrypt payload"]
```

**Rewrap** re-protects the **same DEK** under another KEK, usually without re-encrypting the payload. **Re-encrypt** replaces the DEK and corresponding data ciphertext/tag/nonce. If DEK-v1 already hit a hard bound or was exposed, merely rewrapping under a new KEK does not make DEK-v1 fit for new encryption again.

### 8.4. Keeping Old KEKs for Backups

When new wraps move to KEK-v4, wrapped DEKs in backups may still sit under KEK-v3. Destroy KEK-v3 only after **inventorying and resolving all dependencies**, including cold storage, snapshots, multi-region copies, and legal holds. Never infer "no more new wraps" means "no more unwraps needed."

## 9. Usage-Based Rotation for Signing Keys

A private signing key can sign JWTs, documents, release artifacts, or financial transactions.

### 9.1. Operation Counts and Business Sensitivity

**There is no universal signature-count threshold for RSA-PSS, ECDSA, and Ed25519.** Design must weigh:

- Scheme/parameter/profile and provider security requirements.
- Total `Sign` operations and data/message scope.
- Abnormal traffic spikes or signer abuse.
- Cryptoperiod, key size/security strength, provenance, and private-key protection.
- Business authorization, approvals, anti-replay, and tenant/issuer scope.

A usage threshold can be set to **bound blast radius and trigger timely rotation preparation**, even when it is not a fixed mathematical limit of the signature algorithm.

### 9.2. ECDSA Nonces Are Not Solved by a Generic Quota

ECDSA uses a per-signature nonce per the scheme. **Reuse or insecure nonce generation can expose the private key.** Setting a low `maxSignCalls` **does not ensure** proper nonces. Use vetted implementations and evaluated providers.

Ed25519 derives its nonce differently internally than ECDSA, yet still requires private-key secrecy, message authorization, domain/protocol separation, and policy-driven rotation. **Do not copy AES-GCM nonce logic verbatim to signature algorithms.**

### 9.3. Publish-Before-Use and Verification Overlap

When a signer reaches its soft threshold:

1. Generate a new key pair in an approved KMS/HSM or provider.
2. Publish the new version's **public key/certificate** to verifiers (JWKS/trust registry).
3. Confirm caches/regions received the updated trust metadata.
4. Switch **new Sign** to the new private key.
5. Prohibit new Sign under the old key after cutoff.
6. Retain the old version's **public verification key** for the required verification window per JWT TTL, certificate/trust policy, or archival needs.

**Do not retain the old private signing key solely to verify old signatures.** If a key is compromised, update trust/revocation and assess forgeries rather than just halting `Sign` API calls on one service.

### 9.4. Sign Limits Still Require Authorization

A gateway configured for 10,000 signatures/day can still sign 10,000 malicious requests if business authorization is broken. Before signing, verify the **caller, object, purpose, issuer, transaction amount, approval, and anti-replay**. Count-based rotation is **an additional control**, not a replacement for authorization.

## 10. Usage-Based Rotation for HMAC and Shared Secrets

With HMAC, any party knowing the secret can generate valid MACs. Usage-based rotation therefore typically combines:

- **MAC generation count** per key version.
- **Secret lifetime** and partner rotation cadence.
- **`VerifyMac` rate/attempt limits** to mitigate online forgery when tags are truncated.
- Separating secrets per partner, direction, tenant, or API purpose.
- Replay defense via timestamps, nonces/request IDs, and MAC-authenticated request fields.
- Monitoring for `MAC_CREATE`/`MAC_VERIFY` anomalies.
- A bounded **dual-verify** window while both sides transition to the new secret.

Example:

```text
Webhook partner-A:
  HMAC key v3: new MAC generation allowed until cutoff
  HMAC key v4: new MAC generation after cutoff

Receiver:
  verify v4
  verify v3 temporarily per overlap policy only
  enforce anti-replay regardless of MAC version used
```

**Every party holding an old HMAC secret can forge MACs** as long as receivers trust it. Upon compromise, re-evaluate the overlap immediately. A service quota on one side cannot stop an attacker holding a copy of the secret from generating MACs offline.

## 11. Usage Ledger: The Source of Truth for Count-Based Rotation

To rotate on time, you must know **how much has been used**. If the ledger is wrong, rotation happens too late or too early, or even resets after failover.

### 11.1. Recommended Fields

**Logical** schema example, not a standard KMS structure:

```json
{
  "materialIdentity": "key-material-lineage-42",
  "actualKeyId": "billing/dek-v7",
  "algorithmProfile": "AES-256-GCM-v1",
  "purpose": "encrypt-invoices",
  "keyState": "ACTIVE",
  "policyVersion": 17,
  "activationTime": "2026-11-01T00:00:00Z",
  "protectionUntil": "2026-12-31T00:00:00Z",
  "softNewEncryptCalls": 850000,
  "hardNewEncryptCalls": 1000000,
  "newEncryptReservations": 790000,
  "maxProtectedBytes": 10737418240,
  "reservedProtectedBytes": 8140000000,
  "nonceIssuerRef": "unique-nonce-service-v2",
  "currentEpoch": 9,
  "rotationState": "MONITORING",
  "replacementKeyId": null,
  "lastCommittedRevision": 3378
}
```

**The numbers 850,000, 1,000,000, and byte counts above are academic examples**, not recommended safe thresholds for AES-GCM. Real thresholds must be determined by scheme analysis and policy.

### 11.2. Distinguish Reservations from Confirmed Completions

If a crypto operation **reserves nonce/call budget** and times out, the system cannot always tell whether the cipher actually ran.

| Situation | Conservative Accounting |
| --- | --- |
| Rejected prior to reservation | Consumes no budget. |
| Reservation succeeded, uncertain if cipher ran | Keep reservation; never auto-refund without proof. |
| Cipher encrypted, object write failed | Nonce may already be consumed; never reissue. |
| Client retries with same idempotency key | Return committed result or trusted workflow state. |
| Decrypt fails tag check | Does not consume `newEncryptCalls`, but counts toward abuse/verification metrics. |
| Rewrap KEK | Counts toward new KEK usage; does not reset DEK usage. |
| Data rollback | Never roll back historical usage ledger/nonces. |

**Reservation counts may exceed stored ciphertexts**, which can be the exact right outcome of conservative accounting.

### 11.3. Atomicity

Suppose one unit remains:

```text
Worker A reads remaining=1
Worker B reads remaining=1

If check -> encrypt -> update counter separately:
  both A and B think they are allowed.
  hard limit can be exceeded.
```

Require **atomic reservation** via CAS/transaction in the **same enforcement domain** across all writers. If multiple JVMs/regions share a key, a per-process `AtomicLong` is insufficient.

### 11.4. Idempotency and Fencing

A distributed system should have:

- **Idempotency key** bound to operation, caller, object, key ID, and request version.
- **Fencing epoch** or lease token so an old leader cannot issue quota after failover.
- **Transactional/linearizable reservation** or non-overlapping leased sub-budgets.
- **Durable state** so restarts do not reset counters to 0.
- **Policy revision** so stale requests cannot apply superseded limits.
- **Reconciliation** comparing the ledger against provider logs and actual writes.

**Never attempt to reclaim a nonce range** after a timeout unless you can prove with certainty it could not have been used.

## 12. What States Must the Rotation Controller Manage?

A rotation controller should not just say "if count is big, make a new key." It needs explicit states and transition conditions.

```mermaid
stateDiagram-v2
    [*] --> MONITORING
    MONITORING --> PREPARING: soft threshold / projected exhaustion
    PREPARING --> READY: key created + permissions + tests PASS
    READY --> CUTTING_OVER: approved activation
    CUTTING_OVER --> DRAINING: new writes use replacement
    DRAINING --> HISTORICAL: old new-protection denied + in-flight handled
    HISTORICAL --> RETAINED: dependencies remain
    RETAINED --> DESTROYED: approved + retention resolved
    PREPARING --> BLOCKED: replacement preparation fails
    READY --> BLOCKED: unsafe policy / missing trust
    MONITORING --> BLOCKED: hard limit reached with no replacement
    BLOCKED --> PREPARING: recovery/approved plan
    DESTROYED --> [*]
```

### 12.1. MONITORING

The controller gathers **actual key usage** from trusted sources, computes forecasts, and raises alerts. Does not necessarily create a new key yet.

### 12.2. PREPARING

Generates **new key material** via CSPRNG/KMS/HSM per scheme; configures key owner, purpose, algorithm, key policy, grants, audit, and inventory. For signing keys, publishes the public key to verifiers before signing begins.

**Do not route traffic to a new key just because the key-creation API returned success.** Run preflight: access policy, nonce strategy, data format/metadata, encryption context, and restore/verify tests.

### 12.3. READY

The replacement key is ready, though writers may still be using the old key. The controller should compare **remaining usage headroom** against rollout time; if at risk of hitting the hard cap, prioritize cutover or fail closed.

### 12.4. CUTTING_OVER

An **authoritative active key pointer/version** is updated. Writers pick up the new version and begin new protection under the new key. **An alias is not proof every client switched**: verify actual key IDs in logs/envelopes and zero new operations on the old key.

### 12.5. DRAINING

Requests that validly reserved before cutoff may still be executing. Define:

- Until when are pre-cutoff reservations valid?
- Must **key state / policy epoch** be rechecked at the crypto point?
- May old writers continue after the active pointer shifts?
- Must workers be fenced / revoke tokens issued to halt risky in-flight ops?
- Once the hard bound is hit, **no further reservations may be granted**; grace periods must never bypass cryptographic constraints.

**Cutover and hard stop are not identical.** Routing new traffic to the new key can finish first, followed by draining already-authorized reservations. Yet upon compromise, emergency procedures may abort even reserved operations.

### 12.6. HISTORICAL / RETAINED

New protection under the old key is forbidden, while `Decrypt`, `Verify`, or `Unwrap` policies remain for historical data/signatures. Inventory links ciphertexts, backups, consumers, regions, retention, and legal holds.

### 12.7. DESTROYED

Executed only after verifying zero dependencies, obtaining approvals, and capturing evidence. **Deleting a key alias or file reference does not destroy raw key material in KMS/HSM/backups.**

## 13. Standard Flow: From Warning to Hard Stop

```mermaid
sequenceDiagram
    participant W as Writer fleet
    participant Gate as Crypto usage gate
    participant L as Durable usage ledger
    participant C as Rotation controller
    participant K as KMS/HSM
    participant R as Trusted key registry
    W->>Gate: Request new Encrypt(key alias)
    Gate->>R: Resolve actual ACTIVE key ID + policy
    Gate->>L: Atomic reserve(keyId, count, bytes, nonce)
    L-->>Gate: Reservation + remaining budget
    Gate->>K: Crypto operation / get data key as designed
    K-->>Gate: Result per permissions
    Gate-->>W: Ciphertext + actual key ID metadata
    L-->>C: Soft threshold reached
    C->>K: Create replacement key vNext
    K-->>C: New key ID + capability
    C->>R: Prepare/verify grants, algorithms, readers
    R-->>C: READY
    C->>R: Atomic active pointer switch + epoch increment
    R-->>Gate: New key ID for new operations
    C->>Gate: Fence new reservations under old key
    C->>R: Mark old historical-only after drain
```

**This diagram is a conceptual architecture**, not claiming every KMS API supports count reservations or nonce allocators. If a DEK lives in plaintext in application memory, encryption may happen **outside the KMS**; place the usage gate where writers cannot bypass it.

### 13.1. Recommended Control Order

1. Authenticate principal and business authorization.
2. Select actual key ID from the **trusted key registry**.
3. Verify key purpose, state, policy version, cryptoperiod, and region scope.
4. Atomically reserve budget/nonce.
5. Execute the crypto operation using the reserved key ID.
6. Record result/audit and publish ciphertext with key metadata.
7. Monitor hard/soft thresholds and trigger rotation.
8. Post-cutover, verify **zero new reservations** on the old key.
9. Maintain historical-use keys and restore tests.
10. Destroy old key when conditions are met.

A single bypass API renders the entire flow moot: if a service can call `KMS.Sign` directly without passing through the gate, count limits are mere convention. Enforce **least-privilege IAM, private service boundaries, and provider policies**.

## 14. Java 17: Simulating Automatic Rotation by Invocation Count

This code illustrates a **single-JVM coordination point**, focusing on race conditions and off-by-one correctness. It **performs no encryption or signing**; instead it simulates **reserving a new protection operation** bound to an **actual key ID**. Real cryptographic operations require a KMS/HSM/crypto provider, nonce issuance, and additional authorization.

### 14.1. Demo Design

- `KeyUsage` is the immutable state of one key version.
- `Snapshot` holds the **active key**, the map of key versions, and an **epoch**.
- `AtomicReference<Snapshot>` updates both **counter and active key pointer** via compare-and-set (CAS).
- `reserveNewProtection` always reads the current snapshot to issue a reservation for the active key without exceeding the hard limit.
- `cutover` marks the old key as **closed to new reservations**, inserts the new key, and flips the active pointer in **one CAS**.
- A pre-cutover reservation carries `epoch` and `keyId` so the backend can check/fence per real policy.
- **Soft threshold** emits a preparation signal, though the demo does not automatically generate key material or publish JWKS.

**Critical limitation:** `AtomicReference` guarantees atomicity **only within a single JVM**. Across multiple instances, restarts, or failovers, counters and switches must reside in **durable/shared authoritative storage or a proven partitioned budget mechanism**.

```java
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;
import java.util.concurrent.atomic.AtomicReference;

public final class UsageBasedRotationDemo {

    record KeyUsage(
            String actualKeyId,
            long usedReservations,
            long softThreshold,
            long hardLimit,
            boolean allowNewProtection) {

        KeyUsage {
            Objects.requireNonNull(actualKeyId);
            if (actualKeyId.isBlank()
                    || usedReservations < 0
                    || softThreshold < 0
                    || hardLimit <= 0
                    || softThreshold >= hardLimit
                    || usedReservations > hardLimit) {
                throw new IllegalArgumentException("Invalid key usage");
            }
        }
    }

    record Snapshot(
            Map<String, KeyUsage> keys,
            String activeKeyId,
            long epoch) {

        Snapshot {
            keys = Map.copyOf(keys);
            if (!keys.containsKey(activeKeyId) || epoch < 0) {
                throw new IllegalArgumentException("Invalid snapshot");
            }
        }
    }

    record Reservation(
            String actualKeyId,
            long ordinal,
            long epoch,
            boolean warningTriggered) {}

    static final class RotationGate {
        private final AtomicReference<Snapshot> ref;

        RotationGate(KeyUsage initial) {
            if (!initial.allowNewProtection()) {
                throw new IllegalArgumentException("Initial key disabled");
            }
            ref = new AtomicReference<>(new Snapshot(
                    Map.of(initial.actualKeyId(), initial),
                    initial.actualKeyId(), 1));
        }

        Reservation reserveNewProtection() {
            for (;;) {
                Snapshot old = ref.get();
                KeyUsage current = old.keys().get(old.activeKeyId());

                if (!current.allowNewProtection()
                        || current.usedReservations() >= current.hardLimit()) {
                    throw new SecurityException("No budget for new protection");
                }

                KeyUsage updated = new KeyUsage(
                        current.actualKeyId(),
                        current.usedReservations() + 1,
                        current.softThreshold(),
                        current.hardLimit(),
                        true);

                Map<String, KeyUsage> keys = new HashMap<>(old.keys());
                keys.put(current.actualKeyId(), updated);

                Snapshot next = new Snapshot(
                        keys, old.activeKeyId(), old.epoch());

                if (ref.compareAndSet(old, next)) {
                    return new Reservation(
                            updated.actualKeyId(),
                            updated.usedReservations(),
                            next.epoch(),
                            updated.usedReservations()
                                    >= updated.softThreshold());
                }
            }
        }

        void cutover(KeyUsage replacement) {
            if (!replacement.allowNewProtection()
                    || replacement.usedReservations() != 0) {
                throw new IllegalArgumentException("Replacement not fresh");
            }

            for (;;) {
                Snapshot old = ref.get();
                if (old.keys().containsKey(replacement.actualKeyId())) {
                    throw new IllegalArgumentException("Key ID already exists");
                }

                KeyUsage previous = old.keys().get(old.activeKeyId());
                KeyUsage disabled = new KeyUsage(
                        previous.actualKeyId(),
                        previous.usedReservations(),
                        previous.softThreshold(),
                        previous.hardLimit(),
                        false);

                Map<String, KeyUsage> keys = new HashMap<>(old.keys());
                keys.put(previous.actualKeyId(), disabled);
                keys.put(replacement.actualKeyId(), replacement);

                Snapshot next = new Snapshot(
                        keys, replacement.actualKeyId(), old.epoch() + 1);

                if (ref.compareAndSet(old, next)) {
                    return;
                }
            }
        }

        Snapshot snapshot() {
            return ref.get();
        }
    }

    public static void main(String[] args) {
        // Demo quota only, NOT a standard AES-GCM limit.
        KeyUsage v1 = new KeyUsage(
                "billing/dek-v1", 0, 2, 3, true);

        RotationGate gate = new RotationGate(v1);
        Reservation first = gate.reserveNewProtection();
        Reservation second = gate.reserveNewProtection();

        System.out.println("First key: " + first.actualKeyId());
        System.out.println("Soft warning: " + second.warningTriggered());

        Reservation third = gate.reserveNewProtection();
        System.out.println("Third ordinal: " + third.ordinal());

        try {
            gate.reserveNewProtection();
            throw new AssertionError("Hard limit was bypassed");
        } catch (SecurityException expected) {
            System.out.println("Hard limit enforced: true");
        }

        // Outside demo: key v2 already created, grants/nonce/reader PASS.
        KeyUsage v2 = new KeyUsage(
                "billing/dek-v2", 0, 2, 3, true);
        gate.cutover(v2);

        Reservation next = gate.reserveNewProtection();
        System.out.println("New key: " + next.actualKeyId());
        System.out.println("New key ordinal: " + next.ordinal());

        KeyUsage old = gate.snapshot().keys().get("billing/dek-v1");
        System.out.println("Old key still accepts new: "
                + old.allowNewProtection());
        System.out.println("Epoch after cutover: "
                + gate.snapshot().epoch());
    }
}
```

Expected output:

```text
First key: billing/dek-v1
Soft warning: true
Third ordinal: 3
Hard limit enforced: true
New key: billing/dek-v2
New key ordinal: 1
Old key still accepts new: false
Epoch after cutover: 2
```

### 14.2. What the Demo Illustrates Accurately

1. **Off-by-one:** the third reservation is permitted when the hard limit is 3; the fourth is blocked.
2. **Soft warning is non-blocking:** at ordinal 2 the controller can prepare the new key while v1 continues serving up to the hard cap if policy allows.
3. **Atomic pointer switch:** `cutover` switches the active key and forbids new reservations under the old key in the same JVM CAS.
4. **Counters keyed to actual key version:** `billing/dek-v1` retains `usedReservations = 3` after v2 becomes active.
5. **Old key is not auto-destroyed:** its entry remains in the map for governance/historical reads outside the demo.
6. **Epoch versions the snapshot**, supporting fencing; the demo does not enforce fencing at a crypto provider.
7. **No reservation refunds:** if a downstream operation fails, the code does not refund the issued slot, preventing unsafe reuse in the simplified model.

### 14.3. What Must Be Added Before Production

| Missing in Demo | Real Requirement |
| --- | --- |
| **Durability** | Persist ledger, active pointer, and epochs across crashes/restores. |
| **Multi-instance atomicity** | CAS/transactions or sub-budget leases ensuring system-wide correctness. |
| **Nonce issuance** | Guarantee unique (DEK, nonce) pairs; counts do not replace a nonce allocator. |
| **Business authorization** | Principal, tenant, object, and purpose must be checked at the crypto boundary. |
| **KMS/HSM** | Crypto operations and key lifecycle run in proper providers; never leak raw KEKs into apps. |
| **Key readiness** | v2 must be generated by proper RNG/KMS with grants, algorithm, metadata, readers, and backup readiness. |
| **In-flight fencing** | Old reservations carrying an epoch must be checked at execution/commit or handled per defined policy. |
| **Policy revisions** | Hard limits, states, owners, and cryptoperiods must come from an audited authoritative policy. |
| **Idempotency** | Retries after timeouts never trigger duplicate crypto ops or reissue nonces. |
| **Per-key bytes budget** | Demo counts only invocations; production may require bytes/blocks and per-message bounds. |
| **Soft-trigger idempotency** | Repeated warnings must not spawn unbounded replacement keys/jobs. |
| **Historical access** | Old decrypt/verify/unwrap need separate policy, never stopped just because encrypt count expired. |
| **Audit & recovery** | Key events, rollout progress, reconciliation, restore drills, and incident handling. |

**Never take this class into production expecting it to enforce a global cryptographic usage bound.** It only illustrates CAS and cutover logic, not a secure crypto primitive or distributed system.

## 15. Concurrency: Races, In-Flight Operations, and Traffic Cutover

### 15.1. Race Between Reservation and Cutover

Suppose worker A reserves on key v1; immediately afterward the controller flips the active pointer to v2. Worker A still holds a v1 reservation.

Two policy options exist:

- **Graceful drain:** v1 reservations validly granted before cutoff may finish within a short window, provided they stay inside the hard cryptographic budget and no compromise exists.
- **Strict fencing:** the execution point checks epoch/key state and rejects v1 if the controller has revoked it, even if already reserved.

**Choose and document one model**, rather than letting individual workers decide. Under compromise or potential nonce reuse, **strict deny** or appropriate incident action is usually required instead of graceful drain.

### 15.2. Race When Provisioning a New Key

Controllers A and B both observe the soft threshold and both create v2/v3. Without leadership/CAS/idempotency:

- Two replacement keys may exist with different grants.
- Region A switches to v2 while region B switches to v3.
- Ciphertext/metadata becomes hard to govern.
- The old key may still receive new writes on some workers.

Use **rotation job IDs, leader leases, conditional registry updates, and a state machine**, plus reconciliation for keys created but never activated.

### 15.3. Limits at the Hard Cap

Once the hard budget is exhausted:

- Issue no further reservations for the old key.
- New writes proceed only if the replacement key is **ready and approved**.
- If the replacement is not ready, **fail closed** or shed/queue workloads per risk policy.
- Never raise the limit just to avoid application errors.
- Readers can continue historical decryption under the old key if still valid and authorized.
- Emit a `HARD_LIMIT_REACHED` audit event detailing impact scope.

## 16. Multi-Region and Active-Active: Total Count Belongs to the Entire Key Material

### 16.1. Why Per-Region Local Counters Are Insufficient

```text
Global hard budget for material-X = 1,000,000 operations

Region A local counter = 700,000
Region B local counter = 700,000

A sees < 1,000,000
B sees < 1,000,000

Actual total = 1,400,000 -> exceeds global budget
```

This is a **locally correct, globally broken** failure mode. For replicated key material, global cryptographic usage must be defined by material identity, scheme, and writer scope.

### 16.2. Enforcement Models

| Model | Advantage | Trade-off / Condition |
| --- | --- | --- |
| **Strongly consistent global ledger** | Single place to reserve/rotate against global budget. | Latency, availability, network partitions. |
| **Pre-allocated sub-budgets** | Each region uses its own quota slice from the global budget. | Leases/ranges must never be reissued or overlap; track per epoch. |
| **Per-region DEK material** | Independent budget and nonce domains. | Requires key-scope metadata and controlled cross-region migration/decryption. |
| **Per-object DEK** | Minimal reuse, small blast radius. | More DEKs, wrapped objects, and KMS calls. |
| **Central crypto broker** | Enforces usage & nonces at one choke point. | Can become a bottleneck and failure domain. |

**Sub-budgets are not a mechanism to exceed the total.** If the global cap is 1,000,000, the sum of all issued/potentially valid sub-budgets **must not exceed** the hard cap. A sub-budget expiring after a partition must never have its potentially consumed portion reissued without reconciliation.

### 16.3. Split-Brain and Stale Policies

If both A and B believe they are leader, they may:

- Issue overlapping nonce ranges;
- Issue unpartitioned usage budget slices;
- Activate two key versions simultaneously;
- Keep using an old key after revocation reached only one region.

Require **leader fencing epochs**, immutable key versions, authoritative state, and stale-policy handling. When reservation/nonce correctness cannot be verified, **creating a new key for new protection is usually safer than reusing uncertain state**, where architecture permits.

### 16.4. KMS Quotas vs. Global Cached-DEK Usage

KMS may see only `GenerateDataKey` or `Decrypt`, not repeated local AES-GCM `Cipher.doFinal` calls using a cached DEK. Therefore:

- **KMS API quota** is not a global AES-GCM invocation counter.
- **KMS logs** do not replace the crypto service's ledger.
- If DEKs are cached across multiple regions, usage/nonce enforcement can be very hard; consider **per-object DEKs** or separate keys per writer.

## 17. Adapting Rotation by Key Type

| Key Type | Appropriate Count Trigger | Cutover Pattern | Historical Needs |
| --- | --- | --- | --- |
| **AES-GCM DEK** | Encrypt calls/bytes/nonce budget. | New encrypts use new DEK, matching AAD/key ID. | Decrypt old ciphertexts with exact DEK. |
| **AES/KEK wrap** | Wrap calls/bytes and scheme-specific limits. | New wraps use new KEK; optionally rewrap old DEKs. | Unwrap old wrapped DEKs/backups. |
| **RSA-PSS signer** | `Sign` count per risk profile, cryptoperiod, and workload. | Publish public key first; Sign with new private key. | Verify old signatures per trust. |
| **ECDSA signer** | Sign count, nonce safety, and policy. | New key pair, update verifiers/trust. | Historical public key; incident if nonce reused. |
| **Ed25519 signer** | Sign count/operational policy and protection period. | New key pair/`kid`, JWKS rollout. | Historical signature verification. |
| **HMAC secret** | MAC-create count/age/partner scope and verify abuse. | Coordinate sender/receiver; bounded overlap. | Verify messages within approved window. |
| **KEM/ECDH key** | Encapsulation/decapsulation/session budget per protocol and risk. | New key exchange/key version, peer coordination. | Recover historical ciphertexts/sessions if needed. |
| **Root/CA key** | Ceremony/protection profile, not just a simple counter. | HSM/key ceremony, certificate chain/trust migration. | Historical certificates/signatures/backups/trust. |

For **RSA, ECDSA, Ed25519, ML-DSA, and X25519/ML-KEM**, do not apply a single generic "max calls" number. Algorithms, nonce/randomness structures, and security analyses differ. Some limits are **policy-driven operational risk controls**, not necessary consequences of a single universal theorem.

## 18. Data and Metadata That Must Accompany Rotation

### 18.1. When Rotating a DEK

An envelope record may need:

```json
{
  "tenantId": "tenant-17",
  "objectId": "invoice-00042",
  "dataKeyId": "billing/dek-v8",
  "dataAlgorithm": "AES-256-GCM",
  "dataNonce": "<base64url>",
  "dataCiphertextAndTag": "<base64url>",
  "wrappedDek": "<base64url>",
  "actualKekRef": "kms/billing/kek-v4",
  "contentVersion": 6,
  "policyVersion": 17
}
```

**Never store raw DEKs/KEKs in JSON.** Metadata `dataKeyId` must reflect the actual DEK used to encrypt the payload; `actualKekRef` reflects the KEK protecting the wrapped DEK. Context-sensitive fields must be **bound via AAD/MAC/signature/trusted mapping** as appropriate.

### 18.2. Data AAD and Wrap AAD

A rewrap-friendly design might use:

```text
dataAAD = canonicalEncode(
  "invoice-data:v1",
  tenantId, objectId, contentVersion, dataKeyId
)

wrapAAD = canonicalEncode(
  "invoice-dek-wrap:v1",
  tenantId, objectId, dataKeyId, actualKekRef, wrapRevision
)
```

If only the KEK changes, **do not alter `dataAAD` when payload and DEK stay unchanged**; rewrap produces a new wrapped DEK and new wrap metadata. If the **DEK changes**, you may have to re-encrypt the payload and update data key ID, nonce, tag, and content/crypto version per protocol.

**An AEAD tag does not prevent rollback**: an attacker can replay an older valid envelope. The registry must maintain **minimum/current version, key state, and trust policy** in a trusted source.

### 18.3. Key Version Must Reside with the Data for Historical Reads

If a record stores only `alias/current`, rotation moves the alias to v8 while historical ciphertexts need v7. Readers may fail or attempt the wrong key out of policy. Use actual key version IDs and integrity-protected metadata to look up the exact key.

## 19. Practical Runbook: Usage-Based Rotation in an Invoicing System

Suppose a Java service encrypts invoices using batch AES-GCM DEKs and a KMS KEK. Policy sets Security-approved **soft thresholds** and **hard budgets** based on scheme/nonce/volume.

### 19.1. Before Reaching the Soft Threshold

The **Key Owner** approves:

- Algorithm/profile, key scope, cryptoperiod, and usage budget.
- Alert thresholds, worst-case rollout duration, and hard stop.
- Authoritative storage for the usage ledger/nonce state.
- Retention of old DEKs for decryption, backup policy, and retention.
- Separation of duties among KMS admin, data owner, and app operator.

**Platform/SRE** executes:

- Expose metrics keyed by actual key ID/version.
- Chaos test retries, races, restarts, KMS outages, and active-active.
- Verify a new key version can be created prior to hitting the threshold.
- Verify all writers pass through the usage gate or hold approved independent partition budgets.

### 19.2. Upon Reaching the Soft Threshold

1. Usage ledger emits `ROTATION_PREPARATION_TRIGGERED` **idempotently** for the actual key ID.
2. Controller creates the new key version and registers it in inventory.
3. KMS/HSM provisions required key grants and policies, separating create/activate/use permissions.
4. Writers/readers run sample encrypt/decrypt verification with the new key.
5. For signers/HMAC, coordinate public trust or receiver configuration before cutover.
6. Announce the rollout window while monitoring remaining headroom.

### 19.3. Safe Cutover

1. Atomically update the active write-key pointer + policy/epoch.
2. Start new Encrypt/Sign/Wrap under vNext.
3. Block new reservations under vOld at every enforcement point.
4. Handle in-flight requests per drain/fencing policy without exceeding the hard budget.
5. Verify the rate of new operations using vOld drops to 0.
6. Reconcile ciphertext/key metadata and record counts.
7. If vNext fails, **do not auto-fall back to a vOld that exhausted its hard budget**; roll back only within valid limits and under approval/incident policy.

### 19.4. Post-Cutover

- Retain old key for historical decrypt/unwrap/verify as intended.
- Monitor wrong-key/tag failures caused by stale caches.
- Check data/backup dependencies before scheduling destruction.
- Audit operator, key IDs, usage at cutoff, policy revisions, and outcomes.
- Run a restore drill after KMS key states and grants have changed.

### 19.5. What If the Soft Threshold Triggered Too Late?

If peak load indicates the hard cap will hit before the new key is ready:

- Prioritize activating a **pre-prepared replacement**.
- Route writers to a valid new DEK or temporarily pause new-protection workloads.
- Throttle admission control, batching/schedules, or fail closed.
- Never reset counts, bypass the nonce issuer, or repoint an alias at the same material and call it rotated.
- File an incident/problem report to tune thresholds, lead times, and forecasting.

## 20. Audit, Metrics, and Rotation Evidence

### 20.1. Recommended Audit Events

```text
KEY_USAGE_RESERVED
KEY_USAGE_SOFT_THRESHOLD_REACHED
KEY_ROTATION_PREPARATION_STARTED
NEW_KEY_CREATED
NEW_KEY_READY
ACTIVE_KEY_CUTOVER_COMMITTED
OLD_KEY_NEW_PROTECTION_BLOCKED
OLD_KEY_IN_FLIGHT_DRAINED
KEY_USAGE_HARD_LIMIT_REACHED
KEY_HISTORICAL_ACCESS_GRANTED
KEY_USAGE_LEDGER_RECONCILED
ROTATION_COMPLETED
ROTATION_FAILED
KEY_COMPROMISE_DECLARED
KEY_DESTRUCTION_APPROVED
```

These are **reference event names**, not a mandatory KMS/provider standard.

### 20.2. Audit Record per Rotation

| Field | Why It Matters |
| --- | --- |
| `rotationJobId` and `changeId` | Avoid creating two rotation jobs for the same event. |
| `oldActualKeyId` / `newActualKeyId` | Trace exact key material rather than aliases. |
| `oldUsedOperationsAtCutover` | Verify the hard budget was not exceeded. |
| `oldProtectedBytesAtCutover` | Confirm volume/byte policy. |
| `oldNonceIssuerStateRef` | Verify no nonce range was reissued. |
| `policyVersion` | Explains thresholds, cryptoperiod, and exceptions. |
| `securityApprovals` | Verify authority to create/switch/destroy keys. |
| `rolloutEpoch` / `registryRevision` | Verify cutover/fencing. |
| `providerOperationRefs` | Reconcile KMS/HSM API calls. |
| `remainingHistoricalDependencies` | Explains why the old key is not yet destroyed. |
| `actor/tenant/region` | Impact scope and forensic tracing. |
| `startedAt/completedAt/result` | Timing, SLOs, and incident handling. |

**Never log raw DEKs, KEKs, private keys, HMAC secrets, entropy seeds, plaintext, or bearer tokens.** Key ID/tenant metadata should also be access-controlled per privacy policy.

### 20.3. Metrics Confirming the Controller Works Properly

- `new_protection_reservations_total{keyId,operation}`.
- `reserved_protected_bytes_total{keyId}`.
- `key_budget_remaining{keyId}`.
- `key_rotation_triggered_total{reason}`.
- `key_rotation_state{keyId,state}`.
- `old_key_new_protection_after_cutover_total` (target: 0).
- `nonce_range_utilization{keyId}` and nonce-reuse alerts.
- `rotation_preparation_duration` and `rotation_cutover_duration`.
- `usage_ledger_reconciliation_lag`.
- `stale_active_key_pointer_detected_total`.
- `historical_decrypt_requests{oldKeyId}`.
- `KMS_quota_exceeded_total` **distinct from** `crypto_hard_budget_reached_total`.

**Asynchronously emitted metric counters are for observability only**; they cannot replace **atomic reservation at the enforcement point**. A dashboard lagging by several seconds detects hard-limit overruns too late.

## 21. Backups, Disaster Recovery, and Counter Anti-Rollback

### 21.1. Restoring an Old Snapshot Can "Rejuvenate" a Key

```text
Before incident:
  DEK-v3 consumed = 900,000 reservations
  nonce range issued = 0..899999

Old snapshot:
  consumed = 600,000
  remembered nonce range = 0..599999

If snapshot is restored and DEK-v3 keeps encrypting:
  previously used nonces may be reissued
  and remaining budget miscalculated.
```

Do not back up only ciphertexts; protect **key usage history, nonce allocation state, active-key pointer, and fencing epoch** within an appropriate security boundary.

### 21.2. RPO and RTO for Usage State

- **RPO (Recovery Point Objective)** for ledger/nonce state must be strict enough **never to reissue values that could already have been used**.
- **RTO (Recovery Time Objective)** must include time to restore the coordinator, KMS grants, policy versions, key readiness, and writers.
- If restored state cannot be proven accurate, **halt new protection under the old key and create a new key version** where permitted, rather than guessing counts.
- Do not destroy the old key while historical decrypt/unwrap from unmigrated backups is still needed.

### 21.3. What Should a DR Drill Prove?

1. Primary is completely isolated; the backup region cannot reach primary state.
2. Readers recover historical ciphertexts with the right DEK/KEK and policy.
3. New writers can use a **safe key version and nonce domain** without resetting old counters.
4. Active key pointers, policy revisions, grants, and IAM are reconciled.
5. Access to revoked or hard-limit-exhausted keys is denied.
6. Audits record the exact reason, source snapshot, and operator.
7. Failback to primary does not leave two active writers sharing a nonce range.

**Do not treat "backup file exists" as a successful restore drill.** Actually decrypt a sample with a valid authentication tag and test negative paths.

## 22. When Limits Are Exceeded or Key Compromise Is Suspected

### 22.1. Hard Count Exceeded

Investigate immediately:

- Were operations **undercounted** due to caches, gate-bypassing workers, stale policies, or retries?
- Did a race/overshoot occur because the shared ledger was not atomic?
- Did **data volume** or nonce state cross scheme thresholds?
- Are replicas of the key material running in another region?
- Which ciphertexts/signatures were generated during the exposure window?
- Is re-encryption, revocation, or notification required per the threat model?

**Retroactive fixes cannot be guaranteed by changing an alias.** Rotating to a new key limits only new operations; past data may remain affected.

### 22.2. AES-GCM Nonce Reuse

If the same (DEK, nonce) is detected being used twice:

1. **Block new encryption** under that DEK.
2. Identify the ciphertexts, writers, regions, and timestamps involved in the collision.
3. Assess confidentiality of plaintexts/tags; investigate potential forgery.
4. Create a new DEK for new traffic and consider **re-encrypting affected data**.
5. Fix the allocator/restore/failover/VM snapshot or concurrency root cause.
6. Record evidence and perform post-remediation verification.

**Simply rewrapping the old DEK under a new KEK does not fix nonce reuse on the old DEK.**

### 22.3. Raw Key Exposure

If an attacker obtains a raw DEK, private signing key, or HMAC secret, they can execute operations **outside the gateway**, unconstrained by system quotas. Run **compromise response**, revoke trust/permissions, assess historical data, and rotate/re-encrypt as required.

## 23. Usage-Based Rotation Test Matrix

| Test | Expected Outcome |
| --- | --- |
| Multiple threads reserve when 1 slot remains | Only one reservation succeeds. |
| Reservation equals exact hard limit | Allowed within defined bound without overflow. |
| Next reservation past hard limit | Rejected and audited. |
| Soft threshold reached | Triggers **one** idempotent rotation job without falsely blocking new ops. |
| New key not yet READY | No blind cutover; old key used only if still safe, else fail closed. |
| Two controllers trigger simultaneously | Only one active key pointer commits per registry revision. |
| New key has duplicate ID as old key | Rejected; usage is not reset. |
| Writer has not picked up new active pointer | Alert/fencing prevents new encrypt under old key post-cutoff. |
| In-flight reservation just before cutoff | Handled per drain/fencing policy without breaching hard bound. |
| Client retries after timeout | Does not reuse nonce or double-spend budget uncontrolled. |
| Large batch exceeds byte budget while calls remain | Rejected before crypto. |
| Same DEK + same nonce from two writers | Detected/prevented by nonce issuance policy. |
| KMS `GenerateDataKey` called once, AES encrypts many times | Ledger reflects actual DEK encrypt calls, not KMS calls. |
| KEK rewrap without changing DEK | DEK usage count does not reset. |
| Key hits new wrap budget with old backups remaining | Historical unwrap still works if policy permits. |
| Signer switches before verifiers know public key | Blocked by publish-before-use validation. |
| HMAC receiver retains old secret too long | Detected by overlap expiry/monitoring. |
| Region A/B share material with separate local quotas | Global budget/partitioning ensures combined total does not exceed cap. |
| Snapshot restore lowers counter | Reconciliation/anti-rollback fails safe and rotates to new key. |
| KMS outage during preparation | Cryptographic hard limit is never bypassed. |
| Actor holds direct IAM Sign outside gate | Security test detects and blocks bypass. |
| Key compromised while lightly used | Emergency rotation still triggers. |
| Old key cut over while historical ciphertexts remain | Decrypt succeeds; new Encrypt denied. |
| Destroy old key while backups depend on it | Blocked by dependency/retention check. |

**Testing only the happy path "new key generated successfully" is insufficient.** Failure paths at hard bounds, restarts, races, partitions, stale aliases, retries, and incidents determine the true safety of count-based rotation.

## 24. Common Pitfalls

| Mistake | Consequence | Right Approach |
| --- | --- | --- |
| Rotating only by calendar, ignoring traffic spikes. | Key can exceed budget before cutoff date. | Hybrid time/count/bytes/nonce rotation. |
| Using the same call count threshold for all algorithms. | Violates scheme assumptions and risk levels. | Set limits per profile, threat model, and provider. |
| Treating KMS request quota as AES-GCM DEK invocation budget. | Cache hits go uncounted. | Count actual crypto operations at the gate. |
| Counting only successful responses. | Timeouts may still have consumed key/nonce. | Reserve upfront, count conservatively. |
| Flipping alias immediately at soft threshold. | New key not ready or readers lack it. | Prepare/verify/publish before cutover. |
| Waiting until hard cap to create new key. | Outage or forced policy bypass. | Early warnings, headroom, and pre-provisioning. |
| Each worker/region keeps an independent local counter. | Total usage exceeds hard bound. | Shared ledger or non-overlapping leased budgets. |
| Resetting counter on restart or alias rotation. | Nonce reuse and undercounting. | Durable ledger keyed to actual key/material identity. |
| Reissuing nonce ranges after client timeout. | Repeated (key, nonce). | Nonce issuer + idempotency + conservative burn. |
| Rotating KEK and granting DEK N more encryptions. | DEK unchanged; budget did not reset. | Track usage history per DEK. |
| Letting old key continue new writes indefinitely during drain. | Breaches hard limit/cryptoperiod. | Drain within reserved budget or strict fencing. |
| Using `DisableKey` assuming it only blocks Wrap. | May also block historical Unwrap/Decrypt. | Provider-specific state/grant design. |
| Delaying destruction of private signing key for Verify. | Increases risk of unintended/forged signing. | Keep public verification key; drop unneeded Sign capability. |
| Failing to sync key version to verifiers. | New JWTs/signatures rejected. | Publish-before-use and bounded overlap. |
| Treating Sign quota as business authorization. | Signs malicious transactions within quota. | Validate transaction/tenant/caller before signing. |
| Allowing unlimited MAC verification since it "creates no new protection." | Widens online forgery surface. | Dedicated rate limits and anti-replay. |
| Relying on async dashboards to enforce hard limits. | Limit already exceeded before alert appears. | Atomic enforcement before crypto. |
| Raising cryptographic hard limits to avoid outages. | Can break security guarantees. | New key / traffic shedding / fail closed. |
| Omitting old key ID from ciphertext. | Unable to locate right key post-rotation. | Actual key metadata + integrity binding. |
| Rolling back usage ledger during database restore. | Counters/nonces get reused. | Anti-rollback and new key when state is uncertain. |
| Logging raw keys to reconcile counts. | Leaks secrets to telemetry. | Key ID/version, reservation ID, and provider operation refs. |
| Treating rotation as remediating past compromise. | Old data/signatures remain exposed. | Incident scope, re-encrypt/revoke/trust updates. |

## 25. Usage-Based Rotation Design Checklist

1. **Key identity:** Are there immutable actual key IDs/versions and material lineage?
2. **Purpose:** Is key usage restricted to the right operation/tenant/service/region?
3. **Cryptoperiod:** Is the protection period distinct from historical decrypt/verify/unwrap?
4. **Scheme:** Have algorithm/mode/tag/nonce/key length been reviewed?
5. **Hard limits:** Are they grounded in cryptographic bounds or policy risk with exact units?
6. **Soft triggers:** Is there headroom for peak load, rollout, replication lag, and DR?
7. **Usage telemetry:** Are actual crypto calls counted rather than HTTP/KMS requests?
8. **Volume tracking:** Are bytes/blocks and per-message sizes controlled?
9. **Nonce issuer:** Are AES-GCM nonces unique per key material across all writers?
10. **Ledger:** Do counters/reservations provide durability, atomicity, and anti-rollback?
11. **Idempotency:** Do retries/timeouts avoid reissuing nonces or double-spending budgets?
12. **Multi-region:** Is there a global budget or non-overlapping sub-budget leases?
13. **Policy revision:** Are key states/epochs and limits fetched from an authoritative source?
14. **Unbypassable gate:** Do workloads have any direct KMS/HSM/raw-key path around the gate?
15. **New key preparation:** Are KMS/HSM keys, grants, metadata, readers, and DR ready?
16. **Activation:** Is the active key pointer switched atomically by revision?
17. **Cutover verification:** Are new operations under the old key zero post-cutoff?
18. **In-flight:** Does the drain/fencing policy respect the hard bound?
19. **Signing:** Is the public verification key published before new Sign?
20. **HMAC:** Are overlap/partner coordination and MAC verify rate limits explicit?
21. **Envelope:** Are DEK/KEK refs, AAD, wrapped DEK/ciphertexts protected from substitution across rotation?
22. **Rewrap:** Does it leave DEK usage unreset; do you re-encrypt when replacing DEK or data scheme?
23. **Historical data:** Which old keys are still needed by backups/cold storage?
24. **Audit:** Are usage at cutoff, old/new key IDs, approvals, actors, and results logged?
25. **Metrics:** Is cryptographic budget exhaustion separated from KMS quota/availability?
26. **Failure behavior:** Does the system fail closed if the old key expires before replacement is ready?
27. **DR:** Do counters/nonce state resist rollback, and is key replacement triggered if state is uncertain?
28. **Compromise:** Are emergency rotation and past data/signature assessments ready?
29. **Destruction:** Have dependencies, legal holds, backups, key replicas, and approvals been cleared?
30. **Testing:** Have off-by-one, races, retries, active-active, stale writers, KMS outages, and rollbacks been tested?

## 26. Self-Check Questions

1. How does **usage-based rotation** differ from calendar-based rotation? Why does production usually combine both?
2. Distinguish **soft threshold**, **preparation trigger**, and **hard cryptographic limit**.
3. Why must **rollout headroom** be calculated from peak usage rate and lead time?
4. A KMS sees only one `GenerateDataKey`, yet the app encrypts 10,000 times with the cached DEK. Which counter must trigger DEK rotation?
5. With AES-GCM, why does **nonce uniqueness** still matter even when the invocation count is below the hard cap?
6. If using random 96-bit nonces, how does collision probability grow as total invocations rise?
7. Why should byte budgets and invocation budgets be tracked separately?
8. What is the difference between DEK usage count and KEK wrap count in envelope encryption?
9. Does rewrapping a DEK under a new KEK allow resetting the DEK's encrypt count?
10. When must you re-encrypt the payload instead of merely rewrapping the DEK?
11. Once a private signing key hits its new Sign count, is the private key still needed to Verify?
12. Beyond `maxSignCalls`, what must be cared for when signing heavily with ECDSA?
13. Why does an HMAC receiver need anti-replay and `VerifyMac` rate limiting in addition to MAC generation limits?
14. If an old key validly reserved just before cutoff but the worker runs after cutover, would you choose drain or strict fencing?
15. Why does an in-JVM CAS fail to guarantee a global hard limit across multiple nodes?
16. What invariant must be upheld when using leased sub-budgets across regions?
17. Why can a hard cap be exceeded if two regions use the same key material while counting only on local key IDs?
18. When restoring from an old snapshot, what is the risk to the nonce allocator and usage ledger?
19. When post-DR usage state is uncertain, why is creating a new key for new protection usually safer?
20. Which race does the Java demo solve with `AtomicReference<Snapshot>`? Which production elements are still missing?
21. Why does the controller need idempotency/leadership to avoid spawning multiple replacement keys?
22. During a rotation job, which data proves workloads actually stopped using the old key?
23. Does KMS `DisableKey` always block only Encrypt/Wrap while permitting Decrypt/Unwrap?
24. Should a key that hit its hard new-encrypt limit be destroyed immediately even if backups still hold encrypted data?
25. If an attacker stole a private signing key or DEK, can internal usage quotas restrict the attacker's external usage?
26. Which failure does a rotation workflow prevent by publishing the public key before signing with the new key?
27. Write a count-based rotation runbook for an **AES-GCM batch DEK** system, including soft warnings, atomic reservations, nonce issuer, key switch, and historical decrypt.
28. Compare count-based rotation across a **DEK-wrapping KEK**, a **JWT signing key**, and an **HMAC webhook secret**.
29. Which metrics prove rotation occurred **before** the hard limit without logging raw keys?
30. Why is usage-based key rotation part of the key lifecycle and risk governance rather than simply swapping an alias?

**Takeaway:** **Usage-based rotation** shifts new protection operations to **new key material/versions** as consumption nears approved thresholds. Doing it properly requires **counting actual crypto operations, bytes/blocks, and nonce usage per exact key**, tracking soft thresholds, **preparing new keys early enough**, reserving and cutting over atomically, enforcing hard limits without bypasses, coordinating multi-region deployments, and auditing. **Rewrapping a KEK does not reset DEK usage**, **rotation does not mean destruction**, and **a key whose right to create new protection has expired may still be needed for historical decrypt/verify/unwrap**. When usage/nonce state is uncertain or a key is compromised, prioritize safety policies and investigation—never "fix" it by resetting counters or swapping aliases.
