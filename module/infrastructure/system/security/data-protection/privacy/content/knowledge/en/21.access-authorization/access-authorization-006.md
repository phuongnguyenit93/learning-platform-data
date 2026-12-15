# Row-level and field-level authorization

> **Chapter:** Access and Authorization  
> **Module:** `SECURITY_DATA_PROTECTION_PRIVACY` — protecting privacy across the entire personal data lifecycle, from purpose and data minimization to transparency, data subject rights, Privacy by Design, sharing, retention, deletion, and impact assessment.  
> **Focus:** Designing and verifying access permissions **down to each record (row-level authorization)** and **each data field (field-level authorization)**, based on identity, task, purpose, relationship with the data subject, and actual context. Authorization must be enforced at all layers capable of returning/retrieving data, not solely in the user interface.

## Learning Objectives

After this lesson, learners can:

1. Distinguish **authentication**, **authorization**, **object-level access**, **row-level access**, **field-/column-level access**, **purpose limitation**, and **data subject rights**.
2. Explain why a role like `support` or `instructor` is insufficient to decide **which records** and **which fields** an employee may view.
3. Build a **subject–action–resource–context–purpose** model for access control on an online learning platform, including multiple tenants and roles.
4. Design **default deny**, **least privilege**, **need-to-know**, **segregation of duties**, and controlled temporary privilege elevation.
5. Implement illustrative **PostgreSQL Row-Level Security (RLS)**, column read privileges, and API data projections; understand each layer's limits.
6. Protect **read, write, edit, export, search, statistics, GraphQL, caches, batches, and async tasks** without side-channel leaks.
7. Identify **IDOR/BOLA**, overbroad grants, `SELECT *`, overposting/mass assignment, frontend-only filtering, count leaks, and error leaks.
8. Design **audit metadata, monitoring, access reviews, break-glass, and JIT access** proportionate to both learner and employee privacy.
9. Write negative test matrices, cross-tenant checks, and pre-release authorization evidence.
10. Apply the model to an end-to-end case study, linking to data minimization, retention, data rights, and privacy risk assessment.

## 1. Scenario: logged in yet still seeing another's grades

An online learning platform exposes an API:

~~~http
GET /api/learners/20017/progress
Authorization: Bearer <valid-access-token>
~~~

Learner A logs in validly and receives their own progress data. A tries replacing `20017` with B's account ID in the URL. If the API only verifies a valid token without checking the **relationship between A and record B**, A can read B's data. That is **Broken Object-Level Authorization (BOLA)**, commonly manifesting as **Insecure Direct Object Reference (IDOR)**.

Suppose the system fixes that: A can read only their own record. However, the API still returns:

~~~json
{
  "learner_id": "learner-A",
  "course_id": "course-101",
  "completion_status": "COMPLETED",
  "last_activity_at": "2026-11-30T02:00:00Z",
  "internal_risk_label": "high",
  "staff_private_note": "Sensitive internal assessment",
  "billing_reference": "invoice-example-7"
}
~~~

A may have the right to view **their own progress**, yet is not automatically entitled to view every field in the record. Similarly, an instructor may view learner progress **in assigned classes**, without needing billing details or private support notes.

> **Lesson:** Access control has at least two independent dimensions: **which records** and **which fields**. Permitting someone to view a record does not mean permitting them to view every piece of data inside that record.

In privacy governance, we must also ask **why**: a support agent with case-based access must not look up an acquaintance's data out of curiosity.

## 2. Distinguishing authentication, authorization, and purpose of use

| Concept | Question answered | Example |
| --- | --- | --- |
| **Authentication** | Who or which service is making the request? | Token verified as belonging to account A. |
| **Authorization** | What action may this subject perform on which resource? | A views only A's progress. |
| **Row/object-level authorization** | Is this specific record/resource within permitted scope? | Instructor views learners in classes they currently teach. |
| **Field/column-level authorization** | Which fields are permitted to be read/written? | Support sees sync status, not private psychological notes. |
| **Purpose limitation** | Does data usage serve an organization-defined, permitted purpose? | Support looks up records when handling a valid support ticket. |
| **Data minimization** | Are each data field and granularity level necessary? | API returns error code and sync timestamp instead of full profile. |
| **Data-subject rights** | Which rights to request/access/rectify/erase/object apply under conditions? | Self-data export requests evaluated under applicable law. |

**Successful authentication does not imply successful authorization.** Even a valid-token request must be checked for permissions across **objects, fields, actions, and context**.

### 2.1. Never conflate permission types

- A **learner's rights to their own data** differ from Support staff's permissions.
- An **instructor's rights for an assigned class** differ from another instructor's.
- **View** permissions differ from **edit**, **export**, **share**, and **delete**.
- Technical role permissions do not create a **lawful basis** to process data for a new purpose.
- Consent/choice may govern one processing purpose, yet does not replace caller permission checks.

### 2.2. Example where two layers must both pass

A Support operation viewing learner progress may simultaneously require:

1. The actor holds an active support role.
2. A valid ticket is assigned to that actor.
3. The ticket binds to the exact learner being queried.
4. The action is permitted for the ticket.
5. Returned fields are only those needed to provide support.
6. Processing occurs under defined purposes and conditions.

If any key condition is missing, output must be restricted or denied appropriately; never return the entire record solely because of `ROLE_SUPPORT`.

## 3. What is row-level authorization?

**Row-level authorization** decides **which records** in a dataset may be read or modified by a subject in a given context.

For example, table `learner_progress`:

| tenant_id | learner_id | course_id | status | score |
| --- | --- | --- | --- | --- |
| School-A | L1 | C101 | COMPLETED | 82 |
| School-A | L2 | C101 | IN_PROGRESS | 65 |
| School-B | L3 | C101 | COMPLETED | 91 |

For learner account L1, only rows matching L1 are in scope. For a School-A instructor assigned class C101, rows L1 and L2 may be visible per approved task. A School-B instructor must not use the matching course code `C101` to view School-A learners.

### 3.1. Common row boundaries

- **By owner:** `learner_id == current_user`.
- **By tenant:** `tenant_id == current_tenant`.
- **By relationship:** learner enrolled in class/course taught by instructor.
- **By work assignment:** Support views only records tied to active tickets.
- **By region or unit:** operations staff manage only assigned groups.
- **By time:** temporary access valid only within approved window.
- **By source data state:** records held separately due to investigations/processing restrictions require dedicated rules.

**Tenant isolation does not mean free-for-all within a tenant.** Learners in School-A cannot automatically view each other's data; a tenant admin role may also need task-based limits.

### 3.2. Read and write have distinct policies

A learner may read their progress without being able to edit `score`. An instructor may update results for an assigned class without being able to move a learner to another tenant.

When implementing RLS, distinguish:

- `SELECT`: which rows are visible.
- `UPDATE/DELETE`: which rows may be affected.
- `INSERT`: which new rows may be created with which attributes.
- **Checking new values after UPDATE:** check not only the old row, but prevent modifying `tenant_id` or `learner_id` to shift data into another scope.

## 4. What is field-level authorization?

**Field-level authorization** decides **which attributes** of a resource may be read, created, edited, exported, or shared. In relational databases, this is often called **column-level privileges** or **column-level security**. In API/JSON/GraphQL, a field may be a nested property or derived value without a single 1:1 SQL column.

### 4.1. Example by role

