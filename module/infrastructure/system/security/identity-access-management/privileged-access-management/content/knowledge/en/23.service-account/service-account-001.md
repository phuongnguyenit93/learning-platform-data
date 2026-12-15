# Service account inventory

A Privileged Access Management (PAM) program cannot adequately control elevated privileges if it only tracks human administrator accounts. Many critical tasks run under the identities of applications, background services, deployment pipelines, or scheduled jobs. Those identities can read sensitive data, modify configurations, or access multiple systems over long periods while rarely appearing in employee provisioning workflows.

**Service account inventory** is a verifiable catalog of service accounts and their relationships with workloads, owners, access permissions, authentication methods, and operational lifecycles. The goal is not to collect the longest possible list of usernames. The goal is to answer: what work does this account represent, who is accountable for it, where is it used, what can it impact, and how must it be handled during an incident.

Within the scope of this lesson, a service account is an identity used by software or a task to perform work, rather than directly representing an interacting human. This is an inventory convention; specific object names and authentication mechanisms may vary across operating systems, databases, container platforms, and cloud services.

## 1. Learning objectives

After this lesson, you can:

- Distinguish a service account from a workload, credential, role, and owner.
- Identify the groups of machine identities that need to be inventoried in a PAM program.
- Design an inventory record with sufficient information for decision-making and operations.
- Consolidate data from multiple sources without mistakenly merging accounts or losing dependency relationships.
- Detect accounts with unclear ownership, overly broad permissions, shared credentials, and incomplete control coverage.
- Use the inventory as input for least privilege, vaulting, credential rotation, short-lived access, and incident response.

The practical output of this lesson is a reconcilable service account catalog, accompanied by an exception list and prioritized actions. This is the foundation for subsequent control steps, not yet proof that all accounts are adequately protected.

## 2. Why inventory must precede controls

Suppose an organization enables automatic password rotation for the `svc_payment_batch` account. In the existing catalog, this account is only linked to a payment processing job. In reality, the same credential is also used in a reconciliation service and a legacy report scheduling job.

After the password changes:

1. The payment job retrieves the new password from the managed store.
2. The reconciliation service continues using the old password and starts failing.
3. The report schedule only runs at month-end, so its failure does not surface immediately.
4. Operations restores the old password to rescue the service, invalidating the newly deployed control.

The root mistake does not lie in the password change operation. The mistake lies in lacking the relationships between the account, its credentials, and the consumers using that credential.

A sufficiently good inventory helps answer concrete decisions:

| Decision | Information the inventory must provide |
| --- | --- |
| Onboard account to vault | Owner, which credentials need management, which consumers fetch credentials, migration approach |
| Reduce privileges | Actual job/function, target resources, effective permissions, evidence of need |
| Rotate credentials | All known consumers, credential reload mechanism, run schedule, change window |
| Migrate to short-lived identity | How the workload can obtain identity, issuer, trust boundaries |
| Handle exposure/leakage | Blast radius, access paths, owner contact, revocation and recovery procedures |
| Decommission | Checked dependencies, evidence of no remaining need, disabling and monitoring plan |

For machine identities, appropriate evidence must be recorded, such as authentication events, secret usage, token issuance, and administrative operations. Not every service account creates an interactive session that can be screen-recorded; session recording availability should not be used as the sole criterion to evaluate PAM coverage.

## 3. Entities commonly confused with one another

### 3.1. Identity is not credential

An identity is the entity a system recognizes and grants permissions to. A credential is the means or proof used during authentication.

An account can simultaneously have a password, a registered public key, and multiple valid credentials during a transition period. Conversely, a credential copied to multiple places does not become multiple distinct identities.

Example:

~~~text
Identity:
  directory-prod / object-7f3a

Known credentials:
  password-ref-01
  public-key-fingerprint-02

Consumers:
  payment-worker
  reconciliation-job
~~~

The inventory must preserve these relationships. If you only have columns for “account name” and “password changed”, you do not know which credentials remain valid or who is still using them.

