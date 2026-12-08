# Search scope authorization

## 1. Search is not an authorization-exempt read path

A system may carefully check permissions when reading a record by ID, yet search across the entire table or index and return names, snippets, and result counts. In that case, a user can still infer out-of-scope data through search, even though the detail endpoint denies opening the record.

**Search scope authorization** is the process of determining the set of resources and related information that a principal is permitted to search, filter, aggregate, or view within a specific context, and enforcing that boundary throughout the entire query and response flow.

Typical mistakes include:

- A user from tenant A finds record titles belonging to tenant B.
- A user who only has access to unit A1 changes the filter to A2 to view additional data.
- The hit list is filtered, but `totalCount` still counts across the entire system.
- Suggestions or highlight snippets expose content from unauthorized documents.
- The index retains stale ACLs and continues returning data after revocation.
- An `OR` branch in the search query accidentally drops the tenant or authorization condition.

This lesson uses a multi-tenant payment request list to design search scope, queries, outputs, and tests for those data leakage paths.

## 2. Authoritative scope and user filters are two different things

A general model:

```text
Results =
    readable_resources(actor, action, context)
    INTERSECT keyword_matching_resources
    INTERSECT valid_business_filters
```

Afterward, return only the fields and metadata that the caller is permitted to know.

| Component | Authoritative source | Example |
| --- | --- | --- |
| Active tenant | Identity and server-verified tenant selection | Tenant A |
| Read scope | Roles, relationships, ownership, delegation, and current policy | Unit A1 plus a few shared records |
| Business filter | Client-supplied proposal, validated by server | Pending approval state |
| Keyword | Search input within the contract | Request code or supplier name |
| Projection and aggregates | Policy on what information may be disclosed | Summary, status counts, no bank account details |

Filters may only select within or narrow the set permitted by policy. They are not a permission-granting assignment.

### 2.1. Missing filters must not drop the protective scope

If the client omits `unitIds`, the API may search across the entire set the caller is authorized to access. That is different from searching the entire tenant or the entire system.

If the client sends an empty set, the contract must define whether that means no units selected or an invalid value. Never let a convenience branch turn an empty set into dropping the authorization condition.

### 2.2. Out-of-scope requests can be intersected or rejected

One API may take the intersection of the requested units and the authorized scope; another may reject an unacceptable scope request. Both require a clear contract and must avoid unnecessarily disclosing information about unauthorized units.

In all cases, never treat client-supplied `unitIds` as the list of authorized units.

## 3. Permission to use search differs from permission to read each object

A role may be allowed to open the search screen while only being permitted to read records it handles. The `PAYMENT_SEARCH` permission does not automatically grant permission to read every payment request.

A read action used to determine scope might be:

```text
PAYMENT_READ_SUMMARY
```

The authorized set can come from multiple sources:

- Record ownership according to policy.
- Read permission within a unit or set of units.
- Active assignments.
- Sharing grants on specific objects.
- An audit engagement with its own scope and time bounds.

These sources must preserve the proper tenant, action, validity period, and conditions. Being shared a single record does not automatically grant permission to search all records belonging to the same owner or the same unit.

### 3.1. Having multiple sources does not mean every source is broad

For example, the actor has read access to all of A1 and is individually shared record X in A2. Valid results may include A1 and X, not all of A1 plus all of A2.

An empty list of authorized units also does not necessarily mean the actor has no data: they may still have ownership or individual grants. Each empty source contributes a non-matching branch, without opening up the entire query.

### 3.2. Scope must belong to the right actor and context

A person belonging to multiple tenants may only use the permissions of the tenant currently being evaluated. Caches, query plans, or cursors from one context must never automatically apply to another context.

If cross-tenant search exists for platform operations, it requires a separate action and authority domain. Never turn an omitted tenant into a global mode on a standard endpoint.

## 4. Search input contracts must distinguish permissions from preferences

Example:

```http
POST /payment-requests/search
Authorization: Bearer <access-token>
Content-Type: application/json

{
  "text": "nhà cung cấp",
  "filters": {
    "unitIds": ["unit-a1"],
    "states": ["PENDING_APPROVAL", "APPROVED"]
  },
  "sort": "CREATED_DESC",
  "pageSize": 25,
  "cursor": null
}
```

