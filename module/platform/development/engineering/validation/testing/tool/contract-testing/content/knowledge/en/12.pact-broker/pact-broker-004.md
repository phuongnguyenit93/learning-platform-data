# Concepts of Pacticipant, Application Version, and Contract Content

In a microservice system, the question "Is Order Service compatible with Inventory Service?" is not precise enough. We must ask: **which version of Order Service, which version of Inventory Service, and which contract expectations have been verified?**

Pact Broker helps manage those relationships. The Broker does not just store a Pact JSON file; it stores **pacticipants** (applications participating in contract exchange), **application versions**, published **contract content**, **provider verification results**, and also records deployed or released versions if teams use environment management features. Based on these links, CI/CD can decide whether there is enough compatibility evidence to deploy.

This lesson focuses on the three most easily confused concepts:

1. **Pacticipant:** the stable identity of an application participating in the contract testing ecosystem.
2. **Application version:** an immutable version traceable to a build or commit of that application.
3. **Pact content:** the interactions and matching rules describing the expectations a consumer places on a provider.

Understanding these three layers is the foundation for using Pact JVM, Pact Broker, and `can-i-deploy` properly in Java/Spring projects. The examples below use Order Service, Inventory Service, and Shipping Service; identifiers, versions, and commands are illustrative data, not results executed on a specific Broker.

## 1. Context: Consumer-Driven Contracts Are Not Shared Schemas

Suppose Order Service uses an API of Inventory Service:

```http
POST /api/reservations HTTP/1.1
Content-Type: application/json

{"sku":"SKU-1201","quantity":2}
```

The consumer expects the response:

```http
HTTP/1.1 201 Created
Content-Type: application/json

{"reservationId":"res-1201","status":"RESERVED"}
```

In a **Pact consumer test**, Order Service describes the interaction and runs its real HTTP client against the Pact mock server. The generated Pact JSON reflects **what the consumer needs**. In **Pact provider verification**, Inventory Service reads the Pact and checks that the real provider application responds according to those expectations under the corresponding provider state.

To coordinate across multiple repositories, both teams publish and verify contracts through Pact Broker:

```mermaid
flowchart LR
    A[OrderService commit A] --> B[Pact consumer test]
    B --> C[Pact content X]
    C --> D[Pact Broker]
    E[InventoryService commit P] --> F[Provider verification]
    D --> F
    F --> G[Verification result]
    G --> D
    D --> H[Compatibility decision]
```

A passing Pact on the consumer side does not yet prove the real provider satisfies it. Conversely, a passing verification result on an old provider build does not automatically prove a new build is compatible. The Broker must **attach evidence accurately to versions**.

Pact Broker does not replace OpenAPI, JSON Schema, AsyncAPI, or Spring Cloud Contract. Those tools can also describe interfaces, but Pact Broker is especially useful when linking **consumer-generated interactions** with **provider verification** results across independent deployment pipelines.

## 2. What Is a Pacticipant?

A **Pacticipant** is the identity of an application/system participating in one or more Pact contract relationships. In most Java/Spring systems, one pacticipant corresponds to one independently deployable service, for example:

- `OrderService` — consumer of Inventory API.
- `InventoryService` — provider of Inventory API.
- `ShippingService` — consumer of Inventory API and possibly a provider for another service.
- `BillingService` — another application interacting with Order or Inventory.

**A pacticipant is not** a user logging into the Broker, a CI runner, a Kafka topic, a Git repository, or a version of an application. It is a stable logical name used by the Broker to organize contract relationships and application versions.

### 2.1. An Application Can Be Both Consumer and Provider at Once

Example:

```mermaid
flowchart LR
    O[OrderService] -->|consumer of| I[InventoryService]
    S[ShippingService] -->|consumer of| I
    B[BillingService] -->|consumer of| O
```

`OrderService` is a **consumer** when calling the Inventory API, but a **provider** when Billing Service calls the Order API. The Broker still needs only one pacticipant named `OrderService`; the role is an attribute of the **contract relationship**, not two mandatory identities.

This is critical when a single CI pipeline both publishes the service's Pacts as a consumer and publishes verification results for the service as a provider. Do not create `OrderServiceConsumer` and `OrderServiceProvider` merely because the same application has both roles, if the team actually deploys them as one shared versioned unit.

### 2.2. Pacticipants Differ From Deployment Environments

`InventoryService` deployed in `dev`, `staging`, and `production` is still **the same pacticipant**, with different application versions in each environment.

Do not create three pacticipants `InventoryServiceDev`, `InventoryServiceStage`, and `InventoryServiceProd` just to represent three environments. Doing so fragments contract history and makes it hard for the Broker to know that deployed versions belong to the same application. Environments should be represented using deployment/release recording features when the workflow uses them.

An exception is reasonable only if these are genuinely independent applications with separate names and lifecycles, not merely one service running in different namespaces.

## 3. Naming Pacticipants Strategically

Pacticipant names are used to connect operations:

- `@Pact(consumer = "OrderService", provider = "InventoryService")`.
- Pact JSON generated from consumer tests.
- `@Provider("InventoryService")` in provider verification.
- Application version and contract records on the Broker.
- Compatibility check and deployment recording commands.

A minor character discrepancy can make the Broker treat it as a different application:

| Name used | Name accidentally introduced | Risk |
|---|---|---|
| `InventoryService` | `inventory-service` | Two different pacticipants if Broker matches names strictly |
| `OrderService` | `order-service-v2` | Version history split, unless v2 is genuinely an independent application |
| `ShippingService` | `ShippingAPI` | Publish/verify pipelines fail to link the relationship |
| `BillingService` | `BillingService-staging` | Mixes application identity with environment |

