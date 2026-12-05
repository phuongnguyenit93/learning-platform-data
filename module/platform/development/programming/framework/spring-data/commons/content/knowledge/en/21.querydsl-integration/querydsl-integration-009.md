# Comparing Querydsl, QBE, and Query Methods by Filter Needs

A screen that only looks up a customer by email has different needs from a search screen with multiple optional fields, spending ranges, and AND/OR condition groups. Choosing a querying style based on filter shape keeps repositories readable and preserves intent as business rules expand.

In Spring Data Commons, query methods, Query by Example (QBE), and Querydsl integration are approaches that can coexist within a single application. They do not substitute for one another in every case. The store module determines actual implementation capabilities, supported operators, and how conditions are translated into queries.

This lesson compares the three approaches by filter need, from fixed conditions to dynamic conditions with logical grouping. Examples do not assume every store simultaneously supports QBE, Querydsl, and the same declared query language.

## 1. Clarifying What "Query Method" Means

Within Spring Data, a query method is a repository method used for querying. Two forms must be distinguished:

- **Derived query method:** Spring Data parses the method name to build the query, such as `findByEmail` or `findByStatusAndCity`.
- **Declared query method:** A method whose query is declared using a store mechanism, such as `@Query` in Spring Data JPA.

When comparing method-name length or the number of filter combinations, this lesson primarily discusses derived query methods. A method using `@Query` can express condition groups, joins, or complex queries in its supported query language; do not apply method-name limits to every query method.

| Approach | Where Conditions Are Expressed |
| --- | --- |
| Derived query method | Method name and parameters |
| QBE | Values on a probe along with `ExampleMatcher` |
| Querydsl | Typed expression tree, typically via Q-types |
| Declared query method | Store-specific query text or structure |

The selection question is not just "which approach takes the fewest lines," but "which conditions can be described clearly and maintained accurately as things change."

## 2. Model Used for Comparison

Suppose `Customer` has the following domain properties:

| Property | Java Type | Meaning |
| --- | --- | --- |
| `id` | `Long` | Identifier |
| `tenantId` | `String` | Data scope |
| `fullName` | `String` | Full name |
| `email` | `String` | Email |
| `city` | `String` | City |
| `status` | `CustomerStatus` | Business status |
| `active` | `Boolean` | Whether active |
| `totalSpent` | `BigDecimal` | Total spend |
| `createdAt` | `Instant` | Creation timestamp metadata |

```java
public enum CustomerStatus {
    ACTIVE,
    SUSPENDED,
    CLOSED
}
```

Snippets assume `Customer` has a no-arg constructor and corresponding getters/setters. Mapping must suit the store in use. For Querydsl examples, assume `QCustomer` and root variable `QCustomer.customer` already exist.

Three search needs will expand progressively:

1. **Fixed conditions:** Search by tenant, status, and city; all three are required.
2. **Optional filters:** Name, city, and status may be omitted; all provided conditions must match.
3. **Expression-based filters:** Need a spending range and the structure `tenant AND status AND (name OR city)`.

The repositories below illustrate the options. There is no need to create all three repositories just to serve one feature if the application has no need for them.

## 3. Derived Query Methods: Suitable for Fixed Conditions

A repository can declare:

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.repository.CrudRepository;

public interface CustomerMethodRepository
        extends CrudRepository<Customer, Long> {

    Page<Customer> findByTenantIdAndStatusAndCity(
            String tenantId,
            CustomerStatus status,
            String city,
            Pageable pageable);
}
```

The call expresses business intent clearly:

```java
Page<Customer> result = repository.findByTenantIdAndStatusAndCity(
        currentTenantId,
        CustomerStatus.ACTIVE,
        "Huế",
        pageable);
```

In the example, the service already ensured the three condition arguments are valid and does not use `null` to represent "skip filter." The method name is a stable, searchable description and does not require building a separate query object per call.

Derived queries do not support only equality. Depending on store and property, keywords such as `GreaterThanEqual`, `Between`, `Containing`, `In`, `IsNull`, `And`, and `Or` may be available. Do not pick Querydsl merely because a comparison operator appears that a derived query already expresses clearly.

### When Fields Become Optional

If individual fields can be omitted, a fixed method does not automatically turn into a dynamic filter meaning "if a parameter is null, do not filter." Trying to create one method per combination can make method count explode.

With `n` independent optional criteria, input combinations can reach `2^n`. That does not mean anyone requires writing `2^n` methods; it illustrates why enumerating every combination via method names becomes hard to maintain.

Signs it is time to re-evaluate:

- Method names are too long to read the logical structure accurately.
- Many methods differ only by a single optional filter.
- Adding one field to a search screen forces adding a cascade of method-dispatch branches in the service.
- Shared conditions such as tenant are repeated across multiple OR branches, making verification hard.

## 4. QBE: Suitable for Multiple Optional Property Filters with AND

QBE expresses conditions via an example probe object. With the default ignore-null policy, unset properties can stay out of the filter.

A repository exposes QBE capability if supported by the store:

```java
import org.springframework.data.repository.CrudRepository;
import org.springframework.data.repository.query.QueryByExampleExecutor;

