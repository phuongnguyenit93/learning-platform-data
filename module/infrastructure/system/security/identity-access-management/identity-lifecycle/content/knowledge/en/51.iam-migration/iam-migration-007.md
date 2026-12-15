# Dual Run in IAM System Migration

> **Chapter:** IAM migration  
> **Topic:** Dual run  
> **Scope:** Identity lifecycle management in Identity and Access Management (IAM) under Joiner–Mover–Leaver (JML), from identity verification, account creation, and access provisioning to reviews and revocation upon role changes. Content connects identity sources, directories, IdPs, SSO, SCIM, RBAC/ABAC, service accounts, residual access, and auditing.

## 1. Lesson objectives

After completing this lesson, you will be able to:

1. Distinguish **dual run**, **shadow run**, **parallel run**, **coexistence**, **pilot**, **cutover**, and **rollback** in IAM migrations.
2. Design a phase where old and new systems coexist while every data/permission class maintains a clear authoritative source and writer.
3. Maintain continuity of a single canonical identity when IDs from HRIS, directory, IdP, SCIM, or applications differ.
4. Handle Joiner–Mover–Leaver, RBAC/ABAC groups/roles, SSO, sessions/tokens, and non-human accounts across both systems.
5. Compare old/new outputs by **access permission semantics**, detecting meaningful drift rather than merely comparing strings or record counts.
6. Establish guardrails for dual writes, late old events, incomplete source data, duplicate account creation, bulk grants/revocations, and rollback.
7. Plan cohorts, failure drills, KPI tracking, and evidence-based dual-run acceptance before retiring the old system.

**Central scenario:** An enterprise migrates IAM from an old directory/IdP to a new system while continuing to operate SSO and SCIM applications. Some employees migrate earlier while other groups stay behind. If an employee transfers departments or resigns right then, old and new systems must reflect the same valid access decision without accidentally reopening a revoked account.

## 2. What is a dual run?

A **dual run** is a phase in which two IAM architectures or processing paths—old and new—are maintained in parallel under control to cross-check results, shift workloads incrementally, and prove operational readiness before retiring the old system. Depending on the goal, the new path may only simulate calculations or actively serve a subset of users/applications.

This concept does not require **both systems writing to production simultaneously**. On the contrary, two uncoordinated writers modifying users, groups, or entitlements are a common cause of divergence and residual grants.

| Concept | Old path | New path | Objective |
|---|---|---|---|
| **Shadow run** | Serves production; keeps existing write authority | Reads data, computes simulated decisions, makes no target mutations | Compare mappings and policies prior to switching |
| **Parallel validation** | Processes via current path | Processes equivalently, then compares normalized results | Prove logic and data accuracy |
| **Coexistence** | Continues serving unmigrated cohorts/apps | Serves migrated cohorts/apps | Incremental transition with clear ownership boundaries |
| **Controlled dual run** | May process assigned workloads while enabling comparison | Coexists within a bounded window | Transition operations and assess stability |
| **Dual write** | Writes state to one target | Writes state to another target or the same target | Safe only with clear ownership/ordering/idempotency/boundaries |
| **Cutover** | Reduces/closes traffic or write authority | Assumes official traffic/write authority | Switch the authoritative system |
| **Rollback/failback** | Resumes designated components per plan | Pauses or reduces role | Restore control without corrupting JML |

A sound design explicitly states **what the dual run is comparing**, **which system actively serves whom**, **which system may write which fields**, and **what conditions permit ending it**.

### 2.1. Basic architecture example

~~~mermaid
flowchart LR
    SRC["Authoritative HRIS / contractor source"] --> EV["Normalize events and versions"]
    EV --> IAM["IAM/IGA policies and canonical identity"]
    IAM --> OLD["Old IAM pipeline"]
    IAM --> NEW["New IAM pipeline"]
    OLD --> T1["Old directory/IdP or apps"]
    NEW -. "Shadow / dry-run" .-> CMP["Result comparator"]
    OLD --> CMP
    NEW --> T2["New target: authorized cohorts only"]
    T1 --> REC["Actual-state reconciliation"]
    T2 --> REC
    CMP --> AUD["Audit, drift, guardrails, go/no-go"]
    REC --> AUD
~~~

This diagram is a reference model. In shadow mode, the new branch **only simulates**; in coexistence, the new branch writes only to **approved targets and cohorts**. Neither path is permitted to arbitrarily overwrite the other's state.

### 2.2. Why is IAM harder to dual-run than ordinary services?

In a read-only service, two systems can return the same data and compare outputs. In IAM, an event like **terminate employee** can trigger disabling login, removing groups, revoking privileges, disabling app accounts, and handling sessions/tokens. If two paths write without coordination, outcomes can include:

- Duplicate new accounts created because IDs differ across two directories;
- Revoked permissions re-granted by the old pipeline;
- Application roles flapping between two states;
- Only the new IdP blocks a leaver, while old trusts/sessions still work;
- Both connectors claim authority to update groups;
- Faulty snapshots mislead the system into treating thousands of users as departed.

Consequently, dual-run testing must cover **state transitions** and **effective access**, not merely successful authentication results.

## 3. Invariants to preserve

Before designing parallel flows, IAM, security, operations, HR, and app owners must agree:

| Invariant | How to verify |
|---|---|
| **One subject is recognized consistently** | Old/new IDs both link to a verified canonical person ID |
| **Authoritative source governs lifecycle** | HRIS/contract source continues deciding JML state |
| **No unintended competing writers** | Ownership matrix by attribute, role, target system, and cohort |
| **Access is grounded in current policy** | Compare desired entitlements against actual app access |
| **Movers have old permissions revoked** | Test removing groups/roles, direct grants, PAM, and record access |
| **Leavers are blocked on every active path** | Check old/new IdPs, local auth, sessions, tokens, APIs |
| **Duplicate/late events never restore access** | Verified idempotency, versioning, and effective time |
| **Faulty source data never triggers mass deprovisioning** | Hold/quarantine on empty snapshots or anomalous changes |
| **Investigative traceability and recovery exist** | Mapping version, policy version, event ID, actor, approver, audit |
| **Transition phase has end date and exit criteria** | Clear KPIs, owners, and plan to retire old trusts/connectors/credentials |

Both paths may have acceptable technical differences, such as object IDs or claim formats, yet they must produce **the same effective business decision** for the user wherever parity is the agreed objective.

## 4. Defining scope: what runs in parallel?

An IAM project may deploy a dual run across one or multiple layers.

