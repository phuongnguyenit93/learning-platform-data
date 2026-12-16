# Why Green Tests Still Require a Pre-Deployment Check

## 1. Which Question Do Green Tests Answer?

A Java/Spring pipeline may show all unit tests, integration tests, and contract tests as green, yet deploying immediately can still break a running application's ability to call an API. The cause usually does not lie in the tests running incorrectly, but in **the question the tests are answering**.

For example, a green consumer Pact test proves that **the consumer version just tested** can send a request matching a described interaction and read the response returned by the Pact mock server. A green provider verification proves that **the tested provider version** satisfies **the selected Pact interactions**. Both results are bound to a specific subject and point in time.

Meanwhile, the pre-deployment question is: **"If we put this exact application version into the production environment right now, is it compatible with the related application versions running there?"** To answer this, you must know both the version about to be deployed and the versions currently deployed, along with the corresponding provider verification evidence. This is the role of the pre-deployment compatibility check, commonly called `can-i-deploy` in Pact Broker.

Throughout the lessons in the **Compatible Deployment** chapter, we use two Spring Boot applications:

- `checkout-consumer`: calls an API to fetch products and place orders.
- `product-provider`: provides the product API, for example `GET /products/{id}`.

This workflow belongs to the contract testing automation path using Pact, Pact Broker, and Spring Cloud Contract: from describing interactions on the consumer side, verifying the provider, managing versions, to blocking changes likely to break integration in CI/CD.

### Learning Objectives

After this lesson, you will be able to explain why individual green tests are not enough to allow deployment; read a compatibility matrix by consumer/provider version; distinguish **PASS**, **FAIL**, and **UNKNOWN** results; use Pact Broker version and environment data; and design a release gate that runs before deployment.

## 2. Three Different Questions in the Testing Journey

| Activity | Question answered | What is not yet proven |
|---|---|---|
| Unit test / component test | Do the code and application components handle the tested cases correctly? | Does another running application satisfy the required API? |
| Pact consumer test | Can the consumer send HTTP requests and process mock responses according to the declared interaction? | Does the production provider actually satisfy that interaction? |
| Pact provider verification | Does the tested provider version satisfy the selected Pact interactions? | Are all consumer/provider versions present in the target environment covered? |
| `can-i-deploy` | Is there sufficient compatibility evidence for the **application version** to be deployed with the related versions in the target environment? | That all business flows, data, security, and production performance are correct |
| Post-deploy monitoring | Does the newly deployed system actually behave as expected in the target environment? | Does not replace the pre-deployment compatibility decision |

Each verification layer adds one type of evidence. The phrase "green tests" lacks context if it does not specify **which tests, run against which version, which Pact, and which environment**.

A green result **also does not guarantee sufficient coverage**: if there is no Pact for an interaction that a consumer newly started using, provider verification cannot verify that interaction. Test scope still needs to be designed around real consumer needs.

## 3. Scenario: New Consumer Is Green, but Production Provider Is Still Old

Suppose `checkout-consumer@c100` currently runs in production and requires JSON:

```http
GET /products/sku-42
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": "sku-42",
  "name": "Keyboard"
}
```

Call this Pact content **Contract A**. Provider `product-provider@p100` is running in production and has successfully verified Contract A.

The checkout development team creates `checkout-consumer@c200`. The new feature requires unit price and currency:

```json
{
  "id": "sku-42",
  "name": "Keyboard",
  "unitPrice": 49.90,
  "currency": "USD"
}
```

The new consumer Pact test declares these two required fields and generates **Contract B**. The test is **green** because the Pact mock server returns the exact data specified by B, and the consumer code reads that data. However, `p100` in production still only returns the two old fields.

```text
Current production:
checkout-consumer@c100  -- Contract A --> product-provider@p100
                           verified PASS

Application about to deploy:
checkout-consumer@c200  -- Contract B --> Pact mock server
                           consumer test PASS

Risk:
checkout-consumer@c200  -- Contract B --> product-provider@p100
                           provider does not yet satisfy B
```

If c200 is pushed to production immediately, the client may receive responses missing `unitPrice` and `currency`; the new feature will not work. **A green consumer Pact test only confirms that the consumer works with a mock reflecting its own expectations**.

