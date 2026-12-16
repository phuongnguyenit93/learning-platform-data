# Packaging Contracts and WireMock Mappings into a Stubs JAR

In **Spring Cloud Contract (SCC)**, a provider can define HTTP contracts using Groovy DSL or YAML, run **generated provider tests** to verify the implementation, and then generate **WireMock stub mappings** from those same contracts. Once those mappings are packaged into a Maven artifact with the `stubs` classifier, a consumer can download the artifact using **Spring Cloud Contract Stub Runner** to test its HTTP client without calling a running provider.

The focus of this lesson goes beyond simply building a JAR file. A **trustworthy stubs JAR** must preserve the link between contract source, generated WireMock mappings, accompanying body fixtures, Maven coordinates, provider application version, and verification results. If a consumer uses a stale stub or a JAR containing mappings different from the reviewed source, contract tests may turn green without protecting the real integration.

This lesson belongs to the **Stub Runner** chapter in the practical Java/Spring contract testing track using **Pact, Pact Broker, and Spring Cloud Contract**. It walks through the workflow from contract DSL to generated mappings, JAR classifier structure, archive inspection, Maven repository publishing, loading and running stubs in consumer tests, version management, and CI/CD troubleshooting.

After this lesson, you should be able to explain and perform:

- Distinguishing **contract DSL**, **WireMock mapping**, **response-body fixture**, and **stubs JAR**.
- Configuring the Spring Cloud Contract Maven plugin to generate provider tests and stub mappings from the same contracts.
- Understanding how Maven attaches `stubs` as a **classifier** rather than renaming the provider artifact.
- Inspecting archive contents and metadata paths before publishing.
- Using Stub Runner to run stubs from the classpath, Maven local repository, or a remote repository.
- Writing consumer tests with real WebClient/RestClient/Feign clients, rather than only invoking WireMock manually.
- Designing pipelines that keep stubs immutably versioned, secure, and traceable.

---

## 1. Why package into a stubs JAR?

Suppose `checkout-service` calls `order-service` over HTTP. Checkout needs to verify:

~~~http
GET /v1/orders/ORD-42
Accept: application/json
~~~

and expects:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
~~~

~~~json
{
  "orderId": "ORD-42",
  "status": "PAID",
  "totalCents": 125000
}
~~~

If every consumer test run had to start the full provider along with its database and message broker, each execution would depend on environment setup, startup time, and data seeding. Stub Runner gives the consumer a **simulated HTTP server** whose behavior is generated from provider-managed contracts.

Conceptual flow:

~~~mermaid
flowchart TD
  C["Contract source<br/>Groovy / YAML"] --> P["SCC Maven / Gradle plugin"]
  P --> T["Generated provider tests"]
  P --> W["WireMock mappings + body files"]
  T --> V{"Provider verification"}
  V -->|"Pass"| A["Package + publish"]
  W --> A
  A --> J["Maven stubs JAR<br/>classifier: stubs"]
  J --> R["Spring Cloud Contract Stub Runner"]
  R --> S["WireMock HTTP stub server"]
  S --> U["Consumer production client tests"]
~~~

The two test layers do not replace each other:

1. **Provider generated tests** prove that the tested implementation returns responses conforming to the contract.
2. **Consumer tests with Stub Runner** prove that the consumer HTTP client and business logic handle sample requests and responses properly.

A stub JAR does not by itself prove the real provider passed. It is an **artifact of expectations**, and must be accompanied by provider verification results with clear provenance.

## 2. Distinguishing artifact types in the workflow

| Component | Example | Role |
|---|---|---|
| Contract source | `get-paid-order.groovy` | Defines request/response using SCC DSL |
| Generated provider test | Java test class under build output | Verifies the provider implementation |
| WireMock mapping | JSON with `request` and `response` | Instructs WireMock what response to return for matching requests |
| Body fixture | `response.json`, `invoice.pdf` | Payload data used by a contract or mapping |
| Provider application JAR | `order-service-1.8.4.jar` | Deployable application |
| Stubs JAR | `order-service-1.8.4-stubs.jar` | Independently consumable stubs |
| Maven metadata | groupId, artifactId, version, classifier | Identifies and resolves artifacts |
| Stub Runner | Test dependency/runner | Resolves artifacts, runs WireMock, and exposes port |
| Pact JSON | Consumer-generated Pact contract | **Not** an SCC stubs JAR |

**A WireMock mapping is not the contract DSL.** The contract is the behavioral source capable of generating both tests and stubs; a mapping is the WireMock configuration emitted by the converter. Never edit generated mappings as if they were the official contract source, unless a dedicated workflow is explicitly designed for handwritten mappings.

## 3. Maven coordinates: understanding the `stubs` classifier

A provider has Maven coordinates:

~~~text
groupId:    com.acme.platform
artifactId: order-service
version:    1.8.4
packaging:  jar
~~~

The primary artifact is normally identified by:

~~~text
com.acme.platform:order-service:1.8.4
~~~

The stubs artifact shares the same groupId/artifactId/version but adds a **classifier**:

~~~text
com.acme.platform:order-service:1.8.4:stubs
~~~

In the repository, the files may be named:

~~~text
order-service-1.8.4.jar
order-service-1.8.4-stubs.jar
~~~

`stubs` is not a separate version, nor does it require a different artifactId like `order-service-stubs`. It is a **classifier** of an *attached artifact* in the standard Maven model.

### 3.1. Why is an explicit version still necessary?

Consumer C42 using `order-service:1.8.4:stubs` sees the behavior packaged in that version. If the provider later changes mappings and overwrites `1.8.4-stubs.jar`, consumer builds are no longer reproducible.

Therefore:

- Release versions must be immutable in the repository.
- When using SNAPSHOTs in development, understand snapshot metadata and retention policies; never treat a mutable `1.8.4-SNAPSHOT` as release evidence.
- Pin stub versions in CI/release tests when reproducibility is required.
- Record the source commit and checksum/digest of the tested artifact.
- Publish the provider application and stubs from the **same build/contract revision**.

## 4. How should contract sources be organized?

A Spring Boot provider module using Maven can be organized as:

~~~text
order-service/
├── pom.xml
└── src/
    ├── main/java/com/acme/orders/
    │   ├── OrderServiceApplication.java
    │   └── api/OrderController.java
    └── test/
        ├── java/com/acme/orders/contract/
        │   ├── BaseContractTest.java
        │   └── OrderFixture.java
        └── resources/
            └── contracts/
                └── orders/
                    ├── get-paid-order.groovy
                    ├── get-missing-order.groovy
                    ├── create-order.groovy
                    └── bodies/
                        ├── order-request.json
                        └── order-response.json
~~~

Here the contract DSL lives in version-controlled source. Provider tests and mappings are **generated in build output**; consumers do not need to read the source tree once a valid stubs JAR exists.

### 4.1. Minimal contract for GET order

~~~groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    description 'Read a paid order'

    request {
        method GET()
        url '/v1/orders/ORD-42'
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
            orderId: 'ORD-42',
            status: 'PAID',
            totalCents: 125000
        )
    }
}
~~~

A contract contains:

- **Request matcher**: GET, path, and headers the consumer must send.
- **Response**: status 200, Content-Type, and JSON payload.
- **Sample data**: a valid synthetic order, never copied from production.

When the plugin converts the contract, the provider test and WireMock mapping must reflect the exact same interaction. Do not write a mapping returning 200 while the contract requires 404 and package both as if they were one contract.

## 5. What does a generated WireMock mapping look like?

An illustrative mapping for the GET contract above:

~~~json
{
  "request": {
    "method": "GET",
    "urlPath": "/v1/orders/ORD-42",
    "headers": {
      "Accept": {
        "equalTo": "application/json"
      }
    }
  },
  "response": {
    "status": 200,
    "headers": {
      "Content-Type": "application/json"
    },
    "jsonBody": {
      "orderId": "ORD-42",
      "status": "PAID",
      "totalCents": 125000
    }
  }
}
~~~

This is an **illustrative WireMock mapping for learning**, not guaranteed byte-for-byte output of every SCC release. Converters may use `body` instead of `jsonBody`, add `bodyPatterns`, `priority`, or WireMock metadata, and order keys differently.

Key parts:

| Mapping field | Meaning |
|---|---|
| `request.method` | HTTP method to match |
| `request.url` / `urlPath` / `urlPattern` | How the URL is matched |
| `request.headers` | Header conditions required by the contract |
| `request.bodyPatterns` | Matching rules for the request body |
| `response.status` | HTTP status WireMock returns |
| `response.headers` | Headers of the stub response |
| `response.body` or `jsonBody` | Inline response content |
| `response.bodyFileName` | Reference to a response file inside the WireMock files root |
| `priority` | Precedence when multiple stubs may match |

**WireMock uses mappings to select responses**, with no real Java controller involved. Therefore, a passing consumer test with Stub Runner does not by itself prove the production `OrderController` works.

## 6. Generating mappings from contracts instead of editing by hand

The Spring Cloud Contract plugin typically provides corresponding steps or goals:

- **Convert contract**: reads Groovy/YAML DSL and normalizes the contract representation.
- **Generate provider tests**: creates Java tests with assertions.
- **Generate stubs**: creates WireMock mappings.
- **Package stubs artifact**: attaches the output to a JAR with classifier `stubs` via lifecycle/plugin integration.

Exact goal names, phases, and lifecycle bindings depend on the **Spring Cloud Contract Maven/Gradle plugin** version. Never assume every version binds goals identically or requires calling every goal manually.

Example commands to illustrate real-world project usage:

~~~bash
./mvnw -B clean verify
./mvnw -B clean package
~~~

The `verify` command may already include `package` and plugin-bound goals. There is no need to run two commands back-to-back in CI only to package twice. Inspect the log of a single build to verify contracts were discovered, mappings generated, and the stubs JAR attached.

### 6.1. Do not treat "BUILD SUCCESS" as sufficient

After a build, confirm that:

1. The plugin found the expected number of contracts.
2. Generated provider tests were created.
3. Generated tests compiled and **actually ran**, not reporting `Tests run: 0`.
4. WireMock mappings were generated.
5. The stubs JAR exists under the expected classifier.
6. The artifact contains the required mappings and resources.
7. No contracts were skipped due to a wrong directory or profile.

If zero contracts ran yet the pipeline reports success, an empty JAR has no value as compatibility evidence.

## 7. Configuring the Spring Cloud Contract Maven plugin

Illustrative provider configuration:

~~~xml
<properties>
    <spring-cloud-contract.version>4.x.y</spring-cloud-contract.version>
</properties>

<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.springframework.cloud</groupId>
        <artifactId>spring-cloud-starter-contract-verifier</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>

<build>
    <plugins>
        <plugin>
            <groupId>org.springframework.cloud</groupId>
            <artifactId>spring-cloud-contract-maven-plugin</artifactId>
            <version>${spring-cloud-contract.version}</version>
            <extensions>true</extensions>
            <configuration>
                <contractsDirectory>
                    ${project.basedir}/src/test/resources/contracts
                </contractsDirectory>
                <baseClassForTests>
                    com.acme.orders.contract.BaseContractTest
                </baseClassForTests>
                <testFramework>JUNIT5</testFramework>
                <testMode>MOCKMVC</testMode>
            </configuration>
        </plugin>
    </plugins>
</build>
~~~

`4.x.y` here is a version-line placeholder, **not a literal usable version**. Choose the Spring Cloud Contract version matching the provider's Spring Boot/Java release train. A BOM managing dependencies does not automatically pin the Maven plugin version; declare or manage the plugin version intentionally.

