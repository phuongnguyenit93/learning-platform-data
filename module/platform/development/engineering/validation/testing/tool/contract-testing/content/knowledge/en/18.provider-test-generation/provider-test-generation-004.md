# Mapping Contract Groups to Base Classes

In Spring Cloud Contract (SCC), an HTTP or message contract file does not on its own know which configuration to use to boot Spring Boot, how to prepare test data, which dependencies to stub, or how to send requests to the provider. The SCC plugin **generates provider tests** from the contract DSL; **base test classes** supply the infrastructure so those generated tests can execute against the real provider application.

When a repository has only a few similar HTTP contracts, a single shared base class may suffice. In larger projects, however, contracts are split into public APIs, admin APIs, v1/v2 versions, message events, or modules with differing fixtures. Using one "catch-all" base class easily leads to wrong security settings, conflicting state setups, heavy Spring contexts, and tests that only pass in a coincidental execution order. **Mapping contract groups to the right base classes** lets generated tests inherit test configuration and fixtures tailored to each group.

This lesson belongs to the **Provider Test Generation** chapter of the Java/Spring contract testing module using Pact, Pact Broker, and Spring Cloud Contract. The focus is understanding the test generation flow, organizing contract groups, distinguishing `baseClassForTests` from `baseClassMappings`, configuring Maven/Gradle, designing base classes for Spring MVC and messaging, and controlling isolation when integrating generated tests into CI/CD.

## 1. Why do generated tests need a base class?

An illustrative HTTP contract:

```groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    description "Read an existing order"
    request {
        method GET()
        urlPath("/api/orders/O-700")
        headers {
            accept(applicationJson())
        }
    }
    response {
        status OK()
        headers {
            contentType(applicationJson())
        }
        body([
            orderId: "O-700",
            status : "PAID"
        ])
    }
}
```

The contract specifies **what to call** and **what to expect**, but does not specify:

- Should the Spring Boot provider start with `@SpringBootTest` or a test slice?
- Do tests send HTTP through `MockMvc`, a random port, or WebTestClient?
- When is order `O-700` inserted into the test database?
- What replaces the clock, UUID generator, external HTTP clients, and message broker?
- Which identity do secured endpoints use?
- How is post-test cleanup handled to prevent race conditions?

Those parts are the responsibility of the **test base and test environment**. A base class can declare Spring Test annotations, inject beans, configure Rest Assured, prepare fixtures, or provide helpers or trigger methods used by generated tests.

## 2. Flow diagram: contract → generated test → base class → provider

```mermaid
flowchart TD
    A[Contract DSL in repository]
    B[SCC Maven/Gradle plugin]
    C[Generated provider test]
    D[Base class mapping rules]
    E[Public HTTP group base class]
    F[Admin HTTP group base class]
    G[Message group base class]
    H[Provider Spring Boot/test context]
    A --> B --> C
    B --> D
    D --> E
    D --> F
    D --> G
    C --> H
    E --> H
    F --> H
    G --> H
```

SCC typically turns each contract into test code inside the build's generated sources directory. Generated tests can extend a configured base class; constructors/annotations/helpers on the base enable the test to run. **Base class mapping does not alter the contract's request/response contents**: it changes the infrastructure and setup used by the generated test.

Conceptual model:

```java
// Illustrates the generated test shape, not exact output
// of a specific Spring Cloud Contract version.
public class GetExistingOrderTest extends PublicHttpContractBase {
    @Test
    void validateGetExistingOrder() {
        // Generated code: sends GET and asserts response per contract.
    }
}
```

If that same contract accidentally extended `MessageContractBase` or `AdminHttpContractBase`, the test might lack the right HTTP target, fail to inject needed beans, or carry the wrong security context.

## 3. How does a single default base class work?

When contracts share the same test style and common fixtures, `baseClassForTests` can be configured. Example for the Maven plugin:

```xml
<plugin>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-contract-maven-plugin</artifactId>
    <version>SPRING_CLOUD_CONTRACT_VERSION</version>
    <extensions>true</extensions>
    <configuration>
        <testFramework>JUNIT5</testFramework>
        <testMode>MOCKMVC</testMode>
        <baseClassForTests>
            com.acme.orders.contract.BaseOrderContractTest
        </baseClassForTests>
    </configuration>
</plugin>
```

`SPRING_CLOUD_CONTRACT_VERSION` is a placeholder and must be replaced with the actual plugin version managed by your project; align SCC, Spring Boot, Java, JUnit, and plugin versions. Key configuration fields:

| Setting | Meaning |
|---|---|
| `baseClassForTests` | FQN of the shared base class for generated provider tests |
| `testFramework` | Test framework the plugin uses to generate tests, e.g., JUnit 5 |
| `testMode` | How generated HTTP tests interact with the app, e.g., MockMvc |
| `baseClassMappings` | Set of rules mapping contract groups to different base classes |
| `basePackageForTests` | Target package for generated tests when controlling output location; not equivalent to base class mapping |

With one default base class, all tests within the configured scope inherit the same class. This is simple, though it starts causing friction once contract groups need different setups.

### When is one base class enough?

