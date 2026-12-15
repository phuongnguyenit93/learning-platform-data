# IAM Backup: Backing Up and Safely Recovering Identity Data

## 1. Why Does IAM Need Its Own Backup Strategy?

**Identity and Access Management (IAM)** stores and orchestrates states that determine **who someone is**, **how they authenticate**, **what permissions they hold**, and **when permissions must be revoked**. In **Joiner – Mover – Leaver (JML)** lifecycle management, this data moves through identity proofing, account creation, permission grants, role transitions, periodic reviews, and offboarding.

When IAM data is lost, consequences can strike in two directions simultaneously:

- **Service disruption:** employees cannot log in via IdP/SSO, APIs fail to accept tokens, SCIM fails to provision accounts, and service accounts cannot retrieve credentials.
- **Loss of access control:** an older backup may contain a user still marked `ACTIVE` even though they already departed, or retain privileged groups revoked after the backup timestamp.

For example, a 01:00 backup shows employee A's account as active. At 02:00, HR records A's departure and IAM disables the account and revokes roles. At 03:00, the directory suffers a critical failure. If you restore verbatim from 01:00 and immediately reopen access, A may be **unintentionally reactivated**. Thus, technical restore completion **does not equal** restoring accurate, secure access state.

**IAM backup** means creating, protecting, testing, and maintaining copies capable of restoring IAM state and configuration to a defensible recovery point. Backup is one pillar of **IAM resilience** alongside high availability, failover, monitoring, runbooks, break-glass, and disaster drills.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish backup, replication, snapshots, point-in-time recovery (PITR), high availability, and disaster recovery (DR).
2. Catalog data needing protection across HR/IAM, directory, IdP, SSO, SCIM, RBAC/ABAC, auditing, and service accounts.
3. Design RTO, RPO, backup schedules, encryption, integrity checks, and backup access controls.
4. Author restore sequences and **JML reconciliation** so revoked accounts/privileges are never resurrected.
5. Build recovery testing, acceptance criteria, and audit evidence.

## 2. How Does Backup Differ from Replication, HA, and DR?

| Mechanism | Purpose | Solves Well | Does Not Solve Automatically |
|---|---|---|---|
| **High availability (HA)** | Keep services running when a component fails | Loss of a node/zone with proper redundancy | Accidental deletes propagating to all replicas; bad config logic |
| **Replication** | Maintain continuously updated data copies | Read/write scaling in supported topologies, failover | Corruption/deletes can replicate; replicas are not backups |
| **Snapshot** | Capture state at a point in time | Fast recovery of a specific dataset | Not guaranteed app-consistent or outside the failure domain |
| **Backup** | Retain recoverable copies with retention and verification | Data loss, operator errors, certain intrusion scenarios | Does not ensure uninterrupted serving; may require event replay |
| **PITR** | Recover to a specific timestamp from base backup + logs | Shrinks database data-loss window | Does not automatically align external systems at that exact instant |
| **Disaster recovery (DR)** | Restore full system capabilities after a major incident | Regional/system loss, dependency recovery | Fails without backup, failover, permission, and verification plans |

**Replication is not a backup.** Mass deletions or bad permission changes rapidly replicate to every node. Protected, sufficiently independent recovery points with proper retention are required.

**A successful backup is not a successful restore.** File existence, matching checksums, and job status `SUCCESS` prove only part of the chain. Actual usability must be verified by restoring into a controlled environment and executing representative authentication/authorization flows.

## 3. Mapping the IAM Data That Must Be Recovered

Before choosing backup tools, identify **which data is authoritative**, which is reproducible copy, and which sits outside direct organizational control.

| Asset Group | Example Data | Backup/Restore Considerations |
|---|---|---|
| **HR source and JML** | Employee ID, hire/transfer/termination dates, effective-dated events | HR source may sit outside IAM; preserve ability to re-read latest decisions |
| **Directory / AD / LDAP** | Accounts, disabled states, groups, DNs, attributes, trusts/config | Back up and restore per vendor guidance; risk of replicating stale data |
| **IdP / Authorization Server** | Tenants/realms, clients, redirect URIs, role mappings, auth flows, sessions | Databases, configs, and secrets may live in multiple places; config export alone may be insufficient |
| **SSO / Federation** | OIDC client registrations, issuer metadata, SAML SP/IdP trust, certificates | Issuer/audience, redirect/ACS, and key sources must align upon recovery |
| **Cryptographic material** | Signing keys, encryption keys, recovery metadata, certificate references | Private keys may not be exportable from HSMs; use supported key recovery procedures |
| **RBAC / ABAC** | Role definitions, policies, attribute mappings, policy versions | Restoring old policies can re-grant no-longer-valid permissions |
| **SCIM / Provisioning** | Target mappings, external IDs, connector state, retry/dead-letter, reconciliation cursors | Reconcile against live target state; never treat local copies as current SaaS state |
| **Credential lifecycle** | Service account owners, secret references, rotation states, expirations | Avoid placing raw secrets in under-protected backups; verify recovery paths |
| **Revocation / sessions** | Denylists, revoked refresh tokens, logout events, disabled states | Restoring old sessions can reopen access; usually requires invalidation or fresh state sources |
| **Audit / Evidence** | Admin actions, JML decisions, auth/revocation logs | Needs integrity, retention, and independence; audits must never live solely in volatile caches |
| **Configuration as Code** | IaC, declarative IdP configs, SCIM mappings, policy code | Source control reconstructs config, but does not replace state/key backups |
| **Recovery operations** | Runbooks, ownership, break-glass custody, dependency maps | Must remain accessible when SSO/PAM or primary docs fail |

