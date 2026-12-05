# Querydsl Extension Limits Compared to Full Store Query APIs

A repository can accept a Querydsl `Predicate` and still not let the caller dictate the entire query structure. Distinguishing these two levels helps avoid trying to turn a filter mechanism into a tool for every join, report, relationship-fetching, or bulk data operation requirement.

This lesson belongs to the **Querydsl Integration** chapter of **SPRING_DATA_COMMONS**. The focus is the boundary between Spring Data's shared abstraction and the query API of a specific store module. Execution examples use Spring Data JPA; for other stores, choose the corresponding integration and API.

After this lesson, you will be able to:

- Explain what `QuerydslPredicateExecutor` allows configuring.
- Distinguish record-filtering predicates from SELECT, FROM, JOIN, and GROUP BY structures.
- Recognize capabilities that may be extended through fluent queries depending on version.
- Move requirements beyond executor scope into a repository fragment.
- Verify results, counts, relationship loading, and query cost properly.

## 1. What Is the "Querydsl Extension" in Spring Data?

In this lesson, "Querydsl extension" primarily refers to a repository's capability to implement `QuerydslPredicateExecutor<T>`.

Example with JPA:

~~~java
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.querydsl.QuerydslPredicateExecutor;

public interface CustomerRepository
        extends JpaRepository<Customer, Long>,
                QuerydslPredicateExecutor<Customer> {
}
~~~

Assumptions:

- `Customer` is a validly mapped JPA entity.
- Q-types have been generated properly and are discoverable by the integration.
- Querydsl dependencies, processor, and Spring Data module are compatible.
- The store and query type support the expressions used.

The caller can build conditions:

~~~java
QCustomer customer = QCustomer.customer;

Predicate predicate = customer.active.isTrue()
    .and(customer.displayName.containsIgnoreCase("an"));
~~~

Then ask the repository to execute:

~~~java
Page<Customer> result = repository.findAll(
    predicate,
    PageRequest.of(
        0,
        20,
        Sort.by("id").ascending()
    )
);
~~~

This is a valuable usage pattern: the caller describes the **condition selecting customers**, while the implementation constructs a query for the domain type `Customer`.

However, the caller has not supplied a complete query object that can arbitrarily swap data sources, select aggregate expressions, or add fetch joins.

### 1.1. Distinguishing Three Layers of Naming

| Layer | Role |
|---|---|
| Querydsl core and Q-types | Creates paths, typed expressions, and predicates |
| Spring Data Querydsl extension | Passes predicates into predefined repository operations |
| Backend query API | Builds and executes query structures suited to the storage technology |

In a JPA application, the query API might be Querydsl JPA with `JPAQueryFactory`, JPA Criteria, or JPQL. When database-specific SQL features are needed, you may need an SQL API or appropriate native query.

In MongoDB, the aggregation pipeline has a different model from JPQL. A repository accepting predicates does not automatically become a tool for building arbitrary pipelines.

"Full API" must therefore always be understood within the scope of a specific backend. Querydsl JPA offers far more query-building control than the executor, yet remains bounded by JPQL, the provider, and the database.

## 2. What Does the Executor Allow?

Common operations on `QuerydslPredicateExecutor` include:

| Operation | Primary Contract |
|---|---|
| `findOne(predicate)` | Find the unique result if present |
| `findAll(predicate)` | Fetch root entities matching the condition |
| `findAll(predicate, sort)` | Filter and sort |
| `findAll(predicate, pageable)` | Filter and paginate |
| `OrderSpecifier` overloads | Sort via Querydsl expressions per supported API |
| `count(predicate)` | Count root entities matching the condition |
| `exists(predicate)` | Check whether a matching result exists |

In supporting versions, there is also `findBy(predicate, queryFunction)` to configure how results are retrieved via a fluent query.

What they share is that the executor operates on a root domain type and a predefined set of operations. It does not directly accept a `JPAQuery` object carrying arbitrary caller-configured clauses.

