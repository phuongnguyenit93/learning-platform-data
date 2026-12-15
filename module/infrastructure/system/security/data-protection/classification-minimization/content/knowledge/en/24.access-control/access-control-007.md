# Privileged access review

## 1. Opening scenario: accounts not named “admin” still hold privileged access

An online learning platform operates multiple services: Spring Boot, PostgreSQL, object storage, a logging system, CI/CD, and a Kubernetes cluster. The `learner_profiles` table holds emails and contact info; `assessment_results` holds learner grades; `verification_documents` stores verification documents; `support_tickets` has free-text content that can be sensitive.

The security team conducts a review and finds:

- Support staff were added to `support-operators`; that group is in turn a member of `platform-maintainers`, which can download production data snapshots.
- A developer changed teams, yet their cloud account can still assume a role allowing database exports.
- The `reporting-job` account only needs aggregated reports, yet the job’s secret has permission to read all records and write to an external bucket.
- The `readonly-auditor` role looks read-only, yet can access backups containing data deleted at the source.
- The `break-glass-admin` account is valid for incidents, yet has remained logged in long-term with no recent review.
- A CI token stored in the automation system still has permission to modify IAM policies even though the pipeline is retired.

Searching only for usernames containing `admin` will **miss many privileged paths**. Counting members in a group also fails to prove who can **read, export, copy, modify, delete, or grant permissions** on sensitive data.

**Privileged access review** is the activity of identifying, evaluating, confirming, and remediating permissions capable of high impact on systems, data assets, or protective controls, based on **actual effective permissions, business purpose, scope, duration, and accountability**. The outcome is not just approving or revoking a role; it also requires checking indirect grant paths, credentials, active sessions, copies, and post-change verification evidence.

In the `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION` module, the **Privileged access review** lesson belongs to the **Access control** chapter. It focuses on linking privileges with **inventory, sensitivity labels, processing purposes, minimal sharing, masking, retention/deletion, and protecting logs, backups, and test data** across the entire data lifecycle.

### Learning objectives

After this lesson, learners can:

1. Distinguish **privileged access**, regular access, privileged identities, effective permissions, and the ability to **escalate or delegate** privileges.
2. Inventory direct/indirect permissions across identities, groups, service accounts, roles, trust policies, resource policies, and tokens.
3. Bind permissions to **data classifications, purposes, actors, actions, row/field scope, destinations, and durations**.
4. Design reviews with **owners, appropriately independent reviewers, evidence, decisions, expirations, remediation, and verification**.
5. Apply **least privilege, separation of duties (SoD), just-in-time (JIT), just-enough administration (JEA), PAM/PIM, and break-glass** appropriately in context.
6. Review privileges of **human and non-human identities** across cloud IAM, databases, Kubernetes, CI/CD, SaaS, and applications.
7. Handle job changes, ownerless accounts, dormant privileges, emergency access, and over-broad grant incidents.
8. Write SQL/Java/YAML examples, positive and negative access test suites, and verification checklists.

## 2. How does privileged access differ from regular access?

### 2.1. Privilege is defined by **capability and impact**

Access is privileged when it enables operations with significant impact on **confidentiality, integrity, availability, or protective controls**, such as:

- Bulk reading/downloading personal data or sensitive records.
- Creating backups/snapshots/exports or assigning public sharing paths.
- Modifying/deleting grades, audit history, retention data, or evidence.
- Altering IAM/ACLs, role assignments, trust relationships, or security controls.
- Reading secrets, private keys, access tokens, or credentials.
- Deploying code to production or altering pipelines, images, or policies.
- Disabling logging, anti-abuse controls, or defensive configurations.
- Impersonating users/services, assuming roles, or minting new credentials.
- Restoring data from backups, including data deleted under policy.

Someone without an “administrator” role can still possess privileged rights. Conversely, a role named `admin` inside a synthetic sandbox is not automatically as dangerous as production control permissions.

### 2.2. Read permission can also be privileged

A `READ_ONLY` role on a database holding `learners`, `grades`, and `verification_documents` can cause major impact if it allows downloading all data. “No UPDATE” only lowers modification risk; it **does not address data exposure risk**.

Evaluate further:

| Privilege | Typical risk | Review question |
| --- | --- | --- |
| `SELECT` personal data | Concentrating/collecting outside purpose | Which tables, columns, and rows are needed? |
| `EXPORT` or backup read | Creating copies outside primary system | Files, destinations, TTL, logs, and permissions? |
| `UPDATE` grades | Altering result integrity | Who may edit and who approves? |
| `DELETE` records | Losing data/evidence or breaking retention duties | Are policies, holds, and audits enforced? |
| `GRANT` roles | Opening access for others, including oneself | Is separation of duties enforced? |
| `IMPERSONATE` | Acting under another identity | Scope, ticket, and attribution to real actor? |
| `READ_SECRET` | Can lead to accessing other systems | Which service owns it, and what is scope/rotation? |
| `MANAGE_LOGGING` | Hiding actions or altering evidence | Independent reviewer and separated audit store? |

### 2.3. Roles differ from effective permissions

| Concept | Meaning |
| --- | --- |
| **Identity/principal** | Human, workload, service, or system that can be granted access |
| **Role/group** | Set of identities or permissions, depending on platform |
| **Entitlement** | Specific permission on a resource/action |
| **Direct grant** | Permission assigned directly |
| **Inherited grant** | Permission gained from groups, parent scopes, or inheritance |
| **Assumable/delegated privilege** | Permission activatable via trust/delegation |
| **Effective permission** | Actual rights after evaluating multiple policies, denies, conditions, and context |
| **Active session/token** | Credential or session currently permitting actions |
| **Privileged capability** | Sensitive ability, including escalation or policy edits |

A review looking only at role assignments without evaluating **effective paths** can miss chained assumed roles, external resource policies, nested groups, or token-minting privileges.

### 2.4. Review “who can do what where” instead of “who is admin”

Example question:

> “Which principals—including services and CI runners—can read all grades in production or generate exports from that source, via direct or indirect permission paths, for what duration, and for what purpose?”

This question can uncover permissions across databases, object storage, backups, roles, network paths, secret managers, and export pipelines—far broader than one role name.

## 3. Connecting privileged access review with data minimization

### 3.1. Least privilege is not just hiding UI menus

A reviewer must verify permissions by:

- **Subject:** user, service principal, workload, vendor, or third party.
- **Purpose:** operations, support, grading, incident investigation, statistics, maintenance.
- **Action:** read, mutate, export, share, delete, grant, restore, impersonate.
- **Resource:** dataset, table, bucket, cluster, project, environment, backup, dashboard.
- **Rows/fields:** tenant, course, learner ownership, column labels.
- **Destination:** where data can go, such as export buckets, dashboards, partners.
- **Context:** timestamp, ticket, approval, device, network, session.
- **Duration:** permanent, time-bound, session-bound, or JIT.

Putting everything behind an `isAdmin` boolean while ignoring purpose, scope, and derived data is insufficient.

### 3.2. Broad read rights can break data minimization

A reporting job only needs `course_id`, `completed`, and `learner_ref` to count completions. If its service credential can read `email`, `phone`, `identity_document_ref`, and `support_notes`:

1. Current queries may pick few columns, yet **excess access capability still exists**.
2. A bug, query change, or credential leak can expose all data.
3. Incident debugging might run `SELECT *` and copy raw records.
4. Data exports or backups can exceed purpose scope.

Reviews must align **source IAM/DB grants** with **purpose–field contracts**, not merely inspect API DTOs.

### 3.3. Data classification prioritizes review focus

| Reference label | Example data | Review focus |
| --- | --- | --- |
| `PUBLIC` | Approved course catalog | Integrity, publish/modify rights, and state changes |
| `INTERNAL` | Operations, internal configs | Avoid broad unneeded access |
| `CONFIDENTIAL` | Grades, contacts, ticket contents | Read/export by purpose, tenant, fields, and duration |
| `RESTRICTED` | Secrets, sensitive verification files, signing keys | JIT, SoD, strong auth, audit, and copy limits |
| `UNKNOWN/UNVERIFIED` | Uninventoried datasets | Never grant special rights assuming safety |

The taxonomy is illustrative; organizations must apply real labels/policies. Masked data can still carry linkable values; permission to view a masked table does not grant permission to view raw data.

### 3.4. Privileged access and retention/deletion

`DELETE` or `RESTORE_BACKUP` rights impact retention/deletion obligations. Reviewers must check:

- Who can create retention exceptions or skip retention jobs?
- Who can delete data under a hold?
- Who can restore backups containing deleted records?
- Who can alter `expires_at`, `retention_policy_ref`, or `legal_hold`?
- Who can access logs/audits or disable auditing?

**The ability to alter retention conditions is itself a privilege requiring review**, not just reading payloads.

## 4. Review scope: humans, machines, and indirect paths

### 4.1. Human identities

- Platform/SRE, DBA, security, support, and data engineering staff.
- People authorized to publish content, alter academic results, or access records.
- Contractors, partners, temporary workers, or external guest accounts.
- Staff on leave/changing roles, dormant accounts, or departed owners.
- Emergency/break-glass accounts.

Never assume one person has only one identity: they may have a personal account, cloud role, admin account, VPN identity, and separate database principal.

### 4.2. Non-human identities

- Service accounts, Kubernetes workloads, and CI/CD bots.
- Application credentials, OAuth clients, API keys.
- Cloud workload identities able to assume roles.
- Batch ETL, job schedulers, backup agents, data syncs.
- Monitoring/security scanners, RPA, and integration users.
- Secret manager readers, deploy keys, automation tokens.

A bot does not resign like a human, yet still **has an owner, purpose, and lifecycle**. When an application retires, credentials must not keep indefinite rights.

### 4.3. Indirect paths and shadow admins

Example:

```mermaid
flowchart LR
    D["Developer account"]
    G["Nested IAM group"]
    CI["CI pipeline editing"]
    ROLE["Production deploy role"]
    APP["Runtime service account"]
    DB[("Sensitive DB")]
    B[("Backup objects")]
    D --> G --> ROLE
    D --> CI --> ROLE
    ROLE --> APP
    APP --> DB
    ROLE --> B
```

A developer might not belong to `DB_ADMIN`, yet permission to edit pipelines or role trusts allows changing code or assuming high-privilege identities. Reviews must catch **privilege creation or escalation paths**, not only direct grants.

### 4.4. Sources of permissions

| Source | Examples | Practical review |
| --- | --- | --- |
| Identity provider | Users, groups, nested groups, SSO | Memberships, group owners, guests, deprovisioning |
| Cloud IAM | Roles/policies/trusts/resource policies | Assume paths, denies, scope, cross-account access |
| Databases | Grants, roles, owners, superusers | Tables/schemas, inheritance, RLS bypasses, exports |
| Kubernetes | Roles/ClusterRoles, bindings, service accounts | Namespace vs. cluster scope, secret reads, impersonation |
| CI/CD | Tokens, runners, deploy identities, protected envs | Who can edit pipelines, inject secrets, deploy |
| Secret managers | Read/rotate/write keys | What downstream capabilities does the secret unlock? |
| SaaS admins | Workspace owners, exports, retention controls | Guests, bulk exports, eDiscovery, audits |
| Object storage | Bucket/object policies, signed URLs | Public access, list/read/write, versions/backups |
| Applications | Custom roles, admin endpoints, feature flags | Server-side actor/action/tenant/field checks |
| PAM/PIM | Eligible/active assignments, approvals | Activations, expiries, sessions, and audits |

No single IAM platform captures the entire privilege surface. **Inventorying and reconciling sources** is part of the review, rather than assuming “pulling the IdP list is enough.”

## 5. Understanding effective access properly