public interface CustomerExampleRepository
        extends CrudRepository<Customer, Long>,
                QueryByExampleExecutor<Customer> {
}
```

Suppose name, city, and status are all optional:

```java
import org.springframework.data.domain.Example;
import org.springframework.data.domain.ExampleMatcher;

Customer probe = new Customer();
probe.setTenantId(currentTenantId);
probe.setFullName(normalizedName);
probe.setCity(normalizedCity);
probe.setStatus(requestedStatus);

ExampleMatcher matcher = ExampleMatcher.matchingAll()
        .withIgnoreNullValues()
        .withStringMatcher(ExampleMatcher.StringMatcher.EXACT)
        .withIgnorePaths("id", "email", "totalSpent", "createdAt")
        .withMatcher("fullName",
                ExampleMatcher.GenericPropertyMatchers.contains().ignoreCase());

Example<Customer> example = Example.of(probe, matcher);
Page<Customer> result = repository.findAll(example, pageable);
```

In this example:

- `currentTenantId` is the mandatory scope determined and validated by the service.
- `normalizedName` and `normalizedCity` are normalized per input conventions; blank input can be converted to `null`.
- `requestedStatus` can be null when the user does not filter by status.
- Only `fullName` is configured for case-insensitive substring matching. That rule is not enabled globally for all properties.
- `matchingAll()` requires all considered conditions to hold.

If only city is passed, the intent is:

```text
tenantId matches current tenant
AND city matches selected city
```

If name and status are also passed, those conditions are added via AND. This is the filter shape QBE expresses concisely when mapping and the store support the corresponding properties.

### Pitfalls That Cause QBE Filters to Misbehave

`null`, empty strings, and whitespace are not identical. `withIgnoreNullValues()` does not automatically exclude `""` or `"   "`.

Primitive types also have no null state. If the model uses `boolean active`, the default value false can become a filter condition even when the user selected no filter. With `Boolean`, null can represent no value provided, if that fits the domain model.

Field initializers in constructors and metadata copied from an entity can also participate in the probe. Auditing does not automatically mark `createdAt` or modifier fields as ignored properties. Build a fresh probe from search input rather than reusing a loaded entity as a filter.

## 5. Limits of QBE When Filters Need Expressions

QBE has no general API to express:

```text
totalSpent >= minimumSpent
AND totalSpent <= maximumSpent
```

Setting `totalSpent = 1000000` on a probe does not mean "one million or more." It is an example value matched according to store capabilities. Property value transformers also do not turn equality matching into range operators.

For logical grouping:

```text
tenantId = current tenant
AND status = ACTIVE
AND (fullName contains name OR city equals city)
```

`matchingAll()` combines considered conditions with AND; `matchingAny()` switches to OR. There is no arbitrary sub-grouping merely by switching between all and any.

In particular, placing tenant and other conditions under `matchingAny()` can result in:

```text
tenantId matches OR status matches OR name matches OR city matches
```

That structure fails to keep tenant as a mandatory condition. Do not use `matchingAny()` as a blanket switch to make filters optional.

Nested properties like `address.city` are a separate concern from nested logical groups. A store may support some nested paths or to-one relationships, yet that does not mean QBE supports every join or condition on collection elements.

When requirements introduce EXISTS on a collection, multiple conditions on the same element, negation, or aggregates, you need an API that expresses intent accurately and is supported by the store.

## 6. Querydsl: Suitable for Dynamic Conditions with Clear Structure

Querydsl represents conditions using typed expressions. With Q-types, properties are referenced in Java code rather than appearing only as path-name strings.

A repository exposes this capability if the module in use supports it:

```java
import org.springframework.data.querydsl.QuerydslPredicateExecutor;
import org.springframework.data.repository.CrudRepository;

public interface CustomerPredicateRepository
        extends CrudRepository<Customer, Long>,
                QuerydslPredicateExecutor<Customer> {
}
```

A fixed expression illustrating logical grouping:

```java
import com.querydsl.core.types.Predicate;

QCustomer customer = QCustomer.customer;

