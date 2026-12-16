# Integrating Provider State into Spring Test Configuration

In a Java/Spring application, **Pact provider state** is not merely a name appearing in a contract file. To verify an interaction, Pact must connect that name to **code that prepares the test environment**: inserting records into a test database, setting business states, controlling dependent services, or supplying dynamic data for requests. Spring Test provides `ApplicationContext`, dependency injection, profiles, and fixture utilities to perform that work in a controlled way.

This lesson belongs to the **Pact with Spring** section of the hands-on contract testing module using Pact, Pact Broker, and Spring Cloud Contract. The focus is on **integrating provider state into Spring Boot test configuration** so Pact JUnit 5 finds the right callbacks, callbacks can use real Spring beans, data is ready prior to HTTP verification, and each interaction has independent state. The examples use `order-service` as the provider and `checkout-app` as the consumer; class names, fields, and URLs are examples to adapt to real applications.

## 1. Connecting Two Mechanisms: Pact Interaction and Spring Test Context

Suppose a consumer needs to read an order:

```http
GET /orders/O-700 HTTP/1.1
Accept: application/json
```

The provider promises to return:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "orderId": "O-700",
  "status": "CREATED"
}
```

If the provider lacks order `O-700` in its test database, a properly working provider returns `404`, causing Pact verification to fail for the wrong reason. Therefore, the consumer declares the precondition `given("order O-700 exists")`; on the provider side, a **state handler** must put the system into that condition before Pact sends the request.

```mermaid
flowchart TD
    A[Consumer Pact: given + request + response]
    B[Pact JUnit 5 reads interaction]
    C[Spring Test starts ApplicationContext]
    D[Pact invokes @State in test class]
    E[State method calls Spring fixture bean]
    F[Fixture prepares test DB / downstream]
    G[Pact sends HTTP to real Spring Boot]
    H[Pact compares response with contract]
    A --> B --> D --> E --> F --> G --> H
    C --> D
    C --> G
```

The components have distinct responsibilities:

| Component | Purpose | Should Not Be Used To |
|---|---|---|
| Pact `given(...)` | Names the precondition in the contract | Execute SQL inside consumer tests |
| Pact `@State` | Marks the callback setting up preconditions during provider verification | Replace controllers or return HTTP responses directly |
| Spring `@SpringBootTest` | Creates the Spring context and can start a real HTTP server | Automatically generate right data for every Pact interaction |
| Spring `@TestConfiguration` / `@Import` | Registers test-only fixtures and dependencies | Accidentally leak test beans into production |
| Spring `@Autowired` | Injects repositories, services, or fixtures into tests | Guarantee setup transactions committed merely by injecting |
| Pact `HttpTestTarget` | Points the verifier to the real HTTP target | Mock the provider under test |
| JUnit `@TestTemplate` | Lets Pact generate verification runs per interaction | Prepare business state instead of `@State` |

**Rule of thumb:** Pact decides *when and which state must be prepared*; Spring supplies *the beans and configuration to prepare it*; the real provider application decides *what response is returned*.

## 2. Provider Verification Flow in a Spring Boot Test

A typical test suite follows these steps:

1. JUnit instantiates the test class and Spring Test loads `ApplicationContext` (for example with the `contract` profile).
2. Spring starts `order-service` on a test port, creating repositories and registered fixture beans.
3. Pact loads contracts from a local directory or Pact Broker, selecting interactions matching the provider name.
4. For each interaction, Pact invokes the `@State` method whose name matches `given(...)` (if a state is declared).
5. The method uses Spring beans to reset/seed data or configure test dependencies.
6. Pact sends the request to the HTTP target of `order-service` and compares status, headers, and body against matching rules.
7. CI records PASS/FAIL; if using Pact Broker with publishing enabled, results can be published under the provider version.

**Distinguish two execution phases:** consumer contract tests using the Pact mock server **do not run** the provider's Spring state handlers. `@State` handlers only matter when **provider verification** executes against the real provider. Having a state name in a Pact file does not automatically create tables, customers, or orders.

## 3. Library Configuration for Spring Test and Pact JUnit 5

Example Maven dependencies for a Spring Boot project with proper version management:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>

    <dependency>
        <groupId>au.com.dius.pact.provider</groupId>
        <artifactId>junit5</artifactId>
        <version>${pact.version}</version>
        <scope>test</scope>
    </dependency>
</dependencies>
```

