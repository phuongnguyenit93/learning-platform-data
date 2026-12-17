# Where Should Authorization Be Designed

## 1. Can a Single Check at the API Gateway Protect the Gradebook?

A multi-school learning platform has the following flows:

- Instructors use the web app to edit grades for the classes they are assigned to.
- Workers import CSVs, grade submissions, and export reports via a queue.
- GraphQL serves the mobile app; a legacy REST API is still active.
- A report download path returns files from object storage.
- Microservices communicate via mTLS and an API Gateway.

The design team placed a `role=teacher` check at the Gateway and let backend services "trust the internal network." The approach looks centralized: you only need to change the Gateway when adding a new policy. However, three problems later emerge:

1. An instructor from **School A** sends a `gradeId` belonging to **School B**: the Gateway sees the teacher role and lets it through.
2. A worker consumes an old message after the requester's permissions have been revoked: the queue flow does not go through the Gateway.
3. A user downloads a file using a guessable `reportId`: the Gateway only requires login and does not know whom the report belongs to.

The Gateway checked a **subject attribute**, not the **permission to perform an action on a specific resource at execution time**. The bug is not just in the authorization expression; it lies in the decision of **where to place authorization**.

A secure design answer is not "only on the frontend," "only at the Gateway," "only in the database," or "call the PDP on every line of code." Instead:

> **Define policy where its owner and trusted data sources reside; enforce controls on every path leading to sensitive actions or assets, as close to the point of permission use as possible; add guardrails at other layers to limit bypass paths and the blast radius of bugs.**

That is the focus of **"Where Should Authorization Be Designed"**, in the **Authorization design** chapter of the `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES` module. This lesson applies **least privilege**, **secure defaults**, **defense in depth**, **fail secure**, identifying trust boundaries, and reducing attack surface before implementation.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish **where policy is defined**, **where decisions are evaluated**, **where decisions are enforced**, and **where data permissions are constrained**.
2. Explain why the Gateway, middleware, frontend, or a single role check is **not sufficient** for object-level authorization.
3. Place **Policy Enforcement Points (PEPs)** at use cases, APIs, workers, download paths, and places with side effects; coordinate with a **Policy Decision Point (PDP)** and trusted policy sources.
4. Design permissions around actor–action–resource–context, protecting tenant/row/field boundaries and list queries.
5. Handle asynchronous commands, service-to-service calls, caching, permission revocation, TOCTOU, and `DENY/UNAVAILABLE` states.
6. Build a test matrix, runtime evidence, and architectural decisions ensuring **there are no unauthorized access paths via alternative APIs**.

## 2. "Where" Involves Four Distinct Decisions

When asking "where should authorization be placed?", first separate four responsibilities:

| Responsibility | Question | Example |
| --- | --- | --- |
| **Policy ownership** | Who defines rules, exceptions, scope, and expiration? | Gradebook business owner and security team |
| **Policy decision (PDP)** | Which component evaluates actor/action/resource/context? | Policy module in a monolith or a PDP service |
| **Policy enforcement (PEP)** | Which component **actually blocks** the operation if disallowed? | Use case, API handler, worker, download service |
| **Data/runtime guardrails** | If the PEP or application fails, what do lower layers restrict? | DB grants/RLS, bucket IAM, queue ACL, network policy |

A **single logical policy source** can serve multiple PEPs. Centralizing policy definition **does not** mean putting all enforcement into a single proxy.

Conversely, having multiple checkpoints does not mean allowing each controller to assemble different `isTeacher && sameTenant` expressions on its own. Policies must have **consistent semantics, versioning, and tests**; PEPs must pass the exact action and resource of the operation.

### A Short Principle

```text
Policy     = conditions under which access is allowed (managed where authority resides).
PDP        = evaluates policy for a specific request.
PEP        = enforces the decision before data access or side effects occur.
Guardrails = limits damage if code, policy, or call paths are wrong.
```

## 3. How Does Authorization Differ from Authentication and Validation?

An API can authenticate well and still have authorization vulnerabilities.

```text
Authentication:
  Is the caller really teacher-A?

Authorization:
  Is teacher-A allowed grades.edit on grade-B-9 at this moment?

Input validation:
  Is newScore the right type, scale, and format?

Business invariants:
  Is the grade still in an editable state or already published?

Data enforcement:
  Is the write operation constrained to the right tenant/grade/version?
```

These checks work together, but one check cannot replace all the others. A validly signed JWT does not prove an instructor is assigned to a class; a valid `gradeId` does not prove permission on the grade; a valid score from 0 to 100 does not allow an outsider to alter the gradebook.

**Application-layer authorization** often needs to know user–class–tenant relationships and business state. **Authentication at the Gateway** can provide a trusted identity, but it does not automatically provide all the authorization relationships required.

## 4. Decision Model: actor – action – resource – context

A permission decision should answer a concrete question:

```text
Can(
  actor = teacher-A,
  action = grades.edit,
  resource = grade-91 in course-X / tenant-A,
  context = assignment is active,
            grade state is DRAFT,
            no relevant suspension or lock,
            timestamp and policy version
)?
```

### Required Components

| Component | Trusted Source | What to Avoid |
| --- | --- | --- |
| **Actor/subject** | Verified session/token, service identity, or valid delegation contract | Self-asserted `req.body.userId`, `X-User-Id` |
| **Action** | Defined by the use case/endpoint, e.g., `grades.edit` | Caller choosing a lighter action like `grades.view` for a write operation |
| **Resource** | Record loaded from an authoritative source, bound to owner/tenant | Treating an ID known to the caller as proof of permission |
| **Context** | Assignment relationships, state, time bounds, environment | Arbitrary role/tenant/cached `ALLOW` from the client |
| **Decision** | PDP according to approved policy | Booleans fabricated by a controller or payload |

### Distinguishing Proposals from Truth

A `courseId` sent by the client is a **proposed resource**. The server must look up this record, determine its tenant, and verify permission relationships. A `tenantId` sent by the client, if present, is only a **requested context selector**, not a claim of granted authority in that tenant.

In a multi-tenant environment, a user may legitimately belong to multiple tenants. Selecting an "active tenant" must still be verified against memberships and resources, rather than taking a value from a cookie/localStorage and treating it as authority.

### How Authorization Models Affect Data Needed by the PDP

- **RBAC (Role-Based Access Control):** roles grant permission sets according to policy; `teacher` is an initial attribute, not sufficient by itself to access every class.
- **ABAC (Attribute-Based Access Control):** decisions are based on trusted attributes of the actor, resource, and context such as `DRAFT` state, tenant, or validity window.
- **ReBAC (Relationship-Based Access Control):** actor–resource relationships such as currently instructing class X, owning report Y, or being delegated on object Z.

A policy can combine all three models. **Choosing a decision model does not replace placing PEPs in the right places**: a very accurate ReBAC rule is still useless if a legacy API goes straight to the DB and bypasses it.

## 5. Mapping Trust Boundaries and Points of Permission Use

```mermaid
flowchart LR
    U["Browser / Mobile: untrusted caller"] --> GW["Gateway: TLS, authn, routing"]
    GW --> API["REST / GraphQL adapter"]
    API --> UC["Business use case + PEP"]
    UC --> PDP["PDP: policy by action/resource"]
    PDP --> AUTH[("Role, membership, assignment, state")]
    UC --> REPO["Scoped repository"]
    REPO --> DB[("Grade DB: grants/RLS, constraints")]
    UC --> JOB[("Job store")]
    JOB --> Q[("Queue: job ID")]
    Q --> W["Worker: PEP at execution"]
    W --> PDP
    W --> DB
    W --> S[("Private report storage")]
    U --> DL["Download API + PEP"]
    DL --> PDP
    DL --> S
    GW -.->|"Does not decide grade permissions alone"| DB
    API -.->|"Does not bypass PEP via admin DB"| DB
```

Places with arrows pointing to the DB, queue, object storage, or state-changing commands are **points that require control**. Every sensitive execution path must pass through the appropriate policy, including paths that do not originate from HTTP.

### Flow Design Principles

1. Before reading or modifying data, the subject/delegation and requested object must be known.
2. Before any side effect, there must be a valid decision for the **exact action and resource**.
3. Enforcement points must not be bypassable through another API, worker, or repository.
4. Paths down to the DB/storage must minimize privileges by workload and data to limit damage when upper-layer logic has bugs.

## 6. Frontend: UX Control Only, Not a Trust Boundary

The frontend may hide the **Edit Grade** button if the user is not assigned, or hide **Export Report** when they lack permission. This improves UX and reduces accidental actions, not trusted security control.

Users can:

- Call the API directly via HTTP tools, bypassing the UI.
- Modify JavaScript running in the browser.
- Send arbitrary `role=admin`, `isApproved=true`, or `tenantId`.
- Change `gradeId` in the URL or body to access another record.
- Use a mobile/SDK/legacy client version that does not go through UI logic.

**The frontend is allowed to ask the backend about visibility capabilities**, but permission decisions used to read/write data must be enforced by the server. If the UI caches permissions, it might show a button briefly out of date; the server must still block unauthorized operations.

## 7. Gateway: Authentication and Coarse Policy, Not All Business Permissions

The API Gateway is an appropriate place to:

- Enforce TLS and verify tokens/sessions per contract.
- Filter invalid requests at the wire, size, and rate-limit levels.
- Control caller origin, workload identity, or coarse route/service permissions.
- Block early certain actions clearly outside the caller's scope.
- Standardize passing identity down to backends through a protected mechanism.

However, the Gateway usually **does not have complete knowledge** of which class a grade belongs to, whether the class is locked, whether the instructor is still assigned, whose report it is, or whether a permission was just revoked. Trying to push all business relationships out to the Gateway tends to introduce stale caches, DB coupling, and bypass paths.

### Wrong Model

```text
Gateway:
  valid token AND role=teacher -> ALLOW all /api/grades/*

Backend:
  trusts every request from gateway, runs UPDATE by gradeId from body.
```

### Better Model

```text
Gateway:
  authenticates principal, protects channel, blocks routes caller may not call.

Grades use case:
  loads grade and tenant from authoritative DB;
  verifies actor's grades.edit permission on this grade;
  checks state/version; only then writes.
```

**Gateway authorization is one layer of defense** when fitted to an appropriate model. It should not be used as the sole proof of access to sensitive resources.

## 8. Controller/Middleware: Entry Points Must Invoke the Right Use Case

A controller knows the route, HTTP method, and authenticated principal. It should:

1. Validate input against schema, size limits, and format.
2. Extract the authenticated principal from trusted middleware.
3. Call the right **use case with fixed action and policy**.
4. Translate results into HTTP statuses without leaking out-of-scope data.

### Anti-Pattern: Each Controller Assembles Rules Itself

```ts
// ANTI-PATTERN: authorization logic diverges across routes.
if (actor.role === "teacher" || body.tenantId === actor.tenantId) {
  await gradeDb.update(body.gradeId, body.score);
}
```

A single wrong `OR` is enough to grant unintended access; `body.tenantId` is also unauthoritative input. Another route might use `AND` or forget state conditions.

### Design Direction

```ts
// HTTP adapter only calls the use case, does not decide rules itself.
const body = UpdateGradeBodySchema.parse(req.body);
const principal = getVerifiedPrincipal(req);
const result = await updateGradeUseCase.execute(principal, {
  gradeId: req.params.gradeId,
  newScore: body.newScore
});
```

This is an illustrative snippet; `getVerifiedPrincipal` must have a trusted verification and provenance mechanism, not taking identity from the request body. Calling a use case **does not automatically guarantee security** if public raw DB paths remain open to bypass it.

## 9. Use Case/Application Service: The Most Important Enforcement Point

For many applications, **the use case is a very suitable place to enforce business authorization** because it knows:

- The **actual action** being performed (`grades.edit`, `grades.export`, `reports.download`).
- The specific resource loaded from an authoritative repository.
- The authenticated subject and context.
- Which side effects are about to happen: DB writes, publishing events, creating files, calling other services.

This is not a mandate that "all checks must live in one service class." Systems have many ways to organize code; the goal is to **place the PEP at a layer that all paths executing sensitive business operations must pass through, and that is hard to bypass**.

### Use Case Contract

```text
updateGrade(actor, gradeId, newScore)
  -> load grade within the right tenant/resource
  -> authorize(actor, "grades.edit", grade, context)
  -> check state invariants + input data
  -> conditional, scoped write
  -> audit outcome without logging secrets
```

For a report export task:

```text
requestGradeExport(actor, courseId)
  -> authorize(actor, "grades.export", course, context)
  -> create verified job scope
  -> publish safe event reference

processGradeExport(jobId, workloadIdentity)
  -> verify workload and job permissions at the prescribed time
  -> read properly scoped data
  -> store private report
```

**Placing authorization in the use case unifies logic across REST, GraphQL, CLI, and workers** when these paths genuinely share a protected business API.

## 10. Domain/Entity: Preserves Invariants; Authorization Does Not Always Belong in the Entity

The domain model understands rules such as:

- Scores must fall within the grading scale.
- Published grades cannot be modified through ordinary commands.
- A `SUBMITTED` state must be reviewed before `PUBLISHED`.
- A `CANCELLED` export job cannot be re-run through normal paths.

These are **business invariants** or transition rules. Domain entities do not necessarily know about JWTs, sessions, mTLS identities, tenant membership structures, or system-wide authorization policies.

### Clear Distinction

```text
Authorization:
  Does the actor have permission to invoke grades.edit for this grade?

Domain invariant:
  Is the grade in a state that permits score editing?

Persistence guard:
  Can we UPDATE the exact grade/tenant/version at commit time?
```

A command like `grade.proposeScoreChange(nextScore)` can enforce invariants inside the entity; **the use case must check authorization before invoking the command**. A domain-centric system may use domain services or policy objects, but it still must resolve actor/resource/context and explicit bypass paths.

### When Should Part of a Rule Go into the Domain?

When a rule is a **stable property of the business** and must remain invariant across every caller, placing it in the domain can be beneficial. For example, "do not edit published grades via regular edit commands" is an invariant. However, "is instructor A still assigned to class X at 10:00?" usually requires up-to-date relationship/policy sources, making it better suited for the application/policy layer.

## 11. PDP – PEP – Policy Administration Point: Where to Place and How to Coordinate?

A policy architecture typically distinguishes:

| Component | Role | Evaluation Point |
| --- | --- | --- |
| **PDP** | Evaluates permission requests from policies and attribute data | Correct subject/action/resource/context |
| **PEP** | Enforces `ALLOW/DENY` at access paths | Does not proceed without a valid `ALLOW` |
| **PAP / policy administration** | Manages, reviews, versions, and publishes policies | Do not allow ordinary callers to write grant rules themselves |
| **PIP / attribute source** | Supplies memberships, ownership, states, relationships | Trustworthiness and freshness of data |

A PDP **does not have to be a network service**. It can be an internal function/module in a modular monolith, a sidecar, a version-controlled policy library, or an out-of-process service. Evaluate based on consistent governance needs, latency, availability, and deployment capabilities.

### Placement of Policy

```mermaid
flowchart TD
    PAP["Policy owner / review / version"] --> PDP["PDP: evaluate policy"]
    PIP[("PIP: role, relation, state, tenant")] --> PDP
    HTTP["HTTP use case PEP"] --> PDP
    WORK["Worker PEP"] --> PDP
    DOWNLOAD["Download PEP"] --> PDP
    HTTP -->|"ALLOW + invariant"| DB[("Data guardrails")]
    WORK -->|"ALLOW + valid job"| DB
    DOWNLOAD -->|"ALLOW"| STORE[("Private storage")]
    HTTP -.->|"DENY/UNAVAILABLE: no side effect"| STOP["Reject/defer"]
    WORK -.->|"DENY/UNAVAILABLE: no side effect"| STOP
```

**Unified policy logic** + **multiple PEPs where protection is needed** is usually easier to govern than the two extremes: a single gateway carrying everything or every controller writing different rules.

## 12. Choosing Where to Deploy the PDP: Three Common Models

| Model | Benefits | Risks and Costs |
| --- | --- | --- |
| **In-app policy module** | Close to data/use cases, fewer network hops, easy transactions in a monolith | Policy changes require version management across services if replicated |
| **Centralized PDP service** | Single place to manage many policy types, dedicated audit and review | Latency, availability, stale cache, dependency, and policy blast radius |
| **Distributed policy bundle/sidecar/engine** | Decisions close to PEP, can reduce network latency | Bundle/version drift, rollout governance, local data policy, freshness |

There is no single right choice for every organization. The deciding questions are:

- How many services, tenants, and actions exist?
- How frequently do policies change?
- Where does the data used to make permission decisions live?
- How quickly must permission revocation take effect?
- Must services continue operating when connectivity to a central PDP is lost?
- Who has permission to modify policies and audit changes?

**Do not trade a code consistency problem for a consistency problem across multiple cached policy copies** without a distribution, versioning, and rollback strategy.

## 13. Repository/Database: Data Guardrails, Not a Substitute for All Semantics

The DB can enforce:

- `SELECT`, `UPDATE`, `DELETE` privileges by role/identity.
- Row-level security (RLS) when supported by the DBMS.
- Scoped views/procedures as appropriate.
- Constraints, foreign keys, conditional updates, and optimistic versioning.
- Separation of workload identities and credentials.

This is **essential defense in depth**: a route that misses a `tenantId` condition should not by itself expose the entire dataset.

### Yet the DB Does Not Always Know Business Logic

Rules such as "an instructor may export grades for class X when they have an unexpired assignment, the class is unlocked, and the report has been approved" can span multiple services, sessions, and policies. Do not assume a `WHERE tenant_id = ?` clause replaces the entire permission decision.

### Splitting into Two Layers

```text
Application PEP:
  actor + action + resource + context -> ALLOW?

Data access:
  only read/write permitted rows/columns;
  use DB grants/RLS/conditional writes to limit bypass paths.
```

A correct RLS policy also needs to be **verified with actual runtime roles/connections**. Table owners, superusers, or roles with `BYPASSRLS` may behave differently from restricted application roles. Putting policies in SQL while letting every service connect as a DB admin is not a least-privilege design.

## 14. Object-Level Authorization: Failure Points Often Lie Behind the Gateway

**Broken Object Level Authorization (BOLA)** / IDOR vulnerabilities occur when an API permits operations on a resource that the subject is not authorized for, simply because the caller knows or can guess the ID.

Anti-pattern:

```ts
// ANTI-PATTERN: role is right, grade's relationship to actor is not checked.
if (actor.role === "teacher") {
  return gradeRepository.getById(req.params.gradeId);
}
```

Caller `teacher-A` can try a real `gradeId` belonging to `school-B`. Random UUIDs make guessing IDs harder, but **they do not replace authorization**.

### Proper Design Direction

1. Authenticate the actor from a server-side source.
2. Look up the resource within scope and verify tenant/owner/course relationships.
3. Evaluate `grades.view` or `grades.edit` for the exact action.
4. Return permitted projections/fields; prevent hidden discrepancies between in-scope and out-of-scope resources per contract.
5. Perform scoped reads/writes at the data layer; do not use an unconditional admin repository.

**Tests must use an existing resource belonging to another tenant.** Returning `404` for a nonexistent ID does not prove object-level authorization checks work.

## 15. Function-Level Authorization: "Which APIs Can Be Called" Is Also a Permission

Beyond specific resources, **high-privilege functions** must be controlled:

- `grades.publish` differs from `grades.view`.
- `roles.assign` differs from `profiles.editOwn`.
- `report.export` differs from `report.download`.
- `audit.readAll` differs from `audit.writeEvent`.
- `service.configChange` differs from `service.healthCheck`.

A route `POST /grades/publish` cannot be safe if it only checks whether the caller is logged in. This is the **Broken Function Level Authorization (BFLA)** failure class.

### Action Must Be Bound to the Use Case

Do not let the caller send `action: "grades.view"` in the body and use that result to run `grades.publish`. The endpoint/use case determines the action according to the actual operation; the client only sends permitted business inputs.

## 16. Field-Level Authorization: Permission to Read a Record Does Not Mean Viewing Every Field

An instructor allowed to view class submissions may not be allowed to view:

- Secrets, tokens, or account authentication details.
- Disciplinary notes reserved for authorized staff.
- Unpublished internal information.
- Profiles of individuals outside the class or tenant.

A student may view **their own published grades**, but must not view others' draft grades or internal approval metadata.

### Distinguishing Two Layers

| Layer | Question |
| --- | --- |
| Object authorization | Does the actor have permission to view this resource? |
| Field/data projection | If allowed to view, **which fields** may the actor receive? |

Example use-case DTO:

```ts
type PublishedGradeView = Readonly<{
  gradeId: string;
  score: number;
  publishedAt: string;
}>;

function toPublishedGradeView(row: GradeRow): PublishedGradeView {
  return {
    gradeId: row.id,
    score: row.score,
    publishedAt: row.publishedAt
  };
}
```

**Projection does not check object authorization by itself.** Only call `toPublishedGradeView` after the resource has been loaded and checked against the proper actor. Avoid `return {...gradeRow}` because new fields can accidentally leak through the API.

## 17. List Queries and Search Must Also Have Authorization

A system that checks permissions on `GET /grades/:id` but forgets `GET /grades?courseId=...` can still leak the entire gradebook.

Authorization for **list/search/export/count/aggregate** should be designed with:

- **Filter before pagination:** include only rows the actor is permitted to access in the result set, then apply `LIMIT/OFFSET` or cursors.
- **Count/aggregate:** totals or grouped counts can disclose data even without returning individual rows.
- **Sorting/filtering:** do not allow callers to query unauthorized sensitive metadata.
- **Export:** typically has greater impact and volume than `view`, so it may need a distinct action, quota, audit, and scope.
- **Cross-tenant joins:** scope conditions must be verified across all related tables.

### Common Mistake

```ts
// ANTI-PATTERN: paginates over all data first, filters afterward.
const page = await db.listAllGrades({ limit: 100, offset: 0 });
return page.filter(g => canView(actor, g));
```

This design not only breaks pagination; if fetching/logging/caching uses broad privileges, out-of-scope data has already entered application memory. The safe approach is to build queries scoped to **permitted boundaries at the data source**, backed by DB grants/RLS for defense in depth.

## 18. Multi-Tenant Authorization Must Be Designed Across Layers

In a multi-school platform, `tenantId` typically determines data and policy scope. Yet `tenantId` **is not a credential**: knowing a school's ID does not allow a caller to read that school's data.

### Relationships That Must Be Checked

```text
principal teacher-A
  -> membership: tenant-A (currently active)
  -> assignment: course-X belonging to tenant-A
  -> action: grades.edit
  -> resource: grade-91 belonging to course-X, tenant-A
  -> context: DRAFT + not suspended
```

Every relationship must come from authoritative data. A body `{"tenantId":"tenant-A"}` is a **scope selection proposal**, not proof that the actor belongs to `tenant-A`.

### Paths That Must Maintain Tenant Boundaries

| Path | Control |
| --- | --- |
| Create/edit/view resource | Actor membership + resource relationship + action |
| List API | Scoped at the data query, not superficially filtered in UI |
| Search/aggregate/count | Do not expose out-of-scope data or counts |
| Queue/job | Job record holds verified tenant/resource; worker does not trust `tenantId` in message |
| Download | Permission on the specific report and file scope |
| Cache | Key/TTL/invalidation prevents returning another tenant's results |
| Logs/analytics | Share only necessary data, avoid cross-tenant leakage |
| DB/storage/IAM | Narrow workload roles and object scopes per system capabilities |

**Checking tenant only at the Gateway is not enough.** A valid user in `tenant-A` can still reach a `tenant-B` object via its ID or an API that bypasses the Gateway if downstream layers do not enforce controls.

## 19. Service-to-Service: Distinguishing Workload Permissions from User Permissions

In microservices, a request may go from `api-gateway` to `grades-service` via mTLS, and then `grades-service` calls `report-service` using a service credential.

Two different authorities are involved:

1. **Service/workload authorization:** Is the `export-worker` identity allowed to call `grades.readForExport`?
2. **Business/end-user authorization:** Is instructor A's job allowed to read grades for class X in tenant A?

```text
mTLS peer identity = export-worker
  !=
  permission to read every tenant's grades.
```

### One Option for Placing Checks

- **Gateway/mesh:** authenticate workloads and restrict allowed peer routes/methods.
- **Grades service use case:** check action/resource against an active job or valid delegation.
- **Data adapter/DB:** restrict which rows and operations the workload is permitted to touch.
- **Audit:** record relevant principal/workload and actor/delegation as needed, without copying credentials.

### Confused Deputy

If `export-worker` has a DB role that reads all schools and relies only on a caller-controlled `courseId` in the request, a low-privilege user can **borrow the worker's privileges** to read unauthorized data. Authenticating that the worker is genuine does not solve this flaw.

When a service calls **on behalf of a user**, there must be an explicit propagation/delegation contract: audience, scope, action, resource, validity, and verification method. Do not blindly forward a user's bearer token to an API with a different audience or trust self-asserted `X-User-Id` headers.

## 20. Queue/Worker: Authorization Must Have Its Own Enforcement Point

When an HTTP request creates a job, an `ALLOW` decision at `t1` may no longer hold when the worker runs at `t2`. A queue can also receive duplicate, out-of-order messages or messages from another producer.

### Sound Flow

