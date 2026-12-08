# Sensitive sort prevention: preventing data disclosure through sort order

## 1. Lesson objective

In the **Sorting Rules** chapter of the **Business Logic Security** module (service code: SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY), **sensitive sort prevention** is preventing a query from using sensitive attributes to determine an ordering that the caller is not authorized to observe.

Hiding `amount`, `balance`, or `internalRiskScore` from JSON does not necessarily keep those attributes secret. If the API still allows sorting by them, the positions of individual objects can reveal greater-than/less-than relationships, grouping, or internal state changes.

This lesson focuses on object/field permissions, sort contracts, pagination, business side effects, and testing ordering-exploitation scenarios.

After this lesson, you will be able to:

- Distinguish row read permission, field disclosure, and permission to use a field as a sort key.
- Identify leaks through sort keys, defaults, secondary keys, cursors, and metadata.
- Design a public sort-key set with clear server mappings.
- Keep scope and field policies intact across the entire candidate set being sorted.
- Separate list display from rules selecting items for approval or disbursement.
- Test that changing hidden data does not alter public order outside policy.

## 2. Ordering is also a form of data disclosure

Suppose a caller may view record IDs A, B, and C, but may not view `internalRiskScore`.

Internal data:

~~~text
A: score = 10
B: score = 90
C: score = 20
~~~

If the API allows:

~~~text
sortBy=internalRiskScore&direction=ASC
~~~

and returns A, C, B, the caller learns the relative ordering of the scores even though the response contains no score field.

Reversing the direction can confirm that relationship. If the caller also knows the values of some reference records or has additional filters, multiple queries can help infer value ranges.

A single sort does not reveal every exact number by itself. However, it discloses meaningful information that policy may intend to keep confidential.

### 2.1. Facts easily leaked through sorting

| Internal attribute | Inferable information |
|---|---|
| Credit limit/balance | Relative comparison across customers or accounts |
| Fraud/risk score | Investigation priority or internal classification order |
| Internal approval threshold | Groups subject to different thresholds or workflows |
| Hidden priority | Which objects are prioritized on the server side |
| Private event time | Ordering of an unpublished event type |
| Secret count/aggregate | Alert counts, total obligations, or size of related sets |
| Nullable sensitive field | Which objects do or do not hold sensitive information |

Even null ordering can partition objects based on facts the caller is not allowed to know.

### 2.2. Not only client-requested sorts

Sensitive information can reside in:

~~~text
explicit sort keys
default sort when omitted by the client
secondary/tertiary keys
pagination tie-breakers
derived keys or aliases
group order
cursors containing key values
exports or other list endpoints
~~~

Blocking the name `internalRiskScore` in query parameters is insufficient if a default or a `recommended` alias still uses that exact score.

## 3. Three permissions to distinguish

| Permission | Question |
|---|---|
| Row access | Which objects may the caller know about/read? |
| Field disclosure | Which attributes of each object may the caller know? |
| Sort usage | Which attributes may the caller use to order the queried set? |

A caller may be allowed to read basic information for many records while only allowed to view `amount` in one organizational unit.

If the entire mixed set is sorted by `amount`, records whose amounts may not be viewed are still placed into comparison relationships. Merely redacting `amount` on those rows does not prevent order leakage.

### 3.1. Absence from the response body does not prove sorting is permitted

A sort may only need the field in the query/index without selecting it into the response. That does not make using the field any less sensitive.

Similarly, a field may be permitted for display while the product still restricts sorting by it due to cost or query contracts. Data permissions and resource budgets are separate dimensions.

### 3.2. Blocking server sort does not revoke granted data

If a caller is permitted to view a value fully on every row, they can sort the received data client-side themselves.

The controls in this lesson aim to avoid using unauthorized attributes to disclose ordering while preserving resource contracts. They do not promise to prevent all inference or sorting over legitimately granted data.

### 3.3. Each action has its own scope

Search/list permission does not automatically include broad exports or selecting payout order.

`sortBy` on a list screen and the selection policy of a business-execution batch may need to be governed differently. Changing display order must not become a way to bypass mandatory priority rules.

## 4. Illustrative business model

The example uses a list of purchase requests within a tenant:

~~~text
Public/basic fields per scope:
  requestId
  publicCode
  createdAt
  displayName

