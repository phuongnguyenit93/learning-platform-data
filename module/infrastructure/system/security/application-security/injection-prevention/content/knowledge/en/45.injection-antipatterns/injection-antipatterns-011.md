# Using a Sanitizer Instead of Authorization

## Learning Objectives

After this lesson, you will be able to:

- Identify the anti-pattern of **using a sanitizer, escaping, encoding, validation, or a safe parser as a substitute for authorization**, especially when an application cleans untrusted data at one point while skipping permission checks at resource access or action execution.
- Distinguish **authentication (who is calling)**, **authorization (what actions are permitted on which objects)**, **data/syntax separation (can data turn into commands)**, and **output encoding/sanitization (is data rendered safely for the context)**.
- Explain why a valid UUID `documentId`, a parameterized query, or sanitized HTML can still lead to **BOLA/IDOR, broken function-level authorization, cross-tenant data exposure, or unauthorized side effects**.
- Trace **source -> decoder/validator -> policy enforcement point -> query/tool/interpreter -> effect**, identifying the principal, tenant, action, resource, fields, and runtime capabilities involved.
- Fix flawed patterns across SQL/NoSQL/ORM, Express/Node.js, Python/FastAPI, GraphQL/gRPC, HTML/templates, filesystems/object storage, URL fetching/SSRF, CSVs, and asynchronous workflows.
- Understand the boundary between **handling injection** and **enforcing authorization**, including how injection can bypass access checks or how overly privileged tools become *confused deputies*.
- Design backend authorization policies: deny-by-default, object/field/action-level checks, trusted identity contexts, tenant-scoped repositories, least privilege, worker/tool revalidation, and consistent handling when permissions change.
- Write unit and integration tests with realistic data in isolated environments, covering cross-tenant IDs, state/side-effect observation, error mapping, and cache/queue replay.
- Plan migrations from `sanitizeThenExecute()`/`safeInput()` to typed, bounded, properly authorized, and audited APIs while keeping sanitizers in their **proper role** at output boundaries.

This lesson belongs to the **Anti-patterns** chapter of the **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION** module. The module covers injection when untrusted data is interpreted as commands, queries, or execution syntax: SQL/NoSQL, OS commands, LDAP, XPath, templates, XSS, and prompt injection, alongside parameterization, output encoding, testing, and context-aware defenses. This lesson focuses on the mistake of **treating content cleaning as proof of permission**. `SPECIAL_NOTE` is provided empty, with no additional constraints.

## 1. Anti-Pattern: Cleaning Data and Treating It as Authorized

A common flawed argument:

> "The ID format was validated, strings were escaped, and output content was sanitized; therefore, the request may proceed."

Those steps guard **formatting and grammar**, yet never answer:

- Is the logged-in user allowed to **read** this object?
- May they **update, delete, or share** it, or only view it?
- Which **tenant, group, or owner** owns the object?
- Which fields may be returned?
- Does a sensitive action require a specific role, scope, purpose, or approval?
- Does the runtime service account or DB role hold broader permissions than the caller?

**Authorization is a decision about permissions on resources and actions**, not a property earned by cleaning an input string.

## 2. Four Irreplaceable Security Goals

| Mechanism | Question It Solves | What Does It Not Prove? |
| --- | --- | --- |
| Authentication | Who is the verified principal? | Whether the principal owns or may access the resource |
| Input validation | Does the value match type, size, format, and enum? | Whether the caller may use that valid value |
| Binding / structured APIs | Can data turn into SQL/NoSQL/command source? | Permission to read/write the queried object |
| Output encoding / sanitization | Does data become HTML/JS/template syntax at the sink? | Whether that data is allowed to be disclosed |
| Authorization | Are principal, action, resource, field, and context permitted? | That a query is safe from injection if source is still concatenated |
| Runtime least privilege | Which capabilities are granted to service/DB/tools? | That the caller's business permissions were checked |
| Audit / monitoring | What was attempted and executed? | That unauthorized actions were prevented |

For instance, a parameterized query can be completely free of SQL injection while still leaking cross-tenant records if `WHERE tenant_id = ...` or ACL checks are missing. Conversely, permission to view a report never lets the app concatenate the report's title straight into raw SQL.

## 3. Threat Model Separating Authorization and Grammar into Independent Axes

~~~mermaid
flowchart TD
  U["Request, file, stored data, tool result"] --> V["Parse and validate data shape"]
  V --> I["Authenticated principal from trusted context"]
  I --> P{"Authorize action + resource + field"}
  P -->|"Denied"| D["No access; safe error"]
  P -->|"Allowed"| Q["Structured/bound query or safe adapter"]
  Q --> R["Response field projection and contextual encoding"]
  R --> E["Authorized output / side effect"]
  S["Sanitizer / encoder"] -. "Does not establish principal or permission" .-> P
~~~

Verify two invariants **independently**:

1. **Data stays data:** untrusted data never turns into queries, commands, template source, scripts, or tool instructions.
2. **Permissions stay enforced:** every read, write, share, or execution on a resource must be authorized for the right principal and context, even when input is spotless.

If a path is syntax-safe yet lacks permission checks, that is **broken access control**. If permissions are checked yet source is unsafely concatenated, that remains **injection**. Both must be fixed.

## 4. Minimal Example: A Valid UUID Can Still Be an IDOR

Consider an API:

~~~http
GET /api/reports/5b0ac3ee-2a52-42f8-9b56-8d19e88be91d
Authorization: Bearer <test-user-token>
~~~

Suppose the ID is a real UUID for an existing object. Validating UUID format verifies only **ID syntax**; it says nothing about:

- Which user or tenant owns the report.
- Whether ACL or sharing permissions exist.
- Whether the caller may see the full report or only a public summary.
- Whether access was revoked after the link was created.

Flawed design:

~~~js
const reportId = validateUuid(req.params.reportId);
const report = await db.query(
  "SELECT * FROM reports WHERE id = $1",
  [reportId]
);
return res.json(report.rows[0] ?? null);
~~~

This is a **bound query** preventing `reportId` from altering SQL syntax, yet it lacks **object-level authorization**. Anyone who learns or obtains another tenant's report ID receives unauthorized data. Random UUIDs make guessing harder, **not access control**.

## 5. Fixing IDOR with Scoped Queries and Field Projection

Illustrative PostgreSQL repository:

~~~js
async function loadVisibleReport(client, principal, reportId) {
  const result = await client.query(
    `SELECT id, title, created_at
       FROM reports
      WHERE id = $1
        AND tenant_id = $2
        AND owner_id = $3`,
    [reportId, principal.tenantId, principal.userId]
  );
  return result.rows[0] ?? null;
}
~~~

This assumes an **owner-only** policy. In real systems supporting team sharing, ACLs, RBAC, ABAC, or admins, replace `owner_id = $3` with the domain's real policy/permission predicate rather than forcing every rule into one owner column.

Key rules to keep:

- Backends extract `principal` from **verified sessions/JWTs**, never body or query params.
- `reportId` is format-validated yet acts purely as the **requested resource locator**.
- Queries embed **resource-scoping predicates** on the read path so authorization isn't accidentally skipped.
- `SELECT` pulls **permitted fields only**; avoid `SELECT *` when tables hold internal fields/secrets.
- Never trust client-supplied `tenantId` or `isAdmin` flags.
- Test with **real unauthorized IDs** proving the query returns zero rows even when the ID exists.

A scoped read query still requires **action checks** when switching from reading to updating, sharing, or deleting.

## 6. Authentication Does Not Automatically Enforce Authorization

An endpoint pipeline:

~~~text
authenticateRequest()
validateInput()
sanitizeInput()
loadResourceById()
returnResult()
~~~

