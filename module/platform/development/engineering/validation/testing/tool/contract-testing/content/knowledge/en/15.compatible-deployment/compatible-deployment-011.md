# Waiting for New Verification Results Without Bypassing the Deployment Gate

In microservices using Pact, a consumer may publish a new contract while provider verification is still running in another pipeline. When a deployment pipeline queries Pact Broker before verification completes, the Broker may not yet hold a result for that exact version pair. This state is commonly called **unknown** or **insufficient evidence**.

A reliable pipeline must know how to wait for new results within a bounded window, re-query the exact version and environment, and then decide based on actual outcomes. **Waiting does not mean passing**: if the timeout expires and the Broker still lacks evidence, the gate must continue blocking deployment or escalate to a controlled exception workflow.

This lesson belongs to the **Compatible Deployment** chapter in the Java/Spring contract testing track using Pact, Pact Broker, and Spring Cloud Contract. It focuses on orchestrating asynchronous provider verification, waiting for fresh results, distinguishing UNKNOWN/FAIL/PASS states, handling timeouts, and preserving `can-i-deploy` gate integrity in CI/CD.

## 1. Why Can Verification Results Arrive After the Deployment Gate Runs?

Suppose there are two services:

- `order-service` is the consumer, calling the provider's inventory API.
- `inventory-service` is the provider, exposing `GET /api/stock/{sku}`.

Consumer CI runs Pact tests and publishes a new Pact to Pact Broker. When the Broker receives the Pact, a webhook can trigger the provider pipeline. That pipeline must start Spring Boot, prepare provider states, execute interactions, and publish verification results.

Meanwhile, `inventory-service`'s deployment pipeline might finish building its artifact and want to check deployability. If it queries the Broker before provider verification completes, the Broker may lack a result for the provider version under evaluation.

```mermaid
sequenceDiagram
    participant C as Consumer CI
    participant B as Pact Broker
    participant W as Webhook / Provider CI
    participant P as Provider verification
    participant D as Deployment pipeline
    C->>B: Publish Pact + consumer version
    B-->>W: Webhook: Pact published
    W->>P: Start provider verification
    D->>B: can-i-deploy(provider version, staging)
    B-->>D: UNKNOWN: no verification result yet
    P->>P: Start Spring Boot, prepare states, verify
    P->>B: Publish result + provider version
    D->>B: Retry can-i-deploy
    B-->>D: PASS or FAIL per Matrix
    D->>D: Deploy only if gate allows
```

Both pipelines run independently. Provider build completion time does not guarantee verification results are already recorded. If the deployment pipeline checks too early, it may receive unknown even though verification is running normally.

## 2. Three States That Must Be Distinguished

Do not lump every non-PASS outcome into a single generic error. For a compatibility gate, distinguish at least three scenarios:

| Status | Meaning | Right action |
|---|---|---|
| **PASS / compatible** | Broker has valid verification evidence for the queried versions | Allow proceeding past the contract gate, if other checks also pass |
| **FAIL / incompatible** | A verification result shows the provider failed a relevant contract | Block deployment; fix implementation or coordinate contract changes |
| **UNKNOWN / insufficient evidence** | No matching result yet, result unpublished, or version/environment data incomplete | Wait within bounds or supply missing evidence; never treat as PASS |

`UNKNOWN` and `FAIL` are not the same:

- `UNKNOWN` means **it is not yet known** whether the version combination is compatible.
- `FAIL` means **incompatibility evidence exists** within the scope of tested interactions.

If a verification job is still running, unknown may just be temporary. If the job finished yet failed to publish results, unknown persists until the pipeline is fixed or verification re-runs.

### Overall Build Status Does Not Replace Per-Pact Results

Some Pact workflows use pending/WIP Pacts. In such cases, a provider build may avoid failing overall even when a new Pact is not yet satisfied. Inspect verification results per Pact/interaction and pending flags rather than looking only at a green exit code.

