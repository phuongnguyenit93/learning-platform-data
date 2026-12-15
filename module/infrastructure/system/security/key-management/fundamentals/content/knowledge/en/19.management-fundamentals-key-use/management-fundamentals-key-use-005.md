# Key usage count: tracking key invocations and enforcing safety limits

## 1. Why might an unexpired key still need to stop Encrypting?

A Java service uses **AES-256-GCM** to encrypt transaction records. The key is managed through KMS on an annual rotation schedule, so the team assumes they do not need to track how many times each key has been used.

After scaling out, dozens of JVMs share a single **DEK** unwrapped from KMS. They encrypt millions of records while KMS logs only a few thousand API calls because the DEK is cached. Some pods even generate nonces using counters starting from 0 after restarts. The KMS dashboard shows low usage, while **the same `(key, nonce)` pair** can end up reused.

**Key usage count** is the measurement of how many times a **key or key-material version** has been used for **explicitly defined operations** within a specific timeframe and scope. Depending on the goal, organizations must track Encrypt, Decrypt, Sign, Verify, GenerateMac, Wrap/Unwrap, DeriveKey, **nonce allocations**, bytes processed, or API call counts.

A proper counting system must answer:

1. **Which key is counted?** Key ID, actual material, version, alias, multi-region replicas, or derived keys?
2. **Which event is counted?** Encrypt/Decrypt/Sign/Unwrap, API request, attempt, or completed operation?
3. **When does it increment?** Before the operation (reservation), after success, or when an audit event is recorded?
4. **What is the scope?** JVM, cluster, regions, providers, tenants—everywhere the same raw material is used?
5. **What is the goal?** Algorithm bounds, rotation, misuse detection, quotas, or auditing?
6. **What happens when the budget runs out?** Block new operations, rotate key version, retain legacy Decrypt, investigate?

In the **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS** module, this lesson belongs to the **Key use** chapter and connects key lifecycle, symmetric/asymmetric cryptography, digital signatures, KMS/HSM, envelope encryption, IAM, auditing, and recovery.

### Learning objectives

After this lesson, you can:

- Distinguish **usage count, API request count, cryptographic invocation, nonce reservation**, and business operation count.
- Bind counters to exact **key material/version, algorithm, mode, operation, and policy**.
- Explain the role of **nonce uniqueness, usage limits, and data volume processed** in AES-GCM.
- Design **reserve-before-encrypt** and never refund nonces on ambiguous failures.
- Explain why **an `AtomicLong` in one JVM** does not synchronize across pods or regions.
- Separate **KMS KEK Unwrap count** from **local DEK Encrypt count** in envelope encryption.
- Track Sign/MAC/Derive/Verify with their distinct semantics.
- Build metrics, audits, alerts, and rotation/revocation runbooks when thresholds are reached or incidents occur.
- Read a Java 17 demo limiting AES-GCM Encrypts and issuing non-repeating nonces **within one JVM**.
- Distinguish **KEK rewrap, DEK replacement/re-encryption**, and historical Decrypt permissions.

## 2. Counter definitions require sufficient context

This record lacks meaning:

~~~text
keyId = billing-key
usageCount = 850000
~~~

We do not know whether those 850,000 events are Encrypts, Decrypts, retries, billing API requests, or cache hits; nor whether an alias changed versions or the key was copied to another region.

A better definition:

~~~text
KeyUsageMetric =
    key material identity + immutable version / key ID
    + key class + algorithm / mode + purpose
    + operation (ENCRYPT, DECRYPT, SIGN, WRAP, UNWRAP, ...)
    + semantics (RESERVED, ATTEMPTED, COMPLETED, DENIED)
    + scope (all writers / region / provider / cluster)
    + observation time + evidence source + policy version
~~~

### 2.1. Non-interchangeable units

| Counter | Records | Purpose |
|---|---|---|
| **Encrypt invocations** | Encryptions under a key | Algorithm/mode usage bounds |
| **Nonce reservations** | Slots/IVs allocated for Encrypt | Nonce issuance control and hard budgets |
| **Successful Encrypt** | Ciphertext produced successfully | Tracking outputs; does not replace reservations |
| **Failed Encrypt** | Encrypt with no usable output | Investigation; reserved slots are usually burned |
| **Decrypt attempts** | All decryption attempts, including bad tags | Anomalous access, forgery/oracle monitoring |
| **Successful Decrypt** | Validly decrypted and authenticated | Data read stats; not Encrypt count |
| **KMS API calls** | GenerateDataKey, Encrypt, Decrypt, ReEncrypt... | Quotas, cost, IAM audit; not local AES count |
| **Wrap/Unwrap** | KEK used to wrap/unwrap key material | KEK lifecycle and key usage monitoring |
| **Sign** | Private signer creates signature | Usage/cryptoperiod/abuse, purpose controls |
| **Verify** | Signature/MAC verification | Traffic and abuse, not private Sign |
| **GenerateMac** | MAC creation using secret | Message authentication usage |
| **DeriveKey** | Root/IKM creates subkey per context | Derived-key population/domain separation |
| **Bytes/blocks** | Total data volume under one key/mode | Volume bounds beyond invocation count |
| **Distinct principals/tenants** | Count of subjects/scopes using the key | Blast radius, least privilege |

**Never sum all operations together and compare them against an AES-GCM Encrypt bound.** Every primitive carries distinct security bounds and semantics.

### 2.2. Counting does not replace access control

**Access review** answers: who can use which key, through which permission paths? **Usage count** answers: how many times has a key been used and in what context?

An authorized principal that has not yet called Decrypt still requires access review. A principal making a single unauthorized Sign call can still issue a forged artifact. Counters do not block **raw key Export**, **CreateGrant/ChangePolicy**, or extracting secrets from heap dumps.

### 2.3. Time-based cryptoperiod differs from usage limits

A key may:

- Reach its Encrypt budget before a single month passes.
- Expire its Encrypt time window despite only a few calls.
- Retire from new operations while still needed for **legacy ciphertext Decrypt**.
- Become compromised and require immediate action even at count = 1.

Usage decisions must evaluate **time, count/bytes, key state, authorization, and security events**, not age or count alone.

## 3. Count by key material/version, not by alias

### 3.1. Aliases can change targets

~~~text
billing-active-key -> key-material-v1 (before rotation)
billing-active-key -> key-material-v2 (after rotation)
~~~

Two key versions need separate counters. Aggregating counts by alias hides how much v1 was used and fails to catch v1 still performing Encrypts after cutover.

A key can have a **KMS resource ID, HSM object handle, alias, replica, or imported material ID**. When bounds depend on key bytes, **the same raw key material across multiple regions/providers shares one cryptographic usage domain** despite having different IDs.

### 3.2. Common failure traps

| Case | Mistake | Control |
|---|---|---|
| Alias switches v1 to v2 | Resetting/moving count on alias | Record resolved immutable key version per operation |
| Same AES key imported into two regions | Giving each region its own usage/nonce budget | Global material-family registry and nonce ownership |
| DEK cached in app | KMS misses local Encrypts | Measure in data plane; separate from control plane |
| Disable then re-Enable same key | Resetting counter to 0 | History follows material; never reset |
| Restoring an old VM snapshot | Counter rolls back, nonces reused | Durable allocator / unique nonce namespace |
| Root derives many subkeys | Adding every data Encrypt to root count | Track root Derive and per-subkey Encrypt separately |
| KEK wraps many DEKs | Counting data Encrypts against KEK | KEK Wrap/Unwrap differs from DEK Encrypt |

Never export raw keys to hash them directly for logging. Use **trusted inventory, provider references, approved attestation/import evidence, and logical material identity**. If a KCV/fingerprint is used, evaluate it against its profile and leakage risks; it proves neither entropy nor provenance.

## 4. Control goals: crypto bounds, blast radius, audit, and operations

Usage counts serve at least five goals:

1. **Cryptographic limits:** algorithms/modes have bounds or security degradation tied to message counts, lengths, and nonce collisions.
2. **Blast radius:** a per-object DEK differs sharply from a DEK encrypting millions of invoices.
3. **Lifecycle:** activating new keys, retiring/rotating, retaining decrypt-only keys per retention.
4. **Misuse detection:** spikes in Sign/Unwrap/Decrypt from unexpected workloads.
5. **Operations:** KMS/HSM quotas, capacity planning, billing, and cost tracking.

### 4.1. Hard limits, soft alerts, and rate limits

