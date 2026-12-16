# Feature Branch Development Workflow

In a Java/Spring system with multiple independently deployed services, two teams may develop the same feature on **two different feature branches or the same branch name**. For instance, the `checkout-service` team wants to display stock availability in the shopping cart, while the `catalog-api` team must add stock data to the API. Waiting until merge into `main` to run Pact means a change could break integration before being caught. Conversely, if the consumer publishes a new Pact on a feature branch and provider CI immediately treats any unsupported expectation as a mandatory production failure, the provider team gets blocked by **undeployed** features.

A workflow using **Pact Broker branches**, **immutable application versions**, **consumer version selectors**, **pending/WIP pacts**, and **`can-i-deploy`** lets both teams exchange expectations early while distinguishing *experimental contracts* from *versions active in an environment*. This lesson belongs to the **Versions and Branches** chapter of the Java/Spring contract testing module using Pact JVM, Pact Broker, and CI/CD; Spring Cloud Contract is contrasted where distinctions are needed.

The lesson aims to systematically answer:

1. When a consumer creates a new Pact on a feature branch, how should it publish without corrupting `main` data?
2. Which Pacts should the provider select to both protect deployed consumers and get early feedback on new features?
3. When a new Pact is not yet compatible, how do test results, pending status, and deployability differ?
4. After merging, what branch/version does the new build carry and what must be checked before deployment?

## 1. Four concepts that must not be conflated

| Concept | Example | Question answered | Must NOT be inferred |
|---|---|---|---|
| **Git branch** | `feature/show-stock` | Which branch is the source code developed on? | That a branch is an immutable build |
| **Pact Broker branch** | `feature/show-stock` attached to a participant version | Which development stream does an application version belong to? | That two participants sharing a branch name are automatically compatible |
| **Application version** | `checkout-service@c8f42a1` | Which specific consumer/provider build produced/tested the Pact? | That a version can change code while remaining the same build |
| **Deployment environment** | `test`, `staging`, `production` | Which version is actually running in the target environment? | That branch `main` is always the version running in production |

For example, `checkout-service@c8f42a1` belongs to branch `feature/show-stock`. Even as the branch receives more commits, version `c8f42a1` still identifies **one specific build**, not the entire current state of the branch. The same branch name `feature/show-stock` may appear in `catalog-api`; those are **two independent participants**, and matching names are only useful if the workflow intentionally uses matching-branch selection.

A version can be linked to a branch via Broker metadata. When subsequent commits are built, create a **new application version** rather than publishing different Pact content under the same version. Upon merging into `main`, `main` CI typically creates a new build/version and publishes the Pact with branch `main`, rather than "re-labeling" the feature Pact as evidence for an untested build.

## 2. Why does a feature-branch workflow need Pact Broker?

Without branch/version info, providers can hit two extremes:

- **Checking only old Pacts:** provider CI stays green, unaware that the new consumer will soon require an `availability` field.
- **Treating every new Pact as a mandatory gate:** a consumer PR publishing an unsupported contract can turn the entire `main` provider pipeline red, even when no deployed application is broken.

Pact Broker stores a multi-dimensional relationship:

```text
consumer participant + consumer version + branch
              |
              | publishes Pact (interaction expectations)
              v
provider participant + provider version + branch
              |
              | verification result for the selected Pact
              v
environment / deployment records + compatibility decision
```

Therefore, **compatibility is not a property of a standalone branch**. It is evidence about a **consumer–provider version pair** and the set of applications that actually require protection during deployment.

## 3. Running scenario: displaying stock status in checkout

Initially, `checkout-service` fetches prices from `catalog-api` via:

```http
GET /products/sku-42 HTTP/1.1
Accept: application/json
```

Currently supported response:

```json
{
  "sku": "sku-42",
  "price": {
    "amount": 89.90,
    "currency": "VND"
  }
}
```

The checkout team creates branch `feature/show-stock` to display purchasable stock. The new consumer wants to read `availability.inStock`:

```json
{
  "sku": "sku-42",
  "price": {
    "amount": 89.90,
    "currency": "VND"
  },
  "availability": {
    "inStock": true
  }
}
```

`catalog-api` `main` does not yet return `availability`. During development, this is an **unfulfilled new expectation**, not necessarily a bug in the production provider. However, **the new checkout must not deploy** into an environment still using a provider lacking this field, unless the consumer has a proper compatibility fallback/feature flag reflected in the contract.

From this scenario, we design a branch contract workflow that neither fabricates evidence nor turns mismatches "green."

## 4. Lifecycle diagram of a feature branch

