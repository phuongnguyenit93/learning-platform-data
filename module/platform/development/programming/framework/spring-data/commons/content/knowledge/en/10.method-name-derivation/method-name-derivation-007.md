# Comparisons, Ranges, Strings, Collections, and Null by Store

## Lesson Objectives

Derived queries let you express conditions via method names, yet a keyword recognized at the Spring Data Commons layer does not mean every store supports it or executes it with the same semantics. Differences are especially significant for range boundaries, string matching, collection properties, and missing data.

After this lesson, you will be able to:

- Choose comparison keywords and supply the right number of parameters.
- Specify closed, open, and half-open intervals explicitly instead of relying on intuition about the name `Between`.
- Distinguish string matching, membership in an input set, and collection element checks.
- Distinguish `null`, empty strings, empty collections, and missing fields.
- Identify semantics that must be re-verified when moving query methods across stores.

## 1. Start from the Domain and Business Intent

Use a product model for illustration:

```text
Product
├── id: Long
├── tenantId: String
├── name: String
├── price: BigDecimal
├── stock: Integer
├── status: String
├── description: String
├── tags: Set<String>
└── createdAt: Instant
```

`tenantId` scopes data by the system's tenant unit. `description` may lack data; `tags` is a set of labels. This is a conceptual model: how relational entities, documents, monetary values, and collections are mapped must be configured per store.

A repository can start from the Commons abstraction:

```java
import java.math.BigDecimal;
import java.util.List;

import org.springframework.data.repository.Repository;

interface ProductRepository extends Repository<Product, Long> {

    List<Product> findByTenantIdAndPriceLessThan(
            String tenantId, BigDecimal upperExclusive);
}
```

The interface above does not by itself supply a connection or a store-independent query engine. You need a concrete module such as Spring Data JPA or Spring Data MongoDB along with appropriate mappings.

Before naming a method, write the intent as an expression:

```text
 tenantId = authorized tenant
 AND price < upper bound
```

Only then choose the keywords. Doing it in reverse easily leads to using familiar words like `Between` or `Containing` without clearly defining semantics.

## 2. Shared Keywords and Store Responsibilities

Commons provides the name-parsing infrastructure for keywords such as `LessThan`, `Between`, `Containing`, `In`, and `IsNull`. The storage module decides whether that condition is supported, which expression it translates into, and how data types are handled.

| Layer | Responsibility |
| --- | --- |
| Method name | Expresses properties, operators, and how conditions combine |
| Domain metadata | Identifies property types and mapped paths |
| Spring Data module | Translates conditions into store queries |
| Provider, driver, and backend | Performs comparisons, processes data, and chooses execution plans |

For example, `price` in the method name targets the domain property, not a SQL column name copied verbatim into the Java name. Even a Java `BigDecimal` needs mapping to an appropriate storage type to preserve values and comparisons.

The keyword tables in this lesson describe common forms. Apply them only after confirming that the store supports the corresponding operator, property type, and signature.

## 3. Equality, Inequality, and Ordering Comparisons

### 3.1. Equality Can Omit an Explicit Keyword

```java
List<Product> findByTenantIdAndStatus(
        String tenantId, String status);
```

A `Status` segment with no special operator normally expresses equality comparison. The forms `StatusIs` and `StatusEquals` also belong to the equality group in name parsing.

```java
List<Product> findByTenantIdAndStatusIs(
        String tenantId, String status);

List<Product> findByTenantIdAndStatusEquals(
        String tenantId, String status);
```

With a non-`null` value and store support, these three names express the same equality intent on property `status`. Handling of `null` arguments must be checked separately, because rules cannot be generalized across stores or between derived and declared queries.

### 3.2. Ordering Comparison Group

