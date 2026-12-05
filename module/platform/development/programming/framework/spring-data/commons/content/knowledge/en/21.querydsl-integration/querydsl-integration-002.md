# QuerydslPredicateExecutor and Its Store Implementation

`QuerydslPredicateExecutor<T>` is a Spring Data Commons interface that enables a repository to execute query conditions expressed as a Querydsl `Predicate`. It provides the contract for searching, counting, checking existence, and pagination; translating the predicate into an actual query belongs to the Spring Data module integrated with the data store.

Therefore, seeing the interface on the classpath is not enough to conclude that a repository can execute Querydsl. Three components must be distinguished: the common Commons API, the Querydsl library used to build expressions, and the implementation provided by the store module. This lesson explains that relationship, using JPA as a concrete implementation example and contrasting it with MongoDB at the architectural level.

## 1. The Common Interface Is Not a Query Engine

The interface is declared in the package:

```java
import org.springframework.data.querydsl.QuerydslPredicateExecutor;
```

The predicate it accepts belongs to Querydsl:

```java
import com.querydsl.core.types.Predicate;
```

This is not `java.util.function.Predicate<T>`. Java's predicate represents a function that tests an object in memory; Querydsl's predicate represents a condition tree that a suitable backend can translate into a query.

Example:

```java
QCustomer customer = QCustomer.customer;

Predicate predicate = customer.fullName.containsIgnoreCase("Linh");
```

This snippet creates an expression to search for names containing a substring, not a loop filtering a Java list. To run it against a data store, an executor that understands the model and backend in use is required.

| Component | Responsibility |
| --- | --- |
| Spring Data Commons | Defines abstractions such as `Repository`, `Pageable`, `Sort`, and `QuerydslPredicateExecutor` |
| Querydsl core and Q-types | Represents property paths, data types, and query expression trees |
| Backend-specific Querydsl integration | Provides mechanisms to construct or translate expressions suitable for the backend |
| Store-specific Spring Data module | Connects repositories, mapping metadata, and data store access tools |
| Driver, persistence provider, and database | Executes queries according to the data store's protocol and semantics |

Commons does not open connections on its own, create an `EntityManager`, or translate every predicate into SQL or document queries by itself.

## 2. How Is a Repository Wired with an Implementation?

With a store that supports this integration, the repository interface declares the capabilities it needs. The module's repository factory recognizes them and attaches the corresponding implementation to the repository proxy.

A conceptual model for JPA:

```text
Service
   |
   v
CustomerRepository proxy
   |
   +--> CRUD capabilities of JPA repository
   |       |
   |       v
   |    EntityManager / persistence provider
   |
   +--> QuerydslPredicateExecutor capability
           |
           v
        QuerydslJpaPredicateExecutor
           |
           v
        Querydsl JPA + JPA metadata + EntityManager
           |
           v
        Query on database
```

The diagram helps separate responsibilities; it does not require the application to instantiate those executors manually. In standard repository usage, the application injects the repository interface and lets Spring Data infrastructure build the implementation.

Adding an interface may cause a repository to require an additional implementation fragment. It does not magically generate a missing backend just from method names.

## 3. The Implementation Module Must Match the Store

Two examples of specialized implementations are:

| Store | Spring Data Module | Typical Implementation |
| --- | --- | --- |
| JPA | Spring Data JPA | `org.springframework.data.jpa.repository.support.QuerydslJpaPredicateExecutor` |
| MongoDB | Spring Data MongoDB | `org.springframework.data.mongodb.repository.support.QuerydslMongoPredicateExecutor` |

With JPA, the executor works alongside entity metadata, Querydsl JPA, and `EntityManager`. With MongoDB, the executor binds to document mapping and MongoDB query infrastructure. Both implementations fulfill the common contract, yet they do not share the same underlying storage mechanism or query language.

Do not treat this table as a universal support matrix for every version or every store. For another module—such as when a project uses JDBC or R2DBC—you must verify explicitly whether that module and version provide a corresponding implementation. Do not assume support just because the Spring Data Commons dependency is present or because the project already uses Querydsl elsewhere.

Nor should you assume a synchronous executor automatically provides a reactive API. Execution models, result types, and reactive support are contracts that must be verified separately.