Permission-dependent fields:
  amountMinor
  budgetOwner

Internal fields:
  internalRiskScore
  reviewWatchFlag
  privateEscalationAt
~~~

Sample policy:

- Basic sorting accepts only published keys granted to the endpoint.
- Risk/watch/private events must not be used to generate public order.
- `amountMinor` is sortable only when sort permission and data scope conditions are met.
- Default sort is `createdAt` with a designated safe tie-breaker.
- Tenant/object scope predicates are always present in the dataset.
- Approve/execute actions use separate business policies, not a client-declared order.

These are illustrative choices. A product may intentionally publish partial priority or metrics, but must clearly define what information may be observed.

### 4.1. A public label does not make a sensitive key safe

Renaming `riskScore` to `recommended` or `relevance` does not change the underlying facts determining the order.

If the product truly intends to publish a priority, it should have an appropriate contract and data source for that disclosure level. Do not hide the original key behind an innocuous name and assume it no longer leaks.

### 4.2. Redaction is not the final fix

Dangerous pipeline:

~~~text
Sort all rows by hidden score.
Paginate.
Strip score from response.
~~~

By the time the field is stripped, ordering information has already been converted into row positions and page boundaries.

Sort policy must be decided before building the query/order, not merely handled in the serializer.

## 5. Sort key registry by public contract

A sample policy:

| Public key | Permitted semantics | Conditions |
|---|---|---|
| CREATED_AT | Published creation timestamp | Valid row scope and list permission |
| PUBLIC_CODE | Public record code per view | Clear comparison/normalization contract |
| DISPLAY_NAME | Display name the caller may use | Do not use names from out-of-scope related objects |
| AMOUNT | Monetary value of the record | Dedicated sort permission and field permission across entire query scope per sample policy |
| PUBLIC_PRIORITY_BAND | Approved priority tier for disclosure | Use public band only, do not add hidden score within the same band |
| No key for internalRiskScore | Not granted via this endpoint | Do not auto-generate keys from entities/indexes |

Public keys are mapped via managed server code/configuration. Do not treat the list of all entity properties as the default sort list.

### 5.1. Allowlist by semantics, not only by name

A definition needs to describe:

~~~text
public key
comparison type
server-controlled column/expression
related joins or data sources
disclosure level
required capability and scope
supported direction/null/collation
execution budget
~~~

A key present in the registry can still be wrong if the actual expression uses private risk instead of the approved value. The registry must reflect true logic, not just a renamed label.

### 5.2. Do not use a blocklist of a few sensitive words

Blocking `riskScore` while still allowing clients to pass arbitrary property paths can miss:

~~~text
customer.risk.score
internal_profile.score
reviewFlags.count
calculatedPriority
~~~

The allowed key set should be closed per endpoint/action. Compatibility aliases, if any, must map to a canonical key before checking permissions, duplicates, and cursors.

There is no need to support every path an ORM or search engine can understand.

### 5.3. Permissions must cover the entire candidate set

Suppose an actor may view `amount` in `branch-a` but only basic info in `branch-b`. The query covers both branches.

The sample policy does not allow sorting the entire query by `AMOUNT`. Do not check `amount` permission only on the first row or current page, because ordering has already used values from other rows before pagination.

You can require narrowing the query to an authorized scope or reject the sort per contract. Do not silently drop valid rows just to avoid checks without documenting the semantics.

If required scope/field permissions cannot be determined, do not fall back to sorting across all data.

## 6. Controlling the entire key chain

### 6.1. Secondary keys must also be authorized

Caller sends:

~~~json
{
  "sort": [
    {
      "key": "CREATED_AT",
      "direction": "DESC"
    },
    {
      "key": "internalRiskScore",
      "direction": "DESC"
    }
  ]
}
~~~

The second key can leak risk among records sharing the same `createdAt`. Validating only the first element is insufficient.

Server-appended keys must also be reviewed just like caller-requested keys.

### 6.2. Safe and stable tie-breakers

An order might be:

~~~text
createdAt DESC, public requestId DESC
~~~

if both attributes are authorized for observation/use and `requestId` is an appropriate unique key.

Do not use hidden risk, private timestamps, or internal flags as tie-breakers simply because they are convenient.

Tie-breakers provide deterministic ordering when primary keys match. They do not automatically create an immutable snapshot when data or permissions change across requests.

