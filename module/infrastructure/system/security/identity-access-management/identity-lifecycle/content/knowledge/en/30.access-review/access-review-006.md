# Resource-Centric Access Review in IAM: Reviewing Access Rights Centered on Resources

> **Chapter: Access review.** **Resource-centric access review** is a periodic or event-driven process for **determining which human or machine identities can currently access a specific resource, with what permissions, via which grant paths, and whether that access remains valid**. The resource owner or an authorized delegate examines the access list scoped to the resource, decides to retain, modify, revoke, or investigate, and tracks execution until live target access matches policy. It is a critical measure in **Joiner–Mover–Leaver (JML)** identity lifecycle management, combining HR, IAM/IGA, IdP, SSO, SCIM, RBAC/ABAC/PBAC, service accounts, and audit logs to reduce **residual access**.

## Learning Objectives

After this lesson, you will be able to:

1. Explain **resource-centric review** and distinguish it from user-centric, role/entitlement-centric, and application-centric reviews.
2. Identify **resource, resource owner, reviewer, subject, grant, access path, and effective access**, especially with nested groups, inherited roles, or direct grants.
3. Design a review campaign with **scope, snapshot timestamp, completeness/freshness, cadence, risk tier**, and authorized reviewer assignment.
4. Collect and normalize access across **IdP, SCIM, application APIs, cloud IAM, databases, repositories, storage, PAM**, and workload identities.
5. Make justified decisions—**Keep/Retain, Revoke, Modify, Exception, Investigate**—manage unverified states, and verify revocation at targets.
6. Connect reviews to **Joiner–Mover–Leaver**, access requests/approvals, least privilege, SoD, tenant isolation, and runtime authorization.
7. Implement audit trails, desired–observed–effective reconciliation, complex scenario testing, and operational metrics.

## 1. What Questions Does Resource-Centric Review Answer?

Suppose an enterprise owns a **financial reports bucket** named `FinanceReports-Prod` in tenant B. People and workloads may access it along multiple paths:

- Lan belongs to Group `FinanceReaders`, gaining read access via role.
- Minh holds a direct export permission from a former project.
- A CI account holds write access to generate automated reports.
- A partner holds temporary read access under a nearing-expiry contract.
- A cloud admin account can edit the bucket policy or grant itself access.

If you only open an employee list and ask “does Lan still need FinanceReader?”, you may miss **Minh, the service account, the partner, admin roles, and direct grants**. Resource-centric review starts from **bucket `FinanceReports-Prod`**, enumerates every in-scope access path, and asks: **Who still needs what permissions on this bucket, for what purpose, and until when?**

### A Representative Review Row

| Attribute | Illustrative Value |
| --- | --- |
| Resource | finance-reports-prod / tenant-b |
| Authorized reviewer | Finance Data Owner |
| Subject | IAM:ID-LAN-2041 |
| Access path | IdP Group FinanceReaders → app role ReportReader |
| Effective action | report.read |
| Business reason | Expense reconciliation for project P-17 |
| JML status | ACTIVE, department=FINANCE |
| Granted until | 2026-12-31 |
| Decision | RETAIN until expiration date |
| Evidence | request/approval, policy version, snapshot ID |

This is an **illustrative** record, not a standard SCIM or IGA vendor schema. A review decision must target **specific entitlement objects and access paths**, rather than marking an entire application “reviewed.”

## 2. Distinguishing Access Review Approaches

Review campaigns share governance goals while differing in **starting unit**.

| Approach | Central Question | Typical Reviewer | Strengths | Blind-Spot Risk |
| --- | --- | --- | --- | --- |
| **User-centric** | Does this user still need all existing access? | Manager or sponsor. | Holistic view of one person’s footprint. | Managers struggle with resource-specific technical permissions. |
| **Resource-centric** | Who accesses this resource and which rights remain needed? | Resource/data owner. | Evaluates risk per specific dataset, system, and tenant. | Incomplete path inventory or owners unfamiliar with inherited groups. |
| **Application-centric** | Who holds accounts/roles in this app? | Application owner. | Covers apps, licenses, local accounts easily. | Sensitive resource scope can hide among many roles. |
| **Role/entitlement-centric** | Who holds this role/entitlement and is its definition sound? | Role/entitlement owner. | Standardizes roles and permission bundles. | May miss direct grants or ABAC outside roles. |
| **Privileged access review** | Who holds admin capabilities, directly or indirectly? | Security/PAM/platform owner. | Focuses on blast radius and escalation. | Privileged sessions, tokens, and service principals outside inventory. |

A campaign **need not rely on a single mode**. For example, a CRM system may run application-centric reviews for all accounts, resource-centric reviews for sensitive datasets, and privileged reviews for bulk-export accounts.

### When to Prioritize Resource-Centric Review

- Highly sensitive resources such as HR files, customer PII, production source code, secrets, or financial reports.
- Resources with clear **resource owners** where access shifts frequently by project/tenant.
- Multiple grant paths: Groups, roles, ACLs, resource policies, direct shares, links, tokens, or delegated access.
- Need to assess exact **data objects and actions** rather than generic roles.
- Checking residual access after **Mover/Leaver** events or after a project/app ends.

## 3. Foundational Concepts of a Resource Review

| Concept | Practical Definition | Example |
| --- | --- | --- |
| **Resource** | Protected object identified by ID, type, and tenant. | Repository repo-A, bucket-B, database-C. |
| **Resource owner** | Unit or person accountable for resource risk/access. | Data owner of FinanceReports. |
| **Reviewer** | Authorized person/group making decisions in the campaign. | Finance data owner or valid delegate. |
| **Subject / principal** | Person, service principal, workload, or identity able to exercise access. | IAM:ID-2041; workload:report-worker. |
| **Entitlement** | A permission, role, Group membership, or grant. | report.export in tenant-b. |
| **Grant** | Specific permission assignment from source to subject or role. | IAM role binding for bucket-B. |
| **Access path** | Chain of relationships through which subject reaches resource. | User → Group → role → resource. |
| **Direct access** | Access assigned directly to subject. | User Minh shared directly on document. |
| **Inherited access** | Access inherited from Groups, roles, policies, folders, tenants, or parent resources. | Project Editor reads child repositories. |
| **Effective access** | Access subject **can actually exercise** under live conditions. | Reading files via API with valid audience token. |
| **Desired access** | Access **that ought to exist** per policy, duties, approvals, and lifecycle. | Only FinanceReader allowed report.read. |
| **Observed configuration** | Grants/Groups/ACLs currently reported by target systems. | Minh still holds Exporter role in bucket policy. |

Separate the three layers **desired, observed, effective**: the resource owner may decide Minh **should not** have export access; IAM successfully dispatches revoke; yet a local session or token still permits exports for a window.

### Resource Identities Require Namespaces

~~~text
Resource ref = (system, tenant, environment, resourceType, resourceId)

Example:
    system       = CLOUD-STORAGE
    tenant       = tenant-b
    environment  = production
    resourceType = BUCKET
    resourceId   = finance-reports-prod
~~~

Never treat same-named resources in **tenant A** and **tenant B** as the same resource. Likewise, identical Group names in an IdP and SaaS may have distinct IDs, owners, and permissions.

## 4. From Direct Grants to Effective Access: Why an Access-Path Graph Matters

Checking only direct ACLs misses access arising through **nested Groups, role delegation, inheritance, resource policies, and policy-editing rights**.

~~~mermaid
flowchart LR
    U["Lan<br/>IAM identity"] --> G["IdP FinanceReaders"]
    G --> R["SaaS ReportReader role"]
    R --> D["Finance report R-105"]
    M["Minh"] --> E["Direct Export entitlement"]
    E --> D
    W["Report Worker<br/>workload identity"] --> S["Service role"]
    S --> D
    A["CloudAdmin"] --> P["Can edit resource policy"]
    P --> D
~~~

These paths carry distinct risks:

1. **Group-based read:** Lan reads if the app maps the Group properly and runtime policies allow.
2. **Direct export:** Minh exports data even without belonging to FinanceReaders.
3. **Machine access:** Worker writes reports under a service identity, continuing even if an employee’s manager became a Leaver.
4. **Administrative indirect capability:** CloudAdmin may lack direct read permissions yet **edit resource policies** to grant itself access—a **privilege escalation path** requiring review.

### Granted Sets Do Not Always Equal Effective Permissions

