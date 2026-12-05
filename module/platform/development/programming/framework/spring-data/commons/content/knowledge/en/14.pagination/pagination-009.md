# Limiting and Valid Combinations of Pageable, Sort, and Limit

## Lesson Objectives

A query method may need ordering, a maximum count, or a specific page. `Sort`, `Limit`, and `Pageable` describe related needs, yet they cannot be combined arbitrarily in a repository signature. In particular, `Pageable` already carries page size and ordering information, so adding a separate `Sort` or `Limit` parameter creates overlapping sources of control.

After this lesson, you will be able to:

- Distinguish sorting, quantity limiting, and positional pagination.
- Choose valid special-parameter combinations for a query method.
- Use `Limit.of(...)` and `Limit.unlimited()` in supporting versions.
- Distinguish dynamic limits from `Top`/`First` keywords in method names.
- Design input limits without creating invalid repository signatures.

The combination rules in this lesson apply to query methods handled by the Spring Data infrastructure. They are not a prohibition against an arbitrary Java method having those parameters. Application-implemented fragments may have their own contracts, though forwarding requests to the store still must be resolved cleanly.

## 1. Three Abstractions Describing Three Things

| Abstraction | Core information | Has page position/offset? | Has ordering? |
| --- | --- | --- | --- |
| `Sort` | Sort criteria and directions | No | Yes |
| `Limit` | Maximum result count or unlimited state | No | No |
| `Pageable` | Page position, page size, and Sort | Yes when paged | Can contain Sort |

Intent examples:

```text
Sort:
    createdAt DESC, id DESC

Sort + Limit:
    take at most the first 10 results in the above order

Pageable:
    page index 2, size 10, in the above order
```

With standard offset pagination, page index 2 with size 10 starts at offset 20. A `Limit` of 10 carries no information about skipping the first twenty results.

The same number 10 plays different roles:

- Limit 10 caps the result count of a single fetch per the query contract.
- Page size 10 defines the size of each page and participates in calculating offset.
- `Top10` is a limit declared inside the method name.

Do not swap them back and forth just because all three can lead to returning ten elements.

## 2. Combination Matrix for Query Methods

When the version and storage module support the corresponding abstractions:

| Declaration | Valid? | Reason |
| --- | --- | --- |
| One `Sort` | Yes | Specifies dynamic ordering |
| One `Limit` | Yes | Specifies dynamic limit |
| One `Pageable` | Yes | Already describes position, size, and ordering |
| `Sort` with `Limit` | Yes | One parameter selects order, one selects quantity |
| `Pageable` with `Sort` | No | Pageable already carries Sort |
| `Pageable` with `Limit` | No | Pageable already carries a limit via page size |
| Two `Pageable` | No | No single position/size to execute |
| Two `Sort` | No | Must combine into one Sort before calling |
| Two `Limit` | No | Must resolve into one limit before calling |
| `Top`/`First` with `Limit` parameter | No | Two limit-declaration mechanisms cannot be used together |
| `Top`/`First` with `Sort` | Yes in store-supported queries | Static limit and dynamic ordering have distinct roles |
| `Top`/`First` with `Pageable` | Yes in store-supported queries | Query limit combined with page request; module semantics must be understood |

"Valid" here means a usable contract shape. It does not guarantee any arbitrary keyword, property, or return type is executed by every store.

### Signatures Are Checked Before Concrete Values

A query method having both `Pageable` and a separate `Sort` does not become valid merely because the caller passes `Pageable.unpaged()` or `Sort.unsorted()`.

Similarly, `Pageable` with `Limit.unlimited()` is still a signature containing two parameter kinds that cannot be combined under query method rules. The infrastructure recognizes parameters from the signature; do not expect it to ignore a parameter just because this call's value appears to do nothing.

## 3. Preparing the Right Version for Limit