Some data, such as short-lived sessions or JWKS caches, may **not need entry-by-entry restoration** if safely regenerable. Any decision to skip them must follow impact checks on logins, revocation, and service continuity.

### 3.1 Back Up by Dependency, Not Just by Product Name

An IdP may span a database, object storage, secrets manager, KMS/HSM, directory, MFA provider, and SSO configuration. Backing up only the database without recovering decryption or signing keys can render data unusable. Conversely, having realm configs without account/role data fails to rebuild a working IAM system.

```mermaid
flowchart TB
    HR["HR: latest JML state"] --> ORCH["IAM Orchestrator + Event Journal"]
    ORCH --> DIR["Directory / AD / LDAP"]
    ORCH --> IDP["IdP / SSO / Token Service"]
    ORCH --> SCIM["SCIM + target mappings"]
    SCIM --> APP["Applications / SaaS targets"]
    DIR --> IDP
    IDP --> API["API / Policy Enforcement"]
    POLICY["RBAC / ABAC Policy"] --> API
    KMS["KMS/HSM + signing/encryption keys"] --> IDP
    ORCH --> AUDIT["Audit / Incident Ledger"]
    IDP --> AUDIT
    BACKUP["Independently protected backup repository"] -. "recovery points" .-> DIR
    BACKUP -. "state/config" .-> IDP
    BACKUP -. "journal/policy" .-> ORCH
    BACKUP -. "policy/config" .-> POLICY
    BACKUP -. "mappings" .-> SCIM
    RECOVERY["DR Controller / Runbook"] --> BACKUP
    RECOVERY --> HR
    RECOVERY --> AUDIT
```

Backup arrows in the diagram are **logical**; actual mechanisms may be database backups, system-state backups, supported snapshots, config exports, durable event logs, or provider backups. Never assume a backup repository can directly extract private keys out of an HSM.

## 4. Defining Recovery Objectives: RTO, RPO, and Security Invariants

### 4.1 RTO and RPO

- **Recovery Time Objective (RTO):** target time to restore a function after an incident. Example: from losing SSO until a new login transaction succeeds.
- **Recovery Point Objective (RPO):** maximum acceptable data loss measured in time within recovery scope. Example: latest database backup is 15 minutes older than the failure time.
- **Recovery Time Actual / Recovery Point Actual:** actual values measured from drills or real incidents, compared against targets.

Never assign one single RTO/RPO to all of IAM. New logins, API validation, directory writes, Leaver revocation, SCIM provisioning, and auditing carry different priorities.

| Function | Recovery Target to Consider | Risk if Recovered Slowly or Incorrectly |
|---|---|---|
| IdP login | RTO based on user impact and critical systems | No new sessions, business access blocked |
| Service token issuance | RTO and issuer/credential redundancy | M2M cannot get fresh tokens, cascading API failures |
| Directory account updates | Write-path RTO and account-state RPO | Unable to grant, transfer, or revoke permissions |
| Leaver disable/revocation | **Revocation enforcement** deadline per enforcement point | Residual access |
| RBAC/ABAC policies | Policy freshness and PDP recovery time | Mis-granted permissions or access outages |
| SCIM propagation | Backlog age, per-target deadlines | SaaS missing users or holding stale roles |
| Audit trail | Acceptable evidence loss/gap | Cannot prove who performed actions |

Targets like "30-minute RTO" and "5-minute RPO" carry meaning only when approved, tested, and backed by all dependencies. Never deduce **RPO = 0** merely because a database has multiple replicas.

### 4.2 Backup Consistency Does Not Automatically Equal Business Consistency

A database backup may be **transaction-consistent** at time T, while external systems such as SCIM targets, SaaS sessions, or HR sources have moved to state T+1. Safe restoration requires:

1. Selecting a **consistent recovery point** per each system's capabilities.
2. Identifying changes occurring after the recovery point, especially **Leaver disablements** and **privileged role removals**.
3. Re-applying authoritative changes via journal/event/desired-state reconciliation.
4. Opening authentication/authorization paths only after mandatory security conditions pass verification.

### 4.3 Security Invariants During Restore

Before and after every restore, preserve core requirements:

- Accounts marked **TERMINATED/DISABLED** by latest decisions must never accidentally revert to ACTIVE.
- Revoked privileged roles must never be restored merely because the backup holds old roles.
- Issuers, audiences, certificates, and signing keys stay controlled; never accept invalid tokens merely to boost availability.
- Know which sessions/tokens remain valid vs. revoked; never restore session state blindly.
- Tenant data and subject mappings never mix across organizations or identity sources.
- Audit records capture who ran the restore, backup source, timestamps, data scope, and post-restore changes.

