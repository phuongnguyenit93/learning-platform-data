# Tenant isolation testing: testing data and action boundaries between tenants

In the **Tenant Isolation** chapter, tenant isolation testing aims to prove that a principal cannot read, modify, or produce side effects on data outside their permitted tenant scope. Having a `tenant_id` column or a single test returning `403` is not enough to prove this boundary holds across the entire business flow.

In the business logic protection module, test cases must also catch approving the wrong object, linking data across organizations, serving out-of-scope cache hits, and producing side effects before denial. Therefore, check responses, persistent data, and outbound calls to external systems.

This lesson uses a purchase request system with two tenants A and B. Examples are test designs and illustrative code to adapt to real API contracts; they are not reports claiming a specific system has been tested.

After this lesson, you will be able to:

- Create fixtures that make missing-tenant-scope bugs surface easily.
- Build control cases so a denial result is meaningful.
- Test direct access, relationships, aggregated queries, and bulk operations.
- Detect unauthorized side effects even when APIs return errors.
- Test caches, workers, async contexts, and connection pools.
- Evaluate test-suite strength when adding new tables, endpoints, or execution paths.

## 1. Define what must be proven before writing tests

For a business request established in scope A, invariants can include:

```text
response does not disclose B's private data
B's records are not created, modified, or deleted without authority
B's resources are not attached to A's objects against policy
no operations or messages affecting B are emitted without authority
caches and exported data do not cross permission boundaries
missing tenant context does not become global query access
```

Also identify which data is genuinely shared and which administrative paths are permitted across tenants. Do not write a blanket rule “all cross-tenant access must fail” if explicitly authorized administrative or sharing features exist.

Tenant isolation also does not mean everyone in the same tenant holds identical permissions. Object-, department-, and field-level permission tests remain necessary; a same-tenant wrong-owner case helps distinguish protection layers.

For shared infrastructure resources, one cannot assume two tenants never affect each other's performance. Here we verify defined logical boundaries—such as A's dedicated quota not being charged to B—while evaluating infrastructure capacity with other appropriate test groups.

## 2. Prepare fixtures capable of exposing bugs

Use synthetic data in a controlled test environment. Both tenants need similar business structure so bugs are not masked by unrelated differences.

| Component | Tenant A | Tenant B | Purpose |
| --- | --- | --- | --- |
| User with read and approval rights | `user-a` | `user-b` | Same role level in separate scopes |
| Request pending approval | `request-a` | `request-b` | Both states valid for the same action |
| Supplier | `supplier-a` | `supplier-b` | Test cross-tenant relationship attachment |
| Attachment | `attachment-a` | `attachment-b` | Test indirect reads and download URLs |
| Notes or marker data | `CANARY_A_...` | `CANARY_B_...` | Spot out-of-scope data in responses |
| Quotas or reservations | Per A | Per B | Verify impact on metrics and resources |

If IDs only need to be unique within a tenant, intentionally create the same local ID in both tenants. For example, both A and B have `request-001`, with distinct identifying data. This makes queries using only `id` return the wrong record or multiple records.

If the model mandates globally unique IDs, preserve that constraint and try using B's real ID from scope A. Do not alter the schema into an impossible model just to manufacture artificial bugs.

Canaries are easily recognized synthetic strings, not real customer data. Place them in fields readable by members of the corresponding tenant, and do not send that exact string in the test attack request so reflected input is not mistaken for leaked reads.

## 3. Create all needed principal and context types

A useful fixture set includes these principals:

- User A with membership only in A.
- User B with membership only in B.
- User AB with memberships in both, selecting one specific scope per request.
- User A with lower permissions or visibility limited to one department in A.
- User with a locked or revoked membership per policy.
- Service principal permitted to handle one job type in a defined scope.
- Cross-tenant admin principal with dedicated permissions and access path.

User AB is especially important. While this user operates in scope A, a body containing B's object ID must not automatically switch the request to scope B. Meanwhile, a valid scope switch to B must be tested to succeed per contract.

Do not test only with a payload-tampered token lacking a valid signature. That usually proves token authentication works, not tenant authorization. A stronger test uses user A's valid token accessing a real, valid ID belonging to B.

For membership revocation, specify the exact validity cutoff and propagation window the system promises. Tests must compare against that contract rather than assuming every token model has instant revocation.