We must check c200 against **p100 actually running in production**, rather than inferring compatibility from c200 passing tests against a mock.

## 4. Provider Test Is Green, but May Be Checking the Wrong Combination

Suppose the provider team develops `p200`, adding the two fields `unitPrice` and `currency`. Provider verification runs against Contract B and succeeds. We now have:

```text
product-provider@p200 + Contract B = PASS
```

This does not immediately prove that c200 can be deployed to production, because **production is still running p100**. A PASS result for p200 is not evidence for p100.

Conversely, deploying p200 first is not necessarily safe either. Suppose while modifying the API, the provider team accidentally renames `name` to `displayName`. P200 might PASS against a Contract B designed with missing constraints on `name` in a specific case, yet no longer satisfy Contract A of the currently running c100. Therefore, before deploying **provider p200**, one must consider the consumer versions still present in production.

This is the core point:

> A PASS result verifies a specific relationship between **contract content** and **a provider version**. A deployment decision must evaluate **all relevant relationships in the target environment**.

A new provider having a higher version number does not create evidence that it is compatible with old consumers. Semantic versioning or a "backward compatible" label does not replace verification either.

## 5. Version Matrix: Reading Green in the Right Place

Suppose the data has been executed and published to Pact Broker as shown in the table below. The results are **hypothetical illustrative examples only**, not results from a live Broker.

| Provider version | Contract A (c100) | Contract B (c200) | Notes |
|---|---|---|---|
| `p100` | PASS | FAIL | Satisfies old consumer; does not satisfy new consumer |
| `p200` | FAIL | PASS | Satisfies new consumer; breaks an old consumer requirement |
| `p210` | PASS | PASS | Satisfies both contract contents |

Depending on which version is running in the environment, the deployment decision differs:

| Proposal | Production currently has | Relevant evidence | Can pass the gate? |
|---|---|---|---|
| Deploy consumer c200 | Provider p100 | p100/B = FAIL | **No** |
| Deploy provider p200 | Consumer c100 | p200/A = FAIL | **No** |
| Deploy provider p210 | Consumer c100 | p210/A = PASS | Possibly, if other relationships also have sufficient evidence |
| After p210 is deployed, deploy consumer c200 | Provider p210 | p210/B = PASS | Possibly, if environment data and other relationships are valid |

From this, a **compatible deployment order** can be established:

1. Release provider p210 capable of satisfying both Contract A and B.
2. Verify p210 against the Pacts of running or soon-to-be-running consumers.
3. Check deployability of p210 to production, where c100 still exists.
4. Deploy p210; record the corresponding deployment in Pact Broker.
5. Check c200 against the provider recorded in production, which is now p210.
6. Deploy c200 if the gate returns an acceptable result; record the deployment of c200.

This is the **expand–migrate–contract** strategy for API changes: the provider supports both old and new communication simultaneously; consumers migrate to the new usage; old support is only removed when no consumer still depends on it.

## 6. What Data Does Pact Broker Need to Know?

Pact Broker is not just a place to store JSON. To create a reliable release gate, the Broker needs to link:

| Data | Example | Purpose |
|---|---|---|
| Consumer participant | `checkout-consumer` | Identifies the application calling the API |
| Consumer version | `c200` or real commit SHA | Version that published Contract B |
| Pact content | Contract B | Requests/responses required by the consumer |
| Provider participant | `product-provider` | Identifies the application providing the API |
| Provider version | `p210` or real commit SHA | Provider build that was verified |
| Verification result | p210/B = PASS | Compatibility evidence |
| Branch metadata | `main`, `release/2.0` | Used for selecting contracts to verify |
| Environment/deployment | Production has p210 | Indicates which versions must be checked against when deploying |

Consumer version and provider version should be **immutable identifiers** of the build, such as a Git commit SHA or an artifact-bound build ID. A branch name like `main` always changes with commits and must not be used as a unique version.

Environment is an independent dimension of information: the same `c200` may be valid when deployed to staging running p210, but invalid when deployed to production running p100.

The Broker makes decisions based on information that has been published/recorded. If a verification job is green in CI but has not published the result, or a new deployment has not been recorded, the Broker may **lack the necessary evidence** to accurately assess the current situation.