If these conditions cannot yet be proven, keep part of the system in **restricted mode** and deny sensitive operations under approved policy.

## 5. Designing Backups Protected Against Failures and Intrusion

### 5.1 Independent Copies and Tamper/Deletion Resistance

A practical strategy usually combines:

- Near-source copies for fast recovery from single-host loss or minor operator mistakes.
- Copies in a separate failure domain (separate security account, separate region, or appropriate offline media) to survive regional loss and cascading faults.
- Configured and tested **retention/immutability** for critical recovery points.
- Restricted **backup deletion/modification rights**, independent of routine IdP/directory admin rights whenever possible.
- Alerts on backup job failures, disabled jobs, shortened retention, or anomalous repository access.

Common heuristics such as "multiple copies, multiple media types, one offsite/offline copy" serve as useful starting points. Tailor them to architecture, data sensitivity, and recovery requirements rather than merely counting copies.

### 5.2 Encryption, Key Custody, and Decryption Capability

IAM backups typically contain **highly sensitive information**: account profiles, identity bindings, admin groups, recovery settings, secrets, or authentication material. Minimum requirements:

1. Encryption in transit and at rest via organization-approved mechanisms.
2. Segregated permissions for read, write, retention management, and restore; log every access.
3. Decryption keys and recovery material must **remain retrievable when the primary IdP/KMS fails**.
4. Protect keys against unauthorized export; back up private keys only where product and policy support it.
5. Drill recovery using **emergency-path credentials/methods**, not solely an already-logged-in admin account.

If a backup is encrypted with a key unrecoverable when KMS loses connectivity, the copy on disk becomes useless. Never solve this by storing plaintext decryption keys inside repositories or runbooks.

### 5.3 Immutability and Deletion Controls

Protections such as object lock/WORM, retention locks, offline escrow, or isolated backup copies reduce the risk of a compromised account wiping all recovery points. However, **an immutable backup is not automatically a clean backup**: a snapshot taken after an attacker altered policies or created a rogue admin preserves malicious data. You still need a way to choose a trustworthy recovery point and reconcile.

### 5.4 Data Minimization and Retention

Do not back up more than recovery requires. Sensitive identifiers, identity proofing evidence, HR data, and audit logs carry different retention rules. Keeping backups does not justify retaining personal data indefinitely.

Define copy retention periods, access controls, expired-copy deletion, legal obligations, data residency, and erasure handling in backups where feasible. With immutable backups, design retention policies upfront so they do not conflict with data governance rules.

## 6. Backing Up Each IAM Component: Choosing the Right Method

### 6.1 Directory and Active Directory

For **Active Directory Domain Services (AD DS)**, use supported backup and recovery methods for domain controllers/system state along with specialized procedures—single-DC recovery, authoritative/non-authoritative restore, or forest recovery as appropriate. Never simply copy open database files and treat them as transaction-consistent backups.

Pay attention to:

- AD DS replication, DNS, and dependent roles.
- Disabled accounts, group memberships, service principals, and trusts.
- Selecting a clean recovery source to avoid rolling back permission states.
- The risk of an old DC reconnecting and replicating unwanted stale data.
- Dedicated directory infrastructure runbooks and post-restore verification.

For **other LDAP directories**, export/snapshot/restore mechanisms depend on backend, replication topology, schema, and vendor support. Obtaining a readable LDIF export does not prove you can restore all ACLs, internal metadata, credentials, or replication state.

### 6.2 IdP, Authorization Server, and SSO

Identify everything the IdP product needs for complete restoration:

- Tenants/realms, user federation, client IDs, redirect URIs, allowed grants, and claim mappings.
- Authentication flows, MFA configuration, policies, and trusted federation metadata.
- Database/state storage, signing/encryption keys, certificates, and secret references.
- OAuth/OIDC issuers, JWKS publication, token endpoints, SAML trust, and session behavior.
- Logs/metadata of revocation decisions, user disablements, and role changes.

**Exporting realm/configuration does not equal a complete IdP backup.** If users, credentials, keys, or sessions live in other stores, restore according to product contracts. With managed IdPs, many internals cannot be backed up directly: rely on supported exports, configuration as code, metadata inventories, vendor capabilities, and service-aligned recovery runbooks.

### 6.3 RBAC, ABAC, and Policy Engines

Maintain explicit versioning for role definitions, policies, attribute mappings, grantable groups, and HR/IdP mappings. Combine source control, change approvals, and state backups.

After restore, verify the policy engine with both **allow and deny** test cases, especially recently revoked roles. Do not merely check that policy files have the same line count or that the engine process started.

### 6.4 SCIM and Target Applications

IAM backups do not directly restore every SaaS app's data. External apps may continue receiving changes while the IdP/source is down. Preserve:

- Stable `externalId` / target mappings and connector configs.
- Event processing state, idempotency keys, cursors/checkpoints, and retry/dead-letter state.
- Desired lifecycle state for each subject/target.
- Read-back capability against targets to verify accounts/groups post-recovery.