```mermaid
sequenceDiagram
    participant U as Instructor
    participant A as Export API (PEP)
    participant P as PDP
    participant J as Job store
    participant Q as Queue
    participant W as Export worker (PEP)
    participant D as Grade DB
    participant S as Private storage
    U->>A: POST export course-X
    A->>A: Authenticate user + load course/tenant
    A->>P: grades.export (actor, course-X, context t1)
    P-->>A: ALLOW
    A->>J: Create job with verified scope/actor/state/expiry
    A->>Q: Send only jobId and eventId
    Note over A,W: Permissions, state, or tenant may change before t2
    Q->>W: jobId, eventId
    W->>J: Load job from authoritative source
    W->>P: Verify job/delegation validity under t2 policy
    P-->>W: ALLOW / DENY / UNAVAILABLE
    alt ALLOW and job can be claimed atomically
        W->>D: Scoped read by tenant/course
        W->>S: Write private report, idempotent
    else DENY or cannot verify
        W-->>Q: Reject/defer; do not export data
    end
```

### No Single Timing Rule Fits Every Business Process

The system must choose explicitly:

- **Revalidate on use:** check actor permissions at the time the worker runs.
- **Bounded delegation:** the job is issued its own capability with scope, audience, and expiration, and may proceed under an approved policy.
- **Approved snapshot:** some tasks must complete based on the state finalized at `t1`, but scope and validity must be explicitly defined.

**Do not assume a boolean `approved=true` in a message grants permanent authority.** Nor should you assume every job must be canceled the instant a user's login session ends; that is a business policy choice that must be stated.

### Minimum Controls

Check producer/consumer permissions on the broker, message schema, job store, idempotency, state, expiration, workload permissions, DB/storage scope, and handling when the PDP or job store is unavailable. A message sitting in an "internal" queue is not by itself proof of authorization.

## 21. Downloads and Object Storage: Where Permission Is Granted May Lie Outside the File-Creation API

A validly generated report **does not mean** everyone who knows `reportId` is allowed to download it.

```text
requestGradeExport:
  actor A is allowed to generate a report for course X.

reports.download:
  is actor B allowed to download report R right now?
```

The two actions can have different subjects, scopes, and timing.

### Three Common Download Models

| Model | Required PEP | Risks to Evaluate |
| --- | --- | --- |
| API streams bytes | Check `reports.download` before streaming | Returning data before decision completes, bypass via another route |
| API issues pre-signed URL | Check before issuing capability; short scope/TTL per policy | URL can be shared, revocation may not be immediate |
| Storage enforces directly by principal | Appropriate IAM/resource policy and identity proof | Overbroad bucket policy, wrong prefix/tenant, shared credentials |

In all models, **object keys, report IDs, and unguessable URLs are not authorization**. A pre-signed URL is designed as a capability; it must have matching transmission policy, expiration, monitoring, and revocation capability. Do not place private reports in a public bucket when primary storage fails.

## 22. GraphQL, WebSocket, RPC, and Legacy Endpoints: Authorization Does Not Stop at REST

A protected REST API can still be bypassed through other transports:

- **GraphQL:** a query or mutation has a resolver that reads resources without calling a PEP-protected use case.
- **WebSocket:** authenticates at handshake but does not check permissions when subscribing to topics or sending events; revoked permissions continue to work.
- **gRPC:** mTLS authenticates the peer, but method authorization and object scope are missing.
- **Batch/import/CLI:** jobs run under a broad service account, skipping business logic.
- **Webhook:** a partner has a valid signature but submits jobs/resources outside its assigned scope.
- **Legacy API:** old paths still use raw repositories/DB not covered by new middleware.

### WebSocket Example

```text
Client is logged in and opens a WebSocket.
Client subscribes to "grades:tenant-B:course-X".
```

What needs checking is not just "does the socket belong to user A" but also **whether user A is allowed to receive data from that specific channel/course** and for how long they remain authorized. If permissions change while a socket stays open for hours, appropriate revalidation/expiry/event invalidation or session limits are needed.

### Shared Use-Case Path

**A use case with a clear PEP** can be invoked from multiple adapters. This reduces policy drift, but module dependencies must be constrained so no adapter calls privileged data access directly.

## 23. Admin, Break-Glass, and Operational Privileges: Need Separate Controlled Paths

"Administrator" does not mean bypassing every tenant or action. Some support/operational tasks genuinely require elevated privileges, but they should be designed as **separate capabilities and workflows**.

Example:

```text
roles.assign in tenant A
  !=
  roles.assign across all tenants.

grades.correctPublished
  !=
  ordinary grades.edit.

break-glass:
  action + actor + reason + approval/time limit + audit
  per approved policy.
```

**Do not use `req.body.skipAuth=true`, `X-Internal:true`, or a fallback service admin token** as an exception mechanism. If break-glass is needed, it must have a request, identity, scope, expiration, logging/monitoring, and commensurate controls, never activating automatically when the PDP fails.

Separation of requester and approver (separation of duties) may be necessary when modifying published grades or granting high-privilege roles.

## 24. Permissions Can Change: Caching, Revocation, and TOCTOU

A permission decision is valid at **a specific point in time and context**, not a permanent label.

```text
t1: teacher-A is assigned to course-X -> ALLOW grades.edit
t2: course-X transitions to LOCKED
t3: teacher-A sends UPDATE relying on the ALLOW cached at t1
```

If the server trusts the cached `ALLOW` without checking state/version per policy, a locked grade can be modified.

### Decision Caching

| Design Decision | Question |
| --- | --- |
| Cache key | Does it include actor, action, resource, tenant, and necessary policy context? |
| TTL | How quickly can permissions be revoked? |
| Invalidation | When membership, assignment, state, or policy changes, how is the cache cleared? |
| Scope | Can a `grades.view` result be mistakenly reused for `grades.export`? |
| Failure | When the PDP fails, may a cached decision be used or must it defer? Under what policy? |

Never let callers toggle `allowStale=true` or store `allowed:userId` as a blanket permission across all actions.

### TOCTOU on Update

```text
Check: grade is DRAFT, actor is allowed to edit.
Concurrent change: grade is published or actor is revoked.
Use: UPDATE based on stale data.
```

Use **conditional updates**, optimistic versions, transactions, policy versions, or appropriate consistency mechanisms. Checking grade state in the `UPDATE` statement protects against some races, but **does not prevent permission revocation races in another source**. If policy requires permissions to remain valid at commit time, design appropriate coordination between policy data and write operations.

## 25. Fail-Secure: Without a Trusted Decision, Do Not Permit

A decision API returning only `true/false` can hide network errors, timeouts, or missing data.

```ts
type Decision =
  | { kind: "ALLOW"; policyVersion: string }
  | { kind: "DENY"; reasonCode: string }
  | { kind: "UNAVAILABLE"; retryable: boolean };
```

### Interpretation

- `ALLOW`: all required conditions were proven within the scope and time of the decision.
- `DENY`: policy concluded the action is not permitted.
- `UNAVAILABLE`: could not evaluate completely; **not equivalent to `ALLOW`**.

| Incident | Wrong Fallback | Safe Behavior |
| --- | --- | --- |
| Identity provider unavailable | Trust self-asserted `X-User-Id` | Do not construct a privileged principal |
| PDP timeout | `catch { return ALLOW; }` | Do not execute side effects; return error/defer per contract |
| Class/tenant relationship fails to load | Rely on `tenantId` from body | Do not widen scope |
| Policy bundle missing new action | Default `ALLOW` | Deny-by-default; action and tests must be defined |
| RLS/DB policy error | Substitute admin DB connection | Do not bypass infrastructure permissions |
| Job store error | Worker trusts message `approved=true` | Defer/reject, do not export data |
| Private storage cannot be written | Store report publicly | Do not leak data |
| Stale cache | Use old `ALLOW` indefinitely | Follow designed TTL/invalidation/revocation |

**Fail-secure does not mean every error returns `403`.** Returning `503` for dependency failures can be appropriate; what is mandatory is that lacking a trusted conclusion, **no sensitive side effects are produced**.

## 26. TypeScript Example: Checking Permissions in the Use Case Before Writing

Suppose students/instructors belong to multiple tenants and grades have states `DRAFT` or `PUBLISHED`. This is **TypeScript pseudocode** illustrating the contract structure, not a production implementation.

