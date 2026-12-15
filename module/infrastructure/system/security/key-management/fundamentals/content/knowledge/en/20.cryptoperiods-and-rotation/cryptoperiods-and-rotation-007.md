# Write with New Key

## 1. What Does "Write with New Key" Mean?

**Write with new key** is an operational rule of **key rotation**: after the transition point (*cutover*), operations **creating new cryptographic data** must use the **key or key version approved for originator use**, while the old key is retained **solely for reading/verifying historical data** as policy requires.

In data-encryption systems, `write` commonly includes:

- Encrypting a new record, object, file, or message.
- Re-encrypting data with a **new DEK** during a migration campaign.
- Creating a **wrapped DEK** under a new KEK, if policy is rotating the KEK.
- Emitting a newly key-encrypted object into a queue or storage.
- Creating new signatures/MACs/tokens using the active signer/MAC key — analogous in new-use rules though differing in operations and historical validation.

If an application moved from `kek:v4` to `kek:v5`, **every writer permitted to run after cutover must stop new Wrap/Encrypt operations under v4**. However, backups, ciphertexts, or wrapped DEKs created before cutover may still need v4 for `Unwrap/Decrypt`. **Do not automatically destroy v4**, and never rewrite the key ID inside envelopes pretending migration occurred.

This lesson belongs to the **Cryptoperiods and rotation** chapter of module `SECURITY_KEY_MANAGEMENT_FUNDAMENTALS`. The module's goal is understanding the key lifecycle from **generation, distribution, storage, usage, and rotation to revocation and destruction**, connecting symmetric/asymmetric cryptography, digital signatures, KMS/HSM, envelope encryption, IAM, and auditing. Within that lifecycle, "write with new key" sits at the **boundary between authority to create new data and authority to read historical data**.

### 1.1. Opening Scenario

A SaaS platform stores invoices using envelope encryption:

```text
Before cutover:
  Invoice A -> DEK_A -> wrapped under KEK v4
  Invoice B -> DEK_B -> wrapped under KEK v4

At cutover:
  New-use alias/policy: v4 -> v5
  KEK v4: DECRYPT_ONLY for historical wrapped DEKs
  KEK v5: ACTIVE_FOR_NEW_USE

After cutover:
  Invoice C -> DEK_C -> wrapped under KEK v5
  Invoice D -> DEK_D -> wrapped under KEK v5

Reader:
  A, B -> v4 (if retention/policy permits)
  C, D -> v5
```

This is the standard model: **new writes use new key; historical reads use exact recorded key**. A writer that "forgot to update" and still creates Invoice E under v4 is a **rotation violation**, even if the data still decrypts.

### 1.2. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **cryptoperiod**, **originator-usage period**, and **recipient-usage period**.
2. Identify the "new key" across three levels: **DEK**, **KEK/application key resource**, and **provider-managed internal key material**.
3. Design a **write path using only the active key** and a read path resolving the envelope's exact version—never blindly using `current` for historical decryption.
4. Execute cutover across **provision → read readiness → activate new write → observe → migrate → retire**.
5. Handle **distributed writers**, caches, queues, delayed jobs, race conditions, config drift, multi-region setups, and idempotent retries.
6. Use **trusted key registries, KMS/HSM, IAM, and business authorization** to enforce new-write policies.
7. Understand when to **rewrap DEKs** without re-encrypting payloads vs. when a **new DEK + re-encryption** is required.
8. Write a **Java 17** example demonstrating retired KEK v1, active KEK v2, new data using v2, and readers still opening v1.
9. Establish **audits, metrics, alerts, rollback/incident handling, and DR tests** proving cutover genuinely happened.
10. Apply test matrices/checklists so old keys are never destroyed while live/archive/backup dependencies remain.

## 2. Cryptoperiod: A Key Can Be "Blocked from New Writes" While Still "Readable for Old Data"

A **cryptoperiod** defines the interval a key may be used under a defined set of operations and policies. No single fixed day count fits all algorithms, tenants, and data classes.

Separate at least two phases:

- **Originator-usage period:** window allowed to create new cryptographic artifacts: `Encrypt`, `Wrap`, `Sign`, `GenerateMac`.
- **Recipient-usage period:** window allowed to process existing artifacts: `Decrypt`, `Unwrap`, `Verify` per trust/retention.

### 2.1. Usage Window Example

```text
Time -------------->
                     CUTOVER
KEK v4:   [ NEW WRAP ]|[ LEGACY UNWRAP ONLY .......... ]
KEK v5:                |[ NEW WRAP + APPROVED UNWRAP... ]

               Writer rule:
               t < cutover -> v4
               t >= cutover -> v5
```

This diagram is logical policy, not necessarily a native state across all KMSs. Some KMSs expose only `Enabled/Disabled/PendingDeletion`. In those cases, `DECRYPT_ONLY` must be **enforced via IAM/grants, a crypto broker, or distinct capabilities**—never add a YAML field and assume the provider blocks `Encrypt`.

### 2.2. Per-Operation Decision Table

| Policy State | New Encrypt/Wrap/Sign | Historical Decrypt/Unwrap/Verify | Meaning |
| --- | --- | --- | --- |
| `CREATED` / `PENDING_APPROVAL` | DENY | DENY, except approved tests | Not yet deployed |
| `ACTIVE_FOR_NEW_USE` | ALLOW per IAM/purpose | ALLOW per IAM/data policy | Active version |
| `DECRYPT_ONLY` / `VERIFY_ONLY` | **DENY** | ALLOW bounded by retention/trust | Preserves old data/signatures |
| `DISABLED` / `SUSPENDED` | DENY | Usually DENY at provider | Temporary isolation |
| `COMPROMISED` / `REVOKED_TRUST` | DENY | Separate decision per key type and incident | Never accepted by default |
| `PENDING_DESTRUCTION` | DENY | Per contract; usually restricted/blocked | Awaiting destruction |
| `DESTROYED` | DENY | DENY if material truly destroyed | No valid capability remains |

**Do not equate `Decrypt only` with "accept all old data"**: data still requires authorization, exact version matching, AEAD tag or signature/trust verification, and compliance with retention.

### 2.3. New Write vs. Automatic Rotation

Key rotation typically spans multiple actions:

1. **Create or activate new material.**
2. **Switch new producers to the new material.**
3. **Allow readers to decrypt both historical and new data.**
4. **Migrate/rewrap/re-encrypt old data** if policy requires.
5. **Retire/destroy** old material once dependencies clear.

**"Key rotated" does not automatically mean all historical ciphertexts were re-encrypted**, and "KMS auto-rotated" does not always mean applications see `keyVersion=v5` in the API.

## 3. Is "New Key" a New DEK, New KEK, or New Key Resource?

To implement properly, first identify **which exact key tier is rotating**.

| Scenario | What Does "New Key" Mean? | What Must New Writes Do? | What Do Old Reads Need? |
| --- | --- | --- | --- |
| **Per-record DEK** | Fresh random DEK per record | Generate new DEK via CSPRNG/KMS every time | Unwrap the record's original DEK |
| **Epoch-based DEK** | DEK v2 replaces DEK v1 | Encrypt new data with DEK v2; proper nonces | Retain v1 to read historical records |
| **KEK rotation in envelope** | New KEK v5 wraps DEKs | New DEK or per policy; **Wrap with KEK v5** | v4 Unwraps old wrapped DEKs |
| **New KMS key resource created** | Resource `billing-kek-new` | Resolve exact active resource for Wrap/Encrypt | Old resource stays in registry |
| **Managed KMS automatic material rotation** | Provider rotates backing material inside logical key | Call API on logical KMS key per contract | KMS uses internal encrypted blob/metadata |
| **Signing key rollover** | New private signer v5 | Sign new tokens/artifacts with v5 | Verify old signatures per public trust policy |
| **HMAC secret rotation** | New shared MAC secret v5 | Generate new MACs with v5 | Verify old during bounded overlap window |

### 3.1. DEK/KEK in Envelope Encryption

```mermaid
flowchart TD
    T["Plaintext invoice"] --> AEAD["AES-GCM Encrypt with DEK"]
    DEK["CSPRNG/KMS: per-object DEK"] --> AEAD
    DEK --> WRAP["KMS/HSM Wrap DEK"]
    KEK["ACTIVE KEK v5"] --> WRAP
    AEAD --> E1["Ciphertext + nonce + tag"]
    WRAP --> E2["Wrapped DEK + KEK ID/version"]
    E1 --> STORE["Atomic encrypted envelope"]
    E2 --> STORE
    IAM["Workload identity + key policy"] -.-> KEK
```

In this architecture, where every object already gets a fresh DEK, **writing with the new key after KEK rotation** primarily means **wrapping the new object's DEK under active KEK v5**. There is no need to decrypt and re-encrypt old objects just so new writers use v5.

### 3.2. When KMS Manages Material Versions Internally

Some KMSs perform **automatic key-material rotation** while keeping the **logical key ID** constant. Provider ciphertext/wrapped-key blobs may embed metadata allowing it to select old backing material.

In that case:

- Do not invent `v5` as an internal version field if the provider does not expose it.
- Separate **logical resource reference**, **app-created separate KEK resource versions**, **envelope format version**, and **managed material generations**.
- Provider API/policy documentation dictates whether applications can select specific key versions.
- If the app points an alias from *resource A* to *resource B*, that is a **key resource cutover** and the actual reference must be persisted per contract.

A common mistake is assuming: "alias `current` just switched so KMS rewrapped all old DEKs." **Incorrect.** Historical wrapped DEKs still need compatible material/context.

## 4. Invariants of Transitioning to a New Key

Define invariants upfront for testing and auditing:

| ID | Invariant | Consequence If Violated |
| --- | --- | --- |
| **I1** | After **effective cutover**, every successful new write uses the key approved for originator use | New data keeps depending on retired key |
| **I2** | Every envelope stores key ID/version or provider blob sufficient for historical routing | Readers/DR may fail to decrypt |
| **I3** | Writers never pull key references from untrusted client headers | Cross-tenant/purpose key misuse |
| **I4** | Key selection, wrapping, and envelope metadata agree on the **same actual key resource** | Key mismatch, data loss |
| **I5** | Old ciphertexts remain readable with the exact key while within recipient-use/retention | Cutover causes outage |
| **I6** | New writers never require exporting raw KEKs/private keys from KMS/HSM | Expands secret exposure |
| **I7** | Tenant, object, algorithm, AAD, and wrapped DEK are authenticated under an explicit format | Metadata substitution / cross-tenant confusion |
| **I8** | Retries/idempotency never produce encrypted records with conflicting versions | Duplicates / lost updates |
| **I9** | Never destroy old key while live/archive/backup dependencies exist | Restore becomes impossible |
| **I10** | Audits/metrics prove writers actually transitioned | "Deployed" yet some writers still emit v4 |

