# Customizing Configuration with Starter Extension Points

The MyBatis Spring Boot starter provides extension points allowing applications to adjust configuration while still using automatic `SqlSessionFactory` creation. Two common ones are `ConfigurationCustomizer` and `SqlSessionFactoryBeanCustomizer`; additionally, beans such as `Interceptor`, `TypeHandler`, or `DatabaseIdProvider` can be wired into the factory by the starter.

Choosing the right extension point keeps configuration clear: static properties belong in YAML, policies requiring Java logic belong in customizers, and behavioral components are registered as appropriate bean types. You do not need to rebuild the entire factory manually just to add a small customization.

## 1. First Know Who Is Creating the Factory

Starter extension points participate in the auto-configuration path provided by the starter. Having a customizer bean in the Spring context does not mean it automatically modifies every factory everywhere.

```text
Starter activated
    |
    +-- reads MybatisProperties and extension beans
    |
    +-- prepares Configuration / SqlSessionFactoryBean
    |
    +-- applies matching customizers
    |
    +-- builds SqlSessionFactory
```

If the application declares a `SqlSessionFactory` itself, automatic factory creation may back off. In that case, the factory creation code must explicitly apply desired settings and extensions; starter customizers are not a global post-processor running automatically on every factory.

The interfaces shown in this lesson must exist in your project's starter version. Choose versions compatible with your Spring Boot and Java baseline instead of copying an import from an example into a library generation that does not support it.

## 2. Choosing the Right Tool for Each Need

| Need | Typically suitable approach |
|---|---|
| Static settings like column mapping or default timeout | `mybatis.configuration.*` |
| XML paths, alias packages, or handler packages | Corresponding `mybatis.*` properties |
| Modify the MyBatis configuration object in Java | `ConfigurationCustomizer` |
| Adjust `SqlSessionFactoryBean` preparation | `SqlSessionFactoryBeanCustomizer` |
| Intercept a MyBatis-supported execution point | `Interceptor` bean |
| Convert between a Java type and JDBC | `TypeHandler` bean or appropriate handler registration |
| Select statements per database vendor | `DatabaseIdProvider` bean |

Configuration customizers and execution plugins do not play the same role. Customizers normally run during infrastructure initialization; interceptors run at the execution points declared by the plugin.

## 3. Use Properties When Static Values Suffice

Example:

```yaml
mybatis:
  mapper-locations: classpath*:mapper/**/*.xml
  configuration:
    map-underscore-to-camel-case: true
    default-statement-timeout: 15
```

These values are easy to spot in environment configuration and do not require a separate Java class just to invoke the corresponding setters.

Do not place the same setting in YAML, an XML config file, and multiple customizers and then rely on override order to guess the final result. When one setting has multiple owners, diagnosing the effective configuration becomes harder.

If using `mybatis.config-location` to load a MyBatis config file, verify how your starter version combines or restricts configuration sources. Do not assume settings from XML and `mybatis.configuration` always merge validly.

## 4. ConfigurationCustomizer: Modifying MyBatis Configuration

This interface works with `org.apache.ibatis.session.Configuration`, the object holding MyBatis's core settings.

Illustrative example applying a timeout from an application configuration policy:

```java
package example.config;

import org.mybatis.spring.boot.autoconfigure.ConfigurationCustomizer;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class MyBatisPolicyConfig {

    @Bean
    public ConfigurationCustomizer statementTimeoutPolicy(
            @Value("${app.persistence.statement-timeout-seconds:15}")
            int timeoutSeconds) {
        if (timeoutSeconds <= 0) {
            throw new IllegalArgumentException("Timeout must be greater than 0");
        }

        return mybatisConfiguration ->
                mybatisConfiguration.setDefaultStatementTimeout(timeoutSeconds);
    }
}
```

This example helps when the policy needs validation or computation in Java. If only a fixed number per environment is needed, `mybatis.configuration.default-statement-timeout` is usually more concise.

The variable name `mybatisConfiguration` distinguishes MyBatis's configuration object from Spring's `@Configuration` annotation.

### 4.1. Tasks Suited to This Extension Point

As needed, a customizer can set supported settings in Java, register aliases explicitly in the registry, or configure a core MyBatis component allowed by the configuration API.

Keep customizers small and single-purpose. Do not execute business queries or start transactions while configuring the factory.

In particular, do not inject the factory being constructed into a customizer that must run before the factory finishes. That relationship can create a circular dependency during bean initialization.

### 4.2. Customizers Should Not Arbitrarily Mutate Already-Built Statements

Timing matters because many settings are used while building mapped statements or result mappings. Changing a property after the factory has started serving requests does not rebuild all related metadata.

Treat customizers as startup-time configuration. Do not use them as an API to mutate settings per request, per user, or per running transaction.

