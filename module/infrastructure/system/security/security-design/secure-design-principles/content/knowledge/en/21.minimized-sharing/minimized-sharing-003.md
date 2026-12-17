# Minimizing Context Passed Across Requests

## 1. A Request Carrying Too Much Information Can Open Too Many Privileges

A learning platform includes a feature to export grade sheets. When an instructor clicks **Export Report**, the frontend sends a request containing nearly the entire session state:

```json
{
  "courseId": "course-42",
  "format": "csv",
  "actorId": "teacher-7",
  "tenantId": "school-a",
  "roles": ["teacher", "report-operator"],
  "isApproved": true,
  "permissions": ["grades.view", "grades.export"],
  "accessToken": "ACCESS_TOKEN_PLACEHOLDER",
  "studentList": [
    {"id": "student-1", "fullName": "Example A", "grade": 8.5}
  ],
  "context": {
    "session": {"device": "web", "rememberedRole": "teacher"},
    "debug": {"impersonate": false},
    "trace": {"userEmail": "example@school.test"}
  }
}
```

The API forwards the entire body to a queue, the worker writes the body to logs for tracing, and then uses the `tenantId`, `roles`, and `permissions` fields in the message to decide DB read access.

This design introduces multiple risks at once: **client self-asserted privileges**, **tokens and student data copied to multiple systems**, **logs potentially retaining sensitive information**, and **workers trusting stale or tampered context**. A new field added on the frontend could accidentally become backend input without review.

In reality, the client only needs to state:

```json
{
  "courseId": "course-42",
  "format": "csv"
}
```

The server must verify identity, load the course and tenant from authoritative sources, evaluate export authorization, and then create a **verified scoped job**. The queue may only need `jobId` so the worker loads required context at execution time.

This is the core of **Minimized sharing – Minimizing context passed across requests**: **each boundary transfers only the data and capabilities needed for the recipient to fulfill its approved responsibility**, rather than copying entire states, permissions, secrets, or internal objects.

This lesson belongs to module `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`, connecting to the goals of applying **least privilege, secure defaults, defense in depth, fail-secure error handling**, identifying trust boundaries, reducing attack surface, and evaluating architectural decisions before deployment.

### Learning Objectives

After this lesson, you will be able to:

1. Classify **request context**, **security context**, **business context**, and **observability context** by trust source and sensitivity.
2. Decide which fields must travel in the request, which should be reloaded server-side, and which should not be transmitted.
3. Design minimal DTOs, API contracts, and messages while preserving needed identity, permissions, tenant, and audit information.
4. Explain the risks of **context smuggling, overposting, confused deputy, stale data, and leakage through logs/tracing**.
5. Design asynchronous workers using **authoritative job references** instead of payloads carrying full state or user credentials.
6. Write positive/negative/fault tests proving context reduction preserves enforcement while shrinking data-leakage paths.

## 2. What Does "Context" in a Request Contain?

Context is information that helps the system understand and process a request. In security, not every piece of context shares the same origin or authority.

| Context type | Examples | What to watch for |
| --- | --- | --- |
| **Business request** | `courseId`, `format`, `pageSize` | Client may propose an action but cannot self-grant permissions |
| **Identity / authentication** | Verified session, workload identity | Server must verify origin and validity |
| **Authorization** | Actor, action, resource, assignment relation, tenant | Never accept self-declared roles/permissions as proof |
| **Tenant scope** | Verified course or principal tenant | Never trust `tenantId` from the body just because the field exists |
| **Delegation / capability** | Token bound to exact audience, scope, lifetime | Can be a sensitive capability; must be bounded and verified |
| **Operational** | Correlation ID, trace ID, idempotency key | Never use tracing metadata as identity or authority |
| **Client environment** | Device, locale, version, proxied IP | Useful for UX/operations; does not prove identity |
| **Sensitive business data** | Grades, emails, student lists, records | Transmit only data genuinely required |
| **Secrets** | Access tokens, signing keys, DB passwords | Never copy across every service/queue/log |

### Two Questions to Ask for Every Field

1. **Does the recipient genuinely need this data to complete its exact task?**
2. **If the field is tampered with, logged, misrouted, retained long-term, or exposed in a compromised service, what is the consequence?**

For example, a notification worker only needs `templateId`, a recipient resolved from a trusted source, and minimal email variables. It does not need the entire grade sheet, the user's JWT, or system admin rights.

## 3. Minimizing Context Does Not Mean Bypassing Security Controls

Minimized sharing does **not** mean "strip all caller information so the backend has an easier time." Without retaining sufficient identity, resource, and scope evidence, the system can end up **unable to check permissions** and fall back to using a high-privilege service credential on behalf of anyone.

Example:

```text
Wrong:
  API sends {courseId} -> worker uses DB admin to read any courseId
  because the message lacks permission context.

Better direction:
  API authenticates actor + permissions on course.
  Server creates trusted job record with actor, tenant, resource,
  action, state, and time policy.
  Queue sends {jobId}; worker verifies job and permissions at the right time.
```

The crux is **reducing indiscriminate forwarding**, not eliminating information needed to make sound decisions. When trimming messages, define **the authoritative source from which the recipient retrieves needed context** and how to detect invalid, stale, or missing context.

### Decision Test

For each field, choose one of four options:

| Decision | When to use | Example |
| --- | --- | --- |
| **Pass directly** | Recipient needs it, not overly sensitive, validated | `courseId`, `format` |
| **Turn into reference** | Recipient only needs to look up object from trusted source | `jobId` instead of entire student dossier |
| **Reload at recipient** | Data has an authoritative source and may change | Assignments, permissions, job status |
| **Do not pass** | Unneeded or risk outweighs benefit | DB passwords, full access tokens, self-asserted `isAdmin`, raw profiles |

Choose **per boundary**, rather than applying one uniform rule to all data types.

## 4. Minimizing per Hop: One Request, Different Needs

Examine the report export pipeline:

```mermaid
flowchart LR
    C["Browser: courseId + format"] --> A["Export API: authn + PEP"]
    A --> J[("Authoritative job store")]
    A --> Q[("Queue: jobId + eventId")]
    Q --> W["Export worker: dedicated identity"]
    W --> J
    W --> P["Policy + point-in-time permissions"]
    W --> DB[("Grade DB: scoped reader")]
    W --> S[("Private report storage")]
    C --> D["Download API: PEP"]
    D --> J
    D --> S
```

### Data Contracts per Edge

| Edge | Appropriate minimal info | Should not pass |
| --- | --- | --- |
| Browser → API | Requested course ID, format | Self-asserted roles/permissions, token in body, grade lists |
| Authn middleware → use case | Verified principal or reference to server auth context | Raw passwords, cookie dumps, arbitrary full JWTs |
| Use case → PDP | Subject, action, resource, authoritatively sourced context | Entire HTTP request, headers, cookies, or session objects |
| API → job store | Actor, scope, action, job state, expiry/version per contract | Actor's full profile or credentials |
| API → queue | `jobId`, `eventId` if needed for idempotency/correlation | Secrets, full grade rows, raw tokens, and `approved` flags |
| Worker → scoped grade reader | Resource/scope fetched from verified job | Arbitrary SQL or user's admin role |
| Worker → storage | Report bytes and granted object key | Permissions to change bucket policy or admin secrets |
| Client → Download API | Report or job ID, login session credentials | Conclusion that knowing the ID alone suffices for access |

**Note:** a `jobId` designed as a *reference* is not itself a *capability*. If the recipient grants access solely on knowing the ID, IDOR/BOLA risk remains.

## 5. Why Is "Passing the Full Context" Dangerous?

### 5.1. Expanding the Data Read Surface