`org.springframework.data.domain.Limit` was introduced in the Spring Data Commons 3.2 line. The storage module and project dependency set must have corresponding support; do not just drop a new Commons JAR onto an older incompatible Spring Data stack.

Basic examples:

```java
import org.springframework.data.domain.Limit;

Limit ten = Limit.of(10);
Limit unlimited = Limit.unlimited();
```

`Limit` does not contain a page number or a continuation cursor. Nor does it contain `Sort`.

You can check the state before reading the maximum:

```java
if (limit.isLimited()) {
    int maximum = limit.max();
    // Use maximum according to the adapter contract.
} else {
    // Unlimited branch according to the Limit abstraction.
}
```

Do not call `max()` on an unlimited `Limit` and treat it as a reliable sentinel number. The unlimited state does not provide a finite maximum to read that way.

### Zero or Negative Values Do Not Substitute for Unlimited

Do not mechanically copy `PageRequest`'s validation rules to every usage of `Limit`. `PageRequest` requires a positive page size; the `Limit` abstraction has its own contract, and how values are interpreted must also fit the context and store.

For an application API that needs to return 1 to 100 results, validate that range explicitly before calling `Limit.of(...)`. Do not use `0`, `-1`, or a huge number to implicitly mean unlimited; use `Limit.unlimited()` when that state is genuinely wanted and allowed by the API.

Being able to construct a `Limit` object does not mean the backend accepts every value inside it.

## 4. Using Sort and Limit for a Leading Result Set

Suppose the product domain has:

```text
Product
├── id: Long
├── tenantId: String
├── name: String
├── active: boolean
└── createdAt: Instant
```

Illustrative repository:

```java
import java.util.List;

import org.springframework.data.domain.Limit;
import org.springframework.data.domain.Sort;
import org.springframework.data.repository.Repository;

interface RecentProductRepository extends Repository<Product, Long> {

    List<Product> findByTenantIdAndActiveTrue(
            String tenantId, Sort sort, Limit limit);
}
```

The example requires a mapped domain and a module supporting derived queries, `Sort`, and `Limit`.

Invocation:

```java
Sort newest = Sort.by(
        Sort.Order.desc("createdAt"),
        Sort.Order.desc("id")
);

List<Product> products = repository.findByTenantIdAndActiveTrue(
        tenantId,
        newest,
        Limit.of(10)
);
```

The intent is to fetch up to ten active products of the tenant, newest first. If fewer than ten matching products exist, a shorter list is a normal result.

The tie-breaker key `id` helps determine order among products with the same creation timestamp, provided `id` is unique within the result scope.

### 4.1. Limited Without Ordering

A method accepting only `Limit` can express a quantity cap, yet does not ask for "newest", "cheapest", or "highest priority". If the backend has no query-established ordering, the leading subset chosen has no corresponding business contract.

If the requirement is top-K by some criterion, express the ordering too. Changing the limit does not create ordering on its own.

### 4.2. Repeating Limit Does Not Produce the Next Page

Calling the same query with the same `Sort` and `Limit.of(10)` again does not fetch the next ten products. On stable data, you are still requesting the same leading slice of the result set.

To advance, you need a positional mechanism like `Pageable` or store-supported scroll/cursor. `Limit` only carries quantity, not read-position state.

### 4.3. Do Not Infer hasNext from a Full List

A `List` with exactly ten elements when the limit is ten does not prove an eleventh element exists. If metadata indicating more data is needed, pick a contract like `Slice` or an appropriate scroll mechanism instead of setting `hasNext = list.size() == limit` as a certain conclusion.

## 5. Using Pageable for Positional Requests

Repository:

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.repository.Repository;

interface ProductPageRepository extends Repository<Product, Long> {

    Page<Product> findByTenantIdAndActiveTrue(
            String tenantId, Pageable pageable);
}
```

Requesting the third page by 1-based user counting:

```java
import org.springframework.data.domain.PageRequest;

