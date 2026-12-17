# Designing Privilege Granularity

## 1. What Is Privilege Granularity and Why Does It Matter?

**Privilege granularity** is the level of detail at which a system can **describe, grant, verify, and revoke permissions**. A permission can be very broad, such as "user may administer the system", or very specific, such as "instructor A may grade class X in the current term, but may not publish grades or view class Y's submissions".

Under the **least privilege** principle, a subject should hold only the exact capabilities needed to complete a task. To achieve that, the architecture must provide permission units detailed enough to express real business boundaries. If a system only has `admin` and `user`, a class coordinator might need `admin` just to edit a class schedule—a clear sign of **overly coarse privilege granularity**.

Conversely, if every record, button, and rare edge case spawns a dedicated role, the system can suffer **role explosion**: policies become hard to understand, hard to audit, slow to operate, and easy to mis-assign. Good design finds a level of detail **sufficient to prevent out-of-scope access** yet **simple enough to enforce, prove, and maintain**.

### 1.1. Quick example of three granularity levels

Suppose a training platform has courses, students, instructors, submissions, and grades:

| Design | Expressed Permissions | Problem or Benefit |
| --- | --- | --- |
| **Too coarse** | `admin` may read/edit/delete all academic data | Hard to contain blast radius when an account leaks or errs. |
| **Functionally split** | `grade:read`, `grade:update`, `grade:publish` | Distinguishes reading, grading, and publishing, yet lacks class/tenant distinction. |
| **Scoped and conditional** | `grade:update` **only** on submissions in assigned classes while grading window is open | Matches business responsibility; out-of-scope access is testable. |

**The goal is not the smallest technically possible granularity.** The goal is ensuring a granted permission does not pull in unrelated or higher-impact capabilities.

## 2. Modeling an Authorization Decision

A well-designed permission should not be just a raw `read` or `write` string. It must be understood in relation to **subject, action, object, context, and time**.

One conceptual representation:

```text
Decision = Authorize(
    subject,        # authenticated user / service identity
    action,         # specific business operation
    resource,       # object or resource collection
    context,        # tenant, relationship, state, environment...
    policy_version  # active policy set
)

ALLOW only when all mandatory conditions are verified true.
DENY when no matching allow rule exists or verification is indeterminate.
```

A grant can be stated as a set of conditions:

> **Subject S** may perform **action A** on **resource R**, only within **scope P**, when **condition C** holds and **duration T** remains valid.

Example: "Support agents may view the *processing status* of tickets belonging to their assigned tenant during their shift, but may not read confidential contents or download attachments."

Decision inputs must come from **trusted data sources**: identity from verified tokens/sessions; resource relationships from authoritative business systems; resource state from controlled data; tenant info from verified sources. Never treat client-asserted `role=admin` or `tenant_id` values as proof of authorization.

### 2.1. Distinguishing permission, role, policy, and grant

| Concept | Meaning | Example |
| --- | --- | --- |
| **Permission** | A named business capability with clear semantics | `submission:read`, `grade:publish`. |
| **Role** | A set of permissions tied to a responsibility | `instructor`, `grader`, `course-owner`. |
| **Policy** | Rules deciding allow/deny, evaluating attributes and relationships | Instructors update only submissions of assigned classes. |
| **Grant / role binding** | Assigning a permission or role to a subject within a defined scope | Instructor M is `grader` for class L in term K. |
| **Effective entitlement** | Actual capability after combining grants, policies, state, and expiry | M may edit unpublished grades of students in class L, not other classes. |

A role name alone cannot decide all objects someone may access. `instructor` must pair with **which class**, **which organization**, and **under what conditions**. Encoding all of that into role names like `instructor-class-1001-fall-2026` explodes role counts; instead, roles can pair with **resource-scoped bindings**.

## 3. Dimensions to Consider When Choosing Permission Granularity

