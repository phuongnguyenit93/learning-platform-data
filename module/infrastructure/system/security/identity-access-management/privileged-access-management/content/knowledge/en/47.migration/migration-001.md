# Legacy System Inventory Before PAM Migration

## 1. What Must an Inventory Answer?

In Privileged Access Management (PAM) migration, inventory is the process of identifying, reconciling, and preserving evidence about **privileged access paths that currently exist in the legacy system**. The outcome is not just a list of servers or the number of accounts already stored in a vault. It must show who or which workload can use which privileges, on which resources, through which credentials and connection paths, and under whose control.

A server already onboarded into PAM may still have shared local administrative accounts, SSH keys outside the vault, or an uncontrolled direct connection path. Conversely, a credential already managed by a vault may not be safe to rotate if dependent applications still use an old copy.

This lesson builds an inventory to support migration decisions: which objects can be migrated first, which objects require dependency clarification, and which objects must be blocked until an owner or recovery plan is in place. This is the step of collecting and verifying the current state; onboarding accounts into the vault, changing passwords, or revoking privileges are changes to be implemented in a later phase.

### Output Objectives

After completing the inventory, the migration team needs to be able to answer:

- What resources and privileged accounts exist within the agreed scope?
- Who is responsible for the business purpose, operations, and approval of each object?
- Which people, applications, and tasks are using that credential?
- Where do effective permissions and actual access paths differ from existing documentation?
- Which components, policies, and integration mechanisms is the legacy PAM system managing?
- What are the unknowns, who are they assigned to, and how do they affect the migration?

The inventory is a versioned artifact with a data cutoff date. Because infrastructure continues to change while migration is underway, a list without an update mechanism will quickly lose its value.

## 2. Inventory Unit: Access Relationships, Not Just Individual Objects

A privileged access path can be represented as follows:

```text
Person or workload
        |
        | permitted to use
        v
Account or role ---- has privileges on ----> Resource
        |
        | authenticates with
        v
Credential ---- stored/distributed by ----> Vault or legacy mechanism
        ^
        | retrieved and used by
        |
Consumer ---- connects via ----> Gateway / bastion / proxy / direct path
```

One account may have multiple credentials; one credential may be shared by multiple consumers. Relationships between objects are often more important than the total count of objects.

For example, the account `svc_backup_prod` may appear on eight servers. If these are eight distinct local accounts, each account has its own lifecycle. If this is one centralized identity granted privileges on eight servers, the identity has only one record but at least eight privilege relationships. Failing to distinguish the two cases will distort the rotation plan and blast-radius assessment.

### Minimum Object Groups

| Group | Content to Inventory | Decision Question |
|---|---|---|
| Target resources | Servers, network devices, databases, cloud platforms, clusters, management applications | Where are special privileges enforced? |
| Identities and accounts | Individual admins, shared accounts, service accounts, roles, workload identities, break-glass accounts | Which principal is granted or uses privileges? |
| Privileges and policies | Administrative groups, role bindings, sudo, database privileges, privilege activation policies | Which relationships produce effective permissions? |
| Credentials | Passwords, SSH keys, certificates, tokens, API keys, dynamic credential issuance mechanisms | How are credentials issued, held, and changed? |
| Consumers | Services, scheduled jobs, pipelines, agents, scripts, applications, operators | Who will be impacted when the way credentials are retrieved changes? |
| Access paths | Gateways, session proxies, bastions, VPNs, direct connections, out-of-band consoles | Can the planned PAM path be bypassed? |
| Legacy PAM control plane | Vaults, connectors, PAM admin accounts, service machine identities, certificates, integrations | Which management components does the migration depend on? |
| Evidence and operations | Logs, session records, tickets, runbooks, rotation history, backups, monitoring | What can prove the current state and enable recovery on failure? |

Not every secret is a privileged credential. Criteria for defining privilege must be clearly documented for each resource type, such as the ability to modify security configurations, manage users, access sensitive data, or execute administrative commands. These criteria help avoid both missing powerful workload identities and placing every application secret into the same risk group.

