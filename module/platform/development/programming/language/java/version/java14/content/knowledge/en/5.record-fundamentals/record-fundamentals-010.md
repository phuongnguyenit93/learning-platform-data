# Choosing Records for Query Results, Parameters, and Intermediate Data

## 1. Selection Rule: Records Describe Data with a Fixed Structure

In modern Java, `record` fits well when you need a **data value with a clear name and types**, typically constructed once and passed across layers or processing steps. Three common use cases are:

1. **Query results**: encapsulating the exact columns/fields a screen, API, or business operation needs.
2. **Query/operation parameters**: grouping conditions that travel together into one object, with optional validation at creation time.
3. **Intermediate data**: holding temporary values (e.g., a scored item, a key-and-total pair, a parse result) inside a processing pipeline to avoid `Object[]` or parallel lists.

Records became a permanent feature in **Java 16** and are used directly on **Java 17+** without `--enable-preview`. In this lesson, examples run on Java 17 or later and focus on usages still applicable in modern Java.

A record:

~~~java
record ProductView(long id, String title, java.math.BigDecimal price) {}
~~~

automatically gets a constructor accepting `id`, `title`, `price`; `private final` component fields; `id()`, `title()`, `price()` accessors; and `equals()`, `hashCode()`, `toString()` generated from its components. No setters are auto-generated.

**Key point:** a record represents a *fixed-structure data carrier* with **shallowly immutable** semantics, not deep immutability by default. It **does not replace** every class, entity, or domain object with a lifecycle or evolving state.

## 2. Decision Table by Data Role

| Role | A Record Fits When | Consider Another Type When |
| --- | --- | --- |
| Query result / projection DTO | Only a specific subset of fields is needed, read-focused data, clear mapping; no entity state tracking needed | Object must be tracked by an ORM, updated, lazy-loaded, or has its own identity/lifecycle |
| Query / command parameter | A group of conditions travels together, clear contract, validatable at construction, mostly read afterward | Needs a multi-step mutable builder, highly dynamic parameter sets, or an object with long-lived state and behavior |
| Intermediate data | Need to bundle temporary fields of a computation, sort, grouping, or transformation step; short-lived | Fields must be mutated individually in a loop, temporary shape holds only one value, or a dedicated type is unwarranted |

Record names should clearly convey **meaning**: `ProductSummary`, `SearchFilter`, `ScoredCandidate` are better than vague names like `Data` or `Result1`. Each record should express **one cohesive data contract**; do not lump unrelated parameters together merely to shrink method parameter counts.

## 3. Records for Query Results: Fetching Exactly the Needed Data

Suppose a product table has many columns: ID, title, price, stock count, supplier, update timestamp, internal metadata. The listing page only needs **ID, title, and price**.

Rather than returning the entire entity or all columns, create a projection:

~~~java
import java.math.BigDecimal;

public record ProductSummary(long id, String title, BigDecimal price) {}
~~~

This is a **standalone type-declaration example**; save as `ProductSummary.java` if compiling separately. Each result has a clear structure:

~~~java
ProductSummary item = new ProductSummary(
    101L, "Java Fundamentals", new BigDecimal("39.00")
);
System.out.println(item.title()); // Java Fundamentals
~~~

Benefits:

- **Select only the needed data**: projections separate display/processing data from storage models. Sensitive or unnecessary columns do not leak into payloads by default.
- **Transparent API**: `item.price()` has type `BigDecimal`; avoids `Object[]` where you have to remember index 0/1/2 and cast at runtime.
- **Compile-time checked contract**: calling a constructor with missing fields or wrong types is caught early.
- **Easy value comparison and testing**: `equals/hashCode` are derived from components; suitable for read snapshots when components also have desired equality semantics.

**Do not equate a projection DTO with a persistence entity.** In standard JPA, entities generally need a suitable no-argument constructor, cannot be `final`, and have a lifecycle managed by the persistence context; records are implicitly `final` and have canonical constructors matching their components. Use records as query **result types**, rather than blindly turning JPA entities into records. Mapping from entities to DTOs can use constructors, mappers, JDBC, or framework projection mechanisms.

