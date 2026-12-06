# Registering Interceptors and Custom Components in Spring

The MyBatis Spring Boot starter can collect eligible components from the Spring context and wire them into the auto-configured `SqlSessionFactory`. As a result, interceptors, TypeHandlers, and certain customization hooks can be declared as beans with constructor injection, following the application's standard configuration management.

What must be made clear is which MyBatis layer the component extends, which factory it is registered into, and whether it is registered more than once. A bean existing in Spring is not enough to conclude that every manual factory uses it.

## 1. Distinguishing Extension Points

| Component | Role |
|---|---|
| `org.apache.ibatis.plugin.Interceptor` | Intercepts MyBatis plugin-supported methods |
| `TypeHandler<T>` | Converts between Java values and JDBC values |
| `LanguageDriver` | Processes SQL generation language/scripts per MyBatis contract |
| `DatabaseIdProvider` | Resolves database IDs to select vendor-specific statements |
| `ConfigurationCustomizer` | Customizes core configuration in the starter's eligible config path |
| `SqlSessionFactoryBeanCustomizer` | Customizes the factory bean before building the factory |

MyBatis interceptors differ from Spring MVC HTTP interceptors or ordinary AOP aspects. They operate at different interception points and follow different contracts.

```text
HTTP request
  -> Spring MVC interceptor, if present
  -> Service / Spring transaction
  -> Mapper proxy
  -> MyBatis plugin interception points
  -> JDBC
```

A Spring MVC `HandlerInterceptor` cannot be passed directly to MyBatis's `setPlugins` merely because both share the name "interceptor."

## 2. Prerequisites in Spring Boot

Examples assume:

- The application uses a MyBatis Spring Boot starter compatible with the project's versions.
- The starter is creating `SqlSessionFactory` and corresponding mapper infrastructure.
- Datasource, mapper scan, and SQL resources are configured.
- Configuration classes containing custom beans are loaded by Spring.

In the standard auto-configuration path, the starter picks up MyBatis beans like interceptors and TypeHandlers and wires them into the factory. If the application creates another factory manually, applying those beans must be handled inside that factory's configuration code.

In particular, multiple factories do not automatically partition interceptors by bean package. Make explicit which factory receives which components.

## 3. Example Interceptor Measuring Executor Call Timing

MyBatis only permits plugins at supported interfaces, including `Executor`, `StatementHandler`, `ParameterHandler`, and `ResultSetHandler`. Choose the interception point based on what needs to be observed.

The example below times query and update calls at `Executor`:

```java
package com.example.shop.persistence.plugin;

import java.util.Properties;
import java.util.concurrent.TimeUnit;

import org.apache.ibatis.executor.Executor;
import org.apache.ibatis.mapping.MappedStatement;
import org.apache.ibatis.plugin.Interceptor;
import org.apache.ibatis.plugin.Intercepts;
import org.apache.ibatis.plugin.Invocation;
import org.apache.ibatis.plugin.Plugin;
import org.apache.ibatis.plugin.Signature;
import org.apache.ibatis.session.ResultHandler;
import org.apache.ibatis.session.RowBounds;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

@Intercepts({
    @Signature(
            type = Executor.class,
            method = "query",
            args = {
                MappedStatement.class,
                Object.class,
                RowBounds.class,
                ResultHandler.class
            }),
    @Signature(
            type = Executor.class,
            method = "update",
            args = {MappedStatement.class, Object.class})
})
public class StatementTimingInterceptor implements Interceptor {
    private static final Logger LOGGER =
            LoggerFactory.getLogger(StatementTimingInterceptor.class);

    private final long slowCallNanos;

    public StatementTimingInterceptor(long slowCallMillis) {
        if (slowCallMillis < 0) {
            throw new IllegalArgumentException("Threshold must not be negative");
        }
        this.slowCallNanos = TimeUnit.MILLISECONDS.toNanos(slowCallMillis);
    }

    @Override
    public Object intercept(Invocation invocation) throws Throwable {
        MappedStatement statement = (MappedStatement) invocation.getArgs()[0];
        long startedAt = System.nanoTime();
        boolean completed = false;

        try {
            Object result = invocation.proceed();
            completed = true;
            return result;
        } finally {
            long elapsedNanos = System.nanoTime() - startedAt;
            if (elapsedNanos >= slowCallNanos) {
                LOGGER.warn(
                        "MyBatis call: statement={}, command={}, elapsedMs={}, completed={}",
                        statement.getId(),
                        statement.getSqlCommandType(),
                        TimeUnit.NANOSECONDS.toMillis(elapsedNanos),
                        completed);
            }
        }
    }

    @Override
    public Object plugin(Object target) {
        return Plugin.wrap(target, this);
    }

    @Override
    public void setProperties(Properties properties) {
        // Uses constructor injection from Spring, so does not read XML properties.
    }
}
```

