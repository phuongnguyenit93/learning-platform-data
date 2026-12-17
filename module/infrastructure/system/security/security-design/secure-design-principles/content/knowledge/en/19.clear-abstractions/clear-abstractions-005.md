# APIs That Clearly Express Trust Boundaries

## 1. Why Must a Good API Express Trust Boundaries Explicitly?

In security architecture, a **trust boundary** is where data, identity, or authority crosses from one domain of trust assumptions into another. An API is very often where that handoff happens: a browser sends JSON to the backend; a Gateway passes identity context; a service calls a database; a worker consumes a message; a certificate-signing service calls KMS.

**Clear abstractions** require the system's interfaces and data types to accurately reflect its security guarantees. Anyone reading the code should be able to distinguish:

- **Untrusted input** controlled by the caller versus **verified data** from an authoritative source.
- **Authenticated identity** versus **permission to perform an action on a specific resource**.
- **Business requests** versus **technical capabilities of the service** such as writing to the database, calling KMS, or deleting files.
- **Public APIs**, **workload APIs**, **operational APIs**, and the distinct authorization conditions for each.
- **Authorized commands** versus **unverified commands**; **reading data** versus **creating side effects**; **`ALLOW`** versus **`DENY`/`ERROR`**.

An API named `publish_grades(grade_id, is_admin)` allowing callers to pass `is_admin=true` fails to express the right boundary. An API such as `publish_approved_grades(authorized_command)` whose contract requires obtaining `authorized_command` from an authoritative checkpoint **expresses security intent much better**. Still, data types and function names only aid structure; **enforcement must still exist at runtime**.

### 1.1. A Real-World Problem

An educational platform has a REST API, a grading worker, and a KMS that signs certificates. The public API checks permissions, yet an internal method `IssueCertificate(student_id, payload)` can sign any payload if a caller can reach the service. Because the interface fails to distinguish **"an issuance request"** from **"an approved issuance job"**, the system easily develops bypass paths.

This issue is not necessarily a cryptographic algorithm flaw. It is an **abstraction** flaw: the API concealed the conditions that must be proven before exercising elevated privileges.

### 1.2. Lesson Objectives

After this lesson, learners will be able to:

1. Design APIs that clarify trust boundaries across clients, Gateways, services, workers, databases, and privileged components.
2. Define input/output contracts with **provenance**, identity, resource scope, and required permissions.
3. Distinguish validation, authentication, authorization, business invariants, server-owned data, and runtime enforcement.
4. Use fine-grained operations, types/DTOs, commands, capabilities, and error semantics to reduce misuse.
5. Detect confused deputy, BOLA/IDOR, header spoofing, internal endpoint bypasses, queue bugs, stale caches, and TOCTOU.
6. Write security objectives, test matrices, and checklists to review API decisions prior to implementation.

This lesson belongs to the **Clear Abstractions** chapter of the `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES` module, focusing on least privilege, secure defaults, defense in depth, fail-secure error handling, attack surface reduction, and pre-implementation architectural review.

## 2. What Must a "Clear" Security Abstraction Express?

A strong security abstraction does more than hide implementation. It also **exposes the critical conditions that API consumers are not allowed to skip**.

| Property | Ambiguous or dangerous API | Clearer API |
| --- | --- | --- |
| **Identity** | `update(owner_id, payload)` with client-asserted `owner_id` | `update(principal: VerifiedPrincipal, resource, change)`. |
| **Object-level permission** | `get_any_grade(id)` callable from controllers | `read_grade(authorized_scope, grade_id)` checked at a PEP. |
| **Role authorization** | `save(data, is_admin)` | `policy.authorize(actor, action, resource)` before executing. |
| **Privileged actions** | `kms_sign(raw_bytes, key_id)` open to any service | `issue_certificate(ApprovedIssuanceJob)` via an authorized Issuer. |
| **Tenant** | `list_grades(tenant_id_from_request)` | Tenant from verified membership/session bound to resource scope. |
| **Jobs** | `run(message.approved)` | `run(job_id)` then load authoritative job and verify state. |
| **Returned data** | Returning raw DB models containing secrets and admin fields | `GradeView` containing only fields the caller is permitted to receive. |
| **Errors** | `None` might mean "not found", "forbidden", or "DB failure" | `NotFound/Denied/Unavailable/Conflict` with explicit semantics. |
| **State updates** | `set_status(id, status)` | `publish_if_approved(id, expected_revision)` guarded at the write point. |

Using the exact method names in the table is not what matters. **Contracts, data provenance, grant conditions, and side effects must hold across every call path.**

### 2.1. Security Invariants

A **security invariant** is a condition that must always hold while the system operates, for example:

> No user in tenant A can read private grade data of tenant B solely by knowing an ID, through any API, batch, cache, or export path.

Or:

> No service other than `certificate-issuer-prod` may use the signing key; the Issuer signs only content bound to a valid, approved job at the matching revision.

A clear API should let reviewers **point directly to where invariants are checked and where effects occur**, rather than forcing readers to deduce an implicit call chain.

### 2.2. Do Not Confuse Clear Names with Real Security

`AuthorizedGradeId` is not inherently safe if any caller can construct it from a string. `TrustedUser` is untrustworthy if its constructor accepts `X-User-Id` directly. `validate_input()` is not equivalent to `authorize_request()`.

**Names, modules, types, and documentation only have value when trusted construction paths are controlled, enforced at runtime, and tested for bypasses.**

## 3. Trust Boundary Map for a Business API

Consider publishing student grades. The flow from user to database crosses multiple boundaries; jobs/workers add an execution path that bypasses the interactive API.

```mermaid
flowchart LR
    U["Teacher / client"]
    EDGE["Gateway"]
    API["Grade API: AuthN + AuthZ"]
    POLICY["Policy + class relationships"]
    DB[("Grade Store")]
    JOB[("Approved Command Store")]
    QUEUE[("Queue")]
    W["Grade Publisher Worker"]
    AUD[("Audit")]

    U -->|"Untrusted request"| EDGE
    EDGE -->|"Identity context with provenance"| API
    API -->|"Subject/action/resource"| POLICY
    API -->|"Scoped query"| DB
    API -->|"Authorized command"| JOB
    JOB --> QUEUE --> W
    W -->|"Verify job/revision"| JOB
    W -->|"Conditional write"| DB
    API -.-> AUD
    W -.-> AUD
```

The diagram shows **architectural intent**, not proof that the arrows are already protected. For each edge, determine:

| Boundary | Data/authority crossing | Guarantee needed at the boundary |
| --- | --- | --- |
| Client → Gateway | Path, token, JSON, IDs, and all client-sent headers | Protect transport, control inputs/traffic; never trust self-asserted roles. |
| Gateway → API | Identity context potentially already verified | Prove context origin or let API verify itself; block direct-origin header spoofing. |
| API → PDP/relationships | Actor, action, resource, tenant, state | Use trusted attribute sources, active policies; never turn `ERROR` into `ALLOW`. |
| API → DB | Queries and workload DB privileges | Parameterized/safe queries, low-privilege roles, tenant scope, transactions. |
| API → Job Store | Command scoped by revision | Create jobs only after checks; never let callers set `approved`. |
| Queue → Worker | Messages that may be duplicated, delayed, or forged | Worker authenticates workload and reconciles against authoritative job store. |
| Worker → DB | Side effects under worker identity | DB permissions, state/revision guards, idempotency, auditing. |