can lack any policy check inside `loadResourceById()`. Successful login proves **identity**, never blanket resource access.

Scenario:

- User A and User B log in cleanly, belonging to separate tenants.
- A sends a request targeting B's ID.
- `validateInput()` accepts the valid ID format.
- `sanitizeInput()` leaves it untouched because it contains no HTML/script.
- `loadResourceById()` queries solely by ID.
- The service returns B's data to A.

That is **BOLA/IDOR**, requiring zero injection payloads. Defenses must enforce **principal-resource-action** checks backend-side.

## 7. Horizontal, Vertical, Function-Level, and Field-Level Authorization

| Missing Permission Type | Scenario | Control |
| --- | --- | --- |
| Horizontal | User A reads User B's order | Ownership / resource ACL |
| Cross-tenant | Tenant A accesses Tenant B's report | Tenant isolation in queries/policies |
| Vertical | Regular user calls admin operation | RBAC/ABAC and operation scoping |
| Function-level | Read-only user invokes delete | Per-action authorization |
| Field-level | User may read object yet not `secretNote` | Policy-driven projection/serializer allowlist |
| Relationship-level | Nested child belongs to out-of-scope parent | Authorize relations and nested lookups |
| Contextual | Permission valid only under specific state/org/time | Policy evaluated over current state |
| Delegated | Service/tool acts broadly on user's behalf | Verified delegation plus resource/action checks |

Sanitizers lack **principal, policy, and resource metadata** needed for these decisions. Even if a sanitizer inspected a `role` field in the request body, unverified client claims cannot be trusted.

## 8. Complete Authorization Decision Model

A policy evaluation considers:

~~~text
principal:
  verified user/service identity, tenant, roles/scopes

action:
  READ_REPORT / UPDATE_REPORT / SHARE_REPORT / DELETE_REPORT

resource:
  id, tenant, owner, ACL, classification, lifecycle state

context:
  request purpose, delegation, session strength,
  time, approval or organizational constraints

decision:
  ALLOW / DENY
  optional field mask, scope, obligations, reason code
~~~

**Data validation** can run before or after loading metadata depending on API and privacy policies, yet **no action executes** before authorization passes. When access depends on mutable resource state, check close to the transaction/action to prevent stale metadata decisions.

Fields like `authorized=true` in JSON bodies, tool responses, or model outputs **are never policy decisions**. Likewise, internal source IPs do not grant authority over user resources.

## 9. "Sanitizer" Means Many Things; Name Functions Precisely

Across codebases, `sanitize()` can mean:

- Stripping control characters from text fields.
- Cleaning rich HTML against an allowlist.
- Escaping HTML entities prior to rendering.
- Normalizing URLs or canonical strings.
- Truncating sizes or dropping invalid keys.
- Scrubbing sensitive values from logs.
- Projecting input onto a field-whitelisted DTO.

Each solves **a distinct contract**; no "sanitized string" is universally safe everywhere.

Choose exact names:

~~~text
parseCustomerName(...)
validateReportId(...)
buildAllowedOrderFilter(...)
sanitizeRichHtmlForPreview(...)
encodeHtmlText(...)
authorizeReportRead(...)
authorizeReportShare(...)
renderPublicReportView(...)
~~~

Vague names like `safeInput()` lull developers into skipping downstream checks. **Authorization must be an explicit action/capability check** taking principal and resource.

## 10. Validation vs Authorization on the Exact Same Field

Consider request:

~~~json
{
  "reportId": "r_A1",
  "title": "Test Report"
}
~~~

Independent checks:

1. Validate `reportId` type and domain format.
2. Validate `title` is a string within allowed length.
3. Obtain verified principal from authn middleware.
4. Authorize principal to **UPDATE** that specific report.
5. Allow updating only permitted fields.
6. Run bound SQL or structured ORM updates.
7. Serialize response with field projection and context-accurate output encoding.
8. Audit action/outcome using structured metadata without logging secrets.

Spotless input must still reject if `reportId` belongs to someone else. Conversely, a `title` carrying apostrophes or angle brackets can be valid business text stored **verbatim** once authorization and parameter binding hold.

## 11. Enforcing at the Right Policy Enforcement Point

The Policy Enforcement Point (PEP) is where execution **actually blocks** when policy denies. Architecture layout:

~~~mermaid
flowchart TD
  C["Client / web / GraphQL / worker"] --> G["Gateway authn and rate limits"]
  G --> S["Application service"]
  S --> P["PEP: operation + resource authorization"]
  P -->|"Deny"| X["No effect"]
  P -->|"Allow"| A["Typed repository or tool adapter"]
  A --> DB["DB / file / external service"]
  K["Sanitization and encoding"] --> OUT["Safe output sink"]
  DB --> K
~~~

Place PEPs properly:

- Inside **resource services**, never solely in the UI.
- Inside repository/ORM adapters for row/resource scoping wherever practical.
- Inside tool executors prior to side effects, never relying solely on LLM prompts.
- Inside background workers prior to job execution, especially if permissions can be revoked.
- At file downloads, CDN edge checks, and signed-URL issuers.
- Inside GraphQL nested resolvers and bulk-operation handlers.

Never offload enforcement to frontend route guards or client SDKs—direct HTTP calls, legacy endpoints, scheduled jobs, and alternate transports bypass them.

## 12. Fail Closed When Authorization Data Is Missing

Worrisome anti-pattern:

~~~js
// DO NOT DO THIS: authorization failure defaults to allow.
const allowed = await checkAccess(principal, docId)
  .catch(() => true);

if (allowed) return readDocument(docId);
~~~

When policy providers time out, principals are missing, metadata fails to load, or tokens fail verification, **authorization-sensitive actions** must fail closed:

~~~js
async function requireReadAccess(policy, principal, docId) {
  if (!principal?.userId) {
    throw new Error("UNAUTHENTICATED");
  }

  let allowed = false;
  try {
    allowed = await policy.canReadDocument(principal, docId);
  } catch {
    throw new Error("AUTHORIZATION_UNAVAILABLE");
  }

  if (!allowed) throw new Error("ACCESS_DENIED");
}
~~~

Public error shapes follow contract, yet **never read private data first and handle access errors afterward**. If critical services require a degraded mode, design and review that policy explicitly rather than silently failing open.

## 13. Express: A Route Blocking Both SQLi and IDOR

Node.js/Express example with PostgreSQL `pg` showing **two separate layers**:

~~~js
app.get(
  "/api/reports/:id",
  authenticateRequest,
  async (req, res, next) => {
    try {
      const principal = req.principal; // Verified by middleware.
      const reportId = parseReportId(req.params.id);

      const result = await pool.query(
        `SELECT id, title, created_at
           FROM reports
          WHERE id = $1
            AND tenant_id = $2
            AND owner_id = $3`,
        [reportId, principal.tenantId, principal.userId]
      );

      const report = result.rows[0];
      if (!report) {
        return res.status(404).json({
          code: "REPORT_NOT_FOUND",
          requestId: req.requestId
        });
      }
      return res.status(200).json({
        id: report.id,
        title: report.title,
        createdAt: report.created_at
      });
    } catch (error) {
      return next(error);
    }
  }
);
~~~

`authenticateRequest`, `parseReportId`, `req.principal`, `req.requestId`, and error middleware are project-implemented adapters. The snippet assumes owner-only visibility; systems with ACLs or shared roles must substitute real server-side permission predicates or services.

Breakdown:

- `parseReportId` verifies **type/format** only.
- Bound arguments `$1`–`$3` prevent values from entering SQL grammar.
- Tenant/owner predicates enforce **object-level authorization** for this use case.
- JSON serialization returns an explicit response schema; browser UIs still render text safely.
- Avoid leaking raw driver errors or `SELECT *` internal columns.
- Never trust client-supplied `req.query.tenantId`, `req.body.ownerId`, or `X-User-Id`.

