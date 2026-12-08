# Sort authorization tests — Testing data sorting authorization

## 1. Proving more than that the API accepts a field name

In the **Sorting Rules** chapter of Business Logic Security, sort authorization tests verify that callers can use only authorized sorting options in the proper context, and that sorting never widens data scope or alters business rules.

A request returning `200` with correctly ordered rows does not by itself prove sort authorization is right. Nor does a `403` prove a forbidden field was caught: the request may have lacked a session or CSRF token and been blocked before reaching the policy.

The test suite must protect specific invariants:

- Public sort names map only to permitted properties/expressions.
- Actors cannot use restricted fields, even when those fields exist on the entity.
- Tenant, object permissions, and business filters remain unchanged across sort selections.
- Sorting does not leak information through ordering outside the granted contract.
- Mandatory priority order and tie-breakers remain intact.
- A read operation with sorting never triggers approval decisions, price changes, or other business side effects.

This is authorization and behavior boundary testing. It is not merely testing a comparator or confirming an ORM library understands a property name.

## 2. Starting from an independent contract and permission matrix

### 2.1. Illustrative API contract

Consider `POST /orders/search` using JSON for search criteria. In the example, the endpoint reads only the caller's orders within the active tenant, filters by state, and returns `items` plus `totalElements`.

```json
{
  "state": "PENDING_APPROVAL",
  "page": 0,
  "size": 20,
  "sort": [
    { "field": "createdAt", "direction": "DESC" }
  ]
}
```

Sort rules chosen by the product for this lesson:

| Rule | Expected contract |
| --- | --- |
| Basic fields | `createdAt`, `number` |
| Amount field | `amount`, requiring both amount read and amount sort permissions |
| Alias | `number` maps to internal property `reference` |
| Unpublished | `totalAmount`, `internalRiskScore`, relationship paths, and arbitrary expressions |
| Direction | Exactly `ASC` or `DESC` |
| Term count | One to two terms when a `sort` array is present |
| Omitted `sort`/null | Uses `createdAt DESC, id ASC` |
| Empty array, duplicate terms, invalid terms | Rejects the entire sort |
| Tie-breaker | Server appends `id ASC` after valid terms |
| Sort error | `400` and public code `INVALID_SORT` in the example |

These error codes and limits are an illustrative contract, not a universal standard for every API. Your project's test suite must adhere to actual predefined choices rather than tweaking expectations to match current responses just to get green tests.

### 2.2. Matrix goes beyond just admin and user roles

| Test profile | Search own orders | Read amount | Sort amount | Result for `amount ASC` |
| --- | --- | --- | --- | --- |
| BASIC | Yes | No | No | Rejected |
| AMOUNT_READ_ONLY | Yes | Yes | No | Rejected |
| AMOUNT_SORT_ONLY | Yes | No | Yes | Rejected per this contract |
| FINANCE | Yes | Yes | Yes | Allowed |
| NO_SEARCH | No | Maybe | Maybe | Blocked at functional permission |

Each profile also needs appropriate tenant, ownership relationships, and account state. A field granted on a financial report is not automatically granted on a personal API or approval queue.

OWASP recommends automating tests from an authorization matrix covering functional, logical-role, and data dimensions. See [OWASP — Authorization Testing Automation Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Testing_Automation_Cheat_Sheet.html). In this lesson, field, direction, and operation are additional dimensions needed for sort behavior.

## 3. Building fixtures that expose bugs clearly

### 3.1. Values must not accidentally share the same order

An illustrative fixture for actor Lan in tenant A:

| Alias | Tenant | Owner | Created date | Order code | Amount | State |
| --- | --- | --- | --- | --- | --- | --- |
| A | A | Lan | 2026-01-03 | PO-020 | 300 | PENDING_APPROVAL |
| B | A | Lan | 2026-01-01 | PO-010 | 900 | PENDING_APPROVAL |
| C | A | Lan | 2026-01-03 | PO-030 | 100 | PENDING_APPROVAL |
| D | A | Minh | 2026-01-02 | PO-005 | 50 | PENDING_APPROVAL |
| E | B | Đức | 2026-01-04 | PO-001 | 1 | PENDING_APPROVAL |
| F | A | Lan | 2026-01-05 | PO-000 | 0 | APPROVED |

