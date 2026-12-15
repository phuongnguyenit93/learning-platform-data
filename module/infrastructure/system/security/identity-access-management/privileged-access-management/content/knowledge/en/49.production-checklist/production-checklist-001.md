# Privilege Inventory Completed

## 1. Checklist Objective

Before moving a system or a PAM rollout into production, the operations team must be able to answer: **which person or workload can perform privileged actions, on which resources, via which access paths, who is accountable, and how fresh is this evidence?**

A privilege inventory is an inventory of special access relationships. It covers accounts, groups, roles, assigned permissions, privilege escalation capabilities, and access paths to sensitive systems. A list of accounts in the vault is only part of the inventory: an account may already be in the vault yet still hold permissions outside the intended scope; a workload may not hold a long-lived password yet still be able to assume an administrative role.

The "Privilege inventory completed" item is marked complete when there is sufficient data to support decision-making, reconciliation has been performed, and an owner has verified it. A successfully exported file or a discovery screen showing many accounts is not enough to conclude completion.

After this lesson, learners will be able to:

- Define the inventory scope and the unit of data to track.
- Distinguish between identity, credential, assigned permission, and effective usable permission.
- Build an inventory for human accounts, service accounts, and workloads.
- Detect gaps by reconciling multiple sources.
- Prepare evidence and a decision of pass, fail, or bounded exception acceptance for the production gate.

In this lesson, system names, IDs, timestamps, and verification thresholds are design examples. Organizations must define scope, data freshness, and approval criteria suited to their own systems.

## 2. What to Inventory: Permission Relationships, Not Just Account Names

### 2.1. A Practical Definition of Privilege

A permission should be considered in the PAM inventory if it enables controlling systems, reading or modifying sensitive data, altering protection mechanisms, or granting equivalent permissions to another identity. Examples:

- Administering operating systems, databases, network devices, or control planes.
- Reading, issuing, modifying, or recovering critical secrets and keys.
- Creating roles, modifying policies, or adding members to administrative groups.
- Modifying pipelines, artifacts, or deployment configurations that can impact production.
- Disabling logging, modifying retention, altering alerts, or deleting evidence.
- Restoring backups, accessing snapshots, or controlling recovery infrastructure.
- Impersonating, assuming a role, or modifying a workload that already holds higher privileges.

Not every account with `admin` in its name has high privilege, and not every high privilege resides in an account with an obvious name. Classification must be based on capability and blast radius.

### 2.2. Separating Commonly Confused Concepts

| Concept | Question to Answer | Example |
| --- | --- | --- |
| Identity, principal | Who or what component does the system recognize? | On-call engineer, application service principal |
| Target account | Where does the identity log in or execute? | Local account on a server |
| Credential | What authentication material is used? | SSH key or secret reference in the vault |
| Grant, membership | What permission-granting relationship exists? | Group member assigned an operations role |
| Effective permission | After inheritance and conditions, what can it do? | Restart a group of production services |
| Access path | How is the target reached? | Via bastion, PAM broker, or direct API |
| On-demand / eligible permission | What permissions can be activated or assumed? | Eligible role that becomes active only after JIT approval |

One principal can have many credentials; one credential can be copied or used outside its intended scope; one principal can have multiple grants across many targets. Therefore, credential counts cannot substitute for identity counts or permission relationship counts.

### 2.3. Recommended Inventory Unit

The foundational unit is an **explainable permission relationship**:

```text
Principal with stable ID
  -> direct grant / group / role / trust
  -> set of actions and resource scope
  -> conditions, duration, and permission state
  -> access paths
  -> owner, evidence, and verification timestamp
```

In an actual data system, identities, resources, grants, and evidence can be stored in separate tables and linked by ID. Everything does not have to be flattened into one very long row. What is mandatory is tracing the relationship back without losing its origin or conditions.

If a group grants permissions across 20 servers, you can store a single grant with a defined resource scope and store the membership list separately. However, reporting must clearly distinguish "one grant across a resource set" from "20 covered resources," avoiding mixing the two denominators.

## 3. Lock Down Scope Before Discovery

### 3.1. Build a Scope Register Independent of Scan Results

First, compile the list of systems expected to be included in the assessment. Sources may include the asset inventory, service catalog, cloud account list, deployment architecture, and owner confirmations. Only then should you reconcile against discovery data.

