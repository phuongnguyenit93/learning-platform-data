# Key versioning

## 1. Goal: knowing which key protected which data

A system can generate a new key successfully yet still suffer an outage because it does not know which key owns old ciphertexts, an alias silently shifted to different material, or nodes hold unsynchronized caches. Rotating keys without a clear versioning model easily causes loss of decryption capability, verification failures, or continued use of retired keys for new data.

**Key versioning** is the method of identifying and managing key generations across their usage lifecycle. It enables the system to select the key for new operations, locate the exact material for historical data, and enforce policies per generation.

An insufficiently clear requirement:

> Keys must be versioned and rotated periodically.

A more verifiable requirement:

> Every cryptographic output must reliably bind to the actual key material used, via immutable metadata or a ciphertext format managed by the cryptographic service. When transitioning to a new generation, new data must use the policy-designated version; old data remains readable or verifiable using its matching version while still permitted.

Versioning is one part of key lifecycle management; it does not replace secure key generation, authorization, nonce management, key material protection, or recovery. The context of these responsibilities is presented in the [OWASP Key Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Key_Management_Cheat_Sheet.html).

## 2. Distinguish logical key, material, version, and alias

### 2.1. Concepts that must not be used interchangeably

| Concept | Meaning | Conceptual example |
| --- | --- | --- |
| Logical key | Identifies a managed key purpose or resource | `report-note-key` |
| Key material | Secret or key pair performing cryptographic operations | Key bytes managed by KMS/HSM |
| Key version | An identified generation in the platform's model | Version 17 of a logical key |
| Alias or current pointer | A movable reference selecting the active key/version | `report-note-current` |
| Crypto profile | Algorithm, mode, parameters, and usage rules | `report-storage-aead-v2` |
| Envelope version | Format version of packaged data | `envelopeVersion: 1` |
| Record version | Business revision used for concurrency control | Revision 42 of a report |

A new alias pointing to the same material does not create a new key. Changing profiles or envelope formats likewise does not replace key material. Versioning dimensions must be stored and controlled according to their exact roles.

### 2.2. Aliases select the present; they are insufficient to describe the past

Suppose:

```text
Before transition:
  report-note-current -> key version 17

After transition:
  report-note-current -> key version 18
```

If an old record stores only the string `report-note-current` and reads always look up the current alias, the system may select version 18 to decrypt data created by version 17. An alias is useful for new operations, not immutable evidence of past operations.

Designs must store sufficient identity to read accurately later, or preserve intact ciphertext blobs carrying provider-managed metadata. Not every provider requires the application to store a separate integer version; the mandatory condition is that the link to the right material is never lost.

### 2.3. A version label must never silently change meaning

In an application model, if `key-version-17` already represented one generation, never reassign that label to completely different material to "avoid fixing data." Reusing labels can cause historical ciphertexts or signatures to be processed incorrectly.

IDs need appropriate namespacing: environment, provider or management domain, logical key, and generation. A bare string `v1` is insufficient when multiple tenants, issuers, or environments attach different meanings to it.

## 3. Do not force one version model onto every KMS

### 3.1. Explicit versions vs. internal material rotation under a stable resource

Key management services use different abstractions:

| Model | How the application must think |
| --- | --- |
| Key with explicit version resources | Can reference specific generations via provider API and format |
| Stable logical key with internal material rotation | Must not assume a stable key ID equals one material version |
| Alias pointing to another key resource | Must retain identity of the resource actually used, not just current alias |
| Application-managed local keys | Application must maintain registry, storage, and policy-compliant lifecycle itself |

