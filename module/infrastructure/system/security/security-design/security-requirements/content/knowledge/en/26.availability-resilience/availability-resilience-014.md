# Backup and restore — Specifying secure backup and recovery requirements

## 1. The goal is restoring the business

Backup is the process of creating and managing copies for recovery. Restore is the process of bringing data or configuration from a copy back into a usable environment. Recovery has a broader scope: returning a service to an acceptable operational state, including data, infrastructure, identities, keys, configurations, and security controls.

A backup job reporting success does not prove the system can recover. Copies may lack transaction logs, fail decryption, contain inconsistent data, or depend on the exact account locked during an incident.

Within `SECURITY_SECURITY_DESIGN_SECURITY_REQUIREMENTS`, goals like "do not lose critical data and recover quickly" must become requirements:

- Which data, configurations, and dependencies must be protected?
- What maximum data loss and outage duration are acceptable?
- Which incidents or destructive actions must copies withstand?
- Who may read, create, restore, or delete copies?
- How are decryption keys and access permissions restored?
- What conditions prove the service recovered safely?

For example, an admin portal stores profiles in a database and attachments in object storage. Restoring the DB without attachments leaves unusable profiles. Restoring both while resurrecting revoked admin permissions can reopen unauthorized access. Both fail security goals even if restore tools report completion.

After this lesson, learners should be able to write backup/restore requirements with clear scopes, thresholds, responsibilities, evidence, and links to risks, architecture, and testing.

Numeric values in this lesson are illustrative assumptions, not mandatory levels for every system or standard.

## 2. Distinguishing backup from neighboring mechanisms

| Mechanism | Primary objective | Limitations to know |
|---|---|---|
| Replication | Maintain updated copies for higher availability or load distribution | Accidental deletes, corrupt data, or destructive actions can replicate too |
| High availability | Continue serving when a component fails | Does not automatically preserve clean historical data to roll back to |
| Snapshot | Capture state at a point in time per platform capabilities | May share failure domain, account, or lack application consistency |
| Backup | Store copies under protection and recovery policies | Must prove sufficient data, keys, and dependency chains |
| Archive | Retain data long-term for lookup or compliance retention | Does not automatically meet service recovery-time targets |
| Disaster recovery | Coordinate service recovery after major incidents | Requires people, infrastructure, procedures, and testing |

Snapshots can be part of a backup solution if managed and protected properly. Avoid declaring "snapshots are never backups" or "snapshots alone suffice." What matters is which loss scenarios they cover, where they live, who can delete them, and whether restoration is verified.

Replication trims outages in some situations yet never replaces historical copies protected from logic bugs or sabotage.

## 3. Moving from threat model to requirements

Assets to protect include business data, serving configurations, identities and permissions, secrets, decryption keys, audit evidence, and recovery capability.

| Scenario | Consequence | Requirement direction |
|---|---|---|
| Accidental deletion of a table or profile set | Loss of valid data | Restore points predating the faulty action and reconciled recovery workflows |
| Loss of deployment region | Primary and in-region copies become unreachable | Copies and recovery dependencies outside that failure domain |
| Ransomware encrypts data | Operational copies become unusable | Copies protected against modification/deletion and verified clean points |
| Operations account compromised | Attacker deletes backups or shrinks retention | Separation of duties, control-plane protection, and audited policy edits |
| Data corruption discovered late | Recent copies already contain corruption | Retention and history spanning the approved detection window |
| Loss of keys or key service | Ciphertext exists yet cannot restore | Key-version management, access rights, and decryption testing at recovery target |
| Backup leak | Full data exposure, including records deleted from primary | Encryption, least privilege, restricted restore environments, and data lifecycles |
| Restoring old permissions or secrets | Revoked accounts or exposed credentials reactivate | Reconcile current permissions and rotate secrets before opening service |
| Recovery overwrites evidence | Incident trails lost | Store audits and evidence outside overwritten targets |
| System rebuilt yet lacks capacity | Service still fails business demands | End-to-end acceptance using representative data and load |

