# Consumer version selectors determine the contract set to verify

## 1. Goal and problem to solve

In contract testing, many teams often ask: **“Provider CI ran Pact verification and got PASS, so can we deploy yet?”** The important question to ask first is: **“Which consumer versions' pacts did CI just verify?”** If the provider only verifies an old pact or a pact from a consumer that just finished development while forgetting the consumer running in production, a green build can create a false sense of security.

**Consumer version selectors** are the policy for the Pact Broker to select **consumer versions that have pacts relevant to the provider under test**. The selected set determines which contracts the provider verifier downloads, sets up provider states for, and executes. Selecting the wrong set of contracts can cause two opposite types of risk: **missing a breaking change** or **forcing the provider to support versions that are no longer relevant**, causing CI to fail unnecessarily.

This lesson is in the **Contract Selection** chapter of the **ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING** module. Within the scope of practicing Java/Spring contract testing with Pact, Pact Broker, and Spring Cloud Contract, the lesson focuses on the **policy for selecting pacts to verify**, then connects it to provider verification, version management, provider state isolation, and CI/CD. The topic is not how to write an individual HTTP matcher, but **deciding which contracts the verifier will run**.

After this lesson, you can:

1. Explain consumer version, pacticipant, branch, environment, and provider version.
2. Distinguish **mainBranch**, **deployedOrReleased**, **matchingBranch**, **branch**, and tag-based selectors.
3. Understand that multiple selectors usually combine into a **union of version sets** rather than forcing a single version to satisfy all of them simultaneously.
4. Design a pact selection policy for the main branch, feature branches, and versions actively used in production.
5. Configure a sample Pact JVM provider verification reading pacts from the Broker.
6. Distinguish **pact selection**, **provider verification result**, and **can-i-deploy**.
7. Diagnose scenarios where CI is green but selects too few pacts, lacks verification results, or uses incorrect deployment data.

## 2. Running scenario: checkout and inventory

The system has:

~~~text
checkout-service  --- HTTP ---> inventory-service
warehouse-ui      --- HTTP ---> inventory-service
shipping-service  --- HTTP ---> inventory-service
~~~

An older checkout version reads stock via:

~~~http
GET /api/stocks/SKU-123 HTTP/1.1
Accept: application/json
~~~

The new checkout version adds:

~~~http
POST /api/reservations HTTP/1.1
Content-Type: application/json

{"sku":"SKU-123","quantity":2}
~~~

Meanwhile, warehouse-ui still uses an old JSON field that inventory-service plans to remove. Inventory CI only downloads the **latest pact of checkout-service**, verifies PASS, and deploys. After deployment, warehouse-ui fails because the field is gone.

**The root cause does not necessarily lie in the Pact matcher.** The danger can originate directly from the step of **selecting too few pacts**. The Broker may store warehouse-ui's pact as well, but if consumer version selectors do not select the relevant warehouse-ui version, the provider verifier will not check it.

### Existing versions

| Pacticipant | App version | Branch/environment | Representative contract |
| --- | --- | --- | --- |
| checkout-service | C1 | Deployed to production | GET stock v1. |
| checkout-service | C2 | Main branch, about to release | GET stock + POST reservation. |
| checkout-service | C3 | Feature branch matching provider branch | Testing a new error code field. |
| warehouse-ui | W1 | Deployed to production | GET stock + legacyStockLabel field. |
| shipping-service | S1 | Main branch | GET shipping availability. |
| inventory-service | P2 | Provider build to verify | Planning to remove legacyStockLabel. |

The set of relevant consumer versions will differ if P2 is running on a feature branch compared to P2 preparing for production deployment. **Selectors describe the policy for retrieving the versions that need to be checked in that context.**

## 3. Concepts that must be distinguished

| Concept | Example | Meaning |
| --- | --- | --- |
| **Pacticipant** | checkout-service | Name of an application participating in the contract, not a Git branch. |
| **Consumer version** | checkout-commit-a123 | Consumer application version that generated the pact. |
| **Provider version** | inventory-commit-b456 | Provider code version currently being verified. |
| **Pact** | checkout-service → inventory-service | Contract containing the interactions the consumer requires the provider to satisfy. |
| **Consumer branch** | main, feature/reservation-v2 | Branch that a consumer version belongs to according to published metadata. |
| **Consumer main branch** | main | Main branch of the consumer known by the Broker, not inferred from the provider's branch name. |
| **Environment** | production, staging | Where app versions are recorded as deployed/released. |
| **Deployment/release record** | C1 in production | Evidence of which version is actually in use according to Broker data. |
| **Consumer version selector** | mainBranch, deployedOrReleased | Criterion for selecting consumer versions to retrieve pacts. |
| **Verification result** | P2 verifies pact C1 = FAIL | Result of checking a pact against a specific provider version. |