If results differ per view (for example, a list view needs 3 fields while a detail page needs 8 more), it is usually better to define **two purpose-built records** than one giant record full of unused or often-`null` fields.

## 4. Records for Parameters: Grouping Criteria and Checking Contracts

A search operation might accept `keyword`, `minPrice`, and `limit`. Many loose parameters are easy to pass in the wrong order (especially parameters of the same type) and hard to extend.

Records let you bundle them:

~~~java
import java.math.BigDecimal;
import java.util.Locale;
import java.util.Objects;

record ProductFilter(String keyword, BigDecimal minPrice, int limit) {
    ProductFilter {
        keyword = Objects.requireNonNull(keyword, "keyword")
                .strip()
                .toLowerCase(Locale.ROOT);
        minPrice = Objects.requireNonNull(minPrice, "minPrice");

        if (keyword.isBlank()) {
            throw new IllegalArgumentException("keyword must not be blank");
        }
        if (minPrice.signum() < 0) {
            throw new IllegalArgumentException("minPrice must be >= 0");
        }
        if (limit < 1 || limit > 100) {
            throw new IllegalArgumentException("limit must be between 1 and 100");
        }
    }
}
~~~

This is a **compact canonical constructor**. When the constructor finishes, Java automatically assigns the normalized parameters to the identically named components. Reassigning the `keyword` parameter variable inside a compact constructor is valid; you neither need nor are allowed to write `this.keyword = ...` directly in this constructor form.

Conditions are checked **at creation time**:

~~~java
var filter = new ProductFilter(" JAVA ", new BigDecimal("30.00"), 3);
System.out.println(filter.keyword()); // java
~~~

Even when the constructor validates inputs, the data access layer must still enforce **access permissions, SQL parameterization, query cost, and pagination**. Records do not prevent SQL injection automatically; that requires parameterized queries and never concatenating untrusted input directly into SQL syntax. The `limit` range should be bounded per application policy.

Prefer `BigDecimal` for money when exact decimal arithmetic is required, avoiding `double` for monetary amounts. If the application needs a currency code, model it with an appropriate component; `BigDecimal` alone does not carry a currency unit.

For public APIs, evaluate compatibility carefully: adding a component to a record alters its canonical constructor, accessors, `equals/hashCode`, and published data shape. Avoid adding fields just for one special-case caller; introduce a distinct request type when the meaning genuinely differs.

## 5. Records for Intermediate Data: Carrying Information Through a Pipeline

Suppose search results should prioritize in-stock items before returning. To sort, we need to temporarily hold:

- The final product view data.
- An `inStock` flag for sorting.

Intermediate record:

~~~java
record Candidate(ProductSummary view, boolean inStock) {}
~~~

lets you write `candidate.view()` and `candidate.inStock()` instead of an `Object[]` array with two unnamed positions. Once the pipeline finishes, extract only `ProductSummary` to return to the caller.

This separates **data used for internal calculation** from **final output data**. For example, `inStock` is a ranking detail in the search layer; it does not necessarily belong in the returned DTO.

A good intermediate record should be concise, clearly named, and typically declared in the narrowest reusable scope: a `private record` inside a class, or a **local record** inside a method when only a single processing step uses it. Avoid exposing intermediate records as public API types merely for convenience.

## 6. Complete Java 17+ Example: Parameter → Intermediate → Query Result

This example runs **without requiring a database**. A `CatalogItem` list simulates the data source, and a pipeline filters by criteria, computes priority, sorts, limits the result count, and returns DTOs.

Create the file **`RecordQueryDemo.java`**:

~~~java
import java.math.BigDecimal;
import java.util.Comparator;
import java.util.List;
import java.util.Locale;
import java.util.Objects;

public class RecordQueryDemo {

