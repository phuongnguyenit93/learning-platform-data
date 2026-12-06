# Distinguishing Core MyBatis, MyBatis-Spring, and Spring Boot Starter

In a Java application, MyBatis helps developers actively write SQL, pass parameters into statements, and map query results back to objects. When adding Spring or Spring Boot, that work is still performed by MyBatis. Integration libraries add ways to initialize components, expose Mappers to the application, and coordinate sessions with transactions.

Therefore, the three components should be distinguished by responsibility:

- **Core MyBatis** executes the SQL mapping mechanism and interacts with JDBC.
- **MyBatis-Spring** connects MyBatis with Spring's container and transaction mechanism.
- **MyBatis Spring Boot Starter** provides the integration dependency bundle and auto-configuration for using MyBatis in a Spring Boot application with less manual setup.

This lesson belongs to the orientation section of using MyBatis. The goal is to identify which components are needed, understand who manages `SqlSession`, and choose the right place for configuration before diving into Mappers, dynamic SQL, `resultMap`, TypeHandlers, caching, or batching.

## 1. Relationship Between the Three Components

The typical dependency relationship can be visualized as follows:

```text
Spring Boot application using MyBatis
    |
    +-- MyBatis Spring Boot Starter
            |
            +-- Auto-configures MyBatis from application beans and properties
            |
            +-- MyBatis-Spring
                    |
                    +-- Integrates Mappers, SqlSession, and transactions with Spring
                    |
                    +-- Core MyBatis
                            |
                            +-- SQL, parameters, resultMap, TypeHandler, Executor
                                    |
                                    +-- JDBC -> Database
```

The diagram describes layers of responsibility, not a requirement that every Java program must use all three components. A plain Java application can use core MyBatis directly. A Spring application without Boot can use MyBatis-Spring alongside core MyBatis.

| Criterion | Core MyBatis | MyBatis-Spring | MyBatis Spring Boot Starter |
| --- | --- | --- | --- |
| Main dependency coordinates | `org.mybatis:mybatis` | `org.mybatis:mybatis-spring` | `org.mybatis.spring.boot:mybatis-spring-boot-starter` |
| Primary responsibility | Load statements, bind parameters, map results, execute over JDBC | Create and expose MyBatis components as beans; participate in Spring transactions | Add integration dependencies and conditionally auto-configure in a Boot application |
| Representative components | `SqlSessionFactoryBuilder`, `SqlSessionFactory`, `SqlSession`, `Configuration` | `SqlSessionFactoryBean`, `SqlSessionTemplate`, `MapperFactoryBean`, `@MapperScan` | Auto-configuration and `mybatis.*` properties |
| Where SQL is defined | XML Mappers, annotations, or SQL providers | Continues using core MyBatis SQL | Continues using core MyBatis SQL |
| Common session management | Application opens, commits/rolls back, and closes sessions | Integration mechanism coordinates sessions with Spring | MyBatis-Spring mechanism configured by Boot |
| Spring dependency | Not required | Yes | Yes, in a Spring Boot environment |

The Starter does not introduce a separate SQL language. Nor is there any requirement to rewrite `resultMap` or TypeHandlers just because you switched from manual MyBatis-Spring configuration to the Starter.

### 1.1. Similar Names, Different Roles

`SqlSessionFactory` is an interface from core MyBatis. `SqlSessionFactoryBean` is a Spring integration component used to produce a `SqlSessionFactory`. The `Bean` suffix here relates to Spring's `FactoryBean` mechanism.

Similarly, `SqlSessionTemplate` belongs to MyBatis-Spring and implements the `SqlSession` interface. It coordinates obtaining, using, and releasing sessions according to the Spring context, rather than representing a single fixed database session lasting the entire application lifetime.

Injecting a Mapper interface into a service does not mean the Mapper is a developer-written implementation class either. MyBatis generates a proxy for the Mapper; the integration layer registers and provides that proxy through Spring.

## 2. What Is Core MyBatis Responsible For?

Core MyBatis handles tasks close to data access:

1. Reading configuration and registering Mappers.
2. Looking up the mapped statement corresponding to a Mapper call.
3. Producing SQL, including processing dynamic SQL elements if declared.
4. Binding parameters into JDBC statements via appropriate TypeHandlers.
5. Executing statements and mapping results to Java according to `resultType` or `resultMap`.
6. Providing caching mechanisms and execution styles, such as regular or batch execution.

For example, mapping the `product_name` column to the `name` property is the responsibility of MyBatis configuration. Obtaining a `DataSource` from Spring is an integration concern. Reading the `mybatis.mapper-locations` key in `application.yml` is the job of Boot integration.

In plain Java usage, the common lifecycle is:

```text
Read configuration
    -> build SqlSessionFactory
    -> open SqlSession for a unit of work
    -> obtain Mapper and execute SQL
    -> commit or roll back as needed
    -> close SqlSession
```

`SqlSessionFactory` is typically created once per data source configuration and reused. A regular `SqlSession`, such as `DefaultSqlSession`, must not be shared concurrently across multiple threads. A Mapper obtained directly from that session is also tied to the session's lifecycle.

## 3. Shared Example Set

To show configuration differences clearly, the three options below use the same model and SQL. The code snippets are illustrative examples meant to be placed in an appropriate project; choose only one application configuration option.

Assumptions:

- The application has the PostgreSQL JDBC driver on the classpath and a reachable database.
- Versions of Java, MyBatis, Spring, and Spring Boot (if used) are chosen to be compatible with one another in the build configuration.
- Connection values are provided via environment variables `DEMO_JDBC_URL`, `DEMO_JDBC_USER`, and `DEMO_JDBC_PASSWORD`.
- The schema and sample data have already been created before running data access operations.

The Starter does not replace the JDBC driver. The library coordinates in this lesson do not prescribe versions either: use a version set compatible with the project and its dependency management.

### 3.1. Data Table

```sql
CREATE TABLE product (
    id BIGINT PRIMARY KEY,
    product_name VARCHAR(200) NOT NULL,
    price NUMERIC(12, 2) NOT NULL
);

INSERT INTO product (id, product_name, price)
VALUES (1, 'Keyboard', 750000.00),
       (2, 'Mouse', 250000.00);
```

### 3.2. Java Object

```java
package com.example.catalog.model;

import java.math.BigDecimal;

public class Product {
    private Long id;
    private String name;
    private BigDecimal price;

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }

    public BigDecimal getPrice() {
        return price;
    }

    public void setPrice(BigDecimal price) {
        this.price = price;
    }
}
```

### 3.3. Mapper Interface

```java
package com.example.catalog.mapper;

import java.math.BigDecimal;
import org.apache.ibatis.annotations.Param;
import com.example.catalog.model.Product;

public interface ProductMapper {
    Product findById(@Param("id") long id);

    int updatePrice(
        @Param("id") long id,
        @Param("price") BigDecimal price
    );
}
```

`@Param` belongs to core MyBatis and names parameters for SQL. The example names them explicitly so it does not rely on compilation flags or Java parameter name inference.

### 3.4. XML Mapper

Place the resource at `src/main/resources/mappers/ProductMapper.xml`:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
    PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
    "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="com.example.catalog.mapper.ProductMapper">
    <resultMap id="productResult" type="com.example.catalog.model.Product">
        <id property="id" column="id" />
        <result property="name" column="product_name" />
        <result property="price" column="price" />
    </resultMap>

    <select id="findById" resultMap="productResult">
        SELECT id, product_name, price
        FROM product
        WHERE id = #{id}
    </select>

    <update id="updatePrice">
        UPDATE product
        SET price = #{price}
        WHERE id = #{id}
    </update>
</mapper>
```

`namespace` must match the fully qualified name of the interface; statement `id` must match the method name. For `updatePrice`, MyBatis returns the number of affected rows so business logic can verify the update outcome.

The `#{id}` and `#{price}` expressions are bound as JDBC parameters. They are not Spring syntax. `resultMap` also remains valid across all three configuration approaches.

## 4. Option A: Using Core MyBatis in Plain Java