### 5.1. UI-visible roles are insufficient

A role may:

- Be granted through multiple groups.
- Be constrained by policy conditions, denies, or scopes.
- Activate only upon approval/JIT.
- Delegate to another role.
- Grant resource access via dedicated resource policies.
- Remain usable by existing tokens even after base rights changed.
- Be affected by resource ownership or administrative bypasses.

Thus `roles = ["viewer"]` or `roles = ["admin"]` is only **input data**, not full effective permissions.

### 5.2. Conditional access model

For a request:

```text
principal P
  + identity / group / role / trust / active grants
  + action A
  + resource R (tenant, dataset, field, environment)
  + context C (purpose, ticket, time, session, device)
  + explicit denies and policy boundaries
  = effective authorization decision
```

Evaluation precedence for allows/denies, permission boundaries, session policies, or resource policies **depends on the platform**. Never treat a simple union of permissions as the universal execution model across all clouds, Kubernetes, and databases.

### 5.3. Effective privilege can mean taking over another identity

For instance, an actor cannot read `verification_documents` directly, yet can:

1. Edit a secret used by a service with read access.
2. Run a job under that service account.
3. Create a database snapshot and download it via a bucket.

Result: the actor has a **path to read the data**, even without their name in direct DB ACLs. This is a privilege escalation / indirect access risk that belongs in reviews.

### 5.4. Reviewing via permission graphs

```mermaid
flowchart TD
    A["Principal human/service"]
    G["Group / team"]
    R["Role / resource policy"]
    T["Assume/delegate/impersonate"]
    P["Effective capability"]
    D[("Sensitive data / system")]
    A --> G --> R --> P --> D
    A --> T --> P
    A --> R
```

Tools can compute reachability in graphs to assist reviews, yet execution conditions (denies, MFA, session policies, time, environments) must still be evaluated. **Finding a theoretical path does not mean it works in every context**, and finding no path does not guarantee none exists outside the inventory.

### 5.5. Avoid granting broad rights just to read review logs

Compliance teams may need to see **who holds what rights and how reviews occurred** without accessing all emails, grades, records, or raw secrets. A review data product with opaque refs, roles, scopes, decisions, and evidence suffices for many audit tasks.

## 6. Designing a privileged access review campaign

### 6.1. When is a review needed?

- **Periodic:** scheduled per organizational risk and policy.
- **Joiner/mover/leaver:** onboarding, team transfers, contract ends.
- **On-demand:** before/after privilege elevation, adding services, changing production scope.
- **Triggered:** new roles discovered, dormant accounts, public exposure, secret leaks, policy drift.
- **Post-incident:** reviewing privilege validity, credentials, and escalation root causes.
- **Before sensitive operations:** migrations/backups/restores, re-grading, editing retention.

Never assume a “30/90-day” cycle is a universal legal rule; **cadence follows impact and obligations**, while high-risk changes may require immediate review rather than waiting for the next cycle.

### 6.2. End-to-end phases

```mermaid
flowchart TD
    A["Define scope, labels, critical actions"]
    B["Enumerate human and non-human principals"]
    C["Resolve effective grants, trust and escalation paths"]
    D["Match owner, purpose, task and required scope"]
    E{"Justified and still needed?"}
    F["APPROVE with bounded scope and next review"]
    G["REDUCE / REVOKE / JIT / INVESTIGATE"]
    H["Execute remediation in authoritative system"]
    I["Recompute effective access; test denied paths"]
    J["Record evidence and residual risks"]
    K["Monitor drift, next trigger and overdue"]
    A --> B --> C --> D --> E
    E -->|"Yes"| F --> J
    E -->|"No / unclear"| G --> H --> I --> J
    J --> K
```

**Review complete does not mean remediation complete.** If a reviewer marks `REVOKE` while active tokens/roles remain in the system, permissions have not actually been removed.

### 6.3. P0 — Lock targets and scope

Specify clearly:

- Environments: production, staging, backups, disaster recovery.
- Systems: cloud, databases, clusters, CI, secret stores, SaaS.
- Assets/labels: grade tables, sensitive records, authentication data, audit logs.
- Actions: read/export/write/delete/restore/grant/impersonate/disable-control.
- Actor classes: human, workload, vendor, emergency.
- Decision deadline and campaign owner.

A vague “review all admins” campaign misses dangerous privileges lacking “admin” in their names and grants on defunct identities.

### 6.4. P1 — Collect permission snapshots and evidence

Inputs should include:

1. Stable principal IDs, account states, and owners.
2. Direct grants, nested groups, active/eligible PIM assignments.
3. Resource policies, trust/assume/delegation paths.
4. Secret credential and token **metadata** (owner, created/last used/expiry), never raw values.
5. Privileged sessions/activations within the review period.
6. Resource labels, data categories, row/field/export scope.
7. Tickets/purposes, actual needed rights, and justifications.
8. Policy versions, snapshot timestamps, sources, and observability limits.

A snapshot is **point-in-time** evidence; IAM can change right afterward, so delta/drift mechanisms and action-time revalidation are necessary.

### 6.5. P2 — Compare against needed permissions

Example:

| Principal | Current access | Actual need | Illustrative decision |
| --- | --- | --- | --- |
| Course C-07 instructor | Edit all grades tenant-wide | Grade/edit course C-07 per workflow | `REDUCE_SCOPE` |
| Statistical report | Read all `learner_profiles` columns | Aggregate results by course/term | `REVOKE_WIDE_READ`, use projection |
| On-call SRE | Permanent production admin | Break-fix during incidents | `JIT_TIME_BOXED` |
| Security response bot | Controlled security log reads | Detect alerts and authorized investigations | `APPROVE_SCOPED` |
| CI deploy token | Edit IAM and read account-wide secrets | Deploy one service in a defined environment | `RESTRICT_DEPLOY_SCOPE` |
| Departed employee account | Cloud role still exists | No remaining purpose | `REVOKE_AND_VERIFY` |
| Backup operator | Download all prod snapshots | Perform backup/restore per workflow | `SEPARATE_DUTIES_AND_JIT` |

Decisions must bind to **specific resources/actions**, never just “approve user.”

### 6.6. P3 — Per-entitlement decisions

Common needed states:

```text
APPROVE_SCOPED
REDUCE_SCOPE
REVOKE
REPLACE_WITH_JIT
TIME_BOUND_EXTENSION
INVESTIGATE_EFFECTIVE_ACCESS
REQUIRE_OWNER_REASSIGNMENT
BLOCKED_BY_POLICY_CONFLICT
```

If reviewers lack owner/purpose data, **never silently auto-approve**. Apply temporary restrictions, investigate owners, escalate, or block new access based on risk.

### 6.7. P4 — Remediation and verification

When removing privileges:

- Update authoritative sources (IdP/IAM/DB/application).
- Check nested/inherited groups and role trusts.
- Invalidate or rotate associated credentials/tokens as needed.
- Inspect active sessions and cached permissions per platform semantics.
- Check whether assume-role or impersonation paths persist.
- Inspect backups, exports/buckets, and copies created under old rights.
- Test denied operations using permitted test identities/fixtures.
- Record evidence including scope, timestamp, method, and unverified gaps.

**Do not treat “Remove membership succeeded” as sole proof** if indirect grants remain.

## 7. Owners and review responsibilities

### 7.1. Role matrix

| Role | Responsibilities | Must not assume alone |
| --- | --- | --- |
| Business/data owner | Confirm purpose, data scope, and genuine need | Approving infrastructure privileges without knowing impact |
| System/IAM owner | Verify grants, resource scope, trusts, technical facts | Deciding PII processing purposes instead of data owners |
| Identity governance | Campaigns, principal states, JML, evidence | Treating IdP tables as complete effective access |
| Security/PAM team | Risk, JIT/PIM, SoD, break-glass, monitoring | Reading all raw PII just to run reviews |
| Privacy/compliance per scope | Check obligations, labels, sharing, retention | Using role to bypass authorization |
| Manager | Confirm job duties and group membership needs | Approving roles without understanding granted rights |
| Privileged operator | Justify purposes, tickets, usage | Self-reviewing their own privileges |
| Automation owner | Own service accounts/secrets/CI jobs | Letting “unused” tokens live forever |
| Reviewer/auditor | Verify evidence, decisions, remediation | Treating an “Approved” click as completion |

### 7.2. Separation of duties for special privileges

Separate duties where appropriate:

- **Proposer** of elevation differs from **approver**.
- **Editor of production grades** differs from **approver of sensitive edits**.
- **Creator of retention holds** differs from **evidence deleter**.
- **IAM policy editor** cannot disable system-wide auditing.
- **Public data publisher** cannot arbitrarily label all source data PUBLIC.

SoD does not require multiple staff for every minor task; small teams can apply compensating controls, yet must document accountability, audit trails, and independent review proportional to risk.

### 7.3. Reviewers must not self-certify their own privileges

A DBA may understand database rights better than a manager, yet reviews must not rely solely on self-attestation (“I still need superuser”). Combine **system owners** (technical impact), **business/data owners** (purpose), and independent reviewers/risk policies for high privileges.

### 7.4. Missing-owner state

When a principal or grant lacks an owner:

1. Verify whether the identity/role is still validly used.
2. Locate an owner via inventory/deploy/CMDB/trusted workflows.
3. Restrict new grants or activations per risk.
4. Create a `REQUIRES_OWNER_REVIEW` case with deadlines/escalation.
5. Never extend privileges indefinitely merely because no signer was found.

## 8. IAM reviews do not replace application authorization

### 8.1. Infrastructure and business boundaries differ

A user granted permission to log into an app is not automatically allowed to view learners in every class. A service allowed to read a bucket may still be barred from using data outside its purpose. Layers must coordinate:

```text
Authentication/identity
  -> privilege to call system/API
  -> action/role/purpose authorization
  -> tenant/record/field scope
  -> output/export/destination obligations
  -> audit, retention and revocation
```

Privilege reviews must check **who controls the enforcement layer**, since anyone able to alter middleware/rules can open access even when current app RBAC looks tight.

### 8.2. RBAC, ABAC, and ReBAC

| Model | Characteristics | Review notes |
| --- | --- | --- |
| **RBAC** | Permissions via roles | Are roles overly broad or exceeding job duties? |
| **ABAC** | Decisions by actor/resource/context attributes | Who can alter attributes like tenant, label, purpose? |
| **ReBAC** | Actor–resource relations, e.g., assigned instructor | Are relations accurate, current, and tamper-proof? |
| **Policy-based access** | Centralized rules/dynamic conditions | Versions, default deny, policy owners, exceptions |

An actor holding `TEACHER` is not enough to read the entire gradebook. Verify `assignedCourseIds` from a trusted source and enforce resource scope in services/queries. **Role membership reviews do not replace API BOLA/BOPLA testing**.

### 8.3. Risk of elevated roles with sensitive information

A “view as learner” feature for support staff may be valid for resolving tickets yet risky when:

- No ticket/purpose is required.
- Any learner can be impersonated.
- Grades can be altered or records downloaded without audits.
- Impersonation sessions lack timeouts.
- Logs record only the impersonated person, omitting the real operator.

Reviewers must decide whether impersonation is needed or a **masked read-only diagnostic view** suffices, and ensure the real actor is accurately logged.

## 9. PAM, PIM, JIT, JEA, and break-glass

### 9.1. PAM and PIM

- **Privileged Access Management (PAM):** practices/tools managing privileged access via vaulting, credential checkout, session brokering, and audit/monitoring.
- **Privileged Identity Management (PIM):** manages eligible/active privileged roles, conditional activation, approvals, and expiries.
- **Just-in-time (JIT):** grants/activates permissions only when needed for a bounded duration.
- **Just-enough administration (JEA):** restricts operations to only what the task requires, rather than full admin.

