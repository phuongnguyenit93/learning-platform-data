# Consumer Pipeline: Testing, Generating Contracts, and Publishing the Right Version

In **consumer-driven contract testing**, the consumer pipeline has three responsibilities: testing client code against contracts, generating Pact artifacts from the interactions the client actually uses, and publishing those artifacts with the **right application version and branch** to the Pact Broker. A pipeline that completes these three steps produces a traceable contract; it does not by itself prove that the provider satisfies the contract.

For Java/Spring applications, the consumer typically calls APIs using WebClient, RestClient, or OpenFeign. A Pact consumer test starts a **Pact-managed mock server**, configures the production client to point to that mock server, and verifies the request the client sends and the response the client receives. When the test succeeds, Pact records the interactions into a contract file. CI publishes this file to the Broker with an immutable identifier of the consumer build that ran the tests.

The decisive factor for reliability is that **the version must belong to the exact source/build that generated the Pact**. Using a branch name like `main` or `latest` as the application version causes different builds to share the same label. Using a commit SHA or an immutable build ID, while publishing the branch in separate metadata, enables the provider to select the right contracts and allows downstream verification/deployment steps to trace back to the evidence.

This lesson covers the consumer pipeline end-to-end: preparing dependencies and tests, writing interactions with Pact JVM/JUnit 5, testing the real HTTP client, managing Pact artifacts, publishing to the Pact Broker, handling pull requests and branches, managing credentials, using `can-i-deploy` at the right time, and investigating CI failures. The scope is contract testing practice in Java/Spring with Pact, Pact Broker, and Spring Cloud Contract, focusing on **consumer test → Pact artifact → publish versioned contract → deployment gate**.

## 1. What evidence does the consumer pipeline produce?

A consumer pipeline can run multiple types of tests, but their results must be distinguished:

| Step | What is proven | What is not yet proven |
|---|---|---|
| Unit test | Small consumer logic works according to the test | Whether the actual HTTP request matches the provider contract |
| Pact consumer test | The consumer client sends requests and handles sample responses matching declared interactions | That the real provider has implemented those responses |
| Pact artifact generation | Interactions have been recorded into a contract file | That the artifact has been verified by the provider |
| Publish to Pact Broker | The Broker has received the contract attached to the consumer version | That the provider is compatible |
| Provider verification | A specific provider version satisfies the selected pact | That this version has been deployed |
| `can-i-deploy` | The Broker has sufficient compatibility evidence for the queried version/environment | Security, performance, migration, or runtime health |
| Deployment record | The version has been deployed into the environment according to the recorded workflow | That all unpublished contracts have been checked |

**The consumer pipeline is responsible for truthfully describing the consumer's needs.** It must not fabricate provider verification results or mark a deployment before the actual rollout happens.

~~~mermaid
flowchart TD
  A["Checkout consumer source<br/>commit C"] --> B["Resolve pinned dependencies"]
  B --> C["Run unit tests"]
  C --> D["Run Pact consumer tests"]
  D --> E["Production client calls Pact mock server"]
  E --> F["Generate Pact artifact"]
  F --> G["Validate output + attach provenance"]
  G --> H["Publish Pact to Broker<br/>consumer version + branch"]
  H --> I["Provider verification workflow"]
  I --> J["Can-I-Deploy for target environment"]
  J --> K["Deploy exact consumer artifact"]
  K --> L["Record deployment after success"]
~~~

In practice, provider verification can be triggered by a webhook when a new Pact is published, or run inside the provider pipeline. The consumer pipeline needs to store the artifact and know whether verification results exist before allowing deployment into the target environment.

## 2. Consumer identity, version, and branch

The Pact Broker identifies an application by **participant name** and **application version**. Branch is additional metadata that helps the Broker understand which development line a version came from.

| Attribute | Illustrative value | Meaning |
|---|---|---|
| Consumer participant | `checkout-service` | Consistent consumer name in Pact |
| Application version | `7d21f0c6...` | Full commit SHA of the built source |
| Branch | `feature/payment-status` | Source branch that generated the Pact |
| Build ID | `ci-1842-attempt-1` | Traces the pipeline run |
| Artifact digest | `sha256:...` | Identifies the exact image/JAR if packaged |
| Pact content version | Hash of the pact content | Identifies contract content; distinct from application version |