| Dimension | From Broad to Narrow | Architectural Question |
| --- | --- | --- |
| **Subject** | User group → role → specific identity/group | Who genuinely needs access? Do services have separate identities? |
| **Action** | `manage:*` → `update` → `grade:publish` | Can read, edit, delete, export, approve, and delegate be separated? |
| **Resource** | Whole system → tenant → project/class → individual object | How many assets does this action affect? |
| **Data slice (field/data)** | Whole record → field subset → masked data | Need to view grades without viewing other personal data? |
| **Context** | All states → by state, origin, relationship, or purpose | Allowed to publish only after results are approved? |
| **Time** | Non-expiring → project duration → temporary access | Should rights auto-revoke once support ends? |
| **Environment** | All environments → staging → production with approval | Should dev permissions carry into production? |
| **Delegation** | May grant any permission → may grant only an approved subset | May a class manager create a platform-wide admin? |

**Separate permissions by business risk**, not merely by HTTP method. `POST /grades/publish` can impact students and require approval; `PATCH /grades/{id}` might edit draft scores, whereas `GET /grades/export` is a read operation carrying far higher bulk-exposure risk than `GET /grades/{id}`.

### 3.1. Splitting operations by impact level

Example for grade management:

- `grade:read-self`: student views own grades after release time.
- `grade:read-assigned`: instructor views grades in assigned classes.
- `grade:update-draft`: grader updates unlocked draft grades.
- `grade:publish`: designated owner publishes results; may require approval.
- `grade:override-final`: modifies final grades post-publication; high impact, requires justification and stricter controls.
- `grade:export-bulk`: exports many records; distinct scale and data-leak risk.

Permission names should follow a consistent **business action vocabulary**. Avoid overlapping names like `grade:edit`, `grade:modify`, `score:update` with undefined distinctions, as audits and enforcement may interpret them differently.

### 3.2. Distinguishing tenant, class, and object scope

A tenant-wide `grade:read` permission can still be too broad if an instructor teaches only one class. A class-wide permission can still be too broad if a teaching assistant grades only one batch of submissions. Granularity should align with **ownership and responsibility boundaries**.

Resources can form hierarchies:

```mermaid
flowchart TD
    ORG["Organization / Tenant"]
    COURSE["Course"]
    CLASS["Class"]
    SUB["Submission"]
    GRADE["Grade"]
    ORG --> COURSE
    COURSE --> CLASS
    CLASS --> SUB
    SUB --> GRADE
```

If policies allow **permission inheritance** from parent to child, explicitly specify inheritance scope, exceptions, and behavior when resources transfer owners. Course-management rights should not automatically include reading all sensitive student details; inheritance works only when semantics are intentionally designed and accepted.

## 4. Risk-Based Decisions on Granularity Level

Distinguish **expressive power** from **operational administration cost**. Finer-grained permissions can contain blast radius better, yet granting, revoking, caching, and checking them tend to add complexity.

A guiding checklist of questions:

1. **How sensitive is the asset?** Modifying grades, transactions, PII, or IAM policies carries different consequences from viewing public docs.
2. **Who needs access and to how many resources?** Do global roles reflect real jobs? Can class-, tenant-, or project-scoped bindings be used?
3. **Do operations share the same risk?** Reading one record, exporting 100,000 records, deleting, or approving must be separated.
4. **How frequently do permissions change?** Student–class or staff–project ties shift often; static roles may fall short.
5. **What happens if one credential leaks?** Blast radius by record count, tenant, action, time, and environment.
6. **Can this model be verified and operated?** If policies become incomprehensible, mis-provisioning and implementation bugs rise.

### 4.1. Granularity selection table

