# Declaring the Main Branch for Each Pacticipant

A system using Pact Broker often has multiple Java/Spring repositories and multiple branch naming conventions: `OrderService` uses `main`, `InventoryService` still uses `master`, while `ShippingService` chooses `trunk`. If provider CI only selects "latest Pact on branch `main`" for every consumer, the latest contracts from `InventoryService` or `ShippingService` can be missed. Conversely, guessing a wrong branch name can cause a pipeline to verify zero interactions while still creating a false sense of safety.

**Pact Broker allows declaring a separate main branch for each pacticipant.** This main branch lets the Broker and consumer version selectors identify the primary development line of **that specific application**; it is not a global Git setting and does not replace publishing versions/branches or running provider verification.

This lesson explains how to declare, use, inspect, and maintain main branches in Pact Broker, with Pact JVM/JUnit Jupiter, Spring Boot, and CI/CD examples. The focus is avoiding conflating four information layers: **pacticipant name, pacticipant main branch, branch attached to an application version, and deployed environment**.

## 1. Pacticipant and main branch: configuration boundaries

A **Pacticipant** is the logical identity of an application participating in contract testing. For example:

- `OrderService`: consumer of the Inventory API, and potentially provider to the Billing API.
- `InventoryService`: provider of contracts published by `OrderService` or `ShippingService`.
- `ShippingService`: consumer of the Inventory API.

Each pacticipant maintains its own history of application versions, branches, Pact contents, and verification results in the Broker. The **Main branch** is the branch name that the owning team treats as that application's primary development line, such as `main`, `master`, or `trunk`.

Example of a valid policy:

| Pacticipant | Main branch declared in Broker | Illustrative reason |
|---|---|---|
| `OrderService` | `main` | Repository adopted the new default branch |
| `InventoryService` | `master` | Repository retains the legacy primary branch |
| `ShippingService` | `trunk` | Team practices trunk-based development |

There is no need—and usually **no reason**—to force every pacticipant onto the same branch name merely for Broker convenience. What matters is informing the Broker of the exact name each project actually uses.

### 1.1. Configuration is per application, not per consumer–provider pair

If `OrderService` both consumes the Inventory API and provides the Order API to `BillingService`, `OrderService` remains **one pacticipant** with its own main branch. Its main branch does not change based on whether `OrderService` acts as consumer or provider in a given interaction.

```mermaid
flowchart LR
    B[BillingService] -->|consumer of| O[OrderService]
    O -->|consumer of| I[InventoryService]
    S[ShippingService] -->|consumer of| I
```

If independent repositories are genuinely released as a single artifact/service, agree on one stable pacticipant name. If they build and deploy independently, they should be distinct pacticipants. Main branch is configured along **application boundaries with independent version lifecycles**, not per controller, topic, or API path.

## 2. Distinguishing four easily conflated concepts

| Concept | Example | Meaning |
|---|---|---|
| **Pacticipant** | `OrderService` | Which application? |
| **Pacticipant's main branch** | `main` | Which branch is considered that application's primary development branch? |
| **Branch of an application version** | `feature/reservation-expiry` | Which development branch was this specific version recorded under? |
| **Application version** | `6c91a2f...` | Which immutable commit/build? |
| **Pact content** | Interactions `OrderService` needs from `InventoryService` | What does this consumer version require the provider to satisfy? |
| **Environment** | `production` | Which version is actually deployed/released where? |

Main branch and a version's branch **are not the same**:

```text
Pacticipant: OrderService
Main branch: main

Version 7a... on branch main
Version 8b... on branch feature/reservation-expiry
Version 9c... on branch main
```

All versions still belong to `OrderService`. Only versions with the corresponding branch association belong to the selected branch. Setting `main` as the main branch does not turn every version of the app into a version on `main`.

### 2.1. Main branch is not an application version

Using `main` as an application version is an error:

```text
WRONG:
  consumer-app-version = main

BETTER:
  consumer-app-version = <immutable commit SHA or build ID>
  branch               = main
```

When commits on `main` advance, the version string `main` fails to identify which build ran the tests. Provider verification and `can-i-deploy` require evidence for exact application versions. Therefore, branch and version must be passed as **two separate attributes**.

### 2.2. Main branch is not the production environment

A version on `main` might never have been deployed. A version on a release branch might be running in production. Therefore:

- `mainBranch=true` specifies how to select versions in development history.
- `deployedOrReleased=true` targets versions recorded as deployed/released.
- `can-i-deploy --to-environment production` checks evidence relevant to the target environment.

These three concepts complement one another, but **do not replace each other**.

## 3. Why does the Broker need to know the main branch?

In consumer-driven workflows, providers typically want to verify against these Pacts:

1. Contracts required by the latest consumer on the **consumer's main branch**.
2. Contracts of deployed or released consumer versions that the provider must remain compatible with.
3. New contracts from a feature branch coordinated with the provider, if the team proactively checks early.
4. Relevant WIP pacts, per policy, to become aware of upcoming needs.

If applications use different branch names, a hardcoded `branch=main` selector for all consumers fails to express "each consumer's main branch."