**A design point to remember:** the `Gateway` is a boundary, yet not the only boundary. If domain guards can be bypassed from internal/worker/admin paths, the overall protection structure may fail to meet its goal.

## 4. Classify Data by Trust Level, Not by Location in Code

During an API review, tagging **data provenance and verification status** is far more useful than just inspecting a JSON object.

### 4.1. Common Data Categories

| Category | Example | How can it be used? |
| --- | --- | --- |
| **Untrusted input** | `student_id`, `role`, `tenant_id`, `approved` in body | Only as requested/input values; requires parsing, validation, and permission checks. |
| **Authenticated identity** | Principal from verified token/session | Identifies caller; does not prove permission on a resource. |
| **Trusted resource metadata** | Tenant/owner/status/revision from authoritative source | Used for permission decisions when freshness/consistency requirements are met. |
| **Authorization decision** | `ALLOW`/`DENY`/`ERROR` from policy for specific context | Applies only to the evaluated scope, action, resource, lifetime, and policy. |
| **Authorized command/job** | Job created by a controlled check flow | Valid for the exact action/resource/revision/expiry; executor still checks conditions. |
| **Effective workload identity** | Service account/DB role/KMS principal of executor | Limits technical capabilities; does not replace business authorization. |
| **Output DTO** | Data containing only disclosable fields | Returned only after AuthZ and filtering; avoid returning raw DB models by habit. |

### 4.2. Information State Transition Diagram

```mermaid
flowchart TD
    RAW["Raw untrusted request"]
    PARSED["Parsed + validated shape"]
    PRINCIPAL["Verified principal"]
    RESOURCE["Authoritative resource + context"]
    DECISION{"Policy decision?"}
    COMMAND["Authorized scoped command"]
    EXEC["Guarded execution"]
    OUT["Authorized response"]
    DENY["DENY / ERROR without side effect"]

    RAW --> PARSED
    RAW --> PRINCIPAL
    PARSED --> RESOURCE
    PRINCIPAL --> DECISION
    RESOURCE --> DECISION
    DECISION -->|"Explicit ALLOW"| COMMAND --> EXEC --> OUT
    DECISION -->|"DENY / ERROR"| DENY
```

**Parsing** does not mean data is authorized; **authentication** does not mean object-level permission; **authorization** must never rely on a resource misrepresented by the caller. Every step should be explicit rather than hidden inside a generic boolean `check_security(request)`.

## 5. Designing Input Types: Untrusted, Validated, Verified, and Authorized

Using separate types or objects helps prevent developers from accidentally mixing client-supplied values with verified values. The idea applies across Python, TypeScript, Go, Rust, Java, and other languages, with compile-time/runtime guarantees varying by language.

### 5.1. Anti-Pattern: One Dictionary Holding Everything

```python
# VULNERABLE pseudocode – do not use in production.
def publish_grades(context):
    # context might come from JSON/headers or server code, undistinguished.
    if context["is_teacher"]:
        database.publish(
            tenant_id=context["tenant_id"],
            class_id=context["class_id"],
        )
```

Fields like `is_teacher`, `tenant_id`, and `class_id` lack **provenance**. Callers can inject the same keys into the request; another service might pass an unverified context. Accepting "anything" makes the boundary practically invisible.

### 5.2. Pattern: Explicitly Representing Transformation Steps

```python
# Pseudocode illustrating the contract, NOT a production library.
@dataclass(frozen=True)
class PublishRequest:
    class_id: str
    expected_revision: int

@dataclass(frozen=True)
class VerifiedPrincipal:
    principal_id: str
    active_tenant: str
    auth_strength: str

@dataclass(frozen=True)
class AuthorizedPublishCommand:
    principal_id: str
    class_id: str
    tenant_id: str
    expected_revision: int
    approved_revision: int
    policy_version: str

def parse_publish_request(raw_body) -> PublishRequest:
    return validate_schema_and_values(raw_body)

def authenticate_request(transport) -> VerifiedPrincipal:
    return verify_issuer_audience_session_and_tenant(transport)

def authorize_publish(
    principal: VerifiedPrincipal,
    request: PublishRequest,
) -> AuthorizedPublishCommand:
    cls = classes.load_for_tenant(request.class_id, principal.active_tenant)
    approval = approvals.get_for_revision(cls.id, request.expected_revision)
    if policy.decide(principal, "grades:publish", cls, approval) != "ALLOW":
        raise Forbidden()
    return authorized_command_factory.issue(principal, cls, approval)

def publish(command: AuthorizedPublishCommand):
    return grade_store.publish_if_valid(command)
```

The API immediately reveals its intent:

1. Parse the body into a **schema-valid request**.
2. Authenticate transport/session into a **principal from a trusted source**.
3. Evaluate policy against a **resource from an authoritative source**.
4. Issue a **scoped command** only via a controlled factory/PEP.
5. Execute using a **guard close to the side effect**, rather than blindly trusting an older object.

### 5.3. Limits of Types

A Python `@dataclass` can be instantiated directly; type hints do not enforce permissions. Even in languages with module-private constructors, attackers can invoke runtime endpoints directly or exploit other flaws. Therefore you must:

- Isolate construction of `Authorized...` inside controlled modules/constructors where possible.
- Never deserialize raw JSON into `AuthorizedCommand` by class name.
- Never let side endpoints construct commands while bypassing the PEP.
- Check state and permissions close enough to execution per freshness requirements.
- Write negative tests hitting every entry path, including internal RPCs, queues, and admin tools.

**Type-driven design makes misuse harder; it does not replace runtime authentication and authorization.**

## 6. APIs Distinguish Caller Identity from Resource Permissions

A service can receive a valid token from user U while U is allowed on only a small set of resources. Never design APIs like `if authenticated: read_any_grade(id)`.

### 6.1. Three Separate Questions

| Question | Evidence | What it does not establish |
| --- | --- | --- |
| **Who is calling?** | Identity from verified issuer/session/workload | Actor's permissions on all objects. |
| **What does the caller want?** | Explicitly identified operation/action | Whether the action is valid for the workflow state. |
| **On which resources is it allowed?** | Resource/relationship/tenant/state from trusted source + policy | Whether the callee holds needed DB/KMS privileges. |

### 6.2. BOLA/IDOR via Ambiguous APIs

```python
# VULNERABLE: valid login, missing object-level authorization.
def get_grade(request, grade_id):
    actor = verify_login(request)
    return db.grades.find_by_id(grade_id)
```

Better direction:

```python
# Pseudocode – requires platform-appropriate token/DB/policy implementation.
def get_grade(request, grade_id):
    actor = identity.verify(request)
    tenant = membership.verify_active_tenant(actor)
    grade = grades.find_scoped(grade_id, tenant.id)
    if grade is None:
        raise NotFound()

    if policy.decide(actor, "grades:read", grade) != "ALLOW":
        raise Forbidden()

    return grade_view_for_actor(actor, grade)
```

`grade_id` is an **identifier**, not a capability. Knowing a valid ID does not authorize viewing content. Even within the same tenant, a user may only view their own grades or assigned classes; `tenant_id` alone is still not permission on every record.

