# Stable sort requirement: deterministic ordering requirement in business queries

In the **Sorting Rules** chapter, the stable sort requirement is the requirement that the system clearly define record ordering, even when primary sort values are equal. This requirement is especially critical for pagination, processing queues, reconciliation, and screens where items are selected for approval or bulk execution.

In the business logic security module, ambiguous ordering can cause users to see duplicate or skipped items, misposition cursors, or cause a process to pick the wrong item to execute. Deterministic ordering must combine with object-level permissions, snapshots, versions, transactions, and idempotency; it does not replace those mechanisms by itself.

This lesson uses the example of a list of pending expense requests with submission timestamps and priority levels. The sort profiles are illustrative contracts and must be adapted to your actual data model and policies.

After this lesson, you will be able to:

- Distinguish a stable sorting algorithm from a deterministic result ordering.
- Design sort keys with a unique tie-breaker component within the result set.
- Keep cursor predicates fully aligned with sort directions and keys.
- Handle nulls, collation, and time precision with consistent semantics.
- Distinguish stable ordering from data snapshots or currently effective permissions.
- Test stability without merely relying on the database happening to return the same order.

## 1. Three concepts often conflated as “stable”

| Concept | Meaning | What is not yet guaranteed |
| --- | --- | --- |
| Stable sorting algorithm | Elements considered equal by a comparator preserve their input order | Whether input from the database has deterministic order |
| Deterministic result order | Given the same dataset and sort semantics, ordering is fully specified | That data will not change between two requests |
| Consistent snapshot | Reads operate over the same version of the dataset per contract | Whether ordering within the snapshot has a complete tie-breaker |

A stable sorting algorithm in Java cannot fix the problem if the initial query returns tied records in an unspecified order. It only preserves that input order, which may differ on the next read.

Conversely, `ORDER BY submitted_at, id` may determine ordering for one dataset, yet inserts, deletes, or updates to `submitted_at` can still shift pagination results.

When a specification demands “stable”, clarify which property is required, over what dataset, time window, and permissions.

## 2. ORDER BY on a non-unique field leaves ambiguity

Suppose three requests share the same submission timestamp:

| ID | submitted_at | state |
| --- | --- | --- |
| R101 | Same timestamp T | `PENDING_APPROVAL` |
| R102 | Same timestamp T | `PENDING_APPROVAL` |
| R103 | Same timestamp T | `PENDING_APPROVAL` |

Query:

```sql
SELECT id, submitted_at
FROM expense_request
WHERE tenant_id = :authorized_tenant_id
  AND state = 'PENDING_APPROVAL'
ORDER BY submitted_at ASC
LIMIT :limit OFFSET :offset;
```

The `ORDER BY` clause does not specify how R101, R102, and R103 rank relative to one another. An engine might happen to return the same order repeatedly, yet the application lacks a complete contract for that tied group.

With a page size of 2, two queries could validly use different orderings within the same-timestamp group:

```text
page 1 read based on: R101, R102, R103
page 1 returns: R101, R102

page 2 read based on: R103, R101, R102
offset 2 returns: R102
```

This is an illustrative execution schedule permitted by the missing order specification, not a claim that every database always reorders this way. The consequence is that R102 appears again and R103 is skipped.

## 3. Why is ordering part of business rules?

Ordering can affect:

- Which request a reviewer sees first.
- Which items a job picks in a bounded processing run.
- Resource allocation order when supply cannot meet all requests.
- Which records are included in a report or bulk action.
- How users reconcile results across reads.

For a queue, “oldest first” must define where the oldest timestamp comes from and how ties are broken. Do not use client-supplied timestamps to prioritize a request if policy forbids it.

If FIFO strictly means arrival order, an authoritative sequence may be needed. A random ID makes order deterministic but does not prove actual arrival order.

Similarly, priority levels must be established or verified by policy. Letting a caller choose a list display mode does not grant authority to alter official processing priority.

## 4. Defining a complete sort contract

A contract should specify:

| Component | Example |
| --- | --- |
| Result set | Pending requests within permitted tenant and department |
| Primary key | Submission timestamp |
| Direction | Ascending |
| Tie-breaker key | Unique ID within the result set |
| Null semantics | Non-null in this state, or a defined null position |
| Data-type semantics | Instant, numeric, string under chosen collation |
| Sort version | A definition identified when creating or using cursors |
| Limits | Page size, result window, and appropriate query cost |

With multiple keys, it can be expressed as:

```text
SUBMITTED_ASC:
  submitted_at ASC, id ASC

RECENT_FIRST:
  submitted_at DESC, id DESC

REVIEW_QUEUE:
  priority_rank DESC, submitted_at ASC, id ASC
```

The final key must distinguish rows within the actual returned set. A field that happens to look unique in sample data is insufficient; constraints or data-model guarantees should back uniqueness.

Do not let clients accidentally alter or drop the tie-breaker. If the API allows multiple sort keys, normalize them, reject conflicts per contract, and preserve the mandatory final component.

## 5. Queries with deterministic order must still enforce scope

Example:

```sql
SELECT id, submitted_at, amount, currency
FROM expense_request
WHERE tenant_id = :authorized_tenant_id
  AND department_id IN (:authorized_department_ids)
  AND state = 'PENDING_APPROVAL'
ORDER BY submitted_at ASC, id ASC
LIMIT :validated_limit OFFSET :validated_offset;
```

SQL is illustrative; pagination syntax and data types must fit the DBMS. Tenant, permission, and status conditions define the set before pagination.

Do not sort a global set, apply `LIMIT`, and then filter permissions in the application. Doing so both starves pages of valid data and lets metadata or positions reflect unauthorized rows.

If IDs are only unique within a tenant, `(submitted_at, id)` can suffice in a tenant-fixed query. For admin queries genuinely authorized across multiple tenants, a tie-breaker unique across that entire set is required, such as adding tenant alongside ID per chosen semantics.

The `submitted_at` field must have valid meaning for pending items. Unsubstantiated data should be handled by invariants rather than adding skip conditions to hide corrupt requests.

## 6. Java illustration: selecting a sort profile from server definitions

The snippet uses Java 16+ records. It returns fixed server-defined SQL fragments rather than accepting arbitrary column names or sort directions from the request.

```java
import java.util.List;
import java.util.Objects;

enum SortProfile {
    SUBMITTED_ASC,
    RECENT_FIRST,
    REVIEW_QUEUE
}

record VerifiedListPermissions(
        boolean mayReadRequests,
        boolean mayUseReviewQueueOrder) {
}

record SortPlan(
        SortProfile profile,
        int specificationVersion,
        String orderByClause,
        List<String> cursorKeyFields) {
    SortPlan {
        cursorKeyFields = List.copyOf(cursorKeyFields);
    }
}

final class RequestSortPolicy {
    private RequestSortPolicy() {
    }

    static SortPlan resolve(
            SortProfile profile, VerifiedListPermissions permissions) {
        Objects.requireNonNull(profile);
        Objects.requireNonNull(permissions);
        require(permissions.mayReadRequests(), "REQUEST_READ_NOT_ALLOWED");

        return switch (profile) {
            case SUBMITTED_ASC -> new SortPlan(profile, 1,
                    "pr.submitted_at ASC, pr.id ASC",
                    List.of("submittedAt", "id"));
            case RECENT_FIRST -> new SortPlan(profile, 1,
                    "pr.submitted_at DESC, pr.id DESC",
                    List.of("submittedAt", "id"));
            case REVIEW_QUEUE -> {
                require(permissions.mayUseReviewQueueOrder(),
                        "REVIEW_QUEUE_ORDER_NOT_ALLOWED");
                yield new SortPlan(profile, 1,
                        "pr.priority_rank DESC, pr.submitted_at ASC, pr.id ASC",
                        List.of("priorityRank", "submittedAt", "id"));
            }
        };
    }

    private static void require(boolean allowed, String code) {
        if (!allowed) {
            throw new SecurityException(code);
        }
    }
}
```

Permissions are loaded from a verified source for the current context, not bound from the body. `SortPlan` is an internal model; do not let clients supply `orderByClause` even if named identically in JSON.

If no profile is sent, the input layer may choose a published default. Unsupported values should not silently become the default if that causes clients to misunderstand ordering or cursor semantics.