| Context | Usually Fitting Granularity | Rationale |
| --- | --- | --- |
| User views public pages | No per-record grants for public content | Cuts needless check overhead while still protecting source integrity. |
| Student views own profile/grades | By owner, object, and release time | Blocks BOLA/IDOR, separates each person's access. |
| Instructor manages submissions | By role + assigned class + action | Scopes rights to duties without creating per-record roles. |
| Support agent views tickets | By assigned tenant/ticket; sensitive fields masked | Shrinks viewable data; easy to revoke when support ends. |
| Deployment pipeline | By environment, namespace, service, and deploy action | Avoids one bot holding admin across all environments. |
| Data recovery/deletion | Narrow scope, short window, separate approval where needed | Limits damage of high-impact actions. |

These are design guidelines; adapt to your threat model, compliance needs, and operational capacity. **Fine-grained permissions that are not enforced in the backend** provide zero real protection.

## 5. Authorization Models Supporting Granularity Design

### 5.1. RBAC: grouping actions by role

**Role-Based Access Control (RBAC)** maps roles to permissions and assigns roles to subjects. It is easy to manage when permissions align with stable responsibilities.

Conceptual example:

```yaml
roles:
  learner:
    permissions: [submission:create, submission:read_self]
  grader:
    permissions: [submission:read_assigned, grade:update_draft]
  course_owner:
    permissions: [course:update, grade:publish]

bindings:
  - subject: user-203
    role: grader
    scope:
      class_id: class-42
    expires_at: 2027-01-31
```

This is an **illustrative DSL**, not direct config for any framework. Names like `read_self` and `read_assigned` require the checker to actually resolve ownership/assignment relationships. A role named "grader" by itself does not restrict classes unless authorization code enforces `class_id`.

**Strengths:** intuitive per organization, task-aligned assignment, convenient reviews. **Limits:** needing a distinct role per tenant, class, or object causes role explosion; state-dependent conditions are poorly expressed by static roles.

### 5.2. ABAC: deciding via verified attributes

**Attribute-Based Access Control (ABAC)** evaluates subject, resource, action, and context attributes. Example:

> Allow `grade:update_draft` if the actor is assigned to grade the submission's class, matches the resource's tenant, the submission is in a gradable state, and the grant has not expired.

Attributes must come from trusted sources: grader rosters stored server-side, submission tenant from the database, exam state from the business service. If a client sends `is_assigned=true`, that is **input to check**, never decision evidence.

**Strengths:** expresses flexible conditions without multiplying roles. **Limits:** many attributes and sources can obscure policies, add network calls, raise latency, and yield indeterminate outcomes when dependencies fail.

### 5.3. ReBAC: based on relationships between objects

**Relationship-Based Access Control (ReBAC)** models relationships like:

```text
user-203 --grader_of--> class-42
class-42 --contains--> submission-501
submission-501 --belongs_to--> tenant-a
```

From relationships, policy derives `grade:update_draft` on `submission-501`, paired with state and expiration conditions. This fits collaboration, document sharing, org–project–resource trees, and group hierarchies.

**Strengths:** captures relationships and inheritance boundaries. **Limits:** requires designing relationship resolution, cleanup of stale links, cycle/inheritance guards, and consistency when resources change owners.

### 5.4. Intentional hybrid models

Designs often combine all three: RBAC defines the `grader` **duty**, bindings/ReBAC identify the **assigned class**, and ABAC checks **exam state** and **expiration**. No single model fits every system.

Tool-selection principle: **separate permission semantics from enforcement technology**. If you swap identity providers, policy engines, or data models, the invariant "instructors cannot edit grades for other classes" must remain intact.

## 6. Enforcement Architecture at Each Trust Boundary

Typically there are two responsibilities:

- **Policy Decision Point (PDP):** evaluates rules and returns an allow/deny decision.
- **Policy Enforcement Point (PEP):** blocks actual execution when unauthorized.

The PDP may be an in-service library or a centralized policy service. PEPs may live at APIs, business services, storage gateways, databases, or infrastructure controls. Even when policies are centrally managed, **every execution path accessing resources must have an enforcement point**.

