# Integrating a Spring Service with Multiple Operations in One Transaction

A business workflow often requires multiple SQL statements: creating an order header, deducting inventory, inserting order lines, and recording stock changes. If each mapper call completes in its own scope, a failure on the final step can leave partial data behind. This hands-on exercise uses a Spring service as the transaction boundary for the entire workflow.

This exercise belongs to the **Integrated Practice** chapter of the **MYBATIS** module. The goal is to wire Mapper XML, `SqlSessionFactory`, datasource, and transaction manager properly, then prove that multiple MyBatis operations commit together or roll back together. The example uses Spring Boot/MyBatis-Spring, a PostgreSQL datasource, and an executor with immediate update counts such as SIMPLE.

## 1. Business Workflow and Invariants

The `placeOrder` operation must:

1. Create the order header and obtain its id.
2. For each product, deduct stock if sufficient quantity is available.
3. Insert the order line.
4. Insert the stock-change audit record.
5. Return the result when the transactional method finishes successfully through Spring.

Invariants:

- No negative inventory.
- No order missing expected lines after the operation succeeds.
- Every order line has a corresponding stock-deduction record.
- If any product lacks sufficient stock, retain neither the header, lines, nor earlier stock deductions from this operation.
- The tenant comes from a trusted context and appears in every operation.

No external payment or email calls exist in this exercise. A local database transaction does not automatically roll back HTTP side effects or messages in external systems.

## 2. PostgreSQL Schema

```sql
CREATE TABLE inventory (
    tenant_id  bigint NOT NULL,
    product_id bigint NOT NULL,
    available  integer NOT NULL CHECK (available >= 0),
    PRIMARY KEY (tenant_id, product_id)
);

CREATE TABLE purchase_order (
    id        bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id bigint NOT NULL,
    total     numeric(14, 2) NOT NULL CHECK (total >= 0),
    status    varchar(20) NOT NULL CHECK (status IN ('CREATED')),
    UNIQUE (tenant_id, id)
);

CREATE TABLE order_line (
    tenant_id  bigint NOT NULL,
    order_id   bigint NOT NULL,
    line_no    integer NOT NULL,
    product_id bigint NOT NULL,
    quantity   integer NOT NULL CHECK (quantity > 0),
    unit_price numeric(12, 2) NOT NULL CHECK (unit_price >= 0),
    PRIMARY KEY (tenant_id, order_id, line_no),
    FOREIGN KEY (tenant_id, order_id)
        REFERENCES purchase_order (tenant_id, id),
    FOREIGN KEY (tenant_id, product_id)
        REFERENCES inventory (tenant_id, product_id)
);

CREATE TABLE inventory_change (
    tenant_id  bigint NOT NULL,
    order_id   bigint NOT NULL,
    product_id bigint NOT NULL,
    delta      integer NOT NULL CHECK (delta < 0),
    PRIMARY KEY (tenant_id, order_id, product_id),
    FOREIGN KEY (tenant_id, order_id)
        REFERENCES purchase_order (tenant_id, id),
    FOREIGN KEY (tenant_id, product_id)
        REFERENCES inventory (tenant_id, product_id)
);
```

This exercise rejects duplicate products in the same request, so the key of `inventory_change` is well-defined. If business logic permits multiple lines for the same product, aggregate them or design a different audit identity.

Identities may have gaps after rollback; do not use id continuity to test atomicity.

## 3. Configuring One Datasource and One Transaction Manager

Example MyBatis resource configuration:

```yaml
mybatis:
  mapper-locations: classpath*:/mybatis/order/*.xml
  configuration:
    default-executor-type: SIMPLE
```

The datasource is configured per the project and exposed as a `DataSource` bean. Illustrative Java configuration:

```java
@Configuration
@MapperScan("com.example.order")
public class OrderPersistenceConfiguration {
    @Bean
    public PlatformTransactionManager transactionManager(DataSource dataSource) {
        return new DataSourceTransactionManager(dataSource);
    }
}
```

`Configuration`, `Bean`, `PlatformTransactionManager`, and `DataSourceTransactionManager` belong to Spring; `MapperScan` belongs to MyBatis-Spring; `DataSource` belongs to `javax.sql`.

The example assumes the starter creates `SqlSessionFactory` from that same datasource with proper MyBatis-Spring transaction integration. If the project already has the right transaction manager, do not declare an extra duplicate bean.

What is mandatory is that the mapper's factory and the transaction manager govern the exact same datasource. With multiple datasources, explicitly specify mappers/factories/templates and transaction managers per project configuration; never pick based only on similar-looking bean names.

Do not manually call `openSession()` and `commit()` inside the service below. Spring-managed mappers participate in the transaction scope through MyBatis-Spring.

## 4. Java Types

Commands and results can use Java 17 records:

```java
package com.example.order;

import java.math.BigDecimal;
import java.util.List;

public record OrderItem(long productId, int quantity, BigDecimal unitPrice) {
}
```

```java
package com.example.order;

import java.util.List;

public record PlaceOrderCommand(List<OrderItem> items) {
    public PlaceOrderCommand {
        items = List.copyOf(items);
    }
}
```

```java
package com.example.order;

import java.math.BigDecimal;

public record OrderReceipt(long orderId, BigDecimal total) {
}
```

Header DTO to receive the generated key:

```java
package com.example.order;

import java.math.BigDecimal;

public class OrderHeader {
    private Long id;
    private Long tenantId;
    private BigDecimal total;
    private String status;

    public OrderHeader() {
    }

    public Long getId() { return id; }
    public void setId(Long id) { this.id = id; }

    public Long getTenantId() { return tenantId; }
    public void setTenantId(Long tenantId) { this.tenantId = tenantId; }

    public BigDecimal getTotal() { return total; }
    public void setTotal(BigDecimal total) { this.total = total; }

    public String getStatus() { return status; }
    public void setStatus(String status) { this.status = status; }
}
```

In a real project, each public type lives in its own file. Using records for commands does not require MyBatis to map results into records here; the mapper receives explicit values passed by the service.

## 5. Mapper Interface

```java
package com.example.order;

import java.math.BigDecimal;
import org.apache.ibatis.annotations.Param;

public interface OrderMapper {
    int insertOrder(@Param("order") OrderHeader order);

    int decreaseStock(
        @Param("tenantId") long tenantId,
        @Param("productId") long productId,
        @Param("quantity") int quantity
    );

    int insertLine(
        @Param("tenantId") long tenantId,
        @Param("orderId") long orderId,
        @Param("lineNo") int lineNo,
        @Param("productId") long productId,
        @Param("quantity") int quantity,
        @Param("unitPrice") BigDecimal unitPrice
    );

    int insertStockChange(
        @Param("tenantId") long tenantId,
        @Param("orderId") long orderId,
        @Param("productId") long productId,
        @Param("delta") int delta
    );

    OrderHeader findOrder(
        @Param("tenantId") long tenantId,
        @Param("orderId") long orderId
    );
}
```

All parameters are named via `@Param`; XML does not depend on default parameter names or bytecode parameter name metadata.

## 6. Mapper XML

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="com.example.order.OrderMapper">

  <resultMap id="orderHeaderResult"
             type="com.example.order.OrderHeader"
             autoMapping="false">
    <id property="id" column="id"/>
    <result property="tenantId" column="tenant_id"/>
    <result property="total" column="total"/>
    <result property="status" column="status"/>
  </resultMap>

  <insert id="insertOrder"
          useGeneratedKeys="true"
          keyProperty="order.id"
          keyColumn="id">
    INSERT INTO purchase_order (tenant_id, total, status)
    VALUES (
      #{order.tenantId,jdbcType=BIGINT},
      #{order.total,jdbcType=NUMERIC},
      #{order.status,jdbcType=VARCHAR}
    )
  </insert>

  <update id="decreaseStock">
    UPDATE inventory
    SET available = available - #{quantity,jdbcType=INTEGER}
    WHERE tenant_id = #{tenantId,jdbcType=BIGINT}
      AND product_id = #{productId,jdbcType=BIGINT}
      AND available &gt;= #{quantity,jdbcType=INTEGER}
  </update>

  <insert id="insertLine">
    INSERT INTO order_line
      (tenant_id, order_id, line_no, product_id, quantity, unit_price)
    VALUES (
      #{tenantId,jdbcType=BIGINT},
      #{orderId,jdbcType=BIGINT},
      #{lineNo,jdbcType=INTEGER},
      #{productId,jdbcType=BIGINT},
      #{quantity,jdbcType=INTEGER},
      #{unitPrice,jdbcType=NUMERIC}
    )
  </insert>

  <insert id="insertStockChange">
    INSERT INTO inventory_change (tenant_id, order_id, product_id, delta)
    VALUES (
      #{tenantId,jdbcType=BIGINT},
      #{orderId,jdbcType=BIGINT},
      #{productId,jdbcType=BIGINT},
      #{delta,jdbcType=INTEGER}
    )
  </insert>

  <select id="findOrder" resultMap="orderHeaderResult" useCache="false">
    SELECT id, tenant_id, total, status
    FROM purchase_order
    WHERE tenant_id = #{tenantId,jdbcType=BIGINT}
      AND id = #{orderId,jdbcType=BIGINT}
  </select>

</mapper>
```

Deducting stock with a conditional UPDATE avoids the "SELECT to check then unconditional UPDATE" pattern prone to race windows. The check constraint provides an extra layer of protection.

When the update count is 0, this exercise treats missing inventory and insufficient quantity uniformly as "unable to fulfill product". If business logic needs to distinguish them, design an appropriate check without dropping the guard condition from the UPDATE.

## 7. Service as Transaction Boundary

```java
package com.example.order;

