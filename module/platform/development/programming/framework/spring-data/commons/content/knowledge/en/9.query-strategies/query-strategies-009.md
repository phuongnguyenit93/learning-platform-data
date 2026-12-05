# Choosing Declared Queries vs. Fragments When Requirements Exceed Derivation

## 1. When Method Names Are No Longer Suitable

Spring Data lets you describe many queries using repository method names. This mechanism works well when conditions are short, structure is stable, and operators are supported by the data store module. For example, finding orders by customer and status can be expressed directly in the method name.

As requirements grow, the issue is not only long method names. A query may need grouped conditions, optional parameters, joins, aggregations, store-specific functions, or multiple execution steps. At that point, choose a different form of expression rather than appending more words to the method name.

Within Spring Data Commons, two key directions are:

- **Declared queries:** describe the query through a declaration mechanism supported by the module, such as an annotation or named query.
- **Repository fragments:** declare a custom contract, provide an implementation, and compose that contract into the repository.

Commons provides shared abstractions for repositories, query methods, result types, and composition. Query languages, concrete annotations, and data-access mechanics belong to the integrating module. Your choice must fit both the requirements and the capabilities of the data store.

The implementation examples in this lesson use Spring Data JPA. They must be adapted to the corresponding APIs when using MongoDB, JDBC, or reactive repositories.

## 2. Three Reasons to Move Away from Derived Queries

### 2.1. Still Derivable, but Hard to Read

Consider the method name:

```java
findByCustomerIdAndStatusAndTotalGreaterThanEqualOrderByCreatedAtDescIdDesc
```

This name can fit derivation syntax if the properties and operators are supported by the module. However, when readers have to split apart many segments to understand a common operation, a declared query can present the conditions and ordering more clearly.

There is no universal character count dictating when to switch styles. Better criteria are readability, ease of verifying correctness, and ability to modify requirements without spawning dozens of near-identical methods.

### 2.2. Expressions Beyond Derivation Capabilities

A requirement may need a specialized aggregation, subquery, complex condition grouping, or store-specific function that a method name cannot express clearly or is unsupported.

That does not automatically mean you must write a fragment. If the module's declaration language and execution engine satisfy the requirement, a declared query remains an appropriate option.

### 2.3. Query Shape Changes Based on Inputs

A search screen with many optional filters may require varying sets of predicates, joins, or projections. Writing one method per combination causes the case count to explode whenever a new filter is added.

When a query-construction algorithm or multiple data-access steps are needed, a fragment can provide a clean boundary. Still, if the module already offers a suitable dynamic query abstraction, such as JPA `Specification`, you can use that abstraction without necessarily building a full fragment yourself.

| Situation | Question to Answer |
| --- | --- |
| Long name with fixed structure | Would a declared query be easier to read and verify? |
| Needs structure that cannot be derived | Can the module's declaration language express it? |
| Many dynamic filters | Is there a suitable predicate-building abstraction, or is custom code needed? |
| Multiple execution steps | Is this a data-access algorithm or a business workflow? |
| Store-engine-specific feature | Does a declaration support it, or is a specialized client/API needed? |

## 3. Query Lookup Strategy and Composition Are Two Separate Decisions

Spring Data defines query lookup strategies. In modules that support these strategies, their general meanings are:

| Strategy | Conceptual Handling |
| --- | --- |
| `CREATE` | Build the query from the method name using the module's mechanism |
| `USE_DECLARED_QUERY` | Look up a declared query; if missing, do not fall back to derivation |
| `CREATE_IF_NOT_FOUND` | Look up a declared query first; if absent, try building from the method name |

Configuration syntax, level of support, and error-detection timing depend on the module, version, and repository bootstrap mode. Check the contract of your project's actual version instead of assuming every query is validated at the exact same moment.

Two points to keep clear:

1. **A missing declaration differs from a broken declaration.** Do not expect a declared query with invalid syntax to be silently ignored so the framework tries a derived query instead.
2. **Fragments are a composition mechanism.** They are not an automatic fallback after declaration lookup and derivation fail. The application must provide the interface, implementation, and proper composition setup.

If a fragment is not wired properly, the framework may attempt to treat that method as a query method and report an error about property names. When diagnosing, inspect composition rather than just editing the method name.