| Field | Owning learner | Assigned class instructor | Case-assigned Support | Finance | Public |
| --- | --- | --- | --- | --- | --- |
| Course ID | View | View | View per case | Only when needed | May show if public |
| Completion status | View | View for assigned class | View per case | Usually unneeded | Not by default |
| Score | View when properly released | View per task | Not by default | No | No |
| Contact email | View/edit per rights | Not by default | May see masked version only | Only when needed for transaction | No |
| Billing info | Per account rights | No | No | Per assigned transaction | No |
| Internal support notes | Not automatically | No | Only authorized team | No | No |
| Sync error code | May display appropriate level | Possibly no | View per case | No | No |
| Sensitive inferred label | Per evaluated rights/conditions, not default | Not by default | Not by default | No | No |

This table is illustrative. **A JSON field may be computed from multiple sources**; check permissions across all source data and the inference level of the output.

### 4.2. Field-level **read** differs from field-level **write**

- `GET /profile` may return `display_name`, `timezone`.
- `PATCH /profile` may allow editing `display_name`, `timezone`.
- Yet never let clients submit `is_admin=true`, `tenant_id=other`, `account_status=APPROVED`, or `risk_label=low`.
- Being allowed to view a score does not grant permission to **edit** that score.

This is why **separate allowlists for readable fields and writable fields** are necessary.

### 4.3. Masking and omitting differ

**Masking:** controlled partial display, e.g., `t***@example.test`.  
**Omitting:** excluding the field entirely from the response.  
**Deny:** rejecting the whole operation because the caller is unauthorized.

No single option fits every API. A masked string can still leak identifying info; returning `null`, `hidden`, `403`, or field presence can disclose **data existence**. Choose semantics fitting permissions and functional needs.

## 5. Integrating row-level and field-level: two-dimensional checks

An output can be viewed as the intersection of two conditions:

~~~text
AllowedOutput(request) =
    AuthorizedRows(subject, action, context, purpose)
    projected to
    AuthorizedFields(subject, action, resource, context, purpose)

AND all applicable legal/policy conditions must be satisfied.
~~~

This is a **conceptual model**, not a calculation guaranteeing legality. For **write** permissions, new values, relationships, and business rules must also be verified.

### 5.1. Contextual safe query example

Instructor `T1` teaches `CLASS-7` in tenant A and only needs course progress:

- **Row scope:** learners enrolled in `CLASS-7` of tenant A.
- **Field scope:** learner ref, lesson ID, status, released scores when task allows.
- **Action:** `VIEW_COURSE_PROGRESS`, never `EXPORT_ALL` or `EDIT_SCORE` by default.
- **Purpose:** managing teaching activities for the assigned class.
- **Temporal scope:** while class teaching assignment remains valid.

If the instructor loses class assignment, the next query must re-evaluate permissions rather than trusting a long-lived session token carrying stale learner lists.

### 5.2. Never query everything first and filter later

A dangerous pattern:

~~~text
allRecords = database.selectAllLearners()
visibleRows = allRecords.filter(row => row.tenantId == currentTenant)
return visibleRows.map(row => removeSensitiveFields(row))
~~~

Even if the final response is filtered, all data passed through application memory, telemetry, caches, and possibly logs. Push **permission predicates into queries/data access layers** and fetch only needed fields from the source, paired with API-layer verification.

## 6. RBAC, ABAC, ReBAC: combine instead of picking one label

| Approach | Access based on | Strengths | Limitations alone |
| --- | --- | --- | --- |
| **RBAC** | Roles like LEARNER, INSTRUCTOR, SUPPORT | Simple, easy to manage functional rights | Cannot identify which records belong to a class/ticket |
| **ABAC** | Attributes of subject, resource, action, context | Expresses tenant, time, state, purpose | Requires trusted attributes and testable policies |
| **ReBAC** | Relationships between entities | Rights by class, team, owner, assignment | Must govern changing graphs/relations, avoid fake links |
| **PBAC/purpose-based** | Approved processing purpose | Links authorization to purpose limitation | Client-declared reason is insufficient; needs enforcement and governance |

Typical combination:

**RBAC** checks granted operation type → **ReBAC** resolves resource relationships → **ABAC** checks tenant, status, time, and conditions → **field projection** narrows data → **audit** logs appropriate outcomes.

### 6.1. Do not turn `purpose` into a caller-picked string

If a request sends:

~~~http
X-Access-Purpose: support
X-Case-Id: CASE-999
~~~

The server must verify the case exists, is active, is assigned to the caller, and binds to that exact account. Otherwise, anyone can swap headers to bypass purpose limits.

### 6.2. Authorization may need multiple sources of truth

Systems may need:

- IAM/SSO confirming user and active roles.
- Tenant membership and tenant admin rights.
- Enrollment/teaching assignments.
- Support case/incident registries.
- Purpose policies and data catalogs.
- Data rights/processing restriction decisions under applicable conditions.

Any attribute source that is slow, failing, or out of sync must follow **appropriate fail-safe rules**, especially for sensitive data access.

## 7. Permission decision architecture: PDP and PEP

The **Policy Decision Point (PDP)** decides access; the **Policy Enforcement Point (PEP)** forces every action through that decision.

~~~mermaid
flowchart LR
    U["Learner / Instructor / Support"] --> AUTH["Authentication / Session"]
    AUTH --> API["Gateway + API"]
    API --> PEP["Authorization Enforcement"]
    PEP --> PDP["Policy Decision Point"]
    PDP --> IAM["Roles / Tenant Membership"]
    PDP --> REL["Enrollment / Class / Case Relations"]
    PDP --> CTX["Purpose + Context / Time"]
    PDP --> CLASS["Data Classification + Field Rules"]
    PEP -->|"Row predicate + field allowlist"| DB[("Database / RLS / Views")]
    PEP -->|"DENY"| ERR["Restricted Response"]
    DB --> SER["Response Projection"]
    SER --> U
    PEP --> AUD[("Audit Metadata")]
    DB --> SEARCH["Search / Cache / Export Controls"]
    SEARCH --> AUD
~~~

The diagram does not require separate microservices. Even inside a monolith, **separating permission decisions, source queries, projection, and auditing** makes testing clearer.

### 7.1. Never miss an enforcement point

If the API is protected while a BI dashboard or export job queries the database directly via an unchecked admin account, authorization has a **bypass gap**.

Inventory all entry points:

- REST/GraphQL/gRPC.
- Admin consoles, support tools.
- Search indexes and autocomplete.
- BI/dashboards, notebooks, and data warehouses.
- Background jobs, event consumers, export workers.
- Caches and materialized views.
- Vendor APIs/consoles, object storage, and pre-signed download links.
- Debug endpoints, logs, and incident tooling.

### 7.2. Verify permissions before retrieving data

A safer sequence is typically:

1. Authenticate caller and verify session.
2. Resolve resource/tenant from trusted sources, not solely client paths.
3. Verify action and relationships.
4. Compute row and field restrictions.
5. Retrieve and project minimal data.
6. Record appropriate audit of decision/outcome.

If relational data must be queried to decide access, scope that lookup tightly and never accidentally leak unapproved data.

## 8. Illustrative PostgreSQL Row-Level Security (RLS) implementation

PostgreSQL supports **Row-Level Security** via `USING` and `WITH CHECK` policies, adding a protective layer at the database.