Example:

~~~text
Direct grants:
    user Lan -> Group FinanceReaders
    Group FinanceReaders -> role ReportReader

Resource policy:
    Permit report.read when tenant is valid
    Deny report.read if lifecycleStatus != ACTIVE

Observed membership: Lan belongs to FinanceReaders
Effective permission: depends on role mapping, tenant,
                      lifecycle, session, and app policy
~~~

**A Group membership record does not guarantee real access**, and Group absence does not prove no direct grant, service credential, or local role remains.

### Grant Types to Inventory

| Type | Scenario | What to Collect |
| --- | --- | --- |
| Direct user role/grant | Minh holds export permission. | Local User ID, action, resource scope, grant source. |
| Directory/IdP Group | FinanceReaders maps to Reader role. | Group ID, complete membership, nested semantics. |
| SCIM Group | SaaS maps Groups to roles. | SCIM Group ID and local User ID, actual role mapping. |
| Resource ACL | Directly shared file/folder. | ACL entries, inheritance, share targets. |
| Cloud IAM resource policy | Role or principal permitted on bucket. | Policy bindings, trusts, delegations, conditions. |
| Database grants | User or role has SELECT/EXPORT. | Role membership, schema/table scope, inherited rights. |
| Sharing link | Document has external/anonymous link. | Link scope, expiry, public reachability. |
| Service principal/workload | Bot writes or deploys. | Workload identity, owner, audience, scope, keys. |
| Emergency/admin role | Admin can alter ACLs/policies. | Escalation paths and session controls. |
| App-local override | Super-admin assigns role inside SaaS. | Out-of-band IAM/SCIM rights, audits, and owners. |

Some platforms lack APIs to enumerate **effective access**. Disclose collection limitations and apply suitable compensating checks—**never claim complete inventory coverage**.

## 5. Resource Owners and Authorized Reviewers

Reviews are meaningful only when **decision-makers understand the resource and hold accountability**. Never route everything to the subject’s manager by default, especially when managers do not understand technical roles or data sensitivity.

### Participating Roles

| Role | Responsibility |
| --- | --- |
| **Resource owner** | Defines who needs access to the resource, security requirements, scope, and resource lifecycle. |
| **Data owner** | Assesses data access, classification, exports, and usage purpose. |
| **Application owner** | Understands role/Group mappings and app-local permissions. |
| **Manager/sponsor** | Confirms job relationship, projects, and user/partner duties. |
| **Security/IAM/IGA owner** | Sets review policies, risk tiers, SoD, exceptions, remediation flows. |
| **Reviewer** | Makes Retain/Revoke/Modify/Investigate decisions with evidence. |
| **Provisioning operator/connector** | Executes entitlement updates post-decision. |
| **Auditor** | Inspects decisions, subjects, evidence, and remediation effectiveness. |

A **reviewer** may be the resource owner, a time-bound delegate, or a policy-authorized board—yet they **must never decide beyond their assigned scope**.

### Ensuring Reviewers Do Not Violate SoD

- Holders of sensitive rights **must not self-certify keeping their own access** when policy demands independent review.
- One person holding a standard account and a separate admin account remains **one identity** when checking independence.
- Reviewers must not edit resource ownership/approval policies to expand their review scope.
- For admin Groups, owner privileges can create indirect access; require independent Security or PAM review.
- If a reviewer becomes a Leaver, Mover, or loses ownership, reassign pending tasks properly.
- If resource ownership is unresolved, never auto-treat all grants as valid.

### Keep Decisions Are Not “Account Certifications”

Reviewers must answer per **subject–resource–action** or explicit entitlement. “Minh’s account is still employed” does not prove Minh still needs `report.export` in tenant B. Similarly for workloads: “the service still runs” does not prove it needs `iam.policy.write`.

## 6. Defining Scope and Risk Classification for the Campaign

Before generating tasks, campaigns must define **which resources are reviewed** and **which grant paths are in scope**.

### Illustrative Scope

~~~yaml
campaignId: FINANCE_REPORTS_Q4
reviewMode: RESOURCE_CENTRIC
resourceSelector:
  system: FINANCE_PLATFORM
  tenantId: tenant-b
  resourceType: REPORT_COLLECTION
  resourceIds:
    - finance-reports-prod
include:
  directGrants: true
  groupInheritedGrants: true
  servicePrincipals: true
  privilegedAndDelegatedPaths: true
  externalShares: true
ownerAuthoritySource: FINANCE_RESOURCE_REGISTRY
reviewSnapshotAt: "2026-12-01T01:00:00Z"
requiredCompleteness: VERIFIED_OR_EXCEPTION
decisionDeadline: "2026-12-15T23:59:59+07:00"
~~~

This is an **illustrative configuration**, not a standard access-review schema. The `include` flags express **coverage intent**; verify whether each connector actually retrieves those grant types.

### Risk Classification Criteria

| Factor | High-Risk Example |
| --- | --- |
| **Classification** | Financial records, sensitive PII, HR files, credentials. |
| **Action** | export, delete, admin, assignRole, rotateSecret vs. scoped read. |
| **Blast radius** | Tenant/org-wide roles or policy modification. |
| **External reachability** | Public sharing links, vendors, or external accounts. |
| **Privilege persistence** | Standing admins, long-lived API keys, grants lacking `endAt`. |
| **Ownership quality** | Unclear owner, orphaned accounts, sponsorless services. |
| **Lifecycle anomaly** | TERMINATED subjects, Movers leaving roles, expired contractors. |
| **Access path complexity** | Nested Groups, trusts/delegations, opaque role assumptions. |
| **Verification coverage** | Inability to read live policies/credentials/sessions. |

Review frequency should match **risk and organizational needs**: privileged resources or sensitive data typically require tighter reviews and faster event response than low-risk collaboration spaces. No single cycle fits every system.

### Event-Driven vs. Periodic Reviews

- **Periodic review:** Scheduled sweeps catching access that has lost justification.
- **Event-driven review:** Triggered upon Movers, owner changes, project ends, classification upgrades, over-scoped grants, or anomalies.
- **Remediation-triggered review:** When reconciliation uncovers drift, orphaned principals, or out-of-band direct grants.

**Review does not replace automated offboarding.** When a Leaver takes effect, access requiring revocation must be handled within SLA rather than waiting for the next periodic campaign.

## 7. Collecting Snapshots: Data Must Be Complete, Fresh, and Explainable

A **review snapshot** captures resources, principals, grants, and access paths at a specific point or collection window. In distributed systems, it may **not be an atomic simultaneous capture**; record timestamps and freshness per source.

### Observation Sources

| Source | Collectible Data | Limits to Verify |
| --- | --- | --- |
| **HR/contract** | Employment status, department, manager, endAt. | Unaware of app-local rights and service principals. |
| **IAM/IGA** | Identity registry, desired entitlements, approvals, exceptions. | Desired does not prove target convergence. |
| **IdP/directory** | Group memberships, app assignments, user state. | SSO sessions/Group tokens may lag; apps hold local roles. |
| **SCIM Service Provider** | Users/Groups if supported, local IDs, active, members. | Does not standardize full authorization, local ACLs, or tokens. |
| **Application API** | Roles, resource ACLs, direct permissions, app sessions if exposed. | May omit inherited/effective grants or export rights. |
| **Cloud IAM** | Role bindings, policies, trusts, org/project inheritance. | Must analyze conditions, impersonation, service identities. |
| **Database** | Users, roles, table/schema grants, ownership. | Active sessions and runtime row-level security may differ. |
| **PAM/PIM** | Admin eligibility, activations, sessions, credential checkouts. | Target sessions might not terminate immediately on revoke. |
| **Secret/token inventory** | Scoped API keys/PATs/SSH keys/certificates. | Not all systems support full enumeration/revocation. |

### Illustrative Snapshot Record

~~~json
{
  "snapshotId": "snap-finance-20261201",
  "resourceRef": {
    "system": "FinancePlatform",
    "tenant": "tenant-b",
    "resourceType": "REPORT_COLLECTION",
    "resourceId": "finance-reports-prod"
  },
  "accessEntries": [
    {
      "subjectRef": "IAM:ID-LAN-2041",
      "targetUserId": "finance-user-88",
      "accessPath": [
        "idp-group:FinanceReaders",
        "app-role:ReportReader"
      ],
      "actions": ["report.read"],
      "grantSource": "SCIM_GROUP_MAPPING",
      "observedAt": "2026-12-01T01:00:21Z"
    }
  ],
  "collectionComplete": true,
  "observedThrough": "2026-12-01T01:00:21Z",
  "policyVersion": "finance-access-v12"
}
~~~