Predicate predicate = customer.tenantId.eq(currentTenantId)
        .and(customer.status.eq(CustomerStatus.ACTIVE))
        .and(
                customer.fullName.containsIgnoreCase("An")
                        .or(customer.city.eq("Huế"))
        );

Page<Customer> result = repository.findAll(predicate, pageable);
```

Parentheses are reflected in how expressions compose: tenant and status sit outside the name-or-city group. The tenant value is validated by the service before building the predicate.

Q-types help catch many property-name and data-type errors at compile time once regenerated properly. They do not automatically catch a business error such as using OR where AND was required.

### Predicate Builder for the Advanced Requirement

Suppose the screen's new specification is:

```text
Tenant is always mandatory.
Status, minimum spend, and maximum spend are optional filters.
If name or city is provided, require matching at least one of the two.
If neither name nor city is provided, omit that group.
```

Note that this requires name OR city, unlike the earlier QBE example where all provided fields combined with AND.

```java
import java.math.BigDecimal;

import com.querydsl.core.BooleanBuilder;
import com.querydsl.core.types.Predicate;

static Predicate advancedPredicate(
        String currentTenantId,
        String fullName,
        String city,
        CustomerStatus status,
        BigDecimal minimumSpent,
        BigDecimal maximumSpent) {

    if (currentTenantId == null || currentTenantId.isBlank()) {
        throw new IllegalArgumentException("Missing tenant scope");
    }
    if (minimumSpent != null && maximumSpent != null
            && minimumSpent.compareTo(maximumSpent) > 0) {
        throw new IllegalArgumentException(
                "Minimum spend must be less than or equal to maximum spend");
    }

    QCustomer customer = QCustomer.customer;
    BooleanBuilder predicate = new BooleanBuilder(
            customer.tenantId.eq(currentTenantId));

    if (status != null) {
        predicate.and(customer.status.eq(status));
    }
    if (minimumSpent != null) {
        predicate.and(customer.totalSpent.goe(minimumSpent));
    }
    if (maximumSpent != null) {
        predicate.and(customer.totalSpent.loe(maximumSpent));
    }

    BooleanBuilder nameOrCity = new BooleanBuilder();
    if (fullName != null && !fullName.isBlank()) {
        nameOrCity.or(customer.fullName.containsIgnoreCase(fullName.trim()));
    }
    if (city != null && !city.isBlank()) {
        nameOrCity.or(customer.city.eq(city.trim()));
    }
    if (nameOrCity.hasValue()) {
        predicate.and(nameOrCity);
    }

    return predicate;
}
```

A fresh builder is created per request because `BooleanBuilder` is mutable. Do not share one mutable builder across users or threads and append conditions to it.

The import to use is `com.querydsl.core.types.Predicate`, not `java.util.function.Predicate`. Java's predicate tests an in-memory object, whereas Querydsl's predicate describes a condition for the store to translate into a query.

## 7. Querydsl Has Setup Cost and Integration Limits

Compared to a short derived query method, Querydsl typically adds:

- Dependencies matching the project's store and API generation.
- Q-type generation configuration and including generated code in compilation.
- Conventions for organizing predicate builders.
- Verification of expression, ordering, and relationship translation in the specific module.

This cost is worthwhile when many filters must be combined, reused, and refactored. For a stable `findByEmail` lookup, that setup cost may not pay off for that query alone.

`QuerydslPredicateExecutor` is also not a universal query builder for every need. Built-in overloads do not expose full control over joins, fetch plans, aggregates, projections, and custom count queries.

If you need to sort customers by most recent order, fetch DTOs from multiple sources, or run grouped reports, you may need a custom repository implementation using the store's query API. Querydsl can still be used inside that implementation if suitable, though the scope of work then exceeds passing a predicate to an executor.

Do not assume an expression writable in Querydsl will automatically execute on every Spring Data store. Verify which parts of the integration the actual module supports.

## 8. Declared Query Methods Can Still Handle Optional Filters

Another option is writing a query method with a declared query. The example below is specific to Spring Data JPA and JPQL:

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.CrudRepository;
import org.springframework.data.repository.query.Param;

public interface CustomerJpaRepository
        extends CrudRepository<Customer, Long> {

    @Query("""
        select c from Customer c
        where c.tenantId = :tenantId
          and (:status is null or c.status = :status)
          and (:city is null or c.city = :city)
        """)
    Page<Customer> search(
            @Param("tenantId") String tenantId,
            @Param("status") CustomerStatus status,
            @Param("city") String city,
            Pageable pageable);
}
```

The text block example assumes Java 17 or later. Tenant is checked as mandatory input; `status` and `city` explicitly follow the convention that null skips the corresponding condition.

