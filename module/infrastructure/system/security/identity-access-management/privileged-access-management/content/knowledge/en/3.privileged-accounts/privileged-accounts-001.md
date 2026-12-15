# Inventory privileged account

## 1. What is privileged account inventory?

**Inventory privileged account** is the activity of identifying, recording, and maintaining information about accounts that can exercise privileges within a system scope. Privileges may allow administering resources, granting permissions to other subjects, modifying protection mechanisms, retrieving secrets, or causing major impact on data and services.

A useful inventory is not merely a list of account names. It must help answer:

- Where does the account exist, which identity source does it belong to, and what identifier does it have?
- Which person or workload uses the account, and who is responsible for managing it?
- What permissions does the account have on which resources, via direct or indirect paths?
- Are the permissions standing (currently active), eligible for activation, or expired?
- How are credentials and access paths managed?
- When was the information observed, from which sources, and what gaps remain?

In PAM, inventory forms the foundation for least privilege, JIT/JEA provisioning, vaulting credentials, rotating secrets, monitoring sessions, and revoking access. Without knowing which accounts exist and who depends on them, it is difficult to apply those controls completely and safely.

**An inventory is continuously maintained data, not a one-time list export.** A snapshot that is accurate at the time of collection can quickly become outdated as accounts, groups, workloads, or permissions change.

## 2. Distinguishing objects before inventorying

### 2.1. Identities, accounts, permissions, and credentials

| Object | Meaning | Example |
|---|---|---|
| Identity | Subject represented in the system | An operations engineer or a backup application |
| Account or principal | Representation of a subject in an authentication source or platform | A local administrative account or a service principal |
| Permissions and authorization relationships | Actions a subject is allowed to perform within a specific scope | Allowed to restart a service or manage roles |
| Credential | Means used for authentication | Password, key, certificate, or token |
| Resource | Target object acted upon | Server, database, cloud account, or secret vault |
| Session or run | A single instance of using an identity and permissions | An administrative session or a pipeline run |

One account can have multiple credentials. One person can have multiple accounts. One role can be used by multiple principals. Counting these objects as the same type will distort inventory results and coverage metrics.

For example, three SSH keys belonging to the same account are not three privileged accounts. Conversely, three servers that each have an account named `root` usually must be recorded as separate accounts scoped to each host, rather than merged into a single row simply because they share the same name.

### 2.2. Privileged accounts are identified by impact capability

Do not only search for names containing `admin`, `root`, or `svc`. An account with an ordinary name may still be able to:

- Modify membership of administrative groups.
- Edit a deployment pipeline that has permissions in the production environment.
- Read credentials of a more powerful account.
- Modify configuration that a privileged process will use.
- Perform backups, exports, or restores of data across a very broad scope.

An account name can assist initial discovery, but it does not prove privilege level. It must be cross-checked against effective permissions, delegation mechanisms, and resource control capabilities.

It is also necessary to distinguish high technical privilege from business sensitivity. A read-only account with broad access to sensitive data may require very high priority even if it cannot modify configuration. Classification rules must clearly state the criteria and rationale for bringing an account into PAM scope.

## 3. Locking down scope and the inventory denominator

### 3.1. Starting from resources and identity sources

An inventory program needs to know which domains are being surveyed. It can start with critical production systems and then expand according to plan.

| Survey domain | Objects to examine | Easily missed points |
|---|---|---|
| Operating systems | Local accounts, administrative groups, delegation rights | Accounts outside central directories and per-host permissions |
| Identity directories and IdP | Administrative accounts, groups, roles, federation relationships | Nested groups, legacy accounts, identity system administration permissions |
| Databases | Administrative accounts, service accounts, roles, and data permissions | Accounts existing only in the database, inherited permissions |
| Cloud and infrastructure platforms | Principals, roles, trust relationships, and resource scopes | Temporary permissions, delegation, and usage conditions |
| Containers and orchestration platforms | Workload identities, administrative permissions, runtime control permissions | Indirect permissions via deployment configuration or host resources |
| CI/CD and automation tools | Deployment accounts, agents, backup tools | Credentials embedded in configuration, task controllers |
| Appliances and management services | Device accounts, consoles, remote management platforms | Default accounts, vendor accounts, and recovery paths |
| Secret vaults and PAM | Managed accounts, credential references, access paths | Confusing the list inside the vault with all accounts that actually exist |