| Layer | Old/new components | What to reconcile |
|---|---|---|
| **Identity source** | HRIS-A and HRIS-B, vendor source | Employment status, effective dates, employee ID, manager |
| **Identity registry** | Canonical identity table and source links | Same subject, zero duplicates/bad merges |
| **Directory** | Legacy AD/LDAP and new directory | Accounts, attributes, groups, nested memberships, SIDs/ACLs |
| **IdP / Federation** | IdP-A and IdP-B | Subject/NameID, issuer, MFA, SAML/OIDC trusts, sessions |
| **IAM/IGA policy** | Old/new role engines or workflows | Create/grant/revoke decisions, SoD, policy exceptions |
| **Provisioning** | Old/new SCIM/API connectors | User/group resources, writers, retries, deactivation |
| **Application** | Old and new applications/tenants | Roles/entitlements, record ownership, local accounts |
| **Privileged access** | PAM, vaults, admin workflows | Elevated privileges, secrets, admin sessions, break-glass |
| **Non-human identity** | Bots, workload identities, service principals | Owners, client IDs, scopes, certs/secrets, tokens |

Not all layers need to migrate simultaneously. For example, replacing an HRIS while keeping the IdP may only shadow-run two data feeds; changing IdPs may require parallel trusts per application; migrating applications may require SCIM provisioning to both apps for a limited window.

### 4.1. Dependency inventory

For each component, document:

- Technical owner and business owner;
- Counts of in-scope users/groups/roles/service accounts;
- Source of authority and writer;
- Endpoints, API credentials, trusts, signing keys, certificates, callbacks;
- Sync schedules, SLAs, event and snapshot capabilities;
- Attributes used for identity matching and authorization;
- Session/token invalidation mechanisms;
- Dependencies on other systems, especially legacy LDAP, local logins, and direct grants;
- Capabilities for read-only, shadow, rollback, and data retention.

For example, a CRM app supports OIDC SSO yet retains local API tokens; when changing IdPs, the dual run must track **both IdP logins and API tokens** because a leaver could still enter via the second path.

## 5. Choosing the right dual-run model

### 5.1. Shadow mode: comparing without provisioning access

In shadow mode:

1. The old pipeline receives source events and continues operating production.
2. The new pipeline receives a **controlled copy of events** or corresponding snapshots.
3. The new pipeline resolves identities, computes attribute/group/role mappings, and projects provisioning commands.
4. New commands **never write** to production targets; only simulated desired state is stored.
5. A comparator normalizes old/new outputs to detect discrepancies.
6. Owners classify differences: equivalent, approved change, mapping bug, permission bug, or missing source data.

Shadow mode is often a useful starting point because it adds no new mutation paths; however, **it does not prove connectors, tokens, sessions, or effective permissions in the new app** until a live pilot runs.

### 5.2. Cohort pilot

Once shadow results are sufficiently trustworthy, route a representative set of users/applications through the new system:

- Cohorts are clearly defined with an approver, effective date, and switchback capability.
- IAM policies continue using authoritative JML state.
- Writers for each target/cohort are explicitly assigned.
- Legacy app access paths are documented and controlled.
- Actual target outcomes are read back and compared to desired state.

Cohorts should include regular users, multi-role users, managers, privileged admins, remote workers, contractors, guests, service account owners, future joiners, movers, leavers, and legacy apps.

### 5.3. Coexistence: splitting responsibility by application or cohort

Example:

| Boundary | Old pipeline | New pipeline |
|---|---|---|
| Unmigrated Cohort A employees | Writer for designated directory/IdP/apps | Reads/compares; does not write |
| Migrated Cohort B employees | Reads or updates only valid legacy targets | Writer for approved new targets |
| Shared roles across both apps | Computed by one single policy owner | Receives same desired state, writes right target |
| Leavers in any cohort | Revokes on old paths still allowing access | Revokes on new paths still allowing access |

Two connectors may receive **one JML decision** and write to **two distinct target systems**, provided each target/writer is governed independently. What must be avoided is two writers competing to update **the same permission state of the same resource** without coordination/consensus.

### 5.4. Federation bridges and dual IdPs

Some projects use a broker or federation bridge to keep a stable interface for apps while swapping upstream IdPs. This is a conditional option:

- The subject/NameID seen by the app must be verified;
- MFA/conditional access on both paths must satisfy policy;
- Old trusts must never become a bypass around leaver controls;
- The broker is a critical dependency requiring monitoring, recovery plans, and auditing;
- Never assume every application supports two issuers/IdPs concurrently.

## 6. Authoritative sources and write rights during dual run

**Core principle:** running two systems concurrently does not mean having two sources of truth.

### 6.1. Authority matrix by field and cohort

| Data / decision | Before dual run | During dual run | After cutover |
|---|---|---|---|
| Employee status | Official HRIS | One approved HRIS; new source shadows or per cohort | New HRIS per contract |
| Contractor status | Vendor/contractor source | Authoritative contract source | Still from approved contract source |
| Canonical person ID | Identity registry | Kept immutable; append source links | Kept immutable |
| Department, manager | HRIS/org owner | Writer per attribute and cohort | New owner if transferred |
| MFA/sign-in | Existing IdP | IdP serving each app/cohort under clear policy | Target IdP |
| Business roles | IAM/IGA and business owner | One locked policy owner and version | Target IAM/IGA |
| Groups/entitlements | Connector per target | One writer per target/resource | Target writer |
| Local app roles | App owner or IAM per contract | No competing writers | Per approved ownership |
| Audit/reconciliation | Current system | Collect from both systems, join by correlation ID | New system + retained history |

If one system edits an attribute while the other reverse-syncs the same field, state can flap. During dual run, maintain a detailed table: **who may write which field, to which resource, for which cohort, at what time**.

### 6.2. Single writer does not mean only one pipeline

You may have multiple processing components: event bus, identity resolver, policy evaluator, provisioning connector, reconciliation worker. **Single writer** requires one final write authority over a specific piece of state. Designs may let both pipelines compute outcomes while allowing only one side to apply mutations to the corresponding resource.

### 6.3. Safe write-authority handover mechanism

1. Lock cohort/target scope and owner.
2. Record mapping/policy versions and event checkpoints.
3. Pause the old writer for the portion being migrated.
4. Ensure old backlogs are drained or saved for deduplication.
5. Enable the new writer with least privilege and idempotency.
6. Reconcile actual state before expanding traffic.
7. Keep a fast pause switch ready if wrong access or bulk events occur.

If cutover fails mid-way, never turn on both writers at once; designate a clear recovery owner.

## 7. Preserving identity continuity when two systems have different IDs

### 7.1. Never use email as the sole matching key

One person may have:

- Different source IDs in HRIS-A and HRIS-B;
- A new directory object ID and different SID if changing AD domains/forests;
- A new OIDC `issuer + sub` or SAML `NameID` when changing IdPs;
- Different SCIM `id` values across service providers;
- Separate application user IDs in old and new apps;
- Changed email, UPN, display name, or manager.

A **canonical person ID** governed by the identity registry/IAM links these objects across namespaces. Email is merely a mutable/reusable attribute, insufficient to verify a subject on its own.

### 7.2. Illustrative crosswalk table

~~~yaml
canonicalPersonId: person-00628
personType: employee
sourceLinks:
  - system: hris-a
    sourceId: E1928
  - system: hris-b
    sourceId: W80441
federatedSubjects:
  - idp: idp-a
    issuer: https://old-idp.example.org/
    subject: old-subject-100
  - idp: idp-b
    issuer: https://new-idp.example.org/
    subject: new-subject-872
