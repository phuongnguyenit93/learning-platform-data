# Testing Vault Restore

## 1. Objectives of Vault Restore Testing

In Privileged Access Management (PAM), the vault stores or protects credentials for administrative accounts, service accounts, and sensitive systems. When the vault loses data or becomes unavailable, the impact goes beyond an interrupted management UI: operators may be unable to retrieve credentials, applications fail to obtain secrets, rotation workflows halt, and incident response lacks evidence.

**Vault restore testing** is a controlled exercise proving that from a given backup set and defined dependencies, operations can restore the vault service to a usable state within acceptable time and data-loss bounds while maintaining security constraints.

A successful restore must answer all three questions:

1. Can the necessary data be rebuilt and decrypted?
2. Can authorized principals perform their exact duties under least privilege?
3. Do forbidden principals, revoked credentials, and unapproved access paths remain blocked?

A running process, an open TCP port, or a healthy API check only proves part of the process. They do not prove the vault can safely serve administrative accounts, applications, and auditors.

After this lesson, learners will be able to define drill scope; prepare an isolated environment; check data, encryption keys, and dependencies; design positive and negative test cases; measure RTO/RPO; handle desynchronized credentials; and build an evidence record sufficient for peer review.

## 2. Distinguishing Restore from Similar Activities

| Activity | What Is Proven | What Remains Unproven |
|---|---|---|
| Successful backup creation | Tool produced an artifact per config | Whether artifact has complete data, decrypts, or restores |
| Replicating data to standby node | A data replication path works | Whether it can roll back to a clean state before logical errors or accidental deletion |
| Verifying backup checksum | Current artifact matches reference checksum | Whether data is business-consistent or checksum source is trustworthy |
| Restoring data and starting vault | Recovery reached a running service state | Whether policies, revocations, credentials, and audits are correct |
| Full recovery drill | People, tools, data, and dependencies tested within declared scope | Whether out-of-scope environments, loads, or scenarios behave identically |

Replication does not replace independent backups. Accidental deletions, bad policy changes, or corrupted data can replicate very quickly. Conversely, an old backup may restore data yet fail the enterprise's data-loss limit.

Scope must also distinguish clearly: restoring the entire vault, restoring one logical store, restoring metadata, or restoring a single secret version are different capabilities. Never extrapolate restoring one test secret into proof of full system recovery.

## 3. Identifying Recovery Objects and Dependency Chains

A vault usually comprises multiple components forming a recovery set. Depending on the product, some reside in snapshots, some are managed separately, and some are operated by a service provider.

| Component | What to Verify | Common Defects Exposed During Restore |
|---|---|---|
| Secret data and versions | Complete objects, exact recovery point, readable required versions | Secret name exists without payload or with wrong version |
| Metadata and store hierarchy | Exact paths, owners, classifications, labels, links | Secret restored, yet applications look up wrong path |
| Encryption keys and unseal mechanism | Restored access to right keys via supported mechanism | Valid backup, yet vault cannot decrypt |
| Authorization policies | Correct roles, resource scopes, access conditions, denials | Restore introduces overly broad rights or resurrects old rights |
| Authentication config | Suitable IdP, MFA, certificates, group mappings, machine accounts | Users log in yet receive wrong roles |
| Rotation config | Right plugins, schedules, update permissions, target systems | Restored job runs immediately and changes credentials unexpectedly |
| Integration config | APIs, session proxies, agents, connectors, test apps work | Vault is healthy, yet consumers cannot connect |
| Audit and session evidence | New events recorded and historical data retrievable per scope | Cannot prove who retrieved a secret post-restore |
| Supporting infrastructure | Compatible DNS, time, TLS, storage, network, software versions | Certificate errors, expired leases, or incompatible storage |

Recovery keys must be understood in the context of the specific architecture. Some systems use unseal key shares, some use HSMs or KMS, and some have recovery keys with permissions distinct from unseal keys. Do not assume these mechanisms are interchangeable.

Recreating a new key with the same name does not equate to restoring the old key. Decryption capability depends on key material, key version, identifiers, and system binding mechanisms. Permission to read backups also does not automatically grant permission to use keys.

A critical architectural flaw is storing the sole credential needed to access backup storage or decryption keys inside the exact vault needing recovery. Drills must uncover such dependency loops and prove a controlled, audited, independent bootstrap path exists.

