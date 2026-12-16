# Verifying the Provider Before Publishing the Stub Artifact

In a Java/Spring system with multiple independently released applications, a **stub artifact** lets consumer teams test HTTP clients or message handlers without booting the real provider. With **Spring Cloud Contract (SCC)**, Groovy/YAML contracts can be used to generate both **provider verification tests** and **stub mappings/JARs**. These are two outputs from one source, yet they answer two different questions.

- **Stub generated successfully:** the build system produced simulated responses from the contract contents.
- **Provider verified successfully:** provider code actually executed and assertions on status, headers, body, or messages passed.
- **Stub published safely:** an artifact bound to a specific provider/contract version is uploaded to a repository only after verification and release controls pass.

If a team publishes stubs as soon as the generator emits mappings **before running provider tests**, consumers might receive a stub returning `201 Created` with compliant JSON while the real provider returns `200 OK`, omits `Location`, or changes the body structure. Green consumer tests then create a false sense of security.

This lesson belongs to the **Provider Test Generation** chapter of the practical contract testing module with Java/Spring, Pact, Pact Broker, and Spring Cloud Contract. The focus is designing a **"verify before publish" quality gate**: writing contracts, generating and running generated tests, managing test environments, generating stub artifacts, attaching versions/provenance, securing repositories, and handling CI failures. The workflow is contrasted with Pact Broker to show when to use provider verification results, when to use SCC stub JARs, and why they must never be conflated.

## 1. Two outputs from one contract source

Consider Order Service as consumer and Inventory Service as provider. Order Service wants to send:

```http
POST /api/reservations
Content-Type: application/json
Accept: application/json

{
  "orderId": "ord-test-801",
  "sku": "SKU-TEST-801",
  "quantity": 2
}
```

The provider commits to returning:

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /api/reservations/res-test-801

{
  "reservationId": "res-test-801",
  "status": "RESERVED"
}
```

SCC can use this contract to produce two artifacts:

| Output | Consumed by | Purpose |
|---|---|---|
| Generated provider test | Provider CI | Sends requests to implementation and asserts responses |
| Generated stub mapping | Stub Runner/WireMock and consumer CI | Simulates requests/responses for consumer tests |

Both artifacts reference the contract, yet **only generated tests executed against the provider implementation provide evidence that the provider satisfies the described interaction**.

A stub can effortlessly return valid JSON solely because that JSON was written into the contract; that does not require any controller to actually work.

## 2. Distinguishing generate, verify, package, and publish

Four verbs often get lumped together into the single word "build":

1. **Generate:** translate contract source into provider test code and/or stub mappings.
2. **Verify:** compile and **execute** provider tests against the appropriate implementation; all required assertions must pass.
3. **Package:** bundle stub mappings into a JAR or equivalent artifact with version/provenance.
4. **Publish:** upload the artifact to a repository accessible by consumer projects.

Some plugins can generate or package stubs in the build lifecycle without waiting for the entire test suite to pass. Therefore, configure an explicit **publication gate** rather than inferring "the plugin generated stubs, so verification passed."

```mermaid
flowchart TD
    A[Provider commit + contract source] --> B[Parse SCC Groovy/YAML]
    B --> C[Generate provider tests]
    C --> D[Compile generated tests]
    D --> E[Run against real provider boundary]
    E --> F{Required checks PASS?}
    F -->|No| X[Block publish and investigate]
    F -->|Yes| G[Package stub mappings/JAR]
    G --> H[Scan artifact + record provenance]
    H --> I{Release policy PASS?}
    I -->|No| X
    I -->|Yes| J[Publish immutable version]
    J --> K[Consumer CI downloads exact stub]
    K --> L[Run consumer client tests]
```

**Stub file creation** may occur before or alongside generated test execution depending on the plugin; the mandatory condition is **never publishing artifacts to consumers before verification passes and release gates complete**.

## 3. A complete contract to verify

Place the contract in the provider project, for example:

```text
inventory-service/
  src/
    main/
      java/com/example/inventory/
    test/
      java/com/example/inventory/contracts/
        ContractTestBase.java
      resources/contracts/
        reservations/
          createReservation.groovy
  build.gradle
```

Paths follow common conventions and can be configured differently in the plugin. Groovy contract:

```groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    description 'Create a reservation when stock is available'

    request {
        method POST()
        url '/api/reservations'

        headers {
            contentType(applicationJson())
            accept(applicationJson())
        }

        body(
            orderId: 'ord-test-801',
            sku: 'SKU-TEST-801',
            quantity: 2
        )
    }

    response {
        status CREATED()

        headers {
            contentType(applicationJson())
            header('Location',
                   '/api/reservations/res-test-801')
        }

        body(
            reservationId: 'res-test-801',
            status: 'RESERVED'
        )
    }
}
```

Contents use synthetic identifiers only. Never copy production requests, access tokens, emails, or real customer data into contracts: they can end up inside stub JARs, CI artifacts, repositories, and consumer caches.

### 3.1. Contracts describe both request and response

Generated tests use the `request` block to send HTTP POST. The `response` block verifies:

- HTTP status equals 201.
- `Content-Type` matches JSON.
- `Location` points to the committed URI.
- JSON contains `reservationId` and `status` per matching rules.

If the actual provider changes status 201 to 200, generated tests must fail. If the controller returns a different `Location` despite a valid body, tests must also catch it when the contract constrains the header.

Never verify only the body and claim HTTP compatibility.

## 4. What do generated provider tests actually execute?

From the contract above, SCC generates Java test code behaviorally equivalent to:

```java
// PSEUDOCODE illustrating logic; not byte-for-byte SCC output.

