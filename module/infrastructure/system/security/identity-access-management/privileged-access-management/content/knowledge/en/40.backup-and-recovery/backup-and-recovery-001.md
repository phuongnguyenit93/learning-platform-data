# PAM configuration backup

## 1. Objectives of PAM configuration backup

PAM configuration backup is the creation and protection of a set of information sufficient to re-establish the settings of a privileged access management system at a defined point in time. The goal is not merely to bring the administrative interface back online. After recovery, the system must continue to enforce the correct access permissions, approval workflows, session limits, credential rotation policies, and evidence retention requirements.

A PAM system may still run yet no longer be secure if recovery omits a configuration component. For example, a policy requiring two approvers may be restored, but the group mapping from the IdP may point to a broader group. Users could then receive unintended permissions even though the import reports no errors.

Within the Backup and Recovery chapter, this lesson focuses on **configuration backups**: defining scope, creating a usable backup set, protecting it, and verifying configuration recoverability. Full secret vault backups, session recordings, and disaster recovery are related scopes but must be managed as separate items.

After this lesson, learners should be able to:

- Inventory the PAM configurations that must be backed up and the dependencies required for recovery.
- Distinguish between configuration export, data snapshot, configuration as code, and server image backup.
- Design a backup schedule that meets recovery objectives alongside privileged access changes.
- Describe a backup process with integrity verification and key management.
- Define criteria to accept or reject a configuration backup during a recovery drill.

## 2. What does PAM configuration actually include?

Configuration is the information that determines how a PAM system operates and enforces controls. Part of it resides in files on the server; other parts reside in databases, internal configuration stores, administrative APIs, or deployment systems.

The question "has the configuration directory been copied?" should not be used as a completeness criterion. The question to answer is: "From this backup set, can an authorized recovery team rebuild the exact controls required?"

| Information group | Examples to inventory | What to verify on recovery |
|---|---|---|
| Access policies | Roles, operation permissions, resource scopes, access conditions | Permissions are granted to the right principals and within the right scope |
| Identity mappings | IdP/LDAP groups, group identifiers, role mappings | Identifiers still match, not just display names |
| JIT and JEA | Grant duration, approval, command profiles, task profiles | Temporary permissions do not become permanent permissions |
| Vault administration | Storage zone structure, owners, ACLs, object metadata | Boundaries between administrative groups remain intact |
| Credential rotation | Policies, schedules, connector parameters, reconciliation workflows | Does not run against real accounts during testing |
| Session management | Proxies, gateways, connection profiles, timeouts, recording policies | Sessions are routed and controlled properly |
| Integrations | IdP, MFA, SIEM, ITSM, email, secrets consumers | Endpoints, trust, and credentials match the target environment |
| Platform configuration | Listeners, TLS, related DNS, services, deployment parameters | Services start properly and open only the required connections |
| Plugins and automation | Plugin versions, scripts, execution configuration, dependencies | Artifacts are compatible and come from verified sources |
| Recovery mechanisms | Key references, KMS/HSM access procedures, key custodians | The backup can be opened and used through the product's supported mechanism |

This inventory must be tailored to the product and deployment model. A SaaS solution may only allow exporting a subset of configuration; provider-side recoverability and customer tenant configuration recoverability must be clearly separated. Having a tenant administrator account does not imply access to the provider's internal backups.

### 2.1. Distinguishing configuration from other data layers

The following four layers are often lumped under the single label "PAM backup", obscuring what is missing:

1. **Configuration and policies:** who can do what, under which conditions, and through which components.
2. **Secret data and credential state:** passwords, private keys, secret versions, checkout state, or managed account details.
3. **Evidence and history:** audit events, session recordings, approval history, and investigative data.
4. **Keys and trust foundation:** decryption keys, signing keys, certificates, KMS/HSM access, or vault unsealing mechanisms.

A configuration export does not inherently include secret data or audit logs. Conversely, a database snapshot may contain both configuration and sensitive data. The actual contents of each backup type must be documented rather than guessed from file extensions.

