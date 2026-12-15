# What Is Reconciliation in IAM Identity Lifecycle Management?

## Learning Objectives

After this lesson, learners can:

- Explain what **reconciliation** is in IAM, and why it differs from **provisioning**, **data synchronization**, and **manual access reviews**.
- Distinguish **desired state**, **observed state**, **authoritative source state**, and **effective access**.
- Identify discrepancies: **orphan accounts, unlinked accounts, duplicate accounts, missing access, excess access, attribute drift, account status drift**, as well as cases with insufficient data to conclude.
- Describe a safe reconciliation process across **HRIS/contract sources, Identity Provider (IdP), SSO, SCIM/API, RBAC/ABAC**, applications, and service accounts.
- Explain how reconciliation strengthens **Joiner–Mover–Leaver (JML)**, especially in revoking access after role changes and offboarding.
- Design detection, classification, remediation, re-verification, and auditing of discrepancies without accidentally granting extra access or locking out valid users.

## 1. What Is Reconciliation?

**Account reconciliation** is the process of **collecting and comparing actual account states, attributes, groups, and access permissions across target systems** against the **state that should exist according to authoritative data sources and IAM policies**, thereby detecting discrepancies and orchestrating appropriate actions.

This definition has three important parts:

1. **Knowing what is allowed to exist:** identity records, employment relationships, approvals, policies, roles, exceptions, and effective dates determine the desired state.
2. **Knowing what actually exists:** IAM reads back accounts, groups, roles, entitlements, and other states at the target application instead of merely trusting the outcome of commands sent.
3. **Comparing and acting:** detecting what is missing, excessive, bound to the wrong subject, or undetermined, then recording, remediating, and verifying the outcome.

For example, employee **An** transfers from Support to Finance at 08:00. HRIS updates the department, and IGA determines that the `CRM-Support` role must be removed and `FinanceReader` must be granted. By 08:15, the IdP has updated the groups, but the CRM application still retains Support permissions due to a failed SCIM connection. **Reconciliation detects the gap between desired access and existing access in CRM**, instead of concluding that Mover is complete merely because the IdP update succeeded.

In the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE** module, reconciliation is the **control feedback loop** connecting identity proofing, provisioning, role changes, access revocation, and auditing. It is especially critical when the IdP, SSO, SCIM, RBAC/ABAC, service accounts, and individual applications do not share a single database or atomic transaction.

### 1.1. What Reconciliation Is Not

| Concept | Core question | How it differs from reconciliation |
| --- | --- | --- |
| **Identity proofing** | Is the claimed subject the right person/entity? | Establishes initial trust; does not automatically verify access across all applications |
| **Provisioning** | What needs to be created, updated, granted, or revoked? | Executes actions; sending a command successfully does not prove the final state |
| **Synchronization** | Has data been copied/exchanged between systems? | Data may synchronize cleanly per protocol yet still violate policy |
| **SSO authentication** | Does the user sign in validly through the IdP? | Does not guarantee accounts and permissions at the target application are appropriate |
| **Access review / certification** | Does an authorized reviewer confirm access is still needed? | A governance decision that can alter the desired state |
| **Reconciliation** | Does the observed state across systems match the authorized state? | Requires sources, policies, reading back actual state, and handling discrepancies |
| **Audit logging** | What happened and is there evidence? | Provides history; reconciliation uses evidence to evaluate discrepancies |

**Successful provisioning and successful reconciliation are two different milestones.** Reconciliation is not only for error recovery; it can run after every JML event and periodically to detect out-of-band changes.

## 2. Four State Layers That Must Be Distinguished

A common mistake is using a single `"active"` field for every meaning. Reconciliation must model separate state layers.

| Layer | Example | What it reflects |
| --- | --- | --- |
| **Authoritative business state** | HRIS records employee ACTIVE, Finance effective 01/12 | Employment relationship and business attributes from a recognized source |
| **Desired IAM state** | `CRM-Support = ABSENT`; `FinanceReader = PRESENT` | Accounts and permissions allowed under current policies and approvals |
| **Observed target state** | `CRM-Support = PRESENT`; `FinanceReader = PRESENT` | Groups/roles/accounts currently reported by the application |
| **Effective access state** | Old CRM session can still read Support data | Actual ability to perform access after groups, ACLs, policies, caches, tokens, and sessions |

**Desired state** is not necessarily a copy of HRIS: IAM policies may add security conditions, separation of duties, approved temporary access grants, or emergency access blocks.

**Observed state** does not automatically prove all effective permissions: an API may only return groups, while local roles, inherited permissions, issued tokens, and other ACLs still exist.

**Effective access** should be verified to the extent feasible for resources commensurate with risk. When sessions or tokens cannot be observed, **evidence limitations** should be recorded rather than concluding with certainty that the user no longer has an access path.

### 2.1. Permission Set Example

~~~text
Identity: person-1042
Department source: Finance

Desired entitlements:
  ERP: {InvoiceRead}
  CRM: {}
  VPN: {BasicVPN}

Observed entitlements:
  ERP: {InvoiceRead}
  CRM: {SupportCustomerRead}
  VPN: {BasicVPN}

Diff:
  MISSING_ACCESS = {}
  EXTRA_ACCESS   = {CRM.SupportCustomerRead}

Action:
  request revocation of CRM.SupportCustomerRead
  -> read back CRM -> verify permission is gone
~~~

The illustrated sets are simplified. In practice, **inherited roles, nested group permissions, deny permissions, ABAC policies, direct grants, per-tenant resources**, and the freshness of information retrieved from the application must be accounted for.

## 3. Why Do Systems Commonly Drift?

Many systems participate in identity governance without sharing a common data model or update timing:

