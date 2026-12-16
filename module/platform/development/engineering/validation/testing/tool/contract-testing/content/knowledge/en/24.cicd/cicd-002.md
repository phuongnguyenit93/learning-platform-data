# Provider Pipeline: Fetching Contracts, Verifying, and Publishing Results

## 1. Role of the provider pipeline

In consumer-driven contract testing with Pact, the consumer and provider have separate pipelines. The consumer pipeline runs client tests to generate a Pact and publishes the contract to the Pact Broker. The provider pipeline is responsible for **fetching relevant Pacts from the Broker, verifying them against the implementation being built, and publishing verification results**.

For example, `order-service` calls `inventory-service`:

~~~text
order-service (consumer)
  - runs Pact JVM consumer tests
  - publishes Pact C120 to Pact Broker

inventory-service (provider)
  - builds provider P41
  - fetches Pacts of relevant consumers
  - starts Spring Boot provider and test dependencies
  - verifies each interaction
  - publishes verification result for provider P41
~~~

The provider pipeline does not merely check whether the application starts up. It confirms whether the current implementation satisfies the requests/responses that consumers have published. When the provider changes an endpoint, status code, header, or schema, the pipeline can detect mismatches before release.

In the `ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING` module, this workflow connects Pact JVM, Pact Broker, and Spring/Spring Boot with CI/CD. Key skills include selecting the right consumer contracts, isolating provider state, accurately identifying provider version/branch, and storing reliable results for release gates to consume.

## 2. What inputs does the provider pipeline receive?

A provider verification run requires at least the following inputs:

| Input | Source | Purpose |
|---|---|---|
| Provider name | Pact/JUnit configuration | Identifies the pacticipant, e.g., `inventory-service` |
| Provider version | Commit SHA or build/artifact ID | Associates results with the exact build |
| Provider branch | Metadata from CI/Git | Supports branch-aware selectors |
| Pact Broker URL | CI configuration | Connects to the Broker |
| Credentials/token | CI secret store | Reads Pacts and publishes verification |
| Consumer version selectors | Provider test configuration | Selects the set of Pacts to verify |
| Provider application | Current build | HTTP target where the verifier sends requests |
| Test dependencies | Test profile/Testcontainers | Database, cache, or services needed for provider state |

All inputs must point to **one deterministic provider build**. Do not take the version from one commit while running an application artifact built from another commit. Do not use the consumer's branch as the provider branch.

### Distinguishing three types of data

- **Pact artifact:** contract published by the consumer containing interactions.
- **Provider version:** the provider build currently under test.
- **Verification result:** the outcome of comparing the Pact against responses from that provider version.

The provider pipeline reads Pacts, runs verification, and records results. The consumer pipeline is where consumer Pacts are created and published. These two publishing actions must not be conflated.

## 3. End-to-end flow from Broker to verification result

~~~mermaid
flowchart TD
    A["Consumer CI: Pact tests"] --> B["Publish Pact + consumer version/branch"]
    B --> C["Pact Broker"]
    D["Provider CI: checkout/build P41"] --> E["Determine provider version + branch"]
    E --> F["Configure Broker URL, auth, and selectors"]
    F --> C
    C --> G["Fetch selected Pacts for inventory-service"]
    G --> H["Start Spring Boot + test dependencies"]
    H --> I["Provider state setup"]
    I --> J["Send request for each interaction"]
    J --> K["Compare response against Pact"]
    K --> L["Publish verification result P41"]
    L --> C
    K --> M{"Outcome per policy"}
    M -->|Required mismatch| N["Fail provider pipeline"]
    M -->|Meets policy| O["Allow next release gate step"]
~~~

The workflow has two kinds of outcomes:

1. **Verification outcome:** whether each Pact/interaction is satisfied by the provider.
2. **CI job outcome:** whether the pipeline is allowed to proceed, according to pending/WIP policy and release gates.

A new Pact may be handled under a pending policy so that the provider build is not blocked, yet the verification mismatch must still be recorded. A green job does not turn a mismatch result into PASS.

## 4. Step 1 — Identifying the provider build accurately

Suppose CI is building `inventory-service` from a commit:

~~~text
Provider: inventory-service
Commit:   9f3420a8d7c1...
Branch:   main
Artifact: inventory-service:9f3420a8d7c1
~~~

Use the full commit SHA or an immutable build ID as the provider version. Branch is separate metadata:

~~~text
pact.provider.version = 9f3420a8d7c1...
pact.provider.branch  = main
~~~

Do not use `main` as the provider version. A branch spans many commits and artifacts. If every build on `main` publishes the same version `main`, the Broker cannot distinguish P41's results from P42's.

### CI may run in detached HEAD

Some CI systems check out the commit SHA directly, causing:

~~~bash
git rev-parse --abbrev-ref HEAD
~~~

to return `HEAD`. When that happens, do not publish `HEAD` as the real branch name. Retrieve the source branch from reliable CI event metadata while ensuring that branch corresponds to the checked-out code. For pull requests, distinguish the source/head branch from the target/base branch; do not attach the provider version to the target branch merely because the pipeline ran on that PR.

### Artifact must match version

If CI builds P41, then rebuilds new code and runs provider tests while still publishing results under P41, the evidence is misattributed. Keep the same artifact from build through test and verification publication. If the artifact goes through multiple packaging steps, the version should identify the exact artifact tested.

## 5. Step 2 — Connecting securely to the Pact Broker

The provider verifier needs the Broker URL and authentication credentials. In CI, store URL/token in secrets or protected variables:

~~~text
PACT_BROKER_URL   = https://broker.example.internal
PACT_BROKER_TOKEN = <secret from CI secret store>
PROVIDER_VERSION  = <commit SHA or artifact ID>
PROVIDER_BRANCH   = main
~~~

These are illustrative variables, not real endpoints or credentials. Never commit tokens to:

- `pom.xml`, `build.gradle`, or version-controlled configuration files.
- Pact JSON or OpenAPI examples.
- CI logs, test reports, or command output.
- Docker image layers or long-lived artifacts.

Grant only minimum required permissions: the provider job needs to read allowed Pacts and publish verification results. If the Broker supports resource/role-scoped tokens, use permissions suited to the provider pipeline.

### Checking connectivity before running tests

The pipeline should distinguish:

- Broker unreachable.
- Expired token or insufficient permissions.
- Provider name does not match pacticipant.
- No Pacts matched by selectors.
- Pacts downloaded successfully, but provider verification failed.

These are distinct root causes and must be logged clearly. Never turn network or authentication errors into a "no mismatches" result.

## 6. Step 3 — Selecting which Pacts to verify

A provider can serve multiple consumers. For example, `inventory-service` is called by `order-service`, `mobile-api`, and `warehouse-batch`. The provider pipeline needs to select the contract set appropriate for the build's goal.

**Consumer version selectors** describe the set of consumer versions the provider wants to check. Common options in modern Pact Broker workflows:

| Selector | Purpose |
|---|---|
| `mainBranch` | Selects Pacts from the consumer's main branch |
| `matchingBranch` | Selects Pacts from a consumer branch matching the current provider branch when present |
| `deployedOrReleased` | Selects consumer versions currently deployed or released per Broker data |
| Explicit branch/version | Selects a specific branch or version as needed |

**Conceptual** configuration example:

~~~json
{
  "consumerVersionSelectors": [
    { "mainBranch": true },
    { "matchingBranch": true },
    { "deployedOrReleased": true }
  ]
}
~~~

This illustrates the selector strategy, not a configuration file usable verbatim across all Pact JVM versions. How selectors are passed may be in annotations, system properties, or plugin configuration depending on the version.

### Why are deployed/released consumers needed?

The latest consumer on `main` is not necessarily the consumer running in production. Example:

~~~text
order-service:
  C119 branch main, deployed production
  C120 branch main, newly published, not yet deployed
~~~

If the provider only verifies C120, it may overlook C119, which is still using the API in production. The `deployedOrReleased` selector helps the provider protect the consumer versions that actually matter to release environments.

### Matching branch requires an accurate provider branch

Suppose provider CI runs on branch `feature/reservation`. `matchingBranch` is only useful when the provider version is tagged with the right branch and the consumer has a corresponding branch. If CI publishes the provider branch as `main` due to a wrong default, the Broker may select Pacts outside the intended scope.

Two repositories do not always have the same branch name. If the consumer uses `feature/cart-reservation` while the provider uses `feat/stock-api`, `matchingBranch` cannot infer they are related. In that case, use an explicit selector or an agreed coordination convention.

### Do not use selectors as a substitute for inventory

Selectors choose contracts from Broker data. They do not automatically detect partner clients that do not publish Pacts or batch jobs that do not record deployments. For integrations outside the Broker, separate inventory and verification processes are needed.