## 5. SqlSessionFactoryBeanCustomizer: Adjusting Factory Construction

`SqlSessionFactoryBeanCustomizer` receives the `SqlSessionFactoryBean` prepared by the starter before obtaining the final `SqlSessionFactory`.

This fits customizations belonging to the factory build step, such as combining Mapper resources from an optional module. It differs from `ConfigurationCustomizer`, which operates on core MyBatis configuration.

### 5.1. Example Adding XML When a Module Is Enabled

Suppose the application wants to load additional audit module Mapper XMLs when `app.persistence.audit-mappers-enabled=true`, while standard static paths stay in `mybatis.mapper-locations`.

```java
package example.config;

import java.io.IOException;
import java.util.Arrays;
import java.util.LinkedHashSet;
import java.util.Set;

import org.mybatis.spring.boot.autoconfigure.MybatisProperties;
import org.mybatis.spring.boot.autoconfigure.SqlSessionFactoryBeanCustomizer;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.Resource;
import org.springframework.core.io.support.PathMatchingResourcePatternResolver;

@Configuration
public class OptionalMapperConfig {

    @Bean
    @ConditionalOnProperty(
            prefix = "app.persistence",
            name = "audit-mappers-enabled",
            havingValue = "true"
    )
    public SqlSessionFactoryBeanCustomizer auditMapperResources(
            MybatisProperties properties) throws IOException {
        Set<Resource> resources = new LinkedHashSet<>(
                Arrays.asList(properties.resolveMapperLocations()));

        resources.addAll(Arrays.asList(
                new PathMatchingResourcePatternResolver()
                        .getResources("classpath*:audit-mapper/**/*.xml")));

        Resource[] mergedResources = resources.toArray(new Resource[0]);
        return factoryBean -> factoryBean.setMapperLocations(mergedResources);
    }
}
```

The code preserves resources from the starter's property and appends the module's resources. This is intentional and important: calling `setMapperLocations` with only the extra paths can replace the previously configured resource set.

If the resource list does not depend on module toggle logic, declaring multiple path patterns in properties is usually easier to maintain than this customizer.

Loading XML does not replace registering Mapper interfaces into Spring. The module's interface package still needs scanning or registration per the corresponding design.

### 5.2. Watch Out for Setters with Replacement Semantics

Some APIs taking arrays or config objects overwrite values rather than appending to an existing list. When a customizer calls them, verify whether it overwrites resources, plugins, or handlers the starter just collected.

Do not assume every `set...` call appends safely. Read the API contract in use and inspect the factory's final configuration.

## 6. Registering Interceptors as Beans

With a starter supporting automatic integration of `Interceptor` beans, an application can declare a MyBatis plugin to have it added to the auto-configured factory:

```java
@Bean
public Interceptor statementObserver() {
    return new StatementObserverInterceptor();
}
```

`Interceptor` belongs to `org.apache.ibatis.plugin`; `StatementObserverInterceptor` is a project-written implementation. The plugin must still declare valid interception signatures and follow MyBatis's contract.

Do not simultaneously register the same plugin via XML config, an automatic bean, and a customizer calling `setPlugins` if the goal is single registration. Duplicate registration can cause observation or transformation logic to run multiple times.

If a plugin measures timing, name the metric after the actual execution point. For example, duration of a write call on a `BATCH` executor may measure time to add to the batch, not full database execution time at flush.

If a plugin rewrites SQL or parameters, automatic registration does not guarantee compatibility with caching, batching, or other plugins. Verify the affected data flows.

## 7. TypeHandler and DatabaseIdProvider Beans

### 7.1. TypeHandlers Requiring Spring Management

A type-conversion handler can be declared as a bean for the starter to integrate into the factory. This helps when you genuinely need a Spring-created object rather than letting MyBatis instantiate the class via package scanning.

```java
@Bean
public OrderStatusTypeHandler orderStatusTypeHandler() {
    return new OrderStatusTypeHandler();
}
```

The handler must still describe accurate Java type/JDBC type mappings and read/write rules. Do not both package-scan the class and create a bean via another route without deciding which registration is authoritative.

Pass only necessary dependencies into handlers; avoid letting a simple data conversion pull in business services or trigger extra query paths while reading results.

### 7.2. DatabaseIdProvider

If Mappers contain database-specific SQL, you can provide a `DatabaseIdProvider`:

```java
@Bean
public DatabaseIdProvider databaseIdProvider() {
    VendorDatabaseIdProvider provider = new VendorDatabaseIdProvider();

    Properties vendors = new Properties();
    vendors.setProperty("PostgreSQL", "postgres");
    vendors.setProperty("H2", "h2");

    provider.setProperties(vendors);
    return provider;
}
```

Provider classes belong to `org.apache.ibatis.mapping`; `Properties` belongs to `java.util`. Product name keys must match the metadata returned by the actual driver.