## 3. Locking Scope and Collection Principles

### 3.1. Scope Must Be Clearly Described

Before collecting data, define:

1. Environments: production, staging, development, disaster recovery, and lab environments if trust relationships exist.
2. Organizational units: company, subsidiary, tenant, subscription, cloud account, or administrative boundary.
3. Technologies: operating systems, databases, network devices, cloud, containers, and application platforms.
4. Identity types: internal users, vendors, emergency accounts, and non-human identities.
5. Existing PAM systems: legacy products, homegrown vaults, password managers, or manual processes.
6. Observation window and snapshot cutoff timestamp.
7. Exclusions omitted from this phase, the reason, and the owner accountable for the remaining risk.

A system excluded from the current migration wave can still remain in the inventory. For example, a device not yet supported by the new connector must be recorded as an exception with an owner, rather than deleted from the list to make the completion rate look better.

### 3.2. Record Metadata, Do Not Create a Second Secret Store

An inventory often contains sensitive information about infrastructure topology, powerful accounts, and access paths. Read access to the inventory must be restricted on a need-to-know basis; exports and shared copies must also be controlled.

For credentials, record the type, reference location, management state, and verification evidence. Do not include in the inventory:

- Plaintext passwords.
- Private keys or decryption keys.
- Directly usable tokens.
- Session recordings or logs containing unredacted credentials.
- Vault exports containing secrets merely to count records.

A field such as `credential_ref: legacy-vault://safe-ops/account-042` is an illustrative reference to a protected record, not the credential value. If the reference itself contains sensitive infrastructure information, it also requires access control.

For SSH keys or certificates, fingerprints can assist reconciliation without collecting private keys. However, a fingerprint only identifies key material; it does not by itself prove who is using the key or every place where the key is trusted.

### 3.3. Collecting Current State Does Not Mean Permission to Modify

Prioritize approved metadata sources and read mechanisms. If direct queries against target systems are needed, define the read account, scope, frequency, and impact in advance.

During the inventory step, do not automatically attempt bulk logins, password guessing, credential changes, rotation activation, or full network scans. Those operations can cause lockouts, affect load, or create changes outside the inventory objective.

A successful login test also only proves one authentication path at the time of testing. It does not prove that the account has all required privileges, that no other access paths exist, or that every consumer will tolerate rotation.

## 4. A Fit-for-Purpose Data Model for Migration

Do not cram everything into a very wide row named "server." Multiple tables or datasets with stable links can be used instead.

### 4.1. Core Datasets

| Dataset | Suggested Key | Important Fields |
|---|---|---|
| Asset | `asset_id` | Resource type, environment, source identifier, criticality, owner, operational state |
| Identity | `identity_id` | Identity type, domain or tenant, immutable identifier if available, owner, lifecycle state |
| Entitlement | `entitlement_id` | Identity, asset or resource scope, privilege, grant source, usage conditions |
| Credential | `credential_id` | Associated identity, credential type, security reference, rotation capability, verification date |
| Consumer | `consumer_id` | Application or job, owner, environment, run schedule, credential retrieval method, restart requirement |
| Dependency | `dependency_id` | Consumer, credential or identity, purpose, impact level, evidence |
| Access path | `path_id` | Entry point, intermediary component, target, protocol, session control, bypass path |
| Finding | `finding_id` | Gap, priority, assignee, due date, status, evidence link |

Use stable internal keys and store source identifiers alongside them. Display names, hostnames, and IP addresses can all change or collide across environments.

Do not merge two accounts just because they share the name `admin`. `admin` accounts on two independent devices may have different credentials and owners. Conversely, two spellings of the same centralized identity may need to be merged after reconciling source identifiers.

### 4.2. Provenance and Confidence Fields

Every important conclusion should include:

- `source_system`: the source providing the information.
- `observed_at`: the timestamp when the data was observed.
- `collected_at`: the timestamp when the export or query result was collected.
- `evidence_ref`: reference to evidence stored under access control.
- `verification_state`: unverified, reconciled, or conflicting.
- `verified_by` and `verified_at`: verifier and verification timestamp when available.
- `next_review_at`: timestamp when re-verification is needed if data may change.

Distinguish observation time from export retrieval time. A file received today may have been generated from a snapshot that is weeks old.

Confidence levels can be applied by internal convention, for example:

| Level | Illustrative Meaning | Usage |
|---|---|---|
| Unverified | Only self-reported or unreconciled documentation | Use as an investigation lead |
| Reconciled | Two independent sources agree, or target source matches owner confirmation | Use for migration design within the scope of evidence |
| Conflicting | Data sources disagree or an unexplained relationship is found | Open a finding and block decisions dependent on that information |

This is a project convention, not an absolute assurance scale. Two reports pulled from the same underlying source do not become two independent pieces of evidence simply because they were exported by two different tools.

### 4.3. Separate Current State from Desired State

The inventory must reflect what currently exists. Targets such as "allow JIT only" or "all sessions must go through the new gateway" should be recorded in separate target-design fields.

For example:

```yaml
current_state:
  access_mode: shared_local_admin
  credential_management: manual
  session_recording: not_verified
target_state:
  proposed_access_mode: named_identity_with_controlled_elevation
migration_state:
  readiness: blocked
  blocker_ref: FIND-017
```

If `access_mode: JIT` is recorded prematurely because that is the migration goal, operations teams may mistakenly assume standing privileges have already been removed.

## 5. Data Sources and Reconciliation Methods

No single source is ever complete. Each source reflects part of the current state and has its own limitations.

| Source | Useful Information | Limitations to Check |
|---|---|---|
| CMDB or asset catalog | Owner, environment, criticality, lifecycle | May miss new assets, out-of-process assets, or changed owners |
| Directory and identity provider | Identities, groups, roles, memberships | Group membership does not fully describe privileges on target systems |
| Configuration and metadata on targets | Local accounts, privileges, authentication policies, trusted keys | Requires appropriate read access; snapshots do not reflect subsequent changes |
| Legacy vault or PAM | Onboarded accounts, safes, policies, connectors, rotation | Does not fully reflect credentials outside management scope |
| Authentication and session logs | Access paths, usage timestamps, source identities | Missing logs or short retention windows can skew conclusions |
| Schedulers, service managers, pipelines | Consumers, schedules, secret retrieval methods | Configurations may reference variables or other secret stores indirectly |
| Documentation and owner interviews | Procedures, emergency cases, hidden dependencies | Needs confirmation from technical sources or explicit unverified marking |
| Tickets and change history | Privilege grant purpose, exceptions, credential changes | A closed ticket does not guarantee target state changed accordingly |

### 5.1. Valuable Reconciliations

**CMDB vs. target systems:** Are there active resources missing from the CMDB? Are there resources marked decommissioned that still show access activity?

**Directory vs. target privileges:** Does an account no longer in a central admin group still retain local privileges, direct roles, or trusted SSH keys?

**Legacy PAM vs. target configuration:** Does an account recorded by the vault actually exist and have the expected state? Are there privileged accounts on the target not yet recorded in PAM?

**Credentials vs. consumers:** Which known consumers exist for each credential? Are there monthly or quarterly jobs not covered by the observation window?

**Intended access paths vs. logs:** Are there direct sessions from the management network, out-of-band consoles, or vendor accounts bypassing session recording?

### 5.2. Absence of Logs Does Not Mean Unused

An account with no logs over 30 days may be an emergency account, a quarter-end job, or an account used only in disaster recovery. It might also genuinely be no longer needed.

Classify it initially as "no usage observed within the specified window," then cross-check against job schedules, owners, and contingency functions. Do not automatically convert that conclusion into "safe to delete."

Similarly, an empty `last_rotation_at` field may be due to never being rotated, a platform not exporting the data, or history lost during an upgrade. Record the unknown and the missing source rather than substituting a guessed date.

