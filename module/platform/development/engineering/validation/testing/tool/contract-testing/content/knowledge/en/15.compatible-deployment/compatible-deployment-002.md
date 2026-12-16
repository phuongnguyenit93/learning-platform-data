# `can-i-deploy` and the Matrix of Versions That Will Actually Communicate

In a multi-service system, **a PASSing provider verification does not automatically mean that build can be deployed safely**. The result only states that *the tested provider version satisfies the verified Pact contents*. Before releasing, the remaining question is: **which application versions currently running or still supported in the target environment will the candidate version communicate with, and is there compatibility evidence for those pairs?**

**Pact Broker `can-i-deploy`** helps answer that question by using published Pacts, provider verification results, application versions, and deployment/release records. Rather than asking “is the latest build green?”, we evaluate **the compatibility matrix of the exact application versions involved in the planned deployment**.

This lesson belongs to the **Compatible Deployment** chapter in the practical contract testing module using Java/Spring, Pact, Pact Broker, and Spring Cloud Contract. We will build a concrete consumer–provider matrix, distinguish PASS/FAIL/missing evidence, design `can-i-deploy` commands and CI/CD pipelines, handle released mobile versions, rolling deployments, pending Pacts, and the boundaries of the “safe to deploy” conclusion.

## 1. Why Are “Green Provider Tests” Still Not Enough?

Suppose `order-service` provides an HTTP API for:

- `checkout-web`, a centrally deployed web application.
- `checkout-mobile`, a mobile application with multiple versions still used by customers.
- `admin-console`, an administration tool running in production.

The provider team is preparing to replace `order-service P51` with `P52`. In CI, `P52` successfully verifies the latest Pact of `checkout-web` on the `main` branch. However, production is running an older version of `checkout-web`, and mobile `M14` still requires the `orderId` field that `P52` just removed.

At that point we have:

```text
P52 + latest checkout-web Pact on main: PASS
P52 + supported checkout-mobile M14 Pact: FAIL

Conclusion:
  "Provider CI has a PASSing test"             -> TRUE
  "P52 is safe to deploy to production"        -> CANNOT BE CONCLUDED
```

The issue is not just writing enough tests, but **selecting the right active contracts and linking results to the versions that will actually interact**.

## 2. “Versions” to Distinguish Before Building the Matrix

| Information type | Example | Role |
|---|---|---|
| **Consumer application version** | `checkout-web C24` | Client version that generated the Pact and may be calling the API |
| **Provider application version** | `order-service P52` | Provider version being verified and considered for deployment |
| **Pact content** | Contract A: requires `orderId` and `status` | Interaction details and matching rules of a consumer |
| **Verification result** | `P52` against Contract A: FAIL | Evidence of whether a provider version satisfies a Pact content |
| **Deployment** | `checkout-web C24` is in `production` | Version currently recorded as running in an environment |
| **Release** | `checkout-mobile M14` still supported | Distributed version that still requires provider compatibility |
| **Branch** | `main`, `release/2.x` | Development branch used to find Pacts or report metadata, not an immutable build |
| **Environment** | `staging`, `production` | Scope of versions running or intended to run together |

**Pact Specification V3/V4** is the Pact file format version; it **does not** replace the application version when calling `can-i-deploy`. Likewise, `latest` or branch name `main` is insufficient to uniquely identify the binary to be released.

Each version should have a stable identifier, such as a commit SHA, immutable build/artifact version ID, or appropriate digest. If build P52 was verified, the pipeline must continue using **that exact P52** when evaluating compatibility, deploying, and recording the deployment.

## 3. What Does the “Matrix of Versions That Will Actually Communicate” Look Like?

Suppose the system currently records the following versions:

| Application | Version | Status | Likely to communicate with order-service? |
|---|---|---|---|
| `checkout-web` | `C24` | Deployed in production | Yes |
| `checkout-mobile` | `M14` | Released, still supported | Yes |
| `checkout-mobile` | `M15` | Released, still supported | Yes |
| `admin-console` | `A7` | Deployed in production | Yes |
| `checkout-web` | `C25` | Only on main branch, not deployed | Possibly in the future; not a current production consumer |

