# Creating, Inspecting, and Managing the Pact File Directory

In Pact contract testing, running consumer tests produces more than a **PASS/FAIL** result: it can also generate one or more **pact files** containing the interactions the consumer requires the provider to satisfy. Those JSON files serve as input for provider verification and Pact Broker to know “which behaviors this consumer version depends on”. If the Pact directory is empty, contains pacts from an old build, has wrong participant names, or gets overwritten by parallel tests, the pipeline may stay green while actually **failing to verify the integration relationships that need protection**.

This lesson belongs to the **Pact consumer** chapter, focusing on the pact file lifecycle in Java/Spring: generating from consumer tests, locating the output directory, inspecting content and completeness, isolating each build, managing files in CI/CD, publishing to Pact Broker, and resolving common errors. The goal is to clearly distinguish the **locally generated Pact file**, the **post-build stored artifact**, and the **contract/version registered in the Broker**. Spring Cloud Contract is noted where confusion with stub generation commonly arises.

## 1. What Is a Pact File, and at Which Step Is It Created?

Suppose `checkout-service` calls `catalog-api`'s REST API to retrieve product pricing. In the consumer test, the checkout team describes:

- `GET /products/sku-42` as the expected request.
- `200 OK` with JSON containing `sku`, `price.amount`, `price.currency` as the response checkout needs.
- `product sku-42 has a price` as the provider state to prepare during provider verification.
- `checkout retrieves a product price` as the interaction description so readers understand the business need.

When the consumer test integrates properly with the Pact mock server and completes, Pact JVM writes the contract as a JSON file per consumer-provider pair. A **common** location in Maven projects is `target/pacts/`, while Gradle projects may use `build/pacts/`. These are build-structure examples, **not fixed paths applicable to every Pact JVM version**: the actual path depends on the version, working directory, and `pact.rootDir` or build configuration chosen.

```text
checkout-service/
├── src/
│   └── test/
│       └── java/
│           └── .../CheckoutCatalogPactTest.java
└── target/
    └── pacts/
        └── checkout-service-catalog-api.json
```

**A Pact file is not the result of taking OpenAPI and renaming its extension to JSON.** Its content is generated from tested interactions and may contain requests, responses, matching rules, generators, and Pact specification metadata. The filename usually reflects the consumer-provider pair, though it is not the sole mechanism identifying participants: check `consumer.name` and `provider.name` **inside the file** as well.

### 1.1. Distinguishing three artifact layers

| What is stored | Common location | Purpose | Properties to manage |
|---|---|---|---|
| **Local Pact JSON** | Consumer test output directory | Describes consumer expectations toward provider | Generated from tests; may be replaced on rebuild |
| **CI artifact** | CI job artifact storage | Enables inspect/reproduce/publish and debugging | Must tie to a specific build, with retention policy |
| **Pact on Pact Broker** | Pact Broker registry | Links contract with consumer version, branch, and provider verification | Publish under immutable versions, avoid stale data |

Do not treat the presence of a `.json` file in the directory as proof that **consumer tests just passed**. The file might remain from a previous build. Nor should pushing the file to an artifact store be confused with publishing the contract/version to Pact Broker: the two actions have different purposes and metadata.

## 2. Pact File Generation Flow with Pact JVM/JUnit 5

A typical consumer contract test flow:

```mermaid
flowchart TD
    A["Build starts with clean pact output directory"] --> B["JUnit 5 runs Pact consumer tests"]
    B --> C["@Pact builds interaction from DSL"]
    C --> D["Pact mock server receives real client request"]
    D --> E{"Request and assertions pass?"}
    E -->|No| F["Test fails: do not publish contract as passing evidence"]
    E -->|Yes| G["Pact JVM writes pact JSON file"]
    G --> H["Inspect pact directory and contents"]
    H --> I{"Complete, right consumer/provider, not stale?"}
    I -->|No| J["CI fails: fix config, test, or artifact"]
    I -->|Yes| K["Store artifact and publish exact consumer version to Broker"]
```

