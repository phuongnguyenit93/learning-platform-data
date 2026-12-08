# Search result filtering: filtering search results by authorization and business rules

## 1. Search results are a data access surface

One API filters a record list so users only see permitted items, yet `totalCount` still counts across the entire system. Another endpoint hides private documents from the list while autocomplete still suggests titles from those documents.

Omitting the original items is not enough to preserve confidentiality. Search can reveal existence, status, principal names, or sensitive values across multiple parts of the response.

**Search result filtering** is restricting the result set and all derived data to the scope the caller is permitted to know, while accurately applying business search criteria.

In business logic security, avoid situations where:

- Users modify filters to widen tenant, owner, or department scope.
- An `OR` branch bypasses mandatory authorization predicates.
- Counts, facets, snippets, or search suggestions draw on out-of-scope data.
- Stale indexes/caches continue disclosing documents after permission revocation.
- Clients treat search results as authorization to approve or bulk-process items.

The goal is not merely returning a few accurate rows in the UI. All observable information must conform to the data contract and corresponding permissions.

## 2. Distinguish search filters from authorization scope

### 2.1. User filters only narrow the permitted set

This can be modeled as:

```text
result set = server-permitted read scope
             INTERSECT valid search criteria
```

Users may select supported statuses, date ranges, or record types. They must not use filters to grant themselves membership, department access, or permission to view restricted documents.

| Component | Authoritative source |
|---|---|
| Actual actor | Verified authentication result |
| Active tenant | Verified tenant context |
| Owner/department/sharing scope | Server-side policy and authorization data |
| Keywords, status, date range | Client intent, requiring validation and bounds |
| Search, sort, facet fields | Selections within allowed catalog and permissions |

`ownerId` or `scope=all` in a query is not proof that the actor is permitted to view that scope.

### 2.2. Missing filters must not drop scope

If a user omits `departmentId`, the system still searches only within departments they are permitted to view. Never interpret a missing field as tenant-wide or platform-wide when policy does not allow it.

Similarly, failing to load scope does not mean an empty scope in the sense of "no restrictive conditions." When mandatory access conditions cannot be established, stop or handle the error appropriately.

### 2.3. Multi-tenant users still require per-request scope

Administrative privileges in tenant A must not be combined with read-only membership in B to enable broad searches in B. Requests must specify an explicit target tenant and apply only the permissions valid in that context.

Global or cross-tenant shared data may exist when explicitly modeled. Never treat every resource labeled public or every existing ID as an automatic exception to tenant isolation.

## 3. Combine conditions properly so permissions do not widen

### 3.1. Place mandatory predicates outside user expressions

A sound structure looks like:

```text
valid tenant
AND (matching owner OR valid read grant)
AND (search criterion A OR search criterion B)
```

A common mistake:

```text
(valid tenant AND matching owner)
OR client-supplied search criterion
```

The trailing branch can turn a business condition such as status or department into an authorization bypass.

Do not let clients replace the entire root query and hope a security filter gets merged in properly. The planner must hold mandatory scope in a structure that cannot be overwritten by payloads.

### 3.2. Boolean logic needs clear semantics for empty filters

Does an empty status list mean no statuses selected, no status filter applied, or invalid input? Should a department array containing an unauthorized ID be rejected or intersected with scope? Choose an explicit contract.

Whichever option is chosen, an empty filter or out-of-scope values must never turn into permission expansion. Do not apply different default rules across list, count, and export paths.

### 3.3. System fields and restricted states

Flags like `includeDeleted`, `includeArchived`, `includePending`, or `includeInternal` affect what data becomes known. They are not mere convenience options if that data has its own policy.

The caller must be authorized to use the corresponding capability. Preserve tenant, owner, and field permissions even when an additional state is legitimately included.

### 3.4. Exact-ID lookup must not have an unauthorized fast path

An endpoint may optimize queries by recognizing that a keyword is an ID and calling `findById`. If that fast path drops tenant and policy checks, ID lookup bypasses the safeguards of full-text search.

