# Vault Versioning

## 1. Why Does a Vault Need Versioning?

In a Privileged Access Management (PAM) system, credentials change over time: administrative passwords rotate, SSH keys are replaced, API keys are newly issued, or an erroneous value needs remediation. If every change simply overwrote the previous value, operations teams could barely tell who changed what, which consumers still used old values, or which state led to an incident.

Vault versioning is the mechanism for storing and managing versions of a secret object along with necessary metadata, relationships, and states. It supports change traceability, transition orchestration, and policy-driven recovery. The foremost value is not having many copies, but knowing which version is permitted for issuance, which version actually works on target systems, and who may access them.

For example, the service account password for `svc-reporting-prod` rotated from version `V7` to `V8`. The vault retains `V7` for reconciliation, while the database accepts only password `V8`. Selecting `V7` in the UI does not revert the database to the old password. Conversely, if the connector has not changed the target password yet, saving `V8` successfully does not prove `V8` can authenticate.

This lesson belongs to the Vault chapter and focuses on administrative accounts, service identities, and sensitive infrastructure. Versioning must tie to least privilege, rotation, time-bound grants, session monitoring, and audit evidence. Models in this lesson are reference designs, not API contracts or mandatory state names of a specific product.

## 2. Distinguishing Four Types of Changes

| Concept | What Changes? | What Is Not Automatically Guaranteed? |
|---|---|---|
| Secret version | Credential value or content managed by the vault | That the credential is valid on the target |
| Object or metadata revision | Policy reference, status, issuance pointer, or management attributes | That the secret value was changed on the target |
| Credential rotation | Actual password, key, or authentication privilege | That all consumers switched and all old sessions ended |
| Encryption key rotation | Keys protecting stored data or wrapping keys | That compromised passwords, SSH keys, or API keys lost validity |

Backup is a data recovery mechanism scoped by backup point-in-time. It differs from version history in the active datastore. Versioning does not replace backups, and backups do not replace orchestration of rotation and consumers.

Also distinguish static credentials from dynamically issued credentials. A static password object may have one version currently issued to consumers. For dynamic credentials, each issuance can create a distinct identity or lease with its own expiration and scope. Never force every lease into a shared "current" pointer model and discard subject and lifetime information.

## 3. Version Data Model

### 3.1. Object Reference and Version Reference

An object reference identifies a stable credential object, such as a service account's credential. A version reference identifies a specific content revision within that object's history. Consumers may request the currently issued version or, if permitted, a specific version.

Version identifiers may be numeric or unordered IDs. Never assume all platforms share a global counter or that the highest number is always permitted for use. The newest version chronologically might merely be a candidate awaiting verification.

Each version should have immutable content under the chosen model. To correct a secret value, create a new version instead of altering an existing version's content under the same ID. Status metadata may change per workflow, but requires history showing who changed it, when, and why.

### 3.2. Fields to Manage

| Data Group | Illustrative Content | Purpose |
|---|---|---|
| Scope | Tenant, object reference, target resource and account | Prevent using the wrong version for another object or tenant |
| Identity | Version reference, object revision | Traceability and concurrent-update control |
| Provenance | Actor, creation timestamp, operation ID, reason | Explain how the version originated |
| Issuance state | Candidate, published, retired from issuance | Distinguish newly stored values from values allowed for use |
| Target verification | Outcome, timestamp, resource, verification method | Know where and when the credential was checked |
| Lifecycle | Expiration, marked deleted, content destroyed, retention basis | Manage accessibility and data retention |
| Relationships | Previous version, rotation operation, related consumers | Reconcile transition progress |

A "valid" result must bind a timestamp and verification scope. Credentials can be changed outside PAM afterward, so one successful verification does not prove perpetual validity.

Do not use secret values or public password hashes as reconciliation IDs in logs. Low-entropy values can be guessed from hashes. Opaque version references and operation IDs typically suffice to correlate evidence without exposing secret content.

### 3.3. Issuance Pointer and Historical Content

The metadata example below contains no secrets and is not a specific product's configuration:

```json
{
  "tenant_ref": "tenant-reporting",
  "object_ref": "cred-reporting-prod",
  "object_revision": 42,
  "published_version_ref": "version-008",
  "versions": [
    {
      "version_ref": "version-007",
      "publication_state": "SUPERSEDED",
      "rotation_operation_ref": "rotation-previous"
    },
    {
      "version_ref": "version-008",
      "publication_state": "PUBLISHED",
      "rotation_operation_ref": "rotation-current"
    }
  ]
}
```

