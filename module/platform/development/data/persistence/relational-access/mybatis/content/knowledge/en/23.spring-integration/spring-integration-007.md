# Configuring the Transaction Manager to Use the Same DataSource

In a MyBatis application integrated with Spring, `@Transactional` coordinates Mapper operations properly only when the transaction manager and `SqlSessionFactory` share a compatible `DataSource` resource. Having the same database address or the same login credentials is not enough to guarantee that.

The goal of the configuration is for the transaction manager to open a transaction on a connection, while MyBatis obtains the exact connection bound to that transaction. When configured correctly, multiple statements within one business unit can commit or roll back together without the service managing `SqlSession` manually.

## 1. Why Must They Use the Same DataSource?

With local JDBC transactions, Spring manages connections per data source. The transaction manager obtains a connection from the `DataSource`, configures its transaction state, and binds that resource to the current execution context.

When MyBatis-Spring executes a Mapper, the integrated transaction mechanism looks up the appropriate connection through Spring. To find the exact resource managed by the transaction manager, MyBatis's factory must use a data source wired consistently with the manager.

```text
                           Shared DataSource
                           /               \
                          /                 \
             transaction manager       SqlSessionFactory
                       |                     |
                       |               Mapper via MyBatis-Spring
                       |                     |
                       +---- shared transactional connection ----+
```

If the transaction manager uses pool A while the Mapper uses pool B, an annotation on the service cannot automatically merge two connections into a single JDBC transaction.

### 1.1. Same URL Does Not Mean Same Transaction Resource

Two beans can connect to the same database and still be two independent pools:

```text
poolA --> jdbc:.../application_db
poolB --> jdbc:.../application_db
```

If the manager governs pool A and MyBatis obtains connections from pool B, rolling back on A's connection will not roll back write statements already executed on B's connection.

In typical configurations, the clearest approach is to inject the exact same `DataSource` bean into both components. When using proxy or routing data sources, understand the target resource and Spring's resource-binding rules; do not merely compare URL strings.

## 2. Components That Must Be Wired Consistently

| Component | Role | Required Consistency |
|---|---|---|
| `DataSource` | Supplies connections | Must be the chosen data source for the unit of work |
| `SqlSessionFactory` | Creates sessions and executes Mappers | Must use the matching data source and Spring-integrated transaction mechanism |
| `SqlSessionTemplate` or Mapper proxy | Entry point for MyBatis calls in Spring | Uses the right factory without opening a separate session path |
| Transaction manager | Begins, commits, and rolls back transactions | Manages the corresponding data source |
| `@Transactional` | Selects transaction boundary and policy | Selects the right manager when multiple managers exist |

This is a single chain of links. Picking the right manager while the Mapper is scanned into another factory can still fail; picking the right factory while the service selects another manager also misses the goal.

## 3. Java Configuration for a Single Data Source

The example below assumes the application already has a `DataSource` bean named `appDataSource`, configured for the environment. Spring JDBC, MyBatis, and MyBatis-Spring libraries must be compatible with the project.

```java
package example.config;

import javax.sql.DataSource;

import org.apache.ibatis.session.SqlSessionFactory;
import org.mybatis.spring.SqlSessionFactoryBean;
import org.mybatis.spring.annotation.MapperScan;
import org.mybatis.spring.transaction.SpringManagedTransactionFactory;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.support.PathMatchingResourcePatternResolver;
import org.springframework.jdbc.datasource.DataSourceTransactionManager;
import org.springframework.transaction.annotation.EnableTransactionManagement;

@Configuration
@EnableTransactionManagement
@MapperScan(
        basePackages = "example.persistence.mapper",
        sqlSessionFactoryRef = "appSqlSessionFactory"
)
public class PersistenceConfig {

    @Bean("appSqlSessionFactory")
    public SqlSessionFactory appSqlSessionFactory(
            @Qualifier("appDataSource") DataSource dataSource)
            throws Exception {
        SqlSessionFactoryBean factory = new SqlSessionFactoryBean();
        factory.setDataSource(dataSource);
        factory.setTransactionFactory(new SpringManagedTransactionFactory());
        factory.setMapperLocations(
                new PathMatchingResourcePatternResolver()
                        .getResources("classpath*:mapper/**/*.xml")
        );
        return factory.getObject();
    }

    @Bean("appTransactionManager")
    public DataSourceTransactionManager appTransactionManager(
            @Qualifier("appDataSource") DataSource dataSource) {
        return new DataSourceTransactionManager(dataSource);
    }
}
```

