# Publishing Two Applications and Their Contract to a Local Pact Broker

This exercise builds a complete consumer-driven contract testing workflow for two Java/Spring applications: `checkout-service` is the consumer calling `pricing-service`; `pricing-service` is the provider returning price quotes. The two applications use Pact to describe the interaction, while a **local Pact Broker** stores Pacts, provider verification results, and relationships between application versions.

The expected outcome is visibility inside the Broker showing which consumer version published the Pact, which provider version verified that Pact, and whether the verification succeeded or failed. This provides the evidence the team uses to make integration decisions. The Broker does not run tests on behalf of the applications, does not replace the provider implementation, and cannot automatically know which applications are deployed unless the pipeline records deployments.

This lesson belongs to the **Hands-on Project** chapter of the `ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING` module. The module guides contract testing automation in Java/Spring using Pact, Pact Broker, and Spring Cloud Contract, from consumer interactions to provider verification and stub generation, while practicing data isolation, version management, detecting integration-breaking changes, and CI/CD integration.

**Exercise objectives:**

- Start Pact Broker and PostgreSQL locally.
- Write a consumer test that generates a Pact for the quote-creation interaction.
- Publish `checkout-service`'s Pact to the Broker.
- Configure `pricing-service` to fetch the Pact from the Broker and verify it against a real HTTP server.
- Prepare provider state so the request is verified against deterministic data.
- Publish the provider verification result tied to the provider version.
- Read the Pact/verification matrix and understand the limits of its results.
- Use immutable versions and branch metadata to trace both applications.

## 1. Lab Model and Component Responsibilities

The two applications are independent codebases:

| Component | Role | Responsibility |
|---|---|---|
| `checkout-service` | Consumer | Sends quote creation requests; defines the response checkout needs; generates and publishes Pacts |
| `pricing-service` | Provider | Receives real requests; prepares provider state; runs provider verification; publishes results |
| Pact Broker | Contract registry | Stores Pacts, application versions, verification results, and relationships between them |
| PostgreSQL | Broker database | Persists Broker data |
| Pact CLI / Pact JVM | Testing and publishing tools | Generates, publishes, fetches, and verifies Pacts according to the workflow |

Overall flow:

```mermaid
flowchart TD
    C[checkout-service consumer test] -->|Creates pact file| P[Pact artifact]
    P -->|Publish with consumer version| B[(Local Pact Broker)]
    B -->|Provider verifier fetches pact| V[pricing-service provider verification]
    S[Provider state handler] -->|Prepares test data| V
    V -->|Real HTTP request| A[pricing-service Spring application]
    A -->|Actual response| V
    V -->|Publish verification result with provider version| B
    B --> M[Consumer-provider compatibility matrix]
```

The consumer test typically calls a mock server started by Pact to confirm that the client produces the right request and handles the response per the Pact. Provider verification sends requests to the real provider application in the test context. Both steps verify different sides of the same interaction.

## 2. Preparing the Workspace for Both Applications

A lab workspace can be organized as follows:

```text
contract-lab/
  broker/
    compose.yaml
  checkout-service/
    pom.xml
    src/main/java/
    src/test/java/
  pricing-service/
    pom.xml
    src/main/java/
    src/test/java/
```

Both applications can live in the same multi-module repository or in two separate repositories. What must be preserved is independent versioning and build identity. Pact Broker is shared infrastructure; you do not place provider source code inside the consumer module.

Lab conventions:

- Consumer name: `checkout-service`.
- Provider name: `pricing-service`.
- Operation: `POST /v1/quotes`.
- Request body: `sku` and `quantity`.
- Success response: status `201`, `quoteId`, `amount`, and `currency`.
- Provider state: `SKU-42 is available`.
- Broker URL: `http://localhost:9292`.

Consumer and provider names in annotations must match the published pacticipant names consistently. Do not arbitrarily alter hyphens, casing, or service names between the two sides.

## 3. Pinning Lab Versions

Before standing up the Broker, agree on a version matrix:

| Component | Version rule |
|---|---|
| Pact Broker image | Pin a specific tag or approved image digest |
| PostgreSQL image | Pin major/minor or digest per team standard |
| Pact JVM consumer | Use a version tested with current JUnit/Spring |
| Pact JVM provider | Keep a compatible version synchronized with consumer |
| Pact Broker CLI | Pin version and store in the build environment |
| Java / Spring Boot | Follow each application's toolchain and dependency management |