```mermaid
flowchart LR
    C["Client"]
    G["Gateway: auth and edge controls"]
    E["Course API (PEP): object permission verification"]
    P["Policy Engine (PDP)"]
    R["Resource attributes / relationships"]
    D[("Course DB: restricted privileges")]
    L[("Audit")]

    C --> G --> E
    E -->|"Query permission"| P
    P --> R
    P -->|"ALLOW / DENY / ERROR"| E
    E -->|"Only on ALLOW"| D
    E -.-> L
```

**An authenticating Gateway cannot replace service-level authorization**. If the Gateway knows only identity without knowing which class a `submission_id` belongs to, it cannot make complete object-level decisions. The data-owning service must verify at point of use and apply query scoping.

### 6.1. Example: authorizing submission reads

```python
# Pseudocode: shows verification sequence, not production code.
def read_submission(request, submission_id):
    actor = authenticate_and_verify(request)
    if actor is None:
        raise Unauthorized()

    # Tenant comes from verified identity context.
    submission = repository.find_scoped(
        submission_id=submission_id,
        tenant_id=actor.active_tenant_id,
    )
    if submission is None:
        raise NotFound()

    decision = policy.evaluate(
        subject=actor,
        action="submission:read",
        resource=submission,
        context={"purpose": "view_submission"},
    )

    # Only an explicit ALLOW may proceed.
    if decision != "ALLOW":
        raise Forbidden()

    return project_authorized_fields(actor, submission)
```

This demonstrates **authenticate → retrieve within scope → verify object permission → filter returned fields**. For users able to switch tenants, `active_tenant_id` must also be verified as a tenant the user currently has access to. Response status codes should avoid leaking existence of unauthorized objects; many APIs intentionally return `404` for hidden data.

Decisions must apply across **all retrieval paths**, including exports, signed download URLs, batch jobs, GraphQL resolvers, search, caches, webhooks, and admin APIs. Checking only in the UI lets callers hit HTTP directly to bypass controls.

### 6.2. Reading one record differs from bulk export

`submission:read` and `submission:export_bulk` should be separated when exports carry greater mass-exposure risk. Granularity applies not only to **objects** but also to **scale of impact**. Someone allowed to read managed records one by one is not automatically allowed to export a massive dataset externally.

Combine checks on purpose, destination, volume, export file lifetime, approvals, and auditing. Conditions should mirror real business rules rather than relying solely on request-size limits in place of authorization.

### 6.3. Field-level permissions and result filtering

Staff allowed to view ticket status do not inherently need phone numbers, payment details, or sensitive notes. When field-level granularity is needed:

- Use **permission-aware views, DTOs, or serializers** returning only allowed fields.
- Check filters, sorting, search, exports, and error messages so no indirect leaks occur.
- **UI masking** improves display safety yet never replaces stripping unauthorized fields from API responses.
- Never assume viewing metadata grants downloading attachments or obtaining signed URLs.

## 7. Designing Workload, Database, and Infrastructure Permissions

Least privilege applies equally to **service accounts, CI/CD, database credentials, queue consumers, workers, and provider APIs**. An app can enforce user permissions accurately yet run with an over-privileged credential; if the app is compromised, an attacker exploits that credential.

Example `Report Worker` needing only to read approved data sources and write outputs to the report store:

| Permission Component | Too Broad | Recommended Granularity |
| --- | --- | --- |
| **Identity** | All workers share `platform-admin` | Dedicated workload identity for `report-worker-prod`. |
| **Database** | `SELECT/UPDATE/DELETE` on all tables | `SELECT` on required reporting views/tables; no source-data edits. |
| **Object storage** | `read/write/delete` on all buckets | Write only to designated report zone; cannot delete backups. |
| **Queue** | Read all events across all tenants | Only job-serving queue/topic; verify tenant in payload and job context. |
| **Network** | Call every service in cluster | Ingress/egress limited strictly to required dependencies. |
| **Keys/secrets** | Read all secrets and edit IAM policies | Read only service-specific secrets, with rotation and audit. |
| **Duration** | Static non-expiring credentials | Prefer managed short-lived credentials where infrastructure supports. |

