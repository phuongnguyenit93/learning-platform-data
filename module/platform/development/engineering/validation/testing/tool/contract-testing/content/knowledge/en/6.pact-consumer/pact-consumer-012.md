# Avoiding Hand-Written Pact Files or Testing with Mocked Calls Instead of the Real Client

In **consumer-driven contract testing**, a Pact file is not merely JSON describing an HTTP API. It must be **generated from tests running the real consumer code**: the consumer sends a request to the Pact mock server, the mock server verifies the request, returns the declared response, and the consumer processes that response. Once the test passes, the Pact is used to verify the real provider.

Two practices that very easily produce **false green** results are **hand-writing/editing Pact JSON files** and **sending an HTTP request constructed ad hoc inside the test instead of calling the production client**. Both can yield a Pact that looks valid—even making provider verification succeed—while missing bugs inside the application's real HTTP call path.

This lesson belongs to the **Pact consumer** section of automating contract testing using Java/Spring, Pact, Pact Broker, and Spring Cloud Contract. We will distinguish contract generation sources from descriptive documentation, identify both anti-patterns, build consumer tests calling the real client, and connect results with provider verification, versioning, and CI/CD.

## 1. What Must a Pact Prove on the Consumer Side?

Suppose `checkout-app` (consumer) needs to call `order-service` (provider) to create an order:

```http
POST /orders HTTP/1.1
Content-Type: application/json

{
  "customerId": "C-101",
  "sku": "SKU-01",
  "quantity": 2
}
```

The provider returns a success example:

```http
HTTP/1.1 201 Created
Content-Type: application/json

{
  "orderId": "O-9001",
  "status": "CREATED"
}
```

For checkout, code `201`, field `orderId`, and value `status = CREATED` are the elements needed to continue the order confirmation flow. The exact value of `orderId` may vary. This is an illustrative API in the lesson, not a mandatory Pact rule.

A useful consumer contract test must traverse this entire path:

```mermaid
flowchart TD
    A[Test calls real consumer function or adapter]
    B[Real client serializes DTO and sends HTTP]
    C[Pact mock server verifies request]
    D[Mock server returns sample response]
    E[Real client decodes response and handles status]
    F[Test asserts client outcome or error]
    G[Pact file generated from interaction]
    A --> B --> C --> D --> E --> F --> G
```

Two kinds of evidence must be kept distinct:

| Step | What it can prove | What it cannot yet prove |
|---|---|---|
| **Consumer test** running with Pact mock server | Consumer client can send matching requests and handle committed responses | Whether the real provider satisfies those requests |
| **Provider verification** running with published Pact | A provider version returns responses matching the defined interactions | Whether the Pact actually represents the production client if the consumer test was written poorly |
| **Pact Broker** storing versions and results | Which version pairs have been verified together | Whether consumer tests exercised the real client or just sent simulated requests |

The first condition is the foundation of the entire chain: **if the Pact is not generated from real consumer behavior, subsequent compatibility may only be compatibility with an imaginary description**.

## 2. First Anti-Pattern: Hand-Writing Pact JSON Files

A Pact file contains fields such as consumer/provider names, an `interactions` list, requests, responses, provider states, matchers, generators, and specification metadata. Because it is JSON, newcomers may think they can just draft the file and push it to Pact Broker.

Structurally **abbreviated example, for reading comprehension only, not an artifact to publish**:

```json
{
  "consumer": { "name": "checkout-app" },
  "provider": { "name": "order-service" },
  "interactions": [
    {
      "description": "create order",
      "request": {
        "method": "POST",
        "path": "/orders",
        "headers": { "Content-Type": "application/json" },
        "body": {
          "customerId": "C-101",
          "sku": "SKU-01",
          "quantity": 2
        }
      },
      "response": {
        "status": 201,
        "body": {
          "orderId": "O-9001",
          "status": "CREATED"
        }
      }
    }
  ]
}
```

Nothing in this JSON proves `checkout-app` code actually sent `POST /orders` or serialized the `customerId` field accurately. For instance, if the production client uses a Jackson config that sends `customer_id`, while the hand-written Pact still states `customerId`, the provider may pass verification against the JSON file while real consumer integration fails.