### 2.1. Do Not Equate Executor Limits with Querydsl Limits

You can write:

~~~java
BooleanExpression adults = customer.age.goe(18);
~~~

This proves Querydsl can express the age condition.

It does not prove the executor has a parameter to configure:

~~~text
SELECT a SUM expression
FROM multiple sources
JOIN with custom structure
GROUP BY customer
HAVING total amount exceeds threshold
~~~

`Predicate` is one part of a query, typically acting as the condition. A full query also involves data sources, selection lists, joins, grouping, aggregations, ordering, and execution options.

## 3. Map of Capabilities and Limits

| Requirement | Repository Extension | When Another Query API Is Needed |
|---|---|---|
| Filter by root entity properties | Well suited | When an expression is unsupported by the module |
| AND, OR, NOT groups | Expressible by predicate | When query structure changes beyond conditions |
| Sorting and pagination | Corresponding operations exist | When custom pagination or count strategies are needed |
| Returning root entities | Common usage path | When the result is a different aggregate model |
| Projection via fluent query | May be available depending on version and module | When arbitrary SELECT lists or aggregates are needed |
| Traversing relationship paths | May trigger corresponding backend query behavior | When explicit join control is required |
| Subqueries inside a predicate | Usable if supported by backend and integration | When the entire query exceeds executor capabilities |
| Fetch join | No general parameter for arbitrary caller configuration | Module-specific query API or relationship loading mechanism |
| GROUP BY, HAVING | No general operation to define this structure | Query API supporting aggregation |
| Bulk UPDATE, DELETE via Querydsl expressions | Outside predicate executor contract | Appropriate update/delete API |
| CTEs, window functions, database-specific syntax | Outside the shared contract | API and backend supporting that feature |

This table avoids two misconceptions:

- "Having the Querydsl extension gives all of Querydsl's capabilities."
- "Because the executor does not expose join configuration, no predicate involving relationships or subqueries can work."

Examine carefully what sits inside the predicate versus what requires changing the query structure managed by the implementation.

## 4. Relationships and Subqueries: Boundaries to Understand Precisely

### 4.1. A Relationship Path Is Not Full Control Over Joins

Suppose `Customer` has `address.city`:

~~~java
Predicate predicate = customer.address.city.eq("Ha Noi");
~~~

If mapping and backend support it, the condition can be translated into an appropriate query. In JPA, accessing a relationship may entail JPQL/provider join semantics.

However, the expression above does not let the caller explicitly dictate:

- Which join must be LEFT JOIN vs. INNER JOIN.
- Which conditions belong in ON rather than WHERE.
- Which relationships must be fetched alongside the root entity.
- How to avoid duplicating roots when joining a to-many relationship.

Therefore, do not use the existence of a nested path to infer control over the entire join strategy.

### 4.2. A Predicate Can Contain EXISTS

Suppose `PurchaseOrder` has a `customer` relationship and status `PAID`. With Querydsl JPA and a backend supporting the corresponding query:

~~~java
import com.querydsl.core.types.Predicate;
import com.querydsl.jpa.JPAExpressions;

QCustomer customer = QCustomer.customer;
QPurchaseOrder order = QPurchaseOrder.purchaseOrder;

Predicate hasPaidOrder = JPAExpressions
    .selectOne()
    .from(order)
    .where(
        order.customer.eq(customer),
        order.status.eq(OrderStatus.PAID)
    )
    .exists();

Predicate predicate = customer.active.isTrue()
    .and(hasPaidOrder);

Iterable<Customer> customers = repository.findAll(predicate);
~~~

The intent is to select active customers who have at least one paid order.

This is an example of a subquery structure encapsulated inside a predicate. It does not turn the output into a total-revenue report, change the outer query's SELECT list, or let the caller configure fetch joins arbitrarily.

Q-types and roots in the expression must match the model used by the executor. A type-valid expression still needs verification against the actual adapter.

## 5. Fluent Queries Extend Result Retrieval Within Bounds