## 4. When Should You Use a Declared Query?

A declared query fits when the requirement can be described by a stable expression:

- Conditions and result shape are well-defined.
- Parameter-driven branching remains manageable.
- The module maps parameters and results according to the desired contract.
- Pagination, sorting, and counting can be expressed accurately.
- Reading the query directly helps maintainers understand the operation.

The method name can focus on intent while the annotation or named query holds the execution expression. There is no need to repeat all declared conditions inside a long method name.

There is no single `@Query` annotation shared interchangeably across all modules. `org.springframework.data.jpa.repository.Query` belongs to JPA; its content can be JPQL or a native query depending on configuration. A similarly named annotation in another module may accept a different language and attributes.

## 5. Declared Query Example with JPA

Assume a JPA entity named `PurchaseOrder` with properties:

| Property | Java Type | Meaning |
| --- | --- | --- |
| `id` | `Long` | Order identifier |
| `customerId` | `Long` | Customer identifier |
| `status` | `OrderStatus` | Status |
| `total` | `BigDecimal` | Total amount |
| `createdAt` | `Instant` | Creation timestamp, non-null in this model |

The examples assume the entity already has valid mappings and repository scanning is configured. They focus on query strategy rather than providing a full application or table DDL.

The requirement is to find orders for a customer, with a specified status and minimum total amount. The result needs a page of data plus the total matching order count.

```java
import java.math.BigDecimal;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.Repository;
import org.springframework.data.repository.query.Param;

public interface PurchaseOrderRepository
        extends Repository<PurchaseOrder, Long> {

    @Query(
        value = "select o from PurchaseOrder o "
              + "where o.customerId = :customerId "
              + "and o.status = :status "
              + "and o.total >= :minTotal "
              + "order by o.createdAt desc, o.id desc",
        countQuery = "select count(o) from PurchaseOrder o "
              + "where o.customerId = :customerId "
              + "and o.status = :status "
              + "and o.total >= :minTotal"
    )
    Page<PurchaseOrder> findForCustomer(
            @Param("customerId") Long customerId,
            @Param("status") OrderStatus status,
            @Param("minTotal") BigDecimal minTotal,
            Pageable pageable);
}
```

It can be invoked with a page request without additional sorting:

```java
Pageable pageable = PageRequest.of(0, 20);
Page<PurchaseOrder> result = repository.findForCustomer(
        customerId, OrderStatus.PAID, new BigDecimal("100000"), pageable);
```

The call uses `org.springframework.data.domain.PageRequest`. The service layer must resolve or verify authorization for `customerId` before calling.

Key points:

- `PurchaseOrder`, `customerId`, and `createdAt` in JPQL are entity and property names, not SQL table and column names.
- `@Param` binds parameters to the query expression; inputs are never concatenated directly into JPQL.
- The name `findForCustomer` expresses intent, while the actual conditions reside in the declaration.
- `createdAt desc, id desc` provides deterministic ordering when multiple orders share the same creation timestamp. The example uses the `Long` key as a tie-breaker.
- `countQuery` keeps the same filter conditions without needing sorting. It serves total-count retrieval when pagination requires a count query.
- Do not assume a method returning `Page` always runs exactly two queries; in some cases the framework can infer page totals without a separate count query.

Filter parameters in this example must have valid values. Passing `null` for `status` does not automatically mean omitting the status filter. Parameter semantics must be designed explicitly.

This query is concise enough to remain declared. Creating a fragment solely to forward the raw JPQL string to `EntityManager` adds no concrete benefit.

## 6. When Declarations Become Hard to Maintain

A new requirement might allow choosing a set of statuses, omitting the total filter, applying optional time bounds, and returning only a limited number of newest orders. One approach is writing multiple branches shaped like:

```text
parameter_absent OR condition_on_parameter
```

This can be reasonable when there are few branches, parameter types fit, and execution plans are acceptable. As branch count grows, evaluate:

- Are the semantics of an absent parameter still clear?
- Are empty lists handled properly by the provider and data store?
- Does a filter introduce a join or change the projection?
- Does the count query still preserve every condition?
- How do those `OR` branches affect execution plans on real data?
- Are filter rules being duplicated across multiple queries?