Assume A's ID precedes C's ID under database comparison. With filter `PENDING_APPROVAL`, Lan must receive only A, B, C with total 3.

Independent oracles:

```text
createdAt DESC, id ASC → A, C, B
number ASC, id ASC    → B, A, C
amount ASC, id ASC    → C, A, B
```

This lets bugs mapping `number` to creation date or `amount` to order code be detected. If a fixture has dates, codes, amounts, and IDs all ascending together, many broken implementations still return the expected ID sequence.

### 3.2. Out-of-scope rows should be able to float to the top

D and E have smaller amounts than Lan's orders; E is also newer. If a query drops ownership or tenant predicates when switching sorts, they readily appear in observable positions. F catches dropped status filters.

Internal fields such as `internalRiskScore` with distinct values can be added to test hidden-field usage permissions. The oracle is that the API rejects unpublished choices, not merely hiding the field value from JSON.

Each test should have isolated fixtures or data clearly partitioned by tenant/actor/ID. Names A, B, C are lesson aliases; the test harness can generate distinct UUIDs and expose `aId()`, `bId()`, `cId()` for assertions.

## 4. Choosing test layers and avoiding false negatives

### 4.1. Three verification layers with distinct purposes

| Layer | What it can prove | What it does not prove alone |
| --- | --- | --- |
| Pure policy/resolver tests | Field permission matrix, aliases, direction, defaults, term limits | HTTP binding, security config, and actual SQL |
| Application integration tests | Auth → service → resolver → persistence → response | External proxies, deployment caches, or edge parsers |
| Deployment-path tests | Caches, gateways, compatibility APIs, related jobs/exports | Entire policy from a single happy-path route |

Not every input string needs to go through the slowest layer. Cover rules with small tests, then pick key boundaries to verify through the real pipeline.

### 4.2. Keep non-target factors valid

When testing that BASIC cannot sort `amount`, use a logged-in account with order-search permission, valid JSON body, and existing data. If the API uses session cookies with CSRF enabled for POST, supply a valid CSRF token.

Spring Security documents adding valid CSRF tokens when testing protected methods at [Testing with CSRF Protection](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/csrf.html). Missing tokens can block requests before sort policy runs.

Include a **positive control**: same actor, session, endpoint, and body structure, but using `createdAt DESC` succeeds. For financial permissions, also test FINANCE using `amount ASC` successfully, catching an implementation that rejects every field while keeping negative tests green.

### 4.3. Security configuration must actually participate

MockMvc must pass through the proper filter chain. Spring describes integrating `springSecurity()` when building MockMvc manually in [Setting Up MockMvc and Spring Security](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/setup.html).

If using auto-configured test security, verify security is not disabled or replaced by permit-all rules. If policies live in method security, corresponding beans and interceptors must be active; instantiating a service with `new` does not prove that protection path.

A mock principal with roles does not automatically create database memberships, ownerships, or grants. Session/test principals must match how the application resolves actors and tenants. If signature or token claim validation needs testing, cover that in dedicated authentication tests rather than inferring it from a MockMvc request with an attached `Authentication`.

## 5. Pure policy tests following the field and permission matrix

Suppose the application has `OrderSortResolver.resolve(terms, actor)` returning `Sort`, with record `SortTerm(field, direction)`. Tests below illustrate structure only; resolver, actor factory, and exception are application components.

### 5.1. Do not collapse two permissions into one

```java
static Stream<Arguments> amountPermissionCases() {
    return Stream.of(
        Arguments.of(false, false, false),
        Arguments.of(true,  false, false),
        Arguments.of(false, true,  false),
        Arguments.of(true,  true,  true)
    );
}

@ParameterizedTest
@MethodSource("amountPermissionCases")
void amountRequiresBothCapabilities(
        boolean canReadAmount,
        boolean canSortAmount,
        boolean allowed) {
    Actor actor = testActors.searcherWithAmountPermissions(
        canReadAmount, canSortAmount);
    List<SortTerm> input = List.of(new SortTerm("amount", "ASC"));

    if (allowed) {
        Sort result = resolver.resolve(input, actor);
        assertThat(result.toList())
            .extracting(Sort.Order::getProperty)
            .containsExactly("totalAmount", "id");
    } else {
        assertThatThrownBy(() -> resolver.resolve(input, actor))
            .isInstanceOf(InvalidSortException.class);
    }
}
```

