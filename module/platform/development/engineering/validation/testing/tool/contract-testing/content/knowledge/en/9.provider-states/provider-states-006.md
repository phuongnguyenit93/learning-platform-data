# Generating Dynamic Identifiers and Returning Data for Provider State Expressions

## 1. Objective and context

In contract testing between Java/Spring microservices, consumers frequently need to target a resource by ID: **GET /api/reservations/{id}**, **DELETE /api/reservations/{id}**, or updating an existing record. If tests always use a fixed ID **RSV-001**, provider verification environments can fail because the ID is already taken, data was deleted, the database allocates auto-increment keys, or another test runs in parallel. The solution is not forcing production systems to generate fixed IDs.

Pact **provider states** can prepare real test records, **generate or retrieve IDs at runtime**, and **return a value map** for **provider state generators**. When the verifier executes an interaction, it uses values from the state to substitute expressions declared in the Pact. Thus, the same contract can be verified using different IDs across independent runs.

This lesson belongs to the **Provider States** chapter in module **ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING**. The module's scope is automating contract testing with Pact, Pact Broker, and Spring Cloud Contract on Java/Spring—from consumer tests to provider verification, stubs, data isolation, versioning, and CI/CD. Here, the focus is on **dynamic identifiers**, **return values from `@State` handlers**, and **expressions evaluated in requests/responses during provider verification**.

After this lesson, you will be able to:

1. Explain why fixed example IDs in consumer tests differ from runtime IDs on the provider.
2. Distinguish provider state name, state parameters, state handler return values, and generator expressions.
3. Write Pact JVM consumer interactions using **pathFromProviderState** and **valueFromProviderState**.
4. Write a Spring Boot/JUnit 5 provider verifier with a **`@State` handler returning a Map** from a database fixture.
5. Diagnose missing keys, wrong data types, wrong paths, uncommitted data, and parallel execution flakiness.
6. Understand the limits of state generators for IDs created only **after a POST request executes**.
7. Tie provider verification results to provider versions on Pact Broker and CI/CD pipelines.

## 2. Problems with fixed IDs

Suppose `checkout-service` needs to read a reservation managed by `inventory-service`:

~~~http
GET /api/reservations/RSV-001 HTTP/1.1
Accept: application/json
~~~

Response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "reservationId": "RSV-001",
  "sku": "SKU-123",
  "quantity": 2,
  "status": "ACTIVE"
}
~~~

In a **Pact consumer test**, the ID **RSV-001** can serve as an **example value**: Pact mock server receives a request with that ID and returns the sample response. During **provider verification**, however, the real record might be created with an ID such as **RSV-7f6c...**. Forcing the test database to always hold record `RSV-001` turns an implementation/fixture choice into a contract constraint, even though the consumer only needs **the request ID to match the response ID**.

Common issues when holding IDs fixed:

- Databases use **IDENTITY**, **SEQUENCE**, or UUID keys; the real ID is assigned on save.
- Another test already created or deleted a record with that same ID.
- Rerunning the provider state is not idempotent: the first run succeeds, the second fails with a unique key violation.
- CI runs in parallel and two jobs contend for the same record.
- Different environments hold different datasets.
- The consumer has no business reason to depend on the exact string `RSV-001`.

**Generator goal:** let the provider state create data under the provider's realistic conditions, then inject that runtime ID wherever the Pact needs it, **without requiring the consumer test to know the runtime ID beforehand**.

## 3. Four concepts to distinguish

| Concept | Example | Where does it run? | Role |
| --- | --- | --- | --- |
| **Provider state name** | "An ACTIVE reservation exists" | Declared in Pact, looked up when verifier runs | Selects the precondition for the interaction. |
| **Provider state parameters** | sku=SKU-123, quantity=2 | Passed by Pact to handler, if configured | Inputs for creating the fixture. |
| **Return value from state handler** | reservationId=RSV-a81... | Returned by **@State** running in provider tests | Supplies dynamic data for generators. |
| **Provider state expression** | ${reservationId} | Defined in Pact, evaluated during verifier execution | References a key in the map to substitute values. |

A compact example:

~~~text
State name in Pact:
  An ACTIVE reservation exists

Provider-side handler:
  create record in test database -> ID = RSV-8b3e...
  return {"reservationId": "RSV-8b3e..."}

Expression in Pact:
  ${reservationId}

Verifier substitutes into request:
  GET /api/reservations/RSV-8b3e...
~~~

**Provider state parameters and return values are not automatically the same thing.** Parameters are data Pact passes **into** the handler, whereas the returned map is data the handler passes **out** to generators. A handler can consume parameters to build a fixture and return a newly generated ID; never confuse parameters with the output of an insert operation.

Likewise, a **runtime reservation ID** is unrelated to the **provider version** used when publishing verification results to Pact Broker. One identifies a **test record**, while the other identifies a **service build/commit**.

## 4. Data flow with dynamic IDs