- **Hard budget:** mandatory admission/reservation prior to operation; fails closed once exceeded.
- **Soft thresholds:** alerts at levels such as 70%, 85%, 95% to prepare new keys in time. Percentages are operational examples only.
- **API rate limits:** requests per second/minute to curb misuse and protect availability; **never replace** key lifetime bounds.
- **Provider quotas/billing:** service throttling limits do not automatically align with cryptographic safety bounds.

A key can hit API rate throttling while ample crypto budget remains, or exhaust its crypto budget even under light traffic.

### 4.2. Post-operation counting fails to block limit overruns

If the limit is 1,000 and two threads both read count=999, both may Encrypt before incrementing, breaching the budget. A timeout after the primitive finishes but before writing the counter can also cause a retry to reuse a nonce.

**Reserve slots atomically before Encrypt** and treat allocated slots as consumed even when the outcome is uncertain. This may overcount relative to completed operations, yet prevents **reissuing potentially used nonces**.

## 5. AES-GCM: Encryption counts tie tightly to nonces

AES-GCM is an **authenticated encryption with associated data (AEAD)** mode:

~~~text
AES key K
+ nonce/IV N
+ AAD A
+ plaintext P
-> ciphertext C + authentication tag T
~~~

Core invariant: **never reuse the same `(K, N)` across distinct Encryptions**. Repeating a nonce under the same key can severely compromise confidentiality and integrity.

### 5.1. Random 96-bit nonces

If nonces are drawn **independently and uniformly at random over 96 bits** per Encrypt and collision probability remains small, the birthday approximation is:

\[
P(\text{collision}) \approx \frac{q(q-1)}{2^{97}}
\]

where \(q\) is the number of Encrypts under **the same key material**. This models only random-IV collisions, **not** every GCM security bound across message length, tag length, IV construction, or standards/providers.

Never declare a number like 1 million or `2^32` a **universal** safe limit for every AES-GCM configuration. Policies must follow the specific mode/profile/IV strategy and applicable constraints.

### 5.2. Deterministic IVs

Another design assigns a **unique prefix/domain** and monotonically increasing counter:

~~~text
Key material V
  -> unique sender/domain prefix under V
  -> durable monotonically increasing counter
  -> IV = prefix || counter
~~~

Guaranteeing uniqueness requires proving:

- No two senders share prefix + counter under key V.
- Counters never reset/wrap on restarts, backup restores, or failovers.
- Reservations commit atomically before Encrypt.
- Prefixes are never reissued across VM changes, providers, regions, or raw key imports.
- Field lengths and usage bounds satisfy the profile.

**An `AtomicLong` inside a JVM fails to satisfy all these conditions in a cluster.**

### 5.3. Invocation count vs. byte/block volume

A 20-byte message and a 1 GB message each count as one Encrypt invocation, yet their block counts and mechanism limits differ drastically. Designs should record **message length, total data volume, and per-message bounds** whenever required by the algorithm/profile.

### 5.4. Two instances, same key, same IV

~~~text
Same AES key K and prefix P:

Pod A: counter=0 -> IV=P||0 -> Encrypt(invoice-A)
Pod B: counter=0 -> IV=P||0 -> Encrypt(invoice-B)

(K, IV) collides even though each pod reports usageCount=1.
~~~

**Summing dashboards post-event cannot stop IV reuse.** Require a global uniqueness allocator across the key material's domain, or properly separated DEKs/domains.

### 5.5. Does Decrypt consume the Encrypt nonce budget?

**Not in the sense of issuing new IVs.** Decrypt uses the IV already attached to the ciphertext. Still, count **Decrypt attempts, successes, tag failures, and IAM denials** to spot probing/oracles/misuse and inform security-profile assessments where relevant.

Never use plaintext before the GCM tag verifies, and never fall back to ECB/CBC or drop AAD when Decrypt fails.

## 6. How count semantics vary by algorithm and key type

| Key/primitive | Primary metrics | Invalid inferences |
|---|---|---|
| **AES-GCM DEK** | Encrypt/nonce reservations, bytes, failed Decrypts | KMS Unwrap count does not equal data Encrypt count |
| **AES-KW/KWP KEK** | Wrap/Unwrap, protected DEK population | Do not apply AES-GCM nonce assumptions to every key wrap |
| **AES-GCM wrapping KEK** | Wrap-encrypt/IV reservations, tag failures | Wrap nonces and data nonces belong to separate keys |
| **HMAC key** | GenerateMac/VerifyMac, bytes, caller/purpose | A verifier holding the raw HMAC key can also forge MACs |
| **Ed25519 signing key** | Sign attempts/successes and issuer/purpose | Do not apply AES-GCM nonce limits to Ed25519 |
| **ECDSA signing key** | Sign count, provider nonce health, usage profile | Counter does not prove ECDSA nonces are safe |
| **RSA-PSS key** | Sign invocations and signing context | Do not mix RSA-OAEP usage into Sign |
| **RSA-OAEP key** | Encrypt/Decrypt or Wrap/Unwrap, errors | OAEP is for small payloads/exact params |
| **HKDF root/IKM** | Derive calls, distinct contexts/subkeys | Identical repeated calls yield the same key |
| **X25519/ECDH static key** | Agreements and session/peer identities | Agreement alone does not authenticate peers |
| **TLS traffic key** | Protocol records/bytes and key-update events | KMS API count does not replace protocol-specific limits |
| **HSM root/recovery** | Admin/derive/import/export/recovery usage | Rare usage does not imply low risk |
| **Public verification key** | Verify traffic, trust registry updates | Verify count does not equal private Sign count |

### 6.1. Digital signatures

An **Ed25519** or **RSA-PSS** private key can Sign many valid messages; counts aid cryptoperiod tracking, anomaly detection, and auditing. **Even a single unauthorized signature is an incident** if it violates purpose or approval.

For **ECDSA**, per-signature nonces are critical: faulty or repeated nonces can leak the private key. Sign counts do not replace provider/implementation nonce correctness; never build your own ECDSA nonce generator.

**Verifying digital signatures with a public key** does not imply the private key signed the same number of times. Track changes to **JWKS/trust registries** separately.

### 6.2. HMAC/MAC

If a verifier holds the raw HMAC key, it can also compute MACs. KMS/HSM providers offering **separated `GenerateMac`/`VerifyMac` APIs** help limit secret exposure. Count `GenerateMac` and `VerifyMac` separately; monitor failed verifications, replay event IDs, and key rotation windows.

### 6.3. KDF and key agreement

HKDF with identical IKM/salt/info yields **the same derived key** on repeat calls, so `DeriveKey` calls need not equal **distinct subkeys**. Track domain separation by purpose/tenant/version. X25519/ECDH require peer authentication and proper KDF/key schedules; handshake counts do not prove confidentiality.

## 7. KMS/HSM counts differ from application counts

~~~mermaid
sequenceDiagram
    participant U as User
    participant A as Java workload
    participant K as KMS/HSM holding KEK
    participant S as Database
    U->>A: Save invoice
    A->>K: GenerateDataKey / Wrap
    K-->>A: Temporary DEK + wrapped DEK
    A->>A: AES-GCM Encrypt under DEK (+1 DEK slot)
    A->>S: Store ciphertext + wrapped DEK
    Note over K: KEK operation / API count per KMS
    Note over A: Data AES Encrypt count per local JCA
    U->>A: Read invoice
    A->>S: Load envelope
    A->>K: Unwrap DEK if not cached
    K-->>A: DEK or operation handle
    A->>A: AES-GCM Decrypt, Verify tag
~~~

When applications cache DEKs, **one KMS Unwrap** can accompany **thousands of local Encrypt operations**. In envelope encryption:

- **KEK usage:** Wrap/Unwrap or KMS operations per provider semantics.
- **DEK Encrypt usage:** AES-GCM Encrypts, IV reservations, and data volume in the app/provider.
- **DEK Decrypt usage:** Decrypt attempts/successes.
- **Business count:** number of invoices/tasks, which can diverge due to retries.
- **KMS billable requests:** cost/quotas, which can differ from underlying primitive invocations.

An API call might be rejected pre-crypto, retried, succeed right before a client timeout, or involve multiple primitive steps. If the provider exports only API counts, explicitly note **they are proxies**, rather than claiming exact primitive invocation counts.

### 7.1. Non-exportable KEKs still carry key-use risk

Even when KMS/HSM keeps a KEK non-exportable, a principal holding **Decrypt/Unwrap** permissions can retrieve plaintext DEKs via API and expose data. Monitor by principal, key/version, operation, tenant context, and abnormal volume; review **`CreateGrant`/`ChangePolicy`/`AssumeRole`** paths that could escalate privileges.

