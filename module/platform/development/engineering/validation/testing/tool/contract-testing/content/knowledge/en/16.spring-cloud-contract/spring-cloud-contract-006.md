# Configuring the Spring Cloud Contract Maven Plugin

In a Java/Spring project using **Spring Cloud Contract (SCC)**, contracts can be written in Groovy DSL or YAML and stored alongside source code or in a separate contract repository. The provider needs to turn those contracts into **automated tests running against the real implementation**, while the consumer needs **stubs** to test its HTTP client without depending on a running provider. `spring-cloud-contract-maven-plugin` is the Maven component on the producer/provider side that integrates these steps into the build lifecycle.

Configuring the plugin is more than adding a dependency to `pom.xml`. Teams must specify where contracts live, which test base class initializes the application, which test framework is generated, which test mode matches Spring MVC/WebFlux, when tests are generated, and how stub artifacts are packaged. Those choices directly govern **which provider code is verified** and **which stubs consumers use**.

This lesson walks through configuring the plugin in Maven for Java/Spring systems, explaining each key property, organizing local contracts or contract dependencies, generating provider tests and stubs, and highlighting constraints to verify across Spring Boot, Spring Cloud Contract, and Maven versions. The goal is a clear chain of evidence: **versioned contract → generated test → provider build → stub artifact → consumer test → CI/CD**.

## 1. Where does the plugin fit in the Spring Cloud Contract workflow?

SCC supports a two-sided contract testing workflow:

- **Provider/producer** owns the API and contracts, runs generated tests to prove the implementation satisfies contracts, and can package stubs for consumers.
- **Consumer** uses stubs published by the provider to test its client and processing flows.
- **Maven plugin** runs on the provider side to read contracts, convert them, and generate tests/stubs per configuration.
- **Stub Runner** is the consumer-side component used to download or locate stub artifacts and start a stub server during tests.

Overall flow:

~~~mermaid
flowchart TD
  A["Contract DSL<br/>Groovy or YAML"] --> B["spring-cloud-contract-maven-plugin"]
  B --> C["Convert contract"]
  C --> D["Generate provider tests"]
  D --> E["Maven test / verify"]
  E --> F["Provider implementation verified"]
  C --> G["Generate stub mappings"]
  G --> H["Stub artifact"]
  H --> I["Maven repository"]
  I --> J["Consumer Stub Runner"]
  J --> K["Consumer test with real HTTP client"]
~~~

The plugin **does not automatically make an untested provider compatible**. Generated tests must genuinely execute and pass. Likewise, stubs generated from contracts do not prove the consumer called its client properly; consumers must run tests against stubs to verify requests and response handling.

### 1.1. Components to distinguish

| Component | Role | Where typically declared? |
|---|---|---|
| `spring-cloud-contract-maven-plugin` | Converts contracts, generates tests and stubs | `build/plugins` in provider POM |
| `spring-cloud-starter-contract-verifier` | Runtime/test support for generated provider tests | `dependencies`, test scope |
| Contract DSL | Describes request/response or message contracts | Contracts directory or separate artifact |
| Base test class | Starts Spring context, configures MockMvc/WebTestClient or test target | `src/test/java` |
| `spring-cloud-starter-contract-stub-runner` | Downloads and runs stubs in consumer tests | Consumer `dependencies`, test scope |
| Stub artifact | Simulated provider mappings generated from contracts | Maven repository or classpath |
| Maven Surefire/Failsafe | Executes tests per Maven configuration | Maven build lifecycle |

Do not confuse the plugin with `spring-cloud-starter-contract-verifier`: **the plugin orchestrates code generation**, while the verifier dependency provides the libraries needed by generated tests at runtime.

## 2. Aligning versions before writing the POM

SCC evolves alongside the Spring ecosystem. Therefore, before picking a plugin version, determine:

1. Java runtime and Maven Wrapper in use.
2. Provider's Spring Boot version.
3. Spring Cloud release train compatible with that Spring Boot version.
4. Spring Cloud Contract version belonging to that release train.
5. JUnit version and test engine.
6. Whether Spring MVC or WebFlux is the actual web stack.
7. Test modes and generated test APIs supported by that plugin version.

Do not grab the newest plugin version independently and pair it with an older Spring Boot release. Versions can differ in packages, Jakarta namespaces, test frameworks, test modes, and generated code structures.

### 2.1. Managing dependency versions with the Spring Cloud BOM

