# Positional and named parameter binding with @Param

A repository query typically has a fixed structural part and values that vary on each invocation. Parameter binding connects Java method arguments to placeholders in JPQL/SQL without concatenating values into the query string.

In Spring Data JPA, two common approaches are positional parameters like `?1`, `?2` and named parameters like `:categoryId`. `@Param` explicitly declares the name used to bind a method parameter.

This lesson explains syntax, refactoring safety, special parameters, and common pitfalls with null, collections, and LIKE. Examples use JPQL with Java 17 or later; native SQL examples are clearly distinguished from JPQL.

## 1. Distinguish query structure from input values

Example:

```jpql
select c
from Course c
where c.categoryId = :categoryId
  and c.price <= :maximumPrice
```

Here:

- `Course`, `categoryId`, and `price` are entities/properties in JPQL.
- `:categoryId` and `:maximumPrice` are the values to bind.
- Each call can pass a different category and price ceiling while keeping the query structure intact.

Parameters do not substitute for entity names, table names, column names, or arbitrary syntax fragments. Do not bind the string `"price desc"` and expect it to become an ordering clause.

Binding keeps values in data positions. If a user searches for a title containing an apostrophe, it is handled as a string value rather than requiring manual concatenation and escaping of the entire JPQL statement.

## 2. Positional parameters: starting from 1

Repository example:

```java
@Query("""
        select c
        from Course c
        where c.categoryId = ?1
          and c.price between ?2 and ?3
        order by c.id
        """)
List<Course> findInRangeByPosition(
        Long categoryId,
        BigDecimal minimumPrice,
        BigDecimal maximumPrice);
```

Mapping:

| Placeholder | Method parameter |
|---|---|
| `?1` | `categoryId` |
| `?2` | `minimumPrice` |
| `?3` | `maximumPrice` |