KMS encryption context does not replace **principal–tenant–resource business authorization** and payload AAD.

## 8. Attempts, reservations, successes, and failures

~~~mermaid
flowchart TD
    IN["Incoming Encrypt request"] --> AUTH{"Authorized and key active?"}
    AUTH -->|No| DENY["Denied request + audit"]
    AUTH -->|Yes| LIMIT{"Atomic slot reservation within budget?"}
    LIMIT -->|No| STOP["Usage-limit reject + audit"]
    LIMIT -->|Yes| RES["Reserved slot + unique nonce"]
    RES --> ENC["AES-GCM Encrypt"]
    ENC --> OUT{"Cipher succeeds?"}
    OUT -->|Yes| OK["Successful Encrypt +1"]
    OUT -->|No| FAIL["Failed Encrypt +1; slot burned"]
    OK --> AUD["Persist ciphertext + audit"]
    FAIL --> AUD
~~~

### 8.1. Reserve before Encrypt

If the hard limit is 1,000, two threads seeing count=999 must not both Encrypt. **Atomic admission/reservation** awards at most one final slot. Completed counts increment after the operation; reserved counts must increment before the slot is used.

### 8.2. Never refund a slot if execution status is uncertain

On a timeout after the primitive ran or before persistence, refunding the slot can reissue a used nonce. **Refusing to reuse any reserved slot** is the safe invariant, even if counters slightly overestimate completed operations.

### 8.3. Business retries differ from crypto invocations

An Encrypt call may finish while the database write fails; retrying with a **different nonce** yields two crypto Encrypts even though one record gets stored. HTTP idempotency keys **are not nonces**. To return the same result, store/cache the **completed ciphertext** by request ID if designed for it—never Encrypt a different plaintext with an old IV.

## 9. Distributed allocators: multiple JVMs, regions, and replicas

**`AtomicLong` is atomic only within a single JVM.** It does not synchronize across processes, pods, regions, VM snapshots, or imported copies of key material elsewhere.

### 9.1. Design patterns

- **Per-object DEK:** each DEK runs very few operations, simplifying blast radius and IV scope at the cost of more wrapped DEKs/KMS calls.
- **Durable global sequencer:** all writers sharing key material reserve slots/ranges from an atomic, durable, rollback-resistant service.
- **Disjoint prefixes/domains:** each sender gets a unique IV namespace under the key paired with a monotonic counter; never reissued on restart/failover.
- **HSM/KMS-managed AEAD:** rely on provider IV/usage guarantees only when truly covered by contract—never extrapolate them to local JVM AES.

### 9.2. Block reservation

~~~text
Key material V, hard budget 1,000,000

Worker A reserves [0..999]
Worker B reserves [1000..1999]
Worker C reserves [2000..2999]

A uses 0..501, then crashes.
Remaining [502..999] may be burned; do not return them
to the pool if actual use cannot be proven unambiguously.
~~~

The coordinator must **durably commit reservations** before handing out ranges, ensuring no duplicate allocations across failovers and no rollbacks on restore. Records must bind immutable key material ID/version, owner/policy, `next_counter`, `max_count`, and lease/audit references.

### 9.3. Illustrative pseudo-SQL

~~~sql
-- Pseudo SQL: atomic durable reservation, engine-specific.
UPDATE key_usage_budget
SET next_counter = next_counter + :block_size
WHERE key_material_version = :version
  AND state = 'ENCRYPT_ALLOWED'
  AND next_counter <= max_counter - :block_size
RETURNING next_counter - :block_size AS first_reserved;
~~~

If zero rows update or transaction commit status is ambiguous, **do not use the range**. Production implementations must account for isolation/linearizability, counter overflow, retries, backup restores, authorization, and cross-region uniqueness.

**This is not a complete production nonce manager.**

## 10. Usage budgets and policy gates

A hypothetical policy:

~~~yaml
policyId: billing-data-key-usage-example
keyClass: DEK
algorithmProfile: AES-256-GCM
purpose: invoice-content-encryption
counterIdentity: immutable-key-material-version
countedOperation: ENCRYPT_NONCE_RESERVATION
scope: all-writers-sharing-this-key-material
nonceConstruction: approved-unique-IV-design
maxReservationsPerMaterial: 1000000 # Internal example; NOT a general GCM limit
softAlertsAtPercent: [70, 85, 95]
hardStop: true
nearLimitAction: prepare-new-DEK-and-switch-new-writes
atLimitAction: deny-new-encrypt-allow-approved-legacy-decrypt
evidence:
  - key-version-registry
  - reservation-ledger
  - effective-writer-inventory
  - nonce-allocation-design
~~~

**1,000,000 here is merely a policy example**, not a universal safe threshold for AES-GCM. Real bounds must reflect algorithm/mode, IV construction, message limits, security requirements, and provider/profile specs.

### 10.1. Predicate for new Encrypt

~~~text
Allow a new Encrypt only when:
  principal/key/tenant/purpose authorized
  AND key state == ACTIVE_FOR_ENCRYPT
  AND now < approved cryptoperiod end
  AND reserved slots < approved budget
  AND message length/aggregate bytes inside bounds
  AND unique-IV allocation remains sound
  AND key not revoked/compromised
~~~

If any condition fails: fail closed, **never fall back to a hardcoded key**. The old key may still Decrypt historical ciphertexts per retention.

### 10.2. Soft warnings and time-to-exhaustion

Alerts at 70% or 95% help only if enough lead time remains to create/validate a new key, update KMS policies, switch writers, verify legacy readability, and test restores. Track **usage velocity, remaining slots, estimated time to limit**, and workload bursts.

### 10.3. Three independent trigger categories

1. **Time-based:** cryptoperiod for new Encrypt/Sign expires.
2. **Count/volume-based:** approaching/hitting usage bounds.
3. **Event-based:** nonce collision, raw key compromise, IAM abuse, RNG failure, or provider incident.

On compromise, act immediately regardless of how low the usage count is.
## 11. Designing measurement: sources of truth and counter reliability

A system can track multiple indicators, yet must designate **which counter holds authority over admission decisions**.

| Source | Can provide | Limitations |
|---|---|---|
| **Crypto library wrapper** | Local Encrypt/Decrypt attempts, bytes, key version | Can be bypassed by other code paths; local-only |
| **Durable reservation ledger** | Allocated nonce slot ranges, high-watermark | Does not prove the application actually used the IVs properly |
| **KMS/HSM audit logs** | API calls, principal, key usage, state, errors | Misses local Encrypts after unwrapping a DEK |
| **Application business events** | Successfully created invoices/files | Misses internal retries or extra crypto invocations |
| **IAM/key policy snapshot** | Who is allowed to use a key | Does not prove who used it or how often |
| **Key inventory** | Owner, material version, purpose, cryptoperiod | Not a transactional counter |
| **Observability platform** | Trends, alerts, anomaly investigation | Metrics can drop, duplicate, or lag |
| **HSM module enforcement** | Operations allowed/denied by provider | May lack desired per-key invocation limits |

### 11.1. Admission source of truth

For hard Encrypt budgets, **Prometheus metrics or asynchronous logs cannot serve as the decision source**. They may:

- Update after Encrypt with delivery lag.
- Drop events when collectors restart.
- Double-count on event-delivery retries.
- Merge key aliases or dimensions.
- Reset when processes/pods restart.

Choose **atomic per-material reservation state** or a cryptographic provider with equivalent guarantees as the admission authority; metrics/audits complement it for monitoring and reconciliation.

### 11.2. Exactly-once is often the wrong target

In distributed systems, a request can finish while its response gets lost. Crypto budget correctness typically requires **at-most-once allocation of each nonce/slot**, not necessarily **exactly-once business events**.

A "wasted" reservation still counts as consuming budget even if no ciphertext was stored. For nonce-sensitive modes, **accepting overcounting to prevent undercounting** under uncertain outcomes is the conservative choice.

### 11.3. Invariants to codify as tests

1. Every **(key material version, nonce)** is allocated for Encrypt at most once.
2. Counters never increment past the hard budget.
3. No slots are issued if the key is retired/disabled/revoked for new Encrypt.
4. Reservations never roll back when old process/DB snapshots return.
5. No Encrypt occurs outside the controlled wrapper/allocator path.
6. Active key version resolves from trusted policy, never from user-supplied aliases.
7. Secrets never enter metrics/evidence.
8. Audit records capture provenance and trace/correlation IDs.
9. On uncertain state, **fail closed**; never guess the next nonce.

