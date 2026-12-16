# Selecting contracts on the main branch

In contract testing with Pact, the provider not only needs to know **which Pact files exist**, but must also choose **which Pacts deserve to be verified at the current point in time**. Suppose `catalog-service` serves `order-service`, `search-service`, and `recommendation-service`. Each consumer has multiple versions under development on different branches. If the provider verifies every Pact from every experimental branch, the pipeline can become noisy with unagreed requirements. If it only fetches an old Pact file, the pipeline may stay green while missing new requirements on the main branch.

A common choice is **selecting Pacts from the latest version on each consumer's main branch** (*main-branch consumer version selection*). The Pact Broker supports a selector expressing this intent, typically represented as `mainBranch: true`. That selection approach is especially useful for regularly scheduled or change-triggered provider CI: each provider build is checked against the contracts consumers have published from their primary development stream.

However, **selecting contracts on the main branch does not mean selecting every contract that must be supported upon deployment**. Consumers running in production may be an older version or released from another branch. Therefore, this lesson not only explains how to use the main-branch selector, but also clarifies the scope of evidence it provides, how it combines with other selectors, provider states, Pact Broker, and `can-i-deploy` in Java/Spring and CI/CD.

## 1. Why select Pacts rather than verifying arbitrarily?

In the consumer-driven contract testing model:

1. Consumer tests run the consumer's real HTTP client or message handler against a Pact mock/test harness.
2. Tests generate a Pact describing the requests/responses or messages the consumer needs.
3. Consumer CI publishes the Pact along with its version and branch to the Pact Broker.
4. Provider CI queries the Broker to retrieve the Pacts that need checking.
5. Provider verification runs against the real implementation, then publishes PASS/FAIL tied to the provider version.
6. The release pipeline uses the stored evidence to evaluate the version combinations to be deployed.

Step four is **contract selection**. If the wrong selection is made here, a verification result may be accurate for the downloaded Pacts yet **fail to represent the consumers that actually need support**.

```mermaid
flowchart LR
    C["Consumer versions across branches"] --> B[("Pact Broker")]
    B --> S{"Selector policy"}
    S --> M["Pacts from main branch"]
    S --> D["Pacts of deployed/released versions"]
    S --> F["Feature/WIP pacts if needed"]
    M --> V["Provider verification"]
    D --> V
    F --> V
    V --> R["Result tied to provider version"]
```

**The Pact Broker does not guess the organization's release intent.** An explicit selector policy determines which consumer versions provider CI will be asked to prove compatibility with.

## 2. Distinguishing application version, branch, and Pact content

The three concepts below are related but **not interchangeable**:

| Concept | Example | Interpretation |
|---|---|---|
| Consumer version | `a41d9e2` | A build/commit of `order-service` |
| Consumer branch | `main` or `feature/new-price` | Development stream the version belongs to |
| Pact content | `GET /api/products/KB-42` needs `priceMinor` | Contract content published by a consumer version |

A consumer version on the main branch is **not** named `main`. It must have an immutable version, such as a commit SHA or build ID. Conversely, a Pact with identical content can be published by multiple consumer versions; the Broker can associate the same content with those versions.

Example history of `order-service`:

| Consumer version | Branch | Pact with catalog | Notes |
|---|---|---|---|
| `o-101` | `main` | Requires `price` | Older build |
| `o-102` | `main` | Requires `priceMinor` | Latest on main |
| `o-103` | `feature/coupons` | Requires `promotionCode` | Not merged yet |
| `o-100` | `release/1.x` | Requires `price` | May still be deployed |

A main-branch selector targets `o-102`, and **does not automatically select `o-103`** just because it is the most recently published commit across the whole repository. Yet this selector also **does not retain `o-100`** merely because that build is still running in production.

### Do not confuse “latest Pact” with “latest consumer version”

A new consumer version might not change the Pact content. For instance, `o-104` modifies UI styling, while its Pact with catalog remains identical to `o-102`. The main-branch selector still links to the latest consumer version known by the Broker; verification can reuse matching evidence for the Pact content depending on how the Broker manages results. Nevertheless, version and branch metadata must still be published accurately.

## 3. “Main branch” is interpreted from the consumer side

This is the most common point of confusion:

- **Consumer's main branch:** the branch from which the consumer publishes Pacts, e.g., `order-service/main`.
- **Provider's branch:** the `catalog-service` code branch currently running verification, e.g., `catalog-service/feature/fix-price`.
- **Default branch on Git hosting:** the branch name in the Git repository. The Broker relies solely on published/configured information; it cannot assume every repository has a branch named `main`.

When provider CI uses the `mainBranch: true` selector, the goal is to select **Pacts from the main branch of the consumers relevant to the provider**, **not** to only fetch Pacts when the provider is running on its main branch.

Example:

```text
Provider under test:
  catalog-service@c-205
  provider branch: feature/rename-price

Consumer candidates in Broker:
  order-service@o-102      branch=main
  order-service@o-103      branch=feature/coupons
  search-service@s-055     branch=trunk
  recommendation@r-019    branch=main
```

If the Broker already knows `main` is order's main branch, `trunk` is search's main branch, and `main` is recommendation's main branch, a main-branch selector can select Pacts from **all three consumers**, even though their main branch names differ.

