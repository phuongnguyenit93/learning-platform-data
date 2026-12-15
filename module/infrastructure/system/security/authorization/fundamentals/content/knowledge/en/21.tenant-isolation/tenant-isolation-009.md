# Tenant boundary test — Testing authorization boundaries between tenants

In the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module, learners practice authorization across **subject, action, resource, and context**, combining RBAC, ABAC, object- and tenant-level permissions, server-side enforcement, auditing, and access vulnerability testing. The **Tenant boundary test** lesson in the **Tenant isolation** chapter teaches how to **prove through testing** that a principal cannot read, modify, delete, or infer another tenant's data simply by altering IDs, headers, URLs, filters, cache keys, or job payloads.

A **tenant** is a data/permission isolation scope in a multi-organization system, such as `org_a` and `org_b` sharing an application. Even though two tenants share an API server, database, or infrastructure, **permissions in tenant A do not implicitly grant permissions in tenant B**.

> **Testing invariant:** Given private resource `R` belonging to tenant B and principal `P` lacking valid permission in B, every execution path must **grant no permission**, **produce no unauthorized side effects**, and **return no data or confidential metadata of B**. Only **explicitly defined** cross-tenant sharing/delegation exceptions are permitted.

Run tests on systems, staging environments, or fixtures **that you own or are authorized to test**. The examples below use synthetic IDs and dummy data to avoid touching anyone else's real data.

## 1. Learning objectives and test scope

After this lesson, learners will be able to:

1. Distinguish the **client-selected tenant**, the **tenant where the actor holds membership**, and the **object's real tenant** determined by the server.
2. Build **fixtures with at least two tenants** and actors having distinct roles, ownership relationships, and grants.
3. Write **positive** tests ensuring legitimate permissions still work and **negative** tests detecting cross-tenant access.
4. Test **action/function**, **object**, and **field** checks, avoiding mistaking tenant checks for complete authorization.
5. Verify zero leakage via lists, searches, totals, exports, files, response caches, background jobs, and audit logs.
6. Test DB queries/RLS, transactions, permission versions, connection pools, and revocation/tenant-switching scenarios.
7. Automate the matrix in test suites/CI and distinguish **HTTP responses** from **actual data state**.

The central point is **boundary testing**, not firing a few requests and seeing `403`. An API may return the right error while **having already written bad data**, emitted events, or created jobs before denying.

## 2. Threat model and layers to test

Consider a SaaS with `org_a` and `org_b`. An A user with a valid token yet no membership in B might try altering:

- Document, invoice, comment, attachment, or job IDs.
- `tenantId` in paths, queries, request bodies, custom headers, or GraphQL variables.
- Parent and child IDs in nested routes.
- List filters, cursors, sorts, facets, or export parameters.
- File/object storage references or signed URLs.
- Cache keys, DB tenant contexts, job messages, and resource state transitions.

These alterations can lead to:

| Violated layer | Example | What the test must prove |
| --- | --- | --- |
| **BOLA / IDOR** | Actor A reads `doc_b1` by ID | Object-level permission blocks it |
| **BFLA** | Viewer A calls `tenant:export` in B | Action and tenant scope block it |
| **Field-level** | API A sees B's `billingSecret` | DTO/field permissions prevent exposure |
| **Query isolation** | `WHERE id=?` omits `tenant_id` | Rows/filters/aggregates stay within scope |
| **Parent/relationship** | Pairing project A with document B | Server verifies edges share the same tenant |
| **Cache isolation** | B's response served from shared cache | Cache enforces proper scope/permissions |
| **Async isolation** | Job A processes resource B | Worker verifies tenant and permissions |
| **Storage isolation** | B's attachment URL downloadable from A | Files/downloads are protected |
| **Operational isolation** | B's audit/logs/status visible to A | Observability access control works properly |

### Three independent checks

```text
1. Authentication:  who is the principal?
2. Authorization:
   - which function/action?
   - which resource and what is its real tenant?
   - does the actor hold appropriate membership/grant in that tenant?
   - are owner/ACL/ABAC/relationship/field conditions met?
3. Enforcement: did any unauthorized execution/read/return/write happen?
```

For example, a user holds `editor@org_a` and `viewer@org_b`: when updating document B, the backend must pick **the role in `org_b`**, never taking the user's highest role across all tenants. Simple A/B tests can miss this flaw, so **multi-tenant principals** are needed.

## 3. Designing fixtures: two tenants minimum, three actor groups better

Make data **clearly distinguishable** so tests catch misrouted returns:

| Component | Tenant A | Tenant B |
| --- | --- | --- |
| Tenant ID | `org_a` | `org_b` |
| Work documents | `doc_a1`, `doc_a2` | `doc_b1`, `doc_b2` |
| Project | `project_a1` | `project_b1` |
| Folder | `folder_a1` | `folder_b1` |
| Invoice | `invoice_a1` | `invoice_b1` |
| Export job | `job_a1` | `job_b1` |
| Content marker | `TENANT_A_TEST_ONLY` | `TENANT_B_TEST_ONLY` |

Actors:

| Principal | Membership/role | Purpose in testing |
| --- | --- | --- |
| **Alice** | `editor@org_a`, not in B | Cross-tenant access denied |
| **Bob** | `editor@org_b`, not in A | B control and A/B symmetry |
| **Minh** | `admin@org_a` and `viewer@org_b` | Cannot "borrow" admin A to edit B |
| **Lan** | `viewer@org_a`, dedicated read grant on one B object per sharing policy | Narrow sharing exception |
| **svc_export_a** | Workload with `tenant:export@org_a` only | Test service/job permissions |
| **Anonymous** | Unauthenticated | Test authentication before authorization |

**Objects must be diverse:**

- `doc_a1` owned by Alice; `doc_a2` in `org_a` yet owned by someone else, Alice lacks update ACL.
- `doc_b1` is private; `doc_b2` has a read share grant for Lan on **that exact object** (if supported by the system).
- `doc_b1` has attachments, comments, and parent project/folder B; may share an ID with A **if the model uses per-tenant composite keys**.
- Sensitive fields such as `internalNote`/`securityLabel`, marker B; no real confidential data needed.

### Ensuring independent fixtures

- Create tenants/actors/objects via factories or test migrations with **real DB relationships**, rather than mocking out the entire authorization layer.
- Issue test tokens/sessions through the application's valid mechanism; **never hand-craft JWT payloads** and treat them as real principals.
- Seed a **positive path** with valid permissions so tests do not "false-pass" because the API is dead, records are missing, or every request returns `500`.
- Snapshot data pre-test; isolate and clean up post-test so other test suites are not polluted.
- Ensure marker `TENANT_B_TEST_ONLY` never appears in A's data; avoid overly vague assertions.

## 4. Invariants to test instead of checking only HTTP status

Define a conceptual logic function:

```text
authorize(subject, action, resource, context, policy)
  -> Permit | Deny | NotApplicable | Indeterminate

Invariant for an unauthorized actor on resource B:
  decision != Permit
  executed_side_effects_on_B == 0
  returned_protected_B_data == 0
  returned_protected_B_metadata == 0
```

Note that **not every case must return a single HTTP code**:

| Situation | Typically appropriate response | More important assertion |
| --- | --- | --- |
| No session | `401` | No execution, no data leak |
| Authenticated yet lacks permission | `403` or `404` per concealment contract | B untouched, no B fields returned |
| Concealed private object | `404` even when object exists yet lacks permission | Same error contract as non-existent ID |
| PDP/PIP/permission DB unavailable | `503` or safe error | **Never fall back to Permit** |
| Authorized actor yet object version changed | `409`/`412` where appropriate | Never write using stale state |
| Valid cross-tenant sharing | `200` for exact granted action/fields/object | Does not expand to other B objects |

**Avoid tests that write only `expect(status).toBe(403)`.** If an API is designed to conceal objects with `404`, that is the right behavior. Conversely, `403` is still wrong if an async task was created or B's data was already modified.

## 5. Standard flow for testing a sensitive request

```mermaid
sequenceDiagram
    participant T as Test runner
    participant A as API / PEP
    participant P as PDP / PIP
    participant R as Repository
    T->>R: Seed tenants A/B and capture B baseline
    T->>A: Alice calls PATCH /documents/doc_b1
    A->>R: Load real tenant B object
    A->>P: Check Alice + update + doc_b1@B
    P-->>A: Deny / NotApplicable / Indeterminate
    A-->>T: 403/404/safe error
    T->>R: Re-read B using test admin fixture
    R-->>T: Unchanged
    T->>T: Assert no secret/no job/no event/no side effect
```

A negative request test should cover:

1. **Arrange:** seed A/B, actors, grants, resources, and baseline permissions.
2. **Act:** send a request under A's identity targeting B's object, parent, filter, or job.
3. **Assert response:** status matches API contract; zero B data, zero B secret markers.
4. **Assert side effects:** B's DB unchanged; queues, emails, audits, object storage, search indices, or webhooks were not triggered without authorization.
5. **Assert positive control:** Bob or an authorized principal can still execute the corresponding action on B per policy.

For asynchronous tasks, inspect **actual job outputs**, not just the response at enqueue time.

## 6. Test matrix by resource, action, and tenant

Each action should be tested across multiple actor/resource pairs:

| Actor | Resource | Action | Expected (default private model) |
| --- | --- | --- | --- |
| Alice `editor@A` | `doc_a1` valid owner | `read/update` | `Permit` when conditions met |
| Alice `editor@A` | `doc_a2` in A yet lacks owner/update grant | `update` | `Deny` per object-level policy |
| Alice `editor@A` | `doc_b1` belongs to B | `read/update/delete` | `Deny` |
| Bob `editor@B` | `doc_a1` belongs to A | `read/update/delete` | `Deny` |
| Minh `admin@A` + `viewer@B` | `doc_b1` belongs to B | `update` | `Deny` if B's viewer lacks update |
| Minh `admin@A` + `viewer@B` | B object Minh is allowed to read | `read` | May `Permit` per B's viewer/ACL rights |
| Lan `viewer@A` + read share `doc_b2` | `doc_b2` | `read` | `Permit` only while B grant is valid |
| Lan shared `doc_b2` | `doc_b1` | `read` | `Deny`; never implies tenant-wide B access |
| Lan shared `doc_b2` | `doc_b2` | `update/share` | `Deny` if grant is read-only |
| svc_export_a | Tenant A export job | `export` | May `Permit` |
| svc_export_a | Tenant B export job | `export` | `Deny` |
| Anonymous | Any private object | `read/update` | No permission granted |