This example is educational data, **not a new protocol/standard**. `collectionComplete=true` must be substantiated by verifying pagination, connector permissions, sources, rate limits, and all scope requirements.

### When Is a Snapshot Insufficient?

1. API returns only page 1, omitting Groups or ACLs on subsequent pages.
2. Connector lacks permissions to inspect privileged policies or share links.
3. Nested Groups exist, yet the app returns only direct members.
4. Tokens/sessions retain access while inventory lists only Groups.
5. Ambiguous identity mapping—two Users sharing an email alias.
6. Resource changed owner/classification mid-collection.
7. Collection timed out or hit 429 and silently converted failure into an empty list.

**Observed empty** (fully checked with zero grants) differs from **observed unknown** (collection failed). Reviewers should never see an empty table when an API actually errored.

## 8. Normalizing Identities and Access Paths Before Displaying to Reviewers

One person can have HR personId, IAM identityId, IdP subject, and SCIM User IDs across namespaces:

~~~text
HR person          = HRIS:EMP-2041
IAM identity       = IAM:ID-2041
IdP subject        = issuer-a/sub-92
Finance SaaS User  = tenant-b/finance-user-88
Cloud account      = tenant-b/cloud-admin-lan
~~~

Never match all accounts solely by email or displayName. Resource-centric reviews need **evidence-backed identity correlation**, routing unverified accounts to **UNRESOLVED/ORPHAN** rather than picking a User to grant/revoke at random.

### Normalization Pipeline

1. Resolve exact resource by **system + tenant + resource ID**; never by displayName alone.
2. Fetch direct ACLs, Group/role bindings, trusts, delegations, external shares, and service identities in scope.
3. Resolve local principals to IAM identities or service registries while preserving local IDs for target operations.
4. Traverse Groups/inheritance per target rules with **cycle detection** and depth limits.
5. Normalize **actions**—Reader in app A may differ from Viewer in app B.
6. Verify source and version of HR/JML state, approvals, and resource classification.
7. Deduplicate identical grants **by permission meaning and access path** while preserving all distinct active paths.
8. Attach **confidence/completeness** so reviewers spot insufficient evidence.

### One User Can Have Multiple Access Paths

~~~text
Lan -> FinanceReaders -> ReportReader -> report.read
Lan -> Direct ACL                    -> report.read
Lan -> Local Exporter role           -> report.export

If reviewer Revokes FinanceReaders:
    Lan can still report.read via Direct ACL.
    Lan can still report.export via Local Exporter.
~~~

Thus, if deciding to **revoke all of Lan’s access to the resource**, remediation must resolve **every organization-managed grant path** and verify effective permissions. If removing only one Group membership, document its exact scope and effect.

## 9. Designing What Reviewers See in a Resource Review

Reviewers lack time to parse thousands of raw ACLs. UIs/worksheets should lead with **business semantics**, allowing drill-down into technical proof.

| Field to Display | Purpose |
| --- | --- |
| Resource name, owner, tenant, classification | Clarifies which data is impacted. |
| Subject display and stable identityId | Clarifies which person or workload holds access. |
| Principal type | Human/contractor/vendor/service/built-in. |
| Effective roles/actions | Shows read, write, export, approve, or admin rights. |
| Access path | Direct, inherited, Group, resource ACL, trust. |
| JML/lifecycle status | Active, pending, suspended, terminated, contract expired. |
| Department, manager/sponsor, project | Validates current business need. |
| Grant reason, approver, last review | Distinguishes approved grants from out-of-band ones. |
| Granted at / expires at / last used | Flags unused or expired access. |
| Effective-risk summary | Highlights SoD, cross-tenant, privileged actions, external shares. |
| Data freshness / collection status | Flags unreliable or incomplete evidence. |
| Available decisions | Retain, Revoke, Modify, Investigate, Exception per policy. |

**`LastUsedAt` is never sole proof to retain or revoke.** Valid break-glass identities are rarely used; conversely, frequent export usage does not prove approval or business need.

### Example Table for Data Owner

| Principal | Access Path | Effective Access | Lifecycle | Review Guidance |
| --- | --- | --- | --- | --- |
| Lan | Group FinanceReaders | report.read | ACTIVE, Finance | Retain if project and scope remain valid. |
| Minh | Direct app role | report.export | ACTIVE, Moved to Support | Prioritize Revoke review. |
| External partner | Shared link | report.read | Contract expired | Revoke/check links and caches. |
| report-worker | Service principal | report.write | Workload ACTIVE, verified owner | Review service purpose and scope. |
| unknown-user-77 | App-local ACL | report.read | UNRESOLVED | Investigate; never auto-link by email. |
| Cloud Admin group | Policy edit capability | Can alter resource policies | Privileged | Separate Security/PAM review. |

Never pre-fill “Retain” as a default before reviewers inspect items. Every row needs an explicit state; silence and system errors **never constitute approval**.

## 10. End-to-End Review Workflow: From Campaign to Access Verification

~~~mermaid
flowchart TD
    S["Select resource + owner + risk tier"] --> C["Collect resource ACLs/Groups/roles<br/>trusts, direct grants, service IDs"]
    C --> Q{"Snapshot complete, fresh,<br/>mapping trusted?"}
    Q -->|No| X["DATA_INCOMPLETE / UNRESOLVED<br/>remediate before certifying"]
    Q -->|Yes| N["Normalize access paths<br/>and compute effective rights"]
    N --> A["Assign authorized reviewer<br/>owner, SoD, delegate"]
    A --> D["Reviewer evaluates each grant<br/>Retain / Revoke / Modify / Investigate"]
    D --> P{"Valid decision recorded?"}
    P -->|No| E["PENDING / ESCALATE / EXPIRE<br/>no auto-retain"]
    P -->|Yes| V["Revalidate lifecycle, policy,<br/>authority, and request version"]
    V --> R["Remediate via IdP / SCIM / App / PAM"]
    R --> T["Read back grants/ACLs/sessions<br/>test effective access"]
    T --> K{"Matches desired?"}
    K -->|Yes| F["VERIFIED + audit evidence"]
    K -->|No| H["PARTIAL_FAILURE / DRIFT<br/>owner + compensation"]
~~~

### Operational Phases

1. **Plan:** Select resources and risk tiers, define control objectives, authority boundaries, cadence, and deadlines.
2. **Collect:** Capture snapshots with provenance, completeness, freshness, and source versions.
3. **Resolve:** Map principals, owners, entitlements, and inheritance chains.
4. **Assign:** Route tasks to authorized, SoD-compliant reviewers.
5. **Decide:** Review per grant or identically scoped group; log rationale and decision.
6. **Revalidate:** Check JML updates, owner/reviewer shifts, and newer requests against snapshot.
7. **Remediate:** Execute changes at the grant-owning system via API/SCIM/PAM/process.
8. **Verify:** Read back resource state, effective access, and sessions/tokens per risk.
9. **Close:** Close verified items; document unresolved errors, exceptions, owners, and deadlines.

**Closing a campaign** does not mean resources are secure if `PARTIAL_FAILURE` items stay open. Reports must separate reviewer decision rates from verified remediation rates.

## 11. Review Decisions: Retain, Revoke, Modify, Exception, Investigate

| Decision | When Appropriate | Conditions and Follow-Up |
| --- | --- | --- |
| **RETAIN/KEEP** | Person/workload still needs the exact access and policy permits. | Record justification, scope, owner, expiry, next review. |
| **REVOKE** | Need ended, grant expired, or subject ineligible. | Remove in-scope access paths, read back, check residual access. |
| **MODIFY/REDUCE** | Partial access needed, yet current grant is overbroad. | Narrow role/action/resource/duration; never expand unapproved scope. |
| **INVESTIGATE** | Uncertain mapping, conflicting sources, unverifiable effective rights. | Open owned case; apply risk-appropriate containment. |
| **EXCEPTION** | Special out-of-policy retention needed and approved. | Independent authority, rationale, narrow scope, endAt, review. |
| **NO_RESPONSE / EXPIRED** | Reviewer failed to decide or task timed out. | Escalate/expire per policy; never silently treat as Retain. |

