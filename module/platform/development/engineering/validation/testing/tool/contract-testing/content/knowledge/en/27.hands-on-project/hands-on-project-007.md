# Creating the Same HTTP Scenario with Spring Cloud Contract

In contract testing, an HTTP scenario must be described clearly enough so both provider and consumer can test independently. For example, `checkout-service` needs to read order details from `orders-api`. The consumer wants to call `GET /api/orders/ord-100` and receive a confirmed order. If each repository writes its own sample JSON separately, both sides can stay green even though the real API has changed.

Spring Cloud Contract (SCC) solves this with a versioned contract as a shared source. From the same contract DSL, the provider can generate verification tests for its implementation; stub mappings are also generated so the consumer runs its HTTP client without starting the real provider. This exercise builds **the same HTTP scenario** on both sides: defining the contract, preparing provider state, running the generated provider test, generating the stub artifact, and using Stub Runner in the consumer test.

This lesson belongs to the **Hands-on Project** chapter of the Java/Spring contract testing automation module with Pact, Pact Broker, and Spring Cloud Contract. The goal is to understand the full lifecycle of an HTTP interaction in SCC and know what each test proves. Examples use Groovy DSL, Spring Boot, Gradle, JUnit 5, and Spring MVC/MockMvc; plugin versions, BOM, and task syntax must align with the release train your project uses.

## 1. Business Scenario and Contract Boundary

We have two applications:

- **Provider:** `orders-api` owns order data and exposes the HTTP endpoint.
- **Consumer:** `checkout-service` calls the endpoint to display status before completing checkout.

Scenario to test:

```http
GET /api/orders/ord-100
Accept: application/json
```

Expected response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
```

```json
{
  "orderId": "ord-100",
  "status": "CONFIRMED",
  "amountMinor": 12500,
  "currency": "VND"
}
```

The consumer depends on the following:
- Method is `GET`.
- Path has prefix `/api/orders` and order ID.
- Request accepts JSON.
- Response returns HTTP `200`.
- Response has JSON content type.
- `orderId` is the order identifier.
- `status` has value `CONFIRMED` for this scenario.
- `amountMinor` is an integer in minor currency units.
- `currency` specifies the currency unit.

The contract does not need to lock down every provider field. It should protect what the consumer actually uses and the rules the provider commits to. Unrelated fields can be allowed to expand per matching policy.

### 1.1. Test Flow to Build

```mermaid
flowchart TD
    A["SCC Groovy contract"] --> B["Generate provider verification test"]
    A --> C["Generate WireMock stub mapping"]
    B --> D["Run against orders-api"]
    D --> E{"Provider satisfies contract?"}
    E -->|No| F["Fix implementation or contract"]
    E -->|Yes| G["Verification report PASS"]
    C --> H["Package stub JAR"]
    G --> I["Publish verified artifact"]
    H --> I
    I --> J["checkout-service Stub Runner"]
    J --> K["Real consumer HTTP client"]
    K --> L["Consumer assertions"]
```

Provider verification and consumer tests originate from the same contract, yet verify two different behaviors. Provider tests send requests to the real implementation; consumer tests send requests from the real client to a stub server generated from the contract.

## 2. Project Organization and Contract Source

Abbreviated structure of the provider project:

```text
orders-api/
  build.gradle
  src/
    main/
      java/com/example/orders/
        OrderController.java
        OrderService.java
        OrderRepository.java
    test/
      java/com/example/orders/contract/
        BaseContractTest.java
      resources/
        contracts/
          order/
            get-confirmed-order.groovy
```

Directories can be organized by domain or consumer. What matters is that the SCC plugin reads the configured contract DSL directory. Never allow the same interaction to be copied into multiple files without clear ownership.

The consumer project has its own structure:

```text
checkout-service/
  build.gradle
  src/
    main/java/com/example/checkout/
      OrdersClient.java
      OrderView.java
    test/java/com/example/checkout/
      OrdersClientContractTest.java
