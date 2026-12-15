# Detecting Excessive Privileges in Least Privilege: From Signals to Evidence and Safe Revocation

## 1. What are excessive privileges and why proactively detect them?

**Least Privilege** (*the principle of least privilege*) requires a principal to hold **only the permissions necessary, within the appropriate scope and duration**, to carry out approved tasks. **Excessive privileges** (*overprivileged access*) are rights exceeding current valid need or policy—including overly broad operations, unrelated resources, permissions kept too long, or combinations creating unacceptable risk.

For example, an employee who only needs to **read reports** still retains permission to **delete reports**, or an engineer who moved projects still holds repository admin rights on the old project. Both can sign in legitimately; the issue lies in **authorization**, not necessarily authentication.

In **Identity and Access Management (IAM)** across the **Joiner–Mover–Leaver (JML)** lifecycle, excessive privileges accumulate across account creations, group grants, role moves, exception approvals, and workforce changes. An HR event processed cleanly at the IdP does not prove every target system revoked unneeded permissions.

**Detecting excessive privileges** is the process of:

1. **Inventorying** identities, accounts, relationships, grants, and permissions across systems.
2. **Computing expected access** from job duties, policies, approvals, and effective timestamps.
3. **Determining assigned and effective permissions** at each resource.
4. **Analyzing signals** such as usage, sensitivity, breadth, separation-of-duties conflicts, and ownership.
5. **Classifying evidence and confidence** before concluding which permissions are excessive.
6. **Revoking or narrowing under control**, checking both business impact and residual access.

**Never equate "rarely used" with "definitely excessive."** A rarely invoked emergency privilege, quarter-end duty, or standby account may still be required. Conversely, a frequently used admin right can still be **overly broad** if actual duties only require a small subset of operations.

## 2. Dimensions of excessive privileges

Excessive privilege does not mean merely having too many roles. It spans multiple dimensions:

| Evaluation dimension | Example | Detection question |
| --- | --- | --- |
| **Action** | Holds DELETE when work only requires READ | Which operations does the principal actually need? |
| **Resource** | Access to all repositories instead of one project | Which resources truly belong to the duty? |
| **Organizational scope (tenant/org)** | Admin rights across multiple tenants | Does access exceed the approved organization? |
| **Privilege level** | Permanent cloud administrator | Can a lower role or JIT/PAM be used? |
| **Time** | Unbounded handover access | After what milestone must access end? |
| **Work relationship** | Mover keeps old job groups | Is the underlying relationship/assignment still valid? |
| **Grant path** | Direct role outside IdP groups | Are paths missed when inspecting only groups? |
| **Permission combination** | Both creates and approves payments | Does this violate Separation of Duties? |
| **Machine identity** | Read-only bot holds org-wide API admin scope | What permissions does the workload need to complete its job? |
| **Delegation/escalation** | Service principal can edit IAM policies | Can existing rights escalate into higher privileges? |

A permission may fit along **action** yet be excessive along **resource**, or fit both yet be excessive in **duration**. Hence, simple role-name comparisons usually fall short.

## 3. Four data layers: expected, assigned, effective, and used access

This is the most critical distinction in this lesson.

| Layer | Content | How used |
| --- | --- | --- |
| **Expected access** | Permissions **that should exist** given job, policy, approvals, and current time | Baseline for finding missing/excess rights |
| **Assigned access** | Roles, groups, ACLs, grants, policies, and memberships **configured** | Grant evidence in admin systems |
| **Effective access** | Actions the system **can actually permit** after combining all policies, conditions, and paths | Primary basis for determining real risk |
| **Used/observed access** | Actions seen in logs/telemetry over the observation window | Signal for narrowing rights and gauging frequency |

For example, Lan was approved for **READ repository Atlas**. Observed data:

~~~text
Expected:
    READ repository Atlas

Assigned:
    Group project-atlas-developers
    Direct role RepositoryAdmin on Atlas

Effective:
    READ, WRITE, DELETE, MANAGE_ACCESS on Atlas

Observed 90 days:
    READ 210 times
    WRITE 0 times
    DELETE 0 times
    MANAGE_ACCESS 0 times
~~~

**Permissions exceeding expected access are strong excess candidates**, especially an unapproved direct admin role. Logs only boost confidence that a privilege was unneeded during the observation window—they never prove Lan will not need WRITE on an upcoming task.

### Drift matrix

| Expected | Effective | Meaning |
| --- | --- | --- |
| ALLOW | ALLOW | Matches the checked rule |
| ALLOW | DENY | Missing access or provisioning/policy bug |
| DENY | ALLOW | **Excess privilege or authorization flaw** requiring action |
| DENY | DENY | Matches the checked rule |
| UNKNOWN | ALLOW/DENY | Insufficient data on need; cannot conclude |
| ALLOW/DENY | UNKNOWN | Cannot observe/compute actual access; needs reconciliation |

A single check never covers all actions and resources. When claiming "verified," state **the scope and timestamp** of the evidence.

## 4. Categorizing excess privileges to find root cause

| Finding group | Signal | Pre-investigation certainty |
| --- | --- | --- |
| **Access outside current role** | Old role missing from expected access | High if task source and mapping are verified |
| **Post-Leaver access** | Account/token still ALLOWs after cutoff | Top priority when backed by real access evidence |
| **Exceeds approval** | Assigned/effective exceeds approved grant | High if approval records are complete |
| **Broad/wildcard privileges** | Admin, `*`, or org-wide access | Risk signal; inspect full policies/denies/boundaries |
| **Unused privileges** | No activity during measurement window | Candidate only; check logs and business cycles |
| **Ownerless privileges** | User/service account, grant, or group has no accountable owner | Governance failure and elevated risk |
| **Expired time-bound rights** | `approvalUntil` has passed | High if effective hours and exceptions are clear |
| **Non-standard direct rights** | Local ACL/role not originating from IGA | Verify whether an out-of-band approval exists |
| **Toxic combinations** | Both creating and approving transactions | Can violate SoD even when both rights are actively used |
| **Self-escalation paths** | Can edit roles, IAM policies, secrets, or mint credentials | Requires simulating permission chains, not just role names |

Cases can overlap. A service account with wildcard permissions and no owner is simultaneously an **overprivileged candidate** and an **orphaned identity risk**.

## 5. Inventorying identities and permissions: beyond reading IdP groups

For complete detection, know **who or what holds permissions via which path**:

- **Humans:** employees, contractors, interns, partners, guests, and multi-engagement workers.
- **Accounts:** IdP accounts, SaaS local accounts, database users, repository accounts, cloud identities.
- **Groups and roles:** IdP groups, SCIM Groups, app roles, cloud roles, Kubernetes roles, nested groups.
- **ACLs and direct shares:** folder, document, bucket, repository, workspace, and object permissions.
- **OAuth grants:** scopes, audiences, consents, refresh tokens, Personal Access Tokens (PATs).
- **Special credentials:** API keys, SSH keys, certificates, sessions, break-glass accounts.
- **Workloads:** service accounts, managed identities, CI/CD jobs, service principals, bots, integrations.
- **Grant sources:** policy-driven birthright roles, individual approvals, direct grants, emergency exceptions, inheritance.

**Never assume IdP or SCIM knows every permission.** A SaaS account can keep local roles or separate tokens even after leaving an IdP group. Object ownership or direct shares can yield effective access absent from group reads.

Every finding must carry **namespace/tenant and target system**. Two identical usernames across two systems may not belong to the same person.

## 6. Linking person–employment–identity–account properly

Excess detection becomes dangerous if account A's rights are attributed to person B. In the IAM lifecycle, distinguish:

| Entity | Example | Role |
| --- | --- | --- |
| **Person** | `person-482` | Human recognized by the organization |
| **Employment/relation** | `emp-482-org-a` | Contract/engagement with effective dates and sponsor |
| **IAM identity** | `iam-482` | Governed digital identity |
| **IdP subject** | `issuer + sub` | Identifier minted by IdP |
| **Application account** | SaaS user id `u-482` | Record inside a specific system |
| **Workload identity** | `svc-report-exporter` | Machine identity with dedicated owner and purpose |

Auto-matching accounts solely by **email, full name, or phone number** breaks on changes, alias reuse, or collisions. When matching OIDC subjects, use **`issuer + sub`**. In SCIM, the SP's **server `id`** differs from the provisioning client's **`externalId`**; store mappings with tenant/source.

One person can hold **two concurrent valid employments**. When `org-a` ends, IAM must strip `org-a` access while preserving valid `org-b` access. **Never flatten all roles of a person into one contextless list.**

If account mapping is ambiguous, mark the finding **`UNVERIFIED_IDENTITY_LINK`** and route for investigation—never auto-revoke or auto-grant.

## 7. Data sources for detecting excessive privileges

| Source | Data provided | What not to infer |
| --- | --- | --- |
| **HRIS / sponsor system** | Employment relationships, worker type, start/end dates, department, manager | Does not know every live app permission |
| **IAM/IGA** | Expected access, approvals, policies, review campaigns | Approval does not prove target enforced it |
| **IdP/SSO** | Identity, groups, account state, authenticators, session metadata | IdP groups omit local ACLs/tokens |
| **SCIM/API provisioning** | Users/Groups and sync status at SP | SCIM success does not prove tokens were revoked |
| **PDP/PIP/PEP** | Policy version, attributes, ALLOW/DENY decisions, enforcement | Decision logs do not always reflect actual data retrieved |
| **SaaS/cloud/database** | Actual roles, policies, ACLs, owners, grants | Assigned rights may be blocked by explicit denies |
| **Audit logs** | Observed access inside observation window | Lack of logs does not prove non-use |
| **Asset/resource catalog** | Sensitivity, owner, tenant, criticality | Resource labels may be missing or stale |
| **Service catalog** | Workloads, owner teams, environments, duties | Workloads do not tie directly to owner's employment |

**Authoritative sources per attribute** are foundational. HRIS may own end dates, IGA owns approvals, resources own ownership, and targets supply observed grants. Never just pick whichever record has the newest `updatedAt` while ignoring data authority.

## 8. End-to-end excess privilege detection flow

~~~mermaid
flowchart TD
    S["HRIS / Sponsor / IGA<br/>Needs and approvals"] --> E["Compute expected access<br/>by identity, job, timestamp"]
    T["IdP / SCIM / SaaS / Cloud / DB"] --> O["Collect assigned and observed access"]
    L["Access logs / Policy decisions"] --> U["Analyze usage and telemetry"]
    E --> M["Identity correlation and normalization<br/>role, tenant, resource, action"]
    O --> M
    M --> F["Compute effective access per policy"]
    F --> D{"Expected != effective?"}
    D -->|"Yes"| C["Excess / missing access candidate"]
    D -->|"No"| K["Check other risk signals"]
    U --> K
    K --> C
    C --> R["Assess evidence, risk, owner<br/>false positives and exceptions"]
    R --> P["Propose least privilege remediation"]
    P --> A["Approve, revoke/narrow under control"]
    A --> V["Read back at target + test ALLOW/DENY"]
    V --> G{"Desired state achieved?"}
    G -->|"Yes"| Z["Audit and close finding"]
    G -->|"No/unclear"| X["Keep open, assign owner and deadline"]
    X --> R
~~~

When computing full effective access is infeasible, separate **assigned access inventory** from **verified effective access**. Never label configuration-listed rights as verified.

## 9. Computing effective access: a role is not the whole story

**Effective access** combines policies that may include:

- **RBAC:** roles, groups, role hierarchies, and permission mappings.
- **ABAC:** employment state, project, clearance, time, resource properties, and context.
- **PBAC:** Policy Decision Point (PDP) combining rules, explicit-deny precedence, and obligations.
- **ACL/ReBAC:** ownership, direct shares, and graph relationships.
- **Scopes and audiences:** OAuth access token limits at APIs.
- **Cloud boundaries:** explicit denies, organization policies, permissions boundaries, session policies, or resource-level policies by platform.
- **Credential status:** disabled accounts, revoked tokens, or expired sessions.

For example, a cloud wildcard statement **does not prove the subject gets ALLOW on everything** if org boundaries, explicit denies, or resource conditions block it. Yet a wildcard remains a **high-priority signal to inspect** because if other guardrails shift, exposure widens dangerously.

### Modeling access as a tuple