If you only use scanned systems as the denominator, an unconnected system disappears from the report and coverage may look like 100%. Unqueried resources must remain visible with an unverified status.

| Scope Category | Permissions to Look For | Common Blind Spots |
| --- | --- | --- |
| Directory and IdP | Administrative groups, roles, nested memberships | External principals or account recovery permissions |
| Windows/Linux servers | Local admin, sudo, operations roles, SSH trust | Local accounts not managed through directory |
| Databases | Admin roles, owners, sensitive data read access | Role reassignment or data restore permissions |
| Cloud and container platforms | Roles, policies, trusts, workload identities | Eligible roles, inherited scopes, cross-domain role assumption |
| Vault and PAM platform | Admin permissions, secret read, policy modification | Users who can modify their own controls |
| CI/CD and artifact repositories | Permissions to edit pipelines, runners, releases, deployments | Users modifying pipelines to leverage workload privileges |
| Network devices and management infrastructure | Admin accounts, centralized management paths | Local accounts or fallback access paths |
| Backup and recovery | Restore permissions, snapshot read, key management | Paths to extract data outside running systems |
| Vendors | Federated accounts, vendor groups, remote access | Expired contracts with lingering membership |
| Break-glass | Emergency identities, activation process, custodians | Permissions always present despite no recent sessions |

Not every row applies to every rollout. Any out-of-scope item must have a clear rationale, owner, and boundary; never use `N/A` to mask an unchecked item.

### 3.2. Define Sufficiently Specific Boundaries

The scope should record:

- Environment: production, disaster recovery, or staging with a path impacting production.
- Relevant tenants, accounts, subscriptions, clusters, sites, and network zones.
- Resource types, explicit lists, or resource selection rules.
- Human accounts, machine accounts, service accounts, workloads, and vendors.
- Direct, inherited, activatable (eligible), and emergency permissions.
- Snapshot timestamp, observation window, and data sources used.
- Approved exclusions along with review expiration dates.

A pipeline located in a development environment that can deploy to production still creates a privileged path into production. Security boundaries must follow impact capability, not just environment labels.

## 4. Minimum Information Set for the Inventory

### 4.1. Required Field Groups

| Group | Illustrative Fields | Relevance at Gate Review |
| --- | --- | --- |
| Identification | `record_id`, `principal_id`, `target_id`, `grant_id` | Stable linking and preventing duplicates from renames |
| Identity source | `identity_source`, `principal_type`, `display_name` | Distinguishes local, directory, workload, and vendor |
| Scope | `environment`, `resource_scope`, `target_type` | Clarifies what the permission affects |
| Permission | `role_ref`, `grant_path`, `capabilities`, `conditions` | Explains direct, inherited, and conditional access |
| State | `assignment_state`, `valid_from`, `valid_until` | Distinguishes standing, eligible, and time-bound active |
| Access path | `access_paths`, `pam_coverage` | Shows both controlled paths and remaining paths |
| Credential | `credential_type`, `credential_ref`, `rotation_owner` | Links credential management without copying secrets |
| Accountability | `business_owner`, `technical_owner`, `reviewer` | Identifies who justifies need and who reviews |
| Need, risk | `purpose`, `criticality`, `risk_disposition` | Sets priority and remediation decisions |
| Evidence | `evidence_refs`, `observed_at`, `verified_at` | Proves which state the conclusion relies on |
| Lifecycle | `review_due_at`, `change_ref`, `exception_ref` | Keeps the inventory accurate after acceptance |

This is an illustrative schema for designing an inventory, not a requirement to change lesson metadata schemas.

### 4.2. Use Stable IDs and Preserve Name Context

Do not rely solely on `username` as a unique key. Two servers may both have an account named `root`; one person may have a standard account and an admin account; role names may collide across two tenants.

For example, a local account identifier key should be bound to the source system and resource identifier. If the platform provides a suitable immutable ID or object ID, store that ID while keeping `display_name` for human readability. When a resource is recreated, determine whether it is the same logical entity or a new instance before merging history.

Deduplication does not mean deleting distinct records simply because they share a display name. Conversely, the same grant observed through two sources must be linked via evidence to avoid counting it as two independent permissions.

### 4.3. Do Not Store Secret Values in the Inventory

