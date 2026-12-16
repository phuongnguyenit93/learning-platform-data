# What Evidence Does Pact Broker Store and Connect?

When splitting a system into microservices, teams can release independently. However, **independent releases do not mean ignoring compatibility**: a version of `order-service` may expect the `priceMinor` field that the currently running version of `catalog-service` does not yet provide. Pact testing helps detect this mismatch; **Pact Broker** helps store and link evidence to answer the question: "Can *this specific version* be deployed to *that specific environment* without breaking the contracts that must be supported?"

Pact Broker is **not** merely a place to upload Pact JSON files. It stores information about the contract participants (*pacticipants*), their versions, Pact content, provider verification results, branches, deployment/release statuses, and the relationships among them. When supplied with accurate data, the Broker can use those relationships to generate a **compatibility matrix** and power the `can-i-deploy` release gate.

This lesson explains **what evidence is stored, what evidence is only linked, who produces it, how the pieces relate to one another, and what is still missing to make a safe decision**. The examples use the Java/Spring ecosystem with Pact JVM, Pact Broker, Spring Cloud Contract, and CI/CD. The goal is to understand the evidence model, not just memorize command names.

## 1. Why Is a "Green" Test Result Not Enough?

Suppose:

- `order-service` calls `GET /api/products/KB-42` on `catalog-service`.
- `order-service@o-101` needs a response containing `price`.
- `order-service@o-102` switches to using `priceMinor`.
- `catalog-service@c-201` returns only `price`.
- `catalog-service@c-202` returns both `price` and `priceMinor`.

A developer runs tests for `catalog-service@c-201` and reports: "Provider verification PASSED." The question is **PASSED against which contract?**

`catalog-service@c-201` can PASS against the Pact from `order-service@o-101` yet FAIL against the Pact from `order-service@o-102`. Without knowing the consumer version, Pact content, provider version, and target environment, the word PASS is not enough to make a deployment decision.

An illustrative matrix as conceptualized by a human:

| Consumer version / requirement | `catalog@c-201` | `catalog@c-202` |
|---|---|---|
| `order@o-101`: needs `price` | PASS | PASS |
| `order@o-102`: needs `priceMinor` | FAIL | PASS |

This is an illustrative example: actual PASS/FAIL outcomes must come from **provider verification** against the corresponding Pacts.

The problem Pact Broker solves is **connecting each result to the exact version pair and contract content**, and then using environment information to evaluate which version actually needs to be compatible with which other version.

## 2. The Core Evidence Model of Pact Broker

You can think of the Broker as an **evidence graph** rather than a folder of disconnected Pact files:

```mermaid
flowchart TD
    C["Pacticipant: order-service"]
    CV["Consumer version: o-102"]
    P["Pact content: order → catalog"]
    PR["Pacticipant: catalog-service"]
    PV["Provider version: c-202"]
    V["Provider verification: PASS"]
    D1["Deployment: order o-102 → staging"]
    D2["Deployment: catalog c-202 → staging"]
    G["can-i-deploy: evaluate version combination"]

    C --> CV
    CV -->|"publishes"| P
    PR --> PV
    P --> V
    PV --> V
    CV --> D1
    PV --> D2
    V --> G
    D1 --> G
    D2 --> G
```

Key data groups:

1. **Pacticipants and versions:** the applications participating in contracts, together with their specific versions.
2. **Pact content:** the expectations a consumer publishes for a provider, including interactions and matching rules.
3. **Verification results:** the results of a provider verifying a Pact content against the relevant versions; typically PASS/FAIL along with useful metadata.
4. **Branches:** version–branch relationships, helping identify development streams and select Pacts to verify.
5. **Deployments/releases:** information about which version has been deployed to an environment, or release information according to the corresponding mechanism.
6. **Compatibility matrix:** results derived from Pacts and verifications to support compatibility queries across versions.
7. **Notifications/integration events:** webhooks and related mechanisms that trigger pipelines when Pacts or verifications change.

The Broker may include additional metadata, history, and APIs depending on the deployment version. However, **do not confuse a "verified successfully" record with the Broker storing every log, database fixture, HTTP trace, message delivery, or full system test**. Those usually belong to other testing and CI/observability tools.

## 3. First Piece of Evidence: Who Participates in the Contract and Which Version?

### 3.1. Pacticipant Is the Application Identity

A `Pacticipant` is the name of a service/application in a Pact relationship. For example:

```text
Consumer pacticipant: order-service
Provider pacticipant: catalog-service
```

If `order-service` consumes the `InventoryReserved` event published by `inventory-service`, a second Pact relationship can be:

```text
Consumer pacticipant: order-service
Provider pacticipant: inventory-service
```

The **consumer/provider role depends on the communication boundary**, not a fixed label for the entire system.

For HTTP, the consumer sends the request and the provider returns the response. For consumer-driven message Pact, the consumer is typically **the party receiving and handling the message**, and the provider is **the party producing the message**. The Broker stores Pact relationships by the published names; it does not automatically infer the system diagram from Kafka topic names or HTTP routes.

### 3.2. Version Must Identify a Build

Example versions:

```text
order-service:
  o-101  -> Git commit a41d3b...
  o-102  -> Git commit c75e91...

catalog-service:
  c-201  -> Git commit b1930f...
  c-202  -> Git commit d741ae...
```

In a real system, use a commit SHA, an immutable build ID, or a version string that maps clearly to the tested artifact/digest. Do not use `latest` or just `main` as the sole version because they change over time.

**A branch is not a version.** Two different builds on the `main` branch are still two different versions. **An environment is not a version:** the same artifact can be promoted from staging to production without changing its version.

If provider verification runs on build `c-202` but the result is published under `c-201`, the evidence graph is wrong from the root. Pact Broker has no way to verify on its own that the commit SHA you pass is actually the commit running inside the JVM; **CI must produce trustworthy metadata consistent with the released artifact**.

## 4. Second Piece of Evidence: Pact Content Published by the Consumer

A Pact describes **the requirements that the consumer depends on**. For HTTP, an interaction can include:

- Required request method, path, query, headers, and body.
- Provider state that must be prepared before the interaction.
- Response status, headers, body, and matching rules.
- Metadata about the specification and related Pact capabilities.

An illustrative interaction example:

```json
{
  "consumer": { "name": "order-service" },
  "provider": { "name": "catalog-service" },
  "interactions": [
    {
      "description": "read product KB-42",
      "providerStates": [
        { "name": "product KB-42 exists" }
      ],
      "request": {
        "method": "GET",
        "path": "/api/products/KB-42"
      },
      "response": {
        "status": 200,
        "headers": {
          "Content-Type": "application/json"
        },
        "body": {
          "sku": "KB-42",
          "priceMinor": 129000,
          "currency": "VND"
        }
      }
    }
  ],
  "metadata": {
    "pactSpecification": { "version": "3.0.0" }
  }
}
```

This is **simplified JSON to illustrate structure**, not a full auto-generated Pact file. With complex matchers, a Pact will contain matching rules, generators, or other metadata per the Pact specification. Do not author or edit Pact JSON by hand just to make provider tests pass.

**Who produces this evidence?** The consumer tests of `order-service` use the Pact mock server to test their real client and output the Pact. Then the pipeline publishes the Pact along with the **consumer version**.

In a Pact JVM consumer test, an interaction is declared with a DSL similar to:

```java
@Pact(consumer = "order-service", provider = "catalog-service")
public RequestResponsePact productLookup(
        PactDslWithProvider builder) {
    return builder
        .given("product KB-42 exists")
        .uponReceiving("read product KB-42")
        .path("/api/products/KB-42")
        .method("GET")
        .willRespondWith()
        .status(200)
        .headers(Map.of("Content-Type", "application/json"))
        .body(new PactDslJsonBody()
            .stringValue("sku", "KB-42")
            .integerType("priceMinor", 129000)
            .stringValue("currency", "VND"))
        .toPact();
}
```

This example is an **interaction definition**, not a complete consumer test: a real test also needs the Pact mock server, JUnit extension, and calls through the application's HTTP client. In particular, the `integerType` matcher checks type and does not automatically guarantee all business rules for monetary amounts.

### Pact Content Differs From Consumer Version

Suppose `order-service@o-103` only changes the user interface without changing HTTP interactions with catalog. When publishing:

- The consumer version changes: `o-102` → `o-103`.
- The Pact content may **stay the same**.

The Broker can detect duplicate Pact content and associate multiple consumer versions with the same content, rather than treating every source code version as creating a behaviorally new contract. A verification result attached to the **corresponding content** can become useful evidence for multiple consumer versions using that exact content, according to the Broker's compatibility rules.

Conversely, if the consumer replaces `price` with `priceMinor`, the Pact content changes even if an operator forgets to change the version. That is why you must never arbitrarily reuse a version identifier for builds with different behavior.

## 5. Third Piece of Evidence: Provider Verification Result

A Pact file expresses **what the consumer needs**; it does not yet prove the provider is fulfilling it. The next piece of evidence is the **verification result** produced by provider CI.