Both bean methods accept `@Qualifier("appDataSource")`. This makes the binding obvious when reading the configuration instead of guessing from the parameter name `dataSource`.

`SqlSessionFactoryBean` uses Spring's integrated transaction mechanism by default; the example sets `SpringManagedTransactionFactory` explicitly to make the intent clear. Do not swap it out for a standalone JDBC transaction strategy and expect Spring coordination to remain intact.

`@MapperScan` binds interfaces in the package to the named factory. Injected Mappers go through MyBatis-Spring; services never need to call `openSession()`.

Both the configuration class and services must actually be loaded by Spring. Simply having annotations on a class outside the context does not produce working transaction infrastructure.

## 4. Selecting the Transaction Manager in a Service

When the manager name does not follow a default convention or when the application has multiple managers, select it explicitly:

```java
@Transactional(transactionManager = "appTransactionManager")
public void placeOrder(long stockId, int quantity, String orderCode) {
    // Mapper operations within the business unit.
}
```

The name in the annotation is the Spring bean name, not the transaction manager class name or the data source name.

Assuming the call comes from another bean through the Spring proxy, the intended execution flow is:

```text
Transaction proxy selects appTransactionManager
    |
    +-- manager obtains connection from appDataSource and starts transaction
    |
    +-- service invokes Mappers of appSqlSessionFactory
    |
    +-- MyBatis-Spring uses the connection participating in that transaction
    |
    +-- service finishes --> commit or roll back per rules
```

Do not manually call `commit()`, `rollback()`, or `close()` on sessions managed by MyBatis-Spring infrastructure. Completion boundaries here belong to Spring's transaction manager.

## 5. Example: Two Mappers That Must Roll Back Together

Suppose placing an order requires reducing stock and inserting the order. Both tables reside in the same data source and use the configured transaction manager.

### 5.1. Stock Mapper

```java
public interface StockMapper {
    int decrease(@Param("stockId") long stockId,
                 @Param("quantity") int quantity);
}
```

```xml
<mapper namespace="example.persistence.mapper.StockMapper">
    <update id="decrease">
        UPDATE stock
        SET available = available - #{quantity}
        WHERE id = #{stockId}
          AND available &gt;= #{quantity}
    </update>
</mapper>
```

### 5.2. Order Mapper

```java
public interface OrderMapper {
    int insert(@Param("code") String code,
               @Param("stockId") long stockId,
               @Param("quantity") int quantity);
}
```

```xml
<mapper namespace="example.persistence.mapper.OrderMapper">
    <insert id="insert">
        INSERT INTO purchase_order (order_code, stock_id, quantity)
        VALUES (#{code}, #{stockId}, #{quantity})
    </insert>
</mapper>
```

These interfaces reside in the scanned package; the XML files sit where the factory loads them and have namespaces matching the fully qualified interface names. `@Param` belongs to `org.apache.ibatis.annotations.Param`.

### 5.3. Coordinating Service

```java
@Service
public class OrderService {
    private final StockMapper stockMapper;
    private final OrderMapper orderMapper;

    public OrderService(StockMapper stockMapper, OrderMapper orderMapper) {
        this.stockMapper = stockMapper;
        this.orderMapper = orderMapper;
    }

    @Transactional(transactionManager = "appTransactionManager")
    public void placeOrder(long stockId, int quantity, String orderCode) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("Quantity must be greater than 0");
        }

        if (stockMapper.decrease(stockId, quantity) != 1) {
            throw new IllegalStateException("Insufficient stock");
        }

        if (orderMapper.insert(orderCode, stockId, quantity) != 1) {
            throw new IllegalStateException("Failed to create order");
        }
    }
}
```

