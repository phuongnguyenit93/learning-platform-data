# Pending pacts and their impact on provider build results

In **consumer-driven contract testing**, a new contract is often published **before** the provider has implemented the feature the consumer wants. If every newly unsupported contract failed the provider pipeline, the provider team could be blocked from deploying independent changes, even when consumer versions running in production remain fully served.

**Pending pacts** solve that problem by **separating the technical result of provider verification from the decision of whether to fail the provider build**. A new pact not yet successfully verified by the relevant provider branch still runs verification and still records a failure if incompatible; however, a failure classified as *pending* does not necessarily cause the verification task to return a failure exit code to the provider pipeline. Once that same contract content has been verified successfully and becomes *non-pending* on the appropriate provider branch, subsequent failures are treated as regressions and can fail the build.

This is a capability of the **Pact Broker working together with the verifier**, not a type of JSON matcher and not a feature that skips tests. In a **Java/Spring** system using Pact JVM, Pact Broker, Spring Cloud Contract, and CI/CD, understanding pending accurately helps teams adopt new interfaces incrementally while protecting already-deployed application versions.

After this lesson, you will be able to explain:

- Why an interaction can **fail** while the provider job **passes**.
- Which pacts the Broker marks as pending and why that depends on **pact content, verification history, and provider branch**.
- The difference between **pending**, **WIP pacts**, **consumer version selectors**, and **can-i-deploy**.
- How to configure Pact JVM/JUnit 5 provider verification, publish results, and design CI/CD gates that prevent deploying incompatible versions.
- Cases where pending does **not** apply or must **not** be used to hide failures.

---

## 1. The problem: a new consumer must not paralyze a compatible provider

Suppose there are two services:

- **checkout-service** is the consumer, calling `GET /v1/orders/{id}`.
- **order-service** is the provider, serving the API with Spring Boot.

The checkout-service version running in production expects the body:

~~~json
{
  "orderId": "ORD-42",
  "status": "PAID"
}
~~~

The current provider returns this body and has been verified successfully. The checkout team wants to display the currency unit and publishes a new pact requiring an additional field:

~~~json
{
  "orderId": "ORD-42",
  "status": "PAID",
  "currency": "VND"
}
~~~

However, order-service does not return `currency` yet. Provider verification against the new pact **must fail**, because it is an unsatisfied contract change.

If the provider pipeline selects both the latest consumer contract on `main` and the contract of the deployed consumer, the situation is typically:

| Contract checked | Does provider currently satisfy it? | Meaning |
|---|---:|---|
| Pact of checkout running in production, without `currency` | Yes | In-use integration remains supported |
| New pact of checkout on `main`, requiring `currency` | Not yet | Future feature requirement not yet implemented |

**Without pending:** verification of the new pact fails and usually turns the provider build red; order-service may be blocked from deploying an unrelated bugfix even though it breaks no running consumer.

**With pending:** verification of the new pact **still fails technically** and a **failed** result can still be sent to the Broker. However, if the Broker determines that the pact content is pending for that provider branch and the verifier is configured accordingly, that failure **does not fail the verification task**. The provider can proceed through its pipeline, provided all other gates pass.

On the **consumer** side, the situation is completely different: the new checkout-service **must not be considered safe to deploy** simply because the provider build is green. The new checkout contract is not yet supported by order-service in the target environment; the consumer's `can-i-deploy` relies on actual verification evidence and can block deployment.

## 2. Four concepts that must be kept separate

**1. Verification result:** The result of matching the provider's actual response against the pact, such as *success* or *failure*. This result must reflect the truth about compatibility.

**2. Pending flag:** Information calculated by the Broker when selecting pacts for the verifier, indicating whether **the contract content has already been accepted by the relevant provider branch via a successful verification**.

**3. Verification task outcome:** The pass/fail status of the Pact task in the provider build. Pending adjusts **whether a matching error fails the task**, without turning a failure into a success.

**4. Deployment decision:** The decision to deploy a provider or consumer version into a specific environment, based on **can-i-deploy**, published verifications, deployed versions, and other test gates.

They can diverge within the same build:

~~~text
Provider response:
  Missing field "currency"

Pact matching:
  FAILED

Pact status when provider main fetches pact:
  pending = true

Provider Pact verification task:
  PASS / does not return error exit code because mismatch is pending

Verification result sent to Pact Broker:
  FAILED for the tested contract and provider version pair

Can-I-Deploy for new consumer:
  Lacks compatibility evidence; may be blocked
~~~

**A green job does not turn a failing contract into a passing one.** When reading logs or compatibility matrices, inspect both *pending* and *verification result*.

### Core decision table

