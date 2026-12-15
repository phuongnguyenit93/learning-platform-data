# Defining Account Scope in IAM Program Design

In an **Identity and Access Management (IAM)** program, "identity lifecycle management" is only effective if the organization knows precisely **which accounts must be managed, where they reside, whom they belong to, and which controls must be applied**. Defining that boundary is called **account scope**.

An employee may hold accounts in an Identity Provider (IdP), SaaS applications, internal systems, source code repositories, and databases. When they transfer departments or leave the company, merely disabling the IdP account does not necessarily revoke local accounts, API keys, or direct administrative privileges in other systems. Conversely, routing every account into the same provisioning workflow can disrupt service accounts or emergency recovery accounts.

This lesson belongs to the **IAM Program Design** chapter of topic **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE**. Its focus is defining account governance boundaries within the **Joiner–Mover–Leaver (JML)** model, connecting IdP, SSO, SCIM, RBAC/ABAC, service accounts, auditing, and the goal of reducing residual access.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain account scope and distinguish it from identity source, identity scope, entitlement scope, and OAuth scope.
2. Classify accounts by owning subject, system type, privilege tier, environment, and management method.
3. Build an **account inventory** and **scope matrix** specifying scope, owner, lifecycle events, provisioning/deprovisioning method, and reconciliation evidence.
4. Design control boundaries for user accounts, privileged accounts, service accounts, machine identities, shared accounts, and emergency accounts.
5. Determine phased rollout scope based on risk, establish time-bound exceptions, and verify actual IAM coverage.

## 2. What Is Account Scope?

**Account scope** is the set of technical accounts and related associations that an IAM program designates as its responsibility to **inventory, correlate to identities/owners, enforce lifecycle policies on, manage permissions for, and monitor** within a specific organizational, system, or rollout boundary.

A good account scope must answer five questions:

- **What:** Which account types, including user accounts, admin accounts, service accounts, API keys, and workload identities?
- **Where:** In which tenants, applications, subscriptions, projects, servers, or environments do the accounts exist?
- **Who/What owns it:** Which human, partner, service, or workload is the account tied to? Who holds business and technical accountability?
- **When:** Which events create, modify, lock, disable, delete, or review the account?
- **How:** Which mechanisms execute, verify, and store evidence for those actions?

**Distinguishing closely related concepts:**

| Concept | Core Question | Example |
|---|---|---|
| **Identity scope** | Which identity entities fall under IAM? | Employees, contractors, partners, customers, workloads. |
| **Identity source** | Which system has authority to confirm identities and lifecycle attributes? | HRIS is the source for employment status; service catalog is the source for workload owners. |
| **Account scope** | Which specific accounts must be inventoried and managed? | Employee accounts in SaaS A, Linux admin accounts, data-sync robots. |
| **Entitlement scope** | Which groups, roles, and permissions must be granted, revoked, or reviewed? | Group `finance-read`, role `billing-admin`, secret-read permission. |
| **Authentication/SSO scope** | Which applications and accounts use centralized authentication? | Accounts signing in via SAML or OIDC. |
| **OAuth scope** | Which permissions are requested/granted to an authorization token in the OAuth protocol? | `read:profile`; this is not the IAM program's account inventory scope. |

An account can be in **account scope** even if it cannot yet authenticate via SSO or does not yet support SCIM. For example, a local administrative account on a server may still need to be inventoried, bound to an owner, placed under PAM, password-rotated, and periodically reconciled.

### Identity Differs from Account

An **identity** represents a managed entity or relationship; an **account** is a technical identifier in a target system used to authenticate or perform operations. The relationship is not necessarily one-to-one:

- One employee has one internal identity but multiple accounts across the IdP and applications.
- One person has a standard account and a separate administrative account to protect privileged access.
- A service account serves a specific workload and should not be falsely assigned as the operating engineer's personal account.
- A shared account may be used by multiple people; it requires per-session/operator logging because an individual owner cannot be inferred by default from the account name.
- An orphan account may exist in an application without being correlated to any identity.

Therefore, an employee list in HRIS or a user list in the IdP is **not sufficient** to claim that account scope is complete.