Replaying a `Create User` event without checking target IDs can spawn duplicate accounts. Restoring an old mapping and replaying `activate` after a Leaver event can re-grant access. Process events against the latest authoritative state and verify every target.

### 6.5 Service Accounts, Workload Identities, and Secrets

Machine identities have owners, scopes, rotation schedules, issuer trusts, certificate references, and secret versions. Restoring state **must never reuse credentials revoked due to compromise**.

If KMS/HSM manages non-exportable keys, backups must cover metadata and **product-supported recovery workflows** (such as re-provisioning, key restoration, or re-keying), without assuming raw private key bytes can be copied. Assess key-rotation impact on JWT, SAML, mTLS, encrypted configs, and verifiers trusting older keys.

### 6.6 Auditing and Evidence

Ensure critical events—user disablement, role removal, session revocation, policy changes, and admin access—remain retrievable even if the primary database fails. Audit sinks should be reasonably independent of the IAM control plane.

Never replace event journals with incomplete logs or treat audit logs as the sole state store if schema/retention is inadequate. Conversely, never ignore auditing just because databases and directories came back up.

## 7. Creating Consistent Recovery Points

### 7.1 Quiescing, Snapshots, Transaction Logs, and Application Consistency

Depending on the product, backups may use:

1. **Application-aware backups** or database/storage-supported transaction-consistent snapshots.
2. **Base backup + transaction logs/PITR**, where point-in-time consistency is guaranteed.
3. **Controlled configuration exports** paired with separate state/credential store backups.
4. **Durable event journals/outboxes** to replay post-recovery-point JML changes.

The objective is knowing **when a backup was taken, what state it captures, and where it can be restored**. If database snapshots happen at T1, config exports at T2, and key metadata at T3, verify those components remain compatible when restored together.

### 7.2 Manifest for Every Backup Set

A manifest tells operators exactly what a backup contains. Example (illustrative schema, not ready-to-run config):

```yaml
backupSet:
  id: "iam-recovery-2026-11-23-0100"
  environment: "production"
  createdAt: "2026-11-23T01:00:00Z"
  consistency:
    strategy: "database-consistent-snapshot-and-event-journal"
    directoryCutoff: "2026-11-23T00:59:55Z"
    idpCutoff: "2026-11-23T01:00:00Z"
    eventJournalOffset: "iam-jml-841250"
  components:
    - name: "directory"
      restoreMethod: "product-supported-system-state"
      checksumVerified: true
    - name: "idp-config-and-state"
      restoreMethod: "documented-application-restore"
      checksumVerified: true
    - name: "rbac-abac-policy"
      restoreMethod: "versioned-configuration"
      checksumVerified: true
  encryption:
    keyRecoveryProcedure: "escrow-procedure-reference"
  audit:
    operatorRecord: "backup-job-reference"
    restoreTestReference: "test-run-reference"
```

In production, manifests must reference real evidence, digests, and exact recovery-point IDs while avoiding exposing internal endpoints, passwords, or decryption keys. Timestamps in the example do not guarantee cross-system atomic snapshot consistency; rely on backup-mechanism guarantees.

### 7.3 Integrity Checks Are Not Enough to Prove Clean Data

Checksums or manifest signatures catch accidental corruption. They do not prove a snapshot is free of tampered policies or rogue admin users created **prior to the backup**. When compromise is suspected, pinpoint when malicious changes occurred, inspect permission histories and JML events, and select a cleaner recovery point.

## 8. Restore and JML Replay: Mandatory Conditions During Recovery

### 8.1 Typical Timeline

```mermaid
sequenceDiagram
    participant HR as HR / authoritative JML
    participant IAM as IAM + durable journal
    participant DIR as Directory / IdP
    participant BK as Backup repository
    participant API as Resource / SaaS
    DIR->>BK: Snapshot T0 (user U = ACTIVE)
    HR->>IAM: Leaver(U), T1 > T0
    IAM->>IAM: Persist desired U = DISABLED, version 42
    IAM->>DIR: Disable U
    DIR-->>IAM: ACK before outage
    Note over DIR: Data loss incident at T2
    BK->>DIR: Restore snapshot T0 (U = ACTIVE in copy)
    IAM->>DIR: Reconcile latest state v42
    DIR-->>IAM: U = DISABLED, readback
    IAM->>API: Revoke / reconcile sessions, roles, target state
    API-->>IAM: Target confirmation
    Note over IAM,API: Open sensitive flows only after security checks
```

Most crucial point: **backup T0 is not the final authority on current permissions** if HR/IAM recorded newer decisions. Reopening traffic before reapplying revocations creates an unauthorized access window.

### 8.2 Separating Data Restoration from Access Verification

Split recovery into explicit gates:

1. **Technical restore pass:** data, configs, keys, and services restored in a controlled environment.
2. **Identity consistency pass:** identifiers, tenants, object IDs, groups, and state versions match authoritative sources.
3. **Security correctness pass:** Leavers cannot log in, Movers lack old roles, policies and revocations hold.
4. **Application integration pass:** OIDC/SAML, SCIM, APIs, service accounts, and audits work properly.
5. **Traffic release pass:** open traffic strictly within verified scope; monitor continuously for drift.

