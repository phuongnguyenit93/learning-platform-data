# Configuring `@AutoConfigureStubRunner`

In Java/Spring consumer testing, teams need to verify that the real HTTP client sends valid requests and handles responses properly without starting external providers. **Spring Cloud Contract Stub Runner** loads contract-generated stub mappings, starts stub servers, and exposes host/port information so tests can point the client to them. The `@AutoConfigureStubRunner` annotation integrates the Stub Runner lifecycle directly into the Spring test context.

For example, `checkout-service` calls `pricing-service`. The provider has published stub artifact `com.example:pricing-service:2.4.0:stubs`. When checkout tests start, Stub Runner downloads the artifact, launches the stub server, and tests invoke `PricingClient` over HTTP. This validates serialization, headers, path, query, status, and response mapping of the client adapter against a versioned contract.

This lesson belongs to the **Stub Runner** chapter in module `ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING`: practical Java/Spring contract testing with Pact, Pact Broker, and Spring Cloud Contract, from consumer interactions to provider verification, stub generation, data isolation, versioning, and CI/CD.

**Objectives:** understand the annotation, declare stub coordinates, select stub download sources, retrieve ports, configure multiple providers, wire HTTP clients, diagnose errors, and run Stub Runner reproducibly in CI.

## 1. What does `@AutoConfigureStubRunner` do?

`@AutoConfigureStubRunner` integrates Stub Runner into the Spring test context. When the context initializes, the configuration instructs Stub Runner to locate stub artifacts by coordinates, start stub servers, and register metadata so tests can retrieve endpoints.

It typically handles four tasks:

1. Resolve stub artifacts by group, artifact, version, and classifier.
2. Load HTTP stub mappings packaged inside the artifact.
3. Start the stub server on a configured or dynamically allocated port.
4. Expose the endpoint so tests can configure the HTTP client.

The annotation **does not** start the real provider application, execute generated provider tests, or check Pact Broker compatibility. It simulates responses strictly from contract-generated stub mappings.

### 1.1. Position in test architecture

```mermaid
flowchart LR
    A[Checkout Spring test context] --> B[@AutoConfigureStubRunner]
    B --> C[Resolve pricing stubs artifact]
    C --> D[Load WireMock mappings]
    D --> E[Start stub server]
    E --> F[Expose host and port]
    F --> G[PricingClient sends HTTP request]
    G --> E
    E --> H[Stub response]
    H --> G
    G --> I[Assertions on consumer behavior]
```

The client must still cross the HTTP boundary. If a test replaces `PricingClient` with a Mockito mock, Stub Runner may have started, yet no request/response behavior of the client adapter is actually tested.

## 2. Required test-scope dependency

Maven:

```xml
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-starter-contract-stub-runner</artifactId>
    <scope>test</scope>
</dependency>
```

Gradle Kotlin DSL:

```kotlin
dependencies {
    testImplementation(
        "org.springframework.cloud:spring-cloud-starter-contract-stub-runner"
    )
}
```

Versions should be managed via the Spring Cloud Contract BOM or dependency management compatible with your project's Spring Boot/Spring Cloud release train. Never pull arbitrary latest versions or mix incompatible versions between test runtime and the SCC stub-generating plugin.

Stub Runner is a testing tool; keep the dependency in test scope. Since checkout is the consumer, declare it in checkout. The provider module is responsible for generating and publishing stubs; the consumer module resolves and uses them.

## 3. Basic annotation structure

```java
@SpringBootTest
@AutoConfigureStubRunner(
    ids = "com.example:pricing-service:2.4.0:stubs:18089",
    stubsMode = StubRunnerProperties.StubsMode.LOCAL
)
class CheckoutPricingStubRunnerTest {
    // Test consumer HTTP client against pricing stub.
}
```

Components:

- `ids`: list of stub artifacts to start.
- `stubsMode`: where Stub Runner locates artifacts.
- `18089`: example port for the stub server.
- `LOCAL`: fetch artifact from local Maven repository.

The annotation is typically imported from `org.springframework.cloud.contract.stubrunner.spring.AutoConfigureStubRunner`; the mode enum belongs to Stub Runner properties. Verify packages/APIs against your project's SCC version.