The inventory may store credential references, authentication types, management locations, and rotation status. Do not store passwords, private keys, live tokens, recovery codes, or connection strings containing secrets.

Inventory data itself remains sensitive because it maps administrative paths and control gaps. Read, write, and export permissions and evidence protection must be enforced accordingly. An evidence link is only valuable if reviewers are granted appropriate access to read it.

## 5. Collect and Reconcile Using a Repeatable Process

### Step 1 — Confirm Sources and Collection Permissions

For each source, record the owner, query scope, timestamp, filters, and connection status. Use approved query mechanisms, preferring appropriate read-only permissions. Never treat a tool returning no data as proof that no permissions exist.

At least four outcomes must be distinguished: query succeeded with data; query succeeded and confirmed no matching objects; query failed or lacked permissions; source not connected. The last two outcomes are gaps requiring remediation.

### Step 2 — Collect Complementary Datasets

Identity sources show which principals exist and which groups they belong to. Target configurations show which roles or permissions are applied. PAM data shows which accounts and access paths are managed. Logs show observed actions over a given time window.

No single source answers every question on its own. A valid PAM session does not prove the target has blocked all direct paths. Absence of usage logs does not prove a grant has been revoked.

### Step 3 — Normalize and Expand Permission Relationships

Normalize environments, IDs, principal types, and timestamps; keep raw values in evidence or source fields for reconciliation. Expand nested memberships, inherited roles, and trusts identified within scope.

Separate **potential permissions** from **active permissions at snapshot time**. For JIT, capture eligible principals, activation policies, and relevant activations. Scanning only active memberships causes the inventory to miss permissions that can be assumed immediately after the inventory check.

Effective access may depend on deny rules, access conditions, resource scope, multi-layer policies, and time limits. If it cannot yet be fully computed, mark `effective_access_unverified` or document verification limits; do not turn a simple union of roles into a definitive assertion.

### Step 4 — Reconcile Discrepancies

```text
In-scope resources
    vs. successfully queried resources
        -> discovery gap

Administrative grants at target
    vs. permission relationship inventory
        -> unrecorded grant

Permission inventory requiring PAM control
    vs. accounts / access paths managed by PAM
        -> onboarding or coverage gap

Principals with permissions
    vs. owner directory and HR / workload lifecycle
        -> unowned or no-longer-needed permission

Privileged activity observed in logs
    vs. inventory at the time of activity
        -> unexplained activity
```

Reconciliation must use matching identifiers and timestamps. A grant created right after a snapshot does not prove the old snapshot wrong; it proves an update mechanism is needed. However, if a permission existed prior to the snapshot and the inventory source missed it, that is a coverage failure.

### Step 5 — Require Owner Confirmation

The business owner confirms business need and impact level; the technical owner confirms provisioning method, access paths, and dependencies; the reviewer inspects evidence per organizational process.

For service accounts, a department name or a departed employee is not a useful operational owner. There should be an accountable team with contact channels, backup personnel, and a handover process. Shared accounts must still have an account owner as well as a way to attribute individual users per session where applicable.

### Step 6 — Triage Each Discrepancy and Close Evidence

Each discrepancy must have a status, assignee, and due date. Useful dispositions include: verified valid permission; permission requiring adjustment; unverified object; permission to revoke; active exception.

Recording "to revoke" in the inventory does not mean the permission has already been revoked. Once changes are executed via the proper change process, re-read the target source and update evidence to close the item. Do not disable service accounts merely to make reports look clean without assessing dependencies and recovery plans.

### Step 7 — Lock the Baseline for Production Gate Review

Attach the snapshot version, scope, timestamp, reconciliation report, and owner confirmations to the go-live package. Afterward, maintain live data via change events and scheduled discovery. A baseline describes a point in time for review; it does not replace an operational inventory.

## 6. Example of an Explained Permission Record

The following example describes an application deployment workload. Credential fields are illustrative references only and contain no secrets.

