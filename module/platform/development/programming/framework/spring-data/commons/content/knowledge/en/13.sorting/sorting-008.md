# Controlling Sort Field Names from External Input

An API accepting `sort=created,desc` lets callers participate in deciding query structure. The string `created` is not a business value compared against a property; it selects which data is used to determine ordering.

Therefore, you should not take an arbitrary name from HTTP, user-managed configuration, or an external message and pass it straight into `Sort.by`. The application needs to publish supported choices, map them to appropriate properties, and validate the request before calling the repository.

In the **Sorting** chapter of the `SPRING_DATA_COMMONS` module, this lesson builds such a policy. The `Sort`, `Sort.Order`, and `Sort.Direction` abstractions express the validated request; translating them into a query remains the store module's responsibility.

## 1. Why do field names need dedicated control?

Consider this snippet:

```java
Sort sort = Sort.by(direction, externalField);
```

Successfully creating `Sort` does not prove that:

- The property exists and is recognized by the current query.
- The endpoint allows sorting by that property.
- The module supports the corresponding path or expression.
- The resulting order fits pagination and expected query costs.

A property that genuinely exists on an entity may still not belong to the public contract. For example, a product listing API may only allow name, price, and creation timestamp; properties like `internalCost`, `tenantId`, or a path through `supplier` do not automatically become valid choices just because metadata recognizes them.

### 1.1. Do not equate every unchecked Sort with SQL injection

Many Spring Data query paths have property resolution mechanisms that reject invalid strings. You cannot conclude every external name passed to `Sort.by` immediately executes arbitrary SQL.

However, framework validation does not replace application policy. Native queries, APIs accepting expressions, or manual string concatenation have different contracts. An allowlist policy controls public capabilities and reduces dependence on the internals of any single query path.

### 1.2. Binding values is not the same as binding property names

Bind parameters are suited for passing a value like a price or product code into a predicate. They are not a general mechanism for turning a string into a column name in `ORDER BY`.

For example, `ORDER BY :field` in a query does not automatically mean "sort by the column named by field's value." Depending on the language and provider, it may be invalid or interpreted as a value expression rather than the intended property reference.

The application must select properties from a known set and let the appropriate query API interpret that property. Do not manually concatenate external names into SQL to work around this difference.

## 2. Designing a small, clear input contract

Suppose the product listing uses the model:

```text
Product
  id: Long
  displayName: String
  price: BigDecimal
  createdAt: Instant
  tenantId: Long
  internalCost: BigDecimal
```

The endpoint exposes only three keys:

| Public key | Internal property | Notes |
| --- | --- | --- |
| `name` | `displayName` | Sort by display name |
| `price` | `price` | Sort by price |
| `created` | `createdAt` | Sort by creation timestamp |

Public names do not have to match entity names. As a result, renaming `displayName` in the implementation does not force clients to change the `name` key.

### 2.1. Example grammar

Each value of the `sort` parameter contains strictly one key and one direction:

```text
sort=<key>,<direction>
```

Multiple criteria are passed as multiple values, preserving order of appearance:

```text
?sort=created,desc&sort=name,asc
```

**This is a custom grammar of the illustrative application.** It does not describe the full syntax accepted by Spring Data Web's standard `Sort` or `Pageable` resolvers.

### 2.2. Chosen policy

| Case | Example rule |
| --- | --- |
| No sort parameter | `createdAt DESC`, then `id ASC` |
| Number of caller-sent criteria | Maximum 3 |
| Each expression | Maximum 64 characters before trimming |
| Public key | Case-sensitive; accept only exact keys from the table |
| Direction | Only ASC or DESC, case-insensitive |
| Missing direction or extra components | Report error |
| Same property appearing multiple times | Report error |
| Final secondary criterion | Server appends `id ASC` |

`id` is a server-added criterion, not a public key in this example. Up to three caller criteria plus the secondary criterion produce at most four `Order` instances.