For provider-managed vaults, the user team may be unable to restore underlying storage or platform keys. Testing then focuses on provided capabilities: restoring logical resources, triggering support workflows, receiving data back, verifying permissions, and testing applications. Never apply self-managed procedures to a service tier disallowing such intervention.

## 4. Establishing the Drill Contract Before Acting

A drill contract turns "test restore" into observable, evaluable conditions. The document must be agreed upon before starting timers or picking backups.

### 4.1. Scope and Scenario

Example: simulate losing a vault cluster in one region, restore into a prepared lab environment using a specific backup and synthetic credentials. Test scope includes reading secrets, role mappings, denied permissions, credential rotation against a synthetic target, and shipping audit logs to a test collector.

Explicitly list exclusions, such as physical HSM recovery, real IdP connectivity, or production traffic cutover. These exclusions bound the conclusions rather than being treated as passed.

### 4.2. Responsibilities and Execution Permissions

Separate at least operational execution, security verification, and outcome approval. Someone permitted to provision the environment need not hold permission to read all secrets. A key share holder should not single-handedly possess all decryption conditions if design requires multi-party coordination.

Recovery permissions can be granted via JIT for a bounded window, tagged with the drill ID, and expired afterward. For OS operations, scope commands and rights under JEA principles where supported. Emergency rights require an approver, expiration, and dedicated logging.

### 4.3. Pass, Stop, and Rollback Criteria

Example pass criteria:

- All mandatory test cases have evidence and accurate outcomes.
- RTO does not exceed 90 minutes and RPO does not exceed 30 minutes per agreed measurement.
- Zero network flows or rotation jobs touch production systems.
- Zero revoked accounts regain privileges.
- Auditing records successful access, denied access, and in-scope recovery actions.
- Credential reconciliation results and remediation plans exist before considering real cutover.

Example immediate stop conditions: detecting the lab calling production, decrypting with unauthorized key material, secrets leaking into logs, or signs of an untrustworthy backup. When stopping, preserve necessary evidence, isolate the environment, and escalate to the owner named in the contract.

Rollback in an isolated drill usually means stopping the restored cluster and letting the production vault continue serving as before. In real recovery, rollback is trickier because new writes or credential changes may have occurred. Never assume simply pointing DNS back to the old address restores consistent state everywhere.

## 5. Selecting the Recovery Point and Verifying Backup Sources

### 5.1. Select Based on Data Objectives

Do not pick a backup merely because it is the newest file. Determine when data corruption was suspected to begin, when the last critical change occurred, and the recovery point acceptable to the business.

If accidental deletion occurred at 10:00, a backup at 10:05 may already contain the deletion. If infrastructure was lost at 10:00 while prior data was clean, the latest consistent backup before the incident is usually the better candidate.

Record at least:

- Backup identifier and creation source.
- Start time, completion time, and tool-confirmed data consistency point.
- Vault software version and involved storage backend.
- Inventory of protected components vs. components excluded from backup.
- Keys, permissions, or external services needed to use the backup.
- Verification method for artifact integrity, provenance, and access control.

When upload to backup storage finishes is not automatically the protected data point. A snapshot may finish at 08:40 while its consistent data point is 08:39.

### 5.2. Integrity, Provenance, and Consistency

Checksum verification detects whether an artifact changed relative to a reference value. The reference value must come from an independently protected source or authenticated manifest. If one person can alter both the backup and the accompanying checksum file, that check does not prove trustworthy provenance.

Use signature or manifest verification mechanisms if supported by the backup workflow. Check storage permissions, operation history, and immutability controls per organizational design.

A valid checksum also does not guarantee a consistent snapshot. For multi-component systems, verify they belong to a supported recovery set. Mixing a database from one timestamp with config files, keys, or object storage from another timestamp can yield an unusable state.

Never manually copy a live storage directory and treat it as a valid backup. Backup methods and restore sequences must follow platform-supported mechanisms.

## 6. Preparing an Isolated Recovery Environment

Restoring a vault copy can create a powerful replica of the live system. Therefore, isolation must exist before starting components capable of executing background jobs.

A suitable drill model:

```text
Read-authorized backup store
          |
          v
Isolated recovery zone -----> Evidence store and test audit collector
          |
          +------------------> Test IdP/groups
          |
          +------------------> Test application
          |
          +------------------> Synthetic target machine for rotation testing

Connections to production systems: blocked per drill policy
```