The example only selects ordering. The repository must still enforce tenant, object permissions, filters, and limits. Cursor predicates must be built according to the exact profile, not merely by reading field names and assuming every direction is ascending.

## 7. Cursors must use all keys and match comparison directions

With ascending order:

```text
submitted_at ASC, id ASC
```

The next page requires a matching condition:

```sql
AND (
     submitted_at > :last_submitted_at
     OR (submitted_at = :last_submitted_at AND id > :last_id)
)
ORDER BY submitted_at ASC, id ASC
```

Using only `submitted_at > last` skips rows sharing the timestamp with higher IDs. Using `>=` without full tie-breaking can return old rows again.

With a multi-direction profile:

```text
priority_rank DESC, submitted_at ASC, id ASC
```

The continuation predicate can be:

```sql
AND (
     priority_rank < :last_priority
     OR (
          priority_rank = :last_priority
          AND submitted_at > :last_submitted_at
     )
     OR (
          priority_rank = :last_priority
          AND submitted_at = :last_submitted_at
          AND id > :last_id
     )
)
ORDER BY priority_rank DESC, submitted_at ASC, id ASC
```

Fields in this example are assumed non-null in the valid set. When nulls are added, corresponding null semantics must be included instead of using these comparisons verbatim.

Keep the entire `OR` group inside mandatory tenant and permission predicates. A predicate with accurate ordering but missing scope remains an unsafe query.

## 8. Nulls must have explicit placement and predicates

Some sort keys such as due dates can be null. Define whether nulls come first or last rather than assuming identical defaults across all engines or directions.

For example, to sort `due_at` ascending with nulls last, one expression is:

```sql
ORDER BY
    CASE WHEN due_at IS NULL THEN 1 ELSE 0 END ASC,
    due_at ASC,
    id ASC;
```

Syntax or optimization strategies may vary by DBMS. What matters is that the contract and actual query share the exact same order.

If the last cursor has a non-null `due_at`, the continuation includes larger values, equal values with larger IDs, and then the null group. If the cursor is already in the null group, continue only within the null group by ID.

Do not compare `due_at = null` as a normal equality check. Do not substitute a fake sentinel date that could collide with real dates without disambiguation rules.

Cursors must track which group they are in. Tests must cross the boundary from real values to nulls and span multiple null records, not just a single case.

## 9. Collation, data types, and precision must be consistent

Text ordering can depend on locale, case sensitivity, accents, and normalization. Two distinct input strings may compare equal under a comparator; a suitable tie-breaker is still required.

Items to specify:

- Whether sorting uses string rules or true numeric values.
- Collation and text normalization rules.
- Handling of accented characters, casing, and empty strings.
- Timestamp precision used in queries and cursors.
- Timezone representation and stored values.

Do not assume Java, JSON, or a search engine matches database comparison order. If sorting occurs in multiple places, comparators must share identical semantics for the data in use.

A common cursor bug occurs when the database stores higher timestamp precision than serialized output. If a cursor drops precision needed by the query to distinguish keys, continuation predicates can skip or repeat rows.

When changing collation, normalization, or sort definitions, treat it as a semantic change. Old cursors may need to expire or run under a compatibility version; do not keep the same field list while silently applying a new comparator.

## 10. Deterministic order does not freeze data

With offset pagination, inserts or deletes prior to the current position shift rows. Adding ID to `ORDER BY` does not eliminate that shift.

With keyset pagination, behavior is usually better suited for key-based continuation, yet records whose sort keys change can still cross cursor boundaries. It does not automatically provide a full snapshot.

```text
Unchanged dataset + complete sort contract
  → basis for testing deterministic repeatable order

Changing data or permissions
  → requires separate consistency and validity contract
```

If an accurate point-in-time report is needed, use a snapshot or job with appropriate scope, lifetime, and data source. A `created_at <= cutoff` bound can block new inserts after the cutoff, but does not stop all updates or deletes.

Permissions can also change between pages. A data snapshot does not grant stale read authority indefinitely; cursors or jobs must satisfy published validity policies.

Do not hold an unbounded database transaction open across user paging to force a snapshot. Long-lived requirements should be designed and bounded as a dedicated process.