Every service, queue, log, trace, dead-letter queue, and monitoring system receiving the full context becomes a place where sensitive data is visible. Additional sharing creates more leakage paths and increases the number of people/systems needing access governance.

### 5.2. Confusing the Source of Authority

A field `role: "admin"` originally self-asserted by the client can get packaged by the API into an "internal" message. Later, the worker struggles to tell whether it is an **unverified claim** or an **authoritative decision**.

### 5.3. Scattering and Extending Secret Lifetimes

Copying JWTs, cookies, or access tokens into queues/logs lets credentials live beyond the original request lifecycle. Access to queues/logs can become the ability to impersonate users while tokens remain valid.

### 5.4. Difficulty Revoking or Updating Context

Messages retain a snapshot of roles, memberships, and state at creation time. When permissions change, those copies may not update, causing **stale authorization**.

### 5.5. Increasing Bug Surface During Evolution

A change to "add a field for easier debugging" can inadvertently get consumed by another service or persisted permanently into a data warehouse or audit pipeline outside its original purpose.

### 5.6. Increasing Cost and DoS Opportunities

Large contexts increase network bytes, storage, parsing, serialization costs, queue backlogs, and denial-of-service risks when clients send deeply nested or oversized objects/arrays.

## 6. Trust Boundaries: Origin Matters More Than Current Location

Never conclude a field is trustworthy simply because it sits inside a payload sent by an internal API.

```text
Browser self-asserts tenantId=school-b
       ↓
Gateway verifies user A's session
       ↓
API copies tenantId into queue
       ↓
Worker trusts message because "internal queue"
       ↓
Worker reads school-b data using broad DB permissions
```

This is a form of **trust laundering**: initially unauthoritative data is forwarded through components that look trusted and is then used to make authorization decisions.

### Distinguishing Three Concepts

- **Requested resource:** `courseId` proposed by the client. It must be checked.
- **Verified resource scope:** course looked up server-side, with verified tenant and relationships.
- **Authorization decision:** whether the actor may perform the action on the resource at the relevant point in time.

These three relate to each other but cannot substitute for one another. A valid `courseId` does not prove permission, a tenant-verified course does not prove the actor can export, and an `ALLOW` decision at `t1` does not grant unlimited permission at `t2`.

## 7. Designing Small Request DTOs per Use Case

Anti-pattern using a generic DTO:

```ts
// ANTI-PATTERN: many fields chosen by the client.
type GenericRequest = {
  action: string;
  userId: string;
  tenantId: string;
  role: string;
  permissions: string[];
  resource: Record<string, unknown>;
  context: Record<string, unknown>;
  force?: boolean;
};
```

This DTO exposes a hard-to-review interface: callers can pick actions, principals, permissions, and flags; the service must interpret an arbitrary context object.

### Specialized DTOs

```ts
// Request dedicated to one specific operation.
type CreateGradeExportBody = Readonly<{
  courseId: string;
  format: "csv";
}>;

type UpdateDisplayNameBody = Readonly<{
  displayName: string;
}>;

type PublishGradeBody = Readonly<{
  gradeId: string;
  expectedVersion: number;
}>;
```

**Each DTO contains only fields the caller is genuinely permitted to request.** Server-determined values like `actorId`, `tenantId`, `approvalState`, `isAdmin`, or `publishedBy` should not be accepted automatically from the request body.

### Runtime Validation

```ts
const CreateExportBodySchema = z.object({
  courseId: z.string().min(1).max(128),
  format: z.literal("csv")
}).strict();
```

This is pseudocode using a Zod-like schema library. `.strict()` helps reject out-of-contract fields in the example, yet **does not authenticate identity, grade-export rights, or tenant**. The HTTP layer also needs body-size limits, rate limits, and safe parser error handling.

## 8. "Least Information" Complements "Least Privilege"

**Least privilege** limits the actions a principal can perform. **Minimized sharing** limits the data and context each component receives, sees, or forwards.

| Example | Least privilege | Minimized sharing |
| --- | --- | --- |
| Notification worker | Calls only notification delivery service | Receives only recipient/template and content-generation data |
| Parser worker | Cannot modify grade tables | Receives only input job reference, not full student profiles |
| Export worker | Required read-only DB role | Does not carry instructor's JWT in the queue |
| API gateway | No write access to grade DB | Does not copy raw tokens/cookies into tracing |
| Download service | Bucket is not public | Serves scoped report only, not all internal metadata |
| Logging pipeline | Writes only to log storage | Receives only allowlisted observability metadata |

A service permitted to **read** a database still does not need to **receive proactively** all data from another API. Conversely, passing a single field does not restrict privileges if the principal holds an all-powerful runtime credential.

Both principles must travel together and be verified independently.

## 9. Do Not Forward Full Tokens or Sessions Across Every Service

A convenient shortcut is passing the user's bearer token from the API gateway across services, queues, and workers, even where many components do not need it.

### Risks

- Downstream services accidentally write the token into logs or error traces.
- A token meant for one audience gets accepted by another if a verifier is misconfigured.
- Workers hold the token when a job runs after the user has logged out.
- Anyone accessing logs/queues can replay the bearer token while it remains valid.
- Every service must handle secrets and complex token lifecycles unnecessarily.

### Need-Based Approach

1. **Gateway/API verifies** credentials at the appropriate trust boundary.
2. **Downstream services** use their own workload identities to communicate.
3. If an action must run *on behalf of* a user, pass a **purpose-bound delegation**, such as token exchange / delegated tokens with matching scope and audience, or a server-managed job/capability.
4. Each recipient verifies proof per contract; never trust client-spoofable headers like `X-User-Id`.
5. Never place confidential tokens into queues, URLs, exceptions, or logs outside approved needs.

### Scope and Audience

```text
Login token:
  audience = learning-api
  permissions = requests under authenticated session

Delegation for export job:
  audience = export-worker or exact receiving service
  action = grades.export
  resource = course-42 of school-a
  lifetime = bounded to job

DO NOT INFER:
  learning-api token works at grading-admin-api
  export-worker can edit grades or read all tenants
```

Not every system needs token exchange. For many jobs, **a trusted job record + dedicated workload identity + execution-time authorization** is easier to govern than passing user bearer tokens far downstream.

## 10. Minimizing Identity Context Without Losing Accountability

"Not forwarding the entire profile" does not mean "no longer knowing who initiated the request."

A sensitive operation may need:

- Authenticated subject ID.
- Server-determined business action.
- Tenant/resource scope.
- Job ID, request timestamp, and relevant state.
- Policy-mandated audit trail.

It does not necessarily need:

- User's email, phone number, address, or photo.
- Every role across every tenant.
- Full list of courses ever attended.
- Raw cookies, JWTs, authorization headers, or secrets.
- Every device/browser metadata field.

### Audit Question Matrix

| Audit question | Sufficient data |
| --- | --- |
| Who initiated? | Verified principal ID or audit-model reference |
| What action? | Standardized action code |
| On which resource? | Verified resource ID/scope |
| When? | Trusted timestamp |
| Outcome? | Allowed/denied/failed, standardized status code |
| Correlate steps? | Safely managed correlation ID |
| Need raw token/profile? | Usually **no**; retain only for very specific, risk-assessed needs |

Audit logs must be protected with appropriate access controls, retention, and governance. **Minimizing context** is not erasing evidence needed for incident investigation.

## 11. Headers, Proxies, and Context Passed Through Gateways

Many systems pass context via headers:

```http
X-User-Id: teacher-7
X-Tenant-Id: school-a
X-Is-Admin: true
X-Role-List: teacher,operator
X-Trace-Context: ...
```