In this style, optional behavior is declared directly in the query. It does not happen automatically simply because a Java parameter can be null.

The advantage is seeing the expression in one place without needing Q-types for this query. As the number of conditions grows, a long query with many `:param is null or ...` branches can become hard to maintain. Execution plan optimization must also be observed against real data rather than assuming its cost equals every dynamic condition-building approach.

The JPQL example does not apply verbatim to MongoDB or non-JPA stores. For queries with joins, grouping, or complex projections, determine how total count is computed when returning Page; do not rely on a single inferred count rule for all queries.

## 9. Comparing Filter Expressiveness

| Need | Derived Query Method | QBE | Querydsl |
| --- | --- | --- | --- |
| A few fixed equality conditions | Usually clear, minimal code | Usable, though requires a probe | Usable, sometimes more setup than needed |
| Multiple optional properties combined with AND | Method combinations grow quickly if enumerated | Well suited when probe values and matchers suffice | Well suited, conditional predicate additions |
| Numeric or date/time ranges | Can use store-supported keywords | Not a general range-expression model | Has corresponding operators if store translates them |
| Parenthesized AND/OR groups | Method names have direct expression limits and get long | No arbitrary grouping tree in matchers | Clear grouping structure via expressions |
| Explicit null search | Can use IsNull method or store parameter rules | Requires careful null and path config | Typically expressed via isNull on supported paths |
| Nested properties | Depends on path parsing and store | Depends on mapping and store | Depends on mapping, Q-types, and translation |
| Conditions on collection elements | Keywords and store dictate capability | No portable element semantics across all stores | Broader expressiveness, still requires verifying support |
| Compile-time name and expression type checks | Method names lack Q-type verification | Probe is typed; matcher paths are usually strings | Available when Q-types are properly generated |
| Dedicated setup cost | Typically low | Requires executor and store support | Requires integration with Q-type generation pipeline |

Declared query methods are omitted from the first three columns because their capabilities differ from derived queries. When using `@Query`, expressiveness depends on the query language and module; this can be a good fit for a stable yet complex query.

Do not choose solely by field count. Three fields with complex logical grouping may call for Querydsl or a declared query, whereas ten optional scalar fields combined with AND can still fit QBE nicely.

## 10. Aligning the Meaning of Null and Unprovided Input

A filter typically has three intents:

| Intent | Example with city |
| --- | --- |
| Do not filter | Accept any city |
| Filter by value | Only Huế |
| Filter for null | Only records with no city set |

A single `String city` field using null for both "not provided" and "search for null" cannot distinguish every case. If business rules require all three, the filter DTO must represent those states separately.

Handling differs across approaches:

- With QBE, null is ignored by default; `withIncludeNullValues()` can pull many null properties into the condition, not just the field of interest. Combine with ignored paths carefully.
- With Querydsl, you can omit adding a predicate when not filtering, use `eq(value)` for a value, and use `isNull()` when genuinely filtering for null. Do not pass null to `eq` instead of making that decision explicitly.
- With derived queries, do not assume null is always ignored. In JPA, for example, null in an equality parameter can be translated into an `IS NULL` condition by inference; skipping a filter requires a different design.
- With `@Query`, meaning is governed by the declared expression. The pattern `:city is null or c.city = :city` intentionally chooses null to mean no filter.

Empty strings and whitespace also need explicit rules. Normalizing input before building conditions prevents different implementations from diverging unintentionally.

Do not equate a missing document field with a null-valued field if the store distinguishes them. When requirements need existence checks, use querying capabilities matching the storage model.

## 11. Sort and Pageable Do Not Dictate Filter Choice

All three approaches can combine ordering and pagination when the corresponding method or executor supports them. Example of a shared ordering:

```java
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;

Pageable pageable = PageRequest.of(
        0,
        20,
        Sort.by("createdAt").descending()
                .and(Sort.by("id").descending()));
```

Then use it with one of the options:

```java
// Derived query method.
methodRepository.findByTenantIdAndStatusAndCity(
        currentTenantId, CustomerStatus.ACTIVE, "Huế", pageable);

// QBE.
exampleRepository.findAll(example, pageable);

// Querydsl.
predicateRepository.findAll(predicate, pageable);
```

The `example` and `predicate` variables must be constructed to match the exact requirement being compared. Do not conclude two approaches are equivalent when one uses AND and the other uses OR, or one ignores null while the other searches for null.

`PageRequest` starts at page 0. Ordering with a tie-breaker key such as id disambiguates records with the same `createdAt`; it does not create a snapshot across requests when data changes.

Returning Page may require a count operation to produce metadata. Do not assume every call always issues exactly two statements, yet examine both content-fetching cost and total-count cost when evaluating performance.

