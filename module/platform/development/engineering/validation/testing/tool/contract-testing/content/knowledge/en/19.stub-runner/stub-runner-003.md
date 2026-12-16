# Stub Coordinates: Group, Artifact, Version, and Classifier

## 1. Why must stubs be identified precisely?

In a Java/Spring microservice system, a consumer may call several different providers. For example, `order-service` needs to call `inventory-service`'s API to check whether a product is in stock. To test the client without starting the entire system, the consumer uses **Spring Cloud Contract Stub Runner** to download and run a stub simulating the provider.

The first challenge is: **Stub Runner must know which artifact to fetch, at which version, and from which repository**.

A provider may release multiple versions:

~~~text
inventory-service 1.7.0   -> stubs for API before adding reservations
inventory-service 1.8.0   -> stubs for API with reservations
inventory-service 1.9.0   -> stubs for API adding warehouse location
~~~

If consumer tests accidentally download stubs for `1.7.0` while the production dependency expects `1.8.0`, test results lose value. If the stub artifact has the right version but the wrong classifier, the Maven repository may return the application JAR instead of the JAR containing WireMock mappings.

Therefore, coordinates are typically described with four parts:

`group:artifact:version:classifier`

In some Stub Runner configurations, **port** is added as a fifth part:

`group:artifact:version:classifier:port`

Port is not part of the artifact coordinates in a Maven repository. It only tells Stub Runner how to **run the stub HTTP server** after the artifact has been resolved.

This lesson belongs to the **Stub Runner** chapter of module `ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING`. The module covers practical Java/Spring contract testing automation with Pact, Pact Broker, and Spring Cloud Contract, including provider verification, stub generation, version management, and CI/CD integration. This lesson focuses specifically on accurately identifying **group, artifact, version, and classifier** to fetch the right stub for consumers.

## 2. Learning objectives

After completing this lesson, you will be able to:

1. Explain the meaning of group, artifact, version, and classifier.
2. Read Maven coordinates and identify the stub JAR file they point to.
3. Distinguish classifier from packaging/type and Stub Runner port.
4. Configure `stubrunner.ids` and `@AutoConfigureStubRunner` for a Spring Boot consumer.
5. Distinguish fetching stubs from a local Maven repository versus a remote artifact repository.
6. Choose version pinning approaches so CI builds remain reproducible.
7. Diagnose missing artifacts, wrong classifiers, wrong versions, and port conflicts.
8. Distinguish SCC stub artifacts from Pact files and Pact Broker.

## 3. Four components of stub coordinates

Example:

`com.example.platform:inventory-service:1.8.0:stubs`

| Component | Example value | Role |
|---|---|---|
| **group** | `com.example.platform` | Namespace of the artifact publisher; usually matches Maven groupId |
| **artifact** | `inventory-service` | Name of the module/artifact containing stubs; usually matches Maven artifactId |
| **version** | `1.8.0` | Published version of the artifact |
| **classifier** | `stubs` | Distinguishes the stub JAR from the application JAR or other artifact variants |

These are not four arbitrary names chosen after folder names. They must **match the metadata of the artifact published or installed** in the repository Stub Runner queries.

In Maven, the corresponding primary fields are typically:

~~~xml
<groupId>com.example.platform</groupId>
<artifactId>inventory-service</artifactId>
<version>1.8.0</version>
<packaging>jar</packaging>
~~~

The classifier is normally not set as a field in the project's primary coordinates. It is attached when the build produces a **secondary artifact** (attached artifact), such as a stub JAR.

## 4. Mapping coordinates to physical files

Given the coordinates:

`com.example.platform:inventory-service:1.8.0:stubs`

By Maven convention, the published stub JAR is typically named:

`inventory-service-1.8.0-stubs.jar`

In a local Maven repository, the directory path usually corresponds to:

~~~text
~/.m2/repository/
└── com/example/platform/
    └── inventory-service/
        └── 1.8.0/
            ├── inventory-service-1.8.0.pom
            ├── inventory-service-1.8.0.jar
            └── inventory-service-1.8.0-stubs.jar
~~~

This illustrates standard repository layout, not a mandatory list of files present in every project. If the application uses another packaging, the primary artifact might not be a regular JAR; however, the stub classifier artifact must still exist in the repository per your workflow.

### How to read the path

1. `com.example.platform` maps to path segments `com/example/platform`.
2. `inventory-service` is the artifact directory.
3. `1.8.0` is the version directory.
4. `inventory-service-1.8.0-stubs.jar` is the binary with classifier `stubs`.

If you pass classifier `tests`, the tool looks for the variant matching `tests`—it does **not** silently convert it to `stubs` just because that directory holds mappings.

## 5. Group: the namespace owning the artifact

Group is typically the Maven/Gradle namespace distinguishing organizations or product lines.

Examples:

~~~text
com.example.platform
com.example.billing
com.partner.integrations
~~~

Two providers with the same artifact name can still be distinguished by group:

~~~text
com.example.platform:inventory-service:1.8.0:stubs
com.partner.integrations:inventory-service:1.8.0:stubs
~~~

**Having the same artifact name does not mean the same provider.** Stub Runner and Maven require the group to identify the exact artifact.

### Common group mistakes

- Using a controller's Java package name instead of the real Maven `groupId`.
- Copying the group from a parent module when the publishing module uses a different group.
- Using the consumer's group instead of the provider's.
- Changing the group during a repository split without updating consumer configurations.
- Accessing a repository without read permissions for that namespace.