### 3.1. Important Details

- `@Signature` must match the exact type, method name, and parameter type list of the target method.
- `invocation.proceed()` invokes the next handler in the chain; the example calls it once and returns the result untouched.
- `finally` ensures both successful paths and exception paths are measured.
- `System.nanoTime()` is suitable for measuring elapsed intervals, not wall-clock timestamps.
- The threshold is stored in a `final` field; each invocation uses local timing variables.

Do not swallow SQL exceptions or convert failures into a "success" return value just so an interceptor does not break a request. Doing so can alter Spring transaction rollback behavior.

### 3.2. This Is Not a Pure Database Execution Time Measurement

`Executor.query` can return cached results and includes MyBatis work. Therefore, the log above measures call duration at the Executor layer, not database server SQL execution time alone.

With `BATCH`, `update` calls may merely queue operations into a batch; actual SQL runs during flush or commit. To measure real JDBC round-trips, choose an appropriate statement/datasource measurement point and account for `query`, `update`, batching, and result processing.

One query signature in the example does not mean every call form or internal path is covered. Define the metric's scope before using it as an operational indicator.

## 4. Registering an Interceptor as a Bean

```java
package com.example.shop.config;

import com.example.shop.persistence.plugin.StatementTimingInterceptor;
import org.apache.ibatis.plugin.Interceptor;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class MyBatisExtensionConfig {

    @Bean
    public Interceptor statementTimingInterceptor(
            @Value("${app.mybatis.slow-call-ms:200}") long slowCallMillis) {
        return new StatementTimingInterceptor(slowCallMillis);
    }
}
```

`application.yml`:

```yaml
app:
  mybatis:
    slow-call-ms: 200

mybatis:
  mapper-locations: classpath*:mybatis/mapper/**/*.xml
```

The `200` ms threshold is an application-chosen illustrative value, not a MyBatis default. The property sits under `app` because it configures this project-specific interceptor.

For an auto-configured factory, the `Interceptor` bean is picked up into the plugin list automatically. Do not also add the class to `<plugins>` just to make it take effect again.

You can place `@Component` directly on the interceptor class instead of a `@Bean` method if constructor injection and configuration fit. Pick one registration style to avoid creating two instances for the same purpose.

## 5. Avoiding Duplicate Plugin Registration

An interceptor can enter the same factory via multiple paths:

```text
Spring bean -------------------+
                               |
<plugins> in XML --------------+--> same plugin list
                               |
factoryBean.setPlugins(...) ---+
```

If the same behavior is registered multiple times, a single call can be timed, modified, or logged multiple times. For SQL-rewriting plugins, this can apply filters or pagination twice.

In particular, declaring a class in XML creates an instance through MyBatis's mechanism, distinct from a Spring-injected bean. Having the class as a Spring bean does not cause XML-created instances to be managed like that bean.

Keep one registration owner per plugin. When migrating from XML to a bean, remove the old XML declaration and inspect the factory's interceptor list.

## 6. Plugin Order Is Proxy Wrapping Order