## 3. Dimensions to Consider When Scoping Accounts

Scope should not be decided solely by application name. A single application can contain multiple account types and management mechanisms.

| Classification Dimension | Question to Determine | Example Values |
|---|---|---|
| **Subject** | Who/what uses the account? | Employee, contractor, partner, customer, service, workload. |
| **Account type** | What is the technical role of the account? | Standard user, privileged admin, shared, break-glass, service, machine. |
| **Target system** | Where is the account stored and where does it hold permissions? | Directory, SaaS, servers, databases, cloud IAM, CI/CD, network devices. |
| **Deployment unit** | Which tenant, organization, project, or environment does the account belong to? | Production, staging, development; internal tenants and partner tenants. |
| **Privilege tier** | Which resources does access affect? | Read-only, sensitive data, user administration, infrastructure administration, root. |
| **Authentication method** | Who controls sign-in? | SAML/OIDC federation, local account, SSH key, API token, certificate, workload federation. |
| **Provisioning method** | How can it be technically granted/revoked? | SCIM, API, connector, IaC, PAM, controlled manual action. |
| **Lifecycle source** | Where do Joiner/Mover/Leaver events originate? | HRIS, VMS, partner registry, service catalog, cloud orchestration. |
| **Owner and accountability** | Who certifies need and handles exceptions? | Application owner, service owner, manager, security owner. |
| **Account status** | Is the account active, locked, expired, or unverified? | Active, suspended, disabled, expired, orphaned, pending review. |

An account can appear across multiple dimensions simultaneously, such as `service account + production + privileged + cloud + API-based`. Store them as attributes of the same governance record to avoid double-counting.

### Scope Must Have Two Layers

**Layer 1 — Discovery / visibility:** every account found in designated systems must be classifiable, even accounts that cannot yet be automated. This is the foundation for detecting orphan accounts and residual access.

**Layer 2 — Lifecycle control:** define which controls are actually enabled for each account type or system: verification, approval, provisioning, deprovisioning, access review, credential rotation, reconciliation, and audit.

If an application does not yet support SCIM, that only limits the **automation method**; it is not grounds to exclude the application's accounts from inventory and revocation workflows.

## 4. Account Classification and Corresponding Lifecycle Controls

### 4.1. Standard User Accounts

Accounts for employees, contractors, and partners can typically be correlated to internal identities and JML events. When designing scope, determine:

- Which accounts at the IdP, directory, and each target application must be managed.
- How many accounts are allowed per identity and when secondary accounts are permitted.
- The gap between pre-creating an account and the time sign-in is allowed.
- Role-change rules during Mover and how old permissions are removed.
- The Leaver workflow to disable access, terminate sessions, revoke entitlements, and then retain/delete per policy.

For example: for an employee, HRIS generates a Leaver event. IAM must know whether accounts in the IdP, work management app, code repository, and internal systems are in scope. If only the IdP account is managed, a separate local account may continue to exist.

### 4.2. Privileged Accounts

System admin, cloud admin, database admin, or domain admin accounts generally require stricter policies than standard accounts. Scope must include both accounts provisioned through the IdP and privileged accounts existing separately on targets.

Common requirements:

- Bind the account to an accountable person or an approved authentication/authorization mechanism.
- Least privilege, separating daily work accounts from administrative accounts where appropriate.
- MFA, PAM, Just-in-Time/Just-Enough-Access (where available), grant duration limits, and session recording.
- Privilege reviews, unused account checks, and revocation upon Mover/Leaver.
- Do not assume modifying a group in the IdP definitely removes all direct administrative permissions in cloud or databases.

### 4.3. Service Accounts and Machine Identities

**Service accounts** are typically used by applications, background jobs, or integrations; **workload identities** are bound to running processes/services and can be issued via cloud IAM or identity federation instead of static passwords.

In the inventory, each non-human account should have:

| Required Field | Purpose |
|---|---|
| `serviceId` or `workloadId` | Link to a real service/workload. |
| `businessOwner`, `technicalOwner` | Assign people accountable for approvals and incident response. |
| `environment`, `resourceScope` | Know whether the account affects production or test environments. |
| `purpose` and `lastUsedAt` | Review ongoing need and detect potentially unused accounts. |
| `credentialType`, `rotationPolicy` | Control secrets, certificates, keys, or tokens. |
| `reviewAt`, `expiresAt` (if applicable) | Set expiration or recertification cadence. |

Do not bind a service account to the `employeeId` of the engineer who created it. When that person leaves, the service may still need to run. A Leaver event should trigger owner review/transfer and rotation of associated credentials, while retiring the account should be based on the service lifecycle or appropriate governance decisions.

### 4.4. Shared and Break-Glass Accounts

Shared accounts may exist due to legacy devices or applications that do not support individual users. **Break-glass accounts** are used to recover administrative access when normal authentication systems fail.

Both groups must be brought into scope with special controls: a designated owner, documented justification, restricted privileges, access mechanisms with individual attribution, credential protection, usage monitoring, and a review schedule. Do not automatically lock every break-glass account on an arbitrary employee's JML flow, as this can eliminate recovery capability. Instead, govern authorized custodians, emergency invocation procedures, and credential rotation after each use or when an authorized holder leaves the organization.

New shared accounts should be restricted; if an application supports individual identifiers, plan migration for clear accountability and auditing.

### 4.5. Local and Legacy Accounts

An application may support SSO for new users while still retaining legacy local accounts or root admin accounts. When scoping, inventory both types: IdP-linked accounts and accounts with standalone credentials. Every account still capable of authenticating or holding permissions must be evaluated.

If a target system lacks an automated revocation API, use a ticket workflow with owner confirmation, an SLA deadline, and change evidence. The transition plan toward SCIM or other automation should be documented; never mark an account as revoked merely because a ticket was created.

## 5. Identifying Systems and Technical Boundaries

Account scope must be based on the list of **actual systems holding accounts**, including administrative units within systems:

- **IdP and directory:** tenants, domains, forests, synced or separate groups and accounts.
- **SaaS:** each tenant/workspace/organization; may contain local accounts or federated accounts.
- **Cloud:** accounts/subscriptions/projects, IAM roles, static users, service principals, and workload identities.
- **Infrastructure:** Linux/Windows, databases, network devices, containers, Kubernetes clusters, secrets platforms.
- **Developer tooling:** repository organizations, CI/CD runners, bot accounts, deployment keys, tokens.
- **Business systems:** ERP, CRM, finance, data analytics, internal systems, and integration partners.

For example, an organization uses the same SaaS across **two tenants**, one for production and one for staging/testing. Connecting SCIM only to the production tenant does not mean the test tenant is covered by provisioning scope. Scope must specify both **application name and tenant identifier**; otherwise, "application integrated" creates a false impression while accounts in the remaining tenant are missed.

### Account Is Not Synonymous with Credential or Session

An account can use multiple access factors: passwords, SSH keys, access keys, API tokens, certificates, refresh tokens, or login sessions. These are **related control objects** that must be included in *lifecycle control scope*, even when the account inventory has only a single record.

For example: disabling a user in an application does not necessarily revoke an already-issued access token or previously generated key. Clarify which credential types the target system supports revoking, token lifetimes, and verification methods.

## 6. Building a Reconcilable Account Inventory

The goal is not merely to obtain a total user count, but to build canonical records proving **where each account was discovered, whom it belongs to, and what controls currently govern it**.

| Inventory Field | Meaning |
|---|---|
| `targetSystemId` + `tenantId` | The system and technical boundary where the account exists. |
| `nativeAccountId` | Stable ID provided by the target system. |
| `identityId` or `serviceId` | Link to an authoritative identity/subject; may be blank while under investigation. |
| `accountType` | Standard, privileged, service, workload, shared, break-glass, etc. |
| `accountStatus`, `lastSeenAt`, `lastUsedAt` | Status at the target and freshness evidence. |
| `privilegeTier` and `entitlementRefs` | Risk level and associated permission set. |
| `lifecycleSource`, `ownershipSource` | Source controlling lifecycle/ownership. |
| `controlMode` | SCIM, API, PAM, IaC, manual with evidence, monitor-only. |
| `scopeDecision`, `scopePhase` | In scope, exception, or excluded, along with rollout phase. |
| `reviewOwner`, `reviewDueAt`, `exceptionId` | Reviewer, review deadline, and traceable exception. |