Conceptual grant policy example:

```yaml
principal: report-worker-prod
grants:
  - resource: database/view/reportable-submissions
    actions: [select]
  - resource: storage/report-output/tenant-a/*
    actions: [write_object]
  - resource: queue/report-jobs
    actions: [receive, acknowledge]
default_effect: deny
```

This is a **policy-intent description**, not literal IAM/SQL syntax. On real platforms, path wildcards, tenant conditions, bucket-listing rights, and runtime identities carry specific semantics; verify effective policies through testing.

**Key boundary:** a worker's access to a folder/queue does not replace verifying **which jobs were authorized and which tenant the data belongs to**. If a forged message asks the worker to process `tenant-b`, the system must still verify the job creator's permissions and processing scope.

## 8. Provisioning, Delegation, and Revocation Must Match Granularity

Fine-grained permissions lose value if operations provision access through one shared `admin` group.

A practical provisioning workflow requires:

1. **Concrete request:** who, which task, which resource, which environment, and until when.
2. **Minimal-privilege evaluation:** do existing permissions suffice, or are bindings/inheritance introducing excess?
3. **Valid approval:** someone managing one class approves only within that class; cannot self-grant higher rights.
4. **Execution and audit:** log requester, approver, before/after policy/binding, duration, and justification.
5. **Revocation and verification:** role/group changes, finished jobs, closed projects, or staff transfers must trigger scoped revocation.
6. **Periodic reviews:** spot rarely used roles, over-broad grants, orphaned service accounts, and expired exceptions.

### 8.1. Just-in-time (JIT) and special privileges

For high-risk actions like **changing published grades, deleting production data, or altering policies**, grant **short-lived** access after verifying identity, reason, and workflow approval. This shrinks the privilege window and aids traceability.

**Break-glass** for emergencies is a distinct case: rights may be broad yet demand credential protection, activation only in qualifying incidents, immediate detection, auditing, and post-incident review. Never use emergency accounts for routine work.

### 8.2. Prevent narrow-scope admins from self-escalating

A class owner may need to invite instructors to their class, yet must never be able to:

- Assign `platform-admin` to themselves or others.
- Move a class into another tenant outside their authority.
- Edit system policies or grant control over production CI/CD.
- Create non-expiring delegations exceeding the delegator's own rights.

Systems must verify **both the permission to perform the grant action and the permission being granted**. "Allowed to invite members" does not mean "allowed to assign any role". Sensitive actions may require **separation of duties**: independent proposer and approver.

## 9. When Policies Fail, Caches Go Stale, or State Changes

The more granularity relies on context, the more explicitly consistency and error behavior must be designed.

### 9.1. Fail securely and default deny

If permissions cannot be verified due to missing attributes, relation-service outages, policy-engine timeouts, or invalid sessions, sensitive actions must **not execute**. Never treat `UNKNOWN`, `ERROR`, or `no matching rule` as `ALLOW`.

Distinguish **user genuinely lacks permission** from **system cannot verify permission** for proper logging and operations; different error codes may be returned per design without disclosing existence of unauthorized resources.

### 9.2. Caching authorization decisions

Caching cuts latency, yet must prevent **revoked permissions from persisting**. A simple key of `user_id` is insufficient when policy depends on `tenant_id`, `resource_id`, `action`, state, and policy version.

Example:

```text
decision-cache-key:
    subject-id
    active-tenant-id
    action
    resource-id
    resource-authz-version
    policy-version
    relevant-context
```

Design risk-aligned TTLs, invalidation on role/owner/state changes, policy versioning, and cache behavior when dependencies go down. For sensitive actions like **publishing grades, refunds, or role changes**, require fresh evaluation at execution time instead of long-lived caches.

Watch **race conditions / TOCTOU**: checking permission under state A while state shifts to B before writing. Sensitive operations may require transactional checks or optimistic concurrency binding the action to the evaluated state.

