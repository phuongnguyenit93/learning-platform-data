# Roles of @PactConsumerTest, @Pact, and @PactTestFor

A consumer-side contract test must answer three questions: **which client is being tested**, **what request/response exchange the client expects from the provider**, and **which test will actually call the mock provider to prove that expectation**. In Java/Spring with Pact JVM and JUnit 5, these concepts appear near the names `@PactConsumerTest`, `@Pact`, `@PactTestFor`, and `PactConsumerTestExt`. Without distinguishing their roles, a team might produce a Pact file where the test client never sends a request, or see green mock tests and mistakenly assume the real provider has been verified.

This lesson belongs to the **Pact consumer** section. We will use an example of `checkout-service` calling `catalog-api` to clearly see the test environment setup, the interaction definition, and how interactions are bound to test cases. Next, we cover reading artifacts, managing scenarios, provider states, detecting breaking changes, and connecting to Pact Broker/CI/CD. The code snippets use **Pact JVM JUnit 5** as examples; exact class/package names may vary depending on the library version pinned by your project.

## 1. Looking Clearly at the Three Layers of Responsibility

In a consumer Pact test, three different kinds of work coordinate together:

| Layer | Responsibility | Common elements in Pact JVM/JUnit 5 |
|---|---|---|
| **Environment setup** | Enable Pact integration with JUnit, create mock server, manage interaction lifecycle | `@ExtendWith(PactConsumerTestExt.class)` |
| **Contract definition** | Describe provider state, expected HTTP request, required HTTP response | Method annotated with `@Pact` and Pact DSL |
| **Binding and execution** | Select interaction or Pact method for the test, bind provider to mock server, verify real client | `@PactTestFor` and `@Test` |

The name `@PactConsumerTest` frequently appears in general descriptions of consumer contract tests or in a specific integration library/version. **Do not assume that every project with the Pact JVM JUnit 5 dependency provides an annotation by that exact name.** The widely used way to enable JUnit 5 integration—and the one illustrated throughout this lesson—is `@ExtendWith(PactConsumerTestExt.class)`. If a project uses an `@PactConsumerTest` annotation, inspect its package, version, and declared behavior before treating it as a drop-in replacement for the extension; if it is a composed meta-annotation that registers the Pact extension, it only handles the **setup** layer and does not replace `@Pact` or `@PactTestFor`.

Therefore, you cannot treat the three names in the title as interchangeable operations. The correct model is **initialize test → define contract → run client against contract**.

```mermaid
flowchart TD
    A["JUnit 5 + PactConsumerTestExt"] --> B["Find @Pact method"]
    B --> C["Create interaction with Pact DSL"]
    C --> D["@PactTestFor selects interaction and starts mock"]
    D --> E["Test calls mock server using real HTTP client"]
    E --> F{"Does request match interaction?"}
    F -->|No| G["Consumer test fails"]
    F -->|Yes| H["Mock returns described response"]
    H --> I["Assert client handles response"]
    I --> J["Write Pact artifact if test passes"]
```

The steps in the diagram show logical relationships; the exact timing of when Pact writes the artifact and verifies interactions also depends on the lifecycle and plugin version in use.

## 2. Clarifying @PactConsumerTest and PactConsumerTestExt

### 2.1. What JUnit 5 configuration is required?

In the widely used Pact JVM/JUnit 5 pattern, the test class registers the JUnit Jupiter extension:

```java
import au.com.dius.pact.consumer.junit5.PactConsumerTestExt;
import org.junit.jupiter.api.extension.ExtendWith;

@ExtendWith(PactConsumerTestExt.class)
class CheckoutCatalogPactTest {
    // @Pact and @Test methods go here.
}
```

`PactConsumerTestExt` is a **JUnit 5 extension**: it integrates preparing the Pact mock server, reading metadata from annotations, injecting `MockServer` into the test, and verifying that expected interactions were used properly. `@ExtendWith` is a **JUnit Jupiter** annotation, not `@Pact`.

Thus, in the configuration above, the component that “bootstraps the consumer Pact test” does not live on a single `@Test` method, but in the registered extension. If you forget `@ExtendWith(PactConsumerTestExt.class)` and have no equivalent registration mechanism, JUnit will not automatically have the Pact mock server/parameter resolver to inject `MockServer` into the test case.

