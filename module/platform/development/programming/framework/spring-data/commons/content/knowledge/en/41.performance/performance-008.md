# Limiting Repeated Queries from Relationships or Projections per Store

## 1. Look at the Entire Read Path, Not Only the Repository Call

In the **Performance** chapter of the **SPRING_DATA_COMMONS** module, a single repository call can trigger many additional read operations when the application accesses relationships, projection getters, mappers, or serializers.

For example, a screen listing 50 orders needs customer names. The application reads the order list with one query, then loops through each order and reads the corresponding customer. If each order points to a customer that has not been loaded yet, many small additional queries can appear.

This is commonly called the **N+1** problem: one initial query plus auxiliary queries generated per object that needs extra reading. The actual count is not always literally N+1 because of caches, shared customers, batch loading, and store strategies.

The goal is to bound the amount of work induced for a use case:

- Number of queries or commands within the measured scope.
- Number of rows/documents and fields loaded.
- Number of round trips to the backend.
- Latency, memory, and pressure on the connection pool.

An API returning a small projection does not automatically guarantee few queries. A single join query also does not automatically guarantee low total cost.

This lesson uses **Java 17, Spring Data JPA 3.5, and Hibernate 6.6** for SQL examples; afterward it compares MongoDB, JDBC, and R2DBC according to their own capabilities.

## 2. Separate Sources of Repeated Queries and Measurement Units

### 2.1. A Simple Counting Model

Let:

- N: number of orders returned.
- K: number of distinct customers that must be read and are not yet in the cache scope under consideration.
- B: number of IDs in each explicit lookup batch.
- Q: number of logical queries on the read path being analyzed.

In a simple model:

~~~text
Per-customer lookup:       Q ≈ Q_root + K
Batched lookup:            Q ≈ Q_root + ceil(K / B)
Suitable joined DTO:       Q may not grow with K
~~~

This is an explanatory model, not a mandatory formula for every implementation. COUNT for `Page`, nested deeper relationship levels, or cursor reading mechanisms can generate different work.

Example assuming `Q_root = 1` and explicit lookup of at most 20 IDs per batch:

| N | K | Per-customer lookup | Batched lookup (20 IDs) |
| --- | --- | --- | --- |
| 10 | 10 | 11 | 2 |
| 100 | 100 | 101 | 6 |
| 100 | 3 | 4 | 2 |

These numbers only illustrate the model, not benchmark results.

### 2.2. Places Where Extra Reads Can Originate

| Origin Point | Example |
| --- | --- |
| Entity relationships | Reading `customer.name` for each order |
| Projection getters | Nested getter accessing an unloaded relationship |
| Computed expressions | SpEL accessing another property on `target` |
| Mapper | After the query finishes, the mapper calls a repository per row |
| Serializer or logging | Walking relationship getters when building a response or `toString` |
| Callbacks, custom fragments | Performing separate lookups per element |
| Reactive pipeline | Each element invokes another query publisher |

Optimizing the root query will not eliminate a lookup inside the mapper if that call path remains unchanged.

### 2.3. Queries Differ from Round Trips

A query returning a lot of data may need multiple transport trips for results. With MongoDB, commands reading the next cursor batch also need to be distinguished from separate lookups for relationships.

Therefore, specify whether you are counting SQL statements, logical queries, driver commands, or network round trips. Do not compare two metrics with different definitions as though they were the same.

## 3. JPA Example: Order List and Customer Names

Public types are placed in separate Java files under the `example.orders` package. The application already has JPA, repositories, and a suitable backend configured.

### 3.1. Minimal Entities

~~~java
package example.orders;

import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "customer_record")
public class Customer {

    @Id
    @GeneratedValue
    private Long id;

    private String name;

    protected Customer() {
    }

    public Customer(String name) {
        this.name = name;
    }

    public Long getId() {
        return id;
    }

    public String getName() {
        return name;
    }
}
~~~

~~~java
package example.orders;

import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.Table;

@Entity
@Table(name = "purchase_order")
public class PurchaseOrder {