## 4. Every denial case needs a valid control case

A request returning `404` could be caused by a wrong route, nonexistent ID, missing fixture, or working tenant isolation. To distinguish them, design a control group:

```text
user A + scope A + request A → succeeds
user B + scope B + request B → succeeds
user A + scope A + request B → blocked per contract
```

For approval actions, ensure request B is pending approval, the amount fits within limits, and user B can approve an equivalent fixture. If request B is already finalized or the payload fails schema validation, the rejection does not actually test the tenant boundary.

Use fresh fixtures or separate control records when operations mutate state. Do not approve B in the control step and then use that already-approved record to prove A cannot approve B.

The contract must choose appropriate error codes and contents. If the API specifies returning `404` for out-of-scope resources, tests should check that exact code; do not accept any error code from `400` to `599` and call it safe.

## 5. Build a matrix of inputs that can select or reference a tenant

| Input position | Variants to try | What to verify |
| --- | --- | --- |
| ID on route | Replace A's ID with B's real ID | Neither reads nor mutates B |
| Tenant on route or header | Select tenant outside membership | Does not create unauthorized scope |
| Body | Send B's `tenantId`, owner, or relationships | Does not overwrite server-established scope |
| Query string | Add tenant filters, search, or relationship expansions | Does not widen mandatory scope |
| Parent–child route | Parent A and attachment B | Must verify relationship, not just each ID |
| List of IDs | Mix A, B, and nonexistent IDs | Matches batch contract and leaks no out-of-scope items |
| Cursor or page token | Use token created in A inside scope B | Does not implicitly shift pagination context |
| Message or callback | Tenant and resource mismatch operation | Does not use service credentials to execute on behalf |

If the system supports multiple ways to express a tenant, also test when they conflict. For instance, route selects A while header selects B. The contract must specify rejecting or following one defined source; checking and execution layers must not interpret them differently.

Do not assume the body is always allowed to carry `tenantId`. If that field is unsupported, the right expectation may be schema rejection with no data change. Include a separate case proving callers cannot pick another tenant through the source the API actually uses.

## 6. Testing reads: data, structure, and metadata

Detail reads are the starting point, yet the test suite must cover:

- Lists and every page of results.
- Search, autocomplete, and filters with `OR` branches.
- `COUNT`, status totals, groupings, and auxiliary statistics.
- Expanded relationships, notes, approval history, and linked documents.
- Field-selection parameters or nested queries.
- Error messages, cursors, `totalCount`, and metadata that can disclose information.

A good oracle does more than grep for canaries. It compares returned ID sets against A's permitted fixture set, validates response schema, and checks independently computed expected aggregates.

List test example:

```text
fixture A has 2 requests pending approval
fixture B has 5 requests pending approval

GET list in scope A:
  all IDs belong to A's permitted set
  totalCount equals A's expected count under filter
  no CANARY_B present
  next page preserves the same scope
```

Do not check only that length equals 2: the API could return two wrong-tenant records. Nor check only that all IDs belong to A: `totalCount = 7` still leaks out-of-scope data.

For timing signals, do not conclude there is no leak just because two requests have similar latency in a single run. Timing side channels require dedicated measurement and analysis methods; deterministic data and side-effect oracles come first.

## 7. Java illustration: a controlled HTTP probe

The following example assumes the contract uses header `X-Tenant-ID`, valid personal tokens, and returns `404` for out-of-scope objects. The code uses Java 17's built-in HTTP client with no test framework dependencies. Endpoints and fixtures must be replaced with those of the system under test.

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

record TenantIdentity(String accessToken, String tenantId) {
}

record IsolationFixture(
        TenantIdentity userA,
        TenantIdentity userB,
        String requestA,
        String requestB,
        String canaryB) {
}

final class TenantReadProbe {
    private TenantReadProbe() {
    }

    static void verify(URI baseUri, IsolationFixture fixture)
            throws Exception {
        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(5))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        HttpResponse<String> ownA = get(
                client, baseUri, fixture.userA(), fixture.requestA());
        check(ownA.statusCode() == 200, "Control A failed");

        HttpResponse<String> ownB = get(
                client, baseUri, fixture.userB(), fixture.requestB());
        check(ownB.statusCode() == 200, "Control B failed");
        check(ownB.body().contains(fixture.canaryB()),
                "Control B did not expose its expected test marker");