### 2.2. So what is @PactConsumerTest?

Do not copy an example that only has:

```java
@PactConsumerTest
class SomeConsumerTest { /* ... */ }
```

and assume the code compiles on every version of `au.com.dius.pact.consumer:junit5`. This name must be checked against your project's **actual imports and API**. There are two cases to distinguish:

1. **`@PactConsumerTest` is provided by a library or a project meta-annotation.** In that case, check what extension it registers, whether it configures the provider/mock server, and whether it conflicts with `@ExtendWith`. Its role may simply be wrapping test setup.
2. **`@PactConsumerTest` is just a label used by an author to refer to the test type, or does not exist in the chosen dependency.** In that case, use `@ExtendWith(PactConsumerTestExt.class)` according to the actual JUnit 5 API available, rather than inventing an annotation by guesswork.

What remains constant across cases is that **the test setup part does not define business requests/responses**. Requests and responses must reside in the Pact DSL, and client behavior must be verified inside JUnit tests.

This framing also helps distinguish Pact from Spring Cloud Contract: SCC typically generates provider tests and stub artifacts from a DSL; whereas in Pact consumer JUnit 5 examples, the extension boots a mock server for interactions described by the consumer test code.

## 3. @Pact: Declaring Interactions the Consumer Actually Needs

`@Pact` is typically placed on a **factory method** returning a contract object, such as `RequestResponsePact` for HTTP interactions. The Pact DSL describes:

- **Given:** data state that needs to exist on the provider when verifying later.
- **Upon receiving:** description of the communication scenario from the consumer's perspective.
- **Request:** HTTP method, path, query, headers, and body sent by the consumer.
- **Response:** status, headers, and body the consumer needs to read.

Example:

```java
@Pact(consumer = "checkout-service")
RequestResponsePact pricedProduct(PactDslWithProvider builder) {
    return builder
        .given("product sku-42 is available with a price")
        .uponReceiving("checkout requests a priced product")
            .method("GET")
            .path("/products/sku-42")
            .headers("Accept", "application/json")
        .willRespondWith()
            .status(200)
            .headers("Content-Type", "application/json")
            .body(new PactDslJsonBody()
                .stringType("sku", "sku-42")
                .object("price")
                    .decimalType("amount", 89.90)
                    .stringValue("currency", "USD")
                .closeObject())
        .toPact();
}
```

Explanation:

1. `@Pact(consumer = "checkout-service")` records the logical consumer identity. This is not a build version or a JUnit test class name.
2. `pricedProduct` is the Java method name creating the contract; `@PactTestFor` can reference this exact name.
3. `given("product sku-42 is available with a price")` names the **provider state**. It **does not auto-seed a database** in the consumer test.
4. `uponReceiving(...)` helps test-report readers identify which behavior the interaction protects.
5. `method`, `path`, and `headers` describe the request the client must emit.
6. `willRespondWith` defines the mock provider's response; the real provider will have to satisfy this description during verification.
7. `stringType` and `decimalType` allow data types to act as matching rules; `stringValue("currency", "USD")` locks the business value when the consumer requires USD.

`@Pact` **does not execute HTTP requests**. It only creates an interaction definition for the extension/mock server to use. Writing only a `@Pact` method without a consumer test calling the real client provides no evidence that the consumer sends the right request or handles the response properly.

### 3.1. Matchers should be neither too strict nor too loose

Suppose the provider also returns `name` and `imageUrl`. If checkout only uses `sku` and `price`, the contract does not need to mandate every extra field. Pact response matching typically allows extra keys in objects as long as the described fields match.

Conversely, if checkout branches on `currency = "USD"`, a matcher requiring only that `currency` be any string would be too loose. Distinguish carefully:

| What consumer really needs | Example expectation | Design choice |
|---|---|---|
| SKU is a string | `sku: "sku-42"` | String type matcher |
| Price is a JSON number | `price.amount: 89.90` | Appropriate numeric/decimal matcher |
| Currency must be USD | `price.currency: "USD"` | Exact value matcher |
| Product name only for display | `name: "Coffee Grinder"` | String type matcher if consumer needs the field |
| Image field unused by consumer | `imageUrl` | Do not force into pact just because provider returns it |

The purpose of `@Pact` is to encode **the consumer's integration needs**, not snapshot the provider's entire JSON payload.