**Pending does not turn an interaction FAIL into PASS**, and pending must never be used to bypass the compatibility gate for a consumer about to deploy.

## 3. Why Never Bypass the Gate When the Broker Returns UNKNOWN?

Suppose provider version `i-305` is preparing to deploy to staging. `can-i-deploy` has not yet found a verification result for `order-service` version `o-812`'s new Pact.

If the pipeline interprets unknown as “no errors so deploy”, it converts missing evidence into a fake compatibility decision.

An integration-breaking change can slip through along this sequence:

1. Consumer publishes a new Pact.
2. Provider verification has not run or finished yet.
3. Deployment pipeline queries the Broker too early.
4. Broker returns unknown.
5. Pipeline treats unknown as success and deploys the provider.
6. Consumer deploys afterward, or running consumers are affected by the new provider.
7. Integration failures appear only at runtime.

This is **fail-open**: allowing a sensitive action before sufficient evidence exists. A compatible deployment gate should operate **fail-closed**: allow deployment only when compatibility is proven; FAIL and UNKNOWN both stop progression.

That does not mean freezing all development. Builds, unit tests, provider verifications, and non-deployment tasks can continue. Only the step deploying into a protected environment must wait for a clear decision.

## 4. Bounded Waiting with `can-i-deploy`

Pact Broker CLI supports retrying while `can-i-deploy` still returns unknown. Example:

```bash
pact-broker can-i-deploy \
  --pacticipant inventory-service \
  --version i-305 \
  --to-environment staging \
  --retry-while-unknown 180 \
  --retry-interval 10
```

This illustrative example requests:

- Check participant `inventory-service`.
- Use exact provider version `i-305`.
- Evaluate against target environment `staging`.
- If the result remains unknown, keep polling within the configured duration.
- Space attempts using the retry interval.

Retry flags depend on your installed Pact Broker CLI version; run `pact-broker can-i-deploy --help` in your project environment before applying. Never substitute `latest`, branch names, or environment names for the version.

**Important point:** `--retry-while-unknown` only handles missing-evidence states per CLI behavior. It is not an option to ignore a FAIL result. Once the Broker holds incompatibility evidence, the gate must fail and stop; never keep retrying hoping FAIL turns into PASS on its own.

### What Happens When the Timeout Expires?

If 180 seconds pass and the result remains unknown, the command must not be treated as compatible success. The pipeline must:

- Stop before the deploy step.
- Log provider version, target environment, wait duration, and Broker error/status details.
- Determine whether provider verification never started, ran too long, or failed to publish results.
- Allow re-running the gate once evidence is updated, while reusing the exact same artifact/version.

The timeout is an **operational bound**, not an excuse to lower safety criteria.

## 5. Keep the Exact Version and Environment Across Every Retry

A common orchestration mistake is querying different inputs on retries than on the first attempt:

- First check evaluates `inventory-service i-305` to `staging`.
- Second attempt accidentally queries version `latest`.
- Or retries against `production` because an env var changed.
- Or the pipeline deploys artifact `i-306` while verification evidence exists only for `i-305`.

Every `can-i-deploy` call must preserve the **identity triplet**:

| Identifier | Example | Why keep fixed? |
|---|---|---|
| Participant | `inventory-service` | Avoids querying the wrong service |
| Version | `i-305` | Ties evidence to the exact verified artifact |
| Environment | `staging` | Checks against exact participant versions recorded where deployment occurs |

Build IDs and deployment request IDs may be added to logs for traceability, yet do not replace participant version in the Broker.

### Never Reuse One Version for Multiple Artifacts

If `i-305` was verified and the pipeline rebuilds different content still labeled `i-305`, the Broker cannot tell the two implementations apart. Use immutable versions like commit SHAs or artifact versions; if content changes, mint a new version and verify it.

## 6. Coordinating Asynchronous Provider Verification

Two common patterns exist.