The same holds for invoice numbers, emails, or operation references: existence and exact match do not create read permission.

## 4. Object-level and field-level filtering

### 4.1. Seeing a record does not mean seeing all its contents

Someone may be allowed to view a title and status but not download underlying vouchers or view payee bank accounts. Search projections must reflect those data permissions.

Do not serialize the entire entity or index document merely because an item passed an owner check. Select only the fields to return and enforce permissions at the appropriate layer.

### 4.2. Unreturned fields can still leak information through search criteria

If users are not allowed to know a sensitive attribute but can filter by its value and observe result counts, they can infer that attribute.

Therefore, **search/filter/sort/facet** permissions on fields must be evaluated, not only display permissions. Hiding a salary column while allowing arbitrary salary range queries may fail the intended confidentiality policy.

### 4.3. Allowlists for fields, operators, and expansions

Restrict searchable fields, operators, sort keys, and expandable relationships to the contract. Do not pass an arbitrary request expression straight to the query or expose every field in the index.

Parameterizing values prevents one class of query-layer bugs, but does not by itself stop clients from picking disallowed fields or using `OR` to drop scope.

### 4.4. Highlights may only use readable content

A snippet can contain sensitive fragments omitted from the normal summary. Never generate highlights from full confidential text and assume returning only a few characters makes it safe.

Choose permitted fields, cap length, and sanitize content for the display context. Do not let raw HTML or debug data become another leak channel.

## 5. Query pipeline with mandatory scope

A flow can be structured as:

```mermaid
flowchart TD
    A[Verify actor and tenant] --> B[Validate criteria and resource budget]
    B --> C[Resolve mandatory readable scope]
    C --> D[Check searchable fields and requested metadata]
    D --> E[Build scoped query plan]
    E --> F[Read authorized page]
    E --> G[Compute authorized metadata]
    F --> H[Project permitted fields]
    G --> H
    H --> I[Return bounded response]
```

### 5.1. SQL example for owner or direct grant

This example models a simple policy: same tenant, non-deleted documents searchable under policy, and actor is the owner or holds an active direct read grant.

```sql
SELECT d.id, d.title, d.state, d.version
FROM expense_document d
WHERE d.tenant_id = :authorized_tenant_id
  AND d.deleted_at IS NULL
  AND (
      d.owner_membership_id = :verified_membership_id
      OR EXISTS (
          SELECT 1
          FROM document_read_grant g
          WHERE g.tenant_id = d.tenant_id
            AND g.document_id = d.id
            AND g.grantee_membership_id = :verified_membership_id
            AND g.state = 'ACTIVE'
            AND (g.expires_at IS NULL OR g.expires_at > :server_now)
      )
  )
  AND (:validated_state IS NULL OR d.state = :validated_state)
  AND d.title LIKE :bound_search_pattern
ORDER BY d.created_at DESC, d.id DESC
LIMIT :bounded_fetch_limit;
```

Exact syntax and pattern construction depend on the query backend. If `%` or `_` are interpreted as wildcards, define whether clients may use them or whether patterns are escaped per contract; parameterization alone does not decide that.

This example does not cover every group, hierarchy, field, or cross-tenant sharing policy. When a model includes additional relationships, scope must be fully represented rather than treating this SQL snippet as a generic solution.

Count and facet calculations must start from the same authorized set, not just apply the trailing keyword filter.

### 5.2. Java illustration with a consistent local data source

This example assumes scope and relevant data can be read under an appropriate local snapshot. Dependencies represent application contracts rather than specific library APIs.

```java
SearchResult search(UUID tenantId, SearchInput input) {
    ActorContext actor = identity.requireTenantActor(tenantId);
    SearchCriteria criteria = criteriaRules.validateAndBound(input);

    return transactions.readSnapshot(() -> {
        ReadScope scope = readScopes.requireForSearch(actor);

        fieldPolicy.requireAllowedSearchOperations(actor, criteria);
        SearchPlan plan = plans.andMandatoryScope(scope, criteria);

        VisiblePage page = searchRepository.findVisiblePage(plan);
        VisibleFacets facets = searchRepository.aggregateVisible(
                plan.withoutPagination());

        return searchPresenter.projectPermittedResult(
                actor, page, facets, plan);
    });
}
```