### 6.3. Defaults must be evaluated like requested sorts

No sort parameter does not mean any internal order may be used.

The default for an ordinary read endpoint must not silently use `internalPriority`. If an endpoint intentionally returns a conditional priority order, that disclosure level must be authorized and documented.

Invalid keys should be handled per contract, such as explicit rejection. Do not treat invalid input as missing and fall back to another broad or sensitive default.

### 6.4. Key-count limits and semantics

You can limit the number of caller-requested keys, e.g., at most two keys before approved server tie-breakers. That number is a product policy, not a general safety guarantee.

Reject duplicate canonical keys or conflicting directions per contract. Do not let the parser pick the first key while the backend picks the last.

Null ordering, collation, or locale, if selectable, must also lie within a server-permitted set. Do not accept raw SQL/function/collation strings from clients.

## 7. Java illustration of a sort compiler

The code below is a sketch, not a standalone library or application. Actor and query scope are already verified; inputs have structural bounds.

~~~java
CompiledSort compileSort(
        Actor actor,
        AuthorizedQueryScope scope,
        SortCommand command) {

    sortLimits.requireAllowedUserKeyCount(
            command.requestedKeys().size());

    var inputs = command.requestedKeys().isEmpty()
            ? defaults.forEndpoint(actor, scope)
            : command.requestedKeys();

    var keys = new ArrayList<CompiledSortKey>();
    var seen = new HashSet<CanonicalSortKey>();

    for (var input : inputs) {
        var definition = sortRegistry.requirePublicKey(
                input.key());
        var direction = directions.decodeStrict(
                input.direction());

        sortPolicy.requireAllowedForWholeScope(
                actor, scope, definition, direction);

        if (!seen.add(definition.canonicalKey())) {
            throw new DuplicateSortKey();
        }

        keys.add(new CompiledSortKey(
                definition.serverExpression(),
                direction,
                definition.approvedNullOrdering(),
                definition.approvedComparison()));
    }

    tieBreakers.appendApprovedUniqueKeys(
            actor, scope, keys, seen);

    return new CompiledSort(
            List.copyOf(keys),
            scope.reference(),
            scope.permissionVersion(),
            sortPolicy.version());
}
~~~

### 7.1. Parts that must be authoritative

`serverExpression` is provided by the registry, not taken from input. It must be a column/expression evaluated for both data disclosure and cost.

`requireAllowedForWholeScope` checks permission to use the key for the current query set per contract, not just the actor's general read permission.

`appendApprovedUniqueKeys` must not be another place that silently appends `internalRiskScore`. Appended keys also require verification and logging.

Helpers must use mandatory validation, not Java `assert` for security.

### 7.2. Parameter binding does not replace an identifier allowlist

Parameter binding is appropriate for values such as tenant, filters, and cursor boundaries. A raw user-supplied field name or expression cannot be considered safe just because other values are bound.

Do not concatenate arbitrary input directions or property paths into `ORDER BY`. The compiler maps from finite permitted values to server-controlled query structure.

A SQL-syntactically valid but sensitive key must still be blocked by policy. Preventing injection and preventing disclosure are two distinct controls.

### 7.3. Errors need not list all internal fields

You can return a code such as `SORT_NOT_ALLOWED` or `SORT_SCOPE_NOT_SUPPORTED` per contract.

Do not reveal that secret fields exist, table/join names, or details like “this key contains customer X's risk level” in explanations.

If returning allowed keys to the UI, that list must also reflect the permissions and endpoint and is only a snapshot; checks are still required when commands/queries arrive.

## 8. Derived keys and coarse buckets do not automatically prevent disclosure

### 8.1. Renaming does not change the information

A monotonic expression of the score preserves score ordering. Returning positions instead of values can still leak relationships.

A hashed key or transformed code must also be evaluated for the information that ordering or order changes disclose. It does not become safe merely because the caller cannot read the original expression.

### 8.2. Buckets are an intentional disclosure choice

A product may expose `PUBLIC_PRIORITY_BAND` such as `LOW`/`NORMAL`/`HIGH` per policy.

If sorting by band is permitted, accept and document that callers can observe those tier groupings. Within the same band, use allowed tie-breakers such as `createdAt`/`requestId` instead of the raw score.