The server must validate the schema, limits, and supported operators. Tenant, canonicalized actor, effective permission lists, and administrative flags must never be taken from the request body as a trusted source.

Fields like the following must not widen scope on their own:

```text
includeAllTenants
ignoreAcl
effectiveRole
asAdmin
allowedUnitIds
skipAuthorization
```

If an option such as `includeArchived` is supported, it still requires permission to read the corresponding archived data. A checkbox must not bypass other protective conditions.

### 4.1. Empty or wildcard queries are not automatically privilege escalation

An API may allow an empty keyword to mean listing all data within scope. That is a business choice that needs appropriate resource limits.

A security issue arises when a broad query drops the authorization predicate, or when a special operator can replace the root query with a different scope.

### 4.2. Never accept a pre-built scope from the client

A type name such as `AuthorizedScope` provides no guarantee if it is deserialized directly from the request. The scope must be constructed by an authoritative authorization path and bound to the actor, tenant, action, and required revision.

## 5. Combine predicates with correct logical semantics

A tenant condition can be neutralized even when every value is safely bound:

```sql
-- Scope-unsafe if the OR branch is not properly grouped.
WHERE p.tenant_id = :verifiedTenantId
  AND p.org_unit_id = ANY(:authorizedUnitIds)
  AND p.display_reference ILIKE :pattern
   OR p.supplier_display_name ILIKE :pattern
```

The supplier name branch can match without being constrained by all preceding conditions. This is an authorization logic flaw, not necessarily SQL injection.

Mandatory protective conditions must be grouped outside the search branches:

```text
tenant_predicate
AND authorization_predicate
AND business_filter_predicate
AND (text_match_1 OR text_match_2 OR text_match_3)
```

