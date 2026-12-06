# Configuring Multiple SqlSessionFactories and Binding the Right Mappers

When an application accesses multiple databases, each mapper group must be bound to the right `SqlSessionFactory`, data source, and transaction manager. Misconfiguration may trigger missing-statement errors, or worse, succeed silently against the wrong database if schemas look similar.

This article sets up two independent groups: an orders database and a reporting database. The goal is to make every relationship explicit via bean names, mapper scan scopes, XML paths, and transaction boundaries, so adding a data source never introduces hidden dependencies on a default bean.

## 1. One Factory Represents One MyBatis Configuration

Desired structure:

```text
example.orders.mapper
        |
        v
ordersSqlSessionTemplate
        |
        v
ordersSqlSessionFactory
        |
        v
ordersDataSource
        |
        v
Orders Database

example.reporting.mapper
        |
        v
reportingSqlSessionTemplate
        |
        v
reportingSqlSessionFactory
        |
        v
reportingDataSource
        |
        v
Reporting Database
```

Each `SqlSessionFactory` maintains its own MyBatis configuration: mapped statements, result maps, type aliases, plugins, settings, and associated caches. Two factories do not automatically share registries merely by residing in the same Spring context.

Relationships to keep consistent:

| Group | DataSource | Factory | Template | Transaction Manager |
|---|---|---|---|---|
| Orders | `ordersDataSource` | `ordersSqlSessionFactory` | `ordersSqlSessionTemplate` | `ordersTransactionManager` |
| Reporting | `reportingDataSource` | `reportingSqlSessionFactory` | `reportingSqlSessionTemplate` | `reportingTransactionManager` |

Do not reuse a single mutable `org.apache.ibatis.session.Configuration` instance across both factories. When configuring in Java, create a separate configuration object per factory and apply shared settings in a controlled way.

## 2. Separate Packages and Resources Before Writing Beans

Example layout:

```text
src/main/java/
  example/config/DataSourceConfig.java
  example/config/OrdersMyBatisConfig.java
  example/config/ReportingMyBatisConfig.java
  example/orders/mapper/OrderMapper.java
  example/reporting/mapper/SalesReportMapper.java

src/main/resources/
  jdbc.properties
  mybatis/orders/OrderMapper.xml
  mybatis/reporting/SalesReportMapper.xml
```

Two important rules:

- Mapper packages of the two groups must not have overlapping scan scopes.
- Each factory must load only its own group's XML files.

Separating packages while letting both factories load `classpath*:mybatis/**/*.xml` can cause each factory to contain statements from both groups. When that happens, mapper-binding bugs are easily masked because statements exist while SQL executes against the wrong data source.

Conversely, separating XML files while using one broad mapper scan without specifying a factory/template can lead to ambiguous bean selection or binding to the wrong group.

## 3. Creating Two Explicitly Named DataSources

If application infrastructure already provides the data sources, reuse them. The example below shows creating them with HikariCP in standard Spring:

```java
package example.config;

import com.zaxxer.hikari.HikariDataSource;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.PropertySource;
import org.springframework.core.env.Environment;

@Configuration
@PropertySource("classpath:jdbc.properties")
public class DataSourceConfig {

    @Bean(name = "ordersDataSource", destroyMethod = "close")
    public HikariDataSource ordersDataSource(Environment environment) {
        return createDataSource(environment, "app.datasource.orders", "ordersPool");
    }

    @Bean(name = "reportingDataSource", destroyMethod = "close")
    public HikariDataSource reportingDataSource(Environment environment) {
        return createDataSource(
                environment, "app.datasource.reporting", "reportingPool");
    }

    private HikariDataSource createDataSource(
            Environment environment, String prefix, String poolName) {
        HikariDataSource dataSource = new HikariDataSource();
        dataSource.setPoolName(poolName);
        dataSource.setJdbcUrl(
                environment.getRequiredProperty(prefix + ".jdbc-url"));
        dataSource.setUsername(
                environment.getRequiredProperty(prefix + ".username"));
        dataSource.setPassword(
                environment.getRequiredProperty(prefix + ".password"));
        dataSource.setMaximumPoolSize(
                environment.getProperty(
                        prefix + ".maximum-pool-size", Integer.class, 10));
        return dataSource;
    }
}
```

Resource `jdbc.properties`:

```properties
app.datasource.orders.jdbc-url=jdbc:postgresql://localhost:5432/orders_db
app.datasource.orders.username=orders_app
app.datasource.orders.password=${ORDERS_DB_PASSWORD}
app.datasource.orders.maximum-pool-size=10

app.datasource.reporting.jdbc-url=jdbc:postgresql://localhost:5432/reporting_db
app.datasource.reporting.username=reporting_app
app.datasource.reporting.password=${REPORTING_DB_PASSWORD}
app.datasource.reporting.maximum-pool-size=5
```

Passwords are supplied from the runtime environment. Dependencies must include the JDBC driver and HikariCP compatible with the project's version set.

Because the example sets properties via setters, the mapping between `jdbc-url` and `setJdbcUrl` is explicit. If switching to automatic property binding, follow the exact property contract of the class or configuration properties object being bound; do not assume every `DataSource` uses the same URL property name.

Both pool sizes are budgeted separately. Total connections the application can open equal the sum across pools multiplied by instance count, so do not copy a large pool size onto every data source without calculating the connection budget.

## 4. Configuring the Orders Factory and Mappers

```java
package example.config;

import java.io.IOException;
import javax.sql.DataSource;

import org.apache.ibatis.session.SqlSessionFactory;
import org.mybatis.spring.SqlSessionFactoryBean;
import org.mybatis.spring.SqlSessionTemplate;
import org.mybatis.spring.annotation.MapperScan;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.Resource;
import org.springframework.core.io.support.PathMatchingResourcePatternResolver;
import org.springframework.jdbc.datasource.DataSourceTransactionManager;
import org.springframework.transaction.PlatformTransactionManager;

@Configuration
@MapperScan(
        basePackages = "example.orders.mapper",
        sqlSessionTemplateRef = "ordersSqlSessionTemplate")
public class OrdersMyBatisConfig {

    @Bean("ordersSqlSessionFactory")
    public SqlSessionFactoryBean ordersSqlSessionFactory(
            @Qualifier("ordersDataSource") DataSource dataSource)
            throws IOException {
        SqlSessionFactoryBean factoryBean = new SqlSessionFactoryBean();
        factoryBean.setDataSource(dataSource);

        Resource[] mapperResources =
                new PathMatchingResourcePatternResolver()
                        .getResources("classpath*:mybatis/orders/**/*.xml");
        if (mapperResources.length == 0) {
            throw new IllegalStateException("Orders mapper XML files not found");
        }
        factoryBean.setMapperLocations(mapperResources);
        return factoryBean;
    }

    @Bean("ordersSqlSessionTemplate")
    public SqlSessionTemplate ordersSqlSessionTemplate(
            @Qualifier("ordersSqlSessionFactory") SqlSessionFactory factory) {
        return new SqlSessionTemplate(factory);
    }

    @Bean("ordersTransactionManager")
    public PlatformTransactionManager ordersTransactionManager(
            @Qualifier("ordersDataSource") DataSource dataSource) {
        return new DataSourceTransactionManager(dataSource);
    }
}
```

Every input with multiple beans of the same type is selected via `@Qualifier`. Mapper scan uses `sqlSessionTemplateRef` to link the interface group to the exact template.

The factory bean is named `ordersSqlSessionFactory`, yet when injected by that name with type `SqlSessionFactory`, Spring supplies the factory product per the `FactoryBean` contract.

## 5. Configuring the Reporting Group

The second group follows a similar structure without reusing the first group's data source or XML paths:

```java
package example.config;

import java.io.IOException;
import javax.sql.DataSource;

import org.apache.ibatis.session.SqlSessionFactory;
import org.mybatis.spring.SqlSessionFactoryBean;
import org.mybatis.spring.SqlSessionTemplate;
import org.mybatis.spring.annotation.MapperScan;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.Resource;
import org.springframework.core.io.support.PathMatchingResourcePatternResolver;
import org.springframework.jdbc.datasource.DataSourceTransactionManager;
import org.springframework.transaction.PlatformTransactionManager;

@Configuration
@MapperScan(
        basePackages = "example.reporting.mapper",
        sqlSessionTemplateRef = "reportingSqlSessionTemplate")
public class ReportingMyBatisConfig {

    @Bean("reportingSqlSessionFactory")
    public SqlSessionFactoryBean reportingSqlSessionFactory(
            @Qualifier("reportingDataSource") DataSource dataSource)
            throws IOException {
        SqlSessionFactoryBean factoryBean = new SqlSessionFactoryBean();
        factoryBean.setDataSource(dataSource);

        Resource[] mapperResources =
                new PathMatchingResourcePatternResolver()
                        .getResources("classpath*:mybatis/reporting/**/*.xml");
        if (mapperResources.length == 0) {
            throw new IllegalStateException("Reporting mapper XML files not found");
        }
        factoryBean.setMapperLocations(mapperResources);
        return factoryBean;
    }

    @Bean("reportingSqlSessionTemplate")
    public SqlSessionTemplate reportingSqlSessionTemplate(
            @Qualifier("reportingSqlSessionFactory") SqlSessionFactory factory) {
        return new SqlSessionTemplate(factory);
    }

    @Bean("reportingTransactionManager")
    public PlatformTransactionManager reportingTransactionManager(
            @Qualifier("reportingDataSource") DataSource dataSource) {
        return new DataSourceTransactionManager(dataSource);
    }
}
```