### 8.1. Sample table

~~~sql
CREATE TABLE learner_progress (
    tenant_id uuid NOT NULL,
    learner_id uuid NOT NULL,
    course_id uuid NOT NULL,
    completion_status text NOT NULL,
    score numeric,
    staff_private_note text,
    updated_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, learner_id, course_id)
);

CREATE INDEX learner_progress_tenant_learner_idx
    ON learner_progress (tenant_id, learner_id);
~~~

### 8.2. Blocking cross-tenant queries

~~~sql
-- Assumes role app_runtime is not owner, superuser,
-- or granted BYPASSRLS.
ALTER TABLE learner_progress ENABLE ROW LEVEL SECURITY;

-- Ensures table owner also follows RLS within this feature;
-- does not remove bypass from superuser/BYPASSRLS.
ALTER TABLE learner_progress FORCE ROW LEVEL SECURITY;

CREATE POLICY tenant_progress_select
ON learner_progress
FOR SELECT
TO app_runtime
USING (
    tenant_id =
    NULLIF(current_setting('app.tenant_id', true), '')::uuid
);

-- Example column read grants only for this use case.
GRANT SELECT (
    tenant_id, learner_id, course_id,
    completion_status, updated_at
) ON learner_progress TO app_runtime;
~~~

**Operational assumption:** `app_runtime` is provisioned with appropriate connection/schema rights and must not bypass RLS. Column `GRANT SELECT` here *does not grant* access to `score` or `staff_private_note`. This illustrates the **tenant boundary**, not yet the full restriction that **learners see only their own records**.

### 8.3. Passing tenant context from a trusted server

~~~sql
BEGIN;

-- verified_tenant_id must be determined and checked on the server.
SELECT set_config(
    'app.tenant_id',
    :verified_tenant_id,
    true
);

SELECT learner_id, course_id, completion_status, updated_at
FROM learner_progress;

COMMIT;
~~~

`set_config(..., true)` scopes the setting **locally to the transaction**; helpful with connection pooling when used properly. If unset, `NULLIF(...)` never evaluates to allow. However, this example **cannot stop a caller running arbitrary SQL in the same session**, because custom settings can be altered if SQL execution privileges allow it.

> **Warning:** Never treat client-provided `app.tenant_id` as a trusted source. If SQL injection, arbitrary query execution, or unchecked shared connections exist, a mechanism relying solely on custom session variables can be bypassed. Use parameterized queries, application-layer tenant/relationship checks, least-privilege roles, connection pool safety, and stronger isolation/role mechanisms where risk demands.

### 8.4. PostgreSQL RLS limitations you must know

- **RLS filters rows**, not columns: separate column grants, views, or API projections are needed.
- Table owners normally bypass unless `FORCE ROW LEVEL SECURITY` is set; superusers and `BYPASSRLS` roles bypass by special privilege.
- Roles running migrations/admin must not double as runtime user-data roles.
- `SELECT` policies do not replace `INSERT/UPDATE/DELETE` policies; evaluate `USING` and `WITH CHECK` separately.
- Elevated views or functions must be inspected because **execution privilege context can alter RLS effects**.
- Database RLS does not protect data **already exported, cached, or copied** outside the database.
- Tenant RLS does not replace learner/class/case authorization.

### 8.5. Never trust a single policy alone

Combine layers:

**Tenant RLS** → protects customer organization boundaries.  
**Object/relationship policy** → restricts to records tied to learner/instructor/case.  
**Column/field rules** → returns only fields needed for the action.  
**API authorization** → validates inputs and context.  
**Output review** → confirms payloads, caches, and exports do not leak data.

## 9. RLS for SELECT, INSERT, UPDATE, and DELETE

A common mistake is restricting **reads** while letting clients create or edit records out of scope.

### 9.1. Difference between `USING` and `WITH CHECK`

In PostgreSQL RLS policies:

- `USING` determines which existing rows are visible/targetable for applicable operations.
- `WITH CHECK` validates whether new rows created/updated via INSERT/UPDATE are allowed to enter that state.

Conceptual example:

~~~sql
CREATE POLICY tenant_progress_write
ON learner_progress
FOR UPDATE
TO app_runtime
USING (
    tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid
)
WITH CHECK (
    tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid
);
~~~

**This illustrates row policy only.** You still need column-specific `UPDATE` grants, business rules verifying who may edit scores/statuses, learner relationships, and task conditions. Never use this policy alone to grant broad UPDATE privileges.

### 9.2. Preventing ownership key tampering

A request like:

~~~json
{
  "completion_status": "COMPLETED",
  "tenant_id": "different-tenant",
  "learner_id": "different-learner",
  "score": 100
}
~~~

must never update `tenant_id`, `learner_id`, or `score` just because the client included them. Enforce **write allowlists** and source-of-truth constraints, even when response projections already restrict reads.

### 9.3. Technical DELETE differs from personal data erasure

Technical `DELETE` permission on a row does not establish statutory erasure rights, retention/exceptions, or copies across warehouses, search indexes, and vendors. Data rights workflows often require **approved decisions + per-destination tasks + reconciliation**, not a single SQL statement.

## 10. Column grants, views, and API projections

Row-level and field-level controls must coordinate across layers:

| Mechanism | Scope supported | Limitations |
| --- | --- | --- |
| **Database column grants** | Allow/deny role reading/writing SQL columns | Hard to express case-/caller-varying rights with shared roles |
| **Database views** | Expose only defined fields/records | Must check owner/invoker rights and RLS interaction; views alone don't capture all context |
| **API projections / DTOs** | Select fields by use case and policy | Must protect every endpoint/serializer and bypass path |
| **GraphQL field resolvers** | Enforce per field/nested object | Checking only root resolver leaks via nested fields |
| **BI semantic layer** | Expose appropriate datasets/columns/aggregates | Exports, custom SQL, and raw tables can bypass |
| **Encryption/masking** | Reduce visibility in some scenarios | Does not replace authorization, purpose control, or minimization in derived outputs |

### 10.1. Prefer purpose-specific DTOs

Instead of returning a `LearnerProfile` entity with every property to all roles, define explicit outputs:

~~~text
LearnerSelfProgressView:
  course_id
  completion_status
  last_activity_at
  released_score_if_eligible

InstructorCourseProgressView:
  learner_display_ref
  course_id
  completion_status
  released_score_if_role_allows

SupportSyncDiagnosticsView:
  learner_reference
  relevant_course_id
  sync_status
  error_code
  last_sync_at

FinanceTransactionView:
  invoice_reference
  payment_status
  amount
~~~

Each view carries **its own row scope and field policy**. `released_score_if_eligible` requires defined academic rules; not every instructor at every time sees everything by default.

### 10.2. Avoid `SELECT *` on sensitive payloads

If a new column `health_disclosure` or `private_note` is added to an entity, serializers using `SELECT *` / automatic JSON mapping can inadvertently expose unreviewed data. **Explicit allowlists** plus schema regression tests reduce this risk.

## 11. Designing API object-level and field-level authorization

### 11.1. Endpoint for learners

~~~http
GET /v1/me/courses/course-101/progress
Authorization: Bearer <access-token>
~~~

The server uses identity **from the verified token** to look up learner progress, never accepting arbitrary `learner_id` from the client. Still check course/tenant access and return only permitted fields.