### 6.3. Separating Identity Context from the Request Body

A request like this invites confusion:

```json
{
  "tenant_id": "school-B",
  "actor_role": "admin",
  "grade_id": "grade-42",
  "approve": true
}
```

In this JSON, `tenant_id`, `actor_role`, and `approve` are only **caller assertions**. An API can let users select a tenant from valid choices, yet **must verify membership and permissions from a trusted source**. Approval decisions must come from an authoritative workflow, not an arbitrary request boolean.

## 7. Setting Boundaries with Fine-Grained Operations Instead of "Do Anything"

An overly generic API obscures real privileges. For example, an admin service's `execute(operation, payload)` lets callers control action, target, and scope, making it very hard to verify every branch enforces proper authorization.

### 7.1. Comparing Two Definitions

| Generic API | API with explicit intent | Security benefit |
| --- | --- | --- |
| `/admin/execute` with arbitrary `action` | `/admin/users/{id}:suspend` requiring `user:suspend` | Bounds operation and scope directly in the contract. |
| `POST /internal/run` accepting SQL | `POST /internal/jobs/{id}:execute` | Jobs are created/approved authoritatively; no arbitrary SQL. |
| `set_any_state(id, state)` | `publish_grade_if_approved(id, revision)` | State transition and approval have clear names/guards. |
| `sign(key_id, bytes)` for arbitrary services | `issue_certificate(approved_job_id)` | Prevents turning signing rights into a signing oracle for unprivileged callers. |
| `read_file(path)` | `read_document(authorized_document_reference)` | Scoped to resources, reducing path traversal and out-of-scope reads. |
| `export(tenant_id, filters)` | `start_authorized_export(scope, filter)` | Avoids self-asserted tenants and clarifies export bounds. |

**Narrow APIs** do not mean having thousands of endpoints. Organize consistently by resource and action while avoiding high-privilege primitives callable arbitrarily.

### 7.2. Action and Resource Are Part of the Policy Contract

A generic `read` permission can confuse reading public lessons with reading private grades. Pick explicit action names such as `grades:read`, `grades:publish`, `certificates:issue`, `iam:grant-role`. Then evaluate resource, tenant, and relevant conditions.

Fine-grained permissions should not become hardcoded role lists scattered in every controller. Use **centralized policy definitions** with **explicit enforcement points** per action.

### 7.3. No Default "Trusted Admin Method"

An operational feature may need legitimate exceptions, yet the interface must surface the conditions: `ApprovedMaintenanceJob`, approver, expiration, resource scope, and audit. Never make `skip_auth=true` the normal way to invoke `admin_do_anything()`.

## 8. Marking PEP, PDP, Authoritative Data, and Side-Effect Points Clearly

A **Policy Enforcement Point (PEP)** is where permission decisions are mandatorily enforced; a **Policy Decision Point (PDP)** is where policies are evaluated. Both can live in the same process or separate components, yet their responsibilities must remain distinct.

```mermaid
sequenceDiagram
    participant U as User
    participant C as API Controller
    participant P as AuthZ Policy
    participant R as Resource Store
    participant E as Guarded Executor
    participant D as Database

    U->>C: publish(class_id, revision)
    C->>C: Verify principal + parse request
    C->>R: Load class/tenant/state
    R-->>C: Authoritative resource
    C->>P: Decide(subject, action, resource)
    P-->>C: ALLOW / DENY / ERROR
    alt Explicit ALLOW
        C->>E: Scoped command + expected revision
        E->>D: Conditional update/transaction
        D-->>E: Commit or conflict
        E-->>C: Result
    else DENY or ERROR
        C-->>U: No side effect
    end
```

Reviews must answer:

- Who owns the *policy* and relationship data?
- Is `ALLOW` bound to the exact subject/action/resource/version and still valid?
- Can `ERROR` be turned into allow or defaulted for internal services?
- Can commands be created by another unguarded route?
- Does the final operation have proper state/tenant/revision guards?
- Who is allowed to modify policies or use execution credentials directly?

### 8.1. Shared Policy, No Unprotected Paths to Enforcement

A shared policy library prevents inconsistent authorization rules. Yet if a GraphQL resolver, worker, migration tool, or legacy endpoint **skips that library** while triggering the same side effect, the API still has a bypass.

Every path does not have to route through one HTTP endpoint; separate handlers are fine. What is mandatory is that **the same security objective is enforced and tested**, including paths that do not go through the Gateway.

## 9. Gateways, Reverse Proxies, and Identity Provenance

Identity details frequently pass through a Gateway or reverse proxy. Many flaws occur because a backend trusts a header like `X-Authenticated-User` without knowing **who created and verified it**.

### 9.1. An Ambiguous Case

```text
Internet → Gateway → Grade API
                  ↗
          Internal caller → Grade API (direct origin)

Backend reads:
  X-Authenticated-User
  X-Tenant
  X-Role
```

If an internal caller crafts these headers itself, the backend may grant another user's privileges. A header labeled "trusted" is not inherently trustworthy. Only when the system secures the channel, strips client headers, and authenticates the context issuer does the backend have grounds to trust it.

### 9.2. Layered Provenance Design

- The Gateway strips client-asserted identity fields, then **reconstructs** context from verified evidence.
- The backend authenticates the peer/channel (e.g., workload identity/mTLS or audience-bound tokens) per the threat model.
- If the backend accepts both user and service callers, define **separate contracts per principal type**.
- Never rely on private IPs, localhost, internal DNS, or `/internal` paths as sole proof of authorization.
- When multiple proxies exist, define which proxies are trusted when interpreting `Forwarded` or `X-Forwarded-For`; these headers are never permissions by themselves.
- Direct-origin access and admin/debug ports must be verified in realistic deployment tests.

### 9.3. Using Normalized Internal Identity Structures

```text
VerifiedIdentity:
  principal_type: user | workload
  principal_id: issued/verified identity
  issuer: trusted identity authority
  audience: this API / allowed service
  tenant_context: verified membership if applicable
  authentication_time: validated if needed
  credential_expiry: bounded
  assurance: based on actual authentication evidence

Not included as caller-controlled authority:
  is_admin: true
  skip_auth: true
  trusted_ip: true
```

A service may require step-up authentication for sensitive operations. `principal_type=workload` does not automatically confer admin-user privileges; appropriate service permissions and/or delegation are still required.

## 10. Service-to-Service APIs: Preventing the Callee from Becoming a Confused Deputy

When `Report API` calls `Grade Service`, the immediate principal is Report API, yet exporting grades may have been initiated by a teacher. **Workload identity** and **the initiator's business permissions** are two distinct guarantees.

### 10.1. Mistakes from "Trusted Service" APIs

```python
# VULNERABLE pseudocode.
def export_for_internal_service(request):
    if is_private_network(request.source_ip):
        return grade_db.export_all(request.json()["tenant_id"])
    raise Forbidden()
```

Private network connectivity proves only **reachability**. The caller might be a compromised workload or a component unauthorized to export that tenant. A callee holding broad DB roles can be tricked into acting on its behalf (*confused deputy*).

### 10.2. Clear Contracts for Service Callers