Terms vary across products; **buying a PAM tool does not complete governance** if service tokens, API keys, cloud trusts, or actual data remain uncontrolled.

### 9.2. Permanent admin vs. JIT

| Granting mode | Advantages | Risks/conditions |
| --- | --- | --- |
| Permanent admin | Ready during operations | Long abuse window; hard to justify if rarely used |
| Eligible role + JIT activation | Reduces active privilege window | Must manage approvers, activations, and sessions |
| Task-specific service identity | Narrows automation blast radius | Needs owner, rotation, lifecycle, and drift checks |
| Delegated operation | Keeps users from raw data directly | Service checks purpose/action and audits |
| Break-glass | Recovery during emergencies | Requires safekeeping, testing, monitoring, and post-review |

JIT reduces active time yet does not eliminate risks of **eligible assignments** or self-activation from misconfigured policies. Reviewers must evaluate both.

### 9.3. Illustrative JIT flow

```mermaid
sequenceDiagram
    participant U as Operator
    participant P as PAM/PIM
    participant A as Authorized approver
    participant R as Resource control plane
    participant L as Protected audit
    U->>P: Request scoped role + ticket + duration
    P->>P: Check eligibility, identity, policy/SoD
    P->>A: Approval when required
    A-->>P: Approve limited scope
    P->>R: Activate limited privilege
    R-->>U: Scoped, time-bound session
    U->>R: Perform task
    R-->>L: Operation metadata / security events
    P->>R: Expire or revoke privilege
    P->>L: Activation and closure evidence
```

This is a conceptual flow. If a role accesses raw data, session recordings must avoid capturing secrets/PII in PAM videos or logs; never store full credentials in approval tickets.

### 9.4. Break-glass governed as a special exception

Verify:

- Are emergency identities known and fully inventoried?
- Are credentials protected and unused in routine daily operations?
- Are controls adequate to ensure availability under emergency plans?
- Does every activation trigger alerts and audits?
- After use, is there post-incident review, rotation/resealing, and privilege remediation?
- Are access tests run periodically **for valid scenarios** without exposing credentials broadly?
- Is there an owner and fallback if the primary custodian is unavailable?

Do not weaken break-glass until it becomes **unusable during recovery**; nor invoke continuity as an excuse to grant broad standing privileges to routine accounts.

### 9.5. Revoking JIT and active sessions

When permissions expire, handle as needed:

- Role activation state.
- Cloud credentials issued during the session.
- Database sessions and connection pools.
- Kubeconfigs/tokens, service account tokens.
- Cached authorizations and signed URLs.
- Secrets read/copied during the session.

Revocation semantics vary by provider; **ending activation does not prove all issued credentials and newly created exports are invalidated**. Test and document limits.

## 10. Non-human identities: service accounts, jobs, and CI/CD tokens

### 10.1. Why is this a critical review area?

A system may have few human operators yet hundreds of workload identities. A service account:

- Runs 24/7 with rarely reviewed permissions.
- Holds tokens/secrets across multiple environments.
- Runs background jobs lacking user sessions.
- May be assumed by a CI runner or another app.
- Gets orphaned after a module retires.
- Receives temporary broad rights during an incident that never get revoked.

Reviews must cover **principal ownership, workload purpose, credential scope, grant provenance, rotation/expiry, execution locations, and abuse potential**.

### 10.2. Sample questions for service accounts

| Question | Goal |
| --- | --- |
| Which owner/team owns the service account? | Avoid orphaned principals |
| Is the workload currently running and in which env? | Remove accounts lacking purpose |
| Which actions and resources does the job genuinely need? | Least privilege |
| Can it read sensitive fields or create exports? | Data minimization and egress control |
| Where do credentials live and are there copies? | Reduce secret leak surface |
| Can it edit IAM/roles/policies or mint new tokens? | Prevent self-escalation |
| Are there cross-account/tenant trusts? | Assess boundaries and resource policies |
| Is one account shared across multiple apps? | Accountability/audit separation |
| Are there long-lived keys? | Prefer short-lived identities where supported |
| Do tokens remain in CI caches/logs/artifacts? | Check copies and lifecycle |
| Was the permission validly used recently? | Supporting review signal, insufficient to approve |

**Do not treat `last used = null` as proof a credential is safe to delete**: telemetry may be incomplete, provider logs may miss paths, or a job may run annually. Confirm with owners and deployment configs.

### 10.3. Example of separating statistical reporting rights

The `analytics-reporting-job` account needs only:

- Read learning results in permitted tenants/terms.
- Access a minimal column set for statistics.
- Write aggregated reports to an approved destination store.
- Log safe job audit metadata.

It does not need:

- `SELECT *` on personal profiles, authentication secrets, or verification files.
- Creating public buckets or altering IAM.
- Reading production backups outside its duty.
- Exporting payloads to arbitrary caller-supplied URLs.
- Retaining raw rows after aggregation completes.

If debugging is needed, use a dedicated ticket/permission support flow—**never grant permanent full DB reads to a service account**.

### 10.4. Workload identities instead of static credentials where appropriate

Platforms can provide managed/workload identities and short-lived credentials. While reducing static-key risks, still review:

- Which trust conditions let a workload assume the identity?
- Which pods/services/runners can use the principal?
- Do resource policies extend across tenants/accounts?
- Can someone editing deployments steal or abuse the rights?
- Are actions audited back to the actor/workload?

**Short-lived credentials do not fix wrong permission scopes.** If a workload identity holds cloud-wide admin rights, short-lived tokens remain highly dangerous when misused.

### 10.5. Secret rotation and revocation after review

When discovering shared/unused secrets:

1. Verify actual applications and owners.
2. Build a migration/rotation plan without breaking valid services.
3. Narrow permissions and rotate credentials.
4. Check active sessions and copies within controlled boundaries.
5. Verify old tokens fail on forbidden actions.
6. Record completion, checking logs contain no raw keys.

Never rotate production credentials blindly before knowing which consumers rely on them; nor keep leaked keys active indefinitely merely due to downtime risk. Respond proportionally to incident severity.

## 11. Cloud IAM: inventorying direct grants, trusts, and resource policies

### 11.1. Effective permissions span multiple layers

In the cloud, reviews must examine where applicable:

- Identity-based policies and role assignments.
- Resource-based policies and ACLs.
- Trust/assume-role policies.
- Organization-level guardrails and explicit denies.
- Permissions boundaries and session policies.
- Federation/OIDC workload trusts.
- Nested group memberships and inherited folder/project scopes.
- Service-linked roles or managed identities.
- Key/secret access.
- Export/snapshot/bucket/object-level permissions.

Structures and effective-permission calculations differ across AWS, Azure, GCP, and other providers. Never apply a single combining rule across all platforms.

### 11.2. Scope must match actual resources

A “storage reader” role might read:

- Only the `public-course-catalog` folder.
- An entire reporting bucket.
- Snapshots containing deleted records.
- All storage in an account/project.

Role names may match while **resource scope drastically alters risk**. Reviews must specify projects, buckets, prefixes, datasets, environments, and list/read/export capabilities.

### 11.3. Resource creation rights can indirectly expose data

An actor lacking `READ_BUCKET` may still be able to:

- Edit a bucket policy to public.
- Alter an IAM role or attach a role to a workload they control.
- Launch an instance/job using a high-privilege identity.
- Snapshot/restore into a region they can access.
- Edit function/CI code that reads and exfiltrates data.

Therefore, reviewing “who can read a dataset” must examine **configuration and permission-assignment powers** around that dataset.

### 11.4. Cross-account and guests

Do not overlook:

- External principals in trust policies.
- Vendor/partner accounts.
- Guest identities lingering after projects end.
- Cross-organization shared credentials.
- Multi-tenant boundaries and role resource scopes.

A partner granted access to aggregated metrics does not automatically gain access to raw tables or backups. Review grants against contracts, audiences, and expirations.

### 11.5. Verify against authoritative sources

In cloud IAM, combine policy inventories with authorized-action simulation/testing to verify effective rights. A linter flagging `Action:*` is a useful signal, yet insufficient to compute full permissions when explicit denies/conditions exist. Conversely, lacking wildcards does not ensure safety because small sets of actions can still enable privilege escalation.

## 12. Databases: superusers, grants, owners, RLS, and exports

### 12.1. DB permissions can bypass the application

A Spring Boot service may enforce tight ABAC/row filters, yet a DBA or reporting role querying the database directly can bypass business authorization without corresponding enforcement.

Review:

- Superusers/admins and roles able to alter schemas/roles.
- Object ownership on schemas/tables/views.
- Role memberships and inheritance.
- `SELECT` / `INSERT` / `UPDATE` / `DELETE` / `TRUNCATE`.
- Rights to create functions/procedures and extensions.
- Replication, backup, COPY/export rights.
- Row-level security and bypass privileges if supported by the DBMS.
- Definer-rights views/functions or dynamic SQL.
- Connections from maintenance jobs/BI tools and credential vaults.

**RLS and application authorization are complementary layers**, not automatic substitutes; examine the DBMS, owner roles, bypasses, and actual connection paths.

### 12.2. Counting grants does not reveal full permissions

PostgreSQL example querying visible catalog table grants:

```sql
-- Illustrative PostgreSQL: direct inventory at catalog layer.
SELECT
    grantee,
    table_schema,
    table_name,
    privilege_type,
    is_grantable
FROM information_schema.role_table_grants
WHERE table_schema = 'learning'
ORDER BY grantee, table_name, privilege_type;
```

**Limitations:** this view does not compute full effective permissions. Results can depend on the querying user’s privileges, and omit role hierarchies, ownership, superuser flags, RLS semantics, functions, or indirect paths. Never conclude “no rows => definitely no access.”

### 12.3. Ownership and bypass rights can be dangerous

A `course_owner` role can own database objects without appearing in `GRANT SELECT` rows as reviewers expect. Depending on the DBMS, ownership and superuser roles behave specially with RLS or grants. Check **actual permissions of the DB version/configuration**, not a single report table.

### 12.4. Reviewing permissions by table and column

| Principal | Source access | Valid purpose | Reduction path |
| --- | --- | --- | --- |
| `learning-api` | CRUD on selected business tables | Serve valid requests | Narrow schema and enforce tenant checks in service |
| `completion-report-job` | Read full profiles and grades | Count completions | Aggregate view/query, fewer-column read role |
| `support-agent-db` | Read table with verification docs | Look up tickets | Use masked support API instead of DB |
| `db-migration-runner` | DB-wide DDL | Release migrations | JIT/CI deploy, scope, and review |
| `backup-reader` | Read snapshots | Controlled DR/restore | SoD, protected restore |

Selecting columns in queries reduces processed data, while **constraining capability** requires proper DB roles/views/governance.

### 12.5. Illustrative SQL checking role entitlements

If the organization stores an entitlement inventory collected from authoritative sources:

```sql
-- entitlement_inventory is an organization-designed dataset.
SELECT
    principal_ref,
    resource_ref,
    action_name,
    effective_scope,
    grant_source,
    last_reviewed_at
FROM entitlement_inventory
WHERE environment = 'production'
  AND resource_label IN ('CONFIDENTIAL', 'RESTRICTED')
  AND action_name IN (
      'READ_RAW',
      'EXPORT',
      'ALTER_ACCESS',
      'RESTORE_BACKUP',
      'DELETE_RECORDS'
  )
ORDER BY principal_ref, resource_ref, action_name;
```

This is a **simulated inventory schema**, not a built-in PostgreSQL system table. Entitlements must be compiled from multiple sources and verified—never populated solely from role names.

## 13. Kubernetes and cluster-level privileges