### 11.2. Endpoint for instructors

~~~http
GET /v1/instructor/classes/class-7/learners/learner-24/progress
Authorization: Bearer <access-token>
~~~

The server checks:

1. Instructor belongs to valid tenant.
2. Instructor is currently assigned to `class-7`.
3. `learner-24` is actively enrolled in that class.
4. Viewing progress is allowed for the role.
5. Grades/feedback display only per approved conditions.
6. No other account/tenant info is attached.

### 11.3. Endpoint for Support

~~~http
GET /v1/support/cases/case-241/sync-diagnostics
Authorization: Bearer <workforce-token>
~~~

Instead of accepting free-form `learnerId`, the case holds the verified account; the server checks assignment and status. Output contains only fields needed for debugging.

### 11.4. Protect IDs inside bodies and queries too

IDOR/BOLA is not limited to URL paths. Object-level checks apply equally to:

- `?learner_id=...` and `?tenant_id=...`.
- Request bodies containing ID arrays.
- Nested GraphQL queries.
- Filtered batch exports.
- WebSocket subscriptions.
- Resource-linked uploads/attachments.
- File/object storage keys or signed download URLs.
- Event consumers or scheduled jobs.

## 12. Pseudocode: authorize first, then fetch only needed fields

~~~text
function getSupportDiagnostics(auth, caseId):
    actor = requireActiveWorkforceIdentity(auth)
    case = loadCaseMetadata(caseId)

    decision = authorize(
        subject = actor,
        action = VIEW_SYNC_DIAGNOSTICS,
        resource = case.targetLearner,
        context = {
            tenantId: case.tenantId,
            caseId: case.id,
            caseStatus: case.status,
            assignedStaff: case.assignedStaff,
            purposeId: "learner_support"
        }
    )

    recordMinimalAuthorizationAudit(
        actorReference = actor.auditRef,
        action = VIEW_SYNC_DIAGNOSTICS,
        caseReference = case.id,
        decision = decision.code,
        policyVersion = decision.policyVersion
    )

    if decision is not ALLOW:
        return FORBIDDEN

    data = queryDiagnosticsWithRowScope(
        tenantId = decision.tenantId,
        learnerId = decision.learnerId,
        courseScope = decision.courses
    )

    return projectFields(data, decision.readFieldAllowlist)
~~~

**Important point:** `loadCaseMetadata` itself must be protected so callers cannot probe others' case IDs to extract emails, support status, or learner names. When unauthorized to read the case, return an honest error avoiding out-of-scope disclosure.

### 12.1. Never trust client-sent `isOwner` flags

Clients can send `"isOwner": true` or `"purpose": "support"`; the server must verify relationships, permission sources, and policies itself. Free-form client fields are **claims to verify**, never authoritative proof.

### 12.2. Never return full data and hide in the frontend

If the API returns `private_note` and JavaScript merely skips rendering it, the data remains visible in network traffic, browser state, extensions, or caches. Constrain **before serialization** and ideally right in the query.

## 13. Field-level **write**: blocking overposting and mass assignment

A severe bug occurs when directly binding client JSON onto entities:

~~~text
learner = database.load(auth.userId)
mergeAllFields(learner, request.body)
database.save(learner)
~~~

Clients can inject fields absent from the UI such as `is_admin`, `tenant_id`, `score`, `internal_note`, or `email_verified`.

### 13.1. Allowlist example

~~~text
function patchMyPreferences(auth, body):
    actor = requireAccountOwner(auth)

    allowed = {
        "display_name",
        "timezone",
        "interface_language"
    }

    rejectIfContainsFieldsOutside(body, allowed)

    sanitized = validateAndNormalize(body, allowed)
    updatePreferencesForAuthenticatedActor(actor.id, sanitized)
    return loadApprovedPreferenceView(actor.id)
~~~

Use **dedicated write schemas/DTOs** enforced on the server. Silently dropping unauthorized fields can obscure tampering attempts; depending on the API, explicit rejection may be preferable.

### 13.2. Validate values and relationships

Even for allowed fields, validate values:

- `timezone` belongs to valid values.
- `teacher_id`, `course_id` cannot point outside tenant/permissions.
- `certificate_published` status may require an approval workflow.
- Scores and academic records follow dedicated processes.
- Sensitive data must not be injected into public description fields.

### 13.3. PATCH differs from PUT

A `PUT` API can replace an entire resource; if the caller cannot view/edit every field, there is high risk of **wiping or overwriting hidden fields**. Separate use cases and update semantics; never force clients to echo back fields they cannot view.

## 14. Field-level authorization in GraphQL and nested data

GraphQL lets clients select fields, so you cannot rely on the frontend "not asking for sensitive fields".

### 14.1. Illustrative query

~~~graphql
query {
  learner(id: "learner-24") {
    displayName
    progress {
      courseId
      completionStatus
      staffPrivateNote
    }
    invoices {
      amount
      billingAddress
    }
  }
}
~~~

Must verify:

- Is root `learner(id)` readable?
- Does nested `progress` enforce row-level checks per course/class?
- Is `staffPrivateNote` blocked even when parent `progress` is allowed?
- Are `invoices` within separate scope and permissions?
- Do DataLoaders/batch resolvers isolate caches across different callers?

### 14.2. Introspection does not replace field checks

Disabling GraphQL introspection reduces schema discovery in some settings, **not acting as an authorization control**. Callers can still learn field names from client bundles or docs and send direct queries.

### 14.3. Field errors can leak data

Returning `null` with an error `"Invoice exists but access denied"` discloses that an invoice exists. Error design must balance **API semantics, supportability, and minimizing inference** per risk.

## 15. Search, counts, aggregates, and indirect leaks

Even when records and fields are blocked, users can infer information from **counts, filters, sorting, search suggestions, or differential responses**.

### 15.1. Common leak channels

| Channel | Risk example | Control direction |
| --- | --- | --- |
| **COUNT** | API returns "1 person scored high" in a one-learner group | Apply row scope before aggregating; suppress small groups |
| **Search autocomplete** | Suggests learner names/emails outside scope | Authorize search indexes, not just detail views |
| **Sort/filter** | Sorting by secret scores even if score field is hidden | Authorize filter/sort fields |
| **Existence response** | 403 vs 404 on others' IDs reveals existence | Consistent appropriate error semantics |
| **Pagination total** | Total count across entire tenant when only a few rows allowed | Compute totals after row filters; avoid out-of-scope counts |
| **Aggregates** | Reports of 1–2 person groups reveal individuals | Group thresholds, differencing limits, export permissions |
| **Cross-dataset joins** | Joining two individually valid tables reveals sensitive attributes | Purpose and permission checks on derived outputs |
| **Timing/errors** | Latency/error differences depend on resource existence | Assess side-channel risks and test |
| **File metadata** | Filenames, paths, sizes disclose accounts | Hide out-of-scope object keys/metadata |

### 15.2. RLS must run before aggregation

`COUNT(*)` over an appropriately scoped subset can be safe. However, if an endpoint uses a bypass-RLS role to compute full-dataset totals and merely hides details, **it still leaks out-of-scope statistics**.

### 15.3. Aggregation is not automatically anonymous

A dashboard showing how many learners study a sensitive topic in a one-person class can re-identify that individual. Authorization must pair with **data minimization, suppression, differencing controls, and purpose-bound export limits**.