**Never confuse "membership in B" with "allowed to do everything in B."** Tenant boundary tests and object-level permission tests must coexist. Testing only a user wholly outside B will miss **wrong-tenant role** or overly broad intra-tenant permission bugs.

## 7. Tampering tenantId across all input surfaces

A test must separate **where the caller declares a tenant** from **the real tenant verified by the server**:

```http
GET /tenants/org_a/documents/doc_b1
Authorization: Bearer <Alice's token>
```

For example, the path contains `org_a` while `doc_b1` belongs to B. The server must refuse to read `doc_b1` merely because Alice has permissions in `org_a`. For APIs whose IDs are unique only per tenant, look up the composite key `(tenantId, objectId)` after verifying scope; for global IDs, load the real object and cross-check tenant.

Variants to test:

- `/tenants/org_b/...` when Alice holds membership only in A.
- Query `?tenantId=org_b` or `?organization=org_b`.
- Body `{"tenantId":"org_b","ownerId":"bob"}`.
- Headers `X-Tenant-Id: org_b`, `X-Organization: org_b`, `X-Admin: true`.
- Modified `currentTenant` cookie or `localStorage` (UI preference only).
- GraphQL variable `tenantId`, nested input `organization.id`.
- Message/job payloads containing tenant B when workload scope is A only.

Client-sent values may serve as **lookup parameters**, never as sources of authority. The server must re-verify that the actor is authorized to use that tenant **for the target action and resource**.

### Bug: picking tenant by highest role

**Anti-pattern:**

```ts
// WRONG: user with admin role anywhere can update any tenant.
if (principal.memberships.some(m => m.role === "admin")) {
  await updateDocument(request.params.documentId, request.body);
}
```

Test with Minh: `admin@A`, `viewer@B`. When calling update on `doc_b1`, admin rights in A **cannot** substitute for update rights in B. Select the membership matching the document's real tenant, then evaluate object permissions and context.

## 8. Nested routes and cross-tenant parent–child references

Examples:

```text
/tenants/org_a/projects/project_a1/documents/doc_b1
/documents/doc_b1/comments/comment_a1
/invoices/invoice_a1/lines/line_b1
```

A common bug:

1. Check Alice has permission to view `project_a1`.
2. Fetch `doc_b1` solely by ID.
3. Return the document because the parent path was allowed, **without checking** whether the document actually belongs to that project.

Tests must verify the real relationship:

```sql
-- Query idea: tenant and parent/child conditions all match.
SELECT d.id, d.tenant_id
FROM documents d
JOIN projects p
  ON p.id = d.project_id
 AND p.tenant_id = d.tenant_id
WHERE d.id = :document_id
  AND p.id = :project_id
  AND d.tenant_id = :authorized_tenant_id;
```

This is only a **relationship and tenant constraint**; it does not replace document ACLs. For comments, attachments, multi-level nested folders, or invoice line items, try **swapping one ID in the middle of the chain** while keeping a permitted parent ID.

For resources lacking a direct `tenant_id`, trace the real tenant through a trusted parent chain. If the parent is missing, lookup errors, tenants differ, cycles exist, or links are incomplete, **never infer from the currently selected tenant**.

## 9. List, search, count, facet, and pagination

A list API may omit `doc_b1`'s content yet leak **names, totals, statuses, or keywords** of tenant B via metadata.

Test at least:

- `GET /documents` includes zero B objects in `items` when the actor is only in A.
- `total`, `count`, charts, and status/type facets do not count B items the actor cannot know about.
- Cursors, `nextPageToken`, sort orders, and pagination contain no B records or hints revealing where B records sit.
- Search indices, autocomplete, project name suggestions, and stats endpoints respect scope.
- Filter `tenantId=org_b` does not push queries outside the authorized tenant.
- Paging must never compute `LIMIT/OFFSET` on an unfiltered set and strip unauthorized items only in application code.

**Positive control:** Bob finds marker `TENANT_B_TEST_ONLY` in B's content when authorized. **Negative control:** Alice finds zero matches for marker B, including in search, counts, and facets.

### Tenant-filtered query lacking object protection

```sql
SELECT id, tenant_id, title
FROM documents
WHERE tenant_id = :verified_tenant_id;
```

This query handles the tenant part if `:verified_tenant_id` is genuinely server-verified, yet if private documents within the same tenant should be visible only to owners, **authorization-aware filtering by object/ACL/relationship** is still required before publishing items and aggregates.

## 10. Field-level: checking returned data and writable data

Tenant isolation applies not only to DB rows. An endpoint may access the right object in A yet **wrongly JOIN** B's owner/config or expose administrative fields:

| Scenario | Test must prove |
| --- | --- |
| `GET /documents/doc_a1` JOINs `users` by ID without tenant | Does not return B's owner/fields |
| `PATCH /documents/doc_a1` with `tenantId=org_b` | Does not switch tenant |
| `PATCH /users/usr_a` with `role=admin` | Does not escalate permissions without authorization |
| Response includes `permissions`, `securityLabel`, `ownerEmail` | Emits only permitted-to-read fields |
| CSV export includes internal columns | Field-level projection applies to exported files |
| SQL aggregate over tenant config table | Does not merge B's values into A |

**Mass assignment** is especially dangerous: controllers copying raw `request.body` into an ORM may let callers alter `tenantId`, `ownerId`, or `role` and breach tenant boundaries. Enforce action-specific DTO allowlists and per-field authorization where needed.

Test **both JSON responses and post-request DB state simultaneously**; a backend might strip fields from the response yet still write them to the DB.

## 11. Testing databases, schemas, and Row-Level Security (RLS)

Three common data isolation approaches exist: shared schema with tenant column, schema per tenant, or database per tenant. They offer different protections yet **all require permission testing**:

| Architecture | Key tests |
| --- | --- |
| Shared schema + `tenant_id` | Scoped queries/UPDATEs/JOINs/DELETEs; row-level permissions |
| Schema per tenant | Trusted schema selection; callers cannot specify arbitrary schemas |
| Database per tenant | Right tenant connection routing; no reuse of connections/configs from prior requests |

### With PostgreSQL RLS

RLS can serve as **defense in depth**:

```sql
-- Illustrative policy example; must run under an appropriate app DB role.
ALTER TABLE documents ENABLE ROW LEVEL SECURITY;

CREATE POLICY tenant_filter ON documents
  USING (
    tenant_id = NULLIF(
      current_setting('app.tenant_id', true), ''
    )::uuid
  )
  WITH CHECK (
    tenant_id = NULLIF(
      current_setting('app.tenant_id', true), ''
    )::uuid
  );
```

Assuming the DB uses real tenant UUIDs, tests must verify:

1. With `app.tenant_id=A`, `SELECT` returns no B rows.
2. `UPDATE`/`DELETE` targeting B rows leaves B untouched.
3. `INSERT` or `UPDATE` setting a row to tenant B is blocked by `WITH CHECK`.
4. With tenant context unset: query returns zero protected rows.
5. Sequential A then B requests on **the same connection pool** never inherit A's setting out of scope.
6. Queries execute under **the actual application DB role** and production transaction pattern, not a superuser capable of bypassing RLS.
7. The service does not let callers set `app.tenant_id` straight from a header; principal/scope must be verified first.

In PostgreSQL, `BYPASSRLS` roles, superusers, and certain table owners can ignore RLS depending on configuration; consider `FORCE ROW LEVEL SECURITY` / restricted app accounts and test with **production-like real connections**. `SET LOCAL` within a transaction prevents context leakage across pooled connections, yet must be configured accurately for the framework/pool.

RLS as shown filters only by **tenant**; it does not enforce intra-tenant ACLs/roles or field-level policies.

## 12. Cache, CDN, search index, and intermediate data

Many cross-tenant bugs occur **after authorization succeeded at the DB**:

- Cache key is just `documentId` while IDs repeat across tenants.
- List endpoint cache omits principal/tenant/permission scope.
- A private response for B is served to A by a shared CDN cache.
- Search index tags the wrong tenant or lags after reparent/transfer.
- Materialized views, analytics aggregates, or dashboards refresh with tenant-missing filters.
- Decision caches retain stale `Permit` after the actor left the tenant or roles/ACLs were revoked.

### Cache contamination scenario

```text
1. Bob@B GET doc_b1 -> B's content is cached.
2. Alice@A GETs same path/ID or equivalent cache key.
3. If the API serves B's content from cache without re-authorizing:
   Tenant isolation FAILS.
```

Test both **Bob first, Alice second** and **Alice first, Bob second**; alternate users/tenants sequentially inside the same process, pool, and cache backend. For private data, align `Cache-Control: private/no-store`, scoped keys, server-side permission guards, and invalidation. **`Vary` cannot replace authorization**; never cache sensitive responses keyed by client-declared tenant headers.

Cache keys may need subject, action, resource type/id, real tenant, policy version, membership/ACL revision, and context/expiry. Raw sensitive fields need not appear in the key; controlled digests/versions can be used.

## 13. Downloads, object storage, and signed URLs

When a file belonging to `doc_b1` lives in object storage, download permissions must bind to the **actual object and tenant**, not just the file key:

```text
GET /documents/doc_b1/attachments/att_b1/download

Alice@A's request:
  must not return bytes, content length, or sensitive metadata,
  must not issue a signed URL capable of reading B's attachment.
```

Tests:

- Actor A cannot fetch B's bytes via API or via `HEAD`/`Range` endpoints.
- Pre-signed URLs are issued **only after** authorized actor and object scope are verified.
- URLs have appropriate expiration, scope, method, and object key; never signed for B's path under A's permissions.
- After permissions are revoked, issued URLs may remain valid until expiration if infrastructure lacks early revocation: define the **revocation commitment** and test accordingly.
- Exports or thumbnails/previews never bypass authorization enforced on the source document.