Do not store passwords, private keys, tokens, recovery codes, or secret values in the inventory. Only store references to an authorized management store, credential types, and necessary metadata. Even secret paths or workload names can be sensitive; the inventory must be protected as critical operational data.

### 3.2. Identity is not workload

A workload is an application, process, job, or service performing work. An account is the identity the workload uses when accessing a resource or running within a security domain.

One workload may use multiple identities: an identity to run the process, a database account, and an identity to call an API. One identity may also be shared by multiple workloads. Therefore, this relationship is often not one-to-one.

Both directions must be inventoried:

- From account: which workloads are using the account?
- From workload: which identities is the workload using to run and access other systems?

The second direction helps uncover gaps that exporting an account list cannot reveal, such as a job configured to use an engineer's personal credential.

### 3.3. A role is not always an account

A role may be a set of permissions, or an entity that can be assumed to receive temporary permissions, depending on the platform. You should not automatically count every role as an independent service account.

Explicitly record:

- Which source identities are allowed to use the role.
- Conditions or trust relationships permitting usage.
- Scope of resources the role can affect.
- Evidence of role assumption and permission usage.

When a workload uses short-lived tokens, the inventory typically manages the workload identity, trust configuration, and granted permissions. There is no need to create a persistent account record for each token or each execution run.

### 3.4. Owner is not the account that owns a file

“Owner” in the inventory is the party accountable for justifying the need, approving changes, and handling the account lifecycle. This is not the operating system file owner concept.

At a minimum, distinguish:

- **Business or service owner:** confirms which process the account serves and whether it is still needed.
- **Technical owner:** knows the configuration, consumers, deployment, and recovery.
- **Control operator:** manages the vault, rotation mechanism, or identity platform.

One team may cover multiple roles in a small organization, but responsibilities still need to be clearly documented. The account creator does not automatically become the long-term owner. A team name alone is also insufficient without a contact channel and an accountability mechanism.

## 4. Inventory scope

Scope must follow how identities are used, not just naming conventions like `svc_`. A name is a discovery signal, not complete proof.

Groups that typically need to be examined:

| Group | Examples | Inventory questions |
| --- | --- | --- |
| OS or directory service accounts | Identities running background services, scheduled tasks | Which hosts do they run on, who deploys them, can they log in interactively? |
| Application and database accounts | Data connection accounts, integration accounts | Which applications use them, which schemas or data can they act on? |
| Platform workload identities | Identities for containers, VMs, processing tasks | Which workloads have the identity attached, where are the permission boundaries? |
| Automation identities | Deployment bots, backup jobs, pipelines | Which environments can they modify, through which path are credentials distributed? |
| External service integration accounts | Bots or clients connecting to other systems | Which party owns them, which API scopes are permitted, how are they revoked? |
| Misused accounts | Personal accounts embedded in a job | Who is responsible for migrating them and what is the impact when staff change? |

Not every service account has elevated privileges. However, you should start from the machine identity population within the chosen scope and then classify privilege levels. If you only search the “Administrators” group, you may miss read-only accounts that can read highly sensitive data, or deployment accounts that can modify code that will run under higher privileges.

Scope must also document boundaries: which systems have been surveyed, which systems lack data sources, and which account types are currently excluded from the inventory cycle. Do not turn “not yet observed” into “does not exist”.

## 5. Minimum data model

A flat table may suffice when starting out, but entities and relationships should be kept clear. As scale grows, they can be split into multiple tables or linked objects.

~~~mermaid
flowchart LR
    O["Accountable team"] -->|manages| I["Service identity"]
    W["Workload / job"] -->|uses| I
    I -->|authenticates with| C["Credential reference"]
    I -->|is granted| G["Permissions / trust relationship"]
    G -->|acts on| R["Target resource"]
    E["Sources and evidence"] -->|confirms| I
    E -->|confirms| W
    E -->|confirms| G
~~~

### 5.1. Key fields