Key contracts:

- Scope is produced from an authoritative source, not deserialized from client filters.
- `andMandatoryScope` prevents user criteria from overriding access predicates.
- `withoutPagination` removes only pagination bounds needed for aggregation, never dropping tenant, visibility, or required business filters.
- `aggregateVisible` does not take an unchecked query path just because it does not return documents.
- The presenter returns only permitted fields and metadata, without pulling full entities or index sources to serialize on its own.
- `readSnapshot` must actually implement the required guarantees; a method name does not create atomic snapshots across external systems.
- No mutations such as approving, assigning owners, or creating payments occur during search.

Passing a variable named `ReadScope` is not enough. Tests must verify that the repository genuinely enforces it on both read and aggregate paths.

## 6. Counts, facets, autocomplete, and metadata

### 6.1. Total count must count only the visible set

If items are filtered while the count remains tenant-wide, callers can learn how many secret records exist or probe across different queries.

If an exact count cannot be computed within the required authorization scope and freshness bounds, omit the count, use a permitted phrasing, or return an appropriate contract status. Never present a global total as the total results the caller is permitted to view.

### 6.2. Facets need clear filter semantics

Facets by status, department, creator, or tag can contain sensitive labels and counts. Authorization scope must be applied before generating buckets, labels, and counts.

Some UIs keep or exclude a facet's own filter when computing that facet's buckets. Either can be designed, but only business filters may vary by contract—never the authorization scope.

Do not assume a filter applied to hits automatically applies to aggregations. Inspect the actual pipeline or engine behavior.

### 6.3. Autocomplete and spelling correction must not use arbitrary confidential corpora

A title may be hidden from search results yet still appear in suggestions. Suggestion sources require the same authorized data scope or an intentionally curated public dictionary.

Query history can also contain sensitive data. Never share suggestions derived from another tenant's private queries simply because they are popular.

### 6.4. Debug, score, and statistical information

Do not return raw index documents, explain output, or internal ID lists without evaluating data permissions. These details can expose fields, values, or relationships absent from the standard response.

A ranking model may use corpus-wide statistics broader than the hit set. If isolation requirements cover such inference channels, evaluate how indexing and scoring work; do not promise that adding a single filter eliminates every side channel.

## 7. Pagination must operate on the authorized set

### 7.1. Filtering after LIMIT corrupts both results and metadata

If 25 global hits are fetched and unauthorized ones are removed, users may receive a short page even when many valid results remain. Counts or `hasNext` can also reflect documents they are not allowed to know about.

Push scope predicates onto the source set before pagination whenever possible. If a final verification step is unavoidable, define an explicit continuation strategy and budget rather than scanning indefinitely to fill a page.

### 7.2. Never disclose the count of authorization-filtered documents

Fields like `hiddenCount`, "17 records belonging to others were excluded," or pre-filter candidate totals can leak the existence of unauthorized data.

If processing limits prevent determining whether more visible items exist, do not assert `hasMoreVisible = true` solely because the source still has candidates. Design an appropriate outcome or continuation model without turning it into a report on hidden documents.

### 7.3. Cursors must not preserve stale permissions

A cursor may store position, filters, sort order, and snapshot references. It must still enforce current bindings and read permissions per contract on subsequent pages.

Never treat scope embedded in an old cursor as perpetual permission after the actor loses membership or grants. A signed cursor protects integrity under that mechanism; it does not prove all authorization conditions remain valid.

### 7.4. Sorting requires field permissions and deterministic order

Do not allow sorting by a confidential field if the ordering leaks information withheld by policy. Use supported sort choices, suitable tiebreakers, and query budgets.

Page size, expansion depth, and counts need separate limits. A page with few returned hits can still require scanning/sorting large datasets or extracting huge snippets.

## 8. Search indexes, permission revocation, and caching

### 8.1. Index ACL metadata is a replica

