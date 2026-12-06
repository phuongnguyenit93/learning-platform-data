# Injecting Mappers into Business Services

In a Java application integrating MyBatis with Spring, services should receive mappers via dependency injection rather than opening a `SqlSession` manually or instantiating data-access objects themselves. Spring manages a mapper as a proxy bean; the proxy translates Java method calls into mapped statement invocations and executes them through `SqlSessionTemplate`.

This organization lets services focus on business rules and transaction boundaries, while mappers focus on SQL, parameters, and result mapping. Constructor injection makes dependencies explicit and allows testing services without starting a database for every scenario.

## 1. What Is an Injected Mapper Really?

Suppose you have an interface:

```java
public interface ProductMapper {
    Product findById(long id);
}
```

The application does not need to write `ProductMapperImpl` manually. MyBatis-Spring creates a mapper proxy and registers it in the Spring container when scanning is configured properly.

```mermaid
flowchart LR
    Request[Application Request] --> Service[Business Service]
    Service --> Proxy[Spring-Managed Mapper Proxy]
    Proxy --> Template[SqlSessionTemplate]
    Template --> Session[Transaction-Bound SqlSession]
    Session --> SQL[Mapped Statement and JDBC]
    SQL --> DB[Database]
```

The service only needs to know the interface contract. Session mechanics, statement mapping, and connections are handled at the integration layer.

This also explains why a plain Java interface alone is not enough to inject: there must be a mapper bean registration step, and the mapper must be bound to an appropriate factory or template.

## 2. Constructor Injection Is the Default Choice to Prefer

```java
@org.springframework.stereotype.Service
public class ProductQueryService {
    private final ProductMapper productMapper;

    public ProductQueryService(ProductMapper productMapper) {
        this.productMapper = productMapper;
    }

    public Product getRequired(long id) {
        Product product = productMapper.findById(id);
        if (product == null) {
            throw new ProductNotFoundException(id);
        }
        return product;
    }
}
```

With a single constructor in standard Spring configuration, there is no need to add `@Autowired` just for Spring to select that constructor.

Specific benefits:

- The service object cannot be instantiated without its required mapper.
- Fields can be `final`, preventing dependency changes after initialization.
- Readers immediately see which components the service depends on.
- Unit tests can pass mock mappers through the constructor.

Field injection such as `@Autowired private ProductMapper mapper;` can still work, but it makes instantiating the service in tests and expressing dependencies less direct. There is no need to mix multiple injection styles for the same dependency.

More importantly, do not write `new ProductQueryService(...)` in a real application controller and expect Spring to apply `@Transactional` or interceptors to a manually created service. Components requiring Spring mechanisms must be obtained from the container via dependency injection.

## 3. Registering Mappers So Spring Can Find Them

A clear scan configuration:

```java
@org.springframework.context.annotation.Configuration
@org.mybatis.spring.annotation.MapperScan(
    basePackages = "com.example.shop.persistence",
    sqlSessionTemplateRef = "shopSqlSessionTemplate"
)
public class MapperRegistrationConfig {
}
```

Interfaces in the selected package are registered via the mapper scan mechanism. With this approach, there is no need to annotate every interface with `@Mapper` just to repeat the same scanning job.

Another option in applications with suitable auto-configuration infrastructure, such as the MyBatis Spring Boot Starter, is placing `@Mapper` on individual interfaces so automatic scanning discovers them:

```java
@org.apache.ibatis.annotations.Mapper
public interface ProductMapper {
    Product findById(long id);
}
```

Do not assume `@Mapper` alone configures all infrastructure in an arbitrary Spring context. MyBatis-Spring and an appropriate mapper registration mechanism are still required.

Choose one consistent scanning strategy, scope packages cleanly, and avoid registering the same mapper multiple times across overlapping configurations. At the same time, component scanning must find `@Service` classes; mapper scanning does not replace component scanning for services.

## 4. Business Example: Creating an Order and Deducting Stock

The example uses two mappers:

- `InventoryMapper` performs a conditional stock update.
- `PurchaseOrderMapper` inserts the order.

The service is responsible for validating inputs, coordinating both operations, and ensuring they form a single transaction when business rules require it.

Assume the `stock` table has one row per `product_id`, and `purchase_order` has primary key `id`.

```sql
CREATE TABLE stock (
    product_id BIGINT PRIMARY KEY,
    available_quantity INTEGER NOT NULL
);

CREATE TABLE purchase_order (
    id BIGINT PRIMARY KEY,
    product_id BIGINT NOT NULL,
    quantity INTEGER NOT NULL
);
```