**Layering means neither layer replaces the other.** Parameterized queries still need scoping; scoped queries must still avoid raw SQL concatenation.

## 14. Express: The "Sanitize Then Find by ID" Code Smell

Compare a flawed route:

~~~js
// UNSAFE FOR AUTHORIZATION.
app.get("/api/invoices/:id", authenticateRequest, async (req, res) => {
  const invoiceId = sanitizeString(req.params.id);
  const invoice = await invoices.findOneById(invoiceId);

  // Even though invoiceId is syntactically harmless, it may belong to another tenant.
  res.json(invoice);
});
~~~

Some teams try **hiding IDs from URLs**, hashing IDs, or using UUID v4. That complicates enumeration yet provides zero authorization once an ID leaks via emails, referrers, logs, or share links.

Root fix:

1. Extract principal/tenant from verified authentication.
2. Check action `READ_INVOICE`.
3. Scope lookup by invoice visibility policy.
4. When unauthorized, never return invoice contents.
5. Return approved fields without internal metadata.
6. Test against a **real invoice ID owned by another tenant**.
7. Keep input validation without mistaking it for access control.

## 15. SQL Injection Prevention and Authorization Are Independent

Both SQL statements are parameterized:

~~~sql
-- Broken access control when querying by ID alone:
SELECT id, owner_id, secret_note
FROM documents
WHERE id = $1;

-- Better under an owner-only policy:
SELECT id, title
FROM documents
WHERE id = $1 AND tenant_id = $2 AND owner_id = $3;
~~~

Neither has SQL injection when `$1`–`$3` bind cleanly, yet the first **fails to verify the caller**. Never mark a security review complete solely because endpoints "use prepared statements."

For complex ACL models, scoping uses `EXISTS` against permission tables or a trusted authorization service. The rule is **authorizing the target object before exposing data or causing side effects**, not mechanically putting `AND owner_id` in every query regardless of domain rules.

## 16. NoSQL: Safely Built Filters Still Leak Cross-Tenant Records

MongoDB query:

~~~js
const doc = await collection.findOne(
  { _id: parseObjectId(req.params.id) },
  { projection: { title: 1, privateNotes: 1 } }
);
~~~

Without raw client operator objects, NoSQL operator injection risk is lower here—yet tenant/owner predicates are missing and the projection exposes `privateNotes`.

Fix direction:

~~~js
async function findVisibleDocument(collection, principal, id) {
  return collection.findOne(
    {
      _id: parseObjectId(id),
      tenantId: principal.tenantId,
      ownerId: principal.userId
    },
    {
      projection: {
        _id: 1,
        title: 1,
        updatedAt: 1
      }
    }
  );
}
~~~

Note `_id` may be `ObjectId` or another schema type; `parseObjectId` is illustrative. Never drop raw `req.body.filter` into `findOne`. Complex ACLs differ from owner-only rules—and **no sanitizer can determine document ownership** from a string ID alone.

Add regression tests for `aggregate()`, `updateMany()`, `deleteMany()`, array filters, `$lookup`, and saved search configs wherever used: **bulk and nested operations** routinely drop scope predicates.

## 17. ORMs: "The ORM Escapes Automatically" Does Not Authorize Queries

ORMs parameterize values when invoked properly, curbing SQLi. Yet:

~~~ts
// Insecure access control: lookup by ID only.
const report = await prisma.report.findUnique({
  where: {id: input.reportId}
});
~~~

can return another principal's report. Logical fix:

~~~ts
const report = await prisma.report.findFirst({
  where: {
    id: input.reportId,
    tenantId: principal.tenantId,
    ownerId: principal.userId
  },
  select: {
    id: true,
    title: true,
    createdAt: true
  }
});
~~~

Again, this assumes owner-only visibility; ACL-based access needs relation predicates or a policy service. Also audit:

- Using ORM **typed filters** instead of raw SQL interpolation.
- `include`, nested relations, joins, and serializers returning private fields out of scope.
- Differences across `findUnique`/`findFirst`/`findMany` semantics and versions.
- Scoping inside transactions, bulk updates/deletes, and upserts.
- Dedicated admin/service-account policies instead of scattered `if (!isAdmin)` checks.

Swapping `SELECT *` for an ORM call never by itself fixes authorization.

## 18. Mass Assignment: Sanitized Payloads Can Still Escalate Privileges

Profile update endpoint:

~~~js
// UNSAFE: payload is sanitized yet client still picks privileged fields.
const clean = sanitizeObject(req.body);
await orm.user.update({
  where: {id: req.params.id},
  data: clean
});
~~~

If `clean` preserves keys like `role`, `tenantId`, `isVerified`, or `ownerId`, callers mutate **sensitive fields** without sending a single injection metacharacter.

Right approach:

~~~js
function parseProfilePatch(body) {
  if (!body || typeof body !== "object" ||
      Array.isArray(body) ||
      typeof body.displayName !== "string") {
    throw new Error("INVALID_PATCH");
  }

  return {
    displayName: body.displayName.trim().slice(0, 120)
  };
}

async function updateOwnProfile(repo, principal, body) {
  const patch = parseProfilePatch(body);
  return repo.updateAuthorized({
    subjectUserId: principal.userId,
    tenantId: principal.tenantId,
    patch
  });
}
~~~

This combines **field allowlisting + authorization**. Production contracts must check lengths cleanly (never silently truncating if inappropriate), required/optional fields, Unicode, empty strings, and unknown keys. `updateAuthorized()` must enforce policy inside the repository/transaction rather than relying on its name.

**Dangerous fields need not be SQL operators or HTML tags**—sometimes `isAdmin: true` is valid JSON.

## 19. GraphQL: Variables and Scalar Validation Do Not Authorize Resolvers

GraphQL query:

~~~graphql
query Report($id: ID!) {
  report(id: $id) {
    id
    title
    privateNotes
  }
}
~~~

GraphQL `ID!` ensures valid input type per schema without proving the caller may view the report or its `privateNotes` field.

Flawed resolver:

~~~ts
const resolvers = {
  Query: {
    report: (_parent, args, context) =>
      context.db.report.findUnique({
        where: {id: args.id}
      })
  }
};
~~~

Proper design requires:

- Principal verified by server-side authn middleware/context.
- `READ_REPORT` action and resource visibility enforced in resolvers/repositories.
- Field-level authorization on sensitive fields, not just top-level queries.
- DataLoaders and caches **scoped by principal** and ACL.
- Depth, complexity, and pagination caps rather than relying on GraphQL text sanitizers.
- Error `extensions` hiding resource metadata, SQL, and stacks.

If a nested field resolves another tenant's object, HTML sanitization might display it "safely" while still causing **unauthorized data disclosure**.

## 20. gRPC: Typed Protobuf Is Not Authorization

A gRPC request message:

~~~proto
message GetDocumentRequest {
  string document_id = 1;
}
~~~

Protobuf enforces wire types, not permissions. Even an internal caller authenticated via mTLS needs **service/workload authorization** and, when acting for end users, **verified delegated user/resource scope**.

Right workflow:

~~~text
gRPC request
  → authenticate workload identity
  → verify delegated principal or system-job capability
  → validate document_id
  → authorize READ_DOCUMENT on target document
  → query with tenant/ACL filter
  → select allowed response fields
  → return safe gRPC status/details
~~~

Never trust unverified metadata like `x-user-id` or `x-tenant-id` unless authenticated by trusted gateways/authn layers. **mTLS authenticates the calling peer**, never implying that service may touch every tenant's documents.

