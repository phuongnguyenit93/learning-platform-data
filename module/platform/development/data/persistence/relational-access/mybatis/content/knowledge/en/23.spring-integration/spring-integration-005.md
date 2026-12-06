# Explicit Registration with MapperFactoryBean

`MapperFactoryBean` is a MyBatis-Spring component used to explicitly register a mapper interface as a Spring bean. Instead of scanning an entire package, the application specifies which interface needs a proxy and which `SqlSessionFactory` or `SqlSessionTemplate` that proxy uses.

This approach fits when the number of mappers is small, when you want strict control over the mapper list, when maintaining XML configuration, or when you have multiple data sources and want to show each mapper's link to data access infrastructure. After registration, services still inject the mapper interface as usual; there is no need to write a class implementing the SQL methods manually.

## 1. What Object Does MapperFactoryBean Produce?

Suppose you have an interface:

```java
public interface CustomerMapper {
    String findDisplayNameById(long id);
}
```

You cannot write `new CustomerMapper()` because this is an interface. MyBatis creates a proxy to translate method calls into mapped statement calls. `MapperFactoryBean` brings that proxy into Spring's bean management lifecycle.

```text
MapperFactoryBean<CustomerMapper>
            |
            | creates/provides product
            v
Proxy implementing CustomerMapper
            |
            v
SqlSessionTemplate
            |
            v
SqlSessionFactory -> DataSource -> Database
```

Three easily confused concepts:

| Component | Product or Role |
|---|---|
| `SqlSessionFactoryBean` | Builds `SqlSessionFactory` |
| `MapperFactoryBean<T>` | Provides a proxy implementing mapper interface `T` |
| `SqlSessionTemplate` | Executes session operations aligned with Spring integration |

`MapperFactoryBean` does not create a data source, create tables, or infer SQL from method names. SQL must be declared via mapper XML or corresponding MyBatis annotations.

## 2. When to Choose Explicit Registration?

| Situation | Benefit |
|---|---|
| Only a few mappers | The list of data-access beans is immediately visible |
| A module allows only a specific set of mappers | Avoids accidentally registering other interfaces in the package |
| Multiple data sources/factories | Directly shows which template a mapper uses |
| Spring XML configuration project | No need to change the entire configuration style just to add a mapper |
| Testing a slice of the persistence layer | Selects only the exact mappers to bring into the context |

When there are hundreds of mappers following the same wiring rule, `@MapperScan` usually reduces repetitive configuration. Both approaches rely on the same mapper proxy creation infrastructure; the main difference is how registered interfaces are declared.

Do not register an interface explicitly while simultaneously scanning the same interface with the same bean name. That can cause conflicts, overrides, or make the relationship between the mapper and factory unclear.

## 3. Prerequisites Before Creating the Bean

The application needs:

- MyBatis, MyBatis-Spring, and Spring dependencies compatible with the project's version set.
- A Spring-managed `DataSource`.
- A `SqlSessionFactory` built from that data source.
- A valid source of mapped statements: mapper XML or annotations.
- An appropriate transaction manager if the mapper participates in Spring transactions.

This article presents Java configuration first, followed by the equivalent XML setup. Examples assume the `DataSource` bean already exists; the application can supply it from a connection pool, custom configuration, or active auto-configuration infrastructure.

## 4. Declaring the Interface and SQL

### 4.1. Mapper Interface

```java
package example.persistence.mapper;

import org.apache.ibatis.annotations.Param;

public interface CustomerMapper {
    String findDisplayNameById(@Param("id") long id);

    int rename(@Param("id") long id,
               @Param("displayName") String displayName);
}
```

The interface does not need `@Component` or `@Repository` for `MapperFactoryBean` configuration to work. The bean will be registered via a `@Bean` method in the next step.

`@Mapper` is also not required with this registration style. Marking an interface and registering a bean are separate concerns; here the application directly passes the interface to the factory bean.

### 4.2. Mapper XML

Place the resource at:

```text
src/main/resources/mybatis/mapper/CustomerMapper.xml
```

Contents:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.persistence.mapper.CustomerMapper">
    <select id="findDisplayNameById"
            resultType="java.lang.String">
        SELECT display_name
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

