# Identity Retention

## 1. What Is Identity Retention?

**Identity retention** is defining and enforcing how long identity-related data is kept: which data must be kept, for what purpose, from what starting point the duration is measured, who may use it, and what must happen when the duration expires.

In IAM, identity data does not live only in an accounts table. It also exists in profile attributes, external identity links, memberships, granted permissions, credentials, sessions, devices, audit logs, synced copies, and backups.

A sound policy must satisfy two needs at once: keeping data required for defined operations and traceability, while not accumulating identity profiles indefinitely merely because the system has storage capacity.

For example, when an employee leaves an organization, the system must prevent access under the offboarding workflow. Certain evidence of prior administrative actions may still need to be kept under a separate policy. That does not mean the account should remain able to log in or that the entire personal profile must be kept for the same duration as logs.

Retaining data, permitting its use, and keeping the subject's access active are three distinct decisions.

## 2. Distinguishing Retention from Other Lifetimes and States

| Concept | Meaning | Must Not Be Inferred As |
|---|---|---|
| Account disabled | Account is prevented from performing certain actions per system mechanism | All data copies and all credentials have vanished |
| Deprovisioning | Removing or disabling accounts, permissions, and related resources in target systems | All logs and backups have been deleted |
| Token lifetime | Period a token may be accepted under contract and validation rules | How long the entire user profile must be kept |
| Session timeout | Duration or condition ending a session | Policy for deleting authentication logs |
| Data freshness | Whether data is recent enough for the decision to be made | Whether the data has reached the end of its retention need |
| Retention period | Duration to keep a data category for a defined purpose | Blanket permission to use data freely for any purpose |
| Deletion or anonymization | Deleting or transforming data via a specific method and scope | All copies handled merely because the primary table lacks a row |

An entitlement claim can be too stale to use for authorization while the audit record of that claim remains within its retention period. Conversely, an active account does not mean every attribute ever collected must be kept forever.

Do not wait until profile retention expires to revoke permissions. Permission revocation must follow state and security events immediately, whereas retention governs data lifecycle per category.

## 3. Inventorying All Identity-Related Data

Before setting durations, know where data resides and the relationships between copies.

| Data Category | Examples | Retention Questions |
|---|---|---|
| Identifiers and profiles | Subject ID, display name, email, unit | Which attributes are still needed once the usage relationship ends? |
| Account links | Mappings to other IdPs or SaaS accounts | When is the mapping no longer needed, and how to avoid future mis-linking? |
| Credentials and auth factors | Password hashes, MFA enrollment data, access keys | Upon disabling or deleting an identity, which must be revoked or removed? |
| Sessions and grants | Sessions, refresh token records, delegation grants | What enforces invalidation and cleans up state? |
| Permissions and relationships | Roles, groups, entitlements, approvals | Is current state needed, or which historical evidence is required? |
| Devices and risk signals | Device registrations, login evaluations | Are purpose, freshness, and retention scope still justified? |
| Audits and telemetry | Authentication events, privilege grants, privileged activity | What granularity enables traceability without duplicating profiles? |
| Derived copies | Search indexes, caches, analytics stores, export files | Who updates or deletes them when the source changes? |
| Backups and snapshots | Recovery copies, immutable copies | When does lifecycle end, and could restore bring old data back? |

Do not treat hashed or renamed data as outside governance scope. Password hashes are still data requiring protection. A pseudonymous ID can still link to a real person via a mapping table or auxiliary data.

Inventorying must also cover service accounts, workloads, and the people responsible for managing them. A retired workload can leave behind credentials or excessive permissions if only human accounts are tracked.

## 4. Tying Durations to Purpose and Data Category

Do not apply one blanket duration such as "keep everything for 5 years" across all of IAM. Different data categories have different purposes, sensitivities, and operational needs.

For each data category, define:

- The retention purpose and the person accountable for that purpose.
- Applicable systems, tenants, subjects, and related copies.
- The event that starts the retention clock.
- Approved retention duration and action upon expiration.
- Authorized exceptions, review conditions, and their limits.
- How execution is verified, including when a target system is failing.

Durations must be chosen from concrete requirements established for the system. This lesson does not prescribe a single mandatory timeframe across all organizations or all data types.

For example, account-operational purposes may end when the usage relationship ends. Investigation or audit purposes for certain events may persist longer. In that case, retain only data needed for the active purpose, with appropriate access controls.

