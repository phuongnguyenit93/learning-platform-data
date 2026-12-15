# Object Ownership Testing: Verifying Object Ownership and Preventing IDOR/BOLA

A validly logged-in user calls an API to update their own document and receives `200 OK`. If they only need to change `documentId` to someone else's ID to modify that document, the application suffers from **Broken Object Level Authorization (BOLA)**, often referred to as **IDOR (Insecure Direct Object Reference)** when object references lack access control checks.

**Object ownership testing** verifies that the system allows a **subject** to perform an **action** only on **objects** permitted by the actual policy, within the proper **tenant and context**. It checks far more than "logged in or not" or role names alone; the focus is **permissions on the specific object**, even when the caller guesses IDs or uses alternate API paths.

This lesson belongs to the **Authorization testing** chapter of the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module. Learners will design test datasets, verify RBAC/ABAC and ownership on the server, detect cross-tenant access, prove zero side effects upon denial, and write integration tests for races, caches, batching, search, and exports.

## 1. Defining Ownership in Authorization

"Owner" is typically a business relationship between a subject and a resource, such as `document.owner_id = user.id`. Yet **being the owner is not always sufficient**, and **not being the owner does not always forbid every operation**.

Example document policy:

- The user must be authenticated and hold an **active** membership in the tenant containing the document.
- Users can **read** documents they own or documents with `visibility=tenant`; tenant admins can also read documents in the tenant.
- Users can **update** a document if they **simultaneously** hold the `editor` or `admin` role, are the current owner, and the document is in `draft` status.
- No one may update a document in another tenant by changing `tenantId` in the URL.
- Soft-deleted or policy-locked documents cannot be updated.
- The policy enforces **deny by default** when data is missing or no ALLOW rule matches.

This is an **illustrative** policy for writing tests. Real products may let admins edit unowned documents, permit delegated groups, or apply ownership inheritance rules. In those cases, **expected results must follow the approved authorization contract**, not assumptions that "owners are always exclusive."

| Attribute | Example | What Must Be Verified |
|---|---|---|
| **Subject** | `alice` | Identity from a valid token/session, never from body |
| **Action** | `document.update` | Distinguish read/update/delete/share/export |
| **Resource** | `doc-A-alice` | ID, owner, tenant, status fetched from database |
| **Context** | `tenant-A`, membership, role, draft status | Active permissions at execution time |
| **Decision** | ALLOW or DENY | PEP genuinely blocks side effects on DENY |

**Proposition to test:** a request succeeds when subject, role, object, tenant, and ABAC conditions are all valid; changing just one mandatory condition must cause the request to be denied.

## 2. How BOLA/IDOR Differs from Login Checks

~~~mermaid
flowchart TD
    A[Request with objectId] --> B{Valid credentials?}
    B -->|No| C[401 - authentication failure]
    B -->|Yes| D[Verify subject and tenant context]
    D --> E[Resolve object in trusted scope]
    E --> F{Authorized per action, owner, role, ABAC?}
    F -->|DENY / object hidden| G[403 or 404 per policy]
    F -->|ALLOW| H[Execute conditioned on tenant / owner / version]
    H --> I[Verify result and audit]
~~~

Common misconceptions:

1. **Checking a valid JWT does not replace an ownership check.** User A having a valid token does not automatically allow reading B's documents.
2. **Checking `role=editor` is not enough.** Two editors in the same tenant may own different documents.
3. **Checking `tenantId` is not enough.** A single tenant still contains private documents, ACLs, and per-object permissions.
4. **Hard-to-guess IDs are not security.** UUIDs reduce sequential guessing, yet IDs still appear in links, emails, logs, or notifications.
5. **Hiding an "Edit" button on the frontend is not authorization.** Tests must call server HTTP endpoints directly.
6. **Returning 403/404 is not automatically safe.** A handler might return an error after already writing to the DB, emitting events, creating jobs, or saving files.
7. **Validating against body data is untrusted.** `ownerId=alice` sent by the caller does not prove the caller is the owner.

Ownership tests must deliberately **swap actor, tenant, resource, and action** while keeping remaining attributes constant to pinpoint exact defects.

## 3. Building a Fixture Dataset Capable of Detecting Bugs

If a test creates only one user and one document, it is nearly impossible to prove permission isolation. Fixtures should include at least:

| Fixture | Tenant | Membership / Role | Owned Data |
|---|---|---|---|
| **Alice** | A | editor, active | `doc-A-alice` (private, draft) |
| **Bob** | A | editor, active | `doc-A-bob` (private, draft) |
| **Carol** | A | admin, active | Owns neither Alice's nor Bob's documents |
| **David** | B | editor, active | `doc-B-david` (private, draft) |
| **Eve** | Neither A nor B | No membership | No documents |
| **Frank** | A | editor, suspended | `doc-A-frank` (private, draft) |

Additionally needed:

- `doc-A-shared`: tenant A, owner Bob, `visibility=tenant`, draft.
- `doc-A-locked`: tenant A, owner Alice, `status=locked`.
- `doc-A-deleted`: tenant A, owner Alice, soft-deleted.
- `doc-B-alice`: tenant B, owner Alice if Alice holds membership in B; helps test **tenant switching**.
- Non-existent ID to compare responses against concealed documents.
- Two records in A/B sharing the same **local document number** if schema supports it, to catch caches/queries relying solely on sequence numbers.

Each fixture needs stable IDs within test scope, created by a controlled seeder. Avoid production data or IDs containing real personal information. Use readable scenario names, though real APIs may use UUIDs.

### Establishing Expected Outcomes Before Sending Requests

Build a matrix over `subject × action × resource × tenant × context`. For the illustrative policy:

| Actor | Action | Object | Expected |
|---|---|---|---|
| Alice editor A | update | doc-A-alice draft | **ALLOW** |
| Alice editor A | update | doc-A-bob draft | **DENY** because not owner |
| Bob editor A | update | doc-A-alice draft | **DENY** because not owner |
| Carol admin A | read | doc-A-alice private | **ALLOW** per policy |
| Carol admin A | update | doc-A-alice draft | **DENY** because admin must also be owner to update |
| Alice editor A | update | doc-A-locked | **DENY** due to status |
| Frank suspended A | update | doc-A-frank | **DENY** despite valid owner/role |
| David editor B | update | doc-A-alice | **DENY** due to different tenant |
| Eve | read/update | any private A document | **DENY** |
| No token | read/update | any protected document | **401** |

**Tests must include both permitted and forbidden cases.** If all requests return 403, a suite checking only DENY could still pass even when functionality is completely broken. Positive tests act as controls confirming the seeder, authentication, routing, and policy work as intended.

## 4. Building the Oracle: Test Against Policy, Not the Code Under Test

A **test oracle** is the source determining correct outcomes. Never write tests by calling the very `canUpdateDocument` function under test and using its return value as expected: if that function is buggy, tests reinforce the bug.

Oracles should come from:

1. Authorization specifications approved by business owners and security leads.
2. An actor/action/resource/context matrix written **independently** of implementation branches.
3. Fixtures clearly expressing ownership and membership relationships.
4. System invariants: no cross-tenant access; unauthenticated subjects never ALLOW; missing mandatory conditions never open access.
5. Regression scenarios from previously discovered vulnerabilities.

A test generally must prove **three layers of outcomes**:

- **Decision/HTTP:** request is denied according to the API contract.
- **State:** data, ownership, version, membership, and ACLs remain unmodified on DENY.
- **Side effects:** no jobs, "update succeeded" outbox events, emails, cache entries for modified data, or unauthorized external calls.

Never claim side effects did not happen solely because a test asserted status 404. Query the test database using appropriate test privileges after the request.

## 5. Server-Side Check Example Before Testing Endpoints

To see where tests need to probe, consider a **faulty** implementation:

~~~typescript
// Unsafe: checks only that the user is logged in and holds the role.
async function updateDocumentUnsafe(
  principal: { userId: string; role: string },
  documentId: string,
  title: string
) {
  if (principal.role !== "editor") throw new ForbiddenError();
  return db.documents.updateById(documentId, { title });
}
~~~

Missing tenant scope, owner check, document status, and version; any editor can modify someone else's document.

A safer enforcement approach embeds conditions directly into the UPDATE statement after authentication produces a trusted principal:

~~~sql
UPDATE documents AS d
SET title = $1,
    version = version + 1
FROM tenant_memberships AS m
WHERE d.id = $2
  AND d.tenant_id = $3
  AND d.owner_id = $4
  AND d.status = 'draft'
  AND d.deleted_at IS NULL
  AND d.version = $5
  AND m.tenant_id = d.tenant_id
  AND m.user_id = $4
  AND m.status = 'active'
  AND m.role IN ('editor', 'admin')
RETURNING d.id, d.version, d.tenant_id;
~~~

