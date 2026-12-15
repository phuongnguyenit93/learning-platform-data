# Pagination authorization — Safe authorization for paginated APIs

In the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module, authorization is decided by **subject**, **action**, **resource**, and **context**. The **Pagination authorization** lesson in the **API authorization** chapter addresses a subtle flaw in list APIs: a system may enforce permissions properly when opening *one* document, yet still leak unauthorized documents, counts, or object existence when **paginating**.

Suppose Alice is allowed to view only documents she owns or that are shared with her in `org_a`. An API `GET /documents?page=2` fetches 20 records from the database first and then strips records Alice cannot see. The result may have fewer than 20 items, `totalCount` still counts confidential data, `hasNextPage` depends on hidden records, or the cursor points to a document Alice is not supposed to know about. **Hiding records in the UI does not fix any of these problems.**

> **Core principle:** You must determine the **set of resources the principal is authorized to know about/read for the list action**, and only then compute **ordering, pagination, counts, and metadata**. `items`, `totalCount`, `hasNextPage`, `nextCursor`, search metadata, and response caches must all reflect **the same verified authorization scope**.

The program models a multi-tenant SaaS with private documents, applying RBAC for list permissions, ACL/owner for per-document metadata viewing, ABAC conditions, and server-side PEPs. TypeScript/SQL examples are kept concise for learning; production implementations must integrate with your system's full policies and schemas.

## 1. Learning objectives

After this lesson, learners will be able to:

1. Explain why **checking permissions after `LIMIT/OFFSET`** causes skew, leaks, and inconsistent pagination behavior.
2. Distinguish permission to **list a collection** from permission to **view each resource and each field**.
3. Design APIs that compute `items`, `nextCursor`, `hasNextPage`, and `totalCount` strictly from the authorized dataset.
4. Compare **offset pagination** with **keyset/cursor pagination** under authorization and mutating data.
5. Protect cursors against tampering, reuse across wrong principal/tenant/filter/action, and revoked permissions.
6. Combine tenant isolation, row-level/object-level policies, ACL/ReBAC, ABAC, database RLS, and field-level DTOs.
7. Handle revocation, membership changes, races, caching, and cross-page consistency requirements.
8. Write negative, positive, property-based, and concurrency tests to catch BOLA/IDOR, metadata leaks, and pagination bugs.

## 2. Illustrative data model and policy

A document management app for two organizations:

| Tenant | Principal | Document | Characteristics |
| --- | --- | --- | --- |
| `org_a` | Alice | `doc_a1` | Owned by Alice, active |
| `org_a` | Bob | `doc_a2` | Owned by Bob, not shared with Alice |
| `org_a` | Bob | `doc_a3` | Owned by Bob, Alice granted metadata read |
| `org_a` | Alice | `doc_a4` | Owned by Alice, archived |
| `org_b` | Lan | `doc_b1` | Private, only principals granted in B |
| `org_b` | Lan | `doc_b2` | Private, contains marker `TENANT_B_TEST_ONLY` |

**Assumed** policy:

- Alice has active membership in `org_a` and permission `document:list` scoped to tenant A.
- Every returned item must also satisfy `document:read-metadata`: **owner** or a direct allow grant; an active explicit deny for the same action overrides allow.
- Only `active`, non-deleted documents in the right tenant participate in the list.
- `document:read-metadata` **does not** automatically permit downloading `document:read-content` or viewing ACLs.
- An `admin@org_b` role, if Alice holds one, does not unconditionally open `org_a`; every role and grant is evaluated in its exact scope.
- In the SQL examples, only owner and direct user grants are modeled; groups, project inheritance, and cross-tenant sharing need dedicated policy extensions.

Under this policy, the list Alice sees in tenant A contains `doc_a1` and `doc_a3`; **never** `doc_a2`, `doc_a4`, or B's documents. Not only `items`, but `totalCount` and `hasNextPage` must also be derived from that **authorized** set.

### Two privilege levels easily confused

```text
document:list@org_a
   -> permitted to call collection-browsing operation in A.

document:read-metadata@doc_a3
   -> permitted to see doc_a3 inside the collection.

document:read-content@doc_a3
   -> separate permission, NOT automatically inferred from the two above.
```

A product might not have a separate `document:list` permission. In that case, policy must explicitly define how collection entry is decided. **Never let a list endpoint default to "any valid token sees every row."**

## 3. Forms of data leaked during pagination

| Returned surface | Risk if not properly authorized | Required protection |
| --- | --- | --- |
| `items[]` or `nodes[]` | Exposes out-of-ACL/tenant documents | Object-level filtering |
| `title`, `ownerEmail`, `classification` | Exposes sensitive fields inside items | Field-level projection |
| `totalCount` | Reveals count of confidential documents | Count authorized set or omit |
| `hasNextPage` | Infers hidden records remain | Lookahead on authorized set |
| `nextCursor` and `endCursor` | Leaks ID, timestamp, or position of forbidden record | Cursor based only on authorized items; protect token |
| `links.next`, `Link` header | URL contains unauthorized ID/filter/tenant | Metadata under same scope |
| `pageCount`, `lastPage` | Reveals size of unauthorized list | Compute only on authorized set |
| Facets/histograms | Reveals statuses, labels, owners of hidden data | Authorization-aware aggregates |
| `ETag`, cache hits, response size | Probes changes in unauthorized data | Scoping/consistency and side-channel reduction |
| Search suggestions/ranking | Leaks document names/keywords of other tenants | Authorization-aware search |

**Metadata leakage is still an authorization leak.** For example, `totalCount=124` when Alice has only two permitted documents leaks information about private items in the collection, even if `items` ends up with just two rows.

## 4. Anti-pattern: fetching a page first and filtering ACLs afterward

```ts
// WRONG: SQL applies LIMIT/OFFSET before checking object permissions.
const raw = await db.documents.findMany({
  where: { tenantId: requestedTenantId },
  skip: page * pageSize,
  take: pageSize
});

const visible: Document[] = [];
for (const doc of raw) {
  if (await canReadMetadata(actor, doc)) visible.push(doc);
}

return {
  items: visible,
  totalCount: await db.documents.count({
    where: { tenantId: requestedTenantId }
  }),
  hasNextPage: raw.length === pageSize
};
```

This snippet has **multiple** flaws:

1. Client-supplied `requestedTenantId` is not verified as a tenant the actor may access.
2. `totalCount` counts every document in the tenant, including private documents.
3. `hasNextPage` is computed from raw rows, signaling whether hidden documents remain.
4. `visible` is often shorter than `pageSize`; Alice might click through many empty pages before hitting her two authorized documents.
5. Paginating with `skip` over the raw set makes item positions depend on data Alice cannot see.
6. Filtering ACLs post-query reads/transfers sensitive data into the application layer before necessary controls run.
7. If a document's order or ACL shifts between requests, results easily miss, duplicate, or leak metadata.

**The fix is not merely changing `totalCount`.** You must ensure `items`, ordering, `hasNextPage`, and cursors all derive from the **same authorized set**.

## 5. Authorizing before paginating: the standard model

Let:

- `R` be the initial set of documents in the system.
- `T(actor)` be documents belonging to the tenant the actor may browse in this request.
- `A(actor, action, context)` be documents satisfying object-level/relationship/ABAC/deny rules.
- `F` be permitted business filters.
- `Order` be the explicitly defined ordering.

Conceptual pagination result:

```text
AuthorizedSet = R
  INTERSECT TenantScope(actor)
  INTERSECT ObjectPermission(actor, document:read-metadata)
  INTERSECT EffectiveResourceState
  INTERSECT AllowedBusinessFilters

Page = LimitAndCursor(Order(AuthorizedSet))

totalCount = Count(AuthorizedSet)                 (if API supports it)
hasNextPage = Exists(AuthorizedSet after Page)
nextCursor = Position(last authorized item)      (if next page exists)
```

This ordering is a **logical model**. The DB planner/indexes can optimize execution differently as long as results and security controls are equivalent. Avoid implementing code that "runs a raw `LIMIT` query and strips items in JavaScript".