A good practice is publishing the provider's group/artifact coordinates alongside the target artifact repository in integration documentation.

## 6. Artifact: identifying the stub-publishing module

Artifact usually maps to the Maven `artifactId` or Gradle project publication name.

For example, a provider repository may contain multiple modules:

~~~text
inventory-platform/
├── inventory-api/
├── inventory-application/
└── inventory-contracts/
~~~

The module generating and publishing stubs might be named `inventory-application`, `inventory-api`, or `inventory-contracts` depending on architecture. Consumers must not guess the artifact from the repository name or HTTP hostname.

If the published artifact is:

`com.example.platform:inventory-application:1.8.0:stubs`

then the coordinate:

`com.example.platform:inventory-service:1.8.0:stubs`

may not exist even if the provider service name is `inventory-service`.

### Distinguishing four different names

| Name | Example | Where used |
|---|---|---|
| Service/application name | `inventory-service` | Service discovery, logs, domain |
| Git repository name | `inventory-platform` | Source control |
| Maven artifactId | `inventory-application` | Artifact repository |
| Pacticipant name | `inventory-service` | Pact Broker |

They may match by convention, but **there is no requirement that they be identical**. For Stub Runner, use the actual artifact coordinates.

## 7. Version: selecting the right provider stub bundle

Version identifies the specific snapshot or release artifact a consumer wants to use.

Examples:

| Version | Example meaning | Impact |
|---|---|---|
| `1.8.0` | Specific release | Suitable for reproducible CI if artifact is immutable |
| `1.8.1` | Patch release | Must verify whether contract behavior remains compatible |
| `1.9.0` | Capability addition | Consumer may need to test new features |
| `1.9.0-SNAPSHOT` | In-development build | Contents may change over time if repository allows updates |
| `+` or dynamic selector | Dynamic version selection when supported by Stub Runner/resolver | May pull different versions across runs |

Never assume semantic versioning guarantees compatibility. Even a patch release can alter response shapes or error statuses. Evidence comes from provider verification and consumer contract tests.

### Artifact version is not necessarily the API version

~~~text
HTTP path:        /v1/inventory/SKU-42
Artifact version: 1.8.0
Git commit:       9f3420a8...
~~~

These three values carry distinct meanings. A provider can release version `1.9.0` while still serving endpoint `/v1/inventory`. Never take `v1` from the URL as the artifact version coordinate.

## 8. Classifier: why is `stubs` so common?

Maven lets builds publish multiple artifacts sharing the same group, artifact, and version via different **classifiers**.

For example, from one provider build:

~~~text
inventory-service-1.8.0.jar
inventory-service-1.8.0-sources.jar
inventory-service-1.8.0-javadoc.jar
inventory-service-1.8.0-stubs.jar
~~~

| File | Classifier | Purpose |
|---|---|---|
| `inventory-service-1.8.0.jar` | No classifier | Primary application/library artifact |
| `inventory-service-1.8.0-sources.jar` | `sources` | Attached source code |
| `inventory-service-1.8.0-javadoc.jar` | `javadoc` | API documentation |
| `inventory-service-1.8.0-stubs.jar` | `stubs` | Stubs/mappings for consumer tests |

Spring Cloud Contract conventionally uses classifier **`stubs`** for artifacts built from contracts. Some projects configure another convention; consumers must then use the exact classifier published.

**Classifier is not a version.** Replacing `stubs` with `1.8.0` does not request stubs for that version; the parser will misinterpret positions or fail to find the artifact.

## 9. How does classifier differ from packaging/type?

This is a frequent source of confusion when reading Maven metadata.

- **Packaging/type** describes the kind of artifact or output format, e.g. `jar`.
- **Classifier** labels a specific variant sharing group/artifact/version, e.g. `stubs`.
- **Version** identifies the build/release.

Conceptual breakdown:

~~~text
groupId    = com.example.platform
artifactId = inventory-service
version    = 1.8.0
type       = jar
classifier = stubs
~~~

The resulting file is usually `inventory-service-1.8.0-stubs.jar`. In a Maven dependency declaration, classifier and type are two separate elements:

~~~xml
<dependency>
    <groupId>com.example.platform</groupId>
    <artifactId>inventory-service</artifactId>
    <version>1.8.0</version>
    <type>jar</type>
    <classifier>stubs</classifier>
    <scope>test</scope>
</dependency>
~~~

This is an example of full Maven dependency coordinates for a stub JAR. **Not every project needs to declare this dependency directly**: Stub Runner can resolve the artifact on its own using `ids` and repository configuration. The example distinguishes the concepts rather than imposing a single integration style.

## 10. Spring Cloud Contract Stub Runner `ids` syntax

When using Stub Runner, a common pattern is:

`group:artifact:version:classifier:port`

Example:

`com.example.platform:inventory-service:1.8.0:stubs:8085`

Decoding:

| Position | Value | Meaning |
|---|---|---|
| 1 | `com.example.platform` | Group |
| 2 | `inventory-service` | Artifact |
| 3 | `1.8.0` | Version |
| 4 | `stubs` | Classifier |
| 5 | `8085` | WireMock stub server HTTP port |

**Key point:** the first four positions select the artifact; the fifth position controls running the stub. Port **is not part of Maven GAVC**, does not alter the JAR filename, and does not require publishing a new artifact for each port.

Some Stub Runner versions let you omit the port or specify a special value for dynamic port allocation. Exact rules and special values depend on version/configuration. When teaching or setting up for the first time, use an explicit **five-part example** and verify the format supported by your running version.