The application needs core MyBatis and the JDBC driver. Spring is not required just to use Mappers or XML Mappers.

### 4.1. MyBatis Configuration

Place `mybatis-config.xml` in the resources directory:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE configuration
    PUBLIC "-//mybatis.org//DTD Config 3.0//EN"
    "https://mybatis.org/dtd/mybatis-3-config.dtd">
<configuration>
    <environments default="demo">
        <environment id="demo">
            <transactionManager type="JDBC" />
            <dataSource type="POOLED">
                <property name="driver" value="org.postgresql.Driver" />
                <property name="url" value="${jdbc.url}" />
                <property name="username" value="${jdbc.username}" />
                <property name="password" value="${jdbc.password}" />
            </dataSource>
        </environment>
    </environments>

    <mappers>
        <mapper resource="mappers/ProductMapper.xml" />
    </mappers>
</configuration>
```

`JDBC` and `POOLED` in the example are core MyBatis configuration components. The `${jdbc.*}` placeholders in the configuration file come from `Properties` when building the factory. This is configuration property substitution; do not confuse it with `${...}` interpolation inside SQL statements.

### 4.2. Opening a Session and Controlling Transactions

```java
package com.example.catalog;

import java.io.IOException;
import java.io.Reader;
import java.math.BigDecimal;
import java.util.Objects;
import java.util.Properties;
import org.apache.ibatis.io.Resources;
import org.apache.ibatis.session.SqlSession;
import org.apache.ibatis.session.SqlSessionFactory;
import org.apache.ibatis.session.SqlSessionFactoryBuilder;
import com.example.catalog.mapper.ProductMapper;

public class CoreDemo {
    public static void main(String[] args) throws IOException {
        Properties properties = new Properties();
        properties.setProperty("jdbc.url", requiredEnv("DEMO_JDBC_URL"));
        properties.setProperty("jdbc.username", requiredEnv("DEMO_JDBC_USER"));
        properties.setProperty("jdbc.password", requiredEnv("DEMO_JDBC_PASSWORD"));

        SqlSessionFactory factory;
        try (Reader reader = Resources.getResourceAsReader("mybatis-config.xml")) {
            factory = new SqlSessionFactoryBuilder().build(reader, properties);
        }

        try (SqlSession session = factory.openSession(false)) {
            ProductMapper mapper = session.getMapper(ProductMapper.class);
            try {
                int first = mapper.updatePrice(1L, new BigDecimal("700000.00"));
                int second = mapper.updatePrice(2L, new BigDecimal("230000.00"));
                if (first != 1 || second != 1) {
                    throw new IllegalStateException("Both products were not found");
                }
                session.commit();
            } catch (RuntimeException ex) {
                session.rollback();
                throw ex;
            }
        }
    }

    private static String requiredEnv(String name) {
        return Objects.requireNonNull(System.getenv(name), "Missing variable " + name);
    }
}
```

`openSession(false)` explicitly disables auto-commit on the session. Both updates are inside an application-managed unit of work: commit on success; roll back on error; `try`-with-resources closes the session.

Registering the Mapper resource in the configuration lets MyBatis load the statements and link them to the interface with the matching `namespace`. In a long-running application, the factory should be retained for shared reuse instead of rebuilt per request.

This approach suits plain Java programs or small data-processing tools where the application actively manages resources and transactions. As the program scales, that management responsibility must still be fulfilled completely.

## 5. Option B: Using MyBatis-Spring in a Spring Application

When an application already uses Spring, we typically want to inject `ProductMapper` into services and use `@Transactional` for business boundaries. MyBatis-Spring provides this bridge.

Besides core MyBatis and the JDBC driver, the following approach needs MyBatis-Spring along with Spring components for the container, JDBC, and transactions, such as `spring-context` and `spring-jdbc` with their associated dependencies. Spring Boot is not required to use them.

### 5.1. Added Components

- `SqlSessionFactoryBean` creates the factory from `DataSource`, Mapper XMLs, and related settings.
- `SqlSessionTemplate` coordinates MyBatis calls with sessions managed in the Spring context; it can be shared across threads by integration design.
- `@MapperScan` registers Mapper interfaces as beans for injection.
- Spring's transaction manager controls the transaction; MyBatis-Spring participates in that transaction rather than creating an independent boundary for every operation.

MyBatis-Spring also supports translating appropriate data access exceptions into Spring's `DataAccessException` hierarchy via exception translation. That does not remove the need to analyze the underlying JDBC or SQL root cause when handling errors.

### 5.2. Spring Configuration in Java

```java
package com.example.catalog.springplain;