    // Simulated repository data; used only for this self-contained example.
    record CatalogItem(long id, String title, BigDecimal price, int stock) {}

    // Returned DTO; does not expose stock.
    record ProductView(long id, String title, BigDecimal price) {}

    // Input holding immutable query criteria.
    record ProductFilter(String keyword, BigDecimal minPrice, int limit) {
        ProductFilter {
            keyword = Objects.requireNonNull(keyword, "keyword")
                    .strip()
                    .toLowerCase(Locale.ROOT);
            minPrice = Objects.requireNonNull(minPrice, "minPrice");

            if (keyword.isBlank()) {
                throw new IllegalArgumentException("keyword must not be blank");
            }
            if (minPrice.signum() < 0) {
                throw new IllegalArgumentException("minPrice must be >= 0");
            }
            if (limit < 1 || limit > 100) {
                throw new IllegalArgumentException(
                    "limit must be between 1 and 100"
                );
            }
        }
    }

    // Used solely for sorting within the pipeline.
    private record Candidate(ProductView view, boolean inStock) {}

    static List<ProductView> search(
            List<CatalogItem> catalog, ProductFilter filter) {

        Objects.requireNonNull(catalog, "catalog");
        Objects.requireNonNull(filter, "filter");

        return catalog.stream()
                .filter(item -> item.title()
                        .toLowerCase(Locale.ROOT)
                        .contains(filter.keyword()))
                .filter(item -> item.price()
                        .compareTo(filter.minPrice()) >= 0)
                .map(item -> new Candidate(
                        new ProductView(
                            item.id(), item.title(), item.price()
                        ),
                        item.stock() > 0
                ))
                .sorted(
                    Comparator.comparing(Candidate::inStock)
                        .reversed()
                        .thenComparing(candidate -> candidate.view().title())
                )
                .limit(filter.limit())
                .map(Candidate::view)
                .toList();
    }

    public static void main(String[] args) {
        List<CatalogItem> catalog = List.of(
            new CatalogItem(101, "Java Fundamentals",
                    new BigDecimal("39.00"), 5),
            new CatalogItem(102, "Java Practice",
                    new BigDecimal("45.00"), 0),
            new CatalogItem(103, "Spring Boot Guide",
                    new BigDecimal("60.00"), 7),
            new CatalogItem(104, "Java Reference",
                    new BigDecimal("29.00"), 10),
            new CatalogItem(105, "Effective Java",
                    new BigDecimal("50.00"), 2)
        );

        ProductFilter filter = new ProductFilter(
            " JAVA ", new BigDecimal("30.00"), 3
        );

        System.out.println("Filter: " + filter);

        search(catalog, filter).forEach(view ->
            System.out.println(
                view.id() + " | " + view.title()
                    + " | " + view.price()
            )
        );
    }
}
~~~

Compile and run commands:

~~~bash
javac -encoding UTF-8 RecordQueryDemo.java
java RecordQueryDemo
~~~

**Exact output:**

~~~text
Filter: ProductFilter[keyword=java, minPrice=30.00, limit=3]
105 | Effective Java | 50.00
101 | Java Fundamentals | 39.00
102 | Java Practice | 45.00
~~~

**Step-by-step explanation:**

1. `new ProductFilter(" JAVA ", ...)` normalizes `keyword=java` and validates minimum price and `limit`.
2. The stream keeps only products whose title contains `java`, case-insensitively, with price `30.00` or higher. `Spring Boot Guide` is excluded for lacking the keyword; `Java Reference` is excluded for costing `29.00`.
3. `map` turns each item into `Candidate(ProductView, inStock)`. `ProductView` contains only the returned fields; `inStock` serves only for sorting.
4. The comparator prioritizes `inStock=true`, then sorts product titles alphabetically. Thus `Effective Java` precedes `Java Fundamentals`; out-of-stock `Java Practice` comes last.
5. `limit(3)` takes at most three results; `map(Candidate::view)` strips the intermediate metadata, returning `List<ProductView>`. Modern `Stream.toList()` (Java 16+) returns a list that rejects structural modifications such as `add`.