```yaml
record_id: inv-rel-0042
principal:
  id: workload:deploy-order-prod
  display_name: order-prod-deployer
  type: workload
  identity_source: ci-identity-provider
target:
  id: cluster:commerce-prod
  environment: production
  resource_scope: namespace/orders
grant:
  id: grant:orders-release
  role_ref: role:namespace-release
  grant_path:
    - workload:deploy-order-prod
    - federated-trust:order-release
    - role:namespace-release
  capabilities:
    - update-approved-workloads
    - read-deployment-status
  assignment_state: eligible
  conditions:
    - subject-must-match-approved-release-job
    - audience-must-match-deployment-service
  max_session_minutes: 20
access:
  paths:
    - ci-runner-to-cluster-api
  pam_coverage: alternative_workload_control
credential:
  type: short_lived_federated_token
  reference: identity-config:order-release-federation
  static_secret_present: false
ownership:
  business_owner: team:order-service
  technical_owner: team:platform-release
  reviewer: team:access-governance
purpose: Deploy approved versions of the order service
verification:
  observed_at: '2026-11-26T08:00:00Z'
  verified_at: '2026-11-26T09:00:00Z'
  effective_access_state: verified_for_documented_conditions
  evidence_refs:
    - evidence:release-trust-snapshot-042
    - evidence:cluster-role-binding-042
    - evidence:release-permission-check-042
lifecycle:
  review_due_at: '2026-12-26T09:00:00Z'
  change_ref: change:example-042
  exception_ref: null
```

Three takeaways from reading this record:

1. This is a machine identity that can assume permissions conditionally; even without holding an active token, it must be inventoried.
2. Permissions are scoped to a namespace and release job; role name alone does not prove scoping—evidence of policy, binding, and trust is required.
3. The workload follows machine-oriented controls rather than human interactive sessions. The `alternative_workload_control` value is only a classification; control sufficiency must be verified at the corresponding gate.

Maximum session duration does not imply immediate revocation across all layers. The inventory must reflect actual platform timing and mechanisms, including credentials or sessions issued prior to a policy change.

## 7. Pre-Go-Live Reconciliation Example

A hypothetical service has six systems in review scope: a directory, two servers, one database, one pipeline, and one vault. All six are queried successfully. After normalization, the team identifies eight permission relationships to evaluate.

| ID | Permission Relationship | Initial Inspection Result | Disposition |
| --- | --- | --- | --- |
| R1 | SRE group assumes operations role on Server A | Has owner, scope, and JIT evidence | Verified |
| R2 | Local admin on Server A | Has owner, linked to PAM | Inventory verified; PAM gate evaluated separately |
| R3 | Application service account on DB | Holds broader permissions than stated need | Fully recorded, routed for over-privilege remediation |
| R4 | Release workload assumes deploy role | Trust and scope explained | Verified |
| R5 | Break-glass account on vault | Has owner and management record | Verified; drill gate evaluated separately |
| R6 | Vendor group administering Server B | Membership exists, no confirmed owner | Failed owner requirement |
| R7 | DB backup read role | Has owner, missing actual scope evidence | Unverified |
| R8 | Group editing release pipeline | Initially missing from inventory file | Added and production-impact path verified |

The team collected 6/6 systems and recorded all 8/8 discovered relationships. Yet those two numbers do not make R6 and R7 disappear. Reviewers must clearly see the missing owner and unexplained capabilities.

R3 illustrates the boundary between gates: an inventory can accurately document an unsafe permission. Passing "inventoried" does not by itself prove least privilege is met. Still, risk findings from the inventory must feed into the overall go-live decision rather than being ignored because they belong to another checklist item name.

If rollout policy requires all high-risk production permissions to have a confirmed owner and verification, R6 or R7 can block the gate until remediated or handled via an approved exception mechanism. Never mark `PASS` simply because a record exists.

## 8. Inventory Acceptance Criteria

The checklist should be completed with evidence links, verifiers, and timestamps rather than simple checkmarks.

| Criterion | Minimum Inspectable Evidence | Failure Indicators |
| --- | --- | --- |
| Scope locked | System list and permission types, signed off by owner | Only a list of whatever the scan tool found |
| Discovery sources have clear status | Collection results, timestamps, filters, and errors | Failed source recorded as zero accounts |
| Identities have stable IDs | Source IDs and target account mappings | Merging all same-named accounts into one person |
| Permissions explained | Roles, grant paths, scope, and conditions | Only an `admin=yes` column |
| Direct and inherited access included | Snapshots of memberships, bindings, relevant policies | Ignoring nested groups or trusts |
| Eligible and emergency access included | List of activatable roles and break-glass accounts | Counting only currently active sessions |
| Non-human and vendor included | Workloads, service accounts, external principals | Inventorying employees only |
| Owner and need confirmed | Confirmation from accountable teams | Empty or stale owner |
| Access paths recorded | Diagrams or lists of admin paths and control status | Assuming vault onboarding eliminates all other paths |
| Sources reconciled | Discrepancy reports across assets, targets, PAM, and logs | Separate files per source with unmatched IDs |
| Gaps have decisions | Issues or exceptions with owner and due date | Unassigned red rows or indefinite exceptions |
| Baseline and maintenance exist | Acceptance snapshot, review schedule, update triggers | One-time file created before go-live |