Such headers **are not trustworthy proof by themselves**. Clients can send arbitrary headers if the gateway fails to strip them. Backends can also be called directly or reached via another proxy.

### Gateway → Backend Contract

- The gateway strips or overwrites client-supplied sensitive identity/context headers.
- The backend accepts identity only from a **trusted channel or verifiable proof**, per approved architecture.
- No bypass path to the backend exists where unprotected headers are still treated as identity.
- Forwarded headers contain only **genuinely needed attributes**; never mechanically forward the entire user profile or permission set.
- Every backend still checks action/resource if the gateway is not delegated that business decision.
- Internal headers enforce size limits, schemas, and provenance controls.

### Better Example

```text
Client -> Gateway:
  Authorization credential + courseId + format

Gateway -> API:
  verified identity proof over trusted channel
  bounded/validated request body

API -> PDP:
  subjectId + action=grades.export + verified course resource
```

This path avoids forwarding `allRoles`, `passwordHash`, or `rawBearerToken` through every service.

## 12. Context Over Async Queues: Passing References Instead of Large Snapshots

When an API creates an export job, a bloated message might carry the entire grade sheet, requester email, roles, token, and filter config. This creates a **sensitive data replication path** into the message broker, retry store, and dead-letter queue.

### Anti-Pattern

```json
{
  "jobId": "job-987",
  "actor": {
    "id": "teacher-7",
    "roles": ["teacher", "admin"],
    "token": "BEARER_TOKEN_PLACEHOLDER"
  },
  "tenantId": "school-a",
  "courseId": "course-42",
  "approved": true,
  "rows": [
    {"studentId": "s-1", "name": "Example A", "score": 8.5}
  ],
  "storageSecret": "SECRET_PLACEHOLDER"
}
```

### Reference-Based Design

```json
{
  "jobId": "job-987",
  "eventId": "event-001"
}
```

The job store (with restricted access) holds the data genuinely required for coordination:

```text
jobId
requestedBy (verified principal ID)
action = grades.export
tenantId + courseId (from authoritative source)
format = csv (validated input)
state = QUEUED / RUNNING / CANCELLED / DONE
createdAt / expiresAt or matching TTL policy
authorization policy/version/reference if required by system
```

The worker loads the job from the trusted source, authenticates its own identity, verifies scope and authorization conditions per contract at runtime, and queries only the data needed for the report.

**Trade-off:** this introduces a dependency on the job store and can add query load. Ensure availability, idempotency, transactional job creation/event emission, retries, and fail-secure behavior. Never use minimal payloads as an excuse to skip checks when the job store errors.

## 13. A Job ID Is a Reference, Not Automatically a Capability

An unguessable ID does not guarantee authorization by itself. If the worker or download API accepts any `jobId` and returns data:

```http
GET /api/reports/job-987/download
```

then anyone who knows or obtains the ID can cross boundaries if authorization is missing. This is an **object-level authorization** problem, not solved merely by making IDs longer.

### Requirements for References

1. `jobId` references a record with a trusted source and defined scope.
2. The download API authenticates the caller and checks permissions on the report/job per policy.
3. The worker cross-checks the job against tenant/resource and task type, never trusting self-declared scope from the queue.
4. Job state/expiration is verified; never process canceled or expired jobs against contract.
5. Any token/capability must carry **intentionally issued authority** with audience/scope/lifetime, not merely an ID string.

A pre-signed URL can act as a capability allowing access within its signed lifetime. The system must evaluate URL sharing, revocation, and TTL length; never equate it with live login authority.

## 14. Protecting Integrity and Provenance of Server-Generated Context

Even when the request DTO is small, the API can still be tricked into using mis-sourced data:

```text
Client: courseId=course-B, tenantId=school-B
Actor: teacher of school-A
Policy: grades.export on course-B
```

If the actor's `tenantId` is taken from the body, the policy may evaluate against the wrong tenant. The server must:

- Verify the actor from session/token/workload identity.
- If the actor belongs to multiple tenants, verify membership and selected tenant context.
- Load the resource within authoritative scope and verify the exact relationship.
- Determine the action from the use case, never accepting `isAdmin`, `force`, or weaker actions from the client.
- Never turn a past `ALLOW` decision into an unscoped boolean across all access paths.

### Minimization and Provenance Must Go Together

```text
{ courseId } from client        -> requested resource
{ actorId } from authn server    -> verified identity
{ tenantId, courseId } from DB   -> authoritative resource scope
{ decision } from PDP            -> contextual policy result
```

All four sources may appear in a single use case, yet they must not be merged into one `context: any` object where the receiver cannot tell which fields carry authority.

## 15. Designing Context Objects by Need and Capability

A `RequestContext` abstraction holding everything is a common anti-pattern:

```ts
// ANTI-PATTERN.
interface RequestContext {
  rawHeaders: Record<string, string>;
  cookies: Record<string, string>;
  accessToken: string;
  user: FullUserProfile;
  allTenantRoles: Record<string, string[]>;
  dbAdmin: AdminDatabaseClient;
  secrets: Record<string, string>;
  logger: Logger;
  trace: Record<string, unknown>;
}
```

Any helper needing only `traceId` gains visibility into the entire user profile, tokens, and DB admin client. This increases misuse, accidental logging, and cross-dependencies.

### Small, Specialized Contexts

```ts
type CorrelationContext = Readonly<{
  correlationId: string;
}>;

type VerifiedActorContext = Readonly<{
  actorId: string;
  activeTenantId: string;
}>;

type ExportRequest = Readonly<{
  courseId: string;
  format: "csv";
}>;

type ExportJobRef = Readonly<{
  jobId: string;
  eventId: string;
}>;
```

**Do not treat TypeScript types as runtime protection:** callers can still forge objects or cast types. Types clarify contracts, while authentication, identity boundaries, DB/IAM permissions, and authoritative sources must be enforced in reality.

### Do Not Turn a "Super-Context" into a Service Locator

If every function receives a `ctx` granting access to every repository, secret, and service, modularity and least privilege become hard to enforce. Pass **only the dependencies genuinely required**, behind narrow interfaces, while also bounding the workload's effective privileges.

## 16. Context and Permissions Over Time: Avoiding Stale Snapshots

An `ALLOW` decision may be valid at `t1` yet no longer valid at `t2`:

```text
t1: Instructor assigned to course-42 -> API creates job
t2: Assignment revoked or course changes state
t3: Worker processes job containing "approved": true from t1
t4: Report is published or downloaded
```

If the worker treats `approved: true` as an unexpiring license, the context has been used outside its original conditions.

### Design Options

| Model | Description | What to control |
| --- | --- | --- |
| **Revalidate on use** | Worker re-checks permissions when running | PDP availability, permissions at point of use |
| **Bounded delegation** | Job receives scoped/time-limited capability | Issuance, revocation, audience, and no scope widening |
| **Intentional snapshot semantics** | Certain approved jobs are allowed to finish | Explicitly define how far t1's decision carries |
| **Conditional execution** | Check version/state at commit | Abort writes if underlying data/conditions changed |

No single answer fits every business case. However, **never let individual callers consume cached context without a policy**. Where immediate revocation is required, still-valid tokens or pre-signed URLs may fall short without additional controls.

### TOCTOU Must Be Addressed Explicitly

Between when the API loads the course and when the worker writes the file, permissions, state, owner, and tenant can change. Reducing request fields alone does not fix **time-of-check to time-of-use**; the design must coordinate authorization checks and final operations under a consistent contract.

## 17. Trace Context Is Not Security Context

Distributed systems commonly propagate trace IDs, span IDs, baggage, or correlation IDs to stitch logs across services. This is observability metadata, not a license for business operations.