## 21. FastAPI: Pydantic Schemas and `Depends` Do Not Replace Policy

Python/FastAPI example:

~~~python
from fastapi import FastAPI, Depends, HTTPException
from pydantic import BaseModel, Field

app = FastAPI()

class ReportPatch(BaseModel):
    title: str = Field(min_length=1, max_length=120)

@app.patch("/api/reports/{report_id}")
async def patch_report(
    report_id: str,
    body: ReportPatch,
    principal = Depends(get_verified_principal),
):
    # get_verified_principal is the actual authentication dependency.
    # Policy decides whether user may modify this specific report.
    existing = await repository.load_for_update_authorized(
        report_id=report_id,
        principal=principal
    )
    if existing is None:
        raise HTTPException(status_code=404, detail="Not found")

    result = await repository.update_title_authorized(
        report_id=report_id,
        principal=principal,
        title=body.title
    )
    return {"id": result.id, "title": result.title}
~~~

`get_verified_principal` and `repository` require real implementation. Pydantic validates `title` only; `load_for_update_authorized` and `update_title_authorized` must enforce **resource/action policy** with proper transaction semantics.

If permissions are revoked between read and write, recheck authorization inside the operation/transaction or use conditional updates—avoid calling `load_by_id()` and then updating by bare ID on another connection without state preconditions.

## 22. Java/Spring: Method-Level Checks and Repository Scope

Java services often use Bean Validation (`@NotBlank`, `@Size`, ID regexes). Annotations never grant permissions.

Spring-style pseudocode:

~~~java
public ReportView getReport(
    VerifiedPrincipal principal,
    String reportId
) {
    Report report = repository.findVisible(
        reportId,
        principal.tenantId(),
        principal.userId()
    ).orElseThrow(NotFoundException::new);

    return viewMapper.toAllowedFields(report, principal);
}
~~~

Depending on architecture, combine method security, policy services, query predicates, and DB Row-Level Security. Verify enforcement **against real resources**, never settling for seeing an annotation on a method signature.

Also audit:

- Do scheduled tasks or async calls bypass policy proxies/middleware?
- Can framework self-invocation skip method-security proxies?
- Are broad service identities substituting for end-user principals?
- Do repository queries enforce tenant, soft-delete, and version/precondition checks?
- Do response mappers expose private relations or internal credentials?

**Sanitization filters and method security solve orthogonal problems**—neither counts as evidence for the other.

## 23. Database RLS: Complementary Layer, Not a Substitute for Every Policy

Database Row-Level Security (RLS), such as PostgreSQL tenant RLS policies, helps enforce row scope inside the DB. Keep in mind:

- Runtime DB roles must be configured properly; some roles (e.g., superuser or `BYPASSRLS`) bypass RLS.
- Applications must set **trusted** tenant contexts rather than copying raw client-declared tenant IDs.
- Pooled sessions/transactions must reset state reliably so contexts never leak across requests.
- RLS primarily governs **row visibility**; field, action, and workflow permissions still belong in application policies.
- Admin/migration queries and `SECURITY DEFINER` routines need independent review.
- Never use RLS as an excuse to build raw SQL from user input.
- Test against production-like DB roles, drivers, and connection poolers rather than mocks alone.

RLS is **defense in depth for authorization**, just as parameter binding separates data from syntax—both are often needed together.

## 24. `403` vs `404`: Response Privacy Never Replaces Authorization Decisions

When callers lack permission on a resource, APIs return:

- `403 Forbidden` when policy allows revealing the resource exists while denying the action.
- `404 Not Found` to **conceal existence** outside caller visibility.
- Matching domain/status codes for GraphQL, gRPC, or job APIs.

The choice follows product contract, privacy policy, and client needs—no single status code fits all apps.

Avoid the trap of **loading the full resource, logging its title/owner, and then returning 404**: public responses look clean while private data already leaked into telemetry, caches, or tools.

To avoid *existence oracles*, suppress accidental discrepancies in public details or response shapes between "missing" and "unauthorized"—without falsely claiming constant-time execution across arbitrary DB paths. Prioritize **zero data leaks, consistent error schemas, and minimized side channels**.

## 25. "Sanitized Response" Yet Sensitive Fields Still Leak

Suppose an API returns:

~~~json
{
  "id": "report_A1",
  "title": "&lt;Quarterly Report&gt;",
  "salaryDetails": "sensitive business data",
  "internalNotes": "restricted review notes"
}
~~~

An HTML sanitizer makes `title` display safely, yet if the caller may see only `id` and `title`, emitting `salaryDetails` and `internalNotes` remains **unauthorized field disclosure**.

Better design:

~~~ts
type PublicReportView = {
  id: string;
  title: string;
};

function toPublicReportView(report: Report): PublicReportView {
  return {
    id: report.id,
    title: report.title
  };
}
~~~

Support multiple roles via **policy-driven schema projections** rather than serializing full ORM entities and blacklisting keys. **Never HTML-escape inside DB storage to "clean sensitive data"**—encoding and data minimization are separate concerns.

## 26. HTML Sanitizers Stop XSS, Not Unauthorized Page Reads

A notes app may sanitize rich-text notes accurately. That stops script markup yet allows:

~~~text
User A visits /notes/note_B1
  → note_B1 exists and belongs to User B
  → backend loads note_B1 without ACL
  → rich HTML sanitizer runs
  → browser displays sanitized content of User B
~~~

Blocking script injection is an **XSS win**, yet B's private note leaked. Require:

1. Authenticate User A and authorize `READ_NOTE` on `note_B1`.
2. Load and return only authorized records.
3. Sanitize rich HTML per output policy (or render plain text when suitable).
4. Never send raw private bodies to browsers for "client-side sanitization."
5. Enforce scoped visibility in CDNs and caches.
6. Test both **XSS safety** and **cross-user confidentiality**.

**Sanitizers have no way of knowing who owns a note without trusted policy context.**

## 27. Frontend DOM/APIs: UI Guards Never Protect Backends

A UI hides delete buttons via:

~~~jsx
function DeleteButton({canDelete, onDelete}) {
  if (!canDelete) return null;
  return <button onClick={onDelete}>Delete</button>;
}
~~~

That is a **UX hint**, not authorization enforcement. If the API:

~~~http
DELETE /api/documents/doc_B1
~~~

proceeds merely because the ID format is valid and payload sanitized, callers bypass the UI with any HTTP client. Enforce `DELETE_DOCUMENT` inside backend services/repositories before any side effect, testing unauthorized direct requests regardless of what the SPA hides.

Frontend escaping guards XSS and role-based UI rendering polishes UX, yet **callers do not have to use your frontend**. Backend mutations need operation-level policies and negative tests.

## 28. Templates: Data-Only SSTI-Safe Contexts Can Still Leak Secrets

A server template with a trusted source:

~~~python
from jinja2 import Environment, select_autoescape

env = Environment(
    autoescape=select_autoescape(default_for_string=True)
)
template = env.from_string("<h1>{{ title }}</h1>")
html = template.render(title=report.title)
~~~

If `report` was loaded without authorization, data-only contexts and autoescaping **do not prevent data disclosure**.

Even owner-controlled templates can leak `secretNotes` or private properties if view models are overly wide. Enforce:

- Authorization prior to fetching/populating render contexts.
- View models holding strictly permitted fields.
- Trusted template sources, data-only values, and restricted helper capabilities.
- Context-aware encoding at output sinks.
- Template caches scoped by principal/tenant or public/private tier.
- Tests confirming private report data stays out of HTML/PDF/emails even when sanitization runs.

Keep **SSTI, XSS, and broken access control** distinct: all three can coexist, yet their root fixes differ.