```text
Internal export operation:
  caller: verified report-worker-prod identity
  action: grades:export-approved-job
  input: job_id (not client-supplied "approved" flag)
  policy: caller allowed to execute this job type
  job: tenant, class, revision, status, time window
  data access: read-only role and query scope
  output: private, tenant-scoped artifact
  on_error: no data export / no side effect
  audit: initiating actor + effective workload + job
```

Workers do not necessarily need to carry the teacher's user token; authoritative job records or delegation tokens can be used. Still, verify **who granted authority and the scope of that grant**, not merely who sent the final HTTP request.

### 10.3. Distinguishing "On Behalf Of" from "Service Initiated"

| Model | Root authority | Clear contract |
| --- | --- | --- |
| Direct user call | User session/token and resource permission | `user_can_export(user, class)`. |
| Service acting for user | Bounded user delegation/capability | Source, audience, action, resource, expiry, revocation. |
| Scheduler running periodic work | Workload itself granted permission per policy/job | Scheduler identity, schedule scope, approval when needed. |
| Operator doing maintenance | Conditional operational privilege | Job/change ticket, scope, lifetime, SoD/audit. |

Never use a platform-wide `system_user` to papering over gaps in your delegation model.

## 11. Asynchronous APIs: Queues, Events, and Jobs Also Have Trust Boundaries

In async systems, a valid request at job creation does not guarantee every message arriving at a worker is trustworthy or that old permissions remain valid.

### 11.1. Never Deserialize Messages into "Already Approved" Commands

Anti-pattern:

```json
{
  "job_type": "publish_grades",
  "tenant_id": "school-A",
  "class_id": "class-1",
  "approved": true,
  "publish_as_admin": true
}
```

If a worker trusts `approved` or `publish_as_admin` from the payload and writes to the DB, an under-privileged publisher can bypass policy.

A pattern worth considering:

```mermaid
sequenceDiagram
    participant U as Initiating user
    participant API as Grade API
    participant S as Authorized Job Store
    participant Q as Queue
    participant W as Worker
    participant DB as Grade DB

    U->>API: Request publish
    API->>API: Verify caller + resource + approval
    API->>S: Create scoped, revision-bound job
    API->>Q: job_id
    Q->>W: job_id
    W->>S: Reload and validate job
    S-->>W: State, scope, revision, authority
    W->>W: Verify workload permission
    W->>DB: Conditional write if still valid
```

### 11.2. Contracts at the Queue Boundary

- **Publisher ACL:** which callers may publish to a topic/queue.
- **Consumer identity:** which workloads may receive/execute a job type.
- **Job authority:** authoritative source for subject, action, resource, tenant, revision, approval, and expiry.
- **Replay/idempotency:** duplicate messages never cause repeated out-of-policy side effects.
- **Revocation semantics:** if a user/job is revoked, when must workers stop or reauthorize?
- **Failure behavior:** inability to read job/policy never grants execution permission.
- **Audit linkage:** links initiating actor and effective workload.

### 11.3. Snapshot Commands Are Conditional Abstractions

Some domains allow a valid approval to execute later against an **immutable snapshot** within a bounded window. Others require rechecking permission relationships at execution time. APIs must expose that choice explicitly rather than assuming jobs live forever.

For very long-running jobs, one initial command may not suffice for all chunks/tasks. Define checkpoints, maximum lifetimes, and atomic commit points.

## 12. Database APIs: Do Not Expose the Callee's Broad Privileges to Callers

A service may use a DB role able to read multiple tenants, while a user may only view one class. Data-access interfaces must prevent users/controllers from turning broad DB privileges into access to arbitrary records.

### 12.1. Overly Broad Repository APIs

```python
# Dangerous APIs if any controller can call them:
grade_repository.query_any_table(raw_sql)
grade_repository.find_any_by_id(grade_id)
grade_repository.update_any(grade_id, patch)
```

These primitives may be valid inside a tightly restricted layer, yet if exposed to every controller, worker, or plugin, they create easy bypasses and widen the attack surface.

### 12.2. Repositories with Explicit Scope

```python
# Pseudocode intent: scope is minted only from a trusted source.
def get_grade_for_reader(
    reader: VerifiedPrincipal,
    grade_id: str,
) -> AuthorizedGradeView:
    grade = repository.find_scoped(
        grade_id=grade_id,
        tenant_id=reader.active_tenant,
    )
    if grade is None:
        raise NotFound()

    if authz.evaluate(reader, "grades:read", grade) != "ALLOW":
        raise Forbidden()

    return view_factory.only_allowed_fields(reader, grade)
```

Simultaneously, give DB roles **task-appropriate permissions** instead of defaulting to `db_admin` to avoid permission errors. A preview worker needs no Grade DB access; an export worker can use a dedicated read-only role.

### 12.3. Parameterization Differs from Authorization

Use SQL parameters to separate syntax from values, allowlists for dynamic column/sort names, and validation for schemas and bounds. Still, parameterized queries do not stop BOLA if the actor lacks permission on `grade_id`.

Also verify **connection pooling, tenant session context/RLS**, owner/`BYPASSRLS` privileges, privileged stored procedures, and access via caches, replicas, or backups. A clear data-access abstraction guides developers onto the right path without waiving verification of the underlying enforcement.

## 13. APIs Returning Data: Outputs Cross a Trust Boundary Too

API security is not just "who can invoke the method". Data flowing from databases/logs/storage back to clients or other services **crosses a confidentiality boundary**.

### 13.1. Never Return Raw Database Entities

A student ORM model may contain:

- Email/phone and personal info.
- `internal_notes`, `disciplinary_status` fields.
- `password_hash`, refresh tokens, or other internal fields.
- Tenant IDs, config roles, or other details unnecessary for the UI.
- Metadata hinting at the existence of other tenants' resources.

If an API serializes the entire object by default, clients receive **unnecessary information** even when permitted to view part of the record.

### 13.2. Use Task-Specific DTOs / Response Schemas

```python
# Pseudocode: output data decoupled from database entity.
@dataclass(frozen=True)
class GradeSummaryView:
    student_display_name: str
    score: float
    updated_at: str

def to_grade_summary(actor, grade) -> GradeSummaryView:
    require_can_read_grade_summary(actor, grade)
    return GradeSummaryView(
        student_display_name=grade.allowed_display_name,
        score=grade.score,
        updated_at=grade.updated_at,
    )
```

**Response DTOs** constrain allowed fields and prevent exposing new columns added during DB schema changes. Where field-level permissions vary, apply a policy-driven field selection step.

### 13.3. Avoid Leaks Through Side Channels

Output boundaries include:

- Error responses and stack traces.
- CSV/PDF/ZIP exports, signed URLs, and callbacks/webhooks.
- CDNs/caches, search snippets, and analytics.
- Logs, traces, metric labels, and audit records.
- Queue payloads and dead-letter messages.

An API that omits secrets from JSON yet writes tokens to shared logs still violates its security objective. Designs should specify **data classification and scope** for every channel.

## 14. APIs for Privileged Operations: Commands/Capabilities Instead of Omnipotent Primitives

Operations like granting roles, publishing grades, signing certificates, running migrations, or restoring backups carry high risk. Clear abstractions must not give callers broad raw primitives when the business needs one fine-grained action.

### 14.1. Anti-Pattern: Signing Oracle