```text
traceparent / correlationId:
  Used to correlate requests and events.

Do not infer:
  Same traceId means same user or already authenticated.
  Baggage "tenant=school-a" is an authoritative tenant.
  Header "role=admin" in trace is valid authority.
```

### Risks of Propagating Full Baggage

- Contains emails, usernames, tokens, addresses, sensitive IDs, or request bodies.
- Automatically spreads to services/telemetry backends/partners unforeseen by the designer.
- Large sizes, key counts, or values create cost and resource pressure.
- A client-sent baggage key gets treated as trusted business data.

### Practical Direction

- Allowlist truly needed tracing metadata; cap key/value sizes.
- Never place secrets, raw credentials, or unneeded PII into baggage.
- Treat external tracing headers as **untrusted input requiring validation**, not identity.
- Separate authoritative audit identity from correlation metadata.
- Inspect auto-instrumentation settings and request/response capture levels.

**Preserve observability and incident investigation capabilities**, without copying the entire security context onto every span.

## 18. Logging: Minimizing Context to Reduce Data Exposure

A dangerous pattern:

```ts
// ANTI-PATTERN.
logger.info("export requested", {
  headers: req.headers,
  body: req.body,
  user: req.user,
  context: req.context
});
```

This can record authorization headers, cookies, personal data, and permission claims; logs may be backed up, shipped to an observability vendor, or retained longer than the session.

### Replace with Designed Events

```ts
logger.info("grade_export_requested", {
  correlationId,
  actorRef: actor.id,
  action: "grades.export",
  resourceRef: course.id,
  outcome: "ACCEPTED",
  jobId: job.id
});
```

This event is only an example. Recording `actorRef` and `resourceRef` must also have a justified need, access control, retention limit, and data-policy handling. Not every log needs user IDs or tenant IDs.

### Observability Protection Table

| Data | Typical need | Recommendation |
| --- | --- | --- |
| Correlation ID | High for diagnostics | Standardized/bounded; never authority |
| Action and outcome | High for sensitive audits | Record standardized codes |
| Resource ID | Event-dependent | Restrict and protect per policy |
| Student email/name | Usually unneeded in technical logs | Avoid, or use controlled references |
| Access tokens, cookies | Should not be logged | Mask/redact at pipeline and emitter |
| Full request/response | High risk | Off by default; controlled debug procedures |
| Secrets/DB passwords/signing keys | Never needed | Never write to logs/traces |

Combine **preventing emission at the source**, controlling serializers/log middleware, and backup filters. Redaction only at the final sink can miss unexpected output paths.

## 19. URLs, Query Strings, and Returned Errors Also Share Context

Context can travel further than developers intend, especially via URLs and errors.

### Do Not Arbitrarily Put Credentials and Sensitive Data in URLs

```text
Inappropriate:
  GET /download?access_token=...&studentEmail=...&allRoles=...

Better direction:
  GET /api/reports/{reportId}/download
  + protected authentication mechanism
  + server checks permissions on exact report
```

URLs can appear in browser history, reverse-proxy logs, telemetry, bookmarks, shared links, or `Referer` headers depending on browser/policy settings. Avoid putting bearer tokens, sessions, or unneeded personal data into query strings.

**Controlled exception:** a pre-signed URL is a capability intentionally designed for URLs. When chosen, apply appropriate object scope, action, TTL, distribution controls, log protections, and revocation rules; never treat it as an ordinary publicly shareable URL.

### Errors and Exceptions

Anti-pattern:

```ts
// ANTI-PATTERN.
throw new Error("Export failed: " + JSON.stringify({
  body: requestBody,
  token: rawToken,
  fullUser: userRecord
}));
```

An error sent to the client, error tracker, or logs can leak the exact sensitive context the request sought to avoid forwarding.

Return standardized business error codes, a correlation ID, and just enough information for the client; log technical details under strict control without attaching raw tokens, secrets, or entire payloads.

## 20. Multi-Tenant Systems: Share the Exact Scope, Not the Whole Organization

The learning platform serves multiple schools. An instructor may be affiliated with one or more schools, yet each request typically operates on **one resource or scoped set**.

### Anti-Pattern

```ts
type EntireUserContext = {
  actorId: string;
  everyTenantMembership: TenantMembership[];
  everyRole: string[];
  everyCourseAssignment: CourseAssignment[];
  cachedPolicyDecisions: Record<string, boolean>;
};
```

If this context is passed to every service, components needing only a job ID receive full permission histories and multi-school assignments. A log, cache, serializer bug, or service compromise then exposes far more data.

### Minimal Scope for a Course Export Operation

```text
Actor: server-authenticated principal
Action: grades.export
Resource: course-42
Tenant: school containing course-42, cross-checked from authoritative source
Delegation: only if policy allows, bound to action/resource/lifetime
Job: created ID and state
```

**Never pass a list of permissions across all tenants for the worker to pick from.** The API and PDP should decide the allowed scope; the worker loads the authoritative job and uses matching identity and data-access privileges.

### Cross-Tenant Paths to Review

| Path | Risk from overly broad context | How to narrow |
| --- | --- | --- |
| Search API | Passing `allTenantIds` and unbounded queries | Scope by actor, resource, and valid tenant |
| Cache | Key contains only `courseId` or `actorId` | Key/delegation aligned with data; avoid wrong-scope decision caches |
| Export job | Message carries entire course list | Job ref to verified scope |
| Notification | Sends entire student profile | Recipient DTO + minimal content |
| Analytics | Copies raw records into events | Schema-defined, purpose-bound, reduced-data events |
| Backup/logs | Stores full request context | Never copy secrets; control access/retention |

A `tenantId` reduced to a single string can still be **spoofed**. Schema minimalism never replaces tenant verification against a trusted source.

## 21. Confused Deputy When Privileged Services Accept Caller-Chosen Context

**Confused deputy** happens when a privileged component executes an unauthorized request from an initiator because it fails to distinguish the service's own permissions from the permissions delegated to the request.

Example:

1. `export-worker` uses a multi-tenant DB read role to serve all schools.
2. The API creates a job holding caller-submitted `tenantId` and `courseId`.
3. The queue forwards the message verbatim; the worker trusts it as an approved job.
4. An instructor at school-A can request exporting a course belonging to school-B.

Even when the message shrinks to three fields, the flaw persists without an **authoritative job source and authorization checks**. Minimized sharing works only when context is trimmed **properly**, not when provenance evidence is discarded.

### Three Layers Against Confused Deputy

- **Ingress:** server authenticates actor, checks resource permissions, and resolves tenant via trusted data.
- **Handoff:** job store protects job scope/action/origin; queue carries a reference, never making permission decisions.
- **Execution:** worker has its own identity, verifies job, state, expiry, and policy authorization/delegation; DB/storage enforces minimal effective privileges.

A service authenticated via mTLS is not automatically authorized to run every action on behalf of users. **Service identity** and **end-user/delegated authority** must be evaluated separately.

## 22. TypeScript Example: API Does Not Copy Security Context into the Job

The following is **TypeScript-style pseudocode with schema validation**. Dependencies are conceptual interfaces; they must be implemented and tested in a real system.

