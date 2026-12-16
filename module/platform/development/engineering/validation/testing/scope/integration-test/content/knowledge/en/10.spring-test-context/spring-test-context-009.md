# Diagnosing Missing Beans, Duplicate Beans, and Configuration Mismatches

## 1. When an Integration Test Fails Before It Even Runs

In the **Spring TestContext** chapter of the `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` module, learners design integration tests to verify real interactions across API, service, database, messaging, and external dependencies. JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation produce stable CI suites. Yet before a single assertion runs, Spring must assemble an **`ApplicationContext`** with the right beans, profiles, properties, and connections required by the test.

For example, a `@SpringBootTest` aims to verify order creation across `OrderController → OrderService → OrderRepository → PostgreSQL`. If Spring reports:

```text
Failed to load ApplicationContext
Caused by: UnsatisfiedDependencyException:
  Error creating bean with name 'orderController'
Caused by: NoSuchBeanDefinitionException:
  No qualifying bean of type 'OrderService' available
```

The test **has not verified** the ordering flow. The failure lies in building the context: no matching `OrderService` bean exists to inject into the controller. Editing assertions, extending Testcontainers timeouts, or wiping the database will not fix this.

Another failure occurs when the context finds **two** implementations:

```text
UnsatisfiedDependencyException:
  Error creating bean with name 'checkoutService'
Caused by: NoUniqueBeanDefinitionException:
  No qualifying bean of type 'PaymentGateway' available:
  expected single matching bean but found 2:
  remotePaymentGateway,stubPaymentGateway
```

And some failures are neither missing nor duplicate beans:

```text
BeanCreationException: Error creating bean with name 'dataSource'
Caused by: ... Cannot connect to PostgreSQL
```

These three failures demand different responses. **Systematic diagnosis starts by identifying the phase where Spring failed, the deepest meaningful error type, and the effective configuration of that run.**

## 2. How ApplicationContext Forms in Tests

Spring TestContext builds the environment from metadata sources such as `@SpringBootTest`, `@ContextConfiguration`, `@WebMvcTest`, or `@DataJpaTest`, along with active profiles, property sources, config classes, auto-configuration, and test bean overrides.

```mermaid
flowchart TD
    A["JUnit selects test class"] --> B["Spring TestContext locates configuration"]
    B --> C["Resolve active profiles and property sources"]
    C --> D["Scan / import / auto-configuration"]
    D --> E["Evaluate @Profile, @Conditional..."]
    E --> F["Register BeanDefinitions"]
    F --> G{"Resolve dependency by type / qualifier"}
    G -->|0 beans| H["Missing bean"]
    G -->|Multiple unresolved beans| I["Duplicate candidates by type"]
    G -->|1 matching bean| J["Instantiate bean / inject / post-process"]
    J --> K{"Initialization succeeded?"}
    K -->|No| L["BeanCreation / connectivity / property binding"]
    K -->|Yes| M["Test body and assertions run"]
```

Notably, "having a `@Service` class in the repository" **does not guarantee** it becomes a bean in the test. It might sit outside component scan, be excluded by a test slice, be gated off by `@Profile`, or fail a `@ConditionalOnProperty` check.

Conversely, "having one bean of that type on paper" is not automatically sufficient: the bean can still fail in its constructor, lack another dependency, fail configuration property binding, or fail connecting to a database at startup.

### 2.1. Three Layers of Questions to Separate

| Layer | Question | Example |
| --- | --- | --- |
| **Registration** | Did Spring create the expected `BeanDefinition`? | `OrderService` outside scan, profile inactive, config excluded by slice. |
| **Selection** | Is there a single matching candidate by type, name/qualifier, generics, or primary? | Two `PaymentGateway` beans active while constructor expects one. |
| **Initialization / operation** | Did the selected bean instantiate and connect to its dependencies? | `DataSource` has a `BeanDefinition` yet cannot reach PostgreSQL; Flyway fails. |

Simply putting `@Autowired` on another field does not solve registration or initialization defects. Identify **why Spring sees or does not see the bean in that specific test environment**.

## 3. Start from the Exception Chain, Not Speculation

The message "Failed to load ApplicationContext" is usually just a **wrapper**. Read top-down to identify which bean was impacted, then find the deepest **meaningful** `Caused by`.