- HRIS has changed the department, but the Mover event has not reached IAM yet.
- The IdP removed a group, but the SaaS application synchronizes slowly or has incorrect group mapping.
- SCIM/API returned success for a request, while the target processes asynchronously or only supports partial functionality.
- An administrator grants permissions directly in the application, bypassing IAM approval workflows.
- A user has legacy accounts created before the enterprise deployed IdP/SSO.
- A person transfers between legal entities, but the account in the old legal entity has not been revoked.
- An employee has left, yet an application still has a local account or active refresh token.
- A service principal continues to exist after the workload is decommissioned or the owner leaves.
- HRIS events arrive late, duplicated, or out of order, and an old job restores permissions.
- Account discovery data is incomplete because the connector lost permissions, had pagination errors, hit rate limits, or experienced API timeouts.

Even a reliable synchronization mechanism can experience **drift** because applications allow out-of-band operations. Reconciliation is how the gap between target and reality is rediscovered.

## 4. Architecture of the Reconciliation Loop

~~~mermaid
flowchart TD
  A["HRIS / contract source / service registry"] --> B["Identity registry / IGA"]
  B --> C["RBAC/ABAC policies + approvals"]
  C --> D["Compute desired accounts and entitlements"]
  E["IdP / directory"] --> F["Collect observed state"]
  G["SaaS via SCIM or API"] --> F
  H["Cloud, VPN, legacy systems"] --> F
  I["Service / workload identities"] --> F
  D --> J["Reconciliation engine"]
  F --> J
  J --> K{"Discrepancy or missing data?"}
  K -->|"Match, sufficiently fresh data"| L["Record verifiedAt + evidence"]
  K -->|"Mismatch with sufficient evidence"| M["Classify + remediation policy"]
  K -->|"Cannot determine"| N["UNKNOWN / exception / re-collect"]
  M --> O["Provisioning/deprovisioning or review"]
  O --> P["Read back target state"]
  P --> J
  J --> Q["Audit / SIEM / operational metrics"]
~~~

Core responsibilities:

1. **Authoritative sources:** confirm information within their assigned scope. HRIS is typically authoritative for employee employment status; contract systems for contractors; service registries for workloads.
2. **Identity registry/IGA:** links `identityId` to each account, stores employment relationships and access conditions, and tracks approved permissions.
3. **Policy engine/governance:** computes desired access from RBAC, ABAC, least privilege, SoD, effective dates, and exceptions.
4. **Connector/discovery:** reads users, groups, roles, and actual states from target systems; must clearly report data limitations.
5. **Reconciliation engine:** normalizes, correlates data, compares, prioritizes errors, and generates discrepancy records.
6. **Remediation/orchestration:** makes modifications in systems authorized for changes according to policy, with approvals and safety controls.
7. **Audit/monitoring:** retains history, evidence, latency, and remediation accountability.

No single source should be automatically treated as "absolutely right" in all cases. For example, HRIS is authoritative on employment status, but it is not the authority deciding whether an account locked due to a security incident can be unlocked.

## 5. Reconciliation Scope and Units

Before building the algorithm, it is necessary to define **what objects are included in the comparison**.

### 5.1. Commonly Reconciled Layers

| Layer | Example checks | Limitations |
| --- | --- | --- |
| **Identity ↔ account** | Does every ERP user have a valid identity/owner? | Unlinked accounts may be valid but must have an assigned handler |
| **Account existence/status** | Was the required account created? Is a Leaver account locked? | Enabled/disabled is not identical to active sessions |
| **Attributes** | Do department, manager, workerType, and expiry match the source? | Each attribute has its own authoritative source |
| **Group membership** | Does group membership match the target? | Groups can be nested or mapped to roles |
| **Entitlements/roles** | Does the account have the exact approved permissions? | Direct grants and app-local roles may sit outside SCIM |
| **Access policy** | Does ABAC reflect current attributes? | Policies can vary by resource, time, and context |
| **Session/credential** | Are tokens or sessions invalidated when revocation is required? | Some systems do not allow direct inspection or revocation |
| **Service/workload identity** | Does the workload have a valid owner, purpose, and permissions? | Do not use human employment status as workload status |
| **Delegation/sharing** | Have delegations and sharing permissions expired properly? | May reside in the application rather than the IdP |

### 5.2. Temporal Scope

Reconciliation can occur as:

- **Post-provisioning:** immediately after Joiner, Mover, or Leaver to verify the operation.
- **Event-triggered:** when HRIS updates, an account is modified out of band, or an alert is detected.
- **Scheduled/full scan:** periodic reconciliation across all accounts to catch old drift and missed accounts.
- **Targeted scan:** scanning only privileged accounts, a high-risk application, or a specific user group.
- **Incident-driven:** investigating a suspected compromised account or residual access.

Periodic reconciliation **does not replace** immediate revocation triggered by a Leaver event. Conversely, checking only right after a workflow may fail to detect manual permission changes occurring weeks later.

## 6. Data Needed for Reliable Reconciliation

### 6.1. Identifiers and Account Linking

| Field | Purpose |
| --- | --- |
| `identityId` | Stable internal identifier, never reused for another person |
| `identityType` | `HUMAN`, `SERVICE`, `WORKLOAD`, or classification chosen by the organization |
| `sourceSystem` + `sourceRecordId` | Binds the identity to its authoritative source |
| `employmentRelationshipId` | Separates multiple employment relationships for the same person |
| `targetSystem` + `targetAccountId` | References the actual account at each application |
| `targetTenant` / `organization` | Prevents confusing accounts with the same ID across different tenants |
| `entitlementId` / `resourceId` | Identifies the exact specific permission on a resource |
| `policyVersion` + `approvalRef` | Explains the basis for desired access |
| `effectiveAt` / `expiresAt` | Effective and expiration timestamps for the permission or relationship |
| `observedAt` / `snapshotId` | Indicates when the target state was read |
| `sourceVersion` / `correlationId` | Prevents stale events and links processing workflows |

**Email or display name is not a safe correlation key** because they can change or be reused. If an application only returns email, link-verification rules and an exception flow are required; never automatically assign an unknown account to a person with a matching email.

### 6.2. Example Reconciliation Record

