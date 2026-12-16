# Testing Bootstrap and Dependency Injection Configuration to Catch Missing Bindings

## 1. Why test the composition root?

In Clean Architecture, use cases depend on output ports; outer adapters implement those ports. When the application runs, the **composition root** wires interfaces to concrete implementations using Dependency Injection (DI).

For example, `GetOrderInteractor` needs `OrderReader`, and `JdbcOrderReader` implements that interface. If configuration forgets to register the adapter, the application may compile cleanly yet fail to start. If two implementations of the same port are registered without specifying which to choose, Spring will not know which bean to inject.

Bootstrap testing confirms that the object graph can be constructed with the real configuration. It catches wiring errors before the first request enters the system:

```mermaid
flowchart TB
    ROOT["Composition root / Spring configuration"]
    PORT["OrderReader (application output port)"]
    ADAPTER["JdbcOrderReader (adapter)"]
    USECASE["GetOrderInteractor"]
    ROOT -->|binds| PORT
    PORT -. implemented by .-> ADAPTER
    ROOT -->|constructs| USECASE
    USECASE --> PORT
```

This lesson belongs to the **Adapter Testing** chapter of module `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE`. The module focuses on separating business policies from UI, databases, and frameworks under the Dependency Rule; learners design entities, use cases, boundaries, adapters, composition roots, and dependency tests so the system remains easy to change.

After this lesson, you will be able to test Spring configuration using `ApplicationContextRunner`, detect missing or ambiguous beans, verify profile/property conditions, and distinguish bootstrap errors from database integration errors.

## 2. The composition root and dependency direction

The composition root is the place in the application that knows concrete implementations and wires them together. In Spring, this role typically resides in one or more `@Configuration` classes with `@Bean` methods.

| Component | Knows about | Responsibility |
| --- | --- | --- |
| Domain | Business rules and types | Unaware of Spring/DI |
| Application use case | Input/output ports | Depends only on interfaces |
| Adapter | Frameworks, databases, brokers | Implements ports |
| Composition root | Concrete use cases and adapters | Creates and wires the object graph |

The Dependency Rule still governs source code: the application does not import `JdbcOrderReader` to instantiate it directly. The composition root in the outer ring can import both `GetOrderInteractor` and `JdbcOrderReader`, then inject the adapter through the `OrderReader` interface.

Constructor injection makes required dependencies explicit in the constructor. If a binding is missing, the DI container fails at startup instead of leaving an object in an incomplete state.

## 3. Minimal wiring example

The examples use Java 17, Spring Boot 3, and Spring JDBC. Each code block represents a separate file.

### 3.1. Domain and application ports

```java
// example/domain/OrderId.java
package example.domain;

public record OrderId(String value) {
    public OrderId {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Invalid Order ID");
        }
    }
}
```

```java
// example/domain/Order.java
package example.domain;

public record Order(OrderId id, String status) {}
```

```java
// example/application/OrderReader.java
package example.application;

import example.domain.Order;
import example.domain.OrderId;
import java.util.Optional;

/** Output port: application needs to read orders by ID. */
public interface OrderReader {
    Optional<Order> findById(OrderId id);
}
```

```java
// example/application/GetOrderInputPort.java
package example.application;

import example.domain.Order;
import example.domain.OrderId;
import java.util.Optional;

public interface GetOrderInputPort {
    Optional<Order> find(OrderId id);
}
```

```java
// example/application/GetOrderInteractor.java
package example.application;

import example.domain.Order;
import example.domain.OrderId;
import java.util.Objects;
import java.util.Optional;

public final class GetOrderInteractor implements GetOrderInputPort {
    private final OrderReader orders;

    public GetOrderInteractor(OrderReader orders) {
        this.orders = Objects.requireNonNull(orders, "orders");
    }

    @Override
    public Optional<Order> find(OrderId id) {
        Objects.requireNonNull(id, "id");
        return orders.findById(id);
    }
}
```

The application only knows `OrderReader`. It does not need to know whether the adapter uses JDBC, JPA, or an external API.

### 3.2. Adapter implementing the output port

```java
// example/adapter/jdbc/JdbcOrderReader.java
package example.adapter.jdbc;

import example.application.OrderReader;
import example.domain.Order;
import example.domain.OrderId;
import java.util.Optional;
import java.util.Objects;
import org.springframework.jdbc.core.JdbcTemplate;

public final class JdbcOrderReader implements OrderReader {
    private static final String SQL = """
            SELECT id, status
            FROM orders
            WHERE id = ?
            """;

    private final JdbcTemplate jdbc;

    public JdbcOrderReader(JdbcTemplate jdbc) {
        this.jdbc = Objects.requireNonNull(jdbc, "jdbc");
    }

    @Override
    public Optional<Order> findById(OrderId id) {
        return jdbc.query(SQL, rs -> {
            if (!rs.next()) {
                return Optional.empty();
            }
            return Optional.of(new Order(
                    new OrderId(rs.getString("id")),
                    rs.getString("status")));
        }, id.value());
    }
}
```