@Test
void shouldCreateReservation() {
    given()
        .contentType("application/json")
        .accept("application/json")
        .body("""
            {
              "orderId": "ord-test-801",
              "sku": "SKU-TEST-801",
              "quantity": 2
            }
            """)
    .when()
        .post("/api/reservations")
    .then()
        .statusCode(201)
        .header("Location",
                "/api/reservations/res-test-801")
        .body("reservationId", equalTo("res-test-801"))
        .body("status", equalTo("RESERVED"));
}
```

Actual code may use Rest Assured, RestAssuredMockMvc, WebTestClient, or another test driver depending on framework, test mode, and SCC version. This example clarifies the core idea: **execute request → observe real response → check against expectations**.

Three levels of success must be separated:

| Result | What it proves |
|---|---|
| Contract parse PASS | DSL is valid for the parser |
| Generated source compile PASS | Code/test dependencies align |
| Generated provider test PASS | Provider boundary satisfies executed assertions |

A pipeline running only parse/generate/compile while skipping test execution cannot be considered provider-verified.

## 5. Run against the provider implementation, not your own stub

A serious design flaw: provider verification sends requests to a WireMock stub generated from the same contract. The stub then returns every hardcoded value; the test merely verifies a copy of its own expectations.

Correct path:

```mermaid
flowchart LR
    A[Generated provider test] --> B[Spring HTTP boundary]
    B --> C[Controller and serializer]
    C --> D[Service and controlled fixtures]
    D --> E[Actual response]
    E --> A
```

Insufficient path:

```mermaid
flowchart LR
    A[Generated provider test] --> B[Stub server generated from same contract]
    B --> C[Hardcoded example response]
    C --> A
```

Out-of-boundary dependencies can be replaced with controlled fakes (e.g., an external payment gateway), yet controllers, routing, JSON serialization, validation, error mapping, and provider code under protection must run for real.

Never mock `ReservationController` or all of `ReservationService` to always return the exact JSON in the contract if the goal is guarding provider behavior.

## 6. Base test class connecting generated code to Spring Boot

SCC needs to know how to boot the provider boundary and prepare state. With Spring MVC/MockMvc, illustrative base class:

```java
package com.example.inventory.contracts;

import io.restassured.module.mockmvc.RestAssuredMockMvc;
import org.junit.jupiter.api.BeforeEach;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
public abstract class ContractTestBase {

    @Autowired
    private MockMvc mockMvc;

    @BeforeEach
    void configureMockMvc() {
        RestAssuredMockMvc.mockMvc(mockMvc);
    }
}
```

Generated tests can extend this class if the plugin is configured with the exact fully qualified name. Test drivers must match plugin configuration; WebFlux or real HTTP servers require different setup.

The base class ensures:

- The provider's Spring context initializes.
- A real HTTP boundary can accept requests.
- Dependencies/fixtures are injected.
- The test framework knows where to dispatch requests.
- Necessary preconditions are prepared before tests run.

Do not assume `@SpringBootTest` automatically verifies the full production stack: MockMvc does not test TLS, reverse proxies, DNS, or actual network deployments.

### 6.1. Example provider controller

```java
@RestController
@RequestMapping("/api/reservations")
class ReservationController {

    private final ReservationService reservationService;

    ReservationController(ReservationService reservationService) {
        this.reservationService = reservationService;
    }

    @PostMapping
    ResponseEntity<ReservationResponse> reserve(
            @RequestBody ReservationRequest request) {

        ReservationResponse result =
            reservationService.reserve(request);

        URI uri = URI.create(
            "/api/reservations/" + result.reservationId()
        );

        return ResponseEntity.created(uri).body(result);
    }
}
```

Generated tests observe the status/headers/body produced by Spring MVC and the controller. If the controller switches from `ResponseEntity.created` to `ResponseEntity.ok`, the 201 test fails even if the body serializes accurately.

## 7. Provider state must be independent and reproducible

A contract `GET /api/reservations/res-test-801` expecting status 200 is only valid when that reservation exists. A contract `GET /api/reservations/res-missing-801` expecting 404 is only valid when that record does not exist.

The generator does not create database state from business descriptions. The provider test environment must prepare state.

Example fixture seeding:

```java
@SpringBootTest
@AutoConfigureMockMvc
public abstract class ContractTestBase {

    @Autowired MockMvc mockMvc;
    @Autowired ReservationRepository repository;