```ts
type VerifiedPrincipal = Readonly<{
  id: string;
  tenantId: string;
}>;

type PolicyDecision = "ALLOW" | "DENY" | "UNAVAILABLE";

type Course = Readonly<{
  id: string;
  tenantId: string;
  state: "OPEN" | "ARCHIVED";
}>;

type ExportFormat = "csv";

type ExportDependencies = {
  courses: {
    findWithinTenant(
      tenantId: string,
      courseId: string
    ): Promise<Course | null>;
  };
  policy: {
    evaluate(input: {
      subjectId: string;
      action: "grades.export";
      resourceId: string;
      tenantId: string;
    }): Promise<PolicyDecision>;
  };
  jobs: {
    createAuthoritativeJob(input: {
      requestedBy: string;
      action: "grades.export";
      tenantId: string;
      courseId: string;
      format: ExportFormat;
    }): Promise<{ id: string }>;
  };
  events: {
    publishJobRef(input: {
      jobId: string;
      eventId: string;
    }): Promise<void>;
  };
  ids: {
    nextEventId(): string;
  };
};

async function requestGradeExport(
  actor: VerifiedPrincipal,
  body: unknown,
  deps: ExportDependencies
): Promise<{ status: number; jobId?: string }> {
  // Input schema is validated on server; never accepts role/tenant/token.
  const parsed = CreateExportBodySchema.safeParse(body);
  if (!parsed.success) return { status: 400 };

  let course: Course | null;
  try {
    course = await deps.courses.findWithinTenant(
      actor.tenantId,
      parsed.data.courseId
    );
  } catch {
    return { status: 503 };
  }
  if (!course) return { status: 404 };

  let decision: PolicyDecision;
  try {
    decision = await deps.policy.evaluate({
      subjectId: actor.id,
      action: "grades.export",
      resourceId: course.id,
      tenantId: course.tenantId
    });
  } catch {
    return { status: 503 };
  }
  if (decision === "DENY") return { status: 403 };
  if (decision !== "ALLOW") return { status: 503 };

  // If course state affects eligibility, policy/use case must check it.
  if (course.state !== "OPEN") return { status: 409 };

  // Real contracts need transactional outbox/idempotency
  // to avoid creating a job without publishing the event.
  const job = await deps.jobs.createAuthoritativeJob({
    requestedBy: actor.id,
    action: "grades.export",
    tenantId: course.tenantId,
    courseId: course.id,
    format: parsed.data.format
  });
  await deps.events.publishJobRef({
    jobId: job.id,
    eventId: deps.ids.nextEventId()
  });

  return { status: 202, jobId: job.id };
}
```

### Key Properties

- The caller sends only `courseId` and `format`; **no role, approved, or accessToken fields** exist in the contract.
- `actor` must come from trusted authentication middleware, not the request body.
- The course's tenant is loaded from an authoritative source, never trusting client input.
- The action `grades.export` is fixed by the use case.
- The job store receives the **verified scope**, and the queue receives only `jobId` and `eventId`.
- Both `DENY` and `UNAVAILABLE` create no job.

### Where This Example Is Incomplete

The function does not yet handle exceptions from `jobs.createAuthoritativeJob` and `publishJobRef`, check-to-create races, quotas, idempotency, multi-membership data, or revocation policy. In production, use transactional job creation and event emission (such as transactional outbox where appropriate), safe error handling, rate limiting, and runtime permission enforcement.

**TypeScript types are not proof of identity or authorization.** An internal caller can construct an object of the same shape; the system must control actual sources and call paths.

## 23. Worker Receives Only a Job Reference Yet Enforces Full Authorization

```ts
// Pseudocode: dependencies and transactions must be implemented.
type JobRefMessage = Readonly<{
  jobId: string;
  eventId: string;
}>;

type JobRecord = Readonly<{
  id: string;
  requestedBy: string;
  action: "grades.export";
  tenantId: string;
  courseId: string;
  state: "QUEUED" | "RUNNING" | "DONE" | "CANCELLED";
  expiresAtMs: number;
}>;

async function processExportMessage(
  message: JobRefMessage,
  worker: TrustedWorkloadIdentity,
  deps: WorkerDependencies,
  nowMs: number
): Promise<"PROCESSED" | "REJECTED" | "DEFERRED"> {
  // Authn/queue permissions must protect the message intake path.
  if (!(await deps.workloadPolicy.mayExport(worker))) {
    return "REJECTED";
  }

  let job: JobRecord | null;
  try {
    job = await deps.jobs.findAuthoritative(message.jobId);
  } catch {
    return "DEFERRED";
  }
  if (!job || job.action !== "grades.export" ||
      job.state !== "QUEUED" || nowMs >= job.expiresAtMs) {
    return "REJECTED";
  }

  let decision: PolicyDecision;
  try {
    decision = await deps.policy.evaluate({
      subjectId: job.requestedBy,
      action: "grades.export",
      resourceId: job.courseId,
      tenantId: job.tenantId
    });
  } catch {
    return "DEFERRED";
  }
  if (decision === "DENY") return "REJECTED";
  if (decision !== "ALLOW") return "DEFERRED";

  // Claim must be atomic/idempotent; avoid duplicate processing.
  const claimed = await deps.jobs.claimIfQueued(
    job.id,
    message.eventId
  );
  if (!claimed) return "REJECTED";

  // Scoped reader and private writer still hold minimal infrastructure privileges.
  await deps.exporter.writePrivateReport({
    jobId: job.id,
    tenantId: job.tenantId,
    courseId: job.courseId
  });
  return "PROCESSED";
}
```

The worker **does not** rely on `tenantId`, `role`, `approved`, or bearer tokens from the message. It fetches context from the controlled job store and policy. Still, production code must handle **failure state transitions, report emission idempotency, TOCTOU/revocation protections, and effective privileges**.

If business rules allow a job approved at creation time to finish after revocation, define explicit bounded delegation rather than mechanically revalidating the end user; that choice belongs to the policy owner, not a worker default.

## 24. Principles for Data in Storage, Caches, and Responses

Context can be shared implicitly via databases, caches, object storage, and serializers, not just HTTP or queues.

### Cache Keys and Authorization Context

A cache such as `cache["grades:" + courseId]` can serve wrong data if scope, tenant, publication state, or viewer is not reflected per policy. Yet **you should not fix it by stuffing all claims and tokens into the cache key**.

Design to:

- Cache data according to public/private classification, scope, and validity conditions.
- Include **only components needed for correctness** in cache keys, never raw bearer tokens.
- Apply TTL/invalidation when relationships or policies change.
- Separate multi-tenant data, avoiding shared keys for differently scoped results.
- Never allow private response caches to serve one user's output to another.

### Response Minimization

Instead of returning the full entity:

```ts
// ANTI-PATTERN.
return res.json(studentDbRow);
```

use a projection with approved fields:

```ts
return res.json({
  id: student.id,
  displayName: student.displayName,
  publishedGrade: visibleGrade
});
```

Responses must follow **object-level authorization**. A small DTO does not turn an unauthorized record into an authorized one. Private responses should also use cache headers matching architecture and sensitivity.

### Protecting Storage

Do not place full JWTs, emails, or personal info into object/bucket key names unnecessarily. Object keys can surface in URLs, logs, and metadata. Use managed IDs/scopes; storage policies and the download PEP continue restricting access.

## 25. Controlling Context in Webhooks and Partner Integrations

A partner webhook is an **external → system** boundary. Even when a partner holds a valid signature, the payload does not carry authority to mutate arbitrary data.

### Minimal Payloads May Suffice

```json
{
  "jobId": "grading-job-12",
  "eventId": "partner-event-77",
  "resultRef": "result-55"
}
```

The receiver checks source/partner via keys or corresponding proof, enforces replay protection, loads the job from an authoritative source, and verifies `resultRef` is bound to that job/partner/tenant. Passing the result directly inside the webhook may still be necessary when protocol and business needs require it; **a reference is not always superior**.

### Context Never to Trust