If inserting the order raises a runtime error and that error propagates out of the service, Spring's default rollback rules apply. When both Mappers truly share the same transaction resource, the uncommitted stock deduction is rolled back as well.

If the manager uses a different data source, the annotation may still be present, yet the stock deduction is not guaranteed to roll back under the transaction we thought was managing it. That is why verification with real write behavior is essential.

## 6. DataSourceTransactionManager or JdbcTransactionManager?

`DataSourceTransactionManager` is the familiar choice for local JDBC transactions on a single data source. `JdbcTransactionManager` also belongs to Spring JDBC infrastructure and adds exception translation during commit/rollback steps in Spring versions that support it.

The specific class choice depends on the Spring version and project conventions. The unchanging principle is that the chosen manager must govern the data source that MyBatis actually uses in that unit of work.

Do not pick a transaction manager merely because one already exists in the context. For example, a manager from another infrastructure layer or a manager using a different data source must be evaluated by the exact resource it governs.

In JTA or distributed transaction environments, resource coordination has its own requirements. Configuring one local JDBC manager per source does not automatically produce an atomic transaction spanning multiple data sources.

## 7. Spring Boot: Identify Auto-Configured Beans Before Overriding

When using the MyBatis Spring Boot starter together with Boot's JDBC infrastructure, many beans may be created automatically based on present beans and auto-configuration conditions.

In a simple single-datasource setup, copying the entire Java configuration above may not be necessary. Still, confirm which data source the auto-created factory and transaction manager actually use.

When the application creates its own factory, has multiple `DataSource` beans, or has multiple transaction managers, do not assume default configuration automatically selects everything properly. Use bean names, qualifiers, and scan configurations to make bindings explicit.

`@Primary` can help pick a default bean when injecting by type, but it is not a transaction-binding mechanism. If the factory is explicitly configured with source A while the default manager receives source B, putting `@Primary` elsewhere will not fix that mismatched wiring.

## 8. Multiple Data Sources: Map Everything Before Configuring

An application might be organized as follows:

| Group | DataSource | SqlSessionFactory | Transaction Manager |
|---|---|---|---|
| Sales | `salesDataSource` | `salesSqlSessionFactory` | `salesTransactionManager` |
| Reporting | `reportDataSource` | `reportSqlSessionFactory` | `reportTransactionManager` |

For each group, build the factory and manager from the same corresponding data source, then scan Mappers into the matching factory:

```java
@MapperScan(
        basePackages = "example.sales.mapper",
        sqlSessionFactoryRef = "salesSqlSessionFactory"
)
```

```java
@MapperScan(
        basePackages = "example.report.mapper",
        sqlSessionFactoryRef = "reportSqlSessionFactory"
)
```

The sales write service selects:

```java
@Transactional(transactionManager = "salesTransactionManager")
```

If this service simultaneously invokes a reporting Mapper backed by a different data source, that call does not automatically become an atomic part of the sales transaction. Design coordination appropriate to requirements; do not simply put a manager name in one place and assume two connections are merged.

Also avoid overlapping `@MapperScan` scopes that cause an interface to be bound to the wrong factory. Looking at any Mapper, developers should be able to tell which data source and manager it uses.

## 9. Proxy and Routing DataSources

In setups using `TransactionAwareDataSourceProxy`, `LazyConnectionDataSourceProxy`, or a routing data source, the beans visible across layers may be wrappers. Understand which wrapper Spring unwraps or uses as the binding resource key.

The practical rule is to follow the exact integration model of the proxies in use so MyBatis and the transaction manager encounter a consistent transaction resource. Simple reference comparison is only a diagnostic hint when no special wrapper is present.