## 4. Understanding stub coordinates in `ids`

Common coordinate format:

```text
groupId:artifactId:version:classifier:port
```

Example:

```text
com.example:pricing-service:2.4.0:stubs:18089
```

| Component | Example value | Meaning |
|---|---|---|
| groupId | `com.example` | Artifact namespace |
| artifactId | `pricing-service` | Artifact name |
| version | `2.4.0` | Stub version |
| classifier | `stubs` | Artifact containing stub mappings |
| port | `18089` | Stub server port |

Classifier `stubs` is the standard convention of the Spring Cloud Contract Maven plugin when packaging mappings. Actual classifiers depend on the provider's artifact publishing config and must match published coordinates.

### 4.1. Stub artifact vs. application JAR

`com.example:pricing-service:2.4.0` and `com.example:pricing-service:2.4.0:stubs` are two distinct artifact variants:

- Application JAR holds bytecode and provider implementation.
- Stub artifact holds mappings simulating provider HTTP behavior for consumer tests.

Consumer tests normally need the stub artifact, not a compile dependency on the provider implementation.

### 4.2. One stub or multiple stubs?

`ids` can declare multiple coordinates:

```java
@AutoConfigureStubRunner(
    ids = {
        "com.example:pricing-service:2.4.0:stubs:18089",
        "com.example:inventory-service:1.8.1:stubs:18090"
    },
    stubsMode = StubRunnerProperties.StubsMode.LOCAL
)
```

When checkout requires both pricing and inventory, each artifact gets its own server. Never share a single port across multiple stub servers. With multiple providers, document which service maps to which port and configure each client independently.

## 5. Choosing `stubsMode`: CLASSPATH, LOCAL, or REMOTE

Stub Runner supports common stub resolution modes:

| Mode | Source | When to use |
|---|---|---|
| `CLASSPATH` | Stub mappings already on test classpath | Test artifacts/stubs added directly to classpath |
| `LOCAL` | Local Maven repository or resolver local cache | Local development, locally installed modules |
| `REMOTE` | Remote artifact repository | CI and tests using published artifacts |

Exact enum names and detailed behavior should be verified against your pinned SCC version. Operational semantics:

- **CLASSPATH** avoids remote downloads during tests; mappings must already exist on the classpath per configuration.
- **LOCAL** is convenient when the provider build already installed the stub artifact into the local Maven repository.
- **REMOTE** suits artifacts published to a repository that consumer builds are authorized to read.

### 5.1. LOCAL example

```java
@SpringBootTest
@AutoConfigureStubRunner(
    ids = "com.example:pricing-service:2.4.0:stubs:18089",
    stubsMode = StubRunnerProperties.StubsMode.LOCAL
)
class CheckoutPricingStubRunnerTest {
}
```

Before running, the artifact coordinates must exist in the local repository used by Maven/Gradle resolvers. If stubs have not been installed or published, Stub Runner cannot invent contracts on behalf of the provider.

### 5.2. REMOTE example

```java
@SpringBootTest
@AutoConfigureStubRunner(
    ids = "com.example:pricing-service:2.4.0:stubs:18089",
    stubsMode = StubRunnerProperties.StubsMode.REMOTE,
    repositoryRoot = "https://repo.example.test/maven-releases"
)
class CheckoutPricingRemoteStubTest {
}
```

`repositoryRoot` illustrates a repository root; endpoint, authentication, and repository layout must match your organization's artifact repository. Never hardcode tokens or passwords in source. Credentials belong in Maven settings, Gradle credentials, or CI secret stores.

### 5.3. Dynamic versions and releases

Versions like `+` or `LATEST` may be handy during experiments, but cause two runs on the same commit to download different stub contents. Release verification should pin immutable versions and record checksums alongside provider build/source revisions. Dynamic versions belong strictly in intentional development workflows.

## 6. Retrieving the port via `@StubRunnerPort`

To avoid hardcoding ports in test logic, use `@StubRunnerPort` to receive the port assigned to the artifact:

```java
@SpringBootTest
@AutoConfigureStubRunner(
    ids = "com.example:pricing-service:2.4.0:stubs:0",
    stubsMode = StubRunnerProperties.StubsMode.LOCAL
)
class CheckoutPricingStubRunnerTest {

    @StubRunnerPort("pricing-service")
    int pricingPort;
}
```

In this example, port `0` requests an available port as supported by the version/configuration. Tests read the actual port via the injected field. The name in `@StubRunnerPort` typically references the artifactId; if artifact coordinates or aliases differ, use the exact identifier Stub Runner recognizes.

If your SCC version does not support dynamic port allocation in this manner or requires a different range/configuration, assign an explicitly managed port and prevent parallel test suites from colliding.

### 6.1. Using the port to construct an HTTP client

This example assumes `PricingHttpClient` is an application adapter taking `RestClient` in its constructor. In real projects, use your production client's constructor/configuration:

```java
@SpringBootTest
@AutoConfigureStubRunner(
    ids = "com.example:pricing-service:2.4.0:stubs:0",
    stubsMode = StubRunnerProperties.StubsMode.LOCAL
)
class CheckoutPricingStubRunnerTest {

    @StubRunnerPort("pricing-service")
    int pricingPort;

    @Test
    void sendsQuoteRequestAndMapsResponse() {
        RestClient restClient = RestClient.builder()
            .baseUrl("http://localhost:" + pricingPort)
            .build();

        PricingHttpClient client = new PricingHttpClient(restClient);

        Quote quote = client.createQuote(
            new CreateQuoteRequest("SKU-42", 2)
        );

        assertThat(quote.amount()).isEqualByComparingTo("250000");
        assertThat(quote.currency()).isEqualTo("VND");
    }
}
```

The example focuses on wiring the port; constructors, DTOs, and assertions must match application code. To test the real adapter, configure the production adapter with the stub's base URL in a test profile rather than building a separate client with different production logic.

## 7. Wiring client base URLs in the Spring test context

An application might configure the pricing endpoint via a property:

```yaml
pricing:
  base-url: http://pricing-service
```

In production, `pricing.base-url` points to real service discovery or DNS. In tests, it must point to the host/port assigned by Stub Runner. Several patterns work:

1. Use `@StubRunnerPort` and instantiate the test adapter with that port.
2. Use test configuration to construct a client bean with the dynamic base URL.
3. Use property overrides if your SCC version/config exports the port as a property.
4. Use `@DynamicPropertySource` only if a stable port is retrievable before Spring instantiates property-dependent beans.

Never assume Stub Runner internal property names remain identical across versions. Verify your exact API/version if using property-based wiring. With `@DynamicPropertySource`, the registration method must access the port before client beans initialize; field injection happens afterward, so static methods cannot read instance fields.

### 7.1. Keep the production adapter, swap the endpoint

A clean design injects the base URL into the HTTP client via constructor or configuration properties. Tests swap only the endpoint:

```java
@ConfigurationProperties(prefix = "pricing")
public record PricingProperties(URI baseUrl) {
}
```

The production adapter reads `PricingProperties` to build `RestClient`. The test context supplies a URI pointing to Stub Runner. Consequently, the exact same serialization, headers, timeouts, and error mappings are tested—only host and port change.

## 8. Testing a realistic interaction

Suppose a stub mapping generated from an SCC contract specifies:

- Request: `POST /v1/quotes`.
- Header: `Content-Type: application/json`.
- Body: `sku=SKU-42` and `quantity=2`.
- Response: `201`, `quoteId`, `amount`, `currency`.

A test must verify more than server startup:

```java
@Test
void createsQuoteThroughPricingClient() {
    CreateQuoteRequest request =
        new CreateQuoteRequest("SKU-42", 2);

    Quote response = pricingClient.createQuote(request);

    assertThat(response.quoteId()).isNotBlank();
    assertThat(response.amount()).isEqualByComparingTo("250000");
    assertThat(response.currency()).isEqualTo("VND");
}
```

If stub mappings match on body/headers/path, an invalid request may receive 404 or a default response from the stub server. That signals the client did not send the expected interaction. Inspect stub server logs and actual requests to pinpoint the mismatch.

### 8.1. Assert what the consumer depends on