### Pattern A — Provider CI Runs Automatically on Code Changes

The provider pipeline triggers when provider code changes. It pulls Pacts using consumer version selectors, runs verification, and publishes results. The deployment pipeline may start after provider build completes, yet must still wait for verification results if those jobs run independently.

### Pattern B — Pact Broker Webhook Triggers Provider CI

When a consumer publishes a new Pact, the Broker fires a webhook to provider CI. The provider pipeline downloads the new contract and runs verification. Consumer or provider deployment pipelines can wait for results to be published.

Webhook flow:

```mermaid
flowchart TD
    C[Consumer publishes Pact] --> B[(Pact Broker)]
    B --> WH[Webhook event]
    WH --> CI[Provider CI job]
    CI --> LOAD[Load Pact selectors]
    LOAD --> VERIFY[Provider verification]
    VERIFY --> PUB[Publish result]
    PUB --> B
    B --> MATRIX[Update compatibility evidence]
    MATRIX --> G[Deployment gate retry]
```

A webhook is a trigger signal, **not evidence that verification completed**. Successful webhook delivery only confirms the system received the trigger request. Wait for the provider job to finish running and publishing results.

### Ensuring Webhooks Do Not Create False Evidence

- Authenticate webhook origin via mechanisms supported by Broker/CI.
- Handle webhook retries and duplicate events idempotently.
- Log the Pact content/consumer version that triggered the job.
- Provider job must verify the exact new Pact, not a stale cached Pact set.
- Publish results with the exact provider version.
- If the webhook fails or no provider job starts, the deployment gate must remain unknown and block deployment.

## 7. Waiting on Unknown Differs from Waiting on Provider Job Completion

Two related yet non-identical states:

1. **Provider job running:** CI accepted the work and is booting the app, preparing states, and verifying interactions.
2. **Broker missing verification result:** Matrix lacks applicable evidence to answer the deployment question.

A provider job may run tests successfully yet fail publishing because of an expired token. Then CI reports a publish error while the Broker stays unknown. Conversely, a provider job might never have triggered even as the deployment pipeline retries.

Therefore, for accurate observability, monitor:

- CI job status.
- Provider verification outcome.
- Broker publish status.
- `can-i-deploy` status.

Never poll only the CI job and assume the Broker received results. Conversely, never poll only the Broker while ignoring why no provider job ever started.

## 8. Pipeline Pattern: Verify, Publish, Then Check Deployability

A straightforward provider CI workflow:

```text
1. Build artifact with immutable provider version.
2. Start Spring Boot in test environment.
3. Fetch Pacts to verify from Broker via selectors.
4. Run Pact provider verification.
5. Publish verification result under the same provider version.
6. Archive test reports and logs.
```

Deployment pipeline:

```text
1. Select built and verified artifact/version.
2. Call can-i-deploy for target participant/version/environment.
3. If UNKNOWN: wait/retry within defined timeout.
4. If FAIL: stop, address mismatch.
5. If still UNKNOWN on timeout: stop, address missing evidence.
6. If PASS: proceed to remaining deployment checks.
7. Deploy the exact tested artifact.
8. Only after deployment succeeds, record deployment to Broker.
```

It is mandatory **not to swap artifacts between verification and deployment**. If provider verification ran against one build yet deployment pulls another artifact, the gate no longer proves the deployed version was verified.

## 9. CI Script Example with Bounded Retries

A shell step on a Linux runner can invoke the CLI directly:

```bash
set -euo pipefail

PROVIDER_VERSION=immutable-commit-sha
TARGET_ENVIRONMENT=staging

test -n "$PROVIDER_VERSION"

pact-broker can-i-deploy \
  --pacticipant inventory-service \
  --version "$PROVIDER_VERSION" \
  --to-environment "$TARGET_ENVIRONMENT" \
  --retry-while-unknown 180 \
  --retry-interval 10
```