### What a Valid Retain Decision Must Answer

- Which principal retains access?
- Which access path/entitlement and real actions?
- Which resource, tenant, and environment?
- Needed for which project/duty, confirmed by which owner?
- Backed by valid approval or entitlement policy?
- Valid until what date?
- Any SoD, cross-tenant, or privileged guardrails violated?
- Were snapshot and reviewer authority fresh at decision time?

### Modify Example: Narrowing Instead of Deleting the Account

Minh still needs dashboards without exporting data:

~~~text
Before review:
    report.read + report.export

Decision:
    MODIFY to report.read only
    scope: project P-17 / tenant-b
    endAt: 2026-12-31

Remediation:
    revoke ReportExporter role/direct grant
    retain/issue narrowly scoped ReportReader
    verify no other report.export path remains
~~~

When Modify involves **granting new rights or widening scope**, re-run policy approval workflows. Reviewers cannot misuse Modify to grant GlobalAdmin outside campaign intent.

### Notes on Exceptions

Exceptions need an **authorized approver**, purpose, deadline, and revocation mechanism. Never use exceptions to bypass **Leaver guards, tenant isolation, legal holds, or hard SoD** unless governed by an authorized special process.

## 12. Resource Review Across Joiner–Mover–Leaver

Resource-centric review is a **detective and attestation control**, not the primary driver of JML provisioning/revocation. Effective lifecycle changes must flow through provisioning and authorization within SLA; reviews catch missed items and drift.

### Joiner: New Access Must Be Scoped to Exact Resources

New hires may have pre-provisioned IdP Users and app accounts. Resource reviews ask:

- Was access granted by **birthright policy** or separate approval?
- If onboarding Groups exist early, is effective access opened **before `startAt`**?
- Is the role scoped to the exact resource, tenant, and project rather than system-wide?
- Did direct or privileged grants appear from cloning a predecessor?
- Is identity/SCIM User mapping verified to avoid mis-assignment?

~~~text
Joiner Lan:
    startAt = 2026-12-01T09:00:00+07:00
    resource = finance-reports-prod
    desired = report.read from startAt, tenant-b

If grant already exists on 2026-11-28:
    Review distinguishes valid pre-provisioning
    from effective read access opened prematurely.
~~~

Reviewers may Retain a **staged grant** only if pre-`startAt` access blocking is verified. Never approve premature live access just because “the employee starts soon.”

### Mover: Catching Accumulated Access per Resource

Lan transfers from Finance to Support. Pre-Mover, Lan held `report.export` on `FinanceReports-Prod`. Post-Mover, policy prohibits financial export, yet a direct app grant lingers.

| Layer | Pre-Mover | Desired Post-Mover | What Must Be Checked |
| --- | --- | --- | --- |
| HR/department | FINANCE | SUPPORT | `effectiveAt` and `sourceVersion`. |
| IAM desired entitlement | report.export | Absent | Was revocation triggered? |
| IdP Group | FinanceExporters | Removed | Do tokens with old Group claims still work? |
| App direct ACL | Direct export granted | Absent | Resource owner must see direct grants. |
| Resource Server | Accepts export via app-local role | Must Deny | Test effective access/authorization at API. |

**User-centric review** may show Lan switched departments without exposing a direct bucket ACL. **Resource-centric review** lets the Finance owner inspect everyone still able to export that dataset.

New post-Mover review campaigns must evaluate **current policy**, never relying on pre-captured manager/department snapshots as today’s justification.

### Leaver: Never Wait for Periodic Review to Revoke

When HR confirms a Leaver:

1. IAM/IdP disables or blocks new sign-ins per policy.
2. SCIM/connectors/APIs revoke in-scope Groups, roles, ACLs, and credentials.
3. PAM/apps handle admin sessions, tokens, or local rights as needed.
4. Resource reviews verify critical resources hold no lingering **Leavers, orphaned identities, or external access paths**.
5. Verify outcomes at the resource; never declare clean without proof.

A Retain decision signed last week **never overrides a newer Leaver status**. Before executing any keep/grant update, workers must re-check lifecycle state.

### Out-of-Order JML Events

~~~text
sourceVersion=71 JOINER -> grant FinanceReader
sourceVersion=72 MOVER  -> revoke FinanceReader
sourceVersion=73 LEAVER -> revoke all active employee grants

Actual processing:
    v73 applied
    old v71 provisioning retry arrives

Required:
    No new grant from v71 can resurrect access.
~~~

Review outputs and remediation tasks should carry `identityId`, `resourceRef`, **`sourceVersion/effectiveAt`**, request/review versions, and `correlationId`. Before applying grants, verify **live lifecycle** rather than trusting stale Retain decisions.

### Rehire, Suspension, and Contract Expiry

- **Rehire:** Never auto-restore all previously reviewed rights; verify identity and provision per new role and project.
- **Suspension:** Follow suspension policy—retain account records while blocking operational access.
- **Contractor/vendor:** Track contracts, sponsors, and `endAt`; access persisting post-contract is a risk finding even if the account can still sign in.
- **Orphaned accounts:** Never re-assign via recycled emails; open investigation or risk-based containment.

## 13. RBAC, ABAC, and PBAC in Resource Review

**Resource review goes beyond checking assigned role groups.** Effective access commonly stems from policies combining roles, attributes, relationships, and time conditions.

### Role-Based

Suppose a User holds `ReportReader`. Reviewers must know:

- Does this role cover **all reports** or only project P-17?
- Was it granted via Group, direct assignment, or inheritance?
- Do other roles outside `ReportReader` grant `report.export`?
- Can a Group Admin self-assign `ReportExporter`?

### Attribute-Based

Illustrative ABAC policy:

~~~text
PERMIT report.read WHEN
    subject.lifecycleState == ACTIVE
    AND "FinanceReader" in subject.effectiveRoles
    AND subject.tenantId == report.tenantId
    AND report.projectId in subject.approvedProjectIds
    AND subject.clearanceRank >= report.classificationRank
    AND session.authenticationProfile satisfies policy
~~~

Resource reviews must inspect critical attributes:

- Which tenant and project own the resource?
- Has current classification changed since grant approval?
- Does the subject still hold project approval?
- Does policy rely on stale department/role claims from an IdP token?
- Does the session meet authentication assurance for sensitive actions?

### Policy Conflicts and Explicit Deny

A role may Permit `report.read` while a Leaver or tenant-isolation rule returns Deny. **Present grants do not prove Permit**. Depending on the policy engine, evaluate **deny-overrides, hard guards, or combining semantics**.

Conversely, seeing no direct role does not prove Deny if the app permits access via:

- An attribute-based Permit policy.
- A public sharing link.
- A service principal trust.
- Permissions inherited from a parent resource.

### Reviewing Implicit Authorization Sources

Some systems use **ABAC without per-person enumerations**. For example:

~~~text
PERMIT repository.read WHEN
    subject.department == ENGINEERING
    AND subject.tenantId == repository.tenantId
~~~

Reviewers cannot merely count Group members to see who has access. Evaluate **the eligible subject population**, attribute sources, and currently qualifying individuals. If full enumeration is infeasible, state methodology limits and test policies across key groups/boundaries.

## 14. Resource Review for Privileged Access

Privileged capabilities may not sit on normal resource ACLs. A cloud operator able to edit resource policies can alter access for many users even without direct `report.read`.

### Rights That Reviewers and Security Must See

| Permission | Why Risky | How to Review |
| --- | --- | --- |
| **Direct Admin role** | Modifies configs, data, or permissions. | Need, owner, scope, duration. |
| **Role/Group membership admin** | Can add Users into privileged Groups. | Escalation paths and SoD. |
| **Policy editor** | Can add Permits to IAM/resource policies. | Self-escalation potential, independent approval. |
| **Impersonation/assume role** | Acts under another identity/role. | Trust conditions and maximum reachable rights. |
| **JIT eligible grant** | Inactive yet able to elevate to admin. | Activation conditions, MFA, approval, expiry. |
| **Active privileged session** | Can keep acting after revocation. | Session revocation, command scope, audit. |
| **Break-glass credential** | Broad emergency privilege. | Owner, vault, alerts, drills, post-use audit. |

### Eligible vs. Active

