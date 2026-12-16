# Recording `record-deployment` After a Successful Deployment

## Lesson Objectives

In a contract testing workflow with **Pact and Pact Broker**, checking pre-deployment compatibility is only half the lifecycle. Once an application version is genuinely placed into an environment, the organization must **accurately record which version is deployed where**. Skipping this step can cause Pact Broker to evaluate the next deployment against stale environment state, leaving compatibility decisions out of step with reality.

This lesson focuses on the **`record-deployment`** command and when to invoke it in CI/CD for Java/Spring applications. After this lesson, you will be able to:

- Distinguish **pre-deployment checking**, **executing deployment**, and **recording deployment after success**.
- Explain why deployments should only be recorded after the system confirms the version is deployed per operational criteria.
- Use the Pact Broker CLI to record the exact participant, version, and environment.
- Connect provider verification, `can-i-deploy`, the deployment job, and deployment recording into a traceable flow.
- Handle failed deployments, partial rollouts, rollbacks, redeployments, and temporary Broker unavailability.
- Avoid confusing a deployment record with a release record, verification result, or Pact publication.
- Design least-privilege CI permissions and reconciliation mechanisms so Broker data does not drift from the real environment.

## 1. Why Must Deployment Be Recorded After Rollout?

Suppose the system has two applications:

- **Checkout** is the consumer, calling Pricing to retrieve product prices.
- **Pricing** is the provider, exposing a pricing API via Spring Boot.
- **Pact Broker** stores Pacts, provider verification results, and version lifecycle info.

Before releasing, Pricing candidate `P310` ran provider verification against the required Pacts and yielded a compatible result. The pipeline also checked deployability of the candidate into `production`.

Next, the system successfully deploys Pricing `P310`'s container/image. If the pipeline **fails to record the deployment**, the Broker may continue believing production is running `P307`. Another pipeline will then select or evaluate consumer versions using outdated data.

The right flow:

1. Verify the candidate and relevant contracts.
2. Check deployability into the target environment.
3. Execute the deployment.
4. Wait for the system to confirm deployment success according to defined criteria.
5. Record **the exact provider version** placed into the environment.
6. Continue smoke tests/monitoring and handle rollback if needed.

**A deployment record is data about actual deployment state.** It does not start applications, verify Pacts, or prove application health. Pipelines must create the record after the deployment action has succeeded.

## 2. Distinguishing Four Types of Evidence in Pact Broker

| Artifact or action | Question answered | Timing |
| --- | --- | --- |
| **Pact publication** | Which expectations did this consumer version publish for the provider? | After consumer contract tests run and the Pact is published |
| **Provider verification result** | Did a specific provider version satisfy specific Pact content? | After the verifier actually executes and publishes the result |
| **`can-i-deploy`** | Does the candidate version have enough compatibility evidence to enter the target environment? | Before deployment |
| **`record-deployment`** | Which version was deployed into which environment? | After deployment succeeds per policy |

These four actions relate to one another, yet do not replace one another:

- Publishing a Pact does not mean the provider verified it.
- Provider verification PASS does not mean the candidate was deployed.
- `can-i-deploy` PASS is permission to proceed based on current data, not the deployment action itself.
- `record-deployment` does not turn a verification FAIL into PASS and does not replace smoke tests.

~~~mermaid
flowchart TD
    A["Consumer publishes Pact"] --> B["Provider verification"]
    B --> C["Publish verification result"]
    C --> D["can-i-deploy candidate to production"]
    D --> E{"Allowed to deploy?"}
    E -- "No" --> X["Stop, address incompatibility or missing evidence"]
    E -- "Yes" --> F["Deploy actual artifact"]
    F --> G{"Deployment meets success criteria?"}
    G -- "No" --> H["Do not record deployment; handle failure/rollback"]
    G -- "Yes" --> I["record-deployment exact version + environment"]
    I --> J["Smoke tests, monitoring, and audit"]
~~~

**Recording timing is critical:** recording before deploy creates a false state; recording after successful deploy keeps the Broker aligned with the environment.

## 3. Participant Version Must Match the Deployed Artifact Exactly