## 11. Unique keys must match the result unit

A join can produce multiple rows for a single request. Appending `pr.id` to `ORDER BY` does not distinguish joined rows that share the same ID and sort key.

Clarify what the API returns:

- One row per request.
- One row per line item.
- One row per aggregate group.
- A parent structure containing child elements.

If the API returns requests, the query must produce the exact set of requests before pagination or use an appropriate aggregation model. SQL row ordering does not solve parent duplication caused by joins.

If sorting by child data, define the representative value clearly: latest, earliest, largest, or another rule. “Sort by note time” is ambiguous when a parent has multiple notes.

For aggregate groups, tie-breakers must distinguish groups. Aggregate values can change between requests, so a snapshot or dynamic-data contract is still needed.

Field-level permissions also apply to sorting. An actor permitted to read a request is not necessarily permitted to use an internal investigation score to order and infer information. Do not leak sensitive sort keys in cursors or out-of-scope metadata.

## 12. UI order is not queue or command authority

Users may choose to view newest requests first. That does not automatically alter the system's official processing priority policy.

A worker picking jobs must use policy-defined ordering and guards along with atomic job claiming. Two workers seeing the same head item must not both gain execution authority merely because the query was ordered.

If resource allocation depends on ordering, document who chooses the order and what basis is used. Do not let callers set `priorityRank`, `submittedAt`, or an arbitrary sort profile to push their requests ahead when policy forbids it.

For bulk approval actions, do not rely on “items on the current page” as sole evidence. The page can change before the command executes. Commands must bind IDs, versions, and authoritative snapshots or selection snapshots, then re-check permissions and states.

Stable sorting helps users view and reconcile data; it does not prove approvals happened or that objects remain eligible for execution.

## 13. Cursors, caching, and idempotency must preserve sort semantics

A cursor may need to bind:

```text
sort profile and specification version
all final key components, including null group info if any
tenant and permission context per contract
normalized filters
snapshot or cutoff if used
token expiration
```

Cursor integrity does not replace authorization. Using a valid token from another actor or tenant must not unlock out-of-scope data.

Cache keys must distinguish sort, direction, specification version, filters, and relevant scope or projection dimensions. Do not serve an ascending cached page to a descending request, or serve a response ordered by a privileged field to an actor barred from that ordering.

For commands where item order is meaningful, idempotency fingerprints must preserve that order. Do not sort IDs before hashing and treat two distinct allocation orders as identical intent. If order is meaningless per contract, deterministic normalization may be used.

`GET` requests can return different data when system state changes; HTTP method idempotency does not mean byte-identical responses. Likewise, stable sorting does not turn two reads on different snapshots into the same business decision.

## 14. Correct ordering still requires cost limits

A complete `ORDER BY` does not guarantee a cheap query. Multi-key, aggregate, or child-data sorts can raise cost and require suitable indexes or plans.

Combine:

- Supported sort profiles, no raw caller expressions.
- Bounded page sizes and result windows.
- Authorization scope inside the query, not filtered after `LIMIT`.
- Fan-out or child-element caps.
- Appropriate concurrency, timeouts, and usage quotas.
- Plan and cost measurement on representative data.

Do not drop the tie-breaker simply because a sample query runs faster without checking how to preserve the contract. Adjust indexes, schemas, or use-case limits instead of leaving ordering ambiguous.

If a profile is allowed by role or scope, that decision comes from server policy. Clients must not unlock sensitive fields via `customSort`, column names, or uncontrolled aliases.

Fragments in the illustrative code are predefined literals. Data values for filters or cursors still must be bound via the DBMS's proper mechanism.

## 15. Test matrix on an unchanging dataset

Create more tied records than the page size, interleaved with unauthorized data. Derive expected outcomes independently from the sort contract and fixture.