### 13.1. Namespace and cluster scopes

In Kubernetes:

- `Role` and `RoleBinding` typically apply permissions within a namespace.
- `ClusterRole` can define cluster-scoped rights or be bound into a namespace.
- `ClusterRoleBinding` can grant broader permissions.
- Service accounts act as workload principals.
- Reading `secrets` or creating privileged pods can open paths to take over other privileges.
- Editing deployments/daemonsets or `exec`-ing into pods exposes environment variables, volumes, or tokens.

Exact consequences depend on Kubernetes version, admission policies, workloads, and runtime config.

### 13.2. Inventorying dangerous capabilities

| Capability | Why review it? |
| --- | --- |
| `get/list/watch secrets` | Can read credentials attached to workloads |
| `create pods` or edit pod specs | Can run code with another service account/volumes |
| `exec` into production pods | Can access runtime data and tokens |
| `impersonate` | Can act under another principal |
| `bind/escalate` RBAC | Can grant additional privileges |
| `update rolebindings` | Grants permissions to other actors |
| `create clusterrolebindings` | Opens cluster-wide privileges |
| Editing admission/audit settings | Alters protective controls |

Do not assume every capability above always escalates to cluster-admin; assess execution conditions, blocking policies, and where secrets are used. Still, all warrant **risk-based review**.

### 13.3. Illustrative YAML Role with narrow rights

```yaml
# Example describing reading a single ConfigMap in a namespace;
# not a complete workload solution.
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: learning-config-reader
  namespace: learning-prod
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["public-runtime-config"]
    verbs: ["get"]
```

This Role **grants nothing to any principal** until paired with a `RoleBinding`; `configmaps` can still hold sensitive data if misused. Never put secrets into a ConfigMap and call it “public” to downgrade it.

### 13.4. Verifying RBAC

Kubernetes admin commands can check actor permissions:

```text
kubectl auth can-i get secrets -n learning-prod
kubectl auth can-i create pods -n learning-prod
```

These commands check **the current identity/context’s rights**; never run directly against production outside authorized scope. They do not replace checking admission rules, credential reachability, or indirect paths. If using impersonation to test another user, do so only in authorized environments and identities.

### 13.5. Kubeconfigs and cluster credentials

A kubeconfig file can hold tokens/certificates or paths to credentials, unlocking broad access unseen in a UI. Reviews must examine:

- Custodians and storage locations.
- Target contexts/clusters.
- Credential lifetimes/rotation.
- Accessibility via CI runners/bastions.
- User and service account mappings.

Never paste kubeconfigs, tokens, or certificate material into review tickets or broadly readable logs.

## 14. CI/CD and infrastructure-as-code as privileged paths

### 14.1. Editing pipelines can equal production privileges

Someone without a production admin role who can edit deployment workflows and trigger production-privileged runners can execute code on behalf of privileged roles.

Review:

- Who can edit main/release branches and pipeline definitions?
- Are protected environments and proper approvals enforced?
- Are secrets exposed to untrusted pull requests or forks?
- Which networks, clusters, and storage can runners reach?
- Do deploy role trusts bind source repository/branch/workflow?
- Do artifacts/images have appropriate integrity and provenance?
- Who can modify Terraform/IaC to open IAM or buckets?

### 14.2. Separating build, deploy, and IAM administration

A design can separate:

```text
BUILD_ROLE
  -> read source / build artifact (no prod secrets)

DEPLOY_ROLE
  -> deploy approved image to specified environment

MIGRATION_ROLE
  -> run approved migrations on scoped DB

IAM_ADMIN_ROLE
  -> change identity/policies under separate review
```

Do not grant permanent `IAM_ADMIN_ROLE` to every deploy job if a pipeline only updates one workload. Evaluate what permissions deployment grants indirectly.

### 14.3. CI tokens saved in logs and artifacts

If a high-privilege token leaks in CI output or build artifacts, reviews must not stop at revoking the creator’s account; locate credential copies, rotate/invalidate per incident procedures, inspect suspicious activity, and prevent recurrence with proper masking/secret management.

### 14.4. Scoping by pipeline and environment

A staging CI token must not implicitly hold production access. An experimental repo must not have a trust policy accepting wildcard subjects to assume production roles. Reviewers must check **identity issuers, audience/subject conditions, branches/environments, and resource scopes** per provider semantics.

## 15. Permissions on backups, snapshots, logs, and retention

### 15.1. Read-only backup access can be powerful raw data access

A snapshot can contain:

- Data prior to masking or deletion.
- Sensitive columns omitted from reporting data products.
- Legacy credentials or configurations.
- Multiple tenants’ data within a single backup.

Someone allowed to restore/download backups can reach broader data than application users. Backup access reviews must specify **who can list/read/restore/export snapshots, where restores land, who approves, and how restores are verified**.

### 15.2. Deletion and holds require SoD

Someone modifying `retention_policy` and creating `legal_hold` can prolong retention or block deletion. Someone able to delete audits can undermine accountability. Permissions for these actions must be reviewed alongside controls:

- Owner/purpose/approval.
- Scope by dataset/record/field.
- Expiration of exceptions/holds.
- Commensurate immutable event logs.
- Verification mechanisms and restore checks.

### 15.3. Restricting log read access

Many logs carry IPs, user references, search terms, accidentally leaked tokens, or personal metadata. Permission to read logs does not mean reading raw security evidence across the entire company. Separate:

- SREs viewing operational metrics.
- Security responders viewing audit excerpts needed for investigations.
- Audit reviewers viewing metadata and decisions.
- Domain owners viewing quality/incident outcomes for their datasets.

Someone needing only `privileged_session_count` should never receive full video recordings containing sensitive contents.

### 15.4. Retention of review evidence

Review artifacts, session recordings, and access logs are also data with lifecycles. Require:

- Policy and owner.
- Classification.
- View/export rights.
- Retention/preservation holds if applicable.
- Limits on logging unneeded raw data.
- Timely deletion schedules and backup checks.

Never keep full session recordings forever merely for vague general audit purposes.

## 16. Risk-based reviews instead of rubber-stamping

### 16.1. Risk factors

| Factor | Why it matters |
| --- | --- |
| **Capability severity** | Can it alter policies, export all, delete, or impersonate? |
| **Data sensitivity** | Is data PUBLIC, CONFIDENTIAL, or RESTRICTED? |
| **Resource breadth** | One record, one tenant, all production, or multi-account? |
| **Time/exposure** | Permanent, JIT, or expired yet active tokens? |
| **Identity assurance** | Human MFA/managed identity vs. shared password/key? |
| **Privilege path** | Direct grant vs. trust/CI/secret/escalation? |
| **Environment** | Synthetic sandbox vs. production containing PII |
| **Delegation capability** | Can the actor grant or create other roles? |
| **Access usage** | Normal activity, anomalous, or unobservable? |
| **Approvals/evidence** | Owner, purpose, ticket, review trace present? |
| **SoD/conflicts** | Can one actor propose, approve, and execute the same action? |
| **Data destinations** | Can it export to buckets/public links/third parties? |

Never use a simplistic numeric score to auto-approve privileges. Risk scores can prioritize queues, yet policies/authorities must still verify critical actions.

### 16.2. Example review matrix

| Risk | Examples | Directional cadence/approach |
| --- | --- | --- |
| Very high | Alter IAM, read secrets, bypass RLS, restore prod | Review on change and risk-matched intervals; JIT/SoD |
| High | Export raw learner datasets or multi-tenant access | Owner + security/data policy review, explicit scope |
| Medium | Masked read-only diagnostic views for support | Review by role/assignment and purpose |
| Lower | Controlled reads of public course catalog | Govern roles/identities per need, content integrity |

Risk labels are illustrative. Actual impact depends on exploitability, compensating controls, scope, and organizational context.

### 16.3. Use activity as a signal, not the sole decision

- Long-unused rights → candidates to narrow, yet ask owners about annual jobs.
- Frequently used rights → does not prove the rights are **valid or necessary**.
- Missing logs → telemetry may be incomplete or paths outside inventory.
- Single sensitive access → check purpose/approval; never assume malice automatically.

Focus on **business justification + effective permissions + policy + evidence**, not usage counts alone.

## 17. Review datasets and illustrative schemas

### 17.1. Entitlement inventory

```yaml
privileged_entitlement:
  entitlement_ref: ENT-2026-047
  principal_ref: svc-course-completion-report
  principal_type: WORKLOAD
  owner_ref: learning-reporting-owner
  environment: production
  resource_ref: learning-assessment-dataset
  resource_classification: CONFIDENTIAL
  actions:
    - READ_APPROVED_COLUMNS
    - EXECUTE_SCOPED_AGGREGATION
  current_effective_scope:
    tenants: ["authorized_tenant_only"]
    rows: "approved_courses_and_periods"
    columns:
      - course_id
      - term_id
      - learner_ref
      - completed
      - finalized
  purpose_ref: completion_summary_reporting
  direct_grant_source_ref: workload-role-binding
  indirect_paths_reviewed:
    - cloud_workload_identity
    - service_account_grants
    - database_role_mapping
  credential_mode: MANAGED_SHORT_LIVED
  grant_type: PERSISTENT_SCOPED
  granted_by_ref: privileged-access-workflow
  last_review_ref: PREV-2026-021
  next_review_trigger: policy_or_purpose_change
  disposition_policy_ref: privileged-access-lifecycle
```

This is a learning data model, not a copy-pasteable IAM configuration. `current_effective_scope` must be **verified at the source system**; listing columns in YAML does not itself restrict database permissions.

### 17.2. Sample review ticket

```yaml
privileged_access_review:
  review_ref: PREV-2026-022
  campaign_ref: prod-sensitive-data-access-review
  principal_ref: svc-course-completion-report
  entitlement_ref: ENT-2026-047
  captured_at: "2026-11-30T02:00:00Z"
  snapshot_ref: iam-db-rights-snapshot-20261130
  principal_owner_ref: learning-reporting-owner
  data_owner_ref: assessment-data-owner
  policy_ref: privileged-access-standard-v3
  business_purpose_ref: completion_summary_reporting
  sensitivity: CONFIDENTIAL
  reviewed_actions:
    - READ_RAW
    - EXPORT
    - MODIFY_ACCESS
  evidence_refs:
    - approved-purpose-column-contract-v2
    - effective-role-path-analysis-20261130
  findings:
    - "historical credential still has broad profile read"
  decision: REDUCE_SCOPE_AND_ROTATE_CREDENTIAL
  assigned_remediation_owner_ref: platform-iam-owner
  remediation_due_ref: approved-risk-deadline
  verification_required:
    - entitlement_recomputed
    - forbidden_field_query_denied
    - stale_credentials_disabled
    - target_report_still_functional
  state: REMEDIATION_PENDING
```

This template separates **finding/decision** from **remediated**. Never mark `state: COMPLETED` when the reviewer merely signs off; require post-change technical results.

### 17.3. Minimal audit outcome

```json
{
  "eventType": "privileged_entitlement_remediation_verified",
  "reviewRef": "PREV-2026-022",
  "principalRef": "svc-course-completion-report",
  "entitlementRef": "ENT-2026-047",
  "policyVersion": "privileged-access-standard-v3",
  "decision": "REDUCE_SCOPE",
  "verification": {
    "forbiddenRawRead": "DENIED",
    "approvedAggregate": "ALLOWED",
    "staleCredential": "DISABLED"
  },
  "result": "VERIFIED_IN_SCOPE",
  "verifiedAt": "2026-11-30T06:00:00Z"
}
```

All values are illustrative. Audits must attach trusted identities, timestamps, and evidence; never place raw credentials, grade tables, session tokens, or record screenshots into events.

## 18. SQL: reconciling inventory, overdue reviews, and ownerless rights