Creating or editing Pacts by hand also leads to:

- **Drift from source code:** editing the client while forgetting the Pact or vice versa; tests fail to detect discrepancies.
- **Wrong matcher semantics:** accidentally pinning a random ID or loosening enum/error code constraints too far.
- **Lack of reproducibility:** CI cannot regenerate that exact file from consumer code at a commit.
- **Loss of provenance:** a hand-edited file gets published under an old consumer version.
- **False deployment signals:** Pact Broker records the provider satisfying a description never verified by the real client.

**The right approach:** use Java DSL inside consumer tests as the description source; let Pact generate JSON when tests run. You may **read, diff, save as build artifacts, and review** generated Pact files. If content is wrong, edit the DSL or client code, rerun tests, and inspect the new output. Never edit generated files to force provider verification green.

This distinction matters when comparing with **Spring Cloud Contract**: in Spring Cloud Contract, contract DSL definitions can be the team-managed source used to generate provider tests and stubs. In the **Pact consumer-driven** workflow, the Pact JSON file is an artifact generated from consumer tests and should not become a manual source detached from the consumer.

## 3. Second Anti-Pattern: Sending Requests Directly in the Test Instead of the Real Client

A subtler mistake is **using Pact Java DSL and the mock server**, yet constructing the HTTP request manually inside test code:

```java
@Test
@PactTestFor(pactMethod = "createOrderPact")
void manualRequestCanPass(MockServer mockServer) {
    // WRONG TARGET: this does not call the application's OrderClient.
    RestClient testOnlyHttp = RestClient.builder()
        .baseUrl(mockServer.getUrl())
        .build();

    ResponseEntity<String> response = testOnlyHttp.post()
        .uri("/orders")
        .contentType(MediaType.APPLICATION_JSON)
        .body("""
            {"customerId":"C-101","sku":"SKU-01","quantity":2}
            """)
        .retrieve()
        .toEntity(String.class);

    assertEquals(HttpStatus.CREATED, response.getStatusCode());
}
```

This is an **anti-pattern snippet**, not a pattern to follow. The mock server may receive a request matching the DSL, the test turns green, and the Pact gets generated. Yet the HTTP call path of production `OrderClient` has never run.

| Real client bug | Why manual test misses it? |
|---|---|
| Client calls `/api/orders`, API requires `/orders` | Test hand-wrote the right path |
| Client uses `PUT` instead of `POST` | Test hand-picked `POST` |
| Serializer sends `customer_id` instead of `customerId` | Test used a pre-written JSON string |
| Client omits required header | Test attached header itself |
| Client maps `orderId` to wrong field | Test only read `String` response |
| Client mishandles `404` or `409` | Test covered only happy response of hand-crafted request |

Sending a valid HTTP request to the Pact mock server only proves **that specific request-building code** works. If that code lives exclusively inside the test and manually duplicates request structure, there is no evidence about the HTTP adapter the application actually uses.

**Important distinction:** using an HTTP client library like `RestClient` in a test is completely valid if the **production adapter itself** uses that client and is invoked directly in the test. The mistake is **replacing the adapter** with test code that reconstructs the request by hand.

### Do not mock the HTTP adapter itself

Another variation that likewise fails to produce a useful consumer contract test:

```java
OrderClient orderClient = mock(OrderClient.class);
when(orderClient.createOrder("C-101", "SKU-01", 2))
    .thenReturn(new CreatedOrder("O-9001", "CREATED"));

CreatedOrder result = orderClient.createOrder("C-101", "SKU-01", 2);
assertEquals("CREATED", result.status());
```

Mockito here replaces **the very subject under test**. No HTTP request runs through `OrderClient`, and the Pact mock server cannot observe method, path, headers, or JSON serialization. Mocking an external dependency outside the boundary under test can be appropriate; never mock away the adapter responsible for communicating with the provider.

## 4. Designing the Java/Spring Client to Be Testable Without Calling the Real Provider

