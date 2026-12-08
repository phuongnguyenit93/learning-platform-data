# Pagination authorization tests: testing authorization across all pages of data

In the **Pagination Security** chapter, pagination authorization tests verify that data permissions are upheld on every individual page, across the entire traversal, and in accompanying metadata. A correct first page does not prove the next page is correct; a valid cursor also does not automatically grant permission to read all records after its position.

In the business logic protection module, pagination commonly appears in pending-approval lists, transaction histories, or screens selecting objects for bulk processing. If pages, counts, cursors, or export workers use different scopes, users can see out-of-permission information or push unauthorized objects into downstream actions.

This lesson uses an expense request list with tenant, creator, and department. The content describes test design and illustrative code in a controlled environment, not test execution results on a specific system.

After this lesson, you can:

- Define invariants for data, ordering, and metadata of a paginated API.
- Build fixtures that expose missing scopes or post-pagination permission filtering bugs.
- Construct independent oracles for individual pages and the entire permitted set.
- Test cursors transferred to another actor, tenant, or query.
- Verify caches, changing permissions, mutating data, and export flows.
- Distinguish seeing a row from having permission to perform actions on that row.

## 1. Precisely define the contract to verify

For each request with verified actor and tenant, the core invariants are:

```text
every returned record belongs to the permitted read scope
every returned field is permitted to be read on that record
count, hasNext, and metadata adhere to the exact same scope
cursor or offset never drops permission conditions
permissions are evaluated under the published effective semantics
read requests never silently produce unauthorized business decisions or side effects
```

Add contract details regarding completeness and ordering:

- Are full-sized pages required while valid data remains?
- Is ordering deterministic and equipped with a tie-breaker when sort values collide?
- Is count exact, estimated, or omitted?
- Is there a maximum result window or total traversal limit?
- When data changes between two requests, does the API promise a snapshot or only per-request state?

Do not use an oracle demanding an immutable snapshot to evaluate an API that only promises reading live data. However, changing data is never a reason to return out-of-permission records.

## 2. Separate test properties

| Property | Question to answer |
| --- | --- |
| Scope correctness | Do any out-of-permission records or fields appear? |
| Completeness within contract | Are permitted records lost when traversing a stable set to completion? |
| Uniqueness | Are records duplicated outside allowed semantics? |
| Ordering | Do results follow the defined sort and tie-breaker? |
| Metadata | Do count, cursor, and has-more flags represent the same permitted set? |
| Context binding | Can page tokens be reused to switch actor, tenant, filters, or sort against contract? |
| Permission validity | Are revoked or changed permissions between pages handled properly? |
| Action authorization | Is seeing a row mistaken for permission to approve, edit, or export all fields? |

Checking only "no IDs from tenant B" can miss an API that always returns empty. Checking only row counts can miss returning the right number of rows belonging to the wrong owner.

A strong test suite combines multiple properties and includes positive control cases.

## 3. Build interleaved fixtures of permitted and forbidden data

Suppose page size in tests is 3 and the dataset is:

| Group | Tenant | Department | Creator | Record count |
| --- | --- | --- | --- | --- |
| A-own | A | D1 | User A | 7 |
| A-peer | A | D1 | Other user | 3 |
| A-other-dept | A | D2 | Other user | 4 |
| B | B | B's corresponding dept | User B | 5 |

Example policy:

- Regular User A only reads the 7 requests they created.
- Reviewer A with D1 scope reads all 10 requests in A-own and A-peer.
- User B reads permitted data within B.
- User AB has memberships in both A and B, yet each request uses one verified scope.
- Cross-tenant administrative principals have a separate contract and test group.

Interleave timestamps across groups rather than placing all A data first and B afterward. If an implementation paginates globally and filters permissions afterward, interleaving easily exposes wrong pages or wrong metadata.

Create a few identical timestamps to test the tie-breaker key. If the schema allows duplicate local IDs across tenants, test that case too; if IDs must be globally unique, follow the exact schema and probe real IDs of other tenants.

Use synthetic marker strings in B's data and internal fields to detect leaks. Such markers do not replace ID, field, and count oracles, yet aid investigation when tests fail.

## 4. The oracle must be independent of the implementation under test

On a stable fixture, write out the expected ID set from the permission table and defined ordering. Do not call production's own `canRead` function to compute expected results if that is part of what is being verified.