~~~json
{
  "reconciliationRunId": "rec-20261123-0007",
  "identityId": "person-1042",
  "sourceSystem": "HRIS",
  "sourceRecordId": "worker-1042",
  "sourceVersion": 31,
  "targetSystem": "CRM",
  "targetTenant": "corp",
  "targetAccountId": "crm-user-722",
  "objectType": "ENTITLEMENT",
  "entitlementId": "crm-support-reader",
  "desiredState": "ABSENT",
  "observedState": "PRESENT",
  "discrepancyType": "EXTRA_ACCESS",
  "desiredEffectiveAt": "2026-11-20T08:00:00+07:00",
  "observedAt": "2026-11-23T09:00:00+07:00",
  "policyVersion": "mover-policy-v5",
  "status": "OPEN",
  "exceptionOwner": "iam-operations",
  "correlationId": "mover-20261120-8391"
}
~~~

This is **illustrative JSON**, not a standard schema of SCIM, OIDC, or any IAM product. A single run may contain multiple discrepancies; **per-target observation records** and **reasons for unreadable data** should be stored if a connector fails.

### 6.3. Provenance and Freshness

Each snapshot should include at least:

- System/tenant read, and scope of users/roles returned.
- Collection start and end timestamps.
- Pagination completion and whether connector permissions are sufficient.
- Version or last-updated timestamp if provided by the API.
- Maximum staleness accepted by policy.
- Error details, API limits, or unobservable categories.

**Do not infer "no permission" from a failed or truncated read.** If data is insufficient, the correct outcome is **UNKNOWN/INCOMPLETE**, not **ABSENT**.

## 7. Identifying and Linking Accounts Before Comparison

A difficult step in reconciliation is **account correlation**: determining which account represents which identity.

For example, a user may appear under different values:

~~~text
HRIS.sourceRecordId   = worker-1042
IAM.identityId        = person-1042
IdP.userId            = idp-user-0031
ERP.userId            = erp-884
CRM.userId            = crm-user-722
Git.subjectId         = git-2181
~~~

If comparison relies solely on username or email, the following can happen:

- A user who changes name or email appears as having a new account and loses the old link.
- A Leaver's email is reused, and the old account is mistakenly bound to a new Joiner.
- Separate administrative accounts are overlooked because their username differs from the primary account.
- One person has multiple organizational relationships with non-overlapping permission scopes.
- Shared accounts or service principals are misclassified as human identities.

### 7.1. Safe Account Linking Workflow

1. Prioritize existing links based on **stable IDs** from the source and account.
2. Verify mapping validity within the specific tenant/organization.
3. When an unlinked account is discovered, gather additional evidence and apply approved matching rules.
4. If multiple candidates match, record **AMBIGUOUS_LINK** and route to an owner; do not auto-merge.
5. Store the outcome, decision maker, sufficient evidence, and timestamp.
6. If an incorrect link is found, execute an audited **split/correct** workflow and re-evaluate permissions granted/revoked under the old link.

HRIS records should not be altered just to "match an account name." Authoritative sources must be preserved, and every correction requires clear accountability.

### 7.2. Orphan Accounts vs. Unlinked Accounts

Two concepts are frequently confused:

- **Unlinked/unmatched account:** an account was discovered in the target system, but a **valid identity/owner has not yet been established**. There is not enough data to conclude whether it is an orphan account.
- **Orphan account:** an account **no longer has a valid subject, owner, or business justification** as defined by the organization; for example, a departed employee's account remains enabled without an approved exception.

An unlinked account requires investigation and governance binding; do not automatically delete all unmatched accounts, as they may be integration accounts, break-glass accounts, or valid objects not yet entered into inventory.

## 8. Discrepancy Classification

| Illustrative code | Meaning | Example | Initial handling |
| --- | --- | --- | --- |
| **MISSING_ACCOUNT** | Required account does not exist yet | Joiner has not had an ERP user created | Check eligibility and connector, create with controls |
| **EXTRA_ACCOUNT** | Account exists but is no longer authorized | Leaver still has an active SaaS user | Prioritize review/revocation based on risk |
| **ACCOUNT_STATUS_DRIFT** | Enabled/disabled differs from target | Account is enabled despite a lock decision | Identify source and execute correct action |
| **MISSING_ACCESS** | Valid permission not yet granted | `FinanceReader` is missing | Verify approval and execute |
| **EXTRA_ACCESS** | Invalid permission still exists | Support role remains after Mover | Prioritize revocation after confirming link |
| **ATTRIBUTE_DRIFT** | Attribute differs from source or timing | Stale IdP department | Verify source, update mapping |
| **UNLINKED_ACCOUNT** | Cannot determine subject/owner | Legacy local account without `identityId` | Investigate, assign owner, or remediate |
| **DUPLICATE_ACCOUNT** | Multiple accounts potentially for one subject outside policy | Two CRM users created by retries | Inspect before merging/deleting |
| **UNAPPROVED_ENTITLEMENT** | Permission lacks valid approval/policy | Manually granted admin role | Review justification, handle exception |
| **EXPIRED_EXCEPTION** | Exception permission past approved date | Temporary access not removed | Revoke and record root cause |
| **OWNER_MISSING** | Non-human identity lacks an owner | Bot still runs after former owner left | Transfer ownership, review access and credentials |
| **UNKNOWN/INCOMPLETE** | Insufficient data to conclude | Connector only fetched 30/100 pages | Re-collect, alert, do not mark "matched" |

These code names are **illustrative conventions** and can be extended for effective access, tokens, SoD, inherited roles, tenants, or federation misconfigurations.

### 8.1. Distinguishing Missing Access vs. Excess Access

**MISSING_ACCESS** usually prevents a user from performing their job. **EXTRA_ACCESS** can create security risk even if the user has no malicious intent. For Leavers or Movers with privileges, excess access should receive **high priority**, a revocation deadline, and compensating blocking controls if the system cannot remediate immediately.

