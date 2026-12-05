# Sort.unsorted and Choosing Default Values

## 1. Not requesting sorting is a valid state

A repository query can receive sorting criteria from a caller. Sometimes the caller requests ascending price; sometimes they simply want the application's default order; and sometimes no ordering guarantee is needed.

Those three intents must be distinguished. Spring Data Commons' `Sort.unsorted()` represents a Sort object with no sorting criteria. It does not automatically pick a default property and carries no information about why criteria are absent.

If the application wants to always show newest products first when the user has not selected a sort order, that policy must be placed at a clear boundary. You should not rely on the database accidentally returning records in an order that looks stable.

Within the scope of Spring Data Commons, Sort is a generic abstraction. The datastore module decides how to translate properties and sort directions into an executable query. Having a Sort object does not by itself prove that every property path or option is supported by the datastore.

## 2. The contract of Sort.unsorted()

### 2.1. A Sort with no Orders

```java
import org.springframework.data.domain.Sort;

Sort sort = Sort.unsorted();

boolean unsorted = sort.isUnsorted(); // true
boolean sorted = sort.isSorted();     // false
```

This Sort contains no requests such as `createdAt DESC` or `id ASC`. It is a valid object to pass into an API accepting Sort when there is no dynamic sorting requirement.

There is no need to use null to represent that case:

```java
repository.findByActiveTrue(Sort.unsorted());
```

For special parameters like Sort in supported repositories, follow the non-null contract and use `Sort.unsorted()` when there is no sort. Do not assume every implementation automatically converts a null parameter into an empty Sort.

### 2.2. Guarantees you must not infer from unsorted

`Sort.unsorted()` does not mean:

- Fetching records in ascending id order.
- Preserving insertion order in the datastore.
- Sorting by an auditing-annotated field.
- Using a built-in Spring Data default sort across all repositories.
- Randomly shuffling results.
- Removing any `ORDER BY` already inside the query.

The meaning to keep in mind is: **this Sort object adds no dynamic sorting criteria**. The query may still contain a static order or be governed by an application policy applied before calling the repository.

### 2.3. Check status using the API, not object identity

To check whether a Sort has criteria, use `isSorted()` or `isUnsorted()`. Do not rely on reference comparison with a call to `Sort.unsorted()`.

The application needs to know the semantic meaning of the object, without depending on whether the framework reuses an internal instance.

## 3. Three different concepts of "default"

| Concept | Example | Where it is decided |
| --- | --- | --- |
| Default direction when only a property name is given | `Sort.by("price")` uses ascending direction | Sort creation contract |
| Business default order | Newest products first, id descending to break ties | Application or API configuration |
| Order the DB happens to return with no request | One run looks like id order | Current execution plan, not a business ordering contract |

For example:

```java
Sort byPrice = Sort.by("price");
```

This is a Sort that already has a criterion. It is not unsorted. A default ascending direction when creating Sort does not mean every query missing a Sort will automatically sort ascending.

If the business requirement needs to be clearer, you can write:

```java
Sort byPrice = Sort.by(Sort.Order.asc("price"));
```

Conversely, calling direction-changing operations on a Sort with no criteria cannot pick a property to sort by on its own. To have a default sort, you must supply an actual Order.

## 4. Deciding where to apply the default sort

A request may pass through several layers:

```mermaid
flowchart TD
    A[Request or internal call] --> B[Read sorting intent]
    B --> C[Apply default policy]
    C --> D[Validate properties and append secondary key if needed]
    D --> E[Repository receives effective Sort]
    E --> F[Datastore module builds query]
```

Defaults can be declared in a web argument resolver, in a service, or via a query with static sorting. However, each option has a different scope.

| Location | Scope of effect | Points to note |
| --- | --- | --- |
| Web resolver | Requests passing through that resolver | Internal calls do not automatically share the same default |
| Service or shared policy | Call paths applying the policy | Must distinguish missing sort from no-sort request if the API allows it |
| Query method name with `OrderBy` | That specific query method | Not a global default across all repositories |
| Declared query with `order by` | That specific query expression | An empty Sort does not automatically remove the declared clause |
| Custom fragment | Per the fragment's implementation code | The implementation must actually apply Sort if its contract accepts it |