**Consumer version is not synonymous with pact version.** Two consumer builds can produce identical or different pact contents; the Broker tracks consumer versions and the pacts published from them. Provider verification must associate the exact pact content with the relevant app versions.

**Provider branch is not consumer branch.** Only selectors that intentionally match branches, such as matchingBranch, use the provider branch name to select versions on the consumer's corresponding branch.

## 4. Where do selectors operate in the lifecycle?

~~~mermaid
sequenceDiagram
    participant C as Consumer CI
    participant B as Pact Broker
    participant P as Provider CI
    participant S as Real Spring provider
    C->>B: Publish pact + consumer version/branch
    C->>B: Record deploy/release when it occurs
    P->>B: Request pacts for verification + selectors
    B->>B: Compute selected consumer versions
    B-->>P: Relevant pacts/interactions
    loop For each loaded interaction
        P->>P: Set up provider state
        P->>S: Send HTTP request from pact
        S-->>P: Actual response
        P->>P: Match against matching rules
    end
    P->>B: Publish result with provider version/branch
    P->>B: can-i-deploy for target environment
    B-->>P: Decision based on compatibility data
~~~

**The selector sits before provider verification.** It determines the scope of **pacts returned for checking**, without changing the method/path/matching rule of each interaction. For example, a selector cannot turn a 404 response into a 200; it only determines whether the pact expecting 404 is downloaded for verification.

### Three separate questions

1. **Selection:** Which consumer versions are selected? Which pacts were downloaded?
2. **Verification:** Does the provider version under test satisfy the downloaded pacts?
3. **Deployment compatibility:** Do the versions about to be deployed have compatibility evidence with the relevant versions in the target environment?

A green provider test only answers question 2 **for the selected pact set**. It does not prove that question 1 selected sufficient scope or that question 3 has enough data for a deployment gate.

## 5. Mental model: selectors produce a set of versions

Let us denote:

- **M** = set of consumer versions selected by mainBranch.
- **D** = set of consumer versions selected by deployedOrReleased.
- **B** = set of consumer versions from the provider's matching branch (matchingBranch).

If the provider configures those three selectors, the requested version set usually corresponds to:

\[
S = M \cup D \cup B
\]

**Selectors are additive choices (OR/union)**, not an intersection requiring a consumer version to simultaneously belong to mainBranch, be deployed, and be on the matching branch. Even if a version belongs to multiple sets, the system has no reason to repeatedly run the same interaction just because that version matches multiple selectors; specific pact grouping/deduplication is handled by the Pact Broker/tooling.

Example:

~~~text
mainBranch:
  checkout C2
  shipping S1

deployedOrReleased:
  checkout C1
  warehouse W1

matchingBranch:
  checkout C3

Logical union:
  checkout C1, C2, C3
  warehouse W1
  shipping S1
~~~

**Note:** This is a conceptual diagram; a selector can have a specific consumer filter, and the Broker only returns pacts relevant to the current provider based on actually recorded data/versions. For example, this does not mean every version on every branch automatically becomes a pact that must be verified.

## 6. The mainBranch selector: supporting contracts on the main branch

**mainBranch** selects the relevant version on the **consumer's main branch**, commonly used so provider CI knows what the consumer developing on the main branch expects.

Example:

~~~text
checkout-service:
  main: C2 (pact has GET and POST)
  feature/reservation-v2: C3

warehouse-ui:
  main: W2
  production deployed: W1
~~~

Selecting **mainBranch** helps the provider verify contracts on the main branch, but **does not automatically guarantee that W1 running in production is also checked**. If W2 has stopped using a field that W1 still needs, verifying only W2 can let a breaking change against W1 slip through.

### Conditions for mainBranch to be meaningful

- Consumer CI publishes the version and appropriate branch.
- The Pact Broker knows what the **main branch of each pacticipant** is, via Broker metadata/configuration.
- The provider selector uses a capability supported by the Pact JVM/Broker version.

**Do not assume every consumer uses a branch named main.** One team might use master, trunk, or a release branch as its main branch. The mainBranch selector relies on the consumer's main branch information in the Broker, not a string hardcoded with the provider's branch name.

### When is it useful?

In provider main CI, mainBranch is usually a sensible part of the policy to detect early when a provider change breaks the contract of a consumer under development. It can be combined with deployedOrReleased to maintain compatibility with versions still actively in use.

## 7. The deployedOrReleased selector: protecting consumers already in use

**deployedOrReleased** targets consumer versions that the Pact Broker knows are **currently deployed or recorded as released** according to application lifecycle information. Its important purpose is not to break consumer versions currently in use, even when the main branch has moved on to a new version.

Example:

~~~text
checkout-service:
  C1 recorded in production
  C2 is new on main branch, not yet deployed to production

warehouse-ui:
  W1 deployed to production
  W2 is new on main branch
~~~

If provider P2 drops support for W1, the **mainBranch** selector alone might not detect it; **deployedOrReleased** brings pact W1 into the verification set according to Broker data.