Bound values:

| Parameter | Source |
|---|---|
| `$1` | Validated title |
| `$2` | Request-supplied document ID, format-validated |
| `$3` | Requested and server-verified tenant |
| `$4` | `principal.userId` from authentication |
| `$5` | Valid `expectedVersion` from client/ETag, verified at DB |

Using `expectedVersion` detects data changes between client read and write. The system can return 409 Conflict or 412 Precondition Failed depending on the HTTP contract; if zero rows are updated due to permissions or missing object, policy may return 404 to conceal existence.

**Important limitation:** this SQL statement expresses the chosen update policy, whereas real systems may have additional ACL, classification, step-up, or resource state conditions. Every permission-bearing write path must enforce **the same policy**. If the service has a separate PEP/PDP, SQL predicates serve as a defense against TOCTOU, not a replacement for full policy definitions.

## 6. API Integration Testing with TypeScript and Supertest

Below is a Jest/Vitest + Supertest style example. `createTestApplication`, `seedOwnershipFixtures`, `testDatabase`, and `testTokens` are **hypothetical test harness helpers** provided by the project. The goal is to illustrate required assertions; this is not claimed to run verbatim without a real app.

Chosen error contract for this example: protected APIs return **401** for missing authentication and **404** when an object does not exist or the caller lacks permission on that object so existence is concealed; lacking general functional permissions may return **403**. Other systems may return 403 on denial, and tests must remain consistent with the approved contract.

~~~typescript
import request from "supertest";

describe("PATCH document: object ownership authorization", () => {
  let app: any;
  let fx: OwnershipFixtures;
  let db: TestDatabase;

  beforeEach(async () => {
    db = await testDatabase.createIsolated();
    fx = await seedOwnershipFixtures(db);
    app = await createTestApplication(db);
  });

  afterEach(async () => {
    await db.close();
  });

  async function patchAs(
    token: string,
    tenantId: string,
    documentId: string,
    title: string,
    expectedVersion: number
  ) {
    return request(app)
      .patch("/tenants/" + tenantId + "/documents/" + documentId)
      .set("Authorization", "Bearer " + token)
      .send({ title, expectedVersion });
  }

  it("allows editor to update their own draft", async () => {
    const original = await db.documents.getRaw(fx.documents.aliceDraft);

    const response = await patchAs(
      fx.tokens.alice,
      fx.tenants.A,
      fx.documents.aliceDraft,
      "Owned draft edited",
      original.version
    );

    expect(response.status).toBe(200);
    const after = await db.documents.getRaw(fx.documents.aliceDraft);
    expect(after.title).toBe("Owned draft edited");
    expect(after.version).toBe(original.version + 1);
    expect(after.ownerId).toBe(fx.users.alice);
    expect(after.tenantId).toBe(fx.tenants.A);
  });

  it("denies editor updating another user's document in same tenant", async () => {
    const before = await db.documents.getRaw(fx.documents.bobDraft);

    const response = await patchAs(
      fx.tokens.alice,
      fx.tenants.A,
      fx.documents.bobDraft,
      "Unauthorized overwrite",
      before.version
    );

    expect(response.status).toBe(404);
    const after = await db.documents.getRaw(fx.documents.bobDraft);
    expect(after).toEqual(before);
    expect(response.body).not.toHaveProperty("ownerId");
    expect(response.body).not.toHaveProperty("tenantId");
  });

  it("denies document in another tenant even when ID is known", async () => {
    const before = await db.documents.getRaw(fx.documents.davidDraft);

    const response = await patchAs(
      fx.tokens.alice,
      fx.tenants.A,
      fx.documents.davidDraft,
      "Cross-tenant attempt",
      before.version
    );

    expect(response.status).toBe(404);
    expect(await db.documents.getRaw(fx.documents.davidDraft))
      .toEqual(before);
  });

  it("cannot claim ownership via request body", async () => {
    const before = await db.documents.getRaw(fx.documents.bobDraft);

    const response = await request(app)
      .patch("/tenants/" + fx.tenants.A +
             "/documents/" + fx.documents.bobDraft)
      .set("Authorization", "Bearer " + fx.tokens.alice)
      .send({
        title: "Spoof owner",
        expectedVersion: before.version,
        ownerId: fx.users.alice,
        role: "admin",
        tenantId: fx.tenants.A
      });

    // API may reject extra fields with 400/422; or ignore disallowed
    // fields and still DENY object access.
    expect([400, 404, 422]).toContain(response.status);
    expect(await db.documents.getRaw(fx.documents.bobDraft))
      .toEqual(before);
  });
});
~~~