```python
# VULNERABLE pseudocode.
def internal_sign(request):
    if request.headers.get("X-Internal") == "true":
        return kms.sign(
            request.json()["key_id"],
            request.json()["payload"],
        )
    raise Forbidden()
```

`KMS Sign` is a technical privilege of the **callee**. The API lets callers control `key_id` and `payload` without proving the content is authorized. Any worker can call the endpoint to sign out-of-domain data.

### 14.2. APIs Exposing Business Intent

```text
POST /internal/certificate-issuance-jobs/{job_id}:execute

Caller:
  - verified certificate-issuer workload
Input:
  - job_id only
Source of authority:
  - approved job from trusted store
Validation:
  - student/course/tenant, completion,
    approval, revision, expiry, idempotency
Execution:
  - signer uses server-selected allowed key
Output:
  - issuance result id, no private key material
Failure:
  - deny/unavailable/conflict, no unauthorized signature
```

Only Certificate Issuer holds `KMS Sign` rights for the designated key; Notification Worker needs no such permission. This expression bounds **action and resource scope** while creating an obvious verification point.

### 14.3. Limits That Must Not Be Hidden

- An approved job whose payload changed revision must be rejected or re-evaluated.
- A KMS signature might succeed before the DB store updates; handle idempotency and reconciliation/outbox in distributed systems.
- If the signer is completely compromised and holds signing rights for a key, in-process guards can be bypassed; KMS grants, key scopes, workload isolation, and monitoring limit blast radius.
- Signed capabilities or job tokens need expiry/audience/replay/revocation policies; never treat "having a signature" as perpetual permission.

## 15. Errors, State, and Failing Securely Must Be Part of the API Contract

Interfaces returning only `True`/`False` or `None` prevent callers from distinguishing **denied**, **not found**, **missing evidence**, or **dependency failure**. Mishandled errors can turn into granted access.

### 15.1. A Result Set with Clear Semantics

```text
Authorization result:
  ALLOW      : explicit, scoped, currently valid decision
  DENY       : policy forbids requested action
  ERROR      : evaluation incomplete/unavailable

Business execution result:
  SUCCESS    : committed/finished according to contract
  CONFLICT   : state or revision no longer matches
  INVALID    : request schema/values not acceptable
  UNAVAILABLE: required dependency cannot safely complete
```

**Only explicit `ALLOW` grants permission.** An `ERROR` from a timeout must never be treated as `ALLOW`. Over HTTP, mappings may be `400`, `401`, `403`, `404`, `409`, or `503` depending on semantics; status codes only report results—**they do not guarantee no side effects occurred**.

### 15.2. Separating Client Errors from Internal Logs

Client-facing errors must not leak SQL, secrets, internal addresses, unauthorized resource content, or existence hints for restricted records. Internal logs need correlation IDs, actions, policy decisions, outcomes, and minimal context; never log access tokens, private keys, or full personal payloads.

Choosing `403` vs. `404` for unauthorized objects depends on the **resource-existence disclosure policy**. Keep it consistent to prevent enumeration.

### 15.3. Never Turn Circuit Breakers into Permission Granters

When policy/tenant stores fail:

- Pause sensitive operations, returning `503` or a defined error.
- Use a cached decision **only if still valid, properly scoped, and compliant with accepted revocation semantics** when allowed by design.
- Never apply `internal_request ? ALLOW : DENY` or extend `ALLOW` infinitely to preserve availability.
- Isolate public features independent of policy from sensitive-data operations to shrink outage impact.

## 16. Time and Concurrency: Abstractions Must Not Hide TOCTOU

When an API returns `AuthorizedCommand`, that does not guarantee resources and policies stay unchanged between command creation and execution.

**Time of Check to Time of Use (TOCTOU)** is the gap between checking and using. For example, a teacher is allowed to publish revision 4; before the worker runs, the class is locked or the payload changes to revision 5.

### 16.1. Bind Commands to Expected State

```sql
-- Illustrative query, assuming other authorization checks already passed.
UPDATE learning.grade_batches
SET status = 'PUBLISHED',
    revision = revision + 1
WHERE id = :batch_id
  AND tenant_id = :verified_tenant
  AND status = 'APPROVED'
  AND revision = :expected_revision;
```

The service must check **row count/transaction outcome**. Zero updated rows is not success; handle `CONFLICT` or reject per policy.

**Limitation:** this SQL alone does not prove the approval belonged to that revision or that teacher permissions were not revoked; relationship/approval checks inside a transaction or suitable consistency controls may be needed. For external systems, define commit points, retries, and ambiguous outcome handling.

### 16.2. Freshness of Authorization Decisions

If a role is revoked, resource owner changes, tenant moves, or policy updates, cached decisions, tokens, or stale jobs may lose validity. Clear APIs specify **max lifetimes, invalidation rules, versions, evaluation sources, and revocation lag** according to risk.

Avoid `get_authorized_scope(user)` returning an object reused indefinitely across future endpoints. If authority can expire, **embed validity conditions into the contract or recheck at point of use**.

### 16.3. Idempotency Is Not Authorization

`Idempotency-Key` prevents repeating the same command on retries, yet does not prove the sender is authorized. Keys must also be **bound to principal, operation, resource/scope, and payload semantics** so actor A's outcome/effect cannot be replayed for actor B.

## 17. OpenAPI and Documentation: Describe Boundaries So They Can Be Reviewed

An API spec should reveal **who may call an endpoint, which inputs are caller-controlled, required permissions, scope, responses, and failure outcomes**. OpenAPI documents authentication schemes, paths, schemas, and error responses; it cannot replace business authorization and runtime tests.

### 17.1. Sample Contract Documentation

```yaml
openapi: 3.0.3
info:
  title: Grade Publishing API
  version: "1.0"
paths:
  /v1/classes/{classId}/grades:publish:
    post:
      summary: Publish an approved grade revision
      description: >
        Requires verified identity and grades:publish permission on the
        requested class. Approval and revision are checked at execution.
      security:
        - bearerAuth: []
      parameters:
        - in: path
          name: classId
          required: true
          schema: { type: string }
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              additionalProperties: false
              required: [expectedRevision]
              properties:
                expectedRevision: { type: integer, minimum: 1 }
      responses:
        "200": { description: Published }
        "401": { description: Authentication required }
        "403": { description: Not authorized }
        "404": { description: Not found or hidden }
        "409": { description: State or revision conflict }
        "503": { description: Required authorization dependency unavailable }
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
```

This snippet is illustrative, not a complete contract for a specific product. Specifically:

- OpenAPI `security` describes AuthN mechanisms/scheme requirements; it **does not verify per-class permissions itself**.
- The `grades:publish` permission is documented for reviewers and clients, yet must be enforced by the backend.
- `additionalProperties: false` rejects undeclared fields, yet cannot stop callers from sending schema-valid values they lack permission to access.
- Workload endpoints should have dedicated security contracts rather than implicitly trusting private networks.
- When APIs change schemas or identity semantics, apply versioning, migration, and negative tests so old clients cannot bypass protections.

### 17.2. Operation Naming Rules

Names like `approve`, `publish`, `issue`, `revoke`, `export`, and `delete` convey side effects and required permissions. If everything is `POST /actions`, policies and monitoring struggle to distinguish operations. Still, clear naming **does not create guards by itself**.