import java.math.BigDecimal;
import java.util.Comparator;
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderService {
    private final OrderMapper orderMapper;

    public OrderService(OrderMapper orderMapper) {
        this.orderMapper = orderMapper;
    }

    @Transactional(transactionManager = "transactionManager")
    public OrderReceipt placeOrder(long trustedTenantId,
                                   PlaceOrderCommand command) {
        List<OrderItem> items = validateAndSort(trustedTenantId, command);
        BigDecimal total = items.stream()
            .map(item -> item.unitPrice().multiply(
                BigDecimal.valueOf(item.quantity())))
            .reduce(BigDecimal.ZERO, BigDecimal::add);

        OrderHeader order = new OrderHeader();
        order.setTenantId(trustedTenantId);
        order.setTotal(total);
        order.setStatus("CREATED");

        requireOne(orderMapper.insertOrder(order), "insertOrder");
        if (order.getId() == null) {
            throw new IllegalStateException("Missing generated order id");
        }

        int lineNo = 0;
        for (OrderItem item : items) {
            int changed = orderMapper.decreaseStock(
                trustedTenantId, item.productId(), item.quantity()
            );
            if (changed != 1) {
                throw new InsufficientStockException(item.productId());
            }

            requireOne(orderMapper.insertLine(
                trustedTenantId, order.getId(), ++lineNo,
                item.productId(), item.quantity(), item.unitPrice()
            ), "insertLine");

            requireOne(orderMapper.insertStockChange(
                trustedTenantId, order.getId(), item.productId(),
                -item.quantity()
            ), "insertStockChange");
        }

        return new OrderReceipt(order.getId(), total);
    }

    private static List<OrderItem> validateAndSort(
            long tenantId, PlaceOrderCommand command) {
        if (tenantId <= 0 || command == null
                || command.items().isEmpty() || command.items().size() > 100) {
            throw new IllegalArgumentException("Invalid order command");
        }

        Set<Long> products = new HashSet<>();
        for (OrderItem item : command.items()) {
            if (item.productId() <= 0
                    || item.quantity() <= 0 || item.quantity() > 10000
                    || item.unitPrice() == null
                    || item.unitPrice().signum() < 0
                    || item.unitPrice().scale() > 2
                    || !products.add(item.productId())) {
                throw new IllegalArgumentException("Invalid order item");
            }
        }
        return command.items().stream()
            .sorted(Comparator.comparingLong(OrderItem::productId))
            .toList();
    }

    private static void requireOne(int affected, String operation) {
        if (affected != 1) {
            throw new IllegalStateException(operation + " affected " + affected);
        }
    }
}
```

Business exception:

```java
package com.example.order;

public class InsufficientStockException extends RuntimeException {
    public InsufficientStockException(long productId) {
        super("Stock could not be reserved for product " + productId);
    }
}
```

This exercise uses an unchecked exception to align with Spring's typical default rollback rules. If switching to a checked exception, configure rollback per contract, such as an appropriate `rollbackFor`, and re-test.

Sorting by product id establishes a consistent lock acquisition order across multi-product orders, reducing some deadlock risk. It does not guarantee deadlocks cannot occur under all workloads or other tasks; an appropriate concurrency-error policy is still needed.

In commercial applications, prices are typically looked up from a trusted source or verified against a quote rather than trusting client-supplied prices. The `unitPrice` parameter here represents data already determined by the business layer so the example can focus on the transaction.

## 8. Why Returning Inside the Method Is Not Yet Commit

In the common Spring proxy model:

```text
caller invokes proxy bean
  -> begin/join transaction
  -> execute OrderService.placeOrder
  -> method constructs OrderReceipt
  -> interceptor completes transaction
  -> caller receives result if completion succeeded