## 6. Inventory Execution Process

### Step 1 — Define Criteria and Responsibilities

Agree on privilege criteria, object types, environment scope, and data structure. Assign owners for each collection source and each asset group.

Roles should be distinguished:

- Business owner is accountable for business need and business impact.
- Technical owner understands configuration, dependencies, and operations.
- Access approver decides who is permitted to use privileges.
- PAM team is responsible for the platform and control mechanisms.
- Inventory manager coordinates reconciliation and record quality.

One person may hold multiple roles in a small unit, but responsibilities must still be stated explicitly. Do not default to treating the PAM team as the business owner of every service account.

### Step 2 — Collect Baseline by Source

Collect metadata from approved sources. Record query scope, timestamps, snapshot identifiers, and evidence locations.

For example, a vault account export must state which safes were covered, whether archive safes were excluded, and whether records invisible to the collector were omitted.

When a source is inaccessible, log a finding with an owner and impact. Do not replace an uncollected area with a count of zero.

### Step 3 — Normalize and Merge Under Control

Standardize representations of environments, tenants, domains, credential types, and owners. Preserve original values or links to source data for traceability.

Merge principles:

1. Prioritize stable identifiers provided by the source system.
2. Use a scope-and-identifier combination when names may collide.
3. Record verified aliases.
4. Do not automatically merge conflicting records.
5. Distinguish record duplicates from credentials actually being shared.

Two records with the same fingerprint may indicate the same key is used in multiple places; deleting a duplicate record does not eliminate key-reuse risk on other resources.

### Step 4 — Map Privilege and Dependency Relationships

For each privileged identity, identify direct privileges and indirect privileges via groups, roles, or elevation mechanisms. Record resource scope, grant conditions, and access paths.

For each credential used by workloads, identify:

- Specific consumer and owner.
- Where the consumer references or receives the credential.
- Run schedule and acceptable disruption window.
- Credential reload behavior: dynamic pickup, reload, or restart.
- Known copies or caches.
- Testability after changes.
- Who can authorize rollback or service stop.

If the number of consumers for a credential is unknown, record `dependency_state: incomplete`. Do not treat the current list as proven complete.

### Step 5 — Reconcile with Owners and Technical Sources

Send relevant record sets to owners to confirm accountability, purpose, and dependencies. When owner information differs from technical data, preserve both traces and open a finding.

For example, an owner states a backup script was retired, yet logs still show the service account authenticating nightly. Email confirmation alone is insufficient to dismiss that signal. The active consumer must be located or the log source explained.

### Step 6 — Classify Readiness and Risk

After reconciliation, assign readiness status according to agreed criteria. A record may be complete in inventory terms yet still not ready for migration because the new connector has not been tested.

Assessment dimensions should be kept separate:

- Inventory completeness.
- Current-state risk level.
- Dependency complexity.
- Technical readiness for migration.
- Operational and approval readiness.

Collapsing these dimensions into a single "green" label loses critical information. A high-risk account may need early handling, yet may also require a dedicated migration wave due to high impact.

### Step 7 — Lock Version and Track Deltas

Lock the snapshot with an explicit timestamp, storing open findings and their assignees. Between inventory cutoff and cutover, continue tracking new or changed accounts, privileges, credentials, and consumers.

Immediately prior to migrating a wave, re-verify the records belonging to that wave. The re-verification interval depends on the rate of change and risk of the environment; no single day count fits every system.

## 7. Areas Commonly Missed in Legacy Systems

### 7.1. Local Accounts and Indirect Privileges

Administrative groups in a directory are only part of actual privileges. Local accounts, membership on target hosts, nested groups, direct roles, and privilege-elevation mechanisms must also be inventoried.

For Unix-like systems, account names and UIDs must be understood within their host or respective identity source scope. A user granted `sudo` through multiple rules may hold effective privileges broader than the role label in a catalog.

