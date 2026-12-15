# What Is Recertification? Access Review and Re-Confirmation in the IAM Identity Lifecycle

## 1. The Concept of Recertification

In **Identity and Access Management (IAM)**, **Access Recertification** is the process of **reviewing existing access rights** so that an authorized person or body confirms whether those rights **are still needed, belong to the right subject, have the right scope, comply with policy, and have the right validity period**. This process is often called **access certification**, **access review**, **user access review**, or **entitlement recertification**, depending on the scope and product.

For example, engineer Huy was previously granted **RepositoryAdmin** for Project Atlas to handle an incident. Three months later, Huy moved to a data analysis role in Nova. During a periodic review, the owner sees that the RepositoryAdmin role still exists in the source code system. Recertification requires verifying **whether Huy still has any job duty or approval requiring that access**; if not, a revocation decision must be made, enforced at the application, and verified so that the access is genuinely blocked.

Recertification is not merely a manager clicking **Keep** on an account list. A quality campaign requires all of the following:

1. **Scope:** which identities, accounts, roles, groups, ACLs, tokens/grants, and systems are being reviewed.
2. **Context:** job duty, organization, resource owner, sensitive data, validity period, and grant source.
3. **Decision maker:** a reviewer with authority and no conflict of interest.
4. **Clear decision:** keep, narrow, revoke, request justification, or time-bound exception.
5. **Enforcement:** review outcomes are translated into IAM/IdP/SCIM/application changes.
6. **Evidence:** reading back permissions at the target system and checking effective access when needed.
7. **Audit:** being able to explain who certified which entitlement, when, and based on what data.

The goal is to **reduce unjustified access** and detect **privilege creep**, especially across the **Joiner–Mover–Leaver (JML)** lifecycle. An account may still log in via SSO normally while retaining entitlements that are no longer appropriate; recertification helps uncover that drift.

## 2. Why Do Organizations Need Access Recertification?

Access rights rarely stay static. A person may change departments, switch projects, end a contract, or receive temporary access that nobody remembers to revoke. Applications also change roles, group mappings, sharing mechanisms, and administrative structures.

Common causes include:

| Event | Access Risk |
| --- | --- |
| **Joiner** receives baseline and additional entitlements | Default assigned role is too broad or lacks approval |
| **Mover** changes position or project | New access is added while old access is retained |
| **Leaver** ends working relationship | Local account, ACL, PAT, or session remains usable |
| **Temporary access** is not revoked on time | Exception turns into a standing privilege |
| **Role/group mapping** changes | A group starts carrying extra entitlements nobody reviews |
| **Resource owner** changes position | Access lacks an accountable owner for control |
| **Workload** is decommissioned or changes owning team | Privileged service account is no longer needed |
| **Partner account** has no expiration date | Residual access remains after the project or contract |
| **Direct entitlement** granted outside the IGA process | IdP group is removed, yet the application still allows access |

Recertification also helps data owners answer a critical question: **“Who can currently do what with my resources, and is that still valid?”**

However, **recertification does not replace real-time access control**. If the HRIS confirms someone left today, the organization must not wait until next quarter's review campaign to revoke access.

## 3. Distinguishing Recertification from Related IAM Processes

| Process | Question to Answer | When Applied |
| --- | --- | --- |
| **Identity proofing/enrollment** | Who is this subject, and have they been verified? | When establishing or verifying an identity |
| **Access request** | Which entitlement is the person requesting, and why? | When new or modified access is needed |
| **Approval workflow** | Is the new request approved by an authorized party? | Before granting access that requires approval |
| **Provisioning/deprovisioning** | Have accounts, groups, and roles been created/modified/revoked? | When enforcing the desired access state |
| **Access reconciliation** | Does current access at the target match the desired state? | After changes and on schedule |
| **Access recertification** | Is existing access still needed, properly scoped, properly owned, and policy-compliant? | Periodically or event-driven |
| **Authentication review** | Are the account and sign-in methods still secure? | Per authentication policy and authenticator lifecycle |
| **Policy/role review** | Are role/policy definitions themselves still accurate and least-privilege? | When products, roles, or processes change, or on schedule |

**Reconciliation is technical comparison**, which can detect that an application still retains an unrevoked role. **Recertification is a governance decision about the validity and business need** of access. The two steps must work together: recertification must use actual access data, and revocation decisions must be confirmed by reconciliation as having taken effect.

An entitlement marked **Keep** by a reviewer does not technically prove that the API restricts scope properly. Conversely, a role marked **Revoke** by a reviewer where the connector has not yet executed successfully may still exist at the target.

## 4. What Does Recertification Inspect?

The scope may cover one or more of the following groups:

| Review Object | Typical Question |
| --- | --- |
| **User account** | Does the account still have a valid owner and working relationship? |
| **Application role** | Is the Viewer/Editor/Admin role still needed for current duties? |
| **Group membership** | Is IdP/SCIM/application group membership justified? |
| **Direct entitlement/ACL** | Does an individually granted entitlement have approval, an owner, and an expiration? |
| **Privileged access** | Do admin, production roles, or further grant-delegation capabilities need to be retained? |
| **Service/workload identity** | Is the bot still running, with an appropriate owner, scope, and credential? |
| **Third-party/guest access** | Are the sponsor relationship and contract term still valid? |
| **OAuth authorization grant** | Do client/scope/consent exceed need or persist after a project? |
| **PAT/API key/credential** | Is there an independent access path that needs revocation or owner reassignment? |
| **Ownership/role delegation** | Are resource ownership, approval authority, or delegation still accurate? |
| **Role/policy composition** | Does a group or role produce overly broad access through inheritance? |

Not every campaign must review everything at once. An organization may run **campaigns by application, risk level, identity population, or entitlement type**; however, there must be a list of uncovered areas and a plan to address them.

**Reviewing only groups at the IdP misses direct entitlements and standalone tokens at applications.** That is a scope limitation that must be recorded, not a basis for concluding that all access has been certified.

## 5. Four Data Layers: Expected, Assigned, Effective, and Used Access

To avoid clicking keep/revoke based on incomplete information, it is necessary to distinguish:

| Layer | Meaning | Typical Source |
| --- | --- | --- |
| **Expected access** | Access that **should exist** based on current duties and active approvals | HRIS, IGA, resource owner, policy |
| **Assigned access** | Access that has been configured/assigned | IdP groups, SCIM, SaaS roles, ACLs, cloud IAM |
| **Effective access** | Actions and resources the system can actually **ALLOW** at evaluation time | PDP/PEP, policy engine, target application |
| **Used access** | Activity observed in logs during an observation window | Audit/event logs, API telemetry |