If no purpose or owner can be identified, resolve that gap in data governance. Do not turn "undecided" into an indefinite retention policy.

## 5. Choosing the Right Clock Start Point

A duration cannot be implemented cleanly without a defined starting milestone.

| Milestone Type | May Fit | Risks to Avoid |
|---|---|---|
| Event occurrence time | Logs or historical evidence | Using log re-ingestion time to reset the entire duration |
| Copy creation time | Snapshots or export files | Failing to manage subsequent copies made downstream |
| End of usage relationship | Portions of profile after offboarding | Waiting on a status field that never gets updated |
| Credential expiration or revocation | Cleaning credential state per design | Confusing credential expiration with end of audit need |
| Closing event of specific purpose | Approval records or admin tasks | Having no clear closing event |

A generic `updatedAt` field is not necessarily a suitable retention clock. A daily sync job may update it and keep the data from ever reaching its deletion due date.

Similarly, do not let an external failed login attempt indefinitely refresh profile retention on an inactive account. If activity is used as a basis, define which activity is meaningful and which sources are trusted.

Late-arriving or amended events must follow explicit rules. Do not silently recalculate all durations from pipeline ingestion time if doing so skews the retention contract.

## 6. Account Lifecycle and Data Lifecycle Running in Parallel

An illustrative workflow can include two coordinated branches:

```text
Receive verified relationship-end event
    |
    +-> Access branch
    |     disable sign-in per design
    |     revoke related sessions, grants, credentials, and permissions
    |     deprovision target systems and track outcomes
    |
    +-> Data branch
          classify data still requiring retention
          determine retention clocks and valid exceptions
          strip attributes no longer needed
          delete or transform upon expiration
          handle copies and verify completion
```

An exception retaining data for investigation is not an exception allowing the account to keep accessing systems. Both branches require separate states and evidence.

If offboarding in a SaaS app fails, the system must surface incomplete permission revocation tasks. If the account is successfully locked yet backups remain within their approved lifecycle, reflect the corresponding data state rather than lumping everything into a meaningless `deleted=true` flag.

Even while an account remains active, evaluate unused attributes, stale authentication factor enrollments, and copies whose purpose has ended. Retention does not begin only after an account is deleted.

## 7. Deletion, Pseudonymization, and Keeping Minimal References

### 7.1. Options Have Distinct Meanings

| Option | What Changes | Limitations |
|---|---|---|
| Record deletion | Removes data from a specific store | Does not automatically handle replicas, logs, backups, or exports |
| Attribute removal | Keeps minimal record while dropping unneeded data | Remainder can still identify or link the subject |
| Pseudonymization | Replaces direct identifiers with controlled reference codes | Can be re-linked via mappings or auxiliary data |
| Aggregation | Keeps statistics instead of individual records | Small groups or many dimensions can still disclose info |
| Anonymization per appropriate assessment | Removes ability to tie data to an individual to the required degree | Cannot be claimed solely from dropping names or hashing emails |

Choices must rest on purpose and actual system capabilities. Do not relabel data as "anonymous" as a substitute for evaluating how the data can still be linked.

### 7.2. Tombstones and Retired Identifiers

Some systems must keep a minimal reference indicating an identity was deleted, to prevent restoration or mis-linking accounts. Such a record is commonly called a tombstone.

A tombstone does not need to contain the entire old profile. It needs its own scope, purpose, access permissions, and duration commensurate with the copies or recovery paths it must control.

Reusing an email or username for another person can cause mix-ups if applications treat them as unique linking keys. Historical data and new accounts must be separated using context-accurate identifiers, avoiding granting old permissions or exposing a former user's history to a new user.

Stable technical identifiers are also not a reason to keep all personal data attached to that code indefinitely. Separate the need to preserve references from the need to keep detailed profiles.

## 8. Enforcing Retention Across Multiple Systems

Deleting one row in the primary IAM store rarely completes the full job. Coordinate across all storage locations within the defined scope.

An execution task can transition through states:

```text
due -> check conditions and exceptions -> create task
    -> process each target -> verify each target
    -> complete / targets failing / held under exception
```

Task inputs require clear subject identifier, source or issuer, tenant, and data category. Do not use current email as the sole key for cross-system deletion because email can change or be reused.

Necessary technical properties include:

- **Properly scoped:** process only data of the specified subject, tenant, and purpose.
- **Idempotent:** re-running must not destroy a new identity's data or cause invalid states.
- **Per-target tracking:** distinguish request sent, acknowledged, and outcome verified.
- **Controlled retry:** failure at one target must not mask incomplete work or issue infinite commands.
- **Conflict checking:** detect holds, state changes, or data relationships requiring separate handling.
- **Minimal evidence:** log needed outcomes without storing back all deleted data.

Referential relationships must be reviewed before deletion. An order or audit record may still have independent retention needs; handle relationships by detaching references or reducing data per design instead of unscoped cascading deletes.

If a partner or SaaS provider returns only an acknowledgment that the request was received, that is not necessarily proof all copies have been processed. Completion status must rely on the contract and actual verification capabilities of each target.

## 9. Credentials, Sessions, and Tokens Require Separate Handling

Profile retention must not replace credential revocation workflows.

When usage rights end, review sessions, refresh tokens, API keys, certificates, MFA factors, and authorization grants that could still be used. Workload credentials may reside in different systems from the human account that owns them.

A self-contained access token may continue to be accepted by resource servers until expiration or until an appropriate state-checking mechanism blocks it. Deleting an account at the IdP does not prove all issued tokens instantly lose validity everywhere they are used.

Password hashes, MFA seeds, or credential material should not be kept in ordinary archival records merely to prove an account once existed. Required evidence can usually be designed separately from authentication secrets; if an exceptional requirement exists, it needs its own scope and controls.

Signing keys shared across many subjects also differ from a single subject's credentials. Do not delete a shared signing key as a "user deletion" step because it can break all related tokens and services. Likewise, deleting via encryption key destruction is meaningful only when key design, data scope, and key copies truly support that goal.

Logical deletion in a database does not automatically guarantee every byte was overwritten across all storage devices. Understand storage, replication, backups, and data destruction capabilities in use, avoiding claims stronger than the evidence.

## 10. Audits and Logs: Preserving Traceability with Minimal Data

An organization may need to know who granted admin permissions, to whom, when, and under which approval. That does not mean logs must contain full profiles, tokens, or credentials of the parties.

Separate:

- Event evidence with reference identifiers and action types.
- Information needed to resolve references during authorized investigations.
- Ordinary operational account profiles.

Each part can have different durations, access controls, and protection mechanisms. When mappings must be kept to explain history, govern those mappings; pseudonymization does not automatically turn data anonymous.

Do not selectively alter or delete evidence to conceal an activity. Handling audit retention must follow defined policy, with change controls and appropriate execution evidence.

Records of deletion tasks themselves also need minimization. Store policy version, job ID, data category, target systems, timestamp, and outcome. If they contain subject IDs or linkable data, they remain within retention governance scope.

## 11. Backups, Snapshots, and Data Reappearance Risk

### 11.1. Backups Have Their Own Lifecycle

An immutable backup may not allow editing individual records. In that case, clearly understand expiration cycles, restore permissions, downstream copies, and how to restrict data usage within backups.

If data was deleted from active systems yet remains in unexpired backups, reporting must reflect that reality accurately. Do not claim all copies disappeared based solely on primary store results.

Design must identify which backups still contain data, at which milestone they age out, and whether approved exceptions apply. Unmanaged personal exports or snapshots can defeat every timeframe set for official backups.

### 11.2. Restoration Must Reapply Prior Decisions

An older backup may contain accounts disabled or profiles deleted after the backup timestamp. Restoring verbatim and opening the system to traffic can bring back both old permissions and previously processed data.

Recovery procedures need a way to reconcile decisions made after the backup milestone, such as:

```text
Restore into controlled environment
    -> reconcile identity state and newer deletion/revocation decisions
    -> reapply needed processing and check target systems
    -> verify no permissions or data are reactivated outside policy
    -> open service per recovery procedure
```

The reconciliation source must survive the corresponding recovery scenario and be appropriately protected. A deletion journal stored only inside the old backup itself will lack newer decisions that must be reapplied.

A journal or tombstone used for recovery needs a duration covering recoverable copies and related workflows, while still limiting content and purpose. Do not assume the entire old profile must be kept just to perform reconciliation.

## 12. Retention Exceptions and Hold Management

Some data may need to be held under an exception authorized by an appropriate authority, such as preserving evidence for a specific investigation. Exceptions must be governed as scoped decisions, not an indefinite hold flag on all subject data.