### 2.1. Application version must be immutable

Common choices:

- **Full Git commit SHA:** suitable when one commit produces a deterministic contract outcome.
- **Unique Build ID:** suitable when one commit may be built with different dependencies/configurations or when individual builds must be distinguished.
- **Immutable release version:** usable if the tag/artifact is not overwritten and maps back to the source commit.

Do not use `main`, `develop`, `latest`, a reusable `SNAPSHOT`, or a standalone timestamp as the application version. They do not uniquely identify a consumer build.

If the pipeline tests a synthetic merge commit for a pull request, the version should identify **the commit that was actually checked out and tested**. Branch metadata can still be the pull request's source branch. Record both the merge result SHA and the source branch SHA if the pipeline needs to explain provenance.

### 2.2. Branch does not replace version

A branch can advance across many commits:

~~~text
main
  ├── commit C100 -> Pact H1
  ├── commit C101 -> Pact H2
  └── commit C102 -> Pact H3
~~~

Each application version must be distinct. The `main` branch helps selectors find relevant versions; it does not state which exact version created the pact.

### 2.3. Same commit but different builds

If the same commit produces two different Pact artifacts due to non-deterministic tests, mutable dependencies, or different configurations, first address the non-reproducibility. If two builds can genuinely produce different consumer behaviors, do not attach both to the same application version as if they were equivalent. Record separate build IDs and retain the artifact digest/provenance.

## 3. Consumer tests must run the production client

A Pact consumer test is not a test that merely confirms sample JSON is valid. It must call the **HTTP client that the application actually uses**. For example, `checkout-service` has a client class:

~~~java
@Component
class OrderClient {
    private final WebClient webClient;

    OrderClient(WebClient.Builder builder,
                @Value("${orders.base-url}") String baseUrl) {
        this.webClient = builder.baseUrl(baseUrl).build();
    }

    Mono<OrderView> getOrder(String orderId) {
        return webClient.get()
            .uri("/v1/orders/{id}", orderId)
            .accept(MediaType.APPLICATION_JSON)
            .retrieve()
            .bodyToMono(OrderView.class);
    }
}
~~~

`OrderView` is the consumer's DTO. This client is used in production and can have its base URL configured via a property. In the Pact test, only the base URL is pointed to the mock server; request construction, headers, serialization, and response deserialization remain the real client code.

If a test instantiates a brand-new WebClient that completely differs from the production configuration, it may bypass filters, authentication headers, codecs, or error mappings used by the real client. It is best to inject the configured client/application service bean and override only the endpoint with the URL provided by the Pact mock server.

## 4. Declaring Pact interactions with Pact JVM and JUnit 5

A Pact consumer test describes the provider name, consumer name, provider state, request, and sample response. Example HTTP interaction:

~~~java
@ExtendWith(PactConsumerTestExt.class)
class OrderClientPactTest {

    @Pact(consumer = "checkout-service",
          provider = "order-service")
    RequestResponsePact paidOrder(PactDslWithProvider builder) {
        return builder
            .given("order ORD-42 is paid")
            .uponReceiving("a request for a paid order")
            .method("GET")
            .path("/v1/orders/ORD-42")
            .headers(Map.of("Accept", "application/json"))
            .willRespondWith()
            .status(200)
            .headers(Map.of("Content-Type", "application/json"))
            .body(new PactDslJsonBody()
                .stringType("orderId", "ORD-42")
                .stringValue("status", "PAID")
                .integerType("totalCents", 125000))
            .toPact();
    }

    @Test
    @PactTestFor(pactMethod = "paidOrder")
    void clientReadsPaidOrder(MockServer mockServer) {
        WebClient.Builder builder = WebClient.builder()
            .baseUrl(mockServer.getUrl());

        OrderClient client = new OrderClient(
            builder, mockServer.getUrl());

        StepVerifier.create(client.getOrder("ORD-42"))
            .assertNext(order -> {
                assertThat(order.orderId()).isEqualTo("ORD-42");
                assertThat(order.status()).isEqualTo("PAID");
            })
            .verifyComplete();
    }
}
~~~