## 16. Multi-tenant: isolating organizations and users within them

SaaS apps often serve many schools/enterprises. A fundamental rule is **never letting Tenant A's data appear to Tenant B**.

### 16.1. Typical bugs

- Query filters by `learner_id` without `tenant_id`.
- Backend trusts `tenant_id` from paths/headers without verifying membership.
- An account belongs to two tenants and the app reuses the previously selected tenant.
- Shared search index with buggy or missing autocomplete filters.
- Cache keys use only `learner_id` or `course_id`, omitting tenant and permissions.
- Scheduled exports use a global service account without binding job tenant.
- GraphQL DataLoader shares cached results across requests.
- BI vendor ingests raw data for all tenants and filters only on dashboards.
- RLS applied on primary DB yet omitted on warehouse replicas.

### 16.2. Must check both `tenant_id` and relationships

An instructor in School-A is not necessarily permitted to view all learners in School-A. Tenant boundaries **isolate organizations**, while enrollment/assignment policies **isolate data within an organization**.

### 16.3. Switching tenants within one session

If a user holds multiple roles/tenants, switching tenants requires:

- Verifying active membership.
- Binding exact context per request.
- Updating or invalidating caches and tokens/claims where needed.
- Preventing old-tenant background jobs from running in the new context.
- Clearing residual session storage and UI data.
- Auditing scope changes where needed.

## 17. Caches and materialized views: where stale permissions linger

An API may query the DB accurately yet serve wrong data from cache:

~~~text
cache_key = "learner-progress:" + learnerId
~~~

If learner ID fails to distinguish tenant, caller, and permissions, multiple users can receive the same serialized response containing sensitive fields.

### 17.1. Design direction

- Prefer caching **classified raw data** inside controlled boundaries and **re-authorizing/projecting** before returning.
- If caching projected responses, cache keys must reflect **permission scope** plus proper invalidation.
- When roles, memberships, case assignments, or visibility states change, purge/refresh previously viewable data.
- Never share one global cache across roles with differing field allowlists.
- Object storage and pre-signed URLs need appropriate TTLs, scopes, and access conditions; an issued URL may remain active until expiry or system-supported revocation.

### 17.2. Avoid caching `policy_version` while forgetting live state

Tagging caches with versions helps invalidation, yet is insufficient for **instant relationship changes** or closed tickets. Identify which changes require **read-time** checks.

### 17.3. Materialized views / denormalized stores

Reporting views or search indexes are often **copies** of the database. If row/field permissions change after sync, stale data can persist. Update indexes, apply scoped filters, or re-check permissions at response time.

## 18. Background jobs, event consumers, and service accounts

Background jobs often run under broad service accounts because they process many users. Without clear **job scope**, misuse or large-scale leaks can occur.

### 18.1. Job payloads should declare scope

~~~json
{
  "job_id": "job-example-081",
  "job_type": "GENERATE_CLASS_PROGRESS_SUMMARY",
  "tenant_ref": "school-a",
  "class_ref": "class-7",
  "requested_by_role_ref": "instructor-role-2",
  "authorized_purpose": "course_management",
  "approved_field_set": [
    "course_id",
    "completion_status"
  ],
  "authorization_context_ref": "restricted-decision-081"
}
~~~

This JSON is illustrative. `authorized_purpose` and `authorization_context_ref` **must not be treated as trusted merely because they appear in a message**; consumers must verify signatures/sources, policies, tasks, and expirations, or re-query trusted context per design.

### 18.2. Checking permissions at job execution time

Between export request and worker execution, an instructor may lose class access, a Support ticket may close, or JIT access may expire. Define clear policies on **when decisions take effect** and perform appropriate revalidation.

### 18.3. Queues, DLQs, and replay

Messages can linger, retry, or reprocess. Avoid embedding **full sensitive profiles** in payloads; pass references and retrieve through policy checks. On replay, re-check current permissions/purposes rather than reusing old authorization snapshots.

### 18.4. Service-to-service is not unlimited permission

A consumer permitted to read tables for recommendations cannot expose all data via a new endpoint by default. Service identities, action scopes, data contracts, recipient allowlists, and audits must be governed separately.

## 19. Export, download, and sharing are independent actions

**Viewing one page** differs from **downloading thousands of records**. Same table, vastly different scale and propagation risk.

### 19.1. Action matrix

| Action | Sample conditions | Primary risk |
| --- | --- | --- |
| `VIEW_SUMMARY` | Role + row scope + field projection | Viewing out of task |
| `VIEW_DETAIL` | Specific relationship, need-to-know data | Disclosing sensitive fields |
| `EDIT_PROGRESS` | Assigned instructor, writable fields | Corrupting grades/statuses |
| `EXPORT_COURSE_SUMMARY` | Reporting purpose, class scope, field allowlist | Creating copies or personal inference |
| `EXPORT_PERSONAL_RECORDS` | Higher approval, clear scope and justification | Large datasets leaving system |
| `SHARE_CERTIFICATE` | Authorized user/subject, recipient scope | Unintended public disclosure |
| `DELETE_PERSONAL_DATA` | Approved rights/retention workflow | Wrongful deletion or missed copies |

### 19.2. Export grants need extra controls

Exports may require **just-in-time approval**, row/field limits, file TTLs, recipient checks, appropriate watermarks/traceability, approved storage, and download evidence. Never treat a UI export button as the sole barrier.

### 19.3. Files can be copied externally

Once an authorized recipient downloads a file, revoking a link does not guarantee deletion of local copies. Inform users and admins of the **practical limits** of sharing/revocation features.

## 20. Business purpose and row-/field-level authorization

From a privacy standpoint, the question is not just "Does this person hold the Support role?" but also **"For what task are they accessing the data?"**

### 20.1. Binding data to cases

Support may be permitted to:

- View sync error details for the learner who submitted the case.
- View the exact course/lesson cited in the case.
- View minimal technical logs needed for troubleshooting.
- Not view course histories outside the case or unneeded billing data.
- Not export learner rosters for separate commercial purposes.

### 20.2. Purpose must be verified, not merely declared

A self-entered `reason="support"` string is insufficient. Verify assignment, case status, case–learner binding, policies, and access patterns. Emergencies require dedicated fallback workflows.

### 20.3. Do not replace subject rights workflows with standard authorization

Learners may request access to their data under statutory rights. If `self-service GET` omits certain internal fields, that **does not automatically determine** whether those fields fall inside or outside a rights request. Rights workflows must evaluate conditions, exceptions, and delivery separately.

## 21. JIT access, break-glass, and privileged admin roles

Some tasks require broader permissions than usual, yet do not need those permissions **at all times**.

### 21.1. Just-in-time access

When debugging an issue:

1. Create an access request bound to a case/incident.
2. Specify exact dataset and action.
3. Obtain authorized person/mechanism approval.
4. Grant short-lived, auto-expiring access.
5. Record audit metadata of actions during the window.
6. Review outcomes and revoke post-task.

### 21.2. Break-glass

In emergencies, special roles may bypass routine steps to protect systems or individuals. This requires:

- Defining eligible emergency situations.
- Limiting actions/scope to the minimum possible.
- Requiring justification and activation timestamps.
- Integrity-protected auditing.
- Independent post-event review.
- Automatic permission revocation.
- Reporting misuse if emergency mode is used for curiosity lookups.