In this code, `CatalogItem` is also a record to keep the test fixture concise. **That does not imply JPA entities should be declared as records.** Real data may come from entities, SQL tables, external services, or caches; the goal of the exercise is to illustrate **three distinct record roles** inside one data flow.

If result ordering from a database must remain consistent across pages, add a deterministic tie-breaker (typically ID) at the query layer. The example above processes in-memory data only; do not assume `Stream.limit` causes a database to return fewer rows automatically.

## 7. Mapping SQL/JDBC Queries to Records

With JDBC, records do not read columns from `ResultSet` automatically. Your code must map them **explicitly**, matching column names and data types. The example method below assumes a schema with table `products(id, title, price)`:

~~~java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.List;

static List<ProductSummary> findProducts(
        Connection connection,
        ProductFilter filter) throws SQLException {

    String sql = """
        SELECT id, title, price
        FROM products
        WHERE LOWER(title) LIKE ? AND price >= ?
        ORDER BY title, id
        """;

    List<ProductSummary> results = new ArrayList<>();

    try (PreparedStatement statement =
            connection.prepareStatement(sql)) {

        statement.setString(1, "%" + filter.keyword() + "%");
        statement.setBigDecimal(2, filter.minPrice());
        statement.setMaxRows(filter.limit());

        try (ResultSet rs = statement.executeQuery()) {
            while (rs.next()) {
                results.add(new ProductSummary(
                    rs.getLong("id"),
                    rs.getString("title"),
                    rs.getBigDecimal("price")
                ));
            }
        }
    }
    return List.copyOf(results);
}
~~~

**Scope:** this is an **integration snippet**, not a standalone runnable program. It belongs inside a class with `ProductSummary`/`ProductFilter` and an active database, table, and JDBC connection/driver. The immediately runnable standalone example is in Section 6.

Practical notes:

- **Select only the required columns**: avoid `SELECT *` when a projection needs only three fields; selecting fewer columns clarifies the contract and can reduce transferred data.
- **Use `PreparedStatement`** for user-supplied values; never concatenate `keyword` directly into SQL strings. `%` and `_` still act as wildcards in `LIKE`; if literal string matching is needed, escape wildcard characters according to your RDBMS.
- **`setMaxRows` is not equivalent to optimized DB pagination queries.** In real systems, push limiting/pagination into the database using the appropriate SQL dialect and index design.
- **Handle SQL NULL intentionally**: if a column is non-nullable, enforce it in the schema and mapping layer; if nullable, model the component accordingly. `rs.getLong` returns `0` on SQL NULL, requiring `rs.wasNull()` if you need to distinguish NULL from zero.
- **Map monetary values accurately**: `getBigDecimal` avoids losing precision from converting amounts to `double`.
- **Security scope**: data authorization predicates must be enforced in the query/repository layer, not merely by projecting into a DTO.

## 8. With Spring Data JPA: Records Are Projection DTOs, Not Managed Entities

In current Spring Data JPA, records work well for **class-based projections (DTO projections)**. For instance, a record in a package accessible to the repository:

~~~java
package com.example.dto;

public record ProductNameView(Long id, String title) {}
~~~

A JPQL query can use a **constructor expression** to instantiate the record from selected columns:

~~~java
@Query("""
    SELECT new com.example.dto.ProductNameView(p.id, p.title)
    FROM Product p
    WHERE p.active = true
    """)
List<ProductNameView> findActiveNames();
~~~

The repository snippet is an **integration illustration**: it requires the `Product` entity and Spring Data JPA imports. Make sure the package name and constructor parameter order/types match the selected fields.

Certain derived queries or JPQL queries are automatically rewritten by Spring Data JPA for DTO projections; applicability depends on the query form and framework version. Do not assume “returning a record means every native SQL query is auto-mapped.” When native query mapping does not match the constructor, specify an explicit mapping mechanism (such as result set mapping or an application mapper).