The adapter depends on Spring JDBC; that is acceptable in the outer ring. The interface implemented by the adapter still belongs to the application, so source code dependencies point inward.

### 3.3. Registering bindings in the composition root

```java
// example/bootstrap/OrderModuleConfiguration.java
package example.bootstrap;

import example.adapter.jdbc.JdbcOrderReader;
import example.application.GetOrderInputPort;
import example.application.GetOrderInteractor;
import example.application.OrderReader;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;
import org.springframework.jdbc.core.JdbcTemplate;

@Configuration(proxyBeanMethods = false)
public class OrderModuleConfiguration {
    @Bean
    @Profile("!postgres")
    OrderReader orderReader(JdbcTemplate jdbcTemplate) {
        return new JdbcOrderReader(jdbcTemplate);
    }

    @Bean
    GetOrderInputPort getOrderInputPort(OrderReader orderReader) {
        return new GetOrderInteractor(orderReader);
    }
}
```

Spring resolves parameters of each `@Bean` method from the container. When no matching `JdbcTemplate` or `OrderReader` bean exists, the context cannot finish creating dependent beans.

The application can component-scan the package containing the configuration or import the configuration from another package:

```java
// example/Application.java
package example;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class Application {
    public static void main(String[] args) {
        SpringApplication.run(Application.class, args);
    }
}
```

In this example, `@SpringBootApplication` scans the root package `example` and therefore finds `example.bootstrap.OrderModuleConfiguration`. If the configuration resides outside the scanned package, add `@Import(OrderModuleConfiguration.class)` to the application class. Choose component scanning or explicit import based on module placement, and avoid registering the same configuration via both mechanisms.

## 4. Testing configuration without booting the entire application

`ApplicationContextRunner` creates a small Spring context for selected configurations, runs a callback, and closes the context. It is well suited for testing wiring, profiles, and conditional beans without starting a web server.

Tests require the `spring-boot-starter-test` dependency (or the `spring-boot-test` module with JUnit 5). To test wiring, we can supply an empty `JdbcTemplate` object; the test does not execute queries so no database connection is needed.

### 4.1. Valid bindings create all required beans

```java
// test/example/bootstrap/OrderModuleConfigurationTest.java
package example.bootstrap;

import example.application.GetOrderInputPort;
import example.application.OrderReader;
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.runner.ApplicationContextRunner;
import org.springframework.jdbc.core.JdbcTemplate;
import static org.junit.jupiter.api.Assertions.*;

class OrderModuleConfigurationTest {
    private final ApplicationContextRunner contextRunner =
            new ApplicationContextRunner()
                    .withBean(JdbcTemplate.class, JdbcTemplate::new)
                    .withUserConfiguration(OrderModuleConfiguration.class);

    @Test
    void registersOutputAdapterAndUseCase() {
        contextRunner.run(context -> {
            assertNull(context.getStartupFailure());
            assertNotNull(context.getBean(OrderReader.class));
            assertNotNull(context.getBean(GetOrderInputPort.class));
            assertEquals(1, context.getBeanNamesForType(OrderReader.class).length);
            assertEquals(1,
                    context.getBeanNamesForType(GetOrderInputPort.class).length);
        });
    }

    @Test
    void postgresProfileSelectsExactlyOneReaderBinding() {
        new ApplicationContextRunner()
                .withBean(JdbcTemplate.class, JdbcTemplate::new)
                .withInitializer(context ->
                        context.getEnvironment().setActiveProfiles("postgres"))
                .withUserConfiguration(
                        OrderModuleConfiguration.class,
                        PostgresOrderConfiguration.class)
                .run(context -> {
                    assertNull(context.getStartupFailure());
                    assertEquals(1,
                            context.getBeanNamesForType(OrderReader.class).length);
                });
    }
}
```

The test confirms that the container builds the graph and that each port has exactly one binding. It does not test SQL or database connectivity; that is the responsibility of integration tests for `JdbcOrderReader`.

### 4.2. Catching missing bindings

Create a configuration intentionally missing `OrderReader`:

```java
// test/example/bootstrap/MissingOrderReaderConfiguration.java
package example.bootstrap;

import example.application.GetOrderInputPort;
import example.application.GetOrderInteractor;
import example.application.OrderReader;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
class MissingOrderReaderConfiguration {
    @Bean
    GetOrderInputPort getOrderInputPort(OrderReader orderReader) {
        return new GetOrderInteractor(orderReader);
    }
}
```