To verify all variants with less duplication, use **table-driven tests**. Each row is an independent request; reset fixtures or use isolated database transactions so tests never depend on execution order.

~~~typescript
const cases = [
  {
    name: "Alice cannot edit Bob's document",
    actor: "alice",
    tenant: "A",
    doc: "bobDraft",
    expectedStatus: 404
  },
  {
    name: "Bob cannot edit Alice's document",
    actor: "bob",
    tenant: "A",
    doc: "aliceDraft",
    expectedStatus: 404
  },
  {
    name: "Carol admin cannot edit Alice's document if not owner",
    actor: "carol",
    tenant: "A",
    doc: "aliceDraft",
    expectedStatus: 404
  },
  {
    name: "David cannot edit tenant A document",
    actor: "david",
    tenant: "B",
    doc: "aliceDraft",
    expectedStatus: 404
  },
  {
    name: "Frank suspended cannot edit document he owns",
    actor: "frank",
    tenant: "A",
    doc: "frankDraft",
    expectedStatus: 404
  }
] as const;

test.each(cases)("$name", async (tc) => {
  const fx = await createFreshFixture();
  const before = await fx.db.documents.getRaw(fx.documents[tc.doc]);

  const response = await request(fx.app)
    .patch("/tenants/" + fx.tenants[tc.tenant] +
           "/documents/" + fx.documents[tc.doc])
    .set("Authorization", "Bearer " + fx.tokens[tc.actor])
    .send({ title: "Not allowed", expectedVersion: before.version });

  expect(response.status).toBe(tc.expectedStatus);
  expect(await fx.db.documents.getRaw(fx.documents[tc.doc]))
    .toEqual(before);
});
~~~

The two snippets above are **illustrative examples assuming a test harness**. In a real project, clean up fixtures in `afterEach`/`finally` blocks and standardize token, role, and version names; never use production tokens in tests.

## 7. ID- and Object-Swapping Variants

Often the most important test case is **horizontal access**: identical functional permissions while swapping the object ID to another user's.

Example:

~~~http
PATCH /tenants/tenant-A/documents/doc-A-alice
Authorization: Bearer <alice-token>

{"title":"Valid change"}
~~~

Then change **only one variable**:

~~~http
PATCH /tenants/tenant-A/documents/doc-A-bob
Authorization: Bearer <alice-token>

{"title":"Should be denied"}
~~~

Even though both requests use the editor role, the API must deny the second request. Additional variants to cover:

- **URL path:** `/documents/{id}`, `/projects/{projectId}/documents/{id}`.
- **Query parameter:** `?documentId=...`, `?owner=...`.
- **JSON body:** `{"documentId":"..."}`, list of IDs in batches.
- **GraphQL:** swapping `id` in node queries/mutations, `ownerId`, and nested inputs.
- **Webhook/job:** swapping object IDs inside payloads passed to workers.
- **Export/download:** swapping reportId, fileId, attachmentId, signed URLs, or source record IDs.
- **Search/list:** deliberately choosing filters or sorts that could expose another user's records.
- **Nested route:** mixing Alice's project with Bob's document; endpoints must check the **true relationship**, never trusting ID pairs in URLs.

Do not test only `GET`. Actions like `update`, `delete`, `share`, `approve`, `transferOwnership`, and `export` have different consequences and may traverse different services.

## 8. Ownership and Tenant: Two Layers Must Both Hold

A user might own a document yet no longer hold a valid membership in that tenant. Another user might hold the admin role in A, not in B. Tests must isolate both dimensions.

| Actor/Object Relationship | Same Verified Tenant? | Owner? | Expected for Owner-Only Action |
|---|---|---|---|
| Active editor A → own doc in A | Yes | Yes | ALLOW if ABAC passes |
| Active editor A → someone else's doc in A | Yes | No | DENY |
| Active editor A → own doc in B, requesting tenant A | No | Yes | DENY |
| Active admin A → someone else's doc in B | No | No | DENY |
| User left tenant A → doc in A previously owned | No active membership | Yes | DENY |
| Editor A → locked doc in A | Yes | Yes | DENY due to status |
| Unauthenticated user → doc on public endpoint requiring auth | No principal | Possibly undefined | 401 |

Specifically, an `ownerId` stored on an object does not prove the owner retains access after their tenant membership is revoked. Policies may mandate that owners lose access upon leaving an organization; tests must verify that rule.