Example:

~~~text
Expected:
    Huy only has READ Nova

Assigned:
    NovaReader
    AtlasRepositoryAdmin directly at SaaS

Effective:
    READ Nova
    READ, WRITE, MANAGE_ACCESS Atlas

Observed use in 90 days:
    READ Nova: 156 times
    WRITE Atlas: 0 recorded times
~~~

The Atlas access is a **strong excess-privilege candidate** because it exceeds expected access, not merely because logs show no usage. If logs do not cover every API, a count of 0 is insufficient to prove the privilege was never used.

**Good recertification must clearly surface access that exceeds business need**, rather than just showing a role name the reviewer may not understand.

## 6. Who Executes and Who Is Accountable?

| Role | Responsibility |
| --- | --- |
| **IAM/IGA governance** | Designs campaign, scope, policy, reviewer routing, and evidence |
| **Manager** | Confirms duties, reporting relationship, and need of the reviewed person |
| **Resource/application owner** | Certifies access on the resources/applications they own |
| **Data owner** | Decides data access based on classification and data stewardship |
| **Security/privileged access owner** | Reviews admin rights, SoD, exceptions, and risk |
| **Sponsor** | Confirms valid relationship of a contractor, partner, or guest |
| **Service owner/team** | Confirms the purpose and access of a workload/service account |
| **Reviewer/delegate** | Makes decisions within actual delegated authority |
| **Provisioning operator/automation** | Enforces review outcomes at the target system |
| **Auditor/compliance** | Verifies evidence and control effectiveness, not by default an access granter |

**The manager is not always the authority for all data.** A manager may know whether an employee still works on a project, but the data owner holds authority to approve reading sensitive data. For high-risk access, **multiple review layers** may be required, depending on policy.

**Avoid self-certification** when the beneficiary is also the reviewer in violation of rules. Someone with admin privileges should not self-certify their own admin privileges without independent control.

## 7. User-Centric, Application-Centric, and Entitlement-Centric Reviews

There are several ways to structure campaigns:

| Organization Approach | Convenient Reviewer | Advantage | Limitation |
| --- | --- | --- | --- |
| **User/manager review** | Manager | Sees all access of an employee | May not understand technical permissions |
| **Application review** | Application owner | Understands roles and permissions in the product | May lack user job context |
| **Entitlement/privilege review** | Role/data/security owner | Focuses on sensitive privileges | May fragment information per user |
| **Resource-centric review** | Data/project owner | Knows who can view sensitive objects | Can be hard to aggregate access across systems |
| **Workload review** | Service/platform owner | Fits machine-to-machine model | Logs and identity ownership differ from human users |
| **Event-driven review** | Owner tied to the change | Detects issues quickly after Mover/project end | Depends on source event quality |

Combining approaches is usually best: **the manager confirms business need**, **the application/resource owner confirms permissions**, and **security/IGA evaluates SoD or privileged access**.

A campaign routed to the right reviewers reduces **rubber-stamping** — bulk-clicking Keep without understanding permissions or reviewing evidence.

## 8. When Is Recertification Needed?

Two main trigger groups:

### 8.1. Scheduled / Periodic

Organizations run campaigns according to **risk level, internal regulations, and control commitments**. For example, internally an organization might choose to review privileged access **quarterly**, standard access **semi-annually/annually**, and high-risk workloads more frequently. This is a **design example**, not a universal mandatory cadence for every system or a default legal requirement.

### 8.2. Event-Driven

Triggers may include:

- Employee **Mover** to a new department or project.
- Partner contract/sponsorship nearing expiration.
- **Temporary/JIT** access reaching a review milestone or extension request.
- Resource changing owner or classification level.
- Role/group permission contents being modified.
- Detection of ownerless accounts, dormant accounts, or anomalous privileges.
- Detection of a **SoD conflict**, security advisory, or risk tier change.
- Change of workload ownership or service decommissioning.

**Leavers require revocation on a mandatory timeline without waiting for a campaign.** Event-driven recertification can help double-check related access, but it must never replace urgent or approved scheduled deprovisioning workflows.

## 9. Risk-Based Cadence, Not Just Habit

When designing cadence, consider:

| Factor | Higher Risk When |
| --- | --- |
| **Privilege level** | Admin, policy modification, user creation, or privilege delegation |
| **Data** | Financial data, HR data, production secrets |
| **Scope** | Multi-tenant, organization-wide, or production |
| **Credential** | Long-lived PAT/API key without audience restriction |
| **Identity** | Partner, ownerless service account, or hard-to-verify relationship |
| **Duration** | Standing privilege, exception with no expiry |
| **History** | Open findings, SoD conflicts, or unresponsive reviewers |
| **Reconcilability** | Target lacks an API to read access or logs are incomplete |

A **ReadOnly** role can still be high risk if it can read credentials or highly sensitive data. **Do not rely solely on role name** to decide the review cycle.

A campaign can prioritize **privileged access, cross-tenant access, post-Mover access, ownerless service accounts, and overdue grants** before reviewing large volumes of low-risk entitlements.

## 10. Campaign Preparation: Defining Scope and Snapshot

Before sending items to reviewers, IAM/IGA must:

1. Finalize the list of in-scope **systems and tenants**.
2. Extract **accounts, roles, groups, ACLs, ownership, and OAuth grants** according to target capabilities.
3. Correlate **target account → IAM identity → verified person/employment/workload**.
4. Enrich with **expected access** from authoritative sources and active approvals.
5. Compute or retrieve **effective access** when feasible, explicitly noting limits where it cannot be computed.
6. Attach **source version, extraction timestamp, policy version, and usage data**.
7. Assign reviewers by resource owner and conflict constraints.
8. Finalize **campaign start/end, reminders, escalation, review SLA, and cutoff**.
9. Ensure sensitive data is not over-exposed to reviewers.
10. Lock or version the snapshot, while designing an update mechanism when HR/IGA changes occur mid-campaign.

**A snapshot is not eternal truth.** Target access can change after extraction. Before revoking, revalidate the target and ensure conclusions from a stale snapshot do not cause changes to the wrong person.

## 11. Minimum Data for a Review Item

A recertification item should carry sufficient context:

| Field | Example | Why Needed? |
| --- | --- | --- |
| **identityId** | iam-482 | Links the governed identity |
| **employmentRelationId** | emp-org-a-01 | Binds to the right working relationship |
| **targetSystem/tenant** | reports-saas/org-a | Prevents scope confusion |
| **targetAccountId** | user-8f9e2c | Key at the target system |
| **entitlementId** | reports.admin.v2 | Stable technical identifier |
| **resourceScope** | project-atlas | Resource boundary |
| **grantPath** | direct-role, group nesting, ACL | Shows where the access comes from |
| **businessDescription** | Atlas report administration | Helps reviewer understand impact |
| **riskTier** | HIGH | Prioritizes review |
| **sourceApproval** | ar-2026-1042 | Initial grant evidence |
| **lastUsedAt/coverage** | Not seen / 60-day log coverage | Usage signal with explicit limitations |
| **expectedAccessStatus** | DENY after Mover | Basis for suspecting excess access |
| **reviewerId/authority** | atlas-resource-owner | Person with sufficient authority |
| **snapshotVersion** | campaign-2026-q4-v1 | Prevents decisions on inconsistent data |
| **decision/status** | PENDING, REVOKE... | Tracks processing |

If a reviewer only sees **roleId = x3-a17** without a description of actual permissions, they may click Keep to avoid breaking the application. **Permission interpretation, resource scope, grant source, and job context** are required.

## 12. Identity Correlation: Do Not Certify Access for the Wrong Person

In IAM, there are typically distinct entities:

- **Person:** a verified human being.
- **Employment/worker relation:** a specific employment or sponsorship relationship.
- **IAM identity:** the digital identity governed by the organization.
- **IdP subject:** the SSO identifier from a specific issuer.
- **Application account:** the user record/role at a SaaS or internal system.
- **Workload identity:** a machine identity with its own service owner and purpose.

Do not use **email, display name, or username** as sole proof to match accounts: emails can change or be reused, and usernames can collide across tenants. With **OIDC**, evaluate **issuer + subject**. With **SCIM**, **the Service Provider-assigned `id`** differs from **the client-managed `externalId`**; mappings must have an explicit namespace and target.

If there are multiple candidate accounts, do not send an ambiguous list and force a manager to guess. Route the item to **UNVERIFIED_ACCOUNT_LINK** and resolve identity correlation before certifying or revoking.

One person may hold **multiple valid employments**. When org-a terminates a contract while org-b still has a valid relationship, do not automatically revoke all org-b entitlements merely because the person appeared on org-a's Leaver list.

## 13. Evaluating Effective Entitlements, Not Just Role Names

A single role can carry many permissions and change across versions:

~~~text
Role: ProjectEditor
  -> App role: DataEditor
     -> READ_REPORT
     -> UPDATE_REPORT
     -> EXPORT_REPORT
  -> Nested group: organization-collaborators
     -> READ_OTHER_PROJECTS
~~~

If the review only displays **ProjectEditor**, the reviewer may not know the role also grants **EXPORT** or reads other projects. Compute **effective permission expansion** where roles, nested groups, direct ACLs, and ownership combine.

Grant sources typically requiring examination:

| Grant Path | Drift to Look For |
| --- | --- |
| IdP group | User remains in an old job group |
| SCIM Group.members | SaaS has not removed membership |
| Application local role | Manual grant outside IGA |
| Direct ACL/share | Access of someone who moved projects still remains |
| Nested/derived role | Low-level role pulls in overly broad permissions |
| Cloud IAM role/resource policy | Wildcard permissions or cross-account trust |
| OAuth client grant/PAT | API still accepts tokens outside SSO |
| Ownership/delegation | Former member can still administer the resource |

**A certified group does not prove every derived entitlement is valid.** If an application changes role mappings, an additional **role/entitlement certification** campaign may be required.

## 14. End-to-End Recertification Workflow

~~~mermaid
flowchart TD
    A["Define campaign and risk scope"] --> B["Collect target access and HR/IGA context"]
    B --> C["Identity correlation, normalization, snapshot"]
    C --> D["Assign authorized reviewers"]
    D --> E["Reviewer inspects entitlement and evidence"]
    E --> F{"Decision?"}
    F -->|"KEEP"| G["Record retention rationale and next review cycle"]
    F -->|"REVOKE"| H["Create revocation remediation"]
    F -->|"MODIFY"| I["Narrow scope / role / validity period"]
    F -->|"EXCEPTION"| J["Time-bound exception approval and owner"]
    F -->|"NEEDS_INFO"| K["Supplement data sources, keep open"]
    H --> L["Enforce at IdP/SCIM/SaaS/API"]
    I --> L
    J --> M["Record exception, expiry schedule, compensating controls"]
    G --> N["Validate decision compliance with policy"]
    M --> N
    K --> E
    L --> O["Readback and test effective access"]
    O --> P{"Desired state achieved?"}
    P -->|"Yes"| N
    P -->|"No / UNKNOWN"| Q["Exception with owner, deadline, risk"]
    Q --> O
    N --> R["Audit, KPIs, close item/campaign appropriately"]
~~~

The diagram shows that recertification **does not end at the Revoke button**. A revocation decision still requires execution and verification; a Keep decision still requires justification, a valid reviewer, and no hard-deny violation.

## 15. Decisions Reviewers Should Be Allowed to Make

| Decision | When Chosen? | Expected Outcome |
| --- | --- | --- |
| **KEEP/ATTEST** | Access is still needed and fits scope and duration | Record rationale, retain per policy |
| **REVOKE** | Access is no longer needed and has no valid approval | Route to deprovisioning and readback |
| **MODIFY/REDUCE** | Access is needed but overly broad in action/resource/duration | Narrow role, ACL, or validity period |
| **REASSIGN_OWNER** | Workload/resource is still needed but owner is no longer accurate | Transfer owner per approval |
| **APPROVED_EXCEPTION** | Justified retention outside baseline, approved by authorized party | Attach scope, expiry, and compensating controls |
| **NEEDS_MORE_INFO** | Missing data, ambiguous role, uncertain mapping | Supplement evidence, do not treat as Keep |
| **ESCALATE** | Reviewer lacks authority or hits SoD | Route to the right owner |

Some products only support **Approve/Reject**. In that case, the organization still needs workflow design to turn **Reject** into a **removal task**, **Approve** into an **attestation record**, and manage **modify/exception** externally or via linked workflows. Never let the Approve button become an indefinite extension when policy requires time bounds.

