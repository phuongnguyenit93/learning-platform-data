# List filtering cost: the cost of filtering lists by access permissions

## 1. Why is filtering lists by permissions both hard and expensive?

An API returning **a single document** can fetch the resource, call the policy engine, and either permit or deny. However, when returning **a list of documents**, the server must ensure *every single item* is permitted to appear in the results. With hundreds of thousands of records, evaluating each object one by one can generate many queries, slow down pagination, and make caches/search/indexes hard to keep in sync.

In the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module, authorization decisions evaluate **subject, action, resource, and context**. Being authenticated does not mean a user may view every row. RBAC, ABAC, object ownership/sharing, and tenant boundaries must be enforced **server-side**, including on `GET /documents`, search, exports, and analytics APIs.

**List filtering cost** is the total cost paid to return *only the items a subject is permitted to see*; it includes database I/O, PDP call counts, role/ACL/attribute lookups, memory, CPU, pagination, computing total counts, and cache synchronization. The problem is not merely minimizing latency: **fast filtering that leaks data is not a correct result**.

Hypothetical example:

- The database holds 1,000,000 documents across many tenants; the user has permission to view 1,000 documents.
- The frontend requests the 20 newest documents.
- If the service loads all 1,000,000 rows, checks permissions row by row, and picks 20, performance is terrible and memory usage is huge.
- If the service fetches only the first 20 rows from the DB **before** checking permissions, it might get 0–3 valid rows even though many valid documents exist on later pages; meanwhile, `totalCount` can leak the number of unauthorized documents.

**The right goal:** enforce authorization early enough to prevent data leaks, while structuring conditions and queries so cost scales with *relevant* data rather than the entire table whenever possible.

## 2. Distinguishing business filtering, tenant filtering, and object-permission filtering

A list can have many conditions, which must not be conflated:

| Filtering layer | Example | Security requirement |
|---|---|---|
| Business filter | `status=ACTIVE`, `type=DOCUMENT`, search by title | Serves user intent; grants no access permissions. |
| Tenant filter | `resource.tenant_id = authorized_tenant_id` | Use only verified tenant and check membership; never trust query params. |
| RBAC | Role `viewer` may read `INTERNAL` documents in tenant | Role must have proper scope and validity; never apply tenant A's role to B. |
| ABAC | `classification=RESTRICTED` requires MFA level 2 | Use trusted, current context/attributes. |
| Object-level / ACL | `owner_id = subject.id` or specific read grant | Check per object or express relationships via an equivalent query. |
| Policy composition | Explicit deny, rule precedence, parent–child relations | Filter must share exact semantics with PDP; never oversimplify rules wrongly. |

Filtering `WHERE tenant_id = ...` is a **necessary condition** in a typical multi-tenant app, not sufficient to grant read access to every row in that tenant. Conversely, filtering only by owner without checking tenant can fail if IDs or permission records are reused across tenants.

### Sample policy used throughout this lesson

Permit `document:list` to display a document when:

1. Subject is authenticated and verified as active in `tenant-A`.
2. Resource belongs to `tenant-A` and has status `ACTIVE`.
3. Subject is the **owner**, has an explicit `document:read` ACL grant, **or** holds the `viewer` role in the tenant and the document is `INTERNAL`.
4. If `classification=RESTRICTED`, require `mfaLevel >= 2` even for owners or ACL grantees.
5. Any other explicit deny conditions (if present) still apply; all invalid cases are denied.

This is an **illustrative policy**. Real systems must add logic for groups, inherited ACLs, sharing states, tenant overrides, and other deny rules. List endpoints and detail-read endpoints should share the same definition of read permission per document unless the product explicitly defines distinct `list` and `read` actions.

## 3. Three filtering strategies and their respective costs