PageRequest pageable = PageRequest.of(2, 10, newest);

Page<Product> page = repository.findByTenantIdAndActiveTrue(
        tenantId, pageable);
```

`PageRequest` already contains:

```text
pageIndex = 2
pageSize  = 10
offset    = 20
sort      = createdAt DESC, id DESC
```

Therefore, there is no need to add a `Limit` parameter of 10 or a `Sort` equal to `newest` to this method signature.

### 5.1. Invalid Signature: Pageable with Sort

```java
// Do not use as a Spring Data derived query method.
Page<Product> findByTenantIdAndActiveTrue(
        String tenantId, Pageable pageable, Sort sort);
```

The solution is to put `Sort` into `Pageable` before the call:

```java
Pageable request = PageRequest.of(pageIndex, pageSize, requestedSort);
```

If multiple `Sort` instances need to be combined, use `.and(...)` in priority order to build one final `Sort`, then place it into `PageRequest`.

### 5.2. Invalid Signature: Pageable with Limit

```java
// Do not use as a Spring Data derived query method.
Page<Product> findByTenantIdAndActiveTrue(
        String tenantId, Pageable pageable, Limit limit);
```

If the goal is ensuring page size does not exceed 100, validate or normalize size before constructing `Pageable`. Do not add a separate `Limit` as a "guardrail" layered on top of `PageRequest`.

### 5.3. Sort When Unpaged

In API lines supporting `Pageable.unpaged(Sort)`, you can express unpaged with ordering inside `Pageable` itself:

```java
Pageable request = Pageable.unpaged(newest);
```

This is a single `Pageable`. It does not make a signature of `Pageable` plus a separate `Sort` valid.

An unpaged state can retrieve a large set. Allow it only when aligned with the application contract and result-handling capacity, not as a fallback default for invalid page input.

## 6. Top and First: Limits Inside the Method Name

With supporting stores, `Top` and `First` keywords express result limits in the name:

```java
List<Product> findTop10ByTenantIdAndActiveTrue(
        String tenantId, Sort sort);
```

This is a static limit of ten results, while `Sort` is chosen at call time.

If no number is written after `Top`/`First`, the limit is typically one result:

```java
Optional<Product> findFirstByTenantIdAndActiveTrueOrderByCreatedAtDescIdDesc(
        String tenantId);
```

The example needs to import `java.util.Optional`. The single-result limit here comes from `First`; `Optional` expresses the case where no product exists, without creating a limit itself.

### 6.1. Do Not Use Top/First with Limit

```java
// Do not use limit keyword and Limit parameter simultaneously.
List<Product> findTop10ByTenantIdAndActiveTrue(
        String tenantId, Sort sort, Limit limit);
```

There is no contract that the framework will automatically take the smaller of 10 and `limit.max()` for this signature. Choose one approach:

- Fixed limit: use `Top`/`First` and drop the `Limit` parameter.
- Dynamic limit: drop `Top`/`First` and accept `Limit` when supported by the module.

Passing `Limit.unlimited()` still does not make combining `Top`/`First` with `Limit` a valid option.

### 6.2. Top/First Combined with Pageable Is a Separate Case

A query method of the following form may be supported:

```java
Page<Product> queryTop50ByTenantIdAndActiveTrue(
        String tenantId, Pageable pageable);