Other policies can also be valid, provided they are documented and enforced consistently. Do not silently replace an invalid key with the default, because callers may believe their request was applied.

## 3. Separating syntax checks, field authorization, and Sort creation

```mermaid
flowchart TD
    A["Sort values decoded by transport layer"] --> B["Enforce count and length limits"]
    B --> C["Split key and direction per grammar"]
    C --> D["Map key through endpoint allowlist"]
    D --> E["Validate direction and duplicate properties"]
    E --> F["Preserve caller priority order"]
    F --> G["Append server-defined tie-breaker"]
    G --> H["Build Sort and pass to repository or Pageable"]
    B --> X["Structured input error"]
    C --> X
    D --> X
    E --> X
```

Three types of checks play distinct roles:

| Check type | Example |
| --- | --- |
| Syntax | Are there strictly two parts `key,direction`? |
| Policy | Is the key `price` in the endpoint's allowed selection set? |
| Store/query compatibility | Is property `price` sortable in this query? |

A character-restricting regex does not replace an allowlist. A letters-only string like `internalCost` can still be forbidden by the public contract.

Conversely, checking property existence via reflection or metadata only addresses part of compatibility; it does not prove the application intends to expose that property to callers.

## 4. A complete policy implementation

The Java snippet below uses APIs available in Java 17 and core Commons types. It handles only the sorting policy, without depending on SQL or store-specific annotations.

```java
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

import org.springframework.data.domain.Sort;
import org.springframework.data.domain.Sort.Direction;
import org.springframework.data.domain.Sort.Order;

public final class ProductSortPolicy {

    private static final int MAX_CRITERIA = 3;
    private static final int MAX_EXPRESSION_LENGTH = 64;

    private static final Map<String, String> PROPERTIES = Map.of(
        "name", "displayName",
        "price", "price",
        "created", "createdAt"
    );

    private ProductSortPolicy() {
    }

    public static Sort resolve(List<String> rawValues) {
        if (rawValues == null || rawValues.isEmpty()) {
            return defaultSort();
        }

        if (rawValues.size() > MAX_CRITERIA) {
            throw new InvalidSortException(
                "At most 3 sort criteria are allowed"
            );
        }

        List<Order> orders = new ArrayList<>(rawValues.size() + 1);
        Set<String> seenProperties = new HashSet<>();

        for (int index = 0; index < rawValues.size(); index++) {
            String raw = rawValues.get(index);

            if (raw == null || raw.isBlank()) {
                throw invalid(index, "Criterion must not be blank");
            }

            if (raw.length() > MAX_EXPRESSION_LENGTH) {
                throw invalid(index, "Criterion exceeds length limit");
            }

            String[] parts = raw.split(",", -1);
            if (parts.length != 2) {
                throw invalid(index, "Expected exact format key,direction");
            }

            String key = parts[0].trim();
            String directionText = parts[1].trim();

            String property = PROPERTIES.get(key);
            if (property == null) {
                throw invalid(index, "Unsupported sort key");
            }

            Direction direction;
            if ("asc".equalsIgnoreCase(directionText)) {
                direction = Direction.ASC;
            } else if ("desc".equalsIgnoreCase(directionText)) {
                direction = Direction.DESC;
            } else {
                throw invalid(index, "Direction must be ASC or DESC");
            }

            if (!seenProperties.add(property)) {
                throw invalid(index, "Duplicate sort property");
            }

            orders.add(new Order(direction, property));
        }

        orders.add(Order.asc("id"));
        return Sort.by(orders);
    }

    private static Sort defaultSort() {
        return Sort.by(
            Order.desc("createdAt"),
            Order.asc("id")
        );
    }

    private static InvalidSortException invalid(int index, String detail) {
        return new InvalidSortException(
            "Criterion " + (index + 1) + ": " + detail
        );
    }

    public static final class InvalidSortException
            extends IllegalArgumentException {

        public InvalidSortException(String message) {
            super(message);
        }
    }
}
```