You do not need to assert every internal field of a response if checkout ignores it. However, fields driving business decisions must be verified. For example, checkout computes totals from `amount` and displays `currency`; tests must validate the corresponding type and value mapping.

### 8.2. Verify error mapping

Consumers often must handle 404 `SKU_NOT_FOUND` or 409 `SKU_INACTIVE`. Create dedicated contract interactions for error responses and verify that the adapter maps status/body into the right exceptions or domain results. A single happy-path test never proves error handling works.

## 9. Multiple providers and per-stub configuration

Example checkout calling both pricing and inventory:

```java
@SpringBootTest
@AutoConfigureStubRunner(
    ids = {
        "com.example:pricing-service:2.4.0:stubs:0",
        "com.example:inventory-service:1.8.1:stubs:0"
    },
    stubsMode = StubRunnerProperties.StubsMode.LOCAL
)
class CheckoutMultiProviderTest {

    @StubRunnerPort("pricing-service")
    int pricingPort;

    @StubRunnerPort("inventory-service")
    int inventoryPort;
}
```

When using dynamic ports, each stub must be identified independently. Test configuration builds two distinct base URLs. Never point both clients at a single port expecting Stub Runner to route providers by artifact coordinates; routing depends on HTTP requests and the mappings loaded into each server.

### 9.1. Avoid loading every stub in one test suite

Declare only the stubs a suite actually needs. Loading excessive artifacts slows test contexts, increases version conflict risk, and obscures failure root causes. When two test groups require different provider sets, use separate test classes/configurations to limit scope.

## 10. Locating stubs via classpath, local, or remote repositories

The three modes handle three artifact distribution styles. Choose by lifecycle:

```mermaid
flowchart TD
    A[Consumer test starts] --> B{Stub source mode}
    B -->|CLASSPATH| C[Resolve mappings on test classpath]
    B -->|LOCAL| D[Resolve from local artifact repository]
    B -->|REMOTE| E[Resolve from configured remote repository]
    C --> F[Load stub mappings]
    D --> F
    E --> F
    F --> G[Start stub server]
    G --> H[Expose port to test]
```

### 10.1. CLASSPATH

Fits when stubs are already placed on the test classpath or bundled in resources per supported configuration. Handy for self-contained test modules, though you must track which artifact supplies mappings and avoid mixing multiple versions of the same artifact.

### 10.2. LOCAL

Fits when developing provider and consumer in the same workspace, or when a provider build has installed its stub artifact into the local repository. When building provider and consumer sequentially, ensure the stub artifact is generated/packaged/installed in the proper phase before consumer resolution runs.

### 10.3. REMOTE

Fits CI or teams sharing an artifact repository. Pin versions, keep credentials outside source, and verify artifact checksums. If the repository is unreachable, never interpret a stub download failure as a provider contract mismatch.

## 11. Connecting Maven multi-module or Gradle builds

In a Maven reactor, build the provider first to generate/package/install stubs, then let consumer tests resolve artifacts by coordinates. Identify which lifecycle goal creates stubs and when the classifier artifact becomes available; never assume running `mvn test` alone produces the stub JAR.

Illustrative guidance:

```bash
# Provider: generate/package/install stub artifact per configured plugin lifecycle
mvn -pl pricing-service -am install

# Consumer: run test suite using pinned stub
mvn -pl checkout-service test
```

These commands are illustrative; projects may require `verify`, profiles, or specific plugin goals. Do not add a compile dependency on the provider's executable JAR just to force reactor build ordering.

In Gradle, the producer needs a task/package step for the stub artifact, while the consumer needs a stub dependency and a Test task running Stub Runner. Exact task names vary by plugin/version. Both build tools must ensure artifact coordinates and classifiers match.

## 12. Pinning versions and controlling provenance

A test report is valuable when you know precisely which stub ran:

```text
Consumer: checkout-service
Consumer build: C-109
Provider stub: com.example:pricing-service:2.4.0:stubs
Stub source revision: commit containing contract DSL
Stub checksum: SHA-256 of artifact
Stub Runner mode: LOCAL or REMOTE
Test suite: checkout-pricing-contract
Result: PASS
```