- All contracts are HTTP via the same `MockMvc` target.
- Endpoints share the same security setup style.
- Fixtures can share helpers without data collisions.
- No messaging group or workflow requires a different test target.
- Enabling parallelism does not mutate shared state across tests.

If any of these conditions no longer holds, consider splitting base classes by group instead of adding `if`/`switch` branches keyed off test names.

## 4. Choosing criteria to group contracts

Contract groups should reflect the **technical needs of provider tests**, not mere folder placement preferences:

| Group | Why a separate base is needed | Example configuration |
|---|---|---|
| Public HTTP | No admin security context; public data fixtures | `PublicHttpContractBase` |
| Admin HTTP | Needs authentication/authorization and admin fixtures | `AdminHttpContractBase` |
| Legacy API v1 | Separate serialization, compatibility, or routes | `LegacyV1ContractBase` |
| Internal HTTP | Different test profile or downstream stubs | `InternalHttpContractBase` |
| Messaging | Needs message verifier/trigger and broker test adapter | `OrderMessageContractBase` |
| Split by bounded context | Customer and order have separate databases/fixtures | `CustomerContractBase`, `OrderContractBase` |

The goal of grouping is **inheriting the right infrastructure without duplicating or mixing setups**. Do not create a new base class for every contract file if they share the same context; that increases class count and maintenance cost. Conversely, do not force unrelated groups onto one base class just to reduce file count.

### Illustrative directory structure

```text
src/test/resources/contracts/
├── public-api/
│   ├── get-order.groovy
│   └── create-order.groovy
├── admin-api/
│   ├── list-audit.groovy
│   └── change-order-status.groovy
└── messaging/
    ├── order-created.groovy
    └── order-cancelled.groovy
```

This is an example contract source layout, not a requirement that SCC mandates three folders with fixed names. What matters is that the path/package derived by the plugin for each contract can be mapped **stably and unambiguously** to its base test group.

## 5. From contract path to class mapping

In the SCC Maven plugin, `baseClassMappings` can supply `baseClassMapping` entries by regex of the contract package and target base class. Conceptually:

```text
Contract package/path in public HTTP group
    => com.acme.orders.contract.PublicHttpContractBase

Contract package/path in admin HTTP group
    => com.acme.orders.contract.AdminHttpContractBase

Contract package/path in messaging group
    => com.acme.orders.contract.OrderMessageContractBase
```

**Distinguish file names, physical paths, and the package used by the plugin for mapping.** A setting named `contractPackageRegex` applies a regex to the contract package (as inferred by SCC from layout/configuration); do not assume it applies to the entire Windows path or `.groovy` file name. Dots, slashes, folder-name normalization, and rule evaluation order must match your SCC version.

If folders contain hyphens such as `public-api` or `admin-api`, contract paths might not translate into Java packages verbatim. For regex-based mapping, choose simple folder/package naming and verify the generated test output: which class is actually extended? Never treat a neat-looking regex as proof that mapping works.

## 6. Configuring Maven with `baseClassMappings`

Suppose the repository uses contract package groups `publicapi`, `adminapi`, and `events`. An illustrative Maven configuration:

```xml
<plugin>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-contract-maven-plugin</artifactId>
    <version>SPRING_CLOUD_CONTRACT_VERSION</version>
    <extensions>true</extensions>
    <configuration>
        <testFramework>JUNIT5</testFramework>
        <testMode>MOCKMVC</testMode>
        <baseClassMappings>
            <baseClassMapping>
                <contractPackageRegex>.*publicapi.*</contractPackageRegex>
                <baseClassFQN>
                    com.acme.orders.contract.PublicHttpContractBase
                </baseClassFQN>
            </baseClassMapping>
            <baseClassMapping>
                <contractPackageRegex>.*adminapi.*</contractPackageRegex>
                <baseClassFQN>
                    com.acme.orders.contract.AdminHttpContractBase
                </baseClassFQN>
            </baseClassMapping>
            <baseClassMapping>
                <contractPackageRegex>.*events.*</contractPackageRegex>
                <baseClassFQN>
                    com.acme.orders.contract.OrderEventContractBase
                </baseClassFQN>
            </baseClassMapping>
        </baseClassMappings>
    </configuration>
</plugin>
```

Elements `baseClassMappings`, `baseClassMapping`, `contractPackageRegex`, and `baseClassFQN` illustrate the SCC Maven plugin mapping model; verify against the XSD/configuration of the **exact SCC version pinned by your project**. The regex `.*publicapi.*` is easy to read, though it can mistakenly match `oldpublicapi`; in real projects, tighten patterns and verify how the plugin derives contract packages. The snippet above does not prove the three groups mapped properly until you observe generated sources.

### Be careful when using multiple test modes

In the configuration above, `testMode=MOCKMVC` is a plugin/test-generation choice, not a rule that automatically switches based on `baseClassFQN`. Mapping an `events` contract to a messaging base class **does not automatically turn HTTP MockMvc mode into message verifier mode**.

If a repository holds both HTTP and messaging contracts, verify whether your SCC version/plugin supports generating both in the same build, which mechanism generated tests invoke, and whether base classes configure compatible transports/triggers. When groups require incompatible test targets or lifecycles, consider separating source sets, modules, or generation tasks instead of expecting `baseClassMappings` to govern every plugin setting.