`SUPERSEDED` here only means the version is no longer issued by default. Knowing whether the old credential was revoked on the target requires execution-flow state and evidence—never infer it from a vault label.

## 4. Three States to Track Independently

A controllable design separates three questions:

1. **What does the vault store?** Is the version fully written, protected, and readable per permissions?
2. **What does the vault issue?** Which version is returned to a consumer in the current context?
3. **What does the target system accept?** Which credential actually authenticates, remains valid, or has been revoked?

These three states can diverge during rotation or upon failure. For instance, `V8` may be saved in a pending state while the target still uses `V7`; or the target switched to `V8` while publication failed to complete. Designs must represent transitional states rather than a single success/failure flag.

```mermaid
flowchart LR
    A[Protected candidate version] --> B[Change or issue credential on target]
    B --> C[Verify exact version on target]
    C --> D[Publish conditionally]
    D --> E[Consumers switch and verify]
    E --> F[Revoke old and reconcile]
```

This is a conceptual flow, not a fixed order for all credential types. For example, some platforms generate API keys on the target side and return the secret only once; there, you must ingest, safely persist, and handle errors immediately during key issuance rather than assuming the vault always generates values beforehand.

## 5. Using Versioning in Rotation

### 5.1. Accounts Supporting Only One Active Password

Suppose two reporting jobs share a database account that accepts only one password. Moving from `V7` to `V8` requires coordinating vault, connector, and consumers:

| Illustrative Time | Vault | Target System | Consumer |
|---|---|---|---|
| 09:00 | `V7` issued | Accepts `V7` | Jobs run normally |
| 09:04 | Enter transition state, prepare protected `V8` | Unchanged | Pause jobs and control new opens per plan |
| 09:05 | `V8` is candidate, not yet normally issued | Accepts `V7` | Ready to load new version |
| 09:06 | Save operation result and verify `V8` | Switched to `V8` | Hold resuming work until checks pass |
| 09:07 | Publish `V8` conditionally; stop issuing `V7` | Verify `V8` with fresh connection | Both jobs fetch `V8` and undergo functional check |
| 09:10 | Complete reconciliation, store evidence | No longer accepts `V7` password per target mechanism | Resume work and monitor errors |

Timestamps illustrate sequence only. Window length depends on the system, not fixed recommendations. The gap between changing the target and switching consumers must be explicitly designed: pausing tasks, blocking new connections, or applying platform-supported transition mechanics. Never assume a single password can always be swapped without disruption.

If new credentials are generated by the vault or a trusted component, management must protect and recover that value across failures where the target changed yet the vault did not finalize state. Never use uncontrolled temporary files to stage candidate values.

A timeout response after calling password-change does not prove the target did not change. Use operation IDs, pending states, and bounded verification. Never blindly mint `V9`, `V10`, and repeatedly reset the target simply because responses did not arrive.

### 5.2. Multiple Credentials Valid Simultaneously

On platforms supporting multiple API keys or multiple public keys, you can create the new credential, verify it, migrate consumers, and then revoke the old credential. Versioning must reflect bounded overlap windows and per-target results, not just a single "rotated" label.

If the target returns an API key value only once, handle secure persistence immediately upon issuance. When receiving partial responses or losing a value, reconcile by key ID and revoke abandoned new keys per platform capabilities. Never assume secrets can be recovered from metadata.

For SSH keys trusted across multiple hosts, each key, account, and resource binding must be verified separately. Deleting an old private key from the vault does not remove the old public key from hosts. Version history can help trace fingerprints and key transitions, while revocation must still be enforced at the authoritative trust source.

### 5.3. Never Treat a Vault Write as a System-Wide Transaction

The vault may guarantee an atomic local update within its deployment scope, yet does not implicitly share a transaction with servers, databases, and all consumers. Rotation workflows must handle partial failures, controlled retries, and actual-state reconciliation.

If the new version works yet consumers fail, complete the transition by fixing consumers. If the target credential disagrees with the vault value, run an authoritative reconciliation workflow. Never use versioning to mask state drift or auto-report success simply because a version ID was created.

## 6. Concurrent Updates and Compare-and-Set

### 6.1. Lost Update Risk