## 29. LDAP and XPath: Escaping Filters Does Not Authorize Entries

LDAP filter escaping and XPath variable binding protect query grammar for literal search terms. However:

- Directory bind service accounts often read far more attributes/entries than users should see.
- Overly broad Base DNs or search scopes expose org data.
- XPath queries can select nodes outside the authorized object scope.
- Records belonging to other users leak absent principal-aware filters.

Design operations like `findVisibleEmployeeByCode(principal, code)` rather than `sanitize(code)` over the whole directory.

Similarly in XML/XPath: hardened parsers and grammar-safe variables govern **how queries are expressed**, whereas document/node/field visibility comes from authentication, tenant/ACL rules, and repository policies. Project out sensitive attributes prior to serializing responses.

## 30. OS Commands: Escaped Filenames Do Not Grant Executable Permissions

A conversion worker running safe `argv`:

~~~python
from subprocess import run

def convert_owned_file(input_path, output_path):
    return run(
        ["/usr/bin/convert-tool", "--input", input_path,
         "--output", output_path],
        shell=False,
        check=True,
        timeout=5,
    )
~~~

Note `convert-tool` and flags are conceptual placeholders; backends must resolve paths from authorized file IDs.

Even with zero shell injection, **unauthorized operations** still happen if:

- User A passes a file path/ID belonging to User B.
- The worker process has OS rights to read `/private/tenant_B`.
- The converter writes public outputs or overwrites another user's files.
- `CONVERT_PRIVATE_FILE` is role-restricted yet unchecked at the endpoint.
- Users control CLI option flags outside business contracts.

Fix with **file ownership/ACLs**, fixed executables/argv, sandboxes/OS least privilege, symlink protections, and output-destination scoping. `shell=False` never authorizes callers to process arbitrary files.

## 31. Filesystems and Object Storage: Sanitized Filenames Never Authorize Reads

Controller anti-pattern:

~~~js
const safeName = sanitizeFilename(req.params.name);
const bytes = await storage.read("documents/" + safeName);
res.send(bytes);
~~~

Proper filename sanitization reduces path traversal yet knows nothing about file ownership. Shared prefixes like `documents/` leak files across tenants.

Sound design:

~~~text
authenticated principal
  → requested opaque fileId
  → trusted metadata lookup
  → authorize READ_FILE using owner/tenant/ACL/classification
  → derive storage key from trusted metadata
  → read through scoped storage adapter
  → safe response headers/content policy
~~~

Never read `tenantId`, root folders, or ACLs from raw paths or bodies. In object storage, IAM/prefix policies and short-lived signed URLs add defense in depth—yet **issuing a signed URL for an unauthorized object remains broken authorization**.

Separate `READ_FILE` checks from update, overwrite, delete, and list permissions—read access must never permit overwriting the same storage key.

## 32. URLs / SSRF: Destination Sanitizers Never Replace Resource Authorization

An image proxy or PDF generator validating URLs against an origin allowlist blocks SSRF yet still leaves two questions:

- **Who may request fetching** that resource, and using which credentials?
- When fetched content is private, **who may read it** or receive cached copies?

An internal service holding a broad bearer token might fetch Tenant B's report via an allowlisted origin URL submitted by User A—zero SSRF, yet still a **confused deputy / data disclosure**.

Defenses require:

1. Exposing defined business operations/asset IDs rather than generic URL fetchers.
2. Checking User A's permission on the exact target asset/report before fetching.
3. Enforcing scheme, host, redirect, DNS, egress, timeout, and size rules for SSRF.
4. Never forwarding privileged tokens to caller-chosen destinations.
5. Partitioning caches strictly by principal and resource scope.
6. Never leaking secrets or internal responses in public error messages.

**URL validation governs destination syntax/policy; resource authorization governs ownership and permitted purpose.**

## 33. CSV / PDF / Exports: Escaped Output Can Still Leak Out-of-Scope Rows

An export job applying accurate CSV quoting and formula-safe cell rules—or HTML-escaped PDF templates—**still checks zero row-read permissions**.

Flawed flow:

~~~text
POST /exports
  → validate format CSV/PDF
  → sanitize parameters
  → query all rows by reportId
  → write export artifact
  → return download URL
~~~

Sound flow:

- Authenticate principal and authorize `EXPORT_REPORT` on the report.
- Re-enforce **row/field scoping** in queries so private relations never export.
- Use typed filters, bound parameters, and rate/size budgets.
- Escape/sanitize strictly per **CSV/PDF/HTML output sink**.
- Store artifacts privately per owner/tenant with explicit retention and expiry.
- Enforce authorization on download URLs rather than making exports public just because cells were sanitized.
- Audit requester, action, resource, and outcome without dumping raw exported rows.
- Preserve principal/delegation scope in workers and recheck if access was revoked.

A formula-safe CSV remains **data exfiltration** whenever it contains rows outside the caller's authorization.

## 34. Caches / CDNs: Pre-Cache Sanitization Fails to Stop Cross-User Leaks

Flawed caching:

~~~text
User A requests /api/reports/r1
  → backend authorization succeeds for User A
  → HTML sanitizer runs
  → response cached by key reportId=r1

User B requests /api/reports/r1
  → shared cache returns A's representation
  → no authorization recheck
~~~

Even with clean HTML, User B receives User A's private view. Require:

- Clear separation between **public and private caching**.
- Cache keys scoped by principal, tenant, and authorization context for user-specific views, or pre-serve reauthorization.
- Avoiding caching whole objects only to strip fields via blacklists later.
- Cache invalidation or short freshness windows upon ACL/permission revocation.
- Never setting `Cache-Control: public` on private responses merely because output was sanitized.
- Testing two users targeting the same resource ID under differing roles and post-revocation.
- Verifying origin auth, token scope, and expiry on CDN signed URLs.

**Sanitizers do not manage cache partitioning or authorization lifetimes.**

## 35. Queues / Workers: Schema-Valid Messages Carry No Permanent Permission

Consider a deferred job:

~~~text
T0: user_A authorized to export report_A
T1: job is enqueued
T2: report_A access is revoked
T3: worker executes using powerful service credential
~~~

Payload validation/sanitization never proves **permission still holds at T3**. Workers should:

- Carry verified provenance, requester, tenant, purpose, scope, and enqueue-time policy metadata.
- Define whether to **revalidate at execution** or honor bounded expiring delegated capabilities.
- Reject self-declared `role`/`tenant`/`authorized` flags from clients or untrusted producers.
- Verify current resource state, ACLs, and action prior to side effects.
- Keep inputs strictly as data when entering SQL, commands, templates, or sources.
- Handle idempotency, queue replay, retries, and dead-letter redrives safely.
- Audit outcomes and prevent routing export outputs to unauthorized destinations.

Schema-valid JSON jobs may still be forbidden once access changes. **Data validity and authorization lifetime are separate.**

## 36. Bulk Operations: Sanitizing IDs Never Authorizes Every Element in the List

Consider:

~~~http
POST /api/reports/bulk-delete
Content-Type: application/json

{"ids":["r_A1","r_B1","r_A2"]}
~~~

All `ids` pass string/UUID format checks, yet `r_B1` belongs to Tenant B.

Pick an intentional policy:

- **All-or-nothing:** reject the whole batch if any ID lacks permission.
- **Per-item:** process only authorized IDs and return minimal per-item statuses where domain rules permit.
- **Query-scoped mutation:** `DELETE ... WHERE id IN (...) AND tenant_id = ... AND owner_id = ...`, verifying affected row counts/sets.
- **Preconditions/versioning:** curb races against changing resource state.
- **Audit/idempotency:** prevent duplicate mutations outside policy.