```mermaid
flowchart TD
    A["Consumer branch: feature/show-stock"] --> B["Write Pact consumer test for availability"]
    B --> C["Run test against mock, generate Pact JSON"]
    C --> D["Publish Pact + consumer SHA + branch"]
    D --> E["Broker stores feature branch Pact"]
    E --> F["Provider feature branch selects new Pact"]
    F --> G["Implement + verify against provider test target"]
    G --> H["Publish verification + provider SHA"]
    H --> I{"Candidate versions compatible?"}
    I -->|No| J["Adjust provider/consumer, create new version"]
    J --> B
    I -->|Yes| K["PR review and merge in safe order"]
    K --> L["Main CI builds new version, publishes/verifies"]
    L --> M["can-i-deploy per environment"]
    M --> N{"Sufficient evidence for deploy?"}
    N -->|No| O["Add verification or fix breaking change"]
    N -->|Yes| P["Deploy verified artifact"]
    P --> Q["Record successful deployment"]
```

**Never jump automatically from "feature branch Pact PASS" to "allowed to deploy to production."** You must query the Broker for the **candidate version and target environment**, because production may run a different set of consumer/provider versions than the branch under test.

## 5. Step 1 — Consumer updates code and Pact on the feature branch

The consumer can use Pact JVM JUnit 5 to describe the new API portion. Condensed example:

```java
@ExtendWith(PactConsumerTestExt.class)
@PactTestFor(providerName = "catalog-api")
class CheckoutStockPactTest {

    @Pact(consumer = "checkout-service")
    RequestResponsePact productWithStock(PactDslWithProvider pact) {
        return pact
            .given("product sku-42 has stock")
            .uponReceiving("checkout requests product availability")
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
                    .closeObject()
                    .object("availability")
                        .booleanType("inStock", true)
                    .closeObject())
            .toPact();
    }

    @Test
    @PactTestFor(pactMethod = "productWithStock")
    void checkoutCanReadAvailability(MockServer mockServer) {
        CatalogClient client = new CatalogClient(mockServer.getUrl());
        ProductDetail product = client.load("sku-42");

        assertEquals("sku-42", product.sku());
        assertTrue(product.availability().inStock());
    }
}
```

The example assumes `CatalogClient` and `ProductDetail` are defined by the project; add corresponding Pact consumer/JUnit Jupiter imports and dependencies. Meaning:

- `@Pact` expresses **checkout**'s need, not `catalog` `main`'s current response.
- `@PactTestFor` binds the interaction test to provider logic.
- The test genuinely calls the HTTP client pointing at Pact's `MockServer`; mocking the client itself with Mockito stops testing real HTTP requests.
- `booleanType("inStock", true)` enforces JSON boolean type; if the consumer only needs a boolean type, `true` is an example value. If business rules require "in stock = true" for this provider state, stronger equality/value assertions may be needed.
- `given("product sku-42 has stock")` is the provider state prepared during provider verification; consumer tests do not seed a real database.

### 5.1. Green consumer test does not prove catalog is ready

Consumer test PASS shows checkout can parse the response returned by the Pact mock server. It **does not prove** `catalog-api` `main` includes the `availability` field. The next step is publishing the new Pact so the provider feature branch or provider CI can verify it.

### 5.2. Watch versions and matchers in evolving features

Do not hardcode `availableQuantity=17` in a Pact if checkout only needs a numeric type; inventory counts change naturally. Conversely, do not make matchers so loose they accept string `"seventeen"` when the client expects an integer.

For endpoints with multiple states, write explicit interactions for `inStock=true` and `inStock=false` if checkout actually handles them differently. Omitting error paths or out-of-stock states from the Pact leaves the contract incomplete for the new consumer scope.

## 6. Step 2 — Publish the Pact from the branch with an immutable version

After consumer tests, CI can produce:

```text
build/pacts/
└── checkout-service-catalog-api.json
```

Only publish when tests ran, the file is fresh from the **current run**, participant names are accurate, and required interactions are present. Illustrative CLI command:

```bash
pact-broker publish build/pacts --consumer-app-version "$CONSUMER_SHA" --branch "$CONSUMER_BRANCH" --broker-base-url "$PACT_BROKER_URL" --broker-token "$PACT_BROKER_TOKEN"
```

Example variables in trusted CI:

```text
CONSUMER_SHA=c8f42a1
CONSUMER_BRANCH=feature/show-stock
PACT_BROKER_URL=https://pact.example.internal
PACT_BROKER_TOKEN=<CI secret, value hidden>
```

This is illustrative Pact Broker CLI syntax; pin CLI/Broker versions and check your toolchain's exact options. Tokens must come from a secret store, never hardcoded in repos, Pact files, or logs.

**Metadata that determines correctness:**

| Field | Correct value | Value that easily breaks workflow |
|---|---|---|
| Consumer participant | `checkout-service` | `checkout-service-feature-show-stock` |
| Consumer version | **checkout**'s SHA/build ID | `catalog`'s SHA or `"latest"` |
| Consumer branch | `feature/show-stock` | Hardcoded `main` for all PRs |
| Provider participant in Pact | `catalog-api` | `catalog-api-staging` |
| Pact artifact | Fresh file from consumer tests | Leftover file from stale workspace |

