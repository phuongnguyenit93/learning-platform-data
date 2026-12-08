# Sort field allowlist — List of permitted sort fields

## 1. Allowlists govern ordering choice authority

In the **Sorting Rules** chapter of Business Logic Security, a sort field allowlist is the set of sorting choices published and permitted by the application in a specific context. The server maps each public name to a controlled property or query expression rather than passing raw client-submitted field names down to the data layer.

For example, an API for searching a user's orders allows sorting by creation date or order number. Users with finance permissions may additionally sort by total amount. That does not mean clients may use every entity property, every nested relationship, or every expression supported by the database.

Within this module, ordering choices must preserve all invariants: correct tenant, correct object permissions, correct business conditions, no exposure of restricted fields, and no turning top-of-list placement into authority to alter prices or bypass approvals.

After this lesson, learners can design a small sort contract, build a Java resolver, distinguish data parameters from query structure, and test both field permissions and actual result ordering.

## 2. Four risk categories when accepting free-form field names

### 2.1. Injecting structure into the query

The following code directly concatenates SQL structure from input:

```java
String sql = BASE_QUERY
    + " ORDER BY " + request.field()
    + " " + request.direction();
```

If input is not properly constrained, clients can influence expressions or structures the application did not intend to expose. Passing the concatenated string into a `PreparedStatement` afterward does not restore the lost boundary between data and structure.

Column names, table names, and sort direction keywords cannot be turned into safe identifiers or syntax simply by binding them as ordinary values. OWASP recommends mapping such structural choices to a fixed application-owned set while continuing to bind data values. See [OWASP — SQL Injection Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/SQL_Injection_Prevention_Cheat_Sheet.html).

### 2.2. Inference from unauthorized fields

An API might hide `internalRiskScore` from JSON while still allowing `sort=internalRiskScore`. The order of objects can reveal relative relationships in risk scores. If the actor also controls some reference records, inference capability can increase further.

This is not necessarily SQL injection. The field may exist and the ORM may process it validly, yet using that field still violates the API's authorization contract.

### 2.3. Expensive queries or corrupted result sets

Sorting by a multi-element relationship, a computation, or a field unsupported by an appropriate query plan can cause joins, row multiplication, or costly processing. A property's existence does not prove its cost and semantics fit the endpoint.

### 2.4. Altering mandatory business ordering

For a risk-review queue, the system may require a mandatory priority tier to come first before letting users choose ordering within that tier. If a client-supplied sort replaces the entire `ORDER BY`, someone could push items needing immediate handling to the bottom.

Therefore, an allowlist does not only answer “is the field syntactically valid?”. It also answers “is the actor allowed to use this field, in this way, on this endpoint?”.

## 3. Designing a public sort contract

### 3.1. API names are not database column names

Consider an API searching orders belonging to the caller. Illustrative contract:

| Public name | Internal JPA property | Type/semantics | Usage condition |
| --- | --- | --- | --- |
| `createdAt` | `createdAt` | Creation timestamp, non-null | Caller authorized to search own orders |
| `number` | `reference` | String order code, non-null | Caller authorized to search own orders |
| `amount` | `totalAmount` | Total amount within specified currency scope, non-null | Both amount read and amount sort permissions |
| Unpublished | `internalRiskScore` | Internal control score | Not part of this API |
| Unpublished | `id` | Server-appended tie-breaker key | Not selectable by client in example contract |

The alias `number` keeps the API contract independent of whether the entity uses `reference` and the database uses `reference_code` or another column name. Do not use a property list gathered via reflection as automatic documentation allowing every field.

### 3.2. Request structure with explicit semantics

A search body might contain:

```json
{
  "state": "PENDING_APPROVAL",
  "page": 0,
  "size": 20,
  "sort": [
    { "field": "createdAt", "direction": "DESC" },
    { "field": "number", "direction": "ASC" }
  ]
}
```

Real APIs may use query strings instead of JSON. Either way, specify how multiple terms are represented and how the parser preserves order. Do not let one layer interpret two terms while another layer takes only the first or last term.

In this lesson, the contract chooses:

- Omitting `sort` or passing `null` defaults to `createdAt DESC`.
- An empty sort array is rejected; it does not mean “no ordering needed”.
- Maximum two client-selected terms.
- Each field appears at most once after mapping to its canonical meaning.
- Direction accepts only exact `ASC` or `DESC`.
- Field names are case-sensitive and must exactly match the allowlist.
- One invalid term causes the entire sort request to be rejected; do not silently drop that term.
- Server appends `id ASC` as a tie-breaker after valid terms.

These are illustrative design choices. Other rules may be chosen, but the parser, authorization, query adapter, cursor, and tests must agree on the same contract.

### 3.3. Restricting fields, directions, and combinations

A field may be permitted in only one direction in a specific workflow, or only alongside certain other fields. If only a few orderings are meaningful and cost-controlled, publish profiles such as `NEWEST` or `AMOUNT_LOWEST` instead of supporting arbitrary combinations.

Do not expose `ignoreCase`, `nullsFirst`, `collation`, function names, or relationship paths just because the library has corresponding options. Every additional capability is part of the contract that must be evaluated.

## 4. Allowlists must be tied to actor and purpose

### 4.1. Field existence does not mean sorting is permitted

Checking via reflection that `internalRiskScore` is a property of `Order` only proves the model has that property. It does not prove the actor is permitted to use it to alter ordering.

A blocklist such as `password`, `secret`, or `riskScore` also easily misses new fields. With a closed allowlist, adding a property to an entity does not automatically expand API capabilities.