## 11. Example of multiple `ids` in one consumer

Suppose `order-service` needs to simulate two providers:

~~~text
Inventory:
  com.example.platform:inventory-service:1.8.0:stubs:8085

Payments:
  com.example.billing:payment-service:3.2.1:stubs:8086
~~~

The two stub servers listen on different ports, and their Maven coordinates differ regardless of port changes.

Do not write:

~~~text
com.example.platform:inventory-service:8085:stubs:1.8.0
~~~

because that places `8085` in the version slot and `1.8.0` in the port slot. Always read left-to-right according to the fixed schema.

### Same provider, multiple consumer test suites

Both `order-service` and `checkout-service` can download:

`com.example.platform:inventory-service:1.8.0:stubs`

while running on different ports in their respective test processes. Port is a test runtime constraint, not part of artifact identity.

## 12. Configuring with `@AutoConfigureStubRunner`

In a Spring Boot consumer integration test, you can use the annotation:

~~~java
@SpringBootTest
@AutoConfigureStubRunner(
    ids = {
        "com.example.platform:inventory-service:1.8.0:stubs:8085"
    },
    stubsMode = StubRunnerProperties.StubsMode.LOCAL
)
class OrderInventoryClientContractTest {

    @Test
    void readsInventoryFromProviderStub() {
        // Call order-service's real HTTP client against stub port 8085.
        // Assert the response was deserialized properly by the client.
    }
}
~~~

In this example:

1. The consumer Spring test context starts.
2. Stub Runner reads `ids` and locates the matching stub artifact.
3. `LOCAL` points to the local artifact repository per the supported workflow.
4. The stub server serves mappings from the JAR on port `8085`.
5. The consumer HTTP client sends requests to the stub URL and asserts results.

This is an **illustrative skeleton**, not a complete test. The project must declare the right Spring Cloud Contract Stub Runner dependency version, import the appropriate annotation/enum, configure the client base URL, and ensure the artifact exists in the local repository.

### Do not use Stub Runner to verify provider implementations

Stub Runner starts **stubs** for consumer tests. Real provider implementations must be checked using generated provider tests or the corresponding verification workflow before stub artifacts are published.

## 13. Configuring with Spring properties

Instead of hardcoding `ids` in test annotations, many workflows use application properties/YAML in a test profile:

~~~yaml
stubrunner:
  ids:
    - com.example.platform:inventory-service:1.8.0:stubs:8085
    - com.example.billing:payment-service:3.2.1:stubs:8086
  stubs-mode: LOCAL
~~~

This is a typical configuration; verify exact property names and enum/casing with your Spring Cloud Contract version. The test profile must target CI/test environments only; do not put `stubs-mode` or test addresses into production config unless explicitly needed.

To swap versions without editing test sources, CI can pass property/environment overrides per project workflow. However, record the **final resolved version** in reports so you know which artifact the consumer tests actually used.

### Prefer a single source of configuration

Avoid specifying fixed `ids` on the annotation while simultaneously passing a completely different `stubrunner.ids` list via test properties unless you know the exact precedence rules. If both apply, tests may not load the expected artifact.

## 14. When you do not want a fixed port

Fixed ports keep examples easy to read, but when multiple test suites run in parallel, `8085` may already be bound.

Some Stub Runner versions support dynamic port allocation, typically by omitting the port or passing a special port value per version convention. With that setup, consumer tests must **retrieve the actual URL from Stub Runner** instead of hardcoding `localhost:8085`.

Conceptual example using `StubFinder`:

~~~java
@Autowired
StubFinder stubFinder;

@Test
void resolvesInventoryStubUrl() {
    URL inventoryUrl = stubFinder.findStubUrl(
        "com.example.platform", "inventory-service"
    );
    assertThat(inventoryUrl).isNotNull();
}
~~~

Verify API/return types and imports against your actual Stub Runner version. `StubFinder` helps client tests locate a running stub; it does not replace the group/artifact/version/classifier coordinates needed to fetch the artifact.

### Key distinction

~~~text
Artifact identity:
  com.example.platform:inventory-service:1.8.0:stubs

Runtime address:
  http://localhost:8085
  or http://localhost:<runner-assigned port>
~~~

Never let production clients call stub addresses on their own. Only override base URLs in the test context, and if multiple consumer tests run in parallel, ensure each test cannot be misrouted to another suite's stub.

## 15. `LOCAL`: fetching stubs from the local Maven repository

In LOCAL mode, Stub Runner typically resolves artifacts from the local Maven repository or configured local source. Example:

~~~text
Local repository:
  ~/.m2/repository/com/example/platform/
    inventory-service/1.8.0/
      inventory-service-1.8.0-stubs.jar

Consumer test:
  ids = com.example.platform:inventory-service:1.8.0:stubs:8085
  stubsMode = LOCAL
~~~

Local development workflow:

1. Provider creates source contracts and generates provider tests.
2. Provider tests pass against the real implementation.
3. Provider build creates the stub JAR with classifier `stubs`.
4. Artifact is installed into the local repository via an appropriate build workflow.
5. Consumer test uses GAVC coordinates to load stubs from the local repository.

Example command a provider build **might** run:

~~~bash
./mvnw clean install
~~~

This command only illustrates the build flow and **is not executed in this lesson**. Confirm the Spring Cloud Contract Maven plugin is configured properly and the lifecycle actually builds/installs the stub JAR. Not every `install` command on every project produces the classifier artifact if the plugin is disabled.

