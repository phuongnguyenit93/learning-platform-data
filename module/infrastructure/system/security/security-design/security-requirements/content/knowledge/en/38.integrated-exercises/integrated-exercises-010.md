# Integrated Practice: Designing a Key Lifecycle

## 1. Objectives and Deliverables

**Key lifecycle** describes how a cryptographic key is generated, bound to a purpose, activated, access-restricted, rotated, handled during incidents, recovered, and retired/destroyed. A sound design protects data while preserving valid readability throughout the period data must remain retained.

This exercise does not ask you to write cryptographic algorithms. The goal is to turn assets, risks, and architecture into implementable and verifiable key-management requirements.

The submission must include:

1. Scope, protection goals, key types, and dependencies.
2. Key inventory, key–data relationships, and versioned metadata.
3. State model with state-transition permissions.
4. Policies for generation, usage, distribution, and storage.
5. Normal rotation, data re-wrapping/re-encryption, and failure-handling procedures.
6. Suspected key-compromise scenarios, revocation, recovery, and destruction.
7. Measurable requirements, acceptance criteria, tests, and evidence.
8. Residual risks with accountable decision-makers.

OWASP emphasizes identifying key-handling components, lifecycle rules, compromise-response capabilities, and usage accountability. This serves as reference baseline for the exercise; the state model and values below are dedicated practice designs. [OWASP Key Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Key_Management_Cheat_Sheet.html).

All 30-, 90-, 180-day milestones or waiting periods in examples are business assumptions. Do not treat them as mandatory deadlines or universal recommendations for every key type.

## 2. Problem Statement: Protecting Multi-Organization Learner Reports

### 2.1. Context and Architecture

The platform serves multiple organizations. Workers generate reports containing learner data; the download gateway serves content only to authorized users. Data stores and backups must be protected if read outside valid application paths.

The exercise chooses envelope encryption:

- Each report has its own data key.
- Data keys are protected by wrapping keys belonging to the corresponding organization.
- Wrapping keys are managed in a key service; the application does not export plaintext wrapping-key material.
- A cryptographic processing domain performs operations with data keys. Business APIs and workers do not receive plaintext data keys.
- Ciphertext, wrapped data keys, and required metadata are stored in a versioned format.

