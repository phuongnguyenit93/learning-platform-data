# Setting Boundaries Between Service, Repository, and Mapper

In a Java application using MyBatis, `Service`, `Repository`, and `Mapper` can all appear along the path to the database. Without clear responsibility boundaries, services easily accumulate SQL and mapping rules, repositories turn into meaningless pass-throughs, and mappers end up handling business decisions as well as transaction management.

There is no requirement that every MyBatis application must have all three layers. What is needed is identifying where use cases, persistence contracts, and SQL details live. Only then can you decide whether a separate repository is needed or if having the service call the mapper directly is already clear enough.

## 1. Three roles answering three sets of questions

| Role | Primary question | Typical responsibilities |
|---|---|---|
| Application Service | How should this use case unfold? | Orchestrate operations, enforce access policies, invoke domain behavior, define transaction boundaries |
| Repository | Through what contract is a domain model or dataset stored and restored? | Hide persistence details, construct models from data, coordinate mappers needed for a persistence operation |
| MyBatis Mapper | Which SQL runs and how is Java data passed and received? | Declare statements, parameters, `resultMap`, result types, key generation, and update outcomes |

Business rules may live in a domain object, a domain service, or an application service appropriate to the application's complexity. The application service coordinates applying those rules; it does not have to contain every business condition directly in its own method body.

Here, Repository is a design role. It is not synonymous with a JPA repository and is not generated automatically simply by annotating a class with `@Repository`.

Nor is a MyBatis Mapper an entity manager. It maps declared statements; calling a Java method does not make MyBatis infer arbitrary object-graph persistence operations.

## 2. Two valid architectures

### Service calls Mapper directly

```text
Controller / input actor
    → Service
        → Mapper
            → SQL / Database
```

This structure fits when:

- The application consists mainly of CRUD use cases or queries with simple contracts.
- The data types needed by the service do not differ significantly from what the mapper returns.
- Loading and saving a complex model across multiple statements is not yet needed.
- Depending on MyBatis in the application layer is an accepted choice.

The service still owns business orchestration and transactions; the mapper still owns SQL and mapping. There is no need to create a repository just to rewrite every mapper method with the exact same name, parameters, and return type.

### Service calls Repository, Repository uses Mapper

```text
Controller / input actor
    → Service
        → Repository interface
            → MyBatis repository implementation
                → One or more Mappers
                    → SQL / Database
```

This structure is useful when:

- The domain model needs independence from database row structures.
- A single load or save operation spans multiple statements.
- Conversion between persistence data and domain models needs to be centralized.
- A stable persistence contract is desired so the service knows nothing of specific statements or XML.
- Multiple real storage adapters exist or module boundaries must be protected.

Future database switching is not the sole reason to add a repository. A more common value is clarifying current boundaries and reducing how much storage detail the service must know.

Both approaches can coexist under clear conventions. For example, write operations on domain models go through repositories, while a reporting screen uses a dedicated query component returning projections. Avoid routing the same write behavior through a repository in one place and directly through a mapper in another, bypassing invariants the repository enforces.

## 3. Boundaries illustrated with an order-cancellation example

Suppose the system has simple rules:

- Only orders in status `CREATED` may be cancelled.
- An order belongs to a specific tenant.
- Each status change checks a version to prevent concurrent overwrites.

The example examines only order status; it does not model payments, refunds, or inventory. Those behaviors require their own use cases and rules in a real system.

Desired flow:

```mermaid
sequenceDiagram
    participant S as OrderService
    participant R as OrderRepository
    participant M as OrderMapper
    participant DB as Database
    S->>R: findById(tenantId, orderId)
    R->>M: selectById(tenantId, orderId)
    M->>DB: SELECT status and version
    DB-->>M: Persistence data
    M-->>R: OrderData
    R-->>S: Order
    S->>S: order.cancel() checks rules
    S->>R: save(cancelled order)
    R->>M: updateStatus(..., expectedVersion)
    M->>DB: UPDATE with version condition
    DB-->>M: Updated row count
    M-->>R: affectedRows
    R-->>S: Order with new version or conflict error
```

The transaction boundary wraps the use case, not each individual arrow.

## 4. Domain owns rules; Repository publishes the contract

Domain example using Java 17 to represent an immutable value:

```java
package com.example.order.domain;

import java.util.Objects;

public record Order(
    long tenantId,
    long id,
    OrderStatus status,
    long version
) {
    public Order {
        Objects.requireNonNull(status, "status");
        if (tenantId <= 0 || id <= 0 || version < 0) {
            throw new IllegalArgumentException("Invalid order identity/version");
        }
    }

    public Order cancel() {
        if (status != OrderStatus.CREATED) {
            throw new IllegalStateException("Order cannot be cancelled");
        }
        return new Order(tenantId, id, OrderStatus.CANCELLED, version);
    }
}
```