accounts:
  - application: crm-old
    accountId: crm-old-user-681
  - application: crm-new
    accountId: crm-new-user-290
verification:
  evidence: verified-hr-crosswalk
  approvedByRole: identity-steward
  version: 5
~~~

This is **simulated data**; not a standard schema or real identifiers. Crosswalks must be protected as sensitive data with owners, versioning, matching evidence, and retention.

### 7.3. Mapping states that require distinct handling

| Scenario | Safe response |
|---|---|
| One source ID clearly links to canonical ID | Allow mapping per approved evidence |
| Two people share an email | Do not auto-merge; inspect namespaces and subjects |
| Person changes email/name | Keep canonical ID; update contact attributes |
| Contractor becomes employee | Verify same subject; recalculate status and roles |
| One app account points to two people | Halt auto-linking; quarantine and investigate immediately |
| One person has separate regular and admin accounts | Preserve persona/account purpose; do not merge access |
| Guest from another tenant has same email | Separate federation/tenant context; verify sponsor |
| Ownerless account | Verify orphan vs. non-human identity before acting |

Separate **linking** (connecting verified accounts of the same subject) from **merging** (combining profiles/data previously treated as independent). Merging carries higher risk and requires its own workflow.

## 8. JML events: current state must be consistent

Two pipelines may receive the same event yet process it at different times. The design must ensure the final decision rests on **authoritative JML state**, not the last-arriving operation.

### 8.1. Joiner

For new hires:

- Verify identity and canonical ID before creating/linking accounts;
- Stage accounts per policy, separating **account existence** from **permission to operate**;
- Do not grant permissions before the effective date unless policy permits;
- Verify JIT/SCIM do not create duplicates when the same user exists across both IdPs/apps;
- Reconcile MFA, SSO, groups, and actual app access in migrated cohorts.

An employee who has not started yet may appear in HRIS and directory without being active across all applications.

### 8.2. Mover

When a user transfers from Sales to Finance:

1. Authoritative source emits event with effective time.
2. IAM recalculates business roles and ABAC attributes under current policy.
3. Revoke old Sales groups/roles and unjustified direct grants.
4. Grant Finance roles after SoD checks and appropriate approvals.
5. Apply changes across **both old and new systems still serving access**.
6. Test data permissions: user can no longer view/edit Sales records violating policy.
7. Check sessions/tokens and app caches that may hold stale claims briefly.

Updating only the new target while the old app still allows sign-in lets the user retain old Sales access via the legacy path.

### 8.3. Leaver

For departed personnel, you must:

- Block sign-in across all active IdPs and local paths;
- Disable accounts / revoke groups, roles, and direct grants in relevant apps;
- Handle sessions, refresh tokens, API keys, SSH keys, and credentials per each system's capability;
- Revoke privileged access and verify PAM;
- Hand over owners for resources, service accounts, and data per policy;
- Read back actual state after issuing revokes, measure SLA, and store audits.

**One system disabling a user does not prove the other system disabled them.** A single lingering trust or valid token lets the user keep accessing resources.

### 8.4. Rejoiners and external users

Rejoiners must be re-verified, linked per policy, and have **permissions calculated from scratch**, without auto-restoring old roles. Contractors have dedicated contract sources and expiries; guests/partners have sponsors, tenants, and expiries. Never depend solely on the employee HRIS to handle everyone.

### 8.5. Preventing permission resurrection from old events

~~~text
09:00  User holds Sales role
09:10  Mover: to Finance, event version 22
09:12  Both targets apply desired state Finance, remove Sales
09:15  Retry of event version 21: add Sales
09:16  If applied by arrival time => Sales returns (WRONG)
09:16  If checking version/state => discard stale event (RIGHT)
~~~

To handle retroactive corrections, use precedence rules and versioning from trusted sources rather than comparing receiver server timestamps alone.

## 9. Normalizing state before comparing two systems

Raw data in old and new systems need not look identical. Comparisons should rely on a **canonical state model**.

### 9.1. Normalized identity state example

~~~yaml
canonicalPersonId: person-00628
lifecycle:
  state: active
  effectiveAt: "2026-11-23T09:00:00+07:00"
  sourceVersion: 22
attributes:
  department: finance
  employmentType: employee
  managerCanonicalId: person-00104
accounts:
  - target: idp-a
    expectedEnabled: true
  - target: idp-b
    expectedEnabled: true
entitlements:
  - target: crm-new
    role: finance-reader
    scope: cost-center-C101
  - target: crm-old
    role: finance-report-view
    scope: cost-center-C101
policyVersion: 11
mappingVersion: 5
~~~

Differently named roles may carry the same business permissions under an approved contract. Conversely, identically named roles may differ in scope. Canonical comparison must therefore evaluate **action, resource, scope, conditions, approval, and effective time**.

### 9.2. Dimensions to compare

| Dimension | Old system | New system | Acceptance condition |
|---|---|---|---|
| Subject | Old source/account IDs | New source/account IDs | Same verified canonical person ID |
| JML status | User active/disabled | User active/disabled | Same effective state for active scope |
| Org attributes | Old department/manager codes | New canonical codes | Same semantics and authoritative source |
| Permissions | Legacy groups/roles | Target roles/ABAC | Equivalent behavior within approved scope |
| MFA/SSO | Policy on IdP-A | Policy on IdP-B | Meets security requirements, no bypass |
| Sessions/tokens | Legacy sessions and tokens | New sessions and tokens | Zero access paths violating SLA |
| App accounts | Legacy account IDs | New app account IDs | Same user/data owner, zero duplicates |
| Audit | Old system events/logs | New system events/logs | Traceable correlation ID, actor, outcome |

Do not require **every column to match literally**; normalize first and allow only reviewer-approved differences.

## 10. Reconciliation and drift classification

**Reconciliation** compares the IAM/IGA-approved desired state against actual state read from directories, IdPs, applications, SCIM targets, and privileged systems.

### 10.1. Three distinct discrepancy types

- **Raw difference:** same information encoded differently, e.g., `FIN-01` vs. `finance`.
- **Expected difference:** approved representational difference between old/new systems, or an unmigrated cohort.
- **Security-relevant drift:** user granted wrong role, duplicate app accounts, unrevoked permissions, weakened MFA policy, or expanded data scope.

A good comparator classifies root causes rather than turning every formatting difference into a security incident.

### 10.2. Resolution matrix