Recommendations:

1. Lock in **one official name** per independently deployable service.
2. Put it in configuration reused by consumer and provider tests.
3. Use that exact name in Broker publishing, verification, and deployment recording.
4. Have a governance process when renaming; do not simply edit one annotation and leave old Pacts unlinked.
5. Do not embed commit hashes, branches, or environments in pacticipant names. Those belong to **versions** and **metadata**.

For APIs comprising multiple independently deployable services, you do not have to put everything under one pacticipant just because they share a repository or team. A useful boundary is the **unit that can be built, verified, and deployed independently**.

## 4. What Is an Application Version?

A pacticipant can have many **application versions**. Each version should identify an **immutable** source/build state of that pacticipant.

Example:

```text
Pacticipant: OrderService
  Version: 8a6b1f2   (consumer commit A)
  Version: b7e20cd   (consumer commit B)
  Version: 6d92a10   (consumer commit C)

Pacticipant: InventoryService
  Version: 2c91e33   (provider commit P)
  Version: 72bb4a0   (provider commit Q)
```

`8a6b1f2` is just an illustrative version string, not a real SHA. In real systems, you can use a full Git commit SHA, an immutable build ID, a release identifier, or a standardized combination.

### 4.1. Versions Belong to Each Pacticipant

Two services can share the string `1.8.0` and still be two **different** application versions:

```text
OrderService       version 1.8.0
InventoryService   version 1.8.0
```

The Broker ties versions to pacticipant names. There is no concept that every service version `1.8.0` shares the same build or contract. When querying compatibility, always consider the **pacticipant + version pair**, not just the version string.

### 4.2. Versions Are Not Branches, Tags, or Environments

| Concept | Example | Meaning |
|---|---|---|
| Pacticipant | `OrderService` | Which application? |
| Application version | `8a6b1f2...` | Which build/commit? |
| Branch | `feature/reservation-v2`, `main` | Which branch was the version built from? |
| Tag (legacy or supplemental when used) | `release-1.8` | Label to classify a version |
| Environment | `staging`, `production` | Which version is deployed/released where? |
| Pact content | JSON content and matching rules | What does this consumer version need the provider to do? |
| Verification result | Provider version P verified Pact X = pass/fail | Implementation compatibility evidence |

A branch can hold many commits. An environment can change versions many times. Therefore, using `main` or `production` as an **application version string** destroys traceability and easily leads to false compatibility results.

### 4.3. Choosing Immutable Versions

Suppose CI uses:

```text
OrderService version = latest
```

Today `"latest"` points to commit A; tomorrow the same `"latest"` version string points to commit B. If the two commits produce different Pacts, the Broker cannot interpret a consistent version and prior verification results can be misinterpreted.

Better:

```text
OrderService version = commit SHA or immutable build ID
```

If human-readable version display is needed, release labels or tags can be kept alongside without replacing the primary build identifier. For container deployments, also ensure the version maps to the corresponding image digest or image build, avoiding a floating Docker tag being reassigned.

## 5. What Is Pact Content?

**Pact content** is the contract content describing interactions between **one consumer and one provider**. For HTTP Pacts, it typically includes:

- Consumer name and provider name.
- List of interactions: description, provider state(s), request, and response.
- HTTP method, path, query, headers, and body reflecting what the consumer actually relies on.
- Matching rules to distinguish literals that must match exactly from dynamic data.
- Generators if used and supported by the toolchain.
- Metadata about the Pact specification and the library that generated the contract.

For message Pacts, content can describe message bodies, metadata, and asynchronous interactions instead of HTTP requests/responses. The Broker manages both types of content according to its capabilities and supported specifications.

### 5.1. Abbreviated Pact JSON Example

```json
{
  "consumer": {"name": "OrderService"},
  "provider": {"name": "InventoryService"},
  "interactions": [
    {
      "description": "create a reservation for available stock",
      "providerStates": [
        {"name": "SKU-1201 has at least two units available"}
      ],
      "request": {
        "method": "POST",
        "path": "/api/reservations",
        "headers": {
          "Content-Type": "application/json"
        },
        "body": {
          "sku": "SKU-1201",
          "quantity": 2
        }
      },
      "response": {
        "status": 201,
        "headers": {
          "Content-Type": "application/json"
        },
        "body": {
          "reservationId": "res-1201",
          "status": "RESERVED"
        }
      }
    }
  ],
  "metadata": {
    "pactSpecification": {
      "version": "3.0.0"
    }
  }
}
```

This example **omits matching rules/generators and detailed metadata** to explain structure, and is not a full artifact generated from a specific Pact JVM version. In reality, if `reservationId` is defined with a type matcher, the Pact file will include the corresponding matching rule. Do not strip matching rules from a real generated artifact and publish the simplified version yourself.

In the content above:

- `consumer.name` and `provider.name` are pacticipant identities.
- `description` is the interaction name helping humans identify purpose.
- `providerStates` are preconditions the provider must prepare during verification.
- `request` describes the call the consumer expects to send.
- `response` describes the response the consumer needs to receive.
- `metadata.pactSpecification.version` indicates the **Pact format/specification version**, **not** the version of OrderService or InventoryService.

### 5.2. Pact JSON Usually Does Not Define the Application Version

An example filename:

```text
build/pacts/OrderService-InventoryService.json
```

only indicates the application pair; it does not necessarily contain a commit SHA. When **publishing to the Broker**, the pipeline passes `consumer-app-version` and usually branch. The Broker links the **application version** with the published **Pact content**.