## 16. Recertification Is Not Majority Voting

Access is certified based on **authority and policy**, not merely because multiple people clicked Keep.

Example:

- The manager confirms Lan needs to work on Project Atlas.
- The data owner decides whether Lan may **EXPORT confidential reports**.
- The security owner checks whether the Admin role violates **SoD**.

If policy requires both data owner and security owner, one manager clicking Keep is insufficient to retain Exporter access. If a reviewer lacks authority in the target tenant, the decision must be **REASSIGN/ESCALATE**, not legitimized by approval count.

**Separation of Duties (SoD)** may also require the certifier to be different from the beneficiary, the granter, or the requester. SoD exceptions require independent controls and bounds.

## 17. Unobserved Usage Does Not Automatically Prove Excess Access

**Last used** is helpful data but often incomplete.

| Observation | Possible Explanation | What to Do? |
| --- | --- | --- |
| Admin role unused for 90 days | No longer needed or only used during incidents | Ask owner, evaluate JIT/PAM |
| No API action logs | API does not log that event type | Check log coverage |
| Export permission used only at quarter-end | 30-day window missed the cycle | Check duty schedule |
| DR workload never executed | Standby path retained per policy | Confirm owner, drills, expiry, and scope |
| Frequently used entitlement | May be legitimate or still overly broad | Compare against duties and approvals, not frequency alone |

**Usage-based analytics provide review signals**, not a substitute for owner approval. Record **observation window, log source, endpoint coverage ratio, and retention status**; if data is missing, display **UNKNOWN**, not “Never used” as a verified fact.

## 18. Watch Privileged Access and SoD Violations

Priority targets include:

- **Global/cloud/organization admin** or IAM policy modification rights.
- **Secret-reader**, credential creation, or cryptographic key management rights.
- **Production deployer**, database superuser, cluster-admin.
- Rights to **create and approve the same transaction**.
- Rights to **create accounts and grant privileges** to those accounts.
- **Break-glass** and temporary privileges without expiry.
- **Cross-tenant** or wildcard-broad permissions.

The review should distinguish:

| Control | Question |
| --- | --- |
| **Least privilege** | Can the role be reduced to a narrower set of actions/resources? |
| **Static SoD** | Does the person currently hold two roles that cannot be combined? |
| **Dynamic SoD** | Does the workflow prevent self-approving one's own transaction? |
| **PAM/JIT** | Must standing Admin access be kept, or can it be granted on demand? |
| **Step-up/MFA** | Do sensitive actions require sufficiently strong authentication? |
| **Audit** | Is every privileged use logged and reviewed? |

**Do not automatically delete a break-glass account needed for recovery**, nor treat the break-glass label as a license to keep all privileges forever. Require an owner, custody method, periodic checks, usage limits, and alerting.

## 19. Recertification in the Joiner Lifecycle

A **Joiner** requires identity verification from the HRIS/sponsoring source, account creation, and baseline provisioning by job/organization. Recertification can be used for post-onboarding quality checks or when entering a campaign for the first time.

Example:

1. HRIS confirms the new hire belongs to Finance, Project Atlas, and start date.
2. IAM assigns the `ReportViewer` role per the approved baseline.
3. Manager requests adding `ReportEditor`; the resource owner approves.
4. SCIM/API provisioning creates the account, group, and role in SaaS.
5. A review campaign detects the user also holds **OrganizationAdmin** due to default configuration.
6. The reviewer determines admin is outside duties, selects **REVOKE**, and IAM verifies removal at the target.

**Recertification does not replace Joiner validation at grant time.** Misconfigured admin access must not linger for months waiting for the first review cycle.

To prevent errors up front, baseline access must be governed through **role catalog, approvals, least privilege, and readback**, with recertification acting as an **additional verification layer**.

## 20. Recertification in the Mover Lifecycle

**Mover** is a common source of accumulated access: new permissions are added without revoking old ones.

Example — Lan moves from Atlas to Nova:

| Entitlement | Before Mover | Desired After Mover | Review Finding |
| --- | --- | --- | --- |
| Atlas RepositoryAdmin | Yes | No | Still has direct role |
| Atlas ReportReader | Yes | No | Still in nested group |
| Nova ReportReader | Not yet | Yes if approved | Provisioned successfully |
| Nova Admin | No | No | Must not be auto-added |

Event-driven recertification should:

1. Retrieve accurate **assignment source, effectiveAt, and sourceVersion**.
2. Recompute **full expected access**, not only additions.
3. Display old entitlements to a reviewer knowledgeable about the project/application.
4. Distinguish **time-bound handover access** from access that has lost its basis.
5. Issue **REVOKE/REDUCE** for residual rights; inspect related tokens/ACLs.
6. Test **Atlas = DENY** and **Nova = ALLOW** for appropriate operations.

A handover exception requires **approval, scope, owner, and expiresAt**. A reviewer must not simply pick Keep and leave an old admin role active indefinitely.

## 21. Recertification in the Leaver Lifecycle

**Leaver** requires cutting off access at the working-relationship cutoff, without waiting for campaign results. Recertification supports **post-deprovisioning completeness verification** or detecting residual access in non-automated systems.

Checkpoints:

- IdP/SSO account can no longer authenticate per policy.
- SCIM User/Group and roles at target applications are updated properly.
- **Local accounts**, direct ACLs, ownership, and delegated access are handled.
- Sessions, refresh tokens, JWT access tokens, and PATs/API keys are revoked or blocked per each product's mechanism.
- Old Joiner/Mover retry jobs do not **re-provision** access after Leaver.
- Audit data proves **the exact time effective access was blocked**.

**Disabling an account at the IdP is not enough to prove every token and application is locked.** With self-contained JWTs, APIs may keep accepting unexpired tokens without a denylist, introspection, security epoch, or appropriate recheck.

If a person has a valid employment at org-b while ending their relationship at org-a, **revoke only org-a access**. Do not apply one relationship's Leaver status to wrongly delete independent access at another organization.

## 22. Contractors, Partners, and Guest Access

External accounts may not exist in the employee HRIS. Authoritative sources may be **vendor management**, contract management systems, or a **sponsor registry**.

Review must confirm:

| Attribute | Question |
| --- | --- |
| **Sponsor** | Is the accountable person still active and authorized to sponsor? |
| **Contract/end date** | Is the partnership still active and tied to the right project? |
| **Target tenant** | Which organization or workspace may the partner enter? |
| **Entitlement** | Read-only or export/modify/share capabilities? |
| **Authentication** | Do SSO/federation/MFA satisfy policy? |
| **Owner/expiry** | Who certifies, and when must access be revoked? |
| **External sharing** | Are there direct ACLs/file links outside main groups? |

A guest who has not logged in for three months does not necessarily lack duties, but an **expired sponsor or ended contract** is a strong signal to revoke per process. Never renew merely because the original requester still has a valid email.

## 23. Service Accounts and Workload Identities

**Workload identities** include service accounts, CI/CD jobs, bots, managed identities, or OAuth client credentials. They have a different lifecycle and authority source than employees.

A campaign must collect:

| Attribute | Meaning |
| --- | --- |
| **serviceId/workloadId** | Stable machine identity |
| **ownerTeam / technicalOwner** | Accountable unit |
| **businessPurpose** | Function of the service |
| **environment** | dev, staging, production |
| **targetResources/permissions** | Allowed resources and actions |
| **OAuth scopes/audience** | Token capabilities for target APIs |
| **credentialType/expiry** | Secret, certificate, federation, token |
| **lastActivity/coverage** | Usage signal during operational windows |
| **lifecycleStatus** | ACTIVE, SUSPENDED, DECOMMISSIONED |
| **privilegeApproval** | Basis for special privileges |

If the owner of a production bot becomes a Leaver, **do not automatically delete a validly operating bot**. Transfer ownership, assess scopes and secrets the former owner may have known, and revoke personal PATs. An ownerless workload is a finding to remediate, not an automatic Keep.

**Do not apply human MFA push prompts to every machine-to-machine call.** Protect workloads with appropriate mechanisms such as workload federation, managed identities, securely managed certificates/secrets, short-lived tokens, least privilege, and owner review.

## 24. How OAuth/OIDC, IdP, SSO, and SCIM Relate

In recertification, each component plays a distinct role:

| Component | Role | Limitation to Remember |
| --- | --- | --- |
| **HRIS/sponsor** | Authority for relationships, start/end dates, organization | Does not reflect every target role |
| **IAM/IGA** | Role catalog, campaigns, approvals, and expected access | Approval does not prove target enforcement |
| **IdP/SSO** | Sign-in identity, groups, sessions, and authenticators | Successful login does not prove entitlement |
| **OIDC** | Authentication outcome and contract claims | ID token must not replace access token at APIs |
| **OAuth 2.0** | Tokens, scopes, grants, and audiences for APIs | Read scope does not automatically grant read across all tenants |
| **SCIM** | Provisions/deprovisions Users/Groups at SP | Does not guarantee all local ACLs/tokens lose validity |
| **RBAC/ABAC/PBAC** | Role policies and authorization conditions | Assigned permissions differ from runtime ALLOWs |
| **PDP/PEP/resource server** | Authorization decision and enforcement | Requires sufficiently fresh policies/attributes |

For example, IGA decides to **Revoke** the Editor role. The connector removes the Group via SCIM, yet the application still holds a **direct Editor role** or an old JWT carries the role claim. The campaign must not be marked technically complete if the system still returns **ALLOW EDIT** against policy.

## 25. The Keep Decision: Retaining Access Also Requires Evidence

A reviewer choosing **KEEP** should have clear justification:

1. Subject and account are verified.
2. Employment or sponsor relationship remains valid.
3. Role, actions, and resources match current duties.
4. Organization/tenant scope does not exceed approval.
5. No unresolved SoD conflict or hard deny exists.
6. If privileged, PAM/JIT/MFA/expiry rules are still met.
7. Next review milestone or entitlement expiry is defined per policy.

**Keep does not necessarily extend `expiresAt`.** If an entitlement expires on Dec 31, a reviewer selecting Keep on Dec 1 does not automatically extend it to next year. Extending expiration is a **separate decision** requiring appropriate policy and approval.

If access was just placed under an **emergency deny** by security or the employment is TERMINATED, an older Keep decision must not override the newer state.

## 26. Revoke or Modify Decisions: Enforce at the True Grant Source

When a reviewer chooses revoke or reduce, the system must identify the **actual grant path**:

- Remove **IdP group** if the group is the grant source.
- Remove **SCIM Group.members** or SaaS role per contract.
- Delete **direct ACL/share** when access lives on the resource.
- Narrow broad **cloud IAM policies**, resource policies, or role bindings.
- Revoke/cancel **OAuth grants, PATs, API keys**, or related sessions when needed to block effectivity.
- Reassign owner/delegate of a workload or resource before deleting related accounts.

If only one group is removed while access is still granted through another role, **effective access may remain unchanged**. Outcomes must be verified via readback and policy/API tests.

### Business Impact Considerations

Revoking an entitlement may disrupt batch jobs, period-end close, or incident response. For high-operational-risk access, assess impact and prepare lower-privilege alternatives, such as **JIT/PAM**.

However, **disruption risk is not a reason to keep out-of-policy privileges indefinitely**. For high-risk out-of-policy access, emergency blocking under an authorized playbook may be required.

## 27. What If Reviews Are Not Answered on Time?

**Reviewer timeout** is an operational issue, not implicit approval. Workflows can:

1. Send reminders before the deadline.
2. Escalate to an authorized owner or valid delegate.
3. Verify the reviewer is still ACTIVE, still has tenant authority, and has no SoD violation.
4. Set an overall deadline and maximum escalation count.
5. Per risk policy, move the item to **OVERDUE/NEEDS_REVIEW** or apply **pre-approved safeguard actions** for certain privileges.
6. Record the decision source and accountable party in full.

**Never treat silence as Keep.** On the other hand, do not blindly delete critical accounts merely because an approver is on leave: operationally impactful cases require clear fallback policies aligned with risk.

For unjustified privileged access, policy may require **temporary suspension/restriction** after the deadline; such behavior must be pre-approved, audited, and have a valid recovery path.

## 28. Late Decisions and Race Conditions

Example:

~~~text
09:00  Reviewer selects REVOKE AtlasAdmin on snapshot v12
09:01  Project system confirms Lan moved to Nova
09:02  IAM automatically revokes AtlasAdmin role
09:03  Manual process re-grants AtlasAdmin due to an old exception
09:04  Recertification worker begins processing decision from v12
~~~