Pact Broker identifies a participant by name and version. In pipelines, the version must be tied to **an immutable build** that can be traced.

Example:

~~~text
Pacticipant: pricing
Candidate version: P310
Source commit: 8c2e9f1...
Container image:
  registry.example.test/pricing@sha256:abc123...
Environment: production
~~~

In this example:

- `pricing` is the participant name, which must match the provider name used during publishing/verifying.
- `P310` is the build-identifying version. This is just an illustrative code; projects may use commit SHAs, build IDs, or artifact versions.
- Commit and image digest allow tracing back to exact source code and artifact.
- `production` is the environment consistently configured and used in Pact Broker.

**Never use `latest`, `main`, or a branch name in place of an immutable version.** The `main` branch moves with commits; `latest` may point to a different artifact tomorrow. If provider verification was published for `P310` while the deployment record specifies `P311`, the Broker cannot know they are the same build just because the version numbers are close.

One version string must be used consistently across steps:

~~~text
Build Pricing
  version = P310
      |
      +--> Publish/verify metadata for P310
      |
      +--> Build image tagged/resolved to P310
      |
      +--> Deploy that exact image
      |
      +--> record-deployment pricing P310 production
~~~

If the system uses image digests as artifact identifiers, standardize how digests map to participant versions and store that mapping in build metadata. Never let the deployment job compute a different version from the verification job.

## 4. Syntax of `record-deployment`

Pact Broker CLI provides a command to record a deployed version:

~~~bash
pact-broker record-deployment \
  --pacticipant pricing \
  --version P310 \
  --environment production
~~~

Meaning:

- `--pacticipant pricing`: participant deployed.
- `--version P310`: exact version of the deployed artifact.
- `--environment production`: environment the deployment record should reflect.

This is a CLI command example; Broker URL and authentication credentials must be configured for your project environment, usually via CLI configuration or CI secrets. Never write tokens directly into source code, shared command history, or build logs.

Before using in a real project, confirm:

1. The Pact Broker in use supports environments and the corresponding `record-deployment` operation.
2. The `production` environment has been created/configured in the Broker if required by your deployment setup.
3. Participant name `pricing` matches the published name exactly.
4. Version `P310` was published/verified with that exact identifier.
5. The deployment job actually deploys artifact P310, not a mutable tag pointing dynamically to another image.

### 4.1. Recording Consumer Deployments Is Also Important

Example where Checkout Web is the deployed consumer:

~~~bash
pact-broker record-deployment \
  --pacticipant checkout-web \
  --version C220 \
  --environment production
~~~

Recording consumer deployments tells the Broker which Checkout version is running so it can select the right Pacts in future compatibility checks. Not only providers need deployment records.

If a Mobile app is distributed to users via a release mechanism, a **release record** may be needed instead of a deployment record depending on lifecycle and environment model. The two concepts are not synonymous; the sections below clarify the distinction.

## 5. Standard Ordering in CI/CD

A Pricing deployment pipeline should execute in sequence:

### Step 1 — Build and Identify the Artifact

- Build the Spring Boot application.
- Run unit/integration tests.
- Package the artifact/container image.
- Assign an immutable version, e.g., `P310`.
- Store commit SHA, image digest, and build URL for traceability.

### Step 2 — Provider Verification

- Fetch Pacts to verify from the Broker per project selectors.
- Prepare provider states and isolated test data.
- Run Pact JVM provider verification against Pricing's implementation.
- Publish results with exact provider version `P310`.

### Step 3 — Check Deployability

Example:

~~~bash
pact-broker can-i-deploy \
  --pacticipant pricing \
  --version P310 \
  --to-environment production
~~~

The command asks the Broker whether `P310` has sufficient compatibility evidence with consumer versions relevant to production under current data and policy.

If the command fails due to a verification FAIL or missing evidence, the pipeline must stop per policy. Never bypass the error by prematurely recording a deployment to make Broker state appear updated.

### Step 4 — Execute Deployment

For example, deploying Pricing containers into Kubernetes or an equivalent platform. The job must wait until defined success conditions are met, such as:

- Deployment controller reports rollout complete.
- New ReplicaSet reaches the policy-required ready replica count.
- Pods run the image digest corresponding to P310.
- Readiness probes succeed.
- Critical smoke checks confirm the API can serve requests.

Specific criteria depend on the platform. A `kubectl apply` returning exit code 0 **is not enough** to conclude the version is serving successfully.

### Step 5 — Record Deployment

Only after the deployment job confirms success, run:

~~~bash
pact-broker record-deployment \
  --pacticipant pricing \
  --version P310 \
  --environment production
~~~

After the command succeeds, save the record's log/metadata alongside the deployment ID and artifact digest. This serves as proof that the Broker was updated with the deployed version.

### Step 6 — Post-Deployment Monitoring

Continue smoke tests and monitor error rates, latency, logs, and alerts. If rollback is necessary, update deployment status to reflect the actual post-rollback version per Broker mechanisms and project policy.

## 6. Workflow Example for a Java/Spring Application

Pact provider tests in Pricing can use Spring Boot and Pact JVM:

~~~java
@Provider("pricing")
@PactBroker(
    url = "https://pact-broker.example.test"
)
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class PricingProviderPactTest {

    @LocalServerPort
    int port;

    @Autowired
    PriceRepository repository;

    @BeforeEach
    void setTarget(PactVerificationContext context) {
        context.setTarget(
            new HttpTestTarget("localhost", port)
        );
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verify(PactVerificationContext context) {
        context.verifyInteraction();
    }

    @State("sku-42 has a VND price")
    void priceExists() {
        repository.deleteBySku("sku-42");
        repository.save(
            new PriceEntity("sku-42", 199000L, "VND")
        );
    }

    @AfterEach
    void cleanup() {
        repository.deleteBySku("sku-42");
    }
}
~~~

This is an illustrative skeleton: imports, Pact JVM/JUnit 5 dependencies, Broker configuration, test datasource, and real application classes are required. `PriceRepository` and `PriceEntity` belong to the project. Tests should use isolated provider states and ensure data is committed so HTTP requests to the random port see the fixture.

**Pact verification and `record-deployment` are two tasks at two different layers:**

- Java tests verify that the Pricing API genuinely returns compliant responses.
- The CI job publishes verification results tied to P310.
- The deployment platform rolls out artifact P310.
- The post-deploy CI job calls `record-deployment` to update environment state.

Never put `record-deployment` inside `@AfterEach`, a provider state handler, or a test method. A unit/contract test is not the source of truth for which artifact production deployed.

## 7. Defining What Counts as a Successful Deployment

The phrase “deploy succeeded” must have a technical definition in the pipeline. Otherwise, different teams may record deployments at inconsistent moments.

### 7.1. Commonly Used Criteria

| Deployment model | Conditions usable for confirmation |
| --- | --- |
| Kubernetes Deployment | Rollout complete, new replicas Ready, exact image digest |
| VM/service manager | Service running exact artifact, health checks and smoke tests pass |
| Container platform | New revision confirmed healthy by platform and receiving traffic per policy |
| Blue/green | Green environment validated and traffic switched per release step |
| Serverless | New function/version published and alias/route points to exact version per policy |
| On-premise | Installer confirms exact package/version installed and service active |

No single criterion fits every platform. The organization must define **the state-transition point** at which a version is considered deployed into the environment.

### 7.2. Do Not Record Just Because an Artifact Was Created

The following situations are insufficient:

- Build created the image, yet has not deployed it.
- Image was pushed to a registry, yet not scheduled to run.
- Manifest was applied, yet pods are not Ready.
- Canary receives 1% traffic while policy only records deployment when rollout completes.
- Deployment job submitted a request to the platform, yet the platform has not confirmed.
- Smoke tests failed and rollout was aborted.

If the organization wants to record a version as soon as a canary starts, it must clearly define an environment or deployment model reflecting that phase. Never use the `production` label as if a full rollout succeeded when only a fraction of traffic runs the new version.

## 8. Rolling, Canary, and Coexisting Versions

In real rollouts, two versions can serve requests concurrently:

~~~text
Production Pricing:
  P307: 3 replicas, serving traffic
  P310: 2 replicas, just entering rollout
~~~

If the Broker is updated as if P310 completely replaced P307 while P307 still serves consumers, deployment metadata may fail to represent the state needing protection.

How to organize this depends on Pact Broker capabilities and the organization's environment model:

- If the Broker/environment model supports representing concurrent deployments, record accordingly.
- If the platform currently tracks only one active version per participant/environment in that workflow, use supplementary deployment inventory or an appropriate environment/participant model so coexistence information is not lost.
- Consider P307 departed from production only once real traffic and workloads have stopped serving that version.
- Verify whether selectors and `can-i-deploy` capture all versions needing support during rollout.

**Do not assume a single `record-deployment` call always describes every replica or every canary route.** The command records a deployed version at the participant/environment level; managed granularity depends on the Broker, CLI, and how the organization defines environments.

### 8.1. Safe Rollout Example

~~~mermaid
flowchart TD
    A["P310 passes provider verification"] --> B["can-i-deploy P310 to production"]
    B --> C{"PASS?"}
    C -- "No" --> X["Do not start rollout"]
    C -- "Yes" --> D["Deploy canary P310"]
    D --> E["Readiness + smoke + metrics"]
    E --> F{"Canary meets policy?"}
    F -- "No" --> R["Rollback canary, keep P307"]
    F -- "Yes" --> G["Expand rollout P310"]
    G --> H{"Full rollout succeeds?"}
    H -- "No" --> R
    H -- "Yes" --> I["Confirm P310 deployed"]
    I --> J["record-deployment P310"]
~~~

This is an example flow. Some organizations record a deployment as soon as a canary starts in a separate environment; others record only after rollout completes. What matters is **consistent definition and not falsifying production state**.

## 9. Failed Deployments, Rollbacks, and Drifted Records

### 9.1. Deployment Fails Before the New Version Serves Traffic

For example, P310 fails readiness and the platform aborts rollout automatically while P307 keeps running:

- Do not record `record-deployment` P310 as a successful deployment.
- Keep deployment records reflecting actual version P307.
- Log the failure and cause.
- If the Broker had been updated prematurely by mistake, run a reconciliation procedure to fix metadata state.

### 9.2. Deployment Succeeds Yet the Record Step Fails

This is a dangerous case:

~~~text
Platform:
  P310 deployed successfully

Pact Broker:
  still records P307 as deployed
~~~

The real system and Broker data have drifted apart. If the pipeline treats the whole job as failed and triggers automatic rollback merely because the Broker was temporarily unreachable, it can cause an unnecessary outage/rollback. Conversely, if the pipeline marks success without retrying, subsequent deploy gates may rely on stale data.

One way to handle this:

1. Save the successful deployment result along with provider version and deployment ID.
2. Retry recording the deployment under a bounded retry policy.
3. If the Broker keeps failing, fire an alert and create a reconciliation task.
4. Do not declare metadata synchronized until the corresponding status is read back/confirmed via supported mechanisms.
5. Weigh operational policy: keep the new deployment and fix metadata, or perform a controlled rollback if missing records pose too high a risk. This decision must be pre-defined.

**Never record a new version prior to deployment just to make the Broker match a candidate.** If deployment has not succeeded, metadata must continue reflecting the active version.

### 9.3. Rolling Back to an Old Version

Suppose P310 encounters runtime errors and the team reverts to P307. Once rollback completes and P307 is genuinely serving again, update deployment state in the Broker per organizational workflow so P307 is reflected as the deployed version.

~~~text
Before rollout:
  production -> P307

After successful rollout:
  production -> P310
  record-deployment P310

After successful rollback:
  production -> P307
  update deployment metadata to reflect P307 state
~~~

Do not merely record a new deployment while ignoring the old version's status if the Broker model requires other lifecycle operations. Consult your Broker CLI/API to manage replacing/undeploying the old entry properly. Undeployment management command names may depend on version, so never copy commands from another version without verifying.

### 9.4. Duplicate Records or Redeploying the Same Version

A version may be redeployed after a restart or redeploy. Never create a new version just for rerunning the same artifact; version should identify the build, not pipeline execution count.

If calling record repeatedly, follow the semantics and idempotency guarantees of your Broker CLI/API version. CI can store distinct deployment IDs in the deployment system to trace each run, while the participant version remains the same artifact version.

## 10. How Does a Deployment Record Differ from a Release Record?

Pact Broker can track both **deployment** and **release**. They describe two different lifecycles.

| Concept | Meaning | Example |
| --- | --- | --- |
| Deployment | A version deployed into an environment | Pricing P310 running in `production` |
| Release | A version published/distributed to users or recipients | Mobile Checkout M119 released via app store |
| Support ended | A release no longer within support policy | Mobile M116 is past support per policy |
| Verification | A provider version verified against Pact content | Pricing P310 PASS against Checkout C220's Pact |

Examples:

- Pricing is a backend service deployed directly to production: use a deployment record.
- Checkout Mobile is distributed via app stores where users update independently: a release record may reflect the distribution lifecycle more accurately.
- A released app does not mean every device is running that version; release does not equal deployment to a single runtime.
- A deployed backend does not mean it has been released to all partners or customers if a separate distribution step exists.

Choose the operation matching **how the version actually enters service**. Do not call `record-deployment` for a mobile binary merely because it was uploaded to a store if policy considers that only release preparation.

## 11. Impact on Consumer Selectors and `can-i-deploy`

Deployment records are not just for auditing. They can influence Pact selection and compatibility evaluation.

Suppose Checkout C220 is recorded as deployed to production. When Pricing P311 runs provider verification, selectors based on **deployed versions** can pick Checkout C220's Pact. When Pricing P311 prepares to deploy, `can-i-deploy` evaluates based on consumer/provider versions recorded for production.

If you forget to record Checkout C220 after deploy, a later provider candidate might fail to check C220's Pact under deployment-based selectors. If Pricing P310 is recorded before deploy, other pipelines may falsely trust that production is already running P310.

### 11.1. Version Chain Example

~~~text
Checkout C220:
  publish Pact -> checkout-web C220 / pricing
  deploy C220 to production
  record-deployment checkout-web C220 production

Pricing P310:
  verify Pact checkout-web C220 -> PASS
  can-i-deploy pricing P310 to production -> PASS
  deploy P310
  record-deployment pricing P310 production
~~~

As a result, the Broker has data to evaluate versions on both sides within the environment.

### 11.2. What if `can-i-deploy` PASSes Yet Deployment Never Runs?

No new deployment record is created. The candidate was only **eligible to deploy based on evidence at check time**, not yet a running version.

If deployment fails, preserve reality. If consumer Pacts or deployments change later, re-run `can-i-deploy` before attempting to deploy that candidate again per policy.

### 11.3. What if Deployment Succeeds Yet `can-i-deploy` Was Skipped?

This is a process violation. Calling `record-deployment` afterward only informs the Broker that the version is running; it cannot turn back time to prevent an already-occurred breaking change. Audit, compatibility/rollback remediation, and restoring the deploy gate are required.

## 12. Pipeline Example: Deploy Then Record

The pseudo-pipeline below illustrates **ordering**, not verbatim configuration for Jenkins, GitHub Actions, or Azure DevOps:

~~~text
build:
  build Spring Boot Pricing
  version = immutable build id
  image = build and push exact image
  run unit + integration tests

verify:
  run Pact provider verification for version
  publish verification result to Broker

pre_deploy:
  run can-i-deploy for pricing/version to production
  if result is not allowed:
    stop

deploy:
  deploy exact image digest
  wait for rollout/readiness
  run smoke checks
  if deployment is not successful:
    stop without record-deployment

record:
  pact-broker record-deployment
    --pacticipant pricing
    --version <same immutable version>
    --environment production

post_deploy:
  record deployment metadata in CI audit
  monitor service health
  reconcile Broker state if record operation failed
~~~

It is mandatory that `<same immutable version>` matches the version used in the verify step and the exact deployed image digest. Never pull the version from a `latest` tag at record time.

### 12.1. Shell Example in CI

~~~bash
set -euo pipefail

APP_VERSION="P310"
TARGET_ENV="production"

# Previous step ran provider verification and published results.
pact-broker can-i-deploy \
  --pacticipant pricing \
  --version "$APP_VERSION" \
  --to-environment "$TARGET_ENV"

# Replace with the platform's actual deployment command.
./deploy-pricing.sh "$APP_VERSION" "$TARGET_ENV"

# Run only when the deploy command and rollout criteria succeed.
pact-broker record-deployment \
  --pacticipant pricing \
  --version "$APP_VERSION" \
  --environment "$TARGET_ENV"
~~~

This is a shell illustration; `deploy-pricing.sh` represents the organization's deployment tool, not a pre-existing script. If the deploy command returns immediately after submitting a request while rollout continues asynchronously, add a wait/status-polling step before the record command. `set -e` stops on non-zero exit codes, yet **does not replace** platform readiness, traffic, and smoke criteria checks.

## 13. Access Permissions and Safety of the Deployment Job

Publishing verifications and recording deployments may require different permissions:

| Job | Minimum permissions required |
| --- | --- |
| Consumer CI publish Pact | Publish Pacts for its own consumer participant/version |
| Provider verification CI | Read authorized Pacts, publish verification results for provider |
| Pre-deploy gate | Read compatibility/Matrix data to invoke `can-i-deploy` |
| Deployment job | Execute deployment to the target environment |
| Post-deploy recorder | Record deployments for deployed participant/version/environment |

Some pipelines combine these steps under a single service account. Even then, grant **least privilege** and separate secrets per environment whenever possible.

Safe practices:

- Never embed Broker tokens inside images or repositories.
- Use a secret manager/CI secrets and scope token permissions.
- Never allow pull requests from untrusted forks to access production deployment recording credentials.
- Log audit records including actor/service account, participant, version, environment, CI run ID, and deployment ID.
- Allow only approved deployment jobs to write records to production.
- Never let webhooks or external payloads arbitrarily choose participant/version/environment for recording.
- Audit manual record calls, as manual operations can corrupt state if decoupled from real deployments.

## 14. Reconciliation: Syncing the Broker with the Real Environment

Even well-designed pipelines can drift due to:

- Broker downtime after deployment completes.
- Expired credentials.
- Job cancellation between deploy and record.
- A manual deployment performed outside CI.
- An emergency rollback bypassing standard pipelines.
- A version deployed yet recorded under the wrong participant or environment.

Therefore, implement a periodic or event-driven **reconciliation** process:

1. Fetch actual version inventory from the deployment platform (Kubernetes, VM inventory, release system).
2. Compare against Pact Broker deployment records by participant and environment.
3. Identify missing records, stale extra records, or version mismatches.
4. Cross-check deployment IDs, artifact digests, and change timestamps before modifying anything.
5. Write/update records only with evidence from the deployment system.
6. Audit metadata changes and alert on prolonged drift.

Reconciliation must never guess versions from branches or timestamps. If inventory is ambiguous, route the case to an investigation queue rather than writing a wrong record.

### 14.1. What Should a Dashboard Track?

| Metric | Meaning |
| --- | --- |
| Deployed version per participant/environment | Which version the Broker thinks is deployed |
| Artifact digest of that version | Whether it traces to the exact image/package |
| Timestamp of latest deployment record | Detects environments deployed without recording |
| Successful deploy with failed record | Metadata drift needing resolution |
| Record with version absent from artifact inventory | Possible mis-recorded version |
| `can-i-deploy` result and check timestamp | Whether candidate had sufficient evidence before deploy |
| Rollback count and reconcile duration | Post-deployment handling quality |
| Consumer versions picked by selectors | Whether provider protects the right consumer set |

## 15. Common Errors

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Broker still thinks P307 is in production after P310 deployed | Forgot `record-deployment` or command failed | Controlled retry, reconcile against real inventory |
| Broker records P310 yet real production remains P307 | Recorded before deploy or wrong version | Inspect pipeline ordering and artifact digests |
| `can-i-deploy` fails to pick up newly deployed consumer | Consumer deployment record missing or wrong environment | Record consumer version after successful deploy |
| Verification PASS yet `can-i-deploy` FAIL | Missing Pact/result for related version or another pair FAILed | Check Matrix, selectors, and deployment/release records |
| Record uses `main` instead of version | Confused branch with participant version | Use immutable build ID/commit/artifact version |
| Deploy command returns 0 yet app not Ready | Treated command submission as deploy completion | Wait for rollout/readiness/smoke per policy |
| Record succeeded yet subsequent smoke test FAILed | Record threshold too early or smoke runs post-check | Define success milestone; support rollback and record updates |
| After rollback Broker still lists new version | Deployment state not updated post-rollback | Reconcile to the version actually serving |
| Mobile binary recorded as deployment instead of release | Confused app distribution with runtime deployment | Use appropriate lifecycle record |
| Two versions serving concurrently yet Broker reflects only one | Environment model does not represent coexistence | Adjust tracking/inventory model; do not erase signs of active versions |

## 16. Hands-On Exercise

You are responsible for deploying Spring Boot Pricing. Candidate `P310` ran Pact provider verification and must be promoted to `production`. Current version is `P307`. Checkout Web `C220` has also just been deployed.

### Part A — Prepare Evidence

1. Run provider verification for `pricing P310` and publish results under an immutable version.
2. Run `can-i-deploy` for `pricing P310` to `production`.
3. Confirm Pact Broker has accurate participant names, versions, and environments.

### Part B — Execute Deployment

4. Deploy the exact image digest corresponding to P310.
5. Wait for rollout completion and readiness/smoke criteria to pass.
6. Record `checkout-web C220` once it has been deployed successfully, if not yet recorded.
7. Only after Pricing P310 succeeds, run `record-deployment` for participant `pricing`, version `P310`, environment `production`.
8. Query the deployment inventory/Matrix again using project-supported tools/workflows to confirm the record matches reality.

### Part C — Test Failure and Rollback

9. Simulate rollout P311 failing before serving traffic. Confirm no deployment record for P311 is written as a successful deployment.
10. Simulate deployment P310 succeeding while Pact Broker is temporarily unreachable during the record step. Build audited retry/reconciliation.
11. Perform rollback to P307; confirm deployment metadata is updated to reflect the actual version.
12. Test a scenario where P307 and P310 serve traffic concurrently in a canary/rolling rollout. Document which environment model/inventory preserves version coexistence.

**Acceptance criteria:** records appear only after versions truly meet deployment criteria; participant/version/environment match artifacts; failed deploys never create fake records; post-deploy Broker errors are caught and reconciled; rollbacks and multi-version rollouts are accurately reflected.

## 17. Checklist Before Completing a Deployment Record

- [ ] Provider/consumer participant name matches the name published to Pact Broker.
- [ ] Version is an immutable build/artifact identifier, never `latest` or branch name.
- [ ] Provider verification ran on the exact version proposed for deployment.
- [ ] `can-i-deploy` checked the exact candidate and target environment.
- [ ] Actual deployment was confirmed successful by the platform per policy.
- [ ] Running image/package has digest/version matching the candidate.
- [ ] Environment name in the Broker matches the real environment consistently.
- [ ] `record-deployment` executes only after success criteria pass.
- [ ] Record result is stored alongside CI run/deployment ID.
- [ ] If recording fails, retry, alerting, and reconciliation exist.
- [ ] During multi-version rollouts, inventory/record models do not obscure still-serving versions.
- [ ] On rollback, deployment metadata updates to real state.
- [ ] For mobile/desktop releases, an appropriate release lifecycle is used rather than assuming deployment.
- [ ] Periodic audits reconcile Broker metadata against real inventory.

## Summary

**`record-deployment` must be called after a successful deployment**, with the exact participant, immutable version, and environment of the artifact genuinely placed into service. Beforehand, the provider needs valid verification results and the candidate must pass `can-i-deploy`; post-deploy, recording enables Pact Broker to select accurate consumer/provider versions and evaluate compatibility for subsequent releases. If deployment fails, never write a fake success record. If deployment succeeds yet the Broker errors, retry or reconcile against actual inventory. Keeping deployment records synchronized with environments is part of safely operable contract testing, not merely an end-of-pipeline metadata chore.