Do not use the `latest` tag in reproducible pipelines. The examples below use environment variables to select pinned Pact Broker images so the team can upgrade intentionally and record changes.

Consumer and provider do not necessarily have to use the same Spring Boot version, but Pact JVM and JUnit integration must be compatible with each application's test runtime. Do not upgrade Pact JVM independently in one module without checking provider verification and Pact format compatibility.

## 4. Standing Up a Local Pact Broker with Docker Compose

Create the Compose configuration in the `broker` directory. The example below binds the Broker to loopback so only the local machine can reach it; PostgreSQL does not publish a port to the host:

```yaml
services:
  postgres:
    image: ${POSTGRES_IMAGE:-postgres:16}
    environment:
      POSTGRES_USER: pact
      POSTGRES_PASSWORD: local-only-change-me
      POSTGRES_DB: pact_broker
    volumes:
      - pact-postgres-data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U pact -d pact_broker"]
      interval: 5s
      timeout: 3s
      retries: 20

  pact-broker:
    image: ${PACT_BROKER_IMAGE:?Set a pinned Pact Broker image}
    depends_on:
      postgres:
        condition: service_healthy
    environment:
      PACT_BROKER_DATABASE_URL: postgres://pact:local-only-change-me@postgres:5432/pact_broker
      PACT_BROKER_BASE_URL: http://localhost:9292
    ports:
      - "127.0.0.1:9292:9292"

volumes:
  pact-postgres-data:
```

This is a local lab configuration. The database password value is only an example; replace it with a suitable local secret and never use it in shared environments. Before running, set `PACT_BROKER_IMAGE` to a pinned image tag/digest and `POSTGRES_IMAGE` to a team-approved PostgreSQL image.

Start the stack:

```bash
docker compose -f broker/compose.yaml up -d
```

Open `http://localhost:9292` to access the Broker. If it cannot connect, check container status, Broker and PostgreSQL logs, the database URL, database health, and whether port `9292` is occupied by another application.

### 4.1. Why Does the Broker Need a Separate Database?

Pact Broker stores Pact content, consumer/provider versions, branches/tags, verification results, and deployment/release records. The PostgreSQL volume preserves data across Broker container restarts. If you delete the volume, you also delete the lab's registry history.

Avoid using an in-memory database for a lab where you want to observe versions and verifications across multiple runs. When resetting the lab, be clear about which data a volume-deletion command will wipe.

### 4.2. Verifying Broker Readiness

Only run consumer publishing once the Broker is accepting requests. Check startup logs and visit the Broker UI/API. If the container is in a restart loop, fix the database connection first; consumer tests do not need to re-run just because the Broker was not ready.

A local Broker can run without authentication for learning purposes. Keep its port bound to loopback. When moving to a shared Broker, configure authentication, TLS, database backups, and access controls before uploading internal Pacts.

## 5. Adding the Pact Consumer Dependency to checkout-service

With Maven and JUnit 5, add the Pact consumer test dependency in `test` scope:

```xml
<properties>
    <pact.version>${pact.version}</pact.version>
</properties>

<dependencies>
    <dependency>
        <groupId>au.com.dius.pact.consumer</groupId>
        <artifactId>junit5</artifactId>
        <version>${pact.version}</version>
        <scope>test</scope>
    </dependency>
</dependencies>
```

`PINNED_PACT_JVM_VERSION` is a placeholder; replace it with the team-verified Pact JVM version. Use shared dependency management if the project has multiple modules. Never allow production runtime to depend on the Pact consumer test framework.

## 6. Defining checkout-service's Interaction

Example consumer test using Pact JUnit 5. The test defines the request checkout needs to send and the response checkout needs to read:

```java
@ExtendWith(PactConsumerTestExt.class)
class PricingClientPactTest {

    @Pact(consumer = "checkout-service", provider = "pricing-service")
    RequestResponsePact createQuotePact(PactDslWithProvider builder) {
        return builder
            .given("SKU-42 is available")
            .uponReceiving("a request to create a quote")
            .path("/v1/quotes")
            .method("POST")
            .headers(Map.of("Content-Type", "application/json"))
            .body(new PactDslJsonBody()
                .stringType("sku", "SKU-42")
                .integerType("quantity", 2))
            .willRespondWith()
            .status(201)
            .headers(Map.of("Content-Type", "application/json"))
            .body(new PactDslJsonBody()
                .stringType("quoteId", "quote-123")
                .integerType("amount", 250000)
                .stringMatcher("currency", "^[A-Z]{3}$", "VND"))
            .toPact();
    }

    @Test
    @PactTestFor(pactMethod = "createQuotePact")
    void createsQuoteUsingPricingClient(MockServer mockServer) {
        PricingClient client =
            new PricingClient(URI.create(mockServer.getUrl()));

        Quote quote = client.createQuote(
            new CreateQuoteRequest("SKU-42", 2)
        );

        assertThat(quote.amount()).isEqualTo(250000);
        assertThat(quote.currency()).isEqualTo("VND");
        assertThat(quote.quoteId()).isNotBlank();
    }
}
```

Imports and the `PricingClient` constructor depend on your project's source code; this snippet illustrates the Pact JVM JUnit 5 structure. Configure the client to use the mock server URL supplied by Pact in the test. Never let the client call a real pricing environment in this consumer test.

### 6.1. Choosing Matchers Based on Consumer Needs

Pact matchers should describe what the consumer actually needs:

- `sku` must be a string and in this scenario has value `SKU-42`.
- `quantity` must be an integer.
- `quoteId` must be a string; if the consumer depends on a UUID, use an appropriate UUID matcher/expectation.
- `amount` must be an integer matching the representation the client parses.
- `currency` must be an uppercase three-letter currency code.

Do not use exact equality for all dynamic fields such as quote IDs or timestamps when the consumer does not require fixed values. Conversely, do not use matchers so broad that they lose business requirements; for example, `amount` should have a reasonable type/range if checkout computes totals from that field.

### 6.2. Provider State Is Not Created by the Consumer Test

The line `given("SKU-42 is available")` only records the precondition into the Pact. It does not insert `SKU-42` into pricing's database. Because the consumer test runs against a mock server, it does not need the provider database. Provider verification in the later step executes the state handler to prepare real data.

## 7. Running the Consumer Test and Finding the Pact File

Run the tests in the checkout module:

```bash
mvn -pl checkout-service test
```

Pact JVM writes the Pact file to the configured output directory; Maven projects typically use `target/pacts`, while Gradle typically uses `build/pacts`. Verify that the test actually generates the Pact file and that the consumer/provider names inside match the lab.

Before publishing, verify that the test ran and was not skipped; that the Pact file has consumer `checkout-service` and provider `pricing-service`; that the interaction describes `POST /v1/quotes`; that request body, headers, and response matchers are correct; that the provider state is `SKU-42 is available`; and that the Pact file was produced from the exact build/version you intend to publish.

If no Pact file appears, investigate the consumer test runner, Pact output directory, and extension configuration. Do not run publish against an empty directory and assume the Broker received the contract.

## 8. Publishing the Consumer Pact to the Broker

Each consumer build needs an immutable identifying version, usually a Git commit SHA or unique build version. Branch metadata helps the Broker understand which branch the Pact belongs to. For example:

```bash
export PACT_BROKER_URL=http://localhost:9292
export CHECKOUT_VERSION=$(git rev-parse HEAD)
export CHECKOUT_BRANCH=$(git branch --show-current)

pact-broker publish checkout-service/target/pacts \
  --consumer-app-version="$CHECKOUT_VERSION" \
  --branch="$CHECKOUT_BRANCH" \
  --broker-base-url="$PACT_BROKER_URL"
```

This illustrative command uses an installed and pinned Pact Broker CLI. If your project's Pact output directory differs, adjust the path accordingly. When using a Broker with authentication, configure tokens/credentials via a secret store or CLI-supported mechanism; never commit tokens into build files or command logs.

After publishing, open the Broker and verify that pacticipant `checkout-service` appears; that the consumer version matches the commit/build; that the branch is correct; that the Pact links to provider `pricing-service`; that the quote creation interaction is shown in the Pact content; and that publication completed without authentication or version errors.