### Common pitfall

The local repository on a **developer's laptop** is not the local repository inside a **CI container**. A test passing on a laptop because an old JAR sits in `~/.m2` does not guarantee CI has that artifact. For reproducible tests, use a remote artifact repository or controlled local artifact preparation.

## 16. `REMOTE`: fetching stubs from an artifact repository

In REMOTE mode, Stub Runner can fetch stub artifacts from a configured Maven-compatible repository:

~~~yaml
stubrunner:
  ids:
    - com.example.platform:inventory-service:1.8.0:stubs:8085
  stubs-mode: REMOTE
  repository-root: https://artifacts.example.invalid/repository/releases
~~~

The URL is an illustrative placeholder, not a real endpoint. Exact property names and credential declarations depend on Spring Cloud Contract version, artifact resolver, and repository policy.

Workflow:

1. Provider pipeline runs generated provider tests.
2. On pass, build produces `inventory-service-1.8.0-stubs.jar`.
3. Pipeline publishes the artifact to a properly secured Maven repository.
4. Consumer CI runs Stub Runner in REMOTE mode.
5. Stub Runner uses GAVC coordinates to find and download the right JAR.
6. Stub server starts from mappings; consumer test invokes client and asserts behavior.

### Do not hardcode credentials

Never commit tokens, usernames/passwords, or URLs containing secrets into `application-test.yml`. Configure authentication via CI secret stores, Maven settings, or mechanisms supported by the resolver. Use HTTPS and minimum read-only permissions for consumer CI.

For internal repositories requiring authentication, 401/403 errors do not mean the artifact is missing. Distinguish permission errors from coordinate errors and network errors.

## 17. Comparing LOCAL, REMOTE, and other loading modes

| Approach | Source | When appropriate | Limitations |
|---|---|---|---|
| `LOCAL` | Local Maven/artifact repository | Fast dev iteration, testing freshly built artifacts | Risk of stale artifacts; CI containers have isolated caches |
| `REMOTE` | Maven-compatible artifact repository | Multi-repo CI, cross-team sharing | Depends on network, credentials, and artifact publication |
| Classpath/file-based modes (if version-supported) | Resources on test classpath or configured path | Tests independent of remote repos | Syntax/capabilities vary by version; may not use GAVC identically |

Do not infer the mode from GAVC coordinates. **Mode states where to fetch from; coordinates state which artifact to fetch.**

A test using the same GAVC yet switching from LOCAL to REMOTE may receive different contents if the repository allows snapshot overwrites. Strict version and cache management is therefore essential.

## 18. Building a stub JAR with Spring Cloud Contract

In a Spring Boot provider keeping contracts under:

`src/test/resources/contracts`

the build plugin can normally:

1. Read Groovy/YAML DSL.
2. Generate provider-side tests.
3. Use a test base class/fixture to verify HTTP behavior.
4. Generate stub mappings.
5. Package a stub JAR with classifier `stubs` for publishing.

Example source layout:

~~~text
inventory-service/
├── pom.xml
├── src/main/java/...
├── src/test/java/.../ContractTestBase.java
└── src/test/resources/contracts/
    └── order-service/
        └── inventory/
            ├── get_existing_200.groovy
            └── get_missing_404.groovy
~~~

A stub JAR may store WireMock mapping resources and contract resources under SCC's `META-INF/...` convention. Exact paths inside the JAR depend on plugin/version and configuration, so do not guess solely from source filenames.

**A JAR with the right name does not guarantee valid contracts.** Provider generated tests must run against the real implementation, and consumer tests must read stub mappings matching the published version.

## 19. Maven stub classifier vs. regular test dependencies

A common misconception:

> "I already declared a dependency on `inventory-service`, so Stub Runner will have the stubs."

Not necessarily. Maven artifact:

`com.example.platform:inventory-service:1.8.0`

is normally the application/library artifact without a classifier. Artifact:

`com.example.platform:inventory-service:1.8.0:stubs`

is the variant required by Stub Runner.

A Maven consumer might use a test-scoped dependency:

~~~xml
<dependency>
    <groupId>com.example.platform</groupId>
    <artifactId>inventory-service</artifactId>
    <version>1.8.0</version>
    <classifier>stubs</classifier>
    <type>jar</type>
    <scope>test</scope>
</dependency>
~~~

However, if Stub Runner resolves artifacts itself in REMOTE mode, adding a direct dependency may be unnecessary and can needlessly place the entire stub JAR on the classpath. Pick **one clear resolution workflow** and know where stubs actually come from.

## 20. Gradle notation and Stub Runner IDs are not identical

Gradle has its own dependency notation. For example, a Gradle project needing the variant with classifier `stubs`:

~~~groovy
dependencies {
    testImplementation(
        "com.example.platform:inventory-service:1.8.0:stubs"
    )
}
~~~

This illustrates common dependency notation; how Gradle resolves artifacts/classifiers, metadata, and variant-aware resolution may differ by plugin/publication, so verify in your actual project.

**Do not confuse**:

~~~text
Gradle dependency notation:
  group:artifact:version:classifier

Stub Runner ids notation:
  group:artifact:version:classifier:port
~~~

The final component `8085` in Stub Runner `ids` is a port—not a JAR type, Maven packaging, or Gradle variant.

## 21. Pinned versions and reproducibility

Consumer CI example:

~~~text
Run 101:
  order-service commit C120
  inventory-service stub 1.8.0
  test PASS

Run 102:
  order-service commit C120
  inventory-service stub 1.8.0
  test PASS