In Java/Spring, a Pact JVM provider class using JUnit Jupiter may have the following structure:

```java
@Provider("catalog-service")
@PactBroker
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class CatalogProviderPactTest {

    @LocalServerPort
    int port;

    @Autowired
    ProductFixture fixture;

    @BeforeEach
    void setTarget(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verify(PactVerificationContext context) {
        context.verifyInteraction();
    }

    @State("product KB-42 exists")
    void productExists() {
        fixture.reset();
        fixture.addProduct("KB-42", 129000L, "VND");
    }
}
```

The example illustrates Spring Boot 3.x, assuming `ProductFixture` and imports/dependencies are configured. Package paths and methods vary by Pact JVM/Spring version; the code is not a complete runnable class if copied alone.

During provider verification:

1. The verifier reads one or more selected Pacts.
2. It invokes `@State` to set up preconditions for the corresponding interaction.
3. It sends requests to the real provider's HTTP target.
4. It compares responses against status, headers, body, and matching rules.
5. It records PASS/FAIL for the verification.
6. When publishing is configured appropriately, it sends the result to Pact Broker attached to the **provider version**.

For message contracts, the provider may be a producer emitting events; verification needs to capture the message generated by real producer code rather than necessarily calling an HTTP endpoint. The evidence relationship in the Broker follows the same principle: **consumer-published Pact + verified provider version + result**.

### What Can and Cannot a Result Tell Us?

A PASS result proves that **the tested provider version satisfied the relevant Pact content in the verification environment**, according to the matching rules of the executed interactions.

It does not prove:

- All endpoints of the provider are correct.
- The production database has sufficient data or the right schema.
- The real Kafka producer publishes to the right topic or handles retries or idempotency properly if those are not tested.
- There are no timeouts, network failures, TLS errors, or connection drops.
- Multi-step business workflows execute correctly end-to-end.
- The provider is compatible with new Pacts that have never been verified.

If provider states use incorrect fake data or tests target the wrong server, the result may also fail to represent the behavior that needs protection. Therefore, keep the test target, fixtures, provider version, and artifact identity consistent.

## 6. Linking Version–Pact–Verification: The Compatibility Matrix

A row of evidence can be modeled with the following set of attributes:

```text
Consumer:          order-service
Consumer version:  o-102
Pact provider:     catalog-service
Pact content:      requires priceMinor
Verified provider: c-202
Verification:      PASS
```

Another row:

```text
Consumer:          order-service
Consumer version:  o-102
Pact provider:     catalog-service
Pact content:      requires priceMinor
Verified provider: c-201
Verification:      FAIL
```

These relationships form the foundation for the **compatibility matrix**:

```mermaid
flowchart TD
    P1["Pact o-101: requires price"]
    P2["Pact o-102: requires priceMinor"]
    V1["Provider c-201"]
    V2["Provider c-202"]
    R11["PASS"]
    R12["FAIL"]
    R21["PASS"]
    R22["PASS"]

    P1 --> R11
    V1 --> R11
    P2 --> R12
    V1 --> R12
    P1 --> R21
    V2 --> R21
    P2 --> R22
    V2 --> R22
```

Note: this visualizes verified results, **not an algorithm where the Broker infers compatibility from JSON shapes on its own**. The Broker relies on verification results published by provider tests. If there is no result yet for a combination, the appropriate state is **no evidence yet**, not automatically PASS or FAIL.

### Three States to Distinguish

| Observed state | Meaning | Handling at the release gate |
|---|---|---|
| PASS | There is a successful verification result matching the relevant Pact/provider version | Can serve as evidence permitting deployment |
| FAIL | There is a result showing the provider does not satisfy the Pact | Block the incompatible combination and investigate the mismatch |
| UNKNOWN / missing data | No matching verification result or missing version/environment relationship | Do not infer compatibility; supply the missing evidence |

A green provider CI **does not guarantee** the Broker has a result if publishing failed. An existing result **does not guarantee** it is attached to the right version if CI passed incorrect metadata. The Broker can only evaluate accurately based on the data pipelines supply properly.

## 7. Fourth Piece of Evidence: Branch of the Version

Teams often have a main branch, feature branches, and hotfix branches. The Broker can store the relationship between an **application version** and a **branch**, thereby helping select which Pacts need verification.

For example:

```text
order-service@o-101  branch=main
order-service@o-102  branch=feature/price-minor
catalog-service@c-201 branch=main
catalog-service@c-202 branch=feature/add-price-minor
```