### 4.1. Intentional choices in the code

- `split(",", -1)` preserves trailing empty segments so `name,` is rejected rather than losing the missing-direction indicator.
- Leading and trailing whitespace on components is trimmed; key names must still match the allowlist strictly.
- `HashSet` detects duplicates; `List<Order>` is what preserves priority. Do not rely on set/map iteration order for result ordering.
- Duplicate checking runs on the mapped property. If two aliases later point to the same property, they still will not produce duplicate criteria.
- Error messages use criterion index and error category; there is no need to echo the raw external expression back into the message.
- The Order list is constructed locally and not exposed for callers to mutate further; the function returns the final configuration.

The policy treats null or an empty list as the case where the caller provided no choice. A null element inside a non-empty list of criteria is an error. That distinction belongs to this function's own contract, not a default rule for every repository parameter.

## 5. Valid and invalid examples

| Input passed to `resolve` | Result |
| --- | --- |
| Null list or empty list | `createdAt DESC`, `id ASC` |
| `["name,asc"]` | `displayName ASC`, `id ASC` |
| `["created,DESC", "price,asc"]` | `createdAt DESC`, `price ASC`, `id ASC` |
| `[" name , dEsC "]` | `displayName DESC`, `id ASC` |
| `["NAME,asc"]` | Key error: grammar chose case-sensitive keys |
| `["internalCost,asc"]` | Key error, even though property exists on entity |
| `["id,desc"]` | Key error: ID is not exposed to callers |
| `["supplier.email,asc"]` | Key error: do not automatically open arbitrary nested paths |
| `["length(displayName),desc"]` | Key error: do not accept arbitrary expressions |
| `["name"]` | Syntax error due to missing direction component |
| `["name,"]` | Empty direction error |
| `["name,up"]` | Direction outside ASC/DESC error |
| `["name,asc,ignorecase"]` | Syntax error due to extra component |
| `["name,asc", "name,desc"]` | Duplicate property error |
| Any four criteria | Exceeded criterion limit error |

Default rules only apply when no sort request is present. A request that is present yet invalid must be handled as invalid input, not silently treated as "no request."

The order of valid criteria is preserved. `created,desc` then `price,asc` has a different meaning from `price,asc` then `created,desc`.

## 6. Connecting to the HTTP layer without unintentionally changing the grammar

Example of a Spring MVC controller snippet:

```java
import java.util.List;

import org.springframework.data.domain.Sort;
import org.springframework.util.MultiValueMap;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;

@GetMapping("/products")
public List<ProductSummary> list(
    @RequestParam MultiValueMap<String, String> query
) {
    Sort approvedSort = ProductSortPolicy.resolve(query.get("sort"));
    return productService.listForCurrentTenant(approvedSort);
}
```

`ProductSummary` and `productService` are application DTO/dependencies. This snippet illustrates where the policy sits in the call path, not a complete controller and service.

With `@RequestParam MultiValueMap` without specifying a name, the application can retrieve the list of values for the `sort` key after the HTTP layer decodes parameters. Preserve the order of those values per the contract the endpoint accepts.

### 6.1. Verify the binding step too

Do not assume every `List<String>` declaration on a controller preserves individual comma-containing values intact. Framework conversion mechanisms may split on commas when converting strings to collections.

If the grammar requires each repeated parameter to be one `key,direction` expression, verify the path from an actual request to the list passed to the policy:

```text
sort=name,asc&sort=created,desc
             ↓
["name,asc", "created,desc"]
```

That is why testing `resolve` with a hand-built list is not enough to confirm the HTTP layer supplies the expected structure.

The policy does not URL-decode a second time. Re-decoding across multiple layers can cause a string to be interpreted differently from the value recognized at the HTTP boundary.

### 6.2. Do not treat a framework-resolved Sort as automatically approved

A standard resolver can construct a `Sort` or `Pageable` from a request. That confirms the framework parsed input according to the resolver's grammar, not that the endpoint permits every property in the result.