### Understanding the environment scope accurately

The deployedOrReleased selector can retrieve versions deployed/released per the Broker mechanism, **not necessarily only production** if there is no specific environment restriction. If a team only needs consumers running in the **production environment**, use the environment selection/recording mechanism supported by the Pact Broker and verifier version, and use **can-i-deploy --to-environment production** for the deployment gate. Do not treat deployedOrReleased as an absolute production-only filter on its own.

### Data conditions

This selector is only useful when the pipeline **records deployments/releases accurately**. If the application already deployed C1 but the Broker does not know, C1 may not be selected even though it is actually running. If a retired version is still recorded as active, the selected set may be larger than necessary.

Recording operations in CI are usually separate from publishing pacts:

~~~bash
# Illustrative command after a successful deployment.
pact-broker record-deployment \
  --pacticipant checkout-service \
  --version "$CHECKOUT_VERSION" \
  --environment production
~~~

This is an example pipeline command, **not executed in this lesson**. Specific record-deployment, record-release, or environment policies must follow the Pact Broker features used by the organization.

## 8. The matchingBranch selector: coordinated testing by feature branch

When provider and consumer develop a feature together, they can share a branch name:

~~~text
inventory-service: feature/reservation-v2
checkout-service:  feature/reservation-v2
~~~

**matchingBranch** finds pacts belonging to a consumer branch whose name corresponds to the **provider branch being verified by the verifier**, as supported by the Broker/toolchain.

For example, provider P-feature is running on branch feature/reservation-v2; checkout C3 also publishes a pact on this branch with a new POST reservation interaction. matchingBranch helps P-feature get checked against pact C3 even when C3 has not been merged to main yet.

### Commonly overlooked conditions

1. The consumer publishes the pact and **attaches the branch accurately**.
2. Provider verification knows the current **provider branch**.
3. The branch names match (or follow the convention used by the organization).
4. The Pact Broker and Pact JVM version support that selector/configuration.

If provider CI does not pass the branch, or names the feature branch differently from the consumer, matchingBranch may fail to select the expected pact. **Never treat “no pact on matching branch” as evidence that the feature is compatible.**

### Fallback when no matching branch exists

Some Pact Broker/provider tooling supports a **fallback branch** mechanism or a policy that additionally selects mainBranch. When there is no pact on the matching branch, the provider still needs to check contracts currently in use or on the main branch. You should design the policy:

~~~text
Provider feature branch:
  check consumer matching branch pact if it exists
  plus pacts of deployed/released consumers
  and/or main branch pacts per policy
~~~

**Do not assume matchingBranch always falls back to mainBranch.** Declare/configure the fallback or add the necessary selectors according to the library version's capabilities.

## 9. The branch selector and selecting a specific named branch

In addition to mainBranch and matchingBranch, a team may want to select **a known consumer branch**:

~~~text
consumer = checkout-service
branch   = release/2026.12
~~~

This is where a specific **branch** selector is useful when the provider must stay compatible with a particular release train, even though the provider branch does not share the same name.

The drawback of hardcoding a branch into every job is that it easily creates stale configuration:

- The release branch is deleted, while CI still looks for an old pact.
- The consumer has moved to a new branch, while the provider has not updated the selector.
- A single branch selector overlooks production versions or other consumers.

Prefer selectors that reflect **actual state** (mainBranch, deployedOrReleased) when the goal is a general policy, and only use a specific branch when there is an explicit release requirement.

## 10. Tag-based selectors and the latest trap

Older Pact configurations often use **tags** such as dev, prod, master, or release, sometimes accompanied by the **latest** option. A selector like:

~~~text
tag = prod
latest = true
~~~

may only select the single latest version carrying the corresponding tag according to Broker rules. It does not by default represent **all deployed versions** or **all production environments**.

### Why is “latest” a trap?

Suppose:

~~~text
checkout C1 is running in production, still requires the legacyStockLabel field.
checkout C2 just published a pact on main, having removed this field.
inventory P2 removes the legacyStockLabel field.
~~~

If the provider only selects the **latest pact** and latest = C2, verification may PASS even though C1 breaks. **Latest does not mean deployed**, nor does it mean the consumer has already adopted the change.

Tag-based workflows are not always wrong, but you must know precisely which tag is assigned by whom, when the tag moves, how many versions share the tag, and how “latest” is interpreted. In modern Pact Broker workflows, **branches + environments + recorded deployments/releases** metadata express lifecycle semantics more clearly than tags used solely to simulate production state.

### Do not mix meanings

- **Latest main branch:** the latest known version on the main branch.
- **Latest with tag X:** the latest version according to tag X.
- **Deployed version:** a version recorded as deployed.
- **Released version:** a version recorded as released.

These sets may overlap, but they are **not equivalent**.

## 11. Selector decision table by objective