The provider team wants to promote `order-service P52` to production. The **pairs that actually need evidence**, within the example scope, are:

| Active consumer version | Required Pact | `order-service P51` | `order-service P52` |
|---|---|---|---|
| `checkout-web C24` | Pact A: `GET /orders` | PASS | PASS |
| `checkout-mobile M14` | Pact B: requires `orderId` | PASS | **FAIL** |
| `checkout-mobile M15` | Pact C: reads new `status` | PASS | PASS |
| `admin-console A7` | Pact D: cancel order | PASS | **No result yet** |

This is an **illustrative matrix**, not real data from a Broker. From it:

- `P51` has PASS evidence against the four Pact contents in the table.
- `P52` is **incompatible** with mobile M14's Pact B.
- `P52` **lacks evidence** for admin A7's Pact D; PASS must not be inferred.
- A result for `P52` against `C25` on main, if any, **does not replace** evidence for the active `C24` or `M14`.

**Core point:** a row is *a communication requirement actively used by a consumer version*. A column is *a specific provider version*. Matrix cells rely on **verification evidence for the corresponding contract content**, not on whether version numbers are higher or lower.

## 4. The Matrix Is Not a Cartesian Product of All Services

Not every application in a system communicates directly with every other application. The matrix makes sense when describing **known consumer → provider relationships that have contracts**.

```mermaid
flowchart LR
    W[checkout-web C24] -->|Pact A| O[order-service P52]
    M1[checkout-mobile M14] -->|Pact B| O
    M2[checkout-mobile M15] -->|Pact C| O
    AD[admin-console A7] -->|Pact D| O
    O -->|Another Pact if order is a consumer| I[inventory-service I8]
```

In the example, there is no need to verify `checkout-web` against `inventory-service` if the two applications have no direct contract relationship; however, if `order-service` is also a **consumer of inventory-service**, changing `order-service` could affect downstream as well. In that case, additional related contract relationships must be evaluated according to the system's deployment strategy.

The Broker builds relationships based on **published Pacts and records**. If a real HTTP/message flow has not yet been described as a Pact, it may not appear in the matrix. Therefore, a deploy-allowed response **is only meaningful within the scope of modeled communication and sufficiently fresh Broker data**.

## 5. What Does `can-i-deploy` Actually Do?

Conceptually, `can-i-deploy` answers:

> Given application version X intended for deployment or release into environment Y, do the relevant partner application versions in Y have compatible contract evidence with X?

To answer, Pact Broker needs to know:

1. **Candidate version**: e.g., `order-service P52`.
2. **Target environment or specific partner versions**: e.g., `production`.
3. **Pact interactions/content** published by relevant consumer versions.
4. **Provider verification results** attached to the appropriate provider version.
5. **Deployment/release records** accurate enough to identify which versions are running or still in use.

`can-i-deploy` **does not run the Spring application**, does not set up provider states, and does not send HTTP requests itself. It **queries, aggregates, and evaluates evidence** previously published by pipelines.

```mermaid
flowchart TD
    A[Candidate order-service P52] --> B[Pact Broker can-i-deploy]
    C[Production deployments / supported releases] --> B
    D[Pact content + verification results] --> B
    B --> E{Sufficient compatibility evidence?}
    E -->|Yes| F[Allow proceeding with deploy policy]
    E -->|Incompatible| G[Block: has FAIL]
    E -->|Insufficient evidence| H[Block or wait for verification]
```

### Three States to Distinguish

| Observed state | Meaning | Proper action |
|---|---|---|
| **Compatible / YES** | Required evidence exists for the evaluated relationships and versions | May continue to other release gates |
| **Incompatible / NO** | Relevant incompatible result exists | Fix provider or consumer, re-verify, and publish new results |
| **Unknown / missing evidence** | Missing verification result or required relationship/version info | Run appropriate tests, publish evidence, or fix deployment/release tracking |