If the version of `QuerydslPredicateExecutor` and the module support it:

~~~java
public interface CustomerView {
    Long getId();
    String getDisplayName();
}
~~~

~~~java
List<CustomerView> rows = repository.findBy(
    predicate,
    query -> query
        .as(CustomerView.class)
        .all()
);
~~~

This example assumes the module supports interface projections for this execution path.

It shows you should not claim the executor "can only return entities and never projections." Capabilities depend on the fluent API and implementation.

However, switching to a projection of entity properties differs from building:

~~~text
customerId, customerName, SUM(order.totalAmount)
GROUP BY customerId, customerName
HAVING SUM(order.totalAmount) >= threshold
~~~

Specific terminal operations and configuration methods must be verified for the version in use. Having `findBy` does not mean the callback is a miniature `JPAQueryFactory` with every Querydsl JPA operation.

## 6. Example Beyond Executor Scope: Revenue Report

Requirement:

> Find active customers who have paid orders within a time period; compute total revenue per customer; include only totals meeting a threshold, and sort descending by revenue.

Sample model:

| Type | Properties Needed |
|---|---|
| `Customer` | `id: Long`, `displayName: String`, `active: Boolean` |
| `PurchaseOrder` | `id: Long`, `customer: Customer`, `status: OrderStatus`, `totalAmount: BigDecimal`, `placedAt: Instant` |
| `OrderStatus` | Has value `PAID` |

Assumptions:

- `totalAmount` and `placedAt` are non-null.
- All amounts are summed in the same currency unit.
- The time period has the half-open shape `[fromInclusive, toExclusive)`.
- The report considers only customers with at least one PAID order in the period.
- The Querydsl JPA setup has Q-types for both entities.

A predicate can describe the conditions:

~~~text
customer.active = true
order.status = PAID
order.placedAt >= fromInclusive
order.placedAt < toExclusive
~~~

Yet to produce the report, you also need:

~~~text
SELECT customer.id, customer.displayName, SUM(order.totalAmount)
FROM PurchaseOrder
JOIN customer
GROUP BY customer.id, customer.displayName
HAVING SUM(order.totalAmount) >= minimumRevenue
ORDER BY SUM(order.totalAmount) DESC, customer.id ASC
~~~

This is a change in **result shape and query structure**, not merely adding a condition to a `findAll` returning `Customer`.

## 7. Encapsulating the Full Query in a Repository Fragment

### 7.1. Declaring the Result Type

~~~java
import java.math.BigDecimal;

public final class CustomerRevenue {

    private final Long customerId;
    private final String customerName;
    private final BigDecimal revenue;

    public CustomerRevenue(
            Long customerId,
            String customerName,
            BigDecimal revenue) {
        this.customerId = customerId;
        this.customerName = customerName;
        this.revenue = revenue;
    }

    public Long getCustomerId() {
        return customerId;
    }

    public String getCustomerName() {
        return customerName;
    }

    public BigDecimal getRevenue() {
        return revenue;
    }
}
~~~

This is a report-row DTO, not a customer entity temporarily given a total-amount property.

### 7.2. Defining the Fragment Contract

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;

public interface CustomerReportRepository {

    List<CustomerRevenue> findTopRevenue(
        Instant fromInclusive,
        Instant toExclusive,
        BigDecimal minimumRevenue,
        int limit
    );
}
~~~

The main repository combines both common operations and the custom query:

~~~java
public interface CustomerRepository
        extends JpaRepository<Customer, Long>,
                QuerydslPredicateExecutor<Customer>,
                CustomerReportRepository {
}
~~~

Examples represent snippets in separate files within the appropriate application package. Repository imports were introduced earlier.

### 7.3. Implementing with Querydsl JPA

The example below uses the `jakarta.persistence` annotation/API system. Projects using another persistence system must select compatible dependency settings; do not mix two systems merely by changing one import.

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;

import jakarta.persistence.EntityManager;

import org.springframework.transaction.annotation.Transactional;