### 4.1. Cutover Boundaries Must Be Explicit

A distributed system has no single "instant" button across all JVMs/regions without **distributed coordination/fencing**. Explicitly specify:

- When policy `T_cutover` or **generation/epoch** takes effect.
- Which writers/queues/regions belong to which cohort.
- How requests **admitted/started** before cutover are handled.
- When a write counts as a **committed success**.
- Whether any grace interval exists for in-flight legacy requests, and its exact policy.
- What evidence proves **zero writes under the old key** after the confirmed boundary.

If policy demands **hard cutover** (rejecting old new-writes after T), the backend must use **commit-time fencing/checks or cryptographic capability enforcement**, rather than cache TTLs or telling operators "restart the pods."

## 5. Envelope Schema: Key ID/Version Must Travel with Ciphertext

An encrypted record may be persisted as:

```json
{
  "formatVersion": 2,
  "tenantId": "tenant-01",
  "objectId": "INV-0042",
  "contentAlgorithm": "AES-256-GCM",
  "payloadAadSchema": "invoice-v2",
  "kekReference": "billing/prod/invoice-kek",
  "kekVersion": "v5",
  "wrappingAlgorithm": "KMS-NATIVE-WRAP",
  "encryptedDek": "<opaque-wrapped-data-key>",
  "nonce": "<base64url-96-bit-nonce>",
  "ciphertextAndTag": "<base64url-aead-output>",
  "recordVersion": 28,
  "keyPolicyEpoch": 1042
}
```

Strings in `<...>` are placeholders, not a specific provider format.

**Never store plaintext DEKs, raw KEKs, private signing keys, or keystore passwords beside ciphertexts.** `keyPolicyEpoch` is useful for monitoring/fencing, yet **has security value only when checked against a trusted state source**, not merely because an attacker put a large number in JSON.

### 5.1. Distinguishing Version Types

| Field | Meaning |
| --- | --- |
| `formatVersion` | Envelope encoder/parser version |
| `kekVersion` | Version per application registry, **when real** |
| `recordVersion` | Object data concurrency/version |
| `keyPolicyEpoch` | Generation of active-key/cutover policy |
| `providerCiphertextVersion` | If defined and exposed by provider; never invent |
| `dataSchemaVersion` | Semantic version of business plaintext |

Do not collapse everything into a single `version` field used simultaneously for key selection and optimistic locking.

### 5.2. Stable Payload AAD and Authenticated Wrapping Headers

To support **fast DEK rewrapping** upon KEK rotation, payload AAD should bind *stable* fields:

```text
payload-AAD:
  domain         = "invoice/payload/v2"
  formatVersion  = 2
  tenantId       = "tenant-01"
  objectId       = "INV-0042"
  algorithm      = "AES-256-GCM"

wrap-AAD / KMS encryption context:
  domain         = "invoice/dek-wrap/v2"
  tenantId       = "tenant-01"
  objectId       = "INV-0042"
  kekReference   = "billing/prod/invoice-kek"
  kekVersion     = "v5"
```

Changing the KEK and wrapped DEK **can** then leave the payload ciphertext/tag untouched, *provided*:

- The DEK stays unchanged and still secure.
- Payload AAD **omits mutable KEK references**.
- The wrapping layer **authenticates key ID/version/tenant/object and data context**.
- The record updates **atomically**.
- The old DEK is unwrapped by an authorized, audited workflow.

Conversely, if payload AAD binds `kekVersion=v4`, changing that field to v5 breaks the old GCM tag; you must **recompute valid authentication** per schema—typically decrypting/verifying and re-encrypting the payload with a fresh nonce. **Never edit headers and disable tag checks.**

### 5.3. Canonical AAD and Metadata Integrity

AAD consists of **unencrypted yet authenticated bytes**. Systems must define exact encoding: length-prefixed, tested canonical CBOR/JSON, domain separation, and format version. Never concatenate `tenant + "|" + object` if values can contain delimiters causing ambiguity.

Key ID is **metadata/a routing hint**, not authorization. Readers must still verify principal, object ownership, and trusted registry before calling KMS.

## 6. Cutover Preparation: Prerequisites So Writers Do Not Lose Data

Before shifting a writer from v4 to v5, verify:

1. **Owner and purpose:** Is v5 scoped to the right tenant/environment/service/algorithm?
2. **Material/custody:** Was v5 generated by CSPRNG/KMS/HSM per policy; non-exportable KEK where required?
3. **Key state:** Is v5 provisioned/enabled and permitted for originator use?
4. **IAM:** Do production writers hold `Wrap/GenerateDataKey/Encrypt` on the right resource; do readers hold legacy `Unwrap`?
5. **Reader readiness:** Do all readers, batch jobs, and DR paths understand v5 format/references?
6. **Key registry:** Are active pointer and exact historical references governed by a trusted source with audit/rollout?
7. **Envelope schema:** Does it store exact actual key reference, wrapped DEK, nonce/tag, and AAD?
8. **Rollback:** If writers fail post-cutover, can **code** roll back while still reading v5 ciphertexts?
9. **Backups:** Did v4 restore tests pass; are v5 backup plans and key continuity ready?
10. **Consumers:** Have auxiliary services, async workers, cron jobs, import tools, and external integrations received the new policy?
11. **Multi-region:** Do target regions have v5 replicas/key mappings, quotas, and matching IAM?
12. **Metrics:** Can you count new writes by key version and cohort?
13. **Canary plan:** Can you validate on an approved test tenant/dataset before expanding?
14. **Emergency response:** If v5 gets disabled/compromised, how will new writes halt without losing committed data?

**Never enable new writes before readers can read v5**, unless an explicit protocol tolerates controlled downtime. A writer succeeding while readers fail to understand the key version is a deployment defect.

### 6.1. Safe Rollout Sequence

```mermaid
flowchart TD
    A["Inventory key/data dependencies"] --> B["Provision KEK v5 + review IAM"]
    B --> C["Deploy readers aware of v5 + legacy v4"]
    C --> D["Verify restore, decrypt, negative auth tests"]
    D --> E["Canary writers using v5"]
    E --> F["Activate new-write v5 policy/epoch"]
    F --> G["Fence old writers and drain stale jobs"]
    G --> H["Observe metrics: zero v4 new writes"]
    H --> I["Optional legacy rewrap/re-encrypt"]
    I --> J["Retire v4 after all dependencies clear"]
```

### 6.2. "Readers Know v5" Does Not Mean Permitted to Open All Data

Granting `Unwrap` on v5 must match exact service, tenant/purpose, and object authorization. Do not simply grant every v4 reader principal `Decrypt` across all KMS keys and call it "backward compatibility."

## 7. Write Path Workflow After Switching Keys

```mermaid
sequenceDiagram
    participant U as Authenticated API caller
    participant W as Writer
    participant R as Trusted key registry
    participant K as KMS/HSM
    participant DB as Encrypted storage
    U->>W: Create invoice for authorized tenant/object
    W->>W: Business write authorization
    W->>R: Resolve ACTIVE key for (tenant,purpose,environment)
    R-->>W: Exact KEK ref/version + policy epoch
    W->>K: Generate/Wrap DEK under approved KEK
    K-->>W: Wrapped DEK + temporary DEK/result
    W->>W: AEAD encrypt with fresh nonce + canonical AAD
    W->>W: Revalidate/fence policy epoch as required
    W->>DB: Atomic envelope commit with actual keyRef/version
    DB-->>W: Success + committed record revision
```

### 7.1. Mandatory Steps

1. **Authenticate** workload and caller; validate tenant/object ownership.
2. Resolve **current active key** for domain/purpose from the trusted registry.
3. **Pin exact key ID/version** for *one encryption attempt* so wrapping and metadata never diverge.
4. Enforce active-for-new-use policy; never fall back to an old key if current fails.
5. Generate a fresh DEK from approved CSPRNG/KMS; never derive from timestamps, tenant IDs, or fixed seeds.
6. Call KMS/HSM per IAM/operation policy; if the API returns a plaintext DEK, bound its lifetime and never log it.
7. AES-GCM encrypt using a **fresh/policy-compliant nonce** and canonical AAD; check byte limits.
8. **Persist ciphertext, wrapped DEK, keyRef, nonce/tag, and version atomically**.
9. Under hard cutover, verify **generation/fencing token at admission/commit** per protocol.
10. Emit audit metadata (writer instance, policy epoch, ref/version, outcome) without secret bytes.

### 7.2. Which Race Does "Pinning" in Step 3 Prevent?

Wrong:

```text
10:00:00 service requests key "current" -> points to v4
10:00:01 KMS Wrap(DEK) uses v4
10:00:02 administrator changes alias "current" -> v5
10:00:03 service reads alias "current" -> v5
10:00:04 service stores envelope.kekVersion = v5   // WRONG
```

The system may fail to unwrap the record because the wrapped DEK actually used v4 while metadata claims v5. Writers must **persist the exact key ID / operation result of the actual Wrap call**, never re-resolving the alias afterward to populate the envelope.

A self-describing provider blob may still let KMS decrypt; **still record metadata/resource references per contract and policy**, never "guessing" KMS versions.

### 7.3. Stale Active Key Selection Before Cutover

If a writer read `current=v4` before policy cutover yet commits afterward, an "old write after the new boundary" occurs. To uphold the invariant **zero successful old-key commits past the barrier**, implement:

- **Writer admission barrier:** stop accepting new jobs on the old epoch.
- **In-flight drain** or cancel/retry old requests per policy.
- **Central authorization** blocking new-use of the old key via IAM/broker where enforceable.
- **Commit-time epoch/fencing check** against an authoritative source writers cannot forge.
- **Idempotent replay** under the new key when an operation is rejected.
- **Observability** keyed to committed timestamp, not just request start.

A short cache TTL **reduces** the stale window, yet **provides no hard correctness guarantee** in distributed systems.

## 8. Read Path: Read Key Version from Envelope, Not `current`

```mermaid
sequenceDiagram
    participant C as Authorized reader
    participant D as Storage
    participant R as Trusted key registry
    participant K as KMS/HSM
    C->>C: Check authenticated tenant and object permission
    C->>D: Load encrypted envelope
    D-->>C: KEK ref/version + wrapped DEK + payload AEAD metadata
    C->>R: Resolve exact approved historical key/version
    R-->>C: ACTIVE or DECRYPT_ONLY read capability, else DENY
    C->>K: Unwrap with exact ref + context + IAM
    K-->>C: DEK or approved crypto result
    C->>C: AEAD decrypt/verify tag and AAD
```

### 8.1. Old Reads and New Reads Coexist

Once v5 is active for writes:

- Old records under **v4** must still read via `kekRef=v4` while within retention and authorization.
- New records under **v5** must read via `kekRef=v5`.
- A reader may hold both **recipient-use capabilities**, without ever gaining access to another tenant's objects.
- Keep `v4 DECRYPT_ONLY` only while policy/incident status permits; compromised keys have separate workflows.
- Never try all keys in the registry if v4 Unwrap fails—that creates key-existence oracles, quota/cost spikes, and noisy audits.

### 8.2. Do Not Delete a Key Version Just Because Read Traffic Is Quiet

A backup might be restored only **quarterly or annually**. Seeing zero `Unwrap v4` calls for 30 days does not prove no data depends on v4.

Dependency inventories must span live DBs, archives, snapshots, object versions, message queues, exported files, third-party consumers, legal holds, and DR runbooks.

## 9. Synchronizing Writers Across Multiple Pods/Regions

Rotation is incomplete if you only update an environment variable for new deployments. Cover every producer capable of creating ciphertexts:

- HTTP API writers.
- Batch imports, cron, and scheduled jobs.
- Queue consumers and stream processors.
- Retry workers and dead-letter queue replayers.
- Data migrations/backfills.
- Disaster recovery regions and failover clusters.
- Mobile/desktop/offline clients if the protocol lets them create ciphertexts.
- External partners/services permitted to submit wrapped keys.

### 9.1. Generation/Epoch and Fencing Tokens

Suppose the registry holds:

```yaml
tenantId: tenant-01
purpose: invoice-dek-wrapping
policyEpoch: 1042
activeKekRef: billing/prod/invoice-kek:v5
newWriteAllowed:
  - v5
legacyReadAllowed:
  - v4
  - v5
cutoverPolicy: reject-older-epoch-on-commit
```

In a hard-cutover design, writers fetch **`policyEpoch`** from the trusted source. At commit time, the storage/broker/transaction gate checks that the epoch token is still current; if not, abort the attempt and **re-encrypt/re-wrap with the active key** per idempotency logic.

**Storing an epoch inside the envelope does nothing by itself**: something must **verify against current authoritative state** and block stale commits. Checking only at admission without blocking slow in-flight completions may be insufficient.

### 9.2. Verifiable Cutover Protocol

```text
Phase PREPARED:
  register v5, reader-ready, no v5 write yet

Phase DRAINING:
  stop granting v4 new-write leases
  wait/cancel in-flight v4 attempts
  old jobs may retry using v5

Phase ACTIVE_V5:
  authoritative write generation = v5/epoch 1042
  commit gateway/storage rejects epoch < 1042
  old-key Wrap new-use grants removed/denied where feasible

Phase VERIFIED:
  all regions/pods report v5
  successful committed new writes with v4 = 0 after barrier
```

If KMS/provider cannot separate `Wrap v4` and `Unwrap v4` on the same resource, **application/broker policy + centralized commit fencing** must enforce the originator restriction while blocking principals from bypassing the broker.

### 9.3. Multi-Region and KMS Replication

- v5 must exist and be routed properly in each region/account before cutting over that region.
- Resource IDs, aliases, and wrapped DEK formats are **not necessarily portable** across providers/regions.
- Verify actual provider replica/multi-region features.
- If regions cut over at different times, document the **global completion criterion** and how v5 ciphertexts are read in every region.
- Replication lag may create a v5 record in region A before readers in B get permissions; solve via **read readiness**.
- Never use a global plaintext master KEK as a failover "fallback."

## 10. Async Jobs, Queues, and Post-Cutover Retries

A job may be **enqueued** while v4 is active yet **execute** after v5 is active. Establish an explicit rule: "when the job was created" must not dictate which key encrypts when executed.

| Situation | Desired Safe Outcome |
| --- | --- |
| Job created pre-cutover, not yet encrypted | At execution, resolve **current v5** and write under v5 |
| Job encrypted under v4, not yet committed when barrier activates | Reject stale attempt, retry under v5; never commit stale ciphertext |
| Network retry after v5 commit succeeded | Use **idempotency key** to return committed record without duplicating |
| Queue item contains wrapped DEK v4 | Classify as **historical read** vs. **new write/republish**; rules differ |
| Backfill reads v4 and writes new object post-cutover | New output must follow v5/policy unless documented migration exception |
| DLQ replayed months later | Never use hardcoded key ref from old payload for new Wrap; look up current |
| Old snapshot restored | Decrypt history with v4; when creating **new records**, Wrap under v5 |

### 10.1. Idempotency Keys Do Not Replace Key IDs/Versions

An `idempotencyKey` identifies a **business operation**; `keyVersion` identifies the key used. On retry after a network timeout:

- If the record already committed under v5, return that committed result.
- If the attempt never committed and policy changed, create a fresh attempt under v5.
- Never use an idempotency token as an AES-GCM nonce; never derive a DEK from an idempotency key.
- Never allow the same idempotency token to reference two different objects or tenants.
- Persist request/version state per your transaction/consistency model.

### 10.2. Is Dual-Writing with Both v4 and v5 Necessary?

Normally **you neither need nor should automatically write two ciphertexts under two KEKs** "just in case." Dual-writing expands surface area, creates hard-to-revoke copies, and risks mismatches and extra cost.

If a compatibility phase requires storing multiple wrapped DEKs for **the same DEK**, design a versioned multi-recipient envelope with authenticated recipient metadata, access controls, explicit read precedence, and cleanup. Never copy plaintext DEKs carelessly across systems.

## 11. Java 17: Simulating Writing with v2 and Reading v1 Data

This self-contained example runs on **JDK 17+** with AES-256-GCM. Design:

- Tenant `tenant-01` starts on **KEK v1**.
- A historical record is written with a **random DEK** wrapped under v1.
- Registry provisions KEK v2, readers are ready for v2, then **cutover** occurs.
- Post-cutover writers select **v2**, never `v1` for new Wraps.
- Readers use the **exact key ref from the envelope** to open both v1 and v2.
- Payload AAD **omits mutable KEK version**; wrapping AAD authenticates key ID/version and tenant/object.
- Tests cover **old-write denied**, old/new decrypt success, cross-tenant denied, and metadata/ciphertext tampering.

**Note:** KEK v1/v2 live in the Java heap here, not a real KMS; single-instance `synchronized` cannot coordinate across pods. Production uses **non-exportable KMS/HSM KEKs, trusted key registries, and distributed fencing**.

### 11.1. Source: `WriteWithNewKeyDemo.java`