You should identify who holds primary responsibility for the business contract. If multiple layers append defaults, duplicate criteria or confusing priority orders can appear.

## 5. Domain and repository example

Suppose a product management application has the following properties:

| Property | Illustrative type | Role |
| --- | --- | --- |
| `id` | `Long` | Unique identifier |
| `name` | `String` | Display name |
| `price` | `BigDecimal` | Price |
| `createdAt` | `Instant` | Creation timestamp |
| `active` | `boolean` | Whether it is currently displayed |

In this example, `id` and `createdAt` have values on every queried product. The actual model must have mappings compatible with the datastore module.

The repository can expose the following methods when the module supports query methods with the corresponding Sort and Pageable:

```java
import java.util.List;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;
import org.springframework.data.repository.Repository;

public interface ProductRepository extends Repository<Product, Long> {
    List<Product> findByActiveTrue(Sort sort);

    Page<Product> findByActiveTrue(Pageable pageable);
}
```

The two methods serve two different needs: a list and a page with total metadata. The Sort type does not limit the number of elements in the list; if data can be large, choose an appropriate data-fetching contract.

## 6. Default is only used when the caller provides no criteria

Suppose the policy is:

> When no sort order is selected, display `createdAt DESC`, then `id DESC`. If the caller has valid criteria, keep those criteria.

You can express the default selection with a small function:

```java
import java.util.Objects;
import org.springframework.data.domain.Sort;

public final class DefaultProductOrder {
    private static final Sort DEFAULT_SORT = Sort.by(
            Sort.Order.desc("createdAt"),
            Sort.Order.desc("id"));

    private DefaultProductOrder() {
    }

    public static Sort useDefaultIfUnsorted(Sort requested) {
        Objects.requireNonNull(requested, "requested");
        return requested.isUnsorted() ? DEFAULT_SORT : requested;
    }
}
```

This function chooses between two values; it does not combine them. With `price ASC`, the result remains `price ASC`, without automatically appending `createdAt DESC`.

A controller or adapter can convert the absence of sort info into `Sort.unsorted()` before calling the policy. If null is received at an external boundary, decide explicitly at that boundary; do not leave the repository guessing what null means.

### 6.1. And appends criteria, not a fallback

```java
Sort requested = Sort.by(Sort.Order.asc("price"));
Sort defaultSort = Sort.by(
        Sort.Order.desc("createdAt"),
        Sort.Order.desc("id"));

Sort combined = requested.and(defaultSort);
```

The meaning of `combined` is:

```text
price ASC, createdAt DESC, id DESC
```

That is a multi-criteria order. The default is not only used when requested is empty; it has been appended after the price criterion.

Appending can be right if the business wants ties in price to be broken by creation date, then id. However, that is a different policy from "only use default when no selection is made." Name functions and document APIs according to the chosen policy.

Sort combination operations return a value that must be used. The following snippet does not update the variable as intended:

```java
Sort sort = Sort.unsorted();
sort.and(Sort.by("id")); // Does not retain the result of the combination.
```

How to write it while keeping the result:

```java
Sort sort = Sort.unsorted();
sort = sort.and(Sort.by("id"));
```

## 7. Default sort differs from a secondary tie-breaker key

Suppose two products have the same price. If the product page sorts by price without a unique criterion afterwards, the ordering between those two products may not be sufficiently well-defined.

The application can choose two independent rules:

1. If there is no sort, use default `createdAt DESC, id DESC`.
2. For a chosen sort, append `id DESC` if an id criterion is not already present.

For example:

| Requested Sort | Sort after policy |
| --- | --- |
| Unsorted | `createdAt DESC, id DESC` |
| `price ASC` | `price ASC, id DESC` |
| `name DESC` | `name DESC, id DESC` |
| `id ASC` | `id ASC` |
| `createdAt ASC, id ASC` | Keep both criteria unchanged |