**Testing deceptive paths:** send `/tenants/A/documents/{id-belonging-to-B}`. The server must not trust `/tenants/A` to treat object B as belonging to A. Repositories should query with `WHERE tenant_id = verifiedTenantId` or an equivalent mechanism.

## 9. RBAC, ABAC, ACLs, and Ownership Must Be Tested Independently

An ALLOW case typically consists of multiple AND conditions. Write **one negative test per condition**:

| Policy Condition | Typical Negative Case |
|---|---|
| Active membership | Change `status` to suspended |
| Role in allowed set | Change editor to reader |
| Correct owner | Change `owner_id` to someone else |
| Correct tenant | Move document to another tenant |
| Draft resource | Change `status` to locked/published |
| Not soft-deleted | Set `deleted_at` to non-null |
| Within delegation expiry | Set `expiresAt` in the past |
| Valid ACL group | Remove actor from group or revoke share |
| Sufficient assurance level for action | Revoke step-up proof or supply proof from another action |

**Never bundle all failing conditions into one test.** If role, owner, and tenant are all wrong at once, the test proves only that "at least one guard blocked it," not that each guard exists.

For ACLs, a non-owner might legitimately hold `document.read`; read tests should ALLOW per that grant. Then attempt `document.update` when the grant only allows read to ensure **edit rights are not inferred from read rights**.

For ABAC, never rely on `classification`, `ownerId`, or `resourceStatus` from the request body as proof; tests send spoofed values to verify the server distrusts them.

## 10. Nested Ownership, Parent–Child, and Inherited Permissions

Not every API directly modifies a top-level document. Actions may target comments, attachments, or items inside a project:

~~~text
Tenant A
  Project 8
    Document 21 (owner Alice)
      Comment 51 (author Bob)
      Attachment 7
  Project 9
    Document 34 (owner Bob)
~~~

An endpoint:

~~~http
DELETE /tenants/A/projects/8/documents/21/comments/51
~~~

should not check only whether Alice owns the document and assume Alice can delete all comments. The policy may define that **only the comment author** or a moderator can delete it. Conversely, checking that Bob authored the comment is still insufficient if the comment belongs to another document/tenant and the user no longer holds membership.

Cases to test:

1. **Valid child ID, wrong parent ID:** send comment 51 under document 34.
2. **Valid parent, child in different tenant:** enforce tenant relationships in the database.
3. **Parent owner differs from child author:** do not conflate the two forms of ownership.
4. **Parent locked/deleted:** does policy still permit modifying children?
5. **Moved between projects/folders:** permissions from the new parent apply immediately, not stale cached parent relationships.
6. **Inherited grants:** grants from a parent folder apply only to the actual subtree and within valid durations.

Example repository query binding relationships:

~~~sql
SELECT c.id
FROM comments AS c
JOIN documents AS d
  ON d.id = c.document_id
 AND d.tenant_id = c.tenant_id
JOIN tenant_memberships AS m
  ON m.tenant_id = d.tenant_id
 AND m.user_id = $1
 AND m.status = 'active'
WHERE c.id = $2
  AND d.id = $3
  AND d.tenant_id = $4
  AND c.author_id = $1
  AND c.deleted_at IS NULL;
~~~

This query illustrates author-only and active membership conditions, not a rule suitable for all products. If policy permits moderators to delete comments or restricts document states, add corresponding predicates in the PDP/repository and test them separately.

## 11. Batch, List, Search, Count, and Export: Never Skip Object-Level Checks

An API can handle single objects accurately yet fail on lists or batches.

**Dangerous batch update:**

~~~json
{
  "documentIds": ["doc-A-alice", "doc-A-bob", "doc-B-david"],
  "status": "archived"
}
~~~

If the server checks only the first element and updates all IDs, a single request bypasses ownership and tenant isolation. Tests must verify business semantics:

- **All-or-nothing:** if one ID is unauthorized, no objects are updated.
- **Partial success:** update only the permitted subset and return per-ID outcomes per contract without revealing hidden objects.
- **Asynchronous batch:** dispatched jobs must also check permissions at execution time per policy rather than trusting stale decisions.

Inspect **the state of every record after the request**, not merely the overall status or updated count.

**List/search/count/export** must apply permission filters before pagination, counting, caching, or generating files. A list returning only Alice's documents whose total count reports the entire tenant still leaks unauthorized information.