| Strategy | How it works | Key complexity/risk | When suitable |
|---|---|---|---|
| **Filter-after-fetch** | DB fetches candidates, app/PDP checks each object and drops unauthorized items | High I/O, N+1, incomplete pages, risk of leaking metadata/counts | Very small candidate set; use with bounds, **never** load the whole table. |
| **Query pushdown** | Compiles permission conditions into `WHERE`, `EXISTS`, JOIN/RLS directly in DB | Must prove semantic equivalence with policy; complex queries/indexes | Permissions can be expressed accurately via trusted relational data. |
| **Hybrid / candidate + PDP** | DB applies guaranteed necessary conditions, PDP checks candidate groups in detail | May scan multiple batches, hard to compute stable counts/pages | Complex ABAC/policies that cannot be moved entirely into the DB. |

A **prefilter** in the hybrid strategy must be designed carefully: to avoid dropping valid results, the prefilter must be a **necessary condition** for every `ALLOW` (the candidate set is a **superset** of permitted rows), never arbitrarily filtering out valid rows. For instance, tenant and status are necessary conditions in the policy above; `owner_id = user` is **not** a necessary condition because users can read via ACLs or roles.

At the same time, a prefilter **must not replace the final PDP step** if it checks only partial conditions. Distinguish two cases:

- **Exact pushdown:** the query enforces the full policy with equivalent semantics and may directly return authorized rows.
- **Conservative candidate pushdown:** the DB merely narrows candidates; every final row must pass full policy evaluation before entering the response.

## 4. Cost modeling to choose an approach

Conceptual cost can be estimated as:

\[
T_{list} \approx T_{db} + T_{entitlements} + N_{eval}\,t_{eval} + T_{serialize} + T_{network}
\]

Where `N_eval` is the number of objects the PDP must evaluate and `t_eval` is average evaluation cost; real totals also depend on parallelism, caching, contention, network, and data skew. If each object makes extra DB calls for ACL/owner, cost manifests as **N+1 queries**: one list query plus roughly `N` auxiliary queries. Latency can climb steeply when `N` is large and connections contend.

Suppose permitted documents appear in the candidate set at density `p = 0.001` (0.1%), uniformly distributed at random. To find 20 valid records by sequential scanning, the expected number of candidates is roughly `20 / p = 20,000`. **This is purely a mathematical illustration**, not a benchmark; real data may cluster by tenant or timestamp, yielding very different scan counts. Putting `LIMIT 20` **before** permission filtering usually fails to return 20 valid results.

With exact query pushdown, the DB can leverage indexes to read only a small slice of data. However, `OR` clauses, large ACL joins, volatile ABAC attributes, and complex sorts can slow queries down; inspect actual execution plans rather than assuming all SQL predicates are fast.

### Cost metrics to distinguish

- **Candidates scanned** differs from **rows returned**, especially in hybrid mode.
- **Policy evaluations** differs from **network calls**: one batch request can still perform N checks or N internal lookups.
- **Count cost** differs from **page-fetch cost**: `COUNT(*)` across all valid rows may scan far more than fetching a 20-row page.
- **Cache hit rate** helps only when cached results remain valid across role, resource, policy, and context changes.
- **P95/P99** and tenants with huge ACLs usually matter more than average latency in production measurements.

## 5. Common mistake: paginating first, filtering permissions later

The following code looks simple yet introduces both performance and correctness risks:

```ts
// UNSUITABLE FOR LARGE LISTS: paginates candidates before authorizing.
async function listDocumentsUnsafe(user: User, page: number) {
  const rows = await db.documents.findMany({
    skip: page * 20,
    take: 20,
    orderBy: { updatedAt: "desc" }
  });

  const visible = [];
  for (const row of rows) {
    if (await policyEngine.canRead(user, row)) visible.push(row);
  }

  return {
    data: visible,
    totalCount: await db.documents.count() // DANGEROUS: can leak global count.
  };
}
```

Issues include: (1) no tenant filter in DB; (2) `take: 20` runs before authorization, leaving sparse or falsely empty pages; (3) `skip` over unauthorized data makes pagination offsets and results unpredictable; (4) N PDP calls can be slow; (5) returning system-wide `totalCount` exposes data volume of other tenants; (6) the loop loads full rows, including sensitive fields, into the app layer before permission checks.

Some systems adopt a **worse workaround**: loading the entire table into memory and calling `.filter(...)`. This piles on RAM pressure, GC pauses, DB connection exhaustion, response timeouts, and expands the sensitive data footprint inside the service. It cannot be "fixed" by hiding items on the frontend because the server response already carries the data.