That is why you should not infer application version from the Pact filename. Files with the exact same name can be generated across different commits, with identical or differing content.

### 5.3. Contract Content Is Test Data, Not a Full API Description

A Pact may include only a few endpoints that OrderService uses. Inventory Service might expose dozens of other endpoints absent from that Pact.

Pact does not replace OpenAPI or an entire regression suite. It answers the question: **does this provider version satisfy the interactions published by that consumer version?**

## 6. Relationship Between Pacticipant, Application Version, and Pact Content

Consider three commits of OrderService:

| Consumer version | Consumer code change | Pact content |
|---|---|---|
| `O-A` | Initial reservation client | `P1` |
| `O-B` | Refactor logging, no interface change | `P1` |
| `O-C` | Consumer starts reading `expiresAt` | `P2` |

Both `O-A` and `O-B` are two different **application versions**, yet they can publish **the same Pact content P1**. `O-C` produces content P2 because response expectations changed.

```mermaid
flowchart LR
    OA[OrderService O-A] --> P1[Pact content P1]
    OB[OrderService O-B] --> P1
    OC[OrderService O-C] --> P2[Pact content P2]
    P1 --> IP[InventoryService]
    P2 --> IP
```

This is a key point: **one application version does not mean one unique new Pact content**, and **every commit does not have to produce a different contract content**.

Pact Broker can use content identity/equivalence to optimize storage and reuse appropriate verification evidence. Logically, think of each publication as linking a consumer application version to a version of contract content; do not assume from a regenerated JSON file that a provider implementation must rerun every verification if equivalence conditions are already recorded by the Broker.

However, **reusing results** depends on how the Broker determines content equivalence, provider version relationships, and selector/compatibility policies. It does not mean an old provider build's verification is always valid for a new build.

### 6.1. One Consumer Version Can Have Multiple Contracts

OrderService may call both Inventory Service and Payment Service. The same consumer application version `O-C` can publish:

```text
OrderService O-C
  -> Pact content P2 with InventoryService
  -> Pact content Q5 with PaymentService
```

Do not confuse one consumer version being attached to multiple Pacts **for different providers** with allowing one consumer version to arbitrarily mutate Pact content **for the same application pair** after publishing. In CI, enforce immutability and clear re-publication governance.

### 6.2. Multiple Consumers Can Place Different Expectations on the Same Provider

```text
OrderService O-C    -- Pact P2 --> InventoryService
ShippingService S-A -- Pact R1 --> InventoryService
BillingService B-D  -- Pact T3 --> InventoryService
```

To deploy a new version, InventoryService must consider **the consumer versions needing support**, not just OrderService's Pact. If ShippingService still needs the `warehouse` field that OrderService does not use, removing `warehouse` can break ShippingService even though OrderService's contract stays green.

## 7. Three Types of Versions You Must Never Equate

CI reports often display multiple version strings:

| Version | Belongs to | Example | Used to answer |
|---|---|---|---|
| **Consumer application version** | Consumer pacticipant | `OrderService / O-C` | Which consumer build is requesting the contract? |
| **Provider application version** | Provider pacticipant | `InventoryService / I-Q` | Which provider build ran verification? |
| **Pact specification version** | Pact format and matcher semantics | `V3` or `V4` per tooling | Can the verifier understand the artifact and matchers? |
| **Business API version** | Business interface published by API team | `/v1/reservations` | Which API version is the consumer using? |
| **Event schema version** | Asynchronous event payload | `eventVersion = 2` | Which message shape does the decoder use? |
| **Artifact/content identity** | Specific Pact content | `P2` / content identifier | Which interactions and rules were verified? |

A higher Pact specification version does not mean a higher application version; a Spring Boot application version `2.7.0` is not Pact spec v2.7 either. Likewise, `eventVersion=2` inside a Kafka payload does not mean the entire InventoryService is at application version 2.

### 7.1. Why Know the Pact Specification Version?

Pact V2/V3/V4 have different capabilities regarding interactions, matching rules, generators, and messaging. A consumer JVM may produce a Pact artifact that an older provider verifier cannot fully understand.

In such cases, the error belongs to **toolchain compatibility**, not the provider response. Align Pact JVM consumer/provider versions and required plugins or specifications. Do not "downgrade" matchers by deleting important rules without re-evaluating consumer requirements.

## 8. Publishing Is Not Verification

A complete lifecycle:

```mermaid
sequenceDiagram
    participant C as Consumer CI
    participant B as Pact Broker
    participant P as Provider CI
    C->>C: Run Pact consumer tests
    C->>B: Publish Pact content + consumer version/branch
    Note over B: Attach contract content to consumer version
    P->>B: Fetch Pacts of relevant consumers
    P->>P: Setup provider state, verify implementation
    P->>B: Publish result + provider version
    Note over B: Store evidence by version/content relationship
    C->>B: can-i-deploy before release
    B-->>C: Evaluate based on known evidence
```

Three operations must remain separate:

1. **Publish Pact:** register expectations of a consumer version.
2. **Publish verification result:** record evidence that a provider version satisfies or fails a Pact content.
3. **Record deployment/release:** inform the Broker which application version is active in which environment so it has sufficient evaluation context.

Performing only step 1 produces no compatibility result. Running verification locally without publishing the result may leave the Broker **unaware** of that evidence. And failing to record deployments/releases can leave environment-based checks missing information about actually running versions.

## 9. Java/Spring Example: Consumer Generating Pact Content

A Pact consumer test with JUnit Jupiter using stable pacticipant names:

```java
import au.com.dius.pact.consumer.Pact;
import au.com.dius.pact.consumer.dsl.PactDslJsonBody;
import au.com.dius.pact.consumer.dsl.PactDslWithProvider;
import au.com.dius.pact.consumer.MockServer;
import au.com.dius.pact.consumer.junit5.PactConsumerTestExt;
import au.com.dius.pact.consumer.junit5.PactTestFor;
import au.com.dius.pact.core.model.RequestResponsePact;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;

import java.util.Map;

import static org.junit.jupiter.api.Assertions.*;

@ExtendWith(PactConsumerTestExt.class)
class InventoryClientPactTest {

    @Pact(
        consumer = "OrderService",
        provider = "InventoryService"
    )
    RequestResponsePact reserveStock(PactDslWithProvider builder) {
        return builder
            .given("SKU-1201 has at least two units available")
            .uponReceiving("a request to reserve available stock")
            .path("/api/reservations")
            .method("POST")
            .headers(Map.of(
                "Content-Type", "application/json"
            ))
            .body(new PactDslJsonBody()
                .stringValue("sku", "SKU-1201")
                .integerValue("quantity", 2))
            .willRespondWith()
            .status(201)
            .headers(Map.of("Content-Type", "application/json"))
            .body(new PactDslJsonBody()
                .stringType("reservationId", "res-1201")
                .stringValue("status", "RESERVED"))
            .toPact();
    }

    @Test
    @PactTestFor(pactMethod = "reserveStock")
    void canReserve(MockServer mockServer) {
        InventoryClient client =
            new InventoryClient(mockServer.getUrl());

        ReservationResponse result =
            client.reserve("SKU-1201", 2);

        assertEquals("RESERVED", result.status());
        assertNotNull(result.reservationId());
    }
}
```

`InventoryClient` and `ReservationResponse` are OrderService-side classes built by the project; the example emphasizes Pact structure, not a standalone source class without the adapter.

Here:

- Pacticipant names are declared in `@Pact`.
- Interactions and matching rules are generated as **Pact content**.
- Application version is **not** determined by the test class name; CI supplies the version upon publishing.
- `given(...)` is the provider state that InventoryService will need to implement during verification.
- The consumer test only calls the Pact mock server; it does not prove InventoryService currently returns `201`.

### 9.1. Do Not Write Tests Just to Get Good-Looking JSON

If a test builds a request different from the production HTTP adapter, the Pact may pass while real OrderService sends the wrong path/header. Always call the **real client** like `InventoryClient.reserve(...)`, with the URL injected from `mockServer.getUrl()`.

If a test runs without actually sending requests to the mock or without executing the defined interaction, do not publish the Pact and label it "consumer contract pass." Read full test results and verify interactions were actually exercised successfully.

## 10. Publishing a Pact With Application Version and Branch

An illustrative command when the project has Pact Broker CLI and artifacts from Gradle:

```bash
pact-broker publish build/pacts \
  --consumer-app-version "<immutable-consumer-version>" \
  --branch "main" \
  --broker-base-url "https://pact-broker.example.test" \
  --broker-token "<ci-secret>"
```

The command illustrates common publish syntax; CLI version, artifact path, token, and authentication options must match the deployed infrastructure. With Maven, a different Pact artifact directory may be used, such as `target/pacts`.

Important:

- `--consumer-app-version` identifies the **OrderService version**, not the InventoryService version.
- `--branch` represents the branch containing the consumer version; it does not replace the version.
- Pact JSON files in the directory are published together with the corresponding consumer application version.
- Broker URL and token belong to CI/secret store configuration; do not commit credentials or print real tokens in logs.
- If the workflow uses a Gradle/Maven plugin to publish Pacts instead of the CLI, the concepts of version and branch **do not change**.

### 10.1. Set Version From Build Commit, Not From CLI Execution Time

A viable policy:

```text
consumer-app-version = Git commit SHA of OrderService build
consumer branch      = source branch of that commit
contract artifacts   = generated from the test run of that exact commit
```

If a pipeline publishes artifacts from commit A under version B, the Broker stores a false relationship. This can cause `can-i-deploy` to make evaluations based on evidence that does not represent the binary about to be deployed.

To prevent this, the pipeline can:

1. Build and run consumer tests from a specific commit.
2. Generate Pact artifacts in the same job or fetch build artifacts with clear provenance.
3. Publish the exact artifacts with that commit's version.
4. Tag the deployed image/binary with the same version or an immutable mapping.
5. Never publish Pacts from a build directory containing leftovers from a previous run.

## 11. Why Can One Pact Content Attach to Multiple Application Versions?

Suppose OrderService has two commits:

```text
Commit O-A:
  Change: add logging for retries
  Pact: P1

Commit O-B:
  Change: update metrics configuration
  Pact: P1
```

If two consumer test runs generate **equivalent contract content**, the Broker can link both consumer application versions to the same pact content. Provider verification of content P1 against provider version I-P can contribute evidence for relationships with both O-A and O-B according to how the Broker handles content links and results.

This provides two benefits:

- Avoids forcing the provider to re-execute all tests just because the consumer changed contract-neutral code, if appropriate evidence already exists.
- Avoids equating a new commit with an interface change; history shows **implementation code changed while expectations stayed the same**.

However, this does not mean:

- A new provider version I-Q automatically inherits I-P's green result.
- Consumer version O-C with Pact P2 automatically inherits evidence meant for P1.
- An interaction edited on another branch is automatically treated as equivalent just because the Pact filename is the same.

Treat Pact content identity as an element of the compatibility matrix, not an arbitrarily chosen version string.