Do not call it “completely hidden risk” if the order within each group still sorts finely by risk.

### 8.3. Aggregate/group ordering can also be sensitive

Sorting customers by total obligations, alert count, or blocked transaction count can reveal related data even when child records are not returned.

Permission to view a parent profile does not automatically grant permission to sort by every aggregate of its children. Policy is needed for the exact aggregate information and scope, including inferences from small groups or repeated queries if protection is required.

## 9. Queries must logically enforce scope before order/page results

### 9.1. Do not sort/top-k over a broad set and filter permissions afterward

Dangerous pipeline:

~~~text
Take top 20 across the whole set by a key.
Drop unauthorized rows in the application.
Return remainder and broad-set metadata.
~~~

Missing row counts, boundaries, or totals can reflect out-of-scope rows. If the key is also sensitive, leakage is even greater.

Logical query needed:

~~~text
readable authorized set
    → accepted search/filter conditions
    → granted sort
    → contract-compliant pagination/output
~~~

The optimizer's physical execution order does not necessarily match SQL clause placement. What must be ensured is query semantics and disclosed data.

### 9.2. Do not use a sensitive field merely because it is not in SELECT

~~~sql
SELECT request_id, public_code
FROM purchase_request
WHERE tenant_id = :verified_tenant_id
ORDER BY internal_risk_score DESC;
~~~

The score is absent from the projection, yet ordering still depends on it. This query is inappropriate for views barred from observing risk as a criterion.

The same applies to hidden joins/aggregates, null ordering, or subqueries.

### 9.3. Scope must come from an authoritative source

Clients may suggest a branch filter, but do not themselves define `allowedBranchIds`.

If scope is empty, do not drop the scope condition to sort the whole table. If sorting is not permitted in the current scope, do not run a broad query and try to redact afterward.

Counts, facets, ranking explanations, and exports must also obey their data policies.

## 10. Cursors must not become copies of secret keys

### 10.1. Base64 or signatures do not hide contents

A cursor containing:

~~~json
{
  "lastRiskScore": 91,
  "lastResourceId": "request-88"
}
~~~

can directly expose the score if only encoded or signed.

Signatures protect protocol integrity, not confidentiality. An encrypted or opaque cursor also cannot fix an external response order that already leaks score relationships.

The design must address both allowed sort keys and cursor contents.

### 10.2. Use only permitted boundaries or appropriate opaque state

With safe sorting `createdAt DESC, requestId DESC`, boundaries can rely on permitted values of that exact representation.

Example next-page query, assuming both fields are non-null and comparison semantics are defined:

~~~sql
SELECT r.request_id, r.public_code, r.created_at
FROM purchase_request r
WHERE r.tenant_id = :verified_tenant_id
  AND r.branch_id IN (:authorized_branch_ids)
  AND (
       r.created_at < :last_created_at
    OR (
         r.created_at = :last_created_at
         AND r.request_id < :last_request_id
       )
  )
ORDER BY r.created_at DESC, r.request_id DESC
LIMIT :page_size;
~~~

This is a conceptual example; limit/binding syntax and data-type semantics must match the real backend. Other object-scope constraints must still be added if required by policy.

Do not treat client-supplied standalone boundaries as proof of authorization. Cursors must be verified per contract.

### 10.3. Bind cursors to query and view

Dependencies may include:

~~~text
tenant
caller or granted view scope
canonical query/filters
all sort keys/directions/null/comparison policies
result snapshot or version if applicable
permission/projection/sort policy version
purpose and expiration
~~~

A cursor from an operator permitted to sort `AMOUNT` must not unlock the same ordering/field for someone who only reads basic info.

When queries or permissions change, restarting may be required per policy. Do not fall back to a different sort while pretending to continue the same set.

### 10.4. Tie-breakers are not snapshot isolation

A trailing unique key makes ordering deterministic on an unchanged set. It does not guarantee all pages reflect a snapshot if data is being inserted, deleted, or modified in sort keys.

If the business needs a stable set for reports/decisions, an appropriate snapshot or manifest mechanism is needed. Under current permissions, the corresponding read policy must still be enforced.

Do not use hidden timestamps/scores to “stabilize pagination” when the caller is not permitted to observe that key.

### 10.5. Field scope must apply across the entire query