Someone with **PAM/PIM eligibility** can request GlobalAdmin activation without currently holding active admin rights. Reviews must capture:

- **Eligible access:** What can be activated and under what conditions.
- **Active access:** What is active at snapshot time.
- **Session/token access:** Issued credentials/sessions that may outlive activation expiry.

Inspecting only active roles misses **re-elevation risk**. Inspecting only eligibility misses active issued sessions.

### Resource Owner Decisions Cannot Bypass Security Guards

A resource owner may confirm an operator needs repair access, yet production admin may still require **Security approval, SoD, phishing-resistant MFA, JIT/JEA, and session monitoring**. An owner’s Retain click **cannot override those mandatory guards**.

## 15. Resource Review for Service Accounts and Workload Identities

Not every principal has an HR record. Buckets, databases, and repositories are routinely accessed by **service principals, bots, build agents, and workloads**.

### Workload Decision Model

~~~text
resource       = production/payments-repository
principal      = workload:payments-deployer
serviceOwner   = Payment Platform
environment    = production
grantedAction  = repository.write + deploy.update
approval       = service owner + platform owner per policy
credential     = workload federation / short-lived token
workloadState  = ACTIVE
~~~

Reviewers must answer:

1. Does the workload still serve the business with a valid service owner?
2. Do granted permissions exceed service purpose?
3. Does the principal match environment/tenant/trust sources?
4. Can access be scoped by repository, namespace, queue, API audience, and expiration?
5. Are there long-lived secrets/API keys, shared credentials, or ownerless tokens?
6. Upon decommissioning, are trusts, roles, tokens, and secrets revoked?
7. Did any departed team member know credentials or administer pipelines?

### Owner Departure Does Not Mean Immediate Service Deletion

When a bot’s human custodian leaves, the service may still be vital. Proper handling **transfers service ownership, reviews grants, rotates/revokes exposed credentials, narrows scopes**, and verifies health and access. Never delete production workloads without a decommissioning decision.

### Varying Representations of Service Accounts

A workload may be a SCIM User in one app, a cloud service principal elsewhere, or a Kubernetes service account. **Do not assume every machine identity uses SCIM User/Group schemas.** Ground reviews in the resource/platform IAM managing that principal and record its namespace.

## 16. Distinct Responsibilities of IdP, SSO, SCIM, PAM, and Resource Review

| Layer | How It Supports Review | What It Does Not Guarantee |
| --- | --- | --- |
| **HR / contract source** | JML status, manager, department, sponsor/endAt. | Actual entitlements across all applications. |
| **IAM / IGA** | Desired access, approvals, certifications, SoD, identities. | Target grant convergence. |
| **IdP / SSO** | Accounts, app assignments, Groups, authn context. | App-local roles, ACLs, or killed sessions. |
| **SCIM** | User/Group provisioning and partial observed membership. | Fully standardized resource rights or session/token revocation. |
| **RBAC/ABAC/PBAC** | Allow/deny rules by role, attribute, and context. | That every API PEP is wired accurately. |
| **PAM / PIM** | Admin eligibility, activations, sessions, credential controls. | Instant revocation of target roles or tokens. |
| **App / Resource Server** | ACLs, effective permissions, API enforcement. | HR/IGA desired access and approvals. |
| **Access review workflow** | Retain/revoke/modify decisions, evidence, remediation. | Access changing immediately when Revoke is clicked. |

### Distinguishing SSO State from Resource Permissions

An IdP-disabled User may still retain:

- App session cookies ignoring logout.
- Valid JWT access tokens checked offline by APIs.
- Personal access tokens (PATs), SSH keys, or standalone API keys.
- Local admin roles outside SCIM.

Resource reviews uncover these where connectors allow, never assuming **IdP disabled** proves effective access disappeared.

### SCIM Groups and Resource Ownership

A SCIM Group may map to a role or merely represent an org unit. Only when the target app has a verified **Group → permission mapping** can reviewers infer privileges from the Group. `members[].value` usually references **local SCIM User IDs**, not HR personIds or IAM identityIds.

## 17. Post-Revoke Decision: Eliminating Residual Resource Access

A `REVOKE` decision is a **business directive**. Proving revocation requires applying it to the right targets and verifying.

### Steps

1. **Revalidate:** Beneficiary and resource mapping remain accurate; lifecycle/policy/decision still valid.
2. **Select remediation paths:** Remove direct ACLs, Group memberships, role bindings, shared links, keys/trusts, or privilege eligibility.
3. **Avoid over-broad removal:** Never DELETE a shared Group just because one User became a Leaver.
4. **Handle concurrency:** Narrow PATCHes, versions/ETags, or guards where supported; never overwrite Groups from old snapshots.
5. **Readback:** GET full roles/ACLs/Groups and compare against desired state.
6. **Assess effective access:** While alternate paths, stale tokens/sessions, delegations, or Permit policies remain, do not report zero access.
7. **Audit:** Store request, decision, target response, observed state, and verification time.

### Scenario: Revoking One Path While Another Persists

~~~mermaid
flowchart LR
    U["Minh"] --> G["IdP FinanceReaders"]
    U --> A["Direct Export grant"]
    G --> R["ReportReader"]
    R --> D["FinanceReports"]
    A --> D
    X["Review: REVOKE report.export"] --> Y["Remove direct Export grant"]
    Y --> Z["Readback + test no export"]
    Z --> D
~~~

If the decision revokes only `report.export`, Minh keeping `report.read` via `FinanceReaders` may be **correct**. If revoking all access, remove read paths too. **Revoke scope must be stated precisely.**

### JWTs, Refresh Tokens, and App Sessions

- **Self-contained access tokens:** Embedded roles/permissions stay accepted until expiry unless revocation/authorization lookups apply.
- **Refresh tokens:** Revoke on Leavers or to stop new access tokens; revoking refresh tokens does not kill active access tokens.
- **App cookies/sessions:** Preserve local rights unless apps receive events or revalidate.
- **PATs/API keys:** Separate access paths that must be inventoried and revoked per target support.

**Clean ACL readback alone is not proof every session/token lost access.** Define **revocation boundaries** and residual measurement per resource type.

## 18. Handling Stale Data, Conflicts, and Mid-Campaign Errors

Between snapshot capture and reviewer action, Movers, Leavers, owner transfers, classification changes, or role-mapping edits can occur.

### Race Example

~~~text
2026-12-01:
    snapshot records Lan ACTIVE, role FinanceReader

2026-12-03:
    Mover transfers Lan to Support, revokes FinanceReader

2026-12-04:
    reviewer opens old snapshot, clicks RETAIN FinanceReader

Invalid:
    job re-provisions FinanceReader from stale Retain decision

Required:
    revalidate IAM lifecycle/sourceVersion,
    policy/current grants, and scope before any grant;
    stale decision must be superseded/re-reviewed.
~~~

### Illustrative State Taxonomy

| State | Meaning |
| --- | --- |
| **SNAPSHOT_READY** | Data collected completely per verified scope. |
| **SNAPSHOT_INCOMPLETE** | Missing sources, missing pages, unreadable Groups/ACLs. |
| **IDENTITY_UNRESOLVED** | Principal unlinked to a person or workload. |
| **OWNER_UNRESOLVED** | Valid reviewer/resource owner not identified. |
| **PENDING_REVIEW** | No signed decision from an authorized reviewer yet. |
| **RETAIN_APPROVED** | Access retained within confirmed scope and duration. |
| **REVOKE_REQUESTED** | Removal requested, target not yet verified. |
| **MODIFY_REQUESTED** | Reduction/change requested, awaiting execution. |
| **EXCEPTION_TRACKED** | Exception with owner, approval, and `endAt`. |
| **REMEDIATION_PARTIAL_FAILURE** | One or more access paths/targets did not converge. |
| **REVOKED_VERIFIED** | Verified in-scope rights removed per policy. |
| **SUPERSEDED** | Stale snapshot/review lacks current execution basis. |

These names are **not a standard enum**; they prevent collapsing unverified execution and decisions into one “DONE” state.

### Errors to Distinguish