| Keyword | Intent with Valid Stored and Comparable Values | Condition Value Count |
| --- | --- | --- |
| `LessThan` | Less than, `<` | 1 |
| `LessThanEqual` | Less than or equal, `<=` | 1 |
| `GreaterThan` | Greater than, `>` | 1 |
| `GreaterThanEqual` | Greater than or equal, `>=` | 1 |
| `Before` | Before a point in time, commonly used with dates/times | 1 |
| `After` | After a point in time, commonly used with dates/times | 1 |
| `Not` or `IsNot` | Not equal to a value, per store semantics | 1 |

Examples:

```java
List<Product> findByTenantIdAndPriceGreaterThanEqual(
        String tenantId, BigDecimal minimum);

List<Product> findByTenantIdAndStockLessThanEqual(
        String tenantId, Integer threshold);

List<Product> findByTenantIdAndCreatedAtAfter(
        String tenantId, Instant instant);
```

The time example requires importing `java.time.Instant`. Variable names `minimum`, `threshold`, or `instant` help readers understand input roles, but do not alter the operator chosen in the method name.

### 3.3. Data Types Affect Results

Comparing prices stored as numeric types differs from comparing strings like `"100"` and `"20"`. Do not store numeric data as strings and expect comparison keywords to automatically switch to monetary semantics.

For time values, align on:

- The domain time type and the actual storage type.
- The time zone used to convert user requests into points in time.
- The precision retained by the backend, such as milliseconds or microseconds.

If timestamps are truncated or rounded during mapping, records near boundaries may fall outside the interval you expected from the initial Java values.

## 4. Value Ranges: Both Bounds Must Be Defined

Four common interval types:

| Notation | Condition |
| --- | --- |
| `[a, b]` | `a <= x AND x <= b` |
| `(a, b)` | `a < x AND x < b` |
| `[a, b)` | `a <= x AND x < b` |
| `(a, b]` | `a < x AND x <= b` |

Two queries differing only on whether boundary values are included can still create significant business discrepancies.

### 4.1. Do Not Treat `Between` as the Same Contract Across Every Store

Signature example:

```java
List<Product> findByTenantIdAndPriceBetween(
        String tenantId, BigDecimal lower, BigDecimal upper);
```

For the two-argument `Between` form, there is a classic difference:

| Module | Typical Translation | Meaning of Both Bounds |
| --- | --- | --- |
| Spring Data JPA | JPQL `between` condition | Inclusive of both bounds: `[lower, upper]` |
| Spring Data MongoDB | `$gt` and `$lt` conditions for the two-value form | Exclusive of both bounds: `(lower, upper)` |

This is why you should not copy a `Between` method to another store and only check that the application starts up. You need data sitting right on `lower` and `upper` to distinguish semantics.

Some modules also support `org.springframework.data.domain.Range` with open or closed bound information; for example, MongoDB has a mechanism accepting ranges for suitable derived queries. `Range` is a Commons abstraction, yet a signature taking `Range` is not automatically supported by every store. Do not replace two JPA arguments with a `Range` merely because that type exists on the classpath.

### 4.2. Use Explicit Operators for Half-Open Intervals

To retrieve products in `[minimum, maximum)`, express it explicitly:

```java
List<Product> findByTenantIdAndPriceGreaterThanEqualAndPriceLessThan(
        String tenantId,
        BigDecimal minimumInclusive,
        BigDecimal maximumExclusive);
```

The intent is:

```text
 tenantId = ?
 AND price >= minimumInclusive
 AND price < maximumExclusive
```

This method still requires the store to support the relevant operators, yet the name clearly states the boundary requirements.

### 4.3. Time Ranges Should Have an Explicit Contract

To retrieve products created on a business day, half-open intervals compose cleanly:

```java
List<Product> findByTenantIdAndCreatedAtGreaterThanEqualAndCreatedAtLessThan(
        String tenantId,
        Instant startInclusive,
        Instant endExclusive);
```

If the day is defined in a business time zone, convert the start of that day and the start of the next day in that time zone into two `Instant` values. There is no need to guess an "end-of-day" value with enough fractional-second digits for every backend.

Two consecutive days using `[d1, d2)` and `[d2, d3)` will not double-count a record at exactly `d2`. Bounds must be calculated from business requirements, not inferred automatically by auditing or the `createdAt` property name.