Two actors might simultaneously read revision 42 of an object. Actor A wants to publish `V8`; Actor B wants to publish `V9`. If both write unconditionally, the second write can overwrite the pointer and state without knowing about the prior change.

Compare-and-set (CAS) or conditional updates require current state to match the previously read condition. For instance, publishing `V8` succeeds only if the object's revision is still 42. Once A succeeds, B receives a conflict, re-reads, and re-evaluates; never auto-retry with an unconditional overwrite option.

Object revision differs from secret version reference. CAS conditions must carry the right semantics: creating a new version and publishing a version may be distinct operations. Do not grab a version number from one screen and assume it protects all metadata edits.

### 6.2. Conditional Publication

The pseudocode below illustrates control points, not production-ready code:

```text
publish_candidate(principal, tenant, object_ref, candidate_ref, expected_revision):
    verify_current_authority_and_tenant(principal, tenant)

    transaction:
        object = lock_object_within_tenant(tenant, object_ref)
        require object.revision == expected_revision
        candidate = find_version_within_object(object, candidate_ref)
        require candidate.is_available_for_publication
        require candidate.rotation_operation_is_current
        require target_verification_is_acceptable(candidate)
        require consumer_transition_conditions_are_satisfied()

        set_published_version(object, candidate)
        advance_object_revision(object)
        append_audit_and_outbox_without_secret()
    commit
```

Publication conditions may vary by consumer strategy, but must be explicitly defined. Verification evidence must match the target, exact version, and policy freshness requirements. Revocation of admin privileges or tenant state changes must also be evaluated at the right time, not solely at task start.

CAS protects updates in the state store; it does not prevent two processes from changing the target password concurrently. Coordinate operations, connector permissions, and actual account state. Timed locks are likewise insufficient if a stale worker can continue acting after lock expiry; designs need fencing or stale-result detection per integration capabilities.

### 6.3. Idempotency

A version-creation or publication request whose response was lost may be retried. Idempotency keys must bind to tenant, object, operation type, and corresponding request content. Same key and same request return the existing result or pending status; same key with different request content must fail as a conflict.

Do not mint a new version per HTTP retry and treat a long history as proof of frequent rotations. Versioning must distinguish transport retries from real business changes. Asynchronous events should carry only required references, never secret values for sync convenience.

## 7. How Do Consumers Read Versions?

### 7.1. Reading Published Versions vs. Pinning Versions

| Read Mode | Suitable When | Risks to Manage |
|---|---|---|
| Read currently permitted published version | Consumers must follow managed rotations | Must handle caches, version transitions, and current read rights |
| Pin version reference | A task needs to know the exact data used | Version may expire on target, be revoked, or lose read permission |
| Read history for investigation | Authorized staff must reconcile an incident | Should not expand into arbitrary reuse of old credentials |

Pinning a version aids traceability; it does not create perpetual access rights. Consumers still require authorization to read that version and use the credential on the target. For expired or revoked credentials, an existing version ID in the vault does not make them valid again.

"Latest" may be defined differently across products. If it means the most recently stored version, reading it directly can fetch an unverified candidate. Consumer contracts must state clearly whether they read the published version or the chronologically newest record.

### 7.2. Caches and Active Connections

Caches must key on tenant, object, version, and relevant permission context, with defined TTLs and refresh rules. When policy revokes access, continued use of cached copies is a practical limitation to account for. Never treat clearing one process's cache as erasing all credential copies.

Already-open database or SSH connections may continue functioning after a credential changes. Therefore, post-rotation consumer checks must perform fresh authentications. A job succeeding on an existing connection pool does not prove it switched to the new version.

On authentication failure, a consumer may reload the version via permitted mechanisms, but must bound retries and diagnose causes. Never loop through all historical versions trying to find one that still logs in; doing so can lock accounts, reuse revoked credentials, or hide drift.

For consistency across a multi-step job, pin the version reference at start and record it in evidence. When a job outlives permission expiration, apply renewal, new-credential issuance, or stop rules; never use pinning to bypass JIT time limits.

## 8. Data Recovery Differs from Credential Rollback

### 8.1. Three Actions Commonly Conflated as "Restore"

| Action | Impact in Vault | What Still Must Be Verified |
|---|---|---|
| Reopen a soft-deleted version | May allow re-reading content if supported and permitted by policy | Whether credential remains valid and permitted for use |
| Copy old content as a new version | Creates a new change derived from history | Whether target accepts that value and consumers switch properly |
| Restore from backup | Reverts data to backup state | Drift against target, revoked rights, and changes after backup time |