```java
package com.example.order.domain;

public enum OrderStatus {
    CREATED,
    SHIPPED,
    CANCELLED
}
```

`cancel()` knows the status rule but knows nothing of SQL, JDBC, XML, or `SqlSession`. The version is not incremented here yet because no successful save has happened.

Repository contract:

```java
package com.example.order.domain;

import java.util.Optional;

public interface OrderRepository {
    Optional<Order> findById(long tenantId, long orderId);

    // Example contract: persists the status of an existing order,
    // checks version, and returns the instance with the new version.
    Order save(Order order);
}
```

The name `save` needs agreed-upon semantics. In this example it does not mean upsert, does not create a new order, and does not update every table related to an order. If `updateStatus` expresses the project's contract more clearly, choose that name instead.

The repository interface should not expose `MappedStatement`, `RowBounds`, `BoundSql`, `SqlSession`, or JDBC connections. If the service needs these types just to carry out business operations, the persistence abstraction may be leaking.

## 5. Service orchestrates and defines transaction boundaries

```java
package com.example.order.application;

import java.util.NoSuchElementException;

import com.example.order.domain.Order;
import com.example.order.domain.OrderRepository;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderService {
    private final OrderRepository repository;

    public OrderService(OrderRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public Order cancel(long tenantId, long orderId) {
        Order current = repository.findById(tenantId, orderId)
            .orElseThrow(() -> new NoSuchElementException("Order not found"));

        Order cancelled = current.cancel();
        return repository.save(cancelled);
    }
}
```

In a real application, the tenant and action permissions must be resolved from an authenticated context or checked under an appropriate policy. Having a tenant condition in the mapper scopes the data but does not replace authorization decisions.

The service does not need to know the XML filename or how the version condition is written in SQL. It knows the repository contract can signal a conflict when data has changed.

Spring details to keep clear:

- `@Transactional` takes effect according to the configured transaction management mechanism, usually via proxies. Self-invocation on the same object may bypass the proxy.
- Instantiating `new OrderService(...)` in a unit test does not create Spring transactions automatically.
- Transaction manager, datasource, and MyBatis factory configurations must be compatible so calls join the same transaction.
- Spring's default rollback typically applies to `RuntimeException` and `Error`; if a use case uses checked exceptions, configure rollback rules accordingly.
- A repository should not open a `REQUIRES_NEW` transaction per statement if the use case requires overall atomicity.

## 6. Mapper owns SQL and data mapping

MyBatis-side mapper:

```java
package com.example.order.persistence.mybatis;

import com.example.order.domain.OrderStatus;
import org.apache.ibatis.annotations.Param;

public interface OrderMapper {
    OrderData selectById(
        @Param("tenantId") long tenantId,
        @Param("orderId") long orderId
    );

    int updateStatus(
        @Param("tenantId") long tenantId,
        @Param("orderId") long orderId,
        @Param("status") OrderStatus status,
        @Param("expectedVersion") long expectedVersion
    );
}
```

`OrderData` is a persistence JavaBean with `tenantId`, `id`, `status`, and `version` properties, a no-arg constructor, and appropriate getters/setters. In the example, the bean's `status` is a `String` and is converted to an enum in the adapter.

XML:

```xml
<mapper namespace="com.example.order.persistence.mybatis.OrderMapper">
  <resultMap id="orderData"
             type="com.example.order.persistence.mybatis.OrderData">
    <id property="id" column="id"/>
    <result property="tenantId" column="tenant_id"/>
    <result property="status" column="status"/>
    <result property="version" column="version"/>
  </resultMap>

  <select id="selectById" resultMap="orderData">
    SELECT tenant_id, id, status, version
    FROM orders
    WHERE tenant_id = #{tenantId}
      AND id = #{orderId}
  </select>

  <update id="updateStatus">
    UPDATE orders
    SET status = #{status},
        version = version + 1
    WHERE tenant_id = #{tenantId}
      AND id = #{orderId}
      AND version = #{expectedVersion}
  </update>
</mapper>
```

The example assumes the table has an appropriate primary key or unique constraint for order identity within a tenant, `version` is non-null, and all relevant write paths follow the version-increment convention. The enum is written by name using appropriate default enum handling; if the project stores codes other than enum names, configure a corresponding `TypeHandler`.