import com.querydsl.core.types.Projections;
import com.querydsl.core.types.dsl.NumberExpression;
import com.querydsl.jpa.impl.JPAQueryFactory;

public class CustomerReportRepositoryImpl
        implements CustomerReportRepository {

    private final JPAQueryFactory queryFactory;

    public CustomerReportRepositoryImpl(
            EntityManager entityManager) {
        this.queryFactory = new JPAQueryFactory(entityManager);
    }

    @Override
    @Transactional(readOnly = true)
    public List<CustomerRevenue> findTopRevenue(
            Instant fromInclusive,
            Instant toExclusive,
            BigDecimal minimumRevenue,
            int limit) {

        if (fromInclusive == null || toExclusive == null
                || !fromInclusive.isBefore(toExclusive)) {
            throw new IllegalArgumentException(
                "Start of time range must be before end"
            );
        }

        if (minimumRevenue == null
                || minimumRevenue.signum() < 0) {
            throw new IllegalArgumentException(
                "Minimum revenue threshold must be non-negative"
            );
        }

        if (limit < 1 || limit > 1000) {
            throw new IllegalArgumentException(
                "Limit must be between 1 and 1000"
            );
        }

        QCustomer customer = QCustomer.customer;
        QPurchaseOrder order = QPurchaseOrder.purchaseOrder;

        NumberExpression<BigDecimal> revenue =
            order.totalAmount.sum();

        return queryFactory
            .select(Projections.constructor(
                CustomerRevenue.class,
                customer.id,
                customer.displayName,
                revenue
            ))
            .from(order)
            .join(order.customer, customer)
            .where(
                customer.active.isTrue(),
                order.status.eq(OrderStatus.PAID),
                order.placedAt.goe(fromInclusive),
                order.placedAt.lt(toExclusive)
            )
            .groupBy(
                customer.id,
                customer.displayName
            )
            .having(revenue.goe(minimumRevenue))
            .orderBy(
                revenue.desc(),
                customer.id.asc()
            )
            .limit(limit)
            .fetch();
    }
}
~~~

The implementation name follows the fragment convention `CustomerReportRepository` plus the `Impl` suffix. Fragment discovery also depends on package scanning and the application's repository configuration.

This query gives the caller a narrow business contract: fetch a revenue report with validated parameters. Join, aggregate, and projection details remain inside the implementation.

### 7.4. Decisions to Read in the Example

| Component | Decision |
|---|---|
| `from(order)` | Starts from orders rather than from customers who have no orders |
| `join(order.customer, customer)` | Links orders to customers for filtering and reading info |
| `where(...)` | Excludes out-of-range orders, wrong statuses, or inactive customers |
| `groupBy(...)` | One group per customer |
| `having(...)` | Filters after summing revenue |
| `orderBy(...)` | Orders by revenue, adding id to break ties |
| `limit(limit)` | Caps the number of report rows returned |
| `Projections.constructor` | Constructs the DTO from SELECT expressions |

If you need to include customers with no orders at zero revenue, the contract and query must change. Do not merely remove a WHERE condition and assume those customers will appear automatically.

### 7.5. Constructor Projections Also Have Type-Checking Limits

Paths like `order.totalAmount` are typed. Yet `Projections.constructor` does not turn every mismatch between the expression list and the DTO constructor into a compile-time error.

Verify that constructor parameter types and order match. Projection options that generate dedicated metadata can increase checking, at the cost of additional code-generation configuration and dependencies. In every approach, still test the mapped output.

## 8. Report Count Differs from Root Entity Count

Suppose within the period there are:

| Customer | PAID Orders | Total |
|---|---|---|
| C01 | 80 and 70 | 150 |
| C02 | 200 | 200 |
| C03 | 90 | 90 |

With threshold 100:

- There are 4 order rows.
- There are 3 customers with PAID orders.
- There are 2 revenue groups meeting the threshold.

If paginating the report, the valid total number of elements is **2 groups**, not 4 orders or 3 customers.