`pact.version` is a property that should be set to a **Pact JVM version compatible** with your project's JDK, Spring, and JUnit Platform/Jupiter versions. Do not inject arbitrary standalone JUnit versions that skew the dependency management provided by Spring Boot. The project may also add test database libraries, Testcontainers, or WireMock depending on the environment.

With Gradle Kotlin DSL, the equivalent can be:

```kotlin
dependencies {
    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("au.com.dius.pact.provider:junit5:PACT_VERSION")
}

tasks.test {
    useJUnitPlatform()
}
```

`PACT_VERSION` is a placeholder, not a directly downloadable version. Maven Surefire/Failsafe or the Gradle test task must actually discover JUnit 5 `@TestTemplate` tests. If JUnit executes **0 tests**, never conclude the provider verified the contract. If using a Pact JVM line with dedicated Spring integration, consult the exact version's documentation when choosing extensions/targets; the examples below use **HTTP provider verification** against a real Spring Boot server.

## 4. From Consumer `given(...)` to Provider `@State`

The consumer can declare an interaction with the Pact Java DSL:

```java
@Pact(consumer = "checkout-app", provider = "order-service")
RequestResponsePact existingOrderContract(PactDslWithProvider pact) {
    return pact
        .given("order O-700 exists")
        .uponReceiving("get an existing order")
            .method("GET")
            .path("/orders/O-700")
            .headers("Accept", "application/json")
        .willRespondWith()
            .status(200)
            .headers("Content-Type", "application/json")
            .body(new PactDslJsonBody()
                .stringValue("orderId", "O-700")
                .stringValue("status", "CREATED"))
        .toPact();
}
```

The consumer test must call **`checkout-app`'s real HTTP client** against the Pact mock server; merely defining a `@Pact` method without calling the client proves nothing about production requests. After the consumer test passes, the Pact file contains the state name `order O-700 exists` and is supplied to the provider (locally or via Broker).

The provider needs a method annotated with **the exact matching state name**:

```java
@State("order O-700 exists")
void orderExists() {
    orderStateFixture.prepareExistingOrder("O-700", "CREATED");
}
```

Pact invokes this method **before sending the request for the corresponding interaction**. `orderStateFixture` here is a Spring bean responsible for preparing data, not an API created by Pact.

| Consumer Element | Provider Element | Mandatory Correspondence |
|---|---|---|
| `provider = "order-service"` | `@Provider("order-service")` | Same provider name |
| `given("order O-700 exists")` | `@State("order O-700 exists")` | Same state name |
| `GET /orders/O-700` | Request sent by Pact to Spring HTTP server | Path/method must be handled by provider |
| `200` and order JSON | Result from real controller/service | Matches promised matchers/values |

If the consumer renames a state and forgets to update the handler, the verifier may report a missing callback. Do not "fix" it by deleting `given` when data still needs setup.

## 5. Provider Test Class Template Integrating Spring Boot and Pact

The example below uses `@SpringBootTest` to start the real app on a random port, `@Import` to bring test fixtures into the context, `@Autowired` to inject the fixture, and `@State` to wire each precondition.

