# Auto-Configuration Conditions for DataSource, SqlSessionFactory, and SqlSessionTemplate

The MyBatis Spring Boot starter can create `SqlSessionFactory` and `SqlSessionTemplate` from the application's data source infrastructure. However, this is a conditional mechanism: the libraries must be present, a suitable `DataSource` must be identifiable, and user-provided beans can cause individual parts of auto-configuration to back off.

`DataSource` is usually configured first by Spring Boot's JDBC infrastructure; MyBatis auto-configuration then consumes that data source. Understanding this chain of conditions explains why the same YAML file works in a simple project yet fails to produce the expected beans in a project with multiple data sources or manual configuration.

## 1. The Dependency Chain That Must Form

```text
Classpath + connection properties + Spring Boot conditions
    |
    +-- DataSource
            |
            +-- MyBatis auto-configuration conditions satisfied
                    |
                    +-- SqlSessionFactory if no matching bean exists yet
                            |
                            +-- SqlSessionTemplate if no matching bean exists yet
                                    |
                                    +-- Mapper proxies registered separately
```

Each arrow represents a dependency, not a promise that every application with the starter will have this entire chain created.

| Bean | Role | Typical automatic provider |
|---|---|---|
| `DataSource` | Provides JDBC connections | Spring Boot JDBC infrastructure or application config |
| `SqlSessionFactory` | Configures and creates MyBatis sessions | MyBatis starter auto-configuration when conditions are met |
| `SqlSessionTemplate` | Manages session calls within Spring context | MyBatis starter auto-configuration when conditions are met |

The factory can use a `DataSource` created by the application itself. The data source does not have to be created by Boot, but it must be a bean that MyBatis configuration can identify under its selection rules.

## 2. Classpath Library Conditions

MyBatis auto-configuration requires infrastructure classes such as `SqlSessionFactory` and `SqlSessionFactoryBean`. The starter normally brings in the necessary MyBatis and MyBatis-Spring dependencies for this integration.

Adding only core MyBatis libraries does not give the application the starter's auto-configuration. Conversely, having the starter without a JDBC driver for the target database still prevents creating connections successfully.

A typical Maven dependency configuration looks like:

```xml
<dependency>
    <groupId>org.mybatis.spring.boot</groupId>
    <artifactId>mybatis-spring-boot-starter</artifactId>
    <version>${mybatis-spring-boot.version}</version>
</dependency>

<dependency>
    <groupId>org.postgresql</groupId>
    <artifactId>postgresql</artifactId>
    <scope>runtime</scope>
</dependency>
```

The example uses PostgreSQL. The starter version property must be declared with a version compatible with the project's Spring Boot and Java versions; the driver version should be managed by appropriate dependency configuration. Do not treat this XML snippet as a universal version table for every Boot generation.

If the project excludes a dependency or excludes auto-configuration, check the actual classpath and conditions rather than just seeing the starter name in the build file.

## 3. Conditions for Spring Boot to Create a DataSource

In a typical JDBC application, Boot inspects present libraries, usable data source types, `spring.datasource` properties, and user-declared beans.

For an external database, configuration usually needs a URL, valid credentials, and a loadable driver:

```yaml
spring:
  datasource:
    url: jdbc:postgresql://localhost:5432/app
    username: ${DB_USER}
    password: ${DB_PASSWORD}
```

The environment variables in the example must be provided at runtime. In supported cases, Boot can infer the driver from the URL; that does not remove the requirement to have the driver library on the classpath.

If no URL is declared, Boot may select an embedded database when an appropriate library is present and auto-configuration conditions allow. Do not assume the application will always create a database automatically when connection details are missing.

For the connection pool, Boot picks an implementation based on configuration and available libraries. In many standard JDBC starter projects, HikariCP is the default when present; do not treat a specific pool name as a hard requirement of MyBatis.

### 3.1. When the Application Already Provides a DataSource

If the application declares an appropriate data source itself, normal JDBC auto-configuration will not create an additional default data source to replace that bean.

```java
@Bean("appDataSource")
public DataSource appDataSource() {
    // Create DataSource according to application configuration.
}
```

This is a skeleton snippet illustrating the bean replacement point, not a complete method. Once the user owns `DataSource` creation, ensure connection properties are bound into that bean; YAML values do not automatically apply to every manually constructed object.

MyBatis can still auto-configure on top of this data source bean if MyBatis-side conditions are met.

## 4. Conditions for Selecting a DataSource for MyBatis

Normal MyBatis auto-configuration needs an identifiable `DataSource` candidate. The simplest case is when the context has only one `DataSource` bean.

When multiple data sources exist, single-candidate conditions can accept a clearly marked default source, such as a `@Primary` bean. If a single candidate cannot be determined by selection rules, default MyBatis auto-configuration should not be expected to guess one.