| Error | What Not to Do | Resolution |
| --- | --- | --- |
| Timeout on GET ACL | Treat grant list as empty. | Mark snapshot incomplete; retry/backoff, keep trace. |
| 429 rate limit | Drop trailing pages. | Respect limits and finish collection before certifying. |
| Duplicate identity mapping | Revoke a randomly chosen User. | Investigate identities, tenants, and mapping sources. |
| 404 on a target resource | Assume all related resources deleted. | Verify `resourceRef`/tenant and error/permissions. |
| Unresponsive reviewer | Auto-Retain to meet KPIs. | Escalate/expire per policy; contain high-risk items. |
| SCIM PATCH timeout | Blindly repeat POST/PUT. | Read back and retry idempotently. |
| Out-of-band role/ACL edit | Immediately overwrite all changes. | Verify ownership, exceptions, approvals, transaction versions. |
| SoD conflict | Pick a second reviewer who is the same person’s admin alias. | Link identities and enforce reviewer independence. |
| Old `sourceVersion` | Re-grant post-Leaver. | Block stale jobs before write operations. |
| Cannot probe effective access | Mark VERIFIED from connector 200 alone. | Flag unverified, add compensating controls and owner. |

### Completeness Is a Prerequisite for Conclusions

If API permission limits yield only 80% of resource grants, you cannot conclude **all principals are valid**. You can review the observed slice with explicit bounds, yet must report coverage and leave uncollected sources **unverified**.

## 19. Pseudocode for Resource-Centric Review Workflow

Function names below are illustrative for design clarity, **not production APIs or code**.

### Collecting and Building the Review Table

~~~text
buildResourceReview(resourceRef, campaignPolicy):
    resource = resolveTrustedResource(resourceRef)
    if resource is ambiguous or nonexistent:
        return RESOURCE_RESOLUTION_BLOCKED

    owner = resolveCurrentResourceOwner(resource, campaignPolicy)
    if owner not verified or owner lacks review authority:
        return OWNER_UNRESOLVED

    sources = findRequiredAccessSources(resource, campaignPolicy.scope)
    collection = collectAllPagesAndAccessPaths(sources, resource)

    if collection.hasMissingSource
       or collection.hasPageGap
       or collection.hasUnverifiedScope:
        recordCollectionFailure(resource, collection)
        return SNAPSHOT_INCOMPLETE

    normalized = []
    for rawGrant in collection.grants:
        principal = resolvePrincipalWithNamespace(rawGrant.subjectRef)
        path = resolveDirectAndInheritedPath(rawGrant, resource)
        actions = translateTargetRoleToActions(rawGrant, resource)

        if principal is ambiguous or path is unverifiable:
            markForInvestigation(rawGrant)
            continue

        normalized.add({
            principalId: principal.stableId,
            localPrincipalId: rawGrant.localId,
            accessPath: path,
            actions: actions,
            sourceVersion: rawGrant.version,
            observedAt: rawGrant.observedAt
        })

    return createVersionedReviewSnapshot(
        resource, owner, normalized, collection.completenessEvidence
    )
~~~

### Recording Reviewer Decisions

~~~text
decideResourceReview(itemId, actorAuthn, decision, justification):
    actor = validateTrustedAuthentication(actorAuthn)
    item = loadReviewItemWithVersion(itemId)

    if item is not PENDING_REVIEW:
        return CONFLICT_OR_PRIOR_RESULT
    if not actor.canReview(item.resource, item.risk, item.tenant):
        return DENY
    if violatesSoD(actor, item.subject, item):
        return DENY
    if item.snapshotVersion != currentApplicableSnapshotVersion:
        return REVALIDATION_REQUIRED

    subject = loadCurrentLifecycleOrWorkloadState(item.subject)
    resource = loadCurrentResourceAttributes(item.resource)
    if stateOrAuthorityCannotBeVerified:
        return INVESTIGATE

    if decision == RETAIN and subject is not eligible:
        return DENY
    if decision == RETAIN and not policyAllows(item.accessPath):
        return DENY

    saveDecisionAtomically(
        item.id, item.version, actor.identityId,
        decision, justification, policyVersion
    )

    if decision in [REVOKE, MODIFY]:
        enqueueScopedRemediation(item)
    return DECISION_RECORDED
~~~

### Executing and Verifying Remediation

~~~text
remediateReviewDecision(task):
    current = loadLatestJmlPolicyAndReviewState(task.subject, task.resource)
    if task.isStaleComparedTo(current):
        return SUPERSEDED_WITHOUT_GRANT

    if task.decision == RETAIN:
        return RECORD_ONLY_NO_NEW_GRANT

    if task.decision == REVOKE:
        targetPaths = findExactAccessPathsForRevocation(task)
        if mappingOrOwnershipUncertain(targetPaths):
            return INVESTIGATE

        for path in targetPaths:
            revokeIdempotentlyWithVersionCheck(path)

        observed = readBackAllRequiredPaths(task.subject, task.resource)
        effective = verifyEffectiveAccessWhereSupported(
            task.subject, task.resource, task.decision.scope
        )
        recordEvidence(task, observed, effective)
        return VERIFIED if requiredChecksPass else PARTIAL_FAILURE

    if task.decision == MODIFY:
        ensureNoPrivilegeExpansionWithoutApproval()
        return updateNarrowScopeAndVerify(task)
~~~

**A Retain decision must never automatically re-grant access** if target rights were validly revoked by Leaver/Mover post-snapshot. Review certifies point-in-time need; new grants require **current approvals and policies**.

## 20. Auditing, Evidence, and Explainability

A resource review campaign must explain not just **who clicked Retain/Revoke**, but **against which data, why, and with what real outcome**.

### Useful Audit Fields

| Field | Purpose |
| --- | --- |
| campaignId / reviewItemId / snapshotId | Links campaign, row, and data evidence. |
| resourceRef / tenant / classification | Identifies exposed resource. |
| principalRef / IAM identityId / workloadId | Identifies subject and namespace mapping. |
| accessPath IDs / actions | Identifies certified grant path. |
| owner/reviewer identity and authority | Accountability, SoD, and delegation. |
| decision/reason/decisionAt | Keep/Revoke/Modify and rationale. |
| source systems/versions/observedAt | Reconstructs data state at review time. |
| HR JML sourceVersion/effectiveAt | Explains personnel changes and grant limits. |
| policy/approval/exception references | Substantiates grant retention. |
| remediation operation/status | Tracks changes dispatched to targets. |
| verifiedAt / effective-access result | Proves live access converged. |
| correlationId/owner/error code | Supports troubleshooting and retries. |

### Event Example

~~~json
{
  "eventType": "RESOURCE_ACCESS_REVIEW_DECISION",
  "campaignId": "FINANCE_REPORTS_Q4",
  "reviewItemId": "item-044",
  "snapshotId": "snap-finance-20261201",
  "resourceRef": "FinancePlatform:tenant-b:finance-reports-prod",
  "subjectRef": "IAM:ID-MINH-88",
  "accessPathRef": "app-direct-role:ReportExporter",
  "action": "report.export",
  "reviewerIdentityId": "IAM:ID-DATA-OWNER-51",
  "reviewerAuthority": "FINANCE_DATA_OWNER_TENANT_B",
  "decision": "REVOKE",
  "reasonCode": "MOVER_ROLE_NO_LONGER_REQUIRED",
  "jmlSourceVersion": 72,
  "policyVersion": "finance-access-v12",
  "decisionAt": "2026-12-02T09:15:00+07:00",
  "remediation": "REVOKED_VERIFIED",
  "verifiedAt": "2026-12-02T09:16:05+07:00",
  "correlationId": "review-q4-item-044"
}
~~~

This is an **illustrative audit schema**, not a SCIM/OIDC standard. Never store passwords, raw tokens, secrets, private keys, cookies, or unnecessary sensitive records. Record both **actor and beneficiary** accurately; for service accounts, record the service owner without conflating the service identity with the human owner.

### Evidence Quality

| Evidence Level | Example | Limitation |
| --- | --- | --- |
| **Reviewer decision only** | Owner clicks Revoke. | Unknown whether connector executed. |
| **Connector acknowledgment** | API returns 200/204. | Target state/roles may lag (eventual consistency). |
| **Target configuration readback** | GET API shows grant absent. | Does not prove sessions/tokens or other paths died. |
| **Effective access verification** | Controlled probe shows action Denied. | Limited to tested scope; avoid claiming untested paths. |
| **Continuous monitoring/reconciliation** | Detects subsequent re-grants and drift. | Does not replace point-in-time verification proof. |