| Discrepancy | Possible cause | Resolution |
|---|---|---|
| Same person has two app accounts unexpectedly | JIT and SCIM both created, or bad matching | Pause auto-create, verify linking |
| IdP-B lacks a valid user | Connector error or missing source link | Controlled retry; do not blindly create accounts |
| Department differs between sources | Code lookup, change not yet effective | Check authority, mapping version, effective time |
| Target role broader than source | Name-based mapping or dropped team scope | Isolate access, fix policy, owner approves |
| Leaver active on one IdP | Delayed deprovisioning, old trust still open | Block access path, investigate SLA |
| App-local role persists after group removal | Direct grant or connector ignores local roles | Revoke via owner and verify actual access |
| New app has not reflected changes | Eventual consistency, queue/rate limits | Measure lag vs. SLA, retry and ticket |
| Two writers flip state continuously | Bidirectional sync, authority conflict | Pause writer, fix rules/ownership |
| User count drops sharply in snapshot | Incomplete source batch, bad filter/export | Hold bulk action, verify with source |
| Service account lacks owner | Registry not migrated yet | Review, assign owner, or revoke under control |

### 10.3. Accounting for allowable lag

Two systems may diverge briefly due to replication, event queues, or caches. The comparator should:

1. Attach snapshot watermarks/versions;
2. Compare records that passed a reasonable eventual-consistency buffer;
3. Distinguish **pending** from **failed**;
4. Escalate priority on leaver or privileged access errors;
5. Measure reconciliation lag and drift age;
6. Perform final checks at the **policy enforcement point** rather than only at the queue.

Never use technical lag as an excuse to let leavers retain access beyond the approved SLA.

### 10.4. Read-only does not automatically mean safe

A legacy app in read-only mode can still hold sensitive information. If a leaver account can still read data in the old system, that is unauthorized access even without write rights. Read permissions, API exports, and tokens must be governed throughout coexistence.

## 11. SSO and two Identity Providers

### 11.1. Identifying each application's sign-in path

For each application:

- Does the SP/RP accept two IdPs/issuers concurrently?
- If only one IdP is supported, how do routers/brokers or per-app cutovers work?
- Do OIDC **`issuer + sub`** or SAML **`issuer + NameID`** change?
- Does the app link existing accounts by internal ID or create new accounts?
- Are MFA, conditional access, device trust, and session policies equivalent?
- Are signing certs, JWKS, ACS/redirect URIs, and logout configured and tested properly?
- Are local login paths or third-party federations still active?

**OIDC `sub`** is scoped to the issuer and sometimes pairwise per client. Email cannot substitute for `issuer + sub` when matching principals. For SAML, NameID format and issuer must be evaluated against the app contract.

### 11.2. Tokens/sessions outliving cutover

When switching IdPs or removing groups, app sessions can persist. ID tokens, access tokens, refresh tokens, cookies, API keys, and local sessions have different lifetimes.

Leaver and emergency revocation designs need:

- Visibility into which IdPs an app still trusts;
- APIs/processes to revoke sessions/refresh tokens where supported;
- Awareness that self-contained tokens remain valid until expiration;
- Risk-based session lifetimes, step-up auth, and reauthentication;
- Reconciliation of real access paths at apps/resource servers;
- Documentation of systems lacking instant revocation, paired with SLAs and mitigations.

Never lower MFA requirements merely to boost pilot login success rates. Any exception must be limited in scope/duration with approval and auditing.

## 12. SCIM, connectors, and parallel entitlement sync

### 12.1. Identifiers that must stay scoped

SCIM defines service-provider-assigned **`id`** and client-managed **`externalId`**. When both old and new apps receive provisioning, each app may assign different `User.id`/`Group.id` values for the same canonical person/group.

Example:

| Value | Issuing system / scope | Usage |
|---|---|---|
| Canonical person ID | Identity registry | Links same person across both systems |
| Old SCIM `User.id` | Old application | Operates on user resource at old SP |
| New SCIM `User.id` | New application | Operates on resource at new SP |
| SCIM `externalId` | IAM client per contract | Links identity to resource as supported by provider |
| `Group.id` | Each SCIM SP | References members within that provider |
| OIDC `issuer + sub` | IdP issuer | Authenticates principal to RP |

Never copy the old service provider's ID into the new provider's resource ID field unless the target explicitly documents a supported migration mechanism.

### 12.2. Safe provisioning techniques

- **Idempotency:** re-sending an event creates no unintended duplicate accounts/roles.
- **Deterministic mapping:** identical inputs and mapping versions produce identical decisions.
- **Retry/backoff:** honor rate limits and separate transient errors from data errors.
- **Per-target outcome:** never mark a batch successful if one application failed to update.
- **Ordering:** stale events must never overwrite newer state.
- **Membership semantics:** add/remove elements rather than accidentally replacing the entire group.
- **Soft delete/disable:** understand vendor differences and retention.
- **Reconciliation:** read back actual accounts/groups/roles, including direct grants.
- **Pause switch:** halt a writer causing mass errors.

A successful SCIM API response only proves the call was processed by the SP's handler—not that API keys, sessions, or local permissions are gone.

### 12.3. Controlled operating mode

~~~yaml
dualRun:
  mode: cohort-coexistence
  sourceOfTruth:
    lifecycle: authoritative-hr
    canonicalIdentity: identity-registry
    businessRoles: iam-policy
  cohorts:
    - name: group-a
      primaryIdentityPath: old-idp
      productionWriter: old-connector
    - name: group-b
      primaryIdentityPath: new-idp
      productionWriter: new-connector
  comparison:
    normalizeIdentity: true
    normalizeEntitlements: true
    readActualTargetState: true
  controls:
    quarantineAmbiguousIdentity: true
    holdUnexpectedBulkChanges: true
    checkEventVersion: true
    auditChanges: true
~~~

This YAML is a **lesson-defined illustrative config contract**, not a standard config file for an IAM product. Its goal is making primaries, writers, comparators, and guardrails explicit.

## 13. Groups, roles, RBAC/ABAC, and SoD across both systems

### 13.1. Migrating by effective access

Directory groups and app roles are not always 1:1 equivalent.

| Source config | Target config | What to verify |
|---|---|---|
| Sales-HCM group | TeamReader + scope=HCM | Cannot view other teams' data |
| FinanceApprover | FinanceApprove with limit | Approval workflow and SoD |
| Nested Sales group | Direct target memberships if target lacks nesting | No missed or excess permissions |
| Legacy admin | Least-privilege admin roles | Do not auto-grant global admin |
| Direct app export role | Approved sensitive data export permission | Do not migrate all exceptions by default |
| Contractor project group | Time-bound project role | Revoked at contract end |

Evaluate by **action, resource, scope, conditions**. Matching group/role names do not prove equivalence; having the right IdP group does not guarantee app roles updated.

### 13.2. Dynamic and nested groups

When the old source supports nested groups while the target accepts only direct memberships, the entitlement engine may need to expand effective membership. Guard against cycles, namespaces, group owners, missing groups, duplicates, and multiple paths granting the same entitlement.

Dynamic groups driven by department or `employmentType` need normalized attributes and authoritative sources. Missing/unknown values must never map into a strong default role.

### 13.3. Cross-system SoD

A user might hold a `Requester` role in the old app while receiving an `Approver` role in the new app. Check SoD **across combined cross-system permissions**, not merely app by app.

For example, the same person must not create a vendor in ERP-Legacy and approve payments to that vendor in ERP-Cloud if separation of duties forbids it. Dual run needs a catalog of conflicting actions to detect combined entitlements.