| Situation | Implication for default MyBatis configuration |
|---|---|
| One `DataSource` | Clear single source to configure the factory |
| Multiple `DataSource` beans, no single default choice | No basis to automatically pick one source for default config |
| Multiple `DataSource` beans, one valid default candidate | Can create default factory/template set from that candidate |
| No `DataSource` | Missing input for normal JDBC MyBatis auto-configuration |

A `@Primary` annotation does not cause the starter to create a factory per data source. It helps select a default candidate; other MyBatis sets must still be designed and declared if the application wants to use them.

## 5. Conditions for Creating SqlSessionFactory

When MyBatis auto-configuration is active and the context does not yet have a matching `SqlSessionFactory` bean causing backoff, the starter can use `SqlSessionFactoryBean` to create the factory.

During this process, the starter wires the selected data source with supported MyBatis settings, such as:

- Mapper XML locations via `mybatis.mapper-locations`.
- MyBatis configuration file if using `mybatis.config-location`.
- Configuration settings via `mybatis.configuration` when using that configuration style.
- Type aliases, TypeHandlers, and extension components integrated according to starter configuration.

A minimal configuration for XML queries:

```yaml
mybatis:
  mapper-locations: classpath*:mapper/**/*.xml
  configuration:
    map-underscore-to-camel-case: true
```

`map-underscore-to-camel-case` helps map column names like `product_name` to a property `productName` in suitable auto-mapping cases. It cannot fix a broken `resultMap` or a SQL query that fails to select the needed column.

Do not simultaneously pick multiple potentially conflicting MyBatis configuration sources without understanding how the starter applies them. For example, using a config file via `config-location` alongside direct Java/YAML configuration must be organized according to supported mechanisms.

### 5.1. A Manual Factory Bean Causes the Default Factory Creation to Back Off

```java
@Bean("customSqlSessionFactory")
public SqlSessionFactory customSqlSessionFactory(...) {
    // Configure the factory for custom needs.
}
```

What matters is the **bean type**, not just the bean name. A manually declared factory does not need to be named `sqlSessionFactory` to affect the default factory creation condition.

When creating a factory manually, do not assume every `mybatis.*` property will still be applied to that object by the starter. The factory creation code must configure or use the appropriate supporting components to achieve the desired behavior.

## 6. Conditions for Creating SqlSessionTemplate

When MyBatis auto-configuration is active, a usable factory exists, and no matching `SqlSessionTemplate` bean causes backoff, the starter can create the template.

The template is linked to the selected factory. The executor type can be configured through starter settings, for example:

```yaml
mybatis:
  executor-type: SIMPLE
```

If not specified, template creation uses the corresponding default from MyBatis configuration. Do not change `ExecutorType` mid-way between calls sharing the same session in a transaction simply by editing a configuration property.

### 6.1. Manual Factory Exists, No Template Yet

If MyBatis auto-configuration remains eligible, a user-provided factory causes the factory creation step to back off, while template creation may still run if no template exists yet and a factory can be unambiguously injected.

This explains why defining a factory manually does not necessarily mean defining every remaining bean manually. However, if multiple factories exist without a clear choice, injecting a factory into the default template can become ambiguous.

Additionally, outer conditions such as `DataSource` selection still need to be satisfied. Having a manual factory does not make all conditions of the MyBatis auto-configuration layer disappear.

### 6.2. Manual Template Exists

If a `SqlSessionTemplate` already exists, the starter does not need to create another default template. However, it can still create a factory if factory creation has not backed off due to an existing bean and other conditions remain satisfied.

Therefore, check which factory a manual template points to. The presence of an auto-configured factory in the context does not prove every Mapper uses that factory.

## 7. Table of Common Scenarios

| Application configuration | Expected behavior |
|---|---|
| Complete starter, one DataSource, no factory/template | Can auto-create the default factory and template set |
| One user-created DataSource, no factory/template | MyBatis can use that bean to create the default set |
| One DataSource, one manual factory, no template | Default factory backs off; template can be created from existing factory if unambiguous |
| One DataSource, manual template | Default template backs off; check underlying factory and factory creation separately |
| Multiple DataSources without a default candidate | Do not expect the starter to randomly pick one source |
| Multiple DataSources with one default candidate | Can create one default set; does not auto-configure every source |
| Multiple manual factories | Link templates and Mappers explicitly, avoiding ambiguous injection |
| Missing MyBatis infrastructure classes or excluded auto-configuration | Auto-configuration conditions may not be satisfied |

The word "can" here emphasizes that other conditions must also be valid: the data source initializes, configurations do not conflict, and Mapper resources do not cause factory build errors.

## 8. Example of a Minimal Boot Application

Startup class:

```java
package example;

import org.mybatis.spring.annotation.MapperScan;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
@MapperScan("example.persistence.mapper")
public class Application {
    public static void main(String[] args) {
        SpringApplication.run(Application.class, args);
    }
}
```

Mapper:

```java
package example.persistence.mapper;

import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;

public interface ProductMapper {
    @Select("SELECT name FROM product WHERE id = #{id}")
    String findNameById(@Param("id") long id);
}
```

In this example, the URL and credentials are configured via `spring.datasource`, the appropriate driver is on the classpath, and the schema is prepared. Do not manually declare a factory/template unless you need to replace the default configuration.

If choosing SQL in XML instead of `@Select`, ensure the XML is packaged and loaded properly. Being able to create the factory does not guarantee every Mapper method has a valid statement.

## 9. Successful Auto-Configuration Does Not Mean Mappers Are Ready to Use

The three infrastructure beans may exist while Mappers are still missing or SQL has not been loaded. Distinguish:

```text
Has DataSource
    != SqlSessionFactory created

Has SqlSessionFactory
    != every Mapper interface is a bean

Has Mapper bean
    != every method has the right mapped statement
```

`@MapperScan` or the corresponding automatic Mapper scanning mechanism is responsible for registering interfaces. `mapper-locations`, namespaces, and statement IDs are responsible for binding XML to methods.

Similarly, the transaction manager is part of Spring's transaction infrastructure. Do not interpret MyBatis creating a factory/template as MyBatis automatically creating a separate transaction manager. Check which manager `@Transactional` selects and which data source is managed.

## 10. Diagnosing with the Condition Evaluation Report

Spring Boot provides an auto-configuration condition evaluation report. You can start the application with the debug option to inspect matched and unmatched configurations:

```text
java -jar app.jar --debug
```

In the report, look for entries related to data source auto-configuration and MyBatis. Distinguish two categories of situations:

- **Condition did not match:** configuration did not participate, e.g., missing DataSource candidate or a replacement bean already exists.
- **Condition matched but bean creation failed:** configuration was selected, but hit a driver, connection, XML, or MyBatis configuration error.

These two groups require different fixes. Adding `@MapperScan` will not fix a pool creation failure; adding a driver will not fix a Mapper XML with duplicate statement IDs.

### 10.1. Observing the Actual Beans

In a local diagnostic configuration, you can list bean names:

```java
@Bean
public ApplicationRunner inspectPersistence(ApplicationContext context) {
    return args -> {
        System.out.println(context.getBeansOfType(DataSource.class).keySet());
        System.out.println(
                context.getBeansOfType(SqlSessionFactory.class).keySet());
        System.out.println(
                context.getBeansOfType(SqlSessionTemplate.class).keySet());
    };
}
```

`ApplicationRunner` belongs to Spring Boot; `ApplicationContext` belongs to Spring. The snippet is placed in an active configuration class and assumes the remaining types are imported appropriately.

Bean counts and names show what the configuration created. With multiple factories/templates, also inspect downstream links and which Mapper scan uses each bean rather than only counting beans.

## 11. An Ordered Root-Cause Procedure

| Stage | Questions to answer |
|---|---|
| Classpath | Are the starter, MyBatis-Spring, and matching driver present? |
| Data source | Which DataSources exist, can they initialize, and is there a clear default candidate? |
| Factory | Did auto-configuration create the factory or back off due to a manual bean? |
| Properties | Are `mybatis.*` values applied to the factory actually in use? |
| Template | Which template was created and which factory does it point to? |
| Mapper | Which packages are scanned, which XMLs are loaded, and which template/factory are Mappers bound to? |
| Transactions | Which transaction manager manages the corresponding DataSource? |

This sequence avoids a common debugging mistake: adding manual configuration for every bean as soon as the first error appears. Adding beans can cause previously working auto-configurations to back off, creating a hard-to-trace chain of changes.

## 12. When to Switch to Explicit Configuration

Auto-configuration fits a single data source and standard MyBatis options. Explicit configuration is useful when the application has multiple sources, multiple factories/templates, different Executor types, or custom factory lifecycle requirements.

When declaring manually, express the full linkage: data source, factory, template or Mapper template selection, and transaction manager. Give beans clear names and avoid overlapping scan ranges.

You do not have to choose "all automatic" or "all manual" for every project. Conditional configuration lets you replace individual parts, but the application author must know which parts were replaced and which are still created by the starter.

## 13. How to Verify the Result

After the context starts, use a real Mapper to run a small query against the desired data source. If write transactions exist, also test a commit flow and a rollback flow across multiple operations.

A successful configuration must satisfy both sides: the required beans are created under the right conditions, and the Mapper execution path flows through the right factory, template, data source, and transaction. The condition evaluation report explains why beans exist; data access tests confirm those beans cooperate properly in the application.