Resource inventory helps determine where to inspect. Account discovery results can also uncover resources missing from the initial list. Therefore, two-way reconciliation is required instead of assuming the initial resource list is always complete.

### 3.2. Explicitly stating unsurveyed parts

Scope should include environments, resource groups, data sources, timestamps, methods, and exceptions. If a system has not been surveyed yet, record it as unsurveyed; do not interpret the absence of data as the absence of privileged accounts.

Example:

> This inventory cycle covers 40 identified production servers. Collection succeeded on 36 hosts, two hosts were unreachable, and two hosts require a maintenance window for verification. Current account counts reflect only the 36 collected hosts.

If you only report "100% of discovered accounts have owners", readers may mistakenly think all 40 hosts were checked. Account metrics must be accompanied by resource and data source coverage metrics.

## 4. Data model for a usable inventory

### 4.1. Core fields

| Group | Recommended fields | Purpose |
|---|---|---|
| Identifier | Record ID, principal identifier at source, identity source, scope | Distinguish accounts with identical names |
| Location | Resource, environment, domain, or platform | Know where permissions take effect |
| Classification | Human, service, workload, shared, emergency, or unclassified | Apply appropriate lifecycle and controls |
| Accountability | Using person or team, owner, operations team | Know who validates and handles changes |
| Purpose | Task, dependent services, justification for access | Evaluate ongoing need |
| Permissions | Roles, actions, scope, inheritance relationships, conditions | Identify direct and indirect privileges |
| Duration | Standing permissions, eligible-for-activation, temporary permissions, and end time | Distinguish effective states |
| Access | Authentication method, access path, additional conditions | Identify out-of-band paths |
| Credential | Type and management reference, without recording secret values | Support vaulting, rotation, and revocation |
| Dependencies | Applications, agents, jobs, or pipelines using it | Avoid disruption during changes |
| Evidence | Observation source, timestamp, data reference, and collection limits | Allow conclusions to be audited |
| Inventory governance | Last confirmed time, action items, exceptions, and review deadline | Maintain data with clear accountability |

Some attributes are multi-valued. One account may have multiple roles, credentials, and access paths. The data model should preserve those relationships rather than forcing them into a single notes string that is hard to reconcile.

### 4.2. Do not use account name as the unique key

Reconciliation keys should be based on stable identifiers at the source, accompanied by the source and required scope. Display names serve humans and should not be the sole basis for merging records.

The following cases must be handled:

- Two accounts with the same name on two different hosts or domains.
- An account that is renamed while keeping its original identifier.
- An account that is deleted and recreated with the same name.
- Numeric identifiers that may be reused within a system's lifecycle.
- Multiple observations from different sources referring to the same principal.

If no sufficiently reliable stable identifier exists, record the surrogate key and its limitations. Do not silently merge unverified entries simply because their names match.

### 4.3. Illustrative record example

The following data illustrates an inventory record, not an enforcement configuration or a mandatory product schema:

```json
{
  "inventory_id": "PA-0184",
  "source": {
    "authority": "host-local-accounts",
    "scope_id": "asset-0042",
    "principal_id": "local-account-27"
  },
  "display_name": "svc-backup",
  "identity_type": "service",
  "environment": "production",
  "owner_team": "platform-operations",
  "purpose": "Run the approved backup job",
  "privilege_relationships": [
    {
      "resource_id": "database-orders-prod",
      "role": "backup-operator",
      "activation": "standing",
      "conditions_reference": "POL-BACKUP-02"
    }
  ],
  "credential_references": [
    {
      "type": "managed-secret",
      "management_reference": "secret-record-0184"
    }
  ],
  "dependencies": ["backup-job-12"],
  "observed_at": "2026-11-26T02:00:00Z",
  "owner_confirmed_at": "2026-11-26T04:00:00Z",
  "management_state": "pending-validation",
  "evidence_references": ["OBS-6201", "ENT-3304"]
}
```