**`extensions=true`** enables the plugin's lifecycle integration. If a project also declares explicit goals/executions, verify them to avoid duplicate convert/generate steps or packaging stale output.

### 7.1. Why does `baseClassForTests` matter to the stubs JAR?

The base class is not needed by Stub Runner to serve HTTP. It is needed for **provider verification**. However, both steps share the **same contract source**, so if generated tests do not run properly, a stubs JAR may exist without proof that the provider returns the right responses.

A Spring MVC base class might register `RestAssuredMockMvc` and prepare test data. It is not packaged as a client library for consumers. Consumers only need the stub artifact and their own client code.

## 8. Internal structure of a stubs JAR

In the common Spring Cloud Contract stub artifact model, the JAR holds resources under a metadata path based on **groupId/artifactId/version**:

~~~text
order-service-1.8.4-stubs.jar
└── META-INF/
    └── com.acme.platform/
        └── order-service/
            └── 1.8.4/
                ├── contracts/
                │   └── orders/
                │       ├── get-paid-order.groovy
                │       └── get-missing-order.groovy
                └── mappings/
                    └── orders/
                        ├── get-paid-order.json
                        └── get-missing-order.json
~~~

This is an **illustrative convention diagram**, not a guarantee of identical file/subdirectory names across all releases. Some builds also include body files or auxiliary resources; mappings may be organized differently depending on the converter.

Key points:

- `contracts/` stores original contracts or related resources per plugin packaging.
- `mappings/` stores generated WireMock configurations.
- The path under `META-INF` carries group/module/version info so Stub Runner can locate the artifact.
- The JAR is not an executable Spring Boot application; it is a **resource artifact**.
- You cannot assume an arbitrary `order-service-1.8.4-stubs.jar` has the right layout just because its filename has the classifier.

### 8.1. WireMock standalone layout differs from SCC JAR layout

A WireMock standalone project typically uses:

~~~text
wiremock/
├── mappings/
│   └── get-paid-order.json
└── __files/
    └── order-response.json
~~~

Whereas an SCC-generated stubs JAR follows its own metadata convention under `META-INF/...`. **Do not take the raw JAR and run WireMock standalone assuming a default root `mappings/__files` layout.** Stub Runner knows how to discover and load mappings from the artifact layout; if you want to run WireMock standalone, prepare the proper files root path.

### 8.2. Body files and `bodyFileName`

A WireMock mapping can declare:

~~~json
{
  "request": {
    "method": "GET",
    "urlPath": "/v1/orders/ORD-42"
  },
  "response": {
    "status": 200,
    "headers": {
      "Content-Type": "application/json"
    },
    "bodyFileName": "orders/paid-order.json"
  }
}
~~~

When using `bodyFileName`, WireMock needs to read the file at the server's configured files root. In an SCC artifact, inspect how the plugin version packages resources and how Stub Runner resolves that file. Never check only that the mapping JSON is present while ignoring referenced response files.

If the converter inlines the response body, `bodyFileName` or `__files` may **not exist**. Actual archive structure must be verified against plugin output.

## 9. Inspecting the archive before publishing

A sensible release step is verifying that the stubs JAR has the right classifier and contains mappings. Example command for practitioners:

~~~bash
jar tf target/order-service-1.8.4-stubs.jar
~~~

When reading the entry list, look for:

~~~text
META-INF/com.acme.platform/order-service/1.8.4/
META-INF/com.acme.platform/order-service/1.8.4/contracts/
META-INF/com.acme.platform/order-service/1.8.4/mappings/
~~~

Use the paths above as a mental model only; **actual entry names are determined by the artifact/build**. During a release check, verify:

- The JAR is not empty.
- Mappings exist for critical interactions.
- Body files referenced by mappings exist, if external response files are used.
- Mappings specify the expected request method/path/status.
- No production data, tokens, or secrets are present.
- Version in metadata/filename matches Maven coordinates.
- The archive was produced from the commit/build that provider tests just verified.

### 9.1. Inspect mapping contents, not just filenames

A file named `get-paid-order.json` may exist yet still specify the wrong URL or status. Check the request/response sections of critical mappings and compare them with the contract source.

If the mapping expects `GET /v1/orders/ORD-42` while the consumer client sends `GET /orders/ORD-42`, Stub Runner may return an unmatched-request 404. Changing ports or republishing the exact same JAR will not fix that error.

### 9.2. Do not manually inspect every archive in large releases

Once the pipeline is stable, add **automated artifact assertions**: count mappings, validate JSON syntax, check references/body files, and run Stub Runner in a consumer smoke test. In this lesson, commands are examples only; there is no need to run a build just to write documentation.

## 10. Sample JSON/XML/binary files accompanying mappings

A contract can reference body files:

~~~groovy
Contract.make {
    request {
        method 'POST'
        url '/v1/orders'
        headers {
            contentType(applicationJson())
        }
        bodyFromFile('create-order-request.json')
    }

    response {
        status CREATED()
        headers {
            contentType(applicationJson())
        }
        bodyFromFile('create-order-response.json')
    }
}
~~~

Understand three kinds of resources:

1. **Contract DSL** references sample files in the contract source.
2. **Converter** reads those files to generate tests and WireMock mappings.
3. **Stub artifact** must contain whichever resources the generated mappings actually depend on.

Not every original sample file must be read directly by Stub Runner at runtime: the converter may inline the response body into the mapping. However, if the mapping uses `bodyFileName`, the file must be present in a layout Stub Runner/WireMock can resolve.

### 10.1. Binary responses

Example contract returning a PDF:

~~~groovy
Contract.make {
    request {
        method GET()
        url '/v1/invoices/INV-42/document'
    }
    response {
        status OK()
        headers {
            contentType('application/pdf')
        }
        bodyFromFileAsBytes('invoice-test.pdf')
    }
}
~~~