## 7. End-to-End Flow in CI/CD

```mermaid
flowchart TD
    C[Consumer commit] --> CT[Build and Pact consumer tests]
    CT --> CP[Publish Pact with consumer version]
    CP --> BR[Pact Broker]
    P[Provider commit] --> PV[Build and provider verification]
    BR --> PV
    PV --> PR[Publish verification result with provider version]
    PR --> BR
    BR --> G[can-i-deploy with version and target environment]
    G --> Q{Sufficient compatibility evidence?}
    Q -->|Yes| DEP[Deploy exact tested artifact]
    Q -->|No or unknown| STOP[Block and investigate]
    DEP --> REC[Record deployment/release to Broker]
    REC --> BR
```

Consumer lifecycle:

1. Build the exact commit, run unit/integration tests and **consumer Pact tests** with a real HTTP client (e.g. `RestClient`).
2. Generate the Pact file from successfully executed interactions.
3. Publish the Pact to the Broker along with the **consumer version** and branch info.
4. Before deploying, query compatibility with the **target environment**.
5. If permitted by release policy, deploy that exact build and then record the deployment.

Provider lifecycle:

1. Build the exact commit, start the provider in an isolated test environment.
2. Fetch the appropriate Pacts using consumer version selectors: relevant deployed/released consumers and the branch preparing for release.
3. Run provider verification using the real controller/serializer, preparing isolated and repeatable provider states.
4. Publish the result with the **provider version** that ran the test.
5. Before deploying, ask the Broker whether the new provider version satisfies the consumer versions in the target environment.
6. Deploy after the gate succeeds, then record the deployment.

Do not conflate **publishing a Pact** with **publishing a provider verification result**: the Pact file created by the consumer is the **requirement**; the result from the provider is the **evidence that the provider satisfied that requirement**.

## 8. Java/Spring Example: Two Green Tests with Different Meanings

### 8.1. Consumer Pact Test

`checkout-consumer` uses an HTTP client:

```java
public record ProductDto(
        String id,
        String name,
        BigDecimal unitPrice,
        String currency
) {}

public final class ProductClient {
    private final RestClient http;

    public ProductClient(RestClient http) {
        this.http = http;
    }

    public ProductDto find(String id) {
        return http.get()
                .uri("/products/{id}", id)
                .retrieve()
                .body(ProductDto.class);
    }
}
```

Consumer Pact interaction for Contract B:

```java
@Pact(consumer = "checkout-consumer")
RequestResponsePact productWithPrice(PactDslWithProvider pact) {
    return pact
            .given("product sku-42 exists")
            .uponReceiving("get a product with price")
            .path("/products/sku-42")
            .method("GET")
            .willRespondWith()
            .status(200)
            .headers(Map.of("Content-Type", "application/json"))
            .body(new PactDslJsonBody()
                    .stringValue("id", "sku-42")
                    .stringType("name", "Keyboard")
                    .decimalType("unitPrice", 49.90)
                    .stringValue("currency", "USD"))
            .toPact();
}
```

The method above illustrates the interaction declaration part in Pact JVM; a complete consumer test also needs a Pact JUnit extension, mock server, and assertions on `ProductDto`. Run the test with **the application's own client, DTO, and Jackson configuration** to prevent a mock test from turning green while the production build fails to deserialize the JSON.

Even when a complete Pact consumer test PASSes, it only says the client communicates properly with Contract B's mock response. It does not send requests to p100 running in production. Therefore c200 needs **provider verification results of B against p100** before compatibility with production right now can be concluded.

### 8.2. Provider Verification

`product-provider` can verify Pacts using Spring Boot and JUnit 5:

```java
@Provider("product-provider")
@PactBroker
@SpringBootTest(
        webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class ProductProviderVerificationTest {
    @LocalServerPort
    int port;

    @BeforeEach
    void setUp(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verify(PactVerificationContext context) {
        context.verifyInteraction();
    }

    @State("product sku-42 exists")
    void prepareProduct() {
        // Create fixture sku-42 in an isolated test database.
        // Data must be deterministic and recreatable on every run.
    }
}
```