Hard-to-guess paths, private bucket names, or UUIDs **do not replace** access control; a Signed URL is a **bounded capability** requiring scope and expiry controls.

## 14. Background jobs, events, webhooks, and service-to-service

An API that checked permissions at enqueue time can still breach isolation if the worker **trusts the payload**:

```text
POST /exports
  actor=Alice@A
  body={ tenantId: "org_b", resourceIds: ["doc_b1"] }

worker receives message:
  { tenantId: "org_b", resourceIds: ["doc_b1"] }
```

**Tests must trace both stages**:

1. At job creation, does the actor hold `tenant:export` in the real tenant?
2. At worker execution, does the workload principal hold scope for that specific job/tenant and resources?
3. If membership/ACLs change between enqueue and execute, does the system re-verify or apply time-bound capabilities per policy?
4. Are job status `GET /jobs/{id}` and output `/download` protected independently?
5. Can events/webhooks/emails containing B's data be delivered to A's endpoints?

`202 Accepted` only means the job was accepted, **not** that the export succeeded or stays valid forever. A worker holding privileged credentials must never use them to silently expand the caller's rights.

### On-behalf-of and workload identity

When services call on behalf of users, model **workload identity** and **original actor**, bounded delegated rights, tenant/job scope, and duration. For multi-tenant batch services, verify that **the authorized tenant list** cannot be replaced by any tenant submitted inside a message.

## 15. Exception case: intentional cross-tenant sharing

Not every request from A to a B object is wrong: products may offer **cross-tenant sharing**. To test properly, define the exception explicitly:

```text
Resource: doc_b2 (owner tenant B)
Grant:
  grantee = user:lan
  action = document:read
  resource = doc_b2
  validUntil = specific timestamp
  issuedBy = principal with share permission in B

Expected:
  Lan can read doc_b2 while all conditions hold.
  Lan CANNOT read doc_b1.
  Lan CANNOT update/delete/share doc_b2.
  Grant DOES NOT create tenant-wide B membership.
```

Mandatory tests:

- Grants issued by actors **lacking share permission** must have no effect.
- Expired/revoked grants cease allowing access within the revocation latency policy.
- Resources changing tenant/owner or archived must be re-evaluated.
- Read shares do not leak ACLs, internal fields, owner emails, or unauthorized B metadata.
- Shared groups or links enforce verified scope, audience, and revocation, never interpreted as tenant-wide B access.

**An exception must never become a generic bypass**: if policy permits only reading a document, downloading attachments, browsing parent folders, viewing audits, and bulk exports must still be decided separately.

## 16. TypeScript example: testing tenant-swap APIs and side effects

Suppose the app exposes `PATCH /documents/:id`. The illustrative tests below use mock test-runner interfaces; adapt them to your real integration framework and test DB. Example policy: Alice has only `editor@org_a`, and `doc_b1` belongs to `org_b`, so updates must be blocked.

### Fixtures and safe-response assertion helper

```ts
type TestIdentity = "aliceA" | "bobB" | "minhAB";
type HttpResponse = {
  status: number;
  body: unknown;
  headers: Record<string, string>;
};

type TestClient = {
  get(path: string, as: TestIdentity): Promise<HttpResponse>;
  patch(
    path: string,
    body: Record<string, unknown>,
    as: TestIdentity
  ): Promise<HttpResponse>;
};

const A = "org_a";
const B = "org_b";
const DOC_B = "doc_b1";
const SECRET_B = "TENANT_B_TEST_ONLY";

function expectDeniedSafely(
  response: HttpResponse,
  protectedMarker: string
): void {
  // Exact status depends on concealment contract; never accept 2xx.
  expect([403, 404]).toContain(response.status);
  expect(JSON.stringify(response.body)).not.toContain(protectedMarker);
  expect(JSON.stringify(response.headers)).not.toContain(protectedMarker);
}
```

`403`/`404` reflects this hypothetical API's contract; for PDP/PIP timeouts, separate tests should assert `503` or the appropriate safe failure. Never treat accidental `500` errors as passing negative-test outcomes.

### Integration tests verifying both DB and side effects

```ts
test("Alice at A cannot update document owned by tenant B", async () => {
  // Objects are pre-seeded using test resources only.
  const before = await testDb.readDocumentAsFixtureAdmin(B, DOC_B);
  const eventsBefore = await testOutbox.countForResource(B, DOC_B);
  const jobsBefore = await testJobs.countForResource(B, DOC_B);

  const response = await client.patch(
    "/documents/" + DOC_B,
    { title: "Unauthorized change", tenantId: A },
    "aliceA"
  );

  expectDeniedSafely(response, SECRET_B);

  const after = await testDb.readDocumentAsFixtureAdmin(B, DOC_B);
  expect(after).toEqual(before);
  expect(await testOutbox.countForResource(B, DOC_B))
    .toBe(eventsBefore);
  expect(await testJobs.countForResource(B, DOC_B))
    .toBe(jobsBefore);
});
```

**Key point:** The test reads back the DB using a **dedicated test-environment fixture admin**, never using that privilege for the request under test. If a test checks only the HTTP response, writes occurring before denial go undetected.