Validate `startInclusive < endExclusive` if that is the contract you want. The repository does not automatically swap two reversed bounds to fix bad input.

## 5. Strings: Equality, Patterns, Prefixes, and Substrings

### 5.1. Choose the Right Matching Kind

| Keyword | Intent |
| --- | --- |
| No operator, `Is`, `Equals` | Equals value |
| `StartingWith` | Starts with a string |
| `EndingWith` | Ends with a string |
| `Containing` | Contains substring, when the property is a string |
| `Like` | Pattern matching using the store's mechanism |
| `NotLike`, `NotContaining` | Negates the corresponding match form, if supported |
| `IgnoreCase` | Requests case-insensitive comparison for suitable properties |

Examples:

```java
List<Product> findByTenantIdAndNameStartingWith(
        String tenantId, String prefix);

List<Product> findByTenantIdAndNameContainingIgnoreCase(
        String tenantId, String fragment);

List<Product> findByTenantIdAndNameLike(
        String tenantId, String pattern);
```

`Containing` on a product name is not full-text search. It does not automatically perform tokenization, relevance ranking, Vietnamese accent-folding, or fuzzy matching.

### 5.2. Patterns Depend on the Query Language

In a JPA/JPQL context, `Like` uses pattern semantics where `%` matches a sequence of characters and `_` matches a single character. When searching literally for these characters, an appropriate escaping rule is required.

String derived queries such as `StartingWith`, `EndingWith`, and `Containing` in JPA have mechanisms to prepare values and escape wildcards for supported forms. Callers normally pass the literal text fragment to search for, without adding `%` themselves as they would when supplying a pattern to `Like`.

In MongoDB, string queries can be expressed via regular expressions; the module also has store-specific keywords such as `Regex`. Do not assume `%` and `_` have the same semantics as in JPQL when moving methods or inputs to MongoDB.

If you let users supply regex patterns, you are offering a different contract from literal substring search. Define the allowed pattern scope and acceptable processing cost.

### 5.3. Case-Insensitive Does Not Mean Accent-Insensitive

```java
List<Product> findByTenantIdAndNameIgnoreCase(
        String tenantId, String name);
```

`IgnoreCase` asks the store to perform an appropriate comparison. It does not automatically treat `"ca phe"` and `"cà phê"` as equal, nor decide how every Unicode variant is normalized.

Collation rules, upper/lowercase conversion expressions, storage types, and indexes can affect both results and performance. For multilingual data, use representative test pairs instead of testing only ASCII strings.

### 5.4. Empty Fragments Can Broaden Scope Unintentionally

A contains filter with an empty string can match a very broad set depending on how the store translates the query. If a search screen requires a minimum number of characters, enforce it at the request-handling layer before calling the repository.

An empty string `""`, a whitespace-only string, and `null` are three distinct inputs. Whether to trim or treat blank input as an omitted filter must be an explicit decision.

## 6. Membership in a Value Set with `In` and `NotIn`

### 6.1. `In` on a Scalar Property

```java
import java.util.Collection;

List<Product> findByTenantIdAndStatusIn(
        String tenantId, Collection<String> statuses);
```

If `statuses` is `{"ACTIVE", "DRAFT"}`, the intent is:

```text
 tenantId = ?
 AND status in {ACTIVE, DRAFT}
```

The elements of the set check a single `status` property on each product. This is not a requirement that a product simultaneously carry both statuses.

Pass a collection; do not concatenate statuses into a single string like `"ACTIVE,DRAFT"` expecting the repository to split it into two values. Stores may also support arrays or other argument forms; use signatures supported by your module.

### 6.2. `NotIn` Is Not a Simple Complement When Data Is Missing

```java
List<Product> findByTenantIdAndStatusNotIn(
        String tenantId, Collection<String> excludedStatuses);
```

With relational data, `NULL` follows three-valued logic. A row with `status IS NULL` is not automatically selected just because that status does not equal strings in the excluded list.