### Do not combine ambiguous rules with reliance on fallback

If you add `baseClassForTests` as a default alongside `baseClassMappings`, you must know exactly how the plugin handles unmatched contracts. Fallback semantics, mapping precedence, and error reporting can change across versions. Do not assume "first rule wins," "last rule wins," or "unmatched always falls back to default base" without evidence from generated sources.

Best practice is partitioning groups into **non-overlapping** sets with explicit mappings for every contract that must run, and inspecting generated tests after generation.

## 7. Structuring contract packages for controllable regexes

A layout using simple package names:

```text
src/test/resources/contracts/
  com/acme/orders/publicapi/
    get_paid_order.groovy
    create_order.groovy
  com/acme/orders/adminapi/
    change_order_status.groovy
    list_audit.groovy
  com/acme/orders/events/
    order_created.groovy
```

Depending on how the SCC plugin configures `contractsDslDir`, the derived package and generated test package/class names can differ. This layout is intentionally chosen to avoid awkward characters; do not assume SCC enforces `com/acme/orders/...`.

Goals when crafting regexes:

1. The regex **uniquely** identifies the target group.
2. It does not accidentally match contracts in similarly named folders.
3. It does not rely on absolute paths on developer machines or Windows drive letters.
4. When moving a contract folder, mappings can be reviewed in the same pull request.
5. Generated test output displays the exact `extends PublicHttpContractBase` or corresponding base.

Example of regex risk:

```text
Rule:    .*admin.*
Matches: adminapi             (intended)
Matches: publicadminlegacy    (potentially unintended)
Matches: nonadmin             (potentially unintended)
```

In your project's build process, verify both matches and non-matches. Avoid overly broad regexes just to silence a "base class not found" error.

## 8. Public HTTP base class with Spring Boot and MockMvc

The `publicapi` group can use Spring MVC and Rest Assured MockMvc. Illustrative base class:

```java
import io.restassured.module.mockmvc.RestAssuredMockMvc;
import org.junit.jupiter.api.BeforeEach;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
public abstract class PublicHttpContractBase {

    @Autowired
    private MockMvc mockMvc;

    @Autowired
    private PublicOrderFixture fixture;

    @BeforeEach
    void setUpContractEnvironment() {
        RestAssuredMockMvc.mockMvc(mockMvc);
        fixture.resetPublicOrders();
        fixture.insertPaidOrder("O-700");
    }
}
```

This example fits a test group where all interactions use fixture `O-700` and the same Spring context type. In real projects, one group can have varied scenarios; seeding `O-700` for every contract is not always right. If both "order exists" and "order does not exist" are present, use purposeful setup per interaction and avoid a shared `@BeforeEach` creating data that conflicts with 404 tests.

Role explanations:

- `@SpringBootTest` starts the application context for contract tests.
- `@AutoConfigureMockMvc` provides `MockMvc` with corresponding Spring MVC configuration.
- `RestAssuredMockMvc.mockMvc(mockMvc)` sets the target for generated tests using Rest Assured MockMvc in this mode.
- `PublicOrderFixture` prepares repeatable test data.
- `@BeforeEach` runs before each generated test per valid JUnit 5/method inheritance rules.

### Visibility of setup methods

In the example, base and generated classes may be emitted into different packages. To avoid relying on visibility/inheritance subtleties or JUnit version conventions, choose `protected`/`public` for setup helpers that generated code calls directly. JUnit 5 `@BeforeEach` methods are inherited per framework rules, though you should not assume a package-private method in another package can be invoked directly from generated source.

If the provider uses WebFlux or needs HTTP over a real port to test filter/network stacks, this MockMvc base may not fit. Pick a test mode and base compatible with your application's transport.

## 9. Base class for admin APIs and security context

Admin groups often need a different identity/authorization than public APIs. Example (requiring Spring Security Test and the matching filter chain config):

```java
import org.junit.jupiter.api.BeforeEach;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.test.web.servlet.MockMvc;
import io.restassured.module.mockmvc.RestAssuredMockMvc;

@SpringBootTest
@AutoConfigureMockMvc
@WithMockUser(username = "contract-admin", roles = "ADMIN")
public abstract class AdminHttpContractBase {

    @Autowired
    private MockMvc mockMvc;

    @Autowired
    private AdminOrderFixture fixture;

    @BeforeEach
    void setUpAdminContractEnvironment() {
        RestAssuredMockMvc.mockMvc(mockMvc);
        fixture.prepareAuditScenario();
    }
}
```

This sets up a **test security context**, not proof that production JWT/OAuth authentication works properly. If a contract checks an `Authorization` header or a real token parsed by security filters, test accordingly rather than swapping in a mock user that masks the behavior being protected.

Do not copy `@WithMockUser(roles="ADMIN")` onto a base class used for public endpoints: tests could inadvertently bypass authorization checks and distort contract coverage. Splitting base classes gives the admin group explicit security fixtures while public groups run with the appropriate identity.

### When to use a shared parent class?

Two bases can share `MockMvc` setup or security-agnostic fixture helpers:

```java
public abstract class CommonHttpContractSupport {
    @Autowired
    protected MockMvc mockMvc;

    @BeforeEach
    protected void configureHttpTarget() {
        RestAssuredMockMvc.mockMvc(mockMvc);
    }
}

@SpringBootTest
@AutoConfigureMockMvc
public abstract class PublicHttpContractBase
        extends CommonHttpContractSupport {
}

@SpringBootTest
@AutoConfigureMockMvc
@WithMockUser(roles = "ADMIN")
public abstract class AdminHttpContractBase
        extends CommonHttpContractSupport {
}
```

This is an **alternative design variant**, not code to paste alongside the previous base example since class names collide. Place shared setup in a support base while keeping security and state separate per group. For parallel tests, watch out for Rest Assured MockMvc static state or singleton fixtures: if targets/contexts differ, run separately or configure without cross-test interference.

## 10. Designing distinct fixtures for each group

The base class does more than hold annotations; it is where test groups establish repeatable state:

```java
@Component
public class PublicOrderFixture {
    private final OrderRepository repository;

    public PublicOrderFixture(OrderRepository repository) {
        this.repository = repository;
    }

    public void resetPublicOrders() {
        repository.deleteById("O-700");
    }

    public void insertPaidOrder(String id) {
        repository.save(new Order(id, OrderStatus.PAID));
    }
}
```

Admin fixtures can prepare audit records, roles, or action histories that public fixtures do not need:

```java
@Component
public class AdminOrderFixture {
    private final AuditRepository audits;

    public AdminOrderFixture(AuditRepository audits) {
        this.audits = audits;
    }

    public void prepareAuditScenario() {
        audits.deleteById("AUD-700");
        audits.save(new AuditRecord("AUD-700", "ORDER_STATUS_CHANGED"));
    }
}
```

Domain entities/repositories here are examples that must match the real project. One crucial point: `deleteById` followed by `save` is unsafe if parallel tests concurrently use keys `O-700` or `AUD-700` in the same database. Splitting base classes does not automatically grant **database isolation**. Choose:

- Containers/databases/schemas isolated per test group or worker.
- ID namespacing by scenario/run when sharing a database.
- Transaction rollbacks only within the same transaction boundary.
- Scoped cleanup limited to data owned by the scenario.
- Disabling parallelism for groups that cannot be isolated, with clear justification.

### Avoid conditional setup keyed on generated test names

A base structured like:

```java
@BeforeEach
void setup(TestInfo info) {
    if (info.getDisplayName().contains("Paid")) {
        // Insert paid order.
    } else if (info.getDisplayName().contains("NotFound")) {
        // Delete order.
    }
}
```

depends on generated test naming conventions. When the generator changes method names or a contract is renamed, fixtures can silently break. Prefer organizing fixtures into smaller groups with explicit setup, or using hooks/metadata supported by your SCC version when individual contracts have distinct preconditions.

## 11. Grouping by API version and serialization contract

Some projects maintain both `/api/v1/orders` and `/api/v2/orders` during migration. Both groups may share the same business service while differing in DTOs/serializers and schemas:

| Group | Contract expectation | What the base class needs to prepare |
|---|---|---|
| v1 | `order_id` (snake_case), v1 status | Test profile or compatibility serializer |
| v2 | `orderId` (camelCase), extended status | New serializer/config and matching fixtures |
| admin v2 | Security headers and audit fields | Admin security context/audit fixtures |

If the provider runs a single application context serving both v1 and v2, they can share an HTTP base class and use contract folders solely for organization; there is no need for separate bases if setup is identical. However, if v1 needs custom configuration or migration fixtures, mapping by group avoids tangled conditionals inside one class.

Example:

```text
contracts/com/acme/orders/api/v1/
    get_order.groovy
contracts/com/acme/orders/api/v2/
    get_order.groovy

Expected:
  v1 generated tests -> LegacyApiContractBase
  v2 generated tests -> CurrentApiContractBase
```

Do not assume package `api.v1` will cleanly match `.*v1.*` without collisions. Matcher rules must account for versions like `v10` and folders like `migrationv1legacy`. Write patterns tight enough along package segments and inspect generated test output.

## 12. Message contract groups differ from HTTP contracts

SCC can verify message/event contracts when configured with a suitable verifier and messaging integration. A message contract describes what triggers the message, where it is sent, and expected body/headers.

Conceptual example in Groovy DSL:

```groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    label "order-created"

    input {
        triggeredBy("triggerOrderCreated()")
    }

    outputMessage {
        sentTo("orders.events")
        body([
            eventType: "OrderCreated",
            orderId: "O-700"
        ])
    }
}
```

In certain usages of SCC's messaging DSL, `triggeredBy(...)` causes that method to be invoked on the base class/generated test context. Example base:

```java
@SpringBootTest
@AutoConfigureMessageVerifier
public abstract class OrderEventContractBase {

    @Autowired
    private OrderEventPublisher publisher;

    public void triggerOrderCreated() {
        publisher.publishOrderCreated("O-700");
    }
}
```