Do not log only `2.4.0` if your artifact repository permits overwriting release artifacts. Use immutable release versions and checksums. For local SNAPSHOTs, record exact commits/builds to prevent confusion across runs.

### 12.1. Stub version is not provider deployment version

Stub artifacts are often released alongside provider versions or related versioning policies, but that never proves that provider version is deployed. A consumer test against stub `P-204` does not prove production runs `P-204`. If releases must validate deployed pairs, use a Pact Broker deployment-aware gate or equivalent registry/pipeline metadata.

## 13. Configuring test profiles without leaking to production

Supply the stub base URL inside the test context/profile. Example:

```yaml
pricing:
  base-url: http://localhost
```

The final host/port must combine with the port allocated by Stub Runner. Never commit fixed test ports into production application config. Never enable Stub Runner in production profiles or runtime packaging.

Repository credentials and tokens must stay out of annotations and source files. Remote repository auth belongs in Maven settings, Gradle credentials, or secret stores. Never print secrets in logs.

## 14. Stub Runner lifecycle and Spring context

Because the annotation lives on test classes, stub servers follow the Spring test context lifecycle. When multiple test classes share the same context configuration, Spring TestContext caching may reuse the context depending on setup. Never assume servers restart before every test method.

Keep in mind:

- Do not manually close Stub Runner-managed ports inside individual test methods.
- Do not modify mapping files after server startup without a supported reload mechanism.
- Do not share mutable state across tests sharing a stub server/context.
- When test suites need distinct mappings or settings, separate contexts or configurations.
- Inspect startup logs whenever context initialization fails before any test method runs.

### 14.1. Fixed vs. dynamic ports

Fixed ports are easy to debug and can work on isolated CI workers. However, local developers running multiple modules in parallel may hit bind exceptions. Dynamic ports prevent collisions; tests must retrieve assigned ports rather than hardcoding them.

Do not configure port `0` or port ranges unless your pinned SCC version/plugin supports them in the exact way intended. Confirm release semantics and actual test startup inside the project after any change.

## 15. Inspecting stub mappings and matching behavior

Stub servers return responses only when requests match mappings. Typical conditions include:

- HTTP method.
- URL path.
- Query parameters.
- Request headers.
- Request body and JSON path matchers.
- Priority/order when multiple mappings match.

For example, if the consumer sends `quantity` as a string instead of a number, or uses the wrong content-type header, the mapping may fail to match. Never relax stubs to accept arbitrary requests just to pass tests; identify the expected request contract and fix either the client or contract source per agreement.

### 15.1. Stub matchers are not full provider semantics

Stub mappings simulate interactions without executing provider business logic. A response `amount=250000` can be returned even if the real database lacks that SKU. Provider generated tests supply separate evidence and must run in the provider pipeline.

### 15.2. Multiple mappings on the same path

If one path/method serves multiple scenarios, mappings may inspect request bodies or headers to distinguish them. Tests must supply all discriminating conditions. Avoid ambiguous mappings where priority accidentally picks an unintended response.

## 16. Testing request bodies, headers, and queries

A solid client contract test verifies that the adapter constructs valid requests. With `RestClient`, configure request headers, JSON bodies, and query parameters using production code. Conceptual example:

```java
public Quote createQuote(CreateQuoteRequest request) {
    return restClient.post()
        .uri("/v1/quotes")
        .contentType(MediaType.APPLICATION_JSON)
        .body(request)
        .retrieve()
        .body(Quote.class);
}
```

If the contract requires tenant or correlation ID headers, tests should confirm mappings match when the client emits those headers. If query parameters repeat, carry Unicode, or include special characters, test those cases explicitly. Never hit stubs with hand-built raw HTTP requests in tests when the goal is verifying the production client adapter.

## 17. Diagnosing common errors