Do not conclude that every query with `OR` fails to use indexes. Optimization capability depends on the database engine, data distribution, indexes, and the specific expression. Writing a fragment does not automatically make a query faster.

If your primary need is composing predicates, inspect your module's built-in dynamic query abstractions. `Specification` belongs to Spring Data JPA; it is not a universal built-in feature of every repository. Query by Example also has limits and does not replace an arbitrary query language.

A fragment proves its value when encapsulating custom construction or execution that built-in mechanisms cannot express cleanly and accurately.

## 7. Design the Fragment Contract Before Writing Queries

For dynamic search, the contract must specify both filter semantics and result shape. In the following example, the rules are:

| Input | Semantics |
| --- | --- |
| `customerId` | Required; supplied by the service after verifying permitted scope |
| `statuses == null` | Do not add a status filter |
| `statuses` empty | No status accepted; return empty result |
| `minTotal == null` | No lower bound on total |
| `minTotal < 0` | Invalid input under this contract |
| `createdFrom` | Inclusive lower bound: `createdAt >= createdFrom` |
| `createdBefore` | Exclusive upper bound: `createdAt < createdBefore` |
| Both time bounds present | Lower bound must be strictly before upper bound |
| `limit` | From 1 to 100; return at most this many items |
| Result | List ordered newest first, with no total count metadata |

Distinguishing `null` from an empty set prevents a critical bug: the caller intends to match no statuses, yet the implementation drops the filter and returns every status.

Limits and ordering are also part of the public contract, not merely details known to the implementation author.

## 8. A Fragment Building Predicates with JPA Criteria

This section uses Java 17 or newer and Jakarta Persistence. Projects using a different persistence namespace or platform must adjust for their integrated version. `EntityManager` and the Criteria API here belong to JPA, not a generic Commons query API.

Types are placed in package `com.example.orders`; entity `PurchaseOrder` has the properties described earlier. In code, each `public` type lives in its own file. The declared example from Section 5 can also live in this package with matching model types.

### 8.1. Criteria Object

```java
package com.example.orders;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.Objects;
import java.util.Set;

public record OrderSearchCriteria(
        Long customerId,
        Set<OrderStatus> statuses,
        BigDecimal minTotal,
        Instant createdFrom,
        Instant createdBefore) {

    public OrderSearchCriteria {
        Objects.requireNonNull(customerId, "customerId");

        // null: do not filter. Non-null sets are copied.
        // Set.copyOf also rejects null elements.
        statuses = statuses == null ? null : Set.copyOf(statuses);

        if (minTotal != null && minTotal.signum() < 0) {
            throw new IllegalArgumentException("minTotal must be non-negative");
        }
        if (createdFrom != null && createdBefore != null
                && !createdFrom.isBefore(createdBefore)) {
            throw new IllegalArgumentException("Invalid time range");
        }
    }
}
```

Illustrative enum:

```java
package com.example.orders;

public enum OrderStatus {
    NEW, PAID, SHIPPED, CANCELLED
}
```

The real model must keep the enum aligned with storage representation and state-transition rules. A search fragment does not govern order business workflows on its own.

### 8.2. Fragment Interface

```java
package com.example.orders;

import java.util.List;

public interface PurchaseOrderSearch {
    List<PurchaseOrder> searchLatest(OrderSearchCriteria criteria, int limit);
}
```

The interface expresses the caller's need without exposing `EntityManager`, the Criteria API, or provider-specific query builders.

### 8.3. Implementation