## 12. Metadata and audit schemas: more than just an integer

A sample counter snapshot:

~~~yaml
keyMaterialVersionId: aes-dek-billing-v7
keyClass: DEK
keyAlgorithmProfile: AES-256-GCM
purpose: invoice-content-encryption
environment: production
tenantScope: tenant-A
ownerRole: billing-platform
keyState: ACTIVE_FOR_ENCRYPT
counterScope: all-authorized-encrypters-using-this-material
counterType: ENCRYPT_NONCE_RESERVATION
allocatorRef: "nonce-allocator://billing-v7"
reservedSlots: 740000
successfulEncryptsObserved: 739410
failedEncryptsObserved: 120
unreconciledSlots: 470
approvedMaxReservations: 1000000
bytesEncryptedObserved: 2147483648
snapshotTime: "2026-11-28T03:00:00Z"
policyVersion: "billing-key-usage-policy-v2"
evidenceSourceRef: "evidence://allocator-snapshot"
counterHealth: COMPLETE_FOR_DEFINED_SCOPE
~~~

Numbers are **synthetic for learning**, not recommended policy limits or real production state. Distinguish reserved (admission authority) from observed successful Encrypts (telemetry can drop events): `unreconciledSlots` is a signal to investigate, **never auto-subtracted from `reserved`**.

### 12.1. Audit event for an operation

~~~json
{
  "eventType": "CRYPTO_USAGE_RESERVED",
  "eventId": "event-example-93821",
  "keyMaterialVersion": "aes-dek-billing-v7",
  "operation": "ENCRYPT",
  "reservationRef": "allocation/billing-v7/segment-9",
  "scope": {"service": "billing", "environment": "production"},
  "principalRef": "workload/billing-writer",
  "policyVersion": "billing-key-usage-policy-v2",
  "decision": "ALLOW",
  "observedAt": "2026-11-28T03:00:00Z",
  "containsRawKeyMaterial": false
}
~~~

Never log **raw DEKs/KEKs, HMAC secrets, private keys, nonce seeds/hidden secrets, production plaintext, or tokens**. While AES-GCM IVs are usually non-secret, logs carrying IVs and tenant/object metadata still need access control and retention. Never put sensitive data into AAD or KMS encryption contexts assuming they are encrypted.

### 12.2. Cardinality and privacy

Never attach millions of object IDs as metric labels like `key_usage{objectId=...}`; observability systems suffer **cardinality explosion** and leak metadata. Choose bounded-cardinality labels (service, key class, key version, operation, environment, outcome). Put detailed correlation IDs into **access-controlled audit logs**.

### 12.3. Cross-source reconciliation

Checks to run:

~~~text
Durable reserved slots >= observed successful Encrypts
Observed KMS Unwrap operations != local DEK Encrypt operations
Latest key inventory version == version attached to counters
Decommissioned workload should not generate new key usage
Denied Encrypts after limit should increase alarm, not key consumption
~~~

Still, exact equality may not hold due to telemetry loss, differing counter scopes, internal provider retries, or delayed ingestion. Record **evidence coverage and confidence**; never report PASS when a region is missing.

## 13. Controlling permissions to read, write, and reset counters

Security-critical counters must be protected like a **control-plane primitive**.

### 13.1. Minimum permissions

- **Encryption service:** may request nonce reservations within permitted key scopes; must not alter budgets or reset counters.
- **Key owner:** approves purpose, usage budget, and rotation policies; needs no raw DEK.
- **KMS/HSM custodian:** manages key lifecycle and availability under change approvals; does not implicitly Decrypt data.
- **Security engineer:** reviews thresholds, drift, and incidents; cannot grant unlimited quotas unilaterally.
- **Auditor:** read-only access to usage evidence and policy history.
- **Administrator:** updates policies/allocators under SoD, approvals, and auditing; cannot edit logs and self-certify.

A role allowed to **`UpdateUsageLimit`, `CreateGrant`, `ChangeKeyPolicy`, or alter allocator state** can breach bounds without calling Encrypt directly; access reviews must inspect indirect escalation paths.

### 13.2. Resetting a counter does not make key material fresh

When count nears the limit, **never edit the counter back to 0** and continue using the same raw key. Renaming an alias, importing the key into a new region, deleting a database row, or restarting a JVM **never resets cryptographic usage history**.

The right way to get a new budget: **generate fresh key material or a properly domain-separated derived key with approval**, switch writers, and retain the old key for historical operations per policy.

### 13.3. Tenant isolation

One key may serve multiple tenants. Track per-tenant counts to spot abuse, yet **hard cryptographic budgets must aggregate all shared use of that material**. If each tenant has a counter up to 100,000 while all share one AES key, you cannot treat each tenant as having an independent cryptographic budget.

Meanwhile, principal→tenant→resource business authorization remains mandatory prior to Encryption/Decryption; AAD or KMS encryption context binds metadata without replacing IAM and business policies.

## 14. Java 17: AES-GCM usage counter with atomic reservation in one JVM

The following example uses standard **JCA/JCE** on JDK 17 with an AES-256-GCM provider. It creates a local DEK, sets a hard budget of **3 Encrypts**, uses `AtomicLong` to reserve a slot prior to Encrypt, builds a 96-bit IV from **4-byte prefix + 8-byte counter**, and tests exceeding the budget.

**Scope is strictly one JVM and one freshly generated DEK for this run.** A `SecureRandom` prefix and volatile state **do not form a production nonce design across processes sharing key material**. If keys are persisted/imported/replicated, use a durable global allocator or a globally proven collision-free nonce layout.

### 14.1. Standalone Java code

Save as `KeyUsageCountDemo.java` to compile with JDK 17 when practicing.

~~~java
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.util.Arrays;
import java.util.concurrent.atomic.AtomicLong;
import java.util.concurrent.atomic.LongAdder;
import javax.crypto.AEADBadTagException;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

public final class KeyUsageCountDemo {
    private static final SecureRandom RNG = new SecureRandom();
    private static final int NONCE_BYTES = 12;
    private static final int TAG_BITS = 128;

    record CipherPacket(
        String keyVersion,
        byte[] nonce,
        byte[] ciphertextAndTag
    ) {}

    static final class ManagedDek {
        private final String immutableVersion;
        private final SecretKey key;
        private final byte[] prefix = new byte[4];
        private final long maxReservations;

        // Atomic within one JVM only. Not durable across restarts.
        private final AtomicLong nextSlot = new AtomicLong();
        private final LongAdder encryptAttempts = new LongAdder();
        private final LongAdder encryptCompleted = new LongAdder();
        private final LongAdder encryptDenied = new LongAdder();
        private final LongAdder decryptAttempts = new LongAdder();
        private final LongAdder decryptCompleted = new LongAdder();

        ManagedDek(
            String immutableVersion,
            SecretKey key,
            long maxReservations
        ) {
            if (immutableVersion == null
                    || immutableVersion.isBlank()
                    || key == null
                    || maxReservations <= 0) {
                throw new IllegalArgumentException(
                    "Invalid key usage policy");
            }
            this.immutableVersion = immutableVersion;
            this.key = key;
            this.maxReservations = maxReservations;

            // Demo: a single instance owns the fresh DEK.
            // Production: prefix must be uniquely allocated under
            // the same key material across all writers/restarts.
            RNG.nextBytes(prefix);
        }

        private long reserveSlot() {
            for (;;) {
                long current = nextSlot.get();
                if (current >= maxReservations) {
                    encryptDenied.increment();
                    throw new IllegalStateException(
                        "Encryption usage limit reached");
                }
                // CAS prevents two threads from claiming the same slot in-JVM.
                if (nextSlot.compareAndSet(current, current + 1)) {
                    return current;
                }
            }
        }

        private byte[] nonceFor(long slot) {
            byte[] iv = new byte[NONCE_BYTES];
            ByteBuffer.wrap(iv)
                .put(prefix)
                .putLong(slot);
            return iv;
        }

        CipherPacket encrypt(
            byte[] plaintext,
            byte[] aad
        ) throws GeneralSecurityException {
            if (plaintext == null || aad == null) {
                throw new IllegalArgumentException(
                    "Inputs are required");
            }

            encryptAttempts.increment();
            long slot = reserveSlot(); // Burn slot on later failure.
            byte[] iv = nonceFor(slot);

            Cipher cipher = Cipher.getInstance(
                "AES/GCM/NoPadding");
            cipher.init(
                Cipher.ENCRYPT_MODE, key,
                new GCMParameterSpec(TAG_BITS, iv));
            cipher.updateAAD(aad);
            byte[] output = cipher.doFinal(plaintext);
            encryptCompleted.increment();

            return new CipherPacket(immutableVersion, iv, output);
        }