JPQL numbers parameters starting at `1`, not `0`. A placeholder may appear multiple times, and the order in which placeholders appear in the query does not have to be ascending. [Jakarta Persistence Input Parameters Rules](https://jakarta.ee/specifications/persistence/3.1/jakarta-persistence-spec-3.1.html)

For example, `?1` can be used in two conditions while having only one corresponding argument. Do not add a second method parameter just because the same placeholder appears again.

### Risk when changing parameter order

If the signature is changed to:

```java
List<Course> findInRangeByPosition(
        Long categoryId,
        BigDecimal maximumPrice,
        BigDecimal minimumPrice);
```

without updating the query, the price range is inverted. Both parameters are `BigDecimal`, so the compiler does not catch the semantic mistake. The query can still execute yet fail to return the expected rows.

Positional parameters fit short queries with few values and an obvious ordering contract. When a method has many parameters or changes often, explicit names are usually easier to verify.

## 3. Named parameters and @Param

Example with the same business logic, yet method parameter order differs from placeholder order:

```java
@Query("""
        select c
        from Course c
        where c.categoryId = :categoryId
          and c.price between :minimumPrice and :maximumPrice
        order by c.id
        """)
List<Course> findInRangeByName(
        @Param("maximumPrice") BigDecimal maximumPrice,
        @Param("categoryId") Long categoryId,
        @Param("minimumPrice") BigDecimal minimumPrice);
```

Correct import:

```java
import org.springframework.data.repository.query.Param;
```

This is a Spring Data annotation, not a similarly named annotation from another library.

Rules to preserve:

- In the query, include the colon: `:maximumPrice`.
- In the annotation, omit the colon: `@Param("maximumPrice")`.
- Names must match exactly, including uppercase/lowercase.
- One name in the query can be reused multiple times.
- Do not mix named and positional parameters in the same JPQL query.

Spring Data JPA describes `@Param` as a way to bind explicit names and reduce errors when refactoring method parameter order. [Named parameters in Spring Data JPA](https://docs.spring.io/spring-data/jpa/reference/jpa/query-methods.html)

Renaming the Java variable from `maximumPrice` to `priceCeiling` can preserve the binding contract as long as the annotation stays `@Param("maximumPrice")`. Renaming the placeholder requires updating the corresponding annotation.

## 4. When can @Param be omitted?

Spring supports discovering method parameter names from metadata retained by the compiler with the `-parameters` flag. When infrastructure and builds are configured properly, binding can use the Java name without writing `@Param` on every argument.

Example Gradle configuration for Java:

```groovy
tasks.withType(JavaCompile).configureEach {
    options.compilerArgs.add('-parameters')
}
```

Then a query `:categoryId` can bind a Java parameter named `categoryId` per the running version's support.

However, do not assume local builds, CI, and release artifacts all retain the same metadata without verifying. Debug symbols should not be treated as a reliable implicit substitute for parameter-name discovery configuration.

Using explicit `@Param` has clear benefits:

- The query contract is visible right next to the method parameter.
- Less coupling to Java variable names during refactors.
- Easier to cross-check in code review against a long query.

Omitting `@Param` can reduce repetition if the project standardizes builds and conventions. Choose one approach consistently; do not mix styles randomly just because a short example works on a development machine.

## 5. Minimal entity to understand the queries

```java
package com.example.catalog;

import java.math.BigDecimal;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "course_catalog")
public class Course {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "title", nullable = false, length = 200)
    private String title;

    @Column(name = "category_id", nullable = false)
    private Long categoryId;

    @Column(name = "price", nullable = false, precision = 12, scale = 2)
    private BigDecimal price;

    protected Course() {
    }

    public Course(String title, Long categoryId, BigDecimal price) {
        this.title = title;
        this.categoryId = categoryId;
        this.price = price;
    }

    public Long getId() {
        return id;
    }

    public String getTitle() {
        return title;
    }

    public Long getCategoryId() {
        return categoryId;
    }

    public BigDecimal getPrice() {
        return price;
    }
}
```

The example uses a scalar category ID to focus on binding rather than modeling a full category association. Business mappings/validation can be expanded according to the real model.

In JPQL, use `Course` and `c.categoryId`. Only in native SQL do you use `course_catalog` and `category_id`.

## 6. Complete illustrative repository

```java
package com.example.catalog;

import java.math.BigDecimal;
import java.util.Collection;
import java.util.List;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

public interface CourseRepository extends JpaRepository<Course, Long> {
    @Query("""
            select c from Course c
            where c.categoryId = ?1
              and c.price between ?2 and ?3
            order by c.id
            """)
    List<Course> findInRangeByPosition(
            Long categoryId, BigDecimal minimumPrice, BigDecimal maximumPrice);

    @Query("""
            select c from Course c
            where c.categoryId = :categoryId
              and c.price between :minimumPrice and :maximumPrice
            order by c.id
            """)
    List<Course> findInRangeByName(
            @Param("maximumPrice") BigDecimal maximumPrice,
            @Param("categoryId") Long categoryId,
            @Param("minimumPrice") BigDecimal minimumPrice);

    @Query("select c from Course c where c.title = :title")
    List<Course> findByExactTitle(@Param("title") String title);

    @Query("""
            select c from Course c
            where c.categoryId = :categoryId
              and (:maximumPrice is null or c.price <= :maximumPrice)
            order by c.id
            """)
    List<Course> findWithOptionalMaximum(
            @Param("categoryId") Long categoryId,
            @Param("maximumPrice") BigDecimal maximumPrice);

    @Query("""
            select c from Course c
            where c.categoryId in :categoryIds
            order by c.id
            """)
    List<Course> findForCategories(
            @Param("categoryIds") Collection<Long> categoryIds);

    @Query("""
            select c from Course c
            where c.title like :pattern escape '!'
            order by c.id
            """)
    List<Course> findByTitlePattern(@Param("pattern") String pattern);
}
```

Methods sharing the same return type do not necessarily share the same null or empty-collection semantics. The next sections define the contract for each parameter type.

## 7. Binding does not perform business validation

A syntactically valid query can still receive:

```text
minimumPrice = 300
maximumPrice = 100
```

Binding puts the values in the right slots, without knowing the caller accidentally inverted min and max. With `between`, the result may simply be empty rather than an obvious exception.

Checks such as:

- Category is required.
- Price is non-negative.
- Minimum does not exceed maximum.
- Search string length is bounded.
- Collection element count stays within allowed limits.

belong to input/service/validation contracts per design. `@Param` does not replace them.

Similarly, typed parameters like `BigDecimal` make Java intent clearer, yet final SQL types and conversions still depend on mapping/provider/driver. Do not convert every input to `String` and expect the provider to always guess right.

## 8. Null does not automatically mean "skip condition"

In a declared query:

```jpql
where c.title = :title
```

passing null does not automatically turn the expression into `c.title is null` or skip the condition. Under JPQL/SQL comparison semantics, comparing with null can evaluate to unknown and select no rows as callers might expect.

If null should mean "do not apply maximum price," express it explicitly:

```jpql
and (:maximumPrice is null or c.price <= :maximumPrice)
```

This is specific to the query in the example. The same parameter appears twice yet requires only one `maximumPrice` argument.

Some derived queries handle null in their own way—for instance, an equality condition may be generated as `IS NULL`. Do not take method-name query behavior and infer that a `@Query` string with `= :value` alters itself the same way.

With native SQL, binding null can also run into SQL type inference issues in some drivers/databases. Test on the target database; do not mechanically inject vendor-specific casts into portable JPQL.

Many optional conditions following the OR-null pattern can make queries and execution plans hard to optimize. If dynamic filtering gets complex, evaluate `Specification`/Criteria or an appropriate predicate builder instead of a query with dozens of null branches.

## 9. Collections and IN require a clear empty contract

Example call:

```java
repository.findForCategories(List.of(10L, 20L));
```

The collection holds the values to compare, not a `"10,20"` string that the database splits automatically into a list.

For empty collections, providers and databases can behave differently. Do not build business logic on an assumption that every version emits an expression equivalent to false or accepts `IN ()`.

If the contract is "when no category is selected, return no results," guard explicitly in the service:

```java
public List<Course> findForSelectedCategories(Collection<Long> categoryIds) {
    if (categoryIds == null) {
        throw new IllegalArgumentException("categoryIds is required");
    }
    if (categoryIds.isEmpty()) {
        return List.of();
    }
    return repository.findForCategories(categoryIds);
}
```

The snippet assumes the service has a `repository` dependency. If null or empty means "all categories," use a separate query branch per that policy rather than letting binding decide implicitly.

Also specify whether null elements inside the collection are allowed. Database/driver bind-parameter count limits can affect very large lists; chunk or use an appropriate data solution when needed instead of stuffing an unbounded list into one query.

## 10. LIKE: wildcards are search semantics, not bound syntax

With:

```jpql
where c.title like :pattern
```

the value `"%JPA%"` means searching for strings containing JPA under the corresponding LIKE/collation rules. Binding does not automatically make `%` and `_` literal characters.

If the user types `100%` and intends to match a literal percent sign, wildcards must be escaped. The example repository declares `escape '!'`, so a literal pattern can be built in the service:

```java
static String literalContainsPattern(String text) {
    if (text == null) {
        throw new IllegalArgumentException("text is required");
    }
    String escaped = text
            .replace("!", "!!")
            .replace("%", "!%")
            .replace("_", "!_");
    return "%" + escaped + "%";
}
```

Then:

```java
repository.findByTitlePattern(literalContainsPattern("100%"));
```

Replace the escape character first before handling `%`/`_` so you do not accidentally re-escape newly inserted escape characters. Check behavior on the target database/collation if Unicode or case-insensitive search is an important requirement.

Do not place a placeholder inside quotes as a literal:

```jpql
where c.title = ':title'
```

The statement above contains the literal string `:title`, not a bindable parameter. For contains queries, use a pattern parameter or an appropriate concat expression; never concatenate raw input directly into the JPQL string.

## 11. Pageable and Sort are special parameters

Pagination example:

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;

@Query(
        value = "select c from Course c where c.categoryId = :categoryId",
        countQuery = "select count(c) from Course c where c.categoryId = :categoryId")
Page<Course> findPageForCategory(
        @Param("categoryId") Long categoryId,
        Pageable pageable);
```

`Pageable` is handled by infrastructure to apply pagination/sorting, not bound as a scalar `:pageable`. Do not add `@Param("pageable")` or a corresponding placeholder in a value condition.

Similarly, `Sort` has a special role when the method supports it. These APIs expect non-null objects; pass `Pageable.unpaged()` or `Sort.unsorted()` when no corresponding limit is wanted. Do not pass both `Pageable` and `Sort` to the same method because `Pageable` already carries sort information. [Spring Data Special Parameters](https://docs.spring.io/spring-data/commons/reference/repositories/query-methods-details.html)

When a query has a separate `countQuery`, verify it uses the same conditions and matching bind names. A working data query does not guarantee `Page`'s total element count is right.

If using positional queries with special parameters, understand the positions of bindable parameters in Spring Data. Named parameters are usually easier to read when the signature includes both filters and `Pageable`.

## 12. Do not bind property names or sort directions

Misguided pattern:

```jpql
select c from Course c order by :propertyName
```

Passing `"price"` does not turn the parameter into a property reference `c.price`. It remains a bound value, not a query structural element.

Use `Sort`/`Pageable` as supported by the method and control allowed properties from the API side. For instance, map a valid option `PRICE_ASC` to `Sort.by("price").ascending()` in application code.

Never concatenate raw input as table names, column names, or `asc/desc` into native SQL. Parameter binding handles data values; dynamic structural parts require allowlists or an appropriate query-building API.

Even when a framework supports extended sort expressions, that is not a reason to let clients send arbitrary expressions. Keep sort contracts aligned with screen/business needs.

## 13. Native SQL has additional portability limits

Spring Data JPA with Hibernate usually supports named binding in native queries:

```java
@Query(value = """
        select c.*
        from course_catalog c
        where c.category_id = :categoryId
          and c.price <= :maximumPrice
        """, nativeQuery = true)
List<Course> findNativeBelowPrice(
        @Param("categoryId") Long categoryId,
        @Param("maximumPrice") BigDecimal maximumPrice);
```

Differences from JPQL:

- Uses physical SQL table/column names.
- Syntax and functions depend on the database.
- Result mapping must match the return type.
- Parsing, pagination, and collection binding can have version/provider limits.

Jakarta Persistence does not require named parameters in native queries to be portable the way named JPQL parameters are. When relying on Spring Data/provider support, verify on the deployed stack rather than assuming it is a universal guarantee across every JPA implementation. [Named and positional parameters in native queries](https://jakarta.ee/specifications/persistence/3.1/jakarta-persistence-spec-3.1.html)

Also distinguish `?1` syntax in Spring Data query methods from JDBC's `?` placeholder when using `PreparedStatement` directly. Do not copy queries verbatim across APIs while ignoring the binding rules of the layer in use.

## 14. Testing with data that catches swapped arguments

Test data should include rows:

| Category | Price | Purpose |
|---:|---:|---|
| 10 | 50 | Below minimum |
| 10 | 100 | Exact minimum boundary |
| 10 | 200 | Exact maximum boundary |
| 10 | 250 | Above maximum |
| 20 | 150 | Inside price range but wrong category |

Do not use only one row with an arbitrary price; such data may fail to catch swapped min/max or a missing condition.

Example integration test with the presented entity/repository:

```java
import java.math.BigDecimal;
import java.util.List;
import jakarta.persistence.EntityManager;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;

import static org.assertj.core.api.Assertions.assertThat;

@DataJpaTest
class CourseParameterBindingTest {
    @Autowired
    CourseRepository repository;

    @Autowired
    EntityManager entityManager;

    @Test
    void namedAndPositionalQueriesBindTheSameRange() {
        repository.saveAll(List.of(
                new Course("Below", 10L, new BigDecimal("50.00")),
                new Course("Lower boundary", 10L, new BigDecimal("100.00")),
                new Course("Upper boundary", 10L, new BigDecimal("200.00")),
                new Course("Above", 10L, new BigDecimal("250.00")),
                new Course("Other category", 20L, new BigDecimal("150.00"))));
        entityManager.flush();
        entityManager.clear();

        List<Course> positional = repository.findInRangeByPosition(
                10L, new BigDecimal("100.00"), new BigDecimal("200.00"));
        List<Course> named = repository.findInRangeByName(
                new BigDecimal("200.00"), 10L, new BigDecimal("100.00"));

        assertThat(positional).extracting(Course::getTitle)
                .containsExactly("Lower boundary", "Upper boundary");
        assertThat(named).extracting(Course::getId)
                .containsExactlyElementsOf(
                        positional.stream().map(Course::getId).toList());
    }

    @Test
    void apostropheIsBoundAsPartOfTheValue() {
        repository.saveAndFlush(new Course(
                "JPA O'Reilly", 10L, new BigDecimal("100.00")));
        entityManager.clear();

        assertThat(repository.findByExactTitle("JPA O'Reilly"))
                .extracting(Course::getTitle)
                .containsExactly("JPA O'Reilly");
    }
}
```

Tests require isolated data per suite design. When using native SQL or DB-specific behavior, run tests against the target database rather than treating an embedded database as full proof.

Tests do not need to assert every character of generated SQL verbatim to prove binding. Result sets designed to distinguish conditions are usually more valuable than SQL snapshots sensitive to provider versions.

## 15. Cases to add to the test matrix

| Case | What to verify |
|---|---|
| Prices at exact min/max | Boundaries are interpreted right per between/comparison |
| Two same-type arguments swapped | Test detects semantic error, not just type error |
| Repeated placeholder | Single argument used consistently |
| `maximumPrice=null` | Follows explicit optional contract, no guessing |
| Single/multi-element collection | IN results are accurate |
| Empty/null collection | Service enforces chosen policy |
| String containing apostrophe | Value bound without query concatenation |
| Strings containing `%`, `_`, `!` | LIKE wildcard/literal matches contract |
| Query with Pageable | Content and count share the same scope |
| Native query | Binding/types and syntax work on deployed database |

Name mismatch errors may be detected at repository initialization or later when the method runs, depending on bootstrap mode and query type. Do not merely check that the app starts and conclude every query method ran and bound properly.

## 16. Diagnosing binding errors

| Symptom | Common cause | Fix |
|---|---|---|
| Named parameter not found | Placeholder and `@Param` differ in name/case | Compare names, remove `:` from annotation |
| Parameter name unknown | Omitted `@Param` yet artifact lacks required metadata | Add `@Param` or standardize `-parameters` |
| Query returns empty though data exists | Min/max swapped, null comparison, or wrong filter | Use boundary fixtures and inspect passed values |
| Value misinterpreted as wrong type | Mismatched Java type/mapping/SQL type | Use explicit types, check provider/driver |
| Empty IN fails on a DB | Relied on unstable behavior | Guard per policy in service or dynamic query |
| Sort does not change as expected | Bound property name as a string value | Use `Sort`/`Pageable` or query builder |
| Placeholder inside quotes | Became a literal string | Place placeholder with proper syntax, bind pattern separately |
| Content query right but total wrong | `countQuery` missing condition or parameter mismatch | Test both content and total |
| Named native query works on only one provider | Relied on behavior beyond portability guarantees | Document dependency and run integration tests on target DB |

When enabling SQL/bind logging to diagnose, limit environment and data scope. Bound values can contain sensitive information; do not keep verbose logging active beyond what the investigation needs.

## 17. Practice exercise

With `CourseRepository`:

1. Write a price-range query using positional parameters and named parameters.
2. Use boundary data to prove both methods return the same row set.
3. Swap two same-type parameters in the lab, confirm the test catches the bug, then restore.
4. Add an optional filter with an explicitly documented null meaning.
5. Design a null/empty policy for the category collection.
6. Add a LIKE search distinguishing system-constructed patterns from user-entered literals.
7. Add pagination and verify total count matches filter scope.
8. If using native queries, document the database/provider and run corresponding integration tests.

During review, build a placeholder→argument table for complex queries. That catches mistakes faster than skimming similar-looking names in a long method.

## 18. Completion criteria

After this lesson, you should be able to:

- Bind `?1` correctly starting from position 1 and understand parameter-reordering risk.
- Use `:name` with `@Param("name")` with the right import, spelling, and case.
- Know the conditions for omitting `@Param` based on compiler metadata.
- Separate bindable values from `Pageable`/`Sort` and query structure.
- Specify contracts for null, empty collections, and LIKE wildcards.
- Distinguish JPQL, native query, and JDBC binding.
- Test with data that detects semantic mistakes, not just syntax errors.

Parameter binding clarifies the link between method contracts and query conditions. When names/positions, types, and input meanings are designed together, repositories are easier to refactor and fewer queries quietly run while filtering the wrong data.