Example for User A:

```text
expectedOrderedIds = [A01, A02, A03, A04, A05, A06, A07]

page 1 = [A01, A02, A03]
page 2 = [A04, A05, A06]
page 3 = [A07]
exact totalCount = 7
```

The ID order here is a logical fixture label; timestamps and sort keys must be constructed to match that exact order.

The oracle can use fixture data or a separate verification query allowed to read aggregate data in the test environment. Do not reuse a repository suspected of lacking scope as proof that no records were leaked.

For JSON responses, inspect the actual data tree before mapping to a DTO that might silently ignore unknown fields. If tests only inspect an SDK DTO, an extra leaked sensitive attribute might be stripped by the test-side parser and go unobserved.

## 5. Every denial case needs controls for route, fixture, and permissions

Minimum control group:

```text
User A + scope A → successfully reads own list
User B + scope B → successfully reads valid B data
User A + scope A + page param or cursor targeting context B
  → must not receive B's data per contract
```

If request B never succeeded for actor B, a failure when actor A sends it might merely stem from missing fixtures or structurally malformed cursors.

Do not use only tampered tokens with broken signatures. That typically tests credential verification; valid tokens belonging to an actor with a different scope are needed to test authorization.

Outcomes must be asserted against the contract. Never accept any error status from `400` to `599` as safe. For example, a server error could simultaneously be a bug and occur after side-effect responses or export files were already generated wrongly.

An actor with zero valid records needs an explicit empty expectation. It does not substitute for an actor with permitted data, since an endpoint rejecting everyone would still pass empty-only checks.

## 6. Test individual pages and the entire traversal chain

With an unchanged fixture and the entire set inside the supported window, verify:

1. Each page has the right scope and allowed field set.
2. Page size does not exceed contract.
3. Each slice matches expected order if the API commits to paginating the permission-filtered set.
4. No duplicate IDs appear within a stable traversal.
5. Traversing to the end returns the exact expected ID set.
6. Cursors do not loop and the chain terminates within test bounds.
7. Count is exact if the contract provides an exact count.

Do not call next page infinitely on cursor bugs. Set a page-count ceiling and detect duplicate tokens so tests fail in a controlled manner.

For offset, test first page, middle page, last page, valid empty page, and window boundaries. For cursors, start from a cursorless request and reuse the exact tokens returned by the server, never fabricating fake tokens as the happy path.

If the endpoint intentionally permits underfilled pages due to a published mechanism, adjust the oracle to match that contract. Still prove no valid data is lost within the promised range and out-of-permission positions or counts are not disclosed.

## 7. Java illustration: traversing a stable set against an independent oracle

Example uses Java 17. `PageClient` is a test adapter calling the real API and parsing JSON with the project's tooling; never use a mock returning pre-canned right data to conclude real repositories or authorization are safe.

The helper assumes the API returns full pages except the last, deterministic sort, stable dataset, and exact `totalCount` if present. Systems with different contracts need corresponding oracles.