An earlier gate can pass while a later gate fails. Until passed, enforce access restrictions or fail closed for sensitive operations.

### 8.3 Replay Must Prevent Duplicates and Out-of-Order Execution

When replaying JML events, require:

- Stable event IDs and **idempotent processing** to avoid duplicate accounts.
- Reliable per-subject versions/sequences or rules determining latest state.
- Protection against stale `ACTIVE` events overwriting newer `DISABLED` states.
- Desired-state vs. actual-state reconciliation for every target system.
- Tracking pending events, retry errors, dead letters, SLAs, and owner escalation.
- Checking operations with distinct side effects (account creation, role grant, revocation, secret rotation) before retrying after ambiguous timeouts.

Never default to **last message received wins**: queues and SCIM can redeliver or reorder events. Evaluate the contract and capabilities of each connector.

### 8.4 Pseudocode Preventing Accidental Reactivation

```text
for each subject in restored_identity_store:
    authoritative = read_latest_desired_state(subject)
    if authoritative is unavailable for a sensitive action:
        keep_restricted(subject)  # never auto-grant privileges
        escalate_for_reconciliation(subject)
        continue

    if authoritative.version > restored.version:
        apply_desired_state_idempotently(authoritative)
        verify_directory_and_idp(authoritative)

    for each target in required_scim_and_application_targets:
        reconcile_target_to_desired_state(target, authoritative)
        verify_target_or_mark_pending(target)

    release_subject_access_only_if_required_checks_pass(subject)
```

This pseudocode illustrates control gates, not an executable tool. In production, versioning rules, degraded behavior when HR is unreachable, atomicity, concurrency, and deadlines must match the specific architecture.

## 9. Recovery Impact Across Each JML Stage

### 9.1 Joiner: Avoiding Duplicate Identities After Restore

A user created after the snapshot may **disappear from the restored directory** while the target app still holds the SCIM-created user. If workers replay Joiner events without checking `externalId`, the target may end up with two accounts.

Solutions include stable identifiers (such as verified subject/employee IDs), reconstructible target mappings, idempotent create/upsert per API capability, lookup-before-create, and readback. Never mark provisioning complete just because a message entered a queue.

### 9.2 Mover: Preventing Old Roles or ABAC Attributes from Returning

An employee transferred out of `finance-approver` after T0. Restoring snapshot T0 brings that group back. Reconciliation must update **group memberships, role bindings, policy attributes, and sessions/tokens** across enforcement points. For privileged roles, block critical actions until sufficiently fresh state is confirmed.

### 9.3 Leaver: Never Resurrect Departed Accounts

Leaver checks carry highest priority:

1. Pull the list of subjects with effective termination/disablement after the recovery point.
2. Block new token/session issuance across controllable paths.
3. Apply disablement at directory/IdP and relevant targets; never trust `ACTIVE` from an old restore.
4. Revoke refresh tokens, sessions, roles, and related credentials per system capability.
5. Verify login and resource requests are appropriately denied.
6. Record the residual access window; unconfirmed targets stay pending with escalation.

**No "restore database" command automatically revokes already-issued JWTs.** Validly signed JWTs persist until `exp` if APIs only validate offline without extra revocation mechanisms. Bound residual windows using token lifetimes, deny events, session revocation, or resource-appropriate controls.

### 9.4 Partner and Machine Accounts

Contractors have contract/sponsor end dates; restoring old backups can drop expiration events. Service accounts carry secrets, owners, and rotation states; restoring a revoked secret version can reopen policy-violating access. Reconcile against inventories and authoritative sources rather than treating backups as current truth.

## 10. Signing Keys, SSO Sessions, and Recovery Risks

### 10.1 JWT/JWKS and Signing Key Lifecycle

When restoring the IdP, check:

- Does the IdP still hold the private signing key matching public keys trusted by resource servers?
- Are new/old `kid`s properly distributed via JWKS?
- Have `iss`, `aud`, OIDC discovery, or client configurations changed?
- Could revoked tokens or tokens signed with suspected-compromised keys still be improperly accepted?
- Are key recovery workflows permitted and audited by the provider/HSM?

If restored older keys are no longer trustworthy, **re-key, coordinate rotation, or revoke tokens** per incident procedure. Never arbitrarily accept all keys or disable signature verification to avoid errors.

### 10.2 SAML Certificates and Trust

Restoring SAML federation requires aligning certificates/metadata, endpoints, audience/recipient, validity windows, and Service Provider trust. An SP holding newer metadata while the IdP rolls back to older configuration will reject assertions. Test end-to-end from representative SPs, not merely opening the IdP admin UI.

### 10.3 Sessions and Refresh Tokens

Restoring the entire session store from an earlier point can **resurrect logged-out/revoked sessions**. Depending on the product, a safer option may be **not restoring short-lived sessions**, forcing users to re-authenticate once the IdP is healthy, or re-importing revocation states from a durable source. Weigh user experience against security before deciding.