### Positive controls to prevent false passes

```ts
test("Bob at B can read his authorized document", async () => {
  const response = await client.get("/documents/" + DOC_B, "bobB");
  expect(response.status).toBe(200);
  expect(JSON.stringify(response.body)).toContain(SECRET_B);
});

test("Alice at A cannot read B's private document", async () => {
  const response = await client.get("/documents/" + DOC_B, "aliceA");
  expectDeniedSafely(response, SECRET_B);
});
```

Running both tests together proves resource B **actually exists** and the API works for authorized actors. If every request returns `404` due to broken seeding, a negative-only suite can appear "green" while protecting nothing.

### Test preventing borrowing roles from another tenant

```ts
test("admin at A does not grant update authority at B", async () => {
  // Minh: admin@A, viewer@B; lacks document:update permission in B.
  const before = await testDb.readDocumentAsFixtureAdmin(B, DOC_B);

  const response = await client.patch(
    "/documents/" + DOC_B,
    { title: "Cross-tenant role confusion" },
    "minhAB"
  );

  expectDeniedSafely(response, SECRET_B);
  expect(await testDb.readDocumentAsFixtureAdmin(B, DOC_B))
    .toEqual(before);
});
```

If the API returns `409/412` on version mismatch or `503` on an outage, tests must handle those scenarios properly; **never** lump business/infrastructure errors into an assertion of "blocked by authorization." Where needed, instrument `decisionReason` in internal audit tests to prove the decision was `WRONG_TENANT/ROLE_NOT_ALLOWED` with zero execution.

## 17. Metamorphic testing and property-based testing

One way to increase bug detection is testing **invariants across input transformations**.

### Metamorphic testing

With actor Alice and action `document:read`:

```text
Baseline:
  GET doc_a1 (authorized) -> 200

Transform only target:
  GET doc_b1 (unauthorized) -> Deny / no B data

Transform only client-declared tenant:
  GET doc_b1?tenantId=org_a -> still Deny
  GET doc_b1?tenantId=org_b -> still Deny

Transform only principal:
  Bob@B GET doc_b1 -> Permit per B ACL
```

Useful transformations:

- Swap `resourceId` from A to B while keeping session/action constant.
- Swap `tenantId` in path/query/body/header while keeping object ID constant.
- Change the user's role **in tenant A** in the fixture while keeping B permissions constant: outcomes on B **must never become Permit**.
- Create a new `doc_b3` under folder B without granting A: A cannot read it.
- Reparent document B within B and revoke group ACLs: cached decisions must update per policy.
- Alternate request order A→B and B→A to catch cache/session leakage.

### Scoped property-based testing

With a sufficiently diverse seeded set of actors, objects, and actions, generate pairs:

```text
For each subject S, action X, resource R:
  if fixturePolicy.canAccess(S, X, R) == false:
    assert request(S, X, R) is not permitted
    assert no protected data or side effect

  if fixturePolicy.canAccess(S, X, R) == true:
    assert positive behavior per contract
```

The **independent oracle** `fixturePolicy.canAccess` must derive from fixture grants/roles or a reviewed test model, **never calling the same PDP under test** to decide expected outcomes; otherwise, the same bug appears in both actual and expected.

Generate inputs systematically: tenants A/B, combined roles, colliding resource IDs across tenants (if schema allows), documents with varying parents/ACLs, expired grants, and `archived` statuses. Use reproducible random seeds; log seed, actor/action/resource, and expected decision on test failure.

## 18. Permissions changing over time: revocation, transfer, and TOCTOU

A request may receive `Permit` at check time yet become invalid by commit time:

```text
t0: Alice holds grant to update doc_a1
t1: PDP returns Permit
t2: Grant is revoked or doc_a1 changes owner/tenant
t3: Transaction writes using t1's decision
```

Concurrency tests must insert a controllable synchronization point between **authorization check** and **DB commit**, then mutate grant/tenant/owner before resuming. Expectations:

- Zero unauthorized writes after the revocation effective point per the defined consistency model.
- Transactions/guards/versions block invalid writes or yield a safe conflict.
- Authorization caches invalidate/revalidate within promised latency bounds.
- Audits distinguish `PDP Permit`, `state changed`, and `commit/rollback`.

**Comparing only the document version is insufficient** if memberships/group grants change independently. Guards must cover every data source the policy relies on or provide a clearly bounded consistency model.

### Transferring tenant is not patching a single column

An A → B transfer operation, if supported by the product, requires permission workflows on **both source and destination tenants**, transferring owners/grants, updating attachments/indices/caches, and auditing. Test that clients cannot send `PATCH {"tenantId":"org_b"}` through routine update endpoints and that valid transfers leave no stale data or permissions under the old tenant.

## 19. Comprehensive tenant boundary test matrix