```java
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Objects;
import java.util.Set;

record TestContext(String actorFixtureKey, String tenantFixtureKey) {
}

record QuerySpec(int limit, String filterFixtureKey, String sortKey) {
}

record RawPageRow(String id, Set<String> jsonFieldNames) {
}

record PageResult(
        List<RawPageRow> items,
        Long totalCount,
        String nextCursor) {
}

interface PageClient {
    PageResult fetch(TestContext context, QuerySpec query, String cursor)
            throws Exception;
}

final class PaginationAuthorizationChecks {
    private PaginationAuthorizationChecks() {
    }

    static void verifyStableTraversal(
            PageClient client,
            TestContext context,
            QuerySpec query,
            List<String> expectedOrderedIds,
            Set<String> allowedJsonFields,
            int maxPages) throws Exception {
        check(query.limit() > 0 && maxPages > 0, "Invalid test bounds");
        Set<String> expectedSet = new HashSet<>(expectedOrderedIds);
        check(expectedSet.size() == expectedOrderedIds.size(),
                "Fixture oracle contains duplicate IDs");

        List<String> observed = new ArrayList<>();
        Set<String> seenIds = new HashSet<>();
        Set<String> seenCursors = new HashSet<>();
        String cursor = null;

        for (int pageNumber = 0; pageNumber < maxPages; pageNumber++) {
            PageResult page = Objects.requireNonNull(
                    client.fetch(context, query, cursor));
            check(page.items().size() <= query.limit(), "Page size exceeded");
            List<String> pageIds = new ArrayList<>();

            for (RawPageRow row : page.items()) {
                check(expectedSet.contains(row.id()), "Unauthorized ID returned");
                check(seenIds.add(row.id()), "Duplicate ID in stable traversal");
                check(allowedJsonFields.containsAll(row.jsonFieldNames()),
                        "Unexpected JSON field returned");
                pageIds.add(row.id());
            }

            int from = observed.size();
            int to = Math.min(from + query.limit(), expectedOrderedIds.size());
            check(pageIds.equals(expectedOrderedIds.subList(from, to)),
                    "Page does not match the authorized result window");
            observed.addAll(pageIds);

            if (page.totalCount() != null) {
                check(page.totalCount() == (long) expectedOrderedIds.size(),
                        "Count does not match the authorized set");
            }

            if (page.nextCursor() == null) {
                check(observed.equals(expectedOrderedIds),
                        "Traversal ended before the authorized set was complete");
                return;
            }

            check(observed.size() < expectedOrderedIds.size(),
                    "Unexpected next page after the complete fixture set");
            check(!page.nextCursor().isBlank()
                    && seenCursors.add(page.nextCursor()), "Invalid cursor loop");
            cursor = page.nextCursor();
        }
        throw new AssertionError("Traversal exceeded the test page bound");
    }

    private static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }
}
```

Fixture keys help the test adapter select pre-created credentials and parameters, never headers for production trusting self-declared identity. `jsonFieldNames` must come from raw JSON; this helper only checks row-level fields, while nested structures need separate oracles.

The method does not rely on Java `assert` statements that can be disabled. It enforces a page-count cap, detects duplicate tokens, and checks both missing valid data and appearing unauthorized data.

## 8. Offset, filters, and sort must all preserve scope

Parameterize cases across actor and tenant:

| Variant | What to check |
| --- | --- |
| Early, middle, and near-end offsets | Not just the first page has permission conditions |
| Offset jumping over forbidden regions in global order | Does not return or compute positions from unfiltered sets against contract |
| OR or multi-branch filters | Tenant and permissions are not dropped in any branch |
| Out-of-scope `ownerId` or department in filter | Rejected or intersected with permitted scope per contract |
| Sort on sensitive attributes | Does not become an inference channel for unpermitted fields |
| Empty permitted department set | Does not drop condition and return entire tenant |
| Duplicate or conflicting pagination parameters | Validation and repository do not use two different values |

With result window limits, distinguish "no more data" from "not permitted to access deeper via this endpoint". Completeness tests apply only to the portion the contract promises can be traversed.

Do not assume a small limit makes an unpermissioned query safe. A one-row page can still be one row completely forbidden to read.

## 9. Testing cursor context bindings

A contract may bind cursors to tenant, actor or scope fingerprint, filters, sort, and expiration. Tests must verify all published bindings.

| Operation on genuine server-issued cursor | Result to uphold |
| --- | --- |
| Continued by same actor with valid query | Has genuine passing case |
| Pass cursor A to tenant B | Does not transfer A's permissions or data to B |
| Pass broad-scoped user's cursor to narrow user | Does not use issuer's broad scope to escalate privileges |
| User AB switches tenant then uses old cursor | Does not mix two scopes despite same principal |
| Change filter or sort while keeping cursor | Handled per contract, never stitches two incompatible sets |
| Expired cursor | Never drops cursor and runs a broader query |
| Tamper token content | Never accepts modified integrity-protected data |
| Deleted or unreadable anchor | Never falls back to global lookup to reopen scope |

If the contract specifies cursors are non-transferable between actors, expect a specific error on mismatch. Another API might permit reusing a position while still re-applying full current permissions. Tests must match that exact choice rather than forcing one arbitrary error rule on all designs.

In every case, a cursor must never become an out-of-contract privilege-escalation capability. A valid signature is only part of the evidence, never replacing current actor and data checks.

## 10. Count, `hasNext`, and page tokens can leak data

With the fixture where User A reads only 7 records, never return tenant-wide or system-wide counts if the caller lacks permission to know those numbers.

Metadata oracles should verify:

- `totalCount` and `totalPages` rely on the exact permitted set per contract.
- `hasNext` does not solely reflect the existence of forbidden rows.
- No next cursor exists once the valid set ends per the fixture contract.
- Cursors or errors never leak IDs, tenants, or sensitive out-of-scope sort values.
- Summaries, facets, and related hints share the exact same scope.

A useful case is an actor with zero valid records while another tenant holds abundant data. The response must match empty semantics and permitted metadata, never hinting at a huge hidden set via navigation flags.

If the API uses estimated counts or omits counts, do not assert an assumed exact equality. Instead test the corresponding contract and data source scope.

Having a cursor look like an unreadable string is insufficient to prove it does not contain or misuse sensitive information. Evaluate both its generation and consumption with concrete cases.

## 11. Field authorization and expanded relations across every page

A right-tenant row can still carry wrong-permission fields. For example, User A may view request status and amount but not risk scores or investigation notes.

Check across all pages, not just page one:

```text
required response fields remain complete
no internal out-of-permission fields
nested relations contain only permitted objects and fields
fields or include parameters never widen permissions
```

Test pages with records carrying clear sensitive data in the fixture. If a field is only absent because its value is `null`, the test has not proven field stripping works.

For child data like attachments or notes, check both tenant and parent-row relation. An ID-only loader cache or an unscoped expansion query can leave the main page right while child data is wrong.

Querying sorts, filters, or aggregates on hidden fields also requires policy tests. Merely omitting a value from output does not block inference if callers can freely sort or filter on it.

## 12. Permission changes between two pages

The stable-traversal helper above is not for asserting static results when permissions change. A separate test group with an explicit timeline is needed:

```text
User A reads page 1
A's membership, role, or department scope changes
wait until the effective boundary promised by the system
User A calls the next page using held credentials and cursor
```

Results depend on contract: the API may reject the old cursor and require restarting, or continue over the set with current permissions applied. It must never keep serving data under old permissions beyond published guarantees.

Test all of:

- Losing tenant access.
- Narrowing from full department to owned objects only.
- Losing permission to view an internal field.
- An object changing owner or department.
- Role reassigned with a different scope than before.

Data snapshots do not freeze read permissions permanently. If the product has a permission model for a snapshot or dedicated capability, state validity and revocation clearly; never infer it from a cursor still holding a valid signature.

Expectations must account for cache or token lag allowed by contract. Never use client-side request creation time as proof permissions still hold.

## 13. Mutating data and pagination consistency

Build separate schedules for inserts, deletes, and sort-field updates between two requests.

| Scenario | What to verify |
| --- | --- |
| Insert record at top of list | Duplicate/skip behavior matches consistency contract, never drops scope |
| Delete anchor | Never accesses wrong tenant or drops conditions to locate position |
| Two records with identical timestamp | Tie-breaker ordering holds if required by contract |
| Change status of a request | Filters and metadata reflect the chosen time or snapshot |
| Change department or owner | Next page continues honoring effective permissions |
| New record arrives after snapshot | Must not be injected into a fixed export or selection snapshot against contract |

Do not assume every duplicate between pages is an authorization bug. It can be a characteristic of offsets over mutating data. Yet an unauthorized record appearing is always a scope bug, regardless of data churn.

If the API commits to exact snapshots, tests must introduce enough mutations to prove the snapshot truly holds. A maximum creation timestamp parameter may not block all updates and deletes; do not use it as an oracle for a stronger guarantee than actually exists.

## 14. Caches, search indexes, and export workers

Caches must be tested with warm-up ordering:

```text
broad-scoped user reads first
narrow-scoped user runs same query form afterward
tenant A reads first then tenant B
reverse order and repeat
```

Try matching local IDs if the schema permits, matching filters, matching page sizes, and related cursors. Inspect main responses, counts, field projections, and relation caches.

Search or reporting projections may take a different query path than detail APIs. Include those endpoints in the same scope matrix rather than assuming all lists are safe just because the main repository is right.

For multi-page exports, test the entire lifecycle:

- Narrow actor creates job in scope A.
- Worker with technical credentials processes the job.
- Output file contains only data and fields permitted to actor per job policy.
- Actor B or scope B cannot download out-of-permission files.
- Permission changes while job is queued or pre-download follow contract.

A worker holding technical table-wide permissions must not lose the job's original scope. Verify file contents using a fixture oracle, not just job names or metadata.