**The Pact file comes after describing and executing interactions**, rather than being hand-crafted before writing tests. Pact writing may be controlled by the JUnit/extension lifecycle or library configuration; never assume an untested `@Pact` method produces trustworthy evidence.

### 2.1. Consumer test example capable of generating a file

The snippet below illustrates JUnit 5, Pact JVM, and the consumer's real client:

```java
@ExtendWith(PactConsumerTestExt.class)
@PactTestFor(providerName = "catalog-api")
class CheckoutCatalogPactTest {

    @Pact(consumer = "checkout-service")
    RequestResponsePact productPrice(PactDslWithProvider builder) {
        return builder
            .given("product sku-42 has a price")
            .uponReceiving("checkout retrieves a product price")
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
    @PactTestFor(pactMethod = "productPrice")
    void checkoutCanReadProductPrice(MockServer mockServer) {
        CatalogClient client = new CatalogClient(mockServer.getUrl());

        ProductPrice price = client.getPrice("sku-42");

        assertEquals("USD", price.currency());
        assertTrue(price.amount().compareTo(BigDecimal.ZERO) > 0);
    }
}
```

Imports and the `CatalogClient`, `ProductPrice` classes are omitted; this is an integration example requiring Pact consumer JUnit 5/JUnit Jupiter dependencies and corresponding Java implementations. The test uses `MockServer`'s URL, never calling the real `catalog-api`.

Three things make the pact file meaningful:

1. **Accurate participant names:** `checkout-service` is the consumer, `catalog-api` is the provider. Names must stay consistent with the pipeline and provider verification.
2. **Interaction exercised by real client code:** the mock server must see the request Pact defines; if the client does not call the mock or calls the wrong path, the test should not be treated as passing.
3. **Assertions check consumer behavior:** not only returning a sample response, but verifying checkout code reads the required fields.

`@PactTestFor(pactMethod = "productPrice")` points to the **Java method name** annotated with `@Pact`. Renaming the method while forgetting to update the reference can cause the test not to find the Pact. `given(...)` only records the provider state name; it does not seed a database in the consumer test. The corresponding provider state handler is written on the provider side.

## 3. Setting the Pact Output Directory for Maven/Gradle

The output directory should have three qualities: **predictable**, **isolated per build/job**, and **within CI artifact collection scope**. Pact JVM supports configuring the root directory for pact files via the JVM system property `pact.rootDir` in commonly used version lines. Verify this property against your Pact JVM version and avoid changing it between the test run and the publish step.

### 3.1. Configuration illustration in Maven

Example system property configuration in Maven Surefire:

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

This is a **configuration snippet**, not a complete `pom.xml`. You can use an absolute path or a build directory computed from project settings. When a module runs from another working directory, a relative path may not point where the pipeline expects; for determinism, pass the property from CI using a workspace-rooted path.

After consumer tests, illustrative structure:

```text
target/
├── surefire-reports/
└── pacts/
    ├── checkout-service-catalog-api.json
    └── checkout-service-pricing-api.json
```

Two files reflect **one consumer with two providers**. Each pair should carry accurate identities inside the artifact; the number of files depends on which interactions/tests actually ran and how Pact JVM organizes output per version.

### 3.2. Configuration illustration in Gradle

With Gradle Groovy DSL:

```groovy
tasks.named('test', Test) {
    useJUnitPlatform()
    systemProperty 'pact.rootDir', layout.buildDirectory.dir('pacts').get().asFile.absolutePath
}
```

This is one way to declare the property for the test task, not a Pact requirement that every project must use `build/pacts`. If there are multiple test tasks such as `unitTest`, `contractTest`, or `integrationTest`, ensure the property is passed to the **exact task running Pact consumer tests**.

In a multi-module project, avoid having independent modules write into a single shared directory unless safe merging/serialization is explicitly designed. You can organize it as:

```text
checkout-service/build/pacts/
shipping-service/build/pacts/
billing-service/build/pacts/
```

If CI needs to gather pacts from multiple modules, collect artifacts from each module and inspect participant pairs before merging. Do not blindly copy every `.json` file into a common folder and publish unchecked.

### 3.3. When should you override the default directory?

Choose a custom path when:

- CI produces artifacts in a fixed directory for convenient uploading.
- A monorepo has multiple independently built JVM consumers.
- Multiple test variants or JDK/Pact versions require separated outputs.
- You want to prevent parallel tests from concurrently writing to the same file.

There is no need to change the default just for a “prettier path”. What matters is that **wherever tests write files, the inspection and publish steps read from that exact same place**.

## 4. What Inside the Pact JSON Needs Inspection?

A pact file is typically a JSON object carrying both participant identities, an `interactions` array, and metadata. Abbreviated example, solely to explain structure:

```json
{
  "consumer": { "name": "checkout-service" },
  "provider": { "name": "catalog-api" },
  "interactions": [
    {
      "description": "checkout retrieves a product price",
      "providerStates": [
        { "name": "product sku-42 has a price" }
      ],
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
            "currency": "USD"
          }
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

**This is not a verbatim copy of the file Pact JVM would generate from the Java snippet in section 2.** Actual files may include `matchingRules`, sample values, metadata, or altered field shapes depending on the Pact specification/version; notably, Pact V4 supports different interaction representations. When evaluating real files, use a parser/validator compatible with **the exact Pact version** and never assume every field matches this illustration.

Conceptual inspection checklist:

| Item to inspect | Verification question | Consequence if wrong |
|---|---|---|
| `consumer.name` | Does it match the application running the test? | Broker binds contract to wrong participant |
| `provider.name` | Does it match the provider to be verified? | Provider fails to find Pact to verify |
| `interactions` | Are expected interactions present and non-empty? | Missing integration requirements |
| `description` | Does it clearly state behavior and distinguish cases? | Hard to debug and review diffs |
| `providerStates`/state | Can test preconditions be set up on provider? | Provider verification cannot reproduce data |
| `request` | Do method/path/query/headers/body match what client sends? | Wrong or incomplete interface check |
| `response` | Do status, headers, body, and matchers reflect consumer needs? | Missed mismatches or false failures |
| `matchingRules`/`generators` | Are types, formats, and dynamic data described accurately? | Brittle or overly loose contract |
| `metadata.pactSpecification` | Do provider verifier/Broker support this specification version? | Tooling compatibility error |

One key criterion: **a parseable JSON file is not enough to be considered a valid and meaningful pact**. You must also verify schema validity, correct participants, proper interactions, origin from consumer tests, and alignment with real test goals.

### 4.1. Matchers are part of the content, not just response examples

With `stringType("sku", "sku-42")` and `decimalType("amount", 89.90)`, the Pact file may store matching rules separate from the example body. Opening the JSON, seeing `amount: 89.90`, and concluding the provider must return **exactly 89.90** can be a misreading: the matcher may only require a numeric type.

Conversely, `stringValue("currency", "USD")` expresses a concrete expectation for currency. When reviewing, inspect both the **example body** and **matching rules**. Manually editing values in JSON after tests generate the file can cause body and matchers to no longer reflect the real client.

## 5. Checking Completeness of the Pact File Directory

A post-build check should answer at least four questions:

1. **Were fresh artifacts generated?** Does the directory contain Pact files after consumer tests complete?
2. **Do the files belong to the right build?** Were the workspace and output directory cleaned properly before tests?
3. **Is the integration pair set right?** For instance, checkout must have Pacts for `catalog-api` and `pricing-api`; not just “at least one random JSON”.
4. **Are critical interactions present?** A skipped test can leave the pact missing the `404` or validation error scenario.

Do not substitute a simplistic check like “folder exists” for those four questions. The folder might be pre-created by Gradle/Maven, or left over from a prior build. **Even a valid file can be a stale artifact.**

### 5.1. Manual checks when debugging

During a debug session, a developer can:

- Check the test report first: which consumer Pact tests ran, passed, failed, or were skipped?
- Confirm the `pact.rootDir` value on the test-running JVM.
- List filenames in the Pact output directory.
- Open a pact JSON to inspect `consumer.name`, `provider.name`, `interactions`, `request`, `response`, `matchingRules`, `metadata`.
- Compare the interaction list against the `@Pact` and `@Test` methods currently executed.
- Inspect the Pact diff between two builds: which paths, required fields, matchers, or statuses changed?

Illustrative **satisfactory** directory tree when a consumer calls two providers:

```text
build/pacts/
├── checkout-service-catalog-api.json
└── checkout-service-pricing-api.json
```

Yet the right filename alone is not enough. If `checkout-service-catalog-api.json` contains `provider.name = inventory-api` due to misconfiguration, treat it as an error.

### 5.2. Interaction coverage verified by business cases

Catalog example with three cases:

| Desired interaction | Corresponding consumer test | Evidence to verify in Pact |
|---|---|---|
| `checkout retrieves an available product` | `canReadAvailableProduct` | `200` and price fields |
| `checkout requests an unknown product` | `handlesMissingProduct` | `404` and error schema |
| `checkout handles unavailable product` | `handlesUnavailableProduct` | Agreed response/status |

If this build's Pact contains only the first interaction when all three tests are required, investigate: were tests skipped? Does `@PactTestFor(pactMethod=...)` point to the wrong method? Was output overwritten during parallel execution? Do tests run in a task not invoked by CI? Those issues differ from a provider verifier reporting a response mismatch.

**There is no fixed standard number of interactions for all applications.** Base count/name checks only on the list of real consumer use cases, avoiding hardcoding `3` just because the example has three cases.

## 6. Avoiding Stale Pact Files, Overwrites, and Parallel Test Collisions

This area is commonly overlooked in directory management. Individual consumer tests may run fine, yet the final artifact still fails to reflect the full suite if output is shared unsafely.

### 6.1. Stale files left over from a previous build

Scenario:

1. Build A has interactions A1 and A2 and generates a pact containing A1+A2.
2. A developer deletes test A2.
3. Build B runs in an uncleaned workspace.
4. An old Pact file or library-specific merge/overwrite behavior leaves interaction A2 in the final artifact even though B no longer tests it.

Conversely, if build B only writes new interactions and drops A1 due to overwrite settings, the provider is no longer checked against a requirement that still exists.

To reduce risk:

- Run builds in a **clean workspace** or clean **only the job's Pact output directory** before running consumer tests.
- Never accidentally delete source folders, user data, or Pacts belonging to another concurrent job.
- After tests, verify the file list and interactions against the expected suite.
- Upload artifacts from the current run itself rather than arbitrarily merging with yesterday's output.
- Do not treat a newer timestamp or larger file size as the sole indicator of completeness.

In this document, “cleaning” refers to **CI operational rules**, not instructions to run destructive commands directly on a repository without confirming workspace and ownership.

### 6.2. Multiple tests writing to the same Pact file

In common setups, multiple interactions for the **same consumer-provider pair** are merged into one pact file. That is convenient, yet risky if multiple test processes/modules/CI jobs write to the exact same path and filename.

For example, two independent JUnit JVMs both trying to write:

```text
shared/pacts/checkout-service-catalog-api.json
```

Overwrites, missing interactions, or half-written files read by another job can occur. Exact parallel merge behavior and support depend on Pact JVM version and configuration; **do not assume every parallel mode merges safely**.

Safer ways to organize:

- Use one controlled consumer contract test task per participant or module.
- If tests run in parallel, separate output directories per process/job and **merge using a verified tool/behavior**, avoiding plain file copying that overwrites files of the same name.
- Do not publish Pacts until all relevant tests and artifact checks finish.
- When using multiple `@Pact` methods, verify all interactions appear in the final file.
- Ensure cleaning job A's output never deletes artifacts in use by job B.

### 6.3. Multi-module/multi-consumer in a monorepo

A monorepo may contain `checkout-service`, `billing-worker`, and `mobile-bff`. Even within the same Git repository, independently deployed applications should carry consumer identities and versions matching their deployment units.

```text
monorepo/
├── checkout-service/
│   └── build/pacts/checkout-service-catalog-api.json
├── billing-worker/
│   └── build/pacts/billing-worker-payment-api.json
└── mobile-bff/
    └── build/pacts/mobile-bff-catalog-api.json