The objective "keep copies somewhere else" remains insufficient. "Somewhere else" might share the same admin account, keys, network, or deletion paths. Architecture must establish real failure and privilege domains rather than counting storage locations.

## 4. Defining protection scope and consistency

### 4.1. Building a recovery inventory

A minimal inventory can include:

| Component | Content to restore | Dependencies or special requirements |
|---|---|---|
| Business database | Data, schemas, transaction logs needed for recovery | Engine version, replay ordering, and consistency point |
| Attachments | Content and related metadata/versions | DB references must never point to missing or wrong-version files |
| App configuration | Runtime config, feature flags, security parameters | Never restore unauthorizedly modified configurations |
| Infrastructure definitions | Networks, policies, deployments, and dependencies | Reachable when primary environment is down |
| Identities and permissions | Information needed to rebuild access controls | Never resurrect revoked permissions or accounts |
| Secrets and keys | References, versions, and valid access mechanics | Prevent one incident from destroying both data and decryption ability |
| Audits and evidence | Trails for traceability and reconciliation | Separate retention policy; avoid overwriting during restore |
| Queues and task states | Pending work, results, and processing status | Avoid duplicating or dropping side-effecting tasks |

Not everything must be copied identically. Some components rebuild from trusted config sources. Requirements must state rebuild sources, versions, availability, and execution durations rather than assuming "no backup needed."

### 4.2. Application-level consistency

A storage-readable copy is not automatically a usable application state. Distinguish platform crash-consistency from business-consistent states.

For example, the DB saved a file record before the file bytes entered the backup copy. Per-component checksums might all pass while the profile remains incomplete.

Requirements must define invariants, such as:

- Every profile referencing a file resolves to the exact content version.
- No confirmed transaction lacks mandatory data within the recovery point scope.
- Balances or business totals match corresponding detail records.
- Task states allow resuming or reconciling without duplicate side effects.

Solutions may use coordinated consistency cuts, versioning, manifests, or reconciliation procedures depending on the system. Exact technical choices cannot emerge solely from "daily DB backups."

### 4.3. Relationships with external systems

Restoring internal data does not undo sent emails, transactions transmitted externally, or webhooks processed by receivers.

Procedures must define sources of truth and reconciliation for external side effects. Replaying logs or queues must follow idempotency requirements, transaction IDs, and undetermined-state policies.

## 5. Specifying measurable RPO and RTO

### 5.1. RPO: acceptable data loss window

Recovery Point Objective (RPO) is the target for acceptable data-loss window under a defined scenario.

In the deployment-region-loss example:

```text
t_fault   = time business service was disrupted
t_point   = latest consistent data point validly recoverable
data_loss_window = t_fault - t_point
```

If the region fails at 10:00 and recovery only reaches 09:50, the data-loss window is 10 minutes. To prove which data was lost or kept, reconcile confirmed transactions against restored data rather than glancing at backup filenames.

A 15-minute RPO does not mean "running a job every 15 minutes passes." Jobs can run slow, fail, fail to leave the failure domain, or lack logs for a complete restore point.

### 5.2. RTO: time to acceptable serving state

Recovery Time Objective (RTO) is the time target to return business capabilities to a defined serving level after a defined start point.

In the region-loss example, the start point is measurable business unavailability, not when operators start running restore commands:

```text
t_start   = time business capability became unavailable
t_accept  = time all serving acceptance conditions passed
recovery_time = t_accept - t_start
```

Example timeline:

| Milestone | Timestamp | Meaning |
|---|---|---|
| Region lost, business stops serving | 10:00 | Starts RTO clock in this scenario |
| Detected and workflow triggered | 10:05 | Five-minute detection still counts inside RTO |
| Target infrastructure ready | 10:35 | Does not yet mean data or service is ready |
| Data restore finishes | 11:05 | Checks and control restoration remain |
| Service-opening criteria met | 11:30 | Actual RTO is 90 minutes |

If the recovered data point is 09:50, the data-loss window is 10 minutes. The two outcomes—10 minutes and 90 minutes—measure two distinct objectives.