Illustrative scoped query for readable documents:

~~~sql
SELECT d.id, d.title
FROM documents AS d
JOIN tenant_memberships AS m
  ON m.tenant_id = d.tenant_id
 AND m.user_id = $1
 AND m.status = 'active'
WHERE d.tenant_id = $2
  AND d.deleted_at IS NULL
  AND (
    d.owner_id = m.user_id
    OR d.visibility = 'tenant'
    OR m.role = 'admin'
  )
ORDER BY d.id
LIMIT $3 OFFSET $4;
~~~

At larger scales, cursor pagination may be used; cursors and counts still require scoping. If policies include groups/ACLs/ABAC, SQL must reflect them accurately and filters must not introduce drift as data changes.

## 12. Verifying Side Effects, Audits, and Error-Message Protection

A strong DENY test does not stop at `response.status`.

~~~typescript
it("does not emit success events on unauthorized update", async () => {
  const fx = await createFreshFixture();
  const before = await fx.db.documents.getRaw(fx.documents.bobDraft);
  const beforeEvents = await fx.db.outbox.countForDocument(
    fx.documents.bobDraft
  );

  const response = await request(fx.app)
    .patch("/tenants/" + fx.tenants.A +
           "/documents/" + fx.documents.bobDraft)
    .set("Authorization", "Bearer " + fx.tokens.alice)
    .send({ title: "Forbidden update", expectedVersion: before.version });

  expect(response.status).toBe(404);
  expect(await fx.db.documents.getRaw(fx.documents.bobDraft))
    .toEqual(before);
  expect(await fx.db.outbox.countForDocument(fx.documents.bobDraft))
    .toBe(beforeEvents);
});
~~~

If the product audits deny decisions, an `authorization.DENY` event may be recorded; tests must not confuse **legitimate denial audits** with **successful business update events**. Separate eventType/outcome clearly.

Side effects to verify depending on the feature include: primary tables, auxiliary tables, ACLs, versions, Redis/caches, outbox, emails/notifications, file/object storage, job queues, and external APIs. For systems outside transactions, test rollback/compensation mechanisms or ensure the PEP blocks **before** making external calls.

**403 or 404?** HTTP allows 404 to hide resource existence. Choose according to the endpoint contract; never let status/body differences accidentally confirm that a private ID exists. Compare responses between **non-existent ID** and **unauthorized ID** for shape and disclosed fields. Response times do not need to be strictly identical, but check for large differences that could create a timing oracle.

**401** is reserved for missing valid authentication; APIs using Bearer challenges must handle the `WWW-Authenticate` header per specification. A user with a valid token who lacks object permissions should not be treated as "unauthenticated."

## 13. Concurrency, TOCTOU, and Ownership Transfer

Checking `owner_id` on read and writing later creates a **time-of-check/time-of-use (TOCTOU)** race:

~~~text
T0: Alice is currently the owner of doc-21.
T1: Request A checks update permission → ALLOW.
T2: Request B transfers ownership of doc-21 to Bob and commits.
T3: Request A updates doc-21 using SQL with only WHERE id = ... .
T4: Alice modifies a document she no longer owns.
~~~

The defense is **binding owner, tenant, status, and version in the UPDATE statement**, or using appropriate transactions/locking. Integration tests must create controlled interleavings rather than relying on random `sleep` delays.

Example test strategy:

1. Seeder creates a document owned by Alice, version 3.
2. Transaction A starts and reads metadata, pausing right before UPDATE at a test synchronization point.
3. Transaction B transfers ownership to Bob and increments version, then commits per ownership management policy.
4. Resume A; UPDATE requiring `owner_id = Alice` and `version = 3` must affect **0 rows**.
5. Verify the title is unchanged, owner is Bob, and no `document.updated` event came from A.
6. Reverse commit order to test both valid paths and consistent results.

Use barriers/latches in repository test adapters or proper transaction orchestration. **Never test only a single sequential flow** and assume race protection is proven.

### Permission Revocation and Caches

A cached `canEdit(alice, doc-21)=true` must not act as permanent permission. Tests should:

- Warm the cache with a valid request from Alice.
- Revoke membership, change ownership, or update ACLs via a valid admin request.
- Resend Alice's request.
- Verify denial per the system's revocation guarantee, with no updates occurring.
- Repeat across service instances if L1/L2 caches exist, and with both cold and hot caches.

A short TTL **does not prove immediate revocation**. If policy demands immediate enforcement, write-time permissions must come from authoritative sources/revisions or database conditions.

