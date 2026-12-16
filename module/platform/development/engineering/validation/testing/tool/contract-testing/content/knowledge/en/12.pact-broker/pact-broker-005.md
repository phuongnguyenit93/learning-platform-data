# Publishing Consumer Contracts With a Build Plugin or Broker CLI

A Pact consumer test may run successfully and produce `checkout-service-catalog-api.json` in the build directory, yet **provider CI will not automatically see that file**. To let independent teams check compatibility and use Pact Broker as an evidence source before deployment, the consumer side must **publish the Pact** together with properly managed **consumer identity, application version, and branch metadata**.

There are two common ways to do this in a Java/Spring project:

1. **Build plugin**, typically the Pact Gradle plugin: uses build configuration and a publish task integrated into the Gradle workflow.
2. **Pact Broker CLI**: invokes the publish command after Maven/Gradle/JUnit generates Pact JSON; this approach is often easy to reuse across languages and CI systems.

This lesson belongs to the **Pact Broker** chapter of the Java/Spring contract testing module. The focus is the lifecycle of the *consumer contract artifact*: writing interactions, generating Pact JSON, selecting the right directory, attaching an immutable version, publishing, verifying status on the Broker, and wiring into CI/CD. We also distinguish **publishing consumer Pacts** from **publishing provider verification results** and from publishing Spring Cloud Contract stubs.

## 1. What Exactly Are We Publishing?

Suppose:

- **Consumer:** `checkout-service`, a Spring Boot application handling orders.
- **Provider:** `catalog-api`, an HTTP API providing product prices.
- **Interaction:** `GET /products/sku-42` returning `200` with `sku` and `price`.

The consumer test uses the Pact mock server to exercise checkout's **real HTTP client** and defines the request/response the client needs. When the test completes with proper configuration, Pact JVM generates a JSON file, for example:

```text
checkout-service/
├── src/test/java/.../CheckoutCatalogPactTest.java
└── build/
    └── pacts/
        └── checkout-service-catalog-api.json
```

The `build/pacts` path is a **Gradle example only**. With Maven, the usual location is `target/pacts`; the actual directory depends on the Pact JVM version and `pact.rootDir` if configured. Do not hardcode the publish path without cross-checking test output.

A Pact JSON contains logical components:

```json
{
  "consumer": {"name": "checkout-service"},
  "provider": {"name": "catalog-api"},
  "interactions": [
    {
      "description": "checkout requests a priced product",
      "request": {
        "method": "GET",
        "path": "/products/sku-42"
      },
      "response": {
        "status": 200,
        "body": {
          "sku": "sku-42",
          "price": {
            "amount": 89.90,
            "currency": "VND"
          }
        }
      }
    }
  ]
}
```

This is **illustrative JSON omitting** matchers, Pact specification metadata, and other fields; it is not a complete Pact file ready to upload to the Broker. Real files generated from Pact DSL/tests may contain `matchingRules`, `generators`, and differing structures across Pact specification V3/V4.

**Publishing** means transferring this contract artifact to Pact Broker and linking it to **a specific version of checkout-service**. Publishing does not run the provider, does not replace Pact provider verification, and does not automatically produce a `PASS` result for any provider version.

## 2. Distinguishing Five Steps From Test to Deployment Decision

```mermaid
flowchart TD
    A["Consumer Pact JUnit test"] --> B{"Tests ran and PASSED?"}
    B -->|No| X["Do not publish as valid evidence"]
    B -->|Yes| C["Pact JSON in build directory"]
    C --> D["Verify pair names, interactions, version, and provenance"]
    D --> E{"Artifact valid and from this build?"}
    E -->|No| Y["Fail consumer CI, investigate"]
    E -->|Yes| F["Build plugin or Broker CLI: publish"]
    F --> G["Pact Broker records consumer version + Pact content + branch"]
    G --> H["Provider CI fetches Pacts and verifies real provider"]
    H --> I["Publish provider verification result"]
    I --> J["can-i-deploy by version and environment"]
```

Specific distinctions:

| Step | What is obtained | What is not yet proven |
|---|---|---|
| Consumer test PASS | Client works with Pact mock per tested interactions | That the real provider satisfies it |
| Pact JSON generated | Local contract artifact exists | That the Broker received it |
| Consumer Pact published | Broker knows the expectations of a consumer version | Which provider versions are compatible |
| Provider verification PASS and result published | Evidence that the provider version satisfies the tested Pact | That other version pairs are compatible |
| `can-i-deploy` by environment | Evaluates relevant participant/version pairs | That the build has actually been deployed |

In practice, "Pact published" must be understood strictly as **the Broker received and stored the contract under the consumer version**, not merely that a job created a file or a CLI command printed in logs.

## 3. The Authoritative Source of a Pact Is a Consumer Test With Real Behavior

A `@Pact` method alone is not enough; the JUnit test must call the client through the mock server. Abbreviated example with Pact JVM/JUnit 5:

```java
@ExtendWith(PactConsumerTestExt.class)
@PactTestFor(providerName = "catalog-api")
class CheckoutCatalogPactTest {

    @Pact(consumer = "checkout-service")
    RequestResponsePact pricedProduct(PactDslWithProvider builder) {
        return builder
            .given("product sku-42 has a price")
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
                        .stringValue("currency", "VND")
                    .closeObject())
            .toPact();
    }

    @Test
    @PactTestFor(pactMethod = "pricedProduct")
    void checkoutReadsPrice(MockServer mockServer) {
        CatalogClient client = new CatalogClient(mockServer.getUrl());

        ProductDto product = client.getProduct("sku-42");

        assertEquals("VND", product.price().currency());
        assertTrue(product.price().amount().signum() > 0);
    }
}
```

This is an **illustrative template**: it requires imports, DTOs, client implementation, and corresponding dependencies. Things that must hold before publishing:

- `@Pact(consumer = "checkout-service")` is the **consumer participant name**, not the repository name.
- `@PactTestFor(providerName = "catalog-api")` describes the provider corresponding to the contract.
- The Pact DSL describes request/response expectations; `@Test` proves the HTTP client actually sends the matching request.
- `given(...)` is the provider state name for provider verification to use later; it does not seed a database in consumer tests.
- `decimalType` and `stringType` are matchers; do not assume from a sample value that the provider must return the exact number `89.90` when the rule only requires type.
- The Pact file must be generated by the current suite, **not hand-edited JSON** after tests.

Whether the client uses Spring `RestClient`, `RestTemplate`, or `WebClient`, the principle is the same: supply `mockServer.getUrl()` as the base URL and assert the client's real behavior.

## 4. Preparing a Trustworthy Pact Directory Before Publishing

A publish step pointing to the right path with the wrong content still creates misleading data on the Broker.

### 4.1. Pin the Output Directory

With Gradle Groovy DSL, you can pass the system property to the test task:

```groovy
tasks.named('test', Test) {
    useJUnitPlatform()
    systemProperty 'pact.rootDir',
        layout.buildDirectory.dir('pacts').get().asFile.absolutePath
}
```

With Maven Surefire, an illustrative approach:

```xml
<plugin>
  <groupId>org.apache.maven.plugins</groupId>
  <artifactId>maven-surefire-plugin</artifactId>
  <configuration>
    <systemPropertyVariables>
      <pact.rootDir>target/pacts</pact.rootDir>
    </systemPropertyVariables>
  </configuration>
</plugin>
```

Neither example is a complete build configuration. If the project uses `contractTest` instead of `test`, the property must be passed to **the task actually running Pact consumer tests**. Before using the property, check how your project's Pact JVM version reads output configuration.

### 4.2. Isolate Results Per Build

A reused workspace may still hold Pact JSON files from a previous commit. If CI only checks "the folder has at least one file" and publishes the whole folder, it can publish contracts **that do not belong to the current build**.

Design the workflow to:

1. Give each build/job its own workspace or Pact output directory.
2. Clean **that job's exact output directory** before running tests without deleting another job's files.
3. Run publish only after the consumer suite finishes successfully.
4. Check that expected files exist, participant names are right, and required interactions are present.
5. Avoid multiple JVMs/processes concurrently writing to the same consumer-provider pair file without safe merging/serialization.

Especially in a monorepo, `checkout-service` and `shipping-service` should not overwrite each other's Pact artifacts in the same folder. To publish multiple independent consumers, split publish steps per **consumer build/version unit**.

### 4.3. Minimum Conditions Before Publishing

| Check | Goal |
|---|---|
| Consumer Pact tests actually ran and PASSED | Avoid publishing artifacts when tests were skipped or failed |
| Pact files are newly created and non-empty | Avoid stale files or wrong output path |
| `consumer.name` matches the publishing application | Ensure Broker attaches the right participant |
| `provider.name` matches the receiving API | Ensure provider CI can select the Pact |
| Interaction list covers expected use cases | Avoid losing contracts due to unexecuted tests |
| Matching rules match consumer needs | Avoid over-tightening or accepting invalid data |
| No secrets/PII in bodies/headers | Avoid leaking sensitive data via Broker and CI artifacts |
| Consumer version/branch defined | Enable traceability and Pact selection across the release lifecycle |

A syntactically valid Pact JSON file is **not enough** if it belongs to a different build or omits critical error paths.

## 5. Consumer Version: What Determines Broker Correctness

Pact Broker identifies applications by **participant name** and manages **application versions**. When publishing, the consumer version must answer: "Which consumer build produced this contract?"

A naming model:

```text
Consumer participant : checkout-service
Consumer version     : c84f2a1  (immutable Git SHA/build identity)
Branch               : feature/add-product-price
Provider participant : catalog-api
Pact artifact        : checkout-service-catalog-api.json
```

Distinctions:

- **Consumer name:** `checkout-service` — stable across releases.
- **Consumer version:** `c84f2a1` — an immutable build; should not be the string `latest`.
- **Branch:** `feature/add-product-price` — branch producing the build, serving selectors and workflows, not replacing version.
- **Provider name:** `catalog-api` — logical provider identifier, not `catalog-api-production` just because environments change.
- **Pact specification version:** describes the Pact JSON format (V3/V4), **not** checkout's version.

### 5.1. Why Not Publish Using "latest"?

If every commit publishes contracts under consumer version `latest` or `main`, the Broker cannot clearly distinguish which build produced which Pact. A contract whose content just changed could be attached to an old version, making history and the compatibility matrix untrustworthy.

**Good policy:** each consumer application version represents an immutable artifact/build; if Pact content changes, publish it with a **new consumer version**. Do not use easily reused labels when stable Git SHAs/build IDs exist.

### 5.2. Monorepos and Rebuilds From the Same Commit

One Git SHA may apply to multiple consumers in the same monorepo, yet you still must publish under the **right participant** and ensure the SHA identifies that participant's binary/contract. If your organization rebuilds the same commit with dynamic dependencies or differing profiles that alter behavior, a Git SHA alone may not uniquely identify the artifact; you may use a release/build ID or artifact digest per policy.

### 5.3. Avoid Changing Pact Content of an Already Published Version

Suppose `checkout-service@c84f2a1` published a Pact requiring `price.amount` to be a JSON number. Another job edits the matcher and publishes a different Pact under the **same version**. Regardless of how a particular Broker/CLI handles duplicate records, this violates the assumption that "one application version has a deterministic contract."

Operational rule: never treat republishing different content under the same version as a bug fix. Update consumer tests, produce a **new candidate version**, and have the provider re-verify against the new version.

## 6. Option A — Using the Pact Gradle Build Plugin

The Gradle plugin fits when teams want to configure the source directory, Broker URL, credentials, and publish task **directly inside the build**. Operational flow is straightforward: CI runs the test task first, checks artifacts, then invokes the Pact plugin's publish task.

An **illustrative** configuration in the style of the Pact Gradle plugin:

```groovy
plugins {
    id 'java'
    id 'au.com.dius.pact' version 'YOUR_PACT_GRADLE_PLUGIN_VERSION'
}

pact {
    publish {
        pactDirectory = 'build/pacts'
        pactBrokerUrl = System.getenv('PACT_BROKER_URL')
        pactBrokerToken = System.getenv('PACT_BROKER_TOKEN')
        version = System.getenv('CONSUMER_SHA')
        branch = System.getenv('CONSUMER_BRANCH')
    }
}
```

**Version note:** plugin name, `pact.publish` DSL, `branch`/`pactBrokerToken` properties, and the `pactPublish` task must be verified against the **pinned Pact Gradle plugin version**. This is a skeleton showing the settings to configure, with no guarantee it runs copy-pasted across every major/minor version. Never put real tokens directly into `build.gradle`.

A common Gradle sequence in CI:

```bash
./gradlew clean test
# Then inspect the build/pacts directory and test reports.
./gradlew pactPublish
```

Some projects use a dedicated `contractTest` instead of `test`, or configure another plugin; then the pipeline must call the right task. **Do not assume `pactPublish` automatically depends on `test`.** Express dependencies per your verified build or invoke sequentially in CI, avoiding publishing when tests did not run.

### 6.1. Better Configuration for Spring Boot Projects With Multiple Test Tasks

A project may have:

```text
test            -> unit tests
integrationTest -> tests with database/containers
contractTest    -> Pact consumer tests
pactPublish     -> publish Pact task provided by the plugin
```

In this case, ensure:

- `pact.rootDir` is passed to `contractTest`.
- `pact.publish.pactDirectory` points to the exact output directory used by `contractTest`.
- The publish task runs **only after** contract tests PASS.
- Separate modules with their own Pacts are not accidentally scanned together.
- Consumer version and branch come from CI, not hardcoded `1.0-SNAPSHOT` values.
- If publishing fails, the pipeline exits unsuccessfully per policy.

Even a slight mismatch between `build/pacts` and `target/pacts` can cause the plugin to find no files or pick up stale Pacts instead of the files consumer tests just generated.

### 6.2. Advantages of the Plugin

- Consistent with how the project already uses Gradle.
- Configuration sits near test tasks and build conventions.
- Easy to build reusable convention plugins across Spring modules.
- Reduces repeating CLI commands and flags in CI.
- Allows managing a single set of versions/dependencies alongside the build.

The trade-off is **coupling to plugin/version/DSL**. When upgrading Pact JVM or Gradle, check task names, property names, authentication behavior, and Pact specification compatibility. If your system mixes Maven, Gradle, and non-JVM consumers, relying solely on the Gradle plugin makes a unified cross-platform publish path harder.