### 21.3. Admins and superusers

Database superusers or break-glass accounts can bypass RLS. Keep them **separate from normal runtime paths**, govern credentials, monitor, and use only within controlled scopes. Never run entire applications as database owner/superuser.

## 22. Audits and verification evidence for access permissions

An authorization system must be able to explain **why access was allowed or denied** without copying full personal data into logs.

### 22.1. Illustrative audit event

~~~json
{
  "audit_event_id": "authz-example-391",
  "actor_role_ref": "instructor-role-3",
  "actor_identity_ref": "restricted-workforce-identity",
  "action": "VIEW_CLASS_PROGRESS",
  "resource_type": "learner_progress",
  "resource_scope_ref": "class-7",
  "tenant_ref": "school-a",
  "purpose_id": "course_management",
  "decision": "ALLOW",
  "row_scope_policy": "assigned_class_only",
  "field_set_id": "instructor_progress_v2",
  "policy_version": "2026.11",
  "decision_at": "2026-11-30T03:00:00Z",
  "case_or_task_ref": "teaching-assignment-7"
}
~~~

This is synthetic data. `actor_identity_ref` and `resource_scope_ref` may link to individuals; they still require access control and retention.

### 22.2. Log at the right level, never full rows

An audit can record:

- Protected caller/role reference;
- Action, purpose, dataset/row scope;
- Returned field set or data category;
- Policy version, decision, coded reason;
- Server timestamp, request source, outcome;
- Exception/JIT details.

Never log raw scores, personal documents, tokens, passwords, or full responses just to prove policies ran.

### 22.3. An ALLOW audit does not prove staff intent was valid

An employee may hold the right role yet look up an acquaintance without a task. Bind cases/tasks and review abnormal access per appropriate procedures. Avoid unlimited surveillance or jumping to misconduct conclusions from a single query.

### 22.4. Evidence levels to distinguish

- **Policy exists:** rules are documented.
- **Policy deployed:** rules run in APIs/DB.
- **Policy evaluated:** requests passed through checks.
- **Data actually exposed:** which fields/records were returned.
- **Access reviewed:** actions reconciled against tasks when needed.
- **Issue remediated:** bugs fixed and retested.

A screenshot of a permissions page does not prove all layers enforce controls.

## 23. Performance and operations: never trade isolation for speed

RLS policies and relationship checks can add query overhead; however, **disabling authorization checks to optimize latency is the wrong direction**.

### 23.1. Optimizing safely

- Index frequently filtered keys like `tenant_id`, `learner_id`, `class_id` where beneficial.
- Push row scope early into queries to shrink scanned record sets.
- Precompute relationships or maintain governed views where appropriate.
- Use permission-aware caching with invalidation.
- Benchmark query plans on sufficiently large datasets using synthetic equivalent data instead of real personal data.
- Monitor latency and denial counts using minimal metadata.
- Verify behavior when recovering from IAM/authorization service outages.

### 23.2. Avoid failing open when PDP errors

If the authorization service goes down, never default to permitting sensitive queries "to keep dashboards up". Return temporary errors, fall back to less sensitive data, or apply pre-approved safe policies. Fallback behavior must be tested and documented.

### 23.3. Consistency and permission changes

An instructor removed from a class may keep seeing data if caches/memberships lag. Define propagation SLAs, invalidation triggers, tolerance bounds, and handling for sensitive data. When immediate revocation is needed, never rely solely on long TTLs.

## 24. Multi-service, data warehouse, and vendors

A production API may enforce row/field rules properly while data gets replicated via events, analytics, and vendors.

### 24.1. Processing-path data map

~~~mermaid
flowchart LR
    APP["Web / Mobile / Admin"] --> API["API Authorization"]
    API --> RLS[("Relational DB + RLS")]
    API --> SER["Field Projection"]
    SER --> CACHE[("Response Cache")]
    API --> EVT["Approved Event Contract"]
    EVT --> BUS["Broker / DLQ"]
    BUS --> WH[("Warehouse / BI")]
    BUS --> REC["Recommendation Consumer"]
    WH --> EXP["Exports / Vendor"]
    REC --> FEAT[("Derived Features")]
    RLS --> SEARCH[("Search Index")]
    CACHE --> USER["Caller"]
    SEARCH --> USER
    EXP --> AUD["Rights / Retention / Audit"]
    FEAT --> AUD
~~~

Protecting access at one source **does not automatically propagate** to copies. Every downstream dataset and API needs matching policies, row/field scopes, or purpose limits.

### 24.2. Data warehouse

A Data Analyst may view group course completion reports without querying all `learner_id` or `staff_private_note` columns.

Govern:

- Raw tables vs authorized views.
- BI row/column policies.
- Query histories, notebooks, and API tokens.
- Exports and dashboard sharing.
- Small statistical groups and cross-dataset joins.
- Re-identifiable derived data.
- Access reviews when users switch roles.

### 24.3. Vendors

A vendor may receive data from an approved flow, yet vendor users/support do not gain access to all records. Require appropriate contracts, limited roles and service accounts, access controls, retention, rights support, and reconciliation.

**Data processing agreements do not replace permission tests on vendor APIs and consoles.**

## 25. Authorization and privacy of children, staff, and vulnerable groups

A single row of children's data or a sensitive inferred field can cause severe harm if exposed. Evaluate:

- Granularity and data genuinely needed per role.
- Whether representatives or special statutory rights apply.
- Which rights belong to instructors/schools vs learners/representatives.
- Under which circumstances support staff may view sensitive info.
- Whether logging/tracing over-collects employee data.
- Whether independent access reviews or sensitive-access monitoring are needed.
- Where sensitive data might surface in search, exports, BI, or vendors.

Never assume children's data must be visible to every `INSTRUCTOR`; class relationships, functions, and applicable law matter deeply.

### 25.1. Never use field-level authorization to hide lack of transparency

A system may hide `internal_risk_label` from learners, yet if the organization uses that label for consequential decisions, evaluate **purpose, transparency obligations, accuracy, rights, and safeguards**. Omitting a field from a self-service API does not resolve data subject rights or other obligations.

## 26. Test matrix for row-/field-level authorization

### 26.1. Minimum scenarios

| Scenario | Expected outcome |
| --- | --- |
| Learner A views A's progress | Only permitted self-service rows and fields |
| A changes path to learner B | DENY or response revealing nothing out of scope |
| A sends another `tenant_id` in query/body | Server ignores client-selected scope |
| Instructor views learners in assigned class | Only rows for matching class/tenant |
| Instructor queries unassigned class | Sees no out-of-scope records or counts |
| Instructor filters/sorts by forbidden field | Rejected/restricted per field policy, no sort leak |
| Case-assigned Support views diagnostics | Exact learner, course, and minimal fields |
| Support uses another case to look up learner B | Case–resource binding check denies |
| Support closes case and re-queries | Case access revoked/re-evaluated |
| Finance views invoices for assigned transactions | Only permitted business rows/fields |
| Read-only role sends PATCH on `score` | Rejected by write allowlist |
| PATCH contains `is_admin` or `tenant_id` | Rejected/mass-assignment blocked |
| GraphQL queries nested `staffPrivateNote` | Field resolver blocks despite valid root |
| Search/autocomplete queries another tenant's learner name | No leaked suggestions/counts/previews |
| Pagination returns `total_count` | Counts only authorized rows |
| Aggregate dashboard covers group of one | Permissions and inference guards enforced |
| Cache key omits tenant/role | Test catches leak; fix scope/invalidation |
| Instructor loses access between requests | Next request enforces current permissions |
| JIT expires or break-glass closes | Elevated access stops with proper audit |
| Background export runs after revocation | Revalidation per policy and effective timestamps |
| Batch service account lacks context | Cannot expand permissions beyond job scope |
| RLS runs under owner/`BYPASSRLS` role | Test catches runtime bypass; reconfigure |
| Client alters SQL context | Test blocks arbitrary SQL or spoofed tenant context |
| Role barred from `private_note` column | DB/API returns no data despite client request |
| Vendor/BI holds data copy | Verify permissions and data contracts at destination |
| Error log for API DENY | Never records full row/token or others' info |
| Backup/cached view restored | Does not resurrect stale permissions/scopes |
| Learner roster export | Scope, fields, recipient, TTL, owner, and audit checked |
| Individual rights request | Dedicated data-rights workflow, never conflated with self-service API |