The container must fail when it cannot find a bean for the configuration parameter:

```java
// test/example/bootstrap/MissingBindingTest.java
package example.bootstrap;

import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.runner.ApplicationContextRunner;
import org.springframework.beans.factory.NoSuchBeanDefinitionException;
import static org.junit.jupiter.api.Assertions.*;

class MissingBindingTest {
    @Test
    void reportsMissingOutputPortBindingAtStartup() {
        new ApplicationContextRunner()
                .withUserConfiguration(MissingOrderReaderConfiguration.class)
                .run(context -> {
                    Throwable failure = context.getStartupFailure();

                    assertNotNull(failure);
                    assertTrue(hasCause(
                            failure, NoSuchBeanDefinitionException.class));
                });
    }

    private static boolean hasCause(
            Throwable error, Class<? extends Throwable> expectedType) {
        for (Throwable current = error;
                current != null;
                current = current.getCause()) {
            if (expectedType.isInstance(current)) {
                return true;
            }
        }
        return false;
    }
}
```

Spring usually wraps missing-dependency errors in `UnsatisfiedDependencyException`; therefore, the test walks the cause chain to confirm the root cause is `NoSuchBeanDefinitionException`, rather than depending on error messages that can change across versions.

### 4.3. Catching ambiguous bindings

If two implementations share the same type without disambiguation, Spring reports `NoUniqueBeanDefinitionException`.

```java
// test/example/bootstrap/AmbiguousOrderReaderConfiguration.java
package example.bootstrap;

import example.application.GetOrderInputPort;
import example.application.GetOrderInteractor;
import example.application.OrderReader;
import java.util.Optional;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
class AmbiguousOrderReaderConfiguration {
    @Bean
    OrderReader liveOrderReader() {
        return id -> Optional.empty();
    }

    @Bean
    OrderReader archiveOrderReader() {
        return id -> Optional.empty();
    }

    @Bean
    GetOrderInputPort getOrderInputPort(OrderReader reader) {
        return new GetOrderInteractor(reader);
    }
}
```

```java
// test/example/bootstrap/AmbiguousBindingTest.java
package example.bootstrap;

import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.runner.ApplicationContextRunner;
import org.springframework.beans.factory.NoUniqueBeanDefinitionException;
import static org.junit.jupiter.api.Assertions.*;

class AmbiguousBindingTest {
    @Test
    void reportsMultipleCandidatesForOnePort() {
        new ApplicationContextRunner()
                .withUserConfiguration(AmbiguousOrderReaderConfiguration.class)
                .run(context -> {
                    Throwable failure = context.getStartupFailure();
                    assertNotNull(failure);
                    assertTrue(hasCause(
                            failure, NoUniqueBeanDefinitionException.class));
                });
    }

    private static boolean hasCause(
            Throwable error, Class<? extends Throwable> expectedType) {
        for (Throwable current = error;
                current != null;
                current = current.getCause()) {
            if (expectedType.isInstance(current)) return true;
        }
        return false;
    }
}
```

Fix using `@Primary` if one implementation is the default:

```java
@Bean
@Primary
OrderReader liveOrderReader() {
    return id -> Optional.empty();
}
```

The snippet above requires importing `org.springframework.context.annotation.Primary` in the configuration class.

Or use `@Qualifier` at the injection point if a use case needs a specific implementation:

```java
import org.springframework.beans.factory.annotation.Qualifier;

@Bean
GetOrderInputPort getOrderInputPort(
        @Qualifier("liveOrderReader") OrderReader reader) {
    return new GetOrderInteractor(reader);
}
```

Only add `@Primary`/`@Qualifier` when it represents a meaningful configuration choice. If two implementations represent two data sources that must be selected dynamically by business logic, define an explicit abstraction for selecting the source instead of scattering bean names.

## 5. Profiles and conditional configuration

Beans may exist only when a profile or property is active. For example, a PostgreSQL adapter is registered only under the `postgres` profile:

```java
// example/bootstrap/PostgresOrderConfiguration.java
package example.bootstrap;

import example.adapter.jdbc.JdbcOrderReader;
import example.application.OrderReader;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;
import org.springframework.jdbc.core.JdbcTemplate;

@Configuration(proxyBeanMethods = false)
@Profile("postgres")
class PostgresOrderConfiguration {
    @Bean
    OrderReader orderReader(JdbcTemplate jdbcTemplate) {
        return new JdbcOrderReader(jdbcTemplate);
    }
}
```

This is the configuration for the `postgres` profile; the default binding in `OrderModuleConfiguration` only activates when this profile is inactive (`@Profile("!postgres")`). Thus, each profile has exactly one binding. If a test does not activate the profile, the PostgreSQL bean is not registered. Use `ApplicationContextRunner.withPropertyValues(...)` to test properties; for profiles, activate the corresponding profile or use `@ActiveProfiles` in Spring tests. Always test enabled, disabled, and production-like configurations.