## 7. Option B — Using Pact Broker CLI

Pact Broker CLI takes a Pact JSON path or directory along with metadata to publish directly to the Broker. It is independent of whether the consumer used Maven, Gradle, or another framework to generate files, making it easy to standardize across polyglot CI.

CI example **after tests PASS** and files reside in `build/pacts`:

```bash
pact-broker publish build/pacts \
  --consumer-app-version "$CONSUMER_SHA" \
  --branch "$CONSUMER_BRANCH" \
  --broker-base-url "$PACT_BROKER_URL" \
  --broker-token "$PACT_BROKER_TOKEN"
```

Meaning:

| Component | Meaning |
|---|---|
| `publish build/pacts` | Publishes Pact JSON from the verified output directory |
| `--consumer-app-version` | Version of the **consumer** that produced the Pact, not provider SHA |
| `--branch` | Branch metadata per CLI/Broker supported mechanism |
| `--broker-base-url` | Organization's Pact Broker/PactFlow URL |
| `--broker-token` | Credential with publish permission, securely supplied by CI |

The command above illustrates Pact Broker CLI versions supporting those flags; when implementing, **pin the CLI version** and verify actual syntax for that version. Some older Brokers and CLIs manage tags/branches or authentication differently, so do not assume flags are always available.

### 7.1. When Should a Maven Consumer Project Use the CLI?

An illustrative workflow:

```bash
./mvnw -B clean verify
# Verify target/pacts produced by the consumer suite itself.
pact-broker publish target/pacts \
  --consumer-app-version "$CONSUMER_SHA" \
  --branch "$CONSUMER_BRANCH" \
  --broker-base-url "$PACT_BROKER_URL" \
  --broker-token "$PACT_BROKER_TOKEN"
```

This example uses **Maven to run tests** and **CLI to publish**. There is no need to add a dedicated Pact publish plugin to `pom.xml` if the team standardizes on the CLI. If you prefer a **Maven Pact plugin** over the CLI, pick the right publish goal (if provided by that plugin version), exact property set, and credential handling; do not copy configuration for the Pact **provider verifier** plugin assuming it publishes **consumer** Pacts.

### 7.2. Advantages and Limitations of the CLI

Advantages:

- Decouples Pact generation from Pact publication.
- Works for Maven, Gradle, Java, JavaScript, or polyglot repositories.
- Easy to run inside a centralized publish job.
- Publish command and metadata appear clearly in CI logs, aiding debugging.
- Easy to add pre-publish and post-publish artifact checks.

Limitations:

- CI must install and pin the CLI version.
- Easy to forget calling the CLI or invoke it with the wrong path.
- Many flags and environment variables must be managed consistently.
- Seeing only the CLI exit code without inspecting artifacts/metadata still risks publishing contracts from the wrong source.

**Choosing plugin or CLI does not make a contract stronger** if both publish the exact same Pact content, participant names, and consumer version. What determines quality is the contract tests, provenance, and provider verification loop.

## 8. Comparing Plugin and CLI to Choose Consistently

| Criterion | Build plugin | Broker CLI |
|---|---|---|
| Where configured | `build.gradle` / plugin config | CI job, shell command, or action |
| Build tool coupling | Usually high | Low |
| Ease of use in Spring Gradle project | High | High, requires installing CLI |
| Ease of use across Maven + Gradle + non-JVM | Each tool needs its own plugin/config | One unified CLI invocation |
| Task/test lifecycle integration | Configurable in build | Usually orchestrated by pipeline |
| Version/branch management | Plugin DSL / system properties | Command options / environment variables |
| Secret management | Build/CI env, must avoid logging | CI env, must avoid command leaks |
| Main risks | Wrong DSL/task/version or publishing too early | Wrong path/options or CLI not installed/pinned |
| Result if publishing same metadata | Pact/version records on Broker | Equivalent Pact/version records |

**Selection hint:** teams using only Gradle with well-managed convention plugins may choose the plugin. Teams operating multiple build systems/languages or wanting centralized publishing often find the CLI easier to standardize. Either way, have **one authoritative publish path** per consumer build.

If you run both `pactPublish` and the CLI for the same version, clarify why; duplicate publishing can clutter logs, conflict metadata, or cause confusion if the two commands scan different folders. Do not treat "running both just to be sure" as a default strategy.

## 9. Building a CI Publish Pipeline in the Right Order

Pipeline structure should enforce **test gate → artifact gate → publication gate**.

```text
1. Check out exact consumer Git commit.
2. Build and run consumer Pact tests (without skipping).
3. Confirm expected count of executed interactions/tests.
4. Identify output directory and newly generated Pacts.
5. Inspect Pact consumer/provider names, content, secret safety.
6. Produce immutable CONSUMER_SHA/BUILD_ID and branch metadata.
7. Publish via plugin or CLI (pick one).
8. Confirm Broker has the Pact attached to the right consumer version.
9. Archive CI artifacts/logs and publish metadata for audit.
10. Provider CI receives Pact change, verifies, and publishes verification.
```