Do not apply an automatic "sync all missing permissions" without verifying that the desired state is based on the latest source and valid approvals. Similarly, do not auto-delete accounts without accurately identifying owners and service dependencies.

## 9. End-to-End Reconciliation Workflow

~~~mermaid
flowchart TD
  A["Select scope, targets, timestamp"] --> B["Read authoritative sources and approvals"]
  B --> C["Compute desired state per policy"]
  A --> D["Discover all target accounts / entitlements"]
  D --> E{"Collected data complete?"}
  E -->|"No"| X["UNKNOWN: retry discovery + alert"]
  E -->|"Yes"| F["Account linking + data normalization"]
  C --> G["Compare desired vs observed"]
  F --> G
  G --> H{"Discrepancy found?"}
  H -->|"No"| I["Verified: store evidence and freshness"]
  H -->|"Yes"| J["Classify + assess risk level"]
  J --> K{"Auto-remediation allowed?"}
  K -->|"No"| L["Review / ticket / approval / owner"]
  K -->|"Yes"| M["Plan grant/revoke/lock task per policy"]
  L --> M
  M --> N["Execute idempotently + record result"]
  N --> O["Read back target state, verify"]
  O --> P{"Accurate and sufficient evidence?"}
  P -->|"No"| Q["Exception, SLA, compensating controls"]
  Q --> O
  P -->|"Yes"| I
~~~

### Step 1 – Define Scope

Specify the **system inventory**, tenants, account types, entitlements to check, frequency, risk levels, and completion criteria. One cannot conclude "the entire enterprise has no excess access" after scanning only one application.

### Step 2 – Collect Source Data and Compute Desired State

Read HR/contract status and current policies, checking:

- Is the identity still valid? Are there multiple concurrent employment relationships?
- What are the current role, department, projects, and required permissions?
- Are there approvals, SoD rules, time-bound exceptions, or security blocks?
- Which permissions must be removed due to Mover or Leaver?
- On what date and time should permissions take effect?

**Desired state is an evidence-based calculated decision**, not copying all currently existing permissions into an "allowed" list.

### Step 3 – Collect Observed State

Use SCIM/API, directories, cloud IAM, or system reports, saving results with **`observedAt`**, scanned scope, and errors. Reconciliation must know what could not be read; if an API returns only 50 users per page, pagination must be handled before inferring an account does not exist.

### Step 4 – Normalize and Correlate

Map `userId`, `roleId`, groups, tenants, and resources to the IAM entitlement catalog and `identityId`. Distinguish direct roles from inherited permissions. If correlation fails, create a separate discrepancy instead of guessing the closest matching person.

### Step 5 – Compare

Simple set logic can be computed as:

~~~text
MISSING = desired - observed
EXTRA   = observed - desired
MATCHED = desired intersect observed
~~~

However, set subtraction should only be used after **aligning scope, effective time, permission types, and data reliability**. Do not compare permissions in tenant A with tenant B, or yesterday's snapshot with a just-changed desired state without a consistency window.

### Step 6 – Assess Root Cause and Priority

Discrepancies may stem from provisioning failures, mapping errors, wrong sources, manual changes, expired records, or eventual consistency. Priority depends on:

- Excess vs. missing access; privileged vs. standard access.
- Active worker vs. terminated Leaver.
- Sensitive resources, customer data, or production environments.
- Blast radius of affected accounts and duration of discrepancy.
- Whether temporary containment via other security controls is possible.

### Step 7 – Controlled Remediation

Create appropriate tasks: grant valid missing permissions, revoke excess permissions, disable accounts, fix mappings, link owners, or request approvals. Every action must follow **policy, authority, and idempotency**; distinguish changes to human accounts from service workloads with production dependencies.

### Step 8 – Read Back and Close

After changes, **read back the observed state** once data is likely consistent, verify the discrepancy is gone, and store **`verifiedAt`** with evidence. If an API only reports accepted or the system is unobservable, keep the status as **PENDING/PARTIAL/UNKNOWN** with an owner and deadline instead of falsely marking success.

## 10. Relationship Between Reconciliation and Joiner–Mover–Leaver

### 10.1. Joiner: Verify the Right Person Gets the Right Access

At the Joiner stage, reconciliation answers:

- Have the IdP account and mandatory applications been created?
- Is the new account linked to the right `identityId`, or was a duplicate created?
- Do MFA and sign-in conditions comply with policy?
- Do granted roles match job needs without out-of-scope privileges?
- Was access enabled too early before the start date?

A Joiner who gets 4/5 accounts created successfully but is missing ERP should be recorded as **PARTIAL** per organizational criteria. If the newly created ERP account has unexpected admin privileges, that is **EXTRA_ACCESS**, and it cannot be marked complete even if the user can log in.

### 10.2. Mover: Detect Leftover Old Permissions

Movers typically do not change `employment status = ACTIVE`, yet department, project, manager, or role policies change. Reconciliation must compare the **new entitled permission set** against **all existing permissions**, rather than checking only that the new role was granted.

~~~text
Before Mover: {SupportReader, VPNBasic}
Approved after Mover: {FinanceReader, VPNBasic}
Actual: {SupportReader, FinanceReader, VPNBasic}

Conclusion: EXTRA_ACCESS = SupportReader
Not: "Mover succeeded because FinanceReader is present"
~~~

When ABAC policies use department, it is necessary to check the attribute the application actually reads, as tokens/sessions may retain old claims; updating IdP groups is not always sufficient to remove access across all resources.

### 10.3. Leaver: Prove Final Revocation

For Leavers, reconciliation must find **all linked accounts** as well as unlinked accounts likely belonging to the subject, then verify states:

- IdP has blocked new sign-ins as required.
- Applications have disabled/deprovisioned accounts or revoked appropriate entitlements.
- Cloud roles, VPN, SSH, keys, certificates, API tokens, or in-scope delegations have been handled.
- Valid sessions and refresh tokens are handled according to system capabilities.
- Direct grants or app-specific groups are not missed.
- Exceptions and incomplete tasks have an accountable owner.

