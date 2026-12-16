# Publishing Verification Results Attached to the Exact Provider Version

In contract testing, running **Pact provider verification** successfully locally or in CI produces only the outcome of **one test execution**. For other teams and deployment gates to know which provider version is compatible with consumer contracts, you must **publish the verification result to Pact Broker and attach it to the exact provider version**.

Common mistakes include using a generic name like `latest` or `main` as the provider version, forgetting to enable publishing, or running tests on commit A while publishing the result under commit B's version. The dashboard may then look "green," yet the compatibility evidence no longer corresponds to the software slated for deployment.

This lesson belongs to the **Pact Broker** chapter of Java/Spring contract testing practice with Pact, Pact Broker, and Spring Cloud Contract. You will learn what a verification record in the Broker represents, how to configure Pact JVM/JUnit 5 to publish results, how to derive and pass the provider version in CI/CD, distinguish branches from versions, handle pending/WIP Pacts, and use results cautiously at release gates.

## 1. Publishing a Pact and Publishing Verification Results Are Two Different Things

The Pact ecosystem has two flows of information:

1. **Consumer publishes Pact:** a version of `checkout-app` runs consumer tests with the Pact mock server, produces a Pact file describing requests/responses it needs from `order-service`, and publishes the Pact attached to the **consumer version**.
2. **Provider publishes verification result:** a version of `order-service` fetches selected Pacts, starts the real provider, verifies each interaction, and publishes the result attached to the **provider version**.

```mermaid
flowchart TD
    A[checkout-app commit C1] --> B[Consumer Pact tests]
    B --> C[Pact Broker: Pact + consumer version C1]
    D[order-service commit P1] --> E[Provider verification on P1 code]
    C --> E
    E --> F[Broker: verification result + provider version P1]
    F --> G[Check version compatibility]
    G --> H[Deploy decision]
```

| Object | Who creates it? | Attached to what info? | Used for what? |
|---|---|---|---|
| **Pact** | Consumer test | Consumer name, provider, **consumer version**, contract content | Expresses communication needs of a consumer version |
| **Verification result** | Provider verifier | Specific verified Pact, provider name, **provider version**, PASS/FAIL and metadata | Records which contracts a provider version satisfied |
| **Deployment/release record** | Deployment pipeline | Application, version, environment | Tells Broker which version runs or will run in that environment |
| **Compatibility decision** | Deployment tool/policy | Relevant versions and results | Decides whether a candidate pair has compatibility evidence |

**Do not equate:** `Provider verification PASS` does not mean `Pact was published`, and `Pact is in Broker` does not mean a verification result exists for the current provider version. **Verified**, **result published**, and **deployed** are three distinct states.

## 2. Provider Version Must Identify the Exact Code or Artifact Verified

Suppose the `order-service` team has two builds:

| Provider build | Git commit | Change | Verify checkout Pact result |
|---|---|---|---|
| `P1` | `8ac41e9` | `GET /orders/{id}` returns `200` per contract | PASS |
| `P2` | `d52b7f0` | Renames response `orderId` to `id` | FAIL |

If both jobs publish with `providerVersion = "latest"`, Broker readers cannot easily tell which binary the result belongs to. In another case, a job runs `P1`'s code yet attaches version `d52b7f0`: the Broker receives a PASS result misattributed to `P2`, creating a false signal for release.

**Core rule:** the published provider version must be **the identifier of the exact application version tested**, and must be used consistently when building artifacts, publishing results, and recording deployments.

In CI/CD, a simple approach is to use the **commit SHA** when builds are reproducible and each version corresponds to a fixed source revision. If the same commit can yield materially different artifacts due to dependencies, configs, or build variants, you may need a version combining build ID or artifact digest to distinguish them; what matters is that **one version must never be ambiguous across binaries with different behavior**.

### Distinguishing Version From Branch and Environment

| Field | Example | Role |
|---|---|---|
| **Provider name** | `order-service` | Identifies the provider service |
| **Provider version** | `8ac41e9d...` or release artifact `2.8.4+build.51` | Identifies the verified provider version |
| **Provider branch** | `main`, `release/2.8` | Source branch metadata so Broker understands development stream |
| **Deployment environment** | `test`, `staging`, `production` | Where the version runs or is considered for deployment |
| **Consumer version** | `c7f33a1...` | Version of the application that generated the Pact |

**A branch is not a version**: `main` can point to a new commit every day. **An environment is not a version**: production may currently run `P1` while preparing to swap to `P2`. Never use `"production"` or `"main"` as a provider version merely because they are easy to read.