If commands simply remove by role name without controls, the system may write stale state or wrongly remove access granted by a new source. Principles:

- Review items must bind **snapshotVersion, entitlement/grantId, targetTenant, roleVersion, and decisionVersion**.
- Before remediation, check **current state** and **source of grant**.
- **Idempotency**: retries must not lose information or act out of scope.
- Newer **Mover/Leaver events** must not be overwritten by stale Keep decisions.
- If a role's meaning/permissions changed, trigger **re-review** rather than auto-retaining by old name.
- When outcomes are uncertain due to timeout, **readback** target state before retrying.

There is no shared atomic transaction across HRIS, IGA, IdP, SCIM, and every SaaS. Control **eventual consistency and reconciliation** rather than assuming all changes happen simultaneously.

## 29. State Machine of a Review Item

An item should keep decision status and execution status **separate**.

~~~mermaid
stateDiagram-v2
    [*] --> PREPARED
    PREPARED --> PENDING_REVIEW: Campaign launched
    PENDING_REVIEW --> NEEDS_INFO: Insufficient basis
    NEEDS_INFO --> PENDING_REVIEW: Data supplemented
    PENDING_REVIEW --> OVERDUE: Past due
    OVERDUE --> PENDING_REVIEW: Escalate / assign valid reviewer
    PENDING_REVIEW --> ATTESTED_KEEP: Valid KEEP decision
    PENDING_REVIEW --> DECIDED_REVOKE: REVOKE decision
    PENDING_REVIEW --> DECIDED_MODIFY: MODIFY decision
    PENDING_REVIEW --> APPROVED_EXCEPTION: Time-bound exception
    DECIDED_REVOKE --> REMEDIATION_PENDING
    DECIDED_MODIFY --> REMEDIATION_PENDING
    REMEDIATION_PENDING --> REMEDIATION_UNVERIFIED: Change dispatched
    REMEDIATION_UNVERIFIED --> VERIFIED_CLOSED: Readback passed
    REMEDIATION_UNVERIFIED --> BLOCKED: Unable to verify
    BLOCKED --> REMEDIATION_UNVERIFIED: Continue remediation
    ATTESTED_KEEP --> VERIFIED_CLOSED: Evidence/rules satisfied
    APPROVED_EXCEPTION --> VERIFIED_CLOSED: Record exception and expiry schedule
    VERIFIED_CLOSED --> [*]
~~~

Illustrative diagram. In real implementations, **KEEP/EXCEPTION** may not require a provisioning task; **REVOKE/MODIFY** almost always requires tracking execution results. A campaign may also be marked **PARTIAL** if some targets lack evidence, rather than claiming all items are verified.

## 30. Pseudocode for Processing a Recertification Decision

The pseudocode below illustrates **business logic**, not the SDK of any specific IGA:

~~~text
submitRecertificationDecision(itemId, reviewer, decision, expectedVersion):
    item = loadItemWithConcurrencyControl(itemId, expectedVersion)
    campaign = loadCurrentCampaign(item.campaignId)

    if item.state not in [PENDING_REVIEW, ESCALATED_REVIEW]:
        return CONFLICT_STALE_ITEM

    if not reviewer.isAuthenticatedWithRequiredAssurance():
        return REQUIRE_AUTHENTICATION_OR_STEP_UP

    if not reviewer.hasAuthorityFor(item.role, item.resourceScope,
                                     item.targetTenant):
        return FORBIDDEN

    if violatesSoD(reviewer, item.beneficiary, item.grant):
        return FORBIDDEN_SOD

    if item.identityLink.isAmbiguous or item.targetGrant.isUnverified:
        return NEEDS_EVIDENCE

    currentState = loadCurrentIdentityAndGrantVersion(item)
    if currentState.isMateriallyDifferentFrom(item.snapshot):
        return REVALIDATION_REQUIRED

    if decision == KEEP:
        requireJustificationWhenPolicyRequires(item, reviewer)
        requireNoCurrentHardDeny(item.beneficiary, item.grant)
        recordAttestation(item, reviewer)
        return ATTESTED_KEEP

    if decision == REVOKE or decision == MODIFY:
        recordDecisionWithSourceAndScope(item, reviewer, decision)
        enqueueIdempotentRemediation(item, decision)
        return REMEDIATION_PENDING

    if decision == APPROVED_EXCEPTION:
        requireIndependentExceptionApprovalAndExpiry(item)
        recordLimitedException(item)
        return APPROVED_EXCEPTION

    return NEEDS_MORE_INFORMATION
~~~

Before running a target revocation job, the worker must **revalidate current employment, grant source, tenant, and current version**. After the change, it must **readback**. Never declare **COMPLETED** merely because a queue accepted a remediation event.

## 31. Pseudocode for Post-Revocation Reconciliation

~~~text
verifyRevocation(remediationId):
    job = getRemediation(remediationId)
    expected = calculateCurrentExpectedAccess(job.identity, job.target)
    observed = readTargetAccountsGrantsACLsAndTokens(job.target)

    if observed.isUnavailable:
        return UNVERIFIED_WITH_OWNER_AND_DEADLINE

    if expected.identityLinkIsAmbiguous:
        return MANUAL_IDENTITY_INVESTIGATION

    if observed.stillHasEffectiveAccess(
        job.subject, job.action, job.resource, job.tenant
    ):
        return REMEDIATION_NOT_COMPLETE

    if expected.otherNecessaryAccessLost:
        return BUSINESS_IMPACT_REVIEW

    recordVerifiedAtAndEvidence(job, observed)
    return VERIFIED_CLOSED
~~~

An API access check returning **DENY at one point in time** does not prove every access path is blocked. For high-risk privileges, multiple endpoints, sessions/tokens, direct ACLs, and local account paths may need checking.

If a system provides no way to read token/PAT state, record **UNKNOWN** with an approved verification plan rather than assuming access was revoked.

## 32. Example Record of a Review Item

The following JSON example is **illustrative internal design data**, not a SCIM schema or OIDC standard:

~~~json
{
  "campaignId": "recert-2026-q4-highrisk",
  "reviewItemId": "recert-item-0082",
  "beneficiaryIdentityId": "iam-482",
  "employmentRelationId": "emp-org-a-01",
  "targetSystem": "code-hosting-saas",
  "targetTenant": "org-a",
  "targetAccountId": "saas-user-482",
  "entitlementId": "repository.admin",
  "resourceScope": "project-atlas",
  "grantSource": "direct-application-role",
  "entitlementSnapshotVersion": "target-v21",
  "sourceApprovalId": "access-req-119",
  "currentExpectedDecision": "DENY",
  "riskTier": "HIGH",
  "usageWindowDays": 90,
  "usageCoverage": "PARTIAL",
  "reviewerId": "atlas-repository-owner",
  "decision": "REVOKE",
  "decisionAt": "2026-11-23T09:50:00+07:00",
  "decisionReason": "EMPLOYEE_MOVED_TO_NOVA",
  "remediationStatus": "PENDING",
  "verifiedEffectiveAccess": "UNKNOWN",
  "verifiedAt": null
}
~~~

**UNKNOWN** has a distinct meaning from **DENY**: insufficient technical evidence so far. Setting `verifiedAt = null` before readback is not confirmation of completion.

## 33. What Must Recertification Audits Prove?

Audit questions:

1. **Which campaign**, what was its scope, and which systems were included and excluded?
2. **Which keys identified identities, accounts, roles, grants, tenants, and resources**?
3. **When was the snapshot taken**, from which sources, and was it complete?
4. **Who was the reviewer**, and did they hold sufficient authority at decision time?
5. **What decision**: Keep, Revoke, Modify, Exception, Needs Info?
6. **Why** did the reviewer make that decision; what job/approval evidence exists?
7. Were there **SoD conflicts, self-reviews, role conflicts, or hard denies** to address?
8. When access had to change, **who/which connector** executed it, on which system, and when?
9. **Did access actually change**, via what readback, and are other tokens/ACLs still present?
10. **How were exceptions, overdue items, incidents, and scope limitations** reported and tracked?

Do not log **passwords, bearer tokens, refresh tokens, private keys, OTP seeds, or raw HR records** in audits. Details on sensitive roles, groups, projects, and organizations also require **minimization, access controls, and retention policies**.

A record proving a manager clicked Revoke is **not equivalent** to a record proving the target enforced Deny. Both evidence types must be linked while keeping distinct meanings.

## 34. KPIs and Effectiveness of the Recertification Program

| KPI | Purpose | Interpretation Note |
| --- | --- | --- |
| **Campaign coverage** | Share of in-scope systems/access reviewed | Must explicitly list excluded systems |
| **On-time review rate** | Reviewers deciding before `dueAt` | Do not reward bulk Keep clicking |
| **Revocation decision rate** | Share of items marked Revoke | More revokes do not automatically mean a better program |
| **Modification/reduction rate** | Access narrowed | Must check effective scope |
| **Unverified entitlement ratio** | Entitlements that cannot be computed/read back | Do not treat UNKNOWN as safe |
| **Time to verified removal** | From Revoke decision to target Deny | By system and risk tier |
| **Overdue review items** | Review tasks not completed on time | Requires owner and escalation |
| **Reviewer override/exception rate** | Out-of-baseline access retained | Check scope, expiry, and approval |
| **SoD conflicts found/resolved** | Finding and addressing conflicting privileges | Distinguish valid exceptions |
| **Mover residual privileges** | Old access remaining after role change | Tie to `effectiveAt` |
| **Leaver residual access** | Access still usable after cutoff | Do not wait for campaign; high priority |
| **Ownerless workload identities** | Bots/services lacking clear owners | Track owner transfer and access |
| **Regrant after revoke** | Access re-granted without basis | Check policy/event retries/role mapping |

### Example Formulas

~~~text
On-time review rate
  = Items decided by a valid reviewer before dueAt
    / In-period items due for review

Verified revocation completion rate
  = REVOKE decisions with satisfactory readback/effective DENY
    / Total REVOKE decisions requiring execution in measured scope
~~~

Publish rules for **cancelled items, duplicate grants, unavailable targets, exceptions, and snapshot timing**. A campaign showing 100% completed in the UI is insufficient if many revocation commands remain **REMEDIATION_UNVERIFIED**.

## 35. Common Mistakes Making Recertification Ineffective

| Anti-pattern | Consequence | Improvement |
| --- | --- | --- |
| Review UI only has a Keep All button | Rubber-stamping without reviewing each item | Risk-based presentation, permission descriptions, and justification |
| Exporting user list only from IdP | Misses local ACLs, PATs, workloads | Multi-source inventory and documented limits |
| Sending unexplained technical roles | Reviewers cannot tell which rights are dangerous | Catalog describing actions/resources/effective rights |
| Manager self-reviews own admin access | Conflict of interest | SoD and independent reviewer |
| Closing item when reviewer clicks Revoke | Target access may still ALLOW | Remediation + readback |
| Missing owner or Leaver approver | Task stalls indefinitely | Escalation/delegation with authority |
| No response interpreted as Keep | Old access persists uncertified | Overdue policy, no auto-attest |
| Bulk-deleting low-usage access | Breaks batch/DR/period-end jobs | Check business cycle, impact, and JIT |
| Matching only by email | Links wrong person/account | Stable IDs and identity correlation |
| Unversioned snapshots | Stale decisions overwrite newer events | Source version, compare-and-set, revalidation |
| Role named Reader expanded in mapping | Retains unexpectedly broad access | Role/permission expansion review |
| Running one annual campaign for all rights | Misses high risk between cycles | Event-driven and risk-based cadence |

**Certification quantity is not certification quality.** Organizations must evaluate effectiveness at reducing residual access and evidence completeness, not merely click counts or closed campaigns.

## 36. Practical Scenario: Recertification Detects Residual Atlas Access After Mover

**Context:** Engineer Huy holds the `RepositoryAdmin` role in Atlas and a **Personal Access Token (PAT)** for incident handling. Huy transfers to Nova effective 2026-12-01. IAM provisioned Nova read access, but post-Mover inventory shows:

| Source | Observation |
| --- | --- |
| HRIS/project registry | Huy is assigned to Nova |
| IGA expected access | Atlas DENY, Nova READ |
| IdP groups | AtlasAdmin was removed |
| SaaS local role | Atlas RepositoryAdmin remains |
| PAT | Token exists with capability to call Atlas API |
| API authorization check | WRITE Atlas still returns ALLOW |

### Step 1 — Create Review Item

The campaign creates item **RepositoryAdmin / Atlas / Huy**, attaching **employmentRelationId, targetAccountId, grantSource, and riskTier**. The reviewer is the party with authority over the Atlas repository, not merely based on the current manager's name.

### Step 2 — Inspect Evidence