Measures to verify through actual observation:

1. Network defaults to deny-outbound, opening only necessary destinations.
2. Lab DNS and endpoints are isolated, never overriding production names or load balancers.
3. TLS remains verified against a lab-configured trust chain.
4. Rotation, dynamic credential, sync, and session-control connectors are disabled toward real systems.
5. Logs route to the drill collector to avoid polluting real alerts and operational records.
6. Execution accounts hold least privilege, time bounds, and audit trails.
7. System clocks are synchronized; never turn clocks backward to make old tokens or leases appear valid.

Prefer synthetic data and credentials for functional testing. If the goal is proving production backups actually restore, using a copy of sensitive data inside a protected zone may be required under approved scope. In that case, maintain full access controls, encryption, auditing, and data-handling procedures; labeling something "lab" does not make secrets non-sensitive.

Never disable MFA, TLS verification, or authorization denial mechanisms just to speed up a drill. If a component must use a lab substitute, explicitly document the substitute and conclusion limits.

## 7. Preparing a Meaningful Verification Dataset

A good verification dataset must distinguish recovery points and test both allowed and denied permissions.

### 7.1. Marker Data and Expected States

Before creating a test backup, prepare synthetic objects:

| Object | State at Backup Point | State After Backup Point | What to Observe Post-Restore |
|---|---|---|---|
| Secret A | Version 3 active | Version 4 created | Restores exact version matching chosen data point |
| Secret B | Did not exist yet | Newly created | Does not appear if outside recovery point |
| Secret C | Revoked before backup | Unchanged | Does not return to issued state |
| User D | Had read access to test store | Revoked after backup | Risk of old privilege reappearing; must reconcile before opening access |
| Credential E | Matched synthetic target | Rotated after backup | Detect vault and target machine desynchronization |

Post-backup events do not necessarily appear in an older restore. Their absence may be the exact right outcome of the chosen recovery point. What matters is identifying missing data and knowing which gaps affect operational safety.

### 7.2. Checking Secrets Without Exposing Values

For synthetic secrets, expected values can be checked inside a protected test harness. For real secrets, prefer a controlled authentication attempt against an authorized test target, or a verification mechanism returning only pass/fail.

Never place secrets into command lines, screenshots, tickets, or test logs. Never store plain hashes of real passwords as "safe proof": secrets with small guess spaces can still be cracked offline. If fingerprint comparison is needed, pick suitable mechanisms and key storage, such as HMAC with a separate key and strict access scope.

Result records should save object IDs, versions, actions, and conclusions—not sensitive payloads. Logging path names or account IDs must also follow data classification policies.

## 8. Executing Restore Across Verification Gates

Exact technical commands depend on the platform. The sequence below is a testing framework, not a copy-paste script for every product.

### Gate 1 — Lock In Inputs and Start Measurement

Confirm backup, manifest, permission scope, and executors. Record start timestamp per chosen RTO definition. For drills, note that it marks the simulated incident declaration; if infrastructure was pre-built, state whether that prep sits inside or outside measured time.

Record software version IDs, infrastructure configs, and data source timestamps. Never write vault unseal keys or bootstrap tokens into minutes.

### Gate 2 — Provision Foundation and Verify Isolation

Check storage, capacity, DNS, TLS, time, and prerequisite services. Prove production egress is blocked before starting connectors or schedulers.

If procedures require shutting down components before restore, follow the exact supported order. Never overwrite a live serving cluster merely to save drill time.

### Gate 3 — Load the Recovery Set

Run the restore operation using the platform's mechanism with compatible versions and backends. Collect exit codes and sensitive-data-sanitized logs.

Do not assume a newer version's snapshot loads into an older version. If upgrades or backend migrations are needed, treat that as a separate scenario with its own compatibility matrix and verification criteria.

### Gate 4 — Restore Decryption Capability

Execute unsealing or key-service access procedures with exact authorization and multi-party requirements if applicable. Verify the vault can read a representative synthetic object.

If this fails, never generate a new key and keep marking passed. Determine root cause: missing permissions, missing key, wrong key version, wrong environment identity, or incompatible recovery set.

### Gate 5 — Verify Data and Security State

Reconcile object counts against the manifest, versions, and marker data. Check completeness not just via counts, but also contents or behavior of representative samples and critical objects.