### 13.4. Direct grants and exceptions

Some permissions live outside groups/SCIM: local admins, delegated permissions, record ACLs, database grants, and PAM entitlements. Inventory them, assign owners, migrate valid ones, and revoke obsolete ones. Temporary exceptions need expiries/approvers and post-go-live reviews.

## 14. Guardrails: protecting against mass incidents

### 14.1. Incomplete source state is not a leaver

Inputs include at least:

- Verified full snapshot;
- Partial update with only changed fields;
- Explicit effective `terminated` event;
- Source timeout/unavailability;
- Truncated batch, bad filter, or abnormally empty set.

If the new pipeline interprets "user absent from faulty snapshot" as "departed," it can emit thousands of deactivation commands. Designs must separate **source unavailable/incomplete** from **confirmed leaver**.

### 14.2. Hold / verification conditions

- Deactivated accounts or removed group memberships spike abnormally;
- Unmapped accounts exceed baseline;
- A department/tenant loses nearly all users in a single batch;
- Sudden surge in privileged or admin role grants;
- Permission divergence exceeds approved scope;
- One account maps to multiple canonical identities;
- Out-of-order events flip a leaver's state;
- Critical IdPs/apps suffer sharp login/provisioning failure spikes.

**Specific thresholds must be calibrated to baseline data, scale, and risk**—never copy illustrative numbers as standards. Holds should block only suspect operations; trustworthy leaver events must still meet SLAs.

### 14.3. Protecting production during shadow mode

Shadow pipelines need only read permissions and isolated compute environments. Never use production write credentials if unnecessary. Segregate audits and test data, preventing dry-run jobs from sending notifications or altering real accounts.

## 15. Data flow, event ordering, and idempotency

### 15.1. Timestamps

A lifecycle event may carry:

| Field | Meaning |
|---|---|
| eventId | Deduplication key |
| sourceSystem | Authoritative emitting system |
| sourceVersion/sequence | Logical order at the source |
| effectiveAt | Timestamp when business change takes effect |
| emittedAt | Timestamp when event was emitted |
| receivedAt | Timestamp when IAM received it |
| processedAt | Timestamp when system applied it |
| mappingVersion/policyVersion | Rules used to compute the decision |

If the source lacks reliable sequence numbers, verify current state directly against the authoritative source. Relying solely on `receivedAt` turns replayed old events into fresh updates.

### 15.2. Pre-write decision pseudocode

~~~text
processIdentityEvent(event):
    verifyTrustedSource(event)
    if alreadyProcessed(event.eventId):
        return NO_OP

    person = resolveVerifiedCanonicalIdentity(event)
    if person is ambiguous:
        quarantine(event)
        return NEED_REVIEW

    if event.version < currentAcceptedVersion(person):
        return STALE_EVENT

    current = fetchAuthoritativeLifecycleState(person)
    desired = evaluateCurrentPolicy(
        person, current, mappingVersion, approvedExceptions
    )

    shadowResult = evaluateNewPipelineWithoutWriting(person, desired)
    compareNormalizedPolicyResults(desired, shadowResult)

    if unexpectedBulkGrantOrRevoke(desired):
        pauseAffectedWriterAndRequestApproval(event)
        return HOLD

    for each target in authorizedTargets(person.cohort):
        applyIdempotentlyUsingAssignedWriter(target, desired)
        reconcileActualTargetAccess(target, person, desired)

    audit(event.eventId, person.id, mappingVersion, results)
~~~

This is **pseudocode** illustrating control-plane thinking, not production code. Real pipelines need transactions/queues or outboxes, concurrency control, retries, timeouts, partial-failure handling, audit trails, and scoped connector privileges.

### 15.3. Dual writes and partial failures

For example, disabling a user succeeds in IdP-A yet fails in IdP-B. Never mark an event "DONE" just because one target succeeded. Track **per-target** status with controlled retries, risk-based alerts, and actual-state reconciliation.

For irreversible operations like revoking credentials, deleting accounts, transferring data ownership, or sending alerts, design dedicated idempotency and compensation; never re-invoke blindly without checking current state.

## 16. End-to-end dual-run implementation process

### Phase 1 — Discover and define goals

1. Specify whether the project replaces identity source, directory, IdP, application, or multiple layers.
2. Inventory users, groups, roles, app accounts, service identities, tokens, and dependencies.
3. Define the canonical data model, identity crosswalk, and per-attribute authority.
4. Define desired state and effective permissions to preserve in each application.
5. Capture baselines for JML SLAs, login failures, provisioning errors, drift, and access reviews.
6. Define shadow/dual-run validation goals and exit criteria.

### Phase 2 — Prepare environment and contracts

1. Design evidence-backed old/new canonical identity mappings.
2. Author versioned attribute, group, role, and app-account mappings.
3. Configure the new system, trusts/connectors, and read-only shadow permissions.
4. Build a comparator normalizing outputs to business role / effective access semantics.
5. Configure logging, correlation IDs, dashboards, alerts, quarantine, and guardrails.
6. Establish the single-writer matrix, cohort boundaries, and rollback plan.
7. Verify sensitive data is restricted per retention/privacy policies.

### Phase 3 — Shadow/dry-run

- Run representative joiner/mover/leaver events through both engines.
- Compare normalized identities, roles, policy decisions, and effective times.
- Test unknown departments, null/absent fields, unresolved manager references, duplicate emails.
- Test duplicate/out-of-order events, empty source batches, and connector timeouts safely.
- Classify discrepancies, fix rules, or resolve exceptions with owners.
- Declare shadow passed only once all security-relevant differences are explained/accepted.

### Phase 4 — Pilot with live traffic and provisioning

Select a cohort representative of org units, roles, devices, apps, contractors, and privileged access. Test:

- SSO/MFA/conditional access via the target path;
- Account linking, SCIM create/update/disable, and JIT;
- Allowed/denied permissions, ABAC scope, and SoD;
- Token/session revocation, app-local roles, and legacy access;
- Service jobs, workload OAuth, owners, and secret rotation;
- Revocation for movers/leavers occurring during the window;
- Failover, pausing writers, and recovering with delta events.

### Phase 5 — Coexistence by cohort

1. Confirm cohort go/no-go against KPIs and evidence.
2. Shift write authority/traffic incrementally per the approved matrix.
3. Record event watermarks, snapshots, and mapping/policy versions.
4. Apply JML deltas using latest state; block duplicates and stale events.
5. Read actual state from both old and new systems, separating expected diffs from security drift.
6. Handle incidents and exceptions with owners, SLAs, and rollback triggers.
7. Expand cohorts only when effective permissions and revocations pass.

### Phase 6 — Full cutover and retirement

- Confirm the new system holds clear authority for migrated flows.
- Reconcile users, groups, roles, MFA, sessions/tokens, app-local direct grants, and workloads.
- Verify zero unapproved access dependencies remain on the old IdP/connectors/apps.
- Revoke old credentials, signing trusts, clients, API keys, local accounts, and admin rights per plan.
- Retain mappings/audits long enough for auditing and rollback per retention policy.
- Obtain evidence-backed acceptance from security, IAM, operations, and app owners.