The namespace must match the interface's fully qualified name; statement IDs must match the corresponding methods. Parameter names in XML are supplied by `@Param`.

Illustrative table:

```sql
CREATE TABLE customer_account (
    id BIGINT PRIMARY KEY,
    display_name VARCHAR(120) NOT NULL
);

INSERT INTO customer_account(id, display_name)
VALUES (10, 'Nguyen An');
```

The schema must be prepared by migrations or the project's test setup. Creating a mapper bean does not automatically execute these table-creation SQL statements.

## 5. Complete Java Configuration

The example below creates the factory, template, transaction manager, and registers exactly one mapper. `@MapperScan` is not used for this package.

```java
package example.config;

import java.io.IOException;
import javax.sql.DataSource;

import example.persistence.mapper.CustomerMapper;
import org.apache.ibatis.session.SqlSessionFactory;
import org.mybatis.spring.SqlSessionFactoryBean;
import org.mybatis.spring.SqlSessionTemplate;
import org.mybatis.spring.mapper.MapperFactoryBean;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.Resource;
import org.springframework.core.io.support.PathMatchingResourcePatternResolver;
import org.springframework.jdbc.datasource.DataSourceTransactionManager;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.annotation.EnableTransactionManagement;

@Configuration
@EnableTransactionManagement
public class PersistenceConfig {

    @Bean
    public SqlSessionFactoryBean sqlSessionFactory(DataSource dataSource)
            throws IOException {
        SqlSessionFactoryBean factoryBean = new SqlSessionFactoryBean();
        factoryBean.setDataSource(dataSource);

        Resource[] mapperResources =
                new PathMatchingResourcePatternResolver()
                        .getResources("classpath*:mybatis/mapper/CustomerMapper.xml");

        if (mapperResources.length == 0) {
            throw new IllegalStateException("CustomerMapper.xml not found");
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
    public MapperFactoryBean<CustomerMapper> customerMapper(
            SqlSessionTemplate sqlSessionTemplate) {
        MapperFactoryBean<CustomerMapper> factoryBean =
                new MapperFactoryBean<>(CustomerMapper.class);
        factoryBean.setSqlSessionTemplate(sqlSessionTemplate);
        return factoryBean;
    }

    @Bean
    public PlatformTransactionManager transactionManager(
            DataSource dataSource) {
        return new DataSourceTransactionManager(dataSource);
    }
}
```

### 5.1. @Bean Method Returning the Factory Bean

The `customerMapper` method returns `MapperFactoryBean<CustomerMapper>`, letting Spring manage this component's lifecycle. When a service requests `CustomerMapper`, Spring supplies the factory bean's product: the mapper proxy.

There is no need to call `getObject()` manually in the method above. Letting Spring initialize the factory bean ensures configuration checks and mapper registration happen at the right lifecycle stage.

The default bean name is the method name, `customerMapper`. You can specify a custom name explicitly:

```java
@Bean("customerReadMapper")
public MapperFactoryBean<CustomerMapper> customerReadMapper(
        SqlSessionTemplate template) {
    MapperFactoryBean<CustomerMapper> factoryBean =
            new MapperFactoryBean<>(CustomerMapper.class);
    factoryBean.setSqlSessionTemplate(template);
    return factoryBean;
}
```

This is an alternative example showing bean naming; do not add a second bean just to apply a new name.

### 5.2. Why Bind Through SqlSessionTemplate?

`SqlSessionTemplate` integrates MyBatis operations with Spring's transaction and resource management. The mapper proxy uses the template to obtain a session suitable for the execution context, rather than holding a single manually opened session for the application's entire lifetime.

You can inject the mapper bean into a singleton service. That does not mean a `DefaultSqlSession` is arbitrarily shared across all threads. The template coordinates sessions through Spring infrastructure; business code still remains responsible for managing the safety of mutable data and the service's own state.

### 5.3. Using a Setter Instead of the Constructor

Both approaches serve the same purpose of specifying the interface:

```java
MapperFactoryBean<CustomerMapper> factoryBean =
        new MapperFactoryBean<>(CustomerMapper.class);
```

```java
MapperFactoryBean<CustomerMapper> factoryBean =
        new MapperFactoryBean<>();
factoryBean.setMapperInterface(CustomerMapper.class);
```

