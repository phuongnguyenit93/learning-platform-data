# And, Or, and Condition Grouping Limits

In the **Method Name Derivation** chapter of Spring Data Commons (`SPRING_DATA_COMMONS`), `And` and `Or` allow combining multiple conditions in a query method name. When both keywords appear together, the grouping order determines which records are selected.

This lesson focuses on reading the Boolean structure of derived queries, the limits of grouping inside a name, and how to move to a suitable query mechanism when expressions grow complex. Commons supplies parsing and repository abstractions; the data store module determines execution and supported operators.

## 1. How Do And and Or Combine Conditions?

Suppose each symbol `A`, `B`, `C` represents a clearly defined condition.

| Combination | Meaning |
| --- | --- |
| `A AND B` | Both A and B must hold. |
| `A OR B` | At least one condition holds; both holding also matches. |
| `A AND B AND C` | All three conditions must hold. |
| `A OR B OR C` | At least one of the three conditions holds. |

`Or` does not mean "try the first branch, and only if there is no data run the second branch." It combines conditions within a query, rather than describing a fallback strategy between two repository calls.

Example:

```java
List<Ticket> findByStatusAndPriority(
    TicketStatus status,
    TicketPriority priority
);
```

requires matching both status and priority simultaneously.

Whereas:

```java
List<Ticket> findByStatusOrPriority(
    TicketStatus status,
    TicketPriority priority
);
```

accepts tickets matching the status, matching the priority, or matching both.

The second form generally yields a broader result set given the same data and comparison values. Changing `And` to `Or` is a business change, not a readability tweak to the name.

## 2. Grouping Rule: And Binds Tighter Than Or

In `PartTree` parsing, the condition part is split into `Or` branches; within each branch, parts are joined by `And`. You can picture the general structure as:

```text
(first AND branch)
OR
(second AND branch)
OR
...
```

Therefore:

```text
AAndBOrC
```

is interpreted as:

```text
(A AND B) OR C
```

Whereas:

```text
AOrBAndC
```

is interpreted as:

```text
A OR (B AND C)
```