```java
import au.com.dius.pact.provider.junit5.HttpTestTarget;
import au.com.dius.pact.provider.junit5.PactVerificationContext;
import au.com.dius.pact.provider.junit5.PactVerificationInvocationContextProvider;
import au.com.dius.pact.provider.junitsupport.Provider;
import au.com.dius.pact.provider.junitsupport.State;
import au.com.dius.pact.provider.junitsupport.loader.PactFolder;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.TestTemplate;
import org.junit.jupiter.api.extension.ExtendWith;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.context.annotation.Import;
import org.springframework.test.context.ActiveProfiles;

@SpringBootTest(
    classes = OrderServiceApplication.class,
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@ActiveProfiles("contract")
@Import(OrderContractTestConfiguration.class)
@Provider("order-service")
@PactFolder("src/test/resources/pacts")
class OrderProviderPactTest {

    @LocalServerPort
    int port;

    @Autowired
    OrderStateFixture states;

    @BeforeEach
    void configureTarget(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @State("order O-700 exists")
    void existingOrder() {
        states.prepareExistingOrder("O-700", "CREATED");
    }

    @State("order O-404 does not exist")
    void missingOrder() {
        states.prepareMissingOrder("O-404");
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verifyInteraction(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
```

This is a **test skeleton**: `OrderServiceApplication` is the Spring Boot main class; `OrderContractTestConfiguration` and `OrderStateFixture` are project-defined fixture classes. You need a repository/test database, Pact source configuration, compatible JUnit/Pact dependencies, and an HTTP application exposing those endpoints. The snippet does not claim to compile verbatim without those domain classes.

### Role of Each Annotation

| Annotation or Method | Meaning in Spring/Pact Configuration |
|---|---|
| `@SpringBootTest(... RANDOM_PORT)` | Starts the `ApplicationContext` and Spring HTTP server on a port assigned for the test |
| `@ActiveProfiles("contract")` | Loads contract environment settings rather than production settings |
| `@Import(OrderContractTestConfiguration.class)` | Adds dedicated fixture beans into the test `ApplicationContext` |
| `@Autowired OrderStateFixture` | Injects the Spring bean so `@State` can operate on repositories/dependencies |
| `@Provider("order-service")` | Selects the matching provider name in Pacts |
| `@PactFolder(...)` | Loads Pact files from a local folder; can be replaced with a Broker source |
| `@LocalServerPort` | Retrieves the dynamically assigned Spring server port |
| `@BeforeEach` + `HttpTestTarget` | Points the verifier to the running application |
| `@State` | Prepares preconditions for each interaction |
| `@TestTemplate` + `PactVerificationInvocationContextProvider` | Supplies verification invocations to JUnit and calls `verifyInteraction()` |

`@SpringBootTest` does not invoke `@State`; finding state names and running handlers is handled by the Pact provider verifier. Conversely, `@State` does not create Spring beans or database connections without proper Spring Test configuration.

**Callback discovery note:** this example places `@State` methods **directly inside the verification test class** and delegates to a Spring bean. This keeps the scope of methods visible to Pact JUnit 5 easy to control. Do not assume placing `@State` on an arbitrary `@Component` will be scanned and invoked automatically by Pact; if you want state handlers on beans outside the test class, configure the exact handler-discovery mechanism of your Pact JVM/Spring integration version.

## 6. Registering Fixture Beans with `@TestConfiguration`

Spring `@TestConfiguration` is suited for providing **test-only** beans, such as a class that creates customers and orders. You can declare:

```java
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;

@TestConfiguration(proxyBeanMethods = false)
class OrderContractTestConfiguration {

    @Bean
    OrderStateFixture orderStateFixture(
            OrderRepository orders,
            CustomerRepository customers) {
        return new OrderStateFixture(orders, customers);
    }
}
```

Because the test class has `@Import(OrderContractTestConfiguration.class)`, Spring constructs `OrderStateFixture` from the real repositories of the **test database** and injects it into `OrderProviderPactTest`. There is no need to place fixtures under production component scanning or enable the `contract` profile in customer-facing environments.

A fixture implementation can be structured as:

```java
import org.springframework.transaction.annotation.Transactional;

class OrderStateFixture {
    private final OrderRepository orders;
    private final CustomerRepository customers;

    OrderStateFixture(OrderRepository orders,
                      CustomerRepository customers) {
        this.orders = orders;
        this.customers = customers;
    }

    @Transactional
    public void prepareExistingOrder(String id, String status) {
        // Delete only data belonging to this isolated test scope.
        orders.deleteAll();
        customers.saveAndFlush(
            Customer.fixture("C-101"));
        orders.saveAndFlush(
            Order.fixture(id, "C-101", status));
    }

    @Transactional
    public void prepareMissingOrder(String id) {
        // Actively guarantee this ID does not exist.
        orders.deleteByIdIfPresent(id);
    }
}
```