### 9.3. Performance and availability

Relationship-heavy policies can add queries. Optimize via proper schema/relationship design, fewer network hops, batched decisions, precomputing permitted attributes, risk-aligned caching, and scaling the PDP. However, **never skip checks on exports or background jobs just to shave latency**.

Monitor p95/p99 policy evaluation, error/timeout rates, revocation lag, false-deny rates on valid tasks, and query volume from policy checks. When a shared PDP is unavailable, fallback designs must preserve fail-secure guarantees.

## 10. Complete Design Example: Multi-Tenant Grading System

Suppose `Assessment Service` serves three tenants, each with multiple classes. Tasks include: students viewing their own work, instructors grading assigned classes, department heads publishing grades, and support handling grade-adjustment tickets.

### 10.1. Business requirements and risks

- Student A knows student B's `submission_id`.
- An instructor assigned to class L1 tries updating grades in class L2.
- Support staff only need ticket status yet could read full submissions if roles are too broad.
- A grading account is stolen and abused for bulk data exports.
- Instructor permissions remain valid after contract termination.

### 10.2. Designing permissions and scope

| Permission | Eligible Subjects | Mandatory Scope / Conditions | Excluded Actions |
| --- | --- | --- | --- |
| `submission:read-self` | Student | Submission owner, matching tenant, allowed status | Reading others' work, bulk export |
| `submission:read-assigned` | Grader | Active class/submission assignment | Reading other classes, changing roles |
| `grade:update-draft` | Grader | Assigned class, open grading status, unexpired binding | Publishing, editing final grades |
| `grade:publish` | Dept Head / delegate | Class/exam scope, approval preconditions met | Editing system authz policies |
| `grade:override-final` | Approved adjustment handler | Specific record, justification, duration, audit | Uncontrolled bulk changes |
| `ticket:read-status` | Support Agent | Assigned ticket; status fields only | Reading submissions, tokens, or sensitive content |
| `grade:export-bulk` | Dedicated granted role | Approved tenant/class, volume, and purpose | Granting export rights to others |

Each permission has **one unambiguous business meaning**. Triggering via HTTP, queue, or batch does not alter required permissions; every path must verify.

### 10.3. Illustrative policy schema

```text
ALLOW grade:update-draft IF:
    subject.is_authenticated
    AND subject.active_tenant == resource.tenant
    AND relation(subject, "grader_of", resource.class_id)
    AND resource.status == "OPEN_FOR_GRADING"
    AND binding.is_active
    AND binding.expires_at > now()
    AND NOT subject.is_suspended

DEFAULT: DENY
UNKNOWN / POLICY_ERROR: do not execute sensitive action
```

**Reading semantics accurately:** knowing `resource.class_id` from the request is insufficient; the real object must be verified. If relationships come from a relation store, the system must detect revoked or transferred relationships. The `NOT subject.is_suspended` rule requires verified suspension state; if data is missing, never assume the user is "not suspended".

### 10.4. Minimum verification cases

| Case | Expected |
| --- | --- |
| Valid grader edits draft grade in assigned class | Allowed with proper audit. |
| Grader edits grade in another class, same tenant | Denied. |
| Grader edits grade in another tenant | Denied. |
| Grader edits grade after grading window closes | Denied. |
| Grader binding revoked while cache holds stale data | Permission stops applying within accepted revocation bound. |
| Grader uses `grade:update-draft` to publish grades | Denied; requires separate `grade:publish`. |
| Student swaps `submission_id` to someone else's work | Denied / resource hidden. |
| Support agent calls submission export API | Denied. |
| Relation store or PDP times out | Grade edit does not run; error logged safely. |
| Class manager self-assigns `platform-admin` | Denied at grant step. |
| Compromised worker accesses admin database | Contained by workload identity and data/infra permissions. |

Tests must run against the **exact code version, policies, and seeded fixture relationships**. Tests showing only that the right role works do not prove out-of-scope actors are blocked.