## 6. Query pushdown: filtering permissions directly in SQL

For the sample policy in Section 2, a PostgreSQL query can accurately express owner, ACL, role, and MFA conditions **provided the predicates fully reflect active policy**:

```sql
-- :authorized_tenant_id, :subject_id, :has_viewer_role, :mfa_level
-- are all server-verified; NEVER read permissions from client body/query.
SELECT d.id, d.title, d.updated_at
FROM documents AS d
WHERE d.tenant_id = :authorized_tenant_id
  AND d.status = 'ACTIVE'
  AND (
       d.owner_id = :subject_id
       OR EXISTS (
            SELECT 1
            FROM document_acl AS a
            WHERE a.tenant_id = d.tenant_id
              AND a.document_id = d.id
              AND a.subject_id = :subject_id
              AND a.permission = 'document:read'
              AND a.revoked_at IS NULL
       )
       OR (:has_viewer_role = TRUE AND d.classification = 'INTERNAL')
  )
  AND (d.classification <> 'RESTRICTED' OR :mfa_level >= 2)
ORDER BY d.updated_at DESC, d.id DESC
LIMIT :page_size_plus_one;
```

`tenant_id`, `status`, owner/ACL/role, and MFA conditions are checked before rows enter the result set. `EXISTS` generally avoids multiplying rows like a one-to-many ACL JOIN, though performance depends on indexes and table statistics. `:page_size_plus_one` detects whether another page exists; it **never** authorizes returning unchecked rows.

**Applicability conditions:** this query is an exact pushdown only for the **stated sample policy** when ACLs are stored completely and role/MFA are verified in scope; if policy includes explicit denys, group memberships, cross-namespace owners, folder-inherited permissions, or workflow restrictions, add corresponding predicates or use an additional PDP step. Never assume SQL is sufficient merely because it includes `tenant_id` and `owner_id`.

### From `EXISTS` to indexes

Indexes must follow query plans and access frequency. Initial options **to start testing** might be:

```sql
CREATE INDEX idx_documents_tenant_status_updated
  ON documents (tenant_id, status, updated_at DESC, id DESC);

CREATE INDEX idx_document_acl_subject_permission
  ON document_acl (tenant_id, subject_id, permission, document_id)
  WHERE revoked_at IS NULL;

CREATE INDEX idx_documents_tenant_owner
  ON documents (tenant_id, owner_id, updated_at DESC, id DESC);
```

This is **not a mandatory index set**; indexes add write, storage, and maintenance costs. Queries with multiple `OR`s may not use indexes as expected. Run `EXPLAIN (ANALYZE, BUFFERS)` on **non-sensitive test data** mirroring production distributions, inspecting scanned rows, heap fetches, sorts, and plan shifts between large and small tenants. Run high-impact analysis on production only under proper operational procedures.

### Row-Level Security (RLS) and tenants

Database RLS can act as defense in depth: preventing queries from accidentally returning another tenant's rows even if an endpoint omits a WHERE clause. Yet RLS is safe only when the **DB role does not bypass RLS**, tenant/subject context is set by a trusted server, and context is properly reset upon connection reuse. It also requires dedicated migration, auditing, and testing rules.

RLS **does not automatically replace** action-level policies (e.g., only `admin` may run `report:export`) or ABAC conditions depending on MFA/request context unknown to the DB. When using RLS, tests must cover connection pools, transactions, background job paths, and bulk operations.

## 7. When the full policy cannot be pushed down to the database

Some conditions are hard to express accurately in SQL: permissions in an external authorization service, complex ABAC policies, decisions based on fresh MFA challenges, or rules tied to another engine. In those cases, **hybrid filtering** is practical:

```mermaid
flowchart TD
  A[List request from authenticated subject] --> B[Resolve tenant, roles, policy/context]
  B --> C[DB prefilter using trusted necessary conditions]
  C --> D[Candidate batch with stable sort]
  D --> E[Batch PDP evaluate: subject/action/resource/context]
  E --> F{ALLOW?}
  F -->|Yes| G[Append to result page]
  F -->|DENY| H[Do not return row to client]
  F -->|ERROR| X[Fail closed, return error or stop per contract]
  G --> I{Page full or candidates exhausted?}
  H --> I
  I -->|Not yet| C
  I -->|Done| J[Response with authorized rows + safe cursor only]
```