This is a structural example with Pact JVM consumer JUnit 5; constructors, package imports, bean instantiation, and specific DSL APIs must match the pinned dependency version. If `OrderClient` is managed by Spring, you can use `@SpringBootTest` and configure a dynamic property to inject the mock server URL instead of manually constructing the client in the method.

### 4.1. Request matchers protect actual consumer needs

In the example:

- Method `GET` and path `/v1/orders/ORD-42` are the request the client must send.
- `Accept: application/json` is the header the client sends and the provider must understand.
- Response status `200` is the success branch.
- `Content-Type: application/json` lets the client select the JSON decoder.
- `orderId` is a string, `status` must be exact `PAID`, and `totalCents` is an integer.

Do not exact-match every value if the consumer only needs a type. For instance, `orderId` can vary per call, so a string type matcher is more appropriate. However, status `PAID` may carry business meaning that the consumer relies on strictly, making an exact matcher useful.

### 4.2. Interactions must stem from client behavior

Do not add a Pact interaction just because the provider has an endpoint. Ask:

1. Which endpoints does the consumer actually call?
2. Which headers does the client send?
3. Which response fields does the consumer read?
4. Does the consumer branch on status or error codes?
5. Are there query parameters, pagination, conditional headers, or authentication that the client relies on?

An overly broad contract locks the provider into details the consumer does not use. An overly loose contract misses breaking changes. The Pact consumer test is where the client's actual needs are expressed.

## 5. Testing error paths and statuses/headers in the same consumer pipeline

The consumer pipeline must run both success cases and error cases that the client handles. For example, the consumer maps `404` to `OrderNotFoundException`:

~~~java
@Pact(consumer = "checkout-service",
      provider = "order-service")
RequestResponsePact missingOrder(PactDslWithProvider builder) {
    return builder
        .given("order ORD-404 does not exist")
        .uponReceiving("a request for a missing order")
        .method("GET")
        .path("/v1/orders/ORD-404")
        .willRespondWith()
        .status(404)
        .headers(Map.of("Content-Type", "application/problem+json"))
        .body(new PactDslJsonBody()
            .stringValue("code", "ORDER_NOT_FOUND")
            .integerValue("status", 404))
        .toPact();
}
~~~

The consumer test must call the real client and assert the exception/error mapping the application expects. If the client relies on `Retry-After`, `Location`, or `ETag`, add interactions that verify those headers. Do not include infrastructure headers that the consumer does not use in the pact just to describe the entire response.

### 5.1. Consumer contracts are not provider state tests

`given("order ORD-42 is paid")` describes the precondition the provider must set up during verification. The consumer test does not need access to the provider database to create the order. It uses the mock server and sample response to verify client behavior.

Provider verification will implement state handlers on the provider side. The two sides have distinct responsibilities; do not let the consumer pipeline connect to the provider database or staging just to prepare state.

## 6. Dependencies and Java build configuration

With Maven, the Pact consumer JUnit 5 dependency typically belongs in `test` scope. Example:

~~~xml
<dependencies>
    <dependency>
        <groupId>au.com.dius.pact.consumer</groupId>
        <artifactId>junit5</artifactId>
        <version>${pact.version}</version>
        <scope>test</scope>
    </dependency>

    <dependency>
        <groupId>io.projectreactor</groupId>
        <artifactId>reactor-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
~~~

`pact.version` is a placeholder. Pin a Pact JVM version compatible with the Java, JUnit, Spring, and Pact Specification versions the project uses; do not allow dynamic dependencies to resolve different versions between local and CI. If the project uses appropriate dependency management/BOM, manage the version centrally instead of declaring it in scattered places.

With Gradle:

~~~kotlin
dependencies {
    testImplementation("au.com.dius.pact.consumer:junit5:<pact-version>")
    testImplementation("io.projectreactor:reactor-test")
}

tasks.test {
    useJUnitPlatform()
}
~~~

Artifact names and configuration can vary across Pact JVM lines. Check the documentation for the exact version, especially when migrating from JUnit 4 to JUnit 5 or changing the Pact Specification.

### 6.1. Pact output directory

Choose a clear output directory so CI can inspect and publish:

~~~text
Maven:  target/pacts/
Gradle: build/pacts/
~~~

The actual path depends on Pact JVM configuration and the build tool. Configure or confirm the directory where tests actually write files; do not publish an empty directory or a directory containing stale Pacts from a previous build.

## 7. Consumer pipeline steps in order

| Step | Action | Condition to proceed |
|---|---|---|
| 1. Checkout | Fetch the exact commit/merge result to test | Record SHA and branch |
| 2. Setup | Install JDK/Maven or Gradle via wrapper | Correct toolchain |
| 3. Resolve | Download pinned dependencies | No mutable version resolution |
| 4. Unit tests | Test small logic units | Pass |
| 5. Pact tests | Production client calls Pact mock server | Interaction tests pass |
| 6. Collect | Collect Pact files, test reports, and build metadata | Non-empty files from current run |
| 7. Publish | Send Pact to Broker | Broker confirms artifact receipt |
| 8. Verify coordination | Wait for or receive provider verification per workflow | Required results available for deployment gate |
| 9. Can-I-Deploy | Check version against target environment | Success |
| 10. Deploy | Promote exact tested consumer artifact | Rollout succeeds |
| 11. Record | Record deployment version in Broker | Record only after actual deploy |

### 7.1. Do not publish if Pact tests fail

If consumer tests fail, that build's Pact artifact does not represent a successful test run. The pipeline should stop before the publish step or clearly mark the job as failed. Do not publish an old Pact pulled from cache just to have output.

Some organizations still save debug artifacts when tests fail for investigation, but debug files must be separated from Pacts published as official contracts. Never let the pipeline automatically publish files not generated by the current run.

### 7.2. Validate Pact artifacts before publishing

Verify that:

- Pact files exist for the expected consumer/provider pairs.
- Files belong to the current test run and commit.
- JSON content is valid according to the tooling in use.
- No tokens/PII or production data are present.
- No stale pacts from cache are present.
- Interaction count matches the suite.
- Build version/branch metadata is determined prior to publishing.

Checking file existence does not replace consumer tests. It only prevents publishing the wrong artifact or an empty directory.

## 8. Determining version and branch in CI

Before running tests, the pipeline should compute once:

~~~text
APPLICATION_VERSION = full Git SHA or immutable build ID
CONSUMER_BRANCH     = actual source branch
BUILD_ID            = CI run identifier
ARTIFACT_DIGEST     = artifact digest if available
~~~

These values are passed to subsequent steps. Do not re-read `main` at publish time to infer the version, because the branch may have moved while the job was running.

### 8.1. Pull requests

A pull request may be tested on a synthetic merge commit. If the version is the SHA of the merge result, use the exact SHA that CI checked out. Branch metadata can be the PR's source branch. Record both values in the build report so it is clear which merge result and which branch generated the Pact.

For fork PRs that are not granted a Broker token, consumer Pact tests can still run and save Pact artifacts/test reports in CI. Publishing must happen only in a workflow with appropriate secret permissions. Do not grant broad write tokens to untrusted PR code just to publish pacts.

### 8.2. Main and release branches

Publish Pacts from the main branch and branches that require provider verification. The Broker can use branch metadata to select the latest pact on `main`, WIP pacts, or relevant versions. Ensure the branch is declared accurately and the main branch in the Broker is configured consistently.

A release tag is release metadata; it does not replace an immutable application version if the tag can be moved. Use the commit/build ID as the version and store the tag separately if needed.

## 9. Publishing Pacts to the Pact Broker

After consumer tests pass and Pact files are collected, the consumer pipeline publishes the artifact.

Example using the Pact Broker CLI:

~~~bash
pact-broker publish ./target/pacts --consumer-app-version "$APPLICATION_VERSION" --branch "$CONSUMER_BRANCH" --broker-base-url "$PACT_BROKER_BASE_URL" --broker-token "$PACT_BROKER_TOKEN"
~~~

The `./target/pacts` path is a Maven example; Gradle may use `./build/pacts` or a configured directory. Option names and authentication must match the Pact Broker CLI version. If using a Maven/Gradle plugin to publish, preserve the semantics: **consumer participant + immutable version + branch metadata + pact artifacts from the exact run**.