**Selector policies rely on Broker metadata, not guessing branch names.** Main-branch information must be configured or published according to the capabilities of the Broker in use.

## 4. How is the main-branch selector represented?

In the Pact Broker's consumer version selection mechanism, a typical selector is:

```json
{
  "consumerVersionSelectors": [
    {
      "mainBranch": true
    }
  ]
}
```

This is a **JSON selector model**, not a complete HTTP request: the endpoint, payload delivery, token, authentication, and outer wrapper fields depend on the client/API/version. The meaning of `mainBranch: true` is to request selecting consumer versions corresponding to **each consumer's main branch**.

In modern Pact Broker workflows, this selector typically targets the **latest version on each consumer's main branch** rather than every commit in the branch's entire history. To know the exact Pact set returned and version-selection rules, you must check the specific Broker version, client, and published consumer metadata.

### Main branch does not have to be named “main”

Suppose an organization has:

| Consumer | Consumer's main branch | Expected result |
|---|---|---|
| `order-service` | `main` | Latest Pact from `main` |
| `search-service` | `trunk` | Latest Pact from `trunk` |
| `legacy-invoicing` | `master` | Latest Pact from `master` |

A `mainBranch: true` selector states a **general intent** without forcing all repositories to use the exact same branch name string.

Conversely, an explicit selector:

```json
{
  "consumerVersionSelectors": [
    {
      "branch": "main"
    }
  ]
}
```

has a different meaning: it targets the **branch named `main`** according to the client selector API rules, so it may skip consumers using `trunk` or `master` as their main branch. Exact syntax and latest-version options must be checked against the specific Pact Broker/client version.

### Conditions for the main-branch selector to work

- The consumer has published a Pact with an immutable version.
- The association between consumer version and branch is recorded in the Broker.
- The Broker knows the pacticipant's main branch, via configuration or a publish flow supported by the deployment.
- The provider name in the Pact matches the provider being verified.
- Selector rules and authentication permit the provider to read the required Pacts.

If branch metadata or main-branch configuration is missing, the selector may fail to return the expected Pacts. **Never treat “no Pacts to verify” as success by default.**

## 5. Version selection diagram across three consumers

Suppose the Pact Broker knows:

```text
order-service (main=main):
  o-100   branch main      -> Pact: price
  o-102   branch main      -> Pact: priceMinor
  o-103   branch feat/pay  -> Pact: payMethod

search-service (main=trunk):
  s-050   branch trunk     -> Pact: sku, name
  s-055   branch trunk     -> Pact: sku, name, available

recommendation-service (main=main):
  r-019   branch main      -> Pact: sku, category
  r-020   branch feat/rank -> Pact: rankingScore
```

With selector `mainBranch: true` and provider `catalog-service`, the intended result is Pacts published by:

- `order-service@o-102`;
- `search-service@s-055`;
- `recommendation-service@r-019`.

`order-service@o-103` and `recommendation-service@r-020` are not selected because they are on feature branches, even if they were published after the main builds. Build `o-100` is not the latest version on main.

```mermaid
flowchart TD
    B[("Pact Broker")]
    S["selector: mainBranch=true"]
    O["order o-102 / main"]
    T["search s-055 / trunk"]
    R["recommendation r-019 / main"]
    X["unselected feature versions"]
    V["Verify catalog-service build c-205"]
    B --> S
    S --> O --> V
    S --> T --> V
    S --> R --> V
    B -.-> X
```

This is an **illustrative** scenario: the actual result set depends on published versions and Pact metadata, consumer–provider relationships, and selector support in the active environment.

## 6. Publishing Pacts with accurate branch metadata

Main-branch selection begins on the **consumer side**, not from an annotation in a provider test.

A consumer workflow using Pact JVM needs to:

1. Run contract tests using the consumer's real HTTP client or message handler.
2. Generate a Pact file with accurate consumer/provider names.
3. Determine the build's consumer version, such as commit SHA or immutable build ID.
4. Determine the build's source branch, such as `main`.
5. Publish the Pact with both version and branch to the Broker.
6. Ensure the Broker recognizes the pacticipant's main branch properly.

Example Pact Broker CLI command in the consumer CI step:

```bash
pact-broker publish ./build/pacts \
  --consumer-app-version o-102 \
  --branch main
```

The command assumes the CLI already has the Broker URL and authentication configured. `./build/pacts` is the Pact directory generated by consumer tests; `o-102` is an example version, not a literal string to copy into a real system.

**Publishing with `--branch main` alone does not necessarily mean the pacticipant's main branch is declared correctly in every Broker setup.** For deployments requiring a main-branch setting, configure it via the corresponding UI/API/CLI for your version. A consumer whose main branch is `trunk` must be recognized properly, rather than falsifying its metadata to `main` just to make the provider selector return data.

### Common error-prone case: publishing the same version from two different builds

If two different artifacts are both published under consumer version `latest`, the Broker loses the trusted link between Pact, code, and branch. The provider may verify Pact content that does not represent the consumer version about to be deployed.

Use a version traceable to a commit/build, and never automatically use the branch name as the version.

### What if a consumer has not published a Pact yet?

A provider selector cannot retrieve a contract that **has not been created or published yet**. A green provider verification does not prove compatibility with a consumer that has no Pact. Teams need a mechanism to onboard consumer contracts and a policy to detect required consumers that are missing.