Exact semantics depend on platform. Operational design must state which action is occurring, never relying on a single "Restore" button to infer the entire auth path was restored.

If choosing to copy `V7`'s content into `V9`, keep `V7` immutable and record `V9`'s provenance, actor, reason, and operation ID. `V9` is a new historical version, yet its value may still be the old password. A new ID does not make an old credential safe or valid.

### 8.2. Preconditions Before Reusing Old Content

Verify at least:

- Content remains recoverable via permitted mechanisms and was not destroyed beyond published recoverability.
- Actor holds permission on the right tenant, object, version, and action type.
- Old value is not suspected compromised, not barred from reuse, and complies with current policy.
- Plans exist for handling target systems, consumers, and outage windows if credentials must change back.
- End-to-end checks, bounded retries, and independent recovery plans exist.

If `V7` is suspected compromised, remediation usually requires a controlled new credential and revoking the old value on the target. Never restore `V7` simply because it used to work reliably.

For single-password accounts, copying `V7` into `V9` does not change the target password currently set to `V8`. If changing the target is genuinely necessary, execute via authorized workflows and re-verify. For revoked API keys or untrusted SSH keys, re-reading private material from the vault does not restore target access either.

### 8.3. Avoid Blind Rollback During Incidents

Consumer failures can stem from caching, wrong endpoints, locked accounts, insufficient task privileges, or bad configs. Never assume every post-rotation error calls for reverting to the previous version.

An incident workflow should identify what version the target accepts, what the vault issues, and what each consumer actually used. From there, choose completing the cutover, fixing consumers, reconciling, or issuing a new credential. Reconcile unknown states instead of flipping pointers back and forth across values.

## 9. Authorizing Access to Version History

### 9.1. Current Read Rights Do Not Inherently Include History

Old versions may hold credentials that once had broad rights, private keys not yet revoked everywhere, or sensitive data scrubbed from the current version. History is therefore a distinct access surface requiring dedicated governance.

| Capability | Who Might Need It | Controls to Consider |
|---|---|---|
| Use published version | Workload or broker executing tasks | Exact tenant, object, purpose, and context |
| View historical metadata | Assigned operator or investigator | Do not expose secret content or other tenants' data |
| Read old version content | Authorized recovery or investigation team | Scope versions, timeframe, justification, and evidence |
| Create candidates | Onboarding or rotation agent | Cannot self-publish or read full history |
| Publish or restore | Management role per workflow | Condition checks and risk-based separation of duties |
| Destroy version content | Data lifecycle role | Clear scope, impact confirmation, and evidence |

These capabilities form a reference authorization model. If a product cannot split certain rights, document the gap and apply compensating controls; never claim separation merely because documentation assigns different role names.

History permission checks must evaluate current policy—never restore read access merely because a user held permissions when the version was created. Joining a new group also should not automatically grant access to all historical credentials.

### 9.2. Every Read Path Must Preserve Scope

APIs reading by version reference, exports, previews, restores, backups, and support tools can all reach historical content. Enforce tenant, object, and version checks server-side. A valid version ID belonging to another object must never be accepted just because sequence numbers match.

Version lists and metadata also require scoping. Resource names, creators, and change timestamps can expose operational detail even when secret values are masked. Do not filter only in the UI while leaving search APIs or export files containing unauthorized history.

### 9.3. Multi-Component Credentials

An object may require multiple coordinated fields, such as a private key and passphrase reference, or account identity and authentication value. Versioning must preserve consistency across components; reading a new private key with an old passphrase can break consumers.

Define what constitutes a consistent version and how cross-object component references work. Changes to sensitive metadata like target resources also require workflow and verification—never let someone alter an endpoint field to steer an old credential toward an unauthorized host.

## 10. Retention, Soft Deletion, and Destruction of Versions

### 10.1. Retention State Differs from Validity State

A version may stop being issued yet remain retained for investigation. It may also be marked deleted in the vault while the credential remains valid on the target. Track content retention, read eligibility, and authentication revocation separately.