For example, `InventoryService` verification wants to select:

```text
OrderService    latest from main
ShippingService latest from trunk
BillingService  latest from master
```

That expresses intent by **each pacticipant's main branch**, not picking the same `main` string for everyone.

Teams can use an equivalent consumer version selector:

```json
{
  "mainBranch": true
}
```

Under this selector interpretation, the Broker determines the main branch from **each consumer pacticipant's metadata**. This is why you must declare main branches accurately even if your provider repository always uses `main`.

**Do not equate them:** `mainBranch: true` and `branch: "main"` only produce the same result in certain cases; they are not synonymous across all pacticipants.

## 4. Does the Broker auto-sync main branch from Git?

Do not assume it does. Git hosting (GitHub, GitLab, Azure Repos, etc.) has a repository default branch concept. Pact Broker holds a **pacticipant** main branch concept.

Both systems may start with the same name, but that alignment is **configured by the project team**, not guaranteed by automatic Broker tracking of every Git default branch change.

Example:

```text
Git repository InventoryService:
  default branch = trunk

Pact Broker:
  pacticipant InventoryService
  main branch = master    <-- stale metadata
```

When a provider selector asks for "latest from main branch," it may look up the stale `master` instead of the active `trunk`. This can cause verification to miss new contracts or yield unrepresentative results.

**Operational principle:** when changing a default branch in Git, check and update the corresponding pacticipant's main branch in the Broker, along with relevant publish/verify pipelines. Never rename a Git branch and assume the contract workflow migrates automatically.

## 5. Preparation before declaring

Before updating the Broker, document in your team's operational guide:

| Information | Question to answer |
|---|---|
| Pacticipant name | Is the app name consistent across `@Pact`, `@Provider`, and Broker? |
| Actual main branch | Does the repo currently develop primarily on `main`, `master`, or `trunk`? |
| Version identity | Using immutable Git commit SHA, build ID, or release ID? |
| CI publish branch | Does the pipeline pass each build's real branch when publishing Pacts? |
| Provider version branch | When publishing verification results, is the provider branch recorded accurately? |
| Contract selectors | Will the provider fetch latest consumer main branch, deployed/released, matching branch, or others? |
| Broker permissions | Which CI identity is allowed to create/update pacticipant metadata? |
| Deployment recording | Which pipeline records versions actually deployed or released? |

If pacticipant names are not aligned first, you might update the main branch on `InventoryService` while the app actually publishes as `inventory-service`, leaving two disconnected histories.

### 5.1. Do not rename the pacticipant to fix a wrong branch

A flawed workaround:

```text
InventoryService (mainBranch=master)
     |
Rename to InventoryServiceMain
     |
Hope Broker uses the new branch main
```

This can create **another pacticipant**, splitting Pact and verification result histories. Keep the application identity intact and update its `mainBranch` property directly. Renaming a pacticipant should only happen through an explicitly approved identity migration process.

## 6. Declaring the main branch with Pact Broker CLI

With a Pact Broker CLI supporting `create-or-update-pacticipant`, teams can create or update pacticipant metadata and specify its main branch.

Example for three independent applications:

```bash
pact-broker create-or-update-pacticipant \
  --name "OrderService" \
  --main-branch "main"

pact-broker create-or-update-pacticipant \
  --name "InventoryService" \
  --main-branch "master"

pact-broker create-or-update-pacticipant \
  --name "ShippingService" \
  --main-branch "trunk"
```

These are **illustrative commands** for your team's admin tooling; they were not executed in this lesson. Verify exact flags/CLI version, auth, permissions, and Broker access against your actual installation. The same can be done via Broker UI/API administration if your organization supports it.

The commands above do NOT mean:

- They create a new Git branch.
- They switch code between branches.
- They automatically generate consumer Pact JSON.
- They create a new application version.
- They automatically run provider verification.
- They record a deployment to production.

They update the **pacticipant's main branch configuration on the Broker**, providing the basis for relevant selectors.

### 6.1. Connection endpoints and credentials

A preferred CI configuration:

```text
PACT_BROKER_BASE_URL = https://pact-broker.example.test
PACT_BROKER_TOKEN    = obtained from CI secret store
```

Never store real tokens in repositories, Pact artifacts, command history, or on-screen examples. Teams can use environment variables or config parameters suited to their chosen CLI. The identity running `create-or-update-pacticipant` needs permission to manage pacticipant metadata, whereas regular consumer CI **does not need** full Broker admin rights.

Separate roles:

- **Bootstrap/admin pipeline:** declares pacticipant identities and main branches.
- **Consumer CI:** runs consumer contract tests, publishes Pacts with version/branch.
- **Provider CI:** reads Pacts, runs verification, and publishes results.
- **Deploy CI:** evaluates `can-i-deploy` and records deployments/releases.

Separating permissions prevents one application's pipeline from accidentally altering another application's main branch.

## 7. Declaration alone is not enough: attach the branch when publishing Pacts

Suppose the Broker already has:

```text
OrderService:
  main branch = main
```