### 11.1. Is "Semantically Similar" Content Guaranteed to Be Seen as Identical by the Broker?

Do not assume so. Two artifacts can express nearly identical requirements yet differ in interaction names, metadata, element ordering, matching rules, or serialization formatting. The Broker's content identification/deduplication mechanism operates according to its own implementation rules and version.

Therefore, do not casually change descriptions, matchers, or metadata expecting the Broker to definitely reuse every verification. Inspect published artifacts and what the Broker actually stores.

## 12. When Contract Content Changes Yet Application Version Does Not

An incorrect workflow scenario:

```text
Day 1:
  OrderService version O-A -> Pact content P1

Day 2:
  OrderService still version O-A -> Pact content P2
```

If the same version string is used for two different builds or two different contract contents, reports no longer prove an immutable application state. Depending on Broker configuration/version, a publish may be rejected, fail, or create hard-to-interpret relationships.

**Recommended policy:** a consumer application version represents an immutable build state; do not arbitrarily edit and republish contracts for the same version after it has been used for deployment decisions.

If the contract must be updated because the consumer genuinely changed:

1. Modify consumer code/tests.
2. Create a corresponding new application version.
3. Rerun Pact consumer tests.
4. Publish the new Pact content attached to the new version.
5. Provider fetches the new content to verify.
6. Use the new version's results to evaluate deployment.

Never "edit Pact JSON directly on the Broker" as a way to adjust expectations to fit a buggy implementation; that breaks the link between the contract and tested consumer behavior.

## 13. Provider Version and Verification Result

On the InventoryService side, Pact provider tests can use a JUnit Jupiter test template:

```java
@Provider("InventoryService")
@PactFolder("src/test/resources/pacts")
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class InventoryProviderPactTest {

    @LocalServerPort
    int port;

    @BeforeEach
    void before(PactVerificationContext context) {
        if (context != null) {
            context.setTarget(
                new HttpTestTarget("localhost", port)
            );
        }
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verify(PactVerificationContext context) {
        context.verifyInteraction();
    }

    @State("SKU-1201 has at least two units available")
    void stockAvailable() {
        inventoryFixture.replaceAvailable("SKU-1201", 5);
    }
}
```

This snippet is an illustrative skeleton, assuming imports, a real Spring Boot provider implementation, and a test-specific `inventoryFixture`. You can configure the Broker as the Pact source in CI instead of local `@PactFolder`. The aim here is to clarify the **provider version** tied to the build running this class.

Example:

```text
InventoryService version I-P:
  verified Pact P1 -> PASS

InventoryService version I-Q:
  verified Pact P1 -> FAIL
```

There is no contradiction: a refactor in I-Q can change responses and break P1, even though I-P verified successfully. Thus CI must attach results to the exact **provider application version**.

A provider verification result is not a permanent property of Pact content alone; it is evidence combining **provider implementation version + verified contract content + outcome** per Broker storage data and capabilities.

### 13.1. Provider State Must Be Accurate, Otherwise Results Mislead

The Pact interaction has `given("SKU-1201 has at least two units available")`. If the test database is out of stock and the handler does not reset state, the actual response will be `409` instead of `201`. Distinguish between:

- Provider implementation wrong against the contract.
- Test setup/provider state improperly prepared.
- Request routing, authentication, or serialization in the verification environment differing from production.

Red results must be investigated in context, not by editing the Pact to fit bad fixture data. Green results must be verified against the real implementation; do not mock out the entire provider endpoint just to return canned responses.

## 14. Compatibility Matrix: Not a Single System-Wide True/False Flag

Example:

| Consumer version | Pact content | Provider version | Verification | Interpretation |
|---|---|---|---|---|
| OrderService `O-A` | `P1` | InventoryService `I-P` | PASS | Evidence I-P satisfies P1 |
| OrderService `O-B` | `P1` | InventoryService `I-P` | PASS or equivalent content evidence | O-B may share the same expectations as O-A |
| OrderService `O-C` | `P2` | InventoryService `I-P` | FAIL | I-P lacks new requirement |
| OrderService `O-C` | `P2` | InventoryService `I-Q` | PASS | I-Q satisfies P2 |
| ShippingService `S-A` | `R1` | InventoryService `I-Q` | Unknown | Insufficient info to conclude |

Illustrative table; the "PASS or equivalent content evidence" field depends on Broker capabilities and recorded data, not a manual assignment.

**Missing verification is not equivalent to PASS.** If I-Q verified P2 but has not verified ShippingService's R1, you cannot conclude ShippingService S-A is compatible with I-Q. Depending on Broker/CI policy, `can-i-deploy` may return insufficient evidence or reflect configured compatibility rules.

The right questions are:

- Which versions are actually running in the target environment?
- Which Pact contents govern their interactions?
- Do candidate provider versions have corresponding verification results yet?
- Does any consumer still require an old Pact that the new provider broke?
- Has any version been released/deployed without being recorded on the Broker?

## 15. How Do Branches and Tags Relate to Application Versions?

**Branch** organizes the development stream, e.g., `main` or `feature/reservation-expiry`. One branch has many application versions over time.

```text
Branch main:
  OrderService O-A -> Pact P1
  OrderService O-B -> Pact P1
  OrderService O-C -> Pact P2

Branch feature/payment-audit:
  OrderService O-F -> Pact Q1
```

For provider CI to select relevant Pacts, the Broker supports consumer version selectors based on branches, mainline, and criteria appropriate to the workflow/version. Legacy tags may also be used by some systems; do not treat tags and first-class branches as completely identical concepts.