Creating a distinct participant per feature branch **fragments identity**: provider selectors and compatibility history can no longer link versions of the same application. Broker branches and application versions were specifically built to express this scenario.

### 6.1. Can you publish using the Gradle plugin?

Yes. In Gradle projects, the Pact build plugin can orchestrate publishing with `pactDirectory`, Broker URL, credentials, version, and branch from CI. Exact DSL and task names like `pactPublish` depend on plugin version. Whether using the plugin or CLI, the principles remain unchanged:

1. Consumer Pact tests run first.
2. Pact output directory is verified.
3. Application versions are never reused for different content.
4. Publishing declares the **real branch**, never hardcoded `main`.
5. CI confirms the Broker received the Pact under the right participant/version.

Do not run both the plugin and CLI on two different directories just to "be safe"; they might publish conflicting contracts under the same version.

## 7. Step 3 — Which Pacts does the provider select on a feature branch?

Provider `catalog-api` has two simultaneous needs:

- **Protect production:** verify Pacts of consumer versions deployed/released in supported environments.
- **Early feedback:** verify the new Pact from `checkout-service`'s feature branch before teams merge.

Pact Broker supports **consumer version selectors**; common concepts include:

| Selector/group | Purpose | Notes |
|---|---|---|
| **main branch** | Representative Pact for the consumer's main line | Not implicitly the version running in production |
| **matching branch** | Selects Pacts whose branch matches the provider's running branch | Only effective when both teams coordinate branch names |
| **explicit branch** | Selects Pacts of a named consumer branch | Fits when two repos use different branch names |
| **deployed/released versions** | Protects consumer versions running or released in an environment | Requires up-to-date deployment/release records |
| **WIP Pact selection** | Discovers new Pacts not yet covered by standard selectors per Broker support | Depends on feature config and Broker/verifier version |

A pragmatic strategy is **always protect active consumers**, while **adding in-development Pacts** the provider intends to support. Never replace production consumers with "only the latest feature Pact."

### 7.1. Matching branch is not "matching provider version"

Suppose:

```text
checkout-service:
  branch = feature/show-stock
  version = c8f42a1

catalog-api:
  branch = feature/show-stock
  version = p77ab33
```

When the provider verifier uses a matching-branch strategy, the Broker can select Pacts from consumer branch `feature/show-stock` matching the running provider branch. It does **not** assert the two SHAs are related, nor generate verification results automatically. You must still run the provider verifier on build `p77ab33`.

If the two repositories use different names:

```text
checkout: feature/show-stock
catalog:  feature/add-availability
```

plain matching-branch may fail to select the needed Pact. In that case, choose an explicit consumer branch or an intentional branch-linking workflow. If a fallback to `main` occurs when no matching branch is found, logs must clearly show which Pacts were **actually selected**. A green build caused by accidentally verifying only an old `main` Pact **does not prove the new feature is compatible**.

### 7.2. Pseudo-configuration for selecting Pacts

**Conceptual** provider CI configuration example, not mandatory JSON API for all Pact JVM versions:

```json
{
  "providerBranch": "feature/show-stock",
  "consumerVersionSelection": [
    {"deployedOrReleased": true},
    {"matchingBranch": true},
    {"branch": "feature/show-stock"}
  ],
  "includeWipPacts": true
}
```

Selectors and combinations vary across Pact Broker/JVM versions, plugin capabilities, and permissions. Never paste pseudo-JSON into `@PactBroker` and assume it works. Configure via annotations, system properties, or client options matching your version, then confirm the actual loaded Pact list.

**Post-selection check:** the count of Pacts/interactions must fit the run's intent; never accept `0 interactions` or only an old Pact as proof that a feature was verified.

## 8. Step 4 — Provider implements the feature and verifies the Pact

`catalog-api` creates branch `feature/show-stock`, adds `availability.inStock`, and runs provider verification with Pact JVM/JUnit 5 on the Spring Boot test runtime.

Provider test skeleton:

```java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
@Provider("catalog-api")
@PactBroker
class CatalogPactProviderVerificationTest {

    @LocalServerPort
    int port;

    @Autowired
    ProductRepository products;

    @BeforeEach
    void configureTarget(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @State("product sku-42 has stock")
    void productHasStock() {
        // Fixture only inside isolated test database.
        products.deleteAll();
        products.save(productFixture("sku-42", 12, "VND"));
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verify(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
```

The example needs imports, a `productFixture` definition, repositories, Broker auth, consumer version selectors, and exact Pact JVM dependencies. Its purpose is illustrating the integration path rather than being a standalone compilable project.

Key points:

- `@Provider("catalog-api")` must match the provider name inside the Pact.
- `@PactBroker` only defines the **Pact source**; it does not itself guarantee results are published.
- `@State` must set up exact data matching the consumer's `given`.
- `HttpTestTarget` calls the listening real Spring Boot server, not the Pact mock server.
- `context.verifyInteraction()` checks the provider response against Pact matchers.
- Tests must run with the **candidate provider version** and Pacts actually selected on the feature branch.

If the verifier reports `availability` missing, verify the provider is running the new feature build with proper fixtures; never edit the Pact to remove the field just to pass tests while the consumer still requires it.

## 9. Step 5 — Publish verification results for the provider version

A passing JUnit provider test on a branch is only **local evidence**. For the Broker to check candidate version pairs, provider CI must publish results under the exact provider build identity.

Example JVM properties commonly used in Pact JVM provider workflows:

```text
pact.verifier.publishResults=true
pact.provider.version=p77ab33
pact.provider.branch=feature/show-stock
```

Identities:

| Evidence | Participant | Version | Branch |
|---|---|---|---|
| Consumer Pact | `checkout-service` | `c8f42a1` | `feature/show-stock` |
| Provider verification | `catalog-api` | `p77ab33` | `feature/show-stock` |

Property names and branch/publication support must be checked against your Pact JVM version. Never publish verification from a personal machine with CI `main`'s provider SHA: tests might run on uncommitted code or different config, creating misattributed evidence.

After publishing, verify in the Broker:

1. The new consumer Pact sits under `checkout-service@c8f42a1`.
2. The provider result sits under `catalog-api@p77ab33`.
3. The exact Pact content/consumer version was verified, not the old `main` contract.
4. Real PASS/FAIL outcomes are recorded; "not selected" is never turned into PASS.
5. Branches and environments are managed separately, never mixed into participant names.

## 10. Pending pacts: a failing new Pact does not necessarily block provider main

In consumer-driven collaboration, consumers may propose new expectations before providers implement them. If every new Pact immediately made **provider `main` CI fail**, an unmerged consumer branch could heavily disrupt all provider builds.

**Pending pact** is a Pact Broker/provider verifier mechanism addressing this. Simply put, a Pact not yet successfully verified by the relevant provider branch can be treated as *pending*, depending on conditions and Broker data. When enabled and supported, a pending Pact failure may **not fail the provider build** merely because the provider has not yet fulfilled the new requirement.

Three facts must be separated:

1. **The interaction actually verified as FAIL.** Pending does not turn a wrong response into a right one.
2. **Provider CI build may avoid being blocked by a pending failure**, per verifier configuration.
3. **Compatibility results used for deployment still evaluate reality.** Never interpret "test job green due to pending" as "candidate provider is compatible with candidate consumer."

### 10.1. Example

```text
Consumer Pact: checkout-service@c8f42a1
Branch: feature/show-stock
Request: GET /products/sku-42
Expected: response.availability.inStock (boolean)

Provider main build: catalog-api@p70
Actual: availability field absent

Verification result: FAIL for this Pact
Pending handling: may avoid blocking main CI
Deployability of checkout c8f42a1 against catalog p70: NOT proven
```

If the team wants to deploy the new checkout while production provider remains `p70`, this mismatch proves it is **unsafe** without a backward-compatible fallback. The pending mechanism enables flexible development, **not a license to ignore breaking changes**.

### 10.2. Pending does not mean ignoring all failures

Normally, Pacts already verified successfully for a provider branch/context should not be treated like a brand-new uncommitted feature Pact. If a subsequent provider version breaks an already-supported contract, that is a regression that must block according to policy.

Exact rules determining "pending" depend on Broker and provider verifier versions. Inspect actual statuses in verification results rather than trying to toggle pending flags by renaming branches or editing Pacts.

## 11. WIP pacts: discovering new consumer needs without breaking main

**Work-in-progress pacts** (WIP pacts) add newly relevant Pacts that configured selectors might not yet explicitly cover, depending on Broker and verifier support/configuration. The goal is giving providers early signals of evolving consumer needs without manually registering every branch name.

Example:

```text
Consumer checkout feature branch -> new availability Pact
Provider main selectors -> main/deployed consumer Pacts
WIP enabled -> may also include the new availability Pact
Provider main lacks support -> verification fails on that Pact
Pending semantics -> may avoid blocking provider main CI
```

**These two mechanisms are not synonymous:**

- *WIP selection* governs **which Pacts are selected for verification attempts**.
- *Pending semantics* governs **whether a mismatch on a selected Pact fails the build under current policy**.

They often work together, but should not be merged into "WIP means Pacts that automatically pass." Check Broker/verifier versions, time-window conditions, and WIP config capabilities, as well as the actual Pact list/verification results.

### 11.1. When not to enable WIP indiscriminately

In repositories with dozens of consumer feature branches, WIP selection can inflate interaction counts and build times. If provider state handlers must seed data for many unimplemented features, CI can get noisy. Ensure you:

- Scope Pact sources accurately by participants and provider ownership.
- Monitor selected Pact counts and verification duration.
- Separate pending failures from regression failures.
- Prune stale branches/features via retention/cleanup policies.
- Keep release gates anchored on actual compatibility, not merely the exit code of a job with pending enabled.

## 12. Step 6 — Check compatibility of candidate versions

Once two feature branches verify each other successfully, do not rush to merge based solely on `BUILD SUCCESS`. Key questions are **which version pair was verified** and **which build will deploy to which environment**.

Suppose:

```text
checkout-service@c8f42a1 (feature/show-stock)
catalog-api@p77ab33    (feature/show-stock)
Verification of c8f42a1 against p77ab33: PASS

Production currently:
checkout-service@c7a0000
catalog-api@p70
```

This proves the candidate provider satisfies the candidate consumer's Pact **within the scope of tested interactions**, yet production still runs `p70`. Consumer candidate `c8f42a1` should not deploy before the supporting provider unless checkout has a tested safe fallback reflected in the contract.

### 12.1. `can-i-deploy` per environment

Illustrative command checking provider candidate deployability:

```bash
pact-broker can-i-deploy --pacticipant catalog-api --version "$PROVIDER_SHA" --to-environment production --broker-base-url "$PACT_BROKER_URL" --broker-token "$PACT_BROKER_TOKEN"
```

And for the consumer candidate:

```bash
pact-broker can-i-deploy --pacticipant checkout-service --version "$CONSUMER_SHA" --to-environment production --broker-base-url "$PACT_BROKER_URL" --broker-token "$PACT_BROKER_TOKEN"
```

This illustrates Pact Broker CLI syntax supporting `--to-environment`. It means **evaluating the candidate version against relevant participant versions in the production environment**, based on actual records. If production runs an older provider, the result for the new consumer may show incompatibility or missing evidence even if the provider feature branch PASSED.

Never confuse `--to-environment production` with the Git branch label `main`. Environment is **deployment data**, not source code state.

### 12.2. After deploying, record the exact environment

Example:

```bash
pact-broker record-deployment --pacticipant catalog-api --version "$PROVIDER_SHA" --environment production --broker-base-url "$PACT_BROKER_URL" --broker-token "$PACT_BROKER_TOKEN"
```

Record only after deployment **genuinely succeeds**. On rollback, environment data must also be updated via operational procedures, otherwise the Broker will evaluate compatibility against stale versions.

## 13. Merging and releasing in expand–contract order

For the new `availability.inStock` field, a typically safe sequence is:

1. **Provider expands** response to include the new field without removing old `sku` or `price`.
2. Provider feature branch verifies both the old production consumer Pact and the new checkout feature Pact.
3. Merge the provider first (if backward compatibility is ensured); `main` CI produces a **new provider version**, runs verification, and publishes results.
4. Deploy the new provider after `can-i-deploy` against the target environment.
5. Consumer merges the feature branch; `main` CI produces a **new consumer version**, runs Pact tests, and publishes the contract for `main`.
6. Consumer runs `can-i-deploy` to confirm the provider in the target environment already supports the new expectation.
7. Deploy consumer and record deployment.
8. Only once all old consumer versions stop using an old field do you consider the **contract** phase (removing old behavior).

```mermaid
sequenceDiagram
    participant CF as Checkout feature CI
    participant PF as Catalog feature CI
    participant B as Pact Broker
    participant PM as Catalog main/deploy
    participant CM as Checkout main/deploy
    CF->>B: Publish new Pact + consumer version/branch
    PF->>B: Verify feature Pact and active Pacts
    PF->>B: Publish result + provider feature version
    PM->>B: Publish/verify new provider main build
    PM->>B: can-i-deploy provider to production
    PM->>PM: Deploy backward-compatible provider
    PM->>B: Record provider deployment
    CM->>B: Publish Pact for consumer main build
    CM->>B: can-i-deploy consumer to production
    CM->>CM: Deploy consumer with new feature
    CM->>B: Record consumer deployment
```

This is **one suitable deployment order when the provider expands backward-compatibly**; not all changes can be provider-first. When an interface change must be breaking, you need a new API version, parallel formats, or a coordinated migration plan.

### 13.1. Why not just change the branch and re-label it `main`?

A Pact published from `checkout-service@c8f42a1` carries content generated from specific source and tests. After merging, `main` CI should rebuild and rerun to prove the merged code preserves that contract. Merge conflicts, dependency changes, or feature flags can make post-merge Pact content differ from the feature candidate.

Thus "feature verification PASS" is **valuable early feedback**, not a substitute for verifying the final release build.

## 14. Two repos using different branch names: how to coordinate?

Several models exist:

| Model | Advantages | Risks and controls |
|---|---|---|
| Same name `feature/show-stock` in consumer/provider | Matching-branch selectors apply easily | Relies on cross-repo naming discipline |
| Consumer branch differs from provider branch | Each team names branches by ticket | Requires explicit selector/linked branch in CI |
| Consumer PR publishes Pact; provider always reads `main` | Simpler CI | Misses new expectations before merge |
| Provider enables WIP/pending | Early visibility into unsupported Pacts | Must analyze pending failures; avoid overload |
| Ephemeral integration environment | Tests candidate provider + consumer together | Resource cost and requires consistent deployment metadata |

Do not alter **participant** names to link two branches. Regardless of branch naming, `checkout-service` stays checkout and `catalog-api` stays catalog. Relationships are expressed via versions, selectors, and test results, not fake apps like `catalog-api-feature-abc`.

### 14.1. When a branch has no Pacts selected

If matching-branch finds no consumer Pact and the verifier reports `0 tests executed`, CI must not conclude the feature was verified. Possible causes:

- Consumer did not publish after running tests.
- Wrong branch metadata.
- Provider uses a different branch name.
- Broker selector too strict or fallback only selected `main`.
- Pact contains a different provider participant name.
- Test task skipped or failed to load Broker credentials.

Log **actual verified Pact names, versions, and interaction counts**, not just exit codes.

## 15. PR workflow: separating gate types to avoid misblocking

A consumer PR and a provider PR can have multiple quality gates:

| Gate | Where it runs | Pass condition | Why it does not replace other gates |
|---|---|---|---|
| **Consumer Pact test** | Consumer feature CI | Client calls mock, valid Pact generated, tests PASS | Does not prove provider support |
| **Consumer publish** | Trusted consumer CI | Pact JSON stored in Broker under right version/branch | Broker still lacks provider result |
| **Provider feature verification** | Provider feature CI | Candidate provider satisfies selected Pacts | Only proves selected Pacts |
| **Provider main regression** | Provider main CI | Does not break critical consumer versions | New features may remain pending |
| **Publish verification result** | Provider CI | Broker receives exact provider version and Pact | Local PASS does not show in matrix |
| **Compatibility/deploy gate** | Release pipeline | `can-i-deploy` passes for target environment | Does not prove app is deployed |
| **Deployment recording** | Post-deployment | Broker reflects exact running version | Does not replace actual deployment |

A PR policy may allow **merging a consumer feature Pact** before provider support if production does not activate the feature yet (e.g., via feature flag), while release policy must still block deploying incompatible behavior. This requires clarity: **which candidate version's behavior does the Pact describe?** If tests use a different feature flag than the deployed build, the contract may misrepresent runtime.

### 15.1. Do not use pending to paint failing results green

If the verifier checks a feature Pact and reports a mismatch, record it accurately as FAIL in domain results. Pending should only decide **whether to block the job**. A dashboard showing a green CI job is not proof that every Pact PASSED.

Once provider code supports the feature, re-run verification on the **new provider version** and publish real results; never delete interactions or loosen matchers just to silence warnings.

## 16. CI/CD practice with Gradle, Maven, and Pact Broker CLI

Below are **illustrative** commands; task names and paths must be adapted to your project. Do not execute commands while reading.

### 16.1. Consumer Gradle

```bash
./gradlew clean test
pact-broker publish build/pacts --consumer-app-version "$CONSUMER_SHA" --branch "$CONSUMER_BRANCH" --broker-base-url "$PACT_BROKER_URL" --broker-token "$PACT_BROKER_TOKEN"
```

When a project uses a separate `contractTest` task, invoke the right task, configure `pact.rootDir` for it, and inspect newly generated Pact files. You may choose the Pact Gradle plugin `pactPublish` instead of the CLI, but maintain **one primary publish mechanism** to avoid publishing two different directories or versions.

### 16.2. Consumer Maven

```bash
./mvnw -B clean verify
pact-broker publish target/pacts --consumer-app-version "$CONSUMER_SHA" --branch "$CONSUMER_BRANCH" --broker-base-url "$PACT_BROKER_URL" --broker-token "$PACT_BROKER_TOKEN"
```

`target/pacts` is only right if Pact consumer tests write there. Check test reports and exact output paths before publishing. In multi-module Maven CI, each consumer may live in its own module requiring per-module version/artifact management.

### 16.3. Provider Java/Spring

Conceptual sequence:

```text
1. Obtain catalog-api provider SHA/branch from CI.
2. Configure provider Pact test to load right Pact selectors.
3. Use @SpringBootTest(RANDOM_PORT) + HttpTestTarget.
4. Run isolated @State fixtures and Pact verification.
5. Verify all required interactions executed.
6. Publish verification result with provider SHA/branch.
7. Cross-check results in Broker.
8. Use can-i-deploy at release boundary.
```

Example passing properties in CI for Maven provider tests:

```bash
./mvnw -B test -Dpact.verifier.publishResults=true -Dpact.provider.version="$PROVIDER_SHA" -Dpact.provider.branch="$PROVIDER_BRANCH"
```

Ensure the test runner executes the **exact provider verification class**. Version support, selector annotations, and publication properties must be checked against your Pact JVM line; never infer success merely because Maven exited 0.

## 17. Spring Cloud Contract on feature branches: differs from Pact Broker model

Spring Cloud Contract (SCC) typically versions DSL contracts alongside source code and generates **provider tests** and **stub mappings/JARs**. In a feature-branch workflow, a consumer can test a stub artifact built from the provider's feature version. However, this model does not natively include **Pact Broker branch selection and a consumer–provider verification matrix**.

| Aspect | Pact + Pact Broker | Spring Cloud Contract |
|---|---|---|
| Typical contract source | Consumer tests generate Pact JSON | Groovy/YAML Contract DSL |
| Feature branch artifact | Pact tagged with consumer app version + branch | Generated tests/stubs tagged with build/artifact version |
| Provider tests | Verify Pacts selected by selectors | Generated provider tests from DSL |
| Cross-team feedback | Broker fetches Pacts from relevant consumer branches/versions | Requires artifact repo/CI mapping to pick stubs/contracts |
| Pending/WIP | Broker/verifier feature when supported | No equivalent default semantics |
| Pre-deploy compatibility | `can-i-deploy` combining Pacts/verifications/deployments | Requires custom CI/release policies or extra integration |
| Version handling | Participant versions + branch/environment metadata | Maven coordinates/stub artifact versions and Git branches |

If a project uses SCC, it still needs consumer tests against matching stub versions, reliable provider tests, and coordinated safe merging/deploying. Do not turn a stub JAR into a Pact by renaming it; do not treat passing SCC tests as Pact Broker verification records.

## 18. Common feature-branch workflow errors

| Symptom | Possible cause | Investigation/fix |
|---|---|---|
| Pact on branch yet provider cannot find it | Wrong branch metadata/selector, different participant name | Check exact consumer version and selectors |
| Provider feature CI only verifies old `main` Pact | Matching-branch missed, silent fallback | Print actual selected Pact/interaction list |
| Consumer PR PASSES yet deploy is blocked | Target environment provider lacks new Pact support | Use expand–contract or phased rollout |
| Provider main CI fails on unmerged feature | Feature Pact selected as mandatory | Review pending/WIP policy and actual failure |
| Provider main CI green despite feature Pact mismatch | Pending failure does not block build | Never treat green job as compatibility PASS |
| Previously PASSING Pact now FAILS | Provider regression | Fix breaking change; never mask with pending |
| Branch name used as consumer version | Version reused across commits | Use immutable SHA/build ID |
| Branch name embedded in participant | New participant created per branch | Keep participant stable, use branch metadata |
| Verification result tagged with wrong provider SHA | Pipeline grabbed consumer SHA or used `latest` | Tag exact provider build verified |
| CI reports 0 interactions PASS | Tests not discovered/empty selectors | Fail job or report missing evidence |
| Merged to `main` without generating new Pact | Reused old feature artifact | Re-run consumer tests on `main` build |
| Production still runs old consumer | Verified only latest `main` Pact | Select Pacts via deployment records |
| `can-i-deploy` UNKNOWN | Missing verification or unrecorded environment | Publish proper results and record deployments |
| Fork PR lacks Broker token | CI intentionally withholds secrets | Use a trusted publication workflow |
| Feature Pact stores tokens/PII | Real requests copied into fixtures | Use synthetic data; handle leaks appropriately |

### 18.1. Ordered diagnosis

```text
Did Feature Pact consumer tests run and PASS?
  |
  +-- No -> fix client/Pact DSL/test discovery
  |
  +-- Yes -> Is new Pact JSON accurate in participant/interactions?
                 |
                 +-- No -> fix output/fixtures/parallel writes
                 |
                 +-- Yes -> Published with right consumer SHA + branch?
                                |
                                +-- No -> fix CLI/plugin/CI metadata
                                |
                                +-- Yes -> Did provider select the right feature Pact?
                                               |
                                               +-- No -> fix selectors/branch linkage
                                               |
                                               +-- Yes -> Did provider version verify it?
                                                              |
                                                              +-- No -> fix implementation/state
                                                              |
                                                              +-- Yes -> Did Broker receive result under exact version?
                                                                             |
                                                                             +-- No -> fix publication
                                                                             |
                                                                             +-- Yes -> run can-i-deploy per environment
```

Do not edit Pact matchers just because the Broker chose the wrong branch. Do not alter the provider API just because provider verification used the wrong database fixture. Separating **test**, **selection**, **publication**, and **compatibility** errors helps teams fix the true root cause.

## 19. Merge/deploy decision exercises

