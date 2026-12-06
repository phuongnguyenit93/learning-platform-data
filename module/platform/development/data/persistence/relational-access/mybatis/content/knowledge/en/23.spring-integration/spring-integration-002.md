# Creating SqlSessionFactoryBean from a DataSource

In a Spring application, a `DataSource` provides JDBC connections, while MyBatis requires a `SqlSessionFactory` to create sessions and execute mapped statements. `SqlSessionFactoryBean` is the MyBatis-Spring component used to build that factory from a `DataSource` along with mapper configurations, aliases, TypeHandlers, and MyBatis settings.

This article walks from a Spring-managed `DataSource` to a configuration that can inject mappers into services and participate in Spring transactions. The focus is on bean relationships, proper resource loading, and common mistakes when configuring the factory manually.

## 1. Components and Responsibilities

```text
Spring-managed DataSource
            |
            v
SqlSessionFactoryBean
    + MyBatis settings
    + mapper XML
    + type aliases / TypeHandlers if any
            |
            v
SqlSessionFactory
            |
            v
SqlSessionTemplate
            |
            v
Mapper proxy -> Service

The transaction manager uses the same DataSource
to manage JDBC transactions in which MyBatis participates.
```

| Component | Role |
|---|---|
| `DataSource` | Provides database connections; may be a connection pool |
| `SqlSessionFactoryBean` | Builds and provides the `SqlSessionFactory` object in Spring |
| `SqlSessionFactory` | Holds MyBatis configuration and session-creation infrastructure |
| `SqlSessionTemplate` | Coordinates session access consistent with Spring integration and the active transaction |
| Mapper proxy | Exposes the Java interface mapped to mapped statements |
| Transaction manager | Controls commit, rollback, and JDBC connections within a Spring transaction |

`SqlSessionFactoryBean` is not a session for running queries. Its name ends with `Bean` because it implements Spring's `FactoryBean` contract: the declared bean is the factory bean, whereas the normal object retrieved by that bean name is the produced `SqlSessionFactory`.

## 2. Prerequisites Before Configuration

The application needs dependencies compatible with the Java and Spring versions in use:

- MyBatis: `org.mybatis:mybatis`.
- Spring integration: `org.mybatis:mybatis-spring`.
- Spring context, JDBC, and transaction modules.
- The database JDBC driver.
- A connection pool library if the `DataSource` uses pooling, such as HikariCP.

Do not copy an arbitrary set of version numbers and mix them into an existing project. Use a BOM, dependency management, or the version set already chosen by the project to keep MyBatis-Spring, Spring, and Java compatible.

The examples below use Java configuration. The MyBatis setup itself does not require Spring Boot. If using Boot with auto-configuration already active, clearly determine which beans are auto-created and which are explicitly declared by the application, avoiding two configurations competing for ownership of a single factory.

## 3. Preparing a Spring-Managed DataSource

If the application already has a `DataSource`, reuse that bean. Do not create an extra pool merely to configure MyBatis.

Standalone example for a standard Spring application using HikariCP:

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

    @Bean(destroyMethod = "close")
    public HikariDataSource dataSource(Environment environment) {
        HikariDataSource dataSource = new HikariDataSource();
        dataSource.setJdbcUrl(
                environment.getRequiredProperty("app.jdbc.url"));
        dataSource.setUsername(
                environment.getRequiredProperty("app.jdbc.username"));
        dataSource.setPassword(
                environment.getRequiredProperty("app.jdbc.password"));
        dataSource.setMaximumPoolSize(
                environment.getProperty("app.jdbc.max-pool-size", Integer.class, 10));
        return dataSource;
    }
}
```

The resource `src/main/resources/jdbc.properties` can declare:

```properties
app.jdbc.url=jdbc:postgresql://localhost:5432/java_learning
app.jdbc.username=java_learning
app.jdbc.password=${APP_DB_PASSWORD}
app.jdbc.max-pool-size=10
```

This example requires the `APP_DB_PASSWORD` environment variable to be supplied at runtime. Never put real passwords in source code. The corresponding JDBC driver must be on the classpath; the URL above uses PostgreSQL as an example.

The pool size of 10 is illustrative only. Pool sizing must fit the application's concurrency level and the database's connection limits.

In plain Spring, a file named `application.properties` is not automatically loaded just by having that name. The example uses `@PropertySource` to make the configuration source explicit. With Spring Boot, property loading and data source creation are usually handled by Boot infrastructure, so there is no need to copy the class above verbatim if Boot already manages the data source.

## 4. Declaring SqlSessionFactoryBean

Below is the central configuration:

```java
package example.config;