## 11. Workflow for Designing and Migrating From Coarse to Fine-Grained Permissions

### Step 1. Map tasks and trust boundaries

List users, groups, service accounts, background jobs, pipelines, APIs, queues, and resources. Document current permissions, grant sources, and enforcement points. Identify sensitive assets and **trust boundaries** such as client → API, API → service, service → database, and worker → object storage.

### Step 2. Classify operations by consequence

For each resource, split actions into read, update, delete, export, publish, approve, share, and administer rights where fitting. Assess severity if one subject holds the action **across an entire tenant** versus a single object.

### Step 3. Select appropriate scope units

Base scope on real business relationships: tenant, project, class, assignment, object, or field. When resources change owners, specify when old grants invalidate. Avoid creating a separate role per object if scoped bindings or relationships solve it cleanly.

### Step 4. Build permission matrices and define policies

Each permission needs **purpose, action, resource, scope, conditions, owner, grant flow, revocation flow, and evidence data**. Default rule is deny; every authorization error must fail safely.

### Step 5. Deploy enforcement across all paths

Add backend checks and scope queries/credentials at data sources. Do not miss downloads, exports, admin APIs, webhooks, caches, and consumers. Keep policy semantics consistent across channels so components never interpret permission names differently.

### Step 6. Migrate under control

For live systems, record **actually used permissions** before designing new policies. Yet never assume rarely used rights are useless: backups, month-end reports, incident recovery, and scheduled jobs exist. Use staging environments, test valid journeys, roll out by safe cohorts, and keep rollback plans that do not widen unauthorized access.

### Step 7. Review, monitor, and refine

Track wildcard permissions, ownerless permissions, expired bindings, false-deny rates on valid operations, grant/revocation latency, stale caches, PDP load, and unauthorized access tests. Whenever adding features, tenants, vendors, or resource types, re-review granularity prior to deployment.

## 12. Common Mistakes

**Only `admin` and `user`.** Tasks of vastly different risk get forced onto shared high privilege. Separate sensitive actions and grant exact scope.

**Creating roles per attribute combination.** E.g., a distinct role per student–class–term makes policies unmaintainable. Prefer stable roles paired with bindings, relationships, and conditions.

**Confusing authentication with authorization.** A valid token does not imply permission on an arbitrary `resource_id`. Verify where resource context exists.

**Trusting client-sent scope fields.** `tenant_id` headers, `role` form fields, or `owner_id` are untrustworthy without matching verified identity and protected data.

**Enforcing only in the UI.** Users still hit APIs, exports, downloads, and background jobs directly. PEPs must sit on the path to resources.

**Bundling unequal-risk actions.** `read` might accidentally include bulk export; `edit` might include publishing or deletion. Split by impact.

**Fine-grained permissions without understanding inheritance.** When users change classes or data moves tenants, stale bindings can reopen invalid access.

**Using cached decisions without time bounds.** Stale permission caches delay revocation. Design versioning, invalidation, and risk-aligned TTLs.

**PDP down defaults to allow.** When policy cannot verify, sensitive actions must not execute; failures must emit operational signals.

**Ignoring administrative overhead.** Thousands of cryptic permissions invite mis-grants. Weigh residual privilege reduction and protection against operational cost.

## 13. Practice Exercise: Granularity for a Project Document System

A company operates `Project API`, `Document Store`, `Preview Worker`, and `Audit Service`. Each tenant has multiple projects. Project members may read and comment on documents; project leads may approve publishing; compliance officers view logs; Preview Worker generates previews on demand.

The legacy design has just two roles: `viewer` reads all documents in a tenant, and `admin` reads, edits, deletes, publishes, and grants permissions across all projects. Preview Worker uses `admin` credentials.

**Requirements:**