| Symptom | Possible cause | Resolution |
|---|---|---|
| Stub artifact not found | Wrong group/artifact/version/classifier or unpublished artifact | Verify coordinates and repository |
| LOCAL fails to resolve | Stub not installed in local repository | Run proper producer package/install lifecycle |
| REMOTE download fails | Wrong repository URL/auth/network | Check repository root and secret config |
| Port bind exception | Fixed port already in use | Use another port or supported dynamic port |
| `@StubRunnerPort` receives no port | Identifier mismatches artifact or stub didn't start | Check artifactId and runner startup logs |
| Request returns 404 | Method/path/query/header/body failed to match mapping | Compare actual request against mapping |
| Test calls live provider accidentally | Base URL not overridden | Check client config and test profile |
| Test passes yet adapter wasn't called | Test used raw helper client or mocked adapter | Call production adapter targeting stub endpoint |
| Spring context fails | Dependency/version mismatch or stub resolution failure | Inspect startup error and SCC version alignment |
| CI passes, local fails (or vice versa) | Local artifact differs from remote, dynamic version, or port collision | Pin immutable artifact, checksum, and port strategy |
| Stub response right, production provider wrong | Stub does not run provider implementation | Run generated provider verification separately |

### 17.1. Separating resolution errors from mismatches

Missing artifacts are dependency/repository errors. Resolved artifacts with non-matching requests are interaction/client/mapping errors. Accurate stubs alongside broken live providers are provider verification problems. Each category requires a different fix—never lump them all under "contract test failed" without root cause.

## 18. A more complete test class

Illustrative example combining annotation, port injection, and client adapter:

```java
@SpringBootTest
@AutoConfigureStubRunner(
    ids = "com.example:pricing-service:2.4.0:stubs:0",
    stubsMode = StubRunnerProperties.StubsMode.LOCAL
)
class CheckoutPricingContractTest {

    @StubRunnerPort("pricing-service")
    int pricingPort;

    @Test
    void mapsPricingResponseThroughClientAdapter() {
        RestClient restClient = RestClient.builder()
            .baseUrl("http://localhost:" + pricingPort)
            .build();

        // In a real application, instantiate or inject the same PricingHttpClient
        // used in production with the test base URL overridden.
        PricingHttpClient client = new PricingHttpClient(restClient);

        Quote quote = client.createQuote(
            new CreateQuoteRequest("SKU-42", 2)
        );

        assertThat(quote.amount()).isEqualByComparingTo("250000");
        assertThat(quote.currency()).isEqualTo("VND");
    }
}
```

To turn this skeleton into a runnable project test, add JUnit, AssertJ, Spring Boot test, and Stub Runner dependencies; real DTO/client classes; a contract/stub artifact matching the request; serializer/HTTP client configs; version/repository settings; and assertions for error cases. Never copy the sample class verbatim without adapting packages, constructors, and dependencies.

## 19. Comparing Stub Runner with Pact mock server

| Aspect | SCC Stub Runner | Pact consumer mock server |
|---|---|---|
| Interaction source | Stub mappings generated from SCC contracts | Pact interactions defined by consumer tests |
| Startup mechanism | Resolves stub artifact and launches stub server | Pact test framework launches mock server |
| Versioning | Maven artifact coordinates/classifier | Pact content and consumer application version |
| Use in Spring tests | `@AutoConfigureStubRunner` | Pact JVM consumer test annotations/extensions |
| Provider evidence | SCC generated provider tests run separately | Provider verifier runs separately |
| Registry | Artifact repository | Pact Broker when used |
| Deployment matrix | Requires extra registry/gate if needed | Broker holds deployment/release records and compatibility queries |

Do not treat Stub Runner as if it were Pact Broker. Stub Runner lets consumer tests run against SCC stub artifacts; Pact Broker manages pact contents, verification results, and version/environment relationships in Pact workflows.

## 20. Integrating Stub Runner into CI/CD

A consumer CI job can:

1. Resolve an immutable stub version.
2. Boot the Spring test context with `@AutoConfigureStubRunner`.
3. Run consumer HTTP client tests.
4. Collect test reports and stub artifact coordinates/checksums.
5. Block merge/release if interaction tests fail.

A separate provider CI job must run generated provider tests against the real implementation and publish stubs after an appropriate gate. Consumer PASS with stubs never replaces provider verification.

Illustrative Maven command:

```bash
mvn -B -ntp -pl checkout-service test
```