Using the constructor generally makes the required input clearer. When using XML, the corresponding `mapperInterface` property is typically configured via setter injection.

## 6. Binding Directly to SqlSessionFactory

If you do not need to select a separately configured template, you can supply the factory:

```java
@Bean
public MapperFactoryBean<CustomerMapper> customerMapper(
        SqlSessionFactory sqlSessionFactory) {
    MapperFactoryBean<CustomerMapper> factoryBean =
            new MapperFactoryBean<>(CustomerMapper.class);
    factoryBean.setSqlSessionFactory(sqlSessionFactory);
    return factoryBean;
}
```

MyBatis-Spring's supporting infrastructure uses an appropriate `SqlSessionTemplate` when configured this way. This is still a Spring-integrated mapper, not one obtained from a manually opened session and held permanently.

Both options should be expressed clearly:

| Input | When Appropriate |
|---|---|
| `setSqlSessionTemplate(...)` | You want to use a specific pre-configured or separately selected template |
| `setSqlSessionFactory(...)` | You want to bind the mapper to a factory without needing a custom template at the declaration site |

Choose one as the clear binding source for the mapper; avoid setting both just "to be safe." In particular, if a template uses a custom executor type or custom settings, passing that template directly expresses intent more clearly.

This snippet replaces the `customerMapper` method in the main configuration; do not declare another bean with the same name.

## 7. Explicit Registration with Spring XML

For projects using Spring XML, the equivalent configuration can be written as follows. The example assumes a `dataSource` bean is already declared in this or an associated context.

```xml
<?xml version="1.0" encoding="UTF-8"?>
<beans xmlns="http://www.springframework.org/schema/beans"
       xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
       xmlns:tx="http://www.springframework.org/schema/tx"
       xsi:schemaLocation="
         http://www.springframework.org/schema/beans
         https://www.springframework.org/schema/beans/spring-beans.xsd
         http://www.springframework.org/schema/tx
         https://www.springframework.org/schema/tx/spring-tx.xsd">

    <bean id="sqlSessionFactory"
          class="org.mybatis.spring.SqlSessionFactoryBean">
        <property name="dataSource" ref="dataSource"/>
        <property name="mapperLocations"
                  value="classpath*:mybatis/mapper/CustomerMapper.xml"/>
    </bean>

    <bean id="sqlSessionTemplate"
          class="org.mybatis.spring.SqlSessionTemplate">
        <constructor-arg ref="sqlSessionFactory"/>
    </bean>

    <bean id="customerMapper"
          class="org.mybatis.spring.mapper.MapperFactoryBean">
        <property name="mapperInterface"
                  value="example.persistence.mapper.CustomerMapper"/>
        <property name="sqlSessionTemplate" ref="sqlSessionTemplate"/>
    </bean>

    <bean id="transactionManager"
          class="org.springframework.jdbc.datasource.DataSourceTransactionManager">
        <constructor-arg ref="dataSource"/>
    </bean>

    <tx:annotation-driven transaction-manager="transactionManager"/>
</beans>
```

Spring converts the class name value in `mapperInterface` to the corresponding `Class` type. This value is a Java interface, not an XML path or an arbitrary namespace that does not exist as an interface.

If choosing to bind via the factory, replace the `sqlSessionTemplate` property with:

```xml
<property name="sqlSessionFactory" ref="sqlSessionFactory"/>
```

Neither the mapper interface nor the service needs changes when switching bean declarations between Java and XML. Maintain a single clear owner for configuration so the same mapper is not registered from both sources.