### 5.3. Targets must tie to scenarios and scopes

Suppose the admin portal sets targets for region loss while off-region copy and key access remain valid:

- RPO at most 15 minutes for defined DB and file datasets.
- RTO at most 120 minutes.
- Restore minimum login, lookup, and profile-update capabilities.
- Open access only after authorization, tenant isolation, auditing, and data invariants pass checks.

This does not automatically commit to ransomware lingering for weeks. Rolling back to an older clean point can involve very different loss windows and investigation times.

Intrusion, late-discovered logic bugs, and region loss need separate targets or explicitly scoped commitments. Never mark a 15-minute RPO passed just because the newest copy restored while still containing corrupted data.

### 5.4. Assumptions require verification

RTO depends on volume, bandwidth, resource-provisioning time, log replay, decryption, verification, and approvals. Using restore timings from a small dataset to promise full production compliance lacks evidence.

Where exclusions exist—such as losing primary region and off-region key service simultaneously—document and risk-approve them upfront. Never discover exclusions after a drill fails.

## 6. Designing a recoverable backup chain

### 6.1. Full, incremental, and point-in-time recovery

| Organization method | Characteristics | Verification requirements |
|---|---|---|
| Full copy | Holds baseline dataset for chosen scope | Complete content, metadata, and readability |
| Incremental copy | Depends on prior copies or states | Unbroken dependency chain in exact order |
| Differential copy, if supported | Depends on baseline per product mechanics | Define exact required chain per product |
| Transaction logs/PITR, if supported | Supports replaying to suitable data points | Compatible baseline, continuous logs, valid stop point |

Avoid forcing one generic restore recipe onto every product. Requirements describe outcomes, dependency chains, and evidence; concrete implementations must follow the mechanics of systems in use.

In the example, daily full baselines plus 5-minute log/change transfers can be used. That config is merely one implementation option; passing still demands achieving a consistent point outside the failure domain no older than approved RPO.

### 6.2. Manifests and catalogs

Provide enough metadata to pick the right restoration set:

- Data scope, timestamps, and format version.
- Baseline, dependent segments, and application order.
- Locations, sizes, checksums, or integrity verification data.
- Required key-version references.
- Verification results and history of prior restores.
- Retention metadata and accessibility status.

The catalog is itself a recovery asset. If stored solely inside the lost DB, operators may fail to locate the right copy chain on time.

Checksums detect certain content alterations; they do not prove copies lack malware or already-corrupt business data. If an attacker can modify both content and manifests, unprotected checksums fail as tamper-resistance evidence.

### 6.3. Retention must follow detection risk

Retention periods should reflect bug-detection windows, historical rollback needs, storage capacity, data protection, and defined obligations.

For example, 35-day retention fails to roll back before sabotage discovered after 45 days. Covering that scenario demands longer history design or explicitly approved risk acceptance.

Do not assume longer retention is always better. Retaining copies prolongs sensitive data exposure, expands access-control surfaces, and complicates deletion requests. Policies must state durations, expiration mechanics, and data handling upon restore.

## 7. Protecting backups as a separate system

### 7.1. Separating permissions and administrative domains

Application accounts should not hold permissions to purge entire backup histories. Creation, reading, restoration, retention edits, and deletion should separate along responsibilities.

Inspect the control plane too. A store blocking direct overwrites can still be wiped if an account can change policies, delete keys, or close the account holding copies.

Broad destructive actions may require dual approval, time delays, or immutability controls where supported. Test concrete controls using exact roles from the threat model.

### 7.2. Immutable or air-gapped copies

Time-locked immutable copies curb modification/deletion risks. Network-isolated or separate-admin-domain copies reduce attacker reach from primary systems.

Yet answer:

- Who can alter protection durations or related policies?
- Can higher admin privileges delete copies or revoke access?
- Would key loss render copies unusable?
- Do copies remain reachable if the primary identity system goes down?
- Do retrieving and decrypting copies fit inside RTO budgets?