### 9.1. Structural CI Job Example

```yaml
jobs:
  publish-consumer-pacts:
    steps:
      - checkout: checkout-service source at exact commit
      - setup: JDK and pinned build tooling
      - run: ./gradlew clean test
      - assert: expected Pact files exist and are from this build
      - assert: consumer version and branch are not empty
      - publish: choose pactPublish OR pact-broker publish
      - verify: Broker has expected consumer version and provider pact
      - archive: Pact JSON, test report, publish metadata
```

The YAML above is **pseudo-CI to explain sequence**, not directly runnable GitHub Actions/GitLab/Jenkins syntax. In a real pipeline, check steps must enforce exit codes and clear failure policies; never let a `publish` step run under an "always" condition when consumer tests fail.

### 9.2. Pull Requests and Main Branch

For PRs, you can publish Pacts attached to a **consumer candidate version** and PR branch for early provider verification. For merge/main builds, publish Pacts under the **main build's application version**. One commit/branch may have multiple job reruns, yet the same version must represent the same artifact/contract under immutability rules.

Things to avoid:

- Publishing only after consumer deployment: leaves the provider no time to respond to incompatibilities before deployment.
- Always setting branch `main` even when building from a feature branch.
- Using the provider's pipeline sequence number as the consumer version.
- Publishing a stale file because the PR's test job was skipped.
- Allowing fork PRs to publish with access to Broker secrets without permission controls.
- Rewriting an old version when the contract just changed.

### 9.3. Handling Publish Errors

If the Broker is unreachable due to network issues, expired tokens, or server errors, the build should distinguish:

- **Consumer tests PASS, publish FAILS:** requires retry or infrastructure fix; do not conclude the contract is incompatible.
- **Consumer tests FAIL:** fix client/Pact DSL; do not publish as a fake success.
- **Publish PASSES, wrong artifact:** provenance risk; prevent at inspection steps and recover via proper versioning workflow.
- **Broker has no provider verification yet:** this is **insufficient evidence**, not a failure of the consumer publish command.

The publish step should act as a gate whose errors propagate to CI; avoid wrapping CLI commands in handlers that swallow exit codes.

## 10. Authentication and Security When Publishing

Pact Broker/PactFlow may require tokens or username/password depending on configuration. In CI, apply:

- Store `PACT_BROKER_TOKEN` in the CI secret store, granted only to jobs authorized to publish.
- Never write tokens into `build.gradle`, `pom.xml`, Pact JSON, public READMEs, or CI logs.
- Never let debug commands print all environment variables containing secrets.
- Use HTTPS for the Broker URL when traversing untrusted networks.
- Separate consumer Pact publish permissions from provider verification publish permissions if organizational policy supports it.
- Rotate and revoke tokens on schedule; never use long-lived personal accounts for release pipelines.
- Do not supply publish secrets to untrusted fork PRs unless a dedicated security workflow is designed.

**Pact files can also leak data.** `Authorization` headers, payloads with real emails/addresses, access tokens, or real customer IDs must not appear in example bodies. Matchers should use synthetic data with valid structure rather than copying an entire production request into tests.

## 11. Verifying the Pact Appeared on the Broker After Publishing

Do not stop at looking at logs showing:

```text
BUILD SUCCESSFUL
```

That could merely reflect the Gradle test task's status. Verify **publication evidence**:

1. The publish step reported success and was not skipped.
2. The Broker lists participant `checkout-service`.
3. A consumer version matching the run's exact `CONSUMER_SHA` exists.
4. The contract links to the right provider `catalog-api`.
5. The newly published contract contains the expected interactions/matching rules.
6. Branch metadata is attached accurately when supported by the toolchain.
7. If there are multiple providers, verify each expected pair's Pact.
8. Results link back to build/CI artifacts for traceability when needed.

A "consumer version already exists" on the Broker is **not enough** to conclude this job published properly. Cross-check contract content/metadata and build provenance. You can verify via the Broker UI or supported APIs/CLI of the deployed version, without assuming a specific API endpoint before checking deployment documentation.

### 11.1. Checking Against the Participant Pair Matrix

Suppose checkout consumes two APIs:

```text
checkout-service@c84f2a1
  -> catalog-api
  -> pricing-api
```

A CI job publishing only `checkout-service-catalog-api.json` leaves the Broker missing the Pact for `pricing-api` if that is a mandatory integration. Do not conclude "publish complete" because CLI exited 0 when an expected file was missing from the start.

Maintain a **list of critical integration pairs** and cross-check it against the Pact output directory. The list need not hardcode a fixed count forever; update it when architecture/use cases evolve.

### 11.2. Does Publishing Mean Provider Verification PASSED?