```

Contract sources live wherever the team agrees to manage them—typically the provider repository or a dedicated contract repository. Consumers receive stub artifacts from the repository; consumers never manually edit generated mappings.

## 3. Configuring Spring Cloud Contract on the Provider

Example Gradle plugin configuration targeting JUnit 5 and `MockMvc`:

```groovy
plugins {
    id 'java'
    id 'org.springframework.boot' version '<spring-boot-version>'
    id 'io.spring.dependency-management' version '<dependency-plugin-version>'
    id 'org.springframework.cloud.contract' version '<scc-version>'
    id 'maven-publish'
}

dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.cloud:spring-cloud-starter-contract-verifier'
}

contracts {
    testFramework = 'JUNIT5'
    testMode = 'MOCKMVC'
    baseClassForTests = 'com.example.orders.contract.BaseContractTest'
    contractsDslDir = file('src/test/resources/contracts')
}

tasks.withType(Test).configureEach {
    useJUnitPlatform()
}
```

This is a guiding configuration; replace placeholders with compatible versions of Spring Boot, Spring Cloud Contract, Gradle, and Java. Dependency management should use the appropriate BOM/release train. Plugin property names may change across versions; verify settings in your project before applying.

### 3.1. Choosing the Test Mode

For Spring MVC, `MOCKMVC` is usually suitable for running generated tests through Spring MVC test infrastructure without opening network ports. Other modes may fit better:
- `WEBTESTCLIENT` for WebFlux or matching reactive clients.
- `EXPLICIT` when the base class supplies a custom trigger mechanism.
- `RANDOM_PORT` or a mode based on a real HTTP server when the network stack must be tested.

Do not pick a mode out of habit. The mode must fit the application and generated test harness.

## 4. Writing the Contract DSL for the HTTP Interaction

Create `get-confirmed-order.groovy`:

```groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    description "returns a confirmed order by id"

    request {
        method GET()
        urlPath($(consumer(regex('/api/orders/[a-z0-9-]+')),
                  producer('/api/orders/ord-100')))
        headers {
            accept(applicationJson())
        }
    }

    response {
        status OK()
        headers {
            contentType(applicationJson())
        }
        body(
            orderId: "ord-100",
            status: "CONFIRMED",
            amountMinor: 12500,
            currency: "VND"
        )
    }
}
```

This DSL snippet describes a request path matching an order ID format and a response for a concrete example. Consumer-side and producer-side values in the SCC DSL play roles depending on the test/generation side; matcher syntax may need adjustment for your SCC release. With this contract, provider verification sends the producer-side example request, while the stub can use the matching consumer-side pattern.

A simpler choice for a first exercise is using an exact path `/api/orders/ord-100`. Expand to matchers supporting multiple IDs only after understanding the flow. Do not make matchers overly broad merely to avoid failing tests.

### 4.1. Contracts Protect Both Request and Response

In the request:
- Method and path must be accurate.
- `Accept` header describes the media type the consumer expects.
- Path matcher must constrain the ID format properly.

In the response:
- Status code.
- `Content-Type`.
- Body fields the consumer depends on.
- Matching rules for dynamic data if applicable.

If the API requires query parameters, authorization, or tenant headers that the consumer depends on, describe them in the contract. Never put real tokens in contract artifacts.

### 4.2. Exact Value or Matcher?

Exact values fit:
- Enums/discriminators such as `status`.
- Currency codes in the scenario.
- Constant response codes/headers.
- Example IDs when the interaction needs a specific provider state.

Matchers fit:
- Dynamically generated IDs matching a format.
- Timestamps.
- UUIDs.
- Number/string fields with valid domains.
- Extensible arrays/fields whose exact contents the consumer does not depend on.

Matchers must describe the exact domain of values the provider is permitted to return. For instance, an overly broad regex could accept empty strings and create false confidence.

## 5. Implementing the Provider Endpoint

The provider implementation must handle the same request. DTO example:

```java
public record OrderResponse(
    String orderId,
    String status,
    long amountMinor,
    String currency
) {}
```

Controller:

```java
@RestController
@RequestMapping("/api/orders")
public class OrderController {