For databases and applications, administrative privileges may arise from ownership, inherited roles, or privilege-granting capabilities. Do not infer privilege levels solely from role names such as `readonly` or `operator`.

### 7.2. Workload Credentials

A service account may be used in services, scheduled tasks, agents, pipelines, configuration files, environment variables, or an intermediate secret store. Consumer relationships must be searched rather than merely searching for the account-name string in a single configuration repository.

If multiple applications share one credential, migration must identify the entire dependency group. Moving one application to a new secret-retrieval mechanism does not make the remaining consumers ready for rotation.

For dynamic credentials or workload identities without long-lived passwords, still inventory the issuing source, trust policy, granted privileges, lifetime, renewal mechanism, and activity visibility.

### 7.3. SSH Keys, Certificates, and Tokens

For SSH, the necessary relationship to know is which public keys are trusted where, who holds or uses the corresponding private key, and whether alternative key distribution paths exist. A private key may be shared out of band, so the original creator is not necessarily the only current consumer.

For certificates, record issuer, mapped subject or identity, usage scope, expiration timestamp, renewal owner, and relevant trust stores. Private keys do not need to be collected to complete metadata inventory.

For API keys and tokens, record issuer, scope, audience if applicable, lifetime, revocation mechanism, and consumers. Changing an account's password does not automatically invalidate previously issued tokens, tickets, or sessions.

### 7.4. The Legacy PAM Platform Itself

The PAM control plane typically holds strong privileges to many other systems. Inventory must cover:

- PAM administrative accounts and their authentication mechanisms.
- Connector or agent identities.
- Credential issuance, verification, and rotation mechanisms.
- Gateways, session proxies, and network paths between components.
- Integrations with directories, IdPs, MFA, ticketing, and logging systems.
- Certificates, trust stores, time sources, and name resolution.
- Backups, recovery documentation, and personnel authorized to trigger recovery.
- Approval policies, access durations, exceptions, and job schedules.
- Session recording storage locations, actual retention periods, and evidence retrieval methods.

Do not assume every secret, key, or session record can be exported from the legacy system. Verified capabilities and technical limitations must be documented. A mechanism using non-exportable keys may require issuing new credentials or redesigning trust rather than copying as-is.

### 7.5. Break-Glass and Vendor Access

Emergency accounts may be used infrequently yet are critical for recovery. Identify accountable owners, activation conditions, how credentials are retrieved when the IdP or PAM fails, usage logging, and post-activation handling procedures.

Vendors may have individual accounts, shared accounts, or connections via remote tools. Record duration, scope, internal sponsor, and access paths. Do not treat an expired contract as proof that target privileges have been revoked.

## 8. Inventory Example: Backup Credential in a Legacy Environment

Suppose an organization is migrating from a legacy vault to a new PAM. The initial catalog records account `svc_backup_prod` in the vault and one central backup server. During reconciliation, the team discovers a reporting job also uses this account.

The following illustrative data contains metadata only:

```yaml
inventory_snapshot:
  id: INV-PAM-WAVE-01
  scope: production-backup
  snapshot_at: "2026-11-01T09:00:00+07:00"

identity:
  id: ID-042
  source_id: legacy-directory/account-042
  display_name: svc_backup_prod
  type: service_account
  business_owner: backup-service-owner
  technical_owner: backup-operations
  verification_state: reconciled

credential:
  id: CRED-042-A
  identity_id: ID-042
  type: password
  credential_ref: legacy-vault://safe-backup/account-042
  management_state: vaulted
  rotation_state: manual
  dependency_state: incomplete
  secret_value_collected: false

dependencies:
  - id: DEP-101
    consumer_id: backup-job-nightly
    credential_id: CRED-042-A
    schedule: nightly
    reload_behavior: requires_service_restart
    verification_state: reconciled
    evidence_ref: evidence://INV-PAM-WAVE-01/DEP-101
  - id: DEP-102
    consumer_id: report-job-monthly
    credential_id: CRED-042-A
    schedule: monthly
    reload_behavior: unknown
    verification_state: needs_owner_confirmation
    evidence_ref: evidence://INV-PAM-WAVE-01/DEP-102

access_path:
  id: PATH-019
  source: backup-network
  target_scope: backup-targets-prod
  mediation: direct
  session_visibility: not_verified

findings:
  - id: FIND-017
    subject: CRED-042-A
    issue: monthly_consumer_reload_behavior_unknown
    owner: reporting-operations
    state: open
    migration_effect: blocks_credential_rotation
  - id: FIND-018
    subject: PATH-019
    issue: direct_access_path_requires_target_design_decision
    owner: pam-migration-design
    state: open
    migration_effect: requires_access_path_review

migration:
  readiness: blocked
  blocker_refs:
    - FIND-017
  proposed_wave: wave-02-after-dependency-validation
```