```

If the same Git SHA is used as the version for multiple participants, ensure the pipeline understands which commit/build of each app that SHA belongs to. **Do not name every consumer `monorepo`** if in reality each application has an independent deployment lifecycle.

## 7. Configuring the Pact File Publish Source in CI/CD

Suppose consumer tests pass and populate `build/pacts`. A pipeline must collect artifacts and publish them to Pact Broker with version metadata.

```mermaid
sequenceDiagram
    participant T as Consumer test job
    participant A as CI artifact store
    participant B as Pact Broker
    participant P as Provider CI
    participant D as Deploy pipeline
    T->>T: Clean output then run Pact consumer tests
    T->>T: Verify Pact JSON / expected interactions
    T->>A: Store Pact artifact + build identity
    T->>B: Publish pact + consumer version + branch
    B-->>P: Relevant pacts to verify
    P->>P: Verify provider with @State and real target
    P->>B: Publish verification + provider version
    D->>B: can-i-deploy for environment
```

### 7.1. Publishing example with Pact Broker CLI

Sample command (assuming CLI is installed and Pact files are in place):

```bash
pact-broker publish build/pacts \
  --consumer-app-version "$CONSUMER_SHA" \
  --branch "$BRANCH_NAME" \
  --broker-base-url "$PACT_BROKER_URL" \
  --broker-token "$PACT_BROKER_TOKEN"