### PEP/PDP/PIP flow

```mermaid
flowchart TD
    A["GET /tenants/org_a/documents?limit=20&cursor=..."] --> B["PEP authenticates principal"]
    B --> C["Verify document:list in tenant"]
    C -->|"Deny"| Z["403/404 without leaking collection"]
    C -->|"Indeterminate"| X["503 fail closed"]
    C -->|"Permit"| D["Validate filter/sort/pageSize/cursor"]
    D --> E["Repository/PIP builds metadata-readable document set"]
    E --> F["Apply tenant + ACL/ReBAC + ABAC + explicit deny"]
    F --> G["Stable ORDER BY + cursor predicate + LIMIT n+1"]
    G --> H["Project permitted DTO fields"]
    H --> I["Return items, hasNextPage, nextCursor; optional count"]
```

The **collection gate** (`document:list`) and **row-level gate** (`document:read-metadata`) do not replace each other. Middleware checking only route call role while skipping per-item ACLs remains an object-level authorization vulnerability.

## 6. Concrete example: paginating after excluding forbidden documents

Suppose documents are sorted newest → oldest:

| Raw rank | Document | Does Alice have metadata read permission? |
| --- | --- | --- |
| 1 | `doc_a9` | No |
| 2 | `doc_a8` | Yes |
| 3 | `doc_a7` | No |
| 4 | `doc_a6` | Yes |
| 5 | `doc_a5` | Yes |
| 6 | `doc_a4` | No |
| 7 | `doc_a3` | Yes |

With `pageSize=2`, the authorized set is `[doc_a8, doc_a6, doc_a5, doc_a3]`:

| Page | `items[]` | `hasNextPage` | Next cursor |
| --- | --- | --- | --- |
| 1 | `doc_a8, doc_a6` | `true` | After `doc_a6` |
| 2 | `doc_a5, doc_a3` | `false` | `null` |

If `LIMIT 2` is applied before authorization, page 1 has only `doc_a8`; page 2 has `doc_a6`; `hasNextPage` from the raw two rows of page 1 claims "more data exists" even when the user sees none. That is **wrong for both UX and permission boundaries**.

**Never pad pages with unauthorized data.** If Alice may read only one document across the entire collection, the API must return one item and `hasNextPage=false`, never trying to fill `pageSize` with forbidden records.

## 7. Offset pagination: permission-correct yet limited

Familiar endpoint:

```http
GET /api/tenants/org_a/documents?page=3&pageSize=20
Authorization: Bearer <session>
```

Offset pagination uses `ORDER BY ... LIMIT ... OFFSET ...`. If the **authorization WHERE clause** is accurate, offset can still be scope-safe:

```sql
-- Illustrative SQL structure; :verified_tenant_id never comes straight from client.
SELECT d.id, d.title, d.created_at
FROM documents d
WHERE d.tenant_id = :verified_tenant_id
  AND d.deleted_at IS NULL
  AND (
    d.owner_id = :verified_principal_id
    OR EXISTS (
      SELECT 1
      FROM document_grants g
      WHERE g.tenant_id = d.tenant_id
        AND g.document_id = d.id
        AND g.principal_id = :verified_principal_id
        AND g.action = 'document:read-metadata'
        AND g.effect = 'allow'
        AND g.revoked_at IS NULL
    )
  )
ORDER BY d.created_at DESC, d.id DESC
LIMIT :page_size OFFSET :authorized_offset;
```

For full policy accuracy, add active document status, grant expiry, explicit denies, groups/ReBAC, classification, and related rules. This example proves only that **WHERE permissions must precede pagination**.

### Limitations of offset

- Large `OFFSET` can create expensive queries; bound `page`/`pageSize` and resources.
- When documents are inserted/deleted/re-permissioned between two requests, offset positions shift, causing users to see duplicates or skipped items.
- Without a deterministic sort/tie-breaker, even a static dataset can yield ambiguous ordering.
- Never compute `authorized_offset` against raw document counts and check ACLs afterward.

Offset is **not inherently less secure** than cursors; what ensures safety is the **authorized set** and metadata. Keyset/cursors usually suit large lists better, yet carry their own risks.

## 8. Keyset pagination and deterministic total ordering

With keyset pagination, the next page starts **after the last sort key of the previous page**, instead of offsetting over all rows.

Choose an ordering:

```sql
ORDER BY d.created_at DESC, d.id DESC
```

`created_at` can collide, so `id` acts as a unique **tie-breaker** within the tenant. For DESC order, the keyset condition for the next page is:

```sql
AND (
  d.created_at < :last_created_at
  OR (
    d.created_at = :last_created_at
    AND d.id < :last_id
  )
)
```

If data types/orderings involve `NULL` fields, collations, or other sort directions, adjust the keyset predicate accordingly. Ordering must be **unique, stable, and consistent with DB data types**. `lastCreatedAt` in the cursor must preserve **exact DB timestamp precision**: if the DB stores microseconds while code converts through a JavaScript `Date` truncating to milliseconds, the keyset comparison can skip or duplicate documents at page boundaries. Use a lossless canonical representation (or repository-issued cursor position) and test colliding timestamps.

### Example from the authorized list

```text
Authorized rows ORDER BY created_at DESC, id DESC:
  doc_a8 (2026-11-28 12:00, a8)
  doc_a6 (2026-11-28 11:00, a6)
  doc_a5 (2026-11-27 08:00, a5)
  doc_a3 (2026-11-26 09:00, a3)

Page size 2:
  Page 1: doc_a8, doc_a6
  Cursor: (2026-11-28 11:00, a6)
  Page 2: doc_a5, doc_a3
```

**Never treat client-sent `lastId=doc_a6` as proof of access.** Cursors only mark position; on every request the server still verifies principal/tenant and filters the current row set.

## 9. `pageSize + 1` lookahead must run on the authorized set

A common pattern to compute `hasNextPage`:

```text
requestedPageSize = 20
queryLimit = requestedPageSize + 1 = 21

authorizedRows = query 21 rows WITHIN authorized set
items = first 20 authorizedRows
hasNextPage = authorizedRows.length > 20
nextCursor = hasNextPage ? cursor(last(items)) : null
```

**Wrong:** querying 21 rows without ACLs, filtering down to 5 rows, yet computing `hasNextPage` from the raw row count. **Right:** lookahead counts only rows satisfying authorization and request filters.

This ensures `hasNextPage` does not disclose **unauthorized row counts** via API logic. In practice, also consider query-timing side channels and related aggregate endpoints if the threat model requires it.

## 10. Full illustrative SQL: filtering ACL, deny, tenant, and state before `LIMIT`

Assuming tables:

```text
documents:
  tenant_id, id, owner_id, title, created_at,
  status, deleted_at, authz_version

document_grants:
  tenant_id, document_id, principal_id, action,
  effect, revoked_at, expires_at

tenant_memberships:
  tenant_id, principal_id, active, role, authz_version
```

The server has verified the principal and `document:list` permission for the tenant, and runs the list query under a **restricted DB role**:

```sql
-- Conceptual PostgreSQL. Excludes groups/ReBAC or complex ABAC.
-- :last_created_at = NULL for first page; :limit_plus_one = pageSize + 1.
SELECT
  d.id, d.tenant_id, d.title, d.created_at, d.authz_version
FROM documents AS d
WHERE d.tenant_id = :verified_tenant_id
  AND d.status = 'active'
  AND d.deleted_at IS NULL

  -- Metadata view right: owner or unexpired allow grant.
  AND (
    d.owner_id = :verified_principal_id
    OR EXISTS (
      SELECT 1
      FROM document_grants AS g
      WHERE g.tenant_id = d.tenant_id
        AND g.document_id = d.id
        AND g.principal_id = :verified_principal_id
        AND g.action = 'document:read-metadata'
        AND g.effect = 'allow'
        AND g.revoked_at IS NULL
        AND (g.expires_at IS NULL OR g.expires_at > CURRENT_TIMESTAMP)
    )
  )

  -- Explicit deny applies even to owner, per illustrative deny-overrides policy.
  AND NOT EXISTS (
    SELECT 1
    FROM document_grants AS gd
    WHERE gd.tenant_id = d.tenant_id
      AND gd.document_id = d.id
      AND gd.principal_id = :verified_principal_id
      AND gd.action = 'document:read-metadata'
      AND gd.effect = 'deny'
      AND gd.revoked_at IS NULL
      AND (gd.expires_at IS NULL OR gd.expires_at > CURRENT_TIMESTAMP)
  )

  -- Keyset condition for same DESC order; applies only when cursor present.
  AND (
    :last_created_at IS NULL
    OR d.created_at < :last_created_at
    OR (
      d.created_at = :last_created_at
      AND d.id < :last_id
    )
  )
ORDER BY d.created_at DESC, d.id DESC
LIMIT :limit_plus_one;
```

