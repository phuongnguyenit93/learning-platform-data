# Key destruction

## 1. Key destruction is ending a cryptographic capability

Key destruction is rendering key material unusable or unrecoverable within a defined scope and assurance level. It is a lifecycle step that may serve end-of-use retirement, risk reduction, or making encrypted data unreadable under a chosen model.

An operation named `delete` does not prove that objective was reached. It may merely delete an alias, delete a management resource, schedule deletion, disable usage permissions, or delete one copy while another remains.

In security requirements design, saying "delete keys when no longer needed" must translate into concrete obligations: which key and version, which dependent data, which copies still retain usability, who decides, and what evidence proves the procedure completed.

After this lesson, learners can:

- Distinguish destruction from rotation, retirement, revocation, disabling, and deleting metadata.
- Scope key material, DEKs, KEKs, replicas, backups, and plaintext copies.
- Evaluate conditions required to claim cryptographic erasure across a data scope.
- Design workflows for preparation, approval, waiting periods, execution, and verification.
- Write security requirements and acceptance criteria without confusing access errors with proof a key was destroyed.

## 2. Similarly named actions with distinct meanings

| Action | Typical goal | What it does not prove automatically |
| --- | --- | --- |
| Retirement | Stop using key for new tasks per policy | Old data can no longer be decrypted |
| Rotation | Switch to new material or version per mechanism | Old key was destroyed or all ciphertexts migrated |
| Revoke permissions | Block a principal from using the key under current rights | Erased material or DEKs issued to that principal |
| Disable | Block usage per platform state | Cannot be re-enabled or recovered per mechanism |
| Schedule destruction | Enter destruction queue after conditions or wait window | Material destroyed immediately when request accepted |
| Destroy material | Destroy material inside execution boundary | All copies outside the boundary vanished too |
| Delete alias or metadata | Remove identifier or management info | No actual paths to use material remain |

State names and APIs depend on the product. Procedures must map organizational goals to the real semantics of the mechanism in use rather than inferring from UI labels.

### 2.1. Unusable does not equate to destroyed

A decryption operation may fail due to missing permissions, network errors, wrong context, a disabled key, or corrupted ciphertext. Those outcomes do not distinguish a destroyed key from one that is temporarily unreachable.

Destruction evidence must rest on authoritative state and events, the material storage mechanism's procedure, and evaluated copy scope. Never simply log an exception and conclude unrecoverability.

### 2.2. Resource no longer visible is insufficient

A key absent from an account's listing may be hidden by filters, permissions, or management boundaries. If material was imported externally, held in another system, or replicated, not seeing that resource says nothing conclusive about other copies.

Conversely, a platform may retain metadata for audit purposes after material was destroyed. The continued existence of a name or version does not mean material remains usable.

## 3. Security objectives and risks

### 3.1. Why destroy keys?

Goals may include retiring a key whose duty ended, eliminating out-of-window usability, or implementing a cryptographic erasure design. Each goal yields a different scope and set of conditions.