Do not add an opposite-direction id criterion if the caller already specified id. Do not append the entire default to every selection just because a unique secondary key is needed.

On the same dataset, a unique tie-breaker key makes the order deterministic. It does not guarantee the snapshot will not change between requests; pagination also requires evaluating concurrent writes.

## 8. A complete policy for the product example

The following version combines three responsibilities: choosing default when unsorted, checking allowed properties, and adding a secondary key when missing. The example uses utilities available on Java 17 and later.

```java
import java.util.HashSet;
import java.util.Objects;
import java.util.Set;
import org.springframework.data.domain.Sort;

public final class ProductSortPolicy {
    private static final Sort DEFAULT_SORT = Sort.by(
            Sort.Order.desc("createdAt"),
            Sort.Order.desc("id"));

    private static final Set<String> ALLOWED_PROPERTIES = Set.of(
            "createdAt", "id", "name", "price");

    private ProductSortPolicy() {
    }

    public static Sort resolve(Sort requested) {
        Objects.requireNonNull(requested, "requested");

        Sort effective = requested.isUnsorted()
                ? DEFAULT_SORT
                : requested;

        Set<String> seen = new HashSet<>();
        for (Sort.Order order : effective) {
            String property = order.getProperty();
            if (!ALLOWED_PROPERTIES.contains(property)) {
                throw new IllegalArgumentException(
                        "Sorting is not supported by: " + property);
            }
            if (!seen.add(property)) {
                throw new IllegalArgumentException(
                        "Duplicate sort property: " + property);
            }
        }

        if (effective.getOrderFor("id") == null) {
            effective = effective.and(Sort.by(Sort.Order.desc("id")));
        }
        return effective;
    }
}
```

Property names here are domain properties, such as `createdAt`. Do not assume physical column names like `created_at` can be substituted in a query method accepting Sort.

The policy does not silently turn typos into the default. If the caller requests an unsupported property, it reports invalid input. Clearing an invalid sort and falling back to default can mask integration bugs and leave users wondering why their selection has no effect.

The helper focuses on properties, directions, and criterion order in this example. Options like ignore-case or null handling, if permitted by the public API, still require the corresponding module contract and execution support.

### 8.1. Preserving caller priority

When receiving `price ASC`, the helper appends id after price. When receiving `id ASC`, the helper does not append `id DESC`.

A unique property already placed earlier can prevent criteria after it from affecting the order. Therefore, do not automatically reorder the Order instances sent by the caller without an explicit policy.

This policy is an example for an endpoint requiring results to always be ordered. It intentionally treats unsorted as a signal to pick the default; if the endpoint allows explicitly adding no sort, a separate intent model is needed as in section 11.

## 9. Using default sort with Pageable without altering the page request

### 9.1. Unsorted and unpaged speak about two different axes

```java
Pageable first = PageRequest.of(0, 20);
Pageable second = PageRequest.of(0, 20,
        Sort.by(Sort.Order.desc("createdAt"), Sort.Order.desc("id")));
Pageable all = Pageable.unpaged();
```

Types belonging to `org.springframework.data.domain`:

| Value | Paginated? | Sort in example |
| --- | --- | --- |
| `first` | Yes, page 0 with size 20 | Unsorted |
| `second` | Yes, page 0 with size 20 | Has criteria |
| `all` | No | Unsorted |

`PageRequest.of(0, 20)` does not automatically request ascending id. It expresses pagination while having no sort criteria in this request.

Sort is about ordering, while pagination is about which slice of data to retrieve. Do not use `Pageable.unpaged()` to substitute for `Sort.unsorted()` when the goal is simply not adding sort criteria.

### 9.2. Keeping page number and page size intact

For an endpoint requiring pagination under the standard PageRequest model, the service can normalize as follows:

```java
import java.util.Objects;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Sort;

public final class ProductSearchService {
    private final ProductRepository repository;

    public ProductSearchService(ProductRepository repository) {
        this.repository = Objects.requireNonNull(repository);
    }

    public Page<Product> search(Pageable requested) {
        Objects.requireNonNull(requested, "requested");
        if (requested.isUnpaged()) {
            throw new IllegalArgumentException(
                    "This operation requires pagination information");
        }

        Sort effectiveSort = ProductSortPolicy.resolve(requested.getSort());
        Pageable effective = PageRequest.of(
                requested.getPageNumber(),
                requested.getPageSize(),
                effectiveSort);

        return repository.findByActiveTrue(effective);
    }
}
```

If the caller requests page 2, size 50, Sort unsorted, the normalized result remains page 2, size 50 with the default order added. Do not reset to page 0, size 20 just because Sort needed changing.

The service checks unpaged before reading page details. Do not force every custom Pageable into a PageRequest if the application has custom metadata or semantics to preserve; the example above is scoped to standard offset pagination.

Rules for allowing unpaged, size limits, and sort validation are separate decisions. Do not let them change implicitly inside the same fallback branch.

### 9.3. A secondary key is not enough to handle all changes between pages

A default with an id tie-breaker helps avoid undefined ordering regions among equal records. However, if a new product is inserted before the user reads the next page, the offset positions of records can shift.

If the business requires more consistent traversal under concurrent writes, consider snapshots, transactions, or scrolling/keyset mechanisms supported by the module. `Sort.unsorted()` and adding an Order do not solve that problem on their own.

## 10. Defaults at the web layer have their own scope

When an application integrates Spring Data's web argument resolvers, defaults can be declared on controller parameters.

Example of a method in a paginated controller:

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;
import org.springframework.data.web.PageableDefault;
import org.springframework.web.bind.annotation.GetMapping;