Official HashiCorp Vault documentation also distinguishes backing up storage data from preserving server configuration files, operational scripts, and the ability to reinstall plugins. The documentation notes that configuration files may contain sensitive information even when data in the storage backend is encrypted. This is an example of why multiple layers must be inventoried, not a claim that all PAM products share the same structure. [Source: HashiCorp Vault — Storage](https://developer.hashicorp.com/vault/docs/concepts/storage)

### 2.2. References are not backed-up data

Suppose a configuration contains:

~~~yaml
identity_provider: idp-corporate
backup_encryption_key_ref: kms://recovery-domain/pam-config
rotation_connector_credential_ref: secret://pam-connectors/rotation
~~~

These values merely illustrate references, not the syntax of any specific product.

A backup containing all three lines above does not prove that the recovery team can access the IdP, the encryption key, or the connector credential. Conversely, replacing them with plaintext passwords or private keys increases the sensitivity of the backup.

The following must be managed separately:

- Dependency configurations and identifiers.
- Authorized methods to restore or access dependencies.
- Access conditions and testing for those methods.
- Owners responsible when a dependency is unavailable.

An export file with values masked as `********` likewise does not prove that secrets have been preserved. It must be determined whether those are stripped values or usable references under the product's mechanism.

## 3. What criteria must a good configuration backup meet?

A backup set can be evaluated against five properties:

**Sufficient scope:** Includes all objects designated in the recovery plan. Excluded components must have a documented rationale and an alternative provisioning method.

**Consistent:** Related components represent a recoverable state. Vault ACLs, roles, and identity mappings must not be taken from three arbitrary timestamps and treated as a complete set.

**Protected:** Unauthorized parties cannot read, modify, or destroy the backup; personnel tasked with recovery can still access it when the primary system fails.

**Clear provenance and versioning:** Identifies the source system, timestamp, product version, export method, related changes, and the person or workload that created the backup.

**Usability evidence:** Appropriate recovery testing has been performed. File existence or a job reporting success is only part of the evidence.

These principles align with the approach in NIST SP 800-53, control CP-9: identifying system information backups, protecting copies, and testing reliability and integrity according to organizational requirements. NIST does not prescribe a single PAM backup schedule for every enterprise. [Source: NIST SP 800-53 Rev. 5, CP-9](https://nvlpubs.nist.gov/nistpubs/specialpublications/NIST.SP.800-53r5.pdf)

## 4. Choosing a backup method by recovery purpose

The methods below can complement one another. Selection should not be based solely on one method producing smaller files or deploying faster.

| Method | Primary value | Limitations to address |
|---|---|---|
| Export via supported feature or API | Captures configuration objects according to the product's model | May omit secrets, internal state, plugins, or non-exportable objects |
| Supported database backup or application snapshot | Preserves persisted state per the storage mechanism | May include more data than configuration and introduces consistency and compatibility requirements |
| Configuration as code | Provides diffs, reviews, versioning, and redeployability | Does not automatically cover manual changes, runtime data, or external dependencies |
| Deployment file and artifact backup | Restores listeners, services, plugins, scripts, and node configuration | Does not replace configuration backups stored in the database |
| VM or server image backup | Supports rebuilding an underlying platform environment | Does not by itself prove application consistency or post-recovery key usability |

For each component, choose a mechanism supported by both the product and the storage backend. Do not simply copy database files while they are being written and treat the result as a consistent snapshot.

If the solution requires pausing changes or stopping services for backup, include that downtime window in the operational plan. If online snapshots are supported, monitor completion status and snapshot consistency conditions.

### 4.1. HA and replication do not replace point-in-time backups

HA keeps the service running when a component fails. Replication can propagate changes to another system. If a policy is deleted or an overly broad permission is created and replicated, the standby system may receive the exact same change.

Point-in-time backups provide the ability to return to a state prior to a change. However, rolling back to an older state can also restore a permission that had been revoked. Therefore, rollback capability must be paired with reconciliation of security changes that occurred after the backup timestamp.

### 4.2. Git should only contain appropriate configuration

Configuration as code is useful for roles, policies, deployment parameters, and reviewed change history. However, a private repository is not automatically an authorized place to store every export.

Before committing data to Git, examine:

- Are there passwords, tokens, private keys, or credentials embedded in URLs?
- Is the list of privileged accounts and topology exposed?
- Can the system be fully recovered from code, or are there unrecorded manual changes?
- Are dependencies and artifacts of the exact required version still retrievable?
- Does the repository reside in the same administrative domain that could fail alongside PAM?

Committed secrets can remain in history even after being deleted in a subsequent commit. The backup process must not create an unintended storage path for secrets.

## 5. Defining RPO, RTO, and configuration backup schedules

**RPO — Recovery Point Objective** is the objective for acceptable data loss measured over time. For PAM configuration, one must consider the volume of configuration changes that may need to be reapplied after recovery.

**RTO — Recovery Time Objective** is the objective for the time required to restore a defined level of service. For PAM, "service" must include minimum security controls, not merely a running process state.

Numbers must derive from organizational needs. Illustrative example:

~~~text
Internal objectives:
- Configuration RPO: 15 minutes.
- RTO for controlled administrative access: 120 minutes.
- Valid backup mandatory before major changes.
- Emergency permission changes recorded in an independent recovery log.
~~~

This is an exercise assumption, not a mandatory standard for PAM.

### 5.1. Measure against accessible, valid backups

Suppose:

~~~text
02:00  Most recent backup completed and verified.
02:15  JIT policy modified.
02:25  Privileges of an administrative account revoked.
02:30  Incident renders the current configuration unusable.
~~~

If only the valid 02:00 backup remains, the window of unpreserved data up to the incident is 30 minutes. A schedule that "runs every 15 minutes" does not prove RPO compliance if subsequent jobs fail or the resulting backup cannot be decrypted.

After restoring the 02:00 backup, the recovery team must also review the 02:15 change and especially the 02:25 privilege revocation. An intact backup that predates a revocation decision can still create unauthorized access.

In a full site-loss scenario, count only backups that remain accessible in the recovery domain. A newer backup residing solely inside the lost region does not help meet the objective for that scenario.

### 5.2. Combining periodic schedules with change events

A backup schedule may include:

- Periodic runs to bound the configuration loss window.
- Pre-change backups before major modifications to establish a restore point.
- Post-acceptance backups after changes are verified to establish a new baseline.
- Backups after sensitive changes according to internal procedures.
- Post-upgrade backups to record a configuration set compatible with the new version.

Pre-change and post-change points must be retained for the required duration. If a new backup overwrites the last known good copy immediately after a misconfiguration, recoverability degrades.

It is not always necessary to run a full export after every minor operation. Snapshots, change logs, and configuration as code can be combined, provided the recovery chain is proven to re-establish the desired state.

## 6. Designing a verifiable backup set

A **backup set** consists of the artifacts and metadata needed to use them as a single recovery unit. If a backup has multiple parts, mark the set complete only after all required parts have finished and passed checks.

Illustrative logical layout:

~~~text
backup-set/
  inventory.yml
  platform-configuration.enc
  policy-export.enc
  deployment-configuration.enc
  artifact-catalog.enc
  verification-report.enc

Evidence store with separated modification rights:
  authenticated manifest
  checksums of encrypted artifacts
  test results
  approval and operation history

Separate key management mechanism:
  key references
  key usage permissions
  incident access procedure
~~~

This layout is an illustrative model, not the filenames or import format of a specific product.

The inventory itself may contain sensitive data. Expose only fields strictly necessary for initial lookup and verification. Read access to the manifest should not inadvertently disclose privileged account names, internal hostnames, or administrative group structures.

### 6.1. Fields to record in the inventory

~~~yaml
backup_set:
  id: pam-config-example-20261126-020000
  source_environment: production-example
  scope: configuration
  captured_at_utc: "2026-11-26T02:00:00Z"
  completed_at_utc: "2026-11-26T02:04:00Z"
  application_version: "example-version"
  configuration_revision: "approved-revision-example"
  export_method: "vendor-supported-method"
  consistency_basis: "documented-consistency-procedure"
  change_record: "CHANGE-EXAMPLE"
  required_components:
    - platform_configuration
    - access_policy
    - identity_mapping
    - connector_configuration
    - deployment_configuration
  artifact_catalog_ref: "protected-artifact-catalog"
  encryption_key_ref: "approved-recovery-key-reference"
  integrity_record_ref: "protected-integrity-record"
  restore_procedure_ref: "approved-runbook-revision"
  exclusions:
    - "session-recordings: managed by a separate backup plan"
    - "secret-values: managed by a separate recovery plan"
  state: complete
~~~

This is a design template. Values containing `example` must be replaced with real values in a deployed system; do not use a template as evidence of a successful backup.

Recording `scope: configuration` also does not turn a full database snapshot into "configuration only". The inventory must reflect actual contents, even when the backup mechanism captures data beyond the minimum scope.

### 6.2. Checksums, authenticity, and decryptability are three distinct checks

- **Checksums** detect whether content differs from a reference value.
- **Signatures or manifests protected by an appropriate authentication mechanism** establish origin and protect the reference value.
- **Decryption and recovery testing** indicates whether the data can be used under tested conditions.

If an attacker can modify both the artifact and the checksum file, matching values do not prove authenticity. The reference value must reside within a protection mechanism that an entity modifying the artifact cannot arbitrarily alter.

If a checksum is computed over ciphertext, a match only proves that the ciphertext has not changed relative to the reference copy. It does not prove that the key is still usable, that the inner data is valid, or that the configuration is fit for production use.

### 6.3. Keys must be managed across the backup lifecycle

A backup still within retention whose decryption key has been destroyed may no longer be usable. Conversely, a compromised key can compromise the confidentiality of multiple backup generations.

Clearly define who manages keys, who may use keys, and how key access is recovered. For keys that cannot be exported from an HSM or KMS, do not invent a requirement to "copy the key to a file"; use supported redundancy, retention, or recovery mechanisms.

Procedures must also test the scenario where operators cannot log in to primary PAM. Avoid circular dependencies: needing PAM to retrieve backup repository credentials, while needing a backup from the repository to restore PAM.

Solutions may include independent recovery identities, separately governed break-glass mechanisms, and documentation stored outside the failure domain. These permissions must still have owners, usage controls, and logging; emergency access must not become an unmonitored permanent administrative privilege.

## 7. Configuration backup creation procedure

The procedure below is an operational framework, not a universal command sequence for every product.

### Step 1 — Verify preconditions

Confirm the source system, version, export scope, change timestamp, and target repository. Verify key usability, storage capacity, connectivity, and the identity of the backup workload.

If any component is not yet supported for export or the export's impact on the system is unclear, record the gap before running. Do not mark "configuration complete" simply because the easy-to-fetch components succeeded.

### Step 2 — Establish a consistent state

Apply the product's supported mechanism: a consistent snapshot, export within a supported transaction, or an appropriate change-control window.

If multiple object sets must be exported sequentially, record revisions and check for intervening changes. When the relationship between parts cannot be proven, treat the backup set as incomplete.

Do not disable auditing or broaden system-wide permissions just to make the job run. Backup account permissions must be designed around actual mechanisms; in some solutions, snapshot export privileges allow retrieving extensive sensitive data and must not be underestimated simply because the permission is named "backup".

### Step 3 — Export data and record per-component results

For each component, record timestamp, completion status, artifact identifier, size, and revision if available. Store only necessary metadata; do not log secrets or export payloads in job logs.

An API returning a job acceptance ID is not proof that the export has completed. Monitor final status and confirm the artifact is retrievable.

### Step 4 — Protect artifacts and transfer to the target repository

Encrypt using an approved mechanism, protect transport, and limit plaintext lifetime in staging areas. If the tool must create temporary files, that area requires strict access controls and proper cleanup.

Verify the copy stored at the destination, not only the copy in staging. Uploading an empty file or the wrong artifact must still be detected.

### Step 5 — Verify integrity and completeness

Cross-check the component catalog, checksums, revisions, and consistency conditions. Store the manifest and evidence using the chosen authentication mechanism.

The completion condition can be expressed as:

~~~text
backup_set_complete =
    all_required_components_finished
    AND consistency_checks_passed
    AND destination_copy_verified
    AND integrity_evidence_recorded
    AND recovery_key_dependency_identified
~~~

This condition confirms that the backup set was created according to procedure. Recovery test results must be managed as supplementary evidence with their own timestamps and scopes.

### Step 6 — Publish status and handle failures

Update the latest valid backup pointer only after all mandatory conditions pass. A new set missing a component must not displace the previous known good backup from the recovery catalog.

Alerts must specify the failed part, the latest remaining valid backup, and the impact on RPO. Do not use a generic "backup failed" message if on-call staff cannot tell which usable backup currently remains.

## 8. Protecting backups against privilege abuse

PAM configuration can reveal administrative boundaries, high-privilege groups, connection topology, and account protection rules. Some exports also contain credentials or keys. Therefore, classify backups according to the actual data inside, not the "configuration" label.

Separate the following permissions where technology and process permit:

| Role | Responsibilities | Permissions to avoid bundling unnecessarily |
|---|---|---|
| Backup workload | Create and write artifacts on schedule | Deleting full history, shortening retention, granting restore rights to itself |
| Backup repository admin | Maintain storage, retention, and availability | Decrypting all backups |
| Key manager | Maintain key permissions and lifecycle | Modifying artifacts to conceal tampering |
| Recovery operator | Execute approved runbooks | Modifying policies and self-approving acceptance |
| Verifier / auditor | Inspect evidence and control test results | Using recovery privileges for routine daily operations |

This is a separation-of-duties model, not a mandate to create five separate accounts for every system. The key requirement is that a single compromised credential cannot easily modify PAM, delete recovery points, and alter evidence simultaneously.

Protection layers commonly considered include:

- Backups located in an administrative or failure domain independent from the source system.
- Immutability or deletion protection for the selected duration.
- Separate restrictions on read, download, decryption, and deletion rights where possible.
- Access and retention-change logs stored outside the scope writable by the backup workload.
- Change controls over schedules, keys, and backup destinations.
- Appropriate approvals for restore operations or destruction of critical backup generations.

Immutability does not automatically make a backup valid or clean. It can preserve an already compromised configuration. Multiple points in time and supporting evidence are still required to select a trustworthy state.

Retention periods must balance recovery needs, investigation, cost, and organizational data management policies. Do not retain all historical credentials indefinitely simply because storage capacity is available.

## 9. Testing configuration recovery in an isolated environment

Testing must answer two questions: can the configuration be re-imported, and does the imported configuration enforce the required controls?

A test environment that accidentally connects to production can cause real impact. For instance, a restored credential rotation connector could change production account passwords if schedules and network paths remain active.

Before starting components capable of producing side effects:

1. Build the environment using the supported version and recovery mechanism.
2. Block connections to real resources per prepared network policies.
3. Disable tasks with external impact using supported methods.
4. Use test IdPs, target accounts, SIEM/ITSM endpoints, and test connectors as appropriate.
5. Confirm that isolation modifications are documented and will not be mistaken for standard production configuration.

Tasks requiring special attention include rotation, reconciliation, entitlement provisioning or revocation, identity sync, notifications, cloud API calls, and replication.

### 9.1. Post-import verification matrix

| Check group | Representative test | Passing condition |
|---|---|---|
| Configuration identification | Compare revision, components, and expected object counts | Matches selected set; discrepancies explained |
| Identity and mapping | Log in with an authorized test identity | Receives expected roles and scopes |
| Access denial | Use an identity outside the group or scope | Denied per policy |
| JIT/JEA | Request temporary access and attempt an action outside the profile | Approval, expiration, and action limits work as designed |
| Approval | Test a request missing mandatory approval | Not executed in violation of policy |
| Privileged session | Open a test session through the gateway | Timeouts, conditions, and recording apply as designed |
| Log integration | Generate a test event | Evidence arrives at the test destination |
| Plugins/connectors | Load exact-version artifacts and test against mock resources | No missing artifacts and no production impact |
| Referenced credentials | Verify dependency provisioning method | No need to inject plaintext credentials into config to bypass errors |
| Recovery path | Attempt to access artifacts and keys with recovery identity | Does not depend entirely on the lost PAM instance |

Do not treat successful login by a full-privilege admin account as the sole proof. Denial and expiration tests routinely uncover mapping or policy defects that positive login tests miss.

If SIEM or a mandatory integration is unavailable, operate under an approved degraded mode. Do not drop logging requirements or shift all access to break-glass accounts merely to meet RTO.

### 9.2. Reconciling changes after the backup timestamp

Before placing an older configuration into production, check at least:

- Revoked permissions and accounts.
- Changes to administrative groups, mappings, and approvers.
- Changed certificates, trusts, or credentials.
- Removed connectors, endpoints, or resources.
- Account or system isolation decisions made during incident response.

The reconciliation source must be trustworthy and still accessible, such as independently protected change logs. Relying solely on data from the suspected compromised system is insufficient to certify the configuration as clean.

Distinguish between "re-establishing a historical state" and "authorizing that state for current use". Sensitive privileges may need to remain blocked until reconciliation is complete.

### 9.3. Evidence to retain after a drill

Records should capture the backup set, recovery environment version, operators, phase timings, passed or failed checks, and untested areas.

If configuration was only imported without testing connections to production resources, explicitly record that limitation. Do not extrapolate isolated test results into proof that the entire live operational workflow was verified.

After the drill, revoke temporary privileges, dispose of test data, clean up artifacts per policy, and confirm no background jobs remain that could affect live systems.

## 10. Scenario: complete backup but stale permissions

An organization has a valid configuration backup taken at 01:00. At 08:10, the security team revokes a contractor's access and updates the JIT approver group. At 09:00, a configuration change renders the PAM system unavailable.

The operations team can restore the 01:00 backup in 40 minutes, but putting it straight into service could re-enable the contractor's access.

Appropriate response:

1. Verify the 01:00 backup is the right set, intact, and compatible.
2. Restore under controlled network and background-task conditions.
3. Retrieve the 08:10 changes from a protected source.
4. Reapply the revocation and approver-group change per procedure.
5. Verify the contractor identity is denied and JIT requests route to the new group.
6. Record timestamps and verified controls before reopening the service.

If the team cannot prove the revocation holds, the recovery team must continue restricting access scope under the incident plan. "Import succeeded" is insufficient for acceptance.

This scenario highlights three design requirements: tying backup schedules to critical changes, keeping security decision logs accessible, and focusing tests on effective post-recovery permissions.

## 11. Common mistakes and how to recognize them

| Mistake | Symptom | Improvement |
|---|---|---|
| Copying only a single directory | Service runs but policies or mappings are missing | Inventory by object type and storage location |
| Treating API job acceptance as backup completion | Job ID exists but complete artifact is missing | Track final status and verify the copy at the destination |
| Keeping only the latest backup | Bad configuration overwrites the last good restore point | Retain generations by policy and change milestones |
| Losing backup and key together | Artifacts exist but cannot be decrypted | Design key dependencies for site-loss scenarios |
| Sharing a single admin privilege | One account can delete both source and backup history | Separate permissions and administrative domains appropriately |
| Not recording plugin versions | Import succeeds but connectors fail to run | Maintain an artifact catalog and exact-version provisioning |
| Export contains masked values | Recovery lacks required credentials | Define separate secret provisioning or recovery mechanisms |
| Testing only with full-privilege accounts | Broad permissions or faulty mappings go undetected | Add denial, scope, and expiration test cases |
| Failing to isolate background jobs | Drill changes production passwords or calls production APIs | Control egress and background jobs before startup |
| Ignoring revoked permissions | Old accounts regain access after restore | Reconcile changes made after the backup timestamp |
| Ignoring multi-day job failures | Frequent schedule masks overly stale valid backup | Monitor age of valid backups and RPO impact |

## 12. Design practice exercise

Suppose a PAM system consists of an admin portal, two session gateways, a credential vault, an IdP integration, a rotation connector, and an audit pipeline. The organization requires that post-recovery privileged access still pass through approval and generate policy-compliant evidence.

Design a configuration backup plan without using real production data:

1. Inventory each component's configuration; mark where secrets may reside.
2. Choose supported backup mechanisms and note items excluded from exports.
3. Propose RPO and RTO with rationale; distinguish import time from control acceptance time.
4. Describe how to access the backup repository and keys when primary PAM is down.
5. Provide an illustrative backup set with inventory, artifacts, and evidence.
6. Write at least one allowed access test, one denied access test, and one expired-grant test.
7. Describe how to prevent the rotation connector from affecting production during a drill.
8. Explain how to reconcile a privilege revoked after the backup timestamp.

The plan is satisfactory when it clearly specifies who does what, where data lives, which dependencies must be recovered, and what evidence supports conclusions. A list of tools or a cron schedule alone is insufficient.

## 13. Completion criteria for a PAM configuration backup plan

A plan is ready for deployment when it defines backup scope, consistency mechanisms, execution identity, storage repository, key management, schedule and retention, and clearly assigned recovery runbooks.

During operation, monitor the age of the latest accessible valid backup, component completeness, integrity check results, key dependency health, and age of the most recent recovery test. Each metric must link to an owner when thresholds are exceeded.

The value of PAM configuration backup lies in re-establishing verified privileged controls. A backup set should only be accepted for a specific recovery scope once operations prove the configuration is complete, securely accessible, and does not inadvertently restore revoked privileges.