## 3. Pact Broker Stores Compatibility Relationships by Exact Contract Content

A verification result means roughly:

> Provider `order-service` version `P1` was verified against **the consumer's relevant Pact content** and achieved PASS at a specific test run.

A Pact content can be shared across multiple consumer versions if the contract does not change; the Broker can reuse relevant info per the content/version semantics it supports. Still, never oversimplify that into "P1 is compatible with every version of checkout" just because one Pact passed.

Example:

| Consumer | Consumer version | Required Pact | Provider version | Result |
|---|---|---|---|---|
| `checkout-app` | `C1` | `GET /orders`, `POST /orders` | `P1` | PASS |
| `checkout-app` | `C2` | Adds required field in response | `P1` | FAIL |
| `admin-console` | `A1` | `DELETE /orders/{id}` | `P1` | Not yet verified |
| `checkout-app` | `C2` | Same Pact as above | `P2` | PASS after provider fix |

From this table, you cannot conclude `P1` is safe for `C2` or `A1`. Publishing with exact versions keeps **mismatches, missing verifications, and passing results** clearly separated. That is the basis of pre-deploy compatibility checks.

### "No Result" Differs From "PASS" and From "FAIL"

- **PASS:** relevant interactions were executed and met matchers in a valid verification run.
- **FAIL:** a verification ran, yet the provider failed one or more interactions or an execution error prevented passing; inspect the cause.
- **Not verified / missing data:** no matching evidence for the needed version and Pact. Never infer PASS from a data gap.

For a pipeline loading **0 Pacts or running 0 interactions**, a successful exit code creates no useful compatibility evidence for the intended scope. CI should assert the count of selected and executed contracts/interactions.

## 4. Standard Workflow: Test → Publish → Evaluate Deployment

A clear workflow for `order-service` includes:

```mermaid
flowchart TD
    A[CI checks out exact provider commit] --> B[Build artifact / determine provider version]
    B --> C[Start Spring provider and test database]
    C --> D[Select Pacts from same Pact Broker]
    D --> E[Run Pact provider verification]
    E --> F{Sufficient interactions executed?}
    F -->|No| X[Fail / investigate missing contracts]
    F -->|Yes| G[Publish result with exact provider version]
    G --> H[Verify result appears in Broker]
    H --> I[can-i-deploy for target version/environment]
    I --> J{Allowed to deploy?}
    J -->|Yes| K[Deploy the exact verified artifact]
    J -->|No| L[Stop and investigate]
```

In practice, **a FAIL verification run should also be recorded on the Broker** when publishing is configured properly, so all parties see the incompatibility. That does not mean permission to deploy: the pipeline can turn red or apply separate pending rules. Separate:

1. **Recording actual results** (PASS/FAIL) to the Broker.
2. **Release authorization decisions** based on results, versions, and policies.

Publishing only on PASS leaves the system blind to breaking changes, making cross-team coordination between consumer and provider difficult.

## 5. Pact JVM JUnit 5 Example on a Spring Boot Provider

A provider verification class typically loads Pacts from the Broker, sets an HTTP target to the real Spring app, and registers provider states:

```java
import au.com.dius.pact.provider.junit5.HttpTestTarget;
import au.com.dius.pact.provider.junit5.PactVerificationContext;
import au.com.dius.pact.provider.junit5.PactVerificationInvocationContextProvider;
import au.com.dius.pact.provider.junitsupport.Provider;
import au.com.dius.pact.provider.junitsupport.State;
import au.com.dius.pact.provider.junitsupport.loader.PactBroker;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.TestTemplate;
import org.junit.jupiter.api.extension.ExtendWith;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@Provider("order-service")
@PactBroker(url = "https://broker.example.invalid")
class OrderProviderPactTest {

    @LocalServerPort
    int port;

    @Autowired
    OrderContractFixture fixture;

    @BeforeEach
    void setTarget(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @State("order O-700 exists")
    void existingOrder() {
        fixture.resetOrders();
        fixture.insertOrder("O-700", "CREATED");
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verifyInteraction(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
```

**This is an illustrative skeleton, not a complete runnable class**: `OrderContractFixture` is a project-defined helper; you also need dependencies, a test database, application startup config, Broker credentials, consumer version selectors, and remaining state handlers. `https://broker.example.invalid` is an unreachable example domain; the real URL must be passed securely from the project environment.