Never use an "immutable" marketing label instead of testing real permissions and failure domains. Immutability also does not prove copy contents were clean when created.

### 7.3. Encryption and key recovery

Backups can hold high-value data, password hashes, configs, and secrets. Protect in transit and at rest per approved cryptographic policies.

Key requirements must include:

- Key versions corresponding to each backup set.
- Key retention covering all unexpired backups needing them.
- Key access rights inside recovery environments.
- Behavior when key services or key regions go offline.
- Proof that restores decrypt properly after key rotations.

Never store plaintext copies of keys or recovery credentials alongside data copies for "easy restores." Nor build circular dependencies where reading runbooks, catalogs, or recovery credentials requires first restoring the very service they recover.

### 7.4. Emergency access permissions

Where break-glass recovery accounts are needed, document custodians, authentication methods, temporary privilege grants, audits, and post-use revocation.

These accounts must work when primary systems fail while staying strictly controlled. Never let an untraceable shared account become the default recovery path.

## 8. Restore must return the system to a secure state

### 8.1. Restoring into an isolated environment first

Restore environments should restrict network egress and access permissions so recovering apps do not immediately fire emails, webhooks, or external jobs.

If suspecting compromise, rebuild platforms from trusted sources and inspect data/configs per incident-response procedures. Blindly restoring an entire compromised host image can restore attacker persistence too.

Select copies using evidence of compromise timing and impact scope, not merely latest timestamps. "Clean point" needs criteria and accountable owners, documenting remaining uncertainties.

### 8.2. Never resurrect revoked permissions

Old backups can contain accounts active at backup time yet disabled afterward. Restoring old states un-reconciled causes an access-control rollback.

Before opening service, reconcile against trustworthy current permission sources or approved reconciliation mechanisms. Those sources also need survival plans; never say "check primary system" when the primary system is lost.

Where current permissions for sensitive actions remain unverified, apply policy-defined restrictions. Never assume all permissions inside backups stay valid.

### 8.3. Secrets, deleted data, and auditing

Suspected compromised credentials require rotation or replacement prior to use. Restored secret references must point to permitted versions rather than reverting to old revoked values.

Backups can also contain records deleted after backup time. Procedures need ways to re-apply deletion decisions or limit processing under current data policies. Never re-publish data automatically simply because it appeared in a restored copy.

Audits generated during recovery must persist where restore actions cannot overwrite them. Preserve original incident evidence before replacing resources when circumstances permit.

### 8.4. Defining restore completion

Acceptance criteria may include:

- Exact approved dataset and recovery point.
- Readable, decryptable backup chain with zero missing dependencies.
- Passing DB/file invariants and business checks.
- Authentication, authorization, tenant isolation, and auditing working properly.
- Zero revoked credentials or permissions restored outside policy.
- Critical business functions passing end-to-end and minimum-load tests.
- Authorized cutover approval plus rollback/stop plan if faults emerge.

"Database started" is merely one technical milestone along this path.

## 9. Illustrative acceptance-ready requirement set

The requirements below assume the region-loss scenario and targets from Section 5.3. Ransomware or late-detected corruption scenarios require separate targets before claiming coverage.