The IDs in the example are fictional. A secret management reference is not a secret or sufficient information to obtain access. The `pending-validation` state indicates a verification step remains; a created record does not mean permissions and dependencies have been fully verified.

## 5. Collecting data from multiple sources

### 5.1. Distinguishing discovery, reconciliation, and validation

- **Discovery:** finding accounts and permission relationships that may fall within scope.
- **Reconciliation:** correlating observations from multiple sources, identifying discrepancies and missing items.
- **Validation:** verifying owner, purpose, permissions, and dependencies using appropriate evidence.

A discovery tool may identify an account in an administrative group without knowing which application that account serves. An application owner may confirm the purpose without knowing all inherited permissions. The two sources complement each other and still require cross-checking.

### 5.2. Configuration sources show permissions; logs show observed activity

Configuration sources can show that an account exists and which roles are assigned. Authentication logs, activity logs, or PAM events can show that the account was used during the observation window.

The two data types do not replace each other:

- Absence of usage logs does not prove an account does not exist or has no permissions.
- Presence of login logs does not prove all granted permissions remain justified.
- An account never used during the log retention period may still be a valid emergency account.
- An account appearing in logs that is no longer in current configuration must be evaluated by timestamp, not assumed to be an error by default.

Clearly state the observation window and source retention period. A "last used" field is meaningful only within the coverage of the collecting system and should not be presented as an absolute truth about the entire history.

### 5.3. Controlled collection

Collection methods may include API queries, reading configuration via authorized management mechanisms, exporting reports, or using discovery tools. Each method requires appropriate scope and collection permissions.

Prioritize necessary read permissions, rate limiting, and error handling to avoid unexpected load on systems. If elevated permissions or operational impact are required, use the appropriate change process. The inventory goal does not authorize scanning everywhere or testing credentials on out-of-scope systems.

Do not include passwords, tokens, private keys, or secret contents in inventory exports. There is also no need to decrypt or retrieve secrets merely to record the credential type and where it is managed.

## 6. Finding direct and indirect privileges

### 6.1. Direct permissions are only the starting point

An account sitting directly in an administrative group is the easiest case to identify. However, strong privileges can also come from nested groups, delegated roles, trust relationships, or the ability to control a privileged component.

Example:

```mermaid
flowchart LR
    A[Engineer account] --> B[Operations group]
    B --> C[Pipeline edit permission]
    C --> D[Pipeline uses deployment principal]
    D --> E[Role in production environment]
    F[Local admin account] --> G[Direct permissions on server]
```

The first branch shows a path that can potentially lead to privileges even though the engineer account does not directly hold a production administrative role. The second branch shows that local permissions may reside outside the centralized IAM source.

Each relationship must be verified against enforcement conditions. A path in a diagram is a basis for analysis and does not by itself prove a subject can complete the entire chain: there may still be approval controls, deny policies, source conditions, or resource limits.

### 6.2. Separating assigned, eligible, and effective permissions

Three common states:

| State | Meaning | Additional details to record |
|---|---|---|
| Standing assigned permissions | Permission relationship exists continuously per configuration | Scope, conditions, and ongoing need |
| Eligible for activation | Subject can request or activate permissions under policy | Conditions, provisioning mechanism, and time limits |
| Temporarily active permissions | Permissions have been enabled for a time window or task | Start time, expiration, and termination result |

All may need to appear in the inventory, but they should not be reported as the same pool of active permissions. At the same time, effective permissions at a given moment depend on multiple policies; simply summing a list of roles does not guarantee an accurate reflection of granted access.

For short-lived principals or credentials, maintain the relationship to the source identity, workload, and issuance mechanism. Issuance and usage events can be stored in the evidence layer rather than creating a new long-lived account for every token. The modeling approach must preserve traceability and match the actual lifecycle.

## 7. Workflow for building an inventory from raw data

### Step 1: Define scope and privilege criteria

Lock down the resources, identity sources, and permission types to be surveyed. Clearly state criteria such as system administration, permission management, reading secret vaults, or broad data impact.

Also identify the inventory program owner, data validators, and how uncollected systems are handled. This establishes the basis for interpreting "not found" results properly.

### Step 2: Collect timestamped observations