    private final OrderService orderService;

    public OrderController(OrderService orderService) {
        this.orderService = orderService;
    }

    @GetMapping("/{orderId}")
    public ResponseEntity<OrderResponse> getOrder(
            @PathVariable String orderId) {
        return orderService.findById(orderId)
            .map(ResponseEntity::ok)
            .orElseGet(() -> ResponseEntity.notFound().build());
    }
}
```

Service and repository can follow domain design. Provider verification should not call a fake controller or a mock returning canned responses if the goal is verifying the provider implementation. In `MockMvc` mode, requests traverse the real Spring MVC stack and bean wiring in the test context.

### 5.1. Provider State Data

The contract can declare:

```groovy
given("order ord-100 exists")
```

Provider tests must establish the corresponding state. This state is fixture/test setup, not production data. Ensure the order has:
- ID `ord-100`.
- Status `CONFIRMED`.
- Amount `12500`.
- Currency `VND`.

If state is not seeded, the provider may return `404` and verification will fail. Do not edit the contract response to `404` to mask a missing fixture when the business scenario is genuinely an existing order.

## 6. Writing the Base Class for Generated Provider Tests

Base class example:

```java
@SpringBootTest
@AutoConfigureMockMvc
public abstract class BaseContractTest {

    @Autowired
    private OrderRepository orderRepository;

    @BeforeEach
    void prepareProviderState() {
        orderRepository.deleteAll();

        orderRepository.save(new OrderEntity(
            "ord-100",
            "CONFIRMED",
            12500L,
            "VND"
        ));
    }
}
```

This is a skeleton; constructor/entity fields must match your real project. The generated test extends this base class per SCC configuration. When the generator executes the provider interaction, the fixture must establish state consistent with `given`.

### 6.1. Provider State Needs Isolation

Do not rely on data left over from previous tests. Each interaction needs state that can be recreated and cleaned up. If tests run in parallel, `deleteAll` on a shared database can delete another test's data. Use separate databases/schemas/namespaces or distinct fixture keys; serialize the suite only when isolation is not feasible.

### 6.2. Transactions and MockMvc

`MockMvc` usually handles requests in the same test process, yet transaction semantics still depend on Spring test configuration and how repositories/services commit. Do not assume test rollback automatically cleans up every side effect in all modes. With `RANDOM_PORT` or HTTP requests on another thread, the test thread's transaction does not cover the request thread.

## 7. Generating and Running Provider Verification Tests

The SCC plugin reads the contract DSL and generates provider tests. Exact tasks depend on plugin version, though the flow typically includes:
1. Generate tests from contracts.
2. Compile generated sources.
3. Run the JUnit test task.
4. Inspect the report per interaction.

Example command for developers to run in the project:

```bash
./gradlew clean test
```

Or invoke dedicated generation/verification tasks per your plugin version's task names. Never guess task names without checking your project's Gradle task graph.

Provider verification must run against the implementation. If the provider returns:
- HTTP `200` with right body/headers: interaction can PASS.
- HTTP `404` due to missing state: investigate fixtures/provider state.
- Missing `orderId` field or wrong `amountMinor` type: implementation does not satisfy contract.
- Different `Content-Type`: inspect response headers.
- Unmapped path: check controller routing or test mode.

### 7.1. Never Accept a Green Build with Zero Tests

If the contract DSL directory is wrong or generated tests are not discovered by JUnit, the build might run other unit tests and still pass. Check generated test counts and reports. If contract interactions are expected yet zero test invocations occur, never record provider verification as `PASS`.

### 7.2. Provider Verification Evidence

Retain:
- Contract source revision/commit.
- Provider build/version.
- Generated test count.
- JUnit XML/test report.
- Per-interaction results.
- Provider state/test mode.
- Build ID tied to the verification run.

This evidence establishes which contract revision generated the subsequent stub artifact and which provider build satisfied it.

## 8. Generating Stub Mappings and the Stub JAR

The same contract DSL can generate WireMock-compatible stub mappings. The SCC Gradle plugin typically provides a task packaging a stub JAR, commonly named `verifierStubsJar` in standard setups.

Example artifact:

```text
com.example.platform:orders-api:1.4.2:stubs:jar
```

The stub JAR differs from the application JAR:
- Application JAR runs the provider.
- Stub JAR contains HTTP mappings for Stub Runner.
- The same group/artifact/version can have distinct classifiers.

Never edit generated mappings manually. If responses must change, update the contract DSL, regenerate, and re-verify the provider.

### 8.1. Publication

Illustrative Gradle Maven Publish structure:

```groovy
publishing {
    publications {
        mavenJava(MavenPublication) {
            from components.java
            artifact(tasks.named('verifierStubsJar')) {
                classifier = 'stubs'
            }
        }
    }
}
```

This is a guiding example. Depending on version, the SCC plugin may already register the stub artifact in publications; adding it manually again can cause duplicate classifier errors. Inspect publication models/outputs before customizing.

### 8.2. Pre-Publication Gate

An artifact can be generated even when provider verification has not run. If an organization calls an artifact a verified stub, CI must enforce that:
- Generated provider tests exist.
- Required interactions are discovered.
- Tests execute and PASS.
- The stub artifact comes from the same contract revision.
- Artifact version/digest is immutable.
- Publication runs only after the gate succeeds.

The `stubs` classifier indicates artifact type only—not certification of provider compatibility.

## 9. Consumer Client Using the Real HTTP Abstraction

The consumer needs a client calling the exact API. Example simple Java client using `RestClient`:

```java
@Component
public class OrdersClient {