    @BeforeEach
    void setUp() {
        // ONLY use an isolated/disposable test database.
        repository.deleteAll();

        repository.save(
            Reservation.reserved(
                "res-test-801",
                "ord-test-801",
                "SKU-TEST-801",
                2
            )
        );

        RestAssuredMockMvc.mockMvc(mockMvc);
    }
}
```

The `deleteAll()` example is suitable only when tests are isolated from all real environments and resets do not interfere with parallel tests. In larger systems, use test-specific schemas, transaction rollbacks, Testcontainers, or per-build namespaces.

Core requirements:

1. Data is synthetic; never copied from production.
2. Each test has explicit preconditions.
3. Test execution order does not alter outcomes.
4. Tests have deterministic cleanup/resets.
5. Parallel CI runs do not share mutable records.
6. Fixtures never send real emails, call real payment gateways, or trigger unintended side effects.

**A PASS in provider verification is trustworthy only when state is controlled.** Using a shared staging database with erratic data produces flaky failures or false passes.

## 8. Verifying the same boundary the stub promises to simulate

If stubs are published for Inventory Service's `/api/reservations`, generated provider tests must call the matching implementation—not a mock controller or an unrelated admin endpoint.

Clarify:

| Component | Verification question |
|---|---|
| Provider participant/service | Does the right service own the endpoint? |
| HTTP route | Do tests send the right method/path/query? |
| Request/response serialization | Is equivalent JSON/XML configuration used? |
| Error mapping | Are exception handlers loaded? |
| Security | Do test identities exercise the security boundary contracts protect? |
| Database/state | Do fixtures reflect scenario preconditions? |
| Version | Does the tested code match the commit about to be released? |

If tests call a pre-refactor controller while stubs describe a new API gateway, provider verification results may bear no relation to the artifact consumers use.

### 8.1. Bounded test doubles

Test doubles are reasonable for dependencies outside the current contract's scope, such as external notification gateways. Still, document every mock explicitly so no one assumes contract tests verified real networks, external authentication, or live transactions.

## 9. Verifying both happy paths and failure responses

Stubs simulating only success leave consumers blind to handling real errors. Provider verification before publication should include scenarios matching consumer needs.

Example:

| Situation | Request | Response to verify |
|---|---|---|
| Stock available | POST quantity 2 | 201, Location, JSON status RESERVED |
| Invalid quantity | POST quantity 0 | 400, code INVALID_QUANTITY |
| Out of stock | POST quantity 5 against low stock | 409, code INSUFFICIENT_STOCK |
| Reservation exists | GET by ID | 200, valid JSON |
| Not found | GET different ID | 404, code RESERVATION_NOT_FOUND |
| Successful cancel | DELETE by ID | 204, no body |

409 error contract:

```groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    description 'Reject reservation when stock is insufficient'

    request {
        method POST()
        url '/api/reservations'
        headers {
            contentType(applicationJson())
        }
        body(
            orderId: 'ord-test-802',
            sku: 'SKU-LOW-801',
            quantity: 5
        )
    }

    response {
        status 409
        headers {
            contentType(applicationJson())
        }
        body(
            code: 'INSUFFICIENT_STOCK',
            sku: 'SKU-LOW-801'
        )
    }
}
```

Provider tests need low-stock state for `SKU-LOW-801`. If the test base always seeds ample stock, 409 cannot happen. Prepare fixtures per case instead of editing expected responses to make tests pass.

## 10. Matchers: avoid locking down dynamic data

A provider generating a fresh ID per request might not return literal `res-test-801`. If the contract locks exact IDs, generated tests fail even when ID generation works properly.

Response bodies can be described using matchers:

```groovy
response {
    status CREATED()
    headers {
        contentType(applicationJson())
    }
    body(
        reservationId: 'res-test-801',
        status: 'RESERVED',
        quantity: 2
    )
    bodyMatchers {
        jsonPath('$.reservationId',
            byRegex('res-[A-Za-z0-9-]+'))
        jsonPath('$.status',
            byRegex('RESERVED'))
        jsonPath('$.quantity',
            byType())
    }
}
```

Examples inside artifacts remain synthetic IDs. Provider verification accepts IDs matching the format rule.

Yet avoid loosening matchers too far:

- `byType()` on `status` only requires a string, potentially accepting `ERROR` instead of `RESERVED`.
- Regex `.*` on IDs proves no format and could accept empty strings.
- Numeric type does not prove quantity is positive or equals requested quantity.
- Timestamp regex does not prove a valid time or timezone.

**Only replace exact matching with matchers when consumers genuinely accept a broader value domain.**

### 10.1. Stub examples and provider rules can differ

SCC Groovy DSL supports dynamic properties for responses along consumer/producer directions. Conceptual example:

```groovy
response {
    status CREATED()
    body(
        reservationId: $(
            consumer('res-test-801'),
            producer(regex('res-[A-Za-z0-9-]+'))
        ),
        status: 'RESERVED'
    )
}
```

Consumer-side stubs receive a stable example; provider tests verify the regex. Exact overloads of `$(...)`, `consumer(...)`, and `producer(...)` vary by version and DSL; `bodyMatchers` can be used when appropriate.

Never invert directions in responses or put real tokens into examples. If both stubs and verification share a wrong matching rule, **a single contract source** can still yield two matching wrong results.

## 11. Dynamic headers need calibrated verification

With HTTP 201, the `Location` header often carries a dynamic ID:

```http
Location: /api/reservations/res-abc123
```

If the contract hardcodes `Location` to `/api/reservations/res-test-801`, the provider fails whenever IDs vary. Options:

- Seed deterministic IDs in test environments if behavior permits.
- Use dynamic header matchers supported by your SCC version.
- Check appropriate path/format.
- Add an integration assertion for **consistency** between `Location` and the body ID.

A regex checking only `/api/reservations/res-...` could let `Location` point to a different ID than the body. If consumers follow `Location` for subsequent GETs, this relationship is critical.

Never strip a header from the contract merely because matching is tricky if it is a commitment consumers rely on.

## 12. Bodyless responses and asynchronous responses

Provider verification must also verify bodyless semantics.

Example DELETE returning 204:

```groovy
Contract.make {
    description 'Cancel an existing reservation'

    request {
        method DELETE()
        url '/api/reservations/res-test-801'
    }

    response {
        status NO_CONTENT()
    }
}
```

A stub returning 204 properly while the real provider returns JSON with status 200 can cause clients to invoke JSON parsers on the wrong branch. Do not lump `200` and `204` together simply because both indicate success.

Likewise, `202 Accepted` means the request was accepted for deferred processing; the response might hold an operation ID and `Location` for polling. Provider tests must verify the commitment at 202 return time, while completion events/polling are separate scenarios. Never use a 202 stub as evidence that async tasks always succeed.

## 13. How does Spring Cloud Contract generate tests before publishing?

A sound technical flow for a Spring Boot provider:

1. Check out **one provider source commit** and a pinned contract source revision.
2. Configure the SCC verifier plugin and dependencies compatible with Spring Boot/JDK.
3. Generator discovers Groovy/YAML files.
4. Generator emits Java test source.
5. Test compilation succeeds.
6. Test base sets up fixtures and boots the provider boundary.
7. Test runner executes all required generated tests.
8. Verify results, test counts, and absence of unauthorized skips.
9. Once verification passes, package the stub JAR from the exact same contract revision.
10. Scan the artifact and verify provenance/signatures/policy.
11. Publish **an immutable artifact version** to the repository.
12. Consumers download the exact version and run stub-based client tests.

Not all plugins enforce step 8→9 ordering. Stub outputs may be generated earlier; pipeline designers must guarantee **the publish step cannot run if provider verification is incomplete or failed**.

## 14. Gradle: foundational configuration in the provider project

Illustrative Gradle Groovy DSL structure:

```groovy
plugins {
    id 'java'
    id 'org.springframework.boot'
    id 'org.springframework.cloud.contract'
    id 'maven-publish'
}

dependencies {
    testImplementation(
        'org.springframework.cloud:spring-cloud-starter-contract-verifier'
    )
}