The fact that the parser splits `Or` branches first does not mean `Or` has higher binding precedence. It creates outer branches, while `And` joins conditions inside each branch. This structure is shown in the [Spring Data Commons PartTree source code](https://github.com/spring-projects/spring-data-commons/blob/main/src/main/java/org/springframework/data/repository/query/parser/PartTree.java).

A quick-reference table, where A, B, C, D are merely condition placeholders:

| Predicate Pattern | Condition Structure |
| --- | --- |
| `AAndBOrC` | `(A AND B) OR C` |
| `AOrBAndC` | `A OR (B AND C)` |
| `AAndBOrCAndD` | `(A AND B) OR (C AND D)` |
| `AOrBOrCAndD` | `A OR B OR (C AND D)` |

The symbolic patterns are not method names to copy verbatim into a repository. Real methods must use property expressions that exist in the domain model.

You should also not infer physical evaluation order from left-to-right text order in the name. This defines condition-combination semantics; the data store may choose a different execution plan.

## 3. An Easy-to-Misread Example: Tenant Condition in Only One Branch

Suppose `Ticket` is mapped according to the module and has these properties:

| Property | Type | Meaning |
| --- | --- | --- |
| `id` | `Long` | Ticket identifier. |
| `tenantId` | `String` | Organization owning the ticket. |
| `status` | `TicketStatus` | For example `OPEN`, `CLOSED`. |
| `priority` | `TicketPriority` | For example `LOW`, `HIGH`. |

Business requirement:

> Within the given tenant, retrieve tickets that are open or have high priority.

Let:

```text
A = tenantId matches the given tenant
B = status matches OPEN
C = priority matches HIGH

Requirement: A AND (B OR C)
```

A name easily written following the natural phrasing:

```java
List<Ticket> findByTenantIdAndStatusOrPriority(
    String tenantId,
    TicketStatus status,
    TicketPriority priority
);
```

However, the actual split is:

```text
Branch 1: TenantId AND Status
Branch 2: Priority

Overall:  (TenantId AND Status) OR Priority
```

The second branch contains no tenant condition. When `HIGH` is passed, high-priority tickets belonging to another tenant can also match the query.

This is a query-contract bug that can exist even though the repository starts up cleanly: the name is valid and all properties exist, yet the expression differs from the business requirement.

### Counterexample Dataset

With target tenant `ACME`:

| id | tenantId | status | priority | Correct Requirement | Method Name Above |
| --- | --- | --- | --- | --- | --- |
| 101 | ACME | OPEN | LOW | Selected. | Selected. |
| 102 | ACME | CLOSED | HIGH | Selected. | Selected. |
| 103 | ACME | CLOSED | LOW | Excluded. | Excluded. |
| 104 | OTHER | CLOSED | HIGH | Excluded. | Wrongly selected. |
| 105 | OTHER | OPEN | LOW | Excluded. | Excluded. |
| 106 | ACME | OPEN | HIGH | Selected. | Selected. |

Ticket 104 is the record that distinguishes the two expressions:

```text
A = false, B = false, C = true

A AND (B OR C)  = false
(A AND B) OR C  = true
```

If you only test with data from tenant ACME, it is very easy to miss this discrepancy.

## 4. No Arbitrary Parentheses Syntax in Derived Method Names

Query method names do not provide Boolean parentheses for authors to specify arbitrary groupings.

You cannot write a Java name like:

```text
findByTenantIdAnd(StatusOrPriority)
```

to express parentheses in the expression. Nor is that a valid Java method name.

Variants adding descriptive words like `Group`, `Grouped`, or `With` do not create grouping on their own. Putting a word in the subject before `By` also does not alter the condition structure after `By`.

Underscores in property expressions help resolve property paths; they are not parentheses for `And` and `Or`. Do not use a name like:

```text
findByTenantIdAnd_StatusOrPriority
```

expecting the condition to become `TenantId AND (Status OR Priority)`.

Similarly, `Distinct`, `Top`, `First`, or `OrderBy` do not alter Boolean combination precedence. They have other responsibilities in the query.

## 5. Rewriting Using Distribution While the Expression Is Still Small

You can transform the requirement:

```text
A AND (B OR C)
```

into:

```text
(A AND B) OR (A AND C)
```

In the example, place the tenant condition in both branches:

```java
List<Ticket> findByTenantIdAndStatusOrTenantIdAndPriority(
    String tenantForStatus,
    TicketStatus status,
    String tenantForPriority,
    TicketPriority priority
);
```

The structure is now:

```text
(tenantId = tenantForStatus AND status = status)
OR
(tenantId = tenantForPriority AND priority = priority)
```

The caller must pass the same tenant in both positions:

```java
List<Ticket> tickets =
    repository.findByTenantIdAndStatusOrTenantIdAndPriority(
        "ACME",
        TicketStatus.OPEN,
        "ACME",
        TicketPriority.HIGH
    );
```

With the dataset above, the expected results are 101, 102, and 106.

### Why Must the Argument Also Be Repeated?

The derived query has two occurrences of the `TenantId` comparison. With equality comparisons in this signature, each occurrence consumes one business value.

| Argument Position | Condition Part Receiving the Value |
| --- | --- |
| 1 | Tenant for the status branch. |
| 2 | Status for the first branch. |
| 3 | Tenant for the priority branch. |
| 4 | Priority for the second branch. |

Java parameter names help readers understand roles; they do not make the framework automatically reuse the first argument for another occurrence of the same property.

If two different tenants are passed, the method expresses two branches across two different tenants. That is no longer the original requirement.

### Wrapping the Call to Keep the Invariant in One Place

A default method can encapsulate repeating the value inside the repository:

```java
import java.util.List;

import org.springframework.data.repository.CrudRepository;

public interface TicketRepository extends CrudRepository<Ticket, Long> {

    List<Ticket> findByTenantIdAndStatusOrTenantIdAndPriority(
        String tenantForStatus,
        TicketStatus status,
        String tenantForPriority,
        TicketPriority priority
    );

    default List<Ticket> findForTenant(
        String tenantId,
        TicketStatus status,
        TicketPriority priority
    ) {
        return findByTenantIdAndStatusOrTenantIdAndPriority(
            tenantId,
            status,
            tenantId,
            priority
        );
    }
}
```

`findForTenant` has an implementation body, so its name does not need to express a derived query. The derivation remains on the abstract method called inside.

This wrapper avoids repeating the argument at every call site; it does not add parenthesizing capability to the parser.

## 6. When Distribution Causes the Name to Bloat

Not every expression should be converted into a long name.

For example:

```text
(A OR B) AND (C OR D)
```

can be distributed into:

```text
(A AND C)
OR
(A AND D)
OR
(B AND C)
OR
(B AND D)
```

The corresponding symbolic form is:

```text
AAndCOrAAndDOrBAndCOrBAndD
```

Just two choice groups already create four branches. Adding more groups makes the branch count grow rapidly, bringing repeated conditions and arguments with it.

Consider switching to another query mechanism when:

- A shared condition must be repeated across many branches.
- There are multiple choice groups or filters toggled dynamically by input.
- Readers have to reconstruct the expression on paper to understand the name.
- Adding one condition requires editing several identical segments.
- There is a risk of passing different values for arguments that must be identical.

Distribution is a choice for expressing logic, not a performance guarantee. Two equivalent representations must be evaluated based on how the module and data store execute them.

## 7. Using a Declared Query to Express Grouping Clearly

With Spring Data JPA, JPQL can express parentheses directly. The example below is **specific to the JPA module**, assuming `Ticket` is the entity name and properties are properly mapped:

```java
import java.util.List;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.JpaSpecificationExecutor;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

public interface TicketJpaRepository
        extends JpaRepository<Ticket, Long>,
                JpaSpecificationExecutor<Ticket> {

    @Query(
        "select t from Ticket t "
        + "where t.tenantId = :tenantId "
        + "and (t.status = :status or t.priority = :priority)"
    )
    List<Ticket> findForTenant(
        @Param("tenantId") String tenantId,
        @Param("status") TicketStatus status,
        @Param("priority") TicketPriority priority
    );
}
```

Here:

- The `status OR priority` group is written with parentheses in JPQL.
- The tenant condition wraps the entire group.
- Tenant has only one named parameter and one position in the signature.
- The name `findForTenant` does not need to encode the Boolean structure when this declared query is selected.

The example assumes the query lookup strategy allows using the `@Query` declaration. Do not apply derived-query name reading in place of active JPQL content. JPA's declaration mechanism is covered in [Spring Data JPA — Query Methods](https://docs.spring.io/spring-data/jpa/reference/jpa/query-methods.html).

Do not take JPA annotations to another module expecting the same query language. If using MongoDB or another store, choose the declared query or criteria API corresponding to that module.

## 8. Using Specification for Groups That Need Dynamic Composition

The JPA repository in the previous section extended `JpaSpecificationExecutor<Ticket>`. You can build individual conditions and combine them into an explicit tree:

```java
import org.springframework.data.jpa.domain.Specification;

Specification<Ticket> sameTenant =
    (root, query, cb) ->
        cb.equal(root.get("tenantId"), tenantId);

Specification<Ticket> requestedStatus =
    (root, query, cb) ->
        cb.equal(root.get("status"), status);

Specification<Ticket> requestedPriority =
    (root, query, cb) ->
        cb.equal(root.get("priority"), priority);

Specification<Ticket> criteria =
    sameTenant.and(requestedStatus.or(requestedPriority));

List<Ticket> tickets = repository.findAll(criteria);
```

In the snippet, `tenantId`, `status`, and `priority` are service input values; `repository` is `TicketJpaRepository`.

The parentheses of the call:

```java
sameTenant.and(requestedStatus.or(requestedPriority))
```

express the intended structure:

```text
sameTenant AND (requestedStatus OR requestedPriority)
```

This is combining `Specification` objects, not embedding parentheses into a method name. `Specification` and `JpaSpecificationExecutor` are capabilities of Spring Data JPA. See [Spring Data JPA — Specifications](https://docs.spring.io/spring-data/jpa/reference/jpa/specifications.html).

With condition-combining APIs, distinguish these two expressions:

```java
sameTenant.and(requestedStatus.or(requestedPriority))
```

and:

```java
sameTenant.and(requestedStatus).or(requestedPriority)
```

The second expression is still `(sameTenant AND requestedStatus) OR requestedPriority`. Switching to another API only helps when the condition tree is constructed accurately.

## 9. Query by Example Does Not Replace Every Boolean Group

Within Commons' scope, Query by Example is an option for multiple filters via probes and matchers. However, it should not be viewed as a blanket fix for all method-name limitations.

`ExampleMatcher.matchingAll()` requires included conditions to all match. `matchingAny()` allows matching any one of the conditions. Switching between those two modes alone does not produce a mixed grouping:

```text
tenantId matches
AND
(status matches OR priority matches)
```

If `matchingAny()` is used across all three properties, the tenant condition also becomes an equal alternative, diverging from the business requirement.

Commons documentation notes that QBE does not support nested Boolean-style property constraint groupings. See [Spring Data Commons — Query by Example](https://docs.spring.io/spring-data/commons/reference/query-by-example.html).

When selecting a tool, consider both the grouping shape you need to express and the store's capabilities: derived query, declared query, JPA Specifications, or a module-appropriate criteria API.

## 10. Null and Optional Filters Do Not Automatically Fix Grouping Structure

The examples in this lesson use fixed tenant, status, and priority values. You should not pass `null` to implicitly mean "ignore this condition" unless the query contract defines that behavior.

For example, the signature:

```java
List<Ticket> findByTenantIdAndStatusOrPriority(
    String tenantId,
    TicketStatus status,
    TicketPriority priority
);
```

still has the structure `(tenant AND status) OR priority` when one argument is null. The meaning of comparing against null depends on the query type and module; it does not turn the condition tree into `tenant AND (status OR priority)`.

If status is an optional filter, define the requirement first:

- When status is omitted, drop only the status branch?
- When status is omitted, skip the entire status/priority group?
- When both are omitted, retrieve all tickets of the tenant or reject the request?

Those choices produce different expressions. A dynamic criteria-building API can express them more clearly than a long set of methods, yet the service must still define the policy.

When a data store has specific semantics for null values, you also need to examine the semantics of each atomic condition. The two-valued Boolean tables in this lesson illustrate grouping errors with non-null data and do not replace the store's null rules.

## 11. Pagination, Sorting, and Merging Two Calls Do Not Replace Proper Grouping

A query method can accept `Pageable` or `Sort`, or declare static sorting with `OrderBy`. Those parts do not change the Boolean condition set.

For example, adding `Pageable` to a query with the wrong structure merely paginates the result set of the wrong structure. It does not add a tenant filter to a branch missing the tenant condition.

Likewise, `Top10` limits the results of the generated query; it does not mean applying a separate limit to each `Or` branch.

### Why Not Simply Run Two Queries and Concatenate Lists?

One might consider two calls:

```text
Query 1: tenant = ACME AND status = OPEN
Query 2: tenant = ACME AND priority = HIGH
```

and then merge the results in Java. However, to replace a grouped query, you would also need to solve:

- Ticket 106 satisfies both queries and could appear twice in the merged list.
- Sorting two lists separately and concatenating them does not produce a proper global order.
- Taking one page from each query and concatenating them is not equivalent to taking one page from the combined result set.
- Two reads can observe data at different points in time.
- Total counts and has-next signals must reflect the combined set, not mechanical addition.

Therefore, merging two lists is not a default replacement for Boolean grouping in a repository. If an application intentionally chooses to merge multiple sources, it needs a dedicated aggregation contract.

## 12. Practice Matching Expressions and Names

First write the business expression with parentheses, then read the method name by `Or` branches.

With:

```text
A = tenantId matches
B = status matches
C = priority matches
```

compare:

| Method Predicate | Expression |
| --- | --- |
| `TenantIdAndStatusOrPriority` | `(A AND B) OR C`. |
| `TenantIdOrStatusAndPriority` | `A OR (B AND C)`. |
| `TenantIdAndStatusOrTenantIdAndPriority` | `(A AND B) OR (A AND C)`, when both tenants receive the same value. |
| `TenantIdAndStatusAndPriority` | `A AND B AND C`. |

In the lesson's dataset:

- Requirement `A AND (B OR C)` selects 101, 102, 106.
- Predicate `TenantIdAndStatusOrPriority` additionally selects ticket 104.
- Predicate using `And` for all three conditions selects 106 because it requires both OPEN and HIGH in ACME.

When verifying a grouped requirement, include representative data for:

1. Matches the shared condition and only the first branch.
2. Matches the shared condition and only the second branch.
3. Matches the shared condition and both branches.
4. Matches the shared condition and neither branch.
5. Does not match the shared condition yet still matches one branch.

The fifth case exposes missing the shared condition in an `Or` branch. In this example, that is ticket 104 belonging to tenant OTHER yet having HIGH priority.

A short method name can fit simple groupings. When conditions must be repeated heavily or it becomes hard to match the name against a parenthesized expression, choose a query mechanism supported by the module that expresses the condition tree directly.