    private final RestClient restClient;

    public OrdersClient(RestClient.Builder builder,
                        @Value("${orders.api.base-url}") String baseUrl) {
        this.restClient = builder.baseUrl(baseUrl).build();
    }

    public OrderView findById(String orderId) {
        return restClient.get()
            .uri("/api/orders/{id}", orderId)
            .accept(MediaType.APPLICATION_JSON)
            .retrieve()
            .body(OrderView.class);
    }
}
```

The example uses Spring Framework's `RestClient`; if the project uses `WebClient`, Feign, or `RestTemplate`, preserve that actual abstraction. Consumer contract tests should use the exact same client bean/interceptors/serialization as production, changing only the base URL to point to the stub server generated from the contract.

DTO:

```java
public record OrderView(
    String orderId,
    String status,
    long amountMinor,
    String currency
) {}
```

If consumer tests build a separate client different from the production client, they can miss path/header/auth defects in the real client.

## 10. Configuring Stub Runner on the Consumer

The consumer project needs the Stub Runner dependency matching the Spring Boot/SCC release train. Illustrative configuration:

```java
@SpringBootTest
@AutoConfigureStubRunner(
    ids = "com.example.platform:orders-api:1.4.2:stubs:0",
    stubsMode = StubRunnerProperties.StubsMode.REMOTE
)
class OrdersClientContractTest {

    @StubRunnerPort("orders-api")
    int ordersPort;

    @Autowired
    OrdersClient ordersClient;

    @Test
    void readsConfirmedOrder() {
        OrderView order = ordersClient.findById("ord-100");

        assertEquals("ord-100", order.orderId());
        assertEquals("CONFIRMED", order.status());
        assertEquals(12500L, order.amountMinor());
        assertEquals("VND", order.currency());
    }
}
```

This is a skeleton. The test context must configure the base URL pointing to the right Stub Runner port. How you inject the dynamic port into client properties must align with your Stub Runner version and context lifecycle. Do not write a static `DynamicPropertySource` as if it can read an instance field `ordersPort`; those two lifecycles are incompatible.

A common approach uses SCC's annotation/property support to bind the stub port to a property, then injects that property into the client bean. Verify API and property names for your exact version. Goals:
- Stub Runner resolves the exact artifact.
- The server starts on a dynamic port.
- The consumer client's base URL points to that server.
- Tests never call the real provider or staging.

### 10.1. Local, Remote, and Classpath Modes

- `LOCAL`: fetches stubs from an installed local Maven repository.
- `REMOTE`: fetches stubs from a shared repository.
- `CLASSPATH`: uses stub resources on the test classpath.

Choose the mode matching where the artifact actually resides. Local success does not prove the remote repository holds the artifact.

## 11. The Same Interaction on the Consumer

The consumer test invokes the real client and asserts the result:

```java
@SpringBootTest
@AutoConfigureStubRunner(
    ids = "com.example.platform:orders-api:1.4.2:stubs:0",
    stubsMode = StubRunnerProperties.StubsMode.REMOTE
)
class OrdersClientContractTest {