## 8. Injecting the Mapper into a Service and Managing Transactions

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
    public String renameAndRead(long id, String displayName) {
        int affectedRows = customerMapper.rename(id, displayName);
        if (affectedRows != 1) {
            throw new IllegalStateException("Did not update exactly one customer");
        }
        return customerMapper.findDisplayNameById(id);
    }
}
```

The service must be registered in Spring via component scan or bean declaration. Registering a mapper does not automatically scan or create every service that uses it.

When the method is called through the transaction proxy and the data source/transaction manager configuration is correct, mapper operations join the corresponding Spring transaction. Under default rules, `IllegalStateException` is a runtime exception and triggers rollback.

Do not manually call `commit`, `rollback`, or `close` on sessions managed by Spring integration. Moreover, internal calls within the same service generally do not pass through the proxy to apply additional `@Transactional` behavior under the default proxy model.

`MapperFactoryBean` also does not mean each mapper method automatically creates a transaction spanning the entire business operation. Multi-operation transaction boundaries are typically placed at the service level.

## 9. How Is the Interface Registered in MyBatis Configuration?

Besides becoming a Spring bean, the interface must also be known to MyBatis. By default, `MapperFactoryBean` can add the mapper interface to the configuration if it is not yet registered. The relevant property is `addToConfig`, which defaults to `true`.

```java
factoryBean.setAddToConfig(true);
```

Normally there is no need to change this default value.

If configured as:

```java
factoryBean.setAddToConfig(false);
```

the application must ensure the interface has already been registered in MyBatis configuration via an appropriate path. Otherwise, creating or using the mapper may fail because MyBatis does not recognize that interface.

Do not use `addToConfig=false` as a way to "disable checks to run faster." It is a choice about registration responsibility, not a toggle to fix missing SQL.

### 9.1. Registering an Interface Does Not Generate SQL from Method Names

An interface known to MyBatis without a statement for a method will still fail when that method is called. Both conditions must be verified:

```java
configuration.hasMapper(CustomerMapper.class);
```

```java
configuration.hasStatement(
        "example.persistence.mapper.CustomerMapper.findDisplayNameById");
```

The first condition does not substitute for the second.

### 9.2. XML at the Conventional Location

During mapper registration, MyBatis can look for XML at the conventional location matching the interface's package path. For example, interface `example.persistence.mapper.CustomerMapper` has a corresponding resource `example/persistence/mapper/CustomerMapper.xml` on the classpath.

However, XML placed in a custom folder such as `mybatis/mapper/CustomerMapper.xml` must be loaded through appropriate configuration, such as `setMapperLocations` in the example. Do not assume `MapperFactoryBean` scans all XML files in project resources automatically.

## 10. Multiple Factories and Selecting the Right Mapper

Suppose an application has an operational data source and a reporting data source. Explicit registration makes it obvious which template each mapper uses:

```java
@Bean("businessCustomerMapper")
public MapperFactoryBean<CustomerMapper> businessCustomerMapper(
        @Qualifier("businessSqlSessionTemplate") SqlSessionTemplate template) {
    MapperFactoryBean<CustomerMapper> factoryBean =
            new MapperFactoryBean<>(CustomerMapper.class);
    factoryBean.setSqlSessionTemplate(template);
    return factoryBean;
}
```

```java
@Bean("reportCustomerMapper")
public MapperFactoryBean<CustomerMapper> reportCustomerMapper(
        @Qualifier("reportSqlSessionTemplate") SqlSessionTemplate template) {
    MapperFactoryBean<CustomerMapper> factoryBean =
            new MapperFactoryBean<>(CustomerMapper.class);
    factoryBean.setSqlSessionTemplate(template);
    return factoryBean;
}
```

`@Qualifier` resides in `org.springframework.beans.factory.annotation`. Each actual template and factory must be pre-configured, with appropriate mapped statements in its own MyBatis configuration.

When injecting by the same interface type, select the bean explicitly:

```java
public CustomerService(
        @Qualifier("businessCustomerMapper") CustomerMapper customerMapper) {
    this.customerMapper = customerMapper;
}
```

This is an example of bean selection; in real projects, read and write mappers are often split into separate interfaces to express operational permissions more clearly. Simply renaming a bean does not prevent a mapper containing write methods from accessing the reporting data source.

Transaction boundaries must also select the matching transaction manager. A mapper bound to the right template does not cause a transaction manager from another data source to manage it.

## 11. FactoryBean and Its Product in ApplicationContext

You can verify the `FactoryBean` mechanism by fetching the beans:

```java
CustomerMapper mapper =
        context.getBean("customerMapper", CustomerMapper.class);

MapperFactoryBean<?> factoryBean =
        context.getBean("&customerMapper", MapperFactoryBean.class);