~~~text
Entitlement:
    subject = iam-482
    action = REPORT_READ
    resource = project-atlas/*
    tenant = org-a
    source = approved-role:ReportReader
    effectiveFrom = 2026-10-01T00:00:00+07:00
    effectiveUntil = not-set-by-source

Decision:
    allowed = verifiedIdentity
              AND tokenValidForAPI
              AND currentEmploymentRelationForOrgA
              AND policyGrantsReportRead
              AND requestedResourceBelongsToAtlas
              AND noHigherPriorityDeny
~~~

Illustrative model. "effectiveUntil not set" means unbounded only when confirmed by an authoritative source; **missing values caused by data bugs** must never default to indefinite access.

## 10. Detecting excess access by comparing expected vs. assigned

**Expected–assigned diff** provides rule-based detection. Expected access comes from **job role, department, organization, project assignments, approved access requests, and time-bound exceptions**.

Examples:

| Account | Expected permissions | Assigned permissions | Preliminary finding |
| --- | --- | --- | --- |
| Lan, Analyst `org-a` | READ Atlas | READ Atlas | Match |
| Lan, Analyst `org-a` | READ Atlas | READ Atlas + ADMIN Atlas | Admin is an excess candidate |
| Binh, Mover to Nova | READ Nova | READ Atlas + READ Nova | Atlas may be residual access |
| Hoa, Leaver `org-a` | No `org-a` access | Active PAT in `org-a` | Investigate and prioritize |
| `svc-exporter` | EXPORT one workspace | Tenant-wide SaaS ADMIN | Narrow machine permissions |

This **target reconciliation** is not yet proof of real access if assignments are unenforced or blocked by deny layers. Verify:

1. Was expected access built from **latest source records and exact effective time**?
2. Are there **out-of-band approvals or exceptions** missing from expected?
3. To which actions/resources does the role map at the target?
4. Were direct rights, nested groups, or ownership missed?
5. When calling the real API, does PEP ALLOW or DENY?

**Editing expected access just to match an existing excess privilege is backwards.** Target access must rest on business need and independent approval.

## 11. Detecting excess access from usage logs

**Usage analysis** spots granted permissions showing no activity over a suitable window. This helps identify rightsizing candidates, especially for high-risk or high-cost privileges.

Signals:

- Sensitive actions like DELETE, ADMIN, or MANAGE_ACCESS never used.
- Standing admin role where the user only performs reads.
- Client holds **write** OAuth scopes yet calls only READ endpoints.
- Workload has access to many APIs yet calls only one.
- Groups/ACLs persist long-term with zero observed valid use.

### Why "0 uses" is not conclusive proof

- **Log window shorter** than business cycles: month-end, quarter-end, year-end.
- **Incomplete log sources**: app skips logging object-level calls, batch jobs, or alternate paths.
- **Short retention** or rotated/purged logs.
- **Standby access** kept for disaster recovery or incident response.
- **Policy permitted access yet no demand arose** during measurement.
- **Valid operations blocked upstream of PEP**, producing no success events.

Therefore, record **observation length, covered systems/endpoints, what counts as usage, and telemetry confidence**. Never auto-revoke critical permissions solely due to absent logs.

## 12. Observation windows, business cycles, and rare events

Organizations can classify permissions by **expected cadence**:

| Permission type | Typical cycle | Check before concluding unused |
| --- | --- | --- |
| Daily dashboard read | Daily/weekly | Are API logs complete? |
| Monthly report export | Monthly | Observed across one or more closing periods? |
| Quarter-end close | Quarterly | Were peak closing windows covered in logs? |
| Year-end audit | Yearly | Is there a scheduled duty and valid approval? |
| Break-glass | Emergency only | Verification flow, owner, monitoring, out-of-band guards |
| Scheduled maintenance | Maintenance window | Owner confirms schedule and technical need |
| DR/failover workload | Failover only | Recovery drills and valid state-transition capability? |

**No 30/60/90-day cutoff fits every permission.** A threshold can **trigger a review alert**, yet revocation decisions require resource type, task cadence, observability, and risk.

Rarely used privileges need not sit standing 24/7. Shrink risk with **Just-in-Time (JIT), Privileged Access Management (PAM), time bounds, and on-demand approvals** rather than standing Administrator access.

## 13. Detecting broad permissions and high privileges

Rule-detectable configuration signals:

| Config signal | Potential risk | Further checks |
| --- | --- | --- |
| Long-term **Admin/Owner** | Can alter permissions, configs, or data | Operational need, scope; can JIT/PAM apply? |
| **Wildcard action/resource** | Potentially allows broad actions/resources | Explicit denies, boundaries, conditions, tenants |
| **Cross-account/trust role** | Can reach extra cloud accounts | Trust policies, principals, external conditions, role chains |
| **Permission to manage IAM** | Can grant rights to self/others | SoD, approvals, boundaries, escalation paths |
| **Secret read/decrypt** | Exposed credentials open other systems | Secret scope, key policies, governance |
| **Database superuser** | Access across schemas and tables | Real DBA tasks; separate app accounts |
| **Kubernetes `cluster-admin`** | Full cluster control | Minimal namespaces/roles and workload boundaries |
| **SaaS organization owner** | Manages users, billing, or org-wide data | Valid owners, backup accounts, auditing |

"Can modify IAM" must also check **indirect escalation**, such as editing trust policies, minting new credentials, changing service account permissions, or reading secrets leading elsewhere.

Do not judge from a policy name like "ReadOnly." Real privileges derive from **policy content, conditions, resource policies, inheritance, and enforcement**. An internally named `Reader` role could still grant WRITE.

## 14. Separation of Duties (SoD) and toxic combinations

**Separation of Duties (SoD)** stops one individual from holding conflicting capabilities that combined could bypass business controls.

| Permission A | Permission B | Risk |
| --- | --- | --- |
| Create vendor | Approve payment to that vendor | Self-create and self-approve transactions |
| Create account | Approve privileges for that account | Self-mint privileged access paths |
| Write code | Self-approve and deploy to prod outside process | Bypasses independent review |
| Author IAM policies | Delete or alter related audit logs | Conceals permission changes |
| Manage secret keys | Execute uncontrolled transactions using keys | Blurs administration and usage |

**SoD violations occur even when both permissions are used frequently**, so unused-permission checks miss them. Maintain an **SoD rule matrix**, resource scope, actor, approval, and compensating controls for approved exceptions.

Distinguish **static SoD** (cannot hold two roles concurrently) from **dynamic SoD** (may hold roles yet cannot self-approve a transaction you created). PDP/PEP or business workflows must enforce the chosen control.

## 15. Role mining: spotting redundant roles and bad bundles

**Role mining** analyzes entitlement distribution and usage patterns across principals to spot:

- Roles with no users or no owner;
- Roles carrying unusually high permissions for a job family;
- Many overlapping near-duplicate roles hard to govern;
- Direct entitlements sitting outside standard role models;
- Inherited permissions with unclear source and no approval;
- Individuals holding admin rights despite peers doing the same work read-only.

For example, within job code **`DataAnalyst`**, 20 people hold **`READ_REPORTS`**, while 1 also holds **`MANAGE_USERS`** and **`DELETE_DATA`**. That is an **outlier** to review, not proof of wrongdoing: they might be a team lead or hold an approved temporary support duty.

**Role mining should surface candidates**, not auto-create roles/entitlements solely from usage behavior. Logs capture habits and may include policy-violating actions; **never turn past misconduct into proof of legitimate access need**.

## 16. ABAC, PBAC, and PDP in detecting excess privileges

A role granted at IdP or app may be bounded by **Attribute-Based Access Control (ABAC)** conditions:

~~~text
ALLOW READ(report) IF:
    subject.employmentStatus == ACTIVE
    AND subject.organizationId == report.organizationId
    AND report.projectId IN subject.approvedProjects
    AND subject.hasEntitlement("REPORT_READ", report.projectId)
    AND noHigherPriorityDeny
~~~

**Policy-Based Access Control (PBAC)** structures rules into governed policies. **PDP (Policy Decision Point)** evaluates Permit/Deny/NotApplicable/Indeterminate; **PEP (Policy Enforcement Point)** blocks or allows requests; **PIP** supplies attributes; **PAP** manages policies.

Excess privilege can stem from:

- **Broad role assigned**, even while PDP currently denies: latent risk if policy changes.
- **Missing tenant filter**: API ALLOWs cross-org requests despite read scope.
- **Stale attributes**: Mover/Leaver happened yet PIP still serves old projects/roles.
- **PEP bypass**: download APIs or batch jobs skip querying PDP.
- **Over-long Permit cache**: cached decisions keep permitting access.
- **Broken policy combining**: Permit accidentally overrides emergency Deny.

For accuracy, test **effective access at the resource server**, not merely role lists or hidden UI buttons.

## 17. OAuth/OIDC: excess privileges via scopes, grants, and tokens

In **OAuth 2.0**, a client may hold broader **scopes** than needed, such as **`reports:write`** when only reading summaries. In **OpenID Connect (OIDC)**, **`openid`, `profile`, `email`** serve protocol identity/claims—not business roles.

| Signal | Risk | Check needed |
| --- | --- | --- |
| Client holds **admin/write scope** needing only read | Token can mutate beyond need | Registration, consent/grants, API scope contract |
| Unneeded **`offline_access`** | Refresh token persists across sessions | Grant and refresh-token lifecycle |
| Access token spans extra audiences/resources | Wide blast radius if leaked | Resource binding, `aud`, issuer policy |
| User-delegated token holds old roles | Mover keeps old access | Policy freshness and token revocation |
| App PATs outside IdP | Residual post-Leaver access | Inventory PATs and revoke inside product |
| Org-wide client credentials | Over-privileged workload | Owner, tenant scope, secret and action minimization |

**Scope constrains the token/client; it does not express full resource permissions.** A token with **`reports:read`** does not mean reading every report. Check audience, subject, tenant, roles/entitlements, and resource ownership.

**Revoking a refresh token does not necessarily block already-issued JWT access tokens.** Offline-validated tokens may remain accepted until expiration without denylists, security epochs, introspection, or policy re-checks. Post-Mover/Leaver excess reviews must account for still-accepted tokens and sessions.

## 18. IdP, SSO, and SCIM: what only signals access vs. what enforces it

**Identity Providers (IdPs)** manage authentication, groups, and SSO sessions per architecture. **SCIM** syncs **Users/Groups** to apps. Yet products do not map groups to roles identically.

A trace might show:

~~~text
HR event:        Mover approved
IGA expected:    Remove AtlasAdmin; Add NovaReader
IdP groups:      AtlasAdmin removed
SCIM group:      Request succeeded
SaaS local ACL:  AtlasAdmin still directly assigned
OAuth PAT:       Token with admin scope still active
Effective:       DELETE Atlas still ALLOW
~~~

This is a **high-value excess-access finding**: successful sync steps failed to strip rights at the enforcement layer.

During reconciliation, read back **accounts, groups, local roles, direct ACLs, ownership, PATs/sessions, and API decisions**. If a target lacks readback APIs, mark **`UNVERIFIED`** with an owned exception rather than claiming all access is gone.

**SSO is not authorization; SCIM deactivation is not universal token revocation.** Claims like "account disabled at IdP so access is definitely gone" must be verified empirically.

## 19. Joiner: catching over-provisioning at account creation

**Joiner** is the best stage to keep overprivilege from becoming habit:

1. HRIS/sponsor source verifies **identity, employment, organization, start date, and duties**.
2. IAM/IGA computes **baseline roles** by job/department/project with minimal rights.
3. Resource owners approve non-baseline or high-risk privileges.
4. Provision accounts via IdP, SCIM/APIs; never create local admins by default.
5. Inspect **all default groups and ACLs** assigned by apps to new accounts.
6. Compute effective access and test **permitted paths + denied paths** on test resources.
7. Reconcile created accounts against expected access and log exceptions.

### Joiner drift signals

| Signal | Consequence | Detection |
| --- | --- | --- |
| Account receives default admin group | Privilege escalation beyond duties | Diff baseline vs. target groups |
| Rehire's old roles auto-restore | Unjustified permissions | Compare new employment against old grants |
| Account active before start date | Early access | Check `effectiveAt` and target state |
| Wrong person–account link from duplicate email | Someone else's rights misassigned | Correlate via trusted IDs |
| SCIM Group mismatches real role | Under- or over-provisioning | Readback and policy/API tests |

Never treat **SCIM 201 Created** or a successful SSO login as proof a Joiner meets least privilege. **Excess access is determined only after reconciling against duties and effective rights.**

## 20. Mover: where excessive privileges accumulate most

**Mover** changes role, department, project, organization, or privilege tier. The top risk is **adding new rights without removing old ones** (*privilege creep*).

Example: an engineer moves from Atlas to Nova:

| Permission | Before Mover | Desired after Mover | Excess signal |
| --- | --- | --- | --- |
| READ Atlas | Yes | No | Still reads Atlas after effective time |
| ADMIN Atlas | Yes per old duty | No | Direct ACL/admin token still present |
| READ Nova | No | Yes after approval | Needs provisioning, not excess |
| ADMIN Nova | No | No unless approved | Overly broad default role |

### Detecting accumulated permissions

1. Fetch latest assignments with **`sourceVersion`/`effectiveAt`**.
2. Recompute **full expected access**, not just grant deltas.
3. Collect target groups, roles, ACLs, grants, tokens, and entitlements.
4. Find permissions persisting solely from **old roles or expired exceptions**.
5. Check whether an approved handover period exists.
6. Propose revocation of unjustified old rights with rollback/restore plans per process.
7. Afterward, verify **Nova ALLOW**, **Atlas DENY**, and reconcile at resource servers.

For time-bound handover access, record **approver, owner, resource, action, `expiresAt`**. An exception labeled "temporary" with no expiration is an excess-access review candidate.

## 21. Leaver: finding residual access and non-IdP entry points

When employment ends, **expected access** from that relationship normally drops to **zero permissions**, aside from independently valid engagements or explicitly authorized business exceptions.

Post-Leaver risk indicators:

- **IdP account disabled yet SaaS local user stays active.**
- **SCIM User `active=false`** yet PATs/API keys remain accepted by APIs.
- Refresh tokens/grants can still mint new access tokens.
- JWT access tokens stay accepted at resource servers checking only signature and expiry.
- Cloud service principals or keys once managed by the leaver lack a new owner.
- Groups, direct ACLs, repository ownership, delegated mailboxes, or document shares remain unrevoked.
- App sessions survive IdP logout.
- Accounts recreated by **stale Joiner/Mover retries** after Leaver occurred.

**Locking an account does not prove all access vanished.** Identify **usable access paths** and the actual timestamp APIs begin denying.

### Multi-engagement workers

If a person remains active in `org-b` after leaving `org-a`, never lock the entire identity unless policy requires. Strip **strictly `org-a` employment permissions** while keeping independently approved `org-b` rights. Never use one global `employmentStatus` flag to open or shut access across every tenant.

## 22. Service accounts and workload identities: excess rights without human logins

**Service accounts** and **workload identities** run automatically and lack interactive human login patterns. They may use client credentials, managed identities, certificates, private keys, or workload federation.

| Signal | Example | Detection control |
| --- | --- | --- |
| Overly broad scope | Read-only bot holds org admin | Compare job purpose with policy and scope |
| Shared credentials | Two workloads share one secret or principal | Inventory deployments and secret references |
| Ownerless | Old job keeps active client credentials | Service catalog vs. cloud IAM |
| Cross-environment | Dev CI can edit production | Check resource policies and environment boundaries |
| Long-lived tokens | Keys/PATs lack expiration or rotation | Credential age, last-use, and grant inventory |
| Defunct duty | Service retired yet rights linger | Deployment inventory and access logs |
| Privilege escalation | Workload can edit IAM or read admin secrets | Privilege escalation chain analysis |

A rarely used workload may still be vital for **disaster recovery**. An active production bot may need an **ownership transfer** when its maintainer leaves, rather than instant deletion. Still, review the departed person's rights, personal PATs, and secrets they could have known.

**Never force workloads through human MFA push prompts** on every API call. Proper controls are distinct machine identities, minimal scopes, audiences, expirations, environments, owners, and revocability.

## 23. Privileged access: from standing admin to JIT/PAM

**Standing privileges** are high rights held continuously even outside privileged tasks. For sensitive resources, reduce risk via:

- **Privileged Access Management (PAM):** controls and logs privileged use.
- **Just-in-Time (JIT):** grants rights only during valid tasks, auto-expiring.
- **Just-Enough-Administration (JEA):** permits only needed admin actions.
- **Step-up/phishing-resistant MFA:** proves adequate authentication before privileged acts.
- **Separation of Duties:** separates requester, approver, and executor as needed.
- **Session monitoring:** tracks risky actions within legal and policy bounds.

For instance, production support engineers only need to restart one service during outages. Instead of 24/7 **cloud administrator**, create a service-scoped role activated for 60 minutes upon approval. **60 minutes is illustrative only**, not a universal SLA.

Detection should compare **standing rights** against **dynamic on-demand capability**. If JIT workflows are unreliable, fix availability before stripping critical recovery privileges to avoid operational outages.

## 24. Risk scoring and remediation prioritization

Not all excess privileges carry equal danger. An **internal, transparent, calibrated scoring model** helps prioritize, though scores are never absolute proof.

Illustrative factors:

| Factor | Low | High |
| --- | --- | --- |
| **Resource sensitivity** | Internal public docs | PII, financial data, production |
| **Action breadth** | READ one resource | DELETE, MANAGE_ACCESS, wildcard |
| **Scope breadth** | One project | Org-wide / multi-tenant |
| **Exploitability** | Strong MFA, JIT, network limits | Long-lived credentials, unbound bearer tokens |
| **Subject state** | ACTIVE with valid approval | Leaver, ownerless workload |
| **Duration** | Short with expiration | Unbounded standing admin |
| **Evidence** | Verified effective access | Inferred from role name or incomplete logs |
| **SoD/escalation** | No dangerous combinations | Can self-grant or approve transactions |

Illustrative **scoring model**:

~~~text
riskCandidate = 0
riskCandidate += resourceSensitivityScore
riskCandidate += privilegeBreadthScore
riskCandidate += tenantExposureScore
riskCandidate += standingDurationScore
riskCandidate += toxicCombinationScore
riskCandidate += identityLifecycleRiskScore

evidenceConfidence = classifyEvidence(
    authoritativeExpectedAccess,
    targetEffectiveAccess,
    telemetryCoverage,
    mappingConfidence
)

prioritizeReview(riskCandidate, evidenceConfidence)
~~~

No fixed weights suit every enterprise. Keep **risk level** and **evidence confidence** as two separate fields: an unverified high-risk candidate warrants urgent investigation, not automatic accusation of misconduct.

## 25. Pseudocode for excess privilege detection

The pseudocode below outlines a detector that **never auto-deletes permissions**:

~~~text
detectExcessAccess(identity, target, observationWindow):
    link = resolveVerifiedIdentityToTargetAccount(identity, target)
    if link.isAmbiguous:
        return finding("UNVERIFIED_MAPPING", severity="REVIEW")

    source = loadAuthoritativeEmploymentAndAssignments(identity)
    expected = calculateExpectedAccess(
        source,
        approvedEntitlements(identity, target),
        effectiveTime=now()
    )

    assigned = readAssignedGrantsGroupsRolesAndACLs(target, link)
    effective = evaluateOrQueryEffectiveAccess(target, link, assigned)
    usage = loadUsageEventsWithCoverage(target, link, observationWindow)

    if expected.isUnknown or effective.isUnknown:
        return finding(
            "INSUFFICIENT_EVIDENCE",
            confidence="LOW",
            remediation="VERIFY_SOURCE_OR_TARGET"
        )

    candidates = effective.permissionsMinus(expected.permissions)
    candidates += findExpiredGrants(assigned)
    candidates += findToxicCombinations(effective, approvedSoDRules)
    candidates += findPrivilegedUnusedPermissions(
        effective, usage, target.observationCoverage
    )

    for candidate in deduplicate(candidates):
        attachEvidence(
            candidate,
            sourceVersion=source.version,
            targetState=effective,
            usageCoverage=usage.coverage,
            approvalRecords=expected.approvals,
            identityLink=link
        )
        assignRiskOwnerAndReviewStatus(candidate)

    return candidates
~~~

**Important:** **`permissionsMinus`** here denotes **comparing permission sets across action/resource/tenant/time**, not subtracting role names. In systems with ABAC, explicit denies, boundaries, wildcards, or role hierarchies, use a reliable policy evaluator/graph to compute equivalent scope. If exact evaluation fails, mark **`ESTIMATED`/`UNKNOWN`** rather than faking certainty.

Detectors must also handle **late events, pagination, API quotas, expired tokens, differing policy versions, and read permissions needed to inspect targets**. Automated detection produces candidates; revocation follows risk tier and authorized workflows.

## 26. Illustrative SQL to detect unapproved roles

Suppose two abstract tables:

- **`approved_entitlements`**: approved rights by subject, target, tenant, action/resource, and validity interval.
- **`assigned_entitlements`**: permissions currently configured in the application.

Illustrative query finding assigned records **lacking a matching active approval**:

~~~sql
SELECT
    a.subject_id,
    a.target_system,
    a.tenant_id,
    a.resource_pattern,
    a.action,
    a.grant_id
FROM assigned_entitlements AS a
WHERE NOT EXISTS (
    SELECT 1
    FROM approved_entitlements AS p
    WHERE p.subject_id = a.subject_id
      AND p.target_system = a.target_system
      AND p.tenant_id = a.tenant_id
      AND p.resource_pattern = a.resource_pattern
      AND p.action = a.action
      AND p.valid_from <= CURRENT_TIMESTAMP
      AND (p.valid_until IS NULL OR CURRENT_TIMESTAMP < p.valid_until)
      AND p.approval_status = 'APPROVED'
);
~~~

**This is not runnable SQL for a real schema.** It assumes two normalized tables of atomic permissions with matching namespaces and time semantics; **`NULL valid_until`** means unbounded only when verified. Never apply directly to wildcards, nested roles, deny policies, ABAC, or IAM inheritance without first computing effective access. Results are **unapproved candidates**, not proof the PEP ALLOWs access.

For multi-employment/multi-tenant environments, join on **employment relation** so rights from another valid relationship are preserved accurately.

## 27. Access review and recertification workflows

**Access certification/recertification** lets resource owners, managers, or role owners confirm permissions remain appropriate. Combined with technical data, it exposes excess privileges:

1. Scope reviews by **risk tier**: admins, sensitive data, dormant accounts, Leavers, service accounts.
2. Normalize identities, accounts, roles, actions/resources, and expiry so reviewers grasp **what the permission actually allows**.
3. Display **approval source, justification, usage level, resource owner, and grant paths**.
4. Require explicit choices: **keep**, **narrow**, **revoke**, **needs verification**, or **time-bound exception**.
5. Enforce **escalation** when owners fail to respond; never retain all permissions indefinitely by default.
6. Apply decisions at targets via authorized connectors/APIs.
7. Read back **actual permissions**, not just ticket completion status.
8. Retain approver, timestamp, policy, and outcome evidence for audits.

**A manager confirming "still needed" is insufficient** if the manager does not understand what permissions sit inside the role or lacks authority over the data. High-risk access can require **resource owner or control owner** sign-off.

Best practice gives reviewers **concrete context**, not thousands of cryptic permission codes without explanation.

## 28. Preventing false conclusions and reducing false positives

Common false-alarm scenarios:

| Initial finding | Possible legitimate cause | Verification method |
| --- | --- | --- |
| Role unused for 90 days | Year-end close or DR | Check business calendar and owner |
| Group differs from job baseline | Approved dual-hat assignment | Check current assignments/approvals |
| Admin rights on standby account | Governed break-glass | Check access controls, owner, vault, alerts, drills |
| Wildcard role | Tightly constrained by boundaries and explicit denies | Compute actual effective actions |
| Logs show zero DELETEs | Endpoint lacks sufficient audit logging | Check telemetry coverage and sampling |
| Account shows no activity | Credential used on unlogged path | Inspect additional log sources and targets |
| Group remains after Mover | Approved time-bound handover | Check `expiresAt` and resource owner |
| User lacks department | Contractor from non-HRIS sponsor registry | Check identity type and authority matrix |

**Low false positives are not the sole metric**: missing post-Leaver access is far riskier than investigating a few extra alerts. Calibrate precision, recall, review cost, and per-permission risk while tracking post-tuning outcomes.

When data is unclear, use **`NEEDS_EVIDENCE`**; never manufacture certainty by backfilling missing attributes with convenient defaults.

## 29. Safe revocation of excessive privileges

**Detection** does not always mean **instant blind deletion**. Good remediation flows follow:

~~~mermaid
flowchart TD
    D["Finding: suspected excess privilege"] --> E["Verify identity, expected, effective access, and owner"]
    E --> C{"Sufficient evidence and risk type?"}
    C -->|"Leaver / clear critical exposure"| Q["Block per authorized playbook"]
    C -->|"Needs business verification"| R["Resource owner / IGA review"]
    R --> A{"Decision?"}
    A -->|"Keep"| X["Scoped exception with owner, expiry, and review"]
    A -->|"Narrow/revoke"| P["Change plan, approval, impact check"]
    P --> I["Execute at authoritative source and target"]
    Q --> I
    I --> V["Read back role/ACL/token + test real access"]
    V --> T{"Target matches expected?"}
    T -->|"Yes"| Z["Audit and close finding"]
    T -->|"No/unknown"| O["Keep open, investigate, remediation SLA"]
    O --> I
    X --> F["Track expiry and recertification"]
~~~

Concrete steps:

1. Identify **grant paths**: IdP groups, SCIM Groups, direct ACLs, cloud policies, OAuth grants, or PATs.
2. Assess **blast radius of revocation**: affected people, services, jobs, maintenance schedules, business events.
3. Check ties to **production, break-glass, or recovery systems**.
4. Choose least disruptive fix: **narrow role, scope resources, add expiry, move to JIT** where suitable.
5. Execute at the **authoritative source** so connectors do not re-grant on the next sync.
6. Revoke/rotate **credentials, sessions, or tokens** when access truly must end immediately.
7. Read back **assigned and effective access**, testing both permitted and denied actions.
8. Monitor for business breakage and keep a **fresh-approval restoration plan**—never blindly re-assign old admin rights.

For active unauthorized-allow incidents, **emergency blocking** may precede standard reviews under organizational playbooks and authority.

## 30. Finding and exception states

To manage workflow cleanly, findings can track:

| State | Meaning |
| --- | --- |
| **`DETECTED`** | Signal needs investigation |
| **`NEEDS_EVIDENCE`** | Identity, effective access, approval, or log coverage unclear |
| **`CONFIRMED_EXCESS`** | Sufficient evidence exceeding expected/policy |
| **`APPROVED_EXCEPTION`** | Temporarily approved with deadline and owner |
| **`REMEDIATION_PENDING`** | Decision made to revoke/narrow, awaiting execution |
| **`REMEDIATED_UNVERIFIED`** | Change sent, real access not yet confirmed gone |
| **`VERIFIED_CLOSED`** | Target and PEP/API confirm desired state |
| **`BLOCKED`** | Cannot remediate due to dependency/permissions/connector; has owner |

An exception may be valid in an **emergency**, yet must still be governed: bind **resource, action, identity, justification, approver, expiration, and compensating controls**.

**Never let `APPROVED_EXCEPTION` become a carpet sweeping away all excess privileges.** Exceptions must be reviewed and expire; once overdue, detectors must alert again.

## 31. Handling late events and race conditions

HRIS, IGA, IdP, SCIM, SaaS, and cloud do not update atomically. This can happen:

~~~text
09:00  HRIS: Lan moves Atlas -> Nova (sourceVersion=18)
09:01  IGA: remove Atlas; add Nova
09:02  SCIM: remove Atlas group at SaaS
09:03  Old provisioning retry from sourceVersion=17
09:04  SaaS: Atlas group re-added unless stale event blocked
09:05  Detector: spots Atlas still ALLOWs
~~~

**Anti-resurrection safeguards** require:

- Every job carries **`sourceEventId`, `sourceVersion`, and `effectiveAt`**.
- Before retrying, check **current expected access**.
- Older events must never overwrite state decided by newer versions.
- Periodic reconciliation catches dropped updates.
- Record **unverified rights** on connector timeouts; never treat unconfirmed requests as success.
- Separate access across multiple contracts so valid rights are not mistakenly deleted.

This is vital for Leavers: a stale Joiner retry must never **reactivate an account** after employment has ended.

## 32. Auditing: findings must be explainable

A record should answer: **which permission**, **granted by whom**, **exceeding which need**, **where**, **when**, **with what evidence**, **what action was taken**, and **who is accountable**.

Illustrative JSON example, not a mandatory schema:

~~~json
{
  "findingId": "excess-access-2026-009",
  "identityRef": "iam-482",
  "employmentRef": "emp-org-a-01",
  "targetSystem": "reports-saas",
  "targetTenant": "org-a",
  "targetAccountRef": "saas-user-482",
  "permission": {
    "action": "DELETE_REPORT",
    "resourceScope": "project-atlas",
    "grantSource": "direct-role:ReportAdmin"
  },
  "expectedDecision": "DENY",
  "observedEffectiveDecision": "ALLOW",
  "lastObservedUse": null,
  "usageCoverage": "READ_AND_WRITE_EVENTS_ONLY",
  "sourceVersion": "iga-17",
  "targetReadbackAt": "2026-11-23T09:40:00+07:00",
  "riskCategory": "HIGH",
  "evidenceConfidence": "HIGH_FOR_PERMISSION_DRIFT",
  "findingStatus": "CONFIRMED_EXCESS",
  "ownerTeam": "identity-governance",
  "remediation": "REMOVE_DIRECT_ADMIN_ROLE",
  "revokeConfirmedAt": null
}
~~~

Here, **`lastObservedUse = null`** does not prove non-use, especially since **`usageCoverage`** excludes DELETE events. **`revokeConfirmedAt = null`** signals revocation is unverified, not a JSON bug.

Never log **passwords, bearer access tokens, refresh tokens, private keys, OTP seeds, or raw HR records**. Store identity/account references, policy/versions, grant sources, targets, check outcomes, and exception states under access-controlled logs.

## 33. KPIs for detecting and reducing excess privileges

| Metric | Purpose | Note |
| --- | --- | --- |
| **Overprivileged identities** | Count of identities with verified findings | Exclude unverified candidates |
| **High-risk standing privileges** | Standing elevated rights | Separate governed break-glass |
| **Expired grants still effective** | Time-bound rights still returning ALLOW | Measure at target, not just IGA |
| **Mover residual permissions** | Old privileges remaining post-transfer | Anchor to `effectiveAt` |
| **Leaver residual access** | Access still usable past cutoff | Prioritize by sensitivity |
| **Unused privileged grants** | Rightsizing candidates | Publish window and log coverage |
| **SoD toxic combinations** | Separation of duties violations | Account for scope and approved mitigations |
| **Ownerless workload identities** | Bots/secrets without owners | Do not auto-delete needed workloads |
| **Time to verified revocation** | Delay from revoke decision to target denial | Track against SLA/risk tier |
| **Confirmed finding precision** | Detection signal quality | Use sampling and feedback rules |
| **Unverified target percentage** | Unreconcilable targets/permissions | Never equate UNKNOWN with safe |
| **JIT adoption for privileged roles** | Shift from standing rights to on-demand | Track by duty/application |

**A rising finding count does not mean security worsened**: it often reflects better coverage and detection. Judge effectiveness by **verified severity, remediation time, control coverage, and residual access rates**.

No single KPI or SLA fits every organization; tailor by resource sensitivity, regulatory requirements, and operational needs.

## 34. Testing detectors and revocation workflows

Test suites need both **cases that must alert** and **cases that must not auto-conclude**:

| Case | Condition | Expected |
| --- | --- | --- |
| T01 | Analyst needs only READ yet holds direct DELETE role | Excess-privilege candidate finding |
| T02 | Mover lost Atlas access yet API still ALLOWs | Confirmed residual access |
| T03 | Leaver in `org-a` still has PAT calling `org-a` API | High-priority finding |
| T04 | Employee ACTIVE in `org-b`, Leaver in `org-a` | Flag excess strictly in `org-a` |
| T05 | Admin role unused 90 days; are logs complete? | Needs review; do not auto-revoke solely on absence |
| T06 | Break-glass with valid owner/expiry/test/approval | Track as governed exception |
| T07 | Wildcard constrained by explicit deny | Compute effective access; do not assume full admin |
| T08 | SoD creates and approves same transaction | Finding even though both rights are actively used |
| T09 | Group deleted at IdP yet direct ACL stays | Flag residual access at target |
| T10 | SCIM returns success yet API still ALLOWs old access | Keep finding open until readback |
| T11 | Connector times out reading rights | `UNKNOWN`; never assume access is gone |
| T12 | Stale Mover version arrives after Leaver | Retry blocked from re-granting |
| T13 | Dev workload calls production resource | Finding if effective access exceeds policy |
| T14 | Duplicate email with ambiguous identity link | Do not auto-map or wrongly revoke |
| T15 | Frequently used role broader than duties | Can still be excess privilege |
| T16 | Detector sees role removed yet old JWT still ALLOWs | Not yet `VERIFIED_CLOSED` |

### Testing across three layers

1. **Rule/unit tests:** expected permissions, timing, SoD, and finding scoring.
2. **Integration tests:** connectors fetching roles, groups, ACLs, token metadata, and mappings accurately.
3. **Target authorization tests:** verifying API Permit/Deny on test resources, ensuring no secondary API paths slip through.

Testing configuration records alone does not prove PEP denies access. Use **organization-authorized test accounts and resources** so production users remain unaffected.

## 35. Practice scenario: residual privilege after role transfer

**Context:** Hanh was an operations engineer on Project Atlas holding **`RepositoryAdmin`** and a PAT with scope **`repo:write`** for incident response. On Dec 01, Hanh moves to Data Analysis on Project Nova. IGA approves new access: **READ Nova**, with no Atlas permissions.

After the change:

- HRIS and project registry confirm Mover took effect.
- IdP removes group `AtlasAdmin`.
- SCIM syncs User and Group successfully.
- Source repository retains **direct role `RepositoryAdmin`** on Hanh's account.
- The PAT remains valid and can still call APIs to write Atlas data.

### Step 1: Confirm finding category

This is not merely an **unused** privilege. Evidence shows **expected = DENY** and **effective = ALLOW** for an action outside current duties. Atlas access is a **high-priority excess candidate**; once the direct role/PAT and lack of valid exception are confirmed, it is confirmed residual access.

### Step 2: Trace sources

| Data | Observation | Conclusion |
| --- | --- | --- |
| Employment/project assignment | Hanh moved to Nova | Atlas justification ended |
| IdP group | `AtlasAdmin` removed | One grant path revoked |
| SCIM group | Synced successfully | Does not invalidate direct ACL/PAT |
| SaaS direct role | `RepositoryAdmin` remains | Out-of-group direct access |
| PAT | `repo:write` scope still works | Independent path requiring revocation |
| API test | Atlas write still ALLOWs | Residual effective access proven |

### Step 3: Propose and execute

1. Confirm no approved **Atlas handover exception** exists.
2. Revoke direct role `RepositoryAdmin` in the source repository.
3. Revoke the personal PAT/credential holding Atlas rights per platform procedure.
4. Check for other active sessions/tokens or direct shares.
5. Test on test resources: **WRITE Atlas = DENY**, **READ Nova = ALLOW** once provisioned.
6. Record **target readback, token status, actual denial time, approval, and owner** before closing the finding.

### Self-check questions

**Question 1:** Why wasn't deleting the IdP group enough?

**Answer:** The SaaS retained a direct role and a personal PAT. All grant paths and API enforcement must be verified.

**Question 2:** If the PAT had been unused for 90 days, could we conclude with certainty it was excessive?

**Answer:** Not from logs alone. Here, **Mover status plus effective access exceeding expected** provides far stronger proof.

**Question 3:** Since Hanh has valid access in Nova, should we disable the whole identity?

**Answer:** No. Revoke Atlas privileges while keeping approved Nova privileges.

**Question 4:** Why verify tokens after removing a role?

**Answer:** Issued tokens or sessions may stay accepted depending on the application. Never treat a role removal as complete revocation if APIs still ALLOW.

**Question 5:** If tooling cannot read PAT status, is the finding closed?

**Answer:** No. Mark **`UNVERIFIED`**, assign an owner, and verify via an approved method.

## 36. Excess privilege detection implementation checklist

| Question | Required evidence |
| --- | --- |
| Is expected access defined by task and effective date? | HRIS, assignments, policies, and approvals |
| Are identities/accounts mapped to the right person and tenant? | Stable person/employment/identity/target IDs |
| Are both machine and human accounts inventoried? | Human, service, third-party, privileged identities |
| Are all permission paths collected? | Groups, roles, direct ACLs, ownership, policies, PATs, OAuth grants |
| Are assigned and effective access separated? | Target readback, policy evaluation, PEP/API tests |
| Are used/unused separated from needed/unneeded? | Log coverage, business cycles, owner reviews |
| Are wildcards, admins, and escalation paths analyzed? | Effective privilege paths and resource boundaries |
| Are toxic combinations/SoD detected? | SoD matrix, workflows, transaction scope |
| Are tenant/resource/action/time checked? | RBAC/ABAC/PBAC and backend policies |
| Is coverage complete across JML? | Joiner baseline, Mover revocations, Leaver residuals |
| Are non-IdP paths via SSO/SCIM checked? | Local roles, direct ACLs, PATs, local accounts/sessions |
| Are OAuth scopes/grants/tokens reviewed? | Audiences, refresh tokens, access tokens, revocation |
| Are service account credentials governed? | Owner, environment, purpose, TTL, secret lifecycle |
| Are false positives and blind spots tracked? | Coverage, confidence, `NEEDS_EVIDENCE` |
| Do exceptions have valid business need and expiration? | Resource owner, approver, justification, `expiresAt` |
| Is revocation planned and appropriately approved? | Change record, impact check, rollback/restore |
| Is readback run post-revocation? | Target assigned/effective state, ALLOW/DENY tests |
| Are stale retries/events stopped from re-granting? | Source version, `effectiveAt`, reconciliation |
| Are audits and KPIs maintained? | Findings, evidence, owner, policy version, verified revocation |

## 37. Summary

**Detecting excessive privileges** is a core capability for enforcing **Least Privilege** in IAM. It goes far beyond hunting for **`Admin`** roles or "unused" rights: it requires **comparing expected, assigned, effective, and observed access** across **subject, resource, action, tenant, and time**. Detection must combine **out-of-duty privileges, standing privileges, SoD violations, non-standard direct rights, ownerless rights, and post-change residual access**.

Across **Joiner–Mover–Leaver**, **HRIS and sponsor sources** supply employment relationships; **IAM/IGA** computes target access and approvals; **IdP/SSO/MFA** ensures authentication; **SCIM** supports User/Group provisioning; **RBAC/ABAC/PBAC** governs grant conditions; and **PEPs/resource servers** enforce actual effect. **Service accounts and workloads** need dedicated assessment of owners, permissions, secrets, and lifecycles. Only when findings carry **trusted evidence, risk-based remediation, target readback, and actual access tests** can organizations eliminate **residual access** without breaking legitimate business rights.