~~~

When artifact `1.8.0` is immutable, both test runs exercise the exact same stub behavior. Results still depend on test environment and code, of course, but pinning eliminates one major source of variance.

Conversely:

~~~text
Run 101:
  ids version = +
  resolved = 1.8.0

Run 102:
  ids version = +
  resolved = 1.9.0
~~~

Two runs may receive different stubs even when consumer source has not changed. Dynamic version selection can help test compatibility with newer providers, but **is unsuitable when you need to reproduce a failure reliably** without logging the resolved version.

### Recommended rules

- Release gates or regression suites requiring reproducibility: pin specific versions or immutable artifact digests/references if supported.
- Early experimentation with provider changes: snapshot/dynamic versions may be used, but mark runs as non-reproducible.
- On failure: log resolved group, artifact, version, classifier, and repository source.

## 22. Snapshots, releases, and cache hazards

Version `1.9.0-SNAPSHOT` may be republished repeatedly during development depending on repository policy. That helps consumers iterate quickly alongside changing providers, but introduces risks:

- Local Maven cache retains an outdated snapshot.
- CI pulls a newer snapshot while a laptop uses an older one.
- Same version string yet different JAR contents.
- A green pipeline becomes hard to reproduce hours later.

When using snapshots:

1. Record resolved artifact timestamps/build identifiers if supported by the repository.
2. Manage Maven update/cache policies.
3. Never treat mutable snapshots as accepted release evidence.
4. Switch to pinned artifact versions when preparing a release.

Even version `1.8.0` can be overwritten in a misconfigured repository. **Reproducibility requires both version pinning and a policy forbidding overwriting release artifacts.**

## 23. SemVer does not replace contract compatibility

Suppose:

~~~text
inventory-service 1.8.0:
  GET /v1/inventory/{sku} -> quantity: number

inventory-service 1.8.1:
  GET /v1/inventory/{sku} -> quantity: string
~~~

Even when only the patch version increases, a JSON type change can break consumers. A Stub Runner test only knows artifact `1.8.1` was downloaded and mocks the response in contract `1.8.1`; it does not automatically verify whether older consumers survive the change.

Your workflow needs:

- Consumer tests validating real clients.
- Provider tests verifying implementation compliance with contracts.
- Compatibility/deprecation policies governing whether breaking changes are allowed.
- CI selecting the right stub versions before release decisions.

Version numbers are metadata, **not proof of compatibility**.

## 24. Distinguish stub version from provider deployment version

Provider build P41 may produce stub artifact version `1.8.0` while production still runs P40. If consumer tests run against `1.8.0:stubs`, they test the client against **the simulated behavior of that artifact**, not necessarily the provider currently deployed.

A helpful tracking table:

| Concept | Example | Question answered |
|---|---|---|
| Stub artifact version | `1.8.0` | Which stub bundle did the consumer test load? |
| Provider commit/build | `P41` | Which implementation did provider tests verify? |
| Provider deployed version | `P40` | Which build is running in production? |
| API version | `v1` | Which endpoint/path contract version? |

If an organization needs release gates based on **currently deployed** versions, Stub Runner does not provide a deployment matrix like Pact Broker out of the box. Additional deployment metadata and controls are needed.

## 25. How does Stub Runner integrate with the consumer HTTP client?

A Spring Boot consumer normally configures its base URL:

~~~yaml
inventory:
  base-url: http://inventory-service.internal
~~~

In the test profile, the URL must be overridden with the stub server URL:

~~~text
http://localhost:8085
~~~

Real tests should not bypass the client by calling the Stub Runner URL directly and asserting raw bodies manually; they must call the consumer's **real HTTP client** to verify serialization/deserialization, headers, and response handling.

Illustrative code example:

~~~java
@SpringBootTest
@AutoConfigureStubRunner(
    ids = "com.example.platform:inventory-service:1.8.0:stubs:8085",
    stubsMode = StubRunnerProperties.StubsMode.LOCAL
)
class InventoryClientTest {

    @Autowired
    InventoryClient inventoryClient;

    @Test
    void readsAvailableQuantityFromStub() {
        InventoryView actual = inventoryClient.getInventory("SKU-42");

        assertThat(actual.sku()).isEqualTo("SKU-42");
        assertThat(actual.quantity()).isEqualTo(5);
        assertThat(actual.available()).isTrue();
    }
}
~~~

This is a skeleton; `InventoryClient`, `InventoryView`, imports, client URL override, and test dependencies must be provided in the project. Without configuring the client to point to the stub port, tests may call a live service or fail connection even after Stub Runner starts.

## 26. Stub Runner with multiple providers simultaneously

Example checkout flow calling inventory, pricing, and payment:

~~~yaml
stubrunner:
  ids:
    - com.example.platform:inventory-service:1.8.0:stubs:8085
    - com.example.pricing:pricing-service:2.4.0:stubs:8086
    - com.example.billing:payment-service:3.2.1:stubs:8087
  stubs-mode: REMOTE
  repository-root: https://artifacts.example.invalid/repository/releases
~~~

Points to control:

1. All provider names/artifact coordinates match published artifacts.
2. Each stub server gets a unique port within the same test process.
3. Consumer clients are configured to point to their respective servers.
4. When tests run in parallel, avoid fixed ports that collide on shared hosts.
5. Do not confuse stubs across providers when artifactIds match but groups differ.
6. Each provider version is recorded in test reports.

### Diagram