contracts {
    baseClassForTests =
        'com.example.inventory.contracts.ContractTestBase'
}
```

This is a **configuration skeleton**, not a complete project build file. Supply plugin versions, compatible Spring Cloud/Spring Boot dependency management, test drivers, repositories, and artifact publishing settings matching your actual toolchain.

Required items to confirm in the project:

- Contract root scanned by the plugin.
- Test base FQCN.
- Generated test source set.
- Test generation task and generated test execution task.
- Stub packaging task (commonly `verifierStubsJar` in the SCC Gradle plugin, though confirm per version).
- Task publishing the stub artifact to the Maven repository.
- Mandatory dependency between verification and publication.

### 14.1. Blocking publish when `check` has not passed

An illustrative Gradle pattern:

```groovy
// Illustrates ordering dependency only; does not replace publish config.
tasks.named('publish') {
    dependsOn tasks.named('check')
}
```

Safe only if:

1. `check` genuinely includes **generated provider tests** (not excluded/skipped).
2. The publish task actually used is `publish`; no alternate upload path bypasses it.
3. Other critical quality gates sit in the dependency chain.
4. Runners do not enable "ignore failures" on verification.
5. Jobs do not ship artifacts from another build's workspace/cache.

`mustRunAfter` only enforces order **if both tasks execute**; it does not make verification a required dependency. Publication gates require hard dependencies or CI stage gates.

Never assume `assemble` or `verifierStubsJar` proves `test` ran. Inspect the task graph for your project/version when configuring for real.

### 14.2. Two jobs can be safer than one long command

One option is separating a trusted pipeline:

```text
Job A: verify
  - checkout exact commit
  - resolve pinned toolchain
  - generate and compile provider tests
  - run required tests
  - emit verification evidence
  - fail on zero/ignored/skipped tests

Job B: publish
  - requires Job A successful result
  - consumes same immutable commit/build output
  - validate verification provenance
  - package/inspect stub JAR
  - publish with scoped credentials
```

Job B runs only when Job A succeeds. If Job B checks out a movable branch again or builds artifacts from different source, the gate no longer binds to the verified source. Pin commit SHAs and check digests.

## 15. Maven: verifying before deploying

With Maven, provider projects can use the SCC Maven plugin:

```xml
<build>
  <plugins>
    <plugin>
      <groupId>org.springframework.cloud</groupId>
      <artifactId>spring-cloud-contract-maven-plugin</artifactId>
      <extensions>true</extensions>
      <configuration>
        <baseClassForTests>
          com.example.inventory.contracts.ContractTestBase
        </baseClassForTests>
      </configuration>
    </plugin>
  </plugins>
</build>
```

And the required test dependency:

```xml
<dependency>
  <groupId>org.springframework.cloud</groupId>
  <artifactId>spring-cloud-starter-contract-verifier</artifactId>
  <scope>test</scope>
</dependency>
```

Plugin/dependency versions must be pinned or managed via an appropriate BOM/parent. Depending on the project, configure executions, test runner, and stub JAR attachment. Without version/management sections, this example is not a drop-in `pom.xml`.

Standard release flow:

```text
provider source + contracts
  → generate contract tests
  → test compilation
  → execute provider verification
  → verify build/release checks
  → package/attach stubs
  → deploy to artifact repository
```

A conceptual option:

```bash
# On a trusted build, with plugin/lifecycle configured:
mvn -B clean verify

# Only after verification and quality gates PASS:
mvn -B deploy
```

**Important note:** `mvn deploy` per Maven's lifecycle can rerun earlier phases depending on configuration; running two commands does not automatically guarantee atomicity if sources/parameters change between runs. Ensure identical commit, identical contracts, no skipped tests, and no publication before verification.

### 15.1. Configurations that nullify the gate

Audit to eliminate these cases:

- `-DskipTests`, `-Dmaven.test.skip=true`, or similar flags in release jobs.
- Surefire/Failsafe skipping generated classes due to naming/exclusion configs.
- Builds continuing despite test failures.
- Deploy goals invoked directly on artifacts packaged by unverified builds.
- Release profiles accidentally omitting contract verifier activation.
- Generator plugins finding zero contracts while builds pass green.
- Artifacts pulled from another commit's cache.

"Green CI job" alone is insufficient. You need evidence that **tests ran, covered the right scope, and passed**.

## 16. Verifying generated test coverage before publishing

A subtle failure: the provider stops reading contract sources due to a wrong directory, yet the build stays PASS with zero generated tests.

Set test-discovery gates:

- Expected list of contract files/interactions.
- Reasonable generated test count, never unexpectedly zero.
- Critical scenarios present.
- Require review if expected test count drops.
- Disallow silent test skips.
- Never treat an aggregate PASS from unrelated unit tests alone as sufficient.
- Archive generated test reports and contract revisions.

Example state that must be blocked:

```text
Contracts detected: 0
Generated provider tests: 0
Unit tests: 120 passed
Pipeline: green
```

Although unit tests are green, zero provider contract verification happened. Publication gates must fail or require explicit override if this module mandates contracts.

File count does not always equal generated method count: one contract file/format can hold multiple interactions. Base thresholds on the **set of scenarios needing protection**, not file count alone.

## 17. What must test reports prove?

A useful evidence record for stub publication includes:

| Field | Example | Purpose |
|---|---|---|
| Provider | `InventoryService` | Identifies the verified system |
| Provider commit | `4f2c301a...` | Source code executed |
| Contract revision | `82d9b17c...` | Source of expectations |
| Contract interactions | 6 | Count of discovered cases |
| Generated tests executed | 6 | Nothing skipped |
| Failed/skipped | 0/0 | Gate assurance |
| Test mode | MockMvc | Scope boundaries tested |
| Toolchain | JDK/SCC/Boot versions | Reproducibility |
| Artifact coordinates | `com.example:inventory-service:4f2c301a:stubs` | Consumers fetch exact build |
| Artifact digest | `sha256:...` | Tamper detection |
| Publish identity | `inventory-stub-publisher` | Ownership audit |

Never record secrets or PII in provenance. If using attestations/signing, signing private keys must be guarded in workload/key management services, never stored in source or artifacts.

### 17.1. Test result reports differ from publication reports

`Provider verification PASS` is a behavioral test outcome.
`Artifact published` is a repository operation outcome.

Both must be recorded clearly. For instance, if verification passes yet the repository is temporarily unavailable, the build has not finished publishing stubs. Conversely, a 201 Created from the repository API does not imply provider verification passed.

## 18. Immutable artifact versioning policy

Stub JARs should bind to a specific provider application version and contract revision. Example Maven coordinates:

```text
groupId   = com.example
artifactId= inventory-service
version   = 4f2c301a
classifier= stubs
extension = jar
```

Coordinates are typically referenced in Stub Runner as:

```text
com.example:inventory-service:4f2c301a:stubs
```

Coordinates are illustrative, not a live version. Semantic versions can be used with a stable release process; what matters is an **immutable version whose contents never change after publication**.

Why?

- Consumer builds running today and tomorrow download the identical stub.
- Contracts trace back to the verified provider source.
- Consumer/provider rollbacks never encounter silently mutated expectations.
- Artifact caches do not hold differing payloads under one version.
- Incident investigations can pinpoint exact artifact digests.

### 18.1. Limits of snapshots and `latest`

`SNAPSHOT` builds help during development yet usually allow content overrides under the same logical version. Never use dynamic `latest` as a release gate when reproducibility matters. For production/releases, pin exact artifact versions and record digests.

If editing contracts while keeping the same provider version, consider cutting a new release build/version instead of overwriting old stubs.

## 19. Keeping stubs and verification on the same contract revision

A dangerous drift:

1. Provider CI verifies `createReservation.groovy` at commit A.
2. Contract is edited at commit B.
3. Publish job generates stubs from commit B while attaching verification reports from A.
4. Consumers receive new stubs that the provider was never verified against.

How to prevent:

- Use immutable commit SHAs instead of floating branches in release pipelines.
- Generate provider tests and stub mappings from the **exact same contract source revision**.
- Pin plugin/toolchain versions.
- Embed contract revision into artifact provenance.
- Check source or generated output checksums/digests before publishing.
- Never accept "verification passed" from a build mismatched with the provider commit.
- Never build from untrusted/fork PRs and publish via privileged jobs without checking provenance.

If contracts live in a separate repository, pin that repository's revision alongside the provider revision. Both are inputs to verification evidence.

## 20. Using stub JARs in consumer CI after publication

Consumer Order Service can use Spring Cloud Contract Stub Runner:

```java
@SpringBootTest
@AutoConfigureStubRunner(
    ids = "com.example:inventory-service:4f2c301a:stubs",
    stubsMode = StubRunnerProperties.StubsMode.REMOTE
)
class InventoryClientIntegrationTest {