MyBatis builds a proxy chain from the plugin list. Given list `[A, B]`, `B` wraps around `A`:

```text
Caller -> B.before -> A.before -> original target
Caller <- B.after  <- A.after  <- result
```

Consequently, list order and the order in which "before proceed" code executes run in opposite directions from naive sequential intuition.

Spring bean ordering mechanisms, such as `@Order` where ordered collection is supported, can influence the order interceptors are supplied. Still, inspect the final list on the factory and the execution chain rather than guessing from `@Order` numbers alone.

Ordering matters when combining plugins:

- A tenant-filtering plugin and a pagination plugin.
- Plugins altering cache keys or rewriting SQL/parameters.
- Timing plugins wrapping other plugins.
- Plugins auditing or capturing statement metadata.

If correctness depends on order, write behavioral tests covering the entire chain. Avoid multiple plugins modifying the same SQL region without a clear coordination contract.

## 7. Thread Safety and Circular Dependencies

Interceptor beans are typically reused across concurrent calls. Do not store per-request values in shared mutable fields:

```java
// Unsafe for an interceptor shared across threads.
private long startedAt;
private Object currentParameter;
```

Use local variables for per-call state. If contextual data is required, understand its lifecycle and cleanup, especially with thread pools.

Also avoid circular dependencies:

```text
SqlSessionFactory needs interceptor list
    -> interceptor needs a mapper
        -> mapper needs SqlSessionFactory
```

An interceptor calling a mapper to write its own logs can re-enter the very SQL path being intercepted, causing recursion or unintended transaction side effects.

Keep interceptor dependencies limited to independent components such as immutable config or an appropriate metrics recorder. If observation data must be persisted elsewhere, design a separate write and error-handling path rather than assuming nested mapper calls are always safe.

## 8. Registering a TypeHandler as a Spring Bean

`TypeHandler` fits when a Java type needs consistent mapping to a JDBC value. Example of a business status stored as a string code:

```java
package com.example.shop.domain;

public enum TaskStatus {
    PENDING("P"),
    DONE("D");

    private final String code;

    TaskStatus(String code) {
        this.code = code;
    }

    public String getCode() {
        return code;
    }

    public static TaskStatus fromCode(String code) {
        if (code == null) {
            return null;
        }
        for (TaskStatus status : values()) {
            if (status.code.equals(code)) {
                return status;
            }
        }
        throw new IllegalArgumentException("Invalid status code: " + code);
    }
}
```

Handler:

```java
package com.example.shop.persistence.typehandler;

import java.sql.CallableStatement;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

import com.example.shop.domain.TaskStatus;
import org.apache.ibatis.type.BaseTypeHandler;
import org.apache.ibatis.type.JdbcType;
import org.apache.ibatis.type.MappedJdbcTypes;
import org.apache.ibatis.type.MappedTypes;

@MappedTypes(TaskStatus.class)
@MappedJdbcTypes(value = JdbcType.VARCHAR, includeNullJdbcType = true)
public class TaskStatusTypeHandler extends BaseTypeHandler<TaskStatus> {

    @Override
    public void setNonNullParameter(
            PreparedStatement statement, int index,
            TaskStatus parameter, JdbcType jdbcType) throws SQLException {
        statement.setString(index, parameter.getCode());
    }

    @Override
    public TaskStatus getNullableResult(ResultSet resultSet, String columnName)
            throws SQLException {
        return TaskStatus.fromCode(resultSet.getString(columnName));
    }

    @Override
    public TaskStatus getNullableResult(ResultSet resultSet, int columnIndex)
            throws SQLException {
        return TaskStatus.fromCode(resultSet.getString(columnIndex));
    }

    @Override
    public TaskStatus getNullableResult(
            CallableStatement statement, int columnIndex) throws SQLException {
        return TaskStatus.fromCode(statement.getString(columnIndex));
    }
}
```

Register the bean in a Spring-loaded configuration class:

```java
@Bean
public TaskStatusTypeHandler taskStatusTypeHandler() {
    return new TaskStatusTypeHandler();
}
```

In the starter's eligible auto-configuration path, the `TypeHandler` bean is added to the factory's registry. Mapping annotations express which Java/JDBC types the handler serves; this is separate from `@Mapper` on query interfaces.

`includeNullJdbcType=true` assists handler selection when the registry looks up by Java type without a specific JDBC type. It does not mean Java `null` parameters are handled like normal enum values; null binding still follows MyBatis and JDBC mechanics.

Test writing `P`/`D`, reading valid codes, SQL `NULL`, and unrecognized codes. Do not silently turn invalid codes into `null` if that hides data corruption.

## 9. TypeHandler Bean vs. TypeHandler Package Scanning

Another option is:

```yaml
mybatis:
  type-handlers-package: com.example.shop.persistence.typehandler
```

Package scanning works well when handlers can be instantiated and registered via MyBatis without special Spring constructor injection.

If a handler needs a Spring-managed dependency, explicit bean declaration makes the relationship clear. Do not assume every handler discovered via package scan receives full Spring dependency injection like a normal bean.

Avoid registering the same mapping through multiple sources without knowing which instance is used. For `TypeHandler`s, duplicate registration can overwrite registry entries, which is different from an interceptor executing twice.

## 10. ConfigurationCustomizer for Core Configuration

With core configuration created by the starter on the eligible path, you can declare:

```java
package com.example.shop.config;

import org.mybatis.spring.boot.autoconfigure.ConfigurationCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class MyBatisSettingsConfig {

    @Bean
    public ConfigurationCustomizer myBatisConfigurationCustomizer() {
        return configuration -> {
            configuration.setMapUnderscoreToCamelCase(true);
            configuration.setDefaultStatementTimeout(30);
        };
    }
}
```

For simple settings, YAML is usually enough:

```yaml
mybatis:
  configuration:
    map-underscore-to-camel-case: true
    default-statement-timeout: 30
```

These two snippets illustrate two places to express settings. Do not maintain competing values in YAML and Java just to rely on override order.

If using `mybatis.config-location` to load XML, do not assume a `ConfigurationCustomizer` meant for Java configuration will always modify XML identically. Know which configuration path is active and inspect values on the final factory.

## 11. SqlSessionFactoryBeanCustomizer and DatabaseIdProvider

`SqlSessionFactoryBeanCustomizer` customizes the factory bean before it builds `SqlSessionFactory`. It fits when you need to act on factory bean properties rather than only mutating a core setting.

Read the semantics of each setter carefully: list setters such as `setPlugins` or `setMapperLocations` can replace lists already prepared. If a customizer overwrites interceptors collected automatically from Spring, the beans still exist in the context yet disappear from the factory.

Another component declared as a bean is `DatabaseIdProvider`:

```java
@Bean
public DatabaseIdProvider databaseIdProvider() {
    VendorDatabaseIdProvider provider = new VendorDatabaseIdProvider();
    Properties names = new Properties();
    names.setProperty("PostgreSQL", "postgresql");
    names.setProperty("MySQL", "mysql");
    provider.setProperties(names);
    return provider;
}
```

Provider types belong to `org.apache.ibatis.mapping`, and `Properties` belongs to `java.util`. The provider uses database vendor metadata to determine the database ID for mapped statements carrying matching `databaseId` attributes.

This is not an automatic router between multiple datasources. It selects statement variants for the configuration/factory being built.

Similarly, a custom `LanguageDriver` can be wired into the corresponding infrastructure, though you should not add a new driver if standard XML SQL or annotations already meet requirements. Every extension point needs a specific purpose and its own tests.

## 12. When the Application Creates SqlSessionFactory Manually

If declaring a factory manually, pass the required components directly to that factory:

```java
@Bean
public SqlSessionFactoryBean ordersSqlSessionFactory(
        @Qualifier("ordersDataSource") DataSource dataSource,
        @Qualifier("statementTimingInterceptor") Interceptor timingInterceptor,
        TaskStatusTypeHandler statusTypeHandler) {
    SqlSessionFactoryBean factoryBean = new SqlSessionFactoryBean();
    factoryBean.setDataSource(dataSource);
    factoryBean.setPlugins(timingInterceptor);
    factoryBean.setTypeHandlers(statusTypeHandler);
    return factoryBean;
}
```

This snippet focuses on passing components; real configuration must also load mapper XMLs, settings, and remaining parts of the orders group. Three setters alone do not make a complete factory for every application.

With multiple interceptors, pass an intentionally chosen and ordered list. With multiple factories, data-source-independent plugins may be shared, or instances/configurations separated when behavior must differ.

Do not automatically apply a plugin rewriting SQL for one database vendor to every factory if they target different database engines.

## 13. Verifying Applied Components

First, inspect the final configuration:

```java
org.apache.ibatis.session.Configuration configuration =
        sqlSessionFactory.getConfiguration();

boolean hasTimingInterceptor = configuration.getInterceptors().stream()
        .anyMatch(interceptor ->
                interceptor instanceof StatementTimingInterceptor);

assertTrue(hasTimingInterceptor);
assertTrue(configuration.getTypeHandlerRegistry()
        .hasTypeHandler(TaskStatus.class));
```

Assertions are from JUnit Jupiter. With multiple factories, select the right bean via qualifier.

However, `hasTypeHandler(TaskStatus.class)` only shows that some handler is registered for the type; it does not prove `P`/`D` code mapping uses your custom instance. A default enum handler could also make that generic check appear valid. Real data tests are required.

### 13.1. Testing Interceptors

Verify that:

- Normal queries still return accurate results.
- Lower-layer exceptions propagate properly.
- The plugin is registered exactly once as designed.
- Concurrent calls do not mix timing or parameter state.
- Metrics or logs match their documented scope.
- Multi-plugin chains have the right order and results.

To test observability, inject a controllable metrics recorder rather than asserting on raw log text. If using counters in multi-threaded tests, use thread-safe structures.

### 13.2. Testing TypeHandlers

Prepare a `VARCHAR` column with codes `P`, `D`, and `NULL`; write and read through the mapper to confirm bidirectional conversion. Include an invalid code case to verify error handling.

Do not merely call `fromCode` directly and conclude MyBatis's registry binds the handler properly to columns and parameters.

## 14. Common Mistakes

| Symptom | What to check |
|---|---|
| Interceptor bean exists, but does not run | Manual factory did not receive plugin or `@Signature` does not match |
| Log appears twice | Plugin registered through multiple sources or query actually runs multiple paths |
| Mapper fails after adding plugin | Check parameter types, return value, and `proceed` call count |
| Every query slows down after adding plugin | Inspect plugin overhead, logging, and its own synchronous work |
| Transactions stop rolling back as before | Interceptor may be swallowing or altering exceptions |
| Handler bean exists, but data still stores enum names | Check registry, specific mapping, and actual factory used by mapper |
| Circular dependency on startup | Plugin/handler depends on a mapper or service requiring the same factory |
| Only one mapper group has the plugin | Component was not applied to the other factory |
| Plugin order differs from expected | Inspect final list and proxy wrapping direction |
| YAML settings lose effect | Custom bean may be replacing or overriding bound settings |

When an error occurs while creating `sqlSessionFactory`, read the deepest root cause. A circular dependency, failing handler initialization, or invalid signature may be wrapped in an outer bean creation exception.

## 15. Principles to Follow

Register custom components as Spring beans when explicit lifecycle and dependency management are needed, and confirm the factory actually receives them. Keep each interceptor narrowly scoped, preserve results/exceptions when only observing, and never store per-request state in shared fields.

Keep one registration owner per component, control plugin order, and test both success and failure paths. When altering SQL or data type mapping, choose the right extension point and verify with real queries so a startup-clean configuration does not silently alter data behavior.