Branch helps answer: which **development stream** did this contract come from? However, branch does not say the version is deployed in production, nor does it replace a verification result.

A common mistake is for the provider to fetch only the latest Pact on the consumer's main branch. The contract of a consumer version running in production but released from another branch/hotfix could be missed. Therefore, the Pact selection policy should consider **both deployed versions** and **development branches that need support**.

### Branch Names Must Accompany Real Versions

Do not publish every build of main under the consumer version `main`. The right approach is to publish each build with an immutable version while attaching the `main` branch metadata. When a new commit arrives, the version changes while the branch name can stay the same.

This also applies to provider verification: `catalog-service@c-202` may belong to main or a feature branch, but the result must be attached to the exact provider version that was tested.

## 8. Fifth Piece of Evidence: Deployment and Release Records

Knowing only that `catalog-service@c-202` PASSED the Pact of `order-service@o-102` still does not answer: **which two versions are actually running together in production?**

The Broker needs to know which application versions have been **deployed** to each environment to support comparisons against existing combinations.

For example:

```text
Environment: production
  order-service   -> o-101
  catalog-service -> c-201

Environment: staging
  order-service   -> o-102
  catalog-service -> c-202
```

This information shows:

- Production still has the old order and old catalog.
- Staging is running the new order and new catalog.
- Evaluating deploying `order@o-102` to production is **a different question** from evaluating deploying `catalog@c-202` to production.

Pact Broker provides ways to record a deployment or a release depending on the workflow and version. The **environment** concept is used when applications have explicit deployment environments; **release** may be needed for products distributed to customers or scenarios that cannot be represented solely by a fixed deployment.

### Recording After a Successful Deployment

CLI example for the environments workflow:

```bash
pact-broker record-deployment \
  --pacticipant catalog-service \
  --version c-202 \
  --environment production
```

This is a command example, not an action that has been executed. The CLI/Broker must have its URL/token configured in CI; the pacticipant, version, and environment names must match the published data.

**Recording a deployment is not a verification result.** It states where a version has been deployed, not that the version is compatible. Conversely, a PASS result does not mean the version has been deployed.

If a deployment is aborted or rolled back, the pipeline must update environment data to match the actual outcome; never record a version as running merely because the build or tests succeeded.

## 9. From Evidence to Decision: can-i-deploy

`can-i-deploy` is not a command that reruns unit tests or sends HTTP requests. It is a **compatibility evidence query** based on the Pacts, provider verifications, and version/deployment records managed by the Broker.

Example before promoting catalog version `c-202` to production:

```bash
pact-broker can-i-deploy \
  --pacticipant catalog-service \
  --version c-202 \
  --to-environment production
```

The command must be run after the relevant Pacts and verification results have been published, and the production environment has been accurately recorded. The pipeline uses the exit status to decide whether to proceed with deployment.

Example before promoting consumer version `o-102` to production:

```bash
pact-broker can-i-deploy \
  --pacticipant order-service \
  --version o-102 \
  --to-environment production
```

That is **a different query**: the new order version must be compatible with the catalog version recorded by the Broker in production. Do not equate "the new provider build passed the Pact" with "the new consumer can be deployed alongside the currently running provider."

### Matrix Example

Suppose:

| Current production environment | Version |
|---|---|
| order-service | `o-101` |
| catalog-service | `c-201` |

And results:

| Consumer | Provider | Verification |
|---|---|---|
| `o-101` | `c-201` | PASS |
| `o-102` | `c-201` | FAIL |
| `o-101` | `c-202` | PASS |
| `o-102` | `c-202` | PASS |

Conclusions based on the illustrative evidence:

- Deploying `o-102` **before** upgrading catalog: carries breaking-change risk; compatibility conditions are not met.
- Deploying `c-202` while order is still `o-101`: has PASS evidence against the current consumer.
- After `c-202` has been deployed and recorded, deploying `o-102`: has PASS evidence for the new combination.

The deployment order in this example is the **expand-and-migrate** strategy. The Broker does not fix APIs or redeploy services by itself; it helps pipelines make decisions using versioned verification results.

### When Results Are Missing

If `o-102` has not yet been verified against `c-202`, the Broker should not be interpreted as having proven they are compatible. Under a strict release gate, the unknown state must be resolved by appropriate provider verification before deployment.

Similarly, if an application fails to record deployment after going to production, `can-i-deploy` may lack context about running versions. Accurate environment data is **part of the evidence**, not an optional administrative detail.

## 10. CI/CD Workflow: Who Sends Which Evidence?

A viable workflow:

```mermaid
sequenceDiagram
    participant CC as Consumer CI
    participant PB as Pact Broker
    participant PC as Provider CI
    participant CD as Deployment pipeline

    CC->>CC: Run Pact consumer tests
    CC->>PB: Publish Pact + consumer version/branch
    PB-->>PC: Trigger / be polled to verify new Pact
    PC->>PB: Fetch Pacts to support
    PC->>PC: Run provider verification on specific build
    PC->>PB: Publish result + provider version
    CD->>PB: can-i-deploy(version, environment)
    PB-->>CD: Evaluate compatibility
    CD->>CD: Deploy if eligible
    CD->>PB: Record successful deployment
```

In practice, triggering provider CI can happen via a Broker **webhook**, pipeline schedule, commit event, or an orchestrator system. A webhook is a mechanism to connect actions; **it is not a verification result itself** and does not mean the provider ran tests successfully.

### Consumer Side Publishes Pact

An illustrative Pact Broker CLI command:

```bash
pact-broker publish ./build/pacts \
  --consumer-app-version o-102 \
  --branch feature/price-minor
```

The command assumes the CLI is configured with Broker URL/auth and `./build/pacts` contains Pact files generated by consumer tests. Depending on the CLI version, different configuration flags may be used; the main purpose is to **publish the right Pact under the right consumer version, along with branch**.

Pact Broker does not verify on its own that the Pact file came from passing consumer tests; CI must ensure that tests ran against the real client and the artifact was generated from the right build.

### Provider Side Verifies and Publishes Result

In common Pact JVM provider versions, typical system property configurations look like:

```properties
pact.provider.version=c-202
pact.verifier.publishResults=true
pactbroker.url=https://broker.example.internal
```

Broker authentication credentials must be supplied securely via CI environment/secret store. `pact.provider.version` must identify the exact build under test; using `latest` or a version different from the deployed artifact can make the result useless or misleading.

Gradle Groovy DSL example to pass metadata into the test task JVM:

```groovy
tasks.named('test', Test) {
    useJUnitPlatform()

    def providerVersion = System.getenv('PROVIDER_VERSION')
    def brokerUrl = System.getenv('PACT_BROKER_URL')
    def brokerToken = System.getenv('PACT_BROKER_TOKEN')
    def isCi = System.getenv('CI') == 'true'

    if (providerVersion) {
        systemProperty 'pact.provider.version', providerVersion
    }
    if (brokerUrl) {
        systemProperty 'pactbroker.url', brokerUrl
    }
    if (brokerToken) {
        systemProperty 'pactbroker.auth.token', brokerToken
    }

    def canPublish = isCi && providerVersion && brokerUrl && brokerToken
    systemProperty 'pact.verifier.publishResults',
        canPublish.toString()
}
```

This is an example of passing properties, **not a mandatory configuration** for every project. With authentication methods other than tokens, the conditions to enable publishing will differ; property names must be checked against the Pact JVM version. In CI, it is better to **fail fast when required versions or credentials are missing**, rather than silently skipping publishing and still reporting the pipeline as successful.

### Execute Against One Exact Build

Link the chain:

```text
Provider git commit -> build artifact/digest -> Pact verification
                    -> provider version in Broker
                    -> can-i-deploy -> deployment record
```

If CI verifies image A but deploys image B rebuilt with different dependencies, A's PASS result is not direct evidence for B. Use an immutable artifact and keep a reliable version–artifact mapping.

## 11. Pending Pacts and WIP Pacts: Why Can a Pipeline Be Green Despite a Mismatch?

In Pact Broker, teams can enable mechanisms like **pending** or **WIP (work in progress) pacts** to support collaboration when a consumer publishes new expectations before the provider implements them.

- **Pending:** can affect whether a failed verification immediately fails the provider pipeline, depending on contract state/verification history.
- **WIP:** helps include in-development Pacts in the set the provider tries to verify according to selector policies.
- **Verification outcome:** the actual mismatch must still be recorded accurately, not turned into PASS just because the provider build is allowed to continue.

For example, `order@o-102` requires `priceMinor` while `catalog@c-201` does not yet support it. When pending is configured appropriately, the provider pipeline may not be immediately blocked by the new Pact. However, **consumer o-102 still has no evidence that catalog c-201 will satisfy it**, and `can-i-deploy` remains the decision gate for the combination to be deployed.

Comparison table:

| Observation | Can we infer? |
|---|---|
| Provider pipeline is green due to pending | Do **not** infer that all Pacts PASSED |
| Provider verification reports FAIL | There is a mismatch to resolve or a test cause to investigate |
| Broker has a PASS result for the relevant Pact/version | There is compatibility evidence within that contract's scope |
| `can-i-deploy` allows the combination to be deployed | There is sufficient compatibility evidence under current data and rules; it does not prove the entire system is bug-free |