Calling `repository.count(predicate)` on the `Customer` repository counts under the root entity contract. It does not automatically know to count the remaining groups after HAVING in a separate report query.

Similarly, `countDistinct(customer.id)` using only pre-aggregation conditions may not equal the number of groups after HAVING.

For complex grouped queries, design a count query with matching semantics. Some ways of counting via derived tables or CTEs may not be expressible in standard JPQL; in that case choose a backend-appropriate approach rather than forcing it into an unsupported API.

If the product only needs a top-N list and not a total group count, a bounded `List<CustomerRevenue>` contract may suffice. Do not construct a `Page` with an estimated total from a non-equivalent count query.

## 9. Joining to Filter Is Not the Same as Fetching Relationships

A query selecting `Customer` via a condition on orders does not guarantee the orders collection has been loaded.

Distinguish:

| Purpose | Question |
|---|---|
| Join or EXISTS for filtering | Which customers satisfy the condition? |
| Relationship fetching | Which related data is loaded alongside the result? |
| DTO projection | Which values are needed to build a result row? |

Returning entities and then accessing lazy relationships can trigger additional queries. A correct predicate is not enough to prove a read path avoids N+1.

The executor's general contract has no parameter for callers to add arbitrary fetch joins. The JPA module may provide separate mechanisms such as entity graphs, method metadata, or custom query APIs. Verify how the integration applies them rather than assuming an annotation or graph takes effect on every call path.

### 9.1. Fetching Collections with Pagination Requires Custom Design

Joining one customer with many orders can produce multiple rows for a single customer. Applying a limit across joined rows does not necessarily yield a complete page of customers.

Depending on provider and configuration, combining pagination with collection fetching can lead to warnings, in-memory limits, or errors. Adding DISTINCT alone does not resolve all conflicts between joined row counts and root entity counts.

A strategy often worth evaluating:

1. Select a page of customer identifiers using the filter and deterministic ordering.
2. Fetch related data for that identifier set in a separate query.
3. Restore page ordering, since an IN condition does not guarantee preserving input order.
4. Define consistency requirements if data changes between the two reads.

This is the design of a specific query path. The executor cannot infer that entire strategy from a predicate alone.

## 10. Backend APIs Have Their Own Boundaries Too

### 10.1. Querydsl JPA Is Not an API for Every SQL Construct

`JPAQueryFactory` provides a way to build queries for the JPA model. It gives clearer control over SELECT, FROM, JOIN, WHERE, GROUP BY, and HAVING than the executor.

Still, it remains subject to JPQL and provider limits. Do not assume you can use every CTE, window function, JSON operator, or database-specific syntax through standard Querydsl JPA.

When requirements rely on specific SQL features, evaluate an SQL API or suitable native query and confirm how results are mapped.

### 10.2. Querydsl SQL Uses a Different Metadata Model

Table query metadata in Querydsl SQL is not the same as entity Q-types in Querydsl JPA.

A JPA Q-type represents entity paths; SQL metadata must represent tables, columns, and SQL-level relational info. Therefore, do not take a `QCustomer` generated for JPA and assume it serves as table metadata usable across every backend.

When moving from entity queries to direct SQL queries, revisit:

- Metadata and code generation.
- Data type mapping.
- Transaction participation.
- Result construction.
- Rules previously handled by the JPA provider.

### 10.3. MongoDB Has Its Own Query and Aggregation Model

In a module with Querydsl integration for MongoDB, predicates remain a scoped abstraction.

Needs such as multi-stage pipelines, `unwind`, grouping, computed fields, or lookups should be expressed using APIs supported by the MongoDB module, such as appropriate `MongoTemplate` aggregation abstractions.

Do not carry the "JPA fetch join" concept verbatim over to MongoDB. Nor should you assume a predicate repository can replace the entire aggregation pipeline.

### 10.4. Execution Options Belong to the Module