### 18.1. Minimal governance schema

```sql
-- Illustrative PostgreSQL for a governance repository; not an IAM engine.
CREATE TABLE privileged_entitlement_inventory (
    entitlement_ref     VARCHAR(120) PRIMARY KEY,
    principal_ref       VARCHAR(120) NOT NULL,
    principal_type      VARCHAR(30) NOT NULL,
    owner_ref           VARCHAR(120),
    resource_ref        VARCHAR(160) NOT NULL,
    resource_label      VARCHAR(30) NOT NULL,
    action_name         VARCHAR(80) NOT NULL,
    grant_source        VARCHAR(160) NOT NULL,
    effective_scope     JSONB NOT NULL,
    policy_ref          VARCHAR(120) NOT NULL,
    last_snapshot_at    TIMESTAMPTZ NOT NULL,
    version             BIGINT NOT NULL DEFAULT 0
);

CREATE TABLE privileged_access_reviews (
    review_ref          VARCHAR(120) PRIMARY KEY,
    entitlement_ref     VARCHAR(120) NOT NULL
        REFERENCES privileged_entitlement_inventory(entitlement_ref),
    reviewer_ref        VARCHAR(120) NOT NULL,
    decision            VARCHAR(80) NOT NULL,
    review_state        VARCHAR(60) NOT NULL,
    reviewed_at         TIMESTAMPTZ,
    remediation_due_at  TIMESTAMPTZ,
    verified_at         TIMESTAMPTZ,
    policy_version      VARCHAR(80) NOT NULL
);
```

This schema is intentionally simplified: if an entitlement spans multiple actions/sources or a principal undergoes multiple campaigns, real systems should normalize into separate tables, adding tenants, constraints, indexes, access control, and versioned evidence. **Never populate `effective_scope` from client assertions**.

### 18.2. Detecting ownerless principals

```sql
SELECT
    principal_ref,
    principal_type,
    COUNT(*) AS entitlement_count
FROM privileged_entitlement_inventory
WHERE owner_ref IS NULL OR TRIM(owner_ref) = ''
GROUP BY principal_ref, principal_type
ORDER BY entitlement_count DESC;
```

This query inspects only inventoried metadata and does not prove those are all real principals. Reconcile against IdP/cloud/DB/CI sources to catch accounts omitted from the registry.

### 18.3. Finding revoke decisions not yet verified

```sql
SELECT
    r.review_ref,
    e.principal_ref,
    e.resource_ref,
    e.action_name,
    r.decision,
    r.review_state,
    r.remediation_due_at
FROM privileged_access_reviews AS r
JOIN privileged_entitlement_inventory AS e
  ON e.entitlement_ref = r.entitlement_ref
WHERE r.decision IN ('REVOKE', 'REDUCE_SCOPE')
  AND r.verified_at IS NULL
  AND r.review_state IN (
      'REMEDIATION_PENDING',
      'VERIFICATION_PENDING',
      'REMEDIATION_PARTIAL'
  )
ORDER BY r.remediation_due_at NULLS FIRST;
```

Useful for queues/overdue tracking, yet it does not replace checking effective permissions in cloud/DB. If IAM was changed outside the registry, perform **reconciliation** instead of marking completed by assumption.

### 18.4. Finding high-risk grants lacking current reviews

```sql
SELECT
    e.entitlement_ref,
    e.principal_ref,
    e.resource_ref,
    e.action_name,
    e.last_snapshot_at
FROM privileged_entitlement_inventory AS e
WHERE e.resource_label IN ('CONFIDENTIAL', 'RESTRICTED')
  AND e.action_name IN (
      'READ_RAW',
      'EXPORT_ALL',
      'GRANT_PRIVILEGE',
      'RESTORE_BACKUP',
      'DELETE_AUDIT'
  )
  AND NOT EXISTS (
      SELECT 1
      FROM privileged_access_reviews AS r
      WHERE r.entitlement_ref = e.entitlement_ref
        AND r.review_state = 'VERIFIED_COMPLETE'
        AND r.reviewed_at >= :approved_review_window_start
  );
```

`:approved_review_window_start` is the governed window start for this privilege class, not “every privilege must be reviewed every 90 days.” This flags **candidates to inspect**, without automatically concluding the holder is in violation.

## 19. Spring Boot: layering authorization and privilege reviews

### 19.1. Anti-pattern: relying on an `isAdmin` boolean

```java
// Do not use as sole authorization for sensitive data.
if (currentUser.isAdmin()) {
    return learnerRepository.findAll();
}
```

This mixes administrative rights with reading all records. Someone allowed to configure courses does not necessarily have a purpose to view every learner’s email. Nor does it check tenants, objects, actions, exports, or logs.

### 19.2. Checking actions and scope in the service

Suppose an endpoint lets instructors view results for an assigned course:

```java
package com.example.learning.grades;

import java.util.List;
import org.springframework.security.core.Authentication;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

@Service
public class GradeQueryService {
    private final GradeQueryRepository grades;

    public GradeQueryService(GradeQueryRepository grades) {
        this.grades = grades;
    }

    @PreAuthorize("@courseAccess.canViewGrade(authentication, #courseId)")
    public List<GradeSummaryView> listGrades(
            String courseId,
            Authentication authentication) {
        return grades.findAuthorizedGradeSummaries(
                courseId,
                authentication.getName()
        );
    }
}
```

This code is an **illustrative fragment**, requiring project implementations of `GradeQueryRepository`, `GradeSummaryView`, and bean `courseAccess`. It assumes Spring Method Security is enabled, role/course assignments are verified from trusted sources, and the repository also enforces tenant/row scope.

Crucially, `@PreAuthorize` does not solve everything if the repository returns full entities or the mapper emits forbidden fields. Authorization must align across **actions, record scope, column projection, outputs, and exports**.

### 19.3. Privilege elevation approvals are not routine role-update APIs

Sample temporary-grant request:

```java
package com.example.learning.security;

import java.time.Duration;

public record PrivilegedGrantRequest(
        String principalRef,
        String resourceRef,
        String actionRef,
        String purposeRef,
        String ticketRef,
        Duration requestedDuration
) {}
```

Fields are **proposed parameters**, not approved facts. The server must resolve identity, approver, owner, role map, and policy from trusted sources; never let callers pass `approvedBy="admin"` or `policyPassed=true`.

### 19.4. Grant review pseudocode

```text
function requestPrivilegedGrant(actor, request):
    subject = identityRegistry.resolve(request.principalRef)
    resource = assetCatalog.resolve(request.resourceRef)
    action = policyRegistry.resolveAction(request.actionRef)
    if any missing:
        return DENY_OR_REVIEW

    if not actor.canRequestPrivilegedGrant(subject, resource):
        return DENY
    if not purposeIsAuthorized(request.purposeRef, resource):
        return DENY
    if not requestedScopeIsMinimized(action, resource, request):
        return REDUCE_SCOPE

    risk = classifyPrivilegeRisk(
        subject, resource, action,
        effectivePaths(subject), availableEscalationPaths(subject)
    )
    if not satisfiesSoDAndApprovalPolicy(actor, subject, risk):
        return PENDING_INDEPENDENT_APPROVAL

    decision = saveImmutableOrProtectedDecision(
        subject, action, resource, purpose, boundedDuration, approver
    )
    return PREPARE_TIME_BOUND_ACTIVATION(decision)

function activateApprovedGrant(decisionRef, trustedContext):
    decision = loadTrustedApprovedDecision(decisionRef)
    if not revalidatePolicyAndIdentity(decision, trustedContext):
        return DENY
    grant = grantMinimizedPrivilege(decision)
    auditActivationMetadata(grant)
    scheduleExpiryAndVerification(grant)
    return ACTIVE_TIME_BOUND_GRANT
```

Real implementations must handle concurrency, principal impersonation, activation eligibility, MFA/identity assurance when appropriate, provider callbacks, effective grant refreshes, timeouts, and compensating actions. **Never treat this pseudocode as a complete authorization engine**.

### 19.5. Java evaluator using metadata and `Clock`

```java
package com.example.learning.security;

import java.time.Clock;
import java.time.Instant;
import java.util.Objects;

public final class PrivilegedGrantEligibility {
    private final Clock clock;
    private final TrustedAuthorizationPolicies policies;
    private final EntitlementEvidenceGateway evidence;

    public PrivilegedGrantEligibility(
            Clock clock,
            TrustedAuthorizationPolicies policies,
            EntitlementEvidenceGateway evidence) {
        this.clock = Objects.requireNonNull(clock);
        this.policies = Objects.requireNonNull(policies);
        this.evidence = Objects.requireNonNull(evidence);
    }

    public boolean mayActivate(ApprovedGrant grant) {
        Instant now = Instant.now(clock);
        return grant != null
                && now.isBefore(grant.expiresAt())
                && evidence.principalIsActive(grant.principalRef())
                && policies.approvalStillValid(grant, now)
                && policies.separationOfDutiesSatisfied(grant)
                && policies.resourceClassificationAllows(grant)
                && evidence.requestedScopeIsMinimized(grant);
    }
}
```

`ApprovedGrant`, `TrustedAuthorizationPolicies`, and `EntitlementEvidenceGateway` are **application interfaces/types to implement**. This method checks pre-activation eligibility; it does not grant permissions itself or remove race conditions between checking and granting. Decisions must be verified/synchronized at real enforcement boundaries.

### 19.6. Do not grant overly broad access during incident handling

An incident ticket does not automatically grant access to **all learner data**. Operators can be required to access:

- Logs/anonymized metrics first.
- Masked debug views.
- Only affected records/datasets.
- Time-bound JIT privileged sessions.
- Raw data only when genuinely necessary and properly authorized.

Prefer **delegated authorized operations** or minimal data products over direct raw DB access.

## 20. Review approvals: lifecycle from request to effective permissions

### 20.1. Proposed state machine

```mermaid
flowchart TD
    R["REQUESTED"]
    C["EVIDENCE_COLLECTING"]
    A{"Approver decision"}
    D["DENIED"]
    B["APPROVED_SCOPED"]
    P["PROVISIONING"]
    X["ACTIVE"]
    E["EXPIRING / REVOKING"]
    V["VERIFYING_EFFECTIVE_ACCESS"]
    F["VERIFIED_CLOSED"]
    Q["REMEDIATION_REQUIRED"]
    R --> C --> A
    A -->|"Deny"| D
    A -->|"Approve"| B --> P --> X --> E --> V
    V -->|"Pass"| F
    V -->|"Fail"| Q --> E
```

Not every grant needs a long-lived `ACTIVE` state; JIT activations can be very short. States must reflect real provider state: `PENDING_PROPAGATION` while rights are not yet effective, `PARTIAL_REVOKE` if tokens/paths remain.

### 20.2. Conditional approvals

Examples:

| Decision | Conditions |
| --- | --- |
| Approve scoped read | Specific table/view columns, tenant, and purpose only |
| Approve JIT backup restore | Exact snapshot/restore target, duration, and reviewer |
| Reduce role | Replace permanent admin with single-service deploy rights |
| Deny public export | Purpose only requires aggregated reports |
| Investigate | Unknown owner, nested groups, or trust paths |
| Revoke orphan account | Verified no valid dependencies remain |
| Break-glass retention | Emergency privilege needs readiness checks/incident review |

High-risk privileges should not be marked `APPROVED_FOREVER` without review triggers; persistent scoped grants still need owners and re-evaluation conditions.

### 20.3. No self-approval where “reviewer = requester”

Requests may be submitted by operators themselves; SoD policies must check reviewers, requesters, and owners/beneficiaries. Where small teams share roles, require explicit compensating controls rather than quietly treating self-approval as sufficient.