Here `OrderEventPublisher` must be the real application code or adapter under verification; test messaging infrastructure must capture the event per the contract. `@AutoConfigureMessageVerifier` imports/annotations, transport integrations (Kafka/RabbitMQ/Spring Integration, etc.), and generated trigger code depend on SCC version. Do not copy the example assuming every broker connects automatically.

### Do not reuse an HTTP base for messaging when transports differ

The HTTP group uses `RestAssuredMockMvc.mockMvc(mockMvc)` to send requests. Message verifiers may need:

- Test channel/broker destinations.
- Trigger methods that emit messages.
- Stubs/fakes for publisher external dependencies.
- Test transaction configuration so events publish/capture at the right moment.
- Bounded-timeout async event waiting mechanisms.

If generated message tests extend an HTTP base, they might compile yet never receive events, or pick up unrelated setup. Conversely, never apply a message base to HTTP controller tests. **Mapping the right base class is necessary, not a substitute for compatible transport configuration.**

## 13. Gradle: same idea, different configuration DSL than Maven

SCC also provides a Gradle plugin. The idea remains choosing base classes by contract group regex, though declaration syntax varies across Gradle/plugin versions. Groovy DSL–style sketch:

```groovy
contracts {
    // Syntax is intentionally a sketch:
    // use properties/tasks matching your project's plugin version.
    baseClassMappings {
        baseClassMapping(
            ".*publicapi.*",
            "com.acme.orders.contract.PublicHttpContractBase"
        )
        baseClassMapping(
            ".*adminapi.*",
            "com.acme.orders.contract.AdminHttpContractBase"
        )
    }
}
```

Before placing into `build.gradle` or `build.gradle.kts`, check the corresponding plugin API: setter-style properties, extension DSL, mapping method names, test framework, and task ordering can vary. The example above **does not represent a verified executable Gradle config**, but illustrates mapping logic corresponding to the Maven example.

In Gradle, also confirm generated sources compile and generated tests execute within the lifecycle invoked by CI. If there are multiple source sets or subprojects, each needs proper versions/contract sources; do not assume root configuration automatically applies to every child project.

## 14. `basePackageForTests` is not `baseClassMappings`

Two parameters containing the word "base" are easy to confuse:

| Property | Role |
|---|---|
| `basePackageForTests` | Controls the package/package location of generated tests, as applied by the plugin |
| `baseClassForTests` | Common superclass extended by generated tests |
| `baseClassMappings` | Selects different superclasses based on contract package regex |
| `contractsDslDir` | Root path to contract DSL, when overriding defaults |
| `testMode` | Test target/transport mode for generating HTTP provider tests |

Changing `basePackageForTests` does not automatically make `adminapi` tests extend `AdminHttpContractBase`. Likewise, placing a base class in a package near the generated test package creates no automatic mapping unless the plugin has a matching rule.

### When generated code cannot find the base class

For example, a generated test contains:

```java
public class GetOrderTest extends PublicHttpContractBase {
}
```

yet `PublicHttpContractBase` is uncompiled or in a different package:

- Check the FQN in `baseClassFQN`.
- Check the Java test source set containing the base class.
- Check whether the module holding the base class is on the test classpath.
- Check imports/generated package of the test.
- Do not edit generated source directly; fix plugin config/source and regenerate.

`cannot find symbol: PublicHttpContractBase` is a configuration/classpath error, not an indication that the provider violates the contract.

## 15. Verifying actual mapping in generated source

XML/Groovy configuration expresses **intent** only. During project development, observe whether generated tests extend the expected base class. For each group, pick at least one representative contract and check:

```text
Contract source:
  .../contracts/com/acme/orders/publicapi/get_order.groovy

Expected generated class:
  .../generated-test-sources/.../GetOrderTest.java

Expected inheritance:
  extends com.acme.orders.contract.PublicHttpContractBase
```

Verification workflow when configuring SCC in a repository:

1. Pin the SCC plugin version and choose the matching Maven/Gradle config.
2. Ensure contract sources are read from the right source directory.
3. Run the project's test generation task.
4. Open a generated test from each group.
5. Check `extends` and packages/imports against `baseClassFQN`.
6. Compile/run generated tests in the test environment.
7. Also check contracts **outside the group** to catch unintended regex matches.

This is a **practical workflow for your project**, not an operation executed while authoring this lesson. Generated output must not be edited manually because the next generation pass can overwrite it.

### Mapping evidence table

A team can keep a control table in build documentation:

| Contract group | Representative generated test | Expected base | Actual base |
|---|---|---|---|
| Public HTTP | `GetOrderTest` | `PublicHttpContractBase` | Check against output |
| Admin HTTP | `ChangeOrderStatusTest` | `AdminHttpContractBase` | Check against output |
| Messaging | `OrderCreatedTest` | `OrderEventContractBase` | Check against output |
| Legacy v1 | `GetLegacyOrderTest` | `LegacyApiContractBase` | Check against output |

Manual file-by-file checks are unnecessary on every run if CI has automated guards and fixed plugin versions; however, whenever changing layout, regexes, or upgrading plugins, inspecting generated source is the fastest way to catch mapping bugs.

## 16. The base class does not automatically know each contract's preconditions

A common misconception: merely creating `BaseOrderContractTest` with helper:

```java
public void orderExists() {
    fixture.insertOrder("O-700", OrderStatus.CREATED);
}
```

will make SCC automatically locate and call that method when a contract needs an order. **Not true by default.** Generated tests extend the base class, yet invoking setup helpers requires `@BeforeEach` lifecycle hooks, supported DSL hooks, or generated test code explicitly calling that method.

Example of two differing contracts:

```text
GET /orders/O-700
  Expected HTTP 200, order exists

GET /orders/O-404
  Expected HTTP 404, order does not exist
```

If the base always inserts both `O-700` and `O-404` before every test, the 404 case can break. Splitting "success" and "not found" groups reduces conflict though is unnecessary for every repository; organizing setup per scenario is usually more flexible.

Options:

- Independent fixtures using non-colliding IDs prepared per test.
- Lifecycle hooks with explicit setup logic, avoiding reliance on generated test names if possible.
- Contract DSL connecting to setup/trigger APIs supported by your SCC version.
- Grouping contracts into separate bases when context/fixture needs genuinely differ.
- Test framework extensions/helpers backed by reliable contract metadata.

### Distinguishing from Pact provider state

In Pact JVM, consumers declare provider states such as `given("an order exists")` and the provider verifier locates `@State("an order exists")` to prepare fixtures. **SCC `baseClassMappings` is not Pact `@State` mapping**: one selects the Java superclass a generated test extends, while the other drives preconditions for a Pact interaction.

If a service uses both Pact and Spring Cloud Contract, do not confuse Pact's `@State` annotation with hooks invoked by SCC generated tests. Pure Java business fixtures can be shared, while test entrypoints and lifecycles belong to each framework.

## 17. Test context, dependency injection, and lifecycle

A base class can use `@SpringBootTest` and `@TestConfiguration` to replace clocks, ID generators, and external clients:

```java
@TestConfiguration
public class ContractTestDependencies {
    @Bean
    @Primary
    Clock contractClock() {
        return Clock.fixed(
            Instant.parse("2026-12-12T10:15:30Z"),
            ZoneOffset.UTC
        );
    }
}
```

The base class can import that configuration:

```java
@SpringBootTest
@AutoConfigureMockMvc
@Import(ContractTestDependencies.class)
public abstract class PublicHttpContractBase {
    // Setup HTTP target and isolated fixtures.
}
```

These examples illustrate **swapping test dependencies**, not a requirement that every group use `Clock.fixed`. If the admin group needs different time semantics, use separate configuration; never mutate a shared singleton `Clock` bean across parallel tests.

### Spring context caching

Spring TestContext can cache `ApplicationContext` instances across test classes sharing the same configuration. This improves speed yet introduces risks if:

- A test mutates state on a shared singleton bean.
- A fake external client holds unreset interaction state.
- A mutable clock keeps advancing from a previous test.
- Fixtures use an unreset static map.
- A shared base class sets differing static Rest Assured MockMvc targets across two parallel tests.

Preferred solutions: idempotent fixtures, per-scenario data, immutable beans, or controlled state resets. `@DirtiesContext` can help in special cases, though it increases context creation cost and does not replace proper isolation design.

### Transaction visibility

With MockMvc, requests typically execute closer to the test/application context than with a real HTTP server. With `RANDOM_PORT`, requests run on a separate server thread/transaction; data written by fixtures in an uncommitted transaction may be invisible. A `@Transactional` rollback on the test method does not guarantee rolling back HTTP server thread operations.

Therefore, base class mapping must pair with an appropriate test mode and transaction setup. A class properly extending `PublicHttpContractBase` can still fail if fixtures are uncommitted or another test deletes from a shared database.

## 18. Differences between MockMvc HTTP and real-port HTTP

If the provider has Spring MVC controllers, MockMvc keeps tests fast without opening network ports. However, certain integrations require a real network stack: reverse-proxy behavior, server filters, compression, TLS, HTTP client config, or WebFlux.

| Test method | Required base | Verified scope | Notes |
|---|---|---|---|
| MockMvc | `@AutoConfigureMockMvc` + RestAssuredMockMvc setup | Spring MVC stack inside test context | Does not verify all real networking components |
| Embedded HTTP server | `@SpringBootTest(RANDOM_PORT)` + HTTP target | Path through app's HTTP port | Transaction visibility/port lifecycle |
| WebFlux/WebTestClient | Matching reactive test setup | Reactive routes/codecs | Do not configure like MockMvc if stack differs |
| Message verifier | Message capture/trigger adapter | Output messages and metadata | Dedicated broker/async test setup |

Base class mapping solves **who sets up test infrastructure**. It does not automatically switch a generated test's HTTP client if the plugin generated code under an incompatible `testMode`. When groups truly require different test modes, consider organizing separate builds/modules/source sets or generation configurations supported by your plugin version.

## 19. Overlapping regexes, fallback, and skipped contracts

This is one of the hardest bugs to spot as contract groups grow. Example:

```text
Rule A: .*api.*
Rule B: .*adminapi.*

Contract: com.acme.orders.adminapi.changeOrder

Both rules may match.
```