No. The Broker may show a new Pact whose compatibility status against a candidate provider is **unknown** because no provider verification result exists yet. That does not mean Pact publishing failed. Provider CI must fetch relevant Pacts, run provider verification on the real build, and publish the result with an **immutable provider application version**.

Consumer CI is responsible for **publishing expectations**; provider CI is responsible for **proving fulfillment capability**. Keep both responsibilities separate to debug in the right place.

## 12. Provider Version Selectors and the Role of Branches

Pact Broker helps providers choose which Pacts to verify based on consumer versions, branches, deployments, or release policies. How you publish affects selection:

- Consistent consumer names help providers identify the right relationships.
- Immutable application versions ensure verification results attach to the right build.
- Branch metadata supports selecting in-development Pacts.
- Deployment/release metadata helps evaluate versions currently active in target environments.

For example, provider `catalog-api` may need to verify both the Pact from a new consumer version on a feature branch and the Pact of the version running in production. If the consumer publishes the new version under name `checkout-service-feature` instead of `checkout-service`, the Broker may treat it as a **different participant**, distorting the compatibility picture.

Do not use branch as consumer version, do not put environment into participant name, and do not treat attaching branch metadata as having deployed the consumer version.

## 13. After Publishing: can-i-deploy and Recording Deployment

Once provider verification results are published, deployment pipelines can query the Broker:

```bash
pact-broker can-i-deploy \
  --pacticipant checkout-service \
  --version "$CONSUMER_SHA" \
  --to-environment production \
  --broker-base-url "$PACT_BROKER_URL" \
  --broker-token "$PACT_BROKER_TOKEN"
```

The illustrative command evaluates the **consumer deployment candidate** against relevant provider versions in production. On the provider pipeline, you can query similarly with `--pacticipant catalog-api` and `--version "$PROVIDER_SHA"`. Results are meaningful when the Broker has sufficient Pact data, verification results, and environment information.

After deployment succeeds, record the deployment, for example:

```bash
pact-broker record-deployment \
  --pacticipant checkout-service \
  --version "$CONSUMER_SHA" \
  --environment production \
  --broker-base-url "$PACT_BROKER_URL" \
  --broker-token "$PACT_BROKER_TOKEN"
```

Never record deployment just because build/publish/tests passed: **record-deployment** must reflect the application actually deployed. Publishing a consumer Pact and recording a deployment are distinct actions.

### 13.1. Why Isn't Publishing a Pact Enough to Be "Deployable"?

A new Pact may contain a request `GET /products/{sku}/availability` that the production provider does not yet support. Consumer tests still PASS against the Pact mock because the mock returns the contract response. The Broker stores the new Pact, yet provider verification or `can-i-deploy` may report insufficient compatibility.

This is not a publish failure; this is precisely the signal helping consumer and provider coordinate before a breaking change enters production.

## 14. Monorepos, Multiple Pacts, and the Risk of Wrong-Version Publishing

A monorepo:

```text
services/
├── checkout-service/
│   └── build/pacts/checkout-service-catalog-api.json
├── shipping-service/
│   └── build/pacts/shipping-service-orders-api.json
└── billing-service/
    └── build/pacts/billing-service-payment-api.json
```

If CI gathers all three files into one folder and runs a single publish command with `--consumer-app-version "$CHECKOUT_SHA"`, shipping/billing Pacts may be attached to a version **that does not belong to them**, if they have independent build/deploy lifecycles.

Principles:

1. Distinguish **consumer participants** by applications having independent lifecycles.
2. Generate Pacts within each consumer's build/test scope.
3. Publish under **that consumer's own version**.
4. Never let one consumer job delete/overwrite another consumer's output.
5. If sharing one commit SHA across modules, know which artifacts that SHA identifies.
6. Never treat an arbitrarily aggregated `pacts` folder as one single publish unit.

### 14.1. Multiple Interactions for the Same Consumer–Provider Pair

Multiple `@Pact` methods of `checkout-service` targeting `catalog-api` can merge into one Pact JSON per pair. Control file writes during parallel test runs: two independent JVMs concurrently writing the same filename can drop interactions or produce incomplete output depending on version/configuration.

**Prevention:** isolate output per job/process or coordinate test/merge via tool-supported mechanisms; never unconditionally overwrite same-named files when copying.

## 15. Publishing and Reproducibility: The Artifact Is a Test Product

A trustworthy workflow has **provenance** — reviewers can trace a Pact on the Broker back to the consumer build that produced it:

```text
Consumer source commit
    |
    v
CI run ID + toolchain version
    |
    v
Pact consumer tests PASS
    |
    v
Pact JSON artifact (exact output directory)
    |
    v
Publish via plugin/CLI
    |
    v
Broker: consumer name + app version + branch + contract
```

If release auditing is required, also archive CI artifacts and test reports under an appropriate retention policy. The Pact on the Broker serves compatibility, while CI artifacts help debug and compare a specific publish run.

### 15.1. Retrying Publish on Network Errors