If you choose to use that resolver, still apply a policy step to the received `Order` instances:

1. Check criterion count.
2. Map public names to permitted properties.
3. Check duplicates and preserve priority order.
4. Keep only options published by the endpoint.
5. Rebuild the final Sort and append the secondary criterion per policy.

Checking only `getProperty()` and passing all external `Order` instances straight through can accidentally retain hints or options the endpoint did not intend. The `Sort` type carries no built-in provenance indicating it already passed through application policy.

## 7. Placing the validated Sort into Pageable

After processing sort:

```java
Sort approvedSort = ProductSortPolicy.resolve(rawSortValues);

Pageable pageable = PageRequest.of(
    page,
    size,
    approvedSort
);

Page<Product> result = productRepository.findByTenantId(
    tenantId,
    pageable
);
```

This snippet uses `Page`, `PageRequest`, and `Pageable` in `org.springframework.data.domain`. It assumes `page` and `size` have already been validated against endpoint limits, `tenantId` comes from an authorized context, and the module supports the corresponding query.

An illustrative synchronous repository:

```java
interface ProductRepository extends Repository<Product, Long> {

    Page<Product> findByTenantId(Long tenantId, Pageable pageable);
}
```

The declaration uses `org.springframework.data.repository.Repository`. Domain and store mapping are configured separately; the example does not assert every module supports `Page` and this query path identically.

### 7.1. Sort inside Pageable must still go through the policy

Do not validate a separate sort parameter and then reuse the caller-built `Pageable` directly, because the Sort actually received by the repository could still be a different configuration.

The object passed down to the repository must contain the exact final approved configuration. For query methods accepting `Pageable`, put Sort inside Pageable rather than adding a second Sort parameter for the same role.

### 7.2. Scope policies to the use case

A product listing endpoint, an aggregate report, and an admin screen may support different keys. A single allowlist covering the entire entity easily exposes more capabilities than each use case truly needs.

If there are multiple entry points to the same capability, place validation in a layer shared by those entry points, or keep each adapter's responsibilities clear. A policy called only from one controller does not protect an import pipeline or message handler that goes straight to the repository.

## 8. Nested properties, expressions, and custom options

### 8.1. Only add nested paths when designed as an intended capability

If an endpoint needs a public key `supplierName`, the application can consider a mapping such as:

```text
supplierName -> supplier.displayName
```

Before adding it, verify whether the query and store support that path, whether the association can be missing/null, and whether traversing the association alters row count or query cost.

Do not accept arbitrary dotted strings using regex alone. A syntactically valid path can still exceed the data scope the endpoint intends to expose or fail with the current query.

### 8.2. Do not open expression mechanisms to arbitrary keys

Some store-specific APIs allow sorting by expressions. For example, JPA provides mechanisms like `JpaSort.unsafe` to express cases outside normal property-path validation.

That is not a reason to feed unvalidated external strings into such mechanisms. If there is a public key like `nameLength`, the application must map it to an application-defined expression and use the module's proper API.

The same public key may need different implementations across entity queries, projection queries, and grouped queries. A stable key name does not mean the internal property/expression string works unchanged on every store.

### 8.3. Case sensitivity and null placement are part of the contract

The example grammar does not accept components like `ignorecase` or `nullsLast`. Those options can be set per key by the server when supported by the store.

If you want to expose them to callers, design additional grammar, allowed value sets, and compatibility rules; do not simply read a string and turn it into an arbitrary hint.

`Order.ignoreCase()` and null placement still depend on store capability, query type, and collation. Allowlisting a field name does not automatically make those hints effective.

## 9. Controlling field names does not replace data filtering or cost limits

### 9.1. Sort does not determine which records are visible

An allowlist answers: "Which properties may the caller choose for ordering?" It does not answer: "Which records may the caller see?"

In the multi-tenant example, the tenant predicate must be in the query path based on authenticated context and application data policy. Do not rely on banning the `tenantId` sort key to infer that results are tenant-scoped.