This is a byte payload, not JSON. When packaging the stub:

- Preserve binary content and byte encoding.
- Check Content-Type.
- Do not open/edit the PDF in a text editor and alter bytes.
- If the stub mapping references a byte file, the package must include the file at the proper files root.
- Use synthetic documents, never copy real customer invoices.

If a PDF contains dynamic timestamps or metadata, exact-matching every byte is not always appropriate across contracts; clearly define whether the consumer needs to verify file signatures, document type, or specific content.

## 11. How do contract DSL and matching rules affect WireMock?

In a contract, a request body may contain dynamic IDs or numeric fields. Copying a static payload into an exact request matcher may cause the stub to reject valid requests from the client.

Example JSON request:

~~~json
{
  "customerId": "CUS-TEST-91",
  "quantity": 2
}
~~~

A matching policy might require:

- `customerId` is a string matching an appropriate pattern.
- `quantity` is a JSON number/integer, not `"2"`.
- Method and path match exactly.
- `Content-Type` header is compatible.
- Fields actually sent by the consumer match at the right JSON paths.

In SCC Groovy DSL, matching rules can use `bodyMatchers` with `jsonPath` as supported by the version:

~~~groovy
request {
    method 'POST'
    url '/v1/orders'
    headers {
        contentType(applicationJson())
    }
    body(
        customerId: 'CUS-TEST-91',
        quantity: 2
    )
    bodyMatchers {
        jsonPath('$.customerId', byRegex('CUS-[A-Z0-9-]+'))
        jsonPath('$.quantity', byType())
    }
}
~~~

This is an **illustrative DSL example**; verify against the Spring Cloud Contract release your project uses. The converter translates matching rules into WireMock conditions; generated provider tests also apply consumer/producer-directed assertions as specified by the DSL.

### 11.1. Exact matching vs. flexible matching

| Request/response part | Typically appropriate matching | Why |
|---|---|---|
| GET/POST method | Exact | Client must send the right method |
| Resource path | Exact or controlled path regex | IDs may be dynamic |
| Error code `ORDER_NOT_FOUND` | Exact | Consumer branches business logic on it |
| Timestamp | Format/type | Value changes on every request |
| Quantity | Number/integer | Client relies on numeric type |
| Authorization token | Presence/test value format | Never use production tokens |
| Correlation ID | Regex/type | Do not lock to a sample ID |
| Unused infrastructure headers | Unconstrained | Avoid brittle tests |

If a matcher is too loose, Stub Runner may accept invalid requests and return a "nice" response even while the consumer client is broken. If too strict, a client sending another valid ID will receive a WireMock 404. Matchers should reflect **real integration requirements**, not simply turn tests green.

## 12. WireMock does not execute all provider logic

Stub mappings primarily simulate **a defined set of requests and responses**. They do not replace:

- Complex business validation outside the contract.
- Database transactions/migrations.
- Real provider authentication or authorization.
- Distributed caching, retries, and circuit breakers.
- Kafka/RabbitMQ delivery semantics.
- Multi-step stateful workflows unless specifically designed.
- Production performance, availability, or security.

Therefore:

- Stub Runner tests HTTP clients, serialization/deserialization, and error handling well.
- Provider generated tests must exercise the real implementation at the chosen boundary.
- Integration/end-to-end tests are still required for behavior beyond the contract.
- If mappings need stateful behavior, use an explicit workflow/stub extension; do not expect a static JSON mapping to manage order state by itself.

## 13. Preparing provider states and fixtures before release

The GET `/v1/orders/ORD-42` contract assumes an order in status PAID. The stub returns the PAID response from the mapping, but the provider test needs **real data in the test database** so the endpoint can return PAID.

Example fixture:

~~~java
@BeforeEach
void setupPaidOrder() {
    testOrderRepository.deleteById("ORD-42");
    testOrderRepository.save(
        new OrderEntity("ORD-42", "PAID", 125000L)
    );
}
~~~

This is only an example; delete/insert operations must only touch an **isolated test database**, never production. Ensure the fixture is committed and visible to request threads if provider tests run against a real HTTP server.

Keep in mind:

- **Stub mappings do not run state handlers** to return static responses.
- **Provider tests need fixtures** so the implementation produces the right responses.
- Pact `@State` provider callbacks do not automatically apply to Spring Cloud Contract generated tests.
- Never depend on data in a shared staging environment as a test precondition.
- If a contract only passes with a mocked repository while the production mapper outputs different data, reconsider the test boundary.

A stubs JAR is only trustworthy when contract source, generated provider tests, and fixtures align.

## 14. Publishing the stubs JAR to a Maven repository

Once built, the artifact must be published to a Maven repository accessible by consumer CI. Typically:

- `mvn install` places the artifact into the build environment's local Maven repository.
- `mvn deploy` publishes attached artifacts alongside the primary artifact per Maven deploy/repository configuration.
- CI release pipelines may use an internal repository manager such as Nexus or Artifactory.
- Consumers can resolve artifacts via a repository root configured in Stub Runner.

Reference commands:

~~~bash
./mvnw -B clean verify
./mvnw -B deploy
~~~

These commands demonstrate usage and **do not need to be run sequentially** if the pipeline already configures the lifecycle properly; in practice, organize build/test/package/publish in one consistent run. Make sure the plugin attaches the stubs artifact **before deploy**.

### 14.1. Source commit → artifact → repository

A publication record should include:

~~~text
provider:        order-service
groupId:         com.acme.platform
artifactId:      order-service
version:         1.8.4
classifier:      stubs
contractSource:  git-commit-abc123...
providerBuild:   ci-build-1842
stubChecksum:    sha256:<recorded-digest>
verification:    generated-provider-tests=PASS
repository:      internal Maven repository
~~~