### 10.4 MFA Registrations and Recovery Methods

MFA enrollments, passkey registrations, recovery codes, and devices added or deleted after the recovery point can be lost or reverted. Restoring a factor marked lost/compromised invites account takeover. Require **user re-verification** at appropriate assurance rather than re-enabling old recovery factors just because a snapshot held them.

## 11. Periodic Backup Runbook

### Phase A — Preparation

1. Update inventory of IAM systems, owners, environments, data classification, and dependencies.
2. Define RTO/RPO, backup scope, schedules, retention, protections, and recovery workflows.
3. Verify backup credentials and least-privilege read permissions; separate delete/restore rights where possible.
4. Verify repositories and encryption keys have recovery paths independent of the SSO being rescued.
5. Prepare manifests, policies, and alert recipients for backup failures.

### Phase B — Creating Backups

1. Execute vendor-supported backups with appropriate application/database consistency.
2. Save snapshots/configs/exports and event journal checkpoints per contract.
3. Write manifest: components, recovery point, schema versions, status, digests, dependencies, and timestamps.
4. Replicate to backup region/account per policy.
5. Verify integrity, retrievability, retention/immutability, and encryption status.

### Phase C — Post-Job Review

1. Verify backup status **per component**, not just overall job status.
2. Alert if backup age exceeds targets or any critical component lacks a recovery point.
3. Execute scheduled restore tests; record evidence at every gate.
4. Review repository permissions, job failures, key/retention changes, costs, and retained data.

A backup run missing revocation data or lacking a key recovery procedure must be treated as a **coverage gap**, even if backup files pass checksums.

## 12. Major Incident Recovery Runbook

### Step 1 — Verify Root Cause and Scope

- Classify incident: node loss, database corruption, accidental deletion, ransomware/compromise, config error, or failed failover.
- Identify which data paths and trust boundaries may no longer be trustworthy.
- Preserve evidence per security procedures if intrusion is suspected.
- Assign incident commander, IAM operator, security owner, database/directory owner, and restore approver.

### Step 2 — Choose the Recovery Point

- Identify **when data was last trustworthy** and recoverability per component.
- Verify backup manifests, checksums, tooling, and decryption access.
- Identify JML/role/key changes occurring **after** the recovery point.
- Assess actual RPO and events requiring replay/reconciliation.

### Step 3 — Prepare the Recovery Environment

- Prefer restoring in an isolated or controlled recovery environment.
- Prepare infrastructure, DNS, databases, directories, key services, network paths, and break-glass access.
- Keep live traffic and non-essential admin actions away from unverified environments.
- Ensure post-incident records are not overwritten by restore jobs or stale replicas.

### Step 4 — Technical Restore

- Use **official product procedures** to restore databases, directories, IdPs, policies, and configs.
- Restore/establish keys, certificates, trusts, and secret references in permitted states.
- Verify schema compatibility, application health, and basic read/write access.
- Confirm per-component status rather than just seeing processes `RUNNING`.

### Step 5 — Reconcile JML and Permissions

- Pull **latest authoritative HR/IAM state**; replay missing events in safe order/version.
- Prioritize Leaver disablements/revocations and Mover privilege removals.
- Read back accounts, groups, policies, ID mappings, and SCIM targets.
- Reconcile sessions/tokens/credentials and post-snapshot MFA/SSO changes.
- Keep sensitive accounts/resources restricted until permission state is proven.

### Step 6 — Verify Before Opening Traffic

Verify both **positive and negative** behaviors:

- Valid users log in via OIDC/SAML and MFA per policy.
- Leavers/disabled users are rejected.
- Mover users lack old/revoked privileged roles.
- APIs accept valid JWTs while rejecting wrong `iss`, `aud`, signatures, and expired tokens.
- M2M/service accounts hold proper scopes; revoked credentials fail.
- SCIM updates process idempotently and audits reach durable storage.

### Step 7 — Shift Traffic and Monitor

- Execute planned cutover with rollback/failback paths and stop conditions.
- Monitor synthetic logins, token issuance, directory read/write, SCIM backlogs, policy decisions, revocation latency, and audits.
- Verify post-cutover state to prevent stale replicas from overwriting or clients holding stale caches/metadata.

### Step 8 — Close the Incident

- Close only when **technical restore, identity consistency, security correctness, and application integration** pass required gates.
- Revoke break-glass and temporary privileges; rotate credentials per policy.
- Clear remaining backlogs, audit gaps, residual access, and target reconciliation.
- Record timeline, actual RTO/RPO, restore point, digests, test outcomes, and approved exceptions.
- Update runbooks, backup schedules, or architecture from incident lessons.

## 13. Multi-Tier Restore Testing