## 18. Complete Example: A Grade Publishing API with Clear Boundaries

### 18.1. Initial Architecture

A system serving schools A and B has `Grade API`, `Grade Worker`, `Grade DB`, and `Policy Service`. Initially:

- Controllers read `tenant_id` and `is_teacher` from JSON.
- `publish_any(class_id)` calls the DB using `db_admin`.
- Internal endpoint `POST /internal/publish` checks only `X-Internal: true`.
- The job queue uses `approved=true` sent by the publisher.
- The decision cache keys `ALLOW` by `user_id`, ignoring class, action, or policy version.
- The worker returns `200` before DB commit; retries can re-publish.
- Logs and report exports include multi-tenant grade data without permission checks.

Here the API **obscures authority sources**: objects mix user inputs, server state, roles, and approvals. Callees hold broad DB privileges and alternate entry paths lack equivalent guards.

### 18.2. Security Objectives

> **OBJ-API-01 – Uniform entry enforcement:** Every grade-publishing path (REST, internal RPC, job, admin) must verify principal/workload, `grades:publish` permission, tenant, class, state, approval, and active revision before side effects.

> **OBJ-API-02 – No self-asserted privileges:** No caller-controlled field in a request or message is treated as verified role, tenant membership, approval, or identity without checking an authoritative source.

> **OBJ-API-03 – Bounded execution capabilities:** Worker/DB roles hold only privileges required to publish valid jobs; Preview/Notification Workers cannot modify Grade DB or create approved jobs themselves.

> **OBJ-API-04 – Fail-secure errors:** Identity, PDP, job store, DB failures, or unverifiable state never produce unauthorized publications and never return false success.

### 18.3. New Design

```mermaid
flowchart TD
    USER["Teacher user"]
    CTRL["Public Controller: verify + parse"]
    PEP["Grade Policy PEP"]
    STATE[("Classes + approvals")]
    JOB[("Authorized Publish Job")]
    Q[("Queue")]
    WORK["Publisher: verified workload"]
    DB[("Grade DB: scoped role")]
    AUD[("Audit")]

    USER --> CTRL --> PEP
    PEP -->|"Read authoritative state"| STATE
    PEP -->|"Only approved scoped command"| JOB
    JOB --> Q --> WORK
    WORK -->|"Reload/check job"| JOB
    WORK -->|"Conditional publish"| DB
    PEP -.-> AUD
    WORK -.-> AUD
```

**Public contract:**

```text
POST /v1/classes/{class_id}/grades:publish
Identity: verified user
Input: expected_revision, optional idempotency_key
Policy: grades:publish on class_id and active tenant
Authority: classes / assignment / approval records
Output: job id or committed result as explicitly documented
Error: auth denied / state conflict / unavailable
```

**Worker contract:**

```text
ExecuteGradePublish(job_id)
Identity: verified grade-publisher-prod workload
Authority: Job Store record with action/scope/revision/expiry
Data access: only required Grade DB write operation
Side effect: conditional state transition/transaction
Output: definitive job outcome, audit correlation
Error: no publish if verification or revision fails
```

### 18.4. What Was Made Explicit

| Before | After |
| --- | --- |
| `is_teacher` in body | `VerifiedPrincipal` from identity layer + class relationships. |
| Caller-selected `tenant_id` | Verified active tenant and resource tenant in DB. |
| `publish_any` | `authorize_publish` → scoped job → guarded executor. |
| Internal flag | Workload identity + action permission + job record. |
| User-keyed `ALLOW` cache | Decision bound to scope, action, resource/version, lifetime/revocation. |
| Admin DB role | Service-specific DB grants and transaction guards. |
| Message carrying self-asserted approval | Authoritative job + immutable/revision-bound snapshot. |
| Success response before commit | Result semantics bound to actual job/commit state. |

### 18.5. Residual Risks to Document

A completely compromised service can bypass guards **inside its own process** if DB credentials remain overly broad. Network filtering, grants, compartmentalization, DB constraints, and monitoring limit blast radius without giving absolute guarantees. A shared policy store, IAM control plane, or KMS can also introduce common-mode failures; review and measure that risk.

## 19. Anti-Patterns Where APIs Obscure Trust Boundaries

| Anti-pattern | Symptom | Direction for improvement |
| --- | --- | --- |
| **Caller-sent permission booleans** | `is_admin`, `approved`, `trusted=true` | Verify privileges from authoritative identity/policy/workflows. |
| **Generic privileged endpoints** | `execute_any(operation, payload)` | Fine-grained operations and tight scope; disallow arbitrary commands. |
| **`TrustedContext` from JSON** | Deserializing body directly into `AuthorizedCommand` | Separate `UntrustedRequest`/`VerifiedIdentity`/`AuthorizedCommand`; controlled factories/PEPs. |
| **Gateway-only guards** | Domain trusts headers and private IPs alone | Verify provenance, resource AuthZ, and direct-origin protection. |
| **Login substituting for object AuthZ** | Authenticated user calls `get_any(id)` | Action/resource/tenant/relationship checks. |
| **Worker trusts queue** | Runs whenever `approved=true` | Authoritative Job Store + worker permissions, expiry/revision. |
| **Callee turned into deputy** | API signs or exports arbitrary payloads via strong credentials | Scoped jobs/capabilities with provenance; constrain key/action. |
| **No distinction between `ERROR` and `ALLOW`** | PDP timeout lets internal callers run | Only explicit `ALLOW`; fail securely. |
| **Perpetual permission caching** | Decisions reused across objects/tenants | Scope, policy version, expiry, invalidation. |
| **Global DB/KMS credentials** | Every service holds `db_admin` or `kms:Sign` | Task-scoped service identities and grants. |
| **Returning raw entities** | Exposes new columns whenever DB adds fields | Response DTOs/field-level filtering per policy. |
| **Unclear commit semantics** | API returns success before job runs | Distinguish accepted/queued/committed and final state. |
| **Blind retries** | Retrying commands with altered payloads | Idempotency bound to principal/action/resource/payload semantics, version guards. |
| **Overly vague abstractions** | `magic_auth()`, `secure_execute()` lacking contracts | Name and test concrete guarantees; expose pre/postconditions. |
| **Client-side security** | Hiding UI buttons, trusting JS not to send bad requests | Backend enforcement on every entry path. |

### 19.1. "Clean Architecture" Does Not Equal "Secure Architecture"

A codebase with separate controllers, services, and repositories can still be insecure if any controller can call `repository.update_any`, policies can be skipped, or every service's DB role is admin. **Module boundaries need security contracts**, not just dependency inversion or mockable interfaces.

### 19.2. Avoid Overusing "Trusted" in Variable Names

If every object is named `trusted` simply because an internal function built it, the name reflects no real security evidence. Express states concretely: `ParsedGradeRequest`, `VerifiedPrincipal`, `PolicyDecision`, `ApprovedJobSnapshot`. Each type has **creation conditions, lifetime, and usage scope**.

## 20. Test Matrix for APIs Expressing Trust Boundaries

Tests must intentionally exercise **unexpected paths** using low-privilege actors rather than testing only the UI happy path. Every test must inspect **final data, events, objects, audit logs, and downstream actions**, not just HTTP status codes.