Yet consumer CI publishes a Pact with only a version:

```bash
pact-broker publish build/pacts \
  --consumer-app-version "6c91a2f" 
```

If the workflow fails to supply or determine the consumer version's branch, branch-based selectors may **fail to locate** the version as expected. Setting `mainBranch=main` on the pacticipant does not automatically mark an unbranched version as belonging to `main`.

Example publishing complete metadata:

```bash
pact-broker publish build/pacts \
  --consumer-app-version "6c91a2f" \
  --branch "main"
```

This example assumes `build/pacts` contains Pacts generated from **exact commit `6c91a2f`**; Broker URL/token are configured separately. With Maven, output might be `target/pacts`; with a Gradle plugin, teams can also use a dedicated publish task. What matters is **immutable version and accurate branch tied to the same build**.

### 7.1. Publishing a feature branch

`OrderService` has an experimental build on `feature/reservation-expiry`:

```bash
pact-broker publish build/pacts \
  --consumer-app-version "a27f3d1" \
  --branch "feature/reservation-expiry"
```

After this command:

- Application version `a27f3d1` belongs to `OrderService` and the corresponding branch.
- `OrderService`'s main branch **remains `main`**.
- The feature branch's Pact content may be new and require provider verification under a feature-branch workflow.
- The `mainBranch=true` selector does not automatically pick every feature branch with a newer Pact.

To test feature contracts, provider CI can use a matching-branch selector or select an explicit branch per workflow. Never switch the entire pacticipant's main branch to `feature/reservation-expiry` just to run an experiment.

### 7.2. Avoid using branch instead of commit SHA

A common mistake:

```text
consumer-app-version = feature/reservation-expiry
branch               = feature/reservation-expiry
```

A branch is a label that moves on new commits; using it as the application version conflates multiple builds. Use an immutable version (commit/build ID) and attach its real branch.

## 8. One application build can carry multiple branch associations

In Git, the same commit can sit on multiple branches after a merge. How branches are recorded for an application version depends on your Broker and publish pipeline workflow; branch relationships are development metadata, **not a substitute for commit identity**.

For example, commit `8f22aa9` is cherry-picked or rebuilt on a release branch. Inspect the actual build code and provenance rather than blindly assigning the same string as a release version just because the source looks similar. If two binaries are not equivalent, version policy must distinguish them.

Decisions to make:

- Which branch is recorded when a job runs from a pull request?
- If the CI pipeline runs on detached HEAD, how is the source branch determined?
- On squash merge, is the feature commit's Pact equivalent to the merge commit's Pact?
- Should the Pact be republished from the merge commit on `main`?
- If a build is released from a tag, how do you trace the originating branch and matching artifact?

Focus on **metadata accuracy**, not forcing every branch/version to look like `main`.

## 9. Consumer version selectors and the meaning of main branch

Provider verification can ask the Broker to select contracts by various criteria. Logically, configuration can be expressed as:

```json
{
  "consumerVersionSelectors": [
    {"mainBranch": true},
    {"deployedOrReleased": true}
  ]
}
```

This is a **conceptual illustration of selectors**, not a claim that every Pact JVM version, YAML file, or annotation accepts this exact JSON object in the same place. Depending on Pact JVM/JUnit 5/Broker CLI, use the real API/annotation/system properties supported by your installed version.

Meaning:

- `mainBranch: true`: selects Pacts of consumer versions identified by **the main branch configured for each consumer pacticipant**.
- `deployedOrReleased: true`: considers consumer versions recorded as deployed or released, protecting clients still in real use.
- Selectors can be combined to catch new needs on `main` while maintaining compatibility with active versions.

Note: selectors do not create contracts, fix provider code, or "prove compatibility" simply by selecting. They only decide **which Pacts enter verification**.

### 9.1. Comparing `mainBranch`, `branch`, and `matchingBranch`

| Selector/concept | When to use | Precautions |
|---|---|---|
| `mainBranch: true` | Verify latest contract on the main branch declared **per consumer** | Wrong main branch metadata can select wrong or missing Pacts |
| `branch: "main"` | Explicitly target only a branch named `main` | Unsuitable for consumers whose main branch is `master`/`trunk` |
| `matchingBranch: true` | Provider feature branch wants to check Pact on consumer branch of **the same name** in coordinated work | Requires provider version branch to be set; does not mean "any branch matches" |
| `deployedOrReleased: true` | Maintain compatibility with active consumer versions | Requires recorded environments/deployments/releases |
| WIP-related selection | Surface new Pacts needing attention | Does not mean already compatible; check outcome/pending policy |

For example, the provider is on branch `feature/reservation-expiry` and consumer `OrderService` also has a same-named branch: `matchingBranch` helps the provider verify the new contract while both teams develop concurrently. When no matching branch exists, the system needs an explicit fallback strategy (e.g., adding the main branch selector) rather than treating "nothing selected" as pass.

### 9.2. Is main branch needed on the provider or only on consumers?

Declare main branch for **every pacticipant** per policy, because a pacticipant can act as consumer in one relationship and provider in another. The `mainBranch: true` selector applies when fetching consumer versions; in the future, today's provider may also publish Pacts as a consumer.