A root configuration class can import the groups:

```java
@Configuration
@EnableTransactionManagement
@Import({
        DataSourceConfig.class,
        OrdersMyBatisConfig.class,
        ReportingMyBatisConfig.class
})
public class PersistenceConfig {
}
```

These annotations belong to `org.springframework.context.annotation`, except `EnableTransactionManagement`, which belongs to `org.springframework.transaction.annotation`.

If the application already component-scans configuration classes, an extra root class following this exact pattern is not mandatory. What must be ensured is that configurations load cleanly without another broad scanner rescanning both mapper packages.

## 6. Mappers and XML Must Match Their Group

### 6.1. Orders Mapper

```java
package example.orders.mapper;

import org.apache.ibatis.annotations.Param;

public interface OrderMapper {
    String findStatus(@Param("id") long id);

    int changeStatus(@Param("id") long id,
                     @Param("status") String status);
}
```

Resource `mybatis/orders/OrderMapper.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.orders.mapper.OrderMapper">
    <select id="findStatus" resultType="java.lang.String">
        SELECT status
        FROM sales_order
        WHERE id = #{id}
    </select>

    <update id="changeStatus">
        UPDATE sales_order
        SET status = #{status}
        WHERE id = #{id}
    </update>
</mapper>
```

### 6.2. Reporting Mapper

```java
package example.reporting.mapper;

import java.math.BigDecimal;
import java.time.LocalDate;
import org.apache.ibatis.annotations.Param;

public interface SalesReportMapper {
    BigDecimal totalForDay(@Param("day") LocalDate day);
}
```

Resource `mybatis/reporting/SalesReportMapper.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.reporting.mapper.SalesReportMapper">
    <select id="totalForDay" resultType="java.math.BigDecimal">
        SELECT COALESCE(SUM(amount), 0)
        FROM daily_sales
        WHERE business_day = #{day}
    </select>
</mapper>
```

Each database's schema must be prepared separately. For example, you might use `sales_order(id BIGINT, status VARCHAR(...))` in orders and `daily_sales(business_day DATE, amount DECIMAL(...))` in reporting, with keys and constraints defined by the project.

If a factory needs aliases, TypeHandlers, or plugins, configure them on the exact factory. An alias registered on the orders factory does not appear automatically on the reporting factory. With shared TypeHandlers or plugins, reuse an instance only when the component's design permits it; avoid mutable state tied to a single data source.

## 7. Selecting the Transaction Manager in Services

Orders service:

```java
@Service
public class OrderService {
    private final OrderMapper orderMapper;

    public OrderService(OrderMapper orderMapper) {
        this.orderMapper = orderMapper;
    }

    @Transactional(transactionManager = "ordersTransactionManager")
    public void changeStatus(long id, String status) {
        int affectedRows = orderMapper.changeStatus(id, status);
        if (affectedRows != 1) {
            throw new IllegalStateException("Did not update exactly one order");
        }
    }
}
```

Reporting service:

```java
@Service
public class ReportingService {
    private final SalesReportMapper salesReportMapper;

    public ReportingService(SalesReportMapper salesReportMapper) {
        this.salesReportMapper = salesReportMapper;
    }

    @Transactional(
            transactionManager = "reportingTransactionManager",
            readOnly = true)
    public BigDecimal totalForDay(LocalDate day) {
        return salesReportMapper.totalForDay(day);
    }
}
```

Services must be registered in Spring and invoked through the proper transaction proxy mechanism. The transaction manager name clearly indicates which data source must be governed.

`@Transactional` using the orders manager does not automatically govern a mapper bound to the reporting data source. Calling two mappers within the same Java method does not automatically produce an atomic transaction across two data sources.

If writing to two data sources requires both to succeed or fail together, select a multi-resource transaction mechanism or another consistency workflow matching requirements. Two separate `DataSourceTransactionManager` beans do not create that guarantee by themselves.