| Pending when selected | Verification outcome | Expected impact on Pact verification task | Result published to Broker if publishing enabled |
|---|---|---|---|
| `true` | PASS | PASS | Success |
| `true` | FAIL due to mismatch | Does not fail task **solely due to pending mismatch** | **Failure** |
| `false` | PASS | PASS | Success |
| `false` | FAIL due to mismatch | FAIL, turning provider verification gate red | **Failure** |

The table assumes pending is enabled, pacts are fetched through a Broker workflow supporting pending, and the task runs matching normally. **Infrastructure errors, build failures, Broker download failures, test setup exceptions, or other failing tests** are not automatically exempted just because pending is configured.

---

## 3. Pending is a dynamic property of *pact content*, not simply “a newly published pact”

The Pact Broker has a mechanism to store and identify **pact content versions**. A pact published by multiple application versions with **unchanged content** can reference the same contract content version. Therefore, do not equate:

- *New consumer application version*.
- *New pact content version*.
- *Pact never successfully verified by the provider branch*.

Pending status is **dynamically computed by the Broker when returning pacts for verification**. Key factors include:

1. **The content of the pact** (*pact version/content*).
2. **Published success/failure verifications** for that content.
3. **The branch of the provider currently verifying**, passed via provider branch configuration.

### Example A — consumer app version changes, pact does not

~~~text
Checkout version C100:
  Pact content hash = H1

Checkout version C101:
  Pact content hash = H1  (no contract change)

Order provider main:
  Previously verified H1 successfully
~~~

Even though C101 is a new application version, the **same content H1** does not inherently become newly pending. The verification history of the pact content still applies. Once H1 has been accepted per the Broker's branch logic, rebuilding a consumer without changing its contract does not force the provider to “re-learn” the whole contract.

### Example B — adding one requirement changes pact content

~~~text
Checkout version C102:
  Pact content = H2
  H2 adds required field "currency"

Provider branch main:
  No successful verification for H2 yet
~~~

When H2 is selected for verification in a Broker workflow supporting pending, the Broker can mark **pending = true** for provider branch `main`. If the provider does not have the feature yet, the mismatch is reported, yet under pending behavior the provider task can stay green.

### What pending does **not** mean

- It does not mean “the latest consumer version is always pending.”
- It does not mean “any new interaction is guaranteed error-exempt.”
- It does not mean “old pacts are always non-pending.”
- It is not a static status field that the provider edits manually.
- It is not permission to ignore pacts of deployed consumers.
- It is not a statement that the current provider version already supports the contract.

What matters is **acceptance history by branch and contract content**, along with accurate configuration when the Broker supplies pacts to verify.

## 4. The special role of the *provider branch*

The Pact Broker cannot compute pending accurately in all scenarios without knowing **which provider branch** is under test. The reason: new features are typically built on a provider feature branch before merging into `main`.

Consider new pact content H2:

~~~mermaid
flowchart TD
  A["Consumer publishes pact content H2"] --> B["Provider main fetches H2"]
  A --> C["Provider feat/currency fetches H2"]
  B --> D["Verification on main: FAIL, pending"]
  C --> E["Verification on feat/currency: PASS"]
  E --> F["Branch feat/currency accepted H2"]
  D --> G["Branch main has not accepted H2 yet"]
  F --> H["Merge feature into main"]
  H --> I["Verification on main: PASS"]
  I --> J["Subsequent verifications on main:<br/>H2 is no longer pending"]
  J --> K["If provider main regresses:<br/>FAIL turns task red"]
~~~

**Do not infer that passing once on a feature branch immediately makes the contract non-pending on main.** The Broker evaluates context by branch history. Existing provider branches that have not accepted the content may remain pending even if another branch passed; new branches created after a successful verification follow specific inheritance rules per the Broker's algorithm.

You do not need to store a pending state variable inside your application. However, you must:

- Publish the actual **provider branch** from CI.
- Publish an immutable **provider application version**.
- Never replace every branch name with `main` or `latest`.
- Ensure the test build runs the exact code of the declared branch.

If a job on `feature/currency` reports itself as `main`, the Broker may miscalculate pending for subsequent builds: a feature success risks being treated as main accepting the contract, and a failure on main could suddenly turn the task red.

### 4.1. Provider branch is not consumer branch

These two concepts have distinct roles:

| Metadata | Who publishes it? | What is it used for? |
|---|---|---|
| Consumer version + consumer branch | Consumer CI when publishing pact | Broker knows which branch/version each contract came from for selectors |
| Provider version + provider branch | Provider CI when verifying and publishing results | Broker knows verification history per provider line; computes pending |
| Consumer main branch | Consumer configuration metadata in Broker | Gives selectors like `mainBranch: true` proper meaning |
| Deployed/released versions | Deployment/release pipeline | Selects contracts with real consequences when changing the provider |

A provider can verify Pacts from consumer `main` and `production` in a single run on provider branch `feat/currency`. Never copy the consumer branch name into the provider branch field.