These are **logical situations**; actual status names, messages, and exit codes depend on the Broker CLI/API version. CI must be designed around the principle of **fail-closed when required evidence is missing**. An “unknown” answer does not equal “no problem”.

## 6. What Data Makes Up a PASS Cell in the Matrix?

A cell `P52 × Pact A = PASS` is only trustworthy when:

- The consumer test generated **Pact A from the real client/handler** and published it under the exact consumer application version.
- Provider verification downloaded Pact A or its corresponding content from the Broker and ran against the **real order-service P52** with proper provider states/fixtures.
- The verifier checked status, headers, body, and matching rules—not just a hand-crafted stub.
- The verification result was successfully published to **the right Broker**, tagged with **provider version P52**.
- The Broker has sufficient information to associate the Pact content with the consumer version under evaluation.

Two consumer versions may produce **the same Pact content**. The Broker can leverage content-based association so it does not treat them as two behaviorally different contracts. However, application versions and deployed/released states remain separate metadata; **seeing a single Pact file does not imply only one consumer version is using it**.

A PASS result for **P51** does not automatically prove **P52** PASSes. Similarly, a PASS result for P52 against **the latest Pact** does not automatically answer compatibility with an older Pact still used by client M14.

## 7. Distinguishing Deployed, Released, and Latest on Main

To determine the rows in the matrix, three states must be separated:

| Version type | Meaning | Example | When to consider? |
|---|---|---|---|
| **Deployed** | Version currently running in an environment recorded by the Broker | `checkout-web C24` in production | When checking if a deployment could affect this version |
| **Released** | Version distributed externally and still requiring support | `checkout-mobile M14` | When the version may continue calling the backend despite newer versions existing |
| **Latest on main** | Latest version/Pact on the main development branch | Undeployed `checkout-web C25` | When needing early detection of future requirements; does not replace running versions |

For web/backend services, pipelines typically **record deployment** after a successful deploy. For mobile/desktop/SDKs, pipelines or release processes **record release** and later **end support** when the version genuinely no longer needs protection. A mobile version M14 can remain active long after M15 is released.

Selecting only `mainBranch` during provider verification risks missing M14. Selecting only `deployedOrReleased` without pulling future Pacts may miss early detection of new contracts on main. **Both selector groups serve complementary goals; neither replaces the other.**

## 8. Recording Environments So the Broker Understands Deployment Reality

The Broker cannot directly observe versions running in Kubernetes, VMs, App Stores, or client devices. CI/CD or release automation must publish accurate lifecycle events.

**Illustrative** Pact Broker CLI command examples:

```bash
# After checkout-web C24 deploys successfully:
pact-broker record-deployment \
  --pacticipant checkout-web \
  --version C24 \
  --environment production

# When mobile M14 is released and needs ongoing support:
pact-broker record-release \
  --pacticipant checkout-mobile \
  --version M14 \
  --environment production

# When mobile M14 is officially end-of-support:
pact-broker record-support-ended \
  --pacticipant checkout-mobile \
  --version M14 \
  --environment production
```

These commands have not been executed, and syntax/options must be checked against the **Pact Broker CLI/Broker version** used by your organization. Secure Broker authentication, intentional environment definitions, and the exact **application version that published the Pact** must be used.

**Never record a deployment before the actual deployment completes.** If a deployment fails yet the Broker was already updated to say P52 is running in production, subsequent matrix calculations may look up the wrong partner version. After a deployment succeeds, record the version actually rolled out; if a rollback occurs, update deployment tracking back to reflect the current state.

### Released Does Not Automatically Expire When a New Version Appears

Releasing M15 does not mean M14 has vanished from customer devices. As long as M14 remains supported, M14's contract still needs consideration. Only record `record-support-ended` in line with product policy and actual usage data—do not perform this operation merely to "clear" a FAIL row from the matrix.