For example, `InventoryService` is a provider to `OrderService` while also calling `PricingService`. When `InventoryService` publishes its Pact toward `PricingService`, `InventoryService`'s main branch `master` matters in `PricingService` provider CI selectors.

Therefore, declaring a main branch for every pacticipant is application identity governance, not something done "only for services acting as consumers today."

## 10. Illustrative testing flow in Java/Spring

On the `OrderService` side, a Pact JVM consumer test declares the identities of both applications:

```java
@ExtendWith(PactConsumerTestExt.class)
class InventoryClientPactTest {

    @Pact(
        consumer = "OrderService",
        provider = "InventoryService"
    )
    RequestResponsePact reserve(PactDslWithProvider pact) {
        return pact
            .given("SKU-1304 has at least two units available")
            .uponReceiving("a reservation for available stock")
            .path("/api/reservations")
            .method("POST")
            .headers(Map.of(
                "Content-Type", "application/json"))
            .body(new PactDslJsonBody()
                .stringValue("sku", "SKU-1304")
                .integerValue("quantity", 2))
            .willRespondWith()
            .status(201)
            .headers(Map.of(
                "Content-Type", "application/json"))
            .body(new PactDslJsonBody()
                .stringType("reservationId", "res-1304")
                .stringValue("status", "RESERVED"))
            .toPact();
    }

    @Test
    @PactTestFor(pactMethod = "reserve")
    void shouldReserve(MockServer server) {
        InventoryClient client =
            new InventoryClient(server.getUrl());

        ReservationResponse response =
            client.reserve("SKU-1304", 2);

        assertEquals("RESERVED", response.status());
    }
}
```

This example omits imports and assumes `InventoryClient` and `ReservationResponse` are the consumer's real HTTP adapter/DTO classes. Projects must register JUnit Platform and the appropriate Pact JVM consumer JUnit 5 extension.

This code specifies:

- Consumer pacticipant = `OrderService`.
- Provider pacticipant = `InventoryService`.
- Contract content: `POST /api/reservations` interaction and required response.

**This code does not declare main branch or application version.** Those two attributes belong to publishing/version metadata in CI/Broker. The current Git branch is also not a default attribute of `@Pact`.

### 10.1. Provider verification using configured selectors

Spring Boot `InventoryService` can run Pact provider tests with JUnit Jupiter:

```java
@Provider("InventoryService")
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class InventoryPactVerificationTest {

    @LocalServerPort
    int port;

    @BeforeEach
    void setup(PactVerificationContext context) {
        if (context != null) {
            context.setTarget(
                new HttpTestTarget("localhost", port)
            );
        }
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verify(PactVerificationContext context) {
        context.verifyInteraction();
    }

    @State("SKU-1304 has at least two units available")
    void available() {
        inventoryTestFixture.replaceAvailable("SKU-1304", 5);
    }
}
```

This snippet focuses on verification mechanics; **it omits Broker Pact source configuration**, imports, and project test fixtures. `inventoryTestFixture` is a custom helper, not a Pact API. In a real environment, use your Pact JVM version's Broker integration to declare main branch/deployed/matching branch selectors and supply provider version/branch.

Avoid guessing an annotation constructor or selector overload if your Pact JVM version is not yet finalized. What remains invariant is that the verifier must load the right Pacts, set up provider state, call the real application, compare responses against matching rules, and publish results for the exact provider version.

## 11. Flow from declaring main branch to verification results

```mermaid
sequenceDiagram
    participant A as Pacticipant owner team
    participant C as Consumer CI
    participant B as Pact Broker
    participant P as Provider CI
    A->>B: Declare OrderService.mainBranch = main
    C->>C: Build OrderService commit 6c91a2f
    C->>C: Run Pact consumer tests
    C->>B: Publish Pact + version 6c91a2f + branch main
    P->>B: Select latest consumer main branch
    B-->>P: Pact from OrderService/main
    P->>P: Setup provider states
    P->>P: Verify on InventoryService build I-22
    P->>B: Publish verification result + provider version I-22
    Note over B: Evidence recorded for version / contract content
```

This workflow involves three distinct operations:

1. **Declaring main branch**: defines the canonical branch for a pacticipant, performed at bootstrap or policy change.
2. **Publishing Pact with version and branch**: updates the contract of each consumer build.
3. **Provider verification and result publication**: tests the provider implementation against selected Pacts.

If step 1 is right but step 2 omits branch, selectors lack data. If the first two succeed but the provider does not run verification, the Broker still has no compatibility evidence. If the provider runs but attaches the wrong version, `can-i-deploy` cannot use the result for the upcoming build.

## 12. Example with multiple pacticipants having different main branches

Consider hypothetical data:

```text
OrderService
  mainBranch = main
  version O-1, branch main, Pact P1
  version O-2, branch feature/expire, Pact P2

InventoryService
  mainBranch = master
  version I-1, branch master
  version I-2, branch feature/expire

ShippingService
  mainBranch = trunk
  version S-1, branch trunk, Pact S1
  version S-2, branch feature/label, Pact S2
```