| Field group | Content to include | Rationale |
| --- | --- | --- |
| Identification | Internal ID, platform, domain or tenant, native ID, display name | Avoid mistakenly merging accounts with duplicate names |
| Purpose | Job/function description, associated service, environment | Distinguish legitimate need from unclear-purpose accounts |
| Accountability | Service owner, technical owner, contact channel, last confirmation | Ensure an accountable party exists for changes or incidents |
| Consumers | Workload, deployment location, instances or deployment patterns, schedule | Identify dependencies and change blast radius |
| Permissions | Granted permissions, verified effective permissions, resources, privilege escalation paths | Assess actual impact |
| Authentication | Credential type, management location, reference, expiration or management cycle if any | Prepare rotation, revocation, and migration |
| Activity | Last observed use, log source, coverage window, latency | Correctly interpret active vs. unobserved usage signals |
| Lifecycle | Creation date if known, operational state, review due date, retirement plan | Prevent identities from persisting indefinitely |
| Controls | Vault, monitoring, short-lived policy, time-bound exceptions | Distinguish known accounts from protected accounts |
| Evidence | Source, collection timestamp, method, confidence, conflicts | Enable auditing and reproducibility of decisions |

It is not mandatory to know every value on initial entry. Unknown values must be recorded transparently and assigned an owner to resolve, rather than filling in speculative data to make reports look complete.

### 5.2. Identifier key

A practical key can be constructed from:

~~~text
platform + authority_scope + native_object_id
~~~

Where:

- `platform` distinguishes the platform or system.
- `authority_scope` is the identity management domain, such as a directory, tenant, or local host.
- `native_object_id` is the stable object identifier provided by the source, if available.

For example, two hosts may both have a local account named `backup`, but they are two distinct objects. An account that is deleted and recreated with the same name should also not be implicitly linked to the old object's history.

If a system does not provide a stable ID, document the substitute key, its limitations, and linking evidence. Do not use display name as a unique key without recording this risk.

### 5.3. Avoid collapsing all states into one column

The following questions are independent of one another:

- Is the account still enabled?
- Has the owner confirmed it?
- Is the inventory data complete?
- Is there a vault or corresponding management mechanism?
- Is the credential still valid?
- Is the account pending decommissioning or only temporarily paused?

An account may be active and owner-confirmed, yet not onboarded to credential management. A disabled account still needs its history retained for investigations and proving the decommissioning process.

If there is only a `status: done` column, readers cannot tell what has actually been completed.

## 6. Example inventory record

The example below is illustrative data containing no secrets. Field names are a reference design, not a mandatory schema of any PAM product.

~~~yaml
inventory_id: sai-0042

identity:
  platform: example-directory
  authority_scope: directory-prod
  native_object_id: object-7f3a
  display_name: svc_invoice_export
  identity_type: service_account
  environment: production
  enabled: true

purpose:
  service: invoice-export
  description: Export finalized invoice data to the accounting system

ownership:
  service_owner_team: finance-platform
  technical_owner_team: finance-runtime
  contact_ref: team-directory/finance-runtime
  owner_confirmation: confirmed
  last_confirmed_at: "2026-11-20"

consumers:
  - workload_id: invoice-export-nightly
    deployment_scope: production-batch
    schedule: Daily after data finalization
    dependency_evidence_ref: deployment-record/export-nightly
  - workload_id: invoice-export-retry
    deployment_scope: production-batch
    schedule: On-demand recovery for failed jobs
    dependency_evidence_ref: runbook/export-retry

access:
  privileged: true
  privilege_reason: Can execute financial dataset export procedure
  target_refs:
    - database/finance-prod
  verified_effective_scope:
    - Execute approved data export procedure
    - Write to export process exchange directory
  interactive_use: prohibited_by_policy
  effective_access_verified_at: "2026-11-21"

authentication:
  method: password
  credential_refs:
    - credential-metadata/cred-017
  secret_location_ref: vault-reference/finance/invoice-export
  consumer_refresh_method: Reload configuration via managed deployment workflow