Do not confuse Pact Broker participant versions with Maven coordinates. SCC stub artifacts are published via Maven repositories; Pact Broker stores Pact data and verification results in a different workflow.

### 14.2. Never put production credentials in the POM

Maven repository credentials belong in `settings.xml`/CI secrets, never committed as passwords in `pom.xml`. Consumers need read access to artifacts; provider release jobs need write access scoped to minimum permissions.

If artifacts contain request authorization headers, use **dummy tokens or matchers**, never production tokens inside contracts or mappings. Stubs JARs are distributed across teams and must be treated as inspectable artifacts.

## 15. Where does Stub Runner fetch the stubs JAR?

Spring Cloud Contract Stub Runner supports different ways to locate stubs depending on version and configuration. Common modes include:

| Mode | Meaning | Situation |
|---|---|---|
| `CLASSPATH` | Uses stubs already on the test classpath | Consumer test declares a direct dependency on the stubs JAR |
| `LOCAL` | Resolves from local Maven repository | Developer already installed the artifact locally |
| `REMOTE` | Resolves from a configured remote Maven repository | CI uses published artifacts |

Check the exact `StubsMode`/property names in your Stub Runner version. Do not assume `REMOTE` automatically knows the repository URL or credentials; configure the repository root and security accordingly.

### 15.1. Stub Runner ID coordinates

Illustrative ID:

~~~text
com.acme.platform:order-service:1.8.4:stubs:8091
~~~

This string typically represents:

~~~text
groupId:artifactId:version:classifier:port
~~~

Trailing parts may be omitted or set to dynamic port allocation depending on release syntax. Check the docs for your **actual Stub Runner version**.

**Version `1.8.4` identifies the stub artifact**, whereas `8091` is the port WireMock listens on during the test; never put the port into Maven artifact coordinates.

## 16. Consumer test with Stub Runner in REMOTE mode

A consumer `checkout-service` wants to download stubs from an internal Maven repository:

~~~xml
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-starter-contract-stub-runner</artifactId>
    <scope>test</scope>
</dependency>
~~~

Spring Boot/JUnit 5 example:

~~~java
@SpringBootTest(
    properties = {
        "orders.base-url=http://localhost:8091"
    }
)
@AutoConfigureStubRunner(
    ids = "com.acme.platform:order-service:1.8.4:stubs:8091",
    stubsMode = StubRunnerProperties.StubsMode.REMOTE
)
class CheckoutOrderClientTest {

    @Autowired
    private OrderClient orderClient;

    @Test
    void readsPaidOrderFromStub() {
        OrderView order = orderClient.getOrder("ORD-42");
        assertThat(order.status()).isEqualTo("PAID");
        assertThat(order.totalCents()).isEqualTo(125000L);
    }
}
~~~

This snippet assumes `OrderClient#getOrder` returns `OrderView` synchronously and the client reads `orders.base-url`. If the project uses reactive WebClient, the test needs `StepVerifier` or an appropriate waiting mechanism. Annotation imports and syntax may vary by release.

**Required for REMOTE:** configure the repository root and credentials via Stub Runner properties/CI secrets for your version; never hardcode internal endpoints or tokens. Fixed port `8091` keeps examples readable, but **is unsuitable when multiple test suites run in parallel on the same runner**; prefer dynamic ports and inject the resolved URL whenever production/test code permits.

### 16.1. Consumer tests must use the real client

Stub Runner starts WireMock, but does not call your application. Consumer tests should invoke the production `OrderClient`, verifying:

- Method/path/headers actually sent by the client.
- Jackson/`ObjectMapper` or codec JSON deserialization.
- Business behavior on receiving a PAID response.
- Exception/status mapping for 404/409/422.
- Retry/timeout behavior if tested separately.

If a test crafts manual HTTP requests bypassing the application's client, it misses real filters, serialization, and error mapping.

## 17. CLASSPATH and LOCAL for developers/short tests

### 17.1. CLASSPATH

When the stubs JAR is already on the test classpath, use CLASSPATH mode:

~~~java
@AutoConfigureStubRunner(
    ids = "com.acme.platform:order-service:1.8.4:stubs:8091",
    stubsMode = StubRunnerProperties.StubsMode.CLASSPATH
)
~~~

For the JAR to be on the classpath, the consumer build needs an appropriate test dependency with classifier `stubs` and type `jar` (or equivalent). Maven example:

~~~xml
<dependency>
    <groupId>com.acme.platform</groupId>
    <artifactId>order-service</artifactId>
    <version>1.8.4</version>
    <classifier>stubs</classifier>
    <type>jar</type>
    <scope>test</scope>
</dependency>
~~~

How the resolver detects metadata on the classpath depends on the Stub Runner version. When troubleshooting stub-not-found errors, verify the JAR is actually present and has the proper `META-INF/.../mappings` layout rather than only checking the POM dependency declaration.

### 17.2. LOCAL

With LOCAL mode, consumers can use a stubs artifact installed into the local repository via `mvn install`:

~~~java
@AutoConfigureStubRunner(
    ids = "com.acme.platform:order-service:1.8.4:stubs:8091",
    stubsMode = StubRunnerProperties.StubsMode.LOCAL
)
~~~

A local install is useful when developing provider and consumer in parallel. However, CI must avoid accidentally picking up stale JARs from local caches, especially with mutable versions.

### 17.3. Comparison

| Criterion | CLASSPATH | LOCAL | REMOTE |
|---|---|---|---|
| Requires stubs Maven dependency on classpath | Yes | Not necessarily | Not necessarily |
| Typical source | Test dependencies | Local Maven repository | Repository manager |
| CI reproducibility | Good if dependency pinned | Depends on cache/install | Good if artifact immutable and repo stable |
| Remote repo credentials | No once resolved | Usually no | May be required |
| Primary risk | Wrong dependency/classifier/layout | Stale local JAR | Auth/network/repository metadata |