```java
package com.example.orders;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

import jakarta.persistence.EntityManager;
import jakarta.persistence.criteria.CriteriaBuilder;
import jakarta.persistence.criteria.CriteriaQuery;
import jakarta.persistence.criteria.Predicate;
import jakarta.persistence.criteria.Root;
import org.springframework.transaction.annotation.Transactional;

public class PurchaseOrderSearchImpl implements PurchaseOrderSearch {
    private final EntityManager entityManager;

    public PurchaseOrderSearchImpl(EntityManager entityManager) {
        this.entityManager = Objects.requireNonNull(entityManager);
    }

    @Override
    @Transactional(readOnly = true)
    public List<PurchaseOrder> searchLatest(
            OrderSearchCriteria criteria, int limit) {

        Objects.requireNonNull(criteria, "criteria");
        if (limit < 1 || limit > 100) {
            throw new IllegalArgumentException("limit must be in [1, 100]");
        }

        if (criteria.statuses() != null && criteria.statuses().isEmpty()) {
            return List.of();
        }

        CriteriaBuilder cb = entityManager.getCriteriaBuilder();
        CriteriaQuery<PurchaseOrder> query =
                cb.createQuery(PurchaseOrder.class);
        Root<PurchaseOrder> order = query.from(PurchaseOrder.class);
        List<Predicate> predicates = new ArrayList<>();

        predicates.add(cb.equal(
                order.get("customerId"), criteria.customerId()));

        if (criteria.statuses() != null) {
            predicates.add(order.get("status").in(criteria.statuses()));
        }
        if (criteria.minTotal() != null) {
            predicates.add(cb.greaterThanOrEqualTo(
                    order.<BigDecimal>get("total"), criteria.minTotal()));
        }
        if (criteria.createdFrom() != null) {
            predicates.add(cb.greaterThanOrEqualTo(
                    order.<Instant>get("createdAt"), criteria.createdFrom()));
        }
        if (criteria.createdBefore() != null) {
            predicates.add(cb.lessThan(
                    order.<Instant>get("createdAt"), criteria.createdBefore()));
        }

        query.select(order)
                .where(predicates.toArray(new Predicate[0]))
                .orderBy(
                        cb.desc(order.get("createdAt")),
                        cb.desc(order.get("id")));

        return entityManager.createQuery(query)
                .setMaxResults(limit)
                .getResultList();
    }
}
```

The customer condition is always added regardless of whether the caller picks optional filters. Input values pass through the Criteria API rather than being concatenated into a JPQL string.

Property names such as `"createdAt"` remain string literals that must be maintained alongside the entity. The Criteria API does not automatically make every property name compile-time safe. A project can use the static metamodel if appropriate generation and usage are configured.

`@Transactional(readOnly = true)` belongs to Spring's transaction mechanism. The example assumes transaction management is enabled and the implementation is Spring-managed. This annotation does not grant permissions and does not prove the database blocks every write in every configuration.

### 8.4. Composing into the Repository

```java
package com.example.orders;

import java.util.Optional;
import org.springframework.data.repository.Repository;

public interface PurchaseOrderRepository
        extends Repository<PurchaseOrder, Long>, PurchaseOrderSearch {

    Optional<PurchaseOrder> findById(Long id);
}
```

Under a configuration using the `Impl` suffix, the name `PurchaseOrderSearchImpl` pairs with the `PurchaseOrderSearch` fragment interface. Place the implementation within an appropriate discovery scope or register it using the module's custom implementation mechanism.

This interface version illustrates fragment composition instead of the separate interface declaration in Section 5. In a real application, you can also keep `findForCustomer` with its annotation on this interface. A single repository can simultaneously host derived, declared, and fragment methods.

Running the example also requires mapped entities, a properly integrated `EntityManager`, JPA configuration, and transaction management. A matching implementation name does not replace those steps.

### 8.5. Scope of the Result

The fragment builds a query with varying predicates, a row limit, and deterministic ordering. It does not compute totals, does not support offsets, and does not return a `Page`.

A list containing exactly `limit` elements does not prove more data follows. If next-page knowledge is needed, adopt an appropriate mechanism such as reading one extra item and returning a suitable contract.

A mandatory `customerId` maintains filter scoping, but does not enforce authorization on its own. The service layer must resolve the authorized customer rather than accepting arbitrary IDs from requests and assuming having a filter makes it safe.

Nor does `findById` automatically inherit `searchLatest`'s customer condition. If a policy must apply across all accesses or all tenants, design and verify those other access paths as well.

## 9. Comparing by the Nature of the Work

The two examples above are not the same contract written two ways. The declared query returns a page with total count; the fragment returns a bounded list under dynamic filters without a total count. When comparing approaches in a project, keep contracts equivalent for a fair evaluation.