### Same Abstraction Name Does Not Guarantee Same Backend Semantics

String comparisons, null handling, nested paths, or sorting can be influenced by mapping and the store. A predicate that is valid in Java's type system is not proof that every backend can execute it or return identical results.

Do not reuse a Q-type generated from a JPA model for MongoDB merely because both sides have identically named properties. Q-types, metadata, and mapping rules must match the model managed by the executor.

## 4. Prerequisites Before Using the Executor

A complete setup must address multiple layers:

| Configuration Layer | What Is Needed |
| --- | --- |
| Store repository | Store integration module, connection configuration, and suitable repository factory |
| Querydsl runtime | Querydsl libraries required for the chosen backend |
| Q-type generation | Annotation processor or metadata generation mechanism matching the model |
| Compilation | Generated Q-type source code must participate in compilation |
| Mapping | Domain types are recognized and validly mapped by the store |
| Executor capability | The module actually provides the capability to execute `QuerydslPredicateExecutor` |

Runtime dependencies and annotation-processing dependencies do not have the same job. Adding a runtime library does not guarantee the processor has run; seeing Q-types in an IDE does not guarantee a clean build will generate and compile them.

With JPA, compatibility must be maintained across the Spring Data version, persistence API, Querydsl, and the annotation processor. In particular, setups based on the `jakarta.persistence` and `javax.persistence` namespaces must not be mixed arbitrarily. Dependency coordinates and processor options must follow the project's version line.

This lesson does not prescribe a single fixed set of versions or build snippet for every project, because compatibility lies in the actual combination of libraries. What must be preserved is having expression definitions, Q-type generation, and executor implementation for the right store.

## 5. JPA Example: Model, Q-type, and Repository

### 5.1. Entity Used in the Example

The following snippet assumes a JPA setup using the Jakarta namespace:

```java
import java.math.BigDecimal;

import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.Id;

@Entity
public class Customer {

    @Id
    private Long id;

    private String tenantId;
    private String fullName;

    @Enumerated(EnumType.STRING)
    private CustomerStatus status;

    private BigDecimal creditLimit;

    protected Customer() {
    }

    public Long getId() { return id; }
    public String getTenantId() { return tenantId; }
    public String getFullName() { return fullName; }
    public CustomerStatus getStatus() { return status; }
    public BigDecimal getCreditLimit() { return creditLimit; }
}
```

Corresponding enum:

```java
public enum CustomerStatus {
    ACTIVE,
    SUSPENDED
}
```

The example focuses on reading data; it does not depict a full creation flow or ID generation strategy. Mapping uses field access because `@Id` is placed on the field.

### 5.2. Tool-Generated Q-type

When annotation processing is configured properly for the model above, the corresponding Q-type is typically named `QCustomer`, with a default root such as:

```java
QCustomer customer = QCustomer.customer;
```

Properties are represented by paths matching their data types:

| Property | Typical Path Type | Condition Example |
| --- | --- | --- |
| `id` | `NumberPath<Long>` | `customer.id.eq(42L)` |
| `tenantId` | `StringPath` | `customer.tenantId.eq("tenant-a")` |
| `fullName` | `StringPath` | `customer.fullName.containsIgnoreCase("Linh")` |
| `status` | `EnumPath<CustomerStatus>` | `customer.status.eq(CustomerStatus.ACTIVE)` |
| `creditLimit` | `NumberPath<BigDecimal>` | `customer.creditLimit.goe(minimum)` |

You should not hand-write a Q-type just to bypass a missing generated-code error. Q-types must follow domain model metadata and be regenerated when the model changes. Generated source location and generation workflow depend on your project's build tool.

### 5.3. Repository Declaring Both CRUD and Executor

```java
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.querydsl.QuerydslPredicateExecutor;

public interface CustomerRepository
        extends JpaRepository<Customer, Long>,
                QuerydslPredicateExecutor<Customer> {
}
```

`JpaRepository` identifies this as a repository using JPA capabilities. `QuerydslPredicateExecutor` adds the predicate execution contract. In a supported and properly configured stack, Spring Data JPA's repository factory supplies the corresponding implementation.