Optimizations typically use **batch evaluate** to cut network overhead and avoid N+1 metadata loads. However, the batch API must evaluate policy **per resource**, never using the first object's result to grant the whole batch. Cap batch size and concurrency to prevent overloading PDP/DB when the authorization rate is low.

### TypeScript skeleton for the hybrid approach

```ts
type Candidate = { id: string; tenantId: string; updatedAt: string };
type Verdict = "ALLOW" | "DENY" | "ERROR";

async function listVisibleDocuments(
  principal: VerifiedPrincipal,
  pageSize: number,
  cursor: DbCursor | null
) {
  const safePageSize = Math.min(Math.max(pageSize, 1), 50);
  const results: Candidate[] = [];
  let scanCursor = cursor; // cursor points to last EXAMINED candidate.
  let exhausted = false;

  while (results.length < safePageSize && !exhausted) {
    // Prefilter must be a superset of every resource that can ALLOW.
    const batch = await documentRepository.listCandidates({
      authorizedTenantId: principal.activeTenantId,
      status: "ACTIVE",
      after: scanCursor,
      limit: 100
    });

    if (batch.length === 0) {
      exhausted = true;
      break;
    }

    // PDP receives trusted resource info and evaluates each candidate.
    // evaluateBatch must return verdicts matching exact input IDs/versions.
    const decisions: Map<string, Verdict> =
      await policyEngine.evaluateBatch(principal, "document:read", batch);

    for (const row of batch) {
      scanCursor = { updatedAt: row.updatedAt, id: row.id };
      const verdict = decisions.get(row.id);
      if (!verdict || verdict === "ERROR") {
        throw new AuthorizationUnavailableError(); // fail closed
      }
      if (verdict === "ALLOW") results.push(row);
      if (results.length === safePageSize) break;
    }

    // Unexamined candidates may remain in the batch if page filled.
    // Do not conclude data is exhausted based solely on short batch here.
    if (results.length === safePageSize) break;
    if (batch.length < 100) exhausted = true;
  }

  return {
    items: results,
    // Client-facing cursor must be encrypted/wrapped safely at the API layer.
    nextCursor: exhausted ? null : scanCursor
  };
}
```

**Important illustrative limitations:** the example merely demonstrates scanning candidates and calling PDP; it lacks transactions/snapshots, a cap on **total scanned rows**, handling for mid-request policy/role changes, and exact `hasNextPage` calculation. If a 100-row batch still has unexamined rows when the page fills, advance `scanCursor` to the **last examined candidate**, not the end of the batch; the next request can resume scanning from that exact spot. `exhausted` and `nextCursor` logic must be tested when batches are smaller than the limit, when pages fill exactly, and when permissions change.

**Never return raw** `id`/timestamps of unauthorized candidates in JSON cursors. A cursor can leak info about denied resources; use an **opaque cursor token with integrity and confidentiality protection** (e.g., authenticated encryption) or server-side state. **HMAC signing alone** prevents tampering but does not hide the contents inside. Cursors should bind subject, tenant, filters, sort, policy/entitlement snapshot, and expiration; if conditions change, reject and require restarting from the beginning.

Systems with strict SLAs need a **scan budget** mechanism and defined behavior when exceeded. You can cap scanned candidates and return a resumable error/status per contract, yet never return rows unverified by the PDP or falsely claim the list ended when unknown. Never use stale cached `ALLOW`s to hit latency targets.

## 8. Safe pagination, stable sorting, and total result counts

### 8.1. Pagination must operate on the authorized set

With exact SQL pushdown, `ORDER BY` and `LIMIT` operate directly on authorized rows, making exact page sizes straightforward. With hybrid filtering, the service may need multiple candidate batches to fill a page and must track the **last evaluated position**, rather than offsetting by the number of returned items.