```java
import java.io.ByteArrayOutputStream;
import java.io.DataOutputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.util.Arrays;
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

import javax.crypto.AEADBadTagException;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;
import javax.crypto.spec.SecretKeySpec;

public final class WriteWithNewKeyDemo {
    private static final SecureRandom RNG = new SecureRandom();
    private static final int NONCE_LENGTH = 12;
    private static final int GCM_TAG_BITS = 128;
    private static final int FORMAT_VERSION = 1;
    private static final String CONTENT_ALG = "AES-256-GCM";
    private static final String WRAP_ALG = "AES-256-GCM-DEMO-WRAP";
    private static final String KEY_ID = "billing/prod/invoice-kek";

    enum KeyState { ACTIVE_FOR_NEW_USE, DECRYPT_ONLY, DISABLED }

    record KeyRef(String id, String version) {}

    // From trusted identity layer, NEVER from self-declared request body.
    record Principal(String name, String tenant, Set<String> roles) {}

    // Production DTOs must defensively copy byte[] before/after use.
    record Envelope(
        int formatVersion,
        String tenant,
        String objectId,
        String contentAlgorithm,
        String wrappingAlgorithm,
        KeyRef keyRef,
        byte[] wrapNonce,
        byte[] wrappedDek,
        byte[] dataNonce,
        byte[] ciphertextAndTag
    ) {}

    static final class KeySlot {
        final KeyRef ref;
        final SecretKey kek;
        KeyState state;

        KeySlot(KeyRef ref, SecretKey kek, KeyState state) {
            this.ref = ref;
            this.kek = kek;
            this.state = state;
        }
    }

    static final class TrustedRegistry {
        private final Map<KeyRef, KeySlot> keys = new HashMap<>();
        private KeyRef active;

        synchronized void add(KeyRef ref, SecretKey kek) {
            if (keys.containsKey(ref)) {
                throw new SecurityException("Duplicate key reference");
            }
            // New key is prepared for reads before activation.
            keys.put(ref, new KeySlot(ref, kek, KeyState.DECRYPT_ONLY));
        }

        synchronized void activate(KeyRef next) {
            KeySlot candidate = keys.get(next);
            if (candidate == null
                    || candidate.state == KeyState.DISABLED) {
                throw new SecurityException("New key not ready");
            }
            if (active != null) {
                keys.get(active).state = KeyState.DECRYPT_ONLY;
            }
            candidate.state = KeyState.ACTIVE_FOR_NEW_USE;
            active = next;
        }

        synchronized KeySlot forNewWrite() {
            KeySlot slot = keys.get(active);
            if (slot == null
                    || slot.state != KeyState.ACTIVE_FOR_NEW_USE) {
                throw new SecurityException("No approved write key");
            }
            return slot;
        }

        synchronized KeySlot forHistoricalRead(KeyRef ref) {
            KeySlot slot = keys.get(ref);
            if (slot == null || slot.state == KeyState.DISABLED) {
                throw new SecurityException("Key not approved for read");
            }
            return slot;
        }

        synchronized void requireNewUse(KeyRef ref) {
            KeySlot slot = forNewWrite();
            if (!slot.ref.equals(ref)) {
                throw new SecurityException("Old key not allowed for write");
            }
        }
    }

    static SecretKey newAesKey() throws GeneralSecurityException {
        KeyGenerator gen = KeyGenerator.getInstance("AES");
        gen.init(256, RNG);
        return gen.generateKey();
    }

    static byte[] nonce() {
        byte[] value = new byte[NONCE_LENGTH];
        RNG.nextBytes(value);
        return value;
    }

    static void authorize(
        Principal principal, String expectedTenant, String role
    ) {
        if (principal == null || principal.name() == null
                || principal.name().isBlank()
                || principal.roles() == null
                || !Objects.equals(principal.tenant(), expectedTenant)
                || !principal.roles().contains(role)) {
            throw new SecurityException("Principal/tenant/role denied");
        }
    }

    static void writeField(DataOutputStream out, String value)
            throws IOException {
        byte[] bytes = value.getBytes(StandardCharsets.UTF_8);
        out.writeInt(bytes.length);
        out.write(bytes);
    }

    static byte[] payloadAad(Envelope e) throws IOException {
        ByteArrayOutputStream buffer = new ByteArrayOutputStream();
        try (DataOutputStream out = new DataOutputStream(buffer)) {
            writeField(out, "invoice/payload/v1");
            out.writeInt(e.formatVersion());
            writeField(out, e.contentAlgorithm());
            writeField(out, e.tenant());
            writeField(out, e.objectId());
        }
        return buffer.toByteArray();
    }

    static byte[] wrapAad(Envelope e) throws IOException {
        ByteArrayOutputStream buffer = new ByteArrayOutputStream();
        try (DataOutputStream out = new DataOutputStream(buffer)) {
            writeField(out, "invoice/dek-wrap/v1");
            out.writeInt(e.formatVersion());
            writeField(out, e.wrappingAlgorithm());
            writeField(out, e.tenant());
            writeField(out, e.objectId());
            writeField(out, e.keyRef().id());
            writeField(out, e.keyRef().version());
        }
        return buffer.toByteArray();
    }

    static byte[] gcm(
        int mode, SecretKey key, byte[] nonce,
        byte[] input, byte[] aad
    ) throws GeneralSecurityException {
        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(
            mode, key, new GCMParameterSpec(GCM_TAG_BITS, nonce)
        );
        cipher.updateAAD(aad);
        return cipher.doFinal(input);
    }

    static Envelope encrypt(
        TrustedRegistry registry, Principal writer,
        String tenant, String objectId, byte[] plaintext
    ) throws Exception {
        authorize(writer, tenant, "invoice-writer");
        if (objectId == null || objectId.isBlank()
                || plaintext == null) {
            throw new SecurityException("Invalid write object");
        }

        // DEMO single-node fence. Does not solve multi-pod races.
        synchronized (registry) {
            KeySlot selected = registry.forNewWrite();
            SecretKey dek = newAesKey();
            byte[] rawDek = dek.getEncoded();
            if (rawDek == null || rawDek.length != 32) {
                throw new GeneralSecurityException("Demo DEK invalid");
            }

            byte[] wrapNonce = nonce();
            byte[] dataNonce = nonce();
            Envelope header = new Envelope(
                FORMAT_VERSION, tenant, objectId,
                CONTENT_ALG, WRAP_ALG, selected.ref,
                wrapNonce, null, dataNonce, null
            );

            try {
                byte[] wrappedDek = gcm(
                    Cipher.ENCRYPT_MODE, selected.kek,
                    wrapNonce, rawDek, wrapAad(header)
                );
                byte[] ciphertext = gcm(
                    Cipher.ENCRYPT_MODE, dek, dataNonce,
                    plaintext, payloadAad(header)
                );
                return new Envelope(
                    FORMAT_VERSION, tenant, objectId,
                    CONTENT_ALG, WRAP_ALG, selected.ref,
                    wrapNonce, wrappedDek, dataNonce, ciphertext
                );
            } finally {
                Arrays.fill(rawDek, (byte) 0);
            }
        }
    }

    static byte[] decrypt(
        TrustedRegistry registry, Principal reader,
        Envelope e, String expectedTenant,
        String expectedObjectId
    ) throws Exception {
        authorize(reader, expectedTenant, "invoice-reader");
        if (e == null || e.keyRef() == null
                || e.formatVersion() != FORMAT_VERSION
                || !CONTENT_ALG.equals(e.contentAlgorithm())
                || !WRAP_ALG.equals(e.wrappingAlgorithm())
                || !KEY_ID.equals(e.keyRef().id())
                || !Objects.equals(expectedTenant, e.tenant())
                || !Objects.equals(expectedObjectId, e.objectId())
                || e.wrapNonce() == null
                || e.wrapNonce().length != NONCE_LENGTH
                || e.dataNonce() == null
                || e.dataNonce().length != NONCE_LENGTH
                || e.wrappedDek() == null
                || e.wrappedDek().length < 16
                || e.ciphertextAndTag() == null
                || e.ciphertextAndTag().length < 16) {
            throw new SecurityException("Invalid envelope/context");
        }

        KeySlot slot = registry.forHistoricalRead(e.keyRef());
        byte[] rawDek = gcm(
            Cipher.DECRYPT_MODE, slot.kek,
            e.wrapNonce(), e.wrappedDek(), wrapAad(e)
        );
        try {
            if (rawDek.length != 32) {
                throw new GeneralSecurityException("Invalid DEK");
            }
            SecretKey dek = new SecretKeySpec(rawDek, "AES");
            return gcm(
                Cipher.DECRYPT_MODE, dek,
                e.dataNonce(), e.ciphertextAndTag(), payloadAad(e)
            );
        } finally {
            Arrays.fill(rawDek, (byte) 0);
        }
    }

    static Envelope alteredVersion(Envelope e, String version) {
        return new Envelope(
            e.formatVersion(), e.tenant(), e.objectId(),
            e.contentAlgorithm(), e.wrappingAlgorithm(),
            new KeyRef(e.keyRef().id(), version),
            e.wrapNonce(), e.wrappedDek(),
            e.dataNonce(), e.ciphertextAndTag()
        );
    }

    public static void main(String[] args) throws Exception {
        TrustedRegistry registry = new TrustedRegistry();
        KeyRef v1 = new KeyRef(KEY_ID, "v1");
        KeyRef v2 = new KeyRef(KEY_ID, "v2");

        // Key material generated independently, not hardcoded.
        registry.add(v1, newAesKey());
        registry.activate(v1);

        Principal writer = new Principal(
            "service://invoice-writer", "tenant-01",
            Set.of("invoice-writer")
        );
        Principal reader = new Principal(
            "service://invoice-reader", "tenant-01",
            Set.of("invoice-reader")
        );
        Principal otherTenantReader = new Principal(
            "service://other-reader", "tenant-02",
            Set.of("invoice-reader")
        );

        byte[] oldText = "invoice=OLD-42;amount=1000"
            .getBytes(StandardCharsets.UTF_8);
        Envelope old = encrypt(
            registry, writer, "tenant-01", "OLD-42", oldText
        );

        // Provision v2, ensure reader readiness, then cut over.
        registry.add(v2, newAesKey());
        registry.activate(v2);

        byte[] newText = "invoice=NEW-43;amount=2000"
            .getBytes(StandardCharsets.UTF_8);
        Envelope fresh = encrypt(
            registry, writer, "tenant-01", "NEW-43", newText
        );

        System.out.println(
            "Old record uses v1: "
            + "v1".equals(old.keyRef().version())
        );
        System.out.println(
            "New record uses v2: "
            + "v2".equals(fresh.keyRef().version())
        );

        byte[] oldResult = decrypt(
            registry, reader, old, "tenant-01", "OLD-42"
        );
        byte[] newResult = decrypt(
            registry, reader, fresh, "tenant-01", "NEW-43"
        );
        System.out.println(
            "Legacy read succeeds: "
            + MessageDigest.isEqual(oldText, oldResult)
        );
        System.out.println(
            "New read succeeds: "
            + MessageDigest.isEqual(newText, newResult)
        );

        boolean oldWriteDenied = false;
        try {
            registry.requireNewUse(v1);
        } catch (SecurityException expected) {
            oldWriteDenied = true;
        }
        System.out.println("Old-key write denied: " + oldWriteDenied);

        boolean wrongTenantDenied = false;
        try {
            decrypt(
                registry, otherTenantReader, old,
                "tenant-01", "OLD-42"
            );
        } catch (SecurityException expected) {
            wrongTenantDenied = true;
        }
        System.out.println(
            "Cross-tenant denied: " + wrongTenantDenied
        );

        // Metadata claims v1 even though wrapped DEK was created by v2.
        boolean wrongVersionRejected = false;
        try {
            decrypt(
                registry, reader,
                alteredVersion(fresh, "v1"),
                "tenant-01", "NEW-43"
            );
        } catch (AEADBadTagException expected) {
            wrongVersionRejected = true;
        }
        System.out.println(
            "Wrong-version rejected: " + wrongVersionRejected
        );

        byte[] modified = fresh.ciphertextAndTag().clone();
        modified[0] ^= 1;
        Envelope tampered = new Envelope(
            fresh.formatVersion(), fresh.tenant(),
            fresh.objectId(), fresh.contentAlgorithm(),
            fresh.wrappingAlgorithm(), fresh.keyRef(),
            fresh.wrapNonce(), fresh.wrappedDek(),
            fresh.dataNonce(), modified
        );
        boolean tamperRejected = false;
        try {
            decrypt(
                registry, reader, tampered,
                "tenant-01", "NEW-43"
            );
        } catch (AEADBadTagException expected) {
            tamperRejected = true;
        }
        System.out.println(
            "Tampered ciphertext rejected: " + tamperRejected
        );

        Arrays.fill(oldText, (byte) 0);
        Arrays.fill(newText, (byte) 0);
        Arrays.fill(oldResult, (byte) 0);
        Arrays.fill(newResult, (byte) 0);
        Arrays.fill(modified, (byte) 0);
    }
}
```

### 11.2. Running the Demo

Save the source as `WriteWithNewKeyDemo.java`. With JDK 17+ supporting AES-256-GCM:

```bash
javac WriteWithNewKeyDemo.java
java WriteWithNewKeyDemo
```

Expected output:

```text
Old record uses v1: true
New record uses v2: true
Legacy read succeeds: true
New read succeeds: true
Old-key write denied: true
Cross-tenant denied: true
Wrong-version rejected: true
Tampered ciphertext rejected: true
```

### 11.3. Security Properties Illustrated in the Demo

- **v1 is retained for historical reads**, yet forbidden from wrapping new DEKs after `activate(v2)`.
- v2 and v1 are **two distinct AES KEK materials**, not just two alias names.
- Every encryption generates a **fresh DEK**, never reusing raw DEKs across objects.
- Payload AAD binds **tenant/object**, while wrap AAD also binds **key ID/version**.
- Altering `kekVersion` from v2 to v1 breaks wrapping authentication.
- **Authenticated tenant** is verified before Unwrap rather than trusting permissions from the envelope.
- The code stores only `wrappedDek`, never persisting raw DEKs/KEKs.
- A registry lock simulates ordered cutover inside one JVM.

### 11.4. Demo Limitations

1. **No real KMS/HSM:** raw KEKs reside in-process. Production needs provider key handles, non-exportability where required, IAM/grants, and auditing.
2. **Does not solve distributed races:** `synchronized` guards only **one JVM**. Pods/regions need authoritative epochs, fencing, and commit semantics.
3. **No persistence/serialization:** `Envelope` is an illustrative DTO; production needs schemas, size limits, defensive copies, atomic writes, and backups.
4. **Incomplete object-level ACLs:** `expectedTenant/Object` must come from an authenticated domain layer, never user-supplied fields.
5. **Random 96-bit GCM nonces:** require usage bounds and a nonce uniqueness strategy. Wrapping many DEKs under one key in production may prefer AES-KW/KWP or KMS-native schemes.
6. **No HSM read-only enforcement:** `DECRYPT_ONLY` in the local registry is application policy only.
7. **No hard cutover across commit transactions:** the lock does not span DB commits or queue messages.
8. **No retries/HA/circuit breakers/quotas:** add per provider semantics while avoiding blind retries of non-idempotent mutations.
9. **No multi-tenant key ring:** demonstrates `tenant-01` only; production needs a tenant-aware trusted registry/IAM.
10. **No timestamp/cryptoperiod enforcement:** uses simple lifecycle states; requires clocks/approvals/trust.
11. **Temporary DEK bytes sit on the heap:** `Arrays.fill` on one array does not prove all JVM/provider copies are zeroized.
12. **No automated migration/DR tests:** covered in the sections below.