| Error type | Common meaning | Clues to inspect |
| --- | --- | --- |
| `NoSuchBeanDefinitionException` | No bean matches the injection criteria | Scanning, imports, profiles, conditions, slices, qualifiers, bean names. |
| `UnsatisfiedDependencyException` | Cannot supply a dependency for constructor/method/field | Inspect the bean being created and its deeper cause; often wraps missing or duplicate beans. |
| `NoUniqueBeanDefinitionException` | Multiple candidates match by type with no unambiguous winner | Bean names, `@Primary`, `@Qualifier`, active profiles, test configuration. |
| `BeanDefinitionOverrideException` | Two `BeanDefinition`s share **the same name** when overriding is disallowed | `@Bean` names, component names, overriding test config, duplicate configs. |
| `BeanCreationException` | Bean was registered, yet failed instantiation | Factory method, constructor, property binding, init method, network/database. |
| `BeanCurrentlyInCreationException` | Commonly circular dependencies or bean creation re-entry | Constructor injection chain, service dependency design. |
| `ConfigurationPropertiesBindException` or binding failure inside `BeanCreationException` | Property fails to bind into configuration object | Key, data type, value, validation, profile/property sources. |
| `ApplicationContext failure threshold exceeded` | Framework recorded context failure for this config and stopped retrying | Locate the **very first failure** in logs; this line is usually downstream fallout. |

Exception names and formatting vary by Spring Framework/Spring Boot version. For example, JUnit sometimes reports `ParameterResolutionException` when an extension cannot supply a test constructor dependency; read deeper causes to tell injection issues apart from test setup defects.

### 3.1. Turning Logs into a Testable Hypothesis

One analytical path:

```text
Failed to load ApplicationContext
  ↓
Error creating bean 'orderController'
  ↓
constructor parameter 0: OrderService
  ↓
No qualifying bean of type OrderService
  ↓
Hypotheses to check:
  1. Test slice loads only the controller?
  2. Service sits outside component scan?
  3. Service requires an unactivated profile/condition?
  4. Bean excluded by test config or @Import?
```

Before editing code, record **the test class, test annotations, active profiles, property sources, and the first error**. Those usually pinpoint where to investigate.

## 4. Diagnosing Missing Beans: Why Did Spring Not Register a Candidate?

### 4.1. Bean Sits Outside Component Scan

Suppose the main application class lives in package `com.example.orders`:

```java
package com.example.orders;

@SpringBootApplication
public class OrdersApplication {
}
```

By default, component scanning starts from the configuration class's package and its subpackages. If `PaymentAdapter` lives in `com.example.sharedpayments` with no import/scan configuration, Spring may **not automatically register** that adapter.

Intentional fixes:

- Move the bean under the scanned package hierarchy if project structure agrees.
- Add `@Import(PaymentAdapterConfiguration.class)` or import the configuration declaring the bean explicitly.
- Configure `scanBasePackages` or `@ComponentScan` when the project genuinely needs multi-package scanning and understands the risk of pulling extra beans.

**Never** widen scanning to the entire company namespace just to make one test pass: that can drag in unrelated production adapters, trigger duplicate beans, or cause tests to hit external dependencies unexpectedly.

### 4.2. Test Slices Intentionally Omit the Rest of the Application

`@WebMvcTest` and `@DataJpaTest` are designed to load only configuration matching their testing target. When a controller depends on a service, the HTTP slice test will not include that service:

```java
@WebMvcTest(OrderController.class)
class OrderControllerWebTest {

    @Autowired MockMvc mvc;

    // For Spring Framework 6.2+ and test stacks supporting @MockitoBean:
    @MockitoBean OrderService orderService;

    @Test
    void rejectsMalformedRequestBody() throws Exception {
        mvc.perform(post("/api/orders")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{"))
                .andExpect(status().isBadRequest());
    }
}
```

This example assumes `OrderController` exposes a JSON endpoint with matching validation/error mapping; imports are omitted for brevity. In older Spring Boot versions, `@MockBean` serves as the counterpart; check the API supported by your project's Framework/Boot version.

**Why is mocking appropriate here?** The test goal is the HTTP response for invalid payloads; Spring does not need real `OrderService` or PostgreSQL. The mock satisfies the controller's constructor within the slice.

**Yet if the requirement is "`POST /api/orders` actually persists an order into PostgreSQL,"** `@WebMvcTest` with a mocked service does not provide enough evidence. Build a test using real services and adapters, such as `@SpringBootTest(webEnvironment = RANDOM_PORT)` with PostgreSQL Testcontainers and DB state assertions.

> A missing bean due to a **test slice** is a scoping choice; a missing bean due to **broken application wiring** is an integration bug. Do not apply the same fix to both.

### 4.3. `@Profile` Mismatch

Example:

```java
@Service
@Profile("payments-real")
class HttpPaymentGateway implements PaymentGateway {
    // Calls real provider.
}
```

If a test activates only `@ActiveProfiles("it")`, the bean above is skipped. You can provide a test-environment implementation:

```java
@Service
@Profile("payments-stub")
class StubPaymentGateway implements PaymentGateway {
    // Returns controlled results.
}

@SpringBootTest
@ActiveProfiles({"it", "payments-stub"})
class OrderApplicationIT {
    // Boots with stub per test policy.
}
```

However, both `payments-real` and `payments-stub` profiles could accidentally be active simultaneously under misconfiguration. Then two beans of the same type exist and raise `NoUniqueBeanDefinitionException`. Design mutually exclusive profiles, state policies clearly, or use conditions selecting implementations without conflicting states.

### 4.4. `@ConditionalOnProperty` Mismatch

Clear configuration example:

```java
@Configuration(proxyBeanMethods = false)
class PaymentGatewayConfiguration {

    @Bean
    @ConditionalOnProperty(
        prefix = "payments",
        name = "adapter",
        havingValue = "stub"
    )
    PaymentGateway stubPaymentGateway() {
        return new StubPaymentGateway();
    }

    @Bean
    @ConditionalOnProperty(
        prefix = "payments",
        name = "adapter",
        havingValue = "http"
    )
    PaymentGateway httpPaymentGateway(
            PaymentHttpClient httpClient) {
        return new HttpPaymentGateway(httpClient);
    }
}
```

If `payments.adapter` is unset or has a value other than `stub`/`http`, **no `PaymentGateway` bean** is registered. The test must explicitly pick a mode:

```java
@SpringBootTest(
    properties = "payments.adapter=stub"
)
class PaymentCoordinatorIT {
    // Conditionally selects only the stub adapter.
}
```

This snippet assumes `PaymentGateway`, `StubPaymentGateway`, `HttpPaymentGateway`, and `PaymentHttpClient` exist; it illustrates conditional bean registration. If the application fails to import/scan `PaymentGatewayConfiguration`, setting the property alone **is not enough** to create the bean; verify both the configuration source and its conditions.

Never blindly add `matchIfMissing = true` just to make a test pass. Doing so could cause production to pick the stub when an essential property is missing. When production requires explicit configuration, fail-fast is usually safer.

### 4.5. Generics and Qualifiers Can Also Cause "Missing Bean"

Spring resolves dependencies using **generic types**, qualifiers, and other metadata—not just raw interface names. For instance, a `Handler<OrderCreated>` bean is not a candidate for `Handler<PaymentCaptured>`.

Additionally:

```java
CheckoutService(
        @Qualifier("priorityPaymentGateway")
        PaymentGateway gateway) {
    this.gateway = gateway;
}
```

If only a bean named `standardPaymentGateway` exists, the error reports no bean **matching the qualifier**, even though a `PaymentGateway` bean exists in the context. Compare the exact **type, generics, qualifier, and bean name** requested.

## 5. Diagnosing Multiple Beans: Duplicate Candidates vs. Duplicate Names

### 5.1. Two Implementations of the Same Type Cause `NoUniqueBeanDefinitionException`

Example:

```java
interface NotificationSender {
    void send(String orderId);
}

@Component("emailNotificationSender")
class EmailNotificationSender implements NotificationSender {
    public void send(String orderId) { /* ... */ }
}

@Component("smsNotificationSender")
class SmsNotificationSender implements NotificationSender {
    public void send(String orderId) { /* ... */ }
}

@Service
class OrderNotifier {
    OrderNotifier(NotificationSender sender) {
        // Ambiguous whether to pick email or sms.
    }
}
```

When both adapters are scanned, a constructor taking a single `NotificationSender` is ambiguous.

**The fix depends on business intent:**

- If the use case must send **email**, inject the exact bean with `@Qualifier("emailNotificationSender")`.
- If a genuine default exists, mark exactly one bean with `@Primary`. Be mindful of what happens when adding future implementations.
- If **both email and SMS** are needed, inject `List<NotificationSender>` or `Map<String, NotificationSender>` and implement explicit selection/iteration logic.
- If the two implementations belong to different environments, use mutually exclusive profiles or conditions so they are never active together.

Example resolution with a qualifier:

```java
@Service
class OrderNotifier {
    private final NotificationSender sender;

    OrderNotifier(
            @Qualifier("emailNotificationSender")
            NotificationSender sender) {
        this.sender = sender;
    }

    void notifyOrder(String orderId) {
        sender.send(orderId);
    }
}
```

Do not apply `@Primary` casually when business logic requires choosing providers by use case; `@Primary` sets a global default across injection points and can mask routing bugs.

### 5.2. Duplicate Bean Names Cause `BeanDefinitionOverrideException`

This error **differs** from two beans sharing a type. Suppose production defines:

```java
@Configuration
class PaymentConfig {
    @Bean("paymentGateway")
    PaymentGateway paymentGateway() {
        return new RemotePaymentGateway();
    }
}
```

And a test also imports:

```java
@TestConfiguration
class PaymentTestConfig {
    @Bean("paymentGateway")
    PaymentGateway paymentGateway() {
        return new StubPaymentGateway();
    }
}
```

When both configurations register and bean definition overriding is disabled, Spring raises `BeanDefinitionOverrideException`. Here `@Primary` **does not** resolve two definitions sharing the same name, because the collision occurs during registration.

Fixes:

1. Inspect both `BeanDefinition` sources declaring the name `paymentGateway`.
2. If replacing a production bean in a test, use an **intentional test bean override mechanism**, such as `@MockitoBean` when aligned with the goal.
3. If both beans should coexist, give them distinct names and select via `@Qualifier`/`@Primary` per design.
4. If only one bean should exist per environment, use clear profiles/conditions to prevent registering two definitions.

Never enable `spring.main.allow-bean-definition-overriding=true` simply to "silence the error" without understanding which bean wins. Silent overriding can leave integration tests exercising a stub while production uses the real adapter.

## 6. `@TestConfiguration`, `@Import`, and Bean Overrides in Tests

`@TestConfiguration` supplies test-supporting beans or configuration. A top-level `@TestConfiguration` class typically needs **explicit importing** where used, whereas a nested static test configuration can be picked up by Spring Boot's test support rules.

Suppose a test wants to replace an **external service** with a controllable fake while keeping real repositories and PostgreSQL:

```java
@SpringBootTest
@Import(PaymentStubConfiguration.class)
class CreateOrderIntegrationIT {
    // Create-order flow still needs real service and real DB.
}

@TestConfiguration(proxyBeanMethods = false)
class PaymentStubConfiguration {
    @Bean
    @Primary
    PaymentGateway predictablePaymentGateway() {
        return new StubPaymentGateway();
    }
}
```

This example assumes the production `PaymentGateway` bean has a **different name** than `predictablePaymentGateway` to avoid name collisions. `@Primary` gives Spring a default candidate when multiple beans of that type exist. If the production adapter opens network connections during initialization, adding `@Primary` **does not stop** the production bean from initializing or dialing out; in that case, exclude the production bean via profiles/conditions or an explicit override mechanism.

### 6.1. When to Use `@MockitoBean`?

With Spring Framework versions supporting `@MockitoBean` (and matching Spring Boot):

```java
@SpringBootTest
class CreateOrderIntegrationIT {

    @MockitoBean
    PaymentGateway paymentGateway;

    @Autowired OrderService orderService;

    // Configure Mockito behavior for a specific scenario,
    // then assert OrderService side effects across other real adapters.
}
```

When a single matching bean exists, `@MockitoBean` replaces it with a mock; when none exists, depending on strategy it may register a new bean. When multiple candidates exist, target the exact bean via name/qualifier. Older Spring Boot versions use `@MockBean`, which is deprecated in newer releases. Always match the API actually provided by your repository's dependencies.

**Evidence limits:** if you aim to verify the real HTTP client, repository, or Kafka publisher, mocking that adapter itself strips out the critical integration boundary. Mocking fits only dependencies **outside the scope** of the defined scenario.

### 6.2. `@Primary`, `@Qualifier`, and Overrides Are Not Equivalent

| Mechanism | What problem does it solve? | What does it not solve? |
| --- | --- | --- |
| `@Qualifier` | Disambiguates which dependency to inject at a consumption point | Does not create missing beans or fix broken initialization config. |
| `@Primary` | Marks a default when multiple matching candidates exist | Does not remove duplicate-name `BeanDefinition`s or prevent other beans from initializing. |
| `@Profile`/`@Conditional...` | Selects which beans register per environment/config | Still requires matching properties/profiles and scanned/imported config. |
| `@Import` | Brings a specific configuration/class into the context | Can cause collisions if imported without checking existing config. |
| `@MockitoBean`/test override | Replaces or adds a mock in tests per strategy | Cannot verify real behavior of the mocked bean. |
| `@DirtiesContext` | Forces context recreation when needed | Does not fix broken scans, qualifiers, conditions, or bean definitions. |

## 7. Configuration Mismatches: Profiles, Properties, and Connection Sources

An application context may register the right beans yet run with the **wrong configuration**, for example:

- Test expects PostgreSQL Testcontainers, yet `spring.datasource.url` points to H2 or an external DB.
- Kafka consumer test expects a dynamic bootstrap URL, yet old config points to `localhost:9092`.
- Test enables profile `it`, yet `payment.adapter=real` is overridden by a higher-priority source.
- `@ConditionalOnProperty` requires `feature.outbox.enabled=true`, which the test omitted.
- `@ConfigurationProperties` fails to bind due to renamed keys or wrong value types.