    @Id
    @GeneratedValue
    private Long id;

    private String status;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    protected PurchaseOrder() {
    }

    public PurchaseOrder(String status, Customer customer) {
        this.status = status;
        this.customer = customer;
    }

    public Long getId() {
        return id;
    }

    public Customer getCustomer() {
        return customer;
    }
}
~~~

### 3.2. DTO Serving the Screen

~~~java
package example.orders;

public record OrderCard(Long id, String customerName) {
}
~~~

### 3.3. Repository with Read Paths to Compare

~~~java
package example.orders;

import java.util.List;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.EntityGraph;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

public interface OrderRepository
        extends JpaRepository<PurchaseOrder, Long> {

    List<PurchaseOrder> findByStatusOrderByIdAsc(
            String status);

    @EntityGraph(attributePaths = "customer")
    List<PurchaseOrder>
    findWithCustomerByStatusOrderByIdAsc(String status);

    @Query(
            value = """
                    select new example.orders.OrderCard(
                        o.id, c.name)
                      from PurchaseOrder o
                      join o.customer c
                     where o.status = :status
                     order by o.id asc
                    """,
            countQuery = """
                    select count(o)
                      from PurchaseOrder o
                      join o.customer c
                     where o.status = :status
                    """)
    Page<OrderCard> findCardsByStatus(
            @Param("status") String status,
            Pageable pageable);
}
~~~

The two `List`-returning methods help illustrate fetch-plan differences; on large datasets, callers still need to bound the number of root records read. The DTO path below paginates directly in the query.

### 3.4. A Read Pattern That Can Trigger Repeated Queries

~~~java
package example.orders;

import java.util.List;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderLookup {

    private final OrderRepository repository;

    public OrderLookup(OrderRepository repository) {
        this.repository = repository;
    }

    @Transactional(readOnly = true)
    public List<OrderCard> listNaively(String status) {
        return repository.findByStatusOrderByIdAsc(status)
                .stream()
                .map(order -> new OrderCard(
                        order.getId(),
                        order.getCustomer().getName()))
                .toList();
    }
}
~~~

A transaction wrapping both query and mapping allows lazy loading to occur within a managed scope. It does not automatically coalesce those reads together.

In a cold fixture with distinct customers, the `customer.name` getter can trigger auxiliary queries. If all orders share one customer, the persistence context cache can make the query count smaller; that fixture is insufficient to expose the worst case.