If `InventoryService` provider CI selects `mainBranch: true` for its consumers—`OrderService` and `ShippingService`—the logical expectation is to select meaningful contracts from:

```text
OrderService / main     -> P1
ShippingService / trunk -> S1
```

NOT:

```text
OrderService / main    -> P1
ShippingService / main -> (none)
```

Crucial assumption: published Pact versions carry accurate branches and the Broker/selector in use supports `mainBranch` as described. If `ShippingService` has never published a Pact from `trunk`, declaring `trunk` does not conjure Pact `S1` out of thin air.

### 12.1. Provider `master` does not force consumers onto `master`

`InventoryService` has main branch `master`. That does not mean it should only verify consumer branch `master`. The provider version branch and consumer selectors serve different roles.

An `InventoryService` build on `master` may need to verify:

- `OrderService` latest from `main`.
- `ShippingService` latest from `trunk`.
- Consumer versions deployed/released in production.
- New Pacts on coordinated feature branches, if workflow requires.

The provider's main branch name **is not the rule for choosing consumers' main branches**. Each pacticipant carries its own main branch metadata.

## 13. Undeclared or misdeclared main branch cases

Three common errors:

### 13.1. Broker does not yet know the accurate main branch

```text
OrderService Git default branch = main
OrderService Broker mainBranch = (not explicitly set)
```

Do not rely on assumptions about **the default value of a specific Broker version**. If policy selects main branches, configure it explicitly, inspect stored metadata, and confirm selectors pick the right Pact after publishing. Different Broker versions or migration paths may have different defaults.

### 13.2. Metadata still points to an old branch name

```text
Git default branch: main
Broker mainBranch: master
Latest Pact publication: branch main
```

The verifier may see contracts on `master` if history remains, or fail to find matching Pacts. A worse risk than an obvious error is **running an old set of Pacts while CI stays green**.

Remediation: fix main branch metadata, ensure consumers publish the new branch, then review the list of interactions loaded by the verifier. Do not just swap the branch name inside provider CI.

### 13.3. `mainBranch` exists, yet versions lack a branch

```text
Pacticipant mainBranch = main
Consumer version O-3 published without branch
```

Branch-based selectors lack the link needed to recognize O-3 as a version on `main`. Update the publish/metadata workflow via API/CLI supported by your current version and ensure new builds always record accurate branches. Do not arbitrarily rewrite history in ways that give immutable versions false provenance.

### Warning signs

- Provider CI reports loading 0 Pacts / 0 interactions.
- Consumer just published a new contract, yet provider verifier does not run the new interaction.
- Broker UI displays a main branch different from the repository's default branch.
- `mainBranch: true` picks an older version than expected.
- Feature Pacts get verified, while latest main Pacts are missed.
- `can-i-deploy` reports missing verification even though an earlier pipeline passed.

Before editing code, inspect **pacticipant name → main branch → consumer version → branch → Pact content → verification result**.

## 14. Renaming the main branch from `master` to `main`

This is a real-world situation when a repository changes its default branch.

Suppose initially:

```text
InventoryService:
  Git default branch = master
  Broker main branch = master
```

The team decides to adopt `main`. A controlled sequence:

1. **Agree on timing and scope of the rename.** Update branch protection, build triggers, release automation, and repository policies.
2. **Rename the Git default branch** following your source hosting workflow.
3. **Update CI branch detection**, avoiding hardcoded `master` strings where Pacts or verification results are published.
4. **Update Broker main branch** of pacticipant `InventoryService` to `main`.
5. **Publish contracts or attach branches for new application versions with accurate provenance**, especially when `InventoryService` acts as a consumer of other services.
6. **Rerun provider CI** with expected selectors and verify which Pacts actually load.
7. **Check `can-i-deploy` and environment records** to ensure running versions remain accounted for.
8. **Preserve old branch history** for older builds/versions; do not delete or rename all past Pact content just because the Git branch changed.

Illustrative CLI when updating main branch:

```bash
pact-broker create-or-update-pacticipant \
  --name "InventoryService" \
  --main-branch "main"
```

This command updates pacticipant metadata; it does not retroactively move application versions previously belonging to `master` onto `main`. If pipelines do not publish or record new branches, calling this command alone may leave selectors unable to find needed Pacts.

### 14.1. Transition period effects on contract selectors

During transition, some versions still have branch `master`, while new versions have branch `main`. If the provider pipeline must check both new contracts and active consumers, combine selectors aligned with deploy/release state rather than assuming the new main branch covers all history.

**Never delete old consumer Pacts** merely because they belong to `master`: deployed applications may still rely on those contracts.

## 15. Creating a new pacticipant from scratch

A new Spring Boot project named `PricingService` is planned for independent deployment, using `main`. Bootstrap sequence:

```text
1. Choose stable pacticipant name: PricingService.
2. Choose actual main branch: main.
3. Create/update PricingService in Pact Broker.
4. Run Pact consumer tests from a specific commit if PricingService consumes APIs.
5. Publish Pact JSON with consumer app version and branch.
6. If PricingService is a provider, configure Pact provider verification.
7. Record provider version/branch when publishing verification results.
8. Integrate can-i-deploy and record deployments/releases.
```

CLI example:

```bash
pact-broker create-or-update-pacticipant \
  --name "PricingService" \
  --main-branch "main"
```

Even if Pact Broker auto-creates a pacticipant on first publish, the bootstrap process should **verify the main branch is set accurately**, rather than relying on unmanaged defaults. Successfully creating a pacticipant **does not mean** contracts have been published or the provider has verified anything.

## 16. Main branch in a monorepo

In a monorepo, multiple services may share Git default branch `main` while still needing **separate pacticipants** if built/deployed independently:

```text
repository platform-services/
  apps/order-service/
  apps/inventory-service/
  apps/shipping-service/

Git default branch: main

Pact Broker:
  OrderService       mainBranch=main
  InventoryService   mainBranch=main
  ShippingService    mainBranch=main
```

Sharing the name `main` does not merge three pacticipants into one application. Each service has:

- Its own build artifact or image.
- Its exact application version.
- Pact content it publishes as a consumer.
- Verification results it publishes as a provider.
- Deployment records per service.

If a monorepo shares one Git commit SHA across services while building each independently, pacticipant + version still distinguishes the different applications. Adding a build ID or artifact digest improves traceability further.

### 16.1. CI building only affected services

Monorepos commonly apply path filters to skip tests for unchanged modules. This is helpful, but must not trick the Broker into thinking a build that skipped Pact tests produced a new contract publication.

Ensure that when a service is actually deployed, the deployed version has sufficient corresponding evidence. Any intentional reuse/skip must rest on explicit artifact/provenance tracking, never on guessing "the folder didn't change so the old Pact must still hold."

## 17. Release branches, hotfix branches, and the main branch

Some systems use `main` as primary development while releasing from `release/2.4`. Then:

```text
OrderService:
  mainBranch = main

Versions:
  O-40 branch main
  O-41 branch release/2.4
  O-42 branch hotfix/payment-timeout
```

Setting main branch to `main` does not exempt `O-41` or `O-42` from verification. If deployed, they still participate in the compatibility matrix.

Separate two verification groups:

- **Development compatibility:** latest main branch Pacts help the provider prepare for upcoming demands.
- **Runtime compatibility:** Pacts of deployed/released consumer versions prevent the provider from breaking running clients.

If an organization treats `release/2.4` as the primary stable line of **a separate pacticipant**, it may apply a dedicated policy; however, do not constantly flip the same pacticipant's main branch with every release cycle just to make a selector "chase" the next release.

## 18. The `mainBranch` selector does not replace `matchingBranch` or WIP

Some teams run two kinds of provider verification:

**Provider main branch:** verifies consumer main branch contracts and relevant deployed/released contracts.

**Provider feature branch:** beyond baseline contracts, verifies a consumer feature branch with a **matching name** when two teams collaborate on one change.

Example:

```text
OrderService branch feature/expiry-field
InventoryService branch feature/expiry-field
```

Matching-branch selection helps `InventoryService` verify `OrderService`'s new expectations before either branch merges. When no consumer branch matches, the provider must still check baseline contracts selected per policy; that is why many workflows combine main branch and deployed selectors.

WIP/pending mechanisms, if enabled, give providers visibility into unsupported new Pacts without blocking all routine development. **Pending does not turn a verification FAIL into a compatible PASS.** At the deployment gate, real evidence is still required for the relevant versions.

### 18.1. A selector can make CI "falsely green" if no Pacts are selected

Suppose provider CI uses only a matching-branch selector while the consumer has not published the corresponding branch. As a result, there are zero interactions to verify. If the pipeline only checks exit code without verifying the loaded Pact set, it may draw an overly optimistic conclusion.

Include:

- Checking that at least the expected Pacts/interactions load when consumer–provider relationships exist.
- Reporting verified pacticipants, consumer versions, and Pact contents.
- Distinguishing "no matching Pact found" from "Pacts verified and passed."
- Never publishing a fake successful verification result when the verifier executed zero real interactions.
- Combining selectors matched to deployment environments and pipeline policies.

## 19. How to confirm the main branch declaration took effect

After updating the Broker, **observe both metadata and selection behavior**:

1. **Check the exact pacticipant name** in the Broker UI or API used by your organization.
2. **Confirm the main branch field** on the pacticipant matches the declared value.
3. **Inspect application versions**: versions from CI carry accurate branches, not missing-branch entries.
4. **Inspect Pact publications**: Pact content is tied to the right consumer/version/branch.
5. **Inspect selector behavior**: provider CI picks up the expected latest Pact from the consumer's main branch.
6. **Check verification count**: interactions actually executed.
7. **Check result version**: provider verification is tagged with the exact build under test.
8. **Check deployment gate**: `can-i-deploy` evaluates the right pacticipant/version/environment.

Not every check appears on a single Broker screen; you may need to examine publish history, build logs, and selector configuration. This is a **reference operational procedure**, not a claim that a specific UI version places every field in the same spot.