A **DEK** is a key protecting data; a **KEK** is a key protecting another key in this model. Wrapped data keys may travel alongside ciphertext, while permissions to use wrapping keys must be protected separately. [OWASP Cryptographic Storage: encrypting stored keys](https://cheatsheetseries.owasp.org/cheatsheets/Cryptographic_Storage_Cheat_Sheet.html#encrypting-stored-keys).

The cryptographic processing domain is a design boundary, not automatic hardware certification or proof keys cannot be extracted from memory. Teams must specify concrete modules, libraries, services, and real threat models before claiming such properties.

### 2.2. Sample Decisions

| Item | Rule used in the exercise |
| --- | --- |
| Wrapping key scope | Each organization has its own key space; key versions are clearly identified |
| Data key | One fresh DEK per created report; never reused to protect another report |
| Content protection mechanism | Authenticated mechanism per organization-approved algorithm suite and parameters |
| Nonce rules | Strictly follow chosen mechanism, including concurrency and state-recovery conditions |
| Key usage permissions | Separate create/wrap, unwrap-to-read, key migration, and administration |
| New-data wrapping cycle | A KEK version must not be used for new wraps starting at 90 days post-activation |
| Active reports | Standard retention 30 days, unless a valid hold applies |
| Recovery backups | May remain needed up to 180 days per confirmed backup policy |
| Destruction conditions | No remaining readable dependencies, no hold blocking destruction, proper authority and evidence |
| Destruction waiting period | Minimum 7 days from decision to enter pending destruction, applicable in this exercise design only |

The 90-day cycle does not dictate when a key may be destroyed. Old backups may reference older versions longer; key retention must follow the true dependency graph.

If algorithm suites, parameters, modules, or usage limits remain undecided, log confirmation tasks. Never report a design ready merely because a table lists durations.

### 2.3. Protection Goals and Limits

Encryption addresses certain unauthorized data-read paths yet does not replace authorization on reports. A download gateway can use keys technically accurately while still returning data to an unauthorized user if business checks fail.

Never promise key rotation will reclaim already-copied data. Never assume disabling a service account invalidates key material already exported outside the system.

## 3. Key Classification, References, and Dependencies

### 3.1. Objects That Must Not Be Conflated

| Object | Role | Management details to clarify |
| --- | --- | --- |
| DEK | Protects report contents | Generation source, data scope, nonce, and usage limits |
| KEK | Wraps or unwraps DEKs | Version, state, permissions, dependencies, and management location |
| Logical key | Management group spanning versions | Owner, purpose, policy, and version active for new writes |
| Current alias or route | Pointer to version used for matching operations | Never replaces version history needed to read old data |
| Service credentials | Used by workloads to call the key service | Lifetime, revocation, and permissions; not the DEK or KEK itself |
| Signing, MAC, or TLS keys if any | Different cryptographic purposes | Separate lifecycles; never automatically shared with report KEKs |

Rotating worker credentials may be needed upon access compromise, yet does not replace compromised cryptographic material. Conversely, changing KEKs while leaving unauthorized identities able to unwrap anew does not finish incident response.

### 3.2. Key–Data Dependency Graph

```mermaid
flowchart LR
    K1["Org A KEK - version 1"] -->|protects| W1["Wrapped DEK of report R1"]
    K1 -->|protects| W2["Wrapped DEK of report R2"]
    W1 -->|valid unwrap| D1["DEK R1 in crypto domain"]
    W2 -->|valid unwrap| D2["DEK R2 in crypto domain"]
    D1 -->|context-bound decrypt| C1["Ciphertext R1"]
    D2 -->|context-bound decrypt| C2["Ciphertext R2"]
    B["Old data and metadata backups"] -->|still references| W1
    B -->|still references| W2
```

Arrows depict logical dependencies, not long-term plaintext DEK storage. Backup metadata may still require old KEK versions even when active data uses new metadata.

When evaluating destruction, trace backups, retained temp files, derivatives, and data under special holds. Zero records in the active store does not prove zero remaining dependencies.

### 3.3. Minimum Key Inventory

| Field | Meaning |
| --- | --- |
| Logical key ID and version ID | Distinguishes management entity from key-material or service versions |
| Owner and tenant | Data-accountable party, key space, and usage domain |
| Purpose, mechanism, policy version | Permitted operations and selection basis |
| Management location | Service, account, region or module, and recovery dependencies |
| generatedAt, activatedAt | Creation and activation timestamps; never altered by alias swaps |
| newUseNotAfter | Cutoff timestamp for protecting new data or DEKs per policy |
| State and incident state | Operational state separated from suspected or confirmed compromise |
| Permissions and principals | Who wraps, unwraps, migrates, disables, or destroys |
| Dependencies | Active data, backups, manifests, and hold decisions |
| Change history | Who, when, under what basis, verified outcome vs. command sent only |
| Termination conditions | Zero-dependency proof, approvals, waiting period, and destruction outcome |

Never store plaintext keys in the inventory. Identifiers, states, and dependency graphs may also be sensitive; allow viewing only by those with need and proper permissions.

## 4. State and Timing Model

### 4.1. Internal Model for KEK Versions

| State | Allowed in the exercise | What must not be inferred |
| --- | --- | --- |
| Prepared | Check configs and pre-activation conditions | Not yet usable for production data |
| Active | Wrap new DEKs within limits; valid unwraps per permissions | Not inherently open to every identity or org |
| LegacyRead | Read old data, or support key migration under dedicated rights | No new wraps for production jobs |
| Disabled | Unused across policy-disabled interfaces | Does not prove plaintext copies outside the system are disabled |
| PendingDestruction | Waiting state while all required conditions remain verifiable | Not yet destroyed; waiting decision may still be canceled under authority |
| Destroyed | Unusable and unrecoverable within verified scope | Does not assert every secret copy outside control boundaries vanished |

This is an exercise design model, not mandatory state names from a standard or every key service. Map it onto actual platform APIs, policies, and behaviors.

```mermaid
stateDiagram-v2
    [*] --> Prepared
    Prepared --> Active: Activate when conditions met
    Active --> LegacyRead: Cut over to new version
    Active --> Disabled: Isolate under authority
    LegacyRead --> Disabled: Cease use and check dependencies
    Disabled --> PendingDestruction: Conditions met and approved
    PendingDestruction --> Destroyed: Waiting period ends and verified
    PendingDestruction --> Disabled: Cancel pending decision under authority
```

The diagram does not self-grant state-transition authority. When disabled due to suspicion, resuming usage requires separate evaluation; never move back to Active merely because the system needs to run.

### 4.2. Compromise Status Is a Separate Attribute

Track Clear, Suspected, or Confirmed alongside incident records. A version within its normal cycle may still require early retirement given proper basis. A LegacyRead version can also be suspected compromised.

Keys confirmed compromised must never return to normal use via relabeling. If operations are needed for controlled migration or recovery, dedicated scope, permissions, and decisions are required.

### 4.3. Rules at Time Boundaries

In this exercise, a KEK may perform new wraps only when usage time is strictly less than `activatedAt + 90 days` and state permits. Right at the boundary, disallow new operations. Days in this example are 24-hour units per the agreed time source, never client-clock chosen.

Jobs retrieving a key reference before the boundary yet executing after must still meet conditions at the policy-specified time. Check old routes, caches, and direct calls so new aliases never become the sole protection layer.

Creation, activation, stop-new-writes, stop-reads, and destruction timestamps carry distinct meanings. Renaming, copying, or re-wrapping must not restart usage clocks for the same key material.

## 5. Designing Usage Paths and Permissions

### 5.1. Report Creation and Read Flows

```mermaid
flowchart LR
    W["Worker with valid job"] -->|data and context| C["Cryptographic processing domain"]
    C <-->|create, wrap, unwrap per permissions| K["KEK management service"]
    C -->|ciphertext and metadata| S[("Report store")]
    U["User"] --> G["Download gateway checking identity and permissions"]
    G -->|read exact report| S
    G -->|ciphertext and established context| C
    C -->|contract-verified content| G
    G -->|permitted content| U
```

In implementation, determine which flows carry plaintext data keys and inside which boundaries they reside. The exercise requires plaintext DEKs never return to workers or business APIs; do not assume a process complies merely because an API is named "crypto".

Context including organization, report, and format version comes from authoritative relationships. Never let clients choose arbitrary key references or organizations for the service to unwrap on their behalf.

### 5.2. Sample Permission Matrix

| Principal | Required permissions | Rights never self-granted |
| --- | --- | --- |
| Business worker | Request encryption of reports for permitted jobs | Cannot read KEK material or request decryption of arbitrary reports |
| Download gateway | Request decryption within verified scope | Cannot assign permissions, change aliases, or destroy keys |
| Crypto domain | Invoke key ops matching tenant, purpose, and valid data | Cannot bypass business checks or export plaintext keys to disallowed channels |
| Key-migration process | Unwrap or migrate within approved scope | Cannot export customer data or choose arbitrary organizations |
| Key administrator | Perform lifecycle changes within granted permissions | Does not inherently read report contents |
| Destruction approver | Evaluate conditions and approve per authority | Cannot alter dependency evidence to satisfy conditions |

An admin able to modify policies to self-grant access remains a risk to evaluate. Splitting role labels while one person can edit all permissions, delete audit, and read data fails to achieve effective separation.

### 5.3. Key Material, Caches, and Error Data

Never write plaintext DEKs, plaintext KEKs, or credentials into logs, source configs, deployment images, or error reports. Check dumps, traces, temp files, and diagnostic tools capable of capturing memory.

This exercise forbids holding plaintext DEKs in caches shared across requests. If another design uses caching, establish dedicated policies for duration, scope, permissions, revocation, and threat models.

In managed-memory runtimes, setting null or overwriting an array does not prove every copy of sensitive material was wiped from all memory regions. Requirements must align with chosen modules, libraries, and runtime capabilities.

## 6. Creation, Activation, and Versioned Metadata

### 6.1. Conditions for Putting Keys into Service

Before activation, confirm purpose, owning organization, approved mechanism and parameters, proper generation source, permissions, location, audit, recoverability, and owner.

Test keys must never silently turn into production keys; never reuse material across environments for convenience. Importing external keys, if permitted, requires provenance, verification, and dedicated procedures.

Activation is a stateful change with history. Never let a newly created object become usable by every service before related policies are ready.

### 6.2. Metadata of Encrypted Objects

Example test data:

```json
{
  "format_version": 1,
  "tenant_id": "org-A",
  "report_id": "report-51",
  "payload_scheme_id": "approved-payload-profile-1",
  "payload_version": 3,
  "dek_reference": "dek-report-51",
  "kek_version_reference": "org-A-kek-v2",
  "wrapped_dek_reference": "wrapped-dek-record-51-v2",
  "payload_object_reference": "ciphertext-object-51-v3",
  "context_schema_version": 1
}
```

These are references, not complete ciphertexts. Real formats also require data like nonces, authentication tags, or mechanism-mandated parameters. Those values and wrapped DEKs must be preserved, bound, and read per contract.

`dek_reference` is not key material. `kek_version_reference` must not come from untrusted input to select any key the service can access. Routing fields, objects, and tenant relations must reconcile against policy and managed data.

### 6.3. Stable Context vs. Mutable Context

If the design uses authenticated associated data for content, specify canonical representation and versioning. Stable attributes like organization and report bind data to the exact object.

Never bind a frequently changing routing attribute into content authentication while promising key re-wrapping without touching ciphertext. If changing that attribute alters the context, migration plans must account for updating content protection per mechanism.

Metadata used for key wrapping also needs proper protection and context checks. Associated data must not be treated as secret merely because it is authenticated.

## 7. Designing Rotation and Data Migration

### 7.1. Distinguishing Operations

| Operation | What changes | What does not automatically change |
| --- | --- | --- |
| Changing current route or alias | Key or version chosen for new operations | Old data's metadata, ciphertext, and dependencies |
| Creating a new KEK version | Material or version protecting DEKs | Existing DEKs and encrypted contents |
| Re-wrapping DEKs | DEK wrapped under the new KEK | DEK material and content ciphertext if context is designed compatibly |
| Creating new DEKs and re-encrypting | Data keys, ciphertexts, and matching metadata | Old copies already existing elsewhere |
| Rotating service credentials | Service-call rights and access identities | Compromised key material or already-read data |

OWASP notes re-wrapping DEKs does not reset usage limits of the DEK itself; changing DEKs for encrypted content requires data re-encryption. This is a vital distinction when choosing approaches. [OWASP: cryptoperiods and rotation](https://cheatsheetseries.owasp.org/cheatsheets/Key_Management_Cheat_Sheet.html#cryptoperiods-and-rotation).

Never report "rotated all data keys" when only swapping aliases or wrapping layers. Nor assume every file must re-encrypt on every routine KEK rotation if design and policy permit alternatives.

### 7.2. Routine KEK Rotation Procedure

Suppose organization A uses K1 and prepares K2:

1. Check inventory, dependencies, usage limits, and ability to finish before the stop-new-wraps milestone.
2. Create K2, configure policy, audit, and test access using permitted test identities.
3. Activate new wrapping route to K2 via versioned, authorized operations.
4. Stop new wraps with K1 at required enforcement points; not just changing admin UIs.
5. Verify new jobs use K2, including nodes with stale config and jobs holding K1 references.
6. Transition K1 to LegacyRead per policy.
7. If needed, re-wrap stored DEKs under K2 using a separately authorized process.
8. Evaluate active data, backups, and holds before moving to disable or destroy K1.

Old data must look up exact versions rather than trying the new alias to decrypt. Retaining K1 for reads has dedicated scope and permissions; it must not permit workers to continue wrapping new jobs with K1.

If the platform auto-rotates material behind one logical key, understand how it identifies and consumes old versions. Never assume an API with a "rotate" button handles every application-required step.

### 7.3. Migration Must Tolerate Interruptions

Each object needs a migration ID, source version, target version, and progress timestamp. Updating wrapped-DEK references must stay consistent with metadata; mid-step errors must not leave the system pointing to an incomplete write.

Version checks or compare-and-swap conditions may be needed so two processes do not overwrite each other's outcomes. Retries must recognize already-migrated objects without altering contexts or creating uncontrolled duplicate outputs.

Tests include stopping after creating the new wrap, before updating metadata, after commit with lost response, and two processes handling one object concurrently. Keep enough state to resume or roll back within allowed scope without unlawfully re-enabling K1 new wraps past deadline.

### 7.4. Old Backups Are a Separate Dependency Group

Immutable backups may contain K1-wrapped DEKs and old metadata. Re-wrapping active data does not alter those backups. Keeping K1 for controlled reads until backups expire—or building a backup-migration plan—may be needed.

Migration-completion conclusions must state scope: active data, backups, exports, or all known dependencies. Never use a zero count in the primary store as the sole condition to destroy K1.

If policy mandates stopping reads earlier than required data retention, that conflict must be resolved by design or authorized decision rather than letting destruction scripts pick one side.

## 8. Usage Limits, Nonces, and Altered Data

### 8.1. Calendar Age Is Not the Only Limit

Designs must document limits of the chosen mechanism: data volume, operation count, input length, nonce conditions, or other parameters. K1's 90-day cycle does not prove DEKs stay within limits.

If a mechanism requires non-repeating nonces under one key, know the uniqueness domain and who enforces it. One fresh DEK per report changes the domain yet does not automatically cover re-encryption, chunking, or retries under the same DEK.

In particular, if a job retries with different content while reusing the same DEK and nonce, the design may violate mechanism preconditions. Policy needs rules for attempts, state, and resumption rather than checking one function call in isolation.

### 8.2. Concurrency and State Recovery

Consider multiple nodes, threads, snapshots, rollbacks, and cloned environments. A nonce counter or key-usage mark restored to an older value can cause unintended reuse.

Zero collisions in a sample do not prove uniqueness is guaranteed. Combine mechanism analysis, state storage, operational bounds, and deliberate tests.

When safe values cannot be generated or mandatory key state cannot be verified, never fall back to fixed values or default keys to proceed. Failure behavior must deny operations or keep jobs incomplete per contract.

### 8.3. Content and Context Authentication

Test wrong tenant, wrong report, altered metadata or ciphertext, wrong key, and truncated data. Where whole-object verification precedes publication, errors must leave no downloadable plaintext files.

If using chunked formats, know what each chunk authenticates and how whole-object completion is verified. Reordering, dropping, or duplicating chunks must never let an incomplete file pass as a valid report.

Key references and metadata stored beside ciphertext still need write permissions, context checks, and proper integrity. "Not secret" does not mean freely modifiable.

## 9. Handling Suspected Key Compromise and Revocation

### 9.1. Distinguish What Was Actually Affected

| Scenario | Questions and actions to evaluate |
| --- | --- |
| Workload credentials stolen | Which operations did the identity run and when; how to revoke rights and rotate credentials? |
| Potential unauthorized unwrap calls | Which DEKs or contents might have been obtained; must data keys change too? |
| DEK material exposed | Which ciphertexts used that DEK, who may hold copies, what re-encryption and delivery limits apply? |
| KEK material exposed | Which wrapped DEKs and backups could be unwrapped outside the system? |
| Metadata or key altered | Was it switched to adversary-controlled keys or serving wrong data? |
| Key service unavailable | Is it service, permission, config failure, or lost material; which recovery preserves confidentiality? |

Non-exportable KEKs in a KMS do not prevent an identity with unwrap permissions from exposing data. Conversely, one anomalous call does not prove KEK material left the module; keep certainty levels accurate.

### 9.2. Sample Response Sequence

- Record incident, affected keys or identities, timestamps, and known evidence.
- Stop protecting new data under the suspected version per proper authority and scope.
- Revoke permissions or disable needed operations; verify enforcement across relevant points.
- Preserve audit and investigative data without copying key material into ordinary records.
- Create replacement environments, identities, or keys per an evaluated plan.
- Decide whether to re-wrap, replace DEKs and re-encrypt, or keep data restricted.
- Assess realized impact and residual risk; reopen under approved conditions.

Do not destroy keys immediately just to look responsive if recovery, investigation, or retained data still needs them. Yet do not keep using them indefinitely out of fear of disruption; decisions must rest on facts and authority.

### 9.3. Why Re-Wrapping May Suffice Less Than Expected After Compromise

Suppose an adversary already has a DEK, or both the compromised KEK and old wrapped DEK. Re-wrapping the same DEK under K2 does not invalidate the DEK copy the adversary holds. Protecting new data or future data versions from that material may require fresh DEKs and reprocessing content.

Re-encryption still cannot reclaim old plaintext or ciphertext copies the adversary already holds keys to read. Response outcomes must therefore state closed paths and irreversible impacts, rather than merely reporting "rotation succeeded".

With symmetric authentication mechanisms, key compromise can also undermine trust in data produced under that key. Check corroborating sources and data state before picking backups for recovery.

### 9.4. Revoking Permissions Is Not Destroying Material

When the management source confirms a disable operation completed, new in-scope requests must obey that state. Specify command-completion time, propagation mechanisms, and per-point behavior rather than treating a UI showing Disabled as proof all nodes stopped.

Unwrapped DEKs already inside processing domains might not vanish when a KEK is disabled. While this exercise forbids shared DEK caches, still specify in-flight jobs, pre-publication checks, and process isolation if needed.

Preventing external use once material is exported is a separate limit. Never set a goal to "revoke all leaked key copies" lacking an enforceable mechanism.

## 10. Recovery and End of Lifecycle

### 10.1. Recovery Requires a Complete Dependency Set

Data recovery may need ciphertext, wrapped DEKs, KEK version IDs, context schemas, object metadata, service identities, and permission policies. Restoring only the file store does not guarantee readable content.

With non-exportable KEKs, recoverability depends on chosen service features, accounts, regions, and protection mechanisms. Never ask staff to copy plaintext keys to files to create an unauthorized "backup".

Confirm which loss scenarios are supported: single-node loss, processing-region loss, policy error, accidental deletion, or total loss of key-service access. Evidence for the first scenario does not cover the last.

### 10.2. Old-Backup Drills

Drills need a backup still using K1 while the live system uses K2 and some permissions were revoked. The goal is reading retained authorized data with the exact version while not reopening revoked permissions.

If the backup has key metadata absent from the current inventory, use controlled reconciliation. Never brute-force every key the service can access and take whichever decrypts; that can mask organization-relationship and routing bugs.

Time and recovery-point objectives must be decided separately by the business. "Successfully decrypting one test file" does not prove full recovery of all data, in all scenarios, on time.

### 10.3. Conditions to Enter Pending Destruction

Before PendingDestruction, require:

1. Key is no longer used for new protection.
2. Active data, backups, derivatives, and key-wrapping relationships have been checked.
3. All data still requiring readability has a verified valid path.
4. No holds or applicable obligations block that action.
5. Proposer, independent approver per policy, and clear justification exist.
6. Records exist for state, scope, check results, and earliest destruction date.

The exercise's 7-day waiting period starts only after a valid decision. At the end of waiting, re-verify conditions; elapsed time alone does not turn a wrong decision into an authorized one.

### 10.4. Destruction, Deleting References, and Deleting Data Are Three Different Things

Deleting an alias or application record does not prove key material was destroyed. Scheduling destruction also does not mean destruction completed. Reconcile service state, managed copies, and verification scope.

Losing decryption capability via key destruction holds meaning only where no recoverable key material remains to restore read capability. Exported plaintext or plaintext DEKs kept elsewhere are not erased merely because a KEK in the service was destroyed.

Never destroy a shared KEK to erase one single report if other reports still depend on it. Even after deleting wrapped DEKs in the active store, old backups of them may still need examination before declaring unreadability.

Outcomes must state what was executed, on which versions and domains, along with limits. Never use the term "crypto-shredding" in place of evidence covering all in-scope dependencies.

## 11. Translating Design into Verifiable Requirements

| Requirement | Commitment | Key evidence |
| --- | --- | --- |
| KL-01 | Every key type has managed purpose, owner, version ID, state, and dependencies | Inventory, schemas, history, and out-of-inventory detection checks |
| KL-02 | Creation and activation meet mechanism, generator, permission, and environment policies | Config/module reviews and ineligible-activation tests |
| KL-03 | Business APIs receive no plaintext KEK or DEK material outside finalized boundaries | Interface checks, logs, traces, errors, and material-handling locations |
| KL-04 | Key operations enforce tenant, purpose, principal, and business permissions | Wrong-org, wrong-op, wrong-context, and out-of-scope identity tests |
| KL-05 | No new wraps using expired or retired versions | Before, at, after boundary; stale routes, caches, and pre-fetched reference jobs |
| KL-06 | Rotation and migration keep data readable per policy, tolerating retries and concurrency | Partial migration, mid-step faults, and metadata reconciliation tests |
| KL-07 | Nonces and usage limits comply with mechanism across full shared scope | Design reviews, retry, restart, rollback, and concurrency tests |
| KL-08 | Proper incident response for suspected credential, DEK, or KEK compromise | Drills for isolation, replacement, migration selection, and residual assessment |
| KL-09 | Recover data alongside keys, metadata, and current permissions within finalized scope | Drills on old backups, old versions, missing dependencies, and revoked rights |
| KL-10 | Destruction occurs only when eligible, authorized, past waiting period, and verified | Active dependencies, holds, canceling pending decisions, and verified completion |
| KL-11 | Lifecycle and key-usage events logged per policy without secret material | Trace identities, versions, purposes, decisions, outcomes, and errors |

Rows are summaries that must split into detailed requirements when containing multiple independent commitments. Do not close KL-06 merely because an alias swapped, or close KL-09 because a backup job reported success.

### 11.1. Example Requirement at Cutover Time

```text
KL-05 — Stop New Wraps Using K1

When version K1 reaches newUseNotAfter or is transitioned by an authoritative
source to a state disallowing new wraps, all in-scope new-wrap operations
must be rejected for K1.

Jobs that fetched a K1 reference prior to the boundary must not use that reference
to bypass conditions at the time the operation executes.

Cut over to K2 only along approved routes and policies.
Do not fall back to K1 against state when K2 or the key service fails.
```

Re-wrapping for key migration has distinct permissions and semantics: K1 may serve as source key to unwrap, never as target key for new protection. Tests must distinguish these two actions.

### 11.2. Audit Without Containing Key Material

Events should carry key reference, version, tenant, operation, principal, approval basis, before/after states, timestamp, outcome, and job ID. Never log plaintext keys or full service responses that might hold sensitive material.

Sending a command and observing completion may be two events. Policy changes, re-enabling, route swaps, migration, and destruction also need traceability. The audit domain needs proper permissions and lifecycles rather than being editable by every key user.

### 11.3. Tracing Risks to Requirements

```text
Risk: destroying K1 while backups still contain K1-wrapped DEKs
  -> Dependency catalog and retention durations
  -> KL-01, KL-09, KL-10
  -> Manifest design, recovery permissions, and destruction blocks
  -> Old-backup recovery tests, destruction-with-dependencies tests
  -> Evidence by service version, configuration, and test data
  -> Decisions to retain, migrate, or end lifecycle
```

From a requirement, trace back to risks and conditions to prove. From a service or policy change, trace forward to affected evidence—not just implementation tickets.

## 12. Test Suite and Drills

| Case | Scenario | What must be proven |
| --- | --- | --- |
| TC-KL-01 | Create test key, wrong environment, or unapproved config | Does not auto-activate into production keys |
| TC-KL-02 | Wrap-only identity calls unwrap; tenant A uses B's key | Denied per permissions; leaks no key or content |
| TC-KL-03 | Valid encrypt/decrypt, wrong context, altered metadata or ciphertext | Exact data when valid; failures release no out-of-contract content |
| TC-KL-04 | Before, at, and after 90-day mark | No new wraps past boundary; age not reset by alias swap |
| TC-KL-05 | Job holds K1 pre-cutover, executes afterward | Does not bypass state via old reference |
| TC-KL-06 | Route change, partial migration, and lost responses | Old and new data route accurately; retries corrupt no metadata |
| TC-KL-07 | Two processes migrating the same object | No unconditional overwrites; never points to incomplete wrap |
| TC-KL-08 | Restart or restore nonce-generator state | Violates no mechanism rules due to stale state |
| TC-KL-09 | Key service timeout, denial, or disablement | Uses no default keys, stores no plaintext, reports no false success |
| TC-KL-10 | Service-call credential leak, suspected DEK or KEK leak | Picks right isolation and migration scope without treating all scenarios identically |
| TC-KL-11 | Restore backup still on K1 after system moved to K2 | Valid data readable with right version; preserves current permissions |
| TC-KL-12 | Destruction requested while backups or holds exist | Blocked; does not auto-destroy when waiting ends if conditions fail |
| TC-KL-13 | Approved destruction, then attempt use or in-scope recovery | Outcome matches state and remaining capabilities clearly recorded |
| TC-KL-14 | Logs, dumps, and error reports across above cases | No secret material leaves permitted locations |

### 12.1. Creating Evidence

Use test keys, data, and identities in permitted environments. Never destroy or disable production keys just to complete an exercise. Irreversible test operations require dedicated fixtures and scope.

Record requirement versions, cryptographic policies, modules or services, configs, states, test data, methods, and results. Record safe references only; never copy real key material into reports.

A mocked test can exercise application failure branches, yet does not prove real service permissions or lifecycles. Matching integration evidence is required for those commitments.

### 12.2. Limits of Conclusions

Not finding a key in one log search does not prove all dumps and backups are free of keys. Zero nonce collisions in a sample does not prove uniqueness across all runs. Swapping an alias successfully does not prove data migration finished.

One successful backup decryption proves the tested data and dependencies, without automatically covering every regional-loss scenario. Unverified portions keep separate statuses; never turn plans into effectiveness evidence.

Re-evaluate when changing key services, permissions, mechanisms, contexts, retention policies, backup locations, or admin paths. Old evidence remains usable only within scope justified to remain unchanged.

## 13. Self-Evaluation and Common Mistakes

### 13.1. Illustrative Rubric

| Group | Max points | Signs of a strong submission |
| --- | --- | --- |
| Scope and key model | 20 | Separates material, references, versions, purposes, and tenants |
| States and permissions | 20 | Transition conditions, time boundaries, and authority |
| Rotation, migration, usage limits | 25 | Distinguishes re-wrapping, DEK replacement, nonces, faults, concurrency |
| Incidents, recovery, destruction | 20 | Accurate dependencies, retained data, irreversible aspects |
| Requirements and verification | 15 | Criteria, test cases, evidence, and residual risks |

Total points do not override mandatory conditions. A design destroying keys still needed for retained data, or letting every service use every organization's keys, still needs fixing despite extensive documentation.

### 13.2. Mistakes to Avoid

| Symptom | Problem | How to fix |
| --- | --- | --- |
| Every secret called an encryption key | Mixes keys, sessions, and credentials | Classify by purpose and operations |
| Having KMS means app is definitely safe | Omits permissions, context, and data-serving paths | Check both business and key permissions |
| Rotate means swap alias | Old data and old keys left unhandled | Document every step and completion scope |
| Re-wrapping equals changing DEKs | Content-protecting material may stay the same | Separate wrapping-layer migration from data re-encryption |
| Past 90 days so delete key | Risks losing data still needing retention | Use dependency graphs and destruction conditions |
| Zero references in one store suffices | Backups or derived data may still need the key | Inventory full scope and state limits |
| Disable invalidates leaked material copies | External copies may stay usable | Separate service permissions from material possession |
| Keeping raw keys in env vars or logs for recovery | Creates out-of-design key-exposure paths | Use approved management and recovery mechanisms |
| Nonce uniqueness checked in one process only | Misses multi-node, retries, and rollbacks | Define uniqueness domain and state persistence |
| Scheduled destruction means destroyed | Irreversible step not reached or backups remain | Verify actual state and scope |
| Backups exist so data is definitely readable | May lack keys, contexts, or permissions | Drill the entire dependency set |
| Rotating after compromise erases impact | Cannot reclaim data or keys adversary kept | Report closed paths and remaining impacts |

## 14. Practice Steps and Handover Conditions

### 14.1. Steps to Execute Yourself

1. List assets, goals, and threat models for multi-organization reports.
2. Diagram DEK, KEK, data, metadata, and backup relationships.
3. Build key inventory with states, owners, and timestamps.
4. Select or log confirmation tasks for mechanisms, modules, and usage limits.
5. Write permission matrices for business, crypto domain, key migration, and admins.
6. Specify creation, activation, cutover, reading old data, and re-wrapping.
7. Test interruption, concurrent migration, and jobs holding stale references.
8. Write three incident scenarios: credential leak, DEK leak, and KEK leak.
9. Design recovery of old backups when current permissions and keys have changed.
10. Define pending-destruction conditions, canceling decisions, and completion verification.
11. Convert decisions into requirements, test cases, and evidence.
12. Document open questions, owners, and residual risks.

You need not pick an algorithm arbitrarily just to fill tables. If security-impacting inputs remain undecided, disclose them and prerequisites for finalizing before deployment.

### 14.2. Handover Checkpoints

- Distinguishes data keys, wrapping keys, identifiers, versions, and credentials.
- Includes owners, purposes, generation sources, and material-handling boundaries.
- Each state and transition has permissions, conditions, and evidence.
- Stop-new-protection marks are not confused with stop-read or destruction marks.
- Permissions align to org and purpose; service privileges do not replace business checks.
- Metadata, versions, and contexts suffice for consistent reading and migration.
- Rotation and re-wrapping do not mask DEK usage limits.
- Behavior defined for timeouts, lost sources, retries, concurrency, and state recovery.
- Response distinguishes call-permission leaks, DEK material leaks, and KEK material leaks.
- Backups, keys, current permissions, and recoverability are evaluated together.
- Destruction has zero-dependency rationale, authority, waiting period, and verified scope.
- Audit holds no secret material; conclusions do not exceed evidence.

A key lifecycle design is usable when the team knows which keys protect which data, who may use them for what, and which conditions govern replacement or retirement. Design value lies in keeping confidentiality, integrity, and valid readability consistent across changes, while proving those commitments via tests and drills.