The **unique key of a target account** should be based on the combination of system + tenant/scope + native account ID. Do not rely on email, username, or display name because they can change or collide across tenants.

Example JSON record at the inventory layer:

~~~json
{
  "accountKey": {
    "system": "code-hosting",
    "tenant": "engineering-org",
    "nativeAccountId": "u-8721"
  },
  "accountType": "STANDARD_USER",
  "identityRef": "idn-1042",
  "ownerTeam": "Engineering",
  "environment": "PRODUCTION",
  "observed": {
    "accountStatus": "ACTIVE",
    "lastSeenAt": "2026-10-10T08:00:00Z"
  },
  "scope": {
    "decision": "IN_SCOPE",
    "phase": 1,
    "controlMode": "API",
    "lifecyclePolicy": "EMPLOYEE_JML"
  }
}
~~~

This example illustrates data structure, not a mandatory API format. An account currently showing `ACTIVE` is the **observed state from the target system**, which may differ from the desired state calculated by IAM from the identity source. Both must be stored to detect drift.

### States That Must Be Distinguished

In scope governance, at minimum separate:

1. **Discovered:** account found in inventory.
2. **Classified:** account type, system, and risk identified.
3. **Correlated:** reliably linked to an identity/workload or owner.
4. **Governed:** policy, owner, review, and revocation mechanism applied.
5. **Provisioning managed:** technical mechanism in place to create/update/disable with result confirmation.

A **discovered** account is not necessarily **governed**; a **governed** account is not necessarily **automated for provisioning**. Coverage reports must distinguish these levels.

## 7. Scope Matrix and JML Action Policies

Each scope unit should have a decision row: **account type × system/tenant × subject group × control layer**. For example:

| Account Group | Scope Decision | Lifecycle Events | Primary Handling | Completion Evidence |
|---|---|---|---|---|
| Employees in IdP | In scope, phase 1 | Joiner/Mover/Leaver from HRIS | Create/lock IdP account, review groups, terminate sessions per policy | User and session state after change. |
| Employees in SCIM-enabled SaaS | In scope, phase 1 | JML from HR source via IAM | Provision/deprovision via SCIM, reconcile groups/permissions | Status and entitlements read back from SaaS. |
| Contractors in internal apps | In scope, phase 1 | Contract start/expiration from VMS | API or verified ticket | Account disabled and permissions revoked. |
| Cloud administrators | In scope, phase 1 | Role change, termination, privilege request | PAM/JIT and direct role revocation | Actual role list, grant/revoke logs. |
| Production service accounts | In scope, phase 2 if not ready | Workload creation/retirement, owner transfer | Govern owner, permissions, credentials; prioritize high-risk accounts | Reconciled inventory and permissions/credentials. |
| Local accounts on legacy systems | In scope, interim manual control | JML, security events, periodic review | Ticket with owner and target confirmation | Action evidence + status recheck. |
| Break-glass accounts | In scope, specialized control | Emergency use, custodian change, drills | Credential protection, monitoring, and periodic checks | Access logs, rotation/test confirmation. |

**Note:** "Phase 2" refers to the roadmap for automation or control expansion; it does not mean delaying inventory, owner assignment, and risk assessment until Phase 2. High-risk privileged and non-human accounts require minimum controls from the initial stage.

### Decision Flow for a Newly Discovered Account

~~~mermaid
flowchart TD
    A["Discover account in system / tenant"] --> B["Verify native key, account type, and risk"]
    B --> C{"Correlatable to identity / service owner?"}
    C -- "Yes" --> D["Assign owner and lifecycle source"]
    C -- "No" --> E["Mark uncorrelated / orphan candidate"]
    E --> F["Investigate owner, purpose, permissions, and usage time"]
    F --> G{"Approved to retain?"}
    G -- "Yes" --> D
    G -- "No" --> H["Quarantine or revoke per procedure"]
    D --> I{"Manageable automatically?"}
    I -- "Yes" --> J["Integrate API / SCIM / PAM / IaC"]
    I -- "No" --> K["Manual workflow with SLA and evidence"]
    J --> L["Verify actual state and audit"]
    K --> L
    H --> L