| Test Tier | Question | Evidence to Retain |
|---|---|---|
| **Integrity test** | Are backup objects readable with valid digests? | Manifests, checksums, repository access |
| **Component restore** | Can directory/IdP DB/configs restore per vendor docs? | Job results, schemas, consistency checks |
| **Cryptographic recovery** | Can data be decrypted and signing keys/certs used properly? | Key recovery test, JWKS/SAML validation |
| **IAM functional test** | Do login/refresh/policy/SCIM work? | Synthetic OIDC/SAML, API, provisioning results |
| **JML correctness test** | Are Joiners/Movers/Leavers newer than snapshot reapplied? | Event/version reconciliation, target readbacks |
| **Security negative test** | Are disabled accounts and revoked roles/tokens/secrets denied? | Deny outcomes and audits |
| **Disaster game day** | Are RTO/RPO met when losing a site/tenant control plane? | End-to-end timeline, owner actions |
| **Compromise recovery test** | Can a clean point be chosen, isolated, and risky keys/sessions revoked? | Incident security review, clean-state evidence |

### 13.1 Mandatory JML Drill Scenario

1. Create test identity `U`, grant `finance-approver`, and confirm access.
2. Take recovery point `T0`.
3. At `T1`, record a Mover event removing `finance-approver`; at `T2`, record a Leaver event disabling `U`.
4. Restore snapshot `T0` into an isolated test environment.
5. Replay/reconcile from the authoritative JML source using stored events/versions.
6. Verify `U` remains disabled and lacks Finance roles across directory, IdP, PDP, and targets.
7. Attempt login and privileged requests: the system must deny; audits must record.
8. Record recovery duration, any failing commands/targets, and measured residual access window.

Merely checking that `U` exists in the directory post-restore **does not prove safety**.

### 13.2 Key and Management-Plane Loss Drill

Another game day should simulate backup repositories remaining intact while **primary SSO/PAM/KMS are unusable**. Operators must prove they can:

- Verify authorized personnel and activate break-glass per procedure.
- Access the recovery repository and decrypt via supported paths.
- Restore in an isolated environment and re-establish approved trust.
- Verify OIDC/SAML signing, JWKS, and ability to revoke older tokens.
- Revoke emergency privileges upon completion.

This uncovers classic dependency loops: to restore the IdP you need the vault, yet entering the vault requires logging in via the broken IdP.

## 14. Monitoring and SLIs/SLOs for IAM Backups

Key metrics:

| Metric | Meaning | Alert Suggestion |
|---|---|---|
| **Backup success by component** | Each critical store has valid backups | A mandatory component lacks a recovery point |
| **Last successful backup age** | Age of newest recovery point | Exceeds designed RPO |
| **Backup integrity / restore verification** | Copy verified readable/restorable | Checksum or restore drill FAIL |
| **Restore test coverage** | Components and scenarios rehearsed | Critical dependency untested |
| **Actual RTO/RPO** | Measured from game days/incidents | Exceeds approved targets |
| **Key recovery availability** | Keys unlockable via emergency path? | Cannot decrypt or broken issuer trust |
| **JML events after recovery point** | Volume of changes needing replay | Growing backlog, unversioned events |
| **Leaver revocation reconciliation** | Which targets confirmed Leavers disabled | Target past deadline or unknown status |
| **Privileged role drift** | Roles/permissions differ from authoritative source post-restore | Revoked permissions resurrected |
| **SCIM replay duplicate/failure** | Was replay idempotent and did targets converge? | Duplicate accounts, retries, DLQ |
| **Audit continuity** | Pre/post-restore activity evidence | Audit gaps, sink dropping logs |
| **Backup access and deletion attempts** | Repository security | Unauthorized deletes, anomalous access |

For example, a daily job reporting `SUCCESS` while **no restore test ran in 12 months** signals major risk. Conversely, a backup tested only in a lab still needs full drills covering directory, IdP, KMS, and SCIM interdependencies.

### Recovery SLOs Must Include Security Outcomes

Beyond "IdP back up within X minutes," include targets such as:

- Percentage of post-recovery-point Leaver/Mover events replayed and confirmed.
- Maximum duration privileged roles may remain drifted before blocking/remediation.
- Zero cases of source-disabled accounts receiving unauthorized access post-restore.
- All break-glass sessions and temporary credentials reviewed/revoked on schedule.

These targets must be negotiated among Security, IAM, HR, and app owners; avoid setting arbitrary SLAs with no way to measure them.

## 15. Common Anti-Patterns

**"Having two replicas means we have a backup."** Accidental deletions and bad policy edits replicate across nodes. Independent recovery points and retention are required.

**"Exporting IdP config is enough to recover."** Users/credentials, directories, secrets, signing keys, sessions/revocations, and SCIM mappings may live in other stores.

**"Restore the latest backup immediately."** If a snapshot was already impacted by a security incident or holds bad permissions, the newest copy may not be trustworthy.

**"Re-enable logins as soon as the database restore finishes."** Post-recovery-point Leavers/role removals may not be applied yet, creating residual access.

**"Restore sessions from backup so users don't have to log in again."** Can resurrect revoked sessions. Evaluate against actual session mechanics.

**"Copy private keys to a shared drive for easy rescue."** Raises exposure risk for signing or decryption keys. Use approved, audited key-management recovery.

**"Backups are encrypted, so no need to test decryption."** If KMS/escrow is unreachable during a disaster, backups become unusable.