Do not confuse a **DTO projection** with a **managed entity**: modifying a returned record has no setters to automatically update the database, and result records do not carry the dirty checking or automatic lazy-loading of managed entities. When updates are needed, use a repository/service to execute update statements or manipulate entities per the persistence model.

## 9. Records Are Only Shallowly Immutable: Control Mutable Components

The following example **does not guarantee deep immutability**:

~~~java
record SearchPage(List<String> tags) {}
~~~

If you pass an `ArrayList` and then mutate that list from outside, `SearchPage.tags()` still points to the mutated list. Record components are `final` references, **which does not mean the referenced objects are immutable**.

A common safeguard is creating an unmodifiable copy in the compact constructor:

~~~java
import java.util.List;
import java.util.Objects;

record SearchPage(List<String> tags) {
    SearchPage {
        tags = List.copyOf(Objects.requireNonNull(tags, "tags"));
    }
}
~~~

`List.copyOf` produces a list that forbids add/remove/modify operations via its API and rejects `null` elements. In this example, `String` is also immutable, so element data is adequately protected. If elements are mutable objects, copying only the list **is not enough**; take a snapshot or appropriate copy of each element per the contract.

For a `byte[]` array component, you usually must clone in both the constructor and the accessor to prevent exposing the internal reference. In addition, generated `equals/hashCode` for array components follow **array semantics** (reference comparison, not element-by-element comparison); if business logic needs content-based equality, use an appropriate representation/equals or consider a custom class.

Similarly, with `BigDecimal`, `equals` is scale-sensitive: `new BigDecimal("1.0")` and `new BigDecimal("1.00")` yield `compareTo == 0`, yet are **not equal** under `equals`. Because a record's `equals` compares its components, two DTOs representing amounts with different scales may not compare equal. If domain logic requires normalization, apply it explicitly at data creation time and do not overlook rounding policies.

## 10. Cases Where You Should Avoid Records

**1. Objects that require mutating state.** If the goal is a step-by-step mutable workflow such as `draft.setTitle(...); draft.setStatus(...);`, records provide no setters. While you can construct a new record on state changes, objects with rich lifecycles and behavior are usually clearer as classes.

**2. Managed JPA entities.** Records are `final`, do not follow standard JPA entity requirements, and do not participate in persistence tracking. Keep entities and projection DTOs separate.

**3. Records with too many unrelated fields.** A constructor with 15–20 mostly optional parameters can signal an under-segmented model. Split by use case (e.g., `ProductListItem`, `ProductDetails`) or use a configuration type with a builder if needed.

**4. Intermediate types that do not need a named identity.** For a single `long count` or a single string, adding a record often adds noise. Create a record when grouping multiple values together adds clarity.

**5. Contracts allowing deep mutable dependencies without snapshot design.** If data contains collections, arrays, `Date`, or objects with setters, evaluate defensive copies. Simply declaring `record` does not freeze the entire object graph.

**6. Models requiring inheritance from a base class.** Records are implicitly `final` and extend `java.lang.Record` directly; they cannot `extends` another class. Records can still `implements` interfaces.

**7. Payloads containing secrets that might be logged.** The default `toString()` typically prints the names and values of all components. Avoid putting passwords, tokens, or sensitive fields into records that are logged automatically; enforce clear logging and redaction policies.

## 11. Common Mistakes and How to Fix Them