Do not confuse **classpath mode** with "reading the contracts source directory." Stub Runner requires mappings/resources inside an artifact or supported layout; it does not regenerate provider tests from Groovy DSL every time the consumer runs.

## 18. Dynamic ports and avoiding CI conflicts

Examples use fixed port 8091 to explain the API. In CI running parallel suites, two Stub Runner instances may try to bind the same port and fail.

Some versions support allocating dynamic ports through the ID/configuration and retrieving the URL via a stub-lookup API, conceptually:

~~~java
@Autowired
StubFinder stubFinder;

// Query the URL/port of the "order-service" stub
// then inject it into the test client.
~~~

Verify exact method/annotation names and ID format for your release. Configure consumer clients via dynamic properties rather than hardcoding `http://localhost:8091`.

Distinguish three versions/identities:

- **Stub artifact version:** `1.8.4` in Maven coordinates.
- **WireMock listening port:** `8091` or dynamic port.
- **Consumer application version:** commit/build of `checkout-service` running the test.

These three pieces of information serve three different purposes. The WireMock port is not part of the published artifact, and changing ports does not create a new stub version.

## 19. Multiple providers and multiple stubs JARs

A consumer may call `order-service`, `inventory-service`, and `payment-service`. Consumer tests may require multiple stub artifacts:

~~~text
com.acme.platform:order-service:1.8.4:stubs
com.acme.platform:inventory-service:2.1.0:stubs
com.acme.platform:payment-service:3.0.2:stubs
~~~

Do not randomly pick `latest` for all of them and call it a stable environment. Choose versions deliberately, record them in dependency locks/provenance, and verify which services are required dependencies for each test.

When two stub mappings share similar URLs on the same WireMock instance, understand how Stub Runner separates artifacts/ports and handles mapping priorities. Assign one server per provider or use a multi-mapping configuration per tool API to prevent unintended matches.

### 19.1. Stub IDs are not production HTTP hostnames

A consumer client may call a production URL like `https://orders.example.com`, whereas Stub Runner listens on localhost at a test port. Tests must **inject the base URL**, not modify production client code to hardcode localhost. That keeps business client logic genuine while treating the endpoint as an environment dependency.

## 20. When contracts change: keeping stubs and provider synchronized

Suppose `get-paid-order.groovy` is extended with a `currency` field:

**Before:**

~~~json
{
  "orderId": "ORD-42",
  "status": "PAID"
}
~~~

**After:**

~~~json
{
  "orderId": "ORD-42",
  "status": "PAID",
  "currency": "VND"
}
~~~

A sound workflow:

1. Update the contract source.
2. Update provider implementation/fixtures if needed.
3. Regenerate provider tests and WireMock mappings.
4. Run generated provider tests; verify status/headers/body.
5. Package the stubs JAR from the newly generated mappings.
6. Publish a new artifact version without overwriting old releases.
7. Consumer deliberately bumps the dependency or stub selection.
8. Consumer runs client tests against the new stub version.
9. CI records provenance for both provider and consumer versions.

**Editing `response.json`/mappings directly inside a stubs JAR without updating the contract source breaks the single source of truth.** Consumers might test data that provider tests have never checked.

### 20.1. Breaking changes and deployment order

If the provider removes the `status` field that a consumer uses, a new stub version can break consumer tests. That is a signal to evaluate the contract change, not a bug to hide by making the client test return a fake field.

Expand-and-contract can be used:

- Provider supports both old and new shapes during the transition period.
- Consumer tests against a stub representing the new interface.
- Provider verification passes for the new contract.
- Consumer deploys after the provider supports it.
- Old behavior is removed once no consumers need it.

Spring Cloud Contract stubs JARs support **versioned test artifacts**; they do not automatically compute a Pact Broker Matrix or return `can-i-deploy` results for Pact participants.

## 21. How does the Pact Broker workflow differ from stubs JARs?

Both Pact and Spring Cloud Contract belong to contract testing, but they manage artifacts differently.

| Aspect | Spring Cloud Contract + Stub Runner | Pact JVM + Pact Broker |
|---|---|---|
| Contract source | Groovy/YAML DSL or contract dependency | Consumer tests generate Pact artifacts |
| Provider test | Generated tests created by SCC plugin | Pact provider verifier reads Pact |
| Consumer test double | Stub Runner loads WireMock mappings | Pact mock server from consumer interactions |
| Published artifact | Stubs JAR with Maven classifier `stubs` | Pact JSON and verification results in Broker |
| Versioning | Maven artifact version + contract source revision | Participant version, branch, pact content version |
| Storage | Maven repository | Pact Broker |
| Deploy compatibility gate | Requires appropriate governance/CI | Pact Broker `can-i-deploy` based on Matrix |

Never publish a stubs JAR to Pact Broker expecting the Broker to understand WireMock mappings. Never use Pact `@State` annotations expecting Spring Cloud Contract generated tests to invoke Pact state handlers automatically. If an organization uses both tools, keep **versions, reports, and governance separate** for each flow.

## 22. Designing CI/CD from contract to publish

A provider pipeline can be structured as follows:

~~~mermaid
flowchart TD
  A["Checkout provider commit"] --> B["Resolve pinned JDK/Maven/SCC"]
  B --> C["Convert contracts"]
  C --> D["Generate provider tests"]
  C --> E["Generate WireMock mappings"]
  D --> F["Run provider tests"]
  E --> G["Package stubs JAR"]
  F --> H{"Provider verification pass?"}
  G --> I["Inspect artifact contents + provenance"]
  H -->|"No"| J["Fail job + store reports"]
  H -->|"Yes"| I
  I --> K["Publish immutable provider + stubs artifacts"]
  K --> L["Consumer resolves stubs version"]
  L --> M["Stub Runner + real client test"]