### 19.1. Actionable reporting

A useful provider CI log looks like:

```text
Provider pacticipant: InventoryService
Provider app version: 4f2c301
Provider version branch: master

Selected consumers:
  OrderService / main / version 6c91a2f / Pact content P7
  ShippingService / trunk / version 8b27e10 / Pact content S3

Interactions executed: 7
Verification outcome: PASS
```

This is a team report format example, **not** verbatim Pact JVM or Pact Broker log output. It shows readers both **which contracts were selected** and **what evidence ran**, rather than merely printing "Pact verification passed."

## 20. Combining main branch with Pact Broker `can-i-deploy`

Main branch supports **selecting** contracts for verification. `can-i-deploy` answers a different question: does a **specific application version** have sufficient compatibility evidence to deploy into the target environment?

Suppose:

```text
OrderService mainBranch=main
OrderService O-1 on main -> Pact P1
OrderService O-2 on main -> Pact P2

InventoryService I-5:
  verifies P1 = PASS
  verifies P2 = FAIL
```

Provider verification of I-5 against the latest `OrderService` main Pact P2 reports FAIL. Yet if production still runs `OrderService` O-1, looking only at P2 failing does not tell the whole deployment story. The `can-i-deploy` gate needs to know which versions actually matter for the target environment and what verification results are recorded.

For a new app on `main`, consider the provider versions it must talk to in the deployment environment. For a new provider, consider consumer versions still running. If evidence is missing, never assume PASS.

Illustrative command:

```bash
pact-broker can-i-deploy \
  --pacticipant "InventoryService" \
  --version "4f2c301" \
  --to-environment "production"
```

Syntax must match your Pact Broker CLI version; URL/credentials come from CI config. What matters is not whether the command contains the word `main`, but that the Broker knows **which versions are in the production environment** and has matching verification results.

### 20.1. Record deployment/release at the right time

After a version deploys successfully, the pipeline should record the deployment:

```bash
pact-broker record-deployment \
  --pacticipant "InventoryService" \
  --version "4f2c301" \
  --environment "production"
```

Do not record a deployment before deployment genuinely completes, and never pass a branch name instead of an application version. When distributing software via releases rather than direct deployments, use the appropriate release-recording mechanism.

Without accurate deployment/release records, environment-based selectors and `can-i-deploy` can lack or misread data even when every pacticipant's main branch is declared properly.

## 21. Permissions and configuration safety

Permission to alter a pacticipant's main branch affects which contracts provider CI selects. Therefore, this should not happen accidentally in everyday build jobs.

Suggested permission split:

| Identity | Required permissions | Permissions NOT to self-grant |
|---|---|---|
| Bootstrap/pacticipant admin | Create pacticipants, update main branch per process | Production DB access or out-of-scope secrets |
| Consumer CI | Publish Pacts for own app/version/branch | Change main branch of all pacticipants |
| Provider CI | Read Pacts, run and publish verification results | Edit other consumers' contracts |
| Deployment CI | Query `can-i-deploy`, record target environments | Alter main branch to bypass gates |
| Developer/read-only | View Pacts, versions, matrix, and metadata | Publish fake results or delete history |

Exact roles depend on your Pact Broker deployment and auth system. Even for an internal Broker, source credentials from a secret store, avoid shared admin tokens, and audit unexpected main branch changes.

An unreviewed main branch change can turn a pipeline "green" by omitting contracts. That is not just misconfiguration; it is a release risk.

## 22. Diagnostic scenarios

### Scenario A — `ShippingService` main branch is `trunk`

```text
ShippingService default Git branch: trunk
ShippingService Broker mainBranch: main
ShippingService publish Pact: branch trunk
Provider selector: mainBranch = true
```

**Symptom:** provider CI misses new Pacts from `ShippingService`.

**Analysis:** pacticipant main branch metadata is wrong. Update `ShippingService`'s main branch to `trunk`, confirm publications carry branch `trunk`, and re-check selected Pacts.

### Scenario B — Main branch right, but version lacks branch

```text
OrderService mainBranch = main
Consumer app version = 7d9f0a1
Publish: branch omitted
```

**Symptom:** version has Pact content, yet main-branch selector fails to pick it up as expected.

**Analysis:** declaring a main branch does not attach every version to that branch. Fix CI to publish the exact branch, preserving version/content provenance.

### Scenario C — Using branch as version

```text
consumer-app-version = main
branch = main
```

**Symptom:** multiple commits share the same version and Pact contents are hard to distinguish.

**Analysis:** replace application version with an immutable SHA/build ID; keep `main` in the separate branch attribute.

### Scenario D — Provider feature branch needs experimental Pact

```text
OrderService/main -> P1
OrderService/feature/expiry -> P2
InventoryService/feature/expiry
```

**Symptom:** provider feature CI only selects P1 and misses the `expiresAt` requirement from P2.

**Analysis:** add a feature-branch/matching-branch selector per policy; do **not** change `OrderService`'s main branch to `feature/expiry`.