Locks, hints, timeouts, fetch sizes, collations, and similar options are not part of a uniform predicate contract applied identically across all stores.

A module may provide dedicated annotations, metadata, or APIs for certain options. When needed, verify that the specific call path honors and executes the configuration.

## 11. Predicate Executor Is Not a Bulk DML API

`QuerydslPredicateExecutor` provides predicate-based query operations. It has no shared contract letting callers execute arbitrary Querydsl UPDATE or DELETE expressions.

Example of a bulk update intent in Querydsl JPA:

~~~java
// Illustration inside a properly transacted update operation.
long changed = queryFactory
    .update(customer)
    .set(customer.active, false)
    .where(customer.status.eq(CustomerStatus.CLOSED))
    .execute();
~~~

This snippet uses the query API directly, not a method on the predicate executor.

In JPA, bulk DML has different semantics from loading entities individually and updating them through the entity lifecycle:

- The persistence context may still hold stale state.
- Entity-lifecycle callbacks and auditing are not automatically applied as they are during per-entity updates.
- Versioning, synchronization, and transaction needs must be designed explicitly.

Do not switch to bulk updates merely because they accept the same kind of predicate while overlooking those differences.

## 12. Web Binding Does Not Expand Query Structure

Spring Data can provide web integration converting request parameters into predicates and allowing binding customization.

When using that mechanism, distinguish:

| Component | What It Does |
|---|---|
| Web binding | Converts input values into conditions on configured paths |
| Predicate executor | Executes repository operations with the predicate |
| Store query API | Determines query structure within backend bounds |

Customizing how a field binds to `containsIgnoreCase` or restricting which properties participate in filters does not add GROUP BY, fetch joins, or aggregation pipelines.

A reporting endpoint should generally accept an explicit parameter DTO and call a fragment with a clear business contract, rather than trying to express an entire report through binding parameters on an entity-search endpoint.

## 13. Choosing Where to Stop Using the Abstraction by Requirement

You can classify a new requirement using these questions:

1. **Is the result still the root entity or an executor-supported projection?**
2. **Does the requirement only change filter conditions, sorting, and result retrieval, or does it change data sources and aggregate grouping as well?**
3. **Is explicit control over joins, fetching, hints, or data mutation needed?**
4. **Does the backend actually support the intended construct?**
5. **If a total count is needed, is the count still a root-entity count?**

Examples:

| Requirement | Implementation Direction |
|---|---|
| Find active customers by age and keyword | Predicate executor |
| Find customers with at least one PAID order | Can use a predicate with EXISTS if integration supports it |
| Return a few customer properties via fluent projection | Use when supported by version and module |
| Total revenue per customer meeting a threshold | Fragment with a query API supporting aggregates |
| Load a page of customers with order collections | Dedicated read path and fetch strategy |
| Report using database-specific functions | Backend-appropriate API, possibly native SQL |
| Multi-stage aggregation on documents | Module aggregation API |
| Bulk update by condition | DML API or appropriate update operation |

Keep simple filters on the built-in abstraction, and create fragments for requirements that genuinely need greater control.

A fragment remains part of the Spring Data repository model. It lets callers keep working with a clean contract without receiving `EntityManager` or query tools directly.

### 13.1. Conditions Can Be Reused, but Not Blindly

Some filter expressions can be used in both the executor and custom queries. However, check:

- Which root and alias they use.
- Which joins or subqueries they require.
- Whether they apply before or after aggregation.
- Whether they preserve semantics when changing the query source.

A condition on a single order row is not equivalent to a condition on a group's total revenue. WHERE and HAVING are not interchangeable.

## 14. Verifying the Right Responsibility Layer

A custom query needs verification across multiple dimensions:

| Aspect to Verify | Question |
|---|---|
| Filter conditions | Right customers, statuses, and time range? |
| Result shape | Does each row represent an entity, group, or combination? |
| Aggregates | Any double-counting from multi-side joins? |
| Count | Does total count share the same semantics as content? |
| Fetch | Which relationships were actually loaded? |
| Ordering | Is there a tie-breaker key when primary sort values match? |
| Performance | Any over-reading, expensive counts, N+1, or in-memory limits? |