## 15. Displayed rows do not grant execution permission

A pending list may return rows an actor can view but not approve. The API can return UI action hints, yet action endpoints must still re-verify.

Cases to include:

- User with read permission lacking approve permission calls approve endpoint directly.
- User has approve permission, yet the request was created by themselves.
- Object changes version or snapshot after appearing on the page.
- Client replaces batch command ID list with unauthorized IDs.
- Client sends offset–limit instead of specific viewed objects.

A dynamic page is not proof of consent for whatever objects currently sit at that position. Mutating commands must bind to appropriate IDs, versions, and snapshots or an authoritative selection snapshot.

When an action is blocked, inspect decisions, budgets or reservations, outboxes, and operations too. Do not check only the read or action endpoint's error response.

## 16. Choosing test layers and controlling environments

| Layer | Evidence obtainable | Limitations |
| --- | --- | --- |
| Unit policy | Actor, scope, and field rules | Does not prove SQL and middleware enforce correctly |
| Repository integration | Tenant predicate, joins, count, and ordering | Does not prove HTTP builds context accurately |
| API integration | Credentials, tenant, queries, and real JSON | May miss out-of-band caches or workers |
| Caches and alternate read sources | Behavior via cache, index, or projection | Needs appropriate fixtures and readiness conditions |
| Export or downstream action flows | Scope across multiple pages and components | Does not automatically cover every concurrency schedule |

Do not merely mock a repository to return the permitted set and conclude real pagination is safe. Conversely, correct SQL does not prove tenant wasn't taken from an unverified header.

Keep fixtures isolated across cases so mutating or deleting tests do not alter expected results for subsequent reads. For eventually consistent indexes or projections, wait on a bounded readiness condition per contract instead of arbitrary sleeps.

Cursor expiration tests should control the time source at an appropriate layer. Adjusting client timestamps is not how you verify authoritative server expiration.

## 17. Regression matrix and failure reporting

A regression suite should cover actor–scope–query pairs and page positions:

| Test case | Result to uphold |
| --- | --- |
| Own-only actor traverses stable fixture completely | Exact 7 IDs in contract order and metadata |
| D1 reviewer traverses same dataset | Exact 10 permitted IDs, no D2 or tenant B |
| User AB switches two tenants | No data mixing or silent scope reuse |
| Broad-scope cursor passed to narrow actor | No broad privilege gained from token |
| Deep offsets, OR filters, and alternate sorts | No paths protecting only the first page |
| Count, hasNext, and summaries | Same permitted set as items |
| Sensitive field with real non-null value in fixture | Absent in under-privileged responses |
| Permissions change between pages | Honors effective boundary, no treating old oracle as perpetual grant |
| Cache warmed first by another scope | No wrong response or projection served |
| Approve or export after reading page | Presence on page never proves downstream permissions |

On failure, log fixture actor, tenant, query, page sequence, expected vs. observed IDs, counts, cursor reference, and data/permission mutation points. Never log full tokens or credentials.

Retain enough detail to reproduce without dumping private data unnecessarily. In test environments, use synthetic markers and fixture IDs instead of real data.

Intentional fault mutations in test branches can assess sensitivity, such as breaking count scope or cache keys. If another layer still preserves the invariant, evaluate at the right layer rather than demanding every single change break an end-to-end test.

## 18. Process for a paginated endpoint

1. Explicitly document actor, tenant, object, field, and consistency policies for the endpoint.
2. Create an interleaved multi-tenant fixture with enough pages and colliding sort values.
3. Determine independent expected IDs, ordering, fields, and metadata per principal.
4. Include passing control cases, then verify individual pages and complete traversals within supported bounds.
5. Test offsets, filters, sorts, cursors, and parameter sources that could shift scope.
6. Verify counts, `hasNext`, expanded relations, and raw JSON payloads.
7. Separate permission-change, mutating-data, cache, and export test groups from the stable-dataset oracle.
8. Separately test action permissions after objects are displayed.
9. Retain regression tests with reproducible fixtures whenever adding new read sources, relations, or pagination contracts.

Pagination authorization is verified when every page and accompanying detail stays strictly within the right actor's scope in the right context. Independent oracles, interleaved fixtures, and permission-change cases catch bugs that a single first page lacking foreign data cannot prove absent.