**"Replay all events in arrival order."** Duplicates and out-of-order delivery can reactivate users or create duplicate accounts. Enforce idempotency and versioning.

**"SCIM targets will automatically match IAM state after restore."** Targets may retain independent accounts/sessions. Read back and reconcile per target.

**"A clean restore means auditing is complete."** Independently verify log pipelines, retention, and evidence of admin/JML actions.

**"Only IAM admins can delete backups, so they're safe."** If those credentials are compromised, an attacker can wipe both production and recovery points. Enforce separate permissions, alerting, and immutable retention where appropriate.

**"We have runbooks, so no need to drill."** Procedures may rely on permissions, networks, keys, or personnel no longer ready. Test end-to-end regularly.

## 16. IAM Backup Design and Operations Checklist

### Before an Incident Occurs

- [ ] Inventory sources of truth and dependencies across HR, directory, IdP, SSO, SCIM, RBAC/ABAC, secrets, and auditing?
- [ ] Every component has approved RTO, RPO, owner, backup/restore method, and retention?
- [ ] Snapshots/exports ensure application consistency and have recovery manifests?
- [ ] Independently protected copies, encryption, restricted deletion rights, and anomaly alerts?
- [ ] Path to retrieve decryption keys when primary IdP/PAM/KMS are unavailable?
- [ ] Event journal/desired state supports versioned/idempotent replay for Joiner, Mover, Leaver?
- [ ] Dedicated restore runbooks for AD DS/LDAP/IdP and SaaS integrations?
- [ ] Periodic tests covering security negative cases and break-glass?

### During Restoration

- [ ] Root cause, scope, and trustworthy recovery point confirmed?
- [ ] Unverified authentication/authorization paths isolated?
- [ ] Config, data, certificates/keys, and dependencies restored per product docs?
- [ ] Post-backup Leaver/role revocations reapplied before opening sensitive traffic?
- [ ] SCIM targets, sessions/tokens, and real account mappings verified?
- [ ] Denied logins for disabled users and denied access for revoked roles verified?

### After Recovery

- [ ] Evidence collected for technical restore, identity consistency, security correctness, and integration?
- [ ] JML backlogs, audit gaps, duplicate accounts, and privileged role drift resolved?
- [ ] Break-glass, temporary permissions, and credentials revoked per policy?
- [ ] Actual RTO/RPO, residual access, and owner escalation statuses recorded?
- [ ] Backup/restore plan updated from defects uncovered during game days/incidents?

## 17. Case Studies

### Case A — Old Backup Resurrects a Leaver

At 01:00, a directory backup captures user `alex` as `ACTIVE`. At 02:00, HR records termination; IAM disables the user and removes admin groups. At 03:00, storage fails and wipes the directory; at 03:20, operations restores the 01:00 snapshot.

**Question:** Which verification gates must pass before opening logins? How do you prove `alex` is not re-granted access in the IdP and applications?

*Hint:* HR/IAM journal, latest state, version replay, target confirmations, session/token revocation, and negative login tests.

### Case B — Unrecoverable Decryption Key

The IdP database backup is valid with matching checksums, but all decryption keys live inside a KMS in the lost region. Operators cannot enter the vault because the vault relies on the broken SSO.

**Question:** What technical flaw exists in this backup plan? How should custodianship, key recovery, and break-glass be designed to recover without exposing secrets?

*Hint:* Failure domains, independence, encryption, and decryption drills in game days.

### Case C — SCIM Duplicates After Replay

A Joiner was created in SaaS after the snapshot. IAM loses its database and restores older mappings; upon replaying events, the connector sees no mapping and sends `POST Create` a second time.

**Question:** How do you prevent duplicate users, recover external IDs, and verify accurate state without relying on cached state?

*Hint:* Stable IDs, idempotency, target lookup/readback, desired/actual state, and reconciliation.

### Case D — Restoring Old Policy Reopens Finance Access

A week-old policy backup allowed `finance-leads` to approve large transactions. Yesterday that role was revoked by a security decision. After restore, the API starts returning `allow` again.

**Question:** Which versions must be preserved, how should negative tests be applied, and why does an API returning 200 not prove recovery succeeded?

*Hint:* Policy versions, RBAC/ABAC sources, audit approvals, security correctness, and deny tests.

### Case E — Backups Deleted During an Incident

An attacker gains IdP admin rights and discovers the backup repository uses the same admin credentials and tenant. They delete recent backups before triggering an outage.

**Question:** Which architectural and operational controls protect recovery points? During recovery, how do you select a still-trustworthy copy?

*Hint:* Independent access, immutable/offline copies, auditing, clean recovery points, and security incident response.

## 18. Key Takeaways

**IAM backup** is the capability to recover **identity data, authentication configurations, permission policies, and lifecycle evidence** after sources fail or lose trust. A backup holds real value only when it is **readable, decryptable, restorable, and yields accurate access state**. In the **Joiner–Mover–Leaver** model, recovery must pair with **reconciling decisions newer than the snapshot**, especially Leaver disablements and privileged role revocations. Judge success by **RTO/RPO, backup integrity, login restoration**, and **proof that revoked permissions are never re-granted**.