| Test case | Property to hold |
| --- | --- |
| Multiple rows sharing `submitted_at` | Tie-breaker produces a complete order |
| Multiple rows sharing `priority` and `submitted_at` | Queue profile still distinguishes all valid rows |
| Small page size across tied group | No duplicated or skipped IDs during stable traversal |
| Ascending and descending sorts | Both order and continuation predicates match direction |
| Multiple consecutive nulls | Null placement and pages within null group match contract |
| Names differing by case or accents | Results follow chosen collation and tie-breaker |
| Timestamps differing in sub-unit precision | Cursors retain information needed for comparison |
| IDs unique only per tenant | Tenant-fixed queries work; cross-tenant queries have distinct full keys |
| Parent with multiple child rows | API does not duplicate parent or paginate wrong unit |
| Unauthorized profile or arbitrary field | Does not produce out-of-contract `ORDER BY` |

Verify every page and the full sequence in order, not just counts or unordered ID sets.

Repeatedly running a query and getting the same result does not prove the query has a guaranteed ordering. The engine may simply happen to choose the same plan. Inspect `ORDER BY` structure, uniqueness constraints, and test tied groups across real query paths.

Do not use the production comparator itself as the sole oracle for expected results. It can share direction or null bugs with the implementation under test.

## 16. Testing cursors and cross-page mutations

Cases needing clear schedules:

| Scenario | What to verify |
| --- | --- |
| Timestamp-only cursor across multi-ID group | Test catches lost or duplicated tied rows |
| Change sort while keeping cursor | Does not mix old profile keys with new predicates |
| Specification version changes | Old cursors handled per compatibility policy or clearly expired |
| Cursor crossing non-null to null boundary | Does not skip or re-read a group outside contract |
| Insert or delete before offset position | Behavior matches dynamic-data contract, not mislabeled as immutable snapshot |
| Row changes priority or sort timestamp | Old token not treated as proof object remains at old position |
| Anchor deleted or loses permission | Does not perform global lookup or drop scope to continue |
| Actor permission revoked between pages | Effective permissions remain accurate even with intact cursor |
| Two workers select same queue head | Only one claims job per defined mutual-exclusion mechanism |
| Command runs after page changed | Processes only accepted IDs, versions, and contents |

For multi-direction keysets, craft data exercising each `OR` branch. A case with identical priorities alone does not prove the branch stepping to a lower priority is correct.

For snapshots or exports, test inserts, updates, and deletes separately to verify the true scope of consistency. Concurrency transaction or job-claim tests need appropriate storage mechanisms and synchronization points, not just sequential calls.

If caches or search indexes are used, run profiles and scopes in varying warm-up orders to detect cross-context reuse of results or comparators.

## 17. Sort contract changes and explainability

Changing tie-breakers, directions, null ordering, or collation can affect clients, existing cursors, exports, and background jobs. Evaluate it as a contract change, not merely a presentation tweak.

A transition plan should specify:

- New sort specification version and affected endpoints.
- Whether old cursors remain readable or must restart.
- How caches or indexes need updating.
- Which snapshot or rules in-flight jobs retain.
- How order-dependent commands are handled.

Do not silently change the meaning of an old token just to keep requests succeeding. A clear error asking to restart may be right rather than continuing over a wrong set.

Audits or traces should record actor, tenant, query or relevant filter group, sort profile, specification version, cursor or snapshot reference, and outcome. Avoid logging raw tokens or sensitive sort keys unnecessarily.

For queues, log item-selection basis and accepted operations to distinguish “seen first” from “granted execution authority”. Response order is not actual execution history.

## 18. Applying the stable sort requirement

1. Clarify whether ordering serves display, pagination, reporting, or resource allocation.
2. Fully define keys, directions, null order, data types, and a unique tie-breaker within the result set.
3. Keep tenant, object permissions, and field usage permissions inside queries before pagination.
4. Use controlled sort profiles or query structures; never accept raw `ORDER BY` from clients.
5. Build cursor predicates matching every key and direction, preserving full precision and context.
6. Specify the impact of inserts, updates, deletes, and permission changes; design dedicated snapshots if needed.
7. Separate UI display order from priority selection or command execution authority.
8. Version semantic changes and update related caches, cursors, and jobs.
9. Test tied groups, nulls, multi-direction sorts, mutating data, and side-effect paths.

Deterministic ordering lets the system explain why a record sits at a given position within the same dataset. Combined with proper scope, snapshots, and business guards, it reduces the risk of skipping, duplicating, or misprocessing objects simply because sort keys were incompletely defined.
