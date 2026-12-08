# Allowed sort fields — Restricting permitted sort fields

## 1. Sorting is a query capability, not just a UI choice

An API that lists payment requests may allow users to sort by creation time or amount. If the backend accepts raw property names, relationship paths, or expressions sent by the client, the query scope can become much broader than a button on a table.

Risks that may arise:

- Input becomes uncontrolled `ORDER BY` syntax.
- Users sort by sensitive fields even when those fields do not appear in the response.
- A property path causes the ORM to create joins or access relationships outside the contract.
- Unstable sorting causes pagination to duplicate or skip rows.
- An expensive computed sort increases the load of a frequently called query.
- Display order is used as execution order, allowing clients to alter business priority beyond their authority.

**Allowed sort fields** are a catalog of sorting capabilities recognized by the server, including public fields, directions, authorization conditions, data semantics, and controlled execution plans.

The goal is not only to strip dangerous characters. A syntactically valid field name may still be unauthorized or inappropriate for the business logic.

## 2. Distinguishing three types of names

| Name type | Example | Who manages it? |
| --- | --- | --- |
| Public sort name | `createdAt`, `amount` | API contract |
| Internal property or column | `p.created_at`, `p.amount_minor` | Server-side storage model and query |
| Sort plan | `CREATED_DESC_V1`, `AMOUNT_ASC_V1` | Server-controlled execution catalog |

Clients do not need to know column names to choose a valid capability. The server maps the public choice to a supported plan.

A new field in an entity or index should not automatically become a sort field on an old endpoint. In particular, do not expose all entity properties as the public list just to reduce configuration effort.

### 2.1. Read permission and sort permission are not always identical

A caller may be allowed to read a set of summaries without being allowed to use every field to sort that set. If data permissions vary by row, check whether sorting is permitted across the entire participating set.

For example, a user may view amounts in A1 but only see a restricted summary of a shared record in A2. A general finance role is not automatically sufficient to sort the entire set by A2's hidden amount.

## 3. What information does a sort catalog need?

```text
AllowedSortEntry = {
    public_field_or_sort_id,
    endpoint_and_action,
    allowed_directions,
    required_authority,
    scope_and_field_visibility_conditions,
    data_type_and_business_unit,
    null_order,
    collation_or_normalization_if_needed,
    tie_breaker,
    cursor_key_schema,
    execution_plan,
    cost_limits,
    contract_revision
}
```

Example for an endpoint that reads payment request summaries:

| Public choice | Illustrative condition | Execution |
| --- | --- | --- |
| `createdAt` | Authorized to read summaries within scope | Sort by creation time and tie-breaker ID |
| `amount` | Authorized to use amount for sorting across the result set, with a single specified currency | Sort by amount in minor units and ID |
| `internalRiskScore` | Not part of the example contract | Reject |
| `beneficiary.bankAccount` | Not part of the example contract | Reject |
| Arbitrary expressions or function names | Not part of the contract | Reject |

These conditions are policy choices for the example. A product may have different capabilities, but they must be explicitly defined and checked.

### 3.1. The allowed set depends on the endpoint

A field sortable in an audit report is not automatically sortable on a customer screen. Using the same entity does not mean two endpoints share the same permissions or query budget.

Nor is a tenant admin automatically granted every sensitive sort. Configuration or membership administration permissions differ from reading and inferring business data.

## 4. A SQL identifier is not a regular bound value

Unsafe example:

```java
String sql = baseQuery
        + " ORDER BY " + input.field()
        + " " + input.direction();
```

Preparing the statement after concatenating strings does not make the injected syntax safe.