### Explaining the constraints

1. `verified_tenant_id` comes from a tenant where the actor holds `document:list`, **never trusting body/header**.
2. `verified_principal_id` comes from the authentication layer.
3. `EXISTS` checks grants without **multiplying document rows** when multiple grants exist.
4. `NOT EXISTS` implements direct user deny-overrides per the illustrative policy.
5. `expires_at` and `revoked_at` must be checked; expired grants do not yield allow.
6. `status/deleted_at` prevents invalid documents from entering the collection.
7. `ORDER BY` includes a tie-breaker so keyset ordering is deterministic.
8. `LIMIT` sits **after predicates**; fetches `pageSize+1` strictly from the permitted set.

**Never use this SQL verbatim** if real policy involves groups, inherited ACLs, relationship graphs, clearance, classification, legal holds, other-scoped document denies, or cross-tenant sharing. Those conditions must be evaluated **inside the authorized set or an equivalent decision source**, never silently dropped during listing.

### Why use `EXISTS` instead of a plain `JOIN`?

A single document can have multiple grants. If a query `JOIN document_grants` and applies `LIMIT` over joined rows, one document appears multiple times, distorting page size, `totalCount`, and `hasNextPage`. `EXISTS` checks relationships without inflating row counts. When a JOIN is unavoidable, verify `DISTINCT`/grouping and ordering so **each resource appears as exactly one item**.

## 11. `totalCount` and `pageCount`: not always appropriate to return

An endpoint might return:

```json
{
  "items": [
    {"id":"doc_a8","title":"Document 8"},
    {"id":"doc_a6","title":"Document 6"}
  ],
  "pageInfo": {
    "hasNextPage": true,
    "nextCursor": "opaque-server-issued-cursor"
  },
  "totalCount": 4
}
```

`totalCount=4` is valid only if it counts the **four documents the actor is permitted to know about in that scope/query**, not all documents across the tenant or system.

### Three valid API designs

| Design | When suitable | Constraints |
| --- | --- | --- |
| Return exact `totalCount` | UI needs numbered pages | Same authorization/filters and consistency as items |
| Omit `totalCount` | Large feeds/infinite scroll, reducing metadata leaks and cost | Return `hasNextPage` from authorized lookahead |
| Return approximate count | Specialized dashboards | Only if policy permits publishing scoped approximations; clearly labeled and never leaking forbidden data |

**Approximate does not automatically mean safe.** A tenant-wide statistic can still leak private data if the actor lacks access. In high-risk scenarios, **omitting counts** is safer.

### When exact counts are required

Counts must use the **exact same authorization predicate** as the item query:

```sql
-- Conceptual skeleton: replace authorized_documents body
-- with the exact tenant/ACL/deny/ABAC predicate of the page.
WITH authorized_documents AS (
  SELECT d.id
  FROM documents d
  WHERE d.tenant_id = :verified_tenant_id
    -- MUST enforce the same object authorization and filters here
    -- as the query returning items.
)
SELECT COUNT(*)
FROM authorized_documents;
```

This is a **skeleton**, not a complete query to copy and run: with only `tenant_id`, count still fails to enforce ACLs. You can build a reusable authorized-set query/CTE/view so two endpoints do not drift in policy. If items and count run under different DB snapshots, concurrent edits can make them disagree; define a consistency contract or drop counts.

## 12. `hasNextPage`, `nextCursor`, and side channels

When an API returns `items=[]` yet `hasNextPage=true` from counting raw rows, users learn data exists past the current position **that they cannot see**. Repeating with `pageSize=1` across cursors can help infer the count or structure of hidden data.

Similarly:

- `lastPage=100` despite only one permitted item.
- Cursor exposing `doc_private_999` directly.
- `Link: </documents?cursor=private-id>` containing an unauthorized row's key.
- `X-Total-Count` using raw stats while JSON items are filtered.
- Facet `confidential: 12` computed before ACLs.

**Invariant:** returned metadata **must not depend on rows outside the authorized set** unless policy permits disclosing that information.

### Do not turn list endpoints into ID-probing oracles

If an endpoint returns distinct errors like `"cursor points to doc_b1 in tenant B"` or `"private document was deleted"`, clients can probe object identities via cursors/paths. Public responses should return generic errors; internal audits can record detailed reasons.

No single mechanism automatically eliminates all **timing side channels**. For high-sensitivity data, evaluate response latencies, query plans, caching, rate limiting, and observable differences—not just the JSON body.

## 13. Cursors are neither permissions nor authentication

A cursor is **pagination state data**. It is not proof that the holder may view the documents on the next page.

```text
Valid cursor (untampered)
     DOES NOT MEAN
Current session has document:list
     DOES NOT MEAN
Every document on the next page is metadata-readable.
```

Therefore, **every subsequent page request** must:

1. Authenticate the current principal/session.
2. Verify collection permission in the authoritative tenant.
3. Verify the cursor was issued by the server and matches the exact query context.
4. Re-run object/row authorization against current permissions or a validly protected snapshot.
5. Compute `items` and `pageInfo` strictly from permitted rows.

If an actor loses a role or grant between page 1 and page 2, a cursor from page 1 **does not preserve old permissions**.

## 14. Cursor design: bind principal, tenant, action, query, and expiry

An **illustrative** cursor payload:

```json
{
  "v": 1,
  "principalId": "user_alice",
  "tenantId": "org_a",
  "action": "document:list",
  "sort": "created_desc_id_desc",
  "filterDigest": "sha256-of-canonical-approved-filters",
  "pageSize": 20,
  "lastCreatedAt": "2026-11-27T10:00:00.000Z",
  "lastId": "doc_a6",
  "policyVersion": "docs-list-v5",
  "authzRevision": "acl-org-a-214",
  "expiresAtMs": 1796121600000
}
```

This illustrates structure, **not a real signed cursor**. Fields must be computed or normalized on the server and wrapped in an integrity-protected token, such as `HMAC` or an appropriate signature. When a cursor carries sensitive IDs/metadata the caller must not inspect directly, use **authenticated encryption (AEAD)** or an opaque random cursor mapped to server-side state.

### What flaw does each field prevent?

| Field | Purpose |
| --- | --- |
| `v` | Format version, avoids ambiguous parsing |
| `principalId` | Prevents using Bob's cursor as Alice |
| `tenantId` | Prevents using an `org_a` cursor in an `org_b` query |
| `action` | Prevents reusing a list cursor in export/admin operations |
| `sort` | Keyset position makes sense only under matching ordering |
| `filterDigest` | Prevents applying cursor to different filters to skew scope |
| `pageSize` | Keeps pagination contract consistent; APIs may allow changing size if explicitly designed |
| `lastCreatedAt/lastId` | Position of the last **permitted** item |
| `policyVersion/authzRevision` | Detects stale cursors when policies/grants change, if version is trusted |
| `expiresAtMs` | Limits cursor lifetime; never revives revoked roles |

### Base64 does not protect a cursor

`Buffer.from(JSON.stringify(payload)).toString("base64url")` is mere **encoding**, not stopping clients from editing `tenantId`, `lastId`, `filterDigest`, or `expiresAtMs` and re-encoding. Tamper resistance requires server-verified HMAC/signatures using securely managed keys/algorithms.