        byte[] decrypt(
            CipherPacket packet,
            byte[] expectedAad
        ) throws GeneralSecurityException {
            decryptAttempts.increment();
            if (packet == null || expectedAad == null
                    || !immutableVersion.equals(packet.keyVersion())
                    || packet.nonce() == null
                    || packet.nonce().length != NONCE_BYTES) {
                throw new SecurityException(
                    "Untrusted envelope/key version");
            }

            Cipher cipher = Cipher.getInstance(
                "AES/GCM/NoPadding");
            cipher.init(
                Cipher.DECRYPT_MODE, key,
                new GCMParameterSpec(TAG_BITS, packet.nonce()));
            cipher.updateAAD(expectedAad);
            byte[] plaintext = cipher.doFinal(
                packet.ciphertextAndTag());

            decryptCompleted.increment();
            return plaintext;
        }

        void showSafeMetrics() {
            System.out.println(
                "Encrypt reserved: " + nextSlot.get());
            System.out.println(
                "Encrypt attempted: " + encryptAttempts.sum());
            System.out.println(
                "Encrypt completed: " + encryptCompleted.sum());
            System.out.println(
                "Encrypt denied: " + encryptDenied.sum());
            System.out.println(
                "Decrypt attempted: " + decryptAttempts.sum());
            System.out.println(
                "Decrypt completed: " + decryptCompleted.sum());
        }
    }

    public static void main(String[] args) throws Exception {
        KeyGenerator generator =
            KeyGenerator.getInstance("AES");
        generator.init(256, RNG);
        SecretKey dek = generator.generateKey();

        // Demo policy: at most 3 new AES-GCM encryptions.
        ManagedDek managed =
            new ManagedDek("billing-dek-version-1", dek, 3);

        byte[] aad = "tenant-A|invoice-154|schema-v1"
            .getBytes(StandardCharsets.UTF_8);
        byte[] message = "non-sensitive-demo-payload"
            .getBytes(StandardCharsets.UTF_8);

        CipherPacket a = managed.encrypt(message, aad);
        managed.encrypt(message, aad);
        managed.encrypt(message, aad);

        // AES Encrypt #4 is rejected before generating IV/output.
        try {
            managed.encrypt(message, aad);
            throw new AssertionError("Limit was not enforced");
        } catch (IllegalStateException expected) {
            System.out.println(
                "Fourth Encrypt: REJECTED_BY_USAGE_LIMIT");
        }

        // Old ciphertext can still Decrypt after hard stop
        // if policy permits legacy Decrypt.
        byte[] recovered = managed.decrypt(a, aad);
        if (!MessageDigest.isEqual(message, recovered)) {
            throw new AssertionError("Decryption mismatch");
        }
        System.out.println("Legacy Decrypt: PASS");

        // Wrong AAD must be rejected by AEAD; never return plaintext.
        byte[] wrongAad = "tenant-B|invoice-154|schema-v1"
            .getBytes(StandardCharsets.UTF_8);
        try {
            managed.decrypt(a, wrongAad);
            throw new AssertionError("Wrong AAD was accepted");
        } catch (AEADBadTagException expected) {
            System.out.println("Wrong AAD: REJECTED");
        }

        managed.showSafeMetrics();
        // Never print raw AES key or customer plaintext.
    }
}
~~~

Expected output:

~~~text
Fourth Encrypt: REJECTED_BY_USAGE_LIMIT
Legacy Decrypt: PASS
Wrong AAD: REJECTED
Encrypt reserved: 3
Encrypt attempted: 4
Encrypt completed: 3
Encrypt denied: 1
Decrypt attempted: 2
Decrypt completed: 1
~~~

### 14.2. Principles illustrated

1. **Key version** binds to the DEK rather than a mutable alias.
2. **Encrypt slots are reserved prior to running AES-GCM** via in-JVM CAS.
3. The **hard limit** permits only three slots; the fourth fails.
4. **Each slot gets a distinct nonce:** 4-byte prefix plus 8-byte counter.
5. **No slot recycling** when failures occur after reservation.
6. **Separate Encrypt/Decrypt counts:** a hard stop on new Encrypts does not block reading old data.
7. **Attempted/completed/denied counts stay separate:** rejected attempts do not increment completed.
8. **Data AAD** is checked on Decrypt; wrong tenant context causes tag failure.
9. **Output contains metrics only**, never raw DEK/nonce prefix secrets, private keys, or production data.
10. **Crypto execution does not depend on dashboards**: admission sits directly on the Encrypt path.

### 14.3. What the example does NOT prove

- **No distributed/global nonce manager:** a random 4-byte prefix does not strictly guarantee uniqueness across multiple JVMs sharing raw key material.
- **No persistence across restarts/restores:** `AtomicLong` and prefix lose state. Since the demo generates a fresh DEK every run, it does not handle old-key recovery. Production **must never restart and reuse an old DEK with counter=0**.
- **No real KMS/HSM:** local AES `SecretKey` resides in the JVM without KEK/DEK wrapping, IAM, grants, or attestation.
- **No cryptographic proof of RNG entropy**, nor proof that this nonce construction fits every traffic profile.
- **No per-message size/byte caps** beyond Encrypt count; GCM needs volume bounds as well.
- **No concurrency test suite**; CAS is safe inside one JVM yet cannot stop other code paths using the raw key.
- **No tenant authorization**: real systems must build trusted AAD from authenticated resource identities.
- **No array-immutability protection:** the record holds raw `byte[]`, requiring defensive copying and serialization checks in production.
- **No DEK cache management, heap dump protection, log-leak prevention, or secure deletion**.
- **No immutable audit store or independent readback**; `LongAdder` metrics are process-local only.
- **No rotation/rewrap/re-encrypt/backup** or compromise handling.
- **No compliance with any specific GCM usage bound**: `budget=3` only demonstrates hard-stop logic.

**Never ship this Java prototype straight into production as a crypto service.** The essence is **reserving before operation, never reissuing IVs, and distinguishing metrics**, while implementing distributed/lifecycle guarantees in real infrastructure.

## 15. Rotation upon reaching the usage budget

~~~mermaid
flowchart LR
    A["Key v1 ACTIVE_FOR_ENCRYPT"] --> T{"Time/count/incident trigger?"}
    T -->|Near soft limit| PRE["Preprovision & validate v2"]
    PRE --> IAM["IAM + key registry + owner approval"]
    IAM --> SWITCH["Switch new writes to v2"]
    SWITCH --> RET["v1 legacy Decrypt/Unwrap only"]
    RET --> DEP["Dependency inventory + backup/restore"]
    DEP --> END["Retire/destroy v1 when safe"]
    T -->|Hard limit or compromise| STOP["Fail closed new v1 Encrypt"]
    STOP --> PRE
~~~

### 15.1. Do not reset counters when rotating aliases

When an active alias switches v1→v2, **v1's counter stays untouched**; v2 starts with fresh material and a fresh policy budget. Writers must resolve exact versions; if a pod still encrypts with v1 post-cutover, the system must detect and reject it once v1 leaves its allowed state.

### 15.2. KEK rewrap vs. DEK re-encrypt

- **Rotate KEK / rewrap:** re-wraps the **same DEK** under a new KEK; data ciphertext can stay unchanged. **DEK usage count does not reset** because the DEK material is unchanged.
- **Rotate DEK / re-encrypt:** generates a new DEK and re-encrypts data with fresh nonces/tags; this introduces fresh material with its own data-encryption usage budget.
- **Rotate signing key:** new private signer version; trust distribution and historical artifact verification are managed separately.
- **KDF root rotation:** can impact many derived keys and datasets; requires a dependency graph.

**Never treat KEK rewrap as a cure for an exhausted DEK Encrypt budget or nonce collision.**

### 15.3. Retain decrypt-only after halting Encrypt

Key v1 reaching its usage budget **for new Encrypts** may still be required to Decrypt old ciphertexts per policy. Stopping Encrypt does not mean **immediate `DestroyKey`**. Before destruction, audit wrapped DEKs, backups, data retention, signatures/trust, and restore tests.

### 15.4. When compromise is suspected

If a raw DEK leaked or nonce reuse occurred, switching the alias to a new key **does not remediate previously exposed ciphertexts**. Consider **re-encrypting under a fresh DEK** and investigating data exposure. If a KEK leaked, rewrapping current DEKs does not erase **old wrapped DEKs** an attacker already copied.