Do not check `AMOUNT` permission only for rows that landed on the page and declare the sort valid. Rows outside the page can also affect positions and boundaries.

A policy may allow sorting `amount` after the query is explicitly narrowed to an authorized branch. That narrowing must be verified and documented, not silent out-of-contract filtering.

## 11. Display sort differs from task-selection rules

### 11.1. Selecting top-k can cause business side effects

For example, an endpoint “process next 10 requests” may use ordering to decide which items get approved/executed.

If business rules require processing by priority or request age, do not let the caller pass an arbitrary sort and replace the selection policy.

Permission to read/sort a field does not grant authority to use that field to steer payout flows or skip mandatory requests.

### 11.2. Server determines mandatory selection policy

A flow might be:

~~~text
Verify action and tenant permissions.
Identify eligible item set.
Apply authoritative selection policy.
Claim/lock/version selected items.
Re-check required permissions and state.
Execute transaction/operation per contract.
~~~

The UI can display a different order without changing the worker's selection policy.

If callers are allowed to choose a priority mode, the modes must be granted business choices, not raw `ORDER BY`.

### 11.3. Selection endpoints can also indirectly disclose order

If a caller triggers “next” and sees all selected items, they can observe the effect of the internal selection policy.

Separating endpoints does not automatically eliminate disclosure. Actions, outputs, and the level of information revealed to the caller must be controlled.

Workers may use an internal ordering valid under service authority. Do not reuse that query as a default public list merely because it already exists.

### 11.4. Per-item authorization remains necessary

A permitted sort/selection does not make selected items unconditionally approved.

Each item still requires corresponding state, revision, scope, limits, separation of duties, and duplicate-execution protection. When batching or causing side effects, transactions and operations must be managed per contract.

## 12. Cost, caching, and other output channels

### 12.1. Public sort fields can still be very expensive

Sorting over expressions, joins, or large sets can consume heavy resources even with a small `pageSize`.

Data allowlists should pair with limits on key count, queries/filters, page depth, deadlines, concurrency, and index/backend capabilities.

Do not conclude every scope/sort combination is cheap just because a field is indexed. Evaluate representative data and plans on the chosen backend.

### 12.2. Caches must preserve full order semantics

Dependencies may include:

~~~text
tenant and row/field scope
actor/permission version if needed
query/filter
canonical sort chain and directions
null/comparison/projection policy
pagination/snapshot
~~~

A cache key containing only the first key name can mix different secondary keys or directions. Caching by role can also mix two users with different object scopes.

If sort or field permissions change, cached data/cursors must follow revocation commitments. Do not serve a stale page with a sensitive order violating current permissions.

### 12.3. Metadata must not retain secret dependencies outside policy

If public representations must not change based on hidden scores, do not build `ETag`, `sortValues`, or ranking explanations from the score and return them to clients.

An internal version containing private changes may be unsuitable as a public view version. Determine which metadata may be published and from which data.

Do not return raw query plans/expressions or `lastSortValues` to unauthorized viewers, even in cursor errors.

### 12.4. Exports and notifications use matching policies

Safe UI sorting does not compensate for export files that still sort by or attach hidden scores or internal columns.

Exports need dedicated row/field/sort scopes matching granted permissions. If broader than regular views, that must be intentional and checked at creation/download per contract.

“Top requests” notifications or recommendation lists can also disclose ranks. Do not move an order forbidden in the API into an email/file and treat it as no longer a disclosure.

## 13. Auditing sort decisions

Can record:

~~~text
actor/tenant and action
endpoint/query reference
requested public keys
canonical keys actually applied
appended defaults/tie-breakers
relevant scope and policy versions
cursor/snapshot reference
necessary execution outcome/cost class
~~~

Do not log raw sensitive data or secret cursors by default. Allowed key lists on clients and actual sorts on the backend should be reconcilable during investigations.

A label like `sort=default` is insufficient if the default changes or depends on a sensitive internal rule.

Signals such as probing blocked aliases/keys, repeatedly toggling `ASC`/`DESC`, reusing broad-permission cursors, or turning to exports after blocked sorts should be reviewed in context rather than treated as standalone proof of an attack.

## 14. Testing information disclosed via order

### 14.1. Fixtures must force ties

Prepare three requests the caller may view:

~~~text
R1, R2, R3:
  same public createdAt
  public, unique requestId
  fixed display fields