In MongoDB, `$nin` can also match documents missing the inspected field, such as when excluding a set of non-`null` status strings. Therefore, results of a negated derived query can differ from expectations formed from SQL.

If business logic requires "has a defined status and is not in the blocked set," express the existence/non-null requirement explicitly per store. Do not just change `In` to `NotIn` and assume missing data is handled uniformly.

### 6.3. Empty Input Collections and Null Elements

Decide clearly:

| Input | A Possible Business Contract Choice |
| --- | --- |
| Allowed status set is empty | No products match the condition |
| Excluded status set is empty | Do not apply the exclusion filter |
| Collection is `null` | Invalid request or indicates omitted filter, per design |
| Collection contains a `null` element | Handle explicitly or reject if status must be non-null |

These are application choices, not universal guarantees of all derived queries. A backend might reject an empty `IN` form generated by a provider, or have specific rules when expanding collections.

With SQL, adding `NULL` into a `NOT IN` list can prevent candidates from matching because the comparison result becomes unknown. Do not put `null` as a placeholder for "no status" in the input set expecting intuitive results.

Overly large input sets can also hit parameter limits or create expensive queries. Using a short keyword does not eliminate the actual size of the request.

## 7. Collection Properties Are a Different Problem

`Product.status` is a string, whereas `Product.tags` is a collection. The condition "status belongs to the input set of statuses" differs from "the tags collection contains an element."

### 7.1. JPA-Specific Example for a Mapped Collection

Suppose `tags` is validly mapped as a collection of values, such as via JPA's element collection mechanism. The following query forms have specific meanings when supported:

```java
List<Product> findByTenantIdAndTagsContaining(
        String tenantId, String tag);

List<Product> findByTenantIdAndTagsIsEmpty(String tenantId);

List<Product> findByTenantIdAndTagsIsNotEmpty(String tenantId);
```

| Condition | Meaning in This JPA Collection Context |
| --- | --- |
| `TagsContaining(tag)` | Collection contains an element matching `tag` |
| `TagsIsEmpty` | Collection has no elements |
| `TagsIsNotEmpty` | Collection has at least one element |

`Containing` here is a collection membership check. It does not check whether a tag element contains that substring.

For instance, if a tag is `"spring-data"`, checking membership for `"spring"` does not automatically match a substring inside the tag.

### 7.2. Documents and Arrays Require Checking Store Semantics

In MongoDB, a field can be an array. Operators like `$in` can match when the array has an element belonging to the input set. This is document-query semantics, not proof that every derived query name on collections is interpreted identically by JPA and MongoDB.

Distinguish at least three requirements:

1. Contains at least one element from the input set.
2. Contains all input elements.
3. The entire collection equals the input set under a specific rule.

Do not infer the second or third requirement from the `In` keyword. When a method name cannot express the requirement clearly or the store does not support the needed form, move to a declared query or an appropriate query API/custom fragment.

`IsEmpty` must also be evaluated by property type and store. A keyword used for collections does not automatically become a way to check empty strings; in documents, a missing field, a null field, and an empty array are also distinct states.

## 8. `null`, Non-Existent, Empty, and Blank

### 8.1. States That Must Not Be Equated

| State | Example |
| --- | --- |
| Null value | `description = null` |
| Empty string | `description = ""` |
| Blank string | `description = "   "` |
| Empty collection | `tags = []` |
| Missing field | Document does not have the `description` key |

A relational column has no concept of a row's "key not existing" like a flexible document does. Conversely, in a document store, both null and a missing field may map to `null` in a regular Java object. Mapping to the same Java value does not make the underlying stored states identical.

### 8.2. Explicit Null Conditions

```java
List<Product> findByTenantIdAndDescriptionIsNull(String tenantId);

List<Product> findByTenantIdAndDescriptionIsNotNull(String tenantId);
```

These conditions do not need an extra `description` argument, because `IsNull` and `IsNotNull` already express the check.

Compare two representative stores:

| Context | Typical Null Condition | Notable Semantics |
| --- | --- | --- |
| JPA with mapped column | `IS NULL` | Column holds SQL null |
| MongoDB | Equality-to-null condition on field | Can match both null values and missing fields |
| MongoDB with non-null condition | `$ne: null` form | Targets fields that exist and hold a non-null value |

If you need to strictly distinguish "field present with null" from "field missing," use store-specific conditions, such as existence and type checks via a supported query mechanism. Do not treat `IsNull` as an abstraction preserving that distinction across all backends.

### 8.3. A Null Argument in Equality Is Not a Universal Optional Filter

Consider:

```java
List<Product> findByTenantIdAndDescription(
        String tenantId, String description);
```

In JPA derived queries, a `null` argument for this equality form is translated into an `IS NULL` condition. It does not mean omitting the description filter and returning all products for the tenant.

Nor does that behavior carry over unchanged to a hand-written JPQL query containing `p.description = :description`. In a declared query, passing `null` to an equality comparison does not automatically rewrite the query to `IS NULL` or drop the filter.

If the interface allows skipping the description filter, express that choice in the query-building layer or in repository method selection. Query by Example or other dynamic query APIs have their own null rules and are only options when both the store and business rules fit.

### 8.4. Negation Must Account for Missing Data

Do not assume:

```text
Result set of Not(X) = all data except the results of X
```

In SQL, null affects condition logic. In document stores, missing data and negation operator rules can also change what matches.

If the business rule states "products that have a description and whose description differs from X," express the "has a description" part explicitly under the required semantics. The word `Not` does not replace a business decision about missing data.

## 9. Combining Conditions While Keeping Tenant Scope Intact

A long name can be syntactically valid yet fail to express the intended logical grouping:

```java
List<Product> findByTenantIdAndNameContainingOrDescriptionContaining(
        String tenantId, String namePart, String descriptionPart);
```

The `Or` and `And` grouping here corresponds to:

```text
(tenantId = ? AND name contains ?) OR description contains ?
```

The description branch is not constrained by tenant as usually required:

```text
 tenantId = ? AND (name contains ? OR description contains ?)
```

When you need parentheses, multiple optional conditions, or hard-to-read combinations, declared queries or custom implementations express them much more clearly. Do not stretch method names merely to keep everything in a derived query.

Also derive the tenant from an authorized context. Having the right comparison keyword does not validate whether the caller is allowed to pass that tenant value.

## 10. Choosing a Derived Query vs. Another Mechanism

| Need | Suitable Approach |
| --- | --- |
| A few equality, comparison, or set conditions | Derived query, if supported by the store |
| Range with explicit bounds and readable name | Explicit comparison operators or store-supported range abstraction |
| Many optional filters | Dynamic query API, Query by Example when capable, or custom fragment |
| Need to distinguish null from missing field in documents | Store-specific condition |
| Collection requiring all elements, element counts, or complex logic | Declared query or suitable query API |
| Full-text search, ranking, or linguistic processing | Store search features and corresponding indexes |
| Need consistent semantics when switching backends | Define business contract, implement per store, and verify edge cases |

Switching to a declared query does not make a query automatically right; the benefit is expressing structure and specific operators clearly. Accurate mapping, binding, and result contracts are still required.

Pagination, sorting, and projections are separate dimensions of query methods. They cannot fix a `Between` condition with wrong bounds or an unintended `IsNull`. Likewise, auditing that populates creation timestamps does not choose the query time window for you.

## 11. Complete Requirement Analysis Example

Requirement for a management screen:

> Retrieve products for the current tenant, priced from 100,000 to under 500,000, in one of the selected statuses, and created within the reporting period.

First, express the conditions independently of method names:

```text
 tenantId = current tenant
 AND price >= 100000
 AND price < 500000
 AND status in selected statuses
 AND createdAt >= startInclusive
 AND createdAt < endExclusive
```

Next, decide the edge cases:

- Does selecting no statuses mean zero results or skipping the status filter?
- Which time zone defines the reporting period?
- Are products missing a price or creation timestamp considered valid data?
- Do filters toggle optionally per request?

You could chain keywords into a very long derived query, yet if multiple conditions are optional, a dynamic query implementation is usually easier to express and maintain. Choose an API available in your actual module; a JPA-specific abstraction will not automatically work for MongoDB.

After picking the implementation, add sorting and pagination per the screen's contract. They bound the returned data without changing the semantics of the defined filters.

## 12. Test Data Cases to Verify Semantics

| Group | Data That Distinguishes Behavior |
| --- | --- |
| Numeric comparison | Values just below, equal to, and just above the threshold |
| Range | Exact values at both bounds, inside, and outside the range |
| Time | Exact start instant, exact end instant, and timestamps near backend precision limits |
| Strings | Differing case, diacritics, empty string, whitespace, and wildcard characters |
| `In` / `NotIn` | Values inside the set, outside the set, null, empty set, and set containing null |
| Collection property | Zero elements, one matching element, multiple elements, and substring-only match of a tag |
| Missing document data | Missing field, null field, and empty array |
| Tenant scope | Two tenants having products with the same name, status, or price |

These cases expose differences that a single "happy path" record cannot reveal. When switching stores, keep the expected contract at the business level and re-test edge cases rather than merely keeping the method name unchanged.

A valid name also does not guarantee performance. Observe actual queries, selectivity, indexes, `In` set sizes, string matching, and pagination cost on your backend.

## 13. Self-Check Exercises

### Exercise 1: Choosing Price Range Bounds

The requirement is to retrieve products priced from 100 to under 200. Is `findByPriceBetween(100, 200)` enough to guarantee that contract across both JPA and MongoDB?

**Answer Hint:** No. The two-value `Between` form differs in boundary inclusivity between the two illustrated modules. You can express `PriceGreaterThanEqualAndPriceLessThan` explicitly, then verify store support and proper mapping.

### Exercise 2: String Comparison vs. Collection Membership

The domain has `name: String` and `tags: Set<String>`. In a properly mapped JPA context, do `NameContaining("spring")` and `TagsContaining("spring")` perform the same kind of check?

**Answer Hint:** No. The first looks for a substring inside the name. The second checks collection membership and does not search for substrings inside each tag.

### Exercise 3: Empty Set

The user selects no statuses, and the business rule states that means no products match. Should you omit the status condition and run the remaining query?

**Answer Hint:** No, because doing so widens results contrary to the contract. You can return an empty result set at the appropriate layer instead of sending an empty `In` with unverified backend behavior.

### Exercise 4: Null and Missing Fields

Two MongoDB documents have `description: null` and no `description` field respectively. Can you use an equality-to-null condition to guarantee selecting only the first document?

**Answer Hint:** No. An equality-to-null condition can match both states. Store-specific conditions are needed to distinguish an existing field from a null value as required.

### Exercise 5: Optional Filter

A JPA derived query has an equality condition on `description`. Does passing `null` automatically skip this condition?

**Answer Hint:** No. With the derived equality form shown in this lesson, it is translated into a null check. To omit the filter, express it via method selection or an appropriate query-building mechanism.

### Exercise 6: Consecutive Reporting Days

Why is the interval `[start of day, start of next day)` more convenient than constructing an end-of-day timestamp with many fractional-second digits?

**Answer Hint:** It states bounds clearly, chains consecutive intervals without overlap, and avoids guessing the backend's end-of-day precision. Both timestamps must be computed in the business time zone and converted to the stored time type.

## Key Takeaways

- Choose keywords only after writing out the expression and business contract clearly.
- `Between` does not guarantee identical boundary rules across every store; explicit operators help express the intended interval.
- String containment, collection membership, and membership in an input set are distinct requirements.
- `null`, missing fields, empty strings, and empty collections must be distinguished intentionally.
- Commons supplies the abstraction; the module, mapping, and backend determine exact support levels and execution semantics.