In Spring Boot projects, the Spring Cloud BOM is commonly imported to manage dependency versions within a release train. Example structure:

~~~xml
<properties>
    <java.version>21</java.version>
    <spring-boot.version>3.x.y</spring-boot.version>
    <spring-cloud.version>202x.x.x</spring-cloud.version>
    <spring-cloud-contract.version>4.x.y</spring-cloud-contract.version>
</properties>

<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.cloud</groupId>
            <artifactId>spring-cloud-dependencies</artifactId>
            <version>${spring-cloud.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

The versions above are **illustrative placeholders**, not an arbitrary pairing recommendation. Select the release train from Spring Cloud's official compatibility matrix for your Spring Boot version. The plugin version property must be explicitly pinned to the matching SCC line.

A BOM in `dependencyManagement` mainly manages dependencies. Do not assume it manages versions of every Maven plugin under `build/plugins`. For `spring-cloud-contract-maven-plugin`, declare its version explicitly or manage it centrally via `pluginManagement`.

### 2.2. Do not let verifier dependency and plugin drift apart

An error-prone setup occurs when the plugin is on one SCC line while the verifier dependency is pulled from another via an explicit version or transitive dependency. Consequences include:

- Generated tests call APIs missing from the test classpath.
- Annotations or packages have changed.
- Generated sources use JUnit 5 while Surefire lacks a suitable JUnit Platform provider.
- Stub formats and consumer runtime are incompatible.
- Builds pass locally via cached dependencies yet CI resolves different dependencies.

Use a single version management source for SCC dependencies, pin a compatible plugin version, and inspect the dependency tree on conflicts. Never hardcode one version across all examples and copy it blindly onto every Spring Boot release.

## 3. Declaring provider dependencies

The provider needs dependencies supporting generated contract verification in test scope. Example:

~~~xml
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
~~~

`spring-boot-starter-test` typically brings Spring Test, JUnit, and assertion/test utilities under Boot's dependency management. `spring-cloud-starter-contract-verifier` provides the libraries required by generated provider tests.

When using JUnit 5, ensure the generated test framework and test engine on the classpath match. Avoid adding the JUnit 4 runner just because an old base class example used `@RunWith`. Legacy configurations may require updating the test framework or base class when moving to JUnit Jupiter.

For projects that only build stub artifacts without running generated tests in that module, dependencies can differ; however, if the goal is proving the provider implementation satisfies contracts, the verifier test runtime is required.

## 4. Basic plugin configuration in pom.xml

A foundational provider configuration can look like:

~~~xml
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

                <basePackageForTests>
                    com.acme.orders.contract
                </basePackageForTests>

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

This is a skeleton configuration; version, test mode, and options must match your real SCC version. `extensions` allows the plugin to participate in the Maven lifecycle as provided by that plugin version. When using extensions/lifecycle binding, check which goals the plugin already binds so you do not duplicate execution definitions.

An alternative is declaring explicit `executions` and goals rather than relying on lifecycle extensions. Do not mix both approaches without understanding execution order, or contracts may be converted or generated multiple times.

### 4.1. Meaning of each property

| Property | Purpose | Notes |
|---|---|---|
| `groupId` / `artifactId` | Identifies the Maven plugin | Use the official Spring Cloud Contract coordinates |
| `version` | Pins plugin version | Must match Spring Boot/Cloud and verifier dependency |
| `extensions` | Registers plugin lifecycle extension | Can alter goal/lifecycle bindings |
| `contractsDirectory` | Directory holding contract sources | Path must exist and be tracked in the repository |
| `basePackageForTests` | Root package for generated tests | Avoid overly broad packages or colliding test code |
| `baseClassForTests` | Base class for generated tests | Base class must be in test sources and compiled |
| `testFramework` | Generated test framework | E.g., JUnit 5 if supported by plugin version |
| `testMode` | How generated tests invoke the provider | Choose per Spring MVC/WebFlux and test boundary |

The plugin has many additional properties; declare only what the project needs. Do not copy an entire configuration from another project because some properties may have changed or been removed in your version.

## 5. Organizing the contracts directory

When the provider owns contracts, a common layout is:

~~~text
order-service/
├── pom.xml
├── src/
│   ├── main/java/com/acme/orders/
│   │   ├── api/
│   │   ├── application/
│   │   └── domain/
│   └── test/
│       ├── java/com/acme/orders/contract/
│       │   └── BaseContractTest.java
│       └── resources/
│           └── contracts/
│               ├── order/
│               │   ├── get-paid-order.groovy
│               │   └── create-order.groovy
│               └── payment/
│                   └── capture-payment.groovy
└── target/
    └── generated-test-sources/
~~~

The project's default directory must match `contractsDirectory`. Do not put contracts under `src/main/resources` if they are test-only and the plugin reads from test resources.

Each contract should describe a meaningful interaction. Filenames should express behavior, such as `get-paid-order.groovy`, rather than `test1.groovy`. Organizing by domain/resource helps providers locate contracts and corresponding generated tests.

### 5.1. Illustrative Groovy contract

Example HTTP contract:

~~~groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    description "Read a paid order"

    request {
        method GET()
        url "/v1/orders/ORD-42"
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
            orderId: $(consumer(regex('[A-Z0-9-]+')), producer('ORD-42')),
            status: 'PAID',
            totalCents: $(consumer(regex(number())), producer(125000))
        )
    }
}
~~~