import java.io.IOException;
import javax.sql.DataSource;

import org.apache.ibatis.session.SqlSessionFactory;
import org.mybatis.spring.SqlSessionFactoryBean;
import org.mybatis.spring.SqlSessionTemplate;
import org.mybatis.spring.annotation.MapperScan;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.Resource;
import org.springframework.core.io.support.PathMatchingResourcePatternResolver;
import org.springframework.jdbc.datasource.DataSourceTransactionManager;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.annotation.EnableTransactionManagement;

@Configuration
@EnableTransactionManagement
@MapperScan(
        basePackages = "example.persistence.mapper",
        sqlSessionTemplateRef = "sqlSessionTemplate")
public class MyBatisConfig {

    @Bean
    public SqlSessionFactoryBean sqlSessionFactory(DataSource dataSource)
            throws IOException {
        SqlSessionFactoryBean factoryBean = new SqlSessionFactoryBean();
        factoryBean.setDataSource(dataSource);

        org.apache.ibatis.session.Configuration myBatisConfiguration =
                new org.apache.ibatis.session.Configuration();
        myBatisConfiguration.setMapUnderscoreToCamelCase(true);
        factoryBean.setConfiguration(myBatisConfiguration);

        factoryBean.setTypeAliasesPackage("example.persistence.model");

        Resource[] mapperResources =
                new PathMatchingResourcePatternResolver()
                        .getResources("classpath*:mybatis/mapper/**/*.xml");

        if (mapperResources.length == 0) {
            throw new IllegalStateException(
                    "No mapper XML files found under mybatis/mapper");
        }

        factoryBean.setMapperLocations(mapperResources);
        return factoryBean;
    }

    @Bean
    public SqlSessionTemplate sqlSessionTemplate(
            SqlSessionFactory sqlSessionFactory) {
        return new SqlSessionTemplate(sqlSessionFactory);
    }

    @Bean
    public PlatformTransactionManager transactionManager(
            DataSource dataSource) {
        return new DataSourceTransactionManager(dataSource);
    }
}
```

This example assumes the application uses XML mappers, so it proactively fails if no resources are found. For an application that exclusively uses annotation-based mappers, that check is inappropriate and configuring `mapperLocations` as above is unnecessary.

### 4.1. Why Use the Fully Qualified Name for MyBatis's Configuration?

Spring has the annotation `org.springframework.context.annotation.Configuration`, while MyBatis has the class `org.apache.ibatis.session.Configuration`. Because the two types share the same simple name, it is easy to import the wrong one.

In the example, Spring's annotation is imported, while MyBatis's class is written with its fully qualified name. That makes it clear that the object holding MyBatis settings is being instantiated.

### 4.2. How Does Spring Initialize the Factory?

The `@Bean` method returns `SqlSessionFactoryBean`. Spring manages this bean's lifecycle, processes the assigned properties, and invokes the required initialization steps. The factory bean builds `SqlSessionFactory` from the configuration and data source.

At normal dependency injection points:

```java
public SqlSessionTemplate sqlSessionTemplate(
        SqlSessionFactory sqlSessionFactory) {
    return new SqlSessionTemplate(sqlSessionFactory);
}
```

Spring supplies the produced `SqlSessionFactory`, not the `SqlSessionFactoryBean` instance itself.

You can visualize retrieving the bean by name:

```java
SqlSessionFactory factory =
        context.getBean("sqlSessionFactory", SqlSessionFactory.class);

SqlSessionFactoryBean factoryBean =
        context.getBean("&sqlSessionFactory", SqlSessionFactoryBean.class);
```

The `&` prefix is Spring's syntax to obtain the factory bean itself. In business code, direct access to the factory bean is rarely needed.

### 4.3. The Factory Is Reusable Infrastructure

Normally, you create one factory per MyBatis configuration bound to its corresponding data source and let Spring retain that bean. Do not recreate `SqlSessionFactoryBean` on every request or every mapper call.

Each factory build must load configuration, parse mappers, and initialize related components. Placing that work in the request handling path is both expensive and makes resource lifecycles difficult to manage.

## 5. Loading Mapper XML Correctly

Example resource layout:

```text
src/main/java/
  example/persistence/mapper/CustomerMapper.java
  example/persistence/model/Customer.java

src/main/resources/
  jdbc.properties
  mybatis/mapper/customer/CustomerMapper.xml