**Successful publication does not mean the provider has verified the Pact.** At this point, the Broker only holds the contract and consumer version; a provider verification result may not yet exist.

## 9. Preparing pricing-service for Provider Verification

The provider needs the Pact provider verification dependency:

```xml
<properties>
    <pact.version>${pact.version}</pact.version>
</properties>

<dependencies>
    <dependency>
        <groupId>au.com.dius.pact.provider</groupId>
        <artifactId>junit5</artifactId>
        <version>${pact.version}</version>
        <scope>test</scope>
    </dependency>
</dependencies>
```

Use a Pact JVM version compatible with pricing's JUnit 5 and test runtime. Provider verification must send HTTP requests to the real Spring application. You can use `@SpringBootTest(webEnvironment = RANDOM_PORT)` to run an embedded server on a dynamic port.

The provider does not need to import consumer source code. It needs the Pact from the Broker, provider state handlers, the real application, and configuration specifying the provider version.

## 10. Preparing Provider State with a Fixture Service

The Pact interaction requires state `SKU-42 is available`. The provider test must create an `ACTIVE` product and its current price before the verifier sends the request.

Separate fixtures from handlers so transactions and persistence remain explicit:

```java
@Component
@Profile("contract-test")
class PricingContractFixtures {

    private final ProductRepository products;
    private final PriceRepository prices;

    PricingContractFixtures(
        ProductRepository products,
        PriceRepository prices
    ) {
        this.products = products;
        this.prices = prices;
    }

    @Transactional
    public void prepareSku42() {
        prices.deleteBySku("SKU-42");
        products.deleteBySku("SKU-42");

        products.save(new Product(
            "SKU-42",
            ProductStatus.ACTIVE
        ));
        prices.save(new Price(
            "SKU-42",
            "VND",
            125000L
        ));
        products.flush();
        prices.flush();
    }
}
```

The entities and repositories are examples; adjust them to your domain model. Fixtures should run inside a Spring bean transaction; once the method completes successfully, the data is committed before the HTTP request is sent. This matters when the provider server handles requests on a different thread from the test thread.

### 10.1. State Handler Calling the Fixture

```java
@State("SKU-42 is available")
void sku42IsAvailable() {
    fixtures.prepareSku42();
}
```

The state name must exactly match the Pact content fetched by the provider verifier. Do not name a handler `sku42IsAvailable` and assume the method name alone maps the state; Pact relies on annotation/state mapping.

### 10.2. Asserting Data After Preparation

Verify that the product exists, has status `ACTIVE`, and has a valid `VND` price right after fixture setup. If a fixture assertion fails, stop at setup; there is no need to investigate a response mismatch yet. Stale data left in a local database must not be treated as proof that the handler works properly.

## 11. Configuring Provider Verification to Fetch Pacts from the Broker

Example JUnit 5 structure:

```java
@Provider("pricing-service")
@PactBroker
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class PricingProviderPactTest {

    @Autowired
    PricingContractFixtures fixtures;

    @LocalServerPort
    int port;

    @BeforeEach
    void configureTarget(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @State("SKU-42 is available")
    void sku42IsAvailable() {
        fixtures.prepareSku42();
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verifyPact(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
```

This is a skeleton; package imports and Broker configuration must match the pinned Pact JVM version. The `@PactBroker` annotation tells the provider verifier to fetch Pacts from the Broker. `@Provider` must match the provider name in the Pact.

Configure the Broker URL using system properties or Pact JVM configuration supported by your version. Example test run configuration:

```bash
mvn -pl pricing-service test \
  -Dpactbroker.url=http://localhost:9292 \
  -Dpact.provider.version="$PRICING_VERSION" \
  -Dpact.provider.branch="$PRICING_BRANCH" \
  -Dpact.verifier.publishResults=true
```

These properties must be passed into the actual test process. If Maven forks the test JVM, check that Surefire/Failsafe forwards system properties. Never leave the provider version empty or use a generic value such as `local` across multiple commits, because the Broker needs to associate verifications with specific versions.

## 12. Running Provider Verification and Reading Results

The provider verifier performs these steps in order:

1. Resolve selected Pacts from the Broker.
2. Create the provider verification context.
3. Invoke the handler for state `SKU-42 is available`.
4. Send the HTTP request to the pricing Spring application.
5. Receive the real response from the controller/serializer/security stack.
6. Compare status, headers, and body against the Pact.
7. Publish the verification result to the Broker if publication is enabled and the provider version is valid.

If it PASSES, logs must show the right consumer, provider, interaction, and Pact version. If it FAILS, determine whether the failure is in state setup or HTTP comparison. For instance, the provider returning `404` because the fixture did not create the SKU is a setup/behavior error; returning `201` with the wrong amount is a response mismatch.

Do not conclude provider verification succeeded merely because the Maven test process exited with code `0` if the suite was skipped or loaded zero interactions. Check the verified interaction count and report output.

## 13. Publishing Provider Verification Results

A provider verification result must be attached to a provider application version, not just the provider name. For example, `pricing-service` build commit `P-204` verified the Pact published by `checkout-service` version `C-109`.

When `pact.verifier.publishResults` is enabled and the Broker URL/provider version are configured properly, Pact JVM can publish verification results. After the test finishes, verify that the Broker shows provider pacticipant `pricing-service`; the right provider version; consumer pacticipant `checkout-service`; the verified consumer Pact version; verification result `PASS` or `FAIL`; and appropriate timestamp/build context.

If results do not appear, check the `publishResults` flag, provider version, Broker URL, credentials, and publish logs. A test that PASSES locally without publishing its verification result still leaves insufficient evidence in the Broker.

## 14. Reading the Pact Matrix and Understanding UNKNOWN

The Broker aggregates Pact content and verification results into a matrix between consumer and provider versions. For example:

| Consumer version | Provider version | Pact content | Verification |
|---|---|---|---|
| `C-109` | `P-204` | Present | PASS |
| `C-110` | `P-204` | Present | No result yet |
| `C-109` | `P-205` | Present | FAIL |
| `C-111` | `P-206` | No new Pact yet | No evidence |

Do not equate **missing verification result** with PASS. If the Broker lacks evidence for a version pair, the status may be unknown/pending depending on the query and policy. The team must treat unknown according to release policy rather than assuming the provider is compatible.

A `PASS` verification also applies only to the Pact content/version that was verified. If the consumer publishes a new Pact afterward, the old result does not automatically verify the new content.

## 15. Testing a Contract-Breaking Change

Once the lab has a passing version pair, introduce a controlled breaking change. For example, checkout begins requiring response field `currency` while the provider drops it; or the consumer changes request `quantity` from integer to string while the provider only accepts integer.

Observation workflow:

1. Modify the consumer interaction and re-run the consumer test.
2. Publish the Pact under a new consumer version.
3. Run provider verification with the current pricing version.
4. Observe the provider verification result in the Broker.
5. Read the mismatch path, expected, and actual values.
6. Decide whether to update the provider, consumer, or contract per agreed semantics.

Do not adjust matchers to ignore a field solely to turn the matrix green. Determine whether the consumer genuinely depends on that field and whether the change is compatible in the request or response direction.

### 15.1. Distinguishing Additive Changes from Breaking Changes

Adding a response field can be compatible with tolerant consumers, but may break consumers using strict deserializers. Removing a required response field that the consumer reads is definitely breaking. Adding a required request field usually forces old consumers to update before the provider can require it.

Pacts reflect expectations of published consumers; the Broker matrix helps identify which version pairs have verifications. Compatibility conclusions must rely on Pact content and verification evidence, not merely major/minor version numbers.

## 16. Using can-i-deploy in the Right Context

`can-i-deploy` helps check whether a version is safe to deploy to an environment based on the Pact/verification and deployment records known to the Broker.

Example before deploying a checkout candidate:

```bash
pact-broker can-i-deploy \
  --pacticipant checkout-service \
  --version "$CHECKOUT_VERSION" \
  --to-environment test \
  --broker-base-url "$PACT_BROKER_URL"
```

This command is only meaningful when the Broker has sufficient Pact/verification evidence and knows which provider version is deployed in that environment. If the lab has not recorded a deployment for `pricing-service` in `test`, the Broker cannot infer that the actually running provider is `P-204`.

After deploying the real provider to the environment, the pipeline records the deployment with the corresponding command, for example:

```bash
pact-broker record-deployment \
  --pacticipant pricing-service \
  --version "$PRICING_VERSION" \
  --environment test \
  --broker-base-url "$PACT_BROKER_URL"
```

In a local lab, only record deployments if the team is intentionally simulating deployment and clearly labels them as simulated data. Never create fake records and treat them as evidence that the application is actually deployed.

## 17. Managing Branches and Versions Across Both Applications

Consumer and provider have independent versions:

- `CHECKOUT_VERSION` identifies the checkout build that created the Pact.
- `PRICING_VERSION` identifies the pricing build that was verified.
- `CHECKOUT_BRANCH` and `PRICING_BRANCH` describe the corresponding source branches.

Using commit SHAs as versions usually provides immutable traceability. Never reuse the same version string for two different code contents. Never overwrite an already published release version.

Branch metadata helps the Broker display the latest Pact per branch and supports selectors. However, a branch name does not replace an application version. One branch can produce many commits/builds; each build needs its own identity so verification results are not attached to the wrong build.

### 17.1. Republishing the Same Version Deliberately

Do not publish different content under the same consumer version unless the workflow explicitly supports clear immutable version semantics. If you change the contract, produce a new build/version, publish the new Pact, and re-verify. That way Broker history accurately reflects the tested content.

## 18. Both Applications Can Run in Independent Pipelines

In real organizations, consumer and provider do not have to be built at the same time:

- The checkout pipeline runs consumer tests, creates a Pact, and publishes it to the Broker.
- The pricing pipeline selects Pacts per branch/environment policy, runs provider verification, and publishes results.
- The deployment pipeline queries the Broker before deploying.
- After deployment, the pipeline records the deployment so the Broker knows which version is running.

The Broker acts as the evidence exchange point between the two teams. It does not require both applications to live in the same repository or release simultaneously.

If the provider pipeline runs before the consumer publishes a new Pact, it may only verify the older version. Design trigger/scheduled verification so the provider checks new Pacts when needed, or have the release workflow explicitly invoke provider verification.

## 19. Troubleshooting the Local Lab

| Symptom | Possible cause | How to resolve |
|---|---|---|
| Cannot open Broker on port `9292` | Container not ready or port occupied | Check container/logs and port mapping |
| Broker starts then exits | Wrong database URL or PostgreSQL not healthy | Check DB service, credentials, and health |
| Consumer test does not produce Pact | Test skipped, Pact extension missing, or wrong output dir | Check test report and Pact configuration |
| Publish reports no Pact files found | Wrong output path | Read logs and verify Pact file exists |
| Broker does not show consumer version | Publish failed or wrong Broker URL | Check CLI output and version argument |
| Provider does not fetch Pact | Wrong provider name, Broker URL, or selector | Match Pact provider and `@Provider` |
| Provider state not found | Wrong state name or handler discovery | Compare `given` and `@State` |
| Provider returns `404` despite fixture running | Transaction uncommitted, wrong datasource, or cache | Assert fixture and check read path |
| Provider verification PASSES but Broker lacks result | Wrong publish flag/version/credentials | Check `publishResults` and provider version |
| `can-i-deploy` returns unknown | Missing verification or deployment records | Add proper evidence; do not treat unknown as pass |
| Local PASS, CI FAIL | Different version/spec, DB, profile, or state data | Pin versions, migrations, clock, and fixtures |
| Old Pact is still verified | Selector picks old branch/version | Check consumer version and branch metadata |

Categorize errors by layer: Broker/database, Pact publication, Pact selection, provider state setup, HTTP verification, or result publication. Avoid altering the contract when the fault lies in Broker connectivity or fixtures.

## 20. Keeping the Lab Reproducible and Data Safe

A good lab must run reliably against a clean database:

- Use idempotent provider state handlers.
- Seed data explicitly and commit before HTTP requests.
- Do not depend on records left over from previous runs.
- Pin Pact JVM, Broker image, PostgreSQL image, and CLI.
- Tie Pacts and verifications to commit SHAs.
- Never include tokens, passwords, or sensitive payloads in Pacts.
- Keep the Broker port on loopback when used locally only.
- Retain volumes when history is needed; delete volumes only when resetting the whole lab.

