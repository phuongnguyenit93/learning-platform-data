# Specification and Composing Search Conditions

In **Declarative Programming**, object queries can be described by conditions specifying which objects match a requirement. As search criteria grow, combining multiple `if` expressions or rewriting filters in many places easily produces duplicated, hard-to-test logic. **Specification** solves this problem by encapsulating a rule into a nameable, reusable unit that can be combined with other rules.

A Specification answers the question: **does this object satisfy the condition?** For example, a product is considered a match if it is active, belongs to the books category, is in stock, and has a price within budget. Each condition can be represented individually; the final query is constructed by composing those conditions with `AND`, `OR`, or `NOT`.

```mermaid
flowchart TD
    A[Object to evaluate] --> B[Specification: active]
    A --> C[Specification: matching category]
    A --> D[Specification: price within budget]
    A --> E[Specification: in stock]
    B --> F[AND: compose conditions]
    C --> F
    D --> F
    E --> F
    F --> G{Object satisfies specification?}
    G -->|Yes| H[Keep in result]
    G -->|No| I[Exclude from result]
```

Specification fits declarative thinking because the code describes the criteria to satisfy, while the site applying the criteria decides how to iterate over objects or translate the conditions into a query for the data source.

## 1. From Scattered Conditions to Specifications

Suppose a retail application needs to search for products matching these criteria:

- The product is currently active for sale.
- The product belongs to a category selected by the user.
- The price does not exceed the budget.
- Stock quantity is greater than 0.
- The product name contains a search keyword if the user entered one.

We could write the conditions directly:

```java
List<Product> result = products.stream()
    .filter(Product::isActive)
    .filter(product -> product.getCategory().equals("books"))
    .filter(product -> product.getPrice().compareTo(maxPrice) <= 0)
    .filter(product -> product.getStock() > 0)
    .filter(product -> product.getName().contains(keyword))
    .collect(Collectors.toList());
```

This style works when the query is simple. However, when rules such as "active", "in stock", or "price within budget" appear across multiple screens, they get copied easily. Copied versions can gradually diverge: one place forgets to check stock, another handles null names differently, and another uses a different price threshold.

We can encapsulate each rule as a Specification:

```java
Specification<Product> active = product -> product.isActive();
Specification<Product> inStock = product -> product.getStock() > 0;
Specification<Product> withinBudget = product ->
    product.getPrice().compareTo(maxPrice) <= 0;
```

Then compose them into a larger specification:

```java
Specification<Product> searchableProduct = active
    .and(inStock)
    .and(withinBudget);
```

When rules are named, readers can understand the query's purpose without re-reading every implementation detail at every call site.

## 2. The Specification Model

In its simplest form, a Specification is a predicate that takes an object and returns `true` if the object satisfies the condition:

\[
S(x) \in \{true, false\}
\]

Where `S` is the Specification and `x` is the candidate object being evaluated. The result set of a query over a set of objects `D` is:

\[
Result = \{x \in D \mid S(x) = true\}
\]

In Java, a functional interface can be defined as follows:

```java
@FunctionalInterface
public interface Specification<T> {
    boolean isSatisfiedBy(T candidate);
}
```

`T` is the type of object checked by the Specification. `isSatisfiedBy` directly expresses the question "does the candidate satisfy the specification?". Thanks to `@FunctionalInterface`, Specifications can be created using lambdas or method references.

Example:

```java
Specification<Product> active = Product::isActive;
Specification<Product> expensive = product ->
    product.getPrice().compareTo(new BigDecimal("1000000")) > 0;
```

These two variables are distinct function objects. They can be passed into services, reused across multiple queries, or combined with other specifications.

## 3. Composing with AND

The `AND` operation creates a new Specification that is satisfied only when both component Specifications are satisfied:

\[
(A \land B)(x) = A(x) \land B(x)
\]

Default methods can be added to the interface:

```java
import java.util.Objects;

@FunctionalInterface
public interface Specification<T> {
    boolean isSatisfiedBy(T candidate);

    default Specification<T> and(Specification<T> other) {
        Objects.requireNonNull(other, "other specification");
        return candidate ->
            this.isSatisfiedBy(candidate) && other.isSatisfiedBy(candidate);
    }
}
```

The `&&` operator in Java short-circuits: if the left operand is `false`, the right operand is not invoked. Thus, `A.and(B)` evaluates `B` only when `A` is true.