The labels and states in the example are an illustrative project schema, not configuration syntax for a PAM product.

### How to Read the Result

The account is already in the vault, but that only confirms part of credential management state. It is not yet eligible for automated rotation because one consumer still lacks a confirmed mechanism for loading new credentials.

The team did not need to read the password to uncover this blocker. Metadata from the scheduler, configuration references, and owner confirmation were sufficient to establish the finding.

The direct connection path requires a dedicated design decision. For workloads, the same session proxy mechanism used for human interactive access does not necessarily apply. Controls suited to the protocol, consumer, and observability must be chosen; the inventory provides evidence for that decision.

The next step is to locate the monthly job owner, determine the reload mechanism, build tests in an appropriate environment, and complete the consumer list. Do not change credentials or disable the account while resolving the inventory.

## 9. From Inventory to Migration Decisions

### 9.1. An Illustrative Readiness Criteria Set

| Criterion | Sufficient in Inventory Terms | Insufficient Example |
|---|---|---|
| Identification | Asset and identity clearly distinguished within the right scope | Two accounts with the same name not yet determined to be the same identity |
| Ownership | Owner capable of confirming and coordinating resolution | Owner is the name of a disbanded team |
| Privileges | Relevant privileges recorded with grant source and evidence | Only account name known; target privileges unknown |
| Consumers | In-scope dependencies confirmed or handled explicitly as exceptions | Shared account with unknown jobs remaining |
| Credentials | Type, reference location, and management constraints known | Unclear how rotation or re-issuance can occur |
| Access paths | Entry points and uncontrolled paths identified | Only gateway surveyed; direct paths not examined |
| Operations | Tester, success criteria, and recovery contact identified | No owner accountable when application fails |
| Freshness | Records re-verified according to wave requirements | Stale snapshot with many unreconciled changes |

These criteria only confirm that data is sufficient for planning. Cutover still requires corresponding design, testing, approval, and change processes.

### 9.2. Risk Is Not Based Solely on Privilege Level

Prioritize inventory resolution based on a combination of factors:

- Impact if the credential is abused.
- Reachability from less-controlled zones.
- Number of people or workloads sharing the credential.
- Visibility and attribution to actual users.
- Number and complexity of dependencies.
- Ability to rotate, revoke, and recover.
- Business criticality and disruption tolerance.
- Number of data gaps still affecting decisions.

Do not pick only easy-to-migrate accounts and claim most risk has been reduced. Report both the count processed and the high-risk objects still remaining outside waves.

## 10. Measuring Completion Without Hiding Unknowns

An inventory metric must state the measured object, denominator, timestamp, and criteria counted as complete.

For example, within the discovered scope at snapshot time:

```text
120 privileged identities discovered
 96 identities have confirmed owners
 84 identities have reconciled privileges
 72 identities have completed owner, privileges, and dependencies per project criteria
```

Then:

- Owner-confirmed rate: `96 / 120 = 80%`.
- Privilege-reconciled rate: `84 / 120 = 70%`.
- Full inventory-criteria completion rate: `72 / 120 = 60%`.

Do not infer that the 72 identities are the intersection of the first two groups without checking record-level data. The number 72 in the example is the result of an independent evaluation against the full criteria set.