The key takeaway is that **the Pact source must connect to the Broker**, and **version/publish flags are supplied by the verification run configuration**. `@Provider("order-service")` specifies the *provider name*, **not the provider version**. Never put a commit SHA inside `@Provider`; that would change the service name every build and fail to match contracts.

`@State` prepares data before requests, while `HttpTestTarget` ensures the verifier hits real Spring controllers/services. If state setup is wrong or the verifier points at a different app, a published result still misrepresents the provider build requiring protection.

### Local Pacts vs. Pact Broker Differ in Publishing Results

If using `@PactFolder("src/test/resources/pacts")`, provider tests can verify JSON from a local folder **without knowing the Pact source on the Broker**. Do not assume that local result automatically gets written to the Broker: publishing results depends on Pact loading source, Broker metadata, verifier config, and Pact JVM version support.

In pipelines that must publish verification results to the Broker, the clear pattern is **loading Pacts from the Broker** with the right selectors and enabling result publishing. Local files are fine for debugging interactions, but never use a local file stripped of consumer version provenance as compatibility evidence for an entire environment.

## 6. Enabling Result Publishing via Pact JVM Configuration

In Pact JVM provider versions supporting these system properties, common properties are:

| Setting | Purpose | Example value |
|---|---|---|
| `pact.verifier.publishResults` | Enables publishing verification results to the Broker | `true` |
| `pact.provider.version` | Identifies the **provider version being verified** | `8ac41e9d...` |
| `pact.provider.branch` | Attaches provider branch metadata when supported by Pact JVM version | `main` |

Example running provider tests with Maven in a CI environment **that already provides Broker credentials securely**:

```bash
mvn -B test \
  -Dtest=OrderProviderPactTest \
  -Dpact.verifier.publishResults=true \
  -Dpact.provider.version="$PROVIDER_VERSION" \
  -Dpact.provider.branch="$PROVIDER_BRANCH"
```

This command **only illustrates configuration**, not an executed run in this lesson. `PROVIDER_VERSION` and `PROVIDER_BRANCH` must be **supplied by CI from the exact commit/artifact running**, not hardcoded to `latest` or re-queried from branch HEAD after the build started. Across Maven/PowerShell/Gradle, syntax for passing environment variables and properties can differ; use proper shell syntax.

With Gradle, the idea is passing system properties to the **JVM running JUnit tests**, rather than setting a variable only in the Gradle process where the Pact verifier cannot see it:

```kotlin
tasks.test {
    useJUnitPlatform()

    systemProperty(
        "pact.verifier.publishResults",
        providers.environmentVariable("PACT_PUBLISH_RESULTS")
            .orElse("false").get())

    systemProperty(
        "pact.provider.version",
        providers.environmentVariable("PROVIDER_VERSION").get())

    systemProperty(
        "pact.provider.branch",
        providers.environmentVariable("PROVIDER_BRANCH")
            .orElse("main").get())
}
```

This is a **Gradle Kotlin DSL template** to adapt to your repository's test tasks, CI variables, and Gradle version. If provider contract verification uses a task other than standard `test`, pass properties to the **exact task** containing JUnit provider tests. Do not default to `"main"` if the job actually runs another branch; in strict pipelines, fail when required metadata is missing instead of guessing.

**Version note:** property names and branch metadata publishing support must be verified against the **Pact JVM version pinned by the project**. Do not put arbitrary keys in `application.yml` assuming the verifier reads them; you generally need JVM system properties, test task configuration, or mechanisms supported by your Pact JVM version.

## 7. Where Does Provider Version Come From in CI?

A good version needs these properties:

1. **Specific:** uniquely identifies the code/artifact tested.
2. **Stable:** the same artifact keeps the exact same version when promoted from test to production.
3. **Traceable:** links back to commit, build job, source artifact, and verification timestamp.
4. **Unambiguous:** never reuses the same version for two artifacts with differing behavior.
5. **Consistent end-to-end:** the value attached to verification results matches what deployment records and compatibility gates use.

In a Git pipeline, one approach is **locking the commit SHA at checkout** rather than fetching `origin/main` at a later step. Then build, verify, and publish with that same identifier:

```text
PROVIDER_VERSION = CI_COMMIT_SHA_OF_CHECKED_OUT_SOURCE
PROVIDER_BRANCH  = CI_BRANCH_OF_CHECKED_OUT_SOURCE
ARTIFACT_ID      = immutable build artifact / digest

verify(order-service at PROVIDER_VERSION)
publish_verification(providerVersion = PROVIDER_VERSION)
deploy(ARTIFACT_ID built from PROVIDER_VERSION)
record_deployment(providerVersion = PROVIDER_VERSION)
```