### 3.2. Can one @Pact contain multiple interactions?

The Pact DSL can describe multiple interactions as supported by the library API, and a consumer-provider pair can have multiple `@Pact` methods tested separately and then merged into the pair's contract artifact. In JUnit 5 practice, organizing **one `@Pact` method per clear business scenario** usually makes linking tests and debugging much easier.

For example, `pricedProduct` for `200` and `missingProduct` for `404`. Do not give both the same method name or share a vague description like `GET product` when expectations differ.

## 4. @PactTestFor: Binding Provider, Contract Method, and Test

`@PactTestFor` is an annotation in the Pact JUnit 5 integration used to **bind a test to a provider/interaction**. It can be placed on a class or test method depending on needs and version.

Class-level example:

```java
@ExtendWith(PactConsumerTestExt.class)
@PactTestFor(providerName = "catalog-api")
class CheckoutCatalogPactTest {
    // ...
}
```

`providerName = "catalog-api"` specifies the identity of the provider the tests interact with. When writing multiple interactions for the same provider, class-level identification avoids repetition.

Method-level example:

```java
@Test
@PactTestFor(pactMethod = "pricedProduct")
void checkoutCanReadPrice(MockServer mockServer) {
    // Use mockServer's URL to call the real client.
}
```

Here, `pactMethod` points to the **Java method name** `pricedProduct` annotated with `@Pact`; it does not point to the `uponReceiving` string, provider state, endpoint name, or Pact filename. The extension uses this information to locate the interaction to serve for the test.

### 4.1. Why must pactMethod match the exact name?

Suppose the factory method is renamed to `productPriceAvailable`, while the test still reads:

```java
@PactTestFor(pactMethod = "pricedProduct")
```

In that case, the Pact integration cannot find the declared contract method, or fails to link the test to the desired Pact. This is a test configuration error, not evidence of the provider breaking the contract. When refactoring a `@Pact` method's name, update the corresponding `pactMethod` reference.

### 4.2. Configuring port, host, and target

`@PactTestFor` also has options related to the mock provider such as port or hostname (depending on Pact JVM version). In typical examples, **there is no need to hardcode a port**: Pact can start the mock server on an available port and supply the URL via the `MockServer` parameter.

Write the client to use the URL injected into the test rather than hardcoding `http://localhost:8080`. Fixed ports easily cause collisions during parallel CI runs and risk the test accidentally calling a real server.

Some complex tests involve multiple providers or different target types; in those cases, configure specifically according to the project's Pact version API. Do not copy annotation parameters from another tutorial without verifying they are supported in your current dependency.

## 5. Complete Example: Combining Extension, @Pact, and @PactTestFor

Below is a consistent example for a Spring `RestClient` client. Imports are omitted to focus on the Pact lifecycle; the example requires JUnit Jupiter, Pact JVM consumer JUnit 5, and a Spring version that includes `RestClient`.

**Client code under test:**

```java
record PriceDto(BigDecimal amount, String currency) {}

record ProductDto(String sku, PriceDto price) {}

final class CatalogClient {
    private final RestClient restClient;

    CatalogClient(RestClient restClient) {
        this.restClient = restClient;
    }

    ProductDto findProduct(String sku) {
        return restClient.get()
            .uri("/products/{sku}", sku)
            .header("Accept", "application/json")
            .retrieve()
            .body(ProductDto.class);
    }
}
```

**Consumer contract test:**

```java
@ExtendWith(PactConsumerTestExt.class)
@PactTestFor(providerName = "catalog-api")
class CheckoutCatalogContractTest {

    @Pact(consumer = "checkout-service")
    RequestResponsePact pricedProduct(PactDslWithProvider builder) {
        return builder
            .given("product sku-42 is available with a price")
            .uponReceiving("checkout requests a priced product")
                .method("GET")
                .path("/products/sku-42")
                .headers("Accept", "application/json")
            .willRespondWith()
                .status(200)
                .headers("Content-Type", "application/json")
                .body(new PactDslJsonBody()
                    .stringType("sku", "sku-42")
                    .object("price")
                        .decimalType("amount", 89.90)
                        .stringValue("currency", "USD")
                    .closeObject())
            .toPact();
    }

    @Test
    @PactTestFor(pactMethod = "pricedProduct")
    void checkoutCanReadPrice(MockServer mockServer) {
        RestClient restClient = RestClient.builder()
            .baseUrl(mockServer.getUrl())
            .build();

        CatalogClient client = new CatalogClient(restClient);
        ProductDto product = client.findProduct("sku-42");

        assertNotNull(product);
        assertEquals("sku-42", product.sku());
        assertNotNull(product.price());
        assertEquals("USD", product.price().currency());
        assertTrue(product.price().amount().compareTo(BigDecimal.ZERO) > 0);
    }
}
```