Sanitization frameworks treat rendering target data inaccessible at a defined effort level as a managed goal, not just a UI action. [NIST SP 800-88 Rev. 2, Guidelines for Media Sanitization](https://csrc.nist.gov/pubs/sp/800/88/r2/final).

Do not rely on a generic product certification or state to skip identifying data and copies in your actual deployed architecture.

### 3.2. Two opposing risk groups

| If done insufficiently | If destroyed mistakenly or prematurely |
| --- | --- |
| Material remains in backups or external systems | Data requiring retention becomes unrecoverable |
| Caches retain plaintext DEKs and keep reading | Services, jobs, or containers cannot operate |
| Another key-wrapping path still opens the same DEK | Loss of required inspection or recovery capability |
| Imported material can be reloaded | Impacts tenants or data outside the request |
| Completion reported before wait window expires | Key lost before migration actually finishes |

Procedures must mitigate both risk groups. That is why key destruction must never rely solely on an automated job seeing "no recent requests."

### 3.3. Destruction after compromise does not recall already-read data

If an adversary already copied key material or plaintext, destroying organization-managed copies does not make the adversary's copy vanish. Destroying keys also does not undo already-extracted information.

Responding to an affected key requires addressing permissions, identities, new data, old data, and leak scope per evidence. Never use destruction as another name for the entire incident response workflow.

## 4. Identifying the exact target for destruction

### 4.1. Key resources, key versions, and material

A managed resource can contain multiple versions or material generations. An alias can change targets. A version can have multiple copies under the platform model.

Destruction records must use immutable identifiers or precisely verifiable references, alongside environment, scope, version, and material origin. Never record only an alias that could shift between approval and execution.

If an operation destroys the entire resource and all generations, assess impact at that level. If destroying only one version, never report that all versions of the key vanished.

### 4.2. DEKs and KEKs

In envelope encryption:

- Data Encryption Key, abbreviated DEK, protects data.
- Key Encryption Key, abbreviated KEK, protects or wraps DEKs per mechanism.
- Wrapped DEK is the protected representation of a DEK, not a plaintext DEK.

Destroying a KEK may eliminate one path to open a DEK. Yet if plaintext DEKs remain in caches or wrapped under another KEK, those paths still count.

Deleting one wrapped DEK on a live record does not invalidate wrapped DEKs in backups while the KEK remains usable. This matters when the goal is erasing a single user or small dataset.

### 4.3. Copy scope requiring inventory

| Place where usability may persist | Question to answer |
| --- | --- |
| Primary KMS or HSM | Which material or version is actually impacted? |
| Replicas, standby regions | Do independent material or usage rights still exist? |
| Key import source | Does the organization or an outsider still hold original material? |
| HSM backups or escrow | Is there a path recovering material from that copy? |
| Application caches | Are plaintext DEKs or session secrets still usable? |
| Images, snapshots, dumps | Does memory state or files contain plaintext copies? |
| Other wrapped DEK copies | Can the same DEK be opened using another remaining key? |
| Post-decryption plaintext data | Are there exports, logs, or data copies outside encryption scope? |

Inventories must reflect actual provisioning and usage patterns. Neither blindly assume every location holds key material nor ignore a location merely because that copy sits outside the primary key management table.

## 5. Conditions for claiming cryptographic erasure

### 5.1. Identify target data first

Cryptographic erasure relies on eliminating the usability of required keys to make encrypted data inaccessible under a defined model. It does not equate to overwriting every ciphertext byte or deleting all metadata.

Before applying it, identify which data is encrypted, which mechanisms and keys protect it, which copies fall inside the target, and which recovery paths still exist.

If any portion of the data was ever saved in plaintext or exported independently, destroying the ciphertext's key does not erase that portion. Requirements must state accurate scope rather than claiming all data vanished.

### 5.2. Every recovery path must be evaluated

```mermaid
flowchart LR
    A[Old KEK still usable and wrapped DEK in backup] --> D[Ability to obtain plaintext DEK]
    B[Another KEK still usable and rewrapped DEK] --> D
    C[Plaintext DEK remains in cache or copy] --> D
    D --> E[Ability to read data encrypted with that DEK]
```

Each branch is a conceptual recovery path that may involve multiple practical conditions. Blocking one branch does not automatically block the remaining two.

Destruction designs must eliminate active paths within target scope or document unmet parts explicitly. Never relabel as "cryptographically erased" while any managed path can still read that data.

### 5.3. Rewrap is not data re-encryption

Rewrapping the same DEK under a new KEK preserves the ability to use that DEK to read data. It can be a valid migration step when data must be kept, not a way to render that very data unreadable.

If the goal is retiring an old KEK while keeping data, rewrapping can serve that goal when designed properly. If the goal is erasing data, creating a new path to open the DEK must be evaluated as a remaining active path.

### 5.4. Key granularity dictates destruction granularity

If one shared DEK or KEK is the sole path opening many users' data, destroying it impacts that entire set. You cannot claim erasure of one user's data by destroying a shared key while ignoring everyone else.

To destroy per user, document, or tenant, partition keys and protocols upfront, or migrate retained data to another scope beforehand. Partitioning carries operational cost and must match the data model.

A design keeping a global KEK and deleting only wrapped DEKs from live records must still address wrapped DEKs inside backups. Application-layer deletion and cryptographic erasure are distinct commitments.

## 6. Understand exact platform mechanisms

### 6.1. AWS KMS example

AWS KMS distinguishes scheduling from actual key deletion. For documented customer managed keys, a 7–30 day waiting period applies; pending status is not evidence the final destruction step completed. Reconcile status, key type, and specific keystore or replica conditions. [AWS KMS, Delete an AWS KMS key](https://docs.aws.amazon.com/kms/latest/developerguide/deleting-keys.html).

One product's waiting window is not a universal duration for all platforms. Actual schedules and completion times must come from authoritative sources with explicit time zones and units.

### 6.2. Google Cloud KMS example

Cloud KMS provides scheduled destruction for key versions. Material destruction differs from deleting names or metadata; versions in the pending window can be restored per mechanism, while externally imported material requires assessing re-import capability. [Google Cloud KMS, destroy and restore key versions](https://docs.cloud.google.com/kms/docs/destroy-restore).

A multi-provider system must map each resource type individually. Never build an internal `DELETED` status and assume every provider reached the same termination state.

### 6.3. Imported material and external keystores

In AWS KMS, `DeleteImportedKeyMaterial` makes imported material unusable there yet allows restoring by re-importing identical material per mechanism. It differs from destroying the entire key resource via the corresponding workflow. [AWS KMS DeleteImportedKeyMaterial](https://docs.aws.amazon.com/kms/latest/APIReference/API_DeleteImportedKeyMaterial.html).

If original material remains held by another organization or external system, destruction scope must cover that source when required by goals. Never report material globally destroyed simply because one copy inside KMS stopped working.

Similarly, deleting a KMS resource pointing to an external key does not destroy the external key. Verify material boundaries and conditions of the exact architecture. [AWS KMS, notes for external key stores](https://docs.aws.amazon.com/kms/latest/developerguide/deleting-keys.html#deleting-keys-external-key-store).

### 6.4. Asymmetric keys with external users

Public keys may have been distributed externally. If consumers continue encrypting with the public key after the private key stops serving decryption, unreadable data can accumulate along primary paths.

Retirement workflows must notify and transition those consumers rather than relying solely on KMS call logs. A consumer using a public key locally does not necessarily emit a KMS call the system can observe.

For signing keys, needs to retain public keys and historical verification data may continue after private signing keys end usage. Destroying a private key does not automatically revoke previously issued signatures or tokens; acceptance policies for old outputs must be managed separately.

## 7. Controllable destruction workflow

### 7.1. Step 1 — Build an accurate dossier

Dossiers must state reason, owner, impacted data, key type, immutable identifier, version, environment, and intended method. Never use generic requests like "delete old tenant keys."

Conceptual example:

```yaml
requestId: destroy-request-example-17
scope:
  environment: training
  dataPurpose: expired-learner-export
keyTarget:
  providerResourceId: immutable-resource-example
  materialVersion: version-example-3
intent: destroy-material-in-defined-boundary
requiredEvidence:
  - dependency-review
  - approval-record
  - provider-final-state
  - copy-scope-confirmation
  - retained-data-readback
```

This is a dossier content sample, not a tool schema or command to execute destruction. Dossiers contain no key material, passwords, or usable key copies as "evidence."

### 7.2. Step 2 — Stop creating new dependencies

Before concluding no dependencies remain, block the key from serving new data or signatures per target. Aliases, clients, jobs, and public-key recipients must be handled per architecture.

If workloads keep issuing ciphertexts under the old key during migration, review findings can expire right after creation. Change-locking rules or re-verification must prevent that race.

Stopping new writes does not automatically block historical reads. Transition-phase permissions and states must be specified separately.

### 7.3. Step 3 — Identify dependencies and retained data

Classify:

- Target data no longer needing recovery per authoritative decision.
- Data still requiring active use or recoverability.
- Backups, snapshots, or copies with unclear key relationships.
- Material copies or plaintext DEKs needing separate handling.

Never classify unknowns as "no remaining dependencies." If critical evidence is missing, the dossier is not ready for irreversible steps.

### 7.4. Step 4 — Migrate data requiring retention

If data must remain readable, select rewrap, re-encryption, or an appropriate conversion mechanism. Completion is not just a job reporting success; provide readback evidence over the new path without relying on capabilities slated for destruction.

Old backups require explicit decisions: migrated, expired prior to destruction, no longer needing recovery, or handled via another approved option. Never keep a backup readable only by the old key and still mark the key ready for destruction.

If the goal is cryptographically erasing a subset of data, migrating the retained subset must not accidentally create a recovery path for the subset slated for erasure.

### 7.5. Step 5 — Verify ability to stop usage

A reversible disable or usage-restriction phase may be used when supported by platform and workflow. Observing errors helps catch leftover dependencies.

Yet zero errors over a short window is insufficient for monthly, quarterly, or disaster-recovery tasks. Warm caches can also hide that applications still need the key on restart.

Choose observation windows and test flows based on usage patterns rather than a fixed day count applied across all keys.

### 7.6. Step 6 — Approve the concrete action

Approvers must see the resource, version, retained vs. deleted data, copy scope, timestamps, stop conditions, and expected outcome. Approvals must never be open-ended rights for whichever key an alias happens to point to later.

Proposers, verifiers, and executors can be separated by risk. Permissions allowing self-editing policies, switching targets, or destroying via another path must also enter governance reviews.

### 7.7. Step 7 — Schedule and manage waiting periods

Where providers enforce waiting windows, internal status should show pending. An owner must monitor schedules, alert on new dependencies, and handle valid cancellation requests.

Never mark destruction complete immediately after a schedule-accepted response. Throughout the waiting window, watch target changes, copies, policies, and applications that could recreate dependencies.

Schedule cancellations or plan changes require audit trails. Never let another admin operation silently restore material or enable usage contrary to the current decision.

### 7.8. Step 8 — Verify final destruction and close the dossier

After the scheduled timestamp, reconcile authoritative source states and events alongside in-scope copies. If a portion cannot be verified, retain pending-verification or partial-completion state per contract instead of recording total success.

Confirm retained data still reads along the new path and destruction goals satisfy set conditions. Audit metadata must live independently of the destroyed resource itself.

Close the dossier only once mandatory conditions and evidence yield clear outcomes. Never treat passing an operational deadline as proof an irreversible action succeeded.

## 8. Concurrency, retries, and ambiguous outcomes

### 8.1. Bind approvals to the exact target

Between review and execution, aliases can shift, new versions appear, or owners change. Tasks must re-check immutable identifiers and expected states prior to acting.

Where platforms support conditional checks or config versions, use them to block acting on stale data. Otherwise, orchestration requires change locks and re-checks aligned with risk.

Never auto-select "latest key with the same name" in place of the approved target.

### 8.2. Retries must not broaden the target

If a destroy or schedule request times out, the next step reconciles state of that exact resource and operation per provider mechanism. Never pick another target merely because the prior call lacked a response.

A retry may observe scheduled, destroyed, or not-found status. Each outcome must be interpreted alongside evidence, caller rights, and prior state. Never treat every not-found error as success.

### 8.3. Interrupted mid-flight workflows

Across multiple replicas or material stores, one step succeeding does not guarantee others finished. Dossiers must track individual objects and remaining capabilities.

Workflow recovery must resume from verified evidence rather than blindly repeating all operations or restoring material solely to return workflows to a clean-looking state.

### 8.4. No generic rollback after the final step

Prior to the irreversible step, options like canceling a schedule or re-enabling within approved scope may exist. Once required material is genuinely gone, never promise recovery from an unverified backup.

If a usable recovery copy remains, that may serve another operational goal—yet it also means destruction claims must revise their scope. Recoverability and destruction commitments cannot rely on mutually contradictory assumptions.

## 9. Caches, backups, and historical data

### 9.1. DEK caches can prolong readability

An application holding plaintext DEKs in cache can continue decrypting locally even after the KEK stops working in KMS. Requirements must define how workloads stop, caches invalidate, or memory is handled per platform capability.

Never claim all copies are wiped solely from a cache-clear command if dumps, snapshots, or copies exist outside known scope. Evidence must state exact boundaries and assurance levels.

### 9.2. Backups are not automatic exceptions

If a backup retains a path to recover material, it belongs in destruction assessments. If only ciphertexts remain with no key-opening path meeting conditions, record evidence of that model rather than treating backups as always dangerous or always safe.

Backup stores also carry their own data policies and lifecycles. Destroying keys does not replace handling metadata or plaintext residing outside the target encryption mechanism.

### 9.3. Data with retention obligations

Where the organization defined a data-retention or preservation requirement, verify whether key destruction breaks the ability to meet it. Decisions belong to owners and authoritative product governance.

Never equate "encryption window for new data expired" with "allowed to lose all old data." Cryptoperiods, data retention periods, and historical auditability can differ.

### 9.4. Signatures and historical verification

Private keys no longer needed for new signing may reach destruction, while historical verification info may still need retention per design. Public keys are not secrets requiring destruction the same way as private keys.

If the goal is halting acceptance of existing tokens or signatures, dedicated acceptance, expiration, or revocation mechanisms are needed. Destroying private keys stops further signing within controlled scope, without automatically invalidating every previously issued output.

## 10. Evidence and audit

### 10.1. Separate request acceptance from final outcome

A dossier may capture distinct events:

```text
REQUESTED
DEPENDENCIES_REVIEWED
APPROVED
SCHEDULED
CANCELLED, if applicable
DESTRUCTION_EXECUTED
POSTCONDITIONS_VERIFIED
CLOSED
```

These are conceptual milestones, not mandatory provider state names. `SCHEDULED` does not substitute for `DESTRUCTION_EXECUTED`; execution likewise does not prove all in-scope copies were handled.

If a workflow finishes partially, the dossier must reflect that exact portion. Never collapse all steps into a `deleted=true` flag that hides pending, failed, and completed states.

### 10.2. Dossier contents to retain

A dossier may include:

- Request ID, owner, and decision rationale.
- Immutable resource identifiers, versions, and environment.
- Data target, copy scope, and remaining exceptions.
- Evidence of dependencies, migration, and readability of retained data.
- Principals proposing, approving, executing, and modifying plans.
- Request timestamp, scheduled timestamp, and actual verification timestamp.
- Events or confirmations from material-holding mechanisms.
- Post-check outcomes and dossier closure conditions.

Never store a usable key copy or plaintext DEK inside the dossier as "proof of the right key." Appropriate identifiers and metadata must suffice for traceability without creating an off-goal secret recovery path.

### 10.3. Two questions to answer

First question: did an authoritative mechanism execute destruction against the exact target?

Second question: afterward, did the security objective hold across the defined data and copy scope?

An API may return the right terminal state for a version while cryptographic erasure remains unmet because DEKs sit elsewhere. Conversely, halting usability of a managed resource may succeed even while audit metadata persists by design.

### 10.4. Protecting and preserving evidence

Evidence should live outside the destroyed key resource with appropriate access controls, integrity, and lifecycle. Someone authorized to destroy keys should not automatically hold rights to erase trails outside approved governance.

For externally operated services, verification may rely on status, events, mechanism docs, and appropriate attestations or confirmations. State that trust boundary explicitly; clients cannot inspect every physical provider device to prove individual bytes were wiped.

Never promise evidence stronger than actual observability and mechanisms support. If something remains unverifiable, document and address it per requirements rather than masking it with a generic completion label.

## 11. Translating into verifiable security requirements

### 11.1. Specify action, target, and conditions clearly

Weak requirement:

> Expired keys must be securely deleted.

This fails to state expired for which task, deleting a version or the whole resource, which data must be retained, and which copies remain usable.

Clearer requirement:

> Before destroying material belonging to a defined target, the system must block new dependencies, verify retained data has an approved recovery path, and inventory all material or DEK copies within target scope. The workflow requires approvals bound to immutable identifiers, separates pending from final execution, and closes dossiers only after mandatory postconditions and evidence are verified.

Supplement with actual product method profiles, timelines, owners, and data scopes.

### 11.2. Illustrative requirements set

| Code | Requirement | Expected evidence |
| --- | --- | --- |
| KD-01 | Every destruction request specifies goal, owner, data, and immutable target | Approved target and scope dossier |
| KD-02 | Distinguish versions, material, resources, and aliases per platform | Mapping internal actions to provider mechanisms |
| KD-03 | Block new dependencies before concluding ready for destruction | New write config and concurrency cases |
| KD-04 | Retained data has read/recovery paths independent of capabilities slated for destruction | Migration evidence and controlled readback |
| KD-05 | Scope includes replicas, original material, backups, caches, and other wrapping paths | Copy catalog and recovery paths |
| KD-06 | Cryptographic erasure claims issued only when target-scope conditions are met | Conditions dossier and post-checks |
| KD-07 | Destruction, approval, policy-edit, and cancellation rights governed by duty | Effective policies and indirect privilege paths |
| KD-08 | Approvals bind to exact target; shifting aliases or versions never silently changes target | Cases where target shifts mid-workflow |
| KD-09 | Pending, executed, and verified states remain separate; scheduled is not complete | Events and state transitions |
| KD-10 | Retries and workflow recovery reconcile exact target without expanding scope | Timeout and interrupted workflow cases |
| KD-11 | Evidence persists independently of keys and contains no usable material | Dossier schema, permissions, and retention |
| KD-12 | Never destroy while unclear dependencies or data-retention conditions remain unresolved | Blocking cases prior to irreversible steps |
| KD-13 | Caches and memory state have handling aligned to chosen assurance level | DEK usage cases before and after effective cutoffs |
| KD-14 | Public keys, signed outputs, and historical data have dedicated policies after private key ends | Consumer dossiers and historical checks |
| KD-15 | Destruction never replaces assessing unauthorized copied data or material | Incident dossiers and claim boundaries |

Codes are specification organization examples, not standard codes. "All copies" must attach to an inventoryable, evaluable boundary; avoid absolute phrasing lacking execution evidence.

### 11.3. Tracing from risk to evidence

```text
Asset: access capability to an encrypted dataset that reached end of lifecycle
    ↓
Threat: deleting only the primary resource while backups or DEK caches still read data
    ↓
Requirement: inventory recovery paths, handle copies, and verify postconditions
    ↓
Design: immutable targets, separate state tracking, and per-location evidence
    ↓
Acceptance: in-scope paths no longer recover target data;
retained data remains readable via approved paths
```

Another risk is losing data outside the request. That risk requires evidence on key granularity, migration, and exact targets—not merely checking that one decrypt call failed.

## 12. Acceptance criteria

This section describes evidence to collect during implementation; it does not claim destruction or testing ran on any concrete system.

### 12.1. Use appropriate test environments and data

Acceptance testing should use dedicated keys and data with pre-defined relationships among targets, copies, and datasets. Never use production keys or retained data for an irreversible test.

Permission or condition checks can use platform-supported evaluation mechanisms; actual destruction cases require test resources and matching workflows. Do not assume a dry-run mode proves all post-destruction postconditions.

### 12.2. Test case matrix

| Case | Setup | Outcome to prove |
| --- | --- | --- |
| Valid target | Exact resource, version, and conditions | Impacts only approved scope |
| Wrong principal | Identity lacking destruction permission | Cannot alter states or material unauthorizedly |
| Alias target changed | Remap alias after review | Does not auto-destroy unapproved new target |
| Active dependencies | Jobs or clients still need key | Workflow blocks or handles conditions prior to final step |
| New writes during migration | Workloads try creating new dependencies | No new ciphertexts outside transition plan |
| Retained data | Subset already migrated | Readable without needing capabilities being destroyed |
| Shared key | Target and non-target data share a key | Detects blast radius and avoids unintended destruction |
| Scheduled only | Provider accepted schedule | Dossier stays pending; never reports material destroyed |
| Valid cancellation | Before final step with proper rights | Accurate state and audit; never reports destruction complete |
| Imported material retains source | Re-import path exists | Scope claims accurately reflect recoverability |
| Replica or external store | One location retains usability | Does not report full destruction from primary outcome alone |
| Plaintext DEK in cache | KMS unusable yet cache stays warm | Detects remaining readability and handles per goal |
| Mid-workflow timeout | Unknown operation response | Reconciles exact target without picking another |
| Terminal state | Matching authoritative source exists | Combines execution evidence with postconditions |
| Audit | Primary key or metadata gone | Independent dossier remains traceable without secrets |
| Backup restore | Restore data or related state | Never reinstates paths violating destruction commitment |

### 12.3. Verify failure reasons accurately

Post-destruction, test ciphertext opening must be evaluated under defined caller and context conditions. If failure occurs merely because the test account lacked permission, that result does not distinguish whether material remains or vanished.

Combine authoritative state evidence with functional tests in the test environment. Never restore real permissions or material solely to force a test past a required step.

A control test using data retained under the new mechanism helps confirm read systems still function rather than failing globally due to network or config issues.

### 12.4. Test caches and backups per model

For caches, test warm instances, fresh boots, cache expirations, and restored snapshots. Never test solely on a fresh instance that never held a DEK.

For backups, use test copies with known key relationships to confirm chosen plans. If a backup still needs the old key under retention requirements, that is a dependency to resolve, not a failed check to ignore.

### 12.5. Insufficient evidence

- No recent requests does not prove no scheduled jobs or recovery needs remain.
- A key missing from listings does not prove material was destroyed.
- One `AccessDenied` error does not prove no decryption path remains.
- Successful scheduling does not prove the waiting period elapsed or final execution ran.
- Destruction in the primary region does not prove replicas and external sources were handled.
- Deleting one wrapped DEK does not prove backups hold no other copies.
- A DEK leaving current cache does not prove no dumps or snapshots exist.
- Destroying a signing private key does not prove all old signatures were revoked.

Evidence must state limits explicitly. A well-scoped proven conclusion holds greater value than claiming zero copies remain anywhere when copy creation locations were never tracked.

## 13. Common design mistakes

### 13.1. Deleting an alias and reporting key destruction

Aliases are management pointers. Material may still have other resources and usage paths. Reconcile the actual impacted object.

### 13.2. Immediately deleting old keys right after rotation

Historical data or wrapped DEKs may still depend on old keys. Rotation proves neither completed migration nor expired retention.

### 13.3. Destroying a shared key to erase a small object

Key granularity may exceed deletion granularity. Assess out-of-target data and redesign protection or migrate beforehand.

### 13.4. Keeping a copy of the key inside the destruction dossier

That copy can defeat the unrecoverability objective itself. Evidence should rely on identifiers, events, and proper confirmations without creating extra usable material.

### 13.5. Trusting observations while caches are warm

Applications skipping KMS calls due to DEK caches do not prove keys are unneeded. Test across relevant lifecycles, including restarts and recoveries.

### 13.6. Letting automation auto-expand targets

Matching all keys by prefix or auto-picking the latest version can exceed reviewed objects. Targets and related changes must be explicitly controlled.

### 13.7. Destroying hastily during incidents

Rapidly stopping usage or revoking permissions may be needed, yet destruction does not replace assessing scope, retained data, and exposed copies. Irreversible actions without a plan can destroy evidence or data needed for recovery.

## 14. Operations and dossier lifecycle

### 14.1. Maintain incomplete states honestly

Workflows need owners for pending, failed, or under-evidenced requests. Missed deadlines must raise coordination events rather than auto-flipping to complete.

Useful metrics include pending requests by age, unresolved dependencies, upcoming destruction schedules, and dossiers missing post-checks. Scope and denominators must stay clear so scheduled counts are never presented as destroyed key counts.

### 14.2. Reconcile after architectural changes

Adding replicas, swapping KMS, enabling DEK caches, or changing backups alters recovery paths. Pre-change destruction plans must be re-evaluated.

New imported material sources also alter participating principals and systems. Never keep a "non-exportable" conclusion from an old architecture once an external material source exists.

### 14.3. Handling accidental destruction

Before passing the final step, use stop or cancel-schedule mechanisms per actual permissions and states. Afterward, assess remaining capabilities per provider and known copies; never promise unproven recoverability.

Incidents must identify impacted data, services, users, and operational obligations. Any remaining recovery path must also feed back into destruction scope assessments, rather than simultaneously claiming material is unrecoverable and guaranteeing backups can save it.

### 14.4. Control permissions to alter the workflow

Anyone able to skip approvals, swap targets, or delete dossiers can break guarantees even without holding raw key material. Treat orchestration, pipelines, and evidence as part of the security boundary.

Emergency permissions require policy-aligned scope, time limits, and audits. Never let a force flag mark requests with unclear dependencies as ready for destruction.

## 15. Short specification template

```text
ID: SEC-KEY-DESTRUCTION-RETIRED-DATASET

Goal:
End usability of material belonging to a defined target and, where selected,
satisfy cryptographic erasure goals for an approved dataset.

Target:
Immutable identifier, version/material generation, environment, key type,
material origin, and copy-retention boundaries. Never rely solely on aliases.

Preconditions:
New dependencies halted; retained data has appropriate recovery paths;
dependencies, replicas, backups, imported sources, DEK caches, and other wrapping
paths evaluated. Unknowns are never treated as unneeded.

Permissions and approvals:
Decisions bound to exact target, timestamp, and concrete outcomes; propose, approve,
execute, and cancel-schedule rights governed by risk.

Execution:
Map accurately to provider mechanisms. Schedule and pending states differ from
final destruction. Retries reconcile the same object, never auto-retarget.

Postconditions:
Evidence shows mechanism completed within scope; in-scope recovery paths handled;
retained data remains readable per design. Claim cryptographic erasure only when
all conditions of that goal are met.

Evidence:
Store request, approval, target, dependency review, terminal event, and post-check
results independently. Never store key material or plaintext DEKs in dossiers.

Failure behavior:
Keep pending, failed, or partially complete states per contract.
Never treat permission errors, not-found errors, or expired deadlines as auto-success.

Owners:
Data owner defines retention needs; key owner manages target and method;
operations executes lifecycle; verification team validates evidence per chosen
level of independence.
```

Key destruction must be designed around real data recoverability and material scope, not merely delete command names. A workflow has value when it proves the exact target was handled, dependencies were resolved, and completion claims never exceed the evidence the system holds.