A hold should have an accountable owner, rationale, data categories, time or event scope, review conditions, and release criteria. Permissions to place or lift holds must be controlled and audited.

Holding evidence of a privileged action does not inherently require holding all addresses, phone numbers, and account credentials. Data outside the exception scope must still follow its respective policy.

When a hold ends, recalculate remaining tasks under established durations. Do not automatically restart a full new retention period just because a hold was lifted, unless policy provides explicit grounds for doing so.

An account whose data is held for investigation must still remain disabled with appropriate permission revocations. Never use a hold as a reason to restore sign-in capability.

## 13. Example Policy Model and Execution Flow

The following example uses an invented schema and hypothetical durations to explain design. Numbers are not universal durations or mandatory requirements for production systems.

```yaml
policyId: identity-retention-example
version: example-v1
rules:
  inactiveProfile:
    clock: verified_relationship_end
    retainFor: P30D
    action: remove_nonrequired_profile_attributes
  authenticationEvents:
    clock: event_occurred_at
    retainFor: P90D
    action: delete_from_event_store_and_managed_copies
  privilegedAudit:
    clock: event_occurred_at
    retainFor: P180D
    action: apply_approved_audit_disposition
  managedBackups:
    clock: backup_created_at
    retainFor: P35D
    action: expire_backup
accessLifecycle:
  onRelationshipEnd: execute_offboarding_controls
exceptions:
  requireAuthorizedHold: true
  holdScopeMustBeExplicit: true
restoration:
  reconcileLaterDeletionAndRevocationDecisions: true
```

Action names in this example are design requirements to implement and verify, not proof that a system executes them automatically. `remove_nonrequired_profile_attributes` also does not mean deleting all identities everywhere.

An illustrative progression:

1. Upon receiving a verified relationship-end event, the system runs offboarding and records per-target status.
2. The data manager classifies profiles, logs, mappings, and related copies under distinct rules.
3. When profiles reach expiration, unneeded attributes are processed in the primary store and in-scope active copies; failing targets are tracked separately.
4. Audits still within retention are protected under a separate contract with minimal necessary data.
5. Old backups expire based on each copy's creation timestamp; prior to expiration, any restoration must reconcile newer deletion and revocation decisions.
6. When no tasks or copies remain to track for that purpose, orchestration data is likewise processed per its duration.

If a valid hold arises, only data within the hold scope is adjusted per that decision. Permission revocations and out-of-scope data processing proceed.

## 14. Monitoring and Verifying Retention Policies

A scheduler succeeding is not enough to prove retention was enforced. Monitor actual outcomes and incomplete cases.

Useful signals include tasks due, overdue tasks, failing targets, holds needing review, unprocessed copies, and most recent restore verification. Aggregate metrics should avoid using email or subject ID as high-cardinality labels; investigation details belong in access-controlled stores.

Distinguish data held under valid exceptions from overdue data caused by operational failures. Both must be visible, yet they do not carry the same meaning.

| Verification Scenario | Outcome to Confirm |
|---|---|
| Usage relationship ends | Permissions processed via offboarding without waiting for profile retention expiry |
| Attribute loses need while account active | Can be processed separately without waiting for account deletion |
| Daily sync updates `updatedAt` | Does not accidentally reset defined retention clock |
| Departed account receives failed login request | Request does not auto-extend profile retention beyond policy |
| A provisioning target or analytics store is failing | Incomplete task, retry, and owner handling exist |
| Re-running a completed task | Does not mistakenly delete new data or another identity |
| Old email reassigned to another person | Does not link accounts or history of the two subjects |
| Old token still accepted by resource server | Revocation scope and limits are identified, not inferred from profile deletion |
| Audit remains within retention after profile reduction | Still traceable within permitted scope without keeping redundant credentials |
| Hold applies only to one event group | Does not retain all subject data by default |
| Hold ends | Retention task re-evaluated against proper milestone and policy |
| Restoring from backup predating deletion | Newer deletion and revocation decisions applied before opening service |
| Backup or export expires | Processing evidence aligns with storage capabilities and contracts |
| Deletion task report generated | Does not duplicate removed profiles or secrets |

Identity retention is effective when access permissions, data retention purposes, and execution state are managed separately yet coordinated together. Keep the exact data still needed, process what has reached the end of its purpose, and verify every copy or restore path that could make old identities reappear.