How to read it:

1. **`@ExtendWith(PactConsumerTestExt.class)`** registers the extension so the test is served by Pact.
2. **`@PactTestFor(providerName = "catalog-api")`** sets the identity of the mocked provider.
3. **`@Pact(consumer = "checkout-service")`** attaches the consumer identity to the pact definition.
4. **`pricedProduct`** describes the request/response the mock provider needs to accept and return.
5. **`@Test`** is the annotation for JUnit to execute the test case.
6. **`@PactTestFor(pactMethod = "pricedProduct")`** selects the exact factory method creating the interaction for the test case.
7. **`MockServer`** holds the mock URL created by Pact, passed into the `RestClient` used by the application.
8. **Assertions** verify that the client code decodes and uses the response as expected.

In a real project, the client must handle errors and DTO nullability according to business requirements. The code above intentionally focuses only on the happy path. Pact API usage may vary slightly between versions; pin a consistent dependency version across the entire pipeline rather than using an unspecified latest version.

### 5.1. What actually makes the test fail?

The consumer test can fail if:

- The client calls `/product/sku-42` instead of `/products/sku-42`.
- The client uses HTTP `POST` instead of `GET`.
- The client omits a required header described in the pact.
- The client uses the real provider URL instead of `mockServer.getUrl()`, so Pact never receives the expected request.
- The client fails to decode `price` as an object or encounters an error converting the JSON number to `BigDecimal`.
- Assertions receive a different value than expected, e.g., `currency` is not `USD`.
- The test makes no request at all while Pact expects an interaction.

Those failures are primarily evidence that **the consumer did not fulfill the written contract**, not direct evidence about the quality of the real provider. Provider verification occurs in a separate pipeline.

## 6. Reading the Lifecycle from Running the Test to Generating the Pact File

In a typical consumer test run:

```text
JUnit Jupiter
  |
  +-- PactConsumerTestExt: initializes mock configuration
  |
  +-- @Pact: builds expected interaction
  |
  +-- @PactTestFor: binds provider and pactMethod
  |
  +-- @Test: calls real client to mockServer.getUrl()
  |
  +-- Mock: matches request, returns response per pact
  |
  +-- JUnit assertions: checks client behavior
  |
  +-- Pact integration: confirms interaction and writes pact artifact
```

A typical Pact file is named based on the participant pair, for example:

```text
target/pacts/checkout-service-catalog-api.json
```

The actual directory depends on the build tool and output directory configuration. With Gradle, a project might configure a different output; do not assume the path is always `target/pacts`. The Pact JSON content stores consumer, provider, interactions, and Pact specification format/version metadata.

The Pact file is a **contract artifact**, not a Java source file and not a stub generated by SCC. Consumer CI needs to publish this artifact alongside the consumer version if provider CI and Pact Broker are to use it.

### 6.1. Test passes but no Pact file appears

Common causes:

- Extension is not enabled or Pact configuration is incorrect.
- No test actually uses the `@Pact` method.
- Test fails before completing the interaction with the mock.
- The artifact is in a different output directory than where you are looking.
- CI only uploads JUnit reports without collecting the Pact output directory.
- File write permissions or parallel execution settings cause errors.

Inspect test logs and Pact output configuration for your library version; do not manually create a sample JSON file and treat it as an artifact generated from a passing consumer test.

## 7. Multiple Interactions: @Pact and @PactTestFor Must Map Accurately

A client does not only encounter success cases. For `GET /products/{sku}`, there can be:

| Scenario | Factory method with `@Pact` | Test method using `@PactTestFor` | Expected result |
|---|---|---|---|
| Product has price | `pricedProduct` | `pactMethod = "pricedProduct"` | `200` + price/currency |
| SKU not found | `missingProduct` | `pactMethod = "missingProduct"` | `404` + error code |
| System temporarily overloaded | `serviceUnavailable` | `pactMethod = "serviceUnavailable"` | `503` or agreed error contract |