## 7. Configuring Pact JVM provider JUnit Jupiter to select the main branch

In Java/Spring, Pact JVM provider verification typically runs via JUnit Jupiter. The example below illustrates the relationship between the selector and the test class.

```java
import au.com.dius.pact.provider.junit5.HttpTestTarget;
import au.com.dius.pact.provider.junit5.PactVerificationContext;
import au.com.dius.pact.provider.junit5.PactVerificationInvocationContextProvider;
import au.com.dius.pact.provider.junitsupport.Provider;
import au.com.dius.pact.provider.junitsupport.State;
import au.com.dius.pact.provider.junitsupport.loader.PactBroker;
import au.com.dius.pact.provider.junitsupport.loader.VersionSelector;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.TestTemplate;
import org.junit.jupiter.api.extension.ExtendWith;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;

@Provider("catalog-service")
@PactBroker(
    consumerVersionSelectors = {
        @VersionSelector(mainBranch = "true")
    }
)
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class CatalogProviderPactTest {

    @LocalServerPort
    int port;

    @BeforeEach
    void configureTarget(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verifyPact(PactVerificationContext context) {
        context.verifyInteraction();
    }

    @State("product KB-42 exists")
    void productExists() {
        // Create product fixture in an isolated test database.
    }
}
```

This configuration **illustrates how to express a selector in Pact JVM JUnit 5**: exact package names, annotation attributes, value types, minimum version supporting `mainBranch`, and how Broker URL is provided must be checked against the project's Pact JVM version. A complete project requires the Pact provider JUnit 5 dependency, Spring Boot Test, JUnit Platform, Broker connectivity, and real provider state/fixture implementations.

Points to recognize:

- `@Provider("catalog-service")` identifies the provider to verify; it does not specify a branch.
- `@PactBroker` indicates that Pacts are loaded from the Broker rather than a local folder.
- `consumerVersionSelectors` determines the selected set of **consumer** versions.
- `@VersionSelector(mainBranch = "true")` expresses the intent to select the consumer's main branch.
- `@SpringBootTest(RANDOM_PORT)` and `HttpTestTarget` invoke the real HTTP provider.
- `@State` prepares data for the interaction; if state is wrong, verification can fail even when the selector is accurate.
- `context.verifyInteraction()` is what actually executes the interaction check; omitting this call produces no compatibility evidence.

**Three sources of error must be distinguished:** wrong Pact set selected, wrong fixture state, and wrong provider behavior. Never alter matchers/contracts to hide environment configuration errors.

## 8. Differences between annotation selectors and JVM configuration

Depending on the Pact JVM version, selectors can be provided via annotations, verifier configuration/API, or build environment. Supported capabilities are not necessarily uniform across JUnit 4, JUnit Jupiter, Gradle plugins, Pact CLI, or other languages.

Regardless of configuration style, preserve the **logical model**:

```json
{
  "provider": "catalog-service",
  "consumerVersionSelectors": [
    { "mainBranch": true }
  ]
}
```

This object **illustrates the policy**, not a complete REST endpoint. Before implementing, verify that the active client and Broker support the `mainBranch` selector and check its exact semantics.

Do not assume all Pact JVM versions interpret annotations identically, or that a property documented in another language is automatically supported in JVM.

### Provider name and provider branch do not replace consumer selectors

A configuration like:

```text
providerName = catalog-service
providerVersion = c-205
providerBranch = main
```

serves to identify the **provider build** under test. It does not replace `consumerVersionSelectors`. When a developer says “the provider is building on main so it is definitely verifying Pacts on main,” that is an **unfounded conclusion** if consumer selectors have not been configured properly.

## 9. Building verification tests with stable provider states

Each Pact interaction from consumers requires the provider to prepare appropriate preconditions. For example, `order-service` requests:

```http
GET /api/products/KB-42 HTTP/1.1
Accept: application/json
```

Provider state:

```text
product KB-42 exists
```

The expected Pact response might include:

```json
{
  "sku": "KB-42",
  "priceMinor": 129000,
  "currency": "VND"
}
```

In the provider test:

```java
@Autowired
ProductFixture fixture;

@State("product KB-42 exists")
void productExists() {
    fixture.resetOwnedTestData();
    fixture.saveProduct("KB-42", 129000L, "VND");
}
```

`ProductFixture`'s types and methods are project-defined fixtures. It must use an isolated test DB/schema and never delete production data or another job's data.

**The main-branch selector does not prepare provider state automatically.** If a Pact from the main branch introduces a new state `product KB-42 is unavailable`, the provider must support setting up this condition or the test will fail with a missing state handler error. If a consumer publishes a new expectation that the provider does not yet satisfy, that may be normal contract evolution rather than a reason to remove the selector.

Ensure interactions can run independently, without leftover data from prior interactions and without depending on test execution order. With Spring Boot RANDOM_PORT, HTTP requests typically run on a different thread than JUnit, so fixtures must commit data before the request is replayed.

## 10. Why not simply select all latest Pacts regardless of branch?

Imagine a consumer is experimenting with a major change:

```text
order-service:
  main@o-102
    GET /api/products -> priceMinor

  feature/discount@o-109
    GET /api/products -> priceMinor, discountRule
```