Parameter markers are for values, not for directly substituting column names or sort direction keywords. OWASP recommends mapping these structural choices to a fixed set of application-managed values. [OWASP SQL Injection Prevention](https://cheatsheetseries.owasp.org/cheatsheets/SQL_Injection_Prevention_Cheat_Sheet.html#allow-list-input-validation)

Another incorrect approach:

```sql
ORDER BY :columnName
```

Binding a string in that position does not mean the database will select the column named by the string. It may be treated as a constant value or handled unexpectedly depending on the query and driver.

### 4.1. Regex does not replace an authorization catalog

A regex that only allows letters, digits, underscores, or dots may reject some malformed input while still accepting valid fields that the caller is not authorized to use.

For instance, `internalRiskScore` or `owner.privateStatus` may contain no unusual characters. The issue is that they are not granted capabilities, not merely string escaping.

### 4.2. Quoting identifiers does not grant authorization either

Wrapping a column name in syntactically valid quotes may solve a representation issue. It does not prove the column is published by the endpoint, non-sensitive, or appropriately budgeted.

You must map from a closed catalog, not merely sanitize any client-suggested name and insert it into the query.

## 5. Request contracts must have clear defaults and limits

Example API allowing only one primary sort field:

```json
{
  "filters": {
    "state": "APPROVED",
    "currency": "VND"
  },
  "sort": {
    "field": "createdAt",
    "direction": "desc"
  },
  "pageSize": 25,
  "cursor": null
}
```

Choices in the example:

- When `sort` is omitted: use server default `createdAt desc`.
- When `sort` is sent but `field` or `direction` is missing: return a contract error, do not guess a favorable branch.
- Accept only registered public names.
- Map `direction` separately from defined values.
- Do not accept raw SQL, function names, internal aliases, or free-form property paths.
- Bound `pageSize` independently.

Do not silently turn an unsupported field into the default sort if clients need to know their choice was not applied. If the product has a separate compatibility mechanism, document it clearly and do not widen permissions.

### 5.1. Multiple sorts require a different contract

If multiple fields are allowed, limit the count, supported combinations, duplicate fields, and conflicting directions. Do not accept an unbounded list and let the ORM expand arbitrary paths.

The order of sort terms is meaningful, so canonicalization must not reorder them as an unordered set.

### 5.2. Repeated parameters must not create two interpretations

If the same request contains multiple sort values where different layers might take the first or last value differently, handle it according to a clear schema. For endpoints accepting a single sort, reject ambiguous representations rather than validating one value and executing another.

## 6. Sort permissions can leak unreturned values

Suppose the response only contains record ID and name, without risk score. If the caller can sort ascending and descending by `internalRiskScore`, the ordering can reveal relative relationships between hidden values.

This problem exists even with zero SQL injection. It is data semantics that a sort capability allows inferring.

Decide explicitly:

- Is the field allowed for sorting for this actor and dataset?
- Is revealing relative ordering acceptable under policy?
- Should sort values be returned in metadata or cursors?
- Do related fields have row-level permission differences?

### 6.1. Do not assume all rankings are forbidden

A product may intentionally allow ranking by priority level without returning the raw formula or score. In that case, the disclosed order is part of the contract and must be authorized accordingly.

What to avoid is an internal field unintentionally becoming a ranking channel just because the framework accepts arbitrary property names.

### 6.2. Result sets with uneven field permissions

You can reject a sort across the entire query when you cannot guarantee the field is permitted for every participating object, or design a mode that narrows the result set with a clear name and meaning.

Do not silently drop rows that are hard to authorize for sorting while still describing the result as the full set of records the caller is allowed to search.

## 7. Sorting must still follow the authorized scope

A logical flow to preserve:

```text
tenant and permission predicates
  → business filters
  → granted sort plan
  → compatible continuation condition
  → page limit
  → allowed projection
```

This expresses query semantics, not a requirement that the database execute each step in a fixed physical order.

A valid sort must not drop the tenant, join another resource out of scope, or compute ordering from unauthorized data unless policy permits it.

### 7.1. Permissions on relationships used for sorting

If sorting by a supplier attribute, verify that the join relationship, tenant, and key data all match the contract. A property path is not a relationship access permission.

A denormalized field or another public representation may be needed instead of directly exposing internal entity structure. Copied data still retains its security requirements.

### 7.2. Do not compute ordering over a broad set and filter superficially afterward

If an engine computes rankings or metadata over out-of-scope data, accurately assess the disclosure of that information. Simply dropping forbidden IDs from the final response does not automatically prevent all inference through order, scores, or counts.

For simple APIs, querying over the authorized set and sorting by public fields is usually easier to explain and test.

## 8. Ordering must be deterministic enough for pagination

Many records may share the same `created_at` or amount. Sorting only by a non-unique value easily leaves pages without a clear continuation position.

Example:

```sql
ORDER BY p.created_at DESC, p.id DESC
```

The ID acts as a tie-breaker within the query's tenant. PostgreSQL notes that `LIMIT` requires a deterministic ordering if predictable subsets are desired. [PostgreSQL: LIMIT and OFFSET](https://www.postgresql.org/docs/current/queries-limit.html)

### 8.1. Direction applies per term

Do not assume the direction of the final field applies to all preceding fields. With multiple terms, specify each direction according to the plan. PostgreSQL also defines ordering and null handling per sort expression. [PostgreSQL: Sorting Rows](https://www.postgresql.org/docs/current/queries-order.html)

### 8.2. Nulls must be designed

If sorting by nullable `dueAt` is enabled, define whether nulls come first or last and how position is represented.

A tuple comparison containing null does not automatically yield continuation results matching the desired order. A null-group flag and explicit comparison branches may be needed; do not replace null with an arbitrary sentinel without checking collisions and semantics.

### 8.3. Strings and collation

Sorting by name may depend on collation or normalization rules. If clients can choose a locale, it must be a bounded choice mapped to a controlled plan.

Do not accept an arbitrary `COLLATE` string or assume the default Java comparator always produces the same order as the database.

## 9. Java example: closed sort plan catalog

The following example supports one primary field, two directions, and non-null columns. ID is the tie-breaker key. Money sorts are only used when policy allows and the query has a single specified currency.

```java
public enum PaymentSortPlan {
    CREATED_ASC_V1(
            "created-asc-v1",
            "p.created_at ASC, p.id ASC",
            CursorKeyKind.CREATED_AT_AND_ID),
    CREATED_DESC_V1(
            "created-desc-v1",
            "p.created_at DESC, p.id DESC",
            CursorKeyKind.CREATED_AT_AND_ID),
    AMOUNT_ASC_V1(
            "amount-asc-v1",
            "p.amount_minor ASC, p.id ASC",
            CursorKeyKind.AMOUNT_MINOR_AND_ID),
    AMOUNT_DESC_V1(
            "amount-desc-v1",
            "p.amount_minor DESC, p.id DESC",
            CursorKeyKind.AMOUNT_MINOR_AND_ID);

    private final String cursorSortId;
    private final String orderBySql;
    private final CursorKeyKind keyKind;

    PaymentSortPlan(
            String cursorSortId,
            String orderBySql,
            CursorKeyKind keyKind) {
        this.cursorSortId = cursorSortId;
        this.orderBySql = orderBySql;
        this.keyKind = keyKind;
    }

    public String cursorSortId() { return cursorSortId; }
    public String orderBySql() { return orderBySql; }
    public CursorKeyKind keyKind() { return keyKind; }
}
```

Referenced enums and types need to be defined in the project. These SQL fragments are internal constants, not strings deserialized into the enum from JSON.

Taking values from a fixed server-chosen set differs from directly concatenating `input.field()` or `input.direction()`. However, the catalog still needs review for authorization, cost, and correctness, not only syntactic safety.

### 9.1. Resolver checks both contract and authorization

```java
public final class PaymentSortResolver {
    private final PaymentSortPolicy policy;

    public PaymentSortResolver(PaymentSortPolicy policy) {
        this.policy = policy;
    }

    public PaymentSortPlan resolve(
            VerifiedActor actor,
            CurrentSearchScope scope,
            CanonicalPaymentFilters filters,
            SortInput input) {

        if (input == null) {
            policy.requireCreatedSortAllowed(actor, scope);
            return PaymentSortPlan.CREATED_DESC_V1;
        }
        input.requireCompleteAndWithinBounds();

        SortDirection direction = switch (input.direction()) {
            case "asc" -> SortDirection.ASC;
            case "desc" -> SortDirection.DESC;
            default -> throw new UnsupportedSortException();
        };

        return switch (input.field()) {
            case "createdAt" -> {
                policy.requireCreatedSortAllowed(actor, scope);
                yield direction == SortDirection.ASC
                        ? PaymentSortPlan.CREATED_ASC_V1
                        : PaymentSortPlan.CREATED_DESC_V1;
            }
            case "amount" -> {
                policy.requireAmountSortAllowedForWholeScope(actor, scope);
                filters.requireExactlyOneCurrency();
                yield direction == SortDirection.ASC
                        ? PaymentSortPlan.AMOUNT_ASC_V1
                        : PaymentSortPlan.AMOUNT_DESC_V1;
            }
            default -> throw new UnsupportedSortException();
        };
    }
}
```

Types and policy are components to implement; the code illustrates the design, not a standalone runnable endpoint. `requireCompleteAndWithinBounds()` must handle nulls, length, and representation per contract before switching.

`CurrentSearchScope` must come from a trusted authorization path, not from the request body. The amount policy must evaluate the actual object set and field-level permissions of the actor, not just a boolean read from the client.

### 9.2. The default is also a policy-governed plan

Do not skip checks simply because the caller omitted `sort`. The default plan must have semantics, cost, and authorization conditions appropriate for the endpoint.

The example matches names and directions strictly. An API may support aliases or other normalization, but only after explicit definition; do not expose internal property paths as a fallback.

## 10. Integrating the plan into the query without accepting client syntax

A repository can build the SQL query from server-owned components:

```java
String sql = AUTHORIZED_QUERY_FOR_VALIDATED_FILTERS
        + " ORDER BY " + validatedSort.orderBySql()
        + " LIMIT :fetchCount";

return jdbc.query(sql, trustedBindings, summaryRowMapper);
```

This is an illustrative snippet. The referenced query constant or compiler must preserve authorization predicates, and `trustedBindings` holds validated, properly typed bound values. The word “trusted” in a variable name does not create a guarantee by itself.

Example query for a unit scope, one state, and one selected currency:

```sql
SELECT p.id,
       p.created_at,
       p.display_reference,
       p.amount_minor,
       p.currency,
       p.state
FROM payment_request p
WHERE p.tenant_id = :verifiedTenantId
  AND p.org_unit_id = ANY(:authorizedUnitIds)
  AND p.state = :validatedRequestedState
  AND p.currency = :validatedCurrency
ORDER BY p.created_at DESC, p.id DESC
LIMIT :fetchCount;
```

The `:` markers are bind parameters of the data-access layer, including ID arrays via mechanisms supported by the driver or library. This is only one concrete scope and filter model, not a replacement for full ownership or delegation policies of another system.

If filters are optional, select fixed query fragments or use a controlled structured compiler. Do not take a raw predicate or sort expression from input to substitute for them.

### 10.1. ORMs also need a public field catalog

An ORM API may generate statements safe from certain injection classes while still letting callers access unpublished properties or relationships.

Do not treat calling `sortBy(propertyName)` as authorization. A resolver is needed to map public fields to allowed properties and enforce permissions, scope, and cost at the application layer.

### 10.2. Stored queries or read models do not automatically eliminate risk

If a stored procedure or query engine still builds dynamic syntax internally from string input, the issue remains at that layer. The contract must reach where the query is actually executed.

## 11. Sort and cursor must describe the same ordering

For `created_at DESC, id DESC`, the next page uses a compatible position predicate:

```sql
AND (p.created_at, p.id) < (:lastCreatedAt, :lastId)
```

For ascending order on the same two non-null columns, the corresponding continuation operator must change. Do not reuse a single position schema or predicate for every sort.

Cursors must be bound to the sort plan ID, direction, query, and scope per contract. Clients must not keep an amount cursor and switch the request to `createdAt` so the server reinterprets the key values.

### 11.1. Mixed-direction keys require dedicated logic

If extending the catalog to support:

```text
amount_minor DESC, created_at ASC, id ASC
```

then a next-page condition for non-null columns can be written in the form:

```sql
AND (
       p.amount_minor < :lastAmount
    OR (p.amount_minor = :lastAmount
        AND p.created_at > :lastCreatedAt)
    OR (p.amount_minor = :lastAmount
        AND p.created_at = :lastCreatedAt
        AND p.id > :lastId)
)
```

This `OR` group must still sit inside mandatory tenant, permission, and filter predicates. Do not open a comparison branch that drops scope for later clauses.

This is an extension example, not a plan present in the enum above. Each new combination needs an appropriate position schema and tests.

### 11.2. Sort permissions can change between pages

The caller may still be allowed to read the list but no longer allowed to use the `amount` field. An old cursor does not preserve that capability for the rest of a session.

Re-check permissions and necessary revisions. If restarting is required, respond clearly; do not silently switch to the default sort and apply the old position to the new ordering.

### 11.3. Do not round keys through the client

Timestamps, integer monetary amounts, and IDs must retain the exact representation the server uses for comparison. Do not pass monetary amounts or high-precision timestamps through a lossy numeric type and use them as cursor keys.

## 12. Sorting by amount requires matching business units

`amount_minor` in VND and another currency do not automatically share the same economic meaning. Sorting raw integers together may be machine-correct but wrong relative to the “ascending value” label the product publishes.

The example chooses to require a single currency when sorting by amount. Another design might use a server-computed converted value, but must specify the exchange-rate source, timestamp, rounding method, and permission to use that result.

Do not take exchange rates or a `normalizedAmount` field from the client to determine authoritative ordering.

### 12.1. Derived fields must have stable semantics

If sorting by priority status, due urgency, or composite score, identify the formula or version tied to the contract.

A formula change can make old cursors no longer interpretable accurately. Plan revisions or restarting the traversal per policy may be required.

### 12.2. Mutable sort keys do not create a snapshot

Amounts, statuses, or due dates may change between pages. An integrity-protected cursor and deterministic ordering do not automatically make the dataset immutable.

The API should declare `LIVE` or an appropriate read view when fixed results are needed. Do not promise zero duplicates or omissions across all updates if the design does not provide that guarantee.

## 13. Cost limits and query expansion surface

A sort that is valid by authorization can still be very expensive. For example, sorting by a computation, a multi-row relationship, or an aggregate result can differ greatly from sorting by a column optimized for common scopes.

Evaluate:

- The query pattern and joins produced by the plan.
- The number of terms and supported combinations.
- Page size, offset depth, or continuation method.
- Data volume by actual tenant and scope.
- Timeout, concurrency, and cost limits per policy.
- Appropriate indexes or read models if needed.

Do not assume read-only queries cannot cause operational impact. A small request can still trigger a large sort if inputs are left too permissive.

### 13.1. Field limits are not only blocking function names

A pure-character property path can generate an expensive join. A precomputed field in a read model may be cheaper than a simple-looking field name that requires calculation across multiple tables.

The catalog needs to know execution behavior and budget, not just public names.

### 13.2. Do not widen scope to make a query faster

Do not drop permission predicates or use cached results of a broader set just because sorting within a narrow scope is hard to optimize. Optimize a query that preserves exact semantics or make an intentional contract change.

An unsupported plan should not fall back to a global query or an unchecked expression.

## 14. Display order differs from execution priority

Being allowed to change how a list is viewed does not grant authority to alter schedulers, transfer priority, or shared quota consumption order.

Faulty example:

```text
Client chooses to sort by a self-declared field.
Server takes the first page and executes those records first by default.
Display order becomes priority access to a scarce resource.
```

If a product intentionally lets authorized users choose processing order, that is a business capability requiring its own rules. It still must not bypass per-record action, amount, or approval checks.

### 14.1. “Process top rows” must identify the actual set

A batch from search results must record which IDs or query snapshot were selected, along with necessary versions. Do not allow an arbitrary sort to change the accepted set after the user has confirmed a different list.

Workers must not treat `sort` in a payload as `priority` or a queue-skipping signal without an explicit contract granting that authority.

### 14.2. Read permission does not become action permission

Even when all rows are searched, filtered, and sorted under proper read permissions, the approve, cancel, refund, or execute step must still enforce its own authorization and invariants.

Idempotency of those actions must not be replaced by whether a cursor previously traversed a row.

## 15. Errors, caching, and change management

### 15.1. Classify errors without exposing internal structure

Codes such as `SORT_NOT_AVAILABLE` or contract-specific codes can be used. Do not return full column names, entity properties, or SQL statements to explain an unsupported choice.

Invalid input, missing field permission, cursor-sort mismatch, and query failure are distinct causes that need internal observability. Do not turn every database error into “invalid field” and mask a system fault.

### 15.2. Caching must match sort and scope

Response caches cannot key only on keywords and page size. They need the sort plan, query, tenant, principal or scope, and revisions on which permissions and semantics depend.

If a field permission is revoked, stale tokens or caches do not automatically know. Reuse mechanisms must satisfy the system's revocation bounds.

### 15.3. Adding a sort field exposes a new API capability

Each new plan must be reviewed for information inference, scope permissions, data type, nulls, collation, cost, cursor, and export or batch paths that reuse it.

Do not automatically enable sorting for a new field just because the ORM accepts it or the database gained an index. Execution feasibility and published authority are two separate decisions.

Audit logs or metrics can record sort plan ID, action, scope revision, term count, page size, and reason code. Sensitive data or uncontrolled raw expressions do not need to be logged to achieve this.

## 16. Testing the catalog and queries

### 16.1. Positive controls and out-of-contract inputs

Prepare an actor with read permissions, a non-empty scope, and valid filters. Prove an allowed sort returns the expected order before testing rejected inputs.

| Case | Outcome to prove |
| --- | --- |
| No sort provided | Uses the exact granted default plan |
| Valid public field and supported direction | Selects the right plan |
| Internal column name instead of public field | Does not silently expose extra out-of-contract aliases |
| Syntactically valid but protected field name | Not accepted merely because regex passes |
| Expression or function name | Not injected into structured query |
| Direction outside allowed set | Rejected, raw string not concatenated |
| Missing field or direction inside submitted object | No ambiguous out-of-contract default used |
| Conflicting duplicate parameters or too many terms | Explicit behavior, does not validate one value and use another |

Do not use an actor blocked at authentication to conclude the sort resolver is safe. Those layers need separate tests.

### 16.2. Field and tenant permissions

1. Caller can read summaries but cannot sort by amount.
2. Caller has amount permission in part of the scope but not the entire set.
3. Caller holds an amount cursor after field permission is revoked.
4. Sorting via a relationship belonging to another tenant or an unauthorized field.
5. Every allowed sort still returns no rows outside scope.
6. Local admin permission does not automatically unlock internal platform fields.

Inspect returned data, metadata, and cursors, not just the selected plan name.

### 16.3. Ordering and completeness on a fixed dataset

Create multiple rows with the same timestamp, same amount, and different IDs. Traverse all pages for each allowed plan and verify:

```text
order matches the plan
no out-of-contract duplicate rows
no permitted rows skipped
union of all pages equals the authorized matching set
```

Changing sort can legitimately change the contents of the first page, so do not require page one to contain the same IDs across all plans. On a fixed dataset with identical filters and permissions, the complete set after full traversal is the right comparison target.

For strings or data types with custom comparators, expected results must follow the published contract rather than assuming Java string order and claiming the database is wrong.

### 16.4. Nulls, currency, and cursors

- Nullable fields appear in the chosen group and position.
- Rows at the null boundary are neither skipped nor duplicated.
- Amount sort enforces the plan's currency condition.
- No precision loss occurs when serializing positions.
- Cursors from another plan are handled explicitly without silently changing sort.
- Multi-direction plans, if supported, have correct per-term continuation predicates.
- Data or permission changes between pages follow the `LIVE` or snapshot contract.

### 16.5. Entry points and model changes

Check which web endpoints, exports, reports, and workers can consume the same sort input. One path using an allowlist does not protect another path passing properties directly to the ORM.

When adding an entity field or index, verify it does not automatically become sortable on legacy APIs. Guarantees on queries, data types, cursors, and execution plans must be tested at the appropriate layer; a mocked repository returning a pre-sorted list does not prove database queries are protected.

## 17. Design mistakes to avoid

| Practice | Why it is problematic | Alternative |
| --- | --- | --- |
| Concatenating client field and direction into SQL | Input becomes query syntax | Fixed plan catalog and bound values |
| Using `ORDER BY ?` as a dynamic column name | Lacks intended column-selection semantics | Map public choice to controlled expression |
| Treating regex match as authorized | Syntactically valid fields can still be sensitive | Catalog scoped by endpoint, action, and scope |
| Allowing free sorting whenever field is unreturned | Ordering can leak relative information | Explicit permission to use field for sorting |
| Applying amount role from one unit to entire set | Combines field permission with broader scope | Check over actual participating object set |
| Assuming ORM property handling is enough | Can open out-of-contract joins or queries | Resolver before the data-access layer |
| Sharing one cursor predicate across all sorts | Wrong direction or key type risks dropping rows | Compatible plan ID and position schema |
| Sorting without a tie-breaker | Pagination lacks deterministic order | Unique secondary key within scope |
| Leaving nulls or collation to undocumented defaults | Layers may interpret positions differently | Explicit semantics and dedicated tests |
| Sorting amounts across units as equivalent | Machine compares numbers, product misstates meaning | Single currency or authoritative converted value |
| Display sort implicitly dictating execution priority | Exposes a different business capability | Separate policy and command for processing order |
| New fields automatically exposed via entity | Schema change becomes a new capability | Closed catalog and change review |

## 18. Design exercise

Design a sort catalog for a multi-tenant payment request list. Default sorts by creation time, selectable ascending or descending; sorting by amount is open only to scopes with sufficient permissions and a specified currency.

Describe:

1. Which internal plans do public fields map to?
2. Why are column-name binding or regex alone insufficient?
3. How is amount sort permission checked when the scope spans multiple permission sources?
4. How are nulls, tie-breakers, collation, and precision defined?
5. How do cursors bind the plan, direction, and position schema?
6. What cost and term-count limits apply based on actual queries?
7. What prevents display sorting from becoming processing priority or bypassing action checks?
8. Which tests prove internal fields, property paths, and old cursors do not expose extra data or corrupt the result set?

A sound design controls both the syntax and semantics of the sort choice, preserves data scope, and prevents a presentation option from silently becoming broader query or business-control authority.