In particular, if a report joins a second collection, each order can multiply into multiple rows before SUM. Querydsl still produces type-valid code, yet total revenue becomes wrong.

Do not use `sumDistinct(totalAmount)` as a catch-all fix: two distinct orders with the same monetary amount are still two revenue amounts that must be added. Fix the join structure or aggregate at the right data granularity.

Useful evidence includes generated queries, parameters, sample data with one-to-many relationships, and expected result sets. A mock returning canned DTOs does not prove GROUP BY, HAVING, or fetch strategies work properly on the store.

## 15. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| Having a predicate can describe the whole query | Predicate is a condition expression; a query has many other parts |
| Executor supports no relationships at all | Some paths and subqueries work; join configuration remains limited |
| Executor can only ever return entities | Some versions/modules support fluent projections |
| Having projections gives arbitrary SUM/GROUP BY reports | Entity projections and aggregate queries have different structures |
| Counting with the same predicate works for every report | Count must match result granularity and HAVING |
| Joining to filter avoids N+1 | Filtering and relationship loading are separate decisions |
| Fetching a collection plus DISTINCT gives valid pagination | Must address joined row counts, root entities, and provider limits |
| Querydsl JPA supports all database SQL | It remains subject to JPQL and provider limits |
| Typed Q-types guarantee business-correct queries | Types do not catch wrong grouping, wrong aggregates, or double-counting |
| Moving to a custom query means abandoning Spring Data | Repository fragments are a standard way to extend repositories |

## 16. Practice Exercise

### 16.1. Classifying Requirements

For each requirement, identify what belongs in a predicate and what needs another query structure:

1. Active customers whose name contains a keyword.
2. Active customers with at least one PAID order this month.
3. Total revenue per customer this month, taking only totals of 100 or more.
4. Top ten customers by revenue.
5. A page of customers together with each person's full order list.
6. Number of report groups satisfying HAVING.
7. A pipeline grouping documents and computing fields in MongoDB.

Do not answer merely "use Querydsl." State clearly whether to use the executor, fluent query, a fragment with Querydsl JPA, or another backend API.

### 16.2. Testing the Report Query

Create three active customers with PAID orders in the period:

| Customer | Order Values |
|---|---|
| C01 | 80, 70 |
| C02 | 200 |
| C03 | 90 |

Then add:

- An unpaid order with a large value.
- A PAID order outside the time range.
- A PAID order exactly at `toExclusive`.
- An inactive customer with a PAID order in the period.

With threshold 100, expect C02 with revenue 200 and C01 with revenue 150. The additional orders must not increase reported revenue.

Also test two customers with equal revenue to observe secondary ordering by id.

### 16.3. Testing Count and Join Mismatches

- Compare order row count before grouping against the number of groups passing HAVING.
- Verify that a pre-HAVING customer count is not substituted for total group count.
- Add a to-many relationship to a test query and check the risk of multiplying revenue.
- Use data with two identically priced orders to catch why fixing with SUM DISTINCT is wrong.

### 16.4. Recording Design Decisions

Complete the table:

| Requirement | Chosen Abstraction | Reason | Verification Evidence |
|---|---|---|---|
| Search entities by multiple filters | Executor or suitable option | Only conditions vary | Matching entity set |
| Aggregate report | Fragment/query API | Needs SELECT, GROUP BY, HAVING | DTOs and revenue totals |
| Relationship loading | Module fetch mechanism | Needs explicit data-loading contract | Query and loaded data |
| Store-specific features | Suitable backend API | Exceeds shared contract | Behavior on real store |

Keeping boundaries clear lets each abstraction do its job properly: predicates express conditions, the extension executes predefined repository operations, and the backend query API builds query structures beyond that scope. A repository fragment is where those capabilities connect under an explicit, verifiable business contract.