    // Call the real InventoryHttpClient against the stub server.
    // Assert status/headers/body are handled properly.
}
```

This is illustrative code: projects need Stub Runner dependencies and repository config. Do not assume an annotation automatically configures the HTTP client's base URL; wire the client to the stub port supplied by the runner.

Consumer tests should verify:

1. The client builds the exact request method/path/headers/body.
2. 201 responses parse into reservation IDs.
3. `Location` headers are consumed if the client relies on them.
4. 400/409 error responses map to appropriate domain exceptions.
5. 204 responses are not parsed as JSON.
6. Retry semantics do not cause duplicate side effects.

**Passing consumer stub tests do not replace provider verification**. Value comes from consumers using stubs generated from contracts the provider implementation proved it satisfies.

## 21. Trust boundary: who may publish stub artifacts?

A provider build can trigger from various sources:

| Source | Generated/tested? | Allowed to publish release stubs? |
|---|---|---|
| Developer local | Yes | Usually no |
| Fork pull request | Yes, without trusted secrets | No |
| Unmerged internal PR | Yes | Usually not to release repository |
| Protected main/release branch | Yes | Yes, after verification and policy gates |
| Manual release job | Yes/verify evidence | Yes, after approval if policy requires |
| Nightly experiment | Yes | May publish snapshots to isolated namespace, not release |

If CI exposes artifact repository write tokens to untrusted PRs, PRs can alter build scripts to exfiltrate tokens or publish rogue artifacts. Grant write credentials solely to trusted release jobs.

Separate permissions:

- Consumer CI: read-only artifact access.
- Provider verification CI: read contracts/dependencies; does not inherently need write.
- Stub publication job: write scoped to exact namespace/group.
- Repository administrator: separate management permissions.

## 22. CI secrets and artifact repository credentials

Never hardcode repository tokens in `build.gradle`, `pom.xml`, Groovy/YAML contracts, or stub JARs.

Gradle can read credentials from environment variables:

```groovy
publishing {
    repositories {
        maven {
            name = 'contracts'
            url = uri(
                'https://artifacts.example.test/repository/contracts'
            )
            credentials {
                username = providers
                    .environmentVariable('ARTIFACT_REPO_USER')
                    .orNull
                password = providers
                    .environmentVariable('ARTIFACT_REPO_TOKEN')
                    .orNull
            }
        }
    }
}
```

This illustrates repository credentials only; projects must configure publication containing the stub artifact at exact coordinates. Never print `ARTIFACT_REPO_TOKEN` or dump environment variables.

Maven can receive credentials via CI-generated ephemeral `settings.xml`. Server IDs must match repository configs. Never commit rendered settings files containing real tokens.

Prefer short-lived credentials/OIDC workload identities when supported by the repository. If static tokens are unavoidable, scope permissions, limit lifetime, and enforce rotation/revocation.

## 23. Scanning stub artifacts before publishing

Stub JARs may contain:

- WireMock stub mappings.
- Example HTTP request/response bodies.
- Headers.
- Contract-related metadata.
- Endpoint names, fields, and internal business codes.

Even when generated provider tests pass, artifacts can still violate data policies.

Pre-publish checks:

- No API keys, tokens, passwords, or private keys.
- No PII or copies of production traffic.
- No sensitive internal endpoints outside allowed sharing scope.
- No accidental inclusion of test reports or CI environment dumps.
- Archive structure contains required mappings/fixtures.
- Coordinates/version/digest match release metadata.
- Artifact comes from the exact verified contract revision.
- No stray files from a polluted build workspace.

Secret scanners can trigger false positives; keep allowlists narrow and reviewed. Never disable scanners repo-wide because of an inert placeholder like `Bearer contract-test-token`.

## 24. Broker security and artifact repository security are separate concerns

If the system uses Pact Broker alongside SCC, distinguish:

| Component | Stores/handles | Related gate |
|---|---|---|
| SCC contract source | Groovy/YAML in provider or contract repo | Source review/versioning |
| SCC verifier result | Test reports from generated provider tests | Provider implementation PASS |
| SCC stub artifact | WireMock mappings/JAR | Publish after verify and policy gates |
| Pact Broker | Pact content, participant versions, verification/deployment metadata | `can-i-deploy` when evidence suffices |
| Artifact repository | Stub JARs and coordinates/digests | Read/write permissions, immutable versions |

Pact Broker does not automatically know SCC generated tests passed simply because Maven publish succeeded. Conversely, a `can-i-deploy` PASS based on Pact interactions does not prove all SCC stub contracts were verified if those contracts sit outside the Pact workflow.

When using both, define the **authoritative source** and how deployment gates combine. Never create a "contracts green" label that hides an unexecuted branch.

## 25. Comparing SCC and Pact pre-release workflows

The two ecosystems share evidence differently:

```mermaid
flowchart TD
    subgraph SCC
      S1[SCC contract source] --> S2[Generated provider tests]
      S1 --> S3[Generated stubs]
      S2 --> S4[Provider verification]
      S4 --> S5{PASS?}
      S5 -->|Yes| S6[Publish immutable stub JAR]
      S3 --> S6
    end
    subgraph Pact
      P1[Consumer test] --> P2[Pact JSON]
      P2 --> P3[Pact Broker]
      P3 --> P4[Provider verifier]
      P4 --> P5[Publish verification result]
      P5 --> P6[Compatibility check]
    end
