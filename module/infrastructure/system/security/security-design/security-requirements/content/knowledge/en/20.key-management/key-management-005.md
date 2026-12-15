# Key rotation

## 1. Purpose and scope

Key rotation is the process of bringing new key material into use and adjusting how the system uses the old key according to a defined policy. A rotation may create a new version within the same key resource or create a new key resource and transition consumers to it.

Rotation is not merely generating an extra key. The system must switch new operations accurately, retain the ability to process old data that is still needed, control caches and un-updated components, and end usage of the old key at the right time.

In security requirements design, saying "keys are rotated periodically" does not specify completion criteria sufficiently. We need to know which key type is rotating, the risk-reduction goal, the impact on old data or signatures, and what evidence confirms the entire process.

After this lesson, learners can:

- Distinguish rotation from re-encryption, rewrap, disabling, and destruction.
- Specify when to stop using an old key for new operations while continuing to process historical data under policy.
- Design transitions for data encryption keys, key-wrapping keys, and signing keys.
- Handle caching, concurrency, retries, backups, and recoverability.
- Write acceptance criteria for routine rotation and rotation upon suspected key compromise.

This lesson uses versions `v1` and `v2` to describe the logic. Actual APIs and states of individual KMS/HSM offerings may differ from this model; do not assume all products expose or manage key material versions in the same way.

## 2. Concepts that must be distinguished

### 2.1. Key identity differs from key material

Key material is the actual secret or cryptographic value pair used in operations. Key IDs, aliases, and URIs are how the system references or selects keys per platform contract.

Renaming a key or updating a label does not automatically create new key material. Conversely, a provider may replace key material while keeping the same key resource identifier.