```

`setMapperLocations` accepts Spring `Resource` instances. Classpath-prefixed paths allow the configuration to work when the application is packaged, rather than depending on source directories on a development machine.

```java
resolver.getResources("classpath*:mybatis/mapper/**/*.xml");
```

`classpath*:` can locate matching resources across multiple classpath roots, which is useful when mappers live in multiple modules or dependency JARs. However, an overly broad pattern can also accidentally load or duplicate mappers from another module.

`@MapperScan` and `mapperLocations` solve two distinct tasks:

| Configuration | Purpose |
|---|---|
| `@MapperScan` | Finds interfaces to register mapper proxies as Spring beans |
| `setMapperLocations` | Loads mapped statement definitions from mapper XML files |

Scanning an interface does not prove all XML statements have been loaded. Conversely, loading XML does not automatically guarantee the application has registered mapper proxies for injection into services as intended.

Avoid specifying the same XML inside `<mappers>` of a MyBatis configuration file while also loading it through multiple other resource paths. Choose a clear registration approach and verify that the expected mapped statements have been created.

## 6. Mapper and Result Mapping Example

### 6.1. Result Bean

```java
package example.persistence.model;

public class Customer {
    private long id;
    private String displayName;

    public long getId() {
        return id;
    }

    public void setId(long id) {
        this.id = id;
    }

    public String getDisplayName() {
        return displayName;
    }

    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }
}
```

### 6.2. Mapper Interface

```java
package example.persistence.mapper;

import example.persistence.model.Customer;
import org.apache.ibatis.annotations.Param;

public interface CustomerMapper {
    Customer findById(@Param("id") long id);

    int rename(@Param("id") long id,
               @Param("displayName") String displayName);
}
```

### 6.3. Mapper XML

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.persistence.mapper.CustomerMapper">
    <select id="findById" resultType="Customer">
        SELECT id, display_name
        FROM customer_account
        WHERE id = #{id}
    </select>

    <update id="rename">
        UPDATE customer_account
        SET display_name = #{displayName}
        WHERE id = #{id}
    </update>
</mapper>
```

The links that must match:

- The namespace is the fully qualified name of the `CustomerMapper` interface.
- Statement IDs match the method names.
- `@Param` provides the parameter names used in XML.
- `Customer` is registered as an alias via `setTypeAliasesPackage`.
- `mapUnderscoreToCamelCase=true` enables mapping `display_name` to `displayName` in this simple example.

For complex mappings, declare a `resultMap` rather than expecting automatic rules to resolve every naming difference or object relationship.

The illustrative table can be prepared by the project's migration tool:

```sql
CREATE TABLE customer_account (
    id BIGINT PRIMARY KEY,
    display_name VARCHAR(120) NOT NULL
);
```

Creating `SqlSessionFactoryBean` does not automatically run migrations or create tables. The schema must be prepared according to the application's deployment and testing lifecycle.

## 7. Letting MyBatis Participate in Spring Transactions

Both key beans must use the same corresponding data source:

```java
factoryBean.setDataSource(dataSource);
```

```java
return new DataSourceTransactionManager(dataSource);
```

If the transaction manager manages one data source while the factory uses another, `@Transactional` may fail to cover mapper operations as expected. When a data source uses proxy or routing wrappers, configure the entire resource access chain consistently, not merely by comparing connection URLs.

MyBatis-Spring uses Spring-compatible transaction infrastructure; normally you do not need to manually replace the transaction factory with `JdbcTransactionFactory` in this configuration. Bringing standalone MyBatis transaction configuration into a Spring application without understanding its role can break transaction participation.

Sample service:

```java
package example.application;

import example.persistence.mapper.CustomerMapper;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class CustomerService {
    private final CustomerMapper customerMapper;

    public CustomerService(CustomerMapper customerMapper) {
        this.customerMapper = customerMapper;
    }

    @Transactional
    public void rename(long id, String displayName) {
        int affectedRows = customerMapper.rename(id, displayName);
        if (affectedRows != 1) {
            throw new IllegalStateException(
                    "Did not update exactly one customer");
        }
    }
}
```

The service must be registered in Spring via component scan or bean declaration. The transactional method must be invoked through Spring's proxy mechanism for configured transaction behavior to apply; ordinary internal calls within the same object do not go through the proxy automatically.

Under default rules, runtime exceptions such as `IllegalStateException` trigger a transaction rollback. If business logic uses checked exceptions and requires rollback for those cases, configure the corresponding rollback rules rather than assuming all exception types behave the same way.