~~~

"Orphan candidate" is an investigation label. Do not immediately delete an account just because it has not yet been correlated to an owner, especially for system accounts that could cause outages if stopped. However, unattributed accounts with high privileges must be prioritized for control, isolation, or revocation based on risk assessment and response procedures.

## 8. Applying Account Scope to Joiner–Mover–Leaver Stages

### Joiner — Creating Accounts Within Required Scope

An identity confirmed as starting a relationship with the organization does not mean accounts must be created in **every** in-scope system. IAM must determine roles and entitlement conditions per policy based on identity sources, RBAC/ABAC, and approvals.

For example, a new Engineering employee may need the IdP, code repository, and work management system; production database access may require additional approval or session-based access. Scope indicates **which systems and account types must be controlled**, whereas policy specifies **which accounts/permissions actually need to be granted**.

### Mover — Reviewing All Affected Accounts and Entitlements

When job title, department, project team, or contract relationship changes, IAM must query all accounts bound to the identity, recalculate expected permissions, and compare against actual state. A change may require:

- Revoking old groups in the IdP and applications.
- Removing privileged permissions granted directly on resources.
- Creating an account in a new system if required by the new role.
- Closing or restricting secondary accounts that no longer have a valid justification.
- Transferring approver/owner responsibilities for related permissions and service accounts.

Complete account scope management uncovers **residual access** that checking IdP roles alone would miss.

### Leaver — Revocation Scope Must Be Closed-Loop

A Leaver workflow must retrieve every account correlated with the identity: IdP, SaaS, local apps, privileged accounts, and personally bound credentials. IAM then orchestrates disabling sign-in, revoking sessions or tokens where supported, removing entitlements, and verifying at the target.

The completion criterion is not merely "deprovision request sent." For each in-scope system, there must be:

1. Desired state and effective time from the authoritative source.
2. Action executed and execution result.
3. Actual state read back from the target system, or owner-confirmed evidence for manual operations.
4. Exception handling if the target system errors or cannot revoke immediately.

Some accounts must have their data retained for audit or legal holds after access is blocked. Distinguish **disable access**, **revoke entitlement**, **delete account**, and **delete retained data**; each has its own timing and authority.

### Illustrative Data Flow

~~~mermaid
flowchart LR
    S["Authoritative sources<br/>HRIS / VMS / Service Catalog"] --> R["Identity registry<br/>Link identity ↔ account"]
    R --> P["JML + policy engine<br/>RBAC / ABAC / approval"]
    P --> I["IdP / SSO"]
    P --> A["SCIM / API / PAM / IaC / ticket"]
    I --> T["Sessions and authentication"]
    A --> X["Accounts, permissions, and credentials<br/>in target systems"]
    X --> V["Discovery / reconciliation"]
    I --> V
    V --> R
    V --> U["Audit / exception / owner review"]
~~~

**SSO solves authentication**, not account inventory or target deprovisioning. **SCIM solves provisioning where supported**, not defining account scope or termination events themselves. **RBAC/ABAC defines expected entitlements**, but actual accounts and permissions must be reconciled to catch out-of-policy direct grants.

## 9. Designing an Auditable Scope Policy

A scope decision should be represented as a versioned governance configuration/document. For example:

~~~yaml
# Illustrative design example; not a standard IAM product schema.
scopeId: corp-iam-prod
owner: IdentityGovernanceTeam
systems:
  - systemId: collaboration-saas
    tenantId: corp-prod
    includedAccountTypes:
      - STANDARD_USER
      - PRIVILEGED_USER
    identityTypes:
      - EMPLOYEE
      - CONTRACTOR
    lifecycleSource:
      EMPLOYEE: HRIS
      CONTRACTOR: VMS
    controls:
      inventory: true
      correlation: true
      provisioning: SCIM
      accessReview: true
      reconcile: true
  - systemId: legacy-erp
    tenantId: production
    includedAccountTypes:
      - STANDARD_USER
      - LOCAL_ADMIN
    controls:
      inventory: true
      correlation: true
      provisioning: MANUAL_WITH_EVIDENCE
      accessReview: true
      reconcile: true