Record accounts, permissions, and access paths from each source. Each observation needs source, scope, timestamp, and collection status: complete within defined scope, partial, or failed.

Do not ignore pagination errors, API limits, or objects that the collection account is not permitted to read. These errors can cause incomplete results even when the job finishes without connection errors.

### Step 3: Normalize and link objects

Normalize environments, resource identifiers, and principal types. Link observations about the same account using an appropriate key; retain references back to the source for auditability.

Separate data about accounts, credentials, permissions, and sessions. If two sources conflict, record the discrepancy with timestamps instead of overwriting one source with another without justification.

### Step 4: Analyze privileges and indirect paths

Identify direct permissions, inherited groups and roles, permission activation capabilities, and workload control relationships. For each significant conclusion, retain supporting evidence and applicable conditions.

If a path cannot yet be verified, mark it as needing validation. Do not turn a speculative possibility into a proven effective permission.

### Step 5: Confirm owner, purpose, and dependencies

The system owner or service owner verifies whether the account is still needed, who owns it, and which applications use it. For personal accounts, cross-check employee or contractor lifecycle using an appropriate source.

A name resembling a team name or an old comment is not sufficient to consider an account owned. There must be an accountable person or team capable of making decisions about the account.

### Step 6: Classify risk and create remediation items

Distinguish items that need to be onboarded into PAM, permissions that need narrowing, accounts needing an owner, or items requiring investigation. Each item has an assignee, deadline, and expected outcome.

Do not automatically disable an account solely because its owner is unidentified. The account may be serving a critical task; dependencies, impact, and change processes must be checked.

### Step 7: Update on changes and reconcile periodically

Ingest account creation, modification, deletion, and permission change events when the source supports them. Combine with periodic reconciliation to detect missed events, out-of-band configuration, or sources lacking complete event streams.

A good inventory both reflects near-current state and retains the history needed to explain who held permissions at the time of an incident.

## 8. Handling missing data, conflicts, and unowned accounts

### 8.1. Distinguishing problem types

| Condition | Meaning | Handling direction |
|---|---|---|
| Owner unidentified | No basis yet to assign accountability | Locate system owner, service owner, or account creation source |
| Former owner no longer appropriate | Accountability information is outdated | Assign receiving person or team and confirm need |
| No activity seen in observation window | Available sources have not recorded usage | Check log coverage, run schedules, and emergency purpose |
| Account exists at target but not in IAM | Identity exists outside central source | Determine if valid local account, exception, or out-of-process creation |
| Account exists in PAM but not seen at target | May be stale data, unreachable target, or identifier change | Verify source and timestamp before concluding it was deleted |
| Usage logs exist but cannot be linked to account | Missing or wrong linking key, or short-lived account | Check identity source, scope, and history at event time |
| Collection failed | Insufficiently reliable data from source | Record gap and schedule remediation |

These states differ and should not all be lumped together as "junk accounts". Each type requires distinct verification and risk management.

### 8.2. Orphaned accounts and inactive accounts

An account may be considered orphaned when there is no longer an associated subject or appropriate ownership under the organization's model. However, the basis must be stated clearly: a personal account of a departed employee differs from a service account that has not yet found an owning team.

An infrequently active account is also not necessarily unneeded. Emergency accounts, period-end tasks, or recovery jobs may be used very rarely. The decision to keep or remove must consider purpose, privilege level, and dependency check results.

If no longer needed, revoke through a verified process, including permissions, credentials, and related sessions where applicable. Do not merely delete the row from the inventory and consider the account handled.

### 8.3. Do not conflate states

At least three state layers should be separated:

- **Platform state:** account is enabled, locked, deleted, or unknown.
- **Inventory verification state:** newly discovered, reconciling, confirmed, or needs reconfirmation.
- **PAM management state:** unmanaged, onboarding, controls applied, or has exception.

An account confirmed to exist may not yet be onboarded to PAM. An account placed in a vault may still lack full controls over access paths or standing permissions. Separating states helps avoid premature success reporting.

## 9. Prioritizing risk and turning inventory into action

### 9.1. Factors to evaluate

Risk does not depend solely on role names. Consider:

- Resource criticality and blast radius.
- Ability to grant permissions, disable protections, read secrets, or control multiple systems.
- Standing vs. temporary permissions and practical revocability.
- Credential sharing level, access paths, and accountability attribution.
- Owner, dependencies, and reliability of available data.
- Signs of abuse or exposed credentials, if evidence exists.
- Current controls and accepted exceptions.

An internal scoring scale can be used, but conclusions should be explained with concrete factors. A single number should not hide an unknown owner or uncollected target permissions.

### 9.2. Common action groups

| Finding | Appropriate action to consider |
|---|---|
| Strong permissions without clear need | Verify with system owner, then narrow or revoke |
| Multiple people sharing credentials | Improve personal identification, session attribution, and secret management |
| Unmanaged static credentials | Identify dependencies, onboard to management, and design rotation |
| Permissions needed only for a short task | Evaluate JIT and limit actions via JEA |
| Login paths outside controlled mechanisms | Inventory rationale, restrict, or bring into monitoring by design |
| Service account with overly broad permissions | Narrow scope and consider using an appropriate workload identity |
| No evidence of usage or revocation | Add observation sources and verify at enforcement points |
| Valid operational exception | Document rationale, compensating controls, accountable owner, and review deadline |

Onboarding an account into a vault is one action among many. If the account still retains overly broad permissions and unmonitored access paths, a "vaulted" metric does not fully reflect the protection level.

## 10. End-to-end example: inventorying an order system

### 10.1. Scope and initial results

A team chooses to inventory 12 servers, one database, and the deployment pipeline of an order system. After the initial collection run, 11 servers are observed successfully; one host is unreachable and must be tracked as a gap.

The following items illustrate part of the results:

| Item | Initial observation | What needs verification |
|---|---|---|
| `lan.ops` | Personal account in the operations group | Inherited permissions and usage conditions in production |
| `root` on host A | Privileged local account | Credential holders, access paths, and usage purpose |
| `svc-backup` | Service account with backup permissions | Owner, run schedule, data scope, and dependencies |
| Deployment principal | Receives temporary role from pipeline | Who controls the pipeline and permission scope at the target |
| `legacy-admin` | No activity in 60 days of available logs | Whether dependent tasks remain, whether logs exist outside current sources |
| Emergency account | Rarely used, retained for recovery | Storage method, usage conditions, and test results |

The rows do not represent the same risk type and do not share the same handling. For example, a rarely used emergency account is expected; a continuously used deployment principal can still be well controlled via short-lived credentials and narrow scope.

### 10.2. Reconciliation uncovers an overlooked permission path

The IAM source does not show Lan holding a direct production admin role. However, data from the source code management system shows Lan's team can edit the pipeline; the pipeline uses a principal with deployment permissions.

The team must inspect protections on pipeline changes, approvals, principal scope, and release paths. The appropriate conclusion is that a relationship capable of creating privileged impact was discovered and enforcement points need verification, rather than simply relabeling Lan's account as system-wide admin.

At the same time, the `root` account on each host must be reconciled individually. Having credentials in the vault for one account does not prove all hosts or all its authentication methods are covered.

### 10.3. Actions after confirmation

Once owners and permission data are confirmed, the team can plan concrete changes: reduce `svc-backup` permissions if they exceed need, bring unmanaged credentials into rotation workflows, revoke unused accounts after checking dependencies, and improve identity linking for `root` access paths.

The uncollected host remains on the remediation list. Result reporting must preserve that gap until adequate data is obtained, rather than dropping the host from the denominator to achieve a nicer percentage.

## 11. Maintaining inventory across the lifecycle

### 11.1. Upon creation or granting additional permissions

Account creation workflows should record purpose, owner, scope, credential, and review deadline from the start. When granting additional permissions, update permission relationships and authorization basis rather than keeping only initial account metadata.

For JIT, track both eligibility to request permissions and activation events. Taking snapshots only outside activation windows may miss the ability to obtain elevated privileges.

### 11.2. When owner or application changes

Personal accounts change with the user lifecycle. Service accounts change with the lifecycle of applications, environments, and operations teams. A service handed over to another team must also hand over account accountability, credentials, and review schedules.