~~~

In practice, unit tests, security checks, integration tests, image builds, and deploy gates may be added. The essential rule is **never publish mapping artifacts that have not passed provider contract verification when release policy requires verification**.

### 22.1. Recommended gates

- Source commit recorded.
- SCC/plugin/JDK/build tool versions pinned.
- Contract directory correct with expected contract count.
- Generated tests and mappings built from the same commit.
- Test count non-zero when the module has contracts.
- Provider tests pass against the real implementation.
- Stubs JAR classifier contains valid mappings and body resources.
- Maven coordinates/version immutable.
- Consumer tests use the specified artifact version.
- Pipeline retains test reports/mismatches and checksums on failure.
- Secrets never appear in JARs, logs, or POMs.

### 22.2. Retaining reports for debugging

When a consumer test receives a 404 from WireMock, you need to know:

~~~text
consumer-build: checkout-ci-2251
consumer-version: <consumer-commit>
provider-artifact: com.acme.platform:order-service:1.8.4:stubs
stub-artifact-checksum: sha256:<digest>
stub-mode: REMOTE
wiremock-port: <resolved-port>
request: GET /v1/orders/ORD-42
expected-mapping: orders/get-paid-order.json
result: UNMATCHED_REQUEST
~~~

From this you can determine whether the client sent the wrong URL/method/header, the mapping was missing from the JAR, or Stub Runner downloaded the wrong version. A single "connection refused" line is not enough to conclude the contract is wrong.

## 23. Common packaging issues

| Symptom | Possible cause | What to check |
|---|---|---|
| No `-stubs.jar` after build | Plugin didn't run, goal unbound, or classifier unattached | Maven plugin config and build log |
| JAR exists without mappings | Empty/wrong contract dir, convert/generate skipped | Contract discovery and archive entries |
| Mapping file right, WireMock returns 404 | Client method/path/header/body mismatch | Request journal and mapping conditions |
| Local test passes, CI fails | Stale local stub or different dependency version | Cache, classifier, checksum |
| Stub Runner fails to resolve artifact | Wrong group/artifact/version/classifier | Maven coordinates and repository root |
| REMOTE returns 401/403 | Missing Maven repository auth or permissions | CI secrets, Maven settings, repository policy |
| CLASSPATH doesn't find stubs | JAR missing from test classpath or wrong layout | Test dependencies and `META-INF` entries |
| Response body file missing | `bodyFileName` references unpackaged resource | Archive layout and WireMock files root |
| Invalid mapping JSON | Manually edited file or converter/output bug | JSON syntax and source contract |
| Consumer receives old body | Old stub version or overwritten release artifact | Version pin, Maven metadata, digest |
| POST request hits wrong stub | Overly broad body matcher, overlapping priority | WireMock request patterns/priority |
| Consumer port conflict | Fixed port already used by another suite | Dynamic ports and isolation |
| Wrong JSON field type | Wrong fixture/mapping or provider serializer | JSON token type and matcher |
| Provider verification fails, stub test passes | Stub simulates contract, implementation doesn't match | Generated provider test report |
| CI succeeds with zero tests | Plugin/test runner didn't execute tests | Surefire/Gradle test count |
| Stubs artifact contains secrets | Fixtures used real tokens/data | Synthetic data, redaction, review |
| One mapping works alone, multiple fail | Priority/overlap or ambiguous request matcher | Matching rules and WireMock journal |

### 23.1. Classifying errors by stage

1. **Contract discovery**: plugin cannot find Groovy/YAML files.
2. **Conversion**: invalid contract or body file.
3. **Generation**: generated tests/mappings fail to generate.
4. **Provider verification**: implementation does not match contract.
5. **Packaging**: JAR has wrong layout or missing mappings/files.
6. **Publication**: wrong classifier, version, or repository.
7. **Resolution**: Stub Runner fails to download the right artifact.
8. **Startup**: WireMock port or environment error.
9. **Matching**: consumer request does not match mapping.
10. **Consumer behavior**: client handles response improperly.

Never tweak JSON matchers to "fix" a repository credential error, or change Maven versions to "fix" a client sending the wrong path. Identifying the right layer saves substantial investigation time.

## 24. Design mistakes to avoid

### 24.1. Publishing stubs from contracts that haven't passed provider tests

If consumers can download the JAR and pass tests while the provider fails the contract, the stub becomes an **unverified promise**. Use provider generated tests as an appropriate release gate; store reports and source versions.

### 24.2. Using the wrong classifier

A dependency `com.acme.platform:order-service:1.8.4` normally downloads the **application JAR**, not the stubs JAR. To fetch stubs, declare classifier `stubs` or use the properly formatted Stub Runner ID.

### 24.3. Treating the WireMock server as the real provider

Stub Runner runs WireMock, not the Spring Boot provider application. It does not test JPA mappings, database migrations, security configuration, production controller implementation, or a real message broker.

### 24.4. Putting all internal communications into one giant JAR

Package stubs cleanly per provider/module/version. A monolithic JAR aggregating every provider makes independent versioning difficult, couples consumers to unrelated APIs, and complicates rollbacks.

### 24.5. Using `+` or `latest` in CI releases

Dynamic version selectors can be handy in development, but make tests non-reproducible. Pin the stub artifact version when validating a consumer release. If you want early testing against newer versions, run a separate job with transparent reporting and provenance.

### 24.6. Sharing mutable WireMock state across suites

If multiple tests reset mappings or mutate scenario state on the same server, tests become order-dependent. Each suite should have an independent WireMock instance/namespace or controlled resets. Static default ports increase race conditions under parallel CI.

### 24.7. Using production data in fixtures

Stub JARs may be downloaded by many teams and cached in artifacts. Never include tokens, PII, real payment references, or customer responses. Use synthetic IDs and appropriate matchers.