Even when a sort key is permitted, that property must still fit the endpoint's permissions and purpose. Ordering by an internal property can leak inferable information even if its value is not returned directly in the DTO; exposing a key is a deliberate query-capability choice.

### 9.2. Limiting criterion count controls only part of query shape

Allowing three criteria does not guarantee a cheap query. Cost also depends on filters, row count, indexes, pagination, collation, expressions, and store data layout.

Evaluate the combinations the endpoint actually exposes against realistic data. Do not treat fast `Sort.by` construction in Java as proof that sorting queries on the store will be fast.

Length limits in code use `String.length()`, meaning Java UTF-16 code units. It does not replace transport-layer request size limits, because lists and strings are already allocated before the policy function runs.

## 10. Defaults and tie-breakers must be stable and deliberate

The policy chooses the default:

```text
createdAt DESC, id ASC
```

And always appends `id ASC` after valid caller criteria. This assumes `id` is unique within the result set, non-null, and sortable by the store.

If multiple products share the same price and creation timestamp, the ID criterion distinguishes them. This helps when fetching top results or paginating over unchanging data.

### 10.1. Do not confuse tie-breakers with snapshots

A complete ordering does not freeze the dataset across two requests. If product prices or statuses change, positions in results can still shift.

Cross-page consistency requirements must be evaluated together with pagination method, transactions, and store capabilities. Controlling sort names does not solve that entire problem on its own.

### 10.2. Exposing ID later requires updating the combination policy

The current example does not let callers pick ID, so the server can append `id ASC` without colliding with caller-sent criteria.

If you later expose an `id` key, explicitly decide whether to keep the caller's chosen direction or enforce a fixed direction on the final criterion. Do not use `and` expecting a trailing duplicate criterion to override an earlier one; `and` combines Orders, rather than updating by property name.

### 10.3. Sort.unsorted is not automatically the right default for every endpoint

`Sort.unsorted()` expresses adding no dynamic ordering requirement. If a paginated endpoint needs deterministic ordering, pick an appropriate default rather than relying on incidental data ordering from the store.

If the query already has static ordering or a declared ORDER BY, define how it combines with dynamic Sort. Inspect the actual query in use; do not assume caller Sort always replaces pre-existing ordering.

## 11. Returning structured input errors

A malformed request or a key outside the contract should be rejected before calling the repository. Example endpoint returning HTTP 400 and a stable error code:

```java
import java.util.Map;

import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
class SortErrorHandler {

    @ExceptionHandler(ProductSortPolicy.InvalidSortException.class)
    ResponseEntity<Map<String, String>> invalidSort(
        ProductSortPolicy.InvalidSortException exception
    ) {
        return ResponseEntity.badRequest().body(Map.of(
            "code", "INVALID_SORT",
            "message", exception.getMessage()
        ));
    }
}
```

Example response:

```json
{
  "code": "INVALID_SORT",
  "message": "Criterion 1: Unsupported sort key"
}
```

Error codes help clients handle failures reliably; messages assist human readers. There is no need to expose physical column names, query text, or stack traces to explain an out-of-allowlist key.

### 11.1. Do not catch all IllegalArgumentExceptions as sort errors

The policy uses a dedicated subtype to distinguish recognized input errors. If you catch every `IllegalArgumentException` application-wide and return `INVALID_SORT`, a programming bug or an error from another API could be misattributed.

Similarly, store connection errors or query timeouts should not be interpreted as "invalid field name." Keep request errors, mapping configuration errors, and execution errors distinct.

### 11.2. Valid key with broken mapping is an implementation issue

Suppose `name` is a valid contract key, yet after an entity refactor, the map still points to the old property. The caller sent a valid choice; the bug is in the implementation or policy/query configuration.

Do not use store "property not found" failures as the primary input validation mechanism and blame all such errors on callers. Mappings for published keys must be verified against the query the application actually runs.