Google Cloud KMS distinguishes keys from key versions and maintains a primary version for symmetric encryption. See [Cloud KMS resources](https://docs.cloud.google.com/kms/docs/resource-hierarchy).

For material rotation of an eligible AWS KMS key, the key resource and key ID can remain unchanged; AWS KMS selects the appropriate material when decrypting corresponding ciphertexts. Applications must not assume this mechanism works like an API allowing manual selection of arbitrary material versions. See [Rotate AWS KMS keys](https://docs.aws.amazon.com/kms/latest/developerguide/rotate-keys.html).

Azure Key Vault also uses explicit versions and guides storing the versioned key URI with data for decrypt/unwrap operations in corresponding designs. See [Configure cryptographic key auto-rotation in Azure Key Vault](https://learn.microsoft.com/en-us/azure/key-vault/keys/how-to-configure-key-rotation).

These illustrate model differences, not instructions to apply one SDK or format everywhere. During implementation, verify the exact key type, operation, API, and service version in use.

### 3.2. Requirements should state properties first, technology mapping second

Instead of rigidly mandating "every ciphertext must have an integer `keyVersion` column," write:

> Encrypted outputs must carry sufficient information to select the right decryption material within permitted key scope, including after rotation. This information is stored intact alongside ciphertext; if the provider manages it inside the blob, the application must not strip or alter that metadata.

Detailed design then specifies exact API attributes, data fields, and platform-appropriate evidence. This avoids an integer version column that looks complete yet fails to match the material actually used by the provider.

## 4. Per-version states must bind to operation types

### 4.1. Primary differs from enabled

A key version may remain usable for reading old data while no longer selected for new writes. Switching primary does not necessarily disable the old version.

An illustrative usage-intent matrix:

| Application state | New encryption or signing | Historical decryption or verification |
| --- | --- | --- |
| Prepared | Not yet for routine flows | Per preparation/verification workflow |
| Current for new use | Permitted for exact purpose | Permitted for exact purpose |
| Historical use only | Not used for new items | Permitted within scope and timeframe |
| Suspended | No | Per suspension policy and key type |
| Compromised | No | Per incident response decision; not trusted by default |
| Destroyed | No | Destroyed key material no longer usable |

These are application policy states, not a universal enum across all providers. A state such as `decrypt-only` may need enforcement via architecture, permissions, or wrappers rather than existing under the same name inside KMS.

### 4.2. Per-version permissions depend on platform

Do not assume every KMS permits independent IAM grants per version. For instance, Cloud KMS documentation notes IAM permissions apply at the key level rather than being controlled separately per key version. When restricting new creation under old generations, choose enforcement points aligned with platform capabilities.

If a key usage permission still covers multiple enabled versions, changing primary does not prove no path can select an older version. Designs must control version-selection APIs, invoked services, or separate logical keys when distinct permission boundaries are needed.

A requirement cannot be marked satisfied merely by a label in a registry if a principal can still directly invoke another path to encrypt with a generation retired from new use.

## 5. Metadata for directly encrypted data

### 5.1. Store identity alongside cryptographic output

For application-orchestrated direct encryption, a conceptual envelope may look like:

```json
{
  "envelopeVersion": 1,
  "profileId": "report-storage-aead-v2",
  "keyVersionRef": "prod/report-note-key/versions/18",
  "contextEncodingVersion": 1,
  "nonceBase64": "<profile-compliant-nonce>",
  "ciphertextAndTagBase64": "<encryption-output>"
}
```

This is sample data with placeholders, not real ciphertext or a standard resource ID of any provider. Fields, encoding formats, and bounds must be specified in the real schema.

The profile dictates algorithm and parameters; the key reference identifies a key within permitted domains. Never allow `profileId` to become an arbitrary transformation name or `keyVersionRef` to become a URL fetched automatically by the server.

### 5.2. Metadata must be authenticated at the right layer

Altering a key reference or context must not trick the application into accepting ciphertext for another tenant. Bind data identity, purpose, profile, and critical metadata using construction or provider authentication mechanisms.

With AEAD, AAD can deterministically bind byte-encoded context. On read, expected context must come from the authorization-checked resource rather than solely from an attacker-modifiable envelope.

Successfully decrypting with some key is not enough. The system must also know it is an authorized key for that exact tenant, purpose, and dataset.

### 5.3. Write body and metadata atomically

Ciphertext, nonce, key identity, and profile must be persisted as a consistent unit. Never write new ciphertext while leaving an old `keyVersionRef` behind because a subsequent update failed.

When storing blobs in object storage and metadata in a database, use appropriate publishing workflows, transactions, or coordination mechanisms. Only objects completed with matching metadata may be treated as readable data. Do not assume two independent writes yield atomicity.

## 6. Avoiding races when selecting versions during rotation

### 6.1. Two looks at an alias can see two generations

An error-prone flow:

```text
1. Read current alias, sees version 17.
2. Alias switches to version 18.
3. Call encrypt via current alias; actual operation uses version 18.
4. Store ciphertext alongside version 17 metadata read in step 1.
```

The result is a record labeled with the wrong key material. This bug may appear only during rotation, escaping earlier single-key encryption/decryption tests.

Two conceptual ways to avoid it:

- Resolve a specific permitted version, hold that reference, and execute the operation using that exact chosen version where APIs support it.
- Call an API that selects current and returns the actual key identity used directly from the operation result, or keep intact the provider-guaranteed self-describing blob.

Never infer a ciphertext's version from a separate alias lookup before or after the operation.

### 6.2. Java contracts should return results paired with identity

An illustrative service-layer snippet:

```java
// Types and methods represent illustrative application contracts.
EncryptionResult result = cryptography.encryptCurrent(
        authorizedContext, plaintext);

encryptedRecords.storeAtomically(
        recordId,
        expectedRecordVersion,
        result.envelopeBytes(),
        result.actualKeyIdentity(),
        result.profileId());
```

`encryptCurrent` must return a result carrying the identity matching that exact encryption; the method name does not guarantee this by itself. `storeAtomically` must have explicit storage and concurrency semantics, not a wrapper firing separate writes.

If the provider does not expose material versions at the application level, `actualKeyIdentity` can represent identity per the provider's abstraction, while historical material selection lives inside the preserved envelope/blob. Never invent a fake version number just to satisfy an interface.

Raw key export is unnecessary to record identity. Version references and key material are separate data; pulling key bytes out of an HSM solely to tell "which version is in use" can break protection boundaries.

### 6.3. Rotation does not reset nonce conditions on the same material

GCM requires non-repeating IVs/nonces when encrypting under the same key. Changing an alias, renaming a version label, or re-importing identical material does not restart that condition from scratch. This requirement is noted in the [Java Cipher API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/javax/crypto/Cipher.html).

If reinstating an old version for new writes, account for both nonce history and usage budget of that material. Never reinitialize a counter from zero merely because the version was promoted again.

Key copies sharing identical material across regions or environments must also be evaluated by construction. Different labels do not make them cryptographically independent keys.

## 7. Switching versions for new writes in multi-node systems

### 7.1. Separate key-selection cutover from commit cutover

Suppose `T0` is when `current` switches from 17 to 18. A request may have selected version 17 before `T0` yet finished writing after `T0`. Contracts must clarify whether that is permitted during a drain window.

Two requirements have distinct meanings:

```text
A. All new key selections after T0 use version 18.
B. All records committed after T0 must be encrypted with version 18.
```

Requirement B is stricter and may require generation/epoch tracking, fencing, or atomic checks at data publication. Simply switching an alias does not guarantee B across every running writer.

If a transition window is accepted, publish its duration, in-flight request scope, and how un-updated writers are detected. Never describe a cache TTL as an "instant" guarantee while old requests can still continue.

### 7.2. Current caches and per-version caches play different roles

| Cache type | Risk to control |
| --- | --- |
| Current pointer | Nodes keep picking the old generation after cutover |
| Per-version metadata | Using stale permission or policy states |
| In-memory key material | Disabling in KMS may not stop local operations immediately |
| Verification public keys | Unaware of new key or still trusting revoked key |
| Negative cache for unknown IDs | Valid new key treated as nonexistent for too long |

Cache keys must be properly namespaced, not just `v18`. Refresh rules, TTLs, invalidation, and source-unavailability behavior must tie to revocation and availability requirements.

If caching raw keys is allowed, retention time and usage must be explicitly evaluated. Never claim disabling a version in a managed service instantly erases copies held inside processes that fetched the key earlier.

### 7.3. Track legacy writers with evidence

Record counts of new operations by logical key, provider-appropriate version identity, purpose, release, and node group. Absence of decryption errors does not prove every node switched new writes to version 18.

A useful alert detects new creation operations using generations no longer permitted past the committed cutoff/window. Separate legitimate historical reads from writers still using retired generations.

## 8. Reading historical data: pick exact version, never latest

The read flow must:

```text
Verify permission on resource
    -> parse envelope within bounds
    -> verify profile and permitted key namespace
    -> determine version or let provider handle blob per contract
    -> enforce key state/purpose
    -> decrypt and authenticate
    -> release plaintext only after success
```

Never use `current`/`latest` in place of record metadata. Never loop through every key in the system when a version is missing or a tag mismatches. Trying all keys masks metadata corruption, inflates cost, and can open out-of-scope decryption paths.

A key version is not a caller credential. Someone knowing a version ID must still pass data read authorization and key usage permissions per architecture. A service holding KMS rights must not act as a "confused deputy" accepting arbitrary key references and decrypting on any client's behalf.

Unknown keys, disabled keys, missing permissions, corrupted metadata, and invalid ciphertexts must be handled per contract. Never fall back to plaintext or a hardcoded backup key to keep responses succeeding.

## 9. Multi-layer versioned envelope encryption

### 9.1. Distinguish DEK and KEK

In envelope encryption, the DEK protects payload; the KEK or managed key wraps the DEK. An envelope may conceptually contain:

```text
payloadProfileId
payloadNonce
payloadCiphertextAndTag
wrappedDataKey
wrappingKeyIdentity
wrappingProfileId
envelopeVersion
```

The wrapping key version is not necessarily the data key version. A DEK can be rewrapped under a new KEK while the payload stays unchanged.

### 9.2. Rotation, rewrap, and re-encrypt are not the same task

| Operation | Primary change | Does not automatically prove |
| --- | --- | --- |
| Create/promote key version | Material selection for new operations | Old data moved to the new generation |
| Rewrap DEK | Wrapping layer of data key | Payload changed DEK, mode, or profile |
| Re-encrypt payload | Data content protection | All backups and old access were handled |

Both [Google Cloud KMS key rotation](https://docs.cloud.google.com/kms/docs/key-rotation) and [AWS KMS rotation](https://docs.aws.amazon.com/kms/latest/developerguide/rotate-keys.html) note that key rotation does not automatically re-encrypt already-protected data. Application properties must be determined by whichever layer is being transitioned.

If a DEK was exposed, changing only the KEK and rewrapping the same DEK does not remediate an attacker holding that DEK. If the goal is merely changing the management wrapping layer per policy, rewrapping may suffice without decrypting the full payload.

### 9.3. Metadata changes must align with authentication layers

To support rewrapping without reprocessing payloads, designs should not accidentally bind a mutable KEK reference into the payload's immutable AAD while expecting header-only updates.

Profiles must specify which metadata binds at the payload layer, which is protected by the wrapping mechanism, and how they are written consistently. Never edit an authenticated field and skip tag checks just "for compatibility."

During rewrap, update the wrapped DEK and wrapping key identity as a single unit. If records change concurrently, concurrency controls are needed so one revision's wrapped DEK is never paired with another revision's payload.

## 10. Key versioning for signatures and tokens

### 10.1. New public keys must reach verifiers before broad use

An illustrative signing key rollover flow:

```text
Generate new signing key and metadata
    -> publish new public key via trusted channel
    → verify verifiers received the key per cache policy
    -> begin signing anew with new generation
    -> retain old public key for still-accepted data
    -> stop trusting or archive per locked-down conditions
```

There is no need to retain old private keys solely to verify signatures if the model only requires public keys. New signature creation rights and historical verification capabilities have different lifecycles.

How long to retain public keys or accept old keys depends on signed object lifetimes, permitted clock skew, caches, and revocation policies. A long-archived document does not share the lifecycle of a short-lived access token.

### 10.2. `kid` is a selector, not proof of trust

In JWK/JWS, `kid` helps match a key, including during rollover. [RFC 7517, Section 4.5](https://www.rfc-editor.org/rfc/rfc7517.html#section-4.5) describes this role. Applications should apply namespacing and differentiation rules matching their key set, avoiding reusing a `kid` for new material in ways that make still-valid data ambiguous.

Key lookups must stay within configured issuers or trust domains. Never treat `kid` as a file path, concatenated query, or arbitrary KMS URL. Lookup risks and trusting URLs like `jku`/`x5u` are detailed in [RFC 8725, Section 3.10](https://www.rfc-editor.org/rfc/rfc8725.html#section-3.10).

An unknown `kid` must never lead to skipping signature verification. Refreshing key sets from trusted sources with bounded rate limits and caching is acceptable, yet never trigger unbounded fetches for every attacker-supplied value.

### 10.3. Routine rotation differs from compromised key response

During routine rotation, systems may keep an overlap window so valid old data continues verifying. Upon compromise, policy may require ending trust sooner and invalidating certain tokens or signatures.

Never keep a compromised key trusted merely because a cache TTL has not expired. At the same time, revocation requirements must be feasible for the architecture: local caches, offline verifiers, and distributed key material affect how fast decisions propagate.

Versioning helps identify scope, yet does not recover lost secrets or distinguish every forged signature created using a compromised private key. An asset-appropriate incident response workflow is required.

## 11. Version-aware migration, backups, and recovery

### 11.1. Know which dataset still depends on each generation

Inventories must support identifying ciphertexts, wrapped DEKs, signatures, or backups still depending on a key identity. Designed metadata and tracking ledgers can serve this purpose without scanning plaintext.

Do not count only online data. Backups, snapshots, archives, long-lived caches, or partner exports may still need old generations. Zero decrypt requests in a week does not prove a key is no longer needed.

### 11.2. Migration must be atomic and resumable

A record migration flow can read under the old version, create a new envelope under the current version, and update only if the record version has not changed. On mid-flight errors, never publish mismatched metadata and body.

Progress tracking must distinguish migrated, unmigrated, failed, and concurrently modified records. Never log "migrated" before commit completes. Rerunning must never lose data or regress records back to old versions.

If migration tools execute many encryptions, they must still honor usage budgets and nonce policies. KEK rotation does not reset usage budgets of reused DEKs.

### 11.3. Restores must not arbitrarily roll current pointers backward

A database backup may contain an older registry state while KMS and writers have already moved to a newer generation. Restoring and overwriting `current` with an old value can cause the system to create new data with a disallowed key.

Designs must establish the control plane's source of truth, version reconciliation, and conditions enabling writers post-restore. A read-only period or capability check before opening writes may be needed depending on risk.

If backing up or transferring material to another environment is permitted, preserve accurate mappings and provenance. Re-importing identical material must not be labeled rotation to an independent key that resets nonces/counters. If material truly differs, never reassign historical identities pretending old data still matches.

### 11.4. Disable and destroy have distinct consequences

Disabling may be temporary depending on provider capabilities; destroying key material can make data unrecoverable. Retirement conditions must rest on datasets, backups, retention periods, and incident needs—not solely key age.

Destruction decisions must be governed as data-impacting changes. Versioning should clarify impact beforehand rather than merely producing a list of old keys.

## 12. Implementable security requirements set

| Code | Illustrative requirement | Expected acceptance evidence |
| --- | --- | --- |
| KEY-VER-01 | Each generation has an unambiguous identity within its trust domain | Registry, namespaces, provider mappings, and sample data |
| KEY-VER-02 | Cryptographic outputs bind to the exact key actually used | Rotation races occurring between resolution and execution |
| KEY-VER-03 | New writes select `current` per locked-down cutover semantics | Multi-node writers, caches, and in-flight requests |
| KEY-VER-04 | Historical reads never select `latest` instead of exact metadata | Old ciphertexts across multiple rotations |
| KEY-VER-05 | New creation and historical read permissions are enforced per platform capability | Direct and adapter attempts to use old versions |
| KEY-VER-06 | Metadata, ciphertext, and wrapped keys are written consistently | Mid-flight errors, concurrency, and migration reruns |
| KEY-VER-07 | Unknown or out-of-scope key references are rejected | Other tenants, other purposes, arbitrary aliases, and nonexistent IDs |
| KEY-VER-08 | Caches do not extend revocation decisions past permitted bounds | Disable/compromise while caches remain warm |
| KEY-VER-09 | Rotation, rewrap, and re-encrypt have distinct goals | Reconciliation of payload profiles, DEKs, and wrapping identities |
| KEY-VER-10 | Restores preserve readability and never open writes with disallowed generations | Database/KMS/control-plane recovery drills |
| KEY-VER-11 | Version retirement/destruction reconciles still-dependent data | Online data, backups, artifacts, and retirement approvals |
| KEY-VER-12 | Audits record exact identities and operations without leaking key material | Comparison of creation, promotion, usage, and retirement events |

A complete requirement may read:

> The service must store sufficient metadata or provider blobs to identify the exact key material for every output. Switching `current` does not alter the meaning of historical identities. New creation, historical reads, and revocation are controlled per purpose; writers, caches, and restore tools must adhere to the same cutover and lifecycle contracts.

## 13. Acceptance plan across version transition scenarios

The following cases constitute a verification plan for a hypothetical platform, not an execution report on a concrete project.

| Case | Setup | Observed outcome required |
| --- | --- | --- |
| Pre-rotation | Create data using generation 17 | Stored identity matches encryption and reads back cleanly |
| Post-rotation | `current` switches to 18 | New writes use 18 per policy; 17 data still reads if permitted |
| Alias race | Switch `current` between resolution and operation | Output actually encrypted with 18 is never labeled 17 |
| In-flight writer | Request starts before cutover, commits after | Matches locked-down drain or commit-fencing rules |
| Stale cache node | One node holds old `current` | Does not exceed allowed window; lagging writer detected |
| Read with latest | Try substituting `current` for old metadata | Wrong path never acts as a successful fallback |
| Unknown ID | Envelope or token carries unfamiliar key ID | Rejected/refreshed within policy bounds; never tries all keys |
| Wrong tenant/purpose | Key exists yet sits out of scope | Metadata does not unlock key usage rights |
| Modified metadata | Alter profile, context, or key reference | Data rejected in wrong context |
| Old version still enabled | Try using directly for new writes | Historical-only intent enforced per architecture |
| Disable/compromise | Key previously cached | Revocation latency and error paths match contract |
| Rewrap | Swap only DEK wrapper | Wrapped key and metadata consistent; never claims payload key changed |
| Migration error | Interrupt before/during commit or concurrent update | Zero data loss, zero half-migrated records |
| Signature rollover | New public key published and signing key switched | New key accepted per policy; old key has appropriate overlap |
| Negative cache | New `kid` once treated as unknown | Not rejected past designed TTL |
| Restore | Old backup, current KMS/control plane | Reads retained generations cleanly; never regresses write policy |
| Copied key material | Two identities sharing material via allowed process | Nonce constraints never reset solely due to new name |
| Retirement | Version with/without backup dependencies | Retirement decision backed by complete evidence |

### 13.1. Do not test only single-process encrypt/decrypt

A pre-rotation round-trip proves only the simplest scenario. Version transition, stale caches, network errors, races, and multi-generation data are needed to verify versioning requirements.

If the provider manages versions inside blobs, tests must preserve blobs intact and verify reads post-rotation via provider APIs. Do not parse undocumented internal structures to build brittle evidence.

### 13.2. Test prohibited behaviors

Include cases attempting new writes with historical-only generations, using out-of-trust-domain key IDs, and reading with tampered metadata. Working happy-path version cases alone do not prove restrictions hold.

For rejected requests, inspect storage and side effects, not solely error codes. An error response returned after data was already written under an unpermitted key remains a violation.

### 13.3. Evidence must not contain raw keys

Record profiles, providers, policy-compliant version references, releases, timestamps, and operation types. Never dump key bytes, plaintext, or real tokens solely to prove version selection.

Metadata still requires access control because it can reveal architecture or data scope. Metric labels should have bounded cardinality; never feed arbitrary request key IDs into unbounded labels.

## 14. Monitoring and governing version changes

Critical events include creating/importing versions, promoting `current`, altering permissions, suspending, marking compromised, rewrapping, migrating, and retiring/destroying. Events must link actor, logical key, provider-appropriate identity, purpose, outcome, and change identifier.

An audit record for `promote` does not prove all writers use the new key. Cross-check usage telemetry and cutover conditions. Conversely, ongoing decrypts under old versions may be legitimate historical reads rather than a rotation bug.

When switching providers or key models, update schemas, identity mappings, permissions, caches, and recovery paths. Never force one platform's stable key ID to carry the semantics of another platform's version resource.

If an exception permits continued new writes with an old generation, record scope, owner, expiration, and risk assessment. Never turn a temporary alias rollback for incident mitigation into indefinite use of a legacy key.

## 15. Compact requirements profile for key versioning

```text
Assets: encrypted data, wrapped DEKs, signatures, and recoverability.
Threats: lost key mappings, alias races, out-of-policy reuse of old generations,
         ineffective revocation, or destroying keys with active dependencies.

Identity:
  - Separate logical key, key material, version, alias, profile, and envelope.
  - Historical identities never silently reassigned to different material.
  - Ciphertext/blobs and metadata accurately reflect the operation executed.

Usage:
  - New writes follow `current` and locked-down cutover semantics.
  - Historical reads use exact identity, never `latest` as substitute.
  - Permissions by purpose/tenant and KMS capabilities enforced clearly.
  - Caches and nonces never reset solely due to renaming or re-promotion.

Lifecycle:
  - Rotation does not automatically mean DEK rewrap or data re-encryption.
  - Migration, rollback, and restore preserve metadata/body consistency.
  - Retirement rests on online, backup, and artifact inventories.

Verification:
  - Pre/post-rotation data; alias races; multi-node; stale caches.
  - Out-of-scope key IDs; revoked states; migration and recovery.
  - Evidence proves right key identity without exporting key material.
```

Key versioning proves its value when the system accurately identifies material already used, selects the right generation for new operations, and preserves historical processing per policy. Version numbers in configuration files are insufficient; verifiable contracts for metadata, authorization, cutover, and recovery across the entire processing path are required.