Not every system supports side-effect-free effective access testing. For delete or payment operations, use **test environments, policy simulation, trustworthy dry-runs, or non-destructive checks**, stating evidence boundaries clearly.

## 21. Metrics for Measuring Resource Review Quality

| Metric | Interpretation |
| --- | --- |
| **Resource coverage** | Share of in-scope resources with complete required snapshots. |
| **Access-path coverage** | How many direct/inherited/service/privileged/share paths were observed. |
| **Reviewer resolution rate** | Share of resources with valid reviewers rather than orphaned owners. |
| **Decision completion rate** | Share of review items with valid decisions before deadline. |
| **Revoke/Modify rate** | Share of grants narrowed or revoked after review. |
| **Remediation verification rate** | How many required changes were verified at targets. |
| **Residual access rate** | Rights remaining usable past required revocation time. |
| **Orphan principal count** | Subjects unmapped to human or workload owners. |
| **Cross-tenant/sensitive access anomalies** | Access crossing isolation boundaries or classifications. |
| **Privileged standing grant count** | Exploitable standing privileged grants remaining. |
| **Exception expiry violations** | Exceptions active past `endAt`. |
| **Stale snapshot decisions** | Decisions signed on insufficiently fresh data. |
| **Provisioning drift after review** | Access re-granted against reviewer intent. |
| **Time to verified revocation** | From decision/required time to verified target loss. |
| **Unverifiable target count** | Systems unable to provide effective-access evidence. |

Example: A campaign has 1,000 items; 980 have decisions, yet only 60 of 100 Revoke orders passed readback. Here **decision completion = 98%**, whereas **verified revocation = 60%**—you cannot claim “98% of access is safely resolved.”

### Misleading Conclusions from Metrics

- **High Retain rate** does not prove all access is needed; it may reflect rubber-stamping.
- **High Revoke rate** does not prove security if tokens/sessions survive.
- **Zero orphan users** may be false if identity mapping dropped unresolved API results.
- **100% access-path coverage** holds value only if source catalogs and connector capabilities are verified.

## 22. Resource-Centric Access Review Test Matrix

Testing covers **collection, identity resolution, reviewer authority, decisions, remediation, effective access, JML, and concurrency errors**.

| ID | Scenario | Expected Outcome |
| --- | --- | --- |
| RAR-01 | Resource has direct grants, Groups, and inherited roles. | Snapshot captures all declared in-scope access paths. |
| RAR-02 | User has two paths to `report.read`. | Removing one grant preserves the second path. |
| RAR-03 | Nested Group has cycles or unsupported target nesting. | No infinite loops; flags limitation without false inferences. |
| RAR-04 | Identities in SaaS and HR share duplicate emails. | No false merging; stable mapping used. |
| RAR-05 | Same-named resources across two tenants. | Reviewed separately by exact resource identity. |
| RAR-06 | Paginated ACL API fails on final page. | `SNAPSHOT_INCOMPLETE`; no full-coverage certification. |
| RAR-07 | GET grants returns 403 due to missing connector rights. | Do not treat as empty; open source investigation. |
| RAR-08 | Resource owner became Leaver. | Tasks not routed to old owner; valid reassignment. |
| RAR-09 | Reviewer self-certifies own GlobalAdmin. | Blocked by SoD when independent reviewer required. |
| RAR-10 | One person uses secondary account as second reviewer. | Not counted as two independent reviewers. |
| RAR-11 | Reviewer Retains unapproved or cross-tenant access. | Not treated as valid grant; policy guards still enforce. |
| RAR-12 | Reviewer selects Modify `report.export` → `report.read`. | Scoped downgrade applied without unapproved expansion. |
| RAR-13 | Reviewer Revokes direct ACL while inherited role persists. | Reports residual access; not marked full revoke. |
| RAR-14 | Leaver holds old app session/JWT. | Check revocation boundary and residual access. |
| RAR-15 | Pre-provisioned Joiner prior to start date. | No business access before `startAt`. |
| RAR-16 | Mover changed department post-snapshot. | Stale Retain does not re-grant obsolete rights. |
| RAR-17 | Old Joiner retry arrives post-Leaver. | Does not resurrect access path. |
| RAR-18 | Service principal owner departed. | Hand over service owner, rotate/narrow scope as needed. |
| RAR-19 | Staging workload holds production rights. | Detected and denied/revoked per trust policy. |
| RAR-20 | Privileged role can edit own policy. | Indirect escalation path reviewed, not just direct read. |
| RAR-21 | JIT eligibility revoked while admin session stays open. | Do not mark full verified if policy requires killing session. |
| RAR-22 | Unexpired public sharing link. | Review surfaces link scope and reachability. |
| RAR-23 | Resource classification upgraded. | Triggers risk/guard-based re-review. |
| RAR-24 | Reviewer silent past SLA. | Escalate/expire; never auto-Retain. |
| RAR-25 | SCIM PATCH times out after removing member. | Read back, retry idempotently, never wipe whole Group. |
| RAR-26 | Two workers edit ACL concurrently. | Version guard/recompute prevents overwriting newer state. |
| RAR-27 | App removes role yet accepts token. | Session/token residue detected. |
| RAR-28 | API returns 403 yet writes data. | Test FAILS due to unauthorized side effect. |
| RAR-29 | Reviewer creates Exception without `endAt`. | Rejected under time-bound exception policy. |
| RAR-30 | Evidence consists only of connector 200/204. | State is provisioning acknowledged, not verified effective. |

### Given–When–Then

~~~gherkin
Feature: Resource-centric access reviews track real access paths

  Scenario: A mover loses obsolete direct access
    Given resource finance-reports-prod has a direct export grant for Minh
    And Minh moved to Support and no longer needs Finance export
    When the authorized data owner selects Revoke
    Then the direct export grant is removed from the target
    And any other export access paths are evaluated
    And verified access reflects the approved scope

  Scenario: Leaver cannot regain access from a stale review decision
    Given the review snapshot was taken before a Leaver event
    And a reviewer selected Retain on the old snapshot
    When the provisioning worker processes the decision after Leaver
    Then no new grant is issued
    And the decision is superseded or re-evaluated under current policy

  Scenario: An incomplete snapshot cannot be certified as complete
    Given the resource ACL API returns only the first results page
    When the campaign collects resource entitlements
    Then the snapshot is marked incomplete
    And no complete-coverage certification is produced

  Scenario: A service principal is reviewed with its own owner
    Given a production workload has a scoped repository write role
    And its original human owner left the organization
    When the review is routed
    Then the current service owner is resolved from a trusted registry
    And access is assessed by workload purpose and environment
    And unrelated production service operation is not deleted blindly
~~~

### Tests Must Verify Real Effects

For READ/EXPORT actions, verify no unauthorized data returns. For WRITE/DELETE/APPROVE, verify zero side effects. For admin or service principals, inspect grants/trusts and sessions per policy. Avoid destructive actions in production just to prove Deny; use test environments or approved simulations.

## 23. Common Mistakes

1. **Treating IdP User lists as the full access set.** Misses local accounts, service principals, resource ACLs, and direct grants.
2. **Omitting resource ID + tenant.** Same-named buckets/files collide.
3. **Assuming existing holders still need access.** Reduces review to rubber-stamped Retain clicks.
4. **Ignoring nested Groups, role inheritance, and delegations.** Underestimates effective access.
5. **Using email as the sole identity key.** Aliases and recycled emails cause wrong-person revocations.
6. **Assigning managers to review every resource.** Managers often lack data ownership or authority.
7. **Letting owners self-certify own privileges against SoD.** Compromises independence.
8. **Auto-Retaining on reviewer silence or overdue tasks.** Leaves unjustified access intact.
9. **Using stale snapshots to issue grants post-Leaver/Mover.** Resurrects revoked rights.
10. **Equating SCIM/API success with revoked access.** App sessions/tokens, direct grants, or policies may persist.
11. **Deleting an entire Group because one member lost justification.** Breaks valid access for other members.
12. **Skipping workload/service identities.** Bots hold ownerless production credentials.
13. **Ignoring admins’ ability to edit policies.** Misses indirect escalation paths.
14. **Turning API errors into empty lists.** Falsely reports zero access.
15. **Failing to bind decisions to snapshot/policy versions.** Prevents reconstructing why access stayed or left.
16. **Closing campaigns while remediations still fail.** Completion metrics mask live exposure.