activity:
  last_observed_at: "2026-11-25T18:05:00Z"
  evidence_window_start: "2026-10-01T00:00:00Z"
  evidence_window_end: "2026-11-25T23:59:59Z"
  source_ref: evidence/authentication-summary-017
  coverage_note: Primary target logs present; retry job still needs reconciliation

controls:
  credential_management: managed
  rotation_readiness: dependency_validation_pending
  monitoring: authentication_and_export_job_events
  exception_ref: none

lifecycle:
  operational_state: active
  inventory_state: needs_dependency_confirmation
  review_due_at: "2026-12-20"

provenance:
  - source: directory-export
    collected_at: "2026-11-25T08:00:00Z"
  - source: workload-config-review
    collected_at: "2026-11-25T09:00:00Z"
~~~

Three points stand out in this record:

1. The account has credential management in place, but is not yet ready for rotation across all consumers. The two states must not be conflated.
2. Policy prohibiting interactive use does not by itself prove the platform blocks all interactive login paths. Configuration inspection and appropriate testing evidence are needed.
3. Logs show activity on one target, but have not yet fully confirmed the retry job. The record preserves that gap for follow-up.

## 7. Inventory building workflow

### 7.1. Define scope and accountable parties

Start with a verifiable scope, such as the production workloads of a service and the systems they access. Document the environment, systems, operations teams, and snapshot timestamp.

Agree on definitions upfront:

- What qualifies as a service account within inventory scope.
- What qualifies as elevated privilege for each resource type.
- What constitutes a confirmed owner.
- What data suffices to mark “known consumers”.
- How exceptions must have an assigned owner and review deadline.

Without these definitions, teams may use the same terms while reporting different objects.

### 7.2. Collect from complementary sources

| Source | What it reveals | Limitations |
| --- | --- | --- |
| Directory or platform account lists | Objects, status, attributes, groups | Does not prove which applications use them |
| Service, scheduler, and deployment configs | Identities declared for workloads | May be stale, undeployed, or overridden |
| Vault and secret distribution systems | Managed credentials, reference access history | Does not see unmanaged credentials |
| Authentication and resource logs | Observed activity and accessed targets | Limited by retention, quality, and coverage |
| Permission configs and trust relationships | Ability to access or assume privileges | Effective permissions may require aggregating multiple layers |
| Application catalog, IaC, and deployment records | Service links, environments, owning teams | Does not guarantee actual state matches declarations |
| Owner confirmation | Purpose, infrequent schedules, undocumented dependencies | May be incomplete or rely on memory |

Collect metadata with appropriate read permissions. You do not need to export credential values to know an account exists or which secret a workload references.

In particular, configuration search tools must never put secret values into logs, tickets, or inventory tables. If a credential is discovered exposed in configuration, create a remediation record under the incident process and store only a controlled reference.

### 7.3. Normalize and reconcile

After ingesting data:

1. Normalize environment, platform, and authority scope.
2. Link records by stable ID; retain old names as aliases when needed.
3. Separate consumer relationships from the identity record to avoid duplication or data loss.
4. Attach source and timestamp to critical information.
5. Record conflicts rather than rushing to pick a final state.

For example, the directory reports the account is disabled, yet logs show subsequent successful events. Check whether it is the exact same ID, log timestamps, collection timestamps, event types, and whether previously issued credentials or sessions could still be used. Do not automatically conclude the directory is wrong or the logs are wrong.

When determining permissions, record both direct permissions and relevant indirect grant paths such as groups, roles, trust relationships, or ability to modify other components. Do not treat a single group membership export as a complete description of effective permissions across all resources.

### 7.4. Confirm owners and consumers

Send owners an actionable set of questions:

- What function does the account serve?
- Which workloads are using it?
- Which environments and target resources are involved?
- Are there quarterly, year-end, or recovery-only jobs?
- How are credentials retrieved and reloaded?
- Who approves permission changes, rotation, and decommissioning?
- What evidence or documentation confirms the answers?

Owner confirmation of purpose does not mean all current permissions are justified. The consumer list provided by the owner must also be reconciled against configuration and observed activity.

For shared accounts, every known consumer and the party responsible for each relationship must be recorded. Do not write “used for multiple systems” and consider the inventory complete.