**Leaver is not complete merely because HRIS marks TERMINATED or the IdP is disabled.** Completion conclusions must rest on the defined target scope and actual evidence, while transparently documenting observation limits.

### 10.4. Complex Permission Sources and Leaver States

A person may leave unit A while maintaining a valid relationship with unit B. If reconciliation sees **one terminated employment relationship** and automatically locks all accounts, it can disrupt valid access. Desired state must evaluate **each relationship and its corresponding permissions**, especially across legal entities or multiple contracts.

## 11. What Do IdP, SSO, SCIM, and RBAC/ABAC Provide to Reconciliation?

### 11.1. Identity Provider (IdP)

The IdP typically provides account details, activation status, groups, authentication methods, or session management events within its supported scope. This is critical data for checking enterprise accounts.

However, **the IdP does not automatically know all local accounts, roles, or independent tokens in SaaS apps**. Therefore, IdP reconciliation is only one piece of enterprise-wide reconciliation.

### 11.2. Single Sign-On (SSO)

SSO via OIDC or SAML lets applications trust the IdP for authentication. Reconciliation must note:

- An application may maintain a separate account even when logging in via SSO.
- Role/department claims may be stale in tokens or sessions issued before a Mover event.
- Some applications use **Just-in-Time provisioning** to create accounts on first login.
- Linking users by email can cause mismatches if an email changes or is reused.
- Successful sign-in does not prove application permissions conform to policy.

Reading groups from the IdP should be combined with checking target application mappings and effective entitlements when required.

### 11.3. SCIM

SCIM supports managing resources such as `User` and `Group` on compatible systems. It can assist in listing accounts, reading attributes, managing groups, and creating or disabling users.

**Limitations:** do not assume an application supports all capabilities, custom roles, sessions, or API tokens. The **`active`** attribute on a SCIM `User` resource describes the user's state in that system, not business employment status. A successful SCIM query also does not prove that all application permissions have been collected.

### 11.4. RBAC

**Role-Based Access Control** provides role–permission and role–user relationships. Reconciliation must compare both **directly assigned** roles and roles **inherited through groups or organizational structures** when permitted by the model. Comparing only direct roles can miss excess access from nested groups.

### 11.5. ABAC

**Attribute-Based Access Control** uses subject, resource, action, and context attributes. If department changes in HRIS while copies at the IdP or application remain stale, access may diverge from desired policy even if roles did not change.

An illustrative rule:

~~~text
PERMIT invoice.read WHEN
    subject.lifecycleStatus == ACTIVE
    AND subject.department == resource.ownerDepartment
    AND subject.hasApprovedRole("InvoiceReader")
    AND resource.classification <= subject.clearance
ELSE DENY
~~~

This is **pseudocode**, not a standard policy language. When verifying effective access, you need the **policy version**, attributes used, attribute sources, and observation time—not merely applying today's policy retroactively onto the past.

## 12. Reconciling Service Accounts and Workloads

**Non-human identities (NHI)** such as service accounts, bots, CI/CD pipelines, and workload principals require separate reconciliation. They usually lack an employment status record in HRIS.

Authoritative sources may be a **service registry, CMDB, deployment platform, secret inventory, or cloud identity inventory**. Check:

| Inspection item | Question |
| --- | --- |
| Service principal | Which workload uses it, and is the purpose valid? |
| Owner / owner team | Is there an active responsible person or team? |
| Credential | Are tokens/certificates/secrets still needed, expired, or overdue for rotation? |
| Permission | Do permissions exceed the workload's scope? |
| Environment | Is a production principal mistakenly used in dev? |
| Last usage / inventory | Are there signs of disuse; is usage telemetry reliable? |
| End-of-life | Has the workload been decommissioned while accounts/permissions remain? |

When an employee managing a workload leaves, **the employee's Leaver event** should not automatically delete a workload still serving production. Instead, **transfer ownership, remove the former owner's management access, evaluate secrets/credentials, and reconcile service permissions**.

For credentials, store only **identifiers, lifecycle metadata, and state evidence**—never put private keys or actual tokens into reconciliation reports.

## 13. Safety in Automated Discrepancy Remediation

A reconciliation tool authorized to update accounts across many systems can easily cause major blast radius if source data or mappings are wrong. **Detecting a discrepancy does not mean automatic remediation is always allowed.**

### 13.1. Classification by Automation Eligibility

| Scenario type | Automatable? | Conditions and warnings |
| --- | --- | --- |
| Grant approved missing access | Possibly | Confirmed identity link, latest source, valid scope and SoD |
| Revoke excess access after Mover | Can prioritize automation per policy | Correct account/role identification; manage exceptions and dependent permissions |
| Disable Leaver account | Often required per SLA | Distinguish multiple employment relationships, break-glass, and service accounts |
| Account without an identified owner | Should not auto-delete solely for no match | Investigate, assign owner, apply risk-appropriate safeguards |
| Out-of-band admin role in production | Requires rapid response | May temporarily block per playbook while reviewing source and permissions |
| Connector fails to read data | Cannot conclude account is absent | Retry, alert, keep `UNKNOWN` |
| Role changes on critical workloads | Policy-dependent | Check owner/dependencies, non-disruptive plan |
| Legitimate account with incomplete HRIS mapping | Needs review | Do not grant extra access; avoid accidental lockout with insufficient evidence |

**Restoring from an old snapshot is not always right.** When multiple JML events occur back-to-back, remediation tasks must recompute desired state from current sources rather than automatically restoring no-longer-valid permissions.

### 13.2. Preventing Loops and Competing Operations

If two connectors continuously "fix" the same attribute based on two different sources, a **reconciliation loop** occurs. You must:

- Define the **source of truth per attribute**, not just per overall system.
- Separate read direction from write direction; restrict writing back to HR sources outside authority.
- Use versioning or optimistic concurrency where platforms support it.
- Use idempotency keys, retry limits, and task history.
- Block stale workflows from restoring permissions after a Leaver event or a new security decision.
- When conflicts cannot be resolved, route an exception to an owner instead of running an infinite fix loop.