`Customer.fixture(...)`, `Order.fixture(...)`, and `deleteByIdIfPresent(...)` are **hypothetical project-defined helpers**, not standard JPA or Spring Data APIs. If your repository lacks these methods, implement them by constructing properly mapped entities and checking existence before deletion.

### Why Place `@Transactional` on the Fixture Bean Instead of Only on the Test?

When Pact uses `HttpTestTarget` with `RANDOM_PORT`, the verifier's HTTP request executes on a **server thread/transaction**, separate from the test setup thread. Putting `@Transactional` on a JUnit test method and expecting Spring to roll back changes triggered over HTTP is an error-prone assumption.

The example above invokes a **public method on an injected Spring bean**, allowing Spring's transaction proxy to wrap seed/cleanup work. Once the method completes successfully, the setup transaction can **commit before Pact sends HTTP**, making data visible to the server. This still depends on the actual transaction manager and datasource; never call `deleteAll()` indiscriminately on a database shared by parallel tests.

**Important rule:** calling `this.prepareExistingOrder(...)` from another method **within the same bean** normally bypasses Spring's transaction proxy due to self-invocation. When explicit transactions are required, call fixture methods through the Spring-injected bean or use another explicit transaction mechanism.

## 7. Present, Absent, and Varying Data States

You do not only insert data for the happy path. In contract testing, each scenario needs its own precondition:

| Interaction | `given` | What the State Handler Must Ensure |
|---|---|---|
| Read order succeeds | `order O-700 exists` | Order exists, status `CREATED` |
| Read order fails | `order O-404 does not exist` | This order **does not exist**, even after prior tests |
| Create order with sufficient stock | `customer C-101 exists and SKU-01 has stock` | Valid customer, stock at least requested quantity |
| Create order out of stock | `customer C-101 exists and SKU-01 has no stock` | Valid customer, stock `0` |
| Cancel order disallowed | `order O-701 is already shipped` | Order exists in a state prohibiting cancellation |

Example state preparing a `404` error:

```java
@State("order O-404 does not exist")
void missingOrder() {
    states.prepareMissingOrder("O-404");
}
```

Do not just "skip inserting `O-404`" and assume it is absent: the test database might hold records from an earlier run. Error states are also **active preconditions** that must be guaranteed. If the provider returns `200` due to leaked data, that is a fixture bug rather than a genuine API mismatch.

To avoid conflicts, do not make `GET /orders/O-700` depend on `POST /orders` running beforehand to create the order. Pact does not guarantee interaction ordering for data setup. Every `@State` must be self-sufficient, repeatable, and parallel-safe when infrastructure allows.

## 8. Parameterized Provider States and Dynamic IDs in Spring

When multiple interactions share a precondition pattern, Pact can carry **provider state parameters** in specification/JVM versions that support them. Conceptual example of state metadata:

```json
{
  "name": "an order with specified status exists",
  "params": {
    "orderId": "O-700",
    "status": "CREATED"
  }
}
```

This JSON snippet illustrates **provider-state metadata**, not a complete Pact file ready to publish. The provider callback can accept a `Map`:

```java
@State("an order with specified status exists")
void orderWithStatus(Map<String, Object> params) {
    String id = (String) params.get("orderId");
    String status = (String) params.get("status");
    states.prepareExistingOrder(id, status);
}
```

When implementing, check the consumer-side parameter DSL API and the callback signature supported by **your Pact JVM version**. Never feed unvalidated user request values into database fixtures: state parameters are controlled test data and should be validated if they can originate from untrusted sources.

If the database **auto-generates IDs**, the state handler can return a `Map` for a **Provider State generator**:

```java
@State("an order exists with generated ID")
Map<String, Object> generatedOrder() {
    String id = states.createOrderAndReturnGeneratedId("CREATED");
    return Map.of("orderId", id);
}
```

Where supported by the Pact DSL/specification, a generator can use an expression like `${orderId}` to substitute the ID in the request path or response expectation. During the consumer mock test, an example such as `O-EXAMPLE` is still used; during provider verification, the `orderId` key in the returned `Map` supplies the actual value.

**Distinction:** state parameters are **inputs** to the callback; the `Map` returned by the callback provides **output values** for generators; matching rules decide which response values are valid. Generators do not replace database fixtures, and placing `${orderId}` in a path string normally does not create generator metadata on its own.

## 9. Bringing External Dependencies into the Spring Test Context

Not all preconditions live in a repository. Suppose `order-service` calls `inventory-service` to check stock before accepting an order. To verify a `409 OUT_OF_STOCK` response, `@State` may need to configure an inventory stub returning stock `0`, while **`order-service` still runs for real**.

```text
Pact verifier
   |
   | POST /orders
   v
Real Spring order-service
   |                 |
   | Test DB         | GET /inventory/SKU-01
   v                 v
Order repository     WireMock inventory stub
                     returns availableQuantity = 0
   |
   v
order-service itself returns 409 OUT_OF_STOCK
```

With WireMock acting as the downstream server, its base URL can be injected into the Spring context via `@DynamicPropertySource`:

```java
private static final WireMockServer INVENTORY =
    new WireMockServer(wireMockConfig().dynamicPort());

static {
    INVENTORY.start();
}

@DynamicPropertySource
static void inventoryProperties(DynamicPropertyRegistry registry) {
    registry.add("inventory.base-url", INVENTORY::baseUrl);
}
```

The property name `inventory.base-url` in the example **must match** `order-service`'s real inventory HTTP client configuration. `WireMockServer`, `wireMockConfig`, and `DynamicPropertyRegistry` require appropriate imports and dependencies. This is an illustrative config snippet; the project must manage server lifecycle and shut it down appropriately. If multiple test classes share the Spring context cache, never stop a shared stub while cached contexts retain the old URL. For parallel runs, avoid a single global WireMock instance being reset by concurrent tests.

State callbacks can control the stub:

```java
@State("customer C-101 exists and SKU-01 has no stock")
void outOfStock() {
    states.prepareActiveCustomer("C-101");

    INVENTORY.resetAll();
    INVENTORY.stubFor(
        get(urlEqualTo("/inventory/SKU-01"))
            .willReturn(okJson("""
                {"sku":"SKU-01","availableQuantity":0}
                """)));
}
```

`states.prepareActiveCustomer` is an example helper; `get`, `urlEqualTo`, and `okJson` are WireMock DSL methods with static imports. The expected Pact outcome is that `order-service` itself translates stock 0 into `409` and the error JSON agreed with the consumer. **Never mock `POST /orders` to return `409` directly**: doing so skips the exact provider implementation under verification.

If using `@MockBean`/`@MockitoBean` (depending on Spring Boot/Spring Framework generation), only replace **dependencies behind the boundary under test**, never the controller/service generating the HTTP response being verified. If consumers require assurance that an HTTP client sends the right request to inventory, a separate contract test at the inventory boundary may be needed; `order-service` provider verification with checkout does not automatically cover every downstream detail.

## 10. Configuring Profiles and Protecting the Spring Environment

`@ActiveProfiles("contract")` selects properties and beans tailored to provider verification, yet **a profile only takes effect if the application actually defines configuration for that profile**. Conceptual test YAML configuration:

```yaml
spring:
  datasource:
    url: jdbc:h2:mem:contracttest
    username: sa
    password: ""

inventory:
  base-url: http://localhost:9999
```