This is an illustrative skeleton; Pact JVM version configuration, dependencies, Broker URL, credentials, consumer version selectors, provider version, and verification publishing mode must be declared as appropriate for the project. Simply adding `@PactBroker` is not enough to guarantee fetching the right Pact versions or publishing results successfully.

Provider verification must go through the HTTP endpoints of the provider build under test. Do not manually construct JSON responses inside handlers to "trick" Pact; doing so bypasses the provider's actual mapping, serialization, and logic.

### 8.3. Why Must Data Be Isolated?

The provider state `product sku-42 exists` can create the exact product in the test database before each interaction. If data relies on random records left over from yesterday or a changing production service, verification results can be flaky. A PASS result is only valid as release evidence when the test is repeatable and corresponds to the tested artifact.

Practical principles:

- Each provider state creates the exact minimal data needed, using distinct IDs or a safe reset mechanism.
- Use a test profile and test database; never call a production database to prepare fixtures.
- Ensure test requests go through real controllers and Jackson serialization.
- When tests run in parallel, avoid sharing fixtures that could be mutated by other interactions.
- Publish results **only with the provider version that actually ran the test**; do not use "latest" version info in place of an immutable build identifier.

## 9. Enforcing the Gate with Pact Broker CLI

The examples use the Pact Broker CLI already installed and authenticated with the Broker. The illustrative commands below are written for a POSIX shell; in PowerShell, use appropriate variable declarations and line continuation.

### Checking a consumer before deploy

```bash
# CONSUMER_VERSION comes from the commit/build about to be deployed.
pact-broker can-i-deploy \
  --pacticipant "checkout-consumer" \
  --version "$CONSUMER_VERSION" \
  --to-environment "production"
```

Question: **is this consumer version compatible with the provider versions recorded in production?** Do not pass `main` instead of the artifact's version.

### Checking a provider before deploy

```bash
# PROVIDER_VERSION comes from the exact tested provider artifact.
pact-broker can-i-deploy \
  --pacticipant "product-provider" \
  --version "$PROVIDER_VERSION" \
  --to-environment "production"
```

Question: **is this provider version compatible with the consumer versions still active in production?** Having a PASS against the consumer about to be released is not enough if old consumers still need support.

### Recording deployment after a successful deploy

```bash
# Run only after confirming the exact consumer artifact was deployed.
pact-broker record-deployment \
  --pacticipant "checkout-consumer" \
  --version "$CONSUMER_VERSION" \
  --environment "production"
```

The provider also uses `record-deployment` with its own participant/version after being deployed. Updating deployment status lets the Broker know which version is running when another application queries `can-i-deploy`.

These commands require the Broker URL and credentials via whatever mechanism the CLI/CI uses. In pipelines, supply tokens or passwords via a secret store; never commit them to source code or print them to logs. Specific option syntax and environment features depend on the Pact Broker CLI version. For systems using legacy tag-based workflows, distinguish tags from the environment/deployment recording of modern workflows.

**Run `can-i-deploy` before the deployment action** and use the command's exit code to control the pipeline: proceed only when it returns a result accepted by the release policy. Do not add `|| true` or swallow errors to force the gate green.

## 10. How Do PASS, FAIL, and UNKNOWN Differ?

| Logical state | Meaning in this lesson | Default release gate decision |
|---|---|---|
| **PASS / compatible** | Sufficient matching verification results for relevant versions and no identified conflicts | May proceed per release policy |
| **FAIL / incompatible** | There is an incompatible verification result for a version that must be supported | Block deployment, fix, and re-verify |
| **UNKNOWN / missing evidence** | Missing Pact, verification result, version link, or environment data needed to conclude | Block or wait for data completion; do not infer PASS |

Not every missing-data case is labeled by the tool with the exact word "UNKNOWN"; these are three logical states so learners understand what action to take. Always read the actual CLI output and exit code.

For example, `c200` has Contract B and p210 verified B PASS on a laptop, but **has not published the result**. The Broker does not know about that PASS. If production is running p210, there may still not be enough evidence for `can-i-deploy` to conclude safety. The fix is to publish the proper result/version, not to alter the gate rule.