The declaration above alone does not prove that the classpath is complete, that Q-types exist, or that entity mapping is valid. The prerequisites from the previous section still need to be met.

## 6. Building Dynamic Predicates While Keeping Conditions Controlled

Suppose a customer search screen has three optional criteria: name, status, and minimum credit limit. Every query must stay within the current tenant obtained from a trusted context.

```java
import java.math.BigDecimal;

import com.querydsl.core.BooleanBuilder;
import com.querydsl.core.types.Predicate;

public final class CustomerPredicates {

    private CustomerPredicates() {
    }

    public static Predicate forSearch(
            String trustedTenantId,
            String name,
            CustomerStatus status,
            BigDecimal minimumCreditLimit) {

        if (trustedTenantId == null || trustedTenantId.trim().isEmpty()) {
            throw new IllegalArgumentException("Missing trusted tenant");
        }

        if (minimumCreditLimit != null
                && minimumCreditLimit.signum() < 0) {
            throw new IllegalArgumentException("Credit limit must not be negative");
        }

        QCustomer customer = QCustomer.customer;
        BooleanBuilder builder = new BooleanBuilder(
            customer.tenantId.eq(trustedTenantId)
        );

        if (name != null && !name.trim().isEmpty()) {
            builder.and(customer.fullName.containsIgnoreCase(name.trim()));
        }

        if (status != null) {
            builder.and(customer.status.eq(status));
        }

        if (minimumCreditLimit != null) {
            builder.and(customer.creditLimit.goe(minimumCreditLimit));
        }

        return builder;
    }
}
```

`BooleanBuilder` is a mutable condition builder; the example creates a new instance on every call. Do not store it in a shared field and append conditions from multiple requests.

Optional values are only added to the predicate when present. Do not call `eq(null)` to express every absent-value case. If business logic needs to search for null values, use an explicit null expression such as `isNull()` according to path and store capabilities; if no criterion is provided, omit that condition.

The parameter name `trustedTenantId` describes the contract; it does not validate the data source itself. Calling code must obtain the tenant from an application-trusted context rather than letting the user arbitrarily choose the search scope.

The tenant condition is combined via AND with other filters. If an OR group is added later, that group must stay enclosed within the tenant scope. An expression meaning "current tenant OR name matches" has a very different meaning from "current tenant AND name matches."

### `BooleanExpression` and `BooleanBuilder` Have Different Usage Patterns

With immutable expressions, you must retain the return value:

```java
BooleanExpression predicate = customer.tenantId.eq(trustedTenantId);
predicate = predicate.and(customer.status.eq(CustomerStatus.ACTIVE));
```

This snippet requires `com.querydsl.core.types.dsl.BooleanExpression` and already-initialized root and tenant variables. Do not call `predicate.and(...)` and discard the result when using this expression style. In the factory above, `BooleanBuilder.and(...)` accumulates conditions inside the builder.

## 7. Operations of `QuerydslPredicateExecutor`

Commonly used methods include:

| Operation | General Return Type | Purpose |
| --- | --- | --- |
| `findOne(predicate)` | `Optional<T>` | Expect at most one result |
| `findAll(predicate)` | `Iterable<T>` | Fetch matching records |
| `findAll(predicate, sort)` | `Iterable<T>` | Fetch results with Spring Data Sort |
| `findAll(predicate, orders...)` | `Iterable<T>` | Fetch results with Querydsl OrderSpecifier |
| `findAll(predicate, pageable)` | `Page<T>` | Fetch a page and pagination metadata |
| `count(predicate)` | `long` | Count matching records |
| `exists(predicate)` | `boolean` | Check whether at least one matching record exists |

Here `predicate` is a Querydsl Predicate. Do not force a `java.util.function.Predicate<Customer>` or a QBE `Example<Customer>` into this parameter.

### 7.1. Searching and Pagination

Suppose the service already has `CustomerRepository repository` and a trusted tenant:

```java
Predicate predicate = CustomerPredicates.forSearch(
    currentTenantId,
    "Linh",
    CustomerStatus.ACTIVE,
    new BigDecimal("1000000")
);

Sort sort = Sort.by(
    Sort.Order.desc("creditLimit"),
    Sort.Order.asc("id")
);

Pageable pageable = PageRequest.of(0, 20, sort);
Page<Customer> page = repository.findAll(predicate, pageable);
```