~~~mermaid
flowchart LR
    C["checkout-service consumer test"] --> I["inventory stub :8085"]
    C --> P["pricing stub :8086"]
    C --> B["payment stub :8087"]
    R["Artifact repository"] -->|GAVC inventory| I
    R -->|GAVC pricing| P
    R -->|GAVC payment| B
~~~

In the diagram, arrows from the repository represent Stub Runner downloading artifacts before starting servers; the repository is **not a business HTTP service**.

## 27. Right GAVC, yet Stub Runner fails: error classification

| Symptom | Possible cause | What to check |
|---|---|---|
| Artifact not found | Wrong group/artifact/version | Compare coordinates with published artifacts |
| `-stubs.jar` not found | Wrong classifier or provider didn't publish attached artifact | Check stub classifier publication |
| Wrongly fetched application JAR | Omitted classifier or misconfigured resolver | Explicitly request classifier `stubs` |
| LOCAL works on machine A, fails CI | CI lacks local artifact | Publish REMOTE or populate local repo |
| HTTP 401/403 on download | Credentials or repository read permissions | Check secrets/scopes; don't blindly change versions |
| Repository timeout | DNS, proxy, TLS, network | Check endpoints/network policies |
| Snapshot not updating | Maven cache or update policy | Check resolved timestamps and cache |
| Port 8085 already in use | Another test suite on the same host | Choose another port or use dynamic ports |
| Stub server running, client gets connection refused | Client pointing to wrong URL/port | Check test client configuration |
| Stub returns 404 | Request doesn't match mapping | Inspect WireMock mappings and raw request |
| Stub returns stale response | Wrong artifact version or cache | Log resolved coordinates and checksum |
| JAR present, lacks expected mappings | Packaging/plugin/stub generation failure | Inspect artifact contents per build flow |
| Multiple providers confused | Colliding group or artifact conventions | Use full GAVC and validate URLs |

Never use an "artifact missing" error to conclude a provider API was deleted. It is a test dependency resolution or publication failure—check tooling layers first.

## 28. When a provider changes group or artifactId

Suppose a provider previously published:

`com.example.platform:inventory-service:1.8.0:stubs`

and after splitting modules now publishes:

`com.example.inventory:inventory-api-provider:1.9.0:stubs`

This changes artifact identity, not just version.

A migration plan needs:

1. Provider publishes the exact new coordinates.
2. Consumer CI updates group/artifact.
3. Verify the new version has the `stubs` classifier artifact.
4. Retain old artifacts per retention policy so branches needing rebuilds can still fetch them.
5. Verify both local and remote resolvers where applicable.
6. Run consumer tests against the new stub artifact.

Do not change the group simply because a Java package name changed if the actual Maven publication did not change.

## 29. What does the artifact JAR contain?

In an HTTP contract workflow, the stub JAR typically carries the WireMock mappings and response body resources. An illustrative layout:

~~~text
inventory-service-1.8.0-stubs.jar
└── META-INF/
    └── com.example.platform/
        └── inventory-service/
            └── 1.8.0/
                ├── mappings/
                │   ├── get_inventory_existing_200.json
                │   └── get_inventory_missing_404.json
                └── contracts/
                    └── ...
~~~

This is a logical example, not a guarantee of exact names/paths across every SCC version. Inspect actual build artifact layouts when debugging stub discovery errors.

Distinguish:

- **Groovy/YAML contracts:** source describing interactions.
- **WireMock stub mappings:** output enabling the stub server to return responses.
- **Stub JAR:** versioned bundle containing mappings/resources.
- **Stub Runner:** tool that loads the bundle and starts the HTTP stub server.

An empty or malformed JAR will not simulate behavior accurately even if Maven resolves coordinates cleanly.

## 30. Validating stub provision in provider CI

A provider pipeline can be structured as:

~~~mermaid
flowchart TD
    A["Checkout provider and SCC contracts"] --> B["Generate provider tests"]
    B --> C["Run provider tests against real implementation"]
    C --> D{"Verification pass?"}
    D -->|No| E["Fail, do not publish stub release"]
    D -->|Yes| F["Generate mappings and package stubs JAR"]
    F --> G["Verify GAVC, classifier, and artifact contents"]
    G --> H["Publish versioned artifact"]
    H --> I["Consumer CI resolves same coordinates"]
    I --> J["Stub Runner starts + consumer client tests"]
~~~

When artifacts are published, record:

~~~text
Group:      com.example.platform
Artifact:   inventory-service
Version:    1.8.0
Classifier: stubs
Type:       jar
Repository: corporate-releases
Commit:     provider-build-P41
~~~

Without the provider test step, stubs may simulate responses the current implementation does not deliver. Without artifact validation, consumers may be pointed to nonexistent coordinates.

## 31. Stub coordinates are a distribution contract between two repositories

In a model where provider and consumer have separate CI pipelines:

~~~text
Provider repository:
  contracts + implementation
  generated tests PASS
  publish com.example.platform:inventory-service:1.8.0:stubs

Consumer repository:
  Stub Runner resolves same GAVC
  client tests run against stub
  test report records selected version
~~~

Artifact coordinates form a **distribution interface**: the provider team commits that the artifact exists under a clear namespace/version; the consumer team knows what to fetch.

Maintain:

- Stable group/artifact identifiers.
- Versioning and retention policies.
- Consistent classifiers.
- Repository locations and read access.
- Release notes on contract behavior changes.
- Response procedures when stub publication or compatibility tests fail.

Do not depend on both repositories sharing Git branch names or build languages.