The illustrative schema can add constraints, foreign keys, and business columns depending on the actual database system. Order IDs in the example are supplied by the caller so the example does not depend on auto-generated key mechanisms.

### 4.1. Mapper Interfaces

```java
package com.example.shop.persistence;

import org.apache.ibatis.annotations.Param;

public interface InventoryMapper {
    int reserve(@Param("productId") long productId,
                @Param("quantity") int quantity);
}
```

```java
package com.example.shop.persistence;

import org.apache.ibatis.annotations.Param;

public interface PurchaseOrderMapper {
    int insert(@Param("orderId") long orderId,
               @Param("productId") long productId,
               @Param("quantity") int quantity);
}
```

`@Param` makes parameter names used in XML explicit, independent of whether the compiler preserves Java parameter names.

### 4.2. SQL for InventoryMapper

```xml
<mapper namespace="com.example.shop.persistence.InventoryMapper">
    <update id="reserve">
        UPDATE stock
        SET available_quantity = available_quantity - #{quantity}
        WHERE product_id = #{productId}
          AND available_quantity &gt;= #{quantity}
    </update>
</mapper>
```

The `>` operator is escaped as `&gt;` in the XML example. Parameter values use `#{...}` so MyBatis binds them via JDBC rather than concatenating them directly into the SQL string.

The update condition sits right inside the SQL statement. This avoids the pattern of reading stock first and deciding to deduct based on a value that may already be stale when multiple transactions run concurrently.

### 4.3. SQL for PurchaseOrderMapper

```xml
<mapper namespace="com.example.shop.persistence.PurchaseOrderMapper">
    <insert id="insert">
        INSERT INTO purchase_order (id, product_id, quantity)
        VALUES (#{orderId}, #{productId}, #{quantity})
    </insert>
</mapper>
```

The `namespace` must match the fully qualified name of the mapper interface; the statement ID must match the method. Successfully injecting the mapper bean does not by itself prove that XML statements have been loaded correctly.

## 5. Service Receiving Both Mappers via Constructor

Business exception:

```java
package com.example.shop.service;

public class OutOfStockException extends RuntimeException {
    public OutOfStockException(long productId) {
        super("Unable to reserve sufficient stock for product " + productId);
    }
}
```

Service:

```java
package com.example.shop.service;

import com.example.shop.persistence.InventoryMapper;
import com.example.shop.persistence.PurchaseOrderMapper;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class CheckoutService {
    private final InventoryMapper inventoryMapper;
    private final PurchaseOrderMapper orderMapper;

    public CheckoutService(InventoryMapper inventoryMapper,
                           PurchaseOrderMapper orderMapper) {
        this.inventoryMapper = inventoryMapper;
        this.orderMapper = orderMapper;
    }

    @Transactional(transactionManager = "shopTransactionManager")
    public void placeOrder(long orderId, long productId, int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be greater than 0");
        }

        int reserved = inventoryMapper.reserve(productId, quantity);
        if (reserved != 1) {
            throw new OutOfStockException(productId);
        }

        int inserted = orderMapper.insert(orderId, productId, quantity);
        if (inserted != 1) {
            throw new IllegalStateException("Failed to insert exactly one order");
        }
    }
}
```

The example assumes a regular executor, such as `ExecutorType.SIMPLE`, where affected row counts are returned immediately upon DML execution. Do not apply this exact `int` checking logic unchanged to a BATCH executor: a batch mapper may return a sentinel value before JDBC actually executes.

Division of responsibilities:

| Task | Where It Belongs |
|---|---|
| Is the input quantity valid? | Service |
| Conditional stock deduction SQL | Inventory mapper |
| How to signal insufficient stock? | Service |
| Order insert SQL and parameter mapping | Order mapper |
| Both operations committing or rolling back together | Service transaction boundary and transaction manager |

If inserting the order fails due to a duplicate key, the runtime exception propagates out and Spring rolls back the stock reservation under default rules. If stock is insufficient, the order mapper is never called.

## 6. Infrastructure for the Example to Use Proper Sessions and Transactions

The direct configuration below assumes a `DataSource` bean already exists and uses a single data source for the example:

```java
package com.example.shop.config;

import javax.sql.DataSource;

import org.apache.ibatis.session.SqlSessionFactory;
import org.mybatis.spring.SqlSessionFactoryBean;
import org.mybatis.spring.SqlSessionTemplate;
import org.mybatis.spring.annotation.MapperScan;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.ComponentScan;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.support.PathMatchingResourcePatternResolver;
import org.springframework.jdbc.datasource.DataSourceTransactionManager;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.annotation.EnableTransactionManagement;

@Configuration
@EnableTransactionManagement
@ComponentScan("com.example.shop.service")
@MapperScan(
    basePackages = "com.example.shop.persistence",
    sqlSessionTemplateRef = "shopSqlSessionTemplate"
)
public class ShopPersistenceConfig {

    @Bean("shopSqlSessionFactory")
    public SqlSessionFactory shopSqlSessionFactory(DataSource dataSource)
            throws Exception {
        SqlSessionFactoryBean bean = new SqlSessionFactoryBean();
        bean.setDataSource(dataSource);
        bean.setMapperLocations(
            new PathMatchingResourcePatternResolver().getResources(
                "classpath*:mybatis/shop/*.xml"
            )
        );
        return bean.getObject();
    }

    @Bean("shopSqlSessionTemplate")
    public SqlSessionTemplate shopSqlSessionTemplate(
            @Qualifier("shopSqlSessionFactory")
            SqlSessionFactory factory) {
        return new SqlSessionTemplate(factory);
    }

    @Bean("shopTransactionManager")
    public PlatformTransactionManager shopTransactionManager(
            DataSource dataSource) {
        return new DataSourceTransactionManager(dataSource);
    }
}
```

The two example XML files are placed in resources matching `mybatis/shop/*.xml`. Do not use both the abbreviated scan configuration from the earlier section and this full configuration at the same time as two duplicate registration sources; they illustrate the same wiring relationships.

If the Spring Boot Starter already provides a suitable factory, template, and transaction manager, reuse them rather than redeclaring them. Either way, the factory and transaction manager must use the exact same data source resource so mappers participate in the expected transaction.

A controller or another application service must inject `CheckoutService` and call that bean. In the standard Spring proxy model, an internal call `this.placeOrder(...)` does not automatically pass through the transaction proxy.

## 7. Why Not Open a SqlSession Inside This Service?

Do not add:

```java
// Do not add manual session management into a service that already uses mapper beans.
SqlSession session = sqlSessionFactory.openSession();
ProductMapper mapper = session.getMapper(ProductMapper.class);
```

When a mapper is already managed by Spring through a template, opening a session manually introduces a separate data-access path with a different lifecycle. This makes it harder to know which session belongs to the transaction and can detach an operation from the intended unit of work.

The service must also not call `commit()`, `rollback()`, or `close()` on `SqlSessionTemplate`. The template does not allow application code to manage these operations manually; Spring and MyBatis-Spring handle them according to the transaction lifecycle.

With mapper beans using the right template, the service simply invokes methods defined on the mapper contract. Specialized operations such as flushing batches must be designed explicitly around the proper template and executor, rather than scattering session open/close calls across business branches.

## 8. Boundaries Between Business Rules and SQL

It is neither true that every condition belongs in Java nor that every condition belongs in SQL. Place each part where correctness is best guaranteed.

In the example:

- `quantity > 0` is an input check that the service can perform early.
- `available_quantity >= quantity` is a condition that must be checked atomically alongside the update to prevent race conditions.
- "If stock cannot be reserved, do not create the order" is a coordination decision belonging to the service.

Services should not accept arbitrary SQL strings from controllers and forward them to mappers. A mapper contract should express named data operations with typed parameters and meaningful return values.

Mappers should likewise not become places that make HTTP calls, send emails, or orchestrate the entire checkout flow. Such side effects need their own boundaries; they do not automatically roll back simply because a JDBC transaction fails.

In large systems, you can introduce a repository or data-access gateway between services and mappers if the architecture demands it. In direct MyBatis applications, injecting mappers into services is a valid choice; there is no need to add a layer that merely forwards every method without adding clear responsibility.

## 9. Injecting Multiple Mappers and Bean Identification Issues

A service can receive multiple mappers via its constructor as in the checkout example. If the application has multiple beans of the same Java type, Spring needs to know which bean to pick.

```java
public SomeService(
        @org.springframework.beans.factory.annotation.Qualifier("reportMapper")
        ReportMapper mapper) {
    this.mapper = mapper;
}
```

`reportMapper` must be a name or qualifier actually configured on a mapper bean. Writing an arbitrary qualifier does not automatically create or rename a mapper.

In multi-datasource applications, organize mapper packages by resource and configure each `@MapperScan` with the exact `sqlSessionTemplateRef` or `sqlSessionFactoryRef`. Avoid letting one package be picked up by multiple scans pointing to different factories.

A readable wiring diagram looks like:

```text
CheckoutService
  -> InventoryMapper, PurchaseOrderMapper
  -> shopSqlSessionTemplate
  -> shopSqlSessionFactory
  -> shop DataSource

@Transactional("shopTransactionManager")
  -> transaction manager governing the exact shop DataSource
```