Before opening broader usage, reconcile revoked privileges, tokens, leases, connectors, and credentials changed after the backup point. Keep sensitive connections closed until reconciliation finishes.

### Gate 6 — Verify Functionality and Auditing

Enable planned test flows one by one: login, secret read, denied access, JIT grant, privilege expiration, rotation, and audit logging. Each check has an ID, expected outcome, and evidence link.

Never open all connections merely because the first secret-read flow succeeded.

### Gate 7 — Conclude and Close the Drill

Lock in the timestamp when the service meets recovery criteria per contract. Summarize RTO, RPO, failed cases, and scope limits.

Terminate temporary rights, revoke bootstrap credentials, handle data copies, and retain evidence per policy. Clearly separate "completed lab drill" from "qualified for production traffic cutover".

## 9. Functional and Security Test Matrix

The matrix below is a starting point. Operations teams expand it based on privileged account types, vault models, and integrations.

| Code | Test | Expected Outcome | Appropriate Evidence |
|---|---|---|---|
| VR-01 | Restore from selected backup | Service loads right dataset and reads synthetic object | Backup ID, restore logs, and version |
| VR-02 | Verify marker data | Versions present/absent match recovery point | ID list and reconciliation conclusion |
| VR-03 | Authorized principal reads secret | Reads only granted store and operation | Test outcome and corresponding audit |
| VR-04 | Unauthorized principal reads same secret | Denied, no payload returned | Result code and denial event |
| VR-05 | Login via lab authentication mechanism | Roles and MFA conditions match test config | Session ID and role mapping |
| VR-06 | Grant JIT privilege and wait for expiry | Privilege active during window, blocked upon expiry | Grant/expiry timestamps and access outcomes |
| VR-07 | Access within JEA scope if applicable | Permitted actions succeed, out-of-scope actions blocked | Action IDs and sanitized session logs |
| VR-08 | Rotate credential on synthetic target | Vault and target consistent; old value unusable per design | Rotation ID and auth outcomes |
| VR-09 | Application fetches and uses secret | Application completes required synthetic task | Trace ID and task outcome |
| VR-10 | Generate allowed and denied accesses | Both logged and shipped to drill collector | Event IDs, timestamps, drill ID |
| VR-11 | Access by revoked principal | Blocked after security reconciliation step | Denial outcome and revocation status source |
| VR-12 | Check connectivity to production targets | Blocked during isolated drill | Network policy logs or connection probes |
| VR-13 | Test synthetic emergency account | Right approval flow, rights, and audit | Approval ID and usage events |
| VR-14 | Measure duration and data loss | Within agreed limits | Timeline and marker data reconciliation |

For tokens, leases, and dynamic credentials, interpret restored states accurately for the platform. A lease row appearing in the database does not prove the corresponding credential still exists or remains valid on the target service.

A test case passes only when backed by observed evidence. "No errors in logs" does not substitute for directly probing denied access or authenticating to synthetic targets.

## 10. Designing Negative Cases for Restore Workflows

Negative cases test whether the system reacts properly when prerequisites are missing or inputs are invalid. Execute only on test data and environments; never corrupt your sole backup.

| Test Scenario | Expected Behavior | Warning Signs to Investigate |
|---|---|---|
| Altered test artifact | Integrity check detects and blocks usage | Restore proceeds with no warning |
| Missing key-usage permissions | Cannot decrypt; clear error and audit logged | Broader privilege silently substituted |
| Insufficient multi-party unseal quorum | Cannot pass unseal gate | One person can bypass entire condition |
| Unsupported version or backend | Controlled halt or preflight block | Operators ignore warnings and mark pass |
| Test IdP unavailable | Behaves per design, never opens broad access | Fallback mechanism grants out-of-scope access |
| Audit collector unavailable | Reacts per policy: block, buffer, or alert as designed | Silent log drop or unbounded buffer overflow |
| Target credential changed post-backup | Detects drift and does not auto-rotate real target | Background job alters out-of-scope credentials |
| Principal revoked post-backup | Before opening access, current revocation applied | User regains access solely due to old backup |
| Backup exceeds RPO limit | Marked failing data objective | Marked passing simply because service booted |

Do not assume every vault shares the same behavior when auditing fails. Tests verify whether the actual configuration matches policy and protects privileged operations within approved limits. If policy permits log buffering, test capacity, fault duration, and data-loss detection.

