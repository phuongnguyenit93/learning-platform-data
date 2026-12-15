# Data encryption key

## 1. The DEK is the key directly protecting data content

**Data encryption key**, abbreviated **DEK**, is the key used directly to encrypt data such as report contents, files, or a record group per chosen profile. In envelope encryption, the DEK itself is protected by another key, commonly called a **key encryption key** or **KEK**.

Conceptual relationship:

```text
Plaintext --encrypted with DEK--> Ciphertext

DEK --wrapped with KEK--> Wrapped DEK
```

Systems typically store ciphertext, wrapped DEK, and required metadata together. KEKs are managed inside a separate boundary such as KMS/HSM or an approved cryptographic service. When reading, authorized applications unwrap the DEK and use it to decrypt data per design.

This model is described in [Google Cloud KMS: Envelope encryption](https://docs.cloud.google.com/kms/docs/envelope-encryption). Platforms may vary in where DEKs are generated and management APIs; never treat one specific SDK flow as the sole definition of DEKs.

In security requirements design, the critical question is not just "do we use a DEK?" but which data scope the DEK protects, how it is generated and used, who can obtain its usable form, and what happens when keys or management services fail.

## 2. Distinguish DEK, KEK, and accompanying metadata

| Component | Role | Primary protection requirements |
| --- | --- | --- |
| Usable DEK | Directly encrypts/decrypts payload | Never store or expose outside permitted boundaries |
| Wrapped DEK | DEK protected via wrapping mechanism | Preserve integrity, bind accurately to payload and context |
| KEK or managed key | Protects DEKs | Manage permissions, lifecycle, state, and recoverability |
| Payload nonce/IV | Parameter of data encryption operation | Match construction, especially non-repeating under same key when required |
| Authentication tag | AEAD proof authenticating ciphertext/AAD | Verify prior to trusting plaintext |
| Key identity/version | Identifies key used to wrap or process | Match namespace and material actually used |
| Crypto profile | Algorithm, mode, parameters, and limits | Server/policy controlled; never client-chosen arbitrarily |

"Plaintext DEK" does not mean the key is human-readable text. It simply means key material is in its usable form, unprotected by the wrapping layer in the current context. Encoding those bytes in Base64 still leaves the key unencrypted.

A wrapped DEK is not a salt, password verifier, or public key. Confusing data types leads to flawed storage and lifecycle designs. Symmetric DEKs also do not need to be human-memorizable or derived from arbitrary application password strings.

## 3. Protection boundaries and threat model

### 3.1. Where is envelope encryption useful?

Suppose an attacker steals a storage copy containing report data. If the copy holds only ciphertexts and wrapped DEKs while unwrap permissions are controlled separately, stealing storage alone is insufficient to decrypt payloads.

Systems can also manage many DEKs across many data units using a smaller set of KEKs organized by tenant, purpose, or security domain. This limits blast radius if one DEK leaks and supports changing wrapping layers without necessarily reprocessing all data.

However, if a compromised service still holds permission to unwrap all DEKs, storage encryption alone does not prevent that service from decrypting within its rights. Combine data authorization, KMS permissions, workload isolation, auditing, and usage limits.

### 3.2. Assets to identify

A requirements dossier should name:

- Payload content requiring confidentiality and authentication.
- Usable DEKs inside memory or processing environments.
- Wrapped DEKs and payload-bound metadata.
- KEKs, versions, and unwrap permissions.
- Copies, backups, caches, and exported artifacts.
- Ability to read data during service or deployment-region outages.

The requirement "separate keys from data" must be understood accurately. Wrapped DEKs can sit alongside ciphertexts under envelope encryption; what requires boundary separation is usable key material or unwrapping rights, not blindly forcing every byte labeled `key` into another database.

## 4. Selecting the scope of a DEK

### 4.1. Scope dictates risk sharing

| Scope option | Potential benefit | What must be controlled |
| --- | --- | --- |
| One DEK per object version | Clean isolation per write, small blast radius | Wrapped key count, metadata, and management operations |
| One DEK per object across writes | Can reduce generation/unwrap calls | Nonces, total usage volume, and multiple writers |
| One DEK per bounded data group | Convenient for a workload | Group boundaries, time, message counts, and total bytes |
| One system-wide DEK | Less metadata | Huge blast radius and hard-to-bound usage; needs very strong justification if considered |

No performance gain automatically justifies unbounded DEK usage. Scope must fit algorithm, data, usage pattern, and policy. Tenant or user isolation must also be evaluated under authorization models rather than record counts alone.

### 4.2. Illustrative profile for sensitive reports

In this lesson, assume we select:

> Whenever publishing a new report revision, the service generates an independent DEK for that revision's payload. DEKs are never shared across another tenant's reports. Plaintext DEKs exist strictly inside permitted processing scope; storage keeps wrapped DEKs inside the envelope.

This is an illustrative choice, not a mandate that all systems use identical granularity. A DEK used for a single encryption can still be unwrapped many times to read data if policy allows; "single-use for encryption" does not mean decryptable only once.

If shifting to DEK caching or reuse, update requirements for nonces, message-count limits, volume, duration, and revocation. Never alter granularity as a local optimization while leaving the prior risk profile untouched.

## 5. Generating DEKs from approved sources

### 5.1. Generate locally then wrap vs. generate via managed service

Two common conceptual models:

```text
Model A:
  Approved key generator creates DEK locally
      -> KMS/HSM wraps DEK using KEK
      -> use DEK for payload per profile

Model B:
  Managed service generates DEK
      -> returns usable and protected forms per API
      -> application encrypts payload with DEK
```

For instance, [AWS KMS GenerateDataKey](https://docs.aws.amazon.com/kms/latest/APIReference/API_GenerateDataKey.html) can return a plaintext data key alongside an encrypted data key for use outside KMS per that API flow. [AWS KMS data keys documentation](https://docs.aws.amazon.com/kms/latest/developerguide/data-keys.html) also clarifies the application must use and manage the data key outside KMS in that model.

Never assume calling an API named KMS automatically encrypts payloads or tracks the full DEK lifecycle at the provider. Specify which steps the provider performs and which belong to the application or client-side encryption SDK.

### 5.2. Requirements for the generation source

DEKs must match the profile's type and length, originate from an allowed cryptographic mechanism, and carry explicit usage permissions. Never use passwords, usernames, timestamps, stringified UUIDs, or hardcoded keys as ad-hoc DEKs.

If the profile selects AES-256, keys require proper 256-bit material; a predictable 32-character string does not achieve that entropy. Key derivation, where used, needs an approved KDF and inputs—not truncating or hashing a business identifier.

Generation or wrapping failures must follow designed error paths. Never fall back to a system-wide shared DEK or store plaintext merely to make requests appear successful.

### 5.3. Determine KEK from permission-checked context

Applications must never take arbitrary key URIs from clients and use service KMS rights to generate or unwrap out-of-scope keys. Tenant, purpose, and environment must map to permitted keys in trusted registries or policies.

Key IDs stored in envelopes help pick the right historical key, not grant key usage permissions. Someone knowing tenant B's key ID must never trick the service into unwrapping for tenant B when authorized only for tenant A.

## 6. Write flow: from plaintext to complete envelope

### 6.1. Steps must be designed together

```text
1. Verify data write permission and tenant/purpose context.
2. Select permitted payload profile and KEK.
3. Generate fresh DEK per locked-down granularity.
4. Obtain wrapped DEK and actual identity used to wrap.
5. Encrypt payload with DEK using profile-compliant nonce/AAD.
6. Store envelope and metadata as a consistent unit.
7. Bound plaintext DEK retention time and clear application-managed copies.
```

Exact ordering may vary by SDK or construction, yet never publish encrypted payloads as successful without valid wrapped DEKs for readback. Ciphertext without recoverable DEKs causes data loss.

If blob storage and metadata sit in separate systems, use appropriate publication workflows, transactions, or compensating mechanisms. Never assume two separate writes automatically yield atomicity.

### 6.2. Sample envelope

```json
{
  "envelopeVersion": 1,
  "payloadProfileId": "report-aead-v2",
  "wrappingProfileId": "managed-key-wrap-v1",
  "wrappingKeyRef": "<identity-of-key-used-to-wrap>",
  "wrappedDekBase64": "<protected-dek-blob>",
  "payloadNonceBase64": "<profile-compliant-nonce>",
  "payloadCiphertextAndTagBase64": "<ciphertext-and-tag>",
  "contextSchemaVersion": 1
}
```

Values are placeholders, not real keys or ciphertexts. Never add a `plaintextDekBase64` field to the envelope. Base64 of a raw key remains a raw key in another encoding.

`wrappingKeyRef` must reflect the exact key or provider abstraction used. If encryption/wrapping passes through a mutable alias, never query the alias separately and stamp a version differing from the actual operation result.

If the provider embeds needed metadata inside its blob, keep the blob intact per API contract. Never parse undocumented internal structures and rely on them for recoverability.

### 6.3. Binding payload to the exact object

Context may involve tenant, object, revision, and purpose. Byte encoding of context must be versioned and deterministic; ambiguous string concatenation can let two parties parse differently.

With AEAD, payload AAD is authenticated, not encrypted. Never put secrets or personal data directly into context merely because it accompanies ciphertext. With KMS, some context can also appear in provider audit logs.

For example, [AWS KMS Encryption context](https://docs.aws.amazon.com/kms/latest/developerguide/encrypt_context.html) describes context as non-secret data cryptographically bound and required to match on decryption in supported operations. Context can assist policy conditions, yet never replaces application resource authorization.

On read, expected context must derive from established resources and policies rather than trusting every field in the envelope. Copying an envelope with its context onto another record must never grant read access at the new location.

## 7. Read flow: unwrap DEK then authenticate payload

Conceptual flow:

```text
Verify read permission on object/revision
    -> read and parse envelope within bounds
    -> verify profile and in-scope key reference
    -> request DEK unwrap using permitted rights and context
    -> decrypt payload with DEK
    -> verify tag/AAD
    -> return plaintext only after authentication succeeds
    -> end plaintext DEK usage scope
```

Never expose an API taking arbitrary wrapped DEKs and returning raw keys to clients solely because the service holds `Decrypt` rights. Unwrap paths must bind to authorized features and data; a service's technical rights never replace user permissions.

Successfully unwrapping a DEK also does not prove the payload is untampered. Payloads require profile-compliant authentication, with tags verified prior to trusting plaintext.

If ciphertext, tag, wrapped DEK, profile, or context is invalid, never fall back to shared keys or unauthenticated modes. Never iterate through every KEK in the system until finding something readable-looking.

Replaying an old valid envelope is a separate concern. If business logic must prevent rolling back to older revisions, maintain state or freshness evidence suited to the threat model. AEAD cannot automatically tell which record version is latest when an entire old envelope is replayed.

## 8. Nonces, AAD, and per-DEK usage limits

### 8.1. Nonces must be evaluated under the same key

With AES-GCM, non-repeating nonce rules apply per underlying key material. Checking only whether a nonce differs from the last request on one node is insufficient. Multiple writers, retries, or DEK caches widen the control scope.

Using a fresh independent DEK per write simplifies tracking encryption counts per key. Still, use proper libraries and nonce profiles; never build a process skipping checks based on "the key is probably different."

Two independent DEKs can safely share identical nonce values without colliding under one key. Conversely, relabeling a DEK or KEK while keeping identical key material does not reset nonce history.

Java AEAD requirements for unique IVs, AAD supply, and tag verification are detailed in [Java SE 21 Cipher](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/javax/crypto/Cipher.html).

### 8.2. Retries must not accidentally re-encrypt with stale key–nonce pairs

If an operation produced a complete envelope and a retry merely returns the stored result per an idempotency contract, that differs from executing a fresh encryption with the same DEK and nonce.

Designs must specify retry layers: DEK generation, wrap, payload encryption, or storage commit. Never wrap the entire function in a retry loop while pinning a single reused nonce in object state.

A profile may generate a fresh DEK/nonce on each new encryption attempt while enforcing business idempotency to prevent duplicate revisions. This choice must coordinate with storage rather than merely tweaking randomness sources.

### 8.3. Maintain budgets for message counts, total bytes, and time

Where DEKs are reused, lock down limits per construction and policy: encryption count, per-message size, total data, retention duration, and retirement triggers. Never extrapolate infinite usage from key bit length.

Payload AAD and wrapping context can differ. Profiles must specify which layer binds which fields; never let a rewrap step modify a field authenticated by the payload tag and then skip verification to read it.

## 9. Plaintext DEKs in memory and logs

### 9.1. KMS protecting KEKs does not mean DEKs stay off-host

When applications encrypt payloads, usable DEKs can enter normal processes or dedicated processing enclaves. Analyze this boundary rather than masking it with "all keys live in KMS."

Restrict copies, retention times, debug permissions, heap dumps, and diagnostics. Never log full return objects from data-key generation APIs if they can contain plaintext keys. Never put keys in exceptions, tracing attributes, message queues, or long-lived config variables.

Where using isolated environments or APIs keeping DEKs outside normal processes, reconcile architecture alongside corresponding attestation/permissions. Never assume all SDKs share those traits.

### 9.2. Minimize lifetime without promising absolute erasure where runtimes do not guarantee it

In Java, byte arrays under application control can be overwritten, yet providers or other layers may have made copies. Calling `Arrays.fill()` does not prove every copy across the runtime disappeared.

Requirements should mandate lifecycle management and matching evidence: use supported APIs where available, avoid converting raw keys to `String`, keep out of out-of-policy caches, and restrict diagnostic tools capturing secrets. Where stronger zeroization or non-exportability is needed, pick modules/architectures guaranteeing those properties.

Memory, key usage, and lifecycle issues are covered in the [OWASP Key Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Key_Management_Cheat_Sheet.html).

### 9.3. Caching DEKs changes the permission model

Caching plaintext DEKs cuts latency and KMS calls, yet extends how long and how widely keys persist inside applications. Disabling KEKs or revoking unwrap rights does not erase cached DEKs.

Where caching is permitted, specify TTL, entry limits, tenant/purpose boundaries, key usage budgets, invalidation, and behavior on permission change. Never key caches by an insufficiently namespaced ID or reuse another tenant's DEK via cache key collisions.

In this lesson's illustrative profile, plaintext DEKs are not retained beyond processing one object revision by default. Caching options require explicit decisions and matching evidence—not a default optimization tacked on later.

## 10. Java contract example for DEK lifecycle

A conceptual snippet expressing processing boundaries:

```java
// Types below represent illustrative application contracts.
// authorizedContext already verified tenant, object, revision, and purpose.
// keyService selects KEK/profile per policy, never arbitrary client URIs.

try (DataKeyLease dataKey = keyService.generateFor(authorizedContext)) {
    byte[] nonce = nonceSource.nextForNewEncryption(dataKey.identity());

    Cipher cipher = Cipher.getInstance(
            "AES/GCM/NoPadding", approvedProvider);
    cipher.init(
            Cipher.ENCRYPT_MODE,
            dataKey.secretKey(),
            new GCMParameterSpec(128, nonce));
    cipher.updateAAD(authorizedContext.payloadAadBytes());

    byte[] ciphertextAndTag = cipher.doFinal(plaintext);

    EncryptedEnvelope envelope = envelopeFactory.create(
            "report-aead-v2",
            dataKey.actualWrappingKeyIdentity(),
            dataKey.wrappedKeyBlob(),
            nonce,
            ciphertextAndTag,
            authorizedContext.contextSchemaVersion());

    repository.publishAtomically(
            reportId, expectedRevision, envelope);
}
```

This is neither standalone code nor an existing SDK with these exact type names. It illustrates required contracts:

- `DataKeyLease` carries a profile-compliant DEK paired with the wrapped blob for that exact DEK.
- Wrapping identity is the key actually used in the operation, not a separate alias lookup susceptible to races.
- Nonce source satisfies construction rules; the example profile uses 96-bit nonces and 128-bit tags.
- Context uses deterministic encoding and takes no permissions from client-asserted data.
- `publishAtomically` commits the full envelope under concurrency contracts.
- `close()` ends the lease and clears implementation-managed copies per published guarantees.

`try-with-resources` merely calls `close()`; it does not prove zeroization of keys, buffers, or providers. Relying on such guarantees in production requires corresponding implementation and environment evidence.

Calling layers also need plaintext size limits, timeouts, safe public error handling, and commit coordination. For large payloads, use purpose-built streaming constructions/SDKs; never emit unauthenticated plaintext inside a chunked decryption loop.

## 11. Authorizing generation, wrapping, and unwrapping

### 11.1. Separate duties where supported by platform

A write-only workload may need to generate and protect new DEKs without necessarily unwrapping historical DEKs. Read workloads need unwrap rights within authorized data scope. KEK administration is a separate duty.

Designs must map to actual provider and SDK capabilities. Never assign broad admin roles simply to silence missing permission errors, and never assume all APIs share identical permission sets.

| Illustrative principal | Capabilities to evaluate |
| --- | --- |
| Writer | Generate/protect DEKs for permitted purpose and tenant |
| Reader | Unwrap DEKs for data passing authorization checks |
| Migration worker | Read old and generate new within assigned dataset |
| Key administrator | Manage lifecycle/key policy per duty |
| Auditor | View metadata and matching events without raw keys |

### 11.2. Context assists binding; it does not prove data identity

If KMS policy checks `purpose=report`, the service must still verify whether the user may read that specific report. Attackers can know non-secret context values; access must never depend on merely echoing those strings.

Unwrap paths must control key namespaces, wrapped blobs, context, and related resources. Never act as a decryption proxy wielding service credentials broader than caller rights.

## 12. Rotation, rewrap, and compromised DEKs

### 12.1. Changing KEKs does not mean changing DEKs

Suppose payload is encrypted under DEK `D`, and `D` is wrapped under KEK `K1`. When moving to `K2`, the system can generate a fresh wrapped `D` under `K2` while keeping the old payload:

```text
Before: payload_C = Encrypt_D(payload)
        wrapped_D_1 = Wrap_K1(D)

After rewrap: payload_C unchanged
              wrapped_D_2 = Wrap_K2(D)
```

If the goal is merely swapping the key-management layer per policy, this fits. If `D` leaked, rewrapping the same `D` does not make the attacker forget `D`; re-evaluate data and rotate DEKs/re-encrypt per plan.

### 12.2. Replacing DEKs requires processing payloads

To transition content onto DEK `D2`, authorize reads/decryptions, generate fresh protection, new nonces, and new tags, and publish consistent envelopes. Merely renaming `dekId` or changing wrapping key references does not replace the DEK.

Migrations must prevent overwriting newer user writes, support reruns, and respect KMS/CPU/storage limits. Never store intermediate plaintext in temp files or unprotected logs.

### 12.3. Blast radius by key tier

An exposed DEK impacts the data it protected. An exposed KEK or compromised unwrap permission can affect many DEKs in scope. Actual blast radius depends on what data the attacker obtained, key versions, contexts, and permissions at that time.

Never collapse every key incident into "just rotate the KEK." Halt unauthorized access, scope impacted assets, replace needed layers, and handle potentially exposed data. Re-encrypting does not recall plaintext an attacker already stole.

## 13. Service errors, backups, and data deletion

### 13.1. KMS unavailability must have explicit behavior

If DEKs cannot be generated or unwrapped per policy, never return fallback plaintext or write unencrypted data. Distinguish transient retryable errors within contract from permission errors, disabled keys, or invalid ciphertexts.

Bound retries, timeouts, and concurrency to avoid KMS request storms. Reject envelopes with invalid sizes or profiles before expensive work where possible; never let clients trigger unbounded unwrap calls.

Where DEK caches are used, continuing during approved intervals must be an explicitly approved design with TTLs and permission bounds. It must never become an unbounded fallback after key revocation.

### 13.2. Backups need the full decryption chain

Reading post-restore requires ciphertexts, profile nonces/tags or metadata, wrapped DEKs, key identities/contexts, and still-valid KEK permissions. Backups containing payload ciphertexts without wrapped DEKs may be unrecoverable.

Conversely, never store raw DEKs beside ciphertexts merely for easier backup restores. Design key and permission recoverability within locked-down boundaries across regions, environments, key states, and recovery tools.

Restore tests must genuinely read sample data across multiple key eras rather than checking only that backup files exist or wrapped blobs look intact in length.

### 13.3. Never claim crypto-erasure from deleting one field

Deleting one object's wrapped DEK makes it unreadable through that live record, yet copies may sit in backups, replicas, caches, or external systems. A DEK may also be wrapped under multiple KEKs or exported via an allowed flow.

Where cryptographic erasure is required, inventory all copies able to recover keys/data and remaining assumptions. Never promise absolute deletion solely because a database `DELETE` succeeded.

Destroying a shared KEK for one record can also impact other data. DEK/KEK granularity and retention plans must be designed upfront; destroying decryption capability should never be improvised.

## 14. Verifiable security requirements set

| Code | Illustrative requirement | Expected acceptance evidence |
| --- | --- | --- |
| DEK-01 | Each payload/revision uses a DEK within approved scope and profile | Reconciliation of key generation flows, granularity, and metadata |
| DEK-02 | DEKs originate from approved cryptographic sources; never derived ad-hoc from identifiers | Code, config, and generation-source test inspection |
| DEK-03 | Plaintext DEKs never stored in envelopes, logs, or queues outside policy | Storage, response, tracing, and error checks |
| DEK-04 | Wrapped DEKs match exact payload and actual key/context | Swapped blob, key reference, and context tests |
| DEK-05 | Payloads authenticated before releasing plaintext | Altered ciphertext, nonce, tag, or AAD tests |
| DEK-06 | Unwrap executes only for authorized resources, tenants, and purposes | Unauthorized caller, out-of-namespace key, and cross-dataset tests |
| DEK-07 | Nonces and usage budgets apply per actual key material | Retries, multi-writer, DEK reuse, or cache tests |
| DEK-08 | Envelopes and metadata publish atomically per concurrency contract | Mid-flight errors, retries, and concurrent updates |
| DEK-09 | Plaintext DEK caches or leases have explicit scope, TTL, and revocation behavior | Request end, key disable, and cache expiry tests |
| DEK-10 | Rewrap is never treated as replacing DEKs or changing payload profiles | Before/after wrapper and content comparison |
| DEK-11 | KMS/key failures never cause plaintext storage or out-of-policy fallback keys | Timeout, missing rights, disabled key, and auth error tests |
| DEK-12 | Backup/restore and retirement preserve required recoverability | Restores across KEK/DEK eras and dependency checks |

A consolidated requirement may read:

> Each report revision uses an independent DEK per approved profile. Plaintext DEKs are used strictly inside authorized processing scope and never stored with data. Wrapped DEKs, ciphertexts, and metadata must remain consistent; unwrapping passes resource authorization and in-scope KMS/context checks. Unauthenticated payloads are never returned to users or consumed in business logic.

## 15. Acceptance plan and limits of evidence

The cases below are verification plans for a hypothetical platform, not test results executed on a real system.

| Case | Condition | Outcome to observe |
| --- | --- | --- |
| Valid write/read | Authorized user, matching profile and context | Reads back exact payload with complete envelope |
| Two revisions | Create two writes under per-revision profile | Two independent DEKs per generator, not reused via faulty caching |
| Exposed storage | Inspect object/database records | Zero raw DEKs; accurate wrapped DEKs and metadata |
| Wrong tenant | Caller presents another tenant's envelope | Never unwraps/returns out-of-scope data |
| Swapped wrapped DEK | Pair object A's key blob with payload B | Rejected as invalid payload |
| Altered key reference | Envelope points to another key or arbitrary alias | Untrusted inputs cannot unlock KMS rights |
| Altered context | Expected tenant/object/revision mismatches | Authentication or policy rejects at proper layer |
| Tampered payload | Flip bytes in ciphertext, nonce, or tag | Never emits unauthenticated plaintext |
| Encryption retry | Failure between key generation and commit | Never re-encrypts violating nonce policy or creates out-of-contract duplicates |
| Storage failure | Wrapped DEK or metadata fails to persist | Never publishes unreadable payloads |
| KMS failure | Timeout or permission denied | No plaintext/hardcoded key fallback; bounded retries |
| Lease/cache | Request finishes or revocation policy changes | DEK retention window and scope match contract |
| KEK rewrap | Same DEK rewrapped | Wrapping metadata consistent; never claims DEK changed |
| Replace DEK | Payload re-encrypted with fresh key | Fresh nonce/tag/envelope accurate; data preserved per contract |
| Restore | Backups spanning multiple key generations | Retained data reads cleanly under permissions and context |
| Data deletion | Inspect remaining decryptable copies | Never claims crypto-erasure beyond evidence |

### 15.1. Two different ciphertexts do not prove different DEKs

The same DEK with different nonces yields different ciphertexts. Therefore, never verify DEK granularity solely by comparing two encryption outputs.

Inspect generation-source contracts, call paths, caches, and observable metadata. Never dump raw keys to logs for comparison. If instrumentation is used in tests, restrict environments and never ship key-export methods to production.

### 15.2. Round-trips do not prove authorization or integrity

One successful encrypt/decrypt does not prove unauthorized callers are blocked, tampered payloads fail detection, or keys revoke on time. Negative tests and side-effect checks are needed rather than just asserting payload equality.

For errors after partial writes, inspect storage and job states. An error response does not prove the system refrained from publishing an unreadable object or mismatched envelope metadata.

### 15.3. Measure on actual execution paths

SDKs, providers, KMS policies, containers, and diagnostic tools shape how DEKs are handled. Evidence must bind to release and environment, including batch, export, or migration paths sharing those mechanisms.

Where requirements demand validated modules or specific zeroization guarantees, gather matching scoped evidence. Never extrapolate from "uses AES or KMS" to "the entire application plaintext DEK lifecycle satisfies those guarantees."

## 16. Compact requirements profile for DEKs

```text
Assets: report contents, plaintext DEKs, and recoverability.
Threats: exposed storage, DEK leaks in process/logs, unauthorized unwrap,
         envelope swapping, nonce reuse, and lost wrapped keys/metadata.

Granularity:
  - Illustrative profile uses one independent DEK per object revision.
  - DEKs protect data strictly within locked-down purpose/tenant.

Lifecycle:
  - Generated via allowed cryptographic source or matching management API.
  - Wrapped under KEK selected from trusted policy.
  - Retained in usable form only within approved processing scope.
  - Never logged, stored, or emitted as ordinary metadata.

Envelope:
  - Wrapped DEK, wrapping identity, profile, nonce, ciphertext/tag,
    and context schema must be accurate and consistent.
  - Both application and KMS/context permissions enforced.
  - Zero plaintext released before authentication succeeds.

Changes and recovery:
  - KEK rewrap differs from DEK replacement or payload re-encryption.
  - Caches, retries, migrations, and backups remain in policy scope.
  - Deletion/destruction claims never exceed copy-verification evidence.
```

DEKs deliver value when they establish clear content-protection boundaries managed from generation to end of use. Only when requirements connect DEK scope, unwrap authorization, envelopes, memory handling, and recovery does envelope encryption become a verifiable design rather than merely "encrypting a key with another key."