~~~mermaid
sequenceDiagram
    participant C as Pact consumer test
    participant F as Pact file
    participant V as Pact provider verifier
    participant S as Handler @State
    participant D as Test database
    participant P as Real inventory-service
    C->>C: Use example ID RSV-DEMO-001
    C->>F: Generate interaction with provider-state generators
    V->>F: Read interaction and generator expressions
    V->>S: Set up state before request
    S->>D: Create ACTIVE reservation
    D-->>S: Runtime ID RSV-8b3e...
    S-->>V: Map reservationId = RSV-8b3e...
    V->>V: Substitute ID in request per generator
    V->>P: GET /api/reservations/RSV-8b3e...
    P->>D: Query corresponding reservation
    D-->>P: Created reservation
    P-->>V: 200 + JSON with runtime reservationId
    V->>V: Match response with applied generator/matcher
~~~

**Chronological order is essential:** the state handler must finish and return the map before the verifier constructs/sends the request containing the dynamic ID. Returned values must correspond to real data accessible to the provider's HTTP request.

During the consumer test, Pact mock server still uses the **example value** to test the HTTP client. It neither hits the provider database nor invokes the `@State` handler for real IDs.

## 5. What are provider state generators?

In Pact Specifications/toolchains supporting this feature, a **provider state generator** takes data from state setup results and substitutes it into an interaction slot when **provider verification** executes. In the Pact JVM consumer DSL, common APIs for HTTP interactions include:

- **pathFromProviderState(expression, examplePath):** uses an expression to build the request path from state data while supplying an example path for consumer tests.
- **valueFromProviderState(fieldName, expression, exampleValue):** binds a Pact DSL body field to an expression and an example value in supported DSL contexts.
- Ways to attach value generators to **headers**, **queries**, or other positions depending on Pact JVM version/library; do not assume identical support across every version.

Expression example:

~~~text
${reservationId}
~~~

If the state handler returns:

~~~json
{"reservationId":"RSV-a81c5b"}
~~~

then the expression resolves to **RSV-a81c5b** wherever the interaction uses it. **Key names must match exactly**; a return map with key **id** when the expression expects **reservationId** will not resolve.

### Two parallel values: example and runtime

| In consumer Pact test | In provider verification |
| --- | --- |
| Example path: /api/reservations/RSV-DEMO-001 | Generated path: /api/reservations/RSV-a81c5b |
| Example JSON: reservationId=RSV-DEMO-001 | Expected/generated JSON: reservationId=RSV-a81c5b |
| No provider state handler needed | Runs state handler to create fixture and map |
| Tests checkout's HTTP client | Tests real endpoint implementation |

The example value **must be valid for the HTTP client and schema**; do not pick nonsense strings that break client parsing. At the same time, do not lock production IDs into example values merely to make test outputs look readable.

### Version and Pact Specification prerequisites

Provider state generators depend on **the Pact Specification/DSL and verifier in use**. Examples in this lesson illustrate Pact JVM style with JUnit 5 and HTTP request/response. In real projects, ensure **consumer library, provider verifier, and Pact Specification** all understand those generators; if incompatible, you may encounter Pact parsing errors, ignored generators, or verification failures. Never assume every Pact implementation in every language provides the same Java API.

## 6. Designing the interaction: GET reservation by runtime ID

We need the contract:

**Given:** An ACTIVE reservation for SKU-123 exists.

**When:** `checkout-service` calls GET with that reservation ID.

**Then:** `inventory-service` returns HTTP 200 and JSON containing that exact **reservationId** alongside status ACTIVE.

What is dynamic is the **identifier**, not the method, endpoint pattern, or schema. Do not turn a deterministic interaction into an arbitrary request just because the ID varies.

Consumer example values:

~~~http
GET /api/reservations/RSV-DEMO-001 HTTP/1.1
Accept: application/json
~~~

~~~json
{
  "reservationId": "RSV-DEMO-001",
  "sku": "SKU-123",
  "quantity": 2,
  "status": "ACTIVE"
}
~~~

Provider runtime sample after setup:

~~~http
GET /api/reservations/RSV-8b3ec4 HTTP/1.1
Accept: application/json
~~~

~~~json
{
  "reservationId": "RSV-8b3ec4",
  "sku": "SKU-123",
  "quantity": 2,
  "status": "ACTIVE"
}
~~~

Both responses share the same structure and ID relationship, differing only in **the value produced by state setup**. In this lesson, **status ACTIVE** and **sku SKU-123** are business values constrained by this state; quantity 2 is a concrete fixture value.

## 7. Pact JVM consumer DSL: `pathFromProviderState` and `valueFromProviderState`

The Java snippet illustrates the Pact JVM consumer DSL. Some package/API details change across Pact JVM versions; use a version supporting provider state generators as shown.

~~~java
import au.com.dius.pact.consumer.Pact;
import au.com.dius.pact.consumer.dsl.PactDslJsonBody;
import au.com.dius.pact.consumer.dsl.PactDslWithProvider;
import au.com.dius.pact.core.model.RequestResponsePact;

import java.util.Map;