### 7.5. Classify and build an action list

Classify based on potential impact and control quality:

- Permissions that can alter systems, data, or other authorization mechanisms.
- Sensitivity and criticality of resources.
- Number of consumers and environments sharing the identity.
- Long-lived, widely copied, or unmanaged-location credentials.
- Interactive access capability or access from unexpected zones.
- Quality of ownership, logs, and dependency evidence.

Do not score solely on password length or days since last use. A disaster recovery account may show little activity yet have a massive blast radius.

Each issue should produce a clear action, such as “confirm consumers of the recovery job before date X” or “separate staging identity from production”, with an assigned action owner. “Need to improve security” is not an actionable item with verifiable acceptance criteria.

### 7.6. Maintain via events and periodic reconciliation

Inventory is not completed once and left static. Update it when:

- Identities are created, renamed, disabled, or deleted.
- Workloads, consumers, or target resources are added.
- Owners change or teams dissolve.
- Authentication mechanisms, credentials, or management stores change.
- Permissions, trust relationships, or access paths change.
- Incidents, configuration drift, or uninventoried accounts are discovered.

Combine event-driven updates with periodic reconciliation. Specific frequency must match risk level, rate of change, and system observability; no single interval fits every account.

## 8. Evaluating common risk signals

### 8.1. Unclear owner

Distinguish between:

- Owner information has not yet been collected.
- The team recorded in data has dissolved.
- The listed person denies responsibility.
- The account has no remaining business need after verification.

The first three cases are accountability gaps and are insufficient grounds to conclude the account can be deleted.

Assign an exception coordinator, a verification deadline, and appropriate interim controls. High-privilege accounts with unclear owners must be prioritized because rapid decisions are difficult during an incident.

### 8.2. No observed activity

Seeing no logins in 30 days does not prove an account is unused. Possible reasons:

- The job only runs at quarter-end.
- Logs only retain a partial time window.
- A protocol or target resource is not being collected.
- The application holds long-lived connections or uses already-issued tokens.
- The name in logs differs from the current alias.

Before proposing decommissioning, check business cycles, configurations, authoritative logs, and owner confirmation. A controlled disablement process with error monitoring and approved rollback capability can be used. Inventory by itself is not an instruction for mass deletion of low-activity accounts.

### 8.3. Multiple workloads sharing one account

Risks include large blast radius, difficulty assigning accountability, complex rotation, and permission accumulation to satisfy all consumers.

Remediation typically involves splitting identities by need, environment, and appropriate trust boundaries. However, splitting requires checking platform capabilities, deployment dependencies, and a migration plan. Do not create a new identity and assume the old credential is no longer used.

### 8.4. Production identity appearing in other environments

For example, a test job uses the same database account as production. Check both actual permissions and network access paths, credential distribution locations, and permissions to edit job configs.

An `environment: production` label in the catalog does not prevent a credential from being used elsewhere. Labels must be reconciled against deployment and activity evidence.

### 8.5. Vaulted, but not yet fully controlled

Having a copy of a credential in a vault does not guarantee:

- Every consumer retrieves the credential from the vault.
- No unmanaged copies of the credential remain.
- Other keys or credentials of the account have been inventoried.
- Rotation can proceed without disruption.
- Account permissions are minimized.
- Usage events are fully logged and reconciled.

Therefore, the inventory needs per-aspect control statuses and accompanying evidence, rather than just a “PAM: Yes” checkbox.

## 9. Turning inventory into a PAM control plan

### 9.1. Least privilege

Use legitimate purpose and activity to propose the necessary permission set. Compare against verified effective permissions, flag excesses, and plan testing with the owner.

Observed activity is only one source of evidence. A permission unused during the log window may still be needed for recovery or seasonal tasks. Explain and verify that need before deciding.

### 9.2. Credential management and rotation

The inventory provides the list of credentials, management stores, and consumers. From there, determine:

- Which credentials must be onboarded to management mechanisms.
- Which consumers need changes to how they fetch or refresh credentials.
- When two valid credentials can coexist during a transition period if the platform supports it.
- How to verify consumers can use the new credential.
- When to revoke the old credential and monitor for post-change errors.

Putting an account in the catalog is the discovery step. Confirming every consumer works after the change is part of the evidence of successful rotation.

### 9.3. Short-lived identities and permissions

When platforms and workloads support it, reduce reliance on long-lived credentials via mechanisms that obtain time-bound identities or permissions.

The inventory still needs to record the source identity, issuer, authorized recipients, trust conditions, and resource scope. Short-lived tokens do not fix overly broad trust relationships or workloads granted excessive permissions.

JIT and JEA can be applied according to system capabilities to limit duration or operational scope. Do not mechanically attach a human interactive approval workflow to every run of an automated service; design controls suited to operational requirements and control evidence.

### 9.4. Incident response

When a credential is suspected of compromise, the inventory should help quickly answer:

1. Which identity does the credential belong to, and what other authentication methods exist?
2. On which resources does the identity have permissions?
3. Which workloads and teams will be affected upon revocation?
4. How can scope be reduced, credentials replaced, or consumers paused?
5. Which logs and evidence must be preserved?

Revoking a credential does not mean all already-issued connections, tokens, or sessions terminate immediately on every platform. Runbooks must specify session termination, token revocation, or additional isolation where relevant.

## 10. Inventory quality metrics

Metrics must be accompanied by scope, timestamp, and definitions. A nice percentage on an incomplete dataset can create a false sense of control.

### 10.1. Confirmed owner rate

~~~text
Confirmed owner rate =
  In-scope identities with valid owner confirmation
  / Total discovered identities in scope
~~~

“Has owner name” and “owner confirmed” are two different things. Specify how long a confirmation remains valid or which events force re-confirmation.

### 10.2. Consumer-linked identity rate

~~~text
Consumer-linked rate =
  Identities with at least one evidence-confirmed consumer
  / Total identities in categories expected to have consumers
~~~

This metric shows a link exists, not that all consumers have been found. Also track the number of identities awaiting dependency verification and newly discovered consumers after reconciliation cycles.

For standby accounts, document the runbook and expected need rather than fabricating an active workload to boost the rate.

### 10.3. Inventory source coverage

~~~text
Source coverage =
  In-scope sources or systems collected and reconciled
  / Total committed sources or systems in scope
~~~

Counted sources must have clear completion criteria. Merely connecting to an API without reading all objects or without detecting pagination errors is not complete collection.

Do not use the number of accounts in the vault as the denominator for total machine identity coverage. That immediately excludes accounts outside the vault that the program needs to discover.

### 10.4. Exceptions and data freshness

Also track:

- High-privilege accounts without a clear owner.
- Accounts with unverified consumers.
- Records overdue for review.
- Failed collection sources or stale data.
- Overdue exceptions and time to resolution.
- Newly discovered accounts awaiting a management decision.

Freshness must be evaluated per information type. An owner confirming yesterday does not make a permission export from a year ago current permission data.

## 11. Practical exercise: inventorying a report export flow

### 11.1. Context

The Atlas Export service generates revenue reports. Operations provides the following facts:

- Directory has the `svc_atlas_export` account, currently enabled.
- A nightly job uses this account to read data and generate report files.
- Production and staging job configurations both reference the same credential.
- Vault already has a record for the credential.
- The application catalog lists the owner as an employee who transferred teams.
- Database logs only cover 14 days, showing activity from production.
- A runbook describes a re-export job for recovery, but deployment location is unclear.
- The account also has permission to modify a data procedure's configuration; no evidence of need exists.

### 11.2. Requirements

Create an inventory record and an action table. Do not assume staging does not use the account just because current logs show no staging activity.

The record must include:

1. Identification including authority scope and object ID if collectible.
2. Purpose and known consumers, with verification status.
3. Currently recorded owner and unconfirmed status.
4. Credential reference, without secret values.
5. Known permissions and unexplained portions.
6. Log window, evidence limitations, and missing data.
7. Actions with assigned owners and acceptance criteria.