Mapped statements can use the matching `databaseId`:

```xml
<select id="findCurrentTime" resultType="java.time.LocalDateTime"
        databaseId="postgres">
    SELECT localtimestamp
</select>
```

This example only illustrates linking the ID to a statement. `DatabaseIdProvider` selects SQL variants within a configuration; it is not a mechanism for routing individual requests across multiple data sources.

## 8. Customization Order and Configuration Ownership

Multiple customizers may coexist in the Spring context. When deterministic ordering is needed, use appropriate bean ordering such as `@Order` and verify how your starter version collects and applies them.

However, ordering should not be the primary way to resolve conflicting configuration. For example:

```text
Customizer A sets timeout = 10
Customizer B sets timeout = 30
YAML also sets timeout = 15
```

Before asking which value wins, decide which component owns the timeout policy. A single owner is much easier to understand than relying on override order across multiple sources.

Similarly, factory-level customizers can affect items already prepared from properties or beans. Do not treat extension points as isolated compartments that never interact.

## 9. Multiple Factories and Manual Factories

In a single-datasource application, the starter can usually supply a default factory/template set. With multiple sources or factories, each factory has its own configuration.

A `ConfigurationCustomizer` bean does not indicate by itself whether it targets the sales factory or the reporting factory. When switching to manual factory construction, explicitly design:

- Which factory receives which settings and registries.
- Which plugins, handlers, or database providers apply to each factory.
- Whether shared customizers are invoked or each group has dedicated config.
- Which mapper scans and transaction managers link to that factory.

Do not assume auto-configuration will iterate all customizers across user-created factories. If manual code wants to reuse customizers, that code must explicitly orchestrate them.

Likewise, an `Interceptor` bean in the context does not prove every factory uses it. Inspect the actual factory configuration serving each Mapper.

## 10. Keep Customization at Startup Time

Customizers should configure objects before the factory is used. Avoid storing `Configuration` or `SqlSessionFactoryBean` in a service to mutate per call.

Metadata, mapped statements, and mappings already built may retain earlier configuration decisions. Mutating settings at runtime is not equivalent to synchronized, safe initialization.

If the requirement is per-statement behavior, use statement configuration or a plugin designed at the proper extension point. If the requirement is multiple data sources, use an appropriate factory and routing design. Do not use startup customizers as a controller for live transactions.

## 11. Verifying Customization Results

After context initialization, inspect the factory actually used by Mappers:

```java
org.apache.ibatis.session.Configuration configuration =
        sqlSessionFactory.getConfiguration();

System.out.println(configuration.getDefaultStatementTimeout());

configuration.getInterceptors().forEach(interceptor ->
        System.out.println(interceptor.getClass().getName()));
```

If a customizer adds Mapper XMLs, verify expected statements exist in configuration and invoke a representative query. If registering handlers, verify both writes and reads with real values.

An integration test should focus on the outcome of customization:

| Customization | What to confirm |
|---|---|
| Configuration setting | Final value is accurate on the actual factory |
| Additional XML resources | Statements load without duplicate IDs and run via Mapper |
| Interceptor | Registered the expected number of times and runs at the intended point |
| TypeHandler | Converts Java/JDBC data properly, including null and invalid inputs |
| DatabaseIdProvider | Factory resolves the right ID and uses the expected statement variant |

Context startup success is only step one. Runtime execution is what confirms plugins, resources, and registries cooperate properly with the application's SQL.

## 12. Signs Customization Was Not Applied

| Symptom | What to check |
|---|---|
| Customizer exists in code, but did not run | Is config class loaded, bean created, and starter creating the factory? |
| Setting retains a different value | Conflicting config source, another customizer, or checking wrong factory |
| XMLs declared in YAML disappear | Customizer called a replacing setter without preserving prior resources |
| Plugin executes twice | Duplicate registration via bean, XML, or customizer |
| Handler bean is not selected | Manual factory, registry/mapping mismatch, or registered on another factory |
| Circular dependency during bean creation | Customizer needs the factory while the factory needs the customizer to finish |
| Only one data source receives customizations | Auto-configuration and per-factory manual config diverge |

When diagnosing, identify the factory creation path first, then check customizer beans and the final configuration state. This order distinguishes "never invoked" from "invoked but overwritten or applied to the wrong object."

## 13. Principles for Choosing Extension Points

Start from built-in properties for static configuration. Use `ConfigurationCustomizer` when core config needs Java logic, `SqlSessionFactoryBeanCustomizer` when intervening in factory construction, and extension beans for MyBatis behavioral components.

Give each customization a clear single purpose, avoid duplicate registration, and verify on the real factory. When creating a factory manually becomes necessary, treat it as taking ownership of the entire configuration wiring rather than assuming starter extension points still apply automatically as before.