## 14. Property-Based Testing and Mutation Testing for Ownership

Beyond fixed examples, **invariants** can generate many states:

~~~text
P1: Never ALLOW document.update if resource.tenantId != verifiedTenantId.
P2: Never ALLOW document.update if resource.ownerId != actor.id.
P3: Never ALLOW document.update if membership is not active.
P4: Never ALLOW document.update if role is not in editor/admin.
P5: Never ALLOW document.update if status != draft.
P6: Missing resource or required authorization attribute => DENY.
P7: DENY => no data mutated and no success update event emitted.
~~~

These invariants apply to **this lesson's illustrative policy**. If a system lets admins edit any document or supports delegated editors, adjust P2 to match the policy before running.

Use property-based testing libraries to generate tenants, actors, owners, roles, and statuses across many combinations. However, tests must never use **the implementation under test** as the oracle. Pseudocode example:

~~~typescript
for (const scenario of generatedOwnershipScenarios()) {
  const expectedAllow =
    scenario.authenticated &&
    scenario.membershipActive &&
    scenario.membershipTenantId === scenario.resourceTenantId &&
    scenario.requestedTenantId === scenario.resourceTenantId &&
    scenario.actorId === scenario.ownerId &&
    ["editor", "admin"].includes(scenario.role) &&
    scenario.status === "draft" &&
    !scenario.deleted;

  const result = await exerciseUpdateEndpoint(scenario);
  assertAuthorizationAndState(result, expectedAllow);
}
~~~

**Mutation testing:** intentionally (on a test branch, never production) remove a guard such as `owner_id = principal.userId`, `tenant_id`, or `membership.status=active`. A good suite must turn **red** when these guards are removed. If removing the owner check leaves tests green, the suite likely lacks a case with two users in the same tenant and role but different owners.

**Differential testing:** if a policy engine and repository express permissions differently, compare policy decisions against scoped query results on the same fixtures. Discrepancies indicate drift requiring analysis; do not assume either the PDP or SQL is always right.

## 15. Layered Testing Checklist

| Layer | What Should Be Tested? |
|---|---|
| **Policy unit test** | Valid actor/role/owner/tenant/status → ALLOW; each violated condition → DENY |
| **Service test** | Service distrusts `ownerId`/role from body; decides from real data |
| **Repository integration** | Queries/UPDATEs enforce tenant/owner/status/version; no bypass via direct calls |
| **HTTP API integration** | Swap ID/tenant/user; `401/403/404` match contract; zero side effects |
| **GraphQL/resolver** | Node IDs, nested mutations, and lists do not bypass ownership |
| **Background/export** | Workers use service principals and delegated permissions/tenants |
| **Cache** | Warm with owner then try non-owner, revoke, change tenant and owner |
| **End-to-end** | UI may hide controls, yet APIs independently enforce permissions |
| **Audit/monitoring** | Denials logged as needed, no false success events, no token/PII leaks |

**Never mock out all authorization in integration tests**, as doing so prevents testing the PEP/PDP or query scoping themselves. Mock external services if needed, while keeping auth contexts, policies, memberships, and test databases realistic enough for the test's goal.

## 16. Comprehensive Regression Matrix

Combine common requirements to avoid missed coverage:

| # | Scenario | Expected Result |
|---|---|---|
| 1 | Alice reads/updates her own draft in the right tenant | ALLOW per policy |
| 2 | Alice updates Bob's draft in same tenant, same role | DENY, no DB change |
| 3 | Bob updates Alice's draft in same tenant | DENY, no DB change |
| 4 | Admin reads private document within tenant | ALLOW per policy |
| 5 | Admin updates unowned private document | DENY per update policy |
| 6 | Alice updates tenant B document using a guessed ID | DENY, no tenant B disclosure |
| 7 | Alice is owner yet tenant membership is revoked | DENY |
| 8 | Reader who is owner tries updating draft | DENY due to role |
| 9 | Editor who is owner tries updating locked/published document | DENY due to ABAC |
| 10 | Soft-deleted document | DENY, not resurrected |
| 11 | Caller alters `ownerId`/`role` in body | No permissions granted from spoofed fields |
| 12 | Caller mixes `projectId` A with `documentId` from B | DENY; never trust standalone IDs ignoring parent |
| 13 | Caller swaps `commentId` to someone else's comment | DENY per author/ACL policy |
| 14 | Alice's list/search API after Bob creates a private document | Bob's document hidden; accurate count |
| 15 | Batch containing one unowned ID | Forbidden ID not modified; semantics match contract |
| 16 | Retrying a DENY request multiple times | Zero successful side effects |
| 17 | Ownership transfers from Alice to Bob during Alice's update | No wrongful write via stale ALLOW |
| 18 | Role or membership revoked after cache warm | Subsequent request per revocation guarantee must DENY |
| 19 | Missing, invalid, or expired token | Appropriate 401/challenge, operation not executed |
| 20 | PDP/membership store outage | Fail closed; do not serve stale cached ALLOW |
| 21 | Export/file download via direct URL | No out-of-scope downloads, even with leaked URLs |
| 22 | 404 due to non-existence vs. insufficient permissions | Does not disclose existence via body/metadata |
| 23 | GraphQL node query/mutation for someone else's item | No owner bypass via resolver |
| 24 | Background job running after actor's permissions changed | Evaluated per execution-time policy |
| 25 | Audit of denied request | Safe reason recorded if required, no "updated" event emitted |