## 14. Temporal Consistency and Evidence Reliability

### 14.1. Eventual Consistency

An application may accept a SCIM PATCH at 08:00 yet take until 08:03 to reflect the change via its read API. Scanning at 08:00:10 still sees stale data.

This does not excuse ignoring discrepancies. Systems need **defined observation windows, risk-based deadlines, bounded retries, and overdue alerts**. Privileged permissions or urgent Leavers may require immediate containment controls rather than waiting for APIs to converge.

### 14.2. Five Timestamps That Should Be Stored

| Timestamp | Question |
| --- | --- |
| **effectiveAt** | When should the permission have changed? |
| **requestedAt** | When did IAM send the command? |
| **appliedAt** | When did the target report it was applied, if available? |
| **observedAt** | When was the target snapshot collected? |
| **verifiedAt** | When did IAM have sufficient evidence of a matching state? |

**Do not auto-populate `appliedAt = requestedAt`** when the API only returns "accepted." When the target does not report an application timestamp, keep it undetermined and use `observedAt`/`verifiedAt` with appropriate interpretation.

### 14.3. Unknown Is Not Absent

If APIs fail, results may look like:

~~~text
CRM account inventory: COMPLETE   -> 1500/1500 users
Cloud role inventory: INCOMPLETE   -> 2 pages failed
ERP permission list: UNAVAILABLE   -> API timeout

Conclusion:
  - CRM can be reconciled if data is sufficiently fresh.
  - Cannot assert Cloud and ERP have no excess permissions.
  - Must mark UNKNOWN, handle read failures, and retry.
~~~

If the system records "verified" when snapshots are incomplete, reports can mislead operations teams into **falsely believing access has been revoked**.

### 14.4. Stale, Duplicate, and Mid-Scan Changes

Reconciliation might start while HRIS is still ACTIVE, and a Leaver event arrives before the scan finishes. Before executing impactful remediation, **re-check the source version and desired state** or use consistency control mechanisms.

A late Joiner event must not recreate an account after a Leaver. Likewise, an old scan must not re-grant a role removed by a newer Mover event.

## 15. Reconciliation Algorithm Model

The following pseudocode illustrates the general flow:

~~~text
function reconcile(scope, runId):
    policyContext = loadApprovedPolicies(scope)
    authoritative = readAuthoritativeSources(scope)
    discovered = discoverTargetAccountsAndPermissions(scope)

    if not discovered.isCompleteOrWithinDefinedScope():
        recordRunStatus(runId, "INCOMPLETE")
        createOwnedException("DISCOVERY_FAILED", discovered.errors)
        return INCOMPLETE

    links = correlateAccounts(authoritative, discovered.accounts)

    for each ambiguousLink in links.ambiguous:
        createOwnedException("AMBIGUOUS_LINK", ambiguousLink)
        // Do not auto-assign an account with an unclear subject.

    desired = calculateDesiredAccess(
        authoritative,
        policyContext,
        links.verified
    )
    observed = normalizeTargetState(discovered, links.verified)

    discrepancies = compareByIdentityTargetTenantAndResource(
        desired,
        observed
    )

    for each gap in discrepancies:
        recordGap(runId, gap)
        if canAutoRemediate(gap, currentSourceVersion(), policyContext):
            task = planIdempotentChange(gap)
            executeWithAudit(task)
        else:
            routeToOwnerForReview(gap)

    refreshed = readBackAffectedTargets(discrepancies)
    verifyAgainstCurrentDesiredState(refreshed)
    return summarizedRunStatus()
~~~

**This is pseudocode**, not a specific library or API. A real system must handle large snapshots, pagination, scan schedules, missing data, source versioning, transaction boundaries, concurrency, API rate limits, retries, and credential protection.

### 15.1. Algorithm Pitfalls to Watch Out For

- Do not include unlinked accounts in an arbitrary identity's diff.
- Do not treat all existing permissions as the desired state.
- Do not use permissions granted in system A to infer full permissions in system B.
- Do not grant new permissions when only stale attribute sources exist or approvals are missing.
- Do not restore permissions after a security decision or Leaver event has taken effect.
- Do not mark "full match" without complete evidence for all mandatory targets.

## 16. Illustrative SQL Examples

The following tables are a **hypothetical model**, solely for understanding comparison logic.

~~~text
desired_entitlements:
  identity_id, tenant_id, target_system, entitlement_id,
  desired_state, effective_from, effective_until

observed_entitlements:
  snapshot_id, identity_id, tenant_id, target_system,
  entitlement_id, observed_state, observed_at

target_snapshots:
  snapshot_id, target_system, tenant_id, collected_at,
  is_complete
~~~

### 16.1. Finding Excess Access in Complete Snapshots

~~~sql
SELECT
    o.identity_id,
    o.tenant_id,
    o.target_system,
    o.entitlement_id,
    o.observed_at
FROM observed_entitlements AS o
JOIN target_snapshots AS s
  ON s.snapshot_id = o.snapshot_id
 AND s.target_system = o.target_system
 AND s.tenant_id = o.tenant_id
LEFT JOIN desired_entitlements AS d
  ON d.identity_id = o.identity_id
 AND d.tenant_id = o.tenant_id
 AND d.target_system = o.target_system
 AND d.entitlement_id = o.entitlement_id
 AND d.desired_state = 'PRESENT'
 AND d.effective_from <= o.observed_at
 AND (d.effective_until IS NULL OR o.observed_at < d.effective_until)
WHERE s.is_complete = TRUE
  AND o.observed_state = 'PRESENT'
  AND d.entitlement_id IS NULL;
~~~