The example uses AES-GCM for wrapping solely to make both layers explicit. In real systems, choose **KMS-native data-key wrapping or approved AES-KW/KWP/AEAD wrapping** with key context and nonces per contract.

## 12. Production KMS/HSM Implementation: Separating Aliases, States, and Policies

### 12.1. Pseudocode for New Writes via Trusted Key Registry

```text
function createEncryptedInvoice(authenticatedCaller, invoice, idempotencyKey):
    tenant = authorizeWriteAndResolveTenant(
        authenticatedCaller, invoice.objectId
    )

    prior = committedResultForIdempotencyKey(
        tenant, invoice.objectId, idempotencyKey
    )
    if prior exists:
        return prior

    selection = trustedKeyRegistry.resolveActiveForNewWrite(
        tenant, purpose="invoice-dek-wrapping", environment="prod"
    )
    requireApprovedKeyPurposeAlgorithmAndState(selection)

    // Provider API may return a temporary raw plaintext DEK.
    dekResult = kms.generateDataKeyOrWrap(
        exactResource=selection.keyRef,
        authenticatedEncryptionContext=(tenant, invoice.objectId, purpose)
    )

    dek = dekResult.temporaryPlaintextDekOrHandle
    contentNonce = nonceAccordingToApprovedPolicy(dek)
    dataAad = canonicalPayloadAad(tenant, invoice.objectId, formatVersion)
    ciphertext = aeadEncrypt(dek, contentNonce, invoice.plaintext, dataAad)
    safeRelease(dek)

    envelope = {
        ciphertextAndTag: ciphertext,
        nonce: contentNonce,
        wrappedDek: dekResult.encryptedDek,
        keyRef: dekResult.actualKeyReferenceOrApprovedSelection,
        keyVersion: selection.appVersionIfDefined,
        aadSchema: formatVersion,
        policyEpoch: selection.epoch
    }

    commitAtomicallyIfEpochCurrentAndIdempotencyValid(
        tenant, invoice.objectId, idempotencyKey, envelope
    )

    auditWithoutRawSecrets(...)
    return committedRecordReference
```

**Pseudocode is not a generic SDK.** If an API/provider does not expose the actual material version, store the logical key reference and opaque ciphertext per contract rather than fabricating an `appVersion` in place of internal backing versions.

### 12.2. Do Not Rely on a Mutable Alias for Historical Reads

Wrong sequence:

```text
encrypt:
  kms.encrypt(alias="current") -> actual key v4
  store keyRef="current"

later:
  alias "current" -> v5
  decrypt old ciphertext by choosing v5 from alias
```

Better:

- Resolve the **actual key identity** or store the **provider-native encrypted blob** per contract.
- Store metadata/schemas sufficient for readers to locate exact historical material.
- Use `current` for **new writes** at selection time, **never as proof old data moved to the new key**.
- Audit key resource/version and operation results where the provider permits.

### 12.3. KMS Providers May Not Have Native `DECRYPT_ONLY`

A KMS logical key may separate `Encrypt` and `Decrypt` IAM actions, or use other granular policies. Yet if **the same action/resource** covers both old and new internal material generations, the application may **be unable to block new writes under an old version through the provider API**.

In that case, combine a **trusted broker and writer-selection gate**, explicit key/resource migration, or key hierarchy changes to establish separable policies. Never claim `v4 decrypt-only` is enforced just because a database column says so.

### 12.4. Limits of Non-Exportability

Keeping the KEK non-exportable reduces raw-material leakage. Still, a principal holding `Wrap/Unwrap/Decrypt` can abuse the API if business authorization is weak.

Defense also requires:

- Distinct workload identities for writers and readers.
- Least privilege per key/purpose/tenant.
- Proper encryption context / AAD.
- Rate limits, quotas, and anomaly detection.
- Separation of duties for policy changes and key destruction.
    - Audit correlation across business services, brokers, and KMS.

## 13. Rewrap, Re-Encrypt, and Historical Data Migration

**Write with new key** governs the **new data path**. It does not automatically bring old data under the new key. If rotation also aims to retire dependency on an old KEK, run a separate **migration program**.

### 13.1. Three Distinct Actions

| Action | What Changes | What Stays Unchanged | When Used |
| --- | --- | --- | --- |
| **New-write cutover** | New data uses active KEK/DEK | Old envelopes remain unchanged | Start of a new cryptoperiod |
| **Rewrap DEK** | Wrapped DEK, KEK ref/version, wrap context | DEK and payload ciphertext can remain | Migrating KEK when DEK is unexposed |
| **Re-encrypt payload** | New DEK, ciphertext/tag/nonce, wrapped DEK | Business content (barring schema migration) | DEK exposed/weak, suite or granularity change |
| **Signature re-sign** | New signature and signer key on reissued artifact | Original content integrity if unchanged | When policy demands a fresh signature |
| **Trust rollover** | Trusted verification keys/policy | Old signature remains mathematical output of old key | When rotating/revoking a signing key |

**Rewrapping a KEK never makes an exposed DEK secret again.** If an attacker holds the DEK and ciphertexts, they can keep decrypting harvested historical data. Depending on the incident, **re-encrypt with a new DEK**, audit data access, and handle copies/backups.

### 13.2. Safe DEK Rewrap When Payload AAD Is Stable

Suppose:

```text
Payload:
  AES-GCM(plaintext; DEK_A, nonce_A, AAD=(tenant, object, format))

Old wrapping:
  Wrap(DEK_A; KEK_v4, AAD=(tenant, object, kekRef=v4))

New wrapping:
  Wrap(DEK_A; KEK_v5, AAD=(tenant, object, kekRef=v5))
```

When payload AAD does not change, rewrap can preserve ciphertext/tag. Still, **recover the valid DEK under v4**, protect it in-process, rewrap under v5, and swap **wrapped DEK + exact key ref/version + wrapping metadata** in a single transaction.

### 13.3. Why You Cannot Just Edit `kekVersion`

If the wrapped DEK is authenticated under `KEK v4`, editing metadata to `v5` **does not produce a valid wrapping ciphertext under v5**. Moreover, if payload AAD contains `kekVersion=v4`, changing the header to `v5` breaks the payload tag.

Therefore:

- **Rewrap** requires a real cryptographic operation, not `UPDATE key_version='v5'`.
- **Re-encrypt** must authenticate old plaintext before re-encrypting; never "skip tag checks to migrate."
- **AAD schemas** must be versioned, canonical, and consistent.
- **Data authorization** must precede migration, never using an unmonitored god-mode principal.

### 13.4. Migration Jobs Should Be Idempotent

A record has `recordVersion=28` and `kekVersion=v4`. The job:

1. Loads the envelope and optimistic-lock version.
2. Verifies the record still falls within source policy/tenant.
3. Unwraps v4 and verifies the payload tag/AAD.
4. Rewraps the DEK under v5 and builds the new authenticated header.
5. Atomically compare-and-swaps `recordVersion=28` to persist the result and increment version.
6. If CAS fails, reloads and determines whether the object was already processed or concurrently updated by a user.
7. Audits the operation with job ID, old→new key ref, and outcome.
8. Never persists raw DEKs in logs, queues, retry payloads, or checkpoints.

```sql
-- Illustrative: all cryptographic fields change in the same update.
UPDATE encrypted_invoices
SET kek_reference = :new_kek_ref,
    kek_version   = :new_version,
    wrapped_dek   = :new_wrapped_dek,
    wrap_nonce    = :new_wrap_nonce,
    record_version = record_version + 1
WHERE tenant_id      = :tenant_id
  AND object_id      = :object_id
  AND record_version = :expected_record_version
  AND kek_version    = :expected_old_version;
```

**Note:** This SQL assumes **payload AAD is stable and ciphertext/tag need no update**. If payload AAD depends on KEK metadata, recompute authentication via an appropriate migration and update all required payload fields **in the same transaction**.

### 13.5. Avoid Bundling Backfill into Hard Cutover Unnecessarily

You can split:

- **At T:** writers switch to v5; readers understand both v4 and v5.
- **T+1…T+N:** background migration rewraps old records within batch/throughput caps.
- **Post-migration:** reconcile remaining live dependencies and backup/DR.
- **T+retention:** evaluate v4 retirement/destruction.

Decoupling cutover from backfill avoids making a multi-billion-row update a prerequisite for keeping write availability online.

## 14. Phased Rollout and Targeted Rollback

Not every "rollback" means "write new data with the old key again."

### 14.1. Roll Out Along Three Axes

1. **Read support:** all readers understand v5 envelopes with scoped permissions.
2. **Write selection:** new writers use v5; old writers are fenced.
3. **Legacy migration:** v4 data is rewrapped/re-encrypted on its own schedule.

In most systems, axis (1) must finish before axis (2), whereas axis (3) can span retention windows.

### 14.2. Roll Back Code Without Rolling Back Keys

Once v5 ciphertexts have committed:

- Rolling back to a build **unable to read v5** causes a reader outage.
- Rolling writers back to v4 violates originator policy and creates new v4-dependent data.
- Rolling back an alias config does not heal a compromised key.
- Rolling key policy back to v4 may be forbidden by cryptoperiod or incident controls.

**Preferred path:** roll back the application to a version that **still supports reading v5**, keep new writes on v5 while v5 remains safe, and fix the application bug. If v5 is unusable, provision **emergency key v6** or an approved incident path.

### 14.3. When Can an Old Key Be Temporarily Reused?

Only when policy explicitly permits, v4 is **uncompromised and within its originator cryptoperiod**, and authorized approvers accept reopening usage after risk assessment. That is an **audited policy change and exception**, not an automatic fallback.

If v4 was revoked for exposure, **never re-enable new Encrypt/Wrap** merely to avoid downtime. Any exception must record:

- Key resource/version and data scope.
- Expiration, purpose, and justification.
- Requester and independent approver.
- Permitted operation/IAM scope.
- Guardrails, monitoring, and closure criteria.
- Subsequent re-encryption/revocation plan if needed.

### 14.4. Emergency Replacement When v5 Is Compromised Right After Cutover