In CI, retries may be needed when the Broker is temporarily unavailable. However, retries must use the **exact same verified artifact, version, and metadata**; do not rerun builds creating a different Pact while keeping the old version unchecked.

If a publish request succeeded yet CI missed the response, a retry may encounter an "already exists" state depending on Broker/CLI. Never automatically change the consumer version or delete the old record just to make the command green; distinguish idempotent retries from content/version conflicts.

### 15.2. Controlling Paths and Working Directory

The command `pact-broker publish build/pacts` depends on the working directory. In a monorepo, CI may start at the repo root instead of `checkout-service` and read the wrong folder. With Maven, `target/pacts` in a submodule differs from root `target/pacts`.

Provide an explicit working directory, verify files before publishing, and avoid overly broad globs scanning into unrelated jobs' folders.

## 16. Common Errors When Publishing via Plugin/CLI

| Symptom | Common cause | Resolution |
|---|---|---|
| Tests PASS, but Broker has no Pact | Publish task/command never ran | Separate publication gate, confirm execution |
| `pactPublish` does not exist | Plugin not applied or different version/task name | Check chosen plugin and version-matched DSL |
| CLI command not found | Pact Broker CLI not installed/pinned on runner | Provision toolchain before publishing |
| Pact directory empty | Tests skipped, wrong `pact.rootDir`, files in another output | Inspect test reports and directory mapping |
| Published stale Pact | Unclean workspace or overly broad path glob | Isolate build output, inspect fresh artifacts |
| Pact missing interactions | Tests did not run or parallel write conflict | Cross-check use cases and write/merge strategy |
| Broker returns `401` | Token missing/expired or wrong auth | Check secret/auth per policy |
| Broker returns `403` | Account lacks publish permission | Grant least-privilege permissions required |
| Participant missing after publish | Consumer/provider name inside Pact differs from expected | Inspect metadata inside Pact |
| Pact exists, but wrong branch | CI passed default branch or stale metadata | Read exact branch from build event |
| Consumer version is `latest` | Non-immutable version, provenance lost | Use explicit SHA/build ID |
| New contract attached to old version | Republished after editing Pact without changing build identity | Publish under a new version |
| CLI publish PASSES, yet provider CI does not select Pact | Wrong selectors/participant/branch or deployment metadata | Inspect provider-side selectors |
| `can-i-deploy` UNKNOWN | Missing provider verification/deployment evidence | Run verification and publish result under right version |
| Pact contains tokens/PII | Tests copied real data | Use synthetic fixtures, scan secrets, handle exposure |
| Two publish paths run simultaneously | Plugin and CLI use different output/config | Pick one source of truth, remove duplicate path |

### 16.1. Layered Diagnostic Runbook

```text
Did consumer Pact tests run and PASS?
  |
  +-- No -> fix JUnit discovery / client / interaction
  |
  +-- Yes -> Is artifact fresh, complete, and right participant?
               |
               +-- No -> fix pact.rootDir / suite / fixture / merge
               |
               +-- Yes -> Did publish plugin/CLI actually succeed?
                            |
                            +-- No -> fix CLI / plugin / auth / network
                            |
                            +-- Yes -> Does Broker hold right consumer version + Pact?
                                         |
                                         +-- No -> check version / branch / path
                                         |
                                         +-- Yes -> Did provider verify + publish result?
                                                      |
                                                      +-- No -> investigate provider CI
                                                      |
                                                      +-- Yes -> can-i-deploy by env
```

Do not edit JSON matchers when the failure is a `401` token error or wrong publish path. Do not rename a participant just so a Broker selector happens to pick up the Pact; fix metadata where the real inconsistency lies.

## 17. Spring Cloud Contract: Publishing Stubs Differs From Publishing Pacts

Spring Cloud Contract (SCC) has a workflow that generates provider verification tests and stub JARs/mappings from DSL. Those artifacts can be published to a Maven repository and consumed via Stub Runner.

| Stage | Pact consumer/Broker | Spring Cloud Contract |
|---|---|---|
| Typical contract source | `@Pact`/Pact DSL from consumer tests | Groovy/YAML contract DSL |
| Consumer artifact | Pact JSON per consumer-provider pair | Consumer can use stub mappings/JAR |
| Publish destination | Pact Broker by participant/application version | Artifact repository by Maven coordinates/version |
| Provider verification | Provider fetches Pacts and verifies provider runtime | Generated provider tests from SCC contracts |
| Release evidence | Broker verification matrix + deployment records | Requires dedicated CI/artifact/version workflow |
| Task/command name | `pactPublish` or `pact-broker publish` | Task/plugin generating and publishing stubs |
| Interchangeable by renaming artifacts? | No | No |

Do not run `mvn deploy` to publish a stub JAR and conclude Pact Broker now has a consumer contract. Conversely, `checkout-service-catalog-api.json` from Pact is not automatically a WireMock stub runnable by SCC Stub Runner.