```

A limit declared in the name and a pagination request are not treated as the same conflict as a `Limit` parameter. The intent is a query with a static result ceiling, within which the page request continues selecting the slice to fetch per the module's contract.

This is not a reason to add `Top` by default to every paginated query. Verify how the module applies limits, offsets, and total metadata in the exact version, especially when the return type is `Page`.

Do not assume `totalElements` is always the full pre-`Top`-limit total, nor invent a universal total-adjustment formula across all stores. If the API needs an explicitly capped total at the business level, verify and publish that exact semantics.

## 7. Return Type Does Not Override Parameter Rules

| Need | Conceptual signature to choose |
| --- | --- |
| Ordered list, no limit requested | `List<T>` with Sort |
| At most top K ordered results | `List<T>` with Sort and Limit |
| First single result with explicit selection rule | Top/First, suitable ordering, and single result type |
| A page with total count | `Page<T>` with Pageable |
| A data slice and whether a next slice exists | `Slice<T>` with Pageable |
| Only the content of a page-limited slice | `List<T>` with Pageable, if supported by store |

Changing `Page` to `List` does not make a `Pageable` plus `Sort` signature valid. Changing `List` to `Page` also does not synthesize page-position info from a standalone `Limit`.

`Page` requires an appropriate pagination request in the corresponding query method contract. It is not merely an arbitrary wrapper class around a `Limit`-fetched list to automatically obtain total pages.

Return types and parameters must both be supported by the store. A combination that makes sense in intent still needs the module's actual query support.

## 8. Special Parameters and Data Binding

Consider:

```java
List<Product> findByTenantIdAndActiveTrue(
        String tenantId, Sort sort, Limit limit);
```

Only `tenantId` is a business condition argument in this example. `Sort` and `Limit` are recognized by their special-parameter roles.

Do not create fake `sort` or `limit` fields on the domain or append `AndLimit` to the method name. In declared queries, also do not annotate `@Param("limit")` assuming the `Limit` abstraction becomes a SQL placeholder intuitively.

If you write a backend query yourself with a scalar limit parameter, that is a different contract following the backend's syntax and binding. Do not equate it with how the infrastructure interprets `org.springframework.data.domain.Limit`.

For queries with positional parameters, distinguish bindable parameters from special parameters. Do not blindly count all Java parameters to infer binding positions.

## 9. Designing Limit Policies at the Service or API Boundary

Two endpoints may have different needs:

```text
Admin list:
    needs page, size, and total count
    → Pageable

Latest products block:
    needs at most K items, no page number
    → Sort + Limit or a fixed Top
```

An illustrative policy for dynamic limits:

```java
import org.springframework.data.domain.Limit;

final class ProductLimits {

    private ProductLimits() {
    }

    static Limit fromRequestedMaximum(int maximum) {
        if (maximum < 1 || maximum > 100) {
            throw new IllegalArgumentException(
                    "Result count must be between 1 and 100");
        }

        return Limit.of(maximum);
    }
}
```

An illustrative policy for pagination:

```java
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;