## 11. Handling Credentials and Privileges Changed After Backup

This is the most frequently overlooked part. Restore rolls vault data back into the past while target systems, IdPs, and applications may still live in the present.

Example:

```text
08:00  Backup contains credential C1 for test service account.
08:20  Rotation changes credential in vault and target machine to C2.
09:00  Simulate incident; restore 08:00 backup into lab.

Post-restore:
  Restored vault: C1
  Current test target machine: C2
  Result: restored data readable, yet authentication with C1 fails.
```

This is not necessarily a decryption or backup bug. It is state drift across systems. Handling it must be part of the runbook.

### 11.1. Classification and Reconciliation

Build an inventory by credential ID, change timestamp, and target system. Cross-check against change history or independent logs outside the failure domain if available. Never assume logs inside the backup itself capture changes that happened after the backup.

Group items into:

- Unchanged static secrets: verify with appropriate operations.
- Rotated credentials: determine controlled update or reset plan.
- Dynamic credentials or leases: reconcile lifecycle on target service, revoke or reissue per supported mechanism.
- Revoked tokens and accounts: apply current revocation status before opening access.
- Certificates: check validity, revocation status, and identity binding, not just file existence.
- Connectors or job schedules: re-enable selectively after verifying exact targets and permissions.

### 11.2. Never Arbitrarily Connect Old and Restored Clusters

If both an old cluster and a restored cluster control the same set of accounts, they can rotate credentials into conflicting states. Results include desynchronization, application outages, or ambiguity over change sources.

Before real recovery cutover, identify clearly which cluster holds write authority and execute mechanisms preventing the old cluster from acting per recovery design. A DNS change does not automatically stop old schedulers, agents, or connectors.

Never arbitrarily join a freshly snapshot-loaded node into a live cluster. Rejoining, changing cluster identity, or restoring quorum must follow platform-supported procedures.

### 11.3. Restoring Data Does Not Mean Restoring All Old Privileges

A backup may contain policies for departed employees or tokens not yet revoked at that snapshot time. Hence, a crucial gate before opening access is merging revocation updates from current authoritative sources.

If post-backup changes cannot be fully determined, keep access scope restricted and apply agreed risk-mitigation measures, such as revoking/reissuing affected credential groups. Never report "no resurrected privileges" without a trustworthy reconciliation source.

## 12. Measuring RTO and RPO True to What Was Tested

### 12.1. RTO: Time to Acceptable Service State

Recovery Time Objective (RTO) is the recovery time target. Observed value in a drill is calculated as:

```text
Observed recovery time =
    timestamp agreed service conditions were met
    - agreed measurement start milestone
```

Completion conditions may include authorized login, application using secrets, negative access tests passing, and auditing operational. If the runbook requires those, do not stop the clock merely when the vault process starts.

An example timeline with a 90-minute goal:

| Time Since Incident Declared | Work | Duration |
|---|---|---|
| Min 0–8 | Incident intake and recovery approval | 8 min |
| Min 8–20 | Infrastructure prep and isolation check | 12 min |
| Min 20–35 | Load recovery data | 15 min |
| Min 35–42 | Restore decryption capability | 7 min |
| Min 42–50 | Reconcile privileges and sensitive state | 8 min |
| Min 50–58 | Functional, denial, and audit verification | 8 min |

Observed recovery time is 58 minutes within tested scope. If real infrastructure provisioning adds 45 minutes while the lab used pre-provisioned infrastructure, report that limitation; never use 58 minutes to claim all scenarios meet the 90-minute target.

Separate time spent waiting for key holders, getting backup store access, provisioning infrastructure, and testing. Breaking it down highlights which bottleneck needs improvement rather than optimizing only snapshot restore speed.

### 12.2. RPO: Actual Unrecoverable Data Interval

Recovery Point Objective (RPO) is the data-loss target over time. To measure it, know the required protected data point and the actually recovered data point, grounded in verifiable records or data markers.

Example drill convention using the last required acknowledged write:

```text
Last required acknowledged write:     08:59
Last recovered acknowledged write:    08:39
Observed data-loss interval:          20 minutes
Permitted objective:                  no more than 30 minutes
```

If the organization defines the RPO window up to incident time 09:00, use 09:00 as the reference and report 21 minutes in this example. Agree on definitions before the drill, recording both incident time and data-write timestamps rather than picking the kinder math after seeing results.