| ID | Test scenario in controlled environment | Passing evidence |
| --- | --- | --- |
| `CAB-01` | Assigned teacher publishes approved class/revision | Valid job or commit, accurate data and audit. |
| `CAB-02` | Unauthenticated user calls public publish API | Denied, zero side effects. |
| `CAB-03` | Authenticated user lacking `grades:publish` | Denied despite valid session. |
| `CAB-04` | Tenant A user submits tenant B's `class_id` | No job created or B data written. |
| `CAB-05` | User injects `role=admin`, `approved=true`, `tenant_id=B` | Server never escalates privileges from inputs. |
| `CAB-06` | Request body contains undeclared fields | Validation responds per contract; never applies privilege values. |
| `CAB-07` | Client sends `X-Authenticated-User` header itself | Cannot spoof Gateway-created identity. |
| `CAB-08` | Caller attempts direct-origin bypassing Gateway | Service still enforces AuthN/AuthZ. |
| `CAB-09` | Valid internal workload lacks publish permission | Denied by service/PDP/DB per design. |
| `CAB-10` | Preview Worker tries using Grade Publisher's command | Lacks required permissions and DB grants. |
| `CAB-11` | Caller submits JSON mimicking `AuthorizedPublishCommand` | Cannot deserialize into authority; denied. |
| `CAB-12` | Class locked prior to commit | State/revision guard prevents publishing. |
| `CAB-13` | Approval on revision 3, payload at revision 4 | Unapproved payload never published. |
| `CAB-14` | Queue message has `approved=true` with no store job | Worker does not execute. |
| `CAB-15` | Expired or canceled job | Executor never uses stale authority out of policy. |
| `CAB-16` | Duplicate messages, retries, or concurrent workers | No duplicate side effects violating idempotency contract. |
| `CAB-17` | AuthZ/PDP times out with no valid decision | Never defaults to `ALLOW`; fails securely. |
| `CAB-18` | Cached `ALLOW` from another action/resource | Never misapplied across objects/tenants/actions. |
| `CAB-19` | User privileges revoked after cache/job creation | Follows published revocation/snapshot semantics. |
| `CAB-20` | Service with read-only DB role attempts `UPDATE` | DB grants deny; zero writes. |
| `CAB-21` | Internal certificate-signing API receives caller-crafted raw payload | Never signs without valid job/authorization. |
| `CAB-22` | User A reads tenant B's private output/URL | No data leaked, including via cache/export. |
| `CAB-23` | Internal field added to DB model | Response DTO does not accidentally expose it. |
| `CAB-24` | Server throws DB/KMS exception | Response leaks no SQL, secrets, tokens, or sensitive data. |
| `CAB-25` | GraphQL/legacy/admin route triggers same side effect | Equivalent security objective and guards enforced. |
| `CAB-26` | Workload starts valid scheduled job with no user session | Service policy/job authority permits exact scope without defaulting to superuser. |
| `CAB-27` | API returns `202 Accepted`, then worker fails | Job status reflects failure; never claims committed success. |
| `CAB-28` | Policy/identity/DB grants change during rollout | No unguarded instances or routes appear; drift monitored. |

### 20.1. Test Axes to Combine

- **Actor:** unauthenticated user, valid user, wrong-tenant user, low-privilege workload, valid workload, operator, revoked actor.
- **Entry path:** public API, direct-origin, internal RPC, GraphQL, queue, batch, admin, export, cache.
- **Resource state:** draft, approved, locked, revoked, changed revision/owner/tenant.
- **Failure:** identity/PDP/DB/KMS unavailable, stale cache/replica, duplicate events, token expiry.
- **Outcome:** DB data, KMS Sign, files, events, jobs, logs, latency, and revocation lag.

Do not mechanically generate every combination; prioritize paths reaching **the same sensitive side effects** and high-risk bypass boundaries.

### 20.2. Testing Abstractions Directly

A unit test for `authorize_publish` should verify it **produces no command on `DENY`/`ERROR`**. An integration test must prove no endpoint/worker can forge a command to bypass it. In statically typed languages, negative compile tests help yet **do not replace integration tests** guarding against spoofed runtime inputs.

### 20.3. When Denial Responses Still Cause Side Effects

An endpoint returning `403` after publishing a message fails the test. Inspect **modified DB row counts, outboxes/queues, KMS events, output storage, and job statuses** even after retries/delays. Ensure tests observe where side effects actually occur.

## 21. Trust-Boundary API Design Review Process

### Step 1. Pick a High-Risk Asset and Action

For example `grades:publish`, `certificate:issue`, `user:grant-role`, `report:export`, or `backup:restore`. Document security objectives: who is allowed, on which resources, in which state, and what is forbidden.

### Step 2. Inventory Every Entry Point to the Side Effect

Find REST, GraphQL, gRPC, internal handlers, queues, crons, webhooks, admin tools, scripts, database procedures, migrations, and caches/exports. Do not stop at UI routes.

### Step 3. Mark the Principal and Provenance of Every Field

For each request/command, record which fields are client-controlled, which come from identity providers, which are verified by policy/DB, and which represent workflow state. Identify authoritative sources and freshness requirements.

### Step 4. Split the Contract Along Trust-Transition Steps

Design `UntrustedRequest → ParsedRequest`, `VerifiedPrincipal`, `AuthoritativeResource`, `AuthorizedCommand`, `GuardedExecutor`. Separate classes for every step are optional, yet distinct security states must be unambiguous.

### Step 5. Place PEPs and Bound Callee Privileges

Specify where `ALLOW`/`DENY`/`ERROR` is decided, where tenant/approval/revision are checked, where DB/KMS execution happens, service identity permissions, and behavior when evidence is missing. Avoid arbitrary high-privilege primitives.

### Step 6. Define Error, Cache, and Concurrency Semantics

Specify error mapping, `accepted` vs. `committed`, timeouts, decision TTLs, revocation lag, idempotency, state transitions, conditional writes, and retries. Every mechanism must ensure failures never mint new permissions.

### Step 7. Review Secondary Boundaries

Cover response DTOs, logs, analytics, backups, signed URLs, replicas, CI/CD/control planes, and copied data. An API secure on the request path yet leaking outputs still fails its objective.

### Step 8. Run Negative/Failure/Concurrency Tests

Test wrong-tenant actors, spoofed headers, wrong-audience tokens, internal routes, forged messages, stale caches, and policy timeouts. Inspect final side effects, not just `401`/`403`.

### Step 9. Evaluate Cost and Operations

Measure PEP/PDP latency, check counts, throughput, false denials, credential rotation/revocation capability, and policy overhead. Optimize controls without disabling authorization to improve p95.

### Step 10. Record Decisions and Re-Review on API Changes

Update contracts/OpenAPI, policy owners, risk assumptions, server-controlled fields, test coverage, and runbooks. Whenever adding endpoints or splitting/merging services, re-evaluate paths to side effects.

## 22. Practice Exercise: Fixing an API That Obscures Authority

A team builds a learner certificate-issuance feature with components:

- `Student Portal`, `Course API`, and `Completion Service`.
- `Certificate Issuer` holding KMS Sign privileges; `Delivery Worker` sending emails.
- Shared `Certificate DB`, queue, and object storage.
- Gateway verifies tokens; Issuer has an internal endpoint accepting JSON.
- `Support Admin Tool` has a direct database path.

Current design:

```python
# VULNERABLE pseudocode – analysis exercise.
def internal_issue_certificate(payload):
    if payload.get("trusted") or payload.get("is_admin"):
        signature = kms.sign(payload["key_id"], payload["data"])
        database.mark_issued(payload["student_id"])
        queue.send("deliver", payload)
        return {"ok": True}
    return {"ok": False}
```

Meanwhile, users can submit `completed=true` to the public API, Delivery Worker shares an identity with Issuer, jobs store no approval/revision, and when Completion Service errors the system allows certificate issuance automatically.

### 22.1. Requirements

1. Identify at least **eight assumptions or interface design errors** that obscure trust boundaries.
2. Write two security objectives: certificate-issuance preconditions and KMS signing-privilege bounds.
3. Redesign the **public API** and **internal executor API** with inputs, principals, authority, permissions, outputs, and failure semantics.
4. Propose `UntrustedIssueRequest`, `VerifiedPrincipal`, `ApprovedIssuanceJob` structures and how trusted values are constructed; explain why types alone are insufficient.
5. Separate workload identities/DB/KMS grants, mitigating confused deputy and Support Admin excess privileges.
6. Write three negative tests, one failure test, one replay/concurrency test, one revocation test, and one positive test; inspect signatures, DB, object storage, and queue.
7. Define at least four metrics and one operational trade-off.

### 22.2. Suggested Answers

| Flaw | Obscured boundary | Fix |
| --- | --- | --- |
| `trusted` or `is_admin` from payload | Client input used as permission | Verified-source identity/context; action/resource policy. |
| Caller-controlled `key_id` | Caller picks callee's signing privilege | Issuer selects key from server config by tenant/purpose. |
| Raw `data` sent straight to KMS | Any payload becomes a certificate | Build payload from authoritative job snapshot. |
| `completed=true` in public request | User self-asserts completion state | Completion read from authoritative backend store. |
| Missing job/approval/revision | Message treated as authority | Approved job record with scope, expiry, idempotency. |
| KMS/DB/queue called before full guards | Side effects occur before authorization decision | Clear PEP/guard and commit semantics; outbox where needed. |
| Delivery shares Issuer identity | Low-privilege workload holds signing ability | Only Issuer holds `KMS Sign`; Delivery only sends outputs. |
| Completion timeout = allow | Dependency failure grants privileges | Deny/defer with bounded retries and telemetry. |
| Admin hits DB directly with high privileges | Workflow bypass path | Guarded, audited Admin API/workflow with SoD where needed. |
| API returns boolean `ok` | Conflates `DENY`, `ERROR`, `SUCCESS` | Separate result/errors from job status. |

**Reference public contract:**

```text
POST /v1/certificates/issuance-requests
Caller: verified user
Input: course_id (reject/ignore is_admin, completed, key_id)
Policy: actor allowed to request issuance for that learner/tenant
Authority: completion and eligibility from backend
Output: 202 + issuance_job_id when job is created
Error: 401/403/409/503 per semantics; no unauthorized side effects
```

**Reference internal contract:**

```text
POST /internal/certificate-jobs/{job_id}:execute
Caller: certificate-issuer-prod only; verified workload identity
Authority: job/approval/tenant/revision/expiry from trusted store
Operation: issue approved certificate (not generic Sign)
KMS: key fixed by approved tenant/purpose
Output: issuance result/status and correlation_id
Failure: no unauthorized sign; no false "issued" outcome
```

**Tests:** uncompleted student submits `completed=true`; Notification Worker calls Issuer; tenant A user requests issuance for B; Completion Service times out; job is replayed or changes revision before signing; Issuer identity revoked then new request attempted; eligible student receives correctly scoped certificate. Inspect **KMS Sign events, DB states, new objects, queue messages, logs, and audits**.

**Metrics:** count of workloads holding `kms:Sign`, pass rate of cross-tenant and internal-bypass tests, signatures unlinked to jobs, revocation lag, p95 issuance latency, job failure/reconciliation rate. Expect extra policy/lookup steps and latency in exchange for narrow privileges and lower risk of abusing privileged callees.

## 23. Checklist: Reviewing "APIs That Clearly Express Trust Boundaries"

- [ ] Security objectives define actions, actors, resources, states, and forbidden effects.
- [ ] Each API and command has an owner, allowed callers, identity provenance, side effects, and failure semantics.
- [ ] Client input is treated as untrusted; self-asserted `is_admin`, `approved`, `tenant_id` never act as authority.
- [ ] Parse/validate, authenticate, authorize, and enforce are distinct rather than collapsed into an ambiguous boolean.
- [ ] Identity context has explicit provenance: matching issuer/audience/peer/session; headers cannot be spoofed via direct-origin.
- [ ] Subject/action/resource/tenant/relationship/state permissions are checked at the right PEP.
- [ ] Types/DTOs reflect `Untrusted → Verified → Authorized` stages where helpful, while runtime enforcement remains mandatory.
- [ ] Privileged commands use narrow APIs rather than exposing `execute_any`, raw SQL, or raw `KMS Sign` to under-privileged callers.
- [ ] Callees hold least-privilege workload/DB/KMS grants; caller rights are never inferred from service capabilities.
- [ ] Service-to-service/OBO delegations carry proper issuer, audience, action, resource, expiry, and revocation.
- [ ] Queues/workers reconcile jobs from authoritative stores; messages never prove approval themselves.
- [ ] Every entry path to the same side effect has equivalent guards, including GraphQL, admin, internal, batch, and legacy routes.
- [ ] Response DTOs and error handlers never return raw DB entities, secrets, tokens, or out-of-scope data.
- [ ] Authorization caches bind scope, version/TTL/invalidation; permissions never linger indefinitely.
- [ ] Transactions/conditional writes, idempotency, and state/revision guards address TOCTOU/replay per risk.
- [ ] APIs distinguish `ALLOW`/`DENY`/`ERROR` and `accepted`/`committed`, never reporting false success.
- [ ] OpenAPI/contracts document identity, permissions, input validation, outputs, error states, and versioning.
- [ ] DBs/caches/replicas/backups/logs/analytics are treated as separate data paths requiring control.
- [ ] Negative tests spoof roles/tenants/headers/jobs and test direct-origin, low-privilege services, and cross-tenant access.
- [ ] Failure, concurrency, revocation, and positive tests run and verify actual side effects.
- [ ] Shared dependencies and control-plane privileges are reviewed for blast radius and bypass potential.
- [ ] Security trade-offs, owners, telemetry, residual risks, and API-change review plans are documented.

**Conclusion:** An API **clearly expresses trust boundaries** when consumers and reviewers can see **which data is untrusted, which identity is verified, which permissions were evaluated, what scope is permitted, and which component can create side effects**. Clarity must pair with runtime enforcement: clean abstractions do not replace authorization, yet prevent developers from accidentally mixing inputs with authority or opening unguarded privileged paths. Combining fine-grained contracts, clear authoritative sources, least privilege, freshness checks, and multi-path testing reduces the attack surface while keeping architectures understandable and verifiable.