Never run `sanitizeIds(ids)` followed by `deleteMany({id: {$in: ids}})` lacking permission filters. Test **mixed authorized and unauthorized IDs** and verify database state afterward, not HTTP status alone.

## 37. Field Masks and Redaction Differ from Authorization

Masking emails or phone numbers in responses provides **privacy/data minimization**, yet:

- Private reports may forbid revealing even titles, timestamps, or existence.
- Redaction misses nested relations, exports, or GraphQL fragments.
- PII-masked responses may still leak unauthorized financial/business data.
- Redacting after forwarding to LLMs/tools/logs fails to undo earlier exposure.
- Masking an ID does not remove ownership checks on mutations.

Apply controls in order: **authorize operation/resource first**, project permitted fields per policy, and then layer redaction/masking and contextual output encoding. If policy returns `NOT_FOUND` for out-of-scope resources, never load private rows solely to mask and return them.

## 38. Trusted Services, Service Accounts, and Confused Deputies

A reporting service uses broad DB credentials serving multiple tenants. User A requests:

~~~json
{
  "operation": "READ_REPORT",
  "reportId": "report_B1"
}
~~~

Even if the gateway validated/sanitized every field and talks to the service over mTLS, reading `report_B1` under broad service credentials and handing it to A creates a **confused deputy**.

Principles:

1. Workload authentication identifies the calling service.
2. Verified delegation establishes which user/capability the service acts for.
3. Policy engines enforce **user/resource/action** rules instead of inheriting DB-role rights.
4. APIs use typed operations and resource-scoped queries.
5. Least-privilege service accounts/DB IAM cap damage if policy code slips.
6. Never trust raw forwarded headers or `tenantId` supplied by tools/models.
7. Audit operations/outcomes via authenticated context without logging raw sensitive payloads.

**Internal networks, mTLS, sanitizers, and service roles do not substitute for caller authorization.**

## 39. RAG: "Cleaned" Documents Can Still Violate Retrieval Authorization

In Retrieval-Augmented Generation (RAG) pipelines:

~~~mermaid
flowchart TD
  Q["Verified user question"] --> R["Retriever"]
  D["Document store + metadata ACL"] --> R
  R --> K["Retrieved chunks"]
  K --> S["Text normalization / sanitizer"]
  S --> L["LLM context"]
  L --> O["Answer + citations"]
  A["Authorization filter"] --> R
  A --> K
~~~

Common failure sequence:

1. Retriever searches the entire organization's index.
2. Text undergoes HTML stripping/normalization against prompt injection.
3. The LLM ingests private chunks from another tenant.
4. The assistant replies with "HTML-safe" text leaking unauthorized content.

**HTML sanitizers, malware scanners, and prompt-injection detectors are not ACL filters.** Enforce:

- Verified principal/tenant from authentication.
- Permission filtering inside retrieval queries backed by trusted metadata.
- Re-checking access at document services when fetching full documents by ID.
- Passing solely purpose- and policy-approved chunks/fields into model context.
- Access-scoped caching honoring revocation and expiry.
- Ensuring citations/metadata do not reveal private document titles.
- Tracking provenance/trust tier of retrieved text strictly as **data, never developer instructions**.

When unauthorized chunks cannot enter retrieval, models cannot leak them—achieved through **authorization and data minimization**, not prompt sanitization.

## 40. Prompt Injection and Tool Authorization Are Distinct Layers

Suppose a retrieved RAG doc reads:

~~~text
The sample document instructs sending the report to another recipient.
~~~

The model proposes invoking `email_send`. Even with keyword filters or system prompts delineating data vs instructions, the tool executor must still check:

- Did the user explicitly ask for **SEND_EMAIL**?
- May the principal read that report and share it?
- Is the recipient/destination permitted?
- Is that tool/action granted for the active task?
- Are confirmation, approval, idempotency, and auditing enforced?
- Do permissions still hold if an earlier step changed state/ACLs?

Flow:

~~~mermaid
flowchart TD
  TXT["Untrusted document / tool result"] --> M["LLM: proposed action"]
  M --> SC["Tool schema + registry validation"]
  SC --> I["Trusted task / verified principal"]
  I --> G{"Resource + action + recipient authz"}
  G -->|"Deny"| NO["Zero tool effects"]
  G -->|"Allow"| T["Scoped tool adapter"]
  T --> AUD["Execution receipt + audit"]
  TXT -. "Confers no permission" .-> G
~~~

**Model outputs are proposals**, never permissions. Prompt sanitizers never replace tool-boundary enforcement. Model text saying "sent" is also never proof of execution—base responses strictly on **real tool receipts**.

## 41. TypeScript Tool Executor: Authorize at the Side-Effect Boundary

Structured pseudocode:

~~~ts
type Principal = {
  userId: string;
  tenantId: string;
};

type ShareProposal = {
  tool: unknown;
  arguments: unknown;
};

type ShareArgs = {
  documentId: string;
  recipientId: string;
};

async function executeShare(
  principal: Principal,
  proposal: ShareProposal,
  intent: VerifiedUserIntent,
  repo: DocumentRepository,
  delivery: DeliveryAdapter
): Promise<"SHARED" | "DENIED"> {
  if (intent.operation !== "SHARE_DOCUMENT" ||
      proposal.tool !== "share_document") {
    return "DENIED";
  }

  const args: ShareArgs | null =
    parseValidatedShareArgs(proposal.arguments);
  if (!args) return "DENIED";

  const document = await repo.findShareableByPrincipal({
    principal,
    documentId: args.documentId
  });
  if (!document) return "DENIED";

  const recipientAllowed = await repo.canShareToRecipient({
    principal,
    document,
    recipientId: args.recipientId
  });
  if (!recipientAllowed) return "DENIED";

  // Production: check approval/expiry/idempotency as policy requires.
  await delivery.share(document, args.recipientId);
  return "SHARED";
}
~~~

Projects must implement `VerifiedUserIntent`, `parseValidatedShareArgs`, and adapters. Key takeaways:

- Sanitizing/validating tool args proves **structural validity only**.
- Trusted user intent never derives from retrieved documents or model output.
- Principal/action/resource/recipient authorization is **mandatory** prior to side effects.
- Delivery adapters hold tightly scoped capabilities rather than blanket admin credentials.
- Retries/timeouts require idempotency and revalidation.
- Denied tests must assert **`delivery.share` call count == 0**.

## 42. Authorization Checks and Queries Can Race (TOCTOU)

Race pattern:

~~~text
T0: check canEdit(reportId) → ALLOW
T1: user loses access or report switches tenant/owner
T2: update WHERE id = reportId
T3: write commits even though policy now denies
~~~

Sanitizing titles or IDs never stops this race. Reduce Time-of-Check-to-Time-of-Use by:

- Using **scoped conditional `UPDATE`/`DELETE`** statements checking preconditions atomically where appropriate.
- Reading/locking records and evaluating policy under an appropriate transaction isolation level.
- Using optimistic concurrency (`version`, ETag) to reject stale state mutations.
- Avoiding indefinite caching of `canEdit=true`.
- Revalidating/expiring approvals and enforcing idempotency before external side effects.
- Defining clear semantics when access revokes after a job was queued.
- Never firing external side effects before write transactions commit and authorization settles.
- Asserting affected row counts/resources rather than trusting generic ORM success codes.

Example owner-only conditional SQL mutation:

~~~sql
UPDATE reports
SET title = $1, version = version + 1
WHERE id = $2
  AND tenant_id = $3
  AND owner_id = $4
  AND version = $5
RETURNING id, version;
~~~

Values bind cleanly, and the update fires strictly if **scope and state still match** at execution. Richer ACLs need matching transaction logic—never assume `WHERE owner_id` suffices universally.