## 17. KPIs and exit criteria

Never rely on a single KPI like "100% users synced" to end a dual run.

| KPI | Measurement | Meaning |
|---|---|---|
| **Verified identity mapping coverage** | Identities with verified old/new links / total in scope | Risk of mis-linking or duplicates |
| **Normalized policy agreement** | Equivalent permission decisions / total comparable decisions | Policy and mapping logic |
| **Entitlement drift** | Actual vs. desired permissions, split by type and risk | Grant/revoke defects |
| **Privileged drift / SoD violations** | Unapproved privileges / conflicting role combinations | High priority risk |
| **Duplicate/orphan account rate** | Unintended duplicate/ownerless accounts / total accounts | Linking and lifecycle quality |
| **Provisioning success/latency** | Operations reaching expected state and per-target latency | Connector operability |
| **Leaver revocation latency** | Time from effective leaver until access paths are revoked | SLA compliance and residual access reduction |
| **SSO/MFA failure rate** | Errors by app, cohort, browser, device, and root cause | User and policy impact |
| **Reconciliation lag** | Delay between source change and drift detection/remediation | Timeliness |
| **Unresolved exceptions** | Count and age of cases awaiting approval | Cohort closure readiness |
| **Old-path dependency count** | Apps/tokens/clients still needing old path | Retirement readiness |
| **Rollback rehearsal result** | Outcome of recovering right JML and permissions | Incident readiness |

**Exit criteria** must be approved upfront, prioritizing zero unresolved **critical security drift** per organizational policy, passing leaver/privileged tests, clear ownership, and governed open exceptions. Specific numbers are set by operations from baselines and risk—do not treat these examples as universal standards.

## 18. Security and auditing during parallel operation

### 18.1. Pipeline privileges

- Shadow engines should use **read-only** rights and separate credentials from production writers.
- Writers must hold least privilege per resource/capability, never Global Admin by default.
- API secrets, signing keys, and tokens are managed in a secret manager/vault and rotated per runbook.
- Separate approvers of privileged grants from migration operators where needed.
- PII-bearing mappings/crosswalks must be encrypted, access-controlled, and retention-bounded.
- Group/role exceptions require an owner, expiry, and review.
- Break-glass accounts are governed, monitored, and independently drilled for federation outages.

### 18.2. Audit trail to retain

| Audit field | Purpose |
|---|---|
| eventId, correlationId | Connects source → old/new IAM → targets |
| canonicalPersonId, old/new account IDs | Pinpoints exact subject across both systems |
| sourceSystem, sourceVersion, effectiveAt | Explains lifecycle state used |
| mappingVersion, policyVersion | Explains decision differences |
| cohort, target, writer | Identifies which system had write authority at the time |
| before/after, desired/actual | Reconstructs permissions and detects drift |
| actor, approver, exception, ticket | Accountability for approval and resolution |
| timestamp, outcome, retry, error | Investigates latency, partial failures, or incidents |

Never log passwords, raw access tokens, refresh tokens, private keys, or unnecessary sensitive HR data. When storing claims/attributes for reconciliation, apply data minimization and masking as appropriate.

## 19. Service accounts and workload identities during dual run

Non-human accounts do not typically receive JML events straight from the HRIS, yet they still have human or team owners.

| Component | What to reconcile before/after | Risk |
|---|---|---|
| OAuth client / service principal | Client ID, issuer, audience, scope, owner | Old tokens still used; overly broad target scope |
| Integration bot | App account, API roles, webhook tokens | Duplicate bots or lost owner |
| CI/CD job | Federation trust, secrets/certificates, permissions | Broken jobs or excessive privileges |
| OS service account | Directory/groups and service dependencies | Broken authentication; lingering old credentials |
| Break-glass admin | Access when IdP fails, MFA, audit | Locked out or becomes a bypass |
| Third-party workload | Partner trust, owner, expiry | Old connections retain access |

A proper dual-run workflow for bots:

1. Inventory workloads, owners, targets, and current permissions.
2. Create least-privilege target identities/credentials.
3. Run integration tests on safe data; monitor API behavior and audits.
4. Switch clients/endpoints with owner approval.
5. Revoke or rotate old tokens once the new path passes; check if anything still uses old credentials.
6. If an individual owner leaves, transfer accountability via the registry and access reviews; never cut production jobs without assessing dependencies.

Non-human identities require their own **lifecycle for ownership, credentials, and entitlements**, even though their human owners participate in JML.

## 20. Cutover and rollback: restore state, do not blindly restore permissions

### 20.1. Cutover checklist

Before approving:

- [ ] Complete inventory of components, apps, IdPs, connectors, tokens, groups, and owners.
- [ ] Identity crosswalk and role/attribute mappings verified.
- [ ] Single-writer matrix per target/cohort, with zero unresolved write conflicts.
- [ ] Shadow and pilot proved policy/effective access, including negative tests.
- [ ] JML joiners, movers, leavers, rejoiners, contractors, and service identities tested.
- [ ] Guardrails ready for empty sources, ambiguous mappings, and bulk grants/revocations.
- [ ] Snapshots, event watermarks, delta replay, audits, and reconciliation ready.
- [ ] MFA, SSO, SCIM, local auth, session/token revocation, and PAM passed tests.
- [ ] Go/no-go approvers, on-call staff, and incident procedures ready.
- [ ] Rollback rehearsed with JML events occurring post-snapshot.

### 20.2. Incidents triggering pause/failback

- Wrong-person mapping causing apps to attach data to another user's account;
- Granting privileged roles or data scopes without approval;
- Leavers still signing in via old/new paths;
- Widespread SSO/MFA outage on critical systems;
- Widespread provisioning errors and runaway queues;
- Missing HRIS/contractor data triggering bulk revocations;
- One writer overwriting state of a migrated writer;
- Detection of out-of-policy access or critical SoD violations.

Define **when to pause a single target/cohort vs. when to fail back more broadly** in the approved playbook.

### 20.3. Rollback runbook

1. **Pause faulty writer**; preserve event logs, mapping/policy versions, snapshots, and backlogs.
2. Determine which access remains valid under **current JML state**.
3. Designate authoritative systems for lifecycle, roles, and each target in the recovery plan.
4. Restore routing/trust/connectors in controlled order; never run two competing writers simultaneously.
5. Recompute desired entitlements and replay deltas with deduplication/ordering.
6. Never reactivate leavers or restore roles validly revoked after the snapshot.
7. Reconcile actual accounts/groups/roles, SSO/MFA, tokens/sessions, and PAM across both old and new paths.
8. Record the incident, root cause, approvers, and required fixes before retrying cutover.

**Rollback is not just switching DNS or login URLs back.** Changes like deleting accounts, merging identities, revoking credentials, or moving data ownership may not reverse completely.