An index may store tenant, owner, group, or grant metadata for fast filtering. Those attributes must originate from authoritative sources, not from a document field users can arbitrarily edit.

Owner changes, share revocations, group updates, or membership locks can render the index stale and unsafe. Deleting or updating a document via events does not automatically achieve instant revocation across every replica.

### 8.2. Choose explicit freshness guarantees

Depending on risk, you may need to filter against an index caught up to a specific version, check permissions from a live source, recheck candidates before returning content, or use another read source with stronger guarantees.

An application-level recheck can block unauthorized hits, yet it does not automatically fix counts, facets, or suggestions already computed by the engine over stale ACLs. Handle all parts of the response under consistent guarantees.

Do not claim sufficient isolation merely because unauthorized items are stripped from the final response array.

### 8.3. Recheck before disclosing sensitive content

If a final check against the current authoritative source is needed, fetch minimal candidates containing only necessary identifiers/versions and verify them before loading or returning private fields.

Accurate counts and facets then require a dedicated source and strategy reflecting current permissions, or must be omitted/bounded per contract. Never treat index-wide statistics as though they had passed a recheck.

If required freshness cannot be met, stop or return an appropriate outcome. Never fall back to a broad scope just to keep search returning results.

### 8.4. Response caches must be properly partitioned

Results can depend on tenant, actor/read scope, field permissions, filters, sort, cursor, and policy/source versions. Caching solely by keyword is an obvious leak vector.

Permission revocations, ownership transfers, and field-visibility changes must prevent stale results from being served beyond the committed bounds. A cache hit does not exempt authorization and does not make stale metadata valid.

## 9. Search results do not authorize subsequent commands

### 9.1. Being listed does not mean being approvable or deletable

Search may return a record for a user to track even though they lack approval permission. An action button shown in the UI is merely a UX hint at a snapshot.

Commands must re-verify actor, tenant, object, status, basis, and relevant invariants. Never accept an ID list from search and run bulk updates solely because those IDs appeared in a search response.

### 9.2. "Select all matching" needs a clear contract

Users may select all results matching a filter. Define whether that refers to the set at a specific snapshot or the matching set at command execution time.

If the filter is re-run after data changes, records the user never saw may be included. If a fixed set is required, use a server-side selection reference with appropriate bindings and lifecycle.

Even with a selection reference, verify action permissions and current mandatory conditions for each item. A search receipt does not automatically become a capability to approve every object inside it.

### 9.3. Exports and detail downloads are separate boundaries

Permission to see a snippet does not grant permission to download underlying vouchers. Detail reads, files, export statuses, and artifact downloads must enforce appropriate policies.

If permissions change after an export is created, handle downloads according to the contract. Never treat an artifact or hard-to-guess URL as a substitute for data authorization.

## 10. Error handling, observability, and resource limits

### 10.1. Distinguish an empty set from an inability to filter safely

Having zero matching items within scope is a valid empty result. Being unable to read scope, ACLs, or a mandatory source means evaluation could not be completed—not proof that the result set has size zero.

The system should return an appropriate service error when read conditions cannot be guaranteed. Never drop filters when policy evaluation fails, or return a deceptive exact count when sources were insufficiently read.

### 10.2. Criteria validation must not unlock privileged fields

Bound query length, clause count, ranges, page size, sort keys, and expansions. Operators must only be allowed on fields permitted by authorization and the contract.

A read-only query can still be abused to exhaust CPU, I/O, or bandwidth. Budgets and rate/quota limits must align with actor/tenant scope, not just cap final response items.

### 10.3. Audits should not duplicate the entire private corpus

Record actor, tenant, query type, requested fields/operators, policy/source version, outcome, and correlation ID as needed.

Query text may contain personal data or business secrets. Do not log every keyword, snippet, token, or response verbatim by default. Apply appropriate limits, access controls, and retention lifecycles to observability data.

### 10.4. Do not use alerts as a substitute for filtering

Detecting users trying `includeAll` or probing many unauthorized IDs supports operations, but the request itself must still be strictly bounded upfront.