## 9. Selecting Pacts When Running Provider Verification

Before querying `can-i-deploy`, provider CI usually selects Pacts to verify. A common strategy is fetching Pacts of **deployed or released consumer versions**, supplemented by Pacts on the main branch for early change detection.

Conceptual representation of selectors:

```json
{
  "consumerVersionSelectors": [
    { "deployedOrReleased": true },
    { "mainBranch": true }
  ]
}
```

This is a **conceptual/configuration-level** example, not a complete payload applicable to every API or SDK version. When using supported mechanisms properly, selectors take the **union of Pacts** matching each condition, rather than requiring a single version to be both deployed and latest on main.

This selection answers *“does the new provider version satisfy current and upcoming requirements?”*. Meanwhile, `can-i-deploy --to-environment production` focuses on **the required relationships of the target environment** according to Broker data; that is a question with a different scope.

If provider CI selects zero Pacts because deployments were not recorded, the token lacks permissions, consumers have not published, or selectors are wrong, it must **report missing coverage**. A test suite running **0 interactions** provides no evidence that the provider is compatible with production.

## 10. Spring Boot and Pact JUnit 5 Example Before the `can-i-deploy` Step

Provider `order-service` can use Pact JVM JUnit 5 to verify contracts from the Broker. Spring Boot skeleton:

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

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@Provider("order-service")
@PactBroker(
    url = "https://broker.example.invalid",
    consumerVersionSelectors = {
        @VersionSelector(deployedOrReleased = "true"),
        @VersionSelector(mainBranch = "true")
    },
    enablePendingPacts = "true"
)
class OrderProviderContractTest {

    @LocalServerPort
    int port;