### 7.1. Checking `application-it.yml` Alone Is Not Enough

Property sources can originate from `@SpringBootTest(properties=...)`, `@TestPropertySource`, system properties, environment variables, profile configs, `@DynamicPropertySource`, and other test hooks. Spring enforces precedence rules across sources; `@DynamicPropertySource` takes high precedence over `@TestPropertySource` in Spring TestContext.

Instead of asking "which file declared it?", ask **"what is the effective value at context creation time and which source supplied it?"**. For non-sensitive details, log hosts/ports, active profiles, and config source names in diagnostic output. Never log passwords, secrets, connection URLs embedding tokens, or customer payloads.

### 7.2. Connecting PostgreSQL Testcontainers via `@DynamicPropertySource`

This illustrative test skeleton uses **JUnit 5, Spring Boot, and Testcontainers**; application and table names are assumed:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.core.env.Environment;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest
@ActiveProfiles("it")
@Testcontainers
class PersistenceContextWiringIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void postgresProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired ApplicationContext context;
    @Autowired Environment environment;
    @Autowired JdbcTemplate jdbc;

    @Test
    void contextUsesExpectedProfilesAndRealPostgres() {
        assertThat(environment.getActiveProfiles()).contains("it");
        assertThat(context.containsBean("dataSource")).isTrue();
        Integer result = jdbc.queryForObject(
                "select 1", Integer.class
        );
        assertThat(result).isEqualTo(1);
    }
}
```

This test proves the context loads, the datasource bean exists, and a SQL query runs against the test-configured datasource. To confirm it is **genuinely** the target PostgreSQL container, add a PostgreSQL-specific query or inspect secret-masked connection metadata; `select 1` alone does not distinguish PostgreSQL from another engine.

The code assumes Spring Boot Test, Spring JDBC, PostgreSQL driver, Testcontainers JUnit Jupiter/PostgreSQL, Docker, and a loadable application context. `@SpringBootTest` loads the full application under current configuration; if the app requires additional Kafka/HTTP beans, supply those dependencies or use a narrower slice matching the goal.

Note: with a real HTTP server via `@SpringBootTest(webEnvironment = RANDOM_PORT)`, requests run on a separate thread; `@Transactional` on a test method does not roll back server-thread transactions. When verifying commits, read data after requests finish and clean up fixtures explicitly.

### 7.3. Spring Boot Misconfiguration Does Not Mean the Container Failed

Example:

```text
PostgreSQL container: running, accepts connections
Spring application: Failed to configure a DataSource
Root cause: spring.datasource.url property was not supplied to context
```

This is a **configuration wiring** error between Testcontainers and Spring, not a dead PostgreSQL process. Check whether `@DynamicPropertySource` sits on the right test class, whether the method is `static`, whether the container is declared properly, and whether another config/profile overrides or disables the datasource.

Conversely, if Spring receives the JDBC URL yet Docker/host networking fails or authentication rejects it, inspect container logs, mapped ports, credentials, and the JDBC driver stack trace.

## 8. Reading the Condition Evaluation Report When Auto-Configuration Skips

When Spring Boot creates a context, many auto-configuration classes toggle on or off based on classpath, present beans, properties, or web application type. For instance, datasource auto-configuration skips if dependencies are missing or a replacement bean already exists.

**Positive and negative matches** in the Condition Evaluation Report answer "why didn't Spring create that bean?" instead of guessing.

In tests, you can enable diagnostic logging during investigation:

```java
@SpringBootTest(properties = {
    "debug=true",
    "logging.level.org.springframework.context.annotation=DEBUG",
    "logging.level.org.springframework.beans.factory.support=DEBUG"
})
class ContextDiagnosisIT {
    // Enable verbose logging only when actively investigating.
}
```

`debug=true` in Spring Boot prints condition evaluation details at startup. Detail and formatting vary by version; read conditions affecting the missing bean, such as:

```text
PaymentGatewayAutoConfiguration:
  Did not match:
    - @ConditionalOnProperty(payments.adapter=real)
      found different value 'stub'
```

This is a **log-format illustration**, not exact output of a specific Spring release. If a test loads the wrong slice, the report can also reveal that the auto-configuration was never imported.

Do not leave `TRACE/DEBUG` enabled globally across CI runs: logs become huge and risk exposing sensitive config. Use verbose logs in dedicated diagnostic runs and attach filtered artifacts.

### 8.1. Inspecting `BeanDefinition`s Once a Context Starts

If the context **did start**, a small test can verify how many matching beans exist:

```java
@Autowired ApplicationContext context;