Do not read a Page and filter further in Java while keeping the original `totalElements`. Conditions deciding which records qualify must be applied before pagination. Transforming entities one-to-one into DTOs via `Page.map` is a different operation and does not alter the matching record set.

## 12. Do Not Infer Performance from Coding Style Alone

A derived method, an Example, and a Querydsl predicate can yield very similar queries if they express the same conditions, mapping, and ordering. Querydsl is not automatically faster because expressions are typed; QBE does not automatically load everything and filter in Java either.

Factors to examine include:

- Which indexes the conditions can use.
- How substring matching, case-insensitivity, or column functions are translated.
- Whether the query introduces joins or multiplies root rows.
- How large pagination offsets get and whether total metadata is expensive.
- Whether returned data is full entities, projections, or aggregates.
- Whether reading lazy relationships afterward triggers many extra queries.

Query styles do not replace index design, mapping, or data-loading strategies. When optimization is needed, inspect actual queries and store execution plans, then pinpoint what needs to change.

If migrating from QBE to Querydsl solely to add a spending range, verify that the result set, null handling, and ordering still meet requirements. Do not treat swapping APIs as proof that query performance or semantics improved.

## 13. Choosing by Practical Scenario

| Scenario | Reasonable Starting Choice | When to Upgrade |
| --- | --- | --- |
| Lookup by email within tenant | Short derived query method | Need dynamic expressions or specialized queries |
| Optional name, city, status screen, all conditions AND | QBE if supported by store | Ranges, logical groups, or element conditions appear |
| Search by many dynamic filters with ranges and OR groups | Querydsl if supported by store integration | Need control over joins, fetches, or custom counts |
| Complex but stable business query | Declared query method or custom repository | Dynamic structure grows sharply and query becomes hard to maintain |
| Aggregate reports, multiple sources, or specialized results | Store-specific query API and dedicated result type | Optimization needs or report structure changes |

One repository can combine `findByEmail`, QBE, and an advanced search implementation if each part has a clear role. There is no need to convert every simple method to Querydsl just because one screen requires complex filters.

As filters evolve, you can keep the input DTO and response contract stable while swapping the condition builder inside the service or repository. What must stay intact is business semantics: mandatory scope, optional criteria, null handling, logical grouping, and pagination metadata.

Avoid letting a service silently pick a query mechanism with different semantics merely because a field is missing. For example, do not run QBE matchingAll in one branch and Querydsl OR in another without a corresponding product rule.

## 14. Common Selection Mistakes

| Decision or Symptom | Issue | How to Adjust |
| --- | --- | --- |
| Creating many methods for every optional combination | Method names and dispatch branches are hard to maintain | Evaluate QBE or a dynamic predicate builder |
| Using QBE to search for at least a monetary amount | Sample values are not range operators | Use derived keywords, Querydsl, or a suitable declared query |
| Switching matchingAll to matchingAny to get an OR group | Loses mandatory condition structure and sub-grouping | Write expressions with explicit grouping |
| Assuming query methods are only method names | Overlooks declared query capabilities | Separate derived queries from declared queries when evaluating |
| Picking Querydsl thinking it is always faster | Coding style does not determine full query and execution plan | Compare actual queries under identical semantics |
| Treating null as the same signal across every API | QBE, derived queries, and expressions interpret it differently | Define a three-state filter representation if needed |
| Sharing BooleanBuilder across requests | Mutable conditions can mix | Create a fresh builder each time a predicate is built |
| Using a loaded entity as a search probe | Metadata and defaults participate unintentionally | Build a separate probe from validated filter inputs |
| Having QuerydslPredicateExecutor and assuming all joins are customizable | Executor only exposes a fixed operation set | Create a suitable repository implementation when needed |

## 15. Self-Evaluating a Filter Requirement

Before choosing a querying approach, write the requirement down as a concrete expression and determine:

1. Which conditions are mandatory, and which appear only when input is provided?
2. Do conditions combine purely with AND, or are there nested OR groups?
3. Do you need value matching, ranges, null checks, existence checks, or collection-element conditions?
4. Which abstractions do the store and repository in use actually support?
5. Do you need entities, projections, or aggregate results; is pagination with total counts needed?
6. When adding a new filter, does the current implementation stay readable and preserve semantics?

For fixed conditions and short names, derived query methods are usually clear enough. For optional properties describable with a probe and matchers, QBE is a compact option. For dynamic filters needing ranges and expression groups, Querydsl can make condition structure easier to verify when the store supports it. When a specialized query or full control over query structure is needed, declared queries and custom repository implementations remain options to consider.