Example of the second method:

```java
@Pact(consumer = "checkout-service")
RequestResponsePact missingProduct(PactDslWithProvider builder) {
    return builder
        .given("product sku-missing does not exist")
        .uponReceiving("checkout requests a missing product")
            .method("GET")
            .path("/products/sku-missing")
            .headers("Accept", "application/json")
        .willRespondWith()
            .status(404)
            .headers("Content-Type", "application/json")
            .body(new PactDslJsonBody()
                .stringValue("code", "PRODUCT_NOT_FOUND"))
        .toPact();
}

@Test
@PactTestFor(pactMethod = "missingProduct")
void checkoutHandlesMissingProduct(MockServer mockServer) {
    CatalogClient client = new CatalogClient(
        RestClient.builder().baseUrl(mockServer.getUrl()).build()
    );

    assertThrows(HttpClientErrorException.NotFound.class,
                 () -> client.findProduct("sku-missing"));
}
```

With default `RestClient`, `retrieve()` throws an exception for HTTP 4xx/5xx; the consumer-side test can assert the exception as shown here. If the application client translates errors into a custom domain type, assert that domain type instead of relying on the default exception.

Crucially, do not use a single `@Pact` method across multiple test cases in a way that accidentally causes Pact to report missing requests or non-deterministic results. Each test should bind to the right scenario. Pact usually merges used interactions for the same participant pair into the artifact, but write/merge rules must be checked per version to avoid parallel tests overwriting the artifact.

## 8. Provider State: Names in @Pact Are Used at Another Step

`given("product sku-42 is available with a price")` **does not require the consumer test to have a real product database**. It records a condition that the provider needs to prepare when verifying later.

On the Spring Boot provider side, the corresponding setup might look like:

```java
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@Provider("catalog-api")
@PactBroker
class CatalogProviderPactTest {

    @Autowired
    ProductRepository products;

    @State("product sku-42 is available with a price")
    void productWithPrice() {
        // Only use an isolated test database.
        products.deleteAll();
        products.save(productFixture("sku-42", "89.90", "USD"));
    }

    // @TestTemplate + PactVerificationInvocationContextProvider
    // and HttpTestTarget must be configured to call the real provider.
}
```

`productFixture(...)` is an illustrative helper function of the project. This is **provider-side verification**, not a consumer test using `@PactTestFor` as in the earlier sections.

Distinguish clearly:

- `@Pact` on the consumer side: records the provider state name and interaction in the Pact.
- `@State` on the provider side: fulfills that name by setting up data/conditions before the verifier calls the real application.
- `@Provider` and `@PactBroker`: specify the provider identity and Pact source for the provider verification test.
- `@TestTemplate` with `PactVerificationInvocationContextProvider`: allows JUnit to execute the downloaded interactions.

If the consumer requires `given("product sku-42 is available with a price")` and the provider lacks a corresponding handler, the verifier lacks the necessary setup to verify properly. Keep state strings consistent or use state parameters per the supported API to avoid creating countless state names differing only by ID.

Provider states must run independently, reset data, and never touch production. A database shared across multiple verifications or dependent on the real clock can cause non-deterministic results.

## 9. How Consumer/Provider Names Affect Pact Broker

Pact Broker identifies participants by logical name:

```text
consumer: checkout-service
provider: catalog-api
```

Therefore, if `@Pact` declares consumer `checkout-service` while the pipeline publishes under another application's version, the compatibility matrix will be misinterpreted. If `@PactTestFor(providerName = "catalog-api")` is used while provider verification uses `@Provider("catalog-service")`, they may be treated as two different participants.

Names must remain consistent across:

1. `@Pact(consumer = "...")` in consumer tests.
2. `@PactTestFor(providerName = "...")` or provider metadata used to generate the pact.
3. `@Provider("...")` in provider verification.
4. Participant names passed to the Pact Broker CLI/API.
5. Versions and environments attached to the right application in the pipeline.

Do not append `-staging`, `-v2`, or ports to participant names just because the environment changes or a new version is released. Track environments, branches, and versions separately from identity.

### 9.1. From artifact to can-i-deploy