With `@ConditionalOnProperty`, test the enabled value, disabled value, and the case where the property is omitted. Never let an optional property accidentally disable a mandatory adapter without a startup check.

## 6. Other bootstrap failures to catch

| Error | Symptom | How to check/fix |
| --- | --- | --- |
| Missing bean | `NoSuchBeanDefinitionException` in cause chain | Test that every required port has a binding |
| Multiple beans of same type | `NoUniqueBeanDefinitionException` | `@Primary`, `@Qualifier`, or an adapter-selection abstraction |
| Dependency cycle | Context reports circular reference/bean currently in creation | Split responsibilities, invert via port, or introduce an orchestrating use case |
| Wrong profile/property | Bean absent in the target environment | Test actual profile/property matrix |
| Missing connection configuration | `DataSource`/client fails to initialize | Verify properties and secret injection in appropriate bootstrap tests |
| Scope mismatch | Singleton holds reference to request-scoped bean | Use scoped proxy/provider or redesign lifecycle |
| Duplicate registration | Bean created twice or unpredictable configuration | Choose clear component scanning or explicit `@Bean`/`@Import` |

Do not use `@Lazy` to mask missing required dependencies. Lazy initialization can defer failures until the first request; for mandatory bindings, failing fast at startup is much easier to operate.

## 7. Distinguishing bootstrap tests from adapter integration tests

| Test type | Question | Scope |
| --- | --- | --- |
| Bootstrap/configuration test | Can the object graph be built and do ports have proper bindings? | Small Spring context, no database calls needed |
| Adapter integration test | Does the adapter communicate properly with external systems? | JDBC with test database, HTTP client with mock server |
| End-to-end test | Does the flow from entry point to infrastructure work together? | Running application with production-like configuration |

The `OrderModuleConfigurationTest` example using `new JdbcTemplate()` only verifies wiring. To test `JdbcOrderReader`, use a test database (such as Testcontainers or a compatible embedded database), create schema and data, and verify:

1. An existing ID returns the expected `Order`.
2. A missing ID returns `Optional.empty()`.
3. SQL errors are handled according to contract.
4. A real `DataSource` configuration can initialize.

There is no need to run every test through a full Spring Boot context. Keep bootstrap tests small so binding errors are pinpointed fast; run integration tests at the exact adapter being verified.

## 8. Dependency Injection testing checklist

1. Does every required output port have exactly one binding in the production configuration?
2. Are use cases instantiated via constructor injection?
3. Is the composition root the only place aware of concrete implementations to wire?
4. Is there a test that initializes the module configuration and retrieves input ports?
5. Is there a test confirming that missing bindings fail context startup?
6. Are multiple candidates of the same type tested with an explicit selection strategy?
7. Are profile/property conditions tested both enabled and disabled?
8. Are dependency cycles and scope mismatches caught?
9. Do separate adapter integration tests verify that databases/clients actually work?
10. Do tests use production-like configuration without accidentally replacing mandatory adapters with mocks?

## 9. Self-assessment exercises

**Exercise A — Missing binding.** `GetOrderInteractor` requires `OrderReader`, but the composition root only registers the use case. How will the context react and what should the test assert?

*Hint:* The context fails to start; assert that `startupFailure` has a `NoSuchBeanDefinitionException` cause.

**Exercise B — Two adapters.** The application has `JdbcOrderReader` and `CachedOrderReader`, both implementing `OrderReader`. How do you select an implementation?

*Hint:* Use `@Primary` for the default or `@Qualifier` at the injection point. If selection depends dynamically on request/context, design a domain-meaningful port or factory.

**Exercise C — Profile.** An adapter only exists under the `postgres` profile; tests pass locally, but production does not enable the profile. What needs to be verified?

*Hint:* Test the configuration under the production profile and verify that all mandatory ports have bindings.

**Exercise D — Test classification.** A context test constructs `JdbcOrderReader`, yet the database is not running. What does that test prove?

*Hint:* It proves the DI graph can be constructed; it does not prove SQL, schema, credentials, or database connectivity work.

## 10. Key takeaway

**Bootstrap tests protect the application's object graph.** The composition root binds application ports to concrete adapters; constructor injection makes required dependencies explicit and allows Spring to detect missing or ambiguous bindings as soon as the context is created.

Use `ApplicationContextRunner` to test small configurations, including valid bindings, missing beans, multiple candidates, and profile/property conditions. Keep wiring tests separate from adapter integration tests: being able to construct a bean does not mean the database works. By testing the right boundary, configuration mistakes are caught early while the application remains independent of the DI framework per the Dependency Rule.