### 26.2. Key invariants

~~~text
INVARIANT 1:
  Authentication success does not imply authorization to
  any arbitrary learner, tenant, class, case or dataset.

INVARIANT 2:
  The set of returned rows is a subset of rows allowed
  for the verified subject, action and context.

INVARIANT 3:
  The set of returned fields is a subset of fields allowed
  for that action and the applicable row scope.

INVARIANT 4:
  Write permissions are checked independently of read permissions,
  including new values and ownership/tenant changes.

INVARIANT 5:
  Search, aggregation, count, pagination, cache and export
  must not bypass the same applicable authorization boundaries.

INVARIANT 6:
  No client-controlled tenant, role, purpose or case value
  is trusted without authoritative server-side verification.

INVARIANT 7:
  Privileged service accounts, migration roles and emergency
  access are explicitly scoped, audited and reviewed.

INVARIANT 8:
  Authorized technical access alone does not authorize
  processing for an unrelated personal or business purpose.
~~~

These are **testing-oriented propositions**, not complete formal proofs. Test secondary paths and real environments as well.

## 27. End-to-end scenario: designing authorization for multi-tenant LearningHub

### 27.1. Hypothetical context

`LearningHub` serves two enterprise clients `School-A` and `School-B`. Groups:

- **Learner:** views own progress.
- **Instructor:** views learner progress in assigned classes.
- **Support:** looks up sync diagnostics on accounts tied to active cases.
- **Finance:** views transaction data within assigned tasks.
- **Data Analyst:** views approved aggregate statistics.
- **Security Incident Responder:** can request temporary investigation access.
- **Tenant Admin:** manages tenant members/roles, without viewing all sensitive data by default.
- **Platform Operator:** operates infrastructure, without inherent purpose to view learning content.

Data spans `learner_progress`, `learner_profile`, `invoices`, `support_cases`, `enrollments`, warehouse, and search index.

### 27.2. Flaws in initial design

The app checked roles at the gateway then used one DB credential with `SELECT` on every table. APIs returned full entities while the frontend hid fields by role. The search index autocompleted across all learners. Dashboards computed tenant-wide totals. Caches keyed solely on `learner_id`. An exporter ran as superuser writing CSVs to a bucket with long-lived links.

### 27.3. Risk analysis

| Flaw | Privacy risk | Required control |
| --- | --- | --- |
| Query lacks tenant check | Cross-customer data exposure | API/DB tenant isolation and cross-tenant tests |
| Instructor reads all rows in tenant | Exposes learners in unassigned classes | Time-bound class–instructor relationships |
| Full entity in response | Leaks email, billing, internal notes | Field-level projections/column permissions |
| Global search index | Exposes names, emails, and existence | Search and autocomplete authorization |
| Total count before row filter | Out-of-scope data inference | Scoped aggregation |
| Cache keyed by learner ID | Cross-role/tenant response bleed | Scope-keyed caching or read-time re-auth |
| Exporter uses superuser | Bypasses RLS policies | Least-privilege service role, job policies, approvals |
| Long-lived download links | Data spreads after permission changes | TTL, access limits, copy and retention controls |
| No task audit | Staff can browse out of task | Case binding and proportionate reviews |

### 27.4. Redesigned architecture

**Step 1 — Data inventory:** document data, tenants, owners, sensitive field groups, purposes, recipients, and stores.

**Step 2 — Role/action matrix:** explicitly separate actions like `VIEW_SELF_PROGRESS`, `VIEW_ASSIGNED_CLASS`, `VIEW_SUPPORT_DIAGNOSTICS`, `EXPORT_SUMMARY`, and `EDIT_SCORE`.

**Step 3 — Row policies:** isolate tenant boundaries, learner ownership, instructor assignments, and case bindings. Never let tenant admins view all rows.

**Step 4 — Field policies:** build field sets for learners, instructors, support, and finance; eliminate full-entity serializers.

**Step 5 — Database defense-in-depth:** apply RLS to appropriate tables with least-privilege runtime roles and column grants; verify connection context, bypass roles, and write policies.

**Step 6 — API enforcement:** server-side PDP/PEP verifying relationships, actions, scopes, contexts, and approved purpose references.

**Step 7 — Secondary data paths:** search indexes, GraphQL, caches, warehouses, jobs, exports, and vendors enforce matching permissions.

**Step 8 — JIT and break-glass:** short-lived sensitive permissions, independent reviews, payload-free audits.

**Step 9 — Testing:** negative tests for IDOR, cross-tenant, overposting, nested fields, search/count, caches, stale membership, and exports.

**Step 10 — Operational governance:** review on new classes/roles, schema changes, new vendors, retention increases, or incidents.

### 27.5. Before and after table

| Aspect | Before | After |
| --- | --- | --- |
| Login | Valid token grants almost anything | Authentication separated from authorization |
| Row access | Generic role check | Tenant + owner/assignment/case/context |
| Field access | Hidden via CSS/JS | DB/API field allowlists and DTOs |
| Writes | Maps all body fields | Write schema + business policy |
| Search | System-wide index | Scoped and safe metadata |
| Cache | Keyed by resource ID | Re-authorize/scope/invalidation |
| Export | Read implies CSV download | Separate action, limits, and approval |
| Service role | Runtime uses over-privileged account | Minimal role, bypass protection |
| Audit | Logs logins only | Logs scoped decisions/actions/policies minimally |
| Testing | Happy-path tests | Cross-tenant, fields, async, secondary paths |

### 27.6. What must not be assumed?

Even with rows and fields protected, the organization must still assess:

- **Lawful basis/processing conditions** per activity.
- Whether data is **minimally collected** and used for the right purpose.
- Whether learners receive transparent notice and can exercise rights.
- Whether retention/deletion, copies, vendors, and backups are governed.
- Whether sensitive data or profiling triggers specialized impact assessments.

**Authorization is an essential safeguard, yet never replaces complete privacy governance.**

## 28. Exercises and self-check questions

### Problem A — Access design

A school app has three classes `CLASS-1`, `CLASS-2`, and `CLASS-3`. Instructor T teaches `CLASS-1`; learner L is in `CLASS-1`, yet T must not view L's billing info.

Identify:

1. Which relationships must form T's minimal row predicate?
2. Which tenant check must be added?
3. Which fields are needed for the teaching dashboard?
4. Which fields must be prohibited for T?
5. If T sends an API request to `CLASS-2`, how should the server respond?
6. If T is reassigned to teach `CLASS-2`, how must permission changes affect caches?
7. If grades are unreleased, does field-level authorization need time/status conditions?
8. Should `COUNT(*)` of another class be returned to T?
9. Which scopes must a service-account exporter carry and check?
10. What are the pros/cons of combining RLS and API permission checks?

### Problem B — Finding vulnerabilities

Code snippet:

~~~text
function getLearner(id, auth):
    requireRole(auth, "INSTRUCTOR")
    row = database.learner.findById(id)
    return JSON.serialize(row)
~~~

Point out:

- Why is the `INSTRUCTOR` role insufficient?
- Where must tenant, class relationship, and learner checks sit?
- Which fields risk leaking when serializing the entire entity?
- When adding a new sensitive column, what risk does the API face?
- If the class has search/autocomplete, which tests must be added?
- If the database has tenant RLS, what is still missing?
- If `PATCH` allows editing `score`, what extra checks are needed?
- What should be audited without duplicating full learner data?

### Problem C — PostgreSQL RLS and trust boundaries

An app sets `app.tenant_id` from header `X-Tenant-ID` and executes queries under a database role granted `BYPASSRLS`.

Analyze:

1. Which RLS assumptions were violated?
2. Why is client-provided tenant context untrustworthy?
3. Why does a `BYPASSRLS` role render the policy ineffective?
4. How do you separate the DB runtime role from owner/admin roles?
5. If SQL injection allows calling `set_config`, what safeguards are needed?
6. Why check connection pooling and transaction-local context?
7. How must read access to `staff_private_note` be controlled?
8. Which negative tests suffice for a specific release?

### Answer hints

- **Row-level:** check tenant, learner ownership, class/enrollment, case, or assigned resource; evaluate permissions on the server.
- **Field-level:** matching projections/DTOs and column grants; separate write allowlists, never UI-only hiding.
- **Database RLS:** adds defense-in-depth yet never replaces API/relational authorization; never run runtime with bypass roles or trust client-set session contexts.
- **Secondary paths:** search, counts, GraphQL, BI, exports, background jobs, and caches must all be covered.
- **Governance:** grant permissions only by purpose/task; JIT, minimal audits, and re-evaluation when permissions/data change.

## 29. Design and review checklist for row-/field-level authorization

### Purpose and data

- [ ] Maintain a data inventory by tenant, owner, data category, and sensitivity.
- [ ] Processing activities have defined purposes, bases/conditions, and accountabilities.
- [ ] Roles/actions and owner/class/case relationships are clearly documented.
- [ ] Defined required fields per use case; never return full entities by default.
- [ ] Statutory data processing rights distinguished from caller technical permissions.

### Row-level and object-level

- [ ] Verify tenant and per-resource relationships on the server.
- [ ] Never trust unverified client-supplied `tenant_id`, `learner_id`, `role`, `purpose`, or `case_id`.
- [ ] SELECT/INSERT/UPDATE/DELETE operations validate appropriately, including new values.
- [ ] API, database, search, cache, and job paths do not bypass row scopes.
- [ ] Runtime roles lack unnecessary superuser/`BYPASSRLS` privileges.
- [ ] Where RLS is used, tested owners, view/function privileges, connection pooling, and transaction context.

### Field-level

- [ ] Field read and write permissions are separated.
- [ ] APIs use DTO/schema allowlists rather than serializing full database entities.
- [ ] GraphQL nested fields, DataLoaders, and filters/sorts enforce permissions.
- [ ] Sensitive fields never leak via search, previews, counts, aggregates, or errors.
- [ ] Never directly bind entire request bodies onto entities (mass assignment).
- [ ] Each field respects release context, sensitivity, and applicable rights.

### Operations and secondary paths

- [ ] Export, share, edit, and delete permissions separated from view permissions.
- [ ] Cache keys/invalidation and materialized views honor permission scopes.
- [ ] Service accounts, event consumers, and jobs verify permissions/purposes at appropriate times.
- [ ] JIT/break-glass follow scope, expiry, reviews, and audits.
- [ ] Vendors/BI/warehouses/data copies have dedicated policies and data contracts.
- [ ] Permissions are revoked on role changes, offboarding, ticket closure, or reassignment.
- [ ] Backup/restore and permission sync include information safeguards.
- [ ] Audit metadata is minimal, avoiding full payloads/secrets or excessive staff surveillance.

### Testing and governance

- [ ] Negative tests cover BOLA/IDOR, cross-tenant, field leaks, overposting, and unauthorized exports.
- [ ] Tests verify authorization by role, tenant, learner, class, case, action, and field.
- [ ] Tested queries/search/counts/aggregates, caches, and async jobs.
- [ ] Results capture build/policy version, environment, scope, outcome, and limitations.
- [ ] Owners exist and reviews trigger on schema, role, vendor, endpoint, dataset, or legal changes.
- [ ] Processes handle findings, incidents, individual rights, and impact assessments when needed.

## Reference guidance

- **OWASP API Security Top 10:** reference **Broken Object Level Authorization (BOLA)** and **Broken Object Property Level Authorization**, especially checking object IDs, returned fields, and mass assignment. See [OWASP API Security](https://owasp.org/API-Security/).
- **OWASP Authorization Cheat Sheet:** deny-by-default practices, least privilege, checking permissions on every request, and testing policies. See [OWASP Cheat Sheet Series](https://cheatsheetseries.owasp.org/).
- **PostgreSQL documentation:** study [Row Security Policies](https://www.postgresql.org/docs/current/ddl-rowsecurity.html) and [GRANT](https://www.postgresql.org/docs/current/sql-grant.html) privileges. Verify database version, roles, views, functions, and pooling before applying sample SQL.
- **NIST Privacy Framework:** reference linking privacy risk governance, technical controls, and data scope at [NIST](https://www.nist.gov/privacy-framework).
- **GDPR — Regulation (EU) 2016/679:** [Official text](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng/), referencing purpose limitation, minimization, and security under Article 5, data protection by design and default under Article 25, security of processing under Article 32, and individual rights where applicable.
- **Vietnam:** Cross-reference Personal Data Protection Law No. **91/2025/QH15**, implementing decrees, and relevant legislation **in force at processing time**. Never treat an RLS configuration or permission alone as proof all legal obligations are met.

These sources are cited for educational purposes; **technical access permissions, data subject rights, and controller/processor roles are distinct layers**. Production deployments require assessment against the actual system, applicable law, data controls, and real audit requirements.

## Takeaways

**Row-level authorization answers "which records may be accessed"; field-level authorization answers "which fields may be read or edited".** Both must combine with **verified identity, task and resource relationships, processing purpose, action, tenant, status, and timing**, enforced at the server/database and across every data access path. Apply **deny-by-default, least privilege, field allowlists, row predicates, INSERT/UPDATE controls, minimal auditing, and negative tests**; never rely on UI hiding or mere token possession. **Database RLS is valuable yet does not replace application controls**, especially with bypass roles, untrusted session contexts, caches, search, aggregates, exports, and service accounts. Finally, **good authorization does not guarantee complete privacy**: data minimization, purpose adherence, transparency, rights fulfillment, retention/sharing governance, and impact assessments remain necessary when warranted.