Expectations come from the product matrix. Do not compute `allowed` by calling the policy function under test.

### 5.2. Existing but unpublished fields must be rejected

```java
@ParameterizedTest
@ValueSource(strings = {
    "totalAmount",
    "internalRiskScore",
    "customer.email",
    "LENGTH(reference)",
    "1",
    "createdAt DESC"
})
void rejectsUnpublishedSortChoices(String field) {
    Actor actor = testActors.financeSearcher();

    assertThatThrownBy(() -> resolver.resolve(
        List.of(new SortTerm(field, "ASC")), actor))
        .isInstanceOf(InvalidSortException.class);
}
```

Using a high-privilege actor here separates “not a public choice” from lacking basic permissions. `totalAmount` is a valid internal property in the model, so the test catches implementations checking only whether a property exists.

### 5.3. Checking syntax and normalization per contract

Add independent cases for direction, empty arrays, null terms, null fields, duplicate terms, exceeded counts, and default sorts. For multiple terms, assert both properties and directions in exact priority order.

Do not merely assert `Sort` contains the expected field. A result with an extra sensitive property appended at the end can still pass a `contains` assertion. For small fixed structures, `containsExactly` is better for catching extra terms or wrong order.

## 6. Java integration tests with MockMvc and real persistence

The skeleton below assumes the API returns `items`, `totalElements`, and errors with `code`. `CommittedFixtures`, `TestSessions`, `BusinessProbe`, `Fixture`, `SearchRequest`, `SortTerm`, `TestPage`, and `TestOrder` are test harness/DTO types to implement. The example is not a standalone class runnable in every project.

```java
@SpringBootTest
@AutoConfigureMockMvc
class SortAuthorizationIT {
    @Autowired MockMvc mvc;
    @Autowired ObjectMapper objectMapper;
    @Autowired CommittedFixtures fixtures;
    @Autowired TestSessions sessions;
    @Autowired BusinessProbe probe;

    @Test
    void basicActorGetsDefaultOrderWithinOwnScope() throws Exception {
        Fixture f = fixtures.ordersForProfile(Profile.BASIC);
        TestPage page = readPage(search(f, null)
            .andExpect(status().isOk())
            .andReturn());

        assertThat(page.items()).extracting(TestOrder::id)
            .containsExactly(f.aId(), f.cId(), f.bId());
        assertThat(page.totalElements()).isEqualTo(3);
    }

    @ParameterizedTest
    @ValueSource(strings = {"amount", "internalRiskScore", "totalAmount"})
    void basicActorCannotUseProhibitedField(String field) throws Exception {
        Fixture f = fixtures.ordersForProfile(Profile.BASIC);
        search(f, List.of(new SortTerm("createdAt", "DESC")))
            .andExpect(status().isOk());
        BusinessView before = probe.readInNewTransaction(f.scopeId());

        search(f, List.of(new SortTerm(field, "ASC")))
            .andExpect(status().isBadRequest())
            .andExpect(jsonPath("$.code").value("INVALID_SORT"));

        BusinessView after = probe.readInNewTransaction(f.scopeId());
        assertThat(after).isEqualTo(before);
    }

    @Test
    void financeActorCanSortAmountButCannotWidenObjectScope() throws Exception {
        Fixture f = fixtures.ordersForProfile(Profile.FINANCE);
        TestPage page = readPage(search(
                f, List.of(new SortTerm("amount", "ASC")))
            .andExpect(status().isOk())
            .andReturn());

        assertThat(page.items()).extracting(TestOrder::id)
            .containsExactly(f.cId(), f.aId(), f.bId());
        assertThat(page.totalElements()).isEqualTo(3);
    }

    private ResultActions search(Fixture f, List<SortTerm> sort) throws Exception {
        SearchRequest request = new SearchRequest(
            "PENDING_APPROVAL", 0, 20, sort);
        return mvc.perform(post("/orders/search")
            .session(sessions.forActor(f.actorId()))
            .with(csrf().asHeader())
            .contentType(MediaType.APPLICATION_JSON)
            .content(objectMapper.writeValueAsString(request)));
    }

    private TestPage readPage(MvcResult result) throws Exception {
        return objectMapper.readValue(
            result.getResponse().getContentAsString(StandardCharsets.UTF_8),
            TestPage.class);
    }
}
```