### 9.1. Publishing does not mean the provider has verified

After the publish command:

- The Pact Broker knows the consumer version has published a contract.
- The provider pipeline may be triggered to verify the pact.
- The verification result may not exist yet or may be pending.
- The consumer is not automatically deployed to production just because publish succeeded.

If a `contract-requiring-verification-published` webhook is configured, the provider workflow receives the event and runs verification. Without a webhook, the provider pipeline or scheduled run must select the appropriate pacts.

### 9.2. Do not record deployment during the publish step

The consumer publishes the pact before or after building, but must only run **record-deployment** after the application is actually deployed successfully. A consumer version might publish a contract and never be deployed; the Broker needs to distinguish published artifacts from versions running in an environment.

## 10. Credentials and security in consumer CI

The Pact Broker token is a secret. Rules:

- Store the token in the CI secret store, not in POM, Gradle files, workflow YAML, or Pact files.
- Use a token with the publish permissions needed for the consumer participant; avoid shared admin tokens when unnecessary.
- Never echo the token or print all environment variables.
- Mask secret values in logs; avoid placing tokens directly on the command line if CI logs full commands.
- Use HTTPS for the Broker.
- Rotate tokens per policy and revoke old tokens.
- Never put real authorization headers into Pact artifacts.
- For fork PRs, do not grant write tokens to untrusted code.

Example environment configuration:

~~~text
PACT_BROKER_BASE_URL = https://pact.example.internal
PACT_BROKER_TOKEN    = injected by CI secret store
APPLICATION_VERSION  = immutable commit/build ID
CONSUMER_BRANCH      = source branch name
~~~

These values are placeholders, not real endpoints or credentials.

If publishing fails due to an expired token or an unreachable Broker, the pipeline must report the publish failure clearly. Do not mark the contract workflow job as complete when the Broker has not received the Pact.

## 11. General CI workflow example

Illustrative workflow using the Maven Wrapper. Branch/version variable names must be mapped from the specific CI provider:

~~~yaml
name: consumer-contract

on:
  pull_request:
  push:
    branches: [main, "release/**"]

jobs:
  pact-consumer:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: "21"
          cache: maven

      - name: Run consumer and Pact tests
        run: ./mvnw -B clean verify

      - name: Publish Pact
        if: github.event_name == 'push'
        env:
          PACT_BROKER_BASE_URL: secret-store-value
          PACT_BROKER_TOKEN: secret-store-token
          APPLICATION_VERSION: checked-out-commit-sha
          CONSUMER_BRANCH: source-branch-name
        run: |
          pact-broker publish ./target/pacts --consumer-app-version "$APPLICATION_VERSION" --branch "$CONSUMER_BRANCH" --broker-base-url "$PACT_BROKER_BASE_URL" --broker-token "$PACT_BROKER_TOKEN"
~~~

This is a skeleton GitHub Actions example and requires real policies for fork PRs, merge refs, permissions, tool installation, and the Pact output path. In a PR workflow, the SHA may be a merge commit; if branch metadata needs the source branch, use the appropriate PR context instead of always taking the merge ref. What matters is that the version points to the exact built commit and the branch metadata is the consumer's branch.

Do not install an unpinned Pact Broker CLI version in release pipelines. Pin the tool version or use a managed image/toolchain so publish syntax and behavior do not change unexpectedly.

## 12. How do the consumer pipeline and provider verification coordinate?

The two pipelines can be independent:

~~~mermaid
sequenceDiagram
  participant CC as Consumer CI
  participant BR as Pact Broker
  participant PC as Provider CI

  CC->>CC: Run client Pact tests
  CC->>CC: Generate Pact artifact
  CC->>BR: Publish Pact + consumer version/branch
  BR-->>PC: Webhook or pact selected in provider build
  PC->>BR: Fetch pact(s)
  PC->>PC: Verify provider implementation
  PC->>BR: Publish result + provider version/branch
  CC->>BR: can-i-deploy consumer version?
  BR-->>CC: Compatibility result
  CC->>CC: Deploy or block
~~~