```

Pact provider verification typically runs a verifier reading Pact JSON; it **does not by default generate Java test sources per Pact** like SCC generated tests from DSL. The Broker can support selectors, pending/WIP pacts, verification results, and deployment gating, yet those mechanisms do not replace SCC's stub publication gate.

In SCC:

- Contract sources are managed by owners.
- Generated tests verify the provider.
- Stub artifacts are generated for consumer use.
- Artifact repositories store released stub versions.

In Pact:

- Consumers produce Pacts from consumer tests.
- Providers verify selected Pacts.
- The Broker stores verification results tied to application versions.
- Deployment pipelines can check `can-i-deploy`.

Both workflows can reduce breaking integrations as long as evidence is recorded from the right source.

## 26. What generated provider tests do not guarantee

A passing provider contract test has a defined scope. It does not automatically guarantee:

- Production data shares identical shapes/states.
- Database migrations and indexing succeed.
- TLS/certificates, gateways, and reverse proxies work.
- OAuth token validation/authorization works if tests bypass security.
- The system handles production load/rate limits.
- Transactional outboxes or Kafka delivery operate properly.
- Retries, idempotency, and distributed failure handling work.
- Third-party dependencies remain compatible.
- Consumer runtimes have upgraded to the right stub version.
- All deployed application versions were evaluated.

Therefore, publication gates should combine necessary test layers: unit, generated contract tests, targeted integration tests, security tests, schema/message checks, and deployment compatibility gates.

Still, do not turn every stub artifact release into a sluggish full-system E2E run. Choose checks based on risk and ownership; keep provider contract verification as the minimum baseline for verified stubs.

## 27. Checking messaging contracts before publishing stubs

With Spring Cloud Contract, messaging contracts can describe payloads, headers, destinations, and triggers; generated provider tests need setup so producers emit matching messages.

Differences from HTTP:

- No HTTP 201 status or `Content-Type` header in responses.
- Message payloads, Kafka/AMQP headers, keys/destinations per contract.
- Must trigger producer flows or message publishers.
- Verification may depend on test binders/message verifiers/specific configs.
- Message stubs or trigger behaviors must match contracts.

Even when message tests pass, they do not prove broker delivery, ordering, partitioning, retries, DLQs, or exactly-once business effects. Those require separate integration tests.

The "verify before publish" rule still holds: **never place unverified message stub artifacts into release repositories** where consumers might assume real producers comply.

## 28. Implementing stage-based gates in CI/CD

A generalized pipeline can be designed as:

```yaml
# PSEUDOCODE: pipeline logic example, not YAML usable
# directly across all CI providers.
stages:
  - name: validate_contracts
    steps:
      - parse_groovy_yaml
      - ensure_expected_interactions_detected
  - name: provider_verification
    needs: [validate_contracts]
    steps:
      - generate_contract_tests
      - compile_provider_and_tests
      - execute_generated_tests_on_provider
      - assert_no_unexpected_skips
  - name: package_and_scan
    needs: [provider_verification]
    steps:
      - package_stubs_from_same_revision
      - scan_stub_jar_for_secrets_and_pii
      - compute_digest_and_provenance
  - name: publish_stubs
    needs: [package_and_scan]
    trusted_branch_only: true
    steps:
      - inject_scoped_artifact_write_identity
      - publish_immutable_stub_version
      - record_publication_evidence
```

In real CI, use your platform's exact dependency/condition mechanisms and secret stores, never running a publish job decoupled from verification state.

### 28.1. Gate failures must block publishing

Decision table:

| Provider tests | Artifact scan | Trust/approval | Publish? |
|---|---|---|---|
| PASS | PASS | Approved | Yes |
| FAIL | PASS | Approved | No |
| PASS | FAIL | Approved | No |
| PASS | PASS | Untrusted PR | No |
| SKIPPED | PASS | Approved | No |
| Unexpected zero generated tests | PASS | Approved | No |
| PASS yet different source revision | PASS | Approved | No |
| PASS from another build/version | PASS | Approved | No |
| PASS | PASS | Repository unavailable | Do not publish yet; safe retry per policy |

Never allow "continue on error" for provider verification when artifacts are about to be released as trustworthy stubs.

## 29. When are artifacts packaged yet not published?

During a build, the `package` step can produce a JAR in the workspace. That JAR remains a temporary build output and is not yet published.

Distinguish:

- **Local package:** file sitting in `build/` or `target/`.
- **CI artifact:** may be uploaded for debugging with separate permissions/retention.
- **Published stub release:** consumer projects can download via Maven coordinates.
- **Deployed provider:** binary running in an environment; not synonymous with a published stub.

If verification fails yet a job retains the JAR for debugging, never place that file in a release repository or mark it "verified." It may be stored in quarantined CI artifacts with appropriate retention and access controls if policy permits.

## 30. Handling provider mismatches before publishing

Example generated test failure:

```text
Expected HTTP status: 201
Actual HTTP status:   200