```ts
type VerifiedPrincipal = Readonly<{
  id: string;
  activeTenantId: string;
}>;

type GradeRecord = Readonly<{
  id: string;
  tenantId: string;
  courseId: string;
  score: number;
  state: "DRAFT" | "PUBLISHED";
  version: number;
}>;

type PolicyDecision =
  | { kind: "ALLOW"; policyVersion: string }
  | { kind: "DENY"; reasonCode: string }
  | { kind: "UNAVAILABLE" };

type Dependencies = {
  grades: {
    findWithinTenant(
      tenantId: string,
      gradeId: string
    ): Promise<GradeRecord | null>;
    updateScoreIfValid(input: {
      id: string;
      tenantId: string;
      courseId: string;
      expectedVersion: number;
      nextScore: number;
    }): Promise<"UPDATED" | "CONFLICT" | "NOT_FOUND">;
  };
  authorization: {
    evaluate(input: {
      actorId: string;
      action: "grades.edit";
      gradeId: string;
      courseId: string;
      tenantId: string;
    }): Promise<PolicyDecision>;
  };
};

async function updateGradeUseCase(
  actor: VerifiedPrincipal,
  command: { gradeId: string; newScore: number },
  deps: Dependencies
): Promise<{ status: number }> {
  // Enforce score scale invariant; domain validation
  // does not replace authorization on actor/resource.
  if (!Number.isFinite(command.newScore) ||
      command.newScore < 0 || command.newScore > 100) {
    return { status: 400 };
  }

  let grade: GradeRecord | null;
  try {
    grade = await deps.grades.findWithinTenant(
      actor.activeTenantId,
      command.gradeId
    );
  } catch {
    return { status: 503 };
  }
  if (!grade) return { status: 404 };

  let decision: PolicyDecision;
  try {
    decision = await deps.authorization.evaluate({
      actorId: actor.id,
      action: "grades.edit", // Never take action from request body.
      gradeId: grade.id,
      courseId: grade.courseId,
      tenantId: grade.tenantId
    });
  } catch {
    return { status: 503 };
  }

  if (decision.kind === "DENY") return { status: 403 };
  if (decision.kind !== "ALLOW") return { status: 503 };
  if (grade.state !== "DRAFT") return { status: 409 };

  let updated: "UPDATED" | "CONFLICT" | "NOT_FOUND";
  try {
    updated = await deps.grades.updateScoreIfValid({
      id: grade.id,
      tenantId: grade.tenantId,
      courseId: grade.courseId,
      expectedVersion: grade.version,
      nextScore: command.newScore
    });
  } catch {
    return { status: 503 };
  }

  if (updated === "UPDATED") return { status: 204 };
  if (updated === "NOT_FOUND") return { status: 404 };
  return { status: 409 }; // Never drop version/state to retry.
}
```

### Where Are the Security Decisions in This Code?

1. **HTTP/session boundary:** `VerifiedPrincipal` must be constructed from a **server-verified** identity and active tenant; TypeScript types only describe the contract, not prove source trustworthiness.
2. **Use case:** fixes `grades.edit` and asks the PDP to evaluate the exact grade/course/tenant.
3. **PEP:** proceeds to the write repository only when the result is `ALLOW`.
4. **Domain invariant:** `DRAFT` state and valid score range.
5. **Repository:** conditional update on `tenantId`, `courseId`, `version`, and `state` at the DB.
6. **Runtime:** DB roles, row scope, and other privileges still need to be designed.

### What the Pseudocode Does Not Yet Fully Protect

- `findWithinTenant` must be implemented properly, avoiding queries where callers attach an untrusted tenant.
- `updateScoreIfValid` must use an **atomic conditional UPDATE** checking that state remains valid; doing `SELECT` then `UPDATE` leaves TOCTOU.
- Assignment permissions can change after the PDP call; the grade's `version` does not automatically reflect assignment revocation. If permission must remain valid at commit time, appropriate consistency/transaction design with the policy source is required.
- A real application needs auditing, rate limiting, preventing data leaks in errors, and blocking bypasses via other APIs or workers.
- Statuses `403`/`404` must align with the policy on preventing resource existence disclosure; do not infer from the status code that the DB was untouched without integration tests.

## 27. PostgreSQL: Restricting Permissions at the Data Layer

Example illustrating the combination of **conditional update** and **Row-Level Security (RLS)**. Table, role, and policy names are for educational purposes only.

### Conditional Update at Write Time

```sql
UPDATE grades
SET score = :new_score,
    version = version + 1
WHERE id = :grade_id
  AND tenant_id = :verified_tenant_id
  AND course_id = :verified_course_id
  AND state = 'DRAFT'
  AND version = :expected_version;
```

If 0 rows are updated, do not automatically retry by dropping `tenant_id`, `state`, or `version` conditions.

### RLS as an Additional Guardrail

```sql
-- Conceptual example; do not use verbatim as a production policy.
ALTER TABLE grades ENABLE ROW LEVEL SECURITY;
ALTER TABLE grades FORCE ROW LEVEL SECURITY;

CREATE POLICY grades_tenant_scope
ON grades
FOR ALL
USING (
  tenant_id = current_setting('app.tenant_id', true)
)
WITH CHECK (
  tenant_id = current_setting('app.tenant_id', true)
);
```

For this mechanism to be meaningful, `app.tenant_id` must be set by an **authoritative application path**, following a controlled transaction/connection lifecycle. With connection pools, avoid reusing session context across tenants; use an appropriate transaction-scoped mechanism and verify behavior during exceptions/retries.

### Critical Warnings

- `current_setting('app.tenant_id')` **is not cryptographic proof**. If a DB principal can arbitrarily set this value, the illustrative RLS **does not stop** that principal from spoofing a tenant. It only helps limit mistakes when a trusted application manages context properly.
- Owners/superusers and roles with `BYPASSRLS` can bypass certain policies; `FORCE ROW LEVEL SECURITY` changes behavior for table owners, but does not make every role restricted.
- DB roles/grants must be least-privilege; do not use admin credentials to test runtime paths.
- Tenant-based RLS still **does not know** whether an instructor may edit grades for class X, unless that rule is explicitly designed in.
- For systems requiring strong adversarial tenant isolation, carefully evaluate the DB identity model, context spoofing possibilities, boundaries, and additional isolation; do not claim a custom session variable alone is secure.

**General principle:** business authorization in the use case/PEP + write constraints and effective privileges at the DB/storage; the two layers complement rather than exclude each other.

## 28. Policy Governance: Placing Ownership Alongside Business Change

Even with a correct runtime PDP, a system can still fail if policies lack owners, review, and tests.

### What Must Be Defined

- **Business owners** decide who can edit, approve, export, or view grades.
- **Security teams** review least privilege, separation of duties, exceptions, and verification.
- **Application teams** ensure use cases/PEPs pass the right action, resource, and context.
- **Platform teams** maintain IAM, mTLS, DB grants, policy rollout/caches, and execution infrastructure.
- **Operations/audit** observe decisions, failures, policy changes, and privileged access paths.

### What Evidence Must Accompany a Policy Change?

| Component | Example |
| --- | --- |
| Policy name/version | `grades.edit/v3` |
| Actor/resource scope | Instructor assigned to the right tenant/course |
| Deny conditions | Account suspended, grade locked, delegation expired |
| Exception | Correcting published grades via separate action and approval |
| Default | Undefined new action → DENY |
| PEP coverage | REST, GraphQL, worker, batch, download |
| Tests | Positive/negative/tenant/state/revocation/fault |
| Rollout | Version compatibility, cache invalidation, rollback |
| Audit | Who approved, when, why, which actions are affected |

**A centralized policy can become a logical single point of failure** if a broken rule is deployed to all services. Therefore, review, versioning, controlled rollout, and test matrices are essential—not just measuring PDP uptime.

## 29. Test Matrix: Proving Every Execution Path Is Controlled

A test suite that only checks `isTeacher()` returns `true` does not prove authorization. Both the decision and **side effects** must be verified across API, worker, DB, and storage paths.

### Test Matrix by actor–action–resource–context