Do not assume the original account creator is always the current owner. Also do not assume a service account must be deleted when an individual transfers departments; first transfer accountability and handle that individual's access.

### 11.3. Upon decommissioning

Verify the account or permissions have been revoked at the target, credentials are handled, and dependencies are no longer running unexpectedly. Retain necessary history instead of erasing all traces from the inventory.

Merely not seeing an account in a single collection run is not enough to confirm deletion: the source may lack data or the query scope may have changed. Reliable evidence is needed before recording a terminated state.

### 11.4. During an incident

Inventory helps locate systems that an account, credential, or workload could affect. Response teams need to know owners, permission relationships, evidence sources, and dependencies for containment.

Inventory data still carries latency. During an incident, combine current state, permission history, and point-in-time activity logs. Do not assume a current snapshot accurately reflects permissions at the time of compromise.

## 12. Protecting inventory data

A detailed inventory can reveal administrative paths, powerful accounts, critical resources, and where credentials are managed. This data itself requires access control, even though it contains no secrets.

Restrict view, edit, and export permissions on a need-to-know basis; log significant changes; protect in transit and at rest; and manage exports and retention periods. Anyone modifying owners or management state can skew reports, so those changes require auditability.

Store secret references instead of secret values. For personal data, source addresses, or internal details, retain only what is necessary for inventory and investigation. Summary reports can use appropriate identifiers or redacted data rather than distributing full detailed tables.

Inventory administration permissions should not automatically include permission to retrieve credentials from the vault. Separating duties helps prevent an information-aggregation tool from becoming an unintended path to obtain secrets.

## 13. Measuring quality and coverage

| Metric | Useful interpretation | Limitations to disclose |
|---|---|---|
| Resource coverage | Successfully collected resources over total resources in scope | Unknown resources or incomplete source lists |
| Data source coverage | Sources and permission types collected vs. plan | API rate limits, pagination errors, insufficient read permissions |
| Confirmed owner | Percentage of accounts confirmed by an appropriate person or team | Newly discovered accounts and unsurveyed portions |
| Data freshness | Time since last observation or confirmation | Different systems change at different rates |
| PAM controls applied | Percentage meeting clearly defined controls | Vaulting alone does not guarantee JIT, monitoring, or full revocation |
| Discrepancy handling | Count, risk level, and age of open remediation items | Low counts may be due to lack of detection |

For example, "95% of accounts have owners" must specify which scope of discovered privileged accounts and what timestamp form the denominator. It should not be interpreted as 95% of all privileged accounts across the organization if systems remain unsurveyed.

Reconciliation sampling on resources and accounts can be used to check data quality: whether items in the inventory still exist, whether recorded permissions match, and whether items observed at targets are reflected. This helps uncover both stale records and missing items.

## 14. Common misconceptions

| Misconception | Correct understanding |
|---|---|
| The list of accounts in the vault is a complete inventory | The vault only reflects items onboarded to management or discovered within its scope |
| Having the admin group list means inventory is complete | Must examine local accounts, inherited permissions, workloads, and indirect paths |
| An account with no logs is no longer used | Only shows no activity seen in currently available sources and time ranges |
| Same name means merge into one account | Requires source identifier and scope, as well as lifecycle consideration |
| Every key or token is a new account | Credentials and principals are different objects |
| Unowned accounts should be deleted immediately | Must check dependencies, impact, and follow process |
| Collecting many fields automatically equals good data | Data must have provenance, be verifiable, linked, and protected |
| Assigned cloud permissions are all effective permissions | Must consider conditions, policies, and related delegation relationships |
| One successful scan means complete data | Must identify scope, sources, partial errors, and method limitations |

## 15. Core takeaways

Privileged account inventory is the construction of a verifiable picture of **accounts, permissions, resources, owners, credentials, and privileged usage paths**. Administrative accounts, service accounts, and workloads must be viewed together while preserving the proper model and lifecycle of each type.

The value of an inventory lies in its ability to drive action: narrowing permissions, provisioning JIT/JEA, managing and rotating credentials, monitoring activity, preserving evidence, and performing verified revocation. Unsurveyed or unverified portions must be shown explicitly so the organization knows which risks remain out of sight.