Changing a relationship to `EAGER` is not a universal solution guaranteeing one query. Actual fetch strategies still depend on the query path and provider. See [Fetching in Hibernate ORM 6.6](https://docs.hibernate.org/orm/6.6/userguide/html_single/#fetching).

## 4. Choose the JPA Mitigation Based on Data Needed

### 4.1. Entity Graph When Entities Plus Relationships Are Needed

`findWithCustomerByStatusOrderByIdAsc` declares `customer` as an attribute to fetch for that read path.

This expresses a fetch plan at a specific query site instead of changing every place the entity is used. Spring Data JPA supports named graphs and graphs declared with `attributePaths`. See [Configuring Fetch- and LoadGraphs](https://docs.spring.io/spring-data/jpa/reference/3.5/jpa/query-methods.html#jpa.entity-graph).

A graph is not a portable guarantee that every provider always generates strictly one SQL statement. Observe the SQL and loaded data in the actual configuration.

When using entities, still consider the width of the `Customer` being loaded. A screen needing only `name` may not need the entire customer state.

### 4.2. Flat DTO When Only a Small Read Model Is Needed

`findCardsByStatus` selects the order ID and customer name directly. It does not need to instantiate each `PurchaseOrder` and call the customer getter to build a card.

A service capping page size:

~~~java
package example.orders;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderCardService {

    private final OrderRepository repository;

    public OrderCardService(OrderRepository repository) {
        this.repository = repository;
    }

    @Transactional(readOnly = true)
    public Page<OrderCard> list(
            String status,
            int page,
            int size) {

        if (page < 0 || size < 1 || size > 100) {
            throw new IllegalArgumentException(
                    "Invalid page or page size exceeds limit");
        }

        return repository.findCardsByStatus(
                status,
                PageRequest.of(page, size));
    }
}
~~~

The limit of 100 is an illustrative application policy, chosen based on row size and operational targets.

`Page` may need an extra query to compute total count. If the caller only needs to know whether a next page exists, consider `Slice` when the module and corresponding query support it. Do not remove the total from the caller's contract merely to drop one query. Result options are described in [Query Methods Details in Commons](https://docs.spring.io/spring-data/commons/reference/3.5/repositories/query-methods-details.html).

### 4.3. Batch Fetching When You Still Must Go Through Entities

Hibernate supports batch fetching for entities or collections, for example:

~~~java
@org.hibernate.annotations.BatchSize(size = 32)
~~~

The annotation is placed on an entity or an appropriate collection site per configuration. It allows loading multiple unloaded proxies/collections in one batch based on objects associated with the session. See [BatchSize API](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/annotations/BatchSize.html).

This is a Hibernate optimization, not a mandatory generic capability of Commons. It reduces lookups in many situations, though it does not mean every read path becomes a single query.

Choose batch size according to parameter limits, data width, and how many objects are actually used; do not increase it without bound just to make statement counts smaller.

## 5. Do Not Join Collections Mechanically

The to-one relationship in the example differs from fetching multiple collections simultaneously.

If an order has many line items and many tags, joining both can multiply SQL row counts. The application receives fewer root entities after deduplication, yet the database and network still have to process the large row set.

With root pagination, collection fetch joins can also prevent backend limits from matching the desired number of roots. Do not treat `distinct` as an automatic fix for every pagination or joined-data volume issue.

A two-phase read pattern:

~~~text
1. Query a page of root IDs with stable filters and ordering.
2. Query the needed data/relationships for that set of IDs.
3. Reassemble results in the order of the root page.
~~~

The second query must preserve appropriate data scoping, such as tenant isolation. An `IN` list does not automatically preserve the ordering of the first query.

Two-phase reads also require a data consistency policy if updates happen between reads. Query count can be bounded more clearly, without silently altering business behavior.

## 6. Projections Do Not Automatically Prevent Repeated Queries

### 6.1. Nested Getters Must Be Evaluated per Store

Example view shape:

~~~java
public interface OrderView {

    Long getId();

    CustomerView getCustomer();

    interface CustomerView {

        String getName();
    }
}
~~~

A small interface does not by itself prove the query selects only a few columns or avoids extra reads. How the backing object is created and how the store handles relationships determine the read path.

Spring Data JPA limits projection narrowing to top-level properties; nested properties requiring joins can cause the related portion to be materialized more broadly. See [Spring Data JPA Projections](https://docs.spring.io/spring-data/jpa/reference/3.5/repositories/projections.html).

### 6.2. Computed Getters Can Touch Other Data

An open projection using an expression like `target.customer.name` may need to access `target`'s relationship. A mapper calling `customerRepository.findById` for each order also creates individual lookups even though the final DTO has only two fields.

Likewise, Query by Example helps describe search criteria; it is not a declaration that relationships are fetched in a single query.

If a projection is solely for reading, it is usually easier to control by picking a flat read model with an explicit query for the needed fields. If a nested view is required, measure while the consumer actually accesses it.

### 6.3. Measurement Scope Must Include Result Consumption

~~~text
Start measurement
    -> repository
    -> accessing required getters
    -> actual mapper / serializer
End measurement
~~~

Counting only until the repository returns can miss queries triggered while rendering the response. Logging and debug tools calling getters can also shift when data loads occur.

Do not treat extending session lifetime to mask out-of-transaction read errors as proof that N+1 has been solved.

## 7. MongoDB: Inspect How References Are Resolved

### 7.1. Embedded Data Differs from References

Data embedded inside the root document can be read along with that document. References pointing to other documents must be evaluated by actual resolution mechanisms and queries.

With `DBRef`, Spring Data MongoDB supports eager/lazy resolution. The documentation recommends that references in a collection point to the same MongoDB collection so they can be bulk loaded; references to different collections may have to resolve separately.

Lazy resolution only defers the read until the property is accessed. It does not automatically coalesce every reference of every root in a request into a single shared lookup. See [Using DBRefs and Document References](https://docs.spring.io/spring-data/mongodb/reference/4.5/mongodb/mapping/document-references.html).

`@DocumentReference` has its own lookup mechanism. Do not carry over query-count predictions from JPA or `DBRef` to `@DocumentReference` without observing it first.

### 7.2. Explicit Lookup by ID Set

A straightforward way to bound reads is reading a page of orders containing `customerId`, collecting the distinct IDs, and loading customer names in batches.

DTO for the MongoDB branch, in a separate package:

~~~java
package example.mongo;

import org.springframework.data.annotation.Id;

public record CustomerName(@Id String id, String name) {
}
~~~

Adapter illustrating a batch of at most 100 IDs:

~~~java
package example.mongo;

import java.util.Collection;
import java.util.List;
import java.util.Set;

import org.springframework.data.mongodb.core.MongoTemplate;
import org.springframework.data.mongodb.core.query.Criteria;
import org.springframework.data.mongodb.core.query.Query;

public class CustomerNameLookup {

    private final MongoTemplate template;

    public CustomerNameLookup(MongoTemplate template) {
        this.template = template;
    }

    public List<CustomerName> load(
            String tenantId,
            Collection<String> customerIds) {

        Set<String> ids = Set.copyOf(customerIds);

        if (ids.isEmpty()) {
            return List.of();
        }

        if (ids.size() > 100) {
            throw new IllegalArgumentException(
                    "Each batch accepts at most 100 IDs");
        }

        Query query = Query.query(
                Criteria.where("_id").in(ids)
                        .and("tenantId").is(tenantId));

        query.fields().include("_id").include("name");

        return template.find(
                query,
                CustomerName.class,
                "customers");
    }
}
~~~

This example assumes the `customers` collection stores string IDs and `tenantId` matching the mapping above. The number 100 is an illustrative cap, not a general MongoDB limit.

The caller builds a `Map` from ID to name and reassembles results in the original order list order. Do not rely on the result ordering of an `IN` query. Also decide explicitly how to handle missing references: omit the row, supply a fallback, or return an error per business contract.

If the ID count exceeds one batch, split into bounded batches. The lookup count then depends on batch count and distinct ID count rather than one separate query per order.

### 7.3. Aggregation or Read Models When Appropriate

MongoDB provides `$lookup` to combine data from another collection inside an aggregation pipeline. It can replace application-side lookups with server-side processing, yet filter conditions, indexes, document volumes, and intermediate results still need evaluation.

See [MongoDB $lookup documentation](https://www.mongodb.com/docs/manual/reference/operator/aggregation/lookup/). A single aggregation command does not mean backend cost is always lower than every alternative.

Another option is storing display information directly on the order/read model. You must then decide whether the customer name is a snapshot at order creation time or must reflect the current name. If current data is needed, there are also synchronization costs and lag.

Do not change data semantics solely to remove one lookup from the read path.

## 8. JDBC and R2DBC Require Separate Analysis

### 8.1. Spring Data JDBC Loads Aggregates According to Its Own Model

Do not use JPA's lazy-session assumptions to analyze every JDBC repository. In traditional loading, an aggregate root with referenced entities may require separate statements to load completely.

Spring Data JDBC has Single Query Loading, though this capability depends on version, aggregate structure, dialect, find method kind, and configuration being enabled. In the 3.5 line, do not assume every derived or annotated query uses it.

When conditions do not match, it may fall back to the default loading mechanism. See [Spring Data JDBC Loading Aggregates](https://docs.spring.io/spring-data/relational/reference/3.5/jdbc/entity-persistence.html).

For screens needing only part of the data, an explicit query/read model may fit better than loading the entire aggregate and discarding most fields.

### 8.2. R2DBC: Asynchrony Does Not Automatically Reduce Query Count

A pipeline calling `customerRepository.findById` for each order still generates the corresponding lookup operations when executed.

Bounding concurrency controls how many lookups run concurrently; it does not automatically merge those lookups into a single `IN` statement. Increasing concurrency can lower total duration in a small measurement while increasing backend or connection-pool load.

When batching is needed, options include an appropriate join/projection query, grouping IDs over a bounded window before looking them up, or a read model already containing the needed data.

Control both buffer size and concurrent batch count. Buffering an entire unbounded stream in memory just to "batch once" creates a different problem.

R2DBC executes the operations described by a publisher upon subscription. Measurement scope must include consuming the results. See [Spring Data R2DBC Persisting Entities](https://docs.spring.io/spring-data/relational/reference/3.5/r2dbc/entity-persistence.html).

## 9. Set Budgets Around a Bounded Use Case

A useful budget must specify inputs and measurement scope.

Design examples:

| Read Path | Data Bound | Budget to Verify |
| --- | --- | --- |
| Example JPA DTO | Max 100 orders/page | Content query and total query if needed; no per-row customer lookup |
| JPA entity with batching | Bounded root count and relationships | Appropriate fetch batch count; does not scale like individual per-ID lookups |
| Explicit MongoDB lookup | Root page and max 100 IDs/batch | Root query plus lookup batches, accounting for cursor/commands per measurement method |
| JDBC read model | Bounded field set and row count | Observed statements match query design |
| Windowed R2DBC | Defined window size and concurrency | Bounded batched lookups, buffers, and concurrent load |

These are design criteria, not measured results.

Beyond query count, record:

- Rows/documents and data volume returned.
- Width of joined results and application memory.
- Backend execution time and full request duration.
- Connection pool utilization, CPU, and backend call frequency.

Indexes help a lookup query run more efficiently, yet do not automatically eliminate repeated lookup calls. Conversely, reducing query count via an overly wide join can increase total work.

If the caller does not need a total count, consider a non-counting contract. If the caller needs a total, measure and optimize the count query rather than dropping it silently.

## 10. Verify Query Budgets with Integration Tests

### 10.1. Build Fixtures Capable of Exposing N+1

At least two fixture shapes are needed:

1. Many orders pointing to distinct customers.
2. Many orders sharing a few customers.

The first exposes lookups scaling with N. The second reveals the effect of K and caching. For collections, also include records with varying child counts to detect row-multiplying joins.

Flush the fixture and clear the persistence context before starting measurement. Creating entities and reading them in the same context without clearing allows caching to hide the issue.

Test cold state and warm-cache state separately. A warm cache is one operational scenario, not proof that the cold case is bounded.

### 10.2. Example Testing This Lesson's JPA DTO

With Hibernate 6.6, `Statistics` can report the number of prepared statements created. The counter spans the entire `SessionFactory`, so the example requires an isolated test environment with no other work running concurrently on the same factory.

~~~java
package example.orders;

import jakarta.persistence.EntityManagerFactory;

import org.hibernate.SessionFactory;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;
import org.springframework.boot.test.autoconfigure.orm.jpa.TestEntityManager;
import org.springframework.data.domain.PageRequest;

import static org.assertj.core.api.Assertions.assertThat;

@DataJpaTest(properties = {
        "spring.jpa.hibernate.ddl-auto=create-drop",
        "spring.jpa.properties.hibernate.generate_statistics=true",
        "spring.jpa.properties.hibernate.cache.use_second_level_cache=false",
        "spring.jpa.properties.hibernate.cache.use_query_cache=false"
})
class OrderCardQueryBudgetTest {

    @Autowired
    private OrderRepository repository;

    @Autowired
    private TestEntityManager entityManager;

    @Autowired
    private EntityManagerFactory entityManagerFactory;

    @ParameterizedTest
    @ValueSource(ints = {10, 50})
    void dtoReadDoesNotLookupCustomerPerOrder(int count) {
        for (int index = 0; index < count; index++) {
            Customer customer = entityManager.persist(
                    new Customer("Customer " + index));

            entityManager.persist(
                    new PurchaseOrder("OPEN", customer));
        }

        entityManager.flush();
        entityManager.clear();

        var statistics = entityManagerFactory
                .unwrap(SessionFactory.class)
                .getStatistics();

        statistics.clear();

        var page = repository.findCardsByStatus(
                "OPEN",
                PageRequest.of(0, count));

        assertThat(page.getContent()).hasSize(count);
        assertThat(page.getTotalElements()).isEqualTo(count);

        assertThat(page.getContent()).allSatisfy(card -> {
            assertThat(card.id()).isNotNull();
            assertThat(card.customerName()).isNotBlank();
        });

        assertThat(statistics.getPrepareStatementCount())
                .isBetween(1L, 2L);
    }
}
~~~

The example assumes an isolated test database with no extra seeding or callbacks adding queries outside the minimal model.

The 1–2 statement budget applies specifically to the simple DTO query and declared `countQuery` after flushing the fixture. It is not a universal budget for every `Page`-returning method.

The assertion requires at least one real statement, avoiding vacuous passes when queries go unobserved. DTO values are also checked so the budget is not met by returning missing data.

The statistics API and scope are described in [Hibernate Statistics](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/stat/Statistics.html).

### 10.3. Understand Measurement Limits

Prepared statement count is not bytes read, joined rows, or total TCP round trips. It can also include unrelated statements if the measurement scope is not isolated.

Do not use a global counter to attribute costs to individual requests in a run with many concurrent requests. In that case, use tracing or properly scoped instrumentation.

With MongoDB, use command/driver observation or corresponding backend tools, distinguishing relationship queries from `getMore` and non-read commands. With R2DBC, use driver/backend tools and wait for pipeline completion before drawing conclusions.

A unit test using a mock repository cannot prove query counts on a real persistence path.

## 11. Fixes That Easily Shift the Problem Elsewhere

| Fix | What Must Be Re-Checked |
| --- | --- |
| Switch all relationships to `EAGER` | Are there auxiliary queries or unnecessary data loads? |
| Add fetch graphs | Actual SQL, entity width, and number of roots read |
| Join multiple collections | Intermediate row counts, duplicate roots, and pagination |
| Switch to nested projections | Do getters pull in relationship data or wide joins? |
| Add caching | Cold-cache cases, invalidation, and data freshness |
| Increase reactive concurrency | Total query count, pool pressure, and backend load |
| Combine all IDs into one batch | Parameter limits, request size, and memory |
| Move lookup into serializer | Was the query merely pushed outside the measurement scope? |
| Replace `Page` with `List` | Did the caller lose metadata or result bounds? |
| Embed/denormalize data | Snapshot semantics and synchronization mechanism |
| Add an index for each lookup | Individual query cost drops, yet do call counts still grow with N? |

An auditing callback or fragment can also read additional data per object. If logs show unexpected queries that do not match the relationship being examined, inspect those paths instead of only tweaking fetch annotations.

## 12. Process for Limiting Repeated Queries

1. Identify the exact data callers need and the maximum root count per read.
2. Measure from the repository through full result consumption, spotting repeated lookups with varying parameters.
3. Separate costs of root reading, page metadata, relationships, and extra logic.
4. Choose a flat DTO/query, fetch plan, batch lookup, aggregation, or read model according to store capabilities.
5. Re-verify query counts, row/document counts, data size, and pagination behavior.
6. Keep integration tests with distinct customers and data sizes large enough to distinguish linear reading from batched reading.

With JPA, solutions may live in queries, entity graphs, or batch fetching. With MongoDB, examine reference resolution, ID-set lookups, aggregations, or document modeling. With JDBC/R2DBC, rely on the aggregate loading, queries, and pipelines of the module in use.

Repository and projection abstractions help express read paths, yet bounding repeated queries is only confirmed by actual store behavior in the defined use case.