| Illustrative State or Action | Possible Design Meaning | What Must Not Be Inferred |
|---|---|---|
| Retired from issuance | Not returned by default to normal consumers | That the credential was revoked |
| Soft-deleted | Content retained but normal reads blocked; reopenable per policy | That all copies vanished |
| Destroyed in active store | No longer readable or reopenable via that mechanism | That backups, exports, or caches lack the data |
| Object deleted | Object removed per lifecycle workflow | That the target account was disabled |

These semantics must be confirmed on the specific platform. Words like "delete" or "destroy" in an API do not inherently describe data outside the service.

If deleting a currently published version, the system needs explicit behavior: deny before cutover, transition via approved workflow, or halt issuance cleanly. Never silently fall back to an older version simply because it remains readable.

### 10.2. Retention Policies

Version counts and retention durations should reflect recovery needs, investigation requirements, long-lived secret exposure risk, and consumer dependencies. Never keep every private key forever merely for hypothetical rollback, nor destroy versions still needed by incomplete transitions.

Checks before destruction include publication state, pending operations, version-pinned consumers, evidence retention rules, and target revocation status. If a credential is compromised, revoking target auth may need to happen immediately even if metadata or content is retained for forensics; consumer dependencies are not an excuse to delay response.

Version count limits can cause errors when creating candidates or trigger automatic pruning per product rules. Verify policy and capacity before changing targets. Never let a workflow change a target password only to discover the vault cannot store the new version or just auto-pruned needed recovery data.

### 10.3. Encryption and Data Destruction

Retaining many versions increases the volume of secrets requiring protection. Data, decryption keys, copies, and key usage rights all require management. Rotating a wrapping key may not create a new credential version because the target authentication value did not change.

When using key destruction to render data undecryptable, identify which versions and tenants that key protects, where key copies remain, and whether data was exported. Destroying a shared key can affect many objects; deleting a metadata entry does not prove all secret copies were erased.

## 11. Versioning When Restoring from Backup

A backup taken when `V7` was published may be restored after the target already rotated to `V8`. The restored vault will hold stale data and may lack the value needed to access the target. Version history inside the backup also reflects only what was backed up at that time.

Recovery procedures must determine backup scope and staleness, required decryption keys, target account state, and permission changes after backup time. The system may need to remain in a reconciliation state before enabling automatic rotation or broad issuance.

Never reset the target back to `V7` just to match restored data, especially if `V7` was revoked due to suspected compromise. Use independent management paths or authorized reconciliation workflows to establish a new credential, store it, and verify it properly.

Backups can also resurrect old policies, tokens, or operation states. Restoring data does not inherently restore prior usage rights. Reconcile authorization, lease, and session states per architecture, preserve recovery evidence, and prevent stale events from republishing revoked versions.

A version destroyed within committed scope may no longer be recoverable. Never plan assuming a backup can always rescue every case; recovery capabilities and limits must be tested against data and key retention policies.

## 12. Audit Evidence and Operational Observability

Versioning must help answer concrete questions: who created `V8`, why, when `V8` was published, which consumers used it, when `V7` stopped being issued, and how `V7`'s rights on the target were revoked.

An evidence chain may take the form:

```text
Change request
    -> rotation or credential-import operation
    -> object reference and candidate version
    -> target change and verification result
    -> publication decision and revision
    -> consumer issuance or session
    -> retirement from issuance, old revocation, and retention
```

A useful event typically includes tenant, object reference, version reference, actor, server-side timestamp, action type, outcome, reason code, and operation ID. For publication, record before-and-after references plus revision or relevant conditions. For admin sessions, link actual human identity, grant, and session ID where available.

Record important deny decisions and failures, especially history reads, exports, restores, and content destruction. Operators must distinguish a denied request, a pending task, and a target change with an unknown outcome.

Never log secrets, private keys, passphrases, or usable tokens. Error responses and debug data also require control; masking secret fields in the UI is insufficient if connector traces still print values. Audit viewing rights and log modification/deletion rights must be governed properly.

Track backlogged candidates, time from creation to publication, CAS conflicts, consumers still pinned to old versions, post-cutover auth errors, and unusual history reads. A vault secret read does not prove all subsequent uses were observed; combine evidence at brokers or target systems per usage model.

For rotation, success metrics must reflect committed milestones: secret write succeeded, target verified, consumers switched, or full workflow completed are distinct milestones. Never collapse them into one number without stating what it measures.

## 13. Design Test Matrix

The scenarios below test designs in authorized environments using dummy credentials or lab accounts. They are not instructions to run against live production systems.