If provider CI pulls the “most recently published Pact” without considering branch, it may select Pact `o-109` even though the consumer has neither merged nor decided to release this feature. A stable provider build ends up blocked by an unofficial experimental requirement.

The main-branch selector establishes a **baseline** for contracts from the consumer's main integration stream.

However, this does not mean ignoring every feature Pact:

- Consumer feature CI may need early verification by the provider to shorten feedback loops.
- A provider branch can actively verify Pacts from a related consumer branch.
- WIP Pacts can surface contracts under development without unnecessarily blocking the stable provider pipeline.
- Before deploying, the selection policy must consider **versions actually running** in the target environment.

Therefore, multiple verification groups can serve different purposes: **baseline on main**, **early development on feature**, and **compatibility with deployed/released versions**.

## 11. Main branch does not represent production

This is the most important limitation in this lesson.

Suppose the history is:

```text
order-service:
  o-101  branch=release/1.x  deployed=production
  o-102  branch=main         not deployed
  o-103  branch=feature/v2   not deployed

catalog-service:
  c-201  deployed=production
  c-202  candidate for deployment
```

The latest Pact on order's main branch is `o-102`. Yet **production is running `o-101`**, which may rely on different fields.

If catalog `c-202` PASSES `o-102`'s Pact yet FAILS `o-101`'s Pact, a provider build verified **only against main** still risks breaking production.

```mermaid
flowchart TD
    P["catalog-service c-202"]
    M["Pact order o-102 / main"]
    D["Pact order o-101 / production"]
    V1["PASS against main"]
    V2["FAIL against deployed consumer"]
    G{"Deploy c-202 to production?"}
    P --> M --> V1 --> G
    P --> D --> V2 --> G
    G -->|"Insufficient compatibility"| X["Block and fix breaking change"]
```

**Practical takeaway:** the main-branch selector is part of the **provider feedback loop**, not standalone proof of **release compatibility**.

## 12. Combining main branch with the deployedOrReleased selector

A commonly useful strategy for provider CI is to retrieve **the latest contract on the main branch** *and* **contracts of deployed or released consumer versions**.

At the logical selector level:

```json
{
  "consumerVersionSelectors": [
    { "mainBranch": true },
    { "deployedOrReleased": true }
  ]
}
```

Selectors in the list are generally evaluated as the **union of consumer versions** matching at least one condition, rather than requiring a single version to be both main and deployed. When multiple selectors resolve to the same Pact, the Broker/verifier handles related versions/content per tool version; inspect the actual interaction list instead of guessing test counts by simple addition.

Example:

| Consumer version | Main latest? | Deployed/released? | Considered when both are used? |
|---|---|---|---|
| `o-102` | Yes | No | Yes |
| `o-101` | No | Yes | Yes |
| `o-103` | No | No | Not yet, unless another policy applies |

The benefit is that the provider learns both **new needs in the main development stream** and **needs still actively in use in production**.

### Pact JVM annotation illustration

An illustrative JUnit provider configuration when supported by the Pact JVM version:

```java
@PactBroker(
    consumerVersionSelectors = {
        @VersionSelector(mainBranch = "true"),
        @VersionSelector(deployedOrReleased = "true")
    }
)
```

Verify exact annotation syntax, version, and installed Broker options. For products using deployment environments, ensure deployment records are accurately recorded; otherwise, `deployedOrReleased` cannot fully represent running consumer versions.

### When is selecting only mainBranch appropriate?

- A dedicated provider job providing early feedback against consumer main branches.
- A separate branch verification job, not a release gate.
- An environment where the organization already checks deployed versions in another pipeline.

Even when internal policy only requires main branch for a specific job, **never claim that the job proves deployment safety across all consumer versions**.

## 13. Selection on main vs. feature branch requires different strategies

Provider CI typically has at least two types of builds:

**Provider build on main branch:**

- Verify Pacts belonging to consumers' main branches.
- Verify deployed/released Pacts if required by policy.
- Publish verification results with an immutable provider version.
- Use the Broker to track changes in the main integration stream.

**Provider build on feature branch:**

- Can run alongside the baseline to detect regressions.
- Can additionally select Pacts from a related consumer feature branch if coordinated rollout is needed.
- Should not automatically treat Pacts from arbitrary feature branches as release requirements.
- Should separate provider version/branch metadata to avoid confusion with main builds.

For example, `order-service` and `catalog-service` jointly developing the `priceMinor` change:

```text
order-service feature/new-price:
  New pact needs priceMinor

catalog-service feature/new-price:
  New implementation returns priceMinor
```

A collaborative workflow can have the provider branch verify Pacts from the consumer feature branch of the same name (or via explicit mapping). This helps catch bugs early **before merging**. However, a plain main-branch selector will not pick up that feature Pact yet, so cross-branch testing must be explicitly configured.

Matching branch names do not automatically guarantee both repositories are at the same stage or share the same intent. Coordination conventions and purposeful selector configuration are required.

## 14. Pending Pacts and WIP Pacts: do not misinterpret results

When a consumer publishes a new Pact on main before the provider has implemented support, a provider verification FAIL is an expected possibility in a consumer-driven workflow.

The Pact Broker provides mechanisms such as **pending Pacts** and **work-in-progress (WIP) Pacts** to support this evolution path.