| Verification objective | Typically suitable selector/policy | Risk if omitted |
| --- | --- | --- |
| Provider main does not break consumer main | mainBranch | Unaware of contracts being developed on the main branch. |
| Provider does not break active consumers | deployedOrReleased | Older production versions may be overlooked. |
| Provider feature supports consumer feature on the same branch | matchingBranch, with providerBranch | Unmerged new feature contracts will be missed. |
| Verify a specific release train | Named branch or release-mechanism selector | Mixing up main's pact with another release. |
| Team still uses legacy tags | Well-governed tag selector | Overly broad/stale tags or latest missing in-use versions. |
| Ensure safe production rollout | Appropriate pact selection + can-i-deploy --to-environment production | PASS from provider tests alone is insufficient for a deployment gate. |
| Detect new consumer pacts without provider verification yet | WIP/pending policy when configured | New pacts are not surfaced for early signal, or unexpectedly turn every build red. |

**There is no single selector that is right for every organization.** A policy usually needs to combine at least **consumer main branch** and **deployed/released consumer versions**, adding **matching branch** for coordinated feature workflows. Each organization can adjust based on differences in release cadence and backward compatibility support windows.

## 12. Selecting multiple consumers for the same provider

The Pact Broker stores different consumer–provider pairs:

~~~text
checkout-service  -> inventory-service
warehouse-ui      -> inventory-service
shipping-service  -> inventory-service
~~~

When provider verification uses **@Provider("inventory-service")** and appropriate selectors, the Broker returns pacts relevant to inventory-service according to the selected consumer versions set. If the selector is restricted by **consumer name**, the result set may include only one consumer.

Example policy:

~~~text
Select:
  checkout-service main branch
  checkout-service deployed/released

Do not select:
  warehouse-ui
  shipping-service
~~~

The provider can still verify PASS, yet it only proves compatibility with checkout. If warehouse-ui and shipping-service are also active consumers, this policy may be incomplete.

### When is restricting by consumer name reasonable?

A job can be designed specifically to check one consumer in a multi-job pipeline, provided the **overall CI system** ensures all relevant consumers are verified and results are published completely. Do not accidentally use a consumer filter that makes all other consumers disappear from provider verification.

## 13. The Pact Broker may return multiple pacts while the verifier runs fewer interactions than expected

For example, a consumer has two versions C1 and C2; the two pacts may have identical content for a GET endpoint despite being different commits. The Broker and verifier can optimize fetching/evaluating equivalent content according to the current version's mechanism. Therefore, **the number of consumer versions selected by policy**, **the number of distinct pact contents**, and **the number of executed interactions** are not necessarily equal.

To evaluate coverage accurately, you need to know:

1. Which consumer versions the policy targets.
2. Which pacts the Broker returned to the provider.
3. How many interactions the test framework executed.
4. Whether verification results were recorded for the exact provider version and corresponding pact.

You should not take a number like “5 interactions passed” and assume it means “5 consumer versions supported,” nor take “1 pact loaded” and conclude only one consumer uses the provider. **Compatibility evidence must be traced back to actual versions**, not guessed from test case counts.

## 14. Sample Pact JVM/JUnit 5 configuration with selectors

The example below illustrates a Spring Boot provider test verifying inventory-service over real HTTP. Annotation names and selector attributes depend on the Pact JVM version; the project must choose a version that supports the selectors used.

~~~java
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
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;

@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@Provider("inventory-service")
@PactBroker(
    url = "https://pact-broker.example.test",
    consumerVersionSelectors = {
        @VersionSelector(mainBranch = true),
        @VersionSelector(deployedOrReleased = true),
        @VersionSelector(matchingBranch = true)
    }
)
class InventoryProviderContractTest {

    @LocalServerPort
    int port;

    @Autowired
    StockTestFixture stockFixture;