## 25. Hands-on exercises: order-service and checkout-service

### Exercise A — Creating the stubs JAR

Given Spring Boot provider `order-service` with endpoints `GET /v1/orders/{id}` and `POST /v1/orders`.

Requirements:

1. Create a Groovy/YAML contract for GET paid order.
2. Create a separate contract for GET missing order returning 404.
3. Configure the SCC Maven plugin and verifier test dependency.
4. Write `BaseContractTest` to prepare test database fixtures.
5. Generate provider tests and run them against the provider.
6. Generate WireMock mappings and package with classifier `stubs`.
7. Inspect the archive to verify at least the two corresponding mappings exist.
8. Record source commit, artifact version, and checksum.
9. Publish to the internal repository following release policy.

**Expected result:** stubs JAR is non-empty; 200 and 404 have expected request matchers, status/headers/body; provider tests pass.

### Exercise B — Using Stub Runner in the consumer

Given `checkout-service` with `OrderClient` using WebClient/RestClient.

Requirements:

1. Add the Stub Runner test dependency.
2. Configure the appropriate stubs mode.
3. Pin `com.acme.platform:order-service:1.8.4:stubs`.
4. Start the stub server via Stub Runner.
5. Inject the base URL into the **production `OrderClient`**.
6. Test happy path: PAID response deserializes properly.
7. Test error path: 404 maps to the appropriate application error.
8. Run consumer tests against the right artifact version without calling staging.

**Expected result:** the real client sends requests matched by WireMock and handles both success and error responses.

### Exercise C — Fixing a stub 404 error

Stub Runner starts successfully, but the consumer receives 404:

~~~text
Expected mapping:
  GET /v1/orders/ORD-42
  Accept: application/json

Actual consumer request:
  GET /orders/ORD-42
  Accept: application/json
~~~

Analyze:

- Was the artifact downloaded and does the mapping exist?
- Is the consumer request path missing the `/v1` prefix?
- Should the client base path or the contract be fixed to reflect the real API?
- Should a catch-all matcher be added just to make tests pass?

**Resolution:** if the public API is indeed `/v1/orders/...`, fix the client/config generating the wrong request. Do not loosen the mapping to match every URL; doing so hides a breaking change.

## 26. Checklist before merging or releasing a stubs JAR

### Contracts and generation

- [ ] Groovy/YAML contracts live in version-controlled source.
- [ ] Contract directory is discovered by the plugin.
- [ ] Request/response/status/headers accurately reflect consumer needs.
- [ ] JSON types, nulls, arrays/objects, and error codes are handled deliberately.
- [ ] Sample data is synthetic, containing no secrets/PII.
- [ ] Matching rules are neither too strict nor too loose.
- [ ] Generated provider tests compile and actually execute.
- [ ] Provider verification passes before release per policy.

### Packaging and artifact

- [ ] WireMock mappings are generated from the same contract revision.
- [ ] Stubs JAR uses the right groupId/artifactId/version/classifier `stubs`.
- [ ] Archive contains `META-INF` mappings and contracts per SCC version layout.
- [ ] Every `bodyFileName` response has its accompanying file if required.
- [ ] Provider application JAR is not confused with stubs JAR.
- [ ] Artifact version is immutable with checksum/provenance.
- [ ] Published to the right repository; secrets protected.

### Consumer and CI

- [ ] Appropriate Stub Runner mode CLASSPATH/LOCAL/REMOTE chosen.
- [ ] Consumer pins the right stub artifact version.
- [ ] Consumer tests call real WebClient/RestClient/Feign code.
- [ ] Base URL points to stub server, not staging/production.
- [ ] Fixed port conflicts avoided when running tests in parallel.
- [ ] Important success and error/status/header paths are tested.
- [ ] Consumer does not rely on mutable caches/stale local JARs.
- [ ] CI stores test reports, artifact identity, and mapping mismatches on failure.
- [ ] Passing stub tests are not treated as replacing provider verification or deploy gates.
- [ ] A process exists to bump stub versions when provider contracts change.

## 27. Official documentation to verify per version

- [Spring Cloud Contract — Stub Runner](https://docs.spring.io/spring-cloud-contract/reference/project-features-stubrunner.html)
- [Spring Cloud Contract — Producer side](https://docs.spring.io/spring-cloud-contract/reference/producer.html)
- [Spring Cloud Contract — Maven plugin](https://docs.spring.io/spring-cloud-contract/reference/project-features-maven.html)
- [Spring Cloud Contract — Contract DSL](https://docs.spring.io/spring-cloud-contract/reference/project-features-contract.html)
- [WireMock — Stubbing](https://wiremock.org/docs/stubbing/)
- [WireMock — Response templating and body files](https://wiremock.org/docs/response-templating/)
- [Apache Maven — Introduction to the Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html)
- [Pact Broker — Can I deploy?](https://docs.pact.io/pact_broker/can_i_deploy)

Examples and conventions must be cross-checked against your **pinned Spring Boot, Spring Cloud Contract, WireMock, JUnit, Maven/Gradle, and Stub Runner versions**. In particular: goal names, archive layouts, matcher DSL, repository root properties, and Stub Runner IDs may differ across release lines.

---

**Conclusion:** Packaging contracts and WireMock mappings into a **stubs JAR with classifier `stubs`** turns a managed set of HTTP interactions into a publishable test dependency resolvable by Maven coordinates. Yet the JAR is only trustworthy when contract source, generated provider tests, mapping/body resources, and artifact version all belong to **one traceable build**. Consumers use Stub Runner to start WireMock and test **real clients**; providers must still execute generated tests against the real implementation. By controlling `META-INF` layout, classifiers, repositories, matchers, sample data, versions, and CI gates, Java/Spring teams can catch integration defects early without depending on a live provider for every consumer test run.