Expected Location: /api/reservations/res-test-801
Actual Location:   (missing)
```

Resolution workflow:

1. Confirm tests hit the exact provider commit, profile, and endpoint.
2. Check fixtures/preconditions were created successfully.
3. Inspect actual responses in redacted logs.
4. Compare controller/serializer against the contract.
5. Determine whether the contract reflects consumer requirements accurately or is stale.
6. If the implementation is wrong, fix the provider.
7. If the contract is wrong, consult owners and edit contract source via review.
8. Rerun provider verification; never reuse a PASS from an older build.
9. Repackage/republish with a new version once all gates pass.

Never edit generated Java tests to delete assertions. Never change status 201 to 200 merely because the controller currently returns 200 if clients still depend on `201`.

## 31. Separating parse, compile, execute, and publish failures

| Stage | Symptom | Common cause | Resolution |
|---|---|---|---|
| Parse | Fails to load Groovy/YAML | Syntax/DSL mismatch | Fix contract syntax per SCC version |
| Discovery | Zero tests | Wrong contract root/filter | Fix plugin config, fail if missing |
| Generate | Source not emitted | Wrong plugin task/extension | Check toolchain/task wiring |
| Compile | Base class not found | Missing package/dependency | Update test classpath/base FQCN |
| Execute | 404 instead of 200 | Missing provider state | Seed isolated test fixtures |
| Execute | 401/403 | Wrong security test identity | Configure matching test auth |
| Execute | 200 instead of 201 | Wrong controller response | Fix code or agreed contract |
| Execute | ID mismatch | Hardcoded literal for dynamic value | Use calibrated matcher |
| Execute | Flaky tests | Shared DB/clock/parallelism | Isolate state/time |
| Package | Missing stub mapping | Contract undetected/wrong classifier | Check package contents |
| Scan | Credentials/PII present | Production fixtures or leaked output | Block, handle as incident |
| Publish | 403 | Write identity lacks scope | Grant narrow permissions, not admin |
| Publish | 409 conflict | Version already exists | Never overwrite; bump version |
| Consumer | Stub not found | Wrong coordinates/version/repository | Check metadata and read access |

Never turn a publish error into a provider verification error: passing provider tests can coincide with a repository outage. Classify accurately to avoid changing unrelated contracts.

## 32. "False green" pipeline scenarios

### 32.1. Generated tests skipped

CI passes unit tests, never runs generated contract tests because the plugin task was excluded. Stub JAR still publishes.

**Fix:** require executed generated tests > 0 per contract scope; fail builds on unauthorized skips. Bind publication to concrete verification results.

### 32.2. Stubs uploaded before tests

CI invokes the publish task before running provider tests; later tests fail.

**Fix:** separate stages and dependency gates. Already-published bad artifacts must be handled per policy (quarantine/deprecate) since consumers may have pulled them.

### 32.3. Provider tests run against a mock controller

All generated tests pass because the test base returns hardcoded JSON. Production controller differs.

**Fix:** invoke the real HTTP boundary the stub promises; fake only intentional out-of-scope dependencies.

### 32.4. Contract source changes between verify and package

Verification uses commit A; artifact packages from commit B.

**Fix:** pin immutable revisions and verify provenance/digests. Never check out floating branches across jobs.

### 32.5. Old versions get overwritten

Stub release `1.2.0` gets republished with a different body.

**Fix:** enforce immutable repository policies; use new versions for new content. Track digests in audits.

### 32.6. Consumers use `latest`

Consumer CI pulls the newest snapshot regardless of deployed provider versions.

**Fix:** pin stub versions. Separate development snapshots from production/release gates.

### 32.7. Provider tests cover only happy paths

Provider POST succeeds with 201 properly, yet 409 errors turned into 500.

**Fix:** add contracts for error scenarios consumers rely on, alongside matching fixtures.

### 32.8. Repository tokens written into JARs/logs

Debug tasks print environment variables; CI uploads the whole workspace.

**Fix:** runtime secret injection, redaction, artifact allowlists, scanners, and revoke/rotate if exposed.

## 33. What if older consumers are still running?

Passing provider verification against a new contract does not guarantee all older consumer versions stay compatible.

Example:

- Consumer v1 expects field `reservationId`.
- Consumer v2 switches to `reservationKey`.
- Provider v3 returns only `reservationKey`.
- Generated tests from contract v2 pass.
- Consumer v1 is still deployed and will break.

Therefore, before publishing a "verified" stub, check policy:

1. Must the new contract stay compatible with deployed/released consumers?
2. Who owns the inventory of active consumer versions?
3. Do we run verification against older supported contracts?
4. Do we use Pact Broker selectors/deployment records for additional compatibility evidence?
5. When breaking changes occur, do we need expand-contract or API versioning?

SCC-only workflows need organizational compatibility/versioning governance. Pact Broker can help check published versions when interaction and deployment metadata are complete. Never let passing tests on a new contract erase obligations to older consumers.

### 33.1. "Verified stub" does not mean "safe to deploy everywhere"

A stub artifact may be accurately verified for provider build v3 yet still be unsafe to deploy v3 alongside all currently running consumers. **Artifact publish gates** and **deployment compatibility gates** are two distinct decisions. Record them separately.

## 34. Rollbacks: stub versions and provider runtimes must be tracked separately

Suppose provider v3 published stub v3 and deployed to production, then had to roll back to v2.

Actions needed:

- Confirm which provider version is **actually running** after rollback.
- Record deployment/rollback metadata accurately in your tracking system.
- Never alter already-published stub v3 contents.
- Consumer tests must target the stub version matching the provider version their release targets.
- If republishing artifacts is required, create a new version per policy instead of overwriting.
- Check contract compatibility of v2 against deployed consumers.
- Separate rolling back an application binary from "reverting" contract artifact versions.

If using Pact Broker, deployment records must reflect post-rollback runtime state; otherwise selectors and `can-i-deploy` evaluate running versions inaccurately.

## 35. Artifact integrity and supply-chain provenance

Beyond test results, stubs need provenance:

```text
provider: InventoryService
providerCommit: 4f2c301a...
contractRevision: 82d9b17c...
sccVersion: pinned compatible version
jdkVersion: pinned build JDK
testMode: MockMvc
providerVerification: PASSED
generatedTestsExecuted: 6
generatedTestsFailed: 0
stubCoordinates: com.example:inventory-service:4f2c301a:stubs
artifactDigest: sha256:<computed-digest>
publisherIdentity: inventory-stub-publisher
```

Values in this example are illustrative placeholders/metadata. Never record API keys, tokens, customer data, or private signing keys.

If your repository/pipeline supports checksums, signatures, or attestations, use them so consumers know artifacts came from trusted builds. However, signatures only verify origin/integrity; they **do not automatically prove provider verification** unless the release process binds test evidence.

## 36. Hands-on exercise: designing a gate for Inventory Service

A team maintains provider Inventory Service and consumer Order Service. Contract sources include:

```text
contracts/
  reservations/
    createReservation.groovy
    invalidQuantity.groovy
    insufficientStock.groovy
    getReservation.groovy
    reservationNotFound.groovy
    cancelReservation.groovy