`readOnly=true` also does not make a data source read-only in terms of database permissions. To protect the reporting source, combine interface design, database account privileges, and operational policies.

## 8. sqlSessionFactoryRef or sqlSessionTemplateRef?

Two common mapper scan forms:

```java
@MapperScan(
        basePackages = "example.orders.mapper",
        sqlSessionFactoryRef = "ordersSqlSessionFactory")
```

```java
@MapperScan(
        basePackages = "example.orders.mapper",
        sqlSessionTemplateRef = "ordersSqlSessionTemplate")
```

| Option | Meaning |
|---|---|
| `sqlSessionFactoryRef` | Binds mappers to a factory; infrastructure creates/uses an appropriate template |
| `sqlSessionTemplateRef` | Uses the exact specified template |

The main example picks the template to show the full wiring chain explicitly. If a template uses a custom executor type such as `BATCH`, specifying the template makes that choice clearer as well.

Do not declare two scanners for the same package just to supply both attributes. Pick one binding style per group and verify it all the way down to the data source.

## 9. Why Does @Primary Not Replace Explicit Wiring?

`@Primary` helps Spring pick a bean when multiple candidates of the same type exist in certain dependency injection situations. It has no idea which mapper belongs to which database.

For example, if the orders factory is marked primary and a reporting mapper gets scanned without an explicit reference, the application may silently pick the default factory instead of throwing an ambiguity error. That makes misconfiguration harder to catch.

You can use `@Primary` to express an intentional default for other components, yet you should still link each mapper group by ref and each factory by qualifier. Likewise, do not rely on a single default transaction manager to cover every service when the application has multiple data sources.

## 10. Duplicate Mapper Bean Names and Overlapping Scans

Two interfaces in different packages sharing the same simple name, for instance:

```text
example.orders.mapper.CustomerMapper
example.reporting.mapper.CustomerMapper
```

can produce colliding default bean names. Separating packages does not automatically resolve bean name collisions inside the same Spring context.

Ways to handle this include:

- Naming interfaces to reflect their group, such as `OrdersCustomerMapper` and `ReportingCustomerMapper`.
- Registering via `MapperFactoryBean` with explicit bean names.
- Using an appropriate naming strategy if the scanner and project's versions support it, then verifying actual bean names.

When registering a mapper explicitly, avoid letting a scanner re-register that same mapper. Do not enable bean overriding just to hide conflicts without knowing which factory the surviving bean uses.

## 11. Using the Same Interface Across Two Factories

In some systems, two databases have compatible schemas and need to use the same interface with two configurations. In that case, explicit registration is usually clearer:

```java
@Bean("primaryCustomerMapper")
public MapperFactoryBean<CustomerMapper> primaryCustomerMapper(
        @Qualifier("ordersSqlSessionTemplate") SqlSessionTemplate template) {
    MapperFactoryBean<CustomerMapper> factoryBean =
            new MapperFactoryBean<>(CustomerMapper.class);
    factoryBean.setSqlSessionTemplate(template);
    return factoryBean;
}
```

```java
@Bean("reportCustomerMapper")
public MapperFactoryBean<CustomerMapper> reportCustomerMapper(
        @Qualifier("reportingSqlSessionTemplate") SqlSessionTemplate template) {
    MapperFactoryBean<CustomerMapper> factoryBean =
            new MapperFactoryBean<>(CustomerMapper.class);
    factoryBean.setSqlSessionTemplate(template);
    return factoryBean;
}
```

`MapperFactoryBean` belongs to `org.mybatis.spring.mapper`. Each factory must still hold the mapped statements for that interface. Services need qualifiers to pick the right bean:

```java
public CustomerService(
        @Qualifier("primaryCustomerMapper") CustomerMapper customerMapper) {
    this.customerMapper = customerMapper;
}
```

This is an intentional case, distinct from accidentally loading every mapper into both factories. Do not mutate a singleton mapper's data source or factory per request to switch sources; pick the right bean or design a dedicated routing mechanism if that is truly required.

## 12. Caches Are Not Shared Automatically Between Factories

Each factory has its own cache configuration and storage. Having the same namespace and the same XML in two factories does not mean they share an in-memory cache by default.

Consequences to remember:

- Local cache belongs to the corresponding factory's session.
- Invalidating second-level cache in factory A does not signal factory B.
- If two data sources actually point to the same dataset, writes on one side can cause the other side to read stale cached results.
- If reporting is synchronized from order data, pipeline latency is another source of stale data, separate from caching.