```mermaid
flowchart TD
    X["Detect v5 compromise/misuse"] --> A["Freeze/fence new writes with v5"]
    A --> B["Investigate exposure and KMS capabilities"]
    B --> C["Provision approved v6"]
    C --> D["Reader ready for v6 and permitted history"]
    D --> E["Cut over new writes to v6"]
    E --> F["Inventory v5 ciphertexts/wrapped DEKs"]
    F --> G["Rewrap/re-encrypt according to compromise scope"]
    G --> H["DR verification + controlled retirement"]
```

Data written under v5 prior to the incident must still be remediated according to **material exposure and decryption risk**, not ignored simply because new writes moved to v6.

## 15. Key Rotation in Multi-Tenant Systems

A SaaS may assign **dedicated KEKs per tenant** or a shared KEK with authenticated context. Separate **policy epochs per tenant/purpose** so rotating one tenant does not halt writes for others.

### 15.1. Per-Tenant Key Registry

```yaml
tenantId: tenant-01
purpose: invoice-dek-wrapping
environment: production
currentOriginatorKeyRef: billing/prod/tenant-01/invoice-kek:v5
legacyRecipientKeyRefs:
  - billing/prod/tenant-01/invoice-kek:v4
policyEpoch: 1042
keyState:
  v4: DECRYPT_ONLY
  v5: ACTIVE_FOR_NEW_USE
readiness:
  allReadersSupportV5: true
  kmsPermissionsChecked: true
  disasterRecoveryReady: true
```

**Illustrative schema**; readiness flags must be backed by test/configuration evidence. Never trust YAML self-reporting that every region is ready.

### 15.2. Shared KEKs Require Context Binding

If multiple tenants share **one KEK**, encryption context/AAD binds tenant/object, yet **does not create separate KEK material**. A raw KEK compromise or overly broad principal still impacts multiple tenants.

To isolate blast radius per tenant, consider **per-tenant KEK resources**, tenant-scoped IAM, and per-object/batch DEKs.

### 15.3. Preventing Cross-Tenant Key Selection at Cutover

A writer must never do:

```text
newKeyRef = request.get("kekId")
kms.wrap(newKeyRef, dek)
```

even when `newKeyRef` points to v5. It must resolve from **authenticated tenant + approved purpose + environment**. When a user belongs to multiple tenants, tenant selection must verify membership/object ownership, not just a client-sent `tenantId` string.

### 15.4. Tenant Offboarding vs. Rotation

- **Rotation:** replaces originator key while potentially keeping old data readable.
- **Offboarding:** ends access and disposes of data per retention/deletion obligations.
- **Crypto-erasure:** can render ciphertexts practically undecryptable if every path to the required secrets in scope is eliminated.

Never destroy tenant v4 solely because v5 is active; backup A might still depend on v4.

## 16. Caches, Sessions, Identities, and Secret Handling

### 16.1. What Can Go Stale?

| Component | How It Goes Stale | Mitigation |
| --- | --- | --- |
| **Active key cache** | Keeps picking v4 after cutover | Epoch/fencing, invalidation, short TTL as aid only |
| **KMS key alias cache** | `current` alias moved while client keeps old mapping | Store exact actual key from Wrap, metadata consistency |
| **IAM credentials** | Old principal keeps new-use rights | Revoke grants, session/lease handling, monitor |
| **HSM sessions/key handles** | Handle for v4 remains usable | Provider policy/session lifecycle, broker gate |
| **Plaintext DEK cache** | Old raw DEK keeps serving new Encrypts | Key-purpose/cryptoperiod bounds, cache eviction |
| **Queue messages** | Carries `keyVersion=v4` from enqueue time | Resolve current at execution or explicit migration policy |
| **In-process config** | Pod never reloaded registry after deploy | Health/epoch reporting, restart/fence old writers |
| **DR images** | Failover boots software knowing only v4 | DR rollout/readiness verification |

### 16.2. Handling Raw DEKs in Memory

Some KMS `GenerateDataKey` APIs return a **temporary plaintext DEK** alongside the wrapped DEK. When used in the app:

- Never log plaintext keys, key arrays, heap dumps, or debug traces.
- Never persist raw DEKs to DB/cache/object storage without explicit policy.
- Minimize lifetime and in-memory copies where possible.
- Use appropriate `byte[]`/key handles, noting `Arrays.fill` does not prove every JVM/native copy is zeroized.
- If v4 is compromised, never let cached raw DEKs keep creating new ciphertexts when policy requires a new DEK.

### 16.3. Certs/TLS Do Not Enforce Cryptoperiods

TLS/mTLS protects the KMS/broker connection **in transit**. A workload with a valid certificate can still use the wrong key if registry/IAM is wrong. Conversely, a valid key reference never replaces certificate validation and workload identity.

**Never hardcode KEKs or cloud credentials** into source/JARs just to survive a KMS outage during rotation.

## 17. Backups, Disaster Recovery, and Long-Term Decryption

New writes under v5 can succeed in production while backups/DR fail if:

- v5 snapshots omit wrapped DEKs, key references, or AAD versions.
- KMS resource v5 does not exist in the DR region, or policies/credentials are unready.
- Old key v4 is destroyed before historical backups expire.
- Tenant key aliases rotated while backups recorded only `current`.
- New data schemas rolled back to restore tools unable to parse them.
- Imported/BYOK material lacks an approved recovery arrangement.
- Provider ciphertext blobs were hand-edited or are non-portable across regions.

### 17.1. Restores Must Test Both Generations

A meaningful DR test verifies:

1. Restoring a **v4** encrypted record from an old backup for the right tenant/object.
2. Restoring a **v5** record from a new backup.
3. Reading exact **key reference/opaque blob + AAD/schema**.
4. Granting the DR principal scoped, time-bound `Unwrap` via approval.
5. Verifying AEAD tags and business data integrity.
6. Testing IAM `DENY` on cross-tenant records and wrong keys.
7. Reconciling object counts, failed decrypts, and dependency inventories.
8. Revoking DR grants and preserving evidence without logging raw keys/plaintext.

### 17.2. Key Dependency Inventory Before Retirement/Destruction

```yaml
keyRef: billing/prod/invoice-kek:v4
newWriteAllowed: false
recipientUseAllowed: true
consumers:
  - invoice-reader
  - archive-job
  - backup-restore
dependencies:
  liveRecords: 12000
  archivedObjects: 310000
  backupsWithRequiredKey:
    - backup-monthly-2026-09
    - backup-monthly-2026-10
lastRestoreTest: "2026-11-28"
nextReview: "2027-01-15"
destructionApproved: false
```

The numbers above are **illustrative**, not real system state. Inventory must cover downstream exports, partners, and queues—not just querying the current DB.

### 17.3. Key Disabled Is Not Key Destroyed

- **Disable:** provider blocks operations; material may still exist.
- **Revoke IAM:** principal loses access; material remains intact.
- **Delete alias:** removes pointer only; key material may remain.
- **Schedule destruction:** requires provider waiting period/workflow.
- **Destroyed/zeroized:** material destroyed within verified scope.
- **Crypto-erasure:** depends on no remaining key copies/DEKs/backup plaintexts and cryptographic assumptions.

Never claim "v4 is destroyed" solely because v5 is active or `COUNT(new_writes_v4)=0`.

## 18. Auditing and Monitoring Proving "All New Writes Use the New Key"

The most important operational principle: **changing config is not the same as completing cutover**. Require **evidence** from committed records and crypto operations.

### 18.1. Useful Audit Fields

```yaml
event: crypto.new_write
eventTime: "2026-11-28T03:15:00Z"
requestId: req-04128
authenticatedPrincipal: principal://prod/billing/invoice-writer
tenantScope: tenant-01
objectRef: INV-0042
operation: WrapThenEncrypt
policyEpoch: 1042
activeKeyReference: billing/prod/invoice-kek:v5
actualWrappedByKey: billing/prod/invoice-kek:v5
envelopeFormatVersion: 2
commitRecordVersion: 28
originatorKeyPolicy: ALLOW
providerOperationRef: kms-op-04128
result: committed
rawSecretLogged: false
```

**Illustrative** schema, not tied to a specific KMS provider. Audits must be protected by RBAC and retention; key IDs and object references can also be sensitive.

### 18.2. Metrics to Observe

| Metric/Event | Target / Interpretation |
| --- | --- |
| **Committed new writes by key ref/version** | Post hard barrier: **0 successes on v4**, v5/v6 per policy |
| **Rejected stale-key writes** | Shows fencing works and flags un-cut-over clients |
| **Active key selection epoch drift** | Identifies pods/regions on old registry generation |
| **Reader decrypt success v4/v5** | Legacy and new data both readable per retention |
| **Unexpected Wrap/Sign on retired key** | Cryptoperiod/originator restriction violation |
| **KMS denied / unavailable / throttle** | IAM mismatch, outage, or quota exhaustion |
| **Key metadata mismatch** | Writer stored wrong `keyRef` vs. actual Wrap key |
| **Envelope parse/tag failures** | Corrupt data, tampering, or AAD/schema migration bug |
| **Backfill migration counts** | Progress shrinking live v4 dependencies |
| **Backup dependencies by key ref** | Prevents premature deletion of old material |
| **Idempotency conflicts/double-writes** | Retry races and consistency bugs |
| **Noisy-neighbor tenant usage** | One tenant degrading another's latency/quotas |

### 18.3. Counting New Data with SQL

```sql
-- Count only business records committed during the measurement window;
-- never use client-supplied created_at as authoritative timestamp.
SELECT kek_reference, kek_version, COUNT(*) AS committed_new_records
FROM encrypted_invoices
WHERE committed_at >= :cutover_barrier_time
GROUP BY kek_reference, kek_version
ORDER BY kek_reference, kek_version;
```

This query is **illustrative** and accurate only when `committed_at` is generated by the trusted database/backend and migrations do not overwrite creation timestamps. If envelopes of old records are updated, distinguish **new business writes** from **rewrap/migration writes**.

### 18.4. Completeness of Evidence

A report stating "`v4 new writes = 0`" proves little if:

- It queries only one table, missing object storage or queues.
- A DR region failed to ship logs.
- The KMS broker sees requests without correlation to DB commits.
- Timestamps come from clients or suffer clock drift.
- Scanners/monitors miss legacy scripts.
- A service holds raw key bytes and encrypts locally outside KMS audits.
- The key ID written into the envelope disagrees with the actual wrapping operation.

Therefore reconcile **registry/config/allowlists, IAM, KMS audits, committed envelopes, and deployment inventories**.

## 19. Canary Rollouts and Readiness/Acceptance Gates

### 19.1. Canarying on Low-Risk Data

A practical plan:

1. Select an **approved test/canary tenant** and non-sensitive objects.
2. Provision v5 with policy-compliant key origin/usage.
3. Deploy v5-capable readers first.
4. Canary writers produce new ciphertexts under v5.
5. Verify by **reading back the actual ciphertexts**, not just KMS HTTP 200.
6. Run negative tests: IAM denied, wrong object AAD, key version mismatch, tampered tag, KMS unavailable.
7. Capture verification evidence of metadata, wrapped DEKs, active epoch, and audits.
8. Expand writer cohorts per plan and prepare hard fencing.