Sort using a **deterministic, unique key**, such as `(updated_at DESC, id DESC)`. Keyset pagination usually outperforms large `OFFSET`s by skipping fewer prior rows, yet **does not by itself solve** shifting permissions or underlying data while a user pages through results. When data or policies change across requests, specify snapshot/version consistency or accept potential gaps/duplicates per API contract.

Example extending exact SQL with a keyset cursor only when a valid cursor is present:

```sql
-- Appended to the permission-filtered query in Section 6, with the same verified WHERE:
AND (d.updated_at, d.id) < (:cursor_updated_at, :cursor_id)
ORDER BY d.updated_at DESC, d.id DESC
LIMIT :page_size_plus_one;
```

This SQL snippet is a **continuation of the Section 6 query**, not a standalone SELECT. Never inject cursor predicates from unvalidated user input; verify the cursor binds to filters, tenant, sort, and policy version.

### 8.2. `totalCount`, facets, and autocomplete can leak data

Never return a full-table `COUNT(*)` while filtering `items` separately; that figure can reveal data existence in other tenants. If the API truly needs `totalCount`, the count query must enforce the **exact same permission conditions** as the list; in hybrid mode, computing exact counts can cost as much as scanning and evaluating every candidate. Facets (`classification`, `owner`, `status`) and autocomplete must likewise compute over permitted data only.

More sensible UI alternatives include returning only `hasNextPage`, showing the count *in the current page*, or deferring exact counts when needed. If using approximate counts, document error bounds and **never leak statistics from unauthorized resources**. For public/multi-tenant statistics, establish explicit policies on publishable aggregates; never assume aggregated data is automatically safe.

### 8.3. Metadata and timing are also leak surfaces

Filenames, IDs, sort keys, cursors, messages like "found 0 after scanning 20,000," response sizes, API-exposed metrics, or error details can leak information about denied objects. When designing responses, expose only policy-permitted metadata and avoid returning verbose debug info to clients. Timing differences are hard to eliminate completely; mitigate impact via rate limits, uniform error handling, and avoiding unlimited query oracles.

## 9. ACL/group memberships, permission indexes, and caching

Direct ACL joins may struggle to scale across hundreds of thousands of groups, inherited permissions, or multi-level relations. Consider an **authorization index / materialized permission**: storing permitted `(subject_or_group, resource, action, tenant)` tuples for fast filtering, or precomputing permission bitmaps depending on technology.

However, cost shifts from the **read path** to the **permission update path**. Whenever a user leaves a group, ownership changes, an ACL is revoked, a resource moves tenants, classification changes, or policy version increments, the permission index must be updated or invalidated. **A stale permission index still creates a vulnerability**, regardless of how fast the query runs.

| Optimization | Benefit | Safety condition |
|---|---|---|
| Resolve role/group once per request | Cuts duplicate lookups | Permission data tenant-accurate, active; fail-closed error handling. |
| Batch load ACLs for multiple resources | Eliminates N+1 | Match exact resource ID, tenant, policy; never mix results. |
| Decision cache | Cuts PDP evaluations | Cache key includes dependencies and versions; TTL/invalidation meets revocation bounds. |
| Materialized permission index | Fast list filtering | Versioning/invalidation, safe update mechanism, and consistency checks. |
| RLS or query predicates | DB prevents out-of-scope rows | Server-sourced context, accurate policy, safely configured DB role/pool. |
| Fewer columns in SELECT | Cuts I/O and sensitive data in app | Do not omit PDP-required attributes; serialize only permitted rows. |

For **list result** caches, keys must bind principal, tenant, filters, sort, action, policy version, entitlement version, and relevant resource dependencies. Caching solely by `tenantId` risks serving user A's list to user B in the same tenant when ACLs differ. For **decision** caches, keys need at least subject, action, resource, tenant, and actual context/policy/entitlement/resource versions. If an `ALLOW` cannot be proven fresh, never reuse it for sensitive data.

## 10. TOCTOU, consistency, and actual data reads

List filtering does not stop at finding permitted IDs; follow-up steps often fetch details, thumbnails, or contents. Between those two steps, owner, ACL, or resource state can change (**time-of-check/time-of-use**).