| Scenario | Required Behavior | Key Evidence |
|---|---|---|
| Create `V8` as candidate | Stored, yet normal consumers do not auto-read `V8` | Status, read permissions, publication pointer |
| Publish `V8` after valid checks | Conditionally switches reference while keeping `V7` history | Revision, audit, verification result |
| Two actors update from same revision | Only conditional update succeeds; other receives conflict | CAS outcome and final pointer |
| Resend same request after lost response | Does not mint unwanted extra versions or operations | Idempotency key and saved result |
| Actor with current-only access requests `V7` | Readable only if corresponding history permission exists | Server-side decision, not just UI button state |
| Tenant A user supplies B's version ID | Cannot read, export, or restore B's content | Query scope, decision, non-disclosing response |
| Target changed but response timed out | Retains unknown state and reconciles safely | Operation ID, target verification, no blind resets |
| Consumer still uses old connection | Not treated as proof `V8` is in use | Result of a fresh authentication and actual version reference |
| Deletion requested for published version | Follows policy; no silent fallback to old value | Decision and issuance state |
| Restore `V7` content as `V9` | Preserves provenance; re-evaluates policy and target validity | `V9` history, policy check, end-to-end test |
| `V7` suspected compromised | Never reused to fix consumer errors | Incident decision, new credential, target revocation |
| Restore backup having only `V7` while target is `V8` | Held from broad issuance or rotation until reconciled | Recovery status and authorized reconcile workflow |
| Version destroyed in active store | Unreadable/unreopenable via committed path; backup scope explained | API result and data/key retention policy |

Beyond primary APIs, test versioned read paths, exports, support tools, background jobs, and caches. A passing UI test does not prove other paths share the same controls. Evidence should pinpoint enforcing components and observed limits rather than checking a "versioning enabled" box.

## 14. Acceptance Criteria

A credential versioning design is ready for handover when the following are clear:

- [ ] Object reference, version reference, revision, and rotation operation are distinct; you know which component generates and checks each ID.
- [ ] Version content cannot silently change under the same ID; metadata and state transitions are traceable.
- [ ] Consumer contracts state explicitly whether they read published or chronologically newest records, plus pinning behavior.
- [ ] Mechanisms exist to protect candidates, verify the right target, publish conditionally, and handle partial failures.
- [ ] CAS or concurrency control has clear semantics; vault data locking is not confused with locking target-system actions.
- [ ] Retries are idempotent and reconciled; extra versions are never created to mask unknown outcomes.
- [ ] Current read, history read, create, publish, restore, and destroy rights are scoped by tenant and actual platform capability.
- [ ] Consumers are verified with fresh authentication after cutover, with cache limits and error-handling rules.
- [ ] Target rotation or revocation is verified separately from stopping issuance or deleting versions in the vault.
- [ ] Retention, soft deletion, content destruction, and backups have explicitly published scopes and limits.
- [ ] Recovery never revives compromised credentials or revoked rights; an independent reconcile plan exists.
- [ ] Audit correlates versions with requests, actors, targets, and consumers without storing secret values.

If a platform lacks a mechanism, document the limitation and compensating process. For example, lacking a separate publish action may require another coordination point or separating candidate objects from issued objects per supported design. Never assume illustrative labels in this lesson exist out-of-the-box as product features.

## 15. Design Practice Exercise

Suppose a vault stores credentials for two reporting jobs whose target account supports only one active password. `V7` is active and needs to transition to `V8`. Using dummy data, construct:

1. A metadata table for the object and two versions, distinguishing stored, published, and target-effective states.
2. A transition sequence covering candidate protection, pausing or coordinating consumers, changing the target, verifying, and checking via a fresh connection.
3. A scenario where two actors concurrently read revision 42, specifying update conditions and conflict handling.
4. Access rules for workloads reading the current version, investigators reading history, and staff permitted to destroy content.
5. A plan when the target switched to `V8` yet the vault failed to complete publication due to a lost response.
6. A plan when one consumer pins `V7` and `V7` is suddenly flagged as suspected compromised; do not use pinning as an excuse to delay required revocation.
7. A recovery plan from an older backup, including evidence needed to prevent issuing stale credentials or revoked permissions.

Outputs must explain at every moment what the vault holds, what consumers receive, and what the target accepts. Only when those three states are clearly governed does versioning support the PAM credential lifecycle in an operable, verifiable way.