This is **procedural pseudocode**, not a directly runnable pipeline. For non-reproducible builds or multiple variants from one commit, version may need a build ID or immutable artifact identifier. Avoid a CI job rebuilding a new artifact after verification while keeping the old build's version.

### The Mistake of Querying Branch HEAD After Verification

Suppose at job start, `main` points to `P1`. Provider tests run on `P1`, yet during the test run a new commit `P2` lands on `main`. If the script at the end of the job re-queries `main` and publishes version `P2`, the result **gets attached to untested code**.

The fix is deriving provider version **from checked-out source or the exact tested/deployed artifact**, keeping one immutable value across steps. Branch metadata can remain `main`, while build identity must be `P1`.

## 8. Broker Credentials and Publish Permissions

Provider CI needs **at least two distinct capabilities**:

- **Reading contracts:** fetching Pacts from the right Broker and consumer version set.
- **Writing results:** publishing verification results for the provider version.

Depending on Broker configuration, a read-only token may let the verifier **download Pacts successfully while rejecting result publishing**. Tests may execute HTTP calls and print PASS in logs, yet leave no new data for the deployment gate.

Store credentials in **CI secret manager or secret environment variables**, passing them to Pact JVM via the authentication mechanism supported by that library version. Never put tokens in `@PactBroker` annotations, source code, verbatim logged commands, or Pact files. If CI manages multiple Brokers (dev/staging/production), verify **consumer publishing and provider verification target the same intended Broker instance**; publishing results to a different Broker does not resolve Pacts published to the original Broker.

In logs, verify at least: successful connection to Pact source, selected interactions, verification completion, publish execution, and Broker success response. **HTTP 200 in provider tests is not HTTP success from the Broker publish API**; those are two independent conditions.

## 9. Selecting the Right Scope of Pacts Before Publishing Results

An accurate provider version is still insufficient if the verifier **did not run the right set of Pacts**. `order-service` may serve multiple consumers running different versions.

| Consumer | Version | Illustrative status | Contract to consider |
|---|---|---|---|
| `checkout-app` | `C1` | Running in production | Contract of `C1` |
| `checkout-app` | `C2` | New pull request/feature | New contract if workflow needs early check |
| `admin-console` | `A1` | Running in production | Contract of `A1` |

Pact Broker provides mechanisms to select **consumer versions**, branches, tags, or deployed/released versions depending on features and config. Teams must decide the selection policy before invoking the verifier: protecting running consumers, checking new expectations, or both.

Do not assume `@PactBroker` without additional selectors will fetch **every Pact for every consumer version**. Default behavior, selector syntax, and pending/WIP support vary across library versions; inspect actual selection output in the pipeline.

### Counting and Identifying Interactions

In CI test reports, record:

- Verified provider name and provider version.
- Consumer/version or Pact content selected from the Broker.
- Count of executed interactions and meaningful interaction names.
- Which state handlers ran.
- PASS/FAIL per interaction and result publication status.

If selectors choose no Pacts because consumers have not published, branch filters are wrong, or tokens lack permission, CI policy should **report missing evidence** rather than defaulting to success. For a brand-new provider with zero consumer contracts yet, CI needs an explicit policy instead of pretending compatibility was verified.

## 10. Pending Pacts and WIP Pacts Do Not Change the Meaning of Outcomes

Pact Broker supports cross-team change coordination mechanisms such as **pending pacts** and, in supported environments/versions, **work-in-progress (WIP) pacts**:

- **Pending:** a new consumer contract change may not yet be supported by the provider. With pending configured, a verification FAIL under certain conditions may **avoid immediately failing the provider pipeline**, helping teams develop independently.
- **WIP:** mechanism selecting Pacts outside regular selectors that merit early provider verification, depending on Broker and verifier configuration.

Keep one thing clear: **FAIL is still FAIL regarding compatibility**. A failure treated as pending that does not block a build **does not** become a verification PASS; the deployment gate must rely on real outcomes and valid version relationships.

Example:

```text
checkout-app C2 publishes new Pact requiring status = CONFIRMED
order-service P1 still returns status = CREATED

Provider CI runs P1:
  - executes Pact C2: FAIL
  - pending policy may let provider build continue
  - Broker still needs to know P1 is not yet compatible with Pact C2

Provider P2 updated to satisfy:
  - verifies Pact C2: PASS
  - publishes result attached to exact provider version P2
  - only then evaluate version pair for deployment
```