This example assumes `PROVIDER_VERSION` matches the version used for provider verification and the artifact. If this variable is empty or fails to map to a real build, the job must fail before invoking the gate. In real CI, Broker URL and token come from secrets/environment config, never hard-coded in scripts.

`set -e` stops the pipeline when the gate command returns a failing exit code. Thus:

- PASS: gate step succeeds and job proceeds.
- FAIL: command exits with error, job stops.
- UNKNOWN past retry limit: command is not treated as PASS, job stops.
- Connectivity/authentication error: job stops because no grounded decision can be made.

Never write logic like:

```bash
# UNSAFE
pact-broker can-i-deploy ... || echo "Continue deployment"
```

This turns every failure—including FAIL, UNKNOWN, lost connectivity, and bad credentials—into continuation. Even if you categorize exit codes for custom messages, preserve the invariant **deploy only on PASS**.

## 10. Retry Interval, Timeout, and Load on the Broker

Choose retry timings based on real provider pipeline durations.

Example:

- Spring Boot startup: 15–40 seconds.
- Testcontainers and provider states setup: 10–60 seconds.
- Running Pact interactions: 20–90 seconds.
- Publishing verification results: 2–15 seconds.
- Expected total duration: roughly 1–3 minutes depending on interactions and dependencies.

These are design estimates for selecting timeouts, not fixed SLAs. Systems with many consumers or heavy database/broker containers may take longer.

| Setting | Too short | Too long |
|---|---|---|
| Retry interval | Hammers Broker with queries, adds load and log noise | Detects results slower than necessary |
| Total retry duration | Blocks deploys prematurely while provider job nears completion | Ties up runners and pipelines, delays feedback |
| Provider job timeout | Kills job before publishing | Holds CI resources long on hung tests |
| Publish timeout | Result fails to reach Broker in time | Pipeline stalls when Broker/network degrades |

Pick a retry interval sparse enough to avoid excessive polling. Total timeout should exceed normal provider verification duration while staying explicitly bounded.

**Never raise timeouts indefinitely to mask a hung provider job.** If timeouts trigger, investigate root cause and rerun in a controlled manner.

## 11. Handling Each Outcome While Waiting

### 11.1. Broker Returns PASS

This is the expected outcome, yet verify it applies accurately to:

- The provider participant and version about to deploy.
- The target environment.
- Relevant consumer versions.
- Required Pacts/interactions.
- The exact deployed artifact matching the verified artifact.

Afterward, still execute other gates such as security, integration, smoke, and release approvals if required.

### 11.2. Broker Returns FAIL

FAIL means incompatibility evidence exists for the queried combination. Stop retrying as if it were merely publish latency.

Remediation steps:

1. Identify which consumer Pact FAILed.
2. Read the mismatch: request, response, metadata, or provider state.
3. Determine whether the breaking change was accidental or planned API evolution.
4. Fix the provider to keep backward compatibility, or coordinate sequential consumer upgrades.
5. Re-run provider verification for the new provider version.
6. Publish the new result and re-query the gate with that exact new version.

Never manually override gate status to turn FAIL into PASS.

### 11.3. Broker Returns UNKNOWN

Unknown must be handled as **insufficient evidence**:

1. Check whether the provider verification job was triggered.
2. If running, wait within the configured timeout.
3. If not running, inspect webhook/CI triggers and selector policy.
4. If tests passed yet Broker lacks results, inspect publish configuration, token, and network.
5. If selectors missed the right Pact, fix policy and re-run verification.
6. If timeout expires and it remains unknown, stop deployment and escalate to diagnostics.

### 11.4. Broker or Network Unreachable

This is neither PASS nor API FAIL evidence. However, the deployment gate cannot determine compatibility, so deployment must still stop. Restore connectivity and re-run the query with the same version/environment.

## 12. Pending Pacts and WIP Pacts: Do Not Confuse Job Status with Compatibility Status

In Pact Broker, pending/WIP help provider teams receive feedback on new contracts without necessarily locking down all provider builds during parallel consumer development.