`Page`, `Pageable`, `PageRequest`, and `Sort` belong to `org.springframework.data.domain`. Page indexes start at 0; page size must be positive and should be bounded at the API edge.

Using ID as a tie-breaker key stabilizes ordering when credit limits are equal across the dataset under consideration. That does not create a snapshot across multiple reads if data changes concurrently.

To provide the total element count, the implementation may need an additional count query or use an appropriate optimization. Never assume every call returning a Page executes an exact fixed number of queries.

### 7.2. Sorting with Querydsl Paths

You can use the overload accepting `OrderSpecifier`:

```java
QCustomer customer = QCustomer.customer;

Iterable<Customer> ordered = repository.findAll(
    predicate,
    customer.creditLimit.desc(),
    customer.id.asc()
);
```

This approach references properties through the Q-type. The `Sort` approach instead takes domain model property path names, not arbitrary SQL column names.

Both are still subject to the store's sorting capabilities, data types, and null ordering. Type safety does not automatically make every sort expression valid on every backend.

### 7.3. Finding a Single Result

With a validated ID and tenant:

```java
QCustomer customer = QCustomer.customer;

Predicate byIdInTenant = customer.id.eq(customerId)
    .and(customer.tenantId.eq(currentTenantId));

Optional<Customer> found = repository.findOne(byIdInTenant);
```

This snippet requires `java.util.Optional`. If no result exists, an empty Optional is returned; if the condition matches multiple results, the single-result expectation throws an incorrect result size error.

Do not use `findOne` with a broad filter expecting it to automatically pick the first record. Adding sorting does not turn an "at most one result" contract into a "pick the first element" contract either.

### 7.4. Counting or Checking Existence Only

```java
long total = repository.count(predicate);
boolean hasMatch = repository.exists(predicate);
```

Do not load all results just to count them or check whether a list is empty if that is your only goal. Conversely, do not treat count or exists as a locking step: a read result does not guarantee the condition still holds when a subsequent write occurs.

## 8. Relationship with Fluent Queries and Projections

When the API version and implementation support `findBy(predicate, queryFunction)`, the fluent callback can choose how results are retrieved. The predicate still describes the condition; the callback decides the return shape.

Example of an interface projection:

```java
public interface CustomerSummary {
    Long getId();
    String getFullName();
}
```

Usage on an implementation that supports this combination:

```java
Page<CustomerSummary> summaries = repository.findBy(
    predicate,
    fluent -> fluent
        .as(CustomerSummary.class)
        .page(pageable)
);
```

Do not return `fluent` itself out of the callback for later use. The projection must fit the mapping mechanism provided by the store; do not assume `as(...)` converts automatically to any arbitrary DTO class.

Having fluent projection support also does not mean `QuerydslPredicateExecutor` has become an arbitrary API for any SELECT, JOIN, or GROUP BY expression. Distinguish result-fetching configuration supported by the executor from constructing a full Querydsl query yourself.

## 9. When Do You Need a Custom Repository Instead of the General Executor?

Querydsl is a broader query expression system than the set of methods exposed by `QuerydslPredicateExecutor`. The executor fits finding entities or supported results matching a predicate, along with the provided sort, page, and fetch options.

The following needs may call for a custom repository fragment or another store query mechanism:

- Explicitly specifying joins and fetch joins in JPA.
- Selecting a combination of expressions or aggregations not expressible via the executor API.
- Using GROUP BY, HAVING, or multi-source reporting queries.
- Controlling content and count queries separately for complex pagination.
- Applying backend-specific options not exposed by the executor.

For instance, merely referencing a relationship path in a predicate does not mean it configures a fetch join to solve N+1. Relationship loading behavior still depends on JPA mapping and queries.

When a custom JPA repository is needed, the application can construct queries using suitable Querydsl JPA tools while keeping transaction boundaries, mapping, pagination, and counts explicit. With MongoDB, choices must rely on MongoDB's query infrastructure rather than bringing `EntityManager` or `JPAQueryFactory` directly to that store.