The consumer pipeline does not need to wait for provider verification on every build type. PR builds may only need fast feedback from consumer tests and publish when permitted. However, the **deployment gate** must have sufficient verification results for the relevant provider versions in the target environment.

If provider verification runs asynchronously after the consumer publishes, a separate promotion step can wait for results or run `can-i-deploy` before deploying. Do not use a fixed sleep and assume the result has appeared; query the Broker and handle the state of insufficient evidence.

## 13. `can-i-deploy` in the consumer deployment pipeline

Before deploying consumer version `C102` to production, the pipeline must check whether the provider versions recorded in production are compatible with `C102`'s pact.

Example:

~~~bash
pact-broker can-i-deploy --pacticipant checkout-service --version "$APPLICATION_VERSION" --to-environment production --broker-base-url "$PACT_BROKER_BASE_URL" --broker-token "$PACT_BROKER_TOKEN"
~~~

Syntax depends on the Pact Broker CLI version. Ensure that:

- The Pact for the exact consumer version has been published.
- Provider verification results have been published.
- Provider deployment records reflect the version running in production.
- Participant names and environments are consistent.
- The pipeline checks the exit code and output according to the CLI version.

**Do not run `can-i-deploy` immediately after publishing and expect it to pass by default.** The provider may not have verified the new pact yet; in that case, an unknown/not deployable result is expected. The consumer pipeline needs to wait for the provider workflow or halt promotion until evidence is available.

### 13.1. Distinguishing outcomes

| Outcome | Action |
|---|---|
| Compatible / success | Can pass the contract gate; still requires other release gates |
| Not compatible / failure | Stop deploy and inspect pact/verification mismatch |
| Unknown / missing data | Stop or require an audited exception process; do not treat as pass |
| Broker/CLI/network error | Bounded retry or stop gate; do not turn infrastructure errors into compatibility success |

Do not use `continue-on-error` for all statuses. If the organization has manual overrides, record the version, environment, artifact digest, approver, reason, and expiration.

### 13.2. Record deployment after rollout

After the consumer artifact is successfully deployed, the pipeline can record:

~~~bash
pact-broker record-deployment --pacticipant checkout-service --version "$APPLICATION_VERSION" --environment production --broker-base-url "$PACT_BROKER_BASE_URL" --broker-token "$PACT_BROKER_TOKEN"
~~~

Do not record deployment when only building or publishing a pact. If the rollout fails or rolls back, update Broker data to reflect the actual deployment state and the workflow's semantics.

## 14. Organizing branches and selectors for the consumer

A consumer may have `main`, `release`, and `feature` branches. Each branch creates its own Pact versions; the provider needs to select the right set according to policy.

| Branch | Should publish? | Purpose |
|---|---|---|
| Main | Usually yes | Latest contract of the main development line |
| Release branch | Per policy | Contract of the version preparing for release |
| Feature branch | When the provider needs early feedback | Lets the provider verify in-progress changes |
| Fork PR | Depends on secret permissions | Run tests; publish only in trusted workflows |
| Local developer branch | Usually do not auto-publish to shared Broker | Avoid polluting data and version records |

Provider selectors can select the main branch, deployed/released versions, or WIP pacts depending on configuration. The consumer pipeline must publish accurate branch metadata so the Broker can select the right versions. Do not use the branch name as the version; do not publish every local build to the production Broker without a clear purpose.

### 14.1. When renaming a branch or participant

Renaming a branch requires updating metadata and the main branch configuration on the Broker. Renaming a consumer participant is a larger change: the old and new Pacts may be treated as two different participants. Plan the transition, selectors, and deployment records; do not rename in code and expect the Broker to automatically stitch the history together.

## 15. Integrating Spring Cloud Contract in the same ecosystem

An organization may use Pact for some consumer-driven HTTP interactions and **Spring Cloud Contract (SCC)** for others. The SCC consumer pipeline typically downloads the stub artifact generated by the provider from the contract DSL, runs Stub Runner, and tests the real client.

| Aspect | Pact consumer pipeline | SCC consumer pipeline |
|---|---|---|
| Contract source | Consumer test generates Pact | Contract DSL/artifact managed under SCC |
| Mock/stub | Pact mock server | Stub Runner and stub mappings |
| Artifact publication | Pact Broker publishes Pact per consumer version | Maven repository publishes stub artifact per version |
| Provider verification | Provider Pact verifier | Generated provider tests from SCC plugin |
| Deployment gate | Pact Broker `can-i-deploy` | CI governance matching contract/artifact source |