| ID | Requirement | Owner | Evidence and pass criteria |
|---|---|---|---|
| BKR-01 | Recovery inventory covers DB, files, configs, keys/references, identities, audits, and dependencies for three critical functions. | Service owner | Architecture vs. inventory cross-check; no dependency without a defined recovery source. |
| BKR-02 | At every check interval, evaluate age of newest consistent off-region recoverable data point; in compliant state, age ≤ 15 minutes. | Data platform | Transaction trails and backup chains proving recovery point; not merely job timestamps. |
| BKR-03 | Under scoped region loss, service meets acceptance criteria within 120 minutes from measurable unavailability. | Service owner | End-to-end drill timeline, recovery point, and Section 8.4 checks. |
| BKR-04 | Copies exist outside primary region failure domain alongside accessible catalog and usable decryption mechanics when primary region is lost. | Platform | Drills relying zero on resources stranded inside simulated-lost region. |
| BKR-05 | Application and normal operations accounts cannot delete protected history or shrink protection durations outside approved workflows. | Security/Platform | Role-by-role attempts; rejections enforced and audited in suitable independent store. |
| BKR-06 | Backups with sensitive data are encrypted per policy; key versions stay usable throughout related backup retention. | Key management | Restores post-key-rotation; target-environment decryption and permission checks. |
| BKR-07 | Retention policies state historical milestones, covered corruption-detection windows, and plans beyond those windows. | Data owner | Sample selection and restores across representative ages, including near-expiry copies. |
| BKR-08 | Restore flows verify integrity, chain continuity, and DB/file consistency prior to opening service. | Data/Application | Partial-chain, corrupt-data, and broken-file-ref tests; never mark complete on failed checks. |
| BKR-09 | Before shifting traffic, reconcile permissions, revoked accounts, secrets, and deletion decisions against defined trusted sources. | Security/Application | Tests confirming old permissions, credentials, and deleted records stay inactive per policy. |
| BKR-10 | Selecting copies, granting restore rights, editing policies, decrypting, and shifting traffic are audited with actor and outcome, protected from restore overwrites. | Operations | Retrieve complete approval and action trail in drills. |
| BKR-11 | Run monthly end-to-end restore drills on representative data; after major format, key, architecture, or volume changes, re-evaluate and re-test affected parts. | Service owner | RPO/RTO reports, security checks, open defects, and sign-off; not replaced by job-success checks. |
| BKR-12 | Failed jobs, missing log segments, unreachable keys, or undetermined recovery points trigger fail/unknown states plus alerts; never keep green labels from old runs. | Operations | Fault injection per failure; verify state, detection time, and alerts within monitoring budgets. |

For BKR-12, projects must define check frequency and alert deadlines. Example: check recovery-point age every minute, alert end-to-end within two minutes of detecting > 15 minutes; check-pipeline outages must be caught outside the failure domain. Observation delays must never hide behind claims of "always meeting RPO."

BKR-02 is a target to track and prove within design scope; threshold-breach alerts show the target is currently missed. Working alerts do not turn a lost protection state into passing.

### Detailed specification template

```text
ID: BKR-03
Objective: restore business after deployment-region loss
Risk: R-REC-02 — primary copy and serving capacity unreachable
Scope: login, lookup, profile updates; related DB and files
Assumptions: off-region backup sources, catalog, and key mechanics remain valid
Clock start: measurable business unavailability timestamp in drill
Clock stop: all service-acceptance conditions met
Target: at most 120 minutes
Data point: consistent, no older than scenario's 15-minute RPO
Owner: service owner
Collaborators: data, platform, security, and operations
Tests: T-BKR-02, T-BKR-03, T-BKR-06
Evidence: timeline, manifests, reconciliation, and end-to-end test results
```

In real projects, replace generic role names with concrete teams and accountable individuals. Out-of-scope scenarios need explicit risk acceptance or supplemental requirements.

## 10. Recovery runbooks must be actionable

A runbook can follow these steps:

1. **Activate:** confirm scenario, scope, and incident commander; record clock start per target definition.
2. **Contain incident:** isolate affected parts, halt ongoing data-destructive actions, preserve necessary evidence.
3. **Select point:** determine backup set and consistency point; if intrusion suspected, evaluate clean-point criteria.
4. **Prepare target:** stand up networking, compute, runtime, permissions, and audit sink from trusted sources.
5. **Verify dependencies:** inspect catalog, copy chain, keys, versions, and read permissions.
6. **Restore:** execute in verified order; log start/end timestamps per segment.
7. **Reconcile:** verify DB/files, transactions, queues, and cross-system side effects.
8. **Restore security:** reconcile current permissions, rotate required secrets, verify auditing and tenant isolation.
9. **Accept and shift traffic:** run business tests, minimum load tests, and approve service opening.
10. **Post-recovery monitoring:** watch errors, re-enable backups for the new environment, reconcile lost data, track remediations.