Internal risk:
  R1 = 10
  R2 = 90
  R3 = 20
~~~

Following the sample policy: default is `createdAt DESC` and `requestId DESC` per defined ID semantics; risk must not be used.

Fixtures with identical `createdAt` expose secret tie-breakers. If all timestamps differ, tests might never touch dangerous secondary keys.

Add requests in other tenants/scopes and an actor with differing field permissions to test boundaries.

### 14.2. Scenario matrix

| Scenario | What must be verified |
|---|---|
| Valid `CREATED_AT` sort request | Matches contract and scope; tie-breaker allowed |
| Direct request for `internalRiskScore` | Sensitive sort does not run |
| Alias/nested path/different expression | Does not bypass registry/policy via alternative syntax |
| Valid first key, forbidden second key | Does not validate only the first element |
| No sort sent | Default does not use sensitive fields |
| Invalid sort key | Does not fall back to sensitive default or broad fallback |
| Two alias keys for same canonical field | Duplicates/conflicts handled explicitly |
| Unsupported `ASC`/`DESC` or null/collation | No raw structure injected into query |
| `AMOUNT` in mixed field-permission scope | Does not sort rows where amount use is unauthorized |
| Explicit narrowing to authorized scope | Can permit sorting per contract, does not over-block all cases |
| Nullable hidden flag | Does not leak null/non-null groups through ordering |
| Public bucket, internal risk changes within bucket | No hidden tie-breaker alters order |
| Cursor containing raw hidden sort value | Not disclosed via body/token/error logs |
| Cursor from broader view/actor | Cannot be used as new read/order permission |
| Permissions change after cache/cursor creation | Enforces validity commitments properly |
| Sort/top-k then permission filter | Tests catch out-of-scope row count/boundary/metadata |
| Export/notification uses separate default | Does not disclose a rank forbidden on main API |
| `select-next` endpoint accepts raw sort | Does not alter mandatory selection policy outside authority |
| Small page size with expensive sort expression | Execution budget still enforced |
| Rejected sort on read request | No jobs/business effects or query plan leakage |
| Redacting field from JSON | Still verify order/secondary keys do not use that field |

### 14.3. Change private facts, keep public facts constant

Run a valid query and record the public view. Then modify risk scores of R1–R3 without changing published facts or caller permissions.

Re-run the same query.

Under the sample policy, ordering, page boundaries, and public metadata must not change merely because risk changed. If differences appear, look for:

~~~text
secret default sort
secondary key
derived expression/alias
returned global/private result version
sortValues or cursor payload
risk-dependent cache/ranking logic
~~~

Compare per contract, excluding legitimate public variations such as request IDs. For cursors with random nonces, do not require identical token bytes; inspect semantics/binding and contained/disclosed data.

This test does not prove all timing side channels are eliminated, but it is very effective for catching policy-violating data dependencies.

### 14.4. Testing two-level buckets

If `PUBLIC_PRIORITY_BAND` is permitted for disclosure by policy:

~~~text
Case A:
  keep band constant;
  change only internal score within the band.
  Public order must not change because of score.

Case B:
  change band via a change permitted for disclosure.
  Order may change according to band sort.
~~~

Do not break valid functionality just to make all outputs invariant. Test the exact boundary of information intentionally disclosed.

### 14.5. Testing field permissions on mixed scope

Actor can read records of `branch-a` and `branch-b`, but may only use `amount` for `branch-a` per sample policy.

Test:

~~~text
Query both branches + AMOUNT:
    must not sort the whole set by amount.

Query only verified branch-a + AMOUNT:
    may be valid if capability still matches.

Query branch-a + AMOUNT + hidden risk:
    still blocked on the unauthorized key.
~~~

Do not determine permission solely from rows that happen to land on the first page. Later pages or boundaries can still be influenced by unauthorized data.

### 14.6. Testing row scope and metadata

Insert or modify out-of-scope requests in storage/index. They must not enter lists, counts, or boundaries outside the contract.

Specifically test queries taking top-k over a broad set and filtering in the application. Row counts on pages or totals may shift even though callers cannot see the extra rows.

Check `HEAD`/metadata, export files, and report endpoints as well if they disclose related representations or ranks.

### 14.7. Testing against the real query backend