### 20.4. Asynchronous jobs and race conditions

At approval time, the principal was employed; before activation, HR/IdP disabled the account. If a provisioning job acts on the stale approval, it can create an orphan grant.

Similarly, a dataset label may change from `INTERNAL` to `RESTRICTED` before provisioning. Therefore:

- Bind approvals to principal/resource/version/scope.
- Revalidate entitlements and account status right before granting.
- Enforce TTLs and trigger revocations when JML/policies change.
- Detect out-of-band grants created outside workflows.
- Never let failed jobs fall back to broader roles.

### 20.5. Role renewals

Renewals require **an active purpose, minimal scope, and checks against current policy**. Never merely bump `expires_at` by another cycle from stale data; review role trusts, owners, and changes to data/access paths since the last grant.

## 21. Revocation and verification: checking every active path

### 21.1. Removing direct grants may be insufficient

Suppose an employee is removed from `support-admin` yet:

- Still belongs to nested group `platform-maintainers`.
- Holds a direct cloud role.
- Still uses issued tokens/CLI sessions within lifetime.
- Holds an independent API key unlinked from IdP accounts.
- Still controls a shared CI runner or service account.
- Already downloaded exports.

Reviewing only `Remove group membership` **does not prove data read permissions are gone**.

### 21.2. Layer-by-layer verification checklist

| Layer | Test or check |
| --- | --- |
| IdP | Users/groups/guests/trust relationships updated |
| Cloud IAM | Effective permission denies under active roles/policies |
| Database | Grants, role memberships, ownership, RLS/bypass/backup paths |
| Kubernetes | Roles/ClusterRoleBindings, service accounts, credential usage |
| CI/CD | Branches/workflows/runners/tokens lost excess deploy/secret rights |
| Secrets | Old tokens/keys disabled/revoked/rotated as needed |
| Sessions | Active sessions/cached grants handled per provider |
| Application | Admin routes, exports, bulk reads, and impersonation denied |
| Data copies | Previously created snapshots/exports/public links not forgotten |
| Logs/audits | Decisions and evidence scoped; no raw tokens/PII |

### 21.3. Test both positive and negative paths

**Negative:** revoked principals cannot read `verification_documents`, cannot export, cannot assume production roles, and cannot edit IAM policies.

**Positive:** legitimate services still complete valid work—e.g., reporting jobs still generate `completed_count` within approved scope; instructors still grade assigned classes. If negative tests pass while breaking valid jobs, remediation is incomplete.

### 21.4. Watch propagation and consistency

New permissions take time to propagate across IdP, IAM, databases, caches, or token sessions. Reviews must record:

- When the revoke command was sent.
- When the system confirmed state.
- When denial was actually tested.
- Which sessions/tokens cannot be revoked instantly on the platform.
- Residual risk deadlines and compensating controls.

Never promise instant universal disappearance merely because a revoke API returned success.

### 21.5. IAM cannot pull back already-downloaded data from recipients

An actor may have generated a CSV before revocation. IAM revocations protect **future access**, not automatically erasing downloaded files, partner copies, or preview/search indexes. When reviews uncover out-of-purpose exports, open a dedicated **data incident/retention workflow** within controlled scope.

## 22. Incident response for abused or misconfigured privileges

### 22.1. Priority signals

- A principal can read sensitive data with no business owner.
- A service account exports data to an unapproved destination.
- Roles or policies were altered outside change workflows.
- Break-glass activation lacks an incident or audit.
- Production-privileged CI tokens appear in public logs/repos.
- An account that transferred teams retains IAM or grade-editing rights.
- A new grant allows bypassing retention, deleting audits, or restoring deleted data.
- Signs of privilege escalation via trusts, pipelines, or credentials.

### 22.2. Response workflow

```mermaid
flowchart TD
    DETECT["Detect unexpected privileged capability"]
    LIMIT["Contain: restrict/disable paths safely"]
    EVID["Preserve minimal protected evidence"]
    MAP["Map identities, sessions, role paths, affected data"]
    IMPACT["Assess access vs observed reads/exports"]
    FIX["Revoke/rotate/restrict; repair trust and policy"]
    COPY["Assess copies, partner exports, backups, index"]
    TEST["Verify deny + legitimate positive paths"]
    CLOSE["Root cause, audit, owner and regression tests"]
    DETECT --> LIMIT --> EVID --> MAP --> IMPACT --> FIX --> COPY --> TEST --> CLOSE
```

Containment and evidence preservation can run in parallel. When an active severe leak exists, do not delay halting exposure waiting to finish a periodic review ticket. Conversely, never delete data under preservation obligations without checking authority.

### 22.3. Access capability differs from observed access

- **Capability:** the principal could read the dataset via some path.
- **Observed use:** logs/traces recorded the action.
- **Confirmed data transfer:** evidence exists that contents were transferred/downloaded.
- **Unknown scope:** logs are missing or copies sit outside control.

Never infer “had permission” equals “downloaded the entire database”; nor infer “no logs found” equals “never read.” Reports must state verification levels and observability gaps.

### 22.4. Do not share raw data to investigate

Incident responders can use:

- Identity refs, role paths, access event timestamps.
- Query templates, object refs, resource scopes.
- Aggregated counts, destination names, and audit evidence.
- Specific record reads only when necessary and authorized.

Never paste full learner tables, tokens, or PII-bearing session recordings into broad chat channels or tickets as evidence.

### 22.5. Post-incident review

A privilege incident must result in:

1. Updating inventories/owners/privileged capability graphs.
2. Fixing IAM/resource/trust/data policies.
3. Rotating credentials, raising assurance, or separating duties where appropriate.
4. Adding regression tests and drift detection.
5. Assessing exposed copies/raw data.
6. Updating risk-based review cadences/triggers.
7. Verifying remediation did not break legitimate operations.

Never close an incident with only a “password reset” when the root cause is overly broad role/resource policies.

## 23. Relationship to privacy, sharing, and retention

### 23.1. Special privileges can generate excess copies

An `EXPORT_ALL` right on a learning platform can generate:

- CSVs containing emails, phones, grades, and verification files.
- Temporary files in object storage/desktops.
- Previews and search indexes of exported files.
- Logs/telemetry of download actions.
- Data lake backups holding exports.

Therefore, reviews should prioritize **restricting both export capabilities and destinations**, rather than relying solely on UI masking or security labels.

### 23.2. Separating support privileges

Support staff may need to:

- View assigned tickets.
- View submission status and safe error codes.
- Request an investigation flow when a case requires raw evidence.

They do not necessarily need to:

- View every learner’s verification documents.
- Read password hashes, reset tokens, or secrets.
- Edit grades without approval.
- Download all tenant data.
- Remove retention holds or audit logs.

This separation both protects data and supports accountability.

### 23.3. Permission to edit labels is also a privilege

If an actor can change a label from `RESTRICTED` to `PUBLIC` and publish the file, auditing only who holds `READ_RESTRICTED` is **incomplete**. Review permissions for:

- `CHANGE_CLASSIFICATION`.
- `APPROVE_PUBLICATION`.
- `SHARE_EXTERNAL`.
- `OVERRIDE_DLP`.
- `GRANT_FIELD_ACCESS`.
- `MODIFY_RETENTION_POLICY`.
- `BYPASS_APPROVAL`.

Permissions controlling **data protection policies** can have impact equivalent to reading raw data.

### 23.4. Who may view data after purpose ends?

An incident-response role may access an audit record under preservation hold without thereby gaining permission to read all learner data whose purpose expired. Reviews must inspect **hold/basis scope, separate evidence permissions, review schedules, and retention**, avoiding broad admin grants under “need to investigate.”

### 23.5. Least privilege does not eliminate previously created copies

Reducing permissions today prevents creating new copies, yet lifecycles of earlier copies must be reviewed if they hold data beyond purpose. **Access reviews and data inventory/retention reviews are coordinated activities** that cannot substitute for each other.

## 24. Case study: from a reporting account to production-wide access

### 24.1. Technical context

A learning platform has:

- `learning-api`: Spring Boot service handling registrations and accounts.
- `assessment-service`: grades and stores scores.
- `verification-service`: restricted verification documents.
- `reporting-job`: aggregates progress/completions by course.
- PostgreSQL database storing business tables.
- Cloud object storage for attachments/exports/backups.
- Kubernetes cluster and CI/CD pipelines.
- Secret manager, IdP, and monitoring platform.

Data classification:

| Dataset | Illustrative label | Access need |
| --- | --- | --- |
| `public_course_catalog` | PUBLIC | Publicly serve approved content |
| `learner_profiles` | CONFIDENTIAL | Only services/use cases requiring it |
| `assessment_results` | CONFIDENTIAL | Per-class grades and permitted stats |
| `verification_documents` | RESTRICTED | Dedicated processing path |
| `authentication_tokens` | RESTRICTED | Never into reporting or support analytics |
| `operational_logs` | INTERNAL/CONFIDENTIAL by content | Scoped operations and investigations |
| `backup_snapshots` | Inherits source content | Procedural restores |

### 24.2. Actual privilege findings

The review finds:

1. `svc-reporting` holds database `SELECT` across all of `learner_profiles` and `assessment_results`, even though code only reads count columns.
2. An old credential for `svc-reporting` exists in a CI variable and a Kubernetes secret.
3. The production deployment role allows editing secrets of other workloads.
4. The `learning-support` team can download backups via a nested group.
5. A user who transferred out of the platform team still holds an eligible admin role.
6. `break-glass-admin` lacks recent check evidence; unclear whether old sessions/tokens remain.

### 24.3. Permissions actually needed by the job

Approved purpose: “Count completed learners by course and term within permitted tenants.”

Contract:

```yaml
reporting_access_contract:
  service_ref: svc-reporting
  purpose_ref: count_completed_learners_by_course
  source_ref: assessment-results
  required_processing_columns:
    - tenant_id
    - course_id
    - term_id
    - learner_ref
    - completed
    - finalized
  output_columns:
    - course_id
    - period
    - completed_count
  disallowed_source_columns:
    - learner_email
    - phone
    - identity_document_ref
    - password_hash
    - support_notes
  allowed_destinations:
    - approved_summary_store
  runtime_identity: trusted_workload_identity
  export_raw_data: false
  retention_ref: reporting-intermediate-lifecycle
```

This is a **design contract**, not a self-enforcing IAM policy. Actual source tables may differ in structure; create real roles/views/queries and verify row/tenant scoping for enforcement.

### 24.4. Path-by-path remediation

| Finding | Decision | Verification method |
| --- | --- | --- |
| `svc-reporting` broad profile reads | `REDUCE_TO_SCOPED_QUERY/VIEW` | Raw profile query denied; aggregate report still runs |
| Long-lived CI credential | `ROTATE_OR_REMOVE` per migration plan | Old key inactive; CI logs no secrets |
| Deploy role edits broad secrets | `RESTRICT_DEPLOY_AND_SECRET_SCOPE` | Job cannot read other secrets; valid deploys pass |
| Support can download backups | `REVOKE_INDIRECT_GRANT` | Check nested groups, trusts, and test backup paths |
| Former platform user holds eligible admin | `REVIEW_AND_REVOKE` | PIM eligibility/activation and other principals |
| Break-glass lacks evidence | `CONTROLLED_READINESS_REVIEW` | Test per emergency plan, audit, and owner |

### 24.5. Minimal aggregate SQL example

```sql
SELECT r.course_id,
       COUNT(DISTINCT r.learner_ref) AS completed_count
FROM assessment_results AS r
WHERE r.tenant_id = :verified_tenant_id
  AND r.term_id = :approved_term_id
  AND r.course_id IN (:server_authorized_course_ids)
  AND r.completed = TRUE
  AND r.finalized = TRUE
GROUP BY r.course_id;
```