```

Illustrative environment variables:

- `CONSUMER_SHA`: an **immutable** commit SHA or build identifier corresponding to the consumer code that produced the pact.
- `BRANCH_NAME`: the build's actual branch, used for pact selection and development flows.
- `PACT_BROKER_URL`: Broker URL accessible to the pipeline.
- `PACT_BROKER_TOKEN`: authentication credential stored in CI's secret manager, never committed to source code, pact JSON, or logs.

`--consumer-app-version` carries the **consumer's version**, not the provider's version. When provider CI verifies pacts, results must attach to the **provider version of the build under test**. Never publish different contract contents under the same immutable version; doing so makes compatibility evidence untraceable or rejected by Broker policy.

Before running the publish command, CI should verify:

1. Consumer tests completed successfully.
2. The Pact directory is non-empty and contains only pacts from the current build.
3. Consumer/provider names and required interactions were checked.
4. Version/branch came from accurate build metadata.
5. Credentials and network access to the Broker are configured securely.

If CI publishes on test failure or before inspecting artifacts, the Broker can receive stale expectations, causing false greens or false reds for the provider.

### 7.2. An artifact store does not replace a Broker

A CI artifact store is useful for inspecting a job's local files, downloading for debugging, or retaining build evidence. However, it typically does not natively know:

- Which provider version verified which pact.
- Which consumer version is running in production.
- Which consumer-provider pair has pass/fail results for a specific environment.
- Whether a new provider version can be deployed without breaking active consumers.

Pact Broker provides a participant/version/verification/deployment model to answer those questions. After publishing pacts and provider verifications, pipelines can use `can-i-deploy` to check before release, and record successful deployments so environment data stays current.

### 7.3. Should pact files be committed to Git?

Some projects have a policy to commit pact files, though in consumer-driven workflows using Pact Broker it is usually easier to **generate pacts in CI, publish by version, and retain traceable artifacts**, rather than committing/editing generated files as a manual contract source.

Trade-offs:

| Option | Benefit | Risk/control needed |
|---|---|---|
| Do not commit generated pacts, publish from CI | Avoids noisy generated-artifact diffs; source is consumer tests | CI must reliably retain and publish; needs artifact retention for debugging |
| Commit Pact files to repo | Easy to review JSON changes next to test code, Git history | Easy to forget regeneration; merge conflicts and risk of file drifting from tests |
| Store both CI artifacts and Pact Broker | Can inspect build artifacts and cross-check compatibility | Must align source of truth and versions, avoiding two diverging copies |

If an organization chooses to commit files, CI should still verify the committed file matches the current commit's consumer test output. Never check merely that the Git repository happens to contain a JSON file.

## 8. Pact Versioning and Detecting Breaking Changes

Suppose `checkout-service` initially uses `price.amount` as a number. Later, `catalog-api` changes `price` into a string:

```json
{
  "sku": "sku-42",
  "price": "89.90 USD"
}
```

A consumer Pact still requires:

```json
{
  "sku": "sku-42",
  "price": {
    "amount": 89.90,
    "currency": "USD"
  }
}
```

This is a **breaking change** for a consumer reading `price.amount` and `price.currency`. If the pact JSON is published under the right consumer version and provider CI runs the verifier against the new build, the structural mismatch can be caught before deployment.

Yet poor directory management introduces two failure modes:

- **Publishing a stale file**: checkout changed its expectations, yet CI still uploads the pact from a previous run. Provider verifies a contract that no longer reflects the new client.
- **Publishing a file missing interactions**: checkout still uses `GET /products/{sku}`, yet tests or merges dropped that interaction. The provider could delete the endpoint without seeing errors from the published pact.

Thus, Pact Broker quality depends on input artifact quality. The Pact directory must be treated as a **build output requiring inspection and provenance management**, not an unconditional “dumping ground for JSON files”.

### 8.1. When a consumer adds a new interaction

For example, checkout starts calling `GET /products/sku-42/availability`:

1. Write a new consumer Pact test for availability.
2. Run tests and verify the new interaction appears in the `checkout-service` → `catalog-api` pact.
3. Inspect the contract diff: new request has the right path/headers, response includes only what checkout uses.
4. Publish the new pact with a **new consumer version**, without overwriting the meaning of older versions.
5. Provider CI verifies the new pact; if not yet supported, the mismatch result guides coordination between both teams.
6. Deploy the consumer only when compatibility evidence with the provider version in the target environment passes requirements.

This is the **consumer-first** flow: the consumer defines a new need, and the provider verifies its ability to serve it.

### 8.2. When an interaction is removed

Removing an interaction from a **new consumer version's** pact does not mean every older consumer version in production has stopped using it. Pact Broker needs accurate deployment/release records to know which consumer versions remain active. Never delete participant names, wipe all old pacts, or force the provider to verify only the newest version and declare it safe while older consumers are still running.

## 9. Pact File, Stub, and Spring Cloud Contract: Do Not Confuse Artifacts

In Java/Spring, two workflows are often conflated:

| Element | Pact | Spring Cloud Contract |
|---|---|---|
| Interaction definition | `@Pact` and Pact DSL in consumer tests | Groovy/YAML DSL or supported contract format |
| Primary local output | Pact JSON containing consumer-provider pair and interactions | Provider generated tests and stub mappings/artifacts |
| How consumer tests | Uses Pact mock provider serving interactions in tests | Uses Stub Runner with SCC-generated stubs |
| How provider verifies | Pact verifier loads/reads pact and executes interactions against provider | Generated provider tests from SCC DSL |
| Version management | Pact Broker holds contract/verification/deployment records | Git/artifact repository/CI is the typical focus |
| Can output files be swapped directly? | Not by default | Not by default |

A `checkout-service-catalog-api.json` file created by Pact is **not automatically a WireMock stub mapping**. WireMock has its own request mapping format; SCC has a process to generate stubs from contract DSL. Conversely, an SCC stub JAR is not automatically a Pact publishable to Pact Broker.

If an organization uses both tools at different boundaries, separately manage **sources of truth**, artifact generation locations, formats, versions, and the test types that consume them. Do not drop everything into a `contracts` folder and let the pipeline guess the tool by file extension.

## 10. Security, Reproducibility, and Retention Policies

Pact files can contain request headers, body examples, query strings, and provider state values. All of these may appear in CI artifacts and the Broker; **never put tokens, passwords, API keys, real customer data, or sensitive PII into sample pacts**.

Key principles:

- **Example data is dummy data:** use `sku-42`, `cus-test`, dummy tokens; never replay production queries to generate Pacts.
- **Auth headers:** record only the headers/formats the consumer genuinely depends on; avoid storing live credentials.
- **Artifact access control:** restrict CI artifact store and Pact Broker access on a need-to-know basis; avoid printing publish tokens to stdout.
- **Provenance:** maintain links among artifacts, Git commit/build IDs, and consumer test results.
- **Retention:** define CI artifact retention periods; Broker versions/deployments follow separate retention policies—never arbitrarily purge data still needed by release gates.
- **Reproducibility:** pin dependencies and Pact specification versions under control; identical code and fixtures should produce semantically equivalent pacts, avoiding random values or timestamps that create spurious diffs.
- **No manual JSON edits:** change contracts by updating consumer tests and rerunning them so artifacts reflect tested behavior.

When reviewing a PR, distinguish “real contract changes” from insignificant churn such as random example values. Use stable matchers and fixtures so Pact runs do not generate diffs from current timestamps, random UUIDs, or test execution order.

## 11. Common Pitfalls When Managing the Pact Directory

| Symptom | Possible cause | Resolution |
|---|---|---|
| `pacts` directory is empty | Tests didn't run, tests failed, wrong output path, or extension not activated | Check test report, `pact.rootDir`, and JUnit config |
| Pact exists yet misses interactions | Tests skipped, `@PactTestFor` unlinked, or write/merge missed entries | Cross-check suite with `interactions` and executed tasks |
| File has wrong consumer/provider name | Annotations or participant names vary by environment | Pin logical names and verify internal metadata |
| Directory contains Pact from prior build | Uncleaned workspace, reused output | Isolate/clean exact output before run and inspect fresh artifacts |
| Parallel tests drop interactions | Multiple processes writing one shared file | Separate outputs and coordinate aggregation/publish after tests complete |
| CLI reports Pact file not found | Publish path differs from actual output | Align test config, artifact collection, and publish path |
| Broker receives wrong version | Consumer version pulled from provider job or using `latest` | Use immutable consumer Git SHA/build ID that generated the pact |
| Provider verifier doesn't see contract | Pact unpublished, wrong provider name, or selectors | Check publish output, participant/branch/version |
| Broker reports missing evidence on deploy | Verification result/deployment record incomplete | Publish provider results by version and record deployment |
| JSON body matches yet verify fails | Headers/query/matchers/provider state differ from expectation | Read full interaction, `matchingRules`, and verifier output |
| Pact file contains sensitive data | Copied tokens/PII from real requests | Replace with dummy fixtures, rotate exposed credentials, enable secret scanning |
| Stub JAR exists yet no Pact JSON | Pipeline runs SCC instead of Pact consumer tests | Distinguish each tool's formats and artifact generation steps |

### 11.1. Diagnosing failures in the right order

When a Pact is not published or the provider cannot find interactions, investigate in order:

```text
Did consumer tests run and PASS?
    |
    +-- No -> fix client test/extension/fixture
    |
    +-- Yes -> right pact.rootDir directory?
                     |
                     +-- No -> fix output path
                     |
                     +-- Yes -> JSON file has right identities & interactions?
                                    |
                                    +-- No -> fix pact/test/merge
                                    |
                                    +-- Yes -> did CI publish right version/branch?
                                                   |
                                                   +-- No -> fix publish step
                                                   |
                                                   +-- Yes -> provider selectors/verification
                                                          and Broker deployment metadata