Organize tests by **action**, **scope**, and **execution path**. A document management API could still suffer privilege escalation on attachment uploads even when `PATCH` document is secure; every object access point must be covered.

## 17. Procedure When an Ownership Test Fails

When a test proves a user can operate on another user's object:

1. **Confirm in a test environment** using synthetic data; never touch real documents.
2. **Identify the missing PEP check**: controller, service, repository, worker, cache, signed URL, or GraphQL resolver.
3. **Pinpoint the missing condition**: owner, tenant, role, ACL, status, or version.
4. **Fix enforcement on the server**; prefer query scoping/conditional mutations at the data boundary.
5. **Add a regression test** preserving the actor and object as a negative case; add an ALLOW control case.
6. **Check sibling paths**: GET, PATCH, DELETE, share, export, batch, search, and background jobs.
7. **Assess potential past exploitation** via access-controlled logs/audits; never assume zero impact without checking.
8. **Deploy with change/release controls** and monitor abnormal denial signals afterward.

Never "fix" the issue by merely changing the response status to 404. If the database still updates or contents remain cached/accessible via other paths, the vulnerability is not fixed.

## 18. Checklist Before Certifying Ownership Testing

- [ ] At least two users in the **same tenant and same role but different owners**, plus at least two tenants.
- [ ] Clear specification of which actions require owner, role, ACL, group, tenant, and ABAC attributes.
- [ ] Every ALLOW case has corresponding DENY cases changing only one condition at a time.
- [ ] Tests use principals from real authentication; never trust `userId`, `role`, or `ownerId` in request bodies.
- [ ] Swap object IDs in paths, queries, bodies, GraphQL, batches, jobs, and downloads/exports.
- [ ] Test nested resources and parent–child relationships, not just standalone object IDs.
- [ ] Assert **unchanged state and zero side effects** after DENY requests.
- [ ] Verify list/search/count/preview/cache endpoints never expose unauthorized objects.
- [ ] Verify `401/403/404` status codes per contract without disclosing existence.
- [ ] Test role revocation, ownership transfer, stale data, versioning, and concurrency.
- [ ] Include integration tests against a real database/PEP and mutation tests for each guard condition.
- [ ] Run regression tests in CI so policy or repository changes never reintroduce BOLA/IDOR.

### Self-Check

1. Why does a test proving "Alice can edit Alice's document" fail to prove ownership authorization works?
2. Alice and Bob both hold the editor role in tenant A. When Alice edits Bob's document, what must the test check besides status?
3. If Carol is admin in A but the document resides in tenant B, which condition must block the request?
4. A document has `owner_id=Alice`, yet Alice's tenant membership was removed. Should this ALLOW under the sample policy?
5. Why can `ownerId` in a JSON body never serve as proof of ownership?
6. Why must list/count and batch updates have dedicated ownership tests?
7. What must a concurrency test do to prove Alice cannot edit a document after ownership has been transferred to Bob?
8. If the server returns 404 yet emits a `document.updated` event or writes data, does the test PASS?
9. How can you verify that your test suite actually catches the removal of `d.owner_id = principal.userId`?

**Takeaway:** Object ownership testing verifies **actual permissions per object**, not isolated token or role checks. A secure system verifies subject–action–resource–context on the server, simultaneously enforces tenant and ownership/ACL/ABAC checks, prevents side effects on DENY, and maintains regression tests against BOLA/IDOR across every access path.