### Scenario E — Main Pact green, yet deployment gate insufficient

```text
InventoryService I-6 verifies latest OrderService main Pact: PASS
ShippingService deployed version still requires Pact S2: not verified
```

**Symptom:** `can-i-deploy` blocks deploying I-6.

**Analysis:** the main branch selector does not cover all runtime consumers. Verify relevant deployed/released consumer contracts or fix missing environment data.

### Scenario F — Default branch renamed without updating Broker

```text
Before migration: InventoryService mainBranch = master
After migration: Git default branch = main
Broker still mainBranch = master
```

**Symptom:** selector picks old builds from `master` or finds no recent contracts.

**Analysis:** update Pact Broker main branch, publish accurate branches on new versions, and re-verify selection/reporting.

## 23. Guided simulation across three pacticipants

Model:

```text
Pacticipant           Main branch      Latest consumer contract
OrderService          main             O-P1
ShippingService       trunk            S-P2
InventoryService      master           I-P3 (with PricingService)
```

**Step 1 — Declare all three main branches accurately** with granted admin permissions using `create-or-update-pacticipant`, without changing application names.

**Step 2 — Simulate publishing from `OrderService`.** Generate a Pact with JUnit Jupiter from an immutably identified commit and publish with `--consumer-app-version` and `--branch main`.

**Step 3 — Simulate publishing from `ShippingService`.** Generate a Pact from another commit and publish with `--branch trunk`.

**Step 4 — Select Pacts for `InventoryService` verification.** Use the `mainBranch: true` selector concept. Check that the expected contract set includes `OrderService/latest-main` and `ShippingService/latest-trunk`.

**Step 5 — Add a feature Pact.** `OrderService` publishes a new Pact on `feature/expiry`. Confirm main branch metadata stays `main`; the feature Pact needs a matching selector to be verified.

**Step 6 — Record provider version and result.** `InventoryService` verifies selected Pacts and attaches verification results to the proper provider application version and provider version branch.

**Step 7 — Evaluate deployment.** Run `can-i-deploy` with provider version and target environment; distinguish PASS, FAIL due to incompatibility, and missing verification/deployment metadata.

Expected learning outcome: learners can answer **"Which Pact was selected, why was it selected, which application owns that branch, and which exact version was verified?"** without guessing from repository names.

## 24. Implementation checklist for Java/Spring teams

- [ ] Every service has a consistent pacticipant name across `@Pact`, `@Provider`, and Pact Broker.
- [ ] Every pacticipant has its **own main branch** declared, matching the real branch in its repository.
- [ ] The provider's main branch is never assumed as the default branch for every consumer.
- [ ] Branch names, `latest`, or environments are never used as application versions.
- [ ] Consumer app versions are tied to immutable commits/builds.
- [ ] Consumer CI publishes Pacts with accurate `--consumer-app-version` and `--branch`.
- [ ] Pact artifacts are generated from real tests on the same source commit, never stale files.
- [ ] Provider CI knows the exact provider application version and corresponding branch.
- [ ] `mainBranch: true` is used strictly with the meaning of selecting each **individual consumer's** main branch.
- [ ] Hardcoded `branch: "main"` selectors are used only when specifically targeting that exact name.
- [ ] Matching-branch selection is configured separately for feature-branch workflows.
- [ ] Deployed/released selectors are included to protect active consumer versions.
- [ ] Pending/WIP Pacts are never mistaken for verification PASS.
- [ ] Broker UI/API confirms main branch metadata is stored.
- [ ] CI logs show exact loaded Pacts/versions and executed interaction counts.
- [ ] "0 interactions verified" is never treated as compatibility evidence.
- [ ] When renaming `master` → `main`, update Git, CI, and Pact Broker in a planned sequence.
- [ ] Do not delete old Pact history just because the main branch changed.
- [ ] Do not rename a pacticipant merely to fix branch metadata.
- [ ] Monorepos do not collapse independently deployed services into one pacticipant.
- [ ] Release/hotfix versions remain accounted for when deployed, even if not on `main`.
- [ ] `can-i-deploy` is queried using pacticipant + application version + target environment.
- [ ] Deployments/releases are recorded after completion under the exact real version.
- [ ] Permissions to change main branch are restricted and audited; Broker admin tokens are not used in every job.
- [ ] Never place Broker secrets or PII inside Pact JSON, source code, or CI logs.
- [ ] HTTP/message interactions and provider states must still be properly tested; declaring a branch does not prove contract quality.

**Conclusion:** declaring a main branch in Pact Broker is an operation that **identifies each pacticipant's canonical development line**, not renaming Git branches or forcing every application version onto `main`. Each service can use `main`, `master`, or `trunk` according to its reality; the Broker needs accurate metadata so `mainBranch: true` fetches the right contracts for each consumer. Combining this declaration with **immutable versions, accurate branch publishing, real provider verification, selectors for deployed/released versions, and `can-i-deploy`** helps CI/CD evaluate compatibility from solid evidence, avoiding releases based on an incomplete Pact selection or a "green" job that verified zero interactions.