| ID | Path / Scenario | Expected | Evidence |
| --- | --- | --- | --- |
| AZ-01 | Assigned instructor edits DRAFT grade in right tenant | ALLOW | Only the requested grade changes |
| AZ-02 | Instructor in same tenant but unassigned | DENY | Grade unchanged |
| AZ-03 | Instructor in tenant A edits real grade in tenant B | DENY | No row B written |
| AZ-04 | Student knows another's `gradeId` and sends GET | DENY or resource-hidden per contract | No sensitive body/metadata leaked |
| AZ-05 | Instructor edits PUBLISHED grade via regular command | DENY/CONFLICT per design | State/score unchanged |
| AZ-06 | `grades.view` used to invoke `grades.edit` command | DENY | No side effects |
| AZ-07 | Client sends `role=admin` or fake `tenantId` | No privilege escalation | Authn/tenant scope unchanged |
| AZ-08 | New action without policy | DENY-by-default | No write path |
| AZ-09 | Suspended user still holding role/assignment | DENY per approved rule | No unauthorized read/edit |
| AZ-10 | Unexpired delegation for right action/resource | ALLOW per policy if valid | Scoped, audited |
| AZ-11 | Expired delegation or for different action | DENY | No side effects |
| AZ-12 | PDP timeout/UNAVAILABLE | Not ALLOW | DB/job/storage unchanged |
| AZ-13 | Old policy bundle does not recognize new action | Not ALLOW | Rollout or request blocked |
| AZ-14 | Grade-edit REST protected, equivalent GraphQL mutation | Consistent policy | Both paths block wrong actor |
| AZ-15 | WebSocket subscribes to another tenant's class | DENY | No sensitive events received |
| AZ-16 | Worker receives nonexistent or forged job ID | Does not export data | No job/report generated |
| AZ-17 | Worker receives real but cancelled job | Rejected per contract | No new report |
| AZ-18 | Valid job but actor permission revoked before `t2` | Follows defined time policy | Decision and outcome logged |
| AZ-19 | Duplicate queue message | No side effect beyond idempotency | Report/job count correct |
| AZ-20 | Service has valid mTLS but is not allowed the method | Service authz DENY | Does not enter business command |
| AZ-21 | Export worker has valid identity but wrong-tenant job | Business authz DENY | No B data read/written |
| AZ-22 | Another person knows `reportId` and calls download | DENY | No bytes/capability returned |
| AZ-23 | Signed URL still valid after user revocation | Matches TTL/revocation contract | No claim of protection beyond mechanism |
| AZ-24 | List/search with another tenant's `courseId` | No out-of-scope rows/counts leaked | Accurate result set and aggregates |
| AZ-25 | DTO with new secret field added to entity | Not auto-exposed | Serialization regression |
| AZ-26 | Grade changes version between check and update | Conflict, no stale write | Atomic update row count |
| AZ-27 | DB role with `BYPASSRLS` accidentally used at runtime | Configuration detected/blocked | Effective grants/identity |
| AZ-28 | Legacy API/CLI calls data adapter directly | Does not bypass protection | Integration/runtime route inventory |
| AZ-29 | Tenant A admin attempts to assign tenant B role | DENY | Roles/memberships unchanged |
| AZ-30 | Private storage unavailable | Does not export report to public fallback | No public objects |

### Three Evidence Requirements

1. **Positive baseline:** someone genuinely authorized on a real resource can perform the operation. If every case returns `503`, tests do not prove authorization.
2. **Negative tests with real data:** tenant B's grade/course/report must exist. A `404` from a fake ID does not prove BOLA is blocked.
3. **Side-effect assertions:** after `403`, `404`, or `503`, verify the DB, queue, jobs, files, and events were **not unauthorizedly modified**. HTTP status alone is insufficient.

## 30. Jest/Vitest Example: Testing Authorization Across Use Cases and Bypass Paths

This is Jest/Vitest-style **testing pseudocode**. The fixtures and helpers represent a test contract to be implemented in a real system, not a built-in API.

```ts
describe("Authorization placement", () => {
  let fx: AuthorizationFixture;

  beforeEach(async () => {
    fx = await createAuthorizationFixture({
      tenants: ["school-a", "school-b"],
      useRealPolicyAdapter: true,
      captureQueue: true
    });
  });

  afterEach(async () => {
    await fx.cleanup();
  });

  it("assigned teacher edits the right DRAFT grade", async () => {
    const result = await fx.http.as(fx.assignedTeacherA)
      .updateGrade(fx.draftGradeA.id, 92);

    expect(result.status).toBe(204);
    expect((await fx.grades.get(fx.draftGradeA.id)).score).toBe(92);
  });

  it("same tenant but unassigned is insufficient", async () => {
    const before = await fx.grades.snapshot(fx.draftGradeA.id);
    const result = await fx.http.as(fx.unassignedTeacherA)
      .updateGrade(fx.draftGradeA.id, 92);

    expect([403, 404]).toContain(result.status);
    expect(await fx.grades.snapshot(fx.draftGradeA.id)).toEqual(before);
  });

  it("GraphQL must not bypass REST policy", async () => {
    const before = await fx.grades.snapshot(fx.draftGradeB.id);
    const rest = await fx.http.as(fx.teacherA)
      .updateGrade(fx.draftGradeB.id, 95);
    const graphql = await fx.graphql.as(fx.teacherA)
      .mutateGrade(fx.draftGradeB.id, 95);

    expect([403, 404]).toContain(rest.status);
    expect(graphql.hasAuthorizationDenial).toBe(true);
    expect(await fx.grades.snapshot(fx.draftGradeB.id)).toEqual(before);
  });

  it("PDP unavailable creates neither jobs nor grade records", async () => {
    fx.policy.simulateUnavailable();
    const beforeJobs = await fx.jobs.count();
    const beforeGrades = await fx.grades.snapshot(fx.draftGradeA.id);

    const result = await fx.http.as(fx.assignedTeacherA)
      .requestExport(fx.courseA.id);

    expect(result.status).toBe(503);
    expect(await fx.jobs.count()).toBe(beforeJobs);
    expect(await fx.grades.snapshot(fx.draftGradeA.id))
      .toEqual(beforeGrades);
  });

  it("knowing another's reportId does not allow download", async () => {
    const response = await fx.http.as(fx.teacherA)
      .downloadReport(fx.reportB.id);

    expect([403, 404]).toContain(response.status);
    expect(response.body).not.toContain(fx.reportB.secretMarker);
    expect(await fx.storage.issuedUrlsFor(fx.reportB.id))
      .toEqual([]);
  });

  it("worker with mTLS but wrong-tenant job is still blocked", async () => {
    const before = await fx.reports.snapshot(fx.tenantB.id);
    // Fixture intentionally creates a job with requestedBy=teacherA but
    // resource actually in tenantB; this is anomalous test data.
    const suspiciousJob = await fx.jobs.createFixtureJob({
      requestedBy: fx.teacherA.id,
      tenantId: fx.tenantB.id,
      courseId: fx.courseB.id,
      state: "QUEUED"
    });
    await fx.queue.publishAs("export-worker", {
      jobId: suspiciousJob.id,
      eventId: "test-wrong-scope"
    });
    await fx.workers.waitForDecision(suspiciousJob.id);

    expect(await fx.reports.snapshot(fx.tenantB.id)).toEqual(before);
  });
});
```

### Avoiding False Passes

- Permission tests must reach the **right checkpoint**: if the user fails authentication from the start, the result does not prove object-level policy.
- When testing two entry points, confirm REST and GraphQL actually invoked the use case/policy under the proper conditions. A GraphQL network error is not proof of authorization.
- Worker tests must have a real job/tenant and an observed processing/decision path; do not draw conclusions just because the queue has not processed it yet.
- `PDP unavailable` tests must confirm the PDP was invoked and returned UNAVAILABLE, not that the route returned 503 because the DB died.
- For download streams or pre-signed URLs, verify no out-of-scope URLs/files are issued; a `403` at the API does not guarantee the storage bucket is private.
- Run DB grants/RLS checks using **the actual workload role**, not only mocked repositories.

## 31. Case Study: Putting Authorization in the Right Places in a Grading System

### 31.1. Context

An organization operates three tenants: `school-a`, `school-b`, and `school-c`. Users can be students, instructors, or academic staff. The platform has REST, GraphQL, an export queue, batch import, and object storage.

Initial design:

```text
Browser:
  Hide edit button if role != teacher.

Gateway:
  Check valid JWT + teacher role for /api/grades/*.

Grades API:
  getById(gradeId), updateById(gradeId) using DB admin role.

Export API:
  create job if caller is logged in, using tenantId from body.

Export worker:
  trust internal queue, DB role reads all tenants.

Download:
  return file by reportId; only check valid session.
```

### 31.2. Vulnerabilities

**BOLA:** Instructor A guesses or obtains B's `gradeId` and edits it if the Gateway only checks role. **BFLA:** A user with view rights uses the export endpoint that lacks its own policy. **Confused deputy:** The export worker uses elevated privileges to export a course chosen by a low-privilege user. **Authorization bypass:** GraphQL or CLI does not traverse the Gateway. **Data exposure:** Downloads allow any session with a report ID.

### 31.3. Target Architecture

```mermaid
flowchart TB
    B["Client: only requests action/resource"] --> GW["Gateway: TLS, authn, coarse route policy"]
    GW --> REST["REST / GraphQL adapters"]
    REST --> APP["Use case: PEP by action and resource"]
    APP --> POLICY["PDP with policy version"]
    POLICY --> ATTR[("Principal/tenant/course/state relations")]
    APP --> REPO["Scoped data adapter"]
    REPO --> DB[("DB: grants, RLS, state/version")]
    APP --> JOB[("Job store: actor/action/scope/expiry")]
    JOB --> Q[("Queue job ID")]
    Q --> W["Worker: PEP + workload identity"]
    W --> POLICY
    W --> DB
    W --> S[("Private report storage")]
    B --> DOWN["Download API: PEP reports.download"]
    DOWN --> POLICY
    DOWN --> S
```