---

## 5. How does pending affect the provider build?

Suppose provider CI has these steps:

~~~text
1. Build Java/Spring
2. Run unit tests
3. Start provider test HTTP
4. Pact provider verification
5. Publish verification results
6. Can-I-Deploy for provider version
7. Deploy when all conditions pass
~~~

Pending acts directly at step **4**, where the Pact verifier decides which mismatches fail the verification task. It does not alter the outcome of other steps by default.

### Case with only pending mismatches

~~~text
Unit tests                    PASS
Provider contract (supported) PASS
Provider contract (new H2)    FAIL + pending=true
Pact verification task        PASS
Publish results              H2 = FAILURE, H1 = SUCCESS
Other policies               must still run
~~~

CI can continue to the provider deployment gate. If the candidate provider version still satisfies **the consumers actually requiring support** in the target environment, pending prevents an unnecessary red build.

### Regression case on an already-accepted pact

~~~text
Pact H1 was previously verified successfully by provider main
Broker returns H1 with pending=false
Provider renames field "status" to "state"

Provider verification H1  FAIL
Pact verification task   FAIL
Provider build           BLOCKED per CI policy
~~~

This is the most critical safeguard: pending **must not hide a change that breaks an already-supported contract**.

### Errors that are not mismatches of a pending pact

~~~text
Broker timeout / invalid token
Spring context fails to start
Provider state handler throws exception
Gradle compilation error
Test database cannot connect
Other tests fail
~~~

Do not expect `enablePending=true` to make these errors vanish. If the test environment cannot run, we have **no verification evidence**, and the pipeline must handle it explicitly under infrastructure/test failure rules. Avoid catching all exceptions and forcing exit code 0 just to mimic pending behavior.

## 6. Timeline: pending → accepted → regression

Suppose provider `main` currently supports only content H1, and the consumer wants new H2.

| Time | Event | Status when verified on provider main | Test outcome | Expected task impact |
|---|---|---|---|---|
| T0 | H1 previously verified PASS | H1 non-pending | PASS | Green |
| T1 | Consumer publishes new H2 | H2 pending | Not run yet | No result yet |
| T2 | Provider main does not support H2 yet | H2 pending | FAIL | Does not turn task red solely due to H2 |
| T3 | Provider adds the new field | H2 pending at selection time | PASS | Green and publishes success |
| T4 | Broker has success for H2 on main | H2 non-pending in next selection | PASS | Green |
| T5 | Provider main accidentally drops new field | H2 non-pending | FAIL | **Red**, detects regression |

Subtle point: **a successful verification must be published back to the Broker** so that success history informs future pending calculations. If provider tests pass locally yet CI fails to publish, the Broker may still lack evidence that the provider branch accepted H2.

At T3, if the provider test runs before the Broker knows of any success, the pact may be returned with pending=true during that run. That is fine: verification still PASSES, and the new success result gets published. **Pending is computed at the moment pacts are fetched**, not a flag flipped randomly mid-run per invocation.

### Does re-publishing an old contract make it pending again?

Not automatically. If a consumer re-publishes the **exact same content H1** under a new version, the Broker can reuse the existing pact content. H1's verification history remains relevant. This both cuts redundant checks and means pending analysis must be based on **content**, not merely application version labels.

## 7. Pact JVM/JUnit 5 configuration in Java/Spring

A Spring Boot provider test using JUnit 5 can follow this structure:

~~~java
@Provider("order-service")
@PactBroker
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class OrderProviderPactVerificationTest {

    @LocalServerPort
    int port;

    @Autowired
    OrderStateFixture fixture;

    @BeforeEach
    void configureTarget(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @State("order ORD-42 is paid")
    void paidOrderExists() {
        fixture.ensurePaidOrder("ORD-42");
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verify(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
~~~

This snippet illustrates structure, **not a standalone compilable file**: the project needs imports, Pact JVM/Spring Boot Test dependencies, and the provider's `OrderStateFixture` helper. It uses a real HTTP provider, dynamic port, and a test template verifying interactions downloaded from the Broker.

**Pending does not live in `@State` or JSON matchers.** It lives in the **Pact Broker source/provider verifier configuration**, where the verifier asks the Broker to return pacts with pending status computed for the provider branch.

### 7.1. System properties to distinguish

In Pact JVM versions supporting the corresponding features, common properties are:

| Property | Purpose |
|---|---|
| `pactbroker.url` | URL used to fetch pacts from the Broker |
| `pactbroker.enablePending` | Enable requesting and handling pending when fetching pacts |
| `pactbroker.providerBranch` | Branch used by Broker to **calculate pending** for fetched pacts |
| `pact.provider.version` | Immutable provider application version attached to verification results |
| `pact.provider.branch` | Provider branch **recorded when publishing verification** |
| `pact.verifier.publishResults` | Enable sending verification results back to the Broker |
| `pactbroker.includeWipPactsSince` | If using WIP, cutoff date from which to consider WIP pacts |
| `pactbroker.consumerversionselectors.rawjson` | One way to pass consumer selectors in supporting versions |

**Important:** `pactbroker.providerBranch` and `pact.provider.branch` look similar in name but should not be treated as completely identical settings. The first participates in **selecting and computing pending**, while the second is metadata **publishing the provider version's branch**. To avoid corrupting history, pass the exact same actual build branch to both when the current integration requires them.

Additionally, Pact JVM has ways to use provider **tags** in older configuration generations. Branches usually fit better once a project manages branches/versions in the Broker, though you must choose properties supported by your **actual Pact JVM and Broker versions**.

### 7.2. Gradle Kotlin DSL example: passing into the **test JVM**

The example below illustrates configuration flow only; environment variables must be supplied by CI and pact selection must be fully configured per the library in use:

~~~kotlin
tasks.withType<Test>().configureEach {
    useJUnitPlatform()

    val brokerUrl = providers
        .environmentVariable("PACT_BROKER_BASE_URL").get()
    val brokerToken = providers
        .environmentVariable("PACT_BROKER_TOKEN").get()
    val providerBranch = providers
        .environmentVariable("CI_PROVIDER_BRANCH").get()
    val providerVersion = providers
        .environmentVariable("CI_PROVIDER_VERSION").get()

    systemProperty("pactbroker.url", brokerUrl)
    systemProperty("pactbroker.auth.token", brokerToken)

    systemProperty("pactbroker.enablePending", "true")
    systemProperty("pactbroker.providerBranch", providerBranch)
    systemProperty("pact.provider.branch", providerBranch)

    systemProperty("pact.provider.version", providerVersion)
    systemProperty("pact.verifier.publishResults", "true")
}
~~~

Here:

- `CI_PROVIDER_VERSION` must be the **immutable commit SHA or build ID** of the provider build under test.
- `CI_PROVIDER_BRANCH` must be the actual Git branch of that exact code.
- Tokens must come from a secret store, never hardcoded or printed in logs.
- The test class must configure the right Pact Broker source, selectors, and provider name.
- If the project's `Test` tasks include other tests, scope configuration appropriately in the real build to avoid applying properties in the wrong place.

**Specific note for Gradle/Maven:** tests often run in a different JVM than the build process. Passing `-D...` to the outer Gradle/Maven command **does not always guarantee** properties appear inside the JVM running JUnit. Use Gradle's `Test` task `systemProperty` configuration or the equivalent Maven Surefire/Failsafe mechanism.

### 7.3. Do not assume library defaults

Pact JVM versions may support pending via `@PactBroker(enablePendingPacts = "true")` or system properties, yet **you should not assume the feature is enabled by default** in your project's version. State the intent to enable pending explicitly and check the pinned library's documentation.

Similarly, consumer version selectors, WIP, provider branches, and Pact Specification support have specific version milestones. An annotation that compiles does not guarantee the Broker has enough branch metadata or verification history to compute pending properly.

## 8. Consumer version selectors determine *which pacts* are fetched

A provider pipeline must select contracts meaningful to deployment decisions. **Pending does not select pacts on its own**; it is merely an attribute of pacts returned during a selection flow that supports it.

A common policy:

~~~json
[
  { "mainBranch": true },
  { "deployedOrReleased": true }
]
~~~

This is **illustrative selector content**, not a default JSON file you must manually create. In a given Pact JVM integration, selectors can be passed via annotations, DSL, or raw JSON properties depending on version. Meaning:

- `mainBranch: true`: fetches pacts of relevant consumer versions on the main branch known to the Broker.
- `deployedOrReleased: true`: selects consumer versions recorded as deployed/released per environment and Broker capabilities.

**Why are both needed?** The latest build may ask for a feature the provider does not support yet; the build running in production may still require the old API. Selecting both lets the provider distinguish **pending future requirements** from **current compatibility obligations**.

If you drop the deployed/released selector, a provider might stay green by checking only future pacts while breaking a running consumer. Pending cannot fix this mistake of selecting the wrong contract set.

### Do not equate *selected* with *accepted*

A pact selected because it sits on the consumer main branch **does not mean the provider has accepted it**. A pact selected because the consumer is deployed **does not automatically mean verification of the running provider will pass**. Only real verification results and Broker history reflect compatibility.

## 9. Pending and WIP pacts: related but not identical

Two easily confused features:

| Concept | Core question | Effect |
|---|---|---|
| **Consumer selectors** | Which pacts are explicitly selected? | Defines verification scope |
| **Pending status** | Has this pact content been successfully verified by the relevant provider branch yet? | Determines whether a mismatch fails the provider task |
| **WIP pacts** | Are there new pacts needing verification that **are not yet in configured selectors**? | Automatically expands checked pacts under supported conditions |
| **Can-I-Deploy** | Is a specific version safe to deploy to an environment? | Deployment decision gate based on Matrix evidence |

**WIP pacts** (*work in progress*) are pacts the Broker identifies as needing provider verification even though they do not match explicit selectors, depending on policy and configured timeframe. In workflows documented by Pact, WIP pacts are returned with **pending=true**.

Consequently:

- An explicitly selected pact **can still be pending**.
- A WIP pact **is also pending** under WIP rules.
- Not all pending pacts are WIP pacts.
- Enabling pending **does not automatically enable fetching WIP**.

WIP configuration may use `includeWipPactsSince` or an equivalent property depending on verifier/Broker version. Avoid picking an arbitrary date far in the past on systems with many pacts without understanding runtime cost and verification volume.

### Example with three pacts

~~~text
P1: consumer main, already successfully verified by provider main
    -> selected by mainBranch selector
    -> pending=false

P2: consumer main, newly added feature
    -> selected by mainBranch selector
    -> pending=true

P3: consumer feature branch, not in selectors
    -> additionally selected by Broker via WIP mechanism
    -> pending=true
~~~

If both P2 and P3 fail, the provider verification task can still pass thanks to pending; however, **both failures must be truthfully reflected** in published results. The provider must not treat those new features as ready for consumer deployment.

## 10. Two pipeline types: *provider changed* and *contract changed*

Accurately distinguish the build trigger source, because pending is primarily meaningful in the **provider changed workflow**.

### 10.1. Provider changed — primary provider release pipeline

~~~text
Developer pushes code to order-service
    ↓
Build provider version P200 on branch main
    ↓
Broker selects pacts by selectors
    ↓
Broker computes pending from content + provider branch
    ↓
Pact verifier runs all interactions
    ↓
Pending mismatch recorded as failed without turning task red
    ↓
Build continues if existing obligations and other gates pass
~~~

This is where enabling pending helps: preventing a new consumer expectation from halting every independent provider change.

### 10.2. Contract changed — webhook when consumer publishes a new pact

~~~text
Consumer publishes pact H2
    ↓
Broker webhook contract_requiring_verification_published
    ↓
Provider verification job triggered outside main release pipeline
    ↓
Verify new pact and publish result
    ↓
FAIL signals provider does not satisfy consumer requirement yet
~~~

As documented by Pact, **pending is not applied in the same way in this contract-changed webhook build**. This job is triggered when a new contract arrives and **is expected to report fail** if the provider does not satisfy it yet—because its goal is giving fast feedback to the consumer, not blocking a provider release pipeline running against a different source snapshot.

**Do not use every red webhook job to conclude the provider main build is broken.** Nor should you force webhook jobs green by misusing pending when they need to accurately reflect incompatibility of the new pact.

### 10.3. Do not swallow errors in the webhook step

For example, CI configuration may treat the webhook job as informational feedback or a separate workflow, while the provider release pipeline keeps its own verification gate. The separation must be clear in policy, job naming, and result reporting; **never set `continue-on-error` on everything** and claim the system uses pending pacts.

## 11. Publishing verification results: why the consumer remains blocked

A pending failure **is still a failure** and should be published whenever system conditions allow. Without publishing, the Pact Broker lacks data reflecting reality, and the consumer does not know whether the provider tried verifying or not.

In provider CI, declare:

~~~text
Provider name:      order-service
Provider version:   <immutable build ID / Git SHA>
Provider branch:    main
Pact H1:            SUCCESS
Pact H2:            FAILURE (pending when fetched)
Publish results:    enabled
~~~

From that data:

- The provider can deploy a build that still supports already-released consumers, **if the environment check gate confirms this**.
- The consumer with pact H2 cannot use a green provider build as evidence that H2 is compatible.
- Only once the provider implements H2 and publishes a verification success does the Broker hold evidence to evaluate the new consumer version.

### 11.1. Version identifiers must be immutable

Never publish provider versions named `main` or `latest`, as those are mutable names. Use a Git commit SHA or unique build ID; publish the branch **in a separate field**. Likewise, the consumer publishes Pacts with its own consumer version and branch.

If a provider version from build A is accidentally used while tests actually ran build B, Broker results cease to be valid evidence for `can-i-deploy`. Pending cannot fix this provenance bug.

### 11.2. Do not confuse pact version with application version

The Broker can deduplicate pact content. Two consumer application versions sharing identical pact content are two distinct app versions, yet may share one *pact content version*. Pending status and verification history relate to **pact content**, not simply the consumer commit label.

## 12. Can-I-Deploy: deployment safeguard on both sides

**Can-I-Deploy does not ask “was the provider Pact test task green?”** It relies on Broker evidence that a **specific application version** is compatible with relevant application versions in the **target environment**.

### Consumer wants to deploy a new feature

~~~text
checkout-service C102 requires H2 with currency
order-service production P80 does not satisfy H2 yet
Broker verification for H2/P80: FAIL or no success yet

Can-I-Deploy checkout C102 -> production:
  Unsafe / insufficient evidence
~~~

Even though the provider main pipeline ran and **was not red thanks to pending**, the consumer must wait until the provider deploys H2 support or the contract/rollout plan is adjusted.

### Provider wants to deploy a new build

~~~text
order-service P81
Pact of checkout in production H1: PASS
New pact on checkout main H2: FAIL, pending
Other gates: PASS
~~~

Provider CI may stay green due to pending. The decision to deploy P81 must rely on **version/production records and evidence for active integrations**. Do not assume pending allows skipping Can-I-Deploy or unverified interactions.

If provider P81 breaks H1, H1—which was already supported—fails in a build-blocking manner, and the environment deployment gate must also evaluate real compatibility.

### Two independent layers of protection

| Layer | Question | Does pending affect it? |
|---|---|---|
| Provider verification task | Are there mismatches that **must fail the provider build**? | Yes, for eligible pending pacts |
| Can-I-Deploy | Does version P/C have compatibility evidence with versions in target environment? | Never turns a verification failure into success |

Do not treat `can-i-deploy` as another name for `enablePending`. Both features address different risks.

---

## 13. Java/Spring illustration: choosing which errors must block

Old checkout pact, already successfully verified by order-service main:

~~~json
{
  "orderId": "ORD-42",
  "status": "PAID"
}
~~~

New checkout pact:

~~~json
{
  "orderId": "ORD-42",
  "status": "PAID",
  "currency": "VND"
}
~~~

Provider main branch currently returns:

~~~json
{
  "orderId": "ORD-42",
  "status": "PAID"
}
~~~

**Interaction A — old pact H1:** PASS. It protects the production consumer's requirements.

**Interaction B — new pact H2:** FAIL due to missing `currency`. If H2 is pending, the failure is published without turning the provider task red.

Now, the provider performs a buggy refactor and returns:

~~~json
{
  "orderId": "ORD-42",
  "state": "PAID"
}
~~~

Both H1 and H2 fail due to missing `status`. **H1 is already accepted and non-pending**, so H1's error can turn the task red, even while H2 remains pending. This scenario shows pending only reduces noise from **new requirements**, without ignoring regressions that break supported integrations.

### Do not edit matchers to make tests green

If H2 expects `currency: "VND"` and the provider omits the field, never change the pact to a matcher allowing a missing field just to keep the pipeline green. That strips away a requirement the consumer actually depends on.

The proper solution is:

1. Keep H2 pending and record failures during development.
2. Implement the currency field on the provider side.
3. Verify H2 successfully and publish results.
4. Run Can-I-Deploy by version/environment and coordinate deployment order.

## 14. Step-by-step rollout workflow for a new feature

A coordinated scenario between checkout and order:

**Step 1 — Consumer creates new requirement.** The checkout team updates the HTTP client and Pact consumer test to describe the new field. Pact tests run with the real client against a mock server, and the pact is published with an **immutable consumer version and branch**.

**Step 2 — Provider receives signal.** If a contract-changed webhook exists, the out-of-pipeline test job can report fail for H2; the provider team sees exactly what is unsupported. Do not turn this fail into a fake success.

**Step 3 — Provider main continues steady work.** The release pipeline fetches active main pacts and new pacts. Pending on H2 keeps mismatches from blocking the build, while non-pending H1 continues protecting compatibility.

**Step 4 — Provider implements on a feature branch.** Provider branch `feat/currency` runs verification and publishes its own provider branch/version. If it passes, the Broker records acceptance on that branch; this does not by itself mean main or production supports H2 yet.

**Step 5 — Merge and verify main.** After merging, main successfully runs verification for H2 and publishes. H2 content ceases to be pending in the corresponding main branch history for subsequent checks.

**Step 6 — Deploy provider before consumer uses the new requirement.** Use Can-I-Deploy, deployment/release state, and policy to ensure the new provider is safe with production consumers; then record the deployed provider version.

**Step 7 — Deploy new consumer.** Run Can-I-Deploy for checkout C102 to production, ensuring the provider running there has successfully verified H2; after rollout, record the exact consumer version.

**Step 8 — Regression protection.** Once the provider branch has accepted H2, if provider main accidentally drops the currency field, non-pending H2 will fail and turn the provider build red.

This flow does not eliminate the need for cross-team coordination. It **turns the unreadiness of a new feature into an observable state**, instead of letting every new pact break the provider pipeline unnecessarily.

## 15. Limits and activation prerequisites for pending

**Pending is not an “ignore all contract errors” button.** Fully verify:

1. Pacts must be fetched via an **appropriate Broker workflow** where pending is supported.
2. The provider verifier must have **pending enabled** using the active version's mechanism.
3. The Broker needs **consumer main branch**, **consumer versions/branches**, and **provider branch/version** metadata.
4. To build verification history, the provider must **publish results** with accurate version/branch.
5. The pipeline must configure accurate consumer selectors, especially **deployed/released** consumer versions the provider is responsible for supporting.
6. Non-pending-mismatch errors must still be handled normally.
7. Keep **Can-I-Deploy** as a separate deployment gate; a green Pact task does not replace Matrix results.

Remaining risks:

- Missing provider state fixture: tests do not actually measure responses under the right conditions.
- Overly loose pact: verification passes yet the consumer still misbehaves.
- Provider selects wrong pacts: production consumer is not tested.
- Publishing results attached to wrong version: produces inaccurate evidence.
- Broker downtime: insufficient compatibility data; never default to “pass.”
- Webhook job mistaken for provider release job: triggers wrong policy alarms.
- CI config hiding all errors: loses provider failure visibility instead of handling pending properly.

## 16. Diagnosing tricky scenarios

| Symptom | Likely causes | What to inspect |
|---|---|---|
| New pact fails yet provider build is green | Pending working as designed | Whether Broker still received failure for that pact content |
| New pact fails and provider build is red | Pending disabled, pact not pending, or job not in supporting workflow | Pending flag, branch, fetch config, job type |
| Pact used to pass then fails and turns build red | Regression on content already accepted by branch | Verification success history, provider code changes |
| Provider feature branch pass unexpectedly turns main build red | Branch metadata misattached or missing | `pactbroker.providerBranch`, `pact.provider.branch`, provider version |
| Consumer changed version yet pact isn't pending | Pact content unchanged, already has success history | Pact content hash/dedup and verification history |
| New consumer cannot deploy despite green provider CI | Pending mismatch is still failed in Broker | Can-I-Deploy, provider version in target environment |
| WIP pact appears outside selectors | Include WIP feature is enabled | Since date, Broker selection, pending |
| New feature-branch pact is not verified | Selectors don't cover it, WIP disabled, or outside date cutoff | Consumer branch metadata and selection rules |
| Webhook job from new pact is red | Contract-changed pipeline signaling incompatibility | Do not confuse with provider main release pipeline |
| Broker does not record failure | Publish disabled, wrong token, or invalid version | `pact.verifier.publishResults`, auth, provider version |
| Build green yet zero Pacts ran | Empty Pact source/selector or skipped tests | Count of Pacts and interactions actually verified |
| Pact download/Spring startup error turns pipeline red | Infrastructure/test setup error, not pending mismatch | Broker connectivity, state, HTTP target, and stacktrace |

### How to read the Pact verifier report

A helpful report needs at least:

~~~text
Provider: order-service
Provider version: P200
Provider branch: main

Selected pacts:
  checkout H1  -> pending=false -> verification=PASS
  checkout H2  -> pending=true  -> verification=FAIL

Pact verification task:
  PASS (H2 failure did not turn task red)

Results published:
  H1: SUCCESS
  H2: FAILURE
~~~

This is a logical simulation, **not the official log format** of every Pact JVM version. When logs omit pending details, check how to enable verifier debug/diagnostics and inspect information returned by the Broker. Never infer pending purely from an exit code or a green job finish.

### If the build remains red after enabling pending

Read the **root error** before changing configuration:

- Is there a mismatch on a **non-pending** pact?
- Did a **unit test, Spring context, database**, or other test fail?
- Were pacts fetched via Broker with the accurate provider branch?
- Was provider version missing, causing publishing to fail?
- Is the test running as a **contract-changed webhook** rather than the provider release pipeline?
- Is a separate deploy policy or Can-I-Deploy blocking it?

Do not force `ignoreFailures = true` or `continue-on-error` across the whole job; doing so destroys the distinction between supported pacts and new pacts.

## 17. Relationship to Spring Cloud Contract

**Spring Cloud Contract (SCC)** is another contract testing workflow in the Java/Spring ecosystem. It can use a DSL to describe contracts, generate provider tests and stubs, and publish versioned artifacts. However, **pending pacts are a specific mechanism of Pact Broker/Pact provider verifier**, not automatically applicable to every SCC generated test or stub repository.

| Aspect | Pact + Pact Broker | Spring Cloud Contract |
|---|---|---|
| Contract source | Typically from Pact consumer tests | Contract DSL in SCC workflow |
| Provider verification | Verifier reads Pact and matching rules | Generated provider tests per SCC |
| Pending pact | Broker computes from content, branch, verification history | No identical default mechanism |
| Artifact publishing | Pact artifact + verification results by application version | Versioned contract/stub artifacts |
| Deployment gate | Can-I-Deploy based on Matrix when data is present | Must design custom compatibility policy around contract/stub sources |

Do not use the phrase “SCC pending” merely because a generated test was allowed to fail. To achieve an equivalent operational goal, design **gating by version and support tier**, while tracking new contracts not yet ready. Never swap relaxing tests for a properly managed acceptance-history mechanism.

## 18. Analysis exercise: four provider CI runs

Suppose provider order-service is on branch main. The Broker selects three pacts:

- H1: production consumer, previously verified successfully on main.
- H2: new consumer main adding `currency`, never verified successfully on main.
- H3: consumer feature branch, additionally selected via WIP.

Analyze these four runs:

**Run A:** H1 PASS, H2 FAIL, H3 FAIL.

Expected: H1 non-pending succeeds; H2 pending; H3 WIP pending. The Pact verification task can stay green, **yet Broker results for H2/H3 remain failure**. Consumers of H2/H3 cannot yet consider compatibility proven.

**Run B:** Provider implements the feature, H1 PASS, H2 PASS, H3 FAIL.

Expected: task can stay green. If published successfully, H2 is recorded as success on main. H3 remains pending and fails.

**Run C:** Provider re-runs with no code changes, H1 PASS, H2 FAIL, H3 FAIL.

After the Broker received H2 success from main in Run B, H2 is no longer pending on main under acceptance semantics. **H2 FAIL can now turn the task red**; never assume “H2 was once a new pact so it stays exempt forever.”

**Run D:** H1 FAIL, H2 PASS, H3 PASS.

Expected: non-pending H1 protects an already-supported contract, so **the task must turn red** even though H2/H3 have no errors. This shows pending preserves backward compatibility rather than replacing it.

Ask further: if Run B passed only on provider branch `feat/currency` while main has never verified successfully, will Run C on main definitely treat H2 as non-pending? **No**: inspect the **provider branch** history used by the Broker, rather than using a pass from another branch to assume main accepted it.

## 19. Checklist before enabling pending in CI/CD

- [ ] Clearly distinguish **provider changed pipeline** from **contract changed/webhook pipeline**.
- [ ] Provider fetches pacts via Broker with intentional consumer selectors, not a static Pact JSON.
- [ ] **Deployed/released** consumers are selected to protect active integrations.
- [ ] Consumer has accurate version and branch when publishing pacts; main branch is declared properly in Broker.
- [ ] Provider has an immutable version and actual branch when verifying.
- [ ] Enable pending through the Pact JVM integration supported by the active version.
- [ ] When using JVM properties, pass them to the **test JVM**, not just the parent Gradle/Maven process.
- [ ] Enable and verify **publish verification results** in CI.
- [ ] Do not treat pending mismatches as success; failed results must still be recorded.
- [ ] Verify that non-pending pact failures turn the provider task red.
- [ ] Never force all failing tests to turn the job green with `ignoreFailures` or similar mechanisms.
- [ ] Separate **pending status** from **WIP selection**; govern the WIP time window if used.
- [ ] Inspect logs to see how many pacts/interactions actually ran.
- [ ] Never use success on a feature branch to declare main/prod supported without evidence.
- [ ] Keep Can-I-Deploy as the deployment gate by **version and environment**.
- [ ] Maintain isolated provider states and matchers strict enough that failures reflect real integration bugs.
- [ ] When upgrading Pact JVM/Broker, re-verify pending, branch, selectors, and publication APIs against actual versions.

## 20. Official reference documentation

The following pages explain how the Broker computes pending, selects WIP, and lists Java/JVM properties; check against the library version used in your project:

- [Pact Docs — Pending pacts](https://docs.pact.io/pact_broker/advanced_topics/pending_pacts)
- [Pact Docs — Work In Progress pacts](https://docs.pact.io/pact_broker/advanced_topics/wip_pacts)
- [Pact Docs — Provider verification results](https://docs.pact.io/pact_broker/advanced_topics/provider_verification_results)
- [Pact JVM — System properties](https://docs.pact.io/implementation_guides/jvm/docs/system-properties)
- [Pact JVM — JUnit 5 provider integration](https://github.com/pact-foundation/pact-jvm/tree/master/provider/junit5)

---

**Conclusion:** **Pending pacts do not turn a failed verification into a passing one.** They change **how a mismatch impacts the provider build** when the contract content has not yet been accepted by the corresponding provider branch, while the Broker can still receive a **failure** verification result. Once the provider verifies successfully and publishes acceptance, that same contract content becomes a compatibility obligation that must be protected against regressions. Combining pending with **right selectors, controlled WIP, immutable versions and branches, truthful result publishing, and Can-I-Deploy** allows Java/Spring services to deploy independently while still protecting running consumers.