```

Goal: publish the `inventory-service` stub JAR only if all required provider-generated tests pass.

### Step 1 — Define each interaction

For each contract, record method, path, request body, status, headers, body, matchers, and required fixtures.

| Contract | Fixture | Key response |
|---|---|---|
| createReservation | SKU in stock | 201, Location, JSON |
| invalidQuantity | Input quantity 0 | 400, code |
| insufficientStock | Low stock | 409, code |
| getReservation | ID exists | 200, JSON |
| reservationNotFound | ID absent | 404, code |
| cancelReservation | Reservation exists | 204, no body |

### Step 2 — Configure the test base

Use a Spring Boot test context and an isolated test database. Never mock controller responses. Configure test identities if APIs require authentication. Never put secrets into contracts.

### Step 3 — Run generated provider tests in the build

Ensure the generator discovers all six interactions, and generated tests compile and execute against the right implementation. If more than six methods are generated due to DSL format, verify against the interaction inventory.

### Step 4 — Inject a test failure

In a dev environment, simulate a code change returning 200 instead of 201 on POST. Expected outcome: the generated test for `createReservation` fails and the publication gate does not run.

No need to actually deploy or publish broken artifacts to test this mechanism.

### Step 5 — Set up CI gates

The publish job must depend on verification PASS, artifact scan PASS, and trusted release identity. Provide no bypass when generated tests are skipped or counts drop unexpectedly.

### Step 6 — Publish an immutable version

Bind provider commit and contract revision. Never overwrite artifacts under the same version. Archive checksums/provenance.

### Step 7 — Consumer tests

Order Service downloads the exact stub version. The real HTTP client sends requests to Stub Runner; the client reads 201/Location/body and handles 400/409/404/204.

### Step 8 — Record evidence

Store test reports, contract revision, provider version, artifact coordinates, digest, and publication timestamp; store zero credentials.

### Passing criteria

- Provider-generated tests executed, not merely generated.
- All required interactions passed.
- Wrong status/headers/body fail the gate.
- Untrusted PRs cannot publish.
- Artifacts come from the exact contract revision verified.
- Stub versions are immutable and pinnable by consumers.
- Generated mappings/CI artifacts hold no PII or secrets.
- If the repository is unavailable, report accurately: "verification PASS, publication unsuccessful."
- Rollbacks/deployments are managed separately from stub publication.

## 37. Checklist before publishing the stub artifact

- [ ] Provider, consumer, contract owner, and boundary are clearly defined.
- [ ] Contract sources have immutable versions/revisions.
- [ ] Request method/path/query/headers/body reflect consumer expectations.
- [ ] Response status/headers/body and business error semantics are protected.
- [ ] Matchers are not overly broad; dynamic fields have matching rules.
- [ ] Provider state is prepared with independent synthetic fixtures.
- [ ] Generated tests invoke the real implementation of the boundary under verification.
- [ ] Base test class and test mode match the SCC/Boot stack.
- [ ] Parsing and test generation pass.
- [ ] Generated test sources compile cleanly.
- [ ] Generated tests actually execute.
- [ ] Test discovery/count is neither unexpectedly zero nor reduced.
- [ ] Zero skipped/ignored failures violating policy.
- [ ] Provider verification passes for the exact provider commit.
- [ ] Required HTTP success/error/bodyless scenarios are all tested.
- [ ] Supplementary security/integration checks ran per release policy.
- [ ] Stub mappings/JARs are generated from the exact verified contract revision.
- [ ] Artifact versions are never reused with different contents.
- [ ] Artifact digests and provenance are recorded.
- [ ] Zero tokens, passwords, private keys, or PII exist in contracts/stubs/reports.
- [ ] Artifact scans and access policies pass.
- [ ] Publication jobs run solely from trusted branch/release contexts.
- [ ] Repository publisher identity holds least-privilege write access.
- [ ] Consumer identity holds read-only access.
- [ ] Never publish if verification FAILED, SKIPPED, or evidence is missing.
- [ ] Stub artifact publish failures are reported separately from test failures.
- [ ] Consumers pin exact stub versions and test real HTTP clients.
- [ ] Broker/Pact workflows, if present, are cross-checked rather than conflated with SCC.
- [ ] Older/deployed consumer versions are evaluated at compatibility gates.
- [ ] Owners/runbooks exist for mismatches, version conflicts, and rollbacks.
- [ ] Release evidence records zero raw credentials.
- [ ] Never use `latest`/floating versions for critical deployment gates.

## 38. Conclusion: a publication gate is a verifiable commitment

Spring Cloud Contract enables one Groovy/YAML contract to generate **generated provider tests** and **stub mappings**. However, generating stubs does not prove the provider implementation returns the right status, headers, body, or messages. Thus, a reliable workflow must cleanly separate **generate → execute verification → evaluate release policy → package/inspect → publish**.

A stub artifact should be published as verified only when required tests **actually execute and pass on the exact provider commit**, using isolated data, meaningful matchers, unskipped test outcomes, and artifacts built from the exact contract revision. Thereafter, artifacts require immutable versions, provenance/digests, scoped repository permissions, and protected CI secrets. Only then can consumers download pinned stubs for independent development without mistaking simulated responses for provider runtime proof.

**Key takeaway:** *publishing stubs* is distribution; *provider verification* is execution evidence. Only when publication gates bind both with identical source, contract revision, and test results does contract testing help Java/Spring teams catch integration-breaking changes **before** release, instead of distributing untested assumptions.