### 8.1. Distinguishing Pass, Fail, and Exception

- **Pass:** data and evidence meet the defined criteria for the review scope.
- **Fail:** gaps exceed allowable thresholds, e.g., failing to query a critical system or lacking an owner for an administrative permission.
- **Approved exception:** follows the organization's authorized mechanism, with narrow scope, rationale, authorized approver, compensating controls, owner, expiration date, and remediation plan.

An exception does not turn an unverified permission into a verified one. Reporting must preserve both technical fact and risk acceptance decisions. If a criterion is mandatory with no exceptions allowed, operators must not invent an exception by relabeling.

## 9. Measuring Coverage Without Creating a False Sense of Security

### 9.1. Separate Metrics with Different Denominators

```text
Collection coverage
  = number of in-scope systems successfully queried
    / total number of in-scope systems

Owner coverage
  = number of permission relationships with valid confirmed owner
    / total number of permission relationships under review

Verification coverage
  = number of permission relationships explained and verified per criteria
    / total number of permission relationships under review

Freshness coverage
  = number of permission relationships with evidence within freshness window
    / total number of permission relationships under review
```

"Total number of permission relationships under review" is the set known after discovery and reconciliation, not proof that every possible permission is known. Reports must always state source coverage and known limitations.

In the eight-relationship example, if seven relationships have confirmed owners, owner coverage is 7/8 = 87.5%. If R7 lacks sufficient verification evidence, report verification coverage separately rather than substituting owner coverage.

Do not average percentages into a single score that masks critical systems. Ten inventoried low-risk systems do not offset one unqueried production control plane.

### 9.2. Freshness Depends on Permission Type and Change Events

Freshness windows should reflect rate of change and blast radius. A membership changing multiple times daily requires a different update mechanism than a largely static device inventory.

Even a freshly taken snapshot can become stale immediately after a major change. Events such as creating new admin permissions, altering trusts, transferring owners, onboarding vendors, or opening new access paths should trigger re-verification. Periodic review schedules supplement change triggers; they do not replace them.

### 9.3. Handling Zero-Data Cases

If the denominator is 0, do not automatically report 100%. Record "not applicable" when it is verified that the permission type does not exist in scope; record "unverified" if the source has not yet produced data. These two states carry different governance meanings.

## 10. Keeping the Inventory Accurate in Production

### 10.1. Tie Into the Provisioning Lifecycle

Permission provisioning or modification workflows should create or update inventory relationships alongside ticket, owner, scope, and duration. Revocation workflows must update status only after verification at the target.

Triggers to watch:

- Employee onboarding, role transfer, offboarding, or on-call rotation changes.
- Creation, ownership transfer, or decommissioning of a service/workload.
- Role creation, policy edits, scope expansion, or trust changes.
- Granting, activating, extending, or revoking JIT access.
- Vendor onboarding, contract changes, or end of support.
- Credential changes, authentication method shifts, or vault changes.
- Resource creation, restoration, recreation, or decommissioning.

Ephemeral resources can be governed via templates and event snapshots, while still requiring clarity on which identities can affect that resource class and how to trace back to a specific instance during an incident.

### 10.2. Drift Detection

Drift is divergence between actual permission state and expected or approved state. Scheduled and event-driven discovery detects out-of-band grants, invalid owners, or new access paths.

```text
On permission change or scheduled reconciliation:
  capture snapshots of in-scope sources
  normalize IDs and timestamps
  compare against baseline / approved changes
  if unexplained grant exists:
    create investigation item with owner and priority
    store evidence, detection time, and blast radius
  close item only after verification and valid disposition
```

This is illustrative logic for inventory governance. Automated revocation or permission alteration is a separate action that must be designed independently based on dependencies and operational workflows.

### 10.3. Retain Enough History for Investigations