Successful injection only proves Spring found a bean. It does not prove the mapper accesses the right database or shares a transaction with another mapper. Verify both the wiring path and integration tests.

## 10. Service Lifecycle Is Not Session Lifecycle

Services are usually singletons, and mapper proxies and templates can also be shared as beans. Actual sessions are obtained by MyBatis-Spring according to transaction context.

Therefore, do not store per-request data in service fields:

```java
// Do not use shared fields to hold per-order state.
private long currentOrderId;
private int currentQuantity;
```

Keep them in method parameters and local variables. The fact that a mapper proxy is safe to share does not make mutable business fields on a service thread-safe.

Similarly, standard JDBC transactions do not automatically propagate across `CompletableFuture`, `parallelStream()`, or `@Async`. If stock reservation and order insertion are split onto separate threads, the shared transaction shown above no longer holds merely because both threads use mapper beans.

## 11. Unit Testing Business Decisions

Constructor injection enables testing services with mock mappers without a Spring context:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;

class CheckoutServiceTest {
    @Test
    void doesNotCreateOrderWhenStockCannotBeReserved() {
        InventoryMapper inventory = mock(InventoryMapper.class);
        PurchaseOrderMapper orders = mock(PurchaseOrderMapper.class);
        CheckoutService service = new CheckoutService(inventory, orders);

        when(inventory.reserve(10L, 3)).thenReturn(0);

        assertThrows(OutOfStockException.class,
            () -> service.placeOrder(9001L, 10L, 3));

        verifyNoInteractions(orders);
    }
}
```

Imports for the service and mapper classes in the test example follow the project's packages. This test verifies a meaningful contract: when stock cannot be reserved, the service does not create an order.

You can also test invalid inputs and unexpected mapper results. There is no need to mock `SqlSessionFactory` or `SqlSessionTemplate` just to test business decisions of a service that only depends on mapper interfaces.

Using `new CheckoutService(...)` in a unit test is intentional for testing pure logic. `@Transactional` is not active in this test. Consequently, the test above does not prove that rollback or real SQL works.

## 12. Integration Testing Wiring and Transactions

Integration tests require a real Spring context, real mapper XML, and an appropriate test database.

An important scenario:

1. Prepare stock for the product at 5.
2. Prepare an existing order with `id = 9001` so the subsequent insert hits a duplicate key.
3. Call `CheckoutService.placeOrder(9001, productId, 2)` through the Spring bean.
4. Assert that the call fails.
5. Read using a fresh transaction/connection and verify stock is still 5.

This scenario proves that the inventory mapper and order mapper share a rolled-back transaction, rather than merely proving both methods were invoked.

Include success and out-of-stock cases as well. If the application has multiple data sources, check data in the exact target data source to catch a mapper bound to the wrong factory.

Avoid letting an automatic test transaction mask the service transaction. A `@Transactional` test can make a `REQUIRED` service join the test transaction and only roll back when the test finishes. To verify the service's own commit/rollback boundary, invoke it from a test without an outer transaction or explicitly manage test transaction lifecycles.

## 13. Diagnosing Common Mapper Injection Errors

| Symptom | Cause to Check |
|---|---|
| No bean of mapper type | Package not scanned, config not imported, missing MyBatis-Spring infrastructure |
| No service bean | Component scan misses service package or service instantiated via `new` |
| Multiple matching beans | Duplicate registration, multiple factories creating the same mapper, missing qualifier |
| `Invalid bound statement` | XML not loaded, wrong namespace, wrong method ID, or resource path issue |
| Injected successfully, but SQL hits wrong database | Mapper scan references wrong factory/template |
| Second mapper fails, yet first change remains | Missing real transaction, self-invocation, wrong transaction manager, or mapper outside that resource |
| Mock tests pass, but application fails | Unit tests do not verify wiring, XML, TypeHandlers, or real database behavior |
| Unexpected row counts when using BATCH | Inspecting sentinel return value before batch execution instead of final update counts |

Do not fix these errors by adding `@Autowired` everywhere. Trace the path service -> mapper bean -> template/factory -> data source and check the corresponding statements.

## 14. Principles to Apply

Injecting mappers via constructors gives services explicit dependencies, makes them easy to test, and avoids manual session ownership. Mapper scanning together with template/factory configuration ensures interfaces become data-access beans; service-level transactions ensure operations coordinate as proper business units.

Whenever adding a mapper to a service, identify its parameter/result contract, which data source the mapper uses, and which transaction the call will join. Those three details matter more than merely getting Spring to boot without injection errors.