The consumer needs an HTTP adapter whose **base URL** or transport config can be swapped while keeping request building, DTOs, serialization, and response handling intact. Example using Spring `RestClient` (Spring Framework 6.1 or later):

```java
import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;

record CreateOrderRequest(String customerId, String sku, int quantity) {}
record CreatedOrder(String orderId, String status) {}

public final class OrderClient {
    private final RestClient http;

    public OrderClient(RestClient http) {
        this.http = http;
    }

    public CreatedOrder createOrder(String customerId, String sku, int quantity) {
        CreateOrderRequest request =
            new CreateOrderRequest(customerId, sku, quantity);

        CreatedOrder created = http.post()
            .uri("/orders")
            .contentType(MediaType.APPLICATION_JSON)
            .body(request)
            .retrieve()
            .body(CreatedOrder.class);

        if (created == null || created.orderId() == null) {
            throw new IllegalStateException("Missing orderId in response");
        }
        return created;
    }
}
```

This is a condensed example of client behavior. Real projects may use `WebClient`, `RestTemplate`, Feign, or a custom client; keep the adapter production uses instead of switching to another library just to make tests easier to write. Components such as authorization interceptors, HTTP message converters, serializers, timeouts, or error mapping must be configured consistently if they affect the communication under test.

With Spring Boot, you can typically inject `RestClient.Builder` from the application context, configure the base URL from properties, and construct `OrderClient`. In tests, point the endpoint to `mockServer.getUrl()`; everything else must flow through the production client. Do not hardcode mock server ports because they can collide when running multiple tests in CI.

## 5. Declaring the Pact Using Java DSL

With Pact JVM and JUnit Jupiter, interaction declarations can be written as:

```java
import au.com.dius.pact.consumer.dsl.PactDslJsonBody;
import au.com.dius.pact.consumer.dsl.PactDslWithProvider;
import au.com.dius.pact.core.model.RequestResponsePact;
import au.com.dius.pact.core.model.annotations.Pact;

@Pact(consumer = "checkout-app", provider = "order-service")
RequestResponsePact createOrderPact(PactDslWithProvider pact) {
    return pact
        .given("customer C-101 exists and SKU-01 has stock")
        .uponReceiving("create an order for customer C-101")
            .method("POST")
            .path("/orders")
            .headers("Content-Type", "application/json")
            .body("""
                {
                  "customerId": "C-101",
                  "sku": "SKU-01",
                  "quantity": 2
                }
                """)
        .willRespondWith()
            .status(201)
            .headers("Content-Type", "application/json")
            .body(new PactDslJsonBody()
                .stringType("orderId", "O-9001")
                .stringValue("status", "CREATED"))
        .toPact();
}
```

Meaning of each part:

1. `@Pact` identifies consumer/provider and binds the interaction to the service pair needing verification.
2. `given(...)` names the **provider state** to be prepared at the provider verification stage. Consumer tests do not create orders or stock in the real provider database.
3. `uponReceiving(...)` describes the scenario, clarifying behavior in reports.
4. `method`, `path`, `headers`, `body` describe the request the client must send.
5. `willRespondWith` switches to the expected response; `status(201)` is a key commitment to the consumer.
6. `stringType("orderId", "O-9001")` uses `O-9001` as a sample value, allowing the provider to return other string IDs; `stringValue("status", "CREATED")` keeps the enum value fixed.
7. `toPact()` terminates the builder so the library constructs the contract interaction.

**Do not equate “defining a Pact” with “testing the client”.** The Java DSL snippet above only describes the consumer's requirements; without a test calling the real adapter, half of the evidence is still missing.

### Do not over-constrain the response

Pacts should contain what the consumer genuinely relies on. If `orderId` is generated randomly, do not force the provider to always return `O-9001`. If the client branches on `status = CREATED`, constrain that exact value rather than merely requiring an arbitrary string. If the provider returns fields the consumer does not read, avoid copying all metadata into the Pact and turning harmless additions into contract failures.

## 6. The Right Consumer Test: Calling Real OrderClient Through Pact Mock Server