The resource owner sees Huy no longer has duties in Atlas, has no active handover exception, and that the admin role can manage others' access. **Last used** may be missing because PATs are not fully logged, but **expected DENY and effective ALLOW** are already strong evidence requiring action.

### Step 3 — Make Decision

The reviewer chooses **REVOKE** for the admin role, recording reason **Moved to Nova**. IAM creates separate remediation tasks for **the direct role, PAT, and related ACLs/sessions**. Valid Nova permissions are not deleted.

### Step 4 — Execute

The connector or authorized team revokes the direct role in SaaS, handles the PAT per product capability, and updates source data to prevent re-provisioning. When issued tokens are still accepted by the API, blocking mechanisms at the **resource server/token lifecycle** are needed, not just removing the IdP group.

### Step 5 — Verify

~~~text
Huy READ Nova repository      -> ALLOW if valid entitlement exists
Huy WRITE Atlas repository    -> DENY
Huy MANAGE_ACCESS Atlas       -> DENY
Huy WRITE Nova repository     -> DENY if role is read-only
Old PAT calling Atlas API     -> DENY or revoked per target mechanism
~~~

Only after **target readback and effective access tests** pass within verification scope does the item move to **VERIFIED_CLOSED**. If SaaS provides no PAT state or the connector fails, record **UNVERIFIED/BLOCKED** with an owner and deadline.

### Variant: Atlas Access Permitted for Handover

If the resource owner confirms Huy still has a three-day handover task, **MODIFY/EXCEPTION** can be chosen per process: keep only required READ access, attach a deadline, approver, and compensating controls. Do not keep project-wide RepositoryAdmin simply because “handover” appears in a note.

## 37. Self-Check Questions

**Question 1: How does Recertification differ from Access request?**

**Answer:** Access request asks for/grants new access; recertification checks **whether existing access is still valid** and requires keeping, modifying, or revoking it as needed.

**Question 2: Does a reviewer clicking Revoke mean the API immediately returns Deny?**

**Answer:** No. Target remediation, handling other grant paths, and readback are required.

**Question 3: Is seeing no usage in 90 days enough to revoke immediately?**

**Answer:** Not based on absence of logs alone. Check coverage, duty cycle, owner, and risk; consider moving from standing privilege to JIT.

**Question 4: Does a Leaver wait for recertification to lock access?**

**Answer:** No. Mandatory deprovisioning must follow the event/effective cutoff; recertification supports checking for residual access.

**Question 5: Why not review only groups in the IdP?**

**Answer:** Because SaaS applications may have direct roles, ACLs, PATs, sessions, OAuth grants, or local accounts outside IdP groups.

**Question 6: Who reviews a service account when the former operator left?**

**Answer:** The service/team owner or newly authorized delegate; ownership must transfer and secrets/permissions must be reviewed. Do not automatically treat a bot as a Leaver just because its owner left.

**Question 7: What if a person still has valid access in org-b after leaving org-a?**

**Answer:** Separate by employment/organization; revoke org-a access accurately and retain org-b access if still approved.

**Question 8: Is a campaign with 100% reviewer clicks but 20% un-read-back Revokes complete?**

**Answer:** **Decision** completion may be met, but **remediation verification** is not. KPIs and campaign statuses must distinguish the two.

## 38. Recertification Implementation Checklist

| Question | Required Evidence or Control |
| --- | --- |
| Are campaign scope and risk tiers clear? | List of targets, tenants, roles, applications, exceptions |
| Are authoritative sources identified? | HRIS/sponsor, IGA approvals, app entitlements |
| Is identity/account mapping verified? | Person/employment/identity/target ID, not email alone |
| Is actual effective access calculated? | Assigned, effective, ACL, group, token, and resource scope |
| Do reviewers understand roles/actions/resources? | Role catalog, permission expansion, business description |
| Are reviewers authorized and independent? | Resource/data owner, SoD, valid delegation |
| Is there a risk-based and event-driven schedule? | Periodic + Mover/project expiry + privileged alerts |
| Are Keep/Revoke/Modify/Exception distinguished? | Decision semantics and execution workflow |
| Are time limits and external identities controlled? | Sponsor, employment, contract, `expiresAt` |
| Are unreliable absence-of-logs flagged? | Observation window and coverage |
| Are privileged rights/SoD checked? | Admin, IAM roles, toxic combinations, PAM/JIT |
| Are workloads and owners managed? | `serviceId`, `ownerTeam`, secrets, environment, grants |
| Are reviewer timeout rules defined? | Reminders, escalation, no auto-keep |
| Are late decisions/events prevented? | Snapshot version, state/version checks, revalidation |
| Does remediation target the true grant source? | IdP/SCIM/SaaS/ACL/PAT/role mapping |
| Are readback and effective access tests run? | ALLOW/DENY on real resources within scope |
| Do Joiners receive accurate baseline access? | Do not wait for campaign to catch default admin |
| Do Movers have old access revoked? | Event-driven review and assignment reconciliation |
| Are Leavers blocked without waiting for campaign? | Deprovisioning SLA, token/session/ACL residual checks |
| Are UNKNOWN/BLOCKED states and owners tracked? | Do not mark complete when evidence is missing |
| Do audit and KPIs separate decision from execution? | Reviewer, reason, snapshot, timestamp, `verifiedAt` |

## 39. Summary

**Recertification** is the process of **re-confirming whether existing access rights** remain aligned with duties, resources, policies, accountable owners, and validity limits. It differs from **Access request** by not starting from a request for new access; from **reconciliation** by requiring **authorized governance decisions**, not just configuration comparison; and from **provisioning** because choosing Keep/Revoke does not itself make technical changes.

Across the **Joiner–Mover–Leaver** lifecycle, **HRIS/sponsor sources** establish relationship grounds; **IAM/IGA** runs campaigns and governs approvals; **IdP/SSO/MFA** authenticates identities; **SCIM** supports User/Group management; **RBAC/ABAC/PBAC** restricts permissions by role and context; and **resource servers/PEPs** enforce whether access is permitted. **Service/workload accounts** have their own owners and credentials and must also be reviewed.

An effective recertification program requires **complete scope, authorized reviewers, justified decisions, risk-based cadence, no silent auto-Keep, controlled remediation, and target readback evidence**. Only when both governance decisions **and** actual permission states are verified can an organization reliably demonstrate **least privilege**, reduce excess permissions, and limit **residual access**.