@Pact(
    consumer = "checkout-service",
    provider = "inventory-service"
)
RequestResponsePact existingReservationPact(
    PactDslWithProvider builder
) {
    return builder
        .given("An ACTIVE reservation exists")
        .uponReceiving("GET reservation by ID from provider state")
        .pathFromProviderState(
            "/api/reservations/${reservationId}",
            "/api/reservations/RSV-DEMO-001")
        .method("GET")
        .headers(Map.of("Accept", "application/json"))
        .willRespondWith()
        .status(200)
        .headers(Map.of("Content-Type", "application/json"))
        .body(new PactDslJsonBody()
            .valueFromProviderState(
                "reservationId",
                "${reservationId}",
                "RSV-DEMO-001")
            .stringValue("sku", "SKU-123")
            .integerType("quantity", 2)
            .stringValue("status", "ACTIVE"))
        .toPact();
}
~~~

### Reading each important line

1. **given(...):** name of the provider state; the provider side must register this exact name.
2. **pathFromProviderState:** path using the ID returned by the state handler when the verifier calls the provider; example path serves the consumer mock server.
3. **method and headers:** still describe the request the consumer sends; generators do not replace other HTTP conditions.
4. **valueFromProviderState:** uses the same runtime ID to describe the **reservationId** field in the response; example `RSV-DEMO-001` serves the consumer mock.
5. **stringValue status:** in this interaction, the consumer expects exact status ACTIVE.
6. **integerType quantity:** quantity is type-protected; example 2 is not necessarily an equality check if the matcher requires an integer.

Note: declaring a generator on the request path **does not automatically bind that ID in the response body**. If the consumer must protect the ID relationship in the response, express it explicitly in the response (via a generator or suitable rule) and confirm the verifier actually applies it.

### Expressions are references, not UUID generation algorithms

**${reservationId}** does not tell Pact "generate a random UUID". It only says "take the value for key `reservationId` from the state result". **The `@State` handler decides how to generate/fetch the ID** and is responsible for persisting the record in the provider test.

## 8. Consumer JUnit 5 test still calls the client with the example ID

A real HTTP client for `checkout-service` might use Spring `RestClient`:

~~~java
import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;

public final class ReservationClient {
    private final RestClient rest;

    public ReservationClient(String baseUrl) {
        this.rest = RestClient.builder()
            .baseUrl(baseUrl)
            .build();
    }

    public ReservationView get(String id) {
        return rest.get()
            .uri("/api/reservations/{id}", id)
            .accept(MediaType.APPLICATION_JSON)
            .retrieve()
            .body(ReservationView.class);
    }
}

public record ReservationView(
    String reservationId,
    String sku,
    int quantity,
    String status
) {}
~~~

Pact JUnit 5 example:

~~~java
import au.com.dius.pact.consumer.MockServer;
import au.com.dius.pact.consumer.junit5.PactConsumerTestExt;
import au.com.dius.pact.consumer.junit5.PactTestFor;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;

import static org.junit.jupiter.api.Assertions.*;

@ExtendWith(PactConsumerTestExt.class)
@PactTestFor(providerName = "inventory-service")
class ReservationConsumerPactTest {

    // Place existingReservationPact(...) in this test class.

    @Test
    @PactTestFor(pactMethod = "existingReservationPact")
    void checkoutReadsReservation(MockServer mockServer) {
        ReservationClient client =
            new ReservationClient(mockServer.getUrl());

        ReservationView result = client.get("RSV-DEMO-001");

        assertNotNull(result);
        assertEquals("RSV-DEMO-001", result.reservationId());
        assertEquals("SKU-123", result.sku());
        assertEquals(2, result.quantity());
        assertEquals("ACTIVE", result.status());
    }
}
~~~

The Pact consumer test confirms that `checkout-service` sends GET with the **example path** and parses the sample JSON. It **does not ask real `inventory-service` to create ID `RSV-DEMO-001`**, nor does it invoke the `@State` handler on the provider.

Do not pass a random ID generated by the consumer test instead of the example ID expected by the mock interaction, unless you have configured matching rules for that request. Dynamic values in **provider verification** and sample requests in **consumer mock tests** play distinct roles.

## 9. The real provider must read the exact created reservation

`inventory-service` has a controller:

~~~java
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/reservations")
public class ReservationController {
    private final ReservationService service;

    public ReservationController(ReservationService service) {
        this.service = service;
    }

    @GetMapping("/{id}")
    ResponseEntity<ReservationView> find(@PathVariable String id) {
        return ResponseEntity.ok(service.findById(id));
    }
}
~~~

In the real application, `ReservationService` queries the database or corresponding data source, possibly returning 404 if missing. **ReservationService**, repositories, and entities are application code, not Pact-provided classes.

Provider verification goals:

- Verifier sends GET to the **real running Spring Boot app**.
- Controller receives the runtime ID from the path.
- Service queries the record created by the state handler.
- Response carries `reservationId` reflecting **that exact record**.
- Pact compares status, headers, and body against the interaction conditions.

A test that merely stubs the controller to return hardcoded `RSV-DEMO-001` defeats the very problem provider state generators were built to solve.

## 10. `@State` handler returning a Map with the runtime ID

This is the core part on the provider side. Sample fixture helper:

~~~java
import java.util.Map;
import java.util.UUID;
import org.springframework.stereotype.Component;

@Component
public class ReservationContractFixture {
    private final ReservationRepository repository;

    public ReservationContractFixture(ReservationRepository repository) {
        this.repository = repository;
    }

    public Map<String, Object> createActiveReservation() {
        String id = "RSV-" + UUID.randomUUID();

        // ReservationEntity / ReservationRepository are application code.
        // Record must be fully saved and readable via HTTP request
        // on the real server once the state handler returns.
        repository.saveAndFlush(
            new ReservationEntity(id, "SKU-123", 2, "ACTIVE")
        );

        return Map.of("reservationId", id);
    }
}
~~~

**This example assumes `ReservationRepository` supports `saveAndFlush` and `ReservationEntity` has a matching constructor** (like a JPA repository). If the provider uses auto-increment database keys, do not manually assign a UUID; save the entity through the real mechanism, read back the generated ID, and place that confirmed ID in the map.

Example when the database assigns the ID:

~~~java
// Illustrates approach: constructor/entity depend on application.
ReservationEntity entity = repository.saveAndFlush(
    new ReservationEntity("SKU-123", 2, "ACTIVE")
);
String id = String.valueOf(entity.getId());
return Map.of("reservationId", id);
~~~

Only return the ID **after it has been assigned and persisted**. If the DB uses a sequence, an ID may populate the entity before the transaction commits; that does not guarantee an HTTP request running in another transaction can see the row. Resolve **visibility/commit** for your actual test environment.

### State handler in the Pact provider verification class

~~~java
import au.com.dius.pact.provider.junitsupport.State;
import java.util.Map;

@State("An ACTIVE reservation exists")
public Map<String, Object> reservationExists() {
    return fixture.createActiveReservation();
}
~~~

This call **returns a Map to the verifier**. Pact looks up key **reservationId** to resolve expression **${reservationId}**; the example value `RSV-DEMO-001` does not override the runtime ID once the generator applies successfully.

**A handler returning `void`** can prepare fixtures, but supplies no dynamic IDs for expressions. When dynamic substitution in requests/responses is required, the handler must return values via the API supported by your provider verifier library.

## 11. JUnit 5 provider running against real Spring Boot

Example verifier class using a local Pact folder:

~~~java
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
import org.springframework.test.context.ActiveProfiles;

import java.util.Map;

@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
@ActiveProfiles("contract-test")
@Provider("inventory-service")
@PactFolder("src/test/pacts")
class InventoryProviderPactTest {

    @LocalServerPort
    int port;

    @Autowired
    ReservationContractFixture fixture;

