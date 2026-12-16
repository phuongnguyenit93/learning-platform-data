# Checking a Consumer Before Deploying to an Environment

## 1. Why Check a Consumer Before Deployment?

Suppose `order-service` (consumer) is preparing to release version `C120` to `staging`. This service calls `inventory-service` to read stock levels and `pricing-service` to calculate prices. Consumer tests for C120 have passed against Pact Mock Server, but that only proves the client works with the sample responses inside the pact. It **does not prove** that the provider versions currently running in staging satisfy those contracts.

Staging currently has:

~~~text
inventory-service  -> P41
pricing-service    -> P18
order-service      -> C119
~~~

Consumer C120 may need a new field from inventory or a new response from pricing. If C120 is deployed before verifying compatibility with P41 and P18, real requests may fail even though consumer tests still PASS.

Pact Broker provides the **`can-i-deploy`** command so pipelines can query whether a pacticipant version can be deployed into an environment based on recorded deployed versions and corresponding verification results.

In the case of **deploying a consumer into an environment**, the question to answer is:

> Is the consumer version about to be deployed compatible with the provider versions currently recorded as deployed in the target environment?

This is a pre-deployment control step in the Pact JVM, Pact Broker, and Java/Spring CI/CD workflow. This lesson focuses on the **consumer deployment gate**, not the entire provider release process.

## 2. Distinguishing Version, Branch, and Environment

| Concept | Meaning | Example |
|---|---|---|
| Pacticipant | Application participating in a contract | `order-service` |
| Version | A specific, immutable build | `c120a8f...` or build ID |
| Branch | Git branch that produced the build | `main`, `feature/new-pricing` |
| Environment | Where a version is actually deployed | `staging`, `production` |

**A branch is not an environment.** A consumer version built from `main` is not necessarily running in production. A version might be tested in staging and then deployed to production; each environment must have its own deployment record.

**An environment is not a version either.** `staging` is an environment name and cannot be used as `--version`. If a pipeline publishes every build with version `latest`, the Broker cannot distinguish C120 from C121.

Identify versions using commit SHAs or immutable build/artifact IDs, attach branch via separate metadata, and use consistent environment names across pipelines.

## 3. What Data Does Pact Broker Need to Answer?

`can-i-deploy` does not run consumer tests, does not start providers, and does not send HTTP requests to staging. It **queries published contract data and deployment/verification history**.

To check consumer C120 before deploying to staging, the Broker needs to know:

1. The consumer pacticipant is `order-service`.
2. The exact consumer version is C120.
3. Which providers and interactions C120's pacts describe.
4. Which provider versions are currently recorded as deployed in `staging`.
5. Whether those provider versions have passing verification results for C120's pacts.
6. That version/deployment/verification metadata belongs to the same Broker system and exact pacticipants.

Example matrix:

| Consumer version | Provider version | Environment running provider | Verification against consumer pact |
|---|---|---|---|
| C120 | inventory P41 | staging | PASS |
| C120 | pricing P18 | staging | FAIL |

Because `pricing-service P18` does not yet satisfy C120's pact, **C120 should not be promoted to staging** under this gate policy. Inventory passing does not compensate for pricing failing.

### Why Must Provider Deployments Be Recorded?

If the Broker does not know which provider versions staging is running, it lacks the data needed to identify which versions to check against. A provider verification result with P42 does not prove P41 is compatible; a result with P18 does not prove P19 is compatible.

**Evidence must be attached to the exact version.** Green tests on a different commit do not replace verification for the artifact running in the environment.

## 4. Data Flow from Publishing a Pact to Consumer Deployment

~~~mermaid
flowchart TD
    A["Consumer C120: Pact JVM tests"] --> B["Publish pact + consumer version"]
    B --> C["Pact Broker"]
    D["Provider CI: Spring Boot verification"] --> E["Verify interaction on real provider"]
    E --> F["Publish result with provider version"]
    F --> C
    G["Provider deployment P41/P18 to staging"] --> H["Record deployment"]
    H --> C
    C --> I["Consumer release CI: can-i-deploy C120 to staging"]
    I --> J{"Compatible with deployed provider versions?"}
    J -->|Sufficient PASS evidence| K["Deploy consumer C120"]
    J -->|FAIL or missing evidence| L["Stop gate, investigate"]
    K --> M["Record deployment C120 to staging"]
    M --> C
~~~

The steps follow an order:

1. Consumer CI runs Pact tests and publishes pacts for C120.
2. Provider CI verifies relevant pacts against the real provider implementation and publishes results.
3. When provider versions are deployed to staging, pipelines record the deployment of each version.
4. The consumer release pipeline queries `can-i-deploy` for C120 to staging.
5. Only when the gate meets requirements does the pipeline deploy C120.
6. After the consumer rollout succeeds, the pipeline records the C120 deployment to staging.

**Publishing a pact**, **verifying a provider**, **recording a provider deployment**, **running consumer `can-i-deploy`**, **deploying the consumer**, and **recording a consumer deployment** are distinct activities. They cannot substitute for one another.

## 5. Step 1 — Run Consumer Tests and Publish the Exact Version

Example consumer `order-service` using Spring `RestClient`:

~~~java
@Pact(consumer = "order-service", provider = "inventory-service")
RequestResponsePact availableInventory(PactDslWithProvider builder) {
    return builder
        .given("SKU-42 exists with five units")
        .uponReceiving("order reads available inventory")
        .method("GET")
        .path("/v1/inventory/SKU-42")
        .willRespondWith()
        .status(200)
        .headers(Map.of("Content-Type", "application/json"))
        .body(new PactDslJsonBody()
            .stringValue("sku", "SKU-42")
            .booleanValue("available", true)
            .integerType("quantity", 5))
        .toPact();
}
~~~

This is an illustrative Pact DSL snippet; the project needs Pact JVM/JUnit 5 configuration, tests invoking the real HTTP client against Pact Mock Server, and assertions on the data read by the client. When the test succeeds, the pact artifact represents the expectations of the consumer version being built.

Example publishing via Pact Broker CLI:

~~~bash
# Bash example in CI; variables are provided by the pipeline.
pact-broker publish ./target/pacts \
  --consumer-app-version "$GIT_SHA" \
  --branch "$GIT_BRANCH" \
  --broker-base-url "$PACT_BROKER_BASE_URL"
~~~

Where:

- `GIT_SHA` must identify the exact code/artifact that ran the consumer tests.
- `GIT_BRANCH` is the consumer's branch, not the target environment.
- `./target/pacts` is the directory containing the actual pact artifacts, depending on Maven/Gradle config.
- URL and credentials must be supplied via CI secrets/configuration; never hard-code tokens in the repository.

Do not publish stale pacts left over in the build directory after a consumer test failure. Ensure the artifacts belong to **this exact build C120** and that tests passed.

## 6. Step 2 — Provider Verification Must Provide Evidence for the Exact Provider Version

Provider `inventory-service` can run Pact verification in Spring Boot/JUnit 5:

~~~java
@Provider("inventory-service")
@PactBroker
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class InventoryProviderPactTest {

    @LocalServerPort
    int port;

    @Autowired
    InventoryFixture fixture;

    @BeforeEach
    void setTarget(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @State("SKU-42 exists with five units")
    void availableSku() {
        fixture.replaceSku("SKU-42", 5);
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verifyInteraction(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
~~~

This is an **illustrative code skeleton**, requiring imports, Pact JVM/JUnit 5 dependencies, Broker URL/auth/selectors, and an `InventoryFixture` class provided by the project. Provider tests must run against the real Spring application and an isolated test database.

Verification results must be published under the provider version being tested. Example metadata meaning:

~~~text
provider pacticipant = inventory-service
provider version     = P41
provider branch      = main
verification result  = PASS/FAIL for order-service C120 pact
~~~

If provider verification only runs locally or CI fails to publish results, the Broker has no corresponding evidence for the consumer release gate to rely on. **JUnit PASS and Broker knowing PASS are two different things.**

Similarly, if provider P42 was verified while staging is running P41, you cannot assume P41 is compatible.

## 7. Step 3 — Record Provider Versions Deployed in the Environment

Suppose `inventory-service P41` rolled out successfully to staging. The provider pipeline needs to record:

~~~bash
pact-broker record-deployment \
  --pacticipant inventory-service \
  --version "$INVENTORY_VERSION" \
  --environment staging \
  --broker-base-url "$PACT_BROKER_BASE_URL"
~~~

Similarly, when `pricing-service P18` has been deployed:

~~~bash
pact-broker record-deployment \
  --pacticipant pricing-service \
  --version "$PRICING_VERSION" \
  --environment staging \
  --broker-base-url "$PACT_BROKER_BASE_URL"
~~~

These are illustrative CLI commands, unexecuted; flags and authentication methods must match the Pact Broker CLI version in use.

**Only record after the deployment succeeds.** If P41 is recorded as deployed to staging before the rollout actually finishes, the consumer gate might evaluate against a version different from the provider serving requests.

When canary/blue-green or multiple coexisting replicas/versions are involved, record environment state according to the actual deployment model and Broker capabilities. Do not simply pick the latest version in Git and treat it as the running version.

### A Deployment Record Is Not a Verification Result

Two different pieces of data:

| Data | Meaning |
|---|---|
| Verification P41 against C120 = PASS | Provider P41 satisfied consumer C120's pact during the corresponding test run |
| Deployment P41 to staging | Provider version P41 has been recorded as running in staging |

A version can be verified without being deployed. A version can be deployed without having verification for C120's new pact. The consumer gate needs **both deployed version information and compatibility evidence**.

## 8. Step 4 — Query `can-i-deploy` for the Consumer Version

When consumer C120 is ready for staging, the command takes the form:

~~~bash
pact-broker can-i-deploy \
  --pacticipant order-service \
  --version "$CONSUMER_VERSION" \
  --to-environment staging \
  --broker-base-url "$PACT_BROKER_BASE_URL"
~~~

This is the **consumer deployment check** command:

- `--pacticipant order-service`: the consumer preparing to deploy.
- `--version`: the exact consumer version, e.g., C120.
- `--to-environment staging`: target environment.
- The Broker uses deployment records to identify provider versions currently recorded in staging and checks whether compatibility evidence exists with C120.

Never pass a branch name to `--version`. `CONSUMER_VERSION` must match the version used when publishing the pact. If you publish pact C120 but query `can-i-deploy` with the string `main`, the Broker is being asked about a different version.

### What Does the Gate Check?

For consumer C120, the Broker must inspect the provider pacticipants that C120 depends on and the provider versions deployed in the target environment. For each required relationship, appropriate verification evidence must exist. A new provider version verified only against a different consumer version does not automatically prove this relationship PASSes.

Outcomes may present as:

- **PASS:** relevant relationships have required compatibility evidence per Broker data and gate policy.
- **FAIL:** there is a verification mismatch or evidence indicating incompatibility.
- **Unknown/insufficient data or query error:** missing deployment record, missing pact/version/verification, wrong environment name, or connectivity/permission error.

Exact names and exit codes depend on the CLI/Broker version. What matters is **never interpreting missing data as PASS**.

## 9. Matrix Example: Consumer Has Two Providers

Consumer C120 uses:

- `inventory-service` P41 in staging.
- `pricing-service` P18 in staging.

Verification results:

| Provider deployed in staging | Result against C120 | Meaning |
|---|---|---|
| inventory-service P41 | PASS | Inventory provider satisfies the contract |
| pricing-service P18 | FAIL | Pricing provider does not satisfy the contract |

Conclusion: **C120 should not be deployed to staging yet** per release policy, even though one of the two providers PASSed.

After the pricing team fixes the bug and releases P19:

| Provider version | Staging deployment | Verification against C120 |
|---|---|---|
| inventory-service P41 | Deployed | PASS |
| pricing-service P19 | Deployed after rollout | PASS |

Now `can-i-deploy` can be queried again for C120. If all required relationships have PASS evidence and no relevant data is missing, the gate can allow deployment.

Note: this example assumes provider P19 was verified against **the exact pact C120**. A PASS against consumer C119 or an old pact does not replace evidence for C120.

## 10. Consumer Deployment Gate Differs from Provider Deployment Gate

Pact Broker supports compatibility checks in both directions, but the questions and sets of environment versions differ:

| Activity | Version about to be deployed | Environment versions to check against |
|---|---|---|
| Deploy consumer | Consumer C120 | Provider versions currently deployed in the environment |
| Deploy provider | Provider P50 | Consumer versions currently deployed in the environment |

For example:

- When deploying `order-service C120`, check C120 against currently running provider versions.
- When deploying `inventory-service P50`, check P50 against currently running consumer versions that depend on inventory.

Do not confuse the two directions. Provider P50 being compatible with C120 does not mean consumer C120 is compatible with all other deployed provider versions. Nor does consumer C120 passing against P41 mean P50 can be deployed safely without running the provider gate.

## 11. Step 5 — Deploy the Consumer and Record the Deployment

If `can-i-deploy` returns a satisfactory result:

1. Only then does the pipeline proceed to deploy the tested C120 artifact.
2. Monitor rollout/health checks per system policy.
3. Only when the deployment genuinely succeeds, record version C120 in staging:

~~~bash
pact-broker record-deployment \
  --pacticipant order-service \
  --version "$CONSUMER_VERSION" \
  --environment staging \
  --broker-base-url "$PACT_BROKER_BASE_URL"
~~~

Do not record the deployment immediately after `can-i-deploy` PASSes but before the artifact has rolled out. **Gate PASS is permission to proceed**, not evidence that deployment has completed.

### What if Deployment Fails Midway?

If the C120 rollout fails and the system continues running C119, do not record C120 as successfully deployed. The environment record must reflect the actual version. If some replicas are already running C120 while the rest remain on C119, handle it according to your organization's rollout policy and environment modeling capabilities; do not record a simplified state that misrepresents reality.

### What if a Rollback Occurs?

When rolling back to C119, update the deployment record according to current Broker tools/workflows so the environment reflects the actual version again. Do not delete C120's pact or verification history just because of a rollback; they remain valuable for investigation and release management.

## 12. Designing the Consumer Release Pipeline

~~~mermaid
flowchart TD
    A["Checkout consumer commit C120"] --> B["Build + unit tests"]
    B --> C["Pact JVM consumer tests"]
    C --> D["Publish Pact C120"]
    D --> E["Build/deploy candidate to release workflow"]
    E --> F["can-i-deploy order-service C120 to staging"]
    F --> G{"Gate PASS?"}
    G -->|No / Unknown| H["Stop rollout, investigate Broker evidence"]
    G -->|Yes| I["Deploy consumer artifact C120"]
    I --> J{"Rollout/health checks succeed?"}
    J -->|No| K["Rollback or keep running version; do not record C120"]
    J -->|Yes| L["record-deployment order-service C120 staging"]
    L --> M["Monitor environment and prepare next release"]
~~~

Steps to guarantee:

- The deployed artifact is the built/tested artifact; never rebuild different code after the gate and deploy it while keeping the old version identifier.
- Pact publishing uses the exact consumer version.
- Provider deployments in the Broker reflect the target environment.
- The gate runs before deployment.
- Deployment recording runs after a successful rollout.
- On failure, the pipeline preserves logs and exit codes to distinguish FAIL from connectivity/missing-data errors.

## 13. Fail-Fast Bash Example in CI

~~~bash
set -euo pipefail

if [ -z "$PACT_BROKER_BASE_URL" ]; then exit 1; fi
if [ -z "$CONSUMER_VERSION" ]; then exit 1; fi

# Consumer tests and pact publishing must complete before this step.
pact-broker can-i-deploy \
  --pacticipant order-service \
  --version "$CONSUMER_VERSION" \
  --to-environment staging \
  --broker-base-url "$PACT_BROKER_BASE_URL"

# Only run deploy if the gate returns success.
./deploy-order-service.sh "$CONSUMER_VERSION" staging

# Only record after the deploy script/rollout succeeds.
pact-broker record-deployment \
  --pacticipant order-service \
  --version "$CONSUMER_VERSION" \
  --environment staging \
  --broker-base-url "$PACT_BROKER_BASE_URL"
~~~

This is an **illustrative Bash template**, not a script executed in the repository. `deploy-order-service.sh` is an organizational placeholder. Authentication, CLI version, logging, controlled retries, and health checks must be configured. `set -euo pipefail` stops the pipeline when the gate or deployment command fails, though rollback handling and actual deployment recording still need dedicated handling.

Do not use:

~~~bash
# Wrong: ignores the gate and continues deployment anyway.
pact-broker can-i-deploy ... || true
./deploy-order-service.sh ...
~~~

If a team wants an exception/override mechanism, it must be an approved, audited workflow and must not falsify the Broker result as PASS.

## 14. Why Are Green Consumer Tests Insufficient?

Consumer Pact tests normally run against **Pact Mock Server**. The Mock Server returns responses matching declared interactions, helping verify:

- The client builds the right HTTP method/path/headers/body.
- The client parses responses and handles data correctly.
- Error branches described in the consumer contract are handled.

However, the Mock Server is not the provider running in staging. It does not tell you:

- Whether the deployed provider version includes a required field.
- Whether the provider made a breaking change to status/headers/body.
- Whether another provider dependency also satisfies its contract.
- Whether the Broker holds a verification record for the current version.

`can-i-deploy` adds a question about **compatibility between the version about to be deployed and the versions recorded in the environment**. It relies on published evidence and does not replace the tests that generate that evidence.

## 15. Why Not Use “Latest Main” to Represent Providers in Staging?

~~~text
inventory-service:
  P41 branch main -> deployed staging
  P42 branch main -> latest build, not deployed
~~~

If the release gate uses P42 simply because it is the latest version on main, it might return PASS while staging is actually running P41. Conversely, P42 might PASS while P41 has never been verified against C120.

**Deployment records** answer which version is actually running. Branch selectors help select pacts for provider verification, but do not replace environment information. Do not treat the following concepts as equivalent:

- Latest consumer/provider version.
- Version on the main branch.
- Most recently verified version.
- Version currently deployed in staging/production.

## 16. How to Handle Missing Data?

| Situation | Risk | Action |
|---|---|---|
| Provider deployment to staging not recorded | Broker does not know which version to compare against | Fix provider deployment pipeline to record exact version |
| Provider version deployed but C120 unverified | No compatibility evidence | Run provider verification for pact C120 and publish result |
| Consumer published with SHA C120 but gate asks for C119 | Gate checks the wrong artifact | Use exact published consumer version |
| Pact published to a different Broker than the gate queries | Data from different sources | Standardize endpoint/credentials/tenant |
| Environment recorded as `stg` while gate queries `staging` | May query the wrong environment | Standardize environment names |
| New provider deployed while old deployment record remains | Gate may evaluate a version no longer running | Record deployment after successful rollout |
| Provider pacticipant/version missing | Insufficient dependency data | Check consumer pact and provider onboarding process |
| Broker unreachable | Cannot determine compatibility | Stop gate or apply controlled incident procedure |

Do not interpret `Unknown` or connection errors as PASS. A release gate is only valuable when it has enough data to answer the right question.

### New Environment With No Deployment Records Yet

When onboarding `qa-blue` or `staging` for the first time, you need to:

1. Identify the provider versions actually running in the environment.
2. Record the deployment of each provider version after its rollout has succeeded.
3. Ensure required pacts and verification records exist.
4. Only then use consumer `can-i-deploy` as a gate.

Do not fabricate deployment records for all providers just to make the release gate pass. If a new environment lacks data, establish a transparent bootstrap process.

## 17. New Consumer Depends on Multiple Providers

For example, C120 calls three providers:

| Provider | Version deployed in staging | Result against C120 |
|---|---|---|
| inventory-service | P41 | PASS |
| pricing-service | P18 | PASS |
| customer-service | P32 | No verification |

You cannot conclude C120 is fully compatible solely because the first two relationships PASSed. The customer-service relationship is missing evidence. The pipeline needs to verify:

- Does C120 actually contain a pact with customer-service?
- Was the pact published under the exact version?
- Was provider P32 verified against that pact?
- Is there an issue with selectors, provider deployment records, or Broker data?

If a consumer pacticipant has no dependency on a service, the release gate does not need to invent a fake relationship. Conversely, if a real dependency exists and lacks data, address the gap instead of ignoring it.

## 18. Does Staging PASS Mean Production Will PASS Too?

**Not automatically.** Staging and production may be running different provider versions:

~~~text
staging:
  inventory P41
  pricing P19

production:
  inventory P39
  pricing P18
~~~

C120 passing when checked against provider versions in staging does not prove compatibility with versions in production. When deploying the consumer to production, you must re-run `can-i-deploy` with `--to-environment production`, based on production's deployment records.

Example:

~~~bash
pact-broker can-i-deploy \
  --pacticipant order-service \
  --version "$CONSUMER_VERSION" \
  --to-environment production \
  --broker-base-url "$PACT_BROKER_BASE_URL"
~~~

Environment is **the argument determining the scope of versions being checked against**. Never use a staging result in place of the production gate.

## 19. Distinguishing Deployment, Release, and Branch

In Pact Broker, deployment and release records serve different roles depending on the workflow:

- **Deployment:** a version deployed to a specific environment.
- **Release:** a version distributed per the organization's release convention, which may differ from deploying to a given environment.
- **Branch:** which Git branch the version was built from.

If your organization uses environments and the `record-deployment` command, record real deployments. If using a release-record workflow, understand clearly how your operating Broker and CLI version select versions by released state. Never replace all deployments with a `prod` tag or `main` branch name.

Environment names must be consistent, e.g., `staging` and `production`. If different repositories use `stage`, `stg`, and `preprod` for the same system, the consumer gate may query an unrecorded environment.

## 20. Relationship to Branch Selectors and WIP Pacts

Branch selectors and WIP pacts are primarily useful in **provider CI**, where you need to select which consumer contracts to verify when the provider changes. Consumer `can-i-deploy` asks a different question: **is this consumer version compatible with the provider versions deployed in the target environment?**

Therefore:

- `mainBranch` helps the provider select pacts from the main branch.
- `matchingBranch` helps the provider select pacts from corresponding branches when appropriate.
- WIP helps the provider get early feedback on new pacts outside the explicit selector set.
- `deployedOrReleased` and deployment records help identify consumer versions actively in use.
- Consumer `can-i-deploy` uses the environment to know which provider versions are currently deployed.

Do not use WIP as a substitute for deployment records; do not use branch selectors as a substitute for `can-i-deploy`.

## 21. A Pending Pact Does Not Automatically Allow Consumer Deployment

Suppose provider CI has a WIP pact from consumer C120. Verification FAILs, yet the pact is handled under pending semantics, so the provider main build can still continue.

This only states that **the current provider branch does not necessarily have to be blocked by an evolving new expectation**. It does not prove that the provider version deployed in staging already satisfies C120.

When consumer release CI queries `can-i-deploy` for C120, the Broker must evaluate the provider versions deployed in the environment. If they lack compatibility evidence, the consumer deployment gate must not treat a pending FAIL as a PASS.

**Pending lets provider development keep pace; `can-i-deploy` protects real deployments.** Do not conflate the two goals.

## 22. Ensuring the Same Artifact Is Tested and Deployed

A critical CI bug is:

~~~text
Build C120 -> publish pact
Test C120 -> PASS
can-i-deploy C120 -> PASS
Rebuild from newer main -> artifact C121
Deploy artifact C121 but record-deployment C120
~~~

The Broker will believe C120 is running even though the real artifact is C121. When an incident occurs, the compatibility matrix and deployment history are no longer trustworthy.

Instead:

1. Build the artifact once under version C120.
2. Run unit/consumer tests and publish the pact tagged C120.
3. Carry the exact artifact C120 through testing/gating steps.
4. Deploy only that exact artifact C120 after the gate PASSes.
5. Record deployment C120 after a successful rollout.

If artifact building depends on environment variables, profiles, or post-gate packaging steps, identify the actual artifact accurately. A version is not just a Git label if artifacts can vary for the same commit.

## 23. Investigating When the Consumer Gate Fails

~~~text
Can I deploy order-service version C120 to staging?
Result: not allowed
Reason: inventory-service version P41 has no successful verification
       for the relevant order-service pact
~~~

This is a **conceptual output example**, not the exact string printed by every CLI version.

Investigation order:

1. Verify `order-service C120` is the exact version that published the pact.
2. Verify the consumer pact contains the expected dependency on `inventory-service`.
3. Check that staging has a deployment record for `inventory-service P41`.
4. Check that provider verification ran against P41, not P42.
5. Check that the verification result matches the exact pact version/content of C120.
6. If there is no result, run appropriate provider verification and publish.
7. If FAIL, read request/response mismatches, provider states, and matching rules.
8. Only re-query the gate after data has been accurately fixed/updated.

Never edit pact JSON or create fake verification records to bypass the gate. If an emergency exception is required, the override process must have separate authorization, justification, expiration, and audit.

## 24. Common Mistakes

| Mistake | Consequence | Right approach |
|---|---|---|
| Running only consumer Pact tests then deploying | Fails to check running provider versions | Run consumer `can-i-deploy` before deployment |
| Not publishing provider verifications | Broker lacks compatibility evidence | Publish results with exact provider version |
| Not recording provider deployments | Broker does not know environment versions | Record after every successful provider rollout |
| Using branch as version | Cannot distinguish builds | Immutable version, separate branch metadata |
| Gate queries `latest` instead of C120 | Checks wrong consumer artifact | Use exact published/built version |
| Using staging PASS for production | Ignores different provider versions | Separate gate per environment |
| Recording consumer deployment before rollout | Broker records false state | Record after rollout succeeds |
| Gate returns Unknown yet deployment proceeds | Missing evidence treated as compatible | Stop or follow transparent exception workflow |
| Swallowing `can-i-deploy` exit code | CI continues despite gate FAIL | Fail-fast and preserve reason |
| Provider P42 PASSes while staging runs P41 | Evidence does not match real version | Record and verify exact provider version |
| Selecting only main pacts in provider CI | May miss consumers deployed with older versions | Use appropriate selectors/deployment metadata |
| Treating pending WIP FAIL as PASS | New consumer may deploy against unsupported provider | Distinguish pending from deployment compatibility |

## 25. Exercise: Gating Consumer C120 to Staging

**Context:** `order-service` is preparing to promote C120 to staging. It uses:

- `inventory-service` P41 deployed in staging.
- `pricing-service` P18 deployed in staging.

The Broker holds results:

| Relationship | Verification against C120 |
|---|---|
| C120 ↔ inventory P41 | PASS |
| C120 ↔ pricing P18 | FAIL |

### Tasks

1. Write the `pact-broker can-i-deploy` command for `order-service C120` to `staging`.
2. Explain why passing consumer tests does not allow skipping provider verification.
3. The pricing team releases P19 and deploys it to staging. List the steps needed for the Broker to know P19 is running and compatible with C120.
4. Once both provider versions have PASS evidence, describe the order of deploying C120 and `record-deployment`.
5. Suppose C120 passed staging, but production runs inventory P39/pricing P17. Which gate must run before production?
6. If the Broker has no deployment record for pricing P18, why can this state not be considered PASS?
7. If the pipeline deploys artifact C121 while recording C120, what is the consequence for the release gate and audit?
8. Distinguish the consumer deployment gate from the provider deployment gate.
9. Explain why a WIP pending FAIL does not prove C120 is compatible with provider versions in staging.

### Suggested Resolution Order When Pricing P18 FAILs

~~~text
1. Hold C120 from deploying to staging.
2. Investigate the C120 <-> P18 mismatch.
3. Fix the pricing provider and create version P19.
4. Run provider verification on exact P19 against pact C120.
5. Publish P19/C120 verification.
6. Deploy P19 to staging.
7. Record deployment pricing-service P19 staging.
8. Re-run can-i-deploy order-service C120 to staging.
9. If the gate PASSes, deploy C120.
10. After rollout succeeds, record deployment order-service C120 staging.
~~~

This is an example flow; in practice, the order of provider deployment and verification can be organized differently depending on workflow. The mandatory point is that **the gate must evaluate the exact provider versions that will be present in the environment when the consumer is deployed**.

## 26. Checklist Before Deploying a Consumer to an Environment

- [ ] Consumer tests succeeded on the exact source/artifact.
- [ ] Pact artifacts were published with the exact consumer version and branch.
- [ ] Provider verification ran on relevant provider versions.
- [ ] Verification results were published, tied to the exact provider version.
- [ ] Broker has deployment records of the provider versions actually running in the target environment.
- [ ] Environment name in the gate matches the name used to record deployments.
- [ ] The `can-i-deploy` command uses the exact consumer pacticipant and published version.
- [ ] The gate runs **before** consumer deployment.
- [ ] FAIL/Unknown or connectivity errors are not turned into PASS.
- [ ] The deployed artifact is the exact artifact tested/gated.
- [ ] Health checks/rollout confirm deployment success.
- [ ] Only after success is the consumer deployment recorded in the environment.
- [ ] Rollbacks/partial rollouts are accurately reflected in deployment metadata.
- [ ] Production has its own gate; staging results are not reused.
- [ ] Pending/WIP is not misunderstood as compatibility for consumer deployment.
- [ ] Version, environment, and gate result logs exist for investigation/audit.

## 27. Summary

**Checking a consumer before deploying to an environment** is the step of asking Pact Broker whether the consumer version about to be deployed is compatible with the provider versions recorded as deployed in the target environment. Consumer Pact tests produce the contract; provider verification produces evidence that the provider satisfies the contract; deployment records show which versions are actually running; `can-i-deploy` combines that data to support the pre-rollout decision.

With Java/Spring, the consumer can use Pact JVM to test its HTTP client, the provider uses Pact verification with Spring Boot/JUnit 5 to verify the real implementation, and CI/CD calls the Broker CLI before and after deployment. **Use immutable versions, record deployments at the right time, query the right environment, and never treat missing evidence as PASS.** After the gate grants permission, deploy the exact tested artifact and only record the consumer deployment once rollout succeeds. This is how contract testing turns from an isolated set of tests into a traceable release condition across independently deployed services.