## 21. Case study: migrating from IAM-A to IAM-B by department

A hypothetical company has **1,400 employees, 120 contractors, and 30 applications**, using a primary HRIS, AD/IdP-A, and several SCIM connectors. It wants to migrate to directory/IdP-B and a new IAM policy engine.

### 21.1. Discovery and design

The team finds:

- 18 SAML/OIDC apps, 8 SCIM/API apps, and 4 apps still using LDAP/local auth;
- Several apps store users by internal IDs, requiring pre-linking when subjects change;
- 12 permission groups have nested memberships;
- One app holds direct roles unmanaged by SCIM;
- Two integration bots hold old API keys;
- Multiple mover/contractor-expiry events occur daily.

The team keeps the HRIS authoritative for employees and the contractor system authoritative for contracts. Canonical IDs remain unchanged; old and new source/account IDs link via an approved crosswalk.

### 21.2. Shadow run

During shadow mode, IAM-B reads events and computes desired roles without writing production. The comparator flags:

1. Department `FIN-01` in the old HRIS maps to `finance` in the new model: **format difference with identical semantics**, not security drift.
2. Mapping group `Sales_HCM` to role `SalesManager` in the new app opened tenant-wide data: **critical security drift**, requiring a role scope fix.
3. Several unresolved manager references: routed to quarantine rather than guessing managers by email.
4. An old mover retry risked re-granting revoked access: added version/state checks.

The team starts the pilot only after fixing mappings and approving remaining differences.

### 21.3. Pilot and coexistence

Pilots one department with regular users, monitored admins, contractors, and service accounts. Meanwhile:

- IAM-A handles unmigrated cohorts;
- IAM-B writes only authorized targets/cohorts;
- Policy engines evaluate the same owner-governed desired state;
- Both systems log audits and read actual access for reconciliation;
- Leavers are processed on whichever IdP/apps remain reachable.

An employee transfers from Sales to Finance during the pilot. IAM-B grants Finance, yet the old app retains Sales export rights due to a direct grant. Reconciliation catches it and the app owner revokes the local right, followed by live API/export testing.

### 21.4. Incomplete source data incident

In the example, an HRIS batch omits most records due to an export bug. If the pipeline treated everyone absent from the batch as a leaver, mass accounts would be disabled. The guardrail detects insufficient input and places the batch on hold; source data is reconciled before permitting mutations. Valid, independently verified leaver events still execute within SLA.

### 21.5. Acceptance and retiring the old system

Each cohort passes only when:

- Account linking and role scopes are accurate;
- Zero critical security drift remains open;
- SSO/MFA and SCIM/APIs work properly, including leaver revocation;
- App-local permissions, tokens, and service identities are reviewed;
- Audits, mapping versions, exception owners, and rollback rehearsals are complete.

Only after stabilization does the organization retire unneeded old trusts/connectors/credentials, retain crosswalks per policy, and sign off acceptance.

**Takeaway:** A dual run is a conditional verification mechanism before handing over operational control. It is safe only when every permission has an owner, every identity has a verified link, and every active access path obeys the same lifecycle policy.

## 22. Acceptance test suite

| ID | Scenario | Expected outcome |
|---|---|---|
| T01 | Shadow pipeline receives event handled by production | Produces comparison output only; makes zero target writes |
| T02 | Old/new systems share email yet have different subjects | Links right canonical ID; creates no new account |
| T03 | Two people share email or email is reused | Does not auto-merge; quarantined |
| T04 | HRIS changes source IDs during migration | Preserves source crosswalk and identity continuity |
| T05 | Joiner has future start date | Grants zero access before valid time |
| T06 | Mover changes department | Grants new and revokes old access across active targets |
| T07 | Leaver during coexistence | Blocks old/new IdPs, local apps, sessions/tokens within SLA |
| T08 | Rejoiner | Re-verifies; does not auto-restore old roles |
| T09 | Contractor expiry | Revokes per authoritative contract source |
| T10 | Partial HRIS update omits status field | Does not auto-disable user |
| T11 | Empty source snapshot due to error | Blocks mass deprovisioning and alerts |
| T12 | Duplicate JML event | Idempotent; no duplicate accounts/grants |
| T13 | Stale mover event arrives after leaver | Does not resurrect user/permissions |
| T14 | Two writers attempt updating same group | Detected; only authorized writer writes |
| T15 | Old/new roles share name yet differ in scope | Permission diff catches and blocks over-granting |
| T16 | Differently named roles share identical behavior | Comparator classifies as valid equivalence |
| T17 | Nested groups in old system, unsupported by target | Accurate effective membership and proper revocation |
| T18 | Dynamic group missing department | Does not grant broad role; handles exception |
| T19 | SoD conflict spanning old and new apps | Blocked or handled per policy/approval |
| T20 | New SCIM client mis-maps `User.id` | Does not update wrong resource; quarantined |
| T21 | Both JIT and SCIM can create users | Spawns zero duplicate accounts |
| T22 | SCIM returns `2xx` yet app role unchanged | Reconciliation sees pending/drift |
| T23 | One SCIM target fails, another succeeds | Per-target status and retry/ticket |
| T24 | SCIM group replaced with wrong list | Guardrail/acceptance catches abnormal membership loss |
| T25 | Old token retains group claim | Session/token handled per SLA and capability |
| T26 | App has local login bypassing IdP | Leaver still blocked on local path |
| T27 | App has direct admin grant | Reviewed and revoked if unjustified |
| T28 | Admin access via PAM in dual run | MFA, approval, audit, and least privilege pass |
| T29 | Service account owner departs | Owner handed over and credentials/permissions reviewed |
| T30 | OAuth workload changes issuer/client | API access obeys new scope; old credentials retired |
| T31 | App does not support two IdPs | Cut over per runbook with tested rollback |
| T32 | Authorized user reads in-team record | Allowed |
| T33 | Same user reads out-of-team record | Denied across both UI and API |
| T34 | Group/policy changes pending replication | Comparator separates lag from SLA-breaching drift |
| T35 | Source/new pipeline have different versions | Audit logs exact version and decision |
| T36 | Traffic cutover mid-JML events | Delta replay neither drops nor duplicates changes |
| T37 | Rollback after new leaver event | Does not re-enable validly revoked account |
| T38 | Rollback after new mover | Does not auto-restore old role |
| T39 | API limits/rate limits in pilot | Retry/backoff; never silently drops failures |
| T40 | Retire IdP-A while legacy app remains | Exit criteria block or enforce approved exception/owner/controls |

For each case, record **expected/actual result, cohort, system/tenant, simulated user/account ID, policy/mapping version, correlation ID, timestamp, tester, and exceptions**. Specifically, **negative authorization**, leaver, and privileged access cases must be verified at the policy enforcement system.

## 23. Handover checklist

### Pre-dual-run