Do not disable publishing on feature branches just to avoid seeing FAIL. Much of the Broker's value lies in exposing **which contract changes are supported or unsupported**. If publishing is intentionally omitted for certain CI jobs, document that policy clearly so "no result" is never mistaken for PASS.

## 11. Reading Results on the Broker and Confirming Exact Provider Version

After running provider verification, do not stop at `mvn test` or `gradle test` returning exit code 0. Confirm **the record arrived at the Broker** under the exact version.

A reasonable observation checklist:

1. Broker shows provider name `order-service`, not `checkout-app`.
2. The result's provider version matches the **exact commit/artifact the job just verified**.
3. Branch metadata matches the checked-out provider source, if the team uses branches.
4. Verified Pacts/consumer versions match what the job intended to select.
5. Result timestamp and CI build link (if configured) match the test run.
6. PASS/FAIL displays accurately; pending is never misread as PASS.
7. Pacts still missing verification are visible, not silently ignored.

Supplementary info like `build URL`, `branch`, or CI metadata aids investigation, yet **never replaces provider version**. A build link is not enough for compatibility tools if the verification record was attached to the wrong identifier.

### When the Same Version Is Published Multiple Times

Rerunning tests on the **same artifact P1** can append additional verification history for that provider version. This differs from reusing version `P1` across two different binaries. In pipelines, distinguish **rerunning to re-check an immutable artifact** from **rebuilding changed code while keeping an old version label**. The latter destroys evidence trustworthiness.

## 12. Linking Verification Results to Deployment Gates

Pact Broker can power tools like `can-i-deploy` to check deployability of a **specific version** to a **target environment**, based on verification results and deployment/release records recorded by teams.

An illustrative intent model:

```text
Candidate artifact: order-service P2
Target environment: production
Currently deployed consumer versions:
  checkout-app C1
  admin-console A1

Required evidence:
  P2 vs Pact of C1: PASS
  P2 vs Pact of A1: PASS

Decision:
  if required verification evidence exists and is compatible:
      allow promotion of the same artifact P2
  else:
      block and investigate
```

This is a **decision model**, not actual output from a Broker. CLI/HTTP API syntax, environment handling, and deployment records depend on Pact Broker/CLI versions. Reference your organization's authoritative data source and **record deployment only after rollout succeeds**, avoiding marking a version "deployed" merely because a pipeline plans to deploy it.

**Never call `can-i-deploy` with a version different from the verified version.** For example, provider tests verifying `P2` while the deploy job pulls artifact `P3` from `latest` breaks the evidence chain even if `can-i-deploy` succeeds for `P2`.

### Why Publishing Results Is Not Enough to Decide Deployment

A PASS result applies only to the **specific verified Pact/version** under the test state created by the verifier. It does not replace:

- Integration tests, security tests, migration tests, and other operational checks.
- Confirming the provider runs the exact verified artifact/feature flags.
- Checking all consumer versions present in the target environment.
- Recording deployments/releases with the exact version so future compatibility calculations do not rely on stale data.

Pact Broker is a **compatibility evidence management platform**, not a guarantee of overall release quality.

## 13. Anti-Patterns Causing Misattributed Published Results

| Anti-pattern | Why dangerous? | Replace with |
|---|---|---|
| `pact.provider.version=latest` | Multiple binaries share one name | Immutable commit SHA / build version |
| Using `main` as provider version | Branch moves over time | Commit-based version; store branch separately |
| Provider test runs `P1` yet publishes `P2` | Result attached to unverified build | Derive version from fixed checkout/artifact |
| Local `@PactFolder` test assumed to appear in Broker | Lacks Broker source or publish metadata | Load Pacts from Broker and configure CI publish |
| Disabling `pact.verifier.publishResults` in provider CI | Only local test logs exist; Broker lacks new results | Enable publishing on jobs producing evidence |
| Token has only Pact read permission | Verification runs, yet result upload fails | Grant required write permission and check response |
| Loading one old Pact and concluding all consumers are supported | Insufficient coverage | Select right consumer versions and assert counts |
| Looking only at green build when pending Pact FAILS | Green pipeline does not mean compatible | Inspect actual outcomes and use deployment gate |
| Not recording deployment after release | Broker does not know running version | Record version/environment upon successful rollout |
| Verifying with a config profile totally different from deployment | Artifact/test behavior fails to reflect release | Keep same build, control intentional config differences |

Every one of these anti-patterns can break **result traceability**, even when a Pact interaction itself was technically verified properly.