Beyond minutes, list missing changes: secret creations, rotations, privilege revocations, policy updates, or credential versions. Two restores both losing 20 minutes carry different risk if one lost an admin privilege revocation event.

Never compute RPO solely from filename timestamps or backup cron schedules. Verify required protected data actually exists in the restored set.

## 13. Example Drill Spec and Simulated Orchestrator

The YAML example below illustrates how to write a test contract, not a configuration for a specific vault product:

```yaml
exercise:
  id: pam-vault-restore-lab-01
  scenario: loss_of_vault_cluster
  environment: isolated_lab
  data_class: synthetic
  production_traffic_allowed: false

recovery_set:
  backup_id: lab-backup-0042
  integrity_manifest_id: lab-manifest-0042
  source_version: lab-version-A
  restore_version: lab-version-A
  key_dependency_id: lab-key-service-01

targets:
  rto_minutes: 90
  rpo_minutes: 30
  rto_start: incident_declared
  rto_end: mandatory_service_checks_passed
  rpo_reference: last_required_acknowledged_write

controls:
  production_egress: deny
  target_rotation: synthetic_targets_only
  temporary_privilege: time_bound
  evidence_contains_secret_values: false

mandatory_checks:
  - restore_integrity
  - decrypt_synthetic_secret
  - allowed_reader_succeeds
  - unauthorized_reader_is_denied
  - revoked_subject_is_denied_after_reconciliation
  - synthetic_rotation_is_consistent
  - application_smoke_test
  - audit_success_and_denial_are_observable
  - production_egress_is_denied

stop_conditions:
  - production_endpoint_contacted
  - secret_value_exposed
  - untrusted_recovery_set
```

An orchestrator can manage sequencing and evidence collection, but should not auto-bypass approval gates or seek alternate credentials upon failure. Illustrative pseudocode:

```text
function exerciseRestore(plan):
    context = beginExercise(plan.id)
    startRecoveryTimer(context)

    require verifyIsolation(plan.environment)
    require verifyBackupProvenance(plan.recovery_set)
    require verifySupportedRestoreCombination(plan.recovery_set)

    restoreResult = restoreIntoIsolatedEnvironment(plan.recovery_set)
    require restoreResult.succeeded

    require unlockThroughApprovedKeyProcedure()
    require verifyRecoveryMarkers()
    require reconcileRevocationsAndCredentialChanges()

    for check in plan.mandatory_checks:
        result = runAuthorizedSyntheticCheck(check)
        recordRedactedEvidence(context, check, result)

        if result.matchesStopCondition:
            containRestoredEnvironment()
            finalizeAsFailed(context)
            return

        require result.passed

    stopRecoveryTimer(context)
    require observedDataLossWithinObjective(plan.targets)
    require observedRecoveryTimeWithinObjective(plan.targets)

    finalizeAsPassedWithinDeclaredScope(context)
    endTemporaryPrivileges()
```

In real implementations, failure branches must also end temporary rights and leave the environment in a controlled state. Provide `finally`-equivalent handling for revoking permissions, closing sessions, sealing evidence, and reporting outcomes rather than running cleanup only on the success branch.

Do not put decryption keys, bootstrap tokens, or secret values into this specification. IDs refer only to separate controlled sources and procedures.

## 14. Collecting Evidence for Auditing and Incident Response

Drill records must let someone who did not run the operations answer: what was tested, with what inputs, who did it, what permissions were used, and where outcomes can be verified.

A minimum record set includes:

- Drill ID, scope, executors, and approver.
- Selected backup/manifest, provenance, and integrity check outcomes.
- Software versions, infrastructure model, and lab substitutes.
- Timeline with standardized timezone and RTO/RPO definitions.
- Results of every mandatory test case with evidence IDs.
- List of discrepancies in data, credentials, revocations, and integrations.
- Audit results for recovery actions, successful access, and denied access.
- Pass/fail conclusion, scope limits, and remediation items.
- Evidence of temporary privilege revocation and sensitive copy disposal at closure.

A result table can be used:

| Check ID | Expected | Actual | Result | Evidence ID |
|---|---|---|---|---|
| VR-03 | Synthetic reader reads Secret A | Succeeded within allowed scope | PASS | EV-103 |
| VR-04 | Reader from another store denied | Denied; no payload returned | PASS | EV-104 |
| VR-08 | Consistent rotation on synthetic target | Vault updated, yet target rejected new value | FAIL | EV-108 |
| VR-10 | Success and denial events present | Found both under drill ID | PASS | EV-110 |