## 12. Policy verification scenarios

### 12.1. Verifying the policy function in isolation

Cases with clear diagnostic value:

| Scenario | What to verify |
| --- | --- |
| Missing sort | Exact two default Orders in the right priority |
| Two valid keys | Preserves caller order and appends ID at the end |
| Direction `dEsC` | Normalized to DESC |
| Key `NAME` | Rejected under case-sensitive rule |
| Internal key `displayName` | Rejected even though used as mapping target for `name` |
| Key `internalCost` | Rejected even though entity has this property |
| Same key twice, different directions | Rejected, not silently overridden |
| Duplicate key with leading/trailing spaces | Still caught as duplicate after normalization |
| Missing or blank direction | Rejected |
| Third component present | Rejected per published grammar |
| List containing null element | Rejected at the corresponding criterion |
| Over three criteria or expression too long | Rejected before building final Sort |

If you add public aliases pointing to the same property, add a test where both aliases appear in one request to confirm duplicate detection uses the post-mapping property.

### 12.2. Verifying the HTTP boundary

Send both single-parameter requests and repeated-parameter requests:

```text
?sort=name,asc
?sort=created,desc&sort=name,asc
```

Confirm the policy receives the exact list of expressions in the exact order. A binding bug can split lists differently from the grammar even if the policy function handles its designed input properly.

Verify invalid requests return the published error code and that execution never reaches the repository.

### 12.3. Verifying against the store module's query

For each public key, verify:

- Whether the target property or alias is valid in the query being executed.
- Whether actual order is right when primary values tie.
- Whether nulls, collation, and server-added hints behave as documented.
- Whether use-case filters remain intact when changing Sort.
- Whether pagination uses the exact validated Sort.

These are practice design scenarios, not output from a test suite run in this lesson. Policy checks and query checks answer different questions; do not look at `Sort.isSorted()` alone to conclude everything behaves properly.

If goals also include performance, use data and observation tools suited to the store. A check over a few records is not enough to conclude all permitted combinations will have acceptable cost on real data.

## 13. Keeping the public contract stable when changing models or stores

An allowlist with explicit mapping decouples API names from implementation names:

```text
Key clients keep using: name
Old target:             displayName
Post-refactor target:   title
```

If you change the target, verify that the new semantics are genuinely equivalent, not just that the new property exists. Switching from a display name to a legal name or another expression can change the ordering clients observe.

When switching between store modules, the same public key may need different mappings or query construction. Commons does not guarantee the exact same nested path string, computed expression, or null placement is supported identically across every store.

Changes that can directly impact public behavior:

| Change | Impact to evaluate |
| --- | --- |
| Changing default order | First page and record positions may shift |
| Changing tie-breaker direction | Order of elements equal on primary criterion changes |
| Removing a key | Clients using that key may receive errors |
| Adding an alias | Must maintain duplicate check on target property |
| Opening nested/computed keys | Query and execution cost may change |
| Changing collation or null policy | String ordering and missing values may shift |

Reviewing a specific endpoint's contract evaluates changes better than maintaining a list of every entity field and automatically exposing it.

## 14. Self-check questions

1. Why is a real property existing on an entity not enough to allow receiving it from callers?
2. Which two distinct questions do character-restricting regexes and allowlists solve?
3. Why do bind parameters for values not automatically permit binding column names in ORDER BY?
4. If a resolver already produced a Sort, what must the endpoint still check?
5. Why should duplicate detection run after mapping, rather than comparing public keys alone?
6. Does a valid policy automatically guarantee tenant scoping or query cost?
7. Why should you test both a single comma-containing parameter request and a multi-parameter repeated request?
8. If exposing a public ID key later, how must the tie-breaker appending rule be revisited?

For external input, treat sort selection as part of the query contract: **publish allowed keys, map explicitly, validate structure and direction, and build the final Sort**. Then keep that exact configuration through the repository or Pageable, while confirming execution capability on the use case's store module.