### 11.3. Reference approach

| Finding | How to record | Next action |
| --- | --- | --- |
| Former owner transferred teams | Owner unconfirmed; do not conclude account is completely ownerless | Service operations team coordinates and finds an accountable owner |
| Production and staging both reference the credential | Two declared consumers; need to reconcile deployment state | Verify actual usage paths and plan appropriate identity separation |
| Credential is already in vault | Evidence of vault storage exists, insufficient to conclude all consumers fetch from it | Check distribution and refresh mechanisms at each consumer |
| Recovery job unclear | Unverified dependency | Locate config, runbook owner, and perform controlled testing |
| Unexplained procedure modification permission | Permission with higher impact potential than described read need | Owner and data administrators confirm need, test privilege reduction |
| Logs only cover 14 days | Insufficient to prove long-term history or infrequent jobs | Supplement with configuration evidence and business cycle review |

Do not automatically rotate credentials or disable the account based solely on the facts above. First resolve unclear dependencies, determine blast radius, and prepare appropriate changes. If there are signs of active compromise, isolation or revocation decisions belong to the incident response process and may be prioritized differently from a standard improvement cycle.

### 11.4. Completion criteria

The exercise passes when someone reading the record can determine:

- Which object is inventoried and why it is not confused with same-named accounts.
- Which information is confirmed, which is only declared, and which is unknown.
- Known workloads and dependencies still needing verification.
- Which permissions raise concern and their corresponding evidence sources.
- Who owns each action and what evidence allows closing the action.
- Why having a record in the vault is insufficient to mark “fully controlled”.

## 12. Self-check questions

**1. Can all service accounts be found using the `svc_` prefix?**

No. Prefixes aid discovery but can miss non-standard accounts, workload identities, or personal credentials used for automation. Account lists must be reconciled against configurations and activity.

**2. Why not use account name as a unique key?**

Names can collide across domains or hosts, can be renamed, and can be reused after deleting an old object. The key should include authority scope and native ID when available.

**3. Is an account with no activity in the log window an abandoned account?**

Insufficient to conclude. Log coverage, job schedules, consumer configs, and confirmation of need must be evaluated. “Not observed” is a limited observation.

**4. Why doesn't the inventory store passwords for operator convenience?**

The inventory is for decision-making and reconciliation, not secret distribution. Storing secrets here widens the exposure surface and complicates access control; use references to an authorized management store instead.

**5. Do identities using short-lived tokens need to be inventoried?**

Yes. The identity, trust relationships, token-receiving workloads, and grantable permissions must be inventoried. Each temporary token does not need to become a persistent account.

**6. Can a vaulted account be marked as PAM-complete?**

Only the aspect with evidence can be confirmed. Consumers, other credentials, permissions, rotation, monitoring, and lifecycle still need verification against control objectives.

**7. When the owner is unclear, should the account creator's name be filled in to close the exception?**

No. The creator is only an investigation lead. The owner must hold current accountability; gaps should be recorded and transparently assigned for resolution.

## 13. Application checklist

Before considering an inventory cycle usable for PAM decisions, verify:

- Scope is defined, including the list of unsurveyed systems.
- Identities are distinguished by authority scope and appropriate IDs.
- Purpose, owners, and consumers have confirmation status along with evidence sources.
- Permissions and target resources are described clearly enough to understand blast radius.
- Credentials are referenced only by metadata, without exporting secrets into the catalog.
- Shared relationships, cross-environment usage, and infrequent tasks are documented.
- Observed activity includes time windows and source limitations.
- Operational state, inventory quality, and control implementation level are separated clearly.
- Unknown data, conflicts, and exceptions all have assigned owners.
- Change-triggered updates and periodic reconciliation mechanisms are in place.

Service account inventory has value when it transforms machine identities from hard-to-explain names into objects with clear purpose, accountability, dependencies, and evidence. From that foundation, the organization can narrow permissions, manage credentials, control access, and respond to incidents while understanding the impact on services.