Depending on how the plugin selects rules, the generated test may receive an unintended base. Unless your plugin version documents deterministic selection behavior, **do not rely on declaration order** to "resolve" overlaps.

Rules to follow:

1. Groups needing distinct bases must have disjoint regexes.
2. Each new group has at least one contract proving the rule applies.
3. Every contract belongs to a group with a clear base.
4. Moving a contract folder must update mappings in the same change.
5. Never use poorly understood fallback behavior to mask missing rules.
6. Check generated test count against expected interactions/contract files.

### "Zero generated tests" is more dangerous than a compile error

When a compile error happens, CI turns red and is obvious. When a contract group is skipped because of a wrong source path or plugin config, the build can report green with **0 executed tests**. Add guards checking test discovery and interaction counts rather than relying solely on Maven/Gradle exit codes.

Never use `-DskipTests` or exclude generator-produced test classes in release-critical verification jobs. If contracts have not been verified, artifacts must not be claimed to have provider contract evidence.

## 20. CI/CD: protecting every contract group in the provider pipeline

In the practical Pact, Pact Broker, and Spring Cloud Contract module, generated provider tests typically run in the provider's build before publishing artifacts/stubs or deploying. When a repository has multiple contract groups, the pipeline must ensure **every required group is generated and executed**.

```mermaid
flowchart TD
    A[Commit contract DSL and provider code]
    B[Compile source + test dependencies]
    C[Generate provider tests]
    D[Verify output per group]
    E[Run generated tests]
    F{All required groups PASS?}
    G[Package and publish stub artifacts]
    H[Deploy artifact per release gate]
    I[Fail build and classify error]
    A --> B --> C --> D --> E --> F
    F -->|Yes| G --> H
    F -->|No| I
```

Appropriate checkpoints:

- Plugin version is pinned and compatible with Spring Boot/JUnit.
- Contract source paths and DSL formats are properly read by the plugin.
- Group mapping regexes can be verified via generated classes.
- Generated tests are on the test compile/runtime classpath.
- Each group has tests executed, preventing "0 tests" from passing green.
- Test fixtures have isolated databases and external dependencies.
- If publishing a stubs JAR, stubs are generated from the exact contract revision used to create provider tests.
- Published/deployed artifacts carry immutable versions; never mix generated tests from an old commit with a new implementation.

### Example contract matrix for CI

| Group | Target contract count (illustrative) | Expected base | Gate |
|---|---:|---|---|
| publicapi | 6 | `PublicHttpContractBase` | No missing generated tests, PASS |
| adminapi | 4 | `AdminHttpContractBase` | Proper security fixtures, PASS |
| events | 3 | `OrderEventContractBase` | Message trigger/capture PASS |
| legacyv1 | 2 | `LegacyApiContractBase` | Serialization v1 PASS |

Counts in the table are **illustrative assumptions**, not metrics from a given repository. In a real project, counts change as contracts are added/removed; gates should measure against current sources and test suite metadata rather than hardcoding stale numbers that ignore new interactions.

## 21. Failure symptoms and how to isolate them

| Symptom | Possible cause | Where to look |
|---|---|---|
| Generated test extends wrong class | Wrong regex match or mapping precedence | `contractPackageRegex`, generated `extends` |
| Generated test extends no expected class | Rule does not match, unexpected fallback | Contract package determined by plugin |
| Compile `cannot find symbol: BaseClass` | Wrong FQN or test classpath | `baseClassFQN`, test source set |
| `NoSuchBeanDefinitionException` | Base imports wrong Spring context or missing bean | `@SpringBootTest`/`@Import` |
| Test sends request yet always gets 404 | Wrong target/route or missing fixture | Test mode, path, seed data |
| Admin API returns 403 despite contract expecting 200 | Security fixture/test filter mismatch | Admin base, user roles, security config |
| Public API passes when it shouldn't | Base carries overly broad mock admin identity | Public group and auth verification |
| Message test receives no event | Trigger not called or wrong capture adapter | `triggeredBy`, message verifier config |
| Test fails only when running in parallel | Shared database/static target/clock | Per-scenario isolation |
| Fails against real server yet passes MockMvc | Uncommitted transaction or network behavior difference | HTTP test mode, transaction boundaries |
| Build passes with 0 generated tests | Wrong contract path or test discovery | Plugin lifecycle, test reports |
| Stub response mismatches provider | Stub mappings generated from different revision or provider tests never ran | Contract revision, generated tests, artifact |

When errors occur, follow this order:

1. **Was the contract read by the plugin?**
2. **Was the generated test created?**
3. **Does the generated test extend the right base?**
4. **Did the base compile and load the right Spring context?**
5. **Did fixtures/hooks run properly before the interaction?**
6. **Is the provider request/message target configured appropriately?**
7. **Does the actual response/message violate the contract or is test setup just wrong?**

Do not edit contract expectations to make tests pass before determining whether the error stems from picking the wrong base class or test environment.

## 22. Quick decision: keep shared or split base classes?

```mermaid
flowchart TD
    A[Do contracts share test mode and Spring context?]
    B{Same security and dependency setup?}
    C{Can fixtures be isolated within the same group?}
    D[Use one shared base with clean helpers]
    E[Group by infrastructure needs]
    F[Map package regex to dedicated bases]
    G[Inspect generated extends and test results]
    A -->|Yes| B
    A -->|No| E
    B -->|Yes| C
    B -->|No| E
    C -->|Yes| D
    C -->|No| E
    E --> F --> G
```