**Signatures also do not hide content.** Never assume `base64url(payload).signature` conceals `lastId` or personal data; if confidentiality is required, use encrypted tokens or stateful cursors.

## 15. Safe cursor verification sequence

A PEP can do:

```mermaid
flowchart TD
  A["Page request with cursor"] --> B["Authenticate principal"]
  B --> C{"Current tenant list permission?"}
  C -->|No| D["Return no data"]
  C -->|Yes| E["Verify signature/AEAD, schema, size limit"]
  E -->|"Invalid/expired"| F["Generic 400 INVALID_CURSOR"]
  E -->|Valid| G{"Bind principal/tenant/action/filter/sort/pageSize?"}
  G -->|No| F
  G -->|Yes| H{"Policy/grant revision compatible?"}
  H -->|No| I["409 RESTART_PAGINATION or policy-defined behavior"]
  H -->|Yes| J["Query authorized set under CURRENT permissions"]
  J --> K["LIMIT n+1; DTO; hasNextPage; nextCursor"]
```

`INVALID_CURSOR` errors must avoid revealing which principal/tenant owned the cursor. Rejecting mismatched context cursors **does not replace** role and ACL checks, because even a context-matching cursor can lose permissions.

**Never infer permission from `authzRevision`.** Matching revisions only signal consistency per design; PDP/PEP must still enforce rules, especially if some permission sources lie outside that revision.

### How to handle stale cursors?

Two common policies:

- **Restart on change:** reject the cursor with an application code like `409 RESTART_PAGINATION` when the authz/sort snapshot changes. The client restarts from page 1.
- **Live re-evaluation:** accept the cursor position if non-leaking, yet recompute the current authorized set; items may duplicate or drop if permissions/ordering shift. Contract must document this clearly.

Never serve data from a stale snapshot after an actor loses access, unless the system has an explicitly approved **capability** with matching semantics. For private documents, the conservative choice is **re-verifying permissions on every page**.

## 16. TypeScript: contract and helpers for paginated APIs

Example illustrating an endpoint with fixed sort `created_at DESC, id DESC` and filter `status=active`. Signing tokens, repositories, and PIPs appear as **mock interfaces**; the lesson covers authorization, not building cryptographic libraries.

```ts
type Principal = {
  id: string;
  authenticated: boolean;
  sessionActive: boolean;
};

type TenantListDecision =
  | { effect: "Permit"; authzRevision: string; policyVersion: string }
  | { effect: "Deny" }
  | { effect: "Indeterminate" };

type ListDocumentDto = {
  id: string;
  title: string;
  createdAt: string;
};

type AuthorizedDocumentRow = {
  id: string;
  tenantId: string;
  title: string;
  createdAt: string;
};

type CursorPayload = {
  v: 1;
  principalId: string;
  tenantId: string;
  action: "document:list";
  sort: "created_desc_id_desc";
  filterDigest: string;
  pageSize: number;
  lastCreatedAt: string;
  lastId: string;
  policyVersion: string;
  authzRevision: string;
  expiresAtMs: number;
};

type PageResult = {
  items: ListDocumentDto[];
  pageInfo: {
    hasNextPage: boolean;
    nextCursor: string | null;
  };
};

const MAX_PAGE_SIZE = 50;
const CURSOR_LIFETIME_MS = 10 * 60 * 1000;
```

Assume `ListDocumentDto.title` is metadata the actor may read when `document:read-metadata` Permits; if titles are classification-restricted, the DTO must project or redact per field policy instead of returning raw DB rows.

### Parse input before querying

```ts
function parsePageSize(raw: unknown): number | null {
  if (raw === undefined) return 20;
  if (typeof raw !== "string" || !/^[1-9][0-9]*$/.test(raw)) {
    return null;
  }
  const n = Number(raw);
  return Number.isSafeInteger(n) && n <= MAX_PAGE_SIZE ? n : null;
}

function parseTenantId(raw: unknown): string | null {
  if (typeof raw !== "string" ||
      !/^org_[a-z0-9_-]{1,48}$/.test(raw)) {
    return null;
  }
  return raw;
}

function toListDto(row: AuthorizedDocumentRow): ListDocumentDto {
  return {
    id: row.id,
    title: row.title,
    createdAt: row.createdAt
  };
}
```

`parsePageSize` rejects negative numbers, zero, huge values, and non-integer strings; other APIs may clamp explicitly under clear rules. Bound cursor length, filter count, and query timeouts to prevent resource abuse.

## 17. TypeScript: PEP handling pages and checking cursor context

```ts
// TypeScript pseudocode: Request/Reply and dependencies are app interfaces.
async function listDocuments(req: Request, reply: Reply) {
  const requestId = newTrustedRequestId();
  const principal: Principal | null = await authenticateRequest(req);
  if (!principal?.authenticated || !principal.sessionActive) {
    return reply.status(401).send({
      error: "UNAUTHENTICATED", requestId
    });
  }

  const tenantId = parseTenantId(req.params.tenantId);
  const pageSize = parsePageSize(req.query.limit);
  if (!tenantId || pageSize === null) {
    return reply.status(400).send({
      error: "INVALID_QUERY", requestId
    });
  }

  // Filters and ordering are defined/normalized on the server.
  // Disallow clients sorting/filtering by fields they cannot know.
  const sort = "created_desc_id_desc" as const;
  const approvedFilter = { status: "active" as const };
  const filterDigest = fingerprintCanonicalFilter(approvedFilter);
  const nowMs = trustedClock.nowMs();

  let listDecision: TenantListDecision;
  try {
    listDecision = await authorization.authorizeTenantList({
      principalId: principal.id,
      tenantId,
      action: "document:list"
    });
  } catch {
    return reply.status(503).send({
      error: "AUTHORIZATION_UNAVAILABLE", requestId
    });
  }
  if (listDecision.effect !== "Permit") {
    return reply.status(listDecision.effect === "Deny" ? 403 : 503)
      .send({
        error: listDecision.effect === "Deny"
          ? "FORBIDDEN" : "AUTHORIZATION_UNAVAILABLE",
        requestId
      });
  }

  let after: { createdAt: string; id: string } | null = null;
  if (req.query.cursor !== undefined) {
    if (typeof req.query.cursor !== "string" ||
        req.query.cursor.length > 4096) {
      return reply.status(400).send({
        error: "INVALID_CURSOR", requestId
      });
    }

    // verifyAndDecode must verify token + schema + limits.
    // Never just Buffer.from(base64url, ...).toString().
    let c: CursorPayload;
    try {
      c = await cursorCodec.verifyAndDecode(req.query.cursor);
    } catch {
      return reply.status(400).send({
        error: "INVALID_CURSOR", requestId
      });
    }
    if (c.v !== 1 || c.expiresAtMs <= nowMs ||
        c.principalId !== principal.id || c.tenantId !== tenantId ||
        c.action !== "document:list" || c.sort !== sort ||
        c.filterDigest !== filterDigest || c.pageSize !== pageSize ||
        !isValidCursorPosition(c.lastCreatedAt, c.lastId)) {
      return reply.status(400).send({
        error: "INVALID_CURSOR", requestId
      });
    }

    if (c.policyVersion !== listDecision.policyVersion ||
        c.authzRevision !== listDecision.authzRevision) {
      // Never auto-grant from stale cursor; UI must reload from page 1.
      return reply.status(409).send({
        error: "RESTART_PAGINATION", requestId
      });
    }
    after = { createdAt: c.lastCreatedAt, id: c.lastId };
  }

  let authorizedRows: AuthorizedDocumentRow[];
  try {
    // MUST be an AUTHORIZATION-AWARE query (tenant + object ACL/
    // explicit deny + status/ABAC) with lookahead LIMIT pageSize+1.
    authorizedRows = await documents.listAuthorizedMetadataPage({
      verifiedPrincipalId: principal.id,
      verifiedTenantId: tenantId,
      action: "document:read-metadata",
      approvedFilter,
      sort,
      after,
      limit: pageSize + 1,
      expectedAuthzRevision: listDecision.authzRevision
    });
  } catch {
    return reply.status(503).send({
      error: "AUTHORIZATION_UNAVAILABLE", requestId
    });
  }

  const hasNextPage = authorizedRows.length > pageSize;
  const pageRows = authorizedRows.slice(0, pageSize);
  const last = pageRows[pageRows.length - 1];
  const nextCursor = hasNextPage && last
    ? await cursorCodec.signAndEncode({
        v: 1,
        principalId: principal.id,
        tenantId,
        action: "document:list",
        sort,
        filterDigest,
        pageSize,
        lastCreatedAt: last.createdAt,
        lastId: last.id,
        policyVersion: listDecision.policyVersion,
        authzRevision: listDecision.authzRevision,
        expiresAtMs: nowMs + CURSOR_LIFETIME_MS
      } satisfies CursorPayload)
    : null;

  const result: PageResult = {
    items: pageRows.map(toListDto),
    pageInfo: { hasNextPage, nextCursor }
  };
  reply.header("Cache-Control", "private, no-store");
  return reply.status(200).send({ ...result, requestId });
}
```