Key static imports are `MockMvcRequestBuilders.post`, `MockMvcResultMatchers.status/jsonPath`, `SecurityMockMvcRequestPostProcessors.csrf`, and AssertJ's `Assertions.assertThat`. Remaining types come from Java, JUnit Jupiter, Spring Test, Jackson, or the described test harness.

Conditions for this skeleton to be meaningful:

1. Fixtures are committed before the request, and actors have server-managed grants and tenant.
2. Each fixture contains equivalent orders A–F with distinct IDs. A/C share primary sort key values with known ID ordering.
3. Real business services and persistence are invoked; do not mock the search service to return a pre-ordered list.
4. `BusinessProbe` returns an immutable snapshot from a new transaction, not a JPA entity shared with the flow under test.
5. Sessions match the application's actual authentication mechanism. If using bearer tokens, swap the request adapter for the matching test setup.
6. The real API follows the null-sort contract in the example; serializing null vs omitting fields should be tested explicitly rather than relying on accidental Jackson defaults.

This skeleton does not cover the entire matrix. It illustrates three complementary proofs: valid default, forbidden fields rejected on a valid request, and permitted financial fields preserving object scope.

## 7. Inspecting query boundaries and hidden-field errors

### 7.1. Do not treat ORM exceptions as authorization

If an `internalRiskScore` request reaches the ORM and causes a `500`, the test must not pass merely because the status is not `200`. The example contract requires controlled sort rejection before executing order queries with that field.