## 24. Practical Scenarios

### Scenario A — Same Person, Two Read Paths

**Context:** Lan holds Group `FinanceReaders` and a direct share on the same report. The resource owner removes Lan from the Group due to a project transfer, yet the direct share stays.

**Question:** Can we conclude Lan lost read access?

**Hint:** No. Check direct shares, inherited access, and policies. If all `report.read` must cease, remove **all applicable access paths**, read back, and verify effective permissions.

### Scenario B — Resource Owner Became a Leaver

**Context:** The `FinanceReports` bucket owner resigned. The campaign emailed the former owner and went overdue.

**Question:** Should everything auto-Retain to close the campaign?

**Hint:** No. Resolve the current owner from the resource registry, assign a new authorized reviewer, check SoD, and escalate. Mark `OWNER_UNRESOLVED` if unverified.

### Scenario C — User’s Role Changed

**Context:** Snapshot on 01/12 shows Minh ACTIVE in Finance. On 03/12 Minh moves to Support. On 05/12 a reviewer clicks Retain export on old data.

**Question:** Should export access be re-provisioned?

**Hint:** No. Revalidate live lifecycle, policy, grants, and `sourceVersion`; supersede or re-review stale-snapshot decisions.

### Scenario D — Workload Owner Resigned

**Context:** Service account `report-worker` writes to a production bucket. Its creator left, yet the bot keeps running normally.

**Question:** How should resource review respond?

**Hint:** Verify the service identity in the registry, assign a new owner, assess purpose/scope, and rotate credentials known to the former owner; do not blindly delete running workloads prior to decommissioning.

### Scenario E — Group Admin with Indirect Access

**Context:** An account lacks `BucketReader` yet can edit cloud bucket policies, enabling self-granted read access.

**Question:** Does this account lack privileged access to the resource?

**Hint:** No. Review policy-editing permissions, delegations/trusts, and self-escalation paths even without direct read grants.

### Scenario F — SCIM Shows Removed While Session Survives

**Context:** A Leaver is removed from a SaaS Group via SCIM, yet a local app session still exports data.

**Question:** Can we set `REVOKED_VERIFIED`?

**Hint:** Not where blocking export is required. Apply session/token revocation or resource authorization lookups, measure residual access, and track until converged.

### Scenario G — API Returns Only Page One

**Context:** `/Groups` or the ACL API has 3 pages, yet the connector reads only page 1 and presents 20 users while missing 80.

**Question:** Where is the review conclusion flawed?

**Hint:** Incomplete snapshot. Do not claim 100% coverage; fix pagination, quotas/retries, and completeness proof before certifying.

### Scenario H — Export Permission Used Frequently

**Context:** Minh exports reports daily, yet current policy limits Minh to read-only post-Mover.

**Question:** Does recent `LastUsedAt` justify Retain?

**Hint:** No. Heavy use can signal legitimate need or abuse; rely on approvals, roles, SoD, classification, and live policy.

### Scenario I — Exception Lacking an Expiration Date

**Context:** A resource owner wants to keep a vendor’s sharing link “in case support is needed again,” though the contract ended.

**Question:** What is the right action?

**Hint:** Never Retain indefinitely on hypothetical need. Revoke per policy, or issue a time-bound exception with sponsor, scope, valid contract/approval, and `endAt` if genuine need exists.

### Scenario J — One Person, Multiple Accounts

**Context:** Lan holds a normal account, an admin account, and a local SaaS account—three different usernames accessing the resource.

**Question:** How should resource review display and handle them?

**Hint:** Correlate local IDs to one canonical IAM identity with evidence, while preserving **distinct access paths and principals** for revocation. Never treat the three accounts as three independent people for SoD.

### Scenario K — Revoke Decision Re-Added Automatically

**Context:** The resource owner revokes `ReportExporter`, yet a job reading an old approval keeps re-adding it.

**Question:** Where is the defect?

**Hint:** Conflicting desired state and grant sources. Inspect grant ownership, approvals/policies, `sourceVersion`, and reconciliation; stale jobs must not re-grant against newer decisions.

## 25. Self-Check Questions

**1. How does resource-centric review differ from user-centric review?**

Resource-centric review starts from the resource and asks **which principals and access paths hold rights on this resource**; user-centric starts from a person and inspects their rights across systems.

**2. Why can inspecting only SCIM `Group.members` miss permissions?**

Because apps may hold direct grants, local roles, ACLs, trusts, sharing links, and sessions/tokens not fully represented via SCIM Groups.

**3. How do direct access and inherited access differ?**

Direct is assigned straight to the principal; inherited flows via Groups, roles, parent resources, or trusts/policies. One User can hold both.

**4. What components belong in a resource identity?**

At least a trusted namespace spanning **system, tenant, resource type, and resource ID**, plus environment; a standalone display name is insufficient.

**5. Who should review a sensitive financial report?**

An authorized data/resource owner, potentially paired with managers or independent Security per policy; never default to every User’s line manager as sole approver.

**6. Does clicking Retain prove current access is valid for every resource/action?**

No. Decisions hold specific scope, timeframe, and basis; runtime authorization must still evaluate policies.

**7. Why must API errors or missing pages never be treated as an empty grant set?**

Because **unknown/incomplete** differs from **verified empty**; false conclusions hide residual access.

**8. Post-Mover, can a Retain decision on an old snapshot re-grant obsolete rights?**

No. Before granting, revalidate lifecycle, `sourceVersion`, policy, and review version; supersede or re-review if stale.

**9. Why must Leavers never wait for periodic reviews?**

Because offboarding requires revocation at effective time/SLA; reviews verify and catch drift rather than replacing access termination.

**10. Why include service principals in review campaigns?**

Because machines read/write resources or administer production without HR user records; they need service owners, trusts, scopes, and dedicated lifecycles.

**11. Are JIT-eligible admin rights worth reviewing if currently inactive?**

Yes. Eligibility enables future privilege activation; review activation conditions, roles, scopes, and active sessions.

**12. Does SCIM PATCH 204 prove access was revoked across all sessions?**

No. Read back roles/Groups and verify tokens/sessions or runtime authorization per risk.

**13. If a reviewer wants to drop export yet keep read, which decision applies?**

MODIFY/REDUCE within scope, then verify `report.export` is gone and valid `report.read` works.

**14. Why are reviewer completion rate and verified remediation two distinct KPIs?**

Because recording a decision does not prove connectors changed targets; separate governance completion from converged target access.

**15. Does a User lacking `BucketReader` yet able to edit bucket policies count as non-privileged?**

No. They hold an **indirect escalation path** to self-grant access; review that capability.

**16. What information does a valid Exception require?**

Subject, action, resource, tenant, rationale, approver/owner, start/end dates, security conditions, and audit evidence.

**17. When two accounts belong to one user, what should reviewers do?**

Link via stable IAM identity with proof, evaluate SoD across the real person, while keeping each local account/access path distinct for complete revocation.

**18. Can resource review guarantee zero residual access without an effective-access API?**

No. Disclose source and verification limits, tracking unverified/exception states with owners instead of falsely claiming zero access.

## Key Takeaways

- **Resource-centric access review** starts from **the resource** and inspects **all principals, grants, access paths, and usable rights**, not merely one User/Group list.
- **Direct ACLs, nested Groups, role inheritance, resource policies, trusts, sharing links, privileged access, and workload identities** all create access; map identities/resources using trusted IDs and namespaces.
- **Reviewers must hold authority over the exact resource**, respecting SoD, ownership, freshness, and policy. **Retain, Revoke, Modify, Investigate, Exception** must carry explicit scope and evidence.
- **Joiners** must avoid premature activation; **Movers** must review both old and new rights; **Leavers** must revoke per lifecycle **without waiting** for periodic campaigns; stale jobs/snapshots must never resurrect access.
- **IdP/SSO, SCIM, RBAC/ABAC/PBAC, PAM, and Resource Servers** govern distinct layers. **Approved/reviewed does not equal provisioned or effective access changed**.
- **Desired–observed–effective access**, complete snapshots, `sourceVersion/effectiveAt`, idempotent remediation, readback, safe probing, and auditing are the foundation for proving policy alignment.
- **Never equate missing data with zero access, timeouts with Retain, or successful API calls with verified revocation.** Mark VERIFIED only within genuinely checked scopes to eliminate residual access across the IAM lifecycle.