If an organization uses both Pact and SCC, manage **sources of truth** and artifact lifecycles separately, avoiding describing the same API in two places without reconciling changes.

## 18. Practice Exercise: Deciding Whether to Publish

### Scenario A — Tests Pass, Pact Remains From Previous Build

```text
JUnit consumer test result: PASS
Actual tests run: 0 (all contract tests skipped)
build/pacts/checkout-service-catalog-api.json: exists from yesterday
Consumer version: c84f2a1
```

**Do not publish.** The job shows signs of not actually running contract tests; the file is a stale artifact. Fix test task/discovery, clean the job's output, regenerate a fresh Pact, and inspect interactions before publishing.

### Scenario B — CLI Publish Succeeds With Wrong Version

```text
Actual checkout build: c84f2a1
CLI argument: --consumer-app-version c84f2a0
Result: publish succeeded
```

**Do not treat the job as passing the publication gate.** The Broker recorded the Pact under a version different from the build. Fix pipeline metadata and publish the exact version after checking provenance; do not rely solely on green logs.

### Scenario C — Consumer Pact Published Correctly, Provider Verification UNKNOWN

```text
Pact: checkout-service@c84f2a1 -> catalog-api
Publish: success
Provider verification for candidate catalog-api@p99: missing
```

Consumer publication succeeded. Compatibility status remains **UNKNOWN** with the candidate provider, not a consumer publish failure. Provider CI must verify the contract on `p99` and publish the verification result so the system has evidence.

### Scenario D — Gradle Plugin and CLI Both Publish

```text
Gradle plugin: publishes build/pacts using c84f2a1
Broker CLI: publishes target/pacts using c84f2a1
Second directory contains an older contract
```

Do not leave two publish paths with the same identity yet different contents. Identify the authoritative output from consumer tests, remove the duplicate publish path, and resolve conflicts via the versioning process. Never edit Pact JSON directly in the Broker to "pick the right one."

### Scenario E — Fork PR Without Broker Token

```text
Consumer Pact tests: PASS
Pact artifact: available
Secret PACT_BROKER_TOKEN: unavailable in untrusted PR
```

This is an intentional CI security decision and should not be bypassed with hardcoded tokens. Keep tests/artifacts in the PR, then publish from a trusted workflow or authorized environment per organizational process. Distinguish **not permitted to publish** from **invalid contract**.

## 19. Consumer Pact Publish Implementation Checklist

- [ ] Correct consumer/provider participant names and contract scope identified.
- [ ] Consumer Pact tests use the real client against Pact mock, not hand-crafted JSON.
- [ ] JUnit task/suite actually runs; 0 tests / 0 interactions cases are detected.
- [ ] Pact output directory is consistent between tests and publishing.
- [ ] Fresh artifacts are generated from this build, unmixed with prior runs.
- [ ] Each Pact file contains required interactions/matchers per use cases.
- [ ] No headers/bodies contain real tokens, PII, or secrets.
- [ ] One primary publish mechanism chosen: Gradle plugin or Broker CLI.
- [ ] Plugin/CLI versions pinned and config options verified against those versions.
- [ ] Publish task/command runs only after consumer contract tests PASS.
- [ ] Consumer application version is immutable and matches the build/artifact that produced the Pact.
- [ ] Branch is attached via metadata; branch is not used as version.
- [ ] Environments are not embedded in participant names.
- [ ] Monorepo publishes the exact Pact and version for each deployable consumer.
- [ ] CI credentials come from secret stores, follow least privilege, and do not leak in logs.
- [ ] Publish errors/HTTP failures fail the publication gate.
- [ ] After publishing, Pact, participants, version, branch, and interactions are confirmed on the Broker.
- [ ] CI archives Pact JSON/test reports/metadata for publish traceability.
- [ ] Provider CI receives Pacts, verifies with corresponding version, and publishes verification results.
- [ ] `can-i-deploy` is invoked with target participant/version/environment when sufficient evidence exists.
- [ ] Deployments are recorded after rollout actually succeeds.
- [ ] Publishing SCC stub artifacts is not confused with publishing Pact consumer contracts.

## Conclusion

**Publishing consumer contracts with a build plugin or Pact Broker CLI** turns Pact JSON generated from a consumer test into a **versioned integration requirement shareable across teams**. The Gradle plugin is convenient when workflows are tightly tied to the build; Broker CLI is flexible across Maven, Gradle, and polyglot systems. Both approaches are equivalent in goal when they publish the exact contract, participants, and consumer version.

A trustworthy process does not stop when `pactPublish` or `pact-broker publish` reports success. It ensures **consumer tests ran → fresh Pact files with complete interactions → accurate version/branch metadata → Broker received the right contract → provider verification supplied compatibility evidence → release gate checked per environment**. This structure enables Java/Spring teams to catch breaking changes before deployment, rather than having a `pacts` folder or a `BUILD SUCCESS` line create a false sense of security.