Instead of hand-crafting JSON like the anti-pattern, use the `OrderClient` defined in section 4:

```java
import au.com.dius.pact.consumer.MockServer;
import au.com.dius.pact.consumer.junit5.PactConsumerTestExt;
import au.com.dius.pact.consumer.junit5.PactTestFor;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.springframework.web.client.RestClient;
import static org.junit.jupiter.api.Assertions.*;

@ExtendWith(PactConsumerTestExt.class)
class OrderClientPactTest {

    // Place the @Pact createOrderPact(...) method from section 5 in this class.

    @Test
    @PactTestFor(pactMethod = "createOrderPact")
    void createOrderCallsProductionClient(MockServer mockServer) {
        RestClient restClient = RestClient.builder()
            .baseUrl(mockServer.getUrl())
            .build();
        OrderClient client = new OrderClient(restClient);

        CreatedOrder order = client.createOrder("C-101", "SKU-01", 2);

        assertNotNull(order);
        assertNotNull(order.orderId());
        assertEquals("CREATED", order.status());
    }
}
```

This example illustrates wiring the **Pact JUnit 5 extension** with the production adapter. When bringing it into a project, put the `createOrderPact` method in the test class and add Pact, JUnit, Spring, and appropriate JSON converter imports/dependencies. APIs or packages may change across Pact JVM versions; use a dependency set compatible with your active Java/Spring/JUnit stack.

In this test, `OrderClient` builds the DTO, Spring's real serializer converts the DTO to JSON, the client sends the request to the mock server, and then decodes the response into `CreatedOrder`. If a bug replaces `customerId` with `customer_id`, changes `POST` to `PUT`, or alters `/orders` to `/api/orders` in client code, Pact can catch that the request differs from the contract.

In real applications, if `RestClient` is configured with interceptors or a custom `ObjectMapper`, do not build a stripped-down `RestClient` that drops settings affecting the request. Reuse the production client configuration and change only the URL to the mock server. The goal is **running the real HTTP call path**, not just running the same class name with its behavior hollowed out.

### What assertions are needed beyond the mock server receiving the request?

The Pact mock server verifies the defined HTTP interaction, yet the test must also check **that the consumer understands the response**:

- Was `orderId` read from JSON into the data type the application needs?
- Was `status = CREATED` or another business-branching field handled properly?
- On error responses, did the client convert the HTTP status and error code into an exception/result handled by the use case?
- On `204 No Content`, did the client avoid attempting to deserialize a non-existent body?

If you only assert `HTTP 201` without going through response mapping, a JSON decoding bug can still slip through. Pact interactions and assertions on client outcomes play two complementary roles.

## 7. Separating Business Errors into Independent Interactions

Suppose `order-service` returns `404` with code `CUSTOMER_NOT_FOUND` when the customer ID does not exist:

```java
@Pact(consumer = "checkout-app", provider = "order-service")
RequestResponsePact missingCustomerPact(PactDslWithProvider pact) {
    return pact
        .given("customer C-404 does not exist")
        .uponReceiving("reject order for a missing customer")
            .method("POST")
            .path("/orders")
            .headers("Content-Type", "application/json")
            .body("""
                {"customerId":"C-404","sku":"SKU-01","quantity":2}
                """)
        .willRespondWith()
            .status(404)
            .headers("Content-Type", "application/json")
            .body(new PactDslJsonBody()
                .stringValue("code", "CUSTOMER_NOT_FOUND"))
        .toPact();
}
```

The consumer test must **call the real client or use case** and verify how the application handles `404`. For example, `RestClient.retrieve()` may throw an exception on 4xx/5xx statuses under default configuration; the test should confirm the client converts that exception into a meaningful domain outcome or error if that is production behavior. This cannot be tested by writing a separate test request and asserting the raw status.

When the provider verifies, `given("customer C-404 does not exist")` needs an independent provider state. Never require a successful order-creation or customer-deletion interaction to run beforehand to “prepare” the scenario. If there are multiple scenarios such as out-of-stock, forbidden access, or successful order deletion, declare each interaction separately per the behaviors the consumer needs to handle.