### 31.4. Decisions by Flow

| Flow | Primary Decision Point | Additional Enforcement / Guardrails |
| --- | --- | --- |
| View own grades | `grades.viewOwn` PEP with student/resource | Query by owner + tenant, DTO with published data only |
| Instructor edits grade | `grades.edit` PEP with assignment/course/state | DB conditional update and grants |
| Publish grades | `grades.publish` PEP, approval policy | Domain transition, audit, separation of duties |
| Create report | `grades.export` PEP on course | Verified job scope, queue reference |
| Worker exports report | Workload policy + point-in-time job authorization | DB reader, private storage, and idempotency |
| Download | `reports.download` PEP on report | Object IAM, TTL/capability policy |
| GraphQL/REST | Same use case and policy | No raw DB bypass |
| CLI/maintenance | Scoped, audited privileged principal | DB role, approval, expiration |

### 31.5. Risk–Control–Verification

| Risk | Control | Verification |
| --- | --- | --- |
| Teacher role treated as all-powerful | Action-resource PDP | Same-tenant unassigned teacher is denied |
| Cross-tenant access | Trusted tenant scope + object-level PEP | Real grade in tenant B cannot be read/edited by A |
| GraphQL diverges from REST | Shared use case/PEP | Both paths deny the same unauthorized access |
| Worker trusts messages | Job store + clear revalidation/delegation | Wrong-tenant/cancelled job produces no report |
| Download leaks data | Download PEP + private storage | Someone else knowing reportId cannot download |
| Race when grade is locked | Conditional update/state/version | Concurrent change makes no stale write |
| PDP failure | Deny-by-default/fail-secure | No DB/job/storage side effects |
| Overbroad DB credentials | Grants/RLS/runtime validation | Low-privilege service cannot bypass |
| Misconfigured policy change | Review, versioning, matrix tests | CI blocks permission regressions |
| Unexpired report download capability | TTL and revocation contract | Post-revocation validity tested against expectations |

### 31.6. Rollout Plan

1. Inventory entry points and actual read/write operations.
2. Define actions and scopes; route all sensitive entry points to PEP-protected use cases.
3. Build the decision matrix/negative tests **before** opening new API paths.
4. Narrow DB roles, queue ACLs, and storage IAM; verify effective permissions.
5. Define failure behavior when the PDP/job store fails, caching strategy, and permission revocation.
6. Deploy with versioning/canary, compare policy results in a controlled manner, and monitor `DENY/UNAVAILABLE`.
7. Remove admin bypass/legacy paths after verifying equivalent protected functionality.

### 31.7. Trade-Offs and Residual Risks

Resource-level checks add query cost and dependencies on relationship/policy sources. A centralized PDP increases operational overhead; caching introduces staleness risk. Narrow-grant data access may require extra interfaces/DB roles. These costs are part of making authority explicit.

Residual risks may include a buggy policy validly published, compromised accounts while still authorized, DB admin bypasses on operational channels, or revocation lag on tokens/pre-signed URLs. Owners and mitigation plans must be documented rather than claiming "having a PDP makes us completely secure."

## 32. Monolith, Microservices, Serverless: How Should PEP Placement Change?

### Modular Monolith

A domain/application policy module near the use cases is usually easy to keep semantically aligned and transactional. HTTP adapters, CLI, and batch jobs must call the proper use cases rather than repositories directly. DB grants and module structure constrain bypass paths.

### Microservices

Each service that **owns a resource** should have a PEP for actions on the resources it protects, even if the Gateway already authenticated the client. A centralized PDP or distributed policy may be used, but versioning, attribute sources, and policy change propagation must be managed.

**Avoid this bug:** service A returns `canEdit=true` and B trusts it forever without knowing scope or expiration. Moving a decision out of context can invalidate the right permission.

### Serverless/Functions

The API Gateway may authenticate users, but each function can be invoked by events/queues/schedulers or internal paths. Functions performing side effects still need to verify event/job/actor/action/resource and use narrow IAM roles. Pay special attention to event sources, replays, and TTLs.

### Multi-Cloud or B2B Integration

Another organization may authenticate a partner's identity, but **the data-owning entity** still decides which resources the partner may access or affect. Webhook signatures or mTLS do not grant write permission across all records.

### Unchanging Rule

**Architecture changes the technical location of PEPs/PDPs; it does not change the principle that enforcement must exist on every path to protected assets.**

## 33. Sample ADR: Choosing Where to Design and Enforce Authorization

```text
ADR ID: AUTHZ-001
Title: Authorization placement for Grades and Report APIs

Context:
  REST, GraphQL, queue, worker, and download entry points.
  Gateway currently only checks roles; DB credentials are overbroad.

Assets:
  Grades, course memberships, tenant data, reports, roles.

Threats:
  BOLA/IDOR, BFLA, confused deputy, cross-tenant leakage,
  stale decisions, direct DB/legacy bypass, policy fail-open.

Decision:
  - Gateway authenticates identity and enforces coarse route policy.
  - Use cases are primary PEPs by actor-action-resource-context.
  - Policy owners define rules, deny precedence, and exceptions.
  - PDP uses authoritative relationship/tenant/state sources.
  - REST/GraphQL/batch call the same PEP-protected use cases.
  - Workers verify job/delegation per point-in-time policy.
  - Downloads use a dedicated action and PEP on the report.
  - DB/storage/queue/IAM grant only necessary permissions.

Default/failure:
  - Only ALLOW executes sensitive actions.
  - DENY/UNAVAILABLE create no DB/queue/storage side effects.
  - No admin fallback when PDP/job store fails.

Freshness/consistency:
  - Revocation rules, cache TTL/invalidation.
  - Conditional updates by state/version/tenant.
  - Transactions or suitable mechanisms if permission is required at commit.

Verification:
  - Positive/negative tests with two-tenant data.
  - REST/GraphQL/worker/download/legacy path coverage.
  - Fault injection, concurrent updates, replays.
  - DB grants/RLS and storage IAM with runtime identities.
  - Audit of policy version, resource/action/outcome.

Trade-offs:
  - Added policy dependency, query latency, rollout governance.

Residual risks:
  - Policy bugs/version drift, compromised privileged accounts,
    short-lived token/URL revocation lag, admin DB paths.

Owners:
  Business owner + Backend + Security + Platform.

Review triggers:
  New actions, resources, tenant flows, entry points,
  roles/delegations, workers, policy versions, DB/IAM changes.
```

## 34. Review Process for an Authorization Decision Before Deployment

1. **List assets:** grades, submissions, profiles, reports, roles, secrets, object storage.
2. **List all entry points:** REST, GraphQL, RPC, WebSocket, webhooks, queues, batches, CLI, and admin paths.
3. **Identify actors and identity sources:** user sessions, workload identities, delegated principals; never trust self-asserted fields.
4. **Define actions:** clear names, separating read/edit/approve/export/download/role assignment.
5. **Identify resources:** load from authoritative DB/store with tenant/owner/state.
6. **Document policies:** roles/assignments/ownership, deny conditions, exceptions, expiration, precedence, default.
7. **Choose PDP:** library, sidecar, or service; define owner/versioning/PIP and rollout method.
8. **Place PEPs:** near every side effect and on every access path, preventing adapters from bypassing them.
9. **Design data guardrails:** query scoping, grants, RLS, object IAM, queue producer/consumer ACLs.
10. **Evaluate freshness:** tokens/sessions, delegations, jobs, caches, revocation, commit-time permissions.
11. **Design fail-secure behavior:** missing policy, timeouts, DB errors, or job store errors must not turn into ALLOW.
12. **Design positive/negative/fault tests:** use real resources, verify side effects, not just status codes.
13. **Check runtime:** verify exact service accounts, DB roles, gateway routes, mesh/IAM, and deployment configuration.
14. **Record ADR, owners, trade-offs, and residual risks:** decisions remain reviewable as the system evolves.

### The Reviewer's Final Question

> "If an unauthorized caller knows the exact ID of a resource, is there any remaining path for them to **read**, **modify**, **export**, **subscribe to**, or **download** data without passing through this permission decision?"

If even one path remains, the design is incomplete even if the primary PDP is correct.

## 35. Practical Exercise: Placing Authorization in the Right Components

A platform has the following architecture:

```text
Web / Mobile -> API Gateway -> Grades REST API -> Grade DB
                            -> GraphQL API -> Grade DB
                            -> Export API -> Queue -> Worker -> Storage
Operator CLI ----------------------------------------> Grade DB
```