This is an illustrative DSL example; verify exact matcher syntax and test/stub generation against your SCC version. Design intent:

- Request requires `GET /v1/orders/ORD-42`.
- Response must be HTTP 200 and JSON.
- `orderId` has a matcher for consumer-acceptable values alongside a provider sample.
- `status` is constrained to business value `PAID`.
- `totalCents` represents a numeric type consistent with the API data.

Contracts should not lock random values when consumers only need a data type; yet do not loosen matchers too widely if consumers depend on a specific enum/status.

## 6. Base class for generated provider tests

Generated tests need to know how to boot and call the provider. The base class is where teams configure the Spring context and suitable test client.

Example with Spring MVC and MockMvc:

~~~java
package com.acme.orders.contract;

import io.restassured.module.mockmvc.RestAssuredMockMvc;
import org.junit.jupiter.api.BeforeEach;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.web.context.WebApplicationContext;

@SpringBootTest
public abstract class BaseContractTest {

    @Autowired
    WebApplicationContext context;

    @BeforeEach
    void setup() {
        RestAssuredMockMvc.webAppContextSetup(context);
    }
}
~~~

This is a template base class. Projects need matching dependencies, test application context configuration, and real beans. If testing through Spring MVC MockMvc, the plugin `testMode` must match how generated tests issue requests.

### 6.1. Base class with provider state

Contracts may require a state before tests run. The provider needs to prepare fixtures in the base class or corresponding state setup supported by the generated test framework. Conceptual example:

~~~java
@SpringBootTest
public abstract class BaseContractTest {

    @Autowired
    OrderTestFixture fixture;

    @BeforeEach
    void setup() {
        fixture.reset();
    }

    public void orderIsPaid() {
        fixture.ensurePaidOrder("ORD-42", 125000L);
    }
}
~~~

Actual state method names are derived from contracts and SCC conventions; inspect generated test sources to confirm exact method invocations. Never guess Java method names from `given` strings without checking your plugin version's naming rules.

An important rule: **the base class must prepare data visible to the request under test**. If generated tests run a real HTTP server on another thread, uncommitted test transactions can hide fixtures from the request. Use isolated data and clear transaction lifecycles.

## 7. Choosing testMode by web stack and verification scope

The plugin can generate provider tests in test modes supported by your SCC version. Common Spring choices include MockMvc and WebTestClient; some integrations/versions offer others. Do not assume every mode exists across all releases.

| Test mode | Usually suitable for | Verification boundary |
|---|---|---|
| `MOCKMVC` | Spring MVC/Servlet applications | Requests pass through MVC test infrastructure, not necessarily opening sockets |
| `WEBTESTCLIENT` | WebFlux or reactive test setups supported by SCC version | WebTestClient executes requests in the configured mode |
| `EXPLICIT` or equivalent extension mode | Projects configuring their own test client in the base class | Requires understanding the generated test contract and base class |
| Other version-specific modes | Specific integrations | Read exact version docs before configuring |

If the goal is testing a **real HTTP server and dynamic port**, confirm whether the SCC version/test mode supports it and ensure the base class boots the application appropriately. Never assume `MOCKMVC` equals a real HTTP socket.

With WebFlux, WebTestClient can bind in-memory or to a real server depending on configuration. The test mode name alone does not prove which transport is exercised. Read the base class and generated tests to verify whether tests go through in-memory handlers or real HTTP endpoints.