Pact files may contain example values. Use synthetic data only—never publish emails, tokens, customer identifiers, or production data. If a Broker is shared, enforce access controls and a retention policy.

## 21. Controlled Lab Reset

Stop containers while keeping the database volume:

```bash
docker compose -f broker/compose.yaml down
```

Starting again with the same Compose file reuses the volume and Broker history.

If you need to wipe all lab data completely, removing volumes deletes Pact contents, versions, verification results, and deployment records in PostgreSQL:

```bash
docker compose -f broker/compose.yaml down -v
```

Use the second command only when you accept losing all local Broker data. Never run it against a shared Broker environment or a volume containing data outside the lab.

## 22. Extension Exercise: Two Consumer Versions, Two Provider Versions

After the `C-109`/`P-204` pair PASSES, carry out these scenarios:

1. Create checkout version `C-110` with a new interaction requiring the `currency` response field.
2. Publish Pact `C-110` to the same Broker.
3. Run pricing `P-204` verification; confirm the result is attached to the right two versions.
4. Create pricing `P-205` changing the response in a way that breaks the consumer.
5. Re-run provider verification and read the failure.
6. Fix the provider to satisfy the contract or coordinate a versioned contract change.
7. Publish pricing `P-206` and verify again.
8. Inspect the Broker matrix distinguishing PASS, FAIL, and missing evidence.
9. Record a deployment for the version deployed in the `test` environment.
10. Run `can-i-deploy` for the next candidate.

The goal is practicing reading evidence across multiple versions rather than performing only a single successful publish.

## 23. Lab Completion Criteria

| Criterion | Evidence |
|---|---|
| Broker runs locally | `http://localhost:9292` reachable and database healthy |
| Consumer test creates Pact | Pact file contains `checkout-service` and `pricing-service` |
| Consumer Pact is published | Broker displays consumer version and branch |
| Provider state works | Handler is invoked and fixture assertions PASS |
| Provider verification runs real HTTP | Request hits Spring pricing application |
| Verification result is published | Broker shows result attached to provider version |
| Matrix is readable | Consumer/provider version pairs and statuses are visible |
| Breaking change is detected | An intentional FAIL verification exists |
| Versions are traceable | Pacts/results are tied to commit SHAs and branches |
| Deployment gate has data | `can-i-deploy` uses appropriate deployment records |

If you only start the Broker and publish a Pact without running provider verification, the lab has only completed the registry portion, not the two-sided contract verification workflow.

## 24. Operational Checklist

- [ ] Pact Broker image and PostgreSQL image are pinned.
- [ ] Broker binds to loopback only for the local lab.
- [ ] Database volume is preserved when history is needed.
- [ ] Consumer/provider pacticipant names are consistent.
- [ ] Pact JVM consumer/provider versions are compatible.
- [ ] Consumer test calls checkout's real client via the Pact mock server.
- [ ] Pact file contains accurate request, response, and provider state.
- [ ] Consumer version is an immutable commit/build identity.
- [ ] Pact was published successfully to the Broker.
- [ ] Provider verifier fetches the right Pact/branch/consumer version.
- [ ] Provider test calls the real pricing application over HTTP.
- [ ] State handler matches the exact state name in the Pact.
- [ ] Fixtures are asserted and committed before requests.
- [ ] Provider version is attached to the verification result.
- [ ] `publishResults` is enabled and the Broker receives results.
- [ ] PASS, FAIL, and UNKNOWN are distinguished.
- [ ] `can-i-deploy` runs only with appropriate verification/deployment evidence.
- [ ] No fake deployment records are written as if the app were truly deployed.
- [ ] No secrets or production data are published into Pacts.
- [ ] Volumes are reset only when wiping Broker history is acceptable.

**Conclusion:** The lab is complete when `checkout-service` generates and publishes its Pact, `pricing-service` fetches the right Pact from the Broker, prepares provider state, verifies requests against the real Spring application, and publishes verification results tied to the provider version. The local Pact Broker stores and connects evidence between the two applications; it neither replaces the test runner nor infers deployments automatically. When immutable versions, branch metadata, and deployment records are managed properly, the team can read the compatibility matrix, detect breaking changes, and use Pact results as a traceable gate in CI/CD.