Common policy choices:

- Provider on main verifies Pacts meaningful to consumer main branches and deployed/released consumers.
- Feature branches can verify Pacts from matching feature branches under coordinated workflows.
- WIP/pending mechanisms, when configured, help provider CI detect new unsupported contracts without hiding incompatibility information.
- Final deployment gates must rely on the compatibility matrix appropriate to the **environment and versions**, not just the green status of a job selecting a few Pacts.

### 15.1. Pending Pact Does Not Mean Compatible

A new Pact can be marked/presented as pending in a provider verification workflow. The pending mechanism (if used) prevents a provider branch from being blocked repeatedly by a newly introduced unsupported contract; **a failed verification outcome is still a compatibility failure against that contract**.

Do not treat "provider CI is green because the failure was treated as pending" as solid `can-i-deploy` evidence for the version pair. When making release decisions, examine actual outcomes and completeness of verification results.

## 16. Deployment Environments: Which Versions Are Present?

An example:

```text
Production:
  OrderService O-B
  InventoryService I-P
  ShippingService S-A

Staging:
  OrderService O-C
  InventoryService I-Q
  ShippingService S-A
```

To check whether `InventoryService I-Q` can deploy to production, the Broker needs to know the consumer versions in production (e.g., OrderService O-B, ShippingService S-A), their corresponding Pact contents, and I-Q's verification results against them.

If only the latest branches are known without knowing which versions are deployed, concluding "latest version is compatible" can miss an older consumer running in production.

The Broker offers workflows to record deployments or releases for pacticipants and environments, depending on the application distribution model. This data should not be guessed from the latest Git commit, but **recorded by deployment pipelines after actually deploying/releasing**.

### 16.1. Deploy and Release Are Two Different Operational Events

For a microservice running on Kubernetes, a "deployment" is typically the instance rolled out to a specific environment. For a library or an application distributed for external installation, a "release" may fit better because multiple versions are used concurrently without the team knowing every individual runtime.

Recording choices should reflect the operational model. If a consumer has multiple instances/versions active concurrently during a rolling deployment, coexisting versions during the transition window must be accounted for.

Do not assume an environment always holds exactly one application version at all times; real blue/green, canary, and rolling updates may require checking compatibility against multiple versions.

## 17. Using can-i-deploy Properly

`can-i-deploy` is the mechanism to ask the Broker: **based on known contracts and verification results, does this application version have sufficient compatibility evidence against relevant versions in the target deployment location?**

An illustrative command if the team uses Pact Broker CLI:

```bash
pact-broker can-i-deploy \
  --pacticipant "OrderService" \
  --version "<immutable-consumer-version>" \
  --to-environment "production" \
  --broker-base-url "https://pact-broker.example.test" \
  --broker-token "<ci-secret>"
```

This illustrates putting **pacticipant + application version + target environment** into a single query. Syntax/options must match the deployed Pact Broker CLI version; never copy real tokens into scripts.

When the command returns "cannot deploy" or "insufficient data," check:

- Does the Broker know about that consumer version?
- Was the Pact content published?
- Are provider versions in the target environment recorded?
- Do verification results belong to the **current provider version and content**?
- Is any consumer/provider missing verified interactions?
- Is there an actual failure or just missing evidence?
- Did the pipeline pick the right environment and pacticipant?

**Do not use `can-i-deploy` as a substitute for running tests.** It evaluates published data; it does not boot the Spring Boot provider, set up databases, or send HTTP requests.

### 17.1. After Deploying, Record the Actual Version

Another illustrative command:

```bash
pact-broker record-deployment \
  --pacticipant "OrderService" \
  --version "<immutable-consumer-version>" \
  --environment "production" \
  --broker-base-url "https://pact-broker.example.test" \
  --broker-token "<ci-secret>"
```

Only record a deployment after the corresponding rollout has genuinely completed per the team's operational criteria. Recording prematurely or recording the wrong version causes subsequent checks to rely on inaccurate environment state.

For applications better modeled as releases, use the corresponding release-recording mechanism instead of faking a release as a deployment. This affects how the Broker determines which versions are actively in use.

## 18. Case Study: Content Unchanged, Version Changed

Suppose:

1. `OrderService O-A` publishes Pact `P1`. InventoryService `I-P` verifies P1 successfully.
2. `OrderService O-B` only modifies logging, regenerating an equivalent Pact P1.
3. InventoryService `I-P` has not changed.
4. The team wants to deploy O-B to production running I-P.

Points to examine:

- O-B is a **new application version**.
- The Pact content O-B needs may be **unchanged**.
- I-P already has verification evidence for P1, which can be useful if the Broker recognizes equivalent content.
- The deployment gate must still query relationships in the Broker rather than merely assuming "code didn't touch API so probably compatible."
- After O-B deploys successfully, the pipeline must record that version in the corresponding environment.

If O-B uses a new HTTP client yet the Pact test does not invoke the real client, P1 may be generated without reflecting production requests. This is a **consumer contract test quality** issue, not a Broker bug. Proper versioning cannot rescue a test that misrepresents consumer behavior.

## 19. Case Study: Content Changed, Provider Not Yet Supporting It

OrderService O-C starts reading `expiresAt` to cancel overdue reservations:

```json
{
  "reservationId": "res-1201",
  "status": "RESERVED",
  "expiresAt": "2026-12-12T12:30:00Z"
}
```

The new consumer test adds a matcher requiring `expiresAt` to be a UTC timestamp in the published format. Pact P2 differs from P1 because consumer expectations expanded.