The mapper does not check the entire rule of "whether this order may be cancelled." However, having the version condition in SQL is necessary to protect updates against concurrent contention. Moving business rules out of the mapper does not mean removing data-safety constraints from SQL and the database.

## 7. Repository adapter converts data and interprets save outcomes

```java
package com.example.order.persistence.mybatis;

import java.util.Optional;

import com.example.order.domain.Order;
import com.example.order.domain.OrderRepository;
import com.example.order.domain.OrderStatus;
import org.springframework.stereotype.Repository;

@Repository
public class MyBatisOrderRepository implements OrderRepository {
    private final OrderMapper mapper;

    public MyBatisOrderRepository(OrderMapper mapper) {
        this.mapper = mapper;
    }

    @Override
    public Optional<Order> findById(long tenantId, long orderId) {
        return Optional.ofNullable(mapper.selectById(tenantId, orderId))
            .map(row -> new Order(
                row.getTenantId(),
                row.getId(),
                OrderStatus.valueOf(row.getStatus()),
                row.getVersion()
            ));
    }

    @Override
    public Order save(Order order) {
        int affectedRows = mapper.updateStatus(
            order.tenantId(),
            order.id(),
            order.status(),
            order.version()
        );

        if (affectedRows != 1) {
            throw new OrderWriteConflictException(order.id());
        }

        return new Order(
            order.tenantId(),
            order.id(),
            order.status(),
            order.version() + 1
        );
    }
}
```

A persistence-contract exception can look like:

```java
package com.example.order.persistence.mybatis;

public class OrderWriteConflictException extends RuntimeException {
    public OrderWriteConflictException(long orderId) {
        super("Order could not be updated: " + orderId);
    }
}
```

If the application layer needs to catch this exception type to implement handling policies, place the exception type in a contract package that the application layer is allowed to depend on, such as alongside the repository interface. Do not force the application layer to import an internal adapter class just to understand persistence-contract errors.

In a real project, you can distinguish version conflicts, missing records, and technical invariant violations as needed. An `UPDATE` returning 0 does not by itself tell you the exact cause; the adapter should not claim to know a cause that the returned data has not proven.

### Why is this adapter valuable?

It performs work that the service does not need to know about:

- Converting row data into domain objects.
- Translating updated-row semantics into a success or conflict contract.
- Managing how the post-save version is reflected on the returned object.
- Concentrating dependencies on specific mappers.

If an adapter only calls `mapper.find(...)` and returns the exact same data type with no boundary to protect, its value may be smaller than the cost of the extra layer.

### Batch-related limitations

The `save(...)` example assumes statements execute immediately so the returned row count has checking value. With `ExecutorType.BATCH`, you cannot apply this same interpretation to the return value before flushing.

If using batching, the repository contract must express when SQL actually runs, when errors or conflicts are detected, and how flush results are processed. Do not swap the executor to `BATCH` while keeping all the assumptions of immediate saves.

## 8. Can a Repository call multiple Mappers?

Yes, if it serves a cohesive persistence contract. For example, loading an order aggregate may require:

```text
OrderRepository.findById
    → OrderHeaderMapper.selectById
    → OrderItemMapper.selectByOrderId
    → assemble into Order
```

The service only needs to know it receives an `Order` per contract. The repository does not need to expose whether it loaded via two statements or one JOIN.

Similarly, saving an aggregate may require saving the header and order items. Transaction boundaries must cover the entire operation at the use-case level. If a repository can be invoked standalone outside a service, the project must define its transaction contract rather than silently assuming a transaction is always active.

Do not let a repository call email-sending APIs, process refunds, or make approval workflow decisions. Those belong to business orchestration or external integrations outside persistence scope. If writing an outbox record in the same transaction is needed, clearly design who decides which events are emitted and which adapter saves the record.

## 9. Which rules belong where?

| Task | Reasonable starting location | Notes |
|---|---|---|
| Check whether user has permission to cancel order | Access policy and service/use case | SQL tenant filter still needs to be right |
| Check whether status allows cancellation | Domain model or business-rule owner | Do not rely solely on mapper method names |
| Orchestrate order cancellation and reservation release | Service/use case | Define transactions and cross-domain dependencies |
| SELECT, UPDATE, JOIN, ORDER BY | Mapper SQL | Needs correct dialect and performance |
| Map columns to properties | `resultMap`, annotations, or MyBatis config | No need to repeat manually in the service |
| Convert Row into aggregate | Repository adapter when this boundary exists | Optional if mapper already returns the right type |
| Enum/JSON and JDBC types | `TypeHandler` per storage convention | Separate from business rules |
| Interpret conditional update row counts | Repository adapter, or service in direct architectures | Must match batch behavior and error contract |
| Decide to retry a use case | Appropriate orchestration layer | Must re-read and re-evaluate state |
| Commit/rollback use case | Transaction management at application boundary | Do not commit individual mappers unintentionally |