Similarly, if the provider deployed in production has not been recorded yet, the Broker may not know who to compare c200 against. In that case, inspect environment/deployment data instead of guessing from branch names.

### A Pending Pact Is Not a PASS

In some Pact Broker strategies, **pending** and **WIP pacts** allow a provider pipeline to pull and attempt to verify new Pacts without necessarily failing the build immediately when a new contract is not yet supported by the provider. The goal is cross-team coordination without blocking all development.

However:

- A failed interaction result is still a failure in terms of compatibility.
- Allowing the provider pipeline to stay "green" under a pending policy **does not turn a verification FAIL into a PASS**.
- The release gate must still check the specific version/environment and permit deployment only when valid evidence exists.

This is a classic example of **"green pipeline" not meaning "safe deploy"**.

## 11. Green Tests but Blocked by the Release Gate: Investigating in Order

Suppose consumer build c200 has all green tests, yet `can-i-deploy` rejects it. Check in order:

1. **Is the right version being queried?** Compare the version in the gate command against the commit/image digest of the artifact actually about to be deployed.
2. **Has the consumer Pact been published?** Does the Pact file exist, are consumer/provider names consistent, and were version and branch sent properly?
3. **Has the provider verified that Pact content?** Was it run against the right provider build, is the result PASS or FAIL, and was the result published?
4. **Does the Broker know the current deployments?** Does production have p100 or p210? Is deployment recorded after every real deploy?
5. **Do old consumers still exist?** If deploying a provider, which Pacts of deployed/released consumers still need support?
6. **Are tests pending or missing data?** Check actual verification status and why the gate rejected, instead of only looking at the green color of the overall job.
7. **Is there a deployment race?** Did someone else just deploy a new version changing the set of application versions in production?

Only after that should you decide to fix the implementation, add provider verification, adjust publishing/recording data, or coordinate release order. Never choose disabling the gate as the default fix.

## 12. Scenarios Requiring Special Attention During Release

### 12.1. New consumer is only compatible with an undeployed provider

Consumer c200 PASSes its Pact test; provider p210 PASSes Contract B, but production is running p100. You must bring p210 into production validly and record the result before allowing c200 to deploy.

### 12.2. New provider breaks an old consumer

Provider p200 PASSes against Contract B but FAILs against A. Production still has consumer c100 using A. Block p200 or fix it to support A; do not assume that because consumer c200 is about to be released, c100 will vanish immediately.

### 12.3. Provider version changes, Pact content does not change

P100 verified A PASS, but p101 is a new build and might change a serializer, security filter, or route. The p100/A result **is not enough to assert p101/A**. The new provider needs verification evidence against the appropriate Pacts.

### 12.4. Consumer version changes, but Pact content does not change

Consumers c101 and c102 both publish content A. The Broker can reuse verification evidence for **the same content A against the same provider version**, when version/participant data is complete. However, c102 must still run consumer tests, and `can-i-deploy` must still query for the exact version c102 and the target environment.

### 12.5. Multiple providers or consumers present simultaneously

A consumer may call two providers; a provider may serve multiple consumer versions. The release gate must evaluate all configured relationships and relevant deployment data. A PASS result solely for `product-provider` does not automatically prove the consumer is compatible with other providers.

### 12.6. Canary or rolling deployment

During a rolling release, production may simultaneously have p100 and p210. Consumer c200, compatible only with p210, still faces the risk of sending requests to p100. Parallel support must be maintained or routing/deployment orchestrated according to the actual architecture; update the Broker accurately with the deployed versions rather than assuming all traffic switched in a single step.

### 12.7. Changes between check time and deploy time

A gate PASS at 10:00 is not unconditionally valid at 10:30 if in the meantime another team changed a related version in production. For pipelines with parallel branches, run the gate **close to deployment time**, keep environment info up to date, and establish proper release-order controls.

## 13. Limitation: `can-i-deploy` Does Not Replace All Production Testing

`can-i-deploy` focuses on the compatibility of relationships described by Pacts and backed by verification evidence. It does not check everything in the production environment:

- Does not guarantee database schemas and migrations are applied properly.
- Does not prove the service has sufficient performance or capacity under real traffic.
- Does not replace authentication/authorization, TLS, or security policy testing.
- Does not check all cross-system business chains if interactions have not been captured in Pacts.
- Does not guarantee feature flags, runtime configs, or secrets in the target environment are correct.
- Does not detect a business logic bug that consumer/provider Pacts do not represent.

Therefore, release policies still need smoke tests, metrics/log monitoring, rollback/canary strategies, and appropriate system tests. The contract gate helps catch **one critical class of risk**: a service version failing to meet the communication requirements of a dependent party.

## 14. Spring Cloud Contract: Same Release Problem, Different Mechanism

Spring Cloud Contract typically stores contracts on the provider side, generates provider tests, and produces stubs for consumers to run independently. For example, `product-provider` has generated tests PASS and publishes a stub artifact for c200. That may prove the provider build met the declared contracts and the consumer handles the stub properly.

However, if the production consumer is running a different version, the stub downloaded by the new consumer may not reflect the provider currently deployed. **Green generated tests and green consumer stub tests still do not automatically answer which provider/consumer versions are in the target environment.**

| Approach | Evidence generated | What must be managed for deploy decisions |
|---|---|---|
| Pact + Pact Broker | Pact from consumer, verification result from provider; Broker retains version and environment relationships | Record versions/deployments, call `can-i-deploy` against the target environment |
| Spring Cloud Contract | Generated provider tests and stub artifacts from contracts | Manage contract/stub versions, build artifacts, consumers in use, and compatibility rules at release |

Spring Cloud Contract **does not automatically create a Pact Broker matrix** just because a stub test ran. If a team does not use Pact Broker, an equivalent mechanism is needed in the release workflow to control deploy order and still-supported versions. Avoid treating an isolated test result as evidence for an unspecified production environment.

## 15. A Scenario Exercise on Release Decisions

Suppose history at a point in time is:

```text
Production:
  checkout-consumer c100  -> Contract A
  product-provider p100   -> verified A PASS

New builds:
  checkout-consumer c200  -> Contract B, consumer Pact test PASS
  product-provider p200  -> verified B PASS, A FAIL
  product-provider p210  -> verified A PASS, B PASS
```

Answer before reading the solution hints:

1. Should c200 be deployed immediately when only p100 is in production?
2. Should p200 be deployed to prepare for c200?
3. Can p210 be deployed before c200, assuming no other dependencies?
4. After p210 is deployed and `record-deployment` runs, which version must `can-i-deploy` query before deploying the new checkout?
5. If Pact B is published but verification p210/B PASS only exists on a personal machine, what else does the Broker need?
6. If checkout c200 is deployed while c100 is still active on an old replica, which Pacts must p210 satisfy?

**Solution hints:**

1. **No**, because p100/B is incompatible.
2. **No**, because p200/A is incompatible with the running c100.
3. **Possibly**, because p210/A PASSes per hypothetical data; still requires gating for all present consumers and other relationships.
4. Query for `checkout-consumer@c200` against `production`, which is the updated environment having provider p210.
5. Must publish the exact result from p210 against Pact B with the proper version/branch to the Broker.
6. P210 must satisfy both Contract A and B during the period when both consumer versions coexist.

## 16. Minimum Checklist Before Promoting a Build to Production

- [ ] The exact artifact and immutable application version were built/tested.
- [ ] Consumer Pact tests and application tests succeeded on that exact artifact.
- [ ] Pact was published from the consumer with the accurate version/branch.
- [ ] Provider verification used proper Pact selectors, the right provider build, deterministic fixtures, and published results.
- [ ] Pact Broker has deployment/release data reflecting relevant versions in the target environment.
- [ ] `can-i-deploy` was called for the exact participant/version/environment and returned an acceptable result.
- [ ] Deploy order avoids breaking consumer/provider versions still present; rolling/canary is accounted for.
- [ ] Post-deploy includes deployment recording, smoke checks, and operational monitoring.

**Key takeaway:** green tests are evidence that **the things tested** behave as expected. Pre-deployment checks combine that evidence with **the versions existing in the target environment**. In independently deployed Java/Spring systems, connecting these two pieces of information is what catches integration-breaking changes when a build looks completely green in CI.