- [ ] Listed IAM layers being migrated and owners for every component.
- [ ] Defined objectives for shadow, pilot, coexistence, and exit criteria.
- [ ] Verified old/new canonical identity crosswalk.
- [ ] Versioned attribute/role mappings, scopes, SoD, and app-local permissions.
- [ ] Source-of-authority / single-writer matrix by field/target/cohort.
- [ ] Event IDs, versions/effective times, idempotency, retries, and partial-failure handling ready.
- [ ] Baselines, completeness checks, bulk grant/revoke guardrails, and quarantine ready.
- [ ] Designs for SSO/MFA/SCIM, sessions/tokens, PAM, and service identities ready.
- [ ] Normalized-state comparator, audits, dashboards, and reconciliation ready.
- [ ] Test plan, cutover/rollback runbooks, on-call, and approvers ready.

### During dual run

- [ ] Shadow does not make unauthorized production writes.
- [ ] No two writers compete over the same resource state.
- [ ] Cohorts have clear owners and cutover windows.
- [ ] Identities/accounts and actual permissions are reconciled regularly.
- [ ] Joiners/Movers/Leavers, contractors, and rejoiners follow current policy.
- [ ] Privileged drift, SoD, and leaver accounts are prioritized.
- [ ] Exceptions have owners, SLAs, tickets, and expirations.
- [ ] Faulty sources, queue backlogs, and out-of-order events are detected.
- [ ] Tokens, local logins, legacy trusts, and workloads are not overlooked.

### Before retiring the old system

- [ ] Confirmed which apps and access paths still depend on the old system.
- [ ] Accepted actual roles/entitlements along with negative tests.
- [ ] Mapping, drift, JML latency, and provisioning KPIs meet approved thresholds.
- [ ] Zero unapproved residual privileged access remains.
- [ ] Rollback/failback and JML delta handling rehearsed.
- [ ] Old credentials, connectors, and tokens/trusts have clear revocation plans.
- [ ] Mappings and audits retained per policy with restricted access.
- [ ] Security, business, IAM, and operations owners signed off closure.

## 24. Common anti-patterns

**Letting two pipelines write the same group/role:** changes oscillate and old events re-grant access. Enforce single writers per resource/cohort and event ordering.

**Treating a successful shadow run as sufficient:** shadow mode does not prove real target tokens/sessions or connectors. Run a pilot with actual access and failure tests.

**Comparing raw strings instead of permission semantics:** yields false diffs from code changes or misses identically named broader roles. Normalize and compare `(action, resource, scope)`.

**Using email as the linking key:** creates duplicates or account hijacking. Use canonical IDs and verified crosswalks.

**Checking only sign-in:** misses direct grants, record-level access, and old tokens. Test positive/negative authorization alongside reconciliation.

**Cutting the old source right after migrating a few apps:** legacy apps or bots still depend on it. Inventory and exit criteria must be thorough.

**Sending leaver commands to only one IdP:** users can enter via the old IdP/trust or local apps. Govern every active access path.

**Using old snapshots during rollback:** resurrects revoked users and roles. Recompute desired state from current JML and replay deltas.

**Treating an incomplete export as mass deactivation:** causes major outages on source errors. Enforce quality checks and guardrails.

**Forgetting workloads and emergency admins:** old tokens, service principals, or ownerless privileges persist. Manage registries/PAM and credential lifecycles.

**Never defining an end to the dual run:** two architectures linger, complicating audits and expanding the attack surface. Set exit criteria, ownership, and a retirement plan.

## 25. Self-check questions

1. How does a dual run differ from shadow mode and active-active dual write?
2. Why should two writers never modify group memberships at the same service provider?
3. An employee switched IdPs while keeping the same email; how do you verify the right account?
4. What is the difference between normalized policy agreement and comparing group names?
5. If an app allows only one OIDC issuer, what cutover design options exist?
6. Which access paths must be revoked for a leaver during coexistence?
7. Why does blocking a user in the IdP not automatically end application sessions?
8. If an HRIS batch is empty, which states must the system distinguish before deprovisioning?
9. When an old mover event arrives after a leaver, what determines that it gets discarded?
10. Why must roles be compared by action, resource, scope, and condition?
11. When is an attribute format difference merely an expected difference?
12. If SCIM returns success yet app permissions have not changed, how do KPIs and reconciliation reflect that?
13. Why must SoD testing examine permissions across both old and new apps?
14. How must a service account whose owner departs be handled during dual run?
15. What evidence suffices to approve ending the coexistence phase?
16. If forced to roll back after recent movers and leavers, how do you avoid resurrecting old permissions?

**Hints:** Base answers on canonical identity, source authority, single writer, latest JML state, desired/actual state, sessions/tokens, group/role mapping, and audit evidence.

## 26. Glossary and reference materials

| Term | Meaning |
|---|---|
| **Dual run** | Phase where old and new IAM coexist under control |
| **Shadow mode** | New pipeline simulates calculations without touching production |
| **Coexistence** | Old and new systems serve assigned subsets of workload |
| **Cutover / rollback** | Official production switchover / controlled recovery |
| **Source of authority** | Source authorized to confirm data or decisions |
| **Single writer** | Single party holding final write authority for a slice of state |
| **Canonical identity** | Standardized identity linking IDs across systems |
| **Crosswalk** | Linkage table connecting old and new subject/account IDs |
| **Desired / actual state** | Policy-expected state / real state at targets |
| **Reconciliation / drift** | Comparing the two states and measuring divergence |
| **JML** | Joiner–Mover–Leaver: onboarding, role change, offboarding |
| **IdP / SSO / MFA** | Identity Provider / Single Sign-On / Multi-Factor Authentication |
| **SCIM** | Standard for managing Users/Groups between client and service provider |
| **RBAC / ABAC / SoD** | Role-Based / Attribute-Based Access Control / Separation of Duties |
| **PAM** | Privileged Access Management |
| **Idempotency** | Repeated processing produces no unintended duplicate effects |
| **Effective time** | Timestamp when a change takes business effect |
| **Watermark / event version** | Checkpoint and version supporting replay/reconciliation |
| **Guardrail / quarantine** | Safe-stop control / isolating ambiguous data |

Foundational references for implementation:

- **RFC 7643 — SCIM Core Schema:** users/groups, `id`, `externalId`, attributes, and representation rules.
- **RFC 7644 — SCIM Protocol:** create, update, PATCH, search, and client/service-provider interactions.
- **OpenID Connect Core 1.0:** issuer, subject, ID tokens, and federated authentication.
- **SAML 2.0 Core and Bindings (OASIS):** assertions, NameID, trusts, and federation.
- **NIST SP 800-53:** access control principles, least privilege, auditing, and access reviews.
- **Official documentation of HRIS, directory, IdP, IAM/IGA, PAM, and target apps:** account linking, federation, SCIM group behavior, token/session revocation, backup/restore, dual-trust support, and practical limits. Exact behavior varies by product and version.

**Final evaluation standard:** An IAM dual run achieves its purpose when users remain accurately recognized, grant and revocation policies execute consistently per current JML, no invalid residual access lingers, old/new access paths are governed, and the organization holds sufficient evidence to hand over operational control or recover safely.