**Canaries must never pick keys outside approved tenant/purpose scopes**, even in tests. If an HSM signer uses production private keys, restrict canary Sign payloads and approvals.

### 19.2. "Ready to Activate" Checklist

| Condition | How to Verify |
| --- | --- |
| v5 provisioned with right owner/purpose/algorithm | Provider Describe / registry review |
| v5 non-exportable per requirement | Provider policy/attributes + negative test |
| Writers can Wrap/Encrypt with v5 | Integration test under real IAM |
| Writers lack unneeded Unwrap/Destroy | Negative policy tests |
| Readers have v5 and appropriate v4 legacy capability | Readback/restore tests |
| Envelopes store actual version | Inspect crypto operation response and DB |
| AAD/nonce/tag valid | Tampering / wrong-context tests |
| All regions/workers ready | Deployment inventory / epoch health |
| Barrier/idempotency enforced | Concurrency/retry tests |
| Audits/alerts operational | Test events + ingestion checks |
| DR restore for v4/v5 | Restore drill |
| Incident/rollback plan approved | Runbook review |

### 19.3. "Rotation Completed" Criteria

You may declare **write cutover completed** when:

- Authoritative policy epoch is active.
- All new business writes **committed** post-barrier use the approved new key.
- Old-key new-use is rejected across enforceable write paths.
- v4/v5 reads work per retention.
- Evidence covers logs, envelopes, integration tests, and verified scope.

**Do not make "`v4 Destroyed`" a prerequisite for declaring write cutover complete.** Destruction is a separate lifecycle phase that can occur much later.

## 20. Case Study: Multi-Worker Invoice Service Accidentally Writes v4 After Cutover

### 20.1. Context

`invoice-platform` runs:

- 20 API pods creating invoices.
- 4 batch workers running imports.
- 2 queue replayers draining DLQs.
- 2 regions with DR failover.
- Per-invoice DEKs, KEK v4/v5 in KMS.
- Writers storing wrapped DEKs and `kekVersion` in the DB.

Operations switches alias `current` to v5 at 10:00. APIs start using v5; one DLQ replayer retains a cached `current=v4` from the morning. Multiple records after 10:00 are wrapped under v4.

### 20.2. Operational Failure

```text
09:00  DLQ replayer resolves current KEK -> v4
10:00  Config alias points to v5
10:05  API writer uses v5
10:09  DLQ replay commits new Invoice Q under v4  <-- violation
10:30  Ops sees all API pods healthy, assumes rotation complete
```

**Root cause:** alias-only swap with no barrier/fencing; checking only API pod health while ignoring secondary producers; missing metrics on new writes by actual key version.

### 20.3. Fix Design

1. Inventory **all producers** and dynamic config paths.
2. Provision v5 and reader readiness prior to cutover.
3. Trusted registry holds `activeKeyRef=v5` and epoch.
4. Writers must resolve **active key at execution time**, never reusing queue payload `keyVersion=v4` for new writes.
5. Central commit gate rejects stale epochs or broker blocks v4 new wraps; in-flight ops retry per idempotency policy.
6. Upon success, records store the **actual KEK resource/version** used.
7. Deployments report current epoch; missing/stale cohorts trigger alerts.
8. Scan committed new writes post-barrier to catch v4 anomalies.
9. Records mistakenly written under v4 are verified and migrated via **policy-compliant rewrap/re-encrypt**, never just editing metadata strings.
10. DR failover tests ensure the secondary region has v5 and blocks stale writers.

### 20.4. Distinguishing "Old Read" from "Stale New Write"

A reader calling `Unwrap(v4)` at 10:30 **is not a violation** when opening historical Invoice A within retention. A writer calling `Wrap(v4)` to create new Invoice Q at 10:30 **is an originator-use policy violation**.

Audits must classify by **operation and data provenance**, rather than alarming red on every KMS call touching v4.

## 21. Case Study: Per-Tenant KEK Rotation with Long-Term Backups

### 21.1. Context

Tenant A requests rotating its KEK from v2 to v3. Tenant B has no changes. A's live data holds millions of wrapped DEKs under v2; 18-month monthly backups remain under retention.

### 21.2. Execution

- Create KEK A-v3 with KMS IAM scoped to A.
- Reader A holds legacy `Unwrap` on A-v2 and new `Unwrap` on A-v3 per authorization.
- New writer A wraps with v3; writer B continues using B's current key.
- Tenant A envelopes store exact key refs/versions; wrapped DEKs do not change automatically.
- Migration rewraps A's live records in batches while preserving AAD integrity.
- Old backups still depend on A-v2; the key owner decides whether to retain A-v2 or migrate/restamp backups per policy and feasibility.
- Test restoring A from an old snapshot and B from a current snapshot.
- Before destroying A-v2, audit all live/archive/backup/export dependencies.

### 21.3. Why Not Destroy A-v2 Immediately?

Because **ending originator-use does not end recipient-use/retention**. Premature destruction makes backups un-decryptable or violates retention obligations.

### 21.4. If a Customer-Managed Key Is Disabled

- Never fall back to a shared KEK out of contract.
- Distinguish **disabled key** from **destroyed material**.
- Assess existing ciphertexts/DEK caches, consistency, and SLAs.
- Log audit/timestamps and notify per support procedures.
- Never claim the customer blocked all plaintext access if apps retain raw DEK caches or exports.

## 22. Case Study: Signing Key Rollover and "New Signatures Use New Key"

The **new-write** principle has a digital-signature counterpart: **new signatures use the new private signer**, while **old signatures may continue verifying** with the old public verification key per policy.

### 22.1. JWT Issuer Example

```text
Before rollover:
  issuer signs JWT with privateKey:v3, header kid=v3
  verifier trusts issuer publicKey:v3

Readiness:
  publish and verify publicKey:v4 in trusted JWKS
  prepare issuer privateKey:v4 in KMS/HSM

Cutover:
  issuer signs NEW JWT with privateKey:v4
  verifier checks v4 AND permitted unexpired v3 tokens

After overlap:
  stop accepting v3 according to expiry/revocation policy
  retire/destroy private v3 when obligations allow
```

**Avoid misunderstandings:**

- Deleting private `v3` at the issuer **does not make old signatures mathematically invalid**.
- `kid` is a key-selection hint, not proof of token validity; verifiers still need issuer, audience, expiry, algorithm allowlist, claims, and trusted JWKS.
- Never fetch an arbitrary JWKS URL specified by an untrusted token.
- If v3 is compromised, apply **distrust/revocation and incident handling**, rather than leaving v3 verified just because "old tokens haven't expired."
- If the issuer Signs with v3 post-cutover, that is a **new-originator-use violation** identical to a writer Wrapping with v4 post-cutover.

### 22.2. HMAC and MAC Version Overlap

With HMAC, new MAC producers must move to secret v4, while verifiers may accept v3/v4 **within an approved bounded window**.

An HMAC verifier holding the raw secret can **create tags**, unless backed by a KMS/HSM capability truly restricted to `VerifyMac` without exporting material. Naming a secret `verify-only` in config provides zero enforcement.

### 22.3. Protocols Where Mechanical Policy Does Not Fit

TLS session traffic keys, ephemeral ECDHE keys, KEM public/secret keys, and password peppers have distinct lifecycles. Do not force one "Encrypt v2 / Decrypt v1" table across every key class:

- **TLS:** certificate/handshake/session-key rotation follows protocol rules and session resumption.
- **KEM:** public-key distribution must be authenticated; decapsulation private keys follow retention of ciphertext/handshake archives.
- **Password pepper:** changing a pepper may require rehashing on user login rather than a simple KEK rewrap.
- **Signing:** verification trust/PKI/revocation is more complex than historical decryption.

Even so, the overarching philosophy remains: **define originator vs. recipient operations, cutover, and dependent data** per primitive.

## 23. Incidents: When the New Key Fails or the Old Key Is Compromised

### 23.1. Classify by Exact Severity

| Incident | What Is Threatened | Handling |
| --- | --- | --- |
| v5 exists yet writer lacks IAM | New-write availability | Fix grant/policy; never fall back to v4 |
| Readers lack v5 support | Read outage on new data | Roll out reader support first; check schemas/grants |
| Writer still uses v4 past hard cutover | Originator-use policy violation | Fence stale producer; inspect affected records |
| v4 raw KEK exposed | Historical v4 wrapped DEKs at risk | Isolate, investigate, migrate/re-encrypt per exposure |
| v5 raw KEK exposed | New v5 records and DEKs at risk | Halt new use, provision v6, scope impact |
| KMS client credential exposed | API abuse despite non-exportable key | Revoke principal/grants; audit operations |
| DEK exposed | Data encrypted under that DEK at risk | Re-encrypt with new DEK as required |
| Envelope metadata version wrong | Records fail decryption | Trusted recovery; never brute-force keys |
| KMS region outage | Read/write/DR availability | Fail closed; approved failover and key continuity |
| v4 key destroyed prematurely | Lost restore path for old ciphertexts | Recover if valid provider/copies exist; never guess key from ID |

### 23.2. Short Runbook

1. Confirm **key ID/version, tenant/purpose, time window, operation, and principal**.
2. Distinguish **raw material exposure** from **unauthorized crypto API usage** or pure outage.
3. Isolate affected permissions/channels/producers; avoid disabling every key before assessing availability/retention.
4. Preserve KMS/HSM audits, broker logs, committed envelopes, IAM history, and provider operation IDs.
5. Identify affected records, wrapped DEKs, backups/exports, in-flight jobs, and other tenants.
6. Provision clean material/credentials if needed; verify reader readiness.
7. Cut over new writes to the approved key/epoch.
8. Rewrap/re-encrypt, roll over trust, or revoke per key class and exposure.
9. Test legacy reads, new writes, DR restores, and tenant isolation.
10. Destroy/close incident only once dependencies, legal holds, audits, and approvals are complete.

**Never use new-key provisioning rights to auto-delete old-key evidence.** Incident investigations may require preserving logs and snapshots under security workflows even after raw-material use is locked down.

## 24. Common Pitfalls