For example, a consumer feature publishes a Pact requiring field `warehouseCode`. The provider does not support it yet and verification FAILs. If the Pact is pending, the provider job may still report success under pending policy. Nevertheless, **that interaction has not been proven compatible**.

When the deployment pipeline waits for fresh results:

- Never infer from green provider CI that a pending Pact PASSed.
- Read specific verification results per Pact and provider version.
- Determine whether that consumer version belongs to the set of participants needing concurrent deployment.
- If the consumer is about to deploy, evidence must show the provider satisfies its contract.
- If the Pact belongs to an unreleased feature, independent development may continue per policy, yet never use pending status to bypass the target environment's compatibility gate.

**Retrying unknown is not a mechanism for handling pending FAILs.** If the Broker already has a FAIL result, retrying while unknown will not convert it to PASS. Fix the code/contract or adjust the release plan.

## 13. Preventing Race Conditions Between Publish, Verification, and Deployment

A tricky situation arises when two pipelines run nearly concurrently:

- Consumer publishes a new Pact.
- Provider verification triggers.
- Deployment pipeline starts checking compatibility.
- Another consumer version deploys into the environment between poll attempts.

Race conditions can happen if the gate does not pin version and environment.

### Control Principles

1. **Pin the provider version** before starting verification.
2. **Pin the target environment** for the entire wait.
3. **Never use `latest`** across retries.
4. Ensure provider CI publishes results for the exact Pact contents fetched.
5. After `can-i-deploy` PASSes, deploy the exact queried artifact/version.
6. Record deployment immediately once deployment succeeds per workflow.
7. If the environment changes while waiting, re-run the compatibility gate on the new state before deploying.
8. If the artifact is rebuilt or altered, assign a new version and re-verify.

### Race Condition Example

```mermaid
sequenceDiagram
    participant G as Deploy gate
    participant B as Broker
    participant V as Provider CI
    participant E as Environment
    G->>B: can-i-deploy i-305 to staging
    B-->>G: UNKNOWN
    V->>B: Publish verification PASS for i-305
    G->>B: Retry can-i-deploy i-305 to staging
    B-->>G: PASS
    E->>E: Consumer deployment changes
    G->>B: Recheck if environment/version state changed
    B-->>G: Re-evaluate Matrix
    G->>E: Deploy only after current gate passes
```

Not every system needs environment-wide locks for the entire wait, yet there must be a way to detect participant version changes or re-evaluate right before deployment. If the deployment environment changes after a gate PASSes, the stale result may no longer describe current reality.

## 14. Making Publishing Verification Results Mandatory

Provider tests may run successfully while the Broker still lacks fresh evidence if:

- Result publishing option was not enabled.
- Token only has read permissions.
- Provider version was not supplied.
- Broker URL differs from the one the deployment gate queries.
- Network timed out after tests finished.
- Pipeline was canceled before the publish step.
- Result was published for a different version than the artifact about to deploy.

A common Pact JVM configuration in CI looks like:

```properties
pact.verifier.publishResults=true
pact.provider.version=immutable-build-version
pact.provider.branch=main
```

Exact property names must be verified against your Pact JVM version and how Gradle/Maven test runners pass system properties. `immutable-build-version` is a placeholder to replace with a real commit SHA/build ID.

Check publish step logs and Broker records. Never look solely at “Tests passed” in the JUnit report.

### Never Use the Same Version for Different Builds

If build A and build B both publish under `inventory-service:latest`, verification results become ambiguously attached. Use immutable versions so a PASS result always specifies which implementation was verified.

## 15. Never Record Deployment Before Deployment Actually Completes

Once `can-i-deploy` PASSes, the pipeline is only **cleared past the contract gate**. It is not yet allowed to record a successful deployment immediately.

Example:

```bash
# Pre-deploy gate
pact-broker can-i-deploy \
  --pacticipant inventory-service \
  --version i-305 \
  --to-environment staging \
  --retry-while-unknown 180 \
  --retry-interval 10

# Deploy artifact i-305 using the organization's deployment tool.
# Run record-deployment only if the real deploy step succeeded.

pact-broker record-deployment \
  --pacticipant inventory-service \
  --version i-305 \
  --environment staging
```

Both commands have distinct roles:

- `can-i-deploy`: evaluates compatibility evidence; does not deploy.
- `record-deployment`: informs Broker that a version was deployed; does not execute deployment.

If deployment fails midway, do not record the new version as serving. If rolling back to `i-301`, update environment records to reflect actual post-rollback state per your Broker workflow.

Inaccurate environment recording corrupts `deployedOrReleased` selectors and future `can-i-deploy` decisions.

## 16. CI Job Pattern: Wait on Unknown, Block Everything Else

Example deployment job on a Linux runner:

```yaml
deploy-staging:
  stage: deploy
  script:
    - |
      set -euo pipefail

      PROVIDER_VERSION=immutable-commit-sha
      TARGET_ENV=staging

      test -n "$PROVIDER_VERSION"

      pact-broker can-i-deploy \
        --pacticipant inventory-service \
        --version "$PROVIDER_VERSION" \
        --to-environment "$TARGET_ENV" \
        --retry-while-unknown 180 \
        --retry-interval 10

      ./deploy-inventory-service.sh "$PROVIDER_VERSION"

      pact-broker record-deployment \
        --pacticipant inventory-service \
        --version "$PROVIDER_VERSION" \
        --environment "$TARGET_ENV"
```

This is an illustrative CI structure, not a complete configuration for every platform. `PROVIDER_VERSION` must match the build/verification version; the deploy script must roll out the corresponding artifact. Broker secrets are supplied externally via CI secret variables.

Safety properties:

- `set -euo pipefail` halts the job if the gate or deploy fails.
- `test -n` prevents empty versions.
- Retries wait on unknown only within bounds.
- FAIL, expired UNKNOWN, Broker errors, or auth failures all stop before deployment.
- Recording deployment executes only after the deploy command completes successfully.

**Never add `|| true`, `continue-on-error`, or auto-deploy fallbacks** around `can-i-deploy`. If an emergency override workflow is needed, it must be an explicit approval process with accountability, justification, and an audit trail; never disguise it as a contract PASS.

## 17. When to Re-Trigger Verification Instead of Just Waiting?

Retrying helps when verification is running and simply needs time to publish. If no job is executing verification, retrying merely queries unknown repeatedly.

| Signal | Wait longer? | Action |
|---|---|---|
| Provider CI running, within time limit | Yes | Keep retrying unknown |
| Provider CI PASSed, publish step running | Possibly | Monitor publish and retry within bounds |
| Provider CI not triggered | Do not merely wait | Check webhook/triggers and launch provider verification |
| Provider CI failed on app startup | No | Fix startup failure and rerun |
| Provider verification FAILed | No | Read mismatch, fix implementation or coordinate contract |
| Publish failed due to expired token | Do not merely wait | Fix permissions/secret, publish valid result |
| Broker temporarily unreachable | May retry query per ops policy | Keep deploy blocked until results can be queried |
| Selector failed to pull required Pact | No | Fix selectors, rerun verification with proper set |
| Provider version published wrongly | No | Rerun/republish under exact immutable version |

Webhooks can automatically re-trigger provider verification when a new Pact or provider build arrives. Still, re-triggering must avoid uncontrolled duplicate runs and ensure final results attach to the exact provider version.

## 18. Observability and Traceability in Pipelines

When a gate waits, operators need to know **what it is waiting on** instead of staring at a stalled job.

Log:

- Provider participant, immutable version, and branch.
- Selected consumer versions/Pacts.
- Target environment.
- Start timestamp and retry attempt count.
- Outcome of each `can-i-deploy` call: unknown, PASS, FAIL, or access error.
- Provider verification CI job ID and status.
- Verified interaction count and any pending/WIP flags.
- Broker publish outcome.
- Deployment outcome and `record-deployment` outcome.

Illustrative log example:

```text
10:00:00 Gate started
10:00:01 provider=inventory-service version=i-305 environment=staging
10:00:02 can-i-deploy=UNKNOWN
10:00:12 can-i-deploy=UNKNOWN
10:00:22 provider verification job=PV-882 status=RUNNING
10:00:37 provider verification job=PV-882 status=PASSED
10:00:42 publish verification result=SUCCESS
10:00:52 can-i-deploy=PASS
10:00:53 deployment started for artifact=i-305
```

This is an illustrative log. Never log tokens, credentials, or sensitive payloads. Store URLs/IDs linking directly to Pact Broker/CI reports for debugging.

## 19. Design Mistakes to Avoid

**1. Turning UNKNOWN into PASS.** Missing evidence does not prove compatibility. Keep the gate closed until a valid result exists.

**2. Retrying FAIL too.** FAIL already holds mismatch evidence; retrying does not replace fixing bugs. Retry only unknown under a wait policy.

**3. Waiting indefinitely.** Ties up runners, hampers pipeline operations, and hides trigger/publish failures. Set explicit timeouts and treat expiration as gate failure.

**4. Using `latest` on each query.** Subsequent retries may evaluate different artifacts. Pin participant/version/environment.

**5. Confusing provider job PASS with Broker publish PASS.** Tests may pass while results remain unsaved. Check the publish step separately.

**6. Using pending to deploy a new consumer.** Pending only alters how provider builds react to new Pacts; it creates zero compatibility evidence for deploying consumers.

**7. Ignoring 0 verified interactions.** Running zero tests is not successful verification. Check Pact selectors and expected interaction counts.

**8. Recording deployment before deploying.** Corrupts environment data and skews future `can-i-deploy` checks.

**9. Deploying an artifact different from the verified version.** Evidence no longer backs what actually ships. Keep artifacts immutable end to end.

**10. Proceeding when Broker is unreachable.** Grounded decisions cannot be made. Stop deployment and restore connectivity.

## 20. Procedure When Waiting Exceeds Timeout

When retries time out while still unknown, follow a short, repeatable runbook:

1. **Keep deployment blocked.** Never proceed to deploy automatically.
2. **Locate the provider job.** Was a job triggered for the right Pact and provider version?
3. **Inspect job status.** Running, queued, failed, canceled, or never created?
4. **If verification passed, check publishing.** Did the Broker receive results for the exact provider version?
5. **Inspect selectors.** Did the provider job fetch the consumer versions/Pacts needing support?
6. **Inspect Broker access.** Are URL, token, read/write scopes, TLS, and network working?
7. **Re-run verification controllably if needed.** Use the exact artifact/version and proper Pact set; never invent fake versions.
8. **Re-query the gate.** Proceed only when the right environment returns PASS.
9. **If unresolved, escalate to owners.** Document root cause, missing evidence, and the blocked artifact.

Allowing authorized personnel to approve exceptions does not mean pipelines skip checks automatically. Exceptions need a dedicated workflow, audit trail, and risk review; outcomes must be logged as exceptions rather than disguised as PASS.

## 21. Relation to Spring Cloud Contract

Spring Cloud Contract also supports contract testing in the Java/Spring ecosystem, though contract/stub distribution and results may flow through artifact repositories, generated tests, or different integrations. `can-i-deploy`, Pact Broker Matrix, and provider version selectors are Pact-specific workflows.

Regardless of tool, orchestration principles remain similar:

- Consumer publishes new contract.
- Provider verification triggers and executes on a concrete implementation.
- Verification results are stored where deployment pipelines can query them.
- Pipelines wait asynchronously for evidence within bounded timeouts.
- Missing evidence or mismatches never turn into PASS.
- Deployed artifacts must match verified artifacts.