import javax.sql.DataSource;
import org.apache.ibatis.session.SqlSessionFactory;
import org.mybatis.spring.SqlSessionFactoryBean;
import org.mybatis.spring.SqlSessionTemplate;
import org.mybatis.spring.annotation.MapperScan;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.ComponentScan;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.env.Environment;
import org.springframework.core.io.support.PathMatchingResourcePatternResolver;
import org.springframework.jdbc.datasource.DataSourceTransactionManager;
import org.springframework.jdbc.datasource.DriverManagerDataSource;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.annotation.EnableTransactionManagement;
import com.example.catalog.mapper.ProductMapper;

@Configuration
@EnableTransactionManagement
@ComponentScan("com.example.catalog.service")
@MapperScan(
    basePackageClasses = ProductMapper.class,
    sqlSessionTemplateRef = "sqlSessionTemplate"
)
public class PersistenceConfig {
    @Bean
    public DataSource dataSource(Environment environment) {
        DriverManagerDataSource dataSource = new DriverManagerDataSource();
        dataSource.setDriverClassName("org.postgresql.Driver");
        dataSource.setUrl(environment.getRequiredProperty("DEMO_JDBC_URL"));
        dataSource.setUsername(environment.getRequiredProperty("DEMO_JDBC_USER"));
        dataSource.setPassword(environment.getRequiredProperty("DEMO_JDBC_PASSWORD"));
        return dataSource;
    }

    @Bean
    public SqlSessionFactory sqlSessionFactory(DataSource dataSource) throws Exception {
        SqlSessionFactoryBean factoryBean = new SqlSessionFactoryBean();
        factoryBean.setDataSource(dataSource);
        factoryBean.setMapperLocations(
            new PathMatchingResourcePatternResolver()
                .getResources("classpath*:mappers/**/*.xml")
        );
        return factoryBean.getObject();
    }

    @Bean
    public SqlSessionTemplate sqlSessionTemplate(SqlSessionFactory factory) {
        return new SqlSessionTemplate(factory);
    }

    @Bean
    public PlatformTransactionManager transactionManager(DataSource dataSource) {
        return new DataSourceTransactionManager(dataSource);
    }
}
```

`DriverManagerDataSource` is used to keep the example short and easy to follow; it is not a connection pool. Applications needing pooling can supply an appropriate pooled `DataSource` without changing the Mapper interface or SQL.

The factory and transaction manager here use **the same `DataSource`**. This is a critical condition for them to coordinate within the same transaction. `SqlSessionFactoryBean` defaults to MyBatis-Spring's Spring-integrated transaction mechanism; do not copy the `<environments>` configuration using `JDBC` from the plain Java approach into this example.

### 5.3. Service with Transaction Boundaries

```java
package com.example.catalog.service;

import java.math.BigDecimal;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import com.example.catalog.mapper.ProductMapper;

@Service
public class PriceService {
    private final ProductMapper mapper;

    public PriceService(ProductMapper mapper) {
        this.mapper = mapper;
    }

    @Transactional
    public void changeTwoPrices(
        long firstId, BigDecimal firstPrice,
        long secondId, BigDecimal secondPrice
    ) {
        updateRequired(firstId, firstPrice);
        updateRequired(secondId, secondPrice);
    }