Each step must name executors, inputs, required permissions, exit criteria, and failure handling. Never write plaintext credentials into runbooks.

If awaiting approvals or privilege grants, that duration stays inside RTO when start/end definitions cover it. Never pause the drill clock waiting for steps a real incident still requires.

Runbooks also need stop/abort triggers: wrong data point, decryption failure, unverified current permissions, or failed integrity checks. Controlled stops reporting failure beat opening services in unaccepted states.

## 11. Acceptance test matrix

Run drills in controlled environments, limiting external side effects and using synthetic or properly protected data. You need not delete real primaries to test region loss; isolate access within tests per approved designs.

| Test ID | Test condition | Expected outcome | Traceability |
|---|---|---|---|
| T-BKR-01 | Create transactions and files with verifiable markers, pick recovery point, restore full related set. | Confirmed data reconciles; zero broken file refs; data-loss window calculated. | BKR-01, 02, 08 |
| T-BKR-02 | Simulate primary region unusable, including dependencies living solely there. | Catalog, copies, and keys read via off-region plan; never silently fall back to primary region. | BKR-03, 04 |
| T-BKR-03 | Run end-to-end recovery at representative volume and load. | Meets RPO ≤ 15 min, RTO ≤ 120 min, and security conditions; step timings reported individually. | BKR-02, 03, 11 |
| T-BKR-04 | Attempt copy deletion, retention reduction, or policy edits across threat-model roles. | Unauthorized roles blocked; valid changes follow workflow and audit trails. | BKR-05, 10 |
| T-BKR-05 | Rotate keys then restore old copy; test losing permission to a needed key version. | Valid old copies decrypt; lost permissions detected rather than marked successful. | BKR-06, 12 |
| T-BKR-06 | Restore copy holding later-revoked accounts, old secrets, and deleted-record decisions. | Current reconciliation blocks unauthorized reactivation; service stays closed until compliant. | BKR-03, 09 |
| T-BKR-07 | Drop one incremental/log segment or corrupt one test copy. | Checks detect fault; recovery point recalculates or marks unknown; never passes on job schedule. | BKR-02, 08, 12 |
| T-BKR-08 | Simulate logic corruption present in recent copies; pick historical copy from evidence. | Retention coverage determined; never call newest copy clean solely from passing checksums. | BKR-07, 08 |
| T-BKR-09 | Inside restore env, trigger email/webhook tasks or old queues. | External egress contained; suitable reconciliation and idempotency prevent unplanned side effects. | BKR-01, 08, 09 |
| T-BKR-10 | Halt backups, halt recovery-point age checks, or break catalog access in separate runs. | Fail/unknown state and timely alerts triggered; audits not overwritten by restores. | BKR-10, 12 |
| T-BKR-11 | Restore copy near end of retention and test expiring test copies. | In-retention history usable; expires per policy while keeping needed keys and trails. | BKR-06, 07 |
| T-BKR-12 | Post-restore, write new data and test backup cycle of the newly recovered environment. | New environment avoids becoming a blind spot; subsequent backups and monitoring run properly. | BKR-01, 11, 12 |

When tests fail, report violated targets, root causes, owners, and remediation deadlines. Documenting a failure report does not substitute for meeting requirements.

Measurements require consistent time sources and supporting evidence. When exact real-world outage onset is uncertain, report uncertainty margins instead of picking favorable timestamps to meet RTO.

## 12. Tracing from risk to operations

Minimal traceability chain:

```text
Security objectives and acceptable disruption levels
    → Loss or sabotage scenarios
    → Requirement BKR-xx
    → Design for copy storage, keys, permissions, and recovery env
    → Runbooks and test T-BKR-xx
    → Evidence of RPO/RTO, consistency, and security controls
    → Monitoring, re-drilling, and exception management
```