Pending and WIP allow changes to proceed incrementally, not as a license to ignore consumers depending on old or new contracts.

## 12. Webhooks and Automation: Connecting Workflows, Not Creating Technical Evidence

One benefit of Pact Broker is helping teams **coordinate pipelines** via webhooks/events when a Pact is published, when verification is needed, or when results change.

For example:

```mermaid
flowchart LR
    A["Consumer publishes new Pact"]
    B[("Pact Broker")]
    C["Webhook / CI trigger"]
    D["Provider verification job"]
    E["Publish result"]
    F["Release gate"]
    A --> B --> C --> D --> E --> B --> F
```

Distinguish clearly:

- **Webhook delivered successfully:** CI received the signal to run work.
- **Provider verification ran:** tests executed against a specific provider build.
- **Result published successfully:** the Broker has a PASS/FAIL record for the right Pact/provider version.
- **Compatibility gate succeeded:** the target version combination was evaluated as eligible.

These steps do not substitute for one another. If a webhook arrives but the job does not run, the Broker has no new verification. If the job runs but the publish token expired, the local result does not automatically appear in the Broker.

In large systems, you must handle webhook redeliveries, concurrent jobs, rate limits, retries, and pipeline idempotency; do not let a duplicate trigger produce a result attached to the wrong version.

## 13. What Does Pact Broker Not Store or Prove?

Some misconceptions lead teams to expect too much from the Broker.

| Claim | Guaranteed by Pact Broker merely by storing Pacts/results? |
|---|---|
| The consumer described the requests/responses/messages it needs | **Published Pact data exists**, but consumer test quality is the team's responsibility |
| The provider ran verification and published PASS/FAIL by version | **Corresponding record exists** if the pipeline published successfully |
| The provider code actually pointed to the right build/target during testing | **Not self-proven**; depends on the test harness and provenance |
| All endpoints and all business scenarios are tested | **No**; Pact only describes the scope the consumer published |
| Production Kafka always delivers messages to the right topic, right key, without duplicates | **No** |
| Production HTTP will not time out or suffer DNS or certificate errors | **No** |
| Actual database schemas and migrations are always compatible | **No** |
| Payment, inventory, and refund workflows work end-to-end | **No** |
| A version has been deployed in an environment | **Can store that information**, if the pipeline records it accurately |
| A version can be deployed alongside other versions | **Can evaluate based on available evidence**, not an absolute guarantee |

The Broker is a **contract compatibility evidence ledger**, not a repository for all telemetry/test artifacts or a production runtime verification system.

In CI/CD, combine:

1. Pact consumer tests to protect how clients/handlers use the interface.
2. Pact provider verification to check that the implementation satisfies contracts.
3. Integration tests with real HTTP/broker/database to catch transport and persistence bugs.
4. Schema/migration tests and business tests for domain constraints.
5. Release gates based on the Broker and accurate deployment records.
6. Runtime observability, alerting, and rollback plans for failures outside contracts.

## 14. Comparing Pact Broker With a Pact Folder and With Spring Cloud Contract

### 14.1. Folder Containing Pact JSON Files

A `pacts/` folder allows storing JSON files produced by consumer tests. It is useful for learning or local runs, but by itself it does not answer:

- Which consumer version does this file belong to?
- Which provider build verified this file?
- Was the latest result PASS or FAIL?
- Which version is running in production?
- Is the consumer in production using a verified contract?

You could build a metadata system around files yourself, but Pact Broker provides the relationships and workflows serving this goal.

### 14.2. Spring Cloud Contract

Spring Cloud Contract typically manages contract DSLs on the provider side and generates provider tests/stubs. It is valuable for Java/Spring, but its sharing and evidence mechanisms differ from Pact Broker.

| Aspect | Pact + Pact Broker | Typical Spring Cloud Contract |
|---|---|---|
| Source of expectations | Consumer publishes Pact | Provider manages contract DSL |
| Provider check | Verify Pact with Pact JVM or corresponding verifier | Tests generated from contracts |
| Serving consumer | Pact mock server / message tests | Stub artifact / Stub Runner |
| Two-sided compatibility evidence | Pact content, participant versions, verification results, deployments in Broker | Versioned contracts/stubs and CI results per project strategy |
| Deploy decision | `can-i-deploy` using Broker data | Requires designing a corresponding release gate from artifact/test records |