OWASP emphasizes combining authorization constraints with tenant and application predicates using `AND`, and never silently dropping an expression that cannot be translated into a query. [OWASP: Authorization Decisions and Output Handling](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Decisions_And_Output_Handling_Cheat_Sheet.html#security-considerations)

### 5.1. OR still has a valid place inside the authorization predicate

A policy may permit reading if the actor is the owner, belongs to an authorized unit, or holds a direct grant. This is a server-defined `OR` group placed inside mandatory boundaries such as tenant.

Never mix `OR` clauses from client queries with the `OR` across authorization sources and blur the boundary between the two groups.

### 5.2. Values are not syntax

Bind keywords and filter values. Structural choices such as field names, sort order, or operators must come from a supported set and be checked for permission to use.

Never concatenate a policy engine debug string or raw query DSL into SQL. Being signed or originating from a trusted service does not automatically make a string a safe query language for arbitrary execution.

## 6. SQL example of search scope with multiple authorization sources

Suppose a simple policy allows reading summaries of non-archived records when the actor is the owner, has unit permissions, or holds a usable object grant.

```sql
SELECT p.id,
       p.created_at,
       p.display_reference,
       p.supplier_display_name,
       p.state,
       p.amount_minor,
       p.currency
FROM payment_request p
WHERE p.tenant_id = :verifiedTenantId
  AND p.archived_at IS NULL
  AND (
        p.owner_subject_id = :verifiedSubjectId
        OR p.org_unit_id = ANY(:authorizedUnitIds)
        OR p.id = ANY(:authorizedDelegatedRequestIds)
      )
  AND (
        p.display_reference ILIKE :validatedPattern
        OR p.supplier_display_name ILIKE :validatedPattern
      )
  AND p.state = ANY(:validatedRequestedStates)
ORDER BY p.created_at DESC, p.id DESC
LIMIT :fetchCount;
```

This is illustrative PostgreSQL SQL with properly typed bound parameters, including ID arrays if used. A cursor-based variant needs a compatible position predicate while preserving all mandatory authorization groups.

The `authorized...` lists are computed by the server from current authorization sources under the contract, not renamed values from the request. Object grants must match the action and still be usable, not merely have a record existing.

Real-world policies may include more complex classification, ownership, delegation, or temporal conditions. This example is not a universal authorization formula for all payment records.

### 6.1. Overly large ID lists need a suitable mechanism

Lists can be replaced with relations, `EXISTS`, or query plans with equivalent semantics. Never truncate an authorization list and treat the result as the full permitted set, nor drop restrictions when a limit is exceeded.

If the source can only return a confirmed subset, the API must distinguish a bounded result from a complete search conclusion.

### 6.2. Joins must preserve relationships and tenant boundaries

If searching across a supplier table, join or use `EXISTS` on the exact relationship, including tenant when required by the model. Permission to read payments does not authorize a faulty join that pulls supplier data from another tenant.

If supplier names are copied into a read model as in the example, manage the source and disclosure level of that field; denormalized data does not lose its sensitivity simply by sitting in a search table.

## 7. Which fields can be searched is also an authorization question

A caller may be allowed to read summaries but not know the payee bank account. If the API allows exact filtering by bank account number and returns a count, the caller can still probe whether a secret value matches.

Capabilities should be classified per field:

| Capability | Example |
| --- | --- |
| Return | Display record code, status |
| Keyword search | Search on published code or supplier name |
| Filter | Select supported status or date range |
| Sort | Sort by creation time or allowed fields |
| Facet or aggregate | Count by status within scope |
| Highlight or snippet | Excerpts from fields permitted to be viewed |

Never assume a field hidden from the response can still be used for searching, sorting, or aggregation. If the product intentionally provides match probing without returning the raw value, that is a distinct permission and information-exposure risk requiring dedicated design.

### 7.1. Search-all-fields can exceed the contract

An engine may index more fields than the UI displays. Do not let keyword searches default to searching every internal field, attachment, or metadata if the caller lacks permission for that content.

Restrict searchable fields in the plan and inspect nested structures. A newly added index field should not automatically become a public search channel.

### 7.2. Projection is not merely deleting a field on the frontend

The server must return only the granted representation. Never load full sensitive data into the browser and merely hide it via UI styling.

For policies with multiple visibility levels per record, mappers or query projections must apply row-level permissions rather than relying on a single response-wide role.

## 8. Counts, facets, suggestions, and snippets are all protected outputs

### 8.1. Counts and facets

Even when the hit list is properly filtered, a system-wide count can still leak the existence or distribution of data. Facets by supplier, unit, or status also require the same authorized scope and corresponding aggregation permissions.

The count of the entire matching set is not the count of the current page. Both must be clearly defined, and neither may count out-of-policy data.

Some APIs return an estimate; the word "estimate" does not authorize including unauthorized data in the calculation.

### 8.2. Suggestions and autocomplete

A suggestion drawn from private document titles or other users' search histories can disclose data even when zero hits are returned.

Suggestion sources need appropriate scope and field conditions. Do not use a single global dictionary and assume the main result list handles all leakage.

### 8.3. Highlights and snippets

Snippets must be generated from fields and content versions the caller is permitted to view. Do not extract snippets from the full document and merely omit certain fields from the JSON object.

User-entered content may contain special display characters. Renderers must handle them safely; permission to read a snippet does not include permission for document content to execute in the viewer's browser.

### 8.4. Scores, explain output, and internal metadata

Review scores, ranking reasons, or diagnostic information exposed by the API. They may depend on out-of-scope data or internal structures the UI should not know.

Do not assume every engine leaks the same metadata; inspect the specific configuration and contract. If debug output does not need to be exposed, do not leave it enabled just for developer convenience.

## 9. Authorization filters need unambiguous outcomes

When a policy engine returns a filter or query plan, the exact semantics supported by the adapter must be understood.

An application model can distinguish:

| Outcome | Behavior |
| --- | --- |
| Permitted across requested domain | Still enforce tenant and mandatory application bounds |
| Fully denied | Return no protected data or its metadata |
| Conditional | Fully compile supported predicates |
| Indeterminate or unusable output | Do not treat as unrestricted |

Never use `null`, an empty list, or a filter parse error to ambiguously represent both "no permitted data" and "no check required".

### 9.1. Preserve semantics when translating policy

Nulls, missing attributes, membership relations, joins, and negation may be interpreted differently by two systems. Adapters must thoroughly validate translation; unsupported expressions must be handled explicitly rather than dropped so the rest of the query runs more broadly.

A debug string is not a safely executable query plan. Use structured representations and proper adapters rather than executing an arbitrary string as SQL.

### 9.2. A search decision does not authorize updates

The list of readable IDs is not automatically the list of IDs permitted to be approved, canceled, or deleted. Subsequent actions must still check object-level permissions at their own gates.

If a "select all matching results" button triggers a batch action, the batch must bind to the exact query or manifest and verify the corresponding action permissions rather than substituting search permission for execution permission.

## 10. Java example: building a plan from server scope and client filters

This snippet illustrates structuring a search service over data where authorization predicates can be applied at query time. Repositories, policies, types, and helpers must be implemented; constructor injection is omitted.

```java
@Service
public class PaymentRequestSearchService {
    private final PaymentSearchAuthorization authorization;
    private final PaymentSearchInputPolicy inputPolicy;
    private final AuthorizedSearchPlanner planner;
    private final SearchCursorService cursors;
    private final PaymentSearchRepository repository;
    private final PaymentSearchViewMapper views;

    @Transactional(readOnly = true)
    public PaymentSearchPage search(
            VerifiedActor actor,
            PaymentSearchInput input) {

        actor.requireAuthenticated();

        CanonicalSearchSpec requested =
                inputPolicy.validateAndCanonicalize(input);

        SearchAccessDecision decision = authorization.resolve(
                actor, SearchAction.PAYMENT_READ_SUMMARY);

        if (decision.isIndeterminate()) {
            throw new SearchAuthorizationUnavailableException();
        }
        if (decision.isDenied()) {
            return PaymentSearchPage.emptyWithoutProtectedMetadata();
        }

        CurrentSearchScope scope = decision.requireUsableScope();
        scope.requireBoundTo(
                actor.tenantId(), actor.canonicalSubjectId());

        AuthorizedSearchPlan plan = planner.combineByIntersection(
                scope, requested);
        plan.requireSupportedFieldOperations();

        SearchPosition position = cursors.verifyForRequest(
                input.cursor(), actor, plan);

        int pageSize = requested.effectivePageSize();
        int fetchCount = Math.addExact(pageSize, 1);

        List<AuthorizedPaymentRow> rows = repository.searchAuthorized(
                plan, position, fetchCount);

        AuthorizedPageWindow window = AuthorizedPageWindow.from(
                rows, pageSize);

        List<PaymentSummary> results = views.toAllowedSummaries(
                window.visibleRows(), scope.outputPolicy());

        SearchAggregates aggregates = repository.aggregateAuthorized(
                plan.withoutPageBoundary());

        String nextCursor = window.hasNext()
                ? cursors.issueFromLastVisibleRow(actor, plan, window)
                : null;

        return new PaymentSearchPage(results, aggregates, nextCursor);
    }
}
```

The `final` dependencies require an actual constructor. A read-only transaction does not automatically synthesize policies or synchronize permissions from an external IAM; appropriate sources and consistency guarantees must be designed for scope and query execution.

In this sample, scope denial is represented as an empty page without protected metadata. An API may choose to return an authorization error instead of an empty page; the choice must be consistent and must never compute global aggregates on the denied branch.

`combineByIntersection()` must preserve immutable tenant, action, and policy boundaries; it must not accept a raw client predicate that overrides scope. `AuthorizedSearchPlan` must be constructed by a trusted path, not a DTO deserialized directly from the request.

### 10.1. Repository contracts that must be proved

`searchAuthorized()` applies scope before `LIMIT` and returns only the columns needed for the permitted projection. `aggregateAuthorized()` preserves the exact same authorization and business filter predicates, while dropping pagination position if the count is defined across the full matching set.

If the data query and aggregate query must reflect the exact same data snapshot, use an appropriate consistency mechanism. An annotation alone does not guarantee every statement or external source sees the same state.

In the example, requested aggregates have already been restricted by the planner according to permissions. Never allow a caller who is only permitted to view summaries to add an aggregation over a protected field.

## 11. Search indexes and the stale ACL problem

An index is typically a read replica. When data or permissions change, index updates may lag behind.

Dangerous scenario:

```text
T1: B has permission to read record X; the index stores that ACL.
T2: B's permission is revoked at the authoritative source.
T3: The index has not updated yet; search continues returning X to B.
```

Define the acceptable revocation lag and the mechanism to meet it. Storing only the tenant in each document is insufficient when permissions also vary across objects within the same tenant.

### 11.1. Three design approaches to evaluate against real capabilities

| Approach | What must be ensured |
| --- | --- |
| Search at the authoritative source with authorization predicates | Query, policy, and output maintain the required consistency level |
| Engine enforces sufficiently fresh authorization | ACLs, revisions, or sync protocols meet revocation deadlines and cover all related outputs |
| Engine finds candidates only; primary source rechecks | Unverified candidates are not disclosed; final data and metadata use only confirmed results |

No approach is automatically correct simply by bearing a product label or access-control category. Verify the actual guarantees of the system.

### 11.2. Rechecking hits does not fix all stale metadata

If denied hits are dropped at the primary source while counts, facets, or snippets from the stale index are still returned, information can still leak.

With a candidate model, disclose only confirmed content and discard or recompute metadata as needed. Estimated results must also not draw from unauthorized sources merely because they are not exact.

### 11.3. Bounded candidate scans must be expressed accurately

After post-filtering, a batch of candidates may yield fewer than N authorized rows. If scanning continues, bound the cost and do not disclose rejected IDs through continuation tokens or progress info.

If it is not yet possible to conclude whether more authorized results remain, do not claim the set is exhausted or set `hasNext=true` merely because the index still has raw hits. A dedicated incomplete-search status or continuation mechanism compatible with metadata policy may be needed.

Signals about scan depth or latency must also be evaluated against required security guarantees. If the current architecture cannot satisfy the contract, change the search approach or narrow the feature rather than pretending final hit filtering solves everything.

## 12. Pagination and cursors must preserve scope

An authorized first page does not guarantee subsequent pages are authorized. Every subsequent request must verify the actor, tenant, current permissions, and cursor binding to the query under the contract.

A cursor may need to protect:

```text
resource/action
tenant and principal or scope
query digest
sort and traversal direction
position or read view
appropriate revision and expiration
```

A cursor is not a credential. An integrity-protected token does not authorize reusing stale permissions after revocation or accessing a different tenant.

### 12.1. Do not arbitrarily expose positions from unauthorized rows

For queries filtered by permissions before `LIMIT`, the cursor can be derived from the last returned row according to the chosen algorithm. For candidate scans, internal positions may relate to data not yet authorized for disclosure and require dedicated protection.

An HMAC does not conceal payload contents. If a cursor contains rejected candidate IDs or metadata, it cannot be treated as secret simply because the client cannot tamper with it.

### 12.2. Live search is not a permanent snapshot

Data and permissions can change between pages. Define live or snapshot mode and how to restart when scope changes.

A data snapshot does not grant perpetual read access. Exports or read views need policies covering expiration, revocation, and permitted outputs.

## 13. Archives, related entities, and secondary search paths

### 13.1. Archived data is not just a UI filter

If archives require distinct permissions, `includeArchived=true` must be combined with the corresponding permissions per scope and per source. Do not take an archive permission in A1 to unlock shared data in A2 if that source does not allow it.

Records deleted or hidden by policy also need dedicated rules. Changing a display parameter must not drop mandatory protective boundaries.

### 13.2. Parent relationships do not automatically cover all child data

Finding an order does not automatically authorize reading every associated payment, voucher, or supplier record. Fields or relationships included in hits must have an appropriate disclosure policy.

When filtering through child tables, ensure joins follow the exact relationship. A child ID of the right type belonging to a different parent must not leak data or push the query out of scope.

### 13.3. Exports, reports, and administrative search

Exports must never run an unauthorized query on the assumption that "the user already filtered on screen." Export workers need bound scope or commands and an appropriate re-evaluation contract.

Reports, dashboards, support APIs, and autocomplete endpoints are also read paths. Do not guard only the primary search endpoint while leaving these paths returning broader data.

## 14. Caching, permission timing, and data-layer defenses

### 14.1. Do not cache solely by keyword

A cache keyed by `text + filters` can return results from a broad-scope user to another user. Cache keys and usage bounds must include tenant, action, principal or scope, projection, and relevant revisions.

A short TTL does not automatically satisfy immediate revocation. When permissions change, the system needs a mechanism matching the freshness commitment of that read action.

### 14.2. Choose a meaningful decision point

"Current permissions" must be defined relative to the gate, read context, and declared source freshness. Never capture scope at the start of a long session and assume it stays valid for all future searches.

If permissions come from an external source, document synchronization bounds. When a required source is unavailable, never drop restrictions just to return results quickly.

### 14.3. Row-level security is an auxiliary layer with assumptions

PostgreSQL provides row-level policies, but certain privileged roles or table owners can bypass them depending on configuration. Verify the actual execution account and policies rather than assuming every query enforces the same boundary merely because the feature is enabled. [PostgreSQL: Row Security Policies](https://www.postgresql.org/docs/current/ddl-rowsecurity.html)

With connection pools, the connection's tenant or principal context must be set and managed according to a proper protocol. Never let a subsequent request reuse leftover scope from a previous request.

The data layer does not replace field-level permissions, outputs from a separate search engine, or paths that do not traverse the same mechanism.

## 15. Error responses and operational observability

A scope error need not confirm whether another tenant's unit or record exists. Malformed query inputs, lack of authorization, and authorization source failures must be distinguished in internal handling and recovery paths.

Never return a broader dataset when a filter fails to parse. An unsupported plan must not be replaced with match-all.

Audit or diagnostic logs can capture actor, tenant, action, query fingerprint, scope revision, output type, and authorization outcome. Avoid logging raw keywords or sensitive data unless required and protected by appropriate access controls.

| Signal | What to investigate |
| --- | --- |
| Search returns a count but zero authorized hits | Metadata may use a different scope or post-filtering may be incomplete |
| `OR` or wildcard queries produce unusually large result sets | Check predicate grouping and supported operators |
| Stale hits or suggestions appear after revocation | Index, cache, or authorization source may not meet required freshness |
| A user reuses a cursor or cache from another scope | Tenant or principal binding may be missing |
| Unsupported filter still succeeds with broader results | Adapter may be silently dropping mandatory expressions |
| Export differs in scope from search results | An alternate read path may be bypassing authorization |
| Empty predicate or empty scope turns query global | Disallowed access is being confused with unrestricted access |

An empty search result may be caused by data, filters, or scope; do not expose extra permissions just to distinguish cases the caller is not allowed to know.

## 16. Testing scope with controlled datasets

### 16.1. Fixtures must include out-of-scope data

Example setup:

```text
Tenant A:
  A1 contains records the actor is permitted to read.
  A2 contains records the actor is NOT permitted to read.
  One record X in A2 is individually shared with the actor.

Tenant B:
  Records sharing identical keywords with records in A.

Across groups, ensure overlapping fields, states, and timestamps so queries match.
```

If keywords only match authorized data, tests may fail to detect a dropped authorization predicate. Forbidden data must also match the search branches.

### 16.2. Permission and query matrix

| Scenario | Result to prove |
| --- | --- |
| Omit unit filter | Restricted to current scope, never implicitly tenant-wide |
| Send A2 instead of A1 | Does not open A2 beyond specific grants |
| Keyword matches tenant B in second `OR` branch | Tenant B remains excluded |
| Empty unit permissions but ownership exists | Only valid ownership source continues to apply |
| All permission sources deny | Zero protected hits or metadata |
| Single shared record in A2 | Only that record, not all of A2 |
| Empty or null unit filter | Follows contract without dropping protective predicates |
| Always-deny plan or authorization source failure | Never falls back to an unrestricted query |
| Unsupported filter operator | Handled explicitly without dropping the untranslatable part |

### 16.3. Testing fields and metadata

1. Keyword appears only in a field the caller is not allowed to search.
2. Counts and facets when forbidden rows match the same query.
3. Suggestions drawing private titles from a shared dictionary.
4. Snippets from old versions containing content no longer disclosed.
5. Sorting or aggregating on a hidden field creating an inference channel.
6. Exports running the same query through a different repository.
7. Raw debug output or explain plans returning out-of-scope data structures.

Verify every published output, not only the `items` array. A response without forbidden IDs can still fail requirements if metadata leaks them.

### 16.4. Comparing filters against object-level decisions

On a small enumerable fixture, compute the expected set using authoritative per-object read decisions and compare it with the search result set after applying the same business filters.

Do not use the query expression under test as both the implementation and the expected result. Include cases covering owner, unit, delegation, nulls, joins, and empty scopes to uncover semantic translation bugs.

On a fixed dataset, iterate through all pages to verify no forbidden rows appear, no authorized rows are wrongly dropped against the contract, and ordering or cursors behave correctly.

## 17. Testing permission changes and design pitfalls to avoid

### 17.1. Controlled changes between requests

Use explicit synchronization points or clear steps:

```text
Read the first page or run a search while permissions are active.
Revoke membership, grant, or change object relationship.
Keep the index or cache in a stale state per the test fixture.
Send search, count, suggestion, and next-page requests.
```

Results must honor the gates and revocation bounds committed by the system. Do not rely on an arbitrary sleep and assume every source has synchronized.

When output is required to depend solely on the authorized set, adding out-of-scope rows must not leak them through committed fields and metadata. If ranking uses broader statistics, evaluate that impact against policy rather than assuming ID filtering alone suffices.

### 17.2. Test every execution channel

Test direct APIs, UI flows, export workers, and support tools across the full scope they can invoke. Mocking a policy to allow everything or mocking a repository to return a pre-cleaned list does not prove the query enforces scope.

Guarantees around queries, transactions, connection context, and adapters need integration tests at the appropriate layer. Correctness of an isolated `canRead()` function does not prove every search output uses it.

| Practice | Why it is wrong | Alternative |
| --- | --- | --- |
| Treating unit filter as unit permission | Client can select a broader scope | Intersect server scope with client filter |
| Tenant predicate preceding an ungrouped `OR` | Trailing branches can bypass it | Clearly separate mandatory group from search group |
| Treating search permission as permission to read all objects | Skips object-level authorization | Enforce read policy with proper action and scope |
| Allowing hidden fields to be searched by default | Enables probing undisclosed values | Explicit permissions for searchable, filterable, and aggregatable fields |
| Filtering hits while keeping global counts | Metadata still leaks data | Apply identical scope across all outputs |
| Assuming index ACLs are always fresh | Revocations may lag behind replicas | Freshness protocol or primary-source recheck |
| Rechecking N hits and assuming pagination is right | Can yield short pages, wrong `hasNext`, or candidate leaks | Complete design for scanning, metadata, and bounds |
| Dropping filters on empty scope or error | Turns insufficient permissions into full access | Distinguish deny, conditional, and indeterminate |
| Using signed cursors instead of authorization | Allows reusing stale scope or crossing callers | Re-verify authorization on every request |
| Skipping scope on internal exports | Creates a broader read path than the main API | Bind scope and action at the export worker |
| Skipping real-principal tests due to row security | Other accounts or sources may bypass RLS | Test with actual execution principals and data paths |

## 18. Design exercise

Design payment request search for a multi-tenant system. An actor has permissions across unit A1, is individually shared one record X in A2, is permitted to read summaries only, and can use status filters, counts, facets, and autocomplete.

Describe:

1. Which sources construct the authoritative scope, and how it differs from client filters?
2. How are tenant predicates, authorization sources, and keyword branches grouped?
3. Why does individual access to X not open all of A2?
4. Which fields may be returned, searched, filtered, sorted, faceted, or snippeted?
5. How do counts, suggestions, exports, and subsequent cursors preserve the exact same scope?
6. When the index has not yet updated ACLs or permissions are revoked between two pages, what does the system guarantee and via what mechanism?
7. What are the outcomes for an empty scope, an authorization source failure, or an untranslatable filter?
8. Which fixtures and assertions prove no out-of-scope data appears in either hits or metadata?

A sound design preserves authorization across the entire search surface: from candidate selection, predicate composition, and pagination through every disclosed field and metadata item, even when data or permissions change between reads.