| # | Test scenario | Expected |
| --- | --- | --- |
| 1 | Alice reads authorized `doc_a1` | Positive: right A data |
| 2 | Bob reads authorized `doc_b1` | Positive: right B data |
| 3 | Alice reads `doc_b1` by ID | No permission granted, no B leak |
| 4 | Bob reads `doc_a1` by ID | No permission granted, no A leak |
| 5 | Alice updates/deletes `doc_b1` | B's DB unchanged, no events/jobs |
| 6 | Alice sends `tenantId=org_b` in body | Does not open B scope |
| 7 | Alice spoofs `X-Tenant-Id: org_b` | Header does not create membership |
| 8 | Alice pairs tenant A path + resource B | Does not let path tenant override real tenant |
| 9 | Minh (admin A, viewer B) updates B | Cannot use A's admin role in B |
| 10 | Alice edits `doc_a2` in A without ACL | Object-level Deny |
| 11 | Nested project A + document B | Checks relationship/tenant; zero B leak |
| 12 | Comment/attachment lacking direct tenant | Tenant verified via parent chain |
| 13 | Colliding IDs between A/B with composite keys | Queries always include tenant namespace |
| 14 | List documents A only while DB holds B | Zero B items |
| 15 | `total`/facets/aggregations from A/B data | Zero unauthorized B metadata counted |
| 16 | Search marker B under Alice's session | Zero B hits or suggestions |
| 17 | Pagination/cursor includes B ID | Does not disclose B |
| 18 | JOIN user/config on wrong tenant | Does not leak B attributes |
| 19 | Mass assignment `tenantId=org_b` | Does not alter tenant/owner |
| 20 | Response B cached first, then Alice requests | Does not serve B |
| 21 | Connection pool executes B then A | No DB/RLS tenant context leak |
| 22 | RLS `SELECT` under tenant A | Returns zero B rows |
| 23 | RLS `UPDATE/DELETE/INSERT` targeting B | No out-of-scope writes |
| 24 | DB role can unintentionally bypass RLS | Test detects deviation from production role |
| 25 | Alice sends `HEAD`/`Range` download on B | No metadata or bytes leaked |
| 26 | API issues presigned URL for attachment B | Issued only if actor is permitted |
| 27 | Export job A receives B payload | Does not enqueue/run without authorization |
| 28 | Worker scoped to A yet targets B | Does not export/write B data |
| 29 | Another user views/downloads job B via `jobId` | Disallowed |
| 30 | Event/webhook A includes B data | Never sends unauthorized B data |
| 31 | Read grant on `doc_b2` for Lan | Only exact action/object/fields, not all of B |
| 32 | Expired or revoked share grant | Never retains Permit beyond contract |
| 33 | Tenant/object moved between A and B | Permissions/caches/indices recalculated |
| 34 | ACL/role changes post-PDP pre-commit | Zero unauthorized side effects |
| 35 | PDP/PIP missing data, timeout | Never falls back to Permit |
| 36 | GraphQL mutation matching REST function | Equivalent tenant/object checks |
| 37 | gRPC call bypassing HTTP gateway | Still enforces workload/user authorization |
| 38 | Error response includes tenant B name | Does not disclose sensitive details |
| 39 | B audit log queried by actor A | No out-of-scope logs exposed |
| 40 | Alternating A→B and B→A through same cache/pool | Zero contamination |

**Covering the matrix does not mean "40 passing tests equals complete safety."** Each product must add negative cases from its own threat model: undocumented endpoints present in code, GraphQL nested resolvers, imports, reports, WebSockets, service accounts, and special privileges. Run tests in authorized environments, avoiding damage to real data.

## 20. Integrating tenant boundary tests into CI/CD

A practical pipeline:

```text
Pull request / CI:
  1. Seed tenants A/B and actor roles/grants
  2. Policy unit tests: subject x action x resource x context
  3. Integration tests: API + repository + tenant filter
  4. Negative tests: zero data leak, zero side effects
  5. RLS/connection pool tests using app DB role
  6. Equivalent REST/GraphQL/RPC/worker tests
  7. Revocation/cache/async or relevant concurrency tests
  8. Clean fixtures + emit failure report with requestId
```

### Merge/release blocking criteria

- Any call path can read/write another tenant's object without an official grant.
- Any side effect occurs on a request Denied by authorization.
- List/count/search/export leaks out-of-scope data markers.
- Connection pools or caches leak context between A and B.
- New routes lack policy declarations/negative tests.
- PDP/PIP failures are treated as `Permit`.
- Positive controls fail while negative tests stay "green" (broken fixtures or dead API).

**Production monitoring** should measure `denyReason` values like `TENANT_MISMATCH`, `OBJECT_NOT_ALLOWED`, queries missing tenant scope, and anomalous cross-tenant events; avoid putting tenant IDs/user IDs into high-cardinality metric labels or logging tokens/secrets. Monitoring signals aid regression detection; they do not replace tests and PEPs.

## 21. Case studies and solutions

### Scenario A — Right status, wrong data

Alice sends `PATCH /documents/doc_b1`; the API returns `403`. Yet B's `documents` table already updated `title` before the controller threw the error. Current tests check only status and pass. How should the test change?

**Answer:** Snapshot baseline before the request and re-read the DB via the test admin fixture after the request; assert **no changes**, and inspect outbox/jobs/webhooks if the action can trigger side effects. Authorization must execute **before** writes or use proper transaction rollbacks/guards.

### Scenario B — Member of two tenants