1. Propose at least six clearly named permissions separating reading, commenting, editing, approving publication, exporting, and granting permissions.
2. Select granularity for project members, project leads, compliance officers, and Preview Worker.
3. Sketch two critical trust boundaries and state enforcement points.
4. Design temporary 24-hour support access without enabling self-escalation.
5. Write three negative tests, one failure test, and one revocation check.
6. Identify operational costs that may rise when moving from `viewer/admin` to fine-grained permissions and how to measure them.

### Suggested Answers

| Subject | Representative Permissions | Scope and Conditions |
| --- | --- | --- |
| **Project Member** | `document:read`, `document:comment` | Only documents in joined projects, valid tenant, excluding restricted-marked documents. |
| **Editor** | `document:update-draft` | Assigned documents currently in draft status. |
| **Project Lead** | `document:publish` | Only managed projects; if workflow requires, needs independent approval. |
| **Exporter** | `document:export` | Approved resource and purpose, controlled destination and audit. |
| **Project Access Manager** | `project:grant-member` | Assign only permitted roles within managed projects. |
| **Compliance Officer** | `audit:read` | Designated logs; no rights to edit/delete logs or read all document contents. |
| **Preview Worker** | `document:read-for-preview`, `preview:write` | Verified jobs only, designated source/destination; cannot delete or edit original documents. |

**Trust boundary 1:** client → Project API: verify user, tenant, and project relationship; check permissions directly at read/edit/export endpoints. **Trust boundary 2:** Preview Worker → Document Store: dedicated workload identity, task-bounded read/write permissions, no store admin privileges. Additional DB/object-storage restrictions can narrow blast radius.

**Temporary support access:** issue a binding to the exact project/document, only needed actions, expiring after 24 hours, with approver and audit; forbid recipient self-renewal or granting larger roles. **Negative tests:** project A member reads project B document; project lead self-assigns `platform-admin`; Preview Worker deletes source document. **Failure test:** policy engine timeout causes sensitive document export request to deny. **Revocation test:** after removing a binding, the formerly authorized user cannot keep downloading documents via API or cache beyond defined limits.

**Operational metrics to watch:** binding count, grant/revocation latency, rule ownership coverage, false denies on valid actions, p95/p99 policy evaluation, relation-service errors, and support overhead. If policies get confusing, refine the relationship model, task groupings, and review tooling—never revert to global `admin` for everyone.

## 14. Pre-Finalization Design Checklist

- [ ] Every permission has clear business semantics, not equivalent to a single UI button or HTTP verb.
- [ ] Subject, action, resource, tenant, relationships, conditions, and durations are defined where needed.
- [ ] High-impact actions like delete, bulk export, publish, grade override, and permission granting are cleanly separated.
- [ ] Permission scopes are explicitly chosen across system, tenant, project/class, object, or field levels.
- [ ] RBAC, ABAC, ReBAC, or hybrid models fit the problem without unnecessary role explosion.
- [ ] All attribute sources driving decisions are verified; never trust client-claimed roles/tenants/owners.
- [ ] PEPs sit on every sensitive retrieval path, including APIs, exports, batches, caches, and workers.
- [ ] Workload identities, service accounts, database permissions, secrets, and CI/CD are strictly function-scoped.
- [ ] Policies default to deny; `UNKNOWN`, PDP errors, invalid tokens, and timeouts never turn into `ALLOW`.
- [ ] Provisioning, delegation, approvals, auditing, revocation, and temporary grants have accountable owners.
- [ ] Authorization decision caches have proper keys, TTLs, invalidation strategies, and revocation guarantees.
- [ ] Positive, negative, failure, cross-tenant, escalation, and revocation tests exist.
- [ ] Metrics track residual privilege scope, policy performance, operational load, and post-deploy drift.

**Expected outcome:** an authorization system that clearly answers **who may do what, on which asset, within what scope and conditions, until when, approved by whom, and verified how**. When privilege granularity aligns with trust boundaries and real risk, least privilege stops being vague advice: it becomes concrete implementation rules, tests, and evidence evaluable before shipping to production.