Registry unit tests help catch forbidden keys. Add integration tests to verify the actual `ORDER BY`/DSL and results.

Verify:

- Field expressions match public mappings.
- Direction/nulls/comparisons match the contract.
- Tie-breakers are correct and unique as required.
- Tenant/object scope is enforced.
- Cursors use the right key chain and semantics.
- No repository layer silently attaches another order.

Mocking a compiler to return a pre-approved safe list will not detect defaults in the persistence/query layer.

## 15. Practical scenario: score hidden but still sorted within buckets

An API returns records in the same public priority band without `internalRiskScore` in the response.

Product allows sorting by band then `createdAt`. However, the repository uses:

~~~text
ORDER BY public_band DESC,
         internal_risk_score DESC,
         created_at DESC
~~~

Within the same band, callers still see which records have higher risk. Encrypting the cursor does not erase the already-disclosed ordering.

Fixes needed:

1. Identify which band information is approved for disclosure.
2. Use only that band as the first key.
3. Use `createdAt` and an appropriate unique public tie-breaker for the rest.
4. Remove raw risk from query order, cursors, and metadata/debug output.
5. Test that changing scores while keeping bands/public facts constant does not change order.
6. Review exports, aliases, caches, and other defaults sharing the repository.

If the business truly needs reviewers to see detailed risk ordering, grant a dedicated view/action for the right people and scope. Do not expose it to all readers via a `recommended` key.

### 15.1. Blocking only parameters can miss defaults

Callers do not need to know a field name if the API automatically returns “highest priority” by a private key.

Defaults are also disclosure decisions and must appear in specifications, audits, and tests. Do not treat a client omitting `sort` as proof the client is not observing sensitive information.

### 15.2. Selection outputs must also be evaluated

If a “process next” endpoint uses internal risk and returns the entire list in exact selection order, it can create an oracle similar to public sorting.

Internal execution rules may be valid, but the endpoint's caller must have matching action/output authority. Do not use a side-effecting feature to accidentally expose rankings forbidden on read endpoints.

## 16. Keeping policy and implementation synchronized

Adding a field to an entity must not automatically make it sortable. A new alias or default also requires evaluation of data disclosure, scope, cursors, and cost.

You can store the registry alongside endpoint metadata and generate documentation/coverage checks. However, tests that merely read back the registry do not prove expressions inside it have secure semantics.

Maintain independent test cases derived from policy, such as:

~~~text
readers do not observe risk order
every sort key in the chain is checked
hidden score does not alter public view order
amount sort does not exceed field scope
cursors/exports do not carry secret keys
~~~

If permissions can change between compile and execute, handle per chosen consistency/revocation commitments. Do not claim “instant real-time” permission checks if the architecture actually takes a snapshot at request start.

## 17. Sensitive sort prevention specification template

~~~text
Endpoint/action and row set:
Public sort keys:
Actual expression/data source per key:
Permitted comparative disclosure:
Required capability and field/scope coverage:

Default and all secondary/tie-breaker keys:
Direction, null, and comparison/collation policy:
Derived/bucket/aggregate sorts if any:
How raw property paths/expressions are handled:

Query/pagination/cursor binding:
What data appears in cursors/metadata:
Cache, exports, reports, and notifications:
Selection policy for top-k actions if relevant:
Execution budget and concurrency:

Audit and tests varying private facts:
Mixed-scope, alias, defaults, and backend query tests:
~~~

## 18. Self-check questions

1. Which fields are hidden in JSON yet can still be used for sorting?
2. Do defaults or tie-breakers depend on private scores/flags/timestamps?
3. Can an actor with `amount` permission on some rows sort the entire scope by `amount`?
4. From which facts are `recommended`/`publicPriority` aliases actually computed?
5. Within the same public bucket, which key determines the ordering?
6. Do cursors contain secret values even when encoded or signed?
7. Do out-of-scope rows influence top-k/counts/boundaries before filtering?
8. Do exports or next-task selection endpoints reopen forbidden orderings?
9. Does changing private facts while keeping public facts constant alter public representations outside policy?
10. Do new entity or query-layer fields automatically become sortable without passing through the API contract?

The principle to uphold is that **observable ordering must also stay within the scope of information the caller is authorized to know**. The registry, queries, tie-breakers, cursors, and output paths must all protect that same boundary.