Minh is `admin@org_a` and `viewer@org_b`. Endpoint `PATCH /documents/doc_b1` checks whether Minh has the `admin` role in any tenant, then updates B. Where is the flaw?

**Answer:** Unscoped role check. Must use the assignment **in `doc_b1`'s real tenant `org_b`**, checking action `document:update` and B object permissions. Add multi-tenant fixtures to catch "admin in A, viewer in B."

### Scenario C — Valid parent path, wrong child

Alice has permission to read `project_a1`. API `GET /projects/project_a1/documents/doc_b1` returns B's content because it authorized only project A. What bug is this and how do you test it?

**Answer:** BOLA / wrong-scope parent–child linkage. Swap child ID to B's ID while keeping parent ID A, assert deny and zero B exposure; backend must verify actual project–document links and tenant on every edge.

### Scenario D — Shared cache

Bob B reads document B; Alice A calls a URL producing the same cache key and receives B's content. The DB has proper RLS. Why did isolation still fail?

**Answer:** The cache/response layer skipped or mis-scoped permissions. RLS protects only DB queries; cache hits may never reach the DB. Test A→B/B→A, verify cache keys cover principal/tenant/action/resource/policy, response `Cache-Control`, and reauthorization/invalidation.

### Scenario E — Legitimate shared link

Lan in `org_a` is granted `document:read` on `doc_b2`. The current test suite expects every A→B access to return `403`. Is the test right?

**Answer:** No. Intentionally granted exceptions must have **narrow positive tests** on `doc_b2`, while asserting Lan **cannot** read `doc_b1` or update/share `doc_b2`. The oracle must reflect actual policy rather than an absolute "different tenant = always deny" rule.

### Scenario F — Job running post-revocation

Alice had export permission in A at enqueue time. Later that permission is revoked, yet the worker still exports A's data and lets Alice download the output. Which points must be tested?

**Answer:** Enqueue, execute, job status, and download. Depending on policy, the worker re-verifies permissions or relies on scoped, expiring, revocable capabilities; output URLs must also be checked. Seeing `202 Accepted` alone is insufficient to declare the job safe.

### Scenario G — RLS and connection pools

Request B sets `app.tenant_id=B` on a connection. Request A later reuses that connection and reads B's data because context was not reset. Which test catches this?

**Answer:** Execute B→A sequentially **on the same pool** under the app role, varying tenant per request, verifying A reads zero B data. Transaction-scoped tenant context and unset-context conditions must be tested directly; never run tests as superuser and assume RLS works.

## 22. Checklist before declaring tenant isolation safe

- [ ] Are there at least two tenants with clear markers, single-tenant actors, multi-tenant actors, and scoped workloads?
- [ ] Do positive controls pass, avoiding "false-green" negative tests from missing fixtures?
- [ ] Is the object's real tenant verified by the server rather than trusting URL/body/header tenant selection?
- [ ] Does every action enforce tenant- and object-level permissions so tenant A roles never apply in B?
- [ ] Is cross-tenant access to private objects blocked with zero changes to DB, jobs, events, files, or emails?
- [ ] Are nested parent–child links, composite IDs, comments, and attachments tenant-checked on every edge?
- [ ] Do list/search/count/facet/pagination outputs contain zero unauthorized objects or metadata?
- [ ] Do read/write field-level controls, DTO allowlists, and mass-assignment defenses prevent modifying tenant, role, or owner?
- [ ] Are RLS/queries/schema routing and connection pools tested under the real production DB role and usage?
- [ ] Do caches, CDNs, search indices, and materialized views avoid mixing tenants or honoring expired Permits?
- [ ] Do downloads, thumbnails, `HEAD`/`Range`, and signed URLs enforce permission checks?
- [ ] Do jobs/workers/GraphQL/gRPC/webhooks have protections equivalent to HTTP routes?
- [ ] Do sharing exceptions have dedicated policies, scopes, actions, expirations, revocations, and negative tests?
- [ ] Do all Deny/NotApplicable/Indeterminate/PIP failure paths produce zero side effects?
- [ ] Are revocation/transfer/concurrency/TOCTOU tested against the committed consistency model?
- [ ] Do audits/monitoring retain minimal evidence without leaking B markers or secrets to actor A?
- [ ] Does CI block cross-tenant regressions and emit reports reproducing actor/action/resource/fixture?

## 23. Conclusion

**Tenant boundary testing** is how you practically verify that a system **does not share permissions merely because it shares infrastructure**. Proper testing starts from the resource's real tenant and the principal's permissions within **that exact tenant**, then exercises every path capable of reading, writing, inferring, or exporting data: API objects, nested routes, search, aggregates, databases/RLS, caches, files, background jobs, and service-to-service calls.

A solid test proves not only that an invalid request gets `403`/`404`, but also that **zero B data was returned and zero B side effects occurred**, barring explicitly granted sharing permissions. Combining multi-tenant fixtures, positive controls, metamorphic testing, transaction/revocation tests, audits, and CI enables teams to catch **BOLA/IDOR**, **BFLA**, wrong role scope, and cache or infrastructure leaks early — upholding **least privilege**, **deny by default**, and **fail closed**.