    private void updateRequired(long id, BigDecimal price) {
        if (mapper.updatePrice(id, price) != 1) {
            throw new IllegalStateException("Product not found: " + id);
        }
    }
}
```

Example invoking the service from the Spring container:

```java
try (var context = new org.springframework.context.annotation.AnnotationConfigApplicationContext(
        com.example.catalog.springplain.PersistenceConfig.class)) {
    var service = context.getBean(com.example.catalog.service.PriceService.class);
    service.changeTwoPrices(
        1L, new java.math.BigDecimal("700000.00"),
        2L, new java.math.BigDecimal("230000.00")
    );
}
```

The calling snippet uses `var`, so a Java version supporting this syntax is required. The service is retrieved from Spring so the call passes through the transaction proxy. If the second update throws `IllegalStateException`, the transaction rolls back the first change as well.

By default, `@Transactional` rolls back when a `RuntimeException` or `Error` exits the method through the transaction interceptor. Checked exceptions must be handled with appropriate rollback rules, such as `rollbackFor`, if business logic requires it. Catching and swallowing an exception can alter the expected outcome.

In the standard proxy model, calling a `@Transactional` method from another method within the same object does not go through the proxy automatically. Simply adding the annotation in source code is not enough to guarantee the transaction boundary is applied.

### 5.4. What Happens When Calling the Mapper?

```text
Caller
    -> Spring transaction proxy
    -> PriceService
    -> Injected Mapper
    -> SqlSessionTemplate
    -> SqlSession bound to current transaction
    -> MyBatis Executor
    -> JDBC Connection from DataSource
```

Inside a properly configured Spring transaction, MyBatis-Spring coordinates session and connection usage with the active transaction. When the transaction ends, the resource management mechanism performs commit/rollback and releases the corresponding resources.

Therefore, the service does not call `commit()`, `rollback()`, or `close()` on `SqlSessionTemplate`. Nor does it manually open another `SqlSession` just to execute SQL inside a business method already managed by Spring.

If a Mapper is invoked through this mechanism outside a Spring transaction, each call is managed and completed individually; do not assume two consecutive calls automatically form a shared business transaction. Under standard `SqlSessionTemplate` configuration, calls outside a transaction are committed after successful execution.

## 6. Option C: Using MyBatis Spring Boot Starter

The Starter fits when the application uses Spring Boot and wants to leverage Boot's auto-configuration. Instead of manually writing the entire `PersistenceConfig` from the previous section, the application declares the Starter, supplies the data source, and specifies the Mapper scope to use.

With suitable Boot configuration, the Starter can:

- Use the `DataSource` present in the Spring context.
- Create `SqlSessionFactory` if the application has not supplied its own factory and configuration conditions are met.
- Create `SqlSessionTemplate` when appropriate alongside existing beans.
- Apply `mybatis.*` properties and support Mapper registration.

Boot and the associated JDBC/transaction components provide data source and transaction manager auto-configuration when conditions are met. You should not attribute every Spring Boot feature solely to the MyBatis Starter.

### 6.1. Dependencies and Configuration

The main integration dependency is:

```text
org.mybatis.spring.boot:mybatis-spring-boot-starter
```

The project also needs the PostgreSQL JDBC driver. The Starter version must align with the project's Spring Boot line; do not infer compatibility merely because two library version numbers look similar. Likewise, do not manually add different versions of MyBatis-Spring or core MyBatis from the chosen dependency set without a valid reason and compatibility verification.

Example `application.yml`:

```yaml
spring:
  datasource:
    url: ${DEMO_JDBC_URL}
    username: ${DEMO_JDBC_USER}
    password: ${DEMO_JDBC_PASSWORD}

mybatis:
  mapper-locations: classpath*:mappers/**/*.xml
```

The keys have distinct roles:

| Key | Role |
| --- | --- |
| `spring.datasource.*` | Supplies information to configure `DataSource` in the Boot application |
| `mybatis.mapper-locations` | Specifies locations of XML resources containing MyBatis statements and mappings |

In this example, there is no need to redeclare `mybatis-config.xml` from the plain Java option. `DataSource` is managed by Spring; Mapper XMLs remain separate resources loaded into the factory.

If you need XML-based MyBatis configuration in Boot, you can use `mybatis.config-location` with a configuration file suited to a Spring environment. Distinguish this global configuration file from Mapper files pointed to by `mybatis.mapper-locations`. Do not use the plain Java `<environments>` configuration to create another data source outside Spring's management.

### 6.2. Declaring Mapper Scope Explicitly

```java
package com.example.catalog;