### 7.1. Avoiding conflicting test mode and base class configurations

For example, setting the plugin to `MOCKMVC` while the base class only configures WebTestClient can cause generated code to invoke missing APIs. Conversely, configuring `WEBTESTCLIENT` in a Spring MVC-only app may lack reactive beans/contexts.

On compile or runtime errors, check in order:

1. Does the plugin version support the test mode?
2. Which API do generated sources call?
3. Does the base class configure the matching test client?
4. Does the ApplicationContext have the corresponding web stack?
5. Do test dependencies include the required adapter?

## 8. Key properties to configure intentionally

Beyond the four foundational properties, additional options are often needed as projects grow.

### 8.1. contractsDirectory

This is the local contract source. It can be an absolute path or relative to the project. Contracts should reside in the repository and be reviewed like source code.

If multiple modules share contracts, avoid each module pointing to an unversioned folder. Use a release-managed contract source or a pinned artifact dependency.

### 8.2. baseClassForTests and packageWithBaseClasses

`baseClassForTests` specifies a default base class. When contract groups require different configurations, package/base-class mapping mechanisms supported by the plugin version—such as package mapping—can be used.

Example structure:

~~~text
com.acme.orders.contract
  -> OrderBaseContractTest

com.acme.payments.contract
  -> PaymentBaseContractTest
~~~

This gives each group its own fixtures/security/configuration. Avoid one giant base class containing all test states for the entire system; that keeps contracts separate while coupling test setups together.

### 8.3. testFramework

Pick a generated test framework matching Maven's test engine. For JUnit 5 projects, configure `JUNIT5` per the plugin version and ensure Surefire supports JUnit Platform.

If JUnit 4 tests still exist, both may run side by side in certain configurations, yet avoid mixing incompatible annotations or runners across generations. Never just rename the framework in the POM without updating the base class.

### 8.4. contractsDirectory and contractDependency

Contracts can live in the same repository or be supplied via a separate Maven artifact.

- **Local contracts:** easy to review alongside provider code; configure `contractsDirectory`.
- **External contract artifact:** fits when contracts are managed independently and released with versions; the plugin can be configured to fetch the contract dependency/path as supported by your version.

Conceptual configuration example:

~~~xml
<configuration>
    <contractDependency>
        <groupId>com.acme.contracts</groupId>
        <artifactId>order-service-contracts</artifactId>
        <version>2.4.0</version>
    </contractDependency>
    <contractsPath>contracts/order</contractsPath>
</configuration>
~~~

This is an illustrative structure; exact element names/fields must be verified against your plugin version. Do not guess classifiers or packaging conventions for contract source artifacts if your organization's repository uses custom conventions.

**Mandatory rule:** pin the contract dependency version. Never use mutable versions like `LATEST` or overwritten snapshots when provider verification must be reproducible.

### 8.5. failOnNoContracts

Some versions support an option governing how the build behaves when no contracts are found. If a module is expected to have contracts, configuring failure when none exist prevents a "green" build that actually ran zero generated tests.

If a module has an auxiliary role or optional contracts, policy may differ. Document the reason clearly. **Zero contracts picked up does not mean contracts passed.**

### 8.6. Generated test sources and output directory

The plugin creates sources in the build directory; never edit generated tests manually. When debugging:

- Read generated sources to see which assertions contracts produced.
- Edit the authoritative contract or base class.
- Re-run convert/generate tests goals.
- Do not commit generated files unless project policy requires it.
- Clean old outputs through the build lifecycle when changing contracts or plugin versions.

Output directory names and customization properties can vary by version. Rely on the actual path reported in plugin build logs rather than hardcoding assumptions into CI.

## 9. Goals and Maven lifecycle

The plugin provides goals to process contracts and generate artifacts. Common goals include:

| Goal | General purpose |
|---|---|
| `convert` | Reads and converts contract sources into an appropriate internal representation |
| `generateTests` | Generates provider tests from contracts |
| `generateStubs` | Generates stub mappings/artifacts for consumers |
| Version-specific publish/push goals | Publishes stubs or synchronizes per configured workflow |

Goal names, default phases, and lifecycle bindings must be checked against the plugin version in use. Not every project needs to invoke individual goals manually; when `extensions` is enabled, the plugin can register lifecycle integrations.

### 9.1. Using lifecycle extensions

Enabling `extensions` lets the plugin attach to the Maven lifecycle. A build like:

~~~bash
./mvnw clean verify
~~~

can execute convert/generate/test steps via the plugin's lifecycle bindings. However, this only works when both plugin and POM are properly configured. Inspect build logs to confirm generated tests were created and executed, rather than assuming `verify` always runs every goal.

### 9.2. Invoking goals explicitly

In some projects, teams prefer invoking explicit goals or debugging steps separately:

~~~bash
./mvnw spring-cloud-contract:convert
./mvnw spring-cloud-contract:generateTests
./mvnw test
~~~

This syntax illustrates plugin prefix and goal names; Maven must resolve the right plugin/version. If the plugin already binds goals via extensions/lifecycle, calling them explicitly as well may duplicate work. Inspect the effective POM and build logs before combining both styles.

### 9.3. Order matters

Generated tests must be produced **before Maven's test compiler/test runner needs to compile and run them**. If convert/generate runs too late, Maven may omit generated sources from test compilation. If sources are generated yet Surefire does not detect JUnit 5, the build may report zero tests executed.

When investigating a suspiciously green build, check:

- How many contracts were discovered?
- How many generated tests were created?
- Were generated sources included in test compilation?
- Did Surefire/Failsafe actually execute those tests?
- Did the build report `Tests run: 0`?

## 10. Generating stub artifacts for consumers

The provider can package stubs from the same contract source for consumer tests. Depending on plugin version and configuration, stub generation goals can produce an artifact with a dedicated classifier, typically `stubs`. The artifact is published to an internal Maven repository for consumers to download.

Conceptual coordinates example:

~~~text
groupId    = com.acme
artifactId = order-service
version    = 2.4.0
classifier = stubs
~~~

These are illustrative coordinates; not every project uses the same classifier. Verify the actual packaging and artifacts produced by your plugin version.

### 10.1. Consumers using Stub Runner

Consumers typically add a test-scope dependency:

~~~xml
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-starter-contract-stub-runner</artifactId>
    <scope>test</scope>
</dependency>
~~~

Consumer tests can configure Stub Runner to load stubs from classpath or a remote repository depending on mode. Conceptual example:

~~~java
@SpringBootTest
@AutoConfigureStubRunner(
    ids = "com.acme:order-service:+:stubs:8085",
    stubsMode = StubRunnerProperties.StubsMode.REMOTE
)
class CheckoutOrderClientTest {
    // Tests consumer's production WebClient/RestClient
}
~~~

ID syntax and annotation options depend on Stub Runner version. Avoid open version selectors like `+` in release CI when builds must be reproducible; pin a specific stub version. `REMOTE` requires proper repository credentials/mirrors; `CLASSPATH` applies when stub artifacts are already on the test classpath.

### 10.2. Consumers must test the real client

The stub server returns contract responses yet does not invoke the application's client by itself. Consumer tests should inject the production WebClient/RestClient/Feign client, configure its base URL to the stub, and assert deserialized results or handling logic. If a test sends manual requests with a different HTTP client, it fails to protect how the consumer actually uses the API.

## 11. Maven profiles and multi-module projects

In a multi-module Maven monorepo, not every module is a provider with contracts. Do not declare the plugin in the parent POM's active plugins and accidentally run generated tests on every child module.

One management pattern:

~~~xml
<build>
    <pluginManagement>
        <plugins>
            <plugin>
                <groupId>org.springframework.cloud</groupId>
                <artifactId>spring-cloud-contract-maven-plugin</artifactId>
                <version>${spring-cloud-contract.version}</version>
            </plugin>
        </plugins>
    </pluginManagement>
</build>
~~~

The parent manages default version/configuration; provider modules explicitly declare the plugin in `build/plugins`. Consumer modules keep Stub Runner dependencies and their own tests. A contract-only module can package contract sources/stubs depending on architecture.

Another approach uses Maven profiles to enable the plugin in appropriate modules/branches, yet profiles must never become a loophole that accidentally skips contract tests on release pipelines. Distinguish convenient local profiles from mandatory CI gates.

### 11.1. Reactor builds and module order

If contracts are packaged as an artifact from one module and a provider module pulls that artifact as a contract dependency, the Maven reactor must know the dependency relationship to build in the right order. Avoid unknowingly picking up a stale snapshot artifact from the local repository.

When CI runs multi-module builds, verify:

- The contract source/stub module builds before modules needing it.
- The contract dependency version matches sources in the same build.
- The Maven reactor resolves internal artifacts at the right version.
- Consumers only use stub artifacts published or built inside the reactor.
- Maven caches do not mask a nonexistent contract dependency.

## 12. Configuring test base classes for Spring MVC and WebFlux

The plugin generates tests, yet the base class determines how tests call the provider. Spring MVC example:

~~~java
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.MOCK)
public abstract class MvcContractBase {

    @Autowired
    WebApplicationContext context;

    @BeforeEach
    void setup() {
        RestAssuredMockMvc.webAppContextSetup(context);
    }
}
~~~

WebFlux examples can use WebTestClient per the mode and adapter supported by your SCC version. Conceptual structure:

~~~java
@SpringBootTest
public abstract class ReactiveContractBase {

    @Autowired
    WebTestClient webTestClient;

    // Configure client/context per plugin test mode.
}
~~~

These two snippets illustrate two distinct base class types. Do not use an MVC base class for a WebFlux app or vice versa without verifying test infrastructure. For real HTTP servers, random ports and server-connected clients may be needed, differing from in-memory test modes.

**Test mode must match the base class and the provider's actual web stack.** If generated tests fail because RestAssuredMockMvc/WebTestClient is missing, the cause may be a dependency or mode mismatch rather than a bad contract.

## 13. Configuring contract dependencies from a separate repository

Some organizations manage contracts in an independent repository, or publish contract sources as versioned artifacts so providers and consumers fetch from one source. The plugin can then be configured with a dependency and internal path per supported version features.

Principles:

1. Contract artifacts have immutable versions.
2. Provider builds pin the exact contract version to verify.
3. CI does not resolve `LATEST` or mutable snapshots without policy.
4. Repository credentials come from Maven settings/secret stores.
5. Both generated tests and stubs trace back to the specific contract artifact.
6. When contracts change, provider tests must run against the exact new revision.

Maven settings carrying server credentials must be configured outside the POM, never storing passwords/tokens directly in source. Like Pact Broker tokens, credentials must never appear in build logs.

If teams want a truly consumer-driven workflow, define **who owns contracts and who is authorized to publish changes**. SCC can manage contracts in provider repositories or separate contract repositories; do not assume every contract automatically turns into a Pact consumer-generated artifact.

## 14. Inspecting build output and confirming generated tests actually run

A proper Maven configuration needs more than exit code 0. Check these pieces of evidence:

- The plugin found contract sources.
- Contract conversion completed.
- Generated test sources were created.
- Generated tests compiled successfully.
- Surefire/Failsafe ran the expected number of tests.
- Provider tests actually called the implementation or configured test target.
- Stub mappings were created if the build target requires stubs.
- Artifacts with expected classifier/version were packaged and published.

Conceptual log example:

~~~text
[INFO] Found 4 contracts
[INFO] Converted contracts
[INFO] Generated provider tests
[INFO] Compiling generated test sources
[INFO] Tests run: 4, Failures: 0, Errors: 0, Skipped: 0
[INFO] Generated stubs
[INFO] BUILD SUCCESS
~~~

This is an illustrative log, not a mandatory format across all versions. If `Tests run: 0` or `Found 0 contracts`, never treat `BUILD SUCCESS` as proof the provider is contract-verified.

### 14.1. Generated sources are not where main fixes go

If a generated test expects `currency` yet the provider omits it, do not edit generated Java code to delete the assertion. Fix the contract if the consumer requirement is wrong, or fix the provider if the contract is right. Then re-run convert/generate tests goals so sources come from the authoritative source.

Never commit hand-edited generated tests only for the plugin to overwrite them on the next build.

## 15. Common Maven plugin configuration pitfalls