    @BeforeEach
    void setTarget(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @State("order O-700 exists")
    void existingOrder() {
        // Prepare order O-700 via fixture/repository in test DB.
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verify(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
```

**This is a skeleton explaining the flow, not an immediately runnable test class.** Spring test fixtures, database, Pact JVM dependencies, and Broker security configurations must be added. `example.invalid` is an illustrative domain; it is unreachable. Selector annotation/property names and pending enablement syntax depend on **the supported Pact JVM/Broker version**; verify against project versions. Ensure `@State` actually prepares data before the HTTP request; do not leave empty methods with comments in a real project.

Key takeaways here:

- `@Provider("order-service")` is the **service's** pacticipant name, not a provider version.
- `@PactBroker` selects Pacts from the proper source and selectors.
- `@State` prepares preconditions needed for each interaction.
- `HttpTestTarget` points to the **real Spring provider**, not a mock of `order-service` itself.
- `@TestTemplate` executes the verifier and compares contract content.

After the test run, results must be **published under version P52** (the exact build under test) so `can-i-deploy` has accurate data for P52.

## 11. Publishing Verification Results Under the Exact Provider Version

In supported Pact JVM versions, JVM system properties commonly used in provider CI are:

```text
pact.verifier.publishResults = true
pact.provider.version        = P52
pact.provider.branch         = main
```

`P52` here is an illustrative identifier for the artifact/commit verified; `main` is just branch metadata. In real projects, CI derives the provider version from **the checked-out commit or immutable artifact**, never re-reading branch HEAD after build/test because the branch can advance.

Illustrative Maven configuration intent:

```bash
mvn -B test \
  -Dtest=OrderProviderContractTest \
  -Dpact.verifier.publishResults=true \
  -Dpact.provider.version="$PROVIDER_VERSION" \
  -Dpact.provider.branch="$PROVIDER_BRANCH"
```

This command is illustrative only and was not executed in this lesson; quoting/environment variables depend on the shell and CI runner. In Gradle, system properties must be forwarded to **the JVM running the Pact provider tests**, rather than only setting environment variables in the build orchestrator and assuming the Pact verifier receives them. Broker tokens should be stored in a CI secret manager, not hard-coded into source code/logs.

A verification PASS locally that **has not been published to the Broker** cannot substitute for the evidence record required by `can-i-deploy`. A PASS result published under **P51** is not evidence for **P52** either.

## 12. Calling `can-i-deploy` at the Right Point in the Pipeline

Once verification results are on the Broker and the pipeline prepares to deploy P52 to production, Pact Broker CLI can be used:

```bash
pact-broker can-i-deploy \
  --pacticipant order-service \
  --version "$PROVIDER_VERSION" \
  --to-environment production
```

`PROVIDER_VERSION` must be **the version of the exact artifact about to be deployed**. This is an **example command**; before applying it, check the Pact Broker CLI version, authentication, and actual environment names used by the organization.

Recommended workflow at a functional level:

```text
1. Consumers C24/M14/M15/A7 have Pacts and deployment/release records.
2. Provider CI builds order-service P52 from an immutable commit.
3. Provider verifier reads active Pacts and runs HTTP tests.
4. Publish verification results under provider version P52.
5. If verification scope is insufficient or results are missing, investigate.
6. Call can-i-deploy(order-service, P52, production).
7. Only when the compatibility gate and other release checks PASS:
      deploy that exact artifact P52.
8. After P52 deploys genuinely successfully:
      record-deployment(order-service, P52, production).
```

Example command to record deployment after success:

```bash
pact-broker record-deployment \
  --pacticipant order-service \
  --version "$PROVIDER_VERSION" \
  --environment production
```

**Do not reverse the order:** `record-deployment` must not be used as an “about to deploy” prediction step to make the matrix look complete. If the gate lacks evidence, run/publish verification or fix input data—do not fabricate deployment records.

### Why Must the Same Version Be Used Everywhere?

```text
Build artifact version       : P52
Published verifier result    : P52
Can-I-Deploy candidate       : P52
Actual deployed version      : P52
Recorded deployment version  : P52
```

If one line says P51 or P53, the chain of evidence is broken. A deploy job pulling the `latest` image tag may fetch a binary different from the verified binary; always use the immutable artifact digest/tag that the pipeline built and tested.

## 13. Analyzing YES, FAIL, and UNKNOWN Scenarios

### Scenario A — All active pairs PASS

Suppose provider P53 has been fixed to satisfy M14, and Pacts A/B/C/D all have PASS results against P53. Deployment/release records are complete, with no crucial Pacts missing.

When evaluating P53 for production, the Broker has grounds to return a **compatible** result within the scope of the evaluated data and pairs. The pipeline still needs to run security/migration/integration tests, but the contract gate can proceed.

### Scenario B — A pair FAILs

Provider P52 removed `orderId`, but `checkout-mobile M14` still needs that field. `P52 × Pact M14 = FAIL`. This is not “M14 is old so ignore it”; as long as M14 remains supported, the new provider must respect that requirement.

Options are **fixing P52 to support M14**, releasing a compatible consumer change, or executing a valid end-of-support procedure for M14. **Do not delete Pacts, manually alter results, or record support-ended ahead of reality** to turn FAIL into YES.

### Scenario C — Missing result

`admin-console A7` is in production, yet `P52 × Pact D` has not been verified, or the provider result was uploaded to a different Broker. In that case, compatibility cannot be declared.

Investigate: was Pact D published and selected; did the verifier execute the interaction; is the result attached to the exact P52; is deployment information accurate? **“Missing result” differs from “provider returned wrong response”**; the remediation differs as well.

## 14. Do Pending and WIP Pacts Change the Deployment Gate Result?

Pact Broker includes mechanisms to support change coordination such as **pending** and **WIP**:

- **Pending Pact**: when a consumer introduces a new requirement that the provider has never successfully verified within the relevant scope, a provider verification FAIL can be configured **not to turn the build red immediately** in certain cases. However, the FAIL is still recorded as **not yet compatible**.
- **WIP Pact**: allows additionally selecting work-in-progress Pacts under Broker/Verifier conditions, helping providers get early checks on new requirements. It does not imply the consumer is deployed or released.

For example, `checkout-web C25` is not yet deployed, and its new Pact requires `deliveryWindow`. Provider P52 verifies Pact C25 as FAIL, yet via pending semantics CI continues; production Pact C24 remains PASS. This keeps development teams from being continuously blocked by future changes, **but does not allow C25 to deploy** while that version pair still lacks compatibility evidence.

**Three signals must be kept separate:**

1. **Verification result:** PASS or FAIL for an interaction/Pact.
2. **Provider CI exit status:** may be governed by a pending policy.
3. **`can-i-deploy` decision:** whether sufficient compatibility evidence exists for the versions that will actually run together.

Never use “build green despite pending FAIL” as evidence that all deployments are safe.

## 15. The Matrix Changes by Environment and Over Time

A `can-i-deploy` result for **production** is not necessarily the same as for **staging**:

| Environment | Illustrative consumer versions | Meaning |
|---|---|---|
| `staging` | `checkout-web C25`, `admin-console A8` | Can check new requirements |
| `production` | `checkout-web C24`, `admin-console A7`, mobile `M14/M15` | Must protect versions currently in use/supported |

Therefore, querying `can-i-deploy(order-service, P52, staging)` and `can-i-deploy(order-service, P52, production)` may yield different outcomes. P52 passing staging does not itself prove it satisfies mobile M14 still running against production.

### The Matrix Also Changes Over Time

Suppose `can-i-deploy` is called at 10:00 and returns YES; at 10:10 a new consumer is deployed before the provider deploys, or a new mobile release appears. **The set of versions that will actually communicate has changed**. Hence, call the gate **close to deployment time**, relying on current Broker records and a clear deployment coordination process, rather than reusing stale results indefinitely.

If multiple teams deploy concurrently, design proper coordination/serialization mechanisms. `can-i-deploy` does not create a “lock” preventing all other applications from deploying between check time and deploy time.

## 16. Mobile Releases, Rolling Updates, and Coexisting Versions

### Mobile: Multiple versions remain supported

Suppose M14 and M15 are both released and still have active users. Checking only M15's Pact because it is “latest” leaves out part of the required compatibility. Consistently store **record-release** and **record-support-ended** aligned with support policy. Offline clients, long-lived installations, or varying distribution channels can make compatibility windows much longer than a web release lifecycle.

### Rolling/blue-green: Multiple web/backend versions operate simultaneously

During a rolling deployment `checkout-web C24 → C25`, some instances may continue serving requests under C24. If tracking only records C25 and assumes C24 disappeared while C24 still receives traffic, the matrix may **miss a communicating pair**. Organize rollouts and update deployment records according to Broker capabilities and actual topology.

For provider `order-service P51 → P52`, deployment can also cause **P51 and P52 to serve traffic simultaneously** for a period. Safety conditions may then require considering **both provider versions** against coexisting consumer versions, rather than looking solely at P52 as if rollout were already complete.

**No tool automatically infers all traffic paths if deployment/route architecture is not reflected in the data fed to the gate.** Defining clear compatibility goals by environment and rollout progress is an architecture/CI/CD responsibility.

## 17. Case Where `order-service` Is Both Provider and Consumer

An application can provide APIs to checkout while simultaneously calling inventory APIs:

```text
checkout-web C24  ->  order-service P52  ->  inventory-service I8
   consumer            provider+consumer       provider
```

When deploying P52, pay attention to two boundaries:

1. **Checkout → Order:** Does P52 satisfy the Pacts of running checkout versions?
2. **Order → Inventory:** Does P52, in its consumer role, have requirements compatible with the running inventory version?

Each boundary can have its own Pacts and verification results. `can-i-deploy` relies on Pact relationships known to the Broker to evaluate compatibility of the candidate version with related participants in the target environment. If inventory lacks proper Pacts or deployment records, the whole chain must not be assumed safe solely from a PASS at the Checkout → Order boundary.

For event/message contracts, body/metadata compatibility also does not prove ordering, delivery, ack, or exactly-once runtime behavior. Integration/failure tests are still needed for infrastructure guarantees.

## 18. What `can-i-deploy` Does Not Prove

A YES result is valuable, but has bounded scope:

| Aspect to protect | How Pact/`can-i-deploy` helps | Additional checks |
|---|---|---|
| Request/response compatibility | Evaluates based on verified Pacts and active versions | Integration/E2E tests for flows without Pacts |
| All endpoints/APIs unchanged | **No**, only contracted interactions | API regression and coverage review |
| Safe database migration | No | Migrations, rollbacks, and real data |
| Accurate auth/permissions in production | Only within Pact scope if described and set up | Security, config, smoke tests |
| High load and latency | No | Performance/load testing |
| Message delivery, retry, ordering | Not through Pact content alone | Broker integration/failure tests |
| Safe rolling deployment | Only per recorded version/relationship data | Rollout checks and traffic observation |
| No consumers outside Pact system | Cannot self-discover | Consumer inventory and observability |

If a service has a “shadow consumer” that has not published a Pact, the Broker will lack a corresponding matrix row. A YES is not a promise that **all users and all production configurations** are compatible.

Therefore, treat `can-i-deploy` as a **contract compatibility gate**, one of multiple gates in the release process.

## 19. Anti-Patterns and Diagnostic Procedure

| Symptom or anti-pattern | Common cause | Fix |
|---|---|---|
| `can-i-deploy` reports unknown despite passing provider tests | Result not published, wrong provider version, or Pact not selected | Check Broker verification records by exact version |
| Gate YES but production fails for old consumer | Old consumer did not publish Pact or missing deployment/release record | Add data and coverage; do not merely tweak selectors |
| Checking only latest on `main` | Active C24/M14 ignored | Record deployments/releases, select the right active version set |
| Using `latest` as candidate version | Does not represent an immutable binary | Use commit SHA/artifact identity |
| Verify P52, deploy P53 | Gate applied to wrong artifact | Keep identical version from build to deploy |
| Pending FAIL yet job stays green | Pending policy does not fail build | Inspect actual results, call deployment gate on proper pairs |
| `0 interactions` yet marked “verification PASS” | Wrong selector or consumer not published | Check discovery and fail when expected coverage is empty |
| Mobile M14 still supported yet absent from matrix | `record-support-ended` called too early | Align release tracking workflow with reality |
| New C25 deployed yet Broker still shows C24 | Job forgot `record-deployment` after success | Update deployment tracking with exact version |
| CI publishes results to a different Broker | Inconsistent environment URLs/tokens | Align source of Pacts and verification results |
| Staging gate used as production gate | Target environment has different partner versions | Call `can-i-deploy` with the exact target environment |
| Provider has unmodeled downstream contract | Matrix missing a real boundary | Add Pact for that consumer–provider relationship |

Investigation procedure should proceed in order:

1. **What is the candidate version?** Compare checkout commit, image digest, and CLI arguments.
2. **Which app versions are in the environment?** Reconcile deployment/release tracking against reality.
3. **Which Pacts are published?** Do active consumer versions have corresponding Pacts?
4. **Which results are published?** Is there a record matching the exact provider version and Pact content?
5. **PASS, FAIL, or UNKNOWN?** Never lump “missing data” into an API bug.
6. **Are there pending/WIP policies or special rollouts?** Separate CI build status from compatibility status.

## 20. Relationship to Spring Cloud Contract

In **Pact**, consumer tests create Pacts, Pact Broker stores version relationships and verification results, and `can-i-deploy` uses this data to evaluate versions intended to run together.

**Spring Cloud Contract** typically uses a contract DSL to generate provider tests and versioned stub artifacts in a build/artifact repository. It does not automatically implement the Pact Broker matrix just because it belongs to the “contract testing” category; if a deployment gate based on active consumer/provider versions is desired, the organization must maintain an equivalent compatibility tracking workflow or combine tools deliberately.

Common ground: **never deploy a binary different from the verified one**, and a single latest stub/contract is insufficient to prove all old consumers remain supported. Difference: `can-i-deploy` is a workflow driven by Pact Broker data, not a generic name for all contract testing mechanisms.

## 21. Scenario Exercises to Test Understanding

**Scenario 1.** P52 PASSes against Pact C25 on `main` but FAILs against M14 which is still released. Should P52 be deployed to production?

*Hint:* It must not be treated as compatible; M14 is still an active consumer. Either fix compatibility or follow the formal end-of-support process, then re-verify the exact version.

**Scenario 2.** P53 verified the Pacts of all production consumers, but results exist only in JUnit logs and the Broker has not received them. Will `can-i-deploy` have grounds to return YES?

*Hint:* Not necessarily; results must be published tied to the exact P53 and relevant Pacts. A local PASS log is not evidence present on the Broker.

**Scenario 3.** `can-i-deploy` returns YES for P53 into staging. Can that exact result be reused for production without calling it again?

*Hint:* It should not; production may have a different set of partners and changes over time. Always evaluate the exact target environment, exact version, and current data.

**Scenario 4.** During a rolling deploy, half of `checkout-web` still runs C24 while tracking has already switched to C25. What risk does the matrix face?

*Hint:* Missing C24 which still serves traffic. Properly model the coexistence phase and conduct the rollout according to Broker/CI support policies.

**Scenario 5.** The verifier got a FAIL result for a new Pact on main, yet CI did not go red thanks to pending. Should `can-i-deploy` be interpreted as PASS for that soon-to-be-deployed consumer?

*Hint:* No. Pending is a mechanism controlling the impact of verification failures on builds, not a conversion of an incompatible pair into compatible.

## 22. Pre-Deployment Gate Checklist

- [ ] Identify **the exact application version/artifact** considered for deployment; never use `latest` or branch name as version.
- [ ] List consumer/provider versions **that will actually operate together** in the target environment.
- [ ] Consumer Pacts were generated from real code and published under exact consumer application versions.
- [ ] Deployed/released versions are accurately recorded by the Broker; supported mobile versions are not omitted.
- [ ] Provider verifier ran the relevant Pacts against the **real Spring provider** with isolated provider states.
- [ ] Number of verified Pacts/interactions aligns with expected coverage; do not accept `0 tests` as sufficient evidence.
- [ ] PASS/FAIL verification results were published to **the right Broker**, under **the exact provider version**.
- [ ] Real FAILs, pending results, and missing-evidence cases are distinguished.
- [ ] `can-i-deploy` uses **the same candidate version** as the artifact to be deployed.
- [ ] The environment passed to `can-i-deploy` is **the target environment**, not another environment.
- [ ] When environments/consumer versions change between check and deploy, the pipeline policy includes a re-evaluation step.
- [ ] For rolling/blue-green deploys, coexisting old–new versions are accounted for where needed.
- [ ] For released mobile/SDKs, `record-support-ended` is only executed when support is genuinely no longer required.
- [ ] Critical API/message relationships are modeled as Pacts; boundaries outside the contract gate are clearly known.
- [ ] Necessary security, migration, resilience, and integration gates still run.
- [ ] After a successful deploy, `record-deployment`/`release` is called with the exact version so the Broker has data for subsequent evaluations.

**Conclusion:** `can-i-deploy` does not ask *“is the latest build green?”*—it asks *“does this specific application version have compatibility evidence with the partner versions that will actually communicate in the target environment?”*. The matrix is valuable when **Pacts are published under exact consumer versions**, **provider verifications attach to exact provider versions**, **deployment/release tracking reflects reality**, and **every case of missing evidence is handled transparently**. Combining this with other CI/CD gates enables Java/Spring teams to release independently across services while substantially reducing the risk of breaking changes caused by deploying mismatched version pairs.