## 32. Distinguishing Stub Runner from Pact Broker

Spring Cloud Contract and Pact can coexist in a contract testing strategy, but their artifacts and resolvers differ.

| Aspect | SCC Stub Runner | Pact + Pact Broker |
|---|---|---|
| Primary input artifact | Stub JAR, typically classifier `stubs` | Pact JSON generated by consumer SDK |
| Common identifier | Maven GAVC | Consumer/provider pacticipants and versions |
| Storage | Maven-compatible artifact repository or other configured source | Pact Broker |
| Consumer test method | Stub Runner/WireMock serves HTTP stubs | Pact consumer test runs mock server from DSL |
| Provider test method | Generated provider tests from SCC DSL | Pact provider verification against implementation |
| Release evidence | Provider test results + separate artifact/deployment workflow | Broker verification matrix, deployment records, and `can-i-deploy` |

Do not pass:

`com.example.platform:inventory-service:1.8.0:stubs`

into Pact Broker as a consumer Pact version expecting the Broker to find a Maven artifact. Likewise, do not give Stub Runner a Pact Broker URL expecting it to automatically turn Pact JSON into a classifier JAR.

If a project uses both, clearly designate which boundaries use the SCC stub workflow and which use Pact.

## 33. Consumer-specific stub mappings and GAVC

A provider may maintain contracts for multiple consumers:

~~~text
contracts/
├── order-service/
│   └── inventory/get_existing_200.groovy
├── checkout-service/
│   └── inventory/get_reserved_200.groovy
└── warehouse-ui/
    └── inventory/get_summary_200.groovy
~~~

Normally, the stub JAR is still versioned by the provider artifact's GAVC. Some SCC workflows allow controlling/filtering stubs loaded by consumer convention, though filtering mechanisms depend on plugin/Stub Runner version.

Key distinction:

- Coordinates `com.example.platform:inventory-service:1.8.0:stubs` identify the **stub bundle**.
- Internal JAR paths or metadata may organize interactions by consumer.
- `ids` does not automatically turn every folder name inside a JAR into a separate artifact version.

If a consumer sees unexpected mappings or misses mappings, inspect both artifact identity and stub filtering policies. Never alter the group to fix folder selection bugs.

## 34. Stub Runner ports and parallel execution in CI

Artifact identity does not tie to a port:

~~~text
Job A:
  com.example.platform:inventory-service:1.8.0:stubs:8085

Job B:
  com.example.platform:inventory-service:1.8.0:stubs:8095
~~~

Two jobs can use the same artifact while listening on different ports. When running in isolated containers, they may even use the same port inside separate network namespaces; on a shared host, collisions can occur.

Strategies:

1. Assign separate fixed ports per provider within a suite.
2. Use dynamic ports if your Stub Runner version supports them and fetch actual URLs via API.
3. Run suites inside isolated containers/namespaces.
4. Never hardcode test URLs in production config.
5. For parallel tests, avoid sharing mutable stub state across suites needing independent scenarios.

"Address already in use" is a runtime port issue, unrelated to classifiers or Maven artifact publication.

## 35. Repository credentials and supply-chain hygiene

A stub artifact is a test pipeline dependency, so its provenance and integrity matter:

- Fetch only from organization-approved repositories.
- Use HTTPS and proper authentication.
- Never log tokens or write secrets into committed YAML.
- Pin versions or immutable artifacts when reproducibility is required.
- Retain checksums/signatures or provenance metadata where supported.
- Prevent arbitrary overwriting of release versions.
- Keep snapshot and release repositories separate.
- Grant publish permissions only to authorized provider CI jobs.

A tampered stubs JAR could cause consumer tests to turn falsely green or return responses that no longer match the provider. Good GAVC governance is also CI quality control.

## 36. End-to-end example from provider to consumer

Suppose provider `inventory-service` defines a contract:

~~~groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    description "Returns inventory for an existing SKU"

    request {
        method GET()
        url "/v1/inventory/SKU-42"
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
            sku: "SKU-42",
            available: true,
            quantity: 5
        )
    }
}
~~~

The file may reside at:

`src/test/resources/contracts/order-service/inventory/get_existing_200.groovy`

The provider build (per configured SCC plugin/version) generates provider tests and stubs. After verification passes, it publishes:

~~~text
group      com.example.platform
artifact   inventory-service
version    1.8.0
classifier stubs

filename   inventory-service-1.8.0-stubs.jar
~~~

Consumer `order-service` configures:

~~~yaml
stubrunner:
  ids:
    - com.example.platform:inventory-service:1.8.0:stubs:8085
  stubs-mode: REMOTE
  repository-root: https://artifacts.example.invalid/repository/releases
~~~

Consumer test executes:

~~~text
GET http://localhost:8085/v1/inventory/SKU-42

Expected:
  status = 200
  body.sku = SKU-42
  body.quantity = 5
  body.available = true
~~~

What the consumer should assert is that the data is read and handled properly by the **consumer's own client code**. Calling WireMock directly with an unrelated HTTP client only proves the stub server responds, not that consumer logic works.

## 37. Exercise 1: reading coordinates and predicting filenames

Given three identifiers:

~~~text
A. com.example.platform:inventory-service:1.8.0:stubs
B. com.example.billing:payment-service:3.2.1:stubs:8086
C. com.partner.shipping:shipping-api:0.4.0-SNAPSHOT:stubs:8090
~~~

Tasks:

1. Break down the group, artifact, version, and classifier of A.
2. Predict the Maven-convention stub JAR filename for A.
3. Explain whether component `8086` of B is published to the Maven repository.
4. Identify C's artifactId and whether it must match its service discovery name.
5. Analyze the risks of C using a snapshot in CI regression.
6. If B changes port `8086` to `8096`, does the provider need to rebuild the JAR? Why?

### Suggested answers

~~~text
A:
  group      = com.example.platform
  artifact   = inventory-service
  version    = 1.8.0
  classifier = stubs
  file       = inventory-service-1.8.0-stubs.jar

B:
  port = 8086, affects stub runtime only

C:
  artifactId = shipping-api
  version = 0.4.0-SNAPSHOT, requires cache/timestamp management
~~~

## 38. Exercise 2: diagnosing a stub resolution error

**Context:** Provider CI reports publishing `inventory-service-1.8.0-stubs.jar` to the Maven repository. The consumer configures:

~~~yaml
stubrunner:
  ids:
    - com.example.platform:inventory-service:1.8.0:tests:8085
  stubs-mode: REMOTE
  repository-root: https://artifacts.example.invalid/repository/releases
~~~

Consumer tests fail because the artifact cannot be found.

Answer:

1. Which part of the coordinates looks wrong?
2. Why are `tests` and `stubs` not equivalent?
3. Rewrite `ids` with the right classifier.
4. If fixing the classifier still yields 404, how should group/artifact/version and repository URL be checked?
5. If you receive 403 instead of 404, what should you check first?
6. If the artifact downloads yet the stub returns 404 for requests, is that still a GAVC resolution error or something else?

Hint: the `-stubs.jar` filename indicates the published classifier. Without evidence to the contrary, `tests` will never automatically resolve to `stubs`.

## 39. Exercise 3: designing reproducible consumer CI

**Context:** `checkout-service` depends on two providers:

~~~text
inventory-service 1.8.0
payment-service 3.2.1
~~~

Provider artifacts:

~~~text
com.example.platform:inventory-service:1.8.0:stubs
com.example.billing:payment-service:3.2.1:stubs
~~~

Tasks:

1. Write `stubrunner.ids` using two separate ports.
2. Choose LOCAL or REMOTE for a brand-new CI runner without a Maven cache.
3. Determine how to supply repository credentials without putting tokens in Git.
4. Explain how to record resolved stub versions in test reports.
5. Explain what to do if the inventory artifact exists while the payment artifact is not yet published.
6. Propose a strategy to prevent port collisions when running in parallel.
7. If you want to test inventory version `1.9.0-SNAPSHOT`, how do you separate the exploratory job from the release regression job?
8. Explain why passing Stub Runner tests do not sufficiently prove the currently deployed provider is compatible.

### Reference configuration

~~~yaml
stubrunner:
  ids:
    - com.example.platform:inventory-service:1.8.0:stubs:8085
    - com.example.billing:payment-service:3.2.1:stubs:8086
  stubs-mode: REMOTE
  repository-root: https://artifacts.example.invalid/repository/releases
~~~

This is an example configuration only. Actual resolution requires a reachable repository, valid credentials, existing artifacts, and a plugin/Stub Runner version supporting the chosen properties.

## 40. Implementation checklist

- [ ] Confirmed the exact group of the provider artifact publisher.
- [ ] ArtifactId matches the stub-publishing module, not merely repo/service name.
- [ ] Version is deliberately selected and appropriate for the test goal.
- [ ] Classifier is `stubs` or the actual classifier published.
- [ ] Classifier is not confused with JAR packaging/type.
- [ ] Port is not placed inside Maven artifact coordinates.
- [ ] Correct `group:artifact:version:classifier:port` order used for Stub Runner ids.
- [ ] LOCAL and REMOTE modes clearly distinguished.
- [ ] Remote repository URL and read access configured via secure secrets.
- [ ] `-stubs.jar` artifact exists and contains valid mappings/resources.
- [ ] Provider generated tests pass before publishing release stubs.
- [ ] Consumer client points to the right stub URL/port.
- [ ] Separate port or dynamic port strategy in place for parallel tests.
- [ ] Consumer tests exercise the consumer's real HTTP client.
- [ ] Test reports record resolved GAVC, repository, and provider build if available.
- [ ] SNAPSHOT/dynamic versions have cache controls and are isolated from regression gates.
- [ ] Release artifacts are protected against arbitrary overwrites.
- [ ] Stub coordinates are not confused with Pact Broker pacticipant/versions.
- [ ] When changing group/artifact, migration and retention plans protect old consumers.
- [ ] "Stub Runner starts" is never treated as proof that production providers are compatible.

## 41. Summary

**Stub group, artifact, version, and classifier coordinates** are the key enabling Spring Cloud Contract Stub Runner to find the exact stub bundle built and published by a provider. Group identifies the namespace, artifact identifies the publishing module, version picks the release, and classifier—normally `stubs`—separates the stub mappings JAR from the application JAR.

In Stub Runner configuration, the `group:artifact:version:classifier:port` form appends an HTTP port as a **runtime** parameter rather than part of the Maven artifact. LOCAL/REMOTE modes choose where resolution occurs; version pinning, repository credentials, and artifact immutability policies keep consumer CI reproducible.

Right coordinates are only the first step: the provider must verify its implementation with generated tests and publish a valid stub JAR, while the consumer must run its real client against the started stub server. When CI/CD records full GAVC, resolved versions, and test evidence, Java/Spring teams can develop independently while knowing precisely which contract and stub version each test run validates.