**Pending Pacts** determine whether a verification failure for a new Pact must immediately fail the provider pipeline, depending on policy/verification history supported by the Broker.

**WIP Pacts** bring certain new Pacts from monitored branches into the verification set outside primary selectors, according to configured rules.

Neither mechanism **turns a mismatch into a PASS**. A mismatched Pact is still unsatisfied by the provider, even though the provider build may be allowed to continue under the pending policy.

Example:

| Scenario | Provider pipeline | Actual verification result |
|---|---|---|
| Existing main Pact already supported | Green | PASS |
| New main Pact not yet supported, properly pending | May be green | FAIL for the new Pact |
| New Pact supported and verified by provider | Green | PASS |
| No Pacts loaded due to wrong selector | May be green if guardrails are missing | **No evidence** |

Never substitute pipeline green status for `can-i-deploy`. The release gate must evaluate the exact application version and target environment.

Pending configuration fields, WIP options, and provider branch handling depend on the Pact JVM/Broker version. Lock them down alongside the tool version and document the CI policy clearly.

## 15. Configuring Broker and publishing in Gradle

Selecting Pacts is only **part** of provider verification. For the Broker to use results later, provider CI must also publish results attached to the right **provider version**.

With common Pact JVM provider 4.x versions, typical system properties include:

```properties
pactbroker.url=https://broker.example.internal
pactbroker.auth.token=<CI-provided-token>
pact.provider.version=c-205
pact.verifier.publishResults=true
```

The values above are illustrative only; tokens must never be committed to the repository. Property names and authentication mechanisms must be verified against the active Pact JVM version.

One way to pass CI variables into the JVM running JUnit provider tests using Gradle Groovy DSL:

```groovy
tasks.named('test', Test) {
    useJUnitPlatform()

    def brokerUrl = System.getenv('PACT_BROKER_URL')
    def brokerToken = System.getenv('PACT_BROKER_TOKEN')
    def providerVersion = System.getenv('PROVIDER_VERSION')
    def isCi = System.getenv('CI') == 'true'

    if (brokerUrl) {
        systemProperty 'pactbroker.url', brokerUrl
    }
    if (brokerToken) {
        systemProperty 'pactbroker.auth.token', brokerToken
    }
    if (providerVersion) {
        systemProperty 'pact.provider.version', providerVersion
    }

    def publish = isCi && brokerUrl && brokerToken && providerVersion
    systemProperty 'pact.verifier.publishResults', publish.toString()
}
```

This is an illustrative snippet. A real pipeline should **fail fast** if running provider release verification without required Broker credentials or provider version, rather than silently skipping publishing.

Provider version is not branch:

```text
PROVIDER_VERSION=c-205
PROVIDER_BRANCH=main
```

The version must map to the tested build/artifact. Branch is separate metadata that can be supplied to the verifier or Broker as supported by the corresponding tool/version. Never use `main` or `latest` as the version for every build.

### Why configure systemProperty on the Test task?

Gradle may execute tests in a different JVM worker than the launcher JVM. Passing `-D...` to the Gradle command does not always guarantee the Pact verifier receives those properties as intended. `systemProperty` on the `Test` task explicitly declares information passed to the JVM running JUnit.

### Separating consumer and provider credentials

Consumer CI needs to publish Pacts. Provider CI needs to read Pacts and publish verification results. Release CI needs to query compatibility and record deployments. These are distinct actions; enforce permissions and secret management according to actual Broker/infrastructure capabilities, rather than sharing a single admin token across all jobs.

## 16. Observing which Pacts were actually selected

Do not validate a selector configuration merely by seeing `mainBranch = "true"` in code. Confirm **which Pacts the Broker returned and which interactions the verifier executed**.

A useful observation table after each provider build:

| Information | Example | Why is it needed? |
|---|---|---|
| Provider version | `c-205` | Know which build was verified |
| Selector policy | `mainBranch + deployedOrReleased` | Explain why Pacts were selected |
| Consumer | `order-service` | Know the dependent party |
| Consumer version | `o-102` | Know the relevant consumer build |
| Branch | `main` | Know the development source |
| Pact content | Contains `priceMinor` | Know the concrete expectation |
| Number of interactions | 4 | Detect cases where no tests ran |
| Verification result | PASS/FAIL | Know whether compatible or mismatched |
| Result published? | Yes/no | Know whether Broker received the evidence |

If selecting the main branch of three consumers yet only getting Pacts from one consumer, check whether the remaining consumers published Pacts, have main branch metadata, and declared the right provider name.

**Zero interactions verified** must be distinguished from “all interactions PASSED.” A test task exiting with code 0 does not prove the intended Pact set was run.

### Observe to debug, not to edit Pacts to match code

If a new Pact on main requires the `priceMinor` field, yet the provider only returns `price`, this may be a genuine breaking change. Fix provider behavior or coordinate consumer changes; never edit Pact JSON inside the provider repository just to make tests green.

## 17. When selectors return duplicate Pact content

A new consumer version on main may publish the exact same Pact content as an older deployed version. When using `mainBranch` and `deployedOrReleased`, both selectors can point to the same Pact content.

This **does not mean two contracts have different behavior**. The Broker can deduplicate by content and version relationships, and the provider verifier applies results accordingly.