| Symptom | Possible cause | Resolution |
|---|---|---|
| Plugin fails to resolve | Wrong version, repository/mirror, or network | Check coordinates and Maven settings |
| Contracts not found | Wrong `contractsDirectory` or invalid file structure | Check path, read permissions, and contract format |
| Build passes yet no generated tests exist | Goal did not run, no contracts, or source dir uncompiled | Check lifecycle bindings, plugin logs, and test count |
| Generated tests fail to compile | Base class/API/import or JUnit mismatch | Inspect generated sources and dependency versions |
| RestAssuredMockMvc not found | Missing adapter/dependency or wrong testMode | Compare mode and test classpath |
| Spring context fails | Wrong base class/config/profile/database | Check test configuration and fixtures |
| Provider test returns 404 | Missing state fixture or wrong contract path | Check state and real endpoint |
| Passes locally yet fails in CI | Different Maven/JDK/dependencies/secrets | Use Maven Wrapper and lock versions |
| Stub Runner cannot find artifact | Stub unpublished, wrong classifier/version, or missing credentials | Check repository and stub coordinates |
| Consumer gets unexpected stub version | Used dynamic version or stale cache | Pin stub version and manage caches |
| Generated tests run twice | Overlapping lifecycle extension and explicit execution | Inspect effective POM/goal bindings |
| Maven ignores JUnit 5 tests | Incompatible Surefire/Test Platform | Update plugin/test engine per version |
| New plugin version incompatible with Boot | Mismatched release train | Consult Spring compatibility matrix |
| Contract artifact from sibling module unresolved | Reactor dependency/order or version mismatch | Declare dependencies and build modules in order |

### 15.1. Classifying failures by layer

When a build goes red, identify which layer failed first:

- **Maven resolution:** plugin/dependency failed to download.
- **Contract discovery/conversion:** plugin could not read contracts.
- **Code generation:** generated tests have wrong package/base class.
- **Compilation:** mismatched API/annotations/test framework.
- **Spring startup:** bean/profile/database/security fixture error.
- **Provider behavior:** actual response mismatches contract.
- **Stub packaging/publication:** wrong artifact/classifier/version.
- **Consumer integration:** Stub Runner cannot resolve or client sends bad requests.

Do not alter matchers to fix dependency errors, nor change provider endpoints to match a mistyped contract path. Proper classification preserves the contract's meaning.

## 16. Where do Maven plugin and Pact JVM differ?

Both Spring Cloud Contract and Pact support contract testing, yet they manage contract sources differently:

| Aspect | Spring Cloud Contract Maven plugin | Pact JVM + Pact Broker |
|---|---|---|
| Common contract source | Groovy/YAML DSL managed in repo/artifact | Consumer tests generate Pact artifacts |
| Provider test | Plugin generates tests from contracts | Pact verifier reads Pacts and verifies provider |
| Stubs | Plugin can generate stub artifacts | Pact mock server serves consumer tests; stub workflow varies by integration |
| Consumer test | Stub Runner loads SCC stubs | Consumer Pact test calls mock server/real client |
| Version management | Maven artifact/contract source versions | Pact participant versions and pact contents in Broker |
| Deployment gate | Separate CI/CD policy integration | Pact Broker Matrix and can-i-deploy |
| Pending pacts | No built-in equivalent to Pact Broker semantics | Pending computed by pact content/branch/history |

Do not feed Pact JSON into the SCC plugin as if it were a Groovy contract. Do not expect Pact Broker to automatically store or understand SCC stub artifacts. If an organization uses both, designate the contract source, versioning scheme, and evidence publication flow for each integration.

## 17. CI/CD: configuring the plugin as a real gate

A provider pipeline can perform:

~~~mermaid
flowchart TD
  A["Checkout provider commit"] --> B["Resolve Maven dependencies"]
  B --> C["Convert contracts + generate tests"]
  C --> D["Compile sources and generated tests"]
  D --> E["Run unit/integration/contract tests"]
  E --> F{"Provider tests pass?"}
  F -->|"No"| G["Fail build"]
  F -->|"Yes"| H["Package provider + stubs"]
  H --> I["Publish immutable artifacts"]
  I --> J["Consumer tests use stub version"]
  J --> K["Deployment compatibility gates"]
  K --> L["Promote exact tested artifact"]
~~~

Key principles:

1. **Maven Wrapper:** use `./mvnw` so CI and developers run the same Maven version.
2. **Pin plugin and dependencies:** avoid mutable versions in release builds.
3. **Build from versioned contract sources:** avoid untraceable cached directories.
4. **Run real generated tests:** verify test counts and Surefire reports.
5. **Never skip contract failures:** never pass `-DskipTests` or a verifier-skipping profile in release pipelines while claiming contract gates passed.
6. **Package stubs from the same contract revision:** stub artifacts must carry provenance.
7. **Publish immutable artifacts:** versions and checksums must be traceable.
8. **Consumers pin stub versions:** consumer tests must know which stub they used.
9. **Promote the exact artifact:** the verified provider binary must be the deployed binary.
10. **Record results:** store test reports, commits, build IDs, and artifact identities.