```

- `customerMapper` returns the mapper proxy product.
- `&customerMapper` returns the factory bean object itself.

In services, injecting `CustomerMapper` is sufficient. Do not inject `MapperFactoryBean` and call `getObject()` on every query.

The factory bean exposes its product as a singleton per its Spring contract. That enables reusing the mapper proxy while actual sessions are coordinated by the template. Do not infer that all results returned from a mapper are immutable or safe for concurrent mutation across threads.

## 12. Verifying Configuration

An initial check can verify:

```java
CustomerMapper mapper = context.getBean(CustomerMapper.class);
SqlSessionFactory factory = context.getBean(SqlSessionFactory.class);

if (!factory.getConfiguration().hasMapper(CustomerMapper.class)) {
    throw new IllegalStateException("Mapper not present in MyBatis configuration");
}

if (!factory.getConfiguration().hasStatement(
        "example.persistence.mapper.CustomerMapper.findDisplayNameById")) {
    throw new IllegalStateException("Customer read statement not loaded");
}
```

Obtaining the bean and finding the statement only confirms part of the configuration. Integration tests should use a representative schema and data to verify:

1. Calling `findDisplayNameById(10)` returns the prepared name.
2. Calling the service through Spring updates and reads back inside a transaction.
3. Raising an exception after a write verifies rollback.
4. Using an independent read after the transaction ends checks the true persisted state.

With multiple factories, verify on the exact factory to which the mapper is bound, and check which data source is actually accessed. A test that only checks the statement in the default factory might miss that the business mapper is actually using a different factory.

Do not use mock mappers to conclude that `MapperFactoryBean` and mapper XML work. Mocks are useful for testing services, but they skip the exact integration layer that needs verification here.

## 13. Common Errors

| Symptom | What to Check |
|---|---|
| Mapper bean not found | Configuration class not loaded or explicit bean not declared |
| Multiple beans for the same interface | Use qualifiers, bean names, or resolve duplicate configuration |
| Bean name collision with scan results | Do not scan an interface that is already registered explicitly |
| Missing `SqlSessionFactory` or `SqlSessionTemplate` | Mapper factory bean is not linked to session infrastructure |
| Interface not known to MyBatis | Check `addToConfig` and interface registration |
| `Invalid bound statement (not found)` | XML not loaded, wrong namespace/ID, or mapper uses wrong factory |
| Works in IDE but fails when packaged | XML missing from artifact or incorrect classpath location |
| Transaction does not cover the mapper | Template, factory, and transaction manager do not use the same data source |
| Bean lookup returns unexpected type | Distinguish regular bean name from `&`-prefixed name |

When bean-creation errors are wrapped through multiple layers, read the deepest root cause. A broken XML statement may be reported externally as a mapper or factory initialization failure; renaming the bean will not fix the underlying SQL mapping error.

## 14. Comparison with Mapper Scanning

| Criterion | Explicit MapperFactoryBean | Mapper Scan |
|---|---|---|
| Mapper list | Declared per interface | Discovered by package and scan criteria |
| Template/factory binding | Shown on each bean or shared config | Configured per scanner |
| Configuration volume | Grows with number of mappers | Concise when many mappers follow one rule |
| Scope control | Explicit per bean | Depends on packages and scan filters |
| Usage from services | Inject mapper interface | Inject mapper interface |

There is no requirement to pick a single approach for the entire application, but the scope of each must be clear so registrations do not overlap. With Spring Boot, also review active auto-configuration and scanning rather than assuming manual beans are completely isolated from auto-created ones.

## 15. Principles to Apply

- Specify the exact Java interface for `MapperFactoryBean`.
- Explicitly choose the `SqlSessionTemplate` or `SqlSessionFactory` used by the mapper.
- Load SQL via XML or annotations; do not confuse registering an interface with declaring statements.
- Let Spring manage the lifecycle of the factory bean and the generated proxy.
- Inject the mapper interface into services, placing transactions at appropriate business boundaries.
- Avoid duplicate mapper scanning and use qualifiers when multiple beans of the same type exist.
- Verify both configuration and real queries, especially with multiple data sources.

Explicit registration makes the relationship between a mapper and session infrastructure immediately visible in configuration. When that relationship is right, services work against a clean Java interface, while MyBatis-Spring connects calls to SQL, sessions, and Spring-managed transactions.