A rule may need protection at multiple layers for different reasons. For instance, the domain checks valid state transitions, while the database enforces constraints and SQL checks versions. These protections complement each other.

## 10. Common boundary-leakage patterns

### Service knows statement IDs and uses SqlSession directly everywhere

If services repeatedly call `selectList("namespace.statement", ...)`, namespace changes become widespread business-code changes and type checking weakens. Mapper interfaces usually yield clearer Java contracts.

Some infrastructure components do need to use `SqlSession` directly, but that dependency should be confined to places with specific technical responsibilities.

### Mapper becomes the use-case orchestrator

A mapper method or provider should not send notifications, pull data from multiple external services, and decide subsequent business steps. Such behaviors make SQL hard to verify and transactions hard to reason about.

SQL can contain calculations or business predicates to execute efficiently and safely, but ownership of the rule and calculation contract must be clear in the design.

### Repository merely renames every Mapper method

A class with dozens of methods having the same names, parameters, and return types as the mapper can just add extra navigation hops when reading code. Identify which boundary it protects. If none exists yet, an architecture where the service calls the mapper directly may fit better.

### Repository swallows all errors into null or false

`findById` returning `Optional.empty()` for "not found" is different from a database connectivity failure. Catching every exception and returning empty turns infrastructure outages into false business results.

Likewise, returning `false` for all save errors prevents the service from distinguishing conflicts, invalid data, and system outages. Error contracts should be clear enough for callers' decisions.

### Unintentionally holding a transaction open for slow external operations

Making HTTP calls or waiting on long processing inside a transaction can prolong connection and lock retention. The service has the right context to design boundaries, choose outbox patterns, or orchestrate appropriately when needed.

A `@Transactional` annotation does not automatically turn an HTTP call or two independent datasources into atomic parts of the same local transaction.

### Returning a Cursor externally without a lifecycle contract

If a repository returns a `Cursor` or streaming type, callers must know who holds the session open, who closes resources, and how long the transaction lives. You cannot wrap a cursor in a domain name and ignore the MyBatis/JDBC lifecycle.

If streaming is not needed, returning bounded loaded results can be a much easier contract to consume.

## 11. Testing by responsibility

### Domain or business rules

Test allowed and disallowed cancellation states without a database. These tests prove the rules, not the SQL.

### Application Service

Use fake or mock repositories when verifying orchestration: order not found, successful cancellation, rule rejection, or repository reporting a conflict. There is no need to spin up MyBatis just to test that the service honors the contract.

Mocking a repository does not prove transaction rollback works. Integration tests are needed for transaction boundaries if that is critical to the use case.

### Repository and Mapper

Use an appropriate test database to verify SQL, binding, `resultMap`, type conversions, tenant filtering, and optimistic locking. In the example above, two operations reading the same version and both attempting to update must not both succeed with the same expected version.

If all write paths honor versions, one succeeding operation causes the other to fail its version check. Tests should check the final persisted data and the adapter's response, not just a single return value.

### Transaction integration

Execute the use case through the Spring-managed component, trigger an error after partial work, and verify data rolls back per contract. If a test wraps itself in a transaction automatically, keep in mind it can mask the fact that the actual service lacks proper transaction configuration.

A test suite with clear boundaries helps pinpoint bugs quickly: wrong rules are in the domain, wrong SQL is in the mapper, wrong conversion or persistence interpretation is in the adapter, and wrong ordering or use-case boundaries are in the service.

## 12. How to decide if a Repository is needed

Consider concrete questions:

1. Does the service know too much about table structures or multiple statements needed to reconstruct a model?
2. Is conversion and persistence-outcome interpretation logic duplicated across multiple services?
3. Is there a stable persistence contract worth shielding from MyBatis?
4. What will the repository do beyond forwarding calls to a mapper of the same name?
5. Can the team clearly explain who owns transactions, errors, and business rules after adding that class?

If the answer is only "every project has a repository," that is insufficient reason to add a layer. If a repository centralizes a real contract, it can simplify services and make the domain more independent while keeping SQL explicit in MyBatis.

A useful boundary is one that makes responsibilities easy to verify: the service owns the use case, the repository owns the persistence contract when needed, and the mapper owns statements and mapping. The number of layers should match the actual complexity of the application.