When multiple attempts/valid results exist, clearly define “one completed learner” to avoid miscounting. The illustrative query does not itself restrict DB privileges; the principal must receive matching grants, such as via read-only views/service aggregations or dedicated mechanisms.

### 24.6. Separating graders from permission granters

An instructor can update scores in an assigned class. A platform admin should not arbitrarily edit `score` during permission work without a business workflow. Someone holding `GRANT_TEACHER_ROLE` should not grant grading rights to themselves outside policy.

This is a **separation of duties** issue, not just role or data checks.

### 24.7. Post-remediation output and artifact checks

The remediation team:

1. Checks source queries and output fields.
2. Verifies no emails/phones/secrets appear in job logs.
3. Inspects ETL caches/checkpoints/tables.
4. Audits target buckets and export/partner permissions.
5. Verifies reports remain accurate using synthetic data.
6. Confirms old tokens fail per platform semantics.
7. Reviews backups/exports generated before privilege reduction if within risk scope.

### 24.8. Closure report

```json
{
  "campaignRef": "prod-sensitive-data-access-review",
  "principalRef": "svc-reporting",
  "findings": 3,
  "decisions": [
    "REDUCE_SCOPE",
    "ROTATE_OLD_CREDENTIAL",
    "REVIEW_DEPLOY_TRUST"
  ],
  "remediationStatus": "VERIFIED_FOR_SCOPED_ITEMS",
  "verification": {
    "rawProfileRead": "DENIED",
    "authorizedAggregate": "ALLOWED",
    "oldCredential": "DISABLED"
  },
  "remainingRiskRef": "separately-tracked-third-party-copy-review",
  "auditRef": "protected-PREV-2026-022"
}
```

Values are simulated. `VERIFIED_FOR_SCOPED_ITEMS` does not prove the entire system is free of excess privileges; other findings/access paths require their own owners and statuses.

## 25. Testing privileged access reviews

### 25.1. Acceptance test matrix

| Test | Context | Expected result |
| --- | --- | --- |
| Human principal needing role | Ticket/purpose still active | Scoped permissions work |
| Employee transferred teams | Old role lacks current purpose | Old role revoked and verified |
| Employee departed organization | Identity and role lingered in cloud | Deprovisioned, credentials/sessions revoked as needed |
| Nested group grants | User not direct admin, elevated via group | Review uncovers effective path |
| Direct grant outside IdP | Role assigned directly in cloud/DB | Not missed when checking IdP groups alone |
| Cross-account trust | External principal assumes role | Reviewed by scope, owner, and trust |
| Public resource policy | Bucket permits anonymous access | Detected and investigated; clean IAM roles alone are not enough |
| Role holding `GRANT` | Could assign roles to self | SoD or controls block escalation |
| `READ_ONLY` on full DB | Could export all records | Risk assessed; field/record scope narrowed |
| Ownerless service account | Bot retired | `OWNER_REVIEW_REQUIRED`, handled per dependencies |
| Dormant long-lived token | No recent usage logged | Verify dependencies and risk before revoking |
| Token valid post role change | Previously issued session | Test deny/expiry per provider |
| JIT active before expiry | Authorized activation live | Exact action/resource works within window |
| JIT expired | `now >= expiresAt` | No new activations; active sessions handled |
| Faulty PIM self-activation | Missing approval/condition config | Cannot bypass approval |
| Break-glass outside incident | Emergency account invoked | Audited/alerted and reviewed as invalid |
| Break-glass per workflow | Simulated incident with approval | Usable, audited, and rotated/resealed |
| Tenant scope | Teacher A calls class B | Data/actions out of scope denied |
| Field-level access | Support view includes email/secret | Out-of-contract fields omitted |
| GraphQL nested field | Caller tries fetching sensitive field | Denied/omitted per policy |
| Raw export | Analytics needs summary only | Record export denied; aggregate runs |
| CI runner trust | Pipeline on unapproved branch | Cannot assume production deploy role |
| Pipeline secret access | Build role lacks prod secret need | Denied; no raw values logged |
| K8s namespace | Operator manages one namespace | Cannot list secrets cluster-wide |
| K8s impersonation | Unauthorized principal impersonates | Denied |
| DB owner/RLS bypass | Catalog grants few, role has bypass | Review uncovers real effective path |
| Backup restore | User lacks ticket/approval | Snapshot restore/export denied |
| Retention override | Service lacks authority | Cannot modify `hold`/`expires_at` |
| Approver self-approves | Requester matches approver | Blocked or compensating controls enforced per policy |
| Leaked privileged token | Canary secret in artifact | Incident workflow, revoke/rotate |
| Stale review approval | Role/label changed pre-provisioning | Revalidated; stale decision cannot provision |
| `REVOKE` partial failure | Provider revoke partially errors | `REMEDIATION_PARTIAL`, not closed |
| CDN/export copies | Actor lost access while old file remains | Data copy follow-up not skipped |
| Review evidence | Ticket/report holds raw credentials | Secret-bearing logs/artifacts blocked |
| Restoring old IAM snapshot | Grant revoked before snapshot | Old rights not re-granted without review |

### 25.2. Negative tests and positive tests

**Negative:** a reduced role cannot read emails/ID docs, create public exports, assume production roles, or alter out-of-scope IAM.

**Positive:** reporting jobs still produce accurate stats, instructors still view grades for assigned classes, break-glass works under emergency plans, and valid service deploys succeed.

Remediation that passes negative tests yet breaks authorized business workflows still needs adjustment. Conversely, working features do not prove excess privileges are blocked.

### 25.3. Testing with simulated principals

Fixture setup:

```yaml
synthetic_access_review_fixture:
  principals:
    - principal_ref: test-teacher-a
      approved_courses: [C-07]
    - principal_ref: test-support-b
      approved_actions: [VIEW_ASSIGNED_TICKET]
    - principal_ref: test-report-job
      approved_actions: [READ_APPROVED_RESULTS, AGGREGATE]
    - principal_ref: test-platform-admin-expired
      approved_actions: []
  protected_resources:
    - learning/grades/C-07
    - learning/grades/C-12
    - verification/document/TEST-001
    - secrets/TEST-DUMMY
  deny_assertions:
    - test-teacher-a cannot read grades/C-12
    - test-support-b cannot export verification/document/TEST-001
    - test-report-job cannot read secrets/TEST-DUMMY
    - test-platform-admin-expired cannot grant IAM roles
```

Identifiers are **simulated data** and do not exist outside this lesson. In real testing, ensure resources/credentials are safe canaries with test authorization. Never include live production credentials in test suites or reports.

### 25.4. Testing unauthorized edits to sensitive fields

```text
Given:
  principal = test-support-b
  purpose = assigned_ticket_support
  action = UPDATE_GRADE
  resource = grade/C-07/L-101

When:
  principal invokes grade mutation endpoint

Then:
  response = DENIED
  no grade mutation occurs
  denied attempt may be audited with safe references
  no raw learner profile is placed in error/log
```

This is a pseudocode test. Request role/user identity must come from real test authentication rather than merely mocking a body field `role="SUPPORT"` and claiming end-to-end verification.

### 25.5. Testing concurrency during role revocation

Scenario:

1. A worker prepares to grant a role under approval `A`.
2. The subject’s account is deprovisioned or the asset changes labels.
3. The worker attempts to provision the role after conditions changed.

Expected: the system re-checks account/policy/version at the boundary and rejects stale activations; if the provider granted it inside a race window, the workflow detects and revokes it. Consistency boundaries vary by provider—never promise cross-platform atomicity.

### 25.6. Testing indirect privilege escalation

An actor may be blocked directly at the DB yet hold rights to:

- Edit CI pipelines.
- Modify workload service accounts.
- Access reporting secrets.
- Create backups and download them.

Tests must follow **authorized verifiable paths** inside test environments rather than testing only direct `SELECT` by the actor. Never exploit live systems outside authorized scope.

### 25.7. Authorization tests must not be replaced by UI reviews

An IAM console showing a role removed may lag or omit issued tokens. Query authoritative API/provider states, test denied actions under authorized conditions, and track propagation times.

### 25.8. Proving audits without creating excess logs

For each test:

- Record principal references and entitlement/references, never raw secrets.
- Record action/resource scope, decisions, and test outcomes.
- Never copy raw grades/records/PII into QA reports.
- Scope read permissions on evidence by task.
- Define clear retention for test evidence.

## 26. Metrics, backlogs, and real effectiveness

### 26.1. Suggested metrics

| Metric | Objective | Interpretation limits |
| --- | --- | --- |
| `privileged_principal_count` | See human/service scope | Incomplete if inventory is partial |
| `high_risk_grants_count` | Prioritize dangerous rights | Risk definitions must be clear |
| `orphan_privileged_accounts` | Lack owners | May reflect missing metadata; reconcile |
| `dormant_privileges` | Rarely used rights | Does not prove unneeded if periodic |
| `standing_admin_count` | Opportunities to move to JIT | Permanent is not automatically a violation |
| `jit_activation_count` | Track privileged activity | Activation count does not measure safety |
| `eligible_roles_not_reviewed` | Unverified activation potential | Eligible does not mean active |
| `reviews_overdue` | Owner backlog | Never auto-approve when overdue |
| `remediations_pending` | Unexecuted decisions | Rights have not been removed yet |
| `revokes_verified` | Effectiveness checked | True only within verified scope |
| `indirect_paths_reviewed` | Shadow-admin path coverage | Depends on graph completeness |
| `unknown_effective_access` | Missing evidence areas | Never report 0 simply because tools missed it |
| `self_approval_exceptions` | Monitor SoD | May include valid compensating exceptions |
| `cross_account_grants` | Track partner surface | May be valid under contracts |
| `credential_rotation_overdue` | Credentials past policy schedule | Do not assume compromised without evidence |
| `data_export_paths_open` | Data copying channels | Requires purpose/recipient checks |
| `break_glass_use_without_case` | Anomalies needing review | Depends on incident mapping reliability |
| `drift_after_review` | Rights reappearing post-review | Monitor both config and runtime |

### 26.2. Do not chase a “100% approved” KPI

If campaigns always approve 100% of privileges, likely:

- Reviewers bulk-click without understanding permissions.
- Effective path information is missing.
- Practical revocation mechanisms are absent.
- Ownerless accounts go undetected.
- Data scopes were never inspected.

**Review completion rates** must separate: reviewed, decision recorded, remediation applied, verified, exception approved, unresolved. Counting approval clicks does not measure risk reduction.

### 26.3. Prioritizing backlogs by impact

A queue can prioritize:

1. Ownerless permissions able to read secrets, export raw PII, or edit production IAM.
2. Leaked or overdue emergency privileges/credentials.
3. Permissions belonging to departed/transferred staff.
4. Partially completed remediations.
5. Narrow-scope rights with active purposes awaiting confirmation.

Never sort solely by due date if a severe new misconfiguration appears.

### 26.4. Drift detection

```mermaid
flowchart LR
    BASE[("Approved entitlement registry")]
    LIVE[("Live IAM/DB/K8s/CI/PAM state")]
    GRAPH["Resolve effective and escalation paths"]
    COMP["Compare approved vs observed"]
    RISK["Risk classification + owner alert"]
    CHANGE["Revoke/reapprove/verify"]
    EVID[("Protected evidence")]
    BASE --> COMP
    LIVE --> GRAPH --> COMP --> RISK --> CHANGE
    CHANGE --> LIVE
    COMP --> EVID
```

A registry is trustworthy only when updated with real changes. If new permissions are created out-of-band, reconciliation must catch them. If a collector lacks permission to read a source, display **coverage unknown** rather than interpreting it as “no risky privileges.”