static Pageable toPageable(int pageIndex, int pageSize, Sort sort) {
    if (pageIndex < 0) {
        throw new IllegalArgumentException("pageIndex must be 0 or greater");
    }

    if (pageSize < 1 || pageSize > 100) {
        throw new IllegalArgumentException(
                "pageSize must be between 1 and 100");
    }

    return PageRequest.of(pageIndex, pageSize, sort);
}
```

The second method lives in an application policy class. `sort` must be a valid value per the input contract. The limit of 100 is an example product choice, not a default Commons rule.

Policies resolve inputs before calling the repository, keeping the query signature with only one source of pagination or one source of dynamic limiting.

### If the Application Chooses to Clamp Size

Some APIs choose to clamp an oversized request down to the maximum instead of rejecting it. If using that policy, document it clearly and use the effective size to construct `PageRequest`.

Changing page size also changes the offset of the same `pageIndex`. Do not keep an offset calculated from the old size and treat it as still the same new `PageRequest`.

## 10. Converting Pageable to Limit Is Lossy

In supporting API versions, `Pageable` can provide a `Limit` corresponding to its size, for example via `toLimit()`:

```java
Limit limit = pageable.toLimit();
```

Semantically, a paged request yields a limit based on page size; an unpaged request corresponds to the unlimited state.

However, this conversion does not preserve:

- Offset or page index.
- `Sort`.
- Total metadata of a `Page`.

For example, a `PageRequest` for page 2, size 10 has offset 20. The resulting `Limit` only knows the maximum of 10. If used instead of `Pageable` in a leading-results query, you have changed which slice of data is fetched.

The conversion is useful in an adapter that knows how to handle the remaining parts separately. It is not a loophole to pass both `Pageable` and `Limit` into a query method that disallows that combination.

## 11. Common Errors and Verification Directions

| Symptom | What to check |
| --- | --- |
| Repository fails to initialize with Pageable and Sort | Put Sort inside Pageable and remove the separate parameter |
| Signature with Pageable and Limit rejected | Pick one size-control source; resolve policy before the call |
| Signature with Top/First and Limit rejected | Choose either a static limit or a dynamic limit |
| Two Sort parameters present | Combine into a single Sort in priority order |
| Limit recognized yet query fails to run | Check version, store, query type, and limit value |
| Every call returns the same leading group | Limit does not carry continuation position |
| Full list yet Next button is wrong | Do not infer certain hasNext from size equaling limit |
| Only a few results needed yet lots of data loaded | Verify limit is applied in backend, not sliced after fetching |
| Switching Pageable to Limit breaks pages | Offset and Sort were dropped |
| Unexpected total metadata with Top and Page | Check limit/count semantics of the module and version |

A valid signature is only the first step. Test with data sharing primary sort keys, fewer than K elements, exactly K elements, and more than K elements to verify the actual contract.

Quantity limits do not replace tenant conditions or authorization checks. Nor do they automatically make a query fast if the backend still has to filter or sort a huge set before returning the leading elements.

## 12. Self-Check Exercises

### Exercise 1: Where Is Sort Already Located?

A query method accepts `(String tenantId, Pageable pageable, Sort sort)`. The caller promises to always pass an unsorted `Pageable`. Does that make the signature valid?

**Answer Hint:** No. Validation rules check special-parameter signatures, not promises about individual values. Construct a `Pageable` containing the needed `Sort`.

### Exercise 2: Guardrail Limit for Pages

To ensure page size never exceeds 100, should `Limit.of(100)` be added alongside `Pageable`?

**Answer Hint:** No. Validate or normalize page size before constructing `Pageable`. `Pageable` with `Limit` is an invalid combination for standard query methods.

### Exercise 3: Top and Limit

A method has `Top10` and a `Limit` parameter. Can you expect the framework to pick the smaller of the two bounds?

**Answer Hint:** No. Do not combine `Top`/`First` with `Limit`. Choose either a static limit or a dynamic limit.

### Exercise 4: Top and Pageable

Because `Top` with `Limit` is invalid, is `Top` with `Pageable` also always forbidden?

**Answer Hint:** No. Those are two different cases. `Top`/`First` can combine with `Pageable` in module-supported queries, though limit, offset, and total metadata semantics must be understood and verified.

### Exercise 5: Next Page Using Limit

A query uses a fixed `Sort` and `Limit` 20. Does calling it a second time automatically fetch elements 21 through 40?

**Answer Hint:** No. `Limit` does not carry an offset or cursor. `Pageable` or a store-supported continuation mechanism is needed.

### Exercise 6: Unlimited to Disable Conflict

A signature has `Pageable` and `Limit`. Does passing `Limit.unlimited()` avoid the conflict?

**Answer Hint:** No. The signature still contains two parameter kinds that cannot be combined. Fix the repository contract, not just the argument value.

## Key Takeaways

- `Pageable` already contains position, size, and `Sort`; do not add a separate `Sort` or `Limit` to the same query method.
- `Sort` and `Limit` can go together when supported by the store because they describe two distinct aspects.
- Each special parameter kind should appear at most once; resolve conflicts and application limits before calling the repository.
- `Top`/`First` does not go with a `Limit` parameter; combining with `Pageable` is a separate case that must be checked against the module.
- Quantity limits do not create page positions, `hasNext`, snapshots, or an authorization mechanism.