## 7. WIP pacts and additional verification scope

The provider team may want early feedback on new Pacts from feature branches even if those Pacts are not in explicit selectors yet. Workflows supporting **Work In Progress (WIP) pacts** can include eligible Pacts in provider verification.

A conceptual configuration:

~~~text
Explicit selectors:
  - main branch
  - deployed/released consumers
  - matching branch (if appropriate)

WIP:
  - enabled per Broker/verifier capability
  - include WIP pacts since a chosen cutoff date
~~~

WIP expands the set of Pacts receiving feedback; it is not a mechanism to ignore mismatches. **Pending** can affect whether a new verification failure blocks the provider CI; it does not turn a FAIL result into PASS and does not prove the new consumer can deploy.

The `includeWipPactsSince` cutoff limits WIP candidates by time as supported by the Broker. It does not replace primary selectors and does not exclude explicitly selected Pacts merely because they are older than the cutoff.

Do not set the cutoff to the current date on every run if doing so causes Pacts published the day before to be skipped. Choose a deliberate cutoff and observe which Pacts are automatically included.

## 8. Step 4 — Configuring Pact JVM to fetch contracts

With Pact JVM/JUnit 5, the provider test usually declares the provider name and Broker configuration:

~~~java
@Provider("inventory-service")
@PactBroker
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class InventoryProviderPactTest {
    // Provider verification tests
}
~~~

`@Provider("inventory-service")` identifies the provider pacticipant. `@PactBroker` specifies that Pacts are retrieved from the Broker according to connection settings. URL, token, selectors, and related options are passed via annotations/configuration matching the Pact JVM version in use.

Information typically configured:

- Broker base URL.
- Authentication.
- Consumer version selectors.
- Provider version/branch.
- Whether to publish verification results.
- Pending/WIP options if supported by the workflow.

Do not assume an empty annotation can automatically locate the right Broker in every project. If URL or token configuration is missing, the verifier may fail to fetch Pacts.

### Differences between versions

Pact JVM has multiple modules and API generations. Selector syntax in JUnit 4, JUnit 5, Maven plugin, or Gradle plugin can differ. Lock consistent dependency versions and use configuration matching the module being run. Do not copy annotations from tutorials targeting a different version without checking.

## 9. Step 5 — Starting the Spring provider and test dependencies

Provider verification must send requests to the implementation under test. With Spring Boot, a test context typically starts the server on a random port:

~~~java
@Provider("inventory-service")
@PactBroker
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class InventoryProviderPactTest {

    @LocalServerPort
    int port;

    @BeforeEach
    void configureTarget(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verifyInteraction(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
~~~

This is an illustrative skeleton; the project requires full imports, dependencies, and Pact Broker configuration. `HttpTestTarget` points the verifier to the running Spring Boot server.

Before verification begins, the provider needs appropriate dependencies:

- Test database or database container.
- Cache/queue if the endpoint genuinely needs them.
- Stubs or fakes for external services outside the boundary under test.
- Test identity/credentials if the endpoint requires authentication.
- Stable clock/configuration if responses depend on time or feature flags.

Testcontainers can be used to run compatible databases/caches in CI, or a test profile with dedicated fixtures. The goal is for the provider to run for real at the HTTP boundary while dependencies are controlled so tests are repeatable.

## 10. Step 6 — Preparing provider state for each interaction

A Pact interaction may require a provider state:

~~~text
Given: SKU-42 exists with five units
Upon receiving: a request for SKU-42 inventory
Expected response: 200 with quantity 5
~~~

A provider state handler prepares the data before the verifier sends the request:

~~~java
@Autowired
InventoryFixture fixture;

@State("SKU-42 exists with five units")
void skuExists(Map<String, Object> params) {
    fixture.reset();

    String sku = (String) params.getOrDefault("sku", "SKU-42");
    int quantity = ((Number) params.getOrDefault("quantity", 5)).intValue();

    fixture.createSku(sku, quantity);
}
~~~

This is a skeleton example; state parameter types and binding depend on the Pact JVM version. The fixture must use the provider's test database/dependencies, never modifying production data.

### Provider state is not data sent by the consumer

`given("SKU-42 exists with five units")` in the consumer Pact describes a condition required at the provider. It does not mean the HTTP request carries database seed instructions. Provider verification needs the corresponding state handler to prepare the system before the interaction runs.

### Isolating data between interactions

One interaction may modify inventory; the next interaction needs an independent initial state:

~~~text
Interaction A: quantity = 5 -> endpoint decrements to 4
Interaction B: expects quantity = 5
If sharing data, B may receive 4 and falsely fail.
~~~

Solution:

1. Reset the fixture/database before setting up state.
2. Create minimal data matching the current interaction.
3. Do not depend on invocation order.
4. Clean up data after the interaction or use appropriate transactions/test containers.
5. Do not run interactions in parallel against the same shared mutable fixture unless isolated.

Provider state is a critical part of provider pipeline quality. Test failures caused by leftover data can mislead teams into investigating non-existent implementation bugs.

## 11. Step 7 — Verifier executes each interaction

In Pact JVM/JUnit 5, `@TestTemplate` combined with `PactVerificationInvocationContextProvider` creates an invocation for each selected interaction. The test method calls:

~~~java
@TestTemplate
@ExtendWith(PactVerificationInvocationContextProvider.class)
void verifyInteraction(PactVerificationContext context) {
    context.verifyInteraction();
}
~~~

Flow:

1. The verifier fetches Pacts from the Broker.
2. It identifies the consumer/provider pair and the interactions in the Pact.
3. Before each interaction, the corresponding provider state handler is invoked if present.
4. The verifier sends the HTTP request to the Spring Boot provider.
5. The actual response is compared against the expected response and matching rules in the Pact.
6. The outcome is recorded for the interaction/Pact.

The verifier checks elements such as HTTP method/path, query parameters, request headers/body, response status, response headers, and response body according to matching rules.

The provider must not fake responses matching the Pact inside the test; the purpose is to send requests to the real implementation to uncover discrepancies.

### Mismatch example

Pact requires:

~~~json
{
  "sku": "SKU-42",
  "available": true,
  "quantity": 5
}
~~~

Spring provider returns:

~~~json
{
  "sku": "SKU-42",
  "available": true,
  "quantity": "5"
}
~~~

The consumer expects `quantity` to be a number, but the provider serializes it as a string. The verifier can report a data type mismatch. Fix it in the serializer/DTO/controller, or in the contract if the consumer expectation was inaccurate; never edit the report or Pact artifact to hide the error.

## 12. Step 8 — Publishing verification results to the Broker

After provider verification runs, results must be published so the Broker links them with the provider version. In supported Pact JVM versions, common JVM properties include:

~~~properties
pact.provider.version=9f3420a8d7c1
pact.provider.branch=main
pact.verifier.publishResults=true
~~~

Meaning of values:

- `pact.provider.version`: immutable version of the provider build being verified.
- `pact.provider.branch`: branch of that provider version, if the Pact JVM version supports branch metadata.
- `pact.verifier.publishResults`: enables publishing verification results per Broker settings.

Broker URL and authentication must also be provided. Property names and branch support can vary by version/module; confirm against the specific Pact JVM dependency.

### Maven Surefire configuration example

An illustrative configuration passing properties into the JVM running tests:

~~~xml
<plugin>
  <groupId>org.apache.maven.plugins</groupId>
  <artifactId>maven-surefire-plugin</artifactId>
  <configuration>
    <systemPropertyVariables>
      <pactbroker.url>${env.PACT_BROKER_URL}</pactbroker.url>
      <pactbroker.auth.token>${env.PACT_BROKER_TOKEN}</pactbroker.auth.token>
      <pact.provider.version>${env.PROVIDER_VERSION}</pact.provider.version>
      <pact.provider.branch>${env.PROVIDER_BRANCH}</pact.provider.branch>
      <pact.verifier.publishResults>true</pact.verifier.publishResults>
    </systemPropertyVariables>
  </configuration>
</plugin>
~~~

This is a configuration sample; verify property names, interpolation, Pact JVM module, and plugin version for your project. When using Failsafe or Gradle test workers, ensure properties reach the exact JVM executing provider tests. Do not assume variables passed to the Gradle daemon automatically appear in the test worker.

Tokens come from the CI secret store; never write real values into the POM or logs. If using another authentication mechanism, configure according to the installed Broker/Pact JVM guide.

### Should results be published when verification fails?

Yes. Verification failure is also crucial information for the Broker. If provider tests mismatch but the pipeline only publishes when all interactions pass, the Broker lacks failure evidence and other teams will not know this version was tested and found incompatible.

Configure result publishing according to the verifier's capabilities, retain mismatch logs, and let CI apply the appropriate exit code/policy. Never change a FAIL result to PASS just to publish it.

## 13. Step 9 — Distinguishing verification results from provider build status

Example:

~~~text
Provider P41, branch main
  order-service C120 -> PASS
  mobile-api M45     -> PASS
  warehouse-batch B19 -> FAIL (WIP/pending)
~~~

Depending on pending settings and tool versions, a pending Pact failure might not block the provider build. However, the Broker must still store the result so the consumer team sees the mismatch and the provider team knows the new behavior is not yet supported.

Do not conclude `green CI job => all Pacts PASS`. Read each verification result and pending policy. The release gate for provider deployment still needs to check consumer versions currently deployed/released in the target environment.

## 14. Organizing steps in the provider CI pipeline

| Stage | Action | Transition condition |
|---|---|---|
| Checkout | Fetch provider commit and branch | Version identified |
| Build | Compile/package provider artifact | Build succeeds |
| Dependencies | Start database/cache/external test dependencies | Health checks pass |
| Pact retrieval | Connect to Broker and select Pacts | Required Pacts retrieved |
| Provider verification | Run Spring Boot/JUnit 5 verifier | Per-interaction results obtained |
| Publish result | Publish PASS/FAIL under provider version | Broker receives results |
| Release gate | `can-i-deploy` provider into target environment | Compatibility policy met |
| Deployment | Deploy the exact artifact | Rollout succeeds |
| Record deployment | Record provider version in environment | Broker reflects real state |

Not every pipeline needs to deploy immediately after verification. Pull request jobs typically only build and verify; a separate release pipeline runs `can-i-deploy`, deploys, and records deployment.

### Pseudoconfiguration for a provider job

~~~yaml
provider_contract_verification:
  variables:
    PROVIDER_NAME: inventory-service
    PROVIDER_VERSION: commit-sha-from-checkout
    PROVIDER_BRANCH: source-branch-from-ci
  steps:
    - checkout_provider_source
    - build_provider
    - start_test_dependencies
    - run_pact_provider_verification
    - publish_verification_results
    - archive_test_reports
~~~

This is pseudoconfiguration, not syntax for GitHub Actions, GitLab CI, or Jenkins. The steps illustrate the required order and data; the actual adapter depends on the CI system.

## 15. Provider CI example with Maven

An illustrative job can prepare environment variables and then run:

~~~bash
set -euo pipefail

if [ -z "$PACT_BROKER_URL" ]; then exit 1; fi
if [ -z "$PACT_BROKER_TOKEN" ]; then exit 1; fi
if [ -z "$PROVIDER_VERSION" ]; then exit 1; fi
if [ -z "$PROVIDER_BRANCH" ]; then exit 1; fi

# Maven/Surefire must forward variables into the JVM running Pact tests.
mvn --batch-mode verify
~~~

The shell snippet is illustrative and has not been executed. Whether `mvn verify` runs provider Pact tests depends on test class configuration, Surefire/Failsafe, and the Maven lifecycle. CI must ensure:

- Provider verification tests are actually discovered and executed.
- Broker/version/branch properties reach the exact test JVM.
- Test reports are saved even when mismatches occur.
- The verifier publishes results as configured.
- The pipeline fails on required mismatches according to policy.

Do not append `|| true` after Maven to mask test failures. If a pending policy is used, Pact/JVM/Broker configuration must handle pending properly; do not ignore all job errors.

## 16. Controlling the number of selected Pacts and avoiding empty runs

A provider job can turn green while actually verifying zero Pacts if:

- Wrong provider name.
- Broker URL points to the wrong workspace/tenant.
- Token lacks permission to read Pacts.
- Selectors are too narrow or branch metadata is wrong.
- The consumer has not published Pacts yet.
- The pacticipant pair in the Pact does not match the provider test name.

Therefore, the pipeline should record information about the selected Pact set and the number of executed interactions. For a provider with active consumers, a run with zero interactions should be investigated or confirmed per policy; do not default "0 tests" to a full PASS.

### Selecting enough while avoiding checking all history

Selecting every Pact version ever published can make CI slow and test irrelevant versions. Selecting only latest `main` can miss deployed consumers. A commonly considered strategy:

- Main branch consumers.
- Deployed/released consumers.
- Matching branch if two repositories coordinate on the same branch name.
- WIP additions with a reasonable cutoff for early feedback.
- Explicit version/branch in investigation or pilot scenarios.

Selectors must fit the job's goal. A PR feedback job and a provider release job can have different scopes, but the release job must still protect actually running consumers.

## 17. Handling parameterized provider states

A Pact can use provider state parameters:

~~~json
{
  "description": "SKU exists with requested quantity",
  "params": {
    "sku": "SKU-42",
    "quantity": 5
  }
}
~~~

The provider state handler can receive parameters to prepare the fixture:

~~~java
@State("SKU exists with requested quantity")
void skuExists(Map<String, Object> params) {
    fixture.reset();
    fixture.createSku(
        (String) params.get("sku"),
        ((Number) params.get("quantity")).intValue()
    );
}
~~~

Using `Number` and converting types avoids assuming JSON numbers always deserialize to a specific wrapper. The state name must match the Pact; parameters are only used to construct test state, never treated as API request data.

If the state handler needs to call a database or auxiliary service, keep operations within the test boundary and clean up after the interaction. Avoid relying on production data or an implicit test order.

## 18. When to use provider states and when to use stubs?

In provider verification, the goal is to verify the provider implementation. Therefore:

- Requests must hit the real running provider.
- The database can be a test database seeded by provider state.
- Out-of-scope external dependencies can be stubbed/faked if doing so does not alter the behavior under verification.
- Never stub the endpoint/provider under test itself.

For example, `inventory-service` uses a real test database but calls an external pricing system. If an interaction verifies inventory independently of pricing, the pricing dependency can be mocked/stubbed. If the contract behavior directly depends on pricing, the test must be designed to check that dependency within the proper scope.

Provider state setup must create deterministic conditions, not just "insert a few rows into the database." Clarify tenant, permissions, inventory state, time, and factors affecting the response.

## 19. Reading and handling verification reports

When provider verification fails, read in order:

1. Consumer/provider pair and Pact version.
2. Interaction description.
3. Provider state applied.
4. Actual request sent by the verifier.
5. Actual response returned by the provider.
6. Expected response and matching rules.
7. Specific mismatch: status, header, body path, type, or value.

Conceptual report example:

~~~text
Consumer: order-service
Provider: inventory-service
Interaction: a request for SKU-42 inventory

Expected:
  $.quantity -> integer

Actual:
  $.quantity -> string

Result: FAIL
Provider version: P41
~~~

Do not look only at the Maven summary line. Detailed artifacts/reports help distinguish code bugs, provider state issues, serializer settings, auth problems, or mismatches due to the consumer contract.

### Common mismatch categories

| Mismatch | Possible cause | Investigation area |
|---|---|---|
| Status code | Controller/exception handler changed | Mapping and error handling |
| Header | Different Content-Type, cache, or custom header | Filters/interceptors and HTTP config |
| Path/query | Wrong route or parameter binding | Controller mapping and URL |
| Missing body field | DTO/serializer or fixture data | Response mapping and state setup |
| Data type | Inconsistent serialization or schema | DTO types, Jackson config |
| Different value | Business rule or incorrect fixture | Domain logic and provider state |
| 401/403 | Test credentials or security filter | Spring Security configuration |
| Timeout/connection | App not ready or dependency error | Startup/health checks and test environment |

## 20. When provider verification cannot connect to the Broker

Not every failure is a contract mismatch:

| Symptom | Check |
|---|---|
| DNS/TLS/connect timeout | URL, network policy, certificates, and Broker availability |
| HTTP 401/403 | Token, scope, and project permissions |
| No Pacts returned | Provider name, selectors, branch metadata, and consumer publish |
| Cannot publish verification | Publish permission, provider version, and Broker endpoint |
| Verification did not run | JUnit extension, test discovery, and dependency version |
| Test did not call right port | Spring random port and `HttpTestTarget` |
| State handler not found | Does `@State` name match the Pact? |

When the Broker is unavailable, the pipeline has no basis to conclude compatibility. Policy should generally halt the release gate or transition to an audited incident process; never treat connection failures as PASS.

## 21. Branch/version metadata and historical results

Each verification result must be attached to the provider version that ran. Example:

~~~text
P41, branch main:
  verify order-service C120 -> PASS

P42, branch main:
  verify order-service C121 -> FAIL
~~~

P41's result does not automatically transfer to P42 even though the branch is the same. When provider code changes, corresponding verification is required if the release workflow demands it.

Provider branch also helps selectors like `matchingBranch` pick Pacts from matching consumer branches. Do not copy the consumer's branch into provider metadata. If the provider is running `feature/inventory-v2`, that is the branch of the provider repository being built.

### PR merge builds

If CI tests a temporary merge commit, define a clear version and branch policy:

- Version should identify the exact commit/artifact tested.
- Branch metadata should reflect the source branch or ref per organizational convention.
- Do not mechanically assign target branch `main` to unmerged feature code.
- Do not publish results under a different commit's version than the artifact that ran the verifier.

## 22. Pending and WIP in provider CI

Pending/WIP can help the provider get feedback on new consumer contracts without blocking every provider build over an evolving Pact. However, understand that:

- WIP affects **the set of Pacts selected**.
- Pending affects **how new verification failures are treated** per policy.
- Verification results must still show the mismatch.
- Release gates must continue protecting deployed/released consumer versions.

Example:

~~~text
order-service C120, main -> PASS
mobile-api M45, main     -> PASS
warehouse-batch B20, WIP -> FAIL (pending)

Provider CI:
  may stay green under pending policy

Broker:
  must still keep FAIL for warehouse-batch B20
~~~

Do not claim the provider already supports B20 just because the job is green. Consumer B20 should not deploy if provider versions in the target environment lack compatibility evidence.

## 23. From provider verification to `can-i-deploy`

Provider verification answers: **does this provider version satisfy the selected consumer contracts?**

Before deploying a provider version to an environment, the release pipeline needs to ask whether that version is compatible with the consumer versions currently deployed in the target environment.

Example:

~~~bash
pact-broker can-i-deploy \
  --pacticipant inventory-service \
  --version "$PROVIDER_VERSION" \
  --to-environment production \
  --broker-base-url "$PACT_BROKER_URL"
~~~

This is a CLI example; use the right Broker CLI version and credentials. If the gate passes and the provider rollout succeeds, record the deployment:

~~~bash
pact-broker record-deployment \
  --pacticipant inventory-service \
  --version "$PROVIDER_VERSION" \
  --environment production \
  --broker-base-url "$PACT_BROKER_URL"
~~~

Do not record deployment before rollout. Verification PASS does not automatically mean the version is running in production. Likewise, recording deployment does not replace verification results.

## 24. Relation to Spring Cloud Contract

Spring Cloud Contract (SCC) has a provider-side workflow different from the Pact Broker:

- Contract DSL is typically managed in provider source or a contract repository.
- The build plugin can generate provider tests from contracts.
- Provider tests run against the Spring application to verify behavior.
- Contract artifacts/stubs can be published to an artifact repository for consumer use.

In an SCC pipeline, the provider test step is usually generated tests plus a step to publish stub/contract artifacts. Do not automatically treat publishing a stub to a Maven repository as publishing a Pact verification result to a Pact Broker. These are two different workflows and two different artifact types.

If an organization uses both Pact and SCC, clearly define which service boundaries use which contract source, where provider evidence is produced, and which data release gates read.

## 25. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using version `main` | Multiple builds conflated under one ID | Use immutable commit SHA/build ID |
| Missing provider branch | Inaccurate matching branch selection | Publish the provider build's branch |
| Using consumer branch as provider branch | Broker attaches wrong repository metadata | Read branch from provider CI |
| Verifying only latest main Pact | Misses deployed consumers | Add deployed/released selectors |
| Selecting all historical Pacts | Slow CI, many irrelevant versions | Use selectors matching release policy |
| Provider state uses shared data | Order-dependent tests and flaky failures | Reset/seed fixture per interaction |
| Verifier calls mock instead of provider | Real implementation not tested | Point `HttpTestTarget` to Spring server |
| Verification results not published | Broker has no evidence | Enable publishing and grant permissions |
| Publishing only on PASS | Mismatches are not recorded | Publish FAIL results as supported by tool |
| Green CI interpreted as all Pacts PASS | Pending failures hidden | Read results per Pact and policy |
| Zero interactions yet job green | Pipeline may be testing nothing | Monitor Pact/interaction count and investigate empty runs |
| Broker error treated as PASS | Missing data treated as compatible | Halt gate or use audited incident process |
| Testing P41 but publishing P42 | Evidence attached to wrong artifact | Pass version from the exact running build |
| Publishing tokens in logs | Broker access leaked | Use CI secret store and masking |

## 26. Hands-on exercise: provider pipeline for `inventory-service`

**Context:** `inventory-service` is a Spring Boot provider. `order-service` and `mobile-api` have published Pacts to the Broker. The provider team wants to verify version P41 before release.

| Consumer | Version | Branch | Interaction |
|---|---|---|---|
| `order-service` | C120 | `main` | Read SKU-42 inventory |
| `mobile-api` | M45 | `main` | View stock quantity |
| `warehouse-batch` | B20 | `feature/reconcile` | Read stock for reconciliation |

Provider branch `main` is building P41. Provider state needs to prepare SKU-42 with quantity 5.

### Requirements

1. Identify the CI variables needed to identify the provider build and connect to the Broker.
2. Propose selectors protecting `main` and deployed consumer versions.
3. Explain when `matchingBranch` is useful and when it is not.
4. Write a JUnit 5 provider test skeleton using `@Provider`, `@PactBroker`, and `context.verifyInteraction()`.
5. Write a state handler receiving `sku` and `quantity` parameters, resetting the fixture before seeding.
6. Explain why the verifier must call the real Spring Boot server on a random port.
7. State how to publish verification results with provider version/branch P41.
8. If Pact B20 is WIP and verification FAILS under pending policy, what does a green CI mean?
9. If the Broker returns zero Pacts, which causes should be checked?
10. Before deploying P41 to production, write the `can-i-deploy` command and explain when the deployment record should be written.
11. If using SCC instead of Pact on a boundary, distinguish how generating provider tests and publishing stub artifacts differ.

### Suggested test skeleton

~~~java
@Provider("inventory-service")
@PactBroker
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class InventoryProviderPactTest {

    @LocalServerPort
    int port;

    @BeforeEach
    void setTarget(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @State("SKU exists with requested quantity")
    void seedSku(Map<String, Object> params) {
        fixture.reset();
        fixture.createSku(
            (String) params.get("sku"),
            ((Number) params.get("quantity")).intValue()
        );
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verify(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
~~~

This is an illustrative skeleton, not an executed test class. Add imports, fixtures, dependencies, Broker authentication, selectors, and publish configuration according to the project's Pact JVM version.

## 27. Checklist before enabling the provider pipeline

- [ ] Provider name is stable and matches the pacticipant in Pacts.
- [ ] Provider version accurately identifies the built/tested artifact.
- [ ] Provider branch comes from provider CI, not from the consumer.
- [ ] Broker URL/token are supplied via a secret store.
- [ ] Selectors cover `main` and deployed/released consumers that need protection.
- [ ] `matchingBranch` is enabled only when branch metadata is accurate and meaningful.
- [ ] WIP/pending have clear cutoffs and policies.
- [ ] Spring Boot provider starts on a test port and the verifier calls the real implementation.
- [ ] Test dependencies and provider states are isolated.
- [ ] Each interaction has deterministic fixtures, independent of order.
- [ ] Test reports capture request/response mismatches.
- [ ] Verification results are published, including failures if supported by the tool.
- [ ] Unreachable Broker or empty selection is not treated as PASS.
- [ ] CI outcome is distinguished from individual verification results.
- [ ] Provider release runs `can-i-deploy` before deployment.
- [ ] Deployment is recorded only after a successful rollout.
- [ ] The deployed artifact is the exact artifact that was verified.
- [ ] If using SCC, generated provider tests/stubs are distinguished from Pact Broker results.

## 28. Summary

**Provider pipeline: fetching contracts, verifying, and publishing results** is the workflow that brings consumer contracts from the Pact Broker to the provider implementation, executes each interaction, and stores verification evidence under the exact provider version.

With Java/Spring, provider CI identifies the commit/branch, connects to the Broker with secure credentials, selects Pacts via selectors, starts Spring Boot with test dependencies, sets up independent provider states, and uses Pact JVM/JUnit 5 to verify real requests/responses. The pipeline then publishes PASS/FAIL results to the Broker for consumer/provider teams and release gates to use.

A trustworthy pipeline must **select the right contracts, test the right artifact, isolate data, record mismatches as well as passes, and attach results to the exact version**. Pending/WIP can adjust how the build reacts, but never turns FAIL into PASS. Before deployment, the provider still needs `can-i-deploy` against the target environment; only after a successful rollout is the deployment recorded. Keeping this order turns contract testing into traceable CI/CD evidence rather than a green test job with unclear coverage.