The Maven plugin alone does not enforce complete release governance. It is one stage in the pipeline; deployment gates still need environment, migration, security, health, and non-contract checks.

## 18. Hands-on exercise: configuring order-service

Suppose `order-service` is a Spring Boot provider, local contracts reside in `src/test/resources/contracts`, and the team wants JUnit 5 + MockMvc.

Configuration steps:

**Step 1 — dependencies.** Add `spring-cloud-starter-contract-verifier` in test scope and `spring-boot-starter-test` per project version management.

**Step 2 — plugin.** Declare `spring-cloud-contract-maven-plugin` in `build/plugins`, pin the SCC version, and configure `contractsDirectory`, `basePackageForTests`, `baseClassForTests`, `testFramework`, and `testMode`.

**Step 3 — base class.** Create `BaseContractTest` to boot the Spring context and configure MockMvc and provider state fixtures.

**Step 4 — contract.** Write a GET paid order contract with status 200, JSON content type, `orderId`/string, `status`/PAID, and `totalCents`/integer.

**Step 5 — generate.** Run the lifecycle or appropriate goals to convert and generate provider tests. Inspect generated sources to confirm tests extend the right base class.

**Step 6 — verify.** Run Maven test/verify. If responses mismatch, classify errors across provider, contract, or fixture.

**Step 7 — stub.** Generate the stub artifact, verify classifier/version, and publish to the Maven repository.

**Step 8 — consumer.** The consumer module pins the exact stub version, starts Stub Runner, and calls its production WebClient against the stub.

**Step 9 — CI.** Store artifact digests, generated test reports, and contract versions; promote only verified provider artifacts.

When implementing, do not start by copying a huge POM. Add one piece at a time and confirm the Maven lifecycle executes the plugin as intended.

## 19. Pre-merge checklist for the POM

- [ ] Spring Boot and Spring Cloud release train are compatible.
- [ ] Plugin version is pinned and matches the verifier dependency.
- [ ] Maven Wrapper is used in CI.
- [ ] Provider declares `spring-cloud-starter-contract-verifier` in test scope.
- [ ] `contractsDirectory` points to the managed contract source.
- [ ] `basePackageForTests` and `baseClassForTests` match package/test setup.
- [ ] `testFramework` matches JUnit engine and Surefire/Failsafe.
- [ ] `testMode` matches Spring MVC/WebFlux and base class.
- [ ] Lifecycle extensions and explicit executions do not invoke duplicate goals.
- [ ] Generated test sources compile and execute; test count exceeds 0 when the module has contracts.
- [ ] Provider state fixtures create stable, isolated, repeatable data.
- [ ] Stub artifacts are created with expected classifier/version.
- [ ] Consumers use Stub Runner and pin suitable stub versions.
- [ ] Never hand-edit generated sources.
- [ ] Maven repository/Stub Runner credentials are managed via secrets/settings.
- [ ] CI does not skip contract tests in release pipelines.
- [ ] Provider binaries and stub artifacts trace back to corresponding contract revisions/builds.
- [ ] When upgrading Spring Boot/SCC, re-verify generated code, test modes, and plugin goals.

## 20. Reference links by version

These references help verify exact property names, goals, and compatibility for your version:

- [Spring Cloud Contract — Maven Plugin](https://docs.spring.io/spring-cloud-contract/reference/project-features-maven.html)
- [Spring Cloud Contract — Producer side](https://docs.spring.io/spring-cloud-contract/reference/producer.html)
- [Spring Cloud Contract — Consumer side](https://docs.spring.io/spring-cloud-contract/reference/consumer.html)
- [Spring Cloud Contract — Stub Runner](https://docs.spring.io/spring-cloud-contract/reference/project-features-stubrunner.html)
- [Spring Cloud release train compatibility](https://spring.io/projects/spring-cloud)

Goal names, properties, and defaults can vary across Spring Cloud Contract releases. When upgrading a project, check the documentation for that exact release rather than relying on another application's POM.

**Conclusion:** `spring-cloud-contract-maven-plugin` connects contract DSLs to provider tests and stub artifacts within Maven builds. Reliable configuration requires pinning compatible versions, pointing to the right contract source, choosing the appropriate base class/test framework/test mode, and confirming generated tests genuinely run. Provider verification protects the implementation; stub artifacts support consumer tests; CI/CD must tie both to the exact contract revision and application build. Managing this chain well allows Java/Spring teams to catch breaking changes early and deploy services independently with clear contract evidence.