What must be ensured is:

- Knowing which Pact content was tested.
- Knowing which consumer versions use that Pact content.
- Knowing which provider version PASSED/FAILED.
- Not assuming “two selectors” must double the test count.
- Not dropping a deployed version merely because its content happens to match main; the Broker needs accurate version/deployment metadata for the release gate.

If a new consumer version does not change the Pact, there is no need to invent a new field or fake Pact file to “mark the version.” Simply publish that consumer build's actual Pact.

## 18. API upgrade scenario using the expand-first strategy

Suppose:

- `order-service@o-101` is in production and needs `price`.
- New `order-service@o-102` on main needs `priceMinor`.
- `catalog-service@c-201` in production only returns `price`.
- `catalog-service@c-202` is planned to support both fields.

Provider verification can receive:

```json
{
  "sku": "KB-42",
  "price": 129000,
  "priceMinor": 129000,
  "currency": "VND"
}
```

If the old consumer reads `price` and the new consumer reads `priceMinor`, provider `c-202` can satisfy both when the corresponding Pacts allow extra fields and matching rules are satisfied.

An illustrative matrix:

| Provider version | Pact `order@o-101` (deployed) | Pact `order@o-102` (main) |
|---|---|---|
| `c-201` | PASS | FAIL |
| `c-202` | PASS | PASS |

```mermaid
flowchart TD
    A["Provider c-201 has only price"]
    B["Provider c-202 has price and priceMinor"]
    C["Pact o-101: price"]
    D["Pact o-102: priceMinor"]
    E["c-202: PASS both Pacts"]
    F["Deploy c-202 first"]
    G["Then deploy order o-102"]
    A -->|"Fails with"| D
    B --> E
    C --> E
    D --> E
    E --> F --> G
```

The `mainBranch + deployedOrReleased` policy lets the provider see both new requirements **and** requirements currently in use. Once `c-202` is verified against the required Pacts, the release pipeline uses `can-i-deploy` to evaluate the actual version combination being deployed.

This is the **expand-and-migrate** approach: add the compatible field first, migrate consumers later; only remove the old field when no consumer still needs it per support policy and deployment data.

## 19. can-i-deploy does not replace contract selection, and vice versa

**Contract selection** answers: “Which Pacts will provider verification check in this build?”

**`can-i-deploy`** answers: “Given existing Pacts, verification results, and deployment records, does this application version have sufficient compatibility evidence to deploy to the specified environment?”

Example Pact Broker CLI command:

```bash
pact-broker can-i-deploy \
  --pacticipant catalog-service \
  --version c-202 \
  --to-environment production
```

The illustrative command assumes the Broker supports environments and CI has URL/token configured. The provider version must match the build intended for deployment, never defaulting to `latest`.

After successful deployment:

```bash
pact-broker record-deployment \
  --pacticipant catalog-service \
  --version c-202 \
  --environment production
```

Recording the deployment lets the Broker know which provider version is actually running in production. When a consumer prepares to deploy, the consumer's `can-i-deploy` can use that data to evaluate against the right provider version.

**A provider passing main Pacts may still fail `can-i-deploy` to production** if the provider has not passed the Pact of a deployed consumer. Conversely, a version may be compatible enough with current production while the provider is still spotting new Pacts on main that are not yet satisfied; this must be handled per release policy and support roadmap.

## 20. Selecting Pacts for message contracts also relies on consumer/provider roles

With HTTP, `order-service` sends requests to `catalog-service`, so order is the Pact consumer and catalog is the Pact provider.

With the `OrderPlaced` event:

- `order-service` is the **message producer**, and typically the **Pact provider** because it creates the message.
- `inventory-service` is the **message consumer**, and the **Pact consumer** because it handles the event.

If `order-service` needs to verify `OrderPlaced` as described by inventory-service, the main-branch selector will select the Pact based on **inventory-service's main branch**, not order-service's main branch.

```mermaid
flowchart LR
    I["inventory-service main branch"] -->|"Publish Pact: OrderPlaced"| B[("Pact Broker")]
    O["order-service producer CI"] -->|"Select mainBranch"| B
    B -->|"Message Pact"| O
    O -->|"Verify produced message"| R["PASS / FAIL"]
```

The selector only determines the **source of expectations**, not how the provider produces the message. Provider verification for messages requires an appropriate message target/factory/serializer mechanism, rather than defaulting to `HttpTestTarget`.

Concerns such as Kafka topics, partition keys, delivery retries, and idempotency usually require additional integration tests. Selecting main-branch Pacts alone does not prove messaging transport works properly.

## 21. Distinguishing Pact and Spring Cloud Contract in contract selection

Spring Cloud Contract also supports Java/Spring contract testing, yet the workflow usually differs:

| Aspect | Pact + Pact Broker | Spring Cloud Contract |
|---|---|---|
| Source of expectations | Consumer publishes Pact | Contract DSL usually managed by provider |
| Contract selection | Pact Broker consumer version selectors by main/branch/deployment | Selecting contract files, artifact/stub versions per repository/build workflow |
| Provider verification | Pact JVM JUnit Jupiter/appropriate target | Generates provider tests from contract DSL |
| Consumer test | Pact mock server / message consumer test | Stub artifact / Stub Runner |
| Versioned compatibility data | Pact content + verification results + deployment records in Broker | Versioned contracts/stubs and CI evidence managed by organization |