All percentages above use **discovered identities** as the denominator, which does not prove all actual identities have been found. If a system area has not yet had data collected, report that scope gap separately.

A useful management dashboard should show simultaneously:

1. How many sources or scope areas have been collected successfully.
2. How many objects have been discovered.
3. How many objects have complete and reconciled data.
4. How many findings remain open, especially migration-blocking findings.
5. How many new changes since the snapshot have not yet been re-verified.

When more objects are discovered, the completion rate may drop even though inventory quality increases. That is a signal to explain via the denominator change, not a reason to exclude newly discovered objects from reports.

## 11. Common Mistakes and How to Handle Them

| Mistake | Consequence | Resolution |
|---|---|---|
| Using vault export as the entire inventory | Misses accounts and credentials outside the vault | Reconcile against targets, directories, consumers, and access paths |
| Merging by username or IP | Confuses identities and rotation scope | Use source identifiers, administrative scope, and stable internal keys |
| Collecting passwords to prove credentials exist | Creates additional secret-exposure locations | Use references and appropriate metadata evidence |
| Treating rarely used accounts as obsolete | Breaks periodic tasks or recovery capability | Cross-check schedules, owners, and contingency purposes |
| Recording future targets in current-state fields | Migration design built on false data | Separate current state, target state, and readiness |
| Treating owner claims as full confirmation | Hidden dependencies remain | Reconcile with technical evidence and record conflicts |
| Ignoring the legacy PAM platform | Missing connectors, trust, or recovery data at cutover | Inventory control plane and related integrations |
| Freezing the list once and using it for months | Misses changes during migration | Track deltas and re-verify per wave |
| Deleting duplicates without keeping relationships | Loses shared-credential visibility | Merge records with traceability, preserving full dependencies |
| Using one "done" percentage for all dimensions | Hides risks and scope gaps | Separate coverage, data quality, and readiness |

## 12. Practice on a Small Scope

Select an application with a service account and a group of target servers in an authorized survey environment. Do not collect secret values and do not make configuration changes.

### Tasks

1. Describe the scope, data sources, and criteria defining special privileges.
2. Create asset, identity, credential metadata, and consumer records.
3. Draw at least one access path along with privilege relationships.
4. Identify one point reconcilable between two different sources.
5. Record one unknown as a finding with an owner and impact.
6. Propose a readiness status with evidence-based reasoning.
7. Identify which changes need tracking after the snapshot.

### Scenario for Self-Checking Approach

A service account is in the vault and has no interactive logs for 45 days. The owner states the account is used for a month-end job, but the job configuration has not been located. The password was recorded as last rotated six months ago.

Appropriate conclusions at inventory time are:

- The account has been discovered and has a management reference in the vault.
- There is insufficient evidence to confirm consumers and actual usage history.
- It cannot yet be inferred from the lack of interactive logs that the account is unnecessary.
- Workload log sources, schedulers, retention scope, and technical confirmation from the owner must be checked.
- Rotation readiness must reflect unknown dependencies; do not change the password just to test which application breaks.

The practice result meets requirements when someone else can trace from conclusions back to evidence sources, identify unknowns, and understand what must be resolved before migration.

## 13. Inventory Deliverables

Deliverables should contain the following components, under appropriate access control:

- Scope and criteria defining privilege.
- Versioned snapshot with cutoff timestamp and source identifiers.
- Datasets and relationships for assets, identities, privileges, credentials, and consumers.
- List of access paths and unverified items.
- Ownership confirmations and open conflicts.
- Findings with priority, owner, due date, and migration impact.
- Readiness classification with applied criteria.
- Post-snapshot change list and update process.
- References to evidence, without credential values.

The value of an inventory lies in its ability to support well-grounded decisions. A small, properly scoped list that clearly indicates gaps is more useful than a large list containing unverified conclusions. Only when relationships and unknowns are fully understood does the migration team have a solid basis to select waves, design controls, and safely test the PAM transition.