    @Autowired
    OrdersClient ordersClient;

    @Test
    void readsConfirmedOrder() {
        OrderView order = ordersClient.findById("ord-100");

        assertEquals("ord-100", order.orderId());
        assertEquals("CONFIRMED", order.status());
        assertEquals(12500L, order.amountMinor());
        assertEquals("VND", order.currency());
    }
}
```

This is a skeleton; the test context must configure the base URL pointing to the Stub Runner port. If the base URL still points to a real provider address, the test may hit a real service or fail connection even while the stub server is running.

### 11.1. Same Scenario Means Same Behavior, Not Shared Code

Provider verification and consumer tests do not need to share Java DTOs or source code. They share contract expectations:
- Provider must return a matching response.
- Stub must return the response described by the contract.
- Consumer client must send a matching request and handle the response.

Sharing DTOs between producer and consumer can reduce boilerplate, yet can also mask schema drift if both update the library together. Independent contracts still require compatibility checks.

### 11.2. Consumer Tests Do Not Verify the Provider

A consumer test passing against a stub proves only that the consumer client is compatible with the fetched stub/contract. It does not prove the deployed provider version satisfies the contract. That evidence comes from provider verification or the corresponding compatibility/deployment process.

## 12. Comparing the Same Interaction Across Both Sides

| Property | Contract DSL | Provider verification | Consumer Stub Runner test |
|---|---|---|---|
| Method | `GET` | Real request sent to provider | Real client sends `GET` |
| Path | `/api/orders/ord-100` | Controller route invoked | Client URI matched |
| `Accept` | JSON | Provider receives header | Stub matcher verifies header |
| Status | `200` | Provider must return `200` | Stub returns `200` |
| `Content-Type` | `application/json` | Provider response header | Consumer decoder receives JSON |
| `orderId` | `ord-100` | Provider body has right ID | Client DTO has right ID |
| `status` | `CONFIRMED` | Provider body has status | Consumer reads status |
| `amountMinor` | `12500` | Provider returns matching integer/number | Consumer parses number properly |
| `currency` | `VND` | Provider returns currency | Consumer uses right currency |

If provider verification fails, fix the implementation or contract per business decision. If the provider passes yet the consumer fails, inspect client path/headers/decoder/base URL and stub version. If both pass yet production fails, investigate deployment/config/network/version selection outside these two tests.

## 13. Extending the Scenario: Order Not Found

Another contract can describe `404`:

```groovy
Contract.make {
    description "returns not found for an unknown order"

    request {
        method GET()
        urlPath("/api/orders/ord-404")
        headers {
            accept(applicationJson())
        }
    }

    response {
        status NOT_FOUND()
    }
}
```

This scenario should have an explicit provider state: the order does not exist. Never rely on accidental database state. Consumer tests can verify that the client classifies `404` into the proper domain result or exception.

### 13.1. Do Not Overfit to One Response Example

A single happy-path contract does not replace error-path interactions when the consumer must handle them. Add interactions for `404`, `400`, or `409` when that is behavior the consumer depends on. Do not put every imaginable status code into contracts; focus on real behavior.

## 14. Matching Rules for Dynamic Data

If IDs, timestamps, or correlation IDs are generated dynamically, use matching rules rather than locking exact values. Conceptual example:

```groovy
body(
    orderId: $(consumer(regex('ord-[a-z0-9-]+')),
               producer('ord-100')),
    status: "CONFIRMED",
    amountMinor: $(consumer(regex('[0-9]+')),
                   producer(12500)),
    currency: "VND"
)
```

Exact matcher syntax and regex data types must match your SCC DSL version. In particular, never let a JSON number accidentally turn into a string merely because a regex matcher expresses text. Use number-aware matchers when protecting numeric semantics.

### 14.1. Consumer Examples Must Fit the Producer Matcher

If the producer-side matcher allows only `ord` followed by digits yet the consumer example is `order-100`, stub examples and provider matchers contradict each other. Pick examples inside the matcher domain. If `amount` is a positive integer, do not use a matcher that permits empty strings or negative numbers.

### 14.2. Semantic Assertions

Type/regex matchers cannot verify by themselves:
- Whether amounts use minor or major currency units.
- Whether timestamps are UTC or local time.
- What enum values mean.
- Which tenant an ID belongs to.
- Whether currency belongs to the allowed domain set.

Use contract examples and provider/consumer semantic tests to protect these invariants.

## 15. Diagnosing Disagreements Between Provider and Consumer Tests

| Symptom | Possibility | How to investigate |
|---|---|---|
| Provider test fails with `404` | Missing state fixture or wrong route | Provider state, controller mapping |
| Provider test fails on body | Implementation differs from contract | JSON fields/types/matchers |
| Stub Runner fails to download artifact | Stub JAR not published or wrong coordinates | Group/artifact/version/classifier/repository |
| Stub server runs yet consumer gets `404` | Request path/header/query mismatch | Client URI and generated mapping |
| Consumer gets stale body | Stale/cached stub version | Resolved coordinates/digest |
| Provider passes, consumer fails | Client/decoder/base URL or stub selection | HTTP client configuration |
| Consumer passes, provider has not run | Missing provider evidence | Provider CI reports/gates |
| Build green with zero generated tests | Test discovery / DSL directory issue | Generated sources / JUnit report |
| Local passes, CI fails | Repository mode/credentials/version difference | Compare resolved artifacts and configs |
| Provider test state flakes | Shared DB / parallel test data | Isolate fixtures and test contexts |

Never edit stub mappings manually to make a consumer pass if the contract source or producer implementation is still wrong. Fix the source, regenerate, and re-verify.

## 16. Version and Publication Management

Stub artifacts need versions so consumers know the exact contract revision in use. Example:

```text
orders-api:1.4.1:stubs
orders-api:1.4.2:stubs
```

Never overwrite `1.4.2` with different mappings. Consumer tests must pin versions or record resolved versions/digests. In release workflows, provider verification and stub artifacts must tie to the same contract revision; artifact publication runs only after the gate PASSES.

If using Pact Broker elsewhere in the module, do not confuse Pact version selection with SCC Maven classifiers. SCC Stub Runner typically fetches stub JARs from a Maven/Ivy repository; Pact Broker stores Pact contracts and verification/deployment records. Both systems can participate in CI, though their artifact formats and evidence models differ.

## 17. Step-by-Step Hands-On Exercise

### Step 1 — Lock Down the Interaction

Document clearly:
- Provider: `orders-api`.
- Consumer: `checkout-service`.
- Request: `GET /api/orders/ord-100`.
- Header: `Accept: application/json`.
- Response: `200` JSON.
- Fields: `orderId`, `status`, `amountMinor`, `currency`.

### Step 2 — Write the Contract

Create an SCC Groovy contract in the configured directory. Provide a readable description and provider state for the existing order. Confirm matchers are not overly broad.

### Step 3 — Prepare the Provider

Implement the controller/service to return the response. Write a base class seeding the exact provider state and ensuring test isolation.

### Step 4 — Generate and Run Provider Tests

Run generation/test tasks suited to your SCC plugin version. Confirm generated tests are discovered and the interaction actually executes. Read the report; never accept zero tests.

### Step 5 — Package the Stub JAR

Build the stub artifact from the same contract revision. Verify the `stubs` classifier, coordinates, JAR contents, and mappings.

### Step 6 — Publish the Artifact

Publish to a repository accessible to the consumer. Use an immutable version. If calling the artifact verified, gate publication on provider test results.

### Step 7 — Configure Consumer Stub Runner

Pin group/artifact/version/classifier. Choose `LOCAL`/`REMOTE`/`CLASSPATH` matching the source. Inject the dynamic stub port into the client base URL.

### Step 8 — Run the Consumer Test

Use the real HTTP client bean of `checkout-service`. Call the target method and assert DTO/domain behavior. Confirm the test does not call the live provider runtime.

### Step 9 — Test a Breaking Change

Change the provider response from `orderId` to `id` in the implementation without updating the contract. Provider verification must fail if the contract requires `orderId`. Consumer tests with the old stub may still pass; this is why independent provider verification is essential.

### Step 10 — Fix and Release a New Version

Restore behavior or design a versioned migration. Run provider verification, regenerate stubs, and publish a new version; update the consumer in a controlled manner.

## 18. What to Record in CI

A practical pipeline should record:
- Contract commit/digest.
- Provider application version/commit.
- Generated provider test count.
- Provider JUnit report.
- Stub artifact coordinates/classifier/digest.
- Repository publication result.
- Consumer resolved stub version.
- Consumer test report.
- CI run links and branch metadata.

Do not collapse two test results into a single unexplained "contract green" status. Provider verification `PASS` and consumer Stub Runner `PASS` are two distinct pieces of evidence. If either did not run, record missing evidence.

### 18.1. Minimum Gate

- Provider verification must run all expected interactions.
- Never publish verified stubs if provider tests fail, skip, or run `0` tests.
- Stub artifacts must come from the exact verified contract revision.
- Consumers must resolve exact immutable artifacts.
- Consumer tests must use the proper Stub Runner port.
- Build reports must be traceable to versions.

## 19. Exercise Completion Checklist

### Contract
- [ ] An SCC contract describes the same HTTP interaction.
- [ ] Provider/consumer names and description are clear.
- [ ] Method/path/headers are specified.
- [ ] Status/content type/body are specified.
- [ ] Matching rules protect critical fields and semantics.
- [ ] Provider state describes the exact scenario data.

### Provider
- [ ] Controller/service implement the interaction.
- [ ] Base class prepares state.
- [ ] Generated tests are produced.
- [ ] JUnit discovers and executes the interaction.
- [ ] Provider verification PASSES.
- [ ] Test report ties to provider build and contract revision.

### Stub
- [ ] Stub mappings are generated from the same contract.
- [ ] Stub JAR carries the `stubs` classifier.
- [ ] JAR contains accurate mappings.
- [ ] Artifact coordinates/version are immutable.
- [ ] Publication runs after the verification gate.
- [ ] Consumer repository can resolve the artifact.

### Consumer
- [ ] Stub Runner uses accurate coordinates/classifier.
- [ ] `LOCAL`/`REMOTE`/`CLASSPATH` mode is accurate.
- [ ] Stub server starts.
- [ ] Client base URL uses the dynamic stub port.
- [ ] Test invokes the real HTTP client.
- [ ] Assertions verify consumer behavior.
- [ ] Consumer does not call the real provider.

## Conclusion

The same HTTP scenario in Spring Cloud Contract starts from one versioned contract DSL. The provider uses that contract to generate verification tests run against its implementation with prepared provider state; the consumer uses stub mappings generated from that same contract to run its real HTTP client via Stub Runner. Both sides thus verify the exact same method, path, headers, status, and body—at two distinct boundaries.

A green consumer test proves only that the client is compatible with the resolved stub; it does not substitute for provider verification. Likewise, a generated stub JAR does not by itself prove the provider PASSED. Confirm generated tests actually run, gate publication on verification results, pin classifiers/versions, and tie artifacts to contract revisions. When an implementation change causes provider tests to fail, the contract has caught drift before consumers encounter errors in integration environments.