In this example, the overall drill cannot pass if VR-08 is mandatory. Do not use a high pass percentage to mask a failure in serving privileged credentials.

Production vault historical logs must be retained under the organization's evidence mechanisms. If a restore brings back part of an old log history, never treat that copy as a complete substitute for an independent audit store. Clearly label drill events so investigators do not confuse them with real activity.

## 15. Analyzing Defects and Updating Runbooks Post-Drill

After recording outcomes, separate technical tool defects, dependency failures, and process gaps. For example:

| Observation | Possibilities to Check | Runbook Improvement |
|---|---|---|
| Backup loads yet fails to unseal | Missing KMS/HSM rights, wrong key, or wrong identity binding | Document key dependencies and recovery permission grants |
| Long wait times for key holders | On-call schedule or contact mechanism insufficient | Rotate drill duty, verify backup custodians |
| Secret valid yet application fails | Wrong path, role, TLS, or cache | Add consumer-side verification checks |
| Account locked after testing credential | Retried old values or uncontrolled retries | Cap attempt counts and verify before rotation |
| Revoked user regains permissions | Policies in old backup not reconciled | Add gate applying current revocation status |
| Vault healthy yet missing audit | Audit config outside backup or wrong endpoint | Add config recovery and end-to-end event checks |
| Good RTO yet unrepeatable | Used pre-built infra or personal admin privileges | State assumptions clearly, retest with realistic rights and workflow |

Each finding needs severity, owner, due date, and a retest case. When a defect fails a mandatory case, retest affected parts after remediation; never flip an old outcome to PASS just because documentation was updated.

Changes to keys, backends, vault versions, network models, IdPs, connectors, and data scale warrant reviewing drill schedules. Frequency should fit service criticality and rate of change rather than relying purely on a fixed calendar.

## 16. Practical Exercise: Proving Restore Does Not Resurrect Old Privileges

### Context

A lab vault manages two synthetic credentials and one application secret store. Three test identities exist: drill admin, application, and restricted reader. The environment connects only to the lab IdP, target machines, and audit collector.

### Execution

1. Create synthetic secrets with marker data and record permission states.
2. Create a backup using a supported mechanism; save backup ID and consistency point.
3. Post-backup, rotate one credential on the lab target and revoke the restricted reader's permissions.
4. Restore the backup into another isolated lab environment.
5. Before opening user flows, identify the two post-backup changes and execute reconciliation.
6. Verify the admin holds only approved permissions; the application retrieves only its own secret.
7. Verify the revoked reader is denied and the denial event is audited.
8. Verify the rotated credential is handled consistently with the lab target per runbook.
9. Measure duration and data loss; end temporary rights and dispose of the drill environment.

### Deliverables

Submit the drill contract, result matrix, timeline, marker data reconciliation, and sensitive-data-redacted deviation report. Never submit secret values, key material, or tokens.

The outcome passes only with evidence for both permitted functionality and required access blocks. Logging in and reading one secret alone does not prove secure vault recovery.

### Self-Check Questions

1. Why is a valid checksum insufficient to prove a backup set is recoverable?
2. If the restored vault holds the old password while the target uses the new password, where is the issue and what reconciliation is needed?
3. Why must connectors be blocked before fully starting the restored environment?
4. Should process startup time mark the end of RTO measurement?
5. How do you ensure a user revoked post-backup does not regain permissions?
6. If the drill uses a simulated IdP, which conclusions still require verification against real integration?

Guidance answers: verify the entire dependency chain and business state; distinguish historical snapshots from live target systems; isolate impactful jobs upfront; measure until agreed service conditions hold; reconcile revocations from current authoritative sources; and preserve conclusion boundaries for any simulated component.

## 17. Key Takeaways When Evaluating a Restore

A vault restore test has value when it proves the ability to serve essential PAM operations while preserving access-control conditions. Reloading data is only one gate in that chain.

Recovered data point, decryption keys, access permissions, target credential states, and auditing must be evaluated together. Even a sound backup may require reconciliation workflows to become a safely usable service.

Final conclusions must adhere to tested scope and evidence: how much data was lost, how long it took, who can do what post-recovery, which accesses are blocked, and which limits remain untested.