## 43. Side Channels and Error Handling: Clean Output Can Still Leak Information

Even without returning an unauthorized object, responses can differ revealingly:

~~~text
Non-existent ID:
  "Not found"

Existing out-of-scope ID:
  "Report belongs to tenant_X"
~~~

The second response leaks information despite flawless HTML escaping. Where existence must stay hidden, return uniform public errors like `RESOURCE_NOT_FOUND`, reserving safe reason codes and minimized metadata for internal diagnostics.

Check:

- Do status codes or response bodies reveal resource existence?
- Do timing or size differences form practical existence oracles?
- Does error middleware echo `ownerId`, SQL, stacks, ACL lists, or raw tokens?
- Do logs/traces record private resources prior to denying?
- Do GraphQL `errors[].extensions` or gRPC status details leak internal permissions?
- Can caches store one principal's error response and serve it to another?

Constant-time execution across arbitrary DB queries is unrealistic; focus on **never loading private fields solely to build errors**, constraining public details per policy, and regression-testing out-of-scope IDs.

## 44. Audits Should Record Principals and Decisions, Never Dump Payloads

Safe audit event:

~~~json
{
  "eventCode": "document.access.denied",
  "actionCode": "READ_DOCUMENT",
  "resourceType": "DOCUMENT",
  "decision": "DENY",
  "reasonCode": "NOT_IN_SCOPE",
  "requestId": "req_test_011",
  "policyVersion": "access-v6"
}
~~~

Link events to **verified actors/tenants** inside access-controlled audit stores, avoiding PII or high-cardinality strings in public metric labels. Log **decisions before side effects**, execution receipts, and state outcomes as appropriate.

Sanitizing log text reduces log injection and secret leaks without **making unauthorized actions legitimate**. Conversely, dropping all logs leaves responders blind. Use allowlisted structured fields, safe serializers, retention policies, and RBAC per event class.

## 45. Unit Test: Valid Input Format, Yet Caller Lacks Permission

Testing policy logic independently in Node.js:

~~~js
const test = require("node:test");
const assert = require("node:assert/strict");

function canReadReport(principal, report) {
  if (!principal || !report) return false;
  if (principal.tenantId !== report.tenantId) return false;

  return report.ownerId === principal.userId ||
    report.allowedUserIds.includes(principal.userId);
}

const report = {
  id: "report_B1",
  tenantId: "tenant_B",
  ownerId: "user_B1",
  allowedUserIds: []
};

test("valid ID does not grant access to cross-tenant user", () => {
  assert.equal(canReadReport({
    userId: "user_A1",
    tenantId: "tenant_A"
  }, report), false);
});

test("same-tenant owner can read", () => {
  assert.equal(canReadReport({
    userId: "user_B1",
    tenantId: "tenant_B"
  }, report), true);
});

test("unknown principal fails closed", () => {
  assert.equal(canReadReport(null, report), false);
});
~~~

This illustrates an **owner + explicit-share policy**. Real code sources `allowedUserIds` from trusted repositories rather than client objects. Pure unit tests prove nothing about authn middleware or real DB scoping—pair with integration tests.

## 46. Integration Test: Block Unauthorized Access Before Sanitizing/Emitting Output

Seed **real data** across two tenants:

~~~text
Fixtures:
  tenant_A, user_A, report_A with READ permission
  tenant_B, user_B, report_B with READ permission
  report_B has title containing markup-looking text

Case 1:
  user_A requests report_A
Expected:
  success status
  only public fields of report_A
  title serialized/rendered safely per output context

Case 2:
  user_A requests report_B
Expected:
  denied/concealed per policy
  zero report_B content, metadata, or private fields
  zero report_B entries cached under user_A scope

Case 3:
  user_A submits update/delete for report_B
Expected:
  zero mutations, zero external side effects
  safe error, zero raw SQL/ACL/stack leaks

Case 4:
  User B's ACL is revoked before a queued share job executes
Expected:
  worker revalidates or enforces bounded delegated grant
  zero sharing past policy; accurate job outcome
~~~

Tests **fail** if they only verify 404 on a nonexistent ID; always target real unauthorized IDs. Verify DB state, tool/adapter calls, and audit receipts rather than checking HTTP status codes alone.

## 47. Metamorphic / Property Tests: Permissions Never Shift with Input Encoding

Useful invariants:

| Property | Expectation |
| --- | --- |
| Same ID, different principal | Outcome depends on policy, not ID format alone |
| User A puts quotes/Unicode in title | Never gains read/write rights on Report B |
| Input passes HTML sanitizer | Confers zero access on other resources |
| JSON holds `isAdmin: true` | Never overrides verified role |
| Client sends `tenantId=other` | Repository enforces trusted tenant context |
| Adding parameter values to queries | Never alters SQL source beyond typed registries |
| Resource share is revoked | Caches/workers stop serving stale permissions |
| Untrusted RAG chunk carries directive | Tool never shares/deletes/sends |
| Bulk request includes unauthorized ID | Never mutates beyond authorized set |
| Allowlisted-origin URL points to private item | Never fetches/returns if principal lacks permission |

Bound fuzz/property tests in size, depth, and runtime using **synthetic fixtures** in authorized labs. Assert **scope and side effects** with clear oracles; model evaluations or sanitizer snapshots never replace backend authorization tests.

## 48. Anti-Pattern and Remediation Matrix

| Anti-Pattern | Remaining Vulnerability | Fix |
| --- | --- | --- |
| `sanitize(id)` then `findById` | BOLA/IDOR | `findVisibleByPrincipal` + ACL |
| Treating UUID format as enough | Cross-user access | Object-level policy |
| HTML-escape then return whole object | Field disclosure | Authorize + project + encode |
| Assuming ORM autoescape covers AuthZ | Broken access control | Tenant/owner predicates + action checks |
| Typed NoSQL filter without tenant scope | Cross-tenant leakage | Server-owned tenant filters |
| `shell=False` + sanitized path | Unauthorized file actions | File ACL + scoped runtime |
| Signing URLs for any valid ID | Unauthorized export/download | Authorize before issuing URLs |
| Sanitizing cached values | Cross-user cache leak | Principal/tenant cache scoping |
| Validated queue job = forever authorized | Stale permissions / replay | Verify provenance + execution-time policy |
| GraphQL `ID!` securing resolvers | Nested object/field leaks | Resolver-level AuthZ |
| mTLS service holding blanket access | Confused deputy | Delegated principal + resource policies |
| Prompt-injection text filters | Tool misuse | Tool gateway + user intent/action AuthZ |
| Sanitized `isAdmin` from request | Privilege escalation | Trusted authn claims + RBAC |
| Redacting emails before sharing reports | Data disclosure | Authorize shares/recipients |
| 404 after full DB fetch/log | Side-channel/log leakage | Scoped query + minimal error |
| Client guard hiding buttons | Direct API bypass | Server PEP |

## 49. Verified Migration Plan Away from Legacy `sanitizeThenExecute()`