Do not manually call `commit()`, `rollback()`, or `close()` on `SqlSessionTemplate` or on sessions managed by Spring integration. Spring's infrastructure is responsible for completing transactions and releasing resources.

## 8. Using Java Configuration or an XML File

The main example creates MyBatis configuration in Java:

```java
org.apache.ibatis.session.Configuration configuration =
        new org.apache.ibatis.session.Configuration();
configuration.setMapUnderscoreToCamelCase(true);
factoryBean.setConfiguration(configuration);
```

If the project already has a `mybatis-config.xml` file, you can replace that snippet with:

```java
factoryBean.setConfigLocation(
        new ClassPathResource("mybatis/mybatis-config.xml"));
```

Corresponding import:

```java
import org.springframework.core.io.ClassPathResource;
```

Minimal configuration file:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE configuration
  PUBLIC "-//mybatis.org//DTD Config 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-config.dtd">
<configuration>
    <settings>
        <setting name="mapUnderscoreToCamelCase" value="true"/>
    </settings>
</configuration>
```

Do not configure both `setConfiguration` and `setConfigLocation` at the same time as two competing configuration sources. Choose one as the primary source of settings and set the other integration components explicitly on the factory bean.

In this integration, the data source is passed from Spring into `SqlSessionFactoryBean`. Do not keep an `<environments>` block with a separate data source inside the XML expecting it to override the Spring-provided data source. Let the XML focus on MyBatis settings and let Spring manage connections and transactions.

## 9. Declaring a Bean That Directly Returns SqlSessionFactory

Another Java configuration style uses `SqlSessionFactoryBean` as a local builder and returns its produced object:

```java
@Bean
public SqlSessionFactory sqlSessionFactory(DataSource dataSource)
        throws Exception {
    SqlSessionFactoryBean factoryBean = new SqlSessionFactoryBean();
    factoryBean.setDataSource(dataSource);
    factoryBean.setMapperLocations(
            new PathMatchingResourcePatternResolver()
                    .getResources("classpath*:mybatis/mapper/**/*.xml"));
    return factoryBean.getObject();
}
```

`getObject()` initializes the product if needed. This snippet illustrates an alternative; do not add it alongside the main configuration, as that would create two bean methods serving the same purpose.

The two styles differ in which bean is registered:

| Declaration Style | Bean Directly Managed by Spring |
|---|---|
| Returning `SqlSessionFactoryBean` | The factory bean itself, and its product per the `FactoryBean` contract |
| Returning `SqlSessionFactory` via `getObject()` | The returned product; the local factory bean does not become a separate bean |

If you need full Spring lifecycle behavior tied to `SqlSessionFactoryBean` itself, let Spring manage it as in the main configuration. In either approach, you still need to load all settings and mappers required by the project; the shortened snippet does not replace the full configuration above.

## 10. Extending with Aliases, TypeHandlers, and Plugins

The factory bean is where MyBatis components are assembled before the factory is used. For example:

```java
factoryBean.setTypeAliasesPackage("example.persistence.model");
factoryBean.setTypeHandlersPackage("example.persistence.typehandler");
```

Or pass Spring-created TypeHandlers and interceptors when constructor injection or custom configuration is needed:

```java
factoryBean.setTypeHandlers(customTypeHandler);
factoryBean.setPlugins(sqlInterceptor);
```

`customTypeHandler` must implement the `TypeHandler` contract, and `sqlInterceptor` must be an `org.apache.ibatis.plugin.Interceptor`. Not every class named "interceptor" in Spring is a MyBatis plugin.

Avoid registering the same component multiple times through both package scanning and explicit declaration if doing so causes overrides or hard-to-trace behavior. With type aliases, also avoid having two classes in different packages share the same alias within the scanned scope.

Customizations must be applied before the factory finishes building. Do not turn business code into a place that mutates factory configuration while multiple requests are using it.

## 11. Multiple DataSources and Multiple Factories

When multiple data sources exist, a parameter typed only as `DataSource` may not be enough for Spring to pick the right bean. Use bean names and `@Qualifier`, and bind mapper scanning to the matching template or factory.

Abbreviated example for one group:

```java
@Bean("reportSqlSessionFactory")
public SqlSessionFactoryBean reportSqlSessionFactory(
        @Qualifier("reportDataSource") DataSource dataSource) {
    SqlSessionFactoryBean factoryBean = new SqlSessionFactoryBean();
    factoryBean.setDataSource(dataSource);
    return factoryBean;
}
```

```java
@Bean("reportSqlSessionTemplate")
public SqlSessionTemplate reportSqlSessionTemplate(
        @Qualifier("reportSqlSessionFactory") SqlSessionFactory factory) {
    return new SqlSessionTemplate(factory);
}
```

The corresponding mapper group is scanned with its own configuration:

```java
@MapperScan(
        basePackages = "example.report.mapper",
        sqlSessionTemplateRef = "reportSqlSessionTemplate")