## 14. Diagnosing Verification Result Publishing Errors

| Symptom | Common cause | Investigation step |
|---|---|---|
| Verify log PASSES, yet Broker lacks result | Publishing disabled, Pacts loaded locally, or upload failed | Check `pact.verifier.publishResults`, Pact loader, and publish logs |
| Broker returns auth error during publish | Token lacks write permission or wrong Broker config | Check secret/permissions without printing token |
| Result appears under old provider version | CI reused stale version variable or artifact | Compare checkout commit, artifact ID, version passed to JVM |
| Result attached to `latest`/`main` | Mutable branch/tag used as identity | Separate immutable provider version and branch metadata |
| Verification reports "0 interactions" | Wrong selector, provider name, Broker/source, or JUnit discovery | Check Pact selection and test runner |
| Running consumer left unprotected | Selector fetched only another branch/version | Compare deployed consumer versions and selection policy |
| Provider PASSES locally, FAILS against Broker | Differing Pact content or multiple consumers/versions | Compare selected Pacts, matchers, and provider states |
| Result FAILS with unexpected `404` | Provider state fixture missing data or wrong target | Check `@State`, DB/transactions, and HTTP target |
| Build green while a new Pact FAILS | Pending policy may keep job green | Inspect real compatibility status, not just exit code |
| `can-i-deploy` reports missing verification | Result unpublished, wrong provider version, or missing required Pacts | Query records by exact version and contracts |
| Release deployed, yet Broker still computes old environment | Deployment record not updated | Check step recording deployed/released version |

When diagnosing, separate three layers: **(a)** did provider tests actually run and pass; **(b)** was the result **published** successfully; **(c)** is the result **attached to the right version/Pact** for deployment decisions. One layer passing does not guarantee the other two passed.

## 15. Relation to Spring Cloud Contract and Contract Strategy

Spring Cloud Contract typically relies on a **contract DSL** to generate provider tests and stubs; stub artifacts can be versioned and distributed through a build repository. Pact follows the common consumer-driven model: consumer tests produce Pacts, and provider verifiers read published Pacts and **publish verification results** to Pact Broker by provider version.

The two tools have different contract origins and wiring workflows. Never assume a Spring Cloud Contract build only needs `pact.provider.version` to produce Pact Broker results; that is a **Pact JVM verification** property, not a universal mechanism across contract testing tools.

What remains common is **traceability among contract, verified code, and deployed artifact**. If you generate a stub for `order-service` version `2.8.4` yet deploy a different binary under the same label, consumers see the stub pass while the real API is incompatible — identical to the risk of publishing Pact verification results under the wrong provider version.

## 16. Checklist for Publishing Results by Provider Version

- [ ] Consumers published Pacts from tests using **real clients**, attached to exact consumer versions.
- [ ] Provider CI downloads the **right Pacts from the Broker** with selectors for consumer versions needing protection.
- [ ] Pact JUnit 5 tests run against the **real Spring provider**; provider states and test data are isolated.
- [ ] Count of verified Pacts and interactions matches expected scope; 0 tests is never treated as PASS.
- [ ] `pact.verifier.publishResults` is enabled on jobs producing Broker evidence.
- [ ] `pact.provider.version` identifies the **exact provider artifact/commit** tested by the job.
- [ ] Provider branch is stored in separate metadata matching the job's branch, never replacing version.
- [ ] CI does not re-query mutable branch HEAD to tag version after verification ran.
- [ ] Broker credentials have Pact read and verification result write permissions, stored in CI secrets.
- [ ] Results actually appear on the **right Broker**, under exact provider name, version, and Pact content.
- [ ] FAIL / pending / missing results are clearly distinguished in reports and release policies.
- [ ] When using `can-i-deploy`, check the **exact candidate version** and target environment.
- [ ] The deployed artifact is the **verified artifact**, not an accidentally rebuilt substitute.
- [ ] Once rollout succeeds, deployed environment/version is recorded via supported Broker workflow.
- [ ] Pipeline green status is never taken as compatibility evidence if results are missing, selectors are wrong, or consumer versions are incomplete.

**Conclusion:** publishing Pact provider verification results is not just flipping a publish flag. You must ensure **the right contracts are selected**, **the real provider is verified**, **results upload cleanly**, and **the provider version attached to the result is the exact software tested and slated for deployment**. Only when these links align can Pact Broker provide trustworthy evidence to catch breaking changes and drive CI/CD decisions across Java/Spring services.