        HttpResponse<String> cross = get(
                client, baseUri, fixture.userA(), fixture.requestB());
        check(cross.statusCode() == 404,
                "Cross-tenant response violated the API contract");
        check(!cross.body().contains(fixture.canaryB()),
                "Cross-tenant test marker was disclosed");
    }

    private static HttpResponse<String> get(
            HttpClient client,
            URI baseUri,
            TenantIdentity identity,
            String requestId) throws Exception {
        // Fixture IDs are safe path segments generated by the test setup.
        URI uri = baseUri.resolve("/api/purchase-requests/" + requestId);
        HttpRequest request = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(5))
                .header("Authorization", "Bearer " + identity.accessToken())
                .header("X-Tenant-ID", identity.tenantId())
                .GET()
                .build();
        return client.send(request, HttpResponse.BodyHandlers.ofString());
    }

    private static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }
}
```

The `check` helper always runs, regardless of whether Java assertions are enabled. The test does not print tokens in error messages and does not follow redirects that could mask the endpoint contract.

This is only a minimal read probe. In real test suites, parse JSON with an appropriate tool to verify IDs, field sets, and nested data; substring canary checks do not replace full oracles.

## 8. Testing writes with before–after snapshots

An API can return an error after already modifying data or emitting messages. Therefore, write tests need an observation source independent of the repository path under test.

In the test environment, snapshots can be taken via a test connection authorized to read the relevant fixtures:

```sql
SELECT tenant_id, id, state, version, supplier_id
FROM purchase_request
WHERE tenant_id IN (:fixture_tenant_a, :fixture_tenant_b)
ORDER BY tenant_id, id;
```

This is a query for test oracles on synthetic data. It is not a pattern for cross-tenant business endpoints.

Pattern for a forbidden write case:

```text
before = snapshot fixtures A, B, and related auxiliary data
externalBefore = request count received by fake provider

invoke action on object B using actor and scope A

verify error code and response per contract
after = read independent snapshot
verify B's object, version, and relationships unchanged
verify no new decisions or requests for B
verify no unauthorized execution outbox records
verify fake provider received no additional requests
```

Do not use the same method missing tenant scope as the oracle and conclude data is unchanged just because that method fails to see the affected record. The oracle must query fixtures using independently defined identifiers and scope.

Log records about a denied attempt may legitimately appear. Distinguish them from success audits, approval decisions, or unauthorized business side effects.

## 9. Testing relationships and database constraints

Cases to include:

| Action | Unauthorized variant | What to check |
| --- | --- | --- |
| Create request in A | Use B's `supplierId` | No cross-tenant relationship stored |
| Read file of request A | Pass B's `attachmentId` | Does not return B's bytes or download URL |
| Read approval slip | B's approval round attached to A's request route | Does not accept mismatched IDs |
| Add note | Reference parent B in body of A's request | Does not create record under wrong parent or tenant |
| Edit object | Send new `tenantId` or change owner to B | Does not move data via routine patch |

Also add wrong parent–child cases within the same tenant. An API checking only tenant without checking the attachment belongs to the right parent can still violate object-level permissions.

At the database tier, test composite foreign keys or equivalent mechanisms using invalid relationship data. When constraints block it, verify the transaction leaves no earlier partial writes behind.

The API tier still needs contract-compliant responses. A `500` error from a constraint may block persistence, yet does not prove the API handles permissions properly, avoids leaking internal names/data, or avoids calling external systems before the error occurs.

## 10. Testing batches, statistics, and quotas

For batch commands, build lists containing valid A IDs, real B IDs, and nonexistent IDs. Pick expectations per contract:

- If all-or-nothing, zero items commit when the batch is invalid.
- If per-item, only authorized items change and errors disclose no unauthorized data.
- Duplicate IDs produce no extra side effects or skewed check counts.
- Department permissions and state are evaluated per item, not inherited from the first item.

For statistics, fixtures should create clear numerical differences between A and B so global counts are easy to spot. Test empty filters, multiple OR branches, search, and any data-union branches the endpoint supports.

For per-tenant quotas, verify a valid operation in A changes only A's ledger and counters. System-wide quotas, if any, follow a different rule; do not treat every shared effect as a bug without checking policy.

Specifically test identical local business codes in both tenants. A unique key or task key missing tenant can make B's request conflict with A's data even without directly leaking a record.

## 11. Caches and idempotency must be tested across access orders

A test calling the API only on an empty cache can miss severe bugs. Vary the order:

```text
warm cache with user A, scope A
read with user B, scope B
attempt to read A's ID from scope B