```

The receipt is constructed inside the method before the interceptor-managed completion step. If commit fails, the call through the proxy can throw an error rather than returning the receipt to the caller.

Do not instantiate `new OrderService(...)` directly and expect the annotation to take effect. Nor should you rely on self-invocation on the same instance to start a new transaction under standard proxying.

All mapper code in this exercise runs on the same thread. Offloading part of the work to `CompletableFuture` or another executor does not carry Spring's thread-bound transaction along automatically.

## 9. Success Scenario

Prepare for the test tenant:

```text
Product 101: available = 10
Product 202: available = 8
```

Call the service through the Spring bean:

```java
OrderReceipt receipt = orderService.placeOrder(
    trustedTenantId,
    new PlaceOrderCommand(List.of(
        new OrderItem(101L, 2, new BigDecimal("10.00")),
        new OrderItem(202L, 3, new BigDecimal("20.00"))
    ))
);
```

Verify from an independent read scope after the call completes:

- One header with total 80.00 and status CREATED.
- Two order lines with exact quantities and prices.
- Remaining stock is 8 and 5 respectively.
- Two audit deltas of -2 and -3.
- No changes in any other tenant.

Do not check only `receipt.orderId() > 0`. A generated id does not prove all subsequent operations were persisted within the same transaction.

## 10. Partial-Execution Rollback Scenario

Use an independent test tenant/dataset:

```text
Product 101: available = 10
Product 202: available = 1
```

The request still buys 2 of product 101 and 3 of product 202. Because of product id ordering, product 101 is processed first; product 202 has insufficient stock.

Expected:

1. The service throws `InsufficientStockException`.
2. No header exists for the failed order attempt.
3. No order lines or inventory changes exist for that attempt.
4. Product 101's stock returns to 10, not remaining at 8.
5. Product 202's stock remains 1.

In tenant-isolated test data, you can compare before/after snapshots or count rows belonging to that attempt. Do not assume the entire table is empty if it holds shared fixtures or data from other tests.

This scenario proves that an exception after several successful SQL statements still rolls back the entire scope. Triggering an error before the first mapper call does not prove multiple operations share one transaction.

## 11. Testing Database Errors and Concurrency

Add these cases:

| Test case | What to prove |
| --- | --- |
| Constraint fails in a later operation | Earlier changes roll back |
| Generated key missing due to misconfiguration | Error propagates and header is not left behind |
| Tenant has no matching inventory | Does not modify another tenant's inventory |
| Two requests concurrently buy limited stock | No negative stock; appropriate number of orders succeed |
| Mapper/factory bound to wrong datasource in test fixture | Detects improper management boundary |
| Exception caught inside service | Test catches unintended commit behavior if error is swallowed |

Concurrency cases must use independent transactions on separate threads/tasks, synchronizing start points as needed. Never share one raw `SqlSession` between two threads.

Do not expect every deadlock or concurrency failure to be retried automatically inside the already-failed transaction. If adding retries, typically replay the entire business operation at the proper transaction boundary, with limits and idempotency considerations.

## 12. Pitfalls When Writing Spring Transaction Tests

A test wrapped in `@Transactional` can make the service join the test's transaction; actual commit does not occur when the service returns. Rollback at the end of the test can also hide the fact that you are testing the wrong production boundary.

For this exercise, a clean pattern is:

- Seed fixtures in a separate scope.
- Invoke the real service bean without an unintended outer test transaction.
- Read back verification state in a fresh transaction/session after the service returns or throws.
- Clean up test data via a controlled test mechanism.

If using `TransactionTemplate` in tests to define scopes, clearly separate the setup scope, business scope, and verification scope. Never rely on the same persistence context/cache as proof of committed data without checking the database independently.

## 13. Integration Mistakes That Break Atomicity

- Opening a session manually and committing inside a helper.
- Putting `REQUIRES_NEW` on one part of the workflow while expecting it to roll back with the outer part.
- Using a mapper tied to another datasource while having only one local transaction manager.
- Catching an exception, logging it, and returning as if succeeded.
- Running a sub-operation on another thread without designing a separate transaction boundary.
- Switching to BATCH while still checking immediate update counts after every mapper call.
- Calling an external system and assuming database rollback will undo the external effect.

If business logic genuinely spans multiple databases or external systems, adopt a suitable coordination design. A local transaction in this exercise protects only the database resource managed by its transaction manager.

## 14. Observability When Running the Exercise

Attach a trace id to correlate the service and statements. Record failures by stage: creating header, deducting stock, inserting lines, recording audit, or committing.

You can enable logging for one namespace with synthetic data to inspect SQL order. There is no need to log full commands containing user data. On failure, preserve the JDBC cause and error codes instead of printing only `getMessage()`.

Measure connection hold time and transaction duration as item count grows. The exercise caps items at 100 to bound the contract, while real-world limits must be derived from workload. A long transaction still incurs lock and resource costs even when atomicity is correct.

Do not add a second-level cache as a default step in this exercise. Verify write/read correctness and invalidation first if caching is needed later.

## 15. Completion Criteria

1. Mapper, factory, datasource, and transaction manager are wired properly.
2. The service acts as a real transaction boundary via Spring proxying.
3. Multiple SQL statements include tenant and clear parameters, and generated keys are used properly.
4. Success creates the complete header, lines, audit records, and accurate inventory.
5. Failure after the first operation rolls back the entire designed scope.
6. Tests read independently without being masked by a test-level transaction.
7. Limits around batching, multiple datasources, separate threads, and external side effects are accurately understood.

A well-integrated Spring and MyBatis service keeps SQL explicit in mappers and atomicity at the right business boundary. The critical evidence is database state after both success and failure paths, not merely the presence of `@Transactional`.