A safe pattern returns data directly from an exact-pushdown query within the same consistent snapshot; or, if hybrid mode needs a second query, binds `tenant_id`, `resource_authz_version`, and required permission predicates at data-fetch time. Complex permissions may need transactions/snapshots or a unified authorized read path. Never run `SELECT * WHERE id IN (...)` and skip permission checks just because the PDP permitted those IDs earlier.

If policies/roles change during multi-page traversal, decisions between batches can differ. Design must adopt a clear contract: a **fixed policy snapshot per request**, bounding result lifetime and rechecking current permissions at execution time; or re-evaluating when active policy versions change. Snapshots must not let revocations be ignored indefinitely. In particular, lagging read replicas, multi-region caches, and async indexes must be factored into consistency commitments.

**Fail closed:** if the policy engine, ACL resolver, database authorization metadata, or cache version store fails, never return rows whose permission state is undetermined. In hybrid mode, if `evaluateBatch` fails on a candidate, handle the whole-request error per contract or use a safe retry mechanism; never convert `ERROR` into `ALLOW` to fill a page.

## 11. Measuring and optimizing in realistic environments

Performance evaluation must use data simulating real tenant distributions, permission ratios, ACLs, and queries. A tenant with 10 documents does not represent a tenant with millions of documents, nested groups, and multi-rule ABAC policies.

### Designing meaningful benchmarks

1. **Data:** small/large tenants, users seeing 0%, 1%, 20%, 100% of candidates, mixed owner/ACL/group grants; realistic `updated_at`, status, and classification distributions.
2. **Workloads:** first/deep list pages, filtered search, exports, counts/facets; cold/warm caches and recently revoked permissions.
3. **Security:** compare outputs against a **reference PDP** on the same test dataset; never accept a fast-but-wrong baseline.
4. **Telemetry:** DB rows scanned, rows returned, index hits, round trips, PDP calls/row, batch counts, CPU/RAM, and p50/p95/p99 latency.
5. **Freshness:** measure `invalidation_lag`, permissions right after role/ACL/tenant/policy updates, and failure modes when cache/PDP is unavailable.
6. **Controlled changes:** compare identical data, query patterns, concurrency, and policy versions; inspect query plans before/after adding indexes or pushdowns.

### Suggested metrics

| Metric | Explanation |
|---|---|
| `authz_list_candidates_scanned` | Total candidates examined to construct one page. |
| `authz_list_visible_rows` | Count of authorized and actually returned items. |
| `authz_policy_evaluations` | Total resource policy evaluations, including inside batches. |
| `authz_policy_batch_calls` | Network calls to the PDP; distinct from evaluation counts. |
| `authz_list_db_duration_ms` | DB duration for listing and counting. |
| `authz_list_page_latency_ms` | End-to-end endpoint latency; track p95/p99. |
| `authz_list_scan_budget_exceeded` | Count of times a page could not be filled within safe scan limits. |
| `authz_permission_index_lag_ms` | Sync delay of permission index/cache after permission changes. |
| `authz_filter_consistency_failure` | Mismatches between list results and reference policy in tests/audits. |

Never put `subject_id`, `document_id`, or high-cardinality tenant IDs into **metric labels** where cardinality can explode. Use access-controlled logs/audits for detailed tracing; never write JWTs, document contents, full ACL lists, or tokens into telemetry. Performance measurement must not create new data-leak channels.

## 12. Performance testing must accompany authorization testing

| Scenario | Correct result to verify |
|---|---|
| User A lists in tenant A | Zero tenant B rows, even with matching IDs or sort timestamps. |
| User holds `viewer` role only in tenant B | Role B cannot be used to view tenant A. |
| Owner reads RESTRICTED doc with low MFA | Row omitted despite owner matcher matching. |
| Non-owner user granted ACL | Row appears properly and is not dropped by an owner prefilter. |
| ACL revoked or owner changed between pages | Unauthorized rows are not kept past consistency contract. |
| Policy includes extra explicit deny | Exact pushdown/permission index preserves deny invariant. |
| First candidates `DENY`, later rows `ALLOW` | Hybrid page continues scanning; no fake empty page from pre-policy `LIMIT`. |
| Cursor tampered or reused across users/tenants | Safely rejected or reset; reads no other user's metadata. |
| `totalCount` and facets | Computed strictly over authorized dataset; reveals no other-tenant stats. |
| Policy engine times out on a candidate | Unverified candidates omitted, error logged, fail closed. |
| Search/export/bulk list and detail endpoints | Identical object access policy, no permission-bypass paths. |
| Concurrent ACL mutation and list pagination | No TOCTOU exposing unauthorized records beyond consistency pledge. |
| Very large tenant, user permitted on tiny subset | No infinite scan; scan budget/timeout enforced while staying accurate. |
| User allowed to view entire tenant | Avoids redundant PDP N+1 without skipping action/context checks. |