| Criterion | Favors Declared Query | Favors Fragment |
| --- | --- | --- |
| Structure | Stable, single readable expression | Needs query-building algorithm or structural branching |
| Optional parameters | Few, with clear meaning | Many, requiring selective addition/omission of predicates or joins |
| Store capabilities | Already supported by annotation or named query | Needs API/client capabilities not covered by declarations |
| Result shape | Mappable by built-in mechanisms | Needs custom combination or transformation with clear boundaries |
| Execution steps | Single query plus count if needed | Multiple deliberate data-access steps |
| Maintainability | Query directly communicates the requirement | Builder code is clearer than a heavily branched declaration |
| Transactions | Must align with method and module config | Must preserve contracts across custom operations |
| Performance | Must be measured on the actual query | Also must be measured on the actual query |

A complex yet fixed SQL query can fit a native declaration well if the module supports the needed parameters, mapping, and pagination. Conversely, a simple query whose structure shifts across many options can fit a query builder better.

SQL length or Java line count is not the sole metric. Evaluate correctness, readability, required control, and maintenance cost.

## 10. Designing Pagination, Sorting, and Projections Alongside Queries

### 10.1. Choose the Right Result Contract

- `List<T>` fits when you need a result set without promising pagination metadata.
- `Slice<T>` fits when you need a slice of data plus whether more remains, subject to module integration capabilities.
- `Page<T>` fits when you need total element or page counts and have a sound way to determine the total.
- Projections or DTOs fit when you need a subset of fields or a specific aggregated shape.

Do not wrap a list into a `Page` using the list's size as the total unless you have proof that the entire matching dataset was read.

### 10.2. Data Query and Count Query Must Share the Same Semantics

If data is restricted by permissions, status, or tenant, the count must include the matching conditions. An inaccurate total count breaks pagination UI and can leak information outside the user's scope.

One-to-many joins can cause a root entity to appear across multiple intermediate rows. Clarify whether the goal is counting root entities, detail rows, or grouped aggregates. `count`, `count(distinct ...)`, and group counts cannot be swapped mechanically.

When building data and count queries with Criteria yourself, never reuse the same `Predicate` or `Root` instance from one query in another. They are bound to the query structure under construction. You can share a rule-building helper, then construct fresh predicates per query and root.

### 10.3. Sorting Needs Explicit Rules

User-supplied sort inputs must map through allowed properties or choices. Regular bound parameters are for values and do not safely turn arbitrary strings into column names or `ORDER BY` clauses.

Fragments do not apply `Pageable` or `Sort` automatically just because a parameter has that type. The implementation must enforce the proper semantics or reject unsupported choices.

A tie-breaker key gives deterministic ordering when primary values match. However, that ordering does not stop underlying data from shifting between two page reads. If consistency under concurrent writes is required, evaluate transactions, snapshots, or an appropriate pagination strategy.

### 10.4. Joins and Projections Can Alter Costs

Collection fetch joins combined with pagination can cause issues with row counts, data volume read, or how the provider applies limits. Adding `distinct` is not always a sufficient fix.

One approach is fetching a page of identifiers first, then loading related data for that identifier set. That approach must preserve ordering, access scope, and consistent semantics across steps; adopt it only when appropriate for the module and verified by measurements.

Projections express the returned data shape without guaranteeing every query reads only the exact columns you imagine. Inspect the executed query and projection handling, especially with nested relations or additional expressions.

## 11. Common Mistakes

### Creating a Fragment for Every Long Query

If a fixed query can be expressed clearly via a declaration, moving it to a fragment may only add boilerplate and configuration overhead. Identify concrete benefits before converting.

### Cramming Every Branch into an Unreadable Declaration

When distinguishing "parameter omitted", "no matching value", and "unauthorized" becomes hard, adding special branches easily breaks semantics. Separate the search contract and evaluate dynamic query abstractions or fragments.

### Treating Fragments as Portable Across All Data Stores

A fragment interface can be store-independent, yet an implementation using `EntityManager` is tied to JPA. Switching data stores requires rewriting the implementation and re-evaluating semantics, not merely swapping dependencies.

### Concatenating Input into Query Strings

Fragments allow custom code, which also allows writing unsafe code. Never concatenate request values directly into JPQL or SQL. Dynamic structures and field names must map through controlled allowlists; values must go through the API's parameterization mechanism.

### Turning Errors into Empty Results

Syntax errors, connection failures, and "no matching data" have different meanings. Catching all exceptions and returning an empty list prevents callers from distinguishing failures and handling them properly.