Spring Data JPA documents sorting by property/alias and adding expressions via `JpaSort.unsafe`. See [Spring Data JPA — Using Sort](https://docs.spring.io/spring-data/jpa/reference/jpa/query-methods.html#jpa.query-methods.sorting). Tests must protect application policy rather than depending on a framework version happening to reject an expression.

Normalized query commands can be observed at the query-adapter boundary using a test wrapper that still delegates to the real implementation. For rejected requests, there must be no order-lookup command using the forbidden property and no unsorted fallback command.

Do not require “zero SQL at all”, because authentication, membership, or auditing may execute queries. Specify the exact query type and observation conditions.

### 7.2. Payloads must be valid transport data

Use a serializer to construct JSON containing fields such as `LENGTH(reference)` or `createdAt DESC`. If malformed JSON fails before the resolver runs, the test only proves the parser rejects invalid JSON.

For query-string APIs, send proper parameter encoding and observe how binding preserves multiple terms. If the API accepts sort in both body and query parameters, define precedence or reject conflicts; test all published paths.

Column names and sort directions are structural choices requiring fixed mapping, while data values continue to be bound. This principle is explained at [OWASP — SQL Injection Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/SQL_Injection_Prevention_Cheat_Sheet.html). Testing only syntactically valid names does not cover that boundary.

### 7.3. Hiding values does not prove property usage is blocked

An API returning IDs ordered by `internalRiskScore` without including that field in JSON can still violate the contract. Tests must verify requests to use the field are rejected, not only assert the response lacks sensitive keys.

If the API intentionally allows sorting by a hidden metric, permission to observe that ordering must be explicitly stated with its own oracle. Never infer that permission from a developer forgetting to add the field to the serializer.

Error responses must not list internal schemas or stack traces either. If responses return available sort choices, verify they reflect only public choices appropriate for the actor and operation.

## 8. Checking object permissions across all permitted choices

### 8.1. Field permission must not widen the dataset

Repeat tests for `createdAt`, `number`, and `amount` with appropriate actors. On fixture A–F, every allowed choice must include only A, B, C while `PENDING_APPROVAL` filter is active.

This catches bugs such as:

```text
Date sort branch uses a tenant/owner-scoped query.
Amount sort branch switches to a tenant-wide reporting query.
Order code sort drops the status filter.
```

Testing only date sorting misses these alternate query paths.

### 8.2. Metadata must share the same scope

`totalElements`, page counts, facets, or total amounts must not count from a broader set just because items were filtered. On static fixtures, a total of 3 is a meaningful oracle for catching D, E, or F being counted by mistake.

Do not mix exact-count tests on static data with concurrent-mutation tests without defining observation points. Count discrepancies from two read snapshots differ from counts missing permission predicates.

### 8.3. Checking client-declared attributes

If a request supplies out-of-contract fields such as `actorId`, `tenantId`, `financeUser`, or `allowedSortFields`, they must never elevate privileges. Depending on contract, the API may reject or ignore unknown fields, but must never substitute them for trusted context.

Identity tests must flow through the application's real actor/tenant resolution. A mock principal carrying a `FINANCE` role without a tenant relationship must not accidentally serve as a positive control for financial permissions in an arbitrary tenant.

## 9. Multi-key ordering, nulls, and business priority

### 9.1. Test both order correctness and completeness

On static data, traverse small pages and concatenate IDs. Check:

```text
ID sequence matches the full order derived from fixture
no IDs outside the permitted set
no duplicated or missing IDs
tie-breaker preserved when primary sort values match
metadata and has-next indicators match the contract
```

Asserting only “all returned items are permitted” still passes on an empty response. Asserting only an unordered set of IDs misses inverted sort directions or swapped multi-term priority.

### 9.2. Null placement and data types require a real database

If nullable fields are supported, create null and non-null rows and check null positions for every allowed profile/direction. PostgreSQL describes null ordering and independent per-key directions at [Sorting Rows](https://www.postgresql.org/docs/18/queries-order.html).

An in-memory substitute database in tests can follow different rules from the deployment database. For collation, money types, enums, or computed expressions, test against the target-compatible backend/provider rather than inferring from a Java comparator.

String order codes may need lexicographical or numeric-part ordering; tests must use the expectation chosen by the product. Do not assume `PO-10` and `PO-2` follow one specific order merely because they look numeric.

### 9.3. Mandatory priority keys cannot be overridden by clients

If a queue endpoint requires `priorityClass DESC` ahead of secondary terms, build a fixture with a high-tier row whose secondary value would fall last if the client controlled the full sort. Send every allowed secondary profile and confirm no low-tier row overtakes a high-tier row against policy.

This tests workflow rules, not just the field allowlist. Also protect write paths for `priorityClass`; allowing valid key selection does not stop an actor from editing key values to jump the queue.

## 10. Caching, cursors, permission revocation, and other access paths

### 10.1. Cache hits must be tested with differently privileged actors

An important scenario:

1. A `FINANCE` actor runs `amount ASC` to warm the cache.
2. A `BASIC` actor searches with identical criteria and requests the same sort.
3. The `BASIC` request is still rejected per policy, never receiving the cached page.
4. `BASIC` using `createdAt DESC` still succeeds and receives only their own scope.

This scenario distinguishes field-permission errors from an entirely broken session. Test both internal caches and deployment cache layers if they can serve endpoint responses.

### 10.2. Changed permissions must honor system commitments

Under a live-permission-check contract, let an actor use `amount`, revoke amount sort or read permission, then send the next request with the same still-valid auth session/token. The API must not rely on stale cached grants to keep authorizing against commitment.

If the product uses a different bounded-validity permission model, clearly state the decision point and matching oracle. Do not accidentally demand instant revocation in a test where architecture guarantees expiry only on a published cycle.

### 10.3. Cursors are not proof of sort permission

Create a cursor with `amount ASC`, then try:

- Using the cursor as a different actor or tenant.
- Switching sort to `createdAt DESC` while keeping the old cursor.
- Using the cursor after field permission is revoked under the model under test.
- Tampering with sort/field inside the token or using an expired token.

Outcomes must follow the defined continuation or error contract. Do not discard the token and return a default-sorted page, and do not trust unverified token properties to bypass current policy.

### 10.4. Exports, background jobs, and compatibility APIs

A system might protect the main API while an export endpoint still accepts arbitrary field names. Where such paths exist, test them according to their defined operations/permissions: submit permission, allowed sorts, worker execution permissions, and download permissions.

Do not infer from a resolver unit test that every entry point calls the resolver. Integration tests must prove actual paths maintain their respective boundaries.

## 11. Verifying business side effects and observation methods

### 11.1. Before/after snapshots must be truly independent

Snapshots for tests can include authoritative prices, states, approvers, decisions, reservations, and related business outboxes/jobs. Read in a new transaction after the request and return immutable data.

Do not reuse the same managed JPA entity for both `before` and `after`. Two references could point to the same mutated data. Nor rely on auto-rolled-back test transactions to conclude the request left no committed changes.

Access audits, rejection audits, or technical metrics may change by design. Oracles must distinguish those from unauthorized approval decisions or payment jobs spawned by a read operation.

### 11.2. With async flows, inspect pending execution commands too

A rejected sort request might not change state immediately yet still enqueue a business job via a buggy interceptor. Observe both outboxes/queues and outcomes when controlled consumers process related tasks.

Do not use `verifyNoInteractions()` on a controller mock as system-wide proof. A worker or alternate call path can still emit side effects. For concurrent interaction tests, use barriers/latches at coordination points rather than plain sleeps.

### 11.3. Observe the right boundary and avoid brittle assertions

Exact SQL string matching is not strictly necessary, as aliases, quoting, or provider plans can shift while policy stays intact. Assert normalized sort structures at the adapter, results on independent fixtures, and absence of queries using forbidden fields.

However, inspecting only normalized plans is also insufficient if the final adapter concatenates raw input afterward. Combine structural observation with integration tests against real queries for high-risk branches.

## 12. CI regression and defect reporting

### 12.1. A small test suite should catch key regressions

The following faulty changes should fail one or more tests:

| Faulty change | Test that must catch it |
| --- | --- |
| Weakening two-permission check to one permission | `AMOUNT_READ_ONLY`/`AMOUNT_SORT_ONLY` matrix |
| Using reflection to expose all entity properties | Existing-but-unpublished internal fields |
| Passing field directly to `Sort.by` or query expression | Adapter boundary and out-of-contract field/expression tests |
| Dropping tenant/owner in amount branch | Fixtures D/E and total element count |
| Mapping `number` alias to `createdAt` | Oracle B, A, C instead of A, C, B |
| Dropping the tie-breaker | Primary-key-tie fixture and multi-page test |
| Catching error and requerying unsorted | Full-request failure case and zero-fallback check |
| Caching without current permissions | Cache warm-up and permission revocation tests |

This list evaluates test-suite coverage goals. It does not mean you must auto-generate every mutation or perform broad code edits just to complete an article.

When adding a new property to an entity, it must not become publicly sortable by default. For an intentional new sort option, update contracts, matrices, fixtures, and backend oracles accordingly.

### 12.2. Reporting distinguishes the failing layer accurately

```text
Case: BASIC-CANNOT-SORT-AMOUNT
Endpoint: POST /orders/search
Actor: tenant A order owner, has search permission, lacks amount sort permission
Positive control: createdAt DESC returns 200 and exact set A/B/C
Attack input: amount ASC, valid JSON, valid session and CSRF
Expected: 400 INVALID_SORT, no order query executed with amount
Observed: 200, order C/A/B, total 3
Conclusion: FAIL — object scope intact but field sort permission bypassed
```

Another defect may surface only in the backend:

```text
Case: NUMBER-ALIAS-MAPPING
Resolver output: reference ASC, id ASC
Expected IDs: B, A, C
Observed IDs from database path: A, C, B
Conclusion: FAIL — adapter/query did not execute the authorized sort
```

Reports should note policy version, test actor/tenant, normalized sort, and tested layer. Do not claim proxies or deployment caches were tested if the suite only ran MockMvc.

## 13. Practical exercise

A project currently has these tests:

```text
- All tests use @WithMockUser with role ADMIN.
- Forbidden sort cases assert only status != 200.
- Bodies in negative cases have malformed JSON.
- Repository is mocked to always return the same three-order list.
- Fixtures have dates, codes, and amounts all increasing with ID.
- No checks on counts, cursors, caches, or post-commit data.
```

Redesign the test suite:

1. Build the matrix for `BASIC`, `AMOUNT_READ_ONLY`, `AMOUNT_SORT_ONLY`, `FINANCE`, and `NO_SEARCH`.
2. Create orders A–F or an equivalent fixture with differing field orderings and out-of-scope rows.
3. Write positive controls and forbidden-field cases with valid transport, auth, and CSRF per configuration.
4. Prove aliases, directions, secondary terms, and tie-breakers are executed properly by the backend.
5. Verify real internal fields are still rejected even though absent from JSON.
6. Add cache-hit and permission-revocation scenarios per system commitments.
7. Specify before/after data and evidence needed to rule out unintended business side effects.

A sort authorization test suite is valuable when it proves sort choice authorization, real data ordering, and intact invariants on read paths—rather than merely proving a request was rejected somewhere.