This command only executes the right suite when Surefire/test profiles are configured and dependency artifacts resolve. For remote stubs, CI needs credentials; for local stubs, the job must ensure artifacts were built/installed in the same workspace or a valid cache.

### 20.1. Keeping artifacts immutable

Never use mutable versions for release gates. Record consumer build/version and Git commit; stub groupId/artifactId/version/classifier; checksum; Stub Runner mode/repository; test reports and test count; and the provider contract revision that generated the stub. This provides exact traceability of which stub each consumer build tested against.

## 21. Hands-on exercise: checkout using the pricing stub

A team owns `checkout-service` and `pricing-service`. The provider published stub artifact version `2.4.0`. Checkout has `PricingHttpClient` receiving its base URL via configuration properties.

### 21.1. Requirements

1. Add the Stub Runner dependency to test scope.
2. Use `@AutoConfigureStubRunner` to resolve `com.example:pricing-service:2.4.0:stubs`.
3. Select LOCAL for local development and REMOTE for CI when the repository is configured.
4. Retrieve the port via `@StubRunnerPort` or the mechanism supported by your SCC version.
5. Override `pricing.base-url` in the test context.
6. Call the production `PricingHttpClient`.
7. Assert status/body mapping across relevant interactions.
8. Add 404 and 409 tests.
9. Pin the version and record the artifact checksum.
10. Verify tests do not hit the real provider or use Mockito to replace the client adapter.

### 21.2. Expected outcome matrix

| Scenario | Request | Stub response | Consumer expectation |
|---|---|---|---|
| Quote created | SKU-42, quantity 2 | 201, amount 250000 VND | `Quote` deserialized properly |
| SKU missing | SKU-404 | 404, `SKU_NOT_FOUND` | Client translates error properly |
| SKU inactive | SKU-ARCHIVED | 409, `SKU_INACTIVE` | Checkout does not retry as transient error |
| Invalid quantity | quantity 0 | 400, `INVALID_QUANTITY` | Validation/error mapping works properly |

Stub responses must originate from the corresponding contract/stub artifact. If a test defines custom mappings outside the contract, classify it as another test double rather than SCC contract evidence.

## 22. Checklist before using `@AutoConfigureStubRunner`

- [ ] Stub Runner dependency added in test scope.
- [ ] Dependency version aligns with Spring Boot/Spring Cloud Contract.
- [ ] Provider generated and published the stub artifact.
- [ ] GroupId, artifactId, version, and classifier match the actual artifact.
- [ ] Port avoids conflicts or uses SCC-supported dynamic allocation.
- [ ] `@StubRunnerPort` references the right artifactId/identifier.
- [ ] `stubsMode` matches CLASSPATH, LOCAL, or REMOTE source.
- [ ] Remote repository root and credentials are securely configured.
- [ ] Release tests use immutable stub versions, not latest/mutable snapshots.
- [ ] Spring client base URL overrides point to the stub server.
- [ ] Tests invoke the real production client adapter, not a mock of the adapter under test.
- [ ] Request method/path/query/headers/body match contract mappings.
- [ ] Response status/body/headers and error mappings are properly asserted.
- [ ] Multiple providers have distinct coordinates and ports.
- [ ] Test context/lifecycle does not close stub servers prematurely or leak state.
- [ ] Stub Runner success is never used to claim provider implementation PASSED.
- [ ] Provider generated tests execute in the provider pipeline.
- [ ] CI records consumer version, stub coordinates, checksum, and test reports.
- [ ] Artifact resolution failures are distinguished from request mismatches.
- [ ] Stub Runner operates solely inside test contexts, never production runtime.

**Conclusion:** `@AutoConfigureStubRunner` lets Spring test contexts automatically resolve stub artifacts, load mappings, and start stub servers so consumers can test HTTP clients across communication boundaries. Proper setup begins with accurate coordinates and classifiers, selecting the right CLASSPATH/LOCAL/REMOTE source, reliably retrieving ports, and pointing production adapters to stub endpoints. When versions are pinned and test reports retain provenance, consumer-side results become reproducible. Even so, Stub Runner only simulates the provider via mappings; provider implementations must still be verified independently using SCC generated provider tests or Pact provider verification.