Current state:

- The Gateway only checks valid JWTs and roles.
- REST `PUT /grades/:id` checks `role=teacher`, without loading tenant/course before writing.
- The GraphQL grade-edit mutation calls the DB directly.
- Export API accepts `courseId`, `tenantId`, and `isApproved` from the body and creates a job.
- Worker has permission to read all tenants and trusts messages.
- Download returns files if the session is logged in and has `reportId`.
- When the PDP fails, the API uses a cached `ALLOW` with no expiration.
- Operations CLI regularly uses a DB admin account.

### Requirements

1. Draw trust boundaries and mark **at least seven PEP points or guardrails** needed.
2. Write policies for `grades.viewOwn`, `grades.edit`, `grades.export`, `reports.download`, and `roles.assign` with clear resources and scopes.
3. Choose the PDP placement and state **benefits and trade-offs** of an internal module vs. a centralized service.
4. Propose a use-case interface so REST/GraphQL/CLI do not assemble rules themselves.
5. Explain how the worker validates old jobs and avoids confused deputy.
6. Design query scoping/conditional updates and DB/IAM to constrain bypass paths.
7. Write **two positive tests and eight negative/fault tests** with side-effect assertions.
8. Explain the risks of `ALLOW` caching, permission revocation, RLS with a custom tenant variable, and signed URLs.

### Reference Solution Approach

**PEP/guardrail points:** Gateway coarse authn/authz; `grades.edit` use case; `grades.viewOwn` query PEP; GraphQL calling shared use cases; export API PEP; worker PEP per job; download PEP; DB grants/RLS; private storage IAM; CLI with separate principal/approval.

**Action–resource:** `grades.edit` by record/course/tenant/state; `grades.viewOwn` only published grades of the student; `grades.export` for those authorized on the class meeting export conditions; `reports.download` on the specific report; `roles.assign` within granted administrative scope, no self-granting outside scope.

**Positive tests:** assigned instructor edits DRAFT grade of class A; authorized user creates and downloads a scoped report. **Negative/fault tests:** same-tenant unassigned instructor; grade ID in tenant B; student editing grade; PUBLISHED grade; GraphQL bypass; worker wrong-tenant job; another person's reportId; PDP timeout; undefined policy action; permission revoked before worker runs; DB admin role misused in service; out-of-scope list count.

**Evidence:** all denied requests produce no changes to grades, jobs, queues, or files; DB/IAM tested with runtime identities; concurrency test when grade is locked; review of URL revocation capability. **Trade-offs:** added policy dependencies and queries in exchange for consistent permission verification and reduced blast radius.

## 36. Common Misconceptions

**"Hiding buttons on the frontend prevents users from calling the function."** Clients can call APIs directly; the server must enforce permissions.

**"The Gateway verifying the JWT is complete authorization."** A JWT can provide identity/claims, not prove permission on the specific resource and current state.

**"Putting all permissions into the Gateway for centralization is always safer."** The Gateway often lacks business relationships and misses queue/batch/bypass paths; keep enforcement where actions are executed.

**"Having each controller write `hasRole && sameTenant` is enough."** Rules easily drift, omit conditions, or misuse `AND/OR`; owned and tested policies are needed.

**"A single call to the PDP finishes authorization."** Callers may pass the wrong action/resource, ignore the result, or trigger side effects before calling.

**"Once RLS is enabled, all data and business logic are safe."** Roles may bypass it; tenant settings may be spoofed; tenant RLS does not inherently know assignments/actions.

**"The admin role name means all tenants."** Permissions must carry scope/conditions; exceptions require separate workflows.

**"Having mTLS means a service may read every table."** mTLS authenticates the peer; service authorization and business authorization are distinct.

**"Internal queues only contain authorized messages."** Messages can be duplicated, stale, from different producers, or contain self-asserted context.

**"If report creation was allowed, download does not need checks."** Creation and download are different actions and can involve different actors and times.

**"An unguessable UUID replaces object-level authorization."** Knowing or obtaining an ID is not proof of authorization.

**"All checks must live in the database to be certain."** The DB is very useful for row/grant/atomic constraints, but business policies and distributed relationships often require application-layer PEPs/PDPs.

**"A single `ALLOW` is valid forever."** Permissions, states, and assignments change; cache/revocation/TOCTOU must be addressed.

**"If the PDP service fails, use cached `ALLOW` indefinitely to preserve uptime."** This can cause fail-open; fallback strategies must follow approved scope, freshness, and risk policies.

**"HTTP `403` is enough proof that no data was leaked."** Side effects may have occurred before returning the error; DB, queue, storage, and responses must be checked.

**"Testing cross-tenant permissions with a nonexistent ID is sufficient."** Tests need real objects belonging to another tenant plus a positive baseline.

## 37. Review Checklist: Where Should Authorization Be Designed?

- [ ] Are policy ownership, PDP, PEP, and data guardrails clearly separated?
- [ ] Does every sensitive asset/action have a defined owner and policy?
- [ ] Are all entry points inventoried: web, mobile, REST, GraphQL, RPC, WebSocket, batch, queue, webhook, download, CLI?
- [ ] Is identity authentication separated from resource authorization?
- [ ] Is the Gateway assigned only decisions suited to its data sources and scope?
- [ ] Do use cases or equivalent execution points always enforce specific actions/resources?
- [ ] Are there no raw repository/DB/storage call paths bypassing the PEP?
- [ ] Are actors constructed from trusted session/token/workload identities?
- [ ] Are actions fixed by business logic rather than letting clients pick a lighter action?
- [ ] Are resources/tenants loaded/checked from authoritative sources rather than trusting self-asserted IDs as authority?
- [ ] Do policies specify RBAC/ABAC/ReBAC or appropriate relationships with trusted data sources?
- [ ] Is the default for new actions/resources disallowed when no policy exists?
- [ ] Are combining rules, deny precedence, and exceptions explicit and testable?
- [ ] Does object-level authorization block BOLA/IDOR against real resources in other tenants?
- [ ] Does function-level authorization prevent calling privileged actions via login/role alone?
- [ ] Do field-level authorization/DTOs return only fields the caller is permitted to view?
- [ ] Are list/search/export/count/aggregate operations scoped before querying/returning results?
- [ ] Do tenant memberships and assignments have scope/expiration rather than inheriting global permissions?
- [ ] Are service mTLS and end-user/delegation clearly distinguished?
- [ ] Do workers verify job/actor/action/resource/tenant/state and point-in-time validity?
- [ ] Are queue producer/consumer identities/ACLs and message schemas narrowly scoped?
- [ ] Does the download API have its own PEP on report/tenant/owner or properly issued capabilities?
- [ ] Do pre-signed URLs have acceptable, tested TTL, sharing, and revocation properties?
- [ ] Do admin/break-glass paths have scope, owners, approvals, and auditing instead of bypass flags?
- [ ] Do authorization caches have properly scoped keys, TTL, versioning, and invalidation?
- [ ] Have TOCTOU and commit-time permission requirements been evaluated?
- [ ] Do DB conditional updates atomically check tenant/state/version when needed?
- [ ] Are DB grants/RLS, bucket IAM, and workload privileges verified at runtime?
- [ ] Are custom DB tenant variables never treated as proof against a principal able to modify them?
- [ ] Do both `DENY` and `UNAVAILABLE` produce zero sensitive side effects?
- [ ] Are cached ALLOWs, admin tokens, and broad-privilege fallbacks avoided when the PDP or job store fails?
- [ ] Do REST/GraphQL/worker/legacy APIs produce consistent permission results for the same business operation?
- [ ] Do positive/negative tests include real data across multiple tenants?
- [ ] Do negative tests inspect DB, queue, events, reports, and storage after the response?
- [ ] Are policies reviewed, versioned, rolled out/rolled back safely, and tested when changed?
- [ ] Are an ADR, accountable owners, trade-offs, and residual risks documented?

## 38. Key Takeaways

**Authorization should be designed where policies are well understood and enforced at every point where permissions can be used to access assets.** The frontend supports UX; the Gateway authenticates and protects routes; the PDP provides consistent decisions by **actor–action–resource–context**; **PEPs near use cases/side effects** ensure execution halts without a valid `ALLOW`; workers and download paths must have their own checkpoints; and the DB, IAM, queues, and storage provide **defense in depth** to limit the consequences of bypass paths. No single technical location replaces all the others. A design meets the bar when **every path that reads, edits, exports, publishes, subscribes to, or downloads data** carries verified authority, least privilege, fail-secure error handling, and **test evidence that unauthorized requests cannot cause unintended side effects**.