| Scenario | What consumer needs | Why real client must run |
|---|---|---|
| Create order successfully | `201`, `orderId`, `status` | Verify request serialization and response mapping |
| Customer does not exist | `404`, `CUSTOMER_NOT_FOUND` | Verify error-handling branch |
| Out of stock | `409`, code `OUT_OF_STOCK` | Verify business state consumer understands |
| Delete succeeds | `204`, no body | Verify client does not attempt to parse JSON |

There is no need for a separate interaction for every customer ID if behavior does not change. Prioritize differences that affect how the consumer decides and processes responses.

## 8. Fixing Contracts at the Source, Not Editing Generated Output

When tests or provider verification fail, never edit Pact JSON directly to get a green result. Identify where the discrepancy originates:

| Symptom | Proper place to fix |
|---|---|
| Client sends wrong path | Consumer adapter or base-path config |
| Client sends wrong request field | DTO, serializer, client config, or aligned API expectation |
| DSL expects wrong status code | `@Pact` method after re-confirming API agreement |
| Matcher too tight for variable ID | Matcher in DSL, then regenerate Pact |
| Matcher too loose for error code/enum | Declare exact value in DSL |
| Provider lacks field consumer needs | Provider implementation or coordinated contract change workflow |
| Pact file unchanged after code change | Test run config, artifact output, or skipped tests |

Generated files may reside in `target/pacts`, `build/pacts`, or another configured location depending on build tool and Pact JVM. You can inspect file diffs to spot changes in method, path, status, headers, or matchers. However, **a diff does not prove tests ran**. Regenerate the file from passing tests before publishing.

A common CI mistake is publishing a **stale Pact artifact left over from a prior build** when current tests did not run or were skipped. Organize the pipeline so outputs come from the consumer tests that just completed and publish only after confirming critical tests executed and passed.

## 9. Provider Verification and Pact Broker Need Trustworthy Input

After consumer tests pass, the Pact file can be published to **Pact Broker** along with the **consumer version**. The provider-side pipeline fetches relevant Pacts, prepares corresponding provider states, sends requests to the real Spring application, and compares responses against the contract. Verification results are published with the **provider version**:

```mermaid
flowchart TD
    A[Consumer production client]
    B[Consumer test with Pact mock server]
    C[Pact generated from passing test]
    D[Pact Broker + consumer version]
    E[Provider verification with real Spring app]
    F[Verification result + provider version]
    G[Check compatibility before deploy]
    A --> B --> C --> D --> E --> F --> G
```

Pact JVM provider verification with JUnit 5 typically follows this structure:

```java
@Provider("order-service")
@PactBroker
class OrderProviderPactTest {

    @BeforeEach
    void setUpTarget(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", 8080));
    }

    @State("customer C-101 exists and SKU-01 has stock")
    void readyToCreateOrder() {
        fixture.resetOrders();
        fixture.insertActiveCustomer("C-101");
        fixture.setStock("SKU-01", 10);
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verifyInteraction(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
```

This is an illustrative skeleton requiring application configuration, imports, Pact dependencies, Broker address, and credentials. `fixture` is a project-authored helper. Each state should prepare independent, stable test data without depending on prior test state or shared environment data.

**The Broker does not know whether consumer tests ran the real client.** It records Pact contents and version-tagged provider verification results. If consumer tests were flawed from the start, the provider may pass a Pact that does not represent real traffic. Before deployment, `can-i-deploy` can use verification data for declared versions in the Broker, yet no tool can turn test-authored fake requests into evidence about the production client.

### Relation to Spring Cloud Contract

Spring Cloud Contract typically manages contract DSL definitions to **generate provider tests and stubs**, whereas Pact follows a consumer-driven approach generating Pacts from consumer tests. Although contract ownership strategies differ, **consumer tests in both still need to call the real adapter** when talking to mocks/stubs. A valid Spring Cloud Contract stub will not catch client bugs if tests only craft requests manually; a passing Pact provider verification cannot fix a flawed Pact generation source.