- Partner-asserted `tenantId` or `userRole` treated as a license.
- `isApproved: true` outside the business workflow.
- Scope beyond the assigned job or partner.
- Shared admin access keys for "easier integration."
- Full student profiles in every event merely for job matching.

**An HMAC signature verifies protocol origin and integrity**, not that a partner is permitted to update any student, course, or school. Combine identity, job authorization, and narrow write rights.

## 26. Test Plan: Verifying Less Sharing Without Missing Authority

### Test Case Matrix

| ID | Scenario | Expected | Evidence |
| --- | --- | --- | --- |
| MS-01 | Authorized instructor creates export for assigned course | Allowed; creates properly scoped job | Job record and output |
| MS-02 | Client omits role/tenant fields from body | Still works when identity and resource are valid | No reliance on client claims |
| MS-03 | Client adds `isAdmin=true`/`permissions` | Rejected or ignored per schema | No out-of-scope privileges/jobs |
| MS-04 | School-A instructor sends real `courseId` of school-B | Does not export B's data | Two-tenant fixture |
| MS-05 | Student calls export directly bypassing UI | No unauthorized job created | DB/queue before–after |
| MS-06 | API creates job while queue receives only `jobId` | Message has no token/profile/grade rows | Event schema/capture |
| MS-07 | Worker receives message with forged `tenantId=school-b` | Does not take scope from that field | Job lookup and report state |
| MS-08 | Queue message contains raw token | Rejected by schema or unused/unstored | Inspect payload and logs |
| MS-09 | Message with nonexistent `jobId` | Creates no report | Job/report store |
| MS-10 | Duplicate or replayed message | Does not repeat exports against rules | Idempotency state |
| MS-11 | Canceled/expired job | Not processed against contract | State/expiry check |
| MS-12 | User loses access while job is queued | Follows defined revocation policy | Permissions and outcome at t2 |
| MS-13 | PDP or job store fails | Never falls back to self-declared scope | Fault injection |
| MS-14 | Another user knows `jobId` and tries downloading | Denied when unauthorized | Download API |
| MS-15 | Spoofed `X-User-Id`/`X-Tenant-Id` sent | Does not alter principal/tenant | Gateway/backend tests |
| MS-16 | Trace header/baggage contains spoofed token/email | Never logged or trusted as authority | Trace/log inspection |
| MS-17 | Middleware errors and logs request | Never logs raw cookies/authorization body | Log redaction tests |
| MS-18 | Cache read from another tenant | Never receives out-of-scope data | Tenant-scoped cache fixture |
| MS-19 | New secret field added to entity | DTO does not automatically emit it | Response serialization test |
| MS-20 | Request contains oversized context | Enforces size/depth/resource limits | Bounded input test |
| MS-21 | Worker identity attempts to write grades | Blocked by DB/IAM permissions | Runtime identity test |
| MS-22 | Slow DB/storage with repeated retries | No retry storm or public fallback | Fault/resource test |

### Test Quality Criteria

To evaluate properly:

1. Include a positive baseline for valid requests/identities/resources.
2. Use a real `courseId` from another tenant; do not conclude anything from a nonexistent ID.
3. Inspect **queue payloads** as well as logs/traces, not just HTTP responses.
4. For async workers, verify the consumer processed or rejected before concluding.
5. Compare DB, job, queue, and storage state **before and after** denied requests.
6. Run IAM/DB permission tests with actual or equivalent workload identities, never using admin as a stand-in.
7. Document environment scope, build, policy version, and unverified areas.

## 27. Jest/Vitest Example: Verifying Both Authorization and Transmitted Data

The helpers below are **pseudocode** and must be implemented in the real application. The example accesses no real credentials or personal data.

```ts
describe("Minimizing context passed across requests", () => {
  let fx: TestFixture;

  beforeEach(async () => {
    fx = await createFixture({
      tenants: ["school-a", "school-b"],
      captureQueueMessages: true,
      captureSanitizedLogs: true
    });
  });

  afterEach(async () => {
    await fx.cleanup();
  });

  it("sends only job reference and does not copy token", async () => {
    const res = await fx.as(fx.teacherA).postExport({
      courseId: fx.courseA.id,
      format: "csv"
    });

    expect(res.status).toBe(202);
    const event = await fx.events.forJob(res.body.jobId);
    expect(Object.keys(event).sort()).toEqual(["eventId", "jobId"]);
    expect(JSON.stringify(event)).not.toContain(fx.fakeAccessToken);
    expect(JSON.stringify(event)).not.toContain(fx.studentA.email);
  });

  it("client-supplied role and tenant do not grant permissions", async () => {
    const jobsBefore = await fx.jobs.count();
    const res = await fx.as(fx.studentA).postExport({
      courseId: fx.courseB.id,
      format: "csv",
      tenantId: fx.tenantB.id,
      isAdmin: true,
      roles: ["tenant-admin"]
    });

    expect([400, 403, 404]).toContain(res.status);
    expect(await fx.jobs.count()).toBe(jobsBefore);
  });

  it("job store failure does not make worker trust queue scope", async () => {
    await fx.jobStore.simulateUnavailable();
    const before = await fx.reports.count();

    await fx.queue.publishAsTestProducer({
      jobId: fx.jobA.id,
      eventId: "test-event",
      tenantId: fx.tenantB.id,
      approved: true
    });
    await fx.workers.waitForHandlingOrDeferral();

    expect(await fx.reports.count()).toBe(before);
  });

  it("does not write raw request authorization into logs", async () => {
    await fx.as(fx.teacherA).postExport({
      courseId: fx.courseA.id,
      format: "csv"
    });
    const logs = await fx.logs.forCurrentRequest();

    expect(JSON.stringify(logs)).not.toContain(fx.fakeAccessToken);
    expect(JSON.stringify(logs)).not.toContain("Authorization:");
  });
});
```

### Scope of Conclusions

The first test proves **the event schema is right in the fixture**, not that every data sink has stopped copying tokens. You must check retries, dead-letter queues, logs, traces, message archives, and other event-publishing paths.

The third test must not pass merely because the worker never ran; there must be evidence that the worker encountered the unavailable job store and chose defer/reject per policy. Log tests must collect from real logging pipelines, not just a mock logger.

## 28. Fault Injection: Minimization Still Enforces Fail-Secure

A failing dependency can tempt developers to "temporarily bring back full context so workers keep running" or "trust client info when the DB is unreachable." Such fallbacks break the design.

| Controlled fault | Dangerous fallback | Expected behavior |
| --- | --- | --- |
| PDP unavailable | Trust `permissions` in body | Create no sensitive job or data |
| Job store unavailable | Trust `tenantId` in message | Worker defers/rejects, never reads out of scope |
| Identity provider unresponsive | Use self-asserted `X-User-Id` | Never construct privileged principal |
| Expired token/capability | Use old token in queue | Never bypass validity policy |
| Tenant lookup DB error | Drop `WHERE tenant_id` to retry | Never widen query scope |
| Private storage failure | Return full report in response/log | Never emit data over unapproved paths |
| Trace backend error | Dump raw request to error | Never log secrets or full context as fallback |
| Queue congestion | Attach full data to "save queries" | Keep schema and bounded backpressure |
| Duplicate job processing | Issue multiple unintended URLs/files | Proper idempotency |

**Fail-secure design does not require the same HTTP status for every fault.** What is mandatory is that missing authority proof or loss of authoritative context **never escalates privileges** and never creates sensitive side effects.

## 29. Case Study: Shrinking Context in a Multi-Tenant Grade Export System

### 29.1. Initial Architecture

A system provides CSV report exports for schools. It has `web-api`, `export-queue`, `report-worker`, `grade-db`, and a report store.

The API receives `ExportContext` containing:

```text
actorId, email, roles[], permissions[], tenantId, courseId,
allCourseAssignments[], studentRows[], accessToken, cookie,
isApproved, retryCount, requestHeaders, tracingBaggage
```

The API puts the entire object onto the queue. The worker reads `tenantId` and `isApproved` from the message to export reports, using a DB role that reads multiple tenants. The full message goes to the dead-letter queue on failure.

### 29.2. Threat Scenarios

1. A school-A user modifies `tenantId` or `isApproved` to export school-B data.
2. An application with queue read access captures an instructor's access token.
3. The dead-letter queue retains grade lists for months beyond the report lifecycle.
4. The worker processes a job after the instructor's permission is revoked by trusting a stale cache.
5. Full request bodies are written to the tracing backend containing emails and student data.
6. A token meant for the frontend is accepted by another service with weak audience validation.
7. Oversized messages raise costs and backlogs, affecting multiple tenants.

### 29.3. New Design

```text
Frontend:
  POST /exports { courseId, format }

Web API:
  - Authenticate actor from verified credentials.
  - Look up resource/tenant from trusted source.
  - Check grades.export permission.
  - Create job record with scope, actorRef, state, expiry.
  - Send {jobId, eventId} via queue.

Worker:
  - Authenticate workload identity.
  - Load job from job store.
  - Verify state/permissions per point-in-time policy.
  - Read data through scoped reader.
  - Write report to private storage.

Download API:
  - Check actor + reports.download + report resource.
  - Provide download path aligned with policy.

Logging/tracing:
  - Log correlation ID, action, outcome, and minimal refs.
  - Never log tokens, cookies, raw bodies, or studentRows.
```

### 29.4. Risk → Control → Verification

| Risk ID | Risk | Decision | Verification test |
| --- | --- | --- | --- |
| R-01 | Client self-asserts role/tenant | Small schema, actor/resource from authoritative source | `isAdmin` body rejected / has no effect |
| R-02 | Token spreads to queue | Never serialize credentials; job reference | Inspect payload, DLQ, and logs for zero tokens |
| R-03 | Student rows duplicated | Worker queries on demand and writes private | Queue holds no rows, storage restricted |
| R-04 | Worker confused deputy | Job lookup, PEP, and narrow DB permissions | Forged/wrong-tenant messages export nothing |
| R-05 | Stale permissions on delayed jobs | Clear point-in-time/delegation policy | Revocation test per contract |
| R-06 | Data leak via telemetry | Event allowlist, source redaction | Traces/logs contain no unneeded PII |
| R-07 | Knowing jobId allows download | Download PEP | Someone else knowing ID is still denied |
| R-08 | Payload clogs queue | Small messages, quotas, and retry caps | Bounded stress/fault tests |
| R-09 | Job store failure | Defer/reject, never trust self-declared scope | Fault injection emits no report |
| R-10 | Config drift | Review effective permissions and schemas | CI/integration + deployment checks |

### 29.5. Expected Outcome

The team can pinpoint **which exact fields each service receives**, **where authoritative scope/permissions come from**, and **where sensitive data still resides**. A queue compromise no longer automatically exposes JWTs, profiles, and grade sheets simply because they were copied into every message.

### 29.6. Trade-Offs and Residual Risks

- Workers add one job-store read; if the store fails, jobs are delayed.
- Requires transactions/outbox and idempotency to keep jobs/events consistent.
- Audits still need actor and resource references despite minimal events.
- If the worker's DB role still reads multiple tenants, a runtime scope bug still has impact; add extra controls.
- A legitimately authorized account can still abuse exports within its rights; use quotas, audits, and monitoring.
- An issued pre-signed URL may remain usable within its validity window, depending on policy and revocation support.

**The goal is not the fewest bytes at all costs**, but the least propagation of data and capabilities **while preserving correctness, security, and operability**.

## 30. When Should You Not Over-Minimize Context?

Reducing context is not a rigid rule that "every message may only contain an ID." A system must weigh:

### Availability

If every job carries only a reference and the job store suffers a wide outage, workers cannot process jobs. The answer is building availability, retry/backpressure, durable data, and recovery rules—**not copying arbitrary tokens/admin scopes into the queue**.

### Business Consistency

Some workflows require an approved snapshot, such as a transaction amount or document version at approval time. In those cases, store a **purposeful, field-bounded, protected, versioned** snapshot rather than reloading live state every time and shifting semantics unexpectedly.

### Audit and Traceability

A system retaining no references to the initiator or action will struggle during incident investigations. Keep **necessary and sufficient evidence**, under proper access controls and retention periods.

### Performance

Reloading everything on every request can increase latency. Normalized context can be cached or passed, provided scope, origin, TTL, and invalidation are defined; never turn caches into unexpiring authority.

### Architectural Cost

Job stores, policy services, token exchange, and specialized adapters add complexity. Add components based on the threat model and operational needs. **A modular monolith with narrow interfaces and proper authorization** can still beat splitting many services that all pass full contexts around.

## 31. Context Review Process for an API or Job

1. **Map the path:** client, proxy, API, PDP, queue, worker, storage, DB, logs/tracing, and third parties.
2. **Inventory currently passed fields:** including headers, metadata, context objects, tokens, trace baggage, and nested objects.
3. **Identify provenance:** client-asserted, gateway-verified, authoritative DB, policy, or telemetry data.
4. **Classify sensitivity:** credentials, PII, business data, permissions, IDs, operational metadata.
5. **Identify recipients and purposes:** does every hop need that field?
6. **Decide per field:** pass directly, turn into reference, reload from trusted source, or drop.
7. **Write API/event schema allowlists:** never auto-serialize full entities/sessions.
8. **Design authority:** where do actor, tenant, action, resource, and delegation come from?
9. **Define validity timing:** can permissions and state change across create–run–download?
10. **Design fail-secure:** if job store/PDP/identity fails, never fall back to self-declared information.
11. **Protect runtime:** scoped DB/IAM/storage, queue producer/consumer permissions, and secrets.
12. **Check observability:** request logs, traces, DLQs, error trackers, and caches contain no unneeded data.
13. **Test:** positive/negative/cross-tenant/replay/revocation/overload and observe side effects.
14. **Record decisions and review triggers:** schema changes, new consumers, fields, token flows, or logging middleware.

### Mini-ADR Template

```text
ADR ID: SHARE-003
Topic: Minimizing context in the grade-sheet export flow.

Boundary:
  Browser -> Export API -> Queue -> Worker -> DB/Storage.

Before:
  Client sends actorId, roles, tenantId, JWT, grade list;
  API copies full payload into queue and logs.

Decision:
  - Public request accepts only courseId + format.
  - Server authn produces trusted principal.
  - Resource/tenant come from authoritative source.
  - grades.export action and PEP controlled by use case.
  - Job store holds minimal actorRef/scope/state/expiry.
  - Queue carries only jobId/eventId.
  - Worker uses workload identity and scoped DB/storage.
  - Never log raw tokens, cookies, requests, or grade rows.

Failure:
  PDP/job store unavailable -> do not create/export unauthorized data.

Freshness:
  Revalidate/delegation per approved job policy.

Verification:
  Inspect HTTP DTO, event schema, DLQ, logs, traces;
  cross-tenant/role spoof tests, replay, revocation,
  runtime IAM/DB/storage permissions, fault injection.

Trade-offs:
  Extra lookup/outbox/idempotency, latency and dependency.

Residual risk:
  Config drift, valid account abuse, unexpired issued URLs.

Owner/review trigger:
  Backend/Platform/Security;
  review on schema, token flow, job, trace, or consumer changes.
```

## 32. Hands-On Exercise: Redesigning an Over-Contexted Request