exceptions:
  - id: EXC-2026-014
    accountKey: legacy-erp/production/admin-local
    reason: "Cannot yet federate administrative account"
    compensatingControls:
      - "Store credentials via PAM"
      - "Review and log access"
    reviewOwner: InfrastructureSecurity
    reviewDueAt: "2026-12-31"
~~~

Parameters and dates in the example are illustrative only. A system may need separate scope by environment because production carries different risks and privileges than development. Configuration rules must be reconciled against actual account lists; do not equate "tenant declared" with "every account in the tenant is governed."

### When Can Something Be Marked Out of Scope?

An **excluded / out of scope** decision requires justification, an owner, and a review date. For example, a workforce IAM program may separate B2C customer systems into a dedicated CIAM program. In that case, explicitly document **which unit remains responsible for governing customer accounts** and the data integration boundary between the two programs.

Do not label a system out of scope simply because it lacks a connector, its owner is unknown, or data is hard to collect. Those cases should be recorded as **in scope but not yet integrated**, **pending classification**, or **exception with compensating controls**, complete with an accountable owner and resolution deadline.

## 10. Steps to Build Account Scope in a Real Project

### Step 1 — Select Governance Objectives and Organizational Boundaries

Agree on the organizations, legal entities, locations, tenants, and environments to cover; priority objectives might be Leaver, privileged access, contractors, or non-human accounts. Identify systems belonging to other programs that still require handoff interfaces and owners.

**Output:** program boundary map and in-scope determination criteria.

### Step 2 — Collect Inventory Across Multiple Channels

Extract actual data from the IdP, applications, cloud, PAM, CMDB/catalog, HR/VMS, ticketing systems, and system owners. Relying solely on an SSO list or SaaS invoices easily misses local accounts, bots, secondary tenants, and non-SSO accounts.

**Output:** inventory with discovery source, timestamp, and native account ID; uncorrelated accounts remain in an unverified state.

### Step 3 — Classify and Assign Ownership

Separate human/non-human, standard/privileged/shared/break-glass, production/non-production; identify lifecycle sources and owners. Validate identity correlation using stable source keys rather than auto-merging by matching email.

**Output:** account taxonomy and list of orphan/duplicate/suspicious accounts for investigation.

### Step 4 — Determine Controls and Risk Prioritization

Assess privilege level, data sensitivity, external network exposure, impact of account compromise, technical constraints, and rate of change. Set baseline minimum controls for every in-scope account, then sequence automation phases.

**Output:** scope matrix with control modes, owners, verification requirements, and integration plan.

### Step 5 — Rehearse End-to-End JML and Exception Handling

Select representative sample identities: new employee, department transfer, expiring contractor, administrator, and departing service owner. Trace from source events to actual accounts and permissions in each system. Test connector failures, delayed events, local accounts, and time-bound exceptions.

**Output:** rehearsal results, discrepancy list, technology constraints, and remediation owners.

### Step 6 — Maintain Scope as Systems Change

Whenever a new SaaS app, tenant, cloud account, workload, or integration is added, route it through an IAM onboarding gate. Update the inventory and scope matrix with changes; assign periodic reviews to owners; report ownerless accounts or deviations from desired state.

**Output:** continuous scope operations workflow, rather than an inventory spreadsheet valid only at project kickoff.

## 11. Measuring Coverage and Effectiveness

An organization may report "90% of applications integrated" while still missing privileged or local accounts. Track at least two categories of metrics: **coverage** and **lifecycle execution effectiveness**.