Example with products:

```java
Specification<Product> active = Product::isActive;
Specification<Product> inStock = product -> product.getStock() > 0;
Specification<Product> priceAtMost = product ->
    product.getPrice().compareTo(new BigDecimal("500000")) <= 0;

Specification<Product> purchasable = active
    .and(inStock)
    .and(priceAtMost);
```

`purchasable` is true only when the product is active, in stock, and priced at most 500,000. Additional conditions can be chained by calling `and` further.

## 4. Composing with OR

The `OR` operation creates a new Specification satisfied when at least one component specification is satisfied:

\[
(A \lor B)(x) = A(x) \lor B(x)
\]

Implementation in Java:

```java
default Specification<T> or(Specification<T> other) {
    Objects.requireNonNull(other, "other specification");
    return candidate ->
        this.isSatisfiedBy(candidate) || other.isSatisfiedBy(candidate);
}
```

The `||` operator also short-circuits: if the left operand is `true`, the right operand is not invoked.

For example, the user wants to find products belonging to either books **or** stationery:

```java
Specification<Product> books = product ->
    "books".equals(product.getCategory());

Specification<Product> stationery = product ->
    "stationery".equals(product.getCategory());

Specification<Product> selectedCategories = books.or(stationery);
```

When mixing `AND` with `OR`, use parentheses to make condition grouping explicit. For example, "active, in stock, and belonging to books or stationery" means:

```java
Specification<Product> selected = active
    .and(inStock)
    .and(books.or(stationery));
```

Corresponding logic:

\[
Active \land InStock \land (Books \lor Stationery)
\]

If written as `active.and(inStock).and(books).or(stationery)`, the result carries a different meaning:

\[
(Active \land InStock \land Books) \lor Stationery
\]

In the second form, every stationery item is accepted even if discontinued or out of stock. Grouping parentheses are part of the query's meaning.

## 5. Composing with NOT

The `NOT` operation inverts the result of a Specification:

\[
(\neg A)(x) = \neg A(x)
\]

Implementation:

```java
default Specification<T> not() {
    return candidate -> !this.isSatisfiedBy(candidate);
}
```

For example, finding products not belonging to the books category:

```java
Specification<Product> notBooks = books.not();
```

Or finding active products that are not yet marked as featured:

```java
Specification<Product> activeAndNotFeatured = active
    .and(featured.not());
```

`NOT` must be used carefully when data contains missing values. In Java, a boolean predicate usually has two outcomes `true` or `false`; in SQL, conditions can also produce `UNKNOWN` due to `NULL`. Therefore, negating a Java expression does not automatically equal SQL `NOT` if nullability rules differ.

## 6. A More Complete Specification Interface

All three operations can be combined into a small interface:

```java
import java.util.Objects;

@FunctionalInterface
public interface Specification<T> {
    boolean isSatisfiedBy(T candidate);

    default Specification<T> and(Specification<T> other) {
        Objects.requireNonNull(other, "other specification");
        return candidate ->
            this.isSatisfiedBy(candidate) && other.isSatisfiedBy(candidate);
    }

    default Specification<T> or(Specification<T> other) {
        Objects.requireNonNull(other, "other specification");
        return candidate ->
            this.isSatisfiedBy(candidate) || other.isSatisfiedBy(candidate);
    }

    default Specification<T> not() {
        return candidate -> !this.isSatisfiedBy(candidate);
    }
}
```

The contract here assumes `candidate` is non-`null`; if the system allows checking null objects, define the behavior clearly in a wrapper layer or within each Specification. Avoid letting each specification handle null inconsistently.

A Specification can be:

- **Atomic specification:** a small condition such as `active`, `inStock`, `priceAtMost`.
- **Composite specification:** an expression built by combining multiple smaller specifications.
- **Business specification:** a named business rule reflecting domain language, such as `eligibleForDiscount` or `canBePublished`.

When reused frequently, name business specifications rather than leaving the full condition inside a long lambda chain.

## 7. Complete Example: Building a Product Query

Suppose the application has a `Product` class with `isActive()`, `getCategory()`, `getPrice()`, `getStock()`, and `getName()`. We build atomic specifications:

```java
static Specification<Product> active() {
    return Product::isActive;
}

static Specification<Product> inCategory(String category) {
    String expected = Objects.requireNonNull(category).trim();
    return product -> expected.equalsIgnoreCase(product.getCategory());
}

static Specification<Product> priceAtMost(BigDecimal maxPrice) {
    BigDecimal limit = Objects.requireNonNull(maxPrice);
    return product -> product.getPrice() != null
        && product.getPrice().compareTo(limit) <= 0;
}

static Specification<Product> inStock() {
    return product -> product.getStock() > 0;
}

static Specification<Product> nameContains(String keyword) {
    String term = Objects.requireNonNull(keyword)
        .trim()
        .toLowerCase(Locale.ROOT);

    return product -> term.isEmpty()
        || (product.getName() != null
            && product.getName().toLowerCase(Locale.ROOT).contains(term));
}
```

Several decisions are expressed clearly in these methods:

- Search parameters are validated and normalized before creating the Specification.
- A null price is not considered within budget.
- An empty keyword means no filtering by name.
- Name matching is case-insensitive using `Locale.ROOT` rules.

From the small specifications, build the complete query:

```java
Specification<Product> searchSpec = active()
    .and(inCategory("books"))
    .and(priceAtMost(new BigDecimal("500000")))
    .and(inStock())
    .and(nameContains("java"));

List<Product> matches = products.stream()
    .filter(searchSpec::isSatisfiedBy)
    .collect(Collectors.toList());
```

Reading `searchSpec` reads like a descriptive sentence: active products, in the books category, priced at most 500,000, in stock, and with names containing "java". This style is usually easier to verify than a large conditional expression duplicated across multiple classes.

## 8. Queries with Optional Conditions

Search screens often have many optional fields: category, minimum price, maximum price, status, keyword. Users might fill in only a few fields. We can start with a neutral always-true specification and then append provided conditions.

```java
Specification<Product> spec = product -> true;

if (category != null && !category.trim().isEmpty()) {
    spec = spec.and(inCategory(category));
}

if (minPrice != null) {
    spec = spec.and(product -> product.getPrice() != null
        && product.getPrice().compareTo(minPrice) >= 0);
}

if (maxPrice != null) {
    spec = spec.and(priceAtMost(maxPrice));
}

if (onlyAvailable) {
    spec = spec.and(inStock());
}
```

This is how a query is constructed from user-selected filters. The specification `product -> true` acts as the identity element for `AND`: `true AND A` is equivalent to `A`.

If the UI allows selecting multiple category values, create an `OR` group:

```java
Specification<Product> categorySpec = inCategory("books")
    .or(inCategory("stationery"));

spec = spec.and(categorySpec);
```

Extract condition groups into named variables once the expression starts getting long. This reduces logical precedence mistakes and makes each group easy to test independently.

## 9. In-Memory Specifications vs. Database Specifications

A crucial point is that **not every Specification can be automatically translated into SQL**. The `isSatisfiedBy(T)` interface above executes Java code on each object already loaded in memory. If the application loads a million products and filters them with a Stream, all of the data may have traveled across the network and been instantiated as objects before filtering.

There are two common implementation approaches:

| Approach | How It Works | Best Suited When |
|---|---|---|
| In-memory predicate | Calls `isSatisfiedBy` on each object | Small datasets, objects already in memory, or application-layer-only rules |
| Query-translatable specification | Represents conditions as an expression tree / Criteria for database execution | Large datasets requiring indexes, joins, filtering, and pagination at the source |

For databases, a Specification usually needs an interpretable structure, such as an AST (abstract syntax tree), or must use an ORM Criteria API. Conceptual example with JPA Criteria:

```java
// Illustrates how a specification is translated into a database predicate.
return (root, query, builder) -> builder.and(
    builder.isTrue(root.get("active")),
    builder.equal(root.get("category"), "books"),
    builder.gt(root.get("stock"), 0)
);
```

Here, the lambda does not run against each loaded `Product`. It constructs a Criteria expression for the provider to translate into a query. Some libraries such as Spring Data JPA provide a `Specification<T>` interface with a similar contract. Exact APIs depend on the framework and version.

If you need the same concept for both in-memory and database evaluation, design a structured condition model or two adapters sharing the same semantics. Do not assume an arbitrary Java lambda can be accurately translated into SQL: a lambda may invoke external services, depend on external state, call arbitrary methods, or contain logic the database cannot express.

## 10. Corresponding SQL and the NULL Issue