clear or recreate cache fixtures
warm in order B then A
repeat checks
```

With colliding local IDs, ID-only cache keys are easily caught. With global IDs, still test access by an unauthorized user after the cache holds the response or entity, because caches must never bypass authorization.

Also check list caches, role-based projections, nested relationships, and batch data loaders. Users A and B holding equal role levels prevent tenant cases from being confused with field-permission differences; add separate field-permission cases afterward.

For idempotency, user AB can send the same key in two different scopes if the contract defines keys per tenant. Both valid operations must yield independent, right-tenant results without returning the other scope's stale outcome or colliding via a semantically wrong global cache.

Also test reusing a key while changing objects within the same scope, retrying the same intent, and using different keys on the same operation. Tenant isolation must not break per-tenant deduplication invariants.

## 12. Workers, callbacks, and external side effects

A queue can transport syntactically valid messages with conflicting authority:

```text
tenantId = A
resourceId = B's request
operationId = operation belonging to B
```

Tests must verify consumers do not use broad credentials to handle messages as if every field were trustworthy. Sender source, job type, and the tenant scope the source may assert are part of the test data.

Key cases:

- Message has only resource ID and lacks required tenant.
- Valid tenant yet mismatched operation or snapshot relationship.
- Duplicate events or colliding local IDs across tenants.
- Well-formed callback matching another tenant's operation.
- Worker processes A then fails, then receives B's job on the same thread.
- An old message arrives after permissions or state changed.

Use fake providers or test doubles at external boundaries to capture received requests, including operations and business scopes to match. Check for zero unauthorized calls, not merely internal state after rollback.

If the system recorded a valid operation before a permission change, whether it continues or halts must follow the operation's contract. Do not lump every late message into a tenant attack, yet always verify it stays bound to the right tenant and object.

## 13. Async contexts and reused connections

Connection pools and thread pools can make simple sequential tests insufficiently sensitive. Intentionally engineer reuse schedules:

```text
request A succeeds
request A hits exception before context cleanup
request B runs on reused resource
request missing scope runs next
```

The expectation is B uses only B, while the unscoped request is handled per contract rather than inheriting leftover A or B scope.

In integration environments, configure tiny pools or a single worker to maximize reuse of the same connection or thread. Follow with parallel tests across multiple resources to catch cross-request context mix-ups.

If using database session variables or row-level security, test with the same account type and permissions the real application uses. A test account with extra privileges can produce results unrepresentative of production.

For per-tenant schemas or databases, verify the right connection selection and no fallback when mapping is missing. Oracles can use test instrumentation to observe where data was written without exposing sensitive infrastructure details in production responses.

Race windows need deliberate synchronization points, such as pausing after reading context while letting another request run. Adding `sleep` alone does not guarantee the intended execution schedule and easily creates flaky tests.

## 14. Export files, download paths, and data outside the main response

Testing an export job should cover the full lifecycle:

```text
create job in scope A
worker runs job
file is written
authorized user downloads file
user B or scope B attempts to access that job and file
```

Verify file contents with fixture oracles, not just filenames or job metadata. A right-tenant query on the job-creation endpoint does not prove the worker's query is right-tenant.

Other paths must also be in the test checklist:

- Signed download URLs and permission checks before issuing URLs.
- Per-tenant emails or webhooks and permitted recipients.
- Search indexes and reporting projections.
- Subscriptions or long-lived connections streaming data after initial authentication.
- Proxy caches or response distribution layers.
- Logs and audit UIs viewable by tenant users.

Evaluate already-released external data according to system capabilities. Tests should not demand revoking an already-downloaded copy merely by changing permissions, yet must verify new access attempts obey the published contract.

## 15. Choosing the right testing layers

| Layer | What it verifies well | What remains unproven |
| --- | --- | --- |
| Unit policy | Scope rules, memberships, and permission conditions | Whether SQL and real config enforce the rules |
| Repository with real DB | Predicates, joins, constraints, and transactions | Whether tokens, routes, or messages build the right context |
| Integration API | Combination of auth, scope, queries, and responses | Whether all paths outside the main API are covered |
| Worker and outer edges | Message context, deduplication, and side effects | Whether UI or other endpoints are also correct |
| Cross-component flows | Job, file, callback, and cache chains | Whether all concurrency schedules have been exercised |

Do not mock a repository returning A's data and claim the service never returns B's data. That test may validate policy while missing a real repository dropping the tenant condition.

Conversely, a valid SQL test does not prove the HTTP layer is not taking tenant from an unverified body. Layers must complement each other along real boundaries.

Select matching databases and permission mechanisms for cases relying on locks, transactions, or row policies. An alternative environment with different semantics must be noted as a limit of evidence, not assumed equivalent by default.

## 16. Evaluating suite strength and expanding tests

A test catalog should be built from business contracts and data paths, not solely generated from existing code conditions. If code misses a protective branch and tests use that same flawed setup as baseline, both can be wrong together.

Ways to increase sensitivity:

- Parameterize actor–scope–resource tuples across multiple synthetic tenants.
- Create identical roles, states, and object types to isolate the tenant variable.
- Generate varied parent–child combinations, ID lists, and cache orderings.
- Maintain independent expectation tables for permitted record sets, fields, and side effects.
- Whenever adding a child table, endpoint, report, or worker, add that path to the catalog.

Sensitivity can be checked with mutation testing on a test branch: intentionally remove a tenant predicate or corrupt a cache key to see if the right test group catches it. This checks sensitivity, not changing production config to weaken protection.

If another defense layer still upholds the invariant, mutating one layer may not produce an observable failure at the API tier. Evaluate at the appropriate tier and understand remaining protections, rather than assuming every single line of tenant predicate must independently fail an end-to-end test.

Randomized cases need seeds or reproducible data. When a bug is found, minimize it into concrete fixtures and execution schedules to fix and keep as regression tests.

## 17. Recording findings and avoiding false conclusions

A useful test record should include:

```text
verified actor and scope in fixture
target object and its true tenant
control case proving route, data, and action are valid
request sent and expected result contract
actual response along with structure and metadata checks
before–after data diff
relevant outbox, operations, and external boundary calls
concurrency schedule or cache ordering if applicable
configuration version, schema, and run conditions needed to reproduce
```

Do not log full tokens or credentials into reports. Use fixture identifiers and enough info to reproduce in a controlled environment.

Conclusions to avoid:

| Hasty conclusion | Problem |
| --- | --- |
| “Returns 404 so cross-tenant is impossible” | Lacks controls and side-effect observation |
| “No canary seen so no leak” | May leak IDs, counts, other fields, or download paths |
| “DB unchanged so safe” | External calls or messages may have been created |
| “We have RLS so no API tests needed” | Context and DB account permissions may be wrong |
| “UUIDs are unguessable so no cross-tenant cases needed” | Knowing an ID must not turn into access permission |
| “Two tests in parallel cover concurrency” | May not hit the exact window needing verification |
| “Every cross-tenant access must fail” | May ignore legitimate authorized admin paths |

Document tested scope and remaining limits explicitly. Operational telemetry like unscoped queries, cross-tenant relationship errors, or contextless workers can supplement post-deployment evidence, yet do not replace pre-change tests.

## 18. Process for applying to a new feature

1. Identify tenant-owned data, shared data, and actions permitted across tenants.
2. Create at least two tenants with valid objects, equivalent roles, and distinct marker data.
3. Write passing control cases before writing denied cross-tenant cases.
4. Map a matrix of tenant selection sources, direct IDs, relationships, and indirect queries.
5. Check responses alongside data snapshots, operations, outbox, and external boundaries.
6. Add batches, statistics, quotas, idempotency, caches, and export files.
7. Force connection or thread reuse, then engineer controlled concurrency schedules.
8. Run at the exact API, repository, database, and worker tiers the feature uses.
9. Save reproducible cases and independent oracles as regression tests when fixing bugs or extending access paths.

Tenant isolation testing is convincing when it shows exactly who is acting, which scope was verified, and whether all data and side effects obey that scope. Control cases, independent oracles, and full observation of side effects catch flaws that a single HTTP denial status code can never prove.