@Test
void hasOnePersistencePort() {
    String[] names =
            context.getBeanNamesForType(OrderPersistencePort.class);

    assertThat(names).hasSize(1);
    // Then verify real adapter behavior against PostgreSQL.
}
```

This assumes `OrderPersistencePort` is a real interface in the application. **If the context failed before the test body**, the code above will not execute; inspect exception/condition reports or use a smaller test context. Beans may be Spring proxies; avoid relying solely on `bean.getClass() == JpaOrderAdapter.class`, as runtime classes can be proxies.

### 8.2. Using `ApplicationContextRunner` to Isolate a Configuration Condition

Spring Boot includes `ApplicationContextRunner` in its test library to verify configuration conditions independently of the full application:

```java
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.runner.ApplicationContextRunner;

import static org.assertj.core.api.Assertions.assertThat;

class PaymentGatewayConditionsTest {

    private final ApplicationContextRunner runner =
            new ApplicationContextRunner()
                    .withUserConfiguration(PaymentGatewayConfiguration.class);

    @Test
    void registersStubOnlyWhenSelected() {
        runner.withPropertyValues("payments.adapter=stub")
                .run(context -> {
                    assertThat(context).hasSingleBean(PaymentGateway.class);
                    assertThat(context).hasBean("stubPaymentGateway");
                });
    }