The product specification in the example above can correspond to the SQL query:

```sql
SELECT id, name, category, price, stock
FROM products
WHERE active = TRUE
  AND category = :category
  AND price <= :max_price
  AND stock > 0
  AND LOWER(name) LIKE :name_pattern;
```

Parameters `:category`, `:max_price`, and `:name_pattern` should be bound as parameters to avoid concatenating input strings into SQL. For the keyword `java`, `:name_pattern` is typically `%java%`; if users can enter `%` or `_` wildcards, escape them according to database rules when literal substring matching is intended. Parameter binding both protects the query and helps the database reuse execution plans under suitable conditions.

However, note the semantic differences between Java and SQL:

- Java `boolean` has two values `true` and `false` (excluding nullable boxed `Boolean`).
- SQL conditions can return `TRUE`, `FALSE`, or `UNKNOWN` when expressions involve `NULL`.
- `NOT UNKNOWN` remains `UNKNOWN`; rows whose `WHERE` condition evaluates to `UNKNOWN` are excluded.
- `price <= :max_price` is not true when `price` is `NULL`; the query does not return that row.
- `NOT (active = TRUE)` is not necessarily identical to `active = FALSE` if `active` allows `NULL`.

Therefore, if an in-memory Specification treats null as false, the database query must be designed to produce the same result set. If the two places handle null differently, the same query can return different results when run on a collection versus on a database.

## 11. Boolean Algebra and Composition Rules

Specifications are grounded in Boolean algebra. Useful rules when reading and simplifying expressions include:

| Rule | Expression | Meaning |
|---|---|---|
| AND commutativity | `A AND B = B AND A` | Swapping two conditions does not alter pure logical results |
| OR commutativity | `A OR B = B OR A` | Swapping two OR branches does not alter pure logical results |
| AND associativity | `(A AND B) AND C = A AND (B AND C)` | AND conditions can be regrouped |
| OR associativity | `(A OR B) OR C = A OR (B OR C)` | OR conditions can be regrouped |
| Distributivity | `A AND (B OR C) = (A AND B) OR (A AND C)` | Logical grouping can be transformed |
| Double negation | `NOT (NOT A) = A` | Negating twice restores the original condition |
| AND identity | `A AND TRUE = A` | An always-true condition does not change the result |
| OR identity | `A OR FALSE = A` | An always-false condition does not change the result |

These identities describe logical results. If predicates have side effects, throw exceptions, or depend on mutable state, changing evaluation order becomes observable. Therefore, filtering Specifications should favor pure, deterministic, side-effect-free functions.

## 12. A Specification Is Not Synonymous with an SQL Query

A Specification describes **a domain business condition**. A query object or repository query can describe **how to retrieve data** from a specific source. The two concepts can cooperate but should not be conflated.

For example:

- `EligibleForDiscount` describes whether a product/customer qualifies for a discount.
- `ProductSearchQuery` can contain a keyword, current page, page size, and sort order.
- The repository is responsible for translating criteria into a database query, applying pagination, and returning data.

A search query can combine multiple Specifications alongside presentation parameters such as `page`, `size`, and `sort`. Do not cram every data-access detail into a Specification if it is not a boolean predicate over an object.

## 13. Organizing Specifications in an Application

Several organizational principles keep specifications maintainable:

1. **Name using domain language:** use `isPurchasable`, `isEligibleForDiscount`, `belongsToRegion` instead of `check1`, `conditionA`.
2. **Keep each specification focused:** an atomic Specification should express one clear rule.
3. **Pass parameters at specification creation:** create `priceAtMost(limit)` rather than reading mutable global variables.
4. **Normalize search inputs:** trim strings, normalize casing, and validate price ranges and date/time rules before composing.
5. **Specify null semantics explicitly:** define which candidates, attributes, and parameters may be null, and what null means.
6. **Separate security rules:** tenant scope, access permissions, and row-level policies must be enforced mandatorily in a trusted layer, never relying on optional UI filters.
7. **Do not perform writes inside a Specification:** checking conditions should be pure; updating records, sending notifications, or placing orders belongs in a separate business step.

For dynamic queries, a builder can collect optional conditions and compose a final Specification. The builder manages parameters and grouping structure; the Specification expresses condition logic.

## 14. Performance and Limitations