    @BeforeEach
    void before(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @State("SKU-123 exists in stock")
    void stockExists() {
        stockFixture.ensureStock("SKU-123", 7);
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verify(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
~~~

**StockTestFixture** is an application helper, not a Pact class. This test configuration assumes the Pact Broker URL, authentication, provider branch/version, and other properties are properly supplied by the CI environment. In a real project, move URLs and credentials to configuration/secrets; do not hardcode tokens in Java.

### Annotation explanation

- **@Provider:** matches the provider name in the pacts to be loaded.
- **@PactBroker:** specifies the Broker as the pact source.
- **consumerVersionSelectors:** expresses the policy for selecting consumer versions.
- **mainBranch:** retrieves contracts from the consumer's main branch.
- **deployedOrReleased:** retrieves contracts associated with deployed/released consumer versions.
- **matchingBranch:** when a provider branch is present, selects the consumer branch with the same name.
- **@State:** prepares an independent fixture before each interaction.
- **HttpTestTarget:** points the verifier to the real Spring Boot provider on the test port.
- **verifyInteraction():** executes the request and matches it against the pact.

**Note on availability:** How providerBranch is passed, pending/WIP is enabled, and selectors are declared may use annotations or system properties depending on the Pact JVM version. The example above is a skeleton for reading policy and understanding the flow, **not guaranteed to compile verbatim with every library version**. Use the exact API of the version in operation; do not invent an imaginary selector or annotation attribute if that library version does not support it.

## 15. Configuring provider branch and provider version in CI

For **matchingBranch** to be meaningful, the provider verifier needs to know the branch of the provider under test. To publish a verification result, it needs a deterministic **provider version**.

Common Pact JVM configurations, depending on the version, take the form:

~~~properties
pact.provider.version=INVENTORY_COMMIT_SHA
pact.provider.branch=feature/reservation-v2
pact.verifier.publishResults=true
~~~

In CI, replace placeholders with the actual commit SHA and branch of the build. When using pull requests from forks, the branch name may differ or not match the consumer branch; clear naming/fallback rules are needed.

### Dangerous configuration mistakes

- Using a fixed **latest** provider version for every build: loses result traceability.
- Setting provider branch = main for every job: matchingBranch selects the wrong consumer pact instead of the feature branch.
- Not publishing consumer branch metadata: matchingBranch/mainBranch lack expected data.
- Using a prod tag and forgetting to update it: the selector retrieves the wrong actual version.
- Publish results disabled: local test passes, but the Broker has no new results.

**A provider version is not a branch name.** A branch is a mutable line of development; a version should be an immutable, traceable commit or build. This metadata must be attached accurately when CI publishes verification results.

## 16. JSON selector request examples to understand semantics

When discussing policies across teams, writing selectors as illustrative JSON helps clarify the selection operation. **Conceptual form** example:

~~~json
{
  "consumerVersionSelectors": [
    {"mainBranch": true},
    {"deployedOrReleased": true},
    {"matchingBranch": true}
  ]
}
~~~

This is a **conceptual representation of selector policy**, not a standalone HTTP request body guaranteed to work on every Pact Broker endpoint. In a real project, Pact JVM/provider tooling builds the request according to the corresponding Broker API; use the official configuration supported by the library.

Consumer-restricted example:

~~~json
{
  "consumerVersionSelectors": [
    {"consumer": "checkout-service", "mainBranch": true},
    {"consumer": "checkout-service", "deployedOrReleased": true}
  ]
}
~~~

The difference is the **consumer filter**, which makes the policy target only checkout-service. If the provider is also used by warehouse-ui, ensure the overall workflow has another job/scope checking warehouse-ui; do not mistake the second JSON for a policy that protects all of inventory-service.

## 17. Policy for main branch and feature branch

A pragmatic policy can be designed as follows:

### Provider main CI

~~~text
Target set:
  A. Consumer main branches
  B. Deployed/released consumer versions

Goal:
  catch breaking changes with consumer builds under development
  and maintain compatibility with consumer builds currently in use.
~~~

### Provider feature CI

~~~text
Target set:
  A. Consumer matching branch when present
  B. Consumer main branches or appropriate fallback policy
  C. Deployed/released consumer versions

Goal:
  prove coordinated feature behavior across both branches
  without breaking consumers that are still active.
~~~

The exact set can be adjusted to the release strategy: some organizations only need main+deployed per commit and add matchingBranch on coordinated branches; others require feature branches to verify a specific release train set. **What must not be done is using a single latest selector and claiming all consumers are protected.**

## 18. Rollback scenarios and two coexisting versions

Suppose production currently has two checkout versions due to a canary rollout:

~~~text
90% requests -> checkout C1
10% requests -> checkout C2
~~~

Inventory P2 must satisfy both C1 and C2 during this period. If record-deployment only records C2 and accidentally clears C1's information while C1 is still serving traffic, a selector based on deployed versions may miss C1.

Similarly, an organization wants the ability to roll checkout back to C1 after deploying C2. **Rollback compatibility policy** may require the provider to continue supporting C1 even if the current environment state no longer reports C1 as running. In that case, there must be a **rule to retain and additionally select the rollback version** (release policy, branch/tag, or appropriate job), rather than assuming deployedOrReleased always guarantees rollback for any historical version.

**Selectors are the implementation of a version support policy.** If the business requirement is “support the previous two major versions,” the team must express and verify that policy explicitly; do not assume the Broker knows the support threshold from commit info.

## 19. Pending pacts and WIP pacts are not replacement selectors

Two concepts easily confused with consumer version selectors:

### Pending pacts

Pending relates to **how the verification result of a new pact affects the provider build status** under conditions supported by the Pact Broker/toolchain. A new pact not yet supported by the provider can be marked pending by policy and avoid immediately blocking certain provider builds. However, **a failed verification is still a compatibility failure**; pending does not turn FAIL into PASS.

### WIP pacts

WIP (work in progress) pacts can help **bring additional contracts without appropriate compatibility evidence** into the scope of provider verification via the Broker mechanism, even when not selected by regular selectors. The goal is to provide early feedback on consumer development.

### How do they combine with selectors?

~~~text
Selected pacts from consumerVersionSelectors
          +
Additional WIP pacts per supported configuration
          |
          v
Pact set executed by provider verifier
          |
          v
Pending policy affects build failure condition
          but does not change the actual meaning of a mismatch
~~~

**Do not treat WIP/pending as a workaround for missing deployedOrReleased.** They serve different purposes. A consumer version in production must be properly reflected in the compatibility scope, rather than hoping WIP happens to pick it up.

## 20. When no pact is selected

A provider CI run can execute and **receive zero pacts**, because:

- The provider name differs from the name in the pact.
- The consumer has not published a pact yet.
- Main branch metadata has not been recorded.
- The provider branch does not match the consumer branch with matchingBranch.
- The Broker lacks deployment/release records.
- Tags are stale, or the selector restricts to the wrong consumer.
- Broker authentication/permissions prevent downloading artifacts.
- The library does not understand the Pact Broker's selector/format.

**0 pacts does not mean 0 breaking changes.** It may simply be a misconfiguration causing the verifier not to check any consumer.

A good CI policy needs to:

1. Have logs or output showing **how many pacts were loaded and how many interactions were verified**.
2. Reconcile the expected consumers of inventory-service against the selected set.
3. When a job requires at least one pact, refuse to accept “0 pacts” as compatibility success.
4. Distinguish Broker access/pact parsing errors from genuinely having no consumers yet.
5. Never create a false PASS verification result for an empty set.

If a brand-new service genuinely has no consumers yet, “0 pacts” may be an expected state, but it must be **flagged by an explicit decision**, not silently allowed to pass as a full provider verification.

## 21. Diagnosing a mismatch: pact issue or selection scope issue?

Suppose provider P2 removes legacyStockLabel. CI reports PASS when only mainBranch is selected, but production warehouse-ui W1 starts failing.

To investigate:

1. Does the Broker have the warehouse-ui W1 pact?
2. Is W1 recorded as deployed/released or not?
3. Which selectors does provider CI use?
4. Does the W1 pact describe legacyStockLabel as actually needed by the consumer?
5. Did provider P2 verify pact W1 in that build?
6. Which verification results are attached to version P2?
7. Was can-i-deploy called for the right version and environment?

If pact W1 contains the field but **was not selected**, the bug lies in the selection policy/environment data. If pact W1 was selected and the verifier reported FAIL yet the pipeline still deployed, the bug lies in result/gate handling. If W1 was selected and PASSED yet the real consumer still fails, the contract may **not protect the required field/behavior** or the test fixture may be unrepresentative; that is a different scope.

**Avoid the reflex of loosening matching rules to make tests green.** First determine which pacts the provider is being asked to satisfy and why they belong in the support scope.

## 22. Selectors do not replace provider state

After selecting pacts, provider verification still has to run interactions **against the real implementation** with independent provider states:

~~~text
Pact checkout C1:
  given SKU-MISSING does not exist
  GET /api/stocks/SKU-MISSING -> 404

Pact checkout C2:
  given SKU-123 has sufficient stock
  POST /api/reservations -> 201
~~~

If selectors pick both C1 and C2, the provider must have fixtures for both the non-existent state and the in-stock state. A 404/201 mismatch can stem from a wrong fixture, wrong route, or breaking API change; do not infer results solely from selection policy.

In Java/Spring, use a dedicated test database/profile and idempotent state handlers independent of execution order; avoid touching production. **Different consumer versions may require different provider states**, so coverage expands when selectors pick genuinely different pacts.

## 23. Publishing results with the exact provider version

Once the verifier has run, CI must publish results with the **actual provider version that was tested**.

~~~properties
# Common system property examples; adjust according to Pact JVM version.
pact.verifier.publishResults=true
pact.provider.version=INVENTORY_COMMIT_SHA
pact.provider.branch=main
~~~

Several notes:

- The provider version should be an immutable, traceable commit/build.
- Do not share a single `latest` version across multiple builds with different code.
- Branch metadata must match the branch under test when using matchingBranch.
- Broker credentials must come from CI secrets; never put tokens in pacts/code.
- A publish failure differs from a verification failure: even if local JUnit passes, if the Broker has no result, **the deployment matrix still lacks evidence**.

Suppose provider P2 verifies pacts C1 and C2: the Broker receives verification attached to P2. When build P3 changes code, P3 must be verified or have appropriate compatibility evidence; **P2's PASS does not automatically carry over to P3**.

## 24. can-i-deploy is a deployment gate, not a consumer selector

**Consumer version selectors** answer the question: **“Which contracts must the provider verifier check?”**

**can-i-deploy** answers the question: **“Does the version about to be deployed have compatibility evidence with the relevant versions in the target environment?”**

Example command run in CI:

~~~bash
pact-broker can-i-deploy \
  --pacticipant inventory-service \
  --version "$INVENTORY_VERSION" \
  --to-environment production \
  --broker-base-url "$PACT_BROKER_URL"
~~~

This example is not executed in this lesson. For reliable results, CI/Broker must know which versions are actually deployed/released in the target environment; deployments must be recorded after rollout.

### Contrasting scenarios

| Scenario | Conclusion |
| --- | --- |
| Provider CI verifies mainBranch PASS, has not verified production consumer | Insufficient evidence to conclude production is safe. |
| Provider CI verifies deployedOrReleased PASS, new main branch not checked | Keeps in-use versions working, but misses incompatibility with upcoming consumer release. |
| Provider CI PASS, but publishing results failed | Broker may lack data to run can-i-deploy for this provider version. |
| can-i-deploy PASS for P2 production | Does not automatically prove P3 or other environments are safe. |
| Stale deployment record | Compatibility gate may rely on a version list that does not match reality. |

Relying only on green provider tests while ignoring version/environment is a deployment governance risk, even when selectors are chosen sensibly.

## 25. Distinguishing Pact and Spring Cloud Contract on contract selection

In **Pact**, consumer tests generate pacts per consumer/provider pair, the Broker manages versions, and **consumer version selectors** help provider verification download the contract set to test.

In **Spring Cloud Contract (SCC)**, the contract DSL is typically managed on the provider or a shared repository, and CI can generate provider tests/stubs and manage them as versioned artifacts. **SCC does not automatically use Pact Broker consumer version selectors** unless the team actively builds a custom integration mechanism.

| Topic | Pact Broker/provider verification | Spring Cloud Contract |
| --- | --- | --- |
| Contract source | Pacts from consumer versions. | Contract DSL managed per project/repository. |
| Contract selection | Consumer version selectors and Broker policies. | Selecting contract artifact/branch/version per build workflow. |
| Provider verification | Verifier runs pact interactions against real provider. | Generated provider tests run against DSL. |
| Versioning | Consumer versions, provider versions, verification results in Broker. | Contract/stub artifact versions and CI. |
| Deployment gate | can-i-deploy when Broker has sufficient data. | Compatibility check policy built by pipeline. |

WireMock stubs generated by SCC can support consumer integration tests, but **do not automatically prove** that pacts are being selected or verified by the Pact Broker. Both ecosystems share similar goals, yet their artifact/selection mechanisms differ.

## 26. Common failure matrix with consumer version selectors

| Symptom | Possible cause | Remediation |
| --- | --- | --- |
| Provider CI green, yet production consumer fails | Only selecting mainBranch/latest, omitting deployed consumer | Add deployedOrReleased, maintain deployment records. |
| Feature provider fails to load feature consumer pact | matchingBranch missing provider branch or branch names differ | Record metadata accurately, choose matching branch/fallback appropriately. |
| CI loads zero pacts | Wrong provider name, selectors, main branch, credentials | Inspect actually loaded versions/interactions, do not treat 0 as PASS. |
| Loads only checkout pact, missing warehouse-ui | Consumer filter too narrow | Review scope and active consumers using the provider. |
| CI verifies very old pact | Outdated tag, hardcoded branch | Fix policy/metadata, prefer real lifecycle data. |
| Provider CI red because unsupported new WIP pact | Pending/WIP policy not as expected | Review policy config; do not turn mismatch into a fake PASS. |
| Verification PASS, yet Broker lacks result | Publish disabled or missing provider version/token | Check publishing and version metadata. |
| can-i-deploy rejects despite local test PASS | Broker missing result, new pact, or inaccurate deployment records | Check version matrix and environment. |
| can-i-deploy PASS, yet rollout fails | Contract did not cover behavior or stale environment data | Check test coverage and deployment tracking. |
| Rolling back C1 breaks the app | P2 only supports C2, policy does not protect C1 | Expand rollback compatibility strategy intentionally. |

An incorrect selector **does not necessarily raise an exception**. More dangerously, it silently returns a smaller contract set than expected and makes provider CI green. Therefore, policy review and scope monitoring are just as valuable as testing matching rules themselves.

## 27. Practice exercise: selecting the consumer version set

A Pact Broker has the following data:

| Consumer | Version | Main branch? | Currently deployed/released? | Matching provider branch? |
| --- | --- | --- | --- | --- |
| checkout-service | C1 | No | Yes | No |
| checkout-service | C2 | Yes | No | No |
| checkout-service | C3 | No | No | Yes |
| warehouse-ui | W1 | No | Yes | No |
| warehouse-ui | W2 | Yes | No | No |
| shipping-service | S1 | Yes | No | No |

Provider **inventory-service P-feature** is on branch **feature/reservation-v2**.

### Exercise A: find the selected version set

1. Which versions does mainBranch alone select?
2. Which versions does deployedOrReleased alone select?
3. Which version does matchingBranch alone select?
4. Using all three selectors together selects the union of which versions?
5. If the policy also restricts consumer = checkout-service, which versions fall out of scope?

**Reference hints:** (1) C2, W2, S1. (2) C1, W1. (3) C3. (4) C1, C2, C3, W1, W2, S1 per the table assumptions. (5) W1, W2, and S1 are excluded from a checkout-only selector's scope.

### Exercise B: spotting false-green

Suppose P-feature removes legacyStockLabel. W1 uses that field while W2 does not. If the provider only verifies mainBranch and reports PASS, explain why production can still fail.

**Guided answer:** W1 is a deployed version, not included in the example's mainBranch selection. Because W1 has a pact protecting legacyStockLabel, the provider has not verified pact W1, so a PASS on the main set does not prove compatibility with W1.

### Exercise C: designing policies for two workflows

Write policies for:

- **Provider main:** protect deployed/released consumer versions and pacts on consumer main branches.
- **Provider feature:** additionally check the consumer matching branch while still protecting consumer versions in active use.

Explain which branch/deployment metadata must be published for the policy to work.

### Exercise D: metadata error

Checkout C1 is running in production, yet the Broker has no record-deployment. Why might deployedOrReleased fail to select C1? Would you fix **lifecycle data** or just add latest=true?

**Guidance:** Update the deployment/release recording mechanism and check the actual active version. Using latest alone does not solve identifying deployed consumers.

### Exercise E: can-i-deploy

Provider P2 has verified C1, C2, and W1, but has not verified pact W2 on main. P2 plans to deploy to production, where production only runs C1 and W1. Distinguish between:

- Evidence required for **provider CI policy**, which may also require consumer main.
- Evidence required for **deployment compatibility** according to the versions in production.

Do not answer with a single PASS/FAIL word without first determining the **organization's policy, target environment, and actual versions recorded by the Broker**.

## 28. Selector policy review checklist before CI adoption

- [ ] Identify which consumer apps actually use the provider.
- [ ] Identify consumer versions that must be protected across main, feature, and environments.
- [ ] Have accurate consumer main branch metadata in the Broker.
- [ ] Consumer pacts are published with traceable app version/branch.
- [ ] Provider version and branch are tied to the exact CI build.
- [ ] deployedOrReleased uses completely recorded deployment/release data.
- [ ] Do not assume deployedOrReleased means production-only unless an appropriate scope is applied.
- [ ] matchingBranch is supplied with the provider branch and has a policy when no matching branch exists.
- [ ] Do not treat latest/old tags as representative of all running consumers.
- [ ] Understand multiple selectors as a union of selection sets.
- [ ] Consumer filters do not accidentally exclude applications using the provider.
- [ ] Monitor the number of loaded/verified pacts and interactions.
- [ ] Handle the 0-pact condition explicitly; do not assume compatible by default.
- [ ] Treat Pending/WIP as complementary policies, not replacements for verification PASS.
- [ ] Provider states and test fixtures cover all selected interactions.
- [ ] Pact JVM/Broker versions support the chosen selectors and Pact Specification.
- [ ] Publishing verification results is enabled and attached to the right provider version.
- [ ] can-i-deploy is run for the appropriate target version/environment.
- [ ] Deploy/release records are updated after rollout.
- [ ] Backward compatibility and rollback policies are explicitly stated.

## 29. Summary

**Consumer version selectors do not alter the content of a pact; they decide which pacts are handed to the provider verifier to check.** This is a critical part of contract testing, because a verification PASS is only valid for the **contract set that was actually selected and executed**.

~~~text
Consumer CI publishes pact + version + branch
              |
              v
Pact Broker holds contract/version/deployment metadata
              |
              v
Consumer version selectors:
  mainBranch
  deployedOrReleased
  matchingBranch
  branch/tag per specific policy
              |
              v
Provider verifier downloads selected pacts
              |
              v
@State -> real HTTP provider -> match interactions
              |
              v
Publish verification result by provider version
              |
              v
can-i-deploy by target version and environment
~~~

Three core principles:

1. **Latest main does not mean deployed consumer.** Check both the main branch and active versions if policy requires backward compatibility.
2. **Matching branch does not automatically guarantee fallback or production coverage.** Provider branch metadata and explicit supplementary policies are needed.
3. **Selection, verification, and deployment gate are three distinct steps.** Select enough pacts, verify against the real provider, publish the right version, and only then evaluate deployment compatibility.

By combining the right selector policy with Pact Broker, provider-state fixtures, versioned verification results, and CI/CD, Java/Spring teams can catch breaking changes affecting active consumers before deployment, rather than trusting a green build with an unclear test scope.