| Mistake | Why It Is Wrong | Fix |
| --- | --- | --- |
| Calling `getTitle()` on a record lacking that method | Default accessor is `title()`, not a JavaBeans getter | Use `title()` or explicitly provide another API |
| Expecting a record to auto-update the database | A DTO is a data value, not a managed entity | Separate read projections from write commands through repositories |
| Returning a full entity from a query needing only three fields | Creates unnecessary coupling and may expose extra data | Pick a projection DTO matching the use case |
| Using `Object[]` to pass multiple temporary values | Prone to index/cast errors, hard to read | Use a temporary record with clear names and types |
| Believing records are “deeply immutable” | `final` components can reference mutable objects | Defensively copy; consider deep snapshots |
| Adding fields to a public API record without checking callers | Constructor and payload structure change | Version or update consumers/tests |
| Using `double` for money needing decimal accuracy | Subject to binary representation errors | Use `BigDecimal` with explicit rounding rules |
| Concatenating keywords directly into SQL | SQL injection and escaping bugs | Use `PreparedStatement` parameter binding |
| Assuming `List.copyOf` deep-copies elements | Only protects the list structure, not mutable objects inside | Copy elements according to data immutability needs |
| Assuming every framework auto-maps records | Mapping support depends on version, query type, and constructors | Verify projection support and write mappers when needed |

## 12. Data Design Checklist

Before creating a record, answer:

1. **What role does this data play?** Query result, parameter bundle, or intermediate value? Does the record name reflect that role?
2. **Is the component set stable and cohesive?** Are any fields added solely for one unrelated screen?
3. **Is state management or identity required?** If so, is a record actually the right object model?
4. **Are components deeply immutable?** Are there collections/arrays/mutable objects that need copying?
5. **Are inputs validated?** `null`, price ranges, limits, search characters, domain rules?
6. **Do query results constrain data and access permissions properly?** SELECT columns, mapping, authorization, pagination?
7. **Does a public type already have consumers?** Would changing components break canonical constructors, serialized forms, or `equals/hashCode/toString`?
8. **Do examples/tests cover both valid and error cases?** Verify mapping accuracy, sort order, `BigDecimal`, and defensive copies.

An effective organization is: **storage/domain model** → **filter via parameter record** → **process via intermediate record if needed** → **return projection record containing only exposed fields**. Each type serves one responsibility and can be tested independently.

## 13. Self-Practice Exercises

**Exercise 1 – Slice the right projection.** Suppose `Customer` has ID, name, email, phone number, registration date, status, and balance. A list screen displays only ID, name, and status. Create `CustomerListItem` as a record and explain why returning the entire entity should be avoided. If email is needed on the detail screen, design a separate DTO.

**Exercise 2 – Parameter validation.** Extend `ProductFilter` from Section 6 with `maxPrice`. Add the rule `maxPrice >= minPrice` to the compact constructor and update the pipeline. Write two test cases: a valid price range and an inverted range that must throw `IllegalArgumentException`.

**Exercise 3 – Scoring intermediate record.** Replace `boolean inStock` with `int score`—for instance, add 10 points if in stock and 5 points if the title starts with the keyword. Sort descending by score, and break ties by title and ID for stability. Return only `List<ProductView>`, without leaking the internal score.

**Exercise 4 – Shallow immutability.** Create `record Tags(List<String> values) {}` from an `ArrayList`, mutate the `ArrayList` externally, and observe `values()`. Then add a compact constructor using `List.copyOf` and explain the result.

**Exercise 5 – Data compatibility.** Add a `currencyCode` component to `ProductView`. List the places that must be rechecked: constructor call sites, JDBC/JPA mappers, JSON APIs, and comparisons if the DTO is used as a cache key or `Set` element.

## Official Documentation, Still Applicable

- [Oracle – Record Classes (Java 21)](https://docs.oracle.com/en/java/javase/21/language/records.html): components, constructors, compact constructors, accessors, and record semantics.
- [Java SE API – `java.lang.Record` (Java 26)](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Record.html): shallowly immutable data carrier concept and required members.
- [OpenJDK JEP 395 – Records](https://openjdk.org/jeps/395): record design and finalization in Java 16.
- [Spring Data JPA – Projections](https://docs.spring.io/spring-data/jpa/reference/repositories/projections.html): record DTO projections, constructor projections, and mapping limitations.
- [Oracle – JDBC `PreparedStatement`](https://docs.oracle.com/en/java/javase/21/docs/api/java.sql/java/sql/PreparedStatement.html): parameter binding and parameterized SQL execution.