Do not publish an SCC stub as if it were a Pact artifact. Do not treat passing a consumer test with Stub Runner as provider verification existing in the Pact Broker. If both are used, maintain separate provenance and versioning for each workflow.

## 16. Structuring pipelines by environment

Pipelines can be divided into three tiers:

**Pull request pipeline**
- Check out the selected merge result or source revision.
- Run unit tests and Pact consumer tests.
- Save Pact/test reports as job artifacts.
- Do not grant Broker write tokens to untrusted forks.
- May publish Pacts when policy and access permissions allow.

**Main/release pipeline**
- Build from a deterministic commit.
- Run full tests and generate Pacts.
- Publish Pacts with immutable version and branch metadata.
- Trigger or wait for provider verification.
- Run `can-i-deploy` before environment deployment.
- Promote the exact tested consumer artifact.
- Record deployment after a successful rollout.

**Scheduled/reconciliation pipeline**
- Can inspect versions/branches needing publication or cleanup per retention policy.
- Reconcile deployment records with runtime inventory.
- Do not arbitrarily alter application versions or delete deployment records to make the gate green.

Not every project needs three separate workflows. What matters is that PR feedback, contract publication, deployment gates, and deployment records have clear responsibilities.

## 17. Diagnosing consumer pipeline failures

| Symptom | Possible cause | Resolution |
|---|---|---|
| Consumer tests pass but no Pact file | Pact method not selected or different output path | Check JUnit invocation and Pact output directory |
| Old Pact file published | Build cache or output directory not cleaned | Publish artifacts generated from the exact run |
| Pact publish returns 401/403 | Wrong/expired token or missing participant permissions | Check CI secrets and Broker permissions |
| Publish succeeds but provider doesn't verify | Webhook/selector/provider pipeline didn't run | Check provider workflow and pact selection |
| Can-I-Deploy reports unknown | Missing provider verification or deployment records | Wait for or supply proper evidence |
| Can-I-Deploy fails | Provider mismatch with relevant version | Read Matrix and interaction mismatch |
| Provider verifies wrong pact branch | Wrong consumer branch metadata or wrong selector | Check published branch |
| Same version has different Pacts | Mutable version or non-deterministic test | Use SHA/build ID and stabilize tests |
| Passes locally, fails in CI | Different JDK, dependencies, timezone, env, or mock server | Pin toolchain and clarify test configuration |
| Fork PR doesn't publish | Secret not granted per policy | Save artifact, publish from trusted workflow |
| Test doesn't call production client | Test constructs separate HTTP requests | Inject real application client |
| Job green despite running no tests | Tests skipped or test count is 0 | Check Surefire/Gradle test report |
| Consumer deploys before provider verifies | Gate doesn't wait for Broker result | Run `can-i-deploy` before promotion |
| Broker token appears in logs | Command/env printed or verbose debug enabled | Mask secrets, reduce logging, rotate token if exposed |

### 17.1. When Pact tests pass but provider mismatches

This is not a contradiction. The consumer test only confirms the client matches the **mock response defined by the consumer**. Provider verification confirms that the actual provider implementation returns a compatible response.

If provider verification fails:
1. Read the specific interaction and mismatch.
2. Determine whether the consumer actually depends on that field/status/header.
3. If the contract is right, the provider must fix its implementation.
4. If the consumer expectation is wrong, update the client and Pact consumer test.
5. Publish a new Pact with a new consumer version.
6. Re-run provider verification and the deployment gate.

Do not edit the Pact artifact directly on the Broker to turn the result green; fix the consumer test source and publish a valid version.

## 18. Consumer pipeline review checklist

### Tests
- [ ] Consumer Pact tests run in the JUnit/test engine pinned by the project.
- [ ] Tests call the production client (WebClient/RestClient/Feign), not manual requests replacing the client.
- [ ] Mock server URL is injected properly and does not call staging/production.
- [ ] Interactions exist for happy paths and errors/statuses/headers the consumer uses.
- [ ] Matchers are strict on business values and flexible on dynamic IDs/timestamps.
- [ ] Test count and Pact output are verified; no tests are unintentionally skipped.