**Generating a stub does not mean a Pact verification result has been published.** Conversely, Pact Broker receiving PASS does not automatically create a Spring Cloud Contract stub. If an organization uses both, clearly specify where each contract is managed and how versions are linked to avoid two conflicting sources of truth.

## 15. Common Operational Mistakes That Cause Missing or Wrong Evidence

| Symptom | Break in the evidence chain | Remediation |
|---|---|---|
| Consumer test green, but Broker has no new Pact | Pact not published or published with wrong version | Check consumer publish step and source artifact |
| Pact exists, but provider is not triggered | Missing webhook/CI or selector | Check trigger, build schedule, and Pact selection |
| Provider JUnit test green, but no result | Wrong publish flag/tokens/URL or test selected no Pacts | Check reports, system properties, and relevant Broker logs |
| PASS result sits under `latest` version | Version is not immutable | Use commit/build ID mapped to the exact artifact |
| Broker has PASS for old Pact, but new consumer fails | New Pact content not verified yet | Publish new Pact and corresponding provider verification |
| `can-i-deploy` reports insufficient evidence | Missing results or missing deployment records | Check matrix, target environment, and version |
| Broker allows deploy based on stale data | Pipeline does not record actual deployments | Add environment updates after deploy/rollback |
| Pipeline green, yet pending verification has mismatch | Pending policy lets the job complete | Inspect per-Pact results and `can-i-deploy` for target version |
| Provider test verifies a mock server instead of real API | Test harness uses wrong target | Fix HTTP target/fixture, rerun provider verification |
| Two services use inconsistent pacticipant names | Version/Pact/result cannot link properly | Standardize application identity per boundary |
| Broker secret exposed in CI logs | Lack of credential management | Use secret manager, mask tokens, least privilege |
| New service added without any Pact | Missing consumer coverage | Add consumer contract tests; do not assume another service's tests protect it |

**The most important debugging question:** "Which node or edge is missing in the evidence graph?" For instance, the Pact exists and the provider verified it, but the edge linking the result to the **right provider version** is missing. Or a PASS verification exists, but the deployment record does not yet state which version production is running.

## 16. An Evidence-Backed Release Workflow From Start to Finish

Consider expanding a response from `price` to `priceMinor`.

### Stage 1: Consumer Publishes New Requirement

`order-service@o-102` needs `priceMinor`. A consumer test is written to actually use this field. After the test PASSES, the Pact is published to the Broker with version `o-102` and the appropriate branch.

**Evidence obtained:** "Order application version o-102 requires communication as described in the new Pact."

**Missing evidence:** "The active catalog version satisfies the new Pact."

### Stage 2: Provider Verifies the New Pact

`catalog-service@c-201` returns `price`, so verification against Pact `o-102` FAILS. The Broker receives the FAIL result if the pipeline publishes properly.

**Evidence obtained:** "catalog c-201 did not satisfy the new Pact in the verification run."

A provider build `c-202` adds `priceMinor` while keeping `price`. Provider verification reruns against both the old and new Pacts; both PASS, and results are published under the exact version `c-202`.

**Evidence obtained:** "catalog c-202 satisfies both tested sets of requirements."

### Stage 3: Deploy Provider First

Production is running `order@o-101` + `catalog@c-201`. The pipeline queries `can-i-deploy` for `catalog@c-202` to production; the Broker uses results against the recorded order version. If evidence is sufficient, deploy catalog c-202 and record the successful deployment.

### Stage 4: Upgrade Consumer

Now production has `catalog@c-202`. The pipeline queries `can-i-deploy` for `order@o-102`. Because the corresponding PASS result exists, the release can be permitted according to policy. Deploy order o-102 and record the deployment.

### Stage 5: Retire Old Contract Support

Only after active consumer versions have been updated and retention/environment policies have been reviewed should the provider consider removing the `price` field. Removing it while `order@o-101` still exists in another environment can break the old consumer's contract.

Because of **Pact content + version + verification result + deployment record**, the Broker helps detect and manage version overlap phases instead of relying on guesswork or a single smoke test run.

## 17. Evidence Completeness Checklist

Before using Pact Broker as a deployment gate, check:

- [ ] Each Pact has a **consumer name** and **provider name** reflecting the exact communication boundary.
- [ ] Consumer version is an immutable build identifier, not `latest` or a branch name.
- [ ] Pacts are generated by consumer tests using real client/handler code, not hand-written JSON made to match the provider.
- [ ] Pacts are published to the right Broker from the artifact of the right consumer build.
- [ ] Provider verification downloads the right Pacts according to the selectors to support.
- [ ] Provider states/fixtures are deterministic, HTTP/message targets are close to the real implementation, and tests are order-independent.
- [ ] Provider version maps to the exact commit/build/artifact that was verified.
- [ ] Provider tests actually execute interactions, avoiding a "0 interactions yet green job" situation.
- [ ] Verification results publish successfully; PASS/FAIL is not confused with pending pipeline status.
- [ ] Branch is used as separate metadata, not as a replacement for version.
- [ ] The pipeline records deployment/release to the right environment once rollout succeeds.
- [ ] `can-i-deploy` is invoked with the **exact pacticipant, version, and environment** before deploying.
- [ ] UNKNOWN / missing result cases are handled explicitly, never defaulted to compatible.
- [ ] Broker tokens come from CI secrets and do not appear in source code or logs.
- [ ] Integration/business tests exist for things Pact Broker does not prove: DB migrations, broker routing, retries, idempotency, workflows, and runtime failures.

## 18. Reasoning Exercises

### Scenario A — Test PASSED but Cannot Deploy

Provider `catalog@c-202` has a green JUnit verification. The `can-i-deploy` command reports insufficient evidence.

**Question:** Can we conclude the Broker is broken?

**Answer hint:** Not yet. Check whether the test used the appropriate Pacts, whether the result was published, whether it was published under the right provider version, and whether the target environment has deployment records for running consumers. A local passing test does not automatically create all required relationships in the Broker.

### Scenario B — New Consumer Needs a New Field

`order@o-102` requires `priceMinor`. `catalog@c-201` already PASSED the Pact of `order@o-101` using `price`.

**Question:** Does the old PASS guarantee compatibility with the new consumer?

**Answer hint:** No. The Pact content is different, so the provider must verify the new Pact. A passing result for an old Pact does not automatically prove the new contract.

### Scenario C — Same Pact, New Consumer Build

`order@o-103` only modifies the UI; its Pact with catalog has the exact same content as `order@o-102`.

**Question:** Can the Broker associate the old verification result?

**Answer hint:** Possibly, if the Pact content is genuinely identical and Broker rules allow applying evidence to the corresponding content. However, the consumer version must still be published/recorded properly; do not mark the new version as deployed automatically or assume all other business changes have no impact.

### Scenario D — Webhook Delivered Successfully

The Broker successfully sends a webhook to provider CI after a Pact changes, but the provider job fails to start due to a runner error.

**Question:** Do we have provider compatibility evidence yet?

**Answer hint:** Not yet. A webhook is only a trigger signal. Provider verification must actually run and publish the result under the right version.

### Scenario E — Two Different Environments

Staging has `catalog@c-202`; production still has `catalog@c-201`. The new Pact of `order@o-102` PASSES with c-202 but FAILS with c-201.

**Question:** Why can staging be deployed while production cannot yet?

**Answer hint:** `can-i-deploy` evaluates against the target version/environment. PASS evidence with c-202 does not make c-201 compatible. You need to upgrade catalog in production first or choose an approach that ensures actual compatibility.

### Scenario F — Pending Pipeline Green Despite Pact Mismatch

A new Pact has a FAIL verification, yet the provider pipeline is allowed to finish due to a pending policy.

**Question:** Can we report "all Pacts PASSED"?

**Answer hint:** No. Pipeline green status and verification outcome are two different signals. Inspect the actual result, and the release gate for the new consumer must have compatibility evidence.

### Scenario G — Pact Broker Has Enough PASSes, Yet Production Still Fails

Provider `order-service` emits `OrderPlaced` with a body matching the Pact, but the wrong Kafka message key causes the consumer to process out of order.

**Question:** Did Pact Broker "stop working"?

**Answer hint:** No. Contract results have a specific scope: the verified content/metadata. The Broker does not guarantee transport or partition ordering if those properties were not tested. You need integration tests with real Kafka and appropriate idempotency/ordering handling rules.

## Conclusion

**Pact Broker stores and links compatibility evidence across versions**: participating application names, versions, consumer Pact content, provider verification results, branch metadata, and deployment/release information. From those relationships, the Broker supports the compatibility matrix and the `can-i-deploy` command so CI/CD can decide whether a version has enough evidence to deploy to a target environment.

The trustworthiness of that decision depends on **contract quality**, **provider verification actually running against the right build**, **immutable version metadata**, **successful publication**, and **accurate deployment records**. Pact Broker does not run all integration tests itself, does not prove entire workflows, and does not automatically fix breaking changes. It is the place that connects properly produced evidence so independently releasing teams can still coordinate safely.