This query only illustrates the principle of **observed PRESENT with no valid desired PRESENT at the same time and scope**. In real systems, entitlement data may arise from multiple relationships/approvals, approved exceptions, inherited roles, or unlinked accounts, requiring **accurate effective entitlement computation before querying**. If the desired table contains duplicates or snapshots lack full coverage, results will be unreliable.

### 16.2. Finding Valid Missing Access

~~~sql
SELECT
    d.identity_id,
    d.tenant_id,
    d.target_system,
    d.entitlement_id
FROM desired_entitlements AS d
JOIN target_snapshots AS s
  ON s.target_system = d.target_system
 AND s.tenant_id = d.tenant_id
 AND s.is_complete = TRUE
LEFT JOIN observed_entitlements AS o
  ON o.snapshot_id = s.snapshot_id
 AND o.identity_id = d.identity_id
 AND o.tenant_id = d.tenant_id
 AND o.target_system = d.target_system
 AND o.entitlement_id = d.entitlement_id
 AND o.observed_state = 'PRESENT'
WHERE d.desired_state = 'PRESENT'
  AND d.effective_from <= s.collected_at
  AND (d.effective_until IS NULL OR s.collected_at < d.effective_until)
  AND o.entitlement_id IS NULL;
~~~

You must select the **latest complete snapshot** per target/tenant within an acceptable window; the simple query above may produce duplicate rows across snapshots and does not replace handling **freshness, group inheritance, or locked account states**.

### 16.3. Absence in Desired Is Insufficient to Prove Invalid Access

The illustrative SQL queries assume the desired store already reflects **all valid entitlements**. If the desired store is missing approved exception permissions or an unimported permission group, the system must classify it as **missing governance data** or needing review, rather than immediately revoking in bulk.

## 17. Practical Scenarios: One Mover, One Leaver, and an Out-of-Band Account

### 17.1. Mover Leaving Old Permissions Behind

Employee **Lan** moves from Customer Support to Finance on 2026-11-20. HRIS updates, and IGA requests removing `CRM-Support` and granting `ERP-InvoiceRead`. ERP succeeds, while CRM returns 429 and has not removed the role.

| Check | Desired | Observed at 08:10 | Result |
| --- | --- | --- | --- |
| IdP department | Finance | Finance | MATCH |
| ERP InvoiceRead | PRESENT | PRESENT | MATCH |
| CRM SupportReader | ABSENT | PRESENT | EXTRA_ACCESS |
| VPN Basic | PRESENT | PRESENT | MATCH |

Reconciliation opens an **EXTRA_ACCESS** discrepancy, storing `effectiveAt`, target, error, and owner. After retries, CRM returns the role as absent and IAM reads back at 08:18. **The duration from Mover effective time to verified revocation** is recorded for the residual access metric.

### 17.2. Leaver Retaining a SaaS Account

Employee **Minh** leaves at 18:00. The IdP is disabled at 18:00, but a SaaS application was only wired for SSO and never integrated with a deprovisioning API. Reconciliation detects that the local account remains enabled with its old permission groups.

This must be handled via a connector or an owner-assigned manual task, checking sessions/tokens per application capability, then verifying the account and entitlements. Leaver cannot be marked complete merely because the IdP state is accurate.

### 17.3. Account Without a Clear Subject

During a Git system scan, account **`legacy-ops-17`** appears with no account link to any identity. Operations should not immediately delete this account just because no employee ID is found: it could be an integration service account or a break-glass account with its own workflow.

Reconciliation flags **UNLINKED_ACCOUNT**, restricts risk if needed per playbook, requires identifying an owner/purpose, and traces its creation source. Only when there is no valid business basis and proper revocation authority exists should the system disable it via a safe workflow.

### 17.4. What Makes the Three Scenarios Different?

The Mover scenario has a **clear identity link, clear desired state, and wrong observed state**: suited for controlled remediation. The Leaver scenario has an **access path unmanaged by the IdP**: requires expanding coverage. The Git scenario has an **unclear owner**: investigate before deciding to delete.

All three are called reconciliation, yet **the remediation depends on discrepancy type, verified data, and risk level**.

## 18. Audit, Security, and Privacy

A reconciliation run should record:

| Evidence category | Required content |
| --- | --- |
| **Scope** | Run ID, target, tenant, resources, filters, scan timestamps |
| **Sources** | Authoritative source, source version, policy/approval version |
| **Observation quality** | Pagination, freshness, completeness, connector errors |
| **Identity linking** | `identityId`, `targetAccountId`, correlation result, exceptions |
| **Discrepancies** | Desired/observed, gap type, risk level, `effectiveAt` |
| **Remediation** | Approver, tasks, request IDs, retries, status |
| **Verification** | Readback snapshot, `verifiedAt`, final result, evidence limitations |
| **Traceability** | Correlation ID linking JML events, policies, provisioning, reconciliation |

**Do not log passwords, tokens, private keys, recovery codes, or full identity document numbers.** Use `identityId` and protected references to minimize copying HR data.

Reconciliation systems often hold connectors with broad read or administrative permissions across many applications; therefore:

- Separate **read permissions for detection** from **write permissions for remediation** where architecture allows.
- Use service identities with owners, least privilege, and securely managed credentials.
- Protect logs and snapshots from unauthorized modification with proper access control and retention.
- Monitor for out-of-scope runs, excessive personal data collection, and bulk remediation actions.
- Apply approvals or change-rate limits for high-risk remediation.

## 19. Operational and Reconciliation Quality Metrics