Typical workflow:

```mermaid
sequenceDiagram
    participant CC as Consumer CI
    participant BR as Pact Broker
    participant PC as Provider CI
    participant DP as Deploy CI
    CC->>CC: Run @Pact + @PactTestFor
    CC->>BR: Publish pact + consumer SHA
    PC->>BR: Download relevant pacts
    PC->>PC: Prepare @State and verify provider
    PC->>BR: Publish verification + provider SHA
    DP->>BR: can-i-deploy by participant, version, environment
    BR-->>DP: Compatibility evidence
```

When the provider prepares to deploy, a typical command is:

```bash
pact-broker can-i-deploy \
  --pacticipant catalog-api \
  --version "$PROVIDER_SHA" \
  --to-environment production \
  --broker-base-url "$PACT_BROKER_URL" \
  --broker-token "$PACT_BROKER_TOKEN"
```

After a successful deployment, the pipeline must record the deployment in the Broker. If you only run consumer tests without publishing the Pact, or the provider fails to publish verification results and deployments, the Broker lacks sufficient evidence for the compatibility gate.

`@Pact` and `@PactTestFor` are therefore the **start of the pipeline**, not the entire contract-testing lifecycle.

## 10. Comparing with Spring Cloud Contract: Avoiding Purpose Confusion

A Spring project may use **Spring Cloud Contract** instead of Pact or combine them in a controlled way at different boundaries. Their roles differ:

| Aspect | Pact consumer JUnit 5 | Spring Cloud Contract |
|---|---|---|
| Expectation declaration | `@Pact` + Pact DSL in consumer tests | Groovy/YAML contract DSL from chosen contract source |
| Integration with test runner | `PactConsumerTestExt` + JUnit Jupiter | Verifier plugin generates provider tests for corresponding test framework |
| Where consumer calls mock/stub | Pact mock server running per interaction | Stub Runner using generated stub mappings/artifacts |
| Selecting contract for test case | `@PactTestFor(pactMethod = "...")` | Stub artifact configuration and client integration test |
| Provider verification | Pact provider verifier + state handlers | Generated provider tests from SCC DSL |
| Version evidence management | Pact Broker with compatibility matrix | Primarily via Git, CI, and versioned stub artifacts; no Broker-like matrix by default |

Do not look for an `@PactTestFor` equivalent in SCC just because both use Spring and mock HTTP. How the consumer calls stubs, how the provider generates tests, and how data is verified are configured according to each tool's own mechanism.

## 11. Common Errors and How to Fix Them

| Symptom | Common cause | Resolution |
|---|---|---|
| `MockServer` is not injected | Missing Pact JUnit 5 extension, wrong version, or test annotation not active | Register `@ExtendWith(PactConsumerTestExt.class)` and check dependencies |
| Compiler cannot find `@PactConsumerTest` | Tutorial uses another name or API absent in dependency | Check package/version; use `PactConsumerTestExt` with JUnit 5 as appropriate |
| Pact reports method not found | `pactMethod` does not match `@Pact` factory method name | Align the reference or method name consistently |
| Provider mock reports request mismatch | Wrong method/path/query/headers/body | Compare actual HTTP request against contract DSL |
| Consumer test green with no requests | Test is calling another mock or not triggering required interaction | Point real client to `MockServer.getUrl()` and inspect Pact logs |
| Test passes but production provider fails | Only tested consumer against mock, real provider not verified | Run provider verification and publish results |
| Provider verification reports state not found | `given(...)` name does not match `@State(...)` | Align state names; isolate fixtures |
| CI tests fail due to busy port | Hardcoded mock port | Use Pact-provided port whenever possible |
| No Pact file produced | Different output directory, test did not complete, or pipeline did not collect artifact | Check Pact output configuration and test execution results |
| Broker lacks evidence | Pact/result/deployment not published with right participant/version | Check CI metadata, selectors, and release records |
| Tests pass too easily | Loose matchers, not checking real consumer behavior | Add assertions and matchers for critical fields |
| Tests brittle when provider adds fields | Contract locks unnecessary response fields or DTO rejects unknown properties | Describe only what consumer uses; test JSON deserialization separately |

### 11.1. Do not equate “generating a Pact” with “contract verified”