Do not apply Pact Broker CLI flags to Spring Cloud Contract if your project does not use Pact Broker. Use status and gate mechanisms matching your project's contract/stub management system.

## 22. Exercise: Handling a `can-i-deploy` UNKNOWN

Suppose:

- Provider `inventory-service` version `i-305` finished building.
- Consumer `order-service` version `o-812` just published a new Pact.
- Webhook triggered provider verification job `PV-882`.
- Deployment pipeline queries `can-i-deploy i-305 to staging` and receives unknown.

### Question 1: Should it deploy because previous provider CI was green?

No. You must verify which Pact/version that green run tested and whether results published for `i-305`. `o-812`'s new Pact may remain unverified.

### Question 2: What if the provider job is currently RUNNING?

Keep deployment blocked and retry unknown within the configured timeout. Never build a new artifact while waiting, nor alter the environment or provider version mid-check.

### Question 3: Provider job PASSed yet Broker stays unknown?

Check the publish step: `pact.verifier.publishResults`, provider version, Broker URL, write permissions, and network errors. JUnit PASS does not guarantee the Broker received results.

### Question 4: After publishing, the Broker returns FAIL?

Stop. Inspect the mismatch and fix implementation/contracts or coordinate consumer changes. Never keep retrying just hoping FAIL turns into PASS.

### Question 5: Still unknown after 180 seconds?

The gate fails due to missing evidence. Keep deploy blocked, save logs, and investigate trigger/verification/publish. You may rerun the gate once fresh results publish, using the exact same artifact/version.

### Question 6: If the Broker returns PASS, deploy immediately?

PASS confirms the contract gate succeeded for the queried versions/environment. The pipeline must still run other deployment checks. Deploy exact artifact `i-305`; record deployment only after rollout succeeds.

## 23. Verification-Wait Gate Checklist

| Question | Acceptance criterion |
|---|---|
| Querying the right participant? | `inventory-service`, the exact provider being deployed |
| Is version immutable? | Same version used across build, verify, publish, gate, and deploy |
| Is environment fixed? | All retries query the exact same target environment |
| Are needed Pacts selected? | Consumer versions/selectors cover groups needing support |
| Was provider verification triggered? | Observable job ID or trigger mechanism exists |
| Are detailed results inspected? | PASS/FAIL/pending are distinguished |
| Did publishing finish? | Broker stores results for exact provider version |
| Are retries bounded? | Explicit total timeout and retry interval exist |
| How is expired UNKNOWN handled? | Stop deploy, report missing evidence |
| How is FAIL handled? | Stop deploy, diagnose mismatch; never retry to ignore |
| What if Broker/network fails? | Never deploy when results cannot be queried |
| Post-PASS, is the exact artifact deployed? | Artifact is the exact verified version |
| When is deployment recorded? | Only after real deployment succeeds |

## 24. Key Takeaways

When provider verification and deployment pipelines run asynchronously, unknown states can arise normally while fresh results are generated and published. The safe approach is **bounded waiting, re-querying the exact participant/version/environment, and allowing deployment only once the Broker returns a valid compatible result**.

- **PASS:** compatibility evidence exists for the queried version/environment scope.
- **FAIL:** incompatibility evidence exists; fix before deploying.
- **UNKNOWN:** insufficient evidence yet; wait within bounds or investigate, never treat as PASS.
- **Timeout or Broker unavailable:** cannot make an informed decision; keep the deployment gate closed.
- **Pending/WIP:** aids parallel development without turning mismatches into compatibility evidence.

In Java/Spring workflows using Pact, `can-i-deploy --retry-while-unknown` helps deployment pipelines wait for asynchronous provider verification without writing custom polling loops. Whatever mechanism is used, keep version and environment fixed, monitor result publishing, treat timeouts as unmet gates, and record deployments only after artifacts actually enter service.