| Metric | Interpretation |
|---|---|
| **Discovered account coverage** | Number of inventoried accounts compared to total estimated/reconciled accounts from independent sources; state denominator confidence. |
| **Ownership coverage** | Percentage of accounts bound to a verified identity or service/workload owner. |
| **Lifecycle-controlled coverage** | Percentage of in-scope accounts with an established JML workflow and verified revocation path. |
| **Privileged coverage** | Percentage of privileged accounts onboarded to PAM/entitlement reviews and appropriate monitoring. |
| **Leaver closure latency** | Time from effective termination event until all required in-scope accounts are revoked and verified. |
| **Reconciliation drift** | Number of actual accounts or entitlements differing from desired state per IAM policy. |
| **Orphan account rate** | Accounts lacking an identified identity/owner within a time window and segmented by risk tier. |
| **Exception aging** | Number of overdue exceptions, especially for privileged or non-automated accounts. |

Do not count "revocation request sent" as "revocation succeeded." Distinguish `REQUESTED`, `IN_PROGRESS`, `CONFIRMED`, and `FAILED` or `EXCEPTION` states with verification evidence. Some applications only support batch status reads; in that case, explicitly disclose observation latency.

## 12. Common Mistakes

1. **Equating the IdP list with all accounts.** Leads to missing local, privileged, service accounts, and other tenants.
2. **Defining scope by application without tenant and account type.** Having a connector for one tenant still leaves accounts in another tenant uncovered.
3. **Using username/email as a global key.** Can mis-correlate accounts, especially when multiple systems and secondary accounts share similar names.
4. **Calling systems without SCIM out of scope.** That is an automation limitation; they still require inventory and verified revocation.
5. **Treating discovered accounts as controlled accounts.** Missing owners, lifecycle policies, and excessive permissions still create risk.
6. **Skipping privileged or service accounts to prioritize standard users.** These accounts often hold broad privileges and do not follow standard employee JML.
7. **Marking Leaver complete after locking the IdP.** Tokens, local accounts, and direct entitlements can continue working.
8. **Exceptions without owners or expiration dates.** Over time, they become governance blind spots.
9. **Failing to re-discover accounts after application onboarding.** New accounts, bots, keys, and secondary tenants created out-of-band slip out of scope.

## 13. Practical Scenario

An enterprise has 600 employees, 80 contractors, an IdP using SSO, three SaaS tenants, a legacy ERP system with local accounts, a production cloud environment, and a CI/CD tool using multiple service accounts.

An employee in Finance is about to transfer to Engineering. This person holds an IdP account, a work-management SaaS account, a local ERP account, a code repository account, and a cloud admin account granted for a past project. At the same time, they are listed as the technical owner of a CI/CD robot.

Answer the following questions:

1. Which accounts must be in the inventory and what key should be used to uniquely identify each account/tenant?
2. Which cases are human accounts and which are workload accounts? Which source governs the lifecycle of each type?
3. During Mover, which accounts and entitlements must be reconciled? In which situation can an account be kept while removing old permissions?
4. If the ERP does not support SCIM and the cloud admin role was granted directly, how do you design the revocation path and completion evidence?
5. When this person later leaves the company, should the CI/CD robot be deleted immediately? How must ownership transfer and credential review be handled?
6. How will you record an unintegrated SaaS tenant in the scope matrix and report progress?

**Suggested answer structure:** create a table with `system/tenant`, `nativeAccountId`, `accountType`, `identityOrServiceOwner`, `source`, `JML event`, `controlMode`, `verification`. Do not omit cloud admin, local ERP, and the CI/CD robot just because they do not appear in the SSO list.

### Account Scope Acceptance Criteria

A design ready to begin operations must demonstrate:

- Every system/tenant within program boundaries has a clear owner and discovery method.
- Each account type is classified and has an owner or an investigation workflow when ownership is unknown.
- Account ↔ identity/service relationships are linked using stable keys with source provenance.
- Every in-scope account has a lifecycle policy, provisioning/revocation method, and result verification mechanism.
- Privileged, shared, break-glass, local, and non-human accounts have appropriate specialized controls.
- Unautomated cases are recorded in scope with compensating controls, owners, and review deadlines.
- Coverage and revocation latency can be measured from actual target-system state.

**Account scope is the operational accountability boundary of IAM.** When this boundary is specified down to each account type and target system, the program can execute Joiner–Mover–Leaver consistently, enforce RBAC/ABAC, detect orphan accounts, and prove access no longer exists once the need ends.