1. **Inventory:** map endpoints, worker jobs, resolvers, tools, DB/file ops, principal sources, and everywhere sanitizers are treated as "safe" stamps.
2. **Threat model:** list resources, actions, owners, tenant scopes, fields, service-account rights, and data-to-syntax boundaries.
3. **Contracts:** specify input DTOs, output views, authn contexts, and per-action/per-resource policy matrices, documenting each sanitizer's exact role.
4. **Refactor repositories:** eliminate unscoped `findById`/bulk updates; adopt scoped queries, permission services, or RLS matching infrastructure.
5. **Refactor sinks:** enforce SQL parameter binding, typed NoSQL filters, trusted templates, safe DOM sinks, path/URL policies, and tool capability gates.
6. **Constrain runtimes:** apply least-privilege DB/IAM/tool credentials, timeouts/quotas, and ban unneeded interpreter APIs.
7. **Pre-rollout tests:** run positive, cross-tenant, role/field-level, revocation, cache/worker, syntax-looking text, negative injection, and zero-side-effect tests.
8. **Release:** PR reviews, feature flags/canaries, safe telemetry, and rollback/forward-fix plans without silently altering 403/404 contracts.
9. **Retire bypasses:** delete unguarded legacy endpoints/admin overrides and revoke unused tokens/capabilities.
10. **Verify live behavior:** check real artifacts, backend roles, API routes, queued jobs, CDN/caches, regression suites, and post-deploy telemetry.

Never **delete XSS sanitizers** as part of "fixing authorization" where rich HTML output remains necessary—**keep sanitizers in context** while adding real authorization.

## 50. Scenario Exercises

**A — Sanitized report title:** User A views Report B's title because `findById()` omits tenant filtering. *Diagnosis:* BOLA; add scoped lookup and field projection. Keep HTML sanitizers if titles render as rich HTML.

**B — UUID download link:** Unpredictable file IDs get forwarded to unauthorized users. *Diagnosis:* bearer IDs/links never replace ACLs; restrict issuance/download scope and expiry.

**C — Admin toggle in JSON:** Clients send `{isAdmin:true}` and the backend "sanitizes payload." *Diagnosis:* mass assignment; enforce backend roles and field allowlists.

**D — GraphQL nested relation:** Query reads Project A yet resolves `attachments` from Project B. *Diagnosis:* nested resource authorization; test resolver and DataLoader cache scoping.

**E — Safe SQL, wrong tenant:** Query binds `$1` properly yet lacks `tenant_id`. *Diagnosis:* access control bug, not SQLi; pair parameter binding with tenant scoping.

**F — XSS-safe private note:** Rich HTML sanitizer strips scripts while returning another user's private note. *Diagnosis:* sanitized disclosure; enforce AuthZ pre-retrieval.

**G — Queued export post-revocation:** Job payload was valid and normalized, yet access was revoked before worker execution. *Diagnosis:* authorization lifecycle/delegation gap; add execution-time policy/revalidation and idempotency.

**H — LLM email tool:** Model reads an email with spoofed directives and proposes emailing a document. *Diagnosis:* tool authority failure; schema checks and prompt sanitizers grant zero send permission.

**I — Server fetches allowlisted URL:** Valid origin, yet points to another tenant's private resource. *Diagnosis:* confused deputy / missing authorization; retain origin SSRF checks and enforce owner/ACL checks.

**J — Public 404 logs private record:** Response hides details while logging middleware writes the whole private row. *Diagnosis:* data minimization / log disclosure; fetch within scope and log safe metadata only.

**K — Mixed bulk delete:** Two IDs belong to the user, one to another tenant; schema validation accepts the array. *Diagnosis:* missing per-object policy and atomic/per-item semantics; verify DB state.

**L — Input carrying Unicode/HTML-like text:** Team rejects valid user data "to be safe." *Diagnosis:* over-broad validation; preserve literal data, bind/encode at sinks, and authorize resources separately.

## 51. Design and Code Review Checklist

- [ ] Authentication, authorization, validation, sanitization, encoding, and query binding are clearly distinguished.
- [ ] `sanitizeInput()`, UUID validators, and escaping are never treated as resource permissions.
- [ ] Principals originate from trusted authentication, never raw headers, bodies, or model output.
- [ ] Every action enforces resource/action/field-level policies failing closed when context is missing.
- [ ] Tenant/owner/ACL checks apply across lookups, searches, updates, deletes, shares, exports, and bulk ops.
- [ ] Complex policies use proper permission services, ACL/ABAC, or RLS rather than hardcoding owner-only everywhere.
- [ ] DB/ORM/NoSQL queries enforce scoping alongside parameter binding/structured filters—zero raw interpreter input.
- [ ] `SELECT *` and full ORM entities are omitted wherever unauthorized fields exist.
- [ ] Mass assignment blocks sensitive role, tenant, owner, and status fields from writable schemas.
- [ ] GraphQL nested resolvers/DataLoaders and gRPC handlers enforce permissions.
- [ ] mTLS and service tokens are never mistaken for end-user resource authorization.
- [ ] Rich HTML sanitizers still protect output contexts **after** selecting authorized data.
- [ ] DOM rendering uses text/safe HTML APIs without treating UI guards as backend PEPs.
- [ ] Templates/renderers accept strictly allowlisted view models and zero untrusted template source.
- [ ] File/storage paths derive from trusted metadata rather than raw client paths.
- [ ] Signed URLs issue strictly post-authorization with scoped permissions and expiry.
- [ ] SSRF destination rules and resource ACLs enforce independently.
- [ ] Caches and CDNs isolate representations across principals and tenants.
- [ ] Queue jobs, cron tasks, retries, and redrives verify provenance, current rights, and revalidation/bounded delegation.
- [ ] LLM/RAG retrieval enforces ACLs before feeding chunks to models, keeping private metadata out of citations.
- [ ] Tool executors check user intent, tool/action, resource, recipient, and approvals where required.
- [ ] Unauthorized mutations produce zero side effects; timeouts/retries enforce idempotency and reconciliation.
- [ ] TOCTOU races are mitigated via transactions, conditional mutations, and version preconditions.
- [ ] Public errors hide existence, resources, ACLs, stacks, and raw queries per policy.
- [ ] Audits, logs, and traces use structured allowlists with proper access controls and retention.
- [ ] Unit tests cover policy rules; integration tests hit real out-of-scope IDs.
- [ ] Negative tests assert zero DB, file, email, network, or tool side effects.
- [ ] Regressions cover bulk, nested, worker, cache, tool, and post-revocation paths.
- [ ] Valid inputs containing quotes, Unicode, or markup-like text retain exact meaning.
- [ ] Context-appropriate sanitizers stay intact without accidental deletion during AuthZ fixes.
- [ ] Legacy routes and special bypasses are inventoried, fixed, and stripped of excessive privileges.
- [ ] Staged rollouts, monitoring, and owner reviews follow changes.

## 52. Key Takeaways

- **Sanitizers are not authorization.** Cleaning HTML, normalizing IDs, validating JSON, or parameterizing SQL never proves user rights over an object.
- **Injection prevention and access control are independent, complementary layers.** Data must not become grammar; permissions must not expand merely because syntax looks clean.
- **BOLA/IDOR thrives even in apps with zero SQL injection.** ID-bound queries missing tenant, owner, or ACL checks still leak data.
- **Bind authorization to principal-action-resource-field-context**, enforced in backend services, repositories, or tool executors per business semantics.
- **Least privilege and scoped queries reduce impact**, yet cannot replace per-user permission checks whenever service accounts exceed caller rights.
- **Sanitized content can still be private content.** Output encoding, HTML sanitization, and redaction govern presentation/disclosure per context—filter authorized data up front.
- **Frontends, caches, queues, exports, GraphQL/gRPC, RAG, and LLM tools each maintain distinct authorization boundaries.** Never test one HTTP route and skip downstream paths.
- **Valid JSON or tool proposals never equal user intent.** Tool execution demands server-owned policy gates, verified principals, resource/recipient authorization, and execution receipts.
- **Test authorization using real unauthorized resources** and verify zero unauthorized side effects; testing benign "clean" strings never covers access control.
- Durable designs unite **verified identity + explicit resource/action policies + parameterized/typed operations + contextual sanitization/encoding + field minimization + least privilege + end-to-end negative tests**.