Do not keep only current state. Investigating a past session requires reconstructing the principal, membership, scope, and owner at that point in time. Retain change history or snapshots per organizational policy along with source, effective timestamps, and observation timestamps.

`observed_at` indicates when the system saw the data; effective timestamps indicate when the permission was valid. These two timestamps can differ due to synchronization lag. Preserve this distinction to avoid attributing past activity based on current membership.

## 11. Common Mistakes That Undermine the Checklist

| Common Practice | Why It Causes Distortion | How to Fix in the Inventory |
| --- | --- | --- |
| Exporting vault account list and closing checklist | Misses non-vaulted permissions and direct paths | Reconcile target configurations and asset catalogs |
| Searching only for names containing `admin` | Names do not reflect actual capabilities | Classify by capability, grant, and scope |
| Treating assigned role as full effective access | Misses inheritance, trusts, denies, and conditions | Record grant path and verification level |
| Inventorying only human accounts | Misses workload privileged paths | Maintain distinct principal types and owners for non-human |
| Skipping eligible roles because they are inactive | Misses permissions assumable in the near future | Store eligibility and activation separately |
| Marking the initial requester as owner | Requesters may not hold operational accountability | Obtain confirmation from the current owning team |
| Deleting records for resources that failed queries | Artificially inflates coverage | Keep resources in denominator and log error |
| Concluding no privilege exists due to empty logs | Confuses usable capability with observed activity | Verify grants; use logs as supporting evidence |
| Copying secrets into spreadsheets for convenience | Creates additional credential exposure points | Use references and enforce evidence access controls |
| Treating record existence as passing controls | Conflates knowing permissions with reducing risk | Track inventory, PAM coverage, and risk remediation separately |

## 12. Practice Exercise: Preparing the Acceptance Package

### 12.1. Scenario

Your team is preparing to launch PAM for a production service. The scope register contains ten systems. The discovery tool successfully queries nine systems; one standby server is unreachable.

Data from the nine systems reveals 24 permission relationships. Of these, 21 have confirmed owners, two vendor accounts lack an identified current owner, and one service account has an owner but unverified scope. The vault holds credentials or references for 18 relationships. There is one workload using federation and one group with JIT eligible access.

Counts for vault, workload, and JIT must not be assumed disjoint; IDs must be checked to see which relationships belong to which sets.

### 12.2. Required Outputs

1. A ten-system scope table where the standby server remains listed with a collection-failed status.
2. An inventory of the 24 discovered relationships, explicitly flagging missing owners and unverified scope items.
3. A discrepancy report across target permissions, inventory, and PAM-managed sets, explaining workload and JIT separately.
4. A list of missing evidence, assignees, due dates, and re-evaluation criteria.
5. A gate decision based on scenario criteria rather than vault account count alone.

### 12.3. Evaluation Hints

Collection coverage is 9/10 = 90%. Owner coverage across discovered relationships is 21/24 = 87.5%. You cannot conclude the 24 relationships are complete because one system remains uninventoried.

You cannot immediately deduce "PAM coverage = 18/24" as a control pass rate: you must know which relationships require PAM, whether the credential actually binds to that grant, and whether associated access paths have been verified. Federation may fit the workload, yet it still requires documentation and verification of assumption conditions.

If the standby server or unowned permissions fall into high-risk categories mandatory for pre-go-live verification, the current decision is fail. A strong package pinpoints exactly what remains to reach pass rather than deleting hard rows or changing the denominator.

## 13. Concise Sign-Off Template for Production Gate

```text
CHECKLIST: Privilege inventory completed
Scope / baseline version:
Snapshot timestamp and freshness window:
Source list and collection status:
In-scope systems / collected systems:
Discovered permission relationships / verified relationships:
Relationships with confirmed owners:
Unexplained grants, access paths, or sources:
Evidence and reconciliation reports:
Approved exceptions, approver, compensating controls, and expiration:
Items routed to other gates:
Owner accountable for maintaining inventory:
Reviewer / sign-off timestamp:
Result: PASS / FAIL / UNDER APPROVED EXCEPTION
Conditions required for re-evaluation:
```

This template helps operations present an auditable conclusion. The value of an inventory lies in explaining every critical permission relationship and exposing gaps; row counts are meaningful only alongside scope, timestamps, and evidence.