### Unit tests and integration tests serve different goals

**Policy unit tests** should verify `ALLOW`/`DENY` for every RBAC/ABAC, tenant, object, and action combination. **Integration tests** must prove query builders emit right predicates, counts/lists agree, cursors leak nothing, repositories block when permissions change, and search/export enforce equivalent policies. **Benchmarks** measure cost after correctness is verified; a test endpoint under 100 ms that drops or leaks rows is a failure, not a successful optimization.

## 13. Practice exercise: why does a page have 2 items when 50 valid documents remain?

An API runs the following logic:

```text
rows = DB.query("SELECT * FROM documents ORDER BY updated_at DESC LIMIT 20")
visible = rows.filter(doc => policy.canRead(user, doc))
return { items: visible, totalCount: DB.countAllDocuments() }
```

The user is permitted to read 50 documents, yet only **2 of the 20 newest records** satisfy the policy. The API returns `items.length = 2` and `totalCount = 200,000`.

**Questions:** (1) What correctness bugs appear? (2) What security risks exist? (3) Fix using two strategies and describe their trade-offs.

**Solution hints:** `LIMIT 20` before authorization yields sparse pages despite 48 valid documents remaining further down; unfiltered `COUNT(*)` leaks statistics about the unauthorized dataset; `SELECT *` loads unnecessary fields and pulls sensitive data into the app layer. If the policy maps accurately to SQL, **push down** tenant/role/ACL/MFA before `ORDER BY ... LIMIT`, select only needed columns, and count with the same predicates (if count is truly required). If policy cannot move entirely to DB, apply a **safe candidate prefilter + batch PDP**, scan enough batches to fill the page or hit a contracted budget, use opaque cursors hiding DENY rows, and omit global table counts. Verify permissions after ACL/role changes and measure query plans, PDP evaluations, and p95/p99.

## 14. Checklist for optimizing list filtering without breaking authorization

1. **Define policy precisely:** subject/action/resource/context, RBAC/ABAC, owner/ACL, tenant, explicit deny, and default deny.
2. **Choose the right filter point:** prefer exact query pushdown/RLS when policy equivalence is provable; if hybrid, prefilter is a superset of all `ALLOW`s and the PDP checks every candidate.
3. **Never paginate wrongly:** return only authorized rows, sort deterministically, and track cursor at the last examined candidate in hybrid mode.
4. **Protect metadata:** counts, facets, cursors, autocomplete, search, and exports must never disclose out-of-scope rows or stats.
5. **Cut N+1 and I/O:** batch entitlements/ACLs, use measured indexes, restrict selected columns, avoid loading entire candidate sets into RAM.
6. **Manage freshness:** permission, policy version, owner/ACL, tenant, classification, and context changes must invalidate caches/indexes or trigger rechecks.
7. **Protect time of use:** PEP, repository predicates/transactions, and fail closed on PDP/metadata errors; handle TOCTOU per consistency pledge.
8. **Measure both speed and correctness:** benchmark varied tenant sizes and permission ratios, p95/p99, and test BOLA/IDOR, cross-tenant, and role revocation.

**List filtering cost** is about balancing **performance with authorization correctness**. The best optimization is not simply "fewer PDP calls," but **shrinking the candidate dataset without missing authorized users, returning unauthorized items, or leaking out-of-scope metadata**. Every query/cache/pagination improvement must be checked against policy and verified server-side on real data, tenants, and contexts.