If InventoryService I-P still returns a response without `expiresAt`, provider verification of I-P against P2 will fail. A viable handling approach:

- Upgrade provider to I-Q to add the needed field; verify both P1 and P2 while older consumers remain.
- Deploy provider I-Q first if maintaining backward compatibility with consumer O-B.
- Then deploy consumer O-C once the Broker records sufficient evidence.
- Record deployments at each stage.

Do not delete the `expiresAt` matcher just to deploy O-C immediately if OrderService actually reads that field. Also do not overwrite O-B's P1 with P2 after O-B is deployed; O-B still needs the expectation history it was built with.

### 19.1. Adding a Field Is Not Always Breaking for Every Consumer

A provider adding `expiresAt` to the response may remain compatible with O-B if O-B ignores unknown fields. Conversely, a provider removing `reservationId` can break both O-B and O-C.

That is precisely why the Broker manages **contracts published by each consumer version** rather than assigning the provider one list of fields "valid for all applications."

## 20. Common Process Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Setting version to `latest` | Cannot tie to an immutable build | Use commit SHA/build ID |
| Naming pacticipant by environment | Splits one service into unnecessary identities | Keep application name stable; record environment separately |
| Consumer and provider use different names | Pact not fetched/verified as expected | Align exact identities |
| Publishing commit A's Pact with version B | Evidence does not trace to the exact binary | Generate and publish from the same commit/build |
| Hand-editing Pact JSON without running consumer tests | No longer know if contract reflects real client | Run Pact consumer tests to generate artifacts |
| Using stale Pact from build folder | CI publishes outdated expectations | Clean build artifacts and verify provenance |
| Same version string for multiple distinct builds | Version ambiguity, untrustworthy verification history | Enforce immutable version policy |
| Confusing Pact spec version with app version | Misconfigured compatibility | Separate version layers |
| Treating Pact publish as provider verified | Missing evidence from provider | Run and publish provider verification result |
| Treating pending verification as pass | May deploy a contract the provider does not satisfy | Check outcomes and `can-i-deploy` |
| Ignoring old consumers still in production | New provider may introduce breaking changes | Use proper environment state/selectors |
| Not recording deployment after release | Broker lacks runtime information | Record deploy/release at the right time |
| Manually assigning PASS to unverified relationships | False confidence | Only use real results published by verifier |
| Looking at only one Pact from one consumer | Misses breaking other consumers | Verify the relevant contract set |
| Relying only on filename to identify content | Misses changed/unchanged content | Inspect publication and content relationships on Broker |

### 20.1. Not Every can-i-deploy Failure Is Caused by Code Incompatibility

An ineligible result can stem from:

- New contract not yet verified by the provider.
- Provider verified yet did not publish the result.
- Result attached to the wrong provider version.
- Broker does not yet know which versions are deployed.
- Misspelled pacticipant name.
- Pipeline queried the wrong environment or a non-existent build.
- Contract verified by the provider differs from the content the consumer just published.

Therefore, distinguish **proven incompatibility** from **missing compatibility evidence**. Both can block deployment, yet their causes and remediation differ.

## 21. Contract Content Is Also an Artifact Requiring Governance

Pact JSON can contain headers, request bodies, response examples, provider state parameters, and metadata. Thus, artifacts can inadvertently carry sensitive data:

- Real authorization tokens.
- Session cookies.
- Customer personal information.
- Payloads containing addresses, emails, account numbers.
- Secrets inside provider-state params.
- Internal URLs or identifying data meant only for testing.

Use synthetic data, test IDs, matchers, and non-sensitive sample values. Broker tokens must come from CI secret stores, never hardcoded in Pact files or published examples.

Broker permissions should also be scoped:

| CI identity | Typical operation | Unnecessary |
|---|---|---|
| Consumer CI | Publish Pacts for its own consumer | Full Broker admin permission |
| Provider CI | Read relevant Pacts, publish verification results | Permission to alter another consumer's contracts |
| Deployment pipeline | Query `can-i-deploy`, record deployments/releases | Permission to edit Pact JSON |
| Reader / API owner | Inspect Pacts, history, verification matrix | Publish or delete permissions unless assigned |

Pact Broker manages integration evidence, so improper write permissions can affect deployment decisions. Specific roles/tokens depend on the Broker in use and enterprise access policies.

## 22. Pact Broker and Spring Cloud Contract: Version Management Boundaries

In Spring Cloud Contract (SCC), many teams keep contracts in the provider's repository and publish a **stub artifact** versioned alongside the build. Consumers can use Stub Runner to download stubs for testing; providers run generated contract tests.

Pact Broker manages **consumer-generated Pact content** and **provider verification results by provider version**. Both workflows share the compatibility-testing goal yet do not share the same artifact model:

| Aspect | Pact / Pact Broker | Spring Cloud Contract |
|---|---|---|
| Typical declaration source | Consumer describes needed interactions | Provider / contract-owning team describes API and messages |
| Consumer test | Pact mock server / message fixture | Stub Runner / consumer tests using stubs |
| Provider verification | Verifies Pact against provider implementation | Generated verifier tests |
| Key artifact | Pact content + consumer version link | Contract/stub artifacts per release |
| Multi-version coordination | Pacticipants, branches, verification matrix, environments | Contract/stub and build artifact versions |
| Meaning of green stub tests | Does not prove real provider | Also does not prove generated provider tests passed |

Do not mix Pact's `consumer-app-version` with SCC's Maven artifact version assuming the two values mean the same thing. If an organization uses both, maintain a clear mapping from the application build to both Pact publication and stub artifacts to cross-check evidence.

## 23. Organizing Java/Spring Pipelines Around the Three Concepts