You are reviewing a system with two tenants, `School-A` and `School-B`. The frontend sends:

```json
{
  "courseId": "course-a-1",
  "format": "csv",
  "tenantId": "School-A",
  "actor": {"id": "teacher-a", "roles": ["teacher", "admin"]},
  "allAssignedCourses": ["course-a-1", "course-a-2"],
  "accessToken": "PLACEHOLDER",
  "isApproved": true,
  "studentRows": [{"id": "s-1", "score": 9.0}],
  "traceBaggage": {"email": "teacher@example.test"}
}
```

The API forwards the full object to the queue. The export worker has a DB role reading all fields. Once finished, the download API serves the file given only `jobId`. Logging middleware logs raw requests and exceptions.

### Requirements

1. Classify each field by **trust source, real need, and sensitivity**.
2. Propose a minimal HTTP DTO and queue event schema.
3. Specify what the job store must retain and who may read/write it.
4. Identify **at least five trust boundaries or data-copy paths**.
5. Write **two positive tests** and **eight negative/fault tests** covering tokens, cross-tenant, queue, logs, and revocation.
6. Propose handling when the job store or PDP is unavailable without widening access.
7. State performance/availability trade-offs and residual risks.

### Solution Hints

**HTTP DTO:** `{courseId, format}` with strict schema. `courseId` is only a requested ID that must be checked. `tenantId`, `roles`, `isApproved`, `allAssignedCourses`, and `studentRows` must not be taken from the client as authority or verified data. Credentials belong in the appropriate auth mechanism, never in the body or queue. Trace baggage does not need emails.

**Message:** `{jobId, eventId}`. The job store holds actorRef, action, verified tenant/course scope, status, and expiry. The worker loads the job, checks policy permissions, and reads only needed data via a scoped grade reader.

**Boundaries:** client–API, gateway–backend, API–job store, API–queue, queue–worker, worker–DB, worker–storage, download–storage, and API/logs/telemetry. Each path requires field classification and identity checks.

**Positive tests:** teacher A validly exports course A-1 and gets a properly scoped job; authorized teacher downloads their own report. **Negative/fault tests:** student cannot export; `isAdmin=true` body grants no privilege; School-B course rejected; token in body unused and unlogged; forged `tenantId=School-B` message ignored; duplicate message handled; worker lacks job store; PDP timeout; role revoked before worker runs; another user knowing jobId denied; trace baggage with email/token unlogged; worker identity cannot alter grades.

**Fail-secure:** when authoritative sources are unavailable, defer/reject per contract without falling back to self-asserted tenant/roles or admin access. **Trade-offs:** extra lookups, outbox and retry management; job store availability and point-in-time policy needed. **Residual risks:** abuse of valid accounts, DB/IAM config drift, or unexpired download capabilities.

## 33. Common Misconceptions

**"A smaller request is automatically safer."** If `jobId` is treated as authority or the worker holds DB admin rights without verifying the job, a single field can still be dangerous.

**"Removing `tenantId` from the payload achieves tenant isolation."** You must still bind actor, resource, and permissions to the tenant from an authoritative source.

**"Once the API authenticates, every service can use that token."** Audience/scope, provenance, and downstream service rights must be checked; avoid spreading bearer tokens needlessly.

**"The message broker is on an internal network, so all context is trustworthy."** Messages can still carry client input, duplicates, errors, or stale data.

**"Passing full objects makes logs easier to debug, so it is acceptable."** Logs/tracing/DLQs duplicate data and retain it long-term. Use metadata allowlists, correlation IDs, and controlled debugging methods.

**"Not passing principal IDs is more secure."** Stripping all initiator traces harms authorization, auditing, and investigations. Keep **sufficient trusted references**, without carrying full profiles.

**"TypeScript `readonly` or narrow interfaces already protect the data."** Types aid design, not runtime identity, authorization, or DB grants.

**"A validly signed JWT can be forwarded to any audience."** Tokens must be verified for issuer, audience, expiry, scope, and purpose.

**"Putting everything into context is good design because it scales easily."** A super-context exposes excessive data and capabilities to functions needing only an ID.

**"Context checked once never needs checking again."** Assignments, roles, job states, and download rights can change over time.

**"Every request must reload everything to avoid sharing."** Bounded snapshots/delegation/caches can be used when consistency contracts allow; tune to data and risk.

**"Because the queue carries only IDs, the queue needs no protection."** Publish/consume rights, replay, schemas, DLQs, and job lookups remain boundaries to verify.

**"Masking tokens in logs is safe enough."** Error trackers, traces, message archives, snapshots, and other outputs exist; best never to send tokens where they are unneeded in the first place.

## 34. Checklist: Minimizing Context Passed Across Requests

- [ ] Is all context across HTTP, gRPC, queues, webhooks, logs, traces, caches, and storage inventoried?
- [ ] Does each field have a purpose, recipient, trust source, and sensitivity classification?
- [ ] Does the public request DTO contain only inputs the caller is allowed to request?
- [ ] Are clients blocked from self-asserting `actorId`, `isAdmin`, `permissions`, or `approved` as proof of authority?
- [ ] Are tenant/resource verified from identity and authoritative sources?
- [ ] Are sensitive actions determined by the use case, preventing callers from swapping to weaker actions?
- [ ] Are raw sessions, JWTs, cookies, or access tokens kept out of jobs/events/logs?
- [ ] When using delegation, are scope, audience, lifetime, revocation, and evidence sufficient?
- [ ] Does each service receive only the context required for its responsibility?
- [ ] Are references used instead of full profiles/grade sheets where appropriate?
- [ ] Is `jobId` treated as a reference rather than an access license?
- [ ] Does the job store protect actorRef, scope, action, state, and TTL per policy?
- [ ] Does the worker have a PEP and dedicated workload identity, never trusting self-declared queue scope?
- [ ] Are DB/IAM/storage privileges narrowed per workload rather than relying solely on small schemas?
- [ ] Are payload size, nesting, message retention, and retries/DLQ controlled?
- [ ] Are raw requests/responses, Authorization headers, cookies, secrets, and unneeded PII excluded from logs?
- [ ] Do traces/baggage carry only allowlisted data and never act as authn/authz?
- [ ] Are URLs/query strings free of accidental tokens or personal info?
- [ ] Do response/cache DTOs enforce field allowlists and object/tenant authorization?
- [ ] Are freshness/revocation policies defined for jobs, tokens, caches, and download URLs?
- [ ] Do job store/PDP failures avoid falling back to self-asserted `tenantId`/`roles`?
- [ ] Do negative tests use real resources across at least two tenants?
- [ ] Do tests inspect queues, DLQs, logs, traces, and side effects rather than just HTTP status codes?
- [ ] Are there positive baselines plus replay, race, fault, and runtime configuration tests?
- [ ] Are architectural decisions, owners, trade-offs, and residual risks clearly documented?
- [ ] Do new consumers, context fields, or telemetry exporters trigger a re-review?

## 35. Key Takeaways

**Minimizing context passed across requests** applies **minimized sharing** to limit unneeded propagation of data, permissions, and secrets. A client generally needs to specify only **the proposed action and target resource**; the server verifies identity, resolves tenant/resource scope from authoritative sources, and decides authorization. Between services, pass **minimal context with clear provenance** or **references to bounded jobs/capabilities**, rather than copying full sessions, tokens, user profiles, and sensitive data across queues, logs, or traces. Yet **fewer fields do not mean fewer checks**: workers, DBs, storage, and download paths must still verify permissions, timing, and boundaries. Minimize **shared information** while retaining **verifiable authority, required auditability, and fail-secure behavior**.