### Scenario A — a new Pact causes pending verification FAIL

```text
checkout feature Pact c8f42a1: availability.inStock required
catalog main p70: returns no availability
provider main CI status: green due to pending handling
actual Pact verification: FAIL
```

Question: can checkout deploy to production running `p70`?

**It should not**, because there is no evidence the running provider satisfies the new requirement. You need a compatible provider, a valid consumer fallback, or a properly tested rollout/flag plan. Pending only reduces noise on provider `main` CI during development.

### Scenario B — two feature branches PASSED, `main` not rebuilt yet

```text
checkout feature c8f42a1 -> catalog feature p77ab33: PASS
checkout main after merge: not built yet
catalog main after merge: not built yet
```

Question: can `main` CI be skipped and feature artifacts deployed directly?

**Not by default.** If the process deploys the exact tested feature artifacts, appropriate release gates/environments are still needed; if deploying new builds from `main`, you must verify those **exact new `main` builds**. Merging can alter source code, dependencies, and Pact content.

### Scenario C — new provider compatible with old and new consumers

```text
catalog candidate p80:
  checkout production c70: PASS
  checkout candidate c81: PASS
  shipping production s34: PASS
```

If `can-i-deploy catalog@p80` for production PASSES and other checks pass, the team can deploy the provider first. After recording deployment `p80`, checkout candidate `c81` can run `can-i-deploy` against the newly active provider version.

### Scenario D — two repositories with non-matching branch names

```text
checkout branch: feature/show-stock
catalog branch: feature/availability-api
provider matchingBranch selector: enabled
actual selected Pact: checkout main Pact
```

Configure an explicit consumer branch or proper branch-linking mechanism, then confirm the feature Pact is selected. **Never** rename `checkout-service` to include the branch name just to force the selector to match.

### Scenario E — feature branch removes an old endpoint

```text
catalog feature: removes GET /products/{sku}
checkout feature: uses replacement endpoint
checkout production: still calls GET /products/{sku}
```

If the new provider only verifies the checkout feature Pact, it may look PASSING yet break production consumers. Provider releases must protect deployed consumer Pacts too. Keep the old endpoint during transition or version the API; never let matching branch completely replace deployed-consumer selection.

## 20. Checklist for operating feature branches with Pact

- [ ] Every consumer/provider has a stable participant name across all branches.
- [ ] Git branches and Pact Broker branches are consistently linked to application versions.
- [ ] Every commit/build changing Pact content produces a new immutable consumer/provider version.
- [ ] Consumer branch runs Pact mock tests with real client and generates accurate Pact JSON.
- [ ] Pact output contains no stale files, duplicate/missing interactions, or sensitive data.
- [ ] Trusted CI publishes Pacts with accurate consumer SHA and branch; secrets never leak into logs.
- [ ] Provider CI clearly defines selectors for main/deployed consumers and in-development Pacts.
- [ ] If using matching branch, both repositories share a naming convention or clear fallback.
- [ ] If using explicit selectors, confirm the consumer branch published under the right participant.
- [ ] If using WIP, know which extra Pacts are selected and why.
- [ ] If using pending, distinguish **verification FAIL** from **unblocked CI build**.
- [ ] Provider has isolated state handlers/fixtures corresponding to new feature Pacts.
- [ ] Provider verification runs against a real build, not just reading JSON or returning mocks.
- [ ] Verify counts of executed Pacts/interactions; never treat `0 tests` as PASS.
- [ ] Provider results are published under the exact immutable provider version and branch.
- [ ] Inspect results in the Broker, not just `BUILD SUCCESS` in terminal output.
- [ ] Deployed consumer versions remain protected while the provider develops new features.
- [ ] Before merge/deploy, clarify candidate versions, target environment, and migration strategy.
- [ ] Post-merge, `main` CI builds/tests/publishes Pacts or verifications for the **new `main` build**.
- [ ] `can-i-deploy` uses accurate participant/version/environment with reliable deployment data.
- [ ] After successful deployment, record deployment so the Broker does not rely on stale data.
- [ ] If using Spring Cloud Contract, manage stub/version workflows separately without assuming Pact branch semantics.

## Conclusion

**Feature branch development** with Pact is more than appending a Git branch name to a publish command. It is how two Java/Spring teams exchange new API expectations **before merging**, store Pacts and verifications under **immutable application versions**, select contracts covering both active development branches and live consumers, and check **deployability per environment**.

Matching-branch selectors connect development streams when two repos share consistent naming conventions; WIP and pending deliver early feedback without turning every experimental Pact into a provider `main` regression. Still, **a Pact verifier FAIL remains a compatibility FAIL**, even when pending does not block CI. Only when final provider/consumer builds are tested, results are published under accurate versions, `can-i-deploy` holds sufficient evidence, and deployments are recorded can a new feature release safely under control rather than relying on a single green job.