```

Do not jump straight to modifying provider business code when the actual failure is CI reading the wrong Pact directory.

## 12. Practice Exercise: Assessing Whether a Directory Is Ready to Publish

Suppose the consumer pipeline just ran and produced:

```text
build/pacts/
├── checkout-service-catalog-api.json
├── checkout-service-pricing-api.json
└── legacy-checkout-inventory-api.json
```

The current requirement for `checkout-service` is to call **only two providers**: `catalog-api` and `pricing-api`. Answer:

1. Where did `legacy-checkout-inventory-api.json` come from? Is it from an active test or a leftover file? **Do not rush to publish** before determining its origin.
2. Does each file have `consumer.name = checkout-service` and the corresponding `provider.name`?
3. Do `catalog-api`'s interactions include both the successful price retrieval branch and the missing-product branch used by the consumer?
4. Were the Pacts generated by the **current run** and only after consumer tests passed?
5. Does the consumer version used during publish match the current build?

If the legacy file is stale output, the sensible action is cleaning the job's output scope, rerunning the right suite, and confirming only the two expected contract pairs appear. If the inventory file comes from an unlisted new feature, update the integration inventory and test coverage rather than deleting files automatically by name.

**Scenario conclusion:** only when provenance is clear, the interaction set is accurate, and the version is exact are the files eligible to be published as compatibility evidence.

## 13. Checklist for Operating the Pact File Directory

- [ ] Consumer Pact tests are properly integrated with the JUnit 5 extension and use the real client against the mock server.
- [ ] Every required `@Pact` has a corresponding consumer test that actually executes.
- [ ] `consumer.name` and `provider.name` are stable and match the integration pair.
- [ ] Pact output path (default or `pact.rootDir`) is defined and passed accurately to the test task.
- [ ] Workspace/output directory is isolated across builds or safely cleaned before runs.
- [ ] CI proceeds only when consumer tests pass and Pact files are generated.
- [ ] Verify Pact JSON is valid and metadata/Pact specification version are supported by the toolchain.
- [ ] Verify all expected provider pair files and interactions are present, not merely that the folder exists.
- [ ] No stale pacts, conflicting names, or files overwritten by parallel runs.
- [ ] Matchers, requests, and responses describe only what the consumer uses without locking unused fields.
- [ ] Pact files contain no real credentials, PII, or sensitive data.
- [ ] Artifacts are stored with build ID/SHA and appropriate retention for debugging.
- [ ] Publish command reads the exact directory of the current run and uses an immutable consumer version and branch.
- [ ] Provider CI selects relevant pacts, verifies against real builds, and publishes verification results with the right provider version.
- [ ] Deployment pipeline uses `can-i-deploy` with environment data and records deployments upon success.
- [ ] Do not equate Pact JSON with OpenAPI documents or SCC-generated stub JARs/WireMock mappings.

## Conclusion

**Creating a pact file** is the output of a consumer test whose interactions were exercised; **inspecting a pact file** confirms the artifact is fresh, has the right participant pair, has complete request/response/matchers, and is neither incomplete nor stale; **managing the pact file directory** protects isolation, provenance, and versioning across every build. Only when those steps succeed does publishing Pacts to the Broker supply trustworthy input for provider verification and `can-i-deploy`.

Pact JVM, Pact Broker, and CI/CD form a chain of evidence: **consumer client works against mock → artifact reflects exact contract → real provider verifies contract → system decides deployment based on active versions**. A carefully managed Pact directory helps detect integration-breaking changes early instead of creating a false sense of security from pre-existing JSON files.