Once data has already been returned, a "suspicious search" log cannot recover confidentiality. Scope and field controls must be enforced independently of whether anyone reviews alerts.

## 11. Testing search result filtering

### 11.1. Fixtures must contain out-of-scope data

Create multiple tenants, multiple owners, direct grants, some shared documents, restricted fields, and documents whose permissions were revoked. Include a user belonging to two tenants with different permissions.

If all test data is visible, a query missing an authorization predicate can still appear to return correct results.

### 11.2. Scenario matrix

| Scenario | Expectation |
|---|---|
| Omit owner/department filter | Does not widen beyond server scope |
| Client-supplied `OR` matches unauthorized document | Mandatory predicates remain enforced |
| Conflicting route tenant and filter tenant | Does not mix scopes or use another tenant's permissions |
| Exact ID/code search for private object | Fast path does not bypass authorization |
| `includeDeleted`, `includeInternal`, or privileged fields | Work only with granted capability |
| Items filtered while counts/facets remain global | Tests catch metadata leakage |
| Autocomplete/spellcheck containing private titles | Does not suggest data outside permitted source scope |
| Highlights excerpt restricted fields | No content leaked via snippets |
| Filtering/sorting on unauthorized fields | Opens no inference channel outside policy |
| Grant or child-data join on wrong tenant | Brings no cross-tenant data into response |
| Pagination applied before authorization filtering | Does not base pages, `hasNext`, or counts on unauthorized items |
| Cursor or cache reused across actors | Does not restore previous actor's scope |
| Grant revoked while index is stale | All hits/metadata adhere to freshness commitment |
| Recheck drops hits while engine still supplies stale facets | Does not publish facets as freshly verified |
| Scope/policy dependency failure | Does not fall back to searching all or asserting fake counts |
| IDs from search sent to batch approve | Command still checks per-object permissions and basis |
| Legitimate user searches private and properly shared documents | Returns useful results without over-blocking |

### 11.3. Verify every part of the response

Assertions must cover items, fields, total count, facets, labels, suggestions, highlights, debug metadata, and continuations per contract.

Add out-of-scope documents and verify no private IDs/terms appear and aggregations restricted to the authorized set remain unchanged. If ranking uses broader statistics, evaluate that impact specifically against commitments; do not claim absolute order independence when the model does not guarantee it.

### 11.4. Test freshness and real boundaries

Simulate index lag relative to the primary source, revoke sharing between two pages, and switch accounts while caches are warm. Do not merely mock an already-filtered list.

Integration tests must exercise the actual queries/pipelines running against the database or search engine. API tests should pass client-controllable fields/operators through the real parser and inspect both errors and exposed data.

### 11.5. Positive tests and no hidden mutations

Users with valid grants must be able to find documents within their grant scope. Users with broader policy permissions must receive the full granted set without being wrongly blocked by an owner-only filter.

After searching, verify no approvals, reservations, or uncontracted business operations were created. Auxiliary access logs or cache entries do not constitute action approvals.

## 12. Self-review checklist for result filtering design

Before publishing a search endpoint, answer:

1. Where is the mandatory scope sourced from, and can client filters overwrite it?
2. Do `AND`/`OR` expressions, empty filters, and exact-ID fast paths preserve scope?
3. Do searchable/filterable/sortable/facetable fields have dedicated permissions matching their sensitivity?
4. Do counts, facets, autocomplete, and highlights enforce the same data protections as items?
5. Is scope applied before pagination and all required aggregations?
6. How are stale indexes/caches after revocation handled against the committed freshness SLA?
7. If rechecking in the application layer, can precomputed metadata still leak?
8. Do cursors, exports, and batch commands check permissions at their own boundaries?
9. When safe filtering cannot be established, is there any fallback that widens data?
10. Do tests include out-of-scope data and assert across the entire response rather than only the `items` array?

True search result filtering means preserving authorization across both the dataset and derived information. Keywords, filters, and cursors express only what the user wants to find; the server must decide what they are allowed to know and enforce that boundary across queries, indexes, caches, and subsequent actions.