| Metric | Definition to clarify | Value |
| --- | --- | --- |
| **Coverage** | Percentage of targets/tenants/accounts in scope that were scanned and readable | Reveals where blind spots exist |
| **Inventory completeness** | Portion of data confirmed fully collected per target mechanism | Prevents false inferences from partial snapshots |
| **Freshness** | Age of snapshots/sources against acceptable limits | Detects stale data |
| **Match rate** | Percentage of accounts/permissions matching desired within eligible scope | Tracks drift levels |
| **Unlinked account count** | Number of accounts not linked to a valid identity/owner | Reduces ungoverned areas |
| **Extra access count** | Number of confirmed excess permissions with sufficient evidence | Measures privilege creep/residual access |
| **Missing access count** | Number of valid permissions still missing | Measures onboarding quality |
| **Time to detect** | From when wrong access could begin to when it is detected | Evaluates monitoring speed |
| **Time to remediate** | From detection to `verifiedAt` of the fix | Evaluates remediation efficiency |
| **Leaver deprovision latency** | From Leaver `effectiveAt` to `verifiedAt` of revoked access | Measures potential residual access window |
| **Overdue exceptions** | Unresolved discrepancies past policy deadline | Focuses on backlog risk |
| **False positive rate** | Discrepancies misclassified due to data/semantics | Improves mapping quality |
| **Service identity ownership** | Percentage of workloads/connectors with a valid active owner | Reduces unaccountable principals |

**Do not use a high match rate to mask a single excess privileged permission.** One production admin account discrepancy can be more dangerous than hundreds of ungranted standard permissions. Dashboards should break down metrics by **risk level, system, Leaver status, freshness, and data completeness**.

## 20. Reconciliation Implementation Checklist

| Question | Required outcome |
| --- | --- |
| Are authoritative sources defined for employees, contractors, and service identities? | Clear data ownership and per-attribute rules |
| Is desired state defined independently of observed state? | RBAC/ABAC policies, approvals, and effective dates |
| Is there a stable per-tenant identity–account map? | Linked IDs, duplicates, and exceptions handled |
| Are ownerless accounts detected? | Inventory and account correlation workflow |
| Do connectors read complete users, groups, and app permissions? | Capability matrix and explicit limitations |
| Are snapshot completeness and freshness checked? | `UNKNOWN` when unobservable |
| Are account status, entitlements, and sessions distinguished? | Multi-layer model, no false conclusions from IdP |
| Is excess access detected after Mover? | Desired–observed diff, old permissions revoked |
| Are Leaver accounts and access checked across all in-scope systems? | Per-target deprovisioning evidence |
| Are multiple employment relationships handled? | Relationship-scoped permissions, avoiding mistaken full lockouts |
| Are direct roles, inherited groups, and ABAC controlled? | Appropriate effective access analysis |
| Are duplicate, late events and stale jobs prevented? | Idempotency, version guards, and current-state checks |
| Are discrepancies classified by risk? | Priority, owner, deadline, escalation |
| Is auto-remediation sufficiently justified? | Verified links, policies, approvals, blast-radius limits |
| Is post-remediation verification performed? | Readback, `verifiedAt`, and audit |
| Do service accounts have valid owners? | Service registry, owner transfers, credential reviews |
| Are connector credentials and snapshot data protected? | Least privilege, secret management, retention |
| Is there sufficient evidence to explain "MATCH" or "UNKNOWN"? | Run ID, scope, timestamps, completeness, and sources |

## 21. Common Misconceptions

1. **"SCIM synced successfully, so all permissions are right."** You must read back groups/roles/entitlements at the target system and check permissions outside SCIM scope.
2. **"IdP is disabled, so Leaver is complete."** Applications may still have local accounts, sessions, or independent tokens.
3. **"Account not seen in API means the account does not exist."** The API may have missed pages, lacked permissions, or timed out.
4. **"Unmatched accounts are definitely orphans and should be deleted immediately."** You must determine owner, account type, and business basis.
5. **"Desired access equals all existing permissions."** Desired state must be computed from approved sources and policies.
6. **"Just grant the new role after Mover."** You must remove old permissions that are no longer appropriate.
7. **"IdP group permissions equal effective access in every app."** Mappings, local roles, tokens, ACLs, and ABAC may differ.
8. **"Automated reconciliation is always safe."** Faulty source data or account linking can trigger widespread erroneous edits.
9. **"One snapshot is enough for any investigation."** You need timestamps, scope, change history, and evidence of actual permissions.
10. **"Reconciliation only runs when users report errors."** It must combine post-JML, event-driven, periodic, and risk-based runs.

## 22. Self-Assessment Questions

1. How does reconciliation differ from provisioning? Is an HTTP success response enough to confirm permissions are right?
2. Why separate **authoritative**, **desired**, **observed**, and **effective** states?
3. An moves from Support to Finance and receives `FinanceReader` while still keeping `SupportReader`. What type of discrepancy arises?
4. Why should email not be used as the sole key to reconcile accounts across HRIS, IdP, and SaaS?
5. A connector fails to read 2 out of 5 user pages. Can we conclude the missing users were deleted? What state should be recorded?
6. When SCIM `User.active = false`, which access paths still need separate evaluation?
7. A person ends a contract with legal entity A but still works at entity B. Why should all accounts not be locked by default?
8. A Git account has no `identityId`. What must be done before deciding to delete it?
9. Why can an ABAC policy make wrong decisions even when RBAC roles are right?
10. If remediation grants a new role just as HRIS emits a Leaver event, what safeguard prevents the role from being restored?
11. When the owner of a service principal leaves, which relationships and credentials should reconciliation evaluate?
12. Which metrics and evidence prove a Leaver was sufficiently revoked across in-scope systems?

## 23. Takeaways

**Reconciliation is the control loop verifying whether actual account states and permissions match authorized states.** It requires **authoritative sources, accurate identity linking, desired state from policies/approvals, sufficiently fresh and complete observed state, comparison, discrepancy handling, and evidence readback**.

In the **Joiner–Mover–Leaver** lifecycle, reconciliation detects uncreated accounts on Joiner, unrevoked old permissions on Mover, and lingering accounts/sessions/resource paths on Leaver. **IdP/SSO, SCIM/API, RBAC/ABAC, service identity governance, and auditing** play distinct roles, so one layer's result must not be used to extrapolate the entire system. Distinguishing **MATCH, DISCREPANCY, and UNKNOWN**, remediating by risk level, and re-verifying are foundational to reducing **orphan accounts, privilege accumulation, and residual access**.