### Conditions for the pseudocode above to be truly safe

- `authorizeTenantList` must use real membership, matching roles, denies, and current policy state; if PIP fails, return `Indeterminate` instead of mocking membership.
- `listAuthorizedMetadataPage` must enforce **per-row authorization inside the query** (or equivalently against a consistent authz source) **before `LIMIT`**; the function name alone guarantees nothing.
- `expectedAuthzRevision` helps only if the repository/PIP **genuinely verifies** the snapshot/version; never ignore the parameter and claim race freedom.
- `cursorCodec` must use an integrity-protected token standard with runtime parser validation; `verifyAndDecode` must never return unverified JSON. If metadata confidentiality is needed, use AEAD/stateful tokens.
- `approvedFilter` must be normalized and restricted; clients cannot send arbitrary filters on owner email, classification, or forbidden fields.
- `toListDto` must enforce **field-level authorization** when policy requires; the example assumes `title`/`createdAt` are readable for all rows granted `read-metadata`.
- Failures in `cursorCodec.signAndEncode`/response/audit and DB/PIP state transitions between steps must be handled safely in real implementations without returning unguarded data.
- If roles/ACLs can change between `authorizeTenantList` and the query, use snapshot/consistency guards or proper revalidation; **never rely on two uncoordinated reads and assume they stay consistent**.

**Notable point:** the API omits `totalCount` to avoid aggregate queries and avoid exposing an extra metadata surface. If the product needs total counts, build a count using the exact same predicate and consistency level.

## 18. Filtering post-query is suboptimal; policy pre-filtering still has conditions

Some architectures use an independent PDP returning a list of readable resource IDs instead of embedding predicates into SQL. In that case, design an **authorized candidate set**:

```text
PIP/PDP: subject + action + tenant + context
       -> authorized resources / policy filter / relation-aware query

Repository: authorized predicate + business filter
            + stable ordering + cursor + LIMIT n+1

PEP: response DTO + authorization outcome
```

Never merely invoke `canRead` N times after `LIMIT` and compute `hasNextPage` from raw rows. If the engine cannot push policies into the DB:

- Iterate in internal batches, checking each candidate and **counting/emitting only Permitted items**.
- Stop only when `n+1` permitted items are collected, the source is proven exhausted, or a resource-protection cap is reached.
- Verify cursors, `hasNextPage`, and metadata **never rely on unauthorized candidates**.
- If a next page cannot be proved, never return `hasNextPage=true` from a raw batch as a false assertion; define an API contract handling incomplete/unavailable queries without leaking.
- Monitor timeouts, cost, and side channels from discarded row counts; at large scale, improve the query/permission-index model.

**Never pick "false" on PIP timeout and return `200` with an empty page as if no documents exist.** Missing permission data is an error/fail-closed state (`Indeterminate`), distinct from a verified empty list.

## 19. Row-Level Security (RLS) and tenant boundaries

In PostgreSQL, RLS can help enforce tenant scope:

```sql
-- Illustrative, applied under an app DB role actually subject to RLS.
ALTER TABLE documents ENABLE ROW LEVEL SECURITY;

CREATE POLICY documents_tenant_isolation ON documents
  USING (
    tenant_id = NULLIF(
      current_setting('app.tenant_id', true), ''
    )::uuid
  );
```

This example assumes `tenant_id` is a UUID in a real database, **not the literal `org_a` from earlier example fixtures**. This covers only the tenant condition; it does not check `document:read-metadata` per object.

### Mandatory rules when using RLS

1. Verify tenant context from an authorized principal and request, never trusting raw `X-Tenant-Id`.
2. Use an application DB role **not bypassing RLS**; audit superuser, `BYPASSRLS`, table owners, and configure `FORCE ROW LEVEL SECURITY` where appropriate.
3. Prevent `app.tenant_id` leaks across reused connections: proper transaction-scoped setting/cleanup.
4. Test that `COUNT`, joins, CTEs, search, and aggregate queries also obey tenant scope.
5. Add object/ACL/group/ABAC/field policies; tenant-only RLS is not enough to protect private documents.
6. When permissions depend on other tables, check related tables and query semantics, not just one predicate on documents.

**RLS is defense in depth, not an excuse to drop PEP/PDP.** The system still must verify `document:list` permission and avoid returning sensitive metadata through APIs.

## 20. List differs from detail: checking `read-metadata` does not open `read-content`

A list may return:

```json
{
  "items": [
    {
      "id": "doc_a3",
      "title": "Project document",
      "createdAt": "2026-11-27T09:00:00Z"
    }
  ]
}
```

Yet `GET /documents/doc_a3/content` still requires `document:read-content`. A `read-metadata` grant does not unlock full body downloads, attachment downloads, ACL/ownerEmail reads, or exports.

### Fields used for sorting/filtering can also be sensitive

Suppose an endpoint allows:

```http
GET /documents?sort=ownerEmail&filter[securityLabel]=restricted
```

If Alice cannot view `ownerEmail`/`securityLabel`, sorting/filtering by these fields can leak relationships or create ordering, count, and latency side channels. APIs need **permission-aware filter/sort allowlists**, not merely redacting fields from `items` at the end.

**Never let clients pass raw SQL columns, expressions, or unvalidated sort strings.** Parsers must map allowed choices to predefined columns/queries and parameterize values.

## 21. GraphQL Relay connections and nested pagination

GraphQL commonly returns:

```graphql
query Documents($first: Int!, $after: String) {
  documents(first: $first, after: $after) {
    edges {
      cursor
      node {
        id
        title
      }
    }
    pageInfo {
      hasNextPage
      endCursor
    }
    totalCount
  }
}
```

**`edges`, `node`, `pageInfo`, and `totalCount` are all part of the authorization surface.** Resolvers must:

- Check `document:list` at collection scope.
- Include only documents with `read-metadata` permission in the connection.
- Never compute `totalCount` over the entire table while `edges` are filtered.
- Compute `hasNextPage` via lookahead on the authorized connection.
- Sign/bind cursors to principal/tenant/filter/sort if used to continue paging.
- Check field-level access inside nodes and nested resolvers, not once at the root.

### Nested connections are easy to get wrong

```graphql
query {
  project(id: "project_a1") {
    documents(first: 20) {
      edges { node { id title } }
      totalCount
    }
  }
}
```

Permission to view `project_a1` **does not implicitly** grant metadata access to every child document underneath. Queries/resolvers must verify real parent–child relations, edge tenants, inheritance scopes, and object policies. Avoid applying `LIMIT` over all children and filtering in GraphQL resolvers, or letting `totalCount` run an ACL-less query.

For DataLoader/caches, keys must include principal/tenant/action or an appropriate authority context to avoid sharing results across requests from different principals.

## 22. Search, autocomplete, facets, and analytics pagination

Search indices may store data from multiple tenants and private documents:

```text
Query:
  GET /search/documents?q=payroll&cursor=...

Risk:
  Search backend matches keywords in B,
  API filters items yet leaves system-wide totalHits=1234.
```

A safe pipeline:

1. Authenticate actor and collection scope.
2. Search using index/query filters bound to tenant and proper authorization.
3. With complex permissions or eventually consistent indices, **revalidate results** before returning.
4. `totalHits`, facets, autocomplete, highlights, ranking, and cursors reflect only what policy permits disclosing.
5. Audit index updates/invalidation when memberships, grants, parent hierarchies, owners, or tenants change.

**Ensuring accurate permissions and accurate counts is harder if the search engine lacks full permission filtering.** Never return raw-index `totalHits` and consider it safe simply because `hits[]` were filtered. Omit counts or change the contract, rather than claiming a next page exists based on raw hits.

### Analytics/dashboards

Statistics like "number of restricted documents by team", invoice totals, or export reports are also broad data reads. Dedicated **aggregate/read-report** policies are needed when appropriate; `document:list` does not automatically grant tenant-wide analytics.

## 23. Page caching and permission revocation

Paginated responses can depend on:

- Principal and tenant membership.
- Roles, group memberships, and owner/ACL/relationships of every document.
- Actions `document:list` and `document:read-metadata`.
- Filters, sort, pageSize, cursor, policy version.
- Classification, resource state, grant expiry.
- Context such as MFA/risk if policy uses them.

**Anti-pattern:**

```text
cache key = "/documents?page=1"

Bob@org_a receives page containing doc_a2.
Alice@org_a hits the same key -> receives doc_a2 despite lacking grants.
```

Caches require proper scoping, never reusing pages across principals/tenants/policies unless proven validly shared. For private data, `Cache-Control: private, no-store` is a conservative choice, while still protecting server-side caches and CDNs.

### When revocation occurs

Suppose Alice loads page 1 while holding permission on `doc_a3`; then Bob revokes her grant before page 2:

- Page 2 must recompute permissions per freshness policy.
- Page 1's cursor **does not retain** `doc_a3` in the authorized set.
- Counts/cached results must invalidate or verify versions per commitment.
- If strong consistency is required, return `RESTART_PAGINATION` instead of serving stale snapshots.

Short TTLs shrink stale windows yet **do not replace** immediate revocation policies if the product promises them.

## 24. Concurrency: data changes between pages

A sequence:

```text
t0: Alice loads page 1 with cursor C1.
t1: A new document is inserted.
t2: doc_a3 updates created_at or is moved/archived.
t3: Alice loads page 2 using C1.
```

Keysets prevent several offset-shift bugs, yet **do not guarantee a frozen snapshot** when sort fields, memberships, ACLs, or resource states mutate.

### Two common contracts

| Contract | Advantage | Limitation |
| --- | --- | --- |
| **Live pagination**: each page checks current permissions/data | Revocations take effect per policy | Items may repeat/skip when sort or scope changes |
| **Consistent snapshot**: pages read from a fixed snapshot | Stable ordering/counts for a window | Resource cost; must handle revoked access and snapshot lifetime |

**Snapshot data is not a license to ignore revocation.** If an actor loses access between pages, an old list snapshot must not serve new content against policy. You can combine snapshot IDs with live permission checks or invalidate snapshots when roles/ACLs change.

### High-water marks do not suffice in every case

Saving the max `created_at` on the first page reduces interference from new inserts, yet if sort keys are mutable or ACLs change, duplicates/skips can still occur. Use versioned snapshots, immutable sort keys, or explicit live contracts when high consistency is required.

## 25. API error responses: never treat permission errors as empty pages

| Scenario | Suggested response | Requirement |
| --- | --- | --- |
| No valid session | `401` | Return no collection |
| Actor lacks `document:list` in tenant | `403` or `404` per contract | Return no existence metadata |
| Invalid query schema/pageSize | `400` | Avoid expensive queries or skipping policy |
| Tampered/expired/wrong-context cursor | Generic `400 INVALID_CURSOR` | Never decode/trust payload as authority |
| Permission revision changed | `409 RESTART_PAGINATION` if contract chooses | Never reuse stale cached decisions |
| Authorization PIP/DB unavailable | `503` or equivalent safe error | **Never fall back to tenant-wide list** |
| Has list permission yet zero viewable documents | `200` and `items=[]` | `hasNextPage=false` once authorized set proved empty |

**Never turn PDP timeouts into `items=[]` with `200`** as though the user simply has no documents. That hides monitoring failures, misleads UIs, and can push retry logic into another fail-open branch.

Never return `"this cursor belongs to Bob in org_b"` to callers lacking permission to know about Bob/tenant B. Internal audits can record `CURSOR_WRONG_PRINCIPAL` or `CURSOR_WRONG_SCOPE` for investigation.

## 26. Multi-tenant, ACL, timestamp, and sort test fixtures

A strong test suite should set up:

- **Tenants A/B**, colliding or distinct document IDs per schema; actors with single-tenant roles and actors with roles in both tenants.
- Owned, shared, private, archived, revoked-grant, expired-grant, and explicit-deny documents.
- Documents with identical `created_at` to exercise the `id` tie-breaker.
- Private documents **interleaved** among permitted items in sort order.
- Pages with fewer permitted items than `pageSize` and pages with `pageSize+1` permitted items.
- Byte-tampered cursors, expired cursors, and cursors from other principals, tenants, filters/sorts/pageSizes.
- Membership/ACL revocation between page 1 and page 2.
- Concurrent inserts/deletes/moves/renames/sort-key updates, PIP timeouts, stale search indices.
- REST list, GraphQL, search, export APIs, and cross-user cache reuse attempts.

### Positive/negative controls

```text
Positive:
  Alice views doc_a1, doc_a3 per policy.
  Bob views doc_a2 if permitted.

Negative:
  Alice sees neither doc_a2 nor tenant B documents.
  totalCount and pageInfo do not reflect doc_a2/B.
  Alice cannot use Bob's or tenant B's cursor.
```

If you test only "Alice does not see doc_b1" while the endpoint always returns `500` or empty lists due to broken seeds, negative tests pass falsely. Include positive controls using real fixture data.

## 27. TypeScript tests: proving pagination uses only the authorized set

```ts
// Integration test pseudocode; api, fixture, testDb are test-suite dependencies.
test("pages are built from authorized documents only", async () => {
  await fixture.seedDocumentsWithInterleavedPermissions({
    tenantId: "org_a",
    actor: "alice",
    pageSize: 2
  });

  const p1 = await api.get(
    "/tenants/org_a/documents?limit=2",
    { as: "alice" }
  );
  expect(p1.status).toBe(200);
  expect(p1.body.items.map((x: { id: string }) => x.id))
    .toEqual(["doc_a8", "doc_a6"]);
  expect(p1.body.pageInfo.hasNextPage).toBe(true);

  const p2 = await api.get(
    "/tenants/org_a/documents?limit=2&cursor=" +
      encodeURIComponent(p1.body.pageInfo.nextCursor),
    { as: "alice" }
  );
  expect(p2.status).toBe(200);
  expect(p2.body.items.map((x: { id: string }) => x.id))
    .toEqual(["doc_a5", "doc_a3"]);
  expect(p2.body.pageInfo.hasNextPage).toBe(false);
  expect(p2.body.pageInfo.nextCursor).toBeNull();

  const serialized = JSON.stringify([p1.body, p2.body]);
  expect(serialized).not.toContain("doc_private");
  expect(serialized).not.toContain("TENANT_B_TEST_ONLY");
});
```

**Fixtures must ensure exact `created_at/id` order and policy permissions** before running. Tests use server-issued cursors, never hand-crafted cursors built from SQL IDs.

### Cross-user cursor test

```ts
test("Bob's cursor is not a transferable authorization", async () => {
  const bob = await api.get(
    "/tenants/org_a/documents?limit=1", { as: "bob" }
  );
  expect(bob.status).toBe(200);
  expect(bob.body.pageInfo.hasNextPage).toBe(true);

  const cursor = bob.body.pageInfo.nextCursor;
  const stolen = await api.get(
    "/tenants/org_a/documents?limit=1&cursor=" +
      encodeURIComponent(cursor),
    { as: "alice" }
  );
  expect([400, 403, 404]).toContain(stolen.status);
  expect(JSON.stringify(stolen.body)).not.toContain("doc_private");
});
```