Distinguish correct wiring from data freshness requirements. A mapper may hit the exact right database and still read snapshots or reporting tables that have not yet been refreshed by design.

## 13. Verifying Configuration via Bean Relationships

An initial check can confirm templates use the right factories:

```java
assertSame(
        ordersSqlSessionFactory,
        ordersSqlSessionTemplate.getSqlSessionFactory());

assertSame(
        reportingSqlSessionFactory,
        reportingSqlSessionTemplate.getSqlSessionFactory());
```

With simple data sources as in the example:

```java
assertSame(
        ordersDataSource,
        ordersSqlSessionFactory.getConfiguration()
                .getEnvironment()
                .getDataSource());
```

Assertions come from JUnit Jupiter. If a data source uses proxy or routing wrappers, checks must match the actual resource chain rather than assuming the outermost object is reference-equal to every inner layer.

You can check statement scoping:

```java
assertTrue(ordersSqlSessionFactory.getConfiguration().hasStatement(
        "example.orders.mapper.OrderMapper.findStatus"));

assertFalse(ordersSqlSessionFactory.getConfiguration().hasStatement(
        "example.reporting.mapper.SalesReportMapper.totalForDay"));
```

In this article's separated design, the orders factory should not contain reporting statements. This negative assertion helps catch overly broad XML patterns or cross-loading configurations.

However, metadata checks alone do not prove mapper beans are wired properly. MyBatis can register an interface into a configuration during mapper initialization; if SQL is supplied via annotations and happens to work on both databases, miswiring might not surface at startup.

## 14. Integration Testing to Catch Misrouted Sources

Test against two genuinely distinct databases or test sources, not two bean names pointing to the same empty database.

An effective approach is preparing clearly distinguishable data:

1. The orders database has order 10 with status `CREATED`.
2. The reporting database has fixed sales data for a given day.
3. Call `OrderMapper` and `SalesReportMapper` through Spring.
4. Verify returned values match the intended sources.
5. Test write transactions on orders with a post-update error and an independent read after rollback.

If both sources share an identical schema, insert a test row with the same ID but different values in each source. If a mapper is bound to the wrong factory, the query still succeeds yet the returned test value exposes the wrong source.

Scenarios to include in the test matrix:

| Scenario | What to Verify |
|---|---|
| Both factories initialize | Each factory has its group's data source and statements |
| Mappers read data | Values come from the right source, not merely error-free queries |
| Mappers write data | Only the intended source is modified |
| Rollback in orders service | Orders transaction manager covers the matching mapper |
| Missing qualifier | Checks prevent hidden reliance on a default bean |
| Mappers with same simple name | Bean names are resolved intentionally |
| XML cross-loading | Negative check that out-of-group statements are absent unless allowed |
| Packaged artifact | Resources for both groups exist at the right classpath paths |

Do not point two bean names at a single in-memory data source and conclude multi-source configuration is right. That setup can hide the exact routing bugs tests are meant to catch.

## 15. Common Errors

| Symptom | Cause to Check |
|---|---|
| `NoUniqueBeanDefinitionException` | Missing qualifier or unclear default bean selection |
| `Invalid bound statement (not found)` | Mapper uses wrong factory or XML was not loaded into that factory |
| Table not found | SQL runs against wrong database/schema or migrations missed that source |
| Query succeeds, yet data is wrong | Two sources share schema and mapper is bound to wrong source |
| Only one source rolls back | Transaction manager governs only its own resource |
| Duplicate mapped statement | XML loaded twice into the same configuration |
| Duplicate mapper bean | Two scanners overlap or interfaces share default bean name |
| Alias works in one group, fails in the other | Alias/TypeHandler not configured on the other factory |
| Adding data sources exceeds DB connection limit | Failed to sum pool sizes across all pools and instances |

When diagnosing, trace the complete chain: mapper -> template -> factory -> data source -> actual database. Looking only at method names or package names does not prove SQL reaches the right database.

## 16. Principles for Maintainable Multi-Source Configuration

Name beans using a consistent convention per group; separate mapper scopes and XML paths right in the project layout; use qualifiers at every injection point with multiple candidates. In services, explicitly specify the transaction manager when transactions target a specific data source.

Each group should have tests verifying real data sources and rollbacks alongside bean startup checks. When adding a new factory, wire the entire chain explicitly rather than adding only a data source and leaning on existing defaults. This structure lets applications scale across multiple data sources while keeping MyBatis behavior clear and verifiable.