With a routing data source, the route selection must remain consistent throughout the transaction. Switching the routing context between two statements does not mean a connection already bound to the transaction will switch to a different database.

In particular, if the manager obtains a connection when the transaction starts, setting the route inside the `@Transactional` method body may already be too late. Determine when routing is selected according to the application's proxy design and connection-acquisition timing.

## 10. Combining MyBatis with JdbcTemplate

A service can use both MyBatis Mappers and `JdbcTemplate` within the same local JDBC transaction if both are configured with the matching data source resource and participate properly in Spring infrastructure.

```text
Spring transaction on appDataSource
    |
    +-- MyBatis Mapper --> transactional connection
    |
    +-- JdbcTemplate(appDataSource) --> same transaction resource
```

Do not manually call `DriverManager.getConnection(...)` just because the URL matches the active data source. A connection obtained independently is not automatically bound to the current Spring transaction.

Similarly, another `SqlSessionFactory` created separately inside a service does not automatically participate properly just because it reads the same connection settings. Always use the infrastructure wired by the container.

## 11. Checking Configuration and Verifying Rollback

### 11.1. Comparing Resources in Simple Configurations

In a configuration without special wrappers, you can inspect the data sources held by the factory and manager:

```java
DataSource mapperSource = appSqlSessionFactory
        .getConfiguration()
        .getEnvironment()
        .getDataSource();

DataSource transactionSource = appTransactionManager.getDataSource();

System.out.println(mapperSource == transactionSource);
```

A `true` result is a helpful confirmation for same-instance setups in simple cases. It does not replace transaction tests and is not a universal rule for judging every proxy configuration right or wrong.

### 11.2. Verifying with an Error After the First Write

Using the stock and order example, a `UNIQUE` constraint on `purchase_order.order_code` can produce a controlled failure:

1. Prepare a product with a known stock level and an existing order with code `ORDER-EXISTS`.
2. Call the service through the Spring bean to place another order with that same code.
3. Stock deduction runs first; order insertion violates the constraint and raises an error.
4. Let the error propagate past the service boundary, rolling back the transaction under the appropriate rules.
5. After the transaction finishes, read back using an independent transaction/connection and verify stock has not decreased.

This test verifies the atomicity of the unit of work rather than merely checking that an annotation exists. If the test method itself wraps the entire scenario in one outer transaction, control that boundary so it does not mask how the service behaves in real execution.

Also test the success path: a new order code is inserted and stock decreases by the exact amount. Testing only rollback without testing commit can miss configurations where data is never finalized as expected.

## 12. When Rollback Does Not Behave as Expected

| What to Check | Why It Matters |
|---|---|
| Which data sources the factory and manager use | Mismatched resources prevent rollback from governing the intended statements |
| Which factory the Mapper is scanned into | Misconfigured scanning can route queries to another pool or database |
| Which manager `@Transactional` selects | Multiple managers make default selection easy to misinterpret |
| Whether the service is called through a proxy | Self-invocation or objects created with `new` may not start transactions as expected |
| Whether exceptions are caught and swallowed | The transaction proxy may never receive a failure signal |
| Whether the exception is checked or runtime | Default rollback rules differ; explicit configuration may be needed |
| Whether connections or sessions are opened manually | Independent resource paths may fall outside the intended transaction |
| Whether work switches to another thread | Transaction context does not propagate automatically to arbitrary async tasks |

Do not jump straight to adding `rollbackFor=Exception.class` if the root cause is a mismatched data source. Rollback rules only decide when the manager rolls back; they do not give the manager control over a connection outside its scope.

## 13. Principles for Easily Verifiable Configuration

With a single data source, inject the same bean into both the factory and transaction manager, route Mappers through MyBatis-Spring, and place transactions on services. With multiple sources, name each `DataSource`–factory–manager set clearly and wire them with qualifiers and explicit bean references.

After configuring, verify with a flow containing at least two write operations and an error raised after the first write. Proper configuration must show in the final persisted data: either the entire business unit commits, or changes within the transaction roll back according to the chosen policy.