    @BeforeEach
    void setUp(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @State("An ACTIVE reservation exists")
    Map<String, Object> reservationExists() {
        return fixture.createActiveReservation();
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verifyPact(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
~~~

**@PactFolder** here illustrates a local Pact source. When using **Pact Broker**, replace it with loader/consumer-version selector configuration appropriate to your chosen Pact JVM version; the principle of **`@State` returning a Map** to obtain dynamic values stays the same.

### What gets verified?

1. Pact verifier reads the interaction and identifies which state to set up.
2. Handler **reservationExists** creates a new reservation in the test database.
3. Handler returns **reservationId = RSV-<actual UUID>**.
4. Generator substitutes the ID into the request path to call GET on the real `inventory-service`.
5. Endpoint returns the record with the newly created ID.
6. Generator on the expected response together with Pact matchers verify the actual data.

Never use WireMock to replace `inventory-service` itself while verifying it. You can use WireMock to simulate **outbound dependencies `inventory-service` calls**, while the endpoint accountable for the contract must remain the real implementation.

## 12. State parameters: fixture inputs differ from generator outputs

When reusing a handler across multiple SKUs or statuses, a provider state may accept **parameters**. For example, a consumer interaction declares:

~~~text
State name: An ACTIVE reservation exists
Parameters:
  sku = SKU-123
  quantity = 2
~~~

On the provider, the `@State` method can accept the parameters map in supporting Pact JVM versions:

~~~java
@State("An ACTIVE reservation exists")
public Map<String, Object> setupReservation(
    Map<String, Object> parameters
) {
    String sku = (String) parameters.get("sku");
    int quantity = ((Number) parameters.get("quantity")).intValue();

    String id = fixture.createActiveReservation(sku, quantity);

    return Map.of("reservationId", id);
}
~~~

Notes:

- **parameters** are data provided by the Pact so the state handler knows what to create.
- **return Map** is runtime data referenced by generators.
- Key **reservationId** in the return map must match the expression in the Pact.
- The handler must handle deserialized JSON types properly—for example, `quantity` as `Number`, without assuming every runtime returns `Integer`.
- If the Pact omits parameters while the handler expects `sku`/`quantity`, setup can fail. Keep inputs and test fixtures synchronized.

The previous section's example omitted parameters because the handler hardcoded `SKU-123` and quantity `2`. These are two independent organizational styles; pick one consistently in implementation and avoid declaring multiple handlers for the same `@State` name, which creates ambiguity about which method gets invoked.

## 13. Dynamic IDs in request path, query, headers, and body

Values from provider states are useful beyond GET paths. Locations that may need dynamic data:

| HTTP location | Example | Why needed |
| --- | --- | --- |
| **Path** | GET /api/reservations/{id} | Resource was created during state setup with a runtime ID. |
| **Query** | GET /api/reservations?id={id} | Endpoint accepts ID via query param. |
| **Request header** | If-Match: {etag} | Resource state generates a new ETag before the request. |
| **Request JSON body** | {"reservationId":"..."} | An update operation needs to reference an existing record. |
| **Expected response body** | {"reservationId":"..."} | Response must match the created record. |
| **Expected response header** | Location: /api/reservations/{id} | Consumer relies on Location pointing to the right resource. |

However, generator support at each location depends on **the Pact Specification and Pact JVM version API**. Never invent DSL method names from location names; use the generator functions actually supported by your chosen version and confirm the verifier honors them.

### Example request body needing a state-generated ID

Suppose the consumer sends POST to confirm an **existing** reservation, with `reservationId` in the request body. In JSON locations where Pact JVM supports generators, you can use:

~~~java
new PactDslJsonBody()
    .valueFromProviderState(
        "reservationId",
        "${reservationId}",
        "RSV-DEMO-001")
    .stringValue("action", "CONFIRM")
~~~

In **consumer tests**, the request body uses the example `reservationId`. In **provider verification**, the request body uses the ID returned by the handler. This keeps requests referencing the real fixture instead of forcing fixtures to carry sample IDs.

**Follow the real API path:** if a method must be `PATCH` per contract, do not switch it to `POST` just because it feels easier to model. Provider state generators substitute dynamic values; they do not alter HTTP endpoint semantics.

## 14. IDs from provider state vs. IDs generated during POST are two different problems

This is a critical boundary.

### Case A: ID already exists before the request — use state generator

In `GET /api/reservations/{id}`, the **`@State` handler** creates the record first, captures its ID, and returns the map. The verifier knows the ID **before sending GET**, so it can substitute it into the request path and expected response.

~~~text
@State creates reservation -> returns ID -> verifier calls GET -> response has ID
~~~

### Case B: ID is created only by the POST request — usually use matchers

In `POST /api/reservations`, the provider receives a creation request and **only generates the ID while executing POST**. The state handler runs **before the request**, so it **cannot know beforehand** which ID the POST request will generate, unless the app has a specially designed pre-allocation mechanism.

~~~text
@State prepares preconditions (SKU in stock)
       |
       v
verifier sends POST /api/reservations
       |
       v
provider creates reservation and generates new ID
       |
       v
201 response + dynamic reservationId
~~~

In Case B, the contract can describe **status 201**, **Location**, and **reservationId as a pattern-matched string**; use matching rules to accept valid varying IDs. **Never fabricate a UUID in `@State` and force the POST response to equal that UUID** if the ID is generated by the request itself without a pre-allocation mechanism.

Example Pact DSL body for a successful POST:

~~~java
new PactDslJsonBody()
    .stringMatcher(
        "reservationId",
        "RSV-[0-9a-fA-F-]+",
        "RSV-40c274f0-0dc5-4a23-85be-6b7c7eaed90a")
    .stringValue("status", "CREATED")
~~~

If the consumer needs a relationship between `Location` and `reservationId`, two independent regex matchers are insufficient to prove they reference the same resource. You may need matchers/generators supporting that constraint or a **separate provider integration test** to verify the actual correlation.

## 15. Keeping path, body, and headers consistent

A common mistake is attaching a generator only to the path while leaving the expected response locked to the example ID:

~~~text
Path during verification:
  /api/reservations/RSV-8b3e...

Expected body locked to example:
  {"reservationId":"RSV-DEMO-001"}

Actual body:
  {"reservationId":"RSV-8b3e..."}
~~~

Here the real provider behaves completely correctly, yet verification fails because **the contract pulled IDs from two different sources**. Solution: decide explicitly:

1. If you need **the exact same ID**, use provider state generators in both path and expected response wherever supported.
2. If the consumer only needs **a valid ID** in the response, pick an appropriate type/regex matcher and do not claim equality with the request was verified.
3. If multiple locations must correlate in complex ways (e.g., `Location` contains the body ID), add appropriate tests instead of assuming two separate regex matchers enforce correlation.

### Multiple dynamic values in one map

A state setup can return:

~~~java
return Map.of(
    "reservationId", generatedId,
    "customerId", generatedCustomerId,
    "revision", revisionValue
);
~~~

Each expression must reference the exact key and data type. Returning a map **does not by itself prove** that `reservationId` belongs to `customerId`; the fixture must establish the proper database relationships, and tests must verify the conditions the consumer relies on.

Prefer flat, meaningful keys like **reservationId**, **customerId**, and **revision** to avoid confusion with object paths when DSLs/verifiers differ in how they interpret nested expressions.

## 16. ID data types and URL encoding

Not every ID is a UUID string. You may encounter:

- **Long** auto-incremented by database: `10524`.
- **UUID**: `40c274f0-0dc5-4a23-85be-6b7c7eaed90a`.
- **Business key**: `RSV-2026-0042`.
- **Composite key**: multiple parts forming one business identifier.

If the API path uses a numeric ID, the state handler can return a **Long**, which the generator converts to text in the URL. If the JSON response commits to a number, **do not accidentally turn the numeric ID into a string** when building the expected body. The return map type, example value, and response contract must stay consistent.

**Type mismatch example:**

~~~json
{"reservationId": 10524}
~~~

differs from:

~~~json
{"reservationId": "10524"}
~~~

If the consumer DTO expects `Long` and the Pact protects numeric typing, switching to a string on the provider is a potentially breaking change.

### URL encoding and path segments

IDs placed into URLs must be valid path segments. Values containing `/`, `?`, `#`, or spaces change path meaning unless properly encoded. For fixture-created IDs, prefer URL-safe formats or use encoding understood by both the application endpoint and Pact verifier.

Never take an arbitrary user-supplied string, concatenate it straight into a path expression, and assume it is safe. For composite IDs, consider separate path segments or explicit URL-encoding rules in the contract.

## 17. Reproducibility of provider state: create, commit, clean up

Provider verification normally sends **real HTTP requests** to the Spring Boot application on a test port. That request may run on a different thread and transaction than the `@State` method.

### Why can transactions cause false "not found" errors?

If state setup saves an entity in an uncommitted transaction and the Pact verifier calls the endpoint in a separate transaction, the provider may **fail to see the record**. The result is `404` even though the handler logged "created".

A test can fail along this chain:

~~~text
@State: save reservation in uncommitted transaction
       |
       v
Verifier: GET /api/reservations/{id}
       |
       v
Controller: SELECT in separate transaction -> record invisible
       |
       v
404 instead of 200
~~~

**`saveAndFlush` does not equal committing a transaction.** Flushing sends SQL to the database without guaranteeing another transaction can read the row under normal isolation levels. Establish a clear strategy: commit fixtures before the request, use proper test transaction management, or use dedicated setup APIs tailored to the verification environment.

### Ensuring idempotency and isolation

- Each setup creates a fresh ID or cleans/resets only the test records it owns.
- Never rely on sequential ID numbers (such as assuming ID equals 1).
- Never delete data outside test scope, and never touch real environments.
- Cleanup/teardown must fit your lifecycle and Pact JVM version; dedicated test databases reset between runs are also an option.
- Parallel tests must not share a data store or fixed fixture key causing collisions.
- To verify `DELETE`, the state must create a new reservation before **each interaction**, never assuming a reservation from an earlier interaction still exists.

Do not store the newly created ID in a **static mutable field** for subsequent interactions to reuse: interaction execution order and parallel scheduling are not guaranteed. Returning a map to the verifier scoped to **that single interaction** is far safer.

## 18. One interaction is not a multi-interaction workflow chain

New Pact users sometimes try:

~~~text
Interaction 1: POST creates reservation -> generates ID
Interaction 2: GET same ID
Interaction 3: DELETE same ID
~~~

expecting Pact to forward the ID from Interaction 1's response to Interaction 2's request. **Pact provider verification is not a stateful session workflow engine**; every interaction needs its own state setup and must be runnable independently.

To verify `GET`, the state handler creates a reservation before `GET` and returns its ID. To verify `DELETE`, the handler creates a reservation before `DELETE` and returns its ID. To verify `POST`, prepare preconditions needed for creation and use matchers for the ID generated by `POST`.

To test a multi-step **POST → GET → DELETE business flow** sharing the same real ID across steps, write a dedicated **integration/end-to-end test**. It complements contract testing without turning every provider-state interaction into an order-dependent script.

## 19. Troubleshooting generator and `@State` issues

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Verifier reports missing value for `reservationId` | Handler return map lacks key or key casing differs | Compare expression against return map keys. |
| Provider still receives path with example ID | Generator not declared/parsed properly or unsupported version | Inspect Pact artifact and verifier config, not just DSL source. |
| Request path contains unsubstituted placeholder | Invalid expression or return map | Check expression spelling, state result, and generator support. |
| HTTP 404 after state created record | DB uncommitted, wrong schema/tenant, wrong target, wrong ID | Check transaction visibility, base path, DB datasource, and record existence. |
| Provider returns right runtime ID yet body mismatches | Expected response still locks example ID | Declare matching generator/matcher on the response. |
| Provider returns ID with wrong JSON type | String/number mismatch across map, DSL, DTO | Check example, generator, and serialization. |
| JUnit consumer test fails with random ID | Consumer mock still expects example path | Use example ID in consumer test; runtime ID only exists in provider verifier. |
| `@State` receives empty parameters | Pact declares no params or incompatible structure | Verify difference between input params and return map. |
| Flaky failures during parallel runs | Shared fixtures, colliding IDs, clashing cleanup | Each interaction creates isolated fixtures and URL-safe IDs. |
| POST generates different ID than pre-request map | Confused post-request generated ID with pre-request setup ID | Use matchers for POST responses or align design with real contract. |
| Passes locally, fails in Broker pipeline | Different Pact/spec version or new artifact changed generators | Check Pact JVM, Pact Specification, artifact, and selectors. |
| CI passes yet Broker lacks results | Publish disabled or provider version omitted | Configure result publishing with explicit version. |

### Step-by-step debugging workflow

1. Inspect the **actual Pact file read by the verifier**, not just DSL source code.
2. Verify the interaction contains **provider state generators** in the exact expected locations.
3. Confirm the **matching `@State` handler ran**, not a similarly named state.
4. Verify the handler created a **genuinely readable fixture** and returned a map with right keys/values.
5. Inspect the HTTP request hitting the provider: were path/body IDs substituted?
6. Inspect the actual response: status, headers, ID, JSON types.
7. Compare against matching rules; separate fixture bugs from genuine breaking changes.
8. Only once verification works accurately, verify Broker result publishing configuration.

Do not loosen matchers to "any string is valid" just to hide an unapplied generator. If the consumer relies on the response ID matching the request ID, protect that relationship properly.

## 20. From Pact file to Pact Broker and CI/CD

Consumer Pact tests produce a contract file containing interactions, provider states, and generators. In the pipeline:

~~~mermaid
flowchart TD
    A["Consumer Pact test with example ID"] --> B["Pact file containing provider state generators"]
    B --> C["Publish pact with consumer version/branch"]
    C --> D["Provider CI selects relevant pacts from Pact Broker"]
    D --> E["Provider state setup creates data + returns map"]
    E --> F["Verifier substitutes runtime values into interaction"]
    F --> G["Call real Spring Boot provider and match response"]
    G --> H["Publish verification result tagged with provider version"]
    H --> I["can-i-deploy evaluates version combinations"]
~~~

Three IDs/versions to keep distinct:

| Kind | Example | Purpose |
| --- | --- | --- |
| **Runtime reservation ID** | RSV-a81c5b | Identifies test record inside an interaction. |
| **Consumer version** | checkout-commit-7c9... | Identifies the consumer build that produced the Pact. |
| **Provider version** | inventory-commit-b52... | Identifies the provider build verified by the verifier. |

**The Map returned by `@State` never becomes the provider version.** When publishing verification results, CI must set the provider version from `inventory-service`'s commit/build. Typical system properties supported by Pact JVM (verify exact property names for your version):

~~~properties
pact.verifier.publishResults=true
pact.provider.version=<CI_COMMIT_SHA>
pact.provider.branch=<CI_BRANCH_NAME>
~~~

In real environments, obtain versions from CI metadata and supply Pact Broker credentials via secrets—never hardcode tokens. Enabling publishing never turns a failing verification into a pass; it simply records the outcome for the tested version on the Broker.

**`can-i-deploy`** queries Pact Broker for compatibility between the versions about to deploy and relevant versions in the target environment. Verification of `inventory` commit B does not prove `inventory` commit C is compatible if C has not been tested. Runtime reservation IDs may vary per run, yet contract compliance must still be verified for the exact **provider version**.

## 21. Relationship to Spring Cloud Contract and WireMock

In **Spring Cloud Contract (SCC)**, teams typically define contracts in a DSL, generate provider tests and stub artifacts, and use **WireMock/Stub Runner** for consumer tests. Dynamic ID examples also require valid test data, appropriate matchers, and substitution mechanisms (where supported by DSL/toolchain), **not Pact JVM's `@State` returning a Map directly**.

| Scenario | Pact | Spring Cloud Contract / WireMock |
| --- | --- | --- |
| Consumer wants GET with sample ID | Pact mock server serves example interaction. | SCC-generated stub or WireMock mapping returns sample response. |
| Provider has runtime ID in test DB | `@State` handler returns Map; provider state generator substitutes values during verify. | Provider-side generated tests/fixtures need a data-setup strategy aligned with contract DSL. |
| Provider gets verified | Pact verifier calls real provider; matching rules/generators apply. | Generated provider tests call provider implementation. |
| Artifacts/versions | Pact files and verification results in Pact Broker. | Contract/stub artifacts versioned per repository/build. |

**WireMock can simulate a provider's external dependency**, such as `payment-service`, to keep provider verification stable. However, when verifying `inventory-service`, Pact verifier requests must hit the **real `inventory-service`**. Never verify a WireMock stub and conclude the real codebase satisfies the contract.

## 22. Hands-on lab: two dynamic IDs and one new POST

Suppose `checkout-service` needs to verify:

**Scenario A — GET an existing reservation**

~~~http
GET /api/reservations/{reservationId}
~~~

Response 200 has `reservationId`, `customerId`, `sku`, and status `ACTIVE`.

**Scenario B — DELETE an existing reservation**

~~~http
DELETE /api/reservations/{reservationId}
~~~

Response 204 has no body.

**Scenario C — POST creating a new reservation**

~~~http
POST /api/reservations
Content-Type: application/json

{"customerId":"CUS-123","sku":"SKU-123","quantity":2}
~~~

Response 201 contains `reservationId` generated by the provider.

### Task 1: design provider states

Proposal:

| Case | Setup | Required return Map |
| --- | --- | --- |
| A | Create customer, create ACTIVE reservation with runtime ID | `reservationId`; `customerId` if response must match runtime `customerId`. |
| B | Create valid, cancellable reservation | `reservationId`. |
| C | Create customer/SKU with stock, **without pre-creating the POST reservation** | `reservationId` likely unnecessary; use matcher for newly created ID in response. |

If using a dynamic `customerId` in Case A, declare corresponding expressions everywhere the contract requires equality. If `customerId` only needs valid formatting and the consumer does not rely on correlation, type/pattern matchers may suffice. Do not invent invariants that do not exist in the API.

### Task 2: find the bug in the handler

~~~java
@State("An ACTIVE reservation exists")
Map<String, Object> state() {
    String id = fixture.createActiveReservation();
    return Map.of("id", id);
}
~~~

While the Pact uses:

~~~text
${reservationId}
~~~

**Issue:** key **id** differs from **reservationId**. The generator has no matching data to resolve the expression. Return:

~~~java
return Map.of("reservationId", id);
~~~

or coordinate changing the expression if tooling and contracts genuinely want key `id`.

### Task 3: classify the statements

1. "The consumer's Pact mock server calls `@State` on the provider to request dynamic IDs."
2. "A provider state can generate an ID before GET and return a map for the verifier to use."
3. "A generator on the request path automatically makes the response body use the same ID."
4. "An uncommitted transaction can prevent HTTP requests from reading the fixture."
5. "The map returned from `@State` serves as the provider version when publishing results."
6. "For POST requests generating IDs after the request, type/pattern matchers usually fit better than pre-request `@State` values."

**Answers:** (1) false; consumer uses examples. (2) true. (3) false; response body must be protected separately. (4) true. (5) false; version comes from build/CI. (6) true unless an agreed pre-allocation ID mechanism exists.

### Task 4: design for parallel runs

Two provider verification jobs run concurrently. Both need to create a reservation. Choose:

- Independent UUIDs or DB-assigned keys.
- Dedicated test database or isolated test namespace/tenant.
- Repeatable state setup with cleanup that never affects the other job's fixtures.
- No shared static fields passing IDs across interactions.
- Correlation logs keyed by interaction and test ID without sensitive data.

Explain why hardcoding `RSV-001` in both jobs fails more easily than returning dynamic IDs via a map.

## 23. Checklist for designing and verifying provider-state dynamic values

- [ ] Pact source matches consumer/provider pair and supports the generators in use.
- [ ] Provider state name in Pact matches `@State` handler name.
- [ ] **Input parameters** and **output return Map** are clearly distinguished.
- [ ] Handler creates or fetches a real fixture with IDs generated via the provider's mechanism.
- [ ] Map includes all required keys with exact casing and proper types.
- [ ] Expressions in Pact reference the exact keys without confusing them with example values.
- [ ] Consumer Pact tests use valid example paths/bodies and call the real HTTP client.
- [ ] Provider verification hits the real Spring Boot provider, not a stub simulating the provider itself.
- [ ] Generators are declared at every position needing runtime values, not just the request path.
- [ ] Two independent regex matchers are not treated as proof that two IDs are equal.
- [ ] For POST generating IDs post-request, matchers for new IDs are distinguished from pre-request state IDs.
- [ ] Fixtures are committed/readable via HTTP transactions, not merely flushed.
- [ ] State setup is independent, idempotent, and safe for parallel execution.
- [ ] Tests do not rely on interaction order or pass IDs via shared static fields.
- [ ] Path IDs are validly encoded; JSON ID types align with DTOs and matching rules.
- [ ] Missing generator keys or unsupported verifiers fail loudly for investigation, without silent fallback.
- [ ] Pact/spec versions align across consumer and provider toolchains.
- [ ] Verification results attach to specific provider commits/builds and publish per CI policy.
- [ ] `can-i-deploy` evaluates the exact version combinations, independent of fixture runtime IDs.

## 24. Conclusion

**Generating dynamic identifiers in provider states** decouples contracts from hardcoded IDs in a test database. The core flow is:

~~~text
Consumer declares interaction + example ID + provider-state expression
           |
           v
Pact file contains generator
           |
           v
Provider verifier invokes @State
           |
           v
@State creates fixture, captures real ID, returns Map
           |
           v
Verifier substitutes expression with runtime value
           |
           v
Sends request to real provider and matches response
           |
           v
Publishes verification under provider version / checks can-i-deploy
~~~

Keep three boundaries clear. **Example values** serve consumer mock tests; **the Map from `@State`** supplies runtime values for provider verification; **provider version** identifies the tested build on Pact Broker. Never conflate these roles.

Provider state generators fit best when **the value is known after setup and prior to the request**, such as the ID of a record targeted by GET/DELETE. When the ID is created only by the **POST under verification**, matchers for dynamic returned data are usually needed. Combine isolated fixtures, proper transactions, clear matching rules, and versioned CI/CD to catch breaking integration changes without turning test data details into API requirements.