### Putting Multi-System Workflows Inside a Fragment

Reading an order, calling a payment gateway, sending an email, and updating status usually belong in a service or business orchestrator. Fragments fit encapsulating custom data access, not serving as the default home for all order-related actions.

### Assuming Hand-Written Code Is Automatically Faster

A fragment can still suffer from N+1 queries, missing index predicates, over-fetching, or unnecessary counts. Performance depends on the executed query and workload, not on where the query expression lives.

## 12. Verification When Changing Implementation Style in a Project

When replacing a derived query with a declared query or fragment, first identify which behaviors stay preserved and which change intentionally.

| Verification Group | Cases to Check |
| --- | --- |
| Mandatory scope | Orders of other customers never appear |
| Status | No filter, single status, multiple statuses, empty set |
| Total bounds | Equal to bound, below bound, no bound |
| Time bounds | Equal to lower bound included; equal to upper bound excluded |
| Ordering | Multiple orders sharing `createdAt` keep deterministic secondary order |
| Limits | Reject out-of-range values; returned count never exceeds limit |
| Pagination | Total matches filters, no unintended duplicate counting |
| Composition | Calls through the real repository bean reach the right fragment |
| Infrastructure errors | Not swallowed into misleading empty results |
| Module capabilities | Mappings, parameter types, and queries match the active provider |

Unit tests can guard criteria validation logic, yet cannot prove JPQL or Criteria executes properly on the provider. Pair them with integration tests matching the project's data store.

For database-specific features, do not rely solely on a different test database engine and conclude full compatibility. Execution plans and expression semantics can differ.

If performance is the goal, compare identical filters, result shapes, and representative data. Dropping the count to return `List` reduces one piece of work while changing the contract from `Page`; that alone does not prove a fragment is faster for the same capability.

## 13. Selection Workflow in Practice

1. **Write down the query contract:** data scope, filters, `null`/empty-set semantics, ordering, limits, result shape, and errors.
2. **Check derivability:** if the name is short, semantically accurate, and supported, keep using it.
3. **Try a declared expression:** prefer a stable, readable expression mappable by the module.
4. **Evaluate dynamic abstractions:** if mostly composing predicates, check built-in module solutions.
5. **Choose a fragment for concrete reasons:** keep the contract clean and encapsulate store dependencies in the implementation.
6. **Design results together with query and count:** check requirements before choosing `Page`, `Slice`, `List`, or a projection.
7. **Verify the real call path:** including composition, transactions, mappings, and boundary cases to protect.
8. **Document the rationale:** e.g., fixed query, custom count for a join, or fragment to construct filter-dependent joins.

You can move one method to a fragment while keeping other declared methods on the same repository. There is no need to force a single mechanism across an entire module when queries have different natures.

## 14. Self-Assessment Scenarios

### A. Multiple Joins with a Fixed Structure

An aggregate report across three relations always uses the same conditions and returns a fixed DTO. The module's declaration language supports both the query and mapping.

Explain why the number of joins alone is not enough to choose a fragment. Identify the count, mapping, and provider factors to verify.

### B. Empty Status Set

An endpoint receives an empty set meaning no statuses were selected to view. The implementation drops the `IN` condition and returns all customer orders.

Identify the contract flaw, how to fix it, and the test case to verify. Distinguish "do not apply filter" from "no elements accepted".

### C. Broken Declaration Expecting Fallback

The project looks up declared queries first and only derives when missing. A declared query references a nonexistent property; the author expects the framework to fall back to the method name.

Explain why you should not rely on that expectation. State factors that affect when the error is detected.

### D. Fragment Faster Because Count Was Dropped

The team switches from `Page<PurchaseOrder>` to a fragment returning `List<PurchaseOrder>` and observes lower latency. The UI still needs total page count.

Point out how the contract changed, what work was omitted, and how to re-compare both solutions against identical requirements.

### E. Changing Data Stores

The application wants to keep `PurchaseOrderSearch`, while the current implementation uses the Jakarta Persistence Criteria API.

Separate the contract parts that can stay from the implementation that must be replaced. Re-evaluate pagination, timestamp types, ordering, transactions, and filter expressiveness in the new module.