    @Test
    void reportsMissingGatewayWithoutMode() {
        runner.run(context -> {
            assertThat(context)
                    .doesNotHaveBean(PaymentGateway.class);
        });
    }
}
```

This example builds on `PaymentGatewayConfiguration` above, supplying any required dependencies via the runner. It proves **bean-registration conditions**, without replacing real HTTP, PostgreSQL, or Kafka integration tests. For diagnosing configuration-driven startup failures, it is far faster and less noisy than booting the entire application.

## 9. Context Caching Can Make Failures Appear "Only in Full Suite Runs"

Spring TestContext **caches `ApplicationContext` instances** to reduce startup overhead. Cache keys depend on test configuration elements such as config classes, active profiles, property sources, context customizers, and bean overrides. Two tests with equivalent configs share a context; mutating state inside an initialized bean affects subsequent tests.

Typical symptoms:

- A test passes alone, yet running after another test misses a bean or reads stale data.
- A test alters a property or singleton state at runtime and assumes Spring rebuilds the context automatically.
- Two classes inherit a shared `@DynamicPropertySource` while pointing to different containers or dynamic ports.
- Inconsistent `@MockBean`/`@MockitoBean` or `@TestConfiguration` splits contexts into many variants, slowing the suite or confusing readers about scope.

**Approach:** separate immutable context configuration from mutable data requiring resets. Active profile or property changes **declared in test metadata** yield distinct context configs; mutating a system property after a context is cached is not equivalent to changing test configuration from the start.

`@DirtiesContext` forces Spring to mark a context for closing and rebuilding next time. It is helpful when tests genuinely alter config/state that cannot be safely reset, yet overusing it slows suites and can mask fixture/bean-state isolation issues.

With inherited `@DynamicPropertySource` across test classes needing different values, check caching/dynamic-property strategies; when contexts cannot be safely shared, separate configurations or apply `@DirtiesContext` deliberately.

### 9.1. Spring Context Cache Differs from Data Isolation

Sharing an `ApplicationContext` does not permit sharing business data. PostgreSQL rows, Redis keys, Kafka topics, HTTP stub state, and mutable singletons must be isolated/reset per suite rules. A test with valid bean wiring can still fail due to leftover data from another test; never slap on `@DirtiesContext` when the contamination lives in uncleaned external data.

## 10. Step-by-Step Diagnostic Workflow for CI and Local Machines

### Step 1 — Capture Initial Evidence

Record test class name, commit, Spring Framework/Boot version, JUnit version, profiles, CI environment details, and the full exception chain. One setup error can fail dozens of tests sharing that context; do not treat them as independent business bugs right away.

### Step 2 — Identify Which Context Type the Test Builds

Read annotations on the test class and base classes: `@SpringBootTest`, `@WebMvcTest`, `@DataJpaTest`, `@ContextConfiguration`, `@ActiveProfiles`, `@TestPropertySource`, `@Import`, `@MockitoBean`/`@MockBean`. Check for nested `@TestConfiguration` classes.

### Step 3 — Find the Deepest Failing Dependency

For `UnsatisfiedDependencyException`, trace down to `NoSuchBeanDefinitionException`, `NoUniqueBeanDefinitionException`, or `BeanCreationException`. Record the bean under construction, constructor parameter index, requested type/generics/qualifier, and listed bean names.

### Step 4 — Inspect Bean Registration Sources

Does the class carry `@Component`/`@Service`/`@Repository` or `@Bean`? Is its package scanned? Is its configuration imported? Does the test slice exclude it? Is it blocked by `@Profile` or `@Conditional...`?

### Step 5 — With Multiple Beans, Separate Type vs. Name Collisions

Two candidates implementing the same interface require checking `@Qualifier`/`@Primary`/profiles. Two `BeanDefinition`s sharing a name require checking declaration sources and override settings. Never toggle a global flag to silence bean collisions.

### Step 6 — Verify Effective Properties and Real Dependencies

Inspect active profiles, property sources, and condition evaluation. With Testcontainers, fetch dynamic URLs/ports via container APIs; if Spring cannot connect, inspect PostgreSQL, Kafka, Redis logs and mapped ports. Keep secrets out of reports.

### Step 7 — Fix at the Narrowest Level That Preserves the Goal

If a test checks only HTTP mappings, mocking the service in `@WebMvcTest` is fine. If an integration test needs a real DB, never mock the repository; fix wiring/config so Spring uses real adapters and datasources. Keep the failing test as regression evidence when the root cause was a real config/bean bug.

### Step 8 — Re-Run and Verify Meaningful Assertions

Successful context startup is only a prerequisite. Verify real behavior next: API conforms to contract, database persists rows, messages are processed, and transactions roll back properly. Check JUnit reports for actual executed test counts; "BUILD SUCCESSFUL" does not guarantee every relevant test ran.

## 11. Error → Investigation → Targeted Fix Matrix

| Specific symptom | Primary suspicion | Focused fix |
| --- | --- | --- |
| `@WebMvcTest` missing `OrderService` | Slice does not register services | Mock service if testing MVC only; switch to `@SpringBootTest` if testing full flow. |
| `@SpringBootTest` misses adapter outside package | Missing component scan or config import | Adjust package/`@Import`/scanning deliberately. |
| Class has `@Service`, yet bean is missing | Profile/conditional/generic/qualifier mismatch | Check active profiles, property/condition report, and requested type. |
| `NoUniqueBeanDefinitionException` lists two payment gateways | Both implementations active | Use `@Qualifier`/`@Primary` or mutually exclusive profiles/conditions. |
| `BeanDefinitionOverrideException` | Duplicate **bean name** | Remove duplicate registration or use intentional test overrides; `@Primary` does not fix this. |
| `BeanCreationException` on `dataSource` | Wrong URL/credentials/network/driver/config | Check Testcontainers URL, effective properties, DB logs. |
| `BeanCreationException` on Flyway | Broken migration or schema | Inspect migration versions, DB schema, SQL errors. |
| `ConfigurationPropertiesBindException` | Invalid property key, data type, or validation | Fix property and test binding under the matching profile. |
| `ApplicationContext failure threshold exceeded` | Context already failed earlier | Find and analyze the **first exception**, not just the threshold message. |
| Fails only when running multiple classes | Mutable singleton, context reuse, shared fixtures | Reset state, isolate data; use `@DirtiesContext` only if necessary. |
| Bean proxy runtime class differs from implementation class | Spring AOP/transaction/security proxy | Verify behavior and bean type/definitions rather than comparing classes with `==`. |

## 12. Anti-Patterns That Turn Integration Tests into False Greens

1. **Mocking every missing bean.** Gets the context to boot while hiding broken production wiring. Mock only out-of-scope dependencies.
2. **Enabling global bean overriding.** Silently swaps a real bean for a same-named stub without the author realizing.
3. **Putting `@Primary` on every test bean.** When two providers must be chosen by business logic, primary can mask routing mistakes.
4. **Over-broad component scanning.** Pulls in unwanted real services/clients, potentially dialing external endpoints.
5. **Using `@DirtiesContext` to fix fixture leaks.** New contexts do not delete leftover PostgreSQL rows, Redis keys, or Kafka events.
6. **Assuming `@SpringBootTest` means every adapter runs for real.** Test configs can still swap beans, datasources, or profiles.
7. **Testing only that context "loads" and claiming the use case works.** Context startup proves nothing about SQL, HTTP, events, or rollbacks.
8. **Increasing Testcontainers timeouts when a bean is unregistered.** Missing beans are Spring config issues; fix the root cause instead of waiting longer.
9. **Ignoring the first failure in CI logs.** Later tests sharing the context often just report threshold errors masking the real failure.
10. **Dumping the entire `Environment` to logs.** Can leak passwords, tokens, and keys; log only required metadata with secrets redacted.

## 13. Practice Exercises: Classifying and Isolating Failures

### Scenario A — A Controller Test Cannot Build Its Context

```text
@WebMvcTest(OrderController.class)
Error creating bean 'orderController'
No qualifying bean of type 'OrderService'
```

**Question:** should you add application-wide `@ComponentScan`, or change how the test is built?

**Hint:** clarify the goal first. If testing only HTTP mapping/validation/status, provide `@MockitoBean OrderService` in the slice. If verifying the service persists to DB, move to a broader integration test with real beans and PostgreSQL Testcontainers. Do not widen scanning unnecessarily.

### Scenario B — Both Adapters Enabled Simultaneously

```text
NoUniqueBeanDefinitionException:
PaymentGateway expected single matching bean but found 2:
httpPaymentGateway,stubPaymentGateway
Active profiles: it,payments-real,payments-stub
```

**Question:** should you immediately add `@Primary` to the stub?

**Hint:** first determine why both profiles are active. If policy mandates one adapter per environment, make profiles/conditions mutually exclusive. If the use case requires both adapters simultaneously, constructors must declare qualifiers or a business selector. `@Primary` fits only when there is a true single default.

### Scenario C — Exactly One `BeanDefinition`, Yet Initialization Still Fails

```text
BeanCreationException: Error creating bean with name 'orderRepository'
Caused by: ... Unable to obtain JDBC Connection
```

**Question:** is this a missing-bean error?

**Hint:** not necessarily. The repository registered cleanly, yet initialization/operation failed due to the datasource. Inspect effective JDBC properties, the URL from PostgreSQL Testcontainers, container readiness, credentials, Spring profiles, and logs.

### Scenario D — Passes Alone, Fails in Full Suite

Two test classes share a nested/inherited `@DynamicPropertySource` while pointing to different containers; the datasource bean occasionally retains the old URL. Meanwhile, tests share `requestId` and PostgreSQL data.

**Hint:** split investigation into **context caching/configuration** and **data isolation**. Use `@DirtiesContext` only when contexts must rebuild for differing dynamic properties; for data, use unique fixture IDs, cleanup, and an appropriate container/schema strategy. Never rely on one annotation to replace all isolation measures.

### Scenario E — `@TestConfiguration` Causes a Bean Name Collision

A test imports a `@TestConfiguration` declaring `@Bean("paymentGateway")`, while production configuration also defines `@Bean("paymentGateway")`.

**Hint:** check whether replacing the production bean is truly desired. To mock an external dependency, use the test override mechanism supported by your Spring version; if a dedicated fake is needed, pick a distinct bean name and wire injection cleanly; if only one adapter belongs per profile, use clear conditions. Never enable global overriding to mask duplicate registrations.

### Capstone Exercise

Design two tests:

1. **MVC slice:** `@WebMvcTest(OrderController.class)`, fake/mock `OrderService`, and HTTP response assertions on invalid payloads. Explicitly note that the test does not prove PostgreSQL persistence.
2. **Integration flow:** `@SpringBootTest` with PostgreSQL Testcontainers, real controller/service/persistence adapters, and an order-creation request with a unique `requestId`. Assert both the response **and** database record after the request; clean up deliberately. If `PaymentGateway` is out of scope, explain why mocking/stubbing it still preserves real persistence verification.

Then introduce a deliberate failure by disabling the profile registering `OrderService`, record the exception chain and Condition Evaluation Report, and pinpoint **at which step** the test failed, what was observed, and how to fix it without shrinking evidence scope.

## 14. Checklist Before Marking a Context Error Fixed

- [ ] Recorded test class, Spring/Boot version, test config, active profiles, and the first failure.
- [ ] Distinguished missing `BeanDefinition`, multiple candidates, duplicate names, and bean initialization failures.
- [ ] Verified component scan, `@Import`, slice scope, and bean conditions/profiles.
- [ ] Matched requested type, generics, `@Qualifier`, `@Primary`, and bean names.
- [ ] Inspected effective properties; masked URLs/credentials in logs.
- [ ] Confirmed real/stubbed/mocked adapters match the test's verification boundary.
- [ ] Preserved dynamic Testcontainers URLs/ports, migrations, and environment-appropriate fixtures.
- [ ] Addressed context caching/mutable data at the root cause without misusing `@DirtiesContext`.
- [ ] Test asserts real business behavior after context startup; CI reports show executed test counts.
- [ ] No global overrides masking production defects were introduced just to make a single test green.

## Conclusion

Diagnosing Spring TestContext errors follows the chain **selected configuration → registered beans → resolved dependencies → initialized beans → verified integration behavior**. Missing beans typically trace to scanning, slices, profiles, or conditions; duplicate beans require explicit qualifier/default choices; duplicate `BeanDefinition` names require resolving registration sources; bean creation failures require inspecting properties, drivers, migrations, or real dependencies. By reading full exception chains, verifying effective configuration, and swapping test doubles strictly at out-of-scope boundaries, we both fix context startup errors and preserve the real value of integration tests across APIs, services, PostgreSQL, messaging, and CI.