Do not embed arbitrary SQL syntax inside a string and treat it as a way to extend the general executor. Backend-specific expressions must be designed and controlled at the appropriate integration layer.

## 10. Do Not Confuse the Executor with Other Integrations

| Capability | Role | Does Not Provide on Its Own |
| --- | --- | --- |
| `QuerydslPredicateExecutor` | Executes predicates through supported repositories | Q-type generation or HTTP parameter binding |
| Annotation processing | Generates Q-types from compatible models | Database access executor |
| Direct use of Querydsl query API | Builds backend queries with the chosen API | Automatic fragment wiring into every Spring Data repository |
| Querydsl web binding | Translates request data into conditions per configuration | Data access permissions or entity modification permissions |
| `QueryByExampleExecutor` | Queries via probes and ExampleMatcher | Contract accepting Querydsl Predicates |

If you only use the executor from a service, you do not have to expose predicates outside the web layer. If web binding is used, configuring allowed fields and business rules is a separate responsibility; the executor does not automatically know which fields a user is authorized to search.

Returning an entity also does not automatically grant update permissions. Querydsl read flows and write flows still require separate business contracts just like other repository reads.

## 11. Diagnosing by the Missing Layer

| Symptom | Possible Cause | How to Investigate |
| --- | --- | --- |
| `QuerydslPredicateExecutor` not recognized | Missing suitable Commons dependency or wrong import | Check Spring Data abstraction classes |
| Querydsl Predicate not recognized | Missing Querydsl library or imported Java Predicate by mistake | Check Querydsl packages and classpath |
| `QCustomer` is missing | Processor did not run, model not recognized, or generated code not in compilation | Check Q-type generation and compilation setup |
| Works in IDE but clean build lacks Q-type | Relies on stale generated code or IDE-specific settings | Clarify build annotation processing configuration |
| Repository initialization fails after adding interface | Store lacks the corresponding fragment, missing backend library, or invalid metadata | Verify repository factory and implementation supported by the module |
| Persistence namespace errors | Mixed dependencies or processor incompatible with Jakarta/Javax model | Align dependency versions with the actual stack |
| Predicate compiles but query fails | Mapping, expression, or backend does not support the combination used | Inspect expression translation and query on target store |
| Multiple results returned on `findOne` | Condition does not guarantee uniqueness | Fix the filter or choose an appropriate result contract |
| Query is broader than intended | Missing mandatory condition or wrong AND/OR grouping | Compare predicate tree against business rules |
| Results are right but query is slow | Unsuitable condition, collation, relationship access, or index | Inspect actual generated query and database execution plan |

Do not use random dependency additions as a catch-all fix for every error. Missing Q-types, missing executors, and mapping errors live in different layers even though they may surface together when a repository initializes.

Specific exception messages vary by module and version. Understand which layer caused the issue rather than designing around a single error message string.

## 12. Practice: Verifying the Boundary Between Commons and Store

On a project with a working Querydsl setup, walk through these scenarios one by one:

| Scenario | What to Verify |
| --- | --- |
| Repository includes both JPA and executor | The JPA module's factory supplies the corresponding execution capability |
| Rename a property in the domain model | The Q-type is regenerated and stale references are caught at compile time |
| Pass only tenant, with no optional criteria | The predicate still restricts scope to the tenant |
| Add status and minimum credit limit | Conditions are combined properly with AND |
| Multiple customers share the same credit limit | Sort with ID as a tie-breaker works according to store behavior |
| Filter matches multiple records but `findOne` is called | Uniqueness error is distinguished from an empty Optional |
| Call `count` or `exists` | Full entities do not need to be loaded solely to answer those questions |
| Need fetch join or GROUP BY | Recognize executor API limits and switch to an appropriate mechanism |
| Switch to a different store | Re-evaluate module, Q-types, mapping, and support; do not just swap a dependency |

`QuerydslPredicateExecutor` is valuable when repositories need a common contract to execute Querydsl conditions. To use it properly, the entire chain must align: domain metadata, Q-types, Querydsl libraries, repository factory, and store implementation. The Commons interface is the unifying point of the contract; actual query capability is still governed by the integration module and data store.