| Objective | Risk | Requirements | Design/verification |
|---|---|---|---|
| Bound data loss after region loss | Incomplete copy transfer or missing logs | BKR-02, 04, 08 | Off-region consistent recovery point; T-BKR-01, 02, 07 |
| Prevent copy destruction | Operations account compromised | BKR-05, 10 | Separation of duties, retention protection, audits; T-BKR-04 |
| Preserve decryption ability | Keys lost or revoked too soon | BKR-06 | Version management and old-copy tests; T-BKR-05, 11 |
| Prevent unauthorized access resurrection | Restoring old permissions, secrets, and data | BKR-09 | Trusted reconciliation source and acceptance gate; T-BKR-06 |
| Restore business on time | DB up yet service unsafe to open | BKR-03, 11 | End-to-end drill with representative load/volume; T-BKR-03 |

When data grows, DB engines change, file stores swap, keys/IdPs change, or regions shift, re-evaluate recovery paths. Changes deployed in minutes can render historical copies incompatible.

Exceptions require scope, duration, residual risk, compensating controls, and approver. Never exclude critical data from reports simply because it is hard to restore.

## 13. Common specification mistakes

| Phrasing or reasoning | Problem | How to improve |
|---|---|---|
| "Daily backups." | Lacks data-loss bounds, scope, and restores | Specify RPO/RTO per scenario and dataset |
| "Replication replaces backups." | Logic errors propagate to every replica | Maintain recovery history protected from shared privilege domains |
| "Green job means safe." | May lack chains, keys, or related data | Prove recovery points and run end-to-end restores |
| "Encrypted means zero risk." | Lost keys or permissions still break restores | Manage key lifecycles and drill decryption |
| "Immutable stops all ransomware." | Copies may hold pre-infected data or expose control-plane deletion paths | Inspect permissions, admin domains, and clean-point criteria |
| "DB restored means RTO done." | Business flows and security controls may not be up | Stop clock at service-acceptance criteria |
| "Newest copy is always best." | Newest copy may hold corruption or compromise | Pick points by scenario, evidence, and consistency |
| "Restore old permissions for speed." | Can reopen revoked accounts | Reconcile current state prior to shifting traffic |
| "Keep copies forever." | Expands sensitive data, costs, and deletion complexity | Evidence-based retention, expiration, and restore handling |
| "Testing a tiny dataset suffices." | Fails to prove timings at committed scale | Use representative load/volumes and state inference limits |

## 14. Practice exercise

A profile management platform uses a DB, object storage, notification queue, and identity service. DB backs up nightly; files replicate to another region. Operations has never performed a full restore. Business targets are at most 30 minutes data loss and restoring lookup within 3 hours on primary region loss.

Perform the following:

1. Identify gaps between current mechanisms and RPO/RTO targets.
2. Build a data and dependency inventory including keys, permissions, catalogs, and trusted config sources.
3. Write six requirements with ID, scope, threshold, owner, and acceptance evidence.
4. Propose how to verify DB/file consistency and reconcile queues during recovery.
5. Design tests for region loss, missing logs, lost keys, revoked permissions, and late-discovered corruption.
6. Explain why a region-loss target does not automatically cover multi-week ransomware.
7. Write service-opening criteria and mandatory traffic-cutover abort triggers.

Good solutions prove recoverability via data and tests while preserving authentication, authorization, data protection, and auditing objectives.

## 15. Requirement acceptance checklist

- Are data, configuration, key, and dependency scopes complete?
- Do RPO/RTO state clear scenarios, start/stop markers, and assumptions?
- Are valid recovery points measured instead of merely job schedules?
- Are cross-system consistency and side effects reconciled?
- Do copies survive failure domains and privilege groups in the threat model?
- Do catalogs, runbooks, and break-glass permissions work when primary systems fail?
- Are keys for old copies retained and decryption-tested across full retention?
- Are revoked permissions, old credentials, and deleted records handled pre-opening?
- Are audits and evidence protected from restore overwrites?
- Are end-to-end drills run at representative scale/load with security acceptance gates?
- Does monitoring alert on stale recovery points, broken chains, or unknown states?
- Post-restore, do backups and monitoring continue operating for the new environment?

Backup and restore meet security requirements only when the organization proves which data recovers, how much is lost, how long it takes, and that the service returns with security controls still in force.