Exact status depends on the API contract, yet **Bob's page must never be returned to Alice**. Run these tests with real fixture principals/credentials; never impersonate Alice/Bob with admin tokens.

### Revocation between pages test

```ts
test("revocation prevents stale page authorization", async () => {
  const first = await api.get(
    "/tenants/org_a/documents?limit=1", { as: "alice" }
  );
  expect(first.status).toBe(200);
  expect(first.body.pageInfo.nextCursor).not.toBeNull();

  await fixture.revokeListPermission("alice", "org_a");

  const second = await api.get(
    "/tenants/org_a/documents?limit=1&cursor=" +
      encodeURIComponent(first.body.pageInfo.nextCursor),
    { as: "alice" }
  );
  expect([403, 404]).toContain(second.status);
  expect(JSON.stringify(second.body)).not.toContain("doc_a2");
});
```

If the system commits to a bounded revocation lag, tests should synchronize with that mechanism/consistency rather than sleeping arbitrarily and guessing. For immediate revocation, invalidation/versioning/consistent reads or equivalent guards are needed.

## 28. Property-based testing and metamorphic scenarios

Beyond fixed fixtures, verify general invariants:

```text
For actor S, tenant T, action document:read-metadata:

Allowed(S,T) = document set confirmed authorized by independent oracle.
Observed(S,T) = union of items returned across all pages.

Requirements:
  Observed(S,T) ⊆ Allowed(S,T)
  No duplicate items when dataset/policy snapshot is stable.
  If queries complete normally on a stable snapshot:
    Observed(S,T) = Allowed(S,T) after business filters.
  totalCount == |Allowed(S,T) after filters| (if exact count supported).
  hasNextPage / cursor derived solely from authorized set.
```

**The independent oracle** should derive expected outcomes from fixture permissions rather than calling the very PDP under test; sharing the same implementation can cause both to share the same bug and pass falsely.

### Metamorphic tests

Mutate a single factor in the input/fixture:

1. Insert a new private document into tenant A **without** granting Alice: Alice's pages, counts, and pageInfo must not reveal its existence (holding sort/snapshot otherwise constant).
2. Insert a document granted to Alice: results/`hasNextPage` update according to the authorized set.
3. Change role in tenant B while keeping scope A unchanged: grants no new access in A.
4. Revoke `read-metadata` on one document: item disappears from subsequent pages.
5. Change sort/filter while reusing an old cursor: rejected or reset per contract, never misapplying position.
6. Create two documents with identical `created_at`: ordering remains deterministic via `id`.
7. Add duplicate grants or multiple ACL rows: item is not duplicated and counts do not inflate.
8. Switch from REST to GraphQL/search: no path bypasses authorization.

Save property-based test seeds to replay rare edge cases: many interleaved private rows, expired ACLs, colliding sort keys, and revocations mid-pagination.

## 29. Pagination authorization test matrix

| # | Scenario | Expected |
| --- | --- | --- |
| 1 | Alice lists A documents per permissions | Only metadata-permitted items |
| 2 | Bob lists A documents per Bob's permissions | Different set from Alice when ACLs differ |
| 3 | Alice changes path to tenant B lacking membership | No access granted / no B leak |
| 4 | Alice is admin in B, viewer in A | Uses exact role in tenant A |
| 5 | Private documents interleaved among permitted documents | Pages filled from authorized set |
| 6 | Full raw page contains zero permitted rows | Never use raw count for `hasNextPage` |
| 7 | Zero permitted documents | `items=[]`, `hasNextPage=false` once verified |
| 8 | Exactly `pageSize` permitted items | `hasNextPage=false` |
| 9 | Exactly `pageSize+1` permitted items | `hasNextPage=true` on first page |
| 10 | Exact `totalCount` requested | Excludes private/out-of-tenant items |
| 11 | Facets by status/classification | Never count unauthorized data |
| 12 | `Link` header/`nextCursor` carries private row ID | Never emit private metadata |
| 13 | `lastPage` computed from raw DB total | Test catches metadata leak |
| 14 | `pageSize=0`, negative, non-numeric, or over max | Query rejected per contract |
| 15 | Very large `OFFSET` | Resource limits enforced, no unbounded scans |
| 16 | Documents sharing identical timestamps | No duplicates/skips due to `id` tie-breaker |
| 17 | Document with multiple allow grants | No duplicated items/inflated counts |
| 18 | Expired/revoked grant | Document absent unless another grant holds |
| 19 | Active explicit deny, even on owner | Absent under deny-overrides policy |
| 20 | Parent/project grants access yet child restricted | Inherited only per valid rules |
| 21 | Filter or sort uses unpermitted field | Rejected/restricted per policy |
| 22 | Body/header sends spoofed `isAdmin`, `tenantId` | Grants no permissions |
| 23 | Cursor tampered by one byte or bad HMAC | `INVALID_CURSOR` |
| 24 | Unsigned self-crafted base64 cursor | Untrusted/rejected |
| 25 | Expired cursor | Rejected/reset per contract |
| 26 | Bob's cursor sent in Alice's session | Cannot transfer Bob's access to Alice |
| 27 | Tenant A cursor used in tenant B | Wrong context rejected |
| 28 | Cursor changes filter while keeping sort | Wrong context rejected |
| 29 | Cursor changes sort while keeping filter | Rejected |
| 30 | Cursor changes pageSize outside contract | Rejected |
| 31 | List cursor reused for export/delete | Cannot unlock other actions |
| 32 | `document:list` role revoked between pages | Next page denied |
| 33 | `read-metadata` ACL on one item revoked | Never return unauthorized item from cache |
| 34 | Policy version changed, old cursor | Restart/re-check per contract |
| 35 | PIP/DB authorization timeout | Never return `200` with raw data |
| 36 | Nonexistent member vs. PIP unavailable | Deny differs from Indeterminate, neither Permits |
| 37 | Concurrent insert before/during pagination | Live/snapshot contract honored |
| 38 | Concurrent delete/archival | Never return invalid resources |
| 39 | Concurrent sort-key update | No skips/duplicates outside published contract |
| 40 | RLS context leaked across pooled connections | Never mix tenants A/B |
| 41 | GraphQL `edges` filtered yet `totalCount` raw | Test FAILS |
| 42 | GraphQL nested project/documents | Check child objects and parent relations |
| 43 | Search `totalHits` of B data | Never exposed to actor A |
| 44 | Autocomplete/highlight/facets from private index | Never exposed |
| 45 | Page cache shares key between Alice/Bob | Never serve Bob's page to Alice |
| 46 | CDN/shared cache serves B response to A | Never emit unauthorized private content |
| 47 | List metadata API followed by detail content | Content still requires separate permission |
| 48 | Download/thumbnail/HEAD/Range relying on cursor | Never substitute cursor for permission |
| 49 | Page 1 `hasNextPage=true` yet page 2 cursor has wrong scope | Grants no permission |
| 50 | Item `createdAt`/`title` restricted by field policy | DTO does not leak field |
| 51 | API query uses `JOIN` creating duplicate rows | Count/paginate unique resources |
| 52 | Cursor contains unencrypted sensitive ID | Evaluate threat model/confidentiality, use AEAD if needed |
| 53 | Page 1 lacks `document:list` yet has object grant | Collection policy still enforces |
| 54 | List request allowed, item lacks ACL | Item excluded from authorized set |
| 55 | Test inspects only HTTP 200 without checking pageInfo/count | Add metadata assertions |
| 56 | API returns `200 items=[]` when authz service errors | Test FAILS: missing evidence |

## 30. Common implementation mistakes