@GetMapping("/products")
public Page<Product> listProducts(
        @PageableDefault(
                size = 20,
                sort = {"createdAt", "id"},
                direction = Sort.Direction.DESC)
        Pageable pageable) {
    return service.search(pageable);
}
```

This snippet assumes the controller already has `ProductSearchService service` and appropriate resolver configuration. The annotation describes default values for reading parameters at the web boundary; it does not automatically turn every repository method in the application into having a default sort.

For a standalone Sort parameter, `@SortDefault` in `org.springframework.data.web` is the corresponding mechanism for declaring defaults at that layer. Use the annotation matching the parameter type instead of assuming Pageable configuration applies to an independent Sort.

Points to clarify:

- When no sort parameter is present, what value does the resolver produce?
- When a valid sort arrives from the request, is the default still applied under this configuration?
- How are empty sort strings, malformed formats, or invalid property names handled?
- Where does the policy apply for internal jobs that do not go through HTTP?

Do not infer a request's intent solely from a Sort object that has already passed through a resolver. A missing or empty value may already have been normalized before the controller received the parameter.

If both the web annotation and the service declare defaults, keep them aligned on the same contract and verify all call paths. The service policy ensures consistent behavior for internal calls; the web default documents the endpoint's contract. They should not silently compete with differing orders.

## 11. Distinguishing missing selection from explicitly adding no sort

### 11.1. An empty Sort does not store the origin of intent

Suppose there are three states at the API boundary:

1. The user sent no selection.
2. The user sent a specific order.
3. The user explicitly requested not to apply dynamic sorting.

If states 1 and 3 are both immediately converted to `Sort.unsorted()`, the service only receives an empty value and cannot tell the original intent. There is no method on Sort to recover that lost information.

This is a contract design issue, not a bug in Sort.

### 11.2. Keep a selection mode if the product needs three states

You can model the mode at the application layer:

| Mode | Meaning | Policy behavior |
| --- | --- | --- |
| `DEFAULT` | Use business default | Select `createdAt DESC, id DESC` |
| `CUSTOM` | Use provided order | Validate and append secondary key per policy |
| `NONE` | Add no dynamic order | Keep `Sort.unsorted()` for the dynamic sort part |

These mode names are application choices, not a built-in enum in Spring Data Commons.

If `NONE` is chosen, you must not keep passing the empty Sort through a helper that always turns unsorted into default, and claim the user's choice was preserved. Nor should you unconditionally append id after the `NONE` branch if that branch's contract is to add no sort.

Conversely, if an endpoint needs stable pagination and does not allow opting out, specify only default or custom. There is no need to invent a state the product does not intend to support.

Even `NONE` mode must be understood alongside the query. If the query already has a static `OrderBy`, an empty Sort does not automatically cancel that static part. To truly have a query path that applies no declared ordering, design an appropriate query path.

## 12. Queries with static OrderBy can still sort when receiving unsorted

### 12.1. Derived queries with ordering in the name

Method example:

```java
List<Product> findByActiveTrueOrderByCreatedAtDesc(Sort sort);
```

The `OrderByCreatedAtDesc` part is a static sorting requirement of the query method. Passing `Sort.unsorted()` does not turn the method name into a query without that part.

If a dynamic sort is also passed, understand how the module combines static and dynamic ordering. Do not assume dynamic sort always replaces static ordering or takes priority before it. When priority is a critical requirement, keep an explicit policy and verify the executed query.

### 12.2. Declared queries with order by

In Spring Data JPA, a declared query can contain JPQL such as:

```sql
select p from Product p
where p.active = true
order by p.createdAt desc, p.id desc
```

This is ordering already embedded in the query. An empty Sort is not a command to edit or delete `order by` in JPQL.

With native queries or languages of other datastores, dynamic sort integration capability depends on the module and supported query structure. Commons does not automatically guarantee the ability to insert, replace, or remove ordering in every query statement.

### 12.3. Fragments must fulfill the contract of accepting Sort

A fragment with a Sort parameter that ignores that parameter will not be fixed merely by callers passing a valid default. A custom implementation must apply the Orders to the datastore query API or reject unsupported requests.

It is also necessary to agree on when the fragment supplies its own default order and when the service provides the effective Sort. Two places both adding a secondary key can create duplicate Orders.

## 13. Choosing defaults deliberately

### 13.1. Tie it to the business question

"Newest first" usually requires an explicit timestamp property. Do not assume a larger id always means a newer record under every identifier strategy.

If the product wants to prioritize relevance, urgency, or display name, appropriate modeling and criteria are needed. `Sort.unsorted()` does not automatically choose those rules for you.

### 13.2. Define tie-breakers and missing values

A unique secondary key helps produce deterministic ordering on the same data. If the primary criterion allows nulls, know the execution environment's null ordering and the options supported by the module.

Do not assert that all datastores implement the same null-first/null-last policy just because a Sort object can express a request. Similarly, string sorting involves collation and ignore-case capabilities.

In the product example, assuming `createdAt` has data helps the default avoid an undecided question about missing values. If real data violates that assumption, fix the contract and data rather than expecting id to fix every meaning on its own.

### 13.3. Consider the cost of defaults

Frequently applied defaults can significantly impact query cost. Evaluate sort alongside filters, limits, indexes, and representative data.

Dropping `ORDER BY` may change cost, but it also drops an ordering guarantee. Do not evaluate two queries as functionally equivalent if one has business ordering and the other does not.

Indexes can support some query shapes, but physical storage order or a current execution plan must not be treated as a substitute for sort criteria in the contract.

### 13.4. Changing the default changes observable behavior

Switching from `createdAt DESC` to `price ASC` can make the first page contain completely different products. With pagination, changing the secondary key can also shift boundaries between pages.

Therefore, defaults should be named, documented, and verified as part of API behavior. Do not let them exist only in an overlooked controller or in a query that other call paths bypass.

## 14. Common mistakes and how to diagnose them

| Symptom | Assumption to revisit | Resolution |
| --- | --- | --- |
| Passed unsorted yet results are still ordered | Unsorted removes all sorts | Check normalized default, static `OrderBy`, and declared query |
| User selected price yet results also consider creation date | `and(default)` is a fallback | Distinguish appending criteria from picking default only when empty |
| Always goes back to first page after fallback | Changing sort means creating a new request with all default values | Keep the requested page number and size |
| Internal job has different order than HTTP | Web annotation applies application-wide | Place policy at a boundary both call paths must use |
| Invalid sort silently switched to default | Invalid means missing selection | Separate input errors from valid unsorted state |
| id criterion duplicated or reversed | Always append id regardless of what caller already sent | Check `getOrderFor("id")` and define duplicate criteria rules |
| No-sort mode still receives default | All empty Sorts normalize identically | Preserve intent before converting into Sort |
| Same price yet order changes | One non-unique criterion is enough | Add an appropriate tie-breaker and consider concurrent writes |
| Sort passed to fragment has no effect | Accepting the parameter automatically executes it | Verify whether the implementation applies Sort |

When diagnosing, distinguish the requested Sort from the effective Sort sent down to the repository. If the system has modes like `DEFAULT`, `CUSTOM`, `NONE`, the selection source is also useful evidence for cross-checking behavior.

You do not need to rely on proxy class names or internal parser details to answer these questions. The input contract, policy, and executed query are more important evidence.

## 15. Verification in real projects

Meaningful verification cases for the example policy include:

| Input | Expectation |
| --- | --- |
| `Sort.unsorted()` | `createdAt DESC, id DESC` |
| `price ASC` | Keep price first, append `id DESC` |
| `id ASC` | Do not append `id DESC` |
| `createdAt ASC, id ASC` | Keep priority and directions intact |
| Disallowed property | Report invalid input |
| A property appears twice | Handle per chosen policy; this example rejects it |
| Page 2, size 50, unsorted | Keep page 2 and size 50, apply default |
| Unpaged into a service requiring pagination | Report incompatibility with endpoint contract |
| Request with no sort | Matches resolver and policy default |
| Internal call bypassing web | Matches service default if contract requires it |
| Query with static OrderBy and empty sort | Do not expect static part to be removed |
| Multiple records equal on primary criterion | Secondary key gives deterministic order on same data |

Pure Java policy tests can verify the Order list. To know whether sort was applied properly by the module, integration tests against the corresponding mapping and datastore are needed.

If test data only has distinct prices everywhere, a missing secondary key is hard to spot. If tests only call HTTP, a missing default on internal call paths is hard to spot. Test data and call paths must match the guarantees the application promises.

## 16. Self-assessment scenarios

### A. Unsorted yet still newest first

The repository has `findByActiveTrueOrderByCreatedAtDesc`. A caller passes `Sort.unsorted()` and concludes the framework ignored the request because results are still newest first.

Distinguish dynamic sort from static ordering and explain the limits of unsorted in this scenario.

### B. Appending default changes secondary priority

The user requests `price ASC`. The service appends the entire default `createdAt DESC, id DESC`, whereas the contract only specifies breaking equal prices by id.

Point out the difference between actual order and the contract. Propose a policy that chooses the default and adds a tie-breaker separately.

### C. Default loses the selected page

The user requests page 4, size 50, with no sort. The service builds `PageRequest.of(0, 20, defaultSort)` and calls the repository.

Identify which input data was unintentionally altered and how to normalize only the sort portion.

### D. Not sending sort vs. not wanting sort

The API wants to distinguish users who provided no selection from users who explicitly opted out of additional ordering. The adapter converts both into `Sort.unsorted()`.

Explain why the service cannot recover intent and propose a better input model. State which branch is allowed through the fallback helper.

### E. Sort by id already present but appended in reverse

A policy always calls `.and(Sort.by(Sort.Order.desc("id")))`, even when requested already contains `id ASC`.

Analyze the duplicated criterion and how to preserve caller priority. Explain why adding a secondary key must not become overriding an explicit choice.

### F. HTTP works, internal job differs

The controller has a default via a web annotation, but a job calling the service directly with an empty Sort receives results with no guaranteed order.

Identify the scope of the web default and where the shared sorting contract should live if both call paths need identical behavior.