This is solely an **illustrative configuration example**, not a file created in this task and not a URL to hardcode across projects. When using WireMock on a dynamic port, `@DynamicPropertySource` must supply the real `inventory.base-url` so requests do not hit port `9999`. For the test database, use H2 or Testcontainers depending on the required fidelity to production; where SQL/JPA behavior matters, using a production-like engine detects discrepancies far better.

Preventive rules:

- Never point provider verification to a production database or accounts containing real customer data.
- Never place secrets, access tokens, or Broker credentials in repositories or Pact files; use CI secrets and library-supported configuration.
- Never enable the `contract` profile in production deployments.
- Never place test-only fixture beans under production component scanning; `@TestConfiguration` and `@Import` keep their scope bounded.
- With Spring Security, ensure verifier requests carry authentication **as defined by the contract**. Never disable all security just to turn a `401` request into `200`.
- For clocks, caches, message brokers, or background jobs, use controlled test dependencies whenever they make responses vary by time or environment.

## 11. Transactions, Cleanup, Context Caching, and Parallel Execution

This is where provider states often pass when run individually yet fail in CI:

| Situation | Why It Happens | Fix |
|---|---|---|
| `@State` inserts order yet HTTP GET returns `404` | Setup uncommitted or server uses a different datasource | Check app datasource and transaction boundaries; commit fixtures prior to HTTP |
| Passes alone, whole suite fails | Interactions share data or rely on run order | Each `@State` resets/seeds full preconditions |
| Concurrent tests wipe out each other's orders | `deleteAll()` or WireMock `resetAll()` on shared resources | Use separate schemas/containers/stubs or serialize the suite |
| Cached Spring context uses a stopped stub | Context cache retains URL from previous `@DynamicPropertySource` | Align resource lifecycle with context lifecycle |
| `@Transactional` on test class fails to roll back side effects | HTTP server runs in a different transaction | Explicit cleanup or database isolation; do not assume rollback |
| Fixture method has `@Transactional` yet no real transaction | Self-invocation, bean bypassed Spring proxy, or wrong transaction manager | Call public method via injected Spring bean; check tx configuration |
| `@DirtiesContext` everywhere makes tests slow | Context is rebuilt after every interaction | Use only when a test genuinely mutates context config that fixtures cannot reset |

**Viable structure:** keep `@State` callbacks concise in the test class, delegating to a fixture bean with business-oriented methods such as `prepareExistingOrder`, `prepareMissingOrder`, and `prepareOutOfStock`. The fixture bean handles transactions/cleanup, while test config manages datasources, HTTP targets, and stub endpoints. This separation lets Pact authors understand state names without knowing database internals.

Never use another Pact interaction to set up data; assuming `POST` runs before `GET` destroys verification independence. Avoid putting all setup into `@BeforeEach` when interactions need different states: `@BeforeEach` fits shared HTTP target setup and defaults, whereas `@State` handles interaction-specific preconditions.

## 12. Does Spring State Configuration Change When Using a Broker as the Pact Source?

No. The difference lies in the **contract source**, not how Spring prepares data. For instance, replace:

```java
@PactFolder("src/test/resources/pacts")
```

with a Broker source configuration:

```java
@PactBroker(url = "https://broker.example.invalid")
```

inside an appropriate suite/profile, with real URLs, credentials, and consumer version selectors matching **your Pact JVM version**. `example.invalid` is purely illustrative and unreachable. `@State` methods, `@Autowired` fixtures, `@SpringBootTest`, `@LocalServerPort`, and `HttpTestTarget` retain the same roles. Avoid registering multiple conflicting loaders on one suite without defining the exact Pact scope to read.

In CI, consumer tests generate and publish Pacts with a **consumer version**; provider verification picks the relevant Pacts, executes states and HTTP interactions, and publishes results with a **provider version**. When Pact Broker is fully configured, mechanisms such as `can-i-deploy` can check deployability of versions intended to run together.

If the Broker selects **0 Pacts** or JUnit executes **0 interactions**, a build without fatal errors still creates zero compatibility evidence. Always inspect executed interaction counts and selected selectors rather than just looking at CI exit status.

### Relation to Spring Cloud Contract