```

In practice, each group still needs mapper XML, settings, and a transaction manager matching its own data source. `@Transactional` must also select the right transaction manager when multiple transaction manager beans exist.

Do not treat a single `DataSourceTransactionManager` as an automatic atomic commit mechanism across multiple independent data sources. Multi-resource transactions are a separate problem that requires dedicated design.

## 12. Verifying That the Configuration Works

Startup verification should confirm more than just successful bean creation:

1. The context creates the data source and factory.
2. The factory has loaded the statements required by mappers.
3. Mapper proxies are registered properly.
4. Real queries map columns to properties accurately.
5. A write operation participates properly in a Spring transaction.

Example metadata check in a Spring/JUnit 5 test:

```java
@SpringJUnitConfig(classes = {
        DataSourceConfig.class,
        MyBatisConfig.class
})
class MyBatisConfigurationTest {
    @Autowired
    private DataSource dataSource;

    @Autowired
    private SqlSessionFactory sqlSessionFactory;

    @Autowired
    private CustomerMapper customerMapper;

    @Test
    void factoryUsesConfiguredDataSourceAndMapper() {
        assertSame(
                dataSource,
                sqlSessionFactory.getConfiguration()
                        .getEnvironment()
                        .getDataSource());

        assertTrue(sqlSessionFactory.getConfiguration().hasStatement(
                "example.persistence.mapper.CustomerMapper.findById"));

        assertNotNull(customerMapper);
    }
}
```

The annotations use `org.springframework.test.context.junit.jupiter.SpringJUnitConfig`, `org.springframework.beans.factory.annotation.Autowired`, and JUnit Jupiter. Comparing data source references directly fits the simple configuration in this article; when a proxy data source is involved, verify the resource relationship according to the actual integration setup.

Metadata tests do not prove SQL compatibility with the schema or correct transaction behavior. You should have integration tests against a representative database: prepare a customer, call the mapper to check `displayName`, then call the service through Spring and raise an exception after a write to verify rollback via an independent read.

## 13. Common Errors

| Symptom | Cause to Check |
|---|---|
| `DataSource` bean not found | Data source configuration not loaded or missing corresponding auto-configuration |
| Multiple matching `DataSource` beans | Missing qualifier or unclear default bean selection |
| Mapper bean not found | Wrong package in `@MapperScan` or configuration class not loaded |
| `Invalid bound statement (not found)` | XML not loaded, wrong namespace/ID, or mapper bound to a different factory |
| Type alias not found | Alias package not scanned, wrong alias name, or model not on classpath |
| Statement already exists | Mapper loaded twice or duplicate namespace/ID definition |
| Result property unexpectedly `null` | Column and property names do not match, missing resultMap, or mapping settings |
| `@Transactional` does not roll back as expected | Wrong transaction manager/data source, non-proxy call, or mismatched exception rules |
| Works in IDE but fails when packaged | XML resources missing from packaged artifact or incorrect classpath pattern |
| Cannot connect to database | Wrong URL, credentials, driver, network, or permissions; not every error is caused by the factory |

When an error occurs during bean creation, read the deepest root cause in the exception chain. An XML error can be wrapped externally as a failure to create `sqlSessionFactory`; renaming the bean will not fix the underlying XML error.

## 14. Principles to Apply

- Reuse the Spring-managed `DataSource` and attach a matching transaction manager.
- Build the factory at startup, not per request.
- Keep interface scanning and XML loading conceptually separate.
- Keep namespaces, statement IDs, aliases, and parameters consistent.
- Choose a clear source of MyBatis configuration, either Java or an XML file.
- Inject mappers or `SqlSessionTemplate` into data-access code, letting Spring manage transactions and resources.
- Test metadata, real queries, and rollback behavior to verify the entire integration path.

When `DataSource`, factory, template, and transaction manager are wired properly, business code can focus on mappers and SQL. `SqlSessionFactoryBean` is the bridge that builds that configuration once so MyBatis operations run inside Spring's managed lifecycle.