## 27. Common design and review mistakes

| Mistake | Risk | Fix |
| --- | --- | --- |
| Searching only for `admin` names | Misses shadow admins and export/backup paths | Inventory by capability and effective paths |
| Reviewing human users only | Misses service accounts, bots, CI tokens | Include non-human identities and owners |
| Inspecting direct grants only | Misses nested groups, role trusts, resource policies | Resolve indirect rights and inheritance |
| Treating `READ_ONLY` as low risk | Exporting raw PII with broad read scope | Check data labels, volumes, destinations |
| Approving roles because “always had it” | Privilege accumulation over time | Current purpose and scope |
| Approving because user uses role often | Frequent use does not prove legitimacy | Business justification, policy, evidence |
| Lacking SoD | Self-grant/self-approve/self-delete audits | Separate duties or compensating controls |
| Reviewing eligible roles, skipping activations | Misses active sessions | Review both eligible and active assignments |
| Reviewing active roles, skipping eligible | Could be activated later | Check eligibility/activation policies |
| Using JIT yet granting `Action:*` | Time-bound but overly wide scope | JIT + just-enough administration |
| Never testing break-glass | Unusable in emergencies | Authorized readiness tests and audits |
| Using break-glass daily | Bypasses normal governance | Separate operator roles from emergencies |
| Shared service tokens | No accountability | Separate identities, rotate, assign owners |
| Creating new secrets without revoking old | Two access paths persist | Verify old credentials disabled |
| Removing group but forgetting direct IAM | Access stays active | Recompute effective permissions |
| Removing role and assuming exports gone | External copies remain | Data exposure/retention workflows |
| Reviewing only UI menus | APIs, DBs, GraphQL remain open | Server-side enforcement and tests |
| Granting RBAC `TEACHER` for all courses | BOLA/row-scope bypass | ReBAC/ABAC per assigned course |
| Not separating audit and control planes | Admins can erase traces | Protected audits and restricted access |
| Cloud roles with overly wide project scope | Cross-environment spill | Resource-bound policies and conditions |
| CI pipelines exposing prod secrets to untrusted PRs | Credential compromise | Protected runners/secrets/trusts |
| K8s service accounts with cluster-wide rights | Secret access/impersonation | Namespace and resource-scoped grants |
| Review reports holding raw tokens/PII | Creates unnecessary copies | Opaque refs, aggregates, protected evidence |
| Reviewers self-approving own rights | Lacks independent control | SoD and risk-based reviews |
| 100% approved means 100% compliant | Possible rubber-stamping | Evidence, exceptions, verified remediation |
| Not testing post-revocation | Tokens/sessions retain access | Negative tests and provider verification |
| Grants changing post-snapshot | Stale approvals | Pre-provision revalidation and drift monitoring |

## 28. Applied exercise

A Spring Boot/Kubernetes system uses PostgreSQL, cloud object storage, IAM, CI/CD, logs, and several service accounts. Data sources include `learner_profiles`, `assessment_results`, `verification_documents`, `support_tickets`, `authentication_tokens`, and `backup_snapshots`.

Principals:

- `teacher-a` assigned to course `C-07`.
- `support-b` handles only tickets for class `C-07`.
- `reporting-job` builds aggregated reports.
- `dev-c` transferred from SRE to a product team.
- `pipeline-deploy` deploys Spring Boot services.
- `backup-operator` runs controlled backups and restores.
- `break-glass-admin` reserved for severe incidents.
- `vendor-guest` permitted to receive statistical data per contract.

### 28.1. Analysis tasks

1. List **five privileged capabilities** in the system independent of role names.
2. Distinguish direct grants, inherited grants, assumable roles, resource policies, and active tokens.
3. Build a data classification table for profiles, grades, verification documents, and backups.
4. Explain why database-wide `READ_ONLY` is still a privilege.
5. Draw the permission graph from `dev-c` through the CI runner and deploy role to secrets.
6. Describe controls to review if `dev-c` no longer works in SRE.
7. Design a narrow-privilege role for `teacher-a` scoped to course `C-07` and grading actions.
8. Explain why `support-b` should not automatically view `verification_documents`.
9. Create a purpose–field contract for `reporting-job` needing only completion counts.
10. Write SQL checking the inventory for unreviewed `EXPORT_ALL` and `READ_RAW` rights.
11. List limitations of `information_schema.role_table_grants` when computing effective access.
12. Evaluate a Kubernetes principal allowed `create pods` and `get secrets` in production.
13. Propose JIT/PAM conditions when an SRE needs to restore a service.
14. Design a break-glass policy that is both usable and auditable.
15. Specify SoD required among editors of `grading_rule`, score editors, and reviewers.
16. Compare permanent admin roles, eligible PIM roles, and active JIT sessions.
17. Design a review workflow with owners, approval versions, and remediation states.
18. Describe how to detect ownerless service accounts and dormant credentials.
19. Propose a plan to reduce `pipeline-deploy` privileges while still deploying the app.
20. Design a test blocking a test-environment build runner from assuming a production role.
21. Explain why removing an IdP group is insufficient while cloud tokens stay active.
22. Write a test proving raw profile reads are denied while aggregates remain allowed.
23. Describe how to verify sources, backups, and exports after finding over-broad permissions.
24. Propose a metric distinguishing “approved” from “revoked and verified.”
25. Analyze an incident where `vendor-guest` received backup bucket access instead of a summary file.
26. Explain why review reports must not contain raw session tokens or grade sheets.
27. Propose how to document coverage gaps when an IAM collector cannot inspect a secondary account.
28. Design a review trigger when a dataset upgrades from `INTERNAL` to `RESTRICTED`.
29. Handle a race where an approval was signed just before the principal was disabled.
30. Specify closure criteria for a `REVOKE` review when uncontrolled sessions or external copies remain.

### 28.2. Guided answers

A strong solution should demonstrate:

- **Actual effective permissions** rather than just role names.
- Principals as **human or workload**, with owners and purposes.
- Scope covering data, actions, tenants, columns, environments, and durations.
- Privilege escalation paths via pipelines, secrets, role trusts, or backups.
- Authorized reviewers and SoD controls.
- Distinction among approved, provisioned, active, revoked, and **verified**.
- Tests verifying both blocked permissions and intact legitimate functions.
- Dedicated workflows for data copies/exports after reducing rights.
- Evidence free of raw PII or credentials.

### 28.3. Advanced scenario: no single source of truth

Suppose the IdP reports `dev-c` left production groups; cloud IAM holds a direct grant; the database still maps a role to the old principal; CI still holds a key.

Approach:

1. Set campaign scope and capture evidence from every source.
2. Construct conditional effective permission/capability paths.
3. Verify real dependencies with owners.
4. Decide to revoke/rotate/replace scoped identities.
5. Verify across IAM, DB, and CI; check tokens/sessions per provider.
6. Bring previously created copies/exports into review if risky.
7. Never conclude “resolved” merely because the IdP looks clean.

## 29. Privileged access review implementation checklist

### Scope and inventory

- [ ] Inventory includes humans, service accounts, workload identities, CI bots, guests, and emergency accounts.
- [ ] Every privileged principal has an owner, purpose, and lifecycle state.
- [ ] Dangerous actions identified by capability, not solely role names.
- [ ] IdP, IAM, DB, K8s, CI/CD, secret managers, SaaS, and applications inventoried.
- [ ] Nested groups, trusts, delegations, impersonation, resource policies, and credentials evaluated.
- [ ] Effective access computed per platform semantics, including denies and conditions.
- [ ] Assets, sensitive data, backups, logs, and environments classified.
- [ ] Row/tenant/field scopes and data output/export destinations mapped.
- [ ] Evidence sources, snapshot timestamps, versions, and coverage gaps recorded.

### Decisions and controls

- [ ] Each entitlement has necessity justified by a current business purpose.
- [ ] Permissions scoped to exact resources, actions, durations, and context.
- [ ] Raw data reads never granted by default to jobs needing only aggregates.
- [ ] SoD enforced across requests, approvals, grants, execution, and verification where needed.
- [ ] JIT/PIM/JEA used for appropriate privileges, reviewing both eligibility and activations.
- [ ] Break-glass has owners, availability plans, safekeeping, alerts, and post-use reviews.
- [ ] Human privileges reviewed on join/move/leave; services reviewed when apps change/retire.
- [ ] Grants lacking owners or purposes flagged for review rather than auto-approved.
- [ ] Rights to alter IAM, labels, DLP, audits, and retention treated as privileged.
- [ ] Approvals bound to principal, scope, resource, purpose, version, and expiry.
- [ ] Clients prevented from setting `approved=true` or self-selecting elevated roles.

### Remediation and verification

- [ ] `REVOKE/REDUCE` decisions have owners, deadlines, states, and evidence.
- [ ] Do not remove only direct grants if nested/trust/direct policies remain.
- [ ] Plans exist to handle stale secrets/keys and active session tokens.
- [ ] Pre-provision revalidation handles changes between review and grant.
- [ ] Negative tests verify forbidden actions/resources/fields/tenants are denied.
- [ ] Positive tests verify authorized workflows still function.
- [ ] Role propagation/cached permissions and realistic verification windows handled.
- [ ] Exported files/backup copies created before revocation reviewed if risky.
- [ ] Never mark `COMPLETED` upon UI click, API revoke success, or partial remediation alone.
- [ ] Evidence records scope, source, policy, action, time, outcome, and remaining limits.

### Monitoring and lifecycle

- [ ] Drift tracked between live permissions and approved inventory.
- [ ] Metrics cover orphan principals, high-risk grants, overdue reviews/remediations.
- [ ] Review triggers fire when cloud trusts, CI, schemas, data labels, or purposes change.
- [ ] Alerts fire on unplanned break-glass usage or suspicious credentials.
- [ ] Logs/session recordings/review evidence avoid unneeded raw secrets/PII.
- [ ] Retention/deletion defined for access review records, token copies, logs, and test artifacts.
- [ ] Tests run with synthetic identities, data canaries, and authorized scope.
- [ ] Dedicated incident response exists when privileges created out-of-purpose exports or copies.
- [ ] Verification limits documented for systems or recipients that cannot be inspected.

## 30. Key takeaway

**Privileged access review inspects a principal’s actual capacity for high-impact effects on data, systems, and protective controls — not merely scanning lists of role names containing “admin”.** Effective privileges can arise through nested groups, resource policies, trusts, service accounts, CI/CD, database ownership, Kubernetes RBAC, tokens, or policy-editing rights.

In the `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION` module, the core workflow is **inventory principals and privileged paths → bind data scope and labels → define purpose, action, recipient, and duration → evaluate effective access and escalation paths → decide approve/reduce/revoke/JIT with SoD → enforce at authoritative sources → test denials and valid functions → assess tokens, sessions, exports, backups, and retention → record evidence, monitor drift, and re-review on changes**.

A strong review ensures **enough permission for legitimate work to succeed, no excess privilege to read/export/modify/delete data outside purpose, unbroken accountability, and never declaring completion before verifying real effective state**.

**Reference guidance:** NIST SP 800-53 on account management, least privilege, separation of duties, access enforcement, and audit; NIST Zero Trust Architecture on conditional access control; OWASP Authorization Cheat Sheet and OWASP API Security Top 10 on BOLA/BOPLA; OWASP Logging Cheat Sheet; PAM/PIM, JIT, and privileged identity lifecycle concepts; official documentation for Spring Security Method Security, PostgreSQL access privileges/RLS, Kubernetes RBAC, specific cloud IAM providers, and identity providers. SQL, Java, YAML, JSON, pseudocode, and diagrams in this lesson are educational; real deployments must verify against exact technologies, platform versions, policies, and applicable obligations.