Protecting access to sensitive properties relates to the problem area OWASP describes in [API3:2023 — Broken Object Property Level Authorization](https://api-security.owasp.org/editions/2023/en/0xa3-broken-object-property-level-authorization/). In this lesson, permission to use a property for sorting is an explicit decision, even when its value is not returned directly.

### 4.2. Field read permission and sort permission can be defined separately

An application may choose not to allow sorting by a field even if the actor can read it—for example, because the field lacks stable ordering semantics or the query is too expensive. Conversely, if a product intentionally allows sorting by an unreturned metric, it must accept and assess the ordering information that can be inferred.

In the example, `amount` requires both `ORDER_AMOUNT_READ` and `ORDER_AMOUNT_SORT`. The permission context comes from the server, not from a body containing `financeUser=true`.

Tenant and object permissions do not disappear when a sort field is allowed either. A finance actor in tenant A must not see tenant B's orders simply because both tenants have a `totalAmount` column.

### 4.3. Do not share one global allowlist across all endpoints

Personal APIs, financial reports, approval queues, and admin endpoints may need different field sets. Bind policy to the specific operation and scope to avoid accidentally exposing a field added for reporting on a public API.

If the allowed choice set is cached, handle permission changes according to system guarantees. A cached list must not become a permanent grant after the actor loses access to financial data.

## 5. Java resolver: from input to server-controlled Sort

The example below uses records and switch expressions. `Actor` and `InvalidSortException` are application types to implement. Exceptions are mapped to safe input errors at the API layer per contract.

```java
public record SortTerm(String field, String direction) {}

public final class OrderSortResolver {
    private static final int MAX_CLIENT_TERMS = 2;
    private static final Map<String, String> JPA_PROPERTIES = Map.of(
        "createdAt", "createdAt",
        "number", "reference",
        "amount", "totalAmount"
    );

    public Sort resolve(List<SortTerm> requested, Actor actor) {
        List<SortTerm> effective = requested == null
            ? List.of(new SortTerm("createdAt", "DESC"))
            : requested;

        if (effective.isEmpty() || effective.size() > MAX_CLIENT_TERMS) {
            throw new InvalidSortException();
        }

        List<Sort.Order> orders = new ArrayList<>();
        Set<String> seenProperties = new HashSet<>();

        for (SortTerm term : effective) {
            if (term == null || term.field() == null || term.direction() == null) {
                throw new InvalidSortException();
            }
            if (term.field().length() > 32 || term.direction().length() > 4) {
                throw new InvalidSortException();
            }

            String property = JPA_PROPERTIES.get(term.field());
            if (property == null || !seenProperties.add(property)) {
                throw new InvalidSortException();
            }

            Sort.Direction direction = switch (term.direction()) {
                case "ASC" -> Sort.Direction.ASC;
                case "DESC" -> Sort.Direction.DESC;
                default -> throw new InvalidSortException();
            };

            if (term.field().equals("amount")
                    && (!actor.hasCapability("ORDER_AMOUNT_READ")
                        || !actor.hasCapability("ORDER_AMOUNT_SORT"))) {
                throw new InvalidSortException();
            }
            orders.add(new Sort.Order(direction, property));
        }

        orders.add(Sort.Order.asc("id"));
        return Sort.by(orders);
    }
}
```

Key imports are `java.util.*` and `org.springframework.data.domain.Sort`. The example shows one specific operation with three choices; if multiple workflows have different policies, extract field permissions/definitions into per-operation policies instead of expanding this map into a list of all entity fields.

Guarantees provided by the resolver:

1. Properties passed to Spring Data can only come from the static map or static tie-breaker key.
2. Directions are constructed as enums from a specific token set, not concatenated as raw input strings into the query.
3. Terms remain in the client-requested order; this is the priority order among keys.
4. `amount` cannot be used when either required capability is missing.
5. Duplicate terms are rejected by mapped property, preserving the rule if synonymous aliases are added later.
6. Missing/invalid values never become `Sort.unsorted()` or an arbitrary property.

The resolver still must receive an authenticated actor authorized to use search within the proper tenant. It does not authenticate sessions or decide readable order scope itself.

Do not call `Sort.by(request.field())` directly and treat successful library object construction as authorization. Similarly, length validation annotations are only part of input validation, not a replacement for the map and policy.

## 6. Integrating with the service without losing data scope

Illustrative service:

```java
@Transactional(readOnly = true)
public Page<OrderSummary> searchOwnOrders(
        OrderState state,
        int page,
        int size,
        List<SortTerm> requestedSort) {
    Actor actor = currentActor.requireActiveTenantActor();
    actor.requireCapability("ORDER_SEARCH_OWN");

    if (page < 0 || page > 1_000 || size < 1 || size > 100) {
        throw new InvalidPageRequestException();
    }

    Sort safeSort = sortResolver.resolve(requestedSort, actor);
    Pageable pageable = PageRequest.of(page, size, safeSort);
    return queries.findOwnedSummary(
        actor.tenantId(), actor.id(), state, pageable);
}
```

The repository needs semantically corresponding predicates:

```sql
WHERE o.tenant_id = :trusted_tenant_id
  AND o.owner_id = :trusted_actor_id
  AND o.deleted = false
  AND (:requested_state IS NULL OR o.state = :requested_state)
```

These values are bound appropriately to the query. Sorting is a structural choice resolved separately. If the API returns a total count, the count must apply the same permission predicates and business filters, not count the entire table.

`OrderSummary` is an appropriately authorized projection, not a full entity auto-serialized. Allowing sorting by `amount` does not automatically allow the API to return every other financial field.

In Spring Data JPA, sort properties must match reachable properties or aliases of the query. The documentation also describes `JpaSort.unsafe` for supporting expressions that bypass regular property checks. See [Spring Data JPA — Using Sort](https://docs.spring.io/spring-data/jpa/reference/jpa/query-methods.html#jpa.query-methods.sorting).

Do not pass unchecked input into `JpaSort.unsafe`. If an application needs a fixed developer-managed expression, give it a distinct API name and adapter with explicit permissions, cost review, and tests. The name “unsafe” does not prove every use is a bug, nor is it an access control mechanism.

The page/size limits in the example are illustrative choices. Do not fall back to unpaged when the resolver or parser reports an error, as an invalid sort request could inadvertently expand the volume of returned data.

## 7. Distinguishing JPA, SQL, and search engine adapters

### 7.1. Each backend has its own namespace

A public field can be mapped as follows:

| API | JPA | Native SQL | Search index |
| --- | --- | --- | --- |
| `createdAt` | `createdAt` | `o.created_at` | Appropriately mapped date field |
| `number` | `reference` | `o.reference_code` | Configured keyword/sort-key field |
| `amount` | `totalAmount` | `o.total_amount` | Numeric field per chosen currency semantics |

Backend names in the table are examples, not schema requirements. Do not take JPA properties directly and concatenate them into SQL, or let clients append index suffixes to discover sortable fields.

### 7.2. With native SQL, concatenate only selected constants

An adapter can use validated internal selections:

```java
String column = switch (validatedField) {
    case CREATED_AT -> "o.created_at";
    case NUMBER -> "o.reference_code";
    case AMOUNT -> "o.total_amount";
};
String direction = validatedDirection == Direction.ASC ? "ASC" : "DESC";
String sql = BASE_QUERY + " ORDER BY " + column + " " + direction + ", o.id ASC";
```

`validatedField` and `validatedDirection` here are internal enums after contract and permission checks. The snippet illustrates a single-term adapter; if multiple terms are supported, preserve the resolver's limits, order, and tie-breaker.

Concatenating fixed constants after mapping differs from concatenating arbitrary input strings. `WHERE` values, limits, and other data parameters must still be bound via the appropriate database API.

Do not attempt to fix issues merely by stripping semicolons or wrapping fields in quotes. A syntactically valid name can still be a sensitive property, and a valid expression can still be outside the contract.

### 7.3. Do not let clients arbitrarily choose relationships and functions

Inputs such as `customer.internalRiskScore`, `items.unitPrice`, or `length(number)` can produce completely different semantics from a scalar field on the order. A path or function supported by the ORM does not automatically become an authorized choice.

If the business genuinely needs sorting by an aggregate value such as “total approved amount”, publish a clearly named field or profile defining its calculation, data scope, version, and permissions. Do not expose an entire expression language just to satisfy one specific need.

## 8. Nulls, data types, and collation are part of the contract

### 8.1. Nulls must have preselected semantics

The three fields in the code example are assumed non-null in the result set. If `approvedAt` is added, decide whether unapproved orders come first or last and whether that fits the workflow.

PostgreSQL supports `NULLS FIRST`/`NULLS LAST`, and defaults change with sort direction. See [PostgreSQL — Sorting Rows](https://www.postgresql.org/docs/18/queries-order.html).

Do not accept arbitrary strings such as `DESC NULLS FIRST` in the direction field if the contract only permits `ASC`/`DESC`. Null placement should be controlled by the server-side field/profile definition or represented by a separate permitted option.

Spring Data documents null handling in `Sort.Order` as a hint that datastores may not honor. Therefore, calling `nullsLast()` is not sufficient proof that a specific SQL provider executes it properly. See [Spring Data Core — Sort.Order](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/domain/Sort.Order.html).

### 8.2. Strings, enums, and currencies do not automatically have business order

String order codes may be sorted lexicographically rather than naturally. `ORD-10` and `ORD-2` need an explicit definition if the product wants numeric comparison.

Alphabetical order of statuses does not necessarily match the sequence `DRAFT → PENDING_APPROVAL → APPROVED`. If state-machine ordering is needed, use a server-managed business mapping; do not treat enum names that happen to sort right today as a long-term contract.

Comparing total amounts across multiple currencies also needs clear meaning. You can restrict to the same currency, group by currency, or use a converted value with a specified source and timestamp. Simply adding `amount` to the map does not answer that question.

### 8.3. Case folding and locale require intentional configuration

If allowing case-insensitive name sorting or sorting under a specific locale, specify supported sort keys/collations. Do not let clients pass arbitrary `COLLATE` expressions or function names into the query.

Comparison rules affect ordering, indexes, and cursors. Public names can stay stable while implementations evolve, but semantic changes require appropriate versioning/transition behavior rather than silently changing what old tokens mean.

## 9. Preserving business order and contract-compliant pagination

### 9.1. Tie-breaker keys ensure uniqueness of order

If multiple orders share the same `createdAt`, the server appends `id ASC` for deterministic ordering. In the example, the default is:

```text
createdAt DESC, id ASC
```

The tie-breaker must not be accidentally lost when a client adds a second term. Nor does it create a snapshot: new records, modified sort keys, or permission changes between requests still must follow the endpoint's live/snapshot contract.

For cursors, bind the continuation marker to the entire normalized sort, per-key directions, relevant null/collation rules, and query scope. Two keys with differing directions need matching continuation conditions; do not mechanically apply a single `<` across all components.

### 9.2. Mandatory workflow sorts sit outside optional terms

If a queue specifies `priorityClass DESC` as mandatory, clients may only select secondary terms after that tier. Composition must make sense:

```text
mandatory key determined by workflow
→ authorized secondary terms
→ unique tie-breaker key
```

Do not let a client-supplied `Pageable` replace that entire structure. For FIFO workflows or mandatory deadlines, there may be no optional sort choices on the task-assignment path, even if reporting screens offer multiple views.

### 9.3. Permission to modify sort values is a separate issue

Allowlists protect key selection; they do not prevent users from editing a key's value to jump the queue. `priorityClass`, authoritative deadlines, or creation timestamps need properly controlled write paths.

Safe ordering also does not grant approval or state-transition permissions. When executing commands from a list, the server continues evaluating object permissions, separation of duties, versions, and current invariants.

## 10. Query cost, caching, and error handling

### 10.1. Control cost across actually supported combinations

Limiting the number of terms helps avoid overly broad structural queries, yet two individually allowed terms can still form an expensive combination. Evaluate indexes and query plans for common profiles/combinations, especially with tenant, owner, or state filters.

Additional limits can apply by endpoint type, data volume, page size, offset, execution time, and actor/tenant usage. Indexes aid performance; they do not replace authorization. If a query is slow, do not fall back to an unscoped `findAll()`.

### 10.2. Cache and cursor use normalized sort

Cache keys must distinguish sorts by exact term order and direction. `amount ASC, number DESC` differs from `number DESC, amount ASC`; do not sort terms alphabetically just to shorten a cache key string.

Include factors governing results such as actor/permission scope, tenant, filters, page/cursor, and relevant sort policy version. A cached response from an actor with financial permissions must not serve an actor who no longer has permission to sort or read that data.

Old cursors must be revalidated when policies or permissions change per system commitments. Existing tokens must not bypass the resolver/policy and restore a sort field the caller is no longer permitted to use.

### 10.3. Errors must be clear without exposing schema

In the example contract, nonexistent fields and unauthorized fields can both return public code `INVALID_SORT`, without leaking internal property names or ORM stack traces in the response. Authentication and functional authorization layers can still reject before sort checking.

If an API advertises available sort options, return only the list matching the operation and actor. Do not use errors to hint at all sensitive entity fields.

Do not silently drop invalid terms, flip directions, or return an unsorted page. Clients need to know their request was not executed to avoid stitching pages with mismatched semantics.

## 11. Testing allowlists and actual ordering

### 11.1. Resolver tests

Minimum test cases:

| Input | Illustrative contract expectation |
| --- | --- |
| Missing sort/null | `createdAt DESC, id ASC` |
| `number ASC` | Internal property `reference ASC`, then `id ASC` |
| Two valid fields | Preserves priority order, appends tie-breaker |
| `amount ASC` with both permissions | Resolved |
| `amount ASC` missing one permission | Rejected |
| `totalAmount` | Rejected as not a public name, even though property exists |
| `internalRiskScore` | Rejected, not auto-exposed from entity |
| `customer.internalRiskScore` | Rejects path outside allowlist |
| `length(number)` | Rejects unpublished expression |
| Direction other than `ASC`/`DESC` | Rejected |
| Duplicate field, even with different direction | Rejected |
| More than two terms | Rejected |
| Empty array or null term/field/direction | Rejected per corresponding rules |
| Different casing or lookalike characters | Rejected if not an exact public token match |

JUnit/AssertJ example for part of the resolver:

```java
@Test
void mapsPublicNameAndAddsTieBreaker() {
    Sort result = resolver.resolve(
        List.of(new SortTerm("number", "ASC")), basicActor);

    assertThat(result.toList())
        .extracting(Sort.Order::getProperty)
        .containsExactly("reference", "id");
    assertThat(result.toList())
        .extracting(Sort.Order::getDirection)
        .containsExactly(Sort.Direction.ASC, Sort.Direction.ASC);
}

@Test
void rejectsExistingButUnpublishedProperty() {
    assertThatThrownBy(() -> resolver.resolve(
        List.of(new SortTerm("totalAmount", "ASC")), financeActor))
        .isInstanceOf(InvalidSortException.class);
}
```

Test actors must have defined capabilities. Do not run all tests with an admin principal and consider field-level permission tests covered.

### 11.2. Integration tests with intentional data

Create fixtures containing multiple viewable orders, other users' orders in the same tenant, and orders in other tenants. Dates, order numbers, and amounts must differ enough to detect reversed directions; also include rows tied on primary keys to verify the tie-breaker.

Derive the expected order independently from fixture data. Do not call the resolver under test to compute expected order, because mapping bugs could appear in both expected and actual outputs.

Items to verify through the real query flow:

1. Sorting by each allowed field/direction yields the expected ID sequence.
2. Alias `number` actually targets the reference field, not mistaken for ID or another field.
3. Tenant, ownership, and status filters still apply across all sort choices.
4. Counts and metadata do not leak out-of-scope objects.
5. Consecutive pages on static fixtures have no duplicates/gaps and preserve full ordering.
6. Rejected fields are not forwarded to the query only to leak schema errors; verify at the appropriate adapter boundary.
7. If nullable fields/profiles are added, test null placement against the real database/provider.
8. Cache hits and cursors do not bypass the current actor's field permissions.

A positive control should demonstrate that a valid actor with a valid sort receives real data. Requests missing sessions, malformed JSON, or invalid CSRF in a CSRF-protected API may fail before the resolver, so they do not prove the allowlist works.

### 11.3. Verify no business side effects from read operations

After valid and invalid sort requests, observe committed data in a new transaction appropriate to the target: authoritative prices, states, approval decisions, reservations, and business outboxes must not change due to selecting read order.

Access logs or denial audits may be emitted by design. Do not confuse them with an applied business decision. For worker-backed systems, inspect enqueued commands and delayed side effects as well, not only immediate responses.

Test examples in this lesson are structural guides; they do not substitute for running integration tests on the specific application.

## 12. Maintaining the allowlist as the system evolves

Whenever adding a sort field/profile, specify:

```text
API name and ordering semantics
Permitted operations and actors
Fixed backend property/expression
Direction, null placement, locale, and tie-breaker
Supported term combinations and cost limits
Impact on projections, cache, cursors, and policy version
Fixtures and oracles for actual ordering
```

Do not auto-generate allowlists from schemas, entities, GraphQL models, or column lists of an admin screen. A new field appearing in storage should not automatically become a new client observability capability.

For exports, background jobs, or bulk APIs supporting sorting, apply the same resolution mechanism tailored to their operations. Securing the main endpoint is insufficient if a worker accepts legacy field strings and concatenates SQL directly.

Useful audit records include actor, tenant, operation, normalized sort, policy version, rejection code, and correlation ID as appropriate. Avoid logging stack traces containing schemas or full payloads with sensitive data in routine access logs.

## 13. Practical exercise

A system currently follows this flow:

```text
- Accepts field and direction as strings.
- Checks only that the field exists in Order via reflection.
- Calls JpaSort.unsafe(field + " " + direction).
- If the query errors, catches the exception and retries unsorted.
- API hides internalRiskScore in JSON but still permits sorting by it.
- Approval queue uses the full client-chosen sort in place of mandatory priority.
```

Redesign it:

1. Select allowed public names for the personal API and approval queue.
2. Map those names to backend queries with permission checks on each field and direction.
3. Explicitly define defaults, empty arrays, duplicate terms, invalid terms, and maximum count.
4. Preserve the queue's mandatory priority tier and append a unique tie-breaker key.
5. Design errors, caching, and cursors without losing sort semantics or current permissions.
6. Build fixtures catching existing-but-unpublished fields, hidden-field inference, reversed direction, and dropped tenant filtering.
7. Prove that changing sort affects only authorized ordering, without granting additional authority to edit prices, approve, or change states.

A proper sort field allowlist turns client choices into a small, named, explicitly authorized set of behaviors while keeping query structure and business invariants under server control.