You cannot directly apply Pact Broker's `mainBranch: true` to a Spring Cloud Contract stub repository and assume identical semantics. Stub or contract DSL version selection must be designed for the specific tooling.

If a project uses both, it must know **which contract source is the source of truth** for each boundary. A provider passing Spring Cloud Contract generated tests does not automatically create a PASS result in the Pact Broker for consumer Pacts.

## 22. Common pitfalls when selecting main-branch contracts

| Symptom | Possible cause | Diagnosis / remediation |
|---|---|---|
| No Pacts loaded from main | Branch not published or Broker unaware of main branch | Check consumer version/branch metadata and pacticipant configuration |
| Only one consumer's Pact retrieved | Other consumers didn't publish or provider name mismatch | Check pacticipant names and versions |
| Feature branch Pact appears unexpectedly | Additional selector (WIP/explicit branch) or misconfiguration | Inspect all selectors and pending/WIP policy |
| Provider pipeline green while production still has old consumer | Selected only main, omitted `deployedOrReleased` | Add deployed/released selection or appropriate release gate |
| Pact exists on `main` yet consumer using `trunk` isn't selected | `branch: main` selector used instead of `mainBranch` | Fix policy to follow consumer's actual main branch |
| Old Pact keeps getting verified | Consumer didn't publish new Pact or wrong branch/version metadata | Check consumer CI publishing from the right build |
| JUnit reports 0 tests / 0 interactions | Test discovery, Pact source/selector, or wrong provider name | Inspect JUnit report, Pact Broker selection, and logs |
| Provider state “not found” | New Pact introduces a state not yet implemented | Update provider state handler, isolated fixture |
| JUnit PASS yet Broker has no result | Publishing disabled, auth/token error, missing provider version | Check publishing and Broker readback |
| Pending Pact keeps pipeline green despite verification fail | Pending policy differs from matcher status | Check per-Pact results; do not equate green pipeline with all Pacts PASS |
| Release gate fails to recognize running version | Deployment records missing or recorded inaccurately | Record deployment after success |
| Consumer version recorded as `main` | Using branch as version, losing build identity | Use immutable version and separate branch metadata |

### Classify errors before changing code

Do not rush to modify the API when provider verification reports an error without first knowing **whether the failure occurred before or after Pact selection**:

1. **Selection error:** Missing Pact, wrong consumer/branch, or wrong selector.
2. **Setup error:** Incorrect provider state, database, auth, or test target.
3. **Matching error:** Actual response/message does not satisfy the expected Pact.
4. **Publication error:** Tests ran, yet results were not published under the right version.
5. **Release evidence error:** Results published, yet deployment/version records are missing for `can-i-deploy` to evaluate.

Each category requires a different fix. Changing a selector to dodge a real mismatch may turn CI green while leaving compatibility evidence incomplete.

## 23. A complete operational workflow

### Step A — Consumer publishes main-branch contract

Each consumer runs contract tests when merging to its main branch and publishes the Pact with:

- Exact consumer/provider names.
- Immutable consumer version.
- Accurate branch metadata.
- Pact body/matchers reflecting what consumer code actually uses.

### Step B — Broker recognizes main branches

Ensure the Broker identifies each consumer's main branch. If `search-service` uses `trunk`, do not force-publish it as `main` merely because the provider configuration uses `branch: main`.

### Step C — Provider selects main branch and supported set

In provider CI, use `mainBranch` as the baseline. When protecting deployed/released consumers, add the corresponding selector or ensure another job/release gate checks them.

### Step D — Verify real implementation

Run Pact JVM provider verification via the appropriate HTTP or message target. Each interaction has its own state, isolated test data, and clear test report. Do not merely verify that the JUnit task “succeeded”; expected Pact interactions must actually execute.

### Step E — Publish verification result

Attach the result to the exact provider version/artifact. Distinguish PASS, FAIL, and UNKNOWN; if pending/WIP is enabled, do not confuse a green job with PASS status for every Pact.

### Step F — Can-i-deploy before deployment

The release pipeline queries the Broker for the right pacticipant, version, and environment. When evidence is missing, act per release policy instead of assuming compatibility.

### Step G — Record deployment

Once the exact artifact has deployed successfully, record the running version in the Broker; on rollback, update environment information per appropriate procedure.

```mermaid
sequenceDiagram
    participant C as Consumer CI
    participant B as Pact Broker
    participant P as Provider CI
    participant R as Release CI
    C->>B: Publish Pact + consumer version + branch
    P->>B: Select consumer mainBranch (+ deployed/released)
    B-->>P: Pacts of selected consumer versions
    P->>P: Setup states, verify provider implementation
    P->>B: Publish PASS/FAIL + provider version
    R->>B: can-i-deploy(version, environment)
    B-->>R: Compatibility evidence/result
    R->>R: Deploy when policy allows
    R->>B: Record successful deployment
```

## 24. Checklist before introducing selectors into CI/CD