If IAM/credentials were compromised without proven raw-key exposure, assess **KMS operations, unwrapped plaintext DEKs, data impact, and grants** before choosing remediation. Never simply "raise the usage limit" to silence alerts.

## 16. Investigating count anomalies with audits

### 16.1. Signals worth alerting on

- Encrypt slots climbing faster than expected or out of proportion to business activity.
- Sudden spikes in Sign/GenerateMac from unapproved workloads.
- Multi-tenant Decrypt/Unwrap from an unusual principal.
- Rising VerifyMac failures or GCM tag failures.
- Key v1 still used for Encrypt after rotation/cutover.
- Usage observed on a **DISABLED/REVOKED** key in local caches or external copies.
- Counter rollback after restore or out-of-order timestamps.
- Multiple regions sharing one raw key while reporting isolated local counts.
- Widening KMS grants alongside usage from new principals.
- "Successful Encrypts" exceeding "reserved slots" in the same scope—pointing to bypass or measurement mismatch.
- Nonce reservation rates outpacing budget before monitoring alerts fire.
- Decommissioned services still generating DEK usage.
- Recovery/break-glass keys used outside approved windows.

### 16.2. Do not jump to conclusions from a single spike

For example, a legitimate re-encryption job generates many Encrypts quickly. Inspect:

- Ticket/approval and workstream.
- Principal, environment, tenant, key ID/version.
- Operation type, attempted/successful counts, and data volume.
- KMS/HSM audits and application request IDs.
- Recent policy/alias/grant changes near the spike.
- Key inventory/counter scope and evidence consistency.

If abuse appears likely, engage **incident response** without waiting for full business confirmation.

### 16.3. Never declare compliance from an incomplete-scope dashboard

For example, measuring only the production KMS account while the DEK is also exported into offline batch workers. The honest conclusion is **INSUFFICIENT_EVIDENCE** for global material usage, not "within threshold."

For credible hard bounds, require **non-bypassable paths, global reservation invariants, and evidence covering every place the material is used**.
## 17. Scenario A: two pods share an AES key, counters collide after restart

### 17.1. Context

A team deploys BillingService on two pods, A and B. Both retrieve the same DEK-v4 from KMS and compute AES-GCM nonces as:

~~~text
IV = fixed-prefix || local-counter
local-counter starts at 0 on process start
~~~

At startup, both pod A and pod B begin at counter=0. With identical prefixes, both can Encrypt distinct plaintexts under **the same `(DEK-v4, IV)`**.

~~~mermaid
sequenceDiagram
    participant A as Pod A
    participant B as Pod B
    participant K as Shared AES-GCM DEK-v4
    participant S as Storage / Metrics
    A->>K: Encrypt(invoice-1), nonce=P||0
    B->>K: Encrypt(invoice-2), nonce=P||0
    K-->>A: ciphertext-A, tag-A
    K-->>B: ciphertext-B, tag-B
    A->>S: usage_A=1
    B->>S: usage_B=1
    Note over S: Total usage=2 yet nonce reuse already happened
~~~

### 17.2. Why didn't counts catch it in time?

The dashboard accurately totals **2 Encrypts** without knowing both used **the same nonce**. Summing independent counters is only **post-event visibility**, offering zero protection for IV uniqueness.

When each pod maintains its own counter, the cluster has no uniqueness guarantee. Worse, after a crash/rollback, a pod can **replay previously issued slot ranges**.

### 17.3. Remediation

1. Halt new Encrypts under DEK-v4 and isolate the IV-allocation root cause.
2. Gather evidence on key version, nonce allocation paths, and created ciphertexts/objects.
3. Determine whether `(key, nonce)` collisions occurred; if so, trigger security incident assessment.
4. Provision **DEK-v5** under updated policy and cut over new writes to fresh material.
5. Assess affected data; consider re-encrypting under the new DEK and preserve audit records.
6. Deploy a durable global allocator or per-object DEKs (or verified disjoint prefix domains).
7. Test concurrency, rolling restarts, crashes, retries, multi-region setups, and backup restores.
8. Resume only with proof of nonce uniqueness across the entire key material domain.

**Never "fix" this by resetting counters or swapping the KEK wrapping DEK-v4.** Raw DEK-v4 already suffered colliding IVs.

## 18. Scenario B: KMS dashboard shows low calls, data plane uses millions

### 18.1. Context

PaymentService calls KMS `GenerateDataKey` for a DEK and wrapped DEK, then Encrypts a large batch using in-JVM caching.

Daily numbers:

~~~text
KMS GenerateDataKey/Unwrap calls = 800
Application AES-GCM Encrypt = 2,400,000
Business payment objects created = 2,350,000
Some Encrypts were retries or temporary outputs
~~~

**800 is not the number of AES-GCM data Encrypts.** Nor do 2.35M business objects equal 2.4M crypto operations.

### 18.2. Common mistake

Security treats KMS metrics as cryptographic usage and assumes every DEK is lightly used. In reality:

- One DEK may be reused across huge batches.
- Local AES Encrypts run across dozens of pods lacking a shared nonce allocator.
- KMS logs record only key protection/unwrap events.
- Caching cuts Unwraps while extending plaintext DEK residence in RAM.
- Disabling a KMS key still leaves cached DEKs encrypting new data outside KMS visibility.

### 18.3. Proper measurement design

- Counter for **KMS KEK operations** by key ID and principal.
- Counter for **DEK Encrypt invocations/nonce reservations** directly at the data plane.
- Bind each DEK to an immutable version and scope, not just a KMS alias.
- Track processed bytes, failed/denied operations, and cache lifetimes.
- Define **key-usage policies** per DEK granularity/nonce profile.
- Reconcile business objects for anomaly detection without substituting them for crypto counts.
- Upon key compromise, assess both **KMS calls and cached plaintext DEKs**.

## 19. Scenario C: signing key jumps suddenly from 50 to 50,000 Sign calls

### 19.1. Context

An HSM holds the release pipeline's private signing key. Normally the service signs a few dozen manifests daily. After a permission misconfiguration, a debug role gains permission to call `Sign` without release approval.

Monitoring flags:

~~~text
key = release-signing-v3
operation = SIGN
baseline = ~50/day
observed = ~50,000/day
caller = unexpected-debug-role
~~~

### 19.2. What the count means

The Sign surge is an **indicator of compromise or misuse**, though count alone does not identify which messages were unauthorized. In many protocols, valid Ed25519 signatures are produced for each request even without business approval.

Check:

- Payloads/purposes/issuers of the anomalous signatures.
- Principal/role assumptions and Sign permission paths.
- HSM Sign audit events vs. approved release tickets.
- Whether signatures were published externally.
- Whether trust registries/certificates/public keys were modified.
- Whether the key was used after being **retired or revoked**.

### 19.3. Response

On signs of misuse, **do not wait to hit a usage threshold**; trigger incident response, shut off unauthorized Sign permissions, preserve evidence, and review signed artifacts. If needed, provision a new signer version and execute **trust rollover/revocation**. Never rationalize "Sign count hasn't hit the AES-GCM limit yet": those limits are completely unrelated.

## 20. Scenario D: database restore rolls back the counter

### 20.1. Context

A service shares one AES-GCM DEK and stores `nextCounter` in a database. At 10:00, the counter reaches 100,000; at 10:05 the DB crashes and restores a 09:00 snapshot holding counter 90,000.

Ciphertexts produced between 09:00 and 10:00 still have copies elsewhere. If the service resumes from 90,000, it can **reissue previously used IVs**.

### 20.2. Why is this a cryptographic incident?

Usage ledger rollbacks are dangerous **even if the primary ciphertext table also rolled back**: attackers, replicas, backups, or downstream consumers may hold earlier ciphertexts. Key/IV reuse cannot be excused by "the old row is gone from the main DB."

### 20.3. Preventative design

- Maintain nonce allocators on **durable, rollback-resistant monotonic state** separated from revertible snapshots.
- During recovery, ensure high-watermarks are **at least as high as any slot ever allocated**.
- When the high-watermark cannot be proven, fail closed and **switch to fresh key material**.
- Never decrement counters based on surviving object counts.
- Account for ranges preallocated to workers prior to the outage.
- Test regional failover, DR restores, and data consistency in regular drills.

**Usage count is security state, not an ordinary data row safe to roll back like a cache.**

## 21. Scenario E: rotating KEK and mistakenly thinking the DEK gets a fresh budget