**Sharing test mode and context** is not sufficient reason to force one base. You can split for clearer security/fixtures, though avoid mechanically splitting per endpoint.

When transports or plugin test modes differ, `baseClassMappings` only handles superclass selection; additional module/build organization decisions are required to ensure generated tests match the transport. Splitting groups via regex does not turn Spring MVC into a Kafka verifier.

## 23. Practical scenario: three groups in one provider

Suppose `order-service` has:

```text
HTTP public:
  GET /api/orders/O-700
  POST /api/orders

HTTP admin:
  PATCH /admin/orders/O-700/status
  GET /admin/audit

Messaging:
  OrderCreated event
```

Test requirements:

- Public API reads order data in the test database with a standard account.
- Admin API needs `ADMIN` authority and audit fixtures.
- Messaging must trigger `OrderCreated` publishing code and verify the message.

Design:

| Contract group | Base class | Primary focus |
|---|---|---|
| `publicapi` | `PublicHttpContractBase` | MockMvc, public fixtures |
| `adminapi` | `AdminHttpContractBase` | MockMvc, admin identity/audit fixtures |
| `events` | `OrderEventContractBase` | Triggers and message verification |

Implementation workflow:

1. Place contracts into clear group packages/folders.
2. Declare matching mappings in plugin config.
3. Supply Java base classes in the test source set.
4. Configure appropriate fixtures and targets for each group.
5. Inspect generated `extends` for at least one contract per group.
6. Run generated tests and verify non-zero test counts.
7. Publish stub artifacts after provider verification meets CI policy.
8. If a contract moves from public to admin, update folder, mapping, and test security in the same change.

Do not try to squeeze all three groups into one base class and inspect test names inside `@BeforeEach`. That makes provider tests hard to read, risks leaking security context, and breaks silently when plugins change generated class naming.

### Comprehension check questions

**Scenario A:** A contract sits in `adminapi`, yet the generated test extends `PublicHttpContractBase`. Should you fix the response matcher or the mapping? **Answer:** inspect the package regex and base mapping first; response matchers do not determine the superclass.

**Scenario B:** The generated admin test extends the right base yet always gets 403. Should you change the expected status to 403? **Answer:** not yet; inspect security setup and contract semantics. If the interaction expects an authenticated admin, 403 may be a fixture/context bug.

**Scenario C:** The messaging test extends the right `OrderEventContractBase` yet receives no message. Is base mapping sufficient? **Answer:** no; verify triggers, message verifier integration, destination, and transaction/async timing.

**Scenario D:** The provider build is green, yet zero `events` generated tests ran. Can you publish message stubs and treat them as verified? **Answer:** no under gates requiring provider evidence; you must determine why the event group was not generated/executed.

## 24. Checklist for mapping contract groups to base classes

- [ ] Group contracts by test mode, security, fixtures, or bounded context needs.
- [ ] Do not create excess base classes when groups truly share the same infrastructure.
- [ ] Contract source directories/packages are clearly resolved by the plugin.
- [ ] `baseClassForTests` is used as a default only when suitable for the entire scope.
- [ ] `baseClassMappings` defines explicit, non-overlapping rules for groups needing dedicated bases.
- [ ] `contractPackageRegex` is understood in terms of plugin-derived packages, not absolute file paths.
- [ ] `baseClassFQN` points to a compiled class on the test classpath.
- [ ] Base classes use proper Spring Test annotations and HTTP/message targets.
- [ ] Test framework/JUnit version and `testMode` are compatible with generated source.
- [ ] Never assume base mapping automatically switches plugin test mode.
- [ ] Admin security context does not leak into the public group.
- [ ] Fixture setup is scenario-scoped, idempotent, and independent of generated test names.
- [ ] Do not treat Pact `@State` as SCC's base class mapping mechanism.
- [ ] Databases, clocks, ID generators, and fake dependencies are isolated.
- [ ] Avoid shared static mutable targets across uncontrolled parallel groups.
- [ ] Every group has generated tests extending the right base, with no missing/unmapped groups.
- [ ] CI catches zero tests and test compilation failures.
- [ ] Stub artifacts and provider tests are generated from the exact same contract revision and application version.
- [ ] Never manually edit generated tests/stubs to work around mapping bugs.
- [ ] Re-verify generated `extends` and integration setups whenever folders, regexes, or SCC plugin versions change.

**Key takeaway:** in Spring Cloud Contract, the contract DSL describes the agreement; **generated provider tests** execute the agreement; and **base test classes** supply the Spring context, HTTP/message target, and precondition data. `baseClassForTests` fits a single shared infrastructure, whereas `baseClassMappings` picks dedicated bases per contract group. Proper mapping keeps tests running in the right environment and maintainable, though it does not by itself solve per-interaction state, isolation, transport, or compatibility. Manage regexes cleanly, inspect generated sources to verify inheritance, and put every required group through verification gates before releasing providers/stubs in CI/CD.