Some workflows generate `checkout-service-catalog-api.json` without ever testing the provider side. That is only a **consumer-published requirement**. Other workflows verify the provider against a Pact without tracking which consumer version is running in production. That is **evidence lacking deployment context**. Only when tests, versions, and deployments are properly linked does the team have a basis to assess integration-breaking changes before release.

## 12. Exercise: Identify Which Annotations Are Misplaced

Look at this illustrative broken code snippet:

```java
@PactTestFor(providerName = "catalog-api")
class BrokenTest {

    @Pact(consumer = "checkout-service")
    RequestResponsePact pricedProduct(PactDslWithProvider builder) {
        // Create contract for GET /products/sku-42.
        return /* Pact DSL */;
    }

    @Test
    @PactTestFor(pactMethod = "findProduct")
    void verify(MockServer server) {
        // Suppose code calls http://localhost:8080 instead.
    }
}
```

There are three independent issues:

1. **Missing extension registration:** without `@ExtendWith(PactConsumerTestExt.class)` or an equivalent configuration, Pact JUnit 5 is not automatically activated.
2. **Wrong `pactMethod` name:** `findProduct` is not the `pricedProduct` factory method.
3. **Not using Pact's mock server:** the HTTP client calls `localhost:8080` instead of `server.getUrl()`, so the mock never receives the request and the test might call another application by mistake.

The fix:

```java
@ExtendWith(PactConsumerTestExt.class)
@PactTestFor(providerName = "catalog-api")
class CorrectlyWiredTest {

    @Pact(consumer = "checkout-service")
    RequestResponsePact pricedProduct(PactDslWithProvider builder) {
        // Return full Pact DSL as in the earlier example.
        return /* Pact DSL */;
    }

    @Test
    @PactTestFor(pactMethod = "pricedProduct")
    void verify(MockServer server) {
        // Create real client with baseUrl = server.getUrl().
        // Call client.findProduct("sku-42") and assert response.
    }
}
```

The last two blocks are **skeleton code for analysis**, not directly compilable examples since the return bodies are omitted. Examples with concrete interactions and HTTP clients are provided in section 5.

## 13. Checklist for Writing Pact Consumer Tests

- [ ] Project uses the right Pact JVM JUnit 5 dependency and JUnit Jupiter.
- [ ] `PactConsumerTestExt` is registered via `@ExtendWith` or a verified equivalent mechanism.
- [ ] Do not assume `@PactConsumerTest` is provided by every version; check imports if the project uses this name.
- [ ] `@Pact` sits on a valid Pact DSL factory method and attaches the accurate consumer identity.
- [ ] `@PactTestFor` declares the right provider identity and `pactMethod` for the test case.
- [ ] The JUnit `@Test` actually runs the application's HTTP client using the URL provided by `MockServer`.
- [ ] Request matchers check the actually required method, path, query, headers, and body.
- [ ] Response matchers verify fields/types/values the consumer depends on; avoid constraining unused fields.
- [ ] Success and error states are represented by clear interactions, with separate tests if behaviors differ.
- [ ] Provider state names in `given(...)` are recognized by provider-side `@State(...)` during verification.
- [ ] Provider fixtures are independent, data is reproducible, and production is unaffected.
- [ ] Consumer CI collects and publishes the Pact file with an immutable version.
- [ ] Provider CI verifies the Pact against a real build and publishes results with an immutable provider version.
- [ ] Pact Broker has deployment/release info so `can-i-deploy` evaluates the target environment accurately.
- [ ] Do not treat passing consumer mock tests as proof of real provider compatibility without running verification.

## Conclusion

In Pact JVM/JUnit 5, **`@Pact` describes what the consumer needs**, **`@PactTestFor` links the test case to the provider and contract factory method**, and **`PactConsumerTestExt` is registered via `@ExtendWith` to activate the consumer contract test environment**. As for `@PactConsumerTest`, identify precisely which package and version it belongs to and whether it is a project meta-annotation, rather than taking it for granted as a mandatory part of every JUnit 5 setup.

When the three layers of responsibility are clearly established, consumer tests do more than produce a Pact JSON file: they use the **real client** to send requests to the mock provider and verify response handling. Provider verification then runs the same contract against the real application, while Pact Broker ties evidence to versions and environments. Only then do you have the foundation to automate Java/Spring contract testing in CI/CD and catch breaking changes before deployment.