### 21.1. Context

An envelope encryption system runs:

~~~text
DEK-7 encrypts 600,000 records
KEK-v1 wraps DEK-7

Rotation:
KEK-v2 replaces KEK-v1
DEK-7 is rewrapped, raw DEK bytes do not change
~~~

A team resets `encryptCount(DEK-7)=0` because the wrapped DEK now references the new KEK version.

### 21.2. Where is the flaw?

**Rewrapping replaces the DEK's wrapper, not the DEK key material itself.** All prior AES-GCM Encrypt history under DEK-7 still exists. Resetting counts/nonce sequences introduces grave risks of repeated IVs and exceeded usage bounds.

### 21.3. Correct rules

- Encrypt counters bind to **DEK material version**, never current KEK.
- Wrap/Unwrap counters bind to **KEK material/version**.
- Rewrap changes only the wrapped blob/KEK reference—**never data ciphertexts** and never resets DEK counts.
- To get a fresh DEK, **generate a brand-new DEK** and re-encrypt corresponding data per policy.
- Old KEKs may still be needed to Unwrap older backups; never destroy before dependency/restore checks.

### 21.4. Connecting to recovery

When a DEK/KEK hits its cryptoperiod or usage budget, never delete keys just to make a dashboard look "green." Account for wrapped DEKs, data ciphertexts, nonces/tags/AAD, key versions, backups, retention, and restore permissions.

## 22. Operational workflow when counts near thresholds or show anomalies

~~~mermaid
flowchart TD
    OBS["Usage telemetry / reservation budget"] --> G{"Trigger type?"}
    G -->|"Soft threshold"| PRE["Plan new key + notify owner"]
    G -->|"Hard limit"| STOP["Reject new operations on old key"]
    G -->|"Nonce reuse / compromise"| INC["Incident response + containment"]
    PRE --> TEST["Create/validate new key in KMS/HSM"]
    TEST --> IAM["Approve IAM + update key registry"]
    IAM --> SWITCH["Switch new Encrypt/Sign to new material"]
    STOP --> SWITCH
    SWITCH --> HIST["Keep controlled legacy Decrypt/Verify"]
    HIST --> REST["Dependency inventory + backup restore"]
    REST --> CLOSE["Retirement only after approval"]
    INC --> ASSESS["Assess exposed DEKs/data/signatures"]
    ASSESS --> REM["Rekey / re-encrypt / trust rotation as needed"]
    REM --> TEST
~~~

### 22.1. Before exhausting the budget

1. Verify counter scope, identity, and algorithm accuracy.
2. Reconcile logs against reservations across all writers and regions.
3. Estimate consumption velocity and remaining time.
4. Provision and validate the new key version, checking owner/custodian.
5. Apply least-privilege IAM operations and prepare cutover.
6. Throttle traffic/volume if business policy allows without weakening security.
7. Mark the old key **decrypt-only** and verify against real ciphertexts within approved scope.
8. Record audits, changes, approvals, and rollback plans.

### 22.2. When the hard limit hits

- **Reject new Encrypts** under that key prior to crypto rather than bumping the threshold.
- Confirm no service has bypass paths.
- Never fall back to default/hardcoded keys or plaintext.
- Once the new key is ready, route new writes to the exact new version.
- Existing in-flight reservations may need draining/cancellation per design; never refund uncertain slots.
- Retain legacy Decrypt per policy/cryptoperiod to read historical data.

### 22.3. When nonce collision or usage abuse is detected

- If nonce reuse/raw key compromise is suspected, stop Encrypting with the key and launch incident response.
- Gather logs, IV allocation evidence, key IDs, material versions, affected objects, and producer instances.
- Separate **key usage compromise, key material compromise, and data compromise**.
- For leaked raw DEKs or dangerous nonce reuse, evaluate **DEK replacement + re-encryption**, not just KEK rotation.
- For leaked signing keys or abused signer APIs, assess artifacts, key revocation, and trust distribution.
- If there is only a telemetry gap, record **INSUFFICIENT_EVIDENCE** rather than declaring a nonce collision unproven.

### 22.4. Runbook when the counter source is unavailable

If the allocator is down or inconsistent:

1. Never issue new IVs without proving uniqueness.
2. Never use an estimated dashboard counter as a hard-stop authority.
3. Fail over to a durable source with verified consistency.
4. If the old source rolled back or is uncertain, switch to **new key material** under an approved emergency workflow where appropriate.
5. Audit the outage, old key state, authorized operators, and key versions.
6. Before resuming, verify all producers agree on the new state.

## 23. Common anti-patterns

| Anti-pattern | Consequence | Remedy |
|---|---|---|
| **Counting KMS APIs only, ignoring local AES** | Blind to true DEK usage | Instrument both data plane and KMS |
| **One count across all operations** | Wrong limits per algorithm | Separate by operation and mode |
| **Counting by alias instead of key version** | Old key counters reset on alias swap | Immutable material identity |
| **Resetting counts on restart** | IV reuse | Durable monotonic state |
| **Per-pod counters with shared nonce prefix** | `(key, IV)` collisions | Disjoint IV domains / global allocator |
| **Counting post-Encrypt then enforcing hard limit** | Races, over-budget execution | Reserve atomically before primitive |
| **Refunding nonces on timeouts** | IVs may be reissued | Burn uncertain slots |
| **Using idempotency request IDs directly as IVs** | IV collisions or cross-key confusion | Approved dedicated nonce construction |
| **Trusting random nonces without bounds** | Collision risk grows with volume | Approved bounds/monitoring & per-key strategy |
| **One DEK across all tenants** | Wide blast radius, complex nonce coordination | Scope DEKs per threat model |
| **Rewrapping KEK then resetting DEK Encrypt count** | Corrupted cryptographic history | Separate DEK and KEK counters |
| **Using business object counts as Encrypt counts** | Misses retries and migrations | Measure actual crypto operations |
| **Counting successful Encrypts only** | Misses reserved slots potentially used | Separate reserve/attempt/success |
| **Ignoring byte/block counts** | Large payloads breach volume policies | Track exact algorithm/policy units |
| **Counting Verify toward Sign** | Obscures actual private key usage | Separate Verify and Sign |
| **Counting Derive calls as distinct subkeys** | Wrong blast radius / root usage view | Context/subkey registry |
| **Setting an API rate limit and calling it a crypto bound** | Keys can be overused over time | Dedicated lifetime budgets |
| **Bumping limits to bypass hard stops** | Violates security profiles | Rotate key material |
| **Assuming KMS Disable stops cached DEKs** | Local keys continue running | Cache invalidation + data-plane controls |
| **Skipping IAM review because usage count is low** | Excess privileges linger | Independent access reviews |
| **Ignoring imported/replicated copies** | Usage/nonce namespaces artificially split | Logical material family tracking |
| **Backup restore reverting both key and old counter** | Historical nonce reuse | Anti-rollback recovery |
| **Trusting metrics lacking scope/provenance** | False PASS when regions are missing | Evidence coverage labels |
| **Logging raw keys to debug counters** | Turns audits into key leaks | Metadata-only evidence |
| **Deleting keys immediately on limit hit** | Breaks old data Decrypt/restore | Lifecycle/dependency review |

## 24. Checklist for designing key usage counts

### Definition and classification

1. Are key classes defined (DEK, KEK, signing, HMAC, root, agreement)?
2. Are algorithm/mode, key size, IV/tag profiles, and purposes defined?
3. Are counters tied to immutable key material/versions rather than aliases?
4. Are Encrypt/Decrypt/Wrap/Unwrap/Sign/Verify/Derive operations tracked separately?
5. Are attempts, reservations, completed, and denied counts tracked distinctly?
6. Is the same raw key material tracked across all imports and replicas?
7. Are source, timestamp, scope, policy version, and evidence quality recorded?
8. Are KMS billing counts never substituted for local AES Encrypt counts?
9. Are business successes, API requests, and crypto invocations distinguished?
10. Are processed bytes/blocks and message sizes tracked where required?

### Nonces and atomic reservation

11. Is there a nonce uniqueness invariant per AES-GCM key?
12. Does IV construction conform to approved profiles/standards/providers?
13. Do random IVs enforce usage bounds rather than trusting low probability indefinitely?
14. Do deterministic IVs use non-rollback counters and non-overlapping domain IDs?
15. Is **atomic reservation before Encrypt** enforced?
16. Is there a hard stop when a slot cannot be reserved?
17. Are counter wrap-around and integer overflow prevented?
18. Are failed/timed-out slots withheld from reissue when outcomes are ambiguous?
19. Do multi-JVM/pod/region setups share a reliable global allocator or disjoint IV domains?
20. Do restarts, failovers, and backup restores avoid reissuing slots?
21. Are preallocated ranges handled cleanly upon worker crashes?
22. Are there zero crypto paths bypassing the allocator for the same raw key?