import org.mybatis.spring.annotation.MapperScan;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import com.example.catalog.mapper.ProductMapper;

@SpringBootApplication
@MapperScan(basePackageClasses = ProductMapper.class)
public class CatalogApplication {
    public static void main(String[] args) {
        SpringApplication.run(CatalogApplication.class, args);
    }
}
```

In the Boot option, use this startup class together with `PriceService` and the shared Mappers; do not include `PersistenceConfig` from the manual Spring option in the same application. Keeping both configurations may cause manually declared beans to override or disable parts of auto-configuration, so the example would no longer illustrate minimal Starter usage.

`@MapperScan` specifies `ProductMapper`'s package to locate interfaces to register. When using the Starter's default scanning mechanism, another approach is marking interfaces with `org.apache.ibatis.annotations.Mapper` within the package scope scanned by Boot. Example:

```java
@org.apache.ibatis.annotations.Mapper
public interface ProductMapper {
    // Application Mapper methods.
}
```

These are two registration approaches to choose from while understanding scan scope, not a requirement to place both annotations. In the complete example in this lesson, `@MapperScan` already registers the interface so `@Mapper` is unnecessary.

Keep two tasks separate:

- **Scanning Mapper interfaces** to provide beans for dependency injection.
- **Loading Mapper XMLs** to provide statements and `resultMap`s for those interfaces.

A scanned interface can still lack SQL statements if the XML resource has not been loaded. Conversely, an XML file on the classpath does not guarantee the application has a Mapper bean to inject in all configurations.

### 6.3. Conditional Auto-Configuration

Auto-configuration operates based on the environment and existing beans. Therefore, note:

- A suitable `DataSource` must exist as the foundation for automatic factory creation. When multiple `DataSource`s exist, specify a primary source or explicitly configure the corresponding factories and Mapper groups.
- When the application supplies its own `SqlSessionFactory` or `SqlSessionTemplate`, some default beans will not be created. Do not assume all `mybatis.*` properties automatically apply to a factory built entirely manually by the application.
- With multiple databases, pair each source's `DataSource`, factory/template, transaction manager, and Mapper scope accurately. A Starter does not infer business boundaries between data sources on its own.

The Starter reduces initial setup boilerplate. Decisions regarding SQL, mapping models, and business transactions still belong to the application's configuration and code.

## 7. Comparing Session and Transaction Lifecycles

| Scenario | Where does the session come from? | Who decides transaction completion? | Correct usage |
| --- | --- | --- | --- |
| Plain Java using `openSession(false)` | Application opens directly from factory | Application code calls commit/rollback | Close session after unit of work; do not share sessions across threads |
| Spring using Mapper inside `@Transactional` | MyBatis-Spring coordinates with transaction context | Spring transaction manager per configured boundaries | Inject Mapper; call service through Spring's transaction mechanism |
| Spring using Mapper outside a transaction | Integration mechanism manages per call | `SqlSessionTemplate` completes non-transactional calls per its mechanism | Do not expect multiple calls to automatically share atomicity |
| Boot Starter inside `@Transactional` | Still the MyBatis-Spring mechanism | Still Spring's transaction manager | Understand beans and auto-configuration conditions; declare business boundaries |

`SqlSessionTemplate` being shareable does not mean every call uses a single `SqlSession` or a single JDBC connection. The template's safety comes from how it coordinates sessions, not from turning `DefaultSqlSession` into an object that can be arbitrarily shared.

Lifecycle differences also affect advanced topics. For instance, MyBatis's first-level cache is bound to `SqlSession`; you cannot look at a shared Mapper bean and conclude that calls outside a transaction share the same session cache. Batching and caching remain core features, yet actual behavior still depends on how sessions and transactions are structured.

## 8. Common Confusions

### 8.1. "With the Starter, You Don't Need to Write SQL"

The Starter does not generate business queries like a repository system that infers queries from method names. With MyBatis within this lesson's scope, the application still declares statements via XML, annotations, or SQL providers. If `ProductMapper.updatePrice` lacks a corresponding statement, adding the Starter will not fix that error.

### 8.2. "Having `@Mapper` Gives You Transactions Automatically"

`@Mapper` is a marker for identifying interfaces under the matching registration mechanism. It does not open a business transaction. Two updates that must succeed or fail together must sit inside properly configured transaction boundaries.

### 8.3. "XML Mapper Is Database Connection Configuration"

An XML Mapper holds statements and mappings. In plain Java, environment configuration can live in `mybatis-config.xml`. In Spring/Boot, `DataSource` is usually managed by Spring. Do not mix up roles just because they are all configuration files.

### 8.4. "Adding `@Transactional` Anywhere Works"

The annotation requires active transaction management, a managed bean, and calls routed through the proper transaction-applying proxy path. Manually calling `new PriceService(...)`, opening a separate session, or making self-invocations within the same object can cause operations to run outside the intended boundary.

### 8.5. "The Starter Auto-Creates Tables and Optimizes Queries"

The Starter does not infer schemas from `Product`, create indexes from queries, or eliminate N+1. Creating schemas requires separate initialization or migration mechanisms. SQL optimization still requires measurement, reviewing execution plans, and testing with appropriate data.

## 9. Diagnosing by Responsibility Layer

When the application fails, identify which layer the issue belongs to before swapping libraries or adding configuration.

| Symptom | Layer to check first | Specific items to verify |
| --- | --- | --- |
| Cannot inject `ProductMapper` | Bean registration via Spring/MyBatis-Spring | Scan packages, `@MapperScan`, marker annotations, loaded configuration |
| `Invalid bound statement (not found)` | Core MyBatis statement registration | Is the Mapper XML loaded; do `namespace` and `id` match the interface/method? |
| Cannot create `DataSource` or cannot connect | JDBC/Spring Boot and database config | Driver, URL, environment variables, connection permissions, server status |
| Missing or wrong mapped properties | Core MyBatis configuration | Column names, `resultMap`, Java types, TypeHandlers, and actual values |
| First update did not roll back when second failed | Transaction integration | Is the service called through a proxy; same `DataSource`; any swallowed exceptions? |
| Property declared but factory ignores it | How the factory is created in Boot | Is the factory auto-configured or manually declared; are properties applied to it? |

Example to verify transactions with the dataset above: call `changeTwoPrices(1L, ..., 999L, ...)` when product `999` does not exist. With Spring transaction boundaries properly applied, the update for product `1` must roll back when the service throws `IllegalStateException`. Verify the persisted value using an independent read operation after the transaction finishes; merely seeing the annotation or seeing no startup errors does not prove rollback behavior.

## 10. Choosing Components Based on Application Environment

| Environment | Suitable approach | Responsibilities to grasp |
| --- | --- | --- |
| Plain Java, CLI, or JDBC/MyBatis learning examples | Start with core MyBatis | Create factory, manage sessions, commit/rollback, and close resources |
| Spring application without Boot | Core MyBatis combined with MyBatis-Spring | Declare beans, Mapper scanning, `DataSource`, and transaction manager |
| Spring Boot application | Starter compatible with the project's Boot version | Configure properties, Mapper scope, transaction boundaries, and auto-config conditions |
| Spring/Boot with multiple data sources or custom needs | Use Spring integration and explicitly declare components needing control | Pair Mappers with each source's factory/template and transaction manager |

When migrating from manual Spring configuration to the Starter, the part usually simplified is bean-creation boilerplate. SQL statements, Mapper interfaces, and `resultMap`s can continue to be used if the mapping contract stays unchanged. Resource loading, data sources, and transaction behavior must be re-verified after changing configuration.

The three responsibilities to remember are: **core MyBatis handles SQL and mapping; MyBatis-Spring coordinates with Spring; the Starter prepares and auto-configures integration in Spring Boot.** Grasping these boundaries helps pinpoint where to configure, avoid mismanaging sessions, and diagnose data access errors systematically.