When applying a Specification in memory, every object must be checked. With `N` objects and `K` simple conditions, cost is typically proportional to the number of evaluations, roughly `O(N × K)`. Short-circuiting via `AND`/`OR` avoids calling trailing predicates, but the entire list must still be scanned if all matches are needed.

Against a database, a specification translated to SQL can leverage indexes, joins, partition pruning, and pagination. Effectiveness still depends on how conditions are expressed, statistics, selectivity, and execution plans. For instance, `LOWER(name) LIKE '%java%'` may not use a standard B-tree index without a functional index or suitable search strategy.

Limitations to keep in mind:

- Overly granular Specifications composed across too many layers can be hard to debug without a way to inspect the final structure.
- Arbitrary lambdas cannot be automatically converted into database queries.
- Rules depending on external services slow down queries and cannot be pushed down.
- Broad `OR` conditions can cause the database to pick inefficient execution plans.
- Pagination must happen at the data source before loading all results; otherwise total page counts can be wrong and memory wasted.
- Result caching must account for parameter stability and underlying data changes; the Specification may stay the same while results change as data mutates.

Use execution plans and empirical metrics rather than assuming Specifications automatically speed up queries. The primary goal of the pattern is organizing and composing rules clearly; performance tuning belongs at the appropriate execution layer.

## 15. Testing Specifications

Specifications have the advantage of being independently testable before being composed into larger queries. For each atomic specification, test satisfying objects, non-satisfying objects, and edge cases.

Example testing `priceAtMost`:

```java
@Test
void acceptsPriceAtLimit() {
    Product product = productWithPrice("500000");
    Specification<Product> spec = priceAtMost(new BigDecimal("500000"));

    assertTrue(spec.isSatisfiedBy(product));
}

@Test
void rejectsPriceAboveLimit() {
    Product product = productWithPrice("500001");
    Specification<Product> spec = priceAtMost(new BigDecimal("500000"));

    assertFalse(spec.isSatisfiedBy(product));
}
```

Beyond testing individual conditions, test composition:

- `A.and(B)` is true when both A and B are true.
- `A.or(B)` is true when at least one condition is true.
- `A.not()` inverts A's result.
- Grouped parentheses `A.and(B.or(C))` match the expected truth table.
- Optional conditions are omitted when the user leaves corresponding fields blank.
- Null data, boundary prices, negative prices, empty strings, and casing are handled according to documented rules.

If two adapters exist—one in-memory and one translating to SQL/Criteria—use the same test dataset and compare the returned ID sets. This reveals semantic discrepancies between Java and the database, particularly around null handling, collation, timestamps, and numeric comparisons.

## 16. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| A Specification is just a lambda expression | A lambda can implement a Specification, but the pattern also emphasizes naming, reuse, and composing business rules. |
| `AND`, `OR`, `NOT` are just stringing conditions together | They construct logical structure; parentheses placement defines query meaning. |
| Every Java Specification can be converted into SQL | In-memory predicates and database query expressions are two distinct execution models. |
| Stream filtering is always equivalent to database filtering | Differences arise around `NULL`, collation, numeric types, timestamps, and data loaded at different points in time. |
| Security conditions can be toggled by users like search filters | Tenant scope and access permissions must be enforced mandatorily in a trusted layer. |
| Composing multiple Specifications always improves performance | The pattern improves structure and reusability; performance depends on the engine and execution plan. |
| Predicates can log or call arbitrary APIs | Side effects make reordering, short-circuiting, and repeated evaluation unpredictable. |

## 17. Self-Check Questions

A store wants to find products that are active, in stock, priced between 100,000 and 500,000, and belong to the books or stationery category. Users may also enter an optional product name keyword.

Design the atomic Specifications and compose the query as required. Then answer:

- Why must `(Books OR Stationery)` be grouped before ANDing with the in-stock and price-range conditions?
- If the keyword is blank, how should the name-search specification behave?
- If a product's price is `null`, should the product be considered within the price range?
- If running the predicate on an in-memory collection, how does the cost differ from pushing the conditions down to the database?
- Which differences between Java and SQL must be checked so both execution modes return identical results?
- Where should tenant and access-control conditions be composed so users cannot bypass them?

By representing each search criterion as a named Specification and combining them with `AND`, `OR`, and `NOT`, we build flexible object queries while keeping business logic readable. An engine or repository can then evaluate the specification in memory or translate the condition structure to an appropriate data source, provided semantics are preserved.