### Artifacts and versioning
- [ ] Pact files are generated from the exact test run.
- [ ] No stale files from cache are published.
- [ ] Application version is the full commit SHA or an immutable build ID.
- [ ] Branch is published separately from version.
- [ ] Consumer name is consistent across annotations, Broker, and CI.
- [ ] Pact artifacts trace back to the commit/build and contain no PII/secrets.
- [ ] Pact JVM dependencies and build tools are pinned.

### Broker and release
- [ ] Broker URL/token come from the secret store.
- [ ] Publish runs only after Pact consumer tests pass.
- [ ] Publish failures fail the pipeline clearly.
- [ ] Provider verification is triggered or tracked by a workflow.
- [ ] `can-i-deploy` runs with the exact consumer version and target environment.
- [ ] Unknown/failure is not turned into pass via `continue-on-error`.
- [ ] The exact tested artifact is deployed.
- [ ] Deployment is recorded only after a successful rollout.
- [ ] Rollbacks update deployment records to reflect actual state.

## 19. Practical scenario: `checkout-service` releases a new change

`checkout-service` adds a requirement to read the `currency` field from `order-service`.

**Commit C100**
- Consumer client does not read `currency` yet.
- Pact H1 requires `orderId` and `status`.
- Production provider P18 has verified H1.
- C100 is currently recorded in production.

**Commit C101**
- Client starts using `currency`.
- Pact H2 adds `currency` with a string matcher.
- Consumer test C101 passes against the Pact mock server.
- CI publishes H2 with version C101 and branch `main`.
- Provider P18 does not support `currency` yet, so provider verification of H2 fails.

The consumer pipeline must not conclude C101 can deploy just because consumer tests pass. It needs successful provider verification for H2 on the relevant provider versions in production. Meanwhile, the provider may treat H2 as pending in its provider-changed pipeline depending on configuration, but the verification result must still reflect failure.

After `order-service` P19 adds `currency`:
1. Provider verification H2/P19 passes and publishes the result.
2. Provider P19 passes `can-i-deploy` to production.
3. P19 is deployed and recorded.
4. Consumer C101 runs `can-i-deploy` to production.
5. Once all relevant provider versions support H2, consumer C101 can pass the contract gate.
6. Deploy the exact C101 artifact and record deployment after rollout.

This scenario shows that **passing consumer tests is the precondition for publishing expectations**, not proof that the provider meets those expectations.

## 20. Tool-specific references

- [Pact JVM — Consumer JUnit 5](https://docs.pact.io/implementation_guides/jvm/consumer/junit5)
- [Pact — Consumer testing](https://docs.pact.io/consumer)
- [Pact Broker — Publishing pacts](https://docs.pact.io/pact_broker/publishing_and_retrieving_pacts)
- [Pact Broker — Can I deploy?](https://docs.pact.io/pact_broker/can_i_deploy)
- [Pact Broker — Branches](https://docs.pact.io/pact_broker/branches)
- [Spring Cloud Contract — Consumer side](https://docs.spring.io/spring-cloud-contract/reference/consumer.html)
- [Spring Cloud Contract — Stub Runner](https://docs.spring.io/spring-cloud-contract/reference/project-features-stubrunner.html)

Official documentation and APIs may change across Pact JVM, Pact Broker CLI, Spring Cloud Contract, Maven/Gradle, and JUnit versions. Pin versions in the project and check the documentation for the exact release before applying specific syntax.

**Conclusion:** A reliable consumer pipeline must run the **production client** against the Pact mock server, generate Pact artifacts from the interactions the consumer actually needs, and publish artifacts with an **immutable application version and accurate branch**. A successful publish only tells the Broker the contract was received; provider verification and deployment records provide the subsequent evidence. Before deploying the consumer, run `can-i-deploy` with the exact version/environment and treat `unknown` or `failure` as states requiring investigation. When CI maintains the link between source commit, test run, Pact artifact, provider verification, and deployment, Java/Spring teams can release independently while keeping breaking changes under control.