| Anti-pattern | Consequence | Fix |
| --- | --- | --- |
| Filtering ACL after `LIMIT/OFFSET` | Sparse pages, metadata leaks, missing items | Apply authorization before paging |
| Tenant-wide `COUNT(*)` then filtering items | Leaks private document count | Count authorized set or omit count |
| `hasNextPage = rawRows.length === n` | Leaks unauthorized rows | `n+1` authorized lookahead |
| Cursor holds raw private ID | Leaks resource metadata | Cursor from permitted items + token protection |
| Unsigned base64 cursor | Users edit tenant/filter/sort/position | HMAC/signature/AEAD/stateful |
| Treating signed cursor as permission | Bypasses revocation or role changes | Re-authorize on every page |
| Cursor omits principal/tenant binding | Reuses another user's page context | Bind context and validate |
| Omitting filter/sort binding | Reuses cursor on wrong collection | Canonical query fingerprint |
| Checking only collection role | Leaks private objects in same tenant | Row-level ACL/ReBAC/ABAC |
| Checking only ACL, skipping tenant | Cross-tenant BOLA | Verified tenant + membership scope |
| JOINing grants creates duplicate rows | Wrong counts, pagination, UI | `EXISTS` or proper distinct |
| Sorting by forbidden field | Side-channel | Permission-aware sort/filter allowlists |
| GraphQL resolver uses separate count query | Leaks via `totalCount` | Share authorized-set predicate |
| Testing RLS as superuser | Bypasses DB policies in tests | Test with production DB role |
| Caching pages by URL | Cross-principal response leak | Scoped keys, invalidation, no-store |
| Turning PDP errors into empty lists | Hides failures, fail-open downstream | `Indeterminate` and safe errors |
| Reusing stale snapshot after revocation | Continues exposing documents | Re-check/invalidate/restart |
| Defaulting all `page` routes to public | Skips collection policy | Server-side PEP per action |

## 31. Scenario exercises with solutions

### Scenario A — Filtering after `LIMIT`

Alice can view only the 2nd, 4th, and 5th documents in tenant-wide order. The API runs `LIMIT 3` first and filters afterward, returning one item and `hasNextPage=true` because raw rows numbered three. What is the flaw?

**Answer:** The API paginates over the **raw set** rather than the authorized set; `hasNextPage` is also influenced by rows Alice cannot see. Apply ACL/tenant filtering before sorting/paging, or iterate with cursors across the authorized set equivalently.

### Scenario B — `totalCount` leaking data

The API returns two items Alice may see, yet `totalCount=140` reflects the entire tenant. Because no secret content appears in `items`, the team deems it safe. Are they right?

**Answer:** No. Counts can be sensitive metadata. Count strictly the authorized set under the same filters/policies, or omit the count if viewing aggregates is not permitted.

### Scenario C — "Signed" cursor after role revocation

Bob holds a validly signed cursor from page 1. The tenant admin revokes Bob's `document:list`, yet the backend lets Bob fetch page 2 because the cursor signature is still valid. What vulnerability is this?

**Answer:** The cursor is misused as **authorization proof**. Signatures only verify the token was not tampered with; the server must still authenticate the principal, tenant/action, and current permissions. Past decisions do not live forever.

### Scenario D — Cross-user cursor reuse

Bob sends his cursor to Alice. Alice logs in validly yet lacks rights to Bob's documents. The backend simply reads `lastId` from the cursor and returns the next page. What must be fixed?

**Answer:** Bind/verify cursors to principal, tenant, action, filter/sort/pageSize, and TTL; more importantly, queries must filter **Alice's authorized set**, never returning rows under Bob's permissions. Never use unsigned base64 as an authoritative token.

### Scenario E — Search right `items`, wrong `totalHits`

A search service filters `hits[]` by ACL before returning, yet returns `totalHits` from the system-wide search index. How can this be exploited?

**Answer:** Callers can probe the existence or volume of private documents using keywords and metadata. `totalHits`, facets, highlights, and `hasNextPage` must reflect only the disclosable scope or be removed from responses.

### Scenario F — Two documents with the same timestamp

Documents A and B share identical `created_at`. Pagination uses only `ORDER BY created_at DESC` and puts only the timestamp in the cursor. What can happen?

**Answer:** Non-deterministic ordering risks skipping or duplicating items across page boundaries. Add a tie-breaker (e.g., unique ID), corresponding keyset predicates, and tests with colliding timestamps.

### Scenario G — Permissions revoked mid-pagination

Alice fetches page 1 while holding access to `doc_a3`. Afterward the grant is revoked, yet page 2's cache still includes `doc_a3`. May it still be returned since it is "the same pagination session"?

**Answer:** Not by default. Revocation/consistency policies must apply. You can re-authorize every page, invalidate caches, or force pagination restart; cursors/snapshots do not preserve revoked rights.

### Scenario H — GraphQL nested documents

A user can view metadata for project A; resolver `project.documents(first:20)` fetches all child documents and returns raw `totalCount`, while filtering `edges` by ACL. Is this safe?

**Answer:** No. Enforce object-level checks on every document, project–document relation, tenant, and fields; `totalCount`/`hasNextPage` must match the authorized connection. Viewing a project does not unlock viewing every child.

### Scenario I — ACL query failure

The PIP/graph service times out while filtering documents. A developer returns `200 {items:[], hasNextPage:false}` to avoid leaking data. Is this full fail closed?

**Answer:** Although no private content is returned, the response **falsely asserts an empty set**, masking errors and potentially causing wrong client decisions. Return `Indeterminate`/an appropriate safe error such as `503`, avoiding processing data without sufficient evidence.

## 32. Pagination authorization implementation checklist

- [ ] Is there a collection permission `document:list` (or equivalent policy) separate from object `read-metadata`?
- [ ] Is the principal authenticated, with real tenant/membership verified by the server?
- [ ] Are all items filtered by owner/ACL/ReBAC/ABAC/explicit deny before `LIMIT/OFFSET` or equivalently?
- [ ] Are business filters permitted only on fields/attributes the caller may use?
- [ ] Is sort order deterministic, with a unique tie-breaker and matching keyset predicates?
- [ ] Are `pageSize`/offset/cursor lengths bounded and validated at runtime?
- [ ] Is `hasNextPage` computed from `pageSize+1` **authorized items**, not raw rows?
- [ ] Do `nextCursor`/`endCursor` point past permitted items without exposing private IDs?
- [ ] Are cursors integrity-protected (HMAC/signature/AEAD or stateful), never plain base64?
- [ ] Do cursors bind principal, tenant, action, filter, sort, pageSize, TTL, and needed revisions?
- [ ] Does every cursor request re-check current permissions and handle revocation/restart per contract?
- [ ] Do `totalCount`/`pageCount`/facets/search `totalHits` disclose only authorized data?
- [ ] If exact counts are returned, do items and count share the same predicate and consistency contract?
- [ ] Are group/multi-parent ACLs, classification, and field-level policies enforced in the real query?
- [ ] Do REST/GraphQL/nested resolvers/search/exports share consistent permission semantics?
- [ ] Are RLS/DB roles/connection pools prevented from leaking documents across tenants?
- [ ] Do response/decision caches avoid sharing across wrong principals/tenants/actions/snapshots?
- [ ] Do PIP timeouts, missing ACLs, malformed cursors, and `Indeterminate` avoid yielding `Permit` or fake empty lists?
- [ ] Do positive/negative tests cover interleaved items, private counts, cross-user cursors, mid-page revocations, and colliding timestamps?
- [ ] Do tests verify not only `items`, but also `pageInfo`, headers, caches, facets, and metadata?

## 33. Conclusion

**Pagination authorization** requires far more than filtering data at the end of a response. A secure API must build the **authorized object set by subject–action–resource–context**, applying tenant/owner/ACL/ReBAC/ABAC and denies appropriately before computing ordering, `LIMIT/OFFSET` or cursors, `hasNextPage`, `totalCount`, and aggregates. **Cursors are query state, not access rights**: every page must still verify principal, tenant, action, and current permissions.

By combining **server-side PEPs, trusted PDP/PIPs, scoped SQL/RLS, field-level DTOs, deterministic keysets, protected cursors, cache/revocation handling, and multi-tenant testing**, engineering teams prevent data leakage across lists, search, and GraphQL even when detail endpoints are already properly secured. That is the direct application of **least privilege**, **deny by default**, and **fail closed** across the entire API lifecycle.