### Lifecycle, IAM, and KMS/HSM

23. Do usage budgets reflect algorithm, key purpose, message bounds, and threat model?
24. Do soft alerts fire early enough to deploy fresh keys?
25. Are hard bounds enforced independently of dashboards/alerts?
26. Are time-based, count-based, and event-based triggers tracked separately?
27. Are new writes routed to fresh material once a key exhausts its Encrypt budget?
28. Can old keys still perform historical Decrypt/Verify per policy when needed?
29. Does KEK rewrap leave DEK Encrypt counters un-reset?
30. Upon DEK leaks/nonce reuse, is re-encryption evaluated?
31. Does least-privilege IAM constrain principal-key-operation-context?
32. Is SoD enforced over `CreateGrant`/`ChangePolicy` and usage budget edits?
33. Are custodian, owner, reviewer, and auditor duties clearly assigned?
34. Are KMS/HSM API counts and local DEK counts separated?
35. Do cached DEKs enforce TTL/invalidation and account for KMS permission revocation?
36. Does key registry track version, cryptoperiod, nonce profile, and counter scope?
37. Are KEKs/DEKs protected against destruction while backups depend on them?
38. Are restore tests verified with exact key versions and ciphertext metadata?

### Auditing, monitoring, and verification

39. Are reservations, attempts, completed, and denied metrics tracked separately?
40. Are failed tag/Decrypt/Verify anomalies monitored?
41. Are alerts active for unusual Sign/Unwrap/Derive per identity?
42. Do audits omit raw keys, tokens, and sensitive plaintext?
43. Is evidence integrity, scope, and retention protected?
44. Are counter mismatches and unexpected rollbacks checked?
45. Do dashboards clearly surface incomplete coverage rather than defaulting to PASS?
46. Are runbooks ready for allocator outages or hard-limit stops?
47. Are concurrency, restart, failover, and nonce-collision tests scheduled?
48. Do incident procedures cover key compromise and nonce reuse?
49. Are throughput/usage velocity and time-to-exhaustion monitored?
50. Is independent review required before increasing budgets or altering policies?

## 25. Self-check questions

**Question 1.** What is key usage count, and why is `usageCount=10000` alone insufficient?

**Answer:** It measures defined operations against a key. Decisions require **key/version, algorithm, operation, attempted/reserved/completed semantics, scope, timeframe, and source**.

**Question 2.** KMS records 500 Unwraps while the app runs 100,000 AES-GCM Encrypts under that DEK. Which number directly governs the DEK's nonce usage?

**Answer:** **The 100,000 AES-GCM Encrypts/nonce reservations under the DEK.** KMS Unwraps reflect KEK usage to obtain the DEK, not local Encrypt counts.

**Question 3.** Why doesn't an `AtomicLong` inside each pod guarantee unique nonces?

**Answer:** It is atomic **only within one JVM**. Multiple pods can share prefixes/counters or roll back on restart. Global reservations or unique IV domains per key are required.

**Question 4.** Can a nonce slot be refunded if Encrypt times out?

**Answer:** Never unless you can prove the operation never ran; the slot may already have been used. **Burning the slot** is conservatively safer than risking IV reuse, even if reserved > completed.

**Question 5.** A key has a one-year cryptoperiod, yet hits its usage limit after three months. May it keep Encrypting?

**Answer:** No, if policy/cryptographic bounds mandate a hard stop. Switch to **new material**; time deadlines never override count bounds.

**Question 6.** DEK-v1 is rewrapped under KEK-v2. Does the DEK usage count reset?

**Answer:** **No.** DEK bytes stay identical, so cryptographic Encrypt history stays intact. KEK Wrap/Unwrap counts track KEK versions separately.

**Question 7.** Does performing many Decrypts consume AES-GCM Encrypt nonce budget?

**Answer:** No. Decrypt consumes the IV saved with the ciphertext, though attempts and tag failures still require tracking for misuse detection and risk assessment.

**Question 8.** Does the number of stored business objects equal the number of AES Encrypts?

**Answer:** Not always. One object may be encrypted repeatedly due to retries, backups, or re-encryption migrations; conversely, one batch operation may wrap multiple objects.

**Question 9.** When the same raw AES key is imported into two regions, can each region maintain an independent budget?

**Answer:** **They cannot be treated as two independent key materials.** Cryptographic usage/nonce uniqueness must span everywhere that raw material runs.

**Question 10.** Why is there no universal usage threshold across AES-GCM, Ed25519, HMAC, and HKDF?

**Answer:** Primitives carry **different security bounds, nonce/randomness assumptions, message-length constraints, and usage semantics**. Limits depend on algorithm/profile/threat model, not mere request volume.

**Question 11.** Why doesn't an Ed25519 Sign count equal its Verify count?

**Answer:** **Sign** uses the private signing key to create signatures; **Verify** can run millions of times using the public key without touching the private key again.

**Question 12.** Does counting ECDSA Sign calls prove ECDSA nonces are safe?

**Answer:** No. Faulty nonce generation or reuse can expose the private key even at tiny counts. Provider/implementation correctness and exact signing profiles are essential.

**Question 13.** Does calling HKDF 100 times guarantee 100 distinct subkeys?

**Answer:** No. Identical input/salt/info produce identical derived keys. Count **distinct derivation contexts/subkeys** when separation is the goal.

**Question 14.** Why might a 95% soft alert arrive too late?

**Answer:** Under rapid consumption, provisioning a new key, updating IAM, switching writers, and testing restores can take longer than the remaining headroom. Track time-to-exhaustion and alert earlier.

**Question 15.** If a DB restore rolls back a counter, can you grab the dashboard value plus a buffer and keep going?

**Answer:** Not without proving the true high-watermark and uniqueness. **Fail closed**, recover an allocator with strict guarantees, or cut over to **new key material**.

**Question 16.** Does a non-exportable KMS key prevent attackers from abusing Unwrap permissions?

**Answer:** No. APIs can still return plaintext DEKs per contract; IAM, monitoring, business authorization, and auditing remain indispensable.

**Question 17.** A workload has Sign permission yet low usage count; does it still need an access review?

**Answer:** Yes. Unused permissions remain exposed. Even one unauthorized signature can carry massive impact; usage counts and access reviews complement each other.

**Question 18.** When an Encrypt hard limit is reached, should the key be destroyed immediately?

**Answer:** Not by default. The key may still be needed to **Decrypt historical ciphertexts/backups**. Block new Encrypts, move writers to a new key, and audit dependencies before destruction.

**Question 19.** Why shouldn't you reset v1's counter to 0 after rotating an alias to v2 and later switching back to v1?

**Answer:** v1 material retains its prior nonce/Encrypt history. Resetting risks **IV reuse** or bound violations; fresh budgets belong solely to fresh key material/versions under approved profiles.

**Question 20.** What makes a key usage counting program trustworthy?

**Answer:** It pins **material/version/operation**, enforces a **collision-free, rollback-resistant admission/nonce allocator**, tracks attempts/reservations/successes, covers all writers, protects IAM and audits, aligns thresholds with profiles, maintains rotation/recovery runbooks, and responds immediately to compromises.

## 26. Conclusion

**Key usage count is more than an API call tally.** It is a control showing how a **key material/version** has been used, whether it still complies with algorithmic bounds and cryptoperiods, whether abuse is underway, and when operations must shift to fresh keys.

For **AES-GCM**, what matters is not only total Encrypts but **never repeating a nonce under the same key**, backed by **atomic reservations and cross-instance/region/restart guarantees**. KMS may track **KEK Wrap/Unwrap** counts while **DEK Encrypts** execute inside applications; measure at the right layer. **Digital signatures, HMAC, HKDF, and key agreement** each need distinct counters and policies.

In Java, **`AtomicLong`/`LongAdder`** can illustrate counting and fail-closed limits inside **one process**, whereas production systems demand **durable, rollback-resistant distributed allocators or fine key granularity, IAM/KMS/HSM controls, key inventories, audits, and rotation/recovery**. Never erase cryptographic history via alias swaps, KEK rewraps, or dashboard edits.

**Counters provide security value only when tied to exact key material, exact operations, verifiable coverage, and hard enforcement before cryptographic operations run.**