Spring Cloud Contract typically manages a contract DSL to generate provider tests and stubs. When generated tests run in Spring, there is still a need to prepare data via test configuration, base classes, fixture beans, or tool hooks. Yet never assume **Spring Cloud Contract automatically uses Pact `@State` annotations**. The two toolsets load contracts and integrate with tests differently; what they share is that **the real provider must be verified in the right state**, and stubs/contracts must reflect what consumers require.

## 13. Diagnostic Workflow When Provider State Fails to Work

Suppose Pact verification expects `200` but receives `404`. Instead of editing matchers immediately, check in order:

1. **Were Pacts loaded?** Does `@Provider` match, did the local/Broker source select the right contract, and did JUnit execute interactions?
2. **Was the state handler found?** Match `given(...)` against `@State(...)` character-for-character, and verify the method sits on a class recognized by Pact JUnit.
3. **Did the Spring context inject the fixture?** If `states` is `null`, check `@Import`, `@TestConfiguration`, and test packages/modules.
4. **Did the fixture create the right data?** Check IDs, statuses, customer/order relations, and the actual datasource; did setup commit before HTTP?
5. **Did Pact hit the right HTTP server?** Check `@LocalServerPort` and `HttpTestTarget` to rule out hitting a stale instance.
6. **Did external dependencies skew behavior?** Mismatched inventory stub paths, stale caches, or security blocking requests can alter responses.
7. **Only after confirming preconditions are right**, analyze genuine mismatches in status, headers, JSON, or matching rules.

Symptom table:

| Symptom | Where to Check First |
|---|---|
| "No state change handler found" or equivalent | `given`/`@State` names, callback placement, Pact extension |
| `NoSuchBeanDefinitionException` when injecting fixture | `@TestConfiguration` and `@Import` |
| `LazyInitializationException` or missing data | Transaction boundaries, JPA, and HTTP server datasource |
| `404` after inserting record | Wrong ID, uncommitted transaction, different target or database |
| Unexpected `403`/`401` | Spring Security, tokens/headers, and test profile |
| Unexpected `409` | Stock state or downstream stub misconfigured |
| JUnit runs zero interactions | Pact loader, provider name, JUnit Platform, and source selectors |
| Passes alone, fails when run together | Shared fixtures, Spring context cache, parallel execution |

## 14. Pre-Readiness Checklist for State Configuration

- [ ] Consumer defines `given(...)` expressing the precondition required by the interaction.
- [ ] Provider test uses `@SpringBootTest` with the right application and a **real Spring HTTP server**.
- [ ] `@Provider` matches the provider name in Pacts; local/Broker Pact source is explicitly selected.
- [ ] `@State` names match `given` and sit where Pact JUnit discovers them.
- [ ] Fixtures are Spring beans injected cleanly via `@TestConfiguration`/`@Import` or equivalent mechanism.
- [ ] Fixtures set up accurate data, commit transactions, and make state readable prior to HTTP requests.
- [ ] `@BeforeEach` only configures shared HTTP target settings; interaction-specific data belongs to `@State`.
- [ ] Profiles, datasources, and dependency stubs are test-only and never hit production systems.
- [ ] "Does not exist" states actively ensure absence; dynamic-ID states return an accurate `Map` when using generators.
- [ ] Do not mock the controller/service creating the provider response; stub **downstream dependencies** if needed.
- [ ] Tests are repeatable, order-independent, and do not corrupt parallel test data.
- [ ] JUnit executes the expected Pact interactions and compares real status/headers/body.
- [ ] CI records the exact provider version and verifies relevant consumer versions to protect.

**Takeaway:** Integrating provider state into Spring Test is not just slapping `@State` onto a method. It requires wiring **Pact state names** to **Spring-managed fixture beans**, ensuring data and dependencies are ready before requests arrive, and using `HttpTestTarget` so Pact verifies the **real Spring application**. When structured properly, states become reusable, easy to diagnose, order-independent, and reliable enough to catch contract-breaking changes in CI/CD.