| Misconception / Anti-Pattern | Consequence | Correct Approach |
| --- | --- | --- |
| "Once `current` alias changed, all data moved to v5." | Old ciphertexts still depend on old material | New-write cutover is not data migration |
| "Readers should always use `current` too." | Cannot read historical ciphertexts | Resolve exact recorded key / provider blob |
| "Delete v4 right after cutover." | Old backups/archives cannot decrypt | Retain recipient-use until dependencies clear |
| "KMS auto-rotate means API exposes backing version." | Fake metadata written; broken routing | Follow provider contract |
| "Updating `kekVersion` in DB equals rewrapping." | Invalid wrapping/payload tags | Real crypto rewrap + atomic update |
| "Just use v4 if v5 is unavailable." | Violates cryptoperiod; may use compromised key | Fail closed; incident/approved emergency key |
| "Writer picks key ID from request." | Cross-tenant misuse / confused deputy | Trusted registry from authenticated context |
| "TLS/mTLS alone blocks wrong key usage." | Peer auth differs from IAM/key purpose | Enforce operation/resource/tenant policy |
| "Non-exportable KEK cannot be abused." | `Unwrap/Decrypt` APIs can still be abused | Least privilege, broker auth, audit |
| "One config reload is a hard cutover." | Stale pods/queues commit v4 | Epoch barriers / fencing / observability |
| "30s cache TTL guarantees zero old writes." | In-flight requests past barrier still commit | Commit-time policy gate or drain |
| "Pre-cutover enqueued requests can use v4." | Post-T new output uses retired key | Resolve current at execution per policy |
| "Changing nonce on retry makes it idempotent." | Duplicate encrypted records/charges | Transactional idempotency by operation/object |
| "Dual-writing v4+v5 is always safer." | More key copies, storage/mismatch risk | Only with explicit, approved protocol |
| "AES-GCM random nonces are guaranteed unique." | Collision risk under same key | Usage bounds, nonce strategy, monitoring |
| "AAD holds KEK version yet rewrap leaves payload untouched." | Payload tag fails | Stable payload AAD or re-encrypt/re-tag |
| "Rewrapping an exposed DEK fixes it." | Attacker still knows DEK | Evaluate re-encryption under new DEK |
| "v4 Unwrap post-cutover is a bug." | Readers need historical data | Separate recipient vs. originator operations |
| "No v4 calls seen means zero dependencies." | Offline backups/queues/external copies remain | Inventory + DR restore tests |
| "Rolling back to old code is safe." | Old readers fail on v5; writers revert to v4 | Preserve v5 read support and key policy |
| "Rotating all tenants at once is simpler." | Noisy-neighbor, quotas, and blast radius | Stagger by phase/cohort/tenant |
| "App logging `keyVersion=v5` suffices." | Metadata may disagree with actual Wrap | Reconcile provider/committed envelopes |
| "Valid key ID proves caller may Decrypt." | Authorization bypass | Business IAM + trusted registry |
| "Disabling CMEK clears plaintext caches." | Caches/exports may persist | TTL, eviction, contractual controls |
| "KMS `Decrypt success` means caller owns data." | Cross-tenant disclosure | Object-level authorization |
| "Zero errors means rotation succeeded." | Unmonitored writers/regions missed | Coverage audit and committed metrics |

## 25. Test Matrix for "Write with New Key"

| Group | Scenario | Expected |
| --- | --- | --- |
| **Provision** | Key v5 unapproved/disabled | Do not activate new-write |
| **Reader readiness** | Readers cannot parse v5 format | Block cutover or follow approved plan |
| **New write** | Writer creates object post-cutover | Actual Wrap/Encrypt under v5 |
| **Old write denial** | Attempt new Wrap under retired v4 | Deny/fence per policy |
| **Legacy read** | Read v4 record within retention | Succeeds under exact v4 key |
| **New read** | Read v5 record | Succeeds under exact v5 key |
| **Wrong version** | v5 envelope tampered to claim v4 | Authenticated Unwrap/tag fails |
| **Wrong tenant** | Tenant A submits B's ciphertext/keyRef | Deny before KMS/data |
| **Wrong object AAD** | Invoice A swaps object ID to B | AEAD tag/context fails |
| **Tampered payload** | Modify ciphertext/tag | AEAD decrypt fails |
| **KMS unavailable** | v5 Wrap/GenerateDataKey fails | Fail closed; never fall back to v4 |
| **Stale cache** | Pod keeps v4 past hard barrier | Commit rejects + retries under v5 |
| **In-flight race** | v4 Wrap finishes pre-cutover, commits after | Proper fencing/transaction policy applied |
| **Alias race** | Alias flips between Wrap and metadata fill | Envelope stores actual wrapping key |
| **DLQ replay** | Job enqueued on v4 executes post-cutover | New output uses approved v5 |
| **Duplicate retry** | Network timeout after v5 commit | Idempotently returns same record without duplicate |
| **Concurrent update** | Rewrap job and normal writer hit same object | CAS/atomicity prevents losing updates |
| **Migration** | Stable payload AAD, rewrap v4→v5 | Payload tag stays valid; new wrap context authenticates |
| **AAD with KEK ref** | Rewrap without updating payload tag | Test fails; demands proper migration |
| **DEK compromised** | Only rewrapped under new KEK | Finding: data compromise unaddressed |
| **KMS managed rotation** | Logical ID unchanged across internal rotation | Reader uses opaque provider blob cleanly |
| **Multi-region** | DR reader lacks v5 grants | Readiness gate and failover drill catch it |
| **Multi-tenant** | Tenant A cuts over, B does not | Tenant B reads/writes unaffected |
| **IAM** | Writer holds unneeded Unwrap | Negative test denies / remediates grant |
| **Reader deny** | Reader lacks object permission | No plaintext returned even if KMS could Unwrap |
| **Cryptoperiod** | Key v4 past new-use period | Blocks creating new ciphertexts |
| **Audit** | v4 commits post-barrier yet logs omit key ref | Audit coverage finding |
| **Metrics** | One cron writer omits epoch telemetry | Alert; never declare global completion |
| **Backup** | Restore v4/v5 snapshots | Decrypt/verify succeeds with approved DR access |
| **Destroy** | Live DB cleared v4 yet archives keep v4 | Destruction preflight blocks |
| **Rollback** | Old code cannot parse v5 | Reject rollback lacking read support |
| **Emergency key** | v5 compromised; provision v6 | New writes use v6; v5 data assessed |
| **Raw DEK logging** | Middleware prints `GenerateDataKey` response | Block/redact; incident response |

## 26. Production Checklist: Transitioning Writes to the New Key

1. **Define scope:** Rotating DEK, KEK resource, or provider-managed internal material?
2. **Purpose/algorithm:** New key matches tenant/environment/purpose—never use AES KEK to Sign JWTs?
3. **Originator period:** Defined cutoff date/epoch ending v4 new use and starting v5?
4. **Recipient period:** Do readers have policy for historical v4 without wrapping new data under v4?
5. **KMS semantics:** Alias, key ID, app version, and internal material version distinguished?
6. **Key custody:** v5 generated by CSPRNG/KMS/HSM per policy; KEK/private key never hardcoded?
7. **IAM:** Writers hold scoped v5 Wrap/GenerateDataKey; readers hold scoped v4/v5 Unwrap?
8. **Business authorization:** Checked tenant/object before cryptographic calls?
9. **Trusted registry:** Active key selected from authenticated source, never client input?
10. **Reader readiness:** All readers, restore tools, batch consumers, and regions understand v5?
11. **Envelope schema:** Stores exact actual key resource/version or compatible provider-native blob?
12. **Wrapping:** New DEKs wrapped under v5 on new writes; no raw plaintext KEK outside KMS?
13. **AAD:** Canonical tenant/object/key context matching scheme without breaking rewrap?
14. **Nonce:** Zero GCM nonce reuse under same DEK/KEK; usage bounds and multi-instance plan?
15. **Atomicity:** Wrapped DEK, ciphertext, nonce/tag, `keyRef`, and policy epoch committed together?
16. **Concurrency:** Fencing/epoch/commit gates for hard cutover, not just cache TTLs?
17. **All producers:** HTTP APIs, queue consumers, batch, DLQ, cron, backfill, partners, and DR writers transitioned?
18. **Idempotency:** Retries post-cutoff never create duplicates or write stale-version ciphertexts?
19. **No insecure fallback:** v5 outage never falls back to v4, HTTP, local hardcoded KEK, or disabled cert checks?
20. **Rollback:** Code rollback still reads v5; never re-enables v4 new-writes if policy forbids?
21. **Migration:** Historical rewrap/re-encryption scheduled separately, safely rerunnable, zero data loss?
22. **Key compromise:** Workflow distinguishes exposed KEK, exposed DEK, compromised API creds, and bad metadata?
23. **Key states:** `ACTIVE`, `DECRYPT_ONLY`, `DISABLED`, `DESTROYED` mapped accurately to provider/actual IAM?
24. **Multi-tenant:** Rotating tenant A never breaks tenant B's permissions or keys?
25. **Multi-region:** v5 ready in matching regions/replicas with proper DR permissions?
26. **Caches/sessions:** Stale refs, plaintext DEK caches, KMS/HSM handles, and expired grants handled?
27. **Audit:** Committed writes logged by actual ref/version, epoch, principal, key purpose, and outcome without secrets?
28. **Metrics:** Zero v4 new-writes post-barrier across **verified scope and coverage**?
29. **Canary:** End-to-end encrypt→commit→decrypt plus wrong-version/tag/tenant negative tests?
30. **Backups:** Live/archived/snapshot v4/v5 restores verified with proper key ring and AAD?
31. **Dependency inventory:** Records/backups/exports still needing v4 known before retirement?
32. **Destruction:** Legal holds, retention, copy inventory, approvals, and authoritative provider state verified?
33. **SoD:** Key creator, policy approver, alias changer, break-glass operator, and key destroyer separated?
34. **Capacity:** KMS ops, cost, throttling, DR bursts, and writer concurrency accounted for?
35. **Monitoring:** Alerts for stale writers, old-key new-use, decrypt errors, key mismatches, unexpected Sign/Wrap?
36. **Evidence:** Documented proof of rollout, tests, logs, commit barrier, and rollback/DR readiness?

## 27. Conclusion: New Writes and Legacy Reads Need Separate Orchestration

A successful key rotation is far more than creating **v5** and flipping `current`. **"Write with new key"** requires proving **every new record committed after cutover used key material authorized for originator use**, while readers still retain **historical keys authorized for recipient use** to read retained data.

To achieve this, build a **trusted key registry and exact key-version mapping**, separate **writer/reader IAM**, store **wrapped DEK + key ID/version + nonce/tag + AAD** in encrypted envelopes, synchronize all producers via **epochs/fencing/idempotency**, and validate through **KMS audits, committed records, negative tests, and DR restores**. When remediating historical data, **rewrap** changes the DEK's wrapping layer whereas **re-encrypt** replaces the DEK/ciphertext; neither happens automatically when an alias changes.

Finally, **never destroy an old key merely because its new-write period ended**. Old material may be destroyed only once dependency inventories, retention, backups/DR, key copies, incident/legal holds, and approvals are cleared. Separating **new write, historical read, migration, and destruction** protects new data under stronger policies without ever blinding yourself to your own historical data.