- [ ] Consumer tests genuinely generate Pacts from API/message consumption code.
- [ ] Consumer CI publishes Pacts with immutable version and accurate branch metadata.
- [ ] Each pacticipant's main branch is defined in the Broker per policy.
- [ ] Provider name in Pacts matches `@Provider` in tests.
- [ ] `mainBranch` selector is supported by the active Pact JVM/Broker.
- [ ] `mainBranch: true` is not confused with `branch: "main"` when consumers use different main branch names.
- [ ] Selected consumer branch is not confused with the provider branch running the test.
- [ ] Policy considers deployed/released consumer versions.
- [ ] If adding WIP/feature selectors, their pipeline impact is clearly explained.
- [ ] Each interaction has stable, order-independent provider state.
- [ ] Provider verification runs against the real implementation, not an unrepresentative fake mock.
- [ ] JUnit/verifier report confirms required Pacts/interactions actually ran.
- [ ] Results are published under the build's exact provider version.
- [ ] Pipeline distinguishes real mismatches, pending mismatches, and missing evidence.
- [ ] `can-i-deploy` evaluates the exact version and target environment prior to deployment.
- [ ] Deployments are recorded after successful rollout.
- [ ] Broker tokens/credentials are supplied via CI secret store with appropriate permissions.

## 25. Scenario exercises

### Scenario A — Consumer main branch named `trunk`

`search-service` uses `trunk` as its main branch. Provider CI configures selector `branch: "main"` and fails to load search's Pact.

**Question:** Can we change every version of search to branch `main` as a quick fix?

**Analysis:** Do not record false metadata. Configure search's main branch in the Broker properly as `trunk` and use `mainBranch: true` if supported by tooling, or explicitly select that consumer's intended branch.

### Scenario B — Main Pact PASS, production version overlooked

`order@o-101` is in production reading `price`. New `order@o-102` on main reads only `priceMinor`. Provider `catalog@c-202` returns only `priceMinor`; main Pact verification PASSES.

**Question:** Can catalog c-202 be deployed safely?

**Analysis:** Insufficient evidence. Consumer `o-101` in production could break. Must verify Pacts of deployed/released consumer versions, or use a record-based release gate and resolve compatibility gaps prior to deployment.

### Scenario C — Feature Pact published after main Pact

`order@o-103` on a feature branch additionally requires `promotionCode`. Provider uses `mainBranch: true` and verifies only `o-102`'s Pact from main.

**Question:** Did the Broker choose wrongly because Pact o-103 is newer?

**Analysis:** No. Main-branch selection is based on **branch**, not solely publication timestamp. To have the provider test feature Pact o-103 early, add a feature selector/verification workflow or WIP per policy, rather than assuming every latest Pact belongs to main.

### Scenario D — Consumer merged, yet Pact not updated

Order code on main changed how a field is read, yet consumer CI skipped the Pact publish job. The provider selector still fetches the old Pact.

**Question:** Why is a green provider test insufficient?

**Analysis:** The Broker does not have the new requirement yet. Fix the consumer contract test/publish pipeline, ensure the Pact reflects the new code and accurate version/branch, then re-run provider verification against the updated Pact set.

### Scenario E — Provider pipeline green with 0 interactions

The provider JUnit task succeeds, yet the main-branch selector returns zero Pacts due to incorrect metadata.

**Question:** Should all consumers be marked compatible?

**Analysis:** No. Zero interactions means zero verification evidence for the contracts that needed checking. Inspect provider name, version/branch metadata, Broker config, and selected Pact count; add a guardrail to detect missing required contracts.

### Scenario F — Using the same branch name in both repositories

Both `order-service` and `catalog-service` have a `feature/new-price` branch. A developer assumes configuring the provider branch alone will automatically select the matching consumer feature Pact.

**Question:** What is missing?

**Analysis:** A **consumer version selector** describing which consumer branch to select is missing. Provider branch metadata and consumer selection are two distinct settings, even when branch names match. Verify the actually selected relationships.

### Scenario G — Pending mismatch while release is being prepared

A new Pact on main requires `priceMinor`, which the provider does not support yet. Pending policy keeps the provider pipeline green; actual verification FAILS.

**Question:** May the new consumer version be deployed?

**Analysis:** Do not infer safety from the provider pipeline being green. Run `can-i-deploy` for the specific consumer version and environment; deploy only when appropriate evidence satisfies policy.

### Scenario H — A Pact selected from both main and deployed

`order@o-102` is the latest on main and is also deployed. Both selectors target the same version/Pact content.

**Question:** Must the verifier run every interaction twice?

**Analysis:** Do not assume so. The Broker/verifier can merge duplicate selections. What matters is that the Pact content is checked, results are tied to the right provider version, and the Broker holds accurate version/deployment metadata for the release gate.

## Conclusion

**Selecting contracts on the main branch** means asking the Pact Broker to provide Pacts belonging to consumer versions on each consumer's main development branch, rather than grabbing an arbitrary latest file or all contracts from feature branches. The `mainBranch: true` selector captures that intent and keeps provider CI checking the baseline published by consumers.

Yet **main branch does not mean production**. A reliable pipeline must understand each consumer's main branch, publish accurate metadata, verify Pacts matching both new requirements and deployed/released consumer versions, publish results by provider version, and run `can-i-deploy` before deploying. Only with accurate contract selection does provider verification in Java/Spring produce meaningful evidence to catch breaking changes and protect independently deployed service versions.