## 10. Enforcing These Controls in CI/CD

A pipeline must preserve the chain of evidence:

1. **Actually run JUnit consumer tests.** Verify test discovery; “0 tests” or skipped tests must never be interpreted as contract verification.
2. **Run the production adapter pointing to the Pact mock server.** Keep serializers, DTOs, critical headers/interceptors, and error mapping intact.
3. **Generate Pacts from the current test run.** Do not edit JSON, and do not pass off old artifacts as fresh results.
4. **Publish only after tests pass.** Attach the exact consumer version/commit when sending Pacts to the Broker.
5. **Provider verifies against the real application.** Prepare isolated states and publish results with the exact provider version.
6. **Check compatibility before deployment.** Use version and verification info matching running environments, such as via `can-i-deploy` when the Broker is fully configured.

Pipeline logic illustration:

```text
Consumer CI:
  compile -> run real-client Pact tests -> generate Pact
          -> publish Pact + consumer version

Provider CI:
  start provider + prepare isolated data -> verify Pact interactions
          -> publish result + provider version

Deploy:
  evaluate compatibility of selected consumer/provider versions
          -> allow or block deployment
```

If a client change breaks requests yet the Pact consumer test stays green, review the test before publishing a new Pact. Never force it green by adding a hand-crafted request matching the DSL or loosening matchers to accept any response.

## 11. Diagnosing False Greens and Test Failures

| Signal | Likelihood | Next step |
|---|---|---|
| Pact mock server reports request mismatch | Real client sent method/path/header/body differing from DSL | Compare actual request against API and test |
| Test stays green even when production client call path changes | Test may only send manual HTTP or mock the adapter itself | Confirm test invokes the real production method |
| Mock server matches yet client assertions fail | DTO mapping or response handling branch is wrong | Inspect client serializer/error handling |
| Tests run without generating a new Pact | JUnit extension/output config, skipped tests, or stale artifact | Check JUnit discovery and file generation config |
| Provider verification fails | Missing provider state or provider response mismatches Pact | Inspect fixture data and provider implementation |
| Pact on Broker differs from newly generated file | Published wrong artifact/version or manual edits occurred | Regenerate from passing tests and verify publish source |
| Green locally, fails in CI | Different JDK, JUnit, Pact JVM, or client config | Compare environments and resolved dependencies |

A very helpful self-check question: **if HTTP method, path, JSON field names, or response handling in the production client were broken, would the Pact consumer test catch it?** If the answer is “no” for something the contract is meant to protect, the test may not be traversing the right code or the DSL may not express sufficient expectations.

## 12. Checklist Before Publishing a Pact

- [ ] `@Pact` declares interactions with accurate consumer/provider; Pact files are generated automatically after consumer tests.
- [ ] Consumer tests call the **real client/adapter**, rather than building standalone requests inside the test.
- [ ] Do not mock the client under test; Pact mock server replaces only the **HTTP-side provider**.
- [ ] DTOs, serializers, and meaningful interceptors/headers are used consistently with production.
- [ ] Tests include assertions on outcomes or errors processed by the real client, beyond Pact checking the request.
- [ ] Matchers are flexible for data permitted to vary, and exact for enums/error codes and statuses the consumer depends on.
- [ ] Each scenario has an independent provider state, free of execution-order dependencies.
- [ ] JUnit Jupiter and the Pact extension actually execute; critical tests are not skipped.
- [ ] Pacts are generated from the current run; never edit JSON to pass tests and never publish stale artifacts.
- [ ] Pact Broker stores the exact consumer version, and provider verification tags the exact provider version.
- [ ] CI/CD evaluates compatibility strictly from verification results of the versions scheduled to deploy.

**Takeaway:** a hand-written Pact file may be valid documentation, and a hand-crafted test request may make a mock server return success. Yet **consumer-driven contract testing is meaningful** only when Pacts are generated from tests running the **consumer's real client** and the client processes responses per the contract. That is the foundation for Pact Broker, provider verification, and CI/CD to detect integration-breaking changes early across Java/Spring services.