For instance, AWS KMS describes rotating key material inside the same logical key and automatically selecting the matching material when decrypting old ciphertexts. Therefore, one cannot conclude no rotation occurred merely because the Key ID stayed constant. [AWS KMS: Rotate keys](https://docs.aws.amazon.com/kms/latest/developerguide/rotate-keys.html)

### 2.2. Operations with distinct effects

| Operation | What changes | What must not be inferred automatically |
| --- | --- | --- |
| Rotation | Key material/version or key selected for subsequent use | Old data has been re-encrypted |
| Re-encryption | Data is protected anew using a target key or profile | All historical copies have disappeared |
| Rewrap | A DEK's wrapper is changed to another KEK | The DEK itself or content encrypted under it changed |
| Disable/restrict usage | System disallows using the key for some or all operations | Key material has been permanently deleted |
| Revocation | Changes acceptance or key usage rights per policy | All caches or external parties received the change immediately |
| Destruction | Eliminates key material per platform capabilities and workflow | No data still needs that key for recovery |

A plan may include multiple operations, yet must record their sequence and conditions clearly. Do not use the word "rotate" to obscure merely changing an alias or to implicitly include an unverified key deletion step.

### 2.3. Protection creation period vs. old data processing period

NIST distinguishes the time during which a key is used to apply protection from the time during which the corresponding key is used to process already-protected data. The two periods can differ—for example, stopping signing with a private key while keeping signature verification with the public key. [NIST SP 800-57 Part 1 Rev. 5](https://nvlpubs.nist.gov/nistpubs/specialpublications/nist.sp.800-57pt1r5.pdf)

In an encryption application, this can be expressed as policy: no longer use `v1` for new data, yet continue allowing decryption of `v1` records remaining within retention and authorized scope.

Do not treat every key past its new-protection creation period as immediately eligible for deletion.

## 3. When rotation is needed and realistic goals

### 3.1. Policy must bind to key type and risk

Factors to consider include algorithm/profile, invocation count, data volume, key protection strength, distribution extent of key material, and impact if a version is exposed. NIST discusses cryptoperiods based on risk and usage conditions rather than an arbitrary calendar milestone. [NIST SP 800-57 Part 1 Rev. 5, Section 5.3](https://nvlpubs.nist.gov/nistpubs/specialpublications/nist.sp.800-57pt1r5.pdf)

A policy may trigger rotation based on time, usage count limits, or an event altering trust levels. When multiple limits exist, specify whichever triggers first initiates the transition.

A number like "90 days" only makes sense when tied to a concrete key type, scope, and rationale. Do not apply a single cycle to DEKs, KEKs, signing keys, and all secret types and assume all share equal protection.

### 3.2. Routine rotation differs from compromise handling

Routine rotation may permit an overlap window and continued reading under the old key. When key exposure is suspected or confirmed, that overlap window may no longer be appropriate.

Incident plans must assess who may have obtained key material, ciphertexts, wrapped DEKs, or related signatures; and whether writes must halt, reads be restricted, data re-encrypted, or signature acceptance revoked.

Do not automatically apply a slow scheduled transition plan to a key suspected of compromise. Likewise, do not delete a key instantaneously while ignoring data loss of retained records; actions must follow evidence-backed response decisions.

### 3.3. Rotation does not revoke an already-extracted key copy

If an adversary already obtained the old key and old ciphertexts, switching the active key in the system does not take away their ability to compute over those copies.

Similarly, re-encrypting managed data does not delete data or key copies residing outside controlled boundaries. Requirements must state accurate goals: protecting subsequent operations and data, reducing reliance on the old key, or restoring boundaries for data still under management.

### 3.4. A new certificate is not necessarily a new key

Renewing a certificate may still reuse the same key pair. If the goal is replacing key material, confirm the key pair itself was replaced, not merely the certificate validity period or alias name.

If rotation accompanies an algorithm or profile change, a separate compatibility plan is needed. Replacing key material and changing how ciphertext is interpreted are two distinct changes.

## 4. State model and permitted operations

### 4.1. Illustrative states for an encryption key

| Logical state | Encrypt new data | Decrypt existing data | Meaning |
| --- | --- | --- | --- |
| PREPARED | Not used for production data | Verified only within permitted preparation scope | New key generated but not yet activated |
| ACTIVE_FOR_NEW | Permitted within authorization scope | Permitted within authorization scope | Version selected for new operations |
| DECRYPT_ONLY | No | Permitted per old-data policy | Creation window for new protection has ended |
| DISABLED | No | Not in this online flow | Temporarily suspended or usage blocked |
| DESTROYED | No | Cannot rely on destroyed material | Final step requiring prior sufficient evidence |

This is an application policy model, not universal standard state names across all KMS providers. A product may require combining key state, API permissions, and service logic to achieve the same conditions.

"Compromised" should be treated as a risk condition capable of altering policy, not a normal state that automatically reverts to active simply because a rotation job completed.

### 4.2. Typical transition sequence

```text
Prepare v2 and verify usability
    → distribute necessary permissions/configurations
    → switch new operations to v2
    → stop v1 for new operations at effective cutoff
    → process data still depending on v1 per plan
    → verify v1 end-of-use conditions
    → disable or destroy per approved policy
```

Historical data reads may continue using `v1` while new data uses `v2`. Read paths must select the right version from controlled data attributes rather than trying decryption across every key visible to the service.

### 4.3. Effective cutoffs must be concrete

Suppose a system allows up to 120 seconds for configuration propagation from `v2` activation. That number is illustrative, not a universal standard.

Policy may require: every new encryption operation starting after that cutoff must use `v2`. Separately define how already-started requests, running jobs, or uncommitted records are handled.

If the stronger goal is "no `v1` ciphertext committed after the cutoff," checking the key solely at request start is insufficient. Enforcement at the appropriate commit point or draining old operations per design is needed.

## 5. DEKs, KEKs, rewrap, and existing data

### 5.1. Two key tiers of envelope encryption

```text
Content ── encrypted with DEK ──> ciphertext

DEK ── wrapped with KEK version v1 ──> wrapped DEK v1
```

When rotating a KEK to `v2`, DEKs may need rewrapping to produce new wrapped DEKs. Content continues using the same DEK when only rewrap is performed.

A KEK rotation schedule does not substitute for DEK usage limits. If a DEK needs replacement due to usage limits or exposure risk, a plan is required for the DEK itself and the data it protects.

### 5.2. Do not assume KMS re-encrypts all data automatically

AWS KMS states clearly that rotating a KMS key does not rotate already-created data keys and does not automatically re-encrypt protected data. Changing key material at the KMS tier does not fix an exposed DEK. [AWS KMS: Rotation and data](https://docs.aws.amazon.com/kms/latest/developerguide/rotate-keys.html)

For Google Cloud, CMEK documentation also distinguishes behavior across integrated services: some services update DEK wrapping for existing data, while others use the new version only for subsequent data or continue using a pre-configured version. Check the exact service instead of inferring from enabling a KMS rotation schedule. [Google Cloud: CMEK key rotation](https://docs.cloud.google.com/kms/docs/cmek-rotation)

### 5.3. Routine rewrap and compromise response do not carry identical guarantees

When merely shifting wrapping to a new KEK without suspecting DEK exposure, rewrapping can reduce processing volume compared to re-encrypting all content.

However, if a party already obtained the old KEK and old wrapped DEKs, they may have recovered the DEKs. Rewrapping the identical DEK under a new KEK does not restore secrecy to an already-exposed DEK.

In that case, the plan must consider generating fresh DEKs and re-protecting managed data, while documenting limitations regarding historical copies outside control.

### 5.4. Versions must resolve accurately on read

Some encryption platforms embed information to select matching key material automatically; some flows require applications to store and pass version references. Application metadata must align with the platform contract.

Do not use an alias currently pointing to the new version as proof that all old ciphertexts were also created with the new version. When recording a specific version, store the value reflecting the actual operation, not merely the configuration value the application intended to use.

## 6. Verifiable security requirements

### 6.1. Baseline requirement

```text
REQ-ROTATE-01 — Rotation by key type and scope

Each in-scope key type must have a rotation policy defining purpose,
activation triggers, cutoff for transitioning new operations, historical data handling,
owner, and completion evidence.

After the specified effective cutoff, the old key must not be used for new protection
creation prohibited by policy. Capability to read or verify old data is retained only
within approved scope and duration.

Rotation must not automatically cause data loss, downgrade protection profiles, or
destroy key material before meeting corresponding end-of-use conditions.
```

### 6.2. Additional requirements

| Code | Requirement statement | Acceptance evidence |
| --- | --- | --- |
| REQ-ROTATE-02 | New keys must meet approved profile, generation source, permissions, and recoverability before receiving production data | Metadata and verification results within preparation scope |
| REQ-ROTATE-03 | Version cutover must take effect across all in-scope writers/regions/caches within chosen bounds | New operation outputs and actual versions used |
| REQ-ROTATE-04 | Old data must be read using exact references and corresponding permissions; never brute-try out-of-scope keys | Multi-version records and malformed metadata cases |
| REQ-ROTATE-05 | Re-encryption or rewrap must be specified separately if required by goals | Data catalog and migration results |
| REQ-ROTATE-06 | Migration jobs must support checkpoints, safe retries, and never overwrite newer user updates | Stop/resume and data concurrency scenarios |
| REQ-ROTATE-07 | Caches and loaded key material must have appropriate validity, expiration, or invalidation policies | Stale cache, long-running jobs, and control-plane disconnect cases |
| REQ-ROTATE-08 | Key retirement/destruction must rest on inventorying online data, copies, and needed backups | Dependency reports and authorized recovery drills |
| REQ-ROTATE-09 | Rotation due to suspected compromise must have a dedicated emergency workflow and goal | Response scenarios and impacted data scope |
| REQ-ROTATE-10 | Failures of new keys or KMS must never create plaintext branches or silently reuse prohibited keys | Failure paths and observed data side effects |

Do not substitute "job returned success" for the criteria above. Completion scope must distinguish creating the key, switching writers, processing old data, or qualifying for key destruction.

## 7. Java example: separating key usage rights by operation

The example below models only a data encryption policy. It does not generate key material or replace KMS state enforcement:

```java
public final class RotationPolicyExample {

    public enum Mode {
        PREPARED,
        ACTIVE_FOR_NEW,
        DECRYPT_ONLY,
        DISABLED,
        DESTROYED
    }

    public enum Operation {
        ENCRYPT_NEW,
        DECRYPT_EXISTING
    }

    private RotationPolicyExample() {
    }

    public static boolean mayUse(Mode mode, Operation operation) {
        if (mode == null || operation == null) {
            return false;
        }

        switch (mode) {
            case ACTIVE_FOR_NEW:
                return operation == Operation.ENCRYPT_NEW
                        || operation == Operation.DECRYPT_EXISTING;

            case DECRYPT_ONLY:
                return operation == Operation.DECRYPT_EXISTING;

            case PREPARED:
            case DISABLED:
            case DESTROYED:
            default:
                return false;
        }
    }
}
```

Input state must be resolved from the control plane or a trusted policy source. Never bind `Mode` from a request or caller-asserted metadata field to grant key usage.

A `true` return value also does not grant permission to everyone. The integration layer still needs to verify caller, tenant, key purpose, profile, usage limits, and effective version. Those checks are omitted from the example to isolate stopping writes while preserving reads.

### 7.1. Enforce where effectiveness can be maintained

If `mode` is checked only once in-process and key material is held indefinitely, a policy update might not stop that process from continuing to encrypt. Define enforcement points and mechanisms ensuring state does not go stale beyond allowed limits.

Options may include a centralized cryptographic service, KMS operation permissions, bounded leases, or designed cache invalidation mechanisms. Do not assume an enum or status record automatically enforces constraints across every instance.

### 7.2. Behavior when fresh state cannot be read

If the control plane is unavailable, policy must state clearly whether an active lease may continue and for how long. Once expired, never automatically extend old key encryption rights merely to preserve availability.

For historical data, decryption rights also require accurate state and scope. Do not open every old version merely because the current version is failing.

## 8. Switching writers and handling existing data

### 8.1. Preparation prior to activation

Before cutover, confirm the new key is usable by all required components, read/write permissions match scope, and version metadata is stored properly. Readers must understand the format and profile the new writer will produce.

Across multiple regions, specify when each region becomes ready and which component coordinates the switch. Do not mark a new key active merely because one test instance succeeded while readers in another region cannot yet process the new data.

Recoverability must also be verified within scope suitable for the key type and platform. For non-exportable HSM keys, never assume keys must be exported; use the backup, standby, or recovery model permitted by design.

### 8.2. Writers select version at the appropriate time

A request may arrive before cutover yet start encrypting afterward. A job may sit in a queue for hours. Pre-embedding `v1` inside a job payload and using it unconditionally can keep generating old ciphertexts long past the cutoff.

New protection flows should resolve the permitted version at the point defined by policy, or use a reference with a properly checked lease. HTTP request arrival time is not always equivalent to key usage time.

Retries must also respect current state. Never keep an old key selection inside infinite retry logic after that version's usage window has ended.

### 8.3. Reading old and writing new during overlap

During routine rotation, `v1` data remains readable while new data uses `v2`. Readers must choose the exact version from the envelope or platform-supported mechanism and check permissions for that key.

Do not decrypt `v1` records using an alias currently pointing to `v2` if the API requires an explicit version. Conversely, if the platform resolves version automatically from ciphertext, follow that exact contract instead of guessing or altering metadata.

### 8.4. Migration must process records resumably

An application re-encryption flow may include:

```text
Read snapshot of record and revision
    → determine valid source scope/profile/version
    → decrypt and authenticate with authorized source key
    → encrypt with authorized target key and proper nonce
    → write new envelope and metadata in a conditional update
    → checkpoint progress or classify errors for retry
```

If the service supports transforming protection inside the cryptographic boundary, use that capability per contract to minimize exposing plaintext externally. If plaintext must traverse the application, bound its lifetime and protect it as sensitive data—never writing it to temp files or unapproved logs.

Google Cloud describes re-encryption as a separate task comprising reading under the old version, re-protecting under the target version, and only then considering retiring the source version. Never treat a rotation event as proof that the data migration step completed. [Google Cloud: Re-encrypting data](https://docs.cloud.google.com/kms/docs/re-encrypt-data)

### 8.5. Never overwrite newer user updates

Suppose a migration worker reads revision 10; the user updates content to revision 11; then the worker writes ciphertext derived from revision 10. An unconditional update can lose new changes even when cryptography ran cleanly.

A conditional update may look like:

```sql
UPDATE encrypted_requirement
SET envelope = :new_envelope,
    key_version = :actual_target_version,
    revision = revision + 1
WHERE id = :resource_id
  AND tenant_id = :verified_tenant_id
  AND revision = :source_revision;
```

If zero rows are updated, the worker must not force-write. It must re-read or classify per concurrency contract. `envelope` and key metadata must update consistently so readers never choose the wrong version.

### 8.6. Idempotency, checkpoints, and partial failures

Records already on the target version must be identifiable so jobs can resume after interruption without infinite rework. This check must not substitute for validating data and inventorying unprocessed records.

Checkpoints must reflect committed updates, not merely records read or enqueued. On partial migration failure, the system must continue reading mixed states under policy and produce an error list for remediation.

If migrating toward `v2` while policy advances to `v3`, specify which target the job resumes toward. Never ignore that `v2` lost new-protection creation rights simply because it was the target recorded when the job started.

## 9. Signing key rotation and public key distribution

### 9.1. Verifiers must be ready before signers switch

For asymmetric signing keys, switching private keys before distributing the corresponding public key can cause new tokens or messages to be rejected by un-updated verifiers.

A typical sequence may be:

```text
Publish new public key via trusted channel
    → wait or confirm verifiers can receive new key per cache policy
    → begin new signing with new private key
    → stop signing with old private key
    → retain historical signature verification within validity window
    → end acceptance of old key per policy
```

Identifiers such as `kid` help select a key from an already-trusted set, including during rollover. RFC 7517 describes this purpose; `kid` does not make a sender-supplied key or key URL trustworthy. [RFC 7517, Section 4.5](https://www.rfc-editor.org/rfc/rfc7517.html#section-4.5)

### 9.2. Old key retention windows must be calculated

For short-lived tokens, factor in token lifetime, allowed clock skew, timestamp of the last token signed by the old key, and verifier cache/distribution latency. Do not pick an arbitrary overlap window and assume all valid tokens remain verifiable.

For signed documents with long-term value, public keys and supporting evidence may need retention far longer than the active signing window. Accepting historical signatures also depends on validation policy, timestamps, and corresponding trust status.

### 9.3. Signing key incidents differ from scheduled rotation

If a private key is compromised, continuing to accept all old signatures across a long overlap window can let holders of the key forge additional data. An incident response policy for the relevant token or document type is required.

Rotation creates the capability to sign with a new key; revocation and updating verifier trust are separate tasks whose effectiveness must be measured. That the issuer rotated keys does not prove all verifiers stopped trusting the old key.

## 10. Caching, backups, rollback, and end of lifecycle

### 10.1. Caches affect both cutover and revocation

Applications may cache active key references, public keys, unwrapped DEKs, or usage leases. Each cache type has distinct impacts and needs its own rules.

Disabling permissions in KMS does not erase a plaintext DEK already loaded by a process. If requirements demand halting use within a defined timeframe, the architecture must support corresponding enforcement and verification.

Do not set TTLs solely for performance and then claim revocation takes effect faster than TTL without another mechanism. Also consider processes experiencing network partitions or missed change notifications.

### 10.2. Backups can hold dependencies on old keys

Zero online records using `v1` is insufficient to destroy `v1` if backups still require restoration and need that key. Snapshots, object versions, replicas, cold archives, and queued jobs may all lie within the dependency scope.

Specify a backup strategy: retain keys per recovery window, re-create appropriate protection, or end retention of those copies per policy. Never substitute an ungrounded key deletion decision for data retention governance.

Recovery drills must genuinely prove data can be read within recovery objectives. Successfully downloading a backup file does not prove its encrypted contents decrypt.

### 10.3. Rollback must not break new read paths

After cutover, `v2` ciphertexts may already exist. Rolling back writers or software versions must not leave readers understanding only `v1` and losing access to new data.

During routine rotation, an approved rollback must preserve reader compatibility and committed data state. If `v1` is suspected compromised or expired, rollback must never re-enable `v1` encryption.

### 10.4. Conditions for disabling and destruction

Before retiring an old key, collect evidence for every dependency layer and remaining needed right. A controlled disable phase before destruction may be used if policy permits, yet trial disabling does not replace inventory and recovery planning.

Google Cloud warns that destroying a version still in use can cause permanent data loss. Destruction steps must tie to verified eligibility evidence and system approval workflows—never inside an automatic cleanup branch of a freshly finished job. [Google Cloud: Key rotation](https://docs.cloud.google.com/kms/docs/key-rotation)

Never test deleting production keys to satisfy lesson exercises or unapproved plans. Lifecycle scenarios can be verified using dedicated test resources provisioned for that purpose.

## 11. Acceptance matrix

### 11.1. Separate completion gates

| Gate | What must be proven | What is not automatically proven |
| --- | --- | --- |
| New key creation | New material/version meets profile and permissions | Writers are using it |
| Activation | New operations select the right version per cutoff | Old data has migrated |
| Read compatibility | Readers handle data across all still-permitted versions | Old key has no remaining dependencies |
| Migration | In-scope records transitioned and verified | Out-of-scope backups also transitioned |
| Retirement | Prohibited operations no longer use old key | Can be destroyed without checking remaining needs |
| Termination/destruction | Dependency, waiting-period, and approval conditions met | Externally exposed copies lost computational usability |

### 11.2. Core scenarios

| Scenario | Expectation |
| --- | --- |
| Old record before cutover | Readable within policy and permission scope |
| New operation after effective cutoff | Uses actual permitted version, not merely planned metadata |
| Writer holding stale config cache | Does not exceed propagation or lease limits |
| Job queued before cutover | Chooses key at usage time per contract |
| Reader lacks permission for new key | Caught during preparation or handled safely; no plaintext fallback |
| Migration interrupted and resumed | No data loss or infinite updates |
| User edits same record during migration | Does not overwrite new content with stale snapshot |
| KEK rewrap | Wrapper uses target KEK; does not misreport DEK or data changed |
| Verifier caching old public key | Meets specified distribution and overlap plan |
| Key flagged suspected compromise | Follows incident policy rather than routine scheduled rotation |
| Backups still need old key | Key not destroyed before resolving retained dependencies |
| Rollback after new data exists | Readers still read cleanly and do not reinstate prohibited key rights |

### 11.3. Cutover scenario for encryption

```text
Given:
  v1 serves old data and v2 is ready.
  Transition end cutoff and in-flight handling rules are defined.

When:
  System activates v2 and new writes arrive from all in-scope writer paths.

Then:
  Operations required to use v2 actually produce v2-protected data.
  v1 is no longer used for new operations past the corresponding cutoff.
  Old data remains readable if policy continues permitting it.
  No failure results in storing plaintext or silently using a prohibited key.
```

### 11.4. Pre-retirement verification scenario for old keys

```text
Given:
  Online migration reports completion.
  An inventory of backups, snapshots, replicas, and pending jobs exists.

When:
  Evaluating v1 retirement conditions.

Then:
  Each dependency layer has concrete results and evidence.
  Unprocessed items are not ignored merely because online record count is zero.
  Recoverability is verified per data retention requirements.
  Destruction enters a separate step only when policy conditions are satisfied.
```

## 12. Operational observability and accountability

### 12.1. Measure usage, not just schedule

Metrics may include last rotation time, version selected for new operations, usage counts of old versions by operation type, change propagation latency, and migration progress.

Distinguish a policy with an enabled schedule from a rotation that actually executed. Also distinguish material creation events from evidence that writers switched successfully.

Logs may record policy-allowed key ID/version, operation, principal, timestamp, and outcome. Never log key material, plaintext DEKs, or data content solely to track rotation.

### 12.2. Duty-based authorization

Policy authors, service operators, migration principals, and destruction approvers do not necessarily need the same permission set. Lifecycle management rights should not automatically equate to reading business data.

A migration principal may require source decrypt and target encrypt rights within a bounded scope and timeframe. Never grant unbounded permissions on all keys for job convenience and forget to revoke them.

### 12.3. Scoped completion records

A report should state which rotation, which keys/scope, which policy, which milestones were achieved, which data migrated, and which dependencies remain retained. Errors or exceptions must have owners and remediation plans.

Do not use "rotation complete" to imply the old key was destroyed when the actual state is merely that writers started using the new key. Accurate scoping prevents operations from taking subsequent actions based on false assumptions.

## 13. Sample requirements profile

```text
Scope:
  Keys encrypting security requirement content within a defined data domain.

Goal:
  Transition new protection creation to the new version per policy.
  Retain ability to process still-permitted historical data.

Trigger:
  Per approved cryptoperiod/usage limits or incident conditions.

Cutover:
  New key meets profile and readers are ready before receiving production data.
  Effective cutoff, caches, and in-flight requests have concrete contracts.

Old data:
  Re-encryption/rewrap decided by key type and goal.
  Migration has checkpoints, retries, and overwrite protection.
  Metadata reflects actual version used, not merely current alias.

Termination:
  Inventory online data, backups, and remaining needed dependencies.
  Retirement and destruction are separate gates with corresponding evidence.

Incidents and failures:
  Emergency workflow exists for suspected key compromise.
  No plaintext fallback or auto-restoration of prohibited key permissions.
```

Key rotation meets its goal when new key material is used within proper scope and cutoffs, retained data remains processable, and old key usage is bounded and ended on sound evidence. Security requirements must connect policy, actual operations, dependent data, and per-gate evidence rather than merely confirming an auto-rotation toggle is enabled.