Suggested pipeline for **consumer**:

```text
Checkout OrderService commit O-C
   |
Build Java/Spring code
   |
Run JUnit Jupiter Pact consumer tests
   |
Generate OrderService-InventoryService.json (P2)
   |
Publish P2 with pacticipant OrderService + version O-C + branch
   |
Query can-i-deploy for target environment
   |
Deploy app version O-C if policy allows
   |
Record actual deployment of O-C
```

Pipeline for **provider**:

```text
Checkout InventoryService commit I-Q
   |
Build provider and isolated test environment
   |
Select relevant Pact contents from Broker
   |
Setup provider states and run Pact JVM verification
   |
Publish results for InventoryService version I-Q
   |
Query can-i-deploy for provider I-Q and target environment
   |
Deploy I-Q if policy allows
   |
Record actual deployment of I-Q
```

Selecting relevant Pacts must follow organizational workflow: appropriate branches, deployed/released consumer versions, and pending/WIP policies if used. Without selecting the right Pact set, a green provider verification job can miss consumers actually running in production.

### 23.1. Recording Events in the Right Place

The **source/build pipeline** is responsible for attaching content to the application version. The **provider verification pipeline** is responsible for attaching results to the provider version. The **deployment pipeline** is responsible for reporting which version is actually running in an environment.

Never let a build job guess production state from a branch named `main`, because a commit on main may never have been deployed.

## 24. Practice Exercise: Reading a Broker Matrix With Version/Content Thinking

Suppose the system has:

```text
Pacticipants:
  OrderService
  InventoryService
  ShippingService

Consumer versions:
  OrderService O-A -> Pact P1 with InventoryService
  OrderService O-B -> Pact P1 with InventoryService
  OrderService O-C -> Pact P2 with InventoryService
  ShippingService S-A -> Pact R1 with InventoryService

Provider versions:
  InventoryService I-P
  InventoryService I-Q

Verification:
  I-P verifies P1: PASS
  I-P verifies P2: FAIL
  I-Q verifies P2: PASS
  I-Q verifies R1: NOT YET VERIFIED
```

Answer for yourself:

**Question 1: Are O-A and O-B the same application version?** No. They are two different builds/commits, though they may reference the same Pact content P1.

**Question 2: Does I-P satisfy O-C?** Evidence shows I-P failed P2 required by O-C; do not deploy O-C assuming I-P remains compatible.

**Question 3: Is I-Q definitely safe to deploy with ShippingService S-A?** Not yet. There is no evidence I-Q satisfies R1, so verification or appropriate compatibility data is needed before concluding.

**Question 4: Does I-Q passing P2 automatically prove I-Q satisfies P1?** Not automatically. P2 may add, modify, or remove expectations compared to P1. Rely on results and content stored by the Broker, or verify P1 if consumers still need support.

**Question 5: Does renaming pacticipant OrderService to OrderServiceV2 migrate all existing contracts?** Do not assume so. Changing identity may create a separate pacticipant; follow a migration process and align names instead of changing silently.

**Question 6: Why is filename `OrderService-InventoryService.json` not enough?** It does not indicate which version published the file, whether content changed, which provider version verified it, or which versions are deployed.

You complete the exercise when you can look at a Broker table and clearly distinguish **application identity**, **application version**, **contract content**, and **verification result** without using those terms interchangeably.

## 25. Checklist Before Bringing Pact Broker Into CI/CD

- [ ] Each independently deployable application has a stable pacticipant name.
- [ ] An application serves as consumer/provider per contract relationship without creating unnecessary duplicate identities.
- [ ] `@Pact` and `@Provider` names match exactly.
- [ ] Application version is an immutable, traceable build/commit identifier.
- [ ] Branches, `latest`, or environments are never used as application versions.
- [ ] Understood that one application version can publish Pacts for multiple providers.
- [ ] Understood that multiple application versions can share equivalent Pact content.
- [ ] Do not confuse Pact specification version, business API version, and app version.
- [ ] Contract artifacts are generated from Pact consumer tests actually exercising the client/handler.
- [ ] Matching rules, provider states, and critical metadata are preserved intact in Pact artifacts.
- [ ] Never publish stale artifacts or hand-edit Pacts in ways that break provenance.
- [ ] Consumer CI publishes Pacts with the exact consumer version and branch.
- [ ] Provider CI selects the right Pact contents for consumer versions needing support.
- [ ] Provider verification runs against the real implementation and is attached to the exact provider version.
- [ ] Verification failure, pending, and missing evidence are distinguished.
- [ ] CI never treats publishing a Pact as provider-verified.
- [ ] `can-i-deploy` is queried with the exact pacticipant, version, and target environment.
- [ ] Deployments/releases are recorded after they actually occur.
- [ ] During rollouts with multiple concurrent versions, compatibility covers all relevant versions.
- [ ] Broker tokens and Pact artifacts contain no production secrets/PII.
- [ ] Pact content changes are tied to appropriate consumer versions without overwriting immutable versions.
- [ ] Behaviors outside Pact scope still have supplemental integration/security/stateful tests.

**Conclusion:** in Pact Broker, **pacticipant answers "which application?"**, **application version answers "which build?"**, and **Pact content answers "which interactions does that consumer build require?"**. Provider verification adds evidence on whether **a specific provider version** satisfies **specific contract content**. When combining these concepts with branches, deployment environments, and the `can-i-deploy` gate, Java/Spring teams can make release decisions on traceable compatibility evidence rather than relying on Pact filenames, green mock tests, or assumptions that "both services are on latest."
